# Argon VERBATIM response — Model improvement (Pack 4)
# Session: Nov 10, 2026, new chat in "Beezy fyi" Gemini notebook, Argon High
# Chat: https://gemini.google.com/app/3e31bdda2e0b7cbe
# Extracted verbatim Nov 10, 2026 ~09:23 CT. Companion summary: argon-model-improvement-directions-2026-11-10.md

Improving Beezy's probabilities requires shifting every model from standalone outcome estimation—which wastes capacity re-learning team strength and baseline talent the market already prices—to market-anchored residual modeling fed by compound workload hierarchies and slow-priced availability data. Across Muse's eight candidate families, we adopt first-class rolling calibration (Candidate 1), market-offset residual training (Candidate 2), free deployment/injury feeds (Candidate 3), opportunity-times-rate hierarchical pooling (Candidate 4), and exponential decay refits with drift circuit-breakers (Candidate 6). We reject training on closing-line movement targets (Candidate 5), permanently abandon NFL game lines as a betting product while running the 4-minute offline Kalman fix strictly as an environment input for props (Candidate 7), and treat NBA blend decay as half structural efficiency and half missing pre-tip injury/tracking context (Candidate 8).

## Ranked Model-Improvement Directions (By Expected Value)

### Direction 1: NHL Saves & Blocked Shots Shift-Split Workload Hierarchy and Rolling Residual Calibration

NHL trained saves already beats the closing market in log loss (0.6879 vs 0.6920, n=7,350, blend c +0.75, t 7.3), failing in 2025 ROI (−1.5% vs +12.2% in 2024) only because a static intercept drifted into 91% Unders when league scoring rose. Upgrading the saves opportunity-times-rate hierarchy with true shift-chart time-on-ice splits, dual-source starter confirmation, and a walk-forward residual calibration layer—and cloning that exact architecture to NHL blocked shots—targets our proven softest market first.

Target Surface: NHL goalie saves (nhl/props/ trained scorer and ev/model_picks.py) and NHL skater blocked shots (offline discovery screen).

Model Change — Opportunity × Rate: Factor saves and blocks into projected 5v5/PK/PP TOI (from shift charts) times opponent situation-specific shot-attempt pace times empirical-Bayes shrunken save or block rate per 60.

Model Change — Starter Feature: Add a binary dual-confirmed starter gate (RotoWire Confirmed plus ESPN availability non-scratch) and backup-goalie rest-days interaction directly into the saves workload regression.

Model Change — Calibration & Shrinkage: Apply 28-day rolling log-odds centering against the de-vigged median market, fit walk-forward Platt scaling on out-of-sample residuals, and apply stat-specific logit shrinkage weight c.

Retraining & Drift Cadence: Refit the residual calibration layer weekly, update the rolling intercept daily over a trailing 28-day window, and trip a serving pause if 14-day realized over-rate drifts >4.5% from market.

Data and Compute Cost: $0 data cost using the existing 9,400-request NHL shift-chart backfill (F1), RotoWire, ESPN API (F7), and BettingPros archive; flag the 25-minute GBDT/NegBin refit to run on Luc's Mac.

Pre-Registered Success Metric: By Nov 24, 2026 (offline 2022–2026 holdout) and Dec 21, 2026 (n=400 live saves rows), require paired log-loss gain >= +0.0020 nats vs market, Under share 35%–65%, and median-book ROI5 >= +2.5%.

Kill Condition: Freeze saves feature upgrades if holdout log-loss gain fails to beat the current 0.0041-nat baseline, and kill NHL blocked shots if walk-forward blend c < 0.25 (t < 3.0) or median ROI5 < +2.0%.

### Direction 2: Universal Market-Prior Residual Training & Concave Shrinkage Layer

Standalone models lose to the de-vigged market in log loss because box-score histories carry higher baseline variance than consensus lines, yet positive blend weights prove our features hold orthogonal signal. Instead of training models on raw outcomes and blending post-hoc with static weights, we reformulate the supervised learning target across all prop engines to predict the log-odds residual over the de-vigged consensus prior.

Target Surface: Cross-sport prop scoring pipeline (ev/daily_projections.py, mlb_core/risk/calibration.py) across NHL, NBA, NFL, and MLB.

