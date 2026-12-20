---
origin: original
status: completed
decision: reject
date: 2026-12-19
upstream: "https://github.com/cursor/plugins/tree/main/pstack"
---

# 实验：入口路由与防漂移封装（`poteto-mode`）

## 假设

`pstack` 的入口包装器（`poteto-mode`）会把任务路由到剧本、复制到 todo 列表并试图防止步骤漂移。评测它是否适合作为本工作台的默认入口。

## 方案对比（A vs B）

- **A（基线）**：按任务直接加载单个对口技能。
- **B（候选）**：统一经 `poteto-mode` 做路由与多步剧本展开。

## 权衡与结论

- 额外增加一层常驻路由与上下文开销，与轻档任务直接处理冲突；且复杂约束更适合放进自动化门禁（`check_skills.py`、`check_public_boundary.py`），而不是厚重的入口提示词。

## 决策

- [ ] `adopt`
- [ ] `adapt`
- [x] `reject` — 不作为默认入口采纳，保留本记录作为证伪依据。
