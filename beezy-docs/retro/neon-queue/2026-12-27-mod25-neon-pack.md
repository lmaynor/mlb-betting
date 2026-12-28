# Neon consult pack: MOD-25 mod-cbb-props-v2 (college basketball player props, second version), design review owed before the row can read OK

Date: Dec 27, 2026. Registry: MOD-25 (slug mod-cbb-props-v2). The framework checker lists it OWED-BOTH (comb and Neon ruling both missing) per FRAMEWORK-BACKFILL-2026-12-18.md and its Dec 26 breakdown. Related IDs as the registry names them: MOD-23 (mod-cbb-props-v1, the parent whose report named the two targets), MOD-26 (mod-cbb-props-v3, the build after this one), BNK-24 (the bank the frames come from), OPS-39 (fleet backtest program, which regraded this row), RUL-20261201-B-per-market-refit-program, RUL-20261201-models-wiring-calibration.

Decision this unblocks: the Neon design-review pass that lifts the OWED-NEON half of the framework gate for MOD-25 (the comb half is a separate item; see "Comb" below). Concretely, Neon's answers settle (a) which Tier-2 bars govern a CBB props model, (b) whether MOD-25's two verdicts (rebounds KILL on bias, points slope defect declared structural) stand as final given that MOD-26 followed, and (c) which of the comb's borrow ideas, if any, are worth a pre-registered batch. Nothing is built, served, or weighted on the strength of this pack, and nothing places money. This is not a skip case: the row carries two verdicts and a diagnostic rule that a design reviewer can disagree with.

## READ FIRST (what is and is not on git, and what contradicts what)

