# MOD-CBB-PROPS-v1: first college basketball player props model (points and rebounds)

## The short version

**Points: PASS, as a blend-only shadow probability source.** On the full
priced population across the 2023-24, 2024-25, and 2025-26 walk-forward
folds, the calibrated model is well behaved (calibration error 0.0116
against a 0.030 bar, slope 0.977, bias +1.11 points against a 1.25 bar)
and blending it into the consensus improves the consensus at every weight
from 0.15 to 0.40, with the lower confidence bound above zero throughout.
It does not beat the consensus on its own, and it shows no edge against
opening prices. It earns exactly what Tier 2 pays for: a modest,
well-calibrated blend ingredient, shadow only.

**Rebounds: KILL.** This one is the frustrating shape. The model actually
outranks the consensus: its log loss beats the closing consensus by
+0.0041 overall with the lower bound at +0.0024, the slope is 1.008, and
blend uplift is the strongest in this build. But its probability level is
wrong by +2.56 points of bias, more than double the 1.25 bar, in every
fold and every line band, and the executable grade proves the bias is not
a free lunch: firing on the model's apparent edges at the open loses
2.5 percent (z = -1.95). A probability source whose level cannot be
trusted does not ship, even when its ranking is real. The kill is on the
bias prong, and the diagnosis below names what a second version has to
fix.

Neither market wires live from this build. A pass here is a shadow-grade
probability source only.

## What was built

One bottom-up count model per market, same skeleton for both:

- **Minutes first.** Expected minutes from the player's strictly prior
  games in the season, shrunk toward his prior-season per-game average
  (4-game pseudo-count). Rates are never modeled before role.
- **Rates second.** Points per minute and rebounds per minute from
  strictly prior in-season minutes, shrunk toward the player's
  prior-season rate (120-minute pseudo-count), falling back to league
  rates for players with no prior season.
- **Pace.** Both teams' trailing possessions per 40 minutes against the
  prior season's league average, averaged into one game pace factor.
- **Opponent adjustment, tested not assumed.** Model A has no opponent
  term. Model B multiplies by the opponent's trailing defensive
  points-per-possession relative to league (points) or the opponent's
  trailing rebounds-available-per-possession relative to league
  (rebounds), both from the BNK-22 team game factors, strictly prior
  games only. A paired test on identical rows picked the winner per
  market.
- **Distribution.** Negative Binomial on the expected count, dispersion
  fit on the 2021-22 and 2022-23 seasons (points r = 2.98, rebounds
  r = 4.73), plus a trailing did-not-play rate carried as zero mass.
  Every rung on the ladder is priced from this distribution, per the
  standing price-all-rungs rule.
- **Calibration.** Raw model probabilities are far off level (raw bias
  -10.7 points for points, -6.2 for rebounds), so nothing consumes them
  raw. A Platt layer on the logit is fit on all prior seasons'
  walk-forward predictions and applied to each test fold untouched.

Folds are walk-forward seasons: train and calibrate on everything before
the fold, grade on 2023-24, 2024-25, 2025-26. The 2026-27 partial season
is excluded (outcomes incomplete). Pushes on integer lines are dropped
from log-loss grading (513 points rows, 1,124 rebounds rows).

## Holes respected, not papered over

- **2022-23 rebounds is 95 games, tournament only.** It is excluded as a
  grading fold. It does sit inside the calibration pool for the 2023-24
  fold alongside 2021-22, and that fold's rebounds bias (+3.03 points)
  is the second worst of the three, so the thin tournament-only
  calibration source is part of the story, not hidden by it. The bias
  also appears in folds whose calibration pools are full seasons, so it
  is not the whole story.
- **Coverage skew.** Priced games rise from 13 percent of all games in
  2021-22 to about a third from 2023-24 on, skewed to conference and
  neutral-site games. All grades describe the priced population only.
- **Assists and threes do not exist in the historical library at all.**
  Out of scope for this build, full stop. They exist only on forward
  BestBook capture.
