#!/usr/bin/env python3
"""Lexical lookup over a private cross-agent session archive (cross-platform).

Uses ripgrep (`rg`) when available on PATH for speed, otherwise falls back to
a pure-Python case-insensitive regex scan across `*.md` files so it works on
macOS, Linux, and Windows without requiring bash or grep.

Required environment variable (or --archive flag):
  SESSION_ARCHIVE_DIR  Private archive directory containing <source>/*.md

Examples:
  python3 scripts/session-archive/search_archive.py "my keyword"
  python3 scripts/session-archive/search_archive.py "error|timeout" dsh
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Search archived session Markdown files with a case-insensitive regex.",
    )
    parser.add_argument("pattern", help="Case-insensitive regular expression")
    parser.add_argument("source", nargs="?", default="", help="Optional source subdirectory (e.g. dsh, hermes)")
    parser.add_argument("--archive", help="Private archive directory (or SESSION_ARCHIVE_DIR)")
    args = parser.parse_args()

    raw_archive = args.archive or os.environ.get("SESSION_ARCHIVE_DIR", "").strip()
    if not raw_archive:
        print("error: set SESSION_ARCHIVE_DIR or pass --archive", file=sys.stderr)
        return 2

    target = Path(raw_archive).expanduser()
    if args.source:
        target = target / args.source
    if not target.is_dir():
        print(f"error: no such archive directory: {target}", file=sys.stderr)
        return 2

    rg = shutil.which("rg")
    if rg:
        proc = subprocess.run([rg, "-i", "-l", "--glob", "*.md", "--", args.pattern, str(target)])
        return proc.returncode if proc.returncode in (0, 1) else proc.returncode

    try:
        regex = re.compile(args.pattern, re.IGNORECASE)
    except re.error as exc:
        print(f"error: invalid regex: {exc}", file=sys.stderr)
        return 2

    for md in sorted(target.rglob("*.md")):
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if regex.search(text):
            print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
