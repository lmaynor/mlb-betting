# Comb report - MOD-53 nfl-first-td-thick (NFL First TD scorer), public GitHub field

Combed 2026-12-27 by a Sonnet 5.5 worker under the wave-2 comb brief (item 7), method per `beezy-docs/skills/github-model-comb/SKILL.md`. Read-only public inspection through the shared throttled helper; no clone, no code read except short named files, nothing run, no owner contacted. Query record and every repo seen: `INVENTORY.md` beside this report. The registry note for this comb is owed (WORKSTREAMS.md was not edited by this worker, by instruction).

## Contradictions with the row text

None found. Two things the row says are independently supported by what was read: (1) the row's finding that the coin-toss stage cannot be built pre-game and was folded into causal first-TD rates is the same conclusion one public study reached (it measured the receiving team as the biggest single improvement but only knowable after the toss; claim, see section 2); (2) the row's DEV result that the model is clearly worse than the market standalone is not contradicted by anything in the field, because no public repo grades a first-TD model against a de-vigged market at all.

## What the row is, in plain language

MOD-53 is a dedicated two-stage First TD model: Stage A, which team scores the first TD (logistic on our own causal team differentials, never Vegas-implied); Stage B, which player on that team (conditional share from causal TD production, TDs plus 0.5 x Q1 TDs, shrunk, with an OTHER bucket). Per the registry row it is BUILT + DEV-GRADED, dev calibration gate FAILED on slope (1.277 against [0.85, 1.15]), model log loss 0.17508 vs market 0.16544 vs uniform base 0.18324 on 2023-2024 (n=8,675 rows), 2025 holdout sealed, awaiting Neon review. Strength metrics and bars: log loss and paired gains against base and market, calibration slope and ECE, game-date-clustered intervals, shard claims at n>=100 and >=40 games with Holm.

## What was combed

14 repo searches and 3 code searches (all listed in INVENTORY.md), crossing first-TD vocabulary (first touchdown, first td scorer, first scorer) with metric terms (brier, log loss, calibration) and an NFL qualifier, plus an anytime-TD sweep because the anytime field is the nearest neighbour of Stage B. The first-TD field on GitHub is very thin: five or six hobby repos, one of which is decisive. The anytime-TD field is larger but mostly weekly-picks sites. 13 repos were looked at beyond a search hit: 10 at README/tree level and 3 through a single named file after a code-search hit. That is three over the brief's 10-in-depth cap; the three are the code-search finds and each got one file, not a full inspection.

## Headline verdict

**Borrow two ideas, bank one negative result, park one idea; pass on adopting anything.** No public repo beats what we run, and none grades a first-TD or anytime-TD model against a de-vigged market on log loss with a walk-forward. The one repo with real first-TD content (ethanlee1276/App, docs/FIRST_TD_RESEARCH.md) is unlicensed, so ideas only, and its team stage leans on spread/total implied points, which is a market input and incompatible as a model under our doctrine. Its player-share finding, however, speaks directly to the weakest stage of our model and gives a cheap settling test.

## Per-repo grades (the ones that matter)

Everything below is a README or document claim unless stated; no number was reproduced.

### ethanlee1276/App (docs/FIRST_TD_RESEARCH.md) - the useful one
- Stars 1, license none (default copyright; ideas only), last push 2026-12-28, repo is a general sports-betting app on a feature branch. 
- **Evaluation:** fit 2021-2024, scored on 2025-2026 games (1,467 REG games through week 8 of 2026), a fixed holdout rather than a rolling walk-forward; the study script is named as rerunning every number (not read). Reports log loss and a binned calibration table (we said vs scored first), plus a baseline (touchdown-share shortcut, coin).
- **Team half (claim):** logistic on the home edge in implied points: 0.6654 held out vs coin 0.6931; adding the opening-kickoff receiver takes it to 0.6550, but history of receive/defer predicts nothing (0.6965). **Doctrine flag:** the team half reads spread and total, i.e. a market price as an input. Incompatible as a model for us. The coin-toss point agrees with our row.
- **Player half (claim), the borrow:** for the team's first TD, a player's share by his team's carries + targets beats his share of the team's TDs, and a blend of two-thirds volume and one-third TDs beats both. Held-out log loss over 704 team first TDs: TD share 2.369, carries+targets 2.145, blend 2.086. Season-to-date with last season at half weight; a small per-player floor chosen on training seasons (0.04 NFL, 0.06 college). College replication on 4,174 games finds the same blend winning only narrowly (2.178 vs 2.186 and 2.192), with more weight to TD history.
- **Whole-model claim:** chance = P(team scores first TD) x 94.8% (offence scores it) x share; 7,309 held-out player-games, log loss 0.1852 vs 0.1998 for the TD-share shortcut; a binned table matching within noise up to 18%. Not comparable to our 0.17508 (different panel, different years, different candidate set).
- **Null result worth keeping (claim):** weather (rain, wind 12+ mph) does not shift which player scores a team's first TD (pass-catcher share x1.06 +/- 0.11 over 78 rain team-firsts; applying the anytime rain cut made log loss worse, 2.071 to 2.085).
- **Caveats:** no market comparison for the player model; picks rule (EV>=10%, one per game, +250 to +2500) was set by the author and is paper-only; no multiple-testing accounting; hindsight on blend weights is dev-fit on 2021-24 and the held-out years are then reused for several readouts. Grade: honest process, clearly sub-market-scope, useful as a hypothesis source only.

