# AI-Native 工作台

一个**直接把真实工作根目录作为公开开源主仓**的跨设备 AI-Native 工作台框架。

不再在杂乱的本地目录旁边另建“展示副本”。本仓库通过**白名单 `.gitignore`** 和**双层技能登记表**，把私有数据、本机路径和个人配置彻底隔离在仓库之外，同时保持公开框架本身结构清晰、开箱可检。

## 核心分层（自带 vs 本机可指定）

| 层次 | 位置 | 内容 |
|---|---|---|
| **原创框架与展示层** | `skills/core/`、`sops/`、`docs/`、`templates/`、`experiments/` | 随仓库分发的原创核心技能、跨工具 SOP、架构/ADR、一手观点、正式模板、A/B 评测记录与脱敏样例 |
| **外部技能纯意图目录** | `skills/external/` | 上游仓库地址、安装说明与参数化软链脚本（`install.py`）——不 vendor 第三方源码，也不手抄动态版本/hash |
| **本机私有与可变状态** | `<ai_home>/.local/`（已被 `.gitignore` 忽略；跨设备个人私有技能/插件另置独立私有仓） | `machine.yaml`、个人模板副本、会话归档与状态、外部仓库克隆、私有技能叠加表、禁词表（零密钥入仓） |

## 新设备快速开始

1. 克隆本仓库到任意目录（以下记为 `<ai_home>`）。
2. 先跑只读体检，检测本机配置、默认落点与边界安全：
   ```bash
   python3 scripts/setup_check.py
   ```
3. 按 [`bootstrap/SETUP.md`](bootstrap/SETUP.md) 逐项确认缺失项（采用默认值 `<ai_home>/.local/`、指定自定义路径，或跳过可选项），并把 `bootstrap/machine.example.yaml` 复制为 `<ai_home>/.local/machine.yaml`。
4. 检查外部技能、双层登记表与仓库门禁：
   ```bash
   python3 skills/external/install.py --check
   python3 scripts/registry.py --check
   python3 scripts/check_skills.py --check-counts
   python3 scripts/check_public_boundary.py
   ```
5. 核对 planned 变更无误后再执行 `--apply`。

## 仓库目录总览

- `AGENTS.md` — 轻量、工具无关的全局规则与路由。
- `CONTRIBUTING.md` — 来源声明（`origin`）、A/B 准入门禁、安全边界与跨平台脚本规范。
- `CHANGELOG.md` — 只记录已验证的框架改动与关键决策。
- `bootstrap/` — 新设备引导（`SETUP.md`）、`machine.example.yaml`、3 份个人配置空白模板，以及跨设备公开工具链清单源 `software.public.json` 与自动生成视图 [`SOFTWARE.md`](bootstrap/SOFTWARE.md)。
- `skills/` — `core/`（核心技能）、`templates/`（预留）、`external/`（纯意图目录与安装脚本）、`registry.public.json`。
- `sops/` — 可移植的标准操作流程（开发、阅读、知识治理、会话归档、规则晋升、上下文 ROI 审计）。
- `templates/` — 转正后的正式模板：`owner-bot-template/`（宿主无关的 Owner Bot Home 与跨 Bot 协议）与 `project-template/`（Copier 双层项目仓模板）。
- `experiments/` — A/B 评测模板（`TEMPLATE.md`）与采纳/拒绝记录，保留历史实验证据。
- `docs/` — `architecture/`（架构）、`decisions/`（ADR）、`opinions/`（实践后的一手观点）、`examples/`（虚构脱敏样例）。
- `scripts/` — `setup_check.py`（只读体检）、`registry.py`（双层登记合并与软链装配）、`check_skills.py`（技能与文档门禁）、`check_public_boundary.py`（公开边界校验），以及 `session-archive/` 跨平台归档脚本。

## 参考来源

- [`grapeot/context-infrastructure`](https://github.com/grapeot/context-infrastructure) — 可复用层 / 展示层 / 不可复用层的结构切分。
- [`cursor/plugins` `pstack`](https://github.com/cursor/plugins/tree/main/pstack) / [`gannonh/open-pstack`](https://github.com/gannonh/open-pstack) — 单一事实源与自动化校验门禁。
- [`AGENTS.md`](https://github.com/agentsmd/agents.md) 与 `SKILL.md` 开放约定 — 跨工具最小公约数。

## 许可证

[MIT](LICENSE)
