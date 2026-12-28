# Inventory, MOD-26 comb (2026-12-27)

All reads through the shared throttled cached GitHub helper (GET only). Stars, license and last push are the API values on 2026-12-27.

## Query record

Repo searches (12 distinct; 14 invocations, two repeated from cache). Results in brackets.
1. college basketball rebounds [5 hits; 2 relevant]
2. ncaa player props [6 hits; 3 relevant]
3. cbb player props [1 hit: cbb-originator]
4. college basketball props brier [0]
5. player rebounds prediction [12 hits, all NBA or generic]
6. ncaab prop calibration [0]
7. college basketball player stats model [0 recorded]
8. ncaab player rebounds [0]
9. ncaab walk-forward clv [0]
10. college basketball over under props [0]
11. ncaab prop log loss [0]
12. cbb rebounds poisson [1: CBB-Rebounds-Model-v1]

Code searches (2)
1. ncaab rebounds brier [20 hits, mostly NCAAB game-level; see list below]
2. college basketball player props calibration [20 hits, all word-list noise]

Reads beyond search: repo metadata + README for cbb-originator, CBB-Rebounds-Model-v1, NCAAB-Pricing-Model, Vc9002/model-prediction, jayyjayyyy/Props-ai, LeSingh1/edge-ncaaf; tree for the first three; files `docs/LOCKBOX_RESULT_2025_26.md`, `cbb_platform/prod/market_eval.py`, `cbb_platform/prod/consensus.py` (first 3,500 chars each, the last two) in cbb-originator.

## Repos inspected in depth

| repo | stars | license | last push | verdict | reason |
|---|---|---|---|---|---|
| Risky-Scout/cbb-originator | 0 | none | 2026-12-27 | Process borrow, no adoption | Only serious NCAAM props system (12 markets incl. REB, PMF, walk-forward, one-shot lockbox). Lockbox gates are vs naive baseline, not market. Its own audit claims no beat of de-vigged market (info slope 0.14 +- 0.13). Unlicensed: ideas only. |
| notsolomonpark/CBB-Rebounds-Model-v1 | 0 | MIT | 2025-01-03 | Reject | 4 KB R app, one-line README, no evaluation. |
| Risky-Scout/NCAAB-Pricing-Model | 0 | none | 2026-07-31 | Reject (empty) | Repo is empty (HTTP 409). |
| LeSingh1/edge-ncaaf | 0 | MIT | 2026-06-07 | Reject | NCAAF; synthesized lines; accuracy 93.8% is a flattering metric; no market. |
| jayyjayyyy/Props-ai | 0 | none | 2026-12-27 | Reject | Multi-sport app; market is a model input (doctrine flag); not CBB. |
| Vc9002/model-prediction | 0 | none | 2026-12-26 | Reject for this row | Game-level NCAAB and others, Polymarket ledger, "direct wiring" removes promotion gates. |

## Repos seen in search results only (not opened)

| repo | stars | license | last push | verdict | reason |
|---|---|---|---|---|---|
| mcgeec91/college-basketball | 1 | none | 2019-04-10 | Reject | 2019 tournament breakdown, stale. |
| ha2na14/College-Women-Basketball-Analysis | 0 | none | 2026-12-23 | Reject | Women's coaching dashboard (Oracle APEX), not props. |
| elioakley/NCAAB-SCORE-PREDICTOR | 0 | MIT | 2026-09-09 | Reject for this row | Team-level game simulator. |
| swift816/C-Programming-Scoring-System | 0 | none | 2023-04-19 | Reject | Unrelated. |
| rabbithops/the-bookie | 1 | MIT | 2026-09-11 | Reject | Discord bet tracker. |
| BelNaruto/basketball-api-nba | 1 | MIT | 2026-10-16 | Reject | Data API wrapper (NBA, WNBA, NCAA). |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | Reject | API profile. |
| conrad194/NBA_prediction | 0 | none | 2026-04-20 | Reject | NBA, other row. |
| jiehoonn/nba-player-predictions | 1 | none | 2025-12-11 | Reject | NBA. |
| conrad10100/nba-predictor | 0 | none | 2026-12-21 | Reject | NBA. |
| franciscomrato/NBA_Prediction_Model | 0 | MIT | 2026-08-02 | Reject for this row | NBA; "calibrated pipeline, backtested vs historical" claim; not opened. |
| arneshan/Player-Performance-Prediction-Using-Random-Forest | 0 | none | 2024-09-09 | Reject | Generic. |
| alessisheinman/NBA-Player-Prediction | 0 | none | 2025-11-28 | Reject | NBA. |
| Jean76er/player_performance_predictor | 0 | none | 2026-02-11 | Reject | Generic. |
| ElijahJeu/nba-rebound-prediction | 0 | none | 2026-09-30 | Reject | NBA. |
| nat544/nhl-xg-model-player-analysis | 0 | none | 2026-09-23 | Reject | NHL. |
| mikey2lee/NBA-Python-ML | 0 | none | 2026-02-04 | Reject | NBA. |
| nathanf36/nba-prop-ai | 0 | none | 2025-02-12 | Reject | NBA. |
| joemastro/NBA-Python-ML | 0 | none | 2026-02-03 | Reject | NBA duplicate. |
| NawalCode/nba-predictor | 0 | none | 2026-04-12 | Reject | NBA. |

## Code-search hit list, ncaab rebounds brier (repo, path; not opened, metadata not fetched)

cameronlaxton/SportsAssistantK7 (shared/sim_toolkit.py); phillbennett021423/CoDev_cloud (mobile/www/agent-ui/prop-model.js); Purple-Wraith/clairvoyance-backend (NCAAB.md); Vc9002/model-prediction (several NCAAB research and prereg docs); wdg3/march-madness-2026 (README.md); ethanlee1276/App (docs/CBB_PARITY.md); sharadrpatel/paperedge (README.md); jayyjayyyy/Props-ai (scripts/archive_fit.py, docs/HISTORY_WAREHOUSE.md); unimaginative-artist/SOMA; saiemgilani/Sports-Research-Papers; troxgb/-carolina-odds-edge; Risky-Scout/Risky-Scout.github.io; onjoroge1/ai-bet. Verdict: not graded; none surfaced as a college-basketball rebounds model by path name. A candidate for a later sweep: ethanlee1276/App (CBB_PARITY.md), wdg3/march-madness-2026 (game-level).
