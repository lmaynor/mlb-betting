# Neon ruling: MOD-60 design review (framework backfill)
# Consult run Dec 31, 2026, 7:48-7:52 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode read "Neon High".
# Conversation: https://gemini.google.com/app/1f500b90106bfaa2
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod60.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-60 (mlb-pitcher-strikeouts-thick)

MOD-60's dev standing (TIER 3, c = 0.00 in serving, 2025 holdout SEALED) STANDS AS FINAL across all three constructions, governed jointly with the Dec 15, 2026 probe-route ruling under five binding rules:

Clean division of scope: MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (Part B) stands un-reopened as the authority for the three-part information probe design and initial data-queue routing; this ruling (RUL-20261231-mod60-design-review.md) records MOD-60's per-model disposition, modeling moratorium, umpire-paradox resolution, shopping-control doctrine, Feb 1 prediction-bank standard, and holdout-unseal bar. Both files must be cited on the MOD-60 registry row.

Modeling moratorium ratified: "No further modeling cycles on the current bank" stands as the binding standing order. Three constructions (p_recal slope 0.559 / 0.511 / 0.510, c_oos t 1.42 / 1.33 / 1.32, r_rel 0.094–0.095, raw slope 0.208 invariant), a non-linear GBDT probe (r_rel = 0.086 vs. 0.090, CI [-0.032, +0.022]), and an 81-feature sweep confirm the (mu - line) information is absent from the current bank in extractable form. Next spend is data — (1) true pitch-level features, then (2) bullpen/hook context — preceded only by a zero-variant plumbing sanity check (Comb Borrow 2).

Umpire term dead as constructed; spike bar tightened: Adopt Reading (a) for the shipped construction — dead as constructed (-0.001 ± 0.004, z = -0.24 on 2021–2023) — driven by uncentered calendar drift (-0.065 / -0.345 / -0.379 / -0.382) compounding estimand mismatch. Reject both a (ks - line)-target factor (thick-model doctrine violation) and a standalone drift-corrected umpire cycle (r = 0.0449 implies R^2 = 0.20%, far below Tier 2 lift). Park a season-demeaned umpire factor strictly as a bundled secondary term for the pitch-level rebuild, and enforce a tightened four-part spike bar on all future external data candidates.

Zero partial credit for shopping-attributable profit: The matched-K no-model line-shopping control (+0.145/unit vs. model +0.124 to +0.129/unit, beats-control -0.003 to -0.016/unit) stands as a mandatory conjunctive gate across the family protocol. No separate "executable-only" model tier is created; TIER 3 / c = 0.00 is the complete standing, with only a non-gating diagnostic flag (EXEC_EDGE_SHOPPING_ONLY) logged for attribution clarity.

Strict Feb 1 banking standard and tightened holdout-unseal bar: Adopt Comb Borrow 3 (source-envelope rule: provider, strict pre-first-pitch capture_time, content digest, explicit missing_reason, zero silent-zero imputation) verbatim for the Feb 1, 2027 prediction bank (tagged TIER_3_SHADOW_ONLY, c = 0.00, zero forward claim). Keep the 2025 holdout strictly SEALED; any future unseal proposal after new data ingestion requires clearing both calibration and Tier 2 dev signal bars, passing Comb Borrow 1's null-simulation interval-coverage audit, Luc's explicit unseal authorization, and a 2025 umpire pull (only if the bundled umpire term survives).

Nothing is served or staked on MOD-60 (c = 0.00 stands); no holdout unseal, 2025 assignment pull, new grade, or new modeling cycle on the current bank is ordered or authorized; no forward claim exists before Feb 1, 2027; and the owed branch/PR push remains a parent operational route outside this review.

(Provenance note: unlabeled figures trace directly to the MOD-60 consult pack; added operational thresholds are tagged [Neon estimate — basis: ...] per standing discipline.)

Q1 — Scope Against the Dec 15 Ruling (MOD59-GATE-MOD60-ROUTE, Part B)

Ruling: CONFIRM the division of scope verbatim. Neither the probe's route (i) verdict nor the umpire term's null result reopens any clause of Part B of the Dec 15, 2026 ruling.

