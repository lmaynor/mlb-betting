# Argon VERBATIM response — Data sources and methods (Pack 3)
# Session: Nov 10, 2026, new chat in "Beezy fyi" Gemini notebook, Argon High
# Chat: https://gemini.google.com/app/53922527f2ba2974
# Extracted verbatim Nov 10, 2026 ~09:23 CT. Companion summary: argon-data-methods-directions-2026-11-10.md

The binding constraint on beezy.fyi's model profitability is first the markets chosen (game lines and primary scoring props are vig-absorbed), and inside soft prop markets, methods and data co-bind equally. Models carry real orthogonal information (c > 0.08) on NHL saves, NHL skaters, NBA rebounds/threes, and NFL rushing yards, but static uncalibrated methods and missing closing-line and availability data turn that signal into negative or regime-unstable ROI.

## Ruling on Current Paid and Free Data Sources

Source | Monthly Cost | Ruling | Audit Justification
ParlayAPI | $5 base (100k unverified) | Keep and Reallocate | Primary live odds spine; shift surplus credits to closing snapshots.
The Odds API | $0 free ($30 bench) | Keep at $0 Free | Do not pay $30; use 500 free credits for Pinnacle close checks.
SportsGameOdds | $0 Amateur tier | Keep at $0 | Sole source for MLB inning derivatives (856 of 2,500 objects used).
RotoWire NHL | $0 (verbal agreement) | Keep and Harden | Vital confirmed-goalie feed; get written consent and add ESPN backup.
BestBook | $0 cookie SSE | Conditional Keep | Supplies Pinnacle and pre-drop price history under owner ToS risk.
BettingPros / Kalshi / Novig | $0 public reads | Keep at $0 | Essential prop history, sharp no-vig reference, and 0%-fee shadow book.
League & Open Feeds | $0 public APIs | Keep Core / Drop Dead | Keep NHL, hoopR, nflverse, MLB, Open-Meteo; drop dormant nbadb.

ParlayAPI Credit Reallocation: NBA and NHL accumulators are capped at 34,400 credits each but pace near 20,000, while early NHL saves polls burn credits on empty pre-confirmation slates and 1,200 credits go to EPL/UCL game lines. Reallocate surplus and early-day saves credits to late pre-drop closing snapshots after verifying the 100,000-credit plan's actual dollar invoice.

## Free Additions Ranked by Unblocked Value:

F2 (Prop Closing-Line Series Banking): Pairs last pre-start ParlayAPI snapshots, BettingPros grace-window closes, and BestBook price history to unblock true prop CLV.

F1 (NHL Shift-Chart and TOI Backfill): Completes the 9,400-request backfill on nhl/data/toi_splits.py to unblock true EV/PP/SH TOI and on-ice shot pace for saves.

F7 (ESPN NHL/NFL Availability) + NBA Injury PDFs: Adds a second independent scratch/starter feed for NHL saves and live pre-tip NBA injury PDF parsing.

F6 (Kalshi Candlestick History for NHL/NBA): Banks independent no-vig closing mid-prices for thin prop markets.

F8 (nflverse ff_opportunity Activation): Unblocks expected yards and TDs from actual opportunities for NFL hierarchical prop features.

F3, F4, F5 (PropLine Soak, OddsPapi & Odds API Spot-Checks): Unblocks zero-dollar coverage audits and Pinnacle closing spot-checks.

F9 (hoopR PBP Nightly Backfill): Prevents 2026–27 NBA shot-chart and assisted-make context from going stale.

F10, F11, F12 (Soccer Fixtures, StatsBomb, Understat Players): Keep parked in offline research only; do not scrape FBref due to ML and ToS prohibitions.

## 1. Numbered Directions (In Execution Order)

### Direction 1: Prop Closing-Line Series Banker and ParlayAPI Credit Reallocation (Data F2, F5, F6)

Surface: Multi-sport odds accumulators, BestBook client (mlb_core/odds/bestbook.py), Kalshi client (mlb_core/odds/kalshi.py), and paper-tracking settlement jobs.

Step 1 (Invoice Audit): Check the ParlayAPI billing portal and record the verified monthly dollar cost of the 100,000-credit plan in nba/config.py and docs/DATA_LICENSES.md.

