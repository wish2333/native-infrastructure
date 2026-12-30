#!/usr/bin/env python3
"""Fetch official YouTube captions only. No audio download."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def video_id(url: str) -> str | None:
    m = re.search(r"(?:v=|/live/|/embed/|youtu\.be/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else None


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("url")
    p.add_argument("-o", "--output", help="default: ./<video id>.yt.txt beside cwd output")
    p.add_argument("--timestamps", action="store_true")
    args = p.parse_args()
    vid = video_id(args.url)
    if not vid:
        print("GAP not a YouTube watch URL", file=sys.stderr)
        return 2
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
    except ImportError:
        print("MISSING_BACKEND youtube-transcript-api", file=sys.stderr)
        print("uv pip install youtube-transcript-api", file=sys.stderr)
        return 3

    try:
        rows = YouTubeTranscriptApi().fetch(vid)
    except Exception as exc:
        print(f"NO_CAPTIONS {exc}", file=sys.stderr)
        return 5

    lines = []
    payload = []
    for row in rows:
        text = getattr(row, "text", None) or row.get("text", "")
        start = getattr(row, "start", None)
        if start is None and isinstance(row, dict):
            start = row.get("start")
        lines.append(text)
        payload.append({"start": start, "text": text})
    out = Path(args.output).expanduser().resolve() if args.output else Path(f"{vid}.yt.txt").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    txt = out if out.suffix.lower() == ".txt" else out.with_suffix(".txt")
    txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if args.timestamps:
        js = out if out.suffix.lower() == ".json" else out.with_suffix(".json")
        js.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"txt": str(txt), "chars": sum(len(x) for x in lines), "id": vid}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
