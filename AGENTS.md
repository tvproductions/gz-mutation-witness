# Project agent instructions

Read [AGENTS-gzlite.MD](AGENTS-gzlite.MD) for this project's development stack.
Add project-owned rules, verification commands, and operational skill routing here.

This project selects the **lite** gz-skills profile in `.gz-skills/settings.json`.
Codex and Claude use repository-scoped `gzlite-0-19-0` configuration with
Backplane disabled. The `gzlite:gzl-update` plugin skill owns template updates.
The active [GZ Lite lock](.gzlite/bundle.lock.json) pins 0.19.0.
See the [maintenance record](docs/handoffs/2026-12-03-dependency-maintenance.md)
for the current checks and the
[installation receipt](docs/handoffs/2026-11-22-skill-installation.md) for
historical host-discovery evidence.

Project architectural decisions are recorded in [docs/decisions](docs/decisions).
