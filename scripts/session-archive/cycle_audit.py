#!/usr/bin/env python3
"""周期归档台账、去重盘点与手动归档标准化工具。

支撑 sops/session-archive.md 的周期分析闭环：
  1. record-cycle / list-cycles: 在 state/cycles.json 登记具名归档周期，区分
     正式周期归档（periodic）、首次全量（initial）、新源历史回溯（backfill）
     与脚本调试/迁移重跑（maintenance）。正式 periodic 关账须经人工确认并显式
     传入 --confirm-close；日常增量刷新禁止运行 record-cycle。
  2. audit: 按周期日期窗口盘点归档，拆分「周期内新增」与「跨周期回溯」，
     识别自动化噪声存根、Gemini 分叉共享前缀与 _No content_ 空回复。
  3. normalize-manual: 将手动导出的 Markdown / 含图 .zip 会话标准化为带最小
     YAML frontmatter 的可检索 Markdown，写入 archive/manual-chats/。

配置解析优先级（从高到低）：
  CLI 参数 -> 环境变量 -> machine.yaml -> 默认值（<ai_home>/.local/session-archive/...）
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import registry as reg  # noqa: E402

SKIP_TOP_DIRS = {"archive-pc-to20261220", "analysis-pc-to20261220"}
RAW_MANUAL_DIRS = {"gemini"}
SNAPSHOT_SKIP_DIRS = SKIP_TOP_DIRS | {"raw-manual"} | RAW_MANUAL_DIRS
NAME_DATE_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})_")
CYCLE_KINDS = ("periodic", "initial", "backfill", "maintenance")
TURN_SPLIT_RE = re.compile(r"(?=^## Turn \d+)", re.M)
USER_BLOCK_RE = re.compile(r"### 👤 用户\s*(.*?)(?=### 🤖 助手|$)", re.S)
ASSISTANT_BLOCK_RE = re.compile(r"### 🤖 助手\s*(.*)$", re.S)


def _load_defaults(config_arg: str | None) -> tuple[Path, Path]:
    cfg_path = reg.find_machine_config(config_arg)
    machine = reg.parse_simple_yaml(cfg_path) if cfg_path else {"roots": {}}
    roots = machine.get("roots") or {}
    home_map = {"HOME": str(Path.home())}
    ai_home = reg.expand_path(roots.get("ai_home") or str(REPO_ROOT), home_map)
    local_root = ai_home / ".local"
    archive = reg.expand_path(
        roots.get("session_archive_dir") or str(local_root / "session-archive" / "archive"),
        home_map,
    )
    state = reg.expand_path(
        roots.get("session_archive_state_dir") or str(local_root / "session-archive" / "state"),
        home_map,
    )
    return archive, state


def _parse_frontmatter(text: str) -> dict[str, str]:
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        return {}
    out: dict[str, str] = {}
    closed = False
    for lineno, raw_line in enumerate(io.StringIO(text), 1):
        if lineno == 1:
            continue
        line = raw_line.rstrip("\r\n")
        if line.strip() == "---":
            closed = True
            break
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip("\"'")
    return out if closed else {}


def _read_manual_markdown(path: Path) -> tuple[str, list[str]]:
    if path.suffix.lower() == ".md":
        return path.read_text(encoding="utf-8", errors="replace"), []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            mds = [n for n in names if n.lower().endswith(".md")]
            text = zf.read(mds[0]).decode("utf-8", errors="replace") if mds else ""
            assets = [n for n in names if not n.lower().endswith(".md") and not n.endswith("/")]
            return text, assets
    return "", []


def _analyze_manual_turns(text: str) -> tuple[int, int, list[str]]:
    turns = [t for t in TURN_SPLIT_RE.split(text) if t.startswith("## Turn ")]
    empty_assistant = 0
    user_heads: list[str] = []
    for turn in turns:
        um = USER_BLOCK_RE.search(turn)
        am = ASSISTANT_BLOCK_RE.search(turn)
        u_txt = re.sub(r"\s+", " ", um.group(1)).strip() if um else ""
        u_clean = re.sub(r"\*\[This turn includes uploaded images\]\*", "", u_txt)
        u_clean = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", u_clean).strip()
        a_txt = am.group(1).strip() if am else ""
        if a_txt.strip() in {"", "_No content_", "*_No content_*"} or len(a_txt.strip()) < 5:
            empty_assistant += 1
        user_heads.append(u_clean[:60])
    return len(turns), empty_assistant, user_heads


def _slugify(name: str) -> str:
    stem = re.sub(r"\s*\(\d+\)\s*$", "", name).strip()
    stem = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", stem)
    return stem.strip("_") or "session"


def _source_counts(archive_dir: Path) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {}
    if not archive_dir.is_dir():
        return counts
    for sub in sorted(archive_dir.iterdir()):
        if not sub.is_dir() or sub.name in SNAPSHOT_SKIP_DIRS or sub.name.startswith("."):
            continue
        files = 0
        msgs = 0
        for md in sub.rglob("*.md"):
            if md.name.startswith(".") or md.name == "README.md":
                continue
            files += 1
            fm = _parse_frontmatter(md.read_text(encoding="utf-8", errors="replace")[:1000])
            mc = fm.get("message_count", "0")
            if mc.isdigit():
                msgs += int(mc)
        counts[sub.name] = {"files": files, "messages": msgs}
    return counts


def _parse_iso_timestamp(value: str) -> float | None:
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


def _latest_cycle_baseline(state_dir: Path) -> tuple[str, str, str]:
    ledger_path = state_dir / "cycles.json"
    if not ledger_path.is_file():
        return "", "", ""
    try:
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "", "", ""

    def pick(kind: str) -> tuple[str, str, str]:
        candidates: list[tuple[float, str, str, str]] = []
        for entry in data.get("cycles", []):
            if entry.get("kind") != kind:
                continue
            for field in ("closed_at", "captured_at"):
                raw = entry.get(field, "")
                ts_val = _parse_iso_timestamp(raw)
                if ts_val is not None:
                    candidates.append((ts_val, entry.get("cycle_id", ""), raw, field))
                    break
        if not candidates:
            return "", "", ""
        _, cycle_id, ts, field = max(candidates, key=lambda item: item[0])
        return cycle_id, ts, field

    cycle_id, ts, field = pick("periodic")
    if not cycle_id:
        cycle_id, ts, field = pick("initial")
    return cycle_id, ts, field


def _cmd_record_cycle(args: argparse.Namespace, archive_dir: Path, state_dir: Path) -> int:
    if args.kind == "periodic" and not args.confirm_close and not args.dry_run:
        print(
            "error: 正式周期（periodic）关账必须经人工确认并显式传入 --confirm-close；"
            "日常增量刷新禁止运行 record-cycle",
            file=sys.stderr,
        )
        return 2

    ledger_path = state_dir / "cycles.json"
    if ledger_path.is_file():
        data = json.loads(ledger_path.read_text(encoding="utf-8"))
    else:
        data = {"schema_version": 1, "cycles": []}

    now_iso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    entry = {
        "cycle_id": args.cycle_id,
        "kind": args.kind,
        "captured_at": args.captured_at or now_iso,
        "closed_at": args.closed_at or now_iso,
        "period_start": args.period_start or "",
        "period_end": args.period_end or "",
        "note": args.note or "",
        "sources_snapshot": _source_counts(archive_dir) if args.snapshot_counts else {},
    }

    cycles = [c for c in data.get("cycles", []) if c.get("cycle_id") != args.cycle_id]
    cycles.append(entry)
    cycles.sort(key=lambda c: c.get("closed_at") or c.get("captured_at", ""))
    data["cycles"] = cycles

    if args.dry_run:
        print(json.dumps(entry, ensure_ascii=False, indent=2))
        return 0

    state_dir.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded cycle '{args.cycle_id}' ({args.kind}) -> {ledger_path}")
    return 0


def _cmd_list_cycles(args: argparse.Namespace, state_dir: Path) -> int:
    ledger_path = state_dir / "cycles.json"
    if not ledger_path.is_file():
        print(f"No cycles ledger found at {ledger_path}")
        return 0
    data = json.loads(ledger_path.read_text(encoding="utf-8"))
    cycles = data.get("cycles", [])
    if args.kind:
        cycles = [c for c in cycles if c.get("kind") == args.kind]
    if args.json:
        print(json.dumps(cycles, ensure_ascii=False, indent=2))
        return 0
    for c in cycles:
        period = f"{c.get('period_start', '')}..{c.get('period_end', '')}".strip(".")
        print(f"- {c['cycle_id']} | {c['kind']:11s} | captured={c['captured_at']} | period={period or '-'} | {c.get('note', '')}")
    return 0


def _cmd_audit(args: argparse.Namespace, archive_dir: Path, state_dir: Path) -> int:
    mtime_cutoff = 0.0
    baseline_cycle_id = ""
    baseline_timestamp = ""
    baseline_field = ""
    if args.mtime_after:
        parsed = _parse_iso_timestamp(args.mtime_after)
        if parsed is None:
            print(f"error: 无效的 --mtime-after ISO 时间: {args.mtime_after}", file=sys.stderr)
            return 2
        mtime_cutoff = parsed
    elif args.since_last_cycle:
        baseline_cycle_id, baseline_timestamp, baseline_field = _latest_cycle_baseline(state_dir)
        if baseline_timestamp:
            parsed = _parse_iso_timestamp(baseline_timestamp)
            if parsed is not None:
                mtime_cutoff = parsed

    if not archive_dir.is_dir():
        print(f"error: 归档目录不存在: {archive_dir}", file=sys.stderr)
        return 2

    in_period: list[dict[str, object]] = []
    backfill: list[dict[str, object]] = []
    noise: list[dict[str, object]] = []
    unnormalized: list[dict[str, object]] = []

    for sub in sorted(archive_dir.iterdir()):
        if not sub.is_dir() or sub.name in SKIP_TOP_DIRS or sub.name.startswith("."):
            continue
        if args.sources and sub.name not in args.sources:
            continue
        in_raw_dir = sub.name in RAW_MANUAL_DIRS
        for path in sorted(sub.rglob("*")):
            if not path.is_file():
                continue
            if path.name.startswith(".") or path.name == "README.md":
                continue
            suffix = path.suffix.lower()
            if suffix not in {".md", ".zip"}:
                continue
            st = path.stat()
            if mtime_cutoff and st.st_mtime <= mtime_cutoff:
                continue
            rel_path = path.relative_to(archive_dir).as_posix()
            if suffix == ".zip":
                rec = {
                    "source": sub.name,
                    "path": rel_path,
                    "date": "",
                    "messages": 0,
                    "reason": "raw_manual_dir" if in_raw_dir else "unnormalized_zip",
                }
                unnormalized.append(rec)
                continue

            text = path.read_text(encoding="utf-8", errors="replace")
            fm = _parse_frontmatter(text)
            msg_cnt = int(fm["message_count"]) if fm.get("message_count", "").isdigit() else 0
            date_str = fm.get("date", "")
            if not date_str:
                m = NAME_DATE_RE.match(path.name)
                if m:
                    date_str = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

            if in_raw_dir or not date_str:
                reasons: list[str] = []
                if in_raw_dir:
                    reasons.append("raw_manual_dir")
                if not date_str:
                    reasons.append("missing_date")
                unnormalized.append({
                    "source": sub.name,
                    "path": rel_path,
                    "date": date_str,
                    "messages": msg_cnt,
                    "reason": "+".join(reasons),
                })
                continue

            rec = {
                "source": sub.name,
                "path": rel_path,
                "date": date_str,
                "messages": msg_cnt,
            }

            is_noise = (
                (sub.name == "hermes" and ("info_daily" in path.name or "Subagent_" in path.name))
                or (sub.name in {"antigravity", "dsh"} and msg_cnt <= 1)
            )
            if is_noise:
                noise.append(rec)
            elif args.since and date_str < args.since:
                if mtime_cutoff:
                    rec["reason"] = "modified_after_watermark; historical backfill or old-thread continuation"
                    backfill.append(rec)
                else:
                    continue
            elif args.until and date_str > args.until:
                continue
            else:
                in_period.append(rec)

    summary = {
        "window": {
            "since": args.since or "",
            "until": args.until or "",
            "mtime_after": args.mtime_after or "",
            "since_last_cycle": bool(args.since_last_cycle),
            "baseline_cycle_id": baseline_cycle_id,
            "baseline_timestamp": baseline_timestamp,
            "baseline_field": baseline_field,
        },
        "in_period": {"files": len(in_period), "messages": sum(int(r["messages"]) for r in in_period)},
        "backfill": {"files": len(backfill), "messages": sum(int(r["messages"]) for r in backfill)},
        "noise": {"files": len(noise), "messages": sum(int(r["messages"]) for r in noise)},
        "unnormalized": {
            "files": len(unnormalized),
            "messages": sum(int(r["messages"]) for r in unnormalized),
            "missing_date_files": sum(1 for r in unnormalized if "missing_date" in str(r.get("reason", ""))),
        },
        "backfill_items": backfill,
        "unnormalized_items": unnormalized,
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    print(f"Window: {args.since or '*'} .. {args.until or '*'} (mtime_after={args.mtime_after or 'none'})")
    if args.since_last_cycle:
        if baseline_cycle_id:
            print(f"  Cycle baseline: {baseline_cycle_id} @ {baseline_timestamp} ({baseline_field})")
        else:
            print("  Cycle baseline: none found in state/cycles.json (no periodic/initial cycle)")
    print(f"  In-period : {summary['in_period']['files']} files, {summary['in_period']['messages']} msgs")
    print(f"  Backfill  : {summary['backfill']['files']} files, {summary['backfill']['messages']} msgs")
    print(f"  Noise/stub: {summary['noise']['files']} files, {summary['noise']['messages']} msgs")
    print(
        f"  Unnormalized: {summary['unnormalized']['files']} files, "
        f"{summary['unnormalized']['messages']} msgs "
        f"(missing_date={summary['unnormalized']['missing_date_files']})"
    )
    if backfill:
        print("  Backfill breakdown:")
        for item in backfill:
            print(f"    - [{item['source']}] {item['path']} (date={item['date']}, msgs={item['messages']})")
    if unnormalized:
        print("  Unnormalized warnings:")
        for item in unnormalized:
            print(
                f"    - [{item['source']}] {item['path']} "
                f"(reason={item.get('reason', '')}, msgs={item['messages']})"
            )
    return 0


def _move_raw_file(src: Path, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    if dest.exists() and dest.resolve() != src.resolve():
        stem, suffix = src.stem, src.suffix
        idx = 1
        while dest.exists():
            dest = dest_dir / f"{stem}_{idx}{suffix}"
            idx += 1
    shutil.move(str(src), str(dest))
    return dest


def _cmd_normalize_manual(args: argparse.Namespace, archive_dir: Path) -> int:
    input_path = Path(args.input_dir).expanduser().resolve()
    if input_path.is_file():
        if input_path.name.startswith(".") or input_path.suffix.lower() not in {".md", ".zip"}:
            print(f"error: 输入文件不是 .md / .zip: {input_path}", file=sys.stderr)
            return 2
        files = [input_path]
    elif input_path.is_dir():
        files = sorted(
            p for p in input_path.iterdir()
            if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in {".md", ".zip"}
        )
    else:
        print(f"error: 输入路径不存在: {input_path}", file=sys.stderr)
        return 2

    out_dir = Path(args.output_dir).expanduser() if args.output_dir else (archive_dir / "manual-chats" / args.batch_name)
    move_dest = Path(args.move_raw_to).expanduser().resolve() if args.move_raw_to else None

    parsed: list[tuple[Path, str, list[str], int, int, list[str]]] = []
    for f in files:
        text, assets = _read_manual_markdown(f)
        turns, empty_cnt, user_heads = _analyze_manual_turns(text)
        parsed.append((f, text, assets, turns, empty_cnt, user_heads))

    # Detect fork prefix overlaps across files in the batch
    overlaps: list[str] = []
    for i in range(len(parsed)):
        for j in range(i + 1, len(parsed)):
            h1, h2 = parsed[i][5], parsed[j][5]
            shared = 0
            for a, b in zip(h1, h2):
                if a[:35] and a[:35] == b[:35]:
                    shared += 1
                else:
                    break
            if shared > 0:
                overlaps.append(f"{parsed[i][0].name} <-> {parsed[j][0].name} ({shared} shared turn(s))")

    date_prefix = args.date.replace("-", "")
    used_names: dict[str, int] = {}
    written = 0
    total_empty = 0

    for f, text, assets, turns, empty_cnt, user_heads in parsed:
        total_empty += empty_cnt
        slug = _slugify(f.stem)
        count = used_names.get(slug, 0) + 1
        used_names[slug] = count
        suffix = f"_{count}" if count > 1 else ""
        out_name = f"{date_prefix}_{slug}{suffix}.md"
        out_path = out_dir / out_name

        # Check if already has frontmatter
        if text.startswith("---\n"):
            body = text
        elif turns == 0:
            fm_lines = [
                "---",
                f'source: "{args.source_label}"',
                f'title: "{f.stem}"',
                f'date: "{args.date}"',
                "doc_kind: note",
                f'origin_file: "{f.name}"',
            ]
            if assets:
                fm_lines.append(f"bundled_assets: {len(assets)}")
            fm_lines.append("---\n\n")
            body = "\n".join(fm_lines) + text
        else:
            msg_count = max(turns * 2 - empty_cnt, 0)
            fm_lines = [
                "---",
                f'source: "{args.source_label}"',
                f'title: "{f.stem}"',
                f'date: "{args.date}"',
                f"turn_count: {turns}",
                f"message_count: {msg_count}",
                f"empty_assistant_turns: {empty_cnt}",
                f'origin_file: "{f.name}"',
            ]
            if assets:
                fm_lines.append(f"bundled_assets: {len(assets)}")
            fm_lines.append("---\n\n")
            body = "\n".join(fm_lines) + text

        if args.dry_run:
            print(f"[dry-run] {f.name} -> {out_name} (turns={turns}, empty={empty_cnt}, assets={len(assets)})")
        else:
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path.write_text(body, encoding="utf-8")
            written += 1

    moved = 0
    if not args.dry_run and move_dest:
        for f, *_ in parsed:
            if f.is_file():
                _move_raw_file(f, move_dest)
                moved += 1

    print(f"Summary: {len(parsed)} input(s), empty_assistant_turns={total_empty}, fork_overlaps={len(overlaps)}")
    for ov in overlaps:
        print(f"  overlap: {ov}")
    if not args.dry_run:
        print(f"Written {written} normalized file(s) -> {out_dir}")
        if move_dest:
            print(f"Moved {moved} raw file(s) -> {move_dest}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="会话归档周期台账、去重盘点与手动归档标准化工具。")
    parser.add_argument("--config", default=None, help="显式指定 machine.yaml 路径")
    parser.add_argument("--archive", "--archive-dir", dest="archive", default=None, help="私有归档目录")
    parser.add_argument("--state-dir", default=None, help="私有状态目录")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_path_args(sub_parser: argparse.ArgumentParser) -> None:
        sub_parser.add_argument("--archive", "--archive-dir", dest="archive", default=argparse.SUPPRESS, help="私有归档目录")
        sub_parser.add_argument("--state-dir", default=argparse.SUPPRESS, help="私有状态目录")

    p_rec = sub.add_parser("record-cycle", help="登记一次具名归档周期快照到 state/cycles.json")
    add_path_args(p_rec)
    p_rec.add_argument("cycle_id", help="周期标识（如 2026-12-28）")
    p_rec.add_argument("--kind", choices=CYCLE_KINDS, default="periodic", help="批次类型")
    p_rec.add_argument("--captured-at", default=None, help="抓取时间 ISO 字符串")
    p_rec.add_argument("--closed-at", default=None, help="周期收尾落账时间 ISO 字符串（默认当前本地时间）")
    p_rec.add_argument("--period-start", default="", help="周期起始日期 YYYY-MM-DD")
    p_rec.add_argument("--period-end", default="", help="周期结束日期 YYYY-MM-DD")
    p_rec.add_argument("--note", default="", help="批次说明")
    p_rec.add_argument("--snapshot-counts", action="store_true", help="同时快照各源当前文件与消息数")
    p_rec.add_argument("--dry-run", action="store_true", help="仅预览不落盘")
    p_rec.add_argument(
        "--confirm-close",
        action="store_true",
        help="确认关闭正式周期；仅在人类明确要求关账时传入",
    )

    p_list = sub.add_parser("list-cycles", help="列出已登记的归档周期台账")
    add_path_args(p_list)
    p_list.add_argument("--kind", choices=CYCLE_KINDS, default=None, help="按批次类型过滤")
    p_list.add_argument("--json", action="store_true", help="输出 JSON")

    p_aud = sub.add_parser("audit", help="按周期日期与导出时间盘点新增、回溯与噪声")
    add_path_args(p_aud)
    p_aud.add_argument("--since", default="", help="周期起始日期 YYYY-MM-DD")
    p_aud.add_argument("--until", default="", help="周期结束日期 YYYY-MM-DD")
    p_aud.add_argument("--mtime-after", default="", help="仅统计 mtime 晚于此 ISO 时刻的文件")
    p_aud.add_argument(
        "--since-last-cycle",
        action="store_true",
        help="读取 state/cycles.json 最新 periodic（无则 initial）的 closed_at/captured_at 作为 mtime 水位",
    )
    p_aud.add_argument("--sources", nargs="+", default=None, help="仅统计指定 source 子目录")
    p_aud.add_argument("--json", action="store_true", help="输出 JSON")

    p_norm = sub.add_parser("normalize-manual", help="标准化手动导出的 .md / .zip 会话至 archive/manual-chats/")
    add_path_args(p_norm)
    p_norm.add_argument("input_dir", help="手动导出的原始目录或单个 .md / .zip 文件")
    p_norm.add_argument("--date", required=True, help="归档日期 YYYY-MM-DD")
    p_norm.add_argument("--batch-name", required=True, help="输出子目录名（如 gemini-20261228）")
    p_norm.add_argument("--source-label", default="manual-gemini", help="写入 frontmatter 的 source 字段")
    p_norm.add_argument("--output-dir", default=None, help="自定义输出目录")
    p_norm.add_argument("--move-raw-to", default=None, help="标准化后把原始 .md / .zip 移至该目录（默认不移动）")
    p_norm.add_argument("--dry-run", action="store_true", help="仅预览不落盘")

    args = parser.parse_args()
    def_archive, def_state = _load_defaults(args.config)
    archive_dir = Path(args.archive or os.environ.get("SESSION_ARCHIVE_DIR") or def_archive).expanduser()
    state_dir = Path(args.state_dir or os.environ.get("SESSION_ARCHIVE_STATE_DIR") or def_state).expanduser()

    if args.cmd == "record-cycle":
        return _cmd_record_cycle(args, archive_dir, state_dir)
    if args.cmd == "list-cycles":
        return _cmd_list_cycles(args, state_dir)
    if args.cmd == "audit":
        return _cmd_audit(args, archive_dir, state_dir)
    if args.cmd == "normalize-manual":
        return _cmd_normalize_manual(args, archive_dir)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
