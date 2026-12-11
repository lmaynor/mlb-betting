# MOD-31: NHL assists split + points goals-leg refit (mod-nhl-pts-v2)

Built and graded Dec 3, 2026 under RUL-20261203 section 1.3. Two separate verdicts:

- **Assists: PROMOTE on the numbers.** Split out of points as its own family, the standalone assists model reproduces its v1 grade exactly on the same holdout: blend weight 0.22 with certainty 1.000, every probability bar passing. The venue check on Kalshi's assists series passes on spread (median 3 cents) but the held tape cannot certify $10 of depth at the touch (the median market in the series has never traded), so live use stays shadow and per-game depth-gated until a book actually shows the depth.
- **Points: KILL.** The rebuild did what was asked: the copula is gone, goals and assists are joined through a shared team-scoring factor, and the goals leg was rebuilt on expected goals. The rebuilt goals leg is genuinely better on its own (its standalone blend weight rose from 0.28 to 0.36). The population-wide points probabilities also improved on every measure. But on the priced lines, where the blend weight is earned, points still sits at 0.04, the same as v1, with an uplift interval that straddles zero and zero executable fires. The ruling's kill line is weight under 0.10 after the rebuild, so points is killed. Assists stays alive on its own track, per the ruling.

## What was graded

Same frames as v1 throughout. Fit window: games before Oct 1, 2024. Holdout: Oct 1, 2024 onward, regular season, skaters with expected ice time of at least 12 minutes, 96,591 player-games. The priced witness is the same devigged median pair panel v1 used (assists 43,346 lines, points 40,890, goals 45,445). Controls ran before any new number was read: v1's fitted values reproduce in-run (gamma 0.0, dispersions 0.04 / 0.04, frailty 0.02), and the assists grades reproduce v1's published numbers to the fourth decimal (asserted in code).

## Part A: assists as its own family

The model is unchanged from v1's assists surface (expected ice time times a shrunk trailing assist rate, Negative Binomial, out-of-fold Beta calibration). What changed is only the bookkeeping: it is now graded and reported as a standalone family.

Population grades on the holdout (bars: ECE under 0.022, bias within 1.25 points, slope in [0.88, 1.12]):

| Line | Log loss | Slope | ECE | Bias | Verdict |
|---|---|---|---|---|---|
| 0.5 | 0.5358 | 0.935 | 0.0068 | +0.46pp | PASS |
| 1.5 | 0.1661 | 0.975 | 0.0020 | +0.20pp | PASS |
| Pooled | 0.3510 | 0.982 | 0.0034 | +0.33pp | PASS |

Blend witness against consensus on the priced panel: weight 0.22 (bootstrap mean 0.213, share of resamples above zero 1.000). The paired uplift at that weight is +0.00043 log loss per line with a 95% interval of [+0.00011, +0.00074], entirely above zero. Both of the ruling's statistical prongs pass.

Venue liquidity check, from held tape (the Kalshi singles-study census of Nov 28, 2026, the full KXNHLAST population): 442 active markets across 13 events, 94.1% two-sided, median spread 3.0 cents, 75th percentile 4.0 cents. The spread leg passes (bar: at most 4 cents). The depth leg does not certify: the median market in the series carries zero traded volume and zero open interest, and the sampled two-sided books are few and thin on the ask side (median depth within 3 cents of the touch: about 14.5 contracts on the bid, 5.1 on the ask, against a $10 bar). So the promotion is real as a blend component and conditional as an execution source: a specific game's book still has to show the depth at decision time, which is the desk's per-fire gate in any case.

## Part B: points refit

**The joint.** The copula layer is deleted. Goals and assists are drawn independently given a shared team-scoring factor for that game (a gamma factor integrated over 7 quadrature nodes). The factor's variance was measured, not fit to outcomes: fit-window team-game point totals run overdispersed against the sum of the player means at tau-squared 0.191, which is what generates the goal-assist correlation. The assists leg inside points is v1's mean, verbatim. Only the goals leg was rebuilt.

