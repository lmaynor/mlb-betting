# Comb report: MOD-42 (nhl-points-thick), public NHL player-points models

Combed 2026-12-27 by a Sonnet worker under the github-model-comb method, read-only through the shared throttled cached helper. No repo owner was contacted, nothing was cloned or run, and only documents go to git. The full query record and every repo seen are in `INVENTORY.md` beside this report.

## Plain language: what the row is and what was combed

MOD-42 is the dedicated bottom-up NHL **Points** model (built Dec 10, 2026): a direct Negative Binomial on player points, fed by a fundamentals-only game-script vector, causal EWM TOI/per-60 features, and a rolling PP-points-share proxy (no pp_toi_sec exists in our masters). Its preregistered bars were: paired log-loss gain vs a naive trailing-rate baseline >= 0.008, paired gain vs the MOD-38 arm >= 0.002, population ECE <= 0.007, lined ECE <= 0.012, lined slope in [0.95, 1.05]. Per the registry row it was GRADED, BELOW BAR on the frozen holdout (lined n 7,586; gain vs naive -0.00076; ECE lined 0.0718; slope 0.645; w* 0.0; all five bars fail), routed to refinement. The PP-TOI dev evaluation (w2-31) has not run because pp_toi.parquet never landed in the bucket.

I combed GitHub for public NHL player-points (and neighbouring prop) models that report their own strength: 14 repo searches (the cross of nhl / hockey / points / player props with brier, log loss, calibration, walk-forward, CLV, poisson, negative binomial), 2 code searches that returned (2 more hit a GitHub 429 and returned nothing), and 10 repos inspected in depth.

## Headline verdict

**PASS on adoption; two borrows as ideas only (diagnostics, not models).** Nothing found beats or even matches what we run on construction or on grading discipline. Of the ten repos, one is a genuine, honest, points-relevant find (cooperross399/nhl-betting-lab), one is a plausible but unevidenced baseline (mgiancola9/nhl-props), and the rest are toy projects, season-total regressors, synthetic-line calibrators, or market-fed bots. The one repo with a real points result reports a NEGATIVE result (points -4.4% over 6,194 wagers, claimed), which agrees with our own below-bar finding rather than contradicting it.

I did not find a public repo that reports walk-forward per-player points log loss or Brier against a de-vigged market on real quotes. Everything is unlicensed (default copyright), so every borrow is a reimplementation from our own banks.

## Per-repo grades (inspected in depth)

All performance numbers below are README or file claims, not verified.

### 1. cooperross399/nhl-betting-lab - best find, grade B+ (as a process/diagnostic source, not a model)
- 0 stars, no license (API null; default copyright), created 2026-08-25, pushed 2026-12-27, 133 MB tree, 30+ GitHub Actions workflows including `points-model-study.yml`.
- Covers points, goals/anytime, assists, SOG, saves, blocked shots, hits, plus team markets. Walk-forward calibration report for seven markets, 2,508,315 samples (claim); `points` 370,038 samples, Brier 0.1003 raw and pooled, intercept +0.040, slope 0.995 (claim; line mix and sample definition not read, so not comparable to our lined panel).
- Evaluation discipline is unusually honest: the README states "no demonstrated edge" (all markets pooled -0.3%, 95% interval -1.5% to +1.0%, n 25,911 distinct wagers), documents its own earlier inflated numbers (a duplicated store; counting each book quote as a bet), and says `points` -4.4% over 6,194 wagers survives correction on the pooled window and in 2025-26 but is unconfirmed on 2024-25.
- The mechanism it reports: the model is calibrated overall yet "overconfident by 9 to 12 points on exactly the bets it selects" (65% said, 53% observed), a selection effect; regressing outcome on model and market gives the market 0.97 and the model 0.03 (claim). The market is a benchmark, not an input to the model (per README), so doctrine-compatible as a model design; it does compare against prices heavily.
- Ice-time finding (docs/why_ice_time_gets_its_own_correction.md, read): calibration by ice-time bucket reveals opposite-direction errors (model runs hot at under 12 min, cold at 20+ min) that a pooled curve cannot fix; it attributes this to having TOI quantity but not quality, and to shrinkage toward a baseline dominated by high-TOI players. Its follow-up (`why_the_toi_correction_does_not_ship.md`, not read in full; the postscript says) found that bucketing on ACTUAL ice time is hindsight (it encodes blowouts, injuries, overtime, pulled goalies) and the gain vanished when indexed on a pregame expectation. Its PP representation is a goals-share proxy, the same limitation as ours.
- Contamination: self-disclosed and caught (the actual-TOI hindsight; store duplication). Residual risk: I did not read the frame builder.
- Doctrine flags: none disqualifying as a model; it does fit a "correction" per bucket on walk-forward history, which is a calibration layer (ours already has calibration bars).

