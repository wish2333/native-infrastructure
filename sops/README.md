---
origin: original
---

# 标准操作流程（`sops/`）

可移植、工具无关的工作流骨架（开发、阅读、知识治理、会话归档、规则晋升、上下文瘦身）。不在 SOP 里写死本机路径或私有工具名，路径统一通过 `bootstrap/machine.example.yaml` 或脚本参数解析。

## 现有 SOP

- [`dev-workflow.md`](dev-workflow.md) — 轻/重两档开发流程，收尾对接仓库真实校验门禁。
- [`reading-to-notes.md`](reading-to-notes.md) — 取源、带判断阅读、独立成篇笔记与选择性技能蒸馏。
- [`knowledge-governance.md`](knowledge-governance.md) — 收件箱、判收、结构化入库、索引、脱敏与周期巡检。
- [`session-archive.md`](session-archive.md) — 私有跨工具增量会话归档（含 Hermes、Orca 与 subagent）、词法优先检索与周期分析闭环。
- [`rule-promotion.md`](rule-promotion.md) — 人工门控的「提议 → 审批 → 合入」规则晋升闭环。
- [`context-roi-audit.md`](context-roi-audit.md) — 低频上下文 ROI 审计：把可强制执行的文字下沉为代码/lint/测试，按需做盲法 A/B/C 消融。
- [`file-sync.md`](file-sync.md) — 跨平台文件管理与同步规范：人机分工、读取红线、风险分级、挂载与哨兵双校验、参数基线与 Bot 接入；配套排除表模板 [`rclone-exclude.example.txt`](rclone-exclude.example.txt)。
