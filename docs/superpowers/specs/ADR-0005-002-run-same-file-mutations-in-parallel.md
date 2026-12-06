---
id: ADR-0005
title: Run same-file mutations in parallel
revision: 2
state:
decision_date:
revision_date: 2026-12-05
approved_by:
approved_revision:
approval_ref:
---

# Run same-file mutations in parallel (proposal, edition 2)

This edition incorporates the review of
[edition 1](ADR-0005-001-run-same-file-mutations-in-parallel.md).

[Issue #3](https://github.com/tvproductions/gz-mutation-witness/issues/3)
asks for same-file concurrency with matching serial and parallel verdicts.
The [PRD](../../prd/PRD-1.0.0.md#acceptance-for-100) requires a twofold speedup
on a fixed same-file slice and native verification on macOS, Linux, and
Windows. [ADR-0003, edition 2](../../decisions/ADR-0003-002-separate-sweep-policy-from-infrastructure.md)
keeps grading in the sweep engine.
[ADR-0004, edition 2](../../decisions/ADR-0004-002-publish-isolated-execution-and-copied-sweeps.md)
owns the existing copy, source-write, and containment contracts.

## Options

- Distribute complete serial sweeps across copies. This reuses the public
  interface, with a baseline invocation in every worker and potentially
  different baseline observations within one logical sweep.
- Copy the tree for every mutant. This gives each attempt a fresh filesystem
  and adds a full copy and teardown to every attempt.
- Keep one copy per worker and use one baseline observation for the entire
  sweep. This bounds copy count while keeping the serial grading rules in one
  place. Choose this option for commands with independent attempts.

## Proposed contract

- Add a public `run_parallel_mutation_sweep(project_root, source, mutations,
  command, *, include, exclude=(), max_workers=None)` returning the existing
  `MutationSweep`. Use the existing copy selection rules and a copy-relative
  source path. A positive `max_workers` bounds active mutant commands. The
  default uses the process CPU count, falling back to one. Cap workers at the
  number of mutants. Existing serial entry points retain their signatures
  and behavior.
- Run the baseline once in a separate copy. Read and hash the target through
  the existing copied-source validator before the command and revalidate it
  after confirmed shutdown, before any worker starts. An unsafe path or
  changed source bytes fail the sweep as a workspace error, including for
  a baseline probe or a non-green baseline. A non-green baseline with an
  intact target yields inconclusive witnesses in input order with zero
  mutant commands.
  An empty mutation list is a baseline probe. A green baseline supplies the
  executed test IDs, count, and output used by the existing grading rules.
- Use a bounded thread pool to drive subprocess work. Each worker has a
  separate copy and uses it for sequential attempts with the existing
  per-attempt bytecode cache and validated restoration. Compare each worker's
  validated source bytes with the baseline bytes before its first attempt.
  After its last attempt and before deleting the copy, read and validate the
  source again and compare its digest with the baseline digest. A mismatch
  fails the sweep. Set `restored_source_sha256` to the common verified digest
  only after every worker passes, or to the verified post-baseline digest
  when no worker starts. Report
  results in the caller's mutation order, including repeated labels. Sweep
  wall time includes copying and cleanup. Baseline and attempt timings retain
  their existing meaning, and the result schema stays the same.
- Require stable original inputs throughout the call, copy-relative imports
  and writes, and commands whose verdicts do not rely on state left by a
  baseline or previous attempt, execution order, temporary directory names,
  or shared resources across workers. Local copies have the existing
  filesystem isolation limits.
- After a confirmed timeout, grade that attempt with the existing rules and
  continue. On fatal workspace or containment failure, stop scheduling new
  attempts once the failure is observed and let in-flight commands finish
  under the existing runner. Retain and report each copy with uncertain
  containment. Clean up the other copies and preserve the primary failure
  with secondary diagnostics. Return no partial sweep as a successful result.
- On `KeyboardInterrupt`, stop handing out work, cancel unstarted attempts,
  and signal active workers. The runner checks for cancellation at launch
  and while waiting for a child. Once signaled, use the existing process
  group or Job Object shutdown and confirmation path without waiting for
  the command timeout. A worker that races with cancellation must either
  skip launch or shut down and confirm its new child. Wait for workers to
  finish recovery before releasing their resources or re-raising the
  interrupt. Restore sources and remove copies and caches only after
  confirmed shutdown. Retain and report each copy and cache with uncertain
  containment as secondary evidence on the interrupt. Apply the existing
  runner recovery if the interrupt arrives during the baseline itself.

## Confirmation

Compare serial and parallel evidence by input position. Require matching
baseline status, test count, and executed test IDs. For each mutation require
matching label, verdict, failure class, edit and compile flags, source digest,
exit status, test count, and executed, failing, and killing test IDs. Compare
test IDs as sets and verify the reason category for invalid and inconclusive
verdicts. Verify original and restored source digests. Timings, cache paths,
and raw output tails can differ.

Exercise actual overlap, duplicate labels, a red baseline, confirmed timeouts,
and uncertain containment. Replace the baseline source with a hard link and
verify that no worker launches and that the linked file stays intact. Interrupt
with multiple active workers and unstarted work. Verify dispatch stops,
descendants exit before their copies are removed, the interrupt propagates,
and uncertain copies and caches remain available with diagnostics. Run the
locked gate and native Linux, macOS, and Windows checks.

A local serial smoke benchmark used CPython 3.14.10 on macOS ARM64 with 12
available CPUs. One file returned 10 and the nominated unittest checked that
the return value exceeded 5 after sleeping 0.2 seconds. Twelve substitutions
replaced 10 with the values 1 through 12. Three copied sweeps, including copy
creation and cleanup, took 5.204, 5.199, and 5.235 seconds. Every run produced
five killed, six survived, and one invalid verdict in the same order. This
fixture establishes a repeatable serial smoke benchmark.

## O4 performance benchmark

Use the unique `src/gzkit/order_ledger.py` sweep in the
[pinned O4 record](https://github.com/tvproductions/gzkit/blob/a7b243474584d4da88fbde73f2e2807164c4be54/docs/governance/harbor-ro12-dock-trial-evidence/o4-sweep-2026-11-21.json).
The slice has 118 broad mutants across nine test modules and 4,443 recorded
single-test follow-ups across 240 distinct test IDs. Use the recorded mutant
labels, module order, and every `follow_ups[].tried[].test` entry with its
parent mutant label. Use the pinned O4 driver to reconstruct mutations and
its unittest bootstrap with the recorded modules or single test ID. Verify
that all recorded labels map uniquely to generated edits before timing.

Use the same broad command and the same groups of single-test commands in
both modes. Group follow-ups by test ID in order of first occurrence, keep
the recorded mutation order within each group, and map results back to their
original record positions for comparison. Run every recorded follow-up even
if a current verdict would have skipped it. Compare today's serial and
parallel results using the evidence rules above. The historical verdicts
used different grading rules.

The record identifies the source as `37e8a6ee91fe0cbf886ee379ddd3ba49920b4040+dirty`.
The exact working-tree bytes are unverified. Recover those inputs or record
the exact reconstructed snapshot and any differences before timing. A
reconstructed replay qualifies only if all recorded edits and test commands
map to the snapshot and the differences do not affect the workload. Otherwise
report the O4 gate as unverified.
Run both modes on the same machine with identical inputs using the existing
serial copied sweep and the new parallel sweep with four workers. Measure
end-to-end wall time from the
first copy creation through the final copy cleanup, including baselines and
all follow-ups. Record the source digest and revision, replay commands,
interpreter, dependencies, hardware, OS, worker counts, and both elapsed
times. Require matching evidence and parallel wall time at most half the
serial time.

Issue #3 would be an additive minor change from 0.5.0 if selected as the next
release bundle.
