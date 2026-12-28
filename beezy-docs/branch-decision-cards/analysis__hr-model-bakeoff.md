# Decision card: analysis/hr-model-bakeoff

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved or pushed on the audited branch.

## PARTLY CONTRADICTS THE AUDIT (read this first)

The audit says: "30 commits of HR and all-system model bake-off work (gated out-of-sample CLV scorecards) ... The bake-off scorecards are finished analysis; the model lines they fed have moved on." Two things in that are off.

1. **Most of the bake-off tooling is already on main**, through a single curated commit, a71c764c (Aug 16, 2026, "model bake-off tuning/persistence/verdict toolkit", direct to main, no PR). Its message says it was "Curated merge from analysis/hr-model-bakeoff" and lists what it deliberately left behind. Five of the branch's changed files are byte-identical on main and six more are on main in evolved form (details below).
2. **The branch holds no scorecards.** It is code only (14 files, +2,468 / -11). The part that is NOT on main is not "finished analysis"; it is unvalidated HR feature engineering (directional wind, expected PAs, arsenal matchup, bat-tracking/xISO, humidity/pressure, an xHR target) that the author held back on purpose because its own commit messages require bake-off validation before adoption, which main's Aug 16 handoff says had not happened.

So the audit's conclusion (tag then delete) is still reasonable, but for a different reason than it gives: the tag preserves held-back, unvalidated HR feature code, and the references that main's own docs make to this branch by name.

## Plain language

What it is: the working branch for the home-run (HR) model bake-off, plus a family of experiments around it. A bake-off trains several model types per bet type on past data, then tests each through a strict out-of-sample closing-line-value (CLV) gate. Most of the testing machinery was copied to main on Aug 16. What stayed behind is a set of new HR input features and a target that nobody validated.

The decision: whether to keep this branch as a tag, or let it go. It is 1,293 commits behind main and would conflict on 7 files if merged, so merging is not on the table. The only question is whether to preserve the held-back HR feature work.

## Facts

- Tip: 606f9408d98edeba7ec0f06057592a5b96fe07c7, dated 2026-08-17 (a CONTEXT.md timestamp commit).
- Commits ahead of origin/main: 30. By patch-id, `git cherry` marks 26 as not on main and 4 as already equal; the 26 "not on main" are mostly the unsquashed history of tooling that main received as one squashed commit, so patch-id undercounts what landed. Merge-base 341788bf, dated 2026-07-06.
- Diff vs merge-base: 14 files, +2,468 / -11, about 216 KB across the changed blobs (whole-file sizes).
- PR: none. A test merge (`git merge-tree`) against current main conflicts in 7 files: `deploy/setup_bakeoff_job.sh`, `backtest_market.py`, `bakeoff_report.py`, `hr_model_bakeoff.py`, `hr_softline.py`, `model_bakeoff.py`, `build_hr_features.py`.

## What it actually holds (from the diff, grouped)

A. Bake-off tooling (on main via a71c764c, evolved since):
- `mlb/analysis/model_bakeoff.py` (+498 file) and `hr_model_bakeoff.py` (+460): train model families per system, backtest each through the gated edge-bucket/CLV engine; `xgb_optuna` candidate, `--tune`, `--persist`, `--resume`, `--notify`.
- `bakeoff_tuning.py` (walk-forward-safe Optuna), `bakeoff_persist.py` (GCS persistence under Analysis/bakeoff/runs/), `bakeoff_report.py` (render a run as a handoff), `backtest_market.py` verdict (PROMOTE_CANDIDATE / NO_EDGE / INSUFFICIENT_N), `mlb_core/risk/clv.py`, `tests/test_backtest_verdict.py`, `docs/solutions/conventions/bakeoff-tuned-params-storage.md`, `deploy/setup_bakeoff_job.sh` (one-off Cloud Run Job).
- `mlb/analysis/hr_softline.py`: HR-YES soft-book +EV scanner vs a sharp low-vig anchor (analysis tool).

