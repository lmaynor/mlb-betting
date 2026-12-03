# MOD-TOV-v1 (MOD-16) - Build Report

Built: Dec 2, 2026. Lane: `mod-tov-v1`. Code: `code/build.py`. Outputs:
`outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per player-game per line, lines 0.5
through 4.5), `outputs/build.log` (the shipped run).
Shadow output only; nothing served, wired, or armed; no desk or fleet
process touched; WORKSTREAMS.md not edited (coordinator updates the
registry).

## Verdict up top

**PASS on the accuracy-only grade. The model passes all four
probability bars with room to spare and beats the flat-prior artifact
it replaces by a wide paired margin. The ruling's fifth bar, the
blend witness c* of at least 0.15 against a BestBook turnovers panel,
is UNGRADEABLE-ON-PRICE: no historical price source for turnovers
exists anywhere in the banked data, so no panel was graded and none
was fabricated. The PASS verdict rests on the accuracy bars alone and
does not count the price bar as passed.**

Grading in this lane is accuracy-only, and that is a hard fact of the
program, not a choice made here: `backtest-frame/` carries price
frames for steals, blocks, double-doubles, and first basket, and no
turnovers frame, and the backtest prep and extraction lane established
that no other banked turnovers price source exists. The precedent is
the same as MOD-17's DD/TD witness and MOD-18: an ungradeable price
bar is declared, not replaced with a synthetic panel.

On the strict out-of-time holdout (games on or after 2024-10-01,
n = 34,035 player-games with expected minutes at least 20), the
shipped model (spread-shrunk priors means, measured turnovers
dispersion, opponent defensive disruption context adopted on a
fit-window win, per-line per-variant Beta calibration) posts pooled
log loss 0.4709 over lines 0.5 to 3.5, calibration slope 1.006 (bar
[0.85, 1.15]), ECE 0.0057 (bar < 0.028), bias -0.57pp (bar under
1.25pp absolute), and dispersion audit IQR 0.242 at line 2.5 (bar at
least 0.14, the ruling's mandatory anti-flat-prior line for this
market). Count dispersion reads kappa = 1.000, an exact match between
realized count variance and the fitted Negative Binomial variance.
Unlike steals, there is no holdout era drift problem: bias by season
is -0.52pp in 2024-25 and -0.61pp in 2025-26. Against the flat-prior
artifact on the same population, the shipped model improves pooled
log loss by 0.0482 plus or minus 0.0012 paired, the largest
flat-prior gap in the count family so far.

## Headline grades (holdout on or after 2024-10-01, expected minutes at least 20, n = 34,035)

### Probability grade by line (shipped variant: opponent-context model, own Beta calibration)

| line | base rate | log loss | slope | ECE | bias |
|---|---|---|---|---|---|
| 0.5 | 75.9% | 0.4990 | 1.026 | 0.0103 | -1.03pp |
| 1.5 | 46.4% | 0.6067 | 1.009 | 0.0107 | -0.54pp |
| 2.5 | 24.8% | 0.4763 | 0.987 | 0.0092 | -0.54pp |
| 3.5 | 11.9% | 0.3019 | 0.971 | 0.0061 | -0.16pp |
| 4.5 | 5.2% | 0.1654 | 1.011 | 0.0032 | -0.01pp |
| pooled (0.5 to 3.5) | 39.8% | 0.4709 | 1.006 | 0.0057 | -0.57pp |

Raw (uncalibrated) pooled reference over the grade lines: log loss
0.4736, slope 1.073, ECE 0.0153, bias -1.10pp. Line 4.5 is priced and
graded in the table above and in `graded_rows.parquet`; the pooled
grade and the bars use the brief's grade lines 0.5 to 3.5. Count
dispersion audit: kappa = 1.000 (realized count variance matches the
fitted Negative Binomial variance essentially exactly, the cleanest
dispersion read in the family).

### Era-split bias (shipped variant, pp)

| line | 2024-25 | 2025-26 |
|---|---|---|
| 0.5 | -1.07 | -1.00 |
| 1.5 | -0.17 | -0.91 |
| 2.5 | -0.61 | -0.46 |
| 3.5 | -0.24 | -0.07 |
| pooled | -0.52 | -0.61 |

The small negative bias is stable across both holdout seasons and
across lines. This is not the steals pattern (a level shift between
the fit era and the holdout era); both seasons sit at the same level,
and the pooled bias clears its bar by more than a factor of two.

### Price grade

None. UNGRADEABLE-ON-PRICE (see verdict section). No priced rows
exist for turnovers, so there is no priced grade, no consensus
comparison, and no blend witness in this lane, and
`joined_priced_rows.parquet` is not produced because there is nothing
to join.

## Bar-by-bar check

| bar | threshold | shipped value | result |
|---|---|---|---|
| ECE (pooled population) | < 0.028 | 0.0057 | PASS |
| calibration slope (pooled population) | [0.85, 1.15] | 1.006 | PASS |
| bias (pooled population) | under 1.25pp absolute | -0.57pp | PASS |
| dispersion audit IQR(p at L = 2.5) | at least 0.14 | 0.242 | PASS |
| blend witness | c* at least 0.15 vs BestBook TOV panel | no panel exists | UNGRADEABLE-ON-PRICE |

Dispersion audit detail: IQR at line 2.5 is 0.209 raw, 0.245 for the
main model calibrated, 0.242 shipped. The flat prior's IQR at the
same line is 0.102, under the floor, which is what the audit exists
to catch. Every fitted variant clears 0.14 by a wide margin; turnover
priors carry genuine per-player variance (ball-handling burden differs
enormously across roles) and the likelihood does not need to compress
it away. IQR at line 0.5 for reference: 0.213 shipped.

## Kill-ledger row

{slot: turnovers, baseline_LL: 0.51914, treatment_LL: 0.47095,
paired_SE: 0.00120, slope_before: 0.942, slope_after: 1.006, verdict:
PASS}. Saved in `outputs/kill_ledger_row.json`. The baseline is the
flat-prior model (every player's rate set to the population rate
r_pop through the same minutes mixture and dispersion machinery),
which is the artifact this market was held under; the treatment is
the shipped calibrated model. Baseline and treatment log losses and
slopes are on the holdout population pooled over lines 0.5 to 3.5
(n = 34,035 player-games, 136,140 graded rows), paired by game-cluster
bootstrap: the shipped model beats the flat prior by 0.0482 plus or
minus 0.0012 log loss per row. The sibling lanes computed this row on
their priced K>=3 sets; here the population set is used because it is
the only set that exists for turnovers, and the row is labelled
accordingly in `metrics.json`. Note the turnovers flat prior is not
information-free the way the blocks flat prior was (its slope is
0.942, because the minutes mixture alone sorts players by exposure);
the log loss gap is therefore the honest measure of the rate model's
added value, and it is large.

## The model

- **Mean repair**: `rate_used = r_pop + s * (tov36_mu - r_pop)` with
  r_pop = 1.9678 turnovers per 36 (fit-window exposure-weighted mean
  of the priors v2 posterior means) and s = 0.730 estimated by
  Negative Binomial count likelihood on fit-window player-games only
  (55,665 rows with exposure above 0). The five out-of-fold refits
  agree tightly (s between 0.72 and 0.74).
- **Dispersion**: base alpha measured on the fit window at 0.005, the
  lower edge of the search grid, not imported. The ruling's 0.11
  prior guess is rejected decisively by the fit likelihood (fit log
  likelihood at alpha 0.11 is 314 points worse than at 0.005, holding
  s at its estimate). As in the steals lane, the guess conflates two
  terms: per-row alpha_eff adds the priors posterior rate variance
  (`alpha_eff = alpha + s^2 * Var(rate) / rate^2`, clipped), and that
  posterior term does nearly all the work here; mean alpha_eff on the
  holdout is 0.057. Kappa 1.000 confirms the resulting dispersion is
  right.
- **Exposure**: the full T2 minutes mixture (competitive, blowout, OT
  regimes plus the foul branch, regime weights scaled by 1 - p_foul),
  integrated by 9-point Gauss-Hermite quadrature per component, never
  point minutes. Foul throttling enters through the T2 foul branch
  rather than a separate foul-rate multiplier, as in the siblings.
  Game pace enters through the minutes mixture and the priors rates,
  which are the sanctioned form in this family; there is no separate
  pace covariate (see deviations).
- **Opponent context (ablation, adopted)**: leak-safe opponent
  defensive disruption from duck02 only. Each defending team's forced
  turnovers per opponent possession over strictly prior games (forced
  turnovers are the turnovers committed by players facing that team;
  the denominator is the defending team's opponent possessions from
  team_game), shrunk toward the fit-window league rate (0.1318 per
  possession) with a 1,500 possession prior, enters as a rate
  multiplier exp(gamma * z) with gamma = 0.72 fit on the fit window
  (fit log likelihood gain +80.8). Variance check before fitting,
  which the blocks lane's failed context term made mandatory: z has
  standard deviation 0.066 across player-games, roughly five times
  the cross-team spread the blocks FGA term had (0.014), so this term
  had real variance to work with. Adoption rule for this lane, set
  before fitting: a paired fit-window win on the out-of-fold
  predictions themselves. Result: OOF pooled diff -0.00092 plus or
  minus 0.00019 (beyond 1.96 SE), so the term is adopted and shipped.
  Holdout paired, calibrated against calibrated, game-cluster
  bootstrap: pooled -0.00143 plus or minus 0.00019, confirming the
  fit-window read out of sample. The main model without it is
  retained in every output for comparison.
- **Calibration**: genuine out-of-fold Beta (logit-linear) per line
  per variant, fit on fit-window rows only. Five game folds; within
  each fold (s, alpha, gamma) are refit on the other folds and the
  held fold's raw probabilities are computed from those refits, so
  the calibration training predictions are genuinely out-of-fold.
  Each variant (main, opponent-context) is calibrated on its own OOF
  predictions and graded with its own Beta; no variant is graded with
  another variant's calibration layer. Donor: 33,593 fit-window
  player-games with expected minutes at least 20. Betas are fit for
  every line 0.5 through 4.5; slopes run 1.09 to 1.21, steepening in
  the tail, where the raw model slightly underprices high-turnover
  games.
- **All rungs**: every line 0.5 through 4.5 is priced from the same
  fitted count distribution, in both the calibration frame and the
  graded holdout frame.

## Data and bridge accounting

Universe: priors_v2 snapshots joined with the T2 minutes mixture and
DUCK-02 repaired player-games on (game_id, person_id), 112,345 rows.
Quarantine-manifest rows excluded (570). Priors snapshots whose
last_update_date was not strictly before game_date: 0 in this lane,
and the strict out-of-time rule is asserted on every retained row.
Splits: fit window game_date before 2024-10-01 (max 2024-06-17),
holdout on or after 2024-10-01 (min 2024-10-22), asserted in code.
Outcomes (tov) come from DUCK-02 only. Pre-game features come only
from priors_v2 snapshots (tov36_mu, tov36_var) and the T2 minutes
mixture, joined on (game_id, person_id), as sanctioned.

## Declared deviations

1. **Channel decomposition (bad-pass / lost-ball / offensive-foul
   and other) NOT built.** The ruling decomposes the target into
   these three channels. The blocker is the one the steals lane
   verified directly: the PBP text attribution is clean, but the PBP
   lives under ESPN athlete ids and ESPN game ids with zero overlap
   against DUCK-02 ids, and priors_v2 carries no channel split, so
   leak-safe pre-game channel priors are not buildable from the
   sanctioned tables (duck02 outcomes plus priors_v2 and T2 pre-game
   tables). Per the brief, no name bridge was rebuilt. The total-rate
   model was fit and the decomposition is declared here as the named
   first upgrade if a bridge lands.
2. **Ball-handling burden surge (T3) NOT built.** The ruling's
   structural feature (a secondary guard's turnover rate jumping when
   the primary point guard is out) needs injury and lineup inputs
   outside the sanctioned tables. It cannot be built leak-safely from
   duck02 plus priors only, so it is declared here as the second
   named upgrade. The minutes mixture already prices the extra
   minutes and usage minutes such a player gets; only the per-minute
   rate surge against the opponent's primary perimeter defender is
   unmodeled. The ball-handling burden proxy that was available
   inside the sanctioned tables (priors ast36 share) was not tested,
   because the lane tests at most one context term and the opponent
   defensive disruption term was the stronger candidate on the
   variance check.
3. **Target operationalization.** The ruling's target is turnovers
   per 100 on-court team possessions. The shipped machinery prices
   counts from the per-36 priors rate through the minutes mixture
   (the program's sanctioned form in the sibling lanes); opponent
   possession context enters through the adopted disruption
   multiplier rather than a per-possession exposure rescale. DUCK-02
   on-floor possession columns were read for the context feature's
   denominators only, through team_game aggregates.

## Data-defect notes

- **No turnovers price frame (the lane's defining defect).** The
  absence is upstream of this build: the extraction lane produced
  frames for steals, blocks, double-doubles, and first basket only.
  Until a BestBook TOV panel is extracted and banked, this model can
  be graded on accuracy only, and any future price-side claim for
  turnovers should be treated as ungraded until that panel exists.
- **Base alpha at the grid floor.** The fit likelihood is monotone
  decreasing in base alpha from 0.005 upward, so the measured base
  dispersion sits at the search grid's lower edge and the effective
  dispersion is carried by the priors posterior variance term (mean
  alpha_eff 0.057 on the holdout). This is a property of the data,
  not a fitting failure: kappa 1.000 says the total dispersion is
  exactly right, and every fold refit made the same choice.
- **Line 0.5 bias is the largest single-line bias (-1.03pp).** The
  model slightly overpredicts at least one turnover for rotation
  players. It is stable across both holdout seasons (-1.07 and
  -1.00pp), so it reads as a small level effect at the lowest line
  rather than era drift, and the pooled bias bar clears regardless.
  A future fit-window roll is the protocol-clean way to absorb it.
- **Kappa 1.000.** Recorded because the sibling lanes watch it: the
  fitted Negative Binomial dispersion needs no correction in either
  direction for turnovers, unlike steals (1.102, tails still light)
  or blocks (0.961, tails slightly conservative).

## What changed during the build (process record)

- No rerun was needed. The single shipped run (`build.log`)
  implements per-variant out-of-fold calibration from the start (each
  variant's Beta fit on its own OOF predictions, with gamma refit
  inside each fold), the corrected protocol the steals lane arrived
  at on its second run.
- Two protocol choices differ from the siblings and are stated here
  so they are not mistaken for drift. First, context adoption was
  decided on a paired fit-window win over the OOF predictions (the
  brief's rule for this lane), not on the holdout paired diff the
  blocks code used; the holdout diff is reported as confirmation
  only, and it agrees. Second, the kill-ledger row is computed on the
  holdout population rather than a priced set, because no priced set
  exists for turnovers.
- Fold refits were stable throughout (s 0.72 to 0.74, alpha 0.005 in
  every fold, gamma 0.66 to 0.78), so no parameter rests on one lucky
  split.
- Memory discipline: parquet read in slim column sets, mixture
  integration row-vectorized, no full-universe draws matrix. Peak RSS
  370 MB, inside the envelope.

## Race recommendation

Enter MOD-TOV-v1 in shadow as a standalone probability for
population-side research use, where it passes every accuracy bar the
program sets (ECE 0.0057, slope 1.006, bias -0.57pp, dispersion IQR
0.242 at line 2.5 against a 0.14 floor, kappa 1.000), and as the
PROXY-IV upstream witness the ruling assigns it: opponent live-ball
turnover context for MOD-STL-v1 and ball-handling load witness for
MOD-AST-v2. It should not be quoted against any price, blended with
any consensus, or used for execution until a BestBook TOV panel is
banked and the c* witness can actually be run; the accuracy grade
says the probabilities are sound, and it says nothing about price
value, because there is no price to grade against. The ruling's
liquidity gate (the Dec 15 Prop Liquidity Recorder read on Kalshi
turnovers fee drag) still applies before any execution use. The two
named upgrades, in order: (1) extract and bank a BestBook TOV panel
so the blend witness becomes gradeable, which is now the binding
gap for this market; (2) build the ESPN-to-NBA identity bridge and
fit the bad-pass, lost-ball, and offensive-foul channels, with the
T3 burden surge from injury inputs behind it.
