# 更新日志

仅记录经过核验、对公开工作台框架有实质意义的变更与已验证决策，按公开里程碑日期倒序排列。

## 2026-12-28

- **会话归档与周期闭环**：`scripts/session-archive/` 接入 Orca Bot 会话按天 + `context_clear` 只追加分块导出、可选 Bot 配置快照（`snapshot_orca_bots.py`）与周期台账/去重/手动源标准化脚本（`cycle_audit.py`）；在 `sops/session-archive.md` 固化周期归档、手动源入库与规则晋升闭环并瘦身去重。
- **边界与门禁强化**：`AGENTS.md` 明确公开通用仓 / 独立个人私有仓 / `<ai_home>/.local/` 三层边界；`scripts/check_public_boundary.py` 新增根目录未跟踪普通文件白名单拦截；`scripts/check_skills.py` 新增 `SKILL.md` frontmatter 与子目录白名单校验，并在 `CONTRIBUTING.md` 明确模板文档示范下游项目仓命令须显式使用 `<project-repo>/` 前缀。
- **多代理与项目模板演进**：完善 `owner-bot-template`（新增 `TERMINOLOGY.md`、`adapters/orca/README.md`、`memory/project-overview.md`，补充 5 项派发契约、同主题记忆就地替换与 3 KB 上限、极端样本盲审与 worktree 装配原则）与 `project-template`（更新 `BOT_ONBOARDING.md` 四关验收，5 栈组合自测全过）。
- **模板转正**：将 `owner-bot-template` 与 `project-template` 从 `experiments/` 迁入正式 `templates/` 目录，`experiments/2026-12-*` 评测记录标记 `adopt`；同步 README、AGENTS 路由、初始化清单与仓内引用，`.gitignore` 白名单新增 `!templates/`。

## 2026-12-24

- 补强 3 篇一手观点边界（人机双侧上下文与压缩/重开切换、契约化视角/模态隔离盲审、可探测现实不入静态文档与防踩坑负约束），并在 `docs/opinions/README.md` 明确观点库作为「诊断锚点」的定位。
- 新增分层多代理编排与集中审批脱敏实验记录（`experiments/2026-12-layered-multi-agent-orchestration.md`）。
- 在 `sops/dev-workflow.md` 补充长程任务状态落盘、就地压缩与 `HANDOFF` 交接边界。

## 2026-12-21

- 按使用场景重新界定核心与外部技能的角色分工（#3）。

## 2026-12-20

- 发布首个公开版本：采用白名单制 `.gitignore`，将可移植公开框架与本机私有数据、私有技能及设备配置（`bootstrap/machine.example.yaml`）隔离。
- 引入双层技能登记表（`skills/registry.public.json` + 本机覆盖层），由 `scripts/registry.py` 统一装配；在 `skills/core/` 下提供 3 个自包含核心技能（`skill-creator`、`humanizer-zh`、`report-draft`），在 `skills/external/` 下维护仅记录选型意图的外部技能目录（68 条引用，零第三方代码内置）。
- 沉淀可移植 `sops/`（开发工作流、阅读转笔记、知识治理、跨工具会话归档、人工门禁规则晋升、上下文 ROI 审计），并补充中文工作台文档与只读环境体检脚本 `scripts/setup_check.py`（#1、#2）。
- 收录首批评估实验记录（`experiments/`）、10 篇按四层逻辑链组织的一手观点（`docs/opinions/`）与架构决策记录（`docs/decisions/`）。
- 提供 MIT `LICENSE`、预提交钩子（`.githooks/pre-commit`）及自动化校验门禁（`scripts/check_public_boundary.py`、`scripts/check_skills.py --check-counts` 与 gitleaks 密钥扫描）。
