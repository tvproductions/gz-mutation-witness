"""Exercise same-file scheduling through the public parallel sweep."""

import sys
import unittest
from pathlib import Path
from shutil import rmtree
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
from threading import Barrier, Event, Lock
from time import monotonic, sleep
from unittest import mock

import gz_mutation_witness
from gz_mutation_witness import ContainmentError, Mutation, copied_project, parallel_sweep, witness

_SOURCE = "def score():\n    return 10\n"
_TEST = """import unittest
from pathlib import Path
from subject import score

class Subject(unittest.TestCase):
    def test_score(self):
        Path("visited").touch()
        self.assertGreater(score(), 5)
"""
_COMMAND = [sys.executable, "-m", "unittest", "-v", "test_subject"]
_FILES = ("subject.py", "test_subject.py")


def _mutation(value: str, tests: list[str] | None = None) -> Mutation:
    return Mutation(
        label="same label",
        find="return 10",
        replace=f"return {value}",
        expected_tests=["test_score"] if tests is None else tests,
    )


class TestParallelSweep(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.source = self.root / "subject.py"
        self.source.write_text(_SOURCE, encoding="utf-8", newline="\n")
        (self.root / "test_subject.py").write_text(_TEST, encoding="utf-8")

    def test_matches_serial_evidence_with_duplicate_labels_and_generator_inputs(self) -> None:
        mutations = [_mutation("1"), _mutation("7"), _mutation("10"), _mutation("3", [])]
        with copied_project(self.root, include=_FILES) as serial_copy:
            serial = serial_copy.run_sweep(self.source.name, mutations, _COMMAND)
        result = gz_mutation_witness.run_parallel_mutation_sweep(
            self.root, self.source.name, mutations, _COMMAND, include=iter(_FILES), max_workers=2
        )
        self.assertEqual(
            [item.outcome for item in result.witnesses],
            ["killed", "survived", "invalid", "inconclusive"],
        )
        self.assertEqual(result.baseline_executed_tests, serial.baseline_executed_tests)
        self.assertEqual(result.source_sha256, serial.source_sha256)
        self.assertEqual(result.restored_source_sha256, serial.restored_source_sha256)
        for actual, expected in zip(result.witnesses, serial.witnesses, strict=True):
            excluded = {"output_tail", "pycache_prefix"}
            self.assertEqual(
                actual.model_dump(exclude=excluded), expected.model_dump(exclude=excluded)
            )
        self.assertEqual(set(path.name for path in self.root.iterdir()), set(_FILES))
        self.assertEqual(self.source.read_bytes(), _SOURCE.encode())

    def test_one_baseline_and_concurrent_mutants_in_distinct_copies(self) -> None:
        barrier = Barrier(2, timeout=10)
        lock = Lock()
        baseline_roots: list[Path] = []
        worker_roots: list[Path] = []
        run = witness._run

        def observe(command, cwd, cache, **kwargs):
            if command == _COMMAND:
                source = (cwd / self.source.name).read_bytes()
                with lock:
                    (baseline_roots if source == _SOURCE.encode() else worker_roots).append(cwd)
                if source != _SOURCE.encode():
                    barrier.wait()
            return run(command, cwd, cache, **kwargs)

        with mock.patch.object(witness, "_run", side_effect=observe):
            result = gz_mutation_witness.run_parallel_mutation_sweep(
                self.root,
                self.source.name,
                [_mutation("1"), _mutation("7")],
                _COMMAND,
                include=_FILES,
                max_workers=2,
            )
        self.assertEqual([item.outcome for item in result.witnesses], ["killed", "survived"])
        self.assertEqual(len(baseline_roots), 1)
        self.assertEqual(len(set(baseline_roots + worker_roots)), 3)
        self.assertTrue(all(not path.exists() for path in baseline_roots + worker_roots))

    def test_revalidates_baseline_source_before_dispatch(self) -> None:
        sentinel = self.root / "sentinel"
        sentinel.write_bytes(b"external")
        test = _TEST.replace(
            '        Path("visited").touch()',
            f'        Path("subject.py").unlink()\n'
            f'        Path("subject.py").hardlink_to({str(sentinel)!r})',
        )
        (self.root / "test_subject.py").write_text(test, encoding="utf-8")
        with (
            mock.patch.object(witness, "_run", wraps=witness._run) as run,
            self.assertRaisesRegex(OSError, "subject.py"),
        ):
            gz_mutation_witness.run_parallel_mutation_sweep(
                self.root,
                self.source.name,
                [_mutation("1")],
                _COMMAND,
                include=_FILES,
                max_workers=2,
            )
        self.assertEqual(run.call_count, 1)
        self.assertEqual(sentinel.read_bytes(), b"external")
        self.assertEqual(self.source.read_bytes(), _SOURCE.encode())

    def test_red_baseline_and_empty_sweep_launch_no_workers(self) -> None:
        (self.root / "test_subject.py").write_text(
            _TEST.replace("self.assertGreater(score(), 5)", "self.assertLess(score(), 5)"),
            encoding="utf-8",
        )
        for mutations in ([], [_mutation("1"), _mutation("7")]):
            with (
                self.subTest(mutations=len(mutations)),
                mock.patch.object(witness, "_run", wraps=witness._run) as run,
            ):
                result = gz_mutation_witness.run_parallel_mutation_sweep(
                    self.root,
                    self.source.name,
                    mutations,
                    _COMMAND,
                    include=_FILES,
                    max_workers=2,
                )
                self.assertFalse(result.baseline_green)
                self.assertEqual(result.baseline_tests_run, 1)
                self.assertEqual(result.inconclusive, len(mutations))
                self.assertTrue(all(item.duration_seconds is None for item in result.witnesses))
                self.assertEqual(result.source_sha256, result.restored_source_sha256)
                self.assertEqual(run.call_count, 1)

    def test_timeouts_do_not_stop_remaining_attempts(self) -> None:
        run = witness._run

        def expire_one(command, cwd, cache, **kwargs):
            if command == _COMMAND and b"return 1\n" in (cwd / self.source.name).read_bytes():
                raise TimeoutExpired(command, 1, output="partial test output")
            return run(command, cwd, cache, **kwargs)

        with mock.patch.object(witness, "_run", side_effect=expire_one):
            result = gz_mutation_witness.run_parallel_mutation_sweep(
                self.root,
                self.source.name,
                [_mutation("1"), _mutation("7")],
                _COMMAND,
                include=_FILES,
                max_workers=1,
            )
        self.assertEqual([item.outcome for item in result.witnesses], ["inconclusive", "survived"])
        self.assertIn("partial test output", result.witnesses[0].output_tail)

    def test_reports_each_copy_when_multiple_workers_fail_containment(self) -> None:
        run = witness._run
        barrier = Barrier(2, timeout=10)
        retained: list[Path] = []
        lock = Lock()

        def fail_workers(command, cwd, cache, **kwargs):
            if command != _COMMAND:
                with lock:
                    retained.extend((cwd, cache))
                barrier.wait()
                raise ContainmentError("shutdown uncertain")
            return run(command, cwd, cache, **kwargs)

        try:
            with (
                mock.patch.object(witness, "_run", side_effect=fail_workers),
                self.assertRaises(ContainmentError) as raised,
            ):
                gz_mutation_witness.run_parallel_mutation_sweep(
                    self.root,
                    self.source.name,
                    [_mutation("1")] * 5,
                    _COMMAND,
                    include=_FILES,
                    max_workers=2,
                )
            self.assertEqual(len(set(retained)), 4)
            notes = "\n".join(raised.exception.__notes__)
            for path in retained:
                self.assertTrue(path.is_dir())
                self.assertIn(str(path), notes)
            self.assertEqual(self.source.read_bytes(), _SOURCE.encode())
        finally:
            for path in retained:
                if path.exists():
                    rmtree(path)

    def test_interrupt_cancels_running_children_and_unstarted_attempts(self) -> None:
        heartbeat_root = Path(self.enterContext(TemporaryDirectory()))
        heartbeat_command = (
            "import sys,time\nfrom pathlib import Path\n"
            "heartbeat = Path(sys.argv[1])\n"
            "for tick in range(200):\n"
            "    heartbeat.write_text(str(tick))\n"
            "    time.sleep(0.03)\n"
        )
        test = _TEST.replace(
            "import unittest", "import subprocess\nimport sys\nimport time\nimport unittest"
        ).replace(
            '        Path("visited").touch()',
            "        if score() != 10:\n"
            f"            heartbeat = Path({str(heartbeat_root)!r}) / Path.cwd().name\n"
            f'            subprocess.Popen([sys.executable, "-c", {heartbeat_command!r}, str(heartbeat)])\n'
            "            time.sleep(3)",
        )
        (self.root / "test_subject.py").write_text(test, encoding="utf-8")
        run = witness._run
        lock = Lock()
        started: list[tuple[Path, Path]] = []
        naturally_finished: list[Path] = []

        def observe(command, cwd, cache, **kwargs):
            if command != _COMMAND or (cwd / self.source.name).read_bytes() == _SOURCE.encode():
                return run(command, cwd, cache, **kwargs)
            with lock:
                started.append((cwd, cache))
            result = run(command, cwd, cache, **kwargs)
            with lock:
                naturally_finished.append(cwd)
            return result

        def interrupt_when_running(futures):
            deadline = monotonic() + 12
            while monotonic() < deadline:
                with lock:
                    if len(started) == 2 and all(
                        (heartbeat_root / cwd.name).exists() for cwd, _ in started
                    ):
                        raise KeyboardInterrupt
                sleep(0.01)
            self.fail("Two mutant subprocesses did not start")

        with (
            mock.patch.object(witness, "_run", side_effect=observe),
            mock.patch.object(parallel_sweep, "as_completed", side_effect=interrupt_when_running),
            self.assertRaises(KeyboardInterrupt),
        ):
            gz_mutation_witness.run_parallel_mutation_sweep(
                self.root,
                self.source.name,
                [_mutation("1")] * 5,
                _COMMAND,
                include=_FILES,
                max_workers=2,
            )
        self.assertEqual(len(started), 2)
        self.assertEqual(naturally_finished, [])
        self.assertTrue(all(not cwd.exists() and not cache.exists() for cwd, cache in started))
        heartbeats = [heartbeat_root / cwd.name for cwd, _ in started]
        final_ticks = [path.read_bytes() for path in heartbeats]
        sleep(0.15)
        self.assertEqual([path.read_bytes() for path in heartbeats], final_ticks)
        self.assertEqual(self.source.read_bytes(), _SOURCE.encode())

    def test_interrupt_during_submission_never_starts_an_untracked_worker(self) -> None:
        worker_started = Event()
        open_copy = copied_project
        submit = parallel_sweep.ThreadPoolExecutor.submit
        calls = 0

        def record_copy(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls > 1:
                worker_started.set()
            return open_copy(*args, **kwargs)

        def interrupt_after_submit(pool, function, *args, **kwargs):
            submit(pool, function, *args, **kwargs)
            worker_started.wait(timeout=1)
            raise KeyboardInterrupt

        with (
            mock.patch.object(parallel_sweep, "copied_project", side_effect=record_copy),
            mock.patch.object(parallel_sweep.ThreadPoolExecutor, "submit", interrupt_after_submit),
            self.assertRaises(KeyboardInterrupt),
        ):
            gz_mutation_witness.run_parallel_mutation_sweep(
                self.root,
                self.source.name,
                [_mutation("1")],
                _COMMAND,
                include=_FILES,
                max_workers=2,
            )
        self.assertEqual(calls, 1)
