# Neon consult pack: MOD-16 NBA player turnovers (mod-tov-v1), design review owed on a probability-only PASS whose price bar cannot be graded

Date: Dec 27, 2026. Registry: MOD-16 mod-tov-v1 (MOD-TOV-v1). The framework checker lists MOD-16 among the backfill rows (FRAMEWORK-BACKFILL-2026-12-18.md, line 48); this pack follows the standing pack format (MOD-03 and MOD-68 packs). Related IDs as they appear in the registry: MOD-04 (cluster (f), turnovers venue probe), MOD-17 (mod-ddtd-v1, the precedent the row cites), MOD-14 (mod-stl-v1) and MOD-28 (mod-stl-v2) (opponent-turnover context siblings), OPS-38 and OPS-39 (backtest prep and fleet backtest, both say turnovers has no price source), OPS-193 (Dec 11 NBA prop-family backtests, "turnovers ... family locked"). Source documents: beezy-ops/mod-tov-v1/BUILD-REPORT.md, beezy-ops/mod-tov-v1/outputs/ (metrics.json, fitted_params.json, kill_ledger_row.json), beezy-ops/WAVE-4-COMPLETION-2026-12-02.md, beezy-ops/BACKTEST-PREP-2026-12-02.md, beezy-ops/backtest-program/BACKTEST-REPORT.md, beezy-ops/mod04-turnovers-probe-design-2026-11-25.md, beezy-ops/mod04-turnovers-probe/, beezy-ops/argon-rulings/RUL-20261124-sota-models-verbatim.md, RUL-20261201-C-bestbook-proxy-addendum.md, RUL-20261127-modeling-architecture-verbatim.md, and the comb report beezy-docs/research_notes/mod16-comb/REPORT.md (branch beezy-ops/sonnet-comb-mod16).

Decision this unblocks: the Neon design review the framework gate asks for on MOD-16 (comb or skip note, Neon ruling file, build/grade report, registry row). Concretely it settles three things the row leaves open: what status the row should carry when four accuracy bars pass and the fifth (the price-based blend witness c*) has no data to be graded on; whether the Dec 1 BestBook-scope ruling or the Nov 24 freeze governs turnovers work; and what evidence would make the price bar gradeable. Nothing is served, wired, weighted or armed on the strength of this pack, and nothing places money.

READ FIRST, before submitting (what is on git, and where the evidence disagrees with itself):

