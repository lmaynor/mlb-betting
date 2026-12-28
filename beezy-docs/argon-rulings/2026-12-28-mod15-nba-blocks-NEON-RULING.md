Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook attached (a Gemini Notebook chip appeared on each submitted part; the notebook is listed under Notebooks in the conversation sidebar); consult run Dec 28, 2026, 01:49-01:54 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod15-neon-pack.md.

---

Neon Design Review Ruling: MOD-15 (mod-blk-v1, NBA Player Blocks)

Date: December 28, 2026

Registry target: MOD-15 (mod-blk-v1 / MOD-BLK-v1; OWED-BOTH on Dec 18 backfill, comb landed Dec 27 on beezy-ops/sonnet-comb-mod15, commit 5808ed2d, Neon half ruled here)

Non-authorization notice: This ruling closes the owed Neon design review for MOD-15 only. Nothing in this ruling authorizes a weight change, flag change, deploy, scheduler change, live arming, re-grade, new data pull, spend, or order. The Dec 15 liquidity gate, "no standalone execution", and all MOD-29 / MOD-50 statuses stay as the registry records them.

Question 1: Own Design Ruling vs. Explicit Skip to Successors

Ruling: DO NOT SKIP. Close MOD-15 with this real Neon design ruling (disposition: PARTIAL (4 of 5) / DEAD-ON-PRICE / CLOSED-HISTORICAL-V1, superseded by MOD-29 for shadow blend tracking and MOD-50 for rebuild evaluation), NOT an explicit skip note.

Why MOD-15 requires its own ruling rather than a skip:

