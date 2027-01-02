#!/usr/bin/env python3
"""cycle_audit、refresh_archive 与 extra_export 的 stdlib 回归单测。

覆盖历史窗口误判、--since-last-cycle 水位、unnormalized 桶、空回复判定、
单文件非 Turn 标准化与 --move-raw-to、刷新末尾手工变动提示，以及 upsert
按原始字节比较以避免换行符翻译造成的重复更新。
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import cycle_audit  # noqa: E402
import refresh_archive  # noqa: E402

CYCLE_AUDIT = SCRIPT_DIR / "cycle_audit.py"


def write_md(path: Path, date: str | None = None, messages: int = 0, body: str = "content\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frontmatter = ""
    if date is not None:
        frontmatter = (
            "---\n"
            'source: "test"\n'
            f'date: "{date}"\n'
            f"message_count: {messages}\n"
            "---\n"
        )
    path.write_text(frontmatter + body, encoding="utf-8")


def run_audit(archive: Path, state: Path, *extra: str) -> dict:
    res = subprocess.run(
        [
            sys.executable,
            str(CYCLE_AUDIT),
            "audit",
            "--archive-dir",
            str(archive),
            "--state-dir",
            str(state),
            *extra,
            "--json",
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise AssertionError(f"audit failed rc={res.returncode}: {res.stderr}")
    return json.loads(res.stdout)


class CycleAuditTests(unittest.TestCase):
    def test_history_not_backfill_or_noise_without_cutoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            write_md(archive / "hermes" / "20240101_old_chat.md", date="2024-01-01", messages=10)
            write_md(archive / "hermes" / "info_daily_20260101.md", date="2026-01-01", messages=1)
            write_md(archive / "hermes" / "Subagent_20260101_x.md", date="2026-01-01", messages=1)
            data = run_audit(archive, root / "state", "--since", "2026-12-24", "--until", "2026-12-28")
            self.assertEqual(data["backfill"]["files"], 0)
            self.assertEqual(data["noise"]["files"], 2)
            self.assertEqual(data["in_period"]["files"], 0)

    def test_since_last_cycle_reads_closed_at_then_captured_at(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            state = root / "state"
            state.mkdir(parents=True)
            closed_at = "2026-12-29T00:54:00+08:00"
            captured_at = "2026-12-28T23:32:00+08:00"
            cycles = {
                "schema_version": 1,
                "cycles": [
                    {"cycle_id": "2026-12-24", "kind": "periodic", "captured_at": "2026-12-24T00:17:00+08:00"},
                    {
                        "cycle_id": "2026-12-28",
                        "kind": "periodic",
                        "captured_at": captured_at,
                        "closed_at": closed_at,
                    },
                    {"cycle_id": "2026-12-29-backfill", "kind": "backfill", "captured_at": "2026-12-29T12:00:00+08:00"},
                ],
            }
            ledger = state / "cycles.json"
            ledger.write_text(json.dumps(cycles), encoding="utf-8")
            cutoff = dt.datetime.fromisoformat(closed_at).timestamp()
            new_file = archive / "manual-chats" / "20261229_new.md"
            old_file = archive / "manual-chats" / "20261228_old.md"
            write_md(new_file, date="2026-12-29", messages=4)
            write_md(old_file, date="2026-12-28", messages=2)
            os.utime(new_file, (cutoff + 60, cutoff + 60))
            os.utime(old_file, (cutoff - 60, cutoff - 60))

            data = run_audit(
                archive,
                state,
                "--since-last-cycle",
                "--since",
                "2026-12-29",
                "--until",
                "2026-12-30",
            )
            self.assertEqual(data["window"]["baseline_cycle_id"], "2026-12-28")
            self.assertEqual(data["window"]["baseline_timestamp"], closed_at)
            self.assertEqual(data["window"]["baseline_field"], "closed_at")
            self.assertEqual(data["in_period"]["files"], 1)
            self.assertEqual(data["in_period"]["messages"], 4)

            cycles["cycles"][1].pop("closed_at")
            ledger.write_text(json.dumps(cycles), encoding="utf-8")
            data2 = run_audit(archive, state, "--since-last-cycle")
            self.assertEqual(data2["window"]["baseline_timestamp"], captured_at)
            self.assertEqual(data2["window"]["baseline_field"], "captured_at")

    def test_unnormalized_bucket_and_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            write_md(archive / "gemini" / "20261230-0026" / "note.md", date=None)
            (archive / "gemini" / "20261230-0026" / "pic.zip").write_bytes(b"PK\x03\x04")
            write_md(archive / "manual-chats" / "plan_doc.md", date=None)
            write_md(archive / "cursor" / "20261229_normal.md", date="2026-12-29", messages=2)
            data = run_audit(archive, root / "state", "--since", "2026-12-29", "--until", "2026-12-30")
            self.assertEqual(data["unnormalized"]["files"], 3)
            self.assertEqual(data["unnormalized"]["missing_date_files"], 2)
            self.assertEqual(data["in_period"]["files"], 1)
            paths = {item["path"] for item in data["unnormalized_items"]}
            self.assertEqual(
                paths,
                {
                    "gemini/20261230-0026/note.md",
                    "gemini/20261230-0026/pic.zip",
                    "manual-chats/plan_doc.md",
                },
            )
            res = subprocess.run(
                [
                    sys.executable,
                    str(CYCLE_AUDIT),
                    "audit",
                    "--archive-dir",
                    str(archive),
                    "--state-dir",
                    str(root / "state"),
                    "--since",
                    "2026-12-29",
                    "--until",
                    "2026-12-30",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Unnormalized: 3 files", res.stdout)
            self.assertIn("gemini/20261230-0026/note.md", res.stdout)
            self.assertIn("manual-chats/plan_doc.md", res.stdout)

    def test_no_content_substring_not_empty_turn(self) -> None:
        long_reply = '本次说明讨论 `"_No content_"` 这个标记的检测逻辑，' + "正文很长。" * 8
        text = f"## Turn 1\n\n### 👤 用户\n\n问题\n\n### 🤖 助手\n\n{long_reply}\n"
        turns, empty, _ = cycle_audit._analyze_manual_turns(text)
        self.assertEqual((turns, empty), (1, 0))
        text2 = "## Turn 1\n\n### 👤 用户\n\n问题\n\n### 🤖 助手\n\n*_No content_*\n"
        turns2, empty2, _ = cycle_audit._analyze_manual_turns(text2)
        self.assertEqual((turns2, empty2), (1, 1))

    def test_long_frontmatter_over_2500_chars_parsed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            turn_models = ", ".join(f'"model-{i}"' for i in range(260))
            frontmatter = (
                "---\n"
                'source: "codex"\n'
                f"turn_models: [{turn_models}]\n"
                'date: "2026-12-29"\n'
                "message_count: 42\n"
                "---\n"
            )
            self.assertGreater(len(frontmatter), 2500)
            md_path = archive / "codex" / "20261230_long_frontmatter.md"
            md_path.parent.mkdir(parents=True)
            md_path.write_text(frontmatter + ("非 frontmatter 正文。\n" * 2000), encoding="utf-8")

            data = run_audit(archive, root / "state", "--since", "2026-12-29", "--until", "2026-12-29")
            self.assertEqual(data["in_period"]["files"], 1)
            self.assertEqual(data["in_period"]["messages"], 42)
            self.assertEqual(data["unnormalized"]["files"], 0)
            self.assertEqual(cycle_audit._parse_frontmatter("普通正文\n" * 100000), {})

    def test_normalize_single_note_doc_and_move_raw(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            src_dir = root / "incoming"
            src_dir.mkdir()
            src = src_dir / "plan_doc.md"
            src.write_text("# 方案\n\n正文内容。\n", encoding="utf-8")
            move_dir = root / "raw-manual"
            res = subprocess.run(
                [
                    sys.executable,
                    str(CYCLE_AUDIT),
                    "normalize-manual",
                    str(src),
                    "--date",
                    "2026-12-28",
                    "--batch-name",
                    ".",
                    "--source-label",
                    "manual-doc",
                    "--archive-dir",
                    str(archive),
                    "--move-raw-to",
                    str(move_dir),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            out = archive / "manual-chats" / "20261228_plan_doc.md"
            self.assertTrue(out.is_file())
            fm = cycle_audit._parse_frontmatter(out.read_text(encoding="utf-8"))
            self.assertEqual(fm.get("doc_kind"), "note")
            self.assertEqual(fm.get("source"), "manual-doc")
            self.assertEqual(fm.get("date"), "2026-12-28")
            self.assertEqual(fm.get("origin_file"), "plan_doc.md")
            self.assertNotIn("turn_count", fm)
            self.assertNotIn("message_count", fm)
            self.assertFalse(src.exists())
            self.assertTrue((move_dir / "plan_doc.md").is_file())


class RecordCycleGuardTests(unittest.TestCase):
    def run_record(
        self,
        archive: Path,
        state: Path,
        *extra: str,
        cycle_id: str = "2026-12-31",
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                sys.executable,
                str(CYCLE_AUDIT),
                "record-cycle",
                cycle_id,
                "--archive-dir",
                str(archive),
                "--state-dir",
                str(state),
                *extra,
            ],
            capture_output=True,
            text=True,
        )

    def test_periodic_without_confirm_close_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            state = root / "state"
            state.mkdir(parents=True)
            ledger = state / "cycles.json"
            original = json.dumps({"schema_version": 1, "cycles": []}, indent=2) + "\n"
            ledger.write_text(original, encoding="utf-8")
            res = self.run_record(archive, state, "--kind", "periodic")
            self.assertEqual(res.returncode, 2)
            self.assertIn("--confirm-close", res.stderr)
            self.assertIn("record-cycle", res.stderr)
            self.assertEqual(ledger.read_text(encoding="utf-8"), original)

    def test_periodic_with_confirm_close_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            state = root / "state"
            res = self.run_record(
                archive,
                state,
                "--kind",
                "periodic",
                "--period-start",
                "2026-12-24",
                "--period-end",
                "2026-12-31",
                "--snapshot-counts",
                "--confirm-close",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads((state / "cycles.json").read_text(encoding="utf-8"))
            self.assertEqual(len(data["cycles"]), 1)
            entry = data["cycles"][0]
            self.assertEqual(entry["cycle_id"], "2026-12-31")
            self.assertEqual(entry["kind"], "periodic")
            self.assertEqual(entry["period_start"], "2026-12-24")
            self.assertEqual(entry["period_end"], "2026-12-31")
            self.assertTrue(entry["closed_at"])
            self.assertIn("sources_snapshot", entry)

    def test_periodic_dry_run_without_confirm_close_previews_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            state = root / "state"
            res = self.run_record(archive, state, "--kind", "periodic", "--dry-run")
            self.assertEqual(res.returncode, 0, res.stderr)
            entry = json.loads(res.stdout)
            self.assertEqual(entry["kind"], "periodic")
            self.assertFalse((state / "cycles.json").exists())

    def test_non_periodic_kinds_do_not_require_confirm_close(self) -> None:
        for kind in ("initial", "backfill", "maintenance"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                archive = root / "archive"
                state = root / "state"
                res = self.run_record(archive, state, "--kind", kind)
                self.assertEqual(res.returncode, 0, res.stderr)
                data = json.loads((state / "cycles.json").read_text(encoding="utf-8"))
                self.assertEqual(data["cycles"][0]["kind"], kind)


class RefreshNoticeTests(unittest.TestCase):
    def test_report_unmanaged_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            state = root / "state"
            state.mkdir(parents=True)
            cycles = {
                "schema_version": 1,
                "cycles": [
                    {"cycle_id": "2026-12-24", "kind": "periodic", "closed_at": "2020-01-01T00:00:00+08:00"}
                ],
            }
            (state / "cycles.json").write_text(json.dumps(cycles), encoding="utf-8")
            write_md(archive / "gemini" / "20261230-0026" / "note.md", date=None)
            (archive / "gemini" / "20261230-0026" / "pic.zip").write_bytes(b"PK\x03\x04")
            write_md(archive / "manual-chats" / "plan.md", date=None)
            write_md(archive / "dsh" / "20261229_auto.md", date="2026-12-29", messages=3)
            write_md(archive / "archive-pc-to20261220" / "old.md", date=None)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                hits = refresh_archive._report_unmanaged_changes(archive, state)
            self.assertEqual(
                hits,
                [
                    "gemini/20261230-0026/note.md",
                    "gemini/20261230-0026/pic.zip",
                    "manual-chats/plan.md",
                ],
            )
            output = buf.getvalue()
            self.assertIn("Notice: 3 manual/unnormalized file(s) detected since last cycle:", output)
            self.assertIn("manual-chats/plan.md", output)
            self.assertNotIn("dsh/20261229_auto.md", output)


def _resolve_upstream_src() -> Path | None:
    direct = os.environ.get("AI_SESSION_EXPORT_SRC", "")
    if direct and (Path(direct) / "ai_session_export").is_dir():
        return Path(direct).resolve()
    export_dir = os.environ.get("AI_SESSION_EXPORT_DIR", "")
    if export_dir and (Path(export_dir) / "src" / "ai_session_export").is_dir():
        return (Path(export_dir) / "src").resolve()
    candidates: list[Path] = []
    try:
        _, _, default_upstream = refresh_archive._load_defaults(None)
        candidates.append(default_upstream / "src")
    except Exception:
        pass
    res = subprocess.run(
        ["git", "rev-parse", "--git-common-dir"],
        cwd=str(SCRIPT_DIR),
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        common_dir = Path(res.stdout.strip())
        if not common_dir.is_absolute():
            common_dir = SCRIPT_DIR.parent.parent / common_dir
        main_root = common_dir.resolve().parent
        candidates.append(main_root / ".local" / "upstream" / "ai_session_export" / "src")
    for candidate in candidates:
        if (candidate / "ai_session_export").is_dir():
            return candidate.resolve()
    return None


def _load_extra_export():
    if "extra_export" in sys.modules:
        return sys.modules["extra_export"]
    src = _resolve_upstream_src()
    if src is None:
        return None
    saved_argv = sys.argv
    sys.argv = [saved_argv[0] if saved_argv else "extra_export.py", "--upstream-src", str(src)]
    try:
        import extra_export  # noqa: WPS433
    except SystemExit:
        return None
    finally:
        sys.argv = saved_argv
    return extra_export


class ExtraExportUpsertTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.extra_export = _load_extra_export()
        if cls.extra_export is None:
            raise unittest.SkipTest("ai_session_export clone not found")

    def _record(self, content: str):
        return self.extra_export.SessionRecord(
            source="hermes",
            session_id="session-with-cr",
            title="progress bar",
            date="2026-11-09",
            messages=[
                self.extra_export.MessageTurn(
                    role="assistant",
                    content=content,
                    time_created=1762700000000,
                )
            ],
        )

    def test_upsert_with_carriage_return_unchanged_on_rerun(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "archive"
            state: dict = {}
            extras = {"origin": "cli"}
            record = self._record("downloading 10%\rdownloading 50%\rdownloading 100%")
            status1 = self.extra_export.upsert(
                state, output_dir, "s1", record, extras, full=False, dry_run=False
            )
            self.assertEqual(status1, "created")
            written = output_dir / state["s1"]["output_file"]
            self.assertIn("\r", written.read_bytes().decode("utf-8"))
            status2 = self.extra_export.upsert(
                state, output_dir, "s1", record, extras, full=False, dry_run=False
            )
            self.assertEqual(status2, "unchanged")
            changed = self._record("downloading 10%\rdownloading 90%\rdownloading 100%")
            status3 = self.extra_export.upsert(
                state, output_dir, "s1", changed, extras, full=False, dry_run=False
            )
            self.assertEqual(status3, "updated")


def main() -> int:
    argparse.ArgumentParser(description="运行 session-archive cycle_audit 回归单测。").parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
