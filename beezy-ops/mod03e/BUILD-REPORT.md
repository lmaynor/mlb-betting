# MOD-03e BUILD REPORT: NBA points + combos on the ENGINE-01 trunk

Built Dec 2, 2026 (pulled forward from the Dec 5-8 slot on the owner's order). All grading is strict out-of-time walk-forward: every fitted parameter comes from seasons strictly before the scored season (the <s assertion is in the training code), Beta calibration is fit only on the previous season's graded rows, and all outcomes come from the DUCK-02 repaired tables. Panel lines are the BettingPros consensus main line with POWER devig (47,383 graded points rows, 43,896 PRA rows, zero unmapped games). Points and combos remain banned from live probability use; everything here is shadow pricing only. Nothing was armed, no serving code changed, no commits made.

## Verdicts, stage by stage

**Stage A, points: the model ties the market panel head-on and clearly adds value in a blend.** Pooled holdout (2023-24 + 2024-25, n = 33,690 graded lines): calibrated model log loss 0.69148 vs panel 0.69156, a paired difference of -0.00009 ± 0.00036 (a statistical tie). It passes every calibration bar in the ruling: ECE 0.0011 (bar < 0.028), slope 1.109 (bar [0.88, 1.12]), bias -0.34pp (bar < 1.25pp), dispersion κ 0.976 (bar [0.92, 1.08], vs the v1 model's 0.68-0.78). The Tier-2 blend-uplift test passes: blending the model into the panel improves log loss monotonically out to w = 0.40 (the edge of the searched grid), paired -0.00055 ± 0.00014, bootstrap 95% lower bound above zero. Against a priors-only baseline the model wins decisively (-0.0467 ± 0.0023), so the machinery earns its keep over the trunk priors alone; it just does not beat the market's own number straight up. Mean-points RMSE 6.46, mean bias -0.24 points.

**Stage B, combos (PRA): the joint model beats the PRA panel outright on log loss.** Pooled holdout n = 32,698: model 0.69082 vs panel 0.69248, paired -0.00166 ± 0.00049 (p = 0.001), and the edge appears in both folds separately. ECE 0.0009 and bias +0.16pp pass easily. The one miss is the calibration slope, 0.812 pooled, just outside the [0.88, 1.12] bar (folds 0.843 and 0.882): the probabilities are still somewhat too sharp even after prior-season Beta calibration. Real signal, imperfect calibration; shadow only, as standing rules already require.

**Stage C1, M2 Gaussian copula vs independence: does not earn its place. KILL.** Copula log loss 0.69082 vs independence 0.69084; paired gain 0.000024 ± 0.000023 (about 1.0 SE), far under the adoption standard. The fitted cross-stat correlations are real but too small to move combo prices. Independence is the shipping form if combos ever ship.

**Stage C2, defensive matchups (RUL-20261202-B Q2 design): KILL on the ruling's own 4-part bar.** Overall paired gain -0.000012 ± 0.000082 (M1 a hair worse than M0, deep inside noise). Bar 1 (lift) fails; bar 2 (slope) passes (M1 slope 1.079 vs M0 1.109, inside [0.92, 1.08] and closer to 1.0); bar 3 (bias) fails on the points prong (M1 mean bias -0.250 pts vs the 0.15 cap; M0 itself sits at -0.236, so the base model carries most of that bias and the matchup shift does not fix it); bar 4 (top-decile shifts must win at 2 SE) fails (+0.00019 ± 0.00064). High-usage starter slice (projected minutes ≥ 28, prior-season usage ≥ 22%, n = 10,010): gain +0.00006 ± 0.00012, nowhere near the slice bar of +0.0020 at 2.5 SE, so bar 1 fails on both its paths and there is no slice to gate to. Pregame expected assignments via shrunk Ridge suppression, positional affinity, switching entropy and within-team centering, exactly as designed, add nothing measurable to a model that already conditions on minutes and team totals. This closes the matchup question for December per the Q1/Q2 rulings.

**Stage C3, ARCHR dead zone: the pattern is real in direction, short of proof at the 2 SE standard.** Inside 0.35 SD of the line (n = 27,156, 81% of rows) the model is worse than the panel (gain -0.00048 ± 0.00032, preferred-side hit rate 51.6%). Outside 0.35 SD (n = 6,534) the model gains +0.00244 ± 0.00132 (1.85 SE, hit rate 55.4%). The far slice (> 0.70 SD, n = 829) is underpowered (+0.00139 ± 0.00652). Operational read: model-vs-panel disagreement inside the dead zone carries no signal and should never be quoted as an edge; the near-outside band is where any model edge lives, and it needs a bigger sample to certify.

## Stage A detail

Per fold (calibrated model vs panel, paired log-loss difference with game-clustered bootstrap SE, B = 2,000):

| Fold | n | Model LL | Panel LL | Paired diff | Model slope | ECE | Bias |
|---|---|---|---|---|---|---|---|
| 2023-24 | 16,016 | 0.69143 | 0.69184 | -0.00041 ± 0.00043 | 1.823 | 0.0018 | +0.15pp |
| 2024-25 | 17,674 | 0.69152 | 0.69131 | +0.00021 ± 0.00058 | 0.941 | 0.0008 | -0.77pp |
| Pooled | 33,690 | 0.69148 | 0.69156 | -0.00009 ± 0.00036 | 1.109 | 0.0011 | -0.34pp |

Two honest caveats. First, the raw (uncalibrated) model is far too sharp: raw slope 0.243, raw log loss 0.7087. The marginal dispersion is right (κ 0.976); the overconfidence is between-row, the same defect the Dec 1 attribution found in the Stage-1 refits, and the out-of-fold Beta layer is doing real work to repair it. Second, calibration transfer is unstable across folds: the 2023-24 slope of 1.823 comes from a Beta map fit on 2022-23, which is the one season scored with league-global parameters only (no fitted fold exists before it), so its raw probabilities (slope 0.139, bias -7.37pp) are unrepresentatively bad and the correction overshoots. The 2024-25 fold, whose map comes from a properly fitted season, lands at slope 0.941. Read the pooled slope with that in mind.

Injury-slate sub-slice (ruling bar: ECE < 0.035): rows on team-games missing a rotation player (trailing EWM minutes ≥ 20), n = 20,854: model LL 0.69175 vs panel 0.69194, ECE 0.0118, slope 0.994, bias -0.50pp. Passes.

M3 teamfit conservation: expectations are hard-renormalized to the T1 total after the teamfit factor; the assert |Σ E[PTS] − T1 total| < 0.05 holds on 100% of holdout games (max deviation 2.8e-14, i.e. exact up to float error). The fitted teamfit slope b is 0.263 in the 2024-25 fold.

Design points worth recording: PTS is built from components on every draw (2·2PM + 3·3PM + FTM, the identity holds by construction); minutes come from the ENGINE-01 sampler contract (one regime draw per game-draw, exact per-draw team minute sums, all stats off the same minutes draw); usage reallocation runs through a causal absence model (trailing-21-day rotation pool, position-similarity allocation weights, fitted elasticity on out-of-fold seasons); the per-draw team total is drawn around the T1 prediction (σ = 11.78 from the trunk) and player shares are rescaled to it; N = 4,000 draws per game.

## Stage B detail

PRA is priced off the same draws as points (shared minutes and pace environment). Per fold, calibrated copula model vs panel: 2023-24 paired -0.00155 ± 0.00070 (p = 0.014), 2024-25 paired -0.00177 ± 0.00069 (p = 0.005). The pooled slope miss (0.812) is the only bar failure; ECE and bias pass with room. Note the contrast with points: the PRA panel is softer than the points panel (panel LL 0.69248 vs the model's 0.69082), which is where the head-on win comes from.

## Data and method notes, including two deviations to know about

1. **Matchup reconciliation guard.** RUL-20261202-B Q2 specifies dropping games whose final score diverges from the matchup archive by more than 2%. Measured on this archive, summed matchup player_points run at a median 104.4% of actual team points (the source attributes some baskets against multiple defenders by construction), so the literal filter would delete 5,863 of 7,372 team-games (95%) for a source property, not join corruption. The archive joins on game_id directly (no date arithmetic, so the box-master date trap does not apply). What was enforced instead: game team-identity (the archive's two teams per game must equal team_game's two teams; 0 games failed). The 2% numbers are reported in full in `outputs/matchup_ablation.json`. This is a deviation from the letter of the guard, disclosed here rather than tuned around silently; the suppression estimates are per-100-possession ratios and the within-team centering removes level effects, so the test's relative read is unaffected.
2. **2022-23 is a calibration-donor season only.** It is scored with league-global parameters (stated in the brief's walk-forward design) and used to fit the 2023-24 Beta maps. Its own grades (LL 0.71634) are not holdout evidence and are excluded from every pooled number above.
3. The 430 over-populated archive games: this build never uses archive on-court lists (minutes come from the T2 trunk tables), so the Q2 exclusion is satisfied by construction.
4. The 25-game quarantine manifest is applied to lineup-dependent training (absence features) exactly as ENGINE-01 specifies; quarantined games remain scorable.
5. Starter-slice usage rates use team possessions while on floor as the denominator (the both-teams possession column halves the rate; caught and fixed during the build).

## Files

- Metrics: `outputs/stageAB_metrics.json` (folds + pooled), `outputs/matchup_ablation.json`, `outputs/archr_deadzone.json`, `outputs/kill_ledger.json`
- Graded rows: `outputs/graded_pts.parquet`, `outputs/graded_pts_holdout.parquet`, `outputs/graded_pra_holdout.parquet`, `outputs/matchup_graded_{season}.parquet`
- Simulations: `outputs/sim_{season}.parquet` (per-player CDF grids), fitted parameters in `outputs/params_{season}.json`
- Panel lines: `data/panel_lines_points.parquet`, `data/panel_lines_pra.parquet`; matchup pairs in `data/matchup_pairs.parquet`
- Code: `code/step0_maps.py`, `code/step1_panel_lines.py`, `code/step2_core_model.py`, `code/step3_matchups.py`, `code/step4_archr.py`

## What this does not change

Points and combos stay banned from live probability use. The Stage A blend result and the Stage B head-on PRA win are Tier-2-style evidence on historical walk-forward, not a promotion: the ladder still requires verified shadow slates and CLV reads before any weight is earned, and the PRA slope miss would have to close first. The copula and matchup kills are recorded in the kill ledger and should not be re-run in December.
