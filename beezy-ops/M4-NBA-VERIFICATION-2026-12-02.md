# M4-NBA VERIFICATION — does the regulation-only fitting discipline bind on ENGINE-01's T1?

Run Dec 2, 2026, as the follow-up ENGINE-01's build report left open
(the cross-sport addendum required an explicit verification line:
"M4 regulation-fit discipline → NBA game lines. Fit regulation, price
overtime as its own component, never let the decider contaminate the
regulation fit."). All measurements below are new, run read-only on
the shipped engine tables and the DUCK-02 stint table. Fit window and
holdout are the engine's own: fit = game_date before 2024-10-01
(2,626 games), holdout = on/after (2,629 games). Pipeline
cross-checks: recomputing the shipped grades from the shipped tables
reproduces the build report exactly (margin log score -4.10842 vs
reported -4.1084; team-total log score -3.91184 vs -3.9118; OT log
loss 0.19026 vs 0.1903; sigma_global 13.721 recomputed vs 13.724
shipped), so the merges and windows are the engine's own.

## Verdict

**The discipline applies in principle, T1 violates it in form, and
the violation is measured and immaterial in effect. For pricing
purposes the construction is already satisfied; no refit is owed.**

In form: not one T1 component is fit on regulation-only scores. The
team ratings, the margin sigma, the totals sigma and the M16 sigma
head are all fit on final (overtime-inclusive) scores and
possessions, because the shipped team-game table carries finals only.
The contamination the M4 rule guards against is real and visible in
the fitted numbers: the final-fit margin sigma (13.72) is pulled down
toward the compressed overtime margin distribution (overtime-game
final margins have sd 5.6 on the fit window), while the
regulation-only margin sigma on the same windows is 14.03.

In effect: rebuilding the margin and totals distributions the M4 way
(regulation component fit on regulation outcomes, overtime as a
separate mixture component, composed for pricing, all parameters
from the fit window) changes holdout log score by -0.0004 ± 0.0008
per game on margins and +0.0003 ± 0.0004 per team-game on totals.
Both are zero inside their standard errors. The overtime component
T1 does carry separately (OT probability, P(2OT | OT), the OT regime
total T2 consumes) is calibrated on the holdout: predicted OT team
minutes 268.10 vs 267.62 realized, OT points per team 11.78 fitted
vs 12.03 realized, P(2OT | OT) 0.124 fitted vs 0.105 realized on
124 OT games.

Why the hockey failure mode does not transfer at current rates:
overtime is 5.5% of fit-window games and 0.60% of all possessions,
and an NBA overtime period is ordinary basketball whose points are
part of the settled final, not a decider artifact bolted onto a
regulation result. The priced target (Kalshi spreads and totals
settle including overtime) is the final score, and T1's mean is a
full-game mean by construction, so there is no regulation parameter
being misidentified the way Dixon-Coles rho is when fit on finals.
The one place a regulation quantity is derived, the tie mass inside
the OT probability, is corrected by a factor (c_ot = 2.02) fitted to
the realized OT rate itself.

## 1. What each T1 component was actually fit on

From `engine-build/code/stage2_t1.py` and `stage0_prepare.py`. The
team-game table's points and possessions are finals (regulation plus
all overtime periods); no regulation-score column exists in the
shipped tables.

| Component | Fit target | Regulation-only? |
|---|---|---|
| Team off/def PPP ratings, pace (walk-forward EWM) | Final points per final possession, final possessions | No. OT is 0.60% of fit-window possessions; OT PPP 1.093 vs regulation PPP 1.145, so blending moves a rating by roughly 0.03% |
| Home-court advantage (2.51) | Fit-window final margins | No |
| Margin sigma_global (13.72) | Std of fit-window final-margin residuals | No. Regulation-only value: 14.03 |
| M16 sigma head | OLS on log squared final-margin residuals | No (head lost to global sigma anyway) |
| Totals sigma (11.78) | Std of fit-window final team-total residuals | No. Regulation-only value: 11.58 |
| Pace sigma | Final pace residuals | No |
| OT probability | Separate head: normal tie mass (using the final-fit sigma head) times c_ot = 2.02, fitted to the realized fit-window OT rate (5.52%) | OT component fitted on OT outcomes, as it should be |
| P(2OT \| OT) = 0.124, OT regime total 268.10 | Empirical from realized period counts, fit window | Yes, an OT-only component |
| Blowout hazard | Realized Q3 margin (a regulation quantity) regressed on predicted final margin | Regulation outcome, not a score-distribution parameter |

