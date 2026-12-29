---
origin: original
---

# Orca 适配指引（Owner Bot）

面向按 `templates/project-template` 建好项目仓、想用 Orca 作为编排宿主的场景。通用规则以 [`../../README.md`](../../README.md) 和项目仓内的 `docs/BOT_ONBOARDING.md` 为准；本文件只写 Orca 宿主上的操作步骤。

## 前置条件

- Orca 正在运行：`orca status --json` 可返回状态。
- 项目仓已按 `templates/project-template/README.md` 初始化，并通过 `python3 <project-repo>/scripts/check_repo.py --with-doctor`。
- 本机已有至少一个 Bot，用来发起创建命令。若一个 Bot 都没有，`orca bot create` 没有可运行的 Bot 对话，需先在 Orca 界面建一个（此入口不在本指引范围）。

## 第 1 步：在 Orca 中登记项目并取得工作树选择器

```bash
orca repo add --path <项目绝对路径> --json
orca worktree ps
```

项目已登记时跳过 `repo add`。`orca worktree ps` 会列出工作树，取其中的 `name:<名称>` 或 `id:<id>` 作为下一步的 `--worktree` 值；项目还没有工作树时，先在 Orca 中打开项目并创建一个。

## 第 2 步：发起创建 Bot

在**已有 Bot 的对话里**运行：

```bash
orca bot create --offer \
  --name <bot-name> \
  --purpose "<一句话说明该 Bot 负责什么>" \
  --worktree <name:工作树名或 id:工作树id>
```

可选参数：`--agent <agent>`、`--model <id>`、`--effort <level>`、`--template <id>`、`--does/--watches/--reports`。参数以 `orca bot create --help` 为准。

命令只提交一张卡片；在 owner 点“Create bot”之前不会创建。`--purpose` 会写入 `SOUL.md` 第一段。

## 第 3 步：把模板文件落到 Bot Home

Orca 的 Bot Home 是 `~/.orca/bots/<bot-name>/`，不要放到项目仓里，也不要按通用模板示例放到 `.local/bots/`。

| 模板文件 | Orca 落点 | 说明 |
|---|---|---|
| `SOUL.md` | `<bot-home>/SOUL.md` | 保留第 2 步 `--purpose` 写入的首段（`orca bot list` 会展示第一段用途）；复制模板时**去掉顶部 `origin: original` frontmatter**，将正文合并到首段之后，替换 `<Owner 名称>`、`<目标项目或业务领域>`、`<PROJECT.yaml 路径或业务工作区路径>` 等占位字段，并保留自主可逆维护白名单与跨 Bot 事实边界 |
| `MEMORY.md` | `<bot-home>/MEMORY.md` | 由 Orca 托管，**不要整文件覆盖**；新增条目在第 4 步让 Bot 写入（或按 `orca bot memory --help` 维护），每行一条、带 `YYYY-MM-DD`、维持 ≤ 3 KB、零密钥；删改单行用 `orca bot memory forget --fact '<该行原文>'`，直接手改会在回合结束后被还原；外部 Agent 的跨 Bot 结论优先发消息或写 `memory/<topic>.md`，禁止无检索直接追加 |
| `memory/orchestration.md` | `<bot-home>/memory/orchestration.md` | 按模板原样保留（包含通用角色分层、5 项派发契约、sub-agent 边界与第 4 关清场流程），须与模板 SHA-256 精确一致，勿手改同步副本 |
| `memory/project-overview.md` | `<bot-home>/memory/<project-slug>-overview.md` | 慢变定位卡模板（硬预算 **≤ 50 行 / 2.5 KB**）；可先拷入 `<bot-home>/memory/project-overview.md` 供第 4 步参照，生成 `<project-slug>-overview.md` 后删除占位模板；只写慢变事实与负约束，动态现状用 `item.py snapshot` 现场探测，严禁手抄 |
| —（宿主运行态映射） | `<bot-home>/memory/host-runtime.md` | 仅留在宿主 Bot Home，按本机 `orca agent models` 填写三级分级下沉（轻量执行档 / 中档 sub-agent 档 / 重模型升级档）的 agent/model 映射与 Orca 派发规则（见下方小节） |
| `agent-card.yaml` | `<bot-home>/agent-card.yaml` | 填写 `id`、`name`、`mission` 与 `project_manifest`（指向项目仓 `PROJECT.yaml`）；Orca 不生成此文件；指针过期属于自主可逆维护，直接同步并在回复末带过 |
| `TERMINOLOGY.md` | `<bot-home>/TERMINOLOGY.md` | 按模板保留 |
| `protocol/` | `<bot-home>/protocol/` | 使用本地信封总线时再复制 |
| — | `<bot-home>/AGENTS.md`、`CLAUDE.md`、`bot.json` | 由 Orca 生成和维护，不要手改 |

### 记忆写入规程与自主可逆维护边界

