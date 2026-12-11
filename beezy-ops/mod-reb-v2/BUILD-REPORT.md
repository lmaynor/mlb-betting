# MOD-REB-v2 — Build Report

Built Dec 2, 2026 (owner build order; pulled forward from the Dec 6 slot).
Code: `code/build_rows.py`, `code/fit_grade.py`. Outputs:
`outputs/metrics.json`, `outputs/graded_rows.parquet`,
`outputs/kill_ledger_row.json`, `outputs/rows_all.parquet`,
`outputs/bridge_meta.json`. Shadow output only; nothing served or armed;
no desk code touched.

## Verdict

**Fit to enter the Dec 7–12 shadow race — as the calibrated bottom-up
component, at blend weight, not as a standalone replacement for the
close.** On the identical 2025-26 rows where STACK+E probabilities exist
(n = 15,035 player-games, 1,120 games), the calibrated model ties
STACK+E on log loss (paired gain +0.0006 ± 0.0008, 95% CI [−0.0011,
+0.0022]) with clearly better calibration (ECE 0.0146 vs 0.0216; overall
bias −0.32pp vs +1.75pp), and it does **not** inherit the incumbent's
mid-band Over bias: in the [0.40, 0.48) band the model's bias is
−0.32pp against STACK+E's +1.26pp on its own band rows. Blending the
model into STACK+E helps at every weight in [0.15, 0.40] (gain rising
to +0.0015 at w = 0.40, all bootstrap lower bounds above zero; blend
optimum c* = 0.56, P(c* > 0) = 1.0). Against the closing consensus the
model loses standalone on both folds (−0.0029 ± 0.0008 in 2024-25;
−0.0041 ± 0.0010 on the 2025-26 close-at-open subset) but still adds
blend value at low weight (c* = 0.22–0.24, uplift lower bound above
zero at w = 0.15). That is the Tier-2 profile the ruling defines:
w_model earned in [0.15, 0.35] through the blend witness, not through
beating the close head-on.

All Tier-2 bars clear on both scored folds (table below). One marginal
note: the 2024-25 band bias is +1.25pp against a 1.25pp bar — inside,
by 0.004pp; the 2025-26 band bias is a comfortable −0.32pp.

## Headline grades

### 2025-26 vs STACK+E (fold-2 rows, identical rows, n = 15,035)

| metric | MOD-REB-v2 (cal) | STACK+E |
|---|---|---|
| log loss | 0.68917 | 0.68975 |
| paired gain (model − base) | +0.00057 ± 0.00082 | — |
| ECE (10 equal-mass bins) | 0.0146 | 0.0216 |
| calibration slope | 0.890 | 0.944 |
| bias | −0.32pp | +1.75pp |
| band [0.40, 0.48) bias | −0.32pp (n 7,322) | +1.26pp (n 5,674) |
| count dispersion κ | 0.986 | — |
| blend c* / P(c* > 0) | 0.56 / 1.00 | — |

### 2024-25 vs devigged consensus (priced store, n = 15,517)

| metric | MOD-REB-v2 (cal) | consensus |
|---|---|---|
| log loss | 0.68826 | 0.68533 |
| paired gain | −0.00293 ± 0.00083 (CI excludes 0) | — |
| ECE | 0.0078 | — |
| calibration slope | 1.066 | — |
| bias | +0.42pp | — |
| band [0.40, 0.48) bias | +1.25pp (n 7,349) | — |
| count dispersion κ | 0.987 | — |
| blend c* / uplift | 0.24 / pass at w = 0.15 | — |

Side split (bias, pp): 2025-26 over-lean rows −0.72, under-lean +0.16;
2024-25 over-lean −0.06, under-lean −0.62. No side carries a material
bias; the desk blend's measured mid-band Over overstatement does not
reappear in either direction.

## Tier-2 bar check

| bar | threshold | 2024-25 | 2025-26 |
|---|---|---|---|
| ECE | < 0.030 (task) / < 0.028 (ruling) | 0.0078 ✓ | 0.0146 ✓ |
| slope | [0.85, 1.15] | 1.066 ✓ | 0.890 ✓ |
| \|bias\| overall | < 1.25pp | +0.42 ✓ | −0.32 ✓ |
| \|bias\| in [0.40, 0.48) | < 1.25pp | +1.25 ✓ (marginal) | −0.32 ✓ |
| κ | [0.90, 1.10] | 0.987 ✓ | 0.986 ✓ |
| blend uplift, LB > 0 at some w ∈ [0.15, 0.40] | required | ✓ (w = 0.15, vs consensus) | ✓ (all w, vs STACK+E) |
| c* vs STACK+E ≥ 0.15, P(c* > 0) ≥ 0.90 (ruling) | required | n/a | 0.56 / 1.00 ✓ |

## Kill-ledger row

{slot: MOD-REB-v2, baseline_LL: 0.68975 (STACK+E), treatment_LL:
0.68917, paired_SE: 0.00082, slope_before: 0.944 (STACK+E; the prior
bottom-up v1 was 0.31), slope_after: 0.890, verdict: PASS for the
Dec 7–12 shadow race as a calibrated blend component.} Saved in
`outputs/kill_ledger_row.json`.

