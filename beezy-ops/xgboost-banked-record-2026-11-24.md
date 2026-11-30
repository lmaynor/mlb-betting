# XGBoost banked-record studies — NBA and NFL trained models (MOD-03 item 3, 2026-11-24)

Analysis only. No serving changes, no PRs, no merges. Both unserved XGBoost model families now have the
banked vs-market record Phase 1 said was missing, graded on the Nov 24 probability audit's standard
(all priced board rows, over event at the consensus line, audit.py's joins and metrics, paired vs the
market on identical rows). One-sentence answer: **the NBA XGBoost model is worse than the market in
every family it prices, at blend weights of 0.00–0.30; the NFL XGBoost model is mostly unmeasurable in
this window because the outcome master stops at week 11 — the one family with a full record,
receptions, ties the market.**

## Verdicts first

### NBA XGBoost (`nba/props/train.py`) — HAS A RECORD for all five stats it trains

Single training cutoff before the window (production recipe, validation season 2025; the model never
saw a 2026 game). Full window Nov 2–24; blend weight `c` fit on Nov 2–15 in logit space
(`logit blend = logit market + c·(logit model − logit market)`), graded untouched on Nov 16–24.

| Family | n (h2h) | Verdict | c (fit Nov 2–15) | Holdout log-loss: XGB / market / blend at c | Slope (full) |
|---|---:|---|---:|---|---:|
| points | 1,928 | **WORSE** | 0.00 | 0.7113 / 0.6914 / 0.6914 | −0.12 ± 0.10 |
| rebounds | 1,851 | **WORSE** | 0.30 | 0.6885 / 0.6758 / 0.6755 | +0.41 ± 0.11 |
| assists | 1,581 | **WORSE** | 0.25 | 0.6953 / 0.6755 / 0.6766 | +0.41 ± 0.11 |
| threes | 1,617 | **WORSE** | 0.00 | 0.6814 / 0.6705 / 0.6705 | +0.50 ± 0.10 |
| pra | 1,564 | **WORSE** | 0.00 | 0.7191 / 0.6918 / 0.6918 | −0.20 ± 0.10 |

Read: at the fitted weights the holdout blend is the market (points, threes, pra at c = 0) or a hair
from it (rebounds −0.0003, assists +0.0011 the wrong way). The trained NBA model earns no weight beyond
0.30 anywhere, and its raw probability should never gate alone — the same conclusion the audit reached
for the serving hier_v1 lineage, now proven for the XGBoost lineage itself. Points and pra slopes are
≈ 0 or negative: their variation across rows carries no line-relative information in this window.

### NBA board stats with no XGBoost model — NOT REPRODUCIBLE (no model exists)

`nba/props/train.py` trains exactly `config.STATS` = {points, rebounds, assists, threes, pra}. There is
no trained model, and therefore no record to create, for **steals** (1,042 graded board rows),
**blocks** (823), **pr** (1,826), **pa** (1,569), or **ra** (1,541). PRA is the only combo the model
prices; the other three combos have no XGBoost counterpart (the serving board's combo numbers come
from the EWM/hier engine, already graded by the audit).

### NFL XGBoost (`nfl/models/props.py`) — record created; mostly UNMEASURED in this window

Trained on seasons 2018–2025 only (early stop on 2025; dispersion from walk-forward out-of-sample
residuals inside the training window). The binding limit is outcomes, not the model: the banked
nflverse master (`player_stats_2026.parquet`, the same file the audit graded from) contains **weeks
1–11 only**, so the week-12 board days (Nov 19, 22, 23) have no outcomes and the Nov 16–24 holdout
holds 0–12 head-to-head rows per family. No blend holdout grade exists for any NFL family; the c
values below are fit-window only (Nov 2–15) and are **not** holdout-validated.

