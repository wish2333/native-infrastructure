---
origin: adapted
---

# 会话归档与检索 SOP

跨工具维护一份私有、增量的 Markdown 会话归档，并在重新提问前先检索历史结论。跨平台 Python 3 脚本位于 [`scripts/session-archive/`](../scripts/session-archive/README.md)（零硬编码本机路径；脚本参数、环境变量与底层存储细节见该说明及各脚本 `--help`）。上游 `grapeot/ai_session_export` 因无 `LICENSE` 不做 vendor，通过 `machine.yaml` 或 `AI_SESSION_EXPORT_DIR` 传入本地克隆。

## 适用场景

- 某个历史决策、指令、报错或措辞来自过去的 AI 会话，但忘了是哪个工具产生的。
- 周期性复盘跨工具工作流，按 [`sops/rule-promotion.md`](rule-promotion.md) 沉淀经实证的规则候选。

## 隐私边界

- 会话归档、可选 Orca Bot 快照与状态文件（含会话 ID、正文与 Bot 记忆）**只准写入 Git 忽略的私有目录**（默认 `<ai_home>/.local/session-archive/`），严禁写入公开跟踪路径，也不要将原文摘录直接粘贴到公开 issue、commit 或文档。

## 前置准备

1. 在仓库外克隆 `https://github.com/grapeot/ai_session_export`（默认落点 `<ai_home>/.local/upstream/ai_session_export`；需 Python 3.11+，DeepSeek Harness 源需 `PATH` 中有 `zstd`）。
2. 在 `<ai_home>/.local/machine.yaml` 配置 `session_archive_dir`、`session_archive_state_dir`、`ai_session_export_dir`（优先级：`CLI > 环境变量 > machine.yaml > <ai_home>/.local/ 默认值`）；缺项时脚本会立刻报错退出。

## 导出

日常增量刷新只执行以下步骤 1–3，严禁顺手运行 `cycle_audit.py record-cycle` 关账；正式周期关账仅在人类 owner 明确要求后执行（见下方「周期分析与规则晋升闭环」第 5 步）。

1. 运行增量刷新（逐源导出上游 + Hermes、Orca Bot 与 subagent 会话；加 `--snapshot-bots` 可选追加本机 Orca Bot 配置快照）：
   ```bash
   python3 scripts/session-archive/refresh_archive.py --snapshot-bots
   ```
   - 不使用上游 `--source all`，避免任一默认存储缺失时中止。
   - 重复执行即为增量模式：未变更会话自动跳过；Orca Bot Home 主会话按本地日期与 `/clear` 上下文段切成只追加分块（旧块只读不重写），普通线程就地更新。
   - 产出格式：`$SESSION_ARCHIVE_DIR/<source>/<YYYYMMDD>_<title>.md`，顶部带 YAML frontmatter，正文为 `## User` / `## Assistant`。
   - 末尾会只读输出 `Notice: <N> manual/unnormalized file(s) detected since last cycle:`，提示受管源之外的手工新增或未标准化文件；按周期闭环第 2 步清理后复跑应归零。
2. Cherry Studio（**按需手动源，周期归档默认跳过**；只读快照副本，不碰活库）：
   ```bash
   python3 scripts/session-archive/cherry_studio_export.py
   ```
