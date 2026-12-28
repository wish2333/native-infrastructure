---
origin: original
---

# 贡献与演进规范

本仓库既是正在运行的真实工作台，也是对外开源的 AI-Native 实践框架。

## 1. 来源声明（`origin`）

每份技能、SOP 与实质性文档都必须在 YAML frontmatter 中声明 `origin`：

- `origin: original` — 基于本工作台一手实践编写。
- `origin: adapted` — 改编自外部上游；须注明上游 URL 及具体改动。
- `origin: reference` — 指向外部项目的纯索引或目录（不复制第三方源码进本仓）。

## 2. 引入外部实践（A/B 门禁）

不要把流行工作流直接塞进主干，统一走四步闭环：

1. 基于 `experiments/TEMPLATE.md` 新建 `experiments/YYYY-MM-slug.md`。
2. 在同一组真实任务上对比 **A（当前基线）** 与 **B（候选方案）**。
3. 记录收益、新增复杂度与失败边界。
4. 给出唯一结论：`adopt`、`adapt` 或 `reject`。保留 `reject` 记录——被证伪的思路同样有价值。

## 3. 公开边界与安全

- `.gitignore` 采用**纯白名单模式**，严禁在 `.gitignore` 里列举私有目录名或个人路径。
- 设备路径、本机叠加表、会话归档、外部克隆与私有技能统一放在 `<ai_home>/.local/`（或用户指定的仓库外路径，见 `bootstrap/SETUP.md`）。
- 严禁提交 API key、token、凭据或个人隐私数据。
- 每次提交前运行 `python3 scripts/check_public_boundary.py`。
- 每个 clone 启用一次本地预提交钩子：`git config core.hooksPath .githooks`。

## 4. 跨平台脚本与可执行文档

- **优先跨平台 Python 3**：公开目录禁止新增 `.sh` / bash 专用脚本，确保 macOS、Linux、Windows 终端行为一致。
- **脚本自带说明**：每个脚本子目录配 `README.md`，每个脚本提供模块 docstring 与 `--help`，通过 CLI 参数或环境变量接收路径，缺失必填项或外部依赖时立刻报错退出。
- **公开文档零僵尸命令**：公开跟踪的任意 Markdown 文档里出现本仓可执行脚本调用或 `scripts/`、`skills/` 脚本路径，必须在仓库内真实存在（禁用本仓 `scripts/<placeholder>` 逃生口；模板文档示范下游项目仓命令须显式加 `<project-repo>/` 前缀，由 `python3 scripts/check_skills.py --check-counts` 强制检查）。
- **协议边界**：没有明确开源协议的第三方代码不得 vendor 进公开仓，改为通过环境变量、参数或 `machine.yaml` 引用外部克隆。
