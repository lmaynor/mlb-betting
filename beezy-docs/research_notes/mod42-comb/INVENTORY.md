# Inventory: MOD-42 (nhl-points-thick) comb, 2026-12-27

Read-only, via the shared throttled cached helper (comb_gh.py). No clone, no owner contact. "Inspected" means metadata plus README plus tree, and any named file listed in REPORT.md. Stars and dates are the API values at read time; performance statements are claims.

## Query record

Repo searches (14):
1. nhl player points: 20 results
2. nhl points prediction: 3
3. nhl player props: 20
4. nhl points brier: 0
5. nhl points log loss: 0
6. nhl player points calibration: 0
7. hockey points model: 6
8. nhl assists goals model: 0
9. nhl anytime point: 0
10. nhl props walk-forward: 1
11. nhl player props CLV: 0
12. nhl poisson points: 0
13. nhl negative binomial: 0
14. nhl prop betting model: 3

Code searches (4 attempted, 2 returned):
- C1 "nhl points brier": returned hits (first ~10 listed below)
- C2 "nhl player points log_loss": returned hits (first ~10 listed below)
- C3 "NegativeBinomial nhl points": HTTP 429 rate limit, no result
- C4 "nhl props calibration": HTTP 429 rate limit, no result

## Inspected in depth (10)

| Repo | Stars | License (API) | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| cooperross399/nhl-betting-lab | 0 | none | 2026-12-27 | Borrow ideas (2) | Honest negative result incl. points -4.4% over 6,194 wagers (claim); ice-time calibration and hindsight-TOI lesson; no license so reimplement only |
| mgiancola9/nhl-props | 1 | none | 2026-09-11 | Pass | has_point XGBoost + isotonic, by-season walk-forward, no published results, MoneyPuck features (ruled out), leakage of mp_ join unverified |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | Reject | 15.2M synthesized lines, accuracy/log-loss lift on synthetic data, no market comparison |
| eembach/nhl-prop-model-go | 0 | none (README says MIT, no LICENSE file) | 2026-02-02 | Pass | Poisson-Binomial mixture and scenario correlations asserted, no results |
| micahp/legendarypicks | 2 | none | 2026-12-28 | Process reading only | Team-scoring NHL track; documents "no price-based test" for player props; null results as entries |
| FatFockFrank888/nhl-propsbot | 0 | none | 2026-12-05 | Pass as model | SOG only, market-fed fair value (Pinnacle/Bovada), doctrine-incompatible |
| noiseux1523/NHL-Player-Projection | 3 | none | 2021-10-04 | Reject | Season-total points, notebooks, no evaluation numbers |
| RileyZurrin/NHL-Points-Predictor | 0 | none | 2025-03-23 | Reject | Season-total RMSE only, one season |
| jviola1019/nhl-props | 0 | MIT | 2026-12-23 | Reject | Monitor UI, no model evaluation |
| gruberb/fantasy-puck | 0 | none | 2026-10-01 | Reject for row | Fantasy app, goals+assists race Monte Carlo; docs not read in full |

## Repos seen in search results, not inspected (reasons from name/description only)

