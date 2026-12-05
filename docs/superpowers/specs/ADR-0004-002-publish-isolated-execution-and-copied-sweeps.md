# ADR-0004, edition 2 · Publish isolated execution and copied sweeps

Proposed 2026-12-04 for [issue #10](https://github.com/tvproductions/gz-mutation-witness/issues/10)
and the [1.0 PRD](../../prd/PRD-1.0.0.md#release-scope). It builds on
[ADR-0003, edition 2](../../decisions/ADR-0003-002-separate-sweep-policy-from-infrastructure.md),
which assigns subprocess and filesystem effects to adapters and grading to the
sweep. Same-file parallelism in #3 is a later use of the copy boundary.
This edition revises the [original proposal](ADR-0004-001-publish-isolated-execution-and-copied-sweeps.md)
following review of write safety, caller-owned caches, and copy reuse.

## Proposed public contract

- `run_isolated(command, cwd, pycache_prefix, extra_env=None, pythonpath_prefix=None)`
  returns `subprocess.CompletedProcess[str]` with separate stdout and stderr,
  including on a nonzero exit. It uses the existing managed process lifetime
  and 600-second command bound. After confirmed shutdown, a timeout raises
  `subprocess.TimeoutExpired` with captured output. `ContainmentError` is public
  for launch or shutdown failures involving containment. The caller supplies
  and owns the dedicated cache path. The runner sets `PYTHONPYCACHEPREFIX` to
  that path, layers `extra_env` over the inherited environment, and prepends
  `pythonpath_prefix` to the resulting `PYTHONPATH`. A caller may share a cache
  across related commands. Its cache scope must retain the cache and report
  its path when `ContainmentError` leaves shutdown uncertain. The caller can
  release it after normal completion or a timeout with confirmed shutdown.
- `copied_project(project_root, *, include, exclude=())` is a context manager
  that creates and owns one temporary project copy. It yields an object with
  `root` and `run_sweep(source, mutations, command) -> MutationSweep`. The
  application delegates the sweep to the existing engine, which runs the
  baseline and each mutation from the copy, with an attempt-local bytecode
  cache. `source` is relative to the copy root. `MutationSweep.source` records
  that relative path so the result remains meaningful after cleanup. Callers
  can use an empty mutation list for a baseline probe and group several sweeps
  in one copy. Each context creates an independent copy. A copy has at most
  one active sweep, and an overlapping sweep on the same copy fails before
  launching a command. Callers keep other writes to the copy outside an active
  sweep. Parallel sweep scheduling belongs to #3.

`include` names existing project-relative files and directories to copy. The
caller can filter optional inputs before calling. `exclude` identifies whole
project-relative paths to skip during copying. Omit `__pycache__`, `.venv`, and
`.git` entries at every level. For included content, accept regular files and
directories, reject symlinks, junctions and other special entries, and make
independent copies of file bytes. Reject absolute paths, traversal and paths
that would resolve outside the designated root. Reject a copy destination
inside the original project.

Validate the source before the first read and immediately before every mutation
write or restoration. At each check, the source must be a regular file with a
single hard link, and the copy root and every component beneath it must be free
of symlinks and junctions. If validation fails, stop the sweep with a workspace
error and skip the unsafe write. Preserve the primary error if validation fails
during recovery. Apply these checks in the copied workspace path while
preserving the existing serial API contract.

Remove the temporary tree on normal exit and ordinary failure. If a sweep
raises `ContainmentError`, stop editing and scheduling sweeps on that copy,
retain the tree even if the caller catches the error inside the context, and
include its path in the error diagnostics. A cleanup error must preserve
the primary failure. The context protects the original from library edits and
project-relative command writes. Commands and import configuration must target
the copy, with dependencies available from an external interpreter or
environment. Absolute paths, inherited imports, and other side effects of a
command remain the caller's responsibility. The copy is a local filesystem
workspace, with no OS sandbox guarantee or atomic snapshot of concurrent edits.

## Consumer fit and alternatives

- **Direct replacement for the private runner.** `commit_witness` passes `_run`
  to `trace_reach`, which supplies a shared cache, an environment overlay, and a
  `sitecustomize` import prefix. The proposed runner has that call shape and
  preserves `TimeoutExpired` and captured output, so the private import and
  lint suppression can go away. `trace_reach` currently removes its temporary
  directory unconditionally. The migration also needs conditional cleanup so
  it retains the cache and reports its path if shutdown remains uncertain.
- **One copy per group of related sweeps.** Guard canaries can include `src`,
  `tests`, and the registry directory, then enter their existing recursion guard
  with the original and `copy.root` before running tests. O2 can supply its own
  file and directory list, exclude local `.claude/worktrees` and `.gzkit/cache`,
  and keep its baseline probe, batch and follow-up sweeps together. gzkit
  continues to own recursion detection, nomination and reporting.
- **One-shot copy and sweep.** A function serving a single sweep would have a
  shorter call site. Both gzkit consumers would need to rebuild their workflow
  around individually copied attempts, and guard canaries would need an extra
  hook to register the temporary path before tests start.
- **Whole checkout or Git worktree.** Copying the entire checkout would make
  input selection implicit and could include local worktrees or tool caches. A
  Git worktree would tie the helper to Git and a committed revision. The
  proposed copy includes working changes and the fixture files named by the
  consumer.

## Compatibility and confirmation

Keep the existing serial sweep signature, verdicts and serialized result
schema. The public names are additive. With #10 as the only selected change,
the candidate increment is 0.4.0 → 0.5.0. Confirm release scope and reconcile
version mirrors with implementation. Schedule and publication are separate
from this proposal.

Test public imports with a trace-style runner call, distinct output streams,
the expected environment ordering and cache location, and timeout and
containment behavior. Demonstrate that the trace caller cleans up after a
confirmed timeout and retains and reports its cache on uncertain shutdown.
Run a passing baseline and a killed mutation in a copy
with a test that confirms its import origin and creates a project-relative file.
Run a noncompiling mutant and verify an `invalid` verdict and that the test
command did not run for that mutant. Snapshot the original tree before and
after each case, comparing paths and file bytes. Exercise a baseline replacing
the source with a link before mutation and a mutant test replacing it with a
link before restoration. Verify that both attempts stop without writing through
the link. Exercise cleanup on ordinary failure, retention on containment
failure, rejection of overlapping sweeps on one copy, and independence of two
copies.
Demonstrate the gzkit call-site replacements in a disposable checkout or an
equivalent consumer fixture and run the locked project gates. Keep evidence
and acceptance on #10.