Exact authority boundary:

MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (Part B) governs the three-part information probe design (Part 1 non-linear residual probe, Part 2 partial-correlation sweep, Part 3 external-data spike), the route (i) decision rule, and the initial data-queue handoff — mirroring the clean separation established for Part A on MOD-59.

This ruling governs MOD-60's per-model standing: final TIER 3 / c = 0.00 disposition across all three constructions, ratification of the modeling moratorium, resolution of the umpire paradox, family-wide shopping-control doctrine, Feb 1 prediction-bank wiring, comb-borrow routing, and the 2025 holdout-unseal bar.

Why the probe and umpire outcomes validate Part B rather than reopening it:

Part B's purpose was to stop blind model-class cycling before verifying whether extractable signal existed in the banked features. Parts 1 and 2 executed cleanly, reproduced the baseline (r_rel = 0.095, c_oos = 0.229, t = 1.33), and returned route (i) confirmed, saving engineering cycles immediately.

Part 3's umpire spike (partial r = +0.036, t = 2.31 on 2024 dev) justified a low-cost pull from the free public MLB Stats API (9,720 games, 99.98% HP umpire coverage, 2025 holdout untouched) and produced a clean, independently replicated empirical answer (z = -0.24 on 2021–2023). That is a successful fast-fail loop, not a defect in Part B.

Prospective refinement (not a reopening): Part B's historical route decision stays closed. However, because the umpire spike cleared t >= 2.0 on 2024 dev yet vanished in 2021–2023 GLM estimation, Q3 prospectively tightens the external-data spike bar for the remaining items in the data queue (pitch-level features and bullpen/hook context).

Q2 — Standing Order: No Further Modeling Cycles on the Current Bank

Ruling: RATIFY "no further modeling cycles on the current bank" as the binding standing order. No untried model class on the current bank warrants a cycle before new information is banked.

Construction / Probe (2024 Dev, 3,252 Eval Rows) | p_recal Slope | ECE | c_oos (t) | Paired ΔLL vs. Market (z) | r_rel | Raw Slope | Beats-Control EV
1. Tier-Check Baseline | 0.559 | 0.0068 | 0.246 (1.42) | -0.00026 (-0.63) | 0.094 | 0.208 | -0.016/u
2. Leash × Binomial K/BF GLM | 0.511 | 0.0070 | 0.229 (1.33) | -0.00023 (-0.50) | 0.095 | 0.208 | -0.003/u
3. Leash × K/BF + Umpire GLM | 0.510 | 0.0070 | 0.229 (1.32) | -0.00023 (-0.50) | 0.095 | 0.208 | -0.006/u
Probe Part 1: GBDT (depth 4 / binary) | — | — | 0.265 (1.61; best 1.76) | -0.000247 (-0.70) | 0.086 / 0.060 | — | —

Why No Alternative Construction Class Is Warranted Before Data Spend

Plumbing invariance is proven: Replacing the baseline BF regression with the ESPN-log pitch-count leash improved BF MAE (2.735 vs. 2.749) and level ratio (0.998 vs. 1.021), yet left raw slope (0.208), r_rel (0.095), c_oos (t = 1.33), and paired ΔLL (-0.00023) completely frozen. When mu - line lacks market-orthogonal information, sharper sub-model plumbing merely reshapes noise.

Non-linear and residual classes are already ruled out: Part 1 tested regularized GBDTs at depths 3, 4, and 5 plus the binary-offset formulation directly on the family's blocks and returned worse OOF r_rel (0.086 vs. 0.090 baseline on evaluated rows, paired diff CI [-0.032, +0.022]; binary form 0.060). Part 2's 81-feature sweep surfaced only two Bonferroni survivors (r = +0.074 / +0.070), both banked forms of lineup K rate that the GLM already carries and that the GBDT could not convert into OOF gain.

Count-distribution tweaks cannot fix (mu - line): Marginal dispersion (disp_ratio = 0.888–0.890) is not the bottleneck behind raw slope 0.208; errors-in-variables in mu - line drive extreme raw probabilities that Platt must compress heavily. Switching to an explicit compound-binomial BF PMF (already rejected as redundant by mod60-comb) or tuning NB dispersion will not create missing mean signal.

