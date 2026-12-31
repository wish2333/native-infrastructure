#!/usr/bin/env python3
"""extra_export Orca 导出真实 provider / model 的 stdlib 回归单测。"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import refresh_archive  # noqa: E402


def _machine_config() -> Path | None:
    candidates: list[Path] = []
    env_cfg = os.environ.get("AI_WORKSPACE_CONFIG")
    if env_cfg:
        candidates.append(Path(env_cfg).expanduser())
    candidates.append(Path.home() / ".config" / "ai-workspace" / "machine.yaml")
    candidates.append(SCRIPT_DIR.parent.parent / ".local" / "machine.yaml")
    try:
        common = subprocess.run(
            ["git", "-C", str(SCRIPT_DIR), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        common = ""
    if common:
        git_dir = Path(common)
        if not git_dir.is_absolute():
            git_dir = (SCRIPT_DIR / git_dir).resolve()
        if git_dir.name == ".git":
            candidates.append(git_dir.parent / ".local" / "machine.yaml")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _resolve_upstream_src() -> Path | None:
    raw = os.environ.get("AI_SESSION_EXPORT_SRC", "")
    if raw and (Path(raw) / "ai_session_export").is_dir():
        return Path(raw)
    raw = os.environ.get("AI_SESSION_EXPORT_DIR", "")
    if raw and (Path(raw) / "src").is_dir():
        return Path(raw) / "src"
    config = _machine_config()
    if config is None:
        return None
    try:
        _, _, upstream = refresh_archive._load_defaults(str(config))
    except Exception:
        return None
    src = upstream / "src"
    return src if src.is_dir() else None


_UPSTREAM_SRC = _resolve_upstream_src()
if _UPSTREAM_SRC is not None:
    os.environ.setdefault("AI_SESSION_EXPORT_SRC", str(_UPSTREAM_SRC))
    try:
        import extra_export  # noqa: E402
    except (Exception, SystemExit):
        extra_export = None
else:
    extra_export = None


OBSERVED_AT = 1794289634367


def _add_message(conn: sqlite3.Connection, session_id: str, ordinal: int, role: str, text: str) -> None:
    payload = {
        "observedAt": OBSERVED_AT + ordinal,
        "body": {"blocks": [{"type": "text", "text": text}]},
    }
    conn.execute(
        "INSERT INTO journal_items "
        "(session_id, epoch, item_id, ordinal, hidden, kind, message_role, context_clear, payload_json) "
        "VALUES (?, 'e1', ?, ?, 0, 'message', ?, 0, ?)",
        (session_id, f"item-{ordinal}", ordinal, role, json.dumps(payload)),
    )


def _write_orca_db(
    db_path: Path,
    *,
    with_records_table: bool,
    records: dict[str, dict],
    chat_ids: tuple[str, ...],
) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "CREATE TABLE journal_items ("
            "session_id TEXT NOT NULL, epoch TEXT NOT NULL, item_id TEXT NOT NULL, "
            "ordinal INTEGER NOT NULL, hidden INTEGER NOT NULL DEFAULT 0, kind TEXT, "
            "message_role TEXT, context_clear INTEGER NOT NULL DEFAULT 0, "
            "payload_json TEXT NOT NULL, PRIMARY KEY(session_id, epoch, item_id))"
        )
        if with_records_table:
            conn.execute(
                "CREATE TABLE agent_session_records ("
                "session_id TEXT PRIMARY KEY, record_json TEXT NOT NULL)"
            )
            for session_id, record in records.items():
                conn.execute(
                    "INSERT INTO agent_session_records (session_id, record_json) VALUES (?, ?)",
                    (session_id, json.dumps(record)),
                )
        for chat_id in chat_ids:
            _add_message(conn, chat_id, 0, "user", f"question in {chat_id}")
            _add_message(conn, chat_id, 1, "assistant", f"answer in {chat_id}")
        conn.commit()
    finally:
        conn.close()


def _export_orca(
    root: Path,
    *,
    with_records_table: bool = True,
    records: dict[str, dict] | None = None,
    chat_ids: tuple[str, ...] = ("chat-1",),
    bot_agent: str = "antigravity",
) -> tuple[Path, dict]:
    support = root / "support"
    support.mkdir()
    bot_dir = root / "bots" / "owner-bot"
    bot_dir.mkdir(parents=True)
    (bot_dir / "bot.json").write_text(
        json.dumps({"name": "owner-bot", "id": "bot-1", "agent": bot_agent}),
        encoding="utf-8",
    )
    _write_orca_db(
        support / "agent-session-domain.db",
        with_records_table=with_records_table,
        records=records or {},
        chat_ids=chat_ids,
    )
    out_dir = root / "archive" / "orca"
    state = {"version": 1, "sources": {}}
    chats = [
        {"id": chat_id, "title": f"Thread {chat_id}", "lastActivityAt": OBSERVED_AT}
        for chat_id in chat_ids
    ]
    with mock.patch.object(extra_export, "_orca_bot_chats", return_value=chats):
        summary = extra_export.export_orca(
            out_dir,
            state,
            support_dir=support,
            bots_dir=root / "bots",
            orca_cli="orca",
            full=False,
            dry_run=False,
        )
    return out_dir, summary


def _read_exported(out_dir: Path) -> dict[str, tuple[dict[str, str], str]]:
    exported: dict[str, tuple[dict[str, str], str]] = {}
    for path in sorted(out_dir.glob("*.md")):
        meta = extra_export._read_archive_frontmatter(path)
        exported[meta.get("session_id", "")] = (meta, path.read_text(encoding="utf-8"))
    return exported


@unittest.skipUnless(extra_export is not None, "ai_session_export upstream clone not found")
class OrcaProviderModelTests(unittest.TestCase):
    def test_record_provider_and_model_override_bot_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, summary = _export_orca(
                Path(tmp),
                records={"chat-1": {"provider": "kimi", "options": {"model": "kimi-k2"}}},
            )
            self.assertEqual(summary["scanned"], 1)
            self.assertNotIn("errors", summary)
            meta, text = _read_exported(out_dir)["chat-1"]
            self.assertEqual(meta["agent"], "kimi")
            self.assertEqual(meta["bot_default_agent"], "antigravity")
            self.assertEqual(meta["models_used"], '["kimi-k2"]')
            self.assertIn('agent: "kimi"\n', text)

    def test_same_provider_omits_bot_default_agent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, _ = _export_orca(
                Path(tmp),
                records={"chat-1": {"provider": "antigravity", "options": {"model": "gemini-3-pro"}}},
            )
            meta, _ = _read_exported(out_dir)["chat-1"]
            self.assertEqual(meta["agent"], "antigravity")
            self.assertNotIn("bot_default_agent", meta)
            self.assertEqual(meta["models_used"], '["gemini-3-pro"]')

    def test_missing_record_row_falls_back_to_bot_agent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, summary = _export_orca(Path(tmp), records={})
            self.assertEqual(summary["scanned"], 1)
            self.assertNotIn("errors", summary)
            meta, _ = _read_exported(out_dir)["chat-1"]
            self.assertEqual(meta["agent"], "antigravity")
            self.assertNotIn("bot_default_agent", meta)
            self.assertNotIn("models_used", meta)

    def test_missing_records_table_falls_back_to_bot_agent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir, summary = _export_orca(Path(tmp), with_records_table=False)
            self.assertEqual(summary["scanned"], 1)
            self.assertNotIn("errors", summary)
            meta, _ = _read_exported(out_dir)["chat-1"]
            self.assertEqual(meta["agent"], "antigravity")
            self.assertNotIn("bot_default_agent", meta)
            self.assertNotIn("models_used", meta)


def main() -> int:
    argparse.ArgumentParser(description="运行 session-archive extra_export 回归单测。").parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