1. Active downstream citation: MOD-15 is directly cited by OPS-39 (DEAD-ON-PRICE) and forms the direct input to MOD-29 Stage 2 (which recalibrated MOD-15's shipped p_cal probabilities) and the base architecture extended by MOD-29's rim variant. Under FRAMEWORK-BACKFILL-2026-12-18.md, cited artifacts receive the real design review rather than a skip note.

2. Unreviewed successors: Neither MOD-29 (whose RIM-EXPOSURE-REPORT.md and rim_* outputs are not even on git) nor MOD-50 (heavy phase held on the Dec 11 memory gate, no grade) has completed a Neon review. Skipping MOD-15 onto unreviewed rows leaves the blocks lineage without a settled foundation.

3. Four foundational blocks-lineage questions originate directly in MOD-15: (i) which calibration frame governs a priced-only stat (Q3), (ii) how the blend witness c* / w* and its 0.15 floor are defined and measured (Q4), (iii) which v1 sub-items are permanently closed vs. carried forward (Q5), and (iv) whether the >= 2024-10-01 holdout is spent (Q6). Settling them here prevents relitigating v1 when MOD-29 and MOD-50 come up for their own reviews.

Scope boundary: This ruling closes MOD-15 only. MOD-29 (including its off-git rim report and shadow desk wiring) and MOD-50 remain separate reviews on their own registry rows.

Required row hygiene before flipping MOD-15 to OK:

1. Cite the landed comb (beezy-docs/research_notes/mod15-comb/REPORT.md, commit 5808ed2d) and this ruling (beezy-docs/argon-rulings/2026-12-28-mod15-nba-blocks-NEON-RULING.md).

2. Cite OPS-39 (beezy-ops/backtest-program/BACKTEST-REPORT.md, lanes/nba_section.md, lanes/nba_results.json: DEAD-ON-PRICE, n = 35,237, paired -0.01295 +/- 0.00110, ROI -3.46% best / -6.76% median).

3. Add explicit cross-pointers to MOD-29 (refit + Dec 3 owner override at 0.14 shadow blend), MOD-50 (preregistered thick replacement), OPS-45, and OPS-46, noting the unresolved repo-vs-registry weight split (ev/daily_projections.py "blocks": 0.03 vs. OPS-45/OPS-46 shadow 0.14 on MOD-29, Cloud Run unchecked) and noting that RUL-20261203-A (cited by MOD-29) is not on git under that filename (assumed alias for RUL-20261203-iteration-designs.md, unproven).

4. Correct the prose direction flip in mod-blk-v1/BUILD-REPORT.md (see Q3 below).

Question 2: Governing Bar for MOD-15, Status of PARTIAL, and Interaction With MOD-29 / Owner Override

Ruling: RUL-20261201-B Market 7 governs MOD-15's build verdict (PARTIAL, 4 of 5), while OPS-39 governs MOD-15's pricing/execution eligibility (DEAD-ON-PRICE). Failing c* >= 0.15 at c* = 0.11 leaves MOD-15 permanently unserved and closed; Luc's Dec 3 owner override belongs strictly to MOD-29 and does NOT alter MOD-15's record.

1. Exact role of each bar set on MOD-15:

RUL-20261201-B Market 7 (build contract of record): MOD-15 was built and pre-registered against Market 7 (ECE < 0.028, slope in [0.85, 1.15], |bias| < 1.25pp, IQR(p | L=0.5) >= 0.16, c* >= 0.15 with P(c* > 0) >= 0.90 on n >= 500). Under this contract, MOD-15 passed the 4 unpriced probability/dispersion bars (0.0025, 0.997, -0.04pp, 0.233) and failed the blend floor (c* = 0.11, P = 0.988, n = 14,638). Therefore PARTIAL (4 of 5) stands as the historical build grade.

OPS-39 backtest program (pricing/execution eligibility of record): On the priced holdout (n = 35,237), MOD-15 loses to closing consensus by -0.01295 +/- 0.00110 (-0.01634 +/- 0.00180 on K >= 3), fails the K >= 3 blend LB check, and produces negative executable ROI at both price bases (-3.46% [-5.31%, -1.60%] best, -6.76% [-8.51%, -4.97%] median across 16,875 fires). Therefore DEAD-ON-PRICE governs MOD-15 v1's execution eligibility (zero live use, zero standalone execution).

RUL-20261203 Section 1.2 (refit contract, NOT retroactive onto v1): Section 1.2 (w >= 0.15 promote, [0.13, 0.15) keep partial, < 0.13 kill) was written after MOD-15 to govern MOD-29. Even if read against v1, c* = 0.11 sits below the 0.13 kill boundary and negative ROI fails every prong.

2. Interaction with Luc's Dec 3 programmatic-volume owner override (MOD-29 at 0.14):

The Dec 3 owner override is strictly MOD-29's disposition (restoring MOD-29's rim variant at 0.14 blend-only behind the Dec 15 liquidity gate).

It changes nothing about how MOD-15's c* = 0.11 is recorded. Even under the owner's positive-point-estimate standard, MOD-15 v1 fails because its executable ROI point estimates on the priced frame are sharply negative (-3.46% best, -6.76% median). Record MOD-15 cleanly as PARTIAL (4 of 5) / DEAD-ON-PRICE (v1 retired; superseded by MOD-29).

Question 3: Calibration Frame for a Market Only Ever Used Priced

Ruling: Score calibration on BOTH the unpriced population frame (structural integrity check) AND the K >= 3 priced frame (binding deployment/blend gate). A blocks model cannot pass calibration for priced use while failing on K >= 3 priced lines.

Why population-only grading is misleading for priced markets: On the unpriced population (n = 34,035), MOD-15 reads near-ideal calibration (ECE 0.0025, slope 0.997, bias -0.04pp). On the K >= 3 priced lines where blends and bets actually occur (n = 14,638), book selection onto rotation regulars causes MOD-15 to fail every calibration prong: ECE 0.0406 (FAIL against every bar: 0.022, 0.028, 0.030), slope 0.748 (FAIL), and bias -3.06pp (FAIL). MOD-29 Stage 2 subsequently proved that K >= 3 priced calibration is repairable (slope 0.748 -> 0.937, ECE 0.0406 -> 0.0196, bias -3.06pp -> -1.44pp), confirming that K >= 3 is a valid, enforceable bar rather than an impossible selection artifact.

