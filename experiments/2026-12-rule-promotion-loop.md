---
origin: original
status: completed
decision: adapt
date: 2026-12-19
upstream: "https://github.com/grapeot/context-infrastructure"
---

# Experiment: Human-Gated Rule Promotion Loop

## Hypothesis

Separating **propose** (write candidates only) from **apply** (merge a human-approved subset) reduces unauthorised rule drift and review effort compared with ad-hoc hand edits, and a deterministic guard closes gaps left by prompt-only gates. Candidates: `grapeot/context-infrastructure` `ai_heartbeat` observer + reflector (`74511fb`) and pstack `/reflect` + `/automate-me` (`37a77f7`).

## Setup (A vs. B)

- **A (Baseline)**: edit `AGENTS.md`, SOPs, or skills by hand whenever a correction comes up; the local memory service stores pages but does not change tracked rules.
- **B1**: `ai_heartbeat` — daily observer appends observations; weekly `reflector.py` (propose) writes candidates; a human ticks `- [x] 批准`; `reflector.py --apply` merges approved items.
- **B2**: pstack `/reflect` (mine the active transcript, present Accepted / Rejected / Backlog, wait for approval before editing a skill) and `/automate-me` (multi-slice transcript mining plus user questions to draft a personal `-mode` skill).
- **Task set**: (1) read observer/reflector/client source and pstack skills; (2) run the real `reflector.py` propose stage against a synthetic workspace with a stub OpenCode client in four cases: clean proposal, rogue write to `rules/`, rogue rewrite of observations, and apply-stage rogue edit; (3) compare gate placement and required review artifacts.
- **Metrics**: unauthorised-edit exposure, review artifact completeness, host/API coupling, review cost. Noise rate, real adoption rate, and review duration need live multi-week use and are **not measured** here.

## Results

| Task | A (Baseline) | B1 (`ai_heartbeat`) | B2 (pstack `/reflect`) |
|---|---|---|---|
| Propose/apply separation | None | Enforced by two CLI modes | Prompt-only: "wait for approval before editing any skill" |
| Programmatic guard | None | Propose stage hashes `rules/` before/after and exits non-zero on any change | None |
| Rogue write to rule file during propose | n/a | **exit 1**, names changed `rules/SOUL.md` | Not tested; instructions alone would not block a model that ignores them |
| Rogue rewrite of observation file during propose | n/a | **exit 0** — the snapshot covers only `rules/`, so the prompt ban on editing observations is unverified | n/a (no observation file) |
| Rogue edit during apply | n/a | **exit 0** — apply stage has no snapshot or checkbox check | n/a (single approval step) |
| Review artifact | Free-form | Candidate carries target file, exact change, reason with boundaries, and source; approve checkbox per item | Chat list of Accepted / Rejected / Backlog; no stored exact diff or source field |
| Runtime coupling | None | OpenCode Server API (`OPENCODE_BASE_URL`, password) and hardcoded workspace placeholder; `<your-model-id>` is the only model choice | Cursor workspace transcript path and `AskQuestion`; `/reflect` reads only the active transcript |
| Evidence threshold | None | Prompt asks for cross-project + repeated + clear scope; a single occurrence is not proposed | `/reflect`: must hold 6 months, change future behaviour, route to an existing skill; `/automate-me`: signals seen in 2+ slices are high-confidence, lone signals usually dropped |

### What the upstream code actually is

- `observer.py` and `reflector.py` are thin triggers: they create an OpenCode session, send a prompt, wait, and delete the session. Scanning, filtering, candidate writing, and merging are performed by the LLM agent editing files, not by deterministic code.
- `--apply` sends the whole approved-merge template to the agent again; only the prompt says to process ticked items. The final diff is not verified by the script.
- The propose snapshot is computed after the agent finishes, so it detects an unauthorised edit but cannot prevent it; recovery depends on a clean version-control state (the script tells the reviewer to use `git diff` and revert).
- pstack `/reflect` is 17 lines, routes edits only to existing skills actually used in the session, and never opens a PR. `/automate-me` requires multi-slice evidence (2+ slices), asks the user structured questions, shows drafts for feedback, and lands through a worktree PR. Both rely entirely on the model honouring the approval step.

## Trade-offs & Failure Boundaries

- **B1's propose gate is the only working deterministic control found**, and it is narrow: it protects `rules/` only, does not cover observations, and fails after the edit. Our harness showed the observation blind spot directly.
- **B2's gates are cheaper to run but textual**: they fit interactive single-session reflection; they accumulate nothing across sessions unless a human re-runs them, and `/automate-me` writes a personal style skill rather than editing global rules.
- **Host coupling**: B1 requires an OpenCode server and editing hardcoded placeholders; B2 assumes Cursor transcript layout and question tool names. Neither runs as-is on this workspace's other hosts.
- **Cost/noise**: the observer runs a full agent session per day and a reflector agent per week; review time and false-positive rate are unknown until used. No scheduling is justified yet.

## Decision

- [ ] `adopt` — Integrate directly into the public main repo.
- [x] `adapt` — Adopt only the human-gated propose/approve/apply protocol as an optional SOP: structured candidates, separate apply step, hash snapshot guard, and diff verification on apply. Do not import the OpenCode trigger scripts, the cron loop, or prompt-only gates.
- [ ] `reject` — Do not adopt; keep this record as evidence.

## Follow-up

- Added `sops/rule-promotion.md` with the portable protocol and both upstream gaps closed (snapshot covers the observation source too; apply stage is verified by diff).
- No scheduled task or hook was created.
- Revisit automation after two weeks of manual use: record candidates proposed vs approved, reviewer minutes per candidate, and any unauthorised diff.
