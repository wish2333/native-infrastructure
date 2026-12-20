---
origin: adapted
status: completed
decision: adapt
date: 2026-12-13
upstream: "https://github.com/gannonh/open-pstack"
---

# Experiment: Adopting `open-pstack` in Place of Matt Pocock Skills (`v1.3.2`)

## Hypothesis

Replacing the earlier `mattpocock/skills` (`v1.3.2`) heavy workflow set with `open-pstack` (`v1.6.11`, tracking Cursor `pstack` `0.15.9`) provides tighter engineering principles, verification habits, and single-source-of-truth structure without pulling in unused GitHub PR automation.

## Setup (A vs. B)

- **A (Baseline)**: `mattpocock/skills` `v1.3.2` (27 skills; suspended and archived locally).
- **B (Candidate)**: `gannonh/open-pstack` `v1.6.11` (`4dd040b`) under `plugins/pstack/skills/`.
- **Task set**: Daily shaping, architecture review, verification skill creation, and local git-only release closure.
- **Metrics**: Overlap with local git-only release flow, context overhead, and harness portability.

## Results

| Dimension | A (`mattpocock/skills`) | B (`open-pstack` adapted) | Notes |
|---|---|---|---|
| Principle depth | Moderate | High (23 explicit `principle-*` entries) | Strong structural framing |
| PR-only clutter | Present | Present (5 PR-specific skills) | Skipped via `catalog.json` |
| Release flow fit | Partial | Good once PR skills are skipped | Originally kept custom `release-closure` (later pruned on 2026-12-19) |

## Decision

- [x] `adapt` — Adopted 52 skills via `skills/external/catalog.json` (role `dev`), explicitly **skipping** 5 GitHub PR-specific skills (`babysit`, `fix-ci`, `fix-merge-conflicts`, `get-pr-comments`, `make-pr-easy-to-review`).

## Follow-up

- Tracked in `skills/external/CATALOG.md` and `skills/external/catalog.json`.
- Parameterized installer landed in `skills/external/install.py`.
