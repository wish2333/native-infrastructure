# Changelog
## 2026-12-30
- Merged extract-source-mac back into extract-source as one platform-detecting skill; notes/extract-source-mac removed
- Default ASR engine is detected at runtime: macOS arm64 with `fluidaudiocli` in the skill env → `sensevoice` (FluidAudio CoreML/ANE), otherwise → `bcut`; `EXTRACT_SOURCE_PLATFORM` overrides detection
- `sensevoice` / `paraformer` run through FluidAudio on macOS arm64 and through local FunASR on other platforms; bcut fallback dispatches by platform; hotwords apply only to paraformer on FunASR, other engines warn and ignore them
- `transcribe.py --timestamps` keeps each engine's native shape: FluidAudio emits one 0..duration segment, bcut per-segment, FunASR its timestamp list; `ts_json2txt.py` handles both character and segment timelines
- `env.py` installs by platform: macOS arm64 speech = FluidAudio clone + `swift build -c release`; other platforms speech = funasr, modelscope, torch, torchaudio; docs = MinerU 4.x flash/basic, Python 3.12 pinned, ModelScope first with Hugging Face fallback; `--with-models` warms FluidAudio model caches
- Merged `scripts/procenv.py` and the venv `sitecustomize.py` guard (drops inherited PYTHONPATH/PYTHONHOME/PYTHONSTARTUP) plus managed-venv `mineru-kit` lookup on every platform
- Docs merged: SKILL.md and references/backends.md cover both speech paths, platform detection, and the bcut upload warning

## 2026-11-09 (macOS build)
- Renamed to extract-source-mac; targets Apple Silicon only
- MinerU 4.x via `uv venv --python 3.12` + `mineru>=4.0,<5`; `env.py install --stack docs` now downloads the basic tier (ModelScope first, HF on failure) and verifies it
- Speech: SenseVoice-Small CoreML on ANE by default, Paraformer-large-zh CoreML for Mandarin, both through FluidAudio's `fluidaudiocli` (clone + `swift build -c release` into `<skill>/.env/tools/FluidAudio`); bcut cloud ASR kept for network runs and real segment timestamps
- `env.py`: Python pinned to 3.12 for docs, status reports mineru/mineru-kit/mineru-models/fluidaudiocli/fluid-models, `--with-models` warms the FluidAudio model cache
- `transcribe.py`: engines are sensevoice (default) / paraformer / bcut; no funasr dependency; `--timestamps` on the CoreML engines emits one 0..duration segment
- `extract_doc.py` finds `mineru-kit` inside the managed venv without activation

## 2026-09-28
- Model downloads: ModelScope first, Hugging Face only if ModelScope fails; speech default is SenseVoice-Small
- Keep MinerU's native markdown; do not flatten it to txt
- Light path: HTML, EPUB, PPT notes, ipynb, RSS/Atom, EML+attachments, MSG, YouTube captions, URL-after-ask, EXIF header, charset guess
- JSON only for timestamp timelines or an explicit ask
- Initial skill: MinerU flash→basic, SenseVoice-Small default, Paraformer-zh for timestamps/hotwords
