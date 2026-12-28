# INVENTORY: MOD-33 (mod-nfl-drive-v2) GitHub comb, 2026-12-27

Read-only. GitHub search through the shared throttled cached helper (comb_gh.py); nothing cloned, nothing run, no owner contacted. Stars, license and last-push are the API values as returned on 2026-12-27. License 'none' means the API reports no license, so default copyright applies (ideas only, no code).

## 1. Query record

Repo searches (13 of 14 budget). Only the first 15 hits of each query were read; GitHub's total counts were not recorded.

1. `nfl drive simulation`
2. `nfl game simulator`
3. `nfl monte carlo simulation`
4. `nfl markov drive`
5. `nfl win probability brier` (returned nothing)
6. `nfl win probability model`
7. `nfl simulation calibration` (one hit, unrelated physics repo)
8. `nfl margin distribution`
9. `nfl epa ratings`
10. `nfl spread model walk-forward`
11. `nfl overtime model`
12. `nfl two minute drill`
13. `nfelo` (added after the margin-distribution search surfaced greerreNFL/nfelotranslation, to see the family)

Code searches (4 of 4 budget). Results were dominated by noise (word lists, logs, changelogs) because GitHub code search ANDs terms loosely.

1. `nfl drive simulation brier`: 15 hits, 2 useful for follow-up (ryanpmcintire/nfl_py3 docs/modeling.md; randykleckner/playerprop docs/simulation-v2.md); the rest noise. Also re-surfaced dylanjaynes/nfl-model.
2. `monte carlo nfl log loss`: only noise (logs and knowledge-base files).
3. `platt calibration nfl spread`: FAILED, GitHub rate limit (HTTP 429, retry-after about 5 minutes, shared account). No results; not retried successfully (see REPORT.md).
4. `nfl overtime simulation`: FAILED, same HTTP 429. No results.

Note the SKILL.md 'full cross product' was not run: the metric terms ECE, CLV, walk forward, log-loss variants and the long-form names (drive-level, play-level) were crossed only partially, because each search took roughly two minutes in the shared queue and the budget is 14 repo searches. Gaps are listed in REPORT.md under 'What I did not check'.

Follow-up reads through the helper (README, tree, named files): see section 2.

## 2. Repos inspected (13)

In depth = README plus at least one evaluation file or analysis document. README-level = README and tree (and one metadata file where stated).

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| aryarksub/NFL_Markov | 0 | MIT | 2026-09-30 | INSPECTED (README+tree+metadata). Pass. | pass | Two-line README, Markov play/drive model, committed metrics CSV; no evaluation prose. 333 MB of parquet committed. Nothing gradeable. |
| dylanjaynes/nfl-model | 0 | MIT | 2025-10-15 | INSPECTED (README+tree). Pass. | pass | R, pbp+drive Monte Carlo but shrunk toward the market and best-bets chosen by Brier over a six-year parameter search on the same data. Doctrine flag plus selection on the evaluation. |
| dgrifka/nfl_simulator | 6 | MIT | 2026-11-24 | INSPECTED (in depth). Process notes only. | borrow idea | Retrospective deserve-to-win meter, not a pregame model. MIT. Strong pre-registration culture; overtime-toss and interval-coverage documents. |
| ISUNick/NFL-Play-by-Play-Game-Simulator | 2 | None | 2026-10-29 | INSPECTED (in depth). Idea borrow only. | borrow idea | Closest public analogue: play-level engine with two-minute/half-end tables, walk-forward 2021-25 vs Vegas close. No license: ideas only. Loses to market in Brier every season by its own table; compressed like our v1. |
| tim-foldy-porto/nflsim | 2 | None | 2026-02-26 | INSPECTED (README+tree). Pass. | pass | Play-level engine, no backtest, no calibration, no license. No evidence. |
| pulkitahuja0/drive-markov-chain | 0 | MIT | 2026-09-03 | INSPECTED (README+tree). Pass. | pass | Drive-state end-state table viewer; no evaluation. Notes it drops drives truncated by the half, a caution for empirical drive tables. |
| greerreNFL/nfelotranslation | 2 | None | 2026-08-01 | INSPECTED (in depth). Idea borrow only. | borrow idea | Margin PMF with per-integer key-number ratios; published analyses with n. No license. Training labels recalibrated from market moneylines (doctrine flag for its model, not for the idea). |
| grant-jones1/NFL-model | 0 | MIT | 2026-11-08 | INSPECTED (in depth). Pass. | pass | Elo with clean 2013-21 tune / 2022-25 score split, Brier 0.2212 vs market 0.2095 (claims). Sound but nothing we lack. |
| RB4000/edge-picks | 0 | None | 2026-12-27 | INSPECTED (in depth). Idea borrow only. | borrow idea | EPA ridge ratings, honest walk-forward backtest that loses to the close (49.3% ATS, calibration slope 1.43, i.e. compressed). Median shift calibrated to market totals: doctrine flag. No license. |
| renenunezg/momentumnfl | 1 | MIT | 2026-12-08 | INSPECTED (in depth). Idea borrow (MIT). | borrow idea | Drive-level points-per-drive plus competitive-play EPA ratings, Student-t scores. Preseason prior and published margin blend toward the market: incompatible as a model; pure-model margin is published separately. |
| jackc625/nfl-predict | 2 | MIT | 2026-12-22 | INSPECTED (README). Pass. | pass | Blends with the market and uses closing lines as features historically: incompatible as a model. Honest 'no demonstrated edge' record; its earlier results were later found built on defective inputs. |
| ryanpmcintire/nfl_py3 | 17 | MIT | 2026-12-26 | INSPECTED (one doc). Pass. | pass | Cover-probability classifier with closing spread as a feature (doctrine flag). Published null: graph (PageRank/HITS) strength features worsened Brier vs the ridge/SRS comparator. |
| randykleckner/playerprop | 0 | none | 2026-10-16 | INSPECTED (one doc). Pass. | pass | Player-prop engine, V2 play-by-play sim milestone that omits overtime, penalties, injuries; no evaluation. |

