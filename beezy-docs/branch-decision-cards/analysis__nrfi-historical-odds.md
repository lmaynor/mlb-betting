# Decision card: analysis/nrfi-historical-odds

Dec 27, 2026. Read-only audit. Nothing was deleted, tagged, moved or pushed to this branch. Context: beezy-docs/GITHUB-BRANCH-DECISION-CARDS-PREMISE-CHECK-2026-12-27.md and the audit row in beezy-docs/GITHUB-BRANCH-AUDIT-REST-2026-12-26.md (section DECISION).

## Contradiction with the audit, top line

The audit's recommendation (archive the tip as a tag, then delete) is directionally right, but two things it did not say change how the tag should be made:

1. **The tip tree is clean, but the branch history is not.** Commit ece14a3d added about 146k lines of BettingPros odds CSVs (data/bettingpros/*.csv, data/bettingpros_hr_odds.csv, nrfi_preds.csv) and 11 files under a literal Windows path (`C:\Users\lmayn\Downloads\Baseball_Data/AuxData/...`). Commit 9593c231 untracked them, but they stay in the history. A plain tag on the tip would keep about 16.5 MB (uncompressed, 55 blobs) of data in the repository's object store, and this repository is PUBLIC (verified with `gh repo view`).
2. **Main's own CONTEXT.md already describes two of this branch's files as if they exist** (nrfi_market.py, gen_nrfi_preds.py in the mlb/analysis list), but neither file is on main. So this is a documentation-vs-code gap on main, not just an old branch.

## Plain language

This branch is the June 2026 NRFI (no run in the first inning) research kit: a script to backtest the NRFI model against real historical prices, a script to pull 2026 NRFI prices out of the odds snapshot archive, a validator for a "skip the middle edge band" rule, a change to the daily performance monitor so it judges NRFI-style systems by edge-bucket ROI instead of overall AUC, and a handoff write-up claiming "+8.1% ROI over 879 out-of-sample bets". None of that code reached main. The decision: keep a permanent record of it (a tag) and delete the branch, or drop it.

My recommendation: **archive as tag, then delete, but make the tag from a clean squashed commit (same tree as the tip, one parent = the merge base), not from the tip itself.** That keeps the code and the write-up and drops the 16 MB of bulk data history. The repo already used that method for its Dec 26 archive tags (see CLEANUP doc line 618: tags created as Git Data API commits whose tree was verified identical).

## Facts

- Tip: bda047b053013a9245154b01c573fb5a14d6aa61, 2026-06-29 13:43 -05:00. Message: "merge: reconcile NRFI analysis with the BettingPros odds track".
- Commits ahead of origin/main: 11 (10 real commits plus the tip merge). Merge-base with main: e9c9924552ce, 2026-06-29 13:42 -05:00 (one minute before the tip; the branch is about 6 months behind main).
- PR: none (checked in the premise-check doc; I did not re-query).
- Diff against the merge base (git diff e9c9924 origin/analysis/nrfi-historical-odds): 10 files, +1665 / -20.

## What it holds, read from the diff

| File | Status | What it is |
|---|---|---|
| mlb/analysis/nrfi_market.py (574 lines) | new, absent on main | NRFI/YRFI toolkit: loads yrfi_master.csv, de-vigged market baseline, backtest vs real lines (ROI, CLV, edge-bucket win rate), model-vs-market calibration, attach realized outcomes. Reuses mlb_core.odds.utils. |
| mlb/analysis/gen_nrfi_preds.py (114) | new, absent | Scores model_features.csv with the production v18 ensemble, emits game_key,p_yrfi,yrfi,game_date. |
| mlb/analysis/extract_2026_nrfi_odds.py (182) | new, absent | Walks GCS Odds/sgo snapshots, emits NRFI prices in yrfi_master schema. Needs GCS (Cloud Shell). |
| mlb/analysis/validate_skip_band.py (131) | new, absent | Out-of-sample check of the "skip edge [5%,12%)" rule. |
| mlb/analysis/__init__.py | modified | Docstring only. |
| mlb/runners/diagnose_nrfi_drift.py | modified (+58) | Adds tail-AUC and bettable-slate metrics to the drift diagnostic. Main has a different version since. |
| mlb/runners/monitor_performance.py | modified (+110/-) | Behavior change: adds per-edge-bucket ROI to season stats, the Monday digest and the gate file; AUC alert now fires only together with negative ROI and n>=100 (was: AUC<0.50 alone); adds a "dead mid-edge band bleeding" alert. Main has since edited the same file (38+/6- vs the merge base), and main still carries the old AUC-alone alert (line 260), so this change is NOT on main. |
| tests/test_monitor_edge_buckets.py (72) | new, absent | Tests for the above. |
| handoffs/handoff_2026-06-29_nrfi_misdiagnosis.md (136) | new, absent | The write-up: v18 judged on tail ROI rather than global AUC. Claims +7.5% on 448 bets (2026) and +8.1% on 879 bets (holdout >= 2024-08-20), model Brier 0.240 vs market 0.248; the 5-10% edge band is the "leak"; skip band [5,12) validated. |
| handoffs/roadmap_2026-06-29_cross_system_odds_and_roi.md (298) | new, absent | Multi-session roadmap to generalize the method to all 10 systems. |

## Already on main?

- The seven new files above: **absent on main** at origin/main (blob comparison by path: no mlb/analysis/nrfi_market.py, gen_nrfi_preds.py, extract_2026_nrfi_odds.py, validate_skip_band.py, tests/test_monitor_edge_buckets.py, and neither handoff).
- Same functionality elsewhere on main? Partly. mlb/analysis/gen_preds.py and backtest_market.py (from the later analysis/gen-preds-backtest work) generalize the "score a system with production artifacts, join to odds_history, bucket ROI/CLV by edge" method. Main's handoff_2026-06-30_gen_preds_backtest_verdict.md lists "NRFI/F5 v18-ensemble support in gen_preds" as an optional follow-up, so NRFI itself was not covered by the generalized harness. yrfi_master.csv (the input data) is on main.
- Main's handoff_2026-06-29_bettingpros_api.md (line 126) records this branch as "cleaned (commit 9593c23)" and says to squash-merge it; handoff_2026-06-29_parlay_primary_migration.md carries an unchecked item "Squash-merge analysis/nrfi-historical-odds". Nobody did.

## Does the headline claim stand? Unproven.

The +8.1% ROI is against historical consensus prices from yrfi_master.csv, with no CLV reported in the handoff table. Main's June 30 verdict handoff found, for the other single-booster systems, that ROI against soft historical lines does not survive (CLV about 0, profit only in the 10%+ bucket) and named soft-line artifacts as the root cause. That verdict did not test NRFI, so it neither confirms nor refutes this branch's NRFI claim. I have not re-run anything. Treat the +8.1% as UNVALIDATED, per the repo's evidence rule (no edge claim without forward CLV and a stated sample).

## Registry link

- beezy-docs/WORKSTREAMS.md line 37: MLB row, "parked to February", re-admission pack Feb 1, 2027. MLB-01 (re-admission + pack 4 d6 pitcher outs), MLB-02 (returning-starter revisit), MLB-03 (game-line audit, Feb 15, 2027).
- No registry line names NRFI, this branch, or this branch's handoffs. The audit's phrase "preserves it for the re-admission pack" is the audit's inference; MLB-01 is about pitcher outs. I did not invent a link: if Luc wants NRFI in the pack, it needs its own line.
- NRFI Pro v18 is described in CONTEXT.md as "Live (paper)".

## Money-adjacent?

Indirectly, and mildly. Verified by reading the diff: the analysis scripts are offline and place nothing. The one runtime-affecting file is monitor_performance.py: it feeds the suppression gate (Gates/model_gates.json) and Discord alerts, so a merge would change when NRFI-like systems get suppressed. No order placement, no keys, no execution code. Nothing here is a real-money path. I did not test the change.

## Risk of archiving as a tag

- Size: tip-only content is about 70 KB of code and docs; the full history carries 55 blobs / 16.5 MB uncompressed (BettingPros odds CSVs, nrfi_preds.csv, 11 AuxData CSVs under a Windows path that includes a local username).
- Secrets: I scanned every added line across the branch's whole history for cloud keys, private-key headers, sk_live, Slack/GitHub tokens, api_key and bearer strings. Zero hits. A regex scan, not an audit.
- External code or license: none found in the code (it imports our own mlb_core). The history data is scraped BettingPros prices. Whether redistributing scraped odds in a public repo is allowed is unproven (CONTEXT.md requires a recorded ToS check for new scraped sources; I did not look up whether BettingPros was recorded). The clean squashed tag avoids carrying it forward.
- A tag does not remove the data from GitHub today: the branch's commits are already on the public remote.

## Audit recommendation vs evidence

Audit: archive the tip as a tag, then delete. The evidence supports preserving the work (real unique code, tests, handoff, nothing equivalent on main). It does not support tagging the raw tip, because of the data history. It also does not support the "re-admission pack" rationale as stated.

## My recommendation

**Archive as tag (clean squashed commit) then delete.** Reasoning: the code and the "judge NRFI on edge-bucket ROI, not AUC" write-up are worth keeping and are not on main; the claim is unvalidated, so do not merge now; MLB is parked to Feb 2027, so a tag is the right cost. Separately flag to Luc (not part of this action): CONTEXT.md names nrfi_market.py and gen_nrfi_preds.py as if present, which is wrong on main today. Suggested tag name following the Dec 26 convention: archive/analysis-nrfi-historical-odds-2026-12-27.

## The one-line action Luc would tap

"Approve: create tag archive/analysis-nrfi-historical-odds-2026-12-27 on a squashed commit (tree of bda047b, parent e9c9924, no data history), verify the tree matches, then delete origin/analysis/nrfi-historical-odds."

## Not checked

- Whether the +8.1% ROI figure reproduces (not re-run; needs GCS and artifacts).
- Whether the monitor_performance.py change merges cleanly onto today's main (main edited the same file; not attempted).
- Whether BettingPros terms allow the historical scrape that produced the data blobs.
- Whether a local branch of the same name has unpushed commits (the audit's divergence table was not examined).
- Whether GitHub still serves the removed data blobs after branch deletion (unreachable-object retention is GitHub's behavior; unproven here).
- The accuracy of "Live (paper)" for NRFI today.
