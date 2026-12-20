#!/usr/bin/env python3
"""Aggregate grading results of one iteration into benchmark.json / benchmark.md.

Usage:
  python3 aggregate.py <iteration-dir> --skill-name <name> [--out <dir>]

Expected layout (see references/schemas.md):
  <iteration-dir>/
    eval-<id>-<name>/
      eval_metadata.json            # optional; falls back to grading order
      with_skill/{grading.json,timing.json,outputs/}
      without_skill|old_skill/{grading.json,timing.json,outputs/}

Exit codes: 0 ok, 1 usage error, 2 nothing to aggregate.
"""

import argparse
import json
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

CONFIG_ORDER = ("with_skill", "without_skill", "old_skill")


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def run_dirs(cfg_dir):
    """A config dir is either a single run (has grading.json) or a container of rep-* runs."""
    if (cfg_dir / "grading.json").exists():
        return [cfg_dir]
    reps = sorted(d for d in cfg_dir.iterdir() if d.is_dir() and re.fullmatch(r"rep-\d+", d.name))
    return reps or [cfg_dir]


def pass_rate(grading):
    exps = (grading or {}).get("expectations") or []
    if not exps:
        return None
    passed = sum(1 for e in exps if e.get("passed") is True)
    return passed / len(exps)


def mean_std(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"mean": None, "stddev": None}
    return {
        "mean": round(statistics.fmean(values), 4),
        "stddev": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0,
    }


def main(argv):
    ap = argparse.ArgumentParser(description="Aggregate one iteration into benchmark.json/.md")
    ap.add_argument("iteration_dir")
    ap.add_argument("--skill-name", required=True)
    ap.add_argument("--out", help="output directory (default: the iteration dir)")
    ns = ap.parse_args(argv[1:])

    it = Path(ns.iteration_dir).expanduser().resolve()
    if not it.is_dir():
        print(f"error: not a directory: {it}", file=sys.stderr)
        return 1
    out = Path(ns.out).expanduser().resolve() if ns.out else it

    eval_dirs = sorted([d for d in it.iterdir() if d.is_dir() and d.name.startswith("eval-")])
    if not eval_dirs:
        print(f"error: no eval-* directories under {it}", file=sys.stderr)
        return 2

    per_eval, configs, always_pass = [], {}, {}
    for ed in eval_dirs:
        meta = load_json(ed / "eval_metadata.json") or {}
        row = {"eval": ed.name, "name": meta.get("eval_name") or ed.name}
        for cfg in CONFIG_ORDER:
            cdir = ed / cfg
            if not cdir.is_dir():
                continue
            for run in run_dirs(cdir):
                grading = load_json(run / "grading.json")
                timing = load_json(run / "timing.json") or {}
                rate = pass_rate(grading)
                secs = timing.get("total_duration_seconds")
                if secs is None and timing.get("duration_ms") is not None:
                    secs = round(timing["duration_ms"] / 1000.0, 3)
                configs.setdefault(cfg, {"rates": [], "secs": [], "runs": 0})
                if rate is not None:
                    configs[cfg]["rates"].append(rate)
                if secs is not None:
                    configs[cfg]["secs"].append(secs)
                configs[cfg]["runs"] += 1
                row.setdefault("_rates", {}).setdefault(cfg, []).append(rate)
                for e in (grading or {}).get("expectations") or []:
                    key = e.get("text", "")
                    if not key:
                        continue
                    always_pass.setdefault(key, set())
                    if e.get("passed") is not True:
                        always_pass[key].add("failed")
            rates = [r for r in row.get("_rates", {}).get(cfg, []) if r is not None]
            row[cfg] = round(statistics.fmean(rates), 4) if rates else None
            if row.get("_first_cfg") is None and row[cfg] is not None:
                row["_first_cfg"] = cfg
        # delta vs the first non-with_skill config present
        base = next((c for c in CONFIG_ORDER[1:] if row.get(c) is not None), None)
        if base and row.get("with_skill") is not None:
            row["delta"] = round(row["with_skill"] - row[base], 4)
            row["baseline"] = base
        per_eval.append(row)

    summary = {}
    for cfg, d in configs.items():
        summary[cfg] = {
            "pass_rate": mean_std(d["rates"]),
            "duration_s": mean_std(d["secs"]),
            "runs": len(d["rates"]) or d["runs"],
        }

    delta = {}
    if "with_skill" in configs:
        base = next((c for c in CONFIG_ORDER[1:] if c in configs), None)
        if base:
            a, b = summary["with_skill"], summary[base]
            if a["pass_rate"]["mean"] is not None and b["pass_rate"]["mean"] is not None:
                delta["pass_rate"] = round(a["pass_rate"]["mean"] - b["pass_rate"]["mean"], 4)
            if a["duration_s"]["mean"] is not None and b["duration_s"]["mean"] is not None:
                delta["duration_s"] = round(a["duration_s"]["mean"] - b["duration_s"]["mean"], 3)
            delta["baseline"] = base

    non_discriminating = sorted(k for k, v in always_pass.items() if "failed" not in v)
    try:
        iteration = int(it.name.split("-")[-1])
    except ValueError:
        iteration = None

    bench = {
        "skill_name": ns.skill_name,
        "iteration": iteration,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "configurations": summary,
        "delta": delta,
        "per_eval": [{k: v for k, v in row.items() if not k.startswith("_")} for row in per_eval],
        "non_discriminating": non_discriminating,
    }

    out.mkdir(parents=True, exist_ok=True)
    (out / "benchmark.json").write_text(json.dumps(bench, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [f"# Benchmark - {ns.skill_name} (iteration {iteration})", ""]
    lines.append("| config | runs | pass_rate | duration_s |")
    lines.append("|---|---|---|---|")
    for cfg in [c for c in CONFIG_ORDER if c in summary]:
        s = summary[cfg]
        pr = s["pass_rate"]
        du = s["duration_s"]
        lines.append(
            f"| {cfg} | {s['runs']} | {pr['mean']} ± {pr['stddev']} | "
            f"{du['mean']} ± {du['stddev']} |"
        )
    if delta:
        pr = delta.get("pass_rate")
        du = delta.get("duration_s")
        lines.append("")
        lines.append(f"delta vs {delta['baseline']}: pass_rate {pr:+} , duration_s {du:+}" if pr is not None and du is not None
                     else f"delta vs {delta['baseline']}: pass_rate {pr}")
    lines += ["", "## per eval", "", "| eval | " + " | ".join(c for c in CONFIG_ORDER if c in summary) + " | delta |",
              "|---" * (len([c for c in CONFIG_ORDER if c in summary]) + 2) + "|"]
    for row in per_eval:
        cells = " | ".join("—" if row.get(c) is None else f"{row[c]:.2f}" for c in CONFIG_ORDER if c in summary)
        d = row.get("delta")
        lines.append(f"| {row['eval']} | {cells} | {'—' if d is None else f'{d:+.2f}'} |")
    if non_discriminating:
        lines += ["", "## always-pass assertions (no discriminating power)", ""]
        lines += [f"- {a}" for a in non_discriminating]
    (out / "benchmark.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"wrote {out / 'benchmark.json'}")
    print(f"wrote {out / 'benchmark.md'}")
    for cfg in [c for c in CONFIG_ORDER if c in summary]:
        s = summary[cfg]
        print(f"  {cfg}: pass_rate {s['pass_rate']['mean']} ± {s['pass_rate']['stddev']} over {s['runs']} runs")
    if delta.get("pass_rate") is not None:
        print(f"  delta pass_rate vs {delta['baseline']}: {delta['pass_rate']:+}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
