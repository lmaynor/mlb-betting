# Comb report, MOD-43 (nba-threes-thick): public NBA player-threes models, graded as borrow candidates

Combed 2026-12-27 under the github-model-comb skill, wave 2 (one worker, one row). Read-only public inspection through the shared throttled helper (GitHub API GETs only); no clone, no code read, nothing run, no owner contacted. Full query record and every repo seen are in `INVENTORY.md` next to this report. Registry note for MOD-43 is OWED (this branch does not edit WORKSTREAMS.md).

Contradictions with the row text: none found. One framing note: the row describes the Dec 11, 2026 state (dev-OOF calibration gate failed, slope 0.332, holdout sealed, NOT GRADED). This comb read nothing newer from the row and graded nothing of ours.

## Headline verdict

**Pass on adoption; two small diagnostic borrows and one process borrow. Nothing public beats, or even matches, the MOD-43 construction.**

The public field for "NBA threes made" is thin and mostly student or portfolio work. Of the repos found, only one covers threes as a made-count with a stated distribution and a probability-quality number (a calibrated Brier of 0.1122 on threshold probabilities, a README claim, not comparable to our line-priced log loss). None publishes a paired, held-out, market-benchmarked grade for threes. The only repo whose method discipline is at our level (devinhanif/basketball_predictions) reports that the market beat its model "on every props cell measured so far" (its README claim), which is consistent with our own doctrine that props edges are rare and with MOD-43's pre-registered, bar-gated stance. Nobody in the sample uses the two-stream construction (3PA volume NB conditional on minutes, Binomial thinning with a shrunk make-rate); the closest relatives are minutes x rate negative binomial models (Roho9/nba-props) and generic gradient-boosted regressors with a Gaussian CDF.

What is useful is narrow: a way to localize miscalibration in integer-count distributions, and one hypothesis about why our dev slope is 0.33 (distribution shape varying with projected minutes).

## What the row is

MOD-43 prices NBA player threes made (3PM) over/under, all rungs 0.5 to 9.5, from a PMF built as minutes distribution -> 3PA Negative Binomial -> Binomial thinning with a three-level Beta-Binomial make-rate, one frozen dev-fit log-rate shift, an active-conditional PMF for void-on-DNP books, and direct NB on 3PM as the dev fork. Strength metrics and bars (pre-registered): paired log-loss gain vs the reconstructed incumbent with LB95 > -0.0003; slope in [0.88, 1.12]; low-band bias within +/-2.5pp; ECE < 0.022 and |bias| <= 1.25pp. Status per the row: built, tests passing, dev gate FAILED on both arms (slope about 0.33, ECE 0.053 to 0.063), holdout sealed, not graded, awaiting a refinement lane aimed at the shared minutes/3PA-rate path.

## Per-repo grades (inspected beyond metadata: README read, selected docs where named)

Grades use the SKILL rubric. "Claim" means a README statement I did not verify.

### 1. devinhanif/basketball_predictions (no license; pushed 2026-12-04; 0 stars) -- best discipline in the sample, process and diagnostic borrow
- Scope: NBA games plus player stat lines (points, rebounds, assists, fg3m) with a read-only market stance; README says no orders, no credentials.
- Discipline (README claims, plus two docs read): decision rules committed before results; frozen holdout season with an access-log; clustered CIs required for any claim; paired log-loss with intervals; the live forward log is the arbiter. `docs/prereg/ODDS_BENCHMARK.md` pre-registers scoring live props forecasts against a Pinnacle two-sided price per (stat, game, player, line) for points, rebounds, assists, threes.
- Headline claims: market beats the model on every props cell measured; model weight in its parlay engine is 0. A null result presented as a result, same posture as ours.
- Relevant diagnosis (`docs/research/median_bias_diagnosis_2026-10-15.md`, descriptive, 2022-24, n = 55,320 per stat, including fg3m): the production forecast is calibrated at the median overall but biased by sub-population (positive for players with a book line, negative for those without), with a smooth gradient in projected minutes and level. It attributes part of this to one pooled residual distribution whose skew differs strongly by projected-minutes bucket. It introduces a mid-rank "MIDMED gap" statistic that is zero in expectation for any calibrated integer forecast.
- Doctrine flags: it has a "markets are a prior" budget gate for promotion; the production props arm is reported as market-free in the pieces I read. Not a market-input model as described; I did not read code.
- License: none. Ideas only; reimplement.
- Grade: **high for process and diagnostics, no model to adopt.** Walk-forward and holdout-gated.

