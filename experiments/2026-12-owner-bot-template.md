---
origin: original
status: completed
decision: adopt
date: 2026-12-26
upstream: "https://github.com/a2aproject/A2A"
---

# 实验：宿主无关的 Owner Bot Home 与跨 Bot 协作协议（`owner-bot-template`）

## 假设

在 `2026-12-layered-multi-agent-orchestration.md` 跑通单项目分层编排之后，下一个瓶颈是**角色耦合与宿主绑定**：如果把 Bot 绑在某个代码仓内或按人类工种切分，不仅会污染代码仓，还无法让项目负责人 Bot 与未来的横向业务 Bot（如社媒获客、用户调研）平滑衔接。

如果将 **Bot Home** 从代码仓与特定编排软件中剥离出来，抽象为 **「项目/领域负责人（Owner） + 高判断力主责（Lead） + 独立监工旁路（Supervisor） + 心流/程序性执行层」** 的宿主无关模板，并通过 **Agent Card + 结构化信封总线 + 集中审批队列** 完成跨 Owner 衔接，就能在不污染任何项目代码仓的前提下实现多业务闭环。

## 方案对比（A vs B）

- **A（基线）**：依赖单一编排软件的专属目录与命令，编排规则与具体项目强绑定，跨领域工作靠人工在多个会话间搬运上下文。
- **B（候选）**：使用 `templates/owner-bot-template/` 创建独立的 Owner Bot Home（`SOUL.md`、`MEMORY.md`、`memory/orchestration.md`、`agent-card.yaml`），配合 `protocol/envelope.schema.json` 与 `protocol/approval-queue.md` 实现跨 Owner 产物交接与集中审批。
- **任务集与指标**：
  1. 用本模板实例化 1 个项目 Owner Bot 与 1 个横向 Owner Bot（如社媒获客或用户调研）。
  2. 跑通一次「调研/反馈 → 需求对齐与审批 → 项目仓交付 → 公开资产交接对外发布」闭环，观察代码仓零污染度、人工中转次数与审批效率。

## 结果

| 指标 | A（基线） | B（候选） | 备注 |
|---|---|---|---|
| 代码仓边界纯净度 | 容易混入跨项目沟通与编排配置 | 项目仓只留项目自身文件与已确认版本记录，Bot Home 清单与协议在仓外 | 已在多个 Bot Home 与项目仓对齐盘点 |
| 跨宿主可移植性 | 绑定单一软件命令与目录结构 | 核心身份、记忆与协作协议完全工具无关 | 宿主适配仅留在各自本机覆盖层 |
| 中转税与审批负担 | 跨领域衔接靠人工复制粘贴 | 第 2 层调研直连 + 跨 Owner 结构化信封 + 集中审批 | 待观察真实运行信噪比 |

## 权衡与失败边界

- **过早引入重协议风险**：在仅有 1–2 个 Bot 时，不需要部署复杂的常驻网络服务；本地目录总线（outbox/inbox JSON 文件）足够覆盖，待规模增长后再对接标准 A2A 传输层。
- **自动化偏见风险**：多层卸载与顺滑交接会诱导人放松对核心目标与地基的核验；必须保留前置人工打样、独立监工旁路和定期无辅助复核。
- **写盘互斥仍需强约束**：Owner Bot 不直接改业务仓文件，主仓合入与知识收尾的写盘互斥必须保持显式把关。

## 决策

- [x] `adopt` — 2026-12-28 经主人决定转正，迁入 `templates/owner-bot-template/` 作为正式工作台模板。
- [ ] `adapt` — 只吸收跨项目稳定有效的协议片段。
- [ ] `reject` — 不采纳，保留本记录作为证伪依据。

## 后续动作

- 已改动文件：
  - `templates/owner-bot-template/`（Bot Home 模板、编排规范、Agent Card 与跨 Bot 信封协议）
- 待复核项：
  - 已在多个真实 Bot Home 对齐验证；后续横向 Bot 首轮闭环数据继续作为运行反馈回收。
