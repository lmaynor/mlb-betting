# INVENTORY: MOD-59 comb (NFL rushing yards / NFL player props), 2026-12-27

All via the shared throttled read-only helper. No clone, no contact. "Depth" = README and named files read; "metadata" = repo-metadata call only; "seen" = appeared in search results only. Stars, license and last push are from the search or metadata API fields. License "none" = default copyright (ideas only).

## Query record

Repo searches (12 of 14 budget):
1. nfl rushing yards model
2. nfl rushing yards brier (0 results)
3. nfl player props calibration
4. nfl rushing yards prediction
5. nfl player props log loss (0 results)
6. nfl rushing props walk-forward (0 results)
7. nfl prop model CLV
8. rushing yards over under model (0 results)
9. nfl rushing yards distribution (0 results)
10. nfl carries yards per carry model
11. nfl player props nflverse
12. nfl props backtest

Code searches (2 of 4 budget):
1. rushing_yards brier_score
2. rushing yards negative binomial carries (mostly dictionary and word-list noise)

Other calls: repo metadata, README and named-file reads on the repos below.

## Repos inspected in depth

| Repo | Stars | License | Last push | Depth | Verdict | Reason |
|---|---|---|---|---|---|---|
| mega-byte2600/nflprops | 0 | MIT | 2026-12-08 | README, STAT_AUDIT, BML_LOOP, ADR-0003, ADR-0004, CLAUDE.md, head of model_v2_eval.py, tree | Borrow process (items 1-4) | Audited, temporal, recalibrated baselines, clustered bootstrap; no market comparison; v2 anchors to implied team total (doctrine flag) |
| AdityaPGuru/nfl-projections | 0 | none | 2026-11-13 | README, player_state/README.md, tree | Borrow ideas (items 4, 6) | Leak and noise-ceiling discipline; props only vs stand-in lines; Vegas features (doctrine flag) |
| ShivamZal/nfl-analytics | 0 | MIT | 2026-12-27 | README, model_evaluation_results.md, limitations.md, tree | Reference | Walk-forward, paired bootstrap, market beats market-free game models; rush_yds log loss 0.673 vs 0.684 on pseudo-lines (claims); 5-day-old repo; ridge_market variant is doctrine-incompatible |
| travist6983/proplab | 0 | none | 2026-11-04 | README, DECISIONS.md head, tree | Borrow idea (item 6a) | Role-conditioned play probabilities, dispersion and bias calibration; no rushing numbers or market comparison read |
| 94924676jp-a11y/Nfl (W3_RB_RUSHING.md) | 0 | none | 2026-12-27 | ~12k chars of one file | Corroborates design (item 6b, 6c) | Opportunity vs efficiency reliability, vacated-share redistribution; single season 2024, 39 events, agent-written, claim level |
| sports-data-hq/nfl-props-backtest | 0 | MIT | 2026-12-07 | README, tree | Reference, data lead | Real closing prop lines (EndzoneAPI), 2025 only, hindsight cohort, descriptive; skew lesson (item 5) |
| hudsondavis13/hjd-predictor | 0 | none | 2026-12-03 | README | Pass | Game-level Elo vs de-vigged close, does not beat it; not a rushing source |
| stevopotpie/gridline | 1 | none | 2026-12-28 | README, tree | Pass | Game level, selection on the same seasons by its own admission, Vegas-start variants (doctrine flag) |
| LeSingh1/edge-nfl | 1 | MIT | 2026-06-07 | README, tree | Reject | Accuracy 94.7 percent on 5.0M self-synthesized lines, private training rows, normal family for skewed stat |
| noahowsh/nfl-props-backtest | 0 | MIT | 2026-11-18 | README | Pass | Archived 5 KB wrapper over EndzoneAPI |

## Repos with metadata only or README skim (not graded)

