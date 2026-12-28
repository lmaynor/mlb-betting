# Comb report: MOD-33 (mod-nfl-drive-v2), public NFL game simulators and score-distribution models

Combed 2026-12-27 by a Sonnet worker under the wave 2 contract. Read-only public inspection through the shared throttled GitHub helper; no clone, nothing run, no repo owner contacted. The full query record and every repo seen are in `INVENTORY.md` next to this report. Method: `beezy-docs/skills/github-model-comb/SKILL.md`, budgeted.

Registry note owed: this comb is not yet recorded on the MOD-33 row of `beezy-docs/WORKSTREAMS.md`. I did not edit that file (50 workers in flight); the note is owed by whoever batches the wave.

## Evidence versus the row text

No contradiction with the MOD-33 row. Two consistency points worth knowing before reading on:

- The row's v1 diagnosis (pregame strengths too shrunk, scoring about 2 points a game low) is echoed by the public field. The closest public simulator (ISUNick, below) reports in its own 2025 summary file a simulated margin SD of 12.08 against a real 14.35 and a mean simulated total of 43.5 against a real 45.9 (claims, not verified). A public EPA-ridge model (RB4000) reports a calibration slope of 1.43 (compressed). Compression of this kind is common to the field, not specific to our build.
- The row's "next version routes the endgame to a play-level two-minute submodel" has an existence proof in public: ISUNick ships play-level half-end and late-game tables. It does not, however, report overtime rate, exact-3 mass or any shape metric, so it is no evidence that the idea closes our 6.4pp OT miss.

The only MOD-33 evidence available on this branch is the registry row text itself. The `nfl-drive-sim-v2/` build report, preregistration amendment and `decision.tsv` that the row cites are not present on this base, so every statement below about our own numbers is taken from the row and is not re-derived.

## Headline verdict

**Pass on adoption. Borrow ideas (two primary, two minor). Nothing found beats what we run.**

In plain language: MOD-33 is our drive-level NFL game simulator, graded on whether its margin, total and win-probability outputs are accurate and calibrated, and whether its simulated score shape (how often games end by exactly 3 or 7, how often they go to overtime) looks like the real NFL. Its status is BELOW BAR, in refinement, with the residual miss concentrated in tie mass and overtime frequency. I combed the public field for NFL simulators and score-distribution models that report their own strength. The field is thin and young: nearly every serious-looking repo was created in 2026, most carry no license, and none reports the shape metrics that are MOD-33's actual open problem (exact-3, exact-7, overtime rate, final-two-minute points). The best public simulator loses to the closing line on Brier in every season by its own table. What the field does offer is two ideas aimed squarely at our open gaps: a per-integer key-number reweighting of a margin distribution, and a hierarchical play-level table design for the two-minute and half-end game. Neither is a model we lack; both are specified below as reimplementations from our own banks, each with a settling test that can kill it.

Scope of the read: 13 repos read (6 in depth with evaluation files or analysis documents; 7 on README, tree or a single document), 92 distinct repos recorded. 13 of 14 repo searches and 2 of 4 code searches used; the last two code searches failed on a GitHub rate limit (HTTP 429, shared account) and I did not retry them.

## 1. Per-repo grades (inspected in depth)

Grades use the rubric in SKILL.md: evaluation discipline, doctrine flags, contamination, activity, license. Every number below is the repo's own claim (README or published file), not something I reproduced.

### 1.1 ISUNick/NFL-Play-by-Play-Game-Simulator (the closest analogue)