Why all-priced (n = 35,237) is not the binding deployment bar: All-priced (ECE 0.0145, slope 0.873, bias -0.98pp) dilutes liquid multi-book markets (K >= 3) with 20,599 thin K = 1 or K = 2 lines that lack a reliable POWER-devig consensus anchor. Report all-priced as coverage telemetry only.

Unambiguous PASS/FAIL mapping:

1. Historical MOD-15 row: Keep the Market 7 population-frame PASS (ECE 0.0025, slope 0.997, bias -0.04pp) as graded on Dec 2, AND display the K >= 3 priced-frame calibration failures (ECE 0.0406 FAIL, slope 0.748 FAIL, bias -3.06pp FAIL) explicitly on the row so no reader mistakes the population grade for priced readiness.

2. Standing rule for future blocks grades (MOD-29 review, MOD-50, forward shadow): Both frames must pass independently:

Population frame (exp. minutes >= 20, structural sanity): ECE < 0.028, slope in [0.85, 1.15], |mean(p) - mean(y)| <= 1.25pp.

K >= 3 priced frame (binding deployment/blend gate, harmonized to Tier-2 and MOD-14 Q2): ECE < 0.030, slope in [0.80, 1.15], |mean(p) - mean(y)| <= 1.50pp.

Prose-direction erratum flagged on mod-blk-v1/BUILD-REPORT.md: The pack quotes the v1 build report claiming "the model runs hot while consensus runs cold" on K >= 3 priced lines. Under the shared mean(p - y) convention confirmed across the wave-4 builds, MOD-15's K >= 3 bias is -3.06pp (model cold, underpredicting overs) while consensus bias is +0.76pp (consensus slightly hot, overpredicting overs). Append a one-line direction erratum to mod-blk-v1/BUILD-REPORT.md matching MOD-14 (numbers unaffected).

Question 4: Standard Definition of the Blend Witness and Measurability of the 0.15 Floor

Ruling: Standardize the blend witness in LOG-ODDS (logit) space on the K >= 3 priced subset using an UNCONSTRAINED continuous estimate over w in [0.00, 1.00] (out-of-fold / walk-forward, NEVER a truncated [0.15, 0.40] grid). Gate promotion on BOTH the weight floor (w* >= 0.15) AND a paired blend-uplift floor with 95% game-day-clustered LB > 0.

1. Exact canonical definition of the blend witness:

Space: Log-odds (logit) space, logit(p_blend) = (1 - w) logit(p_cons) + w logit(p_model). Log-odds blending behaves coherently across blocks' wide base-rate span (36.9% at L = 0.5, 11.9% at L = 1.5, 4.0% at L = 2.5) and aligns with OPS-39 and the serving blend engine. (Probability-space c* may be logged as a secondary cross-check only.)

Line subset: K >= 3 priced lines (POWER-devig multi-book consensus), ensuring the market comparator is a true multi-book consensus rather than a single-book quote.

Estimation domain (fixing the OPS-39 grid bug): A grid floored at 0.15 ([0.15, 0.40]) cannot measure whether a model sits below 0.15; it clips w* = 0.11 (or even 0.02) onto the 0.15 boundary, making the 0.15 floor unmeasurable. Estimate w* continuously over [0.00, 1.00] (fit out-of-fold or walk-forward, never tuned in-sample on the holdout) with B >= 1,000 game-day-clustered bootstrap resamples.

2. Dual-prong floor (weight floor AND paired uplift floor):

Why w* alone or P(w* > 0) alone is insufficient: On n = 14,638 rows, MOD-15 achieved P(c* > 0) = 0.988 at c* = 0.11, yet the actual paired log-loss uplift over consensus was only +0.00023 nats (2.3 bps, 0.64494 -> 0.64471), which vanishes under trading friction.

