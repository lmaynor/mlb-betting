# MOD-19 / MOD-CBB-GL-v2 — Build Report (Dec 2, 2026)

Design ruling: RUL-20261202-F. Stages built: V2_0, V2_1, V2_2 (S1 only; chain stopped there by the pre-registered bars). V2_3 was not built; it is gated on the decision read in section 5, which fails.

## Verdict

**CBB game lines stay dead for Month 1-2. The ruling's kill condition is met, and V2_3 is not authorized.**

Three findings, in order:

1. **V2_1 fails its mandatory ship bar.** Fixing the venue model (neutral-site HCA exactly 0, base HCA refit on converged games) repaired the spread level completely: spread bias went from +6.41pp (v1 priced) to −0.26pp, and spread log-loss improved +0.0161 at 8.5 standard errors. But the moneyline gain the ruling predicted (+0.008 to +0.014) does not exist: paired ML gain is +0.0003 (z 0.22) against a bar of +0.0050 at 3 SE. Both add-on terms (conference HCA delta, empirical-Bayes team venue HCA) were killed at their sub-bars.
2. **V2_2's core is killed at its first ablation.** The state-space ratings engine (dynamic prior weight, recency decay, ridge solve) significantly hurts moneyline accuracy (−0.0073, z −4.37) versus the v1 scaffold it was meant to replace. It does improve totals (+0.0088, z +3.19), but the ruling's sub-bar kills any component that harms a target market, so the chain stopped. Margin damping and pace asymmetry were killed at tuning (both folds selected them off); the xPPP target was tuned on but never reached a holdout ablation.
3. **The decision read fails on both prongs.** Re-grading the surviving config (V2_1 config A) on the BNK-17 closing archive: Tier-2 is not clear (priced ML ECE 0.0358 vs the 0.022 bar; bias −3.58pp vs the 1.25pp bar), and MID_CONF blend uplift versus the closing consensus is negative with its entire 95% interval below zero (−0.0006 [−0.0012, −0.0000] at the best weight, w = 0.15). Per RUL-20261202-F section 4, that is the kill condition for CBB-GL Month 1-2, stated plainly: even with clean HCA and neutral handling, and with the state-space and xPPP paths measured and rejected on their own bars, the model still loses to the close in the mid-conference partition where a real edge would have to live.

What the build did buy: the ML deficit to the close narrowed from v1's −0.0332 to −0.0209, and the spread deficit from −0.0537 to −0.0237. The HCA fix was real and worth roughly a third of the ML gap. The remaining gap survived every repair the ruling prescribed, which is evidence it is mostly genuine closing-market efficiency on this data rather than another fixable defect.

## Method (applies to every stage)

- Distributions frozen throughout: margin Student-t (nu = 7, scale 12.2544), total Normal (sigma 17.6542). Market prices are a grading witness only, never inputs or fitting targets.
- Every hyperparameter fit strictly on seasons before the fold season (folds: 2025, 2026). All stage comparisons are paired on identical priced rows with game-clustered bootstrap SEs (B = 2,000, seed 7) through the backtest frame.
- Data layer is v1's exactly (Torvik priors from file S−1, ESPN games master, team box scores), plus per-side box columns for the xPPP target and prior-season conference membership for the conference delta.

## V2_0 — pruned v1 (reproduction gate)

Ratings scaffold plus a single HCA only; rest term, postseason indicator, M17 availability delta, and global intercept (enforced exactly zero) all dropped.

| Check | Result |
|---|---|
| Stage-1 selection on 2022–2024 | G0 = 3.0, closed-form HCA = 6.0859 — identical to v1's recorded values |
| Reproduction vs the ruling's expected baseline | pooled ML LL 0.5339 on n = 11,230 graded games, diff +0.0000 — PASS, build proceeded |
| Frozen-link read (the link used for all later stages) | LL 0.5342, ECE 0.0289, slope 1.022, bias +2.62pp |
| Neutral-site diagnostic | mean residual +0.166 pts (SE 0.304, n = 1,408), already inside ±0.50 |
| Monthly home-residual span (graded holdout) | 1.63 pts (Nov −1.88 to Feb −3.51 range pattern; see note in section 6) |

## V2_1 — venue model rebuild

Fits per fold (fit window = seasons before the fold): base HCA h_0 = 2.893 (2025 window) / 2.957 (2026 window), estimated on non-neutral games where both teams had at least 8 games played (the converged-ratings subset; the all-games closed form on the same windows is 6.086 / 6.182, which is the v1 defect reproduced). Conference delta +0.420 / +0.350. Team venue deviations: shrinkage k_hca tuned to 100 in both folds.