Model Change — Residual Target: Set de-vigged market consensus log-odds as a fixed offset prior in LightGBM/penalized logit so trees split exclusively on closing-line error rather than baseline player level.

Model Change — Feature Set: Feed standardized model-vs-line Z-score, player season-average minus modal line, trailing variance ratio, and sharp-vs-median book probability skew into the residual learner.

Model Change — Calibration & Damping: Fit per-stat isotonic calibration on walk-forward residuals (targeting ECE <= 0.015) and apply concave winner's-curse damping to raw divergences above 8%.

Retraining Cadence: Re-estimate residual shrinkage weights and isotonic curves monthly using an exponentially decaying sample weight (180-day half-life) and pause any stat if top-10 feature PSI > 0.25.

Data and Compute Cost: $0 data cost on existing banked BettingPros and ParlayAPI prop archives (362k NBA, 195k NHL, 58k NFL rows); run full walk-forward residual fits on Luc's Mac in ~20 minutes.

Pre-Registered Success Metric: By Nov 20, 2026 on held-out 2024–2025 seasons, require post-calibration ECE <= 0.015 on every active stat, paired log-loss gain >= +0.0015 nats over linear blending, and positive ROI5 in the 6%–10% edge bin.

Kill Condition: Revert any stat to two-parameter linear logit blending with rolling intercept centering if residual-tree ensembling fails to improve held-out paired log loss with z >= 1.96.

### Direction 3: NFL Data Purge, Offline 2D Kalman Totals Repair, and Opportunity-Compound Rebuild

All four audited NFL hierarchical stats failed the Nov 13 market benchmark (log-loss gain −0.0066 to −0.0447; receiving yards c +0.001, ROI5 −7.7%), requiring immediate removal from live serving under the standing kill rule. However, the audit exposed three fixable defects: 2025 evaluation partitions are polluted with in-play post-kickoff quotes, the NFL game engine feeds props a hardcoded 47.00 total due to symmetric Kalman loadings, and the hierarchical model predicts raw yardage instead of decomposing carries/targets from opportunity data.

Target Surface: Offline NFL hierarchical prop engine (rushing yards, rushing attempts, receiving yards, passing TDs) and offline nfl/game/kalman_ratings.py environment generator.

Model Change — Data Purge & Game Total Input: Filter all 2022–2025 BettingPros NFL quotes to timestamps >=15 minutes pre-kickoff, and split the Kalman filter into a 2D (home, away) score state with seconds_per_play wired in.

Model Change — Opportunity × Efficiency: Rebuild rushing yards, rushing attempts, and receiving yards as hierarchical partial-pooling models factoring team script (from repaired Kalman spread/total) × snap/opportunity share × yards per opportunity.

Model Change — Slow-Priced Features: Activate free nflverse ff_opportunity (expected yards and TDs over expected), injured-teammate target/carry redistribution from ESPN inactives (F7), and Open-Meteo wind/precipitation.

Retraining Cadence: Refit hierarchical player/team random effects weekly after Monday Night Football using an expanding window anchored on the de-vigged market offset.

Data and Compute Cost: $0 data cost (nflverse ff_opportunity, ESPN inactives, Open-Meteo, and BettingPros archives are already local/free); run the 4-minute Kalman replay and 15-minute hierarchical refits on Luc's Mac.

Pre-Registered Success Metric: By Nov 24, 2026 on clean pre-kickoff 2024–2025 holdouts (n >= 1,500 per stat), require paired log-loss gain >= +0.0010 nats vs de-vigged median market, blend c >= 0.20 (t >= 2.5), and median-book ROI5 > +1.5%.

Kill Condition: Keep all NFL prop stats turned off in live serving now; if a rebuilt stat fails the Nov 24 vs-market holdout threshold, mothball NFL prop modeling for the remainder of the 2026–27 season.

### Direction 4: NBA Rebounds & Threes Injury-Redistribution and Attempt-Volume Residual Upgrade

NBA blend weights decayed ~40% from 2022 to 2025 and lost −7.2% on rebounds in the Oct–Nov 2026 forward audit because syndicates arbitraged away static box-score averages while our live runner lacked pre-tip injury PDFs and 2026–27 play-by-play tracking. While standalone NBA betting remains permanently dead per Direction 3 of the props session, upgrading rebounds and threes with pre-tip missing-starter minute redistribution and compound attempt/chance pooling will sharpen the confirmation filter on soft-book outliers.

