# MOD-CBB-PROPS-v3: college basketball player props, third version (rebounds only)

## The short version

**Rebounds: PASS, Tier-2 blend-only, shadow. The bias bar is cleared
for the first time.** The v3 candidate is one change on top of v2's
combined configuration: the within-season recalibration now weights
the current season so it is not diluted by the expanding prior pool.
That single change takes the pooled bias from +1.51 points to +1.03
points against the 1.25 bar, and every other prong clears with it:
log loss gain over the closing consensus +0.0055 with the lower bound
at +0.0038, calibration error 0.0130 against a 0.030 bar, slope 1.139
inside [0.85, 1.15], and blend uplift positive with the lower bound
above zero at every weight from 0.15 to 0.40. The pass is pooled, and
two honest qualifications travel with it: the 2025-26 fold on its own
is still over the bar at +1.98, and main lines above 6.5 still carry
+2.76 points of bias. Both are stated in full below.

**The second pre-specified change was not built, by its own gate.**
The high-line level term was to be fitted only if prior data supported
a stable coefficient. It did not: the fold-start fits on prior pools
give +0.004, -0.065, and -0.060 across the three folds, disagreeing in
sign and never reaching twice the standard error. Per the rule fixed
before any v3 grading, change 2 was dropped and the candidate is
change 1 alone. Nothing was forced.

Points is not touched by this build. Its v1 PASS (Tier-2 blend-only,
shadow) stands, and v2 declared its main-line slope defect structural.

Nothing wires live. A pass here is a shadow-grade probability source
only.

## Design, stated before the results

Everything not named here is inherited from v2 (and v1) unchanged: the
BNK-24 frames, the sportsdataverse outcomes, the minutes-first
bottom-up count model with model A (no opponent term), band dispersion
(R2's fitted bands, a closed target carried only because the control
is R3), walk-forward folds 2023-24 / 2024-25 / 2025-26 against the
POWER-devig consensus close, the Tier-2 bars, and the executable grade
against the open at v1's cost rule (consensus open probability plus 1
point, fire at an edge of at least +0.025, open probability inside
[0.15, 0.85]). No fitting touches the test folds: every calibration
fit at game date d uses prior seasons' close rows plus current-season
close rows from dates strictly before d.

- **Control: R3**, v2's combined configuration (band dispersion plus
  unweighted within-season recalibration), recomputed by v2's own code
  path inside this build. It must reproduce v2's published numbers
  before any v3 number is read.
- **Change 1 (V3a): current-season-weighted recalibration.** In v2's
  recalibration fit at date d of test season S, the pool is P
  prior-season close rows plus I_d in-season close rows, all at weight
  1, so the current season's share of the fit falls as the priced pool
  expands across years (2025-26: roughly 36,000 prior rows against
  roughly 15,000 in-season). Change 1 gives prior-season rows a sample
  weight w_d and in-season rows weight 1, where, with I_MIN = 250:
  rho_d = min(1, I_d / I_MIN) is the ramp, w*_d = min(1, I_d / P) is
  the pool-share target, and w_d = (1 - rho_d) + rho_d * w*_d. At
  I_d = 0 this is exactly v2. Once the ramp completes and I_d <= P,
  the in-season effective mass is exactly one half. Once I_d > P,
  w_d = 1 and the in-season share exceeds half on its own. Refit
  cadence is unchanged from v2.
- **Change 2 (V3b): high-line level term.** The calibration fit would
  gain a second feature, h = 1 for a main line above 6.5, fitted
  jointly with the Platt slope and intercept on the same strictly
  prior pools. It is built only if a stability gate passes: fitting
  the two-feature model once per fold on that fold's prior-seasons
  pool must give, for every fold, at least 300 rows with h = 1, one
  shared sign for the coefficient, each coefficient at least twice
  its standard error, and each at most 1.0 in absolute value. If the
  gate fails, change 2 is not built and the candidate is change 1
  alone.
- **Combined (V3c)** would be change 1 plus change 2 in one fit, and
  was the pre-specified candidate only if the gate passed.
- **Verdict rule, fixed in advance:** rebounds passes iff the
  candidate clears every Tier-2 prong on the all-rungs scope
  (|bias| < 1.25 points, ECE < 0.030, slope in [0.85, 1.15], paired
  gain lower bound above zero, blend uplift lower bound above zero at
  every weight in [0.15, 0.40]). A passing single ablation does not
  ship if the candidate fails.
- **Stop rule, fixed in advance:** if the candidate fails the bias
  bar, this recalibration line of attack is exhausted and no v4 of
  the same shape is to be proposed; what is left would be a
  fundamentally different level model or fresh-season forward data.
  The candidate did not fail the bias bar, so the stop rule does not
  fire. What remains open anyway is listed under Cautions.

