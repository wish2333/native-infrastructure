#!/usr/bin/env python3
"""Render one iteration as a self-contained static HTML report.

Usage:
  python3 report.py <iteration-dir> --skill-name <name> [--out <file>] [--previous <iter-dir>]

No server, no external assets: open the file directly. Feedback typed into the
page is kept in localStorage and can be exported as feedback.json (the page
downloads it; move it back into the iteration directory).
"""

import argparse
import html
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CONFIGS = ("with_skill", "without_skill", "old_skill")
TEXT_EXT = {".md", ".txt", ".json", ".csv", ".tsv", ".py", ".sh", ".yaml", ".yml", ".html", ".xml", ".log"}
INLINE_LIMIT = 40000

PAGE = """<!doctype html>
<html lang="zh"><head><meta charset="utf-8">
<title>__TITLE__</title>
<style>
:root{--bg:#0f1115;--panel:#171a21;--line:#2a2f3a;--fg:#e6e8ee;--dim:#9aa3b2;
--ok:#3fb950;--bad:#f85149;--accent:#58a6ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif}
header{padding:16px 24px;border-bottom:1px solid var(--line);display:flex;gap:20px;align-items:baseline;flex-wrap:wrap}
h1{font-size:16px;margin:0;font-weight:600}
.meta{color:var(--dim);font-size:12px}
nav{padding:0 24px;border-bottom:1px solid var(--line);display:flex;gap:6px}
nav button{background:none;border:none;border-bottom:2px solid transparent;color:var(--dim);padding:10px 12px;font:inherit;cursor:pointer}
nav button.on{color:var(--fg);border-bottom-color:var(--accent)}
main{padding:20px 24px 80px;max-width:1400px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:16px}
.card h2{font-size:14px;margin:0 0 6px}
.prompt{background:#0b0d11;border:1px solid var(--line);border-radius:8px;padding:10px;white-space:pre-wrap;color:#cfd6e4;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:12px}
.col h3{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim);margin:0 0 8px}
ul.exp{list-style:none;padding:0;margin:8px 0 0}
ul.exp li{padding:5px 0;border-top:1px dashed var(--line);font-size:13px}
.ok{color:var(--ok)} .bad{color:var(--bad)} .dim{color:var(--dim)}
.ev{color:var(--dim);font-size:12px;display:block;margin-top:2px}
pre{background:#0b0d11;border:1px solid var(--line);border-radius:8px;padding:10px;overflow:auto;max-height:420px;font-size:12px;margin:6px 0 0}
a{color:var(--accent)}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid var(--line);padding:7px 9px;text-align:left}
th{color:var(--dim);font-weight:500}
textarea{width:100%;min-height:64px;background:#0b0d11;color:var(--fg);border:1px solid var(--line);border-radius:8px;padding:9px;font:inherit;margin-top:10px}
footer{position:fixed;bottom:0;left:0;right:0;background:#0e1014;border-top:1px solid var(--line);padding:10px 24px;display:flex;gap:12px;align-items:center}
button.primary{background:var(--accent);color:#06121f;border:none;border-radius:7px;padding:8px 14px;font:inherit;font-weight:600;cursor:pointer}
details summary{cursor:pointer;color:var(--dim);font-size:12px}
</style></head><body>
<header><h1>__TITLE__</h1><span class="meta">__META__</span></header>
<nav><button class="on" data-tab="outputs">Outputs</button><button data-tab="bench">Benchmark</button></nav>
<main>
<section id="outputs">__OUTPUTS__</section>
<section id="bench" hidden>__BENCH__</section>
</main>
<footer><button class="primary" id="submit">Submit all reviews</button><span class="meta" id="status">反馈存在浏览器本地，点提交会下载 feedback.json</span></footer>
<script>
const KEY="skilleval:__SLUG__";
const state=JSON.parse(localStorage.getItem(KEY)||"{}");
document.querySelectorAll("textarea[data-run]").forEach(t=>{
  t.value=state[t.dataset.run]||t.dataset.prefill||"";
  t.addEventListener("input",()=>{state[t.dataset.run]=t.value;localStorage.setItem(KEY,JSON.stringify(state));});
});
document.querySelectorAll("nav button").forEach(b=>b.addEventListener("click",()=>{
  document.querySelectorAll("nav button").forEach(x=>x.classList.toggle("on",x===b));
  for(const id of ["outputs","bench"]) document.getElementById(id).hidden = id!==b.dataset.tab;
}));
document.getElementById("submit").addEventListener("click",()=>{
  const reviews=Object.entries(state).filter(([,v])=>v!==undefined)
    .map(([run_id,feedback])=>({run_id,feedback,timestamp:new Date().toISOString()}));
  const blob=new Blob([JSON.stringify({reviews,status:"complete"},null,2)],{type:"application/json"});
  const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download="feedback.json";a.click();
  document.getElementById("status").textContent=`已导出 ${reviews.length} 条反馈：把 feedback.json 放回本轮目录`;
});
</script></body></html>
"""


