# PRD: gz-mutation-witness 1.0.0

**Status:** Revised draft, awaiting maintainer ratification. Originally written
2026-11-21 from gzkit's experience with the engine. This PRD defines the first
stable release. Selected work bundles drive the preceding 0.x releases.

## Purpose

Tell a load-bearing guard from a vacuous test. Delete or bend a guard, run the tests that should
catch it, and say honestly what happened. A failing mutant run is not automatically a kill, and a
passing one is not automatically a survival, so the engine keeps claims about the **guard** apart
from claims about the **run**:

| Outcome | Claim about | Meaning |
|---|---|---|
| `killed` | the guard | a nominated test failed on an assertion in its own body |
| `survived` | the guard | the mutant activated and the completed test run passed with all nominations observed |
| `invalid` | the run | the target was absent, the edit changed no bytes, or the mutant failed to compile |
| `inconclusive` | the run | the baseline or mutant run provided insufficient evidence to grade the guard |

## Consumers

- **gzkit**: acceptance proofs (`acceptance_execution`, `obpi_acceptance`), the commit-grain red
  witness (`gz arb red --commit`, `commit_witness`), reviewed guard canaries (`guard_canary`), and
  its drydock dock trials.
- **gz-starter** and its adopters are intended consumers alongside `hygiene` tooling.
- Any `unittest` project that wants mutation evidence without pytest.

## Product outcomes for 1.0.0

1. **Reproducible verdicts.** Retain enough evidence for a reviewer with the
   identified project snapshot and environment to replay an individual mutant
   and check its verdict.
2. **Faster sweeps.** Demonstrate a 2× same-file speedup with matching verdicts
   and record elapsed time for the full 574-mutant O4 replay, including its
   recorded follow-ups.
3. **Operable long runs.** Deliver witnesses as they finish. Preserve completed
   evidence across interruption and resume from it when the inputs still match.
4. **A stable public API.** Let gzkit and other adopters run isolated tests and
   sweeps through documented package exports.
5. **Reproducible mutation selection and review.** Generate mutations from
   adopter contracts and report survival rates using reviewed non-equivalent
   mutants.

## Requirements

- **Runner.** `unittest` only; no runtime or test dependency on pytest or coverage.py.
- **Platforms.** Windows, macOS and Linux are co-equal; every feature works on all three, or is an
  explicitly optional accelerator that refuses clearly where it cannot run.
