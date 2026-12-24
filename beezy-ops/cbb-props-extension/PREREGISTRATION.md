# CBB props extension (assists, threes made, steals, blocks): PREREGISTRATION

Written 2026-12-23 and committed BEFORE any model was fit or graded on real data. Everything is UNVALIDATED.
Code frozen with this document: `code/` (build_data.py, model_lib.py, build_model.py), tests in `tests/`.
The grading run happens only after this commit. Bars below are not moved after seeing results.

## What was looked at before registration (disclosure)

Descriptive checks only, no model run: data audit (DATA-AUDIT.md); counts of the Action Network (AN) NCAAB
priced panel by season; the join rate of AN events/players to ESPN ids (98.9% events, 98.7% pairs); an AN-vs-BettingPros
consensus cross-check on POINTS; and the raw over hit rate against the AN consensus fair price (assists: realized over
rate 46.6% vs mean fair 49.6%; threes: 43.9% vs 48.0%; DNP zeros counted as unders, same convention as MOD-23). So I knew
before registering that the consensus itself carries a +3 to +4pp level bias on this convention. It does not change any bar.

## Qualification rule (which stats get a price grade)

A stat is price-gradeable only if a historical two-sided price series exists with at least 2 walk-forward test folds
each holding >= 1,500 close-priced player-games. Assists and threes (Action Network consensus close/open, 2024-11-04 to
2026-12-22) qualify. Steals and blocks do not (no historical series; the BettingPros ncaab steals/blocks/assists/threes
series exist only from 2026-12-17, six daily files, a forward capture). Steals and blocks are graded PROBABILITY-ONLY
and carry price bar UNGRADEABLE. No price panel is fabricated.

## Models

Same skeleton as MOD-23 v1: expected minutes (prior games in season, 4-game pseudo-count toward prior-season minutes)
x per-minute rate (prior in-season minutes, 120-minute pseudo-count toward prior-season rate; league 2021-22 fallback)
x game pace (both teams, prior-season-shrunk) -> mean; Negative Binomial with dispersion by method of moments on
2021-22 and 2022-23 played rows; DNP zero mass = (prior DNPs + 0.5)/(prior rows + 25); all rungs priced from the
one distribution.

Variants per stat (exactly 2, so 8 candidates across 4 stats): A = skeleton; B = A x one opponent-context ratio
(trailing, 4-game pseudo-count toward prior-season, relative to league):
assists = opponent assists allowed per possession; threes = opponent threes allowed per possession;
steals = opponent own turnover rate; blocks = opponent own FGA per possession.
Selection (before any test fold is touched): on the outcome-only rung grid of the DEV season 2023-24 (calibrated on
2021-22 and 2022-23), B is adopted only if the paired log-loss gain of B over A has bootstrap LB > 0 (LB = 1.25th
percentile, game-cluster bootstrap, 400 draws); otherwise A. The adopted variant is the only one carried to test.

Calibration: Platt (logit slope + intercept) fit on the outcome-only rung grid of all seasons strictly before the
test season (so fold 2024-25 uses 2021-22..2023-24; 2025-26 adds 2024-25; 2026-27 adds 2025-26).
Outcome-only rung grid: player-games with expected minutes >= 15 (DNP rows included, y = 0), five integer thresholds
centered on round(mu_A) floored at 0, line = threshold + 0.5. Pushes cannot occur on that grid.
Outcomes: sportsdataverse ESPN player box (rebuilt locally; DNP or zero minutes = count 0, MOD-23 convention).

Flat-prior baseline: every player's per-minute rate set to the 2021-22/2022-23 population rate, same minutes, pace,
dispersion, DNP mass and the same Platt procedure (own fit).

## Test folds

2024-25, 2025-26, 2026-27 (YTD to 2026-12-22), pooled for bars, per-fold reported.

## Price grade (assists, threes) vs Tier-2 bars

Price panel: Action Network consensus (book 15) over/under pair, POWER devig, the main line per player-game (if two
lines exist, the one whose fair p is closest to 0.5), snapshot "close"; the AN opener (book 30) for the executable grade.
Pushes dropped. Bars on the pooled close population (same as MOD-23 Tier-2): ECE (10 quantile bins) < 0.030; calibration
slope in [0.85, 1.15]; |bias| < 1.25pp (mean model p minus realized over rate); blend uplift LB > 0 at every
w in {0.15, 0.20, 0.25, 0.30, 0.35, 0.40} where blend = w*model + (1-w)*consensus and uplift = consensus LL minus blend LL,
date-cluster bootstrap LB at the 1.25th percentile (Bonferroni over 4 stats). Labels:
PASS = all four prongs; PARTIAL = ECE, slope, bias pass but the blend-uplift LB <= 0 at one or more weights;
KILL = any of ECE, slope, bias fails. Also reported (not bars): paired standalone gain vs consensus, per-fold values,
played-only bias, bias 95% interval, executable grade vs the open (fire if calibrated p minus (open fair p + 0.01) >= 0.025,
open fair p in [0.15, 0.85], over, under and both; flat stake; date-cluster interval), which can show no edge and a
KILL/PARTIAL is a valid result. Caveats fixed now: the AN consensus is a single aggregated quote (not a POWER-devig across
independent books and no K>=3 flag exists), thin sample (about 1.7k to 4.1k player-games per fold), main line only.
The bias bar has sampling noise of roughly +-0.6pp at this n; the 95% interval is reported next to the point value and the
verdict uses the point value, as in MOD-23.

