"""Mutation-sweep witness with a four-way verdict (GHI #963).

A sweep's per-guard verdict must be produced by executing the tree with that
guard — and only that guard — removed. G12 of an OBPI-0.35.0-04 sweep reported
PASSED because CPython validates a cached `.pyc` on `(mtime-seconds, size)`:
G11 and G12 deleted byte-identical text within the same clock second, so the
second subprocess imported the first mutation's bytecode.

It cuts both ways, and that is the correction this module exists to encode. A
failing run does NOT prove the mutation took effect or that a relevant assertion
caught it — an absent target, a no-op edit, a mutant that cannot import, an
unrelated failure, or a red baseline all produce a non-zero exit that looks like
a kill. A surviving run can equally conceal a mutation that never activated.

So `killed` and `survived` are claims about the guard, while `invalid` and
`inconclusive` are claims about the RUN, and the four are reported separately.
"""

import errno
import os
import shutil
import subprocess
import sys
import time
import unittest
from collections import Counter
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory, TemporaryFile
from unittest import mock

from gz_mutation_witness import BaselineCache, MutationSweep, local_execution
from gz_mutation_witness import witness as mutation_witness
from gz_mutation_witness.run_contract import ContainmentError
from gz_mutation_witness.witness import Mutation, run_mutation_sweep

_MODULE = '''"""Subject under mutation."""


def guard(value: int) -> bool:
    """Return True only for positive values."""
    if value <= 0:
        return False
    return True
'''

_TESTS = """import unittest

from subject import guard


class TestGuard(unittest.TestCase):
    def test_rejects_zero(self) -> None:
        self.assertFalse(guard(0))

    def test_accepts_one(self) -> None:
        self.assertTrue(guard(1))
"""


def _fixture(root: Path) -> Path:
    (root / "subject.py").write_text(_MODULE, encoding="utf-8", newline="\n")
    (root / "test_subject.py").write_text(_TESTS, encoding="utf-8", newline="\n")
    return root / "subject.py"


_TEST_CMD = ["python3", "-m", "unittest", "test_subject", "-v"]


class TestSweepTimings(unittest.TestCase):
    def test_sweeps_measure_attempts_and_reuse_the_observed_baseline_duration(self) -> None:
        cache = BaselineCache()
        mutations = [
            Mutation(
                find="return False",
                replace="return True",
                label="guard",
                expected_tests=["test_rejects_zero"],
            ),
            Mutation(find="absent", replace="unused", label="invalid"),
        ]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = _fixture(root)
            original = source.read_bytes()
            ticks = iter([0, 1, 4, 5, 10, 11, 12, 14, 20, 21, 25, 26, 28, 29])
            with mock.patch.object(
                mutation_witness, "perf_counter", side_effect=ticks, create=True
            ):
                first = run_mutation_sweep(root, source, mutations, _TEST_CMD, baseline_cache=cache)
                cached = run_mutation_sweep(
                    root, source, mutations, _TEST_CMD, baseline_cache=cache
                )
            self.assertEqual(source.read_bytes(), original)
        self.assertEqual((first.baseline_duration_seconds, first.duration_seconds), (3, 14))
        self.assertEqual((cached.baseline_duration_seconds, cached.duration_seconds), (3, 9))
        self.assertEqual([w.duration_seconds for w in first.witnesses], [5, 1])
        self.assertEqual([w.duration_seconds for w in cached.witnesses], [4, 2])
        self.assertEqual([w.outcome for w in cached.witnesses], ["killed", "invalid"])

        saved = first.model_dump_json()
        self.assertNotIn("duration_seconds", saved)
        restored = MutationSweep.model_validate_json(saved)
        self.assertEqual(restored.model_dump_json(), saved)
        self.assertIsNone(restored.duration_seconds)
        self.assertIsNone(restored.baseline_duration_seconds)
        self.assertIsNone(restored.witnesses[0].duration_seconds)


class TestBaseline(unittest.TestCase):
    def test_a_red_baseline_makes_every_mutation_inconclusive(self) -> None:
        # Without a green baseline nothing downstream means anything: every
        # mutant "fails", and none of those failures is evidence about a guard.
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            (root / "test_subject.py").write_text(
                "import unittest\n\n\nclass T(unittest.TestCase):\n"
                "    def test_broken(self):\n        self.fail('red baseline')\n",
                encoding="utf-8",
                newline="\n",
            )
            sweep = run_mutation_sweep(
                root,
                source,
                [Mutation(find="if value <= 0:", replace="if False:", label="g")],
                _TEST_CMD,
            )
        self.assertFalse(sweep.baseline_green)
        self.assertEqual([w.outcome for w in sweep.witnesses], ["inconclusive"])
        self.assertIn("baseline", sweep.witnesses[0].reason.lower())
        self.assertIsInstance(sweep.baseline_duration_seconds, float)
        self.assertIsNone(sweep.witnesses[0].duration_seconds)


