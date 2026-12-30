#!/usr/bin/env python3
"""Classify inputs and print a JSON extract plan. No models."""
from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_info import default_engine  # noqa: E402

LIGHT = {".html", ".htm", ".epub", ".ipynb", ".rss", ".atom", ".msg", ".eml", ".pptx"}
DOC_FLASH = {".pdf", ".doc", ".docx", ".ofd", ".rtf", ".odt", ".ods", ".odp", ".mht", ".mhtml"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".gif"}
AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".wma"}
VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
NATIVE = {".txt", ".md", ".log", ".csv", ".tsv", ".json", ".xml"}
SHEETS = {".xlsx", ".xls", ".xlsm"}
SCAN_HINTS = ("扫描", "scan", "ocr", "拍照", "截图", "screenshot")


def walk(path: Path) -> list[Path]:
    if path.is_dir():
        out = []
        for p in sorted(path.rglob("*")):
            if p.is_file() and p.name not in {".DS_Store"} and "__MACOSX" not in p.parts:
                out.append(p)
        return out
    return [path]


def route_one(path: Path, user_text: str, hotwords: str) -> dict:
    ext = path.suffix.lower()
    mime, _ = mimetypes.guess_type(str(path))
    hay = f"{user_text} {path.name}".lower()
    want_ts = any(k in hay for k in ("时间戳", "字幕", "srt", "vtt", "逐字时间", "timestamp"))
    want_hw = bool(hotwords) or any(k in hay for k in ("热词", "专有名词", "hotword"))
    scan_likely = ext in IMAGES or any(k in hay for k in SCAN_HINTS)

    if ext == ".ppt":
        return {"path": str(path), "kind": "legacy-office", "backend": "GAP", "tier": None, "note": "soffice then flash; see references/gaps.md"}
        return {"path": str(path), "kind": "zip", "backend": "unpack", "tier": None}
    if ext in LIGHT:
        return {"path": str(path), "kind": "light", "backend": "extract_light", "tier": None, "mime": mime}
    if ext in NATIVE:
        return {"path": str(path), "kind": "native", "backend": "read", "tier": None, "mime": mime}
    if ext in SHEETS:
        return {"path": str(path), "kind": "sheet", "backend": "xlsx", "tier": None, "mime": mime}
    if ext in AUDIO:
        engine = "paraformer" if want_hw else default_engine()
        return {
            "path": str(path),
            "kind": "audio",
            "backend": engine,
            "tier": None,
            "hotwords": hotwords or None,
            "timestamps": want_ts,
            "exif": True,
        }
    if ext in VIDEO:
        engine = "paraformer" if want_hw else default_engine()
        return {
            "path": str(path),
            "kind": "video",
            "backend": "ffmpeg+" + engine,
            "tier": None,
            "hotwords": hotwords or None,
            "timestamps": want_ts,
        }
    if ext in DOC_FLASH or ext in IMAGES:
        return {
            "path": str(path),
            "kind": "document",
            "backend": "mineru",
            "tier": "basic" if scan_likely else "flash",
            "scan_likely": scan_likely,
            "mime": mime,
            "exif": ext in IMAGES,
        }
    return {
        "path": str(path),
        "kind": "unknown",
        "backend": "GAP",
        "tier": None,
        "mime": mime,
        "note": "see references/gaps.md",
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("--user-text", default="")
    p.add_argument("--hotwords", default="")
    p.add_argument("--unpack-zip", action="store_true")
    args = p.parse_args()
    root = Path(args.input).expanduser().resolve()
    if not root.exists():
        print(json.dumps({"error": "not_found", "path": str(root)}, ensure_ascii=False))
        return 2

    if root.is_file() and root.suffix.lower() == ".zip" and args.unpack_zip:
        dest = root.with_suffix("") / "_unpacked"
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(root) as zf:
            zf.extractall(dest)
        files = walk(dest)
    else:
        files = walk(root)

    plan = [route_one(f, args.user_text, args.hotwords) for f in files]
    print(json.dumps({"root": str(root), "count": len(plan), "items": plan}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
