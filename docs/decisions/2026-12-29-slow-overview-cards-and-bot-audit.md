---
origin: original
date: 2026-12-29
topic: bot-knowledge-governance
---

# Bot Home 采用慢变定位卡与只读卫生审计

## 背景

多只 Owner Bot 并行维护后，Bot Home 的笔记与记忆迅速出现三类腐烂：
- 手工抄写版本号、提交哈希、仓库计数、字节数等动态盘点表，几天内即与磁盘和远端脱节。
- 多个 Agent 向同一扁平 `MEMORY.md` 重复追加条目，突破体量上限并触发旧规则干扰。
- 跨 Bot 副本缺乏客观一致性核验，模板升级后副本悄悄漂移。

## 决策

废除 Bot Home 内的手工动态盘点表，采用三件套组合：
- **慢变定位卡**（`memory/<project>-overview.md`，硬预算 ≤ 50 行 / 2.5 KB）：只保留定位、非标准约定、负约束与长期意图，动态现状一律经项目仓 `<project-repo>/scripts/item.py snapshot --json` 或宿主实时命令现场探测。
- **受控记忆预算与跨 Bot 事实边界**（`MEMORY.md` ≤ 3 KB）：删改经宿主记忆遗忘命令就地替换，各 Bot 不抄写他域动态状态。
- **确定性只读卫生机检**（`scripts/audit_orca_bots.py`）：只检查文件存在、体量预算、重复条目、断链与 `memory/orchestration.md` SHA-256 一致性，明确不做复杂语义审校。

## 后果

- Bot Home 笔记体量可控，漂移可被秒级检出，动态状态单一事实源回归仓库与实时命令。
- 代价是模板级改动需先经单 Bot 试点再全量同步，避免借 SHA-256 强校验放大未经验证的规则草稿。

## 重评条件

编排宿主原生提供托管的慢变项目元信息与跨 Bot 配置同步机制，或项目模板不再使用 `.scratch/` 本地工作包体系时重评。
