# MOD-NHL-SOG-v4 build report

Verdict up top: this iteration is killed, and v2 stays the model of record. We tested the role-drift diagnosis from the v3 report three different ways: pricing the drift directly in the correction stage, letting low-minute players adapt to their recent games faster, and loosening the prior's pull on players whose ice time is rising. None of them moved the defect. Overall bias sits at -1.80 percentage points against a 1.25 point bar in the fullest configuration (v2: -1.78), the headline 1.5-shot bucket is -2.63 points (v2: -2.57), and every diagnosed cell (low power-play share, low projections, defensemen at the 1.5 line, late-season months) reads the same before and after. Two of the three mechanisms are measurably, if trivially, worse than v2 on identical rows. MOD-NHL-SOG-v2 remains the model of record, unchanged: partial pass, board-only, blend weight 0.20 to 0.25.

The value of the build is a clean negative. The v3 diagnosis had a measured shape and a plausible mechanism, and the mechanism now has three controlled tests against it, all null. Whatever makes the model under-predict shots for low-role players as the season runs is not visible in trailing box-score rates at any window shape we tried, including when the correction stage is handed the drift signal directly. Section 5 states what that leaves unexplained and what kind of data could separate the remaining explanations.

## 1. Design and pre-registered ablation order

Base: v2's architecture, population, and discipline, untouched. Stage 1 structural mean (expected ice time times shrunk trailing attempt rate times on-net share times opponent suppression), stage 2 Poisson ratio correction on eight features, NegBin probabilities, priors and shrinkage constants fit on 2023-24 only, same outside set (BettingPros consensus lines, 2025-26, n = 15,515, identical row definition), same count folds, same blend grid and bootstrap seed.

The change family is recency adaptation, aimed at v3's diagnosis: bias concentrates in the lowest power-play-share third of rows, in below-median projections, in defensemen at line 1.5, and grows within the season, consistent with within-season role drift for low-minute players that trailing 20-game windows lag. Pre-registered ladder, in order, each step graded paired against the preceding one and against v2:

- A0: v2 exactly, as control. Gate: A0 must reproduce v2's published outside grades before any ablation is read.
- A1: A0 plus two role-trend features in stage 2: toi_trend (halflife-6 trailing TOI mean over halflife-20 trailing TOI mean, minus 1, clipped to [-0.6, 1.0]) and att_trend (halflife-8 shrunk attempt rate over halflife-20 shrunk attempt rate, minus 1, clipped to [-0.75, 2.0]). Both are strictly-prior-game aggregates. This tests whether the correction can price drift explicitly.
- A2: A1 plus a minutes-scaled rate window in stage 1: attempt and on-net rates become a blend of the halflife-8 and halflife-20 shrunk rates, with weight on the fast window equal to clip(1 - expected TOI / position-prior TOI, 0, 1). A player at half his position's typical minutes gets a half-fast window; a full-minute player keeps v2's window exactly. This tests faster adaptation for low-minute players.
- A3: A2 plus trend-scaled shrinkage: the prior mass on attempt rate and on-net share (K_ATT = 5.0 prior hours, K_ONNET = 150 prior attempts) is scaled by (1 - 0.5 * clip(toi_trend, 0, 1)), so a player with strongly rising ice time gets up to half the prior pull. This tests whether the prior is what holds rising players down.

Selection rule, registered before results: ship the earliest configuration that passes every Tier-2 bar v2 faced (pooled |bias| at most 1.25pp, line-1.5 bucket |bias| at most 1.25pp, ECE under 0.030, slope in [0.85, 1.15], count-fold kappa in [0.90, 1.10], blend uplift lower bound above zero at some weight in [0.15, 0.25]) and is not significantly worse than v2 on paired log loss. If none passes, kill, v2 stands, and the report names what the diagnosis leaves unexplained.