### 2. mgiancola9/nhl-props - grade C (plausible baseline, no evidence)
- 1 star, no license, created and pushed 2026-09-11. Files `model_train.py`, `models/has_point_xgb.joblib`, `has_point_calibrator.joblib`, `nhl_props/backtest/{grading,pnl}.py`, `grade_model_plays.py`.
- `model_train.py` (read, head only): binary XGBoost classifier for has_point (P(points >= 1), one threshold only), Brier/log loss/AUC on an expanding by-season walk-forward, isotonic calibration. Feature list includes rolling r5/r10 TOI, points, shots, team TOI rank and share, a PP usage proxy, opponent GA/SA and goalie GSAx, and `mp_*` MoneyPuck features that the README describes as SEASON-LEVEL aggregates. I could not confirm from the 7,000 chars of `features.py` read whether the MoneyPuck join is lagged; the SQL I saw states expected usage comes only from prior games. Treat leakage as an open risk.
- No result numbers are published anywhere I read (README is a pipeline description only). MoneyPuck is also on our ruled-out list (commercial-use terms). Single-threshold binary target is a weaker design than our direct count model.
- Verdict: nothing to borrow beyond the (already ours) by-season expanding split.

### 3. LeSingh1/edge-nhl - grade D (flattering metrics on synthetic data)
- MIT, 0 stars, 8 KB, created and pushed 2026-06-07. Claims accuracy 92.3%, Brier 0.060, log loss 0.217 vs 0.281 baseline "on 3.05M held-out rows", trained on 15.2M SYNTHESIZED (player, line, outcome) rows built from game logs (model card, read). A normal model on a rolling mean/sd, isotonic-corrected.
- Synthetic lines across the whole range mean most rows are trivially predictable (very high or low lines), so accuracy and the log-loss lift are not evidence of skill at the market's lines. No market comparison, no walk-forward statement. Reject as evidence; the MIT license would permit adaptation but there is nothing to adapt.

### 4. eembach/nhl-prop-model-go - grade C- (ideas only, unverified)
- 0 stars, API license null (README says MIT but no LICENSE file is in the 86-path tree; treated as unlicensed), pushed 2026-02-02. Go CLI.
- Construction: "Poisson-Binomial mixture" for points/goals/assists as opportunities x conversion, five scenario "game scripts", scenario-conditioned correlations (e.g. SOG over and Points over +0.45 base). It has a backtest package and a blind-backtest command; no result numbers are in the README. Guardrails (no depth-role Overs, PP1 needed for assists) are hand rules.
- Nothing evidenced. The scenario-conditioned correlation numbers are asserted, not measured.

### 5. micahp/legendarypicks - grade B- for process, N/A for points
- 2 stars, no license, pushed 2026-12-28 (API timestamp). Large product repo; the NHL track is TEAM scoring (xG Poisson), not player points. `docs/LEARNINGS-nhl.md` (read) is an append-only decision register with null results published as entries, a documented no-vig SBR closing benchmark (Brier 0.23554, 5,131 games 2018-19 to 2022-23, claim), the rule that a closing price is a benchmark and never a bettable price, and a prototype-must-reproduce-production-`.predict` rule after a missing-intercept bug. One row matters here: "Historical player props: no target-period quote archive; sampled outcomes fail settlement-grade gate; NO PRICE-BASED TEST". Player props are listed as a later phase of its brief.
- Borrow value is process (already largely in our doctrine); no player-points model to grade.

### 6. FatFockFrank888/nhl-propsbot - grade C- (market-fed, SOG only)
- 0 stars, no license, created 2026-11-04, pushed 2026-12-05. SOG-only edge bot: fits a negative binomial to Bovada's "N+ shots" milestone ladder, de-vigs Pinnacle (weighted x2) and US books as references, uses Bovada's continuous closing line for CLV, settles from the NHL boxscore with DNP void. Market prices are inputs to the fair value (README), so doctrine-incompatible as a model. Not points. The milestone-ladder NB inversion is a market-curve technique, not a player model.

### 7. noiseux1523/NHL-Player-Projection - grade D
- 3 stars, no license, last push 2021-10-04. Notebooks for season-total points projection (pool drafting), regression/LSTM/HMM. Season-total target, no game-level probabilities, no evaluation numbers in the README. Reject.

### 8. RileyZurrin/NHL-Points-Predictor - grade D
- 0 stars, no license, last push 2025-03-23. Reports RMSE of end-of-season points totals (gradient boosting 6.52 vs a naive pace extrapolation 12.75, claims), partway-through-season, on 2022-23 only. Season totals, RMSE only, one season. Not a per-game probability model; no calibration or market comparison. Reject.

### 9. jviola1019/nhl-props - grade D (monitor, not a model)
- MIT, 0 stars, created 2026-12-12, pushed 2026-12-23. A JS scoreboard and prop monitor with JSON snapshots; tests are markets/pregame unit tests. No model evaluation. Reject.

