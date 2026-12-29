---
origin: original
---

# 工程名词与文件落点规范（Terminology & Placement）

统一 Owner Bot Home、编排宿主与各个项目代码仓之间的核心术语，确保跨项目与跨业务协作时“一词一义、一物一位”。

## 1. 核心等价概念：`ticket` = `item`

- **`ticket`（本地工作流/技能）与 `item`（编排宿主如 Orca）本质一致**，均指代一个正在推进中的可追踪工作单元。
- **物理落点**：
  - 在编排宿主中维护为 `Item`（用于排期、状态流转与集中审批）；
  - 在项目代码仓内对应的本地落盘目录统一为 **`.scratch/<slug>/`**（被 `.gitignore` 忽略，存放 `BRIEF.md`、`spec.md`、`issues/NN-<slug>.md` 等过程材料，不入 Git 历史）。
  - 只有通过验收并定稿的最终因果链，才沉淀进项目仓的 **`docs/records/`**（或既有项目既定的 `docs/record/`、`docs/decisions/`）。

## 2. 资产与控制面唯一落点

| 名词 | 用途 | 唯一存放位置 | 边界约束 |
|---|---|---|---|
| **Bot Home** | 单个 Owner Bot 的身份、记忆与协作名片 | 由编排宿主决定（各宿主具体路径见 `adapters/`） | 私有运行态，不进公开仓，不放业务源码 |
| **Agent Card** | 声明 Owner 目标、可接收请求类型与审批规则 | `<bot-home>/agent-card.yaml` | 跨 Owner 发现与衔接入口 |
| **Envelope（交接信封）** | 跨 Owner 传递结构化请求与已验证产物引用 | `<ai_home>/.local/bus/`（`outbox/` / `inbox/`） | 绝不经由项目代码仓传递跨 Bot 对话 |
| **Approval Queue** | 汇总多 Bot 待拍板事项的集中审批列表 | 宿主审批队列或 `<ai_home>/.local/bus/approval-queue.md` | 保护人类注意力，禁止橡皮图章 |
| **PROJECT.yaml** | 单个项目仓暴露给 Owner 与横向 Bot 的对外名片 | `<project_repo>/PROJECT.yaml` | 慢变事实 + 公开边界，严禁双写动态进度 |
| **Ticket / Item（草稿）** | 进行中的任务拆解、调研草稿与纯净任务书 `BRIEF.md` | `<project_repo>/.scratch/<slug>/` | `.gitignore` 忽略，用完可清 |
| **Record（冷存档）** | 定稿版本的 `PRD → 设计 → 执行 → 验收 → Release Note` | `<project_repo>/docs/records/`（或 `docs/record/`、`docs/decisions/`） | 入 Git 追溯，默认不加载进热上下文 |
| **Postmortem** | 已发生且静态检查难兜底的回归故障复盘 | `<project_repo>/docs/postmortem/`（或 `postmortem/`） | 修改相关模块前按需必读 |

## 3. 材料角色三分类（派发与交接必填）

- `reference_benchmark`：**参考标尺**（用于对齐结构、造型、运镜或质量基线，禁止直接嵌入或照抄）。
- `direct_asset`：**直接使用素材**（允许直接引用、展示或集成进产出物）。
- `evidence`：**实测/调研证据**（用于支撑判断或复盘的原始数据、截图、测试日志）。
