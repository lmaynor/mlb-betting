# Comb report, MOD-50 (nba-blocks-thick): public NBA blocks and player-prop models, graded as borrow candidates

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7), read-only through the shared throttled GitHub helper. No clone, nothing run, no repo owner contacted. Full query record and every repo seen are in `INVENTORY.md` next to this report. The registry note for this comb is owed on the MOD-50 row (WORKSTREAMS.md was deliberately not edited by this worker).

No contradiction found between the MOD-50 row text and anything read here. One scope note: the MOD-50 design and bars are frozen (preregistered before any fit), so nothing below changes them. Borrows that touch grading are filed as supplementary diagnostics or follow-ups for the owner to accept or decline, not as edits to B1-B4.

## Plain-language summary

MOD-50 is our dedicated bottom-up NBA blocks model: its own rim-exposure features, a minutes expectation from the T2 mixture, and a Negative Binomial count fit that prices every rung (0.5, 1.5, 2.5) from one PMF. It replaces the thin rim-exposure blend component from MOD-29 v2. Its heavy phase is held on the memory gate.

The public field for this exact market is almost empty. Of 13 repo searches and 4 code searches, exactly one public repo prices NBA blocks as a first-class market with its own probabilities and a published out-of-sample table: **Mustafa-ibrar-prog/model-room**. Everything else either skips blocks (points / rebounds / assists / threes dominate), is a data-capture or dashboard project, or is a one-notebook student project. The field's headline metrics are mostly the flattering kind (hit rate, ROI, confidence-selected "policies"). Nothing found beats or even matches what MOD-50 is preregistered to be.

## Headline verdict

**Pass on adoption. Borrow five small ideas, one of them process-level, all as reimplementations. Nothing found beats what we run, and the one real peer (Model Room) is a weaker design graded against a weaker baseline and never against the market.** No owner brief is needed.

## Per-repo grades (inspected in depth)

Licenses are from the API field. "None" means no license: default copyright, ideas only, no code enters our stack.

### 1. Mustafa-ibrar-prog/model-room (the only real blocks peer) - grade: best in the field, still a pass

- Repo: 1 star, license none, created 2026-11-02, last push 2026-12-28, very large tree (about 1.5 GB per API size). A multi-sport "model room" site; NBA props live under `modeling/modelroom/nba/props/`, documented in `docs/models/nba-props.md` and `nba-props-0.2.0.md` (both read in full; no code read).
- What it prices (README-level claims): points, rebounds, assists, PRA, threes, steals and **blocks**, a full probability at every threshold plus mean and 80% range. Simulation: recency-weighted minutes (half-life 3 games), per-minute rates (blocks included) with half-life 20 games and a 250-minute prior toward a position-group mean, opponent allowed-rate by position, a pace input from its own game engine, then 10,000 draws with Poisson counts given minutes and a lognormal "stock" shock (sd 0.4 for steals and blocks) for overdispersion. Per-market logit recalibration (blocks slope 1.0469, intercept 0.023, from `params.json`) fitted on the tuning seasons only.
- Doctrine: **compatible as a model.** The doc states no sportsbook or exchange price is an input; prices are compared only afterward. (A claim; not verified in code.)
- Evaluation discipline (claims): settings tuned on 2021-22, calibration fit on 2020-21 and 2021-22, then 2022-23 through 2025-26 "scored once with everything frozen". That is the right shape: fixed on a dev window, scored once. Per-game-day seeding for reproducibility. Per-adjustment ablation table (matchup, pace, usage each switched off). Calibration error stratified by history support (0.8% with enough history, 3.1% limited, 6.9% thin).
- Blocks result as published: 169,900 thresholds scored; log loss 0.424 vs 0.439 for the baseline; calibration error 0.3%. Mean error 0.59 vs 0.58 for a plain recent average, i.e. the projected mean is **slightly worse** than the naive average and the gain is in the distribution shape (the doc says this itself).
- Why this is not evidence against or for MOD-50:
  - Graded on a threshold ladder with probabilities below 2% and above 98% dropped and only players who played and were projected for 18+ minutes. That is not the lined-rung panel MOD-50 is graded on (0.5 / 1.5 / 2.5 at real book lines), so its log loss is not comparable to ours.
  - The baseline is each player's smoothed hit rate over the last 20 games, a weak comparator. No de-vigged market comparison anywhere ("No historical prop prices"; ROI and CLV not measured).
  - It has no rim-exposure or shot-location features for blocks at all (blocks rate by position group and minutes only), no injury feed (a player who missed two team games is treated as out), and it ships as "provisional 0.1.0"; the doc says to treat small edges as noise.
  - Poisson-given-minutes plus a shock is a lighter overdispersion story than our NB with role-tier dispersion.
  - One season-level selection caveat: the 0.2.0 version (role-band shrinkage, minutes redistribution) was compared with 0.1.0 on rows that include the test seasons; how that candidate was chosen is not visible from the docs.
