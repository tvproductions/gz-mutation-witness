# Public isolated execution implementation plan

> Use `superpowers:executing-plans` for inline implementation. Track the steps
> below as they are completed.

**Goal** — Deliver the public runner and copied-project sweep for #10.

**Architecture** — The local process adapter retains process containment and
output capture. The copied workspace owns file selection, path checks and copy
lifetime. Both sweep entry points share the existing grading policy.

**Stack** — Managed Python 3.14.10, `unittest`, and the existing locked tools.

**Spec** — [ADR-0004, edition 2](../../decisions/ADR-0004-002-publish-isolated-execution-and-copied-sweeps.md).

## Constraints and review focus

Keep the serial API signature and saved-result schema. The copied result uses a
copy-relative source path. The runner uses the existing 600-second bound and
caller-owned cache. The copy excludes `.git`, `.venv`, and `__pycache__`, and
refuses links and special entries. Add no runtime dependencies. Exercise a source
replaced by the baseline or mutant, a caught containment failure, overlapping
calls, and the distinction between confirmed timeout and uncertain shutdown.

## 1. Export the isolated runner

- [x] In `tests/test_public_execution.py`, exercise a trace-style public call
  with a cache path, `extra_env` overriding inherited `PYTHONPATH`, and a hook
  path that comes first. Assert nonzero status and distinct stdout and stderr.
  Exercise a shortened timeout with partial output and an injected containment
  failure. Run `uv run --locked python -m unittest tests.test_public_execution -v`
  and observe failure before exporting the runner.
- [x] In `local_execution.py`, add `run_isolated(command, cwd, pycache_prefix,
  extra_env=None, pythonpath_prefix=None) -> subprocess.CompletedProcess[str]`
  backed by `run_command`. Keep one source for the default deadline. Retain the
  serial test seam in `witness.py` and re-export the runner and
  `ContainmentError` from `__init__.py`.
- [x] Rerun the focused runner tests and the existing timeout tests.

## 2. Add the copied workspace and integrate sweep writes

- [x] In `tests/test_copied_project.py`, exercise `copied_project(root,
  include=..., exclude=...)` with two independent copies. Assert the copy
  contains the selected file tree, excludes selected and default omissions,
  and is removed on normal exit and ordinary failure. Reject traversal, a link
  to the original, and special entries where the platform supports them.
- [x] In the same tests, exercise a green baseline, a killed mutant, and a
  noncompiling mutant. Capture an original tree snapshot before and after each
  case. Assert `MutationSweep.source` is relative, imports and relative writes
  go to the copy, and the invalid mutant never runs the test command. Add cases
  that replace the target with a hard link after the baseline and during a
  mutant test. Assert the workspace rejects both writes and the original file
  still matches its snapshot. With an injected `ContainmentError`, catch it
  inside the context, verify the copy stays unusable and survives context exit,
  and check that the error identifies the retained path. Exercise overlapping
  sweeps on one copy and verify only the first launches a command. Run
  `uv run --locked python -m unittest tests.test_copied_project -v` before coding.
- [x] In `copied_workspace.py`, implement selected copy creation and the
  `copied_project(project_root, *, include, exclude=())` context manager.
  Yield a workspace with `root` and `run_sweep(source, mutations, command)`.
  Own active-sweep state, cleanup and retention in the workspace. Validate the
  copy root, source components, file type and link count at each write.
- [x] In `witness.py`, share the sweep implementation behind the existing
  public signature. Route initial read, mutation write, and restoration through
  the applicable source operations. Preserve ordinary serial recovery. Abort
  copied-workspace writes on containment failure and preserve the primary
  error if recovery itself fails. Export `copied_project` from `__init__.py`.
- [x] Rerun the focused tests and verify the unchanged serial suite.

## 3. Verify consumer fit and reconcile version mirrors

- [x] Exercise the gzkit call-site changes in a disposable checkout or consumer
  fixture. Verify a trace-style runner import, conditional cache cleanup, the
  canary recursion marker around copied sweeps, and the O2 baseline and
  follow-up pattern.
- [x] Document the public APIs and copy limits in `README.md`. For a release
  consisting of #10, synchronize `pyproject.toml`, `uv.lock`, `CHANGELOG.md`,
  and the PRD release scope at the additive 0.5.0 target.
- [x] Run `uv run --locked pre-commit run --all-files` and
  `uv run --locked gzlite portability --root .`. Report the installed-package
  public import proof, the consumer evidence, and the scope of native platform
  verification. Keep release publication separate.

## Verification on December 4, 2026

- The locked pre-commit gate, lock check and portability scan passed on macOS
  with managed Python 3.14.10. The direct suite ran 59 tests, with 58 passing and
  one Windows-only skip. Native Linux and Windows execution remains unverified.
- Negative controls reproduced the macOS temporary-path alias and the omitted
  parent lookup failures. Disabling copied-source write validation also failed
  both hard-link regression cases by changing an original sentinel's bytes.
- The source-independent build produced a wheel and sdist for 0.5.0. The wheel
  supplied the public imports in the disposable gzkit checkout. Nine tests
  passed with the migrated guard-canary call sites. Real reach tracing, cache
  cleanup after a confirmed timeout, and cache retention after an injected
  containment failure passed. The O2-style consumer fixture verified a
  baseline probe, a surviving mutant, and a follow-up that killed it, with
  unchanged original bytes.
- Copy selection rejects filename collisions in the temporary filesystem and
  applies exclusions before inspecting omitted parents. The README documents
  using the source tree's spelling for selected and excluded paths.
