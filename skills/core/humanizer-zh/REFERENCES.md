# 扩展词表：STC 不推荐写法

本 skill 附带数据文件 [`stc-avoid.yaml`](stc-avoid.yaml)，是 §12「高频 AI 词汇」的场景化扩展词表。51 个词条，yaml 格式，每条含：

- `avoid`：不推荐写法
- `type`：类别（强度词、模糊量词、行话等）
- `why`：为什么不用
- `use`：替换写法
- `examples`：改写前后例句
- `profiles`：适用场景（见下）

词条按真实 AI 中文输出中的出现次数排定先后。

出处：[daimonia-ai/STC-Simplified-Technical-Chinese](https://github.com/daimonia-ai/STC-Simplified-Technical-Chinese) `dictionary/avoid.yaml`，CC BY 4.0。

## 使用规则

1. **场景过滤。** 只采用 `profiles` 为空或包含当前文本场景的条目。场景取值：
   - `for-document`：给人读的文档、报告、代码注释、提交说明
   - `for-web-dev`：界面文案、提示、报错
   - `for-instruction-writing`：写给 agent 的规则（系统提示词、AGENTS.md、skill）
2. **权重。** 本词表是 §12 的佐证补充，不是第二张主词表：单个词条出现不算痕迹；与 §12 词条或结构痕迹在同一段落成组出现时才动手。
3. **改法。** 替换写法照条目的 `use`，判断依据照 `why`，改写形态照 `examples`。改写时保留原文事实、数字和表示把握程度的词（同 §12 的词表纪律）。
4. **样例优先。** 用户给了写作样例，或文体本身要求某写法（如公文要求"应"）时，样例优先级高于本词表——与 SKILL.md「声腔」一节的优先级一致。
5. **不改动的内容。** 引文、专有名词、术语表中的固定叫法不动。