Step 2 (Credit Shift): Gate ParlayAPI NHL player_total_saves pulls to start only after RotoWire or ESPN logs a confirmed goalie (or after 12:00 PM ET), and reallocate 10,000 monthly credits from NBA/NHL daytime sweeps to a T−15 minute pre-start closing snapshot job.

Step 3 (Paired Close Series): At T−15 minutes before each game, bank the ParlayAPI snapshot, the BettingPros 10-minute grace-window snapshot, BestBook /prices pregame history, and Kalshi candlestick mids (F6) into a unified closing-line table.

Step 4 (Price-Ratio CLV): Compute and persist price-ratio CLV (entry decimal odds divided by closing de-vigged consensus decimal odds minus 1) on every settled prop and game row.

Step 5 (Pinnacle Spot-Checker): Configure The Odds API free tier (500 credits/month, F5) to pull weekly EU-region Pinnacle closing snapshots on flagged official slates.

### Direction 2: NHL Saves Workload Backfill, Dual-Source Starter Gate, and Rolling Regime Centering (Data F1, F7 + Methods)

Surface: NHL TOI ingest (nhl/data/toi_splits.py), goalie availability (nhl/data/rotowire_lineups.py), trained saves scorer (nhl/props/), and daily card gate (ev/model_picks.py).

Missing Numbers to Compute: On the 7,350 walk-forward saves rows (2022–2026), compute median-book ROI5, the no-model best-price line-shopping control ROI5, and the rolling 28-day mean log-odds residual between de-vigged median market and raw model probabilities.

Step 1 (Shift Backfill): Run the full ~9,400-request NHL shift-chart and TOI backfill (F1) at 1.0-second pacing with a single-job lock (honoring HTTP 429 Retry-After), and schedule a nightly job to feed real EV/PP/SH TOI and opponent on-ice shot pace into the saves workload features.

Step 2 (Starter Corroboration): Build a free ESPN site API NHL availability fetcher (F7) using the NBA module's fail-closed pattern; block any saves play unless RotoWire lists the goalie as Confirmed AND ESPN does not list the goalie as scratched or backup.

Step 3 (Rolling Intercept Centering): To fix the 91% Under bias across scoring regimes, subtract the trailing 28-day mean log-odds residual (raw model log-odds minus de-vigged median market log-odds across all priced saves rows) from each saves prediction prior to logit blending.

Step 4 (Regime Circuit-Breaker): Suppress official saves plays whenever the trailing 21-day realized market over-rate on saves deviates from the trailing 21-day mean de-vigged market probability by more than 4.0 percentage points.

### Direction 3: Exponential Decay Blending, Live Constants Sync, and NBA Injury/PBP Banking (Data F9 + Methods)

Surface: Production Dockerfile, NBA injury parser (nba/data/nba_injury_report.py), hoopR mirror (nba/data/hoopr.py), prop scorer (ev/daily_projections.py), and signal allowlist (ev/model_picks.py).

Missing Numbers to Compute: Fit walk-forward logit-blend weights c on the 362,777 NBA prop rows using an exponential time-decay kernel (half-life = 180 board days) and score median-book ROI on 2024 and 2025 held-out seasons using archived T−60 minute NBA injury PDFs.

Step 1 (Decay-Weighted Blend): Replace pooled multi-season equal-weight logit-blend fits in ev/daily_projections.py with the 180-day exponentially weighted walk-forward fits, and overwrite the overstated BLEND_C_BY_SPORT_STAT["nba"] constants (.25/.18/.18/.12/.10) with the current no-absence decayed weights.

Step 2 (Kill NBA Assists): Remove assists from the NBA official allowlist immediately (walk-forward c decayed to +0.07 in 2025 below the 0.08 bar; median blend ROI is −1.8%; live forward audit ROI is −18.8% on 133 bets).

Step 3 (Live Injury PDFs & hoopR PBP): Add poppler-utils to the production Docker image so nba/data/nba_injury_report.py banks 15-minute pre-game official NBA injury PDFs on Cloud Run, and add a nightly job to backfill the hoopR pbp dataset (F9) for 2026–27 shot-location features.

Step 4 (Cleanup): Delete the dormant nba/data/nbadb_inactives.py module and stop reading SportsBlaze for 2026–27 NBA box scores in favor of the hoopR mirror.

