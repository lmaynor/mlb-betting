# MOD-NHL-BLK-v2 (MOD-30) - Build Report

Built: Dec 3, 2026. Lane: `mod-nhl-blk-v2`. Code: `code/build.py`
(forked from `mod-nhl-blk-v1/code/build.py`, changes itemized below).
Outputs: `outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet`
(holdout population, one row per skater-game),
`outputs/joined_priced_rows.parquet`, `outputs/build.log`.
Design: RUL-20261203 section 1.4, Argon's #1 priority refit.
Shadow output only; nothing served, wired, or armed; no desk or fleet
process touched.

## Verdict up top

**PROMOTE. Every bar in the ruling passes. The intercept-transfer
defect that held v1 at PARTIAL is gone: split biases are +0.20pp
(2025-26) and +0.39pp (2026-27) against v1's shipped +1.53pp and
+1.91pp, the split drift is 0.19pp against a 1.00pp bar, and the
diagnostic recalibration intercepts on the holdout are +0.009 and
+0.015 logits against a 0.08 bar (v1 shipped: -0.116 and -0.129).
The blend witness strengthened: c* = 0.35 (v1: 0.31), bootstrap 95%
lower bound 0.16, P(c* > 0) = 1.000 on the same 3,439 K>=3 priced
lines, blend log loss 0.68860 vs consensus 0.69063 (v1 blend:
0.68958).**

The fix was exactly the ruling's two changes and nothing else. The
post-hoc Beta calibration is removed; the only post-hoc transform
is one bounded temperature per variant (fitted 0.984, inside the
[0.85, 1.15] bound, not at it) with the logit intercept locked at
0.0. And the two causal normalizers now sit inside the generative
rate: the rolling 30-day league blocked-shot rate ratio (range
0.885 to 1.281 across the sample; fit-window train rate 2.911
blocks per 60) and the arena scorekeeper offset (range 0.828 to
1.151, shrunk toward 1.0 with k = 30 home games, home team as the
arena proxy). Both are computed strictly before game date; the
arena offset passed a 100-game recomputation spot-check, and both
normalizers average almost exactly 1.0 on the holdout (0.995 and
1.001), which is what a level-drift absorber should do when the
underlying rate model is already right.

The attribution is clean and worth stating: v1's raw model already
transferred (recomputed from v1's saved graded rows: raw split
intercepts -0.004 and -0.015, raw split biases +0.24pp and
+0.64pp). The Beta layer was the break. In v2 the shipped
probabilities sit within a few tenths of a point of the raw ones
(pooled bias +0.24pp shipped vs +0.08pp raw; pooled log loss
0.4277 vs 0.4276), the temperature is nearly 1.0, and the
normalizers carry the level. The fitted PK multiplier moved from
m = 2.0 (v1) to m = 1.5 with the normalizers in the rate, and the
fit-window count likelihood improved by about 68 points on the
same 70,000-row fitting subsample (-79,234 vs -79,302), so the
normalizers are earning their place in the fit, not just the
grade. The opponent attempt-volume context again fit gamma = 0.0
on the full window (fold refits also 0.0), so the shipped variant
is main, as in v1; with the arena and league normalizers in, the
attempt proxy has nothing left to add.

## Transfer table (holdout on or after 2025-10-01, expected TOI at least 12 min)

Pooled across lines 0.5 / 1.5 / 2.5. Intercepts and slopes are the
diagnostic recalibration of the shipped probabilities on each
split (measured, never applied). The v1 rows are recomputed from
v1's saved graded rows and reproduce v1's published split biases
to the digit (+1.53 / +1.91pp).

| split | version | intercept | slope | bias | log loss |
|---|---|---|---|---|---|
| 2025-26 (n = 42,882) | v1 shipped (Beta) | -0.116 | 0.985 | +1.53pp | 0.4305 |
| 2025-26 | v2 shipped (temp 0.984) | +0.009 | 1.036 | +0.20pp | 0.4294 |
| 2026-27 (n = 10,735) | v1 shipped (Beta) | -0.129 | 1.012 | +1.91pp | 0.4216 |
| 2026-27 | v2 shipped (temp 0.984) | +0.015 | 1.064 | +0.39pp | 0.4206 |

