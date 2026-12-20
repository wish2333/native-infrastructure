---
origin: original
---

# Knowledge Governance SOP

Portable workflow for keeping a local knowledge base searchable, clean, and safe to consume across projects without copying or mutating source-of-truth files.

## Stages

| Stage | Input | Output | Exit Criterion |
|---|---|---|---|
| **1. Inbox** | Quick notes, links, screenshots, transcripts | Raw inbox entry | Captured quickly without premature organizing |
| **2. Filter** | Inbox entry | Keep / drop decision | Evaluated against explicit inclusion criteria (not impulse hoarding) |
| **3. Structured Import** | Accepted entry or finished note | Filed note with minimal frontmatter | Includes `source`, `date`, `type`, `status`, and topic tags |
| **4. Index / Map** | Newly filed note | Updated topic index (MOC) | Reachable from its domain entry point, not orphaned |
| **5. Scrub** | Work-related or sensitive material | Redacted note | Secrets, credentials, and private identifiers removed before sharing or reuse |
| **6. Periodic Review** | Active knowledge base | Compact review note + pruned stale entries | Incremental summary appended; old history is not silently rewritten |

## Rules

- **Single source of truth**: keep one authoritative knowledge base. Downstream project or context workspaces link/read from it without renaming, moving, or rewriting source entries.
- **Approve bulk edits**: list affected files and wait for confirmation before renaming, moving, or deleting 5+ files in one batch.
- **Read-only archives**: treat cold archives as append-only / read-only; copy needed items out rather than editing in place.

## Failure Boundaries

- Sync conflicts on non-Git knowledge bases can silently rename or drop files; check for conflict copies after any batch edit.
- Saving everything without a filter criterion turns the knowledge base into a noisy second inbox rather than a trusted reference.
