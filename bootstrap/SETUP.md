---
origin: original
---

# Device Bootstrap Guide (`SETUP.md`)

Instructions for an agent (or human) setting up this workspace on a new or secondary device.

## Step 1: Locate or Create the Local Machine Profile

1. Check `$AI_WORKSPACE_CONFIG`, then `~/.config/ai-workspace/machine.yaml`.
2. If missing, copy `bootstrap/machine.example.yaml` to `~/.config/ai-workspace/machine.yaml`, ask the user for any device-specific roots (`external_repos_dir`, optional `vault_root`, optional `private_skills_repo`), and select `profiles`.
3. Do **not** store API keys, tokens, or passwords in `machine.yaml`. Keep secrets in the OS keychain or an ignored local `.env.local`.

## Step 2: Verify Directory Existence & Safety

- Confirm each non-empty root in `machine.yaml` exists and is readable.
- Skip optional profiles (e.g., `knowledge`) when their corresponding root is empty.

## Step 3: Assemble Unified Skill Registry

1. Read `skills/registry.public.json` (tracked in this repo).
2. If `local_registry` exists in `machine.yaml`, merge `local_only` and `overrides` on top of the public manifest.
3. Run a read-only drift check first:
   ```bash
   python3 scripts/registry.py --check
   ```
4. Present the planned symlink additions/removals to the user. Apply only after approval:
   ```bash
   python3 scripts/registry.py --apply
   ```

## Step 4: Verify Public Boundary

If you plan to commit changes back to this repository from this device:

```bash
python3 scripts/check_public_boundary.py
```

Maintain a private, Git-ignored `deny-patterns.txt` (`$AI_DENY_PATTERNS`, `~/.config/ai-workspace/deny-patterns.txt`, or `.local/deny-patterns.txt`) — never copy its entries into tracked files or `.gitignore`.

### Local Deny-List Curation Standard

Populate `deny-patterns.txt` strictly from **verified local inspection** rather than guessing:

1. **Include high-signal private identifiers** (one literal substring or `re:<regex>` per line):
   - **Machine identity**: OS username (`whoami`), hostname (`hostname`, `scutil`), and `machine_id` from `machine.yaml`.
   - **Private network addresses**: non-public host IPs or internal domains not already covered by RFC1918 checks.
   - **Private data roots**: non-generic directory/file names under your local knowledge roots or excluded folders (including `.git/info/exclude` entries).
   - **Private repos & local tools**: local-only repository, app, or tool directory names that must not appear in public docs.
   - **Host-specific local paths**: dot-directories or app-data paths tied to a single machine's installation.
2. **Exclude generic or intentionally public terms**:
   - Skip common words (`workspace`, `memory`, `repos`, `life`, etc.) that trigger false positives in ordinary prose.
   - Use word-boundary regexes (e.g., `re:\bshort-name\b`) when a private repo name is a prefix of common English words.
   - Do not block intentional public upstream repository names listed in `skills/external/CATALOG.md`.
3. **Verify zero false positives**: after updating `deny-patterns.txt`, run `python3 scripts/check_public_boundary.py` and confirm it exits `0`.
4. **Understand the regex boundary**: deny lists catch known strings and formats only. Exact personal counts (session totals, archive sizes, client build numbers) in `experiments/` or changelogs still require manual desensitization review before publishing.
