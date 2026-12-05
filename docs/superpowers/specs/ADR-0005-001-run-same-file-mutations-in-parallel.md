---
id: ADR-0005
title: Run same-file mutations in parallel
revision: 1
state:
decision_date:
revision_date: 2026-12-05
approved_by:
approved_revision:
approval_ref:
---

# Run same-file mutations in parallel (proposal, edition 1)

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
- Run the baseline once in a separate, unmutated copy. A non-green baseline
  yields inconclusive witnesses in input order with zero mutant commands.
  An empty mutation list is a baseline probe. A green baseline supplies the
  executed test IDs, count, and output used by the existing grading rules.
- Use a bounded thread pool to drive subprocess work. Each worker has a
  separate copy and uses it for sequential attempts with the existing
  per-attempt bytecode cache and validated restoration. Check the worker
  source against the baseline source before attempting mutations. Report
  results in the caller's mutation order, including repeated labels. Sweep
  wall time includes copying and cleanup. Baseline and attempt timings retain
  their existing meaning, and the result schema stays the same.
- Require stable original inputs throughout the call, copy-relative imports
  and writes, and commands whose verdicts do not rely on state left by a
  baseline or previous attempt, execution order, or shared resources across
  workers. Local copies have the existing filesystem isolation limits.
- After a confirmed timeout, grade that attempt with the existing rules and
  continue. On fatal workspace or containment failure, stop scheduling new
  attempts once the failure is observed and let in-flight commands finish
  under the existing runner. Retain and report each copy with uncertain
  containment. Clean up the other copies and preserve the primary failure
  with secondary diagnostics. Return no partial sweep as a successful result.

## Confirmation

Compare ordered verdicts and grading evidence with serial results, including
invalid mutants, duplicate labels, a red baseline, and confirmed timeouts.
Exercise actual overlap on independent copies and verify original source
bytes, restoration, cleanup, and retention on uncertain containment. Run the
locked gate and native Linux, macOS, and Windows checks.

A local serial smoke benchmark used CPython 3.14.10 on macOS ARM64 with 12
available CPUs. One file returned 10 and the nominated unittest checked that
the return value exceeded 5 after sleeping 0.2 seconds. Twelve substitutions
replaced 10 with the values 1 through 12. Three copied sweeps, including copy
creation and cleanup, took 5.204, 5.199, and 5.235 seconds. Every run produced
five killed, six survived, and one invalid verdict in the same order. This
fixture establishes a repeatable serial smoke benchmark. The PRD performance
claim requires the fixed same-file slice of the pinned O4 workload.

Issue #3 would be an additive minor change from 0.5.0 if selected as the next
release bundle.
