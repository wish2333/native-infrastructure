---
origin: original
---

# 新设备初始化指南（`SETUP.md`）

本指南面向在新设备或副机上初始化本工作台的 Agent 与使用者。核心原则是：**默认全部私有数据收口到 `<ai_home>/.local/`，不准到处乱放；先检测与询问，用户确认后再写入；任何私有路径不得误落入公开跟踪目录。**

## 一、先分清「本目录自带」与「本机可指定」

| 类别 | 项 | 归属 | 默认位置 | 是否必须 |
|---|---|---|---|---|
| **本目录自带**（随 Git 同步） | `AGENTS.md`、`README.md`、`sops/`、`docs/`、`templates/`、`experiments/`、`skills/core/`、`skills/external/`、`scripts/`、`bootstrap/` | 公开仓 | `<ai_home>/` | 克隆即有 |
| **公开通用工具链** | `bootstrap/software.public.json`（纯意图源）、`bootstrap/SOFTWARE.md`（自动生成视图） | 公开仓 | `<ai_home>/bootstrap/` | 克隆即有 |
| **本机配置** | `machine.yaml`、`registry.local.json`、`deny-patterns.txt`、`USER/SOUL/COMMUNICATION.md` | 本机私有 | `<ai_home>/.local/` | 建议配置 |
| **外部仓库** | `external_repos_dir`（如 `open-pstack`） | 本机可指定 | `<ai_home>/.local/repos` | `dev` 档需要 |
| **会话内容积累** | `session_archive_dir`、`session_archive_state_dir`、`ai_session_export_dir` | 本机可指定 | `<ai_home>/.local/session-archive/{archive,state}` 与 `<ai_home>/.local/upstream/ai_session_export` | 用归档 SOP 时需要 |
| **全局技能落点** | `agents_home`（含 `.skill-lock.json`） | 本机约定 | `${HOME}/.agents` | 建议保留默认 |
| **私有自研技能仓** | `private_skills_repo` | 本机可选 | 无默认（未指定则跳过） | 可选 |
| **私有软件登记目录** | `software_registry` | 本机可选 | 无默认（未指定则跳过） | 可选 |
| **本机笔记库** | `vault_root` | 本机可选 | 无默认（未指定则跳过，不建空库） | `knowledge` 档需要 |

路径解析优先级（所有脚本一致）：**`CLI 参数 > 环境变量 > machine.yaml > <ai_home>/.local/ 默认值`**。

## 二、标准五步闭环（检测 → 提醒 → 询问 → 指定 → 校验）

### 第 1 步：只读体检

```bash
python3 scripts/setup_check.py
python3 scripts/check_software_public.py --check
```

`setup_check.py` 同时核对公开工具链纯意图清单 `bootstrap/software.public.json` 是否存在，并在 `machine.yaml` 配置了 `software_registry` 时校验其存在且未落入公开跟踪目录。`check_software_public.py --check` 校验 `bootstrap/software.public.json` schema 与自动生成的 `bootstrap/SOFTWARE.md` 是否精确一致。

输出状态含义：
- `OK`：已显式配置且路径存在。
- `DEFAULT`：未显式写入，当前命中 `<ai_home>/.local/` 默认落点且已存在。
- `MISSING`：必须项缺失，需要补建或指定。
- `OPTIONAL`：可选项尚未启用，默认跳过，不会报错。
- `FAIL`：发现私有路径误指公开跟踪目录，必须先修正再继续。

### 第 2 步：提醒并逐项询问用户

Agent 根据体检结果，向用户逐项确认以下缺失或未指定项（**不要默默跳过，也不要擅自创建可选目录**）：

1. `machine.yaml`：是否从 `bootstrap/machine.example.yaml` 复制到 `<ai_home>/.local/machine.yaml`（或指定 `$AI_WORKSPACE_CONFIG`）？
2. `profiles`：本机开启哪些档位（默认 `core`；开发机加 `dev`；有笔记库加 `knowledge`）？
3. 外部仓库与会话归档：直接沿用 `<ai_home>/.local/` 默认落点，还是指定自定义路径？
4. 可选项：是否有需要接入的私有技能仓（`private_skills_repo`）、私有软件登记目录（`software_registry`）或本地笔记库（`vault_root`）？
5. 个人偏好模板：是否把 `bootstrap/templates/{USER,SOUL,COMMUNICATION}.md` 复制到 `<ai_home>/.local/` 并开始填写？

