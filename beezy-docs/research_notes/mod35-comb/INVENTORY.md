# Inventory - MOD-35 comb (2026-12-27)

Row: MOD-35 (mod-nhl-sog-v2-refinement-2). Tool: shared throttled cached GitHub helper (GET only). Stars and last-push are as the API reported on 2026-12-27. "None" license = no license (default copyright; ideas only).

## Query record

Repo searches (13):
1. nhl sog brier - 0 results
2. nhl sog log loss - 0 results
3. nhl shots on goal prediction - 1 result (LonnyCox55/MSDS696_NHLExpectedGoalPrediction)
4. nhl shots on goal calibration - 1 result (xline8/nhlprediction)
5. nhl sog walk-forward - 0 results
6. nhl player shots model - results cut at first 25 lines (billywallace/NHL, nat544/nhl-xg-model-player-analysis, Louie755/Top-25-NHL-player-impact-analysis, linry07/nhl-shot-quality-lab, more not read)
7. nhl sog model - 6 results
8. nhl shots prop model - 1 result (nicrocc6)
9. nhl player props - 20 results
10. nhl negative binomial shots - 0 results
11. hockey shots on goal ece - 0 results
12. nhl prop clv - 1 result (nicrocc6)
13. nhl sog backtest - 0 results

Code searches (3):
1. NegativeBinomial shots_on_goal nhl brier - 2 hits, both FHFHockey-dev/fhfhockey.com (a calculation-inventory document); not opened
2. nhl sog log_loss walk_forward - 5 hits: cooperross399/nhl-betting-lab, chadcaporaso-lgtm/NHL-Prediction-System (2 files), iamjpescobar/honestygfymodel, 41761707/EkstraBet; none opened
3. isotonic shots_on_goal nhl - hits include bgoldman22-code/RRMODEL (NHL_SOG_COMPREHENSIVE_AUDIT_REPORT.md; nhl-sog-calibrated-v2.mjs), majiayu000/claude-skill-registry-data, Brendanw1/goat-hockey; none opened (list was cut at first lines read)

Note: the metric-term repo searches (brier, log loss, walk-forward, ece, negative binomial, backtest) all returned zero repos. The domain-term and league-qualified searches carried the whole result.

## Repos inspected in depth (README and/or tree and/or named file)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| nicrocc6/NHL-SOG-Model | 0 | none | 2026-12-27 | Borrow idea (witness scorecard, level rescale); pass on adoption | Best forward-witness design: every priced prop graded vs FanDuel no-vig open and close; own scorecard (claim) 0.6831 vs close 0.6835 on 1,235 props, but keep-or-kill window (148 of 400) failing; picks use a 50/50 market blend (incompatible as model) |
| ejuntan/nhl-predictor | 0 | none found | 2026-12-26 | Pass; process affirmation | Game model + NegBin SOG props; clean walk-forward and freeze log; concedes the close is better; no market in SOG grading read |
| chrisShort32/nhl-sog-prediction | 1 | none | 2026-12-17 | Pass | Pipeline with blend weights from market lines; no log loss/Brier/ECE in README; over side paused for no edge |
| xline8/nhlprediction | 0 | MIT | 2026-12-19 | Pass (wrong market) | Team-level shots and game pricing; sealed seasons, golden-output test; grades only vs naive baseline |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | Reject as evidence; clamp idea only | Metrics measured on synthesized lines; training data private |
| rysohn/nhl-sog-model | 0 | none | 2026-11-10 | Reject | Team shots; no metrics |
| drburke-droid/nhl-sog-predictor | 0 | none | 2026-12-23 | Reject (unreadable) | No root README; tree only (ablation, clustering, MODEL_DOCUMENTATION); about 14 GB; possibly the unnamed repo from the Dec 3 comb (unestablished) |
| FatFockFrank888/nhl-propsbot | 0 | none | 2026-12-05 | Reject as model; ladder-fit idea | Blends model with market (weight 0.3); NegBin fit to one-sided ladder is a witness idea |
| mgiancola9/nhl-props | 1 | none | 2026-09-11 | Reject | Ingestion only, no model/eval; MoneyPuck data use ruled out |
| EdgeZoneHQ/nhl-sog-model | 0 | none | 2026-03-26 | Reject | 11 KB aggregator, no README |
| Luke-Fischer/beat-the-book-nhl | 0 | none | 2025-08-31 | Reject | Planned web app, no model results |

## Repos seen in search results, not inspected beyond the description

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| LonnyCox55/MSDS696_NHLExpectedGoalPrediction | 0 | none | 2024-05-03 | Reject | Student xG project, stale |
| billywallace/NHL | 0 | none | 2023-12-30 | Reject | Stale, logistic notebooks |
| nat544/nhl-xg-model-player-analysis | 0 | none | 2026-09-23 | Reject | xG finishing skill, not SOG props |
| Louie755/Top-25-NHL-player-impact-analysis | 0 | none | 2026-03-21 | Reject | Player impact analysis |
| WFord26/BetTrack | 21 | MIT | 2026-09-17 | Reject | MCP server for odds data, not a model |
| realMerijen777/nhl-player-props | 0 | none | 2026-12-27 | Reject | No description |
| eookodik/NHL-Player-Props | 0 | none | 2026-12-28 | Reject | No description |
| Ecolwell99/NHL-Player-Props, -Tool, -Tool-DEV- | 0 | none | 2026-05 to 2026-10 | Reject | No description |
| jviola1019/nhl-props | 0 | MIT | 2026-12-23 | Reject | Live prop monitor (Icewire), not graded model |
| nuahs3k/nhl-props-ai | 1 | none | 2025-10-09 | Reject | Edge calculator, stale |
| tommyydeanss/gameday-edge | 0 | none | 2026-12-28 | Reject | Edge board |
| Niloc17/prop-scout | 0 | none | 2026-05-31 | Reject | Multi-sport app |
| Kalaganoff/Nhl-props-beta | 0 | none | 2026-01-12 | Reject | Manual-lineup projection app |
| areeshprabhu/prop-tracker-showcase | 0 | none | 2026-12-21 | Reject | Prop showcase |
| eembach/nhl-prop-model-go | 0 | none | 2026-02-02 | Reject | Go prop model, no evaluation visible in description |
| proplineapi/propline-python | 1 | MIT | 2026-12-26 | Reject | API SDK |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | Reject | Multi-sport dashboard |
| slamfuture17-pixel/edgeline-fair | 0 | none | 2026-10-04 | Reject | Multi-sport PWA |
| Blackeinsteinine/simforge-dfs | 0 | none | 2026-12-23 | Reject | DFS tool |
| FHFHockey-dev/fhfhockey.com | not read | not read | not read | Not opened | Code-search hit; fantasy hockey site with a calculation inventory |
| bgoldman22-code/RRMODEL | not read | not read | not read | Not opened; candidate for a later look | Code-search hit: NHL SOG audit report and calibrated-v2 function |
| cooperross399/nhl-betting-lab, chadcaporaso-lgtm/NHL-Prediction-System, iamjpescobar/honestygfymodel, 41761707/EkstraBet, Brendanw1/goat-hockey | not read | not read | not read | Not opened | Code-search hits only |
