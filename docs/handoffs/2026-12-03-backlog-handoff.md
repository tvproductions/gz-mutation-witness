# Backlog and CI handoff · December 3, 2026

## Resume

The first backlog item is [#15](https://github.com/tvproductions/gz-mutation-witness/issues/15).
The 0.3.2 candidate corrects the macOS witness abort. On December 4 the
maintainer authorized the tagged release and a separate line-ending policy
change. The release workflow verifies the tagged commit before publication.
[Shutdown adapter](../../src/gz_mutation_witness/local_execution.py#L78)

## Issue #15 triage

Reproduced on macOS ARM64, Darwin 27.2.0, with CPython 3.14.10 at `2e87170`.
In 20 calls to `run_mutation_sweep`, the baseline test forked a child that
blocked in `signal.pause()` while the test process exited normally. Five
sweeps raised `ContainmentError` with `EPERM`. The other 15 returned a
`killed` verdict for the mutation. All 20 restored the original source.

A deterministic adapter probe used a separate process group with a leader
and a second child. `waitid(WEXITED | WNOWAIT)` confirmed the second child's
exit while leaving it unreaped. Once the leader exited successfully,
`_capture` raised `ContainmentError` and preserved its output as a diagnostic.
Both the group `SIGKILL` and signal-0 calls returned `EPERM` against an
unreaped group. A live-group control that withheld the shutdown signal kept
the member alive and raised `ContainmentError` at the confirmation deadline.

The adapter defers Darwin permission errors to shutdown confirmation.
Darwin's `libproc` reports process status in the managed group without
launching `/bin/ps`, which could not execute in the workspace sandbox.
A fresh membership snapshot must contain only processes confirmed to have
exited. An unconfirmed group still raises `ContainmentError` at the deadline.
Both native regression cases passed, and 40 public sweeps returned the
expected verdict with source restored while observing real `EPERM` responses.
The locked pre-commit gate passed on macOS. The suite reported 43 passing
tests and one Windows-only skip. The wheel and source distribution built
as 0.3.2. The subprocess portability check passed. The full portability
scan reported the repository's existing missing `.gitattributes` file.
[Confirmed defect](https://github.com/tvproductions/gz-mutation-witness/issues/15)

The December 4 release preflight passed Ruff C901 at ceiling 20, Lizard
1.26.1 over all 110 functions with maximum 19, and both import-layer
contracts. Cohesion scores for the stateful execution and cache classes
matched the maintenance baseline. Coverage.py measured 74% overall and
83% in the execution adapter on macOS. Cosmic Ray killed the selected
mutation that reversed the Darwin zombie check. deptry found no dependency
issues, and OSV found no known advisories in the locked registry packages
or build backend. Interrogate reported 63.2%, Vulture flagged five
signature parameters, and Bandit reported six low-severity findings at
existing process boundaries. Cognitive qualification remains DEFERRED /
measurement UNKNOWN at ceiling 15.
The Windows-targeted type check surfaced two DWORD returns that the
updated verifier inferred as `Any`. The Windows adapter now returns
those values explicitly as Python integers.

## Backlog decisions

- [#9](https://github.com/tvproductions/gz-mutation-witness/issues/9) remains the
  selected `0.4.0` feature. Durations are exposed on Python results and the saved
  result format is preserved. The [original timing proposal](../superpowers/specs/ADR-0002-001-record-elapsed-sweep-timings.md)
  is retained as design history.
  The 0.4.0 preflight passed the locked project gate and portability scan.
  On macOS, 44 tests passed with one Windows-only skip. The published 0.3.2
  package read and round-tripped a new sweep export byte for byte. Both 0.4.0
  distributions installed and imported at the Pydantic 2.14.1 floor.
- [#2](https://github.com/tvproductions/gz-mutation-witness/issues/2) and
  [#14](https://github.com/tvproductions/gz-mutation-witness/issues/14) were
  still open at review. Their original scopes shipped in
  [0.3.0](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.0)
  and [0.3.1](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.1).
  The recommended tracker cleanup is to attach those release references and
  route #14's follow-up macOS observation to #15. The 1.0 PRD still lists the
  original 14 issues and needs a disposition for #15.
  [PRD release scope](../prd/PRD-1.0.0.md#release-scope)

## Save point

At 04:55 CST, `main` and fetched `origin/main` were aligned at
`ee9cc306caf15d53f04ac301875c54cf3c4abebb` before this save point. The pending
change updates the release workflow's three setup-uv action pins to v10.4.2.
The local gate and actionlint passed, and a fresh uv resolution found no lock
changes. The published package remains `0.3.1`. Hosted execution of the new pin
requires release-workflow evidence.
[Maintenance evidence](2026-12-03-dependency-maintenance.md#same-day-setup-uv-update)

The [previous handoff](2026-12-03-session-handoff.md#test-runtime) holds the
test-suite profile and the suggested test-only experiment. Test acceleration
remains separate from the product's measured sweep-speed work.