- Activity: very active (pushes within a day), young repo (under two months), one star. License none, so reimplementation only.

### 2. GradyO21/Prop-EV-Calculator - grade: honest, but a points model that blends the market

- Created 2026-12-24, license none. NB GLM for **points** with empirical-Bayes player effects and a four-part minutes mixture (early exit, blowout, regular, overtime), then a **blend with the de-vigged market**, weight fitted on 631 real logged lines (0.87 on the market on Dec 24).
- Doctrine flag: the blend makes it incompatible as a model for us (market as input). It is a process and construction borrow only.
- Honest reporting worth noting (README claims): log loss 0.68990 vs 0.69237 market-alone on 631 lines, "small... not proof of an edge", "blend weight and injury setting were chosen on these same lines". On a held-out season it reports CRPS against two fair baselines (career rate x recent minutes 4.400; recent rate x recent minutes 4.311; model 4.291) and says the gain is about 0.5% and, without hand-set starting values, "small enough to be noise". It also states its validation odds files are simulated.
- Blocks: not modeled.

### 3. letonny/nba-player-prop-prediction (CourtVision) - grade: flattering metrics, pass

- MIT, created 2026-11-04, pushed 2026-11-28. Points, rebounds, assists and threes via CatBoost / XGBoostLSS / NGBoost, calibration, a "confidence-selected policy" backtest.
- Its own milestone table says "Reused 2025-26 test data; not forward performance" and reports hit rates of 93-98% on selected rows with a game-clustered interval. The policies were evidently chosen on the same data that scores them (the table lists 11 policies; several selected zero rows), so the hit rates are selection artifacts of a confidence threshold, not evidence. No de-vigged market baseline, no blocks.

### 4. ron2k1/courtside-showcase - grade: unverifiable showcase, pass

- Source private; the repo holds methodology and charts. Claims 632 wagers, 75.9% hit rate against 55.0% breakeven, +38% ROI over a Nov 26 2025 to Mar 4 2026 window with temperature calibration per stat. Only points and assists passed its gate.
- ROI and hit rate are exactly the flattering headline set; the policy was selected on the same walk-forward it is scored on ("the policy blocks the middle bins outright"). Nothing checkable, nothing about blocks.

### 5. RonTonPeso/nba_alpha_prop - grade: process-clean portfolio project, no blocks

- MIT, pushed 2026-11-27. XGBoost plus a PyMC hierarchical model plus lineup shifts for points / rebounds / assists; compares model probability to the Kalshi mid and reports "gap, not edge". Point-in-time feature clock (`event_time < as_of`, `available_at <= as_of`) and Brier / calibration reports closing each milestone. Backtest folder includes `metrics.py`. Self-described "no bets, no EV claims".
- Doctrine: model output sits next to the market mid and is not claimed to blend it (README-level). Nothing for blocks.

### 6. johnshun001/nba-props - grade: disciplined, no evidence yet

