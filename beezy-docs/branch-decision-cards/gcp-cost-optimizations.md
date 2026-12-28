# Decision card: gcp-cost-optimizations

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved, pushed to or merged on the audited branch. Main checked at 6f90a2cc (Dec 27, 2026).

## Notes that add to the audit

The audit's "abandon" is supported, with a stronger reason than it gave. All three changes were either re-landed on main by a later commit (two of them) or rejected on purpose (one), and one of the three would have been harmful if merged. Details below. PR #1 for this branch was closed unmerged on the same day (Jun 24, 2026) that main's replacement commit landed.

## What it is, in plain language

A June 1, 2026 attempt to cut Google Cloud cost with three small edits: stop a 300 MB package (NCCL) from bloating the Docker image, remove the `pybaseball` library, and load fewer columns in the BATTER_HITS feature builder so its Cloud Run job could be downsized. Its pull request (#1) was closed without merging. Decision: drop it or keep a bookmark. Drop it: the useful parts are on main and the third part was deliberately not taken.

## Facts

- Tip: 167cb88521ad5326af5262f0ecdac6efbb18a3bf, Jun 1, 2026 23:50 CDT, author lmaynor (commit message trailer: Claude Sonnet 4.6).
- Commits ahead of origin/main: 1. Behind: 1555.
- Merge-base: 34084277, Jun 2, 2026 04:32 UTC.
- Pull request: #1 "perf: GCP cost optimizations (nccl layer, pybaseball, BATTER_HITS usecols)", state CLOSED, closed Jun 24, 2026 20:34 UTC, mergedAt null (`gh pr view 1`).

## What it holds (diff read), and what is on main

3 files, +28 / -14:

| Change | On main? |
|---|---|
| `Dockerfile`: run `pip uninstall nvidia-nccl-cu12` in the same RUN step as the requirements install, so the 300 MB layer is never committed | Yes, same idea. Main's Dockerfile (lines 24-29) uninstalls nccl in the same RUN as `pip install -r requirements.txt`, and line 87 uses `pip install -e . --no-deps` so it is not re-pulled. Landed by c65e790f (Jun 24, 2026, "batter_hits usecols (fix 2Gi OOM) + slim nccl out of image layer"). Main's Dockerfile has also been rewritten since (pinned base image digest, `mlb/` layout) |
| `requirements.txt`: remove `pybaseball` | No, on purpose. Main still has `pybaseball==2.2.7` (line 15). It is a live runtime dependency: `mlb_core/data/auxiliary_features.py` imports it for B-Ref pitching and catcher pop-time fetches (grep of main). The Aug 16, 2026 audit (`docs/audits/2026-08-16_cloud_efficiency_and_profitability_review.md`, item B2.6) flagged exactly this: "`pybaseball` is NOT dead weight". Merging this branch's removal would have broken those fetches at runtime |
| `runners/build_batter_hits_features.py`: `_STATCAST_COLS` usecols filter (about 18 of 80 columns) | Yes. Main's `mlb/runners/build_batter_hits_features.py` has `_STATCAST_COLS` (line 81) and `usecols=lambda c: c in _STATCAST_COLS` (line 106), same commit c65e790f. Main's comment says a full-width load OOMs a 2Gi job |

The branch also contains a cosmetic hunk in `Dockerfile` (trailing whitespace on four COPY lines) and targets old top-level paths (`runners/`, `BATTER_HITS_System/`, `HR_Pro/`, ...) that no longer exist on main, so the diff does not apply to today's tree.

Byte-compare note: the pre-computed audit table counts 0 identical / 2 changed / 1 absent files on main, which is consistent with the above (files edited or moved since).

## Registry link

No hit for "gcp-cost-optimizations" in `beezy-docs/WORKSTREAMS.md`, `docs/`, `handoffs/` or `CONTEXT.md`. Related records: `docs/audits/2026-08-16_cloud_efficiency_and_profitability_review.md` (B2.6 pybaseball finding); `CONTEXT.md` line 1394 ("Orphaned Cloud Run Jobs: `mlb-build-batter-hits-features` and `mlb-build-game-features`"), which suggests the job the branch wanted to downsize is orphaned. Memory index notes a "GCP cost review 2026-09-01" with all fixes deployed; I did not open that note. No workstream ID; none invented.

## Money-adjacent?

Cost-adjacent only, not trading-adjacent. Verified from the diff: it edits a Dockerfile, requirements and a feature builder; no order, credits or API spend code. Its subject is cloud spend (image size, job sizing), and the part that mattered is already on main. Unproven: whether the BATTER_HITS Cloud Run job was in fact downsized in GCP (the commit message mentions 4 CPU / 8 Gi to 2 CPU / 4 Gi); I did not call gcloud.

## Risk of archiving as a tag

- Size: 3 files, about 2 KB of diff; negligible.
- Data files: none.
- Secret-looking strings: none in added lines (pattern scan for cloud keys, private-key headers, `sk_live_`, Slack/GitHub tokens, quoted key/secret/token assignments).
- Hazard of keeping it as a live branch: someone merges it and silently drops `pybaseball`. That is the reason to delete rather than leave it around.

## The audit's recommendation and whether evidence supports it

Audit: "Abandon. A June cost commit; the infrastructure it tuned has changed repeatedly since." Supported, and the evidence is stronger than the audit's reason: two of three changes are on main (c65e790f) and the third was rejected for cause.

## My recommendation: abandon (delete, no tag)

Nothing unique remains. PR #1 is closed and the replacement landed Jun 24, 2026.

## One-line action for Luc

Delete remote branch `gcp-cost-optimizations` (no tag).

## Not checked

- Whether the BATTER_HITS job was actually resized in GCP, or whether the job still exists (CONTEXT.md line 1394 calls it orphaned; not verified live).
- Whether `pybaseball` is still imported on main's live paths today; I confirmed imports exist in `mlb_core/data/auxiliary_features.py` as of main at 6f90a2cc and relied on the Aug 2026 audit for the runtime-dependency claim.
- Commit c65e790f's full diff against this branch (compared outcome on main, not line by line).
- The Sep 1, 2026 GCP cost review memory note.
- Any local worktree or same-named local branch on this machine.
