#!/usr/bin/env python3
"""Zero-dependency matrix self-test for experiments/project-template/.

Renders 4 representative stack combinations into a temporary directory, then:
1. Verifies expected stack files exist (and unselected stack files do NOT exist).
2. Runs each rendered project's `scripts/check_repo.py` gate.
3. Tests each rendered `.githooks/commit-msg` against both a valid and an invalid commit message.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent / "template"

IF_BLOCK_RE = re.compile(r"\{%\s*if\s+([a-zA-Z0-9_]+)\s*%\}\n?(.*?)\{%\s*endif\s*%\}\n?", re.S)
PATH_IF_RE = re.compile(r"\{%\s*if\s+([a-zA-Z0-9_]+)\s*%\}(.*?)\{%\s*endif\s*%\}")
VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")

MATRIX: list[dict[str, object]] = [
    {
        "case": "python-only",
        "project_name": "Sample PyTool",
        "project_slug": "sample-pytool",
        "project_summary": "A minimal Python CLI tool.",
        "git_author_name": "test-author",
        "git_author_email": "test@example.com",
        "use_python": True,
        "use_go": False,
        "use_mygo": False,
        "use_ts_web": False,
        "ts_framework": "astro",
        "use_hybrid_bridge": False,
        "expect_present": ["pyproject.toml", ".python-version", "docs/guides/python.md"],
        "expect_absent": ["go.mod", "docs/guides/go.md", "docs/guides/ts-web.md", "docs/guides/hybrid-bridge.md"],
    },
    {
        "case": "go-mygo",
        "project_name": "Sample GoApp",
        "project_slug": "sample-goapp",
        "project_summary": "A zero-CGO Go + MyGo desktop and CLI tool.",
        "git_author_name": "test-author",
        "git_author_email": "test@example.com",
        "use_python": False,
        "use_go": True,
        "use_mygo": True,
        "use_ts_web": False,
        "ts_framework": "astro",
        "use_hybrid_bridge": False,
        "expect_present": ["go.mod", "docs/guides/go.md"],
        "expect_absent": ["pyproject.toml", "docs/guides/python.md", "docs/guides/ts-web.md"],
    },
    {
        "case": "ts-astro",
        "project_name": "Sample Site",
        "project_slug": "sample-site",
        "project_summary": "A static Astro portfolio site.",
        "git_author_name": "test-author",
        "git_author_email": "test@example.com",
        "use_python": False,
        "use_go": False,
        "use_mygo": False,
        "use_ts_web": True,
        "ts_framework": "astro",
        "use_hybrid_bridge": False,
        "expect_present": ["docs/guides/ts-web.md"],
        "expect_absent": ["pyproject.toml", "go.mod", "docs/guides/hybrid-bridge.md"],
    },
    {
        "case": "python-vue-hybrid",
        "project_name": "Sample Hybrid",
        "project_slug": "sample-hybrid",
        "project_summary": "A Python + Vue 3 hybrid desktop app.",
        "git_author_name": "test-author",
        "git_author_email": "test@example.com",
        "use_python": True,
        "use_go": False,
        "use_mygo": False,
        "use_ts_web": True,
        "ts_framework": "vue",
        "use_hybrid_bridge": True,
        "expect_present": [
            "pyproject.toml",
            "docs/guides/python.md",
            "docs/guides/ts-web.md",
            "docs/guides/hybrid-bridge.md",
        ],
        "expect_absent": ["go.mod", "docs/guides/go.md"],
    },
    {
        "case": "ts-react",
        "project_name": "Sample ReactApp",
        "project_slug": "sample-reactapp",
        "project_summary": "A React + Vite TypeScript web app.",
        "git_author_name": "test-author",
        "git_author_email": "test@example.com",
        "use_python": False,
        "use_go": False,
        "use_mygo": False,
        "use_ts_web": True,
        "ts_framework": "react",
        "use_hybrid_bridge": False,
        "expect_present": ["docs/guides/ts-web.md"],
        "expect_absent": ["pyproject.toml", "go.mod", "docs/guides/hybrid-bridge.md"],
    },
]


def render_text(text: str, ctx: dict[str, object]) -> str:
    def _if_repl(match: re.Match[str]) -> str:
        key, body = match.group(1), match.group(2)
        return body if bool(ctx.get(key)) else ""

    out = IF_BLOCK_RE.sub(_if_repl, text)
    return VAR_RE.sub(lambda m: str(ctx.get(m.group(1), "")), out)


def resolve_rel_path(rel: Path, ctx: dict[str, object]) -> Path | None:
    parts: list[str] = []
    for part in rel.parts:
        name = part[:-6] if part.endswith(".jinja") else part
        rendered = PATH_IF_RE.sub(lambda m: m.group(2) if bool(ctx.get(m.group(1))) else "", name)
        rendered = VAR_RE.sub(lambda m: str(ctx.get(m.group(1), "")), rendered)
        if not rendered:
            return None
        parts.append(rendered)
    return Path(*parts)


def render_case(ctx: dict[str, object], dest: Path) -> None:
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATE_DIR)
        target_rel = resolve_rel_path(rel, ctx)
        if target_rel is None:
            continue
        target = dest / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        content = src.read_text(encoding="utf-8")
        target.write_text(render_text(content, ctx), encoding="utf-8")


def verify_case(ctx: dict[str, object], root: Path) -> list[str]:
    issues: list[str] = []
    case = str(ctx["case"])

    for rel in ctx["expect_present"]:  # type: ignore[union-attr]
        if not (root / str(rel)).is_file():
            issues.append(f"[{case}] expected file missing: {rel}")
    for rel in ctx["expect_absent"]:  # type: ignore[union-attr]
        if (root / str(rel)).exists():
            issues.append(f"[{case}] unexpected file present: {rel}")

    res = subprocess.run(
        [sys.executable, "scripts/check_repo.py"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        issues.append(f"[{case}] check_repo.py failed: {res.stdout} {res.stderr}")

    hook = root / ".githooks" / "commit-msg"
    env = {"GIT_AUTHOR_NAME": str(ctx["git_author_name"]), "GIT_AUTHOR_EMAIL": str(ctx["git_author_email"])}

    good_msg = root / ".good_msg"
    good_msg.write_text("feat(core): 初始化项目骨架\n", encoding="utf-8")
    good_res = subprocess.run([sys.executable, str(hook), str(good_msg)], cwd=root, env=env, capture_output=True, text=True)
    if good_res.returncode != 0:
        issues.append(f"[{case}] commit-msg rejected valid message: {good_res.stderr}")

    bad_msg = root / ".bad_msg"
    bad_msg.write_text("update stuff.\n", encoding="utf-8")
    bad_res = subprocess.run([sys.executable, str(hook), str(bad_msg)], cwd=root, env=env, capture_output=True, text=True)
    if bad_res.returncode == 0:
        issues.append(f"[{case}] commit-msg failed to reject invalid message")

    item_cli = root / "scripts" / "item.py"
    steps = [
        (["new", "sample-task", "--title", "测试条目", "--with-brief", "--json"], 0),
        (["list", "--ready", "--json"], 0),
        (["update", "1", "--status", "pending-approval", "--json"], 0),
        (["comment", "sample-task", "完成初版验证", "--json"], 0),
        (["approvals", "--json"], 0),
        (["update", "1", "--status", "resolved", "--json"], 0),
        (["intake", "--json"], 0),
        (["doctor", "--json"], 0),
        (["archive", "1", "--json"], 2),
        (["archive", "1", "--record", "docs/records/v0.1.0.md", "--json"], 0),
        (["new", "trivial-note", "--title", "临时草稿", "--json"], 0),
        (["archive", "2", "--no-record", "--reason", "纯杂项无需冷存档", "--json"], 0),
    ]
    for cli_args, expect_rc in steps:
        r = subprocess.run([sys.executable, str(item_cli), *cli_args], cwd=root, capture_output=True, text=True)
        if r.returncode != expect_rc:
            issues.append(f"[{case}] item.py {' '.join(cli_args)} rc={r.returncode}: {r.stdout} {r.stderr}")

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Render and validate all 4 project-template stack combinations.")
    parser.parse_args()

    all_issues: list[str] = []
    with tempfile.TemporaryDirectory(prefix="project-template-test-") as tmp:
        tmp_path = Path(tmp)
        for ctx in MATRIX:
            case_dir = tmp_path / str(ctx["case"])
            case_dir.mkdir(parents=True, exist_ok=True)
            render_case(ctx, case_dir)
            all_issues.extend(verify_case(ctx, case_dir))

    if all_issues:
        print(f"FAIL: {len(all_issues)} template issue(s) found:")
        for item in all_issues:
            print(f"  - {item}")
        return 1

    print(f"PASS: rendered and verified all {len(MATRIX)} stack combinations + check_repo + commit-msg gates.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