class TestBaselineCache(unittest.TestCase):
    def test_identical_sweeps_reuse_only_the_baseline(self) -> None:
        cache = BaselineCache()
        commands = Counter()
        real_run = mutation_witness._run
        mutation = Mutation(
            find="return False",
            replace="return True",
            label="guard",
            expected_tests=["test_rejects_zero"],
        )

        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            original = source.read_bytes()

            def count_runs(command, cwd, prefix):
                if command == _TEST_CMD:
                    commands[source.read_bytes() == original] += 1
                return real_run(command, cwd, prefix)

            with mock.patch.object(mutation_witness, "_run", count_runs):
                first, second = [
                    run_mutation_sweep(root, source, [mutation], _TEST_CMD, baseline_cache=cache)
                    for _ in range(2)
                ]
            self.assertEqual(source.read_bytes(), original)

        self.assertEqual(commands, {True: 1, False: 2})
        self.assertEqual(first.witnesses[0].outcome, "killed")
        self.assertEqual(second.witnesses[0].outcome, "killed")
        self.assertNotEqual(first.witnesses[0].pycache_prefix, second.witnesses[0].pycache_prefix)
        self.assertEqual(first.baseline_output_tail, second.baseline_output_tail)
        self.assertEqual(first.baseline_tests_run, second.baseline_tests_run)
        self.assertEqual(first.baseline_executed_tests, second.baseline_executed_tests)
        self.assertEqual(second.restored_source_sha256, second.source_sha256)

    def test_cache_checks_command_target_bytes_paths_and_batch(self) -> None:
        cache = BaselineCache()
        alternate = [*_TEST_CMD, "-f"]
        with TemporaryDirectory() as td, TemporaryDirectory() as other_td:
            root, other_root = Path(td), Path(other_td)
            source = _fixture(root)
            other_source = _fixture(other_root)
            copy = root / "copy.py"
            original = source.read_bytes()
            copy.write_bytes(original)
            with mock.patch.object(mutation_witness, "_run", wraps=mutation_witness._run) as run:
                run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
                run_mutation_sweep(root, source, [], alternate, baseline_cache=cache)
                run_mutation_sweep(root, source, [], _TEST_CMD.copy(), baseline_cache=cache)
                self.assertEqual(run.call_count, 2)

                run_mutation_sweep(root, copy, [], _TEST_CMD, baseline_cache=cache)
                run_mutation_sweep(other_root, source, [], _TEST_CMD, baseline_cache=cache)
                run_mutation_sweep(other_root, other_source, [], _TEST_CMD, baseline_cache=cache)
                self.assertEqual(run.call_count, 5)

                source.write_bytes(original + b"\n# target changed\n")
                run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
                run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
                self.assertEqual(run.call_count, 6)

                run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=BaselineCache())
                run_mutation_sweep(root, source, [], _TEST_CMD)
                run_mutation_sweep(root, source, [], _TEST_CMD)
                self.assertEqual(run.call_count, 9)

    def test_completed_baselines_without_green_evidence_are_cached(self) -> None:
        cache = BaselineCache()
        commands = ([sys.executable, "-c", "raise SystemExit(1)"], [sys.executable, "-c", "pass"])
        mutation = Mutation(find="return False", replace="return True", label="guard")
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            with mock.patch.object(mutation_witness, "_run", wraps=mutation_witness._run) as run:
                for command in commands:
                    for _ in range(2):
                        sweep = run_mutation_sweep(
                            root, source, [mutation], command, baseline_cache=cache
                        )
                        self.assertFalse(sweep.baseline_green)
                        self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")
            self.assertEqual(run.call_count, 2)

    def test_case_sensitive_windows_paths_keep_separate_observations(self) -> None:
        cache = BaselineCache()
        upper, lower = PureWindowsPath("C:/batch/Upper"), PureWindowsPath("C:/batch/upper")
        resolved = [upper, upper / "subject.py", lower, lower / "subject.py"]
        with TemporaryDirectory() as td, TemporaryDirectory() as other_td:
            root, other_root = Path(td), Path(other_td)
            source = _fixture(root)
            other_source = _fixture(other_root)
            with (
                mock.patch.object(Path, "resolve", side_effect=resolved),
                mock.patch.object(mutation_witness, "_run", wraps=mutation_witness._run) as run,
            ):
                run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
                run_mutation_sweep(other_root, other_source, [], _TEST_CMD, baseline_cache=cache)
            self.assertEqual(run.call_count, 2)

    def test_timed_out_baseline_is_retried_and_then_reused(self) -> None:
        cache = BaselineCache()
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            real_run = mutation_witness._run
            with mock.patch.object(mutation_witness, "_run") as run:
                run.side_effect = subprocess.TimeoutExpired(_TEST_CMD, 600)
                first = run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
                run.side_effect = real_run
                second = run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
                third = run_mutation_sweep(root, source, [], _TEST_CMD, baseline_cache=cache)
            self.assertFalse(first.baseline_green)
            self.assertIn("600", first.baseline_output_tail)
            self.assertTrue(second.baseline_green)
            self.assertTrue(third.baseline_green)
            self.assertEqual(run.call_count, 2)


class TestActivation(unittest.TestCase):
    def test_an_absent_target_is_invalid_never_a_kill(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [Mutation(find="no such text anywhere", replace="x", label="absent")],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "invalid")
        self.assertFalse(sweep.witnesses[0].target_present)

    def test_a_no_op_mutation_is_invalid(self) -> None:
        # Replacing text with itself leaves the tree untested; a green run here
        # would otherwise be recorded as a surviving mutant.
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [Mutation(find="return True", replace="return True", label="noop")],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "invalid")
        self.assertFalse(sweep.witnesses[0].source_changed)

    def test_a_mutant_that_cannot_import_is_invalid_never_a_kill(self) -> None:
        # The operator's named false-kill: a syntax error fails every test, and
        # that failure is about the edit, not about any guard being load-bearing.
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [Mutation(find="return True", replace="return ((", label="broken")],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "invalid")
        self.assertFalse(sweep.witnesses[0].imports)


