---
origin: adapted
---

# Session Archive and Retrieval SOP

Portable workflow for keeping one private, incremental Markdown archive of AI coding sessions across tools, and looking something up in it before re-asking. Cross-platform Python 3 scripts live directly in [`scripts/session-archive/`](../scripts/session-archive/README.md) (no `.sh`/bash dependency, zero hardcoded local paths or usernames). Upstream `grapeot/ai_session_export` is intentionally not vendored (it has no `LICENSE` file) and is supplied via `AI_SESSION_EXPORT_DIR`.

## When to use

- A past decision, instruction, error, or wording came from an earlier AI session and the tool that produced it is unknown.
- You want one searchable copy instead of several vendor history UIs.

## Privacy boundary

- An archive contains full message text, session titles, and project directories. Write it only to a machine-local private directory that Git ignores; never into a tracked or public path.
- Export state files are private too: they store session identifiers and output file names.
- Do not paste archive excerpts into public issues, commits, or docs.

## Prerequisites

1. Clone `https://github.com/grapeot/ai_session_export` outside the tracked workspace (Python 3.11+; `zstd` on `PATH` for DeepSeek Harness).
2. Set three environment variables in your shell or a private wrapper (or pass matching CLI flags — see `--help` on each script):
   ```bash
   export SESSION_ARCHIVE_DIR="<private_archive_dir>"
   export SESSION_ARCHIVE_STATE_DIR="<private_state_dir>"
   export AI_SESSION_EXPORT_DIR="<path_to_ai_session_export_clone>"
   ```
   All scripts under `scripts/session-archive/` fail fast when a required variable or upstream clone is missing.

## Export

1. Run the incremental refresh script for upstream sources plus Hermes and subagent sessions:
   ```bash
   python3 scripts/session-archive/refresh_archive.py
   ```
   Useful flags: `--dry-run` (count without writing) and `--full` (rewrite unchanged sessions). Set `SESSION_ARCHIVE_SOURCES` (or `--sources`) to customize the upstream source list (defaults to `dsh claude-code codex grok antigravity`).
   - Upstream `--source all` is intentionally avoided because it aborts when any default store is absent.
   - `scripts/session-archive/extra_export.py` covers Hermes (`state.db` display projection, read-only) and subagent sessions dropped by upstream (DeepSeek Harness, Grok, Claude Code sidechains).
2. For Cherry Studio (macOS SQLite store, pure Python stdlib, reads a throwaway snapshot instead of the live database):
   ```bash
   python3 scripts/session-archive/cherry_studio_export.py
   ```
   Pass `--db <path>` to override the default Cherry Studio database path, or `--dry-run` to preview.
3. Re-run the same commands for an incremental pass. Unchanged sessions are skipped; a growing live session is rewritten in place so the file count stays stable.
4. Output format: one Markdown file per session at `$SESSION_ARCHIVE_DIR/<source>/<YYYYMMDD>_<title>.md`, with YAML frontmatter (`source`, `session_id`, `title`, `date`, `message_count`, optional `project_directory`, model lists, and subagent metadata) followed by `## User` / `## Assistant` turns.

## Search

1. Lexical first for names, projects, identifiers, dates, and session ids (uses `rg` when available on `PATH`, falling back to pure Python `re` scanning):
   ```bash
   python3 scripts/session-archive/search_archive.py '<regex>' [source]
   ```
2. Report hits by session: title, date, source, and one verbatim excerpt the reader can check. Do not replace the excerpt with a summary.

## Failure boundaries

- The archive keeps user and assistant prose only. Tool calls, tool results, reasoning, and system reminders are filtered out. An error that appeared only in tool output will not be found.
- Sessions with no archived prose are absent (metadata-only Hermes sessions, empty session directories, Grok sessions without user text). A lookup miss is not proof the conversation never happened.
- The Gemini desktop app keeps no local transcript store; Gemini CLI archives exist only if its chats directory is present.
- Layout and filtering rules are vendor-specific; re-run `--dry-run` and compare source totals after upgrading upstream or any host tool.

## Verification

- Rerun `python3 scripts/session-archive/refresh_archive.py` twice: the second pass should create no files; only active sessions may report as updated.
- Run `python3 scripts/session-archive/search_archive.py '<known_term>' <source>` for each connected source and confirm the expected Markdown file is returned.