- Created 2026-09-08, license none. Quantile ensemble (LightGBM, XGBoost, quantile forest, Torch) for points / rebounds / assists with `shift(1)` features, chronological train / val / calib / test, conformal intervals and fail-closed `NOT_READY` gates. Its own README says it produces no bets because the database holds one day of odds. 276 tests. No results to grade; no blocks.

### 7. merrittocratic/nba-props - grade: capture infrastructure, not a model

- Pushed 2026-12-27, license none. Daily snapshots of prop lines and Kalshi / Polymarket prices (open, morning, close; manifest; byte-for-byte raw files; credit guard), explicitly "capture only". Its market set is points / rebounds / assists / threes / combos: **no blocks line is captured.** The description also mentions a simulation model and de-vigged closing benchmarks, but no evaluation file was read.

### 8. Syrreall/nba-model - grade: honest null on the market, no blocks

- Created 2026-12-09, license none. Game win probability, spreads, totals, and minutes plus XGBoost for points / rebounds / assists. Its own table says the closing line beats the model (market log loss 0.619 vs model 0.634) and that "the model adds nothing measurable on top"; props "not yet tested against prop prices". A useful independent data point that a clean walk-forward typically shows no edge; not a blocks source.

### 9. omedakbari/nba-edge-model - grade: team power ratings plus generic per-stat GBMs

- Pushed 2026-12-09, license none, 1 star. Game-line SRS/L10 blend; player props as gradient-boosted per-stat models with calibration. The totals piece states itself "not yet calibrated". Only the README and tree were read; the prop-model details were not.

### 10. gabrielotoole/nba-wingspan-ml - grade: blocks-relevant idea, weak evidence

- Created 2026-12-18, license none; a four-person university course project. On 381 players (2024-25 season aggregates, 250-minute floor), 40 regression / random-forest models; claims wingspan advantage (wingspan minus height) significantly predicts blocks beyond height and position (F = 29.95, p < 0.001, best block model test R2 0.58, linear beat random forest). Cross-sectional, one season, season-level rates, 20% test split. Not a game-level count model and does not touch pricing. Interesting only as a physical-trait prior for players with thin block history.

### Looked at lightly (a named file or metadata only)

- **rj7002/NBABlockProbability:** no license, one notebook, last push 2025-10-13, no README (the README call 404s and the notebook text came back empty). The title suggests a blocked-shot probability, possibly at shot level, which would be a rim-exposure piece. Could not be graded; see "What I did not check".
- **big-main/chalkpicks-pro:** MIT commercial site. Read `docs/PLAYER_PROP_WALK_FORWARD.md`: an append-only point-in-time ledger (market snapshots, pregame predictions with feature cutoff and SHA-256, settlements with corrections as new rows) and a chronological evaluator that honestly states it does not refit per fold and "must not be marketed as a fully retrained walk-forward". Process only; we already hold the same discipline (see borrow 5).
- Metadata only (no depth): SilverCrocus/NBA-props-Model (PRA research summary, no license, 2025-10), ang87505-crypto/SportsEdge (DFS paper-testing site), Amp2097/nba-ml-predictor (game prediction).

## Borrow list

All reimplementations from our own banks (every candidate repo except the MIT ones is unlicensed; the MIT repos carry no blocks content worth adapting). Each item is filed against MOD-50 and does not alter the frozen design or bars unless the owner chooses to amend.

