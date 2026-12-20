---
origin: original
---

# Development Workflow SOP

Portable, tool-agnostic workflow for turning a requirement into minimal, verifiable, reversible repository changes. Two tracks keep simple work lightweight while protecting high-impact changes with explicit verification and review.

## Track Selection

- **Light track**: small fixes, prototypes, isolated doc edits, or exploratory checks. Skip formal specs; go straight to build and verify.
- **Standard track**: multi-file changes, cross-boundary interfaces, skill/script additions, or changes that affect repository gates.

## Light Track

1. Confirm scope and affected files before editing.
2. Make the minimal change and run real verification (not just syntax checks).
3. Run repository gates and commit with one concise message.

## Standard Track

| Stage | Goal | Exit Criterion |
|---|---|---|
| **1. Define** | Clarify the problem, constraints, and non-goals | Every assumption is grounded in actual files or user confirmation |
| **2. Design** | Specify boundaries, data shapes, and failure handling | Cross-file contracts and rollback path are clear before coding |
| **3. Build & Verify** | Implement the minimal change and test real behavior | Automated checks pass and real command output confirms behavior |
| **4. Review** | Inspect blast radius, edge cases, and prose/code hygiene | No unintended diffs, dead paths, redundant comments, or leaked private data |
| **5. Commit & Register** | Record the change and update wiring if skills changed | Clean commit plus verified registry/link state |

## Shared Closeout Gates

Run the checks relevant to what changed before committing:

```bash
python3 scripts/check_skills.py --check-counts
python3 scripts/check_public_boundary.py
python3 scripts/registry.py --check
```

- When adopting an external tool, framework, or workflow, record an A/B evaluation in `experiments/` first rather than editing the main tree directly.
- Record durable structural trade-offs as a short ADR in `docs/decisions/`.
- Never commit secrets, personal paths, caches, or disposable scratch outputs.

## Failure Boundaries

- Do not turn a one-off prototype into a permanent rule or skill without repeated real-world evidence (see `sops/rule-promotion.md`).
- When modifying a project inside its own repository, follow that repository's local rules rather than forcing this workspace's layout onto it.