Split bias drift: v1 0.38pp, v2 0.19pp. Pooled shipped (n =
53,617): log loss 0.4277, slope 1.041, ECE 0.0048, bias +0.24pp.
By line, shipped bias: -0.72pp at 0.5, +0.66pp at 1.5, +0.78pp at
2.5 (v1 shipped: +1.51 / +2.09 / +1.21pp). Count dispersion:
kappa = 0.954 (v1: 0.944); dispersion IQR of p at line 1.5 =
0.252 (v1 continuity floor 0.15; v1 itself: 0.278).

## Price grade and blend (2026 frame, K>=3, n = 3,439; same join as v1)

| set | log loss | slope |
|---|---|---|
| model shipped (v2) | 0.6960 | 0.471 |
| model raw (v2) | 0.6963 | 0.463 |
| consensus | 0.6906 | 0.731 |
| flat prior | 0.8306 | 0.146 |

Blend p(c) = (1 - c) * consensus + c * model: c* = 0.35,
bootstrap mean 0.353, 95% lower bound 0.16, P(c* > 0) = 1.000
(B = 1,000 game-cluster resamples). Log loss at c*: 0.68860, vs
consensus alone 0.69063 and model alone 0.69599.

One honest wrinkle: head-on, the v2 model's priced log loss is a
hair worse than v1's shipped model (0.6960 vs 0.6951) even though
its population grade is far better and its blend is better. The
priced slice is the book-selected population whose slope
compression (0.47 here, 0.43 in v1) neither version escapes; the
blend improvement is the number this family is used at, and it
improved on both weight and loss.

**Executable ROI.** The price frame carries consensus fair
probabilities only (no book prices, no vig, no fees), so the ROI
is struck at consensus fair odds: one unit on the side the
probability favors, every K>=3 line. Blend ROI = +4.61% per unit
staked (n = 3,439; 18.8% of bets on the over side); log growth at
2% fractional staking +0.00070 per bet. Under flat staking the
model-alone and blend ROIs are identical by construction: a convex
blend never flips the model's favored side, so the side selection,
and therefore the flat-stake payoff, is the same; what the blend
changes is probability quality, which is what sized staking
consumes. This ROI is a fair-odds benchmark, not a venue result:
the ruling's liquidity condition (spread and depth at the actual
venue) and the Dec 15 Prop Liquidity Recorder read still gate any
execution use, exactly as in v1.

## Bar-by-bar check (RUL-20261203 section 1.4)

| bar | threshold | v2 value | result |
|---|---|---|---|
| intercept transfer, both splits | \|intercept\| <= 0.08 logits | +0.009 / +0.015 | PASS |
| split bias, both splits | \|bias\| <= 1.25pp | +0.20pp / +0.39pp | PASS |
| split bias drift | <= 1.00pp | 0.19pp | PASS |
| ECE (pooled population) | < 0.022 | 0.0048 | PASS |
| calibration slope (pooled) | [0.88, 1.12] | 1.041 | PASS |
| blend weight | c* >= 0.20, 95% LB > 0 | 0.35, LB 0.16 | PASS |
| executable ROI | > 0 at takeable lines | +4.61% (fair-odds benchmark) | PASS |
| dispersion IQR at 1.5 (continuity) | >= 0.15 | 0.252 | PASS |

Kill conditions checked and not met: drift 0.19pp (not > 1.50pp),
pooled forward bias +0.24pp (not > 1.50pp), c* 0.35 (not < 0.15).

## Kill-ledger row

{slot: nhl_blocked_shots, baseline_LL: 0.83060, treatment_LL:
0.69599, paired_SE: 0.00853, slope_before: 0.146, slope_after:
0.471, verdict: PROMOTE}. Saved in `outputs/kill_ledger_row.json`.
Same construction as v1: flat-prior baseline vs shipped treatment
on the K>=3 priced set, paired by game-cluster bootstrap. The
baseline reproduces v1's to the digit (0.83060), as it should:
the baseline does not carry the normalizers.

