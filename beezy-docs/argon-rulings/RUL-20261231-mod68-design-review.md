# Neon ruling: MOD-68 design review, Part 1 pre-grade (framework backfill)
# Consult run Dec 31, 2026, 7:53-7:58 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode read "Neon High".
# Conversation: https://gemini.google.com/app/6eabcb0ee0fca81b
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod68.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-68 (nba-pace-efficiency-totals, Part 1: Pre-Grade Design Review)

The Dec 24, 2026 MOD-68 preregistration, frozen two-leg bar, sealed-vault exclusion, and bayesratings-comb verdict STAND AS FINAL for the pilot grade under a two-part review structure: this ruling closes Part 1 (design sign-off), while Part 2 (adoption disposition) is strictly blocked on the single missing input — the landed MOD-68 grade.

1. No grade exists and none is inferred: Desktop job mod68-pace-totals-test failed Dec 24, 2026 at the gcloud call, the desktop pipeline has been paused at Luc's direction since Dec 27, 2026, and the lane directory contains PREREG.md, code/mod68_bootstrap.py, and manifest.json only. Row status remains building; nothing has been fit, graded, kept, or adopted. Execution remains strictly Luc's scheduling call.

2. Design stands as preregistered, with four zero-change pre-run code assertions: Sharing ENGINE-01 T1's margin_mean and regulation margin sigma in the OT lift is the right causal isolation under RES-55 (Borrow 2). No amendment to PREREG.md is ordered, but before the job executes, code verification must assert (a) regulation-only possession normalization in pace and PPP states (no OT-inflated possessions mixed with regulation points), (b) causal reg_margin_sigma provenance, (c) explicit 2022–23 Week-1 cold-start seeding, and (d) zero-touch masking of outputs/vault_game_ids.json from both training and evaluation.

3. Frozen bar stands for the hillclimb proposal, with an OT-skew guard for Part 2: Pooled ΔMAE 95% CI entirely < 0 AND no single season's ΔRMSE 95% CI entirely > 0 (day-clustered bootstrap, B = 2,000, seed 20261224, n ≈ 3,700) is properly calibrated to earn a hillclimb step proposal — not adoption. Because overtime right-skews final totals (mean > median), Part 2 must inspect pooled ΔRMSE, signed mean bias, and predicted vs. realized OT rate so an under-priced OT lift cannot win on MAE alone via a median shift.

4. Clear separation of adoption vs. market claims: Clearing the bar on a default incumbent (ENGINE-01 T1) proves only a market-free construction gain. Adopting MOD-68 as the ENGINE-01 market-free totals mean path requires the landed grade, non-harmful pooled ΔRMSE and mean bias, a passive market-witness non-regression check (witness-only, zero market inputs), RES-55's settings lock test + one-page template, and a bounded untouched forward/shadow parity check — never MOD-39's vault. Any betting, staking, or blend-weight claim (c > 0) remains outside this lane.

5. Bounded post-failure rule: If v1 fails, publish the null in the RES-55 table immediately. Reopening is permitted only if the diagnostic decomposition isolates a specific mechanism (regulation-only core wins but OT lift fails, or vice versa), then at most 2 follow-up variants (variants_tried <= 3 total), one at a time, preregistered, and published either way.

(Provenance note: unlabeled figures trace directly to the MOD-68 consult pack; the source author's −0.070 [−0.132, −0.007] is cited solely as the source repo's own published calibration benchmark and is not a MOD-68 result; [Neon estimate — basis: ...] marks every figure Neon added from its own reasoning, per standing discipline.)

Q1 — Design Soundness

Ruling: The Dec 24, 2026 design STANDS AS PREREGISTERED for the pilot grade. Do NOT amend PREREG.md before the run, provided four pre-run code-verification assertions and one non-gating diagnostic decomposition are delivered with the grade.

1. Structural Merit and Frozen Constants

Why the construction is sound: Decomposing regulation scoring into poss × (PPP_home + PPP_away) captures the multiplicative pace-by-efficiency interaction that additive team-point models miss, while P(OT) × E[Δ_OT] restores the spread-contingent OT skew (coin-flip games carry roughly 2–3× the overtime rate of double-digit spreads [Neon estimate — basis: Normal tie density at σ ≈ 12.5–13.0 pts]). The frozen 120-day half-life and 20-game prior weight are both defensible first-shot Empirical Bayes priors for an ~82-game / ~175-day NBA regular season, and freezing them before any fitting is exactly what RES-55 requires — sensitivity on either is a new variant, not a tuning pass. The AGPL-3.0 boundary is respected: reimplementing from the published design only, with zero copied code and no owner contact, is the correct reading of the comb's reimplementation-only instruction.

