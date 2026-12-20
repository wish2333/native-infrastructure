---
origin: original
---

# Standard Operating Procedures (SOPs)

Portable, tool-agnostic workflow skeletons (e.g., development, reading, knowledge governance). Keep machine-specific paths and tool bindings out of SOP files; reference logical roots from `bootstrap/machine.example.yaml` instead.

## Available SOPs

- [`dev-workflow.md`](dev-workflow.md) — light and standard development tracks wired to repo verification gates.
- [`reading-to-notes.md`](reading-to-notes.md) — source capture, judgment-first reading, standalone notes, and selective skill distillation.
- [`knowledge-governance.md`](knowledge-governance.md) — inbox, filtering, structured import, indexing, redaction, and periodic review.
- [`session-archive.md`](session-archive.md) — private incremental cross-agent session archive (including Hermes and subagent sessions) and lexical-first lookup.
- [`rule-promotion.md`](rule-promotion.md) — human-gated propose / approve / apply loop for rule and skill edits.
- [`context-roi-audit.md`](context-roi-audit.md) — low-frequency audit to replace enforceable prose with code/lint/tests and run optional blinded A/B/C ablations.
