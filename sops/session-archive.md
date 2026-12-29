---
origin: adapted
---

# 会话归档与检索 SOP

跨工具维护一份私有、增量的 Markdown 会话归档，并在重新提问前先检索历史结论。跨平台 Python 3 脚本位于 [`scripts/session-archive/`](../scripts/session-archive/README.md)（零硬编码本机路径；脚本参数、环境变量与底层存储细节见该说明及各脚本 `--help`）。上游 `grapeot/ai_session_export` 因无 `LICENSE` 不做 vendor，通过 `machine.yaml` 或 `AI_SESSION_EXPORT_DIR` 传入本地克隆。

## 适用场景

- 某个历史决策、指令、报错或措辞来自过去的 AI 会话，但忘了是哪个工具产生的。
- 周期性复盘跨工具工作流，向 [`sops/rule-promotion.md`](rule-promotion.md) 输送经实证的规则候选。

## 隐私边界

- 会话归档、可选 Orca Bot 快照与状态文件（含会话 ID、正文与 Bot 记忆）**只准写入 Git 忽略的私有目录**（默认 `<ai_home>/.local/session-archive/`），严禁写入公开跟踪路径，也不要将原文摘录直接粘贴到公开 issue、commit 或文档。

## 前置准备

1. 在仓库外克隆 `https://github.com/grapeot/ai_session_export`（默认落点 `<ai_home>/.local/upstream/ai_session_export`；需 Python 3.11+，DeepSeek Harness 源需 `PATH` 中有 `zstd`）。
2. 在 `<ai_home>/.local/machine.yaml` 配置 `session_archive_dir`、`session_archive_state_dir`、`ai_session_export_dir`（优先级：`CLI > 环境变量 > machine.yaml > <ai_home>/.local/ 默认值`）；缺项时脚本会立刻报错退出。

## 导出

1. 运行增量刷新（逐源导出上游 + Hermes、Orca Bot 与 subagent 会话；加 `--snapshot-bots` 可选追加本机 Orca Bot 配置快照）：
   ```bash
   python3 scripts/session-archive/refresh_archive.py --snapshot-bots
   ```
   - 不使用上游 `--source all`，避免任一默认存储缺失时中止。
   - 重复执行即为增量模式：未变更会话自动跳过；Orca Bot Home 主会话按本地日期与 `/clear` 上下文段切成只追加分块（旧块只读不重写），普通线程就地更新。
   - 产出格式：`$SESSION_ARCHIVE_DIR/<source>/<YYYYMMDD>_<title>.md`，顶部带 YAML frontmatter，正文为 `## User` / `## Assistant`。
2. Cherry Studio（**按需手动源，周期归档默认跳过**；只读快照副本，不碰活库）：
   ```bash
   python3 scripts/session-archive/cherry_studio_export.py
   ```
3. 正式周期归档收尾（**必做**）：在 `<state_dir>/cycles.json` 登记具名周期快照（区分 `periodic`、`initial`、`backfill`、`maintenance`），并同步更新 `<ai_home>/.local/session-archive/index.md`：
   ```bash
   python3 scripts/session-archive/cycle_audit.py record-cycle <YYYY-MM-DD> \
     --kind periodic --period-start <YYYY-MM-DD> --period-end <YYYY-MM-DD> --snapshot-counts
   ```
4. 手动补充源标准化（如桌面端导出的 `.md` / 含图 `.zip`）：经 `cycle_audit.py normalize-manual` 补齐最小 frontmatter 并统一落盘 `$SESSION_ARCHIVE_DIR/manual-chats/<batch>/`，以便 `search_archive.py` 检索：
   ```bash
   python3 scripts/session-archive/cycle_audit.py normalize-manual <raw_dir> \
     --date <YYYY-MM-DD> --batch-name <batch>
   ```

## 检索

1. 先用词法检索查人名、项目、标识符、日期或会话 ID（有 `rg` 用 `rg`，无 `rg` 自动回退纯 Python）：
   ```bash
   python3 scripts/session-archive/search_archive.py '<正则>' [source]
   ```
2. 汇报命中时给出会话标题、日期、来源和可直接核验的原话摘录，不要只给二手摘要。

## 失败边界

- 归档只保留 user/assistant 正文，过滤工具调用、工具返回、推理与系统提示；只在工具输出里出现过的报错查不到，无正文 prose 的空会话会被跳过。
- Orca 源只覆盖本机 Bot 会话，锚定 `session_id`（`--full` 不重写既有主会话分块）；Bot 快照只存配置与记忆白名单目录，不含对话正文与 `reports/`。
- 桌面端本地加密或不落明文的会话无法自动导出，手动导出后统一归入 `$SESSION_ARCHIVE_DIR/manual-chats/`，避免分散建立独立顶级目录。
- 批量统计或分析前必须剔除跨源镜像（如 Orca 与底层执行器双源重复）、新源首次接入的跨周期历史回溯、自动化噪声存根（如定时日报、`observer-sessions`、`codex-auto-review`）以及上下文压缩摘要。
- 客户端升级或上游更新后，先跑 `--dry-run` 核对各源统计变化；编写解析脚本前先抽样核对实际标题与换行格式。

## 周期分析与规则晋升闭环

每轮正式周期归档后按以下顺序收口：

1. **周期归档与登记**：运行 `refresh_archive.py --snapshot-bots`（`cherry_studio` 默认跳过），用 `cycle_audit.py record-cycle --kind periodic` 写入 `state/cycles.json`，并更新 `.local/session-archive/index.md`（单列新源首次历史回溯）。
2. **手动源入库**：若有手动导出，运行 `cycle_audit.py normalize-manual` 标准化入 `archive/manual-chats/`，核查分叉共享前缀与 `_No content_` 空回复。
3. **去重分类**：运行 `python3 scripts/session-archive/cycle_audit.py audit --since <起> --until <止>`，剔除跨源镜像、跨周期回溯与自动化噪声存根。
4. **双视角报告**：在 `.local/session-archive/analysis/` 产出流程与项目管理、判断与个人发展两份周期分析报告（初始 `status: draft`）。
5. **规则晋升**：将经跨周期实证的候选边界按 [`sops/rule-promotion.md`](rule-promotion.md) 送审晋升。

## 验收

- 连续跑两次 `python3 scripts/session-archive/refresh_archive.py`：第二次不应新建文件（仅活跃写入中会话可能显示 updated）；启用 `--snapshot-bots` 时，复跑 `snapshot_orca_bots.py` 应显示 `unchanged`。
- 检查 Orca 主会话分块：`message_offset + message_count` 首尾相接且既有分块哈希不变。
- 对已接入源（含 `manual-chats`）运行 `search_archive.py '<已知词>' <source>` 验证命中。
- 正式周期归档完成后，`cycle_audit.py list-cycles` 可见本轮 `periodic` 记录且 `.local/session-archive/index.md` 已登记本批次。
