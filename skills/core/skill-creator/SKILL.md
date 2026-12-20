---
name: skill-creator
description: >
  建立、改写与验证 Agent Skill：面谈需求、写 draft、用真实 prompt 做有/无对照、按反馈迭代、优化触发描述。
  Use when the user wants to create a new skill from scratch, rewrite or tighten an existing SKILL.md,
  run evals or A/B compare a skill's effect, fix a skill that never fires (or fires wrongly),
  benchmark skill performance, or tune a skill description for triggering accuracy.
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [skill-authoring, evals, description-tuning, benchmarking]
---

# Skill Creator

建技能、改技能、验技能、调触发。四件事共用一条主线：**面谈 → draft → 有/无对照跑 → 人工评审 → 迭代**。

## 先判型

| 用户的意思 | 走哪条 |
|---|---|
| 想做新技能，"把刚才这套存成 skill" | 建立（第 1 节） |
| 已有技能不好用、太啰嗦、效果差 | 改写（第 1 节给 draft，再走验证） |
| 不确定改完是不是真变好了 | 验证（第 2 节对照跑） |
| 从来不被加载，或老在不该加载时加载 | 触发优化（第 5 节） |

判型不清就问一句"你是想新做一个，还是改现有的"，别猜。

## 1 建立与改写

### 面谈

先问清、再落笔。四个必答：

1. 要 agent 做成什么事，产出长什么样
2. 什么时候该触发——用户会怎么开口说这件事（记原话，不要抽象成"相关场景"）
3. 依赖什么：需要的脚本、外部命令、模型、网络
4. 要不要留测试用例——产出可客观验证（文件转换、数据抽取、固定流程）就留；主观产出（文风、审美）可以只留 prompt 不留断言

另外补两类信息，它们决定技能写得好不好：**已知的翻车方式**（这类任务模型常在哪里偷懒、跳过验证、写错路径）、**相邻能力的分工**（同样的请求还有哪个技能会接，谁该赢）。

材料已经在当前会话里（"把刚才这套存成 skill"）时，先从对话历史里提取：用过的工具、实际顺序、用户中途的纠正、输入输出的具体格式。缺的才问。

一轮问清再动笔，每次追问不超过 4 个问题。

### 写 draft

```
skill-name/
├── SKILL.md        必需：frontmatter（name、description）+ 正文
├── scripts/        确定性操作：同样输入必须同样输出
├── references/     按需加载的细节（规则表、平台差异、长清单）
└── assets/         产出用模板、图标、样板文件
```

写法要点，细则与反例见 `references/writing.md`：

- **description 是唯一的触发入口**。只写"是什么 + 什么时候用"，把具体说法、同义表述都放进去。正文里再讲"何时使用"是浪费——正文只有 skill 被加载后才可见。
- 正文讲 **为什么**，不堆 MUST/ALWAYS。模型有能力理解理由，被规则捆住反而会僵。
- 抽象层留在 SKILL.md，产品名、命令、路径下沉到 `references/runtimes.md` 之类的分文件里。技能本体不绑定某一台机器或某一个客户端。
- SKILL.md 控制在 300 行内。超了就把某一节整体搬进 references，并在原处留一行指向新文件。
- 每写完一节自问：**删掉这句，模型会做错吗？** 不会就删。冗余不会让技能更强，只会稀释信号。
- 已知失败路径要显式写出来（"这里会静默跳过校验，所以每步都要回读确认"），比正面叮嘱有效得多。
- 确定性操作写成脚本。模型每次重写一遍同样的辅助脚本，就是在提示该把它收进 `scripts/`。

### 留测试用例

2-5 条真实口吻的 prompt 写进 `evals/evals.json`（字段见 `references/schemas.md`）：

- 用用户真的会说的话：带路径、文件名、背景、含糊语气，甚至错别字
- 偏边界，不写"帮我处理一下数据"这种没区分度的
- `assertions` 要可判定、读一行就懂（"没有使用 git add -A"而不是"遵守了暂存规范"）
- 主观产出不硬造断言，留给人工评审

## 2 验证：有/无对照跑

派子 agent 跑，同一轮发出"有 skill"和"无 skill"两路，输入用同一份 fixture 拷贝隔离。各客户端具体怎么派、没有子 agent 时怎么退化，见 `references/runtimes.md`。

产物落 `<skill>-workspace/iteration-N/eval-<id>/{with_skill,without_skill}/outputs/`。

流程：

