# Inventory, MOD-51 comb (NFL anytime touchdown, WR/TE), 2026-12-27

Query surface: GitHub repo search and code search through the shared throttled cached helper (read-only). Stars, license (API field), and last push are as the API reported them on 2026-12-27. Verdict codes: DEEP = inspected in depth (README, tree, named files); LIGHT = README/metadata only; SEEN = seen in a result list only.

## Query record

Repo searches (14 of 14 budget), in order:

| # | Query | Results |
| --- | --- | --- |
| 1 | anytime touchdown prediction | mleopold2/td-edge-analytics |
| 2 | anytime touchdown brier | none |
| 3 | anytime td model | CHZN1/nfl-anytime-td-model, anthonygombos7-stack/NFL-TD-Model, davionboose23-crypto/endzone |
| 4 | touchdown scorer log loss | none |
| 5 | nfl touchdown prop model | dahmadi/TouchdownProphet, tyronne-os/great-lakes-v1 |
| 6 | nfl touchdown calibration | none |
| 7 | touchdown probability walk-forward | none |
| 8 | nfl receiving touchdown model | none |
| 9 | nfl td brier | none |
| 10 | expected touchdowns xtd nfl | none |
| 11 | red zone touchdown probability | jlclark26/Redzone_Efficiency_Study, skmakineni3/NFL-rezone-efficiency-analysis |
| 12 | nfl touchdown scorer prediction | AndyGiorgio/NFLTouchdownPredictions, nishmeh/nfl-touchdown-prediction-ml |
| 13 | anytime touchdown nflverse | anthonygombos7-stack/NFL-TD-Model |
| 14 | nfl wr te touchdown | none |

Code searches (4 of 4 budget):

| # | Query | Outcome |
| --- | --- | --- |
| 1 | anytime_td log_loss | 10 hits: NickAltstein/Propstein, ethanlee1276/App (2 files), AddversitY/coach, kevk2005/nflsim, k6iith/keifpicks, dmboynton56/sports-edge, Risky-Scout/nflprops (2 files), pknsubuga07/pl-forecast |
| 2 | anytime touchdown brier_score_loss | HTTP 429 from GitHub (rate limit), no result, not retried |
| 3 | touchdown calibration_curve nflverse | HTTP 429 from GitHub (rate limit), no result, not retried |
| 4 | expected touchdowns red zone targets logistic | HTTP 429 from GitHub (rate limit), no result, not retried |

Code searches 2 to 4 were all refused with HTTP 429 (shared account limit), so code search was swept once; treat it as thinly covered.