1. **Naive-floor comparator in the grading panel (from Model Room's baseline and Grady's two fair baselines).** Add a column to the frozen holdout panel: a recent-block-rate times expected-minutes NB (same dispersion machinery, no rim features, no opponent profile). *Settling test:* on the Feb 1 to Apr 12 holdout, paired log loss of the MOD-50 model vs this floor with game-clustered LB95 > 0. If it fails, the rim-exposure features add nothing over minutes and rate and that is the finding, independent of B1 (which compares only to the incumbent rim variant). Supplementary diagnostic; B1-B4 stay as frozen.
2. **Role-band shrinkage target for the rate prior (Model Room 0.2.0).** Their v0.2.0 shrinks per-minute rates toward the player's role (position x minutes band) rather than a position average. We already shrink blk36 toward a prior and tier dispersion by role; test whether the shrinkage target itself should be the role-band mean. *Settling test:* on the dev split (2025-10-21 to 2026-01-31), paired log loss of role-band-target priors vs the current target, game-clustered, before any holdout touch. A follow-up variant, not a change to the preregistered fit.
3. **Support-level shard (Model Room's ok / limited / thin).** Their calibration error worsens from 0.8% to 3.1% to 6.9% as history thins. Our grading panel already carries role and minutes tiers; add games-and-minutes-of-history as an explicit shard dimension so that thin-history players cannot hide inside a clean pooled B2. *Settling test:* the existing shard rule (a claim only at n >= 100 with the interval entirely above zero) applied to the new dimension on the holdout.
4. **Two-column accuracy report: mean error and distribution score side by side (Model Room's own observation).** Their blocks mean is no better than a recent average while their log loss is. Report MAE/bias of the mean against the naive floor next to log loss, so a gain that lives only in the shape is identified as such. Process, no separate test; it rides with borrow 1.
5. **Candidate: physical-trait prior for thin-history players (wingspan study; weakest borrow).** Only if the owner wants a prior-mean covariate for rookies and call-ups: height, position and wingspan-minus-height entering the blk36 prior mean. The evidence is a one-season, 381-player cross-section from a class project, and the dataset's license is unknown. *Settling test:* before any data is sourced, check what we already hold (height, position) and run the dev-split rookie / thin-history subset with and without the covariate. Do not source wingspan data without a permission and terms check.

Reaffirmed, no new action (all families already hold these): append-only point-in-time ledger with model version and chronology checks (ChalkPicks, Model Room's hash-chained ledger), shift-before-window features and an `as_of` feature clock (RonTonPeso, johnshun001), and per-adjustment ablation tables (Model Room). These match the forecast-lock and grading discipline already adopted from the BayesRatings comb.

## Verdict on the rest

Nothing in the public field beats MOD-50 as designed, and nothing contradicts it. The honest field summary for NBA blocks is thin: one peer with a market-free design and a published out-of-sample table that never touches market prices, a points-only NB model that blends the market, and a long tail of portfolio projects that grade themselves on hit rate or ROI with policies chosen on the evaluation data. The sharpest independent signal is negative for edge claims generally: a clean walk-forward project (Syrreall) found the closing line beating its model, and Model Room's own mean forecast was no better than a recent average for blocks. That is consistent with the MOD-50 posture of preregistered bars, a frozen holdout scored once, and a null being a valid result.

## Briefs for owner contact

None. No borrow needs the permission of any repo owner (everything is a reimplementation from our own data). Contact was not made and is not proposed.

## What I did not check

- No code read anywhere; every claim above about a repo's method or results is a README or doc claim, and none was verified or run.
- Model Room's `nba-props-backtest-0.1.0.json` and the 0.2.0 candidate comparison were not opened; the blocks numbers are the doc's table. How the 0.2.0 changes were selected is not visible.
- rj7002/NBABlockProbability was unreadable (README 404, notebook returned empty), so a possible shot-level blocked-shot model was not assessed.
- merrittocratic/nba-props and omedakbari/nba-edge-model were graded from README and tree only; their evaluation files were not read.
- The search surface was GitHub repo and code search with short queries; repo search returned no hits for four queries (including "nba rim protection blocks" and "nba blocks negative binomial"), and three of four code searches returned mostly unrelated hits. A private repo, a notebook-only project, a paper, or a repo that names the market differently (for example "BLK" or "stocks") would be missed. Soccer-style "blocks" and basketball "block" ambiguity was also not separately swept.
- No license text was read; license values are from the API field.
