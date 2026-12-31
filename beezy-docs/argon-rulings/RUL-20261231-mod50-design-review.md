# Neon ruling: MOD-50 design review (framework backfill)
# Consult run Dec 31, 2026, 7:22-7:26 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; input bar showed "Neon High".
# Conversation: https://gemini.google.com/app/d8757dc7b24abe00
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod50.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-50 (nba-blocks-thick)

The Dec 11, 2026 MOD-50 design, frozen holdout (2026-02-01..2026-04-12, min lined-n 2,500), and B1–B4 numerical thresholds STAND AS FINAL for the heavy phase, subject to four operational amendments before any fit runs: (1) decoupling the 2026-27 shotdetail refresh from the historical heavy phase so Track A fits and grades on the already-complete 2025-26 bank (GAME_DATE max 2026-04-12); (2) routing the heavy phase to the desktop runner while preserving the 1.5 GB available-RAM floor; (3) committing a single dated pre-fit preregistration amendment locking comb Borrows 1, 3, and 4 as non-gating panel diagnostics (keeping Borrow 2 post-grade/dev-only and rejecting Borrow 5 as out of scope); and (4) requiring a dev-frozen w_dev out-of-sample check plus a bounded BestBook forward-tape witness before retiring the owner-restored MOD-29 v2 (0.14) shadow component.

No fit has run, no grade exists, MOD-29 v2's 0.14 shadow status is untouched, and the standing Dec 15 liquidity gate remains separate and unchanged.

(Provenance note: figures without brackets trace directly to the MOD-50 consult pack; added operational thresholds are tagged [Neon estimate — basis: ...] per standing labeling discipline.)

Q1 — Design Soundness and the Shape of B1

Ruling: The frozen bottom-up design STANDS AS FINAL for the heavy phase (no architectural amendment required). Keep B1's numerical bar frozen as written (paired log-loss gain > 0, game-clustered LB95 > -0.0003), but codify it explicitly as a non-inferiority guardrail against the incumbent paired with Borrow 1 as the strict superiority check over a rim-free baseline.

Architectural Assessment and Pre-Fit Implementation Checks

Replacing the thin two-parameter rim adjustment (MOD-29 v2: shrunk blk36 prior + exp(b_rim*z_rim + b_blk*z_blk), b_blk +0.96) with dedicated opponent rim-exposure features, opponent rim shot profile, T2 minutes/rotation expectation, and a Negative Binomial PMF with role-tier dispersion directly targets the structural variance and matchup blind spots of low-count defensive props. Keeping fundamentals strictly isolated from market odds satisfies bottom-up modeling doctrine.

Three non-structural implementation checks must be verified programmatically before fitting (no design reopen):

Strict pre-tip causality on on-floor rim attempts faced: Assert that every rim-exposure feature (opponent Restricted-Area share/rate, opponent blocked-against rate, on-floor rim attempts faced) uses strictly lagged games (source_game_date < target_game_date) and pre-tip expected rotation/lineup weights—never realized in-game stints or realized target-game rim volume.

DNP / zero-minute conditioning on priced rungs: Confirm how T2's zero-minute mass is conditioned out (P(blk>L∣M>0)) when pricing settled prop rungs (0.5, 1.5, 2.5), since sportsbooks void 0-minute DNPs; leaving unconditional DNP mass inside the PMF systematically depresses over-probabilities and induces negative rung bias. Also assert strict PMF rung monotonicity (P(Y>0.5)≥P(Y>1.5)≥P(Y>2.5)) across every row.

De-vigged consensus witness and outcome-less panel audit: Confirm the consensus market witness in B4 is strictly de-vigged cross-book consensus (never vig-inclusive raw prices, preventing mechanical vig-subtraction artifacts). Before training, reconcile the 13,105 outcome-less rows in the 78,110-rung backtest-frame consensus panel (65,005 realized) into clean buckets (DNPs/voids vs. unplayed dates vs. active-player crosswalk misses), drive active-player join misses to <= 1.0% [Neon estimate — basis: standing crosswalk hygiene], lock the canonical panel SHA-256, and assert 100% key parity on the holdout slice against the banked incumbent paired arm (rim_graded_priced_rows.parquet, 14,638 rows with p_rim).