## Probability-only grade (all four stats; the only grade for steals and blocks)

Population: the outcome-only rung grid on the three test folds. Bars: pooled ECE < 0.028; slope in [0.85, 1.15];
|bias| < 1.25pp; paired log-loss gain over the flat prior with LB > 0 (game-cluster, 1.25th percentile).
Label on pass: PROBABILITY-ONLY PASS (price bar UNGRADEABLE); on fail: PROBABILITY-ONLY FAIL. A probability-only pass is
a calibration/accuracy result, NOT an edge, and says nothing about price. Reported: per-line and per-fold tables,
raw-vs-calibrated, dispersion audit (IQR of p at the median grid line, model vs flat; not a bar).

## Multiple testing

Registered variants: 2 per stat (8 total), one selected per stat on the dev split before test; the test folds are touched
once per stat. Lower bounds use the 1.25th percentile (alpha 0.05 over 4 stats). If any variant beyond these is run,
it is reported as EXPLORATORY with the total variant count stated and is not eligible for a verdict.

## Not in scope

No serving code, no GCS writes, no orders, no deploys. The AN milestone ladders (assists_milestone_Nplus etc.) are
one-sided over prices and are not part of the grade. Steals/blocks forward price capture is listed as the next step, not
built here.

---

# ADDENDUM 1 (written Dec 23, after the registered run; the registered results stay the registered verdicts)

## What happened

1. IMPLEMENTATION DEFECT, found and fixed before any registered number was final: the first data build returned NaN
   pre-game features on every DNP row (cumsum over NaN), silently dropping all DNP rows from the outcome-only grid. Fixed in
   build_data.py (zero-filled cumulative sums), data and models rebuilt; the first run's numbers were discarded. No design
   or bar change. This is a bug rerun, not a variant.
2. Registered run (8 candidates, test touched once per stat): steals PROBABILITY-ONLY PASS, blocks PROBABILITY-ONLY PASS,
   assists KILL, threes KILL (Tier-2 prongs failed by a wide margin: bias -14.4pp and -10.5pp).
3. Diagnosis (descriptive, before E1 below): the registered outcome-only grid includes DNP rows with y = 0 (MOD-23's
   convention). On that grid, **29.0% of player-games with expected minutes >= 15 are DNP rows**, against **0.4%** DNP among
   AN-priced player-games (books void DNP and post props on players who are expected to play), while the model's mean DNP
   mass on the grid is only 9.5% (injured or inactive players keep a high trailing expected-minutes value). The
   registered Platt layer therefore deflates every probability to absorb unforecastable absences that do not exist in the
   priced population. This is a design flaw in my registered calibration population, not a model-skill measurement. It
   also contaminates the steals/blocks probability-only populations (29% structural zeros), so their registered PASS is
   reported with that caveat.

## E1 (exploratory, registered here before it is run)

E1 = the same models and the same code path, conditional on playing: the grid and the calibration pool use played player-games
only (minutes > 0); the DNP mass is dropped from the raw probability (P(count > line | plays)); priced rows are played-only
(a voided DNP bet is not a bet); everything else (A/B selection on 2023-24, flat-prior baseline, folds, bars, blend weights,
executable rule) unchanged. Run for all four stats.
- Variant count: 8 registered + 4 E1 = 12. Multiple-testing penalty for E1: Bonferroni over 12 (alpha 0.05/12), i.e. every
  E1 lower bound is the 0.4th bootstrap percentile with 1,000 draws (vs the 1.25th with 400 for the registered run).
- E1 cannot overturn the registered label. It is reported as "EXPLORATORY E1 <label> (12 variants, penalty applied)" next to the
  registered label. Nothing about E1 is selectable after seeing it: this is the one and only follow-up run.
- Additional descriptive (non-bar) items added to the executable grade in both modes: ROI at the QUOTED open price (vig
  included: the AN over/under implied probabilities as published) next to the registered fair-plus-1pp cost rule, and a
  blanket "bet every under / every over at the open" baseline, so a model "edge" can be separated from a market-wide
  under effect and from the cost-rule generosity (AN opener hold is 6-9% vs the 1pp cost the registered rule assumes).
