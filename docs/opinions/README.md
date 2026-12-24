---
origin: original
---

# 对「最佳实践」的一手判断

这里存放**在真实工作里亲自踩完坑之后**留下的判断，用来区分“网上流传的做法”与“实际跑通的结论”。它们不是死板的行动规范，而是用来**观察新实践的诊断锚点**——当真实情况与某条判断产生偏差时，借此定位是背景条件变了、还是底层判断需要修正。每篇只讲一个核心判断，统一采用四段式结构：**常见说法 / 原主张** → **实际发生了什么** → **反例或边界** → **当前取舍**。

## 完整逻辑链

十篇判断并非彼此孤立的经验碎片，而是顺着同一条因果链逐层推出来的：

1. **先看清底层限制**：带工具的执行环境自带急着收口的倾向，容易压平模糊问题；进入上下文之后，模型眼里只是一锅平铺的文本，既分不清核心目标与参考材料，又天生偏好平滑掉缺口与报错，而人的工作记忆同样会被高频切换切碎。因此第一步不是急着写规则，而是**把探索和执行分开**（[`talk-before-tools`](2026-12-talk-before-tools.md)），并**用物理隔离、受控分层与干净重开保护人机双侧上下文**，同时划清压缩/重开与强耦合收口的边界（[`context-quarantine-and-coupling`](2026-12-context-quarantine-and-coupling.md)）。
2. **再定人如何审校**：既然模型会平滑掩盖破绽、对自身产出又容易乐观自评，人就不能只看零散要点或免审成品。评估内部推理时，要求**拉通首尾咬合的完整逻辑链**（[`full-logic-chain-over-fragments`](2026-12-full-logic-chain-over-fragments.md)）；推进真实任务时，允许报备式先做完目标，但必须**靠留痕调查、视角/模态隔离的契约化盲审与外部真实标尺验收**，而不是凭内置直觉糊弄过关（[`grounded-reporting-over-smoothing`](2026-12-grounded-reporting-over-smoothing.md)）。
3. **接着划分软硬约束**：审校之后，只有挂着客观硬反馈的规则才能充当防回退的棘轮；脱离硬反馈、靠印象攒下来的旧规则只会制造干扰（[`hard-feedback-vs-unverified-rules`](2026-12-hard-feedback-vs-unverified-rules.md)）。同样地，确定性底线和不可逆风险必须交给**自动门禁**，避免靠人的注意力反复顶班，但对业务尚未吃透时摸出的某一条走法不能误写成死规则锁死解空间（[`gates-for-invariants-not-paths`](2026-12-gates-for-invariants-not-paths.md)）。
4. **最后落到长期维护**：把前面三层装进一个长期演进的个人工作台，剩下四个问题都是为了防止系统随时间腐烂——历史记录**按版本留流水账并与热上下文冷热分离**（[`versioned-log-over-adr-only`](2026-12-versioned-log-over-adr-only.md)），高频动态状态与可低成本现场探测的现实**禁止写入静态文档双写**（[`no-dual-write-for-dynamic-state`](2026-12-no-dual-write-for-dynamic-state.md)），公开框架与私有数据通过**唯一主仓加白名单**隔离（[`why-not-a-second-display-repo`](2026-12-why-not-a-second-display-repo.md)），外部流行方案则**先跑 A/B 并保留否决记录**（[`ab-test-before-adopting-workflows`](2026-12-ab-test-before-adopting-workflows.md)）。

## 篇目索引

| 层次 | 篇目 | 核心判断 |
|---|---|---|
| 底层限制 | [`2026-12-talk-before-tools.md`](2026-12-talk-before-tools.md) | 带着工具干活容易变成赶工，先纯聊天把事想清楚 |
| 底层限制 | [`2026-12-context-quarantine-and-coupling.md`](2026-12-context-quarantine-and-coupling.md) | 平铺上下文分不清主次，以隔离、分层与重开保护人机双侧注意力 |
| 审校方式 | [`2026-12-full-logic-chain-over-fragments.md`](2026-12-full-logic-chain-over-fragments.md) | 零散观点没法审，完整逻辑链才看得出破绽 |
| 审校方式 | [`2026-12-grounded-reporting-over-smoothing.md`](2026-12-grounded-reporting-over-smoothing.md) | 拿留痕调查、契约化隔离盲审与外部真实标尺，对抗 AI 的平滑自评 |
| 软硬约束 | [`2026-12-hard-feedback-vs-unverified-rules.md`](2026-12-hard-feedback-vs-unverified-rules.md) | 有硬反馈的规则能防回退，没反馈的规则只会拖后腿 |
| 软硬约束 | [`2026-12-gates-for-invariants-not-paths.md`](2026-12-gates-for-invariants-not-paths.md) | 硬不变量交给自动门禁，不锁死实现路径 |
| 长期维护 | [`2026-12-versioned-log-over-adr-only.md`](2026-12-versioned-log-over-adr-only.md) | 按版本留流水账，比只写结论文档更好校验 |
| 长期维护 | [`2026-12-no-dual-write-for-dynamic-state.md`](2026-12-no-dual-write-for-dynamic-state.md) | 动态状态与可探测现实不入静态文档，只留人类意图与防踩坑负约束 |
| 长期维护 | [`2026-12-why-not-a-second-display-repo.md`](2026-12-why-not-a-second-display-repo.md) | 拒绝维护第二个「展示柜式」公开仓库（白名单隔离） |
| 长期维护 | [`2026-12-ab-test-before-adopting-workflows.md`](2026-12-ab-test-before-adopting-workflows.md) | 引入流行工作流前先跑 A/B，保留被拒绝的记录 |
