# MOD-PER-v1 (MOD-13): NBA Sub-Period Lines, Q1 and 1H Margins and Totals

## Verdict: PARTIAL

The slice model beats proportional full-game scaling on totals and on the pooled log loss bar, and fails on margins and on every calibration bar. The ruling's claim is half right: period totals are not a proportional slice of the full game (the fitted slice distribution is wider and responds differently than scaling implies), but period margins carry no measurable edge over the scaled full-game prior, and the probability surfaces are not calibrated to the ECE and slope bars out of time. Nothing is served or armed.

## Scope reconstruction (coordinator's ruling, stated as instructed)

The registry and morning-report market map assign MOD-PER-v1 to NBA first-quarter and first-half lines (DIRECT plus PROXY-III). This build is exactly that: NBA only, regular season only. No CBB period lines were built. The ruling's Market 17 title mentions CBB, but the program's CBB lane is closed for v3 design work, so CBB is declared out of scope here, not silently dropped.

## What was built

- Period outcomes derived from the banked ESPN-format play-by-play files (2023 to 2026 files, one at a time, five columns only). The score at the last play of period 1 is the Q1 score; period 2 gives the 1H score; Q2 is 1H minus Q1.
- Model: for Q1 and Q2 separately, linear regressions of slice total on the T1 prior expected total and of slice margin on the T1 prior expected margin, plus shrunken team adjustments (home role and away role, shrinkage K = 40, half weight). Bivariate residual distribution per slice; family chosen on fit-window likelihood (Q1: Student-t, df 30, effectively Normal; Q2: Normal). The 1H distribution is Q1 plus Q2 in mean and covariance, so the coherence constraint E[Margin_1H] = E[Margin_Q1] + E[Margin_Q2] holds exactly by construction.
- Fitted slice behavior (fit window): Q1 total loads on expected game total with slope 0.320 and intercept -15.8 (about a 25.0% share at a 228 expected total); Q2 slope 0.352, intercept -23.2. Slice margins load on expected full-game margin with slopes 0.39 (Q1) and 0.37 (Q2), well above the proportional 0.25, consistent with the brief's starter-heavy Q1 story for the mean. The residual dispersion is where proportionality fails most: Q1 total residual sd is 8.2 points against 9.5 for possession-scaled proportional and 4.7 for a literal divide-by-4.
- Calibration: five-block out-of-fold Platt (logit) calibration on the fit window for the margin win surface and the total over surface; total residual sd scale (1.050 Q1, 1.0625 1H) chosen by split-half out-of-fold discrete log loss.
- Baseline: proportional full-game scaling. Means are the T1 prior expected margin and total divided by 4 (Q1) or 2 (1H); covariance is the fit-window full-game residual covariance divided by 4 or 2 (variance proportional to possession count, matching the ruling's "scaled to 12-minute and 24-minute possession counts" language); Normal family. A literal divide-the-whole-distribution baseline (variance divided by 16 or 4) was also computed; it is much weaker (Q1 total LL 4.040) and is reported in metrics.json as a secondary reference only. Bars are judged against the stronger primary baseline.
- Grading: fit window is games before 2024-10-01 (2,370 games), holdout is games on or after 2024-10-01 (2,359 games), strict out-of-time asserted in code. Margin slices are graded as binary log loss of P(slice margin > 0) with a 0.5 continuity correction. Total slices are graded as discrete log loss of P(slice total equals the realized integer total) from the fitted marginal, with identical discretization for model and baseline. ECE and calibration slope for totals use a binary over surface at the floor of the baseline slice mean, again identical for both. Paired bootstrap resamples games (2,000 draws pooled, 500 per slice).

## Bar-by-bar results (holdout, 2,359 games)

| Slice | Model LL | Baseline LL | Improvement | LL bar (>= 0.0040) | ECE | ECE bar (< 0.025) | Slope | Slope bar ([0.90, 1.10]) |
|---|---|---|---|---|---|---|---|---|
| Q1 margin | 0.6755 | 0.6732 | -0.0022 (SE 0.0016) | FAIL | 0.0334 | FAIL | 0.930 | PASS |
| Q1 total | 3.5407 | 3.5584 | +0.0177 (SE 0.0028) | PASS | 0.0432 | FAIL | 4.09 (over surface) | FAIL |
| 1H margin | 0.6570 | 0.6577 | +0.0007 (SE 0.0021) | FAIL | 0.0253 | FAIL | 0.856 | FAIL |
| 1H total | 3.9324 | 3.9381 | +0.0057 (SE 0.0023) | PASS | 0.0307 | FAIL | 3.65 (over surface) | FAIL |
| Pooled | 2.2014 | 2.2069 | +0.0055 (SE 0.0013, 95% CI [0.0028, 0.0080]) | PASS | n/a | n/a | 0.893 after cal. (0.868 before) | n/a |

Notes on the failures, plainly:

- Margins: the slice regressions and team adjustments add nothing over the scaled prior for who leads after Q1 or 1H. Q1 margin LL is slightly worse than baseline; 1H margin is a tie. The starter-heavy mean effect (slope 0.39) is real in the fit window but does not convert to out-of-time probability gains.
- Totals: the LL gains are genuine and significant (Q1 +0.0177, about 13 paired SEs from zero on the pooled figure), driven by slice-specific dispersion and share, not by the mean (model total mean error -0.76 Q1 and -0.94 1H, vs baseline -0.89 and -1.07; both underpredict holdout scoring).
- Calibration: ECE fails on all four surfaces (0.025 to 0.043). Margin bias is +0.027 (Q1) and +0.014 (1H): the model overstates home slice win probability out of time even after out-of-fold Platt calibration. The total over surface is unstable: its out-of-fold Platt slope was 0.21 (probabilities far too wide on the fit window), and after that compression the holdout slope is 3.7 to 4.1 (too narrow). That surface should not be trusted for pricing in this form; the discrete total distribution, which is what the LL bar grades, is the usable output.

## Price witness

Contrary to the expectation going in, banked sub-period prices do exist: the BettingPros library manifest lists NBA q1-spread, q1-over-under, first-half-spread and first-half-over-under as CORE series in the GCS library (no local backtest-frame extraction existed). A bounded pull for the 2024-25 regular season window (2024-10-20 to 2025-04-15) was banked under data/prices/ and graded as a witness (not a bar):

- Totals: model cover probabilities at the consensus closing line lose to the devigged market on both slices. Q1 total (689 matched games): model LL 0.7207 vs market 0.6930, a gap of +0.0277 nats. 1H total (681 games): model 0.7388 vs market 0.6925, gap +0.0462. The market's period totals are better than this model's, consistent with the calibration failures above.
- Spreads: UNGRADEABLE-ON-PRICE. In the banked spread feed, events carry a single side and books report the line with inconsistent sign conventions (the same event appears at both +L and -L at near-identical odds), so home/away devig pairing cannot be reconstructed reliably. No spread price was fabricated or forced.

## Data defects and cross-validation

- ID space mismatch: the play-by-play files key games by ESPN ids (401...) while team_game and the priors use NBA ids (222...). Crosswalk was built by matching on game date plus final home and away scores: 5,150 of 5,255 team_game games (98.0%) matched uniquely, 22 were ambiguous (same date, same finals) and 83 unmatched; ambiguous and unmatched games were dropped.
- Period alignment check: team_game carries cumulative points through Q3 from the NBA feed. Against the play-by-play end-of-Q3 score on matched games, exact agreement is only 50.0%, agreement within 2 combined points is 89.9%, and 1.7% of games differ by more than 6 combined points. Small differences look like period-boundary scoring attribution between the ESPN and NBA feeds; games over 6 points were dropped as likely wrong matches or corrupt attribution (5,061 games survived, then 4,729 after the priors join and regular-season restriction). The 50% exact rate is a real defect in period-level ground truth and adds noise to every slice outcome; it is a reason the margin results should be read as "no edge found under noisy labels", not as proof no edge exists.
- Priors: T1 margin_mean is a separate head from pts_pred minus opp_pts_pred (they differ by up to 2.5 points on early rows with no league history). This build uses margin_mean for expected margin and pts_pred plus opp_pts_pred for expected total, as the table intends. Realized full-game values were used only for the baseline's fit-window residual dispersion, never as features.

## Declared deviations from the brief

- Coach Q1 substitution timing: not built. No leak-safe source in the allowed tables.
- Team Q1 starting-five net rating and lineup net ratings: not built. The allowed starter-strength proxy surface (prior-games team slice shares) is represented only in reduced form, as the shrunken team home-role and away-role slice adjustments; a true starting-five net rating needs lineup stint data that was out of scope for this v1.
- Opening-script pace: not a separate feature. It is absorbed by the fitted Q1 share and dispersion.
- Calibration layer: Beta calibration was implemented as Platt logistic calibration on the logit of the probability (a two-parameter logit-layer, the standard Beta-calibration special case used by the sibling lanes), fit out-of-fold as specified.
- Regular season only: playoffs (about 6% of games) were excluded so the slice shares are not contaminated by playoff rotation patterns; the brief does not carve this out, so it is declared here.

## Files

- code/build.py (derivation, fit, calibration, grading, bootstrap), code/witness.py (price witness), code/pull_prices.py (bounded BettingPros pull).
- outputs/metrics.json (all metrics, bars, bootstrap, witness), outputs/kill_ledger_row.json (sibling schema, proportional-scaling baseline as baseline_LL), outputs/graded_rows.parquet (2 rows per holdout game, model and baseline probabilities), outputs/fitted_params.json (regressions, covariances, calibration, scales), outputs/build.log, outputs/price_witness.json.
- Peak RSS of the build: 197 MB (target under 600 MB). Build verified on disk after the run.
