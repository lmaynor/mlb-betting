# Inventory - MOD-34 comb (2026-12-27)

Stars, license and last push are from the GitHub API through the shared helper (repo metadata or search result). "n/r" means the metadata was not retrieved (seen in code search only, or not fetched). License "none" means no license reported, i.e. default copyright: ideas only.

## Query record

Repo searches (14 of 14 budget):

| # | Query | Result |
|---|---|---|
| 1 | nhl shots on goal prediction | 1 repo (LonnyCox55/MSDS696_NHLExpectedGoalPrediction) |
| 2 | nhl sog brier | empty |
| 3 | nhl shots on goal calibration | 1 repo (xline8/nhlprediction) |
| 4 | nhl sog negative binomial | empty |
| 5 | nhl shot quality features sog | empty |
| 6 | nhl sog model | 6 repos (EdgeZoneHQ, rysohn, nicrocc6, drburke-droid, chrisShort32, Luke-Fischer) |
| 7 | nhl player shots prop | 1 (FatFockFrank888/nhl-propsbot) |
| 8 | nhl shots on goal poisson | 1 (xline8) |
| 9 | nhl sog prediction | 1 (chrisShort32) |
| 10 | nhl props calibration | 1 (LeSingh1/edge-nhl) |
| 11 | hockey player shots model | 2 (AbrahamBlitzer, hassanferoze28) |
| 12 | nhl shots prop model | 1 (nicrocc6) |
| 13 | nhl shot attempts prediction | empty |
| 14 | nhl sog clv | 1 (nicrocc6) |

Code searches (2 of 4 budget):

| # | Query | Result |
|---|---|---|
| C1 | shots_on_goal negative binomial nhl | 20 file hits across 14 repos (listed below) |
| C2 | nhl sog log_loss | 20 file hits across 16 repos (listed below) |

Gaps: the two unused code searches and the ANDed-term empties above mean metric-term crosses (brier, ECE, walk-forward) on repo search were mostly empty; code search carried the metric terms. One name, ejuntan/nhl-predictor, surfaced only from C2 (make_csvs2.py), as in the earlier sweep.

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| chadcaporaso-lgtm/NHL-Prediction-System | 0 | MIT | 2026-12-05 | Pass (diagnostic borrow 1) | Best discipline: walk-forward by season, market-graded SOG, blend weight 0.35, own CLV test fails, preregistered live test +1.6% SE 3.4%; claims only; MoneyPuck side variants |
| cooperross399/nhl-betting-lab | 0 | none | 2026-12-27 | Pass (corroboration) | No demonstrated edge at 25,911 wagers; market coef 0.97 vs model 0.03; preregistered SOG dispersion rule; own earlier headlines corrected three times |
| nicrocc6/NHL-SOG-Model | 0 | none | 2026-12-27 | Pass | Model 0.6831 vs close 0.6835 (claim); blend picks CLV -2.7%; keep-or-kill at 148/400 |
| ejuntan/nhl-predictor | 0 | none | 2026-12-26 | Pass (cross-check borrow 2) | Game model plus props; shot sequence xG features; honest self-grade 2/10 vs the line |
| chrisShort32/nhl-sog-prediction | 1 | none | 2026-12-17 | Pass (process borrow 3) | Player SOG pipeline, under suggestions at 8% EV floor, unconfirmed; leakage tripwire in model_spec.py |
| drburke-droid/nhl-sog-predictor | 0 | none | 2026-12-23 | Pass | Permutation p = 0.834 NOT SIGNIFICANT yet promotion gate says ELIGIBLE 6/8; 14 GB repo, README 404 |
| xline8/nhlprediction | 0 | MIT | 2026-12-19 | Pass | Game model; team SOG graded vs naive guess only; live picks 1.6 pts overconfident |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | Pass | 92.3% accuracy on 15.2M synthesized lines; not real prices; Node, 8 KB |
| NamanVasani/National-Hockey-League | 0 | none | 2026-12-26 | Pass (out of scope) | Game-winner dashboard; 55.0% accuracy, interval includes zero edge |
| rysohn/nhl-sog-model | 0 | none | 2026-11-10 | Pass | Team-shot NegBin in R; four-line README; no metrics |