- **The open snapshot carries exactly one rung per player-game** (the
  main line), so the executable grade below is a main-line grade by
  construction, not a choice.

## Opponent adjustment ablation (paired, main-line close rows, calibrated)

| Market | Model A LL | Model B LL | Paired gain of winner | Lower bound | Winner |
|---|---|---|---|---|---|
| Points | 0.69167 | 0.69145 | +0.00022 | +0.00005 | B (opponent defensive efficiency) |
| Rebounds | 0.68478 | 0.68489 | +0.00011 | -0.00015 | A (no opponent term) |

Points keeps its opponent term by a small but real margin. For rebounds,
opponent rebound availability does not earn its place; the interval
covers zero and the simpler model wins on points. That is plausible on
the mechanics: a player's rebounds depend more on his own team's missed
shots and his minutes than on which opponent is allowing them.

## Tier-2 grade vs the closing consensus (folds pooled)

Primary population is all priced close rungs; main-line and
main-line-with-3+-books scopes shown because they are where the two
markets disagree with themselves.

### Points (model B)

| Scope | n | Model LL | Cons LL | Paired gain | Gain LB | ECE (bar 0.030) | Slope (bar 0.85-1.15) | Bias pp (bar 1.25) | Blend uplift LB > 0, w 0.15-0.40 |
|---|---|---|---|---|---|---|---|---|---|
| All rungs | 64,013 | 0.6904 | 0.6898 | -0.0006 | -0.0013 | 0.0116 | 0.977 | +1.11 | Yes, all w (max gain +0.0005 at 0.40) |
| Main line | 39,176 | 0.6915 | 0.6921 | +0.0006 | -0.0001 | 0.0091 | 0.797 | +0.57 | Yes, all w (max +0.0008 at 0.40) |
| Main, K>=3 | 29,859 | 0.6916 | 0.6921 | +0.0005 | -0.0002 | 0.0076 | 0.898 | +0.36 | Yes, all w (max +0.0007 at 0.40) |

Per-fold paired gains (all rungs): +0.0003, -0.0027, +0.0008. The 2024-25
fold is the weak one.

Named weakness, stated plainly: on main lines the calibrated slope is
0.797, below the 0.85 floor. The model's main-line probabilities are a
little too sharp. On the full rung population, which is the population
Tier 2 grades, the slope is 0.977 and every bar passes. The pass is
therefore for blend use across the ladder at weights 0.15 to 0.40,
shadow only, with the main-line slope flagged as the first thing a
second version must repair. Standalone use is not supported: the
standalone paired gain is slightly negative on all rungs and its
interval straddles zero on main lines.

### Rebounds (model A)

| Scope | n | Model LL | Cons LL | Paired gain | Gain LB | ECE (bar 0.030) | Slope (bar 0.85-1.15) | Bias pp (bar 1.25) | Blend uplift LB > 0, w 0.15-0.40 |
|---|---|---|---|---|---|---|---|---|---|
| All rungs | 46,292 | 0.6844 | 0.6885 | +0.0041 | +0.0024 | 0.0256 | 1.008 | +2.56 | Yes, all w (max +0.0037 at 0.40) |
| Main line | 35,548 | 0.6848 | 0.6876 | +0.0028 | +0.0012 | 0.0276 | 1.025 | +2.76 | Yes, all w (max +0.0031 at 0.40) |
| Main, K>=3 | 24,352 | 0.6857 | 0.6888 | +0.0031 | +0.0013 | 0.0331 | 0.993 | +3.31 | Yes, all w (max +0.0030 at 0.40) |

