# Inventory: MOD-12 comb (NHL game lines), 2026-12-27

Read-only through the shared throttled helper; owners not contacted. Stars, license, last push are from the search or repo API fields at comb time. "Depth" means README + tree + named files (D), README + tree (R), README only (S), or listed from search results only (L).

## Query record

Repo searches (13, budget 14):
1. nhl game prediction
2. nhl moneyline brier (no results)
3. nhl log loss
4. nhl win probability
5. hockey dixon-coles
6. nhl totals model
7. nhl calibration walk-forward
8. nhl poisson goals
9. nhl clv betting
10. hockey elo brier (no results)
11. nhl puck line model
12. nhl expected goals prediction
13. hockey goalie game model (no results)

Code searches (4, budget 4; 1 returned results, 3 refused HTTP 429):
1. nhl brier score moneyline (results: 20 files, mostly multi-sport betting projects)
2. dixon coles hockey (429, not retried)
3. nhl walk-forward log loss (429, not retried)
4. nhl closing line (429, not retried)

## Repos inspected

| Repo | Depth | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|---|
| pbulsink/HockeyModel | D | 7 | GPL-3.0 | 2026-12-28 | Corroborates; ideas only | DC with regulation-only fit, Weibull tie adjustment, OT/SO split; no market comparison seen; benchmark outputs not read |
| seacoastcreates/nhl-predictor (Open Net) | D | 0 | none | 2026-12-22 | Process borrow (post-drop odds audit) | Walk-forward, market graded (0.6687 vs model 0.6722 on ~2,700 priced games), published null table, leak test; market-blend result is doctrine-incompatible as a model |
| xline8/nhlprediction | R + market-tests doc | 0 | MIT | 2026-12-19 | Borrow (rolling temperature calibration, OT/SO shrink); no adoption | Sealed-season protocol, honest about 1.6pt live overconfidence; no price benchmark for headline moneyline LL |
| shaynelachapelle/nhl-forecast | D | 0 | none | 2026-12-22 | Process only | Frozen Elo, paired CI dev/val/test, test season near coin flip; no market table seen |
| eschmidt05/nhl-predictor | D | 0 | none | 2026-12-28 | Pass | Elo, validation-then-test, append-only live record; 54 live games; no market |
| minckr/nhl-fair-odds-backtest | R + 2 files | 0 | none | 2026-07-27 | Reject as evidence | Results come from a synthetic league and synthetic closing lines per its own generator script |
| chrismcguirk07/nhl-betting-model | R | 0 | none | 2026-12-24 | Reject | Market price is a model input (logit offset); MoneyPuck inputs; ROI on small threshold-selected subsets; puck line and totals |
| ShamgarBN/nhl-bet-engine | R | 0 | MIT | 2026-05-22 | Reject | Hit-rate targets and conviction tiers, no measured result or market comparison seen |
| eookodik/NHL-Scoring-Model | R | 0 | none | 2026-12-28 | Reject | Totals blend labelled unvalidated by its own README; MoneyPuck inputs |
| Mlnys/nhl-totals-model | R | 0 | none | 2026-12-19 | Reject | Selection rule and research withheld; "not a proven money-maker" |
| gschwaeb/NHL_Game_Prediction | S | 25 | CC0-1.0 | 2021-07-12 | Reject | Natural Stat Trick features, 2021 season, notebooks only |
| guidopetri/nhl-win-probability | S | 1 | none | 2022-01-04 | Reject | Poisson convolution of goalie GAA, tiny, no evaluation |
| PucksAndPugs/nhl-win-probability-model | S | 0 | MIT | 2026-02-18 | Reject | Public demo of xG Monte Carlo, no evaluation |
| DenisLazuk/nhl-in-numbers-model | S | 0 | none | 2026-12-27 | Reject | Accuracy-led, MoneyPuck inputs, weights are hand constants |
| cole-titze/nhl-log-loss-getter | S | 0 | MIT | 2023-10-25 | Reject | Infrastructure that stores log losses; no model |

## Repos seen in search results only (not opened)