Market-input models are barred by slot doctrine: Training on market lines violates MOD-60's frozen thick-model design (market odds are witness and grading only), and the binary-offset GBDT already failed to generate OOF lift.

Two Zero-Variant Pre-Data Checks (0 Modeling Cycles)

Execute Comb Borrow 2 (Naive-Baseline Ladder) now on existing 2024 dev predictions: Compute day-clustered paired log loss per rung against season-mean-to-date Poisson (B0) and the no-opponent variant (B1) strictly as a read-only diagnostic (never a promotion bar). Clearing B0 with 95% CI strictly below zero per rung formally closes the book on hidden plumbing defects and confirms TIER 3 is an information-beyond-the-line ceiling.

Reconcile Statcast granularity before scheduling ingestion: Fact 1 cites a verified 1,084,323-row Statcast starter-pitch bank (14,376 games, 1,919 pitchers), while the Information Probe reports the banked table is one row per PA lacking pitch_number, true pitches-per-PA, and batter-level PPPA. Verify in a quick schema inspection whether pitch-by-pitch Statcast columns already sit in upstream storage/GCS or require a fresh free Baseball Savant pull before building the Rank-1 data pipeline.

Ratified Data Queue Order

Rank 1 — True pitch-level features: Pitch-by-pitch Statcast (pitch_number, true pitcher and batter-level PPPA, count-specific whiff/chase/two-strike put-away, first-pitch strike rate, and pitch-shape/velocity/extension/movement deltas) — attacking both the E[PPPA] leash denominator and the K/BF numerator.

Rank 2 — Bullpen / hook context (strictly non-market fundamentals): Prior-3-day bullpen pitch load and high-leverage reliever availability, starter pitch-count ramp/rest profile (short_rest was constant on 2024 dev and needs true continuous rest/ramp covariates), and causal manager third-time-through-order hook propensity — attacking the leash's right tail.

Buildable next step: Run Borrow 2 (B0 / B1 day-clustered paired LL per rung) on the frozen 2024 dev panel and run a read-only schema check on the 1,084,323-row Statcast source to confirm pitch-level column availability.
Settling measurement: Borrow 2 diagnostic JSON confirms ΔLL(MOD-60 vs. B0) < 0 with day-clustered 95% CI entirely below zero per rung (flagging a plumbing defect only if B0 is not beaten), and the schema manifest logs whether pitch-level columns exist on disk or require fresh Statcast ingestion.

Q3 — The Umpire Paradox and Future External-Data Spike Weight

Ruling: Adopt Reading (a) for the current construction — the umpire term is DEAD AS CONSTRUCTED (-0.001 ± 0.004, z = -0.24), with calendar-drift confounding (-0.065 to -0.382) explaining the 2021–2023 collapse vs. single-season 2024 dev (r = +0.0449, t = 2.86). Reject Reading (b) as a thick-model feature violation and reject Reading (c) as a standalone "named next factor." Park a drift-corrected umpire term strictly as a bundled secondary covariate for the Rank-1 pitch-level rebuild, and enforce a tightened four-part spike bar on all future external data.

Why Reading (a) — Paired with a Parked, Non-Standalone Drift-Corrected Note — Governs

Why the current construction is dead (Reading a): The uncentered expanding per-game K surplus inherited severe calendar drift (-0.065 in 2021, -0.345 in 2022, -0.379 in 2023, -0.382 in 2024) because the causal K baseline ran above realized strikeouts after 2021. Across a multi-season 2021–2023 fit window, that cross-season drift dominates cross-umpire variance and confounds umpire strike-zone tendency with season and umpire tenure (veterans accumulate the -0.38 negative drift while low-sample/rookie umpires stay shrunk near 0). Within a single season (2024 dev), the -0.382 level shift acts mostly as a constant, letting cross-umpire signal surface (r = +0.0449, t = 2.86), whereas the pooled 2021–2023 GLM correctly shrinks the confounded feature to -0.001 ± 0.004 (z = -0.24).