## 2. Holdout calibration of the composed OT slice

Realized holdout OT rate: 4.72% (124 of 2,629 games), down from
5.52% on the fit window. Mean predicted P(OT): 4.37%. The level miss
is rate drift between windows, not a fitting-target artifact, and
the head still beats the base rate on log loss (0.19026 vs 0.19074,
the build report's numbers). Discrimination is nil by design: mean
predicted P(OT) is 4.381% in games that reached OT and 4.373% in
games that did not; it is a frequency component, not a classifier.

| OT-slice quantity | T1 implied / fitted | Holdout realized |
|---|---|---|
| P(OT) | 4.37% mean predicted | 4.72% (124/2,629) |
| P(2OT \| OT) | 0.124 | 0.105 (13/124) |
| Team minutes in an OT game (OT regime total) | 268.10 | 267.62 |
| OT points per team per OT game | 11.78 (fit window) | 12.03 |
| Final margin in OT games | mean predicted margin +1.85 | mean realized +0.38, mean \|margin\| 4.48 |

Residual structure on the holdout confirms the mixture shape the
single normal smooths over: margin residuals (realized minus
predicted) have sd 14.93 in regulation games and 6.66 in OT games,
and team-total residuals average +10.90 points in OT team-games
(the overtime points the blended full-game mean only fractionally
expects) against -0.02 in regulation team-games. That is the
expected signature of a full-game mean priced unconditionally; the
question is whether separating the components scores better, which
is section 3.

## 3. The regulation-only refit, paired on the holdout

Two components were refit regulation-only on the same windows, with
every parameter from the fit window and the shipped predictions
(margin mean, team points, P(OT)) held fixed, so the only change is
the M4 construction itself.

**Margins** (scored as a probability mass function over integer
margins, both models): shipped = Normal(margin mean, 13.72).
Composed = (1 - P(OT)) x Normal(margin mean, 14.03 regulation sigma)
+ P(OT) x the fit window's empirical OT final-margin distribution
(145 games, kernel-smoothed). Holdout log score: shipped -4.10839,
composed -4.10876. **Paired difference -0.0004 per game, standard
error 0.0008.** The composed model is better exactly where M4 says
it should be, on OT games (+0.0277 per game over 124 games), and
gives it back spread over the 2,505 regulation games (-0.0018 per
game), because the regulation sigma it must use (14.03) is wider
than the pooled final-fit sigma the shipped normal enjoys. A
variant with a normal OT component instead of the empirical one is
worse (-0.0021). Net: no gain.

**Totals** (density log score per team-game, the build report's own
metric): shipped = Normal(predicted team points, 11.78). Composed =
regulation Normal (mean shifted down by P(OT) x 11.78 expected OT
points, regulation sigma 11.58) mixed with the same regulation
Normal convolved with the fit window's empirical per-team OT points
distribution. Holdout log score: shipped -3.91184, composed
-3.91156. **Paired difference +0.0003 per team-game, standard error
0.0004.** No gain.

## Measurement notes and limits

- Regulation scores are not a shipped table. They were reconstructed
  from the DUCK-02 repaired stint table by pro-rating stint points
  at the 2,880-second boundary, the same method stage 0 used at the
  Q3 boundary (2,160s). Only 70 stints straddle the boundary.
  Tolerance: reconstructed regulation-plus-OT points match finals
  within 6.0 points worst-case (the straddling stints), and the
  implied regulation margin in OT games, which is 0 by definition,
  comes out with mean absolute value 0.88. Final margins and totals
  used for all grading are exact from the team-game table; the
  reconstruction feeds only the OT-points and regulation-sigma
  estimates, where a sub-point tolerance does not move any verdict.
- The 25 quarantined 2025-26 playoff games are inside the holdout
  grades above, matching the build report's headline slices.
- Nothing here re-opens the M16 result or the derived tip win
  probability's underconfidence (slope 1.62); those are separate,
  already-reported items.

## Bottom line for the Dec 9 NHL game-lines build

The M4 rule stays binding where it was aimed: the NHL Dixon-Coles
fit, where the decider is a large share of a low-scoring outcome
distribution. On the NBA side the same discipline was checked the
same way and the answer is measured, not assumed: fit-on-finals is
the current construction, the contamination is visible in the
sigmas (13.72 final vs 14.03 regulation), and it costs nothing
measurable at a 5% overtime rate. If the NBA OT rate or the
composition of the book changes materially, the paired test above
is the re-check to rerun.
