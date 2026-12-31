# Neon ruling: MOD-45b design review (framework backfill)
# Consult run Dec 31, 2026, 7:13-7:17 AM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: Neon selected as the highest tier offered; Thinking Level High selected; composer showed "Neon High".
# Conversation: https://gemini.google.com/app/e41af5a9f6ca8e3a
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod45b.md
# SAVED VERBATIM BELOW.

Executive Ruling — MOD-45b (td-outlier-rule-2024-extension)

MOD-45b does NOT stand as a confirmed claim today. Demote the registry row immediately from "CLAIM" to PROVISIONAL — RAW-WITNESS ONLY (DE-VIG & RB-REBASE PENDING, OPS-195). Keep the rule strictly shadow-only; zero serving, staking, or weight changes are authorized.

Four defects block closure as written: (1) the headline gain (+0.00762 on 2025) was graded against the vig-inclusive raw median rather than the governing MOD-51 de-vigged witness—where switching witnesses already flipped the whole-2025 served blend from +0.00144 to -0.00050; (2) the 2024 extension is in-sample for the 155-cell blend/recalibration fit and cannot be called a second fold; (3) the graded blend is the retired pre-RB-revert blend, not the served blend; and (4) the historical whole-window median filter and the forward latest-quote filter are different operational definitions, with zero graded forward rows on disk and too few games left in the 2026 season to close forward validation before 2027.

(Provenance note: figures without brackets are traced directly to this consult pack; added thresholds and calendar projections are bracketed as [Neon estimate — basis: ...] per standing packet discipline.)

Q1 — Governing Witness, Claim Status, and Two-Fold Requirement

Governing witness: The de-vigged cross-book consensus (established by MOD-51) governs the claim. The vig-inclusive raw cross-book median is retired as a claim witness and retained only as a lineage reproduction check.

Does the claim stand today? NO. The row may not carry an unqualified "CLAIM" label while its de-vigged-witness status is unknown. MOD-51 confirmed that the raw Yes-only BettingPros median overstates TD probabilities by +3.0 to +5.6pp, creating a 0.00736 nat log-loss gap on whole-2025 (0.37138 raw vs. 0.36402 de-vigged). Because the band-recalibrated model is anchored to realized binary outcomes (effectively de-vigged), blending 0.32 × model + 0.68 × raw_median harvests mechanical vig-subtraction log-loss against the raw median even if the model adds zero true information. On whole-2025, moving from raw to de-vigged flipped the served MOD-45 blend from +0.00144 to -0.00050. Because the 2025 outlier-shard gain (+0.00762) sits right on top of the 0.00736 raw-to-devig wedge, the entire shard gain may be a vig artifact.

Required across both folds before closing?

2025 derivation fold (mandatory historical kill screen): Required. If the 2025 outlier shard fails against the de-vigged witness in OPS-195, kill MOD-45b immediately without waiting for 2024 or forward accrual.

2024 extension fold (conditional diagnostic): Required as a consistency check if two-way prices exist for 2024; if 2024 is Yes-only, apply the frozen MOD-51 vig-adjustment transform and tag the 2024 de-vigged figure explicitly as imputed_devig / descriptive. Even if both 2024 and 2025 clear de-vig, historical folds alone cannot close MOD-45b (see Q2 and Q4).

Buildable Next Step (Amending Witness & Demoting Claim)
Run OPS-195 on the 2025 outlier shard (n=792 / 226 games)—and 2024 (n=766 / 232 games) with native or MOD-51 imputed de-vig—evaluating three paired comparisons against the de-vigged consensus witness (p_devig_med):

Served (post-RB-revert) blend vs. p_devig_med (governing screen);

Legacy pre-revert blend vs. p_devig_med (lineage attribution);

Pure vig-subtraction control: 0.32 × model + 0.68 × p_devig_med vs. p_devig_med, isolating genuine model skill from raw-median vig drag.

