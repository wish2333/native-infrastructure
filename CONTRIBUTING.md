---
origin: original
---

# Contributing & Evolution Rules

This repository is both a live workspace and an outward-facing showcase of tested AI-Native practices.

## 1. Provenance (`origin`)

Every skill, SOP, and substantive doc must declare its origin in frontmatter:

- `origin: original` — Written from first-hand practice here.
- `origin: adapted` — Derived from an upstream source. Must state the upstream URL and what was changed.
- `origin: reference` — Index or catalog pointing to external work (upstream code is not copied into this repo).

## 2. Adopting External Practices (A/B Gate)

Do not copy trendy workflows directly into the main tree. Follow this loop:

1. Open `experiments/YYYY-MM-slug.md` from `experiments/TEMPLATE.md`.
2. Run **A (current baseline)** vs. **B (candidate)** on the same concrete task set.
3. Record gains, added complexity, and failure boundaries.
4. Close with one decision: `adopt`, `adapt`, or `reject`. Keep `reject` records—disproven ideas are valuable evidence.

## 3. Public Boundary & Security

- `.gitignore` is **allowlist-only**. Never add private directory names or personal paths to `.gitignore`.
- Store device-specific paths, local overrides, private skills, and your local `deny-patterns.txt` outside tracked files (see `bootstrap/SETUP.md` Step 4 for the deny-list curation standard).
- Never commit API keys, tokens, credentials, personal data, or un-desensitized personal run counts (session totals, archive sizes, exact client build numbers).
- Run `python3 scripts/check_public_boundary.py` before every commit.
- Enable the tracked local pre-commit hook once per clone: `git config core.hooksPath .githooks`.

## 4. Portable Scripts & Runnable Docs

- **Cross-platform Python 3 over shell scripts**: Do not add `.sh` / bash-only scripts to tracked public directories. Write portable Python 3 scripts so macOS, Linux, and Windows terminals behave identically.
- **Document every script**: Each script subdirectory must include a `README.md`, and every script must provide a module docstring and `--help` covering required flags or environment variables. Fail fast with a clear message when required inputs or external clones are missing.
- **No zombie commands in public docs**: Every executable script invocation or repo script path referenced in tracked public Markdown docs must exist inside this repository (no `<placeholder>` escapes; enforced by `python3 scripts/check_skills.py --check-counts`).
- **License boundary**: Do not vendor third-party code that lacks an explicit open-source license; keep it as an external dependency configured via environment variable or CLI flag.
