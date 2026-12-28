# Comb report - MOD-14 (mod-stl-v1, NBA steals prop model)

Combed 2026-12-27 by a Sonnet 5.5 comb worker (wave 2, item 7). Read-only public inspection through the shared throttled GitHub helper; no clone, nothing run, no repo owner contacted. The query record and every repo seen are in `INVENTORY.md` beside this report. The registry note for this row is owed (WORKSTREAMS.md was deliberately not edited by this worker).

## Contradictions with the row text

None found. One fact the row does not state and a reader should know: public steals-specific work is nearly nonexistent. Almost every public NBA prop repo stops at points, rebounds, assists and threes. The only steals-specific evidence found is inside two repos that cover steals as one stat among many (sportsdataverse-py and Sports-EV-Bot), plus one Normal-approximation steals script.

## 1. What the row is, and what was combed

MOD-14 prices NBA player steals (count thresholds, K>=3 priced lines in the holdout) from a per-minute rate times expected minutes, with a fitted count dispersion, a measured base alpha, and a leak-safe opponent-turnover context term. The registry grades it PARTIAL (3 of 5 bars): ECE, slope and the blend witness (c* = 0.26) pass; bias (-1.65pp vs a 1.25pp cap) and the dispersion audit (IQR 0.134 vs a 0.14 floor) fail. It ships as shadow blend witness only. The comb asked: does any public model report an honest strength metric on steals, and does any construction idea bear on the two failed bars?

Method: 12 repo searches and 3 code searches (budget 14 and 4), crossing the market vocabulary (steals, STL) with metric terms (brier, log loss, calibration, walk-forward, CLV, poisson, negative binomial) and a league qualifier. Ten repos were inspected in depth (metadata, README, tree, named evaluation files where short and decisive); about ten more were seen at search-result or README-skim level and carry reasons in the inventory.

## 2. Headline verdict

**Pass on adoption; three small borrows (one construction, one measurement, one process).** Nothing found beats or even approaches what MOD-14 already runs. No public repo publishes a steals probability graded against the de-vigged market with calibration, slope and a blend test, which is the comparison that makes MOD-14's PARTIAL grade meaningful. The two repos that carry real steals evidence do it indirectly (a dispersion constant and a shrinkage fit; a point-forecast R^2). The most useful item is a corroboration, not a lever: independent evidence that steals are close to Poisson and are the most shrink-worthy per-player stat, which supports reading the dispersion-audit FAIL as a property of the stat rather than a defect to engineer away.

## 3. Per-repo grades (inspected in depth)

Claims below are README or file-comment claims unless stated; no code was run and no number was reproduced.

### 3.1 sportsdataverse/sportsdataverse-py - the only strong steals-relevant find
MIT, 141 stars, pushed 2026-12-28, active, not archived. A general sports data and models library. Under `tools/models/nba_prediction/` and `sportsdataverse/nba/nba_player_props.py` it ships a player-prop distribution layer covering nine stats including steals.
- Construction: per-minute rate shrunk toward a minutes-and-role tier prior with k pseudo-minutes, counts as Negative Binomial with var = dispersion x mean, rates scaled by expected minutes and pace.
- Steals-specific constants (read from the constants file comment and values): median single-game var/mean for steals = 1.057 (blocks 1.039, turnovers 1.037, so near-Poisson), and the shrinkage k for steals = 320 pseudo-minutes, the largest of the nine stats (points 50, rebounds/assists/threes 40, blocks 100, turnovers 160).
- Evaluation discipline (file comments, claims): fitted on 2024-25 and 2025-26 regular seasons by minimizing mean CRPS; then a single held-out check on 2021-22 (25,373 player-games, 164 days) with the keep rule written before it ran, using game-day clustered bootstrap SEs and separately player-clustered SEs. Claimed CRPS gain against raw rates on all nine stats, z from 3.0 (points) to 5.9 (steals), and 80 percent coverage within 0.01 of nominal. The same note says the gain sits in a player's first 10 games and is about zero after 30. That is honest and it limits the claim for steals: shrinkage helps early-season and low-sample players, not established ones.
- Weaknesses: scored on CRPS and coverage against raw rates, not against a de-vigged market; no line comparison; no steals calibration slope or ECE published. It is a model-alone design (no market inputs seen in the files read), so doctrine-compatible.
- Grade: strongest evaluation discipline of anything found, thin on market comparison. Borrow construction details and protocol; nothing to adopt wholesale.