class TestFailureCause(unittest.TestCase):
    def test_a_kill_names_the_tests_that_failed(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="guard",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        w = sweep.witnesses[0]
        self.assertEqual(w.outcome, "killed")
        self.assertIn("test_rejects_zero", " ".join(w.failing_tests))

    def test_a_kill_by_unrelated_tests_is_inconclusive(self) -> None:
        # A kill must be attributed. If the only failures are outside the tests
        # said to cover this guard, the sweep witnessed collateral, not coverage.
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="guard",
                        expected_tests=["test_accepts_one"],
                    )
                ],
                _TEST_CMD,
            )
        w = sweep.witnesses[0]
        self.assertEqual(w.outcome, "inconclusive")
        self.assertIn("test_rejects_zero", " ".join(w.failing_tests))

    def test_a_surviving_mutation_is_reported_as_survived(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find='"""Subject under mutation."""',
                        replace='"""x."""',
                        label="doc",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "survived")


class TestIsolation(unittest.TestCase):
    def test_each_mutation_runs_with_its_own_bytecode_cache(self) -> None:
        # GHI #963's root cause. Two mutations of EQUAL LENGTH applied within the
        # same clock second leave `(mtime-seconds, size)` unchanged, so a stale
        # .pyc validates and the second run imports the first mutant's bytecode.
        #
        # This asserts what the SUBPROCESS actually saw, not what the witness
        # recorded. The first version of this test read `w.pycache_prefix` — a
        # field populated from the TemporaryDirectory regardless of whether the
        # environment was ever set — and it survived deleting the assignment that
        # does the isolating. The sweep caught that hollowness in its own guard.
        probe = (
            "import os, pathlib; "
            "pathlib.Path('seen.txt').open('a', encoding='utf-8')"
            ".write(os.environ.get('PYTHONPYCACHEPREFIX', 'UNSET') + chr(10)); "
            "import unittest; unittest.main(module='test_subject', verbosity=2)"
        )
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            run_mutation_sweep(
                root,
                source,
                [
                    Mutation(find="if value <= 0:", replace="if value <= 9:", label="a"),
                    Mutation(find="if value <= 0:", replace="if value <= 8:", label="b"),
                ],
                ["python3", "-c", probe],
            )
            seen = (root / "seen.txt").read_text(encoding="utf-8").split()
        self.assertEqual(len(seen), 3, "baseline and both mutant commands must execute")
        self.assertNotIn("UNSET", seen, "the subprocess ran with no isolated bytecode cache")
        self.assertEqual(len(set(seen)), len(seen), "two runs shared a bytecode cache")

    def test_the_source_is_restored_after_the_sweep(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            original = source.read_text(encoding="utf-8")
            run_mutation_sweep(
                root,
                source,
                [Mutation(find="return True", replace="return ((", label="broken")],
                _TEST_CMD,
            )
            self.assertEqual(source.read_text(encoding="utf-8"), original)


class TestSweepReporting(unittest.TestCase):
    def test_the_summary_separates_run_verdicts_from_guard_verdicts(self) -> None:
        # "Report invalid or inconclusive runs separately from killed and
        # survived mutations" — a sweep that lumps them reports coverage it
        # never observed.
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="killed",
                        expected_tests=["test_rejects_zero"],
                    ),
                    Mutation(
                        find='"""Subject under mutation."""',
                        replace='"""x."""',
                        label="survived",
                        expected_tests=["test_rejects_zero"],
                    ),
                    Mutation(find="nope", replace="x", label="invalid"),
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.killed, 1)
        self.assertEqual(sweep.survived, 1)
        self.assertEqual(sweep.invalid, 1)
        self.assertEqual(sweep.inconclusive, 0)
        self.assertFalse(sweep.is_conclusive)


