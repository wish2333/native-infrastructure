# 更新日志

仅记录经过核验、对公开工作台框架有实质意义的变更与已验证决策。

## 未发布（Unreleased）

### 首个公开版本
- 采用白名单制 `.gitignore`，将可移植的公开框架与本机私有数据、私有技能及设备配置（`bootstrap/machine.example.yaml`）隔离。
- 引入双层技能登记表（`skills/registry.public.json` + 本机覆盖层），由 `scripts/registry.py` 统一装配。
- 在 `skills/core/` 下提供 3 个自包含核心技能（`skill-creator`、`humanizer-zh`、`report-draft`），并在 `skills/external/` 下维护仅记录选型意图的外部技能目录（68 条引用，零第三方代码内置）。
- 在 `sops/` 下沉淀可移植 SOP，涵盖跨工具会话归档（`scripts/session-archive/`）、人工门禁规则晋升与上下文 ROI 审计。
- 收录评估实验记录（`experiments/`）、一手观察笔记（`docs/opinions/`）与架构决策记录（`docs/decisions/`）。
- 提供 MIT `LICENSE` 与纳入版本控制的预提交钩子（`.githooks/pre-commit`）。
- 配套自动化 CI 与本地校验门禁：`scripts/check_public_boundary.py`、`scripts/check_skills.py --check-counts` 与 gitleaks 密钥扫描。
