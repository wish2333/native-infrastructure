---
origin: original
status: completed
decision: reject
date: 2026-12-19
upstream: "https://github.com/cursor/plugins/tree/main/pstack"
---

# Experiment: Entry Routing and Anti-Drift Wrapper (`poteto-mode`)

## Hypothesis

pstack's entry wrapper — `/poteto-mode` routes the task to a playbook, copies its steps into the todo list, and routes subagents through `poteto-agent`; `/poteto-help` answers routing questions read-only — should reduce step omission on multi-step work enough to justify its extra context. Upstream evaluated: `cursor/plugins` `pstack` tree at `37a77f7` (`poteto-mode` SKILL.md 11,238 bytes, 22 playbooks, `poteto-agent`, `poteto-help` 15,960 bytes). Our installed copy is the older community mirror (`open-pstack v1.6.11`, pstack `0.15.9`, commit `4dd040b`), whose `poteto-mode` is larger (20.9 KB) and inlines the principles.

## Setup (A vs. B)

- **A (Baseline)**: directly load one skill from disk.
  - T1: `tdd` skill (3,143 bytes) for a small failing-test fix.
  - T2: our `report-draft` skill (5,507 bytes plus two references, 10,800 bytes total) for a Chinese internal brief.
- **B (Candidate)**: read `poteto-mode` in full, match the task to its playbook, copy the playbook steps into the todo list, route any further skill it names. Running on DeepSeek Harness, where Cursor's `Task` / `TodoWrite` / per-role subagents do not exist, agents were told to use available equivalents and record incompatibilities.
- **Task set**:
  - T1: a 10-line Python bill-splitting function with one failing `unittest` suite; the fix is to distribute remainder cents. Restriction in both arms: no commit, no PR. One case per arm, fresh isolated copies of the fixture.
  - T2: a 784-byte synthetic source note; write a 250–350 character Chinese internal brief with five required elements (scope and hours, participant counts, 18% uplift, three risks, one clear next-step recommendation). One case per arm in the same directory with distinct output files.
- **Metrics**: task success and required-element coverage; steps dropped from the matched playbook (from the agents' reports — todo lists themselves were not captured); instruction bytes read; host incompatibility.

## Results

| Task | A (Baseline) | B (Candidate) | Instruction size |
|---|---|---|---|
| T1 bug fix | Replicated the failing assertion, changed the return to divide with remainder then verified; 2-line fix; `unittest` OK (3 tests) | Same fix, 3 tests OK; matched **Bug fix** playbook; reported copying all 6 steps into the todo list, then marked steps 5–6 (stage commits / open PR) skipped per the task restriction | A read 3,143 B; B read 15,965 B (poteto-mode 11,238 + bug-fix playbook 2,347 + three principle leaves 2,380) = 5.1× |
| T2 writing brief | All 5 required elements present; body 316 non-space characters (250 Han characters); one clear recommendation | All 5 required elements present; body 338 non-space characters (276 Han characters); one clear recommendation | A read 10,800 B; B reported 64,377 B total — of which pstack files were 18,055 B (poteto-mode + technical-writing + unslop, 1.7× A) and the rest (46,322 B) were this workspace's stc and humanizer-zh skills it also consulted (5.96× A total) |

- A T1 trial that shared one fixture directory between both arms was discarded: the B arm started after A had already changed the file, so its repro was contaminated. Reported T1 numbers come from fresh per-arm copies with passing/failing checks reproduced in each arm.
- `poteto-help` was reviewed statically, not live-tested: its file is 15,960 B (larger than `poteto-mode`), and its contract is to answer by linking the owning skill and handing back a paste-ready prompt instead of doing the work.

## Trade-offs & Failure Boundaries

- **No observed quality gain on these tasks.** Both arms fully solved both tasks and dropped no required step; playbook steps skipped in T1 were those the task explicitly ruled out. The wrapper's expected benefit — fewer omissions on long tasks — is untested because both tasks were short.
- **Overhead is real and one-sided.** Matched playbooks add 1.7–5.1× instruction bytes before any principle leaves; on prose, `poteto-mode` had no writing playbook and routed to generic `unslop` / `technical-writing`, while the baseline's own domain skill already covered the brief format. B additionally pulled in workspace writing rules, tripling its read volume.
- **Host mismatch.** The mode is written around Cursor's `Task`, todo tool, `AskQuestion`, model slugs, and `poteto-agent`. On this harness agents used `todo_write`, could not spawn the designated wrapper agent, and emulated the rest. The two features that make the wrapper cheap to trust (persistent mode, per-role model routing) are Cursor features.
- **Version drift.** Evaluation is on `cursor/plugins` main (`37a77f7`); the installed mirror pins an older release with a larger inlined mode file, so the measured bytes are a lower bound for what is installed today.
- **Statistics.** n=1 per arm per task, same model/harness; no blinding. Results are indicative only.

## Decision

- [ ] `adopt` — Integrate directly into the public main repo.
- [ ] `adapt` — Integrate a modified version.
- [x] `reject` — Do not make `/poteto-mode` the default entry router here. Measured context cost rose 1.7–6× with no correctness difference on these tasks, and its routing vocabulary assumes Cursor primitives this multi-host workspace does not have. The pstack skills remain available as an external catalog reference; nothing is removed.

## Follow-up

- No tracked files changed for this evaluation.
- Revisit when a long, tool-heavy task (10+ steps, helpers, explicit drift observed) can be compared in a host that provides subagents and a persistent todo list; measure omissions against the playbook, not self-report.
- If only one idea is ever borrowed, consider a read-only first-answer route like `poteto-help` — but first check its 16 KB prompt is smaller than the task it avoids.
