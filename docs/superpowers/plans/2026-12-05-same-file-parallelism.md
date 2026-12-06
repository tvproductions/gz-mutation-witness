# Same-file parallelism implementation plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Run a file's mutants in parallel, with consistent ordered verdicts and isolated copies.

**Architecture:** Use one validated baseline copy, bounded worker threads, one reusable copy per worker, and the existing subprocess and grading rules.

**Tech stack:** Python 3.14, Pydantic results, unittest, uv, Ruff, and ty.

**Spec:** [ADR-0005, edition 2](../specs/ADR-0005-002-run-same-file-mutations-in-parallel.md)

- [x] Add public-API tests for ordered serial parity with duplicate labels and all four verdicts, a single baseline, real overlap, generator inputs, and baseline source rejection before dispatch. Run with `uv run --locked python -m unittest tests.test_parallel_sweep -v` and confirm the new API is missing.
- [x] Factor the shared timed attempt and result construction in `witness.py`. Add `parallel_sweep.py` and export the function. Use validated restoration and retain any copy with uncertain containment. Pass the focused tests.
- [x] Exercise confirmed timeout and concurrent fatal failure, then exercise an interrupt with active child processes. Add cancellation to the private execution path and verify worker shutdown, cleanup, and propagated diagnostics.
- [x] Document the public API and reconcile the additive 0.6.0 candidate.
- [x] Run the locked local gate and verify the built wheel.
- [x] Verify Linux and Windows on [PR #17](https://github.com/tvproductions/gz-mutation-witness/pull/17).
- [x] Record the [approved 0.6.0 release scope](../../decisions/ADR-0006-001-qualify-0-6-0-on-the-broad-o4-sweep.md).

## Verification evidence

- The initial public-API tests failed because the entry point was absent.
  The interruption regression initially launched all five mutants after the
  simulated interrupt. The submission regression initially started a worker
  before its future could be registered. All eight focused tests passed after
  the corresponding changes.
- On macOS ARM64 with CPython 3.14.10, the 12-mutation smoke fixture produced
  matching ordered evidence in three runs per mode. Median end-to-end wall
  time was 5.201 seconds serially and 1.745 seconds with four workers (2.98×).
- The O4 launch handoff identifies clean gzkit revision
  `37e8a6ee91fe0cbf886ee379ddd3ba49920b4040` as the source of the archived
  project copy and attributes the later dirty stamp to handoff files.
  The pinned generator reproduced all 118 labels. Its nine-module baseline
  passed 401 tests, including all 240 distinct recorded follow-up IDs.
- The reconstructed broad O4 sweep took 427.10 seconds serially and 156.75
  seconds with four workers (2.72×). The 118 ordered witnesses matched,
  including 112 killed and six survived. This measurement covers the broad
  sweep portion of the replay.
- The serial O4 follow-ups finished all 240 command groups in 3,499.77
  seconds. The parallel pass matched the serial evidence through at least
  220 groups and reached 2,245.33 seconds at that checkpoint. This exceeded
  the time budget for a twofold speedup across the broad sweep and follow-ups.
  The replay was stopped because of host load. The interrupt landed during
  baseline copy cleanup, leaving a partial copy that was identified against
  the pinned O4 files and removed manually.
- The targeted cleanup regression reproduced that residue with a small
  fixture. Copy removal now retries once after Ctrl-C and re-raises the
  original interrupt after cleanup, with the path attached if cleanup fails.
- The macOS gate for the cleanup-fixed candidate ran 68 tests, with 67
  passing and the Windows Job Object integration test skipped. Both native
  [PR checks](https://github.com/tvproductions/gz-mutation-witness/actions/runs/47518677965)
  passed on `c5858e0aa7757ef9f98240affc8e6b9c534f3949`.
- The source-independent build produced a wheel and sdist. Separate
  installations of both 0.6.0 artifacts graded a copied mutation through
  the new API using the locked dependencies.
- ADR-0006 accepts the 118-mutant broad O4 benchmark for 0.6.0. The full
  replay and its speed target remain in the 1.0.0 acceptance criteria.

## 0.6.0 candidate preflight

- Managed CPython 3.14.10, uv 0.13.13. The lock, portability scan, and full
  macOS pre-commit gate passed. Unittest reported 67 passes and one
  Windows-only skip.
- Ruff C901 and Lizard 1.26.1 found no functions above the ceiling of 20.
  Cohesion 1.2.0 measured 60% for `CopiedProject` and 33.33% for
  `_CopiedSource`. The former manages copy state and cleanup, while the
  latter delegates path validation before each read or write.
- Coverage.py 7.18.0 measured 87% combined line and branch coverage for the
  parallel sweep module and 79% across the package on macOS, including
  platform-specific paths. A bounded Cosmic Ray 8.9.0 run killed all
  three dispatch mutants selected at lines 101–104.
- Deptry 0.25.1 reported zero issues after identifying the package as first
  party. Import Linter 2.17 confirmed that the execution adapters do not
  depend on sweep orchestration. OSV reported zero advisories for 19 locked
  registry dependencies and the pinned build backend. The Git-sourced
  verifier was outside the OSV query.
- Bandit 1.9.4 reported six low-severity items on existing subprocess and
  assertion code. The public contract requires trusted commands and the
  assertion checks a runner result invariant. Vulture 2.16 flagged five
  existing protocol or context-manager parameters. Interrogate 1.7.0
  measured 50.4% docstring coverage and reported below its default threshold
  of 80%. The project uses it for measurement and has no configured
  docstring threshold.
- Cognitive scoring remains DEFERRED with measurement UNKNOWN under the
  pinned GZ Lite qualification deferral.
