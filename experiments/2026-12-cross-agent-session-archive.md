---
origin: original
status: completed
decision: adapt
date: 2026-12-19
upstream: "https://github.com/grapeot/ai_session_export"
---

# 实验：跨工具增量会话归档与词法优先检索

## 假设

维护一份私有、增量的跨工具 Markdown 会话归档，并采用**词法检索优先**（`rg` / 正则），能在查历史决策和措辞时明显优于逐个翻不同客户端的历史 UI。

## 方案对比（A vs B）

- **A（基线）**：各自工具独立的 JSONL / SQLite 历史存储与 UI，格式不统一且难以跨工具搜索。
- **B（候选）**：上游 `grapeot/ai_session_export` + 配套跨平台脚本 `scripts/session-archive/`（补充 Hermes 与 subagent、Cherry Studio），统一输出 `<source>/<YYYYMMDD>_<title>.md`。

## 结果与边界

- **收益**：一次检索覆盖多源，增量重跑跳过未变更会话，只读查询活库快照不污染客户端数据。
- **协议与维护边界**：上游仓库无 `LICENSE` 文件，不做 vendor，通过 `machine.yaml` 的 `ai_session_export_dir`（或环境变量）传入本地克隆。
- **内容边界**：只存 user/assistant 正文，不收录 tool output；查不到不代表没发生过。

## 决策

- [ ] `adopt`
- [x] `adapt` — 落地 `sops/session-archive.md` 与跨平台脚本 `scripts/session-archive/`。
- [ ] `reject`
