---
origin: adapted
status: completed
decision: adapt
date: 2026-12-13
upstream: "https://github.com/gannonh/open-pstack"
---

# 实验：用 `open-pstack` 替代 Matt Pocock 技能组

## 假设

用 `open-pstack`（追踪 Cursor `pstack`）替代此前已挂起归档的 `mattpocock/skills`（`v1.3.2`）重档开发流程，以降低对 PR/票据流假设的强耦合，并补齐对抗评审与验证规范。

## 方案对比（A vs B）

- **A（基线）**：`mattpocock/skills` `v1.3.2`（27 个技能；已挂起归档）。
- **B（候选）**：`open-pstack`（跳过 5 个 GitHub PR 专属技能：`babysit`、`fix-ci`、`fix-merge-conflicts`、`get-pr-comments`、`make-pr-easy-to-review`）。

## 结果与权衡

- **优点**：覆盖架构设计、对抗评审、边界检查与原则卡，且可通过 `external_repos_dir` 整仓软链管理，不 vendor 进公开仓。
- **边界**：`arena`、`interrogate` 等技能默认引用外部模型；未配置时需回退宿主原生 subagent。

## 决策

- [ ] `adopt`
- [x] `adapt` — 以 Git 软链方式登记在 `skills/external/catalog.json`，跳过 PR 专属技能。
- [ ] `reject`
