"""Local execution and the lifetime of an attempt's bytecode cache."""

import locale
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event
from typing import Protocol

from gz_mutation_witness.executables import resolve_argv
from gz_mutation_witness.run_contract import CommandResult, ContainmentError

DEFAULT_RUN_TIMEOUT_SECONDS = 600
_SHUTDOWN_TIMEOUT = 5.0
_CANCELLATION_POLL_SECONDS = 0.05


class _AttemptCancelled(Exception):
    """Stop a worker without reporting a verdict for the interrupted attempt."""


class _CaptureFile(Protocol):
    """File-backed child output that can be read without waiting for EOF."""

    def fileno(self) -> int:
        """Expose a descriptor for child redirection and the size snapshot."""
        ...

    def seek(self, offset: int, /) -> int:
        """Rewind the capture so reads start before the child-written bytes."""
        ...

    def read(self, size: int, /) -> bytes:
        """Read at most the captured size, even if a failed shutdown left a writer."""
        ...


class LocalExecutionSession:
    """Keep the cache until all commands have finished or been stopped."""

    def __init__(
        self, cwd: Path, runner: Callable[[list[str], Path, Path], subprocess.CompletedProcess[str]]
    ) -> None:
        self._cwd = cwd
        self._runner = runner
        self.cache_path = Path(tempfile.mkdtemp())
        self.cleanup_diagnostic = ""

    def __enter__(self) -> LocalExecutionSession:
        return self

    def __exit__(self, exc_type, error, traceback) -> None:
        if isinstance(error, ContainmentError):
            error.add_note(
                f"Bytecode cache retained because shutdown is uncertain: {self.cache_path}"
            )
            return
        try:
            shutil.rmtree(self.cache_path)
        except OSError as cleanup_error:
            self.cleanup_diagnostic = f"Could not remove bytecode cache: {cleanup_error}"
            if error is not None:
                error.add_note(self.cleanup_diagnostic)

    def run(self, command: list[str]) -> CommandResult:
        try:
            result = self._runner(command, self._cwd, self.cache_path)
        except subprocess.TimeoutExpired as error:
            output = []
            for stream in (error.stdout, error.stderr):
                if isinstance(stream, bytes):
                    stream = stream.decode(errors="replace")
                output.append(stream or "")
            return CommandResult(None, "".join(output))
        return CommandResult(result.returncode, (result.stdout or "") + (result.stderr or ""))


