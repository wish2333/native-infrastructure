#!/usr/bin/env python3
"""跨平台增量刷新私有跨工具会话归档。

上游 source 由本脚本导出；Hermes、Orca bot 与 subagent 补充源由
extra_export.py 导出，均随本脚本一起运行。

配置解析优先级（从高到低）：
  CLI 参数 -> 环境变量 -> machine.yaml -> 默认值（<ai_home>/.local/...）

环境变量：
  SESSION_ARCHIVE_DIR        私有 Markdown 归档目录
  SESSION_ARCHIVE_STATE_DIR  增量状态 JSON 目录
  AI_SESSION_EXPORT_DIR      本地克隆的 grapeot/ai_session_export 路径
  SESSION_ARCHIVE_SOURCES    空格分隔的上游 source 列表
                             （默认：dsh claude-code codex grok antigravity）

用法示例：
  python3 scripts/session-archive/refresh_archive.py --dry-run
  python3 scripts/session-archive/refresh_archive.py
  python3 scripts/session-archive/refresh_archive.py --full
  python3 scripts/session-archive/refresh_archive.py --snapshot-bots
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import registry as reg  # noqa: E402

DEFAULT_SOURCES = ["dsh", "claude-code", "codex", "grok", "antigravity"]
AUTO_EXPORT_SOURCES = {
    "dsh",
    "claude_code",
    "codex",
    "grok",
    "antigravity",
    "hermes",
    "orca",
    "cherry_studio",
}
SKIP_TOP_DIRS = {"archive-pc-to20261220", "analysis-pc-to20261220"}
NAME_DATE_RE = re.compile(r"^\d{8}_")


def _latest_cycle_watermark(state_dir: Path) -> float:
    ledger = state_dir / "cycles.json"
    if not ledger.is_file():
        return 0.0
    try:
        data = json.loads(ledger.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0.0

    def latest_timestamp(kind: str) -> float:
        values: list[float] = []
        for entry in data.get("cycles", []):
            if entry.get("kind") != kind:
                continue
            for field in ("closed_at", "captured_at"):
                raw = entry.get(field, "")
                if not raw:
                    continue
                try:
                    values.append(dt.datetime.fromisoformat(raw).timestamp())
                    break
                except ValueError:
                    continue
        return max(values) if values else 0.0

    return latest_timestamp("periodic") or latest_timestamp("initial")


def _frontmatter_date(text: str) -> str:
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---", 4)
    if end == -1:
        return ""
    for line in text[4:end].splitlines():
        if line.startswith("date:"):
            return line.split(":", 1)[1].strip().strip("\"'")
    return ""


def _report_unmanaged_changes(archive_dir: Path, state_dir: Path) -> list[str]:
    """只读列出受管源之外的手工新增与未标准化文件，不写盘。"""
    if not archive_dir.is_dir():
        return []
    watermark = _latest_cycle_watermark(state_dir)
    hits: set[str] = set()
    for sub in sorted(archive_dir.iterdir()):
        if not sub.is_dir() or sub.name in SKIP_TOP_DIRS or sub.name.startswith("."):
            continue
        managed = sub.name in AUTO_EXPORT_SOURCES
        for path in sorted(sub.rglob("*")):
            if not path.is_file() or path.name.startswith(".") or path.name == "README.md":
                continue
            suffix = path.suffix.lower()
            if suffix not in {".md", ".zip"}:
                continue
            rel = path.relative_to(archive_dir).as_posix()
            if not managed and watermark and path.stat().st_mtime > watermark:
                hits.add(rel)
                continue
            if suffix == ".zip":
                hits.add(rel)
                continue
            try:
                with path.open("r", encoding="utf-8", errors="replace") as fh:
                    head = fh.read(1500)
            except OSError:
                continue
            if not _frontmatter_date(head) and not NAME_DATE_RE.match(path.name):
                hits.add(rel)
    ordered = sorted(hits)
    if ordered:
        print(f"Notice: {len(ordered)} manual/unnormalized file(s) detected since last cycle:")
        for rel in ordered:
            print(f"  - {rel}")
    return ordered


def _load_defaults(config_arg: str | None) -> tuple[Path, Path, Path]:
    cfg_path = reg.find_machine_config(config_arg)
    machine = reg.parse_simple_yaml(cfg_path) if cfg_path else {"roots": {}}
    roots = machine.get("roots") or {}
    home_map = {"HOME": str(Path.home())}
    ai_home = reg.expand_path(roots.get("ai_home") or str(REPO_ROOT), home_map)
    local_root = ai_home / ".local"

    archive = reg.expand_path(roots.get("session_archive_dir") or str(local_root / "session-archive" / "archive"), home_map)
    state = reg.expand_path(roots.get("session_archive_state_dir") or str(local_root / "session-archive" / "state"), home_map)
    upstream = reg.expand_path(roots.get("ai_session_export_dir") or str(local_root / "upstream" / "ai_session_export"), home_map)
    return archive, state, upstream


def main() -> int:
    parser = argparse.ArgumentParser(description="增量刷新私有跨工具会话归档。")
    parser.add_argument("--config", default=None, help="显式指定 machine.yaml 路径")
    parser.add_argument("--archive", help="私有归档输出目录（优先于环境变量与 machine.yaml）")
    parser.add_argument("--state-dir", help="私有状态 JSON 目录（优先于环境变量与 machine.yaml）")
    parser.add_argument("--upstream-dir", help="grapeot/ai_session_export 本地克隆路径")
    parser.add_argument("--sources", nargs="+", help="上游 source 列表（优先于 SESSION_ARCHIVE_SOURCES）")
    parser.add_argument("--full", action="store_true", help="重写未变更会话")
    parser.add_argument("--dry-run", action="store_true", help="仅统计，不写文件或状态")
    parser.add_argument(
        "--snapshot-bots",
        action="store_true",
        help="可选：刷新完成后保存本机 Orca Bot 配置快照",
    )
    args = parser.parse_args()

    def_archive, def_state, def_upstream = _load_defaults(args.config)
    archive_dir = Path(args.archive or os.environ.get("SESSION_ARCHIVE_DIR") or def_archive).expanduser()
    state_dir = Path(args.state_dir or os.environ.get("SESSION_ARCHIVE_STATE_DIR") or def_state).expanduser()
    upstream_dir = Path(args.upstream_dir or os.environ.get("AI_SESSION_EXPORT_DIR") or def_upstream).expanduser()

    export_entry = upstream_dir / "export_sessions.py"
    upstream_src = upstream_dir / "src"
    if not export_entry.is_file() or not upstream_src.is_dir():
        print(
            f"error: 未找到有效的 grapeot/ai_session_export 克隆: {upstream_dir}",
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
    extra_rc = subprocess.run(extra_cmd).returncode
    if extra_rc != 0:
        _report_unmanaged_changes(archive_dir, state_dir)
        return extra_rc
    if not args.snapshot_bots:
        _report_unmanaged_changes(archive_dir, state_dir)
        return 0

    snap_cmd = [
        sys.executable,
        str(SCRIPT_DIR / "snapshot_orca_bots.py"),
        "--state",
        str(state_dir / "orca-bots-snapshot.state.json"),
    ]
    if args.config:
        snap_cmd += ["--config", args.config]
    if args.full:
        snap_cmd.append("--full")
    if args.dry_run:
        snap_cmd.append("--dry-run")
    rc = subprocess.run(snap_cmd).returncode
    _report_unmanaged_changes(archive_dir, state_dir)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
