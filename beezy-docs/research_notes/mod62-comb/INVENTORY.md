# MOD-62 comb inventory (MLB starting-pitcher outs recorded)

Combed 2026-12-27 by a Sonnet 5.5 worker through the shared throttled, cached, read-only GitHub helper (GET only, nothing cloned, no repo owner contacted). Companion to REPORT.md.

## Query record

Repo searches (14 of 14 budget used). "Hits" is the count returned on page 1.

| # | Surface | Query | Hits | Note |
|---|---|---|---|---|
| 1 | repo | mlb pitcher outs | 13 | domain sweep; first three listed below are the relevant ones |
| 2 | repo | pitcher outs recorded | 1 | mahieth only |
| 3 | repo | pitcher outs prediction | 3 | ngrates, mahieth, TF-Baseball-prediction |
| 4 | repo | mlb pitcher outs brier | 0 | metric cross |
| 5 | repo | pitcher outs log loss | 0 | metric cross |
| 6 | repo | starter innings pitched model | 0 | long-form variant |
| 7 | repo | mlb innings pitched prediction | 0 | long-form variant |
| 8 | repo | pitcher outs prop | 0 | market vocabulary |
| 9 | repo | pitcher outs over under | 1 | at-bat-length-model (pitch counts, not outs) |
| 10 | repo | starting pitcher outs model | 1 | mahieth only |
| 11 | repo | mlb pitcher outs calibration | 0 | metric cross |
| 12 | repo | baseball pitcher workload hook | 0 | workload vocabulary |
| 13 | repo | mlb pitcher strikeout outs walk-forward | 0 | metric cross |
| 14 | repo | pitcher outs mlb stats api | 0 | data-source vocabulary |

Code/README searches (4 attempted, 2 returned results, 2 refused by GitHub with HTTP 429 rate-limit and not retried):

| # | Surface | Query | Result |
|---|---|---|---|
| C1 | code | pitcher outs recorded brier | 20 results, all noise except diamondhands, parlay-platform, sabr-jev (inspected) |
| C2 | code | outs recorded starting pitcher | 20 results, one relevant: betting-quant/MLB-Quant (README text). This is the only route by which the best find surfaced; no repo search above returned it. |
| C3 | code | pitcher_outs log_loss | rate limited (429), no result |
| C4 | code | pitcher outs distribution negative binomial | rate limited (429), no result |

Field note: six of the seven metric-term repo queries returned nothing. The public field for this market is thin, and the one serious entrant was found only through code/README search. Per the SKILL, domain-term repo search alone would have missed it.

## Repos inspected in depth (README plus tree and/or a named file)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| betting-quant/MLB-Quant | 0 | none (default copyright) | 2026-09-20 | BORROW IDEAS (reimplement only) | Same targets (outs, K, BF, pitches), Statcast 2021-2025, chronological validation, distribution selection, calibration audit, 2026 retrospective run. No market comparison. See REPORT.md section 2.1. |
| ngrates/mlb-pitcher-outs-prediction | 0 | none | 2025-10-14 | PASS | Student notebook, point regression (linear, random forest, XGBoost) on 2021-2024 season CSVs; README is the title only; no probabilities, no market. Notebook read to the helper's 12,000 character cap only. |
| mahieth/baseball-prediction-model | 0 | MIT | 2024-07-12 | PASS | 4 KB stub, README says "in development", started 2023. Nothing to read. |
| tzchia/pitcher-er-demo | 0 | none | 2026-06-03 | PASS (adjacent target) | Earned runs, not outs. Held-out results page only, source private. Claims MAE vs season-rate baseline and a +-1 ER "hit-rate"; LightGBM quantile (P10/P50/P90), shift(1) rolling features, walk-forward by season. 30 pitchers only, 3,223 starts: a hand-picked sample, not the population. Accuracy-style headline. |
| joshskkim/diamondhands | 1 | MIT | 2026-08-05 | PASS | Projection app (Spring Boot, Next.js, Python ingester); batter projections and EV% against sportsbook odds are in the README; the code-search hit was a types file. Not an outs model as far as the README shows. Compares to books for EV, so no model-purity value. |
| KirtKurt/parlay-platform | 1 | none | 2026-12-28 | REJECT | Production moneyline picker driven by The Odds API line movement (market-as-input, doctrine-incompatible). The matched file is a starter-profile data note (FIP, xFIP, CSW). No outs model. |
| harlanljones/sabr-jev | 0 | NOASSERTION (README badge says MIT) | 2026-09-22 | PASS | Season-card workbench with a "confidence latch"; its own Brier (0.28-0.31) is worse than the 0.25 baseline and it says so. Process-honest, but about season cards, not outs. License field and README badge disagree. |
| beaumackenzie/at-bat-length-model | 0 | none | 2022-07-12 | PASS | Per at-bat pitch-count over/under; 18 KB; stale. Not outs. |

## Repos seen in search results only (not opened beyond the list line)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| rishigundakaram/TF-Baseball-prediction | 0 | GPL-3.0 | 2022-09-02 | pass | Parafac low-rank decomposition of a baseball dataset; unrelated method; stale. |
| trygaanenson/mlb-pressure | 0 | none | 2025-10-02 | pass | Pitcher decisions under stakes; not a forecast. |
| trsadler/MLB-Scoreboard-LEDMatrix | 0 | none | 2026-08-06 | pass | LED scoreboard. |
| ejimenezperformance/ep-free-agent-physical-risk | 0 | none | 2026-10-20 | pass | Velocity null-result study; not outs. |
| LeeZee1/Retrosheet-pitcher-stats | 0 | none | 2016-02-19 | pass | Retrosheet FIP- SQL; stale. |
| aidaneichman/the-tell | 0 | MIT | 2026-12-02 | pass | Pitch sequencing study. |
| MarcusLJH17/strikeyouout | 0 | none | 2026-08-31 | pass | Pitch-arsenal matchup toy. |
| memeboi-jpg/project-perfect-game | 0 | none | 2026-09-11 | pass | Perfect-game probabilities, not starter outs. |
| ejimenezperformance/ep-projections | 0 | none | 2026-12-25 | pass (possible process read later) | Marcel plus Statcast season-level projection with an out-of-sample claim; season-level, not per-start outs. Not opened. |
| ZachGrammer/BattingAveragePredictor | 0 | none | 2024-02-17 | pass | Batted-ball hit vs out. |
| hyabroudy9/Trackman_Analysis | 0 | none | 2021-04-13 | pass | Interview exercise. |
| jswienton/hitters_bayesian_shrinkage | 0 | MIT | 2026-07-06 | pass | Hitter wOBA shrinkage, not pitchers. |
| rightside124/Diamond-Baseball | 0 | none | 2026-05-11 | pass | Game app. |
| chadwickbureau/chadwick | n/a | n/a | n/a | pass | Retrosheet tooling hit from code search; data utilities. |
| ~15 non-baseball code-search noise hits (word lists, vocab files) | n/a | n/a | n/a | reject | Matched the phrase "outs recorded" or "brier" in text files. |

Stars, license and last-push values are the GitHub API fields as returned by the helper on 2026-12-27; not independently re-checked.
