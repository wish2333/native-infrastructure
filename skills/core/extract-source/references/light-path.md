---
description: "How the light extractors work and which extra to install on GAP. Read before extract_light.py or extract_youtube.py."
connections: [formats, backends, gaps]
---

# Light path

`extract_light.py` and `extract_youtube.py` write `.txt` unless the user asked for another format or `--timestamps`.

| Kind | How | On miss |
|---|---|---|
| HTML | drop script/style/nav/footer; keep headings, lists, tables as TSV | *thin* → flash |
| EPUB | zip; html/xhtml in name order | *thin* → flash |
| PPTX | zip slide XML: title, body, notes | *thin* → flash |
| `.ppt` | — | `gaps.md` |
| ipynb | cells in order, text/plain outputs | — |
| RSS/Atom | title, date, link, summary as TSV | — |
| EML | headers, body; attachments into `*_attachments/` | route each attachment |
| MSG | same shape via `olefile` | `uv pip install olefile` |
| YouTube captions | official transcript API | ask; captions-only in this path |
| URL | ask, save bytes, classify | — |
| EXIF | `exiftool -json` a few fields | skip header |
| charset | [[formats]] | optional `charset-normalizer` |

A saved page that is almost only images is *thin*: *escalate* to flash, then basic if still *thin*. One HTML pass, then MinerU, not a second HTML pass.