A note on provenance: the first attempt at this lane left a complete
builder script in this folder and an empty outputs folder. The script
was inspected line by line before use; it implements exactly the
design above (its header states the same rules), so it was run as
found rather than rewritten. The control check below is the evidence
that the inherited machinery is intact.

## Control check

R3 recomputed inside this build reproduces v2's published rebounds
numbers on every point estimate: all-rungs log loss 0.6834 against
consensus 0.6885, paired gain +0.0051 with the lower bound at +0.0037,
calibration error 0.0169, slope 1.097, bias +1.51 points pooled, and
per-fold bias +1.17 / +0.31 / +2.96. The R0, R1, and R2 configurations
also reproduce v2 exactly (bias +2.56, +1.53, +2.61). The v3 numbers
below are read against a verified base.

## Change 2 stability gate: not supported

Fold-start fits of the two-feature model on each fold's prior-seasons
pool (raw probabilities from the band-dispersion model, as R3 uses):

| Fold | Prior pool rows | Rows with h = 1 | Coefficient on h | Std. error | Ratio |
|---|---|---|---|---|---|
| 2023-24 | 3,700 | 839 | +0.004 | 0.085 | 0.0 |
| 2024-25 | 21,657 | 2,747 | -0.065 | 0.042 | 1.6 |
| 2025-26 | 34,917 | 4,200 | -0.060 | 0.033 | 1.8 |

The gate fails on two of its conditions: the 2023-24 coefficient has
the opposite sign (and is zero to any reasonable reading), and no fold
reaches twice its standard error. The two later folds agree with each
other (about -0.06 logits, which would trim high-line probabilities
slightly), but a term that the earliest fold's prior data does not see
at all is not the stable, pre-specifiable term the design required.
Change 2 was therefore not built: there are no V3b or V3c grades, and
the v3 candidate is V3a alone. This is the gate doing its job. The
prior data does not support a stable high-line level term.

## Results

### The ladder (all priced close rungs, folds pooled, n = 46,292)

| Config | Model LL | Cons LL | Paired gain | Gain LB | ECE (bar 0.030) | Slope (bar 0.85-1.15) | Bias pp (bar 1.25) |
|---|---|---|---|---|---|---|---|
| R3 control (v2 candidate) | 0.6834 | 0.6885 | +0.0051 | +0.0037 | 0.0169 | 1.097 | +1.51 |
| V3a weighted recalibration (v3 candidate) | 0.6830 | 0.6885 | +0.0055 | +0.0038 | 0.0130 | 1.139 | +1.03 |
| V3b / V3c | not built (gate failed) | | | | | | |

### The candidate by scope

| Scope | n | Model LL | Paired gain | Gain LB | ECE | Slope | Bias pp |
|---|---|---|---|---|---|---|---|
| All rungs | 46,292 | 0.6830 | +0.0055 | +0.0038 | 0.0130 | 1.139 | +1.03 |
| Main line | 35,548 | 0.6833 | +0.0044 | +0.0028 | 0.0139 | 1.165 | +1.21 |
| Main, K>=3 | 24,352 | 0.6837 | +0.0051 | +0.0034 | 0.0166 | 1.128 | +1.66 |

Per-fold bias for the candidate is +1.18 (2023-24), -0.25 (2024-25),
and +1.98 (2025-26), against the control's +1.17 / +0.31 / +2.96.
Blend uplift clears with the lower bound above zero at every weight
from 0.15 to 0.40 (largest gain +0.0045 at weight 0.40), on all three
scopes.

### What change 1 did, and where

The weighting rule behaves as specified. In the 2025-26 fold the
prior weight settles at 0.43 and the in-season effective share sits at
exactly one half from the ramp's end onward; in 2024-25 the share is
also one half (prior weight 0.61). In 2023-24 the in-season rows
(17,942) outnumber the thin prior pool (3,700), so the weight returns
to 1 and the share ends at 0.83 on its own.

The monthly read inside 2025-26 shows where the repair operates.
November is essentially unchanged (+2.89 against the control's
+3.02): in the season's first weeks the in-season pool is a few
hundred rows, the ramp is still short, and no weighting of a small
pool can outvote the prior seasons yet. From December on the current
season's own level takes hold: December +1.75 (control +3.26),
January +2.96 (+4.18), February +2.04 (+3.17), March +0.98 (+1.81).
That is the dilution mechanism v2 diagnosed, addressed directly: the
season's level shift is present from November, and the fix lets the
fit believe the current season about it months earlier than v2 could.
It cannot fix November itself, because in November there is almost no
current-season evidence to weight. That exposure is structural to any
recalibration of this shape and is stated here rather than smoothed
over.

### The high-line population, without change 2

