---
origin: reference
---

# External Skills Catalog

This repository does **not** vendor third-party skill source files or duplicate dynamic lock state. Installed versions, commits, and folder hashes are owned by the host tools that manage them:

- `npx-skills` collections: host `~/.agents/.skill-lock.json`
- Git-cloned collections: `git -C "${EXTERNAL_REPOS_DIR}/<id>" rev-parse HEAD`
- CLI-managed skills: each tool's own updater / version output

Device-specific clone paths live in your local `machine.yaml` (`external_repos_dir`), never here.

## Active Upstream Collections

### open-pstack (`cursor/plugins` `pstack` mirror)

- **Repository**: <https://github.com/gannonh/open-pstack>
- **Install**: Clone into `${EXTERNAL_REPOS_DIR}/open-pstack`, then run `python3 skills/external/install.py --check` (and `--apply` after review).
- **Scope**: Skills under `plugins/pstack/skills/` (including `principle-*` entries), role `dev`.
- **Skipped**: `babysit`, `fix-ci`, `fix-merge-conflicts`, `get-pr-comments`, `make-pr-easy-to-review` (GitHub PR-specific; not used in git-only local release flows).
- **Note**: Skills such as `arena` and `interrogate` default to external model runners; when unconfigured, fall back to the host agent's native subagents.

### yutto (`bilibili-video-download`)

- **Repository**: <https://github.com/yutto-dev/yutto>
- **Skill path**: `skills/bilibili-video-download/SKILL.md`
- **Install**:
  ```bash
  npx skills add https://github.com/yutto-dev/yutto --skill bilibili-video-download -g -y
  ```
- **Runtime dependency**: `uvx yutto` (or local `yutto` CLI) and `ffmpeg`.

### darwin-skill

- **Repository**: <https://github.com/alchaincyf/darwin-skill>
- **Purpose**: Autonomous skill optimization with rubric-based evaluation, blind subagent judging, and git keep/revert ratchet.
- **Install**:
  ```bash
  npx skills add alchaincyf/darwin-skill -g -y
  ```
- **Runtime note**: Optional screenshot script requires Playwright; uses host subagent API for blind judges.

### vercel-labs (`find-skills`)

- **Repository**: <https://github.com/vercel-labs/skills.git>

### nextlevelbuilder (`ui-ux-pro-max`)

- **Repository**: <https://github.com/nextlevelbuilder/ui-ux-pro-max-skill.git>

### humanlayer (`show-me`)

- **Repository**: <https://github.com/humanlayer/skills.git>
- **Skill path**: `plugins/show-me/skills/show-me/SKILL.md`
- **Install**:
  ```bash
  npx skills add humanlayer/skills@show-me -g
  ```
- **Note**: Uses `disable-model-invocation: true` (slash-command triggered in hosts that honor that field).

### khazix-skills (`neat-freak`, `hv-analysis`, `khazix-writer`)

- **Repository**: <https://github.com/KKKKhazix/khazix-skills>
- **Install**:
  ```bash
  npx skills add KKKKhazix/khazix-skills -g -y -s neat-freak hv-analysis khazix-writer
  ```
- **Runtime note**: `hv-analysis` PDF export uses WeasyPrint + system Pango.

### stageshow & impeccable

- `stageshow`: <https://github.com/benjitaylor/skills> (MIT; UI mockups & motion demos)
- `impeccable`: <https://github.com/pbakaus/impeccable> (Apache-2.0; design review & deterministic checks)

### Standard Office / Docs Skills (Inferred Upstream)

- `docx`, `pdf`, `pptx`, `xlsx` (Anthropic proprietary terms)
- `frontend-design` (Apache-2.0)
- `find-docs` (Context7 CLI)

## Archived / Suspended

- **Matt Pocock skills**: <https://github.com/mattpocock/skills> — suspended and replaced by `open-pstack`.

### STC (Pruned from `skills/core/`)

- **Repository**: <https://github.com/daimonia-ai/STC-Simplified-Technical-Chinese>
- **Status**: Pruned from `skills/core/`; no longer promoted as a core public practice. Keep as external reference only.

## Reference Material (Not Installed as Skills)

- `industry-resume-toolkit`: <https://github.com/shangsitongshizaitiantang/industry-resume-toolkit> (CC BY-NC-ND 4.0)
- ASD-STE100 Simplified Technical English: <https://www.asd-ste100.org/>
