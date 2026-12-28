# Inventory - MOD-64 comb (MLB batter Total Bases, Hits, Stolen Bases), run 2026-12-27

All queries went through the shared throttled read-only helper. Repo search ANDs terms. "Not inspected" means seen in a result list only.

## Query record

Repo searches (13 of 14 budget):

| # | Query | Result |
|---|---|---|
| 1 | mlb total bases prediction | 1 repo (prosync-mlb-analytics) |
| 2 | mlb batter hits model | 3 repos (BaeBall, Bayesian-Statistics-Lab/..., MLBSprayChartPredict) |
| 3 | mlb stolen base prediction | 1 repo (Stolen-Base-Prediction) |
| 4 | mlb batter props brier | 0 |
| 5 | mlb player props log loss | 0 |
| 6 | mlb hits prop calibration | 0 |
| 7 | mlb total bases calibration | 1 repo (prosync again) |
| 8 | statcast batter hits prediction | 0 |
| 9 | mlb prop betting walk-forward | 0 |
| 10 | stolen base attempt model | 4 repos (Waleed, bergie75, brettloy, one junk script repo) |
| 11 | mlb props clv | 1 repo (gstoke8/mlb-props) |
| 12 | baseball batter prop model | 0 |
| 13 | mlb player props prediction | 4 repos (true-edge-sports, edgeline-fair, MLB-SYSTEM-ig-montecarlopicks, CamCCM) |

Code searches (4 of 4 budget used or attempted; 1 returned results):

| # | Query | Result |
|---|---|---|
| C1 | total_bases brier mlb | 20 hits across gametimepicks (several audit/recalibration/research files), SharkEdge (3 files), Nimadamus.github.io, sportsdataverse-py, ethanlee1276/App, thomascp2/SportsPredictor |
| C2 | stolen base probability statcast brier | GitHub 503 (too many shards failed); not retried |
| C3 | batter hits poisson mlb | GitHub 429 rate limit (retry after about 354 s); not retried |
| C4 | mlb props walk-forward calibration | queued behind C3, not completed (stopped by me; counts as attempted, no result) |

The code-search surface was only half-available; the Hits Poisson and walk-forward calibration phrasings are the main gap. A later sweep should rerun C2 to C4.

## Repos seen

Depth: D = read beyond README (named files), R = metadata + README + tree, L = list result only.

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| yashwantbalaji3/gametimepicks | 0 | MIT | 2026-12-28 | D | Process borrow only | Preregistered, validation-selected, score-once Brier vs de-vigged market on batter hits / TB / H+R+RBI / K; its own verdict is a null (loses to market 0 of 3 sub-windows; TB DISABLE_PREDICTION); one 2026 window, small n |
| ethanlee1276/App | 1 | none | 2026-12-28 | D | Prior only | Candid self-audit (ECE 0.078, side split, lineup-timing leak); baseline is the line, not a de-vigged price; claims only; no license |
| gstoke8/mlb-props | 0 | none | 2026-07-05 | D | Reject as model | 70/30 market blend (doctrine-incompatible); ECE computed on placed bets only; walk-forward option present; CLV tracked |
| reelkixmedia/prosync-mlb-analytics | 0 | none | 2026-11-16 | D | Prior only | HR / 1.5+ TB slip ranker; lift and hit-rate metrics, no Brier or market baseline; exp_pa finding is a claim on 35 nights |
| thomascp2/SportsPredictor | 1 | none | 2026-08-08 | D | Reject | Accuracy headline, 60/40 ML-stat blend, phantom model arms; NHL/NBA focus with an MLB plan stub |
| steveo1287/SharkEdge | 2 | none | 2026-08-18 | D (one file) | Reject | Generic backtest-report builder, no results, no market baseline |
| Nimadamus/nimadamus.github.io | 0 | none | 2026-12-28 | D (one file) | Reject | Per-player 60/40 recency normal-tail TB baseline; Brier by market and line; no market comparison read |
| Waleed-Almousa/Stolen-Base-Prediction | 1 | none | 2024-05-12 | R | Reject | Random forest on attempt success; 88% accuracy / 97% precision claims on an imbalanced label |
| bergie75/stolen-base-analysis | 0 | none | 2023-01-20 | R | Reject | Boosted-tree ensemble with bootstrap for imbalance; no market, no calibration read |
| brettloy/Stolen_Base_Tracking_Analytics_and_Visuals | 0 | none | 2026-10-05 | R | Reject | MiLB tracking-data features we do not have; logistic Safe%; broadcast graphics |
| joseph-bae/BaeBall | 0 | MIT | 2022-09-06 | R | Reject | Abandoned 2022 batter-hits notebooks, no evaluation read |
| CamCCM/mlb-analysis-prediction-model | 0 | none | 2026-10-04 | R | Reject | Web app; EV against a game-log model; no evaluation read |
| companygondu-cyber/MLB-SYSTEM-ig-montecarlopicks | 1 | none | 2026-07-11 | R | Reject | Game-level ensemble; committed databases; README is two steps and a backtest command |
| slamfuture17-pixel/edgeline-fair | 0 | none | 2026-10-04 | R | Reject | Blends with the de-vigged market (doctrine-incompatible); multi-sport app |
| Bayesian-Statistics-Lab/MLB-Batter-Pitcher-Hit-Probability | 0 | none | 2026-11-28 | R | Reject | Empty repository (API size 0, HTTP 409 on tree) |
| jordanwong38-hub/true-edge-sports | 0 | none | 2026-03-30 | L | Not inspected | Dashboard description only |
| chrisjackson4256/MLBSprayChartPredict | 0 | none | 2019-09-23 | L | Not inspected | Spray-chart direction predictor, 2019 |
| sportsdataverse/sportsdataverse-py | not looked up | not looked up | not looked up | L | Not inspected | Data-access library surfaced by code search (hitting constants file) |
| Pa1ntex/Classic-Gui---Saktkia51-Script-op- | 12 | none | 2022-01-27 | L | Reject | Unrelated script repo matched on the word steal |