## What changed vs v1 (complete list)

1. **Beta calibration removed.** No per-line Platt/Beta intercepts
   anywhere in the shipped path. The v1-style OOF Betas are still
   fit and saved in `fitted_params.json` as `betas_diag_not_applied`
   (intercepts +0.09 to +0.15, the v1 defect, reproduced) purely as
   the diagnostic record of what was removed.
2. **Temperature-only post-hoc.** One scalar per variant, fitted
   on that variant's out-of-fold raw probabilities by pooled log
   loss across all three lines, intercept locked at 0.0, bounded
   to [0.85, 1.15]. Fitted: 0.984 for both variants (they coincide
   because the context gamma fit 0.0, making the variants the same
   model, as the adoption test then confirms trivially).
3. **League rate normalizer in the generative rate.** Every row's
   rate60 is multiplied by (trailing-30-day league blocks per 60,
   strictly prior dates, expanding-prior fallback at season
   starts) / (fit-window league blocks per 60 = 2.911).
4. **Arena scorekeeper normalizer in the generative rate.** Every
   row's rate60 is multiplied by the game's arena offset: (blocks
   recorded per TOI in prior games at that arena) / (league blocks
   per TOI over the same prior span), shrunk toward 1.0 with
   weight n / (n + 30) on prior home games. Home team is the arena
   proxy (a relocated franchise starts a fresh arena history,
   which is the correct behavior).
5. **Verdict bars replaced** with the ruling's PROMOTE / PARTIAL /
   KILL set, including the per-split transfer table and the
   bootstrap lower bound on c*. Grading frames, splits, filters,
   the price join (including the abbreviation alias map), and all
   core model machinery (EB rate60 with k_0 = 600 minutes, spread
   shrink s, TOI quadrature x Negative Binomial, prior-season PK
   share factor, alpha) are v1's, unchanged.

## Declared deviations and notes

1. **Arena = home team.** No arena identifier exists in the
   sanctioned data; the home team is the rink proxy. Neutral-site
   regular-season games (rare) get the designated home team's
   offset. This is the ruling's M11 rink factor at the resolution
   the data supports.
2. **ROI benchmark is consensus fair odds.** The frame carries no
   book prices, so no vig or fee is netted in the ROI figure; it
   is reported as a benchmark with the venue liquidity gate still
   outstanding, not as an executable result. This matches the
   ruling's wording (positive ROI, subject to venue liquidity
   check).
3. **The temperature is pooled across lines**, one parameter per
   variant, per the ruling's "a 1-parameter bounded temperature
   scalar". A per-line temperature would be three parameters and
   was not fitted.
4. **Memory envelope:** peak RSS 824 MB, above the NHL lanes'
   roughly 600 MB target (v1: 910 MB; the normalizer merges are
   not the driver, the full skater frame is). No other lane was
   disturbed. The season-chunked streaming fix remains the named
   remedy for the next NHL lane.
5. v1's other declared deviations stand unchanged: the EV/PK
   split is still the prior-season PK-share scalar (fitted m now
   1.5), opponent point-shot share still not built, score-effects
   term still not built, team expected blocks still not wired.

## Race recommendation

Promote MOD-NHL-BLK-v2 to the blend-only shadow at the measured
c* weight (0.35) against consensus on K>=3 lines, per the ruling's
PROMOTE (Blend-Only Shadow) verdict. The transfer defect is
repaired at the level of the generative rate, so the shipped
probabilities (temperature 0.984, intercept locked at zero) are
also the ones to quote for standalone probability use; there is no
longer a raw-vs-calibrated split to choose between, which was
v1's awkward residue. The Dec 15 liquidity gate still applies
before any execution use. Remaining upgrades, in v1's order:
bank shift-level or strength-split TOI so the EV/PK split becomes
a true two-channel exposure; fix the frame/master abbreviation
bridge upstream.