- **删改走宿主命令**：删除或替换 `MEMORY.md` 旧条目一律先运行 `orca bot memory forget --fact '<该行原文>'`（保留完整原文），再写入新事实；禁止直接编辑文件，否则 Orca 会在回合结束后还原。清理后保持 `MEMORY.md` 每行一条、带 `YYYY-MM-DD`、**≤ 3 KB**。
- **自主可逆维护白名单**：修正本 Bot Home 笔记里确凿过期的客观事实、用宿主命令清理过期/重复/断链条目、同步 `agent-card.yaml` 指针，属于可逆内部维护，必须直接落地并在回复末一句带过，不得反问人类。
- **跨 Bot 事实边界**：每个 Bot 只维护自己管辖域的慢变事实，不得在自己笔记里抄写另一个 Bot 管辖域的动态状态；横向 Bot 完成影响某项目仓的外部变更后，向对应 Owner Bot 发单行事实同步。外部 Agent 写跨 Bot 结论优先发消息或写 `memory/<topic>.md` 专题文件，禁止无检索直接追加 `MEMORY.md`。

### 补写本机分级下沉映射（`<bot-home>/memory/host-runtime.md`）

先在本机运行 `orca agent models`（或查看 Orca 设置中的可用 agent/model），在 `<bot-home>/memory/host-runtime.md` 落盘本机双轴三级下沉映射，禁止以主观“稍有难度”跳过第 1 档或默认直上重模型：

```markdown
# Orca 本机执行器与双轴分级下沉映射

| 算力档位 | 适用角色 / 场景 | 本机 Agent / Model | 工作树策略 |
|---|---|---|---|
| **第 1 档 · 轻量执行档（独立 Worker 唯一默认首选）** | 所有方案/清单已明确的独立 Worker：`执行·<任务>`、`轻量执行·<事项>`、`盲审·<对象>`（含功能实现、按单返修、合并归档、门禁、实测与盲审） | `<填写本机轻量独立执行器与默认模型>` | 写盘/实现/归档/带构建副作用的盲审走隔离 worktree；纯只读门禁核验加只读红线即可，事后核对 `git status` 干净 |
| **第 2 档 · 中档 Sub-agent 与失败重试档** | ① 当前执行器内 `sub-agent` 并行调研/多文件核验的默认模型；② **仅在第 1 档实跑失败/卡住 1 次后**的独立 Worker 失败重试档 | `<填写当前执行器内 sub-agent 默认中档模型；第 1 档失败重试时再用于独立 Worker>` | 常规仅在当前执行器内以 `sub-agent` 运行；不得与第 1 档并列作为常规独立 Worker 入口 |
| **第 3 档 · 重模型档（无样板原创 / 高难监工升级）** | 无样板 0→1 原创打样（`主责·<模块>`）、复杂架构终审、长驻直连审阅、系统性根因排查（`监工·<专项>`），或第 2 档重试仍失败的难题 | `<填写本机高难重模型 agent 与 model>` | 主责/监工只读调研可共享；涉及改码或打样写盘走隔离 worktree |

## 派发硬规则
- **独立 Worker 轴**：`执行·` / `轻量执行·` / `盲审·` **一律先派第 1 档轻量执行器**；仅满足「① 第 1 档已实跑失败/卡住（先升第 2 档重试，仍不行再升第 3 档）」或「② 无样板 0→1 原创打样 / 监工 / 宿主独占能力」时才可跳过第 1 档，并在派发首段写明命中的硬条件（禁止以“稍有难度”跳过第 1 档）。
- **会话内 sub-agent 轴**：在当前执行器内调 `sub-agent` 时，默认显式指定第 2 档中档模型（禁止默认继承重模型）；确有高难局部推理才显式升第 3 档。
- 派发正文首段必须按 `memory/orchestration.md` 填齐 5 项派发契约（角色、读写与工作树边界、必读入口、sub-agent 授权、准出与回传）。

## 可选本机外部通道（按需填写，无则省略）
- 若本机启用了桌面端对话桥、高分生图等外部通道，只在此登记简短指针（适用场景、队列并发/串行边界、是否回读与已知限制），完整操作手册集中放本机私有文档单一事实源，不在多只 Bot 重复复制，也不写入公开模板。
```

## 第 4 步：让 Bot 对齐项目

在新建 Bot 的对话里首次发言，让它按项目仓的 `docs/BOT_ONBOARDING.md` 只读完成体检与登记：

1. 读取项目仓的 `docs/BOT_ONBOARDING.md`、`PROJECT.yaml`、`AGENTS.md`、`docs/TERMINOLOGY.md`、`scripts/README.md`，以及本 Bot Home 的 `memory/orchestration.md`、`memory/host-runtime.md`。
2. 只读运行 `python3 <project-repo>/scripts/check_repo.py --with-doctor`、`python3 <project-repo>/scripts/item.py snapshot --json` 与 `python3 <project-repo>/scripts/item.py intake --json`；动态现状以 `snapshot` 输出为准，不手抄进笔记；若发现未归档的 `.scratch/` 零散事项，按 `docs/BOT_ONBOARDING.md` 第 3 步整理为待验收清单，不擅自归档或改仓。
3. 参照 `memory/project-overview.md` 慢变定位卡模板（若第 3 步未拷入，直接按固定字段：仓库路径与 `PROJECT.yaml` 指针、项目定位与核心体验底线、非标准约定与反直觉踩坑负约束、跨 Bot 管辖分工指针、长期保留意图、现行文档与验证入口）生成 `memory/<project-slug>-overview.md`，硬预算 ≤ 50 行 / 2.5 KB；不写版本号、最近提交或门禁数字等动态快照；若拷入了占位模板，生成后删除。
4. 在 `MEMORY.md` 写入带日期的项目索引（指向 `memory/<project-slug>-overview.md`），并登记项目验证命令、公开边界、Worktree 红线以及派发规则入口（`memory/orchestration.md` + `memory/host-runtime.md`），维持 ≤ 3 KB；删改旧条目走 `orca bot memory forget --fact '<原文>'`。