Bias by main-line band, control against candidate: lines at 4.5 and
below improve from +1.28 to +0.75 points; 4.5 to 6.5 from +1.92 to
+1.42; 6.5 to 8.5 from +3.19 to +2.74; above 8.5 from +3.30 to +2.84.
Pooled above 6.5, the candidate sits at +2.76 points (n = 5,225)
against the consensus's own +6.56 on the same rows, with per-fold
reads of +3.44 / +1.25 / +3.25. The weighted recalibration helps the
top of the ladder along with everything else, because the level it
corrects is partly shared, but the slice remains more than twice the
bar. The pass in this report is a pooled-population statement. Anyone
consuming these probabilities for main lines above 6.5 is consuming a
slice that is still biased high, and the failed gate means this build
offers no dedicated repair for it.

### Executable grade vs the open (main lines, v1 cost rule)

| Config | Fires | Mean price paid | Flat-stake ROI | ROI 95% interval (date-clustered) | z |
|---|---|---|---|---|---|
| R3 control | 5,145 | 0.451 | -1.2% | [-4.3%, +1.5%] | -0.75 |
| V3a candidate | 4,497 | 0.448 | -0.1% | [-3.4%, +2.8%] | -0.03 |

Quarter-Kelly log growth for the candidate is +0.0002, effectively
zero. The candidate fires less often than the control and its opening
grade is flat to any reasonable reading: no bleed, and no demonstrated
edge. None is claimed. As with points, the value here is a calibrated
probability source for blending, not a standalone betting signal at
opening prices.

### Low-line rebounds slice (main lines 0.5 to 4.5)

Under the candidate the slice (21,419 rows, 60.3 percent of fold main
lines) grades: paired gain +0.0031 with the lower bound at +0.0014,
calibration error 0.0188, bias +0.75 points, slope 1.385. The level
problem in this band is fixed (v1 read +2.33, v2 +1.28), but the slope
is further above the 1.15 ceiling than in either prior version, so the
slice still fails a prong of its own. At the open it fires 2,990 times
for -0.5 percent with the interval crossing zero (z = -0.24). Per the
standing rule for this slice, no edge is claimed: the outside screen's
population still does not reproduce as an opening-price edge here, and
the slice's probabilities, while level-true, are too sharp to ship on
their own account. The pooled pass does not rest on this slice and
does not rescue it.

## Cautions that travel with the pass

- **The pass is pooled; the newest fold is not inside the bar on its
  own.** 2025-26 bias is +1.98. That fold is the closest of the three
  to the population a live consumer would face, and its November
  exposure (above) is a property of the method, not of the fold. A
  forward read on the 2026-27 season, once its outcomes complete, is
  the natural confirmation and the honest next check on this pass.
- **Slope is near the top of its band.** All-rungs slope is 1.139
  against a 1.15 ceiling, and on the main-line scope it is 1.165,
  over the ceiling. The verdict scope fixed in advance is all rungs,
  where every prong clears, so the pass stands; but the weighting
  sharpens the probabilities somewhat, and a future fold could push
  the slope prong the way the bias prong went in v1 and v2.
- **Main lines above 6.5 remain biased high** (+2.76 pooled), and the
  one pre-specified repair for that slice was not supported by prior
  data. Treat the top of the ladder as a known-defect region of an
  otherwise passing source.

## Verdict

- **Rebounds: PASS at v3 (Tier-2 blend-only, shadow).** The candidate
  (R3 plus current-season-weighted recalibration) clears every Tier-2
  prong on the all-rungs scope: bias +1.03 points against the 1.25
  bar, calibration error 0.0130, slope 1.139, paired gain +0.0055 with
  the lower bound at +0.0038, blend uplift lower bound above zero at
  every weight from 0.15 to 0.40. Change 2 was not built; its
  stability gate failed on the prior data, and the report records
  that as a finding, not a near miss to be retried informally. The
  stop rule does not fire. What is left, if the pass is ever to be
  strengthened rather than merely confirmed, is forward evidence: the
  2026-27 season graded as it completes, and a separate answer for
  the above-6.5 level, which neither the recalibration line nor the
  gated level term has supplied. No v4 of the recalibration shape is
  proposed by this report.
- **Points: PASS stands, unchanged from v1** (Tier-2 blend-only,
  shadow). Not read, refit, or re-graded by this build.

## Deliverables and state

- Code: `build_model.py` in this folder (control R3, change 1, the
  change 2 stability gate, and all grading, rerunnable end to end),
  run log at `build_run.log`.
- Predictions (every rung, both snapshots, raw probabilities under
  both dispersions and calibrated probabilities for the control and
  the candidate): `outputs/preds_rebounds_v3.parquet`.
- Full metrics, including per-refit weighting tracks and the gate
  fits: `outputs/metrics.json`. Kill-ledger rows:
  `outputs/kill_ledger_rows.json`.
- Registry: MOD-26, mod-cbb-props-v3.
- Nothing wired live. Rebounds joins points as a shadow-grade Tier-2
  blend source at weights 0.15 to 0.40, with the above-6.5 region and
  the early-season window flagged as known-defect territory.
