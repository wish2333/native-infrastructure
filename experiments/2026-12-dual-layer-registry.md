---
origin: original
status: completed
decision: adopt
date: 2026-12-19
upstream: ""
---

# Experiment: Single-Layer Manifest vs. Dual-Layer Registry

## Hypothesis

A single `manifest.json` mixing private machine-specific skills, third-party references, and portable originals blocks public open-sourcing and causes drift across devices. Splitting into `registry.public.json` + local `registry.local.json` merged by one tool keeps one control plane while preserving privacy.

## Setup (A vs. B)

- **A (Baseline)**: Single private `manifest.json` tightly coupled to one machine's paths.
- **B (Candidate)**: `skills/registry.public.json` (tracked) + ignored `registry.local.json` (`local_only` and `overrides`), merged by `scripts/registry.py` with `machine.yaml`.
- **Task set**: Real-machine `--check` drift audit across 5 product skill directories, clean-room template check, and boundary leak scan.

## Results

| Check | A (Single-layer) | B (Dual-layer) | Notes |
|---|---|---|---|
| Public open-source safety | Blocked (mixed private names/paths) | PASS (0 boundary leaks) | Automated gate verified |
| Live drift on primary workstation | 0 actionable drift | 0 actionable drift | Identical symlink behavior |
| Secondary device portability | Fails on different layouts | Clean via `machine.yaml` | Optional roots stay empty |

## Decision

- [x] `adopt` — Replaced single-layer management with `scripts/registry.py` reading both layers.

## Follow-up

- Active across both merged layers (public entries tracked in `skills/registry.public.json`; private local entries and overrides kept outside Git). Exact local entry counts are omitted from the public record.