- What it is: a play-by-play engine. Every snap is sampled from empirical tables built from nflverse play-by-play, keyed by down, distance, field zone, score and time left, with back-off to wider groups when a cell is small. It models the two-minute drill, timeouts, spikes, onside kicks and overtime, with joint ridge player ratings (QB, receivers, runners; line, pass rush, run defense and coverage as team units) and a logistic live win probability trained on simulated games.
- License: none reported by the API (default copyright; ideas only). 2 stars, created 2026-10-28, last push 2026-10-29: a day-old public repo, single author, maturity unknown.
- Evaluation, as claimed: walk-forward 2021-2025, tables for each season built only from the four preceding seasons, ratings from games already played, every game from week 5 on simulated 200 times, graded against the closing Vegas line. All-seasons table (1,039 games): picks winner 65.0% sim vs 68.0% Vegas; Brier 0.223 vs 0.209; margin mean absolute miss 10.2 vs 9.7. It states in its own words that it does not beat the market and that Vegas was better on Brier and margin error in every season.
- What is good: honest framing, season-by-season table, market used only as a yardstick (README claim), per-season table rebuild, a Platt-style slope "picked by log loss on earlier seasons only" (comment in `calibration/platt.py`), per-game seeds.
- What is weak or unverified:
  - Weeks 1-4 are excluded and the sample is 1,039 games, against our 1,359 full-season games. Metrics are Brier and mean absolute margin error; ours are RMSE, ECE, slope and shape metrics. The two are not directly comparable.
  - With 200 simulations per game the simulated win probability carries Monte Carlo noise that inflates Brier slightly.
  - The README table and the 2025 `_wf` summary file disagree on 2025: README says sim Brier 0.237 and Vegas 0.217, the `_wf` summary file says 0.242 and 0.2166. The data folder holds several 2025 variants (plain, `hl8`, `wf`), so which run the README table is from is unreconciled. That also hints at variant selection on the graded seasons (a handful of variants, no multiple-testing language seen).
  - The same 2025 summary reports margin correlation with result 0.317 against Vegas 0.513, and log loss 0.681 against 0.619. Compressed and clearly behind the market.
  - No log loss table, no ECE, no exact-3 / exact-7 / overtime-rate report anywhere in the README. Madden QB priors cannot be backtested (its own limit note).
- Doctrine: the market is used for grading only per the README; "scoring level matched to the season right before" is an outcome-based league constant, not a market input. Compatible as a model in principle. Not adoptable (license), and not better than what we run.
- Grade: B- as a process exemplar, C on strength. Borrow ideas B2 and B3 below.

### 1.2 greerreNFL/nfelotranslation

- What it is: a package that converts a win probability or a spread into a discrete margin PMF over -75..+75, then derives cover, push and expected margin from that PMF. Components: a recalibrator, a spread map, a generalized-normal margin shape, and a per-integer "Key" module (40 integer trackers with credibility weights and exponential decay across seasons).
- License: none (default copyright; ideas only). 2 stars, created 2026-05-09, last push 2026-08-01.
- Evaluation, as claimed: a published `analysis/` folder of numbered ANALYSIS.md files with n, tables, caveats and output CSVs. I read analyses 7 and 8. Analysis 7 (5,899 games, 2006-2025, folded to the favorite): pooled generalized-normal shape beta 1.60 (heavier tails than Gaussian), per-bucket beta between 1.53 and 2.07, KS distance lower than Gaussian in every bucket. Analysis 8 (5,011 games): observed exact-3 count 731 against 244.7 expected under the generalized-normal baseline (ratio 2.99, excess 9.7 points of probability); exact-7 435 against 225.9 (ratio 1.93); exact-6 1.38, exact-14 1.60, exact-10 1.34; dead zones at 9 (0.37) and 12 (0.49). Era split at 2015 (extra-point distance change) with per-season variance reported.
- Consistency with ours: the row's actual exact-3 rate of 14.64% over 2021-2025 matches the repo's 731/5,011 = 14.6% over 2006-2025. Two independent samples agree on the target we miss (we simulate 12.06%).
- Weak or flagged: its Recalibrator fits Platt corrections to market moneyline-implied probabilities to make training labels, and the baseline is conditioned on posted spread and win probability. As a model that is market-conditioned (doctrine flag). The key-number ratios, however, are computed from realized margins against a smooth baseline, which is what we would need. No license, so reimplement only.
- Grade: B+ on documentation and discipline, doctrine-flagged as a model, borrowable as an idea (B1).

### 1.3 renenunezg/momentumnfl

- What it is: weekly refit NFL power ratings from play-by-play: offense and defense points per drive fused with competitive-play EPA, a pace term, fitted home field, Student-t score distribution. Also picks, season and playoff pipelines.
- License: MIT. 1 star, created 2025-07-30, last push 2026-12-08.
- Evaluation, as claimed: parameters selected on 2016-2021; later seasons "have been inspected repeatedly, so they count as retrospective validation" (an honest disclosure). The closing line is used only to measure accuracy.
- Doctrine flags: the preseason prior blends the season win-total market, and the published margin is shifted toward the market line at a capped weight. A pure-model margin is published beside it, so the market-free number is separable. As a model with the market blend, incompatible; as a source of ideas, usable.
- Short read: `backend/model/distributions.py` is a six-line utility whose contract is that published SDs are standard deviations and the t-distribution scale is `sd * sqrt((df - 2) / df)`. Trivial but a clean convention.
- Grade: B on construction, doctrine-flagged. Borrow ideas B4 and the SD convention (B5).

