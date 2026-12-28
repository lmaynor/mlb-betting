# Inventory - MOD-60 GitHub comb (2026-12-27)

Read-only, through the shared throttled cached helper. Stars / license / last push are API fields (UTC dates; the helper reports UTC so some read 2026-12-28). "n/f" = not fetched (code-search hits carry no metadata).

## Query record

Repo searches (14 distinct queries; GitHub repo search ANDs terms; results capped at the first page of 20):

| # | Query | Results |
| --- | --- | --- |
| 1 | mlb strikeout prediction | 18 (student/hobby cluster, see below) |
| 2 | pitcher strikeouts brier | 0 |
| 3 | mlb strikeout log loss | 0 |
| 4 | pitcher strikeout calibration | 0 |
| 5 | mlb strikeout props model | 3 |
| 6 | strikeout prop walk-forward | 1 |
| 7 | pitcher strikeouts negative binomial | 0 |
| 8 | mlb pitcher strikeouts CLV | 0 |
| 9 | mlb strikeouts expected batters faced | 0 |
| 10 | pitcher strikeouts over under model | 0 |
| 11 | strikeout props ECE | 0 |
| 12 | mlb k props backtest | 1 |
| 13 | mlb strikeout probability model | 2 |
| 14 | pitcher K distribution poisson | 0 |

Code searches (4):

| # | Query | Notes |
| --- | --- | --- |
| C1 | strikeouts brier_score_loss pitcher | 20 hits, 14 repos with MLB/K content |
| C2 | negative binomial pitcher strikeouts | 20 hits, about 8 relevant, rest dictionary-file noise |
| C3 | pitcher strikeouts walk-forward calibration | 20 hits, about 12 relevant |
| C4 | expected batters faced strikeouts | 20 hits, mostly noise (stats libs, word lists) |

Process note: a first batch of the second-wave queries was mis-quoted by the worker (would have searched a bare word) and was killed before reaching the cache; they were then re-run correctly. Two queries were re-run after a client-side timeout. No query was run more than once with results.

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| bighauss/Sportsedge (research/proj_challengers/mlb_pitcher_k) | 0 | none | 2026-12-28 | PASS as model; BORROW idea 2 | Preregistered, causal, walk-forward K1; naive baselines, day-block CI; no market test by its own statement |
| davidmostow1/sweetbear-edge | 0 | none | 2026-08-06 | PASS as model; BORROW idea 1 | Measurement layer; ladder correlation_group, clustered inference, null-sim audit (claims); no sport model; dormant |
| davidmostow1/bear-edge-platform | 0 | none | 2026-11-14 | PASS as model; BORROW idea 3 | Preregistration contract (NB vs Poisson vs no-vig market, 70/15/15 event split, source envelopes); model NOT_EVALUATED by own statement |
| maxtakacs/k-machine | 0 | MIT | 2026-05-07 | PASS | HistGB Poisson app; 80/20 split, MAE and ATS; no market baseline or clustered intervals; ablation claims echo ours |
| betting-quant/MLB-Quant | 0 | none | 2026-09-20 | PASS | Foundation; Poisson/NB/empirical to P(over) scored by Brier/log loss; no market comparison |
| drburke-droid/nhl-sog-predictor (mlb_* modules, MLB audit report) | 0 | none | 2026-12-23 | REJECT (doctrine) | Market K line, moneyline, win prob and game total are model features; 327-start holdout; accuracy vs line; same BF x K/BF shape as ours |
| anthony-mccrovitz/Overlay | 0 | none | 2026-12-25 | PASS (process echo) | EV-vs-close gate matches our doctrine (claims); its K backtest uses a synthetic line at -110 and hit rate/ROI |
| jordantaylorkurzweil-hash/MLB-Kprop-Pipeline | 1 | none | 2026-12-28 | PASS | Rule-based multipliers, line-movement script, hand-patched SWAPS dict; README 404, no metrics seen |
| andrewjounkim/strikeout-lab | 0 | none | 2026-09-21 | PASS | Course project; says not validated, hypothetical line |
| tjprohammer/ai-predictions | 0 | none | 2026-04-22 | PASS | Surfaced by code search; grades run totals not strikeouts; stale |

## Repos seen in repo search only (metadata, not inspected deeper)

