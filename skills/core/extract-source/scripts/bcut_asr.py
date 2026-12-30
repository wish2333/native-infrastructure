#!/usr/bin/env python3
"""Bilibili Bcut cloud ASR client, stdlib-only (no third-party deps).

Adapted from https://github.com/yunqiasen/bcut-asr (itself from
SocialSisterYi/bcut-asr); pydantic/requests replaced with urllib + dataclasses
so the skill's system python can run it without installs.

CLI: python3 bcut_asr.py AUDIO [-f txt|srt|json] [-o OUT]
Library: transcribe(path) -> Result(utterances with timestamps)
"""
from __future__ import annotations

import fcntl
import json
import os
import tempfile
import time
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

API_REQ_UPLOAD = "https://member.bilibili.com/x/bcut/rubick-interface/resource/create"
API_COMMIT_UPLOAD = "https://member.bilibili.com/x/bcut/rubick-interface/resource/create/complete"
API_CREATE_TASK = "https://member.bilibili.com/x/bcut/rubick-interface/task"
API_QUERY_RESULT = "https://member.bilibili.com/x/bcut/rubick-interface/task/result"

SOUND_FORMATS = {"flac", "aac", "m4a", "mp3", "wav"}
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class APIError(Exception):
    pass


# Bcut ASR must run strictly serially, one job at a time, even across
# processes: a machine-wide advisory lock guards upload→task→poll.
LOCK_PATH = Path(os.environ.get("BCUT_ASR_LOCK", Path(tempfile.gettempdir()) / "bcut_asr.lock"))


@contextmanager
def _serial_lock():
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK_PATH, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)  # blocks until the previous job finishes
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


@dataclass
class Seg:
    start_time: int  # ms
    end_time: int  # ms
    transcript: str


@dataclass
class Result:
    utterances: list[Seg] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(s.transcript for s in self.utterances)

    @property
    def timestamp(self) -> list:  # [[start_ms, end_ms], ...] — funasr-payload compatible
        return [[s.start_time, s.end_time] for s in self.utterances]

    def to_srt(self) -> str:
        def ts(ms):
            return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
        return "\n".join(
            f"{n}\n{ts(s.start_time)} --> {ts(s.end_time)}\n{s.transcript}\n"
            for n, s in enumerate(self.utterances, 1)
        )


def _post(url: str, data: dict | None = None, js: dict | None = None) -> dict:
    body = json.dumps(js).encode() if js is not None else (
        "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in (data or {}).items()).encode()
    )
    headers = {"User-Agent": UA}
    if js is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read())
    if payload.get("code"):
        raise APIError(f"{payload['code']}:{payload.get('message')}")
    return payload["data"]


def _put(url: str, blob: bytes) -> str:
    req = urllib.request.Request(url, data=blob, headers={"User-Agent": UA}, method="PUT")
    with urllib.request.urlopen(req, timeout=300) as resp:
        resp.read()
    return resp.headers.get("Etag", "")


def transcribe(path: str | Path) -> Result:
    """Upload to Bcut cloud ASR and poll for the transcript. Serial-only:
    blocks on a machine-wide lock until any earlier job completes."""
    with _serial_lock():
        return _transcribe(path)


def _transcribe(path: str | Path) -> Result:
    path = Path(path)
    fmt = path.suffix[1:].lower()
    if fmt not in SOUND_FORMATS:
        raise APIError(f"unsupported format: {fmt} (need {'/'.join(sorted(SOUND_FORMATS))})")
    sound_bin = path.read_bytes()

    d = _post(API_REQ_UPLOAD, data={
        "type": 2, "name": path.name, "size": len(sound_bin),
        "resource_file_type": fmt, "model_id": 7,
    })
    per, clips = d["per_size"], len(d["upload_urls"])
    etags = [
        _put(d["upload_urls"][c], sound_bin[c * per:(c + 1) * per])
        for c in range(clips)
    ]
    dl = _post(API_COMMIT_UPLOAD, data={
        "in_boss_key": d["in_boss_key"], "resource_id": d["resource_id"],
        "etags": ",".join(etags), "upload_id": d["upload_id"], "model_id": 7,
    })

    task_id = None
    for attempt in range(3):
        try:
            task_id = _post(API_CREATE_TASK, js={"resource": dl["download_url"], "model_id": "7"})["task_id"]
            break
        except APIError as e:  # -504 timeout retries
            if attempt == 2 or "-504" not in str(e):
                raise
            time.sleep(2 * (attempt + 1))

    while True:
        r = _get_result(task_id)
        state = r["state"]
        if state == 4:  # COMPLETE
            res = json.loads(r["result"] or "{}").get("utterances", [])
            return Result([Seg(u["start_time"], u["end_time"], u["transcript"]) for u in res])
        if state == 3:  # ERROR
            raise APIError(f"asr failed: {r.get('remark', '')}")
        time.sleep(1)


def _get_result(task_id: str) -> dict:
    url = f"{API_QUERY_RESULT}?model_id=7&task_id={urllib.request.quote(task_id)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read())
    if payload.get("code"):
        raise APIError(f"{payload['code']}:{payload.get('message')}")
    return payload["data"]


def main() -> int:
    import argparse

    p = argparse.ArgumentParser(description="Bcut cloud ASR")
    p.add_argument("input")
    p.add_argument("-f", "--format", default="txt", choices=["txt", "srt", "json"])
    p.add_argument("-o", "--output")
    args = p.parse_args()

    result = transcribe(args.input)
    out = args.output or str(Path(args.input).with_suffix(f".bcut.{args.format}"))
    text = {"txt": lambda: result.text, "srt": result.to_srt,
            "json": lambda: json.dumps([s.__dict__ for s in result.utterances], ensure_ascii=False)}[args.format]()
    Path(out).write_text(text + "\n", encoding="utf-8")
    print(json.dumps({"output": out, "chars": len(result.text)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
