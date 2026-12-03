# Backlog and CI handoff · December 3, 2026

## Resume

The backlog review recommends triaging [#15](https://github.com/tvproductions/gz-mutation-witness/issues/15)
first. On macOS, gzkit reports intermittent witness aborts when process-group
shutdown returns `EPERM`. The issue demonstrates Darwin's behavior on an
unreaped group. The remaining proof is a reproduction through this library.
gzkit reports continued witness aborts after its separate recursion fix.
[Recursion fix](https://github.com/tvproductions/gzkit/issues/1422) ·
[Consumer verification report](https://github.com/tvproductions/gzkit/issues/1423)

When product work resumes, start with a bounded native macOS regression at the
process-group adapter. Verify that an exited group can complete with a verdict
and that an unconfirmed live group still raises `ContainmentError`. A confirmed
compatible correction would be a candidate for `0.3.2`. Patch scope and release
publication are separate decisions.
[Shutdown adapter](../../src/gz_mutation_witness/local_execution.py#L78)

## Backlog decisions

- [#9](https://github.com/tvproductions/gz-mutation-witness/issues/9) remains the
  selected `0.4.0` feature. Get the maintainer's decision on cached baseline
  durations and result-schema compatibility in the exact
  [timing ADR edition](../superpowers/specs/ADR-0002-001-record-elapsed-sweep-timings.md)
  before dependent implementation.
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