Settling Measurement
On 2025 (n >= 100, games >= 40), MOD-45b survives historical screening only if Comparison (1) produces paired ΔLL > 0 with game-clustered 95% bootstrap lo CI > 0.00000 (reps=5000, seed=42; also check reps=1000 parity) and survives Holm step-down across the 3-shard confirmatory family at α = 0.05. If 95% lo CI <= 0.00000 vs. p_devig_med on 2025, close MOD-45b as REJECTED (VIG ARTIFACT).

Q2 — Status of the 2024 Fold and What Counts as Independent Confirmation

2024 fold status: DESCRIPTIVE ONLY — NOT an independent second fold. 2024 is out-of-sample only for the >= 5pp shard filter (derived on 2025). It is directly in-sample for the evaluated probability vector: both the band recalibration (fit on 2024 OOF) and w = 0.32 (selected from a 155-cell joint grid plus recalibration variants compared on 2024) were tuned on 2024 rows. Paired with the unrecorded 2025 threshold search, neither 2024 nor 2025 is an untouched fold for the joint (blend, shard filter) object.

What counts as independent confirmation: An untouched, post-freeze, timestamped evaluation window where neither blend parameters (recalibration, w, RB-revert selection) nor the 0.05 threshold were fit or inspected:

Primary confirmation path: A prospective forward MOD-45a window spanning the 2027 NFL regular season (optionally pooled with live-logged late-2026 rows from Week 18 + Playoffs only if they execute live pre-kickoff under the identical frozen design_fingerprint and code hash).

Conditional alternative (held-back 2026 slice): A retrospective 2026 regular-season replay counts as independent confirmation only if all four hold: (a) 2026 was strictly untouched during MOD-45/45b/51 development and the Dec 11 RB-revert decision; (b) >= 98% of rows carry verified pre-kickoff odds timestamps strictly after the Sunday 90-minute official inactive report (closing the timestamp-arbitrage leakage vector previously flagged on MOD-45); (c) quotes use BestBook latest-quote semantics matching MOD-45a; and (d) native two-way de-vigged consensus prices exist on the tape. If any condition fails, any 2026 replay stays diagnostic only and confirmation waits for 2027 forward accrual.

Buildable Next Step (Rejecting "Second Fold" Status)
Reclassify 2024 in the registry and grade artifact as DESCRIPTIVE_ONLY (in-sample blend / OOS filter) and run a one-time audit script over banked 2026 BestBook archives to test conditions (a)–(d) above.

Settling Measurement
Audit manifest outputs boolean pass/fail on conditions (a)–(d) for 2026 (including exact % of rows with odds_ts > inactive_report_ts and two-way de-vig coverage). If all four pass, pre-register a single-look 2026 lockbox run; if any fails, lock 2027 forward MOD-45a as the sole confirmation window.

Q3 — Carry-Over to the Served Blend After the RB Revert

Ruling: The pre-revert claim does NOT carry to the served blend. Re-base on the served (post-RB-revert) blend before citing MOD-45b anywhere as a property of the served model, and report both (served post-revert as governing; legacy pre-revert as audit lineage only).

Mechanism: On Dec 11, RB rows were reverted to market probability because the 2025 RB shard lost -0.00476 [-0.00856, -0.00117] (n=1,876 / 272 games). Under the served blend, every RB row inside the outlier shard has p_served = p_market and contributes exact 0.00000 paired log-loss difference. Because the RB share inside the n=792 (2025) and n=766 (2024) outlier shards is unrecorded, the served blend's shard gain could be either materially smaller (if RBs carried positive raw-median vig gain inside the outlier slice) or larger (if RBs dragged the shard down).

Required three-line breakdown in the re-based artifact (all vs. de-vigged witness):

Served blend (post-RB-revert), all outlier rows (RB rows at market) — governing metric for the served system;

Served blend, non-RB outlier rows only (active-model subset where p_served != p_market) — checks whether the active non-RB subset independently clears n >= 100 / games >= 40 and lo CI > 0;

