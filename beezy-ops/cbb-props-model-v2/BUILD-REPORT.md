# MOD-CBB-PROPS-v2: college basketball player props, second version (rebounds first, points second)

## The short version

**Rebounds: KILL, on the same prong as v1, but much closer.** The combined
v2 candidate (within-season recalibration plus minutes-dependent
dispersion) cuts the pooled bias from +2.56 points to +1.51 points and
improves every other graded number: log loss gain over the closing
consensus rises to +0.0051 with the lower bound at +0.0037, calibration
error falls to 0.0169, slope is 1.097, and blend uplift clears at every
weight. But the bias bar is 1.25 points, and +1.51 does not clear it.
Two of the three folds now sit inside the bar; the 2025-26 fold, at
+2.96, carries the failure. The executable bleed v1 showed at opening
prices is gone (the loss is no longer distinguishable from zero), but no
executable edge is demonstrated either. A probability source whose level
still misses its bar does not ship, so rebounds is killed at v2 as well.
The attribution is clean, though: the recalibration did nearly all of
the repair, and the dispersion change did essentially none of it.

**Points: unchanged from v1, and its one named defect is declared
structural.** The main-line slope defect (0.797 against the 0.85 floor)
was investigated under a rule committed before any correction was
considered: a fix would be applied only if the defect reproduced inside
the prior seasons, where a correction could have been specified without
touching the test folds. It did not reproduce. The defect is fold-level
drift amplified by a main-line population whose probabilities barely
move, and the one candidate correction (separate calibration layers for
main and alt rungs) failed its own out-of-sample check inside the prior
seasons. Points therefore stays exactly at v1: a Tier-2 blend-only
shadow source whose all-rungs configuration passes every bar.

Nothing wires live from this build.

## Design, stated before the results

Everything not named here is inherited from v1 unchanged: the BNK-24
frames, the sportsdataverse outcomes, the minutes-first bottom-up count
model, walk-forward folds 2023-24 / 2024-25 / 2025-26 against the
POWER-devig consensus close, the Tier-2 bars, and the executable grade
against the open at v1's stated cost rule (consensus open probability
plus 1 point, fire at an edge of at least +0.025, open probability inside
[0.15, 0.85], flat stakes). No fitting touches the test folds.

Rebounds keeps v1's model A (the opponent term stays rejected on v1's
ablation). The two targets named in v1's report, and only those two,
were implemented:

- **R1, within-season level recalibration.** Instead of one Platt layer
  per fold fit on prior seasons only, the calibration refits as the
  season progresses. For a game on a given date, the fit pool is all
  prior seasons' closing predictions plus the current season's closing
  predictions from strictly earlier dates; the fit is redone per date on
  the expanding pool and applied to that date's rows in both snapshots.
- **R2, minutes-dependent dispersion.** The Negative Binomial size
  parameter varies with expected minutes instead of taking one global
  value. Bands fixed in advance: expected minutes under 15, 15 to 22,
  22 to 28, and 28 or more. Each band's size is fit on the training
  seasons (2021-22 and 2022-23) with v1's method-of-moments formula on
  that band's rows; a band with fewer than 500 training rows or a
  non-positive denominator would have fallen back to the global value.
  No band needed the fallback.
- **R3, the combination**, is the pre-specified v2 candidate. The
  verdict rule was fixed in advance: rebounds passes only if R3 clears
  every Tier-2 prong on the all-rungs scope. If R3 failed, a passing
  single ablation would be reported as a lead for a future version, not
  shipped, because picking the best of three configurations on the test
  folds would be grading on the test set. (As it happens, no ablation
  passes either; see below.)

For points, the investigation used v1's saved per-rung predictions. The
committed decision rule: apply a correction only if a clean pseudo-fold
inside the prior seasons (Platt fit on 2021-22, applied untouched to
2022-23) reproduced a main-line slope below 0.85 under the global layer,
which would mark the defect as a rung-type property a correction could
target. Otherwise the defect is structural and points stays at v1.

