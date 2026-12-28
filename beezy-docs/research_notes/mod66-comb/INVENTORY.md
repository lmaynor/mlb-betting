# Inventory - MOD-66 comb (public college game-model field), 2026-12-27

Companion to `REPORT.md`. Stars, license and last push are from the GitHub API fields as returned by the shared helper on 2026-12-27. "Depth" means metadata, README, tree and any named file read; no code was run or cloned. Metrics are README-level claims.

## Query record

Repo searches (12 run, budget 14):

| # | Query | Result |
|---|---|---|
| 1 | ncaab brier | 0 repos |
| 2 | college basketball log loss | 1 repo (AbhinavSE/PredictionWinningBasketBall) |
| 3 | ncaab walk-forward | 1 repo (quadm-research/ncaab-model-validation) |
| 4 | ncaab spread model | 2 repos (Patw54/..., Tyler-Watts24/...) |
| 5 | march madness brier | 4 repos (Felix-hash9898, hemanthreddyllm, mattgennarelli, Ishankasare) |
| 6 | college basketball calibration | 3 repos (Akuhn0608, ChristianVerdin, Kaczor594/cbb-dashboard) |
| 7 | ncaaf spread model | 0 repos |
| 8 | college football log loss | 2 repos (alexander-quang-phan soccer, prasidhshetty783-prog/cfb-predictor) |
| 9 | cbb closing line value | 0 repos |
| 10 | kenpom brier | 0 repos |
| 11 | college football win probability | 20 repos (mostly in-game play-by-play WP models; pregame ones noted below) |
| 12 | ncaaf brier | 0 repos |

Code searches (budget 4):

| # | Query | Result |
|---|---|---|
| 1 | ncaab brier_score_loss | 20 hits across 15 repos (listed below) |
| 2 | college basketball closing line | queued behind other workers on the shared helper; no result returned before this report was written |
| 3 | cfb walk-forward log_loss | same, no result before writing |
| 4 | ncaab devig calibration | same, no result before writing |

Other reads: metadata, README and tree for the in-depth repos; `summary.json` and `market.json` from Kaczor594/cbb-dashboard; `VARIANT_B_ROBUSTNESS_REPORT.md` and `LOOKAHEAD_MITIGATION_COMPLETE.md` from bgoldman22-code/NCAAMBBModel (3,800 chars each); a longer README read of Kaczor594/cbb-prediction-model and prasidhshetty783-prog/cfb-predictor.

## Repos inspected in depth

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---:|---|---|---|---|
| quadm-research/ncaab-model-validation | 0 | MIT | 2026-08-05 | Borrow (process, reference number) | Point-in-time features, 43,326 held-out games, date-clustered bootstrap, frozen spec; margin MAE only, no market baseline, no probability metrics |
| ChristianVerdin/ncaab-analytics-case-studies | 0 | MIT | 2026-11-10 | Borrow (grading discipline) | Murphy decomposition, segment calibration audit, market ahead of a ratings model by 0.0056 Brier (claim); single author, results CSVs not read |
| prasidhshetty783-prog/cfb-predictor | 1 | none | 2026-11-02 | Borrow (process, data hygiene); ideas only | 16 methods, 2014-2025 rolling-origin, 10,371 games, Vegas yardstick not a feature, trails it by 0.012 log loss (claim); no license |
| Kaczor594/cbb-dashboard | 0 | none | 2026-12-24 | Corroboration only | Data files show model Brier 0.1917 vs market 0.1830 on 4,240 games (2025-26); market source unnamed |
| Kaczor594/cbb-prediction-model | 0 | none (README: private, all rights reserved) | 2026-06-25 | Ideas only, nothing taken | XGBoost CBB model with Kalshi edge analysis; methodology and metrics files not read |
| Akuhn0608/college-basketball-market-efficiency | 0 | none | 2026-06-17 | Reference numbers only | 2021-22 NCAAB de-vigged close: 5,342 games, Brier 0.1793, log loss 0.5336, vig 3.70%; one season; not a model |
| Patw54/ModelingMarketInefficienciesInNCAABasketballSpreads | 0 | none | 2026-10-23 | Reject (market as input; selection on the evaluation) | Spread-residual XGBoost; MAE gain over market about 0.014-0.025 points; 62% "selected away" policy chosen on 2024-25 and touched 2026 |
| mattgennarelli/bracket-brain | 0 | MIT | 2026-12-24 | Pass | Tournament only; in-sample by its own statement; end-of-season ratings; no market comparison |
| bgoldman22-code/NCAAMBBModel | 0 | none | 2026-04-06 | Reject; keep as a contamination example | Claims +25.3% ROI on 1,154 bets for a market-input variant; its own docs concede season-end KenPom lookahead |