### Direction 4: Winner's-Curse Concave Edge Shrinkage and Pre-Blend Calibration (Methods)

Surface: Cross-sport evaluation gating (mlb_core/eval/gating.py), prop blend scorer (ev/daily_projections.py), and Official Card gate (ev/daily_card.py).

Missing Numbers to Compute: Compute out-of-sample temperature-scaled ECE and decile reliability curves across held-out 2024–2025 NBA, NFL, and NHL game lines and props.

Step 1 (Kill Disagreement Gates): Remove the EDGE and COMBO disagreement gates from mlb_core/eval/gating.py and prohibit model_edge-only scoring across all surfaces, as top-quartile model-vs-market gaps are proven winner's-curse errors.

Step 2 (Pre-Blend Calibration): Fit out-of-sample isotonic or temperature scaling on raw model probabilities before computing logit blends so model ECE is ≤ 0.015 and modal-line Over bias is within ±0.005 of realized rates.

Step 3 (Concave Edge Damping): Replace linear edge ranking with a concave shrinkage filter above 8% raw divergence (edge_shrunk = edge_blend ⋅ exp(−max(0, |gap_raw| − 0.08) / 0.04)) and hard-cap Official Card eligibility at 3.5% to 10.0% EV with ≥ 4 books and sharp agreement.

### Direction 5: NFL Hierarchical Vs-Market Audit and ff_opportunity Integration (Data F8 + Methods)

Surface: NFL data config (nfl/config.py), hierarchical prop engine (nfl/props/), ESPN NFL inactives (F7), and allowlist (ev/model_picks.py).

Missing Numbers to Compute: Diagnose why the Oct 15 BettingPros study dropped 80–100% of 2022–2025 rows, then compute paired log-loss gain vs de-vigged market consensus, logit blend c (and t-stat), and median-book ROI for hierarchical rec_yds, pass_tds, and rush_yds across the repaired 2022–2025 BettingPros dataset.

Step 1 (Market Benchmark Gate): Score the hierarchical engine directly against de-vigged BettingPros lines (rather than against the losing legacy baseline) and drop rec_yds or pass_tds from NFL_HIER_SIGNAL if vs-market blend c < 0.12 or t < 2.0.

Step 2 (Turn on ff_opportunity): Enable the registered free ffverse ff_opportunity dataset (F8) in nfl/config.py, verify its column schema, and test expected yards and expected TDs from actual opportunities as features in the hierarchical engine.

Step 3 (NFL Inactives & Legacy Removal): Add free ESPN site API pre-game NFL inactives (F7) to suppress plays on scratched players, and retire the NFL legacy prop engine (empirical_ewm_v2).

### Direction 6: NFL Game-Line Kalman Offense/Defense Split and Pace Wiring (Appendix B Methods — Offline Only)

Surface: NFL game engine (nfl/game/kalman_ratings.py, nfl/game/pbp_features.py, nfl/game/model.py) in offline research mode.

Missing Numbers to Compute: Re-run nfl.game.market_eval on 2021–2025 after refactoring the Kalman observation to compute post-fix total bias, total RMSE, and held-out 2024–2025 log-loss gain.

Step 1 (2D Kalman Observation): Replace the single margin-only observation row (+1, +1, −1, −1)—which forces every team's offensive rating to equal its defensive rating and freezes expected totals at 47.00 across all 1,359 games—with a 2D observation vector of home points and away points.

Step 2 (Wire Dead Pace Field): Connect the fixed seconds_per_play metric from pbp_features.py into TeamRollingProfile, the Kalman theta[4] pace state, and NFLGameEngine.compute_means, and pass schedule/weather frames into compute_matchup_pbp_features during replay.

### Direction 7: MLB Validated-Systems Quarantine and Historical Closing-Line Audit (Methods)

Surface: Daily card gate (ev/daily_card.py) and sport-agnostic market evaluation harness (mlb_core/eval/market_scoring.py).

Missing Numbers to Compute: For each of the 9 systems in VALIDATED_MLB_SYSTEMS (HR, NRFI, K, F5, GAME, BATTER_HITS, BATTER_TB, SB, OUTS) and MLB game lines, compute sample size n, paired log-loss gain vs closing consensus, blend c (t-stat), median-book ROI, and no-model shopping control ROI across 2024–2026.