1. **The row says it was built; two earlier rulings on git say turnovers must not be built until a venue probe passes. The row does not mention this.** RUL-20261124-sota-models (section (f)) is headed "DO NOT BUILD NOW" for NBA turnovers and states that building for markets with no observed betting venue "is explicitly blocked by this ruling" (its words, line 17). The MOD-04 probe design note says "Turnovers MODELING stays frozen regardless of the probe outcome; a pass only makes Cluster (f) eligible for Luc's unlock decision." RUL-20261127-modeling-architecture says to kill the turnovers probe "cleanly on Dec 3 if still unposted". The build then ran Dec 2 under RUL-20261201-C ("if BestBook's 27-book normalized tape lists a market, Beezy models it from the bottom up"; Market 15 is MOD-TOV-v1, fit date Dec 10, "BINDING FOR IMMEDIATE EXECUTION"). The row cites RUL-20261201-C's c* bar but neither the Nov 24 freeze nor its venue-probe unlock condition. I cannot tell from git whether the Dec 1 ruling was meant to lift the Nov 24 freeze for turnovers; that is Question 1.
2. **The Dec 1 ruling's premise about turnover prices does not match what the banked data shows.** RUL-20261201-C (section 2.4) says BestBook "has liquid 27-book panels" on NBA turnovers. BACKTEST-PREP-2026-12-02.md says the BestBook tape "carries ~114 lines total (Dec 2026)" for turnovers and that no other price source exists (not in the BP library manifest, no Kalshi series). The MOD-04 probe, which scanned ProphetX, Kalshi, Novig and seven recreational books (not BestBook as such), recorded turnovers posted nowhere on all five of its banked days. The code on git does map a BestBook market code to turnovers (ev/bestbook_events.py maps "nbato" and "to" to "turnovers"), so the feed has a slot for it; whether it posts at useful depth is not shown by anything on git.
3. **The row's own status text contains the gap, and it is the whole question.** The row calls the build "PASS as a calibrated probability-only model on an accuracy-only grade" and says the ruling's c* bar is "UNGRADEABLE-ON-PRICE". BUILD-REPORT.md states "The PASS verdict rests on the accuracy bars alone and does not count the price bar as passed." So "PASS" here means four of four gradeable bars, with one bar not graded; it does not mean five of five.
4. **The pooled grade uses lines 0.5 to 3.5; the ruling names calibration across 1.5, 2.5, 3.5, 4.5.** BUILD-REPORT.md: "the pooled grade and the bars use the brief's grade lines 0.5 to 3.5" (4 lines, 136,140 graded rows = 4 x 34,035). RUL-20261201-C: "Out-of-Fold Beta Calibration across 1.5, 2.5, 3.5, 4.5 lines". The row's text says "all rungs 0.5-4.5 graded". Line 4.5 is graded and reported per line (table below) but is not in the pooled bar figures. The per-line figures are all inside the bars, but the bars are written on the pooled population. This is Question 4.
5. **The kill ledger's baseline is a flat-prior model, not a market.** The row's kill ledger (flat-prior LL 0.51914 vs treatment 0.47095) is a comparison against the artifact the market was held under, not a comparison with any price. The report says the turnovers flat prior "is not information-free" (slope 0.942) so the gap measures the rate model's value over a minutes-only model. It carries no evidence on price value.
6. **Probe readout and days 2 to 7 are only partly on git.** Banked probe days on git: Nov 25, 26, 27, 28, 29 (Nov 26 was Thanksgiving, not a game day, per the design note). Nov 30, Dec 1, Dec 2 and the compiled READOUT.md (due Dec 3) are not on git. All five banked files show zero venues posting. The "Dec 15 Prop Liquidity Recorder" the build report cites as a remaining gate is not described in any file I found on git.
7. **The comb found nothing that changes the grade.** See the comb section; its own contradiction check says "No contradiction" with the row.

## Verified state (what was read, from git, Dec 27, 2026)

- The MOD-16 registry row (beezy-docs/WORKSTREAMS.md line 560, base branch origin/beezy-ops/sonnet-registry-refresh).
- On git, read in full: BUILD-REPORT.md, outputs/metrics.json, fitted_params.json, kill_ledger_row.json, code/build.py (grep and sections), WAVE-4-COMPLETION-2026-12-02.md, BACKTEST-PREP-2026-12-02.md, the fleet backtest report entries for turnovers (BACKTEST-REPORT.md lines 33 and 131; lanes/nba_section.md line 67), the three rulings named above, the probe design note and the five banked probe files, the comb REPORT.md and INVENTORY.md.
- NOT on git: outputs/graded_rows.parquet (the 136,140 graded rows) and outputs/build.log (listed in the report but absent from beezy-ops/mod-tov-v1/outputs/); the Nov 30, Dec 1, Dec 2 probe files and READOUT.md; the Dec 15 Prop Liquidity Recorder read; any BestBook turnovers tape or price panel; anything after Dec 2 about MOD-16 itself (the registry has no later MOD-16 entry).
- The registry has no other row that cites MOD-16 as a dependency. MOD-04 and OPS-193 mention turnovers (frozen / family locked); I did not read every row that mentions "TOV".

## Fact 1: the bars (quoted from the row and its governing ruling)

Row status, verbatim: "BUILT + GRADED Dec 2, 2026 (wave 4): PASS as a calibrated probability-only model on an accuracy-only grade (no historical turnover price source exists anywhere in the banked data, so the ruling's c* bar is UNGRADEABLE-ON-PRICE, MOD-17 precedent; no panel fabricated)."