**The goals leg.** A per-shot danger model (logistic regression on distance, angle, shot type, strength state, empty net) was fit on 79,983 on-target shots from games before the split (log loss 0.2835, AUC 0.768, base goal rate 10.3%). Each player's expected goals per game is then trailing expected-goals rate (600-minute shrinkage to position priors, shots era only) times a career finishing multiplier (trailing goals over expected goals, shrunk with prior mass 25, clipped to [0.7, 1.4]) times two opponent terms, both fit at full strength (exponent 1.0): the opposing team's trailing goals-against per expected-goals-against (its save-side conversion) and its trailing expected-goals-against volume relative to league (league mean 3.13 per team-game). The fitted level scalar came out at exactly 1.00, so the construction is correctly scaled with no fudge factor. Dispersion refit to 0.09. All hyperparameters were fit on the 42,795 shots-era rows inside the fit window (the 2023-24 season), with five-fold out-of-fold refits behind the calibration, matching v1's discipline (shared global components fit on the full fit window; family parameters refit per fold).

**The goals leg on its own: better.** Before the rebuild, the v1 goals leg's blend weight on the anytime-goal panel (measured here for the first time; v1 never computed it) was 0.28 with certainty 1.000. After the rebuild it is 0.36 with certainty 1.000, and its holdout surface improved slightly (log loss 0.42039 vs 0.42068, slope 0.921, ECE 0.0070, bias −0.67pp). One honest counterweight: on the era fit rows themselves, the new leg's count likelihood is a hair behind the v1 leg (−0.4658 vs −0.4648 per row). The realized-rate leg fits its own window marginally better; the expected-goals leg blends better out of sample. Both facts are reported; the decision-relevant one is the holdout weight.

**Points: the weight did not move.** Population-wide, the refit is strictly better than v1's shipped points (pooled over the 0.5 / 1.5 / 2.5 rungs: log loss 0.32498 vs 0.32569, slope 0.995 vs 0.989, ECE 0.0021 vs 0.0042, bias −0.02pp vs +0.42pp), and every probability bar passes. On the priced panel the picture is the same as v1: model log loss 0.68001 vs consensus 0.67112, priced slope 0.756, blend weight 0.04 (bootstrap share above zero 0.76), uplift at that weight +0.00001 with a 95% interval of [−0.00005, +0.00007] that straddles zero, and zero executable fires under the standing rule (blend edge of at least 2.5 cents over the takeable median price, either side). The promote bar (weight at least 0.15, uplift lower bound above zero, positive executable return) fails on all three counts; the partial band starts at 0.10; 0.04 is under the kill line.

**Read of the result.** The ruling's diagnosis was half right: the goals leg did carry fixable weakness, and fixing it moved the goals surface. But the points failure was never mainly the goals leg. On the full population the joint model is now well calibrated, yet on the slice of players who actually get points lines, the model still carries no information the books lack. That is the same information-bound pattern as NBA blocks (MOD-29): calibration and construction repairs are now tested and excluded as the cause for points. Per the ruling, the family is killed rather than kept as a partial, and no further points iteration is proposed on this evidence.

## Process notes

- One build defect was caught and fixed before any reported number was produced: the first run keyed the shots-era flag to the wrong digits of the NHL game ID, which silently made every historical game "shots era" (the run's own diagnostics exposed it: the era fit population equaled the full fit population, and league expected-goals-against per game read at half scale, 1.51 vs the corrected 3.13). The run was killed, the split fixed (season is the first four digits of the 10-digit game ID), sanity assertions added, and the build rerun end to end. Every number above is from the corrected run. Part A does not touch the era features and reproduced identically in both runs.
- Peak memory 1,139 MB. The first (defective) run was also interrupted once by a runtime restart; the rerun completed cleanly.
- A per-shot danger model is a shared global component: it is fit once on all pre-split shots, as v1 fit its position priors once on the full fit window. The family-level parameters behind the calibration were refit per fold. Disclosed rather than hidden.
- Nothing served or wired. Frozen families untouched (saves, SOG-v5, CBB game lines, turnovers).

## Files

- Code: `code/build.py`
- Outputs: `outputs/metrics.json`, `outputs/fitted_params.json`, `outputs/kill_ledger_row.json`, `outputs/graded_rows.parquet` (96,591 holdout rows with v1 and v2 probabilities side by side), `outputs/run.log`
