# MOD-DDTD-v1 (MOD-17) — Build Report

Built: Dec 2, 2026. Lane: `mod-ddtd-v1`. Code: `code/build.py` (fit +
independence simulation), `code/build_cop_fast.py` (Student-t copula
simulation, fast-primitive sampler), `code/grade.py`. Outputs:
`outputs/metrics.json`, `outputs/graded_rows.parquet` (shipped variant),
`outputs/holdout_raw_{ind,cop}.parquet`, `outputs/cal_{ind,cop}.parquet`,
`outputs/kill_ledger_row.json`, `outputs/fitted_params.json`. Shadow
output only; nothing served, wired, or armed; no desk or fleet process
touched; WORKSTREAMS.md not edited (coordinator updates the registry).

## Verdict up top

**PASS as a calibrated probability-only model for both DD and TD — the
Student-t copula variant ships — but the PROXY-I translation link to PRA
is LOCKED at w = 0 (T-BAR-2 and T-BAR-3 fail), and the price blend
witness is ungradeable-on-price because the priced store carries no
DD/TD lines at all.**

On the strict out-of-time holdout (games ≥ 2024-10-01, n = 33,921
player-games with expected minutes ≥ 20), the calibrated copula model
clears every probability bar on both targets: DD ECE 0.0041 (bar
< 0.025), slope 0.966 (bar [0.88, 1.15]; also inside the spec's tighter
[0.88, 1.12]), bias +0.17pp (bar < 1.25pp); TD ECE 0.0008, slope 0.906,
bias −0.07pp, on a 0.87% base rate. The mandatory dependence test came
out split: the t-copula (ν = 5) beats conditional independence
decisively on DD (paired log loss −0.00153 ± 0.00024, game-cluster
bootstrap P(copula better) = 1.000) and is a wash on TD (−0.00010 ±
0.00034, P = 0.59). The copula ships on the DD evidence; the TD read is
"no harm, no proven gain." This is a fresh orthant-tail result and does
not contradict MOD-03e's copula kill, which was graded on the PRA sum —
a different functional, exactly as the build order anticipated.

The translation side fails honestly: pushing calibrated TD through the
draw-implied α_out to price PRA ≥ 30 leaves up to 7.7pp conditional
bias in the top TD quartile and 6.3pp on the Guard archetype
(T-BAR-2 fail), and blending the translated witness into the model's
own PRA probability makes PRA log loss worse, not better
(ΔLL = +0.0022 ± 0.0004; T-BAR-3 fail). Per RUL-20261201-C the
translated link stays at w = 0 until an archetype-conditioned refit
exists. T-BAR-1 (dual-surface calibration) and T-BAR-4 (Fréchet,
0 violations in 33,921 rows) pass.

## Headline grades (holdout ≥ 2024-10-01, n = 33,921, exp. minutes ≥ 20)

### Double-double (base rate 12.14%)

| model | log loss | slope | ECE | bias |
|---|---|---|---|---|
| independence, raw | 0.2736 | 1.162 | 0.0119 | −0.30pp |
| independence, calibrated | 0.2725 | 0.957 | 0.0040 | +0.16pp |
| t-copula ν=5, raw | 0.2732 | 1.222 | 0.0166 | +0.37pp |
| **t-copula, calibrated (ships)** | **0.2709** | **0.966** | **0.0041** | **+0.17pp** |

### Triple-double (base rate 0.87%)

| model | log loss | slope | ECE | bias |
|---|---|---|---|---|
| independence, raw | 0.0331 | 0.989 | 0.0020 | −0.18pp |
| independence, calibrated | 0.0329 | 0.895 | 0.0009 | −0.08pp |
| t-copula ν=5, raw | 0.0331 | 1.168 | 0.0015 | +0.14pp |
| **t-copula, calibrated (ships)** | **0.0328** | **0.906** | **0.0008** | **−0.07pp** |

Paired (game-cluster bootstrap, B = 1,000), copula − independence,
calibrated: DD −0.00153 ± 0.00024 (P(cop better) = 1.000); TD
−0.00010 ± 0.00034 (P = 0.59). Raw paired reads agree in sign on DD
(−0.00050 ± 0.00022) and are exactly zero on TD (+0.000001 ± 0.00044).

## Bar-by-bar check

| bar | threshold | DD (cop, cal) | TD (cop, cal) |
|---|---|---|---|
| ECE | < 0.025 | 0.0041 ✓ | 0.0008 ✓ |
| calibration slope | [0.88, 1.15] | 0.966 ✓ | 0.906 ✓ |
| \|bias\| | < 1.25pp | +0.17 ✓ | −0.07 ✓ |
| blend witness c* ≥ 0.15, P ≥ 0.90, n ≥ 400 | priced witness required | **ungradeable-on-price** | **ungradeable-on-price** |