def esc(s):
    return html.escape(str(s), quote=True)


def _run_dirs(cfg_dir):
    if (cfg_dir / "grading.json").exists():
        return [cfg_dir]
    reps = sorted(d for d in cfg_dir.iterdir() if d.is_dir() and d.name.startswith("rep-"))
    return reps or [cfg_dir]


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def render_outputs(root, prev_root):
    evals = sorted(d for d in root.iterdir() if d.is_dir() and d.name.startswith("eval-"))
    if not evals:
        return '<div class="card"><p class="dim">没有找到 eval-* 目录。</p></div>'
    blocks = []
    for ed in evals:
        meta = load(ed / "eval_metadata.json") or {}
        prompt = meta.get("prompt") or ""
        assertions = meta.get("assertions") or []
        cols = []
        for cfg in CONFIGS:
            cdir = ed / cfg
            if not cdir.is_dir():
                continue
            for run in _run_dirs(cdir):
                grading = load(run / "grading.json") or {}
                timing = load(run / "timing.json") or {}
                outdir = run / "outputs"
                files = sorted(p for p in outdir.rglob("*") if p.is_file()) if outdir.is_dir() else []
                file_html = []
                for f in files:
                    rel = f.relative_to(root)
                    size = f.stat().st_size
                    if f.suffix.lower() in TEXT_EXT and size <= INLINE_LIMIT:
                        body = f.read_text(encoding="utf-8", errors="replace")
                        file_html.append(f"<details><summary>{esc(rel)} · {size}B</summary><pre>{esc(body)}</pre></details>")
                    else:
                        file_html.append(f'<div><a href="file://{esc(f)}">{esc(rel)}</a> <span class="dim">· {size}B</span></div>')
                if not files:
                    file_html.append('<p class="dim">（无产物）</p>')
                exps = grading.get("expectations") or []
                ghtml = []
                for e in exps:
                    mark = "✓" if e.get("passed") is True else ("✗" if e.get("passed") is False else "·")
                    cls = "ok" if e.get("passed") is True else ("bad" if e.get("passed") is False else "dim")
                    ghtml.append(f'<li><span class="{cls}">{mark}</span> {esc(e.get("text",""))}'
                                 f'<span class="ev">{esc(e.get("evidence",""))}</span></li>')
                if not exps:
                    ghtml.append('<li class="dim">（未评级）</li>')
                secs = timing.get("total_duration_seconds")
                if secs is None and timing.get("duration_ms") is not None:
                    secs = round(timing["duration_ms"] / 1000.0, 2)
                tok = timing.get("total_tokens")
                tmeta = " · ".join(x for x in [
                    f"{secs}s" if secs is not None else "",
                    f"{tok} tok" if tok is not None else "",
                ] if x)
                rep = "" if run == cdir else run.name
                head = f"{cfg} · {rep}" if rep else cfg
                col = [f'<div class="col"><h3>{esc(head)} <span class="dim">{esc(tmeta)}</span></h3>',
                       "".join(file_html),
                       f'<ul class="exp">{"".join(ghtml)}</ul>']
                if prev_root:
                    pdir = (prev_root / ed.name / cfg / run.name / "outputs") if run != cdir else (prev_root / ed.name / cfg / "outputs")
                    pfiles = sorted(p for p in pdir.rglob("*") if p.is_file()) if pdir.is_dir() else []
                    if pfiles:
                        inner = []
                        for f in pfiles:
                            if f.suffix.lower() in TEXT_EXT and f.stat().st_size <= INLINE_LIMIT:
                                inner.append(f"<details><summary>{esc(f.name)}</summary>"
                                             f"<pre>{esc(f.read_text(encoding='utf-8', errors='replace'))}</pre></details>")
                            else:
                                inner.append(f'<div><a href="file://{esc(f)}">{esc(f.name)}</a></div>')
                        col.append(f'<details><summary>上一轮产物（{len(pfiles)}）</summary>{"".join(inner)}</details>')
                run_id = f"{ed.name}-{cfg}" + (f"-{run.name}" if run != cdir else "")
                prefill = esc(_feedback_for(root, run_id))
                col.append(f'<textarea data-run="{esc(run_id)}" data-prefill="{prefill}" '
                           f'placeholder="这条的问题在哪 / 哪条断言其实不该过"></textarea></div>')
                cols.append("".join(col))
        name = meta.get("eval_name") or ed.name
        blocks.append(
            '<div class="card">'
            f'<h2>{esc(ed.name)} · {esc(name)}</h2>'
            f'<div class="prompt">{esc(prompt)}</div>'
            f'<div class="dim" style="margin-top:8px;font-size:12px">断言 {len(assertions)} 条</div>'
            f'<div class="cols">{"".join(cols)}</div></div>'
        )
    return "".join(blocks)