## 3. Every other repo seen in a result list (not inspected; reasons from the listing only)

| Repo | Stars | License | Last push | Verdict | Reason |
|---|---|---|---|---|---|
| dlm1223/nfl-simulation | 5 | None | 2019-07-08 | not inspected | Stale (2019) drive sim of play-calling strategies; no license; not a model of outcomes vs market. |
| sinhaanshul1/nfl-drive-simulation | 0 | None | 2026-01-07 | not inspected | Monte Carlo of drive outcome probabilities, no license, 0 stars; not opened. |
| AsariConnor16/Madden-Football-Simulator | 0 | None | 2026-09-02 | not inspected | Java discrete-event sim; game-play oriented; not opened. |
| willlstone/NFL-Game-Simulator | 15 | None | 2018-08-08 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| RobbyGillespie/Optimal-NFL-Play-Simulator | 3 | None | 2022-07-15 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| VictorRuggi/nflGameSimulator | 0 | None | 2022-12-19 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| Taneesh04/nflGameSimulator | 0 | None | 2022-08-10 | not inspected | Reject: hobby game simulator, no evaluation. |
| chasejones/NFL | 1 | None | 2019-10-31 | not inspected | Stale (2019) spread predictor and simulator; not opened. |
| Clester31/NFL-Game-Simulator | 0 | None | 2023-12-28 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| Noahlopez0518/nfl-game-simulator | 0 | None | 2025-09-24 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| eugenelacatis/NFL-Game-Simulator | 0 | None | 2023-12-03 | not inspected | Reject: scoring-average game sim (2023), no evaluation visible; not opened. |
| PaulGibbons/jSim-NFL | 0 | None | 2017-04-26 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| jck510/NFLStreetDraftSimulator | 1 | None | 2021-09-21 | not inspected | Reject: video-game concept, not a model. |
| CuzzKale/nfl-franchise-simulator-game | 1 | None | 2026-01-06 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| ryan22downing/NFL-game-predictor-simulator | 0 | None | 2023-01-02 | not inspected | Reject: no description, 2023, no evidence of evaluation; not opened. |
| papagorgio23/NFL-Playoff-Sim | 21 | MIT | 2020-01-17 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| traskcon/Monte-carlo-NFL | 3 | None | 2025-09-11 | not inspected | Play-by-play matchup sims, no license, 3 stars; not opened. |
| weballin02/nfl-monte-carlo-simulation | 1 | None | 2024-11-02 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| colinmcbane/nfl-monte-carlo-simulation | 0 | None | 2026-12-25 | not inspected | Madden ratings vs Vegas as predictors; not a drive model. |
| doshimee11/MonteCarloSimulationFramework | 0 | None | 2026-01-30 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| tanvigup7/PredictingNFLOutcomes | 0 | None | 2026-02-12 | not inspected | Reject: simulator with no visible evaluation in the listing; stale or coursework. Not opened. |
| jviola1019/nfl_weekly_simulation | 0 | None | 2026-12-26 | not inspected | Weekly sim plus betting lines, pushed 2026-12-26; not opened; betting-line coupling suggests market input. |
| cmilbank/NFLSurvivorAnalysis | 0 | None | 2019-11-18 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| jaybaertschi/NFL-Monte-Carlo-Simulation-2026-Season | 0 | MIT | 2026-05-15 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| chris-ellis-personal/NFL-fantasy-football-monte-carlo-simulation | 0 | MIT | 2026-10-18 | not inspected | Reject: fantasy/DFS simulator. |
| JoshEngleman/nfl-live-standings | 2 | MIT | 2026-07-03 | not inspected | Reject: fantasy/DFS simulator. |
| robrazzante-cell/nfl-playoff-odds | 0 | None | 2026-12-28 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| jqmulready/NFL-Win-Probability-via-Monte-Carlo-Simulation | 0 | None | 2025-08-20 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| lathangregg/North_American_Pro_Sports_Monte_Carlo_Simulation | 1 | None | 2024-06-18 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| ryurko/nflscrapR-models | 40 | None | 2018-09-18 | not inspected | Old (2018) expected-points / win-probability models; superseded by nflfastR. No license. |
| greerreNFL/nfl_cover_probability | 14 | None | 2021-05-10 | not inspected | Cover probability on top of nflfastR win probability; stale (2021); nfelotranslation supersedes it. |
| topfunky/r-nfl-win-probability | 5 | None | 2021-01-18 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| bensoltoff/rnflstats | 5 | NOASSERTION | 2016-03-04 | not inspected | Reject: 2016 class notes; NOASSERTION license. |
| slex1202/nfl_win_prob_model | 0 | None | 2020-10-12 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| a4s1m/nfl-win-probability-model | 0 | None | 2026-07-25 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| micah-davis/NU-MSDS-456-Win-Probability-Model | 0 | None | 2022-08-07 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| vinceduarte/NFL | 0 | None | 2021-02-05 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| tvlaz144/NFL-Win-Probability-Model | 0 | None | 2026-12-12 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| TejasNaik24/NFL-Predictor | 4 | None | 2026-01-01 | not inspected | Reject: playoff-bracket random forest; not opened. |
| cincysam6/NFL_Win_Prob | 0 | None | 2021-04-27 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| abhiudaya/NFL-Live-Win-Probability-Model | 0 | None | 2026-04-15 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| josemagana-wav/nfl-win-probability-model | 0 | None | 2026-11-05 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| swcrockett/nfl-win-probability-model | 0 | MIT | 2026-12-23 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| aniquekhawar/NFL-Win-Probability-Model | 0 | None | 2021-04-13 | not inspected | Reject: win-probability model from the listing; no walk-forward or market comparison visible in the listing. Not opened. |
| rjhunter999/ip-calibration-with-nflows | 0 | None | 2026-04-07 | not inspected | Reject: unrelated (particle-physics simulation correction); matched the word calibration only. |
| saichaudhry/line-replay | 0 | None | 2026-12-03 | not inspected | Kalshi spread-ladder replay; market-side tooling, not a model. |
| jameshammondiii/2024-NFL-Win-Total---Monte-Carlo | 0 | None | 2026-05-21 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| jameshammondiii/2025-NFL-Win-Total---Monte-Carlo | 1 | None | 2026-05-21 | not inspected | Reject: season/playoff/win-total simulation, not game-level score distributions. |
| That1Coder12343/nfl-outcome-prediction | 0 | None | 2026-12-24 | not inspected | Logistic + Elo + EPA, no license; not opened. |
| keelstats/keelstats-mcp | 0 | None | 2026-11-11 | not inspected | MCP server over analytics; tooling, not a model. |
| shaanj2469/nfl-power-ratings-model | 1 | None | 2026-05-26 | not inspected | Ridge power ratings from pbp; same class as RB4000; not opened. |
| Lpchaitin/nfl-qb-analysis | 0 | MIT | 2026-06-08 | not inspected | Reject: QB evaluation analysis, not a game model. |
| crankyjediii/qb-forecast-rating | 0 | None | 2026-08-29 | not inspected | Reject: QB rating, not a game model. |
| fje9hz/nfl-ml-project | 0 | None | 2026-09-22 | not inspected | ML on Elo/EPA/rest; not opened. |
| whoizJAKE/nfl-predictor | 0 | None | 2026-10-08 | not inspected | Walk-forward backtest claimed in listing; win prob + spread, team-level; not opened (budget). Candidate for a ratings row. |
| morganzietz/nfl-stats | 0 | MIT | 2026-10-27 | not inspected | Spread model benchmarked against the close, walk-forward per listing; not opened (budget). Candidate for a ratings row. |
| josh-silverman/nfl-ats-predictor | 0 | None | 2026-12-27 | not inspected | Elo, walk-forward, locked live ledger per listing; no license; not opened. Elo class, same as grant-jones1. |
| stevopotpie/gridline | 1 | None | 2026-12-28 | not inspected | Spread/total/props on nflverse pbp, walk-forward per listing; created recently; not opened (budget). Candidate for a ratings/props row. |
| njlewin/NFL_Overtime_Model | 0 | None | 2026-10-26 | not inspected | Reject: overtime strategy or Markov coursework; no pregame calibration evidence. Not opened. |
| jmayanja33/modeling-football-overtime | 0 | None | 2023-07-23 | not inspected | Reject: overtime strategy or Markov coursework; no pregame calibration evidence. Not opened. |
| Bruin-Sports-Analytics/nfl-ot-4th-down-model | 0 | None | 2026-10-06 | not inspected | Reject: overtime strategy or Markov coursework; no pregame calibration evidence. Not opened. |
| mchabouu/NFL-Overtime-Markov-Chain-Analysis | 0 | None | 2026-09-07 | not inspected | Reject: overtime strategy or Markov coursework; no pregame calibration evidence. Not opened. |
| trevorData/TwoMinuteDrill | 0 | None | 2020-01-23 | not inspected | Stale (2020) descriptive analysis. |
| zlandry11/Two-Minute-Drill | 0 | None | 2024-05-02 | not inspected | Reject: descriptive two-minute analysis, no model grading. |
| parkermerritt05/two_minute_drill_analysis | 0 | None | 2026-08-28 | not inspected | Reject: descriptive two-minute analysis, no model grading. |
| captainChaozi/two-minute-drill-football-game | 0 | None | 2026-10-30 | not inspected | Reject: game or toy, no evaluation. |
| DrShredGnar/no-timeouts | 0 | None | 2026-11-08 | not inspected | Reject: game or toy, no evaluation. |
| sixlycos/twominutesdrillgame | 0 | None | 2026-10-17 | not inspected | Reject: game or toy, no evaluation. |
| greerreNFL/nfelo | 69 | NOASSERTION | 2026-12-28 | not inspected | 69 stars, license NOASSERTION. Rating system, not a simulator; out of scope for a drive-sim row. Worth a look from a ratings row. |
| greerreNFL/nfeloqb | 18 | None | 2026-12-26 | not inspected | QB rating sibling of nfelo; no license. |
| greerreNFL/nfelosrs | 8 | None | 2026-10-06 | not inspected | SRS sibling; not opened. |
| greerreNFL/nfelodcm | 5 | None | 2026-11-15 | not inspected | Data-collection sibling; not opened. |
| greerreNFL/nfelomarket_data | 6 | None | 2026-12-28 | not inspected | Market data repo: doctrine-irrelevant to model. |
| greerreNFL/nfeloml | 2 | None | 2025-10-20 | not inspected | Python ports of nflfastR models; not opened. |
| greerreNFL/nfelounits | 2 | None | 2026-12-22 | not inspected | Unit-strength model; possibly relevant to the strength layer; not opened. |
| AndrewJamesThomas/NFELO | 0 | MIT | 2023-09-19 | not inspected | Not opened: generic predictor from the listing (Elo / ML on closing lines is common); see notes in REPORT.md for the walk-forward ones seen. |
| greerreNFL/nfelohfa | 1 | None | 2026-12-22 | not inspected | Home-field estimator; not opened. |
| nfelo/nfelo-placeholder | 0 | None | 2026-07-15 | not inspected | Reject: empty placeholder. |
| Miltador-web/nfeLowTeste | 0 | None | 2023-09-12 | not inspected | Reject: test repo, name collision. |

Count: 13 inspected plus 79 seen-only = 92 distinct repos recorded.