Step 1 (Code Quarantine): Empty VALIDATED_MLB_SYSTEMS in ev/daily_card.py now so no unproven MLB system can auto-qualify at the 68 score cut when spring 2027 schedules post.

Step 2 (Closing-Line Backtest): Run mlb_core/eval/market_scoring.py and the pre-registered gated-eval protocol (with post-first-pitch garble leakage checks) across all 9 MLB systems using the banked odds_history Parquet store and BettingPros/SGO archives.

### Direction 8: PropLine and OddsPapi Zero-Dollar Soak Test (Data F3, F4)

Surface: Standalone evaluation scripts using the declared Beezy Research (beezy.fyi; research@beezy.fyi) User-Agent.

Step 1 (7-Day Soak): Pull PropLine's free tier (1,000 req/day, F3) alongside ParlayAPI for 7 days on NHL saves and NBA/NFL props to measure book coverage, exchange completeness, and line-move latency.

Step 2 (Sharp Audit): Use OddsPapi's free tier (250 req/month, F4) to spot-check Pinnacle closing odds on 50 flagged soft-book prop plays per month and audit ParlayAPI timestamps for stale quotes.

## 2. Pre-Registered Success Tests

Direction | Metric | Sample | Pass Threshold | Decision Point
1. Prop CLV Banker | Paired close coverage | All tracked props | >= 92% rows with valid CLV | Nov 24, 2026 (14-day run)
2. NHL Saves | Log-loss gain, CLV, ROI | n=400 paper / n=30 official | LL gain >= +0.0020, CLV >= +1.5% | Dec 28, 2026 or n=400
3. NBA Decay Blend | Median ROI, mean CLV | Held-out 2025 + n=75 live | CLV >= +1.5% (t >= 2.0), ROI > +1% | Dec 21, 2026 or n=75
4. Calibration & Shrink | Model ECE, top-bin ROI | 2024–2025 holdout + live | ECE <= 0.015, monotonic bin CLV | Nov 20, 2026
5. NFL Hierarchical | Vs-market c, LL gain, CLV | Repaired history + n=100 paper | c >= 0.12 (t >= 2.0), CLV >= +1.0% | Nov 18, 2026 then Dec 22
6. NFL Kalman Totals | Total bias, held-out LL gain | 2024–2025 n=541 games | Bias < 0.50 pts, LL gain > +0.001 | Nov 17, 2026
7. MLB Systems Audit | Closing LL gain, median ROI | 2024–2026 MLB (n >= 500/sys) | LL gain >= +0.0015, ROI > +2.0% | Feb 1, 2027
8. PropLine / OddsPapi | Uptime, coverage parity | 7-day soak (n >= 5,000 props) | >= 99% uptime, >= 100% book parity | Nov 25, 2026

Direction 1 Test: Judge on November 24, 2026 across 14 days of live boards; pass requires ≥ 92% of settled NBA, NHL, and NFL prop rows to carry paired pre-start and T−15 minute closing consensus probabilities with zero ParlayAPI credit-cap overruns.

Direction 2 Test: Judge at n=400 settled live NHL saves paper rows (or December 28, 2026); promote saves to a validated edge only if paired closing log-loss gain is ≥ +0.0020 nats, Under bet share is between 35% and 65%, and across n ≥ 30 official plays mean price CLV is ≥ +1.5% (t ≥ 2.0) with median-book ROI > 0.0%.

Direction 3 Test: Judge the offline 180-day decay fit on November 16, 2026 (requiring positive median-book ROI on the 2024–2025 injury-banked holdout) and judge live NBA rebounds/threes at n=75 settled official plays (or December 21, 2026), requiring mean price CLV ≥ +1.5% (t ≥ 2.0) and ROI > +1.0%.

Direction 4 Test: Judge on November 20, 2026 on the held-out 2024–2025 replay; pass requires post-calibration ECE ≤ 0.015 on every active surface and strictly non-negative mean CLV in the 6–10% shrunk edge bucket.

Direction 5 Test: Judge step 1 on November 18, 2026 on the repaired 2022–2025 BettingPros dataset (kill any NFL stat with vs-market c < 0.12 or t < 2.0, and retain ff_opportunity features only if paired holdout log-score improves by z ≥ 1.96); judge surviving stats live on December 22, 2026 (n=100 paper, n=25 official), requiring mean CLV ≥ +1.0% and ROI > 0.0%.

