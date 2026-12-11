# Stage-1 Dispersion Patch: NBA Assists and Threes — Build Report

Ruling: RUL-20261201-B, Pull-Forward 1 (Stage-1 dispersion and minutes-convolution patch, ahead of the Dec 7-8 structural refits).
Built: Dec 1, 2026. Lane: refit program, light slot.
Code: `stage1_patch.py` in this directory. Outputs: `outputs/metrics.json`, `outputs/holdout_graded.parquet`, `outputs/minutes_residuals.parquet`, `outputs/minutes_variance_by_band.csv`.

## Verdict up top

The patch as specified (minutes convolution plus a two-parameter calibration layer) does move both holdout calibration slopes into the target band [0.85, 1.15]: assists 0.29 to 0.91, threes 0.61 to 0.89, with ECE cut roughly six-fold and real log-loss gains. But the two halves of the patch do very different amounts of work, and the measurement says the convolution half is aimed at the wrong problem:

- The calibration layer does nearly all of it. Fitted on the fit window only, it carries both families into the band by itself.
- The minutes convolution alone moves the slopes only partway (assists 0.29 to 0.36, threes 0.61 to 0.70) and measurably overshoots the count dispersion: it makes each row's distribution wider than the realized counts justify.
- The reason is visible in the dispersion ratio. Before any patch, kappa is 1.13 (assists) and 1.04 (threes): the shipped per-row count distributions are already close to right-sized against outcomes. There is no large block of missing within-row dispersion for a convolution to add. The slope failure lives in the spread of the means across rows (the model's player and game means vary more than outcomes support), which is a between-row problem. A logit-spread shrink fixes it; wider count distributions only blunt it.

Per the ruling this patch earns no live weight by itself. The numbers below are the program record for the Dec 7-8 refits, and they point those refits at shrinking the means themselves (player-rate shrinkage toward priors), with the calibration layer kept as a serving-time wrapper.

## What was used (and what was not found)

The original out-of-fold arrays behind the Nov 24 audit (the board snapshots and masters staged in /tmp at the time) no longer exist; /tmp was wiped. What does exist, and what this patch is built on, is the RES-07 walk-forward replay store at `~/workspace/beezy/res07-work/out/nba/priced.parquet`: the serving engine replayed over historical BettingPros consensus lines using only data dated before each game, with the model's mean, its over probability at the market line, the actual stat, and the outcome on every row. The variant used is the shipped engine with no oracle absence information (ship_noabs), the honest no-leak variant. Assists: 76,268 rows; threes: 66,646 rows; Oct 2021 to Jun 2026. Minutes come from `~/workspace/beezy/nba05-work/player_boxscores_master.csv` (320,839 player-games).

Because the row universe and window differ from the Nov 24 live-board audit, the raw baselines here (slope 0.29 assists, 0.61 threes) are not the audit's 0.45 and 0.50. The direction and the diagnosis agree; the exact levels are sample-dependent. Every before/after comparison below is on identical rows, so the deltas are clean.

Predicted minutes were reconstructed the way the engine forms them: an exponentially weighted average (halflife 8 games) over the player's last 20 prior played games, minimum 4 prior games. That produced 197,891 player-game residuals; 80.0% of priced rows matched a residual on player, team, and date.

## The minutes evidence

EWM minutes predictions are nearly unbiased on average (mean relative error +1.6%) but noisy, and the noise is concentrated in low-minute players:

| Predicted minutes band | n (fit window) | Relative variance of actual vs predicted |
|---|---|---|
| Under 15 | 30,034 | 0.736 |
| 15 to 25 | 45,770 | 0.140 |
| 25 to 32 | 35,522 | 0.049 |
| 32 and up | 22,759 | 0.028 |
| Pooled | 134,085 | 0.230 |

A single pooled convolution therefore over-widens starter rows (the bulk of the prop market) by roughly eight times their actual minutes noise. The band-aware variant below uses each row's own band.

## Method in brief

Windows are strictly out-of-time: fit window is dates before Oct 1, 2024; the holdout is Oct 1, 2024 onward (assists n = 34,324; threes n = 32,571). The calibration layer and every pooled quantity were estimated on the fit window only.

Base dispersion: the shipped probabilities' effective NegBin dispersion was recovered two ways. Direct inversion of (mean, probability, line) triples succeeds on only a small share of sampled rows (96 of 6,000 assists, 13 of 6,000 threes), so the stored pairs are mostly not an exact NegBin tail at the stored mean; a grid fit that best reproduces the shipped probabilities gives alpha 0.08 (assists) and 0.13 (threes), corroborated by the inversion medians on the rows that do invert (0.080 and 0.114). The grid-fit values are the patch's base.

Variants graded on the same holdout rows:
- raw: the shipped probabilities, untouched.
- conv_full: NegBin dispersion raised by the pooled minutes relative variance (+0.230).
- conv_band: dispersion raised by the row's own minutes-band variance.
- conv_short: dispersion raised by the fit-window shortfall between the counts' total dispersion against the pregame mean and the shipped alpha. That shortfall measured zero for both families (fit-window total dispersion 0.060 and 0.092 vs shipped alpha 0.08 and 0.13), so this variant is a no-op and is reported as such.
- *_cal: the same variant plus the two-parameter Platt layer on the log-odds, fit on the fit window.

Metrics: calibration slope and intercept from logistic recalibration (the Nov 24 audit's method), ECE in 10 equal-mass bins, log loss, Brier, and the count dispersion ratio kappa (1.00 means the distribution's width matches realized counts).

## Before and after

### Assists (holdout n = 34,324)

| Variant | Slope | ECE | Log loss | Kappa |
|---|---|---|---|---|
| Raw shipped | 0.291 | 0.0631 | 0.7087 | 1.128 |
| Convolution, pooled | 0.361 | 0.0621 | 0.7056 | 0.775 |
| Convolution, banded | 0.332 | 0.0603 | 0.7056 | 0.926 |
| Convolution, shortfall | 0.290 | 0.0633 | 0.7088 | 1.128 |
| Raw + calibration layer | 0.902 | 0.0102 | 0.6894 | 1.128 |
| Pooled conv + layer | 0.889 | 0.0107 | 0.6893 | 0.775 |
| Banded conv + layer | 0.914 | 0.0097 | 0.6892 | 0.926 |

### Threes (holdout n = 32,571)

| Variant | Slope | ECE | Log loss | Kappa |
|---|---|---|---|---|
| Raw shipped | 0.610 | 0.0335 | 0.6839 | 1.039 |
| Convolution, pooled | 0.702 | 0.0406 | 0.6843 | 0.808 |
| Convolution, banded | 0.656 | 0.0342 | 0.6837 | 0.914 |
| Convolution, shortfall | 0.619 | 0.0334 | 0.6837 | 1.039 |
| Raw + calibration layer | 0.884 | 0.0088 | 0.6795 | 1.039 |
| Pooled conv + layer | 0.893 | 0.0074 | 0.6794 | 0.808 |
| Banded conv + layer | 0.893 | 0.0065 | 0.6795 | 0.914 |

The fitted calibration layers are mostly spread shrinks, which fits the diagnosis: the log-odds multiplier is 0.32 for assists and 0.69 for threes (intercepts near zero, so the level was already right and only the spread was wrong).

## Reading of the result

1. The convolution helps the slope a little and log loss a little (assists), is neutral for threes, and costs real dispersion accuracy (kappa 0.78 to 0.93, all below 1, meaning too wide). It is not harmful at the banded setting, but it is not the fix.
2. The calibration layer is the fix at the probability level: slopes 0.88 to 0.91, ECE at or below 0.011, log loss better by 0.019 (assists) and 0.004 (threes) than raw. It transported from a fit window ending Sep 2024 across a holdout running to Jun 2026, which is a genuinely out-of-time pass.
3. Convolution plus layer is indistinguishable from the layer alone (log-loss differences at the third decimal or beyond). If a Stage-1 wrapper ships for shadow purposes, the banded convolution under the layer is the best nominal row for assists and ties for threes, but no honest reading gives the convolution independent credit.
4. For the Dec 7-8 structural refits, the target this measurement sets is the means: shrink player per-minute rates toward position and league priors with strength tied to sample size, and expect the calibration slope to follow the means rather than the count distribution. The minutes distribution work still matters for the level of individual bench-player rows (their minutes noise is real and large), but as a mean-modeling problem (who actually plays), not as added count variance.

## Caveats

- Baselines are the replay store's, not the Nov 24 audit's live-board rows (those inputs are gone); see "What was used."
- The shipped (mean, probability) pairs are mostly not exactly reproducible as a NegBin tail at the stored mean; base dispersion was set by grid fit and cross-checked by inversion on the invertible subset. If the Dec 7-8 refits re-derive probabilities from means directly, this caveat disappears.
- 20.0% of priced rows had no matched minutes residual (name or team join misses); those rows used the pooled variance in the banded variant. All other variants are unaffected by the join.
- All lines in these two families are half-point lines in this store, so pushes do not arise; the push filter in the code was a no-op here.
- Nothing here was wired to any serving path, and no fleet process was touched. This is a measurement artifact for the program record, per the ruling.