| Ablation | ML gain (z) | Spread gain (z) | Other reads | Bar | Result |
|---|---|---|---|---|---|
| A: uniform h_0, neutral = 0, vs V2_0 | +0.0003 (0.22) | +0.0161 (8.52) | spread bias −0.26pp; neutral resid +0.166; monthly span 1.63 | ML ≥ +0.0050 @ 3 SE: FAIL. Spread ≥ +0.0100 @ 3 SE: PASS. Bias ≤ 2.0pp: PASS. Neutral ±0.50: PASS. Span ≤ 4.8: PASS | **Ship bar FAILED (ML prong)** |
| B: A + conference delta | +0.0007 (4.57) | −0.0003 (−1.64) | ECE 0.0358 → 0.0305 | ≥ +0.0010 @ 2 SE on ML or spread: FAIL (magnitude floor) | KILLED |
| C: A + EB team venue HCA | +0.0008 (1.16) | −0.0037 (−4.41) | ECE 0.0358 → 0.0192 | ≥ +0.0010 @ 2 SE, no harm: FAIL, plus significant spread harm | KILLED |

Why the ML prong failed, in one paragraph: on the probability frame, cutting HCA from 6.09 to 2.89 moved win-prob bias from +2.62pp to −3.62pp. It overshot. The v1 error was not a level error; it was a season-phase pattern (home teams underpredicted in November, overpredicted from December on) that averages near the log-loss optimum at the old level on ML while badly distorting cover probabilities at a fixed line. That is why the same change is worth +0.0161 on spread and ~0.0000 on ML. The ruling's forensic read ("inflated HCA causes the ML deficit") is borne out for spread and not for ML.

Stage outcome: V2_1 does not ship. Config A is nevertheless carried into V2_2 as the HCA layer, because it dominates V2_0 where they differ (spread +0.0161 at z 8.5, bias fixed, ML neutral to within 0.0003). Building V2_2 on the 6.09 HCA would have re-imported a measured +6.41pp spread bias. This is a component choice, stated openly; it does not change V2_1's failed verdict.

## V2_2 — state-space ratings + xPPP target

