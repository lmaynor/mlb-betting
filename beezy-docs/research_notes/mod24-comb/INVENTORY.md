# Inventory - MOD-24 comb (NHL SOG, public field), combed 2026-12-27

Method: shared throttled read-only GitHub helper only (repo search, code search, repo metadata, README, tree, named-file reads). No clone, nothing run, no owner contacted. Stars, license (API field; none = default copyright, ideas only) and last push are from the repo metadata as of the comb date. All strength numbers quoted in REPORT.md are the repos' own claims.

## Query record

Repo searches (14 of 14 budget). Results are repos returned.

| # | Query | Results |
| --- | --- | --- |
| 1 | nhl sog brier | 0 |
| 2 | nhl shots on goal model | 15 |
| 3 | nhl player props model | 5 |
| 4 | nhl time on ice prediction | 0 |
| 5 | nhl lineup line combinations model | 0 |
| 6 | nhl shots prediction walk-forward | 0 |
| 7 | nhl sog calibration | 0 |
| 8 | nhl lineup line combinations | 0 |
| 9 | nhl shots log loss | 0 |
| 10 | nhl over under shots | 0 |
| 11 | nhl sog prediction | 1 |
| 12 | nhl teammate injury usage | 0 |
| 13 | hockey shots on goal | 12 |
| 14 | nhl skater shots | 2 |

Code searches (3 of 4 budget).

| # | Query | Notes |
| --- | --- | --- |
| C1 | shots on goal negative binomial nhl | Found bgoldman22-code/RRMODEL (several SOG docs), sportsdataverse-py (nhl_player_props.py), drburke-droid/nhl-sog-predictor (nhl_simulation.py), mopsha/betlab-portfolio, others; our own lmaynor/mlb-betting also appears (excluded) |
| C2 | nhl toi power play unit lineup projected shots | Nearly all noise (vocabulary and wordlist files) |
| C3 | nhl linemate absent power play promoted | Mostly noise; hockey hits: erinyep/Rink-Lab-2027, FHFHockey-dev/fhfhockey.com, giodl73-repo/ICELINES, scottolmer/propeller-site |

Note: eight of the 14 repo queries returned nothing, so metric-term queries (brier, log loss, calibration, walk-forward) with the league qualifier do not surface this niche; the field was found through domain-term queries (2, 3, 11, 13) and code search.

## Repos inspected in depth (10)

| Repo | Stars | License | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| nicrocc6/NHL-SOG-Model | 0 | none | 2026-12-27 | Watch; ideas only | Closest cousin to SOG-v2 (TOI x rate x matchup, Poisson-loss GBM, NegBin alpha ~0.06). Own scorecard: model LL 0.6831 vs FanDuel 0.6826 morning / 0.6835 closing on 1,235 props, CLV about -2.7%, keep-or-kill failing at 148 of 400. Pick rule blends with the market (doctrine-incompatible as a model). States lineup/deployment changes as a known gap |
| drburke-droid/nhl-sog-predictor | 0 | none | 2026-12-23 | Reject (already mined) | The Dec 3 comb repo; market prices are model features, strategies selected on the evaluation walk-forward, own permutation test p = 0.834; RES-41 already ran its borrow list |
| chrisShort32/nhl-sog-prediction | 1 | none | 2026-12-17 | Reject; one idea | Public tree is pipeline only, evaluation lives in an unpublished training repo; market blend in the EV layer; shift-chart strength-split TOI (shift_toi.py) is the one transferable idea |
| eryn74/nhl-v1-forecasts | 0 | none | 2026-12-27 | Watch, no borrow | Forecast-publishing repo (daily hashed forecasts, no odds); model undocumented and ungraded |
| xline8/nhlprediction | 0 | MIT | 2026-12-19 | Not applicable | Game pricing model (Poisson ratings, Elo blend, calibration), sealed-season walk-forward; team-level, not skater SOG |
| rysohn/nhl-sog-model | 0 | none | 2026-11-10 | Reject | Team-shot model, stub README, no evaluation |
| bchowdar00/NHL-Goalie-Saves-Model | 0 | MIT | 2026-10-16 | Reject | Goalie saves, single chronological holdout, MoneyPuck data (ruled out for us) |
| LeSingh1/edge-nhl | 0 | MIT | 2026-06-07 | Reject | Flattering metrics (92.3% accuracy, Brier 0.060) on 15.2M synthesized lines, not real market prices; pipeline private |
| mgiancola9/nhl-props | 1 | none | 2026-09-11 | Reject | Ingestion scaffold, MoneyPuck, no models or results shown |
| bgoldman22-code/RRMODEL | 1 | none | 2026-12-28 | Reject | Web app with ZINB SOG engine; own audit (dated Nov 12, 2025) says partially broken (35 of 400+ players, 0 teams); no evaluation |

