# Argon VERBATIM response — Game lines (Pack 2)
# Session: Nov 10, 2026, new chat in "Beezy fyi" Gemini notebook, Argon High
# Chat: https://gemini.google.com/app/1eb601584def0c99
# Extracted verbatim Nov 10, 2026 ~09:23 CT. Companion summary: argon-gamelines-directions-2026-11-10.md

Under the November 10, 2026 soft-market mandate, all standalone closing-line game-line betting across NBA, NFL, and NHL is halted immediately because none of the three engines beat closing consensus in log loss or median-book ROI. Across all evaluated sports, large model-vs-market disagreements reflect model noise and unpriced lineup information rather than edge, leaving early-market NHL opening movement, an offline NFL totals bug repair, and a mandatory pre-2027 MLB closing-line audit as the only remaining game-line workstreams.

## 1. Numbered Directions

### Direction 1: Universal Disagreement-Gate Removal and NBA Game-Line Shutdown

Ruling on NBA and Confidence Gating: NBA game lines is a clean stop with no forward test. The pre-registered evaluation confirmed a negative verdict across all 15 gated cells on 2,416 to 2,641 held-out games per market from 2024 to 2026, with the least-bad cell (total under the low-uncertainty SD gate) posting a −0.0176 log-loss gain and a 95% upper bound of +0.0006 nats that sits below the +0.001 break-even vig threshold. Resolving a +3% ROI by forward gating would require 16 to 67 NBA seasons in one of the sharpest markets in sports, directly violating the soft-market mandate. Across both NBA and NFL, the EDGE gate (top-quartile disagreement) degraded performance in every market (dropping NBA log-loss gain to −0.0668 on moneyline, −0.0955 on spread, and −0.1034 on total), proving that raw disagreement gating selects for model error. Only low rating uncertainty (the SD gate) combined with market-anchored shrinkage may survive in offline research harnesses.

Missing Numbers: None are missing; the held-out NBA and NFL gated tables provide full statistical power to execute this shutdown now.

Step 1 (NBA Lockout): Keep NBA game-line systems permanently blocked in ev/daily_card.py and clamp NBA game-line blend weights to zero across all runners.

Step 2 (Kill EDGE): Delete the EDGE and COMBO disagreement gates from mlb_core/eval/gating.py and prohibit positive scoring on raw model-vs-market divergence across all game-line cards.

Step 3 (Research Gate): Restrict future offline game-line gating strictly to the SD rating-uncertainty gate paired with market-anchored logit shrinkage.

### Direction 2: NHL Early-Market Open-to-Close CLV Logger and Calibration Gate

Ruling on NHL Opening Lines: Against closing lines across five full seasons (6,394 to 6,740 games per market), the NHL engine lost all 21 season-by-market cells with log-loss gains of −0.0284 on moneyline (z −8.6), −0.0315 on puck line (z −10.0), and −0.0178 on total (z −6.9), while blend weights sat within 1.3 standard errors of zero. However, against opening quotes the engine's directional lean predicted same-book open-to-close line movement across all three markets, earning +0.88% price CLV on moneyline (z +10.7), +0.51% on puck line (z +6.6), and +0.56% on total (z +7.8) over the blind control. Because a sub-1% gross movement cannot clear standard 4% sportsbook vig on its own—leaving historical opening ROI at −1.6% to −3.5%—an early-market product is viable only when the calibrated model lean confirms an early soft-book or zero-fee exchange outlier before morning skate line movement completes.

Missing Numbers: Compute historical 2021–2026 NHL opening-line ROI restricted to early quotes where a soft book or exchange also beat the concurrent multi-book opener by at least 2.0% EV.

Step 1 (Team Code): Patch the ARI team-code mapping gap in the NHL game replay so all ~301 historical Coyotes games price cleanly.

Step 2 (Calibration): Fit out-of-sample temperature scaling on dev seasons to reduce NHL model ECE from the 0.054–0.083 range down to the market's ~0.012 level.

Step 3 (Goalie Feed): Wire a free pre-game starting goalie confirmation check into the NHL game runner before morning projections publish.

Step 4 (Shadow Logger): Log zero-stake timestamped paper picks at least 6 hours pre-puck-drop when a book or exchange opener has >=2.5% EV over >=4 opening books and agrees with the calibrated model lean.