Row result sentence, verbatim: "Holdout >= 2024-10-01, exp. minutes >= 20 (n = 34,035; all rungs 0.5-4.5 graded): pooled LL 0.4709, slope 1.006, ECE 0.0057, bias -0.57pp, dispersion IQR at L=2.5 = 0.242 vs 0.14 floor, kappa 1.000; era bias stable (-0.52pp / -0.61pp, no steals-style drift)."

The row does not quote the bars' thresholds. They are stated in two places on git:

- RUL-20261201-C, Market 15 (verbatim): "Holdout Bars: ECE < 0.028, b_cal in [0.85, 1.15], IQR(p_TOV | L = 2.5) >= 0.14, and c* >= 0.15 vs BestBook TOV panel." (The ruling prints "b_cal ∈", ASCII-fied here.)
- BUILD-REPORT.md bar table adds a fifth, probability-side bar, bias under 1.25pp absolute. The Market 15 text does not list a bias bar. The 1.25pp figure appears in RUL-20261201-B (line 98: level bias "< 1.25pp at p = 0.50", with |a| < 0.05) as a general calibration bar; whether it applies to Market 15 is the build's reading, not shown in Market 15's own text.
- RUL-20261124 section (f), the earlier gate, if the market were ever served at weight above zero: "mandatory shadow grading against captured live lines for >= 28 days AND n >= 500 all-rows before serving at c > 0 (same gate: slope [0.75, 1.33], ECE <= 0.035, beat market LL & Brier)".

So the bars are not the same in the two rulings: [0.85, 1.15] and ECE < 0.028 (Dec 1) against [0.75, 1.33] and ECE <= 0.035 (Nov 24), plus an n and a shadow-duration requirement in the Nov 24 text that the Dec 1 text does not repeat. The build graded the Dec 1 bars. Which governs is Question 2.

## Fact 2: landed evidence (BUILD-REPORT.md and outputs/, labeled)

All figures below are DEV-STYLE out-of-time HOLDOUT figures on box-score outcomes (accuracy only). There is no paper, live or realized price figure for MOD-16; none exists. Fit window: game_date before 2024-10-01 (max 2024-06-17). Holdout: game_date on or after 2024-10-01 (min 2024-10-22), expected minutes at least 20, n = 34,035 player-games (rows excluded: 570 quarantine, 0 leak drops; universe 112,345 rows, 111,775 after filters). Seasons in the holdout: 2024-25 and 2025-26 (the report does not state the last holdout date).

Pooled over grade lines 0.5 to 3.5 (136,140 graded rows):

| Statistic | Shipped model | Raw (uncalibrated) | Flat prior | Bar | Source |
|---|---|---|---|---|---|
| Log loss | 0.4709 (0.470950) | 0.4736 | 0.5191 (0.519140) | none stated | metrics.json |
| Calibration slope | 1.006 | 1.073 | 0.942 | [0.85, 1.15] | metrics.json |
| ECE (10 equal-mass bins) | 0.0057 | 0.0153 | 0.0240 | < 0.028 | metrics.json |
| Bias | -0.57pp | -1.10pp | -2.01pp | < 1.25pp (report only) | metrics.json |
| Dispersion IQR of p at L = 2.5 | 0.242 | 0.209 | 0.102 | >= 0.14 | metrics.json |
| Kappa (realized vs fitted NB variance) | 1.000 | not given | not given | no bar stated | metrics.json |
| c* blend witness vs BestBook TOV panel | not computed | n/a | n/a | >= 0.15 | metrics.json: "UNGRADEABLE-ON-PRICE" |

Paired result against the flat prior (kill ledger, kill_ledger_row.json): baseline_LL 0.519140, treatment_LL 0.470950, paired SE 0.0011964 (game-cluster bootstrap), mean difference -0.04819 (95% interval [-0.05055, -0.04575]), slope_before 0.942, slope_after 1.006, verdict PASS. This is a dev-style paired difference on the same holdout population; it is not a price comparison.

By line (shipped variant; BUILD-REPORT.md table):

