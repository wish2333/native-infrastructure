#!/usr/bin/env python3
"""Read-only public boundary gate for this repository.

Checks files eligible for tracking (untracked non-ignored + tracked, or --staged):
1. Universal local absolute paths (/Users/<name>, /home/<name>, C:\\Users\\<name>).
2. Common secret/token shapes (private keys, GitHub/OpenAI/AWS-like tokens).
3. Optional local private deny-list loaded from:
   $AI_DENY_PATTERNS or ~/.config/ai-workspace/deny-patterns.txt
   (Never hardcode private words inside this tracked script.)
4. Ensures .gitignore does not contain user home paths or private markers.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

UNIVERSAL_PATTERNS = [
    ("macos-user-path", re.compile(r"/Users/[A-Za-z0-9._-]+")),
    ("linux-user-path", re.compile(r"/home/[A-Za-z0-9._-]+")),
    ("windows-user-path", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+")),
    ("private-key-header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("gh-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("sk-token", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("rfc1918-ip", re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b")),
]

# Files allowed to mention generic placeholder patterns like "/Users/" in docs/checks.
DOC_ALLOWLIST = {
    "AGENTS.md",
    "scripts/check_public_boundary.py",
    "skills/core/skill-creator/scripts/validate.py",
}


def load_deny_patterns() -> list[tuple[str, re.Pattern[str]]]:
    env_path = os.environ.get("AI_DENY_PATTERNS")
    candidates = [Path(env_path).expanduser()] if env_path else []
    candidates.append(Path.home() / ".config" / "ai-workspace" / "deny-patterns.txt")
    candidates.append(ROOT / ".local" / "deny-patterns.txt")

    patterns: list[tuple[str, re.Pattern[str]]] = []
    for path in candidates:
        if path.is_file():
            for idx, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("re:"):
                    patterns.append((f"local-deny:{idx}", re.compile(line[3:])))
                else:
                    patterns.append((f"local-deny:{idx}", re.compile(re.escape(line))))
            print(f"Loaded {len(patterns)} local deny pattern(s) from {path}")
            return patterns

    print("Note: no local deny-patterns.txt found; running universal checks only.")
    return patterns


def list_target_files(staged_only: bool) -> list[str]:
    if staged_only:
        cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    else:
        cmd = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True)
    return [line for line in res.stdout.splitlines() if line]


def scan_file(rel_path: str, patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    full = ROOT / rel_path
    if not full.is_file():
        return []
    try:
        text = full.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []

    findings: list[str] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for label, regex in patterns:
            if rel_path in DOC_ALLOWLIST and label in {"macos-user-path", "linux-user-path", "windows-user-path"}:
                continue
            if regex.search(line):
                findings.append(f"{rel_path}:{lineno} [{label}]")
    return findings


def check_gitignore_allowlist(patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    gi = ROOT / ".gitignore"
    if not gi.is_file():
        return [".gitignore missing"]
    issues: list[str] = []
    for lineno, raw in enumerate(gi.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line not in {"/*", ".DS_Store", "__pycache__/", "*.pyc", ".env", ".env.*"} and not line.startswith("!"):
            issues.append(f".gitignore:{lineno} non-allowlist entry: {line}")
        for label, regex in patterns:
            if regex.search(line):
                issues.append(f".gitignore:{lineno} [{label}]")
    return issues


def check_root_unallowlisted_files() -> list[str]:
    """Fail if any regular file in repo root is outside the .gitignore allowlist."""
    gi = ROOT / ".gitignore"
    if not gi.is_file():
        return []
    allowed_root_files = {".DS_Store", ".git"}
    for raw in gi.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("!") and not line.endswith("/"):
            name = line[1:].lstrip("/")
            if "/" not in name:
                allowed_root_files.add(name)
    issues: list[str] = []
    for entry in sorted(ROOT.iterdir()):
        if entry.is_file() and entry.name not in allowed_root_files:
            issues.append(
                f"{entry.name} [root-unallowlisted-file] "
                "(move local/private files under .local/ instead of repo root)"
            )
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Check public boundary before committing.")
    parser.add_argument("--staged", action="store_true", help="Scan only staged files.")
    args = parser.parse_args()

    local_patterns = load_deny_patterns()
    all_patterns = UNIVERSAL_PATTERNS + local_patterns

    files = list_target_files(args.staged)
    findings = check_gitignore_allowlist(local_patterns)
    findings.extend(check_root_unallowlisted_files())
    for rel in files:
        findings.extend(scan_file(rel, all_patterns))

    if findings:
        print(f"FAIL: {len(findings)} issue(s) found:")
        for item in findings:
            print(f"  - {item}")
        return 1

    print(f"PASS: checked {len(files)} file(s) and .gitignore — 0 boundary issues.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