2. Sharing Comparator Margin Inputs in the OT Lift

Confirm RIGHT ISOLATION: Sharing T1 margin_mean and the comparator's regulation margin sigma in P(OT) is the exact right choice under RES-55's one-variant-at-a-time discipline. The question is whether the pace×efficiency regulation construction plus the tie-mass lift mechanism beats T1's single-Normal OT-inclusive mean — not whether a different margin model would. Does it materially understate upside? No. For a regulation margin sigma around σ_reg ≈ 12.5–13.5 pts, the tie density f(0; μ_m, σ_reg) is flat near μ_m = 0 and moves slowly in μ_m: a ±1.0-point margin difference shifts P(OT) by less than ~0.1–0.2 percentage points, which times a ~20-point OT increment alters the predicted total by < ~0.04 pts [Neon estimate — basis: Normal density at μ_m = 0, σ ≈ 13]. Giving the variant a different margin model would barely move totals accuracy while destroying causal attribution. The shared-margin design is therefore a feature, not a concession.

3. Two Mathematical Mechanics to Audit Pre-Run (Without Rewriting PREREG.md)

Regulation-possession denominator parity (pre-run bug guard): PREREG.md specifies regulation scores reconstructed at start_period >= 5 and team pace from team_game poss, "scaled to a regulation game." Verify in code that historical OT games entering team pace and off/def efficiency use regulation-only possessions (counting only possessions with start_period < 5 or per-48-minute normalized possessions) paired with regulation points. Mixing regulation points (numerator) with OT-inclusive possessions (denominator) would simultaneously inflate pace states and depress PPP states by ~10–20% after every OT game in a team's history [Neon estimate — basis: OT adds ~5 possessions per team per OT game, ~10–20% of a 48-minute game], silently biasing every subsequent forecast.

Gaussian tie-mass under-prediction of real NBA OT rates (non-gating diagnostic): Under a continuous Normal margin distribution N(μ_m, σ_reg) with σ_reg ≈ 12.5–13.0, the continuity-corrected tie probability Φ((0.5 − μ_m)/σ_reg) − Φ((−0.5 − μ_m)/σ_reg) averages only ~2.8–3.0% across NBA spreads (peaking near ~3.2% at μ_m = 0), whereas realized NBA regular-season OT rates run ~5.5–6.0% because endgame fouling and last-shot strategy cluster scores at the tie [Neon estimate — basis: standard Normal density at z = 0 divided by σ ≈ 12.5 vs. historical NBA OT frequency]. If PREREG.md uses uncalibrated Gaussian tie mass, lift = P(OT) × mean_OT_inc can systematically under-predict final totals by ~0.5–0.6 points — more than 7× the source author's published −0.070 ΔMAE! Do NOT change the preregistered formula before the pilot run; instead, require the grade output to report mean predicted P(OT) vs. realized OT rate, regulation-only paired ΔMAE/ΔRMSE, and signed mean bias so this mechanism is directly observable in Part 2.

Buildable next step: Run a read-only code audit on code/mod68_bootstrap.py and the feature builder confirming regulation-only possession denominators and exact P(OT) formula, and ensure the post-run report script emits the non-gating regulation-only and OT-rate diagnostics alongside the preregistered headline table.

Settling measurement: Pre-run audit log confirms 0 regulation-score / OT-possession denominator mismatches, and the landed grade reports reg_only_delta_mae, reg_only_delta_rmse, mean_bias_variant, mean_bias_comparator, mean_pred_p_ot, and realized_ot_rate alongside the preregistered headline table.

Q2 — The Preregistered Bar

