---
origin: original
---

# 正式模板（`templates/`）

从 `experiments/` 经 A/B 评测转正的正式工作台模板。模板只承载可移植、工具无关的规范骨架，不写入本机路径、密钥或私有记忆。

- [`owner-bot-template/`](owner-bot-template/README.md) — 宿主无关的 Owner Bot Home 模板与跨 Bot 协作协议；使用 Orca 宿主时见 [`adapters/orca/README.md`](owner-bot-template/adapters/orca/README.md)。
- [`project-template/`](project-template/README.md) — Copier 双层通用项目仓模板（薄底座 + Python / Go(+MyGo) / TS-Web / 混合桥接语言包）。

使用方式：

```bash
uvx copier copy templates/project-template <target_dir>
python3 templates/project-template/test_template.py
```

对应实验记录与决策依据保留在 `experiments/`（`2026-12-owner-bot-template.md`、`2026-12-project-template.md`）。
