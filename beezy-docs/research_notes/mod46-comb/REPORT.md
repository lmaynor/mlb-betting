# Comb report: MOD-46 (nba-points-thick), public NBA player-points prop models

Combed 2026-12-27 (wave 2, item 7 comb worker). Read-only public inspection through the shared throttled GitHub helper; no clone, no code read, nothing run, no repo owner contacted. The full query record and every repo seen is in `INVENTORY.md` beside this file.

**Registry note owed.** I did not edit `beezy-docs/WORKSTREAMS.md`. The MOD-46 row owes a one-line note that this comb ran, with the verdict below.

**Contradictions with the row text or a cited report: none.** The public evidence agrees with the row (details in section 3). One digit coincidence is flagged, not interpreted, in section 3.

## Headline verdict

**Pass on adoption; borrow three diagnostics and one process caution; nothing public beats what we run.** No public NBA points-prop repo I inspected shows a probability forecast that beats a de-vigged market price on a held-out walk-forward sample. The two repos that grade themselves honestly against the market (Roho9, seantanger) report the same thing MOD-46 found on its own banks: a minutes-times-rate negative binomial has information at incumbent level but its over/under probabilities are heavily overconfident at the line and do not survive recalibration against the price. The repos that report big wins (ron2k1, letonny) do it with hit rate or ROI on a policy chosen on the same window, which is the flattering-metric pattern. MOD-46 stays below bar, the incumbent stays the NBA points model of record, and the demotion (blend weight 0.00) is not challenged by anything found.

## 1. What the row is, and what was combed

MOD-46 is the dedicated NBA player-points model: a direct Negative Binomial primary, minutes as a discrete distribution (DNP mass plus a 7-node grid) convolved in, causal hoopR features, a bottom-up GLM-adjusted mean, all rungs 4.5-44.5 priced, no Beta link. Per the registry row: built Dec 10, 2026, graded below bar on the paired holdout (log loss 0.71697 vs incumbents about 0.692, paired diff +0.0246, CI [+0.0177, +0.0315], calibration slope 0.179, ECE 0.0807); the Item 6 fix removed a CDF boundary bug and the +0.50 shift; the dev-only retest still fails the calibration gate (slope 0.170, ECE 0.0725), discrimination is incumbent-level (AUC 0.526 vs 0.525-0.530), and cross-fitted Platt recalibration only reaches 0.69214 against a naive base rate 0.69287; blend weight set to 0.00 under the MOD-04 probation clause. The strength metrics and bars are paired log loss against the incumbents (B1), calibration slope (B2) and low-band bias (B3), and the dev calibration gate (slope in [0.85, 1.15], ECE <= 0.02).

I ran 12 repo searches and 2 code searches (budgets 14 and 4) crossing NBA player-points vocabulary (points prop, player props, over/under, minutes distribution, negative binomial) with the strength terms (brier, log loss, calibration, ECE, walk-forward, CLV, expected value). Ten repos were read in depth (metadata, README evaluation sections, tree or named evaluation files). About 55 more were seen at description level only and are in the inventory.

## 2. Per-repo grades (inspected in depth)

All grades are from the README and named files only. Numbers quoted are the repos' own claims unless I say otherwise. No repo here has a license except where noted; "none" means default copyright, ideas only.

### niksmdmarketing/NFLFutures (research/NBA_POINTS_DISPERSION_RULE.md, NBA_ROLE_RATE_RULE.md) -- best methodological match, grade A- on process, no market evidence

