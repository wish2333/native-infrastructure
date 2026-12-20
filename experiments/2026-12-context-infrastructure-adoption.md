---
origin: original
status: evaluated
decision: adapt
date: 2026-12-19
upstream: "https://github.com/grapeot/context-infrastructure"
---

# 实验：吸收 `context-infrastructure` 的可复用分层

## 假设

`grapeot/context-infrastructure` 把个人 AI 工作台拆成**可复用层**（空白模板与脚本）、**展示层**（结构样例）和**不可复用层**（原作者个人公理与经历）。只借用摩擦最低的可复用模板，能加快新设备初始化，而不制造重复路由。

## 逐项评估

| 组件 | A（基线） | B（候选） | 决策 | 说明 |
|---|---|---|---|---|
| 空白 `USER.md` / `SOUL.md` / `COMMUNICATION.md` | 缺失，只配路径 | `rules/` 下极简空白模板 | **Adapt** | 放入 `bootstrap/templates/`，保持根目录清爽 |
| `docs/SKILL_ECOSYSTEM.md` | 已有 `skills/external/CATALOG.md` | 另建外部技能索引 | **Reject** | 避免双份索引 |
| `rules/WORKSPACE.md` | 已有 `AGENTS.md` 路由表 | 额外文件路由表 | **Reject** | 避免两套路由打架 |
| `periodic_jobs/ai_heartbeat/` | 无定时反思闭环 | 绑定 OpenCode API 的脚本 | **暂缓/拒绝耦合** | 只吸收其 propose/approve/apply 门禁思路 |
| 上游 43 条个人公理与技能 | 自有 `docs/opinions/` 与 `skills/core/` | 原作者蒸馏原则 | **Reject** | 观点必须来自自身一手实践 |

## 决策

- [ ] `adopt`
- [x] `adapt` — 仅吸收三份空白模板与分层思路；后续已拆出专项评测：`2026-12-cross-agent-session-archive.md` 与 `2026-12-rule-promotion-loop.md`。
- [ ] `reject`
