---
origin: original
status: completed
decision: adopt
date: 2026-12-19
upstream: ""
---

# 实验：单层私有清单 vs 双层技能登记表

## 假设

把私有本机技能、第三方参考项和可移植原创技能全塞进同一份 `manifest.json`，既无法公开分享，又会把单机路径焊死在核心规则里。拆分成公开层（`skills/registry.public.json`）+ 私有叠加层（`registry.local.json`）后，应该既能保护隐私又能支持多设备复用。

## 方案对比（A vs B）

- **A（基线）**：单份私有 `manifest.json`，强绑定单机路径。
- **B（候选）**：公开 `skills/registry.public.json` + 本机 `<ai_home>/.local/registry.local.json`，由 `scripts/registry.py` 在运行时合并。

## 结果

| 指标 | A（基线） | B（候选） | 备注 |
|---|---|---|---|
| 公开复用性 | 低（含本机路径） | 高 | 公开仓零私有信息 |
| 漂移检测 | 手工/单机 | `--check` 统一检测 | 合并后检查软链与未登记项 |
| 安全边界 | 易误删实目录 | 仅删受管软链 | 不碰宿主内置目录与游离实体 |

## 决策

- [x] `adopt` — 直接纳入公开主仓（`skills/registry.public.json` + `scripts/registry.py`）。
- [ ] `adapt`
- [ ] `reject`
