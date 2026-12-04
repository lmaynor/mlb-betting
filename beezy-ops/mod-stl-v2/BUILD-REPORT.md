# MOD-STL-v2 (MOD-28) - Build Report

Built: Dec 3, 2026. Lane: `mod-stl-v2`. Code: `code/build.py`.
Outputs: `outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per player-game per line, with the
static and shipped walk-forward probabilities side by side),
`outputs/joined_priced_rows.parquet`, `outputs/build.log`.
Shadow output only; nothing served, wired, or armed; no desk or
fleet process touched. Parent of this lane: MOD-14 / mod-stl-v1
(PARTIAL, Dec 2, 2026). Refit ordered by Luc Dec 3, 00:09 CT under
the iterate rule, with v1's diagnosis attached.

## Verdict up top

**PASS. All five pre-registered bars clear on the same holdout,
with the bars unchanged and the holdout rule unchanged.**

Two repairs, each aimed at one of v1's two failed bars and nothing
else:

1. **Bias (was -1.65pp against the 1.25pp cap; now -0.06pp).** A
   causal walk-forward level recalibration: the holdout runs in
   calendar-month blocks, and each block's probabilities get one
   per-line logit intercept fitted on strictly prior holdout games
   only. No holdout outcome ever predicts its own or an earlier
   game. This is the causal form of the fix v1's report named
   ("roll the fit window forward"), in the form the model would
   actually run live.
2. **Dispersion (was IQR 0.134 at line 0.5 against the 0.14 floor;
   now 0.143).** The global spread shrink (s = 0.50 for everyone)
   becomes a per-player shrink driven by how much evidence backs
   each prior: s_i = s_max * n_prior / (n_prior + k), with
   (s_max, k) = (0.65, 10) fit by the same count likelihood on the
   same fit window. The constant shrink is nested in the grid and
   the fit window rejected it (+12.7 log-likelihood points for the
   differentiated form at the same average shrink).

One disclosure up top, because it changes the headcount: the
graded population is 38,022 player-games, not v1's 34,035. The
holdout rule is identical (games on or after 2024-10-01, expected
minutes at least 20), but the banked tables were extended after
v1 was built (the OPS-40 trunk extension, Dec 2 evening), adding
the 2026-27 season's first 3,987 qualifying player-games
(Oct 22 to Dec 1, 2026). Every before/after comparison below is
therefore made against v1's model form re-run inside this build
on the identical extended population, where it reproduces v1's
published grades to rounding (bias -1.64pp vs published -1.65pp,
IQR 0.1342 vs 0.134, priced blend c* and log losses matching).
Nothing in the verdict rests on the population change: the two
failed bars fail for the reproduced v1 on these same rows and
pass for v2 on these same rows.

A second, smaller correction to the record: v1's prose described
the bias as the model "overpredicting" steal overs. In the grading
code both lanes share (bias = mean predicted minus realized), the
sign is negative, so the model's over-probabilities in fact sit
about 1.65pp BELOW realized rates; the model runs cold, not hot.
The walk-forward intercepts are positive (+0.08 to +0.09 on the
logit scale once they have data), pushing probabilities up, which
is consistent with the signed numbers. The before/after comparison
is unaffected; only the direction word in v1's prose was wrong.

## Bar-by-bar check (holdout on or after 2024-10-01, expected minutes at least 20, n = 38,022 player-games)

| bar | threshold | v1 (reproduced in-run) | v2 static form | v2 shipped (walk-forward) | result |
|---|---|---|---|---|---|
| ECE (pooled population) | < 0.028 | 0.0165 (published) | 0.0139 | 0.0040 | PASS |
| calibration slope (pooled) | [0.85, 1.15] | 0.980 (published) | 0.977 | 0.973 | PASS |
| bias (pooled population) | under 1.25pp absolute | -1.64pp | -1.39pp | -0.06pp | PASS |
| dispersion audit IQR(p at L = 0.5) | at least 0.14 | 0.1342 | 0.1447 | 0.1428 | PASS |
| blend witness (K>=3 priced) | c* at least 0.15, P at least 0.90, n at least 600 | c* 0.26, P 1.000 (published) | c* 0.28, P 1.000 | c* 0.28, P 1.000, n 17,969 | PASS |

The static-form column is the honest decomposition of the two
repairs: the evidence-weighted shrink alone moves bias from
-1.64pp to -1.39pp (still a fail) and the dispersion IQR from
0.134 to 0.145 (a pass); the walk-forward level layer then takes
bias to -0.06pp. Neither repair alone passes both bars; together
they pass all five.

## Headline grades (shipped walk-forward form)

Pooled population log loss 0.4951 (v1 published 0.4957, reproduced
0.4959; v2 static 0.4956). Per line, shipped static bias runs
-2.09pp at 0.5, -1.44pp at 1.5, -0.64pp at 2.5 before the
walk-forward layer; pooled shipped bias by season is -0.06pp in
2024-25, -0.10pp in 2025-26, +0.14pp in 2026-27 to date: the level
drift is gone in every season, not just on average. The first
month of the holdout (Oct 2024, 884 player-games) carries
delta = 0 by construction because no prior holdout games exist;
the November block's raw line-0.5 intercept (+0.32, fitted on
those 884 games and noisy) is shrunk at 31% weight to +0.098, and
from December 2024 onward the intercepts are fitted on thousands
of prior games and settle at +0.08 to +0.09 on the logit scale at
every line. The pooled -0.06pp is what a causal correction earns;
nothing in it is fitted to the full holdout.

Count dispersion: kappa = 1.088 (v1: 1.102), still mild tail
underdispersion, not a bar in this family.

### Price grade (priced holdout rows, outcome-validated join, 67,259 of 67,718 eligible = 99.3%)

| set | model shipped | model static | consensus | flat prior |
|---|---|---|---|---|
| all lines, n = 37,410 | LL 0.6753, slope 0.745, bias -0.67pp | LL 0.6772 (v1 published form) | LL 0.6714 | LL 0.6964 |
| K>=3 only, n = 17,969 | LL 0.6769, slope 0.731, bias -1.08pp | LL 0.6783 | LL 0.6716, slope 0.942 | LL 0.7041 |

The priced slice still grades harder than the population, as it
did in v1, but the gap narrowed: v1's K>=3 priced bias was
-3.33pp; v2's shipped form reads -1.08pp, because the
walk-forward deltas keyed on game month apply to priced rows
identically. The model does not beat consensus standalone on
priced rows; it earns its keep in the blend, exactly as in v1.

### Blend witness (K>=3 priced holdout, n = 17,969)

p(c) = (1 - c) * consensus + c * model. Shipped form: c* = 0.28,
bootstrap mean 0.278, P(c* > 0) = 1.000 (B = 1,000 game-cluster
resamples), log loss at c* 0.67079 vs consensus alone 0.67164 and
model alone 0.67689. Static form: c* = 0.28, P = 1.000, log loss
at c* 0.67057. The witness strengthened slightly from v1's
c* = 0.26 under both forms.

## Kill-ledger row

{slot: steals, baseline_LL: 0.70414, treatment_LL: 0.67689,
paired_SE: 0.00184, slope_before: 0.439, slope_after: 0.731,
verdict: PASS}. Saved in `outputs/kill_ledger_row.json`. Baseline
is the same flat-prior artifact as v1 (its log loss reproduces
v1's 0.70414 to the digit); treatment is the shipped walk-forward
model on the K>=3 priced holdout set, paired by game-cluster
bootstrap: the shipped model beats the flat prior by
0.0273 +/- 0.0018 log loss per row.

## What changed, exactly

**Repair 2 (dispersion), the shrink.** v1: rate = r_pop + s *
(mu - r_pop) with one s for every player. v2:
rate = r_pop + s_i * (mu - r_pop), s_i = s_max * n_prior /
(n_prior + k), where n_prior is the number of prior games behind
the player's priors snapshot. (s_max, k, alpha) = (0.65, 10,
0.025) fit jointly by Negative Binomial count likelihood on the
fit window (games before 2024-10-01, all exposure > 0 rows,
55,665 of them), the same criterion and window as v1. The
constant case (k = 0) was in the grid and lost: fit log likelihood
-57178.1 for the differentiated form vs -57190.8 for the best
constant shrink (s = 0.500, alpha = 0.025, reproducing v1's fit
exactly). The average shrink is nearly unchanged (0.494 across fit
rows vs v1's 0.500); what changes is its allocation. A player with
20 prior games keeps 0.43 of his deviation from the population
rate; a player with 180 prior games (the holdout regulars' mean)
keeps 0.62. The audit population is precisely the well-measured
group, so its probability spread widens: raw line-0.5 IQR rises
from 0.136 (v1 form) to 0.150, calibrated static 0.145, shipped
0.143. The shipped margin over the 0.14 floor is thin (0.003) and
is reported as such; the static form's margin is 0.005. The five
out-of-fold refits agree tightly (s_max 0.645 to
0.665, k = 10 in every fold, alpha 0.015 to 0.030), so the form
does not rest on one lucky split. Per-row dispersion keeps v1's
alpha_eff construction with s_i in place of s.

**Repair 1 (bias), the walk-forward level layer.** The static
model (v2 shrink, opponent context, per-line out-of-fold Beta
calibration, all fit-window only, exactly as v1) produces the
static probabilities. The shipped probabilities add one intercept
per (calendar month, line): for each month block of the holdout,
the intercept is the single logit shift that minimizes log loss
of the static probabilities against realized outcomes on all
holdout player-games in strictly earlier months, shrunk toward
zero by n / (n + 2000) with n the number of prior holdout
player-games, and clipped to [-0.6, 0.6]. Both constants were
fixed before the run. The first block (Oct 2024) gets zero. The
intercepts are small and stable once fed: +0.08 to +0.09 on the
logit scale at every line from December 2024 onward. The full
table is in `outputs/fitted_params.json`.

**Unchanged from v1:** the data and every leak rule (quarantine
exclusion, priors last_update strictly before game date, asserted
in code); the fit/holdout split; the T2 minutes mixture and its
Gauss-Hermite integration; the Negative Binomial count family and
the alpha_eff posterior-variance term; the opponent turnover
context (same leak-safe construction, gamma refit at 0.78 under
the new shrink, adopted under v1's pre-set rule: holdout paired
win beyond 1.96 SE, pooled paired difference -0.00060 +/- 0.00013
here, -0.00055 +/- 0.00013 in v1); the per-line Beta calibration
procedure (five game folds, parameters refit inside each fold);
the priced join (same frame, same validated merge, 99.3% at date
shift 0); every rung priced from the same fitted count
distribution; the blend witness procedure; and all five bar
thresholds.

## Declared deviations and notes

1. **Population growth (disclosed above).** The holdout rule is
   v1's; the banked tables grew by one partial season (OPS-40)
   between the two builds. All comparisons use the in-run v1-form
   reproduction on the identical rows.
2. **The walk-forward layer is a deployment-form component, and
   its grade should be read as one.** It uses only completed
   games, so the shipped grade is an honest out-of-time grade of
   the model as it would run live, but it is not comparable to a
   frozen-parameter grade without the static column, which is why
   both are printed for every bar. A reader who wants the strict
   v1-protocol number has it: static form, bias fails at -1.39pp,
   everything else passes.
3. **Channel decomposition still not built** (v1's named upgrade
   2). The BNK-26 identity bridge now exists, but priors_v2 still
   carries no bad-pass / lost-ball channel split, and building
   leak-safe channel priors is a data build, not a refit. It
   remains the named next upgrade if this family is pushed
   further; the dispersion bar no longer depends on it.
4. **Priced-frame coverage defect unchanged:** 13,724 of 81,442
   rungs (16.9%) carry no player bridge and no realized outcome.
   The blend witness is unaffected in size.
5. **Process:** the first v2 run keyed the walk-forward
   shrinkage weight to the count of prior unique games instead
   of the pre-declared prior player-games, over-shrinking the
   intercepts roughly thirteen-fold (shipped bias -0.83pp on
   that run; all other bars already passed). Caught on review
   of the delta diagnostics, fixed to the declared unit, and
   the build rerun end to end; every number in this report is
   from the corrected run. Peak RSS 522 MB. The build ran
   under ~/workspace/.minutes-venv (system python3 has no
   parquet engine on this box).

## Race recommendation

MOD-STL-v2 passes all five bars and can be promoted from v1's
blend-witness-only status to a full Tier-2 blend component at
roughly the measured weight (c* = 0.28 against consensus), with
the walk-forward level layer treated as part of the model: any
consumer must run the monthly intercept update from completed
games, or it is consuming the static form, whose bias bar fails.
It is still not a standalone probability source for execution:
the priced-slice slope (0.73) and priced bias (-1.08pp) say the
books' selected slice grades harder than the population, and the
Dec 15 Prop Liquidity Recorder read on Kalshi steals fee drag
still gates any execution use. OPS-39's fleet verdict for steals
(blend-only) stands and is now backed by a model that clears the
probability bars as well.
