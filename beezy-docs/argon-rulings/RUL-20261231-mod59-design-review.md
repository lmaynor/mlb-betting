# Neon ruling: MOD-59 design review (framework backfill)
# Consult run Dec 31, 2026, 7:42-7:47 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode read "Neon High".
# Conversation: https://gemini.google.com/app/f291b073f49ff6dc
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod59.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-59 (nfl-rushing-yards-thick)

The Dec 15, 2026 engaged-window re-grade (PRIMARY GATE PASSED on engaged weeks 4–18; TIER 2 PROMOTION FAILED; classification TIER 3, c = 0.00 in serving; 2025 holdout SEALED) STANDS AS FINAL as v1's standing disposition, governed jointly with the Dec 15 gate ruling under five binding rules:

1. Clean division of scope: MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (Part A, clauses 1–4) stands un-reopened as the gate-design and firewall authority; this ruling (RUL-20261231-mod59-design-review.md) records MOD-59's per-model disposition, defect sign-off, refinement sequence, and holdout-unseal bar. Both files must be cited on the MOD-59 registry row.
2. Engaged-window gate accepted as gate of record: The engaged-window gate supersedes the pooled read as this family's calibration gate (retaining the pooled read and weeks 1–3 slice as mandatory exhibits), paired with a mandatory pre-recalibration ("calibration-carried") disclosure because engaged recalibrated LL = 0.6896 sits only 0.0035 nats below a 0.6931 coin flip and slope = 1.058 ± 0.508 reflects severe Platt logit compression off raw slope = 0.132.
3. Strict refinement sequence on dispersion (disp_ratio = 1.181): Execute zero-variant Phase 0 diagnostics first—anchored by Comb Borrow 1 (synthetic randomized-PIT zero-atom scorer audit), Borrow 4 (byte-for-byte perturbation leak test), Borrow 5 (mean vs. median probability-scale level check), Borrow 3 (non-gating naive/stacked baseline ladder), and Borrows 6(b)–(c) (noise ceiling & opportunity-share check). Only if disp_ratio survives Borrow 1 as real does Borrow 6(a) (role-conditioned availability / zero-atom mixture, strictly conditional) become the construction step; Borrow 2 (separate validation season) runs only after Borrow 6(a) settles.
4. Tier 2 failure stands as complete; per-book prices block any future pass: Because Tier 2 is a conjunctive bar and MOD-59 failed the computable legs decisively (t = 1.78 < 2.0; wrong-signed ΔLL = +0.00008 vs. market and +0.00125 vs. p_calib), the Tier 2 failure is final and complete. Persisting per-book executable prices remains a hard prerequisite for any future Tier 2 pass.
5. Tightened 2025 holdout-unseal bar: The 2025 holdout (6,159 rows / 57 dates) stays strictly SEALED and never read. Unsealing now requires passing the engaged calibration gate AND the computable Tier 2 dev-signal bars on the same fixed frozen bars, plus per-book executable prices persisted if seeking Tier 2 promotion, within the variants_tried <= 5 spent-dev budget.

Nothing is served or staked on MOD-59 (c = 0.00 stands); frozen bars B1–B4 and their numeric values are untouched; no holdout unseal, new grade, refit beyond the ordered refinement sequence, branch/PR, or BestBook carriage action is authorized by this ruling.

(Provenance note: unlabeled figures trace directly to the MOD-59 consult pack; added operational thresholds are marked [Neon estimate — basis: ...] per standing discipline.)

Q1 — Scope Against the Dec 15 Ruling (MOD59-GATE-MOD60-ROUTE, Part A)

Ruling: CONFIRM the division of scope verbatim. Nothing in the engaged re-grade's outcome reopens any clause of the Dec 15 ruling.

Exact authority boundary:

MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (Part A, clauses 1–4) governs the calibration gate design, engagement rule, unengaged exhibit, Clause-4 firewall, and the MOD-59 → MOD-60 route.

This ruling governs MOD-59's per-model standing: permanent acceptance of the two defect fixes, confirmation of TIER 3 / c = 0.00, ordering of the dispersion audit and comb borrows, completion of the Tier 2 failure read, and the tightened holdout-unseal bar.

