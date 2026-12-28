# INVENTORY: MOD-32 comb (NFL drive and play simulators), 2026-12-27

Stars, license and last push are from the GitHub search or repo metadata at comb time. License "none" means the API license field was null: default copyright, ideas only.

## Query record

Repo searches (13 run; the first 5 are domain terms, the rest metric or qualifier terms):

1. nfl drive simulation (5 results)
2. nfl game simulator (20)
3. nfl monte carlo simulation (20)
4. nfl play-by-play simulator (5)
5. football game simulation markov (1, a soccer game)
6. nfl simulation brier (0)
7. nfl simulation calibration (1, unrelated physics)
8. nfl win probability walk-forward (12)
9. nfl score distribution margin (2)
10. nfl simulator log loss (0)
11. nfl exact margin key numbers (0)
12. nfl total distribution simulation (3, mostly repeats)
13. nfl game simulation epa (0)

(13 repo searches were run, one under the brief's budget of 14. Queries 6, 10, 11 and 13 returned nothing.)

Code searches (3 run; a fourth, "nfl key numbers margin simulation", was started and killed with no result, so it is not counted as evidence):

1. nfl simulator brier vegas: hits in kosedge/kosedge (scripts/nfl/full_pipeline_holdout_backtest.py, validate_supervised_overlay.py), s1m31-63j6/greghlewis.com (projects/two-minute-drill/validate.py), elijahcraig45/hanks_tank_ml, mefortunato/runitback, rahulr-1006/nfl_2026 (a CLV case-study blueprint doc), Risky-Scout/nfl-predictions-pricing, dkaps6/imtiredofthis, Texcon-1/nfl-edge-predictor (many HTML versions). Noise: languagetool, nba-ratings. None inspected (game-line pipelines and market overlays, outside this row's family).
2. nfl simulation overtime rate calibration: hits in georgemunoz1-ui/sports-model (docs/NFL_FLIP_DIAGNOSTICS.md), randykleckner/playerprop, unaveragetech/trulysporting, Meitzlah78/universal-dfs-simulator, khgaled/nfl_win_probability_analytics, sam0690/SportyDataFeeder, archisdhar8/aicoach. The rest were word-list noise. None inspected; a follow-up could open sports-model's FLIP_DIAGNOSTICS and playerprop's simulation-v2 doc.
3. nfl drive outcome markov logloss: only noise (ML notes, vignettes) plus one possible hit, ryanpmcintire/nfl_py3 docs/lanes/done/sim09-urgency-stakes.md (a game-sim "urgency" lane note; not opened). Worth a look by a future sweep: an NFL sim repo with a lanes log.

## Inspected in depth (10) and README-triaged (1)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| ISUNick/NFL-Play-by-Play-Game-Simulator | 2 | none (README says MIT, no LICENSE file) | 2026-10-29 | Ideas only; pass as a model | Play-level sim, walk-forward 2021-2025 vs closing line (1,039 games, 200 sims); loses to the market in every season by its own account; committed 2025 summary is worse than README headline; sim total 2.4 low and margin SD 12.1 vs 14.4 real. Scoring-level fit idea. |
| dgrifka/nfl_simulator | 6 | MIT | 2026-11-24 | Process borrow | Retrospective deserve-to-win meter, not a forecaster. Strong pre-registration and coverage-check discipline; OT base-rate claims. |
| dylanjaynes/nfl-model | 0 | MIT | 2025-10-15 | Reject | Anchors projections to the market (doctrine), selects bets on its own backtest; no metrics. |
| aryarksub/NFL_Markov | 0 | MIT | 2026-09-30 | Reject (checklist only) | Markov chain; weak published drive-level metrics, no game-level or market evidence, two-line README. |
| rpbeam04/Football-Game-Simulator | 0 | none | 2026-12-21 | Reject | College-football dynasty game; no strength evidence for NFL. |
| tim-foldy-porto/nflsim | 2 | none | 2026-02-26 | Reject | Play-by-play product with web viewer; no validation reported. |
| jackc625/nfl-predict | 2 | MIT | 2026-12-22 | Process borrow only | Walk-forward game-line models with lock and leakage gates; blends with the market (doctrine-incompatible); says no model beats the market; earlier results labelled not evidence. |
| traskcon/Monte-carlo-NFL | 3 | none | 2025-09-11 | Reject | 124-snap fixed games, no clock, no endgame; no evidence. |
| sinhaanshul1/nfl-drive-simulation | 0 | none | 2026-01-07 | Reject | Name matches our approach; empty README, nothing to grade. |
| jabr10/sim-simma | 0 | none | 2026-12-05 | Reject | Browser player-prop projection product, off-topic. |
| dlm1223/nfl-simulation | 5 | none | 2019-07-08 | Reject (README triage) | 2019 blog post on play-calling strategy via drive resampling; not a predictor. |

## Seen in search results, not inspected

All rejected on description alone (a description is not evidence; a future sweep could open any of these if the field changes).

Game simulators and sim products: willlstone/NFL-Game-Simulator (15, none, 2018), RobbyGillespie/Optimal-NFL-Play-Simulator (3, none, 2022), VictorRuggi/nflGameSimulator (0, none, 2022), Taneesh04/nflGameSimulator (0, none, 2022), chasejones/NFL (1, none, 2019), Clester31/NFL-Game-Simulator (0, none, 2023), Noahlopez0518/nfl-game-simulator (0, none, 2025, Excel), eugenelacatis/NFL-Game-Simulator (0, none, 2023), PaulGibbons/jSim-NFL (0, none, 2017), jck510/NFLStreetDraftSimulator and its CommandLine twin (video game), CuzzKale/nfl-franchise-simulator-game (1, none, 2026), ryan22downing/NFL-game-predictor-simulator (0, none, 2023), hammercolb12-oss/football-simulator (0, none, 2026), ZJUxjy/react_nfl (0, none, 2025), AsariConnor16/Madden-Football-Simulator (0, none, 2026), VictorRuggi, tconklin/nfl_pbp (0, none, 2014), neilt93/NFL-Coaching-Sim (1, none, 2026), drewlackman/nfl-game-management-ai (0, MIT, 2026; in-game win-probability decision support).

Monte Carlo season, playoff and fantasy tools: papagorgio23/NFL-Playoff-Sim (21, MIT, 2020), weballin02/nfl-monte-carlo-simulation, colinmcbane/nfl-monte-carlo-simulation (Madden ratings vs Vegas, 2026-12-25), doshimee11/MonteCarloSimulationFramework, tanvigup7/PredictingNFLOutcomes, jviola1019/nfl_weekly_simulation (2026-12-26; weekly sim plus betting lines, a candidate for a future look), cmilbank/NFLSurvivorAnalysis, jaybaertschi/NFL-Monte-Carlo-Simulation-2026-Season (MIT), chris-ellis-personal/NFL-fantasy-football-monte-carlo-simulation (MIT), JoshEngleman/nfl-live-standings (MIT), robrazzante-cell/nfl-playoff-odds, jqmulready/NFL-Win-Probability-via-Monte-Carlo-Simulation, lathangregg/North_American_Pro_Sports_Monte_Carlo_Simulation, kalchikee/nfl-oracle, JoeJimFlood/NFLPrediction2014 (MIT), mannaluca02/nfl-win-probability-monte-carlo, Joshe4512/NFL-Predictive-Analytics-Engine, matrixmail2026-pixel/nfl-playoff-simulation, jameshammondiii/2024-NFL-Win-Total---Monte-Carlo and the 2025 twin, sfirke/nfl_survivor_pool_win_totals (MIT).

Walk-forward NFL win-probability and spread predictors (game-line regressors, many blending with the market; outside this row's family): CarterPointon/nfl-win-probability (2026-12-27, leakage-safe pipeline vs market), whoizJAKE/nfl-predictor, josh-silverman/nfl-ats-predictor (Elo, locked live 2026 record), TreMatt03/nfl-game-predictor (MIT), zachwelch98/nfl-survivor, JonJonz7/sports-betting-analytics, henry-tlai/nfl-predictor, Thekid333/NFL-Elo-Predictor, AndriannaMitchell/football-predictor (MIT), stevopotpie/gridline (spread, total and player props on nflverse pbp, 2026-12-28; a candidate for the prop lanes' comb).

Non-NFL or unrelated: openfootmanager/openfootmanager (1,225, GPL-3.0, soccer manager game), rjhunter999/ip-calibration-with-nflows (LHCb physics).

Code-search hits not opened: see code search notes above (kosedge/kosedge, s1m31-63j6/greghlewis.com two-minute-drill, georgemunoz1-ui/sports-model FLIP_DIAGNOSTICS, ryanpmcintire/nfl_py3, randykleckner/playerprop).
