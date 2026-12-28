# Decision card: feat/bettingpros-cloud-run-job

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved, pushed to or merged on the audited branch. Main checked at 6f90a2cc (Dec 27, 2026).

## Evidence differs from the audit's recommendation (read this first)

The audit says "archive the tip as a tag, then delete." The evidence says a tag is not needed:

1. The only real new code on this branch, the BettingPros backfill Cloud Run Job (last commit 0964e794), is already on main as commit 30fa9020 (same day, Jun 29, 2026). The four files that commit touches (`mlb_core/odds/bettingpros.py`, `mlb/runners/backfill_bettingpros.py`, `deploy/setup_backfill_bettingpros.sh`, `scripts/bettingpros_api.py`) have byte-identical blobs at 30fa9020 and at this tip. Main has since moved on from them (main's `mlb_core/odds/bettingpros.py` is 567 lines vs 433 here).
2. The other 9 commits (including the 146k-line data dump) are an earlier stack of NRFI analysis work, and 7 of them are also ancestors of the branch `analysis/nrfi-historical-odds`. They are not on main. Nothing reachable from this tip is unique except the one job commit that is already on main and some data files that live in the history of the other branch.
3. A June 29, 2026 handoff in the repo, `handoffs/handoff_2026-06-29_bettingpros_api.md` (on main), already says this branch was ABANDONED: "accidentally based on the NRFI analysis branch; would have polluted `main`. Ignore/delete." The audit did not cite it.

## What it is, in plain language

A June 29, 2026 branch that was meant to carry the BettingPros backfill job but was accidentally cut from the NRFI analysis branch, so it carries the NRFI analysis work and a pile of scraped data files too. The job part was re-landed on main cleanly the same morning. The decision: keep a bookmark, or just delete it. My recommendation is delete without a tag (details below). Luc's call.

## Facts

- Tip: 0964e794e89b50f4309f7ec1b6f57cccdfaeceea, Jun 29, 2026 09:52 CDT, author lmaynor.
- Commits ahead of origin/main: 10. Behind: 1405.
- Merge-base with main: 4fd28da4, Jun 28, 2026 23:17 CDT.
- Pull request: none (`gh pr list --head` returns nothing, state all).
- Diff against merge-base: 59 files, +148,403 / -24 lines.

## What the 148k added lines actually are (read from the diff)

Almost all of the volume is one commit, ece14a3d ("wip(analysis): backtest reads yrfi from preds; add --features flag"): 45 files, +145,981 lines. Per-commit stat read with `git show --stat`.

| Group | Files | Added lines | What it is |
|---|---:|---:|---|
| `data/bettingpros/*.csv` | 29 | 19,217 | Scraped BettingPros odds by market (hits, HR, steals, moneyline, inning markets), 2024 onward. Eight of them hold just a header line (1 line) |
| `data/bettingpros_hr_odds.csv` | 1 | 45,289 (+5 changed) | A rewritten HR odds scrape, 7.9 MB. Existed at the merge-base, absent on main now |
| Files under a literal Windows path `C:\Users\lmayn\Downloads\Baseball_Data/AuxData/` | 11 | 61,743 | Swing-take and team-schedule CSVs committed with a Windows path in the filename (a local username and folder leak in the filename) |
| `nrfi_preds.csv`, `nrfi_preds_holdout.csv`, `yrfi_master_2026.csv` | 3 | 19,732 | Generated NRFI prediction and label files |
| NRFI analysis code | 5 py + 1 test | about 1.2k | `mlb/analysis/nrfi_market.py`, `gen_nrfi_preds.py`, `extract_2026_nrfi_odds.py`, `validate_skip_band.py`, edge-bucket gating in `mlb/runners/monitor_performance.py`, `tests/test_monitor_edge_buckets.py` |
| Handoffs/roadmap | 2 md | 434 | NRFI misdiagnosis handoff, cross-system odds and ROI roadmap |
| BettingPros job (final commit 0964e794) | 4 | 760 | `mlb_core/odds/bettingpros.py` (433), `mlb/runners/backfill_bettingpros.py` (114), `deploy/setup_backfill_bettingpros.sh` (68), `scripts/bettingpros_api.py` (145, edited) |
| other | 1 | 0 | an empty file named `unused` |

Blob bytes: the 59 added blobs total about 16.5 MB uncompressed.

## Is any of it already on main?

- The job (4 files, 760 lines): yes, as 30fa9020, byte-identical blobs at that commit. Main has since evolved them (per-line O/U fix d21f48c6, market-name resolution 9364743a, store readers c85e16d5, multi-sport probe 3c6e0a2d). The branch's version is the older of the two; archiving it would preserve an obsolete version.
- The BettingPros data CSVs, NRFI prediction CSVs and AuxData files: no (absent on main); also not wanted there, see below.
- The NRFI analysis code and edge-bucket gating (`nrfi_market.py`, `validate_skip_band.py`, monitor change, handoffs): not on main, but present on `analysis/nrfi-historical-odds`. I compared the tip's files against that branch's tip and main's: the only files not matched by either are the data CSVs (the data is in that branch's history, not its tree), `mlb/analysis/__init__.py` and `mlb_core/odds/bettingpros.py` (older variants), and the empty `unused` file. Note that `mlb/analysis/nrfi_market.py` is named in main's CONTEXT.md directory listing but the file is not on main; I did not chase that.
- The handoff on main says the other branch was cleaned (commit 9593c23, data untracked and gitignored). I did not verify that commit's hash separately.

