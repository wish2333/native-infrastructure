#!/usr/bin/env python3
"""Parameterized installer for cloned external skill collections.

Reads:
  - skills/external/catalog.json (portable upstream definitions)
  - machine.yaml (external_repos_dir, agents_home; zero hardcoded user paths)

Usage:
  python3 skills/external/install.py --check
  python3 skills/external/install.py --apply
  python3 skills/external/install.py --check --collection open-pstack
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import registry as reg  # noqa: E402

CATALOG = Path(__file__).resolve().parent / "catalog.json"


def main() -> int:
    ap = argparse.ArgumentParser(description="Check or link cloned external skill collections.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="Read-only dry run")
    g.add_argument("--apply", action="store_true", help="Create/update symlinks in agents_home/skills")
    ap.add_argument("--collection", default="", help="Only handle a single collection id")
    ap.add_argument("--config", default=None, help="Explicit path to machine.yaml")
    args = ap.parse_args()

    cfg_path = reg.find_machine_config(args.config)
    _merged, machine, agents_skills = reg.load_merged(cfg_path)
    roots = machine.get("roots") or {}
    ext_root_raw = roots.get("external_repos_dir", "")
    if not ext_root_raw:
        print("external_repos_dir is not configured in machine.yaml; nothing to link.")
        return 0
    ext_root = reg.expand_path(ext_root_raw, {"HOME": str(Path.home())})

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    all_collections = [
        c for c in catalog.get("collections", [])
        if not args.collection or c["id"] == args.collection
    ]
    collections = [
        c for c in all_collections
        if c.get("install_mode") == "symlink-from-external-repos-dir"
    ]
    npx_collections = [
        c for c in all_collections
        if c.get("install_mode") == "npx-skills"
    ]

    if not collections and not (args.check and npx_collections):
        print("No matching symlink-based collections in catalog.json.")
        return 0

    missing_repos = 0
    to_link = 0
    linked = 0
    for col in collections:
        cid = col["id"]
        src_dir = ext_root / cid / col["skills_subdir"]
        skip = set(col.get("skip", []))
        print(f"== {cid} ({src_dir})")
        if not src_dir.is_dir():
            print("   REPO_MISSING  clone this repository into external_repos_dir first")
            missing_repos += 1
            continue

        if args.apply:
            agents_skills.mkdir(parents=True, exist_ok=True)

        for child in sorted(src_dir.iterdir()):
            if not child.is_dir() or child.name in skip:
                continue
            dest = agents_skills / child.name
            if dest.is_symlink() and dest.resolve() == child.resolve():
                continue
            if args.check:
                state = "UPDATE" if dest.exists() or dest.is_symlink() else "LINK"
                print(f"   {state}  {dest} -> {child}")
                to_link += 1
            else:
                if dest.is_symlink() or not dest.exists():
                    if dest.is_symlink():
                        dest.unlink()
                    os.symlink(str(child), str(dest))
                    linked += 1
                else:
                    print(f"   SKIP_REAL_DIR  {dest} (never overwrite a real directory)")

    if args.check:
        if npx_collections:
            print("\n== npx-skills (managed by npx; versions/hashes live in ~/.agents/.skill-lock.json)")
            for col in npx_collections:
                raw_skills = col.get("skills", [])
                names = sorted(raw_skills.keys()) if isinstance(raw_skills, dict) else list(raw_skills)
                print(f"   {col['id']}: {', '.join(names)} -> {col.get('repo', '')}")
        print(f"\nPending links: {to_link}, missing repos: {missing_repos}")
    else:
        print(f"\nLinked: {linked}, missing repos: {missing_repos}")
        print("Next step: python3 scripts/registry.py --check")
    return 1 if missing_repos else 0


if __name__ == "__main__":
    sys.exit(main())