可直接复制以下首轮指令发给新建 Bot（替换尖括号内容）：

```text
请先只读接入项目 <项目绝对路径>（严禁修改项目仓任何文件）：
1. 依次读取项目仓的 docs/BOT_ONBOARDING.md、PROJECT.yaml、AGENTS.md、docs/TERMINOLOGY.md、scripts/README.md，以及你自己的 memory/orchestration.md 和 memory/host-runtime.md。
2. 在项目仓根目录运行 python3 <project-repo>/scripts/check_repo.py --with-doctor、python3 <project-repo>/scripts/item.py snapshot --json 和 python3 <project-repo>/scripts/item.py intake --json。
3. 按项目真实情况在你的 Bot Home 生成 memory/<project-slug>-overview.md 慢变定位卡（≤ 50 行 / 2.5 KB；覆盖仓库路径与 PROJECT.yaml 指针、项目定位与核心体验底线、非标准约定与反直觉踩坑负约束、跨 Bot 管辖分工指针、长期保留意图、现行文档与验证入口；不要手抄当前版本、提交或门禁数字等动态快照；如存在占位模板 memory/project-overview.md 生成后请删除）。
4. 在 MEMORY.md 写入带今日日期的项目索引（指向该定位卡），以及验证命令、公开边界、Worktree 红线和派发规则入口（memory/orchestration.md、memory/host-runtime.md），维持 ≤ 3 KB。
5. 完成后向我汇报：item.py snapshot --json 的当前状态摘要、门禁命令与结果、慢变定位卡要点、是否有未归档的 .scratch/ 事项待验收，以及后续派发时的三级分级下沉档位与 5 项派发契约。
```

## 第 5 步：验收

```bash
orca bot list
orca bot tools --bot <bot-name>
python3 scripts/audit_orca_bots.py --bot <bot-name>
```

- `orca bot list` 能看到该 Bot，且用途描述与 `SOUL.md` 第一段一致（不含 `origin: original` 或未替换占位符）。
- `orca bot tools --bot <bot-name>` 能列出工具；需要登录或有异常时会注明。
- 新建 Bot 的对话能正常响应，并只读跑通项目门禁。
- `python3 scripts/audit_orca_bots.py --bot <bot-name>` 退出码为 0：`MEMORY.md` 在 3 KB 内且无重复/断链，`SOUL.md` 无 `origin: original` 残留与未替换占位符，`memory/orchestration.md` 与模板 SHA-256 一致，基础文件与 `agent-card.yaml` 的 `project_manifest` 指针存在，慢变定位卡 ≤ 50 行 / 2.5 KB 且无断链。
- `<bot-home>/memory/<project-slug>-overview.md` 已生成为慢变定位卡（≤ 50 行 / 2.5 KB，无残留 `project-overview.md` 占位模板），`<bot-home>/memory/host-runtime.md` 已按本机可用模型填好三级分级下沉映射，`MEMORY.md` 有对应索引与派发规则入口且 ≤ 3 KB。
- 让 Bot 现场运行 `python3 <project-repo>/scripts/item.py snapshot --json` 复述当前分支/提交、活跃 items、门禁命令与结果，并复述慢变定位卡要点、派发 Worker 的角色前缀、5 项派发契约与 sub-agent 选用边界，核对与仓库实际输出及规范一致。
- 项目仓 `git status` 干净，说明 Bot 没有直接改仓内文件。

需要调整默认 agent/model/effort 时：

```bash
orca bot set --bot <bot-name> --agent <agent> --model <id> --effort <level>
```

## 常见问题

- **`Run this from a bot's chat.`**：`orca bot create` 只能在已有 Bot 的对话里运行。
- **字段或参数变化**：以当前安装版本的 `orca bot create --help` 为准。
- **`--worktree` 填普通路径不生效**：它接受 `orca worktree ps` 输出的 `name:` 或 `id:` 选择器。
- **误改了 `AGENTS.md`/`CLAUDE.md`/`bot.json`**：Orca 会覆盖这些文件，规则写到 `SOUL.md`、`MEMORY.md` 或 `memory/` 下。
- **直接手改 `MEMORY.md` 后被还原**：删改旧条目必须使用 `orca bot memory forget --fact '<该行原文>'`，再写入新事实；不要绕过宿主直接改文件。
- **`audit_orca_bots.py` 报 `orchestration.md` 与模板不一致**：从模板原样重新复制该文件，不要手改同步副本。
