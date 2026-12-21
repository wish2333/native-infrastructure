---
origin: original
---

# 技能目录（`skills/`）

分为三层，职责清晰：

- `core/` — 可移植、自包含的原创或改编核心技能（`origin: original` 或 `adapted`），不含本机路径。
- `templates/` — 预留给使用抽象占位符（如 `${VAULT_ROOT}`）的参数化技能模板。
- `external/` — 第三方技能的纯意图目录（`CATALOG.md`、`catalog.json`）与参数化安装脚本（`install.py`）。不 vendor 上游源码。

## 双层登记表

- `skills/registry.public.json` 是公开、模板与外部参考技能的跟踪事实源。
- 本机私有技能（`local_only`）与本地覆盖项（`overrides`）放在 `<ai_home>/.local/registry.local.json`，由 `scripts/registry.py` 在运行时合并。

### 角色（`role`）按使用场景划分，不限定 harness

角色只说明技能服务的使用场景，不绑定特定 Agent 宿主。装配到哪些产品由 `roles` 映射决定，与角色名无关。

| 角色 | 使用场景 | 装配范围 |
|---|---|---|
| `life` | 生活场景：生活内容、生活设施（含用代码管理个人资产） | 全部产品目录 |
| `dev` | 开发场景：研发流程与代码交付 | 开发类产品目录（claude、codex、dsh、cursor） |
| `any` | 通用场景：写作、办公、协作等横跨场景 | 全部产品目录 |

## 五类技能归属与事实源（SSOT）

为了彻底消除过期与漂移，每种信息只允许一个写入源：仓库跟踪文件只存**意图**（上游 URL、`role`、`skip`、原因）；动态**状态**（版本、commit、目录 hash、时间戳）留在安装它的工具里；面向人读的清单表格由脚本**派生**，禁止手工双写。

| 类别 | 原件 / 归属 | 更新方式 | 状态事实源 |
|---|---|---|---|
| **自研全局技能** | 私有或公开技能仓（软链进 `${AGENTS_HOME}/skills`） | 改源仓库并 commit | Git `HEAD` |
| **外部 Git 软链** | `${EXTERNAL_REPOS_DIR}` 下的上游克隆（软链进 `${AGENTS_HOME}/skills`） | `git pull` + `skills/external/install.py --check` | Git `HEAD` |
| **外部包托管（`npx`）** | `npx skills` 复制进 `${AGENTS_HOME}/skills` 的实体 | `npx skills update` | 宿主 `.skill-lock.json` |
| **CLI / 应用托管** | 第三方 CLI 或桌面应用直接写入 `${AGENTS_HOME}/skills` | 各自工具的 update 命令 | 工具自身版本输出 |
| **本机 / 库内 / 宿主自带** | 本地容器、库内技能、宿主内置技能（不入公开仓） | 手工或随宿主升级；是否装配由 `registry.local.json` 控制 | 本机磁盘 |

### 防漂移门禁

- `scripts/check_skills.py` 会拦截 `skills/external/catalog.json` 里出现的动态字段（`version`、`commit`、`hash`、`updated`、`updatedAt`、`installedAt`、`skillFolderHash`）。
- 同一脚本还会检查 `skills/external/README.md` 与 `CATALOG.md` 是否回流废弃表述、`catalog.json` 与 `CATALOG.md` 标题是否对齐、以及全部公开 Markdown 是否存在僵尸脚本路径或死链。
- 本机人读清单（如 `SKILLS-LIST.md`）应由脚本从磁盘、`.skill-lock.json` 与 Git `HEAD` 实时生成，不再手抄表格与计数。
