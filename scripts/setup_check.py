#!/usr/bin/env python3
"""只读环境体检脚本：检查本机配置、默认落点与公开/私有边界隔离。

功能：
  1. 按 CLI 参数 -> $AI_WORKSPACE_CONFIG -> ~/.config/ai-workspace/machine.yaml
     -> <repo>/.local/machine.yaml 顺序定位本机配置。
  2. 输出每项关键目录/文件的状态：OK / DEFAULT / MISSING / OPTIONAL / FAIL。
  3. 安全硬校验：若任何私有数据目录指向仓库的公开跟踪目录下，直接 FAIL。
  4. 检查 python3、git、rg 以及 bootstrap/templates/ 副本状态。

用法：
  python3 scripts/setup_check.py
  python3 scripts/setup_check.py --config /path/to/machine.yaml
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import registry as reg  # noqa: E402

PUBLIC_TOP_DIRS = {
    ".github",
    "bootstrap",
    "docs",
    "experiments",
    "scripts",
    "skills",
    "sops",
    "templates",
}


def is_inside_public_tracked_dir(target: Path) -> bool:
    """检查私有路径是否误落入公开跟踪目录。"""
    resolved = target.resolve(strict=False)
    try:
        rel = resolved.relative_to(REPO_ROOT.resolve())
    except ValueError:
        return False
    if not rel.parts:
        return True
    first = rel.parts[0]
    if first == ".local":
        return False
    return first in PUBLIC_TOP_DIRS or (len(rel.parts) == 1 and resolved.is_file())


def check_path(label: str, path: Path, *, required: bool, is_default: bool, issues: list[str]) -> None:
    if is_inside_public_tracked_dir(path):
        print(f"FAIL     {label:<28} {path} (位于公开跟踪路径内，严禁混放私有数据)")
        issues.append(f"{label} points inside public tracked path: {path}")
        return
    if path.exists():
        tag = "DEFAULT" if is_default else "OK"
        print(f"{tag:<8} {label:<28} {path}")
    elif required:
        print(f"MISSING  {label:<28} {path} (尚未创建或未指定)")
    else:
        print(f"OPTIONAL {label:<28} {path} (未启用或尚未创建)")


def main() -> int:
    ap = argparse.ArgumentParser(description="只读体检本机 AI 工作台配置与默认落点。")
    ap.add_argument("--config", default=None, help="显式指定 machine.yaml 路径")
    args = ap.parse_args()

    cfg_path = reg.find_machine_config(args.config)
    home_map = {"HOME": str(Path.home())}
    machine: dict = {"roots": {}, "profiles": ["core"]}
    issues: list[str] = []

    if cfg_path:
        machine = reg.parse_simple_yaml(cfg_path)
        print(f"OK       {'machine.yaml':<28} {cfg_path}")
    else:
        print(
            f"MISSING  {'machine.yaml':<28} "
            f"(建议复制 bootstrap/machine.example.yaml 到 {REPO_ROOT / '.local' / 'machine.yaml'})"
        )

    roots = machine.get("roots") or {}
    ai_home = reg.expand_path(roots.get("ai_home") or str(REPO_ROOT), home_map)
    local_root = ai_home / ".local"
    profiles = set(machine.get("profiles") or ["core"])

    # 0. 公开通用工具链纯意图清单（随仓库自带）
    public_software = REPO_ROOT / "bootstrap" / "software.public.json"
    if public_software.is_file():
        print(f"OK       {'software.public.json':<28} {public_software}")
    else:
        print(f"MISSING  {'software.public.json':<28} {public_software} (公开通用工具链清单缺失)")
        issues.append(f"public software catalog missing: {public_software}")

    print(f"INFO     {'默认私有数据根':<28} {local_root}")
    print(f"INFO     {'已启用 profiles':<28} {', '.join(sorted(profiles))}")
    print()

    # 1. 私有个人配置模板副本
    for name in ("USER.md", "SOUL.md", "COMMUNICATION.md"):
        check_path(f"template:{name}", local_root / name, required=False, is_default=False, issues=issues)

    # 2. 注册表与禁词表
    reg_raw = machine.get("local_registry", "")
    reg_path = reg.expand_path(reg_raw, home_map) if reg_raw else local_root / "registry.local.json"
    check_path("local_registry", reg_path, required=False, is_default=not bool(reg_raw), issues=issues)

    deny_raw = machine.get("deny_patterns", "")
    deny_path = reg.expand_path(deny_raw, home_map) if deny_raw else local_root / "deny-patterns.txt"
    check_path("deny_patterns", deny_path, required=False, is_default=not bool(deny_raw), issues=issues)

    # 3. 外部仓库与会话归档（有默认落点）
    ext_raw = roots.get("external_repos_dir", "")
    ext_path = reg.expand_path(ext_raw, home_map) if ext_raw else local_root / "repos"
    check_path("external_repos_dir", ext_path, required="dev" in profiles, is_default=not bool(ext_raw), issues=issues)

    arch_raw = roots.get("session_archive_dir", "")
    arch_path = reg.expand_path(arch_raw, home_map) if arch_raw else local_root / "session-archive" / "archive"
    check_path("session_archive_dir", arch_path, required=False, is_default=not bool(arch_raw), issues=issues)

    state_raw = roots.get("session_archive_state_dir", "")
    state_path = reg.expand_path(state_raw, home_map) if state_raw else local_root / "session-archive" / "state"
    check_path("session_archive_state_dir", state_path, required=False, is_default=not bool(state_raw), issues=issues)

    exp_raw = roots.get("ai_session_export_dir", "")
    exp_path = reg.expand_path(exp_raw, home_map) if exp_raw else local_root / "upstream" / "ai_session_export"
    check_path("ai_session_export_dir", exp_path, required=False, is_default=not bool(exp_raw), issues=issues)

    # 4. 可选根（无默认落点，未指定则跳过）
    optional_roots = {
        "private_skills_repo": roots.get("private_skills_repo", ""),
        "software_registry": roots.get("software_registry") or machine.get("software_registry", ""),
        "vault_root": roots.get("vault_root", ""),
    }
    for key, val in optional_roots.items():
        if val:
            p = reg.expand_path(val, home_map)
            check_path(key, p, required=(key == "vault_root" and "knowledge" in profiles), is_default=False, issues=issues)
        else:
            print(f"OPTIONAL {key:<28} (未指定，跳过)")

    # 5. 基础 CLI 检查
    print()
    for tool in ("python3", "git", "rg"):
        found = shutil.which(tool)
        status = "OK" if found else ("MISSING" if tool in ("python3", "git") else "OPTIONAL")
        print(f"{status:<8} {'cli:' + tool:<28} {found or '(未在 PATH 中找到)'}")

    print()
    if issues:
        print(f"FAIL: 发现 {len(issues)} 个边界安全问题，请先修正 machine.yaml。")
        return 1
    print("PASS: 未发现私有路径误入公开跟踪目录。缺失或 OPTIONAL 项按 bootstrap/SETUP.md 逐项确认即可。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