Critique and Disposition of B1's Shape

Why B1's shape is defensible in context, but weak in isolation: A game-clustered LB95 > -0.0003 bound combined with point estimate > 0 is indeed a non-inferiority-shaped gate against a thin incumbent that was killed under RUL-20261203-A and stands only by owner override. Standing alone, B1 would allow a heavier model that adds negligible predictive value over MOD-29 v2 to clear. However, changing a frozen bar pre-run creates unnecessary governance churn, and B1 does not govern alone:

Because MOD-50 and MOD-29 v2 share correlated blk36 and rim signals over a 10-week holdout (n >= 2,500), a paired comparison between sibling models can legitimately produce a tight CI crossing zero slightly (-0.0002 to +0.0006) even when the thick model delivers materially cleaner calibration (B2/B3) and blend lift (B4).

Borrow 1 (naive-floor comparator) closes the exact loophole B1 leaves open: it tests MOD-50 against a rim-free recent-block-rate × expected-minutes NB model (same dispersion machinery) with a strict superiority bar (game-clustered LB95 > 0).

Mandatory interpretive lock (without editing B1): Report B1 (and Borrow 1) under both game-clustered and player-clustered 95% bootstraps, plus the direct paired blend-level comparison (blend(MOD-50, market) vs. blend(MOD-29 v2, market) on identical holdout rows). If MOD-50 clears B1 via the non-inferiority band (-0.0003 < LB95 <= 0) and fails Borrow 1 (LB95 <= 0 vs. the naive floor), classify the run as a rim-feature null and hold retirement for explicit owner review even if B4 clears.

Buildable next step: Commit the pre-fit causality/DNP/panel-SHA assertions and add player-clustered CIs plus the paired blend-vs-incumbent line to the grading script.
Settling measurement: Pre-fit dry run passes 0 future-date feature violations, 0 rung-monotonicity faults, <= 1.0% active-player join misses on the 13,105 unmatched panel rows, and 100% holdout key parity with rim_graded_priced_rows.parquet.

Q2 — The B4 Retirement Tier and the > 0.40 Leakage-Audit Protocol

Ruling: A single frozen-holdout read at B4 (w* >= 0.10, blended-beats-market LB95 > 0) is NOT sufficient to auto-retire the owner-restored MOD-29 v2 (0.14) component. Amend B4's operational execution into a Two-Stage Shadow Replacement (Historical Holdout Pass → Bounded BestBook Forward Witness → Owner Sign-Off), add a mandatory dev-frozen w_dev out-of-sample check to prevent in-sample holdout weight bias, and enforce a 6-step quarantine protocol whenever w* > 0.40.

1. Closing Meta-Grading Leakage Inside B4 (w_dev Companion Check)

Estimating w* directly on the frozen holdout rows and evaluating blended-beats-market LB95 > 0 at that same holdout-optimal w* turns the holdout into a 1-parameter training set, biasing blended log-loss lift upward and tightening CIs. Keep frozen B4 intact for continuity, and require the grader to emit w_dev (fitted strictly on dev 2025-10-21..2026-01-31 against de-vigged consensus) evaluated untouched on the frozen holdout (2026-02-01..2026-04-12). To advance out of Stage 1 into retirement candidacy, blend(w_dev) must independently beat de-vigged consensus on the frozen holdout (ΔLL > 0, game-clustered LB95 > 0) alongside frozen B4 clearing.

2. Two-Stage Retirement Protocol (Second Witness Required)

Retiring an owner-overridden component solely on a retrospective BettingPros consensus holdout ignores two real transfer risks: (a) live shadow serving runs on the BestBook live tape (player_blocks carriage), not BettingPros historical consensus, and (b) 2026-27 rim state has never been built or scored in production.

