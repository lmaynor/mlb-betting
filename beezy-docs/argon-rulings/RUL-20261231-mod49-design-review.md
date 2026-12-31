# Neon ruling: MOD-49 design review (framework backfill)
# Consult run Dec 31, 2026, 7:18-7:22 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; mode picker showed "Neon High".
# Conversation: https://gemini.google.com/app/708b13da5f74b7c3
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod49.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-49 (nba-steals-thick)

The Dec 11, 2026 MOD-49 design and locked B1–B5 bars STAND AS FINAL for the heavy phase, subject to a single dated pre-fit preregistration amendment incorporating comb borrows 1–5 (with strict headline-vs-ablation separation) and pre-fit resolution of the two open data items. No fit has run, no grade exists, and the heavy phase remains HELD on the 1.5 GB memory gate (AWAITING HEAVY PHASE (NEON REVIEW COMPLETE), not final).

The architecture directly attacks the incumbent's measured defect—convolving a T2 minutes distribution with a matchup-aware steal-rate leg and per-evidence-tier dispersion leg is the right structural cure for MOD-28's K>=3 priced-slice slope collapse (0.731). Dropping the incumbent's in-holdout walk-forward level layer is confirmed as the right call. Before any heavy-phase fit executes, the team must lock (1) the pre-fit amendment for borrows 1–5, (2) a deterministic join audit resolving active-player mismatches inside the 13,724 outcome-less BettingPros rows, and (3) either a verified causal MIN-07/MIN-08 injury join or an explicit pre-fit declaration proceeding on priors/T2 availability alone.

(Provenance note: figures without brackets trace directly to this consult pack; added operational thresholds are tagged [Neon estimate — basis: ...] per standing labeling discipline.)

Q1 — Design Soundness and Dropping the Incumbent's Level Layer

Ruling: The Dec 11, 2026 design STANDS AS FROZEN for the heavy phase. Dropping the incumbent's in-holdout walk-forward level layer is unequivocally the right call.

Why dropping the walk-forward level layer is correct: An in-holdout rolling level layer absorbs aggregate mean drift game-by-game, which is how MOD-28 achieves pristine population calibration (ECE 0.0040, slope 0.973, bias -0.06pp) while hiding a structural failure on the only slice that matters commercially—K>=3 priced lines (slope 0.731, bias -1.08pp). Priced rows are not a random sample of all player-games; books selectively post steals lines on active rotation players with elevated expected minutes and event rates. A population-wide rolling intercept cannot fix conditional overconfidence on lined players and can actively distort the lined slice when bench/low-minute residuals differ from starter residuals. Freezing a single dev-window Beta calibrator forces the Feb 1 – Apr 13, 2026 holdout (which spans the trade deadline and late-season rest/tanking regimes) to measure true structural generalization rather than adaptive post-hoc level tracking.

Why the three-leg convolution is sound: Replacing point-estimate minutes with a convolved T2 minutes distribution propagates playing-time uncertainty directly into the Negative Binomial count PMF, curing the exact variance underestimation that drags recalibration slope below 0.85 on low-count defensive stats. Splitting opponent turnover propensity by ball-handler concentration and adding a starter/closing overlap proxy introduces genuine pre-game matchup information under the bottom-up doctrine without touching market odds.

Fairness of the paired control: Reproducing MOD-28 v2's shipped form (with its causal walk-forward layer intact) on identical holdout rows makes B3 conservatively harder for MOD-49: MOD-49 must beat the live incumbent without any in-holdout level retuning. That is the right standard.

Two Pre-Fit Implementation Checks (Non-Structural — No Design Reopen):

DNP / zero-minute conditioning on priced rungs: Under sportsbook rules, steals props void on 0-minute DNPs. Verify prior to fitting whether T2's zero-minute mass is conditioned out (P(stl>L∣M>0)) when pricing settled prop rungs; leaving unconditional DNP mass inside a prop CDF systematically under-predicts settled over-rates and induces negative bias on lined rows (resembling MOD-28's -1.08pp bias).

Beta calibrator fit-set scope and rung monotonicity: Confirm in the pre-fit amendment whether the single frozen dev-window Beta calibrator is fit on all dev population rows or dev lined rows (fitting exclusively on population rows dominated by low-minute bench players can mis-anchor the higher-probability K>=3 lined slice). Enforce a runtime assertion that fitted Beta shape parameters satisfy a>0, b>0 so rung probabilities remain strictly monotonic (P(Y>0.5)≥P(Y>1.5)≥P(Y>2.5)) across all rungs.

