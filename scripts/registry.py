#!/usr/bin/env python3
"""Unified dual-layer skill registry & symlink distributor.

Merges:
  1. Public manifest:  <repo>/skills/registry.public.json (tracked in Git)
  2. Local overlay:    registry.local.json (never tracked in public Git)
     - local_only:     private / machine-specific skills
     - overrides:      explicit local modifications to public skills (with reason)
  3. Machine profile:  machine.yaml (paths & enabled profiles; zero secrets)

Config lookup order:
  --config <path> -> $AI_WORKSPACE_CONFIG -> ~/.config/ai-workspace/machine.yaml -> <repo>/.local/machine.yaml

Usage:
  python3 scripts/registry.py --check
  python3 scripts/registry.py --apply [--products claude,cursor]
  python3 scripts/registry.py --list [--show-layers]

Safety boundaries:
  1. Only removes symlinks resolving to agents_home/skills/<name> or a configured source root.
  2. Never deletes real directories (product built-ins, stray skills, or local originals).
  3. Never touches external_managed items or unregistered entries (reports UNREGISTERED only).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_MANIFEST = REPO_ROOT / "skills" / "registry.public.json"


def expand_path(raw: str, env_map: dict[str, str] | None = None) -> Path:
    text = str(raw)
    if env_map:
        for key, val in env_map.items():
            text = text.replace(f"${{{key}}}", val)
    return Path(os.path.expandvars(os.path.expanduser(text)))


def parse_simple_yaml(path: Path) -> dict[str, Any]:
    """Tiny zero-dependency parser for the flat subset used by machine.yaml."""
    data: dict[str, Any] = {"roots": {}, "profiles": []}
    section: str | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if not line.startswith(" ") and stripped.endswith(":"):
            section = stripped[:-1]
            data.setdefault(section, {} if section == "roots" else [])
            continue
        if stripped.startswith("- ") and section == "profiles":
            data["profiles"].append(stripped[2:].strip().strip("\"'"))
            continue
        if ":" in stripped:
            k, v = stripped.split(":", 1)
            k = k.strip()
            v = v.strip().strip("\"'")
            if line.startswith(" ") and section == "roots":
                data["roots"][k] = v
            else:
                section = None
                data[k] = v
    return data


def find_machine_config(explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_cfg = os.environ.get("AI_WORKSPACE_CONFIG")
    if env_cfg:
        candidates.append(Path(env_cfg).expanduser())
    candidates.append(Path.home() / ".config" / "ai-workspace" / "machine.yaml")
    candidates.append(REPO_ROOT / ".local" / "machine.yaml")
    for c in candidates:
        if c.is_file():
            return c
    return None


def load_merged(config_path: Path | None) -> tuple[dict[str, Any], dict[str, Any], Path]:
    pub = json.loads(PUBLIC_MANIFEST.read_text(encoding="utf-8"))
    machine: dict[str, Any] = {"roots": {}, "profiles": ["core"]}
    if config_path:
        machine = parse_simple_yaml(config_path)

    home_val = str(Path.home())
    env_map = {"HOME": home_val}
    roots = machine.get("roots") or {}
    agents_home = expand_path(roots.get("agents_home") or "${HOME}/.agents", env_map)
    agents_skills = agents_home / "skills"

    # Collect allowed source roots for safe symlink ownership checks.
    source_roots: list[str] = [
        str((REPO_ROOT / "skills").resolve()),
    ]
    for root_key in ("private_skills_repo", "external_repos_dir"):
        val = roots.get(root_key)
        if val:
            source_roots.append(str(expand_path(val, env_map).resolve()))

    merged_skills: dict[str, dict[str, Any]] = {}
    for entry in pub.get("skills", []):
        name = entry["name"]
        if name in merged_skills:
            sys.exit(f"Duplicate skill in registry.public.json: {name}")
        item = dict(entry)
        item["layer"] = "public"
        merged_skills[name] = item

    external_managed = dict(pub.get("external_managed", {}))
    products = dict(pub.get("products", {}))
    roles = dict(pub.get("roles", {}))

    local_cfg_raw = machine.get("local_registry", "")
    local_candidates = []
    if local_cfg_raw:
        local_candidates.append(expand_path(local_cfg_raw, env_map))
    local_candidates.append(Path.home() / ".config" / "ai-workspace" / "registry.local.json")
    local_candidates.append(REPO_ROOT / ".local" / "registry.local.json")

    local_path: Path | None = None
    for cand in local_candidates:
        if cand.is_file():
            local_path = cand
            break

    if local_path:
        loc = json.loads(local_path.read_text(encoding="utf-8"))
        for sr in loc.get("source_roots", []):
            source_roots.append(str(expand_path(sr, env_map).resolve()))
        external_managed.update(loc.get("external_managed", {}))
        products.update(loc.get("products", {}))
        roles.update(loc.get("roles", {}))

        for entry in loc.get("local_only", []):
            name = entry["name"]
            item = dict(entry)
            item["layer"] = "local"
            merged_skills[name] = item

        for entry in loc.get("overrides", []):
            name = entry["name"]
            base = dict(merged_skills.get(name, {}))
            base.update(entry)
            base["layer"] = "override"
            merged_skills[name] = base

    merged = {
        "products": products,
        "roles": roles,
        "external_managed": external_managed,
        "skills": merged_skills,
        "source_roots": source_roots,
        "public_count": len(pub.get("skills", [])),
        "local_path": str(local_path) if local_path else None,
        "machine_path": str(config_path) if config_path else None,
        "profiles": machine.get("profiles", ["core"]),
    }
    return merged, machine, agents_skills


def resolved(p: Path) -> Path:
    try:
        return p.resolve(strict=True)
    except OSError:
        return p.resolve(strict=False)


def is_ours(name: str, link_path: Path, agents_skills: Path, source_roots: list[str]) -> bool:
    target = resolved(link_path)
    if target == resolved(agents_skills / name):
        return True
    tstr = str(target)
    return any(tstr.startswith(r.rstrip("/") + "/") for r in source_roots)


def scan_product(key: str, dirpath: str, merged: dict[str, Any], agents_skills: Path) -> tuple[list[str], int]:
    lines: list[str] = []
    actionable = 0
    d = expand_path(dirpath)
    skills = merged["skills"]
    roles = merged["roles"]
    externals = {k for k in merged["external_managed"] if not k.startswith("@")}

    if not d.is_dir():
        return [f"DIR_MISSING  product dir not found: {d}"], 1

    for child in sorted(d.iterdir()):
        name = child.name
        if name.startswith(".") or not (child.is_symlink() or child.is_dir()):
            continue
        if name in externals:
            continue
        if name not in skills:
            if key == "cursor" and not child.is_symlink():
                continue
            kind = f"link->{child.readlink()}" if child.is_symlink() else "dir"
            lines.append(f"UNREGISTERED  {name}  ({kind})")
            continue
        skill = skills[name]
        expected = key in roles[skill["role"]]
        has_agents_src = (agents_skills / name).exists()
        if child.is_symlink():
            if is_ours(name, child, agents_skills, merged["source_roots"]):
                if not expected:
                    lines.append(f"REMOVE  {name}  ({child.readlink()})")
                    actionable += 1
            else:
                lines.append(f"FOREIGN  {name}  points outside managed roots: {child.readlink()}")
        elif child.is_dir():
            if expected and not has_agents_src:
                pass
            elif expected:
                lines.append(f"DIR_CONFLICT  {name}  real dir exists where managed link expected")
            else:
                lines.append(f"DIR_EXTRA  {name}  real dir exists (never auto-deleted)")
        else:
            lines.append(f"BROKEN_LINK  {name}")

    present = {p.name for p in d.iterdir()}
    for name, skill in skills.items():
        if key not in roles[skill["role"]] or name in present:
            continue
        if (agents_skills / name).exists():
            lines.append(f"MISSING  {name} -> {agents_skills / name}")
            actionable += 1
        else:
            lines.append(f"STRAY_MISSING  {name}  no source in {agents_skills}")
    return lines, actionable


def apply_product(key: str, dirpath: str, merged: dict[str, Any], agents_skills: Path) -> tuple[int, int, list[str]]:
    d = expand_path(dirpath)
    skills = merged["skills"]
    roles = merged["roles"]
    made = removed = 0
    notes: list[str] = []
    if not d.is_dir():
        return 0, 0, [f"DIR_MISSING {d}"]
    present = {p.name for p in d.iterdir()}
    for name, skill in skills.items():
        expected = key in roles[skill["role"]]
        path = d / name
        if expected and name not in present:
            if (agents_skills / name).exists():
                os.symlink(str(agents_skills / name), str(path))
                made += 1
            else:
                notes.append(f"STRAY_MISSING {name}")
        elif not expected and path.is_symlink() and is_ours(name, path, agents_skills, merged["source_roots"]):
            os.unlink(str(path))
            removed += 1
    return made, removed, notes


def main() -> int:
    ap = argparse.ArgumentParser(description="Unified dual-layer skill registry")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="Read-only drift check")
    g.add_argument("--apply", action="store_true", help="Apply missing/extra managed symlinks")
    g.add_argument("--list", action="store_true", help="Print merged registry entries")
    ap.add_argument("--products", default="", help="Comma-separated product keys")
    ap.add_argument("--config", default=None, help="Explicit path to machine.yaml")
    ap.add_argument("--show-layers", action="store_true", help="Show public/local/override summary")
    args = ap.parse_args()

    cfg_path = find_machine_config(args.config)
    merged, _machine, agents_skills = load_merged(cfg_path)
    skills = merged["skills"]
    wanted = [k.strip() for k in args.products.split(",") if k.strip()] or list(merged["products"])

    if args.show_layers or args.list:
        by_layer = {"public": 0, "local": 0, "override": 0}
        for s in skills.values():
            by_layer[s.get("layer", "public")] = by_layer.get(s.get("layer", "public"), 0) + 1
        print(f"Machine config : {merged['machine_path'] or '(defaults)'}")
        print(f"Local overlay  : {merged['local_path'] or '(none)'}")
        print(f"Profiles       : {', '.join(merged['profiles'])}")
        print(f"Merged skills  : {len(skills)} (public={by_layer['public']}, local={by_layer['local']}, override={by_layer['override']})")
        print()

    if args.list:
        for role in merged["roles"]:
            print(f"[{role}]")
            for name in sorted(skills):
                s = skills[name]
                if s.get("role") == role:
                    layer = s.get("layer", "public")
                    origin = s.get("origin", "unclassified")
                    print(f"  {name:<42} [{layer:<8} | {origin}]")
        return 0

    total_actionable = 0
    for key in wanted:
        if key not in merged["products"]:
            sys.exit(f"Unknown product key: {key} (available: {', '.join(merged['products'])})")
        dirpath = merged["products"][key]
        if args.check:
            lines, actionable = scan_product(key, dirpath, merged, agents_skills)
            total_actionable += actionable
            print(f"== {key} ({expand_path(dirpath)})")
            for ln in lines:
                print("   " + ln)
            if not lines:
                print("   OK no drift, no unregistered items")
        elif args.apply:
            made, removed, notes = apply_product(key, dirpath, merged, agents_skills)
            print(f"== {key}: created {made}, removed {removed}")
            for n in notes:
                print("   SKIP " + n)

    if args.check:
        print(f"\nActionable drift count: {total_actionable}")
        return 1 if total_actionable else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
