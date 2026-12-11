# MOD-NHL-PTS-v1 (NHL-12) - Build Report

Built: Dec 2, 2026. Lane: `mod-nhl-pts-v1`. Code: `code/build.py`.
Outputs: `outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per player-game, both variants' raw and
calibrated probabilities on every rung), `outputs/build.log`.
Shadow output only; nothing served, wired, or armed; no desk or fleet
process touched; WORKSTREAMS.md not edited (coordinator updates the
registry).

## Verdict up top

**PARTIAL. The model is well calibrated on the full holdout population
and clears the ECE, slope, and bias bars with room, but it fails the
price bar on the points panel: against the devigged median-book
points consensus the optimal blend weight is only c* = 0.04 with
bootstrap P(c* > 0) = 0.71, against a bar of c* at least 0.15 with
P at least 0.90. The goals translation also stays locked: T-BAR-1
and T-BAR-3 fail, T-BAR-2 is ungradeable as specified, and only
T-BAR-4 passes, so these probabilities may not inform MOD-NHL-G.**

On the strict out-of-time holdout (regular season games on or after
2024-10-01, n = 96,591 skater-games with expected TOI at least 12
minutes), the shipped model posts pooled log loss 0.3257, ECE 0.0042
(bar < 0.025), calibration slope 0.989 (bar [0.88, 1.12]), and bias
+0.42pp (bar under 1.25pp absolute). Count kappa is 0.959. The
population calibration is genuinely good. The failure is specific to
the priced slice: books line a selected population (base rate 47.0%
at the points lines vs 36.0% on the full population at line 0.5), and
on that slice the model's slope compresses to 0.71 and it adds almost
nothing over consensus on points. On the assists panel the same model
does earn blend weight (c* = 0.22, P = 1.000, n = 43,346), so the
signal is real but thinner than the bar on the headline market.
Against the flat position-prior baseline on the priced points set,
the shipped model improves log loss by 0.0210 plus or minus 0.0015
paired, so this is a real model that is not yet a price-beating one.

## Headline section: the copula ablation (owner-mandated)

Question: does the joint (goals, assists) distribution need explicit
dependence, or is conditional independence given the player-game means
enough? Neither the NBA combos copula kill (MOD-03e) nor the DD
copula ship (MOD-17) was treated as evidence here; both variants were
fit from scratch on the fit window and graded paired on the same
holdout rows.

Variants:

- **(a) Conditional independence.** Goals and assists are independent
  Negative Binomials given their means (alpha_G = 0.04, alpha_A =
  0.04, fit-window likelihood). The points distribution is their
  convolution (FFT, support 0 to 24).
- **(b) Copula variant.** A shared gamma frailty on the latent
  scoring rates: G given W is Poisson(mu_G x W), A given W is
  Poisson(mu_A x W), W gamma with mean 1 and variance phi. This is a
  latent-rate copula (the shared frailty induces Clayton-type
  dependence on the latent rates and positive correlation between
  the counts); it was chosen over a Gaussian latent copula because
  it has a closed-form joint pmf and a closed-form points
  distribution (Negative Binomial with alpha = phi), so the paired
  grade is exact rather than Monte Carlo. The joint pmf was verified
  to normalize to 1 within 0.002 on test means before any grading.
  Fit-window joint likelihood chose phi = 0.02, the floor of the
  fitted grid, in the full fit and in all five calibration folds.

Paired grades (holdout, n = 96,591; game-cluster bootstrap, B =
1,000; differences are frailty minus independence, negative favors
the copula):

| surface | independence LL | copula LL | paired diff | SE | 95% CI | P(copula better) |
|---|---|---|---|---|---|---|
| P(PTS >= 1) | 0.608305 | 0.608308 | +0.0000031 | 0.0000023 | [-0.0000012, +0.0000076] | 0.086 |
| P(PTS >= 2) | 0.281177 | 0.281177 | +0.0000001 | 0.0000014 | [-0.0000028, +0.0000028] | 0.463 |
| pooled lines 0.5/1.5/2.5 | 0.325686 | 0.325685 | -0.0000009 | 0.0000011 | [-0.0000031, +0.0000011] | 0.793 |
| full points count distribution | 0.865036 | 0.865034 | -0.0000018 | 0.0000036 | [-0.0000088, +0.0000054] | 0.708 |

**Ablation verdict: a statistical dead heat, and that is the
finding.** Every paired difference is at least an order of magnitude
smaller than what would matter for pricing, and every confidence
interval contains zero. The fitted dependence itself says why: the
joint likelihood drives phi to the grid floor (0.02), which means
that once the player-game means (expected TOI and EB-shrunken
scoring rates) are conditioned on, there is almost no residual
goals-assists dependence left in the data for a copula to capture.
What dependence exists in raw (goals, assists) pairs is carried by
the means, not by the joint tail. Under the pre-set ship rule
(pooled surface diff plus count diff, ship the lower total), the
frailty variant ships by a combined margin of 0.0000027 log loss per
row, a margin far inside one standard error; the report records this
as a coin-flip ship, not as evidence for the copula. If a future
lane wants dependence, it will have to come from structure the means
do not already carry (true shift-level linemate co-occurrence), not
from a latent-rate copula on top of these means. The kill-ledger row
carries both paired numbers (see below).

## Headline grades (holdout on or after 2024-10-01, expected TOI at least 12 min, n = 96,591)

### Probability grade by line (shipped variant: frailty, own Beta calibration)

| line | base rate | log loss | slope | ECE | bias |
|---|---|---|---|---|---|
| 0.5 | 36.0% | 0.6083 | 0.948 | 0.0096 | +0.57pp |
| 1.5 | 9.5% | 0.2812 | 0.937 | 0.0049 | +0.49pp |
| 2.5 | 2.1% | 0.0876 | 0.961 | 0.0020 | +0.20pp |
| pooled | 15.8% | 0.3257 | 0.989 | 0.0042 | +0.42pp |

The independence variant grades identically to three decimals on
every line (pooled log loss 0.3257, slope 0.990, ECE 0.0042), which
is the ablation result restated. Secondary assists surfaces
(calibrated): line 0.5 log loss 0.5358, slope 0.935, ECE 0.0068,
bias +0.46pp; line 1.5 log loss 0.1661, slope 0.975, ECE 0.0020.
Raw (uncalibrated) pooled reference for the shipped variant: the
raw model already grades slope 1.02 to 1.13 by line with ECE 0.0177
at line 0.5; calibration is a small correction, not a rescue. Count
kappa 0.959 (realized points variance runs about 4% below the fitted
dispersion). Pooled ECE equals pooled bias to the digits shown
because the bias is one-signed (positive) in every decile bin; both
numbers are reported as computed.

### Price grade (priced holdout rows joined on name and date)

Points panel (n = 40,890 joined holdout lines, 0.5 and 1.5 only; the
panel carries no 2.5 rung):

| set | model cal | consensus | flat prior |
|---|---|---|---|
| points lines | LL 0.6809, slope 0.706, ECE 0.0232, bias -0.98pp | LL 0.6711, slope 1.078, ECE 0.0055, bias +0.15pp | LL 0.7019, slope 0.531 |

Blend witness, points: p(c) = (1 - c) x consensus + c x model.
c* = 0.04, bootstrap mean 0.037, P(c* > 0) = 0.71 (B = 300
game-cluster resamples). Log loss at c* is 0.67110 vs consensus alone
0.67112: the blend gain is negligible. **Bar FAIL.**

Blend witness, assists (secondary, n = 43,346): c* = 0.22, bootstrap
mean 0.208, P(c* > 0) = 1.000; log loss at c* 0.62325 vs consensus
0.62368 and model alone 0.62978. The assists surface would clear the
witness bar on its own; the points surface, the headline market of
the brief, does not, and the bar is graded on points.

Join coverage, stated honestly: the points panel holds 67,469 rows,
45,616 of them in the holdout window. Name-plus-date matching to the
box master joined 40,890 holdout lines (89.6% of holdout panel rows;
38,698 at line 0.5 and 2,192 at line 1.5) after dropping 65 ambiguous
duplicate matches. Unjoined panel rows are mostly players with no
matching box-master skater-game that date (scratches and name
variants the accent-folded normalization does not bridge).

## Bar-by-bar check

| bar | threshold | shipped value | result |
|---|---|---|---|
| ECE (pooled population) | < 0.025 | 0.0042 | PASS |
| calibration slope (pooled population) | [0.88, 1.12] | 0.989 | PASS |
| bias (pooled population) | under 1.25pp absolute | +0.42pp | PASS |
| blend witness (points panel) | c* at least 0.15, P(c*>0) at least 0.90 | c* 0.04, P 0.71, n 40,890 | FAIL |

## Translation bars (T-BARs, witness to MOD-NHL-G)

Paired surfaces exist in the banked stores (points, assists, and
goals median panels all join), so all four bars were attempted.
Triple-joined paired holdout (points, assists, and goals panels on
the same player-date, all at line 0.5): n = 21,811, above the 400
floor. The goals panel starts 2025-03-14 and carries line 0.5 only,
which is why the paired set is a subset of the full holdout.

| bar | result | detail |
|---|---|---|
| T-BAR-1 dual-surface joint calibration | FAIL | Points surface ECE 0.0232 (pass) but slope 0.706 (needs [0.85, 1.15]); goals surface ECE 0.0026, slope 0.984 on n = 45,445 (both pass). The points priced-slice slope is the failure. |
| T-BAR-2 zero translation basis bias | UNGRADEABLE | The pass threshold expression is truncated in RUL-20261201-C as rendered (the formula cell is cut off mid-expectation), so no threshold exists to grade against. Statistic reported instead: max quartile absolute translation residual 0.0964 across proxy-probability quartiles (n = 21,811). |
| T-BAR-3 positive information gain | FAIL | Translated goals probability grades worse than the model's own unconditioned anytime-goal marginal: delta LL +0.0031 plus or minus 0.0010 paired, P(translation better) = 0.001, against a requirement of delta LL at most -0.0015 with P at least 0.90. The panel translation adds noise on this paired set. |
| T-BAR-4 Frechet and no-arbitrage invariance | PASS | 0 violations above 1e-4 across all 96,591 holdout rows (anytime-goal probability never exceeds anytime-point probability; points rungs monotone). The translation formula also produced 0 out-of-bounds values before clipping on the paired set. |

**Translation stays locked at weight 0**, exactly the outcome the
brief flagged as likely. These probabilities may not inform
MOD-NHL-G until a future refit clears T-BAR-1 and T-BAR-3 (and
T-BAR-2 is gradeable).

## Kill-ledger row

{slot: nhl_points, baseline_LL: 0.70189, treatment_LL: 0.68093,
paired_SE: 0.00145, slope_before: 0.531, slope_after: 0.706, verdict:
PARTIAL}. Saved in `outputs/kill_ledger_row.json`, which also carries
the main grade and the copula ablation paired numbers (independence
pooled surface LL 0.325686 vs copula 0.325685, paired SE 0.0000011;
count distribution 0.865036 vs 0.865034, paired SE 0.0000036).
Baseline and treatment here are the flat position-prior model and
the shipped calibrated model on the joined priced points holdout
(n = 40,890), paired by game-cluster bootstrap: the shipped model
beats the flat prior by 0.0210 plus or minus 0.0015 log loss per row.

## The model

- **Exposure**: expected TOI per game from trailing player TOI,
  EB-shrunken toward the fit-window position mean with an 8-game
  prior: expTOI = (prior TOI + 8 x pos mean) / (prior games + 8).
  Strictly prior games only, expanding window.
- **Rates**: goals and assists per minute from trailing totals,
  EB-shrunken toward fit-window position priors with a 600-minute
  prior. mu_G = expTOI x goal rate; mu_A = expTOI x assist rate x
  (linemate factor)^gamma. The EB assist rate is the IPP-bearing
  term: it is the player's trailing assists per minute, and assists
  per team goal (the IPP proxy) is computed and banked per row.
- **Linemate conditioning**: the linemate factor is the player's
  trailing team goals per game (shrunk toward the fit-window league
  mean 3.02 per team-game with a 12-game prior, ratio clipped to
  [0.6, 1.5]). The fit-window likelihood chose **gamma = 0.0** in the
  full fit and in all five folds: at the total-assist level, the
  player's own trailing assist rate already absorbs the linemate
  signal, and an extra multiplier on top of it does not improve
  fit-window likelihood. This is reported as a result, not hidden:
  the brief's conditioning structure was fit and the data set its
  weight to zero (see deviations).
- **Dispersion**: Negative Binomial alphas measured on the fit
  window by likelihood: alpha_G = 0.04, alpha_A = 0.04. Points
  dispersion under independence comes from the convolution; under
  the copula it is the frailty phi = 0.02.
- **PP split**: power-play points get their own trailing EB rate
  (mu_PPP banked per row), graded descriptively only, because the
  box master carries no PP TOI denominator and no PPP price panel
  exists in the bank. On holdout rows with observed PP points
  (n = 96,524), predicted PPP per game 0.0879 vs actual 0.1075: the
  PP rate underpredicts by about 0.02 counts per game (see data
  defects).
- **Calibration**: out-of-fold Beta (logit-linear) per line per
  variant, fit on fit-window rows only. Five game folds; within each
  fold (gamma, alpha_G, alpha_A, phi) are refit on the other folds
  and the held fold's raw probabilities come from those refits, so
  each variant's calibration trains on genuinely out-of-fold
  predictions from its own variant. Fold refits were stable (gamma
  0.0 everywhere, alpha_G 0.02 to 0.06, alpha_A 0.02 to 0.04, phi
  0.02 everywhere). Fitted Betas are near identity.
- **All rungs**: lines 0.5, 1.5, 2.5 for points and 0.5, 1.5 for
  assists are all priced from the same fitted joint distribution.

## Data and bridge accounting

Universe: skater box master, regular season only (game_type = 2;
the file also carries game_type 1 preseason, 25,646 rows, and
game_type 3 playoffs, 23,293 rows, both excluded), goalies excluded,
TOI above zero required: 317,979 skater-games from 2019-09-15
(preseason dates excluded) through 2026-11-14. Splits asserted in
code: fit window date before 2024-10-01, holdout on or after
2024-10-01. Population for grading: expected TOI at least 12
minutes, giving 194,290 fit rows and 96,591 holdout rows. A leak
assertion recomputed prior-game counts from raw data for 30 sampled
rows and passed; every trailing feature is a shifted expanding sum
over strictly prior games in date and game order. The MoneyPuck
season aggregates (player_strength_toi.csv, player_onice.csv,
lines_banked.csv, linemates.csv) were **not** used as features: they
are season-level aggregates with no per-game vintage, so any use
against a mid-season game would leak; linemate context was built
from the box master itself instead (trailing team goals in the
player's own games), per the brief's fallback instruction.

Price witness handling follows the SOG-v2 lane's treatment of the
same store: the median pair (med_over_dec, med_under_dec) is
devigged proportionally, fair_over = (1/over) / (1/over + 1/under),
per line, and the model probability is taken at the panel's own
line, never cross-paired.

## Declared deviations

1. **Primary and secondary assists (A1, A2) are not split.** The
   box master carries total assists only; no banked store in this
   lane's inputs separates primary from secondary assists, so the
   brief's (G, A1, A2) vector is fit as (G, A) with A at the total
   level. The 3x harder shrinkage for secondary assists therefore
   has nothing to attach to. Named first upgrade: a PBP-derived
   A1/A2 split banked per player-game.
2. **EV and PP rate split is partial.** PP goals are in the box
   master for all seasons, but PP assists and PP points exist only
   from season_year 2021 onward (about 99% coverage from 2021, 0%
   before). There is also no per-game PP TOI, so PP rates are per
   minute of total TOI, not per PP minute. The shipped points model
   therefore fits totals (fully observed in every season) and banks
   mu_PPP as a descriptive head rather than summing EV and PP
   components into the points mean.
3. **Linemate coupling is team-level, not line-level.** With no
   leak-safe per-game line combinations banked, linemate goal
   expectation is the trailing team goals per game in the player's
   own games, not the summed goal expectation of his actual on-ice
   linemates. The fit then set the coupling weight gamma to zero
   (above), so the shipped model's assists are conditioned on
   linemate context only through the player's own trailing rate.
4. **Copula family.** The brief allowed Gaussian or Student-t on
   latent rates. The shipped ablation uses a shared gamma frailty
   on the latent rates instead, because it grades exactly (closed
   form joint and points distributions) where a Gaussian latent
   copula on discrete NB marginals would need per-row bivariate
   normal CDFs or Monte Carlo. The dependence question the ablation
   exists to answer is the same, and the answer (near-zero residual
   dependence, phi at the grid floor) does not turn on the family.

## Data-defect notes

- **Priced-slice slope compression.** The model's pooled slope is
  0.989 on the full population and 0.706 on the priced points slice.
  Books line high-TOI, high-rate skaters (priced base rate 47.0% at
  the over), and on that slice the trailing-rate model separates
  players less than the market does. This single defect drives both
  the c* failure and the T-BAR-1 failure. Anyone quoting the
  population slope for priced use would be overstating the model.
- **PP points underprediction.** mu_PPP runs about 18% light
  (0.0879 predicted vs 0.1075 actual per game). The PP trailing rate
  is diluted because pre-2021 games contribute TOI to the trailing
  denominator with no observed PP points in the numerator (the
  columns are empty, not zero, before season_year 2021, and the
  cumsum treats them as zero production). The totals model is
  unaffected; the PPP head should not be used until its trailing
  window is restricted to the observed era.
- **Points panel line coverage.** The median points panel carries
  only lines 0.5 (63,452 rows) and 1.5 (4,017 rows); there is no
  2.5 rung to witness, so the price grade cannot speak to the 2.5
  surface at all. The goals panel is thinner still: it starts
  2025-03-14, which caps the T-BAR paired set at 21,811 rows.
- **Assists panel c* passes while points fails.** The same model
  earns c* = 0.22 (P = 1.000) on assists and c* = 0.04 (P = 0.71) on
  points. The gap is a property of the two priced populations, not
  of the fit; it is recorded so the points failure is not read as a
  whole-model failure, and so the assists pass is not read as
  clearing the brief's bar, which names the points panel.
- **Memory envelope.** Peak RSS for the build was 832 MB, above the
  roughly 600 MB target in the brief. The overshoot comes from the
  194k-row fit population carried with full trailing features plus
  both variants' pmf matrices during grading. No failure resulted,
  but the next lane on this population should slim the feature frame
  before the grading stage.

## What changed during the build (process record)

- One run, no reruns: every number in this report is from the single
  shipped run in `outputs/build.log`. The frailty joint pmf
  normalization check and the 30-row leak assertion both ran inside
  the build before any grading and passed.
- The ship rule for the ablation (combined paired diff across the
  pooled surfaces and the count distribution) was fixed in code
  before the holdout was graded; it selected the frailty variant by
  0.0000027 log loss per row, inside noise, and the report says so
  rather than dressing the coin flip up as a copula win.

## Race recommendation

Enter MOD-NHL-PTS-v1 as a shadow probability for internal research
only, at no blend weight against the points consensus (the measured
c* is 0.04) and a modest witness weight on assists (c* = 0.22) if a
consumer needs one. Do not wire it to MOD-NHL-G: the translation
bars fail or are ungradeable, so translation stays locked. The two
named upgrades, in order: (1) attack the priced-slice slope
compression, which is the defect behind both failures; the likely
missing pieces are the ones Luc flagged for hockey depth on Dec 2
(power-play TOI splits, specific linemates, quality of competition),
all of which separate top-unit skaters from the rest of the priced
population in a way trailing box-score rates do not; (2) bank a
PBP-derived primary and secondary assist split plus per-game PP
TOI, which unlocks the brief's actual (G, A1, A2) by EV and PP
target and fixes the PPP head. The copula question is closed for
this mean structure: do not spend another lane on latent-rate
dependence until the means themselves change.