Q2 — B2 as Headline Bar and Consensus Witness Treatment

Ruling: B2 (K>=3: slope >= 0.85 and |bias| <= 1.25pp, with B1-without-B2 = FAIL) STANDS AS FINAL as the headline bar. Consensus log loss MUST remain witness-only—do NOT add a direct standalone consensus-beat bar.

Why B2 is correctly calibrated (neither impossible nor too loose):

Why it must headline: MOD-28 already clears every population calibration bar. A thick steals model that passes B1 while leaving K>=3 slope at 0.73–0.82 fails the exact engineering reason MOD-49 exists.

Plausibility: Lifting priced-slice slope from 0.731 to >= 0.85 (+0.12 points) is an achievable, non-trivial step from minutes-mixture convolution and matchup rate features, and |bias| <= 1.25pp is well-sized for a 10-week frozen holdout once DNP conditioning and crosswalk hygiene are verified.

Upper-slope safeguard: B1 already enforces the two-sided ceiling (slope in [0.85, 1.15]) on both population and lined rows, preventing an over-compressed model from gaming B2's one-sided >= 0.85 floor. Flag K>=3 slope > 1.15 as a diagnostic warning in the grade report without modifying locked B2.

Why consensus log loss stays witness-only (and why B4 closes the gap):

MOD-49 is built to replace MOD-28 as a blend component, not to beat 18-book consensus standalone. Pure fundamentals models rarely beat sharp multi-book consensus outright (MOD-28 trailed consensus 0.6769 vs. 0.6716 yet earned c* = 0.28, P = 1.000 on n = 17,969). Gating on standalone consensus log loss would falsely kill a strong orthogonal blend signal.

Conversely, B2 + B3 alone would not guarantee usefulness relative to the market, which is precisely why B4 (c* >= 0.15, P >= 0.90, n >= 600) exists. B4 directly measures marginal information value against consensus on the priced slice.

Two mandatory reporting lines inside B4 (preserving the locked bar):

Confirm the consensus witness for B4 (and Borrow 3) is de-vigged cross-book consensus (never vig-inclusive raw consensus, preventing mechanical vig-subtraction artifacts).

Alongside MOD-49's holdout c* (computed identically to MOD-28's benchmark), report reproduced MOD-28's c* on the exact same Feb–Apr 2026 holdout AND out-of-sample paired blend LL using a dev-frozen blend weight c_dev evaluated untouched on holdout (closing the in-sample holdout weight-fitting bias previously flagged on MOD-45).

Q3 — Comb Borrows 1–5: Timing and Variants-Tally Accounting

Ruling: Adopt ALL FIVE borrows BEFORE the heavy phase runs via a single dated pre-fit preregistration amendment. ACCEPT the variants-tally accounting for Borrows 2 and 5, subject to a strict headline-vs-ablation lock preventing holdout rescue.

Locking diagnostics before the fit eliminates post-hoc rationalization—especially for Borrow 3 (diagnosing market bias behind B2) and Borrow 1 (downgrading a game-clustered B3 pass). Split the five borrows into two operational classes in the amendment:

Class A — Grading & Shape Diagnostics: Borrows #1 Player-clustered B3 bootstrap; #3 Blind-under / blind-over & de-vigged market-gap shard; #4 Empirical-bucket vs. parametric NB cross-check on K>=3. Pre-Fit Role: Mandatory report lines locked pre-fit. Variants Tally: 0. Holdout Governance Rule: No change to B1–B5 thresholds. Record PASS-game / FAIL-player if #1 diverges. Construct #4 empirical buckets strictly from fit/dev data (zero holdout label leakage). Compute #3 gap against de-vigged consensus per rung.

Class B — Dev-Tuned Ablation Arms: Borrows #2 Pseudo-minutes tier shrinkage (k tuned by dev CRPS; paired LL stratified by games-played bucket); #5 Per-tier dispersion chosen by dev CRPS. Pre-Fit Role: Labeled secondary ablation arms tuned on dev only. Variants Tally: +1 each (Total tally = 3: Headline + #2 + #5). Holdout Governance Rule: Zero holdout rescue: The Dec 11 preregistered specification remains the sole headline candidate for the B1–B5 verdict. Neither #2 nor #5 may retroactively flip a headline FAIL into a MOD-49 PASS on the spent holdout.

