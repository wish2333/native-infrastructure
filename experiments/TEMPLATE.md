---
origin: original
status: template
decision: pending # adopt | adapt | reject
date: YYYY-MM-DD
upstream: ""
---

# Experiment: <Short Title>

## Hypothesis

What specific problem does this solve, and why might the candidate outperform our current baseline?

## Setup (A vs. B)

- **A (Baseline)**: Current workflow / rule / skill.
- **B (Candidate)**: Proposed practice or upstream mechanism (`<link>`).
- **Task set**: 2–5 concrete, repeatable tasks used for both A and B.
- **Metrics**: Success criteria, time/turn cost, failure modes, maintenance burden.

## Results

| Task | A (Baseline) | B (Candidate) | Notes |
|---|---|---|---|
| Task 1 | | | |
| Task 2 | | | |

## Trade-offs & Failure Boundaries

Where did B help? Where did it break or add unnecessary overhead?

## Decision

- [ ] `adopt` — Integrate directly into the public main repo.
- [ ] `adapt` — Integrate a modified version (link changes below).
- [ ] `reject` — Do not adopt; keep this record as evidence.

## Follow-up

- Files changed or PR/ADR link:
