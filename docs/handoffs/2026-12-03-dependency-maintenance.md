# Dependency maintenance · December 3, 2026

The published product baseline is v0.3.1 at
`788dbb0ed450b588534d37c537ae6bdce63305e6`. This maintenance changes development
tools, verification and packaging inputs. The package metadata, lock and two
locally built distributions identify the product as 0.3.1. The selected next
product bundle is 0.4.0 for sweep timings. Publication remains a separate action.
[Published baseline](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.1) ·
[Selected product work](../prd/PRD-1.0.0.md#selected-work-before-100)

## Resolved versions

| Surface | Previous → selected | Evidence |
| --- | --- | --- |
| Starter and locked verifier | gz-starter 0.12.1 at `a1c3550eac441b0a7beaddc66fb00c58ce0f1e6a` → GZ Lite 0.19.0 at `300fdf596d9109bc78a12272b458358e31162a9f` | [Annotated release](https://github.com/tvproductions/gzlite/releases/tag/v0.19.0) |
| gz-skills | 0.14.0 → 0.15.1 | [Release](https://github.com/tvproductions/gz-skills/releases/tag/v0.15.1) |
| Superpowers | 7.0.2 | [Release](https://github.com/obra/superpowers/releases/tag/v7.0.2) |
| Backplane | 0.3.0 → 0.4.0, recorded with activation disabled | [Release](https://github.com/tvproductions/superpowers-backplane/releases/tag/v0.4.0) |
| CPython | 3.14.10, current in the approved 3.14 family. Package support is `>=3.14,<3.15`. | [CPython release archive](https://www.python.org/ftp/python/) |
| uv and uv-build | Release CI and build backend 0.13.9 → 0.13.12. Local uv 0.13.12 exercised the update. The uv compatibility floor is `>=0.13.5`. | [uv release](https://github.com/astral-sh/uv/releases/tag/0.13.12) · [uv-build](https://pypi.org/project/uv-build/0.13.12/) |
| ty | 0.0.107 → 1.0.0. Adopted strict equality, generic narrowing, return inference, the prescribed diagnostic rules and blocking warnings. Metadata-only changes can now trigger the full configured ty scope. | [ty release](https://github.com/astral-sh/ty/releases/tag/1.0.0) · [GZ Lite ty policy](https://github.com/tvproductions/gzlite/blob/300fdf596d9109bc78a12272b458358e31162a9f/docs/engineering/python.md#ty-enforcement) |
| Python lock | filelock 4.3.0 → 4.3.2, packaging 26.3 → 26.4, platformdirs 4.14.8 → 4.14.9, python-discovery 1.9.6 → 1.9.9, virtualenv 21.15.12 → 21.15.14. Pydantic stays at resolution 2.14.4 with supported floor 2.14.1. Ruff 0.17.6, pre-commit 4.7.0 and cohesion 1.2.0 match PyPI. | [Generated lock](../../uv.lock) · [PyPI](https://pypi.org/) |
| Release actions | setup-uv v10.4.0 → v10.4.1 in the initial pass, then v10.4.2 in the follow-up below. Checkout v7.0.1, upload-artifact v7.0.2, download-artifact v8.0.2 and attest-action v0.0.7 match their upstream tag commits. | [Setup-uv release](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2) · [SHA-pinned workflow](../../.github/workflows/release.yml) |

Python 3.14's deferred annotation model can affect runtime schema inspection,
so existing annotation and Pydantic model behavior was retained and tested at
both the locked version and the supported floor. Bounded executor submission
belongs to the planned parallel sweep. Changing the current process isolation
or file-copy semantics adds risk without improving this toolchain update.
[Python 3.14 porting notes](https://docs.python.org/3.14/whatsnew/3.14.html)

## Migration and host verification

- The maintainer approved fingerprint
  `56e3f8a1422d977b48deb216e88c6ec80ee8ab5d593f6e5a5ec5b36cf52afb17`. The
  approved preview applied in a clean disposable copy and its managed files
  were transferred to the project. The historical receipt moved out of the
  legacy state directory without a byte change. The prior lock is archived
  under `.gzlite/migrated/`. Linked ADR policy retained the same SHA-256.
  A separate `freshen` preview reported current with zero proposed writes.
  [Migration runbook](https://github.com/tvproductions/gzlite/blob/300fdf596d9109bc78a12272b458358e31162a9f/docs/migrating-from-gz-starter.md)
- Codex CLI 0.173.0 initially lacked the versioned marketplace snapshot. The
  named marketplace refresh loaded the pinned release. A fresh app-server
  discovered `gzlite:gzl-update`, `gz-skills:gzs-router` and
  `superpowers:using-superpowers` from the selected catalog with zero errors.
  The outside-project control loaded no skills from that catalog.
- Claude Code 2.1.335 installed all three plugins for this project with separate
  maintainer authorization. A fresh CLI inventory listed the expected skills
  and exact source revisions at project scope. The outside-project control
  showed no project enablement for the selected catalog. Both host marketplaces
  resolved to the locked commit, and both user configuration file hashes matched
  their pre-update values. Model-session skill invocation remains unverified.

## Verification and remaining acceptance evidence

- `uv lock --check`, all-group sync and the outdated query passed. The lock has
  19 registry packages, one Git-sourced verifier and the local project.
  pip-audit 2.10.1 with OSV reported zero known advisories in the 19 locked
  registry packages and in a separate check of the exact build backend.
  The pinned Git verifier is outside that registry audit.
- The direct verifier and all four pre-commit checks passed on macOS ARM64.
  The suite ran 42 tests with 41 passing and one Windows-only test skipped.
  A timed comparison ran in 14.97 seconds before and 14.95 seconds after. The
  descendant timeout regression took about 3.8 seconds including its three-second
  bound. The cache-key regression took about 1.2 seconds.
- Ruff C901 passed at ceiling 20. Lizard 1.26.1 measured 106 functions across
  `src` and `tests`, maximum 19, mean 2.70, with zero errors or violations.
  Cohesion reproduced 100% for `BaselineCache`, 66.67% for
  `LocalExecutionSession` and 71.43% for `WindowsJob`. Cognitive qualification
  remains deferred with measurement unknown and ceiling 15.
- `uv build --no-sources` built the wheel and sdist. Both passed import checks
  and the same 41 tests from isolated installations at Pydantic 2.14.1.
- The project-owned tagged release workflow has the new pins and verifier.
  Hosted runs on these inputs remain unverified. GZ Lite flags its canonical
  push/PR workflow as absent. This update preserves the project's existing
  tagged release verification cadence.

Rollback baseline for the tracked files is
`504bda0674853c32ea7300a7f33ac9b57078086f`. The tool's archived legacy lock and
the historical receipt preserve the original project and host selections.

## Same-day setup-uv update

After the initial maintenance landed, setup-uv v10.4.2 shipped at
`36300bab3f61b84e19f32b6bd26b7897f3c7e951`. It fixes the version manifest's
mirror selection and refreshes checksums for uv 0.13.12. All three release
jobs now pin that commit and continue to select uv 0.13.12.
A fresh upgrade resolution and all-group sync preview proposed zero changes,
and OSV returned zero known advisories for the locked registry packages
and uv-build. Checksum-verified actionlint 1.7.12 passed on the workflow.
The full locked pre-commit gate passed on macOS with 41 tests passing
and one Windows-only skip.
Hosted execution of the new action pin remains unverified.
The prior workflow pin is recorded in `ee9cc306caf15d53f04ac301875c54cf3c4abebb`.
[Setup-uv release](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2)
