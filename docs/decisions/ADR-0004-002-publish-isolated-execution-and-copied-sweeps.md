---
id: ADR-0004
title: Publish isolated execution and copied sweeps
revision: 2
state: Current
decision_date: 2026-12-04
revision_date: 2026-12-04
approved_by: Project maintainer in the issue #10 design conversation
approved_revision: 2
approval_ref: "#approval-evidence"
---

# Publish isolated execution and copied sweeps

The [approved proposal](../superpowers/specs/ADR-0004-002-publish-isolated-execution-and-copied-sweeps.md)
defines the public runner, caller-owned caches, and the lifecycle and write
checks for copied sweeps. It extends
[ADR-0003, edition 2](ADR-0003-002-separate-sweep-policy-from-infrastructure.md).
The [first proposal](../superpowers/specs/ADR-0004-001-publish-isolated-execution-and-copied-sweeps.md)
preserves the initial design.

## Approval evidence

On 2026-12-04, the project maintainer reviewed the proposal in the issue #10
design conversation and confirmed that caller-owned caches were acceptable.
After the edition 2 proposal was presented and identified as awaiting approval,
the maintainer replied “approve adr-0004”. The reviewed edition 2 proposal has
SHA-256 `78c7274a7549c9347cc8aafb38521ce6016033d3e410aa07c8f2f95baae0966b`.
This record captures the approval and preserves the proposal as reviewed.