Why Reading (b) is rejected: Defining an umpire feature on the (ks - line) gap turns the betting market line into a training/feature target, violating MOD-60's frozen thick-model doctrine ("Market odds are witness and grading only"). (ks - line) is valid as a read-only external-data spike witness, never as a thick-model feature estimand.

Why Reading (c) is NOT the named next standalone factor: Even taking the full-history 2024 dev partial correlation (r = +0.0449) at face value, r^2 = 0.0020 (0.20% of residual variance). An effect of that magnitude cannot mathematically move MOD-60 across the Tier 2 bar (c_oos t = 1.32 -> >= 2.0, ΔLL = -0.00023 -> <= -0.0005 / z <= -1.96, raw slope = 0.208). Running a standalone modeling cycle for a drift-corrected umpire term would violate the modeling moratorium for a sub-threshold ceiling.

Proper disposition of the already-banked MLB Stats API umpire table: Keep the 2021–2024 umpire bank on disk (zero wasted maintenance cost; 2025 stays unpulled). If the Rank-1 pitch-level rebuild proceeds, a strictly causal, season-demeaned / expanding-baseline-centered umpire factor may be preregistered as a bundled secondary covariate — only if it first clears the tightened spike bar below.

How the Spike-Then-Null Sequence Changes Future Spike Weight

A dev-only partial-correlation spike at t >= 2.0 against (ks - line) is NO LONGER sufficient to authorize full feature wiring or a modeling cycle in this family. The umpire episode exposed three loopholes in single-season dev spikes: (1) target/estimand mismatch between 2024 (ks - line) and 2021–2023 K/BF or BF, (2) hidden cross-season calendar drift that looks constant inside one dev season, and (3) statistically significant (t = 2.31–2.86 at n = 4,048) but economically tiny (R^2 <= 0.2%) effects.

Binding Four-Part External-Data Spike Bar (applies to Rank 1 pitch-level, Rank 2 bullpen/hook, and any bundled drift-corrected umpire term):

Fit-Window Estimand Survival (2021–2023): Candidate must clear date-clustered |z| >= 2.5 inside the exact generative sub-model estimand (K/BF GLM or BF leash model) on 2021–2023 with consistent sign in at least 2 of 3 fit seasons [Neon estimate — basis: eliminates 2024-only artifacts and cross-season estimand collapse].

Calendar-Drift Guard: Across 2021–2024, max |season_mean_shift| <= 0.25 within-season SD (or the feature must be causally demeaned against an expanding same-season / rolling-league baseline before entering the GLM) [Neon estimate — basis: prevents the -0.065 to -0.382 drift distortion observed in the umpire factor].

Practical Residual Effect Floor (2024 Dev): Partial correlation against (ks - line) controlling for mu must clear both date-clustered t >= 2.5 AND a minimum effect-size floor of |partial r| >= 0.06 for a standalone feature or >= 0.08 for a multi-feature block [Neon estimate — basis: r = 0.036–0.045 caps out at <= 0.2% residual variance; r >= 0.08 reaches ~0.64%+ residual variance lift with realistic Tier 2 headroom].

Strict Holdout Isolation: Every spike runs strictly on <= 2024 data; 2025 stays sealed and unpulled.

Buildable next step: Freeze this four-part external-data spike bar into MOD-60's data-queue protocol before any Rank-1 pitch-level spike runs.
Settling measurement: Any future data-queue spike report emits all four metrics (2021–2023 sub-model z + per-season signs, 2021–2024 season-mean drift ratio, 2024 dev date-clustered partial r/t, and zero 2025 row count) as a conjunctive pass/fail block.

Q4 — The Shopping-Control Result and What TIER 3 Means

Ruling: CONFIRM the matched-K no-model line-shopping control as the mandatory, non-negotiable gate for any executable claim — both for MOD-60 and across the family protocol. TIER 3 with c = 0.00 is the complete and correct standing, with ZERO partial credit for the executable leg and NO new "executable-only" model tier.

