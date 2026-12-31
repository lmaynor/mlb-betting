# Neon ruling: MOD-68 Part 2, adoption disposition on the landed grade
# Consult run Dec 31, 2026, 12:54-1:00 PM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: model menu showed Neon checked (highest tier offered); Thinking level submenu showed High checked; composer read "Neon High".
# Conversation: https://gemini.google.com/app/392a51ebaec034ea
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-mod68-part2.md
# Part 1 ruling: ~/workspace/beezy/argon-rulings/RUL-20261231-mod68-design-review.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-68 (nba-pace-efficiency-totals, Part 2: Adoption Disposition on Landed Grade)

MOD-68 v1 FAILS decisively on both legs of the frozen Dec 24, 2026 bar and every Part 2 integrity check; it is NOT ADOPTED as ENGINE-01's market-free total_mean path, ENGINE-01 T1 stands unchanged, and the null must be published verbatim in the RES-55 table immediately.

1. Adoption denied; T1 stands: On the landed grade (mod68-pace-totals-test-run2, Dec 31, 2026, n = 3,686, 8/8 pre-flight PASS, ot_tie_failures = 0, 1,229 vault games zero-touch masked under train_and_eval), MOD-68 v1 fails Leg 1 outright (pooled ΔMAE = +0.1211, 95% CI [+0.0590, +0.1842], entirely above zero), fails Leg 2 on two of three weighted seasons (2022-23 +0.2582 [+0.1451, +0.3630]; 2023-24 +0.2457 [+0.1411, +0.3545]), fails pooled ΔRMSE (+0.1882 [+0.1241, +0.2501]), and fails signed mean bias (-0.9446 vs. T1 -0.3332). All downstream adoption gates (market-witness non-regression, MOD-68 CI settings lock, untouched forward/shadow parity) are moot and must not run.

2. Q2 Kill Screen — Rule (b) (compute zero-refit same-target decomposition first, self-executing closure): Because the grade artifact's emitted reg_only_delta_mae (-0.3846) and reg_only_delta_rmse (-0.5423) are mixed-target reads (variant vs. regulation totals; comparator vs. final totals), compute the exact same-target regulation decomposition on the already-saved n = 3,686 per-game rows (zero refit, zero desktop job, zero vault touch) before finalizing Borrow 3's closure. This corrects the invalid -0.3846 read for the RES-55 publication and executes Part 1's kill screen mechanically.

3. Variance math strongly predicts immediate Borrow 3 closure; Priority (a) conditionally barred: While P(OT) under-prediction landed exactly where Part 1 predicted (0.0280 predicted vs. 0.0532 realized; 1.90x shortfall, matching the -0.6114 pt relative mean bias), MSE decomposition of the landed headline shows that 89.0% of MOD-68's squared-error loss (+6.3372 of +7.1184 ΔMSE) is pure error variance and only 11.0% (+0.7812) is mean bias. Even zeroing MOD-68's bias completely leaves counterfactual RMSE at 18.9825 vs. T1's 18.8178 (+0.1647 worse). Priority-(a) OT-lift calibration is barred unless the same-target regulation core beats de-lifted T1 by at least 0.02 MAE with non-worse RMSE and a zero-refit oracle OT-rescaling ceiling check turns the headline negative.

4. RES-55 null publication unblocked now: Publish the MOD-68 v1 null verbatim in the RES-55 table and commit the RES-55 one-page pilot template against this run (recording the pre-flight defect catches, the first-window plumbing lesson, the mixed-target diagnostic trap, and 2025-26 n = 1 frame coverage). Do not write a production settings lock test for rejected MOD-68 constants; keep the lock-test pattern bound to the first kept MOD change.