Data rules: identical banks to v2 and v3. The v3 strength-TOI bank is used only for the trailing power-play-share diagnosis slice, never as a model input, so no strength definition enters the fit at all. Shot type is never a feature; the era finding from v2 and v3 (tip-in share rising 8.64% to 9.87% across the bank) stands as verified there and cannot contaminate this fit for the same reason it could not contaminate theirs.

## 2. Control check (A0 against v2's published grades)

A0 reproduces v2 to every published digit: log loss 0.6831, ECE 0.0197, slope 0.895, bias -1.78pp, line-1.5 bucket -2.57pp, count folds 1.5440 and 1.5327 with kappa 1.023 and 1.031, blend gains +0.00028 / +0.00033 / +0.00036 at weights 0.15 / 0.20 / 0.25 with lower bounds +0.00006 / +0.00006 / +0.000001, paired log loss against consensus -0.00165. The leak assertion passes on the 200-row sample. The ladder below is therefore read against a verified control. (One definitional note: this build's stage-1-only read, NegBin probabilities off the raw structural mean with the outside window's dispersion, grades bias -5.47pp. The v2 report's stage-1 headline of -7.0pp used a different stage-1 dispersion read. The corrected pipeline, which is what the ledger compares, matches exactly.)

## 3. Ablation results (outside set, n = 15,515)

| config | log loss | ECE | slope | bias | line-1.5 bias | paired vs v2 (gain) | day-clustered 95% CI |
|---|---|---|---|---|---|---|---|
| A0 (v2) | 0.6831 | 0.0197 | 0.895 | -1.78 pp | -2.57 pp | 0.00000 | n/a |
| A1 (+ trend features) | 0.6832 | 0.0202 | 0.894 | -1.81 pp | -2.61 pp | -0.00007 +/- 0.00004 | [-0.00015, -0.00000] |
| A2 (+ minutes-scaled window) | 0.6832 | 0.0201 | 0.890 | -1.80 pp | -2.63 pp | -0.00010 +/- 0.00003 | [-0.00017, -0.00004] |
| A3 (+ trend-scaled shrinkage) | 0.6832 | 0.0207 | 0.890 | -1.80 pp | -2.63 pp | -0.00009 +/- 0.00004 | [-0.00017, -0.00002] |

Consensus reference: log loss 0.6815, ECE 0.0075, slope 1.095, bias +0.14pp. Every configuration trails consensus head-on, like v2 (A3 paired against consensus: -0.00174 +/- 0.00074).

Reading the ladder step by step:

- A1: the correction stage barely uses the drift signal it was handed. The fitted standardized coefficients on toi_trend and att_trend in the outside-window correction are +0.003 and +0.007, effectively zero next to the load-bearing terms. Given direct access to each player's recent-versus-trailing ice time and attempt-rate deltas, the fit finds nothing to price. Bias worsens by 0.03pp.
- A2: faster windows for low-minute players make the priced rows slightly worse, not better (paired -0.00010 with the day-clustered interval entirely below zero). The extra recency is noise on this population, not lagged signal.
- A3: loosening the prior on rising players changes almost nothing (bias identical to A2 to two decimals), because by the time a player is on the lined population his accumulated minutes already dominate the prior. The prior was not the binding constraint.

Blend uplift against consensus survives in all three (lower bounds above zero at weights 0.15 and 0.20: +0.00005 and +0.00004 in A3; the 0.25 bound slips just below zero, as it nearly did for v2). ECE and slope pass everywhere. The count folds are untouched (log scores 1.544 and 1.533, kappa 1.022 to 1.031 in every configuration), so the mechanisms neither help nor harm raw shot-count prediction. The failure is specific and singular: the bias bar, pooled and in the headline bucket, in every configuration.

## 4. Diagnosis slices: the defect did not move

Bias in percentage points, A0 (v2) against A3 (fullest mechanism). The power-play-share slice uses trailing actual PP share of ice time from the v3 strength bank (92.4% of box rows covered); v3's published slice used expected PP share from its own stage 1, so levels differ slightly from the v3 report while the shape is the same.

| slice | A0 | A3 |
|---|---|---|
| Lowest PP-share third | -3.29 | -3.29 |
| Middle PP-share third | -1.05 | -1.06 |
| Highest PP-share third | -1.01 | -1.03 |
| Below-median projection | -2.91 | -2.97 |
| Above-median projection | -0.65 | -0.62 |
| Defensemen at line 1.5 (n = 2,328) | -3.04 | -3.07 |
| Forwards at line 1.5 (n = 5,983) | -2.39 | -2.46 |
| October | -0.52 | -0.54 |
| November | -1.08 | -1.07 |
| December | -1.58 | -1.57 |
| January | -2.38 | -2.38 |
| February | -3.08 | -3.10 |
| March | -1.91 | -1.96 |
| April | -2.34 | -2.38 |

No cell improves by more than rounding. The within-season growth, the low-role concentration, and the defensemen-at-1.5 concentration are all exactly where v3 left them.

## 5. What the diagnosis leaves unexplained

The bias is real, stable across three model generations, and now has four controlled nulls against it: situation splits (v3), explicit drift pricing, faster adaptation windows, and prior loosening (this build). Three candidate explanations remain, and the data in this build cannot separate them:

1. Selection in the lined population. Books post lines on players whose roles are already expanding, and the expansion is partly visible to the market before it shows in box-score trails. Under this explanation the under-prediction is a property of which players get lined, not of any trailing estimator, and no window shape fixes it.
2. Role changes driven by information outside the box trail: teammate injuries, line-combination changes, coaching decisions announced before the game. Trailing aggregates of a player's own games cannot see a role change caused by someone else's absence until the games have been played.
3. A level effect on low-mean rows in the correction or the NegBin step that correlates with the diagnosed slices without being caused by drift. The slices overlap heavily (low PP share, low projection, and the 1.5 line are largely the same rows), so a single low-mean distortion would present exactly this shape.

Separating these needs pregame information, not another trailing window: timestamped lineup and line-combination data joined to the lined population, graded on whether the bias concentrates in rows whose role changed on information available before the game. The goalie and lineup archive banked this month (BNK-23) is that kind of source but covers only the current season forward, so the test is a forward test, not a backtest. This report authorizes no v5; it records that the trailing-window family of fixes is exhausted on this evidence.

## 6. Tier-2 verdict (fullest configuration, A3; A1 and A2 fail the same prongs)

| prong | bar | A3 | verdict |
|---|---|---|---|
| ECE | < 0.030 | 0.0207 | pass |
| Calibration slope | [0.85, 1.15] | 0.890 | pass |
| Dispersion kappa (count folds) | [0.90, 1.10] | 1.022 / 1.030 | pass |
| Blend uplift LB > 0 at some w in [0.15, 0.25] | required | +0.00006 at w 0.15, +0.00004 at w 0.20 | pass |
| Bias, pooled | within 1.25 pp | -1.80 pp | FAIL (headline) |
| Bias, line-1.5 bucket | within 1.25 pp | -2.63 pp | FAIL (headline) |
| Not significantly worse than v2 paired | required to ship | -0.00009 +/- 0.00004, CI below zero | FAIL |

KILL. MOD-NHL-SOG-v2 remains the model of record at its partial pass, board-only at weight 0.20 to 0.25. Nothing is served from v4. Kalshi lists no shots-on-goal series, so this family is board-only evidence either way: it informs, it never trades.

## Files

- nhl-sog-v4/sog_v4_build.py: the build (v2 pipeline plus the three ablated mechanisms).
- nhl-sog-v4/outputs/sog_metrics.json: full metrics for all four configurations, including correction coefficients, blend grids, paired tests, and slices.
- nhl-sog-v4/outputs/sog_outside_graded_A0.parquet through sog_outside_graded_A3.parquet: graded outside rows per configuration.
- nhl-sog-v4/outputs/kill_ledger_row.json: the ledger row for this build.
