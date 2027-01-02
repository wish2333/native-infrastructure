#!/usr/bin/env python3
"""Read-only conditional patrol for open Orca Bot Items.

This script calls only `orca bot list --json` and
`orca bot item list --bot <name> --json`. It never modifies Orca Bots, Items,
or repositories. The only optional write is the local dedup state JSON file,
and only when `--commit-state` or `--init` is passed.

Detected conditions:
  1. new_item: an open Item absent from an existing `seen_items` baseline.
  2. orphan_in_progress: `in_progress` with empty `links` and `wait`, idle for
     at least `--orphan-hours`.
  3. waiting_without_wakeup: `waiting` with empty `wait`.
  4. stale_open: any open Item idle for at least `--stale-hours`.

Usage examples:
  python3 scripts/check_orca_items.py --precheck
  python3 scripts/check_orca_items.py --commit-state
  python3 scripts/check_orca_items.py --init
  python3 scripts/check_orca_items.py --json
  python3 scripts/check_orca_items.py --input-json fixture.json --precheck
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
DEFAULT_STATE_REL = Path(".local") / "state" / "orca-item-watch.json"
SCHEMA_VERSION = 1
KIND_ORDER = (
    "new_item",
    "orphan_in_progress",
    "waiting_without_wakeup",
    "stale_open",
)
CLOSED_STATUSES = {
    "done",
    "canceled",
    "cancelled",
    "closed",
    "archived",
    "dismissed",
}


def _non_negative_float(raw: str) -> float:
    try:
        value = float(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid number: {raw!r}") from exc
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("must be a finite number >= 0")
    return value


def _default_state_path() -> Path:
    ai_home = os.environ.get("AI_HOME", "").strip()
    if ai_home:
        return Path(ai_home).expanduser() / ".local" / "state" / "orca-item-watch.json"
    return REPO_ROOT / DEFAULT_STATE_REL


def _parse_timestamp(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        try:
            number = float(raw)
        except ValueError:
            text = raw[:-1] + "+00:00" if raw.endswith(("Z", "z")) else raw
            try:
                parsed = dt.datetime.fromisoformat(text)
            except ValueError:
                return None
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=dt.timezone.utc)
            return parsed.timestamp()
    else:
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    if number > 1e11:
        number /= 1000.0
    return number


def _iso_utc(ts: float | None, timespec: str = "seconds") -> str | None:
    if ts is None:
        return None
    return (
        dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc)
        .isoformat(timespec=timespec)
        .replace("+00:00", "Z")
    )


def _is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict, set)):
        return len(value) == 0
    return False


def _normalize_status(value: Any) -> str:
    return str(value or "").strip().lower().replace("-", "_")


def _is_open_item(item: dict[str, Any]) -> bool:
    return _normalize_status(item.get("status")) not in CLOSED_STATUSES


def _extract_was_home(item: dict[str, Any]) -> bool | None:
    for key in ("was_home", "wasHome"):
        if key in item and item[key] is not None:
            return bool(item[key])
    chat = item.get("chat")
    if isinstance(chat, dict):
        for key in ("was_home", "wasHome"):
            if key in chat and chat[key] is not None:
                return bool(chat[key])
        if "home" in chat and chat["home"] is not None:
            return bool(chat["home"])
    return None


def _item_uid(item: dict[str, Any], bot_name: str) -> str:
    for key in ("uid", "id"):
        value = item.get(key)
        if value is not None and str(value).strip():
            return str(value).strip()
    number = item.get("number")
    if number is not None:
        return f"{bot_name}:{number}"
    title = str(item.get("title") or "").strip()
    if title:
        return f"{bot_name}:{title}"
    return f"{bot_name}:unknown"


def _item_version(item: dict[str, Any]) -> int | str:
    value = item.get("version")
    if value is None:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return str(value)


def _item_activity_ts(item: dict[str, Any]) -> float | None:
    for key in ("lastActivityAt", "last_activity_at", "createdAt", "created_at"):
        parsed = _parse_timestamp(item.get(key))
        if parsed is not None:
            return parsed
    return None


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            ordered.append(value)
    return ordered


def _alert_key(uid: Any, version: Any, kind: Any) -> tuple[str, str, str]:
    return (str(uid), str(version), str(kind))


def _payload_error(payload: Any, fallback: str) -> str:
    if isinstance(payload, dict):
        for key in ("error", "message"):
            value = payload.get(key)
            if value:
                return f"{fallback}: {value}"
        result = payload.get("result")
        if isinstance(result, dict):
            for key in ("error", "message"):
                value = result.get(key)
                if value:
                    return f"{fallback}: {value}"
    return fallback


def _extract_bots(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        raw = payload
    elif isinstance(payload, dict):
        if payload.get("ok") is False:
            raise RuntimeError(_payload_error(payload, "orca bot list failed"))
        result = payload.get("result")
        if isinstance(result, dict) and isinstance(result.get("bots"), list):
            raw = result["bots"]
        elif isinstance(payload.get("bots"), list):
            raw = payload["bots"]
        else:
            raw = []
    else:
        raw = []
    bots: list[dict[str, Any]] = []
    for entry in raw:
        if isinstance(entry, str) and entry.strip():
            bots.append({"name": entry.strip(), "paused": False})
        elif isinstance(entry, dict) and entry.get("name"):
            bots.append(entry)
    return bots


def _extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [entry for entry in payload if isinstance(entry, dict)]
    if isinstance(payload, dict):
        if payload.get("ok") is False:
            raise RuntimeError(_payload_error(payload, "orca bot item list failed"))
        result = payload.get("result")
        if isinstance(result, dict) and isinstance(result.get("items"), list):
            return [entry for entry in result["items"] if isinstance(entry, dict)]
        if isinstance(payload.get("items"), list):
            return [entry for entry in payload["items"] if isinstance(entry, dict)]
    return []


def _select_bots(bots: list[dict[str, Any]], requested: list[str]) -> list[str]:
    if requested:
        return _dedupe([name.strip() for name in requested if name.strip()])
    return _dedupe(
        [
            str(bot["name"]).strip()
            for bot in bots
            if bot.get("name") and not bot.get("paused")
        ]
    )


def _split_command(raw: str) -> list[str]:
    stripped = raw.strip()
    if not stripped:
        return []
    expanded = Path(stripped).expanduser()
    if expanded.is_file() or expanded.is_dir():
        return [str(expanded)]
    try:
        parts = shlex.split(stripped, posix=os.name != "nt")
    except ValueError:
        return stripped.split()
    if os.name == "nt":
        return [
            part[1:-1]
            if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'"
            else part
            for part in parts
        ]
    return parts


def _run_orca_json(cmd_prefix: list[str], args: list[str]) -> Any:
    command = [*cmd_prefix, *args]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise RuntimeError(f"failed to run {' '.join(command)}: {exc}") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        message = f"command failed (exit {proc.returncode}): {' '.join(command)}"
        raise RuntimeError(f"{message}: {detail}" if detail else message)
    raw = proc.stdout.strip()
    if not raw:
        raise RuntimeError(f"empty JSON output from {' '.join(command)}")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid JSON from {' '.join(command)}: {exc}") from exc


def _fetch_live(
    orca_cmd: str, requested: list[str]
) -> tuple[list[str], dict[str, list[dict[str, Any]]], list[dict[str, str]], None]:
    cmd_prefix = _split_command(orca_cmd)
    if not cmd_prefix:
        raise RuntimeError("Orca command is empty")
    if len(cmd_prefix) == 1 and cmd_prefix[0].lower().endswith(".py"):
        cmd_prefix = [sys.executable, cmd_prefix[0]]
    bot_payload = _run_orca_json(cmd_prefix, ["bot", "list", "--json"])
    bots = _extract_bots(bot_payload)
    bot_names = _select_bots(bots, requested)
    items_by_bot: dict[str, list[dict[str, Any]]] = {}
    errors: list[dict[str, str]] = []
    for name in bot_names:
        try:
            payload = _run_orca_json(
                cmd_prefix, ["bot", "item", "list", "--bot", name, "--json"]
            )
            items_by_bot[name] = _extract_items(payload)
        except RuntimeError as exc:
            errors.append({"bot": name, "error": str(exc)})
    return bot_names, items_by_bot, errors, None


def _load_fixture(
    path: Path,
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]], float | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RuntimeError(f"cannot read --input-json {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"invalid JSON in --input-json {path}: {exc}") from exc

    now_override: float | None = None
    if isinstance(data, dict) and ("now" in data or "current_time" in data):
        raw_now = data.get("now", data.get("current_time"))
        now_override = _parse_timestamp(raw_now)
        if now_override is None:
            raise RuntimeError("fixture 'now' must be an epoch or ISO timestamp")

    if isinstance(data, dict):
        result = data.get("result")
        if isinstance(result, dict) and any(
            key in result
            for key in (
                "bots",
                "items",
                "item_lists",
                "items_by_bot",
                "itemsByBot",
                "bot_items",
            )
        ):
            merged = dict(data)
            merged.update(result)
            data = merged

    bots_raw: Any = None
    items_raw: Any = None
    if isinstance(data, list):
        items_raw = data
    elif isinstance(data, dict):
        if "bot_list" in data:
            bots_raw = data["bot_list"]
        elif "bots" in data:
            bots_raw = data["bots"]
        for key in ("items", "item_lists", "items_by_bot", "itemsByBot", "bot_items"):
            if key in data:
                items_raw = data[key]
                break

    bots = _extract_bots(bots_raw) if bots_raw is not None else []
    if items_raw is None:
        nested = {
            str(bot["name"]): bot["items"]
            for bot in bots
            if bot.get("name") and isinstance(bot.get("items"), list)
        }
        if nested:
            items_raw = nested
    if bots_raw is None and items_raw is None:
        raise RuntimeError("fixture must contain 'bots' and/or 'items'")

    mapping: dict[str, list[dict[str, Any]]] = {}
    flat_items: list[dict[str, Any]] = []
    if isinstance(items_raw, dict):
        for bot_name, raw_value in items_raw.items():
            try:
                mapping[str(bot_name)] = _extract_items(raw_value)
            except RuntimeError:
                mapping[str(bot_name)] = []
    elif isinstance(items_raw, list):
        for entry in items_raw:
            if not isinstance(entry, dict):
                continue
            bot_name = entry.get("bot") or entry.get("bot_name") or entry.get("botName")
            if bot_name is not None:
                mapping.setdefault(str(bot_name), []).append(entry)
            else:
                flat_items.append(entry)
    elif items_raw is not None:
        raise RuntimeError("fixture 'items' must be a list or object")

    if flat_items:
        known_names = [str(bot["name"]) for bot in bots if bot.get("name")]
        if len(known_names) == 1:
            mapping.setdefault(known_names[0], []).extend(flat_items)
        elif len(mapping) == 1:
            only = next(iter(mapping))
            mapping[only].extend(flat_items)
        else:
            raise RuntimeError("ungrouped fixture items need a 'bot' field")
    if not bots and mapping:
        bots = [{"name": name, "paused": False} for name in mapping]
    return bots, mapping, now_override


def _fetch_fixture(
    path: Path, requested: list[str]
) -> tuple[list[str], dict[str, list[dict[str, Any]]], list[dict[str, str]], float | None]:
    bots, mapping, now_override = _load_fixture(path)
    bot_names = _select_bots(bots, requested)
    items_by_bot = {name: mapping.get(name, []) for name in bot_names}
    return bot_names, items_by_bot, [], now_override


def _load_state(path: Path) -> tuple[dict[str, Any], str | None]:
    if not path.is_file():
        return {}, None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        return {}, f"cannot read state {path}: {exc}"
    except json.JSONDecodeError as exc:
        return {}, f"ignoring malformed state {path}: {exc}"
    if not isinstance(data, dict):
        return {}, f"ignoring non-object state {path}"
    return data, None


def _extract_seen(state: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = state.get("seen_items")
    seen: dict[str, dict[str, Any]] = {}
    if isinstance(raw, dict):
        for key, value in raw.items():
            uid = str(value.get("uid") or key) if isinstance(value, dict) else str(key)
            record = dict(value) if isinstance(value, dict) else {}
            record.setdefault("uid", uid)
            seen[uid] = record
    elif isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict):
                uid = str(entry.get("uid") or entry.get("id") or "")
                if uid:
                    record = dict(entry)
                    record.setdefault("uid", uid)
                    seen[uid] = record
            elif entry is not None:
                seen[str(entry)] = {"uid": str(entry)}
    return seen


def _extract_alerts(state: dict[str, Any]) -> list[dict[str, Any]]:
    raw = state.get("alerts")
    if raw is None:
        raw = state.get("alerted") or state.get("triggered_alerts") or []
    records: list[dict[str, Any]] = []
    if isinstance(raw, dict):
        for key, value in raw.items():
            if isinstance(value, dict):
                record = dict(value)
                records.append(record)
            elif value is not None:
                parts = str(key).split("|")
                if len(parts) == 3:
                    records.append(
                        {
                            "uid": parts[0],
                            "version": parts[1],
                            "kind": parts[2],
                            "alerted_at": value,
                        }
                    )
    elif isinstance(raw, list):
        for value in raw:
            if isinstance(value, dict):
                records.append(dict(value))
    return records


def _has_seen_baseline(state: dict[str, Any]) -> bool:
    return isinstance(state.get("seen_items"), (dict, list))


def _is_recent_alert(
    records: list[dict[str, Any]],
    uid: str,
    version: int | str,
    kind: str,
    now: float,
    repeat_hours: float,
) -> bool:
    target = _alert_key(uid, version, kind)
    latest: float | None = None
    for record in records:
        if _alert_key(record.get("uid"), record.get("version"), record.get("kind")) != target:
            continue
        ts = _parse_timestamp(record.get("alerted_at"))
        if ts is not None and (latest is None or ts > latest):
            latest = ts
    if latest is None:
        return False
    return (now - latest) < repeat_hours * 3600.0


def _seen_record(
    bot_name: str,
    item: dict[str, Any],
    uid: str,
    version: int | str,
    was_home: bool | None,
    last_ts: float | None,
    now_iso: str,
) -> dict[str, Any]:
    return {
        "uid": uid,
        "bot": bot_name,
        "version": version,
        "status": _normalize_status(item.get("status")),
        "number": item.get("number"),
        "title": item.get("title") or "",
        "was_home": was_home,
        "last_activity_at": _iso_utc(last_ts),
        "last_seen_at": now_iso,
    }


def _make_alert(
    kind: str,
    bot_name: str,
    item: dict[str, Any],
    uid: str,
    version: int | str,
    was_home: bool | None,
    idle_hours: float | None,
    last_ts: float | None,
    now_iso: str,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "bot": bot_name,
        "uid": uid,
        "version": version,
        "number": item.get("number"),
        "title": item.get("title") or "",
        "status": _normalize_status(item.get("status")),
        "was_home": was_home,
        "idle_hours": round(idle_hours, 2) if idle_hours is not None else None,
        "last_activity_at": _iso_utc(last_ts),
        "alerted_at": now_iso,
    }


def _alert_sort_key(alert: dict[str, Any]) -> tuple[Any, ...]:
    kind = str(alert.get("kind") or "")
    rank = KIND_ORDER.index(kind) if kind in KIND_ORDER else len(KIND_ORDER)
    number = alert.get("number")
    try:
        number_key: tuple[int, Any] = (0, int(number))
    except (TypeError, ValueError):
        number_key = (1, str(number or ""))
    return (
        str(alert.get("bot") or ""),
        number_key,
        rank,
        str(alert.get("uid") or ""),
    )


def _scan(
    bot_names: list[str],
    items_by_bot: dict[str, list[dict[str, Any]]],
    prev_seen: dict[str, dict[str, Any]],
    prev_alerts: list[dict[str, Any]],
    has_baseline: bool,
    init_mode: bool,
    now: float,
    now_iso: str,
    orphan_hours: float,
    stale_hours: float,
    repeat_hours: float,
) -> tuple[
    list[dict[str, Any]],
    int,
    dict[str, dict[str, Any]],
    dict[str, set[str]],
    int,
]:
    alerts: list[dict[str, Any]] = []
    fired_keys: set[tuple[str, str, str]] = set()
    suppressed = 0
    current_open: dict[str, dict[str, Any]] = {}
    open_uids_by_bot: dict[str, set[str]] = {name: set() for name in bot_names}
    total_open = 0

    for bot_name in bot_names:
        for item in items_by_bot.get(bot_name, []):
            if not isinstance(item, dict) or not _is_open_item(item):
                continue
            total_open += 1
            uid = _item_uid(item, bot_name)
            version = _item_version(item)
            status = _normalize_status(item.get("status"))
            was_home = _extract_was_home(item)
            last_ts = _item_activity_ts(item)
            idle_hours = (now - last_ts) / 3600.0 if last_ts is not None else None

            current_open[uid] = _seen_record(
                bot_name,
                item,
                uid,
                version,
                was_home,
                last_ts,
                now_iso,
            )
            open_uids_by_bot[bot_name].add(uid)

            candidates: list[str] = []
            if not init_mode and has_baseline and uid not in prev_seen:
                candidates.append("new_item")
            if (
                status == "in_progress"
                and _is_empty(item.get("links"))
                and _is_empty(item.get("wait"))
                and idle_hours is not None
                and idle_hours >= orphan_hours
            ):
                candidates.append("orphan_in_progress")
            if status == "waiting" and _is_empty(item.get("wait")):
                candidates.append("waiting_without_wakeup")
            if idle_hours is not None and idle_hours >= stale_hours:
                candidates.append("stale_open")

            for kind in candidates:
                key = _alert_key(uid, version, kind)
                if key in fired_keys:
                    continue
                if _is_recent_alert(
                    prev_alerts, uid, version, kind, now, repeat_hours
                ):
                    suppressed += 1
                    continue
                fired_keys.add(key)
                alerts.append(
                    _make_alert(
                        kind,
                        bot_name,
                        item,
                        uid,
                        version,
                        was_home,
                        idle_hours,
                        last_ts,
                        now_iso,
                    )
                )

    alerts.sort(key=_alert_sort_key)
    return alerts, suppressed, current_open, open_uids_by_bot, total_open


def _build_state(
    prev_seen: dict[str, dict[str, Any]],
    prev_alerts: list[dict[str, Any]],
    bot_names: list[str],
    current_open: dict[str, dict[str, Any]],
    open_uids_by_bot: dict[str, set[str]],
    fired_alerts: list[dict[str, Any]],
    bot_errors: list[dict[str, str]],
    requested_bots: list[str],
    now_iso: str,
) -> dict[str, Any]:
    scanned_set = set(bot_names)
    all_open_uids = set(current_open.keys())
    can_prune_untagged = not requested_bots and not bot_errors

    new_seen: dict[str, dict[str, Any]] = {}
    for uid, record in prev_seen.items():
        record_bot = record.get("bot")
        if record_bot in scanned_set:
            if uid not in open_uids_by_bot.get(str(record_bot), set()):
                continue
        elif record_bot is None and can_prune_untagged and uid not in all_open_uids:
            continue
        new_seen[uid] = record
    for uid, record in current_open.items():
        new_seen[uid] = record

    alerts_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for record in prev_alerts:
        uid = record.get("uid")
        if uid is None:
            continue
        uid_text = str(uid)
        record_bot = record.get("bot")
        if record_bot in scanned_set:
            if uid_text not in open_uids_by_bot.get(str(record_bot), set()):
                continue
        elif record_bot is None and can_prune_untagged and uid_text not in all_open_uids:
            continue
        key = _alert_key(uid, record.get("version"), record.get("kind"))
        existing = alerts_by_key.get(key)
        if existing is None:
            alerts_by_key[key] = record
            continue
        old_ts = _parse_timestamp(existing.get("alerted_at"))
        new_ts = _parse_timestamp(record.get("alerted_at"))
        if new_ts is not None and (old_ts is None or new_ts >= old_ts):
            alerts_by_key[key] = record

    for alert in fired_alerts:
        key = _alert_key(alert.get("uid"), alert.get("version"), alert.get("kind"))
        alerts_by_key[key] = {
            "uid": alert.get("uid"),
            "version": alert.get("version"),
            "kind": alert.get("kind"),
            "alerted_at": alert.get("alerted_at"),
            "bot": alert.get("bot"),
        }

    alerts = sorted(
        alerts_by_key.values(),
        key=lambda record: (
            str(record.get("bot") or ""),
            str(record.get("uid") or ""),
            str(record.get("kind") or ""),
            str(record.get("alerted_at") or ""),
        ),
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "updated_at": now_iso,
        "seen_items": new_seen,
        "alerts": alerts,
    }


def _write_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _print_human(report: dict[str, Any]) -> None:
    print(
        f"Scanned {len(report['scanned_bots'])} bot(s), "
        f"{report['items_scanned']} open item(s): "
        f"{report['alerts_count']} alert(s), "
        f"{report['suppressed_count']} suppressed."
    )
    for alert in report["alerts"]:
        side_chat = " [Side Chat]" if alert.get("kind") == "new_item" and alert.get("was_home") is False else ""
        idle = alert.get("idle_hours")
        idle_text = f", idle={idle}h" if idle is not None else ""
        title = alert.get("title") or ""
        print(
            f"- [{alert['kind']}] {alert['bot']} #{alert.get('number')} "
            f"{title}{side_chat}{idle_text}".rstrip()
        )
    for error in report["bot_errors"]:
        print(f"! bot error: {error.get('bot')}: {error.get('error')}")
    if report["state"].get("written"):
        print(f"State written: {report['state']['path']}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only conditional patrol for open Orca Bot Items. "
            "Calls only `orca bot list --json` and "
            "`orca bot item list --bot <name> --json`."
        ),
        epilog=(
            "Offline fixture format: a JSON object with `bots` (optional), "
            "`items` (object keyed by bot name, or a list of items with a "
            "`bot` field), and optional `now` (epoch ms/s or ISO string). "
            "Precheck exits 0 when at least one alert fires and 1 when none "
            "fires; precheck does not write the state file unless "
            "`--commit-state` or `--init` is also passed."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--state",
        default=None,
        help=(
            "Dedup state JSON path (default: $AI_HOME/.local/state/"
            "orca-item-watch.json, or <repo>/.local/state/orca-item-watch.json)."
        ),
    )
    parser.add_argument(
        "--bot",
        action="append",
        default=[],
        help="Check only the named Bot (repeatable; default: all unpaused Bots).",
    )
    parser.add_argument(
        "--orphan-hours",
        type=_non_negative_float,
        default=2.0,
        help="Idle hours before an unlinked, unwaited in_progress Item alerts (default: 2.0).",
    )
    parser.add_argument(
        "--stale-hours",
        type=_non_negative_float,
        default=24.0,
        help="Idle hours before any open Item alerts stale_open (default: 24.0).",
    )
    parser.add_argument(
        "--repeat-hours",
        type=_non_negative_float,
        default=24.0,
        help="Hours before the same (uid, version, kind) alert may fire again (default: 24.0).",
    )
    parser.add_argument(
        "--precheck",
        action="store_true",
        help="Automation precheck mode: compact JSON + exit 0 on alerts, exit 1 on no alerts.",
    )
    parser.add_argument(
        "--commit-state",
        action="store_true",
        help="Persist seen open Items and triggered alerts to the state file.",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Seed seen_items baseline from current open Items without new_item alerts; still reports anomalies.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the full structured JSON report.",
    )
    parser.add_argument(
        "--input-json",
        default=None,
        help="Offline fixture JSON input; bypasses real Orca CLI calls.",
    )
    parser.add_argument(
        "--orca-cmd",
        default=None,
        help="Orca CLI command or path (default: $ORCA_CLI_COMMAND or `orca`).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    state_path = Path(args.state).expanduser() if args.state else _default_state_path()
    orca_cmd = (
        args.orca_cmd
        if args.orca_cmd is not None
        else os.environ.get("ORCA_CLI_COMMAND", "orca")
    )
    orca_cmd = (orca_cmd or "").strip()
    if not args.input_json and not orca_cmd:
        print(
            "error: Orca command is empty; pass --orca-cmd or set ORCA_CLI_COMMAND",
            file=sys.stderr,
        )
        return 2

    try:
        if args.input_json:
            bot_names, items_by_bot, errors, now_override = _fetch_fixture(
                Path(args.input_json).expanduser(), args.bot
            )
        else:
            bot_names, items_by_bot, errors, now_override = _fetch_live(
                orca_cmd, args.bot
            )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    now = now_override if now_override is not None else time.time()
    now_iso = _iso_utc(now, timespec="milliseconds") or ""
    state, state_warning = _load_state(state_path)
    if state_warning:
        print(f"warning: {state_warning}", file=sys.stderr)
    prev_seen = _extract_seen(state)
    prev_alerts = _extract_alerts(state)
    has_baseline = _has_seen_baseline(state)

    alerts, suppressed, current_open, open_uids_by_bot, total_open = _scan(
        bot_names,
        items_by_bot,
        prev_seen,
        prev_alerts,
        has_baseline,
        args.init,
        now,
        now_iso,
        args.orphan_hours,
        args.stale_hours,
        args.repeat_hours,
    )

    write_state = bool(args.commit_state or args.init)
    written = False
    write_error: str | None = None
    if write_state:
        new_state = _build_state(
            prev_seen,
            prev_alerts,
            bot_names,
            current_open,
            open_uids_by_bot,
            alerts,
            errors,
            args.bot,
            now_iso,
        )
        try:
            _write_state(state_path, new_state)
            written = True
        except OSError as exc:
            write_error = f"cannot write state {state_path}: {exc}"
            print(f"error: {write_error}", file=sys.stderr)

    report: dict[str, Any] = {
        "generated_at": now_iso,
        "mode": "init" if args.init else ("precheck" if args.precheck else "scan"),
        "scanned_bots": bot_names,
        "bot_errors": errors,
        "items_scanned": total_open,
        "alerts_count": len(alerts),
        "alerts": alerts,
        "suppressed_count": suppressed,
        "state": {
            "path": str(state_path),
            "exists": state_path.is_file(),
            "baseline": bool(has_baseline or args.init),
            "written": written,
        },
    }
    if state_warning:
        report["state"]["warning"] = state_warning
    if write_error:
        report["state"]["error"] = write_error

    if args.precheck:
        if alerts:
            summary = {
                "count": len(alerts),
                "alerts": alerts,
                "scanned_bots": bot_names,
                "errors": errors,
                "generated_at": now_iso,
            }
            print(json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
            return 2 if write_error else 0
        if errors or write_error:
            for error in errors:
                print(
                    f"error: bot {error.get('bot')}: {error.get('error')}",
                    file=sys.stderr,
                )
            return 2
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        _print_human(report)
    if write_error or errors:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
