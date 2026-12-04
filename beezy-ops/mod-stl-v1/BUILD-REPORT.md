# MOD-STL-v1 (MOD-14) - Build Report

Built: Dec 2, 2026. Lane: `mod-stl-v1`. Code: `code/build.py`. Outputs:
`outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per player-game per line),
`outputs/joined_priced_rows.parquet`, `outputs/build2.log` (the shipped
run; `build.log` is the superseded first run, see process record).
Shadow output only; nothing served, wired, or armed; no desk or fleet
process touched; WORKSTREAMS.md not edited (coordinator updates the
registry).

## Verdict up top

**PARTIAL. The model carries real, price-relevant signal and passes
the blend witness decisively, but it fails two of the five bars and is
not deployable as a standalone probability: the pooled holdout bias is
-1.65pp against a 1.25pp cap, and the mandatory dispersion audit reads
IQR 0.134 at line 0.5 against a 0.14 floor.**

On the strict out-of-time holdout (games on or after 2024-10-01,
n = 34,035 player-games with expected minutes at least 20), the shipped
model (spread-shrunk priors means, measured steals dispersion,
opponent turnover context, per-line Beta calibration) posts pooled log
loss 0.4957, calibration slope 0.980 (bar [0.85, 1.15]), and ECE 0.0165
(bar < 0.028). The blend witness against the BestBook consensus on
K>=3 priced holdout lines is the strongest result in the lane: optimal
blend weight c* = 0.26 with game-cluster bootstrap P(c* > 0) = 1.000
on n = 17,969 lines (bar: c* at least 0.15, P at least 0.90, n at
least 600), and the blend beats consensus alone (log loss 0.67065 vs
0.67164). Against the flat-prior artifact this lane replaces, the
shipped model improves priced log loss by 0.0248 ± 0.0015 paired.

The two failures are honest and structural. First, level drift: the
model overpredicts steal overs by 1.6pp in 2024-25 and 1.7pp in
2025-26, a stable era shift between the fit window and the holdout
that fit-window calibration cannot remove by construction (the raw,
uncalibrated model is already -1.31pp pooled). Second, dispersion:
the count likelihood chooses a heavy spread shrink on the priors means
(s = 0.50), which is the right repair for log loss but compresses the
line-0.5 probability spread to an IQR of 0.134, just under the audit
floor the ruling set precisely to keep a compressed model from passing
on a cosmetic slope. Both failures are marginal in size and neither is
rounded up.

## Headline grades (holdout on or after 2024-10-01, expected minutes at least 20, n = 34,035)

### Probability grade by line (shipped variant: opponent-context model, own Beta calibration)

| line | base rate | log loss | slope | ECE | bias |
|---|---|---|---|---|---|
| 0.5 | 58.5% | 0.6600 | 1.029 | 0.0205 | -2.05pp |
| 1.5 | 25.2% | 0.5451 | 0.937 | 0.0187 | -1.87pp |
| 2.5 | 8.7% | 0.2821 | 0.984 | 0.0103 | -1.03pp |
| pooled | 30.8% | 0.4957 | 0.980 | 0.0165 | -1.65pp |

Raw (uncalibrated) pooled reference: log loss 0.4961, slope 0.982,
ECE 0.0131, bias -1.31pp. Count dispersion audit: kappa = 1.102
(realized count variance runs about 10% above the fitted Negative
Binomial variance; mild underdispersion remains in the tails).

### Price grade (priced holdout rows joined and outcome-validated)

| set | model cal | consensus | flat prior |
|---|---|---|---|
| all lines, n = 37,410 | LL 0.6772 | LL 0.6714 | LL 0.6964 |
| K>=3 only, n = 17,969 | LL 0.6793, slope 0.717, ECE 0.0352, bias -3.33pp | LL 0.6716, slope 0.942, ECE 0.0185, bias +1.85pp | LL 0.7041, slope 0.439 |

The model does not beat consensus standalone on priced rows; it earns
its keep inside the blend (below). The priced population is
book-selected and its slope reads lower (0.72) than the full
population slope (0.98); both numbers are reported, neither is hidden.

### Blend witness (K>=3 priced holdout, n = 17,969)

p(c) = (1 - c) * consensus + c * model. c* = 0.26, bootstrap mean
0.259, P(c* > 0) = 1.000 (B = 1,000 game-cluster resamples). Log loss
at c*: 0.67065, vs consensus alone 0.67164 and model alone 0.67930.

## Bar-by-bar check

| bar | threshold | shipped value | result |
|---|---|---|---|
| ECE (pooled population) | < 0.028 | 0.0165 | PASS |
| calibration slope (pooled population) | [0.85, 1.15] | 0.980 | PASS |
| bias (pooled population) | under 1.25pp absolute | -1.65pp | FAIL |
| dispersion audit IQR(p at L = 0.5) | at least 0.14 | 0.134 | FAIL |
| blend witness | c* at least 0.15, P(c*>0) at least 0.90, n at least 600 | c* 0.26, P 1.000, n 17,969 | PASS |

Dispersion audit detail: IQR at line 0.5 is 0.136 raw, 0.132 for the
main model calibrated, 0.134 shipped. No variant clears 0.14.

## Kill-ledger row

{slot: steals, baseline_LL: 0.70414, treatment_LL: 0.67930,
paired_SE: 0.00151, slope_before: 0.439, slope_after: 0.717, verdict:
PARTIAL}. Saved in `outputs/kill_ledger_row.json`. The baseline is the
flat-prior model (every player's rate set to the population rate
r_pop through the same minutes mixture and dispersion machinery),
which is the artifact whose cosmetic 1.07 slope put this market on
HOLD; the treatment is the shipped calibrated model. Baseline and
treatment log losses and slopes are on the K>=3 priced holdout set
(n = 17,969), paired by game-cluster bootstrap: the shipped model
beats the flat prior by 0.0248 ± 0.0015 log loss per row.

## The model

- **Mean repair**: `rate_used = r_pop + s * (stl36_mu - r_pop)` with
  r_pop = 1.1015 steals per 36 (fit-window exposure-weighted mean of
  the priors v2 posterior means) and s = 0.500 estimated by Negative
  Binomial count likelihood on fit-window player-games only
  (55,665 rows with exposure above 0). Steals priors are far more
  over-spread than assists or threes (both chose s near 0.90 in their
  lanes); the likelihood halves the spread here, and the five
  out-of-fold refits agree (s between 0.495 and 0.515).
- **Dispersion**: base alpha measured on the fit window at 0.025, not
  imported. The ruling's 0.14 prior guess is rejected by the fit
  likelihood (fit log likelihood at alpha 0.14 is 82 points worse than
  at 0.025, holding s at its estimate). The guess conflates two terms:
  per-row alpha_eff adds the priors posterior rate variance exactly as
  in MOD-AST-v2 (`alpha_eff = alpha + s^2 * Var(rate) / rate^2`,
  clipped), and that posterior term does most of the work for steals;
  mean alpha_eff on the holdout is 0.061.
- **Exposure**: the full T2 minutes mixture (competitive, blowout, OT
  regimes plus the foul branch, regime weights scaled by 1 - p_foul),
  integrated by 9-point Gauss-Hermite quadrature per component, never
  point minutes. Foul throttling enters through the T2 foul branch
  rather than a separate foul-rate multiplier.
- **Opponent context (ablation, adopted)**: leak-safe opponent team
  turnover proneness from duck02 team aggregates. Each team's
  turnovers per possession over strictly prior games, shrunk toward
  the fit-window league rate (0.1318 per possession) with a 1,500
  possession prior, enters as a rate multiplier exp(gamma * z) with
  gamma = 0.76 fit on the fit window (fit log likelihood gain +39.6).
  Holdout paired, calibrated against calibrated, game-cluster
  bootstrap: -0.00042 ± 0.00016 at line 0.5, -0.00074 ± 0.00019 at
  1.5, -0.00051 ± 0.00016 at 2.5, pooled -0.00055 ± 0.00013. Adopted
  on the pre-set rule (paired win beyond 1.96 SE) and shipped; the
  main model without it is retained in every output for comparison.
- **Calibration**: out-of-fold Beta (logit-linear) per line, fit on
  fit-window rows only. Five game folds; within each fold (s, alpha,
  gamma) are refit on the other folds and the held fold's raw
  probabilities are computed from those refits, so the calibration
  training predictions are genuinely out-of-fold. Each variant (main,
  opponent-context) is calibrated on its own OOF predictions and
  graded with its own Beta. Donor: 33,593 fit-window player-games with
  expected minutes at least 20. Fitted Betas are near identity (slopes
  0.97 to 1.04), which is why calibration cannot and does not fix the
  holdout level drift.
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
Outcomes (stl) come from DUCK-02 only.

Priced join: `backtest-frame/nba_prices_steals.parquet` carries
81,442 rungs. 13,724 rows have no duck_person_id and no realized
outcome and are unusable for grading, leaving 67,718 eligible rows.
Join on duck_person_id plus date (frame et_date against duck02
game_date), validated on realized steal counts equal to DUCK-02 stl:
67,259 of 67,718 joined (99.3%), every one at date shift 0, so no
date-offset handling was needed; the 459 unjoined eligible rows are
priced rows with no matching DUCK-02 player-game. Every joined row is
outcome-validated by construction (the AST build's validated-join
precedent), and ambiguous multi-matches would have been dropped (none
occurred at shift 0).

## Declared deviations

1. **Channel decomposition (bad-pass vs lost-ball) NOT built.** The
   PBP text supports attribution: in the 2024 file, turnover rows
   carry structured type text, the stealer is named in the event text
   and in athlete_name_2, and bad-pass steals (12,276) plus lost-ball
   steals (7,273) sum exactly to all steal events (19,549). The
   blocker is identity bridging, not text quality: the PBP files use
   ESPN athlete ids and ESPN game ids, DUCK-02 uses NBA person_id and
   NBA game_id, and the two id spaces have zero overlap (verified
   directly). Priors_v2 carries no channel split either, so leak-safe
   pre-game channel rates cannot be constructed from this lane's
   inputs without a new name-based bridge build. Per the brief's
   instruction not to sink the build into a fragile bridge, the
   total-rate model was fit and the decomposition is declared here as
   the named first upgrade if a bridge lands.
2. **Target operationalization.** The ruling's target is steals per
   100 opponent on-court possessions. The shipped machinery prices
   counts from the per-36 priors rate through the minutes mixture
   (the program's sanctioned form in the sibling lanes); opponent
   possession context enters through the adopted turnover-proneness
   multiplier rather than a per-possession exposure rescale.
3. **Foul-throttling covariate** enters through the T2 mixture's foul
   branch (foul-driven minutes loss) instead of a separate per-36
   foul-rate multiplier on the steal rate.

## Data-defect notes

- **Holdout era level drift (the bias failure).** Steal
  over-probabilities run hot in both holdout seasons (-1.6pp in
  2024-25, -1.7pp in 2025-26, shipped variant). The drift is in the
  raw model already (-1.31pp pooled), so it is a property of the
  priors means against the holdout era, not of the calibration layer.
  A level correction would require fitting on holdout-era outcomes,
  which the protocol forbids; the honest fix is the next fit-window
  roll.
- **Priced frame coverage.** 13,724 of 81,442 rungs (16.9%) carry no
  player bridge and no realized outcome. The blend witness is
  unaffected in size (n = 17,969 K>=3 holdout lines against a 600 bar)
  but the missing sixth of the frame is a frame defect worth fixing
  upstream.
- **Priced-population slope compression.** The model's slope on
  priced holdout rows (0.72) is far below its full-population slope
  (0.98). Books price a selected slice (heavily line 0.5, rotation
  regulars), and on that slice the model adds blend value without
  being well calibrated standalone. Anyone quoting the population
  slope for priced use would be overstating the model.
- **Kappa 1.102.** Realized count variance exceeds the fitted
  dispersion by about 10%. Not a bar in this lane, recorded because
  the sibling lanes watch it; the upper tail (4+ steal games) is
  where the remaining dispersion lives.

## What changed during the build (process record)

- The first run graded the opponent-context variant with the main
  model's Beta calibration. Caught on review before any number was
  reported: calibration belongs to the shipped variant. The build was
  rerun with per-variant out-of-fold calibration (each variant's Beta
  fit on its own OOF predictions, with gamma refit inside each fold).
  All numbers in this report are from the rerun (`build2.log`). The
  correction moved pooled shipped bias from -1.28pp to -1.65pp, i.e.
  against the model; the bias bar fails under either accounting.
- Fold refits were stable throughout (s 0.495 to 0.515, alpha 0.015
  to 0.030, gamma 0.74 to 0.82), so no parameter rests on one lucky
  split.
- Memory discipline: parquet read in slim column sets, mixture
  integration row-vectorized, no full-universe draws matrix. Peak RSS
  418 MB, inside the envelope.

## Race recommendation

Enter MOD-STL-v1 in shadow as a blend witness only, at roughly the
measured c* weight (0.26) against consensus, never as a standalone
steals probability: the two failed bars (bias, dispersion audit) are
exactly the bars that protect standalone use, and the priced-frame
slope (0.72) says the same thing from the price side. The ruling's
liquidity gate (the Dec 15 Prop Liquidity Recorder read on Kalshi
steals fee drag) still applies before any execution use. The two
named upgrades, in order: (1) roll the fit window forward so the
calibration era matches the deployment era, which is the only
protocol-clean fix for the level drift; (2) build the ESPN-to-NBA
identity bridge and fit the bad-pass and lost-ball channels, which is
the remaining source of genuine feature variance the dispersion audit
is asking for.
