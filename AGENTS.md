---
origin: original
---

# AGENTS.md

在本工作台内工作的任意 Agent 的全局规则与路由。保持本文件轻量、工具无关、不含本机硬编码路径。

## 全局原则

1. **单一事实源**：规则、SOP 与技能只在一处维护；宿主特定视图通过脚本生成或软链装配，不手工双写。
2. **先读真实状态，再做改动**：依赖文件路径、数量、状态或配置的结论，必须先核验当前磁盘或工具输出，不凭印象复述。
3. **三层仓边界隔离**：本公开通用仓只放跨设备、工具无关的框架与模板；个人跨设备私有技能与插件放独立的个人私有仓；个人数据、历史会话、密钥、外部克隆与设备路径统一留在 `<ai_home>/.local/`（或仓库外路径），严禁写入公开跟踪目录。
4. **先体检、再询问、后写入**：新设备或未初始化环境下，先跑 `python3 scripts/setup_check.py` 检测缺项；涉及路径指定、覆盖或批量删除时，先向用户确认。
5. **变更走门禁**：提交公开仓改动前必须通过 `python3 scripts/check_skills.py --check-counts` 与 `python3 scripts/check_public_boundary.py`。

## 路由

| 场景 | 入口 |
|---|---|
| 新设备初始化 / 检查目录与配置 | `bootstrap/SETUP.md`、`python3 scripts/setup_check.py` |
| 查看公开通用开源工具链清单 | `bootstrap/SOFTWARE.md`、`python3 scripts/check_software_public.py --check` |
| 开发改动、修 bug、发版与登记 | `sops/dev-workflow.md` |
| 阅读、记笔记与技能蒸馏 | `sops/reading-to-notes.md` |
| 笔记库收件箱、入库与周期巡检 | `sops/knowledge-governance.md` |
| 查找跨工具历史会话 | `sops/session-archive.md`、`scripts/session-archive/search_archive.py` |
| 将重复会话证据沉淀为持久规则 | `sops/rule-promotion.md` |
| 上下文瘦身与规则代码化 | `sops/context-roi-audit.md` |
| 跨平台文件管理、归档与同步 | `sops/file-sync.md`、`sops/rclone-exclude.example.txt` |
| 新建 Bot Home / 项目仓 | `templates/owner-bot-template/README.md`、`templates/project-template/README.md` |
| 审计 Orca Bot Home 卫生（Orca 宿主适配检查） | `python3 scripts/audit_orca_bots.py` |
| 评估外部工具/实践是否引入 | `experiments/TEMPLATE.md` |
| 查技能来源与防漂移规则 | `skills/README.md`、`skills/external/CATALOG.md` |