### 1.4 RB4000/edge-picks

- What it is: opponent-adjusted EPA ridge ratings with a 6-week half-life, prior from last season pulled 40% toward average (worth about 5 games), pace times efficiency to projected points, home field entering once as points, Q4 snaps in decided games dropped (win probability outside 10-90%). Append-only ledger of frozen lines with CLV against the close.
- License: none (ideas only). 0 stars, created 2026-10-07, last push 2026-12-27.
- Evaluation, as claimed (`backtest_results.md`): walk-forward 2022-2025, 1,139 games, against nflverse closing lines. All picks 547-563-29 (49.3% against 52.4% break-even, p 0.98); margin mean absolute error 10.09 vs closing line 9.54; calibration slope 1.43; correlation with closing margin 0.83. A parameter-sensitivity table is printed and explicitly "not used to choose parameters". It states plainly that following every pick would have lost money. Its own NCAAF note reports a v1.0 margin SD of about 5 against the market's 13, later fixed.
- Doctrine flag: projected scores are shifted down by the median gap between model and market combined scores across earlier games (a market-calibrated step).
- Grade: B for honesty; no edge claimed; strength layer resembles our kept fix 1. Borrow idea B4 (garbage-time filter).

### 1.5 grant-jones1/NFL-model

- Elo with margin-of-victory multiplier, tuned on 2013-2021, scored on 2022-2025. Claims out-of-sample Brier 0.2212 against 0.2095 for the no-vig market on the same 2022-2025 games, forward forecasts committed before kickoff. MIT, 0 stars, created 2026-09-24, last push 2026-11-08. Clean split, honest. It is an Elo model; nothing for a drive simulator except a reference point (an Elo moneyline sits 0.012 Brier behind the market, per its claim). Pass.

### 1.6 dgrifka/nfl_simulator