Stage 1 — Frozen Holdout Pass (2026-02-01..2026-04-12): Clearing B1–B4 (at w* >= 0.10 with blended-beats-market LB95 > 0) plus the w_dev OOS beat promotes MOD-50 to SHADOW CO-RUNNER (RETIREMENT CANDIDATE) running alongside MOD-29 v2 (0.14) in shadow. MOD-29 v2 is not retired yet.

Stage 2 — Second Witness on BestBook Forward Tape (2026-27 live segment): Before recommending retirement of the Dec 3 override to the owner, run MOD-50 and MOD-29 v2 side-by-side in shadow on the BestBook tape until all four confirmation conditions clear:

Sample floor: >= 14 active NBA game days and >= 300 settled BestBook priced rungs (including >= 200 at 0.5 and >= 50 at 1.5) [Neon estimate — basis: ~20–25 blocks rungs/day yields ~300–350 rows in two weeks, sufficient to catch live transfer, crosswalk, and DNP defects without delaying retirement for months].

Pipeline & crosswalk integrity: >= 98% clean outcome settlement, <= 1.0% BestBook-to-ID crosswalk drops, and 0 rung-monotonicity faults [Neon estimate — basis: standing forward-tape hygiene floor].

No calibration break on BestBook: |bias| <= 2.5pp and ECE <= 0.030 across settled BestBook rungs [Neon estimate — basis: finite-sample tolerance at n=300].

Transfer parity vs. incumbent and market: MOD-50 shadow blend (w_dev) achieves point-estimate log-loss beat over BestBook de-vigged consensus and non-inferiority vs. MOD-29 v2 (0.14) on paired BestBook blend log loss (ΔLL_blend >= -0.0005 [Neon estimate — basis: guards against BettingPros-to-BestBook transfer reversal at n=300]).

Owner switch: Because MOD-29 v2 stands by owner override, clearing Stage 2 hands the owner a clean retirement memo to swap 0.14 (MOD-29 v2) to MOD-50's shadow blend role (shadow-only; Dec 15 liquidity gate unchanged).

3. Practical Protocol for the > 0.40 Leakage-Audit Tier

A pure fundamentals blocks model commanding w* > 0.40 against sharp multi-book consensus sits at or above the plausible defensive-fringe ceiling and must be treated as QUARANTINED (HOLD — NO PASS) until a 6-step audit clears:

De-Vigged & Sharp-Book Witness Check: Recompute w* against verified de-vigged two-way consensus (K >= 3 books) and closing lines; if w* falls back into [0.10, 0.40], the trigger was vig inflation rather than feature leakage.

Full-Table Timestamp & As-Of Causality Audit: Assert feature_source_date < game_date across all shotdetail, prior, and minutes inputs, and confirm zero fit/dev/holdout scaler, shrinkage, or dispersion bleed.

Participation / DNP Selection Audit: Verify MOD-50 is not benefiting from post-hoc realized-participation filtering unavailable to pre-tip bookmakers; stratify w* by pre-tip injury status (clean active vs. Q/D/GTD).

Holdout w* vs. Dev w_dev Divergence Check: Compare holdout-fitted w* against w_dev. If w_dev sits in [0.10, 0.30] while holdout w* > 0.40, diagnose late-season tanking/rest regime leverage rather than code leakage.

+1-Game Lag-Shift Placebo Test (Dev Only): Shift target-game rim features forward by one game (or permute within team-week) on dev and confirm the apparent rim lift collapses to null (rules out index/ID misalignment).

