# Fundamental NBA rebounds build — Nov 29, 2026

## The answer, plainly

The fundamental layer adds nothing on Fold 2. A bottom-up rebounds model built
only from performance data (play-by-play rebound chances, conversion rates,
pace, matchup, minutes, injury redistribution) loses money against the close
when it disagrees with the opening price, and as a filter on the frozen
STACK+E rule it deletes most of STACK+E's good fires without improving the
rate on the ones it keeps. On this evidence, the rebounds edge in the
Build 1 panel is market microstructure (stale opens that STACK+E's
consensus-at-open features catch), not a fundamental mispricing that a
chances model can see. That is the result the doctrine asked us to state
plainly if it came out this way, and it did.

## Gate table (Fold 2, 2025-08-01..2026-07-31, same panel and machinery as the improvement build)

| Comparator | Bets | Game days | Fires/wk | EV-at-close | 95% CI low | Prob CLV | ROI | Gate verdict |
|---|---|---|---|---|---|---|---|---|
| (a) Control: frozen STACK+E rule (refit reproduced exactly) | 204 | 108 | 6.05 | +5.54% | +3.28% | +2.01pp (low +1.12) | +28.04% | Eligible (all layers pass) |
| Fundamental model standalone (1pp/8pp bet rule on its own probabilities) | 6,450 | 165 | 191.31 | −4.92% | −5.15% | −2.74pp (low −2.86) | −4.57% | Not eligible (layers 1–6 fail) |
| (b) Conjunction: STACK+E fire AND fundamental fire, same side | 45 | 36 | 1.33 | +4.44% | +0.06% | +1.51pp (low −0.14) | +33.16% | Not eligible (layer 4 fails on prob-CLV CI) |

Evaluation panel: 17,926 rows; the fundamental model covered 16,528 (92.2%,
the rest lack 3+ prior games of history). Full machine-readable results:
`docs/analysis/modeling_build1/fundamental_rebounds_results.json` on branch
`feat/modeling-fundamental-rebounds` (commit 6cdcac4). The STACK+E refit
reproduced the frozen improvement-build numbers to the fourth decimal
(204 bets, EV +5.5361%, prob CLV +2.0101pp), so the comparator is the real
control, not a re-implementation.

## What was built

Code: `modeling/build1/fundamental_rebounds.py` (plus
`tests/test_fundamental_rebounds.py`, 4 tests passing). No changes to the
frozen shadow runner, its rule, its cron, or serving.

1. **Rebound chances from banked hoopR play-by-play** (seasons 2022–2027,
   never previously opened by Build 1). On-floor lineups are reconstructed
   from box-score starters plus substitution events (the PBP carries no
   lineup columns). A chance is a missed field goal or a missed final free
   throw while the player is on the floor, split offensive/defensive.
   Validation: PBP-derived player rebounds match box-score rebounds on
   99.3% of 130,613 player-games; ~98–101 chance events per game across all
   six seasons; 1.3% of chance events occurred while a reconstructed lineup
   was not exactly five (period-start rotations), which is inside the noise
   the trailing windows average over. Two data traps found and handled:
   `points_attempted` is NaN on field-goal rows in the 2022–2024 files, and
   ~2% of games have partial PBP (dropped by a ≥60-chances-per-game quality
   gate).
2. **Chance share and competition**: each player's share of team chance
   exposure and frontcourt teammates' combined share, trailing 20 games.
   Redistribution when teammates are out extends Build 1's
   minutes-weighted `team_missing_min_l10` to a chance-weighted conversion
   uplift, 1/(1 − missing share). Two guards were needed and are documented
   in code: the minutes-weighted input sums stale L10 averages (observed
   values up to 317 minutes, impossible for one game) and long-term absences
   are already reflected in trailing conversion, so the share is capped at
   0.15 and the uplift half-shrunk.
3. **Pace and matchup block**: projected game pace (both teams' trailing
   possessions per 48 from banked team box scores), opponent missed-shot
   volume per possession, opponent offensive-rebound rate, and the player
   offensive-rebound rate the opponent concedes (like-for-like player
   rebounds per chance; an early version using 1 − defensive-rebound rate
   mixed in team rebounds and biased the mean up by ~1.4 rebounds — caught
   by decomposition against actuals and fixed).
4. **Minutes projection**: trailing starts + L5/L10/L20 minutes blend, with
   a haircut when the player's own as-of injury status is Questionable or
   worse. The audit's `NBA/minutes_restriction/` source is NOT sound as a
   per-player feed: the GCS prefix holds only the MIN-01 spike's
   `arm_s_index/` model artifacts, so no restriction flag was used. Flagged
   here rather than forced in.
5. **Outcome model**: projected chances × shrunk conversion → projected
   mean rebounds → negative-binomial distribution → P(over the line).
   League priors, the empirical-Bayes shrinkage constant (K = 100 chances),
   and the dispersion (r = 13) were all fit on the training window only
   (≤ 2025-07-31). Market odds are never a feature and never an offset;
   they enter only as the grading benchmark through Build 1's bet-rule CLV
   machinery, exactly as specified. All features are as-of the open quote
   (history games count only when tip + 3h ≤ open timestamp), and the
   frozen control's own as-of assertions ran inside the refit.

## Model quality, separate from betting

As a pure outcome model the build is respectable but not better than the
line: projected mean is unbiased after the fixes (projected chances ×
trailing conversion = 5.01 vs 5.04 actual on Fold 2), mean absolute error
2.10 rebounds, correlation with actuals 0.58 vs the market line's 0.63.
Its probabilities are overconfident (outcome calibration slope 0.26): the
trailing per-player estimates are more spread out than true player means,
and the train-fit shrinkage barely moved that (unshrunk ablation:
6,344 fires, EV −4.91%, prob CLV −2.75pp — the same verdict). The negative
betting result is therefore not an artifact of one calibration choice: when
this model disagrees with the open by 1pp or more, the close moves against
it by 2.74pp on average, with a tight confidence interval (z = −45). The
market knows things the chances model does not (lineup news, role changes,
matchup plans), and it prices them before the close.

## What this means

- The Dec 12 STACK+E shadow read is untouched and remains the family's
  live question. Nothing in this build changes it.
- The conjunction is not a promotion candidate: it kept 45 of STACK+E's
  204 fires, at a lower EV point estimate (+4.44% vs +5.54%) and a prob-CLV
  interval that includes zero. A filter that mostly removes profitable
  fires is not evidence of signal.
- Under the doctrine this is not a kill of the family: the kill bar is
  evidence against a fundamentally built model, and this model IS the
  fundamental build for rebounds — its standalone failure is that evidence
  for the standalone route, and it says the surviving rebounds edge is the
  stale-open microstructure STACK+E already captures. Any future
  fundamental attempt at this family needs information the market prices
  that this build lacked (starting lineups, late injury status identities),
  not more chances math.
- The chances machinery itself (per-player on-floor chance exposure from
  PBP, validated at 99.3%) is banked in the build cache and reusable for
  any future NBA volume family (points/assists exposure work) without
  rebuilding it.
