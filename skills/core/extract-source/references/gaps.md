---
description: "Inputs this skill names and stops. Read when route.py prints GAP or the user asked for a heavier mode."
connections: [formats, backends]
---

# Gaps

Name the row, give the one next step, stop that item.

| Need | Next step |
|---|---|
| Layout still wrong after basic | Ask before MinerU standard (~2GB models, plan 16GB RAM) |
| NVIDIA high-throughput serve | MinerU `[full]` + vLLM on that box |
| Spreadsheet calc or cleanup | `xlsx` skill |
| Edit the Office file | `docx` (not installed on this machine) / `pptx` |
| Handwriting still wrong after basic | Ask before standard, or stop |
| Speaker *names* | Stop; no roster in this skill |
| Live streaming ASR | Paraformer-zh-streaming (other checkpoint) |
| Heavy dialects beyond SenseVoice | Ask before Fun-ASR-Nano |
| YouTube audio after captions miss | Ask, then `yt-dlp` + SenseVoice |
| What a picture *shows* | Host vision; this skill reads text in the image |
| Old `.doc` / `.ppt` | `soffice` to a modern Office file, then flash |
| Password PDF | User supplies the password, then flash |
| Thousands of pages unattended | MinerU 4 HTTP Router |
