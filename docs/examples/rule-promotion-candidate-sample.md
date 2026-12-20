---
origin: original
status: example
---

# 规则晋升候选单样例（虚构脱敏）

本文件演示 `sops/rule-promotion.md` 阶段 1 产出的审阅候选格式（实际候选文件必须存放在 `<ai_home>/.local/` 等未跟踪目录中）：

```markdown
- [ ] approve | 公开仓脚本统一使用 Python 3

  - **目标文件**：`CONTRIBUTING.md`
  - **变更内容**：在“可移植脚本”章节新增一条：禁止在公开目录新增 `.sh` 脚本，统一使用跨平台 Python 3。
  - **原因与适用范围**：跨 macOS/Linux/Windows 终端保持一致；仅限公开目录，本机私有薄 wrapper 不受此限。
  - **来源证据**：`2026-12-18` 会话记录、`2026-12-20` 会话记录
  - **证据次数**：2
```
