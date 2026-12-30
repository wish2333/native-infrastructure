---
description: "Route table and escalate rules. Read when classifying a path."
connections: [light-path, backends, gaps]
---

# Formats

`scripts/route.py` covers local files only. YouTube and other URLs are classified from the user message, then saved as files.

## Route

| Input | First backend | *escalate* if *thin* |
|---|---|---|
| `.pdf` `.doc` `.docx` `.ofd` `.rtf` `.odt` `.ods` `.odp` `.mht` `.mhtml` | MinerU flash | basic |
| image of a page; user or filename says scan / OCR / 扫描 / 拍照 / 截图 | MinerU basic | stop |
| `.html` `.htm` `.epub` `.pptx` | `extract_light.py` | flash |
| `.ppt` | `gaps.md` (soffice) | — |
| `.ipynb` `.rss` `.atom` `.msg` `.eml` | `extract_light.py` | attachments re-enter this table |
| `.txt` `.md` `.log` `.csv` `.tsv` `.json` `.xml` | native read + charset | — |
| `.xlsx` `.xls` `.xlsm` | `xlsx` skill | basic only if the sheet is a scan |
| audio | platform default: `sensevoice` on macOS arm64 with `fluidaudiocli`, else `bcut` | — |
| audio + 热词 | Paraformer-zh (variant; hotwords only on FunASR) | — |
| video | ffmpeg 16 kHz mono, then the audio row | — |
| YouTube URL | `extract_youtube.py` | ask before ASR |
| other http(s) | ask, fetch, then this table | — |
| `.zip` / folder | unpack, skip junk, then this table | — |

`.xml` that is an RSS/Atom feed can go through `extract_light.py`; other XML stays native pretty-print.

## Charset

If the bytes are not valid UTF-8: `charset-normalizer` when installed, else `utf-8-sig`, `gb18030`, `gbk`, `big5`, `latin-1`. Write `[encoding: …]` on line one only when the file was not UTF-8.

## EXIF

When `exiftool` is on PATH, prepend datetime / device / duration on images and audio, then continue OCR or ASR. Missing binary: skip the header.
