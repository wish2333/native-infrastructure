#!/usr/bin/env python3
"""Zero-dependency matrix self-test for templates/project-template/.

Renders 6 representative stack combinations into a temporary directory, then:
1. Verifies expected stack files exist (and unselected stack files do NOT exist).
2. Verifies `PROJECT.yaml` slow-change blocks and `item.py snapshot --json` output.
3. Runs each rendered project's `scripts/check_repo.py --with-doctor` gate (including orphan detection)
   and checks the rendered gate script parses with Python 3.9 grammar.
4. Tests each rendered `.githooks/commit-msg` against both a valid and an invalid commit message.
5. Probes the universal gates (markdown code links, env-file, plaintext secret, binary DB,
   compose env parity and config JSON syntax) with temporary counterexamples and positive fixtures.
6. Verifies the optional docker-companion package: rendered `verify_companion.py` Python 3.9 AST,
   `--check-env` positive/negative cases, manifest exit code 2 cases and `--check-remote --dry-run`.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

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
        "use_docker_companion": False,
        "companion_deploy_mode": "remote-ssh",
        "expect_present": ["pyproject.toml", ".python-version", "docs/guides/python.md"],
        "expect_absent": [
            "go.mod",
            "docs/guides/go.md",
            "docs/guides/ts-web.md",
            "docs/guides/hybrid-bridge.md",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
            "deploy/companion-manifest.example.json",
            "docs/guides/docker-companion.md",
            "scripts/verify_companion.py",
            "deploy",
        ],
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
        "use_docker_companion": False,
        "companion_deploy_mode": "remote-ssh",
        "expect_present": ["go.mod", "docs/guides/go.md"],
        "expect_absent": [
            "pyproject.toml",
            "docs/guides/python.md",
            "docs/guides/ts-web.md",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
            "deploy/companion-manifest.example.json",
            "docs/guides/docker-companion.md",
            "scripts/verify_companion.py",
            "deploy",
        ],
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
        "use_docker_companion": False,
        "companion_deploy_mode": "remote-ssh",
        "expect_present": ["docs/guides/ts-web.md"],
        "expect_absent": [
            "pyproject.toml",
            "go.mod",
            "docs/guides/hybrid-bridge.md",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
            "deploy/companion-manifest.example.json",
            "docs/guides/docker-companion.md",
            "scripts/verify_companion.py",
            "deploy",
        ],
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
        "use_docker_companion": False,
        "companion_deploy_mode": "remote-ssh",
        "expect_present": [
            "pyproject.toml",
            "docs/guides/python.md",
            "docs/guides/ts-web.md",
            "docs/guides/hybrid-bridge.md",
        ],
        "expect_absent": [
            "go.mod",
            "docs/guides/go.md",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
            "deploy/companion-manifest.example.json",
            "docs/guides/docker-companion.md",
            "scripts/verify_companion.py",
            "deploy",
        ],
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
        "use_docker_companion": False,
        "companion_deploy_mode": "remote-ssh",
        "expect_present": ["docs/guides/ts-web.md"],
        "expect_absent": [
            "pyproject.toml",
            "go.mod",
            "docs/guides/hybrid-bridge.md",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
            "deploy/companion-manifest.example.json",
            "docs/guides/docker-companion.md",
            "scripts/verify_companion.py",
            "deploy",
        ],
    },
    {
        "case": "python-docker-companion",
        "project_name": "Sample Companion",
        "project_slug": "sample-companion",
        "project_summary": "A Python project with a docker-companion service.",
        "git_author_name": "test-author",
        "git_author_email": "test@example.com",
        "use_python": True,
        "use_go": False,
        "use_mygo": False,
        "use_ts_web": False,
        "ts_framework": "astro",
        "use_hybrid_bridge": False,
        "use_docker_companion": True,
        "companion_deploy_mode": "remote-ssh",
        "expect_present": [
            "pyproject.toml",
            ".python-version",
            "docs/guides/python.md",
            "deploy/docker-compose.yml",
            "deploy/.env.example",
            "deploy/companion-manifest.example.json",
            "docs/guides/docker-companion.md",
            "scripts/verify_companion.py",
        ],
        "expect_absent": [
            "go.mod",
            "docs/guides/go.md",
            "docs/guides/ts-web.md",
            "docs/guides/hybrid-bridge.md",
        ],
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

    for common_rel in (".scratch/ITEM.TEMPLATE.md", ".scratch/BRIEF.TEMPLATE.md", ".scratch/SPEC.TEMPLATE.md"):
        if not (root / common_rel).is_file():
            issues.append(f"[{case}] expected scratch template missing: {common_rel}")

    project_yaml = (root / "PROJECT.yaml").read_text(encoding="utf-8")
    for block in ("repository:", "deployment:"):
        if block not in project_yaml:
            issues.append(f"[{case}] PROJECT.yaml missing slow-change block: {block}")
    if ctx.get("use_docker_companion"):
        if "docker-companion" not in project_yaml:
            issues.append(f"[{case}] PROJECT.yaml missing docker-companion stack marker")
    elif "docker-companion" in project_yaml:
        issues.append(f"[{case}] PROJECT.yaml unexpectedly mentions docker-companion")

    agents_raw = (root / "AGENTS.md").read_bytes()
    agents_lines = len(agents_raw.decode("utf-8", errors="replace").splitlines())
    if len(agents_raw) > 4096 or agents_lines > 120:
        issues.append(f"[{case}] AGENTS.md exceeds budget: {agents_lines} lines / {len(agents_raw)} bytes")

    gate_script = root / "scripts" / "check_repo.py"
    try:
        ast.parse(
            gate_script.read_text(encoding="utf-8"),
            filename=str(gate_script),
            feature_version=(3, 9),
        )
    except SyntaxError as exc:
        issues.append(f"[{case}] rendered scripts/check_repo.py fails Python 3.9 ast.parse: {exc}")

    companion_script = root / "scripts" / "verify_companion.py"
    if companion_script.is_file():
        try:
            ast.parse(
                companion_script.read_text(encoding="utf-8"),
                filename=str(companion_script),
                feature_version=(3, 9),
            )
        except SyntaxError as exc:
            issues.append(f"[{case}] rendered scripts/verify_companion.py fails Python 3.9 ast.parse: {exc}")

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
        (["new", "sample-task", "--title", "测试条目", "--with-brief", "--with-spec", "--json"], 0),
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
        if cli_args[0] == "new" and "--with-spec" in cli_args and r.returncode == 0:
            if not (root / ".scratch" / "sample-task" / "spec.md").is_file():
                issues.append(f"[{case}] item.py new --with-spec did not create spec.md")

    # Verify subtask parsing supports both new Subtasks heading and legacy Tickets heading.
    legacy_dir = root / ".scratch" / "legacy-subtasks"
    legacy_dir.mkdir(parents=True, exist_ok=True)
    (legacy_dir / "ITEM.md").write_text(
        "# #099 Legacy Heading\n\n- **ID**: `#099`\n- **Status**: `open`\n\n## 3. 子任务拆解（Tickets）\n\n- [x] `01` — done\n- [ ] `02` — todo\n",
        encoding="utf-8",
    )
    legacy_show = subprocess.run(
        [sys.executable, str(item_cli), "show", "legacy-subtasks", "--json"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if legacy_show.returncode != 0:
        issues.append(f"[{case}] item.py show legacy-subtasks failed: {legacy_show.stdout} {legacy_show.stderr}")
    else:
        legacy_data = json.loads(legacy_show.stdout).get("data", {})
        if legacy_data.get("tasks_done") != 1 or legacy_data.get("tasks_total") != 2:
            issues.append(f"[{case}] legacy Tickets subtask parsing mismatch: {legacy_data}")
    shutil.rmtree(legacy_dir)

    snap = subprocess.run(
        [sys.executable, str(item_cli), "snapshot", "--json"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if snap.returncode != 0:
        issues.append(f"[{case}] item.py snapshot --json rc={snap.returncode}: {snap.stdout} {snap.stderr}")
    else:
        try:
            payload = json.loads(snap.stdout)
        except json.JSONDecodeError as exc:
            issues.append(f"[{case}] item.py snapshot --json invalid JSON: {exc}")
        else:
            data = payload.get("data") if isinstance(payload, dict) else None
            if not (isinstance(payload, dict) and payload.get("ok") is True):
                issues.append(f"[{case}] item.py snapshot --json ok != true: {snap.stdout}")
            if not isinstance(data, dict):
                issues.append(f"[{case}] item.py snapshot --json missing data object")
            else:
                for key in ("git", "items", "latest_record", "project_yaml_exists"):
                    if key not in data:
                        issues.append(f"[{case}] item.py snapshot --json missing key: {key}")
                if data.get("project_yaml_exists") is not True:
                    issues.append(f"[{case}] item.py snapshot --json expected project_yaml_exists=true")
                git_data = data.get("git")
                if not isinstance(git_data, dict) or "worktrees" not in git_data:
                    issues.append(f"[{case}] item.py snapshot --json git object incomplete")

    doctor_ok = subprocess.run(
        [sys.executable, "scripts/check_repo.py", "--with-doctor"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if doctor_ok.returncode != 0:
        issues.append(
            f"[{case}] check_repo.py --with-doctor failed before orphan: {doctor_ok.stdout} {doctor_ok.stderr}"
        )

    orphan = root / ".scratch" / "orphan"
    orphan.mkdir(parents=True, exist_ok=True)
    (orphan / "tmp.txt").write_text("orphan\n", encoding="utf-8")

    doctor_fail = subprocess.run(
        [sys.executable, "scripts/check_repo.py", "--with-doctor"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if doctor_fail.returncode == 0:
        issues.append(f"[{case}] check_repo.py --with-doctor failed to detect orphan .scratch dir")
    elif "ITEM.md" not in doctor_fail.stdout:
        issues.append(f"[{case}] check_repo.py --with-doctor missing doctor issue output: {doctor_fail.stdout}")

    plain_with_orphan = subprocess.run(
        [sys.executable, "scripts/check_repo.py"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if plain_with_orphan.returncode != 0:
        issues.append(
            f"[{case}] check_repo.py without --with-doctor changed behavior: {plain_with_orphan.stdout} {plain_with_orphan.stderr}"
        )

    shutil.rmtree(orphan)
    doctor_clean = subprocess.run(
        [sys.executable, "scripts/check_repo.py", "--with-doctor"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if doctor_clean.returncode != 0:
        issues.append(
            f"[{case}] check_repo.py --with-doctor failed after cleanup: {doctor_clean.stdout} {doctor_clean.stderr}"
        )

    return issues


def _run_check_repo(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/check_repo.py"],
        cwd=root,
        capture_output=True,
        text=True,
    )


def _write_files(root: Path, files: dict[str, object]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(str(content), encoding="utf-8")


def _compose_text(service_extra: str) -> str:
    body = "services:\n  app:\n    image: example/app:latest\n"
    if service_extra:
        body += service_extra
        if not body.endswith("\n"):
            body += "\n"
    return body


def check_gate_probes(base_root: Path, work_root: Path) -> list[str]:
    issues: list[str] = []
    base_res = _run_check_repo(base_root)
    if base_res.returncode != 0:
        return [f"[gates] base rendered project failed check_repo.py: {base_res.stdout} {base_res.stderr}"]

    work_root.mkdir(parents=True, exist_ok=True)

    def probe(
        name: str,
        files: dict[str, object],
        expect_rc: int,
        contains: tuple[str, ...] = (),
        excludes: tuple[str, ...] = (),
        regexes: tuple[str, ...] = (),
    ) -> None:
        root = work_root / name
        shutil.copytree(base_root, root)
        _write_files(root, files)
        res = _run_check_repo(root)
        output = res.stdout + res.stderr
        if res.returncode != expect_rc:
            issues.append(f"[gates/{name}] expected rc={expect_rc}, got {res.returncode}: {output.strip()}")
        for snippet in contains:
            if snippet not in output:
                issues.append(f"[gates/{name}] expected output containing {snippet!r}: {output.strip()}")
        for snippet in excludes:
            if snippet in output:
                issues.append(f"[gates/{name}] unexpected output containing {snippet!r}: {output.strip()}")
        for pattern in regexes:
            if not re.search(pattern, output):
                issues.append(f"[gates/{name}] expected output matching /{pattern}/: {output.strip()}")

    gitignore_text = (base_root / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        "*.sqlite",
        "*.sqlite3",
        "*.db",
        "*.sqlite3-wal",
        "*.sqlite3-shm",
        "*.db-wal",
        "*.db-shm",
        "*.db-journal",
        "!tests/fixtures/*.sqlite",
        "!tests/fixtures/*.sqlite3",
        "!tests/fixtures/*.db",
        "config/*.local.json",
        "deploy/companion-manifest.json",
    ):
        if pattern not in gitignore_text:
            issues.append(f"[gates/gitignore] missing pattern {pattern!r}")

    code_links_md = "\n".join(
        [
            "# Code Links",
            "",
            "Fenced block:",
            "",
            "```markdown",
            "[missing-fenced](missing-fenced.md)",
            "```",
            "",
            "Inline code: `[missing-inline](missing-inline.md)`.",
            "",
        ]
    )
    probe("markdown-code-links-ok", {"docs/code-links.md": code_links_md}, 0)

    mixed_links_md = "\n".join(
        [
            "# Mixed Links",
            "",
            "```text",
            "[missing-fenced](missing-fenced.md)",
            "```",
            "",
            "Inline `[missing-inline](missing-inline.md)` and real [broken](missing-target.md).",
            "",
        ]
    )
    probe(
        "markdown-broken-link",
        {"docs/mixed-links.md": mixed_links_md},
        1,
        contains=("broken relative link", "missing-target.md"),
        excludes=("missing-fenced.md", "missing-inline.md"),
    )

    probe("env-file-blocked", {".env": "DEMO=1\n"}, 1, contains=(".env [env-file-committed]",))
    probe(
        "env-file-production-blocked",
        {"deploy/.env.production": "DEMO=1\n"},
        1,
        contains=("deploy/.env.production [env-file-committed]",),
    )
    probe(
        "env-examples-allowed",
        {
            ".env.example": "DEMO=1\n",
            ".env.sample": "DEMO=1\n",
            ".env.template": "DEMO=1\n",
        },
        0,
    )

    sample_val = "".join(("AbCdEf", "123456", "7890", "XyZa"))
    probe(
        "secret-github-token-blocked",
        {"docs/deploy-notes.md": "GITHUB_TOKEN=" + sample_val + "\n"},
        1,
        contains=("[plaintext-env-secret]", "GITHUB_TOKEN"),
    )
    probe(
        "secret-db-password-blocked",
        {"notes/app.txt": "DB_PASSWORD=" + sample_val + "\n"},
        1,
        contains=("[plaintext-env-secret]", "DB_PASSWORD"),
    )
    probe(
        "secret-placeholder-allowed",
        {"docs/placeholder.md": "TOKEN=REPLACE_ME_WITH_REAL_VALUE_123456\n"},
        0,
    )
    probe(
        "secret-tests-skipped",
        {
            "tests/test_sample.py": (
                "GITHUB_TOKEN=" + sample_val + "\nDB_PASSWORD=" + sample_val + "\n"
            )
        },
        0,
    )

    sqlite_header = b"SQLite format 3\x00" + b"\x00" * 32
    probe(
        "binary-db-wal-blocked",
        {"data/app.sqlite3-wal": b"\x00\x01\x02\x03"},
        1,
        contains=("[binary-db-committed]", "data/app.sqlite3-wal"),
    )
    probe(
        "binary-db-sqlite-blocked",
        {"data/app.sqlite": sqlite_header},
        1,
        contains=("[binary-db-committed]", "data/app.sqlite"),
    )
    probe("binary-db-fixture-allowed", {"tests/fixtures/sample.sqlite": sqlite_header}, 0)

    def compose_probe(
        name: str,
        service_extra: str,
        env_example: str,
        expect_rc: int,
        contains: tuple[str, ...] = (),
        excludes: tuple[str, ...] = (),
    ) -> None:
        probe(
            name,
            {
                "deploy/docker-compose.yml": _compose_text(service_extra),
                "deploy/.env.example": env_example,
            },
            expect_rc,
            contains=contains,
            excludes=excludes,
        )

    compose_probe(
        "compose-undeclared-var",
        "    environment:\n      - MISSING_VAR=${MISSING_VAR:?must be set}\n",
        "DECLARED=1\n",
        1,
        contains=("[compose-env-parity]", "MISSING_VAR"),
    )
    compose_probe(
        "compose-duplicate-env-key",
        "    env_file:\n      - .env\n    environment:\n      - API_TOKEN=${API_TOKEN}\n",
        "API_TOKEN=REPLACE_ME_WITH_REAL_VALUE_123456\n",
        1,
        contains=("[compose-env-parity]", "API_TOKEN", "duplicated"),
    )
    compose_probe(
        "compose-environment-without-env-file-ok",
        "    environment:\n      - API_TOKEN=${API_TOKEN}\n",
        "API_TOKEN=REPLACE_ME_WITH_REAL_VALUE_123456\n",
        0,
    )

    user_path = "/" + "Users/" + "demo"
    home_path = "/" + "home/" + "demo"
    compose_probe(
        "compose-volume-short-absolute",
        "    volumes:\n      - " + user_path + "/data:/data\n",
        "",
        1,
        contains=("[compose-env-parity]", user_path),
    )
    compose_probe(
        "compose-volume-short-parent",
        "    volumes:\n      - ../shared:/data\n",
        "",
        1,
        contains=("[compose-env-parity]", "../shared"),
    )
    compose_probe(
        "compose-volume-long-absolute",
        "    volumes:\n      - type: bind\n        source: " + home_path + "/data\n        target: /data\n",
        "",
        1,
        contains=("[compose-env-parity]", home_path),
    )
    compose_probe(
        "compose-volume-long-parent",
        "    volumes:\n      - type: bind\n        source: ../shared\n        target: /data\n",
        "",
        1,
        contains=("[compose-env-parity]", "../shared"),
    )
    compose_probe(
        "compose-volume-parameterized-ok",
        "    volumes:\n"
        "      - ${DATA_ROOT:-/srv/app}:/data\n"
        "      - type: bind\n"
        "        source: ${DATA_ROOT:-/srv/app}\n"
        "        target: /data\n",
        "DATA_ROOT=/srv/app\n",
        0,
    )

    compose_probe(
        "compose-port-short-single",
        "    ports:\n      - \"9321\"\n",
        "",
        1,
        contains=("[compose-env-parity]", "9321"),
    )
    compose_probe(
        "compose-port-short-host",
        "    ports:\n      - \"8080:8080\"\n",
        "",
        1,
        contains=("[compose-env-parity]", "8080:8080"),
    )
    compose_probe(
        "compose-port-long-no-host-ip",
        "    ports:\n      - target: 9321\n        published: 9321\n",
        "",
        1,
        contains=("[compose-env-parity]", "9321"),
    )
    compose_probe(
        "compose-port-long-public-host",
        "    ports:\n      - target: 9321\n        published: 9321\n        host_ip: 0.0.0.0\n",
        "",
        1,
        contains=("[compose-env-parity]", "loopback"),
    )
    compose_probe(
        "compose-port-loopback-ok",
        "    ports:\n      - \"127.0.0.1:9321:9321\"\n      - \"[::1]:9322:9322\"\n",
        "",
        0,
    )
    compose_probe(
        "compose-port-env-bound-ok",
        "    ports:\n      - \"${BIND_HOST:-127.0.0.1}:9323:9323\"\n",
        "BIND_HOST=127.0.0.1\n",
        0,
    )
    compose_probe(
        "compose-port-long-loopback-ok",
        "    ports:\n      - target: 9324\n        published: 9324\n        host_ip: 127.0.0.1\n",
        "",
        0,
    )
    compose_probe(
        "compose-flow-port-single",
        '    ports: ["9321"]\n',
        "",
        1,
        contains=("[compose-env-parity]", "9321"),
    )
    compose_probe(
        "compose-flow-port-public",
        '    ports: ["0.0.0.0:8080:8080"]\n',
        "",
        1,
        contains=("[compose-env-parity]", "0.0.0.0:8080:8080"),
    )
    compose_probe(
        "compose-flow-port-mapping-blocked",
        "    ports: [{target: 9321, published: 9321}]\n",
        "",
        1,
        contains=("[compose-env-parity]", "loopback"),
    )
    compose_probe(
        "compose-flow-volume-absolute",
        '    volumes: ["/etc:/etc"]\n',
        "",
        1,
        contains=("[compose-env-parity]", "/etc"),
    )
    compose_probe(
        "compose-flow-loopback-ok",
        '    ports: ["127.0.0.1:9321:9321", "[::1]:9322:9322"]\n',
        "",
        0,
    )
    compose_probe(
        "compose-flow-parameterized-ok",
        '    ports: ["${BIND_HOST:-127.0.0.1}:${APP_PORT:-8080}:8080"]\n'
        '    volumes: ["${DATA_ROOT:-/srv/app}/data:/data"]\n',
        "BIND_HOST=127.0.0.1\nAPP_PORT=8080\nDATA_ROOT=/srv/app\n",
        0,
    )
    compose_probe(
        "compose-flow-mapping-ok",
        '    ports: ["127.0.0.1:9321:9321", '
        "{target: 9324, published: 9324, host_ip: 127.0.0.1}]\n"
        '    volumes: [{type: bind, source: "${DATA_ROOT:-/srv/app}/data", target: /data}]\n',
        "DATA_ROOT=/srv/app\n",
        0,
    )

    probe("config-json-valid", {"config/settings.json": '{"mode": "demo", "retries": 3}\n'}, 0)
    probe(
        "config-json-invalid",
        {"config/broken.json": '{\n  "mode": "demo",\n  "retries": 3,\n}\n'},
        1,
        contains=("[config-json]",),
        regexes=(r"config/broken\.json:\d+:\d+ \[config-json\]",),
    )
    return issues


def _run_verify(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/verify_companion.py", *args],
        cwd=root,
        capture_output=True,
        text=True,
    )


def check_companion_probes(base_root: Path, work_root: Path) -> list[str]:
    issues: list[str] = []
    baseline = _run_verify(base_root, "--check-env")
    if baseline.returncode != 0:
        return [
            f"[companion] baseline --check-env failed rc={baseline.returncode}: "
            f"{baseline.stdout} {baseline.stderr}"
        ]
    example_flag = _run_verify(base_root, "--check-env", "--env-file", "deploy/.env.example")
    if example_flag.returncode != 0:
        issues.append(
            f"[companion] --check-env --env-file failed: {example_flag.stdout} {example_flag.stderr}"
        )
    dry_run = _run_verify(
        base_root,
        "--check-remote",
        "--manifest",
        "deploy/companion-manifest.example.json",
        "--dry-run",
    )
    if dry_run.returncode != 0 or "DRY-RUN" not in dry_run.stdout:
        issues.append(
            f"[companion] --check-remote --dry-run failed rc={dry_run.returncode}: "
            f"{dry_run.stdout} {dry_run.stderr}"
        )

    work_root.mkdir(parents=True, exist_ok=True)

    def probe(
        name: str,
        mutate: Callable[[Path], None],
        args: list[str],
        expect_rc: int,
        contains: tuple[str, ...] = (),
    ) -> None:
        root = work_root / name
        shutil.copytree(base_root, root)
        mutate(root)
        res = _run_verify(root, *args)
        output = res.stdout + res.stderr
        if res.returncode != expect_rc:
            issues.append(
                f"[companion/{name}] expected rc={expect_rc}, got {res.returncode}: {output.strip()}"
            )
        for snippet in contains:
            if snippet not in output:
                issues.append(
                    f"[companion/{name}] expected output containing {snippet!r}: {output.strip()}"
                )

    def noop(root: Path) -> None:
        del root

    def write_compliant_env(root: Path) -> None:
        example = (root / "deploy" / ".env.example").read_text(encoding="utf-8")
        (root / "deploy" / ".env").write_text(example, encoding="utf-8")

    probe(
        "compliant-dotenv-ok",
        write_compliant_env,
        ["--check-env", "--env-file", "deploy/.env"],
        0,
    )
    probe(
        "compliant-dotenv-default-ok",
        write_compliant_env,
        ["--check-env"],
        0,
    )

    def write_real_manifest(root: Path) -> None:
        example = (root / "deploy" / "companion-manifest.example.json")
        data = json.loads(example.read_text(encoding="utf-8"))
        data["required_env_keys"] = data["required_env_keys"] + ["EXTRA_REQUIRED_KEY"]
        (root / "deploy" / "companion-manifest.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    probe(
        "real-manifest-precedence",
        write_real_manifest,
        ["--check-env"],
        1,
        contains=("missing required key", "EXTRA_REQUIRED_KEY"),
    )

    def drop_required_key(root: Path) -> None:
        path = root / "deploy" / ".env.example"
        lines = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if not line.strip().startswith("API_TOKEN=")
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    probe(
        "missing-required-key",
        drop_required_key,
        ["--check-env"],
        1,
        contains=("missing required key", "API_TOKEN"),
    )

    def replace_ports(root: Path, replacement: str) -> None:
        path = root / "deploy" / "docker-compose.yml"
        text = path.read_text(encoding="utf-8")
        old = '    ports:\n      - "${BIND_HOST:-127.0.0.1}:${APP_PORT:-8080}:8080"\n'
        path.write_text(text.replace(old, replacement), encoding="utf-8")

    def single_port(root: Path) -> None:
        replace_ports(root, '    ports:\n      - "9321"\n')

    probe("port-short-single", single_port, ["--check-env"], 1, contains=("loopback", "9321"))

    def long_port_no_host_ip(root: Path) -> None:
        replace_ports(
            root,
            "    ports:\n      - target: 9321\n        published: 9321\n",
        )

    probe(
        "port-long-no-host-ip",
        long_port_no_host_ip,
        ["--check-env"],
        1,
        contains=("loopback", "9321"),
    )

    def long_port_public_host(root: Path) -> None:
        replace_ports(
            root,
            "    ports:\n      - target: 9321\n        published: 9321\n        host_ip: 0.0.0.0\n",
        )

    probe(
        "port-long-public-host",
        long_port_public_host,
        ["--check-env"],
        1,
        contains=("loopback", "9321"),
    )

    def flow_ports(literal: str) -> Callable[[Path], None]:
        def mutate(root: Path) -> None:
            path = root / "deploy" / "docker-compose.yml"
            text = path.read_text(encoding="utf-8")
            old = '    ports:\n      - "${BIND_HOST:-127.0.0.1}:${APP_PORT:-8080}:8080"\n'
            path.write_text(text.replace(old, "    ports: " + literal + "\n"), encoding="utf-8")

        return mutate

    def flow_volumes(literal: str) -> Callable[[Path], None]:
        def mutate(root: Path) -> None:
            path = root / "deploy" / "docker-compose.yml"
            text = path.read_text(encoding="utf-8")
            old = '    volumes:\n      - "${DATA_ROOT:-/srv/sample-companion}/data:/data"\n'
            path.write_text(
                text.replace(old, "    volumes: " + literal + "\n"),
                encoding="utf-8",
            )

        return mutate

    probe(
        "flow-port-single",
        flow_ports('["9321"]'),
        ["--check-env"],
        1,
        contains=("loopback", "9321"),
    )
    probe(
        "flow-port-public",
        flow_ports('["0.0.0.0:8080:8080"]'),
        ["--check-env"],
        1,
        contains=("loopback", "0.0.0.0:8080:8080"),
    )
    probe(
        "flow-port-mapping-blocked",
        flow_ports("[{target: 9321, published: 9321}]"),
        ["--check-env"],
        1,
        contains=("loopback", "9321"),
    )
    probe(
        "flow-volume-absolute",
        flow_volumes('["/etc:/etc"]'),
        ["--check-env"],
        1,
        contains=("host volume path", "/etc"),
    )
    probe(
        "flow-loopback-ok",
        flow_ports('["127.0.0.1:9321:9321", "[::1]:9322:9322"]'),
        ["--check-env"],
        0,
    )

    def flow_parameterized_ok(root: Path) -> None:
        flow_ports('["${BIND_HOST:-127.0.0.1}:${APP_PORT:-8080}:8080"]')(root)
        flow_volumes('["${DATA_ROOT:-/srv/sample-companion}/data:/data"]')(root)

    probe("flow-parameterized-ok", flow_parameterized_ok, ["--check-env"], 0)

    def flow_mapping_ok(root: Path) -> None:
        flow_ports(
            '["127.0.0.1:9321:9321", '
            "{target: 9324, published: 9324, host_ip: 127.0.0.1}]"
        )(root)
        flow_volumes(
            '[{type: bind, source: "${DATA_ROOT:-/srv/sample-companion}/data", target: /data}]'
        )(root)

    probe("flow-mapping-ok", flow_mapping_ok, ["--check-env"], 0)

    def add_duplicate_environment(root: Path) -> None:
        path = root / "deploy" / "docker-compose.yml"
        text = path.read_text(encoding="utf-8")
        replacement = (
            "    env_file: [.env]\n"
            "    environment:\n"
            "      - APP_PORT=${APP_PORT}\n"
        )
        path.write_text(text.replace("    env_file: [.env]\n", replacement), encoding="utf-8")

    probe(
        "duplicate-env-key",
        add_duplicate_environment,
        ["--check-env"],
        1,
        contains=("duplicated", "APP_PORT"),
    )

    def environment_without_env_file(root: Path) -> None:
        path = root / "deploy" / "docker-compose.yml"
        text = path.read_text(encoding="utf-8")
        replacement = "    environment:\n      - APP_PORT=${APP_PORT}\n"
        path.write_text(text.replace("    env_file: [.env]\n", replacement), encoding="utf-8")

    probe("environment-without-env-file-ok", environment_without_env_file, ["--check-env"], 0)

    sample_val = "".join(("AbCdEf", "123456", "7890", "XyZa"))

    def set_real_token(root: Path) -> None:
        path = root / "deploy" / ".env.example"
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace("API_TOKEN=REPLACE_ME_WITH_REAL_TOKEN", "API_TOKEN=" + sample_val),
            encoding="utf-8",
        )

    probe(
        "plaintext-secret",
        set_real_token,
        ["--check-env"],
        1,
        contains=("placeholder", "API_TOKEN"),
    )

    def set_absolute_volume(root: Path) -> None:
        path = root / "deploy" / "docker-compose.yml"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            '      - "${DATA_ROOT:-/srv/sample-companion}/data:/data"',
            "      - /srv/app/data:/data",
        )
        path.write_text(text, encoding="utf-8")

    probe(
        "volume-absolute-path",
        set_absolute_volume,
        ["--check-env"],
        1,
        contains=("host volume path", "/srv/app/data"),
    )

    probe(
        "manifest-missing-explicit",
        noop,
        ["--check-env", "--manifest", "deploy/no-such-manifest.json"],
        2,
        contains=("manifest",),
    )

    def write_broken_manifest(root: Path) -> None:
        (root / "deploy" / "broken-manifest.json").write_text("{broken json\n", encoding="utf-8")

    probe(
        "manifest-broken-json",
        write_broken_manifest,
        ["--check-env", "--manifest", "deploy/broken-manifest.json"],
        2,
        contains=("manifest",),
    )
    probe(
        "remote-manifest-missing",
        noop,
        ["--check-remote", "--dry-run", "--manifest", "deploy/no-such-manifest.json"],
        2,
        contains=("manifest",),
    )
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render and validate all 6 project-template stack combinations plus universal gate probes."
    )
    parser.parse_args()

    all_issues: list[str] = []
    with tempfile.TemporaryDirectory(prefix="project-template-test-") as tmp:
        tmp_path = Path(tmp)
        for ctx in MATRIX:
            case_dir = tmp_path / str(ctx["case"])
            case_dir.mkdir(parents=True, exist_ok=True)
            render_case(ctx, case_dir)
            all_issues.extend(verify_case(ctx, case_dir))
        probe_base = tmp_path / "_gate_probe_base"
        probe_base.mkdir(parents=True, exist_ok=True)
        render_case(MATRIX[0], probe_base)
        all_issues.extend(check_gate_probes(probe_base, tmp_path / "_gate_probes"))
        companion_ctx = next((ctx for ctx in MATRIX if ctx.get("use_docker_companion")), None)
        if companion_ctx is not None:
            companion_base = tmp_path / "_companion_probe_base"
            companion_base.mkdir(parents=True, exist_ok=True)
            render_case(companion_ctx, companion_base)
            all_issues.extend(
                check_companion_probes(companion_base, tmp_path / "_companion_probes")
            )

    if all_issues:
        print(f"FAIL: {len(all_issues)} template issue(s) found:")
        for item in all_issues:
            print(f"  - {item}")
        return 1

    print(
        f"PASS: rendered and verified all {len(MATRIX)} stack combinations + snapshot + doctor + "
        "check_repo + Python 3.9 AST + commit-msg + universal gate probes + companion probes."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
