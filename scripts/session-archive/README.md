---
origin: adapted
---

# Session Archive Scripts

Cross-platform Python 3 scripts (no `.sh`/bash dependency) backing [`sops/session-archive.md`](../../sops/session-archive.md). All paths are parameterized via CLI flags or environment variables and contain zero local paths or usernames.

## Scripts

| Script | Purpose | External Dependency |
|---|---|---|
| `refresh_archive.py` | Incrementally exports configured upstream sources (`export_sessions.py`, one `--source` at a time), then runs `extra_export.py`. Fails fast if required env vars or the upstream clone are missing. | Python 3.11+ & local clone of [`grapeot/ai_session_export`](https://github.com/grapeot/ai_session_export) |
| `search_archive.py` | Case-insensitive regex lookup across archived `*.md` files. Uses `rg` when available on `PATH`, falling back to pure Python `re` scanning. | Python 3 stdlib (optional `rg`) |
| `extra_export.py` | Companion exporter for Hermes (`state.db` display projection, read-only) and subagent transcripts dropped by upstream (DeepSeek Harness, Grok, Claude Code sidechains). | `AI_SESSION_EXPORT_SRC` / `--upstream-src` |
| `cherry_studio_export.py` | Incremental exporter for Cherry Studio's SQLite store. Copies the DB + WAL to temp space before reading and validates output frontmatter/counts. | Python 3 stdlib only |

## Required Environment Variables

```bash
# macOS / Linux
export SESSION_ARCHIVE_DIR="<private_archive_dir>"
export SESSION_ARCHIVE_STATE_DIR="<private_state_dir>"
export AI_SESSION_EXPORT_DIR="<path_to_ai_session_export_clone>"
```

```powershell
# Windows PowerShell
$env:SESSION_ARCHIVE_DIR = "<private_archive_dir>"
$env:SESSION_ARCHIVE_STATE_DIR = "<private_state_dir>"
$env:AI_SESSION_EXPORT_DIR = "<path_to_ai_session_export_clone>"
```

Every script also accepts `--help` and explicit flags (`--archive`, `--state-dir` / `--state`, `--upstream-dir` / `--upstream-src`, `--db`, `--dry-run`, `--full`).

## Why `grapeot/ai_session_export` Is Not Vendored

Upstream has no `LICENSE` file and is a multi-module Python package tracking vendor storage formats. Keep it cloned outside this repository at `AI_SESSION_EXPORT_DIR`.