## Seen, shallow (metadata or search listing; not graded)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---:|---|---|---|---|
| teond1090/football-probs | 0 | MIT | 2026-09-25 | Not inspected beyond metadata | NFL and CFB probabilities vs sportsbook lines with backtesting; created and pushed 2026-09-25; worth a look in a later sweep |
| CamdenWade/College-Football-Bowl-Prediction-HUB | 0 | NOASSERTION | 2026-12-19 | Pass | README read: source-review repo, no data or models shipped; bowl forecasts frozen, unscored |
| AndriannaMitchell/football-predictor | 0 | MIT | 2026-12-27 | Pass for now; revisit | NFL + college walk-forward (two seasons or fewer), says itself it does not beat the market; created 2026-12-25 |
| ChristianNonemaker/Lock-N-Key | - | - | - | Seen via code search only | dk_ncaab/analysis/models_outcome.py; not opened |
| thanejohannsen/KalshiTradingBot | - | - | - | Seen via code search only | models/train_calibration_model.py; Kalshi bot; not opened |

## Seen in search listings, rejected on description

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---:|---|---|---|---|
| AbhinavSE/PredictionWinningBasketBall | 0 | none | 2020-06-01 | Reject | Stale student project |
| Tyler-Watts24/NCAAB-Point-Spread_Predictor | 0 | none | 2025-01-08 | Reject | R scraper-based spread predictor; no evaluation visible in description |
| Felix-hash9898/ncaa-march-madness-2026 | 0 | none | 2026-08-02 | Reject for this row | Kaggle March Mania entry; tournament only |
| hemanthreddyllm/march-madness-2026 | 0 | none | 2026-05-22 | Reject for this row | Kaggle entry, Brier 0.1229 claimed; tournament only, stacked models |
| Ishankasare/march-mania-2026 | 0 | MIT | 2026-09-14 | Reject for this row | Kaggle ensemble; tournament only |
| alexander-quang-phan/football-match-outcome-prediction | 0 | MIT | 2026-08-06 | Reject | Association football (soccer), not American college football |
| BlueSCar/predictor | 13 | none | 2017-12-21 | Reject | Neural-net CFB scores; abandoned |
| friscojosh/college_football_wp | 2 | none | 2019-05-30 | Reject | Play-level in-game win probability, not a pregame line model |
| mattmills49/CFBWinProbability | 2 | MIT | 2015-09-26 | Reject | In-game win probability, abandoned |
| carlislerainey/cfb | 0 | none | 2018-01-01 | Reject | Stale |
| rygeorge13-create/College-Football-Win-Probability | 0 | none | 2026-10-06 | Reject | No description; not opened |
| jcolquitt30/CollegeFootballForecastAIProject | 0 | none | 2021-12-04 | Reject | Stale student project |
| lneuendorf/cfb-win-probability | 0 | none | 2025-09-07 | Reject | Monte Carlo in-game win probability |
| JakesPizzaRolls/college-football-prediction-nn | 0 | none | 2026-10-30 | Reject | Neural net, Elo; no evaluation visible in the description; not opened |
| gustavocpfreitass/The_2_Point_Decision_App | 0 | none | 2026-11-30 | Reject | Decision tool, not a line model |
| Jeff-Hawkins/CFB-Win-Probability-Tracker-... | 0 | MIT | 2024-09-30 | Reject | Visualization of win probabilities |
| dylanvan1117/CFB-Win-Probability | 0 | none | 2026-04-25 | Reject | Play-by-play in-game XGBoost |
| SamV250/CollegeFootballDashboard | 0 | none | 2026-09-09 | Not inspected | Calibrated win probability and score dashboard for 2026-27; candidate for a later sweep |
| tylerIams/bowl_preds | 0 | none | 2018-12-16 | Reject | Stale |
| samkaminski/Sports-Analytics-and-Forecasting-System | 0 | none | 2025-12-27 | Reject | General NFL/CFB system; not opened |
| wbrannock/autosim2 | 0 | Apache-2.0 | 2020-03-29 | Reject | Season simulator that takes win probabilities as input |
| KevinSGarrett/BatteredAggieSyndrome | 0 | none | 2026-12-22 | Not inspected | CFB analytics platform; candidate for a later sweep |
| wwesleyhu/cfp-ml-predictor | 0 | none | 2026-12-22 | Reject for this row | Playoff bracket predictor |

## Code search hits (query 1), not opened except NCAAMBBModel

ChristianNonemaker/Lock-N-Key, bgoldman22-code/NCAAMBBModel (four files hit; two other doc files were read), terrydupree/glowing-octo-guacamole, jacknola/sports-data-platform, jeffbrokaw/brokaw-bets, thanejohannsen/KalshiTradingBot, eltonaguiar/findtorontoevents_antigravity.ca_FEB162026backup, goodingr/sports, tomadoni/SportsPredictor, josh6011/AI.royaley, forfexes/prop-hunter, trevmon28/CollegeBaseballAnalytics (baseball, not relevant), SamuelSchlesinger/march-madness-2026 (literature review file), wetnoodle235/WNBP_v3, theonealgo/underdogs-bet, theonealgo/predictionlab. Multi-sport trainers with no college-specific evaluation visible in the path names; not inspected.
