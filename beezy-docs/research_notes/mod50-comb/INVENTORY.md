# Inventory, MOD-50 comb (2026-12-27)

Tool: shared throttled GitHub helper (GET only). 13 repo searches, 4 code searches. Stars / license / last push from the API (search or repo metadata). License "none" = no license, default copyright.

## Query record

Repo searches (in order run):

| # | Query | Notes |
|---|---|---|
| 1 | nba blocks prediction | 2 hits, both junk |
| 2 | nba blocks model | 7 hits; produced NBABlockProbability, wingspan, proplab-mcp |
| 3 | nba player props brier | 0 hits |
| 4 | nba player props calibration | 9 hits |
| 5 | nba blocks negative binomial | 0 hits |
| 6 | nba props walk-forward | 13 hits |
| 7 | nba player props log loss | 0 hits |
| 8 | nba rim protection blocks | 0 hits |
| 9 | nba props negative binomial | 1 hit (Grady) |
| 10 | nba player props CLV | 2 hits |
| 11 | nba stats count model | 1 hit, junk |
| 12 | nba steals blocks prediction | 1 hit, junk |
| 13 | nba prop model ECE | 0 hits |

Code searches:

| # | Query | Notes |
|---|---|---|
| C1 | nba blocks negative binomial rim | junk (word lists, changelogs) |
| C2 | nba player props walk-forward brier | 20 hits; surfaced Model Room, SilverCrocus, SportsEdge, nba-ml-predictor, chalkpicks-pro, others |
| C3 | nba blocks per game model | junk |
| C4 | nba blocks over under | junk |

## Repos seen

