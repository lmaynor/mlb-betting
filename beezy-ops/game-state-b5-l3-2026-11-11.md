# B5 (Shared Pace Factor) — SGP L3 Diagnostic

**Verdict: INSUFFICIENT-DATA.** The construction Argon specified was built exactly as demanded and run on the settled Kalshi combo corpus. The raw mean absolute correlation shift is 0.039, above the 0.03 bar on its face, but a permutation null shows random pace labels produce a mean shift of 0.034 (95th percentile 0.044) on this sample: the estimator's noise floor at 89 games is itself larger than the bar. The observed shift is indistinguishable from zero pace effect, so no keep/kill verdict against the 0.03 bar can honestly be issued from this data. Pace is neither kept as an L3 conditioning variable nor killed on this evidence; the diagnostic needs roughly an order of magnitude more games (see Missing pieces).

Source spec: Argon consult, Nov 11, 2026, B5 verdict and evidence demand (e), verbatim at `~/workspace/beezy/profitability/argon-game-state-consult-VERBATIM-2026-11-11.md`. Bar: keep pace as an L3 conditioning variable only if the mean absolute pairwise residual-correlation shift is at least 0.03; auto-kill below that. This lane was read-only analysis; no repo code was changed and no PR was opened. Scripts and intermediate tables: `~/workspace/argon-evidence/b5-l3/` (`build_b5.py`, `games_env_pace.csv`, `pairs.csv`, `cells.csv`, `shift_results.json`).

## Construction definitions (stated before the numbers, per the brief)

**Pace variable (projected, pregame; Argon's nitpick binds).** The target game's realized possessions are never used. For each team, projected pace is the mean realized pace over that team's previous 5 games in the hoopR/ESPN team boxscore master (`gs://concrete-crow-445205-m4-mlb-data/NBA/team_boxscores_master.csv`, downloaded with `gcloud storage cp`), where a prior game's realized pace uses the standard estimator FGA + 0.44·FTA − ORB + TOV applied to that prior game only. `team_pace_sum_proj` is the sum of the two teams' projected paces. `team_pace_sum_residual` (Argon's conditioning variable) is the residual from an OLS fit of `team_pace_sum_proj` on the game's implied total across the analysis sample: pace the market's total does not already expect. Fit on the 94 analysis games: intercept 99.43, slope 0.455 possessions per point of implied total, residual SD 4.96 possessions. Projected pace sum itself: mean 204.6, SD 5.9 possessions.

**Environment stratification.** Buckets are implied_total terciles (cut points 227.6 and 234.6 points; sample range 213.0 to 244.8, median 231.2) crossed with favorite win-probability bands (close: below 0.60; mid: 0.60 to 0.72; big favorite: 0.72 and above; sample favorite win prob range 0.500 to 0.913, median 0.631), giving 9 environment buckets. The pace split is a median split of `team_pace_sum_residual` within each environment bucket (18 environment-by-pace cells).

**Environment source substitution (flagged).** The brief named BettingPros NBA partitions in GCS for implied totals and win probabilities. Those partitions do not exist for the corpus window: `Odds/bettingpros_nba_games/total/2026-10-16.parquet`, `2026-10-20` and `2026-10-21` return no objects, and the series ends 2026-06-30. Environment was therefore built from the corpus's own priced game legs in `all_legrecs.jsonl`, which are de-vigged book prices recorded at combo creation: implied total is the p = 0.5 crossing of the game's total ladder (threshold, p_yes points, linear interpolation; median 8 total legs per game), and win probability is the maximum p_yes among the game's moneyline legs. This is the same market information from a different carrier, but it is a substitution and is recorded as one.

**Legs, residuals, pairs.** Population: distinct NBA legs in `~/workspace/argon-evidence/all_legrecs.jsonl` (priced legs of the 207,868-combo settled corpus, closes Oct 16 to Nov 1, 2026; the priced-leg file holds 48,666 combos). Counting-stat legs are points, rebounds, assists and threes: 4,699 distinct legs, 4,612 with a settled outcome in `all_leg_results.pkl`. A leg's residual is r = outcome − p, with outcome the settled 0/1 result of the leg market and p the leg's median recorded p_yes. Pairs are all unordered pairs of distinct counting-stat legs in the same game with both p in (0.03, 0.97), excluding same-player same-stat duplicate lines (the same pair rule as `scripts/kalshi_sgp_rho.py` realized mode). A cell's correlation is the Pearson correlation of the two legs' residuals within the cell. The shift statistic is the pair-count-weighted mean, over (pair relation × environment bucket × pace half) cells, of |rho(environment × pace) − rho(environment)|.