### 3.2 anthony-mccrovitz/Overlay - process borrow, not a model
No license (default copyright), 0 stars, pushed 2026-12-25, created 2026-04-21. 59 sport-by-market lanes; the README claims exactly one lane is cleared to bet (an MLB total), n=229, EV +2.88 percent against the close, t = +3.34. The gate requires EV against the close >= +1.0 percent, ROI > 0, n >= 30, and at least 15 distinct days (independence), and the README states it demotes beat-close rate because it correlated -0.153 with ROI while mean EV against the close correlated +0.494 across eight lanes (claim, not verified). It also states invariants enforced by tests so a lane cannot go live by omission. An NBA steals output file exists in the tree (`props_player_steals.json`) but no steals evaluation was found; NBA lanes are not among the cleared ones. Doctrine: it measures against the sharp close, so it is a harness/process borrow, not a model. Grade: excellent discipline, nothing steals-specific.

### 3.3 DevanshDaxini/Sports-EV-Bot - a steals datapoint, nothing more
18 stars, no license, pushed 2026-05-26. XGBoost + LightGBM ensemble over 451 engineered features, 21 NBA stat models. Its README table (claim) reports steals test MAE 0.77, R^2 = 0.021, "directional accuracy" 61.1 percent; steals R^2 is the lowest of the 21 models in its table (stolen bases 0.068 and blocks 0.164 are next lowest). Directional accuracy against a PrizePicks line is a flattering metric and is not usable. Useful only as an independent claim that a point forecast of steals explains very little variance, consistent with steals being near-Poisson noise around a player rate. Compares against PrizePicks and a de-vigged FanDuel line for a combined score, so as a model it blends with market prices (doctrine-incompatible as a model). Grade: pass.

### 3.4 jmattingly30/betdesk (models/nba-player) - closest in construction, but unlicensed and market-contaminated
0 stars, no license, pushed 2026-12-28, created 2026-11-02. Models steals, blocks, turnovers and others with a Poisson-per-stat rate adjustment and negative binomial distribution given minutes, mixed over minutes uncertainty, temperature calibration fit on 2023-24, walk-forward features, fit 2018-19 to 2023-24 and test on 2024-25 and 2025-26 (55k player-games). The only market comparison published is on 612 player-games from 2023 props, almost all threes: log loss 0.682 against market 0.677, 50/50 blend 0.676 (claims; no steals line result). Doctrine flag: its rate adjustment takes "market game environment" (implied team total, spread) as inputs, so it is incompatible as a model for us. No license means ideas only. Grade: construction reference only; the opponent-allowed-rate idea is already in MOD-14 (opponent-TOV context, gamma = 0.76).

### 3.5 Keyvaniath/bpleone-betting - negative example
0 stars, no license, pushed 2026-12-28. A large claim-heavy site stack. Its NBA steals alt-market script prices 2+/3+/4+ with a Normal CDF at half-lines using a default sigma of 0.85, then flags "STRONG" at probability bands. A Normal on a count variable near the zero boundary is exactly the shape error MOD-14's negative binomial avoids. No evaluation of the steals script found. Grade: pass; useful only as the counterexample.

### 3.6 seantanger/nba-props-research - process model, no steals
No license, 0 stars, pushed 2026-11-05. NBA points/rebounds/assists/threes/PRA. States "no proven edge" prominently: a rule frozen on 6,424 development bets (+6.1 percent) returned -1.8 percent on its 35-bet pre-registered holdout, and a forward paper ledger shows +2.2 percent ROI with a CI of -4.1 to +7.7 percent (claims). Publishes a paired log-loss difference with its interval and says it is unresolved. Strong honesty, same spirit as our doctrine. No steals. Grade: process reference; supports the discipline of reporting null results.

### 3.7 letonny/nba-player-prop-prediction (CourtVision)
MIT, 0 stars, pushed 2026-11-28. Points/rebounds/assists/threes with XGBoostLSS ZINB, CatBoost, NGBoost; reports calibrated Brier per target (points 0.0781, rebounds 0.0965) on 2025-26 test data (claims). Its own milestone-4 note says the backtest reused test data and is not forward performance, with a game-cluster bootstrap. Hit rates of 93-98 percent on "selections" are policy-selected subsets on reused test data and are flattering; ignore. No steals, no market comparison. Grade: pass.

### 3.8 Syrreall/nba-model
No license, 0 stars, pushed 2026-12-10. Reports its own game-level model is worse than the closing moneyline (log loss 0.634 against 0.619 market). Player props: points/rebounds/assists only, "not yet tested against prop prices". Honest, but not our market. Grade: pass.

### 3.9 johnshun001/nba-props
No license, 0 stars, pushed 2026-09-09. Points/rebounds/assists quantile ensemble with strict leakage controls and NOT_READY gating; MAE only, no calibration fitted, no betting metrics. Grade: pass.

