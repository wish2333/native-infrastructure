#!/usr/bin/env python3
"""Incremental refresh of a private cross-agent session archive (cross-platform).

Calls grapeot/ai_session_export once per configured source (never `--source all`,
which aborts when any default store is absent), then runs `extra_export.py` for
Hermes and subagent sessions that upstream drops or filters out.

Required environment variables (or matching CLI flags):
  SESSION_ARCHIVE_DIR        Private output directory for archived Markdown
  SESSION_ARCHIVE_STATE_DIR  Private directory for incremental state JSON files
  AI_SESSION_EXPORT_DIR      Path to your local clone of grapeot/ai_session_export

Optional environment variables:
  SESSION_ARCHIVE_SOURCES    Space-separated upstream sources
                             (default: "dsh claude-code codex grok antigravity")

Examples:
  python3 scripts/session-archive/refresh_archive.py --dry-run
  python3 scripts/session-archive/refresh_archive.py
  python3 scripts/session-archive/refresh_archive.py --full
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_SOURCES = ["dsh", "claude-code", "codex", "grok", "antigravity"]


def _require_dir_env(name: str, explicit: str | None) -> Path:
    raw = explicit or os.environ.get(name, "").strip()
    if not raw:
        raise SystemExit(f"error: set {name} or pass the corresponding CLI flag")
    return Path(raw).expanduser()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Incrementally refresh a private cross-agent session archive.",
    )
    parser.add_argument("--archive", help="Private archive directory (or SESSION_ARCHIVE_DIR)")
    parser.add_argument("--state-dir", help="Private state directory (or SESSION_ARCHIVE_STATE_DIR)")
    parser.add_argument("--upstream-dir", help="Clone of grapeot/ai_session_export (or AI_SESSION_EXPORT_DIR)")
    parser.add_argument(
        "--sources",
        nargs="+",
        help="Upstream sources to export (or space-separated SESSION_ARCHIVE_SOURCES)",
    )
    parser.add_argument("--full", action="store_true", help="Rewrite unchanged sessions")
    parser.add_argument("--dry-run", action="store_true", help="Count without writing files or state")
    args = parser.parse_args()

    archive_dir = _require_dir_env("SESSION_ARCHIVE_DIR", args.archive)
    state_dir = _require_dir_env("SESSION_ARCHIVE_STATE_DIR", args.state_dir)
    upstream_dir = _require_dir_env("AI_SESSION_EXPORT_DIR", args.upstream_dir)

    export_entry = upstream_dir / "export_sessions.py"
    upstream_src = upstream_dir / "src"
    if not export_entry.is_file() or not upstream_src.is_dir():
        print(
            f"error: AI_SESSION_EXPORT_DIR does not look like a clone of grapeot/ai_session_export: {upstream_dir}",
            file=sys.stderr,
        )
        print(
            f'hint:  git clone https://github.com/grapeot/ai_session_export "{upstream_dir}"',
            file=sys.stderr,
        )
        return 1

    if args.sources:
        sources = args.sources
    elif os.environ.get("SESSION_ARCHIVE_SOURCES", "").strip():
        sources = os.environ["SESSION_ARCHIVE_SOURCES"].split()
    else:
        sources = list(DEFAULT_SOURCES)

    extra_flags: list[str] = []
    if args.full:
        extra_flags.append("--full")
    if args.dry_run:
        extra_flags.append("--dry-run")

    upstream_state = state_dir / "upstream.state.json"
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{upstream_src}{os.pathsep}{existing_pp}" if existing_pp else str(upstream_src)

    for source in sources:
        cmd = [
            sys.executable,
            str(export_entry),
            "--source",
            source,
            *extra_flags,
            "--base-dir",
            str(archive_dir),
            "--state-file",
            str(upstream_state),
        ]
        proc = subprocess.run(cmd, env=env, text=True, capture_output=True)
        if proc.returncode != 0:
            if proc.stdout:
                print(proc.stdout, end="")
            if proc.stderr:
                print(proc.stderr, end="", file=sys.stderr)
            return proc.returncode
        tail = [line for line in proc.stdout.splitlines() if line.strip()][-2:]
        for line in tail:
            print(line)

    extra_cmd = [
        sys.executable,
        str(SCRIPT_DIR / "extra_export.py"),
        "--upstream-src",
        str(upstream_src),
        "--archive",
        str(archive_dir),
        "--state",
        str(state_dir / "extra.state.json"),
        *extra_flags,
    ]
    return subprocess.run(extra_cmd).returncode


if __name__ == "__main__":
    raise SystemExit(main())
