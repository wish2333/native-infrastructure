---
origin: original
status: completed
decision: adapt
date: 2026-12-19
upstream: "https://github.com/cursor/plugins/tree/main/pstack"
---

# Experiment: Multi-Host Skill Validation without a Generated Tree

## Hypothesis

The validation rules behind pstack's generated Claude Code tree (`<pstack>/scripts/generate-pstack-harness-trees.mjs`, `37a77f7`) catch portability defects that the current `scripts/check_skills.py` misses, and can be adapted without copying the derived-tree design. This workspace installs core skills into five hosts by symlink from one source (`skills/registry.public.json`), so single-source maintenance is already guaranteed; the applicable part is the validation.

## Setup (A vs. B)

- **A (Baseline)**: `scripts/check_skills.py` before this change — `SKILL.md` presence, frontmatter `name` equals directory name, non-empty `description`, relative links **inside SKILL.md** exist, registry entry/origin, optional counts.
- **B (Candidate)**: same script plus adapted checks from pstack:
  1. directory name matches lowercase hyphenated words, at most 64 characters;
  2. every relative markdown link in **every** `.md` inside the skill exists **and stays inside that skill directory** (strict hosts reject resources outside the installed skill package);
  3. every `.md` inside the skill is scanned for host-specific vocabulary — Cursor tool names, Cursor paths and fields, Claude Code-only tool names, `allowed-tools` frontmatter, host model slugs.
- **Not adopted from pstack**: generated adapter tree, adapter mapping table, and byte-level tree staleness check. They solve copy-based host trees; this repo installs one source via symlinks and `scripts/registry.py --check` already detects link drift.
- **Task set**: (1) run A and B on the three current core skills; (2) run both on seven synthetic single-defect fixtures: clean, bad slug, name mismatch, link escaping the skill directory, broken link in `references/notes.md`, host tool name in body, host-specific frontmatter field.
- **Metrics**: defects caught, false positives on a clean skill, added code surface.

## Results

| Fixture | A (Baseline) | B (Candidate) | Notes |
|---|---|---|---|
| clean skill | pass | pass | No false positive |
| bad slug (`Bad_Slug`) | pass | **fail** | A had no slug check |
| frontmatter name mismatch | fail | fail | Parity |
| link escaping the skill dir | pass | **fail** | Target existed, so A accepted it |
| broken link in `references/notes.md` | pass | **fail** | A checked `SKILL.md` only |
| host tool name in body (`AskQuestion`) | pass | **fail** | Term scan |
| host field `allowed-tools:` in frontmatter | pass | **fail** | Term scan |

On the real core skills, A passed; B initially failed with exactly 2 issues, both in `humanizer-zh`: its Claude Code `allowed-tools` block (`Read`, `Write`, `Edit`, `AskUserQuestion`). The block was removed; its instruction body never referenced those tool names. After the fix B passes (`3 core skill(s)`), the skill validator reports 0 errors and 0 warnings, and `--check-counts` matches (`core_dirs=3`, `public_total=71`).

## Trade-offs & Failure Boundaries

- **No generated tree.** Keep symlink-only installation: derived trees double installed skills (pstack puts its tree outside the plugin folder for that reason) and add a staleness CI surface. Our registry already checks drift, so only the validation was worth taking.
- **Static term list.** The scan is a curated list of host names, paths, frontmatter fields and model slugs; an unlisted host-specific term passes. It also does not strip code blocks for the term scan, so quoting a host tool name in an example would be flagged. That is intended for portable core skills; if a core skill ever needs host vocabulary, add a documented adapter rather than silently exempting it.
- **False sense of security.** Passing means no known marker and no escaped/broken link; it does not prove the instructions work on every host. Behavioural triggering across hosts was not measured.
- **Removal consequence.** `humanizer-zh` no longer restricts tools on hosts that honour `allowed-tools`; it falls back to each host's default tool set. Its instructions did not depend on that list.

## Decision

- [ ] `adopt` — Integrate directly into the public main repo.
- [x] `adapt` — Add the three validation checks to `scripts/check_skills.py`; drop the generated tree, adapter mapping table, and tree staleness check.
- [ ] `reject` — Do not adopt; keep this record as evidence.

## Follow-up

- Changed: `scripts/check_skills.py` (slug, all-markdown link containment, host-term scan); `skills/core/humanizer-zh/SKILL.md` (removed host-specific `allowed-tools` block).
- Run `python3 scripts/check_skills.py --check-counts` before commits; registry drift stays covered by `python3 scripts/registry.py --check`.
