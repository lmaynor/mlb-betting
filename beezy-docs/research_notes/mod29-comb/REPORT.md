# Comb report: MOD-29 (mod-blk-v2), NBA player blocks, GitHub public field

Combed 2026-12-27 through the shared throttled, cached read-only GitHub helper. Nothing was cloned, no code was run, no repo owner was contacted. The full query record and every repo seen are in `INVENTORY.md` next to this report. Written by a Sonnet comb worker under the wave-2 brief; I am a reader and grader, not a design authority.

Contradictions with the row text: none found. The row's claims were not re-verified here (I did not read mod-blk-v2/BUILD-REPORT.md or the kill ledger; the brief scoped the read to the WORKSTREAMS.md row).

## Plain language

MOD-29 is our NBA player blocks (BLK) over/under family: a count model (negative binomial) over a minutes mixture, with a stage-2 priced-frame recalibration and an opponent rim-exposure block. As the registry records it, the family is held as a Tier-2, blend-only shadow witness at a 0.14 blend weight behind the Dec 15 liquidity gate, by owner override of the RUL-20261203-A kill. Its strength metrics are the paired uplift over consensus (+0.00027, CI [-0.00010, +0.00066]), executable ROI at consensus fair odds (+1.90%, CI [-0.19%, +3.96%]) against a +2.0%-or-positive-LB bar, population ECE/slope/bias, and the blend weight c* against a 0.15 floor.

I combed the public field for NBA blocks models and for NBA player-prop models that report probability quality. Headline result:

**Pass on adoption. No public repo found beats or even matches what we run on blocks. Two small process borrows, one corroboration.**

- Only ONE public repo found prices NBA blocks at all (a code-search hit, not a repo-search hit): `emets393/new-wagerproof`, whose research script prices blocks, steals, threes, assists, rebounds and points with Poisson / negative binomial / empirical-bucket count distributions. Its own published results table shows NO edge on blocks versus the blind-under baseline (delta +0.05 ROI points for the NB variant at top-10% best line). That corroborates our own null/borderline finding; it is a negative result from a second party, not a competitor.
- Everything else is points / rebounds / assists / threes (and PRA combos). Most are portfolio projects with hit-rate or accuracy headlines, no de-vigged market comparison, or no license.
- The nearest architecture match to ours is `GradyO21/Prop-EV-Calculator` (negative binomial + four-part minutes mixture + market blend fitted on logged lines), on points. It reports a tiny log-loss gain and says plainly it is not proof of an edge. Independent corroboration of the design pattern; nothing to take except a harder baseline idea.

## Per-repo grades (inspected in depth)

Grades are from READMEs, trees, and (where noted) one named short file. Every metric below is the repo author's CLAIM, not verified by me.

