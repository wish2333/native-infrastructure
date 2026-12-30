#!/usr/bin/env python3
"""Light extractors: html, epub, pptx, ipynb, rss/atom, eml, msg. Stdlib first."""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET


class _TextHTML(HTMLParser):
    skip = {"script", "style", "nav", "footer", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self.skip:
            self._skip += 1
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr"}:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.skip and self._skip:
            self._skip -= 1
        if tag in {"p", "div", "h1", "h2", "h3", "h4", "li"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        t = data.strip()
        if t:
            self.parts.append(t + " ")

    def text(self) -> str:
        raw = "".join(self.parts)
        return re.sub(r"\n{3,}", "\n\n", raw).strip()


def decode_bytes(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig"), "utf-8-sig"
    try:
        import charset_normalizer as cn  # type: ignore

        best = cn.from_bytes(data).best()
        if best:
            return str(best), best.encoding or "unknown"
    except Exception:
        pass
    for enc in ("utf-8", "gb18030", "gbk", "big5", "latin-1"):
        try:
            return data.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace"), "utf-8-replace"


def html_to_text(html: str) -> str:
    p = _TextHTML()
    p.feed(html)
    p.close()
    return p.text()


def extract_html(path: Path) -> str:
    text, enc = decode_bytes(path.read_bytes())
    body = html_to_text(text)
    if enc not in {"utf-8", "utf-8-sig"}:
        return f"[encoding: {enc}]\n{body}"
    return body


def extract_epub(path: Path) -> str:
    chunks: list[str] = []
    with zipfile.ZipFile(path) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith((".xhtml", ".html", ".htm")) and "META-INF" not in n]
        names.sort()
        for name in names:
            raw = zf.read(name)
            html, _ = decode_bytes(raw)
            t = html_to_text(html)
            if t:
                chunks.append(t)
    return "\n\n".join(chunks)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def extract_pptx(path: Path) -> str:
    if path.suffix.lower() == ".ppt":
        raise SystemExit("GAP old .ppt needs soffice; see references/gaps.md")
    slides: dict[int, list[str]] = {}
    notes: dict[int, list[str]] = {}
    with zipfile.ZipFile(path) as zf:
        for name in zf.namelist():
            m = re.search(r"ppt/slides/slide(\d+)\.xml$", name)
            n = re.search(r"ppt/notesSlides/notesSlide(\d+)\.xml$", name)
            target = None
            idx = None
            if m:
                target, idx = slides, int(m.group(1))
            elif n:
                target, idx = notes, int(n.group(1))
            if target is None:
                continue
            root = ET.fromstring(zf.read(name))
            texts = [el.text for el in root.iter() if _local(el.tag) == "t" and el.text and el.text.strip()]
            target[idx] = texts
    parts = []
    for i in sorted(set(slides) | set(notes)):
        title = slides.get(i, [""])[0] if slides.get(i) else f"slide {i}"
        body = slides.get(i, [])[1:]
        note = notes.get(i, [])
        block = [f"# {title}"]
        if body:
            block.append("\n".join(body))
        if note:
            block.append("[notes]\n" + "\n".join(note))
        parts.append("\n".join(block))
    return "\n\n".join(parts)


def extract_ipynb(path: Path) -> str:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for i, cell in enumerate(data.get("cells", []), 1):
        src = cell.get("source", "")
        if isinstance(src, list):
            src = "".join(src)
        out.append(f"# cell {i} ({cell.get('cell_type', '?')})\n{src.rstrip()}")
        for raw in cell.get("outputs", []) or []:
            txt = raw.get("text") or raw.get("data", {}).get("text/plain")
            if isinstance(txt, list):
                txt = "".join(txt)
            if txt:
                out.append("[output]\n" + str(txt).rstrip())
    return "\n\n".join(out)


def extract_feed(path: Path) -> str:
    raw, _ = decode_bytes(path.read_bytes())
    root = ET.fromstring(raw)
    items = [el for el in root.iter() if _local(el.tag) in {"item", "entry"}]
    lines = []
    for it in items:
        fields = {_local(c.tag): (c.text or c.get("href") or "") for c in list(it)}
        title = fields.get("title", "").strip()
        link = fields.get("link", "").strip()
        date = (fields.get("pubDate") or fields.get("updated") or fields.get("published") or "").strip()
        summary = (fields.get("description") or fields.get("summary") or "").strip()
        lines.append("\t".join(x.replace("\t", " ") for x in (title, date, link, html_to_text(summary) if "<" in summary else summary)))
    return "title\tdate\tlink\tsummary\n" + "\n".join(lines)


def extract_eml(path: Path, attach_dir: Path) -> str:
    msg = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
    headers = [
        f"Subject: {msg.get('subject', '')}",
        f"From: {msg.get('from', '')}",
        f"To: {msg.get('to', '')}",
        f"Date: {msg.get('date', '')}",
    ]
    body = ""
    attachments = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "")
            if "attachment" in disp or part.get_filename():
                name = part.get_filename() or f"part-{len(attachments)}"
                attach_dir.mkdir(parents=True, exist_ok=True)
                dest = attach_dir / name
                dest.write_bytes(part.get_payload(decode=True) or b"")
                attachments.append(str(dest))
            elif ctype == "text/plain" and not body:
                body = part.get_content()
            elif ctype == "text/html" and not body:
                body = html_to_text(part.get_content())
    else:
        content = msg.get_content()
        body = html_to_text(content) if msg.get_content_type() == "text/html" else content
    extra = ("\nAttachments:\n" + "\n".join(attachments)) if attachments else ""
    return "\n".join(headers) + "\n\n" + (body or "") + extra


def extract_msg(path: Path, attach_dir: Path) -> str:
    try:
        import olefile  # type: ignore
    except ImportError:
        print("MISSING_BACKEND olefile", file=sys.stderr)
        print("uv pip install olefile", file=sys.stderr)
        raise SystemExit(3)

    def stream(ole, name: str) -> bytes:
        if ole.exists(name):
            return ole.openstream(name).read()
        return b""

    ole = olefile.OleFileIO(str(path))
    subj = stream(ole, "__substg1.0_0037001F") or stream(ole, "__substg1.0_0037001E")
    body = stream(ole, "__substg1.0_1000001F") or stream(ole, "__substg1.0_1000001E")
    def dec(b: bytes) -> str:
        if not b:
            return ""
        if len(b) >= 2 and b[1] == 0:
            return b.decode("utf-16-le", errors="replace")
        t, _ = decode_bytes(b)
        return t

    ole.close()
    attach_dir.mkdir(parents=True, exist_ok=True)
    return f"Subject: {dec(subj)}\n\n{dec(body)}\n"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("-o", "--output", help="default: beside the source, <stem>.light.txt")
    args = p.parse_args()
    src = Path(args.input).expanduser().resolve()
    out = Path(args.output).expanduser().resolve() if args.output else src.with_suffix(".light.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    attach = out.parent / (src.stem + "_attachments")
    if ext in {".html", ".htm"}:
        text = extract_html(src)
    elif ext == ".epub":
        text = extract_epub(src)
    elif ext in {".pptx", ".ppt"}:
        text = extract_pptx(src)
    elif ext == ".ipynb":
        text = extract_ipynb(src)
    elif ext in {".rss", ".atom", ".xml"}:
        text = extract_feed(src)
    elif ext == ".eml":
        text = extract_eml(src, attach)
    elif ext == ".msg":
        text = extract_msg(src, attach)
    else:
        print(f"GAP unsupported light type {ext}", file=sys.stderr)
        return 2
    if out.suffix.lower() != ".txt":
        out = out.with_suffix(".txt")
    out.write_text(text + ("\n" if text and not text.endswith("\n") else ""), encoding="utf-8")
    print(json.dumps({"txt": str(out), "chars": len(text), "thin": len(text.strip()) < 80}, ensure_ascii=False))
    return 4 if len(text.strip()) < 80 and ext in {".html", ".htm", ".epub", ".pptx"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