| Repo | Stars | License | Last push | Verdict / reason |
|---|---|---|---|---|
| Jayshot91/prediction_model | 2 | none | 2018-10-08 | Stale hobby |
| anovet/season_predictions | 2 | none | 2018-10-25 | Stale hobby |
| kn-kn/NHL-game-prediction | 1 | none | 2019-01-04 | Random forest, stale |
| YujunZhong/hockey-game-prediction | 4 | none | 2023-01-10 | Student ML |
| JNoel71/NHL-Game-Prediction-Model | 4 | GPL-3.0 | 2024-01-30 | Extra-trees on one season |
| elupini/NHL_Game_Prediction | 2 | MIT | 2020-12-22 | ROI-framed student project |
| NathanPark912/nhl_predictor | 2 | none | 2025-11-16 | No evaluation visible |
| Scroomb/nhl-shooting-predictions | 2 | none | 2018-06-19 | Shot-location, off-topic |
| collinag/NHL-Game-Prediction-in-R | 2 | none | 2023-05-08 | Student ML |
| brgilly16/NHL-Prediction-Model | 2 | none | 2026-12-28 | Power-score, AI-assisted, no evaluation visible |
| cole-titze/nhl-game-predictor | 2 | MIT | 2023-10-15 | Azure function, stale |
| RyanSchraeder/StanleyCupPredictions | 2 | none | 2023-09-22 | Season-level |
| dontmesswitmatthewdagreat-lang/HockeyQuant | 0 | none | 2026-11-23 | App, no evaluation visible |
| kdavey824/NHL-Algorithm | 0 | none | 2020-02-09 | Stale |
| traviscrose/nhl-predictor | 0 | none | 2025-12-26 | App |
| EmilyMWright/NHLGoalPrediction | 0 | none | 2021-01-04 | Event sequences, off-topic |
| joeyamosjohns/nhl_prediction_rough_draft | 0 | MIT | 2021-08-16 | Draft |
| ayyRAN/nhl-game-prediction | 0 | none | 2025-12-03 | No evaluation visible |
| Kaichi-Nakajima/NHL-Game-Predictor | 0 | none | 2025-03-11 | Student ML |
| thintz123/nhl_win_probability_model | 0 | none | 2026-03-17 | No description |
| dinosg/NHLcalc | 0 | none | 2020-02-03 | Stale |
| StefanPSchmid/NHL_Win_Probability | 1 | none | 2025-01-09 | No description |
| Shubhra-08/nhl-win-probability | 0 | none | 2026-03-20 | No description |
| abarran02/nhl-meter | 0 | none | 2025-02-18 | Dashboard, neural net |
| BangguoJin/NHL-Win-Probability-Modeling | 0 | none | 2026-03-03 | Econometrics portfolio |
| DylanKaye/NHL-in-game-win-probability | 0 | none | 2017-06-22 | In-game, off-topic |
| cadrianas/nhl-win-probability-system | 0 | GPL-3.0 | 2026-12-03 | No description |
| tarapanic/NHL-live-win-probability-simulator | 0 | none | 2026-03-15 | In-game, off-topic |
| anovet/nhl_ingame_model | 1 | none | 2018-10-19 | In-game, off-topic |
| Griger2004/NHL_predictor | 1 | none | 2026-05-15 | ML, no evaluation visible |
| samintisar/icewatch | 0 | MIT | 2026-11-18 | Live in-game win probability |
| DrunkCodes/Sports-Tips | 0 | MIT | 2026-12-23 | Multi-sport Telegram bot |
| KB-39/nhl-totals-model | 0 | none | 2026-12-28 | No description; totals |
| adv1ceeeeee/ML-model-for-NHL-totals-prediction | 0 | MIT | 2025-08-06 | Totals, no evaluation visible |
| Prezbo8/NHL-total-model | 1 | none | 2026-12-28 | Paper trading, line shopping, no evaluation visible |
| RileyZurrin/NHL-Points-Predictor | 0 | none | 2025-03-23 | Player points, off-topic |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | API profile, off-topic |
| renenunezg/momentumnhl | 0 | MIT | 2026-12-24 | Poisson goal projections from shot quality; not opened |
| TproProgramming/NHL_Powerplay_Betting_Model | 0 | none | 2026-03-02 | Special-teams CLI; not opened |
| osmond/wild-tracker | 0 | none | 2026-03-22 | Single-team odds tracker |
| coreystevensdev/fairline | 0 | MIT | 2026-12-28 | Multi-sport agentic service, vig removal; not opened |
| medinammartin3/NHL-Goal-Prediction | 1 | none | 2026-02-10 | xG, off-topic |
| aaroncg87/NHLProspectPrediction | 1 | none | 2026-04-10 | Prospects, off-topic |
| nat544/nhl-xg-model-player-analysis | 0 | none | 2026-09-23 | xG, off-topic |
| LonnyCox55/MSDS696_NHLExpectedGoalPrediction | 0 | none | 2024-05-03 | xG, one team |
| gboparai/nhl-xg-model | 0 | none | 2026-12-08 | xG pipeline; off-topic for game lines |
| DS-IFT6750-project-collaboration/Hockey-all-star-analytics | 0 | MIT | 2021-11-30 | EDA |
| micahp/legendarypicks | 2 | none | 2026-12-28 | Multi-sport product (code search hit, research/nhl dir not opened); README only |
| ceesartech/auspex | 0 | none | 2026-12-28 | Multi-sport platform (code search hit); README only |

Other code-search hits (not opened): ckujawa68/betting-model, timwuthenow/nhl-api-python-tests, unaveragetech/trulysporting, jayyjayyyy/Props-ai, abudnick8/prop-edge, rpdoody/hockey-predictions, skizzunni/HEHE, osvaldoalvarez0113-source/ODDX, mmfoodchicks/kalshi-betting-helper, srmcno/pm, pokeehokee/marketbot-research, x7gry5sxsd-bit/skin_monitor, colinfran/marketbots, caitlynrandels-del/oroboro-sports-launcher, bighauss/Sportsedge, Purple-Wraith/clairvoyance-backend. Multi-sport or off-topic by name; stars, license and push date not collected.
