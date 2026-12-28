# INVENTORY - MOD-27 comb (college basketball game lines), 2026-12-27

Stars / license (API field) / last push as returned by the helper. "Depth" = D (README plus at least one named evaluation file or results section read), S (metadata and first README page or search description only). Verdicts: PASS = nothing to borrow, IDEAS = idea-level borrow only, DIAG = diagnostic borrow, REJECT = doctrine or quality reject.

## Query record

Repo searches (14):
1. ncaab brier -> 0 results
2. ncaab log loss -> 0 results
3. college basketball brier -> 0 results
4. ncaab calibration -> ChristianVerdin/ncaab-analytics-case-studies
5. ncaab walk-forward -> quadm-research/ncaab-model-validation
6. ncaab CLV -> bettheover2020/ncaab-clv-tracker
7. march madness brier -> Felix-hash9898, hemanthreddyllm, mattgennarelli, Ishankasare
8. ncaab spread model -> Patw54, Tyler-Watts24
9. cbb efficiency model -> jriordan55, AlLSuMDatA
10. kenpom prediction -> 14 KenPom bracket repos (listed below)
11. college basketball closing line -> 0 results
12. ncaa basketball calibration -> Akuhn0608, ChristianVerdin, roni-altshuler, ColinDonahoe119
13. ncaab totals model -> Risky-Scout
14. college basketball expected calibration -> 0 results

