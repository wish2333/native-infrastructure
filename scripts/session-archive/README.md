---
origin: adapted
---

# 会话归档脚本说明（`scripts/session-archive/`）

支撑 [`sops/session-archive.md`](../../sops/session-archive.md) 的跨平台 Python 3 脚本（无 `.sh`/bash 依赖）。所有路径均支持按 **`CLI 参数 > 环境变量 > machine.yaml > <ai_home>/.local/ 默认值`** 解析，零硬编码本机路径或用户名。

## 脚本清单

| 脚本 | 用途 | 外部依赖 |
|---|---|---|
| `refresh_archive.py` | 逐源增量导出上游会话（避免 `--source all` 因缺源报错），再调用 `extra_export.py`；加 `--snapshot-bots` 时可选追加 Orca Bot 快照。缺失上游克隆时立刻报错并给出 `git clone` 提示。 | Python 3.11+ 与本地克隆 [`grapeot/ai_session_export`](https://github.com/grapeot/ai_session_export) |
| `search_archive.py` | 对归档 `*.md` 做不区分大小写的正则检索。优先使用 `PATH` 上的 `rg`，无 `rg` 时回退纯 Python `re` 扫描。 | Python 3 stdlib（可选 `rg`） |
| `extra_export.py` | 补充导出 Hermes（只读查询 `state.db`）、Orca bot 会话（本机 `orca` CLI 列会话，快照读取 `agent-session-domain.db`）以及上游过滤掉的 subagent 会话（DeepSeek Harness、Grok、Claude Code sidechains）。 | `--upstream-src` / `AI_SESSION_EXPORT_SRC` / `AI_SESSION_EXPORT_DIR`；Orca 源另需 `orca`（`ORCA_CLI`） |
| `cherry_studio_export.py` | 按需手动增量导出 Cherry Studio SQLite 会话库（周期归档默认跳过）。读取前复制到临时目录，不直接打开活库，并校验输出 frontmatter 与消息数。 | Python 3 stdlib |
| `snapshot_orca_bots.py` | 可选：按内容摘要增量保存本机 Orca Bot Home 的身份与配置快照（`SOUL.md`、`MEMORY.md`、`memory/`、`skills/` 等，不含会话与 `reports/`），输出私有目录并附 manifest。 | Python 3 stdlib |
| `cycle_audit.py` | 周期归档台账（`state/cycles.json` 区分 `periodic`/`initial`/`backfill`/`maintenance`）、周期窗口去重盘点，以及手动 `.md`/`.zip` 归档标准化入 `archive/manual-chats/`。 | Python 3 stdlib |

## 配置方式

推荐直接配置在 `<ai_home>/.local/machine.yaml`（参见 `bootstrap/machine.example.yaml`），无需每次手动 export；也可以临时用环境变量或 CLI 参数覆盖：

```bash
# macOS / Linux
export SESSION_ARCHIVE_DIR="<private_archive_dir>"
export SESSION_ARCHIVE_STATE_DIR="<private_state_dir>"
export AI_SESSION_EXPORT_DIR="<path_to_ai_session_export_clone>"
```

```powershell
# Windows PowerShell
$env:SESSION_ARCHIVE_DIR = "<private_archive_dir>"
$env:SESSION_ARCHIVE_STATE_DIR = "<private_state_dir>"
$env:AI_SESSION_EXPORT_DIR = "<path_to_ai_session_export_clone>"
```

每个脚本均自带 `--help`（支持 `--config`、`--archive`、`--state-dir` / `--state`、`--upstream-dir` / `--upstream-src`、`--db`、`--dry-run`、`--full`）。

Orca 源默认读 macOS 的 `~/Library/Application Support/orca` 与 `~/.orca/bots`；其他平台或自定义安装可用 `ORCA_SUPPORT_DIR`、`ORCA_BOTS_DIR`、`ORCA_CLI`（或 `extra_export.py` 的 `--orca-support-dir`、`--orca-bots-dir`、`--orca-cli`）覆盖。Orca Bot 会话属于 `refresh_archive.py` / `extra_export.py` 的默认常驻导出；每个 Bot 的 Home 主会话按本地日期切成只追加的分块文件（旧块不重写，frontmatter 带 `message_offset` / `session_message_total` / `chunk_mode: day` / `context_segment`，并在上下文清空后追加 `context_cleared_at` / `context_clear_operation_id`；每次只导出上次未归档的新消息，清空边界与本地日期一样会另起新块（见 `sops/session-archive.md`）；普通线程会话仍单文件增量更新。Orca Bot 快照默认写入 `<ai_home>/.local/session-archive/bot-snapshots`，状态文件为 `<state_dir>/orca-bots-snapshot.state.json`，可用 `ORCA_BOTS_SNAPSHOT_DIR` 或 `snapshot_orca_bots.py --snapshot-dir` 覆盖。

## 为什么不 vendor `grapeot/ai_session_export`

该上游仓库没有 `LICENSE` 文件，且是一个随各家客户端存储格式迭代的多模块 Python 包。请在仓库外按 `AI_SESSION_EXPORT_DIR` 自行克隆维护。
