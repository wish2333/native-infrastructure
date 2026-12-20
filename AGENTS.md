---
origin: original
---

# AGENTS.md

Global rules and routing for any agent working inside this workspace. Keep this file lightweight, tool-agnostic, and free of machine-specific paths.

## Core Principles

1. **Single source of truth**: Maintain rules, SOPs, and skills in one place; generate tool-specific views with scripts rather than hand-editing duplicates.
2. **Public vs. local boundary**: Never write absolute user paths (`/Users/...`, `/home/...`), private IPs, secrets, or personal data-root names into tracked files. Resolve device paths through the local `machine.yaml` config (`AI_WORKSPACE_CONFIG` or `~/.config/ai-workspace/machine.yaml`).
3. **Unified registry**: All active skills—public, external, machine-specific, or locally overridden—must be declared in either `skills/registry.public.json` or the local `registry.local.json` and checked through `scripts/registry.py`.
4. **Evidence before adoption**: New external practices enter only via an `experiments/` A/B record (`adopt`, `adapt`, or `reject`).
5. **Respect ownership**: Never delete untracked local data or product-managed skill directories without explicit user approval.

## Routing

| Need | Read |
|---|---|
| Set up or verify this workspace on a device | `bootstrap/SETUP.md` |
| Add, update, or test a skill | `skills/README.md` |
| Evaluate an external best practice | `experiments/TEMPLATE.md` |
| Understand public/private & dual-layer design | `docs/architecture/README.md` |
| Read tested opinions on "best practices" | `docs/opinions/README.md` |
| Follow standard workflows | `sops/README.md` |
| Contribute or submit changes | `CONTRIBUTING.md` |

## Pre-Commit Checks

Before committing any change to tracked files:

```bash
python3 scripts/check_skills.py --check-counts
python3 scripts/check_public_boundary.py
```
