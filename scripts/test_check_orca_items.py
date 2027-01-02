#!/usr/bin/env python3
"""Stdlib regression tests for scripts/check_orca_items.py.

Uses offline JSON fixtures to verify all four alert kinds, paused-Bot
filtering, precheck exit codes, precheck no-write idempotence, state commit
and deduplication, init baselining, was_home reporting, timestamp formats,
and the --orca-cmd CLI path.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parent / "check_orca_items.py"
NOW_ISO = "2027-01-02T12:00:00Z"
NOW_TS = dt.datetime.fromisoformat("2027-01-02T12:00:00+00:00").timestamp()


def iso_hours_before(hours: float, base_iso: str = NOW_ISO) -> str:
    base = dt.datetime.fromisoformat(base_iso.replace("Z", "+00:00")).timestamp()
    value = dt.datetime.fromtimestamp(base - hours * 3600, tz=dt.timezone.utc)
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def ms_hours_before(hours: float, base_iso: str = NOW_ISO) -> int:
    base = dt.datetime.fromisoformat(base_iso.replace("Z", "+00:00")).timestamp()
    return int((base - hours * 3600) * 1000)


def write_fixture(path: Path, payload: dict[str, Any]) -> Path:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run_script(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env=env,
    )


def precheck_summary(proc: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    return json.loads(proc.stdout)


class CheckOrcaItemsTests(unittest.TestCase):
    def test_help_lists_required_options(self) -> None:
        proc = run_script("--help")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for flag in (
            "--state",
            "--bot",
            "--orphan-hours",
            "--stale-hours",
            "--repeat-hours",
            "--precheck",
            "--commit-state",
            "--init",
            "--json",
            "--input-json",
            "--orca-cmd",
        ):
            self.assertIn(flag, proc.stdout)

    def test_precheck_reports_all_conditions_and_skips_paused_bot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = write_fixture(
                root / "fixture.json",
                {
                    "now": NOW_ISO,
                    "bots": [
                        {"name": "alpha", "paused": False},
                        {"name": "beta", "paused": True},
                    ],
                    "items": {
                        "alpha": [
                            {
                                "uid": "orphan",
                                "version": 1,
                                "number": 1,
                                "status": "in_progress",
                                "links": [],
                                "wait": None,
                                "lastActivityAt": ms_hours_before(3),
                                "createdAt": ms_hours_before(10),
                                "title": "orphan item",
                            },
                            {
                                "uid": "waiting",
                                "version": 1,
                                "number": 2,
                                "status": "waiting",
                                "links": [],
                                "wait": None,
                                "lastActivityAt": iso_hours_before(1),
                                "createdAt": iso_hours_before(4),
                                "title": "waiting item",
                            },
                            {
                                "uid": "stale",
                                "version": 2,
                                "number": 3,
                                "status": "planned",
                                "links": [],
                                "wait": None,
                                "lastActivityAt": iso_hours_before(30),
                                "createdAt": iso_hours_before(40),
                                "title": "stale item",
                            },
                            {
                                "uid": "linked",
                                "version": 1,
                                "number": 4,
                                "status": "in_progress",
                                "links": [{"kind": "dispatch", "ref": "ctx-1"}],
                                "wait": None,
                                "lastActivityAt": ms_hours_before(30),
                                "createdAt": ms_hours_before(40),
                                "title": "linked item",
                            },
                            {
                                "uid": "fresh",
                                "version": 1,
                                "number": 5,
                                "status": "planned",
                                "links": [],
                                "wait": None,
                                "lastActivityAt": iso_hours_before(1),
                                "createdAt": iso_hours_before(1),
                                "title": "fresh item",
                            },
                        ],
                        "beta": [
                            {
                                "uid": "paused-item",
                                "version": 1,
                                "status": "waiting",
                                "wait": None,
                                "lastActivityAt": iso_hours_before(50),
                            }
                        ],
                    },
                },
            )
            state = root / "state.json"
            proc = run_script(
                "--precheck",
                "--input-json",
                str(fixture),
                "--state",
                str(state),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(state.exists())
            summary = precheck_summary(proc)
            self.assertEqual(summary["count"], 4)
            self.assertEqual(summary["scanned_bots"], ["alpha"])
            kinds = {(item["uid"], item["kind"]) for item in summary["alerts"]}
            self.assertEqual(
                kinds,
                {
                    ("orphan", "orphan_in_progress"),
                    ("waiting", "waiting_without_wakeup"),
                    ("stale", "stale_open"),
                    ("linked", "stale_open"),
                },
            )
            orphan = next(item for item in summary["alerts"] if item["uid"] == "orphan")
            self.assertAlmostEqual(orphan["idle_hours"], 3.0, places=2)
            self.assertIn("was_home", orphan)

            fresh_fixture = write_fixture(
                root / "fresh.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "fresh",
                                "version": 1,
                                "status": "planned",
                                "lastActivityAt": iso_hours_before(1),
                            }
                        ]
                    },
                },
            )
            proc_none = run_script(
                "--precheck",
                "--input-json",
                str(fresh_fixture),
                "--state",
                str(root / "fresh-state.json"),
            )
            self.assertEqual(proc_none.returncode, 1, proc_none.stderr)
            self.assertEqual(proc_none.stdout, "")
            self.assertFalse((root / "fresh-state.json").exists())

    def test_precheck_idempotence_commit_and_repeat_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root / "state.json"
            fixture = write_fixture(
                root / "fixture.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "u1",
                                "version": 1,
                                "number": 10,
                                "status": "in_progress",
                                "links": [],
                                "wait": None,
                                "lastActivityAt": ms_hours_before(3),
                                "createdAt": ms_hours_before(3),
                                "title": "unlinked",
                            }
                        ]
                    },
                },
            )
            for _ in range(2):
                proc = run_script(
                    "--precheck",
                    "--input-json",
                    str(fixture),
                    "--state",
                    str(state),
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertFalse(state.exists())
                summary = precheck_summary(proc)
                self.assertEqual(
                    [(a["uid"], a["kind"]) for a in summary["alerts"]],
                    [("u1", "orphan_in_progress")],
                )

            commit = run_script(
                "--commit-state",
                "--json",
                "--input-json",
                str(fixture),
                "--state",
                str(state),
            )
            self.assertEqual(commit.returncode, 0, commit.stderr)
            report = json.loads(commit.stdout)
            self.assertTrue(report["state"]["written"])
            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertIn("u1", saved["seen_items"])
            self.assertEqual(len(saved["alerts"]), 1)
            alert_record = saved["alerts"][0]
            self.assertEqual(
                (alert_record["uid"], alert_record["version"], alert_record["kind"]),
                ("u1", 1, "orphan_in_progress"),
            )
            self.assertTrue(alert_record["alerted_at"])
            state_bytes = state.read_bytes()

            suppressed = run_script(
                "--precheck",
                "--input-json",
                str(fixture),
                "--state",
                str(state),
            )
            self.assertEqual(suppressed.returncode, 1, suppressed.stderr)
            self.assertEqual(suppressed.stdout, "")
            self.assertEqual(state.read_bytes(), state_bytes)

            immediate = run_script(
                "--precheck",
                "--repeat-hours",
                "0",
                "--input-json",
                str(fixture),
                "--state",
                str(state),
            )
            self.assertEqual(immediate.returncode, 0, immediate.stderr)
            self.assertEqual(state.read_bytes(), state_bytes)

            later_now = "2027-01-03T12:00:00Z"
            later_fixture = write_fixture(
                root / "later.json",
                {
                    "now": later_now,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "u1",
                                "version": 1,
                                "number": 10,
                                "status": "in_progress",
                                "links": [],
                                "wait": None,
                                "lastActivityAt": ms_hours_before(3, later_now),
                                "createdAt": ms_hours_before(3, later_now),
                                "title": "unlinked",
                            }
                        ]
                    },
                },
            )
            after_window = run_script(
                "--precheck",
                "--input-json",
                str(later_fixture),
                "--state",
                str(state),
            )
            self.assertEqual(after_window.returncode, 0, after_window.stderr)
            self.assertEqual(
                [(a["uid"], a["kind"]) for a in precheck_summary(after_window)["alerts"]],
                [("u1", "orphan_in_progress")],
            )

    def test_init_baseline_then_new_item_was_home_and_version_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root / "state.json"
            initial = write_fixture(
                root / "initial.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "old",
                                "version": 1,
                                "number": 1,
                                "status": "planned",
                                "lastActivityAt": iso_hours_before(1),
                                "title": "old item",
                            },
                            {
                                "uid": "wait",
                                "version": 1,
                                "number": 2,
                                "status": "waiting",
                                "wait": None,
                                "lastActivityAt": iso_hours_before(1),
                                "title": "waiting item",
                            },
                        ]
                    },
                },
            )
            init_proc = run_script(
                "--init",
                "--json",
                "--input-json",
                str(initial),
                "--state",
                str(state),
            )
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)
            init_report = json.loads(init_proc.stdout)
            self.assertTrue(init_report["state"]["written"])
            self.assertEqual(
                [a["kind"] for a in init_report["alerts"]],
                ["waiting_without_wakeup"],
            )
            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(set(saved["seen_items"]), {"old", "wait"})

            next_fixture = write_fixture(
                root / "next.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "old",
                                "version": 1,
                                "number": 1,
                                "status": "planned",
                                "lastActivityAt": iso_hours_before(1),
                                "title": "old item",
                            },
                            {
                                "uid": "wait",
                                "version": 1,
                                "number": 2,
                                "status": "waiting",
                                "wait": None,
                                "lastActivityAt": iso_hours_before(1),
                                "title": "waiting item",
                            },
                            {
                                "uid": "new-side-chat",
                                "version": 1,
                                "number": 3,
                                "status": "planned",
                                "lastActivityAt": iso_hours_before(0.5),
                                "title": "new side chat item",
                                "chat": {"wasHome": False},
                            },
                        ]
                    },
                },
            )
            pre = run_script(
                "--precheck",
                "--input-json",
                str(next_fixture),
                "--state",
                str(state),
            )
            self.assertEqual(pre.returncode, 0, pre.stderr)
            alerts = precheck_summary(pre)["alerts"]
            self.assertEqual(len(alerts), 1)
            self.assertEqual(alerts[0]["kind"], "new_item")
            self.assertEqual(alerts[0]["uid"], "new-side-chat")
            self.assertIs(alerts[0]["was_home"], False)

            commission = run_script(
                "--commit-state",
                "--input-json",
                str(next_fixture),
                "--state",
                str(state),
            )
            self.assertEqual(commission.returncode, 0, commission.stderr)
            self.assertEqual(
                run_script(
                    "--precheck",
                    "--input-json",
                    str(next_fixture),
                    "--state",
                    str(state),
                ).returncode,
                1,
            )

            bumped_fixture = write_fixture(
                root / "bumped.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "new-side-chat",
                                "version": 2,
                                "number": 3,
                                "status": "waiting",
                                "wait": None,
                                "lastActivityAt": iso_hours_before(0.5),
                                "title": "new side chat item",
                                "was_home": False,
                            }
                        ]
                    },
                },
            )
            bumped = run_script(
                "--precheck",
                "--input-json",
                str(bumped_fixture),
                "--state",
                str(state),
            )
            self.assertEqual(bumped.returncode, 0, bumped.stderr)
            bumped_alerts = precheck_summary(bumped)["alerts"]
            self.assertEqual(
                [(a["kind"], a["version"]) for a in bumped_alerts],
                [("waiting_without_wakeup", 2)],
            )

    def test_orca_cmd_cli_path_and_requested_bot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log_path = root / "calls.json"
            fake = root / "fake_orca.py"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, pathlib, sys\n"
                "args = sys.argv[1:]\n"
                f"log = pathlib.Path({str(log_path)!r})\n"
                "calls = json.loads(log.read_text()) if log.exists() else []\n"
                "calls.append(args)\n"
                "log.write_text(json.dumps(calls))\n"
                "if args == ['bot', 'list', '--json']:\n"
                "    print(json.dumps({'ok': True, 'result': {'bots': [\n"
                "        {'name': 'alpha', 'paused': False},\n"
                "        {'name': 'beta', 'paused': True}\n"
                "    ]}}))\n"
                "elif args[:4] == ['bot', 'item', 'list', '--bot'] and args[5:] == ['--json']:\n"
                "    name = args[4]\n"
                "    items = [{'uid': name + '-u', 'version': 1, 'status': 'planned',\n"
                "              'lastActivityAt': 4102444800000}] if name == 'beta' else []\n"
                "    print(json.dumps({'ok': True, 'result': {'items': items}}))\n"
                "else:\n"
                "    sys.exit(3)\n",
                encoding="utf-8",
            )
            os.chmod(fake, 0o755)
            proc = run_script(
                "--precheck",
                "--orca-cmd",
                str(fake),
                "--state",
                str(root / "state.json"),
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)
            calls = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(
                calls,
                [
                    ["bot", "list", "--json"],
                    ["bot", "item", "list", "--bot", "alpha", "--json"],
                ],
            )
            self.assertFalse((root / "state.json").exists())

            explicit = run_script(
                "--precheck",
                "--orca-cmd",
                str(fake),
                "--bot",
                "beta",
                "--state",
                str(root / "state.json"),
            )
            self.assertEqual(explicit.returncode, 1, explicit.stderr)
            calls = json.loads(log_path.read_text(encoding="utf-8"))
            self.assertEqual(calls[-1], ["bot", "item", "list", "--bot", "beta", "--json"])

    def test_commit_state_prunes_closed_item_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state = root / "state.json"
            first = write_fixture(
                root / "first.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "keep",
                                "version": 1,
                                "status": "planned",
                                "lastActivityAt": iso_hours_before(1),
                            },
                            {
                                "uid": "closed",
                                "version": 1,
                                "status": "waiting",
                                "wait": None,
                                "lastActivityAt": iso_hours_before(1),
                            },
                        ]
                    },
                },
            )
            init_proc = run_script(
                "--init",
                "--input-json",
                str(first),
                "--state",
                str(state),
            )
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr)
            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(set(saved["seen_items"]), {"keep", "closed"})
            self.assertEqual(saved["alerts"][0]["uid"], "closed")

            second = write_fixture(
                root / "second.json",
                {
                    "now": NOW_ISO,
                    "bots": [{"name": "alpha", "paused": False}],
                    "items": {
                        "alpha": [
                            {
                                "uid": "keep",
                                "version": 1,
                                "status": "planned",
                                "lastActivityAt": iso_hours_before(1),
                            }
                        ]
                    },
                },
            )
            commit = run_script(
                "--commit-state",
                "--input-json",
                str(second),
                "--state",
                str(state),
            )
            self.assertEqual(commit.returncode, 0, commit.stderr)
            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(set(saved["seen_items"]), {"keep"})
            self.assertEqual(saved["alerts"], [])

    def test_default_state_path_uses_ai_home(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("check_orca_items", SCRIPT)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        old = os.environ.get("AI_HOME")
        try:
            os.environ["AI_HOME"] = "/example/ai-home"
            self.assertEqual(
                module._default_state_path(),
                Path("/example/ai-home/.local/state/orca-item-watch.json"),
            )
            del os.environ["AI_HOME"]
            self.assertEqual(
                module._default_state_path(),
                SCRIPT.parent.parent / ".local" / "state" / "orca-item-watch.json",
            )
        finally:
            if old is None:
                os.environ.pop("AI_HOME", None)
            else:
                os.environ["AI_HOME"] = old


def main() -> int:
    argparse.ArgumentParser(description="Run stdlib unit tests for check_orca_items.py.").parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