Engine B: per-date weighted ridge solve over team offense/defense efficiencies (conjugate-gradient solver, verified against the dense solve to 6.5e-08), prior weight k_prior/(k_prior + n_eff), exponential recency decay, tempo state with the same weighting. HCA layer: config A protocol refit on engine-B residuals (h_0 = 3.165 / 3.232 by fold, inside the ruling's 3.0–4.2 band). All hyperparameters tuned per fold on the last fit-window season only.

Tuning outcomes (both folds agree): k_prior = 8, half-life = 20 games, ridge lambda = 0. Huber margin damping: selected OFF in both folds (no damped slope beat the raw target in-window). Pace asymmetry: w_slow = 0.5 (symmetric) selected in both folds. xPPP blend: alpha = 0.7, s3 = 0.78 (2025 fold) and alpha = 0.3, s3 = 0.70 (2026 fold), but the tuning-score deltas were tiny (0.0016 and 0.0001), i.e. no meaningful in-window signal.

| Ablation | ML gain (z) | Spread gain (z) | Total gain (z) | Bar | Result |
|---|---|---|---|---|---|
| S1: state-space core vs V2_1-A | −0.0073 (−4.37) | −0.0005 (−0.22) | +0.0088 (+3.19) | ≥ +0.0010 @ 2 SE on a target market, no significant harm on another | **KILLED** (significant ML harm); chain stops |
| S2: + margin damping | not run | | | candidate identical to base at tuning (damping off) | KILLED AT TUNING |
| S3: + xPPP luck-stripped target | not run | | | chain stopped at S1 | NOT ABLATED, NOT SHIPPED |
| S4: + pace asymmetry | not run | | | candidate identical to base at tuning (w_slow = 0.5) | KILLED AT TUNING |

The V2_2 ship bar (ML ≥ +0.0060, spread ≥ +0.0120, total ≥ +0.0080, each at 3 SE; spread and total slopes ≥ +0.35; ECE < 0.022; ML slope in [0.85, 1.15]) was never reached, because the chain's first link failed. Engine B's one real gain, totals, is recorded in the kill ledger; under the ruling's non-resurrection discipline it does not authorize a totals-only carve-out from this build.

## Price grade of the surviving config (V2_1 config A) on the closing archive

BNK-17 closes, POWER-devig consensus (K ≥ 3 real books; Consensus-row fallbacks: spread 1,044, total 1,908), frozen links, frame machinery. Pooled folds; per-fold paired gains in parentheses.

| Market | n | Paired LL vs consensus | ECE | Slope | Bias | Blend best (w, gain, 95% LB) | ROI median / best |
|---|---|---|---|---|---|---|---|
| ML | 11,020 | −0.0209 ± 0.0018 (−0.0221 / −0.0197) | 0.0358 | 1.049 | −3.58pp | 0.15, −0.0005, −0.0010 | −14.6% / −0.6% |
| Spread | 11,068 | −0.0237 ± 0.0022 (−0.0215 / −0.0259) | 0.0784 | −0.028 | −0.26pp | 0.15, −0.0007, −0.0014 | −6.2% / −4.3% |
| Total | 11,109 | −0.0361 ± 0.0025 (−0.0360 / −0.0361) | 0.0981 | −0.082 | +1.93pp | 0.15, −0.0015, −0.0022 | −6.0% / −4.3% |

Blend uplift is negative at every weight in [0.15, 0.40] in all three markets (the best weight is the smallest one, 0.15, everywhere). The best-book ML ROI of −0.6% has a confidence interval spanning zero and is the same price-shopping mirage pattern as v1's +3.7%; it is not an edge.

## Section 5 — the D3 decision read (RUL-20261202-F section 4)

D3 partitions by min-team games-before (SHARD_TAXONOMY v1.0, as implemented in the v1 grade), ML market:

| Shard | n | Paired LL vs consensus | Blend best (w, gain, 95% CI) |
|---|---|---|---|
| EARLY_NONCONF (0–11) | 3,692 | −0.0340 | 0.15, −0.0001 [−0.0012, +0.0012] |
| MID_CONF (12–25) | 4,913 | −0.0138 | 0.15, −0.0006 [−0.0012, −0.0000] |
| LATE_TOURNEY (26+) | 2,415 | −0.0151 | 0.15, −0.0009 [−0.0017, −0.0002] |

Go condition for V2_3: Tier-2 clear AND MID_CONF blend uplift non-negative with 95% lower bound above 0.

- Tier-2: ECE 0.0358 (bar < 0.022) FAIL; slope 1.049 (bar [0.85, 1.15]) PASS; |bias| 3.58pp (bar < 1.25pp) FAIL. **Not clear.**
- MID_CONF blend: gain −0.0006, lower bound −0.0012. **Fails** (negative point estimate, entire interval at or below zero).

**Both prongs fail. The ruling's kill condition for CBB-GL Month 1-2 is met. V2_3 (roster continuity) is not built and should not be built on this evidence.**

## Kill ledger

Eight rows written to `outputs/kill_ledger_rows.json` (frame schema): `cbb_gl_v2_h_conf_delta` (KILL), `cbb_gl_v2_h_team_eb` (KILL), `cbb_gl_v2_state_space` (KILL), `cbb_gl_v2_margin_damping` (killed at tuning), `cbb_gl_v2_pace_asymmetry` (killed at tuning), `cbb_game_lines_ml_price_v2` (FAIL), `cbb_game_lines_spread_price_v2` (KILL), `cbb_game_lines_total_price_v2` (KILL, carries the decision read). The xPPP target has no ledger row: it was neither killed at a bar nor shipped; the chain stopped before its ablation, and the report records its tuning evidence above.

## Section 6 — method notes and discrepancies (reported, not engineered around)

1. **Engine-B level bug, found and fixed mid-build.** The first engine-B implementation fit raw per-100 targets against full-efficiency priors, biasing every pair sum toward half the league level; totals predictions were off by ~100 points RMS (total paired read −8.25, an impossible value that exposed it). The fix (regression target y + league efficiency, predictions subtract the league level once) was verified on a fresh pass (total residual SD 17.3 vs the frozen 17.65) and the entire V2_2 run was redone from a cleared cache. The discarded first read is not used anywhere in this report. Final tuning choices were unchanged by the fix, which is consistent with the bug living in the level, not the margins.
2. **The ruling's "monthly span currently 8.0 pts" does not reproduce on the graded holdout.** At V2_0 the graded-holdout monthly home-residual span is already 1.63 pts (the 8.0 figure traces to v1's training-window/base-model pattern). The V2_1 span bar (≤ 4.8) is therefore met before any fix on this population; it is reported as PASS with this caveat rather than as a V2_1 achievement.
3. **Engine-A h_0 landed just below the ruling's expected band.** The converged-subset estimator gives 2.893 / 2.957 against the ruling's "must land ~3.0–4.2". Reported as measured; the estimator was not adjusted to force the range. Engine B's refits on the same protocol land at 3.165 / 3.232, inside the band.
4. **Solver note.** This VM's dense LAPACK solve costs ~2 s per date batch, so engine B uses warm-started conjugate gradient on the same normal equations (max deviation from the dense solve 6.5e-08 on a synthetic system of the same structure). One engine-B season pass takes ~2 s.

## Files

- Code: `cbb-gl-v2/src/` (common.py, engine_a.py, engine_b.py, hca.py, grade.py, stage_v20.py, stage_v21.py, stage_v22.py, price_grade_v22.py, make_ledger.py)
- Stage outputs: `cbb-gl-v2/outputs/` (v20.json, v21.json, v22.json, price_grade_v22.json, preds_*.parquet, panels.parquet, kill_ledger_rows.json, run logs)
- Registry: WORKSTREAMS.md rows RUL-20261202-F and MOD-19
