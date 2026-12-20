---
origin: original
status: completed
decision: adapt
date: 2026-12-19
upstream: "https://github.com/grapeot/ai_session_export"
---

# Experiment: Cross-Agent Session Archive with Lexical-First Retrieval

## Hypothesis

One private, incrementally exported Markdown archive searched lexically first (with semantic fallback only when needed) finds a past session faster and more uniformly than searching each tool's native store. Upstream: `grapeot/ai_session_export` (`cb7443a`), the lexical-first workflow in `grapeot/context-infrastructure` (`74511fb`, `rules/skills/ai_session_search_archive.md`), and `grapeot/semantic-search-skill` (`a3a6f64`) as the optional vector layer.

## Setup (A vs. B)

- **A (Baseline)**: each installed tool's own session store and history UI. Formats differ; plain-text JSONL can be grepped, compressed JSONL requires decompression (`zstd`), and none exposes one metadata shape.
- **B (Candidate)**: export every installed source into one private Markdown tree with YAML frontmatter, search that tree lexically first, and keep semantic search optional.
- **Task set**: (1) first full export of installed sources; (2) immediate incremental re-run; (3) known-item lookups (title-derived and body-derived tokens) across the archive; (4) native-store lookup spot-check on title-derived queries; (5) semantic-cache sanity run (offline unit tests plus a synthetic benchmark).
- **Metrics**: export time and relative storage, incremental behaviour, lookup hit rate and latency, source coverage, and privacy/operational limits. Exact per-machine session inventories, directory paths, and build numbers are redacted from this public record.

## Results

| Task | A (Baseline) | B (Candidate) | Notes |
|---|---|---|---|
| Coverage of exporter-supported sources (first pass) | Multiple tools with distinct store formats | All 5 active upstream-supported sources exported (Hermes and subagent children excluded in this pass) | Missing/empty optional stores produced 0 rows. |
| First full export | n/a | Seconds total; archive size < 1% of raw native stores | Tool calls and tool results are dropped, leaving prose only. |
| Incremental re-run | n/a | Unchanged sources exported 0; only active live sessions rewritten in place | Stable file count; small state file kept separate from upstream. |
| Known-item lookup | Works per store with uneven latency and format friction (compressed stores require external filters; some native title searches miss) | 100% of sampled target session files returned in single-digit ms median latency | `rg -l` orders by path, not relevance, so first-place rate is not a quality metric. Self-drawn queries confirm the lookup path works; they do not measure recall. |
| Semantic fallback | Not configured | Not run against the archive (no embedding provider configured) | Offline unit tests pass except credential-gated tests. Synthetic benchmark (200 files, 1,000 chunks) runs in milliseconds as a cache sanity check only. |

## Trade-offs & Failure Boundaries

- **Coverage is text-only.** Adapters keep user and assistant prose and drop tool calls, tool results, reasoning, and system reminders. An error seen only in command output cannot be found.
- **A failed all-source run.** `--source all` aborts with `FileNotFoundError` if any optional store is missing, so per-source invocations are required. `scanned` counts files/versions, not unique sessions; `exported` is the usable count.
- **Prerequisite gap.** Relying solely on `rg` on `PATH` fails in minimal shells where `rg` is absent; `scripts/session-archive/search_archive.py` therefore falls back to pure Python regex scanning.
- **Privacy.** Exported files carry session titles, full message text, and absolute `project_directory` values. The archive and state file must live only in ignored private storage and be deleted after ad-hoc tests.
- **Scale.** At small-to-medium archive sizes, lexical search is fast; latency and duplicate-hit counts will grow with volume, and relevance ordering remains manual.
- **Not measured:** cross-tool recall against a gold set, long-run incremental drift, semantic retrieval quality, and storage growth over months.

## Decision

- [ ] `adopt` — Integrate directly into the public main repo.
- [x] `adapt` — Adopt the private incremental archive plus lexical-first lookup as an optional SOP; do not vendor the exporter; keep the semantic layer deferred until archive volume and a configured embedding provider justify it.
- [ ] `reject` — Do not adopt; keep this record as evidence.

## Follow-up

- Added `sops/session-archive.md` with the portable workflow, privacy boundary, and failure limits.
- Keep exporter and cache outside tracked paths.
- Revisit semantic fallback when archive volume grows or lexical lookup repeatedly misses named-entity queries.

### Coverage completion (2026-12-19, same day)

The initial pass missed two local-coverage gaps: Hermes had no upstream adapter, and upstream filters skipped subagent children. Companion scripts in `scripts/session-archive/` (`extra_export.py`) cover both without vendoring upstream code.

| Source | Coverage behavior | What differs |
|---|---|---|
| Hermes | Exported via read-only `state.db` display projection | Zero-message metadata rows excluded; active or compaction-archived display rows kept (user/assistant prose only). |
| DeepSeek Harness | Primary sessions + `origin=subagent` children | Empty primary directories with no text skipped. |
| Grok | Primary sessions + subagent children | Primary sessions without user text skipped. |
| Claude Code | Primary transcripts + `subagents/*.jsonl` sidechains | Upstream skips sidechains; companion exporter adds them with parent link. |
| Codex | Rollout export | Unchanged. |
| Antigravity | Local conversation store | Stored under its own local app directory (not the `gemini` source). |
| Cursor / Cursor CLI / Gemini CLI / OpenCode | No active store on the test machine | Nothing exported through those adapters. |

- After completion, frontmatter/heading validation passed with zero mismatches and unique session IDs per source; the only excluded native records were those with zero user/assistant prose.
- Incremental refresh rewrites only growing live sessions (second pass creates 0 new files). State files stay separate from upstream's; output lives in ignored private storage.
- Gemini note: desktop and CLI stores were absent or held no local transcripts on the test machine. Account history is only available via official export flows (not wired into local scripts).
- Limit still holds: companion exporters keep user/assistant prose only, so tool output, reasoning, and system reminders remain unsearchable.
