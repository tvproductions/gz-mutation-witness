# Project agent instructions

Read [AGENTS.skills-first.md](AGENTS.skills-first.md) for this project's development stack.
Add project-owned rules, verification commands, and operational skill routing here.

This project selects the **lite** gz-skills profile in `.gz-skills/settings.json`.
Codex and Claude use repository-scoped `skills-first-starter` configuration;
Backplane remains disabled. The canonical project update skill is
[update-gz-template](.claude/skills/update-gz-template/SKILL.md), readable by either
host. Keep one copy because the starter rejects duplicate host discovery surfaces.
The active [starter lock](.gz-starter/bundle.lock.json) pins 0.12.1.
See [installation evidence](.skills-first/installation-evidence.md) for verified
versions, host discovery, scope controls, and remaining acceptance limits.

Project architectural decisions are recorded in [docs/decisions](docs/decisions).
