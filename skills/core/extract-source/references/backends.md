---
description: "Install and wrapper commands for MinerU 4.x, FluidAudio / FunASR speech backends, and bcut cloud ASR. Read on first use or MISSING_BACKEND."
connections: [formats, gaps]
---

# Backends

Scripts call MinerU 4.x (`mineru-kit parse --tier flash|basic`), local speech engines (FluidAudio CoreML/ANE on macOS arm64; FunASR SenseVoice-Small and Paraformer-zh elsewhere), and bcut cloud ASR. Pin those major versions. Docker is unused.

Model downloads: **ModelScope first**, Hugging Face only if ModelScope fails.

## Environment (single source of truth)

All installs live in one venv managed by `scripts/env.py` at `<skill>/.env/venv` (override: `EXTRACT_SOURCE_HOME`). The env lives and dies with the skill directory — deleting the skill removes it; no leftovers on the machine. `transcribe.py` auto re-execs the managed interpreter when its own python lacks the backend.

Platform detection lives in `scripts/platform_info.py`: macOS on Apple Silicon is `darwin-arm64`, other hosts get `<system>-<machine>`. Set `EXTRACT_SOURCE_PLATFORM` (for example `darwin-arm64` or `linux-x86_64`) to override it and exercise the other branch on one host.

```bash
python3 scripts/env.py status                     # what is installed / missing for this platform
python3 scripts/env.py install --stack all        # uv flow if `uv` on PATH, else python3-venv+pip
python3 scripts/env.py install --stack speech --flow python   # force plain-python flow
python3 scripts/env.py install --stack speech --with-models   # macOS arm64: also warm FluidAudio model caches
python3 scripts/env.py uninstall                  # remove the env early (deleting the skill dir also removes it)
```

`uv` and plain-`python` flows are distinct; never run `uv pip install` against the system interpreter or `pip install` outside the managed venv.

`--stack speech` depends on the platform:

- macOS arm64: clone FluidAudio and run `swift build -c release`, producing `<skill>/.env/tools/FluidAudio/.build/release/fluidaudiocli`. CoreML models download on first transcribe; no Python speech packages are required.
- Other platforms: `funasr`, `modelscope`, `torch`, `torchaudio`.

`--stack docs` = `mineru>=4.0,<5` with the venv Python pinned to 3.12 (`--python` overrides), then `mineru-kit models download --tier basic` from ModelScope (Hugging Face fallback) and verify.

Interpreter isolation: every script spawns subprocesses through `scripts/procenv.py` (`child_env()` drops inherited `PYTHONPATH`, `PYTHONHOME`, `PYTHONSTARTUP`), and `env.py install` writes a `sitecustomize.py` guard into the venv's site-packages, so a parent shell that exports `PYTHONPATH` for another interpreter cannot leak it into this venv. `env.py status` reports `venv_guard`; `env.py install` writes it fresh. Symptom of a missing guard: `ImportError: cannot import name 'ArgsKwargs' from 'pydantic_core._pydantic_core'`.

## MinerU

Environment requirements: Python `>=3.11,<3.15` (3.12 recommended, pinned by `env.py install --stack docs`). macOS Apple Silicon runs Torch/MPS + llama.cpp/Metal; official guidance recommends at least 16GB unified memory.

```bash
python3 scripts/env.py install --stack docs
export MINERU_MODEL_SOURCE=modelscope
mineru-kit models download --tier basic
mineru-kit models verify --tier basic
```

`env.py` downloads the basic bundle from ModelScope first and retries from Hugging Face only if that fails. Download only the basic bundle (~0.8GB); flash needs almost no model. On Apple Silicon the base package already includes Torch; skip `mineru[full]`. When using only flash + basic, do not install `full` or pull VLM models. Config lives in `$MINERU_HOME/config.yaml`.

```bash
mineru-kit parse INPUT -o OUTDIR --tier flash
mineru-kit parse INPUT -o OUTDIR --tier basic
mineru-kit hardware detect
```

`extract_doc.py` is that parse plus `extract.meta.json` (tier, char count, *thin*). It finds `mineru-kit` on PATH or inside the managed venv without activation. Exit `MISSING_BACKEND` means the binary is absent: install, then rerun the same command.

## Speech — platform default, FluidAudio / FunASR local, bcut cloud

| Host | Default engine | Local `sensevoice` / `paraformer` |
|---|---|---|
| macOS arm64 with `fluidaudiocli` in the skill env | `sensevoice` (FluidAudio CoreML/ANE) | FluidAudio `fluidaudiocli` |
| everything else, or no `fluidaudiocli` | `bcut` (cloud) | FunASR (`iic/SenseVoiceSmall`, `paraformer-zh`) |

`--engine sensevoice|paraformer|bcut` always selects explicitly; `EXTRACT_SOURCE_PLATFORM` overrides host detection.