Every prong passes except the one that matters most for a probability
source: the level. Bias is +3.03, +0.69, and +3.63 points by fold, and by
line band it rises with the line: +2.33 points at lines 4.5 and below,
+2.96 at 4.5 to 6.5, +4.14 at 6.5 to 8.5, +4.25 above 8.5. One reference
point for fairness: the consensus itself carries +4.77 points of bias on
this population, because realized outcomes include did-not-play zeros
and the priced population's overs simply hit less often than the
devigged price implies. Our model halves the market's level error and
still misses the bar by a factor of two. The bar does not move for that.

## Executable grade vs the open (owner's executable-line standard)

Cost assumption, stated: a bet at the open pays the consensus open
probability plus 1 point of hold and slippage. Fire rule: calibrated
model probability minus that cost at least +0.025, open probability
inside [0.15, 0.85]. Flat stakes, main lines (the only rung the open
carries). Folds pooled.

| Market | Fires | Mean price paid | Flat-stake ROI | ROI 95% interval (date-clustered) | z | Quarter-Kelly log growth |
|---|---|---|---|---|---|---|
| Points | 2,855 | 0.448 | -1.6% | [-4.9%, +1.9%] | -0.77 | -0.0008 |
| Rebounds | 7,077 | 0.459 | -2.5% | [-5.0%, +0.1%] | -1.95 | -0.0004 |

No executable edge is demonstrated for either market. For points the
interval is wide and centered slightly negative. For rebounds the read
is sharper and worse: the model fires often (7,077 times) precisely
where its level bias inflates its probabilities, and following it at
opening prices loses money at the edge of significance. This is the
executable-line standard doing its job in both directions: it also
kills claims that only work against closing numbers.

## Low-line rebounds slice (main lines 0.5 to 4.5)

This band is 60.3 percent of the rebounds main-line population in the
test folds (21,419 of 35,548), the population an outside screen profits
from publicly. It does not rescue the market:

- Close grade: paired gain +0.0021 (lower bound +0.0001), ECE 0.0237,
  but slope 1.216 (above the 1.15 ceiling, probabilities too sharp) and
  bias +2.33 points (fails).
- Executable grade at the open: 4,539 fires, ROI -2.1 percent, interval
  [-5.1%, +1.2%], z = -1.29, quarter-Kelly log growth negative.

Whatever the outside screen is harvesting in this band, this model does
not reproduce it at opening prices, and its probabilities in the band
are not calibrated enough to ship. Low-line points are 123 main-line
rows across all three folds, too few to grade; reported as a count only,
as specified.

## Diagnosis and the named next target

The rebounds failure is a level failure, not a ranking failure, and its
shape is informative: bias grows with line height, which points at the
top of the distribution for high-line players. Candidates, in order of
suspicion: expected minutes for high-usage players are still slightly
generous late in the season (the trailing window lags role reductions
and minor injuries that never reach a DNP), and the single global
dispersion (r = 4.73) fattens the upper tail for exactly the players
whose lines sit at 6.5 and above. A second version should test
within-season level recalibration (the prior-season Platt layer
evidently does not hold level across seasons for this market) and a
minutes-dependent or player-level dispersion. Neither is attempted
here; tuning either on these folds would be grading on the test set.

For points, the model is honest but modest. Its value is as a blend
ingredient, and the blend gains, while consistent, are small (+0.0005
log loss at the best weight). The main-line slope defect (0.797) is the
named repair for a second version.

## Deliverables and state

- Code: `build_model.py` in this folder, rerunnable end to end.
- Predictions (every rung, both snapshots, raw and calibrated
  probabilities for both model variants): `outputs/preds_points.parquet`,
  `outputs/preds_rebounds.parquet`.
- Full metrics: `outputs/metrics.json`. Kill-ledger rows:
  `outputs/kill_ledger_rows.json`.
- Points: shadow-grade Tier-2 blend source at weights 0.15 to 0.40.
  Nothing wired live.
- Rebounds: killed as a probability source at v1. The fitted artifacts
  stay on disk for the v2 diagnosis; they are not to be consumed.
- Assists and threes remain unbuilt historically; their only path is
  forward BestBook capture banking priced history from now on.