if sys.platform != "win32":

    def _stop_process_group(pid: int) -> None:
        try:
            os.killpg(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            # Darwin can deny a signal to an unreaped group. Confirm separately.
            if sys.platform != "darwin":
                raise

    def _wait_for_process_group(pid: int) -> None:
        deadline = time.monotonic() + _SHUTDOWN_TIMEOUT
        denied: PermissionError | None = None
        while time.monotonic() < deadline:
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return
            except PermissionError as error:
                if sys.platform != "darwin":
                    raise
                denied = error
            if sys.platform == "linux" and _only_zombies(pid, Path("/proc")):
                return
            if sys.platform == "darwin" and _darwin_group_exited(pid):
                return
            time.sleep(0.01)
        raise TimeoutError(f"Process group {pid} did not exit") from denied


def _darwin_group_exited(group: int) -> bool:
    """Confirm that every remaining Darwin group member has exited."""
    import ctypes

    libproc = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
    list_members = libproc.proc_listpgrppids
    list_members.argtypes = (ctypes.c_int, ctypes.c_void_p, ctypes.c_int)
    process_info = libproc.proc_pidinfo
    process_info.argtypes = (
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_uint64,
        ctypes.c_void_p,
        ctypes.c_int,
    )
    capacity = list_members(group, None, 0)
    if capacity <= 0:
        return False
    members = (ctypes.c_int * capacity)()
    buffer_size = ctypes.sizeof(members)

    def snapshot() -> set[int] | None:
        ctypes.set_errno(0)
        count = list_members(group, members, buffer_size)
        if not 0 <= count < capacity or ctypes.get_errno():
            return None
        return set(members[:count])

    initial = snapshot()
    if initial is None:
        return False
    if not initial:
        return True

    # Darwin's proc_bsdshortinfo contains sixteen 32-bit words, with the
    # process status in word 3. A nonzero arg asks libproc to include zombies.
    info = (ctypes.c_uint32 * 16)()
    short_bsd_info = 13  # PROC_PIDT_SHORTBSDINFO in sys/proc_info.h
    zombie = 5  # SZOMB in sys/proc.h
    info_size = ctypes.sizeof(info)
    exited = {
        pid
        for pid in initial
        if process_info(pid, short_bsd_info, 1, info, info_size) == info_size
        and info[2] == group
        and info[3] == zombie
    }
    # A live member could fork or exit during the status reads. Require a
    # fresh, complete membership snapshot to contain only confirmed zombies.
    remaining = snapshot()
    return remaining is not None and remaining <= exited


def _only_zombies(group: int, proc: Path) -> bool:
    """A Linux process group can persist after exit while its zombies await reaping."""
    group_id = str(group).encode()
    found = False
    try:
        for entry in proc.iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                stat = (entry / "stat").read_bytes()
            except FileNotFoundError, ProcessLookupError:
                continue
            # The command name in parentheses can itself contain spaces or ')'.
            fields = stat.rpartition(b") ")[2].split()
            if len(fields) < 3:
                return False
            if fields[2] == group_id:
                if fields[0] != b"Z":
                    return False
                found = True
    except OSError:
        return False
    return found


def _capture(
    process: subprocess.Popen[bytes],
    argv: list[str],
    timeout: float,
    stop: Callable[[], None],
    confirm: Callable[[], None],
    stdout_file: _CaptureFile,
    stderr_file: _CaptureFile,
    cancellation: Event | None = None,
) -> subprocess.CompletedProcess[str]:
    failure: BaseException | None = None
    try:
        if cancellation is None:
            process.wait(timeout=timeout)
        else:
            _wait_with_cancellation(process, argv, timeout, cancellation)
    except BaseException as error:
        failure = error

    encoding = "utf-8" if sys.flags.utf8_mode else locale.getencoding()
    try:
        stop()
        if failure is not None:
            process.wait(timeout=_SHUTDOWN_TIMEOUT)
        confirm()
    except (OSError, subprocess.TimeoutExpired) as error:
        containment = ContainmentError(f"Could not confirm test process shutdown: {error}")
        if failure is not None:
            containment.add_note(str(failure))
        try:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=_SHUTDOWN_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as direct_error:
            containment.add_note(f"Could not stop the direct child: {direct_error}")
        try:
            partial = _read_output(stdout_file, encoding) + _read_output(stderr_file, encoding)
            if partial:
                containment.add_note(f"Captured output: {partial}")
        except OSError as output_error:
            containment.add_note(f"Could not read the captured output: {output_error}")
        raise containment from error

    stdout = _read_output(stdout_file, encoding)
    stderr = _read_output(stderr_file, encoding)
    if isinstance(failure, subprocess.TimeoutExpired):
        raise subprocess.TimeoutExpired(argv, timeout, output=stdout, stderr=stderr) from failure
    if failure is not None:
        raise failure
    assert process.returncode is not None
    return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def _wait_with_cancellation(
    process: subprocess.Popen[bytes], argv: list[str], timeout: float, cancellation: Event
) -> None:
    deadline = time.monotonic() + timeout
    while not cancellation.is_set():
        if process.poll() is not None:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(argv, timeout)
        cancellation.wait(min(remaining, _CANCELLATION_POLL_SECONDS))
    raise _AttemptCancelled


def _read_output(stream: _CaptureFile, encoding: str) -> str:
    # A failed containment check can leave a writer. Read one bounded snapshot.
    size = os.fstat(stream.fileno()).st_size
    stream.seek(0)
    text = stream.read(size).decode(encoding, errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def run_command(
    command: list[str],
    cwd: Path,
    cache_path: Path,
    timeout: float,
    extra_env: dict[str, str] | None = None,
    pythonpath_prefix: str | None = None,
    *,
    cancellation: Event | None = None,
) -> subprocess.CompletedProcess[str]:
    """Capture a command and shut down its managed descendants before returning."""
    env = {**os.environ, **(extra_env or {})}
    if pythonpath_prefix:
        inherited = env.get("PYTHONPATH")
        env["PYTHONPATH"] = os.pathsep.join(p for p in (pythonpath_prefix, inherited) if p)
    env["PYTHONPYCACHEPREFIX"] = str(cache_path)
    argv = resolve_argv(command)
    if cancellation is not None and cancellation.is_set():
        raise _AttemptCancelled
    # A descendant can hold its output handles open after the command exits.
    # Regular files let shutdown proceed without waiting on pipe readers.
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        if sys.platform == "win32":
            from gz_mutation_witness.windows_job import WindowsJob

            with WindowsJob() as job:
                process = job.start(argv, cwd, env, stdout.fileno(), stderr.fileno())
                return _capture(
                    process, argv, timeout, job.stop, job.confirm, stdout, stderr, cancellation
                )

        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        return _capture(
            process,
            argv,
            timeout,
            lambda: _stop_process_group(process.pid),
            lambda: _wait_for_process_group(process.pid),
            stdout,
            stderr,
            cancellation,
        )


def run_isolated(
    command: list[str],
    cwd: Path,
    pycache_prefix: Path,
    extra_env: dict[str, str] | None = None,
    pythonpath_prefix: str | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run a command with bounded process lifetime and a caller-owned bytecode cache.

    A nonzero exit returns normally. A confirmed timeout raises
    `subprocess.TimeoutExpired` with captured output. Retain the cache and
    report its path if `ContainmentError` leaves shutdown uncertain.
    """
    return run_command(
        command, cwd, pycache_prefix, DEFAULT_RUN_TIMEOUT_SECONDS, extra_env, pythonpath_prefix
    )