Step 5 (Close Capture): Record the exact target book's closing price and the de-vigged multi-book closing consensus 15 minutes before puck drop on every logged row.

### Direction 3: NFL Kalman Offense/Defense Split and Offline Totals Retest

Ruling on NFL and Totals Bias Re-Run: The NFL gated evaluation is INCONCLUSIVE (0 of 14 cells positive, max-T min p 0.991, held-out ungated log-loss gain −0.0326 to −0.0418) solely because 79 to 268 gated games cannot rule out a small edge without 50 to 280 seasons of data. Do not freeze a forward gate on NFL game lines; live NFL game-line betting is stopped. The November 10, 2026 companion re-run proves why the +2.4540 pooled totals bias remained byte-identical after PR #183: seconds_per_play is a dead field ignored by TeamRollingProfile and the Kalman filter, and the Kalman update observes game margin only with symmetric (+1, +1, −1, −1) loadings that lock every team's offensive rating equal to its defensive rating and force the predicted total to a constant 47.00 across all 1,359 games. Because the full 2021–2025 harness runs locally in 4 minutes at $0 cost, Muse must execute one offline fix-and-retest so downstream prop environment calibrators stop ingesting a hardcoded 47.00 total.

Missing Numbers: Compute 2021–2025 NFL total bias, total RMSE, paired log-loss gain, and logit blend c after decoupling offensive and defensive Kalman states.

Step 1 (State Split): Update nfl/game/kalman_ratings.py to observe home points and away points as a 2D vector so offensive and defensive ratings identify separately.

Step 2 (Wire Pace): Pass the fixed seconds_per_play field through TeamRollingProfile and wire both pace and schedule weather into NFLGameEngine.compute_means.

Step 3 (Offline Replay): Run nfl.game.market_eval and nfl.game.gated_eval on the local 2018–2025 nflverse parquet mirror (dev 2021–2023, held-out 2024–2025) and commit the report.

### Direction 4: MLB Game-Line Closing-Line Harness and Pre-2027 Quarantine

Ruling on MLB Game Lines: No closing-line evaluation exists for MLB game lines in the repository. Because full-game lines (GAME_Pro_System), first-five-innings lines (F5_Pro_System), and first-inning totals (NRFI_Pro_System) have never been scored through mlb_core/eval/market_scoring.py, running a complete historical closing-line and gated evaluation is a mandatory prerequisite before the engine prices the spring 2027 season.

Missing Numbers: Compute per-season and pooled 2022–2026 sample size, paired log-loss gain, ECE, point RMSE, blend c, median/best ROI vs control, and gated-eval p-values for all MLB game systems.

Step 1 (Quarantine): Remove MLB full-game, F5, and NRFI systems from the hardcoded 68-score validated allowlist in ev/daily_card.py until the evaluation completes.

Step 2 (Build Harness): Create mlb/game/market_eval.py and mlb/game/gated_eval.py wrapping mlb_core/eval/market_scoring.py against archived 2022–2026 BettingPros and SGO closing lines.

Step 3 (Run Audit): Execute the walk-forward replay (dev 2022–2024, held-out 2025–2026) with the post-first-pitch garble leakage check across moneyline, run line, total, F5, and NRFI.

## 2. Pre-Registered Success Tests

Direction | Metric | Sample | Threshold | Judge At
1. NBA & Gate Kill | Live card count | All daily slates | 0 NBA or EDGE plays | Nov 12, 2026
2. NHL Early Open | Same-book CLV, ROI | Early paper picks | CLV >= +1.5%, ROI > +1% | Jan 15, 2027 or n=200
3. NFL Totals Fix | Held-out LL gain, c | 2024–2025 n=541 games | LL gain > +0.001, z > 1.65 | Nov 17, 2026
4. MLB Game Audit | Held-out LL gain, ROI | 2025–2026 MLB holdout | Holm p < .05, ROI > +1% | Feb 15, 2027

Direction 1 Test: Verify on November 12, 2026 via unit tests and live dry-run logs that zero NBA game-line plays and zero EDGE-gated game-line plays can emit to the Official Card.

Direction 2 Test: Judge at n=200 settled early-window NHL paper picks or January 15, 2027; promote to live only if mean same-book price CLV is >= +1.5% (t >= 2.5) and realized ROI at logged opening prices exceeds +1.0%, otherwise kill the NHL game engine permanently.

