---
origin: original
date: 2026-12-19
topic: repository-design
---

# Why We Rejected a Separate "Display Cabinet" Public Repo

## The Claim

A common recommendation for sharing an AI workspace is to keep your messy local folder untouched and maintain a separate `public/` subfolder (or second repo) where you periodically copy sanitized files for GitHub.

## How We Tested It

When designing the transition from an organically grown local workspace to an open-source, multi-device main repository, we mapped out both options:

- **Option A (Display cabinet)**: A standalone subfolder repo purely for uploading sanitized copies.
- **Option B (Single live root)**: Initializing the actual working directory as the public Git root, using an **allowlist-only `.gitignore`** so private data mounts, local caches, and nested repos never enter Git history—nor appear by name inside `.gitignore`.

## What Actually Happened

Option A immediately created split-brain friction: daily work happens in one directory layout, while public commits happen in a secondary "export copy." Rules, skills, and SOPs inevitably drift out of sync, and the public repo stops reflecting what actually runs.

Option B solved the drift while preserving safety when paired with two guardrails:
1. A local-only private registry overlay (`registry.local.json`) merged by the same `scripts/registry.py` tool that manages public entries—so local customizations remain explicitly registered rather than becoming shadow symlinks.
2. An automated pre-commit gate (`scripts/check_public_boundary.py`) reading private deny patterns from an ignored local file.

## My Call

**Reject** the separate showcase copy. Make the repo you publish the repo you actually live in, and enforce privacy through allowlist tracking + automated boundary checks.
