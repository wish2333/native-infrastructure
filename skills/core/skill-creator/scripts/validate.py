#!/usr/bin/env python3
"""Validate a skill directory. Stdlib only.

Usage: python3 validate.py <skill-dir> [--strict]

Checks (errors fail the run, warnings don't):
  E  SKILL.md missing / no frontmatter / frontmatter not delimited
  E  name missing, not kebab-case, >64 chars, or != directory name
  E  description missing, >1024 chars, or contains < >
  E  a referenced references|scripts|assets path does not exist
  E  SKILL.md longer than 500 lines
  E  scripts/*.py fails to compile
  W  SKILL.md longer than 300 lines
  W  description shorter than 40 chars (likely under-specified trigger)
  W  absolute local path leak (/Users/, /home/, /tmp/) in SKILL.md body
  W  no evals/evals.json
  W  frontmatter key outside the allowed set
"""

import re
import sys
from pathlib import Path

ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "compatibility",
                "version", "author", "metadata"}
REF_RE = re.compile(r"`((?:references|scripts|assets)/[^`\s]+)`")
ABS_PATH_RE = re.compile(r"(?<![\w.])(?:/Users/|/home/|/tmp/)[^\s`'\"()]*")


def parse_frontmatter(text):
    """Minimal YAML subset: key: value, key: >  folded block, nested blocks ignored."""
    if not text.startswith("---"):
        return None, "SKILL.md does not start with ---"
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?", text, re.DOTALL)
    if not m:
        return None, "frontmatter not delimited by ---"
    data, key, buf, folding = {}, None, [], None

    def flush():
        nonlocal key, buf, folding
        if key is None:
            return
        if folding:
            data[key] = " ".join(s.strip() for s in buf if s.strip())
        else:
            data[key] = " ".join(s.strip() for s in buf if s.strip())
        key, buf, folding = None, [], None

    for raw in m.group(1).splitlines():
        if not raw.strip():
            continue
        if raw[0] in " \t":
            if key and raw.startswith(("  ", "\t")):
                buf.append(raw)
            continue
        flush()
        if ":" not in raw:
            continue
        k, v = raw.split(":", 1)
        key, v = k.strip(), v.strip()
        if v in (">", "|", ">-", "|-"):
            folding = v
            buf = []
        elif v:
            data[key] = v.strip("'\"")
            key, buf = None, []
    flush()

    for k, v in list(data.items()):
        if isinstance(v, str):
            data[k] = v.strip("'\"")
    return data, None


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    strict = "--strict" in argv
    if len(args) != 1:
        print((__doc__ or "").strip())
        return 2

    root = Path(args[0]).expanduser().resolve()
    errors, warns, oks = [], [], []

    def err(m): errors.append(m)
    def warn(m): warns.append(m)

    skill_md = root / "SKILL.md"
    if not root.is_dir():
        print(f"[error] not a directory: {root}")
        return 1
    if not skill_md.exists():
        print(f"[error] SKILL.md not found in {root}")
        return 1
    oks.append("SKILL.md exists")

    text = skill_md.read_text(encoding="utf-8")
    fm, problem = parse_frontmatter(text)
    if fm is None:
        err(problem)
        fm = {}
    else:
        oks.append("frontmatter parsed")

    extra = set(fm) - ALLOWED_KEYS
    if extra:
        warn(f"frontmatter key(s) outside allowed set: {', '.join(sorted(extra))}")

    name = (fm.get("name") or "").strip()
    if not name:
        err("missing 'name'")
    else:
        if not re.fullmatch(r"[a-z0-9-]+", name):
            err(f"name '{name}' is not kebab-case (lowercase, digits, hyphens)")
        elif name.startswith("-") or name.endswith("-") or "--" in name:
            err(f"name '{name}' has a leading/trailing/double hyphen")
        if len(name) > 64:
            err(f"name is {len(name)} chars (max 64)")
        elif re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) and len(name) <= 64:
            oks.append(f"name ok ({name})")
        if name != root.name:
            err(f"name '{name}' != directory name '{root.name}' (loader keys on the directory)")

    desc = (fm.get("description") or "").strip()
    if not desc:
        err("missing 'description'")
    else:
        if len(desc) > 1024:
            err(f"description is {len(desc)} chars (max 1024)")
        if "<" in desc or ">" in desc:
            err("description contains angle brackets")
        if len(desc) < 40:
            warn(f"description is only {len(desc)} chars - likely under-specified triggering")
        oks.append(f"description ok ({len(desc)} chars)")

    # referenced bundled files
    body = text.split("---", 2)[-1] if fm else text
    def ref_exists(rel):
        if "*" in rel:
            return any(root.glob(rel))
        return (root / rel).exists()

    missing = sorted({p for p in REF_RE.findall(body) if not ref_exists(p)})
    for p in missing:
        err(f"referenced path does not exist: {p}")
    if not missing:
        oks.append("all referenced references/scripts/assets paths exist")

    # line budget
    lines = text.count("\n") + 1
    if lines > 500:
        err(f"SKILL.md is {lines} lines (hard max 500)")
    elif lines > 300:
        warn(f"SKILL.md is {lines} lines (recommended <= 300; move detail into references/)")
    else:
        oks.append(f"SKILL.md {lines} lines")

    # python scripts compile
    py_files = sorted((root / "scripts").glob("*.py")) if (root / "scripts").is_dir() else []
    for f in py_files:
        try:
            compile(f.read_text(encoding="utf-8"), str(f), "exec")
        except SyntaxError as e:
            err(f"scripts/{f.name} does not compile: {e.msg} (line {e.lineno})")
    if py_files:
        oks.append(f"{len(py_files)} python script(s) compile")

    # local path leak
    leaks = sorted({m for m in ABS_PATH_RE.findall(body)})
    if leaks:
        warn("absolute local path(s) in SKILL.md: " + ", ".join(leaks[:5]))

    if not (root / "evals" / "evals.json").exists():
        warn("no evals/evals.json (skill has no test cases)")

    for m in oks:
        print(f"[ok]    {m}")
    for m in warns:
        print(f"[warn]  {m}")
    for m in errors:
        print(f"[error] {m}")
    print(f"\n{len(errors)} error(s), {len(warns)} warning(s) - {root}")
    if errors or (strict and warns):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
