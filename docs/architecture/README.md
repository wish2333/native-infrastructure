---
origin: original
---

# Architecture Overview

This workspace serves as both a **live local root** and a **portable, public-facing repository**.

## Two Core Separations

1. **Public vs. private boundary**:
   - The Git root uses an **allowlist-only `.gitignore`** so private data mounts, local caches, nested repositories, and machine diagnostics never appear in tracked history or `.gitignore`.
   - Local-only excludes for legacy files live exclusively in `.git/info/exclude`.

2. **Public registry vs. local overlay (single control plane)**:
   - `skills/registry.public.json` declares portable public, templated, and external skills.
   - `~/.config/ai-workspace/registry.local.json` (private, never committed here) declares `local_only` private skills and explicit `overrides` for local customizations.
   - `scripts/registry.py` merges both layers with `~/.config/ai-workspace/machine.yaml` so every running skill on a device stays registered and drift-checked through one tool.