Ruling: The frozen two-leg bar (pooled ΔMAE 95% CI entirely < 0 AND no single season's ΔRMSE 95% CI entirely > 0, day-clustered bootstrap B = 2,000, seed 20261224) STANDS AS FINAL as the gate for earning a hillclimb step proposal. Do NOT add a third gating leg pre-run. Add pooled ΔRMSE, signed bias, and season-level ΔMAE checks as mandatory non-gating diagnostics in Part 2.

1. Calibration of Power and Stringency

Neither too weak nor too strong for a hillclimb proposal: In NBA totals, paired error differences between two reasonable constructions have a per-game SD of ≈ 1.8–2.3 points (consistent with the source author's published ±0.062 95% half-width). At n ≈ 3,700 net of the vault exclusion, the day-clustered 95% CI half-width on pooled ΔMAE will land near ±0.065 to ±0.080 points [Neon estimate — basis: 4500/3700 scaling of the source benchmark's half-width with mild game-day clustering inflation]. Clearing hi_95 < 0 therefore requires a genuine, consistent ~0.07+ point MAE gain (p < 0.05 two-sided, day-clustered) — strict enough to filter noise on a zero-extra-feature structural refactor, yet attainable: the source author's own construction cleared it at −0.070 [−0.132, −0.007]. The bar is calibrated, not lucky: it sits exactly at the scale of the effect this construction plausibly produces.

Bootstrap specification: B = 2,000 day-clustered resamples with fixed seed 20261224 is sound. Verify in unit tests that code/mod68_bootstrap.py resamples paired game-days identically across both arms and computes ΔRMSE_b = √(SĒ_var,b) − √(SĒ_comp,b) inside each bootstrap draw (never taking the square root of mean paired SE differences).

2. Shape of the Season-Level Harm Guard (and the MAE-vs-RMSE Skew Loophole)

Why "no season entirely above zero on ΔRMSE" is the right harm guard: RMSE quadratically penalizes tail failures (OT blow-ups, extreme-pace outliers, early-season cold starts) that MAE forgives, so a season-level ΔRMSE CI entirely > 0 is the correct signal that the variant is actively harmful in that regime even if it wins on average. At n ≈ 925 games per season, per-season ΔRMSE CIs are roughly 2× wider than pooled, giving a genuinely equal-or-better construction a very low false-harm rate — the leg binds only on real damage, not noise. The bar is therefore not "so strong that a genuinely better construction fails on one season's RMSE."

Why season-level ΔMAE and pooled ΔRMSE still matter in Part 2 (without mutating the frozen bar):

Right-skew median loophole: Because overtime adds ~20 points on ~5.8% of games, NBA final totals are right-skewed (E[Y] > Median(Y) by ~0.5–1.0 points). Since MAE is minimized by the conditional median while RMSE (and ENGINE-01's total_mean) targets the conditional mean, a variant that under-predicts OT lift (see Q1 §3) can mechanically lower MAE by shifting predictions toward the median while worsening mean calibration — winning the frozen bar on a statistical artifact. Part 2 must therefore check pooled ΔRMSE ≤ 0 and signed mean bias before any adoption step.

Era-drift loophole: A variant that wins heavily in 2022–23 and significantly loses on MAE in 2025–26 (the most recent officiating/pace regime) while straddling zero on 2025–26 RMSE would clear the frozen proposal bar despite moving the wrong way in the current era.

Resolution: Keep the frozen bar untouched so MOD-68 executes cleanly as RES-55's pilot, and enforce two Part 2 adoption checks on the landed grade: (1) pooled ΔRMSE ≤ 0 (point estimate non-harmful; lo_95 never > 0) with overall mean bias within ±0.5 pts [Neon estimate — basis: protects downstream totals pricing and prop environment consumers from mean-shift artifacts], and (2) no season-level ΔMAE 95% CI entirely > 0 (especially 2025–26) as a mandatory regime-instability hold in Part 2.

Q3 — What a Pass Means, Adoption Requirements, and Post-Failure Path

1. What a Pass Proves — and Does Not Prove

What clearing the bar shows: Strictly that on the four archive seasons (2022–23..2025–26, regular season, n ≈ 3,700 net of MOD-39's vault), the preregistered regulation pace×efficiency + tie-mass OT lift beats ENGINE-01 T1's default single-Normal OT-inclusive mean on paired MAE without season-level RMSE harm, holding margin inputs fixed and with zero market in either arm. Under RES-55, this earns a hillclimb step proposal and unblocks RES-55's one-page template and lock-test rollout.

What clearing the bar does NOT show:
- Zero evidence of market edge, closing-line value, or positive blend weight (c > 0) against de-vigged NBA closing totals (T1 stands by default after MOD-39's Dec 4 revert, not by market victory).
- Zero evidence of variance/sigma or tail calibration (MOD-68 tests total_mean only, not the full regulation+OT mixture distribution).
- Zero confirmation of live-pipeline or 2026–27 forward transfer.

2. What Adoption Requires Beyond the Paired Grade and Settings Lock

Separate internal mean-path adoption from market/staking claims:

To adopt MOD-68 as ENGINE-01's market-free total_mean path of record (replacing T1's single-Normal mean):
- Landed pilot grade clearing the frozen bar under untouched PREREG.md (with zero preregistration drift).
- Part 2 skewness/regime integrity checks: Pooled ΔRMSE ≤ 0, overall signed bias no worse than T1 and within ±0.5 pts [Neon estimate — basis: guards against OT under-prediction / median-shift artifact], and no 2025–26 season-level ΔMAE CI entirely > 0.
- Passive market-witness non-regression read (NOT a market-beat bar): Score the exact same saved n ≈ 3,700 predictions of both arms against banked closing totals (zero market inputs in either arm, zero refit). Require the variant not to regress vs. T1 on market-relative MAE/RMSE — a guardrail, not a claim of edge. Any positive edge claim requires a separate preregistered market study.
- RES-55 governance artifacts: One-page grade template artifact committed and settings lock test passing in CI, with the exact frozen constants (120-day half-life, 20-game prior weight) locked.
- Untouched forward parity check (preserving MOD-39's vault seal): Do NOT unseal MOD-39's vault to adopt a mean refactor. Instead, verify live/forward wiring and zero-tuning parity on untouched 2026–27 regular-season games (either already-banked 2026–27 games after 2025–26 or a bounded shadow window of ≥ 14 game days / ≥ 100 NBA games [Neon estimate — basis: sufficient to catch live possession-feed schema drift, season-boundary seeding errors, and cold-start failures without spending a full season]), requiring |bias| ≤ 1.5 pts, and non-degraded paired MAE/RMSE point estimates vs. T1.

Any betting, staking, or blend-weight (c > 0) claim: Explicitly unauthorized by this lane. Requires a separate preregistered market-witness and full RES-55 hillclimb review.

3. If v1 Fails: Closure vs. Bounded Follow-Up Under RES-55

Immediate mandatory action: Publish the null result in the RES-55 table verbatim.
Diagnostic kill screen (closes Borrow 3 immediately): If the regulation-only core (pred_reg vs. actual_reg) loses to or ties T1 (reg_only_delta_mae > −0.02 pts [Neon estimate — basis: below ~30% of the source benchmark, indicating the pace×efficiency core itself does not transfer to our bank]), Borrow 3 is closed — no follow-up variant is admissible on this archive, because the core mechanism has failed, not a parameter.
Admissible follow-up (only if diagnostics isolate a clear mechanism):
- Permitted one variant at a time, freshly preregistered under RES-55, evaluated on the exact same vault-excluded archive, and published in the same table whether pass or fail.
- Hard cap: at most 2 follow-up variants (variants_tried <= 3 total including v1 [Neon estimate — basis: prevents archive overfitting and directly mitigates the bayesratings-comb caveat about mild selection on the evaluation]).
- Priority order dictated by diagnostics: (a) if predicted P(OT) materially under-predicts realized OT rate (~3% vs. ~5.8%) while regulation-only beats T1, test a transparent OT-lift calibration (e.g. empirical OT-rate scaling, preregistered as a new variant); (b) if regulation-only wins in later seasons but loses in 2022–23 cold-start weeks, test a single half-life change (120 → 90 days) or a single prior-weight change (20 → 10 games) — never both at once.
Any follow-up variant that clears the bar on the now-partially-spent archive must log variants_tried on the registry row and require a stronger untouched 2026–27 confirmation sample (≥ 250 games [Neon estimate — basis: offsets selection bias from >1 look at the 4-season archive]) before Part 2 adoption.

Q4 — Sealed-Vault Exclusion, Eval Shape, and Leakage Audit

Ruling: Confirm outputs/vault_game_ids.json as the complete exclusion list (seal stands permanently regardless of outcome) and confirm the weekly-refit Tuesday-anchor walk-forward with training strictly before forecast_day (date < forecast_day) as the right evaluation shape — subject to five mandatory pre-run leakage and integrity assertions.

1. Sealed-Vault Exclusion Boundary (Critical Seal-Integrity Check)

Confirm list and permanence: Excluding MOD-39's outputs/vault_game_ids.json across 2022–23..2025–26 (net n ≈ 3,700) is correct, and the seal stands untouched regardless of whether MOD-68 passes or fails.
Mandatory distinction — training vs. evaluation masking: Because the vault spans all four seasons, an evaluation-only exclusion is insufficient — vault games interleaved chronologically with training weeks would leak their regulation scores into decayed team states and ridge fits for later forecast days. The exclusion must be train_and_eval (vault_mask_scope = "train_and_eval"), unless an assertion proves the vault is strictly a post-evaluation chronological block (min(vault_date) > max(eval_date)). Reading vault-game regulation scores or OT increments into earlier ridge fits or decayed team states is a seal breach even if those games are never scored — the preregistration's "EXCLUDING" must be read as zero-touch, and the grade manifest must log the assertion. No MOD-68 outcome justifies touching MOD-39's seal 100% zero-touch.

2. Walk-Forward Shape and Five Concrete Leakage Paths to Close Pre-Run

The weekly-refit Tuesday-anchor walk-forward with training strictly before forecast_day matches RES-55 cleanly. Before execution, close these five concrete leakage/defect paths via programmatic assertion (not manual review):
- ET schedule-date boundary (date < forecast_day): Late West Coast games finish after 00:00 UTC. Assert that all walk-forward split comparisons (< tuesday_anchor for weekly ridge/OT-lift refits; < forecast_day for team state updates) operate on canonical NBA ET schedule dates, never UTC timestamps, so night-t outcomes never bleed into day-t features or misalign to t+1.
- Forecast-game OT-status blindness & regulation-only denominators: Assert that forecast-game feature construction reads zero columns from the target game's possessions rows (no OT flag, no start_period >= 5 rows, no realized game minutes). Assert that historical training games (date < forecast_day) pair reg_pts (score at first start_period >= 5 possession for OT games, final score for non-OT games) with regulation-only possessions (start_period < 5 or exact 48-minute scaling), and assert max(|actual_reg_total − actual_final_total|) == 0 across all non-OT games.
- Pre-possession vs. post-possession score alignment in the fail-closed OT check: The fail-closed rule (abort if an OT game does not reconstruct a tied regulation margin) is sound and must stay fail-closed. Verify the "score at first start_period >= 5" is the pre-possession score (handling technical free throws / period-5 jump-ball rows cleanly) and assert ot_tie_failures == 0 in the grade manifest.
- Causal reg_margin_sigma provenance: Verify that the comparator's regulation margin sigma shared in P(OT) is either causally banked per game in the MOD-39 grading frame or computed strictly on the training window (< tuesday_anchor), not a full-4-season in-sample empirical SD across 2022–23..2025–26.
- Cold-start seeding (2022–23 Week 1) and comparator 1:1 parity: Verify how the first Tuesday refit of 2022–23 is seeded (causal 2021–22 prior-season possessions bank vs. explicit minimum-games prior fallback, with zero within-season lookahead), and assert exact game_id parity against the banked MOD-39 grading frame (total_mean, zero refit, zero silent row drops).

Buildable next step: Add a pre-flight assertion suite to code/mod68_bootstrap.py (or the lane's runner entrypoint) enforcing vault zero-touch (train_ids ∩ vault_ids == ∅ and eval_ids ∩ vault_ids == ∅), ET date causality (max(train_date) < forecast_day), regulation-possession parity, non-OT score identity (actual_reg == actual_final), causal reg_margin_sigma, and 1:1 comparator key parity.

Settling measurement: Pre-flight test suite passes 100% locally on a dry-run slice with zero assertion failures, and the landed grade manifest logs every assertion result alongside n by season.

Q5 — Dispositions, Missing-Grade Blocking Requirements, and Ruling File Path

1. Item-by-Item Dispositions

| Item | Subject | Disposition | Governing Conditions & Notes |
| (i) | Design as preregistered Dec 24, 2026 (subject to Q1) | STANDS AS FINAL | Zero edits to PREREG.md or frozen constants (120-day half-life, 20-game prior weight). Shared T1 margin inputs confirmed as right isolation. Subject to Q1/Q4 pre-run code assertions (regulation-only possession denominators, causal reg_margin_sigma, ET dates, 2022–23 cold start) and non-gating diagnostic exhibits. |
| (ii) | Preregistered bar as frozen Dec 24, 2026 (subject to Q2) | STANDS AS FINAL | Pooled ΔMAE 95% CI < 0 AND no single season's ΔRMSE 95% CI > 0 (B = 2,000, seed 20261224, day-clustered, n ≈ 3,700). Governs the hillclimb step proposal only. Pooled ΔRMSE, signed mean bias, and season-level ΔMAE apply as Part 2 adoption checks. |
| (iii) | Comb verdict (bayesratings-comb, Dec 24, 2026: borrow the idea, pass on adoption; Borrow 3 of four; Borrow 2 = RES-55) | STANDS AS FINAL | AGPL-3.0 reimplementation-only boundary, market-free scope, and mild evaluation-selection caveat all stand. The RES-55 rollout dependency (one-page template + lock test waiting on first landed pilot grade) is recorded as a real downstream cost, not as pressure to grade carelessly. |
| (iv) | Two-part review structure (design ruling now; adoption disposition only after grade) | STANDS AS FINAL | Part 1 (this ruling) settles design, bar, vault hygiene, and pre-run assertions now. Part 2 (adoption disposition) is strictly blocked on the single missing input — the landed MOD-68 grade. No adoption, hillclimb step, or performance claim issues before Part 2. |

2. Exact Requirements to Re-Open for Part 2 (Adoption Disposition)

No adoption, hillclimb step, or performance claim may issue until the desktop pipeline resumes at Luc's word and the grade lands. Part 2 requires all of the following, with zero preregistration drift in the meantime:
- Complete grade artifacts on disk: Per-game rows (game_id, date, season, actual_final_total, actual_reg_total, pred_comparator, pred_variant, pred_reg_variant, p_ot_variant, ae/se pairs for both arms).
- Grade JSON reporting n by season and pooled (confirming n ≈ 3,700 net of outputs/vault_game_ids.json), MAE and RMSE per arm by season and pooled, paired ΔMAE and ΔRMSE with 95% day-clustered bootstrap intervals (B = 2,000, seed 20261224) by season and pooled, and inputs.resolved.json vintage stamp (including SHA-256 hashes of the possessions bank, the MOD-39 grading frame, and outputs/vault_game_ids.json).
- Preregistration invariance & pre-run audit attestation: Confirmation that zero preregistration elements changed between this Part 1 ruling and execution, plus the Q1/Q4 pre-flight assertion log (vault zero-touch, ET causality, regulation-possession parity, causal reg_margin_sigma, cold-start seeding, comparator parity).
- Non-gating diagnostic exhibits: Regulation-only paired ΔMAE/ΔRMSE, signed mean bias (overall and regulation/OT split), mean predicted P(OT) vs. realized OT rate, ot_tie_failures == 0, and vault zero-touch assertion log.
- Adoption packet (only if the frozen bar clears): Passive market-witness non-regression read vs. T1 on the same saved predictions, RES-55 one-page template artifact + settings lock test, and the untouched 2026–27 / bounded forward shadow verification plan. (If the bar fails, publish the null in the RES-55 table and consult Neon again only if diagnostics trigger a Q3 follow-up variant.)

3. Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod68-design-review.md under the standing RUL-YYYYMMDD-<slug>.md convention so the checker credits it directly.
When syncing the MOD-68 registry row:
- Cite ~/workspace/beezy/argon-rulings/RUL-20261231-mod68-design-review.md on the MOD-68 row.
- Update row status to BUILDING — NEON PART 1 DESIGN REVIEW COMPLETE (PRE-GRADE; NO GRADE ON DISK; PART 2 ADOPTION DISPOSITION BLOCKED ON LANDED GRADE).
- Log directly on the row: (a) the four Q1/Q4 pre-run code assertions (regulation-only possession denominators, causal reg_margin_sigma, ET date causality + 2022–23 cold start), (b) the Part 2 skewness/regime diagnostics (pooled ΔRMSE, signed mean bias, predicted vs. realized OT rate, season-level ΔMAE), (c) the Part 2 adoption preconditions (passive market-witness non-regression + RES-55 lock test + untouched 2026–27/shadow parity; MOD-39 vault never unsealed), and (d) the Q3 post-failure cap (variants_tried <= 3, diagnostic-gated, nulls published).
- Settling measurement: The checker confirms ~/workspace/beezy/argon-rulings/RUL-20261231-mod68-design-review.md exists on disk and is cited by MOD-68; the row accurately records zero grade artifacts and Part 2 blocked on the landed grade; no desktop run, unpause, or resubmission has occurred under this consult; MOD-39's sealed vault remains untouched.