Why zero partial credit is required: Across all three constructions, blend-selected bets at best takeable closing price earn +0.129 / +0.127 / +0.124 per unit (786–803 bets), while the matched-K no-model line-shopping control earns +0.145/unit — putting model attribution at -0.016 / -0.003 / -0.006 per unit. The model is subtracting 0.3 to 1.6 cents per unit from a zero-model shopper. Granting partial model credit for profit that is larger without the model is pure attribution error.

Why the shopping control is structurally indispensable in historical panels: Multi-book daily/closing backfill panels (here, the BettingPros 2024–2025 backfill) systematically overstate raw best-price EV through cross-book line dispersion and unexecutable stale-quote artifacts — the exact pathology already observed on historical daily NBA snapshots where a no-model best-price rule produced a phantom +14.5% ROI. The matched-K shopping control cancels out both genuine price-basis dispersion and panel-level stale-quote bias simultaneously, isolating the sole quantity a probability model owns: incremental selection value above the price basis.

Clean lane separation (Model vs. Price-Basis Execution): If any fraction of the +0.145/unit shopping control represents real cross-book price-basis opportunity in MLB strikeouts, it belongs to the execution / market-relative price-shopping lane (validated strictly on live timestamped ParlayAPI / BestBook executable quotes with freshness and depth checks — never on BettingPros daily backfill), never on MOD-60's probability-model ledger.

Family-protocol standardization (diagnostic tag, not a tier): Do not add a new tier between Tier 2 and Tier 3. Retain TIER 3 (c = 0.00) as the sole classification whenever beats-control <= 0, and standardize a single non-gating grade-artifact tag — EXEC_EDGE_SHOPPING_ONLY (beats_control <= 0; model_attribution = NULL_OR_NEGATIVE) — so registry readers immediately see why raw executable EV was positive while model weight remains locked at 0.00.

Buildable next step: Codify the matched-K beats-control requirement as a conjunctive Tier 2 leg in the shared family grader and emit the non-gating EXEC_EDGE_SHOPPING_ONLY flag whenever exec_ev > 0 and beats_control <= 0.
Settling measurement: Re-emitting the existing MOD-60 grade JSON tags all three constructions TIER_3, c = 0.00, and EXEC_EDGE_SHOPPING_ONLY with zero change to promotion logic.

Q5 — Item-by-Item Dispositions, Citations, and Ruling File Path

