# Starter adoption acceptance record · 2026-11-22

The brownfield configuration is operational. Native discovery was verified for
Codex and Claude at repository scope, with outside-project controls. Python
acceptance remains conditional under the starter-wide cognitive deferral.
The unknowns below prevent strict acceptance. [Pinned acceptance policy](https://github.com/tvproductions/gz-starter/blob/7303deff043231d8bcbb789e52efdbdde6b7e2f0/docs/engineering/astral-acceptance.md)

## Scope and evidence

- `gz-mutation-witness` is a standalone, pure Python, typed PyPI library. Its
  import is `gz_mutation_witness`. It exposes a library API on Python 3.14 for
  Linux, macOS and Windows. The distribution has no command-line entry point.
- `be9175b` configured gz-starter 0.12.0 for Claude. The brownfield repair kept
  starter 0.12.0 at `7303deff043231d8bcbb789e52efdbdde6b7e2f0`, added Codex
  project activation and recorded the maintainer's `lite` selection in
  `.gz-skills/settings.json`. The approved stack is gz-skills 0.14.0 and
  Superpowers 7.0.2. Backplane 0.3.0 is deferred. Exact revisions are in the
  [bundle lock as of 0.3.0](https://github.com/tvproductions/gz-mutation-witness/blob/v0.3.0/.skills-first/bundle.lock.json).
- The tagged governance baseline is `90b04e4d4b4e5e61078950d2035899c8d9a6bd5b`
  (0.2.1). The latest tagged product evidence is
  `68e070d147c9018f77973517df66e837cad79e86` (0.3.0). The record was prepared
  from `887904a` with pre-existing local edits to `AGENTS.md` and a local
  installation receipt. Those edits were preserved. [0.2.1 release](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.2.1) · [0.3.0 release](https://github.com/tvproductions/gz-mutation-witness/releases/tag/v0.3.0)
- Fresh local checks used macOS arm64 and uv-managed CPython 3.14.10. uv
  0.13.9 was used locally and in tagged CI. Locked tools were Ruff 0.17.6,
  ty 0.0.107, pre-commit 4.7.0 and cohesion 1.2.0. The default development
  environment selected Pydantic 2.14.4. The installed-distribution test used
  Pydantic 2.14.1, the declared lower bound.
- Fresh `gz-starter status` reported `configured`, no pending files and
  `runtime_readiness: unverified`. Historical native checks found 21 gz-skills
  and 15 Superpowers skills in Codex CLI/app-server 0.171.0, with zero errors.
  Claude Code 2.1.330 enabled both plugins at project scope. Both outside-project
  controls passed. The underlying source revisions and user defaults were
  checked at installation. Fresh desktop model-session behavior remains unknown.

## Python acceptance matrix

Historical results in this table refer to the November 22 tagged releases.
Fresh results were observed during handoff closeout on the same Python and
verification inputs as 0.3.0.

| ID | Result | Evidence and remaining work |
| --- | --- | --- |
| A01 | PASS | Scope, publishable names, revisions and rollback are recorded here. |
| A02 | PASS | `src/` layout and backend are declared. Tagged CI installed both distributions, and the release checks imported the public API outside the checkout. This library has no command-line entry point. |
| A03 | PASS | `uv_build==0.13.9` is declared and the tagged no-sources build passed. |
| A04 | UNKNOWN | Root `pyproject.toml` owns Python, uv, Ruff and ty settings. Fresh Ruff file discovery covered `src` and `tests` and the hook gate passed. Full effective configuration and override evidence was not retained. |
| A05 | PASS | Managed CPython 3.14.10 arm64 was observed locally. The pin, package range and Ruff/ty targets agree. Tagged CI ran the managed pin on all three platforms. |
| A06 | UNKNOWN | Startup checked the official CPython 3.14 directory, GitHub releases for the stack, routine tools and release actions, and PyPI for uv-build and cohesion. The observed versions matched the selected direct versions or locked runtime. A complete adoption/release inventory across transitive and deeper analysis tools is outstanding. |
| A07 | PASS | `uv lock --check` resolved 21 packages. `uv sync --locked --all-groups` checked the 21-package project `.venv` for the default development and hygiene groups. |
| A08 | PASS | Locked Ruff, Ruff format, ty and the pinned starter's unittest verifier passed through pre-commit. A direct verifier run discovered and passed all 35 tests. |
| A09 | PASS | A local pre-commit hook is installed. The project gate passed. The tag's three platform jobs succeeded for the exact 0.3.0 commit. [CI run](https://github.com/tvproductions/gz-mutation-witness/actions/runs/45005629966) |
| A10 | PASS | The production requirement remains `pydantic>=2.14.1`. Build and verifier dependencies are separately declared, and the verifier's Git source is pinned. Release verification exercised the Pydantic floor. |
| A11 | PASS | Tagged CI ran `uv build --no-sources`, built the sdist and wheel and passed both distribution smoke checks. Fresh checks matched the retained CI and PyPI artifact digests to the PyPI receipt and inspected package metadata and typing markers in both archives. [Distribution handoff](2026-11-22-v0.3.0.md#released-state) |
| A12 | PASS | The 0.3.0 release records 35 tests for each isolated wheel and sdist installation at the Pydantic floor. The handoff records a clean import of the published wheel. |
| A13 | PASS | Both 0.3.0 distributions ship `py.typed`. The supported Pydantic floor passed the installed suite. A fresh ty check against the isolated 0.3.0 wheel with Pydantic 2.14.1 accepted a consumer using `BaselineCache` and the `MutationSweep` return type. |
| A14 | N/A | The standalone root has no workspace members. |
| A15 | PASS | Package dependencies use public PyPI and the public starter verifier is explicitly bound to the reviewed Git SHA in the development group. The project declares no private index. |
| A16 | N/A | This is a pure Python library distribution with no native build or deployment host. |
| A17 | N/A | The project publishes no dependency export and owns no standalone script environment. `uv.lock` governs project resolution. |
| A18 | DEFERRED / measurement UNKNOWN | The cognitive ceiling remains 15. Revisit at release preparation and candidate delivery. Closing this row requires qualified installed-engine evidence for this consumer. Complete analysis tool provenance and version-aware design evidence also remain outstanding. [Cognitive policy](https://github.com/tvproductions/gz-starter/blob/7303deff043231d8bcbb789e52efdbdde6b7e2f0/docs/engineering/cognitive-integration.md#starter-wide-qualification-deferral) |

## Analysis evidence

| Check | Observed result and scope |
| --- | --- |
| Ruff C901 | Fresh Ruff 0.17.6 passed `src` and `tests` at ceiling 20. |
| Lizard | The 0.3.0 release records a pass for the function, module and project ceilings of 20. This is the Lizard approximation. |
| Cohesion | Fresh cohesion 1.2.0 ran on managed 3.14.10. The invented shared and independent state fixtures scored 100% and 66.67%. On `src`, `BaselineCache` scored 100% and `MutationSweep` 35%. `Mutation`, `MutationWitness` and `_BaselineObservation` scored 0% as data models. `MutationSweep`'s query properties share the witness collection. These results require no change to class responsibilities. |
| Coverage.py | The 0.3.0 release records 95% branch-instrumented unittest coverage. The per-file branch gaps are outside the published summary. |
| Bandit | Two existing low-severity findings cover importing subprocess and executing a caller-supplied argument vector. The call uses shell execution disabled. |
| Cosmic Ray | The 0.3.0 release records three kills for the selected `is` to `is not` mutants in `witness.py`. This was a bounded operator sample. |
| deptry, Import Linter, advisory audit | Recorded as run for 0.3.0. The 0.2.1 release records passing checks and two passing advisory scans. Exact commands, dependency scope and tool versions for each tagged run are incomplete in the published summaries. |
| Interrogate and Vulture | The 0.2.1 record reports docstring coverage measured and no Vulture findings at 80% confidence. Input-matched results for 0.3.0 are unknown. |
| Cognitive analysis | Qualification deferred and measurement unknown. Complexipy has no acceptance role during the deferral. |

## Release and rollback

The 0.2.1 bundle was a compatible patch over 0.2.0. The published 0.3.0
minor added the optional caller-owned cache under
[ADR-0001, edition 2](../decisions/ADR-0001-002-reuse-baselines-within-an-explicit-batch.md).
Calls that omit a cache still run the baseline each time. Project metadata,
lock, installed distribution metadata and changelog agree at 0.3.0.
[The 1.0.0 PRD](../prd/PRD-1.0.0.md) is still awaiting approval.

The maintainer owns the open verification gaps. Revisit effective configuration,
full adoption/release freshness, exact analysis evidence and version-aware
decisions at the next release preflight. Verify desktop model-session behavior
when those hosts are in scope. Backplane remains disabled pending separate
readiness evidence and selection.

For rollback, use `be9175b` as the pre-repair reference for project activation.
Review and reverse only the project-scoped activation and profile changes,
preserve shared native caches, user defaults and unrelated work, and repeat
both in-project and outside-project native inventory checks. Published tags
and artifacts provide the independent product recovery points.
