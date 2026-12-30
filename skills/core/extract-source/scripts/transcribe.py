#!/usr/bin/env python3
"""Transcribe audio/video.

Default engine is detected per platform: macOS arm64 with fluidaudiocli in the
skill env uses sensevoice (SenseVoice-Small CoreML/ANE via FluidAudio);
elsewhere it uses bcut (B站必剪 cloud ASR). sensevoice/paraformer run through
FluidAudio on macOS arm64 and through local FunASR on other platforms. Exit 3
if the chosen stack is missing; bcut failures fall back to local sensevoice."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_info import default_engine, is_mac_arm64  # noqa: E402
from procenv import child_env  # noqa: E402

AUDIO_EXT = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".wma"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}
ENGINES = ("sensevoice", "paraformer", "bcut")
FLUID_REL = Path("tools/FluidAudio/.build/release/fluidaudiocli")


def fluid_bin() -> str | None:
    home = Path(
        os.environ.get("EXTRACT_SOURCE_HOME", str(Path(__file__).resolve().parent.parent / ".env"))
    ).expanduser()
    p = home / FLUID_REL
    if p.exists():
        return str(p)
    return shutil.which("fluidaudiocli")


def default_engine_for_host() -> str:
    return default_engine(fluid_available=fluid_bin() is not None)


def to_wav16(src: Path) -> Path:
    if src.suffix.lower() == ".wav":
        return src
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("MISSING_BACKEND ffmpeg", file=sys.stderr)
        raise SystemExit(3)
    dest = Path(tempfile.mkdtemp()) / "a16k.wav"  # fixed short name: long CJK stems can break ffmpeg open on tmp paths
    cmd = [ffmpeg, "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(dest)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=child_env())
    if proc.returncode != 0:
        print(proc.stderr[-800:], file=sys.stderr)
        raise SystemExit(proc.returncode)
    return dest


def run_bcut(wav: Path) -> tuple[str, list | None]:
    import bcut_asr

    result = bcut_asr.transcribe(wav)
    return result.text, result.timestamp


def run_funasr(engine: str, wav: Path, hotwords: str) -> tuple[str, list | None]:
    try:
        from funasr import AutoModel
    except ImportError:
        venv = Path(
            os.environ.get("EXTRACT_SOURCE_HOME", str(Path(__file__).resolve().parent.parent / ".env"))
        ).expanduser() / "venv"
        managed = venv / "bin" / "python"
        if managed.exists() and Path(sys.prefix).resolve() != venv.resolve():
            raise SystemExit(subprocess.run([str(managed), *sys.argv], env=child_env()).returncode)
        print("MISSING_BACKEND funasr", file=sys.stderr)
        print("python3 scripts/env.py install --stack speech", file=sys.stderr)
        raise SystemExit(3)

    if engine == "sensevoice":
        if hotwords:
            print("hotwords are not supported by sensevoice; ignored", file=sys.stderr)
        from funasr.utils.postprocess_utils import rich_transcription_postprocess

        model = AutoModel(model="iic/SenseVoiceSmall", vad_model="fsmn-vad", disable_update=True)
        res = model.generate(input=str(wav), language="auto", use_itn=True)
        text = rich_transcription_postprocess(res[0]["text"]) if res else ""
        ts = res[0].get("timestamp") if res else None
    else:
        model = AutoModel(
            model="paraformer-zh",
            vad_model="fsmn-vad",
            punc_model="ct-punc",
            disable_update=True,
        )
        kw = {"input": str(wav), "batch_size_s": 300}
        if hotwords:
            kw["hotword"] = hotwords
        res = model.generate(**kw)
        text = res[0]["text"] if res else ""
        ts = res[0].get("timestamp") if res else None
    return text, ts


def run_fluid(engine: str, wav: Path, hotwords: str) -> tuple[str, list | None]:
    """Local ASR on the Apple Neural Engine via FluidAudio's CoreML CLI.

    FluidAudio's CoreML front-end accepts 0.2–30 s per call, so anything longer is
    split into ~29 s segments; the CLI itself exits 0 on failure and only logs.
    """
    exe = fluid_bin()
    if not exe:
        print("MISSING_BACKEND fluidaudiocli", file=sys.stderr)
        print("python3 scripts/env.py install --stack speech", file=sys.stderr)
        raise SystemExit(3)
    sub = "sensevoice-transcribe" if engine == "sensevoice" else "paraformer-transcribe"
    if hotwords:
        print("hotwords are not supported by FluidAudio; ignored", file=sys.stderr)

    texts: list[str] = []
    for chunk, offset in split_wav(wav, 29):
        proc = subprocess.run([exe, sub, str(chunk)], capture_output=True, text=True, env=child_env())
        out = " ".join(proc.stdout.split())
        if not out:
            msg = (proc.stderr or proc.stdout).strip()[-400:]
            print(f"FLUID_FAILED {sub} @{offset:.1f}s: {msg or 'empty output'}", file=sys.stderr)
            raise SystemExit(3)
        texts.append(out)
    text = " ".join(texts)
    if engine == "paraformer":
        # the zh char tokenizer emits BPE continuation markers
        text = text.replace("@@", "")
    dur = probe_duration(wav)
    seg = {"start": 0.0, "end": round(dur, 2) if dur is not None else 0.0, "text": text}
    return text, [seg]


def run_local(engine: str, wav: Path, hotwords: str) -> tuple[str, list | None]:
    if is_mac_arm64():
        return run_fluid(engine, wav, hotwords)
    return run_funasr(engine, wav, hotwords)


def split_wav(wav: Path, secs: int) -> list[tuple[Path, float]]:
    """Yield (chunk_path, start_seconds); single file when it already fits."""
    dur = probe_duration(wav)
    if dur is None or dur <= secs:
        return [(wav, 0.0)]
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("MISSING_BACKEND ffmpeg", file=sys.stderr)
        raise SystemExit(3)
    tmpdir = Path(tempfile.mkdtemp())
    pattern = tmpdir / "part%03d.wav"
    r = subprocess.run(
        [ffmpeg, "-y", "-i", str(wav), "-f", "segment", "-segment_time", str(secs), "-c", "copy", str(pattern)],
        capture_output=True, text=True, env=child_env(),
    )
    if r.returncode != 0:
        print(r.stderr[-400:], file=sys.stderr)
        raise SystemExit(r.returncode)
    parts = sorted(tmpdir.glob("part*.wav"))
    return [(p, i * float(secs)) for i, p in enumerate(parts)]


def probe_duration(wav: Path) -> float | None:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    r = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(wav)],
        capture_output=True, text=True, env=child_env(),
    )
    try:
        return round(float(r.stdout.strip()), 3)
    except ValueError:
        return None


def main() -> int:
    default = default_engine_for_host()
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument(
        "--engine",
        choices=ENGINES,
        default=default,
        help=(
            f"default: {default} (sensevoice on macOS arm64 with fluidaudiocli, else bcut); "
            "sensevoice: SenseVoice-Small (FluidAudio CoreML/ANE on macOS arm64, FunASR elsewhere); "
            "paraformer: Paraformer-zh (FluidAudio CoreML/ANE on macOS arm64, FunASR elsewhere); "
            "bcut: B站云端, network, per-segment timestamps"
        ),
    )
    p.add_argument("--hotwords", default="", help="paraformer on FunASR only; other engines warn and ignore")
    p.add_argument("--timestamps", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("-o", "--output", help="default: beside the source, <stem>.asr.json with --timestamps/--json, else <stem>.asr.txt")
    args = p.parse_args()

    src = Path(args.input).expanduser().resolve()
    wants_json = args.json or args.timestamps
    if args.output:
        out = Path(args.output).expanduser().resolve()
    else:
        out = src.parent / (src.stem + (".asr.json" if wants_json else ".asr.txt"))
    wav = to_wav16(src) if src.suffix.lower() in AUDIO_EXT | VIDEO_EXT else src

    engine = args.engine
    if engine == "bcut":
        if args.hotwords:
            print("hotwords are not supported by bcut; ignored", file=sys.stderr)
        try:
            text, ts = run_bcut(wav)
        except Exception as e:  # network/API failure → local fallback
            print(f"BCUT_FAILED {e}; falling back to sensevoice", file=sys.stderr)
            text, ts = run_local("sensevoice", wav, args.hotwords)
            engine = "sensevoice"
    else:
        text, ts = run_local(engine, wav, args.hotwords)

    payload = {
        "source": str(src),
        "engine": engine,
        "hotwords": args.hotwords or None,
        "text": text,
        "timestamp": ts if args.timestamps else None,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() == ".json":
        txt_path = None  # plain text lives inside the json; timestamped txt comes from ts_json2txt.py
    else:
        txt_path = out if out.suffix.lower() == ".txt" else out.with_suffix(".txt")
        txt_path.write_text(text + "\n", encoding="utf-8")
    wrote_json = False
    if args.json or args.timestamps:
        json_path = out if out.suffix.lower() == ".json" else out.with_suffix(".json")
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        wrote_json = True
    else:
        json_path = None
    print(
        json.dumps(
            {
                "txt": str(txt_path),
                "json": str(json_path) if wrote_json else None,
                "chars": len(text),
                "engine": engine,
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
