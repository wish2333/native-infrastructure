#!/usr/bin/env python3
"""Incremental exporter for Cherry Studio's local SQLite conversation store.

The live database belongs to Cherry Studio and is never opened. A throwaway copy
of the main database plus its WAL files is made under the archive's ignored
`.tmp/` directory, read, and removed.

Output follows the private session archive layout:
  archive/cherry_studio/<YYYYMMDD>_<title>.md
  state/cherry_studio.state.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

import os

DEFAULT_DB = (
    Path.home()
    / "Library"
    / "Application Support"
    / "CherryStudio"
    / "Data"
    / "cherrystudio.sqlite"
)
DEFAULT_ARCHIVE = (
    Path(os.environ["SESSION_ARCHIVE_DIR"]) / "cherry_studio"
    if os.environ.get("SESSION_ARCHIVE_DIR")
    else None
)
DEFAULT_STATE = (
    Path(os.environ["SESSION_ARCHIVE_STATE_DIR"]) / "cherry_studio.state.json"
    if os.environ.get("SESSION_ARCHIVE_STATE_DIR")
    else None
)
TMP_ROOT = Path(os.environ.get("TMPDIR", "/tmp"))

HEADING_RE = re.compile(r"^## (User|Assistant) \[(\d{2}:\d{2})\]$", re.MULTILINE)


# --------------------------------------------------------------------------- io


def yaml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def sanitize_filename(title: str, max_length: int = 80) -> str:
    text = (title or "").strip()
    text = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    if not text:
        text = "untitled"
    return text[:max_length]


def ms_to_dt(epoch_ms: int) -> datetime:
    return datetime.fromtimestamp(epoch_ms / 1000).astimezone()


def ms_to_iso(epoch_ms: int) -> str:
    return ms_to_dt(epoch_ms).isoformat(timespec="seconds")


def ms_to_date(epoch_ms: int) -> str:
    return ms_to_dt(epoch_ms).date().isoformat()


def ms_to_hhmm(epoch_ms: int) -> str:
    return ms_to_dt(epoch_ms).strftime("%H:%M")


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".cherry-export-", delete=False) as handle:
            temp_path = Path(handle.name)
            handle.write(data)
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "source": "cherry_studio", "sessions": {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("sessions"), dict):
        raise ValueError(f"unexpected state shape in {path}")
    return data


def save_state(path: Path, state: dict[str, Any]) -> None:
    atomic_write(path, (json.dumps(state, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))


@contextmanager
def sqlite_snapshot(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Copy the live DB (+ WAL) to ignored temp space, then read the copy."""
    if not db_path.is_file():
        raise FileNotFoundError(f"Cherry Studio database not found: {db_path}")
    TMP_ROOT.mkdir(parents=True, exist_ok=True)
    snapshot_dir = Path(tempfile.mkdtemp(prefix="cherry-studio-", dir=TMP_ROOT))
    snapshot = snapshot_dir / db_path.name
    conn: sqlite3.Connection | None = None
    try:
        shutil.copy2(db_path, snapshot)
        for suffix in ("-wal", "-journal"):
            sidecar = Path(str(db_path) + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, snapshot_dir / sidecar.name)
        conn = sqlite3.connect(snapshot)
        conn.row_factory = sqlite3.Row
        yield conn
    finally:
        if conn is not None:
            conn.close()
        shutil.rmtree(snapshot_dir, ignore_errors=True)