Why the engaged re-grade validates Part A rather than reopening it:

Part A solved a specific structural pathology: in the first honest OOS season under strict causality, weeks 1–3 cannot carry any recalibration and hold 94.3% of the pooled recalibrated-logit variance, pinning the pooled slope at 0.030–0.076 regardless of engaged-layer quality.

Running under Part A cleanly separated calibration hygiene (engaged weeks 4–18 PASSED: slope 1.058 ± 0.508, ECE 0.0070) from market value (Tier 2 FAILED decisively on t = 1.78, ΔLL = +0.00008, and ΔLL_pcalib = +0.00125), keeping the model at TIER 3 (c = 0.00) and the 2025 holdout sealed. Every defense in Part A fired as intended.

Relationship to future design refinements (Comb Borrow 2):

Part A governs how a model with an unengaged warmup window is gated; it does not prohibit a model-level refinement that eliminates that warmup window. Borrow 2 (a separate validation season) is therefore a refinement to be ordered by this ruling, not a freeze breach and not a reopening of Part A. If Borrow 2 succeeds, Part A remains the gate authority for any future model that still has an unengaged window; if Borrow 2 is retained as the new design, the gate reverts to the pooled read only by a fresh ruling amending Part A — it does not happen silently.

Q2 — Engaged-Window Gate as Gate of Record vs. Pooled Read

Ruling: ACCEPT the engaged-window gate as MOD-59's calibration gate of record going forward, with the pooled read retired as a gate and retained as a mandatory reported exhibit (alongside the weeks 1–3 unengaged exhibit). No replacement gate is needed.

1. Why the Pooled Failure on the Fixed Pipeline Is Structural

On the fixed pipeline, weeks 1–3 (932 rows, 17.8% of dev) carry identity recalibration (raw slope 0.030, ECE 0.1511, LL 0.8012), while weeks 4–18 (4,302 rows, 82.2% of dev) carry causal OOS Platt (slope 1.058 ± 0.508, ECE 0.0070, LL 0.6896). Because logistic recalibration slope is variance-weighted across strata, putting 94.3% of the pooled recalibrated-logit variance in the unengaged raw stratum pins the pooled slope (0.076) near the unengaged raw slope regardless of weeks 4–18 performance. Keeping the pooled read as a hard gate would therefore grade the model's warmup physics, not its engaged calibration — a category error, not a model defect. Runs 1–2's pooled failures are additionally void as gate evidence: Run 1 read raw probabilities because the recalibration layer never engaged (weeks-vs-rows counter bug), and Run 2 read an inverted layer (fit-season-seeded Platt, slope ≈ −0.047). The fixed pipeline's pooled 0.076 is the only honest pooled number, and it is structural.

2. Two Mandatory Companion Disclosures (Preventing a Calibration-Carried Mirage)

Accepting the engaged-window gate does not mean slope 1.058 ± 0.508 proves generative health. Look closely at what the numbers reveal:

Severe Platt compression & wide slope SE: Raw dev slope is 0.132 (ECE 0.1367, LL 0.7746). To bring 0.132 up to 1.058, the OOS Platt layer compresses raw logits by roughly ~7.5×, shrinking recalibrated probabilities tightly toward 0.50. That collapses logit variance on weeks 4–18, inflating the recalibrated slope standard error to ±0.508 (approximate 95% CI [0.06, 2.05] — far wider than the [0.85, 1.15] gate band).

Near-coin-flip probability entropy: Engaged recalibrated LL = 0.6896 sits only 0.00355 nats below a flat 50/50 coin flip (−ln(0.5) = 0.69315). That also explains why c_oos = 0.468 ± 0.262 has an enormous standard error (0.262) while producing +0.00008 blended ΔLL: blending near-0.50 model probabilities with near-0.50 Over/Under market lines produces almost no usable edge signal, so c cannot be estimated precisely and the model earns nothing.

Binding reporting requirement (zero edits to B1–B4 numeric bars): Every engaged-window gate artifact must also report:

