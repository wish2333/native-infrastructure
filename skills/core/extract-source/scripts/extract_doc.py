#!/usr/bin/env python3
"""Run MinerU flash or basic. Exit 3 if mineru-kit is missing."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from procenv import child_env  # noqa: E402


def char_count(path: Path) -> int:
    n = 0
    if path.is_file():
        try:
            n += len(path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            return 0
        return n
    for p in path.rglob("*"):
        if p.suffix.lower() in {".md", ".txt", ".json"} and p.is_file():
            n += len(p.read_text(encoding="utf-8", errors="ignore"))
    return n


def thin(n: int, pages_hint: int | None) -> bool:
    if n < 80:
        return True
    if pages_hint and pages_hint >= 2 and n / pages_hint < 40:
        return True
    return False


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("--tier", choices=("flash", "basic"), default="flash")
    p.add_argument("-o", "--output", help="default: beside the source, <stem>.doc.d/")
    p.add_argument("--pages-hint", type=int, default=None)
    args = p.parse_args()
    src = Path(args.input).expanduser().resolve()
    out = Path(args.output).expanduser().resolve() if args.output else src.parent / (src.stem + ".doc.d")
    out.mkdir(parents=True, exist_ok=True)

    exe = shutil.which("mineru-kit")
    if not exe:
        managed = Path(
            os.environ.get("EXTRACT_SOURCE_HOME", str(Path(__file__).resolve().parent.parent / ".env"))
        ).expanduser() / "venv/bin/mineru-kit"
        if managed.exists():
            exe = str(managed)
    if not exe:
        print("MISSING_BACKEND mineru-kit", file=sys.stderr)
        print("python3 scripts/env.py install --stack docs", file=sys.stderr)
        return 3

    cmd = [exe, "parse", str(src), "-o", str(out), "--tier", args.tier]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=child_env())
    meta = {
        "source": str(src),
        "tier": args.tier,
        "cmd": cmd,
        "returncode": proc.returncode,
        "chars": char_count(out),
        "thin": False,
        "stderr_tail": (proc.stderr or "")[-800:],
    }
    meta["thin"] = thin(meta["chars"], args.pages_hint)
    (out / "extract.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    if proc.returncode != 0:
        return proc.returncode
    if meta["thin"] and args.tier == "flash":
        print("GATE_ESCALATE flash→basic", file=sys.stderr)
        return 4
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