- Not a pregame model. It is a retrospective "deserve-to-win" meter: given the plays each team ran in a finished game, how likely was the home side's play to win. MIT, 6 stars, created 2026-09-02, last push 2026-11-24. Despite the name it has no overlap with a drive simulator.
- Worth noting for process: a large `docs/research/` series with pre-registration written before the code exists, a power number attached to every threshold, interval-coverage checks on synthetic known-truth games, and a documented gate amendment process. I read documents 10, 16, 19 and 28. Document 16 cites 155 overtime games 2016-2025 in which the first-possession team won 86 of 145 decided games (59.3%); that is a claim from its own data and easy to recompute from nflverse.
- The README's "scale of record" note (a residual SD fit to realized rates already contains sampling noise that the draws then add again, so the draw scale subtracts it) is a sound caution for any sim that adds noise on top of a rating fitted to noisy outcomes.
- Grade: A- on process, not applicable as a model. We already pre-register; nothing new to adopt beyond one diagnostic datum (the first-possession win rate, in B2's test).

### 1.7 README-level reads (5)

- jackc625/nfl-predict (MIT, 2 stars, pushed 2026-12-22): calibrated logistic win probability plus XGBoost margin and total, blended with the market, with a leakage-gated 6 PM-day-before lock. Its README says no model has shown it beats the market and that earlier results were rebuilt after the inputs (closing lines known only at kickoff, flat-filled weather) were found defective, with the earlier results kept and labelled "not evidence". Market-blended, so incompatible as a model; the candour is the only borrow and we already practise it. Pass.
- ryanpmcintire/nfl_py3 (MIT, 17 stars, pushed 2026-12-26; one doc read): cover-probability classifier using the closing spread as a feature (doctrine flag). It publishes a null: adding PageRank and HITS schedule-graph features to a market-context set worsened Brier (0.250420 to 0.250606), with a time-weighted ridge/SRS rating as the required comparator. Pass; useful as a data point that graph-style strength ideas have not paid in public.
- dylanjaynes/nfl-model (MIT, 0 stars, R): pbp plus drive Monte Carlo, but "anchored back to the market with Bayesian shrinkage", and best bets chosen by a six-year parameter search scored on Brier over the same years (selection on the evaluation). Doctrine flag and contamination. Pass.
- tim-foldy-porto/nflsim (no license, 2 stars): full play engine with histogram sampling and a 1.5-season half-life, but no backtest, calibration or evaluation text. No evidence. Pass.
- aryarksub/NFL_Markov (MIT, 0 stars), pulkitahuja0/drive-markov-chain (MIT, 0 stars), randykleckner/playerprop (no license, one doc read): Markov and drive-state demonstrations without gradeable evaluation. The drive-markov repo states that it excludes drives that end without a terminal state (for example truncated by the half). If our empirical drive tables do the same, that excludes exactly the end-of-half region where our overtime and final-two-minute misses live; worth a one-line check of our own tables (we cannot see them from this branch). The playerprop V2 engine doc says overtime and penalties are omitted. Pass on all three.

## 2. Borrow list

Everything below is a reimplementation from our own banks. The unlicensed sources (ISUNick, nfelotranslation, RB4000) are ideas only; MIT sources (momentumnfl) permit adaptation, but nothing here is worth adapting code for. Each item names the settling test. Test windows follow the row's own protocol: parameters tuned on 2020 only, graded on 2021-2025 with paired comparisons, bars inherited unmoved from the preregistration (RUL-20261203-C as the row cites it). These are proposals for owner decision; I am not a design authority and none touches the preregistration.

**B1 (primary, calibration prong and shape gate): per-integer margin reweighting on the simulator's own PMF.**
- Source idea: nfelotranslation's Key module (per-integer observed-over-expected ratios for the 40 integers around zero, credibility-weighted so rare integers stay near 1, exponentially decayed across seasons so the layer follows drift, win probability held fixed, then renormalized).
- Map: MOD-33's exact-3 miss (12.06% simulated against the [12.6%, 16.6%] band; actual 14.64%) and exact-7. The row records that the residual tie mass cannot be recovered from any drive-level state and that a shift-plus-temperature calibration collapsed exact-3 from 11.94% to 5.94%; the narrowed calibration deliberately left the PMF untouched. A per-integer ratio layer is a different mechanism that has not been tried (it adds mass at an integer rather than reshaping the whole curve).
- Settling test: per fold, fit ratios on the simulator's own PMF versus realized margins from earlier seasons only, apply to the held-out season, renormalize and keep the ML probability (sum of positive-margin mass) fixed. Score on exact-3 and exact-7 against the band, the margin PMF log score on actual margins (paired past noise vs raw), and spread ECE after the existing Platt step. Kill if the exact-3 gain is bought with a worse margin PMF log score or if the spread ECE worsens.
- Honest cost: this patches the symptom, not the cause. The row's own diagnosis puts the cause in within-drive tempo; a PMF layer would pass the shape gate without fixing that. Whether a post-hoc PMF layer is acceptable to the preregistration (it is the same class as the kept Platt layer, but touches a distribution the owner chose to leave alone) is an owner decision. Also check what the contest-sportsbook key-number-weights null recorded in the project memory index (2026-11-17, "measured sigmas (key-number weights = null result)") actually tested before spending effort; I did not open it.

**B2 (primary, planned two-minute submodel): hierarchical play-level tables for the half-end game.**
- Source idea: ISUNick's `half_snap`, `half_timeout`, `half_spike`, `late_timeout`, `fourth_half_end` and `fourth_down_late` tables, built by `data_prep/build_half.py` with a ladder of keys from most to least specific (levels L1 to L6; the file's key lists include a half-window bucket, field zone, timeouts flag and down, among others I did not decode) and a minimum play count per level (60 for snaps, 40 for timeouts, per the constants in the first 3,000 characters I read).
- Map: the row's item to route the endgame to a play-level two-minute submodel while the rest of the engine stays drive-atomic; the final-2:00 points miss in both halves and the OT rate (12.58% simulated against 6.18% actual).
- Settling test: from nflverse play-by-play, build the tables for each test season from earlier seasons only, then replay the final two minutes of each half and overtime from real game states in the 2021-2025 bank. Score final-2:00 points per half against actual, overtime rate and first-possession win rate (the 59.3% claim in dgrifka's document 16 is a cheap cross-check to recompute) against actual. Kill if the OT miss stays above the 2.0pp kill line the row cites or if final-2:00 points do not move toward actual.
- Honest cost: ISUNick does not report OT rate, tie shape or two-minute points at all, so this is a design template, not evidence that the approach works. Its own game-level results are compressed and behind the market. The row already plans this item; the borrow is the back-off table design and a worked example, nothing more.

**B3 (minor, strength layer): joint ridge ratings with out-of-sample shrinkage and a long QB window.**
- Source idea: ISUNick credits each completed pass to QB, receiver, offense and defense simultaneously, picks the strength of shrinkage toward the position mean on games the fit never saw, and rates QBs over three seasons with a 40-week half-life. It also reports that giving receivers and runners the longer window was "a wash" on Brier.
- Map: kept fix 1 (opponent-adjusted EPA/play and success-rate ratings, QB multiplier 0.65). Test: replace the fixed QB multiplier with a long-window QB term tuned on 2020 only and check paired margin RMSE on 2021-2024 against the row's 13.319. Low expected value; the row's own tuned strength layer already moved RMSE only 0.065 pooled. Do after B1 and B2, or not.

**B4 (minor, strength layer and totals): competitive-play filter and a points-per-drive channel.**
- Source ideas: RB4000 drops Q4 snaps once win probability is outside 10-90%; momentumnfl fuses offense and defense points per drive with competitive-play EPA. Neither is stated in the row as tried.
- Test: add each as a candidate channel in the strength layer, tuned on 2020 only, scored on paired margin and total RMSE 2021-2024 against the row's 13.319 and the 13.40 total bar (our total RMSE sits unmoved at 13.475). Kill on no paired improvement past noise. The totals shortfall (simulated scoring low) is the reason to try; the drive channel is the closest public form of that idea.

**B5 (convention only): standard-deviation contract.** Adopt the one-line convention that any published `*_sd` is a standard deviation and any heavier-tailed scale is `sd * sqrt((df - 2) / df)` (momentumnfl, MIT). No test needed beyond a unit test on our side.

**Not borrowed, on purpose:** any market-blended step (momentumnfl, jackc625, dylanjaynes, nfl_py3), the Recalibrator in nfelotranslation (market-labelled), and RB4000's median shift to market totals. These are incompatible as models under our doctrine that the market is witness and benchmark, never an input. The nfelotranslation generalized-normal shape (pooled beta 1.60; 1.53 to 1.80 in well-sampled buckets) can serve as a read-only diagnostic of our simulated margin tails; I do not propose it as a replacement distribution.

## 3. Verdict on the rest

Nothing found beats what we run, and nothing gets adopted. The rest of the field splits into: season, playoff and win-total simulators (not game-level score distributions); fantasy and DFS simulators; toy or game projects; Elo and win-probability classifiers with no walk-forward or market comparison visible; overtime-strategy and Markov coursework; and descriptive two-minute analyses. Four repos in the walk-forward search (whoizJAKE/nfl-predictor, morganzietz/nfl-stats, josh-silverman/nfl-ats-predictor, stevopotpie/gridline) look like real walk-forward efforts against the close, but all four are team-level ratings or spread models, not drive simulators, and I did not open them; they belong to a ratings or spread row. The greerreNFL nfelo family (nfelo itself has 69 stars and a NOASSERTION license) is a rating system and was seen, not opened.

One more reading of the field: the public simulators and ridge models that publish their own diagnostics are compressed and lose to the close. That is the same state as our v1, and it supports the row's treating calibration and compression as the work, not as a sign the architecture is wrong.

## 4. Briefs for owner contact

None. Every borrow is a reimplementation of an idea from our own data; no license exception or permission is needed, and I did not contact anyone. If the owner later wants to adapt code rather than reimplement (for example nfelotranslation's Key module), that would require a license from an unlicensed repo and a brief would be prepared then.

## 5. What I did not check

- No code was read beyond four short named files (`calibration/platt.py`, `data_prep/build_half.py` and `calibration/era_fit.py` on the first 3,000 characters each, and `distributions.py` in momentumnfl) and the published analysis documents named above. Leakage, fit-window construction and variant selection in every repo are unchecked. Every repo number in this report is the repo's own claim.
- Nothing was run and nothing was reproduced. In particular I did not reconcile ISUNick's README table with its 2025 `_wf` summary (see 1.1).
- Search depth: 13 repo searches, 2 code searches that returned results (noise), and 2 code searches that failed on a GitHub rate limit (HTTP 429) and were not retried; GitHub search ANDs terms, results are limited to the first 15 per query, and the cross product of domain terms and metric terms (ECE, CLV, log loss variants, "walk forward" phrasings) was only partly run. Hits beyond the first 15 of each query were not read. Possible misses: a repo that reports shape metrics (tie mass, overtime rate) under vocabulary I did not search ("push rate", "key numbers", "OT rate", "regulation tie").
- The `nfelo` family, the four walk-forward spread repos named above, and `keelstats-mcp` were seen but not opened.
- Our own MOD-33 build report, preregistration amendment and `decision.tsv` are not on this base, so none of our numbers were re-derived or checked against the row. I did not open the contest-sportsbook key-number note cited under B1.
- Star counts, license fields and push dates are API values on 2026-12-27; dates in the inventory show many 2026 repos created within weeks, so activity says little about durability.
