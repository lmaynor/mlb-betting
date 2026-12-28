# INVENTORY: MOD-01 comb (2026-12-27)

Stars, license (GitHub API field, null = none = default copyright), last push as returned by the helper. "Depth" = README and/or tree read; "meta" = listing/metadata only.

## Query record

Repo searches (8 of 14):
1. nhl saves prediction (1 result)
2. nhl goalie saves brier (0 results)
3. nhl player props model (5 results; first page)
4. nhl anytime goal model (2 results)
5. training serving skew (20 results; first page)
6. model serving parity test (3 results)
7. nhl goalie saves model (4 results)
8. nhl props calibration (1 result)

Code searches (1 of 4):
1. nhl saves brier (listing of paths only; sportsdataverse-py, lmaynor/mlb-betting, betdesk, ejuntan/nhl-predictor, Props-ai, legendarypicks, RRMODEL and others; none opened except as noted)

Inspections: README or tree or metadata for bchowdar00/NHL-Goalie-Saves-Model, mgiancola9/nhl-props (README + tree), LeSingh1/edge-nhl, sivananda1995/serving-skew-sentinel, jaredkimble-coder/nhl-atg-lamp-lab (README), ejuntan/nhl-predictor (metadata + README opening), jmattingly30/betdesk (metadata).

## Repos seen

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| bchowdar00/NHL-Goalie-Saves-Model | 0 | MIT | 2026-10-16 | depth | pass; idea note | Saves MAE vs naive baselines, thin gain by own admission, no probability or market metric, MoneyPuck data |
| mgiancola9/nhl-props | 1 | none | 2026-09-11 | depth | pass | Right shape (calibrated XGBoost goal/assist/point, grading scripts) but no published metrics; MoneyPuck; unlicensed |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | depth | reject | Trained and scored on synthesized lines; flattering accuracy; private training rows |
| sivananda1995/serving-skew-sentinel | 1 | MIT | 2026-08-19 | depth | process idea only | Toy-data skew arbiter; decision-level severity framing |
| jaredkimble-coder/nhl-atg-lamp-lab | 0 | none | 2026-12-28 | depth | reject | Two-sentence README, no method or metrics |
| ejuntan/nhl-predictor | 0 | none | 2026-12-26 | meta + README opening | pass | Game-level NHL model, out of scope for this row; saves_v2.py in code search not opened |
| jmattingly30/betdesk | 0 | none | 2026-12-28 | meta | pass (not opened) | 5.5 GB repo, props backtest files; unlicensed |
| naimul214/AI-Prediction-Model-on-NHL-Data-using-ANN | 0 | none | 2026-06-25 | listing | reject | Game winner MLP, not props |
| Acethemvp82/nhl-anytime-goal-model | 0 | none | 2026-12-23 | listing | reject | No description |
| scullycole74-droid/SCULLY | 0 | none | 2026-10-25 | listing | not opened | "NHL Goalie Saves Analysis Model", no metrics in listing |
| dimitrichristakis4/nhl-xG-model | 1 | MIT | 2026-05-26 | listing | reject | Shot xG, MoneyPuck data (ruled out); not a props model |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | listing | reject | Multi-sport dashboard, no evidence |
| eembach/nhl-prop-model-go | 0 | none | 2026-02-02 | listing | reject | Distribution/scenario engine, no metrics in listing |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | listing | reject | API profile, not a model |
| Tripathi-Nishant/CloudWatch | 3 | none | 2026-03-25 | listing | reject | Generic skew detector |
| lasya-t/training-serving-skew-checker | 0 | none | 2026-11-29 | listing | reject | Generic |
| aabolfadl/parity | 0 | Apache-2.0 | 2026-12-14 | listing | reject | Kubeflow differential testing; infra we do not run |
| piyushu69/iris-serve | 0 | none | 2026-12-27 | listing | reject | Iris demo |
| prem4534/taxi-ml | 0 | none | 2026-09-25 | listing | reject | Taxi tip demo |
| Other skew/feature-store listings (Unhero767/serving-logger, pavanamthomas/mlops-reproducible-serving-lab, OMKARDESHM/feature-store-mvp, htiwnah/feature-skew-attribution-lab, irishz12/Skewless, YuvalGorch/feast-molt, JonathanBerhe/mirrorml, AkshayShah03/realtime-feature-platform, witttingtorch/production-feature-store, openbenchwork/serveclock, Suleimanumma/MLOps-Runtime-Contracts-Feature-Store-Serving, ApsaaraK/feature-store-platform, smledbetter/reckon-ml, noahspahn/Real-Time-Feature-Store-Drift-Monitor, nbaubek/momentumcrm-marketing-de-project, sophie-nguyenthuthuy/mlops_data_layer, Bhavanaravi07/real-time-fraud-feature-store) | 0-1 | mixed | 2025-2026 | listing | reject | Feature-store or skew-detection demos on toy data; infrastructure we do not run |
| lmaynor/mlb-betting (code search hit: nhl/props/saves_sota.py, docs/analysis/nhl_xg_saves_goals_validation_2026-10-16.md) | n/a | n/a | n/a | listing | own repo | See REPORT section 4 observation |
| sportsdataverse/sportsdataverse-py; micahp/legendarypicks; bgoldman22-code/RRMODEL; jayyjayyyy/Props-ai; mantovunas/analista-desporto; phillbennett021423/CoDev_cloud | n/a | n/a | n/a | code-search path only | not opened | Surfaced by code search; no evaluation content opened |