Raw (pre-recalibration) engaged-window slope, ECE, and LL plus the median applied Platt slope b and recalibrated logit SD — explicitly flagging any run with raw engaged slope < 0.50 [Neon estimate — basis: separates genuine generative shape from calibration-carried compression, consistent with the ~7.5× compression observed here] as CALIBRATION-CARRIED (STRUCTURAL DISPERSION/SHAPE DEFECT OPEN).

Full-season pooled exhibit (slope, ECE, LL) and Clause-3 unengaged exhibit (weeks 1–3). When prior-OOS seeding (2024 → 2025 under Clause 1) or a validation-season design (Borrow 2) shrinks the unengaged window, the pooled exhibit is the audit trail that shows it.

Buildable next step: Lock the engaged-window gate as the sole calibration gate in preregistration.py (with pooled and weeks 1–3 reads labeled EXHIBIT_ONLY) and emit raw engaged slope, median Platt b, and recalibrated logit SD in the grade JSON.

Settling measurement: Re-emitting the existing fixed-pipeline grade artifact confirms ENGAGED_GATE = PASS, POOLED_EXHIBIT = 0.076 / 0.0274, UNENGAGED_EXHIBIT = 0.030 / 0.1511, and flags the current run CALIBRATION-CARRIED until raw engaged slope clears >= 0.50.

Q3 — Dispersion (disp_ratio 1.181) and Refinement Sequencing (Borrows 1, 4, 5, 6, and 2)

Ruling: YES — strictly order the Borrow 1 scorer audit (bundled with all zero-variant Phase 0 diagnostics) before any construction change. If disp_ratio survives Borrow 1 as real, Borrow 6(a) is the named construction step and runs FIRST; Borrow 2 comes only after Borrow 6(a) settles, because Borrow 2 is a calibration-split reshuffle, not a dispersion fix, and it costs a fit season.

Phase 0 — Mandatory Zero-Variant Diagnostics & Hygiene (0 Variants Spent; Run Before Any Refit)

Run all five read-only / synthetic checks in one pass so no dev variant is wasted on a measurement bug:

Comb Borrow 1 — Self-Validating Randomized PIT & Zero-Atom Scorer Audit (Hard Gate Before Construction):
Run MOD-59's exact composed distribution and PIT/dispersion scorer on a synthetic, perfectly specified generator with the same carries and YPC shapes and the same zero mass; the randomized mean PIT must land at 0.5 within sampling error. If it does not, the 1.181 dispersion ratio is partly a scorer artifact; if it does, the ratio is real.

Settling threshold: Synthetic randomized mean PIT lands within sampling error of 0.500 (95% CI includes 0.500) and synthetic disp_ratio lands within 1.00 ± 0.02 [Neon estimate — basis: finite-sample Monte Carlo tolerance at n ~ 5,000].

Branch rule: If synthetic disp_ratio > 1.03 (or PIT fails uniformity), patch the scorer bug first and recompute MOD-59's true disp_ratio on the frozen fixed-pipeline predictions before touching any model component. Proceed to Phase 1 only if the recomputed real disp_ratio >= 1.08 [Neon estimate — basis: material residual overdispersion capable of explaining raw slope compression] or raw engaged slope remains < 0.50.

Comb Borrow 4 — Causal Feature Perturbation Leak Test (Standing Regression Test):
Scramble one game's carries, yards, and player IDs, rebuild the panel, and assert every feature row dated at or before that game is unchanged byte for byte. Add as a permanent standing regression test alongside the 4/4 calibration regression tests.

Comb Borrow 5 — Mean vs. Median Level Audit:
Report dev panel level as (a) ratio of means (currently 0.936), (b) realized Over rate vs. posted line, and (c) ratio against the line's median-equivalent. Because rushing-yards distributions are right-skewed (mean > median), a −6% mean ratio does not translate 1:1 into a −6% probability-scale Over deficit; reading the residual on the probability scale prevents over-correcting the level on the next refit.