### 3.10 RonTonPeso/nba_alpha_prop
MIT, 0 stars, pushed 2026-11-27. Points/rebounds/assists, XGBoost plus PyMC; Brier of model against Kalshi quotes: README-linked result file reports 0.159651 against a baseline 0.168920 on 18,878 contracts, using a normal band (claim). Normal-band probabilities for counts, no steals, market-quote-based scoring. Grade: pass.

## 4. Borrow list

Both sources are reimplementations from our own banks. sportsdataverse-py is MIT, which would permit adaptation with a notice; we still specify reimplementation, because our banks and fit window differ and nothing in the stack should depend on an outside package.

1. **Role-tier shrinkage of the per-minute steals rate, k fit by CRPS (sportsdataverse-py).** Serves MOD-14's rate component. Pool a player's per-minute steal rate with the pooled rate of his minutes-and-role tier (their tiers: minutes per game cut at 12/20/28, split by starter share >= 0.5), with k pseudo-minutes fit once by mean CRPS on a fit window, then scored once on a held-out window with a pre-written keep rule. Their steals k = 320 is a starting prior to bracket, not a value to adopt. *Settling test:* on our holdout (>= 2024-10-01, expected minutes >= 20) compute paired delta log loss and delta CRPS against MOD-14's current rate prior on the K>=3 priced lines, game-day clustered bootstrap interval excluding zero, plus the effect on the bias and dispersion audits. Expectation to state in advance: the source says the gain is concentrated in a player's first 10 games and about zero after 30, and our holdout is filtered to expected minutes >= 20, so the likely result is a null; a null is the finding. Caution recorded now: heavier shrinkage compresses the spread of predicted probabilities, so it can only make the failed dispersion audit (IQR 0.134 vs 0.14) worse, not better. Do not count a log-loss win as a fix for that bar.
2. **Run their dispersion statistic on our bank (measurement, not a model).** Median single-game var/mean over rotation player-seasons (>= 15 games, >= 15 minutes per game); theirs for steals is 1.057 on 704 player-seasons. *Settling test:* compute the same statistic on our fit window. If ours lands near 1.06 it corroborates the near-Poisson reading and our measured base alpha, and supports treating the dispersion-audit FAIL as a stat property (steals rates barely separate players) rather than a calibration defect. If ours is materially different, find out why before the next grading. Costs one query; no model change.
3. **Held-out protocol (sportsdataverse-py, Overlay, seantanger), process.** Three habits worth making the standard artifact for MOD-14's next change: keep rule written before the held-out run; standard errors clustered by game day and, separately, by player (steals are rare events with player-level persistence, so the player-clustered SE is the conservative one); and Overlay's independence requirement of at least 15 distinct days beside n when MOD-14's shadow witness is judged at the Dec 15 liquidity gate. *Settling test:* process only; the next kept MOD-14 change ships with both clustered intervals and the pre-written keep rule.

Considered and not borrowed for steals: the recent-window mixture (their own note shows it gains on points, rebounds and assists only, steals merely non-inferior); on/off lineup layers (untested for steals in any repo seen); temperature calibration (MOD-14 already passes ECE and slope).

## 5. Verdict on the rest

Nothing in the field beats what we run on the one thing that matters: a steals probability graded against a de-vigged market with calibration, slope and blend tests. The public field is points/rebounds/assists/threes, mostly graded on MAE, hit rate or policy-selected ROI. The honest, doctrine-compatible repos (sportsdataverse-py, Overlay, seantanger) contribute process and two measurements; the model-shaped steals repos either blend market prices (betdesk, Sports-EV-Bot) or use a Normal on counts (bpleone). The comb confirms the registry's choice to keep MOD-14 as a shadow blend witness and finds no outside lever for the bias or dispersion failures.

## 6. Briefs for owner contact

None. sportsdataverse-py is MIT and nothing is copied; betdesk, Overlay and the others are unlicensed and only their ideas are used, by reimplementation. No borrow needs an owner's permission.

## 7. What I did not check

- No code was read beyond a few short files (a steals alt-market script, the constants file comment block, the head of the rate-prior fitting script, two README-level evaluation files). No claim in any README or file comment was reproduced; every number above is the repo's claim.
- No repo was run, cloned, starred or contacted.
- Search depth: 12 repo searches and 3 code searches; GitHub repo search ANDs terms, so steals-specific queries returned mostly draft-pick and rookie-career repos (see inventory). Private repos, papers, blogs and notebooks outside GitHub were out of scope. A fourth code search for steals evaluation files was not spent.
- The two README-level steals figures (Sports-EV-Bot R^2 0.021, sportsdataverse-py var/mean 1.057 and k 320) are outside claims; the first is a point forecast on a different feature set and test window than ours and is not comparable to MOD-14's bars.
- Two candidate repos (praveenpuviindran/propedge, vemana05/sports-prop-prediction-engine) returned no README through the helper and were judged from description and tree only.