- Repo is named for NFL futures but holds an NBA player-props research track that mirrors our own construction: minutes model (M2, M2b) with appearance probabilities, shrunk per-minute rate, negative binomial points, walk-forward test seasons 2022-2026 fitted on earlier seasons only, rules written before results, written gates, week-block bootstrap, RPS and randomized PIT as scores.
- Its dispersion test (claim): replacing one constant NB dispersion with a mean-dependent size, log r(mu) = a + b log mu (a about -1.10, b about 1.30, stable across seasons), passed its own gates: paired RPS gain +0.000315 (90% interval 0.000304 to 0.000327), better in 5 of 5 seasons, PIT deciles 0.091-0.128 against 0.087-0.146 for the constant version, tail exceedances closer to nominal.
- Its own labels are honest: the remaining defects are stated (confident overs about 4 points too high at p>=0.8, predicted 0.811 vs actual 0.769 on 1,354 player-games; zero-point nights under-predicted for fringe players, 26.7% vs 35.6%; average points over-predicted by 8-13% for projected minutes up to 25), and it says the similar fits across seasons are not independent because the seasons informed development. Its role-rate adjustment (start10 / app10) failed all three stats and was recorded and dropped.
- What it is not: a market comparison. The thresholds in the files I read are proxy lines (floor of season-to-date average + 0.5), not real prices, so nothing here says the model beats the market. The "corrected data" fixes made after the first diagnostic are a mild researcher-degrees-of-freedom flag. Forward-test results were not in the files I read.
- Activity: API reports last push 2026-12-28 (one day after the comb date; likely a timezone effect), 1.1 GB repo, 0 stars. License none.
- Doctrine: no market input seen in these two files. Fine as a model reference.

### seantanger/nba-props-research -- grade A- on process, B on edge claim, a harness borrow

- Pre-registered holdout (2025-26 to 2026-10-23) written into the journal before any price row was evaluated; the one rule frozen on dev made +6.1% ROI on 6,424 bets and returned -1.8% on 35 holdout bets (CI [-33.1%, +28.0%]); about 150 variants disclosed; the post-hoc variant that came closest is labelled post-hoc. Forward paper ledger: 1,027 settled picks, 7 dates, +2.2% ROI, CI [-4.1%, +7.7%] (claims; the author says seven dates is far too few).
- Its LightGBM negative-binomial projection, graded against real lines on dev, had log loss 0.6988 against book-implied 0.6854 and was "dead" as a standalone bettor. This is independent corroboration of MOD-46's below-bar result on the same kind of bank (it uses the BettingPros archive, which is also our price source).
- Doctrine: the chosen betting rule anchors on FanDuel's line, so it is market-anchored and not usable as a model; the model-only arm is market-free. It is a harness and process borrow only.
- Key flag for us (section 4, borrow 3): the BettingPros archive stores only the opening and final state of each book's line with an `updated` stamp, and the author says the stamp regime changed in 2025-26, so its availability filter nearly stopped firing on the holdout.
- Activity: pushed 2026-11-05. License none.

### Roho9/nba-props -- grade B+ (honest failure, narrow data)

- Walk-forward validation against 5,886 DraftKings main-line props (2026-11-04 to 2026-11-24, weekly folds after a 14-day burn-in) reports Brier, log loss and ECE next to the no-vig market and coin-flip baselines. Status FAILED, recommendation claims disabled, 0 out-of-sample bets. Raw model log loss 0.7161 (ECE 0.0659); Platt-recalibrated walk-forward 0.69214 (ECE 0.019); market 0.68279; walk-forward blend weight on the model [0.1, 0.1, 0.0], so the blend collapses to the market. Points subset (n=662): Brier 0.26993 vs market 0.24881. Recalibration slope 0.1498; correlation of (model minus line) with (actual minus line) is -0.03 (claims).
- Method: minutes-by-rate forecasting with Monte Carlo (model nb-minutes-rate-1.1). Window is three weeks and one book; the author lists these limits. The blend with the market price is doctrine-incompatible as a model; the diagnostics are harness borrows.
- Activity: pushed 2026-11-26, created 2026-11-25. License none.

### Syrreall/nba-model -- grade B- (game-level strong discipline, props thin)

- Walk-forward, leak-free; on games the model has log loss 0.634 against the market's 0.619 and the author concludes the model adds nothing over the close. Player props (minutes model plus XGBoost for pts/reb/ast) are said to have calibrated over/under probabilities but "not yet tested against prop prices". Pass for our row; confirms the market is hard to beat. License none, pushed 2026-12-10.

### RonTonPeso/nba_alpha_prop -- grade B (reviewed at README, tree and description level)

