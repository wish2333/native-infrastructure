---
origin: original
---

# 双层通用项目仓库模板（`project-template`）

采用 **「1 个薄通用底座 + 4 个可组合语言包」** 的 Copier 模板，面向多语言个人工程项目与宿主无关的三层多代理协作。

## 构成

- **通用底座（所有项目自动生成）**：
  - `PROJECT.yaml` — 面向项目 Owner Bot 与横向业务 Bot（社媒/调研等）的慢变对外名片、仓库/部署慢变元数据（`repository:` / `deployment:`）与公开边界声明。
  - `AGENTS.md`（≤ 120 行，硬上限 4 KB）+ `CLAUDE.md` 单行指针 — 命令入口、架构红线槽位、Worktree 安全与写盘互斥红线、强耦合熔断条件、按需路由表与「不默认读」黑名单。
  - `.githooks/commit-msg` 与 `.githooks/pre-commit`（跨平台 Python 3）+ 统一门禁模板（`template/scripts/check_repo.py.jinja`）+ 本地工作包管理脚本模板（`template/scripts/item.py.jinja`）+ 脚本使用说明模板（`template/scripts/README.md.jinja`）。
  - `docs/TERMINOLOGY.md`（工程名词与文件落点规范）+ `docs/BOT_ONBOARDING.md`（未配置 Bot 自对齐与四关验收接入指南：慢变定位卡 ≤ 50 行 / 2.5 KB、动态现状走 `item.py snapshot`、收尾门禁跑 `check_repo.py --with-doctor`）+ `docs/records/TEMPLATE.md` + `docs/postmortem/README.md` + `.scratch/BRIEF.TEMPLATE.md` + `.scratch/ITEM.TEMPLATE.md` + `.scratch/SPEC.TEMPLATE.md`。
- **4 个可组合语言包（按 Copier 勾选条件装配）**：
  - **Python 包**：`pyproject.toml`（`uv` + `ruff` + `pytest` + Pydantic v2）、`.python-version`、`docs/guides/python.md`。
  - **Go（+ 可选 MyGo）包**：`go.mod`、`docs/guides/go.md`（含无头 CLI 契约、零 CGO 进程控制与可选 MyGo 主线程约束）。
  - **TypeScript / Web 包**：`docs/guides/ts-web.md`（`bun` 优先、类型检查先于 build、视觉盲审合同；支持 Astro / Vue / Nuxt / React / Vite）。
  - **混合桥接叠加包**：`docs/guides/hybrid-bridge.md`（统一 API 信封、首启就绪握手、主线程调度与双端事件契约）。

## 使用方式

使用 Copier 创建新项目（支持后续 `copier update` 增量同步模板升级）：

```bash
uvx copier copy templates/project-template <target_dir>
```

初始化目标仓库后启用本地 Git 钩子：

```bash
git init && git config core.hooksPath .githooks
```

建好项目后若要用 Owner Bot 接管：Bot 侧通用模板见 [`../owner-bot-template/README.md`](../owner-bot-template/README.md)，使用 Orca 宿主时按 [`../owner-bot-template/adapters/orca/README.md`](../owner-bot-template/adapters/orca/README.md) 操作。

## 自测矩阵

运行零依赖自测脚本，矩阵渲染 5 种栈组合（纯 Python、Go+MyGo、TS/Astro、TS/React、Python+Vue 混合），并在临时目录校验每个生成物的 `PROJECT.yaml` 慢变块、`check_repo.py --with-doctor`、`item.py snapshot --json`、`item.py` 与 `commit-msg` 门禁：

```bash
python3 templates/project-template/test_template.py
```
