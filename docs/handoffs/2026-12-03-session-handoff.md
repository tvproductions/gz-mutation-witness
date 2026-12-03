# Session handoff · December 3, 2026

## Resume

The selected product work is [issue #9](https://github.com/tvproductions/gz-mutation-witness/issues/9), open at handoff, for the planned 0.4.0 release. Review the proposed
duration fields, baseline-cache behavior, and serialized result changes in
[ADR-0002 edition 1](../superpowers/specs/ADR-0002-001-record-elapsed-sweep-timings.md).
The expected result of review is an explicit maintainer decision on that exact
edition or requested revisions. Dependent implementation awaits that decision.
[Selected release scope](../prd/PRD-1.0.0.md#selected-work-before-100)

## Save point

At 04:42 CST, local `main` and fetched `origin/main` were aligned at
`504bda0674853c32ea7300a7f33ac9b57078086f` before the save point. The worktree
held the completed dependency migration and its documentation. The library and
tests had no edits. The published product version is 0.3.1. This save point
covers Git synchronization of the migration and handoff. Release publication
requires separate authorization.

The maintainer approved the fingerprinted GZ Lite migration and project-only
Claude plugin installation. The [maintenance record](2026-12-03-dependency-maintenance.md)
contains exact pins, approval evidence, rollback, and checks. Local verification
passed on macOS, including the locked hook gate and clean tests from the wheel
and sdist. Native Codex discovery and Claude plugin inventory were verified.
Hosted verification on the new inputs and model-session invocation remain open.
Backplane is disabled, and cognitive measurement remains deferred and unknown.

## Test runtime

The maintainer flagged the roughly 15-second unittest run. The dependency
update did not materially change it. A follow-up timing probe wrapped the real
runner on macOS ARM64 with managed CPython 3.14.10. All 41 applicable tests
passed, with one Windows-only skip. The 15.12-second run launched 116 child
processes. The 79 test and probe processes took 11.30 seconds, including the
deliberate timeout. The 37 compile subprocesses took 3.14 seconds. In a separate
startup probe, importing `unittest` and `py_compile` took 96 ms median with a
fresh isolated bytecode cache and 20 ms with a warm isolated cache.
[Runner](../../src/gz_mutation_witness/local_execution.py#L179) ·
[Compile command](../../src/gz_mutation_witness/witness.py#L251)

If suite speed becomes the next priority, start by counting repeated child
launches in the [cache-key matrix](../../tests/test_witness.py#L130).
Evaluate controlled runner results for cache-key and verdict assertions.
Preserve the [real bytecode-isolation check](../../tests/test_witness.py#L324)
and [descendant shutdown check](../../tests/test_witness.py#L830).
Compare full-suite elapsed time and child launch counts on the same host.
Production sweep optimizations have their own scope in the PRD.