Direction 6 Test: Judge on November 17, 2026 on the 2024–2025 held-out nflverse replay (n=541 games); keep NFL game lines permanently disabled unless pooled total bias is within ±0.50 points and at least one pre-registered gate cell achieves log-loss gain > +0.0010 nats with Holm p < 0.05 and blend z > 1.645.

Direction 7 Test: Judge on February 1, 2027 across 2024–2026 closing lines (n ≥ 500 settled rows per system); re-admit an MLB system for spring 2027 only if it passes the garble leakage check, achieves paired closing log-loss gain ≥ +0.0015 nats, blend c ≥ 0.15 (t ≥ 2.5), and control-adjusted median-book ROI > +2.0%.

Direction 8 Test: Judge on November 25, 2026 after a 7-day soak; advance PropLine to failover integration only if it achieves ≥ 99.0% request success, matches or beats ParlayAPI book count on NHL saves, and shows zero cloned/stale book timestamps against OddsPapi Pinnacle checks.

## 3. Explicit STOP / KILL Recommendations

NBA, NHL, and NFL Live Game-Line Betting: Shut down all live and paper-staked game-line picks across NBA (0 of 15 gated cells positive; best 95% upper bound +0.0006 < +0.001 break-even), NHL (loses all 21 season-by-market cells, z from −6.9 to −10.0, c ≈ 0), and NFL (ungated log-loss gain −0.033 to −0.042; 50–280 seasons required to power a +3% ROI gate test).

NHL Board Engine (empirical_ewm_v2): Kill completely across all NHL stats. Skater blend c is +0.03 to +0.06 (below the 0.08 admission bar), forward SOG went 1–10 (−77.4% ROI), forward assists went 0–2 (−4.73% CLV), and trained models replace it on saves.

NHL Trained Skater Props on the Official Card (Goals, Assists, Points): Remove goals, assists, and points from NHL_TRAINED_SIGNAL for official plays. Despite real blend information (c of +0.37, +0.34, and +0.175), sportsbook vig absorbs it completely (walk-forward best-price ROI5 is −0.2%, −0.3%, and −1.5%, and all three lost to the market in log loss during the Nov 2–8 live paper week).

NBA Points, PRA, and Assists Props: Keep points (c = +0.02, engine ROI −5.3%) and PRA (c = +0.02, engine ROI −5.2%, forward ROI −26.5%) permanently excluded, and kill assists from the allowlist (c decayed to +0.07 in 2025, median blend ROI −1.8%, forward ROI −18.8%).

NFL Legacy Prop Engine (empirical_ewm_v2): Decommission completely. Model Brier is worse than the market on all four tested stats (0.2508–0.2637 vs 0.2459–0.2502) and c is indistinguishable from zero after multiplicity.

Raw Model-Disagreement Gating (EDGE/COMBO Gates and Model-Edge-Only Scoring): Kill across all sports. Top-quartile disagreements on NBA and NFL game lines lose 3x worse in log loss than ungated rows, and scoring props on model_edge alone loses −5.7% to −27.2% across every cut.

Dormant and Commercial-Barred Data Workstreams: Delete nba/data/nbadb_inactives.py (never ran on real data), drop SportsBlaze for NHL (404 on boxscores) and 2026–27 NBA, and ban ingestion of MoneyPuck, Natural Stat Trick, Evolving Hockey, Stathead, and FBref scrapers due to explicit commercial/ML terms violations.

## 4. Ranking of Directions by Expected Value

Direction 2 (NHL Saves Workload Backfill, Starter Gate & Regime Centering): Highest expected value because NHL trained saves is the only surface with both massive cross-sectional signal (c = +0.75, t = 7.3) and a live forward log-loss win (0.6770 vs 0.6933), and fixing its 91% Under intercept drift and single-source starter risk directly unlocks repeatable soft-market profit.

Direction 1 (Prop Closing-Line Series Banker & Credit Reallocation): Second-highest expected value because banking paired T−15 minute closing consensus lines at $0 new spend resolves the single measurement gap blocking promotion or termination across every prop surface.

