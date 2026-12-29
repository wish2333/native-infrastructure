---
origin: original
---

# 跨平台文件管理与同步 SOP

面向 macOS、Windows、Windows on ARM 与 Linux 的通用文件管理、归档与同步规程。本文件是全端唯一通用事实源，配套排除表模板见 [`rclone-exclude.example.txt`](rclone-exclude.example.txt)。

## 1. 适用范围与人机分工

- 工具全称：**FreeFileSync**（目录同步 GUI，勿与显示器同步技术 FreeSync 混淆）与 **rclone**（命令行同步工具）。
- **人机解耦**：
  - 人类使用 FreeFileSync GUI 做大整理、目录重构、批量重命名后的左右视觉对照，固定使用 `Mirror` 或 `Update`。在移动硬盘插拔并伴随 Agent 介入的场景下，**不得**长期开启双向 `Two-way`。
  - Agent 使用 rclone CLI 执行规则化增量搬运与归档。
- **传输通道分级**：
  1. 同机本地盘、外接硬盘、操作系统原生挂载的稳定 SMB 共享：优先用 rclone 操作原生挂载路径，吞吐更稳，文件名编码问题更少。
  2. 无 SMB 共享，或需要跨主机、内网穿透传输：降级使用 rclone 的 SFTP 后端，或使用 `rsync` / `scp`。
  3. 仅在受限环境无法稳定挂载，或需要规避挂载名漂移时，才把 rclone 内置 SMB 后端作为显式备选。启用前必须先实测文件名编码与传输速率。

## 2. Agent 文件读取与上下文防崩溃红线（必守）

- **背景事实**：Agent 整理文件时，若直接用多模态文件读取工具打开加密、损坏或畸形的 PDF / 媒体文件，上游模型接口会返回 `400 INVALID_MEDIA`。坏媒体一旦进入会话历史，后续每轮请求都会重复携带，导致整个会话永久中毒，重试无法恢复；同时存在无意上传证件或隐私附件的风险。
- **默认只读元数据**：文件整理、归档、查重、移动与同步任务一律只读取元数据（路径、大小、mtime、哈希、`file` / MIME 类型），**不得**直接用多模态工具读取未知 PDF、图片、音视频或二进制文档。
- **确需判别内容的合规路径**：先用本地 CLI 或脚本探测文件大小以及是否加密或损坏，再通过纯文本提取工具抽取有限前导摘要（如前几百字）。遇到加密或损坏文件，立即标出路径并交由人类处理，**不得**把原始二进制文件注入模型上下文。
- **会话中毒止损**：一旦触发上游媒体类 400 崩溃，**不得**继续在当前会话盲目重试。应使用宿主回退（Rewind）回到读取坏文件之前，或直接新开会话，并在提示中显式要求跳过加密或损坏文件。

## 3. 四级风险分级与审批门禁

| 级别 | 典型操作 | 审批要求 |
|---|---|---|
| **L0 只读扫描** | 磁盘占用、目录树、元数据查重、挂载与健康诊断 | Agent 可直接执行 |
| **L1 变更预演** | `rclone copy --dry-run`、批量移动或整理预演清单 | Agent 可直接执行 |
| **L2 受控写入** | `rclone copy`（只增或覆盖，覆盖旧版进入 `--backup-dir`）、可逆整理（移入归档或废纸篓） | **必须**先向人类提交预演清单并获确认后执行 |
| **L3 高危破坏性操作** | `rclone sync`（会删除目标端多余文件）、`rclone move`、永久删除（如 `rm -rf`）、覆盖关键配置或系统改动 | 默认对 Agent 禁用，**必须**经人类逐项特批 |

- 严禁裸跑无 `--dry-run` 且无 `--backup-dir` 的 `sync` 或 `move`，L3 特批场景也不例外。

## 4. 挂载点与哨兵文件双校验规程

写盘或同步前**必须**完成以下两道检查，缺一不可：

1. **OS 挂载表校验**：确认目标路径本身位于外部挂载点，且所在文件系统设备号不同于系统根盘；同时动态解析真实挂载路径，防止残留空目录造成路径漂移。
   - 典型事故：macOS 下 `/Volumes/<share>` 残留同名本地目录，真实 SMB 共享被顶成 `/Volumes/<share>-1`；写死原路径会把数据灌进系统盘。
   - 跨平台核验命令对照表：

