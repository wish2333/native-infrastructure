#!/usr/bin/env python3
"""Save private, incremental snapshots of local Orca bot configuration.

Copies each bot's identity/config files from its Bot Home into
<snapshot_dir>/<bot-slug>/<YYYYMMDD-HHMMSS>/ with a sibling manifest JSON.
Included paths: top-level files (SOUL.md, MEMORY.md, TERMINOLOGY.md,
agent-card.yaml, AGENTS.md, CLAUDE.md, bot.json, ...) plus memory/, skills/,
protocol/ and .orca/. Bulky reports/ and external-sessions/ are excluded;
session transcripts stay in archive/orca.

Config priority: CLI > environment > machine.yaml > defaults under <ai_home>/.local.

Env vars:
  ORCA_BOTS_DIR             local Orca bots root (default ~/.orca/bots)
  ORCA_BOTS_SNAPSHOT_DIR    private snapshot root
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import registry as reg  # noqa: E402

DEFAULT_BOTS_DIR = Path.home() / ".orca" / "bots"
INCLUDE_DIRS = {"memory", "skills", "protocol", ".orca"}
SKIP_NAMES = {".DS_Store"}


def _load_defaults(config_arg: str | None) -> tuple[Path, Path]:
    cfg_path = reg.find_machine_config(config_arg)
    machine = reg.parse_simple_yaml(cfg_path) if cfg_path else {"roots": {}}
    roots = machine.get("roots") or {}
    home_map = {"HOME": str(Path.home())}
    ai_home = reg.expand_path(roots.get("ai_home") or str(REPO_ROOT), home_map)
    local_root = ai_home / ".local"
    snapshot = reg.expand_path(
        roots.get("orca_bots_snapshot_dir") or str(local_root / "session-archive" / "bot-snapshots"),
        home_map,
    )
    state_dir = reg.expand_path(
        roots.get("session_archive_state_dir") or str(local_root / "session-archive" / "state"),
        home_map,
    )
    return snapshot, state_dir / "orca-bots-snapshot.state.json"


def _find_bots(bots_dir: Path) -> list[dict[str, str | Path]]:
    bots: list[dict[str, str | Path]] = []
    if not bots_dir.is_dir():
        return bots
    for bot_file in sorted(bots_dir.glob("*/bot.json")):
        try:
            data = json.loads(bot_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        name = str(data.get("name") or "").strip()
        if not name:
            continue
        bots.append(
            {
                "slug": bot_file.parent.name,
                "name": name,
                "id": str(data.get("id") or ""),
                "agent": str(data.get("agent") or ""),
                "dir": bot_file.parent,
            }
        )
    return bots


def _included(rel: Path) -> bool:
    parts = rel.parts
    if any(part in SKIP_NAMES or part == "__pycache__" for part in parts):
        return False
    if rel.name.endswith(".pyc"):
        return False
    if len(parts) == 1:
        return True
    return parts[0] in INCLUDE_DIRS


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_entries(root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []

    def walk(directory: Path, prefix: Path) -> None:
        with os.scandir(directory) as it:
            items = sorted(it, key=lambda entry: entry.name)
        for item in items:
            rel = prefix / item.name
            if not _included(rel):
                continue
            if item.is_symlink():
                entries.append({"path": rel.as_posix(), "type": "symlink", "target": os.readlink(item.path)})
            elif item.is_dir(follow_symlinks=False):
                walk(Path(item.path), rel)
            elif item.is_file(follow_symlinks=False):
                stat = item.stat(follow_symlinks=False)
                entries.append(
                    {
                        "path": rel.as_posix(),
                        "type": "file",
                        "sha256": _sha256_file(Path(item.path)),
                        "size": stat.st_size,
                    }
                )

    walk(root, Path("."))
    entries.sort(key=lambda entry: entry["path"])
    return entries


def _tree_digest(entries: list[dict[str, Any]]) -> str:
    canonical = json.dumps(entries, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _unique_timestamp(snapshot_dir: Path, slug: str) -> str:
    base = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = base
    suffix = 2
    while (snapshot_dir / slug / candidate).exists() or (snapshot_dir / slug / f"{candidate}.manifest.json").exists():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def _write_snapshot(bot: dict[str, Any], entries: list[dict[str, Any]], digest: str, snapshot_dir: Path) -> dict[str, str]:
    slug = bot["slug"]
    timestamp = _unique_timestamp(snapshot_dir, slug)
    dest = snapshot_dir / slug / timestamp
    dest.mkdir(parents=True, exist_ok=False)
    root = bot["dir"]
    for entry in entries:
        target = dest / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if entry["type"] == "symlink":
            os.symlink(entry["target"], target)
        else:
            shutil.copy2(root / entry["path"], target)
    captured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    manifest = {
        "version": 1,
        "bot": slug,
        "bot_name": bot["name"],
        "bot_id": bot["id"],
        "agent": bot["agent"],
        "source_dir": str(root),
        "captured_at": captured_at,
        "digest": digest,
        "file_count": len(entries),
        "total_bytes": sum(int(entry.get("size", 0)) for entry in entries),
        "files": entries,
    }
    manifest_path = snapshot_dir / slug / f"{timestamp}.manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"snapshot": f"{slug}/{timestamp}", "captured_at": captured_at}


def load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "bots": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "bots": {}}
    if not isinstance(data, dict) or not isinstance(data.get("bots"), dict):
        return {"version": 1, "bots": {}}
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="保存本机 Orca Bot 配置快照（私有、增量）。")
    parser.add_argument("--config", default=None, help="显式指定 machine.yaml 路径")
    parser.add_argument("--orca-bots-dir", type=Path, default=None, help="本机 Orca Bot 根目录（默认 ~/.orca/bots）")
    parser.add_argument("--snapshot-dir", type=Path, default=None, help="私有快照输出目录")
    parser.add_argument("--state", type=Path, default=None, help="增量状态 JSON 路径")
    parser.add_argument("--full", action="store_true", help="即使内容未变化也创建新快照")
    parser.add_argument("--dry-run", action="store_true", help="仅统计，不写快照或状态")
    args = parser.parse_args()

    default_snapshot, default_state = _load_defaults(args.config)
    bots_dir = Path(args.orca_bots_dir or os.environ.get("ORCA_BOTS_DIR") or DEFAULT_BOTS_DIR).expanduser()
    snapshot_dir = Path(
        args.snapshot_dir or os.environ.get("ORCA_BOTS_SNAPSHOT_DIR") or default_snapshot
    ).expanduser()
    state_path = Path(args.state or default_state).expanduser()

    bots = _find_bots(bots_dir)
    if not bots:
        print(f"orca-bot-snapshots: no bot homes found under {bots_dir}")
        return 0

    state = load_state(state_path)
    created = 0
    unchanged = 0
    errors: list[str] = []
    lines: list[str] = []

    for bot in bots:
        slug = str(bot["slug"])
        try:
            entries = _collect_entries(Path(bot["dir"]))
            digest = _tree_digest(entries)
            previous = state["bots"].get(slug) or {}
            previous_snapshot = snapshot_dir / previous.get("snapshot", "") if previous.get("snapshot") else None
            snapshot_exists = bool(previous_snapshot and previous_snapshot.is_dir())
            same = previous.get("digest") == digest and snapshot_exists
            if same and not args.full:
                unchanged += 1
                lines.append(f"unchanged  {slug} ({len(entries)} file(s), {digest[:12]})")
                if args.dry_run:
                    continue
                continue
            if args.dry_run:
                created += 1
                lines.append(f"would-save {slug} ({len(entries)} file(s), {digest[:12]}) -> {snapshot_dir / slug}")
                continue
            saved = _write_snapshot(bot, entries, digest, snapshot_dir)
            state["bots"][slug] = {
                "digest": digest,
                "snapshot": saved["snapshot"],
                "captured_at": saved["captured_at"],
            }
            created += 1
            lines.append(f"created    {slug} ({len(entries)} file(s), {digest[:12]}) -> {snapshot_dir / saved['snapshot']}")
        except Exception as error:  # noqa: BLE001 - report one bot failure without aborting others
            errors.append(f"{slug}: {error}")

    print(f"orca-bot-snapshots: {len(bots)} bot(s), {created} created, {unchanged} unchanged")
    for line in lines:
        print(f"  {line}")
    for error in errors:
        print(f"  error      {error}", file=sys.stderr)

    if not args.dry_run and created > 0:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
