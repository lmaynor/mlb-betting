# Inventory - MOD-05 comb (NFL injury archiver, data foundations), 2026-12-27

All via the shared throttled helper (`comb_gh.py`), read-only. Stars, licence (API field) and last push as returned. "Depth" = inspected in depth (metadata, README, tree, named files); "seen" = result line only.

## Query record

Repo searches (6 returned results, 3 returned none or were empty):
1. nfl injury report
2. nfl injury archive (0 results)
3. nfl inactives
4. nfl injury scraper
5. nfl injury prediction
6. espn injuries nfl
7. nfl injury brier (0 results)
8. nflverse injuries
9. nfl injury point-in-time (0 results)

Code searches:
1. "injury report timestamp nfl" - returned, noise (no relevant hit)
2. "nfl inactives game day roster" - HTTP 503, no result
3. "nfl didNotPlay roster" - HTTP 429 (rate limit), not run
4. "captured_at injuries nfl" - HTTP 429 (rate limit), not run

Other reads: repo / readme / tree for 7 repos; extra files: nfl-questionable README (full), results/data_manifest.json; analyzer README (full) and docs/data_profile.md (head only); nflverse-injurybot README.

## Repos inspected in depth

| Repo | Stars | Licence | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| BenediktusFirstian/nfl-questionable | 0 | MIT | 2026-12-23 | Method template (downstream) | Season-split walk-forward, week-clustered bootstrap, log loss and Brier vs base rate and practice-table baselines, no market input; own caveats: final report only, no 2025 time stamps. Not a MOD-05 competitor. Metrics are README claims. |
| ryanosborne142980-cpu/nfl-injury-analyzer | 0 | MIT | 2026-11-30 | Process reference | SQL Server warehouse on nflverse; raw-layer manifest with sha256, inference_method column; no model, raw load not yet run per README. |
| comanjoh/kickoff-board | 0 | none | 2026-08-26 | Reject | Two-line README, one-file tree, no licence. |
| nflverse/nflverse-injurybot | 1 | NOASSERTION | 2026-11-28 | Reject | Posts current report to Bluesky; no raw archive. |
| ohri/nfl-injuries | 0 | MIT | 2025-12-20 | Reject | League-site scrape into SQL updates; no README; in-place, no capture history. |
| JaseZiv/NFL-Injuries | 1 | none | 2025-05-05 | Reject | prosportstransactions.com transaction scrape, different object, no licence. |
| stevopotpie/gridline | 1 | none | 2026-12-28 | Reject (doctrine) | Spread/total/props model blending the Vegas line, ATS records, factors chosen on test seasons (self-stated); no licence. |

## Repos seen only (one-line description, no depth read)

