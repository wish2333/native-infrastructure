#!/usr/bin/env python3
"""Companion exporter for session sources the upstream exporter drops or lacks.

Covers:
  - hermes: all visible user/assistant turns from the local Hermes SQLite store
  - dsh-subagent: DeepSeek Harness sessions whose origin is `subagent`
  - grok-subagent: Grok sessions whose summary kind is `subagent`
  - claude-subagent: Claude Code sidechain transcripts under subagents/

Output uses the upstream Markdown layout and adds optional frontmatter fields
(`origin`, `parent_session_id`, `delegation_depth`, `agent_preset`, `agent_label`,
`agent_name`, `agent_id`). State lives in a separate JSON file so the upstream
exporter's state is never touched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import os

def _bootstrap_upstream(argv: list[str]) -> Path:
    raw = ""
    for i, tok in enumerate(argv):
        if tok == "--upstream-src" and i + 1 < len(argv):
            raw = argv[i + 1]
            break
        if tok.startswith("--upstream-src="):
            raw = tok.split("=", 1)[1]
            break
    if not raw:
        raw = os.environ.get("AI_SESSION_EXPORT_SRC", "")
    if not raw:
        env_dir = os.environ.get("AI_SESSION_EXPORT_DIR", "")
        if env_dir:
            raw = str(Path(env_dir) / "src")
    if not raw or not Path(raw).is_dir():
        raise SystemExit(
            "error: set --upstream-src, AI_SESSION_EXPORT_SRC, or AI_SESSION_EXPORT_DIR "
            "pointing to your local clone of https://github.com/grapeot/ai_session_export"
        )
    p = Path(raw).resolve()
    sys.path.insert(0, str(p))
    return p

_bootstrap_upstream(sys.argv[1:])

from ai_session_export.markdown import render_markdown  # noqa: E402
from ai_session_export.models import MessageTurn, SessionRecord  # noqa: E402
from ai_session_export.sources import claude_code as claude_mod  # noqa: E402
from ai_session_export.sources import dsh as dsh_mod  # noqa: E402
from ai_session_export.sources import grok as grok_mod  # noqa: E402
from ai_session_export.utils import (  # noqa: E402
    atomic_write_archive,
    parse_iso_timestamp,
    should_skip_session,
    to_local_date,
    unique_output_path,
)

ARCHIVE_DEFAULT = Path(os.environ["SESSION_ARCHIVE_DIR"]) if os.environ.get("SESSION_ARCHIVE_DIR") else None
STATE_DEFAULT = (
    Path(os.environ["SESSION_ARCHIVE_STATE_DIR"]) / "extra.state.json"
    if os.environ.get("SESSION_ARCHIVE_STATE_DIR")
    else None
)
HERMES_DB_DEFAULT = Path.home() / ".hermes" / "state.db"
DSH_SESSIONS_DEFAULT = Path.home() / ".dsh" / "sessions"
GROK_SESSIONS_DEFAULT = Path.home() / ".grok" / "sessions"
CLAUDE_PROJECTS_DEFAULT = Path.home() / ".claude" / "projects"

SYSTEM_REMINDER_PATTERN = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
RUNTIME_CONTEXT_PREFIX = "Current runtime context."


# --------------------------------------------------------------------------- io


def load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "sources": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("sources"), dict):
        raise ValueError(f"unexpected state shape in {path}")
    return data


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_archive(path, (json.dumps(state, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))


def render_with_extras(record: SessionRecord, extras: dict[str, Any]) -> str:
    text = render_markdown(record)
    lines = [
        f"{key}: {json.dumps(str(value), ensure_ascii=False)}"
        for key, value in extras.items()
        if value not in (None, "")
    ]
    if not lines:
        return text
    marker = "\n---\n\n# "
    index = text.find(marker)
    if index == -1:
        raise ValueError("rendered archive is missing its frontmatter terminator")
    return text[:index] + "\n" + "\n".join(lines) + marker + text[index + len(marker):]


def upsert(
    state_src: dict[str, Any],
    output_dir: Path,
    key: str,
    record: SessionRecord,
    extras: dict[str, Any],
    *,
    full: bool,
    dry_run: bool,
) -> str:
    text = render_with_extras(record, extras)
    previous = state_src.get(key) if isinstance(state_src.get(key), dict) else {}
    existing = previous.get("output_file")
    path = output_dir / existing if isinstance(existing, str) and existing else None
    if path is not None and path.is_file():
        if not full and path.read_text(encoding="utf-8") == text:
            return "unchanged"
        status = "updated"
    else:
        path = unique_output_path(output_dir, record.date, record.title)
        status = "created"
    if not dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_archive(path, text.encode("utf-8"))
        state_src[key] = {"output_file": path.name}
    return status


def _bump(summary: dict[str, Any], status: str) -> None:
    summary[status] = summary.get(status, 0) + 1


# ----------------------------------------------------------------------- Hermes


def _hermes_content_text(raw: Any) -> str:
    if raw is None:
        return ""
    if isinstance(raw, (bytes, bytearray)):
        raw = bytes(raw).decode("utf-8", "replace")
    if not isinstance(raw, str):
        raw = str(raw)
    if raw.startswith("\x00json:"):
        try:
            value = json.loads(raw[len("\x00json:"):])
        except json.JSONDecodeError:
            return raw
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, list):
            parts: list[str] = []
            for item in value:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and isinstance(item.get("text"), str):
                    if item.get("type") in (None, "text", "input_text", "output_text"):
                        parts.append(item["text"])
                elif isinstance(item, dict) and isinstance(item.get("content"), str):
                    parts.append(item["content"])
            return "\n\n".join(part.strip() for part in parts if part.strip())
        if isinstance(value, dict) and isinstance(value.get("text"), str):
            return value["text"].strip()
        return ""
    return raw.strip()


def export_hermes(
    output_dir: Path,
    state_src: dict[str, Any],
    *,
    db_path: Path,
    full: bool,
    dry_run: bool,
) -> dict[str, Any]:
    summary = {"scanned": 0, "skipped": 0}
    if not db_path.is_file():
        summary["error"] = "hermes state.db not found"
        return summary
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        sessions = conn.execute(
            "SELECT id, title, source, started_at, model, cwd, parent_session_id "
            "FROM sessions ORDER BY started_at, id"
        ).fetchall()
        rows = conn.execute(
            "SELECT session_id, role, content, timestamp, display_order, display_kind "
            "FROM messages "
            "WHERE role IN ('user', 'assistant') "
            "  AND (active = 1 OR compacted = 1) "
            "  AND content IS NOT NULL AND trim(content) <> '' "
            "  AND COALESCE(json_extract(display_metadata, '$.model_only'), 0) = 0 "
            "ORDER BY session_id, display_order ASC, active DESC, id DESC"
        ).fetchall()
    finally:
        conn.close()

    by_session: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for row in rows:
        by_session[row["session_id"]].append(row)

    for session in sessions:
        summary["scanned"] += 1
        sid = str(session["id"])
        seen_slots: set[Any] = set()
        messages: list[MessageTurn] = []
        for row in by_session.get(sid, []):
            slot = row["display_order"]
            if slot is not None:
                if slot in seen_slots:
                    continue
                seen_slots.add(slot)
            text = _hermes_content_text(row["content"])
            if not text:
                continue
            ts = row["timestamp"]
            when = int(float(ts) * 1000) if isinstance(ts, (int, float)) and ts > 0 else None
            role = "user" if row["role"] == "user" else "assistant"
            messages.append(MessageTurn(role=role, content=text, time_created=when))
        if not messages:
            summary["skipped"] += 1
            continue

        started = session["started_at"]
        if isinstance(started, (int, float)) and started > 0:
            date = datetime.fromtimestamp(float(started)).date().isoformat()
        else:
            first_time = next((m.time_created for m in messages if m.time_created), None)
            if first_time is not None:
                date = datetime.fromtimestamp(first_time / 1000).date().isoformat()
            else:
                summary["skipped"] += 1
                continue

        title = str(session["title"] or "").strip()
        if not title:
            first_user = next((m.content for m in messages if m.role == "user"), "")
            title = first_user.splitlines()[0][:120] if first_user else sid
        model = str(session["model"] or "").strip()
        record = SessionRecord(
            source="hermes",
            session_id=sid,
            title=title,
            date=date,
            messages=messages,
            project_directory=str(session["cwd"] or ""),
            models_used=[model] if model else [],
        )
        extras = {
            "origin": session["source"],
            "parent_session_id": session["parent_session_id"],
        }
        _bump(summary, upsert(state_src, output_dir, sid, record, extras, full=full, dry_run=dry_run))
    return summary


# ---------------------------------------------------------------- DSH subagent


def _message_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_dsh_any(file_path: Path) -> tuple[str, SessionRecord | None, dict[str, Any]] | None:
    session_id = ""
    parent = ""
    origin = ""
    preset = ""
    depth: Any = ""
    cwd = ""
    created_at_ms = 0
    latest_timestamp_ms = 0
    title = ""
    label = ""
    models: set[str] = set()
    current_model: str | None = None
    messages: list[MessageTurn] = []
    pending_user_turns: list[int] = []
    seen_user_hashes: set[str] = set()

    def add_user(text: str, when: int | None) -> None:
        text = dsh_mod._strip_system_reminders(text)
        if not text or text.startswith(RUNTIME_CONTEXT_PREFIX):
            return
        digest = _message_hash(text)
        if digest in seen_user_hashes:
            return
        seen_user_hashes.add(digest)
        messages.append(MessageTurn(role="user", content=text, time_created=when, model=current_model))
        pending_user_turns.append(len(messages) - 1)

    for raw_line in dsh_mod._read_session_text(file_path).splitlines():
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        try:
            event = json.loads(raw_line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        event_type = event.get("type")
        raw_time = event.get("time")
        when = raw_time if isinstance(raw_time, int) and not isinstance(raw_time, bool) else None
        if when:
            latest_timestamp_ms = max(latest_timestamp_ms, when)
        data = event.get("data")
        data = data if isinstance(data, dict) else {}

        if event_type == "session":
            session_id = str(event.get("id") or session_id)
            cwd = str(event.get("cwd") or cwd)
            origin = str(event.get("origin") or origin)
            parent = str(event.get("parentSession") or parent)
            preset = str(event.get("agentPreset") or preset)
            depth = event.get("delegationDepth") if event.get("delegationDepth") is not None else depth
            created_at_ms = int(event.get("createdAt") or created_at_ms)
            continue
        if event_type == "subagent/descriptor":
            label = str(data.get("label") or label)
            continue
        if event_type == "session/title":
            candidate = str(data.get("title") or "").strip()
            if candidate:
                title = candidate
            continue
        if event_type == "request/header":
            model = dsh_mod._model_from_request_header(data.get("header"))
            if model:
                current_model = model
                models.add(model)
                for index in pending_user_turns:
                    messages[index] = messages[index]._replace(model=model)
                pending_user_turns.clear()
            continue
        if event_type == "request/context":
            model = dsh_mod._format_model(str(data.get("provider") or "").strip(), str(data.get("model") or "").strip())
            if model:
                current_model = model
                models.add(model)
            continue
        if event_type == "user/message":
            source = data.get("source")
            if isinstance(source, dict) and source.get("kind") not in ("user", None):
                continue
            add_user(dsh_mod._extract_text_content(data.get("content")), when)
            continue
        if event_type == "agent/inbox/spliced":
            for item in data.get("inserted") or []:
                if not isinstance(item, dict) or item.get("role") != "user":
                    continue
                source = item.get("source")
                source = source if isinstance(source, dict) else {}
                if source.get("kind") not in ("user", "agent-message"):
                    continue
                add_user(dsh_mod._extract_text_content(item.get("content")), when)
            continue
        if event_type == "assistant/message":
            message = data.get("message")
            message = message if isinstance(message, dict) else {}
            model = dsh_mod._model_from_message_source(message.get("source"))
            if model:
                current_model = model
                models.add(model)
                for index in pending_user_turns:
                    messages[index] = messages[index]._replace(model=model)
            pending_user_turns.clear()
            text = dsh_mod._extract_text_content(message.get("content"))
            if not text:
                continue
            messages.append(
                MessageTurn(role="assistant", content=text, time_created=when, model=model or current_model)
            )

    extras = {
        "origin": origin or "primary",
        "parent_session_id": parent,
        "delegation_depth": depth,
        "agent_preset": preset,
        "agent_label": label,
    }
    if not session_id or not messages:
        return origin, None, extras
    if not created_at_ms and not latest_timestamp_ms:
        return origin, None, extras
    if not title:
        first_user = next((m.content for m in messages if m.role == "user"), "")
        title = first_user.splitlines()[0][:120] if first_user else (label or session_id)
    record = SessionRecord(
        source="dsh",
        session_id=session_id,
        title=title,
        date=dsh_mod.ms_to_date(created_at_ms or latest_timestamp_ms),
        messages=messages,
        project_directory=cwd,
        models_used=sorted(models),
    )
    return origin, record, extras


def export_dsh_subagents(
    output_dir: Path,
    state_src: dict[str, Any],
    *,
    sessions_dir: Path,
    full: bool,
    dry_run: bool,
) -> dict[str, Any]:
    summary = {"scanned": 0, "skipped": 0}
    for file_path in dsh_mod._iter_session_files(sessions_dir):
        parsed = parse_dsh_any(file_path)
        if parsed is None or parsed[0] != "subagent":
            continue
        summary["scanned"] += 1
        _, record, extras = parsed
        if record is None:
            summary["skipped"] += 1
            continue
        _bump(
            summary,
            upsert(state_src, output_dir, record.session_id, record, extras, full=full, dry_run=dry_run),
        )
    return summary


# --------------------------------------------------------------- Grok subagent


def parse_grok_any(file_path: Path) -> tuple[SessionRecord, dict[str, Any]] | None:
    summary = json.loads(file_path.with_name("summary.json").read_text(encoding="utf-8"))
    if not isinstance(summary, dict):
        raise ValueError("invalid summary object")
    info = grok_mod._object(summary.get("info"), "session info")
    session_id = info.get("id")
    events = grok_mod._surviving_updates(file_path)
    started = parse_iso_timestamp(str(summary.get("created_at") or ""))
    if started is None:
        first_timestamp = next((timestamp for event in events if (timestamp := grok_mod._timestamp(event))), None)
        if first_timestamp is not None:
            started = datetime.fromtimestamp(first_timestamp / 1000, timezone.utc)
    if not isinstance(session_id, str) or not session_id or started is None:
        return None
    messages: list[MessageTurn] = []
    previous_key = None
    current_prompt_model: str | None = None
    for event in events:
        params = grok_mod._params(event)
        if params.get("sessionId", session_id) != session_id:
            continue
        update = params.get("update") or {}
        tag = update.get("sessionUpdate")
        if event.get("method", "session/update") != "session/update":
            previous_key = None
            continue
        if tag == "rewind_marker":
            previous_key = None
            current_prompt_model = None
            continue
        if tag not in {"user_message_chunk", "agent_message_chunk"}:
            if tag != "agent_thought_chunk":
                previous_key = None
            continue
        meta = grok_mod._object(update.get("_meta"), "chunk metadata")
        content = grok_mod._object(update.get("content"), "chunk content")
        content_meta = grok_mod._object(content.get("_meta"), "content metadata")
        notification_meta = grok_mod._object(params.get("_meta"), "notification metadata")
        prompt_id = notification_meta.get("promptId")
        model_id = meta.get("modelId")
        model_id = model_id if isinstance(model_id, str) and model_id else None
        if (
            meta.get("hostTurn")
            or meta.get("hideFromScrollback")
            or content_meta.get("bash_command")
            or grok_mod._prompt_hides_user_echo(prompt_id)
        ):
            if tag == "user_message_chunk" and model_id:
                current_prompt_model = model_id
            previous_key = None
            continue
        if content.get("type") != "text" or not isinstance(content.get("text"), str):
            continue
        text = content_meta.get("displayText", content["text"])
        if not isinstance(text, str) or not text:
            continue
        if tag == "user_message_chunk" and grok_mod._legacy_hidden_user_text(text):
            previous_key = None
            continue
        role = "user" if tag == "user_message_chunk" else "assistant"
        timestamp = grok_mod._timestamp(event)
        key = (role, meta.get("promptIndex"), prompt_id)
        if role == "user":
            current_prompt_model = model_id or current_prompt_model
            if key == previous_key and messages:
                messages[-1] = messages[-1]._replace(
                    content=messages[-1].content + text, model=model_id or messages[-1].model
                )
            else:
                messages.append(MessageTurn(role, text, timestamp, model_id))
        else:
            if key == previous_key and messages:
                messages[-1] = messages[-1]._replace(content=messages[-1].content + text)
            else:
                messages.append(MessageTurn(role, text, timestamp, current_prompt_model))
        previous_key = key
    messages = [message._replace(content=message.content.strip()) for message in messages if message.content.strip()]
    first_user = next((message.content for message in messages if message.role == "user"), "")
    if not first_user:
        return None
    title = str(summary.get("generated_title") or summary.get("session_summary") or first_user.splitlines()[0][:120])
    if should_skip_session(title):
        title = first_user.splitlines()[0][:120]
    models = sorted({message.model for message in messages if message.model})
    summary_model = summary.get("current_model_id")
    if isinstance(summary_model, str) and summary_model and summary_model not in models:
        models.append(summary_model)
    record = SessionRecord(
        "grok",
        session_id,
        title,
        to_local_date(started).isoformat(),
        messages,
        project_directory=str(info.get("cwd") or ""),
        models_used=models,
    )
    extras = {
        "origin": str(summary.get("session_kind") or "subagent"),
        "agent_name": summary.get("agent_name"),
        "agent_id": summary.get("agent_id") or session_id,
    }
    return record, extras


def export_grok_subagents(
    output_dir: Path,
    state_src: dict[str, Any],
    *,
    sessions_dir: Path,
    full: bool,
    dry_run: bool,
) -> dict[str, Any]:
    summary = {"scanned": 0, "skipped": 0}
    if not sessions_dir.is_dir():
        return summary
    for file_path in sorted(sessions_dir.glob("*/*/updates.jsonl")):
        data = json.loads(file_path.with_name("summary.json").read_text(encoding="utf-8"))
        if not str(data.get("session_kind") or "").startswith("subagent"):
            continue
        summary["scanned"] += 1
        parsed = parse_grok_any(file_path)
        if parsed is None:
            summary["skipped"] += 1
            continue
        record, extras = parsed
        _bump(summary, upsert(state_src, output_dir, record.session_id, record, extras, full=full, dry_run=dry_run))
    return summary


# ------------------------------------------------------------- Claude subagent


def export_claude_subagents(
    output_dir: Path,
    state_src: dict[str, Any],
    *,
    projects_dir: Path,
    full: bool,
    dry_run: bool,
) -> dict[str, Any]:
    summary = {"scanned": 0, "skipped": 0}
    if not projects_dir.is_dir():
        return summary
    for file_path in sorted(projects_dir.glob("*/*/subagents/*.jsonl")):
        summary["scanned"] += 1
        diagnostics: list[dict[str, Any]] = []
        parent_id = agent_id = cwd = ""
        models: set[str] = set()
        messages: list[MessageTurn] = []
        pending: list[int] = []
        first_user: str | None = None
        started_at: datetime | None = None
        latest_ms = 0
        for _, event in claude_mod._iter_jsonl(file_path, diagnostics):
            parent_id = str(event.get("sessionId") or parent_id)
            agent_id = str(event.get("agentId") or agent_id)
            cwd = str(event.get("cwd") or cwd)
            ts = parse_iso_timestamp(str(event.get("timestamp") or ""))
            when = int(ts.timestamp() * 1000) if ts is not None else None
            if when:
                latest_ms = max(latest_ms, when)
            if ts is not None and started_at is None:
                started_at = ts
            kind = event.get("type")
            if kind == "user":
                text = claude_mod._extract_text_content((event.get("message") or {}).get("content"))
                if not text:
                    continue
                if first_user is None:
                    first_user = text
                messages.append(MessageTurn("user", text, when))
                pending.append(len(messages) - 1)
            elif kind == "assistant":
                message = event.get("message") or {}
                model = str(message.get("model") or "").strip()
                if model:
                    models.add(model)
                    for index in pending:
                        messages[index] = messages[index]._replace(model=model)
                pending.clear()
                text = claude_mod._extract_text_content(message.get("content"))
                if text:
                    messages.append(MessageTurn("assistant", text, when, model or None))
        if not messages or not parent_id or not agent_id:
            summary["skipped"] += 1
            continue
        if started_at is None:
            if not latest_ms:
                summary["skipped"] += 1
                continue
            started_at = datetime.fromtimestamp(latest_ms / 1000)
        title = first_user.splitlines()[0][:120] if first_user else agent_id
        record = SessionRecord(
            source="claude_code",
            session_id=f"{parent_id}:{agent_id}",
            title=title,
            date=to_local_date(started_at).isoformat(),
            messages=messages,
            project_directory=cwd,
            models_used=sorted(models),
        )
        extras = {"origin": "subagent", "parent_session_id": parent_id, "agent_id": agent_id}
        _bump(summary, upsert(state_src, output_dir, record.session_id, record, extras, full=full, dry_run=dry_run))
    return summary


# ------------------------------------------------------------------------- main


def run_source(
    source: str,
    state: dict[str, Any],
    archive: Path,
    *,
    full: bool,
    dry_run: bool,
    hermes_db: Path,
    dsh_sessions: Path,
    grok_sessions: Path,
    claude_projects: Path,
) -> dict[str, Any]:
    state_src = state.setdefault("sources", {}).setdefault(source, {})
    if source == "hermes":
        result = export_hermes(archive / "hermes", state_src, db_path=hermes_db, full=full, dry_run=dry_run)
    elif source == "dsh-subagent":
        result = export_dsh_subagents(archive / "dsh", state_src, sessions_dir=dsh_sessions, full=full, dry_run=dry_run)
    elif source == "grok-subagent":
        result = export_grok_subagents(archive / "grok", state_src, sessions_dir=grok_sessions, full=full, dry_run=dry_run)
    elif source == "claude-subagent":
        result = export_claude_subagents(archive / "claude_code", state_src, projects_dir=claude_projects, full=full, dry_run=dry_run)
    else:
        raise ValueError(f"unknown source: {source}")
    return {"source": source, **result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        choices=["all", "hermes", "dsh-subagent", "grok-subagent", "claude-subagent"],
        default="all",
    )
    parser.add_argument("--upstream-src", type=Path, default=None, help="Path to grapeot/ai_session_export/src")
    parser.add_argument("--archive", type=Path, default=ARCHIVE_DEFAULT, required=ARCHIVE_DEFAULT is None)
    parser.add_argument("--state", type=Path, default=STATE_DEFAULT, required=STATE_DEFAULT is None)
    parser.add_argument("--hermes-db", type=Path, default=HERMES_DB_DEFAULT)
    parser.add_argument("--dsh-sessions", type=Path, default=DSH_SESSIONS_DEFAULT)
    parser.add_argument("--grok-sessions", type=Path, default=GROK_SESSIONS_DEFAULT)
    parser.add_argument("--claude-projects", type=Path, default=CLAUDE_PROJECTS_DEFAULT)
    parser.add_argument("--full", action="store_true", help="rewrite every exported session even when unchanged")
    parser.add_argument("--dry-run", action="store_true", help="count without writing files or state")
    args = parser.parse_args()

    state = load_state(args.state)
    sources = ["hermes", "dsh-subagent", "grok-subagent", "claude-subagent"] if args.source == "all" else [args.source]
    results = []
    for source in sources:
        try:
            result = run_source(
                source,
                state,
                args.archive,
                full=args.full,
                dry_run=args.dry_run,
                hermes_db=args.hermes_db,
                dsh_sessions=args.dsh_sessions,
                grok_sessions=args.grok_sessions,
                claude_projects=args.claude_projects,
            )
        except Exception as error:  # isolate one source so the rest still run
            result = {"source": source, "error": f"{type(error).__name__}: {error}"}
        results.append(result)
        print(json.dumps(result, ensure_ascii=False))
    if not args.dry_run and args.source == "all":
        save_state(args.state, state)
    elif not args.dry_run:
        save_state(args.state, state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