| Family | n graded / scored / h2h | Verdict (full window) | c (fit window only) | Notes |
|---|---|---:|---|---|
| receptions | 296 / 220 / 219 | **AS GOOD** (record complete on fit window; holdout n = 8) | 0.25 | Slope 0.38 ± 0.27; LL 0.6950 vs market 0.6791, z +1.00 (n.s.). Holdout blend 0.7188 vs market 0.7085 at n = 8 — no information. |
| rec_yds | 225 / 177 / 177 | **UNMEASURED** (n < 200; holdout empty) | 0.20 | Slope 0.15 ± 0.37 — variation mostly noise, same flag as the audit's hierarchical rec_yds. |
| anytime_td | 520 / 283 / 154 | **UNMEASURED** (matched subset untrustworthy, per the audit) | 1.00 (fit window, matched subset) | 645 of 1,165 board rows have no nflverse row (inactive vs zero-stat indistinguishable); 188 graded rows were outside the model's eligibility population and 49 had no feature row. Do not use the c = 1.00. |
| rush_yds | 107 / 76 / 76 | **UNMEASURED** (thin; holdout empty) | 1.00 (fit window, n = 76) | Point estimates favor the model (LL 0.6361 vs 0.6954, z −1.99) at slope 1.25 ± 0.50. Interesting, unproven. |
| rush_attempts | 104 / 85 / 82 | **UNMEASURED** (thin) | 0.90 (fit window, n = 77) | LL 0.6565 vs 0.6965, z −1.22 (n.s.). |
| pass_yds | 41 / 40 / 40 | **UNMEASURED** | — (fit n = 38) | Slope 0.93 ± 0.72; LL 0.6669 vs 0.6965, z −0.80. |
| pass_attempts | 41 / 40 / 40 | **UNMEASURED** | — | LL 0.6700 vs 0.6988, z −1.15. |
| pass_completions | 41 / 40 / 40 | **UNMEASURED** | — | LL 0.6614 vs 0.6870, z −1.17; bias −9.5pp. |
| pass_tds | 37 / 36 / 36 | **UNMEASURED** | — | LL 0.7158 vs 0.6914, z +0.68. |

### NFL interceptions — NOT REPRODUCIBLE (no model exists)

The board quotes interceptions (41 graded rows) but `nfl/models/props.py` SPECS has no interceptions
entry. No model, no record.

