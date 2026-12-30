---
name: extract-source
description: "Extract text and speech from files, scans, recordings, and links. Use when the user wants the content out of a document, image, audio, video, saved page, email, notebook, feed, or YouTube captions. Stay on extract; hand written reports to report-draft and Office edits to docx, pptx, or xlsx."
metadata:
  type: workflow
  lifecycle: active
---

# Extract Source

Pull content out of what the user handed over. Leave it in the extractor's native form (*keep-native*).

## Pointers

Read one file per branch, not all of them.

- Classifying a path or *escalate* target → `references/formats.md`
- HTML, EPUB, PPT notes, email, RSS, ipynb, captions, EXIF → `references/light-path.md`
- Install or a script exited `MISSING_BACKEND` → `references/backends.md` (env manager: `python3 scripts/env.py status`)
- Input this skill does not run → `references/gaps.md`
- Map → `references/INDEX.md`

## Steps

1. **Inventory.** Every path, plus any URL in the message. Zip or folder: unpack, then list. URL: ask, then fetch to a file, then treat that file as a path. Completion: a list of paths (and URLs still waiting on a yes).
2. **Route.** `python3 scripts/route.py PATH --user-text "…" --hotwords "…"` for local files. YouTube URLs skip `route.py` and go to `extract_youtube.py`. Completion: each path has a backend.
3. **Extract.** Run the script the route named. Leave the source file untouched. On `MISSING_BACKEND` or `GAP`, follow `backends.md` / `gaps.md` and continue the rest of the batch. Completion: each path has an output file or a named miss.
4. **Gate.** If the extract is *thin*, *escalate* one step (light → flash, or flash → basic). Stop after that step. Completion: every *thin* extract was escalated once, or marked already-basic.
5. **Distill** chrome only, and only when the user did not ask for the full wording (原文 / 全文 / 逐字 / verbatim / full text). Completion: chrome gone, tables and numbers still present.
6. **Emit.** *keep-native*. Write `index.txt` when there is more than one output. Completion: every success is in the index with source, output path, backend, and char count.

## *thin*

An extract is *thin* when it is empty, under ~40 characters per page on a multi-page file, or mostly image placeholders. Dull prose is not *thin*.

## *keep-native*

| Extractor result | File to keep |
|---|---|
| MinerU wrote markdown | that `.md` |
| light / native / ASR text | `.txt` |
| user asked for JSON, or a timestamp timeline exists | `.json` plus the `.txt` |
| user asked for Markdown from a light path | `.md` |

Do not recode a finished extract into another format.

## Commands

Run from this skill's directory.

```bash
python3 scripts/route.py INPUT --user-text "…" --hotwords "…"
python3 scripts/extract_light.py FILE            # → <stem>.light.txt beside the source
python3 scripts/extract_youtube.py 'https://www.youtube.com/watch?v=ID'  # → <vid>.yt.txt
python3 scripts/extract_doc.py FILE --tier flash # → <stem>.doc.d/ beside the source
python3 scripts/transcribe.py FILE                    # default engine → <stem>.asr.txt
python3 scripts/transcribe.py FILE --timestamps       # → <stem>.asr.json (FluidAudio: one 0..duration segment; bcut: per segment)
python3 scripts/transcribe.py FILE --engine sensevoice     # local SenseVoice-Small: FluidAudio on macOS arm64, FunASR elsewhere
python3 scripts/transcribe.py FILE --engine paraformer     # Mandarin-first: FluidAudio on macOS arm64, FunASR elsewhere
python3 scripts/transcribe.py FILE --engine paraformer --timestamps --hotwords "…"  # hotwords (FunASR paraformer only)
python3 scripts/transcribe.py FILE --engine bcut --timestamps  # cloud ASR with per-segment timeline
python3 scripts/ts_json2txt.py <stem>.asr.json    # → <stem>.asr.txt, [mm:ss]-lined
```

Every script writes beside its source with a method suffix (`.light` / `.yt` / `.doc` / `.asr`) unless `-o` overrides.

Speech stack: the default engine is detected per platform. On macOS arm64 with `fluidaudiocli` present in the skill env (`python3 scripts/env.py install --stack speech`), the default is `sensevoice` (SenseVoice-Small CoreML on the Apple Neural Engine, through FluidAudio) and `paraformer` runs Paraformer-large-zh CoreML for Mandarin-first work; this path needs macOS 15+, Apple Silicon, and Xcode CLT, and models auto-download on first transcribe into `~/Library/Application Support/FluidAudio/Models/`. On other platforms, and whenever `fluidaudiocli` is absent, the default is `bcut` cloud ASR and `sensevoice` / `paraformer` run through local FunASR (SenseVoice-Small; paraformer-zh for hotwords). Set `EXTRACT_SOURCE_PLATFORM` (for example `darwin-arm64`) to override detection. **bcut uploads the audio to an undocumented Bilibili API** (member.bilibili.com bcut endpoints in `scripts/bcut_asr.py`): it can stop working without notice, and the audio leaves this machine — use a local engine for private recordings. bcut is strictly serial, one job at a time; a machine-wide lock inside the script enforces it, so never run bcut jobs in parallel. On bcut network/API failure `transcribe.py` falls back to local SenseVoice. Hotwords apply only to paraformer on FunASR; other engines print a warning and ignore them. FluidAudio returns whole-file text, so `--timestamps` yields one 0..duration segment; bcut returns per-segment timestamps. Document stack is MinerU 4.x flash/basic with models from ModelScope first; requires Python 3.11–3.14 (`env.py install --stack docs` pins 3.12). On Apple Silicon it runs Torch/MPS + Metal (16GB unified memory recommended). Run those wrappers.

## Distill

Keep headings, numbers with units, tables, actions, speakers, dates. Strip repeated headers, cookie banners, download-CTA chrome, raw binary dumps. Tables stay as TSV in txt, or as MinerU already marked them in md. One output per source; concatenate only when asked.

## Out of scope

Named miss, then stop that item:

- A report the reader should receive → `report-draft`
- Changing the Office file → `docx` / `pptx` / `xlsx`
- MinerU standard / VLM, live ASR, named speakers → `references/gaps.md`
- YouTube *audio* → ask after captions miss