Disposition Rule: If any leak is found, VOID the holdout grade, patch the leak, and transfer confirmatory grading to untouched 2026-27 forward data (the spent 2026-02-01..2026-04-12 holdout may not be re-graded). If all 5 checks pass cleanly, document them in MOD-50-leakage-audit.md and cap initial Stage 2 shadow blend weight conservatively at min(w_dev, 0.25) [Neon estimate — basis: Winner's Curse shrinkage cap on extreme initial weight reads] pending BestBook confirmation.

Buildable next step: Wire w_dev OOS evaluation, the > 0.40 automated quarantine flag, and Stage 2 BestBook shadow co-runner logging specs into the heavy-phase grading harness.
Settling measurement: Grade artifact emits both holdout w* and dev-frozen w_dev OOS paired CIs against de-vigged consensus, triggers an automatic QUARANTINE_LEAKAGE_AUDIT status if w* > 0.40, and gates retirement on Stage 2 clearing n >= 300 / G >= 14 on BestBook.

Q3 — Slot Gate, Execution Ordering, and Desktop Runner Routing

Ruling: AMEND the heavy-phase execution order to decouple the 2026-27 shotdetail refresh from the historical fit and grade. Fit and grade on the verified 2025-26-complete bank immediately via the desktop runner (keeping the 1.5 GB RAM floor intact), and treat the 2026-27 shotdetail refresh strictly as a forward-only precondition for Stage 2 BestBook shadow scoring.

1. Why the Current Step-1 Ordering Is Incorrectly Coupled

Look at the verified calendar alignment in the pack:

Fit window: 2022-23..2024-25

Dev window: 2025-10-21..2026-01-31 (2025-26 regular season)

Frozen holdout: 2026-02-01..2026-04-12 (2025-26 regular season)

Banked shufinskiy shotdetail archive: Verified by loading complete through 2025-26 (regular-season GAME_DATE max 2026-04-12; playoffs max 2026-06-13).

Not a single row of Fit, Dev, or the Frozen Holdout touches 2026-27. Holding the historical panel build, fit, and frozen holdout grade behind a 2026-27 shotdetail refresh (2026-10-20 onward) blocks Track A on data it never reads. Split the pipeline into two sequential tracks:

Track A (Historical Fit & Frozen Holdout — Unblocked by Slot Gate):

Commit pre-fit preregistration amendment (Borrows 1, 3, 4) + panel/join audit (reconcile 13,105 outcome-less rows, lock SHA-256).

Build historical panel (2022-23..2025-26, hard date ceiling <= 2026-04-12).

Fit (2022-23..2024-25) and tune/calibrate + fit w_dev on dev (2025-10-21..2026-01-31).

Grade once on frozen holdout (2026-02-01..2026-04-12) against rim_graded_priced_rows.parquet and de-vigged consensus.

Open code branch/PR + submit to Neon grade review.

Track B (Forward Slot Gate — Blocks Stage 2 Only): Execute the 2026-27 shotdetail refresh (2026-10-20 onward) only once Track A clears Stage 1 (or in parallel if engineering capacity permits), strictly as the precondition to build 2026-27 rim state for Stage 2 BestBook forward shadow scoring.

Warning on the stats.nba.com fallback: Prior egress testing established that stats.nba.com times out / is unreachable from cloud egress. Do not treat stats.nba.com shotchartdetail as an operable container fallback; if shufinskiy/nba_data does not publish 2026-27, run the fallback pull strictly from residential/desktop egress (or a verified cdn.nba.com PBP shot-location builder) and pass a schema-parity validator against 2025-26 shufinskiy columns before any 2026-27 rim features are written.

2. Memory Gate (1.5 GB Floor) vs. Desktop Runner Routing

Keep the 1.5 GB available-RAM floor as an invariant: Measured available memory on the constrained host (279 MB on Dec 11; 467–602 MB on re-checks) is ~2.5×–5× below the floor. Running a 119k-row player-game + shotdetail panel build and NB fit inside ~500 MB invites OOM crashes and truncated parquets.

Route Track A (and Track B) to the desktop runner (following the MOD-59 and MOD-60 precedent), governed by three reproducibility locks:

Input SHA-256 parity: Verify identical SHA-256 hashes between canonical disk/GCS and the desktop runner for player_game_repaired.parquet, priors_v2_snapshots, t2_minutes_mixture, the 2025-26 shotdetail bank, the BettingPros backtest-frame panel, and rim_graded_priced_rows.parquet.

Deterministic run manifest: Pin git commit SHA, environment/package versions, and fixed bootstrap random seed in the output run manifest.

Canonical sync: Write the frozen grade artifact, panel audit manifest, and run manifest back into the canonical workspace/PR before requesting Neon grade review.

Buildable next step: Update the MOD-50 heavy-phase runbook to split Track A (<= 2026-04-12 on desktop runner) from Track B (2026-27 refresh, residential/desktop egress only) and add pre-flight SHA-256 input verification.
Settling measurement: Desktop pre-flight confirms available RAM >= 1.5 GB, 100% SHA-256 parity across all six canonical input artifacts, and hard date ceiling max(game_date) == 2026-04-12 on the Track A panel.

Q4 — Comb Diagnostics: Scope, Timing, and Governance

Ruling: Adopt Borrows 1, 3, and 4 BEFORE the fit via a single dated pre-fit preregistration amendment (supplementary panel diagnostics only; zero edits to B1–B4, zero added variants tally). Hold Borrow 2 strictly as a post-grade / dev-only follow-up variant (MOD-50v2 candidate, zero holdout rescue). Reject Borrow 5 as OUT OF SCOPE for MOD-50.

Borrow — Specification — Timing & Role — Variants Tally — Holdout Governance Rule:
#1 — Naive-floor comparator (recent-block-rate × expected-minutes NB, same dispersion machinery, no rim/opponent features) — PRE-FIT AMENDMENT (Mandatory panel diagnostic) — 0 — Paired LL of MOD-50 vs. naive floor on holdout; settling test: game-clustered LB95 > 0 (also report player-clustered LB95). Does not edit B1–B4, but failing #1 while passing B1 only via non-inferiority triggers a rim-feature null flag.
#4 — Two-column accuracy report (mean MAE / bias vs. naive floor alongside log loss) — PRE-FIT AMENDMENT (Rides with #1) — 0 — Separates mean-level lift from PMF dispersion/shape lift on identical holdout rows.
#3 — Support-level shard (ok / limited / thin games-and-minutes history depth as explicit grading panel column) — PRE-FIT AMENDMENT (Mandatory schema column) — 0 — Lock exact ok / limited / thin game/minute cutoffs on dev before touching holdout. Apply Dec 10 shard claim rule (n >= 100, interval entirely > 0) plus minimum G >= 40 distinct games [Neon estimate — basis: game-clustered SE stability].
#2 — Role-band shrinkage target for blk36 rate prior (position × minutes band) — POST-GRADE / DEV-ONLY (MOD-50v2 candidate) — +1 (in MOD-50v2 only; 0 in frozen MOD-50) — Test paired on dev (2025-10-21..2026-01-31) only. Zero holdout rescue: may not rescue a headline MOD-50 B1–B4 failure on the spent Feb–Apr 2026 holdout. If dev paired LB95 > 0, promote only as MOD-50v2 settled on untouched 2026-27 BestBook forward tape.
#5 — Physical-trait prior for thin-history players (height, position, wingspan-minus-height) — REJECTED / OUT OF SCOPE — 0 — Excluded from MOD-50. Hard ban on sourcing or scraping external wingspan data without prior license/terms clearance.

Why Borrow 5 Is Out of Scope

Insufficient evidence and license risk: A single-season, 381-player class-project cross-section with an unknown dataset license does not clear the bar to enter a production modeling pipeline or justify data-sourcing work.

Prior empirical falsification and redundancy: Static combine anthropometrics (height/wingspan) have already failed out-of-sample in this workspace on jump-ball modeling, and position is already captured cleanly inside Borrow 2's role-band shrinkage using verified internal data.

Narrow future reopen condition (not for MOD-50): Only revisit already-held, license-clean internal bio fields (height/position, zero external wingspan sourcing) on the dev thin shard in a future MOD-50v2+ cycle if Borrow 3 exposes a material thin-history calibration breakdown (|bias| > 3.0pp or ECE > 0.035 [Neon estimate — basis: materiality floor matching Model Room's 3.1%–6.9% thin-history error jump]) that Borrow 2's role-band shrinkage fails to cure.

Buildable next step: Commit MOD-50-prereg-amendment-2026-12-31.md before the desktop run locking Borrow 1's exact formula, Borrow 3's dev-frozen ok/limited/thin thresholds, Borrow 4's columns, and explicit exclusion of Borrows 2 and 5 from the frozen MOD-50 fit.
Settling measurement: Run manifest cites the pre-fit amendment SHA-256; grade JSON includes Borrow 1 (game- and player-clustered CIs), Borrow 3 (n, G, and clustered CIs per history tier), and Borrow 4 (MAE/bias next to LL), with variants-tried tally locked at 1 for the frozen MOD-50 headline fit.

Q5 — Item-by-Item Dispositions and Ruling File Path

Item — Subject — Disposition — Governing Conditions & Notes:
(i) Design as frozen (Dec 11, 2026) — STANDS AS FINAL — No structural changes. Enforce pre-fit implementation checks (strict < game_date rim-feature causality, DNP/M>0 conditioning & rung monotonicity, de-vigged witness, 13,105-row panel audit).
(ii) Bars B1–B4 as frozen, including B4 tier meanings — AMEND — Numeric thresholds B1–B4 STAND AS FINAL (zero edits). Amend operational tier execution: (a) B4 >= 0.10 promotes to shadow co-runner requiring dev-frozen w_dev OOS beat + Stage 2 BestBook witness (>= 14 game days, >= 300 settled rungs) + owner sign-off before retiring MOD-29 v2 (0.14); (b) B4 > 0.40 enforces the 6-step leakage quarantine; (c) B1 is explicitly paired with Borrow 1 to flag rim-feature nulls.
(iii) Holdout window (2026-02-01..2026-04-12, graded once) and minimum lined-n 2,500 — STANDS AS FINAL — Aligns exactly with the verified 2025-26 shotdetail bank (GAME_DATE max 2026-04-12), unblocking Track A on the desktop runner. Verify n >= 2,500 strictly on realized settled rows after pre-fit reconciliation of the 13,105 outcome-less rows; require G >= 40 unique games alongside n >= 100 for any shard claim.
(iv) Comb result (mod50-comb, Dec 27, 2026) — AMEND — Pass on adoption STANDS AS FINAL. Reclassify borrows: #1, #3, #4 enter pre-fit via dated amendment; #2 held post-grade/dev-only (MOD-50v2 candidate, zero holdout rescue); #5 rejected as out of scope (hard ban on unlicensed external wingspan sourcing).
(v) Scope limit (shadow blend replacement only; Dec 15 liquidity gate separate and unchanged) — STANDS AS FINAL — Zero standalone execution, zero live reps, zero alteration to MOD-29 v2's current 0.14 shadow status or the Dec 15 liquidity gate.

Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod50-design-review.md so the checker credits it under the standing RUL-YYYYMMDD-<slug>.md convention.

In the same PR, update the MOD-50 registry row to:

Cite ~/workspace/beezy/argon-rulings/RUL-20261231-mod50-design-review.md.

Update row state to AWAITING HEAVY PHASE (NEON DESIGN REVIEW COMPLETE — ROUTED TO DESKTOP RUNNER; PRE-FIT AMENDMENT & PANEL AUDIT PENDING) (not final; no fit or grade claimed).

Record the decoupled Track A (2025-26-complete bank, <= 2026-04-12) vs. Track B (2026-27 shotdetail refresh, forward-only for Stage 2) split and the two-stage B4 retirement protocol directly on the row so the registry and ruling remain strictly aligned.

Settling measurement: The checker confirms ~/workspace/beezy/argon-rulings/RUL-20261231-mod50-design-review.md exists on disk and is cited by MOD-50, and the MOD-50 registry row reflects Track A desktop routing, pre-fit Borrows 1/3/4 amendment status, Borrow 5 rejection, and Stage 2 BestBook confirmation prior to retiring MOD-29 v2 (0.14).