1. **同轮发出全部 run**。别先跑 with 再回头补 baseline——两批环境下漂移，对照就不成立。
2. 跑的同时起草 assertions，讲给用户听（"我打算验这三条，你看够不够"）。
3. 逐个收结果，把耗时/用量落进各 run 目录的 `timing.json`；这是唯一一次能拿到，别攒到最后。
4. 评级：能脚本判定的写脚本判，判不了的交 grader 子 agent，结果写 `grading.json`。
5. 聚合：`python3 scripts/aggregate.py <iteration-dir> --skill-name <name>` → `benchmark.json` + `benchmark.md`（pass_rate、耗时、用量的 mean±stddev 与 delta）。
6. 出报告：`python3 scripts/report.py <iteration-dir> --skill-name <name>` → 静态 HTML。把路径给用户，让他自己打开看；第 2 轮起加 `--previous <上一轮 iteration 目录>`。
7. **同一配置只跑一次，测到的是运气。** 有条件就每条用例跑 3 次（目录写成 `rep-1`/`rep-2`/`rep-3`，`aggregate.py` 会按 run 取 mean±stddev），报数时把波动一起给；只跑一次就明说这是点估计，别当结论。
8. 收反馈：用户点过 / 说过之后，读 `feedback.json` 或直接听他说，再改技能，进 `iteration-N+1`。

## 3 评审：人在回路

- **改的人不能当评委。** 自己改、自己跑、自己评，同一上下文里早就锚定了自己的改法，评分基本不可信——要么派没参与改动的子 agent，要么把两版产物去掉标签做盲评。给用户看结果，永远排在你下结论之前。
- 看聚合数据之外的三件事：始终全过的 assertion（没有区分度，白测）、高方差的用例（可能 flaky，结论不稳）、耗时/用量换来的是什么（值不值）。
- 需要判断"新版真的更好吗"时用**盲评**：两个版本的输出去掉标签，交独立子 agent 判优劣，再问它为什么这么判（见 `references/rubric.md` 的盲评段）。

## 4 迭代纪律

- 一次只改一个方向，改完重跑**全部**用例，包括 baseline。
- **涨分先怀疑用例太少。** 只有三五条用例时连涨两轮，多半是对着这几条过拟合：补边界用例或换真实 prompt 重跑，分掉下来就说明原涨幅是假的。宁可换一种表述思路重来，也别在样本上调参数。
- 读 transcript，不只读产物。技能若在诱导模型反复重写同一个辅助脚本，把那脚本收进 `scripts/`。
- 停手条件：用户满意、反馈全空、或连续一轮没有实质进步。

## 5 触发优化（description）

1. **生成 20 条查询**，写进 `evals/trigger.json`：
   - 8-10 条该触发：同一意图的不同语气（正式/口语/带文件名）、不提技能名的说法、与相邻技能竞争时该赢的场景
   - 8-10 条近义反例：共享关键词但实际该交给别的工具。**别写一眼无关的负例**（"写个斐波那契"对 PDF 技能不构成测试）
2. **用户过一遍**。太难/太假的删掉；这一步偷懒，后面全是垃圾进垃圾出。
3. **子 agent 盲判**：只给子 agent 技能的 `name` + `description` 和一条查询，问"你会不会加载这个技能"。按 60/40 切 train/test，各自算准确率。
4. **改 description，重判**。选 test 准确率最高的版本，别选 train 的（那就是过拟合）。
5. 前后对比给用户看，确认后再写回 frontmatter。

局限要讲明：盲判测的是"看描述会不会触发"，不等于客户端的真实路由（简单一步就能做完的请求，即使描述完全匹配也可能不触发技能）。结论拿不准就在报告里写清楚，别包装成确定收益。

## 交付前检查

```bash
python3 scripts/validate.py <skill-dir>
```

它查：frontmatter 是否合法、name 命名与长度、description 长度与禁用字符、正文引用的 `references/*` 是否真的存在、SKILL.md 行数预警、`scripts/*.py` 是否能编译。

另外两条仓库级纪律：

- 目录是唯一源，改技能只改源目录；安装靠软链，别在产品目录里直接改正文。
- 装完要登记：安装视图与本仓库索引同步，别让清单和实况分叉。

## 参考

- `references/writing.md` — 写法细则、description 模式、常见反例
- `references/runtimes.md` — 各客户端怎么派子 agent、无子 agent 时的降级做法
- `references/rubric.md` — 静态自检清单、人工评审视角、盲评做法
- `references/schemas.md` — evals / grading / benchmark / feedback / trigger 的字段