# ----------------------------------------------------------------------- extract


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _active_path(topic: dict[str, Any], messages: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Follow topic.active_node_id back to the root, returning root-first order."""
    path: list[dict[str, Any]] = []
    seen: set[str] = set()
    current = topic.get("active_node_id")
    while isinstance(current, str) and current in messages and current not in seen:
        seen.add(current)
        message = messages[current]
        path.append(message)
        current = message.get("parent_id")
    path.reverse()
    return path


def _render_parts(data_text: str) -> tuple[str, bool, list[str]]:
    """Return (archive body, has_nonempty_text_prose, part types)."""
    try:
        data = json.loads(data_text)
    except json.JSONDecodeError:
        return "", False, ["<invalid-json>"]
    parts = data.get("parts") if isinstance(data, dict) else None
    if not isinstance(parts, list):
        return "", False, []

    chunks: list[str] = []
    part_types: list[str] = []
    has_prose = False
    for part in parts:
        if not isinstance(part, dict):
            continue
        part_type = str(part.get("type") or "")
        part_types.append(part_type)
        if part_type == "text":
            text = part.get("text")
            if isinstance(text, str) and text.strip():
                has_prose = True
                chunks.append(text.strip())
        elif part_type == "file":
            filename = str(part.get("filename") or "").strip().replace("\n", " ").replace("\r", " ")
            media_type = str(part.get("mediaType") or "").strip()
            if filename:
                label = filename
            elif media_type:
                label = f"未命名附件 ({media_type})"
            else:
                label = "未命名附件"
            chunks.append(f"[附件: {label}]")
        # reasoning, dynamic-tool, data-translation, data-error, data-clear,
        # step-start and unknown parts are not conversation body text.
    return "\n\n".join(chunks).strip(), has_prose, part_types


def _fallback_title(messages: list[dict[str, Any]], session_id: str) -> str:
    for role in ("user", "assistant"):
        for message in messages:
            if message["role"] != role:
                continue
            for line in message["content"].splitlines():
                text = line.strip()
                if not text or text.startswith("[附件: "):
                    continue
                text = re.sub(r"^#{1,6}\s+", "", text).strip()
                if text:
                    return text[:120]
    return session_id


def _single_line(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def build_records(conn: sqlite3.Connection) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    stats: dict[str, Any] = {
        "scanned_topics": 0,
        "skipped_topics": Counter(),
        "part_types": Counter(),
        "skipped_messages": Counter(),
        "attachment_markers": 0,
        "off_path_messages": Counter(),
        "active_branch_messages": Counter(),
    }

    topic_cols = _table_columns(conn, "topic")
    message_cols = _table_columns(conn, "message")
    topic_select = "id, name, active_node_id, created_at, updated_at"
    if "deleted_at" in topic_cols:
        topic_select += ", deleted_at"
    message_select = "id, parent_id, topic_id, role, data, created_at, updated_at"
    if "deleted_at" in message_cols:
        message_select += ", deleted_at"

    topics = [dict(row) for row in conn.execute(f"SELECT {topic_select} FROM topic ORDER BY created_at, id")]
    messages: dict[str, dict[str, Any]] = {}
    for row in conn.execute(f"SELECT {message_select} FROM message"):
        message = dict(row)
        if message.get("deleted_at"):
            continue
        messages[message["id"]] = message

    messages_by_topic: dict[str, list[dict[str, Any]]] = {}
    for message in messages.values():
        messages_by_topic.setdefault(message["topic_id"], []).append(message)

    records: list[dict[str, Any]] = []
    for topic in topics:
        if topic.get("deleted_at"):
            continue
        stats["scanned_topics"] += 1
        session_id = str(topic["id"])
        path = _active_path(topic, messages)
        if not path:
            stats["skipped_topics"]["no_active_branch"] += 1
            continue

        path_ids = {message["id"] for message in path}
        for message in messages_by_topic.get(session_id, []):
            if message["role"] in ("user", "assistant") and message["id"] not in path_ids:
                stats["off_path_messages"][message["role"]] += 1

        rendered: list[dict[str, Any]] = []
        has_prose = False
        for message in path:
            role = message["role"]
            if role not in ("user", "assistant"):
                continue
            stats["active_branch_messages"][role] += 1
            content, message_has_prose, part_types = _render_parts(str(message["data"]))
            stats["part_types"].update(part_types)
            has_prose = has_prose or message_has_prose
            stats["attachment_markers"] += content.count("[附件: ")
            if not content:
                if part_types:
                    reason = "only_" + "+".join(sorted(set(part_types)))
                else:
                    reason = "empty"
                stats["skipped_messages"][reason] += 1
                continue
            rendered.append(
                {
                    "role": role,
                    "content": content,
                    "created_at": int(message["created_at"]),
                }
            )

        if not has_prose:
            stats["skipped_topics"]["no_prose"] += 1
            continue
        if not rendered:
            stats["skipped_topics"]["no_rendered_message"] += 1
            continue

        created_ms = min(message["created_at"] for message in rendered)
        updated_ms = max(message["created_at"] for message in rendered)
        title = _single_line(str(topic.get("name") or "")) or _fallback_title(rendered, session_id)
        title = title[:120] or session_id

        records.append(
            {
                "session_id": session_id,
                "title": title,
                "created_at": created_ms,
                "updated_at": updated_ms,
                "messages": rendered,
            }
        )

    stats["exported_topics"] = len(records)
    stats["exported_messages"] = sum(len(record["messages"]) for record in records)
    return records, stats


# ------------------------------------------------------------------------ render


def render_record(record: dict[str, Any]) -> str:
    title = record["title"]
    lines: list[str] = [
        "---",
        "source: cherry_studio",
        f"session_id: {yaml_string(record['session_id'])}",
        f"title: {yaml_string(title)}",
        f"date: {yaml_string(ms_to_date(record['created_at']))}",
        f"created_at: {yaml_string(ms_to_iso(record['created_at']))}",
        f"updated_at: {yaml_string(ms_to_iso(record['updated_at']))}",
        f"message_count: {len(record['messages'])}",
        "---",
        "",
        f"# {title}",
        "",
    ]
    for message in record["messages"]:
        section = "User" if message["role"] == "user" else "Assistant"
        lines.append(f"## {section} [{ms_to_hhmm(message['created_at'])}]")
        lines.append("")
        lines.append(message["content"].rstrip())
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def archived_session_id(path: Path, max_head_bytes: int = 65536) -> str | None:
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            head = handle.read(max_head_bytes)
    except OSError:
        return None
    if not head.startswith("---"):
        return None
    close = head.find("\n---", 3)
    window = head[:close] if close != -1 else head
    match = re.search(r"^session_id:\s*(.+)$", window, re.MULTILINE)
    if not match:
        return None
    try:
        return str(json.loads(match.group(1).strip()))
    except json.JSONDecodeError:
        return match.group(1).strip().strip('"')


def build_claim_index(output_dir: Path) -> dict[str, Path]:
    claims: dict[str, Path] = {}
    if not output_dir.is_dir():
        return claims
    for path in sorted(output_dir.glob("*.md")):
        session_id = archived_session_id(path)
        if session_id and session_id not in claims:
            claims[session_id] = path
    return claims


def unique_output_path(output_dir: Path, date_ymd: str, title: str) -> Path:
    stem = f"{date_ymd.replace('-', '')}_{sanitize_filename(title)}"
    candidate = output_dir / f"{stem}.md"
    counter = 2
    while candidate.exists():
        candidate = output_dir / f"{stem}_{counter}.md"
        counter += 1
    return candidate


def resolve_target(
    output_dir: Path,
    record: dict[str, Any],
    state_sessions: dict[str, Any],
    claims: dict[str, Path],
) -> Path:
    session_id = record["session_id"]
    previous = state_sessions.get(session_id)
    if isinstance(previous, dict):
        output_name = previous.get("output_file")
        if isinstance(output_name, str) and output_name and "/" not in output_name:
            candidate = output_dir / output_name
            owner = claims.get(session_id)
            if candidate == owner:
                return candidate
            if candidate.exists() and archived_session_id(candidate) in (None, session_id):
                return candidate
            if not candidate.exists() and (owner is None or owner == candidate):
                return candidate
    claimed = claims.get(session_id)
    if claimed is not None:
        return claimed
    return unique_output_path(output_dir, ms_to_date(record["created_at"]), record["title"])


# ---------------------------------------------------------------------- validate


def parse_frontmatter(text: str) -> tuple[dict[str, str], str] | None:
    if not text.startswith("---\n"):
        return None
    close = text.find("\n---\n", 4)
    if close == -1:
        return None
    raw = text[4:close]
    values: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            return None
        value = value.strip()
        if value.startswith('"'):
            try:
                value = str(json.loads(value))
            except json.JSONDecodeError:
                pass
        values[key.strip()] = value
    return values, text[close + 5 :]


def validate_archive(output_dir: Path) -> dict[str, Any]:
    errors: list[str] = []
    session_ids: set[str] = set()
    files = sorted(output_dir.glob("*.md")) if output_dir.is_dir() else []
    heading_total = 0
    message_total = 0
    required = ("source", "session_id", "title", "date", "created_at", "updated_at", "message_count")
    for path in files:
        text = path.read_text(encoding="utf-8")
        parsed = parse_frontmatter(text)
        if parsed is None:
            errors.append(f"{path.name}: missing or malformed frontmatter")
            continue
        fm, _body = parsed
        missing = [key for key in required if not fm.get(key)]
        if missing:
            errors.append(f"{path.name}: missing frontmatter fields {missing}")
            continue
        if fm["source"] != "cherry_studio":
            errors.append(f"{path.name}: wrong source {fm['source']!r}")
        sid = fm["session_id"]
        if sid in session_ids:
            errors.append(f"{path.name}: duplicate session_id {sid}")
        session_ids.add(sid)
        try:
            count = int(fm["message_count"])
        except ValueError:
            errors.append(f"{path.name}: non-numeric message_count")
            continue
        headings = len(HEADING_RE.findall(text))
        if count != headings:
            errors.append(f"{path.name}: message_count {count} != heading count {headings}")
        heading_total += headings
        message_total += count
        try:
            created = datetime.fromisoformat(fm["created_at"])
            updated = datetime.fromisoformat(fm["updated_at"])
            if updated < created:
                errors.append(f"{path.name}: updated_at before created_at")
            if fm["date"] != created.date().isoformat():
                errors.append(f"{path.name}: date does not match created_at")
        except ValueError:
            errors.append(f"{path.name}: invalid created_at/updated_at")

    return {
        "ok": not errors,
        "files": len(files),
        "unique_session_ids": len(session_ids),
        "message_count_total": message_total,
        "heading_count_total": heading_total,
        "errors": errors[:50],
        "error_count": len(errors),
    }


# --------------------------------------------------------------------------- main


def run_export(
    *,
    db_path: Path,
    output_dir: Path,
    state_path: Path,
    full: bool,
    dry_run: bool,
) -> dict[str, Any]:
    state = load_state(state_path)
    state_sessions: dict[str, Any] = state.setdefault("sessions", {})
    claims = build_claim_index(output_dir)
    summary = Counter()
    with sqlite_snapshot(db_path) as conn:
        records, stats = build_records(conn)

    changed_state = False
    for record in records:
        session_id = record["session_id"]
        text = render_record(record)
        target = resolve_target(output_dir, record, state_sessions, claims)
        exists = target.is_file()
        previous_text = target.read_text(encoding="utf-8") if exists else None
        if exists and not full and previous_text == text:
            status = "unchanged"
        elif exists:
            status = "updated"
        else:
            status = "created"
        if not dry_run and status != "unchanged":
            atomic_write(target, text.encode("utf-8"))
            claims[session_id] = target
        if not dry_run:
            entry = {
                "output_file": target.name,
                "message_count": len(record["messages"]),
                "content_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
            if state_sessions.get(session_id) != entry:
                state_sessions[session_id] = entry
                changed_state = True
        summary[status] += 1

    result: dict[str, Any] = {
        "source": "cherry_studio",
        "scanned_topics": stats["scanned_topics"],
        "exported_topics": stats["exported_topics"],
        "exported_messages": stats["exported_messages"],
        "skipped_topics": dict(stats["skipped_topics"]),
        "skipped_messages": dict(stats["skipped_messages"]),
        "off_path_messages": dict(stats["off_path_messages"]),
        "active_branch_messages": dict(stats["active_branch_messages"]),
        "part_types": dict(stats["part_types"]),
        "attachment_markers": stats["attachment_markers"],
        "status": dict(summary),
        "dry_run": dry_run,
    }

    if not dry_run:
        validation = validate_archive(output_dir)
        result["validation"] = validation
        state["version"] = 1
        state["source"] = "cherry_studio"
        state["last_run"] = {
            "finished_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "scanned_topics": stats["scanned_topics"],
            "exported_topics": stats["exported_topics"],
            "exported_messages": stats["exported_messages"],
            "skipped_topics": dict(stats["skipped_topics"]),
            "status": dict(summary),
            "validation_ok": validation["ok"],
        }
        save_state(state_path, state)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE, required=DEFAULT_ARCHIVE is None)
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE, required=DEFAULT_STATE is None)
    parser.add_argument("--full", action="store_true", help="rewrite every exported session even when unchanged")
    parser.add_argument("--dry-run", action="store_true", help="count without writing files or state")
    args = parser.parse_args()

    result = run_export(
        db_path=args.db,
        output_dir=args.archive,
        state_path=args.state,
        full=args.full,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if not args.dry_run and not result.get("validation", {}).get("ok", False):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