Binding statistical Tier-2 bar (reconciling RUL-20261201-B and RUL-20261203 Section 1.2): Both prongs must clear on K >= 3 priced lines (n >= 2,000 lines across >= 15 distinct game-days):

a. Weight prong: Out-of-fold continuous optimal weight w* >= 0.15 with game-day-clustered bootstrap P(w* > 0) >= 0.90.

b. Uplift prong: Paired log-loss gain of the blend at w* (and at the pre-committed serving weight) over consensus alone >= +0.0010 nats (keeping Section 1.2's +0.0015 threshold for refits on already-seen windows) with 95% game-day-clustered bootstrap LB > 0.

(Clarification on owner policy: Luc's Dec 3 programmatic-volume standard is an explicit owner override that waives the 95% LB bar for capped small-rep shadow/forward accrual on MOD-29; it does not alter the mathematical definition of w* or the offline Tier-2 certification bar above.)

Question 5: Disposition of the Four Closed Sub-Items of MOD-15

(a) Zero-inflation not adopted (pi = 0.00, 0.0 fit-LL gain): STANDS AS FINAL (CLOSED). Standard Negative Binomial (alpha = 0.075, mean alpha_eff = 0.316, realized dispersion kappa = 0.961 cleanly inside [0.90, 1.10]) already captures zero-block outcomes without a hurdle/ZIP component. Do not reopen zero-inflation in MOD-15, MOD-29, or MOD-50 unless a future feature pipeline induces measurable excess-zero overdispersion (kappa > 1.15).

(b) Opponent FGA context not adopted (holdout paired -0.00004 +/- 0.00005, z SD 0.014): STANDS AS FINAL FOR MOD-15 (CLOSED ON RAW OPPONENT FGA); CARRIED FORWARD AS RIM-SPECIFIC CONTEXT IN MOD-29 / MOD-50. Total opponent FGA per possession has negligible cross-team spread (SD 0.014). Replacing raw FGA with opponent rim-attempt share + opponent shots-blocked rate (already tested in MOD-29's rim variant at b = +0.96 and scoped in MOD-50) is the right mechanistic refinement and belongs strictly to MOD-29 / MOD-50.

(c) Declared deviations (rim/jumper channel split and lone-big lineup anchor not built): ACCEPTED AS FINAL FOR MOD-15 (CLOSED); CARRIED BY MOD-29 AND MOD-50. Blocked by the same ESPN-to-NBA ID bridge gap documented in MOD-14 plus lineup/injury inputs outside MOD-15's lane. They do not keep MOD-15 open; MOD-29 (rim exposure) and MOD-50 (thick rebuild) own those upgrades.

(d) The 16.8% frame defect (13,105 of 78,110 priced rungs missing duck_person_id or realized outcome): CLOSED ON MOD-15 (DO NOT RE-RUN v1); ESCALATED AS AN OPEN UPSTREAM DATA-LAYER AUDIT FOR DUCK-02 / OPS-38 / MOD-50. Because this identical ~16.8-16.9% attrition affects both blocks (13,105 / 78,110) and steals (13,724 / 81,442), it is an upstream crosswalk/outcome-join defect rather than a MOD-15 modeling defect. Do not re-run MOD-15, but require a one-time missingness audit in DUCK-02 / OPS-38 (measuring what share of the 13,105 dropped rungs are DNPs vs. unbridged rotation player names vs. missing box scores) before MOD-50 or any post-Dec-15 live blocks promotion clears.

Question 6: Comb Borrows, Spent Holdout, MOD-50 Seal, and Multiplicity on c*

1. Comb borrow routing (ZERO borrows queued on MOD-15):

Borrow 1 (pooled-vs-per-stat c* check): REJECTED as a justification to weaken the 0.15 floor. The sibling numbers already on git refute the hypothesis that low-count defensive stats naturally sit near 0.11: NBA steals sits at c* = 0.26 (0.28 in MOD-28) and NHL blocked shots sits at w = 0.31. Blocks (0.11 -> 0.10 -> 0.14) underperforms its defensive peers, corroborating MOD-29 Stage 2's finding that thin blocks models are information-bound, not penalized by an arbitrary 0.15 floor.

Borrow 2 (per-stat temperature calibration on priced subset): REJECTED (SUPERSEDED). MOD-29 Stage 2 already ran per-bucket Beta recalibration on the priced subset (slope 0.748 -> 0.937, ECE 0.0406 -> 0.0196) and proved c* stayed flat (0.11 -> 0.10). Testing a weaker 1-parameter temperature map on the same spent holdout adds zero information.

Borrow 3 (backward as-of join audit): DEFERRED out of MOD-15; ADOPT as a standard pre-freeze leakage assertion inside MOD-50.

Borrow 4 (record input hashes with every graded artifact): ADOPT PROGRAM-WIDE GOING FORWARD. Not owed retroactively on closed MOD-15; mandatory for MOD-50 and every future frozen grade artifact.

2. Holdout status (>= 2024-10-01) and MOD-50 seal (2026-02-01..2026-04-12):

>= 2024-10-01 is PERMANENTLY SPENT for the blocks family. It has been graded at least four times (MOD-15 v1, MOD-29 Stage 2 + 3 sensitivities, MOD-29 rim variant, and OPS-39), with MOD-29 engineered specifically to lift MOD-15's failed c*. No further blocks certification may rest on >= 2024-10-01.

MOD-50's frozen holdout (2026-02-01..2026-04-12) MUST REMAIN SEALED until its single preregistered grade, with one binding non-virgin caveat: Keep 2026-02-01..2026-04-12 completely untouched until MOD-50's heavy phase clears the memory gate and runs its single paired-control grade. However, because 2026-02-01..2026-04-12 lies inside the 2025-26 season already graded by MOD-15 and MOD-29, that read is an offline paired-control replacement test, not a virgin family holdout. Final promotion of MOD-50 (or promoting MOD-29 past shadow) requires strictly untouched forward 2026-27 post-freeze shadow slates (>= 7 verified slates across >= 15 distinct game-days) plus the verified Dec 15 Kalshi liquidity gate read.

3. Multiplicity count and penalty on c*:

On MOD-15 v1 (closed): No retroactive penalty changes v1's verdict because v1 already failed c* >= 0.15 (0.11) and OPS-39 (DEAD-ON-PRICE), and v1's search was bounded on the fit window (alpha 9-point fit profile, pi fit profile [grid size unrecorded], 1 pre-set opponent-FGA ablation rejected, 5 OOF folds, 1 holdout look). Log that variant count on the row/ledger for completeness.

On the spent-holdout lineage (MOD-15 + MOD-29 Stage 2 + 3 sensitivities + MOD-29 rim variant, M >= 6 looks on >= 2024-10-01): YES, a Holm-Bonferroni multiplicity penalty applies to any offline MOD-29 claim (two-sided alpha/6 = 0.0083, z >= 2.64, or one-sided z >= 2.40 on paired blend uplift). MOD-29's rim-variant paired uplift (+0.00027, 95% CI [-0.00010, +0.00066]) does not clear even unadjusted 95%, let alone M = 6, which is why any further weight or live authorization for MOD-29 must wait strictly on untouched forward shadow slates and the liquidity gate read.

Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod15-nba-blocks-NEON-RULING.md, apply the Question 1 row amendments to MOD-15 in WORKSTREAMS.md (citing beezy-docs/research_notes/mod15-comb/REPORT.md commit 5808ed2d, this ruling, OPS-39, MOD-29, MOD-50, OPS-45, OPS-46, and the K >= 3 priced calibration failure), append the Q3 cold/hot direction erratum to mod-blk-v1/BUILD-REPORT.md, and close MOD-15 as PARTIAL (4 of 5) / DEAD-ON-PRICE / CLOSED-HISTORICAL-V1.