Code searches (4 requested):
1. ncaab brier_score -> alexander-bain/bainluck, Vc9002/model-prediction, grdavis/college-basketball-elo, ChristianNonemaker/Lock-N-Key, JonathanBeck1/prediction-market-mispricing, bgoldman22-code/NCAAMBBModel, ai-automation-tools/edge-radar
2. ncaab walk_forward -> emets393/new-wagerproof (research/bball-odds/ncaab_*), Vc9002/model-prediction (scripts/ncaab_research/*, outputs/ncaab/ncaab_v7_research.md)
3. kenpom log_loss -> failed: GitHub HTTP 429 rate limit (shared account), not retried
4. college basketball closing line value -> failed: GitHub HTTP 429 rate limit (shared account), not retried

Note: the helper's repo-search output is cut to one description line of about 100 characters, and GitHub repo search ANDs terms, which is why queries 1-3, 11 and 14 returned nothing.

## Repos inspected in depth (D)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| ChristianVerdin/ncaab-analytics-case-studies | 0 | MIT | 2026-11-10 | DIAG | Best find. Market beats a KenPom-grade ratings model by 0.0056 Brier on 1,189 closing MLs; side-split calibration audit, line-move-toward-model test, early-season margin scale, conf-tournament rest effect. Private inputs, aggregates only; single author. |
| quadm-research/ncaab-model-validation | 0 | MIT (data CC BY 4.0) | 2026-08-05 | PASS | Clean frozen walk-forward on 43,326 games, margin MAE only, no market, no edge claim. Parity with our method. |
| JustusVermaakSkystrm/ncaa-hoops-predictor | 0 | none | 2026-06-17 | IDEAS | Spreads: no edge vs close (50% ATS, beat-close 41.5%). Totals: monotone edge ladder to 55.2% at |edge|>=8 on 2008-2021 SBRO lines (claim; no clustering, old market). Two-day-old repo. |
| Patw54/ModelingMarketInefficienciesInNCAABasketballSpreads | 0 | none | 2026-10-23 | REJECT | Market spread is a model input; MAE gain 0.02 pt; 187-113 policy chosen on the evaluation seasons, author discloses it. |
| mattgennarelli/bracket-brain | 0 | MIT | 2026-12-24 | PASS | Tournament only (1,134 games), in-sample headline admitted by the author; reproduce-every-number script is the only process note. |
| Akuhn0608/college-basketball-market-efficiency | 0 | none | 2026-06-17 | PASS | One season (2021-22) of closing MLs; exploratory 70-80% bucket +4.77% ROI, author says not a tradable edge. |
| grdavis/college-basketball-elo | 28 | MIT | 2026-12-27 | PASS (partial) | Maintained Elo with daily predictions; evaluation sections beyond the helper's read cap, ungraded. Not our model class. |
| Vc9002/model-prediction | 0 | none | 2026-12-26 | REJECT as engine; IDEAS from one note | Promotion gates deliberately removed, Polymarket execution. outputs/ncaab/ncaab_v7_research.md has a frozen-before-holdout challenger note and an early-season compression finding (slope 1.62 Nov, 1.43 Dec-Feb, 1.17 Mar). |
| bgoldman22-code/NCAAMBBModel | 0 | none | 2026-04-06 | PASS | README is a plan; ml/eval_ncaabb_spread.py is a generic evaluator with no market baseline. |

## Repos screened only (S)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| Ishankasare/march-mania-2026 | 0 | MIT | 2026-09-14 | PASS | Kaggle tournament Brier 0.1323 (claim), outcome-only. |
| hemanthreddyllm/march-madness-2026 | 0 | none | 2026-05-22 | PASS | Kaggle top 2% Brier 0.1229 (claim) vs 0.1097 winner; six-model stack, tournament only. |
| Felix-hash9898/ncaa-march-madness-2026 | 0 | none | 2026-08-02 | PASS | Kaggle tournament, description only. |
| roni-altshuler/march_madness_predictor | 0 | NOASSERTION | 2026-12-26 | PASS | Tournament archive; honest "not yet scored" and pre-tip-timestamp rule (we already hold it). |
| bettheover2020/ncaab-clv-tracker | 0 | none | 2026-12-28 | PASS | README is a title only (190 KB repo); cannot grade. Revisit if it grows. |
| Tyler-Watts24/NCAAB-Point-Spread_Predictor | 0 | none | 2025-01-08 | PASS | R spread predictor, stale, description only. |
| jriordan55/cbb_efficiency_model | 0 | none | 2025-03-11 | PASS | Shiny app, no evaluation visible. |
| AlLSuMDatA/cbb-pa | 1 | none | 2026-02-26 | PASS | Practice project, description only. |
| ColinDonahoe119/Basketball-in-game-win-prob | 1 | none | 2026-08-24 | PASS | In-game win probability (different market; see the live-WP rows), description only. |
| Risky-Scout/NCAAB-Pricing-Model | 0 | none | 2026-07-31 | PASS | Team-total player props, different market. |
| JonathanBeck1/prediction-market-mispricing | 1 | MIT | 2026-09-08 | PASS | Kalshi speaker-mention markets; live P&L -$16.40 over 1,115 bets by its own README. Not CBB lines. |
| alexander-bain/bainluck | 2 | MIT | 2026-12-28 | REJECT | Blends model, prediction markets and books by design (doctrine-incompatible); calibration report script only. |
| ai-automation-tools/edge-radar | 3 | MIT | 2026-12-17 | REJECT | Kalshi execution platform, multi-sport; not a model. |
| emets393/new-wagerproof | 0 | none | 2026-12-28 | PASS (unread) | Surfaced only by code-search filenames (research/bball-odds/ncaab_sides_model.py, ncaab_model_v2.py, ncaab_h1tt_model.py); metadata read, README and files not read. Candidate for a follow-up look. |
| ChristianNonemaker/Lock-N-Key | 0 | none | 2026-05-05 | PASS (unread) | Code-search hit dk_ncaab/analysis/models_outcome.py; README 404; not read. |

## KenPom sweep long tail (query 10; description only, all unlicensed unless noted, all tournament or bracket scripts, none grade against a market)

samolson0429/march-madness-prediction (0, none, 2026-07-01); hibbettkenneth/basketball-predictions (0, none, 2025-12-19); ncreeley20/march-madness (1, none, 2026-08-26); sammccain1/MarchMadness_Predictions (0, none, 2025-09-29); Jgoommen/winProbabilityCalculator (0, none, 2025-09-23); tonycao-tamu/march-madness-prediction (0, none, 2026-11-19); Jgoommen/winProbabilityCalculatorv2 (0, none, 2026-03-19); ShashSriv/2025MarchMadnessModel (1, MIT, 2025-10-09); gavin-bulthuis/March-Madness-Prediction (0, none, 2025-05-09); shisaacson2008-byte/march-madness-predictor (0, none, 2026-04-10); JustusVermaakSkystrm/ncaa-hoops-predictor (see above); mateusbehrend/CBB_Points_Predictor (0, none, 2025-04-20; player points props); robel-mulugeta/march-madness-model (1, none, 2026-02-18); ethangold3/March-Madness-Machine-Learning-Model-DSAC-Competition-GoldPom (0, none, 2024-03-21). Verdict for all: PASS (tournament or props, no market comparison, no walk-forward shown in the description).