## Control check

The R0 configuration is v1 exactly (global dispersion, prior-seasons
Platt). It reproduces v1's published rebounds numbers on every point
estimate: all-rungs log loss 0.6844 against consensus 0.6885, paired
gain +0.0041, calibration error 0.0256, slope 1.008, bias +2.56 points,
per-fold bias +3.03 / +0.69 / +3.63, executable grade 7,077 fires at
-2.5 percent with z = -1.95, low-line slice bias +2.33 and slope 1.216.
One bootstrap lower bound differs in the fourth decimal (+0.0025 here
against +0.0024 printed in v1) because the random stream is consumed in
a different order in a rebounds-only run; nothing else moves. The points
carry-forward was likewise recomputed from v1's saved predictions and
matches v1 exactly (all-rungs log loss 0.6904, calibration error 0.0116,
slope 0.977, bias +1.11; main-line slope 0.797). The v2 numbers below are
therefore read against a verified base.

## Rebounds results

### The ablation ladder (all priced close rungs, folds pooled, n = 46,292)

| Config | Model LL | Cons LL | Paired gain | Gain LB | ECE (bar 0.030) | Slope (bar 0.85-1.15) | Bias pp (bar 1.25) |
|---|---|---|---|---|---|---|---|
| R0 control (v1) | 0.6844 | 0.6885 | +0.0041 | +0.0025 | 0.0256 | 1.008 | +2.56 |
| R1 recalibration only | 0.6836 | 0.6885 | +0.0049 | +0.0034 | 0.0165 | 1.107 | +1.53 |
| R2 dispersion only | 0.6844 | 0.6885 | +0.0041 | +0.0025 | 0.0261 | 0.982 | +2.61 |
| R3 combined (v2 candidate) | 0.6834 | 0.6885 | +0.0051 | +0.0037 | 0.0169 | 1.097 | +1.51 |

Blend uplift for R3 clears with the lower bound above zero at every
weight from 0.15 to 0.40 (largest gain +0.0042 at weight 0.40), as it
does for R1. Every prong passes except the headline one.

### The combined candidate by scope

| Scope | n | Model LL | Paired gain | Gain LB | ECE | Slope | Bias pp |
|---|---|---|---|---|---|---|---|
| All rungs | 46,292 | 0.6834 | +0.0051 | +0.0037 | 0.0169 | 1.097 | +1.51 |
| Main line | 35,548 | 0.6837 | +0.0039 | +0.0023 | 0.0195 | 1.117 | +1.73 |
| Main, K>=3 | 24,352 | 0.6843 | +0.0045 | +0.0029 | 0.0235 | 1.086 | +2.17 |

Per-fold bias for R3 is +1.17 (2023-24), +0.31 (2024-25), and +2.96
(2025-26), against v1's +3.03 / +0.69 / +3.63. The first two folds are
now inside the bar. The pooled failure is one fold's failure.

Bias by line band on main lines, v1 against R3: lines at 4.5 and below
improve from +2.33 to +1.28 points; 4.5 to 6.5 from +2.96 to +1.92;
6.5 to 8.5 from +4.14 to +3.19; above 8.5 from +4.25 to +3.30. The
recalibration helps everywhere, but the top of the ladder keeps a level
error of more than 3 points even after the fix. The consensus itself
carries +4.77 points of bias on this population; R3 cuts the market's
level error by about two thirds and still misses the bar.

### What each target actually did

