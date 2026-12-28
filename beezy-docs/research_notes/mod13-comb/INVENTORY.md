# Inventory: MOD-13 comb (NBA 1Q / 1H period lines), 2026-12-27

All queries ran through the shared throttled cached helper (`comb_gh.py`). Repo search = GitHub repository search; code search = GitHub code search. Stars, license, and last push are the API fields at comb time. License "none" = default copyright, ideas only.

## Query record

Repo searches (14 of 14 budget):

| # | Query | Results |
|---|---|---|
| 1 | nba first half | 7 (garretthill/NBA, basewinner/nba_first_half_ml, Victor3241/NBAStatistics, ryangibbons94/nbafacts, yshmyel/matchlab-mobile, sejaldua/bayesian-basketball, sugeth/xxx) |
| 2 | nba first quarter prediction | 2 (arunkv1/NBAScorePrediction, adityanaidu16/nba_prediction) |
| 3 | nba first half brier | 0 |
| 4 | nba quarter log loss | 0 |
| 5 | nba halftime score prediction | 0 |
| 6 | nba 1H total model | 1 (JDSB123/gbsv_nba_v6_git) |
| 7 | nba halftime prediction | 0 |
| 8 | nba quarter scoring model | 0 |
| 9 | nba first quarter spread | 0 |
| 10 | nba period lines | 0 |
| 11 | nba first half walk-forward | 0 |
| 12 | nba first half calibration | 0 |
| 13 | nba halftime total | 0 |
| 14 | nba 1h spread model | 1 (JDSB123/gbsv_nba_v6_git, repeat) |

Code searches (3 of 4 budget):

| # | Query | Notable results |
|---|---|---|
| 1 | first quarter total nba brier | mostly noise (wordlists); Rodantmat/Alphadog, ethanlee1276/App, tonyelhabr/sports_viz, reidhoch/fastbreak, alex-jb/orallexa-ai-trading-agent, 8W9aG/panelbeater-sports |
| 2 | 1H total nba log_loss | danielpcar9/edge-quant (many NBA 1H / totals evaluation files), kevinsigey/NBA_Predictor, proerror77/monday, NicolasIqui/nba-76ers-prediction, hrohnm/quotenfabrik_analyser, plus noise (mlflow, alphafold, DRADIS) |
| 3 | first_half_total nba model | 0 |

Note: the third repo-search batch was partly run twice by the worker (an initial batch with a truncating pipe, then a full batch); cached repeats are counted once above.

## Repos seen

Inspected in depth (metadata, README, tree, named evaluation files):

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| danielpcar9/edge-quant | 0 | none | 2026-12-28 | Cross-check and process borrow only | Preregistered nested walk-forward null result on NBA 1H scale and sigma vs Action Network 1H close; but 0.65 prior at the market line and an opener blend for spreads = market input, doctrine-incompatible as a model |
| JDSB123/gbsv_nba_v6_git | 1 | none | 2026-04-15 | Reject | Infrastructure-heavy; 1H and FG point regressors with MAE only (633 rows), no probability scoring, no market comparison, odds API ingestion so possible market features (unverified) |
| yshmyel/matchlab-mobile | 0 | none | 2026-12-28 | Reject (process idea noted) | Candid retrospective-vs-forward labelling and validation-block temperature calibration; 1H model is soccer, NBA is full-game display |
| basewinner/nba_first_half_ml | 0 | none | 2026-10-26 | Reject | First-half moneyline classifier demo; no metric, baseline, or split named; notebooks not opened |
| sejaldua/bayesian-basketball | 0 | MIT | 2021-02-13 | Reject | Class project, 3PT-first-half to win probability; not a period line |
| arunkv1/NBAScorePrediction | 0 | none | 2021-09-30 | Reject | Q1-to-final score regressor (wrong direction), no README |
| Rodantmat/Alphadog | 0 | none | 2026-12-28 | Reject | MLB prop-line worker pack; code-search noise |
| ethanlee1276/App | 1 | none | 2026-12-28 | Reject | Multi-sport demo app on sample data; no NBA period model |
| kevinsigey/NBA_Predictor | 1 | none | 2026-12-28 | Reject | Game / spread / total / prop predictor; README deployment only; hit was a parity design spec |
| proerror77/monday | 1 | MIT | 2026-12-28 | Reject | Prediction-market dip study hit; metadata only |

Seen in search results, not inspected further:

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| garretthill/NBA | 0 | none | 2017-04-27 | Reject | First-half box score scraper and rest/travel calculator; old |
| Victor3241/NBAStatistics | 0 | none | 2023-07-11 | Reject | Statistics app for the first half of a season, not period scoring |
| ryangibbons94/nbafacts | 0 | none | 2022-05-14 | Reject | Web app on first-half-of-season player data |
| sugeth/xxx | 81 | none | 2021-04-11 | Reject | Playlist junk; keyword match only |
| adityanaidu16/nba_prediction | 0 | none | 2022-11-06 | Reject | MLP regressor for a score after a period; student project, no evaluation read |
| tonyelhabr/sports_viz | n/a | n/a | n/a | Reject | Visualization repo; code-search keyword hit |
| reidhoch/fastbreak | n/a | n/a | n/a | Reject | NBA API client examples; not a model |
| alex-jb/orallexa-ai-trading-agent | n/a | n/a | n/a | Reject | Trading agent; keyword hit |
| 8W9aG/panelbeater-sports | n/a | n/a | n/a | Reject | Changelog hit; not examined |
| NicolasIqui/nba-76ers-prediction | n/a | n/a | n/a | Reject | Single-team notebook |
| hrohnm/quotenfabrik_analyser | n/a | n/a | n/a | Reject | Value-tip analytics (soccer-oriented); not examined |
| noise (tennc/fuzzdb, shariq/burgundy, mlflow/mlflow, google-deepmind/alphafold, mbordash/DRADIS and wordlist repos) | n/a | n/a | n/a | Reject | Code-search text matches unrelated to the topic |

Stars, license, and push date are shown only for repos where the helper returned metadata; n/a means the code-search listing gave only repo and path and the repo was not opened.