**What would finish the NFL record:** one outcome source that covers week 12 (a refreshed
`player_stats_2026.parquet` from the nflverse mirror, which already carries the file — it simply
predates week 12's completion) and one more slate cycle banked the same way. The scoring side is
built and rerunnable (`scripts/xgb_banked_record.py` in the study worktree); only outcomes are missing.

## What exists (step 1 inventory)

- **NBA** — `nba/props/train.py`: per-stat distributional model. XGBoost `count:poisson` mean +
  heteroskedastic variance (GBM on validation-season out-of-sample residuals, or binned φ table) +
  NegBin/Gamma family chosen on the validation season + PIT recalibration map fitted on the validation
  season. Stats: points, rebounds, assists, threes, pra. Features (`nba/props/features.py`, v1 set):
  per-player rolling/EWM (L5/L10/L20, halflives 8/30) of minutes and every box stat, per-minute rates,
  season-to-date, minutes distribution (median/std/max/min), starter rate, usage share, days since last
  game, games missed L5/L10/L20, team/opponent EWM pace and rates relative to league, opponent
  position-group allowance rates, schedule density (rest, B2B, games in 7/14 days), home/playoff flags.
  Training entry point: `train_final(X, meta, out_dir, last_season)` (train ≤ last−1, validate on last,
  refit on both) or `walk_forward` by season; CLI `python -m nba.props.train`. Artifacts: **none found**
  — GCS `Models/NBA/props/` is empty (verified by listing: no objects) and no local artifact directory
  exists; `--upload` was indeed never exercised. This study trained fresh artifacts to
  `/tmp/xgbstudy/nba_artifacts` (study-local only; nothing uploaded, nothing served).
- **NFL** — `nfl/models/props.py`: per-stat XGBoost mean (count:poisson for counts, reg:tweedie for
  yards) + dispersion fitted on walk-forward out-of-sample residuals (NegBin α for counts; hurdle-gamma
  or discretised Normal for yards, family auto-selected by penalised OOF log-score). SPECS: pass_yds,
  rush_yds, rec_yds, receptions, pass_tds, anytime_td, pass_attempts, completions, rush_attempts.
  Features (`nfl/features/props_features.py`): strictly pre-game trailing L3/L5/season/EWM player
  usage and rates, team offense/defense-allowed trailing, defense-vs-position, game environment
  (spread, total, implied totals, rest, roof/weather), injury-report status, age/draft/experience.
  Default feature list only (no experimental teammate-absence or pbp-context columns — the builder was
  run with `use_pbp=False, use_pbp_ctx=False`, which does not change the default model inputs).
  Artifacts: **none found** — `~/.cache/beezy/nfl_models` does not exist and the module has no GCS path
  ("Never GCS"). Models were trained in-memory for this study and not persisted as serving artifacts.
- **NFL training data:** no downloads were needed. The GCS nflverse mirror already holds
  player_stats, team_stats, snap_counts, injuries, schedules and players for 2018–2026 (verified by
  bucket listing and by the successful strict loads). Nothing was fetched from GitHub.

## Method (step 2–3 design, as run)

- **Population and grading:** identical to the Nov 24 audit. Board archives
  `/tmp/novigcut/arch/{nba,nfl}_props/*.json`, days 2026-11-02..2026-11-24, every row with a line;
  dedupe on (day, player, stat, line) keeping the over-side row. Outcomes from
  `/tmp/proqaudit/player_boxscores_master.csv` (NBA, audit's ±1-day join with opponent tiebreak,
  played-and-minutes>0 required) and `/tmp/proqaudit/player_stats_2026.parquet` (NFL, audit's
  board-day→week map). Over event at the consensus line; pushes and DNPs excluded. Metrics are
  audit.py's: calibration slope/intercept (logistic recalibration), ECE (10 bins), Brier, log-loss,
  paired differences vs `p_over_market` on identical rows. One deliberate population difference from
  the audit: the audit's board frame also required the *serving* model's probability to be present;
  this study requires only a line, so graded counts differ slightly (NBA points 1,953 graded here vs
  the audit's 1,937 head-to-head population; NFL receptions 296 vs 295). Market metrics on the shared
  rows agree with the audit's.
- **NBA walk-forward:** one training cutoff before the window — the model's own production recipe
  with `last_season=2025`: mean/variance/family/PIT all fitted with train ≤ 2024, validation = 2025,
  refit ≤ 2025 (n_train 152,653; n_val 28,199; families all NegBin; refit rounds 554–1,428 by stat).
  Features for each board row were computed by the repo's `FeatureContext` queried at that game's
  prepared ET date. Rows with fewer than 5 prior played games (the training frame's own
  `MIN_HISTORY_GAMES`) were dropped and counted (7–9 per stat).
- **NFL walk-forward:** `train_stat` on seasons < 2026 only, per stat (n_train 4,095–26,662;
  n_oof 2,102–13,718 for the dispersion fits; families: pass_yds Normal, rush_yds/rec_yds hurdle-gamma,
  the rest NegBin). Scoring population is the model's own eligibility population
  (`training_rows`: trailing-usage thresholds, conditional on the player playing), exactly as
  `nfl/models/walkforward.py` evaluates; graded board rows outside it are counted, not silently
  dropped (receptions 75 ineligible + 1 no-feature-row of 296; anytime_td 188 + 49 of 520).
- **Blend c:** grid 0.00–1.00 by 0.05, logit blend, minimising log-loss on Nov 2–15 head-to-head rows;
  holdout grade on Nov 16–24. Families with < 30 fit or < 30 holdout head-to-head rows get no official
  c (all NFL families fail the holdout side; their fit-window c is reported above as fit-window only).

## Leakage proof

Two independent guarantees, one per sport, plus a concrete audited example:

1. **NBA, structural.** Features come from the repo's own builder, whose design is the guarantee:
   post-game rolling series joined to query rows with `merge_asof(..., allow_exact_matches=False)` —
   a row receives the most recent record from a *strictly earlier* ET day, so it cannot see its own
   game. The model itself was fitted only on seasons ≤ 2025. **Concrete example (verified):**
   Jabari Smith Jr., board day 2026-11-11, points. The feature frame gives `points_l5 = 16.8` and
   `n_played = 313`. Hand-computing from the prepared history over his five most recent played games
   with date strictly before 2026-11-11 — 2026-10-31 (30 pts), 11-02 (14), 11-05 (11), 11-07 (15),
   11-09 (14) — gives mean 84/5 = **16.8**, difference 0.0, and the latest contributing game date
   (2026-11-09) is strictly before the game date (2026-11-11).
2. **NFL, structural.** `build_player_week_features` computes every trailing feature with `shift(1)`
   within player/team (the builder's own `leakage_check` perturbs a week's outcomes and asserts
   earlier features are bit-identical), and `train_stat` was given only `season < 2026` rows — its
   internal early-stopping season is 2025 and its dispersion OOF folds are the last four training
   seasons (2022–2025). No 2026 outcome touches any fitted parameter; 2026 rows enter only as
   scoring inputs whose features are functions of weeks before theirs.
3. **Scoring spot check (verification, not leakage):** 20 NBA graded rows (4 per stat) were re-scored
   independently from the saved study artifacts with a freshly built FeatureContext; maximum
   |Δp| = 8.3e-17. Every reported metric, paired z, blend c and holdout blend log-loss was also
   recomputed from the graded-rows file with an independent copy of audit.py's metric code:
   **0 mismatches** across all 14 families × 3 splits.

## Full-window tables (head-to-head rows; model / market)

NBA (ECE and bias: model / market; ΔLL = model − market log-loss, positive = model worse):

| Family | n | Slope ± SE | ECE | Log-loss (Δ, z) | Brier (Δ, z) | Bias (pp) |
|---|---:|---|---|---|---|---|
| points | 1,928 | −0.12 ± 0.10 | .081 / .032 | .7227 / .6915 (+.031, +5.7) | .2628 / .2492 (+5.6) | +1.3 / +2.9 |
| rebounds | 1,851 | +0.41 ± 0.11 | .060 / .044 | .6915 / .6819 (+.010, +2.0) | .2485 / .2445 (+1.9) | +1.8 / +4.4 |
| assists | 1,581 | +0.41 ± 0.11 | .054 / .014 | .6969 / .6831 (+.014, +2.7) | .2513 / .2450 (+2.6) | −1.5 / +0.4 |
| threes | 1,617 | +0.50 ± 0.10 | .043 / .031 | .6888 / .6764 (+.012, +3.0) | .2477 / .2419 (+3.1) | −0.5 / +2.1 |
| pra | 1,564 | −0.20 ± 0.10 | .100 / .044 | .7306 / .6922 (+.038, +5.4) | .2654 / .2496 (+5.2) | +1.9 / +4.3 |

NFL (same layout; all UNMEASURED except receptions — see verdict table for why):

| Family | n | Slope ± SE | ECE | Log-loss (Δ, z) | Brier (Δ, z) | Bias (pp) |
|---|---:|---|---|---|---|---|
| pass_yds | 40 | +0.93 ± 0.72 | .111 / .050 | .6669 / .6965 (−.030, −0.8) | .2369 / .2517 (−0.8) | −1.3 / −5.0 |
| rush_yds | 76 | +1.25 ± 0.50 | .081 / .069 | .6361 / .6954 (−.059, −2.0) | .2238 / .2511 (−2.0) | −0.4 / +4.0 |
| rec_yds | 177 | +0.15 ± 0.37 | .061 / .045 | .7059 / .6931 (+.013, +0.8) | .2558 / .2500 (+0.8) | +0.1 / +2.6 |
| receptions | 219 | +0.38 ± 0.27 | .069 / .053 | .6950 / .6791 (+.016, +1.0) | .2504 / .2431 (+1.0) | +1.9 / +3.8 |
| pass_tds | 36 | +0.31 ± 0.62 | .149 / .105 | .7158 / .6914 (+.024, +0.7) | .2592 / .2489 (+0.6) | −7.3 / −5.6 |
| anytime_td | 154 | +1.86 ± 0.38 | .094 / .053 | .5124 / .5297 (−.017, −1.5) | .1680 / .1748 (−1.4) | +2.4 / +4.3 |
| pass_attempts | 40 | +1.93 ± 1.20 | .056 / .012 | .6700 / .6988 (−.029, −1.2) | .2387 / .2528 (−1.2) | −4.5 / −0.1 |
| pass_completions | 40 | +2.73 ± 1.34 | .115 / .070 | .6614 / .6870 (−.026, −1.2) | .2345 / .2469 (−1.2) | −9.5 / −7.0 |
| rush_attempts | 82 | +0.91 ± 0.39 | .072 / .061 | .6565 / .6965 (−.040, −1.2) | .2336 / .2517 (−1.2) | −3.8 / +3.3 |

Split-level detail (fit Nov 2–15 and holdout Nov 16–24 for every family, with blend metrics) is in the
results JSON.

## Caveats

- The NBA record is a 23-day window against the strongest market comparator (consensus fair from the
  best available prices), same as the audit. It condemns the raw probability and caps the blend
  weight; it does not say the model's *mean* is useless for other purposes.
- NFL probabilities are conditional on the player playing (the model's stated population). Graded
  rows are players who played, so the conditioning matches the audit's grading; the eligibility
  screen is the reason scored < graded, and it is the model's own, not an added filter.
- NFL anytime_td keeps the audit's warning: with 55% of board rows unmatched in nflverse, the graded
  subset's base rate is untrustworthy and no number from it should be used.
- The NBA training frame and NFL feature frame were built from the GCS masters as they stand on
  2026-11-24; the NBA masters run through 2026-11-24, which is fine for a ≤ 2025 training cutoff and
  for strictly-earlier feature queries, and no 2026 outcome enters any fitted parameter.

## Files

- Results JSON: `~/workspace/beezy/xgboost-banked-record-results.json` (per family × split metrics,
  paired diffs, blend fits, coverage counts, leakage example, model metadata, verification block).
- Study code (worktree `~/workspace/mlb-betting-xgbstudy`, branch `feat/mod-03-xgb-record`, base
  ee51f49 — local clone of the mod01 checkout at that exact commit; the GitHub clone stalled through
  the egress proxy and the tree was verified identical): `scripts/xgb_banked_record.py` +
  `XGBSTUDY_SPEC.md`. Uncommitted, no PR, per instructions.
- Intermediates: `/tmp/xgbstudy/` (graded rows `graded_rows.csv.gz`, 17,042 rows; NBA study artifacts;
  NFL feature cache).
