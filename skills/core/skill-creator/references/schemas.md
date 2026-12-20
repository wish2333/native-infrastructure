# 数据结构

所有文件都是 UTF-8 JSON。目录约定：

```
<skill>-workspace/
├── skill-snapshot/                 改已有技能时，改前快照
└── iteration-1/
    ├── benchmark.json
    ├── benchmark.md
    ├── report.html
    ├── feedback.json
    └── eval-<id>-<短名>/
        ├── eval_metadata.json
        ├── with_skill/
        │   ├── outputs/          产物
        │   ├── timing.json
        │   └── grading.json
        └── without_skill/        改已有技能时目录名为 old_skill/
            ├── outputs/
            ├── timing.json
            └── grading.json
```

## evals/evals.json

技能自带用例，跟着技能走。

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "用户真的会说的那句话",
      "expected_output": "期望结果的一句话描述",
      "files": ["fixture/report.xlsx"],
      "assertions": ["没有使用 git add -A", "push 前请求了确认"]
    }
  ]
}
```

- `id` 从 1 递增，稳定不变（后面迭代要按它对比）
- `files` 相对技能目录或 workspace，没有就空数组
- `assertions` 可以后填：先写 prompt，跑起来的时候再补

## eval_metadata.json（每个用例目录一份）

```json
{
  "eval_id": 0,
  "eval_name": "short-descriptive-name",
  "prompt": "本次实际使用的 prompt（可能与 evals.json 不同，改了要记）",
  "assertions": ["可判定的断言，一条一句"]
}
```

## timing.json

```json
{"total_tokens": 84852, "duration_ms": 23332, "total_duration_seconds": 23.3}
```

拿不到 token 数就只写 duration；字段缺失按未知计，不要填 0（0 会被当成真实测量）。

## grading.json

```json
{
  "expectations": [
    {"text": "断言原文", "passed": true, "evidence": "产物第 12 行的依据，或脚本输出"}
  ]
}
```

字段名固定为 `text` / `passed` / `evidence`，`aggregate.py` 与 `report.py` 都按这个读。`evidence` 不能空——空证据的判定无法复核。

## benchmark.json

`aggregate.py` 生成，结构：

```json
{
  "skill_name": "example-skill",
  "iteration": 1,
  "generated_at": "2026-11-11T02:00:00Z",
  "configurations": {
    "with_skill": {"pass_rate": {"mean": 0.83, "stddev": 0.12}, "duration_s": {"mean": 41.2, "stddev": 6.1}, "evals": 6},
    "without_skill": {"pass_rate": {"mean": 0.42, "stddev": 0.18}, "duration_s": {"mean": 33.0, "stddev": 5.4}, "evals": 6}
  },
  "delta": {"pass_rate": 0.41, "duration_s": 8.2},
  "per_eval": [
    {"eval": "eval-0-xxx", "with_skill": 1.0, "without_skill": 0.33, "delta": 0.67}
  ],
  "non_discriminating": ["始终全过的断言原文"]
}
```

## feedback.json

用户评审后落盘；`report.py` 生成页面时可预填。

```json
{
  "reviews": [
    {"run_id": "eval-0-with_skill", "feedback": "缺坐标轴标签", "timestamp": "2026-11-11T02:10:00Z"},
    {"run_id": "eval-1-with_skill", "feedback": "", "timestamp": "2026-11-11T02:11:00Z"}
  ],
  "status": "complete"
}
```

空 feedback 表示这条没问题，不是没看。

## evals/trigger.json（触发优化用）

```json
{
  "skill_name": "example-skill",
  "queries": [
    {"query": "用户可能输入的话", "should_trigger": true},
    {"query": "共享关键词但该交给别的工具的话", "should_trigger": false}
  ],
  "split": {"train_ratio": 0.6, "seed": 7}
}
```

判定结果另存 `trigger_scores.json`，每条记 `{query, expected, predicted, iteration}`，用于算 train/test 准确率并留痕。
