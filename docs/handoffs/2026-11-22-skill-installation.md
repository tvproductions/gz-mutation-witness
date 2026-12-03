# Project skill installation — 2026-11-22

Scope: repair the incomplete installation from `be9175b`, add Codex project
activation, and record the user's explicit **lite** selection. Existing starter,
component, application, ADR-policy, and release pins are preserved. This is
development-host setup, excluded from the product release scope; application
metadata and lock remain at 0.2.0. No release was prepared or published.

## Selected sources

| Component | Version | Exact commit |
| --- | --- | --- |
| gz-starter | 0.12.0 | `7303deff043231d8bcbb789e52efdbdde6b7e2f0` |
| gz-skills | 0.14.0 | `0cbd2359c64b473d6c109e1296118f2475057fbc` |
| Superpowers | 7.0.2 | `22f0b463e7a5e579904dd6211a520321035526f7` |

GitHub's official release API reported gz-skills v0.14.0 as latest, published
2026-11-21T17:31:57Z. Annotated release tags resolved to the starter and gz-skills
commits above. This bounded check did not assess every project dependency or
upgrade any component. The starter was executed from an archive of its exact
selected commit with locked uv, managed Python 3.14.10, and no default dev groups.

## Applied setup

- Reviewed `localize --host codex` and `localize --host claude` previews from the
  pinned starter. Applied the Codex project configuration; Claude required no
  activation changes. The adoption lock retains its original `host: claude`;
  Codex is an additional host with project-local activation.
- Registered Claude's exact Git marketplace using
  `claude plugin marketplace add https://github.com/tvproductions/gz-starter.git#7303deff043231d8bcbb789e52efdbdde6b7e2f0 --scope project`.
  Preserved the original project settings, including `autoUpdate: false`, after
  the native registration normalized them.
- Installed `gz-skills@skills-first-starter` and
  `superpowers@skills-first-starter` with Claude's `--scope project` option.
  Codex resolved the configured pair natively, without `plugin add` or a
  user-scoped marketplace registration.
- Used the selected gz-skills `project_settings.py` helper to inspect,
  initialize, and select `lite`, after the user selected it. No `.gzkit/`
  directory is present. Backplane remains disabled in both hosts.
- Kept the original `.claude/skills/update-gz-template/SKILL.md` as the sole
  canonical update skill; AGENTS links it for either host. A temporary Codex copy
  caused the starter's duplicate-surface rejection and was removed. The final
  starter `status` reports `configured`, with no pending files; its built-in
  runtime-readiness value remains `unverified` by design.

## Verification

| Check | Result |
| --- | --- |
| Codex CLI/app-server 0.171.0, fresh `skills/list` in this repo | PASS: 21 gz-skills and 15 Superpowers skills enabled, zero discovery errors, including `gz-skills:gzs-router` and `superpowers:using-superpowers` |
| Actual Codex source revisions | PASS: both cached Git HEADs match the selected commits, with clean tracked trees |
| Claude Code 2.1.330 native inventory | PASS: both plugins installed and enabled at project scope for this repo; `plugin details` enumerates 21 and 15 skills |
| Actual Claude source contents | PASS: installation registry commits match pins; all 151 gz-skills and 236 Superpowers tracked files byte-match verified source trees |
| Claude marketplace source | PASS: native checkout HEAD matches the selected starter commit |
| Outside-project controls in `/private/tmp` | PASS: fresh Codex discovery has no starter skills and zero errors; Claude reports both project plugins disabled and `projectEnabled: false` |
| User defaults | PASS: before/after hashes of both user configuration files match |
| `uv run --locked pre-commit run --all-files` | PASS: Ruff check, Ruff format, ty, unittest |

Initial observations retained: Claude's install reported `not_found` before
native marketplace registration; registration and a subsequent scoped install
resolved it. The first starter environment attempt tried downloading dev-group
packages through the restricted network and failed; the helper's dependency-free
locked runtime succeeded with `--no-default-groups`. Sandbox protection required
an approved escalation to write repository `.codex` settings. No rejected
approval was bypassed or user-wide activation substituted.

The old `gz-skills@gzfactory-development` installation belongs to the local
marketplace `/Users/jeff/Documents/Code/gzfactory`. Its catalog deliberately pins
`d6acc26e28ca1c4f43e5bb46d8973021d7d006c3` (0.8.3); it remains disabled here.
That other repository and its marketplace were not changed.

## Limits and rollback

Fresh Codex native discovery is verified. A fresh desktop conversation's skill
picker/model invocation and Claude model-session startup are not verified by
these CLI checks; open a new project session to load the new setup. This receipt
does not certify full starter engineering/adoption conformance, wider dependency
freshness, other operating systems, or Backplane readiness.

Rollback for the tracked setup removes the added `.codex/config.toml`,
`.gz-skills/settings.json`, this receipt, and the AGENTS additions. Preserve
shared native caches and other projects; any native uninstall must target this
project's installation only. Original `.claude` configuration and the starter
lock are unchanged.