| Line | Base rate | Log loss | Slope | ECE | Bias |
|---|---|---|---|---|---|
| 0.5 | 75.9% | 0.4990 | 1.026 | 0.0103 | -1.03pp |
| 1.5 | 46.4% | 0.6067 | 1.009 | 0.0107 | -0.54pp |
| 2.5 | 24.8% | 0.4763 | 0.987 | 0.0092 | -0.54pp |
| 3.5 | 11.9% | 0.3019 | 0.971 | 0.0061 | -0.16pp |
| 4.5 (priced and graded, not in the pooled bars) | 5.2% | 0.1654 | 1.011 | 0.0032 | -0.01pp |
| Pooled 0.5 to 3.5 | 39.8% | 0.4709 | 1.006 | 0.0057 | -0.57pp |

Era-split bias (pp): 2024-25 and 2025-26 pooled -0.52 and -0.61; by line: 0.5: -1.07 / -1.00; 1.5: -0.17 / -0.91; 2.5: -0.61 / -0.46; 3.5: -0.24 / -0.07.

Model facts that matter to the questions (BUILD-REPORT.md, fitted_params.json):

- Mean repair: rate_used = r_pop + s * (tov36_mu - r_pop), r_pop = 1.9678 per 36, s = 0.730 estimated on 55,665 fit-window rows with exposure above zero; five out-of-fold refits give s between 0.72 and 0.74.
- Dispersion: base alpha 0.005 is the lower edge of the search grid (grid: 0.005, 0.01, 0.025, 0.05, 0.08, 0.11, 0.14, 0.2, 0.3). The ruling's alpha of about 0.11 reads 314 fit-log-likelihood points worse than 0.005 (fit LL -73,194.0 vs -72,879.9, from the profile in fitted_params.json). Per-row effective dispersion carries the priors' posterior variance (mean alpha_eff on the holdout 0.057). Kappa 1.000.
- Opponent defensive-disruption context (the one context term tested): gamma = 0.72, fit-window log-likelihood gain +80.8, adopted under a rule set before fitting (out-of-fold paired difference below -1.96 SE): OOF difference -0.00092 (SE 0.00019, interval [-0.00129, -0.00054]); holdout paired difference -0.00143 (SE 0.00019, interval [-0.00180, -0.00108]), reported as confirmation only. The term's standard deviation across player-games is 0.0658.
- Calibration: out-of-fold Beta (logit-linear) per line per variant, fit on fit-window rows only (donor 33,593 player-games, expected minutes at least 20); fold parameters (s, alpha, gamma) were refit inside each of five folds.
- Run discipline: the report states a single shipped run with no rerun, and that the holdout was read for grading, with context adoption decided on the fit window.

## Fact 3: other git evidence on the price side

- BACKTEST-PREP-2026-12-02.md (turnovers row): "No historical price source exists: not in the BP library manifest at all, no Kalshi series, BestBook tape carries ~114 lines total (Dec 2026)", verdict "NO - price side missing. Accuracy-vs-baseline only". Steals, blocks, double-doubles and first basket each have price frames; turnovers has none.
- BACKTEST-REPORT.md and OPS-39 (Dec 3): NBA turnovers "UNGRADEABLE-ON-PRICE: accuracy against the flat prior is excellent (+0.0482 plus or minus 0.0013, every bar passes); no turnover price source exists in any bank". OPS-193 (Dec 11): turnovers "no historical turnover price source exists in the bank; family locked".
- MOD-04 probe, banked days (all in beezy-ops/mod04-turnovers-probe/): Nov 25 (game day, 9 games), Nov 26 (not a game day), Nov 27, 28, 29. In every file, summary: venues_posted = [], any_exchange_posted = false, rec_books_posted_count = 0. Day 1 evidence (design note): ProphetX 835 NBA markets with no Turnovers category; Kalshi families NBA_POINTS, REBOUNDS, THREES, GAME_MONEYLINE/SPREAD/TOTAL only; the recreational-book board carried 852 rows for the date across 10 stats with 0 turnovers rows. The unlock condition was: posted on at least 1 automated exchange or at least 3 recreational books on at least 5 of 7 game nights, two-way vig at most 7%, playable limits. Four game nights are on git and none posted; the remaining three and the readout are not.