Legacy pre-revert blend, all outlier rows — lineage only.

Mandatory disclosure: Because the RB revert was motivated by inspecting 2025, any post-revert lift on 2025 is partially in-sample and must carry that caveat explicitly.

Buildable Next Step (Rejecting Automatic Carry-Over)
Extend the OPS-195 grader with --blend-variant served_post_rb_revert to emit all three rows above plus exact position splits (n_rb, n_non_rb, unique games per split) on 2025 (and 2024 descriptive).

Settling Measurement
OPS-195 JSON verifies n_rb + n_non_rb == 792 (2025) and 766 (2024), reproduces legacy pre-revert vs. raw median (+0.00762) within < 1e-6, and delivers the governing post-revert de-vigged paired ΔLL and 95% clustered CI.

Q4 — What "Claim" Authorizes, Definition Drift, and the Forward Closure Bar

1. What a "Claim" Authorizes

Even if MOD-45b passes OPS-195 (de-vigged + post-RB-revert), a historical probability-shard "claim" authorizes only:

Running, logging, and grading the shadow-only MOD-45a forward card;

Internal research citation strictly scoped as a historical probability signal (shadow-only, non-staking, unconfirmed forward).

It authorizes zero staking, zero live weight changes, and zero public/VIP edge or EV badges. Flat $1 staking failed both folds with opposite signs (-10.8% in 2024, +13.5% in 2025; both CIs crossing zero). Staking promotion requires clearing the separate economic/CLV gate below.

2. Definition Drift (Whole-Window Median vs. Latest Quote)

Ruling: NOT the same rule — MUST be labeled as two distinct operational definitions.

Why: A timestamp-free whole-window per-book median in a Yes-only archive smooths out intraday steam, stale-line duration, and Sunday inactive shocks. The forward MOD-45a card applies an injury screen first and evaluates the latest quote per book on the BestBook tape. Those measure different market phenomena (cross-week dispersion vs. point-in-time stale quotes).

Required naming: Label historical grades MOD-45b-hist-window-median and forward grades MOD-45a-live-latest. Never pool the two definitions in a single test statistic.

3. Forward Closure Bar (Accounting for the Feb 14, 2027 Season End)

From today (Dec 31, 2026) through the Super Bowl (Feb 14, 2027), only 29 NFL games remain (16 Week 18 games + 13 playoff games) [Neon estimate — basis: standard NFL Week 18 + 13-game postseason schedule]. At 3 to 14 qualifiers per full regular-season week, late-2026 will produce roughly 10–30 forward qualifiers [Neon estimate — basis: 1 regular-season week at 3–14 qualifiers plus 13 playoff games at comparable per-game yield]. The 28 qualifiers from Weeks 14–16 carried no logged blend probabilities (forward_predict skipped on memory gate) and are excluded from confirmatory forward grading (retroactive scoring without pre-kickoff logged predictions cannot prove zero lookahead). Therefore, MOD-45b cannot close on forward evidence in the 2026 season—and we will not dilute the confirmatory bar to force a low-power January verdict.

