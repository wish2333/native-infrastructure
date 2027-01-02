---
origin: original
---

# Orca 适配指引（Owner Bot）

面向按 `templates/project-template` 建好项目仓、使用 Orca 作为编排宿主的场景。通用规则以 [`../../README.md`](../../README.md) 和项目仓内的 `docs/BOT_ONBOARDING.md` 为准；本文件收口 Orca 宿主专有命令、路径与官方中英文术语映射。

## 前置条件

- Orca 正在运行：`orca status --json` 可返回状态。
- 项目仓已按 `templates/project-template/README.md` 初始化，并通过 `python3 <project-repo>/scripts/check_repo.py --with-doctor`。
- 本机已有至少一个 Bot，用来发起创建命令。若一个 Bot 都没有，`orca bot create` 没有可运行的 Bot 对话，需先在 Orca 界面建一个（此入口不在本指引范围）。

## Orca 官方中英文术语与实体映射

基于 Orca 官方 CLI 与中文 UI 语言包，将主仓库通用术语与 Orca 宿主实体逐一锚定，禁止混称：

| Orca 英文 | Orca 官方中文 | 主仓库对应概念与使用说明 |
|---|---|---|
| `Item` | **事项** | Bot 面向 owner 的交付/决策条目（`orca bot item add/set/link/list/show/done/cancel`）；**不同于**项目仓 `.scratch/<slug>/` 本地工作包 |
| `Task` | **任务** | 编排层执行单元（`orca orchestration task-create/task-list/task-update`），归属某个 Run，可带 `--deps/--parent` |
| `Dispatch` | 派发记录（UI 混称派遣/调度/已派发） | 单次受监督工作者的派发实例（`dispatch:<id>`、`worker-show`/`worker-stop`）；与通用模板的「4 项派发首段（派发契约）」无关 |
| `Run` | 编排批次（通用 UI 称“运行”） | 编排命名空间与 home inbox（`orca orchestration run-create/run-current/run-list`）；首次 `worker-start --spec` 自动建立 |
| `Worker` | **工作者**（个别横幅称“工作智能体”） | 经 `orca orchestration worker-start` 启动的独立受监督工作者，对应一条 `Dispatch` |
| `subagent` | **子智能体**（`child agents` 同译） | 当前 Agent 运行时会话内拉起的子智能体；仅用于极轻局部检索，重模型宿主须显式选中档防继承，不替代第 1 档轻量工作者（Worker） |
| `--spec` / `--spec-file` | CLI 标志（无中文） | 派发工作者/任务时的完整自包含任务书，**对应项目仓 `.scratch/<slug>/BRIEF.md`，而不是规格文档 `spec.md`** |
| `Worktree` / `Workspace` | **工作树** / **工作区** | Git 分支目录为工作树；Orca 工作区同时涵盖 Git 工作树与文件夹工作区（`folder:<id>`） |
| `Project` / `Repo` | **项目** / **仓库** | `orca project` 是可含多仓的持久项目；`orca repo add` 登记单个代码仓（对应项目仓 `PROJECT.yaml`） |
| `Needs you` / `Waiting` | **需要你** / **等待中** | `Needs you` 需 owner 拍板（`orca bot item set <n> --status needs-you --comment '...' --ask '<问题>' [--option '...']`）；`Waiting` 仅用于无工作者的外部等待并须配唤醒机制 |
| `handoff` | **移交** / 交接 | `orca orchestration send --to bot:<name> --type handoff` 表示把工作交出并停止；不同于需要监工回传的编排任务，也不同于本地 `.local/bus/` 文件信封 |
| `mail` | **代理消息**（UI 称“消息”） | `orca orchestration send/check/reply`（以及 `inbox`）；**在 Orca 环境下跨 Bot 协作优先使用代理消息/移交，不优先写 `.local/bus/` 文件信封** |
| `Ticket` / `Issue` | 工单 / **议题** | Orca 内部**不用 Ticket**，Ticket 仅限 Jira/Linear 外部技能；Issue 对应外部议题 |

### 本地工作包状态（`item.py`）与 Orca 事项状态对照

