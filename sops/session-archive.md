---
origin: adapted
---

# 会话归档与检索 SOP

跨工具维护一份私有、增量的 Markdown 会话归档，并在重新提问前先检索历史结论。跨平台 Python 3 脚本位于 [`scripts/session-archive/`](../scripts/session-archive/README.md)（无 `.sh`/bash 依赖，零硬编码本机路径或用户名）。上游 `grapeot/ai_session_export` 因无 `LICENSE` 不做 vendor，通过 `machine.yaml` 或 `AI_SESSION_EXPORT_DIR` 传入本地克隆。

## 适用场景

- 某个历史决策、指令、报错或措辞来自过去的 AI 会话，但忘了是哪个工具产生的。
- 想在统一的可检索目录里查历史，而不是逐个翻不同客户端的历史面板。

## 隐私边界

- 归档包含完整对话正文、标题与项目目录，**只准写入 Git 忽略的私有目录**（默认 `<ai_home>/.local/session-archive/archive`），严禁写入公开跟踪路径。
- 状态文件同样私有（记录会话 ID 与输出文件名）。
- 不要把归档摘录直接粘贴到公开 issue、commit 或文档里。

## 前置准备

1. 在仓库外克隆 `https://github.com/grapeot/ai_session_export`（默认落点 `<ai_home>/.local/upstream/ai_session_export`；需 Python 3.11+，DeepSeek Harness 源需 `PATH` 中有 `zstd`）。
2. 在 `<ai_home>/.local/machine.yaml` 中配置以下字段（也可用同名环境变量或 CLI 参数覆盖，优先级：`CLI > 环境变量 > machine.yaml > <ai_home>/.local/ 默认值`）：
   - `session_archive_dir` / `SESSION_ARCHIVE_DIR`
   - `session_archive_state_dir` / `SESSION_ARCHIVE_STATE_DIR`
   - `ai_session_export_dir` / `AI_SESSION_EXPORT_DIR`
3. 缺少必填配置或上游克隆时，`scripts/session-archive/` 下的脚本会立刻报错退出。

## 导出

1. 运行增量刷新脚本（逐源导出上游 + Hermes 与 subagent 会话）：
   ```bash
   python3 scripts/session-archive/refresh_archive.py
   ```
   常用参数：`--dry-run`（仅统计不落盘）、`--full`（重写未变更会话）、`--sources`（自定义源列表，默认 `dsh claude-code codex grok antigravity`）。
   - 不使用上游 `--source all`，因为任一默认存储缺失时它会直接报错中止。
   - `scripts/session-archive/extra_export.py` 负责补充 Hermes（只读查询 `state.db`）和上游丢弃的 subagent 会话（DeepSeek Harness、Grok、Claude Code sidechains）。
2. Cherry Studio（macOS SQLite 库，纯 Python stdlib，复制快照后读取、不碰活库）：
   ```bash
   python3 scripts/session-archive/cherry_studio_export.py
   ```
   可用 `--db <path>` 覆盖默认库路径，或用 `--dry-run` 预览。
3. 重复执行即为增量模式：未变更会话自动跳过，进行中的会话就地覆盖，文件总数保持稳定。
4. 产出格式：`$SESSION_ARCHIVE_DIR/<source>/<YYYYMMDD>_<title>.md`，顶部为 YAML frontmatter（`source`、`session_id`、`title`、`date`、`message_count` 及可选项目目录/模型/subagent 元数据），正文为 `## User` / `## Assistant`。

## 检索

1. 先用词法检索查人名、项目、标识符、日期或会话 ID（有 `rg` 用 `rg`，无 `rg` 自动回退纯 Python `re` 扫描）：
   ```bash
   python3 scripts/session-archive/search_archive.py '<正则>' [source]
   ```
2. 汇报命中时给出会话标题、日期、来源和一段可直接核验的原话摘录，不要只给二手摘要。

## 失败边界

- 归档只保留 user 与 assistant 正文，过滤掉工具调用、工具返回、推理过程与系统提示。只在工具输出里出现过的报错查不到。
- 没有正文 prose 的会话会被跳过（纯元数据会话、空目录、无用户文本的 Grok 会话等）。查不到不代表对话没发生过。
- Gemini 桌面端本地不存对话文本；仅当存在 Gemini CLI 聊天目录时才会有记录。
- 批量统计或分析前先按元数据过滤自动化噪声会话（如 `observer-sessions`、`codex-auto-review`），并剔除长会话里的上下文压缩摘要（如 `This session is being continued from...`），防止把噪声提示词或摘要转述误当成用户原话。
- 编写解析脚本前先抽样查看实际标题与换行格式（如 `## User [HH:MM]`、CRLF），不凭印象写正则。
- 不在自动导出覆盖范围内的纯聊天深度讨论，可另存于私有目录（如 `<ai_home>/.local/session-archive/manual-chats/`），避免与自动增量归档混淆。
- 客户端升级或上游更新后，先跑 `--dry-run` 核对各源统计变化。

## 验收

- 连续跑两次 `python3 scripts/session-archive/refresh_archive.py`：第二次不应新建文件（只有活跃写入中的会话可能显示 updated）。
- 对每个已接入源跑一次 `python3 scripts/session-archive/search_archive.py '<已知词>' <source>`，确认能命中预期文件。