## Registry link

`beezy-docs/WORKSTREAMS.md` does not mention this branch or the BettingPros backfill job (grep for "bettingpros" and the branch name: no hit). The only repo record is `handoffs/handoff_2026-06-29_bettingpros_api.md` (ABANDONED, delete). Related job name `mlb-backfill-bettingpros` appears in `CONTEXT.md` (job inventory) and `handoffs/handoff_2026-06-29_parlay_primary_migration.md`. No workstream ID exists for this; I am not inventing one.

## Money-adjacent?

Low. Verified: the job scrapes BettingPros' web API with a public key and writes CSVs to GCS; it has no ParlayAPI or paid-credit call (grep of the four code files shows only the BettingPros `x-api-key` header). It places no orders. Running the job would spend Cloud Run compute only (12 h task timeout, 1 Gi), and the job already lives on main. Unproven: whether the GCP job `mlb-backfill-bettingpros` currently exists or is scheduled; I did not call gcloud.

## Risk of archiving as a tag

- Size: a tag adds almost nothing to the repo. Of the objects reachable from this tip, only 12 are not already reachable from main or from `analysis/nrfi-historical-odds`: 1 commit, 7 trees, 4 blobs, 33 KB total. The 16.5 MB of data blobs is already in the object store through ece14a3d, which is an ancestor of the analysis branch. So a tag does not bloat the repo; deleting the branch will not shrink it either, until the analysis branch's history also goes.
- Data leakage: the CSVs are public BettingPros odds (player names, prop lines, book prices) and public schedule/swing data, no personal data. The one privacy item is the filename path `C:\Users\lmayn\Downloads\Baseball_Data/...`, which discloses a local Windows username. It is already in the repo's history on the other branch.
- Secret-looking string: one hit. `mlb_core/odds/bettingpros.py` line 42 has a hard-coded 40-character `x-api-key` value. The code comment calls it the public web key embedded in BettingPros' frontend, and main's version of the same file (and `scripts/bettingpros_hr_api.py`) carries the same constant, now overridable with `BP_API_KEY`. So it is not a new exposure, and I did not repeat the value here. I could not independently confirm the key is public beyond the comment and the handoff's description ("the embedded web key"); labelled unproven. No cloud keys, private-key headers, `sk_live_` or token patterns in added lines.
- Scraping terms: CLAUDE.md requires a recorded ToS check for new scraped sources. `CONTEXT.md` line 4472 says of a BettingPros-related source "No ToS / licensing review was done". The scrape itself is already on main; this branch adds no new source.

## The audit's recommendation and whether evidence supports it

Audit: "Archive the tip as a tag, then delete. The June BettingPros backfill job; BettingPros history now arrives by other routes." The description of the content is right (job on a stack of unmerged analysis ancestors). The tag part is not supported: the job is on main, the analysis commits are held by another branch, and the repo's own handoff already marked it abandoned. The audit's "BettingPros history now arrives by other routes" is consistent with main (`deploy/setup_bettingpros_history.sh`, `setup_bettingpros_library.sh`, `ev/bettingpros_live.py`), which I saw by file name only.

## My recommendation: abandon (delete, no tag)

Delete it. A tag would preserve an older duplicate of code already on main. One condition: the NRFI analysis commits survive only as long as `analysis/nrfi-historical-odds` (or a tag of it) exists. Decide that branch first; if Luc deletes that one without a tag, these commits (and the NRFI edge-bucket gating work) are gone, and this branch is then their only other holder. If Luc wants belt and braces, the safe order is tag `analysis/nrfi-historical-odds` (its card is separate), then delete this branch.

## One-line action for Luc

Delete remote branch `feat/bettingpros-cloud-run-job` (no tag), after deciding `analysis/nrfi-historical-odds`.

## Not checked

- Whether the GCP job `mlb-backfill-bettingpros` exists, has run, or has a scheduler (no gcloud call).
- Whether the API key constant is genuinely a public site key (taken from code comments and the handoff).
- The content quality of the NRFI analysis code and the monitor edge-bucket change (read the file list and stats only, not for correctness); I did not test whether it applies cleanly on today's main (1405 commits behind; `monitor_performance.py` has since changed).
- The 9593c23 cleanup commit the handoff cites; the contents of `analysis/nrfi-historical-odds` beyond the file-level blob comparison above.
- Local-only same-named branches or worktrees on this machine; the GitHub UI "branches" page; branch protection.
- A line-by-line read of the 146k CSV lines (I read headers and first rows of two files and counted lines).