### anthonygombos7-stack/NFL-TD-Model (NFL TD PowerScore)
- Stars 0, license: proprietary, all rights reserved (LICENSE read; API field NOASSERTION). Ideas only. Last push 2026-12-28, created 2026-12-03, very active, includes hourly site builds.
- **Claims:** anytime-TD model trained 2012 onward, walk-forward by season from 2016 (each season predicted by a model fit on earlier seasons), version chosen by lowest log loss among Poisson/logistic/GBM/blend (10 versions, selection on the same walk-forward that reports the headline). Reported log loss 0.4763 vs 0.5115 position average and 0.5164 own-recent-rate (model_report.json read: Brier 0.1529, 56,738 rows, calibration bins roughly matched, top-bin mild under-prediction). Also reports a first-TD chance from a 5,000-game browser simulation (game script, team TD count tighter than Poisson, TDs allocated by expected TDs with a per-game shake-up), fitted 2016-25.
- **Doctrine flags:** feeds on Vegas implied points and compares against FanDuel and other books; a price archive is being built to test blending with the market. Incompatible as a model; relevant only for process. The first-TD number is a derived by-product with no stated grading against first-TD outcomes in what was read.
- **Grade:** best-documented anytime TD public model seen, good baselines, but baselines are weak (position average) and no market comparison is shown. Nothing to adopt; the xTD idea (every carry and target valued by the league TD rate from its field position) is already in nflverse and used by us only if our PBP bank carries it (not checked).

### CHZN1/nfl-anytime-td-model (MIT)
- Stars 0, MIT, last push 2026-10-03. Leakage-aware rolling features with a one-game shift, fit 2021-2023, selection on 2024, holdout 2025 scored once, then 2026 predictions saved before kickoff and graded later. Metrics are ROC-AUC and PR-AUC (0.69, 0.37 claimed on 2025), which are the flattering kind for a rare-event prop: no log loss, no Brier, no calibration, no market comparison in the README. Good discipline on holdout and prospective saving (a pattern we already run); the metric choice is the reason this is a pass.
- Because it is MIT, code could in principle be adapted, but nothing there beats our own rolling TD feature construction by evidence shown.

### sports-data-hq/nfl-props-backtest (MIT)
- Stars 0, MIT, last push 2026-12-07. A descriptive calibration study of closing props, one season, 126 hindsight-picked players, 4,353 player-games, data from a third-party API. For anytime TD it reports (claim, n=126 and 79 games) that short favourites hit less than implied and longshots hit more. This is the market-calibration direction we already see in our own banks; the sample is far too small to use and the author says so. Pass; useful only as confirmation that favourite-longshot shape is a thing to test in our own price panel.

### Hobby and non-comparable repos (summary)
- nntrn/nfl-nerd (42 stars, 2021, no license): ESPN scraper and stats page, no model. Pass.
- brentonsummers/NFL-First-TD-EDA (2021, no license): class project, wordcloud and positional breakdown, no model, no metrics. Pass.
- akursar1107/nfl-first-td-analyzer (2025, no license): EV scanner of historical first-TD hit rate vs The Odds API prices; the README claims funnel-defense detection and red-zone stats, no evaluation. Prices are an input. Pass.
- AndyGiorgio/NFLTouchdownPredictions (2025, no license): per-position logistic regressions on season totals from Pro Football Reference, compared with Vegas odds and bet on; season aggregates (leakage-prone by construction: full-season stats used to predict weeks 13-18 of the same season) and spreadsheet tracking. Pass.
- nishmeh/nfl-touchdown-prediction-ml (2026-01, README says MIT, API field null): features from Polymarket/Kalshi prices; README accuracy ranges are "expected", not measured. Doctrine-incompatible and unmeasured. Pass.
- trose6/NFL-predictive-modeling: first-down-or-TD play success, not a scorer model. Not relevant.
- mleopold2/td-edge-analytics: README is one line, three files. Nothing to grade.
- devarshh/nfl-prop-model (touchdowns.py, first 2.5 KB only), williamtong21-netizen/nfl-edge-board (firsttd.py, first 3.5 KB): both unlicensed. The edge-board file builds a first-TD chance from anytime-TD prices (lam = -ln(1 - p_anytime), team TD counts from implied points), i.e. derived from the market: doctrine-incompatible by construction, and its docstring says it was backtested only against 4 weeks of Kalshi prices. The prop-model file is a LightGBM Poisson anytime-TD model with a game-simulation blend that also yields first-TD chance; its features include a Vegas-implied-points term. Seen only at docstring level.