## The model

Per player-game, all inputs pre-game:

- Mean rate: priors-v2 `reb36_mu` (the engine's graded M8 state),
  split into offensive/defensive channels by a sequential
  empirical-Bayes OREB-share state (expanding player totals, shrunk
  toward the 2022-23 league share 0.240 with k = 60 rebounds).
- Opportunity environment: each channel is scaled by expected missed
  FGA per possession of the relevant team (own team for OREB, opponent
  for DREB) times T1 pace, relative to the 2022-23 league reference.
  Team shooting states are sequential (EWM halflife 25 games, shrunk
  to the league mean, K = 6), predicted for all games on a date before
  any of that date's results update them.
- Minutes: the full T2 mixture — three macro regimes composed with the
  independent foul replacement — integrated by 9-point Gauss-Hermite
  quadrature per branch (54 nodes per row), never a point minutes
  estimate.
- Count law: Negative Binomial on the total with Var = μ + αμ². α is
  set by κ-matching on the fit fold only (α = 0.0278 fit on 2023-24;
  0.0241 fit on 2024-25) and lands κ = 0.986–0.987 on the scored folds:
  the per-row dispersion was measured, not tuned on holdout, per the
  Stage-1 binding diagnosis.
- Calibration: 2-parameter Beta (Platt on logit) fit out-of-fold in a
  walk-forward chain — fit on 2023-24, applied to 2024-25; refit on
  2024-25, applied to 2025-26. The `<s` rule is asserted in code
  (`FIT_FOR` map plus a season-order assertion). Every fitted quantity
  for a scored season comes from strictly earlier seasons; all consumed
  ENGINE-01 constants were fit before 2024-10-01, strictly before both
  scored seasons.

## Stated plainly: the raw model is too confident, calibration is load-bearing

Before calibration, the model's log-loss is 0.7026 (2024-25) and 0.7065
(2025-26), and the fitted Beta layers shrink the logit spread hard
(b ≈ 0.31 and 0.33 on the two fit folds). The between-row disease the
Stage-1 diagnosis identified — player means spread wider than outcomes
support — is present in this model's raw means too, even with the full
minutes mixture integrated. The shipped object is therefore the
compound model **plus** its out-of-fold Beta layer, which is the
architecture RUL-20261201-B prescribes (generative hierarchy followed
by out-of-fold Beta calibration). Anyone consuming `p_model_raw` from
the graded rows without the calibration layer is consuming a failed
probability; `p_model` in `outputs/graded_rows.parquet` is the graded,
calibrated one.

## Data and bridge accounting

Identity bridge: priced/fold-2 rows (date, team abbreviations, player
full name) resolved to archive games via team_game and to players
within (game, team) by surname, accepted only when the archive's
realized rebounds equal the priced row's realized rebounds (an
identity check; probabilities never see the outcome). Priced store:
57,915 of 82,200 rows matched — the bulk of the loss is the 2021-22
season, which is outside the DUCK-02 archive; in-era match rates are
83–85% per season, with 72 reb-mismatch and 129 ambiguous drops.
Fold-2: 15,420 of 17,926 matched (86%); 776 quarantined-game rows and
5 missing-input rows were then excluded from grading, leaving 15,035
scored 2025-26 rows. Fold assignment deviates from the task's generic
"2023-24 + 2024-25 holdouts" line for a stated reason: STACK+E
probabilities exist only for 2025-26, and 2024-25 is the first season
strictly after every fitted constant in the consumed stack, so the
airtight scored folds are 2024-25 and 2025-26, with 2023-24 as the
first fit fold of the chain.

## Deviations and approximations (declared)

1. The ruling's Beta-Binomial capture form (separate OREB/DREB
   beta-binomials over on-court missed shots) is implemented as a
   single NegBin on the total whose mean is built from the two
   channels and whose dispersion is κ-matched on the fit fold. The
   channel structure, the missed-shot denominators, and the minutes
   integration are as specified; the κ measurements (0.986–0.987 on
   scored folds) say the total's width is right.
2. Missed free throws are not in the opportunity denominator (missed
   FGA only). They are ~4% of rebound chances and roughly proportional
   across teams; the level is absorbed by the rate states.
3. No T3 frontcourt reallocation and no opponent stretch-big indicator:
   T3 is not built yet (it is MOD-03e's lane), and the Dec 13 race does
   not depend on them. Both are named upgrade paths, not silent gaps.
4. Zone-level missed-shot splits (rim vs long rebounds) are not used;
   T4 is unbuilt. The OREB-share state captures the player's realized
   channel mix without zone detail.

## Race recommendation

Enter MOD-REB-v2 in the Dec 7–12 shadow race in two forms: (a) its own
calibrated probability, graded head-to-head against STACK+E on
identical live rows, and (b) the blend at w ∈ [0.15, 0.40] vs STACK+E,
where both historical folds show positive uplift. Do not serve it
standalone against the close: on that test it is a measured −0.003 to
−0.004 nats behind, and the race should not be allowed to relitigate a
settled measurement.