1. **The row's rebounds KILL has been followed by a PASS in the next row, and the MOD-25 row does not say so.** MOD-26 (mod-cbb-props-v3, same Dec 2 date, same BNK-24 frames, same folds) reports that its candidate, which adds one change on top of MOD-25's R3, "PASSES every Tier-2 prong on all rungs" with pooled bias +1.03pp against the 1.25 bar, verdict "PASS Tier-2 blend-only, shadow" (the MOD-26 row and beezy-ops/cbb-props-model-v3/BUILD-REPORT.md, both on git; I read the row and the report's opening and design section only, not the full v3 report). So MOD-25's "KILL" is the state of the v2 build, not the current state of the CBB rebounds line. The question set below asks Neon how to treat that (Question 2). I did not average this away: both statements are true as dated, and the MOD-25 row text has no pointer to MOD-26.
2. **Two sets of Tier-2 numbers exist in the estate for the same words.** MOD-25 and its builds grade with ECE < 0.030, calibration slope in [0.85, 1.15], and level bias under 1.25pp (build report table headers; BACKTEST-PROGRAM-2026-12-02.md: "Tier-2 bars per RUL-20261201-B: ECE under 0.030 (0.022 game lines), slope in [0.85, 1.15], |bias| under 1.25pp"). The sister ruling RUL-20261201-models-wiring-calibration states Tier 2 as slope in [0.80, 1.15] AND absolute level bias <= 1.5pp (|mean(p_model) - mean(y)| <= 0.015), n >= 2,000. On the 1.5pp bar the headline rebounds miss shrinks to a rounding margin (+1.51pp pooled). Neither ruling names college basketball player props; RUL-20261201-B names CBB game lines only. This is Question 1, and it decides whether the KILL is even a miss. I do not choose between them.
3. **Part of the build's evidence is not on git.** The row cites `cbb-props-model-v2/outputs/kill_ledger_rows.json` and `cbb-props-model-v2/outputs/metrics.json`. On git, beezy-ops/cbb-props-model-v2/ holds ONLY BUILD-REPORT.md. The build script (`build_model.py`), `points_diagnostic.py`, `points_pseudo_check.py`, `outputs/preds_rebounds_v2.parquet`, and both JSON files are not on git. Every v2 number below comes from the BUILD-REPORT text or from a later git artifact that regraded it (the OPS-39 fleet backtest, beezy-ops/backtest-program/). I could not re-derive any number from v2's own outputs.
4. **A kappa (dispersion ratio) figure is not in the MOD-25 report.** RUL-20261201-B's "Universal Tier-2 Promotion Bars" include a dispersion ratio kappa = Var((y - mu)/sigma) in [0.90, 1.10]. The word "kappa" does not appear in the v1, v2 or v3 build reports on git. Whether it was graded and left out of the report, or not graded, is unproven. This is part of Question 1.
5. **The checker's comb credit is unconfirmed.** A comb now exists for this row (branch beezy-ops/sonnet-comb-mod25, REPORT.md and INVENTORY.md, written Dec 27 by a worker). The row text, as registered on the base branch, does not cite it, and check_framework.py is not on git, so I cannot say whether it reads the comb as credited. This pack does not close that half.

## The row's bar and status (verbatim from WORKSTREAMS.md, branch beezy-ops/sonnet-registry-refresh, line 569)

The row has no separate "bar" cell. Its status cell states its bars inline; each is quoted here with its row text.

- Status and design, verbatim: "BUILT Dec 2, 2026 (owner keep-iterating directive; implements exactly the two targets named in the MOD-23 report, nothing improvised; same BNK-24 frames, folds 2023-24 / 2024-25 / 2025-26 vs POWER-devig consensus close, Tier-2 bars, executable grade vs open at v1's cost rule)."
- Rebounds bar and result, verbatim: "REBOUNDS: KILL on the bias prong again, much closer" ... "R3 combined, the pre-specified candidate: LL 0.6834 vs cons 0.6885, gain +0.0051 LB +0.0037, ECE 0.0169, slope 1.097, blend uplift LB > 0 at every w in [0.15, 0.40], but bias +1.51pp pooled fails the 1.25pp bar; per-fold bias +1.17 / +0.31 / +2.96 with the 2025-26 fold carrying the failure; main lines above 6.5 still +3.19 to +3.30pp; executable grade 5,145 fires, ROI -1.2%, interval crosses zero, v1's bleed (z = -1.95) gone but no edge demonstrated".
- Low-line slice bar and result, verbatim: "LOW-LINE REBOUNDS SLICE under R3 (main lines 0.5-4.5): gain +0.0029 LB +0.0011 but slope 1.335 and bias +1.28pp fail the slice bars, executable ROI -1.3% over 3,397 fires; no edge claimed."
- Points bar and result, verbatim: "POINTS: UNCHANGED FROM v1, PASS Tier-2 blend-only stands (carry-forward recomputed from v1's saved predictions, exact match on every number); the main-line slope defect (0.797 vs the 0.85 floor) is declared STRUCTURAL under a diagnostic rule committed before any correction was considered".
- State, verbatim: "Nothing wired live; points remains a shadow-grade blend source at v1, rebounds artifacts not to be consumed".

The row therefore carries several bars (ECE, slope band, level bias, paired-gain lower bound, blend uplift, the executable grade, and separate slice bars). Which of them govern is Question 1.

## Landed evidence (from beezy-ops/cbb-props-model-v2/BUILD-REPORT.md on git; all figures are walk-forward on the BNK-24 frames, graded against the POWER-devig closing consensus; "executable" figures are against the open and are paper, not live; there is no live or realized money in this row, and the Kalshi CLV gate is not applicable because the OPS-39 CBB section records "no Kalshi CBB prop series exists")

Frame and method (as stated in the report). Folds are 2023-24, 2024-25, 2025-26 (2026-27 partial season excluded in v1); 2022-23 rebounds is 95 games, tournament only, excluded as a fold and flagged inside the 2023-24 calibration pool. Open snapshot carries exactly one rung per player-game, so the executable grade is main-line by construction. Executable rule: consensus open probability plus 1 point of cost, fire at an edge of at least +0.025, open probability inside [0.15, 0.85], flat stakes, over side. No fitting touches the test folds; the within-season recalibrations (R1, R3) use strictly earlier dates only.

Rebounds, ablation ladder (all priced close rungs, folds pooled, n = 46,292; consensus LL 0.6885 on every row):

| Config | Model LL | Paired gain | Gain LB | ECE | Slope | Bias pp |
|---|---|---|---|---|---|---|
| R0 control (v1) | 0.6844 | +0.0041 | +0.0025 | 0.0256 | 1.008 | +2.56 |
| R1 recalibration only | 0.6836 | +0.0049 | +0.0034 | 0.0165 | 1.107 | +1.53 |
| R2 dispersion only | 0.6844 | +0.0041 | +0.0025 | 0.0261 | 0.982 | +2.61 |
| R3 combined (the pre-specified candidate) | 0.6834 | +0.0051 | +0.0037 | 0.0169 | 1.097 | +1.51 |

- R3 by scope: all rungs n 46,292, gain +0.0051 LB +0.0037, ECE 0.0169, slope 1.097, bias +1.51; main line n 35,548, gain +0.0039 LB +0.0023, ECE 0.0195, slope 1.117, bias +1.73; main K>=3 n 24,352, gain +0.0045 LB +0.0029, ECE 0.0235, slope 1.086, bias +2.17.
- R3 per-fold bias +1.17 (2023-24), +0.31 (2024-25), +2.96 (2025-26); v1's was +3.03 / +0.69 / +3.63. Blend uplift for R3 clears LB > 0 at every weight from 0.15 to 0.40 (largest gain +0.0042 at weight 0.40).
- R3 bias by main-line band, v1 to R3: 4.5 and below +2.33 to +1.28; 4.5 to 6.5 +2.96 to +1.92; 6.5 to 8.5 +4.14 to +3.19; above 8.5 +4.25 to +3.30. The report states the consensus itself carries +4.77pp of bias on this population.
- Control check: R0 reproduces v1's published numbers on every point estimate; one bootstrap LB differs in the fourth decimal (+0.0025 here, +0.0024 printed in v1) because the random stream is consumed in a different order. Points carry-forward recomputed from v1's saved predictions matches v1 exactly.
- Attribution as stated: "the recalibration did nearly all of the repair, and the dispersion change did essentially none of it." Fitted NegBin size by expected-minutes band (training seasons 2021-22 and 2022-23 only): 2.22 (under 15 min, 68,702 rows), 2.90 (15 to 22, 86,061), 7.01 (22 to 28, 54,297), 13.38 (28 or more, 32,675), against the global 4.73. R2's executable grade is the worst of the four (7,378 fires, -2.7%, z = -2.13).
- The report's diagnosis of the 2025-26 fold (stated as the leading explanation, "not as a proven cause"): the expanding fit pool dilutes the current season, about 36,000 prior-season close rows against about 15,000 in-season for 2025-26, versus about 4,000 against about 18,000 for 2023-24; 2025-26 bias is present from November (+2.89 under v1).

Rebounds, executable grade vs the open (paper, main lines, the build's cost rule):

| Config | Fires | Mean price paid | Flat-stake ROI | ROI 95% interval (date-clustered) | z |
|---|---|---|---|---|---|
| R0 (v1) | 7,077 | 0.459 | -2.5% | [-5.2%, +0.2%] | -1.95 |
| R1 | 5,054 | 0.448 | -1.1% | [-3.9%, +1.9%] | -0.71 |
| R2 | 7,378 | 0.464 | -2.7% | [-5.4%, -0.1%] | -2.13 |
| R3 | 5,145 | 0.451 | -1.2% | [-4.3%, +1.5%] | -0.75 |

Quarter-Kelly log growth for R3: -0.00001 (report). Low-line slice under R3 (main 0.5 to 4.5, n 21,419, 60.3% of fold main lines): gain +0.0029 LB +0.0011, ECE 0.0201, bias +1.28, slope 1.335; 3,397 fires, -1.3%, interval crosses zero (z = -0.67).

Points (unchanged from v1; the v2 work was a diagnostic only):
- v1 all-rungs, n = 64,013: LL 0.6904 vs consensus 0.6898, standalone paired gain -0.0006 (not supported), ECE 0.0116, slope 0.977, bias +1.11pp, blend uplift LB > 0 at every w in [0.15, 0.40]. The v1 report (beezy-ops/cbb-props-model/BUILD-REPORT.md) gives main line n 39,176: gain +0.0006, LB -0.0001, ECE 0.0091, slope 0.797, bias +0.57.
- The slope diagnostic, as stated in the v2 report: the committed rule was to apply a correction only if a pseudo-fold inside the prior seasons (Platt fit on 2021-22, applied untouched to 2022-23) reproduced a main-line slope below 0.85 under the global layer. It gave 1.015 (all-rungs 1.169); in-pool residual main-line slope 0.906. Fold main-line slopes on the test folds: 1.377 / 0.530 / 0.642 (pooled 0.797), consensus on the same rows 1.228 / 1.223 / 0.719. Middle 80 percent of calibrated main-line probabilities sit inside [0.46, 0.51]. The reverse pseudo-fold (fit on 2022-23, applied to 2021-22) gave main-line 0.813 and all-rungs 0.864. The one candidate correction (separate Platt layers for main and alt rungs): forward main 1.015 to 1.082; reverse main 0.813 to 0.936 but all-rungs 0.864 to 0.574, with the alt layer fit on 375 to 397 rows (772 of 11,423 pooled prior-season closing rows carry alt rungs). The report's conclusion: defect declared structural, points stays at v1.

Independent regrade on git (OPS-39 fleet backtest, beezy-ops/backtest-program/BACKTEST-REPORT.md and lanes/cbb_section.md; labeled paper, the same frame): verdict DEAD-ON-PRICE for rebounds v2. Close-frame numbers match the build (n 46,292, gain +0.0051 plus or minus 0.0007, CI [+0.0038, +0.0066], ECE 0.0169, slope 1.098, bias +1.51pp, blend best w 0.40 gain +0.0042 LB +0.0037). Executable at open under a uniform two-sided fire rule (open bank, n 35,526 joined rows): 11,984 fires, ROI +7.9% CI [+6.0%, +9.7%], of which 9,872 are unders at +10.0% and 2,112 overs at -1.9%. That report states the unders reflect a population effect (realized overs, including did-not-play zeros, hit less often than quoted prices imply; the consensus carries +4.77pp of bias on the close population) and not a model edge; it also replicates the build's own rule exactly (5,145 fires, -1.2%, CI [-4.3%, +1.5%]). Points v1 under the same two-sided rule: 3,674 fires, +2.8%, CI [-0.3%, +6.4%] (3,105 unders at +5.7%, 569 overs at -12.6%), against the build's 2,855 fires at -1.6%.

## Comb (beezy-ops/sonnet-comb-mod25, REPORT.md, combed Dec 27 by a worker, read-only; nothing in it is verified by running)

Verdict as written: "Pass on adoption; borrow five ideas, all reimplementations; nothing found beats what we run." The public field for college-basketball player props is thin; two repos report anything, both unlicensed, neither shows an edge against a de-vigged market. The one lab with the same architecture (cooperross399/cbb-betting-lab) reports, by its own README-level claim, that its model loses to the de-vigged price on log loss in all three conference tiers for season 2024 (high-major 0.68839 vs 0.68265, mid-major 0.68793 vs 0.68339, low-major 0.67955 vs 0.67379); the comb notes the benchmarks differ from ours so the numbers do not transfer. No code to be copied (no licence); ideas only.

Each borrow is a variant that would be counted in MOD-25's hypothesis family; the comb says to settle them as ONE pre-registered batch. Stated neutrally, with the settling test as the comb gives it:

- B1. Minutes-bucketed role prior allowed to run downward (rebounds). Target: the high-line level bias. Settling test: build the bucketed prior on training seasons only, refit R3 with it, score on the three folds; pass is pooled bias at or under 1.25pp, 2025-26 fold bias under the bar, bias above 6.5 cut by at least half, all-rungs paired gain unchanged or better (LB > 0); kill is bias above 6.5 still over +2pp. The comb left one precondition unchecked (is the rebounds rate prior already bucketed by minutes?). From git: v1's report says rates are "shrunk toward the player's prior-season rate (120-minute pseudo-count), falling back to league rates", with no minutes-bucketed role prior, so the precondition reads as met on the v1 design; v2 changed only calibration and dispersion.
- B2. Identity-blind role-prior control arm. Settling test: one more arm on the existing frames, paired LL of model minus control with a lower bound. Tells whether the +0.0051 gain comes from player identity or from minutes times a role prior. No new data.
- B3. Both de-vigs, least favourable as headline. Settling test: recompute gain, LB, blend uplift at w in [0.15, 0.40] and bias against proportional de-vig from the saved prediction files, no refit; report if the points Tier-2 pass or rebounds gain LB falls to zero. (Needs the saved predictions, which are not on git for v2.)
- B4. Intervals clustered by game, day and athlete, widest wins. Settling test: re-derive the LBs (+0.0024, +0.0034, +0.0037 in the row) under all three clusterings from the saved predictions. The comb did not know what the row's LBs cluster on. From git: v1's script uses a date-cluster bootstrap (function `cluster_boot`, resampling by game date, B = 400 for the main gains); v2's script is not on git, and the v2 report says only that its ROI intervals are date-clustered.
- B5. Cumulative hypothesis ledger with a family correction stated beside each LB. Process only; no experiment.
- B6 (lower priority). Shooting-luck-removed points read (claimed 0.42 to 0.53 percent points-RMSE gain, source repo's own claim, in-sample fit). Settling test: add as a feature on BNK-24 if it carries shot attempts, paired LL vs v1 per fold with a LB. Relevant only if points is to move beyond blend-only.
- B7 (lower priority). Variance power law sd = a x projection^c. The source's Brier gains are against synthetic lines, not an edge. Comb expects no repair; cheap challenger only after B1 to B4.
- B8 (parked). First-game-back and starting-five-news minutes pieces; needs a flag the bank may not hold.

Data lead (not a borrow): the comb's source lab claims a vendor archive retains CBB assists and threes in 54.9 to 58.8 percent of probed events, which would bear on the MOD-23 row's note (carried in the v1 report, not restated in the MOD-25 row) that assists and threes are "absent from the historical library entirely". Unverified on our provider; a probe would need owner approval and has not been run.

## Questions for Neon

Each question carries the evidence needed to answer it inline. Answers needed: a stated bar or a stated disposition; no pack text implies which.

1. **Which bar governs a CBB props model, and is the rebounds bias miss a miss?** Evidence: build bars are ECE < 0.030, slope [0.85, 1.15], bias under 1.25pp (RUL-20261201-B Universal Tier-2: ECE < 0.030, b_cal in [0.85, 1.15], "level bias < 1.25pp at p = 0.50" via intercept |a| < 0.05, and a dispersion ratio kappa in [0.90, 1.10]). RUL-20261201-models-wiring-calibration Tier 2: slope [0.80, 1.15], absolute level bias <= 1.5pp, n >= 2,000. R3's numbers: pooled bias +1.51pp (over 1.25 by 0.26pp, over 1.5 by 0.01pp at printed precision), slope 1.097, ECE 0.0169, n 46,292; 2025-26 fold +2.96pp, 2024-25 +0.31, 2023-24 +1.17; main lines above 6.5 +3.19 to +3.30pp. The build computes bias as a pooled difference of mean predicted probability and mean outcome across all rungs (v1 script, `bias_pp = (pm.mean() - y.mean()) * 100`; v2 script not on git), not as the logistic intercept at p = 0.50. Kappa does not appear in any of the three build reports. Sub-questions: (a) which ruling's Tier-2 text applies to CBB props, (b) is level bias judged pooled, per fold, or per line band (the 2025-26 fold and the high-line band fail under any of the stated bars), (c) is the dispersion-ratio prong owed for this row.
2. **Does MOD-25's rebounds KILL stand as the final disposition of the v2 build, given MOD-26?** Evidence: MOD-26 recomputes R3 exactly (bias +1.51 pooled, per fold +1.17 / +0.31 / +2.96), then adds a current-season-weighted recalibration and reports: gain +0.0055 LB +0.0038, ECE 0.0130, slope 1.139, pooled bias +1.03pp, per fold +1.18 / -0.25 / +1.98, main lines above 6.5 still +2.76pp, and a verdict of PASS Tier-2 blend-only, shadow, with forward confirmation on 2026-27 named as the next check; its second change (a high-line level term) was not built because its prior-data stability gate failed. Should the Neon review be run on MOD-25 alone, on MOD-23, MOD-25 and MOD-26 as one CBB props family with a single ruling file cited by all three rows, or on MOD-26 only? If MOD-26 is the reviewed design, what should MOD-25's row cite as its closure?
3. **Is the points main-line slope defect correctly declared structural?** Evidence is the diagnostic in "Landed evidence": a rule committed before any correction (apply a fix only if the prior-seasons pseudo-fold reproduces main-line slope below 0.85), one forward pseudo-fold 1.015, the reverse pseudo-fold 0.813 (all-rungs 0.864 alongside), test-fold main slopes 1.377 / 0.530 / 0.642, and a calibrated main-line probability range of [0.46, 0.51] for the middle 80 percent of rows. The pooled slope 0.797 is below the 0.85 floor and, to three decimals, also below the 0.80 floor of the other ruling. Does a single pseudo-fold with a pre-committed rule suffice to waive the main-line slope prong for blend-only use at weights 0.15 to 0.40, or must a different test (more pseudo-folds, a bootstrap of the slope, or a statistic less fragile in a compressed probability range) decide it?
4. **Multiplicity and holdout exposure.** Evidence: v2 graded four configurations (R0 control, R1, R2, R3) with a verdict rule fixed in advance that only R3 could ship, plus one slice, plus on points two pseudo-folds (forward and reverse) and one candidate correction (separate main and alt Platt layers); that is eight reads by my count of the report, and the row states no total and no multiplicity correction. The same three folds (2023-24, 2024-25, 2025-26) were then used by v1, v2 and v3 in turn, with each later build chosen after the earlier one's per-fold results were read (the row says v2 "implements exactly the two targets named in the MOD-23 report"; v3's two changes came from v2's report). The comb adds that its borrows B1 to B4 each add variants to the family. The row names no sealed holdout; the 2026-27 season is excluded as partial. What multiplicity treatment applies across builds on the shared folds (state a rule or count), and does Neon require that the 2026-27 forward data be sealed as the confirming holdout before any CBB props probability is consumed, including shadow blending?
5. **Which executable grade is the grade of record?** Evidence: the build's rule (over side only, synthetic price equal to consensus open probability plus 1 point; R3 5,145 fires, -1.2%, interval [-4.3%, +1.5%]) versus the OPS-39 two-sided rule at the open bank's actual quotes (11,984 fires, +7.9%, CI [+6.0%, +9.7%], 9,872 unders at +10.0%, 2,112 overs at -1.9%). The regrade attributes the under profit to a population effect (realized overs, including did-not-play zeros, hit less often than quoted; the consensus itself shows +4.77pp of bias on the close population), which it says is not model skill. The open bank has exactly one book quote per player-game, so best and median price coincide. Should the executable prong be graded on the over side only, on both sides, or set aside for a shadow-only probability source whose ask is a blend weight, and should DNP zeros be treated as voids or as losses for the grade? (This bears on whether any executable statement in the row can be cited at all; no edge is claimed in the row.)
6. **Which comb borrows enter a pre-registered batch?** Evidence: the B1 to B8 list above with each settling test. The comb recommends settling B1 to B4 as one batch (with B5 as process) so the correction is applied once; B6 to B8 are lower priority or parked. Which borrows, if any, should be pre-registered, in which batch, and does the batch run against MOD-26's candidate (the current state of the rebounds line) or against MOD-25's R3? What would the ruling accept as a null?

What the ruling unblocks, for the record: with Question 1 answered the checker-facing row can state its bar; with Question 2 answered the row can cite a closing ruling file and point at the right successor; with Question 6 answered the comb's borrows are either queued as one batch or parked. Neon is not asked to approve spending, wiring, or any live use.

## Landed-grade table (filled from git; source is the BUILD-REPORT text, not metrics.json)

Filled where numbers exist on git. The v2 JSON outputs and the predictions parquet are not on git, so any number not printed in BUILD-REPORT.md (per-fold gains, the three-way clustered LBs, bias by season-month, a kappa figure) is left blank rather than estimated.

| Item | Rebounds R3 (v2 candidate) | Points (v1, carried forward) |
|---|---|---|
| n (all rungs, pooled) | 46,292 | 64,013 |
| Model LL vs consensus LL | 0.6834 vs 0.6885 | 0.6904 vs 0.6898 |
| Paired gain, LB | +0.0051, +0.0037 | -0.0006, -0.0013 (standalone) |
| ECE | 0.0169 | 0.0116 |
| Slope | 1.097 (main 1.117) | 0.977 (main 0.797) |
| Level bias pp, pooled | +1.51 | +1.11 |
| Level bias pp, per fold | +1.17 / +0.31 / +2.96 | not printed in the v2 report |
| Blend uplift LB > 0, w in [0.15, 0.40] | yes, all w (max +0.0042 at 0.40) | yes, all w (max +0.0005 at 0.40 all-rungs) |
| Executable vs open (build rule, paper) | 5,145 fires, -1.2%, [-4.3%, +1.5%] | v1: 2,855 fires, -1.6% (MOD-23 row); interval [-4.9%, +1.9%] (OPS-39 cbb_section) |
| Kappa (dispersion ratio) | blank: not in any report on git | blank: not in any report on git |
| Per-fold paired gain | blank: not in the v2 report | per-fold all-rungs +0.0003 / -0.0027 / +0.0008 (v1 report) |
| Three-way clustered LB (game, day, athlete) | blank: not computed on git | blank |
| Proportional de-vig sensitivity | blank: not computed on git | blank |

## What is NOT being asked

- No weight, flag, deploy, scheduler, or live-use change; rebounds artifacts stay "not to be consumed" and points stays a shadow blend source until Neon and Luc act.
- No re-run of v1 or v2, no new build authorization, no spend, no order.
- No game-line (MOD-27 and CBB-GL) or NBA/NHL questions; the CBB game-lines family is a separate lane.
- No reopening of the NegBin minutes-band dispersion (R2) as a repair line: the report records it as a null for the level, and the question set does not re-ask it.
- No contact with the comb's source repo owners; the comb recommends none.
- No claim of an edge: the row claims none, and this pack does not.

## What I did not check

- Any v2 output or script (build_model.py, points_diagnostic.py, points_pseudo_check.py, metrics.json, kill_ledger_rows.json, preds_rebounds_v2.parquet): not on git; their contents are unproven here. I did not run anything.
- The full MOD-26 BUILD-REPORT beyond its opening and design section, and whether MOD-26's pass was graded under a different bias definition than MOD-25's.
- Whether the checker credits the comb for MOD-25 (check_framework.py is not on git), and whether the comb's registry note was ever added to the row.
- The comb's claims about outside repos (cbb-betting-lab, ethanlee1276/App): reproduced here only as the comb states them; I did not open those repos.
- What the row's LBs cluster on for v2 (only v1's script is on git), and whether BNK-24 carries shot-attempt columns (needed for B6).
- Whether a kappa figure was computed and omitted from the reports.
- The deployed state: nothing in this row is wired live per the row; I did not check Cloud Run.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
