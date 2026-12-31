# RES-55 one-page pilot template — MOD-68 v1 (filled against the landed pilot grade)

**1. Identity & preregistration lock.** Lane MOD-68, BayesRatings Borrow 3; variant v1 (variants_tried = 1). Comparator: ENGINE-01 T1 total_mean, banked MOD-39 grading frame, zero refit. Preregistration Dec 24, 2026, zero drift (PREREG.md SHA-256 ff808b01d1ee21145f3130f0f1d4908cc151d6a634b581a6ac687c170a046c34). Frozen constants: half_life = 120d, prior_weight = 20 games, fixed ridge, weekly Tuesday refit. Rulings: Part 1 argon-rulings/RUL-20261231-mod68-design-review.md; Part 2 argon-rulings/RUL-20261231-mod68-part2-disposition.md. **Verdict: FAIL — NOT ADOPTED; ENGINE-01 T1 STANDS; Borrow 3 CLOSED.**

**2. Execution, sample & seal attestation.** Job mod68-pace-totals-test-run2, Dec 31, 2026, DESKTOP-0J6E5EV, exit 0, 91.85s. Inputs verified on the desktop before compute (existence, size, SHA-256 vs the VM-canonical manifest); inputs.resolved.json SHA-256 vintage stamps on file. Pre-flight assertion suite 8/8 PASS. Vault zero-touch: 1,229 MOD-39 vault games masked, scope train_and_eval; 0 vault games in the eval frame or state history. ot_tie_failures = 0. Graded n = 3,686 of 3,688 eligible (2 cold-start opening games received no variant prediction; every exclusion bucket 0). Disclosure: 2025-26 contributes n = 1; the frame effectively grades three seasons (2022-23..2024-25).

**3. Verbatim paired results** (day-clustered bootstrap, B = 2,000, seed 20261224; Δ = variant − T1).

| Slice | n | MAE T1 / var | RMSE T1 / var | ΔMAE [95% CI] | ΔRMSE [95% CI] |
|---|---|---|---|---|---|
| Pooled | 3,686 | 14.9470 / 15.0682 | 18.8178 / 19.0060 | +0.1211 [+0.0590, +0.1842] | +0.1882 [+0.1241, +0.2501] |
| 2022-23 | 1,226 | 14.7447 / 14.8917 | 18.9049 / 19.1630 | +0.1469 [+0.0258, +0.2615] | +0.2582 [+0.1451, +0.3630] |
| 2023-24 | 1,229 | 15.0755 / 15.2540 | 18.8128 / 19.0585 | +0.1786 [+0.0721, +0.2882] | +0.2457 [+0.1411, +0.3545] |
| 2024-25 | 1,230 | 15.0123 / 15.0531 | 18.7298 / 18.7927 | +0.0408 [−0.0567, +0.1430] | +0.0629 [−0.0382, +0.1622] |
| 2025-26 | 1 | 24.8495 / 21.5715 | 24.8495 / 21.5715 | −3.2779 (degenerate, no weight) | −3.2779 (degenerate, no weight) |

Leg 1 (pooled ΔMAE CI entirely < 0): **FAIL**, outright. Leg 2 (no season ΔRMSE CI entirely > 0): **FAIL** (2022-23, 2023-24).

**4. Diagnostic decomposition.** Signed bias −0.9446 (variant) vs −0.3332 (T1). P(OT) predicted 0.0280 vs realized 0.0532. ΔMSE +7.1184 splits 89.0% error variance (+6.3372) / 11.0% bias-squared (+0.7812); zeroing the variant's bias entirely still leaves RMSE 18.9825 vs T1 18.8178. Corrected same-target reg-only decomposition (both arms vs actual_reg_total, T1 causally de-lifted; reg_only_decomposition.json): pooled ΔMAE +0.1088 [+0.0524, +0.1652], ΔRMSE +0.1649 [+0.1087, +0.2226]; mature (post-cold-start) ΔMAE +0.1189 [+0.0621, +0.1739]; early ΔMAE +0.0795 [−0.0748, +0.2317]. Kill screen fired (rule 1): Borrow 3 closed, zero follow-up. Oracle 1.900x OT-rescaling ceiling: headline ΔMAE +0.1102 [+0.0519, +0.1688], ΔRMSE +0.1681 — OT recalibration cannot rescue the headline; priority (a) barred. The grade artifact's raw reg-only −0.3846 / −0.5423 are tagged MIXED_TARGET_INVALID_FOR_COMPARISON.

**5. Pilot process & guardrail lessons.**
- The pre-flight assertion suite caught two real defects before grading (vault games unmasked in the variant's state history; the bootstrap taking its RMSE interval from a mean squared-error difference instead of ΔRMSE inside each draw). The suite pattern (8/8 assertions + SHA-256 vintage stamp) is adopted as a permanent RES-55 runner standard.
- First-window plumbing: the Dec 24, 2026 job died at the gcloud call and the first resume window failed twice on transfers; run2's wrapper-side existence + size + SHA-256 verification of every input before compute is the pattern that landed the grade (ops detail in MOD-68-GRADE-2026-12-31.md and MOD-68-GRADE-RUN2-2026-12-31.md).
- New standing rule from the mixed-target trap: every paired diagnostic delta in a RES-55 runner must programmatically assert target_variant == target_comparator (this run asserts both == "actual_reg_total" on all 3,686 rows).
- Frame disclosure: 2025-26 carries n = 1, and train_and_eval vault masking (1,229 games) conservatively thins a newly fit variant's state history relative to pre-banked T1; the seal stays intact and the bias direction is against the variant.
- CI settings lock test is deferred to the first kept MOD change; no lock test was written for MOD-68's rejected constants.