## Lighter-touch reads

| Repo | Stars | License | Last push | Verdict | Reason |
| --- | --- | --- | --- | --- | --- |
| erinyep/Rink-Lab-2027 (PuckSignal) | 0 | none | 2026-12-27 | Watch | Most disciplined process seen (frozen hashed pregame bundles, market Brier comparison for team winners, projected lineups applied); MoneyPuck data; no skater-SOG grade found |
| sportsdataverse/sportsdataverse-py | 141 | MIT | 2026-12-28 | Not applicable | Library; nhl_player_props.py is market-free EB usage x matchup SOG with documented look-ahead (single ratings snapshot); no lineup-state layer, no published grade |
| eembach/nhl-prop-model-go | 0 | none | 2026-02-02 | Reject | Go CLI, hierarchical Poisson-Gamma SOG and scenario engine; README only, no evaluation shown |

## Seen in results, not inspected (reject or out of scope)

| Repo | Stars | License | Last push | Note |
| --- | --- | --- | --- | --- |
| 7dhbgcyzyc-cyber/propedge-model | 0 | none | 2026-12-27 | Multi-sport prop dashboard, not inspected |
| api-evangelist/wager-api | 0 | none | 2026-11-01 | API profile, not a model |
| chrischoi7/nhl-shots | 0 | none | 2026-12-22 | xG on shot events, not skater SOG |
| akshay-ghosh/hockey_expected_goals_ML_model | 0 | none | 2023-08-29 | xG, stale |
| JoeFoes/nhl-xg-model | 0 | none | 2026-12-21 | xG, mimics MoneyPuck |
| billywallace/NHL | 0 | none | 2023-12-30 | Notebooks, logistic regression on shots, stale |
| hassanferoze28/Predictive-analysis-of-NHL-Goals-in-R | 1 | none | 2022-12-14 | Stale coursework |
| PapaPandroni/nhl-data | 0 | none | 2026-08-28 | PBP pipeline and xG |
| ap001AP/NHL-Shot-Data-API | 0 | MIT | 2026-09-17 | xG API |
| AbrahamBlitzer/hockey-project | 0 | none | 2026-07-10 | 5v5 skater linear regression, R |
| rbtgorman/hockey_hacks | 0 | MIT | 2026-12-27 | xG model and stats site |
| 07734reset/Hockey-Shot-Tracker | 0 | none | 2025-10-03 | Shot-sheet app |
| jiku1797/hockey_counter | 0 | none | 2026-01-31 | Shot counter |
| multiplayeragent/ice-rush | 0 | MIT | 2026-11-23 | A game |
| jennifershi255/Hockey-Goal-ML-Model | 0 | none | 2025-02-18 | Goal-from-shot-features model |
| callixtafidelia/hockey-skill-interactions-analysis | 0 | none | 2025-07-01 | Panel-data analysis |
| LonnyCox55/MSDS696_NHLExpectedGoalPrediction | 0 | none | 2024-05-03 | Coursework |
| DaveNeo/honesthockey | 0 | none | 2026-10-28 | Shot-to-goal probability |
| etxuxxx/NHL-scoring-analysis | 0 | none | 2026-03-20 | Season correlations |
| mopsha/betlab-portfolio | 0 | none | 2026-11-09 | Betting research system and Supabase apps; NHL props module seen in code search only |
| FHFHockey-dev/fhfhockey.com | 0 | none | 2026-12-27 | Hockey podcast site; a deep-research doc seen in code search, not opened |
| giodl73-repo/ICELINES | 1 | NOASSERTION | 2026-12-19 | NHL depth charts and rankings; not opened |
| scottolmer/propeller-site | n/a | n/a | n/a | Picks pages seen in code search; metadata not pulled |

Excluded as ours: lmaynor/mlb-betting (appeared in code search results).

## For a future sweep

- Zero-result queries (do not repeat): nhl sog brier, nhl time on ice prediction, nhl lineup line combinations (with and without "model"), nhl shots prediction walk-forward, nhl sog calibration, nhl shots log loss, nhl over under shots, nhl teammate injury usage.
- Productive: nhl shots on goal model, nhl player props model, nhl sog prediction, hockey shots on goal, and code search on "shots on goal negative binomial nhl".
- Re-check nicrocc6/NHL-SOG-Model once it passes 400 graded props (its keep-or-kill read) and erinyep/Rink-Lab-2027 for any skater-prop grade.
