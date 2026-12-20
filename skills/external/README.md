---
origin: reference
---

# 外部技能目录（`skills/external/`）

- `CATALOG.md` — 纯意图的上游技能仓库人读清单、安装命令与运行依赖（零本机路径、zero pinned versions/hashes）。
- `catalog.json` — 供 `install.py` 读取的纯意图机器可读目录。任何动态状态键（`version`、`commit`、`hash`、时间戳）都会被 `scripts/check_skills.py` 直接拦截。
- `install.py` — 参数化安装脚本，从 `machine.yaml` 读取 `external_repos_dir` 与 `agents_home`；将已克隆集合软链到 `${AGENTS_HOME}/skills`，并在 `--check` 时以只读方式列出 `npx-skills` 条目（注明事实源在宿主锁文件）。
