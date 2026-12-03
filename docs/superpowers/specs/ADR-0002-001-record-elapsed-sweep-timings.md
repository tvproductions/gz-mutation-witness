# ADR-0002, edition 1 · Record elapsed sweep timings

Proposed 2026-11-22 for [issue #9](https://github.com/tvproductions/gz-mutation-witness/issues/9)
and the compatible 0.4.0 work bundle. Later speed work needs comparable sweep
measurements. [ADR-0001, edition 2](../../decisions/ADR-0001-002-reuse-baselines-within-an-explicit-batch.md)
continues to govern baseline reuse and invalidation.

## Proposed contract

Measure elapsed seconds with `time.perf_counter()`. Add optional,
nonnegative `MutationWitness.duration_seconds`, `MutationSweep.baseline_duration_seconds`,
and `MutationSweep.duration_seconds` fields. Default missing fields to `None`
so existing constructors and saved results still validate. Newly returned
sweeps and all their witnesses have numeric durations, including `0.0` for
each witness skipped because the baseline was red. Serialized results include
the new fields. Consumers with closed schemas will need to update them before
reading new results.

- Baseline duration covers the observation from setup through interpretation,
  including a timed-out observation. A cache hit retains the original duration.
- Witness duration covers one attempted mutation, including validation, any
  compilation and test execution, verdict classification, and restoration for
  the attempt. Invalid attempts and mutant test timeouts retain their durations.
- Sweep duration measures the current call from reading the original source
  through final restoration and digest collection. A cache hit incurs only the
  work of retrieving the observation in this total. The total also includes
  work outside the timed attempts and can differ from the sum of reported times.

Timing is evidence for performance comparisons. It does not participate in
verdicts, timeout thresholds, or cache keys. The change adds no dependencies.

## Approaches considered

- Time each phase at its existing boundary. This captures the cost of compiling,
  running and grading mutations while supporting the sweep-level comparison
  that motivated the issue.
- Time test subprocesses alone. This isolates test execution cost but omits
  compile failures, preparation, and cleanup from each witness's measurement.
- Emit only a separate timing report. This preserves the original serialized
  result shape but asks callers to match timings to the evidence they save.

## Confirmation

Use deterministic clock values to check the public contract on fresh and cached
baselines, skipped and invalid witnesses, and timeout paths. Validate older
payloads and compare verdicts with the existing test suite. Verify restoration
and the full project hook gate.