Comb Borrow 6(b) & 6(c) — Split-Half Noise Ceiling & Leg-Level Opportunity vs. Efficiency Check:
Compute the split-half noise ceiling for player-game rushing yards against MOD-59's r = 0.616, and separately report week-ahead r for the carry-share leg vs. YPC leg against the public benchmark (r ≈ 0.75 opportunity share vs. 0.08–0.12 efficiency).

Diagnostic value: If carry-share r already approaches the ceiling while YPC sits near noise, mean-feature engineering has little headroom and the binding constraint is dispersion/availability, not ranking. If the ceiling is ~0.65–0.70, carry-share context (game script / implied play volume / depth-chart elevation) is an upstream bottleneck worth one variant; if the ceiling is near 0.616, the ranking leg is already at luck's limit and no mean fix will move Tier 2.

Comb Borrow 3 — Recalibrated Naive & Stacked Baseline Ladder (See Q4(b)).

Phase 1 — Primary Construction Step: Comb Borrow 6(a) (+1 Variant; Runs BEFORE Borrow 2)

Why 6(a) beats Borrow 2 to the queue:

Fix the generative physics before reshuffling the calibrator's training split. Raw dev slope of 0.132 with disp_ratio = 1.181 means the composed carries × YPC distribution is structurally too narrow around the line—converting a real ranking signal (r = 0.616) into probabilities that are too confident in the wrong direction. Borrow 2 cannot repair an under-dispersed generator and carries a 33% fit-data tax. Moving from 3 fit seasons to 2 fit seasons to buy a validation season is a calibration convenience, not a generative fix; it should be spent only if the generator is already sound.

What 6(a) must do: Reimplement role-conditioned play probabilities from our own injury and snap banks and test whether a zero-atom mixture (inactive / limited-role / full-role) reduces disp_ratio. This directly attacks the mechanism most likely behind 1.181: the model treats every listed player as a full-role carrier, while reality mixes DNPs, snap-limited backups, and bell-cows into one too-narrow distribution.

Mandatory sportsbook settlement hygiene inside Borrow 6(a):
Strictly separate inactive / 0-snap DNPs (which sportsbooks void on rushing-yards props) from active players with zero carries. Conditioning the settled prop CDF on active / snapped players only, while modeling the active zero-carry / limited-role mixture from our own pre-game injury and snap banks, prevents the zero atom from being inflated by voided bets and keeps the dispersion fix honest to what a book actually grades.

Settling measurement for Phase 1: On 2024 dev (logged as variants_tried = 2, baseline = 1), Borrow 6(a) earns retention only if it materially improves raw engaged-window calibration/spread (disp_ratio moves closer to 1.00 AND raw engaged slope rises meaningfully above 0.132) without degrading engaged recalibrated LL vs. the fixed baseline (0.6896).

Phase 2 — Conditional Calibration Split: Comb Borrow 2 (+1 Variant; Runs AFTER Phase 1)

When to run: Execute Borrow 2 only after Phase 1 settles, if weeks 1–3 remain structurally uncalibrated (unengaged exhibit slope outside [0.85, 1.15]) OR if post-6(a) dispersion fitting still requires a dedicated OOS validation season.

Frozen evaluation rule: Fit generative legs on 2021–2022, fit dispersion and Platt calibrator strictly on the 2023 validation season (OOS-only, (0, 3] guard intact), and grade 2024 with the same frozen bars (variants_tried = +1). Measure both: (a) whether weeks 1–3 unengaged exhibit clears slope in [0.85, 1.15] and ECE <= 0.020, and (b) the engaged weeks 4–18 LL delta from losing one fit season. Retain Borrow 2 only if full-season calibration improves without an engaged LL cost worse than 0.0010 nats [Neon estimate — basis: bounds the 1-season fit-data penalty against early-week recovery].

Spent-dev multiplicity cap: Track every post-fix refinement on a hard variants_tried <= 5 ledger on 2024 dev (variants_tried = 1 for the fixed-pipeline engaged-gate baseline; Runs 1–2 were defective code builds and do not count as spent variants). Phase 0 spends 0; Phase 1 spends 1 (total 2); Phase 2 spends 1 (total 3), leaving 2 variants of headroom before any holdout-unseal conversation can even begin.