Promotion path for Borrows 2 and 5: Because both are tuned strictly on the dev window (2025-10-21 to 2026-01-31) and frozen before touching holdout, their holdout paired-LL comparisons are clean diagnostics. If Borrow 2 clears both game-clustered and player-clustered LB95 > 0 (especially in the <10 games-played bucket) or Borrow 5 beats the baseline dispersion leg cleanly, promote the winning refinement only as a named pre-registered upgrade (MOD-49v2) whose confirmation is settled on the untouched BestBook forward tape, not by re-declaring victory on the spent holdout.

Tally cap: Lock the variants-tried budget at 3 (Baseline, Borrow 2, Borrow 5). Do not run an unlisted fourth combined arm (#2 + #5) unless explicitly added to the pre-fit amendment before the run (raising the locked tally to 4).

Q4 — Resolution of the Two Data Open Items

(a) Direct MIN-07/MIN-08 Injury Join vs. priors/T2 Fallback

Ruling: NOT a hard precondition. Proceed with a strict two-step fallback protocol locked before any fit runs.

Attempt materialization first (Heavy-Phase Assembly Step 1): Attempt to materialize and load-verify the local MIN-07/MIN-08 injury_state parquet before training. If materialized, verify strict pre-tip point-in-time causality (report timestamp <= pre-tip cutoff; zero retroactive box-score DNP leakage) before any steal-rate feature reads it.

Permitted fallback to priors/T2: Because availability already flows causally into MOD-49 through the verified priors_v2_snapshots (119,217 rows) and t2_minutes_mixture (119,217 rows), failing to materialize the local injury parquet does not block the heavy phase—provided the fallback is frozen in the run manifest before training, tagged availability_source = "priors_t2_only", and recorded as a permanent limitation on the registry row and grade artifact.

No silent holdout re-use: If MOD-49 runs and grades on the holdout under priors_t2_only, adding the direct injury join later constitutes a new model version (MOD-49v2) whose holdout is spent and whose validation must transfer to the BestBook forward tape.

(b) The 13,724 Outcome-Less BettingPros Panel Rows

Ruling: Do NOT blindly drop them. Run a lightweight pre-fit reconciliation audit, resolve deterministic active-player join defects, drop confirmed voids/out-of-window rows explicitly, and FREEZE the rule and panel SHA-256 hash in the preregistration before any fit runs.

Dropping 13,724 of 81,442 rungs (16.85%) without decomposing the cause risks repeating silent crosswalk attrition (diacritics, Jr./Sr./III suffixes, hyphenated names, or UTC-vs-ET late-game date rollovers), which biases the priced slice toward specific rosters and time zones.

Pre-fit deterministic audit (low-RAM join-key script; zero model fit and zero holdout outcome-rate inspection): Decompose all 13,724 unmatched rungs into three mutually exclusive buckets (reported by fit / dev / holdout window):

Bucket 1 — Out-of-window / preseason / post-cutoff: Outside the fit + dev + holdout date boundaries.

Bucket 2 — Confirmed DNP / 0-minute void: Game and player matched cleanly; player logged 0 minutes (voided prop under sportsbook rules).

Bucket 3 — Unresolved active-player crosswalk miss: Team played on date d or d±1 and the player logged >0 minutes under a mismatched name string, alias, or shifted date.

Resolution bar: Resolve all deterministic Bucket 3 name/ID/timezone mismatches (building a reusable player-crosswalk table that will also serve the BestBook forward name-string join) until unresolved active-player join misses sit at <= 1.0% of in-window active lined rows [Neon estimate — basis: matches standing >= 98–99% crosswalk integrity floors across MOD-03 and MOD-44].

Explicit drop rule & pre-fit lock: Drop Bucket 1 (out-of-window), Bucket 2 (confirmed DNP voids), and any residual <= 1.0% unresolvable rows explicitly. Freeze the exact bucket counts, drop filter logic, and SHA-256 hash of the canonical resolved panel in the pre-fit preregistration amendment so both MOD-49 and reproduced MOD-28 train/grade on identical rows.

Q5 — Dispositions, Heavy-Phase Clearance Checklist, and Ruling Path

Item-by-Item Dispositions

(i) Design as frozen Dec 11, 2026 — STANDS AS FINAL — Three-leg convolution and removal of the in-holdout walk-forward level layer are sound; add pre-fit verification of DNP/M>0 conditioning and Beta-calibrator dev scope/monotonicity.

(ii) Bars B1–B5 as locked (including B1-without-B2 = FAIL) — STANDS AS FINAL — B2 enforces the build's core purpose; consensus stays witness-only with B4 guarding marginal value vs. de-vigged consensus (augmented with paired MOD-28 c* and dev-frozen c_dev reporting).

(iii) Holdout window (2026-02-01 to 2026-04-13, graded once) & in-run incumbent reproduction — STANDS AS FINAL — Single-look holdout and paired in-run reproduction of shipped MOD-28 v2 on the identical post-reconciliation canonical panel are sound.

(iv) Comb result (pass on adoption; borrows 1–5 as only outside input) — AMEND — Pass on adoption STANDS AS FINAL; amend timing and governance so all 5 borrows lock pre-fit (Borrows 1, 3, 4 = zero-variant mandatory lines; Borrows 2, 5 = dev-tuned ablations counted in tally = 3, zero holdout rescue).

(v) Heavy phase held on 1.5 GB memory gate, no fit claimed until run — STANDS AS FINAL — No fit or grade exists; row stays non-final until heavy phase clears the memory gate and all pre-fit locks below.

What the Heavy Phase Needs Beyond a Cleared Memory Gate Before Its Grade Can Be Cited

Dated Pre-Fit Preregistration Amendment committed before training: Locks Borrows 1–5 (with the headline-vs-ablation no-rescue rule and variants-tried cap = 3), the dev-row scope of the frozen Beta calibrator, and confirmed DNP / M>0 conditioning behavior on prop rungs.

13,724-Row Reconciliation Manifest & Canonical Panel SHA-256 Lock: Audit table decomposing the 13,724 unmatched rows into Buckets 1–3, Bucket 3 active-player join misses reduced to <= 1.0% [Neon estimate — basis: standing crosswalk hygiene], explicit drop filter locked, and canonical panel SHA-256 recorded in both config and output grade JSON.

Availability-Source Lock (Assembly Step 1): Either load-verified, causally checked MIN-07/MIN-08 injury join OR explicit pre-fit availability_source = "priors_t2_only" flag committed to the run manifest and carried onto the registry row.

Runtime Integrity & Paired-Control Assertions: Programmatic assertions confirming (a) 100% key parity between MOD-49 and reproduced shipped MOD-28 v2 on holdout, (b) zero post-game/future-date leakage across fit/dev/holdout splits, (c) Beta shape parameters a,b>0 with zero rung-monotonicity violations, and (d) de-vigged cross-book consensus used in B4 and Borrow 3.

Complete Single-Look Grade Artifact & Promotion Scope: Emits B1–B5 with exact sample counts and CIs, B3 under both game-clustered and player-clustered bootstraps (PASS-game / FAIL-player if divergent), paired holdout c* (MOD-49 vs. reproduced MOD-28) plus dev-frozen c_dev OOS blend lift, Borrows 3 & 4 diagnostics, full preregistered sharding table (claims restricted to ~100+ settled rows with CI entirely > 0), and the exact variants-tried tally. Clearing all five bars on the BettingPros holdout promotes MOD-49 to historical holdout PASS — forward BestBook tape candidate, not silent live serving until BestBook forward tape (using the verified name-string crosswalk) confirms live transfer.

Ruling File Path and Registry Sync

Save this ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod49-design-review.md so the checker credits it under the standing RUL-YYYYMMDD-<slug>.md convention. In the same PR, update the MOD-49 registry row to cite ~/workspace/beezy/argon-rulings/RUL-20261231-mod49-design-review.md, update the row state to AWAITING HEAVY PHASE (NEON DESIGN REVIEW COMPLETE — HELD ON 1.5 GB MEMORY GATE + PRE-FIT PANEL AUDIT), not final, and record the Q4(a) priors/T2 fallback condition and Q4(b) 13,724-row pre-fit reconciliation precondition directly on the row so the registry and ruling remain fully aligned.
