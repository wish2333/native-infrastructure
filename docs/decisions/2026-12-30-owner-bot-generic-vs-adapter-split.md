---
origin: original
date: 2026-12-30
topic: owner-bot-architecture
---

# Owner Bot 模板拆分通用底线层与宿主适配层

## 背景

在将单项目编排经验抽象进 `templates/owner-bot-template/` 的过程中，先后出现了两类漂移：
- 派发契约把多文件盘点与批量核验导流给当前运行时内子智能体（`subagent`），后续又叠加「双轴分级下沉」补丁，导致重模型宿主无法调用廉价独立工作者（Worker）且持续消耗高档配额。
- 多条针对特定编排宿主物理特性的防呆（宿主记忆防还原命令、防止跨 Bot `handoff` 群发唤醒、重模型宿主 `subagent` 防继承护栏）被翻译成抽象长句塞进通用模板，借强同步机制放大规则税。

## 决策

将 `owner-bot-template` 切分为两层：
- **通用跨代底线层**（`SOUL.md`、`memory/orchestration.md`）：撤回「双轴分级下沉」与第 4 项 `subagent` 强制授权，收口为 4 项宿主无关派发首段（角色前缀、读写与工作树边界、必读入口、准出与回传）与简洁三级下沉（轻量执行档默认承接盘点/核验/常规实现 → 中档失败重试 → 重模型档无样板原创/监工），并在通用底线明文要求推送远端与合入远端 PR 须经人类确认。
- **宿主适配层**（`adapters/orca/README.md` 与本机 `memory/host-runtime.md`）：集中承接全部宿主专有边界与代际防呆（记忆遗忘命令、立项触发口径、禁 `handoff` 群发、模型刹车力与权限半径匹配、并行 helper 与 `subagent` 防继承护栏）。项目模板 `BOT_ONBOARDING.md.jinja` 同步去重并指向 Bot Home 模板。

## 后果

- 通用模板显著瘦身（`memory/orchestration.md`、`SOUL.md`、`BOT_ONBOARDING.md.jinja` 净减冗余表述），不再因单一宿主怪癖反复修改公开通用层。
- 所有宿主特化规则集中在单一适配层维护，便于后续随宿主或模型升级定向删减。

## 重评条件

接入第二个真实编排宿主并跑完多轮迭代验证边界是否仍成立，或主流编排宿主与运行时原生支持跨模型 `subagent` 与非唤醒跨 Bot 通知时重评。