## Comb verdict and borrow list (beezy-docs/research_notes/mod16-comb/REPORT.md, branch beezy-ops/sonnet-comb-mod16; stated neutrally)

Verdict as written: "Pass. Nothing found beats or informs the model we run on its own terms; two small process borrows and one data-availability lead." Eleven repos graded (one over the ten-repo depth cap), 12 repo searches and 3 code searches; contradiction check "No contradiction" with the row. Exactly one repo contains a turnovers model (Wynne2/True_Prob_AI: a heuristic projection with a hand-clamped opponent pressure factor, no reported evaluation, no license). Honest evaluators found in the set (Roho9/nba-props, anaborne/kalshi-prop-calibration) report that the market beat their models; neither has a turnovers result. All grades are README, doc or tree-level; nothing was run; every performance figure is the repo's own claim.

Borrows, each with its settling test:

1. Midpoint-artifact audit for prediction-market scoring (from anaborne/kalshi-prop-calibration, MIT). The claim: scoring a forecast against a mid when one side of the book is missing can manufacture a Brier "win". Settling test: on any banked Kalshi prop sample, split observations by two-sided versus one-sided quotes and recompute the model-vs-market Brier difference on each split; the claim is confirmed or killed by whether the sign flips. Applies to MOD-16 only if a turnover Kalshi ladder is ever banked (none is, per the probe).
2. Paired-CI table on log loss versus market with the walk-forward blend weight as a diagnostic (from Roho9/nba-props, no license, ideas only). Settling test: on the first banked turnover price sample, report model, calibrated model, de-vigged price and baseline LL with 90% bootstrap intervals on model-minus-market; if the interval excludes zero in our favor the c* bar is graded, otherwise the verdict stays probability-only. The comb says not to adopt the blend itself (doctrine).
3. Price-bank capture pattern (from merrittocratic/nba-props and ron2k1/courtside-showcase, both unlicensed): open, morning, close snapshots, exclusive-create raw files, a request manifest, closing line archived and de-vigged against a sharp reference. Settling test: not statistical; whether a turnover-market capture could start forward within an existing capture budget. This is a lead only: a README-level claim (Roho9) says The Odds API carries a turnovers market; nothing was fetched to confirm coverage, depth or historical availability.

The comb also lists, as a possible owner brief, using Wynne2's turnover pressure-factor as code (unlicensed); it says this is not needed because gamma = 0.72 already covers the idea. No brief is owed.

## Questions for Neon

Each question lists the evidence needed to answer it from this pack.

1. **Which ruling governs turnovers work: the Nov 24 freeze, or the Dec 1 BestBook-scope rule?** Evidence: READ FIRST items 1 and 2. RUL-20261124 section (f) is "DO NOT BUILD NOW" behind a 7-day venue probe with a stated unlock condition, and the MOD-04 design note says modeling stays frozen even on a probe pass pending Luc's unlock decision. RUL-20261201-C makes MOD-TOV-v1 Market 15 (Dec 10 fit date, "BINDING") on the premise of "liquid 27-book" BestBook turnover panels. The banked evidence for that premise is ~114 BestBook turnover lines in Dec 2026 and probe days (Nov 25 to 29) with zero venues posting; the probe did not scan BestBook itself. Does the Dec 1 scope rule supersede the Nov 24 freeze for MOD-16, so the Dec 2 build stands as authorized work, or does the freeze still bind, in which case what is MOD-16's status? Is the venue probe's unlock condition still required for any use beyond offline research?

2. **Which bar governs, and what status does the row carry?** Evidence: Fact 1 and Fact 2. Dec 1 bars (ECE < 0.028, slope [0.85, 1.15], IQR >= 0.14 at L = 2.5, c* >= 0.15) were graded: four pass, c* not graded because no price data exists. The Nov 24 text for a model served at c > 0 asks for 28 days and n >= 500 shadow-graded against captured live lines, slope [0.75, 1.33], ECE <= 0.035, and beating market LL and Brier. The row labels the result "PASS ... probability-only", citing the MOD-17 precedent. Is "PASS as probability-only" the right label when one of the ruling's bars is ungraded, or should the row read differently (for example partial, or blocked on the c* bar)? Is the bias bar (under 1.25pp, in the build report and RUL-20261201-B but not in Market 15's text) part of Market 15's bar set? The pack makes no case either way.

