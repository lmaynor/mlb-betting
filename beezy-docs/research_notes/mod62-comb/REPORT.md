# Comb report: MOD-62 (mlb-pitcher-outs-thick), public repos for MLB starting-pitcher outs recorded

Combed 2026-12-27 by a Sonnet 5.5 worker under the github-model-comb SKILL, as part of the wave-2 comb batch. Read-only public inspection through the shared throttled helper: no clone, no code read except one short decisive file, nothing run, no repo owner contacted. The full query record and every repo seen are in `INVENTORY.md` beside this report.

**Registry note owed.** The MOD-62 row in `beezy-docs/WORKSTREAMS.md` still reads comb OWED (FRAMEWORK-BACKFILL-2026-12-18.md). This worker did not edit the registry; the row needs a one-line note citing this report once the owner accepts it.

**Contradictions with the row:** none. One thing to reconcile, not a contradiction: the best public repo counts about 4,856 starts in 2025 and 24,284 starter appearances over 2021-2025 (its own config), while the row reports 4,932-4,954 starter starts per season in our logs. Roughly 1 to 2 percent of starts differ; the cause is unchecked (opener handling or games missing from a Statcast pull are the obvious candidates). The Dec 19 fundamentals reconciliation already attributes our own 898-start gap, so this is one more universe to line up, not a new problem.

## Headline verdict

**Borrow ideas (six items, all reimplementations). Pass on adoption. Nothing found beats or displaces what the row freezes.**

In plain terms: MOD-62 is the dedicated bottom-up model for how many outs a starting pitcher records, priced across the over/under rungs of the outs market and graded against the de-vigged market. Its bars (B1 to B4) are strict and mostly about calibration and a paired log-loss gain over the market. The public field for this market is very thin: 14 repo searches returned a handful of student notebooks, a stub, and one serious entrant (betting-quant/MLB-Quant) that surfaced only through code/README search. That repo is a useful mirror image of our design: a direct gradient-boosted point model plus an empirical residual distribution, graded chronologically on 2025 and on a 2026 run, with rung-level calibration tables published. It never compares against a market price, so it cannot tell us whether any of this beats the line. What it gives us is (a) a ready-made simple challenger to beat, (b) a protocol for choosing the outs distribution family on out-of-fold residuals, and (c) a public yardstick showing which rungs a market-free outs model tends to get wrong. It carries no license, so every borrow is a reimplementation from our own banks.

## 1. What the row is

MOD-62 builds a causal workload layer (expected batters faced, pitch-count profile, rest, team hook profile) crossed with an out-conversion layer (per-batter out rates with a times-through-order penalty), composed with a hook hazard into a discrete outs distribution 0 to 27, priced rung by rung from the CDF. Light phase done Dec 15, 2026; heavy phase (fit, dev gate, sealed 2026 holdout) is held on the memory gate. Preregistered bars: B1 paired log-loss gain vs de-vigged market with game-date-clustered LB95 above 0; B2 w* tiers; B3 slope 0.85 to 1.15, ECE at most 0.02, |bias| at most 1.25pp, per-rung |bias| at most 2.5pp; B4 holdout n at least 2,500 lined rows and 40 game dates. Astra (Dec 18) required a dated specification supplement before any fit, citing double-counting between the workload layer and the hook hazard, and a batter-transition structure that cannot produce multi-out plays. Market is witness and grading only; doctrine excludes any model that trains on or blends with market prices.

## 2. Per-repo grades (inspected in depth)

### 2.1 betting-quant/MLB-Quant (the one real find)

Metadata (API): 0 stars, no license (default copyright), created 2026-09-15, last push 2026-09-20, about 147 KB, not a fork, not archived. Inactive since creation week plus five days: a burst project.

What it is (README plus tree plus four report files): a research scaffold for MLB starter strikeout and outs-recorded markets, with Statcast ingestion (pybaseball, weekly resumable chunks, immutable raw parquet, manifest), a point-in-time feature engine (244 features after freeze, per its production config), a model tournament, a distribution step, a final calibration audit, a 2026 run, and a live decision layer. Targets: strikeouts, outs recorded, batters faced, pitches thrown. Training population 24,284 starter appearances 2021-2025.

