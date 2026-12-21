---
origin: reference
---

# 外部技能清单（纯意图）

本仓库**不**存放第三方技能源码，也不复制动态锁状态。已安装的版本、commit 与目录 hash 由各自的管理工具维护：

- `npx-skills` 集合：宿主 `${HOME}/.agents/.skill-lock.json`
- Git 克隆集合：`git -C "${EXTERNAL_REPOS_DIR}/<id>" rev-parse HEAD`
- CLI 托管技能：各自工具的更新器或版本输出

本机克隆路径在 `<ai_home>/.local/machine.yaml` 的 `external_repos_dir` 中配置，不写进本文件。

## 在用上游集合

### open-pstack（`cursor/plugins` `pstack` 镜像）

- **仓库**：<https://github.com/gannonh/open-pstack>
- **安装**：克隆到 `${EXTERNAL_REPOS_DIR}/open-pstack`，然后运行 `python3 skills/external/install.py --check`（核对无误后再 `--apply`）。
- **范围**：`plugins/pstack/skills/` 下的技能（含 `principle-*` 条目），角色 `dev`。
- **跳过**：`babysit`、`fix-ci`、`fix-merge-conflicts`、`get-pr-comments`、`make-pr-easy-to-review`（GitHub PR 专属，纯本地 git 流程不用）。
- **说明**：`arena`、`interrogate` 等技能默认调用外部模型；未配置时回退宿主原生 subagent。

### yutto（`bilibili-video-download`）

- **仓库**：<https://github.com/yutto-dev/yutto>
- **技能路径**：`skills/bilibili-video-download/SKILL.md`
- **角色**：`life`（生活场景；只限定使用场景，不限定 harness，装配到全部产品目录）。
- **安装**：
  ```bash
  npx skills add https://github.com/yutto-dev/yutto --skill bilibili-video-download -g -y
  ```
- **运行依赖**：`uvx yutto`（或本地 `yutto` CLI）和 `ffmpeg`。

### darwin-skill

- **仓库**：<https://github.com/alchaincyf/darwin-skill>
- **用途**：基于评分表、盲评 subagent 与 git keep/revert 机制的技能优化工具。
- **安装**：
  ```bash
  npx skills add alchaincyf/darwin-skill -g -y
  ```
- **说明**：可选截图脚本依赖 Playwright；盲评依赖宿主 subagent 能力。

### vercel-labs（`find-skills`）

- **仓库**：<https://github.com/vercel-labs/skills.git>

### nextlevelbuilder（`ui-ux-pro-max`）

- **仓库**：<https://github.com/nextlevelbuilder/ui-ux-pro-max-skill.git>

### humanlayer（`show-me`）

- **仓库**：<https://github.com/humanlayer/skills.git>
- **技能路径**：`plugins/show-me/skills/show-me/SKILL.md`
- **安装**：
  ```bash
  npx skills add humanlayer/skills@show-me -g
  ```
- **说明**：设置了 `disable-model-invocation: true`，仅在支持斜杠命令的宿主中手动触发。

### khazix-skills（`neat-freak`、`hv-analysis`、`khazix-writer`）

- **仓库**：<https://github.com/KKKKhazix/khazix-skills>
- **角色**：`neat-freak`、`khazix-writer` 为 `any`；`hv-analysis` 为 `life`（生活场景，不限定 harness）。
- **安装**：
  ```bash
  npx skills add KKKKhazix/khazix-skills -g -y -s neat-freak hv-analysis khazix-writer
  ```
- **说明**：`hv-analysis` 的 PDF 导出依赖 WeasyPrint 与系统 Pango。

### stageshow & impeccable

- `stageshow`：<https://github.com/benjitaylor/skills>（MIT；UI 演示与动效样片）
- `impeccable`：<https://github.com/pbakaus/impeccable>（Apache-2.0；设计评审与确定性检查）

### 标准 Office / 文档技能

- `docx`、`pdf`、`pptx`、`xlsx`（Anthropic 专有条款）
- `frontend-design`（Apache-2.0）
- `find-docs`（Context7 CLI）

## 已归档 / 暂停

- **Matt Pocock 技能组**：<https://github.com/mattpocock/skills> — 已暂停，由 `open-pstack` 替代。

### STC（已从 `skills/core/` 移出）

- **仓库**：<https://github.com/daimonia-ai/STC-Simplified-Technical-Chinese>
- **状态**：已从公开 `skills/core/` 移出，仅作外部参考保留。

## 参考资料（不作为技能安装）

- `industry-resume-toolkit`：<https://github.com/shangsitongshizaitiantang/industry-resume-toolkit>（CC BY-NC-ND 4.0）
- ASD-STE100 简化技术英语：<https://www.asd-ste100.org/>
