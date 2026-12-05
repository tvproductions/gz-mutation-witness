# Project agent instructions

Read [AGENTS-gzlite.MD](AGENTS-gzlite.MD) for this project's development stack.
Add project-owned rules, verification commands, and operational skill routing here.

This project selects the [**lite** gz-skills profile](.gz-skills/settings.json).
Codex and Claude use repository-scoped configuration with Backplane disabled.
See the [GZ Lite lock](.gzlite/bundle.lock.json) for pinned versions.
The `gzlite:gzl-update` plugin skill owns template updates.

[Architectural decisions](docs/decisions) ·
[Maintenance checks](docs/handoffs/2026-12-03-dependency-maintenance.md) ·
[Historical host discovery](docs/handoffs/2026-11-22-skill-installation.md)