Evaluation discipline, as claimed and as visible in the files:

- Chronological only. Tournament: train 2021 validate 2022; train 2021-2022 validate 2023; train 2021-2023 validate 2024; 2025 held out. Claim: no random splits, 2025 untouched for feature selection, model selection and preprocessing. Claim, not verified; the code was not read.
- Distribution family chosen on out-of-fold residuals only (meta-validation 2022 to 2023, then 2022-2023 to 2024), frozen, then scored once on 2025. For outs the winner was `conditional_empirical` (dev Brier 0.1486, log loss 0.4568) over empirical (0.1500, 0.4609), Poisson (0.1519, 0.4663) and negative binomial (0.1526, 0.4686). For strikeouts Poisson won. Both the claim and the table are in one report file.
- Point-model tournament (walk-forward score, metric labeled only by column in the file I read, read as mean absolute error): outs recorded, HistGradientBoosting 2.921, ensemble 2.971, naive 3.111, ridge 3.119, Poisson regressor 3.131, "opportunity_aware" 3.157. The report states a 6.13 percent improvement over naive for outs. 2025 holdout, n = 4,856 starts: MAE 2.756, RMSE 3.644, bias -0.004, correlation 0.473.
- Drop-one feature-family ablation (the file does not define its columns; read as score with that family removed): for outs, removing pitcher_history moves the score from 2.921 to 3.072, while removing opponent, recent or workload changes it by under 0.01. That is a claim read from a table, not a result we have run.
- Probability grading: binary over/under at fixed lines. 2025 holdout, outs: Brier 0.1454, log loss 0.4493 over 53,416 line observations. 2026 run (4,510 starts, 49,610 line observations): Brier 0.1423, log loss 0.4395, ECE 0.0145. Rung table 2026 (outs): predicted minus observed over-rate is +3.3pp at 15.5, +2.0pp at 16.5, +4.2pp at 18.5, +1.5pp at 19.5, with 14.5 at -0.9pp. 2025 holdout same pattern: +3.8pp at 15.5, +4.5pp at 18.5.

Honest-metric check: it reports Brier, log loss, calibration buckets and, in the 2026 run, ECE and monotonicity violations, and it avoids ROI and hit-rate as headlines. That is better than the usual field. What it lacks:

- **No market comparison at all.** Odds appear only in a downstream decision layer. The log loss above is on a fixed grid of rungs (11.5 to 21.5) including near-certain tail rungs, so it is not comparable to a log loss on market lines and says nothing about B1.
- No confidence intervals, no clustering, no paired tests. A single pooled number per season.
- Two seasons of evidence for the distribution step (2025 holdout plus a 2026 partial season), one point-model selection.
- The "forward 2026" report is a retrospective scoring of 4,510 starts run after the games were played, with no timestamped prediction bank; it is not forward evidence in our sense.
- Selection on the evaluation, mild form: the decision layer's extra stress lines for outs (15.5, 16.5, 18.5, one extra percentage point) match the miscalibrated rungs in the 2025 holdout audit, so the holdout informed a downstream rule. The one decision-layer file I read (short, decisive on doctrine) confirms this: hand-set 3.0pp base stress plus 1.0pp extra on those three outs lines, and tiers keyed on EV and edge against the no-vig market probability.

Doctrine flags: the model probabilities are market-free (the report states no odds were used in training and selection, claim). The live decision layer uses market no-vig probability for edge and EV and a hand-set stress subtraction; that is a decision rule on top of a market-free probability, not a market input to the model. Verdict on doctrine: compatible as a model construction, incompatible as a decision layer (we do not adopt its stress rule).

Contamination you can see without code: the production config says feature columns were frozen from the evaluation (2021-2024 plus 2025 holdout) and then retrained through 2025; plausible and normal, but it means the 2026 run is the only data it did not see, and 2026 was touched once as a whole. The tests listed (feature engine, temporal guards, model tournament) include synthetic future-mutation and "game N versus games 1 to N-1" leakage tests, per the README. Claim; I did not read them.

