# MOD-BLK-v1 (MOD-15) - Build Report

Built: Dec 2, 2026. Lane: `mod-blk-v1`. Code: `code/build.py`. Outputs:
`outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per player-game per line),
`outputs/joined_priced_rows.parquet`, `outputs/build.log`.
Shadow output only; nothing served, wired, or armed; no desk or fleet
process touched; WORKSTREAMS.md not edited (coordinator updates the
registry).

## Verdict up top

**PARTIAL. The model is the best calibrated probability in the count
family so far and passes all four probability bars with room to spare,
but the blend witness weight lands at c* = 0.11 against a 0.15 bar, so
the lane does not clear the full gate set and is not rounded up.**

On the strict out-of-time holdout (games on or after 2024-10-01,
n = 34,035 player-games with expected minutes at least 20), the shipped
model (spread-shrunk priors means, measured blocks dispersion, per-line
Beta calibration; the opponent FGA context term was tested and not
adopted) posts pooled log loss 0.3470, calibration slope 0.997 (bar
[0.85, 1.15]), ECE 0.0025 (bar < 0.028), bias -0.04pp (bar under
1.25pp absolute), and dispersion audit IQR 0.233 at line 0.5 (bar at
least 0.16, the higher floor this market carries). Unlike steals, there
is no holdout era drift: bias by season is +0.08pp in 2024-25 and
-0.16pp in 2025-26. Count dispersion reads kappa = 0.961, close to the
fitted Negative Binomial variance.

The one failure is on the price side. Against the BestBook consensus on
K>=3 priced holdout lines, the optimal blend weight is c* = 0.11 with
game-cluster bootstrap P(c* > 0) = 0.988 on n = 14,638 lines (bar:
c* at least 0.15, P at least 0.90, n at least 500). The weight is
significantly positive and the blend does beat consensus alone (log
loss 0.64471 vs 0.64494), but the model earns a smaller share of the
blend than the bar requires. Against the flat-prior artifact this lane
replaces, the shipped model improves priced log loss by 0.0965 plus or
minus 0.0042 paired on the same K>=3 set, the largest flat-prior gap in
the family, because the blocks flat prior is nearly information-free
(priced slope 0.03).

## Headline grades (holdout on or after 2024-10-01, expected minutes at least 20, n = 34,035)

### Probability grade by line (shipped variant: main model, own Beta calibration)

| line | base rate | log loss | slope | ECE | bias |
|---|---|---|---|---|---|
| 0.5 | 36.9% | 0.5980 | 1.012 | 0.0088 | -0.05pp |
| 1.5 | 11.9% | 0.3099 | 1.004 | 0.0027 | +0.04pp |
| 2.5 | 4.0% | 0.1331 | 0.966 | 0.0014 | -0.11pp |
| pooled | 17.6% | 0.3470 | 0.997 | 0.0025 | -0.04pp |

Raw (uncalibrated) pooled reference: log loss 0.3473, slope 1.040,
ECE 0.0047, bias +0.42pp. Count dispersion audit: kappa = 0.961
(realized count variance runs about 4% below the fitted Negative
Binomial variance; the fitted dispersion is, if anything, slightly
conservative).

### Price grade (priced holdout rows joined and outcome-validated)

| set | model cal | consensus | flat prior |
|---|---|---|---|
| all lines, n = 35,237 | LL 0.6078, slope 0.873, ECE 0.0145, bias -0.98pp | LL 0.5948, slope 0.915, ECE 0.0129, bias +0.74pp | LL 0.6882, slope -0.010 |
| K>=3 only, n = 14,638 | LL 0.6613, slope 0.748, ECE 0.0406, bias -3.06pp | LL 0.6449, slope 0.926, ECE 0.0116, bias +0.76pp | LL 0.7578, slope 0.035 |

The model does not beat consensus standalone on priced rows; it earns
its keep inside the blend (below). The priced population is
book-selected and its slope reads lower (0.75 on K>=3, 0.87 on all
priced lines) than the full population slope (1.00); both numbers are
reported, neither is hidden.

### Blend witness (K>=3 priced holdout, n = 14,638)

p(c) = (1 - c) * consensus + c * model. c* = 0.11, bootstrap mean
0.108, P(c* > 0) = 0.988 (B = 1,000 game-cluster resamples). Log loss
at c*: 0.64471, vs consensus alone 0.64494 and model alone 0.66128.

## Bar-by-bar check

| bar | threshold | shipped value | result |
|---|---|---|---|
| ECE (pooled population) | < 0.028 | 0.0025 | PASS |
| calibration slope (pooled population) | [0.85, 1.15] | 0.997 | PASS |
| bias (pooled population) | under 1.25pp absolute | -0.04pp | PASS |
| dispersion audit IQR(p at L = 0.5) | at least 0.16 | 0.233 | PASS |
| blend witness | c* at least 0.15, P(c*>0) at least 0.90, n at least 500 | c* 0.11, P 0.988, n 14,638 | FAIL |

Dispersion audit detail: IQR at line 0.5 is 0.236 raw, 0.233 for the
shipped calibrated model, 0.235 for the unadopted opponent-context
variant. Every variant clears the 0.16 floor by a wide margin; blocks
priors carry genuine per-player variance and the likelihood does not
need to compress it away.

## Kill-ledger row

{slot: blocks, baseline_LL: 0.75781, treatment_LL: 0.66128,
paired_SE: 0.00420, slope_before: 0.035, slope_after: 0.748, verdict:
PARTIAL}. Saved in `outputs/kill_ledger_row.json`. The baseline is the
flat-prior model (every player's rate set to the population rate
r_pop through the same minutes mixture and dispersion machinery),
which is the artifact this market was held under; the treatment is
the shipped calibrated model. Baseline and treatment log losses and
slopes are on the K>=3 priced holdout set (n = 14,638), paired by
game-cluster bootstrap: the shipped model beats the flat prior by
0.0965 plus or minus 0.0042 log loss per row.

## The model

- **Mean repair**: `rate_used = r_pop + s * (blk36_mu - r_pop)` with
  r_pop = 0.7388 blocks per 36 (fit-window exposure-weighted mean of
  the priors v2 posterior means) and s = 0.765 estimated by Negative
  Binomial count likelihood on fit-window player-games only (55,665
  rows with exposure above 0). Blocks priors need a moderate spread
  shrink, between the assists/threes lanes (s near 0.90) and steals
  (s = 0.50); the five out-of-fold refits agree (s between 0.76 and
  0.77).
- **Dispersion**: base alpha measured on the fit window at 0.075, not
  imported. Per-row alpha_eff adds the priors posterior rate variance
  exactly as in the sibling builds (`alpha_eff = alpha + s^2 *
  Var(rate) / rate^2`, clipped). Because block rates are low, the
  posterior term is large: mean alpha_eff on the holdout is 0.316.
  Kappa 0.961 says the resulting dispersion is well matched.
- **Zero-inflation test (ruling floated ZINB; not adopted)**: at the
  fitted (s, alpha, gamma), the extra-zero probability was profiled
  over pi in [0, 0.30]. The profile optimum is pi = 0.00 with a fit
  log likelihood gain of 0.0 over the plain Negative Binomial. The
  NB already generates the observed zero mass at these rates, so the
  shipped distribution is the plain compound minutes mixture times
  Negative Binomial, and the comparison is recorded in
  `fitted_params.json` under `zinb`.
- **Exposure**: the full T2 minutes mixture (competitive, blowout, OT
  regimes plus the foul branch, regime weights scaled by 1 - p_foul),
  integrated by 9-point Gauss-Hermite quadrature per component, never
  point minutes. Foul throttling enters through the T2 foul branch
  rather than a separate foul-rate multiplier, as in the steals lane.
- **Opponent context (ablation, not adopted)**: leak-safe opponent
  team FGA volume from duck02 team aggregates. Each team's field goal
  attempts per possession over strictly prior games, shrunk toward
  the fit-window league rate (0.8913 per possession) with a 1,500
  possession prior, enters as a rate multiplier exp(gamma * z) with
  gamma = 1.60 fit on the fit window (fit log likelihood gain +12.9).
  The term is weak because FGA per possession barely varies across
  teams (z standard deviation 0.014). Holdout paired, calibrated
  against calibrated, game-cluster bootstrap: pooled -0.00004 plus or
  minus 0.00005, with no line beyond 1.96 SE. It fails the adoption
  rule, so the shipped model is the main model without it; the
  context variant is retained in every output for comparison.
- **Calibration**: out-of-fold Beta (logit-linear) per line, fit on
  fit-window rows only. Five game folds; within each fold (s, alpha,
  gamma) are refit on the other folds and the held fold's raw
  probabilities are computed from those refits, so the calibration
  training predictions are genuinely out-of-fold. Each variant (main,
  opponent-context) is calibrated on its own OOF predictions and
  graded with its own Beta. Donor: 33,593 fit-window player-games with
  expected minutes at least 20. Fitted Betas are near identity at
  lines 0.5 and 1.5 (slopes 1.00 and 1.10) and steeper at 2.5 (slope
  1.16, intercept 0.34), where the raw model slightly underprices the
  tail.
- **All rungs**: every line in both grading frames (0.5, 1.5, 2.5 on
  the population frame; every rung in the priced frame, including the
  integer and 3.5 lines, which map to their event-equivalent fitted
  line for calibration) is priced from the same fitted count
  distribution.

## Data and bridge accounting

Universe: priors_v2 snapshots joined with the T2 minutes mixture and
DUCK-02 repaired player-games on (game_id, person_id), 112,345 rows.
Quarantine-manifest rows excluded (570). Priors snapshots whose
last_update_date was not strictly before game_date: 0 in this lane,
and the strict out-of-time rule is asserted on every retained row.
Splits: fit window game_date before 2024-10-01 (max 2024-06-17),
holdout on or after 2024-10-01 (min 2024-10-22), asserted in code.
Outcomes (blk) come from DUCK-02 only.

Priced join: `backtest-frame/nba_prices_blocks.parquet` carries
78,110 rungs. 13,105 rows have no duck_person_id or no realized
outcome and are unusable for grading, leaving 65,005 eligible rows.
Join on duck_person_id plus date (frame et_date against duck02
game_date), validated on realized block counts equal to DUCK-02 blk:
64,602 of 65,005 joined (99.4%), every one at date shift 0, so no
date-offset handling was needed; the 403 unjoined eligible rows are
priced rows with no matching DUCK-02 player-game. Every joined row is
outcome-validated by construction (the sibling validated-join
precedent), and ambiguous multi-matches would have been dropped (none
occurred at shift 0).

## Declared deviations

1. **Rim/jumper channel split NOT built.** The ruling's design prices
   blocks against opponent rim FGA and jumper FGA as separate
   channels (over 84% of blocks occur on shots within 8 feet). The
   blocker is the same identity bridge the steals lane verified: the
   PBP files under `mod-tps-v1/data/play_by_play_*.parquet` use ESPN
   athlete ids and ESPN game ids, DUCK-02 uses NBA person_id and NBA
   game_id, and the two id spaces do not bridge from this lane's
   inputs. Priors_v2 carries no channel split either, so leak-safe
   pre-game channel rates cannot be constructed without a new
   name-based bridge build. Per the brief's instruction not to sink
   the build into a fragile bridge, the total-rate model was fit and
   the decomposition is declared here as the named first upgrade if a
   bridge lands.
2. **Target operationalization.** The ruling's target is blocks per
   opponent on-court rim and jumper FGA. The shipped machinery prices
   counts from the per-36 priors rate through the minutes mixture
   (the program's sanctioned form in the sibling lanes); opponent
   shot-volume context was tested through the FGA multiplier ablation
   rather than a per-attempt exposure rescale, and did not earn
   adoption.
3. **Lone-big lineup anchor indicator NOT built.** The ruling's
   structural feature (a backup big becoming the sole rim protector
   when the starting center is out, worth a large per-minute block
   rate surge) needs lineup and injury-PDF inputs outside this lane's
   sanctioned data (duck02 outcomes plus priors_v2 and T2 pre-game
   tables). It is the second named upgrade; the minutes mixture
   already prices the extra minutes such a player gets, only the
   per-minute rate surge is unmodeled.
4. **Foul-trouble hazard covariate** enters through the T2 mixture's
   foul branch (foul-driven minutes loss) instead of a separate
   per-36 foul-rate multiplier crossed with opponent free-throw
   drawing rate, as in the steals lane.

## Data-defect notes

- **Priced frame coverage.** 13,105 of 78,110 rungs (16.8%) carry no
  player bridge or no realized outcome. This is the same defect class
  the steals frame showed (13,724 of 81,442, 16.9%), at nearly the
  same rate, which points to a shared upstream extraction gap rather
  than a blocks-specific problem. The blend witness is unaffected in
  size (n = 14,638 K>=3 holdout lines against a 500 bar) but the
  missing sixth of the frame is worth fixing upstream once for all
  markets.
- **Priced-population slope compression.** The model's slope on
  priced holdout rows (0.87 all lines, 0.75 on K>=3) is below its
  full-population slope (1.00), and its priced bias (-3.06pp on K>=3)
  is far from its population bias (-0.04pp). Books price a selected
  slice (rotation regulars at low lines), and on that slice the model
  runs hot while consensus runs cold; the blend arbitrates the two.
  Anyone quoting the population slope for priced use would be
  overstating the model.
- **Opponent FGA context has almost no variance.** FGA per possession
  varies so little across teams (z standard deviation 0.014) that no
  multiplier on it can carry real signal; the fitted gamma of 1.60
  looks large only because z is tiny. A pace-inclusive volume measure
  (opponent FGA per game, or rim-attempt share if a bridge lands) is
  the version of this feature worth retesting.
- **Kappa 0.961.** Realized count variance runs about 4% below the
  fitted dispersion. Not a bar in this lane, recorded because the
  sibling lanes watch it; the fitted tails are slightly conservative,
  which is the safe direction for a shadow probability.

## What changed during the build (process record)

- No rerun was needed. The single shipped run (`build.log`) already
  implements per-variant out-of-fold calibration (each variant's Beta
  fit on its own OOF predictions, with gamma refit inside each fold),
  the corrected protocol the steals lane arrived at on its second
  run.
- Fold refits were stable throughout (s 0.76 to 0.77, alpha 0.065 to
  0.080, gamma 1.60 in every fold), so no parameter rests on one lucky
  split.
- The zero-inflation comparison the ruling asked for was run as part
  of the single build and is recorded in `fitted_params.json`: pi
  profiled to 0.00, likelihood gain 0.0, ZINB not adopted.
- Memory discipline: parquet read in slim column sets, mixture
  integration row-vectorized, no full-universe draws matrix. Peak RSS
  414 MB, inside the envelope.

## Race recommendation

Enter MOD-BLK-v1 in shadow as a blend witness at roughly the measured
c* weight (0.11) against consensus, and as a standalone probability
for population-side research use, where it passes every bar the
program sets (ECE 0.0025, slope 0.997, bias -0.04pp, dispersion IQR
0.233 against a 0.16 floor). It should not be quoted at the 0.15 blend
share the bar wanted: the priced slice is where it is weakest (slope
0.75, bias -3.06pp on K>=3), and the honest weight is the measured
one. The ruling's liquidity gate (the Dec 15 Prop Liquidity Recorder
read on Kalshi blocks depth and fee drag) still applies before any
execution use. The two named upgrades, in order: (1) build the
ESPN-to-NBA identity bridge and fit the rim and jumper channels,
which is where the ruling locates most of the remaining signal and
would also give the opponent context term a real variable to work
with; (2) add the lone-big lineup anchor indicator from injury and
lineup inputs, the one structural rate surge the current model
cannot see.