项目仓 `.scratch/<slug>/ITEM.md`（由 `<project-repo>/scripts/item.py` 维护）是**本地工作包账本**，与 Orca 事项（`orca bot item`）分层管理，两套状态**不是 1:1 自动同步**，通过 `Host Item Ref` 手动登记关联编号：

| 本地工作包状态（`item.py`） | 本地含义 | 对应 Orca 事项操作与状态（`orca bot item`） |
|---|---|---|
| `open` | 仓内已建本地工作包，待开工 | `planned`（已计划） |
| `in-progress` | 仓内推进中 | `in-progress`（进行中；启动工作者时传 `worker-start --item <n>` 自动关联并切换） |
| `blocked` | 仓内依赖阻塞 | 若无工作者且等待外部事件，在 Orca 置 `waiting`（等待中）并配唤醒；若有工作者处理则保持 `in-progress` |
| `pending-approval` | 仓内挂起待决策 | 由 Owner Bot 在 Orca 置 `needs-you`（需要你）并附 `--comment` / `--ask` / `--option` |
| `resolved` | **本地执行侧已交货，待四关验收** | **保持 `in-progress` 或转 `needs-you` 呈报验收，此时尚未闭环，不得标 `done`** |
| `archived` | 已通过四关验收、沉淀冷存档并迁入 `_archive/` | 在 Orca 执行 `orca bot item done <n>`（已完成）；取消则用 `orca bot item cancel <n>`（已取消） |

## 第 1 步：在 Orca 中登记仓库并取得工作树选择器

```bash
orca repo add --path <项目绝对路径> --json
orca worktree ps
```

仓库已登记时跳过 `repo add`。`orca worktree ps` 会列出工作树与工作区，`--worktree` 支持的选择器包括：`identity:<identity>`、`id:<repo-id>::<path>`、`folder:<id>`、`name:<名称>`、`branch:<分支>`、`issue:<编号>`、`path:<路径>` 以及 `active` / `current`；项目还没有工作树时，先在 Orca 中打开项目并创建一个。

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

Orca 的 Bot Home 是 `~/.orca/bots/<bot-name>/`，不要放到项目仓里，也不要放到 `.local/bots/`。

| 模板文件 | Orca 落点 | 说明 |
|---|---|---|
| `SOUL.md` | `<bot-home>/SOUL.md` | 保留第 2 步 `--purpose` 写入的首段（`orca bot list` 会展示第一段用途）；复制模板时**去掉顶部 `origin: original` frontmatter**，将正文合并到首段之后，替换 `<Owner 名称>`、`<目标项目或业务领域>`、`<PROJECT.yaml 路径或业务仓库/目录路径>` 等占位字段，并保留自主可逆维护白名单与跨 Bot 事实边界 |
| `MEMORY.md` | `<bot-home>/MEMORY.md` | 由 Orca 托管，**不要整文件覆盖**；新增条目在第 4 步让 Bot 写入（或按 `orca bot memory --help` 维护），每行一条、带 `YYYY-MM-DD`、维持 ≤ 3 KB、零密钥；删改单行必须用 `orca bot memory forget --fact '<该行原文>'`，直接手改会在回合结束后被还原；外部 Agent 的跨 Bot 结论优先发代理消息或写 `memory/<topic>.md`，禁止无检索直接追加 |
| `memory/orchestration.md` | `<bot-home>/memory/orchestration.md` | 按模板原样保留（包含通用角色分层、三级分级下沉、4 项派发首段与第 4 关清场流程；宿主专有防呆见下节），须与模板 SHA-256 精确一致，勿手改同步副本 |
| `memory/project-overview.md` | `<bot-home>/memory/<project-slug>-overview.md` | 慢变定位卡模板（硬预算 **≤ 50 行 / 2.5 KB**）；可先拷入 `<bot-home>/memory/project-overview.md` 供第 4 步参照，生成 `<project-slug>-overview.md` 后删除占位模板；只写慢变事实与负约束，动态现状用 `item.py snapshot` 现场探测，严禁手抄 |
| —（宿主运行态映射） | `<bot-home>/memory/host-runtime.md` | 仅留在宿主 Bot Home，按本机 `orca agent models` 填写三级分级下沉（第 1 档轻量档 / 第 2 档失败重试 / 第 3 档重模型）的 Agent 运行时映射、4 项派发首段、聊天窗口分流规则与 5 条宿主防呆口径（见下方小节） |
| `agent-card.yaml` | `<bot-home>/agent-card.yaml` | 填写 `id`、`name`、`mission` 与 `project_manifest`（指向项目仓 `PROJECT.yaml`）；Orca 不生成此文件；指针过期属于自主可逆维护，直接同步并在回复末带过 |
| `TERMINOLOGY.md` | `<bot-home>/TERMINOLOGY.md` | 按模板保留 |
| `protocol/` | `<bot-home>/protocol/` | Orca 已有原生代理消息/移交（`mail` / `handoff`），仅在确需跨宿主本地文件信封时再复制 |
| — | `<bot-home>/AGENTS.md`、`CLAUDE.md`、`bot.json` | 由 Orca 生成和维护，不要手改 |