5. Cross-lane obligations (no ENGINE-01 patch): T1's -0.3332 bias sits inside the ±0.50 pt band and obligates no ENGINE-01 change. The pilot does produce two lasting cross-lane records: (a) a standing warning for ENGINE-01 / MOD-39 / future NBA totals work that uncalibrated Gaussian margin tie mass under-predicts NBA OT rates by 47.4% (0.0280 vs. 0.0532), and (b) documentation that the banked MOD-39 grading frame carries n = 1 in 2025-26 (effectively three seasons, 2022-23..2024-25). MOD-39's vault remains permanently sealed.

Provenance & Revision Discipline: All grade metrics trace verbatim to the Dec 31, 2026 Part 2 consult packet; Part 1 rulings trace to RUL-20261231-mod68-design-review.md in 📊 Beezy.FYI. Zero Part 1 numeric bars are altered (the -0.02 pt kill screen and variants_tried <= 3 cap stand unchanged). Operational feasibility guards added to prevent wasted compute on a variance-dominated core are tagged [Neon estimate — basis: ...] per standing discipline.

Q1 — Adoption Disposition and Registry Row Wording

Ruling: CONFIRM — MOD-68 v1 is NOT ADOPTED as ENGINE-01's market-free total_mean path. ENGINE-01 T1 stands unchanged as the market-free totals path of record. MOD-39's sealed vault remains untouched.

Gate-by-Gate Disposition on the Landed Grade (n = 3,686)

Check | Governing Bar (Part 1) | Landed Value (mod68-pace-totals-test-run2) | Status
Frozen Leg 1 (Hillclimb) | Pooled ΔMAE 95% CI entirely below 0 | +0.1211 [+0.0590, +0.1842] (15.0682 vs. 14.9470) | FAIL (OUTRIGHT)
Frozen Leg 2 (Hillclimb) | No season ΔRMSE 95% CI entirely above 0 | 2022-23: +0.2582 [+0.1451, +0.3630]; 2023-24: +0.2457 [+0.1411, +0.3545]; 2024-25: +0.0629 [-0.0382, +0.1622] | FAIL (2 OF 3 SEASONS)
Part 2 Pooled RMSE | Pooled ΔRMSE ≤ 0 | +0.1882 [+0.1241, +0.2501] (19.0060 vs. 18.8178) | FAIL
Part 2 Signed Bias | Within ±0.50 pts AND no worse than T1 | Variant -0.9446 vs. T1 -0.3332 (-0.6114 pts worse) | FAIL (BOTH PRONGS)
Part 2 Season MAE | No season ΔMAE 95% CI entirely above 0 | 2022-23: +0.1469 [+0.0258, +0.2615]; 2023-24: +0.1786 [+0.0721, +0.2882]; 2024-25: +0.0408 [-0.0567, +0.1430] | FAIL (2 OF 3 SEASONS)
Downstream Adoption Gates | Market-witness non-regression, MOD-68 CI lock test, untouched 2026-27/shadow parity | Not run | MOOT — DO NOT RUN

Registry status wording: Exact immediate and automatic-terminal strings are specified in the Ruling File Path and Registry Sync section at the end of this ruling.

Buildable next step: Record NOT ADOPTED on the MOD-68 row, cite both Part 1 and Part 2 ruling files, and confirm zero changes to ENGINE-01 T1 serving or CI.

Settling measurement: ENGINE-01 total_mean remains on banked T1 (pts_pred + opp_pts_pred), zero MOD-68 code is wired into serving, and outputs/vault_game_ids.json (1,229 masked) remains unopened.

Q2 — The Q3 Kill Screen: Branch (a) vs. Branch (b)

Ruling: BRANCH (b) — Compute the zero-refit, same-target regulation decomposition from the already-saved n = 3,686 per-game rows FIRST, with Borrow 3's final closure vs. follow-up eligibility governed mechanically by the result (no second consult needed if it trips the kill screen).

1. Why Branch (b) Governs Over Branch (a)

