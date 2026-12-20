---
origin: original
date: 2026-12-19
topic: skill-curation
---

# 从公开 `skills/core/` 移出 `stc`、`ste` 与 `release-closure`

## 背景

最初公开核心层放进了 6 个技能（`skill-creator`、`humanizer-zh`、`report-draft`、`release-closure`、`stc`、`ste`）。逐个复核自包含度与复用价值后发现：
- `stc`、`ste` 本质上是偏静态的规则说明资源，依赖外部写作标准，且与精简后的核心写作链路重叠。
- `release-closure` 强耦合本机发布习惯，跨设备通用度不足。

## 决策

将 `stc`、`ste`、`release-closure` 移出公开 `skills/core/` 与 `skills/registry.public.json`，公开核心层只保留 3 个自包含、零跨技能依赖的技能：`humanizer-zh`、`report-draft`、`skill-creator`。移出的 3 项退回本机私有层保留。

## 后果

- 公开 `skills/core/` 体积更小、可移植性更高，均通过 `scripts/check_skills.py --check-counts` 校验。
- 公开登记表维持 `core_dirs=3`、`public_total=71`（`original=3`、`reference=68`）。

## 重评条件

如果后续其中某项完成彻底去耦合、补齐独立评测并被证实具备跨设备通用价值，可通过 `experiments/` 重新走 A/B 准入。
