# Session handoff · December 4, 2026

## Resume

The recommended next backlog item is [#10, the public isolated runner and
apply-in-a-copy helper](https://github.com/tvproductions/gz-mutation-witness/issues/10).
The 1.0 PRD identifies it as a prerequisite for [#3, same-file
parallelism](https://github.com/tvproductions/gz-mutation-witness/issues/3).
No post-0.4.0 release target has been selected.
[PRD release scope](../prd/PRD-1.0.0.md#release-scope)

Start by mapping the existing execution adapter and gzkit consumers to a
bounded #10 proposal. The current local gzkit checkout still reaches into
the private runner from `commit_witness.py` and copies the tree in
`guard_canary.py`. Define the two public entry points and verify that a
consumer can replace those uses and leave the original tree byte-for-byte
intact, including when a mutant fails to compile. Reuse the execution
ownership approved in ADR-0003. Bring a consequential new public
boundary or compatibility decision forward for explicit review before
dependent implementation. Keep issue progress and acceptance with #10.
[Execution adapter](../../src/gz_mutation_witness/local_execution.py) ·
[ADR-0003, edition 2](../decisions/ADR-0003-002-separate-sweep-policy-from-infrastructure.md)

## Verified releases and save point

At 04:26 CST, the worktree was clean and local `main`, fetched
`origin/main`, and annotated tag `v0.4.0` resolved to
`5086a613ee4b90ae5b44f40312a7697fd4962820` before this handoff.
The 0.4.0 workflow passed on macOS, Linux, and Windows. GitHub and PyPI
published the release. The published wheel and sdist matched the CI
artifacts byte for byte, had PyPI provenance, and passed clean install
and import checks at the Pydantic 2.14.1 floor.
[GitHub v0.4.0](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.4.0) ·
[PyPI 0.4.0](https://pypi.org/project/gz-mutation-witness/0.4.0/) ·
[Tagged workflow](https://github.com/tvproductions/gz-mutation-witness/actions/runs/47312389874)

- Wheel SHA-256 `f66fbdf1eb7c68ab2fc188998f6b1963a5737d0c1291dfe8ca938a32861b19d6`
- Source distribution SHA-256 `2ca1b2cbbcad1eb4fa3f71faedc2dde06dc8497a6f5635860390d5e580240c23`

[#9](https://github.com/tvproductions/gz-mutation-witness/issues/9) shipped
in 0.4.0. Timings are available on the Python results. A cache hit keeps
the original baseline duration, and a mutation skipped after a red
baseline has no duration. The saved-result format was preserved. The
published 0.3.2 package read and round-tripped a 0.4.0 export byte for
byte. The earlier ADR-0002 proposal remains unapproved design history.
[Timing contract](../../README.md#measure-sweep-time) ·
[Original proposal](../superpowers/specs/ADR-0002-001-record-elapsed-sweep-timings.md)

The preceding 0.3.2 release fixed the macOS process-group abort in #15.
Commit `16f557d` added LF normalization separately, and the full
portability scan then passed.
[0.3.2 release](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.2) ·
[Prior backlog handoff](2026-12-03-backlog-handoff.md)

GitHub still listed #2, #9, #14, and #15 as open at handoff, although their
original scopes shipped. Tracker reconciliation remains open. The PRD's
release table also still lists #9 under required work and names 0.3.2 as
the published baseline. Use the tagged evidence above for current status.

## Verification for the next change

Use managed Python 3.14.10 and the locked project tools. Run
`uv run --locked pre-commit run --all-files` and
`uv run --locked gzlite portability --root .`. The 0.4.0 local gate
passed with 44 tests and one Windows-only skip. The timing regression
killed a mutation that added the start clock instead of subtracting it.
Cognitive measurement remains deferred and unknown under the pinned
starter policy. Hosted checks run on release tags, and publishing a new
version requires separate authorization.
[Release workflow](../../.github/workflows/release.yml)
