---
origin: original
status: completed
decision: adapt
date: 2026-12-19
upstream: "https://github.com/grapeot/context-infrastructure"
---

# 实验：人工门控的规则晋升闭环

## 假设

把**提议（propose，只写候选文件）**与**合入（apply，只执行人勾选的改动）**拆开，能减少未经审阅的规则膨胀和越权改写核心文档的风险。

## 方案对比（A vs B）

- **A（基线）**：发现问题时由人工或 Agent 直接就地改 `AGENTS.md` / SOP / 技能。
- **B（候选）**：`propose`（写私有候选审阅单 + 前后 SHA-256 快照校验）→ 人工勾选 `- [x] approve` → 独立 `apply`（只应用勾选内容并核验 diff）。

## 权衡与边界

- 不引入上游绑定 OpenCode Server API 的定时触发器；保留工具无关的文件协议，以便任何 Agent 或人工随时执行。
- 快照比对只能事后发现越权改动，仍需配合干净的版本控制状态使用。

## 决策

- [ ] `adopt`
- [x] `adapt` — 沉淀为 `sops/rule-promotion.md` 与脱敏样例 `docs/examples/rule-promotion-candidate-sample.md`。
- [ ] `reject`
