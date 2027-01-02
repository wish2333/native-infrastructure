---
origin: original
---

# 工程名词与文件落点规范（Terminology & Placement）

统一 Owner Bot Home、编排宿主与各个项目代码仓之间的核心术语，确保跨项目与跨业务协作时“一词一义、一物一位”。

## 1. 三层概念分界：宿主事项 / 本地工作包 / 外部工单

| 概念 | 唯一中文 | 唯一英文 | 定义与边界 |
|---|---|---|---|
| 宿主层交付/审批条目 | **事项** | `Item` | 编排宿主中用于排期、状态流转与集中审批的交付条目 |
| 仓内过程目录 | **本地工作包 / 事项草稿** | `Workpack / Draft` | 项目仓 `.scratch/<slug>/` 内的过程材料；可经 `Host Item Ref` 手动记录关联的宿主事项编号（默认 `local-only`），与宿主事项状态分层管理 |
| 外部系统工单/议题 | **工单 / 议题** | `Ticket / Issue` | 仅指 Jira、Linear、GitHub Issues 等外部系统的工单或议题；禁止把内部工作单元或子任务叫 `Ticket` |

`.scratch/<slug>/` 内三份文件的职责：

- **`ITEM.md`（本地工作包账本）**：记录状态、目标与准出标准、材料角色、子任务清单与进展；物理文件名固定为 `ITEM.md`。
- **`spec.md`（规格文档）**：记录接口、数据、交互与状态机等规格契约，模板见 `.scratch/SPEC.TEMPLATE.md`。
- **`BRIEF.md`（任务书）**：单次派发工作者（Worker）时的任务书，对应宿主派发参数（如 Orca `--spec-file`）；只传目标、准出标准、材料角色与边界，模板见 `.scratch/BRIEF.TEMPLATE.md`。注意不要把 `spec.md` 直接当作派发任务书；派发时另写 `BRIEF.md` 并引用 `spec.md`。

`.scratch/<slug>/` 被 `.gitignore` 忽略，不入 Git 历史；只有通过验收并定稿的最终因果链，才沉淀进项目仓的 **`docs/records/`**（或既有项目既定的 `docs/record/`、`docs/decisions/`）。

## 2. 核心中英文术语对照

| 中文 | 英文 | 说明 |
|---|---|---|
| 事项 | `Item` | 宿主层交付/审批条目 |
| 本地工作包 / 事项草稿 | `Workpack / Draft` | 仓内 `.scratch/<slug>/` 过程目录与三份过程文件 |
| 任务 | `Task` | 编排层单个执行单元；不得用来泛指事项、子任务或任务书 |
| 子任务 | `Subtask` | 工作包 `ITEM.md` 内拆解项（`## 子任务清单（Subtasks）`） |
| 规格文档 | `spec.md` | 需求/接口/技术规格文档，不等于派发任务书 |
| 任务书 | `BRIEF.md` | 单次派发指令，对应宿主派发参数（如 Orca `--spec-file`） |
| 派发记录 | `Dispatch` | 单次派发实例记录（如 Orca `dispatch:<id>`） |
| 负责人 | `Owner` | 第 1 层统筹主控 |
| 核心工作主责 | `Leader` | 第 2 层专项独立主责 |
| 独立聊天窗口 | `Side Chat` | 承载第 2 层专项推进的独立会话，区别于统筹主窗口 |
| 工作者 | `Worker` | 第 3 层独立受监督执行主体 |
| 子智能体 | `subagent` | 当前会话内拉起的子智能体 |
| Agent 运行时 | `Agent runtime` | 承载 Bot 会话并执行工具的 Agent CLI 运行时，由本机按实际安装与启用的产品填写 |
| 工作树 | `worktree` | Git 分支隔离目录 |
| 工作区 | `workspace` | 宿主管理的工作区 |
| 交接信封 | `Envelope` | 跨 Owner 结构化请求与产物引用 |
| 冷存档 | `Record` | 已验收定稿的因果链档案 |
| 故障复盘 | `Postmortem` | 已发生故障的回归复盘 |

宿主协作与状态词（需要你 / 等待中 / 移交 / 代理消息 / 编排批次）只在对应宿主适配层定义，不写入通用层。

## 3. 资产与控制面唯一落点

| 名词 | 用途 | 唯一存放位置 | 边界约束 |
|---|---|---|---|
| **Bot Home** | 单个 Owner Bot 的身份、记忆与协作名片 | 由编排宿主适配层决定（各宿主具体路径见 `adapters/`） | 私有运行态，不进公开仓，不放业务源码 |
| **Agent Card** | 声明 Owner 目标、可接收请求类型与审批规则 | `<bot-home>/agent-card.yaml` | 跨 Owner 发现与衔接入口 |
| **Envelope（交接信封）** | 无原生代理消息总线时，跨 Owner 传递结构化请求与已验证产物引用 | `<ai_home>/.local/bus/`（`outbox/` / `inbox/`） | 宿主已提供原生代理消息/移交通道时优先用宿主通道；绝不经由项目代码仓传递跨 Bot 对话 |
| **Approval Queue** | 汇总多 Bot 待拍板事项的集中审批列表 | 宿主审批队列或 `<ai_home>/.local/bus/approval-queue.md` | 保护人类注意力，禁止橡皮图章 |
| **PROJECT.yaml** | 单个项目仓暴露给 Owner 与横向 Bot 的对外名片 | `<project_repo>/PROJECT.yaml` | 慢变事实 + 公开边界，严禁双写动态进度 |
| **Workpack（本地工作包 / 事项草稿）** | 进行中的目标、子任务拆解、规格文档 `spec.md` 与单次派发任务书 `BRIEF.md` | `<project_repo>/.scratch/<slug>/`（`ITEM.md` / `spec.md` / `BRIEF.md`） | `.gitignore` 忽略，用完可清；与宿主事项状态分层管理 |
| **Record（冷存档）** | 定稿版本的 `PRD → 设计 → 执行 → 验收 → Release Note` | `<project_repo>/docs/records/`（或 `docs/record/`、`docs/decisions/`） | 入 Git 追溯，默认不加载进热上下文 |
| **Postmortem（故障复盘）** | 已发生且静态检查难兜底的回归故障复盘 | `<project_repo>/docs/postmortem/`（或 `postmortem/`） | 修改相关模块前按需必读 |

## 4. 材料角色三分类（派发与交接必填）

- `reference_benchmark`：**参考标尺**（用于对齐结构、造型、运镜或质量基线，禁止直接嵌入或照抄）。
- `direct_asset`：**直接使用素材**（允许直接引用、展示或集成进产出物）。
- `evidence`：**实测/调研证据**（用于支撑判断或复盘的原始数据、截图、测试日志）。
