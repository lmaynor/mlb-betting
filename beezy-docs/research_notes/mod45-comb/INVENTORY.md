# Inventory - MOD-45 anytime-TD GitHub comb (2026-12-27)

Read-only; nothing cloned, starred, forked, or posted; no owner contacted. Stars, license and last push are from the GitHub API through the shared helper (search results or repo metadata). "License: none" means the API license field was null (default copyright: ideas only). Dates are last push.

## 1. Query record

### Repo searches (14 run; queries within the 14-search budget)
| # | Query | Results |
|---|---|---|
| 1 | anytime touchdown | 5 |
| 2 | anytime td model | 3 |
| 3 | touchdown scorer brier | 0 |
| 4 | nfl touchdown log loss | 0 |
| 5 | nfl td prediction | 3 |
| 6 | touchdown probability nfl | 4 |
| 7 | nfl anytime td calibration | 1 |
| 8 | nfl touchdown walk-forward | 0 |
| 9 | td scorer prediction | 0 |
| 10 | nfl player props touchdown | 0 |
| 11 | nfl props brier | 0 |
| 12 | nfl touchdown expected | 2 |
| 13 | nfl td poisson | 0 |
| 14 | red zone touchdown model | 2 |

(Queries 1 and 2 were also executed once by an interrupted first attempt; the results are cached and identical, counted once.)

### Code searches (4 attempted)
| # | Query | Outcome |
|---|---|---|
| C1 | anytime_td brier_score_loss | no output (process terminated by the environment); not retried |
| C2 | anytime touchdown log_loss walk-forward | 15 hits, listed in section 2 |
| C3 | touchdown_probability calibration nflverse | 6 hits, listed in section 2 |
| C4 | anytime td expected calibration error | only unrelated word-list and vocabulary files (noise) |

### Other helper calls (not searches)
Repo metadata, README, tree, or named-file reads for the repos marked "inspected" below. Named files read: CHZN1 `grading/grade_predictions.py` (head) and `training/train_td_model.py` (first 12,000 chars); twin `LICENSE`, `data/model_report.json` (first 6,000 chars), `research/experiments.md` (first 9,000 chars), `research/market_check.py` (first 3,500 chars); Propstein `src/td_backtest.py` (first 6,000 chars); `rahulr-1006/nfl_2026` `docs/nfl_clv_case_study.md` (first 6,000 chars).

## 2. Every repo seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| anthonygombos7-stack/NFL-TD-Model | 0 | proprietary notice (API: NOASSERTION) | 2026-12-28 | in depth | Ideas only; doctrine-incompatible as a model | Construction twin of MOD-45; walk-forward log loss and Brier, honest experiments log; but Vegas-implied team budget, FanDuel prices in Top plays, no market comparison, all rights reserved |
| davionboose23-crypto/endzone | 0 | none | 2026-12-28 | in depth (README) | Ideas only; doctrine-incompatible as a model | Best published process (paired bootstrap, adoption rule, null candidate rounds, honest "does not beat Sleeper"); team budget from market implied points; blends third-party projection |
| CHZN1/nfl-anytime-td-model | 0 | MIT | 2026-10-03 | in depth (README, trainer head, grader head) | Pass | Leakage-aware split but AUC and PR-AUC only; no log loss, calibration, baseline or market; unclear whether spread and total are features |
| NickAltstein/Propstein | 1 | Apache-2.0 | 2026-12-28 | in depth (README, td_backtest.py head) | Pass | Harness shape equals ours (Brier, log loss, deciles, naive baseline); model and baseline use market implied totals; README is about a receipt ledger, not forecast strength |
| sports-data-hq/nfl-props-backtest | 0 | MIT | 2026-12-07 | README | Pass (not a model) | Honest descriptive 2025 closing-price study; 126 hindsight-picked players; one season |
| mochi-milk/NFL_TD_PREDICTION | 0 | none | 2026-11-23 | README | Reject | BigQuery ML learning project; README has an unfilled AUC placeholder; uses implied points |
| TransferSportal/TransferSportal | 0 | none | 2026-12-28 | metadata and tree (README 404 via API) | Not graded | Description says weekly picks locked before kickoff and never rewritten; app code and odds workflows; nothing to read for strength |
| mleopold2/td-edge-analytics | 0 | none | 2026-12-23 | README (one-line stub) | Reject | Created 2026-12-23, no content |
| RyanSavoia/NFL-anytime-TD-team-analysis | 0 | none | 2025-10-02 | metadata (README 404) | Reject | Team TD projections; no strength reporting visible; stale |
| RyanSavoia/Actual-Anytime-touchdown-final-tool | 0 | none | 2025-09-22 | search result only | Reject | Odds tool; stale |
| rahulr-1006/nfl_2026 | 0 | none | 2026-12-14 | one file | Not a TD model | CLV-first case study on game markets; negative-results discipline; unlicensed |
| Mustafa-ibrar-prog/model-room | 1 | none | 2026-12-28 | metadata | Not read | Code-search hit (nfl props backtest path); large unlicensed repo; no description |
| supremedean/PBP-data | 0 | none | 2026-12-28 | metadata | Not read | Code-search hit (first-TD backtest path); unlicensed; created 2026-12-24 |
| fredmoss01/NFL-win-probability | 0 | none | 2026-12-02 | search result | Reject | Game win probability, not a TD market |
| NoahKatzman2026/NFLBigDataBowl | 1 | Apache-2.0 | 2025-09-08 | search result | Reject | Tracking-data scouting UI; not anytime TD |
| skmakineni3/NFL-rezone-efficiency-analysis | 0 | none | 2026-10-15 | search result | Reject | Team red-zone study, no player scorer model |
| jlclark26/Redzone_Efficiency_Study | 0 | none | 2025-10-02 | search result | Reject | Drive-level red zone study |
| shanethakkar/fantasy-luck-2026 | 0 | MIT | 2026-11-17 | search result | Reject | Fantasy luck explorer, expected versus actual TDs; not a forecast model |
| ruben-chung/Projecting-NFL-WR-Touchdowns-using-Linear-Regression | 0 | none | 2026-07-14 | search result | Reject | Season-level WR TD regression; not per-game anytime TD |
| randykleckner/playerprop | n/a | n/a | n/a | code-hit path only (docs/simulation-lab.md) | Not read | Possible simulation lab; not opened |
| SalCacciatore/pro_football_analyzer | n/a | n/a | n/a | code-hit paths only (touchdown notebooks) | Not read | Notebooks; not opened |
| bighauss/Sportsedge | n/a | n/a | n/a | code-hit path only | Not read | Multi-market research test file |
| cev64/mlev, thelabpicks/thelab, k6iith/keifpicks, hudsondavis13/hjd-predictor, iamjpescobar/honestygfymodel, jeffbrokaw/brokaw-bets, wizard-ron17/dong-tool, kevinsigey/NFL_Predictor, kevinsigey/CFB_Predictor | n/a | n/a | n/a | code-hit paths only | Not read | Surfaced by code search C2; generic props or multi-sport tools; not opened (inspection budget spent on closer matches). wizard-ron17/dong-tool path names suggest a different sport |

## 3. Notes for a future sweep

- The anytime-TD field is new: most repos here did not exist before September 2026. A repeat sweep in a season would likely find more.
- Repo search ANDs terms; 7 of the 14 searches returned zero. The productive queries were the short ones: "anytime touchdown", "anytime td model", "nfl td prediction".
- The metric-term surface (brier, log loss, calibration) found nothing at repo level; strength reporting for this market surfaced only inside READMEs and report files, so code search and README reads carry the weight.