Target Surface: NBA rebounds and threes models (nba/props/, ev/daily_projections.py) operating strictly inside the D3 soft-book outlier confirmation filter.

Model Change — Compound Structure: Model threes as NegBin 3PA volume (on-court possessions × 3PA rate × opponent 3PA allowed) compounded with James-Stein shrunken 3P% (75% two-year baseline, 25% L20).

Model Change — Rebound Chances & Rotations: Model rebounds via projected 3-regime rotation minutes (conditioned on spread blowout hazard and T−60 min official NBA injury PDFs) times hoopR play-by-play rebound zone share.

Model Change — Calibration & Decay: Train both stats as residual models over the de-vigged consensus logit, fit 180-day exponentially weighted blend constants, and center log-odds on a rolling 21-day window.

Data and Compute Cost: $0 data cost using free official NBA 15-minute injury PDFs (adding poppler-utils to Docker) and nightly hoopR play-by-play backfills (F9); train offline on Luc's Mac.

Pre-Registered Success Metric: By Nov 24, 2026 on the 2024–2025 injury-archived holdout, require blend c >= 0.20 (t >= 3.5) and positive median-book ROI5; live by Dec 21, 2026 (n=75 confluence plays), require mean CLV >= +1.5% (t >= 2.0) and ROI > +1.0%.

Kill Condition: If upgraded rebounds or threes fails to beat the no-model soft-book outlier control on the 2024–2025 holdout or falls below +0.5% CLV at n=75 live plays, set its NBA blend weight to 0.00 permanently.

### Direction 5: NHL Skaters Power-Play Deployment Upgrade for Low-Vig Exchange Filtering

NHL trained goals (log loss 0.4094 vs market 0.4107) and assists carry genuine probability signal (c +0.34 to +0.39) that fails to clear standard sportsbook vig (ROI5 −0.2% to −1.2%) because current features pool all ice time together rather than isolating Power Play 1 deployment and linemate xG. Adding exact PP1/PP2 and 5v5 TOI splits from the free NHL shift-chart backfill plus confirmed opponent goalie GSAx sharpens tail calibration specifically for the zero-fee exchange shadow cohort.

Target Surface: NHL trained goals and assists models (nhl/props/) serving display tables and the D4 Novig/ProphetX/Kalshi shadow filter.

Model Change — Deployment Features: Split skater trailing TOI into 5v5, PP1, and PP2 minutes using shift charts (F1), add opponent penalty-kill efficiency, and interact PP1 share with confirmed opposing goalie save rate.

Model Change — Calibration: Apply discrete-line (0.5 and 1.5) Platt recalibration and 28-day rolling log-odds centering before computing the market-anchored blend.

Data and Compute Cost: $0 data cost (reuses the Direction 1 NHL shift-chart backfill F1 and RotoWire/ESPN goalie feeds); 15-minute XGBoost refit on Luc's Mac.

Pre-Registered Success Metric: By Nov 25, 2026 on the walk-forward holdout, require paired log-loss gain >= +0.0020 nats on goals and assists and historical exchange-filtered ROI >= +2.0% over the no-model outlier control; judge live shadow cohort at n=150 by Dec 28, 2026.

Kill Condition: If shift-split features do not lift holdout paired log-loss gain by at least +0.0008 nats over the current trained skater model, freeze skater modeling permanently as display-only.

### Direction 6: MLB Pitcher Outs & NRFI Workload Hierarchy Audit (Pre-Spring 2027)

All nine MLB systems are currently quarantined with zero settled closing-line studies in the repository, with re-admission set for Feb 1, 2027. Before re-admission, Pitcher Outs (a classic saves-class compound workload prop) and NRFI should be upgraded and evaluated through the walk-forward closing-line harness using existing Statcast, weather, umpire, and SGO/BettingPros archives.

Target Surface: Offline MLB Pitcher Outs (mlb/runners/run_k.py) and NRFI (mlb/runners/run_nrfi.py) models ahead of the Feb 1, 2027 quarantine gate.

Model Change — Outs Hierarchy: Decompose Pitcher Outs into projected pitch-count leash (trailing pitch count × rest days × bullpen 3-day workload) divided by pitches-per-out (Statcast CSW% × opponent chase/contact rate × umpire zone).