| Repo | Stars | License | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| dufaultc/NHL_Points_Modelling | 0 | none | 2021-01-04 | Skip | XGBoost points/game from NHL API, stale, no metrics visible |
| priscilla-arinze/Leading-NHL-Player-Points | 0 | none | 2022-08-28 | Skip | Lookup tool |
| rhstephens/nhl-effective-points | 0 | none | 2020-01-10 | Skip | Stats metric, stale |
| MDCaps1983/HockeyAnalytics | 0 | none | 2026-10-29 | Skip | Player stats and context, not a model per description |
| kellytodhunter/nhl-player-value | 1 | none | 2026-07-08 | Skip | Salary value analysis |
| xloffree/nhl_points_predictor_model | 0 | none | 2021-12-31 | Skip | Season-total linear regression |
| xtheredshirtx/fanduel-player-data | 2 | none | 2026-12-27 | Skip | Data dump with fantasy points |
| Spauldo11/nhl_points_predictor | 0 | none | 2026-08-04 | Skip | Keras points predictor, no evaluation visible from description |
| SamTusick/NHL-Web-Scraping | 0 | none | 2026-01-09 | Skip | Scraper |
| Braveheart4life/NHL_Players_-tats_2021_2022 | 0 | none | 2022-09-14 | Skip | Visualization |
| SimonSchmitke/NHL-Clutch-Players | 0 | none | 2019-06-07 | Skip | Graphs |
| almzlm/NHLPlayerStatistics | 0 | none | 2023-05-22 | Skip | Visualization |
| FLAV10/Player_Distribution | 0 | none | 2021-01-11 | Skip | Plot script |
| HeyHarry3636/NHLPlayerPool_gs | 0 | MIT | 2017-03-10 | Skip | Pool spreadsheet |
| scottwdavis/nhl-2026-27-pace-graph | 0 | none | 2026-12-27 | Skip | Pace graph |
| vineetsagar23/Game-On-NHL-Players-Stats-Dashboard | 1 | none | 2023-03-18 | Skip | Dashboard |
| ryanamatt/NHL-Statistics | 0 | none | 2026-01-06 | Skip | Season-total ML projection |
| benmackle/All-Time-NHL-points-by-number-of-games-played | 0 | none | 2025-11-19 | Skip | Visualization |
| KeithWyatt/Hockey-Predictions | 1 | none | 2017-03-11 | Skip | Stale, season-next points |
| liamtkehoe/nhl-pickem | 0 | none | 2026-12-01 | Skip | Pick'em game |
| WFord26/BetTrack | 21 | MIT | 2026-09-17 | Skip | Odds MCP server, not a model |
| realMerijen777/nhl-player-props | 0 | none | 2026-12-27 | Skip | No description |
| eookodik/NHL-Player-Props | 0 | none | 2026-12-28 | Skip | No description |
| Ecolwell99/NHL-Player-Props (+ -Tool, -Tool-DEV-) | 0 | none | 2026-05-14 / 2026-10-07 | Skip | No description (three repos) |
| nuahs3k/nhl-props-ai | 1 | none | 2025-10-09 | Skip | Uses sportsbook odds in the edge calc; AI props |
| tommyydeanss/gameday-edge | 0 | none | 2026-12-28 | Skip | Edge board |
| Niloc17/prop-scout | 0 | none | 2026-05-31 | Skip | Replit app |
| Kalaganoff/Nhl-props-beta | 0 | none | 2026-01-12 | Skip | Manual projection app |
| areeshprabhu/prop-tracker-showcase | 0 | none | 2026-12-21 | Skip | Props explorer |
| proplineapi/propline-python | 1 | MIT | 2026-12-26 | Skip | API SDK |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | Skip | Dashboard; multi-sport |
| slamfuture17-pixel/edgeline-fair | 0 | none | 2026-10-04 | Skip | PWA |
| Blackeinsteinine/simforge-dfs | 0 | none | 2026-12-23 | Skip | DFS tool |
| ijif15/NHL-Points-Projection-Model | 0 | none | 2024-11-05 | Skip | Hockey-Reference table, season projection |
| anhktrinh/yahoo-fantasy-hockey-pool | 0 | none | 2022-01-31 | Skip | Fantasy NN |
| AbrahamBlitzer/hockey-project | 0 | none | 2026-07-10 | Skip | R regression on 5v5 |
| wbp318/cfb_soccer_nhl_2026_2027 | 0 | NOASSERTION | 2026-10-04 | Skip | Multi-sport comparison vs DraftKings |
| ladams1204/SportsBookEdge | 0 | none | 2026-04-19 | Skip | NBA/NHL prop model, no description detail |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | Skip | API profile |
| Robertpm0/..., McMabee/CreaseTrack | 0 | MIT / Apache-2.0 | 2024 / 2026 | Skip | Computer vision, not relevant |

## Code-search hits (not inspected unless listed above)

C1: choomah-gif/Jerry-feed, aiellosalvatore162-bot/ANALISI-STATITICA-PRO, micahp/legendarypicks (3 docs; inspected above), shawn14/nfl-betting-system, IAM-ZeroTrustRon/MultiSportPredict, emilyfehr99/Automated-Post-Game-Reports, derekj987/Stat-Seer (team game model). Not inspected: team-level or other-sport.
C2: tjolmo/bardown-iq, sportsdataverse/sportsdataverse-py (NHL prediction constants), nhl94dotcom/NHL94MatchViewer, cameronlaxton/SportsAssistantK7, gruberb/fantasy-puck (inspected above), cooperross399/nhl-betting-lab (inspected above), rikko1012/grader. Not inspected: unrelated or generic.
