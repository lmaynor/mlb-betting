# MOD-NHL-BLK-v1 (NHL-13) - Build Report

Built: Dec 2, 2026. Lane: `mod-nhl-blk-v1`. Code: `code/build.py`.
Outputs: `outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per skater-game),
`outputs/joined_priced_rows.parquet`, `outputs/build.log`.
Shadow output only; nothing served, wired, or armed; no desk or fleet
process touched; WORKSTREAMS.md not edited (coordinator updates the
registry).

## Verdict up top

**PARTIAL. The blend witness clears its bar with room to spare
(c* = 0.31 against a 0.15 bar, P(c* > 0) = 0.992, n = 3,439), and the
shipped model passes the slope, ECE, and dispersion bars, but it
fails the bias bar at +1.60pp against a 1.25pp limit, so the lane
does not clear the full gate set and is not rounded up.**

The bias failure has a named cause, and it is not the mean model. On
the strict out-of-time holdout (games on or after 2025-10-01,
n = 53,617 skater-games with expected TOI at least 12 minutes), the
raw uncalibrated model posts pooled slope 1.025, ECE 0.0037, and bias
+0.32pp: it passes every probability bar on its own. The out-of-fold
Beta calibration, fit on the fit window per the corrected sibling
protocol, learned positive intercepts (+0.09 to +0.15) because
fit-window raw probabilities ran slightly cold inside the fit window.
That correction does not transfer: applied to the holdout it pushes
every line up, producing the shipped +1.60pp bias (season split:
+1.53pp in 2025-26, +1.91pp in 2026-27 partial) and worsening pooled
log loss from 0.4276 raw to 0.4287 calibrated. The calibrated model
is shipped anyway, because swapping to the raw model after reading
the holdout would be shopping the holdout; the calibration-transfer
failure is recorded here as the lane's named defect and first fix.

On the price side the picture is stronger than the NBA blocks lane's.
Against the BestBook consensus on K>=3 priced lines from the 2026
frame (a genuine forward holdout: every frame game postdates the fit
window), the optimal blend weight is c* = 0.31 with game-cluster
bootstrap P(c* > 0) = 0.992 on n = 3,439 lines, and the blend beats
consensus alone (log loss 0.68958 vs 0.69063). Head-on the model
trails consensus (0.69511 vs 0.69063). Against the flat-prior artifact
this lane replaces, the shipped model improves priced log loss by
0.1355 plus or minus 0.0103 paired on the same K>=3 set.

## Headline grades (holdout on or after 2025-10-01, expected TOI at least 12 min, n = 53,617)

### Probability grade by line (shipped variant: main model, own Beta calibration)

| line | base rate | log loss | slope | ECE | bias |
|---|---|---|---|---|---|
| 0.5 | 50.2% | 0.6294 | 0.914 | 0.0174 | +1.51pp |
| 1.5 | 20.1% | 0.4324 | 0.957 | 0.0209 | +2.09pp |
| 2.5 | 7.6% | 0.2242 | 0.990 | 0.0121 | +1.21pp |
| pooled | 26.0% | 0.4287 | 0.991 | 0.0160 | +1.60pp |

Raw (uncalibrated) pooled reference: log loss 0.4276, slope 1.025,
ECE 0.0037, bias +0.32pp. Raw by line: bias -0.45pp at 0.5, +0.66pp
at 1.5, +0.74pp at 2.5, slopes 0.986 to 0.999. Count dispersion
audit: kappa = 0.944 (realized count variance runs about 6% below
the fitted Negative Binomial variance; tails slightly conservative).

### Price grade (2026 frame joined and outcome-validated, K>=3 only, n = 3,439)

| set | model cal | model raw | consensus | flat prior |
|---|---|---|---|---|
| K>=3 | LL 0.6951, slope 0.430, ECE 0.0519, bias +1.34pp | LL 0.6947, slope 0.454, ECE 0.0461, bias -2.03pp | LL 0.6906, slope 0.731, ECE 0.0322, bias +2.51pp | LL 0.8306, slope 0.146 |

The priced-set slope (0.43) is far below the population slope
(0.99); both are reported, neither is hidden. The compression is
worse than the NBA blocks lane's (0.75 priced vs 1.00 population)
and it hits consensus too (0.73), so part of it is a property of
the book-selected priced slice (rotation regulars at the 1.5 line,
which is 80% of the frame), not only of this model.

### Blend witness (K>=3 priced, n = 3,439)

p(c) = (1 - c) * consensus + c * model. c* = 0.31, bootstrap mean
0.314, P(c* > 0) = 0.992 (B = 1,000 game-cluster resamples). Log
loss at c*: 0.68958, vs consensus alone 0.69063 and model alone
0.69511.

## Bar-by-bar check

| bar | threshold | shipped value | result |
|---|---|---|---|
| ECE (pooled population) | < 0.028 | 0.0160 | PASS |
| calibration slope (pooled population) | [0.85, 1.15] | 0.991 | PASS |
| bias (pooled population) | under 1.25pp absolute | +1.60pp | FAIL |
| dispersion audit IQR(p at L = 1.5) | at least 0.15 | 0.278 | PASS |
| blend witness | c* at least 0.15, P(c*>0) at least 0.90, n at least 500 | c* 0.31, P 0.992, n 3,439 | PASS |

## Kill-ledger row

{slot: nhl_blocked_shots, baseline_LL: 0.83060, treatment_LL:
0.69511, paired_SE: 0.01027, slope_before: 0.146, slope_after:
0.430, verdict: PARTIAL}. Saved in `outputs/kill_ledger_row.json`.
The baseline is the flat-prior model (every skater's rate set to
the trailing league rate through the same TOI quadrature and
dispersion machinery), which is the artifact this market was held
under; the treatment is the shipped calibrated model. Baseline and
treatment log losses and slopes are on the K>=3 priced set
(n = 3,439), paired by game-cluster bootstrap.

## The model

- **Mean**: expected blocks = rate60_used x E[TOI] / 60 x PK factor.
  rate60 is the player's empirical-Bayes blocks per 60 from strictly
  prior games (600 prior minutes at the trailing position rate, the
  ruling's k_0), spread-shrunk toward the trailing position prior
  with s = 1.0: the fit put s at the top of its grid, meaning the
  EB rates need no extra spread shrink here, unlike the NBA lanes.
  The position split is structural throughout: defensemen and
  forwards carry separate trailing priors, separate TOI priors, and
  separate PK-share priors at every step.
- **Exposure**: expected TOI is the player's trailing per-game TOI
  shrunk toward the trailing position mean (8-game prior strength);
  its trailing standard deviation (shrunk toward the position
  scale) drives a 7-point Gauss-Hermite quadrature, and the NB
  survival is integrated over that TOI distribution, never point
  TOI (the ruling's TOI quadrature x Negative Binomial form).
- **PK adjustment**: the box master carries total TOI only, so the
  ruling's EV/PK split is implemented as a scalar factor from the
  player's prior-season PK TOI share (BNK-18
  `player_strength_toi.csv`, joined on season_start = season - 1,
  so no same-season aggregate is ever a feature):
  factor = [(1 - pk) + m x pk] / [(1 - pk_pos) + m x pk_pos], with
  the PK-vs-EV rate multiplier m fit on the fit window at m = 2.0
  (fold refits 1.0 to 2.0). That is real signal but below the
  ruling's 2.6 to 3.1 band; the grid was coarse and the likelihood
  surface flat, so m is reported as measured, not rounded toward
  the ruling. Players with no prior-season strength row (31.5% of
  all rows carry a player-level prior; the strength file starts
  with the 2023-24 season) take the prior-season position mean
  share, which makes their factor 1.0 by construction.
- **Dispersion**: alpha measured on the fit window at 0.15, close
  to the ruling's 0.18 prior guess but not imported. Per-row
  alpha_eff adds the EB posterior rate variance as in the sibling
  builds. Kappa 0.944 says the fitted dispersion is slightly
  conservative.
- **Opponent context (ablation, not adopted)**: leak-safe trailing
  opponent attempt volume (opponent SOG plus own team blocks per
  game from the team box master, strictly prior games, shrunk
  toward the trailing league mean with a 20-game prior), entering
  as exp(gamma x z) with gamma = 0.75 fit on the fit window (fit
  log likelihood gain only +1.1 on 70,000 rows). Out-of-fold
  paired, calibrated against calibrated, game-cluster bootstrap:
  pooled gain +0.00006 plus or minus 0.00004, about 1.5 standard
  errors, short of the 1.96 SE adoption rule. The shipped model is
  the main model without it; the context variant is retained in
  the outputs. Same honest failure as the NBA blocks lane's FGA
  term, and for a related reason: the attempt proxy excludes
  missed shots, so cross-team variance is compressed.
- **Calibration**: out-of-fold Beta (logit-linear) per line, fit
  on fit-window rows only. Five date folds; within each fold
  (s, alpha, m, gamma) are refit on the other folds and the held
  fold's raw probabilities come from those refits, so the
  calibration training predictions are genuinely out-of-fold.
  Each variant is calibrated on its own OOF predictions. Donor:
  237,061 fit-window skater-games with expected TOI at least 12.
  Fold refits were stable (s = 1.0 and alpha = 0.15 in every fold,
  m between 1.0 and 2.0, gamma 0.75 in every fold). The fitted
  Betas (intercepts +0.09 to +0.15, slopes 1.01 to 1.08) are the
  source of the holdout bias failure described up top.
- **All rungs**: every line in both grading frames (0.5, 1.5, 2.5
  on the population frame; every rung in the priced frame,
  including the 15 rungs at the integer 2.0 line, which map to
  their event-equivalent 2.5 strike for calibration) is priced
  from the same fitted count distribution.

## Data and bridge accounting

Universe: skater box master, regular season only (game_type = 2),
played rows with TOI above zero, goalies excluded: 317,965
skater-games from 366,919 raw rows. Splits: fit window date before
2025-10-01 (max 2025-04-17, the end of the 2024-25 regular season,
since the 2025-26 season opens after the boundary), holdout on or
after 2025-10-01 (min 2025-10-07), so the full 2025-26 season plus
the 2026-27 partial season are pure holdout, as the brief requires.
Every feature is a strictly-prior-game expanding aggregate; a
200-row spot check recomputing prior aggregates from raw rows
passed. The price frame postdates the fit window entirely, so the
price grade is a genuine forward holdout.

Priced join: `backtest-frame/nhl_prices_blocked_shots.parquet`
carries 5,612 rungs, all 2026 (Jan 1 to Nov 25), all target_side
over. The frame's player_id is a book-side id, not the NHL
player_id, so the join is by normalized player name plus game date
plus team, against box rows from 2026. Matched: 4,186 of 5,612
(74.6%), every one validated on date equality by construction.
Accounting for the rest:

- 558 rows are dated after the box master's coverage ends
  (2026-11-14): no outcome exists in our data for them.
- 703 rows fall on dates with no regular-season game in the box
  master (the frame carries May and June 2026 playoff dates, 389
  rows, plus off days): outside this lane's regular-season
  universe by design.
- 165 rows name a player who did not play that date (priced but
  scratched or injured; Martin Fehervary alone accounts for a
  visible share in January).
- 454 matched rows were recovered only after mapping team
  abbreviation dialects: the frame uses TB, LA, NJ, SJ where the
  box master uses TBL, LAK, NJD, SJS. Without the alias map the
  match rate would have read 66.5%.
- Name collisions: no normalized name plus date produced more
  than one candidate after the team filter, so no row needed
  collision resolution and none was dropped as ambiguous. The
  two Sebastian Ahos never collided on a priced date in this
  frame.

The blend witness is restricted to K>=3 rows of the matched set:
3,439 of 4,369 K>=3 frame rungs (the rest are in the unmatched
categories above).

## Declared deviations

1. **EV/PK TOI split implemented as a share adjustment, not a
   two-channel exposure split.** The ruling's design carries
   projected TOI_EV and TOI_PK as separate exposures with
   separate rates. The box master carries total TOI only and
   BNK-18 carries season-level splits only, so per-game EV and
   PK exposures cannot be constructed from this lane's data.
   What was built instead: a prior-season PK-share scalar factor
   with a fitted rate multiplier (m = 2.0), leak-safe by
   construction. This captures who the PK blockers are; it
   cannot capture game-level penalty volume (team penalty rate,
   referee crew priors, in-game PK unit promotions), which stays
   unmodeled and is the named first upgrade if shift-level data
   is banked.
2. **Opponent point-shot and perimeter volume share NOT built.**
   The ruling's spatial feature needs MoneyPuck shot coordinates,
   which are not in this lane's sanctioned inputs. The
   attempt-volume ablation above is the tested substitute; it
   failed adoption, as recorded.
3. **Score-effects protecting-lead term NOT built.** No
   projected-score or win-probability input exists in the
   sanctioned data; the trailing aggregates absorb average
   score effects only.
4. **Calibration shipped despite negative transfer.** The
   protocol ships the OOF-Beta-calibrated model; on this holdout
   the raw model grades better on every pooled probability
   metric. Both grades are reported in full above. The fix for
   the next iteration is a calibration window weighted toward
   recent seasons, or a bias-only intercept refit on a trailing
   window, tested out-of-fold before adoption; it is not applied
   here because choosing it from this holdout would contaminate
   the grade.
5. **Team expected blocks (the saves-model dual use) noted, not
   wired**, per the brief: this lane builds and grades the
   model only.

## Data-defect notes

- **Frame coverage is 2026 only and extends past the box
  master.** 558 of 5,612 rungs (9.9%) are dated after the box
  master's last game (2026-11-14) and can never be graded until
  the master is extended; 389 more are playoff dates the
  regular-season master does not carry. The extraction report's
  2026-only warning is confirmed and quantified here.
- **Abbreviation dialects between frame and master** (TB/LA/NJ/SJ
  vs TBL/LAK/NJD/SJS) silently cost 454 rows (8.1% of the frame)
  before the alias map. Worth fixing once upstream, in the frame
  or in a shared team-id bridge, for every NHL market.
- **Priced-population slope compression is severe** (model 0.43,
  consensus 0.73, vs population 0.99). Anyone quoting the
  population slope for priced use would be overstating every
  probability source on this frame, not just this model.
- **Strength-TOI coverage starts 2023-24.** Prior-season PK
  shares exist only from the 2024-25 season onward, so the PK
  factor is inert (factor 1.0 via the position-mean fallback)
  for most fit-window rows before 2024-25. The fitted m = 2.0
  rests mainly on the 2024-25 portion of the fit window; treat
  it as a one-season estimate.
- **Attempt proxy excludes missed shots.** Opponent attempts are
  SOG against plus own blocks; missed attempts are not in the
  box master. The proxy compresses cross-team variance and is
  the likely reason the context term could not earn adoption.
- **Memory envelope missed.** Peak RSS was 910 MB against the
  lane's roughly 600 MB target. The build reads slim column sets
  and chunks nothing it does not need, but the full skater frame
  plus per-date merges peaked above target on a shared machine.
  No other lane was disturbed, but the next NHL lane should
  stream the box master in season chunks.

## What changed during the build (process record)

- The first run crashed at the final save: the joined priced
  frame still carried the object-valued match column and
  pyarrow refused it. The rerun drops that column before
  writing. No numbers changed between runs except the price
  join, which gained the abbreviation alias map (454 rows) on
  the rerun; the population grades are identical across runs.
- The opponent-context ablation and the PK multiplier were fit
  inside the single build, with fold refits for the OOF
  calibration, per the corrected sibling protocol. No parameter
  rests on one lucky split: s and alpha were identical in all
  five fold refits.

## Race recommendation

Enter MOD-NHL-BLK-v1 in shadow as a blend witness at roughly the
measured c* weight (0.31) against consensus on K>=3 lines, where
it earns that weight honestly (blend log loss 0.68958 vs consensus
0.69063, P(c* > 0) = 0.992). For standalone probability use, quote
the raw model, not the calibrated one: the raw model passes every
probability bar the program sets (slope 1.025, ECE 0.0037, bias
+0.32pp, dispersion IQR 0.278 against a 0.15 floor) and the
calibration layer is this lane's proven weak point, with the fix
named in deviation 4. The ruling's liquidity gate (the Dec 15
Prop Liquidity Recorder read on Kalshi blocked-shots depth and
fee drag) still applies before any execution use. Upgrades in
order: (1) repair the calibration transfer (recent-weighted
calibration window, validated out-of-fold); (2) bank shift-level
or strength-split TOI so the EV/PK split becomes a true
two-channel exposure, which is where the ruling locates the
remaining signal and where the fitted m = 2.0 says real signal
exists; (3) fix the frame/master abbreviation bridge upstream
so the next NHL lane does not rediscover it.
