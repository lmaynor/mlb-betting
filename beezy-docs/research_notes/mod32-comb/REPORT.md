# Comb report: MOD-32 (mod-nfl-drive-v1), public NFL drive and play simulators

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7). Read-only public inspection through the shared throttled GitHub helper (search, metadata, README, tree, a few named short files). Nothing cloned, nothing run, no code read beyond the named files below, and no repo owner was contacted in any way. Query record and every repo seen are in `INVENTORY.md` next to this report.

The registry note for this row is owed: this branch does not edit `beezy-docs/WORKSTREAMS.md` (50 parallel workers; edits would conflict). Someone must add the one-line comb entry to the MOD-32 row (and, since MOD-33 inherits the same architecture, a pointer on MOD-33).

## Contradictions with the row text or cited reports

None found. Two cross-checks that agree with the row: the public ISUNick simulator below shows the same two symptoms the row diagnoses in our engine (simulated totals about 2 points per game low, and a simulated margin SD well under the real one), and a repo-level claim of about 155 overtime games in 2016-2025 (see dgrifka) is the same order as our 6.18% actual OT rate. Neither contradicts the row.

## What the row is

MOD-32 is our NFL drive-level Monte Carlo (drive-boundary state engine, 20,000 sims per game) that prices margin, total, moneyline and alt rungs from one joint score PMF. It is BELOW BAR on the 2021-2025 walk-forward (1,359 games): hard bars 1, 2 and 3 missed, and the sim OT rate is 12.61% against 6.18% actual (miss 6.43pp, kill line 2.0pp). Margin RMSE 13.354 against a 12.95 bar, total RMSE 13.475 against 13.40, calibration ECE 0.046/0.062/0.077. The row's own diagnosis: pregame strengths too shrunk, scoring about 2 points per game low, and endgame tie mass that is a play-level tempo coupling a drive-atomic engine cannot represent. The refinement MOD-33 routes the endgame to a play-level submodel. Those are the three places this comb looked for outside ideas, with the market treated as witness only (our doctrine).

## Headline verdict

**Pass on every repo as a model. Borrow ideas (four, below), mostly process and diagnostics. Nothing found beats what we run, and nothing found is a drive-atomic engine with published strength evidence at all.**

The public field of NFL simulators is overwhelmingly demo-grade: web viewers, season/playoff simulators, fantasy tools, Madden-style games. Of the roughly 60 distinct repos the searches surfaced, exactly one (ISUNick/NFL-Play-by-Play-Game-Simulator) is a play-level game simulator that reports a walk-forward comparison against the closing market on a multi-season out-of-time window, and its own numbers are worse than the market on every season (and, by its own stated margin SD, shows the same under-dispersion we have). The drive-boundary approach (our row) has no serious public counterpart: the three "drive simulation" repos are a 2019 play-calling blog post, a zero-star Monte Carlo with an empty README, and a Markov-chain repo whose published drive-level metrics are weak.

## Per-repo grades (inspected in depth)

Grading axes: walk-forward vs in-sample, baselines and the de-vigged market, honest vs flattering metrics, doctrine flags, visible contamination, activity, license. README statements are claims, not verified results; no code was run.

### 1. ISUNick/NFL-Play-by-Play-Game-Simulator (the one real find)

Created 2026-10-28, last push 2026-10-29, 2 stars. API license field is null (no LICENSE file in the tree), while the README's last line says "MIT": treat as unlicensed, ideas only, until a LICENSE file exists.