Priced store check: `res07-work/out/nba/priced.parquet` carries
bp_stat ∈ {pts, reb, ast, threes, pra} only — no double_double or
triple_double rows exist, so no price-facing grade or c* is possible
for this family (MOD-CBB-GL precedent; stated plainly, not worked
around).

### Translation bars (paired PRA surface, n = 13,933 holdout rows also
graded by MOD-03e; all four evaluable in the forms declared below)

| bar | result |
|---|---|
| T-BAR-1 dual-surface calibration | **PASS** — B (our DD, paired subset): ECE 0.0073, slope 0.973. K (MOD-03e PRA, shipped independence form): ECE 0.0157, slope 1.064. Both inside ECE < 0.030 and slope [0.85, 1.15]. |
| T-BAR-2 zero translation basis bias | **FAIL** — quartile \|bias\| of y_PRA≥30 − p_trans: [2.29, 1.50, 1.82, 7.69]pp vs 1.5pp cap; archetype \|bias\|: Guard 6.29pp, Wing 0.36pp, Big 1.98pp. |
| T-BAR-3 information gain | **FAIL** — ΔLL (with-proxy − without) = +0.0022 ± 0.0004; the bar requires ≤ −0.0015 with P ≥ 0.90. The translated witness adds noise on this surface. |
| T-BAR-4 Fréchet / no-arbitrage | **PASS** — 0 violations > 1e-4 in 33,921 rows (p_TD ≤ min marginals, p_TD ≤ p_DD, p_TD ≤ p_PRA≥30, p_DD ≤ Σ marginals). |

Consequence per the ruling: translation locked at w = 0; the DD/TD
probabilities themselves are unaffected (they are graded directly, not
through the translation).

## Kill-ledger row

{slot: MOD-DDTD-v1, registry_id: MOD-17, baseline_LL_DD_IND_cal:
0.27247, treatment_LL_DD_COP_cal: 0.27095, paired_SE_DD: 0.00024,
baseline_LL_TD_IND_cal: 0.03290, treatment_LL_TD_COP_cal: 0.03280,
paired_SE_TD: 0.00034, slope_before_DD: 0.957 (IND cal),
slope_after_DD: 0.966 (COP cal), slope_TD_COP_cal: 0.906, verdict:
PASS probability-only (copula ships); translation link LOCKED.}
Saved in `outputs/kill_ledger_row.json`.

## The model

Post-processing head on regenerated joint (PTS, REB, AST) Monte Carlo
draws — MOD-03e banked only CDF grids (`sim_*.parquet`), no joint
draws, so the draws were regenerated from the component stack:

- **Marginals**: priors_v2 pre-game posterior per-36 means
  (pts36/reb36/ast36), spread-shrunk toward the fit-window population
  rate, `rate = r_pop + s·(mu36 − r_pop)`, with (s, α) chosen by
  Negative Binomial count likelihood on fit-window player-games only
  (all three families chose s = 0.90; α: PTS 0.15, REB 0.06, AST 0.06).
  Per-row dispersion adds the priors posterior rate variance exactly
  as in MOD-AST-v2: α_eff = α + s²·Var(rate)/rate², clipped.
- **Exposure**: the full T2 minutes mixture (competitive / blowout /
  OT regimes plus the foul branch) drawn per draw — never point
  minutes — and **shared across all three components within a draw**,
  together with a shared per-draw lognormal pace factor; PTS means
  additionally scaled by T1 team pts_pred, REB/AST by T1 pace,
  clipped to [0.90, 1.10]. Shared exposure is the dependence the
  independence variant carries.
- **Independence variant**: NegBin counts (Gamma-Poisson form)
  conditionally independent given the shared minutes/pace draw.
- **Copula variant**: Student-t copula, ν = 5, coupling the three
  count uniforms; correlation matrix estimated on fit-window
  standardized residuals (ρ_PR = 0.263, ρ_PA = 0.155, ρ_RA = 0.188).
  Counts recovered by NegBin inverse CDF per draw.
- **Events**: per draw, k = #{components ≥ 10}; p_DD = P(k ≥ 2),
  p_TD = P(k ≥ 3), from N = 4,000 draws per player-game.
- **Calibration**: 2-parameter Beta (logit-linear) fit on 2023-24
  simulated rows only, separately per target and variant, applied to
  the holdout. Raw slopes (DD 1.16–1.22, TD 0.99–1.17) say the raw
  model is mildly under-dispersed in logit space; the Beta layer is
  load-bearing, as in every sibling lane.

## Data and bridge accounting