**安全红线**：`machine.yaml` 只存路径与开关，严禁写入 API key、token 或密码。密钥放在系统钥匙串或已忽略的 `.env.local` 中（可参考根目录 `.env.example`）。

### 第 3 步：检查外部技能与双层登记表

```bash
python3 skills/external/install.py --check
python3 scripts/registry.py --check
```

- `install.py --check` 会检查 `external_repos_dir` 下已克隆的外部技能仓，并只读列出 `npx-skills` 集合（事实源在 `${HOME}/.agents/.skill-lock.json`）。
- `registry.py --check` 会合并 `skills/registry.public.json` 与本机 `registry.local.json`，只读预览软链差异。
- **向用户展示计划变更并获得确认后**，再分别执行 `--apply`。

### 第 4 步：公开边界与防漂移校验

若本机需要向公开仓提交改动，先维护 `<ai_home>/.local/deny-patterns.txt`（也可放在 `$AI_DENY_PATTERNS` 或 `~/.config/ai-workspace/deny-patterns.txt`），再运行：

```bash
python3 scripts/setup_check.py
python3 scripts/check_software_public.py --check
python3 scripts/check_skills.py --check-counts
python3 scripts/check_public_boundary.py
```

`check_software_public.py --check` 校验 `bootstrap/software.public.json` schema 与 `bootstrap/SOFTWARE.md` 是否精确匹配 `--render` 输出；改清单后请运行 `python3 scripts/check_software_public.py --render` 重新生成，禁止手改视图。

#### 本地禁词表 `deny-patterns.txt` 维护标准

1. **只录入经核验的高信号私有标识**（每行一个字面子串或 `re:<正则>`）：
   - 机器身份：系统用户名、主机名、`machine_id`。
   - 内网地址：非公网 IP 或内部域名。
   - 私有数据根与私有仓库名：不得出现在公开文档中的目录名或本地工具名。
2. **避开通用英文词**：不要把 `workspace`、`memory`、`repos` 等常见词直接写进禁词表；短前缀用 `re:\bname\b` 边界匹配；不要拦截 `skills/external/CATALOG.md` 里有意公开的上游仓名。
3. **验证零误报**：每次修改后跑 `python3 scripts/check_public_boundary.py` 确认 exit `0`。

## 三、三档配置示例

### 最小可用（仅 `core`）

```yaml
machine_id: "laptop-min"
os: "macos"
roots:
  ai_home: "${HOME}/AI"
  agents_home: "${HOME}/.agents"
profiles:
  - core
```

其余目录自动回退到 `<ai_home>/.local/`；可选项（`private_skills_repo`、`vault_root`）跳过不建。

### 开发机（`core` + `dev` + 会话归档）

```yaml
machine_id: "dev-workstation"
os: "linux"
roots:
  ai_home: "${HOME}/AI"
  agents_home: "${HOME}/.agents"
  external_repos_dir: "${HOME}/AI/.local/repos"
  session_archive_dir: "${HOME}/AI/.local/session-archive/archive"
  session_archive_state_dir: "${HOME}/AI/.local/session-archive/state"
  ai_session_export_dir: "${HOME}/AI/.local/upstream/ai_session_export"
local_registry: "${HOME}/AI/.local/registry.local.json"
deny_patterns: "${HOME}/AI/.local/deny-patterns.txt"
profiles:
  - core
  - dev
```

### 完整个人机（自定义笔记库 + 私有技能仓）

```yaml
machine_id: "home-mac"
os: "macos"
roots:
  ai_home: "${HOME}/AI"
  agents_home: "${HOME}/.agents"
  external_repos_dir: "${HOME}/AI/.local/repos"
  session_archive_dir: "${HOME}/AI/.local/session-archive/archive"
  session_archive_state_dir: "${HOME}/AI/.local/session-archive/state"
  ai_session_export_dir: "${HOME}/AI/.local/upstream/ai_session_export"
  private_skills_repo: "${HOME}/AI/.local/private-skills"
  vault_root: "/path/to/your/knowledge-base"
local_registry: "${HOME}/AI/.local/registry.local.json"
deny_patterns: "${HOME}/AI/.local/deny-patterns.txt"
profiles:
  - core
  - dev
  - knowledge
```
