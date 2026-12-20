# Changelog

Only meaningful, verified changes to the public workspace framework and tested decisions are recorded here.

## Unreleased

### Initial Public Release
- Allowlist-only `.gitignore` separating the portable public framework from local data, private skills, and machine config (`bootstrap/machine.example.yaml`).
- Unified dual-layer skill registry (`skills/registry.public.json` + local overlay) assembled by `scripts/registry.py`.
- Three self-contained core skills under `skills/core/` (`skill-creator`, `humanizer-zh`, `report-draft`) and an intent-only external catalog under `skills/external/` (68 reference entries, zero vendored third-party code).
- Portable SOPs under `sops/`, including cross-agent session archive (`scripts/session-archive/`), human-gated rule promotion, and context ROI audit.
- Evaluation records under `experiments/`, first-hand notes under `docs/opinions/`, and ADR under `docs/decisions/`.
- MIT LICENSE and tracked pre-commit hook (`.githooks/pre-commit`).
- Automated CI and local verification gates: `scripts/check_public_boundary.py`, `scripts/check_skills.py --check-counts`, and gitleaks secret scanning.