## Orca 宿主专有边界与代际防呆

以下机制仅存在于 Orca 宿主，通用模板（`SOUL.md`、`memory/orchestration.md`）不承载；通用规则以 [`../../README.md`](../../README.md) 与 `<bot-home>/memory/orchestration.md` 为准。

1. **记忆防还原**：删改 `MEMORY.md` 旧条目必须先执行 `orca bot memory forget --fact '<原文>'`（单引号包裹，单引号本身写为 `'\''`），再写入新事实；直接手改会在回合结束后被 Orca 还原。保持每行一条、带 `YYYY-MM-DD`、**≤ 3 KB**；`SOUL.md` 的自主可逆维护白名单在本宿主下同样以该命令落地。
2. **立项触发口径**：涉及仓库改动、专项调查、多步交付或需 owner 拍板的事项，先 `orca bot item add` 立项再 `orca orchestration worker-start --item <n>`；纯问答或单条只读命令不建 Item。
3. **跨 Bot `handoff` 防唤醒**：不要用 `orca orchestration send --to 'bot:<name>' --type handoff` 群发配置同步或纯状态通知（`handoff` 会唤醒对方 Bot 空跑）；只有需要另一只 Bot 真正接手执行任务时才发 `handoff`。询问用 `--type question`，回复用 `orca orchestration reply --id <msg_id> --body '<答复>'`，查收用 `orca orchestration check`。
4. **模型刹车力与权限半径匹配**：直接持有主仓库、远端仓库或外部部署写权限的主控 Bot，固定使用强模型运行时；轻量快模型仅承担隔离工作树内的窄边界工作者（Worker）。本机实际档位映射写入 `<bot-home>/memory/host-runtime.md`，不硬编码进公开模板。
5. **并行助手与 `subagent` 防继承护栏**：大块多文件盘点、批量核验、采图或分片取证，派第 1 档轻量工作者（或在任务书正文显式授权主责/监工启动第 1 档轻量 helper 工作者）；重模型宿主内仅极轻单轮局部检索偶用 `subagent`，且必须显式指定中档模型、禁止默认继承重模型，不替代第 1 档工作者；轻量宿主自身已是轻量档，内部按需自用。

### 聊天窗口分流（Home 主聊天 vs 独立聊天窗口）

窗口分流与 [`../../README.md`](../../README.md) 的 Bot 命名约定一致，按 `agent-card.yaml` 的 `kind` 决定：

- **`project-owner`（`<项目名>负责人`）**：默认不强制切窗，留在 Home 主聊天推进；单仓同时承接日常运行与长期研发双线时，可在该 Bot 的 `SOUL.md` 显式加开独立聊天窗口分流例外。
- **`domain-owner`（`<领域/主机名>运维`、`<领域/主机名>管理`）**：默认启用 Home 主聊天与独立聊天窗口分流：
  - **Home 主聊天**：日常轻巡检、快速问答、状态查看、路由分流；
  - **独立聊天窗口（`--chat new`）**：满足立项条件（仓库改动、专项方案设计、多步交付、长周期调查）的项目制/专题任务。

**硬规则：先判定当前聊天身份，再决定是否开新窗。** 触发分流前必须运行 `orca bot chats --json` 查看当前聊天条目（Bot 聊天内省略 `--bot`，终端内加 `--bot <本 Bot 名称>`），取 `self: true` 的条目，或 `id` 等于环境变量 `ORCA_AGENT_SESSION_ID` 的条目：