B. Held-back HR feature work (NOT on main):
- `mlb/runners/build_hr_features.py` (+218): park-orientation compass bearings (flagged "APPROXIMATE ... VERIFY against an authoritative source"), directional wind-out feature, moist-air density from measured pressure/humidity, `build_xhr_target` (expected-HR target, Lever C), `add_lever_b_features` (expected PAs from batting-order slot, wind, arsenal matchup), `add_savant_batter_features` (bat-tracking / xISO from Savant leaderboards).
- `mlb_core/data/weather.py`: gathers relative humidity and surface pressure (adds columns to the weather fetch).
- `mlb/training/retrain_hr_v6.py` (+3): excludes `game_xhr` from features (target-only, to avoid leakage).

C. Net-zero noise: the branch history contains Kalshi sharp-reference ingest commits and an odds_history dedup change that were reverted inside the branch. The final diff has no Kalshi or odds_history file.

## Is any of it already on main?

Blob comparison at origin/main vs the branch tip, for each of the 14 changed files:

- Byte-identical on main (5): `bakeoff_persist.py`, `bakeoff_tuning.py`, `mlb_core/risk/clv.py`, `tests/test_backtest_verdict.py`, `docs/solutions/conventions/bakeoff-tuned-params-storage.md`.
- On main but different (6): `model_bakeoff.py`, `hr_model_bakeoff.py` (main deduped them against a shared `_bakeoff_common.py` on Sep 4, so 76 and 81 branch-added lines are absent verbatim), `backtest_market.py`, `bakeoff_report.py`, `hr_softline.py`, `setup_bakeoff_job.sh`. For the last four I listed every branch-added line not on main: 5, 1, 2 and 6 lines respectively, all of the kind main later changed on purpose (for example the float-rounding t-stat guard fixed Sep 18, the `--tune` command string). I did not read main's refactor to confirm behaviour parity.
- NOT on main (3): `build_hr_features.py`, `weather.py`, `retrain_hr_v6.py`. I grepped main's Python for `add_lever_b_features`, `add_savant_batter_features`, `_air_density_moist`, `humidity_pct`: no matches. `build_xhr_target`, `xhr_poisson` and `game_xhr` exist on main only inside `hr_model_bakeoff.py` / `_bakeoff_common.py`, which degrade to "FAILED: game_xhr column absent" without the held-back features (main's CONTEXT.md line about HR 2+/3+ says `xhr_poisson` "needs a `main`-absent feature, never successfully scored in any bakeoff run"). a71c764c's message and main's `handoffs/handoff_2026-08-16_bakeoff_tuning_cloud_run_job.md` both say this split was deliberate.

## Are the results recorded elsewhere?

Mostly no, and this matters for the tag decision.
- Main records only an interim result: K, OUTS and BATTER_HITS landed NO_EDGE on every model family including tuned xgb_optuna, lo_clv about -0.3% to +0.2%, nowhere near the +2% / t>2 bar (handoff 2026-08-16, plus the Aug 16 project memory).
- The final 6-system verdict (including HR) is NOT in any main file I found. The handoff says the Cloud Run Job `mlb-bakeoff` was still running, and that its image was "built from analysis/hr-model-bakeoff". The outputs live in GCS under Analysis/bakeoff/runs/ (not read by me). Whether that verdict was ever written up is UNPROVEN from the repo.
- `hr_softline.py --validate` was "requested but never actually run/reported" per the same handoff.

## Registry link

Searched beezy-docs/WORKSTREAMS.md for "hr-model-bakeoff", "hr_model_bakeoff", "hr_softline", "xHR", "bat-tracking", "xISO", "humidity": no row names this branch. The related program is MOD-63 (mlb-home-runs-thick, Dec 15, 2026): a new bottom-up HR build, preregistered, heavy phase held on a memory gate, no fit or grade run. It verifies the Statcast and BettingPros HR price panel but does not reference this branch or the Lever B/C features (I did not read its package code). The RES-16 row (Nov 19 model bake-off) is a different bake-off (NBA/NHL/NFL cells, MLB excluded in advance). The registry has no ID for this branch; I did not invent one.