Invalid emitted diagnostic cannot stand uncorrected: The artifact's emitted reg_only_delta_mae = -0.3846 and reg_only_delta_rmse = -0.5423 score pred_reg_variant against actual_reg_total while scoring pred_comparator against actual_final_total. On the 5.32% of games going to overtime, that comparison strips ~20+ points of OT surprise exclusively from the variant arm while leaving 100% of OT surprise inside the comparator arm — manufacturing a pure target-definition windfall of roughly ~0.50–0.65 MAE points [Neon estimate — basis: 0.0532 realized OT rate × ~10–12 pt net MAE jump on OT games]. Publishing or leaving -0.3846 uncorrected would misstate the core read in the RES-55 record.

Zero cost, full Part 1 fidelity: All required columns (actual_reg_total, actual_final_total, pred_reg_variant, p_ot_variant, pred_variant, pred_comparator) are already persisted on disk. Executing the exact Part 1 kill screen requires zero refitting, zero desktop submission, and zero vault exposure.

2. Exact Same-Target Decomposition Specification (Zero Refit, Saved Rows Only)

Construct the comparator's regulation-only counterpart ŷ_i^reg,T1 from the saved n = 3,686 rows without touching any external data or refitting T1:

1. Primary governing comparator counterpart (causally de-lifted T1): Because T1 is an OT-inclusive single-Normal mean with no native regulation output, subtract the strictly causal unconditional expected OT points per game observed on earlier graded dates:

L̄_<d_i = (1/|S_<d_i|) Σ_{j ∈ S_<d_i} (y_j^fin − y_j^reg), ŷ_i^reg,T1 = ŷ_i^T1 − L̄_<d_i

where S_<d_i is the set of all saved graded rows with ET schedule date strictly before game i's date d_i (including non-OT games where y_j^fin − y_j^reg = 0). For opening-date cold-start rows where |S_<d_i| < 100 games, shrink L̄_<d_i toward the constant league prior 1.10 pts/game (~5.5% × 20 pts) with weight 100 games [Neon estimate — basis: stabilizes week-1 de-lifting before 100 graded games accrue without lookahead].

2. Two mandatory companion sanity checks (non-gating, emitted alongside the primary read):

Pooled-constant de-lifted T1: ŷ_i^T1 − L̄_pooled, where L̄_pooled = (1/3686) Σ_{j=1}^{3686} (y_j^fin − y_j^reg) (verifies expanding-window drift is negligible).

