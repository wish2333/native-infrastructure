#!/usr/bin/env python3
"""Read-only hygiene auditor for local Orca Bot Homes.

Checks every Bot directory under `--bots-dir` (default: `~/.orca/bots`) against
the public `templates/owner-bot-template/` baseline:
  1. `MEMORY.md`: byte budget (default <= 3072 B), duplicate / near-duplicate
     entries, and broken relative markdown links.
  2. `SOUL.md`: no leftover `origin: original` frontmatter, no unreplaced
     template placeholders, and no broken relative markdown links.
  3. `memory/orchestration.md`: exact SHA-256 match with the template copy.
  4. Required files & manifest pointer: `TERMINOLOGY.md`,
     `memory/host-runtime.md`, `agent-card.yaml`, and target existence of
     `project_manifest` when specified.
  5. Slow-changing positioning cards (`memory/*-overview.md`) and `memory/*.md`:
     line/byte budget (default <= 50 lines / 2560 B), no leftover placeholder
     `memory/project-overview.md`, and no broken relative markdown links.

Zero third-party dependencies; strictly read-only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TEMPLATE_DIR = REPO_ROOT / "templates" / "owner-bot-template"

FENCE_RE = re.compile(r"^```.*?^```", re.M | re.S)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]*)?\)")
MEMORY_LINE_PREFIX_RE = re.compile(r"^-\s+(?:\d{4}-\d{2}-\d{2}\s+)?")
MEMORY_FROM_SUFFIX_RE = re.compile(r"\s*·\s*from:\s*.*$", re.I)
MANIFEST_RE = re.compile(r"^\s*project_manifest\s*:\s*(.+?)\s*$")
SOUL_PLACEHOLDERS = (
    "<Owner 名称>",
    "<目标项目或业务领域>",
    "<PROJECT.yaml 路径",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strip_markdown_code(text: str) -> str:
    cleaned = FENCE_RE.sub("", text)
    return INLINE_CODE_RE.sub("", cleaned)


def check_relative_links(md_path: Path, bot_dir: Path) -> list[str]:
    issues: list[str] = []
    text = md_path.read_text(encoding="utf-8", errors="replace")
    cleaned = strip_markdown_code(text)
    rel_src = md_path.relative_to(bot_dir).as_posix()
    for match in MD_LINK_RE.finditer(cleaned):
        target = match.group(1).strip()
        if not target or target.startswith(("http://", "https://", "mailto:", "<", "{", "$", "#")):
            continue
        if target.startswith("~"):
            resolved = Path(target).expanduser().resolve(strict=False)
        else:
            resolved = (md_path.parent / target).resolve(strict=False)
        if not resolved.exists():
            issues.append(f"{rel_src}: broken link -> {target}")
    return issues


def normalize_memory_entry(line: str) -> str:
    body = MEMORY_LINE_PREFIX_RE.sub("", line.strip())
    body = MEMORY_FROM_SUFFIX_RE.sub("", body).strip()
    return re.sub(r"\s+", " ", body)


def check_memory(bot_dir: Path, max_memory_bytes: int) -> tuple[dict[str, Any], list[str]]:
    issues: list[str] = []
    mem_path = bot_dir / "MEMORY.md"
    stats: dict[str, Any] = {"exists": mem_path.is_file(), "bytes": 0, "bullet_count": 0}
    if not mem_path.is_file():
        issues.append("MEMORY.md missing")
        return stats, issues

    raw = mem_path.read_bytes()
    stats["bytes"] = len(raw)
    if len(raw) > max_memory_bytes:
        issues.append(f"MEMORY.md exceeds {max_memory_bytes} B ({len(raw)} B)")

    text = raw.decode("utf-8", errors="replace")
    seen_exact: dict[str, int] = {}
    seen_prefix: dict[str, int] = {}
    bullets = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("- "):
            continue
        bullets += 1
        norm = normalize_memory_entry(line)
        if not norm:
            continue
        if norm in seen_exact:
            issues.append(f"MEMORY.md:{lineno} duplicate entry (matches line {seen_exact[norm]})")
            continue
        seen_exact[norm] = lineno

        compact = re.sub(r"[\s`*_\"'()（）【】\[\]，。,:：;；·\-]+", "", norm).lower()
        prefix = compact[:36]
        if len(prefix) >= 24:
            if prefix in seen_prefix:
                issues.append(
                    f"MEMORY.md:{lineno} near-duplicate entry (same topic prefix as line {seen_prefix[prefix]})"
                )
            else:
                seen_prefix[prefix] = lineno

    stats["bullet_count"] = bullets
    issues.extend(check_relative_links(mem_path, bot_dir))
    return stats, issues


def check_soul(bot_dir: Path) -> list[str]:
    issues: list[str] = []
    soul_path = bot_dir / "SOUL.md"
    if not soul_path.is_file():
        return ["SOUL.md missing"]

    text = soul_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if len(lines) >= 3 and lines[0].strip() == "---":
        head_block = "\n".join(lines[:6])
        if "origin: original" in head_block:
            issues.append("SOUL.md still has template 'origin: original' frontmatter")

    for placeholder in SOUL_PLACEHOLDERS:
        if placeholder in text:
            issues.append(f"SOUL.md contains unreplaced placeholder: {placeholder}")

    issues.extend(check_relative_links(soul_path, bot_dir))
    return issues


def check_agent_card(bot_dir: Path) -> list[str]:
    issues: list[str] = []
    card_path = bot_dir / "agent-card.yaml"
    if not card_path.is_file():
        return ["agent-card.yaml missing"]

    text = card_path.read_text(encoding="utf-8", errors="replace")
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        match = MANIFEST_RE.match(line)
        if not match:
            continue
        raw_val = match.group(1).split("#", 1)[0].strip().strip("\"'")
        if not raw_val or raw_val.lower() in {"null", "none", "~"} or "<" in raw_val:
            continue
        target = Path(raw_val).expanduser()
        if not target.is_absolute():
            target = (bot_dir / target).resolve(strict=False)
        if not target.exists():
            issues.append(f"agent-card.yaml:{lineno} project_manifest does not exist -> {raw_val}")
    return issues


def check_memory_dir(
    bot_dir: Path,
    template_orch_sha: str | None,
    max_overview_lines: int,
    max_overview_bytes: int,
) -> tuple[dict[str, Any], list[str]]:
    issues: list[str] = []
    mem_dir = bot_dir / "memory"
    stats: dict[str, Any] = {"orchestration_match": False, "overviews": []}
    if not mem_dir.is_dir():
        return stats, ["memory/ directory missing"]

    orch_path = mem_dir / "orchestration.md"
    if not orch_path.is_file():
        issues.append("memory/orchestration.md missing")
    elif template_orch_sha is not None:
        actual_sha = sha256_file(orch_path)
        if actual_sha == template_orch_sha:
            stats["orchestration_match"] = True
        else:
            issues.append(
                f"memory/orchestration.md SHA-256 mismatch (actual {actual_sha[:12]} != template {template_orch_sha[:12]})"
            )

    if not (mem_dir / "host-runtime.md").is_file():
        issues.append("memory/host-runtime.md missing")

    if (mem_dir / "project-overview.md").is_file():
        issues.append("memory/project-overview.md leftover placeholder template should be removed")

    for md_path in sorted(mem_dir.glob("*.md")):
        issues.extend(check_relative_links(md_path, bot_dir))
        if md_path.name.endswith("-overview.md") and md_path.name != "project-overview.md":
            raw = md_path.read_bytes()
            line_count = len(raw.decode("utf-8", errors="replace").splitlines())
            stats["overviews"].append(
                {"file": f"memory/{md_path.name}", "lines": line_count, "bytes": len(raw)}
            )
            if line_count > max_overview_lines:
                issues.append(
                    f"memory/{md_path.name} exceeds {max_overview_lines} lines ({line_count} lines)"
                )
            if len(raw) > max_overview_bytes:
                issues.append(
                    f"memory/{md_path.name} exceeds {max_overview_bytes} B ({len(raw)} B)"
                )

    return stats, issues


def audit_bot(
    bot_dir: Path,
    template_orch_sha: str | None,
    max_memory_bytes: int,
    max_overview_lines: int,
    max_overview_bytes: int,
) -> dict[str, Any]:
    issues: list[str] = []
    mem_stats, mem_issues = check_memory(bot_dir, max_memory_bytes)
    issues.extend(mem_issues)
    issues.extend(check_soul(bot_dir))
    if not (bot_dir / "TERMINOLOGY.md").is_file():
        issues.append("TERMINOLOGY.md missing")
    issues.extend(check_agent_card(bot_dir))
    dir_stats, dir_issues = check_memory_dir(
        bot_dir,
        template_orch_sha,
        max_overview_lines,
        max_overview_bytes,
    )
    issues.extend(dir_issues)

    return {
        "bot": bot_dir.name,
        "ok": len(issues) == 0,
        "memory": mem_stats,
        "orchestration_match": dir_stats["orchestration_match"],
        "overviews": dir_stats["overviews"],
        "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only hygiene audit for local Orca Bot Homes.")
    parser.add_argument(
        "--bots-dir",
        default=str(Path.home() / ".orca" / "bots"),
        help="Root directory containing Orca Bot Homes (default: ~/.orca/bots).",
    )
    parser.add_argument(
        "--template-dir",
        default=str(DEFAULT_TEMPLATE_DIR),
        help="Path to owner-bot-template directory.",
    )
    parser.add_argument(
        "--bot",
        action="append",
        default=[],
        help="Audit only the named Bot directory (repeatable).",
    )
    parser.add_argument(
        "--max-memory-bytes",
        type=int,
        default=3072,
        help="Maximum allowed byte size for MEMORY.md (default: 3072).",
    )
    parser.add_argument(
        "--max-overview-lines",
        type=int,
        default=50,
        help="Maximum allowed lines for memory/*-overview.md (default: 50).",
    )
    parser.add_argument(
        "--max-overview-bytes",
        type=int,
        default=2560,
        help="Maximum allowed bytes for memory/*-overview.md (default: 2560).",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report.")
    args = parser.parse_args()

    bots_dir = Path(args.bots_dir).expanduser()
    template_dir = Path(args.template_dir).expanduser()
    template_orch = template_dir / "memory" / "orchestration.md"
    template_orch_sha = sha256_file(template_orch) if template_orch.is_file() else None

    if not bots_dir.is_dir():
        msg = f"Bots directory not found: {bots_dir}"
        if args.json:
            print(json.dumps({"ok": False, "error": msg, "bots": []}, ensure_ascii=False, indent=2))
        else:
            sys.stderr.write(f"FAIL: {msg}\n")
        return 1

    if args.bot:
        targets = [bots_dir / name for name in args.bot]
    else:
        targets = [p for p in sorted(bots_dir.iterdir()) if p.is_dir() and not p.name.startswith(".")]

    results: list[dict[str, Any]] = []
    for target in targets:
        if not target.is_dir():
            results.append(
                {
                    "bot": target.name,
                    "ok": False,
                    "memory": {"exists": False, "bytes": 0, "bullet_count": 0},
                    "orchestration_match": False,
                    "overviews": [],
                    "issues": [f"Bot directory not found: {target.name}"],
                }
            )
            continue
        results.append(
            audit_bot(
                target,
                template_orch_sha,
                args.max_memory_bytes,
                args.max_overview_lines,
                args.max_overview_bytes,
            )
        )

    failed = [r for r in results if not r["ok"]]
    overall_ok = len(results) > 0 and len(failed) == 0

    if args.json:
        print(
            json.dumps(
                {
                    "ok": overall_ok,
                    "bots_dir": str(bots_dir),
                    "template_dir": str(template_dir),
                    "checked_count": len(results),
                    "failed_count": len(failed),
                    "bots": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if overall_ok else 1

    if not results:
        print(f"FAIL: no Bot directories found under {bots_dir}")
        return 1

    for r in results:
        tag = "PASS" if r["ok"] else "FAIL"
        mem_b = r["memory"]["bytes"]
        ov_summary = ", ".join(f"{o['file']}({o['lines']}L/{o['bytes']}B)" for o in r["overviews"]) or "-"
        print(f"{tag:<4} {r['bot']:<18} MEMORY={mem_b}B  overview={ov_summary}")
        for issue in r["issues"]:
            print(f"       - {issue}")

    print()
    if overall_ok:
        print(f"PASS: audited {len(results)} Bot Home(s) — 0 issues.")
        return 0
    print(f"FAIL: {len(failed)}/{len(results)} Bot Home(s) have issues.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
