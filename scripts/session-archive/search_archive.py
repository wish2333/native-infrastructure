#!/usr/bin/env python3
"""跨平台词法检索私有会话归档。

配置解析优先级（从高到低）：
  CLI 参数 -> 环境变量 -> machine.yaml -> 默认值（<ai_home>/.local/session-archive/archive）

用法示例：
  python3 scripts/session-archive/search_archive.py "关键词"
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

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import registry as reg  # noqa: E402

COLD_DIRS = {"archive-pc-to20261220", "analysis-pc-to20261220"}


def _is_excluded(md: Path) -> bool:
    return md.name == "README.md" or any(part in COLD_DIRS for part in md.parts)


def _default_archive(config_arg: str | None) -> Path:
    cfg_path = reg.find_machine_config(config_arg)
    machine = reg.parse_simple_yaml(cfg_path) if cfg_path else {"roots": {}}
    roots = machine.get("roots") or {}
    home_map = {"HOME": str(Path.home())}
    ai_home = reg.expand_path(roots.get("ai_home") or str(REPO_ROOT), home_map)
    raw = roots.get("session_archive_dir") or str(ai_home / ".local" / "session-archive" / "archive")
    return reg.expand_path(raw, home_map)


def main() -> int:
    parser = argparse.ArgumentParser(description="用不区分大小写的正则检索会话归档 Markdown 文件。")
    parser.add_argument("pattern", help="不区分大小写的正则表达式")
    parser.add_argument("source", nargs="?", default="", help="可选 source 子目录（如 dsh、hermes）")
    parser.add_argument("--config", default=None, help="显式指定 machine.yaml 路径")
    parser.add_argument("--archive", help="私有归档目录（优先于环境变量与 machine.yaml）")
    args = parser.parse_args()

    raw_archive = args.archive or os.environ.get("SESSION_ARCHIVE_DIR") or str(_default_archive(args.config))
    target = Path(raw_archive).expanduser()
    if args.source:
        target = target / args.source
    if not target.is_dir():
        print(f"error: 归档目录不存在: {target}", file=sys.stderr)
        return 2

    rg = shutil.which("rg")
    if rg:
        cmd = [
            rg,
            "-i",
            "-l",
            "--glob",
            "*.md",
            "--glob",
            "!README.md",
            "--glob",
            "!**/archive-pc-to20261220/**",
            "--glob",
            "!**/analysis-pc-to20261220/**",
            "--",
            args.pattern,
            str(target),
        ]
        proc = subprocess.run(cmd, text=True, capture_output=True)
        if proc.returncode not in (0, 1):
            if proc.stderr:
                print(proc.stderr, end="", file=sys.stderr)
            return proc.returncode
        for line in proc.stdout.splitlines():
            if not _is_excluded(Path(line)):
                print(line)
        return proc.returncode

    try:
        regex = re.compile(args.pattern, re.IGNORECASE)
    except re.error as exc:
        print(f"error: 无效正则表达式: {exc}", file=sys.stderr)
        return 2

    for md in sorted(target.rglob("*.md")):
        if _is_excluded(md):
            continue
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if regex.search(text):
            print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