Stage | Window & Sample Floor | Governing Witness & Metric | Pass / Closure Bar | Kill / Stop Trigger
Stage 0: Plumbing & Hygiene (Non-Confirmatory) | 2026 Week 18 + Playoffs (through Feb 14, 2027); all live-flagged rows (~10–30 rows) | Live pipeline audit only (no statistical pass/fail on rule) | 100% of cards run forward_predict live pre-kickoff (zero null blend probs); design_fingerprint & close-snapshot prices logged; >= 98% clean outcome match | Pipeline failure blocks 2027 Week 1 clock start until fixed
Stage 1: Probability Closure (MOD-45a-live-latest) | 2027 NFL Regular Season (plus Stage 0 rows only if identical frozen hash); n >= 150 rows and G >= 50 games [Neon estimate — basis: aligns with comb borrow #3 n=150 settling floor & bounds clustered SE ~0.006–0.008] (hard 2027 season-end read allowed at n >= 100, G >= 40) | De-vigged flag-time consensus (primary) + de-vigged closing consensus (non-reversal check) on BestBook two-way tape | Served (post-RB-revert) blend paired ΔLL vs. de-vigged flag-time consensus > 0 with game-clustered 95% bootstrap lo CI > 0.00000 (reps=5000, seed=42) AND point-estimate ΔLL vs. de-vigged close >= 0.00000 | At n >= 100 (G >= 40), paired ΔLL vs. de-vigged flag-time consensus <= 0.00000 OR 95% hi CI < +0.0020 -> KILL & retire shadow card
Stage 2: Economic / Staking Gate (Separate from Probability Claim) | Same n >= 150 / G >= 50 forward window (or subsequent staked shadow if Stage 1 clears) | Flag-to-close outlier-book Prob CLV + executable flat-stake ROI at logged best-book YES price | Mean outlier-book Prob CLV >= +1.50% (95% lo CI > 0.00%) [Neon estimate — basis: matches standing +1.50% shadow CLV floor] AND realized ROI 95% hi CI > 0% | CLV <= 0.00% or ROI 95% hi CI < 0% at n >= 150 -> probability-only permanently (no staking)

Buildable Next Step (Amending Definition & Fixing Forward Pipeline)
Fix the forward_predict memory gate prior to Week 18 kickoff (Jan 3–4, 2027); stamp rule_def_id = "MOD-45a-live-latest" and a SHA-256 design_fingerprint onto every forward card JSON; and wire a pre-kickoff close-snapshot capture recording p_close_outlier_book and p_close_devig_med.

Settling Measurement
Week 18 forward-card JSON is persisted strictly before kickoff with 0 null blend probabilities, valid design_fingerprint, and post-game outcome + close-snapshot reconciliation >= 98% on all flagged rows.

Q5 — Comb Robustness Table Requirement and Scope

Ruling: CONDITIONAL-MANDATORY (REQUIRED BEFORE CITING MOD-45b ANYWHERE AS A RESULT; NOT REQUIRED BEFORE RUNNING OPS-195).

Sequencing: Do not run the robustness table on the raw median. Execute OPS-195 on the frozen 0.05 rule against the de-vigged witness first. If the frozen rule dies in OPS-195, stop immediately—the robustness table is moot.

Why required upon OPS-195 survival: FACT 3 notes it is unrecorded whether other thresholds were tried on 2025 before fixing 0.05. Without a fixed neighbor grid, we cannot separate a smooth dispersion basin from a single-threshold fluke.

Where graded: Grade separately on 2025 alone (primary diagnostic) AND 2024+2025 combined (secondary diagnostic), using the served (post-RB-revert) blend vs. the de-vigged witness. Do not grade on the combined panel alone—2024's in-sample blend fit could mask a 2025 cliff.

Claim eligibility: All neighbor variants remain STRICTLY DESCRIPTIVE ONLY. No variant may be promoted or swapped in to replace the frozen 0.05 rule on spent data (even with Holm adjustment). Any change to the threshold or reference statistic requires a new registry entry and fresh untouched confirmation.

Locked 6-cell grid (no fishing): Reference statistic ∈ {cross-book median, min of other books} × Gap threshold ∈ {0.03, 0.05 [frozen], 0.07} [Neon estimate — basis: symmetric ±2pp bracket around frozen 5pp gap paired with comb borrow #2 reference split].

Buildable Next Step
Add a --robustness-grid step to the OPS-195 runner (gated on frozen-cell survival) outputting the 6-cell table separately for 2025 and 2024+2025 combined, with every non-frozen cell hardcoded to status = "DESCRIPTIVE_ONLY".

Settling Measurement
Before MOD-45b is cited in any report or packet, the 6-cell table confirms whether 0.05 sits inside a consistent positive basin on 2025 vs. de-vigged consensus (neighbors 0.03 and 0.07 share positive sign rather than bracketing an isolated spike); any cliff or sign flip is appended as a mandatory disclosure caveat.

Q6 — Item-by-Item Dispositions and Row-Amendment Requirement

Item | Subject | Disposition | Governing Reason
(i) | 2025 derivation (n=792, +0.00762) | REOPEN | Arithmetic stands as historical lineage only; "CLAIM" status is reopened pending OPS-195 de-vigged witness and post-RB-revert re-basing.
(ii) | 2024 extension wording ("the rule generalizes to the second fold") | AMEND | Reject wording; 2024 is in-sample for the 155-cell blend/recalibration fit and is descriptive only (OOS for the 5pp filter only).
(iii) | Combined figure (+0.00934, n=1,558) as descriptive only | AMEND | Keep strictly descriptive, adding mandatory tags for mixed in-sample folds, pre-revert blend, and raw-median witness.
(iv) | Honesty flags as complete flag list | AMEND | Incomplete; expand from 2 flags to 6 mandatory flags covering witness, RB revert, definition/timestamp drift, and unrecorded threshold search.
(v) | Comb result (pass on adoption; borrows 1–5 as optional) | AMEND | Pass on adoption STANDS AS FINAL; upgrade borrows #1 and #3 to mandatory, #2 to conditional-mandatory, keep #4 optional and #5 out of scope.
(vi) | Ruling file path & row-text amendment | AMEND | Commit ruling at ~/workspace/beezy/argon-rulings/RUL-20261231-mod45b-design-review.md and amend MOD-45b row text in the same PR before citing.

Item-by-Item Next Steps and Settling Measurements

(i) 2025 Derivation — REOPEN

Next step: Run OPS-195 on 2025 scoring served (post-RB-revert) blend, legacy pre-revert blend, and vig-subtraction control against p_devig_med (per Q1 & Q3).

Settling measurement: Grade JSON reproduces legacy +0.00762 vs. raw median (< 1e-6) and establishes whether served blend vs. p_devig_med clears 95% lo CI > 0 and Holm survival (α = 0.05, family of 3); failure closes MOD-45b as REJECTED (VIG ARTIFACT).

(ii) 2024 Extension Wording — AMEND

Next step: Replace "the rule generalizes to the second fold" in the MOD-45b registry row with: "2024 extension (DESCRIPTIVE ONLY — out-of-sample for the 5pp shard filter only; blend recalibration and w=0.32 were fit on 2024 rows; raw-median witness, pre-RB-revert blend)".

Settling measurement: Registry diff removes all "generalizes to the second fold" / independent-fold phrasing and tags 2024 descriptive_only = true.

(iii) Combined Figure — AMEND

Next step: Retain descriptive_only = true on +0.00934 (n=1,558 / 458 games), attach provenance fields (blend = "pre_rb_revert", witness = "raw_median", folds = "2024_blend_insample + 2025_filter_insample"), and append the served-blend / de-vigged combined descriptive row once OPS-195 runs.

Settling measurement: Both registry row and OPS-195 JSON display explicit blend, witness, and mixed-in-sample tags on every combined figure.

(iv) Honesty Flags — AMEND (Expand 2 → 6 Mandatory Flags)

Next step: Replace the 2-item flag block in the MOD-45b row and grade artifact with all six numbered flags:

(Existing) 2024 is OOS for the shard filter only; band recalibration and w=0.32 (155-cell grid) were fit on 2024 rows.

(Existing) Flat $1 staking at best YES price fails both folds (-10.8% in 2024, +13.5% in 2025; both CIs cross zero)—probability signal only, not staking.

(Added — Witness) Graded against vig-inclusive raw cross-book median (+3.0 to +5.6pp vig inflation per MOD-51); de-vigged witness status unknown until OPS-195 lands.

(Added — RB Revert) Graded on retired pre-RB-revert blend; served blend sets RB rows to market, RB share inside the outlier shard is unmeasured, and the RB revert was motivated on 2025.

(Added — Definition & Timestamp Drift) Historical panel uses timestamp-free whole-window per-book medians (no Sunday 90-minute inactive as-of check possible); forward MOD-45a uses injury-screened latest quotes on BestBook tape (MOD-45a-live-latest).

(Added — Threshold Provenance) Whether outlier gaps other than 0.05 were tested on 2025 before fixing 0.05 is unrecorded.

Settling measurement: All 6 flags appear verbatim in the MOD-45b registry row and pass claims-audit verification with zero omitted load-bearing caveats.

(v) Comb Result — AMEND (Reclassify Borrows 1–5)

Pass on adoption: STANDS AS FINAL.

Borrow #1 (Pre-set pass marks + design_fingerprint): MANDATORY (PRE-RUN). Encode SHA-256 design_fingerprint (hashing blend version, RB-revert flag, witness type, rule definition ID, and threshold) into OPS-195 and MOD-45a grade JSONs. Settling measurement: Next OPS-195 and Week 18 forward grade JSONs emit design_fingerprint, and re-running the 2025 legacy derivation reproduces the exact hash and +0.00762 (< 1e-6).

Borrow #2 (Outlier-definition robustness table): CONDITIONAL-MANDATORY (per Q5). Required after OPS-195 survival before citing MOD-45b anywhere; 6-cell descriptive grid on 2025 and combined vs. de-vigged witness. Settling measurement: 6-cell JSON emitted with all non-frozen cells tagged DESCRIPTIVE_ONLY.

Borrow #3 (Flag-time vs. close price drift on outlier book): MANDATORY ON FORWARD CARD. Wire pre-kickoff close-price capture into MOD-45a before Week 18. Settling measurement: >= 98% of Week 18+ flagged rows carry p_flag_outlier, p_close_outlier, p_flag_devig_med, and p_close_devig_med, settling statistically at n = 150 flagged rows (feeding Q4 Stage 2 CLV).

Borrow #4 (Kalshi exchange TD price as second witness): OPTIONAL / DEFERRED. Log passively only if real Kalshi anytime-TD quotes already exist on the tape; do not build new ingestion or gate MOD-45b on it.

Borrow #5 (Challenger clears 1 SE of fold-to-fold difference): OUT OF SCOPE FOR MOD-45b. A fold-to-fold SE rule is ill-posed with only 1–2 non-independent historical folds; defer to repo-wide governance.

(vi) Ruling File Path & Mandatory Row-Text Amendment — AMEND

Ruling file path: Save this ruling to ~/workspace/beezy/argon-rulings/RUL-20261231-mod45b-design-review.md (matching the checker's directory and RUL-YYYYMMDD-<slug>.md convention).

Row-text amendment required before citing? YES — MANDATORY IN THE SAME COMMIT/PR. Leaving the MOD-45b row silent on the de-vigged witness contradiction, the RB revert, the 2024 blend-fit overlap, and the definition drift while citing this ruling as closing the review would leave the registry contradicting its own cited ruling.

Next step: Commit ~/workspace/beezy/argon-rulings/RUL-20261231-mod45b-design-review.md and amend the MOD-45b row in the same PR to: (1) demote status to PROVISIONAL — RAW-WITNESS ONLY (DE-VIG & RB-REBASE PENDING, OPS-195); (2) apply the Q6(ii)–(iv) text and 6-flag updates; (3) record the MOD-45b-hist-window-median vs. MOD-45a-live-latest definition split; and (4) link the ruling file path.

Settling measurement: The checker confirms ~/workspace/beezy/argon-rulings/RUL-20261231-mod45b-design-review.md exists on disk and is cited by MOD-45b, and the amended MOD-45b row contains zero unqualified "CLAIM" or "generalizes to the second fold" text alongside all 6 honesty flags.
