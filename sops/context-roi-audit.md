---
origin: original
---

# Context ROI Audit & Rules-to-Code SOP

Low-frequency governance workflow for auditing agent-facing prose (`AGENTS.md`, skills, rules, SOPs, architecture/spec Markdown), pushing enforceable rules down into deterministic checks (code, types, linters, tests, CI), and proving whether remaining prose earns its context window budget.

Unlike routine doc-alignment editing (which keeps documentation accurate and free of stale entries), this SOP treats unstructured instructions as **context liabilities** that must justify staying in text.

## When to use

- Agent-facing rules, skills, or docs have grown noticeably and overlap or slow down execution.
- A recurring failure keeps happening despite being written down in prose.
- Periodic (e.g., quarterly) workspace or repository slimming.

Do **not** use for routine post-task cleanup, fixing a single typo, or aligning docs after a feature commit.

## Phase 1 — Static Inventory & Rules-to-Code (Safe Default)

1. **Inventory every agent-facing file and its byte size** using standard tools (adjust paths to your repository):
   ```bash
   wc -c AGENTS.md README.md CONTRIBUTING.md sops/*.md docs/**/*.md 2>/dev/null | sort -n
   ```
2. **Classify every rule/statement into exactly one bucket**:
   - **Duplicate of code, types, or existing checks** — delete the prose.
   - **Mechanically enforceable** — translate into a type constraint, linter rule, test, or repo gate (for example, `scripts/check_skills.py` or `scripts/check_public_boundary.py`), verify it fails on a synthetic bad case, and then delete the prose.
   - **Irreducible judgment** — keep only if concise, concrete, and genuinely impossible to verify mechanically.
3. **Verify before removing prose**: run the new/existing checks first so protection never drops during the refactor:
   ```bash
   python3 scripts/check_skills.py --check-counts
   python3 scripts/check_public_boundary.py
   ```
4. **Keep root instructions minimal**: leave only routing and high-leverage judgment calls that automated checks cannot catch.

## Phase 2 — Blinded A/B/C Ablation (Optional, High Cost)

Run this only when Phase 1 still leaves substantial prose whose value is unclear.

1. **Pick 1–2 representative real tasks** from the repository, with objective grading criteria and at least one edge/stress case.
2. **Pre-register the pruning cutoff before running** (example: unless the larger text set scores a median at least 2 points higher than the smaller set, drop the larger text set).
3. **Prepare three clean commits or worktrees** that differ *only* in the text under test:
   - **A**: Full current instructions/skills.
   - **B**: Domain-relevant instructions only.
   - **C**: Minimal root instructions only (zero extra skills/docs).
4. **Run 3 fresh, isolated sessions per condition** (no shared conversation history). Record which files were actually opened.
5. **Audit transcripts for leakage**: verify which files were actually read by the agent vs. merely loaded in the system prompt, and confirm no condition leaked extra context.
6. **Blind evaluation**: strip branch names, SHAs, and identifying notes from diffs and build outputs. Score with an independent judge plus automated probes/tests.
7. **Prune and convert failures**:
   - Report the scorecard, files never opened, and where extra text helped or hurt.
   - Delete every instruction/skill that fails the pre-registered cutoff.
   - Convert any recurring failure mode into a test or lint rule rather than adding more prose.

## Failure boundaries

- Running Phase 2 inside a single session that already read the full rules contaminates the baseline; always use clean isolated sessions.
- Without pre-registered cutoffs, reviewers tend to rationalize keeping familiar text.
- Do not turn this heavy quarterly audit into an always-on skill; keep it as a manual SOP invoked only when needed.

## Verification

- Every deleted rule in Phase 1 either duplicated an existing mechanism or is now covered by a passing check that fails on a bad fixture.
- Any Phase 2 decision records the pre-registered cutoff, sample count per condition, leakage audit result, and blinded scores (for example, in `experiments/`).
