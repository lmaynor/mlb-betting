# Neon ruling: MOD-53 design review (framework backfill)
# Consult run Dec 31, 2026, 7:37-7:41 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode read "Neon High".
# Conversation: https://gemini.google.com/app/47a7393be9dd85bb
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod53.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-53 (nfl-first-td-thick)

The Dec 12, 2026 MOD-53 v1 dev grade (DEV GATE FAILED on slope 1.277; real signal over uniform base +0.00816; clear standalone loss to the de-vigged market -0.00964; dev-frozen blend weight w* = 0.00; 2025 holdout SEALED) STANDS AS FINAL as v1's verdict, with five binding amendments governing the defect diagnosis, refinement sequence, calibration hygiene, and holdout route:

1. Defect sign correction: Under standard logistic recalibration, slope 1.277 (> 1.15) indicates underconfidence / compression (predicted probabilities too flat), not overconfident spread—confirm axis orientation in code and run zero-variant read-only diagnostics (Comb Borrow 2 OTHER-mass/join audit plus a stage-by-stage Stage A vs. Stage B decomposition) before any refit.

2. Ban dev-fit recalibration re-gated on dev: Strike "dev-fit Platt/band recalibration of the share stage, re-gated on dev" from the named refinement list—fitting a calibrator in-sample on 2023–2024 dev and grading on those same rows destroys calibration validity. Any post-hoc Stage B recalibrator must be fit strictly out-of-sample (on fit seasons or prior expanding folds).

3. Adopt Comb Borrow 1 as primary Stage B structural refinement (+1 variant): Sequence model changes upstream-first: Stage-A reparameterization (+1) → Borrow 1 volume-weighted carries+targets Stage B share (+1, gated on its frozen conditional settling test) → out-of-sample Stage B recalibration (+1 only if still needed), with variants_tried <= 5 hard-capped on spent 2023–2024 dev.

4. Re-opening the gate requires market signal, not bare calibration recovery: Passing the frozen calibration gate on spent 2023–2024 dev alone will not open a holdout; a refined champion must also show causal out-of-sample blend signal (w_OOS >= 0.05 with paired blend LB95 > 0) or a standalone market beat.

5. Reading (a) governs the 2025 holdout: The frozen 5,000-row floor stands without retroactive waiver. Keep the 4,526-row / 238-game 2025 panel strictly sealed and permanently ineligible as a standalone claim holdout; any future claim requires a fresh sealed forward window under a prospectively amended game/date-anchored winner-market floor.

Nothing is served or staked on this family; 2025 stays sealed; no new grade, refit, or post-toss live repricing build is triggered by this review; and the missing branch/PR push to beezy-ops/mod-53-nfl-first-td remains an operational parent item outside this ruling.

(Provenance note: unlabeled figures trace directly to the MOD-53 consult pack; added operational thresholds are bracketed as [Neon estimate — basis: ...] per standing labeling discipline.)

Q1 — Stage Ownership of the Slope Failure, Execution Order, and Re-Open Bar

1. Premise Correction: Slope 1.277 Is Compression, Not Overconfident Spread

Under the workspace's standard Cox/logistic calibration regression (logit P(y=1) = α + β logit(p̂)), a slope of 1.277 (β > 1) means compression / underconfidence—realized outcome log-odds vary more steeply than predicted log-odds (matching MOD-51 Arm B's 1.303 compression failure), whereas overconfident spread produces β < 1 (e.g., MOD-52's 0.734 or MOD-28's 0.731). Confirm in mod-53-nfl-first-td that the slope grader uses this standard axis orientation during Step 1b below.

2. Which Stage Owns the 1.277 Slope?

Ownership cannot be assigned from the aggregate numbers alone, because all three components interact multiplicatively (p_i = P(team first) × P(offense scores it) × s_i):

Stage B (Conditional Scorer Share) is the primary structural suspect for compression (β > 1): In a winner market averaging ~18.4 graded candidates/game on dev (8,675 / 472), pre-game Stage A probabilities cluster narrowly around 0.50 (because the coin toss is unknowable pre-game), whereas Stage B player shares span an order of magnitude from fringe pass-catchers to workhorse RBs. Shrunk sparse TD counts (TDs + 0.5 × Q1 TDs, shrunk) pull top scorers downward and tail candidates upward, compressing predicted logits toward the ~0.045–0.054 mean rate.