### 2. letonny/nba-player-prop-prediction, "CourtVision" (MIT; pushed 2026-11-28; 0 stars)
- Scope includes made threes. Models chosen by chronological validation and negative log likelihood across 52 candidates (CatBoost, XGBoostLSS, NGBoost). Threes selected model: CatBoost, test MAE 0.900, "calibrated Brier" 0.1122 (README table). Separate CatBoost minutes model, MAE 4.913 (claim). Predictions are conditional on the player appearing.
- Weaknesses by its own text: Brier is on evaluated statistical thresholds, not sportsbook lines, so it says nothing about the de-vigged market; the 93.2% hit rate at an 85% probability threshold on 7,695 selections is stated to be exploratory retrospective on a previously inspected season (selection on the evaluation; hit rate is a flattering metric); no forward evidence; no market comparison. A 52-candidate pick on one chronological split carries a multiple-testing cost the README does not apply.
- Doctrine: no market input visible. License MIT, so adaptation is allowed, but there is nothing to adapt: a gradient-boosted regressor is not the MOD-43 construction.
- Grade: **modest.** The only useful number is the minutes MAE (4.913) as a rough sanity reference; populations are not comparable.

### 3. Roho9/nba-props (no license; pushed 2026-11-26; created the day before; 0 stars)
- Closest architecture to ours: minutes model (recency-weighted, shrunk to prior season, back-to-back adjustment, with/without splits), per-minute production shrunk to a prior, Negative Binomial counts with dispersion estimated out of sample, 200 parameter draws x 400 script draws for probability and its uncertainty, a second independent empirical model whose disagreement above 0.10 excludes a prop.
- Doctrine flags: (a) game script draws margin from the closing spread, which is a market price used as an input; (b) a "market blend" at a walk-forward-learned weight, so it blends with market prices. Both are incompatible as a model for us. As a harness/process borrow, the disagreement gate and stress-test list are readable.
- Evidence: the README says walk-forward validation has NOT passed and the dashboard has published "NO QUALIFYING PICKS" every day. An honest null, one repo created two days before inspection.
- Grade: **construction cousin, no evidence, market-contaminated.** Does not do 3PA x make-rate thinning; it models counts directly.

### 4. omedakbari/nba-edge-model (no license; pushed 2026-12-09; 1 star)
- Player props via HistGradientBoostingRegressor per stat including FG3M, trained 2019-24, validated 2024-25, tested 2025-26; predictions blended 40% L10 baseline with 60% model, then P(over) via a Gaussian CDF with the rolling SD. Hand-set tiers; the README's own limitations say no multi-week sample of market lines and uncalibrated thresholds. Blend weight is "derived empirically" by pooling picks (selection on the same evaluation).
- A Gaussian CDF for a count with mean around 2 to 3 is the wrong shape at the low rungs MOD-43 prices (B3 low-band bias bar). Grade: **pass.**

### 5. Skiru/bet (no license; pushed 2026-12-25; 1 star; large private-style repo, Polish docs)
- Evidence files under `docs/sofa/evidence/` include a per-market, per-side calibration experiment on 3.85M rows (test: 281,281 rows, 5,056 games) for player_points, rebounds, assists, threes, PRA, reporting paired dLL, dBrier, ECE and reliability bands with bootstrap-style intervals. The threes lines show a side-asymmetric offset arm (OVER -0.042 vs UNDER +0.042 in arm A) and a slope-like factor of 1.185 in arm B; unit and fit-population are not clear from the one file read.
- Doctrine: this calibrates probabilities derived from market-priced rows (blend files named "blend"), so as a model it is a market-input artifact. Gains are tiny (dLL about -0.0006 to -0.0010).
- Grade: **pass as a model; style reference only** for reporting dLL/ECE/reliability by side. We already do the equivalent.

### 6. RonTonPeso/nba_alpha_prop (MIT; pushed 2026-11-27; 0 stars)
- Points, rebounds, assists only (threes not covered); XGBoost plus PyMC hierarchical Bayes plus lineup shifts; shows model probability next to the Kalshi mid and states "no bets, no EV claims"; the repo lists Calibration/Brier reports under `docs/results/` (not opened). Feature clock `event_time < as_of` and `available_at <= as_of`.
- The market is compared against, not input, per the README. The availability clock is the same discipline as our leakage test. Grade: **not a threes model; nothing new.**

### 7. ron2k1/courtside-showcase (no license; source private; pushed 2026-10-27)
- Claims +38% ROI, 75.9% hit rate on 632 wagers, points and assists only; a probability-bin policy chosen because bins were historically profitable (selection on the same walk-forward). Per-stat temperature calibration. Threes are not whitelisted, which suggests (an inference, not a stated fact) that threes failed its gate.
- Headline metrics are ROI and hit rate, both flattering; no CLV, no log loss. Grade: **discount, no borrow.**

