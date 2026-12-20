# AI-Native Workspace

A live, portable AI-Native workspace structured as an outward-facing open-source repository.

Instead of maintaining a separate "showcase copy" alongside a messy local folder, this repository **is** the actual working root—using an allowlist-only `.gitignore` and a dual-layer skill registry to keep private data, local paths, and machine-specific overrides completely decoupled from the public framework.

## Three Layers at a Glance

| Layer | Location | What Lives Here |
|---|---|---|
| **Original work** | `skills/core/`, `sops/`, `docs/opinions/` | Self-developed skills (`origin: original`), adapted skills with explicit upstream diffs (`origin: adapted`), portable SOPs, and battle-tested judgments |
| **External catalog** | `skills/external/` | Intent-only upstream repositories, install notes, and a parameterized installer (`install.py`) — no vendored third-party code or dynamic lock state |
| **A/B evolution** | `experiments/`, `docs/decisions/` | Side-by-side records (`adopt` / `adapt` / `reject`) that govern what enters the main tree, including disproven ideas |

Device-specific roots, private skills, and local overrides live outside Git (`~/.config/ai-workspace/` or ignored `.local/`).

## Quick Start (New Device)

1. Clone this repository to any location on your machine.
2. Copy `bootstrap/machine.example.yaml` to `~/.config/ai-workspace/machine.yaml` (or `.local/machine.yaml`) and fill in your local roots and enabled `profiles`.
3. Point your agent at `bootstrap/SETUP.md` (or run directly):
   ```bash
   python3 skills/external/install.py --check
   python3 scripts/registry.py --check
   python3 scripts/check_skills.py
   python3 scripts/check_public_boundary.py
   ```
4. Review the planned symlink additions before running `--apply`.

## Repository Map

- `AGENTS.md` — Lightweight, tool-agnostic global rules and routing.
- `CONTRIBUTING.md` — Provenance rules (`origin`), A/B admission gate, and security boundary.
- `bootstrap/` — Cross-device configuration schema (`machine.example.yaml`) and agent setup guide (`SETUP.md`).
- `skills/` — `core/` (original & adapted), `templates/` (parameterized), `external/` (catalog & installer), and `registry.public.json`.
- `sops/` — Portable workflow skeletons.
- `experiments/` — Standardized A/B evaluation cards (`TEMPLATE.md`) and real outcomes.
- `docs/` — `architecture/` (system design), `opinions/` (first-hand judgments on "best practices"), and `decisions/` (lightweight ADRs).
- `scripts/` — `registry.py` (dual-layer assembler), `check_skills.py` (manifest/frontmatter/link/portability checks), and `check_public_boundary.py` (allowlist & leak gate).

## Design References

- [`grapeot/context-infrastructure`](https://github.com/grapeot/context-infrastructure) — Reusable vs. demonstration vs. non-reusable split.
- [`cursor/plugins` `pstack`](https://github.com/cursor/plugins/tree/main/pstack) / [`gannonh/open-pstack`](https://github.com/gannonh/open-pstack) — Single source of truth and automated validation checks.
- [`AGENTS.md`](https://github.com/agentsmd/agents.md) & `SKILL.md` open conventions — Minimal cross-agent denominator (`name`, `description`, plain Markdown).

## License

[MIT](LICENSE)
