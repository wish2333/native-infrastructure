---
origin: original
status: example
---

# 会话归档样例（虚构脱敏）

本文件演示 `scripts/session-archive/` 产出的单个会话 Markdown 结构（内容完全虚构，不含真实数据）：

```markdown
---
source: "dsh"
session_id: "example-0001"
title: "为导出脚本补齐参数校验"
date: "2026-12-20"
message_count: 2
project_directory: "<ai_home>"
---

# 为导出脚本补齐参数校验

## User

导出脚本缺少环境变量时直接报错退出，不要默认往仓库里写文件。

## Assistant

已改为按「CLI 参数 > 环境变量 > machine.yaml > <ai_home>/.local/」顺序解析路径，并在目录缺失或误指公开目录时直接报错退出。
```