Universe: priors_v2 snapshots ⋈ T2 minutes ⋈ T1 game priors ⋈ DUCK-02
repaired player-games on (game_id, person_id, team_id) — game_id
joins throughout, so the known box-master one-day date defect does not
apply and no date±1 surname bridge was needed. Quarantine-manifest
games excluded (25 games). 524 snapshots (0.78%) whose
last_update_date was not strictly before game_date were dropped
leak-safe, then the <s rule asserted in code on every retained row;
all fitted quantities use game_date < 2024-10-01 only (fit max
2024-06-17 < holdout min 2024-10-22). Universe filter: expected
minutes ≥ 20 (rotation players; DD/TD are rotation events). Fit rows
33,183 (calibration donor 2023-24: 16,601); holdout 33,921 player-games
(2024-25 + 2025-26). Outcomes are the 5-stat definitions from DUCK-02;
graded targets use the P/R/A orthant (see deviations) — in this
holdout the two definitions differ on exactly 1 DD row and 1 TD row.

## Declared deviations

1. **STL/BLK ≥ 10 tails excluded; DD/TD evaluated on the P/R/A
   orthant.** In all 112,345 DUCK-02 player-games, STL ≥ 10 occurred
   0 times and BLK ≥ 10 exactly 3 times; the 5-stat and P/R/A rates
   differ by < 0.001pp on both targets. Including the S/B tails is
   numerically meaningless at this sample size; the spec's 5-stat
   definition is recorded, the orthant grade is what is reported.
2. **Q4 9-stat hunting rotation override NOT implemented.** The
   DUCK-01 `hunting_inputs.parquet` table carries boundary counting
   stats, boundary margin, and final totals, but no clock/substitution
   timing and no post-boundary minutes, so the spec's +3.8-minute
   hook-delay counterfactual against the T2 blowout hook cannot be
   estimated or applied from it. Declared, not silently dropped: if a
   substitution-timing extract lands, this is the first upgrade.
3. **Component marginals are lane-faithful simplifications, not the
   full MOD-03e / MOD-REB-v2 / MOD-AST-v2 serving stacks** (no
   component decomposition for points, no OREB/DREB channel split, no
   early-season anchor). The brief's architecture — post-processing
   head on joint draws from the fitted components sharing
   minutes/pace — is preserved; the marginal recipe follows the
   AST/REB lanes' published form (priors v2 means, spread shrinkage
   fit by count likelihood, posterior-variance dispersion, full T2
   mixture). Marginals were fit fresh on the fit window, never on
   holdout.
4. **T-BAR-2 archetypes are a pre-game rate-profile proxy**
   (Guard/Wing/Big from the gap between the model's own p_A≥10 and
   p_R≥10), because DUCK-02 carries no position field. The quartile
   prong of T-BAR-2 fails on its own (7.69pp top quartile), so the
   verdict does not rest on the proxy.
5. **T-BAR-3's "with-proxy" form** is a 50/50 blend of the model's own
   calibrated P(PRA ≥ 30) with the TD-translated witness, graded on
   the PRA ≥ 30 surface (the paired MOD-03e panel-line surface is
   graded under T-BAR-1). The translated witness is a deterministic
   re-expression of the same draws, so a null result was the prior;
   the measured result is worse than null (+0.0022), i.e. the
   calibrated-TD push-through actively distorts the PRA surface in
   the top quartile, consistent with the T-BAR-2 failure location.

## What changed during the build (process record)

- The first priors assertion failed: 524 of 67k snapshots violate
  last_update_date < game_date. Handled by leak-safe exclusion plus
  assertion on the retained set (disclosed above), not by relaxing
  the rule.
- The copula sampler was replaced twice for speed, each time with a
  mathematically equivalent inverse-CDF form (per-draw `nbinom.ppf` →
  quantized-multiplier CDF table → `betainc` identity + by-bin
  `searchsorted`, profiled 38× faster on the bottleneck operation),
  and one runtime session loss forced a detached re-run of the copula
  pass. The independence outputs were produced once by `build.py`;
  the copula outputs come from `build_cop_fast.py` under the same
  design, fitted parameters (recovered verbatim from the fit-stage
  log and re-saved to `fitted_params.json`), and seeds. No graded
  number changed after grading; there was no post-grade tuning.
- Memory discipline: draws processed per player-game inside
  game-sized chunks; no full-season draws matrix was ever held.
  Observed peak RSS ≈ 290 MB, inside the ~700 MB envelope.

## Race recommendation

Enter MOD-DDTD-v1 in shadow as the calibrated copula probability for
DD and TD (probability-only; there is no priced witness to blend
against in the current store). Do not use the TD→PRA translation for
any witness or sizing purpose: T-BAR-2/3 lock it at w = 0. If BestBook
DD/TD lines are ever banked into the priced store, the c* blend test
is the first re-grade to run.
