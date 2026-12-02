# MOD-AST-v2 + MOD-3PM-v2 — Build Report

Built: Dec 2, 2026 (owner build order; pulled forward from Dec 7–8).
Lane: mod-ast-3pm-v2 (one lane, two families, shared machinery).
Code: `build_refits.py` in this directory. Outputs: `outputs/metrics.json`,
`outputs/holdout_graded.parquet`, `outputs/joined_priced_rows.parquet`,
`outputs/kill_ledger_rows.{csv,json}`, `outputs/fitted_params.json`,
`outputs/build2.log` (the graded run; `build.log` is the superseded
first run, see "What changed during the build").

## Verdict up top

**Both families pass every Tier-2 bar as calibrated models and earn the
0.15–0.25 shadow weight under the RUL-20261201 wiring matrix** — assists
at blend weight c* = 0.21 (bootstrap P(c* > 0) = 0.999), threes at
c* = 0.26 (P = 1.000). Neither model beats the devigged consensus
head-to-head (paired log loss vs consensus: assists +0.0042, threes
+0.0048, both CIs exclude zero), so the earned weight is as a blend
component inside [0.15, 0.40], exactly the Tier-2 posture, not as a
standalone probability.

**The honest split between the two families:**

- **Assists: the in-model repair partly landed.** Raw (uncalibrated)
  slope moved 0.284 → 0.398 and raw log loss improved paired by
  −0.0080 (SE 0.0012) against the shipped model on identical rows. The
  means moved in the right direction but the raw slope is still far
  from the [0.85, 1.15] band; the calibrated model is what passes.
- **Threes: the in-model repair did NOT land on the raw grade.** Raw
  slope 0.615 → 0.589 (no improvement) and raw log loss got slightly
  worse paired (+0.0038, SE 0.0013). What the refit fixed in-model for
  threes is the dispersion: kappa 1.106 → 1.004 once the priors v2
  posterior rate variance is integrated per row. The family's pass is
  carried by the out-of-fold calibration layer, which is precisely the
  outcome the Stage-1 brief warned against mistaking for a model fix.
  Reported as such: MOD-3PM-v2 earns its shadow weight on the
  calibrated + blend evidence, with the raw-mean problem recorded as
  still open.

## The model (both families, one machinery)

Per the brief, the repair is in the means and in the generative
dispersion, not in added count variance and not in re-shipping the
Stage-1 Platt patch:

1. **Rate**: priors v2 pre-game posterior mean per 36 (ast36_mu /
   fgm336_mu, the M8 closed form), spread-shrunk toward the fit-window
   population rate: `rate = r_pop + s·(rate36_mu − r_pop)`, with s
   estimated by Negative Binomial count likelihood on fit-window
   player-games only. Assists: r_pop = 3.838, s = 0.900. Threes:
   r_pop = 1.883, s = 0.975.
2. **Exposure**: probabilities integrate over the full T2 minutes
   mixture (competitive / blowout / OT components, 9-point
   Gauss-Hermite per component). Never point minutes.
3. **Dispersion**: base alpha held at the Stage-1 measured values
   (assists 0.08, threes 0.13; var = mu + alpha·mu²), plus a per-row
   term from the priors v2 posterior rate variance (the M8 variance,
   part of the model since RUL-20261201-B §0 named omitted Var(Λ) as
   the disease): `alpha_eff = alpha + s²·Var(rate)/rate²`, clipped.
   Holdout mean alpha_eff: assists 0.149, threes 0.236. This is not a
   tuned knob: the added term is the posterior's own variance, and it
   moved kappa toward 1 in both families (assists 1.057 → 0.950 at
   fixed alpha in the first run; threes 1.106 → 1.004).
4. **M6 recency weighting**: run per protocol (choose on 2022–23,
   confirm once on 2023–24, half-lives {∞, 4, 2, 1 seasons}). No
   finite half-life changed the chosen s on the choose window (s was
   identical under every half-life), so the confirmation could not
   separate them and, per the M6 kill rule, equal weights were used.
   Recorded as a protocol run with a null result, not skipped.
5. **Calibration**: out-of-fold Beta (logit-linear) fit on fit-window
   priced rows only (assists a = 0.054, b = 0.405; threes a = 0.040,
   b = 0.607), then the **M5 hinge** fit on the same prior-OOS
   predictions (monotone by construction, knot at 0.5). Hinge was
   adopted for both families on the paired holdout grade: assists
   hinge LL 0.6881 vs Beta 0.6884 with ECE 0.0087 vs 0.0116 (a small
   real win); threes hinge and Beta are indistinguishable
   (LL 0.6794 both).

## Grades (holdout: game_date ≥ 2024-10-01, identical joined rows)

Universe: RES-07 replay priced rows (ship_noabs variant) joined to
DUCK-02 player-games by date (±1 day for the known box-master date
offset), surname, team, with the priced outcome required to equal the
DUCK-02 outcome (ast_official / fgm3); ambiguous same-surname matches
dropped. Join rate: assists 77.3% (58,949 of 76,268), threes 84.2%
(56,085 of 66,646); the unjoined remainder is mostly 2021–22 rows that
predate DUCK-02. A further 295 joined rows were dropped because the
shipped baseline probability is NaN in the replay store. Graded
holdout: assists n = 30,843, threes n = 29,123 (Stage-1's holdouts:
34,324 / 32,571; the joined subset reproduces Stage-1's shipped-model
grades almost exactly — slope 0.284 vs 0.291 assists, 0.615 vs 0.610
threes — so the subset is representative). Strict out-of-time
asserted in code: priors snapshots satisfy last_update_date <
game_date on every row; fit max date 2024-06-17 < holdout min
2024-10-22.