class TestBehavioralFailure(unittest.TestCase):
    def test_named_runtime_error_does_not_kill_mutation(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="return False",
                        replace="raise TypeError('broken runtime')",
                        label="runtime",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")
        self.assertEqual(sweep.witnesses[0].failure_class, "error")
        self.assertFalse(sweep.is_conclusive)

    def test_full_test_identity_selects_semantic_failure(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="semantic",
                        expected_tests=["test_subject.TestGuard.test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "killed")
        self.assertEqual(
            sweep.witnesses[0].failing_tests, ["test_subject.TestGuard.test_rejects_zero"]
        )

    def test_zero_and_skipped_baselines_do_not_grade_mutations(self) -> None:
        programs = [
            "import unittest\n",
            "import unittest\n@unittest.skip('not exercised')\n"
            + _TESTS.removeprefix("import unittest\n\nfrom subject import guard\n\n\n"),
        ]
        for program in programs:
            with self.subTest(program=program), TemporaryDirectory() as td:
                root = Path(td)
                source = _fixture(root)
                (root / "test_subject.py").write_text(program, encoding="utf-8", newline="\n")
                sweep = run_mutation_sweep(
                    root,
                    source,
                    [
                        Mutation(
                            find="return True",
                            replace="return False",
                            label="unrun",
                            expected_tests=["test_accepts_one"],
                        )
                    ],
                    _TEST_CMD,
                )
                self.assertFalse(sweep.baseline_green)
                self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")

    def test_missing_selector_does_not_prove_survival(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find='"""Subject under mutation."""',
                        replace='"""other."""',
                        label="missing",
                        expected_tests=["test_missing"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")

    def test_source_bytes_are_restored_without_newline_translation(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            original = _MODULE.replace("\n", "\r\n").encode("utf-8")
            source.write_bytes(original)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="return False",
                        replace="return True",
                        label="crlf",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
            self.assertEqual(source.read_bytes(), original)
            self.assertEqual(sweep.witnesses[0].outcome, "killed")

    def test_setup_assertion_is_not_a_behavioral_kill(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            (root / "test_subject.py").write_text(
                _TESTS.replace(
                    "    def test_rejects_zero",
                    "    def setUp(self):\n"
                    "        self.assertFalse(guard(0))\n\n"
                    "    def test_rejects_zero",
                ),
                encoding="utf-8",
                newline="\n",
            )
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="return False",
                        replace="return True",
                        label="setup",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")

    def test_unknown_and_ambiguous_nominations_are_inconclusive(self) -> None:
        for expected in ([], ["test_rejects_zero"]):
            with self.subTest(expected=expected), TemporaryDirectory() as td:
                root = Path(td)
                source = _fixture(root)
                (root / "test_subject.py").write_text(
                    _TESTS + "\nclass OtherGuard(TestGuard):\n    pass\n",
                    encoding="utf-8",
                    newline="\n",
                )
                sweep = run_mutation_sweep(
                    root,
                    source,
                    [
                        Mutation(
                            find="return False",
                            replace="return True",
                            label="nomination",
                            expected_tests=expected,
                        )
                    ],
                    _TEST_CMD,
                )
                self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")

    def test_import_failure_and_mutant_skip_are_not_conclusive(self) -> None:
        cases = [
            ("return False", "import missing_dependency", _TESTS),
            (
                "return False",
                "return True",
                _TESTS.replace(
                    "    def test_rejects_zero",
                    "    @unittest.skipIf(guard(0), 'mutated')\n    def test_rejects_zero",
                ),
            ),
        ]
        for find, replacement, tests in cases:
            with self.subTest(replacement=replacement), TemporaryDirectory() as td:
                root = Path(td)
                source = _fixture(root)
                (root / "test_subject.py").write_text(tests, encoding="utf-8", newline="\n")
                sweep = run_mutation_sweep(
                    root,
                    source,
                    [
                        Mutation(
                            find=find,
                            replace=replacement,
                            label="unexecuted",
                            expected_tests=["test_rejects_zero"],
                        )
                    ],
                    _TEST_CMD,
                )
                self.assertTrue(sweep.baseline_green)
                self.assertEqual(sweep.witnesses[0].outcome, "inconclusive")

    def test_witness_reports_executed_ids_and_exact_source_digests(self) -> None:
        import hashlib

        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="return False",
                        replace="return True",
                        label="observed",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertEqual(sweep.baseline_tests_run, 2)
        self.assertEqual(
            sweep.baseline_executed_tests,
            ["test_subject.TestGuard.test_accepts_one", "test_subject.TestGuard.test_rejects_zero"],
        )
        self.assertEqual(sweep.source_sha256, hashlib.sha256(_MODULE.encode()).hexdigest())
        self.assertEqual(sweep.restored_source_sha256, sweep.source_sha256)
        self.assertEqual(
            sweep.witnesses[0].source_sha256,
            hashlib.sha256(_MODULE.replace("return False", "return True").encode()).hexdigest(),
        )
        self.assertTrue(sweep.witnesses[0].compiles)
        self.assertEqual(sweep.witnesses[0].tests_run, 2)


_DOCUMENTED_TESTS = '''import unittest

from subject import guard


class TestGuard(unittest.TestCase):
    def test_rejects_zero(self) -> None:
        """Zero is rejected -- this docstring is the whole point of the fixture."""
        self.assertFalse(guard(0))

    def test_accepts_one(self) -> None:
        """One is accepted."""
        self.assertTrue(guard(1))
'''


def _documented_fixture(root: Path) -> Path:
    """Same subject as `_fixture`, but every test method carries a docstring."""
    (root / "subject.py").write_text(_MODULE, encoding="utf-8", newline="\n")
    (root / "test_subject.py").write_text(_DOCUMENTED_TESTS, encoding="utf-8", newline="\n")
    return root / "subject.py"


class TestDocumentedTestsAreObservable(unittest.TestCase):
    """A covering test's docstring must not hide its result from the sweep (GHI #986).

    `unittest.TextTestResult.getDescription` joins `str(test)` and the docstring's
    first line with a newline whenever the test is documented, so the trailing
    status lands on the SECOND line. A parser keyed only to the one-line form sees
    zero executed tests, reports a green baseline as red, and grades every mutation
    `inconclusive`. Measured on this repo: 4,443 of 10,069 test methods are
    documented, so that blind spot covered 44% of the suite -- and it was invisible
    to this module's own tests because `_TESTS` above carries no docstrings.
    """

    def test_a_documented_baseline_reads_green_and_still_yields_an_assertion_kill(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _documented_fixture(root)
            sweep = run_mutation_sweep(
                root,
                source,
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="guard",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertTrue(sweep.baseline_green, "a passing documented baseline must read green")
        self.assertIn("test_rejects_zero", " ".join(sweep.baseline_executed_tests))
        witness = sweep.witnesses[0]
        self.assertEqual(witness.outcome, "killed")
        self.assertEqual(witness.failure_class, "assertion")
        self.assertIn("test_rejects_zero", " ".join(witness.failing_tests))

    def test_a_documented_skip_is_not_counted_as_executed(self) -> None:
        """A skipped documented test must not read as a completed one."""
        skipped = _DOCUMENTED_TESTS.replace(
            "    def test_accepts_one",
            "    @unittest.skip('deliberate')\n    def test_accepts_one",
        )
        with TemporaryDirectory() as td:
            root = Path(td)
            (root / "subject.py").write_text(_MODULE, encoding="utf-8", newline="\n")
            (root / "test_subject.py").write_text(skipped, encoding="utf-8", newline="\n")
            sweep = run_mutation_sweep(
                root,
                root / "subject.py",
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="guard",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertIn("test_rejects_zero", " ".join(sweep.baseline_executed_tests))
        self.assertNotIn("test_accepts_one", " ".join(sweep.baseline_executed_tests))


_ADVISING_TESTS = '''import sys
import unittest

from subject import guard


class TestGuard(unittest.TestCase):
    def test_rejects_zero(self) -> None:
        sys.stderr.write("[advisory] the code under test announces something\\n")
        self.assertFalse(guard(0))

    def test_accepts_one(self) -> None:
        """One is accepted, announced from a documented test."""
        sys.stderr.write("[advisory] the code under test announces something\\n")
        self.assertTrue(guard(1))
'''


class TestTestsThatWriteToStderrAreObservable(unittest.TestCase):
    """A test that writes to stderr must not hide its result from the sweep.

    `unittest` writes the verbose result line to stderr, which is where the code under
    test writes an advisory, so a test that announces something lands its text between
    ` ... ` and its status, and the status on a line of its own. Measured on RP-12 O2's
    dock trial: `audit_catalog`'s coverage advisory hid every test that runs it, so a
    green baseline read red and a kill read as collateral.
    """

    def test_an_advising_baseline_reads_green_and_still_yields_an_assertion_kill(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            (root / "subject.py").write_text(_MODULE, encoding="utf-8", newline="\n")
            (root / "test_subject.py").write_text(_ADVISING_TESTS, encoding="utf-8", newline="\n")
            sweep = run_mutation_sweep(
                root,
                root / "subject.py",
                [
                    Mutation(
                        find="if value <= 0:",
                        replace="if False:",
                        label="guard",
                        expected_tests=["test_rejects_zero"],
                    )
                ],
                _TEST_CMD,
            )
        self.assertTrue(sweep.baseline_green, "a passing advising baseline must read green")
        executed = " ".join(sweep.baseline_executed_tests)
        self.assertIn("test_rejects_zero", executed)
        self.assertIn("test_accepts_one", executed)
        witness = sweep.witnesses[0]
        self.assertEqual(witness.outcome, "killed")
        self.assertEqual(witness.failure_class, "assertion")


def _sweep_hang_fixture(root: Path):
    return run_mutation_sweep(
        root,
        _fixture(root),
        [
            Mutation(
                find="if value <= 0:",
                replace="while True:",
                label="hangs",
                expected_tests=["test_rejects_zero"],
            ),
            Mutation(
                find="return False",
                replace="return True",
                label="killed",
                expected_tests=["test_rejects_zero"],
            ),
        ],
        _TEST_CMD,
    )


class TestHungRun(unittest.TestCase):
    """A test run that exceeds the hang bound is an outcome about the run (GHI #1179)."""

    def _sweep_with_hang(self, hangs_when):
        """Sweep the fixture, expiring the bound whenever ``hangs_when(source_text)``."""
        real_run = mutation_witness._run

        def run(command, cwd, pycache_prefix):
            if command == _TEST_CMD and hangs_when((Path(cwd) / "subject.py").read_text("utf-8")):
                raise subprocess.TimeoutExpired(command, 600)
            return real_run(command, cwd, pycache_prefix)

        with TemporaryDirectory() as td, mock.patch.object(mutation_witness, "_run", run):
            return _sweep_hang_fixture(Path(td))

    def test_a_hung_mutant_is_inconclusive_and_the_sweep_continues(self) -> None:
        sweep = self._sweep_with_hang(lambda text: "while True:" in text)
        self.assertEqual([w.outcome for w in sweep.witnesses], ["inconclusive", "killed"])
        self.assertIn("600", sweep.witnesses[0].reason)
        self.assertIsInstance(sweep.witnesses[0].duration_seconds, float)
        self.assertEqual(sweep.restored_source_sha256, sweep.source_sha256)
        self.assertFalse(sweep.is_conclusive)

    def test_a_hung_baseline_voids_every_mutant(self) -> None:
        sweep = self._sweep_with_hang(lambda text: True)
        self.assertFalse(sweep.baseline_green)
        self.assertIn("600", sweep.baseline_output_tail)
        self.assertIsInstance(sweep.baseline_duration_seconds, float)
        self.assertIsInstance(sweep.duration_seconds, float)
        self.assertTrue(all(w.duration_seconds is None for w in sweep.witnesses))
        self.assertEqual({w.outcome for w in sweep.witnesses}, {"inconclusive"})

    def test_timeout_stops_a_cache_writing_descendant_and_continues(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = _fixture(root)
            original = source.read_bytes()
            (root / "child.py").write_text(
                """import os, time
from pathlib import Path

cache = Path(os.environ['PYTHONPYCACHEPREFIX'])
Path('child-ready').write_text(str(cache))
deadline = time.monotonic() + 20
while time.monotonic() < deadline and not Path('stop-child').exists():
    with Path('heartbeat').open('ab') as heartbeat:
        heartbeat.write(b'.')
    if cache.exists():
        (cache / 'late-write').touch()
    time.sleep(0.025)
""",
                encoding="utf-8",
            )
            (root / "launch.py").write_text(
                """import subprocess, sys, time, unittest
from pathlib import Path

if 'while True:' in Path('subject.py').read_text():
    subprocess.Popen([sys.executable, 'child.py'])
    print('child launched', flush=True)
    time.sleep(20)

unittest.main(module='test_subject', verbosity=2)
""",
                encoding="utf-8",
            )
            mutations = [
                Mutation(find="if value <= 0:", replace="while True:", label="hangs"),
                Mutation(
                    find="return False",
                    replace="return True",
                    label="killed",
                    expected_tests=["test_rejects_zero"],
                ),
            ]
            try:
                with mock.patch.object(mutation_witness, "_RUN_TIMEOUT_S", 3):
                    sweep = run_mutation_sweep(
                        root, source, mutations, [sys.executable, "launch.py"]
                    )
                heartbeat = root / "heartbeat"
                before = heartbeat.stat().st_size
                time.sleep(0.3)
                self.assertEqual(heartbeat.stat().st_size, before, "descendant still writing")
                self.assertEqual([w.outcome for w in sweep.witnesses], ["inconclusive", "killed"])
                self.assertIn("hang bound", sweep.witnesses[0].reason)
                self.assertIn("child launched", sweep.witnesses[0].output_tail)
                self.assertFalse(Path((root / "child-ready").read_text()).exists())
                self.assertEqual(source.read_bytes(), original)
            finally:
                (root / "stop-child").touch()
                time.sleep(0.05)


class TestExecutionRecovery(unittest.TestCase):
    def test_darwin_zombie_group_preserves_the_command_result(self) -> None:
        if sys.platform != "darwin":
            self.skipTest("requires a Darwin process group")

        # Both processes are children of the test so that the second remains
        # unreaped after the adapter waits for the leader.
        command = [sys.executable, "-c", "input(); print('finished')"]
        with (
            TemporaryFile() as stdout,
            TemporaryFile() as stderr,
            subprocess.Popen(
                command, process_group=0, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr
            ) as leader,
        ):
            assert leader.stdin is not None
            try:
                with subprocess.Popen(
                    ["/bin/sh", "-c", "exit 0"], process_group=leader.pid
                ) as member:
                    deadline = time.monotonic() + 3
                    while (
                        os.waitid(os.P_PID, member.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)
                        is None
                    ):
                        self.assertLess(time.monotonic(), deadline, "group member did not exit")
                        time.sleep(0.01)
                    leader.stdin.write(b"\n")
                    leader.stdin.flush()
                    try:
                        result = local_execution._capture(
                            leader,
                            command,
                            3,
                            lambda: local_execution._stop_process_group(leader.pid),
                            lambda: local_execution._wait_for_process_group(leader.pid),
                            stdout,
                            stderr,
                        )
                    except ContainmentError as error:
                        self.fail(str(error))
                    self.assertEqual((result.returncode, result.stdout), (0, "finished\n"))
            finally:
                leader.stdin.close()

    def test_darwin_denied_signal_to_live_group_raises_containment_error(self) -> None:
        if sys.platform != "darwin":
            self.skipTest("requires a Darwin process group")

        command = [sys.executable, "-c", "import sys; sys.stdin.buffer.read()"]
        test_command = [sys.executable, "-c", "pass"]
        with subprocess.Popen(command, process_group=0, stdin=subprocess.PIPE) as member:
            assert member.stdin is not None
            try:
                with (
                    TemporaryFile() as stdout,
                    TemporaryFile() as stderr,
                    subprocess.Popen(test_command, process_group=member.pid) as leader,
                    mock.patch.object(local_execution, "_SHUTDOWN_TIMEOUT", 0.05),
                    mock.patch.object(
                        os, "killpg", side_effect=PermissionError(errno.EPERM, "denied")
                    ),
                    self.assertRaisesRegex(ContainmentError, "did not exit") as raised,
                ):
                    local_execution._capture(
                        leader,
                        test_command,
                        1,
                        lambda: local_execution._stop_process_group(member.pid),
                        lambda: local_execution._wait_for_process_group(member.pid),
                        stdout,
                        stderr,
                    )
                self.assertIsNone(member.poll())
                self.assertIsInstance(raised.exception.__cause__, TimeoutError)
            finally:
                member.stdin.close()

    def test_cannot_confirm_shutdown_preserves_partial_timeout_output(self) -> None:
        process = mock.Mock()
        process.wait.side_effect = [
            subprocess.TimeoutExpired(["test-command"], 3, output=b"before timeout"),
            1,
        ]
        process.poll.return_value = 1
        stop = mock.Mock()
        confirm = mock.Mock(side_effect=TimeoutError("descendants still present"))
        with TemporaryFile() as stdout, TemporaryFile() as stderr:
            stdout.write(b"before timeout")
            stdout.flush()
            with self.assertRaisesRegex(ContainmentError, "descendants still present") as raised:
                local_execution._capture(
                    process, ["test-command"], 3, stop, confirm, stdout, stderr
                )
        notes = "\n".join(raised.exception.__notes__)
        self.assertIn("timed out", notes)
        self.assertIn("before timeout", notes)
        stop.assert_called_once()
        confirm.assert_called_once()

    def test_linux_zombie_groups_are_quiescent_but_live_members_are_not(self) -> None:
        with TemporaryDirectory() as tmp:
            proc = Path(tmp)
            zombie = proc / "12"
            running = proc / "13"
            for process in (zombie, running):
                process.mkdir()
            (zombie / "stat").write_bytes(b"12 (child) worker) Z 1 42 42 0")
            (running / "stat").write_bytes(b"13 (other worker) S 1 43 43 0")
            self.assertTrue(local_execution._only_zombies(42, proc))
            (running / "stat").write_bytes(b"13 (other worker) S 1 42 42 0")
            self.assertFalse(local_execution._only_zombies(42, proc))
            self.assertFalse(local_execution._only_zombies(43, proc))

    def test_restore_failure_keeps_containment_failure_primary(self) -> None:
        real_write = Path.write_bytes
        real_run = mutation_witness._run
        retained: list[Path] = []

        def write(path, data):
            if data == _MODULE.encode("utf-8"):
                raise PermissionError("restoration denied")
            return real_write(path, data)

        def run(command, cwd, cache):
            if command == _TEST_CMD and b"while True:" in (cwd / "subject.py").read_bytes():
                retained.append(cache)
                raise ContainmentError("shutdown uncertain")
            return real_run(command, cwd, cache)

        try:
            with (
                TemporaryDirectory() as tmp,
                mock.patch.object(Path, "write_bytes", write),
                mock.patch.object(mutation_witness, "_run", run),
                self.assertRaisesRegex(ContainmentError, "shutdown uncertain") as raised,
            ):
                _sweep_hang_fixture(Path(tmp))
            self.assertIn("restoration denied", "\n".join(raised.exception.__notes__))
        finally:
            for cache in retained:
                shutil.rmtree(cache, ignore_errors=True)

    @unittest.skipUnless(sys.platform == "win32", "Windows Job Object integration")
    def test_runner_can_start_inside_an_existing_windows_job(self) -> None:
        code = """
import sys
from pathlib import Path
from gz_mutation_witness.witness import _run
result = _run([sys.executable, '-c', 'print(42)'], Path.cwd(), Path(sys.argv[1]))
print(result.stdout, end='')
raise SystemExit(result.returncode)
"""
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch.object(mutation_witness, "_RUN_TIMEOUT_S", 15):
                result = mutation_witness._run(
                    [sys.executable, "-c", code, str(root / "inner")], root, root / "outer"
                )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "42")

    def test_cache_cleanup_failure_preserves_the_timeout_and_allows_next_mutant(self) -> None:
        real_run = mutation_witness._run
        remove_tree = shutil.rmtree
        timed_out_caches: list[Path] = []

        def run(command, cwd, cache):
            if command == _TEST_CMD and b"while True:" in (cwd / "subject.py").read_bytes():
                timed_out_caches.append(cache)
                raise subprocess.TimeoutExpired(command, 600, output=b"before timeout")
            return real_run(command, cwd, cache)

        def remove(path, *, ignore_errors=False, onexc=None, dir_fd=None):
            if path in timed_out_caches:
                raise PermissionError("cache is busy")
            return remove_tree(path, ignore_errors=ignore_errors, onexc=onexc, dir_fd=dir_fd)

        try:
            with (
                TemporaryDirectory() as tmp,
                mock.patch.object(mutation_witness, "_run", run),
                mock.patch.object(local_execution.shutil, "rmtree", remove),
            ):
                sweep = _sweep_hang_fixture(Path(tmp))
            first, second = sweep.witnesses
            self.assertEqual((first.outcome, second.outcome), ("inconclusive", "killed"))
            self.assertIn("hang bound", first.reason)
            self.assertIn("before timeout", first.output_tail)
            self.assertIn("cache is busy", first.output_tail)
            self.assertNotEqual(first.pycache_prefix, second.pycache_prefix)
        finally:
            for cache in timed_out_caches:
                remove_tree(cache, ignore_errors=True)

    def test_unconfirmed_shutdown_stops_the_sweep_and_retains_its_diagnostic(self) -> None:
        real_run = mutation_witness._run
        test_commands: list[Path] = []

        def run(command, cwd, cache):
            if command == _TEST_CMD:
                test_commands.append(cache)
                if b"while True:" in (cwd / "subject.py").read_bytes():
                    raise ContainmentError("could not confirm descendant shutdown after timeout")
            return real_run(command, cwd, cache)

        try:
            with (
                TemporaryDirectory() as tmp,
                mock.patch.object(mutation_witness, "_run", run),
            ):
                with self.assertRaisesRegex(ContainmentError, "after timeout") as raised:
                    _sweep_hang_fixture(Path(tmp))
                self.assertEqual((Path(tmp) / "subject.py").read_text("utf-8"), _MODULE)
            baseline_cache, retained_cache = test_commands
            self.assertFalse(baseline_cache.exists())
            self.assertTrue(retained_cache.exists())
            self.assertIn(str(retained_cache), "\n".join(raised.exception.__notes__))
        finally:
            for cache in test_commands:
                shutil.rmtree(cache, ignore_errors=True)


class TestTheCompileCheckUsesTheRunningInterpreter(unittest.TestCase):
    """The syntax check compiles with the interpreter running the sweep, never PATH's.

    Drydock RO-9 moved the floor to Python 3.14, whose syntax (PEP 758's
    unparenthesized ``except A, B:``) an older ``python3`` on PATH cannot parse;
    a check run there called every mutant uncompilable and voided the sweep.
    """

    def test_it_compiles_with_no_python_on_path(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "m.py"
            source.write_text(
                "try:\n    pass\nexcept ValueError, TypeError:\n    pass\n", encoding="utf-8"
            )
            empty = root / "empty-path"
            empty.mkdir()
            with mock.patch.dict(os.environ, {"PATH": str(empty)}):
                command = mutation_witness._compile_command(source)
                self.assertEqual(mutation_witness._run(command, root, root / "cache").returncode, 0)
            source.write_text("def broken(:\n", encoding="utf-8")
            self.assertNotEqual(mutation_witness._run(command, root, root / "cache").returncode, 0)


class TestTheRunnerPrependsToPythonpath(unittest.TestCase):
    """GHI #1260: the reach tracer's directory goes first without dropping an inherited path."""

    def _child_path(self, prefix: str | None) -> list[str]:
        code = "import os; print(os.environ.get('PYTHONPATH', ''))"
        with (
            TemporaryDirectory() as cache,
            mock.patch.dict(os.environ, {"PYTHONPATH": "/inherited"}),
        ):
            result = mutation_witness._run(
                [sys.executable, "-c", code], Path.cwd(), Path(cache), pythonpath_prefix=prefix
            )
        return result.stdout.strip().split(os.pathsep)

    def test_the_prefix_goes_first_and_the_inherited_path_stays(self) -> None:
        self.assertEqual(self._child_path("/tracer"), ["/tracer", "/inherited"])

    def test_no_prefix_leaves_the_inherited_path(self) -> None:
        self.assertEqual(self._child_path(None), ["/inherited"])


_COLLATERAL_ERROR_TEST = """

class TestIndexedByGuard(unittest.TestCase):
    def test_looks_up_by_verdict(self) -> None:
        self.assertEqual({False: "rejected"}[guard(0)], "rejected")
"""

_OTHER_CLASS_SETUP_FAILS = """

class TestWithFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.assertFalse(guard(0))

    def test_runs_after_its_fixture(self) -> None:
        self.assertTrue(guard(1))
"""

_NOMINATED_ERRORS_ONLY = """

class TestNominatedErrors(unittest.TestCase):
    def test_raises_on_a_bad_verdict(self) -> None:
        if guard(0):
            raise TypeError("the verdict is wrong")
"""


class TestEachNominatedTestIsJudgedOnItsOwn(unittest.TestCase):
    """Maintainer ruling, 2026-11-21 (issue #1): "judge each nominated test on its own,
    errors elsewhere don't disqualify"."""

    _FORCED_TRUE = Mutation(find="if value <= 0:", replace="if False:", label="forced")

    def _sweep(self, extra_tests: str, expected: list[str]):
        with TemporaryDirectory() as td:
            root = Path(td)
            source = _fixture(root)
            (root / "test_subject.py").write_text(
                _TESTS + extra_tests, encoding="utf-8", newline="\n"
            )
            mutation = self._FORCED_TRUE.model_copy(update={"expected_tests": expected})
            return run_mutation_sweep(root, source, [mutation], _TEST_CMD)

    def test_an_assertion_failure_kills_although_another_test_errors(self) -> None:
        sweep = self._sweep(_COLLATERAL_ERROR_TEST, ["test_rejects_zero"])
        witness = sweep.witnesses[0]
        self.assertEqual(witness.failure_class, "error")  # the run as a whole errored
        self.assertEqual(witness.outcome, "killed")
        self.assertEqual(witness.killing_tests, ["test_subject.TestGuard.test_rejects_zero"])

    def test_another_class_failing_in_its_fixture_does_not_disqualify_a_body_failure(
        self,
    ) -> None:
        sweep = self._sweep(_OTHER_CLASS_SETUP_FAILS, ["test_rejects_zero"])
        self.assertEqual(sweep.witnesses[0].outcome, "killed")

    def test_a_nominated_test_that_only_errors_does_not_kill(self) -> None:
        sweep = self._sweep(_NOMINATED_ERRORS_ONLY, ["test_raises_on_a_bad_verdict"])
        witness = sweep.witnesses[0]
        self.assertEqual(witness.outcome, "inconclusive")
        self.assertEqual(witness.killing_tests, [])
        self.assertIn("errored", witness.reason)