Files read (through the helper's `file` mode): Gombos README (full), LICENSE, research/experiments.md, data/model_report.json, research/market_check.py; endzone README (about 12,000 characters); CHZN1 README and training/train_td_model.py (first 9,000 characters); ethanlee1276/App engine/devigfit.py and engine/tdfeatures.py (first 3,500 and 4,500 characters); NickAltstein/Propstein README and src/td_backtest.py (first 4,500 characters); dmboynton56/sports-edge data-core/models/nfl_anytime_td_v1_metrics.json; k6iith/keifpicks models/anytime_td_v1.0.json; Risky-Scout/nflprops README, docs/READINESS_2026.md, src/nflprops/calibration/scoring.py (first characters); AddversitY/coach README and tools/accuracy_scorecard.py (first 3,000 characters); kevk2005/nflsim nfl-sim/src/nflsim/backtest.py (first 3,000 characters).

## Repos seen

| Repo | Stars | License (API) | Last push | Depth | Verdict | Reason |
| --- | --- | --- | --- | --- | --- | --- |
| anthonygombos7-stack/NFL-TD-Model | 0 | NOASSERTION (LICENSE file: all rights reserved, proprietary) | 2026-12-28 | DEEP | Ideas only (B3, negatives) | Closest construction (xTD, share x team expectation, teammate reallocation); walk-forward 2016-2026 with committed model_report and experiments log; BUT Vegas implied points as input (doctrine), selection on the evaluation across 10 variants, weak baselines, no published market comparison. |
| davionboose23-crypto/endzone | 0 | none | 2026-12-28 | DEEP | Process borrow (B3, B4, B5) | Game-clustered paired bootstrap on Brier and log loss, written adoption rule, knobs fit on earlier seasons; nulls published; but market implied points and Sleeper projection blended in (doctrine), subpopulation with a published projection only. |
| CHZN1/nfl-anytime-td-model | 0 | MIT | 2026-10-03 | DEEP | Pass | Honest temporal split (train 2021-23, select 2024, score 2025 once) but AUC and PR-AUC only, no Brier or log loss or calibration or market; point_spread and over_under as features; stale. |
| ethanlee1276/App | 1 | none | 2026-12-28 | DEEP | Ideas only (B1, B2) | devigfit (proportional vs power de-vig, out-of-sample) and tdfeatures (candidate-on-top, leave-one-season-out); DNP void note; model built on market implied totals; no committed results seen; no license. |
| NickAltstein/Propstein | 1 | Apache-2.0 | 2026-12-28 | DEEP | Pass | td_backtest is an expanding-window Brier/log loss/decile harness against a naive baseline only; implied team total from lines; README has no TD evaluation numbers. |
| dmboynton56/sports-edge | 0 | none | 2026-12-28 | DEEP | Pass | Nested calibration (fit on 2025 wk1-9, holdout wk10-18, n=2,683; log loss 0.4574, Brier 0.1457, ECE 0.0179) is clean but half a season, total_line is a feature, no market comparison. |
| k6iith/keifpicks | 0 | none | 2026-12-02 | DEEP | Reject | Brier 0.1301 and log loss 0.4159 on 21,598 samples with no stated split; home_spread and game_total features; empty README; unverifiable. |
| Risky-Scout/nflprops | 0 | NOASSERTION | 2026-12-24 | DEEP | No evidence | Ten-gate readiness plan (same-timestamp walk-forward vs no-vig market, OOF calibration, prospective freeze) but self-declared not publishable and no results; repo says it intends to be private. |
| AddversitY/coach | 0 | none | 2026-12-28 | DEEP | No TD evidence | Scorecard grades game lines against the no-vig close with sample type labelled per row; its prop part is stated in-sample. |
| kevk2005/nflsim | 0 | none | 2026-12-13 | DEEP | Out of scope | Game-outcome simulator, weekly walk-forward vs closing line as benchmark only; no TD props. |
| AndyGiorgio/NFLTouchdownPredictions | 0 | none | 2025-05-23 | LIGHT | Reject | R logistic on season totals and PFR red-zone stats, tracked bets weeks 13-18 of 2024; no metrics; bets on Vegas value. |
| nishmeh/nfl-touchdown-prediction-ml | 1 | none | 2026-01-10 | LIGHT | Reject | Scaffold; "next touchdown" from Polymarket and Kalshi trading data (trains on market data); headline accuracy "expected" ranges, no evidence. |
| tyronne-os/great-lakes-v1 | 0 | none | 2026-09-11 | LIGHT | Reject | Data lake and prop scanner; no README, no evaluation. |
| mleopold2/td-edge-analytics | 0 | none | 2026-12-23 | LIGHT | Reject | One-line README, three files. |
| dahmadi/TouchdownProphet | 0 | none | 2024-03-06 | LIGHT | Reject | 2024 course capstone on game outcomes; stale. |
| jlclark26/Redzone_Efficiency_Study | 0 | none | 2025-10-02 | LIGHT | Reject | Team drive TD probability and coaching decisions; not player level. |
| skmakineni3/NFL-rezone-efficiency-analysis | 0 | none | 2026-10-15 | LIGHT | Reject | 2024 red-zone play-level study (field position dominates; RF AUC 0.73 vs logistic 0.69); not player anytime TD, no walk-forward. |
| pknsubuga07/pl-forecast | not fetched | not fetched | not fetched | SEEN | Out of scope | Surfaced by code search on path model/props.py; appears to be a soccer (EPL) forecast; not opened. |
