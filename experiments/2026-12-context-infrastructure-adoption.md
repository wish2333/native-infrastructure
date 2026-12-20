---
origin: original
status: evaluated
decision: adapt # adopt | adapt | reject
date: 2026-12-19
upstream: "https://github.com/grapeot/context-infrastructure"
---

# Experiment: Adopting Reusable Structure from `context-infrastructure`

## Hypothesis

`grapeot/context-infrastructure` separates a personal AI workspace into a **reusable layer** (blank templates & scripts), a **demonstration layer** (structure worth studying), and a **non-reusable layer** (one author's personal axioms & lived experiences). Borrowing only the lowest-friction reusable templates should speed up new-device / new-user onboarding without bloating the root directory or duplicating our existing `AGENTS.md` and `skills/external/CATALOG.md`.

## Setup (A vs. B)

- **A (Baseline)**: Current workspace (`AGENTS.md` routing, `bootstrap/machine.example.yaml`, `skills/external/CATALOG.md`, `experiments/`, `docs/opinions/`).
- **B (Candidate)**: Upstream `grapeot/context-infrastructure` components evaluated individually.
- **Metrics**: Maintenance cost, duplication with existing files, runtime coupling, and value for a fresh clone.

## Component-by-Component Assessment

| Component | A (Baseline) | B (Candidate) | Decision | Notes |
|---|---|---|---|---|
| Blank `USER.md`, `SOUL.md`, `COMMUNICATION.md` templates | Missing; new clones only configure paths in `machine.yaml` | Minimal fill-in templates under `rules/` | **Adapt** | Placed under `bootstrap/templates/` to keep the root clean and stay within the existing allowlist |
| `docs/SKILL_ECOSYSTEM.md` | Already covered by `skills/external/CATALOG.md` | Separate external skill index | **Reject** (duplicate) | Keep `CATALOG.md` as the single external skill index |
| `rules/WORKSPACE.md` | Already covered by `AGENTS.md` routing table | Extra file routing table | **Reject** (duplicate) | Avoid two competing routing tables |
| `periodic_jobs/ai_heartbeat/` | No scheduled reflector loop | Observer/reflector scripts tied to OpenCode Server API | **Defer / Reject for now** | Runtime-coupled; revisit only if a tool-agnostic need arises |
| Upstream 43 axioms & personal skills | Own `docs/opinions/` & `skills/core/` | Author's distilled principles | **Reject** | Upstream itself marks these non-reusable; opinions must come from our own work |

## Trade-offs & Failure Boundaries

- Putting blank templates in `bootstrap/templates/` avoids cluttering the root and ensures personal answers never get confused with tracked repo rules.
- Users copy these templates into their local ignored config (e.g., `.local/` or `~/.config/ai-workspace/`) rather than editing the tracked blanks directly.

## Decision

- [ ] `adopt` — Integrate directly into the public main repo.
- [x] `adapt` — Keep only the three blank templates under `bootstrap/templates/`; reject duplicated indexes, author-specific axioms, and runtime-coupled cron scripts.
- [ ] `reject` — Do not adopt; keep this record as evidence.

## Follow-up

- Added: `bootstrap/templates/{USER,SOUL,COMMUNICATION}.md`.
- Next: Check `check_public_boundary.py` and keep `docs/opinions/` strictly for first-hand, long-term judgments.
- Deep-dive follow-ups (2026-12-19): [cross-agent session archive](./2026-12-cross-agent-session-archive.md) (`adapt`, SOP added) and [human-gated rule promotion loop](./2026-12-rule-promotion-loop.md) (`adapt`, SOP added). The component-level "defer" on `ai_heartbeat` stands for its cron/OpenCode trigger; only the propose/approve/apply gate is adapted.
