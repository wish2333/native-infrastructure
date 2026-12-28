#!/usr/bin/env python3
"""Validate skills under skills/core/ against SKILL.md conventions and registry.public.json.

Checks:
1. Every directory in skills/core/ has a SKILL.md with YAML frontmatter.
2. Frontmatter `name` matches directory name and `description` is non-empty.
3. Directory names follow the portable skill-name pattern (lowercase words joined by hyphens, at most 64 characters).
4. Local relative markdown links in every .md file of a skill resolve to existing files inside that skill directory.
5. Instruction text carries no host-specific tool names, paths, or model slugs (Cursor / Claude Code / other host vocabulary).
6. Every skills/core/<name> entry is registered in skills/registry.public.json
   with an explicit `origin` in {original, adapted, reference}.
7. Every tracked/untracked public file complies with repo hygiene:
   - No `.sh` / bash-only scripts under public directories.
   - Every subdirectory under `scripts/` has a `README.md`, and every `.py` script under `scripts/` has a module docstring and `--help` (`argparse`).
   - Substantive docs (`AGENTS.md`, `CONTRIBUTING.md`, `sops/*.md`, `docs/**/*.md`) declare `origin:` in YAML frontmatter.
   - Relative markdown links in all public `.md` files resolve inside the repo root.
8. With --check-counts, verify bidirectional match between skills/core/ and
   original/adapted entries in registry.public.json and print derived counts.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_DIR = REPO_ROOT / "skills" / "core"
PUBLIC_REG = REPO_ROOT / "skills" / "registry.public.json"
EXTERNAL_CATALOG = REPO_ROOT / "skills" / "external" / "catalog.json"
DYNAMIC_CATALOG_KEYS = {"hash", "commit", "version", "updated", "updatedAt", "installedAt", "skillFolderHash"}

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]*)?\)")
VALID_ORIGINS = {"original", "adapted", "reference"}
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_TOP_KEYS = {"name", "description", "license", "metadata"}
ALLOWED_METADATA_KEYS = {
    "version", "tags", "trigger", "source", "source-framework",
    "upstream", "upstream-version", "local-change", "based-on",
    "note", "type", "lifecycle",
}
ALLOWED_SKILL_SUBDIRS = {"scripts", "references", "assets", "evals", "rules", "dictionary", "snippets", "tools"}
# Host-specific vocabulary borrowed from pstack's adapter term list. Core skills
# are shared across hosts by symlink, so they must not depend on one host's
# tools or paths. Add a term here when a host-specific leak was caught in review.
HOST_TERMS = [
    ("Cursor AskQuestion tool", re.compile(r"\bAskQuestion\b")),
    ("Cursor Task tool", re.compile(r"`Task`|\bTask (?:tool|subagent|call)\b")),
    ("Cursor todolist", re.compile(r"\btodo ?list\b", re.I)),
    ("Cursor generalPurpose agent", re.compile(r"\bgeneralPurpose\b")),
    ("Cursor poteto-agent", re.compile(r"\bpoteto-agent\b")),
    ("Cursor readonly field", re.compile(r"\breadonly: (?:true|false)\b")),
    ("Cursor environment field", re.compile(r'\benvironment: "(?:cloud|local)"')),
    ("Cursor run_in_background", re.compile(r"\brun_in_background\b")),
    ("Cursor cloud_base_branch", re.compile(r"\bcloud_base_branch\b")),
    ("Cursor file_attachments", re.compile(r"\bfile_attachments\b")),
    ("Cursor model rule", re.compile(r"pstack-models\.mdc")),
    ("Cursor path", re.compile(r"\.cursor/(?:skills|rules|plugins)/|\.cursor-plugin")),
    ("Cursor transcript path", re.compile(r"agent-transcripts|\.cursor/projects")),
    ("Cursor-only feature", re.compile(r"Bugbot|Cursor [Aa]utomation|built-in PR tool")),
    ("Claude Code AskUserQuestion tool", re.compile(r"\bAskUserQuestion\b")),
    ("Claude Code TodoWrite tool", re.compile(r"\bTodoWrite\b")),
    ("host-specific allowed-tools field", re.compile(r"^allowed-tools:\s*$", re.M)),
    ("host-specific model slug", re.compile(r"\b(?:claude-[a-z]+-\d|grok-\d|gpt-\d)")),
]
FENCE_RE = re.compile(r"^```.*?^```", re.M | re.S)


def parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    block = text[4:end]
    result: dict[str, str] = {}
    current_key: str | None = None
    for raw in block.splitlines():
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if raw.startswith(" ") or raw.startswith("\t"):
            if current_key and current_key in {"description"}:
                result[current_key] = (result[current_key] + " " + raw.strip()).strip()
            continue
        if ":" in raw:
            k, v = raw.split(":", 1)
            k = k.strip()
            v = v.strip().strip("\"'")
            if v in {">", "|", ">-", "|-"}:
                v = ""
            result[k] = v
            current_key = k
    return result


def check_derived_counts(skill_dirs: list[Path], public_skills: list[dict]) -> list[str]:
    issues: list[str] = []
    disk_names = {p.name for p in skill_dirs}
    reg_core_names = {
        s["name"]
        for s in public_skills
        if s.get("origin") in {"original", "adapted"}
    }
    for name in sorted(reg_core_names - disk_names):
        issues.append(f"count mismatch: {name} is original/adapted in registry.public.json but missing from skills/core/")
    for name in sorted(disk_names - reg_core_names):
        issues.append(f"count mismatch: {name} exists in skills/core/ but is not original/adapted in registry.public.json")

    counts = Counter(s.get("origin", "unknown") for s in public_skills)
    print(
        f"Derived counts: core_dirs={len(disk_names)}, "
        f"public_total={len(public_skills)} "
        f"(original={counts['original']}, adapted={counts['adapted']}, reference={counts['reference']})"
    )
    return issues


def strip_code_blocks(text: str) -> str:
    return FENCE_RE.sub("", text)


def check_frontmatter_whitelist(sdir: Path, text: str) -> list[str]:
    issues: list[str] = []
    if not text.startswith("---\n"):
        return issues
    end = text.find("\n---", 4)
    if end == -1:
        return issues
    in_meta = False
    for raw in text[4:end].splitlines():
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if not raw.startswith((" ", "\t")):
            if ":" in raw:
                k = raw.split(":", 1)[0].strip()
                in_meta = k == "metadata"
                if k not in ALLOWED_TOP_KEYS:
                    issues.append(f"{sdir.name}: frontmatter key {k!r} not in allowlist {sorted(ALLOWED_TOP_KEYS)}")
        elif in_meta and raw.startswith("  ") and not raw.startswith("    "):
            stripped = raw.strip()
            if ":" in stripped and not stripped.startswith("-"):
                mk = stripped.split(":", 1)[0].strip()
                if mk not in ALLOWED_METADATA_KEYS:
                    issues.append(f"{sdir.name}: metadata key {mk!r} not in allowlist")
    for child in sorted(sdir.iterdir()):
        if child.is_dir() and not child.name.startswith(".") and child.name != "__pycache__":
            if child.name not in ALLOWED_SKILL_SUBDIRS:
                issues.append(f"{sdir.name}: subdir {child.name!r} not in allowlist {sorted(ALLOWED_SKILL_SUBDIRS)}")
    return issues


def check_skill_files(sdir: Path) -> list[str]:
    """Portability checks for every markdown file shipped inside one skill."""
    issues: list[str] = []
    root = sdir.resolve()
    skill_md = sdir / "SKILL.md"
    if skill_md.is_file():
        issues.extend(check_frontmatter_whitelist(sdir, skill_md.read_text(encoding="utf-8", errors="replace")))
    for md in sorted(sdir.rglob("*.md")):
        rel = md.relative_to(sdir)
        text = md.read_text(encoding="utf-8", errors="replace")
        # Relative links may point anywhere inside the skill, never outside it:
        # strict hosts reject resources outside the installed skill directory.
        for m in LINK_RE.finditer(strip_code_blocks(text)):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:", "<", "{", "$")):
                continue
            resolved = (md.parent / target).resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                issues.append(f"{sdir.name}: {rel} links outside the skill directory -> {target}")
                continue
            if not resolved.exists():
                issues.append(f"{sdir.name}: {rel} has broken relative link -> {target}")
        for label, pattern in HOST_TERMS:
            for m in pattern.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                issues.append(f"{sdir.name}: {rel}:{line} uses {label}: {m.group(0)!r}")
    return issues


def check_external_catalog(path: Path) -> list[str]:
    """Ensure intent-only catalog.json carries no duplicated dynamic lock fields."""
    if not path.is_file():
        return []
    issues: list[str] = []
    data = json.loads(path.read_text(encoding="utf-8"))

    def walk(node: object, loc: str) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k in DYNAMIC_CATALOG_KEYS:
                    issues.append(
                        f"external/catalog.json: forbidden dynamic field {loc}.{k} (keep state in lockfile/git)"
                    )
                walk(v, f"{loc}.{k}")
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f"{loc}[{i}]")

    walk(data, "$")
    return issues


def check_external_docs() -> list[str]:
    """Keep skills/README.md, external/README.md, and CATALOG.md aligned with catalog.json."""
    issues: list[str] = []
    banned_patterns = [
        ("stale pinned versions/hashes claim", re.compile(r"(?<!zero )pinned versions/hashes", re.I)),
        ("stale Pinned hash field", re.compile(r"\*\*Pinned hash(?:es)?\*\*|\bPinned hash\b", re.I)),
        ("stale Pinned version field", re.compile(r"\*\*Pinned version\*\*|\bPinned version\b", re.I)),
        ("dynamic frontmatter updated date", re.compile(r"^updated:\s*", re.M)),
    ]
    doc_paths = [
        REPO_ROOT / "skills" / "README.md",
        REPO_ROOT / "skills" / "external" / "README.md",
        REPO_ROOT / "skills" / "external" / "CATALOG.md",
    ]
    root = REPO_ROOT.resolve()
    for doc in doc_paths:
        if not doc.is_file():
            continue
        rel = doc.relative_to(REPO_ROOT)
        text = doc.read_text(encoding="utf-8", errors="replace")
        if doc.parent.name == "external":
            for label, pat in banned_patterns:
                m = pat.search(text)
                if m:
                    line = text.count("\n", 0, m.start()) + 1
                    issues.append(f"{rel}:{line}: {label} ({m.group(0)!r})")
        for m in LINK_RE.finditer(strip_code_blocks(text)):
            target = m.group(1)
            if target.startswith(("http://", "https://", "mailto:", "<", "{", "$")):
                continue
            resolved = (doc.parent / target).resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                issues.append(f"{rel}: relative link escapes repo root -> {target}")
                continue
            if not resolved.exists():
                issues.append(f"{rel}: broken relative link -> {target}")

    catalog_md = REPO_ROOT / "skills" / "external" / "CATALOG.md"
    if EXTERNAL_CATALOG.is_file() and catalog_md.is_file():
        data = json.loads(EXTERNAL_CATALOG.read_text(encoding="utf-8"))
        md_text = catalog_md.read_text(encoding="utf-8", errors="replace")
        for col in data.get("collections", []):
            cid = col.get("id", "")
            if cid and not re.search(rf"^###\s+{re.escape(cid)}\b", md_text, re.M):
                issues.append(f"skills/external/CATALOG.md: missing heading '### {cid}' for collection in catalog.json")
    return issues


EXEC_SCRIPT_RE = re.compile(r"\b(?:python3?|bash|sh|node)\s+([A-Za-z0-9_./<>-]+\.(?:py|sh|mjs|js))\b")
REPO_SCRIPT_RE = re.compile(r"(?<![A-Za-z0-9_./<>}-])((?:scripts|skills)/[A-Za-z0-9_./-]+\.(?:py|sh|mjs|js))\b")


def check_doc_script_refs() -> list[str]:
    """Fail if any public doc invokes or references a repo script path that does not exist."""
    import subprocess

    issues: list[str] = []
    root = REPO_ROOT.resolve()
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT,
            text=True,
        )
        candidates = [REPO_ROOT / line for line in out.splitlines() if line.endswith(".md")]
    except Exception:
        candidates = list(REPO_ROOT.rglob("*.md"))

    md_files: list[Path] = []
    for p in sorted(candidates):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_ROOT)
        parts = rel.parts
        if parts[0] == "skills" and len(parts) > 1 and parts[1] == "core":
            continue
        md_files.append(p)

    for doc in md_files:
        rel = doc.relative_to(REPO_ROOT)
        text = doc.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            for pat, kind in ((EXEC_SCRIPT_RE, "executable script"), (REPO_SCRIPT_RE, "repo script path")):
                for m in pat.finditer(line):
                    raw = m.group(1)
                    if raw.startswith(("http://", "https://", "<project-repo>/")):
                        continue
                    cand_root = (root / raw).resolve()
                    cand_rel = (doc.parent / raw).resolve()
                    if not (cand_root.is_file() or cand_rel.is_file()):
                        issues.append(
                            f"{rel}:{line_no}: {kind} '{raw}' does not exist in repo "
                            "(ship the script in repo or remove the invocation)"
                        )
    return issues


def check_repo_hygiene() -> list[str]:
    """Enforce mechanically checkable CONTRIBUTING.md rules across public files."""
    import ast
    import subprocess

    issues: list[str] = []
    root = REPO_ROOT.resolve()
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=REPO_ROOT,
            text=True,
        )
        rel_files = [line for line in out.splitlines() if line]
    except Exception:
        return issues

    script_subdirs: set[Path] = set()
    for rel in rel_files:
        fp = REPO_ROOT / rel
        if not fp.is_file():
            continue
        if rel.endswith(".sh"):
            issues.append(f"{rel}: shell script (.sh) forbidden in public directories; use portable Python 3")
        parts = Path(rel).parts
        if parts[0] == "scripts" and len(parts) > 2:
            script_subdirs.add(REPO_ROOT / "scripts" / parts[1])
        if parts[0] == "scripts" and rel.endswith(".py"):
            src = fp.read_text(encoding="utf-8", errors="replace")
            try:
                tree = ast.parse(src, filename=rel)
                if not ast.get_docstring(tree):
                    issues.append(f"{rel}: missing module docstring")
            except SyntaxError as e:
                issues.append(f"{rel}: syntax error ({e.msg})")
            if "argparse" not in src and "--help" not in src:
                issues.append(f"{rel}: missing --help / argparse support")
        if rel.endswith(".md"):
            if rel in {"AGENTS.md", "CONTRIBUTING.md"} or parts[0] in {"sops", "docs"}:
                doc_text = fp.read_text(encoding="utf-8", errors="replace")
                fm = parse_frontmatter(doc_text)
                origin = fm.get("origin")
                if origin not in VALID_ORIGINS:
                    issues.append(f"{rel}: missing or invalid frontmatter origin={origin!r}")
            if not (parts[0] == "skills" and len(parts) > 1 and parts[1] == "core"):
                doc_text = fp.read_text(encoding="utf-8", errors="replace")
                for m in LINK_RE.finditer(strip_code_blocks(doc_text)):
                    target = m.group(1)
                    if target.startswith(("http://", "https://", "mailto:", "<", "{", "$")):
                        continue
                    resolved = (fp.parent / target).resolve()
                    try:
                        resolved.relative_to(root)
                    except ValueError:
                        issues.append(f"{rel}: relative link escapes repo root -> {target}")
                        continue
                    if not resolved.exists():
                        issues.append(f"{rel}: broken relative link -> {target}")

    for sdir in sorted(script_subdirs):
        if not (sdir / "README.md").is_file():
            issues.append(f"{sdir.relative_to(REPO_ROOT)}: script subdirectory missing README.md")

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate core skills and registry consistency.")
    parser.add_argument(
        "--check-counts",
        action="store_true",
        help="Verify derived counts and bidirectional match between skills/core/ and registry.public.json.",
    )
    args = parser.parse_args()

    issues: list[str] = []
    if not CORE_DIR.is_dir():
        print("No skills/core directory found.")
        return 1

    pub = json.loads(PUBLIC_REG.read_text(encoding="utf-8"))
    public_skills = pub.get("skills", [])
    reg_by_name = {s["name"]: s for s in public_skills}

    skill_dirs = sorted(p for p in CORE_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
    for sdir in skill_dirs:
        name = sdir.name
        if not SKILL_NAME_RE.match(name) or len(name) > 64:
            issues.append(f"{name}: directory name must be lowercase words joined by hyphens, at most 64 characters")
        md = sdir / "SKILL.md"
        if not md.is_file():
            issues.append(f"{name}: missing SKILL.md")
            continue

        text = md.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)
        if not fm:
            issues.append(f"{name}: missing or invalid YAML frontmatter")
        else:
            if fm.get("name") != name:
                issues.append(f"{name}: frontmatter name={fm.get('name')!r} != directory name")
            if not fm.get("description"):
                issues.append(f"{name}: empty frontmatter description")

        issues.extend(check_skill_files(sdir))

        reg_entry = reg_by_name.get(name)
        if not reg_entry:
            issues.append(f"{name}: missing from skills/registry.public.json")
        elif reg_entry.get("origin") not in VALID_ORIGINS:
            issues.append(f"{name}: invalid origin={reg_entry.get('origin')!r} in registry.public.json")

    issues.extend(check_external_catalog(EXTERNAL_CATALOG))
    issues.extend(check_external_docs())
    issues.extend(check_doc_script_refs())
    issues.extend(check_repo_hygiene())

    if args.check_counts:
        issues.extend(check_derived_counts(skill_dirs, public_skills))

    if issues:
        print(f"FAIL: {len(issues)} skill issue(s) found:")
        for item in issues:
            print(f"  - {item}")
        return 1

    print(f"PASS: validated {len(skill_dirs)} core skill(s) against SKILL.md rules and registry.public.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