Unadjusted T1 vs. actual_reg_total: pred_comparator scored directly against actual_reg_total without subtracting L̄ (strictly a conservative sensitivity bound in MOD-68's favor, since unshifted T1 carries an artificial ~+0.8 pt upward bias on regulation totals).

3. Target & bootstrap parity: Score both arms (pred_reg_variant and ŷ^reg,T1) against the identical target actual_reg_total across all n = 3,686 graded rows using the exact preregistered day-clustered bootstrap (B = 2,000, seed = 20261224), emitting:

Pooled and per-season reg_only_delta_mae_same_target and reg_only_delta_rmse_same_target with 95% CIs, plus signed bias of both arms against actual_reg_total.

Cold-start vs. mature-season split (early season: first 20 team games or dates on/before Nov 30 of each season vs. mature season: Dec 1 onward [Neon estimate — basis: aligns with the frozen 20-game prior-weight stabilization horizon]) to evaluate the Part 1 priority-(b) cold-start branch cleanly.

3. Exact Threshold Application (Self-Executing Decision Rule)

Apply the Part 1 threshold (-0.02 MAE points, unchanged) to reg_only_delta_mae_same_target (variant minus causally de-lifted T1 on actual_reg_total):

CLOSED PERMANENTLY (Borrow 3 rejected, zero follow-up variants — automatic without a third consult): Fires if EITHER:

1. Pooled reg_only_delta_mae_same_target is strictly greater than -0.02 pts AND mature-season (Dec 1 onward) reg_only_delta_mae_same_target is also strictly greater than -0.02 pts (core is dead both pooled and post-cold-start); OR

2. Pooled reg_only_delta_mae_same_target is at most -0.02 pts, YET reg_only_delta_rmse_same_target is strictly greater than 0 [Neon estimate — basis: prevents reopening a construction whose apparent MAE edge is variance-inferior on regulation totals] AND the Q3 oracle OT-rescaling ceiling check fails to clear headline ΔMAE < 0.

FOLLOW-UP BUDGET UNLOCKED (strictly capped at Part 1's variants_tried <= 3, one variant at a time, freshly preregistered, requires Luc's desktop authorization):

Priority (a) — Calibrated OT lift: Admissible only if pooled reg_only_delta_mae_same_target <= -0.02, reg_only_delta_rmse_same_target <= 0, and Q3's zero-refit oracle OT-rescaling check turns headline pooled ΔMAE < 0 and ΔRMSE ≤ 0.

Priority (b) — Single half-life OR prior-weight variant (never both): Admissible only if pooled reg_only_delta_mae_same_target fails -0.02, yet mature-season reg_only_delta_mae_same_target <= -0.02 with reg_only_delta_rmse_same_target <= 0 while early-season/cold-start weeks account for the miss.

Buildable next step: Run a local read-only decomposition script against the saved n = 3,686 per-game parquet/CSV emitting primary causally de-lifted same-target reads, both sanity bounds, the early/mature season split, and Q3's oracle OT-rescaling ceiling check into reg_only_decomposition.json.

Settling measurement: reg_only_decomposition.json confirms assert target_variant == target_comparator == "actual_reg_total" on all 3,686 rows, replaces the mixed-target -0.3846 artifact read in the RES-55 table, and mechanically flips MOD-68 to CLOSED (BORROW 3 REJECTED) if the kill screen fires.

Q3 — Admissibility of Priority-(a) OT-Lift Calibration

Ruling: The core-win precondition binds strictly. Under the governing Q2 Branch (b), Priority (a) is CONDITIONALLY BARRED unless both the same-target regulation core beats de-lifted T1 (<= -0.02 MAE, <= 0 RMSE) AND a zero-refit oracle OT-rescaling ceiling check proves OT calibration can close the headline loss. Under the landed variance math, Priority (a) is expected to fail this check and remain barred.

1. Why Confirmed OT Under-Prediction (0.0280 vs. 0.0532) Does Not Rescue the Headline

Part 1 predicted Gaussian tie mass would yield ~2.8–3.0% vs. ~5.5–6.0% realized and ~0.5–0.6 pt under-prediction. The landed numbers hit that prediction almost exactly (0.0280 vs. 0.0532, a 1.900x ratio and -0.6114 pt relative bias vs. T1). However, exact bias²-vs-variance decomposition of the landed headline proves the OT mean shortfall is only a minor fraction of why MOD-68 lost:

Total MSE deficit: MSE_var = 19.0060² = 361.2280 vs. MSE_T1 = 18.8178² = 354.1096 ⟹ ΔMSE = +7.1184.

Mean-bias contribution: Bias_var² = (-0.9446)² = 0.8923 vs. Bias_T1² = (-0.3332)² = 0.1110 ⟹ ΔBias² = +0.7812 (11.0% of ΔMSE).

Error-variance deficit: Var_var = 360.3358 (SD = 18.9825) vs. Var_T1 = 353.9986 (SD = 18.8149) ⟹ ΔVar = +6.3372 (89.0% of ΔMSE).

Zero-bias counterfactual RMSE: Even if OT calibration magically drove MOD-68's bias from -0.9446 to exact 0.0000, pooled RMSE would drop only from 19.0060 to 18.9825 — still +0.1647 pts worse than T1 (18.8178).

MAE direction: Under a right-skewed OT final-total distribution (mean > median), shifting predictions downward by -0.61 pts relative to T1 moves closer to the median and cannot explain a +0.1211 [+0.0590, +0.1842] MAE loss (even under symmetric Gaussian error at σ ≈ 18.8, moving bias from -0.33 to -0.94 adds only ~+0.017 MAE points [Neon estimate — basis: (0.8923 - 0.1110) / (sqrt(2*pi) * 18.8)]).

2. Zero-Refit Oracle OT-Rescaling Feasibility Check (Required Before Any Priority-(a) Spend)

Inside the Q2 saved-row script, compute the in-sample best-case OT-lift rescaling on the 3,686 saved rows:

ŷ_i^oracle-OT = ŷ_i^reg,var + (0.0532/0.0280)(ŷ_i^var − ŷ_i^reg,var) = ŷ_i^reg,var + 1.900 ⋅ lift_i

Score ŷ^oracle-OT vs. pred_comparator against actual_final_total. If this generous, in-sample 1.900x rescaling still posts pooled ΔMAE ≥ 0 or pooled ΔRMSE > 0, then OT-lift recalibration is mathematically proved incapable of rescuing MOD-68, and Priority (a) is permanently barred.

3. Disposition Across Both Q2 Branches

Under Q2 Branch (b) (Governing): Priority (a) is CONDITIONALLY BARRED — admissible if and only if (1) reg_only_delta_mae_same_target <= -0.02, (2) reg_only_delta_rmse_same_target <= 0, and (3) the 1.900x oracle OT-rescaling ceiling check achieves headline pooled ΔMAE < 0 and ΔRMSE ≤ 0. Failing any of the three bars Priority (a) permanently.

Under Q2 Branch (a) (Hypothetical / Non-Governing): Priority (a) would be UNCONDITIONALLY BARRED immediately, because Borrow 3 would already be closed on the headline failure regardless of the confirmed 2.80% vs. 5.32% OT diagnostic.

Q4 — RES-55 Null Publication and One-Page Pilot Template

Ruling: CONFIRM immediate verbatim null publication in the RES-55 table and commit the RES-55 one-page pilot template against MOD-68 v1 now. Do NOT build a production CI settings lock test for rejected MOD-68 constants; bind the lock-test pattern to the first kept MOD change.

1. RES-55 Rollout Boundary

One-page template: UNBLOCKED NOW. Publishing a cleanly executed, preregistered null through the one-page template validates RES-55's anti-file-drawer discipline directly.

Mixed-target diagnostic hygiene: Do not publish the artifact's -0.3846 / -0.5423 numbers as a valid paired regulation read. Populate the template's regulation-core line with Q2's corrected same-target decomposition (and if raw artifact provenance is kept for audit traceability, tag -0.3846 / -0.5423 explicitly as MIXED_TARGET_INVALID_FOR_COMPARISON).

Settings lock test: Do not lock MOD-68 v1's rejected constants (120d half-life, 20-game prior weight) into ENGINE-01 CI. Record in RES-55 that the lock-test CI pattern awaits the next kept MOD change, while MOD-68 contributes the pre-flight assertion suite pattern (8/8 checks + SHA-256 vintage stamp) as a permanent RES-55 runner standard.

2. Exact Contents of the RES-55 One-Page Pilot Template (MOD-68 v1)

Keep the artifact strictly to one page across five compact blocks:

1. Identity & Preregistration Lock: Lane (MOD-68, Borrow 3 of bayesratings-comb), variant (v1, variants_tried = 1), comparator (ENGINE-01 T1 total_mean, banked MOD-39 frame, zero refit), preregistration vintage (Dec 24, 2026, zero drift), frozen constants (half_life = 120d, prior_weight = 20 games, fixed ridge, Tuesday refit), ruling refs (Part 1 + Part 2), and final verdict (FAIL — NOT ADOPTED; T1 STANDS).

2. Execution, Sample & Seal Attestation: Job mod68-pace-totals-test-run2 (Dec 31, 2026, exit 0, 91.85s), inputs.resolved.json SHA-256 vintage stamps, pre-flight suite 8/8 PASS, vault zero-touch (1,229 masked, train_and_eval, 0 vault games in eval or state history), ot_tie_failures = 0, graded n = 3,686 / 3,688 (2 cold-start opening games unpredicted; all exclusion buckets 0), and explicit disclosure that 2025-26 contributes n = 1 (effectively three seasons graded: 2022-23..2024-25).

3. Verbatim Paired Results Table: Pooled + per-season (2022-23, 2023-24, 2024-25, plus 2025-26 n = 1 footnote) arm MAE/RMSE, paired ΔMAE and ΔRMSE with 95% day-clustered bootstrap CIs (B = 2,000, seed = 20261224), and explicit Leg 1 / Leg 2 FAIL flags.

4. Diagnostic Decomposition: Signed mean bias (-0.9446 vs. -0.3332), predicted vs. realized P(OT) (0.0280 vs. 0.0532), MSE bias²-vs-variance split (11.0% bias² / 89.0% variance), and Q2's corrected same-target regulation-only decomposition (+ Q3 oracle OT-rescaling ceiling read).

5. Pilot Process & Guardrail Lessons (3–4 compact bullets — YES, both operational items belong here, concisely separated from the statistical verdict):

Pre-flight assertion suite (the two pre-flight defects caught before run2): YES — include (1–2 lines referencing the two pre-flight defects caught by the 8/8 suite before grading, without bloating into a full bug post-mortem). This is direct proof that mandatory pre-flight assertions prevent silent grading corruption before compute spend and belong in every future RES-55 runner.

First-window desktop transfer-plumbing failures: YES — include briefly (1 line noting the Dec 24 gcloud/transfer-plumbing failure and Dec 27 egress pause vs. the clean 91.85s run2 execution, pointing to ops logs for detailed plumbing runbooks).

Same-target diagnostic assertion (new RES-55 standing rule): Add an explicit lesson from the emitted -0.3846 mixed-target bug — every paired diagnostic delta in future RES-55 runners must programmatically assert identical target column y on both arms (assert target_variant == target_comparator).

Per-season n & vault-thinning disclosure: Note upfront that 2025-26 carried n = 1 in the banked frame and that train_and_eval vault masking (1,229 games) conservatively thinned variant state history relative to pre-banked T1 while preserving blind-seal hygiene.

Buildable next step: Commit the RES-55 null table row and one-page pilot template artifact in the same PR as reg_only_decomposition.json.

Settling measurement: RES-55 table contains the verbatim MOD-68 v1 null row with corrected same-target regulation diagnostics, one-page template passes single-page review, and zero rejected MOD-68 constants enter ENGINE-01 CI locks.

Q5 — Cross-Lane & ENGINE-01 Obligations From the Landed Numbers

Ruling: The landed numbers obligate ZERO production changes, refits, or recentering patches on ENGINE-01 T1. They DO obligate four lightweight documentation/diagnostic records across ENGINE-01, MOD-39, and RES-55.

1. ENGINE-01 T1 signed bias (-0.3332 pts) — NO patch obligated; log passive per-season health read:

-0.3332 pts sits comfortably inside the Part 2 ±0.50 pt integrity band (|-0.3332| < 0.50, less than 0.15% of an average NBA total). Do not patch or recenter T1 off this run.

Zero-cost monitoring check (already on disk): Because MOD-68's deficit shrank noticeably in 2024-25 (+0.0408 MAE / +0.0629 RMSE) vs. 2022-23 (+0.1469 / +0.2582) and 2023-24 (+0.1786 / +0.2457), emit T1's standalone per-season MAE, RMSE, and signed bias (2022-23, 2023-24, 2024-25) from the saved n = 3,686 rows. This cleanly distinguishes whether 2024-25 narrowed because MOD-68 warmed up or because T1's own error/bias drifted in 2024-25 (passive watch item only; MOD-68 still lost 2024-25 on both point estimates).

2. Variant bias (-0.9446) and two failed season RMSE legs (+0.2582, +0.2457) — ZERO consequence for ENGINE-01:

Both failures are strictly internal to the rejected MOD-68 construction (89% error-variance inferiority + 11% OT-lift under-prediction) and impose zero debt or remediation on ENGINE-01.

3. Standing cross-lane architectural warning on NBA Gaussian OT tie mass (0.0280 vs. 0.0532):

Obligatory record: Log on ENGINE-01 / MOD-39 shared NBA totals design notes that continuous Gaussian tie mass evaluated on T1's own margin_mean and reg_margin_sigma systematically under-predicts NBA regular-season overtime frequency by 47.4% (2.80% predicted vs. 5.32% realized across n = 3,686 games). Any future NBA totals, OT-mixture, or OT-sensitive derivative construction must use a training-window empirically calibrated P(OT | margin_mean, sigma) model — never raw continuity-corrected Normal density at margin 0.

4. Banked MOD-39 frame documentation (2025-26 n = 1 and train_and_eval vault thinning):

Obligatory record: Document on the shared MOD-39 grading frame manifest that the vault-excluded archive currently grades three active seasons (2022-23..2024-25, n = 3,685) plus n = 1 in 2025-26 — not four full seasons — so no future lane misstates season count or gates on a 1-game 2025-26 slice.

Also note factually (without ever weakening the seal) that train_and_eval masking of 1,229 interleaved vault games (~25% of total archive games) slightly thins state-space history for newly fit variants relative to pre-banked full-history T1; future lanes comparing state models against pre-banked incumbents should keep this conservative bias in mind while keeping MOD-39's vault permanently untouched.

Buildable next step: Append T1's standalone per-season MAE/RMSE/bias summary to reg_only_decomposition.json and log the Gaussian OT tie-mass warning (0.0280 vs. 0.0532) and 2025-26 n = 1 frame note in the ENGINE-01 / MOD-39 shared totals notes.

Settling measurement: Zero code changes touch ENGINE-01 serving; T1 per-season health numbers are logged from saved rows; the Gaussian OT warning and 2025-26 n = 1 frame note are recorded on disk; MOD-39's vault stays sealed.

Item-by-Item Dispositions Summary

Item | Subject | Disposition | Governing Conditions & Notes
(i) | MOD-68 v1 adoption as ENGINE-01 market-free total_mean path | NOT ADOPTED (FINAL) | Failed Leg 1 (+0.1211 [+0.0590, +0.1842]), Leg 2 (2022-23 +0.2582, 2023-24 +0.2457), pooled RMSE (+0.1882), signed bias (-0.9446 vs. -0.3332), and season MAE (2/3 seasons). ENGINE-01 T1 stands unchanged. Downstream adoption checks are moot.
(ii) | Q3 kill screen & Borrow 3 closure | BRANCH (b) — PENDING ZERO-REFIT SAVED-ROW DECOMPOSITION | Emitted reg_only_delta_mae = -0.3846 is invalid (mixed targets). Compute same-target decomposition vs. causally de-lifted T1 on actual_reg_total (n = 3,686, B = 2,000, seed = 20261224) + early/mature split from saved rows. Self-executing closure (CLOSED — BORROW 3 REJECTED) if kill screen fires; no third consult required.
(iii) | Priority-(a) OT-lift calibration follow-up variant | CONDITIONALLY BARRED | Core-win precondition binds strictly. Barred unless same-target reg_only_delta_mae <= -0.02 AND reg_only_delta_rmse <= 0 AND zero-refit 1.900x oracle OT rescaling achieves headline pooled ΔMAE < 0 and ΔRMSE ≤ 0. Expected to remain barred given 89.0% variance share of ΔMSE.
(iv) | RES-55 null publication & one-page pilot template | PUBLISH NOW (TEMPLATE UNBLOCKED; CI LOCK DEFERRED) | Publish v1 null verbatim in RES-55 table with corrected same-target regulation read (flag raw -0.3846 as mixed-target invalid). Commit one-page pilot template including pre-flight defect catch, first-window plumbing lesson, same-target assertion rule, and 2025-26 n = 1 note. Do not lock rejected MOD-68 constants in ENGINE-01 CI.
(v) | ENGINE-01 & cross-lane obligations | NO ENGINE-01 PATCH; LOG 3 CROSS-LANE NOTES | T1 bias (-0.3332) is inside ±0.50 pts; emit T1 standalone per-season stats from saved rows as passive watch only. Log empirically confirmed Gaussian OT tie-mass under-prediction (0.0280 vs. 0.0532, -47.4%) and banked MOD-39 frame 2025-26 n = 1 disclosure. MOD-39 vault stays permanently sealed.

Ruling File Path and Exact Registry Sync Wording

Save this Part 2 ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod68-part2-disposition.md under the standing RUL-YYYYMMDD-<slug>.md convention so the checker credits both parts cleanly.

When syncing the MOD-68 registry row:

1. Cite both rulings on the MOD-68 row:

~/workspace/beezy/argon-rulings/RUL-20261231-mod68-design-review.md (Part 1: pre-grade design sign-off & frozen bar)

~/workspace/beezy/argon-rulings/RUL-20261231-mod68-part2-disposition.md (Part 2: adoption disposition & kill-screen governance)

2. Exact immediate row status wording (set now, prior to running the saved-row decomposition script):
V1 FAILED / NOT ADOPTED — ENGINE-01 T1 STANDS; NULL PUBLISHED (RES-55 PILOT); BORROW 3 CLOSURE PENDING ZERO-REFIT SAME-TARGET REG-ONLY DECOMPOSITION ON SAVED ROWS (variants_tried = 1; MOD-39 VAULT SEALED / ZERO-TOUCH VERIFIED)

3. Exact automatic terminal row status wording (apply automatically with no additional consult as soon as reg_only_decomposition.json trips the Q2/Q3 kill screen):
CLOSED (BORROW 3 REJECTED) — V1 NOT ADOPTED, ENGINE-01 T1 STANDS; NULL PUBLISHED (RES-55 PILOT); SAME-TARGET REG-ONLY CORE FAILED KILL SCREEN (variants_tried = 1; ZERO FOLLOW-UP; MOD-39 VAULT SEALED)

4. Log directly on the MOD-68 row:

Landed run attestation (mod68-pace-totals-test-run2, Dec 31, 2026, n = 3,686, 8/8 pre-flight PASS, ot_tie_failures = 0, 1,229 vault games zero-touch masked under train_and_eval, 2025-26 n = 1).

Verbatim headline null (pooled ΔMAE +0.1211 [+0.0590, +0.1842], pooled ΔRMSE +0.1882 [+0.1241, +0.2501], 2022-23 ΔRMSE +0.2582, 2023-24 ΔRMSE +0.2457, 2024-25 ΔRMSE +0.0629, bias -0.9446 vs -0.3332, P(OT) 0.0280 vs 0.0532, MSE split 89.0% variance / 11.0% bias²).

RES-55 null table entry + one-page pilot template path (noting emitted -0.3846 superseded by same-target reg_only_decomposition.json, and production CI lock test deferred to first kept MOD change).

Cross-lane notes logged: Gaussian tie-mass OT under-prediction (0.0280 vs. 0.0532) and banked MOD-39 frame 2025-26 n = 1.

Settling measurement: The checker confirms both RUL-20261231-mod68-design-review.md and RUL-20261231-mod68-part2-disposition.md exist on disk and are cited on MOD-68; the RES-55 table and one-page pilot template are committed with the verbatim null and corrected same-target decomposition; zero desktop jobs are submitted; ENGINE-01 T1 remains untouched in serving; and MOD-39's vault remains permanently sealed.
