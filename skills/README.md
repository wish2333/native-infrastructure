---
origin: original
---

# Skills

Organized into three clear tiers:

- `core/` — Portable, self-developed skills (`origin: original` or `adapted`), free of local paths.
- `templates/` — Parameterized skill templates using abstract placeholders (e.g., `${VAULT_ROOT}`).
- `external/` — Intent-only reference catalog (`CATALOG.md`, `catalog.json`) and parameterized installer for third-party skills. Upstream code is not vendored here.

## Unified Registry

- `skills/registry.public.json` is the tracked source of truth for public, templated, and external skills.
- Machine-specific private skills (`local_only`) and local customizations (`overrides`) live in your local `registry.local.json` and are merged at runtime by `scripts/registry.py`.

## Lifecycle & Source of Truth

To prevent drift, each piece of information has a single owner. Tracked repository files store **intent** only (upstream URL, role, skip list, reason); dynamic **state** (versions, commits, folder hashes, timestamps) stays in the tool that installs it; and human-readable inventory tables are **derived by script**, never hand-copied.

| Category | Source / Owner | Update Mechanism | Where State Lives |
|---|---|---|---|
| **Self-developed global** | Private or public skills repo (symlinked into `${AGENTS_HOME}/skills`) | Edit source repo and commit | Git `HEAD` |
| **External Git-cloned** | Upstream repo under `${EXTERNAL_REPOS_DIR}` (symlinked into `${AGENTS_HOME}/skills`) | `git pull` + `skills/external/install.py --check` | Git `HEAD` |
| **External package-managed** | `npx skills` entries copied into `${AGENTS_HOME}/skills` | `npx skills update` | Host `.skill-lock.json` |
| **CLI / app-managed** | Third-party CLI tools or desktop apps writing directly to `${AGENTS_HOME}/skills` | Each tool's own updater | Tool version output |
| **Local / workspace / host-native** | Local containers, per-vault skills, or host built-ins (never pushed to public repo) | Manual or host app update; assembly controlled via `registry.local.json` | Local disk |

### Anti-Drift Gates

- `python3 scripts/check_skills.py --check-counts` enforces intent-only `skills/external/catalog.json` (no dynamic lock/version keys), aligned catalog docs, and registry parity.
- On each machine, generate any human-readable inventory table (e.g., `SKILLS-LIST.md`) from disk state, `.skill-lock.json`, and Git `HEAD` instead of maintaining duplicates by hand.