- XGBoost plus a PyMC hierarchical Bayesian model plus lineup shifts for points, rebounds, assists, shown beside Kalshi mids with "no bets, no EV claims"; has a backtest metrics module and calibration/Brier reports under docs/results (not opened). Point-in-time clocks (event time before as-of, available-at before as-of) are a sound discipline. Portfolio project. MIT, pushed 2026-11-27. No market-beating claim to grade.

### letonny/nba-player-prop-prediction (CourtVision) -- grade C, flattering metrics (MIT, pushed 2026-11-28)

- Selected points model is an XGBoostLSS zero-inflated NB (test MAE 4.557, calibrated Brier 0.0781) chosen from 52 candidates on negative log likelihood. The Brier is on "evaluated statistical thresholds, not arbitrary sportsbook lines", so it is not comparable to market lines. The 93.22% hit rate on 7,695 selections is at an 85% probability gate on a previously inspected season; the README itself says it is not forward evidence. The ZINB choice for points is a construction data point only.

### OlisaAsielue/nba-player-props-model -- grade C+ (clean build, wrong metric; none license, pushed 2026-11-07)

- Point-in-time feature store, season hold-out scored once, XGBoost residual over a 10-game average, MAE 4.548 vs 4.677 baseline. Probabilities come from a normal around the prediction (with push handling), not graded as probabilities, not compared to prices. Has a CLV tracker. The framing result ("modelling the residual over the rolling baseline mattered more than the features") is an untested idea for us, nothing more.

### merrittocratic/nba-props -- not a model (capture tool; none license, pushed 2026-12-27)

- Raw snapshot capture of Odds API points/rebounds/assists/threes and Kalshi/Polymarket NBA prop prices: open, morning, close, and 2-hourly points-only intraday snapshots, with a daily credit cap and a floor, no overwrite, manifest of every request. Its decision log reasons about which series are tradable. A process reference for forward line capture, nothing to grade as a model.

### johnshun001/nba-props -- grade D (pass; none license, pushed 2026-09-09)

- Pooled quantile ensemble with careful leakage hygiene and 276 tests, but by its own status section the database holds one day of odds and ten tracked players; calibration is NOT_READY and every downstream gate is closed. No evidence about strength. Several modules (conformal, Shin de-vig, HMM minutes) are "tested but imported by no pipeline entry point".

### ron2k1/courtside-showcase -- reject (source private; none license, pushed 2026-10-27)

- Claims a 75.9% hit rate on 632 policy-passed wagers, +38% ROI, 91 slates. Those are the flattering metrics. The policy (probability bins "profitable historically or blocked") was evidently tuned on the same walk-forward window it reports, with no variant count; no log loss or Brier against the market; source private. The claim also sits far outside everything else in this field (seantanger, Roho9, and our own banks). Treated as unverified and not informative.

## 3. Does the public field agree with MOD-46's own finding? Yes.

MOD-46 found: discrimination at incumbent level, probabilities far too confident at the line (slope 0.17-0.18), Platt recalibration snaps to the base-rate level, no usable signal survives. Independent public work reports the same shape: Roho9 (raw slope 0.1498 after walk-forward recalibration, model-minus-line correlation -0.03, blend weight to 0), seantanger (NB log loss 0.6988 vs book 0.6854), niks (confident overs 0.811 predicted vs 0.769 actual). None of this is a new edge. It supports reading MOD-46's slope defect as a structural property of "model P(over) against a line that already prices the same information", not a bug in our build.

Digit coincidence flagged, not interpreted: Roho9's walk-forward Platt log loss (0.69214) is the same four digits as the figure in the MOD-46 row (our Platt dev log loss and the p_glm holdout). Different data and window; I treat it as coincidence and draw no conclusion.

## 4. Borrow list

All reimplementations from our own banks; every source repo above is unlicensed (ideas only). Settling tests are DEV-ONLY: the holdout stays sealed under the new protocol, and any variant counted goes into a multiple-testing tally.