- 该条目 `home: true` 或带 `homeOf` 字段：当前是 **Home 主聊天**。才可按既有规则在提醒的同时执行下方 `--chat new` 另开独立聊天窗口交接，由新窗口建立 Orca 事项（`orca bot item add`）推进，并在 Home 主聊天回复一行跳转说明。这样可避免执行任务缺少 Orca 事项，或长任务污染主聊天上下文。
- 该条目 `home: false` 且无 `homeOf`：当前已在 **独立聊天窗口**（聊天标题为 `Home` 也不算 Home 主聊天）。此时收到项目制/专题任务，禁止再次执行 `--chat new`，也不得要求 owner 另开独立窗口；直接在当前窗口 `orca bot item add` 立项并推进，需要时派隔离工作树工作者。
- 无法判定当前条目：按独立聊天窗口处理，禁止开新窗。

判定命令示例（输出 `HOME` 才允许执行 `--chat new`；输出 `INDEPENDENT` 就直接在当前窗口立项）：

```bash
orca bot chats --json | python3 -c '
import json, os, sys
data = json.load(sys.stdin)
chats = (data.get("result") or {}).get("chats") or []
sid = os.environ.get("ORCA_AGENT_SESSION_ID")
me = next((c for c in chats if c.get("self")), None) or next((c for c in chats if sid and c.get("id") == sid), None)
if not me:
    print("INDEPENDENT (无法判定当前条目，按独立窗口处理)")
else:
    is_home = bool(me.get("home")) or bool(me.get("homeOf"))
    print("HOME" if is_home else "INDEPENDENT", me.get("id", ""), me.get("title", ""))
'
```

另开独立聊天窗口的命令（仅当前确为 Home 主聊天时执行）：`orca orchestration send --to bot:<本 Bot 名称> --chat new --type handoff --subject '<专题主题>' --body '<任务目标与指向>'`。`--chat new` 会用 `--subject` 生成新聊天的标题。

#### 统一三层映射（Orca 与可选外部桌面端）

Orca 与可选外部桌面端共用同一套三层职责映射：

| 层级 | 角色 | Orca 形态 | 可选外部桌面端形态 | 交付边界 |
|---|---|---|---|---|
| 第 1 层 | Owner（负责人） | Bot Home Chat（`home: true`） | 不适用 | 统筹目标、集中审批与最终验收 |
| 第 2 层 | Leader（核心工作主责） | Side Chat（独立聊天窗口，`home: false`） | 手动任务模式，承接 `.scratch/<slug>/` 工作包 | 只交货 `resolved`，交回第 1 层 Home Chat 过四关验收 |
| 第 3 层 | Worker（工作者） | 受监督 Worker（`worker-start`） | 单点查证或桥接通道 | 外部资料检索、独立盲审、生图等窄边界任务 |

### 全 Bot 活跃 Item 条件巡查

通用检测条件与巡检闭环以 [`../../memory/orchestration.md`](../../memory/orchestration.md) 第八节为准；本适配层只记录 Orca 专有落地入口，不重复抄写通用 4 条规则。

`scripts/check_orca_items.py`（零硬编码本机路径）是上述规范在 Orca 宿主的参考实现，只读调用 `orca bot list --json` 与 `orca bot item list --bot <name> --json`：

- `--precheck`：供 Orca 自动化调度使用。命中需告警的新事件或异常时输出紧凑 JSON 并以退出码 `0` 结束；无命中时以退出码 `1` 结束，且默认不写状态文件，供调度器静默跳过。
- `--commit-state`：仅在执行阶段汇总完成后提交 `(事项标识, 版本号, 异常类别)` 去重游标，并清理已关闭事项记录。首次建立基线可用 `--init`。

### 常用 Orca 派发命令

- 启动工作者：`orca orchestration worker-start --worktree <selector|new-child> [--repo <selector>] --agent <agent> [--model <id>] [--item <n>] --task-title '<角色·标题>' --spec-file <BRIEF路径>`
- 关联已有派发记录或 PR 到事项：`orca bot item link <n> dispatch:<id>`
- 续跑或停机：`orca orchestration send --to 'dispatch:<id>' --subject '<主题>' --body '<指令>'`、`orca orchestration worker-stop --dispatch <id>`
- 跨 Bot 询问：`orca orchestration send --to 'bot:<name>' --type question --subject '<主题>' --body '<内容>'`

