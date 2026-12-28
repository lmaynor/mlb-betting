# Inventory: MOD-31 comb (NHL player points and assists props), 2026-12-27

Method: shared throttled cached GitHub helper, GET only. Stars, license, and last push are the API fields at query time (search-result metadata or repo metadata). "Depth" = README and tree read (plus named files where noted); "meta" = search-result metadata and description only.

## Query record

### Repo searches (14)
| # | Query | Results |
|---|---|---|
| 1 | nhl points prediction | 3 (noiseux1523/NHL-Player-Projection, KeithWyatt/Hockey-Predictions, liamtkehoe/nhl-pickem) |
| 2 | nhl player points brier | 0 |
| 3 | nhl assists prediction | 0 |
| 4 | nhl player props log loss | 0 |
| 5 | nhl expected goals shot model | 12 (xG repos, see table) |
| 6 | nhl assists model | 0 |
| 7 | nhl points log loss | 0 |
| 8 | hockey player props model | 0 |
| 9 | nhl player props calibration | 1 (LeSingh1/edge-nhl) |
| 10 | nhl xg shot quality model | 0 (the xG repos were already surfaced by #5) |
| 11 | nhl anytime goalscorer model | 0 |
| 12 | nhl props CLV | 1 (nicrocc6/NHL-SOG-Model) |
| 13 | nhl points walk-forward | 0 |
| 14 | hockey points prediction brier | 0 |

Note: query 2 and 10 and 11 also ran once more through a second script after the first was stopped; cached results were reused (no extra search budget counted).

### Code searches (4, all completed)
| # | Query | Result |
|---|---|---|
| 1 | nhl player points probability calibration | noise (vocabulary word lists); surfaced sevans70-web/Sach-Sports-Dashboard (pages/nhl.py) and alexander-bain/bainluck (CALIBRATION-SCORECARD.md) |
| 2 | hockey assists poisson negative binomial | surfaced alexistats/hockey_model (src/hockey/model/multi.py), slackworks/hockey-model (docs/design/player-forecasts.md), sebChevre/hockey-ia (hockeyai/engine.py), griffinmacnaughtan/powerplai (PROMPT.md), ethanlee1276/App (engine/proplive.py), jhrcook/tidy-tuesday (2020 hockey goals R markdown), sportsdataverse/sportsdataverse-py (docs); rest noise (word lists) |
| 3 | nhl points brier score | 0 |
| 4 | nhl props de-vig walk-forward | 0 |

## Repos seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| slackworks/hockey-model | 0 | none | 2026-12-27 | depth (README, tree, 7 design/research docs) | WATCH, borrow ideas (top borrows 1, 2, 5, 7) | Closest peer in method: formal pre-registered harness, assists/goals/points designs, honest negative game-line result vs DraftKings; uses MoneyPuck inputs in places; no license; found only via code search |
| rbtgorman/hockey_hacks | 0 | MIT | 2026-12-27 | depth (README, tree, FINDINGS.md) | WATCH, borrow checks | Leak-audited xG pipeline, season-forward split, no market, no props; five small checks borrowed |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | depth (README, tree) | reject | Synthesized lines, 92.3% accuracy headline, constant-rate baseline, private training data |
| nicrocc6/NHL-SOG-Model | 0 | none | 2026-12-27 | depth (README, metadata) | process confirmation | SOG not points; blends with market (doctrine flag); reports +6.3% ROI at -2.8% CLV; belongs to the SOG row |
| nat544/nhl-xg-model-player-analysis | 0 | none | 2026-09-23 | depth (README, tree) | confirmation only | Sound OOF finishing-skill method, one 60-day window, no market |
| alexistats/hockey_model | 0 | none | 2026-10-07 | depth (README, tree, model-card.md) | process borrow (PIT view) | Season-total fantasy projections, n = 39, held-out season coverage and PIT; no market |
| RanvirDhesi/nhl-xg-model | 0 | MIT | 2026-04-11 | depth (README, tree) | reject | No code shipped, 5-fold random CV over 19 seasons, MoneyPuck benchmarks |
| chrischoi7/nhl-shots | 0 | none | 2026-12-22 | depth (README, metadata) | reject as source, leak pattern noted | MoneyPuck data (excluded by our rules); good self-audit of penalty-clock leak |
| JoeFoes/nhl-xg-model | 0 | none | 2026-12-21 | depth (README, metadata) | reject | Learning project, MoneyPuck data, random split in one season |
| sports-data-hq/nhl-xg-model | 0 | MIT | 2026-11-17 | depth (README, metadata) | reject | 6 KB promotional demo, one team, logistic on distance and angle |
| noiseux1523/NHL-Player-Projection | 3 | none | 2021-10-04 | depth (README, tree) | reject | Stale, notebooks, no metrics, fantasy pool |
| alexander-bain/bainluck | 2 | MIT | 2026-12-28 | light (metadata, one scorecard file) | reject | Prediction-market calibration platform, not NHL; code-search noise |
| sevans70-web/Sach-Sports-Dashboard | 0 | none | 2026-11-28 | light (metadata, one page header) | reject | MLB dashboard with an NHL page; UI code, no model evidence |
| sportsdataverse/sportsdataverse-py | 141 | MIT | 2026-12-28 | meta | not applicable | Data and utility package (NHL xG calculators among 100+ leagues); a data/tooling library, not a props model; not read |
| KeithWyatt/Hockey-Predictions | 1 | none | 2017-03-11 | meta | reject | 2017, clustering and neural net for next-season points |
| liamtkehoe/nhl-pickem | 0 | none | 2026-12-01 | meta | reject | Season-long friends' pick'em game |
| akshay-ghosh/hockey_expected_goals_ML_model | 0 | none | 2023-08-29 | meta | reject | Hobby xG, stale |
| J-Tomlon/NHL-Xgoal | 0 | none | 2025-08-25 | meta | reject | Hobby xG |
| BenReed29/xG-Model | 0 | MIT | 2026-10-08 | meta | reject | Logistic xG on MoneyPuck data (excluded source) |
| akshay-ghosh/expected_goals_neural_network_2024 | 0 | none | 2024-09-19 | meta | reject | Hobby xG neural net |
| linry07/nhl-shot-quality-lab | 0 | MIT | 2026-12-24 | meta | reject | Interactive xG exploration app |
| qmaclean/NHL_project | 0 | none | 2020-04-13 | meta | reject | Stale xG |
| ap001AP/NHL-Shot-Data-API | 0 | MIT | 2026-09-17 | meta | reject | xG served through a FastAPI app; engineering demo |
| AbrahamBlitzer/hockey-project | 0 | none | 2026-07-10 | meta | reject | 5v5 skater linear regression in R, descriptive |
| sebChevre/hockey-ia | n/a | n/a | n/a | meta (code search hit) | not inspected | engine.py hit only; not examined (outside the depth budget; low prior from the name) |
| griffinmacnaughtan/powerplai | n/a | n/a | n/a | meta (code search hit) | not inspected | PROMPT.md hit only; not examined |
| ethanlee1276/App | n/a | n/a | n/a | meta (code search hit) | not inspected | engine/proplive.py hit only; possibly a props app; not examined (flag for a future sweep) |
| jhrcook/tidy-tuesday | n/a | n/a | n/a | meta (code search hit) | reject | 2020 TidyTuesday hockey-goals notebook, off-topic |