**Noise floor (the piece a bare table would hide).** The same shift statistic was recomputed under 300 permutations in which each game's pace-half label was shuffled within its environment bucket. This is the distribution of the statistic when pace carries no information at all, at this sample size and cell structure.

## Counts (every number with its source)

| Quantity | n | Source |
|---|---|---|
| Games in corpus with NBA legs | 104 | `all_legrecs.jsonl` distinct game_keys, Oct 16 to Nov 1, 2026 |
| Games with implied total and win prob | 94 | total ladder (at least 2 legs) and at least 1 moneyline leg present; 10 games lost here |
| Games with projected pace for both teams | 94 of 94 | hoopR team boxscores; previous-5 lookback available for every team (Kalshi-to-hoopR abbreviation map applied: GSW/GS, NOP/NO, NYK/NY, PHX/PHO, SAS/SA) |
| Games contributing at least one leg pair | 89 | 5 games had no pair passing the p filter |
| Same-game counting-stat leg pairs | 155,474 | 142,912 different-player pairs; 12,562 same-player pairs |
| Games per environment bucket | 8 to 13 | 9 buckets over 94 games |
| Games per environment-by-pace cell | 3 to 7 | 18 cells; this is the binding constraint |

Dates: all 14 game dates from Oct 16 to Nov 1, 2026 are represented in the 94 analysis games (5 games on Oct 16, up to 12 on Oct 23 and Oct 28). Two sample-quality notes: the hoopR master holds no 2026 preseason team boxscores (season_year 2026 rows are Regular Season only, 320 team rows), so the Oct 16 games' pace lookbacks reach back to the end of the 2025-26 regular season, roughly six months stale; and turnovers (hence pace) exist in the master only from the 2025-26 season onward (3,094 usable team rows, Oct 2, 2025 to Nov 11, 2026), which is sufficient for this window's lookbacks but not for a multi-season rebuild of the same diagnostic on traded legs, because no traded-leg corpus exists for earlier seasons.

## Correlation-shift table

Residual correlations are small throughout: environment-only different-player correlations run from −0.001 to +0.090 across buckets, and same-player from +0.034 to +0.302. Adding the pace split moves individual cells by up to 0.25 in the thinnest cells (3 to 4 games), in both directions, with no consistent sign pattern: in 9 of 18 different-player cells the high-pace half has the lower correlation.

Headline statistic versus its own noise floor:

| Cut | Observed mean \|shift\| | Permutation null mean | Permutation null p95 | Excess over null mean |
|---|---|---|---|---|
| All pairs | 0.039 | 0.034 | 0.044 | +0.006 |
| Different-player pairs | 0.036 | 0.031 | 0.041 | +0.006 |
| Same-player pairs | 0.073 | 0.066 | 0.089 | +0.007 |

Per-cell detail (pairs, games, rho under environment-only and under environment-by-pace) is in `~/workspace/argon-evidence/b5-l3/cells.csv`; the full pair file is `pairs.csv` and the game-level environment and pace table is `games_env_pace.csv`, all reproducible from `build_b5.py`.

## Verdict against the bar

Argon's bar is a point comparison: shift at least 0.03 keeps pace, below 0.03 kills it. Reporting 0.039 as a pass would be exactly the fabricated verdict this lane was warned against, because the same computation on randomly assigned pace labels returns 0.034 on average and exceeds 0.039 in a substantial share of permutations: at 89 games and 3 to 7 games per cell, the statistic cannot separate a true 0.03 effect from no effect. The honest label is INSUFFICIENT-DATA, with the excess-over-null point estimate (+0.006) reported for the record: if anything, it leans toward the kill side, but it is far inside noise and settles nothing.

**Missing pieces, specifically:**

1. **Games.** The binding constraint is games per cell, not pairs: 155,474 pairs collapse to 89 independent games. The null noise floor scales roughly with 1/sqrt(games); pushing it from about 0.034 to below 0.01 (the level at which a 0.03 bar becomes decidable) needs on the order of 900 to 1,000 games with priced same-game counting-stat legs and settled outcomes, i.e. a traded-leg corpus spanning most of a season rather than 17 days.
2. **BettingPros game partitions for Oct to Nov 2026** (total and moneyline), absent from GCS, forced the environment substitution above. Any rerun should use the specified source if it gets backfilled.
3. **In-season pace lookbacks for the opening weeks.** No 2026 preseason team boxscores in the hoopR master, so early-window projections lean on prior-season pace. A rerun on a mid-season corpus window removes this defect automatically.

**Recommendation for the Workstream G SGP review:** carry B5 as INSUFFICIENT-DATA, do not add pace to L3, and do not record it as killed. Re-run this exact script (it is parameterised only by its input files) once a full-season settled combo corpus exists; the decision rule at that point is the observed shift against both the 0.03 bar and the permutation p95 printed beside it.
