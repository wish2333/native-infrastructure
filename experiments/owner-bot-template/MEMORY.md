---
origin: original
---

# Memory

每行一条自包含事实，最新置顶；长细节拆分到 `memory/<topic>.md`。

编写准则：
- 脱离原对话仍可独立读懂，带 `YYYY-MM-DD` 日期前缀。
- 只记录当前生效的正向规则、客观状态与必要边界，省略对话编号与过程修正痕迹。
- **同主题就地替换**：外部 Agent 或子代理写入动态状态与版本迭代前，必须先检索同主题旧条目并就地替换或合并，严禁只追加历史版本副本制造熵增。
- **体积上限**：建议控制在 **3 KB** 以内；长细节与专题台账下沉至 `memory/<topic>.md`。
- 严禁写入 API key、token、凭据或本机私密路径。

## 事实索引

- YYYY-MM-DD `<项目/领域>` 定位与当前里程碑摘要。详见 `memory/<project-slug>-overview.md`（项目概览）或 `memory/orchestration.md`（编排规范）
