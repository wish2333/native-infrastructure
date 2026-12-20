---
origin: original
status: completed
decision: adapt
date: 2026-12-19
upstream: "https://github.com/cursor/plugins/tree/main/pstack"
---

# 实验：不生成多宿主副本树的多宿主技能校验

## 假设

借鉴 `pstack` 生成 Claude Code 目录树背后的校验规则（`<pstack>/scripts/generate-pstack-harness-trees.mjs`、`37a77f7`），在不维护多份派生技能副本的前提下，同样能抓出跨宿主可移植性缺陷。

## 方案对比（A vs B）

- **A（基线）**：旧版 `scripts/check_skills.py`（只查 `SKILL.md` 存在、`name` 一致、`description` 非空、以及 `SKILL.md` 内的相对链接）。
- **B（候选）**：新增 3 条检查——规范化目录 slug、所有 `.md` 相对链接不得逃出技能目录、扫描宿主专有工具名/路径/字段/模型名。

## 结果

在真实核心技能上，B 立刻抓出 `humanizer-zh` 里冗余的 Claude Code `allowed-tools` 块；清除后 3 个核心技能全部通过校验。

## 决策

- [ ] `adopt`
- [x] `adapt` — 把 3 项可移植性校验加入 `scripts/check_skills.py`；不采纳多宿主生成树。
- [ ] `reject`