Direction 4 (Winner's-Curse Concave Shrinkage & Pre-Blend Calibration): High immediate defensive value because eliminating overconfident tail disagreements (ECE 0.05–0.13) and model-edge-only traps stops the −8.6% to −27.2% adverse-selection bleed across all boards.

Direction 3 (NBA Exponential Decay Blending, Assists Kill & Injury PDF Banking): High capital-preservation value because down-weighting decaying NBA fits, cutting −18.8% ROI assists, and banking live 15-minute injury PDFs aligns the live NBA funnel with its profitable confluence subset.

Direction 5 (NFL Hierarchical Vs-Market Audit & ff_opportunity): Medium-high value because validating rec_yds and pass_tds directly against the market prevents blind staking on a baseline-relative metric while adding free opportunity-adjusted features.

Direction 7 (MLB Quarantine & Historical Closing-Line Audit): Essential pre-season protection that prevents nine unmeasured MLB systems from deploying blindly in spring 2027 while identifying whether soft derivatives like NRFI, F5, or OUTS hold true closing-line edge.

Direction 8 (PropLine & OddsPapi Free-Tier Soak): Positive operational option value at $0 spend that provides Pinnacle closing spot-checks and tests a $39/month WebSocket alternative against ParlayAPI fragility.

Direction 6 (NFL Kalman 2D Observation & Pace Repair): Lowest direct betting EV because NFL game totals are hyper-efficient, but necessary in offline code to eliminate a bug that hardcodes expected game totals at 47.00.

## 5. Unmeasurable or Mis-Measured Evidence and How to Settle It

True Closing-Line Value (CLV) on NHL Saves and Historical Props (Unmeasured): Historical BettingPros prop archives contain only a single daily snapshot whose open rows copy the current quote, making CLV uncomputable across the 7,350 NHL saves rows and 362,777 NBA rows; settle this forward at $0 cost via Direction 1 by banking T−15 minute ParlayAPI, BettingPros, BestBook /prices, and Kalshi snapshots against bet-entry prices.

Best-Price Walk-Forward ROI on NHL Trained Models (Mis-Measured / Flattered): The +7.2% pooled ROI5 on NHL trained saves is evaluated at the best price across books without subtracting the no-model line-shopping control (which in NBA props earned +15.9% at best price vs +9.2% for the blend); settle this immediately by re-scoring the existing 2022–2026 NHL saves JSON at the median book price and subtracting the both-sides best-price shopping control.

NFL Hierarchical rec_yds and pass_tds Admission Evidence (Mis-Measured Benchmark): Both stats were admitted to the live allowlist by beating the legacy engine in paired log-score (+0.1766 and +0.0237) rather than beating the de-vigged market close, while the legacy engine itself loses to the market on every stat; settle this via Direction 5 by running the direct vs-market logit-blend and median-book ROI evaluation on BettingPros lines.

NFL Oct 15 BettingPros Coverage Drop (Corrupted Sample): The historical NFL prop evaluation scored only 6–20% of consensus rows in 2022–2024 and ~0% in 2025 for an undiagnosed reason, invalidating its null and pass_yds (n = 594) conclusions; settle this by auditing player-ID and date/team join keys between nflverse and BettingPros archives before running Direction 5.

NBA Backtest Injury Bracketing (Mis-Specified Information Set): The NBA study brackets reality between an ORACLE variant (which leaks actual game box-score absences) and a NONE variant (blind to pre-game injury reports), while the Oct 20–Nov 1 forward audit grades the raw ungated board rather than the blended confluence rule; settle both by replaying the blended confluence rule on the Oct 20–Nov 9 archived boards and banking timestamped T−60 minute official NBA injury PDFs via Direction 3.

All Nine MLB Validated Systems and MLB Game Lines (Completely Unmeasured): The VALIDATED_MLB_SYSTEMS flag in ev/daily_card.py has zero supporting tables for sample size, log loss, CLV, or ROI in docs/analysis/; settle this before spring 2027 via Direction 7 by running the closing-line evaluation harness across the banked MLB odds_history Parquet store.

ParlayAPI 100,000-Credit Plan Dollar Cost and RotoWire Written License (Unverified Operational Facts): The $5/month ParlayAPI figure is stale from the 20,000-credit starter tier and RotoWire goalie access rests on an undocumented verbal call; settle both via administrative inspection of the ParlayAPI billing invoice and a written email confirmation from RotoWire.