## Borrow list (reimplementation only; no code adapted from any unlicensed or proprietary repo)

1. **Volume-weighted Stage B shares.** Serves Stage B of MOD-53. Our row builds share from TD production (TDs + 0.5 x Q1 TDs, shrunk). The one public study that measured it (claim) finds carries + targets share beats TD share, and a two-thirds/one-third blend beats both, with a small floor fixed on the training seasons. Reimplement on our nflverse PBP bank: per-team causal share of carries+targets (season-to-date, prior season at half weight) blended with the current TD share. **Settling test:** on the frozen fit/dev split (fit 2021-2022, dev 2023-2024, holdout untouched), score the conditional team-first-TD player log loss over team first TDs, paired against the current Stage B on identical games, with game-date-clustered intervals, one variant at a time, blend weight and floor chosen on fit seasons only. Keep only if the interval excludes zero; then re-run the dev gate. This is a variant of the row's named refinement list, so it adds to the number of dev variants tried and must carry the multiple-testing count.
2. **Decomposition identity and the OTHER mass check.** P(player) = P(team first) x P(offence scores it) x share, with the offence-scores term about 94.8% in the study's claim (defence or return TD 5.2%). **Settling test:** compute the same shares from our PBP bank (first TD scored by defence, special teams or a non-skill player) and compare to the mass our OTHER bucket carries. A gap is a calibration error source; this is a data check, not a model change, and could explain part of the 1.277 slope.
3. **Negative result: no weather in Stage B.** The study found rain and wind do not shift who on the team scores first. Do not spend a dev variant on a weather term in Stage B. **Settling test:** none needed unless weather is raised again; if so, one pooled test on our PBP bank over 2021-2024 (rain tier vs base share of pass-catchers among team first TDs).
4. **Post-toss repricing idea (not a pre-game borrow).** Both the row and the study conclude the coin toss cannot be used pre-game. The study claims the receiving team is the largest single improvement to the team stage once known (0.6654 to 0.6550). If the first-TD price on the BestBook tape does not reprice after the toss, that is a live question, not a MOD-53 pre-game change; the settling test is a tape check of price movement around kickoff on first-TD lines, and it needs the owner to decide whether such a row is wanted. No action proposed.

## Verdict on the rest

Nothing found beats what we run, and nothing is a model we lack: no public repo grades a first-TD or anytime-TD model against a de-vigged price on log loss with walk-forward and clustered intervals. Most anytime-TD repos are pick sites, report accuracy, ROC-AUC or hit rate, use market prices as inputs, or leak season aggregates. The first-TD field is five hobby repos plus one study. Pass on adopting any repo; watch ethanlee1276/App and anthonygombos7-stack/NFL-TD-Model (both very recently pushed) for a market-graded first-TD result, which would be the first outside evidence against our dev finding that the model is worse than the market.

## Briefs for owner contact

None. Nothing is to be copied, so no permission is needed. (ethanlee1276/App is unlicensed and anthonygombos7-stack/NFL-TD-Model is proprietary; both stay ideas-only.)

## What I did not check

- No code was read beyond docstrings and short named files (firsttd.py 3.5 KB, touchdowns.py 2.5 KB, model_report.json, FIRST_TD_RESEARCH.md); nothing was run or reproduced; every number above is the author's claim.
- The study script of ethanlee1276/App (tools/first_td_study.py) was not read, so the fit-window and leakage handling in the player-share test is unverified; it names its split as 2021-2024 fit, 2025-2026 held out and the blend weight was chosen on training seasons per its text.
- Search depth: 14 repo searches and 3 code searches, GitHub search is keyword-AND and ranks poorly; the anytime-TD sweep returned nine repos, of which four were opened (CHZN1, sports-data-hq, anthonygombos7-stack, mleopold2); the other five were not (jdc141/nfl-picks, RyanSavoia/NFL-anytime-TD-team-analysis, lsteellm29-coder/nfl-predictor, chatbotlpsg/PYTHON_NFL_Anytime_TD_Scorer_V2, JFields83-code/fields-field-report), nor was daboli69/going-long (research/prop-lines/td_live_and_firsttd.py), a code-search hit. Private repos, Kaggle notebooks, blog posts and papers are out of scope.
- Brief budget exceeded on depth by three single-file reads, stated above.
