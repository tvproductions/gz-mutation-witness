"""Local workspace copies for sweeps that must leave the original tree untouched."""

import os
import shutil
import stat
import tempfile
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass
from os import stat_result
from pathlib import Path
from threading import Lock

from gz_mutation_witness.run_contract import ContainmentError
from gz_mutation_witness.witness import Mutation, MutationSweep, _sweep

_OMITTED_NAMES = frozenset({".git", ".venv", "__pycache__"})


def _relative_path(value: str | Path) -> Path:
    path = Path(value)
    if path.anchor or not path.parts or ".." in path.parts:
        raise ValueError(f"Expected a path inside the project: {value}")
    if os.name == "nt" and any(os.path.isreserved(part) for part in path.parts):
        raise ValueError(f"Invalid Windows project path: {value}")
    return path


def _entry(path: Path) -> stat_result:
    entry = path.lstat()
    if stat.S_ISLNK(entry.st_mode) or (
        getattr(entry, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise OSError(f"Project workspace refuses a link or reparse point: {path}")
    return entry


def _check_parents(root: Path, relative: Path) -> None:
    for directory in reversed(relative.parents):
        parent = root / directory
        if not stat.S_ISDIR(_entry(parent).st_mode):
            raise NotADirectoryError(parent)


def _selected(relative: Path, excluded: frozenset[Path]) -> bool:
    return excluded.isdisjoint((relative, *relative.parents)) and all(
        part.lower() not in _OMITTED_NAMES for part in relative.parts
    )


def _reject_name_collision(path: Path) -> None:
    if path.exists() and all(entry.name != path.name for entry in path.parent.iterdir()):
        raise FileExistsError(f"Project paths collide in the temporary filesystem: {path}")


def _make_directory(path: Path) -> None:
    _reject_name_collision(path)
    path.mkdir(exist_ok=True)


def _copy_entry(original: Path, target: Path, relative: Path, excluded: frozenset[Path]) -> None:
    source = original / relative
    entry = _entry(source)
    destination = target / relative
    if stat.S_ISDIR(entry.st_mode):
        _make_directory(destination)
        for child in source.iterdir():
            child_path = relative / child.name
            if _selected(child_path, excluded):
                _copy_entry(original, target, child_path, excluded)
    elif stat.S_ISREG(entry.st_mode):
        _reject_name_collision(destination)
        shutil.copyfile(source, destination)
        if entry.st_mode & 0o111:
            destination.chmod(stat.S_IMODE(destination.stat().st_mode) | (entry.st_mode & 0o111))
    else:
        raise OSError(f"Project workspace refuses a special file: {source}")


@dataclass(frozen=True)
class _CopiedSource:
    root: Path
    relative: Path

    def _validated_path(self) -> Path:
        _check_parents(self.root, self.relative)
        path = self.root / self.relative
        entry = _entry(path)
        if not stat.S_ISREG(entry.st_mode) or entry.st_nlink != 1:
            raise OSError(f"Sweep source must be a regular file with one hard link: {path}")
        return path

    def read_bytes(self) -> bytes:
        return self._validated_path().read_bytes()

    def write_bytes(self, data: bytes) -> int:
        return self._validated_path().write_bytes(data)


class CopiedProject:
    """The temporary workspace yielded by `copied_project`."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._active = Lock()
        self._closed = False
        self._retain = False

    @property
    def root(self) -> Path:
        """The working directory available to consumers until the context exits."""
        return self._root

    def run_sweep(
        self, source: str | Path, mutations: list[Mutation], command: list[str]
    ) -> MutationSweep:
        """Run one sweep against a copy-relative source and return its observations."""
        if not self._active.acquire(blocking=False):
            raise RuntimeError("A sweep is already active in this project copy")
        try:
            if self._closed or self._retain:
                raise RuntimeError("This project copy is no longer available for sweeps")
            relative = _relative_path(source)
            result = _sweep(
                self.root,
                self.root / relative,
                _CopiedSource(self.root, relative),
                mutations,
                command,
                restore_after_containment=False,
            )
            return result.model_copy(update={"source": relative.as_posix()})
        except ContainmentError as error:
            self._retain_after(error)
            raise
        finally:
            self._active.release()

    def _retain_after(self, error: ContainmentError) -> None:
        self._retain = True
        error.add_note(f"Project copy retained after containment failure: {self.root}")

    def _close(self) -> None:
        with self._active:
            self._closed = True
            if not self._retain:
                try:
                    shutil.rmtree(self.root)
                except KeyboardInterrupt as interrupt:
                    # A partial removal is safe to retry before delivering Ctrl-C.
                    try:
                        shutil.rmtree(self.root)
                    except FileNotFoundError:
                        pass
                    except (OSError, KeyboardInterrupt) as cleanup_error:
                        interrupt.add_note(
                            f"Could not finish removing project copy {self.root}: {cleanup_error}"
                        )
                    raise


@contextmanager
def copied_project(
    project_root: Path, *, include: Iterable[str | Path], exclude: Iterable[str | Path] = ()
) -> Generator[CopiedProject]:
    """Copy selected project inputs and own the temporary workspace's lifetime.

    Use trusted commands with imports, arguments and relative writes aimed at
    the copy. The workspace does not sandbox command access to other paths.
    """
    original = project_root.resolve(strict=True)
    included = tuple(_relative_path(path) for path in include)
    excluded = frozenset(_relative_path(path) for path in exclude)
    if not original.is_dir():
        raise NotADirectoryError(original)
    temporary_root = Path(tempfile.gettempdir()).resolve(strict=True)
    if any(parent.samefile(original) for parent in (temporary_root, *temporary_root.parents)):
        raise ValueError(f"Project copy must be outside the original project: {original}")
    workspace = CopiedProject(
        Path(tempfile.mkdtemp(prefix="gz-mutation-witness-", dir=temporary_root))
    )
    try:
        for entry in included:
            if _selected(entry, excluded):
                _check_parents(original, entry)
                for parent in reversed(entry.parents):
                    if parent.parts:
                        _make_directory(workspace.root / parent)
                _copy_entry(original, workspace.root, entry, excluded)
        yield workspace
    except BaseException as error:
        try:
            workspace._close()
        except OSError as cleanup_error:
            error.add_note(f"Could not remove project copy {workspace.root}: {cleanup_error}")
        raise
    else:
        workspace._close()