3. 手动补充源标准化（如桌面端导出的 `.md` / 含图 `.zip`）：经 `cycle_audit.py normalize-manual` 补齐最小 frontmatter 并统一落盘 `$SESSION_ARCHIVE_DIR/manual-chats/<batch>/`；原始未标准化 `.md`/`.zip` 用 `--move-raw-to` 移至 `<ai_home>/.local/session-archive/raw-manual/<batch>`，不在 `archive/` 下双存。输入可为目录或单个文件；无 `## Turn N` 标记的方案/复盘文档按 `doc_kind: note` 写入最小 frontmatter：
   ```bash
   python3 scripts/session-archive/cycle_audit.py normalize-manual <raw_dir_or_file> \
     --date <YYYY-MM-DD> --batch-name <batch> \
     --move-raw-to <ai_home>/.local/session-archive/raw-manual/<batch>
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
- 桌面端本地加密或不落明文的会话无法自动导出，手动导出后经 `normalize-manual` 统一归入 `$SESSION_ARCHIVE_DIR/manual-chats/<batch>/`；原始未标准化文件用 `--move-raw-to` 移至 `<ai_home>/.local/session-archive/raw-manual/`，不在 `archive/` 下双存。
- `cycle_audit.py audit` 只按窗口与命名/日期把未标准化文件单列 `unnormalized`、回溯或旧线程续聊单列 `backfill`、已知自动化噪声存根（如 `hermes` 的 `info_daily`/`Subagent_`）单列 `noise`；批量统计或分析前仍须人工复核剔除跨源镜像（如 Orca 与底层执行器双源重复）、`observer-sessions`/`codex-auto-review` 等其他噪声与上下文压缩摘要。
- 客户端升级或上游更新后，先跑 `--dry-run` 核对各源统计变化；编写解析脚本前先抽样核对实际标题与换行格式。

## 周期分析与规则晋升闭环

每轮周期按以下顺序收口与复盘（`record-cycle` 关账须在按需周期复盘与整改完成后、且经人类 owner 明确发令后执行，确保 `cycles.json` 的收尾水位与快照覆盖全部自动、手动与复盘整改期间新增的文件）：

1. **自动刷新**：运行 `refresh_archive.py --snapshot-bots`（`cherry_studio` 默认跳过），核对末尾输出的非受管/手工变动提示，确认没有漏登的手工落盘文件。
2. **手动源标准化入库**：若有手动导出，运行 `cycle_audit.py normalize-manual` 写入 `archive/manual-chats/<batch>/`，并用 `--move-raw-to <ai_home>/.local/session-archive/raw-manual/<batch>` 将原始 `.md`/`.zip` 移出 `archive/`（不留在 `archive/` 下双存），核查分叉共享前缀与 `_No content_` 空回复。
3. **窗口盘点**：运行
   ```bash
   python3 scripts/session-archive/cycle_audit.py audit --since-last-cycle --since <起> --until <止>
   ```
   确认 `unnormalized == 0`（无日期/无 frontmatter 文件与 `archive/` 下原始投放目录必须归零）；跨源镜像（如 Orca 与底层执行器双源重复）由人工按 `session_id`/日期复核高体量会话，`audit` 不自动剔除跨源镜像。`backfill` 桶单列水位之后修改的旧日期文件（可能是历史回溯或旧线程续聊），人工核验归属。
4. **按需周期复盘**：在 `.local/session-archive/analysis/` 按需产出精简周期复盘（可单篇，不凑篇幅，不强制两份固定长报告），按两段式闭环推进（任务书、底稿与定稿骨架见 [`docs/examples/cycle-analysis-template.md`](../docs/examples/cycle-analysis-template.md)），并保留 3 条硬约束：
   - **上半场：初步分析（轻量执行档，只交硬底座）**：固定输出 4 块：
     1. 增量刷新与门禁实跑原文。
     2. 上一周期整改项的实盘回访状态（已根治或复发）。
     3. 命中 Micro-COE 条件的原始事件卡。触发条件为被人类打回或返工、验收结果与现场不符、跨会话同类摩擦 ≥2 次、单次受阻或异常重试 ≥3 次。每张事件卡必须带精确 `归档路径:行号`、用户原话摘录，以及可能关联的 `docs/opinions/` 锚点或观察池编号。
     4. 存量红灯的实查根因。必须查实代码或配置，不得凭字段名猜结论，不得越位评判业务优先级，不得代写规则归类或附带改规则执行单。
   - **下半场：独立窗口深度探讨（核验 → 5 Whys → 三层防呆）**：
     1. 接手第一步必须按事件卡回查一手原话与代码或配置；未核验不得发问。
     2. 对照历史周期分析报告、`docs/opinions/` 公开判断锚点与观察池做跨周期 5 Whys 归因，同时判断是否需补充或更新既有观点资产；跨 Bot 复现的系统缺口不得按“单域已修”销项。
     3. 按 [`sops/rule-promotion.md`](rule-promotion.md) 的三层防呆优先级决定每条结论的落点，并单列「① 减法清单」与「② 不改观察名单」。
     4. **不催关账红线**：深度探讨与整改落地全程在“未关账”状态下推进；探讨窗口事项的准出标准不得混入“是否关账”，期间及收尾时不得主动追问或催促人类 owner 关账；讨论与整改完成后只关闭讨论事项本身，待人类 owner 另行发起补跑与关账。
   - 硬约束：
     1. **分析与改规则物理隔断**：周期分析报告不得附带修改模板或 SOP 或 Bot 规则的 P0/P1/P2 执行单；确需修改持久规则的条款必须按 [`sops/rule-promotion.md`](rule-promotion.md) 写入独立私有候选单，由另一次独立会话审批，不得在分析会话内顺手改模板。
     2. **强制「减法清单」与「不改观察名单」**：每份周期分析必须单列「① 减法清单（本周期引发阻力、过时或重复、宜删减的既有规则/模板/记忆）」与「② 不改观察名单（单次偶发翻车或模型代际补丁，本周期显式不入模板/SOP）」。
     3. **实盘反核验**：涉及文件数、门禁结果、Bot 状态或规则条文的每条事实结论，必须基于当轮只读命令输出或精确 `路径:行号`，不得仅凭会话二手摘要落笔。
5. **事后补跑刷新与周期收尾落账（人工触发）**：仅在人类 owner 完成本周期调整并显式发令「补跑并关闭本周期 / 关账」后执行，日常增量刷新禁止运行。先补跑一次 `refresh_archive.py --snapshot-bots`，把深度探讨与整改期间的会话纳入归档，并复跑 `cycle_audit.py audit` 确认 `unnormalized == 0`；再执行 `record-cycle` 登记具名周期快照（同时记录 `captured_at` 与 `closed_at`，区分 `periodic`、`initial`、`backfill`、`maintenance`；`periodic` 缺少 `--confirm-close` 会以退出码 `2` 拒绝写入）：
   ```bash
   python3 scripts/session-archive/cycle_audit.py record-cycle <id> \
     --kind periodic --period-start <起> --period-end <止> --snapshot-counts --confirm-close
   ```
   并同步更新 `.local/session-archive/index.md`（单列新源首次历史回溯）。若本周期尚未闭环则暂不落账，待人工触发闭环后再登记。
6. **规则晋升**：将经跨周期实证的候选边界按 [`sops/rule-promotion.md`](rule-promotion.md) 送审晋升（独立于分析会话）。

## 验收

- 连续跑两次 `python3 scripts/session-archive/refresh_archive.py`：第二次不应新建文件（仅活跃写入中会话可能显示 updated）；启用 `--snapshot-bots` 时，复跑 `snapshot_orca_bots.py` 应显示 `unchanged`。
- 检查 Orca 主会话分块：`message_offset + message_count` 首尾相接且既有分块哈希不变。
- 对已接入源（含 `manual-chats`）运行 `search_archive.py '<已知词>' <source>` 验证命中。
- 正式周期归档完成后，`cycle_audit.py list-cycles` 可见本轮 `periodic` 记录且 `.local/session-archive/index.md` 已登记本批次。
