---
origin: adapted
---

# Rule Promotion SOP (Propose, Approve, Apply)

Portable, human-gated loop for turning repeated session evidence into durable rules or skill edits. Adapted from the propose/apply split in `grapeot/context-infrastructure` `periodic_jobs/ai_heartbeat/` (`74511fb`) and the review gates in pstack `/reflect` and `/automate-me` (`37a77f7`).

## When to use

- A correction, preference, or workflow has shown up in more than one session and should change a durable rule or skill.
- Not for one-off preferences, and not for adopting an external practice: those go through `experiments/`.

## Stage 1 — Propose (no edits to protected files)

1. Gather the evidence from prior sessions. If an observation log exists, read it; otherwise look up the sessions in the private archive (see `sops/session-archive.md`).
2. Write each candidate to a private, untracked review file. One candidate carries:
   - a `- [ ] approve` checkbox and a short title;
   - the target file (full relative path);
   - the exact change: added text, or before/after lines for edit or delete;
   - the reason with its scope: when it applies and when it does not;
   - at least one source (observation date or session file);
   - the evidence count (how many sessions showed it).
3. Apply the promotion threshold: cross-project or clearly recurring, seen in at least two sessions, likely to hold in six months, and not already stated in the target.
4. Do not modify any protected rule file or the observation source in this stage. The propose run is allowed to write only the review file.
5. Snapshot the protected files before and after the proposing run and fail the run if any hash changed. Snapshot the observation source as well; prompt-only protection was not enough in the upstream script. Keep the tree under version control so an unauthorized edit can be restored:
   ```bash
   find <protected_dirs> -type f -print0 | sort -z | xargs -0 shasum -a 256 > before.sha256
   # run the proposing agent, then:
   find <protected_dirs> -type f -print0 | sort -z | xargs -0 shasum -a 256 > after.sha256
   diff before.sha256 after.sha256   # any output = fail the proposal run
   ```
6. Do not tie proposing to one host's server API. The candidate step is instructions plus files, so any agent host can run it manually or on its own schedule.

## Stage 2 — Human review

- Read every candidate together with its source evidence. Approve only what you would defend in six months; reject the weak ones in writing so they are not re-proposed.
- Tick `- [x] approve` on accepted candidates only. Allow editing the candidate's exact change during review; the edited text becomes the approved change.
- Set a weekly review budget and note review time; candidates that are vague about target or scope are rejected rather than repaired by the reviewer.

## Stage 3 — Apply (separate run)

1. Apply only approved candidates, exactly as written. Leave pending candidates untouched.
2. Move applied candidates to a processed section with the date; do not silently delete the original observations.
3. Verify the result mechanically: the diff (or hash comparison) must touch only the approved targets, with the approved content. Run the target's checks, then commit or open a PR naming the candidate titles.
4. If verification fails, revert the changes and return the candidate to review.

## Failure boundaries

- Hash snapshots detect unauthorised edits after the run; they do not prevent them. Keep a clean version-control state or backup before any proposing agent runs.
- The apply stage has no automatic approval check: the apply agent trusts the checkboxes in the review file. Verify its diff instead of its report.
- Automated accumulation adds noise and review time. Review adoption and noise after at least two weeks of real use before scheduling it unattended.