1. **Mean-dependent NB dispersion, log r(mu) = a + b log mu (niks).** Serves MOD-46 v2. The row text does not say whether our dispersion is constant or already mean-dependent; check first. If constant, fit (a, b) on dev only, per walk-forward block, with the location and rungs otherwise unchanged. *Settling test:* paired dev log loss and RPS against the constant-r build on the same 10,209 paired rows, game-clustered bootstrap, PIT deciles by projected-minutes band; one variant, count it. Honest expectation: this fixes tails and the low-band zero mass, and will probably not fix the slope defect (that is an information problem, not a spread problem), so it should not be sold as the recalibration step the row names.
2. **Fixed pre-game diagnostic groups and the "disagreement has no predictive value" check (niks, Roho9).** Serves MOD-46 v2 diagnosis. Define groups from pre-game information only (confident overs p>=0.8; low projected minutes; P(minutes<15 | plays)>=0.2; established scorers by expected minutes), and report predicted vs actual over rate, P(0 points) and average points in each, plus corr(model mean minus line, actual minus line). *Settling test:* on dev, does the slope defect live in the confident-over and low-minutes groups (as niks found) or everywhere? If the disagreement correlation is about zero, the v2 recalibration step is formally dead on the dev bank and we stop spending on it.
3. **Open-line timestamp regime audit (seantanger).** Serves MOD-46's primary pairing at the open line, and every family priced off BettingPros. The BP archive keeps only opening and final line states with an `updated` stamp, and that stamp regime reportedly changed in 2025-26. *Settling test:* on our joined panel, tabulate by season the share of rows where the open line's stamp is before the book's final update and before tip-off by more than a stated margin; if 2025-26 differs from earlier seasons, the paired open-line grade is not stationary across the dev/holdout boundary. This is an audit, not a model change.
4. **Variant-count and post-hoc labelling in every report (seantanger).** Already doctrine; confirm the v2 report states the number of variants tried and labels any post-dev choice as post-hoc.
5. **Cheap forward-capture cadence (merrittocratic).** Serves the forward evidence MOD-46 will need before any claim: open, morning, close, plus a points-only intraday series at about one credit a snapshot, with a daily cap and a credit floor. Reference only; we have our own banking, so the question is only whether a points-only intraday series is worth adding.
6. **Negative result to inherit (niks).** A role-aware per-minute rate adjustment (starter/appearance shares) failed all three stats on 2022-2026. Do not spend a v2 slot on it without a reason beyond this.

Untested idea, low priority: model the residual over the rolling average (Olisa). Our bottom-up mean already carries that information; only worth a look if borrows 1-2 point at a location problem.

## 5. Verdict on the rest

Nothing found beats the incumbent or MOD-46's own numbers, and nothing credibly claims to. The only claims of large profit (ron2k1, the "64% win rate" and "109% ROI" style descriptions seen at description level) use hit rate or ROI on tuned policies and are not evidence. The public field's honest results are nulls at or near the MOD-46 result, and that is itself the finding.

## 6. Briefs for owner contact

None. Nothing here needs permission because nothing will be copied; every borrow is a reimplementation from our own data. (Repos with no license are not a source of code in any case.)

## 7. What I did not check

- No code was read anywhere; no repo was cloned or run. All numbers are README or named-doc claims, not verified.
- All ten in-depth repos were graded from README and metadata; niks, Roho9, seantanger and merrittocratic also from one or two named docs. RonTonPeso's docs/results and Syrreall's props results were not opened.
- niks's forward-test outcomes and the market comparison (if any) were not in the files I read; seantanger's JOURNAL.md and Roho9's RESEARCH.md/LIMITATIONS.md were not read.
- Search depth: 12 repo searches (GitHub caps repo search at 20 results per query and the ranking is lexical), 2 code searches; roughly 55 repos seen at description level only. Private repos, papers, blogs and non-GitHub hosts (Kaggle, GitLab) were outside scope. Searches for "brier", "log loss", "negative binomial" and "minutes distribution" combined with NBA points returned nothing, which means those terms are rarely in repo descriptions, not that no repo uses them.
- Dates in the API are what GitHub reports; one repo shows a push date one day after the comb date.
