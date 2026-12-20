---
origin: original
---

# 架构概览

本工作台同时承担两个角色：**本机真实运行的工作根目录**，以及**可移植、对外公开的开源仓库**。

1. **公开与私有边界**：
   - `.gitignore` 采用纯白名单模式（`/*` 后逐项放行公开目录）。
   - 所有私有数据、本机路径、历史会话、外部仓库克隆与设备覆盖配置统一默认收口在 `<ai_home>/.local/`（或用户通过 `machine.yaml` 指定的仓库外路径）。
   - `scripts/setup_check.py` 校验私有路径未误入公开跟踪目录；`scripts/check_public_boundary.py` 结合本机 `deny-patterns.txt` 拦截敏感标识泄漏。
2. **双层技能登记与防漂移**：
   - `skills/registry.public.json` 存公开层登记；本机 `registry.local.json` 存 `local_only` 与 `overrides`，由 `scripts/registry.py` 运行时合并装配。
   - `skills/external/` 只存上游意图，动态版本/hash 归各自宿主工具与 `.skill-lock.json` 所有。
3. **单一事实源与自动化门禁**：
   - `scripts/check_skills.py --check-counts` 同时校验 `skills/core/` 可移植性、公开登记计数一致、`catalog.json` 无动态字段、外部文档无过期表述，以及全部公开文档零僵尸脚本路径。
   - 跨平台 Python 3 脚本放在 `scripts/` 下，并通过 `sops/` 文档直接调用。
