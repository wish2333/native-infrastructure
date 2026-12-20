---
origin: original
date: 2026-12-19
topic: ai-native-practice
---

# Four Judgments That Survived Real AI-Native Practice

## 1. Acceptance Criteria Beat Step-by-Step SOPs

- **The claim**: Write exhaustive, deterministic step-by-step instructions so agents never go off-script.
- **What actually happened**: Over-prescriptive prose prompts bloat context and break as models improve. Clear **done criteria** + deterministic checks (scripts, validators, tests) hold up far longer.
- **My call**: Encode hard invariants as scripts/gates (`check_skills.py`, `check_public_boundary.py`); keep prose instructions short and outcome-oriented.

## 2. Single-Thread Default Beats Multi-Agent Orchestration by Default

- **The claim**: Parallel swarms of specialized agents unlock effortless speedups on every task.
- **What actually happened**: Multi-agent coordination multiplies token cost and review surface while creating subtle drift across shared state.
- **My call**: Default to a single focused agent thread. Reach for parallel subagents only for genuinely independent read/research/eval branches.

## 3. Keep "Desirable Difficulties" for Human Skill Formation

- **The claim**: Delegate every hard step to AI to maximize raw output volume.
- **What actually happened**: Outsourcing understanding yields outputs you cannot explain, debug, or defend—eroding judgment over time.
- **My call**: Automate formatting, boilerplate, and mechanical checks freely; deliberately keep problem framing, architecture trade-offs, and final verification human-owned.

## 4. A Disproven Experiment Is More Valuable Than a Borrowed Hype List

- **The claim**: Collect every trending skill and prompt pattern into your main setup.
- **What actually happened**: Unvetted collections turn into bloated, conflicting rule piles.
- **My call**: Require an `experiments/` A/B record before promoting external practices, and publicly keep `reject` decisions so future iterations don't repeat dead ends.