Model Change — Calibration: Replace the clamped 0.01 Negative Binomial dispersion default with empirical-Bayes dispersion fitted per pitch-count tier and calibrate against de-vigged closing lines.

Data and Compute Cost: $0 data cost using existing GCS Statcast, umpire, weather, BettingPros, and SGO archives; run the 2024–2026 walk-forward replay on Luc's Mac.

Pre-Registered Success Metric: By Feb 1, 2027 on 2024–2026 closing lines (n >= 500 per system), require paired closing log-loss gain >= +0.0015 nats, blend c >= 0.20 (t >= 2.5), and control-subtracted median-book ROI > +2.0%.

Kill Condition: Keep any MLB system that fails the Feb 1, 2027 closing-line gate permanently deleted from the 2027 Official Card allowlist.

## The Single Highest-EV First Build

Build Direction 1 (NHL Saves & Blocked Shots Shift-Split Workload Hierarchy + 28-Day Rolling Log-Odds Centering) first. NHL saves is the only surface in the entire repository that already beats the de-vigged closing market in log loss both historically (0.6879 vs 0.6920 across 7,350 rows, c +0.75, t 7.3) and in live paper trading. Its single failure mode—a 91% Under skew during the 2025 scoring regime shift—is fixed by a 20-line rolling 28-day log-odds residual centering transform, while completing the free 9,400-request NHL shift-chart backfill (F1) and ESPN starter check (F7) feeds both saves and the NHL blocked shots discovery screen at $0 cost.

## Explicitly Not Worth Building (Permanent Exclusions)

NFL, NBA, NHL, and Soccer Game-Line Models for Betting (Candidate 7 Ruling): Do not rebuild or tune game-line models for betting; NBA (0/15 cells positive), NHL (0/21 cells positive), and Soccer (CLV −4.1%) are proven losers, and NFL requires 50–280 seasons to power a gate test.

CLV or Line-Movement Training Targets (Candidate 5 Ruling): Do not train models on open-to-close line movement; historical BettingPros props lack opening series, and training on thin-market steam chases noise rather than outcome value.

NBA Points, Assists, PRA, Steals, and Blocks Models: Do not spend engineering cycles trying to resurrect NBA points (c +0.02), PRA (c +0.02), or assists (c +0.01 in 2025); their primary inputs are fully priced by liquid syndicates.

Unvalidated NFL Expansion Props (Pass Yds, Receptions, Anytime TD, Interceptions): Do not build new hierarchical models for NFL passing yards (LL gain −0.0131) or receptions (−0.0407, z −4.94) where syndicate pricing leaves zero residual signal.

Legacy Empirical EWMA Engines: Do not patch or maintain empirical_ewm_v2 in NHL or NFL; both are strictly dominated by the market and superseded by hierarchical/trained structures.

Heavy Cloud Run Training Jobs: Never wire model retraining, shift-chart backfills, or walk-forward bootstrap harnesses into GCP Cloud Run jobs; execute all heavy compute locally on Luc's Mac and push only compact model artifacts to GCS.

## Data Availability & Paid-Source Flags

100% Free in Existing Inventory (Directions 1–6): Every ranked direction above runs strictly on existing $5/mo ParlayAPI credits plus free public feeds already in repo (NHL shift charts F1, ESPN API F7, NBA injury PDFs, hoopR PBP F9, nflverse ff_opportunity F8, Open-Meteo, BettingPros).

FLAG — Optical Player Tracking (NBA Second Spectrum / NFL Next Gen Stats Raw XY / NHL Edge Tracking): True optical separation, coverage shells, and defender distance cannot be obtained free and cost $10,000+/yr commercially; we explicitly avoid features requiring optical XY data.

FLAG — Commercial-Barred Scrapers (FBref, Stathead, MoneyPuck, Natural Stat Trick, Evolving Hockey): Although publicly viewable, their terms prohibit automated ML/commercial ingestion; do not build scrapers against them under any circumstances.

FLAG — Historical Multi-Book Intraday Prop Open-to-Close Tick Data: Pre-2026 intraday prop opening-to-closing tick histories across books require paid commercial archives (OddsJam/Unabated/The Odds API paid history) and cannot be backfilled free; rely on our live F2 banker going forward.
