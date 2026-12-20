---
origin: reference
---

# External Skills

- `CATALOG.md` — Intent-only, human-readable list of upstream skill repositories, install notes, and runtime dependencies (zero local paths and zero pinned versions/hashes).
- `catalog.json` — Intent-only, machine-readable catalog used by `install.py`. Dynamic state keys (`version`, `commit`, `hash`, timestamps) are rejected by `scripts/check_skills.py`.
- `install.py` — Parameterized installer that reads `external_repos_dir` and `agents_home` from `machine.yaml`, symlinks cloned collections into `${AGENTS_HOME}/skills`, and prints `npx-skills` entries read-only during `--check` (pointing to the host lockfile as source of truth).