Item | Subject | Disposition | Governing Conditions & Notes
(i) | Classification TIER 3, c = 0.00 in serving after all three constructions (plus the two recorded historical corrections) | STANDS AS FINAL | All three constructions fail calibration slope (0.559 / 0.511 / 0.510), c_oos t (1.42 / 1.33 / 1.32), paired ΔLL (-0.00026 to -0.00023), and beats-control (-0.016 to -0.006/u). Nothing served or staked (c = 0.00). Both recorded corrections (BettingPros backfill attribution for 2024–2025 k_ou vs. ParlayAPI accumulator starting 2026-06-24; legacy GCS xgb_k_v1 carried as named non-thick comparator while None stands for the thick slot) stand as final.
(ii) | Standing order of no further modeling cycles on current bank; data queue ranked pitch-level features then bullpen/hook context | AMEND | Moratorium and data-queue ranking STAND AS FINAL (Rank 1: true pitch-level features after reconciling the 1,084,323-row Statcast schema vs. 1-row-per-PA probe note; Rank 2: strictly non-market bullpen/hook context). Amend with three rules: (1) run Borrow 2 (B0/B1 naive ladder) now as a zero-variant plumbing sanity check; (2) park a season-demeaned umpire factor strictly as a bundled secondary covariate for Rank 1 (no standalone cycle); (3) gate every future data item behind Q3's four-part spike bar.
(iii) | 2025 holdout status (sealed; requires frozen dev gate, Luc's explicit unseal authorization, and 2025 assignment pull — none recommended) | AMEND | SEALED / never-read status and existing preconditions STAND AS FINAL (none recommended or authorized here). Amend unseal conditions for spent 2024 dev: any future post-data candidate must clear both B3 calibration and Tier 2 dev signal legs (c_oos t >= 2.0, paired ΔLL <= -0.0005 / z <= -1.96 vs. market and p_calib, beats-control > 0) within a capped budget (<= 3 post-data variants [Neon estimate — basis: guards spent 2024 dev against multi-try overfitting]), AND Comb Borrow 1's null-simulation coverage audit must pass (empirical Type I error <= 6% at nominal 5% [Neon estimate — basis: Monte Carlo tolerance], else tighten cluster/bootstrap method first) before proposing unseal to Luc. A 2025 MLB Stats API umpire pull is required only if the bundled umpire term survives into the frozen candidate.
(iv) | Feb 1, 2027 prediction-bank gate (pre-game distributions bank from Feb 1, 2027; forward sample from April 2027; no forward claim) + Comb Borrow 3 | AMEND | Feb 1, 2027 banking gate and zero-forward-claim rule STAND AS FINAL. ADOPT Comb Borrow 3 (source-envelope rule) verbatim as the mandatory wiring standard: every banked row carries provider, capture_time strictly < first_pitch_ts (hard reject at/after first pitch), content_digest, and explicit missing_reason (zero silent-zero feature imputation), verified by a zero-violation readiness audit query before April 2027. Tag all banked v1 rows tier = "TIER_3_SHADOW_ONLY" and serving_weight = 0.00.
(v) | Comb result (mod60-comb, Dec 27, 2026: pass on every repo; borrows 1–3 process only) | STANDS AS FINAL | Pass on every repo as a model, negative-example bank, and rejected borrows stand as final. Operationalize borrows cleanly: Borrow 1 = mandatory pre-unseal audit gate; Borrow 2 = immediate zero-variant read-only diagnostic (kill-screen/plumbing check only, non-gating for promotion); Borrow 3 = mandatory Feb 1, 2027 prediction-bank wiring standard.
(vi) | Citation of prior Dec 15 ruling and ruling file path | AMEND | Cite BOTH rulings on the MOD-60 registry row so the checker credits both halves cleanly: (1) MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (Part B: probe route & data queue) and (2) ~/workspace/beezy/argon-rulings/RUL-20261231-mod60-design-review.md (this ruling: per-model disposition & governance).

Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod60-design-review.md under the standing RUL-YYYYMMDD-<slug>.md convention so the checker credits it directly.

When updating the MOD-60 registry row (separate from the parent's owed branch/PR push):

Cite both MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md (Part B: probe design & route) and ~/workspace/beezy/argon-rulings/RUL-20261231-mod60-design-review.md (per-model disposition & governance) directly on the row.

Record row status as TIER 3 (c = 0.00) — FINAL ON CURRENT BANK (3/3 CONSTRUCTIONS TIER 3; EXEC_EDGE_SHOPPING_ONLY); 2025 HOLDOUT SEALED; NEON DESIGN REVIEW COMPLETE — MODELING MORATORIUM ACTIVE; DATA QUEUE RANKED (1) PITCH-LEVEL, (2) BULLPEN/HOOK.

Log directly on the row: (a) Borrow 2 zero-variant plumbing check + Statcast schema check queued before data spend, (b) umpire term dead as constructed / drift-corrected variant parked strictly as a bundled Rank-1 secondary term under Q3's four-part spike bar, (c) Borrow 3 source-envelope rule locked as the Feb 1, 2027 prediction-bank wiring standard (TIER_3_SHADOW_ONLY, c = 0.00, zero forward claim), and (d) Borrow 1 coverage audit + full dev signal/calibration bar + Luc's explicit authorization required before any 2025 holdout unseal proposal.

Settling measurement: The checker confirms both MOD59-GATE-MOD60-ROUTE-NOTEBOOKLM-RULING-2026-12-15.md and ~/workspace/beezy/argon-rulings/RUL-20261231-mod60-design-review.md exist on disk and are cited by MOD-60; Borrow 2 and the Statcast granularity audit land without executing any new modeling cycle on the current bank; the Feb 1, 2027 bank audit query returns 0 post-first-pitch captures, 0 silent-zero features, and 0 missing-reason nulls before April 2027; serving stays locked at c = 0.00; and the 2025 holdout stays strictly sealed and untouched.
