---
origin: original
---

# Owner Bot Home 模板（宿主无关）

为**项目负责人 Bot**（如具体软件/站点项目 Owner）和**领域负责人 Bot**（如主机运维、社媒获客、用户调研 Owner）提供统一的独立家园目录骨架，彻底解耦代码仓库与具体编排宿主软件。

## 核心设计原则

1. **按结果设 Owner，不按人类工种切分**：每个 Bot Home 对端到端目标负责，而不是扮演“只写前端/只发帖子”的碎片角色。
2. **物理隔离代码仓与 Bot Home**：Owner Bot 负责需求对齐、排期、跨 Bot 衔接、集中审批与写盘互斥，**不直接修改业务代码仓文件**。
3. **跨 Bot 衔接不走代码仓**：不同 Owner 之间不共享杂乱内部记忆，只通过 `agent-card.yaml` 声明能力；宿主提供原生代理消息/移交（mail/handoff）通道时优先走宿主适配层（见 `adapters/`），无原生通道时通过 `protocol/envelope.schema.json` 交换结构化请求与已验证产物。
4. **宿主无关**：本模板不包含任何单一编排软件的专有命令或路径；具体宿主（如本地调度器、工作树管理器或未来 A2A 网关）仅作为下层执行适配器，其专有边界与代际防呆集中在对应适配层。已适配宿主见 [`adapters/`](adapters/)。

## Bot 命名与角色分类约定

Bot 名称与 `agent-card.yaml` 的 `kind` 对齐，先定 `kind`，再按 `kind` 命名，不得写入私有路径或密钥：

| Bot 名称格式 | `agent-card.yaml` 的 `kind` | 职责范围 |
|---|---|---|
| `<项目名>负责人` | `project-owner` | 单一代码仓 / 专项交付 |
| `<领域/主机名>运维`、`<领域/主机名>管理` | `domain-owner` | 多需求综合域 / 主机运维 / 跨项目统筹 |

宿主专属的会话规则（含「先判定当前聊天窗口身份，再决定是否另开窗口」的分流硬规则）见对应适配层（[`adapters/`](adapters/)）。

## 目录结构

- `SOUL.md` — 负责人身份、核心把关原则、自主可逆维护白名单、跨 Bot 事实边界与硬红线。
- `MEMORY.md` — 单行自包含事实索引（新条目置顶、带日期、≤ 3 KB、删改经宿主命令、零密钥）。
- `TERMINOLOGY.md` — 工程名词与文件落点规范（明确宿主事项 / 本地工作包 / 外部工单三层分界、`.scratch/<slug>/` 内 `ITEM.md` / `spec.md` / `BRIEF.md` 职责、Bot Home 与总线边界）。
- `memory/project-overview.md` — 慢变定位卡模板（硬预算 ≤ 50 行 / 2.5 KB），只记录定位、非标准约定、负约束与长期意图；动态现状（含活跃本地工作包）一律经 `<project-repo>/scripts/item.py snapshot` 现场探测，不得手抄。
- `memory/orchestration.md` — 三层编排 + 独立监工旁路规范（含三级分级下沉、4 项派发首段、直连免中转边界与写盘互斥）。
- `agent-card.yaml` — 面向其他 Owner Bot 的能力名片（目标、可接收请求类型、产物契约、审批门控）。
- `protocol/envelope.schema.json` — 跨 Owner 交接信封的 JSON Schema（仅在宿主无原生代理消息/移交通道时使用）。
- `protocol/approval-queue.md` — 汇总多 Bot 待决策项的集中审批模板。

## 实例化步骤

1. 将本目录复制到编排宿主管理的 Bot Home，路径以对应宿主适配说明为准（使用 Orca 时见 [`adapters/orca/README.md`](adapters/orca/README.md)），严禁提交私有记忆到公开仓。
2. 填写 `SOUL.md` 与 `agent-card.yaml` 中的占位字段；若负责代码项目，在 `agent-card.yaml` 中指向目标仓库的 `PROJECT.yaml`，并按目标仓库内的 `docs/BOT_ONBOARDING.md` 完成只读体检、自对齐与零散 `.scratch/` 本地工作包验收。
3. 跨 Bot 协作时优先使用宿主原生代理消息/移交通道（如适用，见 `adapters/`）；宿主未提供原生通道时，在本地约定共享总线目录（例如 `<ai_home>/.local/bus/outbox/` 与 `inbox/`），按 `protocol/envelope.schema.json` 读写交接信封。
4. 实例化后在本公开工作台仓库根目录运行 `python3 scripts/audit_orca_bots.py --bot <bot-name>`（Orca 宿主适配机检脚本）做只读机检，核对记忆预算、定位卡预算、模板同步与指针完整性。
