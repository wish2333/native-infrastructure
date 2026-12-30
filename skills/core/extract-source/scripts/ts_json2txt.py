#!/usr/bin/env python3
"""Convert transcribe.py JSON to [mm:ss]-lined txt.

Usage: python3 scripts/ts_json2txt.py IN.json -o OUT.txt [--chunk 20]
Supports per-character timestamps (FunASR / bcut payloads) and segment
timelines (FluidAudio: list of {start, end, text} dicts, one line per segment).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def fmt(ms: int) -> str:
    s = ms // 1000
    return f"[{s // 60:02d}:{s % 60:02d}]"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("-o", "--output", help="default: beside the json, X.asr.json -> X.asr.txt")
    p.add_argument("--chunk", type=int, default=20, help="max chars per line")
    a = p.parse_args()

    d = json.loads(Path(a.input).expanduser().read_text(encoding="utf-8"))
    text, ts = d.get("text") or "", d.get("timestamp") or []

    # Segment-level timelines (FluidAudio engines): one [mm:ss] line per segment.
    if ts and isinstance(ts[0], dict):
        lines = [f"{fmt(int(round(s.get('start', 0.0) * 1000)))} {s.get('text', '').strip()}" for s in ts]
        inp = Path(a.input).expanduser()
        out = Path(a.output).expanduser() if a.output else inp.with_suffix(".txt")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(json.dumps({"txt": str(out), "lines": len(lines)}, ensure_ascii=False))
        return 0

    punct = set("，。！？；：、,.!?;: ")
    lines, cur, cur_ms, chars = [], [], None, 0
    last_ms = 0
    ti = 0
    for ch in text:
        if ch in punct:
            if cur:
                lines.append(fmt(cur_ms if cur_ms is not None else last_ms) + " " + "".join(cur) + ch)
                cur, cur_ms, chars = [], None, 0
            else:
                if lines:
                    lines[-1] += ch
            continue
        if ti < len(ts):
            if cur_ms is None:
                cur_ms = ts[ti][0]
            last_ms = ts[ti][1]
            ti += 1
        cur.append(ch)
        chars += 1
        if chars >= a.chunk:
            lines.append(fmt(cur_ms if cur_ms is not None else last_ms) + " " + "".join(cur))
            cur, cur_ms, chars = [], None, 0
    if cur:
        lines.append(fmt(cur_ms if cur_ms is not None else last_ms) + " " + "".join(cur))

    inp = Path(a.input).expanduser()
    out = Path(a.output).expanduser() if a.output else inp.with_suffix(".txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"txt": str(out), "lines": len(lines)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