## Repos seen, shallow only (metadata or README head)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| FatFockFrank888/nhl-propsbot | 0 | none | 2026-12-05 | Reject | SOG edge bot built on market de-vig references (Bovada, Pinnacle weighted x2): market is an input, incompatible as a model; README only |
| bgoldman22-code/RRMODEL | 1 | none | 2026-12-28 | Reject | Multi-sport app repo (README is an NFL depth-chart patch note); 678 MB; surfaced via an NHL_SOG_COMPREHENSIVE_AUDIT_REPORT.md file name; not read |
| EdgeZoneHQ/nhl-sog-model | 0 | none | 2026-03-26 | Reject | One index.html, no README |
| Luke-Fischer/beat-the-book-nhl | 0 | none | 2025-08-31 | Reject | Model vs FanDuel web app, stale, search result only |
| LonnyCox55/MSDS696_NHLExpectedGoalPrediction | 0 | none | 2024-05-03 | Reject | Course project, expected goals for one team, stale |
| AbrahamBlitzer/hockey-project | 0 | none | 2026-07-10 | Reject | R linear regression of 5-on-5 skater performance, descriptive |
| hassanferoze28/Predictive-analysis-of-NHL-Goals-in-R | 1 | none | 2022-12-14 | Reject | Coursework, stale |

## Seen in code search only (stars, license and push not retrieved; none inspected)

| Repo | Hit file | Verdict |
|---|---|---|
| sportsdataverse/sportsdataverse-py | nhl/nhl_player_props.py and docs | Reject: data/analytics library, not a graded SOG model |
| mopsha/betlab-portfolio | cards/fun_nhl.py, cards/props_nhl.py | Not inspected; portfolio cards |
| bgoldman22-code/RRMODEL | netlify/functions/nhl-sog-scanner-elite.mjs | See above |
| rikko1012/grader | sports/new_sports/nhl_proj.py | Not inspected |
| mytesting254/WNBAStats | NHL_MODEL_IMPLEMENTATION_HANDOFF.md | Not inspected |
| tj6600/nfl-betting-model | board/nhl_app.js | Not inspected |
| kalebcoleman/nau-capstone | analysis/nhl/capstonemodels.Rmd | Not inspected; capstone coursework |
| src16h/nfl-model | nhlmodel/config.py | Not inspected |
| cooperross399/nhl-betting-lab | dfs_projections.py, backtest/walk_forward.py, models/player_props.py | Inspected in depth above |
| sebastiandiazcol/football_etl_pipeline | tools/nhl_skater_check.py | Not inspected |
| ehlersio/eyewall-pipeline, eyewall-poller | scripts/backtest, src/nhl.js | Not inspected |
| tjolmo/bardown-iq | backend/predictions/prediction_log.py | Not inspected |
| iamjpescobar/honestygfymodel | nhl_precompute.py, app/engines/nhl_model.py | Not inspected |
| wizard-ron17/dong-tool | research/nhl_phys.py | Not inspected |
| gregoryharper84-ship-it/WOW-Dashboard | wow-engine/v17/nhl_goalie_shot_challenger.py | Not inspected |
| Hd-French/nhl-predictions | NHL-predictor.py | Not inspected |
| sandovabarbora/bsandova.com | nhl/index.html | Not inspected; website |
| erinyep/Rink-Lab-2027 | docs/results/README.md | Not inspected; a possible follow-up |
| NamanVasani/National-Hockey-League | nhl_shot_quality.py | Inspected (README) above |
| chadcaporaso-lgtm/NHL-Prediction-System | src/models/sog_older_seasons.py | Inspected above |
| ejuntan/nhl-predictor | make_csvs2.py | Inspected above |
| chrisShort32/nhl-sog-prediction | README.md | Inspected above |
| lmaynor/mlb-betting | our own repo | Self; ignore |

Follow-up candidates not taken (budget): erinyep/Rink-Lab-2027 (results README), mopsha/betlab-portfolio, ehlersio/eyewall-pipeline (backtest script).
