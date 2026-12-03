# Timeout recovery implementation plan

**Goal** Restore sweep continuation and descendant cleanup for issue #14 in the
0.3.1 patch.

**Architecture** A local execution session coordinates a per-attempt cache and
process control. The sweep consumes typed timeout and containment information.
The Windows adapter isolates the command before it can start descendants.

**Spec** [ADR-0003, edition 2](../../decisions/ADR-0003-002-separate-sweep-policy-from-infrastructure.md).

- [x] Reproduce a timed-out mutant leaving a native grandchild alive through
  the public sweep. Use a bounded fixture with a separate stop signal for cleanup.
- [x] Separate the execution contract and local session. Stop processes before
  returning from the runner. Translate timeout output and preserve restoration
  and baseline cache behavior. Cover secondary cache cleanup failure and
  unconfirmed containment. Preserve the existing private runner call used by gzkit.
- [x] Implement POSIX process-group and Windows Job Object adapters. Exercise
  the ordinary timeout path on the available host and keep the same regression
  in the existing three-platform suite.
- [x] Update metadata, lock and changelog to the unreleased 0.3.1 patch and run
  the complete local checks. Report native platform evidence separately.
- [x] Run the candidate's regression suite on native Linux and Windows before
  accepting the cross-platform fix.

The Python 3.14 patch keeps `subprocess` and stdlib OS interfaces at the outer
boundary. New executor modes and `Path.copy` do not address the timeout failure.
Preserve argv, cwd and inherited environment, and use no new runtime dependency.

## Verification

Managed CPython 3.14.10 on macOS arm64 reproduced the original cache cleanup
failure before the fix. The final hook run passed with 41 successful tests and
one Windows integration test skipped. Ruff's C901 gate, the lock check and
type checks targeting Windows and Linux also passed. The subsequent
[release verification](../../handoffs/2026-11-22-v0.3.1-verification.md) passed
the native matrix and records the remaining release acceptance gaps.

`uv build --no-sources` built the 0.3.1 wheel and sdist. Clean installations
of both distributions with Pydantic 2.14.1 each passed the same macOS suite
outside the checkout.

Independent review identified blocked pipe readers on Windows, zombie-only
groups on Linux, and source-restoration errors masking containment failures.
The final implementation uses file capture, distinguishes exited Linux group
members, and preserves the primary diagnostic. The real descendant regression
leaves its output handles inherited, and the Windows suite includes a nested
Job Object test.