### 10. gruberb/fantasy-puck - grade D for this row
- 0 stars, no license, pushed 2026-10-01. Fantasy-league app (Rust) with a Monte Carlo season race and a prediction engine (team Elo, goalie bonus, player projection, calibration are doc headings) and a backtest file; skater goals plus assists for playoff fantasy scoring, not a prop-market model. Docs (05-prediction-engine.md) not read. Pass.

## Borrow list

Both borrows are reimplementations from our own banks; nothing from an unlicensed repo enters our stack.

1. **Pregame-expected-TOI bucket calibration as a diagnostic on MOD-42's dev OOF panel** (idea from cooperross399/nhl-betting-lab). Maps to MOD-42 refinement and the shard_grade plan. Specification: bucket player-games by a strictly pregame TOI expectation (our causal trailing-20 TOI, `shard_toi_t20` / `shard_usage_tier` already exist in the panel), report per-bucket reliability (predicted vs observed P(points>=1)) and Brier on dev, never on the spent holdout. The repo's own lesson is the guardrail: index on pregame expectation only, because actual ice time is hindsight. Settling test: if pooled dev calibration looks acceptable but low-tier and high-tier buckets miss in OPPOSITE directions, the slope/ECE failure we saw on the holdout (slope 0.645) is an ice-time-quality gap and the refinement lane should target role features (PP-TOI from w2-30, once it lands) rather than a recalibration layer. If buckets all miss the same way, it is plain overconfidence and a shrinkage fix applies. Kill condition: no bucket-direction contrast, then drop the idea.
2. **Population vs selected-set calibration split as a standing check** (idea from the same repo's overconfidence-on-selected-bets finding). Maps to MOD-42's two ECE bars (population <= 0.007, lined <= 0.012). Specification: on dev OOF only, report calibration on (a) all modeled player-games and (b) the lined subset and (c) the subset where model-minus-market disagreement is largest, using our own banked consensus panel as the witness. Settling test: if (a) is near-calibrated but (b)/(c) are overconfident, the lined-ECE failure is selection structure and the right response is a disagreement-aware shrink (graded under the same preregistered protocol), not more features. This is a diagnostic about our existing numbers; it is not a new model and not a claim.

## Verdict on the rest

- mgiancola9/nhl-props, eembach/nhl-prop-model-go: pass; no published evaluation, leakage and design risks, unlicensed.
- LeSingh1/edge-nhl: reject; synthetic lines and flattering metrics.
- micahp/legendarypicks: process reading only; nothing for points.
- FatFockFrank888/nhl-propsbot: market-fed, SOG only; pass as a model.
- noiseux1523, RileyZurrin, jviola1019, gruberb: reject for this row.

Nothing found beats what we run. The public field offers no points model with a real market-graded walk-forward, and the best honest repo agrees that a calibrated player-points model does not beat the market by selection. That is consistent with MOD-42's below-bar result and does not contradict it.

## Notes on the row text

No evidence found contradicts the registry row or the cited reports. One point to keep straight in comparisons: cooperross399's points calibration (claim, Brier 0.1003) is a population figure across its own line construction and is not comparable to our lined ECE 0.0718 / slope 0.645; do not quote them side by side.

The row's registry note for this comb is OWED: this worker did not edit WORKSTREAMS.md.

## Briefs for owner contact

None. No borrow requires permission; both are reimplementations of ideas. (If Luc later wants the repo's points-model-study code or its calibration pipeline specifically, cooperross399/nhl-betting-lab has no license, so that would need a brief then: repo cooperross399/nhl-betting-lab, owner cooperross399, ask for a permissive license or written permission for a named file, case that its hindsight-TOI diagnosis is the most useful published account of the points ice-time problem. Luc would make that contact himself; none is recommended now because the idea is reimplementable.)

## What I did not check

- No code was read beyond: mgiancola9 `model_train.py` (head) and `features.py` (head); eembach and cooperross399 READMEs and trees; two cooperross399 docs/outputs files; two micahp docs; edge-nhl model card. No frame builders or evaluation code were read, so leakage in any repo is unchecked beyond what the READMEs disclose.
- Nothing was run; every metric above is a README or file claim.
- `data/outputs/player_props_backtest.md`, `why_the_model_has_no_edge.md`, `why_the_toi_correction_does_not_ship.md` (cooperross399) and `05-prediction-engine.md` (gruberb) were not read in full.
- Search depth: 14 repo searches and 4 code-search attempts, of which two code searches hit a GitHub 429 and returned nothing; ten repos inspected. GitHub repo search ANDs terms and the "nhl points brier / log loss / calibration" and "nhl poisson / negative binomial / anytime point / CLV" phrasings returned zero results, so metric-term coverage of the repo-search surface is thin; two of the four code searches are missing. A re-run of the two failed code queries (negative binomial points, props calibration) is advisable if this row is revisited.
- Private repos, non-GitHub hosts, papers and paid products were not searched.