Q4 — Tier 2's Missing Executable-Line Leg and Comb Borrow 3

(a) Does the Tier 2 Failure Stand as Complete on the Computable Legs?

Ruling: YES — the Tier 2 FAILURE STANDS AS FINAL AND COMPLETE on the computable legs, with a strict forward block: no future Tier 2 pass is possible until per-book prices are persisted.

Why the failure is complete: Tier 2 promotion is a conjunctive (AND) bar across blend weight significance (c_oos >= 0.08, t >= 2.0), paired ΔLL vs. market (<= −0.0005, z <= −1.96), paired ΔLL vs. p_calib market-recentering control (<= −0.0005, z <= −1.96), and the executable-line leg. On the 3,341 walk-forward engaged rows, MOD-59 missed every computable bar—failing t (1.78 < 2.0) and posting wrong-signed ΔLL against both market (+0.00008, z = +0.13) and p_calib (+0.00125, z = +1.20). No possible value of the missing executable-line leg can turn three failed conjunctive legs into a pass. The missing leg is therefore not a gap in the failure read; it is a gap in the artifact that only matters for a future pass attempt.

Why the gap still binds going forward: The missing per-book price persistence (the same artifact gap as MOD-61) is a hard prerequisite for any future Tier 2 promotion. Until the grading panel persists per-book executable prices and the executable-line leg is computed, the model remains at c = 0.00 until per-book executable prices are persisted in the grading panel and the executable-line leg is computed — even if the t and ΔLL bars later clear on a refined model.

(b) Comb Borrow 3 (Recalibrated Naive & Stacked Baseline Ladder)

Ruling: ACCEPT Borrow 3 as a mandatory Phase 0 non-gating diagnostic and refinement kill-screen—STRICTLY NOT a promotion bar, with an explicit anti-substitution firewall.