3. **What price evidence would make the c* bar gradeable, and may forward collection start before the freeze question is settled?** Evidence: Fact 3. No historical turnover price exists in the BP library, Kalshi or the BestBook tape beyond ~114 lines in Dec 2026; the probe found no exchange or recreational book posting on the four game nights banked. The Nov 24 text sets 28 days and n >= 500 all-rows for shadow grading at c > 0; the pack contains no stated sample size for the c* >= 0.15 test (Market 15's text gives none). Comb borrow 3 (price-bank capture) and borrow 2 (paired-CI table) are the only candidate mechanisms on the record. What minimum price sample (source, number of rows, number of nights) would Neon accept as making c* gradeable, and which source (BestBook tape, an exchange, a recreational book)? Should a forward turnover capture be started at all, given Question 1?

4. **Do the build's declared choices count as "built to the ruling"?** Evidence: BUILD-REPORT.md "Declared deviations" and Fact 2. (a) The ruling's decomposition into bad-pass, lost-ball and offensive-foul channels was not built: PBP lives under ESPN ids with zero overlap against DUCK-02 ids and the priors carry no channel split; no name bridge was rebuilt; the total-rate model was fit instead. (b) The Ball-Handling Burden Surge feature (T3) was not built: it needs injury and lineup inputs outside the sanctioned tables. (c) The target is turnovers counts from a per-36 priors rate through the minutes mixture, not turnovers per 100 on-court team possessions; opponent possession context enters through the adopted disruption multiplier. (d) Measured base alpha 0.005 replaces the ruling's about 0.11 (314 fit-LL points worse). (e) The pooled grade uses lines 0.5 to 3.5; the ruling names calibration lines 1.5 to 4.5 (READ FIRST item 4); per-line values for all five lines are in the table and all sit inside the bars. Are (a) to (c) acceptable as a v1 build, or do they leave the build short of the ruling? Which line set defines the pooled bar? Does the measured alpha stand?

5. **Is the evidence base adequate and independent enough to count?** Evidence: Fact 2. The holdout is a historical out-of-time window (2024-10-01 onward, two seasons), not forward data. It was read once for grading, with calibration and context adoption fit on the fit window only. No sealed holdout or vault is described anywhere for MOD-16; the question of sealed data does not arise from the record, and I found nothing on git that opens one. Variants tried, as stated in the report: two model variants (main and opponent-context), one context term tested (the report says the lane tests at most one and names ball-handling burden via priors ast36 share as a candidate it did not test), a nine-value alpha grid, five folds, five lines; the adoption rule was fixed before fitting and the holdout confirmed it. The report applies no multiplicity penalty and states none was needed; the pack cannot say whether the count is sufficient. The kill-ledger baseline is a flat prior with slope 0.942 (not information-free), because no priced set exists. Is the flat prior the right null for the kill ledger on a market with no price, and is one historical holdout adequate for an accuracy-only PASS? Is any multiplicity adjustment owed for the variants listed?

6. **What downstream use of the probabilities is in scope?** Evidence: BUILD-REPORT.md "Race recommendation": enter in shadow "as a standalone probability for population-side research use" and as the PROXY-IV upstream witness for MOD-STL-v1 and MOD-AST-v2; not to be quoted against any price, blended with consensus, or used for execution until a TOV panel is banked and c* can be run; "the ruling's liquidity gate (the Dec 15 Prop Liquidity Recorder read on Kalshi turnovers fee drag) still applies before any execution use". The Dec 15 recorder read is not on git. Does Neon accept shadow-only research use and the upstream-witness role as in scope while the price bar is ungraded? (The registry shows MOD-14 and MOD-28 using an opponent-turnover context built from duck02 and priors, not from MOD-16 outputs, so I do not know whether MOD-16's outputs are consumed anywhere; that is unproven.)

Standing questions: (i) what this ruling unblocks is the checker's OWED-NEON or backfill status for MOD-16 and the row's label; it does not unblock any serving, weight or order; (ii) no sealed holdout or vault is in play, so nothing here asks to open one; (iii) multiplicity is addressed in Question 5 with the counts the report states.

## Landed grade (filled from git where the numbers exist; blank where they do not)

Accuracy grade, from git (see Fact 2): filled below.

| Slice | n player-games | Log loss | Slope | ECE | Bias | Dispersion IQR (L=2.5) | Status |
|---|---|---|---|---|---|---|---|
| Pooled, lines 0.5 to 3.5 | 34,035 (136,140 rows) | 0.4709 | 1.006 | 0.0057 | -0.57pp | 0.242 | all four accuracy bars pass (per BUILD-REPORT.md) |
| Line 4.5 (not pooled) | 34,035 | 0.1654 | 1.011 | 0.0032 | -0.01pp | n/a | reported only |
| Flat-prior comparison, paired | 34,035 | 0.5191 vs 0.4709 | 0.942 vs 1.006 | 0.0240 vs 0.0057 | -2.01pp vs -0.57pp | 0.102 vs 0.242 | difference -0.0482, SE 0.0012 |

Price grade (the c* bar), blank because no turnover price data exists on git or, per BACKTEST-PREP-2026-12-02.md and the fleet backtest, anywhere in the banked data:

| Panel source | n priced rows | Model LL | Calibrated model LL | De-vigged price LL | Paired difference and interval | c* | Lower bound | Bar (c* >= 0.15) met? |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

One line: the price table is blank because no turnover price panel has been banked; nothing was estimated or fabricated, and the ~114 BestBook turnover lines of Dec 2026 are a count in a prep note, not a graded panel on git.

## What is NOT being asked

- No serving change, weight change, flag change, deploy, scheduler change, or order. MOD-16 stays shadow only, nothing served or wired, exactly as the row says.
- No request to build the channel decomposition (bad-pass, lost-ball, offensive-foul) or the burden surge feature; Question 4 asks only whether leaving them out is acceptable for the label.
- No request to re-run or re-grade the build; the numbers above are taken as recorded.
- No request to adopt any comb borrow as a model change; the three borrows are process items and only enter through Question 3.
- No request to open or touch any sealed holdout or vault.
- No pack question about other NBA stat rows (steals, blocks, assists, combos) beyond the cross-references above.

## What I did not check

- Anything on the desktop or VM: the graded_rows.parquet and build.log named in the report, the probe days Nov 30 to Dec 2 and READOUT.md, the Dec 15 Prop Liquidity Recorder read, any BestBook turnover tape or panel, the PREREG or program log for MOD-16 if one exists, anything after Dec 2 specific to MOD-16.
- Whether RUL-20261201-C was intended to lift the Nov 24 freeze on turnovers (Question 1); no text on git says so either way.
- Whether MOD-16's outputs feed MOD-STL-v1, MOD-14, MOD-28 or MOD-AST-v2; the build report says it can serve as an upstream witness but I did not trace consumption.
- The pooled grade over lines 1.5 to 4.5 (the ruling's named lines): the 136,140 graded rows are not on git, so I did not recompute it; only per-line figures are available.
- Whether the equal-mass ECE (0.005666) equaling the absolute pooled bias (0.005666) to rounding reflects all ten bins erring in the same direction, which is what that identity implies mathematically; I did not verify bin by bin because the graded rows are not on git (inference, unproven).
- Whether The Odds API or any other source carries or has archived turnover prices (the comb's lead is a README-level claim and nothing was fetched).
- Every comb statement beyond what REPORT.md says; its grades are the comb worker's, unverified by me.
- No network or GitHub access was used (git fetch timed out; the base branch and comb branch were read from refs already present locally). I changed no file other than this pack.
