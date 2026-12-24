# 更新日志

仅记录经过核验、对公开工作台框架有实质意义的变更与已验证决策，按公开里程碑日期倒序排列。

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
