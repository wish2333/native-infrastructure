---
origin: original
date: 2026-12-19
topic: skill-curation
---

# Prune `stc`, `ste`, and `release-closure` from Public Core Skills

## Context

The initial public core tier promoted six skills (`skill-creator`, `humanizer-zh`, `report-draft`, `release-closure`, `ste`, and adapted `stc`). At the same time, we clarified the boundary between the public workspace repository and the private local skill-development repository: public core should only contain vetted, portable practices worth endorsing outward, rather than mirroring everything under local development.

## Decision

Remove `stc`, `ste`, and `release-closure` from `skills/core/` and `skills/registry.public.json`, leaving three vetted original skills in public core (`skill-creator`, `humanizer-zh`, `report-draft`). Decouple `report-draft` from `stc` so it stands on its own with four direct plain-writing constraints.

## Consequences

- Public core stays lean and intentional: every skill shipped in `skills/core/` reflects active conviction rather than filler or rigid rule sets.
- `report-draft` no longer carries a broken dependency on a pruned skill.
- Local-only records remain decoupled in `.local/registry.local.json`, keeping the private authoring repo unaffected.

## Revisit When

Revisit if a simpler, battle-tested alternative for technical writing style checks or release closure emerges and passes an A/B evaluation under `experiments/`.