**Recalibration is a real, partial repair.** On its own (R1) it takes
the pooled bias from +2.56 to +1.53, drops calibration error from
0.0256 to 0.0165, and raises the paired gain. The month-by-month read
inside the folds shows the mechanism working as designed when the
season gives it time: in 2023-24 the bias runs +4.22 in January under
v1 and the recalibrated version has it at +2.27 in January, +0.56 in
February, and +0.43 in March. The reason it stalls in 2025-26 is
visible in the pool arithmetic. The expanding fit pool dilutes the
current season more each year: for the 2023-24 fold the prior pool is
roughly 4,000 closing rows from two thin early seasons against roughly
18,000 in-season rows, so current-season evidence dominates the refits
by February. For 2025-26 the prior pool is roughly 36,000 rows against
roughly 15,000 in-season, so the current season is a minority of its
own calibration pool all year, and that season's bias is present from
November (+2.89 under v1) rather than emerging mid-season. The refits
still help late (March +2.95 to +1.81) but cannot catch a level shift
that is there from the start and outvoted by three prior seasons. This
dilution pattern is a diagnosis from the pool sizes and the monthly
grades, stated as the leading explanation, not as a proven cause.

**Dispersion is a null for the level.** The training data shows a
strong pattern: fitted size by minutes band is 2.22 (under 15 expected
minutes, 68,702 training rows), 2.90 (15 to 22, 86,061 rows), 7.01
(22 to 28, 54,297 rows), and 13.38 (28 or more, 32,675 rows), against
the global 4.73. Low-minute players really are far more dispersed
relative to their mean than the global value allows. But applying those
band values (R2) moves the pooled bias from +2.56 to +2.61 and changes
nothing anywhere else that matters. The reason is mechanical: reshaping
a distribution around an unchanged mean barely moves the probability of
clearing a line hung near that mean, and the bias was never mainly a
tail-shape problem at the lines the books hang. The executable grade
for R2 is the worst of the four configurations (7,378 fires, -2.7
percent, z = -2.13), because the fatter low-minute tails manufacture
apparent edges at the open that are not there. This target is closed:
minutes-dependent dispersion, at least in band form, does not repair
the rebounds level.

**The combination adds nothing over recalibration alone.** R3 and R1
are within a few hundredths of a point of each other on bias in every
fold and every line band. The v2 candidate is R3 by the pre-committed
rule, and it fails on bias; R1 would fail the same prong at +1.53, so
the kill does not hinge on the combination rule.

### Executable grade vs the open (main lines, v1 cost rule)

| Config | Fires | Mean price paid | Flat-stake ROI | ROI 95% interval (date-clustered) | z |
|---|---|---|---|---|---|
| R0 control (v1) | 7,077 | 0.459 | -2.5% | [-5.2%, +0.2%] | -1.95 |
| R1 recalibration only | 5,054 | 0.448 | -1.1% | [-3.9%, +1.9%] | -0.71 |
| R2 dispersion only | 7,378 | 0.464 | -2.7% | [-5.4%, -0.1%] | -2.13 |
| R3 combined | 5,145 | 0.451 | -1.2% | [-4.3%, +1.5%] | -0.75 |

Quarter-Kelly log growth for R3 is -0.00001, effectively zero. The
recalibrated model fires less often and no longer loses money at a
rate distinguishable from zero, which is what an honest level repair
should do to v1's bleed. It does not demonstrate an edge, and none is
claimed.

### Low-line rebounds slice (main lines 0.5 to 4.5)

Under R3 the slice (21,419 rows, 60.3 percent of fold main lines)
grades: paired gain +0.0029 with the lower bound at +0.0011,
calibration error 0.0201, bias +1.28 points, slope 1.335. The bias
improves from v1's +2.33 but still sits just over the 1.25 bar, and the
slope is further above the 1.15 ceiling than v1's 1.216, so the slice
fails two prongs. At the open it fires 3,397 times for -1.3 percent
with the interval crossing zero (z = -0.67). Per the standing rule for
this slice, no edge is claimed: whatever the outside screen harvests in
this band, this model still does not reproduce it at opening prices,
and its probabilities in the band are not calibrated enough to ship.

## Points: the slope defect is structural

The v1 defect, restated: on main lines the calibrated slope is 0.797
against the 0.85 floor, while the all-rungs slope is 0.977 and every
all-rungs bar passes. The question was whether that sits in main-line
selection (which rung the book hangs as main) or in the distribution
itself.