1. **emets393/new-wagerproof** (no license, 0 stars, pushed 2026-12-28, 1.1 GB, no description). Read `research/bball-odds/nba_props_count_model.py` and its output `NBA_PROPS_COUNT_BRIEF.md` in full, and the docstring of `nba_props_model.py`.
   - Evaluation: rolling-origin refit every 2 months on strictly earlier data (train mask is months before the block). Graded at real T-60 prices on 2023-24 to 2025-26 across six markets, and reported against a BLIND UNDER baseline on the identical rows with consensus and best-line venues kept separate. The stated reason: the prop market's standing over-shade makes beating 50% meaningless. This is better grading discipline than most of the field.
   - Blocks result (the author's table, top-10% by edge at the best line): Poisson +0.04% ROI vs blind -0.38% (delta +0.42), NB +2.12% vs +2.07% (delta +0.05), empirical-bucket -2.95% vs -1.69% (delta -1.26), n about 3,466 each. No blocks edge over blind-under in any variant. Pooled over all six markets, NB top-10% best-line delta is -0.48.
   - Doctrine flag (inferred from code, a claim not a verified fact): the feature selector takes every numeric panel column not in a LEAK set. `cons_line` and `cons_p_over` are not in the LEAK set shown, so market consensus is probably inside X. If so it is incompatible as a model under our doctrine (market is witness, never an input). The edge is also measured against the market's no-vig P(over), the same convention we use.
   - Metric weakness: ROI and win rate only; no log loss, Brier, ECE or slope reported for the count variants; the top-decile cut is selected by edge on the same walk-forward it grades.
   - Contamination: the leak guard is asserted in code (good). Dispersion is fitted on train residuals only. Empirical buckets use train quantiles only. I saw no obvious leak, but I read only the two files.
   - License: none (default copyright). Ideas only.
   - Verdict: no model borrow; process borrow (blind-under control) is below.
2. **GradyO21/Prop-EV-Calculator** (no license, 0 stars, created and pushed 2026-12-24). NBA POINTS only. Negative binomial GLM, empirical-Bayes player effects, four-part minutes mixture (early exit, blowout, regular, overtime), market de-vigged and blended with a weight fitted on logged lines (0.87 market weight on Dec 24).
   - Evaluation (claims): 631 real lines, Oct 26 to Dec 14 2026: market-alone log loss 0.69237, blended 0.68990, Brier 0.24961 vs 0.24838. The author says the blend weight and an injury setting were chosen on those same lines and the result is "not proof of an edge". Held-out season CRPS: 4.291 vs 4.311 for a recent-rate x recent-minutes baseline, about 0.5%, which the author calls close to noise without hand-set starting values.
   - Doctrine: blends with the market, so incompatible as a model under our doctrine. It is a witness-weight analogue of our own blend c*, not an input to the count model, so ambiguous; the market weight is fitted, not fixed.
   - Honesty: high. Reports its own selection-on-evaluation caveat and a flattering older check (CRPS gain 0.161) against a weak baseline.
   - Activity: created the day it was pushed, so one-day history. License none.
   - Verdict: design corroboration, one baseline borrow.
3. **ron2k1/courtside-showcase** (no license, 0 stars, pushed 2026-10-27). Points and assists only; source private. Claims 75.9% hit rate and +38% ROI on 632 wagers, walk-forward, with a "bin policy" that blocks probability bins that were unprofitable "historically" and a per-wager edge gate. Fail: the bin policy and gate thresholds are chosen on the backtest they are graded on (selection on the evaluation), no baseline or de-vigged-market comparison, ROI and hit rate as headlines, source not inspectable. The hit rate is not plausible for a priced market and is read here as evidence of selection, not skill. Reject.
4. **letonny/nba-player-prop-prediction** (MIT, 0 stars, pushed 2026-11-28). Points, rebounds, assists, threes. CatBoost / XGBoostLSS ZINB / NGBoost, a minutes model (4.913 minute MAE, claim), calibrated Brier 0.078 to 0.112 on thresholds (not on sportsbook lines, per the author). The 93.22% hit rate at a 85% probability cutoff is on a previously inspected season, labelled exploratory by the author. No market comparison, no CLV. Reject; MIT noted, but nothing to adapt for blocks.
5. **omedakbari/nba-edge-model** (no license, 1 star, pushed 2026-12-09). Points, rebounds, assists etc. HistGradientBoosting plus a Gaussian CDF over rolling std, a 40% L10 blend weight chosen by pooled Brier grid search (disclosed as a compromise across stats). Headline is hit rate by confidence threshold. Market-line history was admitted as too short for ROI/CLV. Reject: Gaussian for counts and hit-rate headline; honest about its limits.
6. **johnshun001/nba-props** (no license, 0 stars, created and pushed Sep 2026). Points/rebounds/assists distribution ensemble; shift(1) features, chronological splits, fail-closed NOT_READY gating when calibration or CLV evidence is missing. Reports MAE only; says plainly that the database held one day of odds so no probability calibration exists. Process grade high, evidence none. Reject for borrow; the fail-closed idea is one we already apply.
7. **Syrreall/nba-model** (no license, 0 stars, created 2026-12-09). Game win probability, spread, totals, props. Walk-forward on log loss; the README states the model does NOT beat the closing line (market log loss 0.619 vs model 0.634) and that props are untested against prop prices. Honest null, no blocks. Reject.
8. **RonTonPeso/nba_alpha_prop** (MIT, 0 stars, pushed 2026-11-27). Points, rebounds, assists via XGBoost + PyMC hierarchical model, compares posteriors to Kalshi mid, "no bets, no EV claims", point-in-time clocks, Brier reports in docs/results. Cannot see the Brier numbers from the README. Process-aligned, no blocks; reject for borrow.
9. **merrittocratic/nba-props** (no license, 0 stars, pushed 2026-12-27). A raw capture repo (The Odds API, Kalshi, Polymarket; points, rebounds, assists, threes, PRA combos; open / morning / close snapshots; credit guard; exclusive-create raw files). Not blocks and not a model README in what I read. Capture design only; no block lines captured. Reject.
10. **OlisaAsielue/nba-player-props-model** (no license, 0 stars, created and pushed 2026-11-07). Points only; XGBoost residual over a 10-game average; MAE vs naive baseline on a held-out season; normal approximation with a push correction; CLV tracker scripted but no forward CLV reported. Reject.

Seen by metadata only (not graded in depth): `praveenpuviindran/propedge` and `vemana05/sports-prop-prediction-engine` (README 404 through the helper), `Khavel/proplab-mcp` (its "blocks" are scoring blocks of a 7-block model, not the NBA stat), plus the lists in INVENTORY.md.

## Borrow list (all reimplementations from our own banks; no code adapted)

1. **Blind-under control on identical rows (process; source: new-wagerproof, no license, idea only).** Grade MOD-29's executable-ROI bar alongside a blind-under (and blind-over) strategy on the same priced rows, at consensus and at best-line venues kept separate, so any over-shade in the blocks market cannot masquerade as skill. Maps to MOD-29's executable ROI at consensus fair odds (+1.90%, CI [-0.19%, +3.96%]) and to the Dec 15 liquidity gate. Settling test on our banks: on the same holdout K>=3 priced rows, compute blind-under ROI at consensus fair odds; if the model's ROI minus blind-under ROI has a paired CI containing zero, the +1.90% is not model skill. Cheap and does not touch the shipped model.
2. **Harder baseline in the kill ledger (design; source: Grady, no license, idea only).** Add a recent-block-rate x recent-minutes baseline (a naive count prediction) next to the flat-prior baseline (LL 0.75781). The registry notes v1's flat-prior gap is the family's largest, which suggests the flat prior is a weak yardstick. Settling test: paired holdout log loss of v2-rim against the naive recent-rate x expected-minutes NB baseline on the all-lines frame and the K>=3 priced slice; if the gap shrinks to the level of the uplift, the kill ledger should report both.
3. **Empirical-bucket shape check near the line (design check; source: new-wagerproof, idea only).** Read P(X > line) off realised counts in buckets of predicted mean, as a non-parametric reference next to the NB. Settling test: holdout reliability at line 0.5 and 1.5 for NB vs bucketed empirical PMF; if the bucketed version beats our NB at the zero-mass end, the zero-inflation result (profiled, pi = 0.00) is worth re-checking against minutes-conditioned zero mass. Low priority: the registry says zero-inflation was profiled and not adopted.

Not borrowed: any model, features, or code. Nothing found improves the count model, the minutes mixture, or the rim-exposure block.

## Verdict on the rest

Nothing beats what we run on blocks. The public field is overwhelmingly points / rebounds / assists with accuracy or hit-rate headlines; the only blocks pricing found reports no edge over the blind-under baseline, which agrees with our own record that the blocks family is information-bound and marginal. The one design match (Grady) arrives at the same architecture and the same kind of tiny, self-selected gain.

## Briefs for owner contact

None. No borrow needs a license exception or an owner's permission.

## What I did not check

- No code read beyond two short research files in new-wagerproof (`nba_props_count_model.py` in full, and the head of `nba_props_model.py`); the panel construction, `_venue`, and what `feature_cols` actually includes were not read, so the market-in-features flag is inferred.
- Nothing run, nothing reproduced; every repo metric is the author's claim.
- READMEs for propedge and vemana05 returned 404; their graded status is metadata only.
- Search depth: 13 repo searches and 3 code searches (see INVENTORY.md). Repo search ANDs terms and the helper returns a short list per query, so many results were seen by name only. Blocks-specific queries returned almost nothing; a different phrasing (for example "stocks and blocks", "rim protection", "defensive props") was not tried. Private repos, GitLab/HuggingFace/Kaggle notebooks, and papers were not searched.
- Not read: mod-blk-v2/BUILD-REPORT.md, RIM-EXPOSURE-REPORT.md, and the kill-ledger JSONs, so the borrows are specified against the registry row text only.
- Registry note owed: the MOD-29 row in beezy-docs/WORKSTREAMS.md needs a one-line note that this comb exists. I did not edit WORKSTREAMS.md (50 workers; edits would conflict).