Depth: D = README / evaluation docs + tree read; L = light (one named file or metadata); S = seen in search results only.

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| Mustafa-ibrar-prog/model-room | 1 | none | 2026-12-28 | D | Ideas (borrows 1-4) | Only public blocks pricer; market-free; frozen-holdout shape; but no market comparison, weak baseline, no rim features, no injury feed |
| GradyO21/Prop-EV-Calculator | 0 | none | 2026-12-24 | D | Pass; process notes | Points NB; blends market (doctrine-incompatible); candid small-gain reporting |
| letonny/nba-player-prop-prediction | 0 | MIT | 2026-11-28 | D | Reject | Hit-rate policy backtest on reused test data; no blocks |
| ron2k1/courtside-showcase | 0 | none | 2026-10-27 | D | Reject | Private source; ROI / hit rate; policy selected on own walk-forward |
| RonTonPeso/nba_alpha_prop | 0 | MIT | 2026-11-27 | D | Pass | PTS/REB/AST; Kalshi mid shown as gap; clean feature clock; no blocks |
| johnshun001/nba-props | 0 | none | 2026-09-09 | D | Pass | Disciplined, no results (one day of odds); no blocks |
| merrittocratic/nba-props | 0 | none | 2026-12-27 | D | Pass | Capture infra; no blocks market captured |
| Syrreall/nba-model | 0 | none | 2026-12-10 | D | Pass | Honest null vs closing line; props pts/reb/ast |
| omedakbari/nba-edge-model | 1 | none | 2026-12-09 | D | Pass | Game ratings + generic per-stat GBMs; README/tree only |
| gabrielotoole/nba-wingspan-ml | 0 | none | 2026-12-18 | D | Weak idea (borrow 5) | Wingspan predicts blocks season-level, 381 players, class project |
| rj7002/NBABlockProbability | 0 | none | 2025-10-13 | L | Unassessed | One notebook, README 404, notebook text unreadable |
| big-main/chalkpicks-pro | 2 | MIT | 2026-12-28 | L | Process only | Point-in-time ledger doc; states its own evaluator limits |
| SilverCrocus/NBA-props-Model | 2 | none | 2025-10-26 | L | Reject | PRA research summary, generic |
| ang87505-crypto/SportsEdge | 0 | none | 2026-12-28 | L | Reject | DFS paper-testing site |
| Amp2097/nba-ml-predictor | 0 | none | 2026-11-30 | L | Reject | Game prediction |
| Khavel/proplab-mcp | 0 | MIT | 2026-12-06 | S | Reject | "7-block model" is a scoring-block structure, not NBA blocks; MCP server |
| ghadfield32/context-is-not-information | 0 | none | 2026-10-02 | S | Reject | Daily and transition signals in NBA player forecasting; not blocks |
| jmeza44/NBA-Logistic-Regression-Model | 0 | none | 2021-06-30 | S | Reject | Game winner logistic regression, stale |
| dhruvubh/JordanPooleLogisticRegression | 0 | GPL-3.0 | 2024-11-17 | S | Reject | Single-player double-double logistic, stale |
| arjun37602/NBA_Prediction | 0 | none | 2024-01-24 | S | Reject | MVP classifier |
| jobertmallari19-ui/NBA | 0 | none | 2026-10-26 | S | Reject | HTML dump |
| LeSingh1/edge-nba | 0 | MIT | 2026-06-07 | S | Reject | Generic projection + isotonic + EV |
| Soskid107/nba-prop-engine | 0 | MIT | 2026-03-20 | S | Reject | Not inspected; multi-market, no blocks signal in description |
| sathwikkes/prizepicks-predictor | 0 | none | 2026-11-03 | S | Reject | PrizePicks tool |
| praveenpuviindran/propedge | 1 | MIT | 2026-03-16 | S | Reject | Pricing engine; README 404; tree showed calibration/backtest modules, not read |
| qacepicks/PropPulse-v1.3 | 0 | none | 2025-11-08 | S | Reject | EV engine, injury/matchup heuristics |
| rnsapountzis/nba-player-props-ml-pipeline | 1 | NOASSERTION | 2026-05-04 | S | Reject | Walk-forward ML pipeline, not inspected; generic |
| Harry-0507/player-props-platform | 0 | MIT | 2026-10-16 | S | Reject | NFL/NBA projections platform |
| Arxv15/NBA-Analytic-Pipeline | 0 | none | 2026-12-23 | S | Reject | XGBoost over/unders |
| vemana05/sports-prop-prediction-engine | 1 | none | 2026-11-13 | S | Reject | NBA/NFL calibrated engine, not inspected |
| Shrey6876/nba-quant-engine | 1 | MIT | 2026-05-19 | S | Reject | "64% win rate" headline |
| akshatg10104/prizepicks-ml | 0 | none | 2026-05-31 | S | Reject | PrizePicks pipeline |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none | 2026-07-22 | S | Reject | Trading bot |
| pstep03/nba-prop-model | 0 | none | 2026-05-02 | S | Reject | Generic projections |
| TarunKrishnan6/Apex_Court | 0 | none | 2026-10-15 | S | Reject | Parlay engine |
| OlisaAsielue/nba-player-props-model | 0 | none | 2026-11-07 | S | Reject | Points only |
| Absinthe-007/DK-Research-Bot | 0 | none | 2026-12-27 | S | Reject | DraftKings research bot, projected lines |
| ataolOzsu/NBA_FT_PRED | 0 | none | 2026-09-27 | S | Reject | 9-cat fantasy prediction |

Code-search paths seen without repo grade (S, rejected as irrelevant or out of scope): thizzmasta510/nfl-prop-app, Mustafa-ibrar-prog/model-room (graded above), jhastings843/fantasy-hub, Shyesilbas/nbaModelApp, walkerxavier496-prog/nba-twin-lab, arkndjl/website, isaaczheng2-droid/snap-judgment, jayyjayyyy/Props-ai, thelabpicks/thelab, derekj987/Stat-Seer (MLB), akilatrades/sports-market-maker, mak1017/skiiipicks, brockjohnsondata/brockjohnsondata.github.io, megansmithmath/megansmithmath.Github.io. Our own repo (lmaynor/mlb-betting) also surfaced in code search and is excluded. Dozens of unrelated word-list / changelog hits from C1, C3 and C4 omitted.