| 平台 | 核验命令 |
|---|---|
| macOS | `mount`、`df -P <path>`、`diskutil list` |
| Windows | `Get-PSDrive`、`net use`、`Get-Volume` |
| Linux | `findmnt -T <path>`、`df -T <path>` |

2. **逻辑卷哨兵校验**：在移动硬盘与 NAS 共享根目录放置只读标识文件，推荐 `.volume_id`（记录逻辑卷名），也可用 `.disk_ready`。执行前校验源与目标的哨兵文件均存在且卷名匹配，同时防止“未挂载”和“插错盘”。

## 5. 跨平台文件系统陷阱与统一参数基线

- **时间戳容差**：exFAT 修改时间精度为 2 秒，与 SMB、APFS、NTFS 混用时统一加 `--modify-window 2s`，避免未改动文件反复重传。
- **并发节流**：机械硬盘 + SMB 场景下把 `--transfers` 控制在 `4` 到 `8`。并发过高会导致寻道抖动、吞吐骤降。
- **大小写不敏感冲突防护**：macOS 默认 APFS、Windows NTFS 与多数 SMB 共享不区分大小写。合并目录前**必须**检测源与目标的同名异大小写冲突（如 `Resume` 与 `resume`）。遇冲突立刻暂停并上报人类，**不得**私自改名或强行 `mv`，以免造成目录嵌套。
- **`--backup-dir` 硬规则**：回收目录**必须**与目标处于同一存储卷，且路径**不得**位于目标目录子树内部（否则 rclone 报错拒绝）。目录名带时间戳，如 `_rclone_trash/<YYYYMMDD_HHMMSS>`。
- **统一排除表**：FreeFileSync 与 rclone 共用同口径排除规则，模板为 [`rclone-exclude.example.txt`](rclone-exclude.example.txt)，部署到本机配置，如 `~/.config/rclone/exclude.txt`。
- **macOS 专属禁区**：rclone 不完整保留 macOS 扩展属性（Finder 标签、部分 `.app` 元数据）。常规文档、照片、音视频与代码适用，但 macOS 应用包（`.app`）、Photos 资料库、Final Cut 资料库等**不得**交由 rclone 同步。
- **两段式预演 + 受控 `copy` 参考命令**：

```bash
# 第一段：L1 只读预演，产出 JSON 日志供核对
rclone copy \
  "<src-mount>/<src-dir>" \
  "<dst-mount>/<dst-dir>" \
  --exclude-from "<exclude-file>" \
  --modify-window 2s \
  --transfers 4 \
  --backup-dir "<dst-mount>/_rclone_trash/<YYYYMMDD_HHMMSS>" \
  --dry-run \
  --use-json-log

# 第二段：L2 获人类确认后去掉 --dry-run 执行受控 copy
rclone copy \
  "<src-mount>/<src-dir>" \
  "<dst-mount>/<dst-dir>" \
  --exclude-from "<exclude-file>" \
  --modify-window 2s \
  --transfers 4 \
  --backup-dir "<dst-mount>/_rclone_trash/<YYYYMMDD_HHMMSS>" \
  --use-json-log
```

## 6. 变更前预演汇报模板

任何 L2 / L3 操作执行前，必须向人类汇报以下固定字段：

- 源真实挂载路径（及 OS 挂载表 + 哨兵文件校验结果）
- 目标真实挂载路径（及 OS 挂载表 + 哨兵文件校验结果）
- 操作级别与命令摘要
- 预计新增 / 覆盖 / 跳过文件数与估算体积
- `--backup-dir` 回收路径
- 检测到的冲突项（含大小写冲突、加密或损坏跳过项）

## 7. 跨主机 Bot 接入约定（单一事实源）

- 本文件作为 macOS、Windows、Linux 各端文件管理 Bot 的唯一通用规程，**不得**把正文整段抄进各 Bot Home。
- 每个主机 Bot 只需在 `SOUL.md` 与慢变定位卡 `memory/<host>-overview.md`（≤ 50 行 / 2.5 KB）中挂指向本 SOP 的链接。
- 各 Bot Home 内仅记录本机私有拓扑：实际工具路径、排除表落点、逻辑卷名与受保护目录。