| Repo | Stars | Licence | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Dilligaf78/nfl_teamsite_injury_reports | 0 | MIT | 2025-11-13 | Seen, not opened | "pull injury reports from all team sites"; scraper, not an archive per description; not opened (inspection cut short). Any team-site scrape would need a ToS check. |
| sypher-eng/linefield | 0 | none | 2026-09-22 | Seen, not opened | Weekly NFL prop board with inactives and line shopping; product, no licence. |
| kevinlangan/FYP | 0 | none | 2019-01-27 | Reject | Old, no licence, NFL injury reports (student project). |
| ljvince/final-capstone | 0 | none | 2022-11-03 | Reject | Student capstone. |
| eej198317-hash/nfl-injury-report | 0 | none | 2025-09-25 | Reject | No description beyond a stub. |
| jmedley18/injury-reports | 0 | none | 2026-10-10 | Reject | Live multi-sport injury web app, no archive. |
| nahumsa/nfl-news-injury-report-extractor | 0 | none | 2026-01-06 | Reject | News extraction, no description. |
| jakesirkus/practice-report | 0 | none | 2026-12-28 | Reject | Practice/injury dashboard, live view. |
| gini007/NFLPlayerCovid19 | 0 | none | 2021-01-07 | Reject | COVID notebook, irrelevant. |
| taeshin11/sports-injury-board | 0 | none | 2026-04-21 | Reject | Multi-sport live board. |
| apulza/NFL-Injury-Database | 0 | none | 2025-12-02 | Reject | One-season (2024) report database, no point-in-time design visible. |
| jackfrantz/NFL-injury-prediction-and-analysis | 0 | none | 2024-02-23 | Reject | Physical-injury risk on play data; different problem. |
| nico-reyes888/NFL---fantasy---predictor | 0 | none | 2026-12-12 | Reject | Fantasy projection tool. |
| SovereignJoseph/NFL-vs-Turf-Injury-Risk-EDA | 0 | none | 2026-09-14 | Reject | Turf EDA. |
| PremPatel03/NFL-Predictor | 0 | none | 2026-12-27 | Reject | Win-probability pipeline; no injury archive. |
| brandonowens24/NFL-Injuries-Bayesian-Analysis | 0 | none | 2024-04-13 | Reject | Injury-rate analysis, different problem. |
| Ambush-AI/injury-watch | 0 | MIT | 2026-10-01 | Reject | Bot alerting Sleeper leagues on live injuries; no archive. |
| whansen2/nfl-score-predictor | 0 | MIT | 2026-12-23 | Reject | Score predictor with injury reports as features; not an archive. |
| m-hartstein/Northwestern-Team-3-NFLPA-Project | 0 | none | 2026-01-06 | Reject | Academic project. |
| dannvix/NflxMultiSubs | 1160 | NOASSERTION | 2023-03-04 | Reject | Netflix subtitle tool; "inactive" keyword collision. |
| ektedar/nfl-ia-checker | 0 | none | 2023-09-17 | Reject | Personal inactive checker, old. |
| raihan73/NFL-Injury-Scraper | 0 | none | 2025-03-24 | Reject | nbcsports browser extension scraper. |
| RachelMcNeely/nfl_data_scraper | 0 | none | 2020-11-10 | Reject | Old postgres store for scraped injuries. |
| premDelaprem/NFL-injury-prediction-and-analysis | 1 | MIT | 2024-02-01 | Reject | Physical injury prediction from play data; different problem. |
| CharishmaNagandla/nfl_injury_prediction | 0 | none | 2025-06-11 | Reject | Physical injury prediction. |
| kp-prajwal/nfl-injury-prediction | 0 | none | 2022-08-28 | Reject | Physical injury prediction. |
| kgourikrishna/NFL-Injury-Prediction | 0 | none | 2023-12-14 | Reject | Physical injury prediction. |
| AMStep12/NFL-Injury-Predictions | 0 | none | 2024-03-27 | Reject | Physical injury prediction. |
| solievans0828/nfl-injury-severity-prediction | 0 | none | 2026-02-27 | Reject | Injury severity, different problem. |
| OmarDiakhate/NFL-Injury-Prediction-Model | 0 | none | 2025-04-18 | Reject | Physical injury prediction. |
| hnm15/nfl-injury-prediction-capstone | 0 | none | 2026-07-20 | Reject | Player-safety capstone. |
| jyin16/NFL-player-Injury-Prediction | 0 | none | 2024-04-10 | Reject | Physical injury prediction. |
| alexmc808/nfl-injury-prediction-app | 0 | MIT | 2025-01-27 | Reject | AWS app for injury and recovery prediction. |
| RamonsArchive/ML_FootballInjuryPrediction | 0 | GPL-3.0 | 2025-12-04 | Reject | Turf and injury study. |
| gavink2026/gk-nfl-injury-prediction-nhsjs | 0 | none | 2026-07-22 | Reject | Injury risk from tracking data. |
| ericcrouse/NFL-Injury-Exploration | 0 | MIT | 2024-01-10 | Reject | Exploratory analysis. |
| Lagsuperstar2/Injury_Risk_Prediction | 0 | none | 2025-08-11 | Reject | Multi-sport workload injury risk. |
| davisdw/NFL_Penalty_Injury_-_Draft_Data_Prediction | 0 | none | 2024-03-18 | Reject | Irrelevant. |
| amufti12/NFL-Injury-Prediction-and-Risk-Analysis-System | 1 | none | 2026-01-25 | Reject | Capstone. |
| ucheegeonu94/nfl-predictor-app | 0 | none | 2026-10-14 | Reject | Live ESPN read, no history. |
| aj2ross80/nfl-game-prediction | 0 | MIT | 2026-10-05 | Reject | XGBoost vs the Vegas line; market comparison, no injury archive. |
| mgiancola9/nfl-predictions | 1 | none | 2025-12-15 | Reject | Spread and total ML, not relevant. |
| jmlaap/FF_MCP_proj | 0 | none | 2025-08-26 | Reject | Live ESPN injury fetch via MCP, no history. |
| Elro2200/nfl-comeback-ticker | 0 | none | 2026-12-23 | Reject | In-game comeback engine. |
| Mundo-Dolphins/dolphins-alerts | 0 | MIT | 2026-11-05 | Reject | Go alert blocks (Dolphins fan alerts). |
| Dkelley7/FrigginFantasy | 0 | none | 2026-10-16 | Reject | Fantasy app. |
| ChadPapineau/espn-fantasy-football-mcp | 1 | MIT | 2026-12-22 | Reject | Fantasy MCP server, live. |
| UsmanAsghar23/Fantasy | 0 | none | 2026-12-23 | Reject | Fantasy ranking. |
| JussCubs/nflverse-skill | 0 | none | 2026-02-08 | Reject | nflreadpy wrapper skill. |
| pipeworx-io/mcp-nflverse | 0 | MIT | 2026-11-09 | Reject | nflverse MCP wrapper, reads the same final-report file. |
| dylnwng/fantasy-edge-engine | 0 | none | 2026-10-21 | Reject | Fantasy waiver predictor. |
| firecrawl/benchmark-fantasy | 0 | MIT | 2026-10-20 | Reject | Agent data-retrieval benchmark. |
| BI-guru23/nfl-le-muscle-strains | 0 | MIT | 2026-11-09 | Reject | Medical-literature reproducibility, different problem. |