| Repo | Stars | License | Last push | Note |
|---|---|---|---|---|
| smartprophq/nfl-wind-props-backtest | 0 | NOASSERTION | 2026-12-09 | Weather vs production, 2014-2025; leave-one-out baselines (in-season, descriptive); did not read rushing results |
| smartprophq/nfl-rain-props-backtest | 0 | NOASSERTION | 2026-12-10 | Seen in search; sibling of the wind repo, not read |
| austi20/nfl-prop-predictor | 0 | MIT | 2026-10-12 | Code-search hit (eval/calibration_pipeline.py); metadata only; follow-up candidate |
| Liam0376/gridiron-analytics | 0 | MIT | 2026-11-02 | Code-search hit (scripts/backtest_props.py); metadata only; follow-up candidate |
| cameronlaxton/Omega | 0 | none | 2026-07-18 | Code-search hit (audit_dispersion.py); metadata only |
| raold/nfl-analytics | 0 | NOASSERTION | 2026-10-25 | Game-level Bayesian ensemble, 874 MB; metadata only |
| yashwantbalaji3/gametimepicks | 0 | MIT | 2026-12-28 | Code-search hit (replay-player-props-v2.mjs); 4.6 GB; metadata only; follow-up candidate |

## Seen in search results only (rejects, not inspected)

Rushing-yards repos, mostly Big Data Bowl or class projects (older tracking-data play-level models or linear-regression coursework; no market, no walk-forward visible from the description):
- pranay7196/NFL--Rushing_Yard_Prediction (0, none, 2020-03-31)
- erikw425/NFL_Predictive_Rushing_Models (1, none, 2019-11-28)
- NickWolfe2/NFLDraft25-RB-Projection-Model (0, none, 2025-06-04): rookie projection, not a game prop
- Chuol10/Passing-Yards-vs-Rushing-Yards-impact-on-NFL-Scoring (0, none, 2025-07-07): team scoring regression
- ethan-j-xu/nfl-linear-regression (0, none, 2024-01-16)
- kingyoyo/nfl-prop (0, none, 2025-05-12): empty repo (0 KB)
- lindsayread/NFL_Rookie_Running_Back_Yards (0, none, 2020-09-23)
- nadia-calore/sports-analytics (0, none, 2026-12-07): course-style regression, README read
- ishantsharma/NFL-Big-Data-Bowl (0, none, 2021-03-03)
- jacoblundeen/NFL_Expected_Points_Analysis (0, none, 2023-04-03)
- hboyer201/BigTimeRush (0, none, 2020-11-30)
- FrankValkyrie/nflbigdatabowl (0, none, 2021-03-21)
- perryschwartz/Which-Offense-Statistics-are-the-Most-Important-... (0, none, 2020-03-04)
- giovanni-lunetta/nfl-rushing-yards-prediction (0, none, 2026-05-03): Big Data Bowl tracking data course project
- achantaa/NFL-Yards-Prediction (0, none, 2021-12-20)
- GasperKosenina/nfl-player-rushing-yards-prediction (0, none, 2024-02-16)
- mohitpatil123456/Directed-Analysis-on-NFL-Running-Backs (0, none, 2026-01-06): descriptive
- MaddocksJ27/NFL-Market-Efficiency (2, none, 2026-09-08): market-efficiency study; not read, candidate for a future sweep
- sibitogit/nfl-prop-lab (0, none, 2026-09-08)
- areeshprabhu/prop-tracker-showcase (0, none, 2026-12-21)
- wolffx242/WolfSportsAI (0, none, 2026-09-09)
- skamdar53/marklyne (0, none, 2026-08-26): multi-sport scoring with a prediction-market signal
Code-search hits not followed (mostly other sports or fantasy): Liam0376/draftly, archangebassa/prizepicks-correlation-ml, sportsdataverse/sportsdataverse-py, racingmodel/nfl-2026-visualizer, Vihaanbussa/nflgamepredictor, anowell/fantasy-football-forecasting, MileHighRips/nfl-betting-hub, dmboynton56/sports-edge (anytime TD), mattleonard16/nflalgorithm, drburke-droid/NFL, Kieranshb/football-fantasy-tools, gabjew90/Fantasy-football, alhart2015/FantasyFootball, WalrusQuant/sports-leader-mcp, capturedeveloper/tradedesk. The remainder of the negative-binomial code search was dictionary and word-list files, ignored.
