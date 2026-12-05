"""Run one mutation sweep across independent copies of a project."""

import hashlib
import os
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from contextlib import AbstractContextManager
from functools import partial
from pathlib import Path
from threading import Event, Lock
from time import perf_counter

from gz_mutation_witness import witness
from gz_mutation_witness.copied_workspace import (
    CopiedProject,
    _CopiedSource,
    _relative_path,
    copied_project,
)
from gz_mutation_witness.local_execution import _AttemptCancelled
from gz_mutation_witness.run_contract import ContainmentError
from gz_mutation_witness.witness import Mutation, MutationSweep, MutationWitness

type _OpenCopy = Callable[[], AbstractContextManager[CopiedProject]]
type _WorkerResults = dict[int, MutationWitness]


def run_parallel_mutation_sweep(
    project_root: Path,
    source: str | Path,
    mutations: list[Mutation],
    command: list[str],
    *,
    include: Iterable[str | Path],
    exclude: Iterable[str | Path] = (),
    max_workers: int | None = None,
) -> MutationSweep:
    """Run same-file mutants in separate worker copies and return input-order results.

    The command must work from any copy and produce independent verdicts.
    Keep project inputs stable throughout the sweep. Each worker owns one
    copy and the baseline runs once in its own copy.
    """
    started = perf_counter()
    if max_workers is None:
        max_workers = os.process_cpu_count() or 1
    elif not isinstance(max_workers, int) or isinstance(max_workers, bool) or max_workers < 1:
        raise ValueError("max_workers must be a positive integer")

    relative = _relative_path(source)
    open_copy = partial(
        copied_project,
        project_root.resolve(strict=True),
        include=tuple(include),
        exclude=tuple(exclude),
    )
    with open_copy() as copy:
        source_io = _CopiedSource(copy.root, relative)
        original_bytes = source_io.read_bytes()
        original = original_bytes.decode("utf-8")
        try:
            baseline = witness._run_baseline(copy.root, command)
        except ContainmentError as error:
            copy._retain_after(error)
            raise
        if source_io.read_bytes() != original_bytes:
            raise OSError(f"Baseline changed the sweep source: {relative}")

    source_digest = hashlib.sha256(original_bytes).hexdigest()
    if baseline.green and mutations:
        witnesses = _run_workers(
            open_copy, relative, original_bytes, original, command, baseline, mutations, max_workers
        )
    else:
        witnesses = [witness._blocked_witness(mutation) for mutation in mutations]
    return witness._sweep_result(
        relative.as_posix(), source_digest, source_digest, baseline, witnesses, started
    )


def _run_workers(
    open_copy: _OpenCopy,
    relative: Path,
    original_bytes: bytes,
    original: str,
    command: list[str],
    baseline: witness._BaselineObservation,
    mutations: list[Mutation],
    max_workers: int,
) -> list[MutationWitness]:
    remaining = iter(enumerate(mutations))
    dispatch_lock = Lock()
    submitted = Event()
    stopped = Event()
    cancellation = Event()
    runner = partial(witness._run, cancellation=cancellation)

    def assignments() -> Iterator[tuple[int, Mutation]]:
        while True:
            with dispatch_lock:
                item = None if stopped.is_set() else next(remaining, None)
            if item is None:
                return
            yield item

    def worker() -> _WorkerResults:
        submitted.wait()
        if stopped.is_set():
            return {}
        try:
            with open_copy() as copy:
                source_io = _CopiedSource(copy.root, relative)
                if source_io.read_bytes() != original_bytes:
                    raise OSError(f"Worker source differs from baseline: {relative}")
                attempt = partial(
                    witness._timed_attempt,
                    source=copy.root / relative,
                    source_io=source_io,
                    original_bytes=original_bytes,
                    original=original,
                    cwd=copy.root,
                    command=command,
                    baseline=baseline,
                    runner=runner,
                )
                try:
                    results = {index: attempt(mutation) for index, mutation in assignments()}
                except ContainmentError as error:
                    stopped.set()
                    copy._retain_after(error)
                    raise
                except BaseException as error:
                    stopped.set()
                    witness._restore_after_failure(source_io, original_bytes, error)
                    raise
                if source_io.read_bytes() != original_bytes:
                    raise OSError(f"Worker source was not restored: {relative}")
                return results
        except BaseException:
            stopped.set()
            raise

    workers = min(max_workers, len(mutations))
    futures: list[Future[_WorkerResults]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        try:
            try:
                for _ in range(workers):
                    futures.append(pool.submit(worker))
            except BaseException:
                stopped.set()
                raise
            finally:
                # A worker can start before submit() returns its future to the caller.
                submitted.set()
            return _collect(futures)
        except KeyboardInterrupt as interrupt:
            stopped.set()
            cancellation.set()
            _drain_interrupted(futures, interrupt)
            raise


def _collect(futures: list[Future[_WorkerResults]]) -> list[MutationWitness]:
    observations: _WorkerResults = {}
    failure: Exception | None = None
    for future in as_completed(futures):
        try:
            observations.update(future.result())
        except Exception as error:
            if failure is None:
                failure = error
            else:
                failure.add_note(f"Another worker failed: {error}")
                for note in getattr(error, "__notes__", ()):
                    failure.add_note(note)
    if failure is not None:
        raise failure
    return [observations[index] for index in sorted(observations)]


def _drain_interrupted(futures: list[Future[_WorkerResults]], interrupt: KeyboardInterrupt) -> None:
    for future in futures:
        future.cancel()
    for future in futures:
        if future.cancelled():
            continue
        while True:
            try:
                error = future.exception()
            except KeyboardInterrupt:
                continue
            break
        if error is not None:
            if not isinstance(error, _AttemptCancelled):
                interrupt.add_note(f"Worker recovery failed: {error}")
            for note in getattr(error, "__notes__", ()):
                interrupt.add_note(note)