Direction 3 Test: Judge on November 17, 2026 on the 2024–2025 held-out nflverse replay (n=541 games); keep NFL game lines frozen unless the repaired totals model achieves absolute bias < 0.50 points, blend c z-score > 1.645, and held-out SD-gated or ungated log-loss gain > +0.0010 nats with Holm p < 0.05.

Direction 4 Test: Judge on February 15, 2027 on the 2025–2026 held-out MLB seasons; re-admit an MLB game market (ML, run line, total, F5, or NRFI) for spring 2027 only if it passes the garble leakage check and posts paired closing log-loss gain >= +0.0010 nats (Holm p < 0.05), blend z > 1.645, and control-subtracted median-book ROI > +1.0%.

## 3. Explicit STOP / KILL Recommendations

NBA Game Lines (All Markets): Shut down completely and do not run a forward test because 0 of 15 gated cells beat the closing line across 2,416 to 2,641 held-out games and every cell's 95% upper bound fell below the +0.001 break-even bar.

NHL Closing-Line Game Betting: Stop all mid-day and pre-drop NHL game-line betting because the engine lost to the closing line in all 21 season-by-market cells with z-scores of −6.9 to −10.0 and blend c indistinguishable from zero.

NFL Live Game-Line Betting and Forward Gating: Stop all live or paper-staked NFL game-line plays and decline any forward gate test because the engine trails the closing line in every season (2021–2025) and powering a +3% ROI gate test requires 50 to 280 NFL seasons.

Disagreement-Magnitude Gating (EDGE and COMBO Gates): Kill the EDGE and COMBO gates across all sports because top-quartile model-vs-market disagreements performed roughly three times worse in log loss than ungated baselines in every NBA and NFL market.

## 4. Ranking of Directions by Expected Value

Direction 4 (MLB Game-Line Closing-Line Audit): Highest expected value because MLB derivatives (NRFI and F5) are the most plausible soft game-line markets in the repo, while auditing full-game lines prevents unmeasured systems from bleeding bankroll in spring 2027.

Direction 2 (NHL Early-Market Open-to-Close Filter): Second-highest expected value because the +0.51% to +0.88% open-to-close CLV signal (z 6.6 to 10.7) is the only statistically significant positive game-line phenomenon in the record, provided execution is restricted to low-vig early outliers.

Direction 1 (Universal EDGE Gate Kill and NBA Shutdown): High defensive value because permanently cutting disagreement gating and NBA game lines eliminates proven negative-EV surfaces at zero data cost.

Direction 3 (NFL Kalman Totals Repair and Offline Retest): Lowest direct game-line EV because liquid NFL totals are ultra-efficient, though the 4-minute offline fix removes a hardcoded 47.00 total bug that corrupts downstream environment features.

## 5. Unmeasurable and Mis-Measured Evidence

NFL Totals Forecast Was a Hardcoded Constant: Both historical NFL evaluations scored a degenerate totals model where symmetric margin-only Kalman loadings forced every game's expected total to exactly 47.00 while ignoring seconds_per_play; Direction 3 settles what an actual offensive/defensive split scores on 2021–2025 data.

NFL Single-Book Closing Lines Without CLV or Control: The nflverse schedule file stores a single closing quote per game from an undocumented book, making line-shopping controls and open-to-close CLV unmeasurable in the NFL backtest; settle this for any future NFL evaluation by joining multi-book BettingPros historical game-line snapshots.

NHL Historical Missing Confirmed Goalies: The 2021–2026 NHL game-line replay lacked historical starting-goalie confirmations, confounding how much of its closing-line loss came from unpriced backup goalies; Direction 2 settles this forward by logging pre-game confirmed goalie status alongside timestamped open and close prices.

NHL Opening Movement Scored Into Full Single-Book Vig: The NHL harness measured open-to-close CLV across all games unconditionally rather than conditioning on early multi-book dislocations or low-vig exchanges; computing the missing conditional opening ROI in Direction 2 settles whether the early lean clears vig when combined with line shopping.

Completely Unmeasured MLB Game Systems: MLB full-game, F5, and NRFI systems hold a hardcoded 68 score cut in code with zero closing-line log-loss, calibration, or control-adjusted ROI studies on record; Direction 4 settles this across 2022–2026 closing lines before opening day 2027.