### 8. johnshun001/nba-props (no license; pushed 2026-09-09) -- points, rebounds, assists only; strict leakage discipline (shift(1), merge_asof on prediction time), 276 tests; states it produces no bets because calibration is NOT_READY (one day of odds). Honest and empty. **Pass.**

### 9. merrittocratic/nba-props (no license; pushed 2026-12-27) -- not a model: a raw-capture repo for The Odds API (including player_threes), Kalshi (series KXNBA3PT among others) and Polymarket, with open/morning/close snapshots and a credit guard; data gitignored. Useful only as a signal that a Kalshi threes series exists and is being captured by others. **Pass (no data or code to take).**

### 10. Soskid107/nba-prop-engine (MIT; pushed 2026-03-20) -- shipped model files are points, assists, rebounds; no evaluation numbers in the README. **Pass.**

Seen but only listed (no depth): propedge (README 404, 3 KB, effectively empty), Alphadog (an MLB Cloudflare Workers pack, a code-search false positive), plus the rest of the search lists in INVENTORY.md.

## Borrow list (all reimplementations from our own banks; nothing here needs a license exception)

1. **Mid-rank median/quantile gap by sub-population (from devinhanif median-bias diagnosis).** For an integer PMF, gap = mean(R - E) with R = 1{Y > m} + 0.5 * 1{Y = m} and E = 0.5 * (S(m) + S(m+1)) at the forecast integer median m; zero in expectation for a calibrated integer forecast. Serves MOD-43's low-band-bias bar (B3) and the 0.33 slope: it localizes where the PMF is wrong (by projected-minutes tertile, 3PA-rate tier, line band). Settling test: compute on the dev-OOF panel (dev lined-n 10,271) only; adopt as a standing diagnostic only if it localizes the slope miscalibration to a subpopulation; holdout stays sealed. Count each stratification tried and state the multiple-testing count in the result.
2. **Shape varies with projected minutes (hypothesis from the same diagnosis).** Their pooled residual shape was strongly skewed for short-minutes rows and nearly symmetric for rotation rows. Our PMF is parametric (NB, Binomial, truncated-Normal minutes grid), not a pooled empirical residual, so the mechanism may not transfer, but the symptom (one global frozen log-rate shift, slope 0.33) is a candidate for the same cause: one shift cannot serve all minutes strata. Settling test on dev-OOF: slope and ECE by projected-minutes tertile before and after the frozen shift; if the slope is far from 0.33 in some tertiles and near 1 in others, the refinement lane's target is the minutes/3PA path for those rows, and a minutes-stratified shift becomes a variant (needs a preregistration amendment and a variant count). This is a diagnostic, not a patch.
3. **Frozen-section hash in the preregistration (from devinhanif ODDS_BENCHMARK).** Record a sha256 of the frozen section of PREREG.md in git before scoring. Process only; zero model risk. Settling test: none needed; it either is adopted as a convention or not.
4. **Two-arm disagreement as an abstain signal (from Roho9).** MOD-43 already has two arms (two-stream and direct NB) and the row records the dev fork. Use |p_two_stream - p_directNB| as a candidate serving-time abstain flag. Settling test on dev-OOF only: does disagreement bucket predict residual log loss or calibration error? Low priority, and only after the two-stream arm is calibrated; otherwise the arms disagree for the known reason.

Not borrowed: Gaussian CDF on counts (omedakbari), CatBoost/NGBoost regressors (letonny), any market-blend or spread-as-input scheme (Roho9, Skiru), ROI or hit-rate headline metrics (courtside, letonny backtest).

## Verdict on the rest

Nothing public beats what MOD-43 builds, and nothing in the sample publishes a paired held-out threes grade against a de-vigged market. The honest finding is a null: the field offers diagnostics and discipline, not a better model. MOD-43's blocker is its own calibration slope on the minutes/3PA path; no outside repo fixes that directly.

## Briefs for owner contact

None. No borrow needs permission. Every item above is an idea reimplemented from our own banks; no unlicensed code is used and no repo owner is to be contacted by this comb.

## What I did not check

- No code was read (only READMEs and the named docs/evidence files above); no repo was cloned or run. Every number from a repo is its own README claim.
- Skiru/bet: one calibration file read; units and fit population unclear; I did not read the blend scripts.
- devinhanif: README plus two docs; I did not open the test ledger, the props model code, or the results behind its "market beats model" claim.
- Search depth: 15 repo searches (one over the 14-search budget; the last returned nothing used) and 4 code searches; GitHub search ANDs terms, so several short queries returned empty. Repos with no README-level metric language (most of the long tail in the lists) were not opened. Private repos, non-GitHub hosts, academic papers, and notebook-only projects are not covered. The threes-specific field was small enough that a deeper pass would likely surface only more of the same pattern.
- Did not check license text beyond the API field.
