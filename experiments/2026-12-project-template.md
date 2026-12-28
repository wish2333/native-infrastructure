---
origin: original
status: completed
decision: adopt
date: 2026-12-26
upstream: "https://github.com/copier-org/copier"
---

# 实验：双层通用项目仓库模板（`project-template`）

## 假设

从多个真实项目（静态展示站、Go 原生双模式工具、Python+Vue 混合桌面应用）的演进中可以看到同一类退化：热上下文（`AGENTS.md`）随版本膨胀并双写动态文件清单、不同项目缺少统一的跨平台门禁与提交校验、外部编排工作树容易被仓内 Agent 误删。

如果采用 **「1 个薄通用底座 + N 个可组合语言包」** 的 Copier 模板（配合对外名片 `PROJECT.yaml` 与三层编排护栏），既能避免一次性拷贝后无法同步规范的问题，又能把每个项目的热上下文压在 4 KB 以内，同时保持对任意外部 Owner Bot 与编排宿主的低耦合。

## 方案对比（A vs B）

- **A（基线）**：新建项目时手工拷贝旧项目文件或从零搭建，语言规范与提交钩子散落在各仓，`AGENTS.md` 随迭代自由膨胀。
- **B（候选）**：使用 `templates/project-template/`（Copier 驱动），按勾选栈条件装配 Python / Go(+MyGo) / TS-Web / 混合桥接包，内置跨平台 Python 3 门禁、`PROJECT.yaml` 对外接口与 `.scratch/BRIEF.TEMPLATE.md`。
- **任务集与指标**：
  1. 用 `templates/project-template/test_template.py` 矩阵渲染 4 种典型栈组合并全量通过生成物自带的 `check_repo.py`。
  2. 在至少 2 个新项目或存量项目改造中验证 `AGENTS.md` 体积、门禁误报率与 `copier update` 增量同步体验。

## 结果

| 指标 | A（基线） | B（候选） | 备注 |
|---|---|---|---|
| 模板渲染与自测 | 无自动化验证 | 已通过 4 组栈矩阵渲染 + 门禁自测 | `test_template.py` 验证通过 |
| 热上下文体积 | 2.6 KB–15.6 KB（易失控） | 硬上限 ≤ 4 KB | 由 `check_repo.py` 机械守门 |
| 长期演进同步 | 手工复制，容易漂移 | Copier 三方合并更新 | 待在真实项目演进中验证 |

## 权衡与失败边界

- **Copier 模板维护成本**：模板变量过多会演化成难以阅读的 Jinja 迷宫；因此只模板化底座与语言配置，绝不模板化具体业务源码。
- **不替代科研/一次性脚本**：学术实证类（如纯 Stata 分析）或一次性实验脚本生命周期不同，不强行套用本模板。
- **与 AI 主仓边界隔离**：本模板只承载快速迭代项目仓所需的最小护栏，不搬入主仓的 `sops/`、白名单 `.gitignore` 或技能登记表。

## 决策

- [x] `adopt` — 2026-12-28 经主人决定转正，迁入 `templates/project-template/` 作为正式项目仓模板。
- [ ] `adapt` — 只保留验证有效的底座与语言包。
- [ ] `reject` — 不采纳，保留本记录作为证伪依据。

## 后续动作

- 已改动文件：
  - `templates/project-template/`（Copier 底座、4 个语言包与自测脚本）
- 待复核项：
  - 模板渲染与门禁自测已通过；存量项目对齐中发现的问题继续回写模板并在后续 `copier update` 中验证增量同步。
