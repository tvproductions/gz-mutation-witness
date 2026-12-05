---
id: ADR-0006
title: Qualify 0.6.0 on the broad O4 sweep
revision: 1
state:
decision_date:
revision_date: 2026-12-05
approved_by:
approved_revision:
approval_ref:
---

# Qualify 0.6.0 on the broad O4 sweep (proposal, edition 1)

The [approved same-file sweep contract](../../decisions/ADR-0005-002-run-same-file-mutations-in-parallel.md)
defines the parallel API and the end-to-end O4 benchmark. The 0.6.0 candidate
adds that API. Draft PR #17 passed native Linux and Windows verification, and
the same candidate passed the local macOS gate.
[Native CI](https://github.com/tvproductions/gz-mutation-witness/actions/runs/47518677965)

## Evidence

- On the reconstructed O4 broad sweep, all 118 witnesses matched. Serial took
  427.10 seconds and four workers took 156.75 seconds, a 2.72× speedup.
- In the full follow-up workload, serial finished all 240 groups. The parallel
  pass matched at least 220 groups but exceeded the combined 2× time budget
  before it was stopped for host load. The remaining follow-up parity is
  unverified.
- A bounded profile compared two follow-up groups. Nine mutants took
  9.06 seconds serially and 7.45 seconds in parallel. Twenty mutants took
  17.87 seconds serially and 9.94 seconds in parallel. Each parallel group
  created five project copies. Copy setup averaged about 2 seconds per
  copy with overlap, compared with about 0.9 seconds for the serial copy.
  Concurrent test invocations also took longer per attempt.
  [Replay results](../plans/2026-12-05-same-file-parallelism.md#verification-evidence)
- A throwaway copy-reuse probe preserved grading evidence across four command
  groups with 50 mutations. It took 24.37 seconds including copy setup and
  cleanup, compared with 52.03 seconds for serial sweeps with a fresh copy
  per group. This demonstrates a promising optimization. It leaves both
  the full workload and a serial comparison with a reused copy unverified.

## Options

- Keep the end-to-end target on 0.6.0. Investigate how to amortize the baseline
  and worker copies across command groups, review the resulting workspace
  lifetime and command-independence contract, and replay all 4,443 follow-ups.
- Qualify 0.6.0 using the measured broad-sweep improvement and native
  verification. Schedule the full O4 optimization and replay separately,
  preserving the 1.0.0 performance target.

## Proposed decision

Use matching grading evidence and at least 2× wall-time speedup on the pinned
118-mutant broad O4 sweep as the performance criterion for 0.6.0. Use the
existing pinned broad-sweep evidence for this candidate. The subsequent
dispatch and cleanup fixes have native regression coverage.

This decision applies to the scope of the 0.6.0 release. Retain the parallel
API, isolation and failure-recovery contract in ADR-0005. Keep the fixed O4
workload, including all recorded follow-ups, and its 2× same-file target for
1.0.0. Record the incomplete replay, the missed time budget and the
distinction between broad-sweep and end-to-end performance in the release
evidence. Leave full-replay optimization and qualification as follow-up work.
[1.0.0 performance criteria](../../prd/PRD-1.0.0.md#acceptance-for-100)

## Confirmation

Confirm that the final candidate contains only the selected implementation
and release preparation, with green native checks, consistent version files,
and an installed-artifact smoke test of the new API. Record the scoped
acceptance decision before marking the candidate releasable. Obtain
publication authorization before pushing the release tag.