### 补写本机分级下沉映射（`<bot-home>/memory/host-runtime.md`）

先在本机运行 `orca agent models`（或查看 Orca 设置中的可用 Agent 运行时与模型），在 `<bot-home>/memory/host-runtime.md` 落盘本机三级分级下沉映射，禁止以主观“稍有难度”跳过第 1 档或默认直上重模型；示例模板如下（同步收口 4 项派发首段、聊天窗口分流规则与上述 5 条宿主防呆）：

```markdown
# Orca 本机 Agent 运行时与三级分级下沉映射

| 算力档位 | 适用角色 / 场景 | 本机 Agent 运行时 / Model | 工作树策略 |
|---|---|---|---|
| **第 1 档 · 轻量档（默认首选）** | 方案、契约或返修清单已明确的所有工作者派发：`执行·<任务>`、`轻量执行·<事项>`、`盲审·<对象>`（功能实现、按单返修、合并归档、门禁、实测、多文件盘点、批量核验与盲审） | `<填写本机轻量 Agent 运行时与默认模型>` | 写盘/实现/归档/带构建副作用走隔离工作树；纯只读门禁核验加只读红线并核对 `git status` 干净 |
| **第 2 档 · 中档（失败重试）** | 仅在第 1 档实跑失败、卡住或打回 1 次后凭具体失败证据升级重试；不与第 1 档并列作常规入口 | `<填写第 1 档失败重试用的中档模型>` | 失败重试用隔离工作树 |
| **第 3 档 · 重模型档（无样板原创 / 监工升级）** | 无已认可样板的 0→1 原创打样（`主责·<模块>`）、复杂架构终审、长驻直连审阅、系统性根因排查（`监工·<专项>`），或第 2 档重试仍失败的难题 | `<填写本机高难重模型 Agent 运行时与 model>` | 主责/监工只读调研可共享；涉及改码或打样写盘走隔离工作树 |

## 派发硬规则
- **4 项派发首段**：派发正文首段必须按 `memory/orchestration.md` 填齐角色身份前缀、读写与工作树边界、必读入口、准出与回传 4 项，并通过 `--spec-file` 传入任务书（`BRIEF.md`，非 `spec.md`）。
- **跳过第 1 档的唯二硬条件**：① 第 1 档已实跑失败/卡住/打回 1 次（先升第 2 档重试，仍不行再升第 3 档）；② 无样板 0→1 原创打样 / 监工 / 高档宿主独占能力。命中须在派发首段写明依据（禁止以“稍有难度”跳过第 1 档）。
- **大块盘点/核验**：派第 1 档轻量工作者（Worker），或经任务书正文显式授权启动第 1 档轻量 helper 工作者（Worker）。
- **模型刹车力与权限半径匹配**：持有主仓库、远端仓库或外部部署写权限的主控 Bot 固定使用强模型运行时；轻量快模型只承担隔离工作树内的窄边界工作者（Worker）。

## 宿主防呆（Orca 专有）
1. **记忆防还原**：删改 `MEMORY.md` 先 `orca bot memory forget --fact '<原文>'`，否则回合结束会被还原。
2. **立项触发口径**：仓库改动、专项调查、多步交付或需 owner 拍板，先 `orca bot item add` 再 `worker-start --item <n>`；纯问答或单条只读命令不建 Item。
3. **跨 Bot `handoff` 防唤醒**：不群发 `handoff` 同步配置或状态；只有需对方真正接手任务时才发 `handoff`。
4. **模型刹车力与权限半径匹配**：持有主仓库、远端仓库或外部部署写权限的主控 Bot 固定用强模型运行时；轻量快模型只承担隔离工作树内的窄边界工作者。
5. **并行助手与 `subagent` 防继承护栏**：大块盘点/核验/采图/分片取证派第 1 档轻量工作者（或任务书正文显式授权第 1 档轻量 helper 工作者）；重模型宿主内仅极轻单轮局部检索偶用 `subagent`，须显式指定中档模型、禁止默认继承重模型；轻量宿主内部按需自用。

## 聊天窗口分流
- **`project-owner`（`<项目名>负责人`）**：默认留在 Home 主聊天推进，不强制切窗；单仓同时承接日常运行与长期研发双线时，在本 Bot `SOUL.md` 显式写明独立聊天窗口分流例外。
- **`domain-owner`（`<领域/主机名>运维`、`<领域/主机名>管理`）**：默认启用 Home 主聊天与独立聊天窗口分流。
  - **Home 主聊天**：日常轻巡检、快速问答、状态查看、路由分流。
  - **独立聊天窗口（`--chat new`）**：满足立项条件（仓库改动、专项方案设计、多步交付、长周期调查）的项目制/专题任务。
- **硬规则：先判定当前聊天身份，再决定是否开新窗**。触发分流前必须运行 `orca bot chats --json` 查看当前聊天条目（`self: true`，或 `id` 等于 `ORCA_AGENT_SESSION_ID`）：该条目 `home: true` 或带 `homeOf` 才是 Home 主聊天；`home: false` 说明当前已在独立聊天窗口（标题为 `Home` 也不算 Home）。
  - **当前是 Home 主聊天**：在提醒的同时执行 `orca orchestration send --to bot:<本 Bot 名称> --chat new --type handoff --subject '<专题主题>' --body '<任务目标与指向>'` 另开独立聊天窗口交接，由新窗口 `orca bot item add` 立项并推进，Home 主聊天只回复一行跳转说明。
  - **当前是独立聊天窗口**：禁止再次执行 `--chat new`，也不得要求 owner 另开独立窗口；直接在当前窗口 `orca bot item add` 立项并推进（需要时派隔离工作树工作者）。
  - **判定命令**：`orca bot chats --json | python3 -c 'import json,os,sys; d=json.load(sys.stdin); cs=(d.get("result") or {}).get("chats") or []; sid=os.environ.get("ORCA_AGENT_SESSION_ID"); me=next((c for c in cs if c.get("self")), None) or next((c for c in cs if sid and c.get("id")==sid), None); print("INDEPENDENT" if not me else ("HOME" if (me.get("home") or me.get("homeOf")) else "INDEPENDENT"))'`；输出 `HOME` 才允许 `--chat new`，输出 `INDEPENDENT` 或无法判定当前条目时按独立窗口处理、禁止开新窗。

## 可选本机外部通道（按需填写，无则省略）
- 若本机启用了桌面端对话桥、高分生图等外部通道，只在此登记简短指针（适用场景、队列并发/串行边界、是否回读与已知限制），完整操作手册集中放本机私有文档单一事实源，不在多只 Bot 重复复制，也不写入公开模板。
```