## Money-adjacent?

Indirectly. Checked the diff:
- `hr_softline.py` is an analysis scanner that flags soft-book HR-YES prices versus a sharp anchor, printing candidates; it is on main already and the branch's remaining difference is small. It contains no order placement, no stake sizing, and its docstring says to confirm on realized CLV before sizing. No `place_order`, `submit_order` or similar in any added line.
- `build_hr_features.py` / `weather.py` / `retrain_hr_v6.py` change model inputs. If merged and the HR model retrained, they would change production HR probabilities, which feed edges and picks. They are unvalidated and not wired to anything on main today.
- The bake-off job script creates a one-off Cloud Run Job for research (writes to GCS under Analysis/bakeoff); no trading.
- The words "Kalshi" appear in added lines only as comments saying Kalshi is not the anchor. Nothing here executes against an exchange.

## Risk of archiving it as a tag

- Size: small. About 216 KB of changed blobs (whole-file), 30 commits. Not measured as an object delta, but under a megabyte on any reading.
- Secrets: regex scan of added lines (cloud keys, private-key headers, sk_live, Slack/GitHub tokens, quoted api_key/secret/token strings, Discord webhook URLs) found nothing. `setup_bakeoff_job.sh` references a project bucket name and GCP resource names in comments and commands; those are identifiers, not credentials, but I only scanned for patterns. Regex only, not a full audit.
- Reference risk if you DELETE without a tag: main's `CONTEXT.md`, the Aug 16 handoff and a71c764c all name `analysis/hr-model-bakeoff` as where the held-back work lives. The Cloud Run Job image was built from it; the image itself is not removed by deleting the branch, but its source would no longer be recoverable from GitHub.

## The audit's recommendation, and whether the evidence supports it

Audit: "Archive the tip as a tag, then delete. The bake-off scorecards are finished analysis; the model lines they fed have moved on."
Evidence: supports the action, not the reasoning. The branch has no scorecards, and the part not on main is unvalidated HR feature code, which main's docs treat as pending, not finished.

## My recommendation: archive as tag, then delete

Reasoning: the held-back HR features (wind-out, expected PAs, arsenal matchup, bat-tracking/xISO, humidity/pressure, xHR target) are the only content not on main, and they are exactly what a future HR rebuild (MOD-63 or a revisit of Lever B/C) might reuse; the branch is 1,293 commits behind and conflicts in 7 files, so keeping it as a live branch only invites a bad merge. A tag costs under a megabyte and keeps every reference in main's docs resolvable by SHA. If Luc would rather close the HR line entirely, abandoning is defensible because MOD-63 is a fresh, preregistered build that does not depend on this code. That is Luc's call; I recommend the tag.

Optional, not needed for the decision: if Luc wants the final bake-off verdict recorded, someone would need to read the GCS run outputs and write a handoff. I did not do that.

## The one-line action Luc would tap

Tag then delete: `git tag archive/analysis__hr-model-bakeoff 606f9408d98edeba7ec0f06057592a5b96fe07c7 && git push origin archive/analysis__hr-model-bakeoff && git push origin --delete analysis/hr-model-bakeoff` (confirm the tag shows on the remote before the delete).

## Not checked

- I did not run any code or tests, and did not verify that main's refactored `model_bakeoff.py` / `hr_model_bakeoff.py` behave the same as the branch's pre-dedup versions.
- I did not read GCS (Analysis/bakeoff/runs/), the `mlb-bakeoff` Cloud Run Job's status or logs, or whether the job image or job still exists. The final 6-system verdict is unproven.
- I did not run `hr_softline.py --validate` or any validation of the Lever B/C features; their predictive value is unproven.
- I did not read MOD-63's package code to see whether it reuses these features.
- I did not check local-only commits on a same-named local branch, or the claim that the Kalshi/odds_history commits net to zero beyond confirming the final diff touches no such file.