Why it belongs in Phase 0: Right now we see MOD-59 losing/tying against the market (+0.00008 / +0.00125), while engaged LL = 0.6896 barely clears 0.6931 coin-flip entropy. Comparing MOD-59 against an EW player hit-rate baseline (and stacked baseline) recalibrated the same way (OOS-only history, (0, 3] guard pipeline on the same 4,302 engaged rows with a player-clustered 95% bootstrap answers a crucial upstream question that requires no prices: is the two-leg generative machinery earning its complexity at all, or is it a recalibrated moving average in a trench coat? The repo's own number (rushing yards +0.017 [+0.002, +0.031] Brier skill over the stacked baseline) sets the prior: a small positive edge over a stacked baseline, but that number must be re-derived on the engaged window with the same recalibration pipeline before it can be trusted as a design signal.

Asymmetric Kill-Only Governance (Anti-Substitution Firewall):

Can halt / force redesign: If MOD-59's player-clustered 95% lower bound vs. the recalibrated naive baseline is <= 0 (on both paired LL and Brier skill), flag GENERATIVE_LEG_UNDERPERFORMS_NAIVE and halt incremental dispersion tweaks until the carry-share / YPC mean architecture is diagnosed (variants spent on dispersion while the mean leg loses to a naive baseline are wasted variants).

Cannot promote: Clearing LB95 > 0 vs. the naive baseline earns zero Tier 2 credit, zero c > 0.00 serving authority, and zero holdout-unseal eligibility. Every report and JSON row emitting Borrow 3 must carry gate_role: "DIAGNOSTIC_KILL_SCREEN_ONLY_NOT_PROMOTION".

Buildable next step: Implement Borrow 3 in the Phase 0 diagnostic script alongside Borrows 1, 4, 5, and 6(b)–(c), reporting the engaged-window paired difference vs. the recalibrated naive baseline on the 4,302 engaged rows, explicitly tagged non-gating.

Settling measurement: Phase 0 diagnostic JSON outputs Borrow 1 (synthetic PIT/disp check), Borrow 3 (engaged paired LL/Brier vs. naive with player-clustered LB95), Borrow 4 (byte-for-byte leak pass/fail), Borrow 5 (mean vs. median level), and Borrow 6(b)–(c) (split-half ceiling, leg-level r vs. noise ceiling) before any Phase 1 model refit runs.

Q5 — Item-by-Item Dispositions, Citations, and Ruling File Path

| Item | Subject | Disposition | Governing Conditions & Notes |
| (i) | Two defect fixes (OOS-only recalibration history + (0, 3] credibility guard; appeared-games-only carry-share denominator) | STANDS AS FINAL | Permanent parts of the family design (regression tests 4/4 PASS; mu_carries 0.799 -> 0.996, share 0.986, mu_ypc 1.010, zero negative slopes applied). Pair permanently with Borrow 4's byte-for-byte perturbation leak regression test. |
| (ii) | Classification TIER 3, c = 0.00 in serving, routed to refinement | STANDS AS FINAL | Tier 2 failure stands as complete on computable legs (t = 1.78, ΔLL = +0.00008 / +0.00125); Clause-4 firewall independently enforces c = 0.00 on unengaged rows; nothing staked or served. |
| (iii) | 2025 holdout status (sealed, never read; Clause-1 2024 OOS seeding note) | AMEND | SEALED / never-read status and Clause-1 seeding note (2024 OOS mechanically seeding 2025 early weeks via the (0, 3] guard if ever authorized) STAND AS FINAL. Amend unseal condition: passing the engaged calibration gate alone is no longer sufficient; unsealing additionally requires the spent-dev ledger (variants_tried <= 5) clearing both engaged calibration hygiene and the computable Tier 2 dev signal bars (c_oos >= 0.08, t >= 2.0, paired ΔLL <= −0.0005, z <= −1.96 vs. market and p_calib), plus per-book executable prices persisted if seeking Tier 2 promotion. |
| (iv) | Comb result (mod59-comb, Dec 27, 2026: pass on adoption; borrows 1–6) | AMEND | Pass on adoption STANDS AS FINAL. Route borrows in strict sequence: Phase 0 (0 variants): Borrow 1 (mandatory scorer audit), Borrow 4, Borrow 5, Borrow 3 (kill-screen only), Borrows 6(b)–(c) (noise ceiling, leg-level r); Phase 1 (+1 variant, conditional on Borrow 1): Borrow 6(a) (role-conditioned availability / zero-atom mixture); Phase 2 (+1 variant, conditional on Phase 1): Borrow 2 (separate validation season). |
| (v) | Citation of prior Dec 15 ruling and ruling file path | AMEND | Cite BOTH rulings on the MOD-59 row so the checker credits both halves cleanly: (1) MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md for gate design & route (Part A, clauses 1–4); and (2) this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod59-design-review.md for per-model disposition and refinement governance. |

Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod59-design-review.md under the standing RUL-YYYYMMDD-<slug>.md convention so the checker credits it directly.

When updating the MOD-59 registry row (separate from the held branch/PR and BestBook carriage operations):

Cite both MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (gate design & route, Part A clauses 1–4) and ~/workspace/beezy/argon-rulings/RUL-20261231-mod59-design-review.md (per-model disposition & refinement plan) directly on the row.

Record status as TIER 3 (c = 0.00) — ENGAGED DEV GATE PASSED (CALIBRATION-CARRIED FLAG), TIER 2 FAILED (COMPLETE ON COMPUTABLE LEGS), 2025 HOLDOUT SEALED.

Log directly on the row: (a) engaged-window gate as gate of record with pooled + weeks 1–3 exhibits, (b) variants_tried = 1 baseline (cap <= 5 on spent 2024 dev), (c) strict Phase 0 (Borrows 1, 4, 5, 3, 6b/6c) → Phase 1 (Borrow 6a) → Phase 2 (Borrow 2) ordering, (d) per-book price persistence required before any future Tier 2 pass, and (e) the CALIBRATION-CARRIED flag until raw engaged slope >= 0.50.

Settling measurement: The checker verifies both MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md and ~/workspace/beezy/argon-rulings/RUL-20261231-mod59-design-review.md exist on disk and are cited by MOD-59; no Phase 1 construction refit executes before Phase 0's Borrow 1 scorer audit passes; c = 0.00; and the 2025 holdout stays strictly untouched.