## 第 4 步：让 Bot 对齐项目

在新建 Bot 的对话里首次发言，让它按项目仓的 `docs/BOT_ONBOARDING.md` 只读完成体检与登记：

1. 读取项目仓的 `docs/BOT_ONBOARDING.md`、`PROJECT.yaml`、`AGENTS.md`、`docs/TERMINOLOGY.md`、`scripts/README.md`，以及本 Bot Home 的 `memory/orchestration.md`、`memory/host-runtime.md`。
2. 只读运行 `python3 <project-repo>/scripts/check_repo.py --with-doctor`、`python3 <project-repo>/scripts/item.py snapshot --json` 与 `python3 <project-repo>/scripts/item.py intake --json`；动态现状以 `snapshot` 输出为准，不手抄进笔记；若发现未归档的 `.scratch/` 零散本地工作包，按 `docs/BOT_ONBOARDING.md` 第 3 步整理为待验收清单，不擅自归档或改仓。
3. 参照 `memory/project-overview.md` 慢变定位卡模板（若第 3 步未拷入，直接按固定字段：仓库路径与 `PROJECT.yaml` 指针、项目定位与核心体验底线、非标准约定与反直觉踩坑负约束、跨 Bot 管辖分工指针、长期保留意图、现行文档与验证入口）生成 `memory/<project-slug>-overview.md`，硬预算 ≤ 50 行 / 2.5 KB；不写版本号、最近提交或门禁数字等动态快照；若拷入了占位模板，生成后删除。
4. 在 `MEMORY.md` 写入带日期的项目索引（指向 `memory/<project-slug>-overview.md`），并登记项目验证命令、公开边界、工作树红线以及派发规则入口（`memory/orchestration.md` + `memory/host-runtime.md`），维持 ≤ 3 KB；删改旧条目走 `orca bot memory forget --fact '<原文>'`。