| Repo | Stars | License | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| Siul787/-mlb-strikeout-model | 0 | none | 2026-08-23 | skip | Description only: starter K prediction model; no evaluation vocabulary |
| jaedon-cox/MLB-Strikeout-Model | 0 | none | 2026-03-10 | skip | Pipeline for K totals; no evaluation seen |
| Tejas356/strikeout_predictor | 0 | none | 2026-10-28 | skip | Statcast regression; regression metrics only per description |
| JoshuaDHaber/MLB-Prop-Predictor | 0 | none | 2026-10-02 | skip | HR and K projections from scratch (log5, park, weather); surfaced by walk-forward query, not read |
| Profit3ngin3/k-model | 0 | none | 2026-08-22 | skip | MLB K prop model; no detail |
| oddsifylabs/Oddsify-Props-MLB | 0 | none | 2026-07-06 | skip | TUI with live odds integration (market input likely) |
| brooksdm77-cloud/mlb-mvp-prop | 0 | MIT | 2026-09-05 | skip | Beginner MVP, K per PA |
| austinlmcconnell/mlb-nsfi-model | 0 | none | 2026-09-27 | skip | No-strikeout-first-inning style probabilities; different target |
| LanceSanterre/Pitcher-Strikeout-Predictions | 0 | none | 2025-08-06 | skip | ML plus scraping; no evaluation vocabulary |
| CZBogan/MLB-Prop-Prediction-Model | 0 | none | 2025-08-27 | skip | Scraper pipeline |
| JaredMaeyama/PitcherStrikeoutPrediction | 0 | none | 2023-04-10 | skip | Stale data science project |
| epm145/MLB-K-Predictions | 0 | none | 2024-03-22 | skip | Rate forecasting from velocity/movement |
| Eat1ng233/MLB-K-percent-prediction-by-time-series-analysis-method | 0 | none | 2026-11-15 | skip | Next-season K% forecasting (different target) |
| Dyer5705/mlb-strikeout-rate-prediction | 0 | none | 2026-12-08 | skip | Next-season K rate, course project |
| UVA-STAT3250/mlb-strikeout-rate-prediction | 0 | none | 2026-12-07 | skip | Same course template |
| ZackAJ25/mlb-strikeout-rate-prediction | 0 | none | 2026-12-13 | skip | Stuff+ predictive-value study, season rate |
| uahmed5/MLB-Strikeout-Rate-Prediction | 0 | none | 2025-08-14 | skip | Regression course project |
| jameskeegan711/2025-MLB-Strikeout-Percentage-Prediction-Model-Creation | 0 | none | 2025-03-26 | skip | Season K% models |
| chrisjackson4256/MLBStrikeoutRatePrediction | 1 | none | 2019-09-23 | skip | Stale pitch clustering |
| Joelman111/Machine-Learning-For-Batting-Average-Prediction | 0 | none | 2019-12-12 | skip | Off target (batting average) |
| kyleyoshimoto/swing-state-atbat-prediction | 1 | MIT | 2024-09-18 | skip | Off target (at-bat outcomes) |
| parkerwcohen/diamondpitch | 0 | none | 2026-12-26 | skip | Prediction game, off target |

## Repos seen in code search only (path only; stars/license/push n/f; not inspected)

AdanD9/deepdataanalysis (pitcher-strikeout-forecast.html), pradazay1-code/Sports-betting-model, klutzyk/gamblr, amoore3234/sports-data-api, revlegit-tech/New-project, johnmsimo/mlb-analytics-hub, imackenzieai1/mlb-hit, lucasbhatia/SlipEdge, getercorey97-svg/mlb-engine, dmboynton56/sports-edge, mattf225/baseballdata, n4ngs/nfl-ncaaf (vas-engine.js), MeesterMeetch/Event-Tracker (pitcher-k-model.ts), NickAltstein/Propstein, sfgray26/YahooMLBAuto (monte-carlo.ts), mrglennc64/Sports, mrglennc64/Fantasy, mrglennc64/fantasy2 (calibration scripts), mak1017/skiiipicks, gregoryharper84-ship-it/WOW-Dashboard, yashwantbalaji3/gametimepicks (calibration policy, recalibration doc), bfitzgerald5/props-edge (mlb_backtest_real.py), Rodantmat/Alphadog, iwilsonq/mlb-kalshi-bot (calibration.py), s-mujtaba-haider/mlb-market-gate (reports/market_report.md) and s-mujtaba-haider/Betgenius, sagrawal11/chalk, archisdhar8/aicoach (strikeouts.py), sports-data-hq/sportsdatahq-skills. Candidates worth a look in a future sweep if one is commissioned: mlb-market-gate (name suggests a market-relative gate), mlb-hit-style repos with BUILD_GUIDE docs, and bfitzgerald5/props-edge (real-data MLB backtest scripts). Not inspected here because the budget was spent on the repos above.

## Non-repo noise in code search

Dictionary and word-list files (zxcvbn, kerning-pairs, twitter_nlp, text_gcn and similar) matched "negative binomial" and "batters faced"; ignored.