Stage A (+4.31 collinear opponent-concession coefficient) is an out-of-sample variance/noise defect: Collinear sign-canceling coefficients inject noise into P(team first), directly inflating log loss. Noisy predictors typically attenuate slope downward (β < 1), meaning Stage A's noise may actually be masking even stronger compression inside Stage B—or distorting game-level separation against the market.

OTHER-bucket mass / non-offense TD gap is a hidden scale distortion: On a ~5% base rate, an ECE of 0.00306 looks tiny only because probabilities are near zero; a -0.31pp bias is a ~6%–7% relative level miss (-0.0031 / 0.045 to -0.0031 / 0.054). If our OTHER bucket mis-allocates defense/special-teams/non-skill first TDs (the comb's 5.2% claim) or absorbs name-string join misses, every lined candidate's probability is multiplicatively mis-scaled, twisting both intercept and upper-tail slope.

3. Governing Execution Order (Zero-Variant Diagnostics First, Then Upstream-First Modeling)

Run the work strictly in this order—do not spend a dev variant before Step 1 completes:

Step 1a (0 variants — Data & Accounting Check): Comb Borrow 2 (OTHER Mass Check) + OTHER-Bucket Join Audit.

Compute directly from nflverse PBP on fit (2021–2022) and dev (2023–2024): (i) realized first-TD share by defense, special teams, and non-skill players vs. the comb's 5.2% benchmark (94.8% offense); (ii) realized first-TD share by unlined offensive players; and (iii) name-string join attrition (critical given the verified winner-market trap where player_id is constant per event and candidate keys are side-name strings only).

Compare total realized non-candidate first-TD share against the causal-coverage mass assigned to our OTHER bucket. Patch any pure join/string-matching bug before modeling (logged as a data fix, not a model variant).

Step 1b (0 variants — Read-Only Stage Decomposition on Existing v1 Dev Predictions):

Stage A standalone (472 dev games): Grade P(team scores first) against realized team-first-TD outcome—report logistic calibration slope, ECE, bias, and LL vs. 0.50 coin-flip baseline and vs. de-vigged team-summed market probability (Σ_i∈team p_mkt,i).

Stage B standalone (conditional on teams scoring an offensive first TD): Grade conditional candidate share s_i—report conditional multinomial/binary LL and conditional logistic slope.

Verify slope regression axis orientation in code.

Step 2 (+1 variant — First Model Change): Stage-A Reparameterization.

Fix the +4.31 collinearity upstream first (orthogonalized team differentials or L2/Ridge regularization tuned strictly via fit-season CV on 2021–2022) so Stage B and downstream calibration never absorb Stage A collinear noise.

Step 3 (+1 variant — Second Model Change): Comb Borrow 1 (Volume-Weighted Stage B Share) + Explicit Fit-Season Non-Offense Factor (if Step 1a flags a gap > 1.0pp [Neon estimate — basis: ~20% of the ~5% non-offense TD mass]).

Because Stage B is graded conditionally on the first-TD team, run Borrow 1's conditional settling test independently first; keep only if its game-date-clustered 95% CI strictly excludes zero, then combine with reparameterized Stage A for the joint dev re-gate.

Step 4 (+1 variant — Conditional Only): Out-of-Sample Stage B Platt/Temperature Recalibration.

Run only if Step 2 + Step 3 leave dev slope outside [0.85, 1.15], and fit the calibrator strictly out-of-sample (on 2021–2022 fit OOF or causal expanding prior folds—never in-sample on the 2023–2024 dev rows being gated).

Step 5 (Deferred / Conditional): Injury-Bank Teammate-Out Reallocation.

Hold behind Steps 1–4. Do not build an injury join until a cheap read-only box-score/active-roster ceiling check (same two-phase screen ruled on MOD-52) proves teammate-out reallocation can move conditional Stage B dev LL meaningfully toward the market.

4. What Dev Result Re-Opens the Gate Question?

Fixing slope from 1.277 into [0.85, 1.15] alone does not re-open a holdout or claim path when v1 trails the market standalone by -0.00964 [-0.01159, -0.00775] with w* = 0.00. Re-opening the gate question on spent 2023–2024 dev requires clearing both legs simultaneously on a single frozen candidate:

Leg A (Frozen Calibration Gate — strictly OOS): Dev slope ∈ [0.85, 1.15], ECE ≤ 0.020, CDF green, plus |bias| ≤ 0.25pp [Neon estimate — basis: caps relative level error below ~5% on a ~5% mean probability market, improving on v1's -0.31pp].

Leg B (Market-Contact Signal Bar): Either (i) causal OOS blend weight w_OOS ≥ 0.05 (fit strictly on fit/prior fold, never in-sample on dev) achieving paired dev blend LL gain vs. de-vigged market > 0 with game-date-clustered 95% LB95 > 0.00000 [Neon estimate — basis: matches standing OOS blend-signal floor in MOD-51/MOD-52], or (ii) standalone paired dev LL gain vs. market > 0 with LB95 > 0.00000.

Stop classification: If a refined candidate clears Leg A while failing Leg B (w_OOS < 0.05 or blend LB95 ≤ 0), classify it as CALIBRATION REPAIRED — NO DEV MARKET SIGNAL and halt pre-game iteration rather than opening any holdout.

Buildable next step: Write a zero-refit diagnostic script executing Step 1a (nflverse PBP defense/ST/unlined first-TD share vs. OTHER bucket mass + name-string join audit) and Step 1b (Stage A standalone and Stage B conditional slope/ECE/LL decomposition + slope-axis assertion) on 2021–2022 fit and 2023–2024 dev.
Settling measurement: Diagnostic JSON confirms slope axis orientation, quantifies any OTHER-mass gap (percentage points) and name-string join miss rate (<= 1.0% target on active scoring players [Neon estimate — basis: standing crosswalk hygiene floor]), and isolates exact Stage A vs. Stage B slopes before any Step 2 model fit runs.

Q2 — Comb Borrow 1 Classification, Multiplicity Ledger, and Spent-Dev Re-Gate

Ruling: ADOPT Comb Borrow 1 (volume-weighted carries+targets share blended with TD share, fit-season floor) as the Stage B structural refinement of record—replacing dev-fit post-hoc recalibration as the primary Stage B step—AND count it explicitly as a new variant (+1) on the variants_tried ledger. Retain the frozen dev gate (slope [0.85, 1.15], ECE <= 0.02, CDF green) on 2023–2024 as Gate 1, explicitly tagged as a multiply-spent dev window paired with Q1's Leg B OOS blend-signal bar.

Inside the refinement workstream, NOT free of multiplicity:

Structurally, Borrow 1 belongs in the Stage B refinement slot because it directly targets the over-shrunk TD-only share defect using verified internal nflverse PBP data (reimplemented cleanly from the idea only, respecting the unlicensed status of ethanlee1276/App and excluding its market-implied team stage).

Statistically, it adds new causal features (season-to-date carries+targets share with prior season at half weight) and fit-season tuning knobs (blend weight and probability floor). It must carry a +1 count on the multiple-testing ledger.

Hardening Borrow 1's Frozen Settling Test:

Keep the comb's settling test intact: fit blend weight and floor strictly on 2021–2022 (zero dev peeking), score conditional team-first-TD player log loss on 2023–2024 dev paired against v1 Stage B on identical games with game-date-clustered 95% CIs, one variant at a time, keep only if the 95% CI strictly excludes zero.

Add two sanity checks to the same artifact: (i) conditional Stage B calibration slope must move toward 1.00 (or remain inside [0.85, 1.15]), and (ii) if Step 1a found a non-offense first-TD mass gap, apply the explicit fit-season P(offense scores it) multiplier cleanly rather than hiding it in the player-share floor.

Eliminating In-Sample Calibration Leakage in the Row's Named Refinement:

The row currently lists "dev-fit Platt/band recalibration of the share stage, re-gated on dev." AMEND AND BAN THIS. Fitting Platt or band maps on 2023–2024 dev and evaluating the dev calibration gate on those same rows guarantees an artificial ~1.00 dev slope that does not transfer (the exact artifact diagnosed on MOD-52). Any recalibration tested on 2023–2024 dev must be fit strictly on 2021–2022 OOF (or causally on 2021–2023 to score 2024 with expanding folds).

Spent-Dev Multiplicity Budget (2023–2024):

Baseline: variants_tried = 1 (v1, Dec 12, 2026).

Zero-cost: Step 1a (Borrow 2 + join audit) and Step 1b (stage decomposition) = +0.

Counted variants: Stage-A reparameterization = +1; Borrow 1 Stage B volume share = +1; OOS Stage B Platt/temperature recalibration (if triggered) = +1; teammate-out reallocation (if ever built) = +1.

Hard family cap: variants_tried <= 5 on the spent 2023–2024 dev window [Neon estimate — basis: matches MOD-51's spent-dev multiplicity cap to prevent post-hoc overfitting across a 2-season / 472-game dev panel].

Re-Gate Governance on Multiply-Spent 2023–2024 Dev:

Retain the exact frozen dev gate (slope [0.85, 1.15], ECE <= 0.02, CDF green) for apples-to-apples continuity, plus Q1's Leg B (w_OOS >= 0.05 with paired blend LB95 > 0 or standalone beat).

Clearing this spent-dev re-gate yields SPENT-DEV PASS (FORWARD HOLDOUT CANDIDATE) only—never a claim—and must report the exact variants_tried tally alongside every dev metric.

Buildable next step: Update the MOD-53 refinement spec to (i) replace "dev-fit Platt/band recalibration" with "fit/prior-fold OOS recalibration (conditional on Stage A + Borrow 1)", (ii) register Borrow 1's conditional settling test and variants_tried counter (baseline = 1, cap <= 5), and (iii) require causal prior-fold w_OOS in the re-gate grader.
Settling measurement: Grade artifacts emit variants_tried, calibrator_fit_window (asserting zero overlap with graded dev rows), conditional Borrow 1 paired ΔLL with game-date-clustered 95% CI, and causal w_OOS paired blend ΔLL vs. de-vigged market.

Q3 — The Sealed 2025 Holdout Under Its 5,000-Row Floor

Ruling: Reading (a) GOVERNS for the frozen 2025 holdout—the 5,000-row floor stands with zero retroactive waiver, so 2025 (4,526 rows / 238 games) can never decide a claim for this family. Adopt Reading (c)'s statistical diagnosis prospectively ONLY, anchoring future holdout preregistrations (2026+ / 2027) on games and game dates rather than candidate row counts alone.

Why (a) Governs Over (b) (Zero Retroactive Floor Waivers):

Re-reading a frozen 5,000-row claim floor onto games (238 games) after observing that the sealed panel holds 4,526 rows (474 rows short) violates preregistration discipline—the same bright line enforced on MOD-51's 128-row shortfall (2,372 vs. 2,500). Even when holdout metrics are untouched, relaxing a frozen floor after reading the panel size erodes governance across all families.

Practically, v1 already failed the dev gate (1.277, w* = 0.00), so there is zero scientific reason to bend a frozen rule for an under-floor historical season.

Why (c) Is Scientifically Right—and How It Enters Prospectively:

In a winner market where exactly one candidate wins per game across ~18–33 candidates, rows within a game are strongly dependent (sum(y) = 1). Independent statistical power scales with games and game-date clusters, not raw candidate rows (dev averaged 18.38 rows/game; sealed 2025 averaged 19.02 rows/game—so 5,000 rows sat precariously above a single regular season's ~4,500–4,800 candidate yield).

Prospective Floor for the Fresh Sealed Claim Window (v2 preregistration, pre-committed before any holdout touch): G >= 200 distinct NFL games across >= 45 distinct game dates AND n >= 3,500 candidate rows [Neon estimate — basis: anchors power to a full NFL season of independent game-date clusters while preventing book-menu expansion or contraction from artificially passing or failing a winner-market row floor].

Exact Claim Route and Permanent Status of 2025:

Claim route: Step 1 zero-variant diagnostics → refinement (Steps 2–4, variants_tried <= 5) → spent-dev re-gate (Leg A calibration + Leg B OOS blend signal) → fresh sealed forward claim window (under the prospective G >= 200 / >= 45 dates / n >= 3,500 floor).

Fresh window eligibility check (2026 vs. 2027): Note that FACT 1 records BettingPros market_id 66 already loaded through 2026-11-26. The 2026 NFL season may serve as the fresh sealed claim window only if (i) zero 2026 rows were ever graded, inspected for features/hyperparameters, or used in any audit beyond raw panel row counts, (ii) full-season 2026 (through Week 18) is verified complete at G >= 200 games / >= 45 dates, and (iii) the v2 champion is frozen by SHA-256 before 2026 is touched. Otherwise (or preferably for live-tape parity on BestBook's player_first_td feed), settle the formal claim strictly forward on the 2027 NFL season.

Permanent status of 2025 (4,526 rows / 238 games):

Permanently ineligible for any claim (unless non-selective backfill of missing 2025 games were ever to occur under a pre-registered audit, which is unnecessary given 2026/2027 availability).

Keep strictly sealed now and throughout all dev refinements. Never unseal 2025 for v1, failed variants, or tuning.

Bounded future role (optional single-use transfer check, not mandatory): Once—and only once—a single frozen champion clears the spent-dev re-gate (Legs A + B), the owner may either leave 2025 permanently sealed or unseal it exactly once strictly as a non-claim, zero-tuning OOS transfer check (catching a dev-to-OOS slope collapse before committing a full forward season). Regardless of that check's outcome, 2025 can never grant a claim or authorize parameter changes.

Buildable next step: Lock the prospective winner-market claim floor (G >= 200 games, >= 45 game dates, n >= 3,500 rows) into the MOD-53 v2 preregistration template, verify whether 2026 BP/BestBook rows remain strictly zero-touch, and tag the sealed 2025 parquet permanently CLAIM_INELIGIBLE_UNDER_5000_FLOOR.
Settling measurement: Registry row and preregistration manifest explicitly mark 2025 as SEALED / CLAIM-INELIGIBLE (4,526 < 5,000) and define the exact untouched forward window (2026 verified zero-touch or 2027 forward BestBook tape) before any v2 champion is promoted out of spent dev.

Q4 — Is w* = 0.00 the Honest Summary of v1, or Is a Shard Read Owed First?

Ruling: w* = 0.00 IS the honest, binding summary of v1. The absence of a recorded shard table does not suspend or soften v1's verdict—v1's +0.00816 signal over uniform base does not survive contact with the de-vigged market (-0.00964 standalone, w* = 0.00 even in-sample on dev). However, amend grading output hygiene so every dev and holdout run explicitly emits the preregistered shard diagnostic table (or logs "0 shard leads / 0 shard claims evaluated").

Why w* = 0.00 Closes v1 Honestly:

Look at the magnitude gap: v1 beats a flat uniform baseline by +0.00816 [+0.00682, +0.00964], yet loses to the de-vigged market by -0.00964 [-0.01159, -0.00775]—meaning the market beats uniform base by +0.01780 nats, more than double v1's information content.

When even an in-sample optimal blend weight on 8,675 dev rows (472 games) hits the exact lower boundary w* = 0.00, v1 adds zero orthogonal information beyond market consensus anywhere at the global level.

Why Shard Reporting Does Not Rescue v1:

Gate hierarchy: v1 failed the global dev calibration gate (slope 1.277), keeping holdout sealed. Dev shards cannot generate a claim under the frozen protocol (n >= 100, >= 40 games, interval > 0 with Holm applies to a gate-passing holdout claim; on dev, shards are diagnostic leads only).

Anti-mining discipline: Hunting for a positive sub-slice inside a model that loses globally by -0.00964 and draws w* = 0.00 would risk mistaking Holm-marginal dev noise for an edge.

Mandatory Hygiene Amendment (Eliminating Silent Omissions):

Because the row records no shard output at all, readers cannot tell whether shards were evaluated with zero survivors or simply skipped.

Amendment: During Step 1b (read-only v1 diagnostic pass) and on all future v2 dev/holdout runs, require the grader to emit a fixed preregistered shard table (e.g., position group RB / WR / TE / QB, market implied-probability tier, home/away or favorite/underdog) with n, G, dates, paired standalone and blend ΔLL (game-date-clustered 95% CIs), and Holm-adjusted p-values—logging "0 dev shard leads" explicitly when none clear. For v1, any surviving dev shard is logged strictly as a diagnostic hypothesis for v2, never as a claim or override of w* = 0.00.

Buildable next step: Add the fixed preregistered shard-table emitter (with explicit zero-survivor logging and Holm adjustment) to the Step 1b read-only diagnostic script and the v2 grader.
Settling measurement: Step 1b JSON logs the complete v1 dev shard table (or explicit "0 dev shard leads" summary) without altering v1's DEV GATE FAILED / w* = 0.00 verdict.

Q5 — Item-by-Item Dispositions and Ruling File Path

Item | Subject | Disposition | Governing Conditions & Notes
(i) | Dev grade (slope 1.277 FAIL; signal over base +0.00816; loss to market -0.00964; w* = 0.00) | AMEND | Numeric grade and DEV GATE FAILED / w* = 0.00 verdict STAND AS FINAL. Amend defect text to clarify slope 1.277 is compression/underconfidence under standard logistic recalibration (verify axis in Step 1b) and attach explicit shard-null logging per Q4.
(ii) | Named refinement list as amended by Q1/Q2 (Stage-A reparameterization, share-stage recalibration, OTHER-bucket join audit, teammate-out reallocation) | AMEND | Reorder strictly: (1) zero-variant Step 1a/1b diagnostics (Borrow 2 OTHER-mass + join audit + Stage A/B decomposition); (2) Stage-A reparameterization (+1); (3) Comb Borrow 1 carries+targets Stage B share (+1, gated on conditional settling test); (4) strictly OOS Stage B Platt/temperature recalibration (+1 only if slope still misses—ban dev-fit recalibration re-gated on dev); (5) teammate-out reallocation last behind a cheap ceiling screen. Enforce variants_tried <= 5 cap and Q1 Leg B OOS blend-signal bar.
(iii) | Holdout status (sealed; subject to Q3) | AMEND | SEALED status STANDS AS FINAL. Amend lifecycle per Q3 Reading (a): 2025 (4,526 < 5,000) is permanently ineligible as a standalone claim holdout (kept sealed through all dev work; at most one non-claim, zero-tuning transfer check only after a frozen champion clears spent-dev Legs A + B). Future claims require a fresh sealed forward window under the prospective winner-market floor (G >= 200 games, >= 45 dates, n >= 3,500 rows).
(iv) | Comb result (mod53-comb, Dec 27, 2026: pass on adoption; borrows 1–4) | AMEND | Pass on adoption, Borrow 3 (no Stage B weather, banked negative), and Borrow 4 (post-toss live repricing parked for owner) STAND AS FINAL. Operationalize Borrow 2 (OTHER mass check) as mandatory zero-variant Step 1a precondition and Borrow 1 (volume-weighted Stage B share) as the primary counted Stage B structural refinement (+1 variant).
(v) | Two recorded corrections (2019–2020 PBP bank exists, fit window unchanged; coin-toss folded into Stage A, realized first possession never used) | STANDS AS FINAL | Both corrections are verified, causally clean, and comb-supported. Fit window stays 2021–2022 (BP panel begins Sep 2021); 2019–2020 PBP may serve strictly as causal prior history for early-2021 shrinkage if needed without altering the graded fit panel. Realized first possession remains permanently banned.

Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod53-design-review.md so the checker credits it under the standing RUL-YYYYMMDD-<slug>.md convention.

When syncing the MOD-53 registry row (bundled with or alongside the parent's owed branch/PR route to beezy-ops/mod-53-nfl-first-td):

Cite ~/workspace/beezy/argon-rulings/RUL-20261231-mod53-design-review.md directly on the MOD-53 row.

Replace "AWAITING NEON REVIEW, not final" with DEV GATE FAILED (v1 FINAL — NEON DESIGN REVIEW COMPLETE; 2025 HOLDOUT SEALED & CLAIM-INELIGIBLE; STEP 1 DIAGNOSTICS QUEUED).

Record directly on the row: (a) Q1's slope-direction correction (1.277 compression check) and strict Step 1a/1b → Stage A → Borrow 1 → OOS recalibration sequence, (b) the explicit ban on dev-fit recalibration re-gated on dev, (c) variants_tried = 1 baseline (cap <= 5) and the Leg B OOS blend-signal re-open bar, and (d) Q3's permanent claim-ineligibility of 2025 (4,526 < 5,000) plus the prospective game/date floor for the fresh forward window.

Settling measurement: The checker verifies ~/workspace/beezy/argon-rulings/RUL-20261231-mod53-design-review.md exists on disk and is cited by MOD-53; no v2 refit executes before the Step 1a (Borrow 2 OTHER-mass + join audit) and Step 1b (Stage A/B decomposition + v1 shard table) diagnostic JSON lands; no recalibrator is fit in-sample on graded dev rows; and the 2025 holdout remains untouched throughout all dev refinement work.