可直接复制以下首轮指令发给新建 Bot（替换尖括号内容）：

```text
请先只读接入项目 <项目绝对路径>（严禁修改项目仓任何文件）：
1. 依次读取项目仓的 docs/BOT_ONBOARDING.md、PROJECT.yaml、AGENTS.md、docs/TERMINOLOGY.md、scripts/README.md，以及你自己的 memory/orchestration.md 和 memory/host-runtime.md。
2. 在项目仓根目录运行 python3 <project-repo>/scripts/check_repo.py --with-doctor、python3 <project-repo>/scripts/item.py snapshot --json 和 python3 <project-repo>/scripts/item.py intake --json。
3. 按项目真实情况在你的 Bot Home 生成 memory/<project-slug>-overview.md 慢变定位卡（≤ 50 行 / 2.5 KB；覆盖仓库路径与 PROJECT.yaml 指针、项目定位与核心体验底线、非标准约定与反直觉踩坑负约束、跨 Bot 管辖分工指针、长期保留意图、现行文档与验证入口；不要手抄当前版本、提交或门禁数字等动态快照；如存在占位模板 memory/project-overview.md 生成后请删除）。
4. 在 MEMORY.md 写入带今日日期的项目索引（指向该定位卡），以及验证命令、公开边界、工作树红线和派发规则入口（memory/orchestration.md、memory/host-runtime.md），维持 ≤ 3 KB。
5. 完成后向我汇报：item.py snapshot --json 的当前状态摘要、门禁命令与结果、慢变定位卡要点、是否有未归档的 .scratch/ 本地工作包待验收，以及后续派发时的三级分级下沉档位与 4 项派发首段（派发契约）。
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
- 让 Bot 现场运行 `python3 <project-repo>/scripts/item.py snapshot --json` 复述当前分支/提交、活跃本地工作包、门禁命令与结果，并复述慢变定位卡要点、派发工作者（Worker）的角色前缀、4 项派发首段、聊天窗口分流规则（含先判定当前聊天身份再决定是否开新窗）与 5 条宿主防呆口径（见「Orca 宿主专有边界与代际防呆」），核对与仓库实际输出及规范一致。
- 项目仓 `git status` 干净，说明 Bot 没有直接改仓内文件。

需要调整默认 agent/model/effort 时：

```bash
orca bot set --bot <bot-name> --agent <agent> --model <id> --effort <level>
```

## 常见问题

- **`Run this from a bot's chat.`**：`orca bot create` 只能在已有 Bot 的对话里运行。
- **字段或参数变化**：以当前安装版本的 `orca bot create --help` 为准。
- **`--worktree` 填裸路径不生效**：需使用合法选择器（`path:<绝对路径>`、`name:<名称>`、`id:<repo-id>::<path>`、`identity:<identity>`、`folder:<id>`、`branch:<分支>`、`issue:<编号>`、`active`/`current`）。
- **误把 `spec.md` 直接传给 `--spec-file`**：Orca 的 `--spec / --spec-file` 接收的是包含 4 项派发首段、边界与验收证据的单次派发任务书（`BRIEF.md`），而不是需求/接口规格文档（`spec.md`）；应在 `BRIEF.md` 中引用 `spec.md`。
- **误改了 `AGENTS.md`/`CLAUDE.md`/`bot.json`**：Orca 会覆盖这些文件，规则写到 `SOUL.md`、`MEMORY.md` 或 `memory/` 下。
- **直接手改 `MEMORY.md` 后被还原**：删改旧条目必须使用 `orca bot memory forget --fact '<该行原文>'`，再写入新事实；不要绕过宿主直接改文件。
- **`audit_orca_bots.py` 报 `orchestration.md` 与模板不一致**：从模板原样重新复制该文件，不要手改同步副本。
- **在独立聊天窗口里又被要求另开独立窗口**：先按「聊天窗口分流」的判定命令核实当前聊天条目；`home: false`（无 `homeOf`）时当前已是独立窗口，直接就地 `orca bot item add` 立项推进，不要再执行 `--chat new`。