def _feedback_for(root, run_id):
    fb = load(root / "feedback.json") or {}
    for r in fb.get("reviews") or []:
        if r.get("run_id") == run_id:
            return r.get("feedback") or ""
    return ""


def render_bench(root):
    bench = load(root / "benchmark.json")
    if not bench:
        return ('<div class="card"><p class="dim">还没有 benchmark.json。先跑 '
                '<code>python3 scripts/aggregate.py &lt;iteration-dir&gt; --skill-name &lt;name&gt;</code>。</p></div>')
    confs = bench.get("configurations") or {}
    rows = []
    for cfg, s in confs.items():
        pr = s.get("pass_rate") or {}
        du = s.get("duration_s") or {}
        rows.append(f"<tr><td>{esc(cfg)}</td><td>{esc(s.get('runs'))}</td>"
                    f"<td>{esc(pr.get('mean'))} ± {esc(pr.get('stddev'))}</td>"
                    f"<td>{esc(du.get('mean'))} ± {esc(du.get('stddev'))}</td></tr>")
    delta = bench.get("delta") or {}
    per = []
    for r in bench.get("per_eval") or []:
        cells = "".join(f"<td>{'—' if r.get(c) is None else f'{r[c]:.2f}'}</td>" for c in confs)
        d = r.get("delta")
        per.append(f"<tr><td>{esc(r.get('eval'))}</td>{cells}<td>{'—' if d is None else f'{d:+.2f}'}</td></tr>")
    nd = bench.get("non_discriminating") or []
    nd_html = ("<div class='card'><h2>始终全过（无区分度）</h2><ul class='exp'>"
               + "".join(f"<li>{esc(a)}</li>" for a in nd) + "</ul></div>") if nd else ""
    head = "".join(f"<th>{esc(c)}</th>" for c in confs)
    delta_line = ""
    if delta:
        delta_line = (f"<p class='dim'>delta vs {esc(delta.get('baseline'))}："
                      f"pass_rate {esc(delta.get('pass_rate'))}，duration_s {esc(delta.get('duration_s'))}</p>")
    return (
        '<div class="card"><h2>汇总</h2>'
        '<table><tr><th>config</th><th>runs</th><th>pass_rate</th><th>duration_s</th></tr>'
        f'{"".join(rows)}</table>{delta_line}</div>'
        f'<div class="card"><h2>逐用例</h2><table><tr><th>eval</th>{head}<th>delta</th></tr>{"".join(per)}</table></div>'
        + nd_html
    )


def main(argv):
    ap = argparse.ArgumentParser(description="Render a static HTML eval report")
    ap.add_argument("iteration_dir")
    ap.add_argument("--skill-name", required=True)
    ap.add_argument("--out")
    ap.add_argument("--previous")
    ns = ap.parse_args(argv[1:])

    root = Path(ns.iteration_dir).expanduser().resolve()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 1
    prev = Path(ns.previous).expanduser().resolve() if ns.previous else None
    out = Path(ns.out).expanduser().resolve() if ns.out else root / "report.html"

    title = f"{ns.skill_name} · {root.name}"
    meta = f"生成于 {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    page = (PAGE
            .replace("__TITLE__", esc(title))
            .replace("__META__", esc(meta))
            .replace("__SLUG__", esc(f"{ns.skill_name}:{root.name}"))
            .replace("__OUTPUTS__", render_outputs(root, prev))
            .replace("__BENCH__", render_bench(root)))
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out}")
    print(f"open it with: open {out}" if sys.platform == "darwin" else f"open {out} in a browser")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