- **What it is.** A snap-by-snap NFL engine (kickoffs, punts, FGs by distance, penalties, play clock, two-minute drill, onside kicks, overtime). Each snap is drawn from empirical tables keyed by down, distance, field position, score and time left, with fallback to wider buckets. Player effects come from joint ridge regressions (QB, receivers, runners credited simultaneously) with strength of shrinkage "picked on games the fit never saw" (claim); OL and defense are rated as team units. Win probability is a logistic model trained on 18,000 simulated games. Python, stdlib server.
- **Evaluation discipline: good in design, thin in size.** Walk-forward by season: play tables from the four prior seasons only, league scoring level matched to the season before, ratings built only from games before that week, real lineups and injury reports, games from week 5 on, 200 sims per game, 1,039 games over 2021-2025. Compared with the closing line. `calibration/platt.py` fits its margin line and win-probability slope on earlier seasons only and scores the next season (causal, per season). The scoring function and the backtest driver are short and legible.
- **Honest comparison.** The README says plainly that the sim does not beat Vegas: Brier 0.223 against 0.209, margin MAE 10.2 against 9.7, worse in every season (claims). The repo's committed 2025 summary file (`summary_2025_players_t1.5_p1.5_wf.json`, read) gives 0.242 against 0.217 Brier, log loss 0.681 against 0.619, margin correlation with result 0.32 against 0.51: **worse than the README headline for the same season**. The README row for 2025 (Brier 0.237, MAE 10.6) is evidently a different run variant than the `_wf` file; which is the headline of record is not settled from the README. Read the `_wf` file as the more conservative number.
- **Caveats on the market baseline.** The "Vegas" probability is a normal CDF of the closing spread with a fixed SD of 13.86 (`SPREAD_SD` in `backtest.py`), not a de-vigged moneyline price. It is a reasonable proxy but not our de-vigged-market benchmark.
- **The finding that matters to MOD-32.** The 2025 summary reports `mean_sim_total` 43.52 against `mean_real_total` 45.88 (sim about 2.4 points per game low) and `sim_margin_sd` 12.08 against `real_margin_sd` 14.35. That is the same "scoring about 2 points low" and under-dispersed margin that the row diagnoses in our engine, reproduced by an independent play-level engine on a different season window. It suggests the low-scoring and shrunk-spread symptoms are a property of simulating from historical-average situational tables with team multipliers, not a defect specific to our drive state engine (inference from two engines; not tested). The repo handles it after the fact with a per-season league scoring-level fit (`calibration/era_fit.py`, named, not read) and the Platt line above.
- **Overtime.** The engine has overtime and the backtest driver records `went_to_ot` per simulated game, but no sim OT rate against actual appears in the README or the summary file read. So the repo does not tell us how it compares on our 12.61% against 6.18% miss.
- **Doctrine.** The market is not a model input (spread and total lines are used only to score). One soft flag: Madden QB ratings seed players with little data (current season only, by the README's own admission, so not backtestable). That is an external rating we would not take as an input. Compatible as a model by doctrine; not adoptable by license; below the market on its own numbers.
- **Contamination visible from README and tree.** Several backtest files differ by variant suffix (`_wf`, `_hl8`, none) and scale parameters named `t1.5_p1.5`, which reads as team and player scale factors chosen on the same seasons being graded; whether those were fixed before scoring is not determinable from the README. Treat the non-`wf` headline as possibly tuned on the evaluation window.
- **Grade:** best public comparator; walk-forward, honest about losing to the market, but small sample, a spread-CDF market proxy, a README that exceeds its own committed summary, no license. Not a model we lack, not a number we need to beat.

### 2. dgrifka/nfl_simulator

MIT, last push 2026-11-24, 6 stars, created 2026-09-02. A **retrospective** "deserve-to-win" meter, not a forecaster: two inputs per team (EPA success rate, yards per play), three closed-form draws, 40,000 draws, weights fit on 2016-2023. The README states outright that it does not model drive continuation, clock or play calling, and that stripping luck was tested and found not to improve forward prediction (claim). Not a comparator for MOD-32 as a model. What is worth reading is the research log (about 76 numbered documents under `docs/research/`) and the process:

- **Pre-registration with git-ancestry checking.** Documents are written "before the script existed" and committed first, with a power or sample-size number attached to each threshold; the doc on the overtime toss registers in advance that the 2025 rule change cannot be tested (power 0.243 with 16 games). This matches and slightly exceeds our own preregistration habit.
- **Interval-coverage check.** Document 10 builds a synthetic game with known per-event probabilities and asks whether the stated 89% interval covers truth, with a "break it on purpose" arm to show the instrument can fail; it candidly reports the instrument separates healthy from broken by only 1.7pp (2.1 standard errors).
- **Overtime facts (claims, read from doc 16).** "155 overtime games 2016-2025" and the first-possession team winning 86 of 145 decided games (59.3%), the only randomised effect the author found. 155 games over ten regular seasons is roughly 5.7% (our arithmetic, ignoring postseason; different window), which is in line with our 6.18% actual for 2021-2025 and says our 12.61% simulated OT rate is the outlier, not the base rate.
- **Opponent adjustment.** README claim: opponent adjustment was measured and turned out to be shrinkage toward the league mean rather than information about the opponent. Directly relevant to the row's "strengths too shrunk" diagnosis (MOD-33 already rebuilt the strength layer on opponent-adjusted EPA and success rate, so this is a caution, not a new idea).
- **Grade:** MIT and well disciplined, but a different task. Process borrow only.

### 3. dylanjaynes/nfl-model

MIT, 0 stars, one-day repo (created and pushed 2025-10-15), R. Play-by-play and drive blend simulated with noise injected on team rates. The README says the projections are "anchored back to the market with Bayesian shrinkage" and calibrated to historical SD targets, and the bet filter is chosen by running parameters back 6 years and keeping what scores well on Brier: market-anchored (doctrine-incompatible as a model) and selection on the evaluation set. No reported metrics. Reject. One tiny idea (learn target SDs from history and scale the sim spread to match) is something we already do, since our SD-ratio bar passes.

### 4. aryarksub/NFL_Markov

MIT, 0 stars, last push 2026-09-30. Markov chain on play states, with a committed `metrics/all_metrics.csv`. The one row read is a "simple_markov" run: first-down Brier 0.167 and log loss 0.505, yards R2 about -0.37, drive-score recall 0.05, drive points MAE 1.80. Whether the split is out-of-time is not stated in the README (it is a two-line README). These are play and drive-level diagnostics, not game-level strength, and they are weak. No market comparison, no calibration claims. Reject as a model; its metric list (first-down Brier, state log loss, drive points MAE/RMSE, drive final-state accuracy) is a usable checklist for a drive-engine diagnostic (see borrow 4).

### 5. rpbeam04/Football-Game-Simulator

No license, 0 stars, last push 2026-12-21. Primarily a college-football dynasty game (CollegeFootballData), TypeScript engine, with a `shape.ts` script comparing drives and game-script sim against real and a `validate` script of sim versus real averages. No market comparison or strength metrics in the README. Game-engine-grade, not graded evidence. Reject for lack of evidence and license; the shape-check idea (sim versus real drives per game, score by quarter) is one we already run.

### 6. tim-foldy-porto/nflsim

No license, 2 stars, created and last pushed 2026-02-26. Play-by-play state machine from 2020-2024 pbp with recency weighting (1.5-season half-life), team multipliers on six rates, season and playoff simulation, web viewer. The README (searched for validation, Brier, backtest, calibration, Vegas) reports no strength evidence. Reject: a product, not a graded model.

### 7. jackc625/nfl-predict (harness comparator, not a simulator)

MIT, 2 stars, last push 2026-12-22. Pre-game win probability, margin and total (logistic and XGBoost), walk-forward only, with a day-before information lock, a leakage-gate stack, and tests that check git history proves a decision rule was committed before its results. It **blends with the market** (weight tuned on past seasons, possibly zero), so it is doctrine-incompatible as a model; the README's "Results, honestly" says no model here has shown it beats the market and that earlier results were found built on defective inputs (closing lines used as inputs, flat weather placeholder) and are labelled "not evidence". Valuable as an honest-reporting example and a leakage-defence pattern (lock rule defined once; provenance gate; as-of builder protocol). Process borrow only; no numbers to compare with ours.

### 8. traskcon/Monte-carlo-NFL

No license, 3 stars, last push 2025-09-11. Play-by-play matchup simulator; the README is a timing table and a TODO list, and states fixed 124-snap games with no game clock, no 2-minute drill, no injuries. Cannot represent the endgame at all; no evidence. Reject.

### 9. sinhaanshul1/nfl-drive-simulation

No license, 0 stars, created and pushed 2026-01-07, empty README. The only repo whose name matches our row's approach (drive outcome Monte Carlo); there is nothing to read. Reject, no evidence.

### 10. jabr10/sim-simma

No license, 0 stars, last push 2026-12-05. A Cloudflare-hosted browser Monte Carlo that projects player yards and defensive TD chances, "not betting advice". No evaluation. Reject as off-topic (player-prop projection product).

Also read at README level only: dlm1223/nfl-simulation (2019 blog post resampling situational drives to compare play-calling EPA strategies; no license; not a predictor).

## Borrow list

Each is a reimplementation from our own banks (nothing here has a license that permits adaptation except MIT dgrifka, whose items below are ideas, not code). Each is mapped to MOD-32 (and MOD-33, which inherits the architecture).

1. **Per-season league scoring-level re-anchor, causal (from ISUNick's `era_fit.py`, idea only; file named, not read).** Serves MOD-32/33's "scoring about 2 points per game low". Reimplement: before each walk-forward season, fit one league-wide scoring multiplier on the prior season only and apply it to the sim's per-drive scoring. *Settling test:* on our 1,359-game walk-forward, mean simulated total against mean actual total and total RMSE (bar 13.40, kill 13.55), paired against the current engine on identical games with a day- or week-clustered bootstrap interval; keep only if the interval excludes zero. Caution: a global level shift cannot fix the OT overshoot, and a total shift can move the exact-3 and exact-7 shape bars, so re-grade shape too. This is also not market information, so it clears doctrine.
2. **Causal two-stage calibration scored season by season (from ISUNick's `platt.py`).** MOD-33 already has a per-fold causal Platt on ML and spread; this adds nothing to it except a check that our totals calibration (slope 0.074, near-degenerate conditional) might be fit as a margin-style line on the sim total rather than a probability recalibration. *Settling test:* totals ECE and slope on the walk-forward, paired against the current totals path. Low priority; likely a null.
3. **OT base rate from a second source, and an explicit OT diagnostic row (dgrifka doc 16 claims).** Use the 5.7% order-of-magnitude as a second anchor for the 6.18% actual and report the sim OT rate separately by game-state at the 2:00 mark and by half, so MOD-33's play-level endgame submodel has a pre-registered OT target and a "do not claim the 2025 overtime rule era" note (the author's own power result: 16 games cannot test the 2025 rule change). *Settling test:* our own OT count by season from our bank; no external data needed.
4. **Drive-engine diagnostic checklist (aryarksub metrics column set).** Add to the build report if absent: first-down Brier and log loss, drive final-state accuracy, drive points MAE/RMSE against real drives, scored per half. *Settling test:* process, not statistical; each metric reported on the walk-forward next to its naive baseline.
5. **Process: pre-registration ancestry test and an interval-coverage instrument that can fail (dgrifka docs 10 and the commit-ancestry tests; also jackc625's lock rule).** Our preregistrations already exist (nfl-drive-sim/PREREG.md); the additions are a test that proves the freezing commit precedes the results commit, and a break-on-purpose arm for any interval or calibration check. *Settling test:* process only; next preregistration in the NFL sim lane ships with the ancestry test or does not ship.

Honest ranking: borrow 1 is the only one that could move a hard bar (total RMSE), and it is a guess from a two-engine coincidence; the rest are hygiene.

## Verdict on the rest

Nothing found beats what we run, and nothing found is evidence about a drive-atomic engine: the field has no drive-boundary simulator with published strength metrics. The one comparator with real walk-forward evidence (ISUNick) loses to the closing line on every season by its own account, has a smaller evaluation set (1,039 games, 200 sims) than ours (1,359 games, 20,000 sims), and shows the same under-scoring and under-dispersion as our row, which is mild support for the row's diagnosis that the missing piece is play-level tempo and strength information rather than a bug in our drive engine. We should keep MOD-33's play-level endgame direction and not look to this field for a better OT or tie-mass model: none of the inspected repos reports its OT rate against actual.

## Briefs for owner contact

None. Nothing here requires an owner's permission, because nothing will be copied. (ISUNick's README says MIT while its repo has no LICENSE file; if Luc ever wanted code from it rather than ideas, that would need the owner, and the brief would be: repo ISUNick/NFL-Play-by-Play-Game-Simulator; owner ISUNick; ask: add a LICENSE file matching the README's MIT line; case: its scoring-level fit is the one public technique aimed at the exact miss on our row. Not recommended now, since reimplementing the idea needs no permission. This is a note, not a request; nobody was contacted.)

## What I did not check

- No code read except three short named files (`calibration/platt.py`, `calibration/backtest.py` head, ISUNick's committed 2025 summary JSON) and one metrics CSV row; `era_fit.py`, the engine's overtime logic and `winprob.py` were named from the tree but not opened.
- Nothing run, nothing reproduced; every number above is the repo's own claim or its committed output, not verified.
- ISUNick's 2022-2024 and other-variant summary files were not read, nor the `hl8` variant; the gap between README and `_wf` file is shown for 2025 only.
- dgrifka's roughly 76 research documents were sampled (two read in part); aryarksub's `evals.py` and the `Multinomial.ipynb` notebook not opened.
- Repo search depth: 13 repo searches (5 domain terms, 8 metric or qualifier terms, 4 of which returned nothing) and 3 code searches, each returning at most about 20 results; four of the metric-term queries (Brier, log loss, exact margin, EPA) returned no repos at all, so the metric-term surface for this market is nearly empty and may hide repos whose strength numbers live only in results files. The one metric-adjacent set that did surface (walk-forward NFL win-probability and spread predictors, about a dozen repos, plus code hits such as kosedge/kosedge and georgemunoz1-ui/sports-model) was listed in the inventory but not inspected, since those are game-line regressors and market-blending pipelines, not simulators, and so outside this row's family.
- Private and unindexed repos, GitLab and non-GitHub hosts, and papers were not searched.