What the saved v1 predictions show, descriptively: the pooled 0.797 is
an average of fold slopes of 1.377 (2023-24), 0.530 (2024-25), and
0.642 (2025-26), so the defect is not a stable property of main lines;
it flips sign by fold. The consensus shows the same instability on the
same rows (1.228, 1.223, 0.719). And the main-line population is one
where the slope statistic is fragile by construction: the middle 80
percent of calibrated main-line probabilities sit inside [0.46, 0.51],
because the main rung is hung near the player's expected value, so the
logit range the slope is fit on is very narrow and small fold-level
level shifts swing it widely. Main-line calibration error (0.0091) and
bias (+0.57 points) are in fact the best of any scope in the build.

The decision input, from prior seasons only: the pseudo-fold (Platt fit
on 2021-22, applied to 2022-23) gives a main-line slope of 1.015 under
the global layer, in range, with the all-rungs slope at 1.169. The
in-pool residual main-line slope is 0.906, also in range. The reverse
pseudo-fold (fit on 2022-23, applied to 2021-22) gives 0.813 on main
lines, marginally under the floor, but the all-rungs slope is 0.864 in
the same direction, so even there the softness is model-wide rather
than main-specific. Under the committed rule, the defect does not
reproduce as a rung-type property in the data a correction would have
been specified from, so no correction is applied.

The one candidate correction was still checked where checking is
legitimate, inside the prior seasons: separate Platt layers for main
and alt rungs, fit and applied across the two pseudo-folds. Forward,
the main-line slope moves from 1.015 to 1.082, both in range, nothing
to repair. Reverse, the main-line slope improves from 0.813 to 0.936
but the all-rungs slope collapses from 0.864 to 0.574, because the alt
layer is fit on 375 to 397 rows (the early-season panels carry almost
no alt rungs: 772 of 11,423 pooled prior-season closing rows) and its
instability swamps the pooled grade. A correction that helps one
direction, does nothing in the other, and breaks the passing all-rungs
configuration in one of them is not a defensible, pre-specifiable fix.
The defect is declared structural: fold-level drift in a compressed
probability range, not a selection effect and not a distribution
defect with a named repair. Points remains at v1, a Tier-2 blend-only
shadow source at weights 0.15 to 0.40, with the main-line slope noted
as a known measurement property of the population rather than a
repairable flaw.

## Verdicts

- **Rebounds: KILL at v2.** The combined candidate clears every Tier-2
  prong except bias, where +1.51 points pooled misses the 1.25 bar.
  The failure is concentrated in the 2025-26 fold (+2.96) and in main
  lines above 6.5 (+3.19 at 6.5 to 8.5, +3.30 above 8.5). Named leads
  for a future version, recorded here and not pursued in this build:
  a recalibration that weights current-season evidence over the
  expanding prior pool (or fits the in-season layer on in-season data
  alone over a prior-season offset), aimed at the dilution pattern;
  and a separate answer for the high-line level, which neither named
  target touched. The fitted artifacts stay on disk for diagnosis and
  are not to be consumed.
- **Points: PASS stands, unchanged from v1** (Tier-2 blend-only,
  shadow). No v2 change was made to the market, by the committed
  diagnostic rule.

## Deliverables and state

- Code: `build_model.py` in this folder (rebounds, four configurations,
  rerunnable end to end), plus `points_diagnostic.py` and
  `points_pseudo_check.py` for the points investigation.
- Predictions (every rung, both snapshots, raw probabilities under both
  dispersions and calibrated probabilities for all four configurations):
  `outputs/preds_rebounds_v2.parquet`.
- Full metrics: `outputs/metrics.json`. Kill-ledger rows:
  `outputs/kill_ledger_rows.json`.
- Registry: MOD-25, mod-cbb-props-v2.
- Nothing wired live. Points remains a shadow-grade blend source at
  v1; rebounds remains killed as a probability source.