Grade: **B+ for construction and honesty of reporting, D for proof of edge (none attempted).** Worth borrowing from; not worth adopting.

### 2.2 ngrates/mlb-pitcher-outs-prediction

No license, last push 2025-10-14, README is the title only. A single notebook (read only to the helper's 12,000 character cap) states the project: predict outs_recorded per start for 2021-2024 with linear regression, random forest and XGBoost, scored by MAE and RMSE. Feature CSVs for 2021 to 2024 are committed. No probabilities, no market, no chronological detail seen. Grade: coursework. Pass.

### 2.3 mahieth/baseball-prediction-model

MIT, 4 KB, last push 2024-07-12; README: "Attempting to predict outs recorded by starting pitchers... currently in development", start date 06/09/2023. No content to grade. Pass.

### 2.4 tzchia/pitcher-er-demo (adjacent target: earned runs)

No license, source private, three static HTML pages. Claims on its own results page: LightGBM quantile regressors, shift(1) rolling features, walk-forward by season (train 2022-2023 test 2024; 2022-2024 test 2025; 2022-2025 test 2026 early), MAE vs a season-rate baseline (1.554 vs 1.594; 1.613 vs 1.608; 1.509 vs 1.599), P10 to P90 interval coverage about 80 percent. Weaknesses visible on the page: 30 pitchers only (a hand-picked sample), earned runs not outs, a "+-1 ER hit-rate" accuracy headline, and a 2025 result where the model does not beat its own baseline on MAE. It states plainly that exact-ER accuracy is not attainable, which is an honest framing. Only transferable idea: report every metric next to a trivial baseline. We already do. Pass.

### 2.5 Others opened briefly

- joshskkim/diamondhands (MIT, last push 2026-08-05, 1 star): MLB projection app with sportsbook comparison and EV%; README-level only; not an outs model. Pass.
- KirtKurt/parlay-platform (no license, 1 star, active): moneyline picker driven by The Odds API movement; market as input. Reject on doctrine. Its starter-profile note (FIP with explicit constant, xFIP via fly balls, K-BB% shrunk, CSW) is just a feature list we already have the means to build.
- harlanljones/sabr-jev (license field NOASSERTION, README badge MIT): season-card workbench; reports its own Brier worse than baseline (0.305 and 0.280 vs 0.250) and says so; not about outs. Pass.
- beaumackenzie/at-bat-length-model (no license, stale since 2022): at-bat pitch-count rungs, not outs. Pass.

## 3. Borrow list

Everything below is a reimplementation from our own banks; MLB-Quant has no license, so no code and no data (including its committed forward CSVs) enters our stack. Credit MLB-Quant in the research notes for items 1 to 4.

1. **A direct-GBM plus empirical-residual challenger, run on our own banks as the bar the bottom-up build must clear.** Maps to: MOD-62 heavy phase, as a named benchmark next to the frozen design (not a replacement). Spec: one HistGradientBoosting point model for outs fit 2021-2024 on point-in-time features, conditional empirical residual distribution (residuals binned by predicted mean, from out-of-fold history), priced on the same rungs. Settling test: on the dev window and then the sealed holdout, paired log-loss difference of MOD-62 minus the challenger on identical lined rows with game-date-clustered intervals. If the bottom-up design cannot beat a plain GBM on our own data, the added structure (and the Astra double-counting risk) is not earning its keep. This is a benchmark in the same preregistered window; it does not change B1 to B4.
2. **Outs distribution family chosen on out-of-fold residuals, frozen, scored once.** Maps to: the CDF/hook-hazard composition step and Astra's required specification supplement. In the public run the empirical families beat Poisson and negative binomial on outs (dev log loss 0.457 vs 0.466 and 0.469), consistent with a bounded discrete 0-27 outcome that standard count families misfit. Settling test: before any fit, fix the comparison set (frozen discrete composition, conditional empirical, one count family), choose on chronological out-of-fold data only, and record the number of variants tried for the multiple-testing penalty.
3. **A published per-rung calibration table by season, with watch rungs.** Maps to: B3 per-rung bias and the dev gate. In the public run a market-free outs model over-predicts the over at 15.5 and 18.5 by 3 to 4.5pp in both 2025 and 2026. Our B3 per-rung limit is 2.5pp, so a model of this class would have missed it on two of five rungs in two seasons. Read it as a prior that B3 is demanding and that 15.5 and 18.5 are the rungs to watch, and treat it only as a hypothesis to state in the specification supplement; do not alter the frozen bars. Settling test: our own dev-window per-rung table, with the pre-stated watch rungs named before the fit.
4. **Starter identification from the first pitch of each half-inning, outs derived from terminal events, derivation method retained as a column.** Maps to: the P0 population reconciliation Astra required. Settling test: reproduce the 2025 starter count from the Statcast bank with this rule and compare to the 4,932-4,954 per season in the logs; every discrepancy attributed, as the Dec 19 reconciliation did for the 898-start gap.
5. **Leakage tests as code: a future-mutation test and a "game N equals games 1 to N-1" test on the feature builder.** Maps to: Astra's finding that leakage protection was narrower than the risk. Settling test: both tests exist on the MOD-62 feature builder and pass before the first fit; a deliberate leak (mutate a future row) must make the test fail.
6. **Drop-one feature-family ablation as a standing dev-window artifact.** Maps to: Astra's double-count concern (workload layer versus hook hazard). In the public run the workload and opponent families added almost nothing for outs next to pitcher history, if the table reads as I think it does (the file does not label its columns). Settling test: on our dev window, drop-one for the workload family and for the hook hazard; if removing one costs nothing in paired log loss, it is carrying no independent information.

**Caution rather than borrow:** in the public tournament the structured variants ("opportunity_aware" for outs; "decomposed" for strikeouts) scored worse than the plain direct model, and the ensemble was worse than its best member. Their variant definitions were not read, so this is not evidence against our design, only a reason to run borrow 1 honestly.

## 4. Verdict on the rest

Nothing found beats what MOD-62 freezes, and nothing public can: no repo grades outs against a de-vigged market, which is the only comparison that matters here (B1), and none reports intervals. The only repo with real depth is a two-week-old, unlicensed scaffold whose published numbers are a market-free calibration benchmark, not an edge. The student and stub repos teach nothing. Doctrine-incompatible items: parlay-platform (market as model input) and the stress-rule decision layer in MLB-Quant (market-informed adjustments; a decision rule, not a model, and still not borrowed). The honest summary: the field offers one benchmark idea, one distribution-selection protocol, and one public yardstick; the build and its grade stay ours.

## 5. Briefs for owner contact

None. Every item is a reimplementation of an idea, which default copyright allows; nothing needs the owner's permission, and no one was contacted. (If code or the committed forward CSVs of betting-quant/MLB-Quant were ever wanted, that would need a brief for Luc: repo betting-quant/MLB-Quant, owner = the GitHub account "betting-quant", ask = a license or written permission, case = a ready comparator on 2026 starts. Not recommended: nothing here needs it.)

## 6. What I did not check

- No code was read except one short file (the live decision layer in MLB-Quant) and the committed report/config files; I did not read the feature engine, tournament, distribution or test code, so every leakage and "untouched holdout" statement above is a README/report claim.
- Nothing was run. No numbers were reproduced; all metrics above are the repos' own published figures.
- The notebook in ngrates/mlb-pitcher-outs-prediction was read only to the helper's 12,000 character cap.
- Search depth: 14 repo searches (budget used; 6 of the metric-term queries returned nothing); 4 code searches attempted, 2 refused by GitHub's rate limit (HTTP 429) and not retried. A better-hidden repo that reports outs only in a notebook or results file could be missed; the field note in the SKILL (code search catches what repo search misses) applies and I had only two usable code searches. GitHub-only: no Kaggle, papers, blogs, or non-GitHub hosts.
- Licenses are the API fields; the sabr-jev license field and its README badge disagree and were not resolved.
- Star counts, push dates and sizes are as returned on 2026-12-27.
