"""Test workspace ownership and the source writes made by a copied sweep."""

import os
import shutil
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import mock

from gz_mutation_witness import ContainmentError, Mutation, copied_project, witness

_SOURCE = "def guard():\n    return True\n"
_TEST = r"""import unittest
from pathlib import Path
import subject

class TestSubject(unittest.TestCase):
    def test_guard(self):
        self.assertEqual(Path(subject.__file__).resolve().parent, Path.cwd().resolve())
        with Path('runs').open('a', encoding='utf-8') as stream:
            stream.write('run\n')
        self.assertTrue(subject.guard())
"""
_COMMAND = [sys.executable, "-m", "unittest", "-v", "test_subject"]
_FILES = ["subject.py", "test_subject.py"]
_KILL = Mutation(
    find="return True", replace="return False", label="kill", expected_tests=["test_guard"]
)


def _snapshot(root: Path) -> dict[Path, bytes | None]:
    return {
        path.relative_to(root): path.read_bytes() if path.is_file() else None
        for path in root.rglob("*")
    }


class TestCopiedProject(unittest.TestCase):
    def setUp(self) -> None:
        self.original = Path(self.enterContext(TemporaryDirectory())).resolve()
        (self.original / "subject.py").write_text(_SOURCE, encoding="utf-8", newline="\n")
        (self.original / "test_subject.py").write_text(_TEST, encoding="utf-8")

    def test_copies_only_selected_content_and_cleans_up_on_failure(self) -> None:
        fixtures = self.original / "fixtures"
        fixtures.mkdir()
        (fixtures / "keep").write_bytes(b"keep")
        (fixtures / "omit").write_bytes(b"omit")
        (fixtures / ".git").write_bytes(b"gitdir: elsewhere")
        (fixtures / ".venv").mkdir()
        (fixtures / "__pycache__").mkdir()
        with (
            self.assertRaisesRegex(RuntimeError, "caller failure"),
            copied_project(self.original, include=["fixtures"], exclude=["fixtures/omit"]) as first,
            copied_project(self.original, include=["fixtures"]) as second,
        ):
            self.assertEqual(
                list((first.root / "fixtures").iterdir()), [first.root / "fixtures/keep"]
            )
            (first.root / "fixtures/keep").write_bytes(b"changed")
            self.assertEqual((second.root / "fixtures/keep").read_bytes(), b"keep")
            self.assertFalse((first.root / "subject.py").exists())
            first_root = first.root
            second_root = second.root
            raise RuntimeError("caller failure")
        self.assertFalse(first_root.exists())
        self.assertFalse(second_root.exists())

    def test_interrupt_during_removal_finishes_cleanup_and_propagates(self) -> None:
        remove_tree = shutil.rmtree
        interrupt = KeyboardInterrupt()
        interrupted = False

        def remove_with_interrupt(root: Path) -> None:
            nonlocal interrupted
            if not interrupted:
                interrupted = True
                (root / "subject.py").unlink()
                raise interrupt
            remove_tree(root)

        with (
            mock.patch.object(shutil, "rmtree", side_effect=remove_with_interrupt),
            self.assertRaises(KeyboardInterrupt) as observed,
            copied_project(self.original, include=_FILES) as copy,
        ):
            self.addCleanup(remove_tree, copy.root, ignore_errors=True)

        self.assertIs(observed.exception, interrupt)
        self.assertFalse(copy.root.exists())
        self.assertEqual((self.original / "subject.py").read_bytes(), _SOURCE.encode())

    def test_rejects_escaping_copy_inputs_and_sources(self) -> None:
        for path in ("../elsewhere", str(self.original / "subject.py")):
            with (
                self.subTest(path=path),
                self.assertRaises(ValueError),
                copied_project(self.original, include=[path]),
            ):
                self.fail("accepted an escaping copy input")
        with (
            copied_project(self.original, include=_FILES) as copy,
            self.assertRaises(ValueError),
        ):
            copy.run_sweep("../subject.py", [], _COMMAND)

    def test_rejects_a_temp_parent_inside_a_case_aliased_original(self) -> None:
        nested = self.original / "Temporary"
        nested.mkdir()
        alias = self.original.with_name(self.original.name.upper())
        if not alias.exists() or alias == self.original:
            self.skipTest("requires a case alias that resolves differently as a Path")
        with (
            mock.patch("tempfile.gettempdir", return_value=str(nested)),
            self.assertRaises(ValueError),
            copied_project(alias, include=["subject.py"]),
        ):
            self.fail("created a temporary copy inside the original")

    def test_skips_explicit_entries_beneath_an_omitted_path(self) -> None:
        (self.original / ".git").write_bytes(b"gitdir: elsewhere")
        (self.original / "excluded").write_bytes(b"not a directory")
        with copied_project(
            self.original,
            include=["subject.py", ".git/config", "excluded/child"],
            exclude=["excluded"],
        ) as copy:
            self.assertEqual(list(copy.root.iterdir()), [copy.root / "subject.py"])

    def test_rejects_names_that_alias_in_the_copy(self) -> None:
        temporary_root = Path(self.enterContext(TemporaryDirectory()))
        probe = temporary_root / "CaseProbe"
        probe.touch()
        if not probe.with_name("caseprobe").exists():
            self.skipTest("requires a case-insensitive destination")
        first = self.original / "Fixtures"
        first.mkdir()
        second = self.original / "fixtures"
        second.mkdir(exist_ok=True)
        (first / "alpha").write_bytes(b"first")
        (second / "beta").write_bytes(b"second")
        with (
            mock.patch("tempfile.gettempdir", return_value=str(temporary_root)),
            self.assertRaises(FileExistsError),
            copied_project(self.original, include=["Fixtures/alpha", "fixtures/beta"]),
        ):
            self.fail("merged two selected paths with conflicting spellings")

    def test_rejects_included_symlinks(self) -> None:
        link = self.original / "link.py"
        try:
            link.symlink_to(self.original / "subject.py")
        except OSError as error:
            self.skipTest(f"symlink creation unavailable: {error}")
        with self.assertRaises(OSError), copied_project(self.original, include=["link.py"]):
            self.fail("copied a symlink")

    def test_rejects_special_files_in_an_included_directory(self) -> None:
        if sys.platform == "win32":
            self.skipTest("POSIX named pipe")
        fixtures = self.original / "fixtures"
        fixtures.mkdir()
        os.mkfifo(fixtures / "pipe")
        with self.assertRaises(OSError), copied_project(self.original, include=["fixtures"]):
            self.fail("copied a named pipe")

    def test_invalid_and_killed_mutants_leave_the_original_tree_intact(self) -> None:
        original = _snapshot(self.original)
        invalid = Mutation(find="return True", replace="return (", label="invalid")
        with copied_project(self.original, include=_FILES) as copy:
            probe = copy.run_sweep("subject.py", [], _COMMAND)
            self.assertTrue(probe.baseline_green)
            self.assertEqual(_snapshot(self.original), original)
            result = copy.run_sweep("subject.py", [invalid, _KILL], _COMMAND)
            self.assertEqual(result.source, "subject.py")
            self.assertEqual([item.outcome for item in result.witnesses], ["invalid", "killed"])
            self.assertEqual((copy.root / "runs").read_text().splitlines(), ["run"] * 3)
            self.assertEqual(_snapshot(self.original), original)
            copy_root = copy.root
        self.assertFalse(copy_root.exists())

    def test_rechecks_links_before_mutation_and_restoration(self) -> None:
        original_source = self.original / "sentinel.py"
        for when in (True, False):
            with self.subTest(replace_during_baseline=when):
                original_source.write_bytes(b"original file outside the copy\n")
                modified = _TEST.replace(
                    "        self.assertTrue(subject.guard())",
                    f"        if subject.guard() is {when}:\n"
                    "            Path('subject.py').unlink()\n"
                    f"            Path('subject.py').hardlink_to({str(original_source)!r})\n"
                    "        self.assertTrue(subject.guard())",
                )
                (self.original / "test_subject.py").write_text(modified, encoding="utf-8")
                original = _snapshot(self.original)
                with copied_project(self.original, include=_FILES) as copy:
                    with self.assertRaises(OSError) as raised:
                        copy.run_sweep("subject.py", [_KILL], _COMMAND)
                    self.assertIn("subject.py", str(raised.exception))
                self.assertEqual(_snapshot(self.original), original)

    def test_caught_containment_failure_retains_and_disables_copy(self) -> None:
        with copied_project(self.original, include=_FILES) as copy:
            self.addCleanup(shutil.rmtree, copy.root)

            run = witness._run

            def fail_on_compile(command: list[str], cwd: Path, cache: Path):
                if command == _COMMAND:
                    return run(command, cwd, cache)
                self.addCleanup(shutil.rmtree, cache)
                raise ContainmentError("shutdown")

            with (
                mock.patch.object(witness, "_run", side_effect=fail_on_compile),
                self.assertRaises(ContainmentError) as raised,
            ):
                copy.run_sweep("subject.py", [_KILL], _COMMAND)
            self.assertIn(str(copy.root), " ".join(raised.exception.__notes__))
            with self.assertRaises(RuntimeError):
                copy.run_sweep("subject.py", [], _COMMAND)
        self.assertEqual(
            (copy.root / "subject.py").read_bytes(), b"def guard():\n    return False\n"
        )
        self.assertEqual((self.original / "subject.py").read_text(), _SOURCE)

    def test_rejects_overlap_before_the_second_command_can_launch(self) -> None:
        entered = Event()
        resume = Event()
        run = witness._run

        def pause(command: list[str], cwd: Path, cache: Path):
            entered.set()
            if not resume.wait(10):
                raise TimeoutError("first sweep was not released")
            return run(command, cwd, cache)

        with (
            copied_project(self.original, include=_FILES) as copy,
            ThreadPoolExecutor(max_workers=1) as executor,
            mock.patch.object(witness, "_run", side_effect=pause) as calls,
        ):
            first = executor.submit(copy.run_sweep, "subject.py", [], _COMMAND)
            try:
                self.assertTrue(entered.wait(10))
                with self.assertRaises(RuntimeError):
                    copy.run_sweep("subject.py", [], _COMMAND)
                self.assertEqual(calls.call_count, 1)
            finally:
                resume.set()
            self.assertTrue(first.result(timeout=10).baseline_green)