- **Dependencies.** Python 3.14 standard library plus Pydantic at runtime.
- **Architecture.** Keep mutation and verdict policy independent of I/O. Sweep
  orchestration uses ports it owns for external effects. Adapters own process
  execution, filesystem and workspace operations, test-runner output translation,
  clocks, and evidence storage. Wire concrete adapters at the public library
  boundary and keep infrastructure types and errors out of domain policy.
  Preserve existing public behavior as each boundary is introduced.
  [Pinned starter Python guidance](https://github.com/tvproductions/gz-starter/blob/a1c3550eac441b0a7beaddc66fb00c58ce0f1e6a/docs/engineering/python.md#routine-engineering)
- **Isolation.** Give each mutant its own bytecode cache. Restore the serial
  sweep's target bytes on exit, including on compile failure. Parallel and
  resumable runs operate in copies so interrupting a worker leaves the
  original checkout intact.
- **Timeout recovery.** Stop timed-out tests and their descendant processes.
  A timed-out mutant yields `inconclusive` with the hang reason, and the sweep
  continues. Cache cleanup must preserve that outcome and allow later mutants
  to run. Processes started by the timed-out run must exit before the sweep ends.
- **Evidence.** Retain mutant identity and the applied diff, source digest and
  commit where available, interpreter and dependency versions, command, test
  working directory and expected import origin, test outcomes and the identities
  of the tests that killed the mutant, and raw output or a durable reference.
  Distinguish assertion,
  import, fixture, infrastructure, and timeout failures where the run supports
  that classification. Preserve diagnostics for blocked runs. Require a green
  baseline, an observed outcome, and evidence that the intended source was
  exercised. Wrong import origin or an unclassified failure by itself provides
  insufficient evidence for a guard verdict.
- **Resume.** Reuse a completed witness only when its mutant identity, source,
  test command, and other relevant test inputs match. Changed inputs require
  fresh evidence.
- **Generation.** Accept hand-written mutations and offer deterministic
  generation from an adopter's declared contract, starting with gzkit's
  every-branch rule. Generated mutations carry stable labels and exact edits.
  Annotation spans are excluded.
- **Reviewed survival rates.** Bind each equivalence review to the applied
  diff and source identity. Calculate the survival rate over reviewed
  non-equivalent mutants and return `INSUFFICIENT_EVIDENCE` when the denominator
  is zero.
- **No score floor.** The library reports; it never sets a repository-wide kill-score threshold
  (Google, *Practical Mutation Testing at Scale*, IEEE TSE 2022; gzkit's 2026-07-18 audit).

## Release scope

All 14 backlog items are in the 1.0.0 scope. Work shipped in earlier releases
counts toward that scope. Benchmark evidence informs sequencing for #4 and #5.

| Disposition | Work |
| --- | --- |
| Shipped | [#1](https://github.com/tvproductions/gz-mutation-witness/issues/1) judge each nominated test independently in 0.2.0. [#2](https://github.com/tvproductions/gz-mutation-witness/issues/2) opt-in baseline reuse in [0.3.0](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.0). [#14](https://github.com/tvproductions/gz-mutation-witness/issues/14) timeout cleanup and sweep continuation in [0.3.1](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.1). [#9](https://github.com/tvproductions/gz-mutation-witness/issues/9) sweep timings in [0.4.0](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.4.0). |
| Required · reliable execution | [#10](https://github.com/tvproductions/gz-mutation-witness/issues/10) public isolated runner and apply-in-a-copy helper. [#12](https://github.com/tvproductions/gz-mutation-witness/issues/12) retained evidence. [#8](https://github.com/tvproductions/gz-mutation-witness/issues/8) streaming, progress and resume over that evidence. |
| Required · performance | [#3](https://github.com/tvproductions/gz-mutation-witness/issues/3) parallel execution within a file, using #10 and measured with #9. [#4](https://github.com/tvproductions/gz-mutation-witness/issues/4) relative hang bounds. [#5](https://github.com/tvproductions/gz-mutation-witness/issues/5) coverage-guided test selection. [#6](https://github.com/tvproductions/gz-mutation-witness/issues/6) in-process compile. [#7](https://github.com/tvproductions/gz-mutation-witness/issues/7) opt-in POSIX warm-worker accelerator. |
| Required · generation and review | [#11](https://github.com/tvproductions/gz-mutation-witness/issues/11) adopter-contracted generation. [#13](https://github.com/tvproductions/gz-mutation-witness/issues/13) equivalent-mutant review and reviewed survival rates. |

The architecture requirement applies across this work. Review consequential
boundary and public contract choices through the project's ADR process before
dependent implementation. [ADR-0003, edition 2](../decisions/ADR-0003-002-separate-sweep-policy-from-infrastructure.md)
records the approved refactoring boundaries and sequence.

## Boundaries

- Consumers own the binding between mutant evidence and governance claims,
  ledgers, or registries. gzkit's guard canaries illustrate that integration.
- Mutation generation is mechanical and driven by adopter contracts.

## Public contract and migration

The stable surface covers documented exports from `gz_mutation_witness`, the
four verdicts and their meaning, and documented retained-evidence and resume
formats. Keep the existing serial `run_mutation_sweep` call and opt-in
`BaselineCache` usable. Document the new public entry points and any required
changes to stored results or callers with closed schemas. Check an installed
gzkit integration against the public API to show it can replace its private
runner import and local sweep-copy code. Internal helpers stay outside the
supported surface.

## Selected work before 1.0.0

The maintainer prioritized [#14](https://github.com/tvproductions/gz-mutation-witness/issues/14),
which shipped in 0.3.1 as a compatible patch over 0.3.0, ahead of the selected
0.4.0 timings work. [#9](https://github.com/tvproductions/gz-mutation-witness/issues/9)
adds monotonic durations for the baseline, each attempted mutation, and the
sweep. The Python results expose durations for measurement, while saved results
retain their existing format. The earlier [timing proposal](../superpowers/specs/ADR-0002-001-record-elapsed-sweep-timings.md)
remains as design history.
The published baseline for 0.5.0 is [0.4.0](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.4.0)
at `5086a613ee4b90ae5b44f40312a7697fd4962820`. The 0.5.0 release scope is
[#10](https://github.com/tvproductions/gz-mutation-witness/issues/10), an
additive public API change. Its public contract is recorded in
[ADR-0004, edition 2](../decisions/ADR-0004-002-publish-isolated-execution-and-copied-sweeps.md).

The 0.6.0 candidate adds [#3](https://github.com/tvproductions/gz-mutation-witness/issues/3)
over the published 0.5.0 baseline. Its public contract is recorded in
[ADR-0005, edition 2](../decisions/ADR-0005-002-run-same-file-mutations-in-parallel.md).
[ADR-0006](../decisions/ADR-0006-001-qualify-0-6-0-on-the-broad-o4-sweep.md)
defines the broad O4 qualification for 0.6.0 and retains the full replay for
1.0.0 acceptance.

## Decisions

- **1.0.0 scope and performance** (maintainer, 2026-11-22): include all 14
  backlog items and prioritize #14 as a patch. The release gate is 2× same-file
  speedup. Record the full O4 replay time and use the measurements to sequence
  #4 and #5 and assess whether to add an absolute time limit.
- **Each nominated test is judged on its own** (maintainer, 2026-11-21, verbatim: *"judge each
  nominated test on its own, errors elsewhere don't disqualify"*;
  [#1](https://github.com/tvproductions/gz-mutation-witness/issues/1)). A nominated test that
  fails on an assertion in its own body kills the mutant; errors in other tests do not
  disqualify it.
- **Mutant generation belongs here, by contract with adopters** (maintainer, 2026-11-21,
  verbatim: *"yes, mutant gen, but in collaboration with adopters (design-by-contract)"*;
  [#11](https://github.com/tvproductions/gz-mutation-witness/issues/11)). The adopter declares
  the contract; the generator produces the mutants that violate it. The contract's shape is
  still to be designed.

## Acceptance for 1.0.0

- **Architecture.** Verify inward dependency direction with an automated
  check. Exercise verdicts and sweep coordination with in-memory or fake
  ports, and verify real adapters for timeout, restoration, and runner-output
  translation. Use public API tests to preserve verdict, cache, and isolation
  behavior through the refactor.
- **Verdicts and replay.** Exercise all four verdicts, including a nominated
  assertion failure alongside an unrelated error. Replay a retained witness
  against its identified inputs and match its verdict. Carry the named killing
  test through evidence export even when the run-level failure class is `error`.
  Show that a red baseline, missing outcome, wrong import origin, or unclassified
  failure alone yields no guard verdict. Retain diagnostics where available.
- **Isolation and resume.** Compare serial and parallel verdicts on identical
  inputs. Observe a witness before sweep completion, interrupt a run, and
  show that resume grades only unfinished work and matches the uninterrupted
  verdicts. Show that changed inputs invalidate old evidence and that compile
  failure and interruption leave the original checkout intact. Exercise a test
  that writes relative to its working directory and verify the isolated copy
  receives the write.
- **Timeout recovery.** On Linux, macOS and Windows, time out a mutant whose
  test leaves a descendant running. Verify the `inconclusive` hang verdict,
  completion of the next mutant, and that no process started by the timed-out
  run outlives the sweep. Demonstrate and record the baseline-relative hang
  bound used for a mutant.
- **Performance.** Replay the pinned O4 workload of 574 mutants across 16 files
  plus 7,438 recorded single-test follow-ups and record the full elapsed time.
  Verify that the baseline, every witness, and the sweep carry durations and
  that timing metadata has no effect on verdicts.
  Measure a fixed same-file slice in serial and parallel on the same machine.
  Require parallel wall time to be at most half the serial time with matching
  verdicts. Record the source revision, commands, interpreter and dependencies,
  hardware, OS, worker counts, and elapsed times. Keep the follow-up workload fixed for
  this replay even if the current verdict rule would schedule fewer reruns.
  Historical O4 verdicts reflect the old judging rule. [Pinned workload](https://github.com/tvproductions/gzkit/blob/a7b243474584d4da88fbde73f2e2807164c4be54/docs/governance/harbor-ro12-dock-trial-evidence/o4-sweep-2026-11-21.json)
- **Execution optimizations.** Collect per-test coverage with the standard
  library. Verify coverage-guided selection against a full run on a fixture
  and flag lines reached by zero tests. Preserve compile-failure verdicts and
  reasons while checking syntax without a subprocess. Verify the opt-in POSIX
  warm worker preserves verdicts and per-mutant bytecode isolation. On Windows
  it reports that the option is unavailable and the default path works.
- **Generation and review.** Pin generated labels and edits on a fixture and
  verify annotation spans stay intact. Change a mutant diff or source digest
  and verify its prior review no longer applies. Show that unreviewed survivors
  stay out of the reviewed rate and that an empty denominator yields
  `INSUFFICIENT_EVIDENCE`.
- **Adopter migration and distribution.** Verify the installed public API
  with a gzkit consumer and publish migration notes for any affected 0.x
  caller or stored record. Pass the three-platform matrix at the 1.0.0 tag
  and verify the wheel and sdist in clean installations.

## Sources

- [Inherited from gzkit: TI-01 and its evidence](inherited-ti-01.md): the pool item, its gate, the
  2026-09-24 pilot, the promotion trigger, the Stdlib-First decision and the engine alternatives,
  moved here verbatim when gzkit withdrew TI-01.
- [gzkit's forwarding record](https://github.com/tvproductions/gzkit/commit/c5488aa045c9a43a975ae03785fc0db2a79e6116)
  records the original transfer into this PRD and issues #1–#13. The
  [later handoff](https://github.com/tvproductions/gzkit/blob/c45eb025b22fde053a35ed6df710d654aa807ec6/.gzkit/handoffs/20261122T133155Z-rp12-o4-trial-inspected-mutation-stopped.md)
  records a mutant writing into a live checkout and the timeout failure forwarded
  as #14. The [O4 inspection](https://github.com/tvproductions/gzkit/commit/0e4644a0b4dcfc51bfb6a4fe158d15d4d15ac228)
  records dropped killer identities in gzkit's export, stale results, and
  adopter tests sensitive to working directory and temporary paths. These inform
  the library's evidence and isolation contracts. gzkit owns its test and
  historical record corrections. The [final forwarding record](https://github.com/tvproductions/gzkit/commit/c2369202d48ea6cbefa9db97d403654ec54607e8)
  leaves backlog ordering with this project.

All at gzkit commit `a7b243474584d4da88fbde73f2e2807164c4be54`:

- [ADR-pool.test-integrity-tooling](https://github.com/tvproductions/gzkit/blob/a7b243474584d4da88fbde73f2e2807164c4be54/docs/design/adr/pool/ADR-pool.test-integrity-tooling.md): TI-01's mutation contract, the promotion trigger, the stdlib-first decision.
- [Enforcement-claim audit, 2026-07-18](https://github.com/tvproductions/gzkit/blob/a7b243474584d4da88fbde73f2e2807164c4be54/docs/governance/enforcement-claim-nc-audit-2026-07-18.md): mutation testing as the missing machine; no score floor.
- [Test-suite integrity audit, 2026-09-24](https://github.com/tvproductions/gzkit/blob/a7b243474584d4da88fbde73f2e2807164c4be54/docs/evals/test-suite-integrity-audit-2026-09-24.md): the Cosmic Ray pilot.
- [O4 dock-trial record, 2026-11-21](https://github.com/tvproductions/gzkit/blob/a7b243474584d4da88fbde73f2e2807164c4be54/docs/governance/harbor-ro12-dock-trial-evidence/o4-sweep-2026-11-21.json): the follow-up and timing measurements.