**bcut warning:** bcut cloud ASR (B站必剪, vendored in `scripts/bcut_asr.py`, stdlib-only, free, no API key, no local model) uploads the audio to an undocumented Bilibili API (`member.bilibili.com/x/bcut/rubick-interface/...`). It can change or stop without notice, and the audio leaves this machine. Use a local engine (`--engine sensevoice`) for private recordings.

bcut is **strictly serial**: `bcut_asr.py` holds a machine-wide lock (`$TMPDIR/bcut_asr.lock`, override `BCUT_ASR_LOCK`) from upload through polling, so concurrent invocations queue. Never bypass the lock or run parallel bcut jobs. It has no hotword support. On bcut network/API failure `transcribe.py` prints `BCUT_FAILED` and falls back to the platform's local SenseVoice.

```bash
python3 scripts/transcribe.py FILE                              # platform default → <stem>.asr.txt
python3 scripts/transcribe.py FILE --timestamps                 # → <stem>.asr.json
python3 scripts/transcribe.py FILE --engine sensevoice          # local SenseVoice-Small
python3 scripts/transcribe.py FILE --engine paraformer          # Mandarin-first
python3 scripts/transcribe.py FILE --engine bcut --timestamps   # cloud, per-segment timeline
python3 scripts/transcribe.py FILE --engine paraformer --timestamps --hotwords "词A 词B" -o OUT.json
```

`--timestamps` keeps the engine's native shape: FluidAudio emits one `{start: 0, end: duration, text}` segment, bcut emits per-segment `[start_ms, end_ms]` pairs, FunASR carries its own timestamp list.

### FluidAudio (macOS arm64)

Local ASR on macOS arm64 runs on the **Apple Neural Engine** through **FluidAudio's** CoreML CLI (`fluidaudiocli`), built once into the skill env. Do not hand-roll the CoreML pipeline; the front-end + CTC/CIF decoding and `computeUnits = .cpuAndNeuralEngine` are handled upstream. Requires macOS 15+, Apple Silicon, and Xcode Command Line Tools.

```bash
python3 scripts/env.py install --stack speech                 # clone + swift build -c release
python3 scripts/env.py install --stack speech --with-models   # also warm both model caches
```

What that produces:

```bash
<skill>/.env/tools/FluidAudio/.build/release/fluidaudiocli
```

Models download on first transcribe (not by pip) into `~/Library/Application Support/FluidAudio/Models/`:

| engine | CLI subcommand | model | size | notes |
|---|---|---|---|---|
| `sensevoice` (default) | `sensevoice-transcribe` | `sensevoice-small` | ~450MB | zh/en/yue/ja/ko + auto LID + emotion/event tags |
| `paraformer` | `paraformer-transcribe` | `paraformer-large-zh` | ~410MB | Mandarin only; better CER on pure Chinese, weaker on mixed English |

`--int8` / `--fp32` exist on the CLI; default is fp16 on ANE.

`transcribe.py` resamples to 16 kHz mono with ffmpeg, then splits anything over 29 s into segments (the CoreML front-end accepts 3200..480000 samples per call) and calls the CLI once per segment. The CLI exits 0 even when transcription fails and only logs an ERROR line, so the wrapper treats empty stdout as `FLUID_FAILED` instead of trusting the exit code. Paraformer's zh tokenizer leaks BPE continuation markers (`@@`), which the wrapper strips.

`--timestamps` emits one `{start: 0, end: duration, text}` segment, not per-sentence timing; `ts_json2txt.py` turns segment dicts into `[mm:ss]` lines. For sentence-level timing inside a longer recording use `--engine bcut`.

Hotwords are not supported by the FluidAudio engines; passing them prints a warning and ignores them.

A lighter CPU-only alternative is sherpa-onnx's SenseVoice int8 ONNX export; it needs an extra ONNX model download and is not wired into `transcribe.py`.

### FunASR (other platforms)

On non-macOS-arm64 hosts, `sensevoice` and `paraformer` run locally through FunASR:

```bash
python3 scripts/env.py install --stack speech   # funasr, modelscope, torch, torchaudio
python3 scripts/transcribe.py FILE --engine sensevoice -o OUT.txt
```

Model id `iic/SenseVoiceSmall` comes from ModelScope. If that hub is unreachable, set the FunASR/ModelScope cache to retry, then fall back to the Hugging Face mirror of the same weights. Do not switch the engine to Paraformer or Whisper to dodge a hub failure.

Paraformer-zh is a **variant**, not a fallback:

```bash
python3 scripts/transcribe.py FILE --engine paraformer --timestamps --hotwords "词A 词B" -o OUT.json
```

Hotwords apply only to paraformer on FunASR (passed through as `hotword`); sensevoice, FluidAudio engines, and bcut warn and ignore them. Resample through ffmpeg to 16 kHz mono when needed. Speaker clustering stays off unless the user asked for speakers.

## ffmpeg

Needed for video and for resampling. On miss, say `MISSING_BACKEND ffmpeg` and stop that item.