### Assists (MOD-AST-v2)

| model | log loss | slope | ECE | bias | kappa |
|---|---|---|---|---|---|
| shipped (old) | 0.7090 | 0.284 | 0.0639 | −2.45pp | 1.123 |
| consensus | 0.6842 | 1.009 | 0.0122 | +0.82pp | — |
| new, raw | 0.7010 | 0.398 | 0.0550 | −3.82pp | 0.950 |
| new, calibrated (hinge) | **0.6881** | **0.997** | **0.0087** | **+0.47pp** | — |

Paired log loss (game-cluster bootstrap, B = 2,000): raw vs old
−0.0080 (SE 0.0012, CI [−0.0104, −0.0056]); calibrated vs old −0.0209
(SE 0.0014); calibrated vs consensus +0.0042 (SE 0.0007). Blend:
c* = 0.21, P(c* > 0) = 0.999, blended LL 0.6839 vs consensus 0.6842.
Tier-2 bars: ECE < 0.030 PASS, slope PASS, |bias| < 1.25pp PASS,
kappa ∈ [0.90, 1.10] PASS, blend PASS. **Verdict: PASS — earns
0.15–0.25 shadow weight (use c* ≈ 0.21).**

### Threes (MOD-3PM-v2)

| model | log loss | slope | ECE | bias | kappa |
|---|---|---|---|---|---|
| shipped (old) | 0.6837 | 0.615 | 0.0339 | −1.23pp | 1.037 |
| consensus | 0.6746 | 1.029 | 0.0171 | +1.68pp | — |
| new, raw | 0.6875 | 0.589 | 0.0472 | −3.75pp | 1.004 |
| new, calibrated (hinge) | **0.6794** | **0.969** | **0.0086** | **−0.20pp** | — |

Paired log loss: raw vs old +0.0038 (SE 0.0013 — raw is worse);
calibrated vs old −0.0043 (SE 0.0012); calibrated vs consensus
+0.0048 (SE 0.0009). Blend: c* = 0.26, P(c* > 0) = 1.000, blended LL
0.6739 vs consensus 0.6746. Tier-2 bars: all PASS on the calibrated
model, kappa PASS on the raw model. **Verdict: PASS on the Tier-2
bars — earns 0.15–0.25 shadow weight (use c* ≈ 0.26) — with the
recorded caveat that the raw means did not improve; the pass is
calibration-carried.**

## TransferSportal anchor ablation (assists) — ADOPTED

Prior-season anchor shrinkage for early-season rows (first 45 days of
a season): the player's current rate is blended toward their prior
season's per-36 assist rate with weight k_a / (in-season prior games +
k_a); k_a = 5 chosen on fit-window early-season rows. On the
holdout early-season slice (n = 8,012 priced rows), the anchor variant
beats the main model's raw probabilities paired by −0.0091 log loss
(SE 0.0018, CI [−0.0127, −0.0055]). Adopted as a component of
MOD-AST-v2 for early-season rows. (The data supported it: DUCK-02
carries full prior seasons and priors v2 exposes in-season game
counts; no missing-input caveat.)

## Kill-ledger rows

| family | baseline LL (old) | treatment LL (cal) | paired SE | slope before | slope after (raw) | verdict |
|---|---|---|---|---|---|---|
| MOD-AST-v2 | 0.7090 | 0.6881 | 0.0014 | 0.284 | 0.398 → 0.997 cal | PASS |
| MOD-3PM-v2 | 0.6837 | 0.6794 | 0.0012 | 0.615 | 0.589 → 0.969 cal | PASS (calibration-carried) |

Machine-readable: `outputs/kill_ledger_rows.csv` / `.json` (the CSV's
slope_after column carries the calibrated slope; slope_raw_after
carries the raw slope).

## What changed during the build (process record)

- The first graded run used fixed alpha only. Its raw slopes (0.383 /
  0.578) and a threes kappa of 1.106 said the means alone were not
  carrying the repair, so the priors v2 posterior rate variance was
  integrated per row (item 3 above) and the build was re-graded end to
  end. A specification diagnostic (`diag_s_objective.py`) confirmed
  the s estimate is not an artifact of the objective: under both count
  likelihood and binary log loss at the lines, the fit-window optimum
  is s ≈ 0.9, and stronger shrinkage degrades both objectives and the
  raw slope. The remaining raw overconfidence is therefore not a
  global rate-spread problem reachable by shrinking harder.
- The priced→DUCK-02 join initially failed at ~85% because DUCK-02's
  team_id is not the standard NBA enumeration; the team map in the
  code was derived empirically from outcome-validated joins (modal
  priced team per DUCK-02 team_id, unambiguous for all 30 ids) and is
  used as a join key only.

## Caveats and open items

- The raw-slope gap that remains (assists 0.398, threes 0.589) is the
  standing evidence that per-player rate error at game level — game
  context the priors do not carry (team pace/FGM environment per the
  ruling's Stage-2 assists design, attempt-volume variance per the
  threes decomposition) — is the next modeling target. This lane built
  the brief's specified design; the Stage-2 structural features
  (assist network, 3PA×3P% decomposition) were not in the brief's
  build list and remain unbuilt.
- Consensus still beats both calibrated models head-to-head; the
  shadow weight is a blend weight, and the Dec 12 fleet audit should
  re-run the blend test on live-banked rows before any promotion
  discussion.
- Nothing was served, wired, or armed. Fitted parameters for a future
  serving step are in `outputs/fitted_params.json`. No desk or fleet
  process was touched; no git commits.
