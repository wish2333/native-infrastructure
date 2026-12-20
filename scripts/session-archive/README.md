---
origin: adapted
---

# 会话归档脚本说明（`scripts/session-archive/`）

支撑 [`sops/session-archive.md`](../../sops/session-archive.md) 的跨平台 Python 3 脚本（无 `.sh`/bash 依赖）。所有路径均支持按 **`CLI 参数 > 环境变量 > machine.yaml > <ai_home>/.local/ 默认值`** 解析，零硬编码本机路径或用户名。

## 脚本清单

| 脚本 | 用途 | 外部依赖 |
|---|---|---|
| `refresh_archive.py` | 逐源增量导出上游会话（避免 `--source all` 因缺源报错），再调用 `extra_export.py`。缺失上游克隆时立刻报错并给出 `git clone` 提示。 | Python 3.11+ 与本地克隆 [`grapeot/ai_session_export`](https://github.com/grapeot/ai_session_export) |
| `search_archive.py` | 对归档 `*.md` 做不区分大小写的正则检索。优先使用 `PATH` 上的 `rg`，无 `rg` 时回退纯 Python `re` 扫描。 | Python 3 stdlib（可选 `rg`） |
| `extra_export.py` | 补充导出 Hermes（只读查询 `state.db`）以及上游过滤掉的 subagent 会话（DeepSeek Harness、Grok、Claude Code sidechains）。 | `--upstream-src` / `AI_SESSION_EXPORT_SRC` / `AI_SESSION_EXPORT_DIR` |
| `cherry_studio_export.py` | 增量导出 Cherry Studio SQLite 会话库。读取前复制到临时目录，不直接打开活库，并校验输出 frontmatter 与消息数。 | Python 3 stdlib |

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

## 为什么不 vendor `grapeot/ai_session_export`

该上游仓库没有 `LICENSE` 文件，且是一个随各家客户端存储格式迭代的多模块 Python 包。请在仓库外按 `AI_SESSION_EXPORT_DIR` 自行克隆维护。
