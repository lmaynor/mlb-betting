Provenance: Gemini web UI, "Neon Consult Pack" conversation, model Neon High, thinking level High, "Beezy.FYI" NotebookLM notebook attached; consult run Dec 28, 2026, 00:41-00:45 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod03-neon-pack.md (branch beezy-ops/sonnet-neon-pack-mod03). Formulas in the original render in math notation; the text below transcribes them in plain text with identical values and bounds.

---

Neon Design Review Ruling: MOD-03 Phase 3 Builds (NBA Combo Joint Model & Measurement Plumbing)

Date: December 27, 2026

Registry target: MOD-03 (Phase 3 builds; OWED-NEON)

Scope & non-authorization notice: This ruling closes the owed Neon design review on MOD-03, establishes the single unified earn-back bar for NBA combos, and sets dispositions for every MOD-03 sub-item. Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler unpause, new build, or live order. The combos block, the points/combos live-probability ban, and the current serving table stay untouched until Luc explicitly authorizes action.

Question 1: Design Review Disposition

Ruling: REJECT MOD-03e as built ("DO NOT REPORT FINAL; SUPERSEDED-DEFECTIVE"). Close MOD-03's owed Neon review pass with this rejection rather than running a passing review on MOD-36/MOD-37 or holding MOD-03 open for a future build.

Why MOD-03e as built fails review: MOD-36 (Dec 3) demonstrated that MOD-03e's shipped PRA headline (-0.00166 +/- 0.00049 LL vs panel) rested on a box-score pool leak worth +0.00294 LL/row on dev (roughly twice the headline), and that m3 shrinkage cancels identically in renormalization (a structural no-op). Even before the leak fix, MOD-03e failed its own PRA slope bar (0.812). Reviewing MOD-03e as a valid design is therefore closed with a hard reject.

Why MOD-36 / MOD-37 / OPS-72 cannot take the passing review today: Its artifacts are not on git, PR #401 is unmerged, nba-pra-pricing is paused and pricing uncorrected, and MOD-36/MOD-37 remain BELOW BAR on B1 (+0.00061 +/- 0.00035 vs +0.0008) and B3 (slope 0.008 to 0.631). Any future passing design review belongs on the successor row (MOD-36/MOD-37 once B3 is structurally fixed and committed to git, or a newly registered combo build), not backfilled onto MOD-03.

Artifact the MOD-03 row must cite: Cite beezy-ops/mod03e/BUILD-REPORT.md paired explicitly with this ruling (beezy-docs/argon-rulings/2026-12-27-mod03-phase3-design-review-NEON-RULING.md), recording the design review outcome as Reviewed and Rejected as Final (box-score pool leak + m3 no-op + slope failure; superseded by MOD-36/MOD-37/OPS-72).

Checker caveat (comb half): This ruling satisfies the Neon half of MOD-03 only. Because check_framework.py is not on git and may have credited the comb half on a "REPORT.md" substring match against mod03e/BUILD-REPORT.md, verify the comb requirement on the VM before assuming MOD-03 flips cleanly to OK.

Question 2: Which Candidate May Earn Weight Back (and PR / PA / RA Scope)

Ruling: NONE of the four candidates on the record is eligible to earn weight back. A clean, frozen, git-committed successor candidate must be registered and graded before any combo weight returns or the Dec 27 RFQ combos block lifts.

Disposition of candidates on the record:

1. mod03_joint_v1: Permanently gate-killed across all four families (raw slopes -0.227 to -0.011, raw LL 0.7093 to 0.7231 vs market 0.6893 to 0.6950). Disqualified.

2. MOD-03e: PRA-only, leaked box-score pool (+0.00294 LL/row), m3 no-op, failed slope (0.812). Disqualified.

3. MOD-36 / MOD-37 / nba-pra-pricing (OPS-72): Pregame-pool repaired, PRA-only, but currently BELOW BAR on B1 and B3, unmerged (PR #401), and missing git artifacts. Disqualified in its current state; only a subsequent frozen, git-committed revision that repairs the B3 slope defect can become a candidate.

4. MOD-04 (g) copula sidecar: Emitted 0 rows; G1 excluded 1,149 of 1,149 scored player-games due to split-half PIT failure (slopes near 0, ECE 0.063 to 0.093). Disqualified.

Registration requirement: Register the eligible candidate explicitly (either as the final frozen iteration in the MOD-36/MOD-37 lineage with committed artifacts on git, or as a clean new build ID such as MOD-CMB-v2 per RUL-20261201-B) before running the earn-back test. No candidate whose artifacts live only on the VM may earn weight.

PR, PA, and RA cannot ride a PRA-only candidate: No. Each combo family (pra, pr, pa, ra) has distinct variance, skewness, zero-inflation, and pairwise component correlation (points-rebounds for frontcourt players behaves differently from points-assists for guards and rebounds-assists). A PRA-only candidate can lift the block for PRA only. pr, pa, and ra each require an explicit joint distribution (either separate family builds or a multi-output joint model that emits all four sums) and must clear the Question 3 bar independently per family.

Question 3: One Unified Earn-Back Bar, Measurability, and the Degenerate c = 0 Case

Ruling: Replace all prior conflicting combo bars (RUL-20261124, MOD-03e brief, RUL-20261201 Tier 2, RUL-20261201-B Market 8) with the single two-stage, two-track earn-back bar below. Retire raw 10-bin ECE < 0.03 at n in [500, 800] as mathematically unmeasurable, and hard-fail any candidate whose dev-frozen blend weight is degenerate (c_f < 0.05).

Why the Prior Bars Break Statistically

1. Degenerate c = 0 trap: When a candidate freezes at c_f = 0.0 (as happened on pra, pr, and pa in mod03_joint_v1), p_blend == p_market up to floating-point rounding (1e-18). Grading p_blend on paired LL or ECE then grades the market against itself.

2. Finite-sample ECE floor: For a perfectly calibrated binary predictor at p = 0.50, expected B-bin raw ECE has a non-zero finite-sample bias floor of roughly: E[ECE_null] ≈ (2/pi) * sqrt(0.25 / (n/B)) ≈ 0.399 / sqrt(n/B). At n = 600 with B = 10 bins (m = 60/bin), a perfect oracle averages raw ECE 0.0515 (and at n = 800, B = 10, 0.0446). That is why the market itself scored ECE 0.064 to 0.095 at n = 551 to 661 in mod03-combo-joint-results.json. Requiring raw 10-bin ECE < 0.03 at n = 500 to 800 cannot distinguish a calibrated candidate from the market.

3. Slope band width vs. sample size: At n = 800, the standard error of logistic calibration slope b is roughly 0.13 to 0.20, so [0.88, 1.12] fails a perfectly calibrated model more than a third of the time by pure sampling noise. Therefore [0.80, 1.15] governs (retiring both [0.75, 1.33] as too loose and [0.88, 1.12] as over-tight for n = 800).

The Single Standing Earn-Back Bar (Per Combo Family)

Pre-conditions (fail-closed before grading):
- Strict pregame-only feature pool (verified by post-tip garble-leakage test; zero box-score pool inputs).
- Code, feature pipeline, and calibration maps committed to git and frozen prior to the holdout/forward window.
- Constituent marginals used inside the joint model must each satisfy standalone calibration on the same pregame pool (slope [0.80, 1.15], |bias| ≤ 1.5pp, dECE ≤ 0.025).

Stage A: Offline Walk-Forward Frozen Holdout (n ≥ 2,000 all-rows graded lines, untouched season/split)
Grade Track 1 (Standalone Candidate, p_cand) and Track 2 (Dev-Frozen Blend, p_blend) separately:

1. Track 1 (Standalone Candidate, p_cand):
- Calibration slope: b_cand in [0.80, 1.15].
- Level bias: Overall |mean p_cand − mean y| ≤ 0.015 (1.5pp), AND every rung band (low / mid / high) within ±0.030 (3.0pp) (explicitly preventing MOD-36's -10.1pp low-rung failure).
- Joint variance ratio: kappa_family in [0.92, 1.08] (replacing v1's 0.68 to 0.78 over-dispersed variance).
- Debiased calibration error (replacing raw < 0.03 ECE): dECE = max(0, sum over b=1..B of (n_b/n) * [(mean y_b − mean p_b)^2 − mean p_b (1 − mean p_b)/n_b]) ≤ 0.025, using B = 10 equal-count bins at n ≥ 2,000 (or B = 5 equal-count bins if n in [800, 1999]). As a secondary reporting check, raw ECE must satisfy ECE_raw(p_cand) ≤ ECE_raw(p_mkt) + 0.005 on identical rows.

2. Track 2 (Dev-Frozen Blend, p_blend):
- Non-degeneracy floor: Dev-fitted frozen blend weight c_f ≥ 0.05 (and capped at c_f ≤ 0.40). If dev optimization selects c_f < 0.05, the blend track FAILS automatically (no evaluation of float-epsilon differences).
- Paired Log-Loss (primary): ΔLL = LL(p_blend) − LL(p_mkt) ≤ −0.0008 with date-clustered 95% bootstrap/t lower bound of improvement strictly > 0 (z ≥ 1.96).
- Paired Brier (co-metric): ΔBrier = Brier(p_blend) − Brier(p_mkt) < 0 (must be directionally favorable; prevents log-loss gaming via extreme tails without requiring a redundant second significance hurdle).
- Blend calibration: b_blend in [0.80, 1.15] and dECE(p_blend) ≤ 0.025.

Stage B: Untouched Forward Shadow Confirmation (≥ 28 calendar days AND n ≥ 800 all-rows graded lines per family, B = 5 bins for dECE)
- To lift the Dec 27 RFQ / anchored-ladder combos block (shape-only, c = 0 at anchor): Must pass Stage A Track 1 plus Stage B Track 1 (slope [0.80, 1.15], overall bias ≤ 1.5pp, rung-band bias ≤ 3.0pp, kappa in [0.90, 1.10], dECE ≤ 0.025), confirming calibrated distributional shape across rungs even if main-line blend alpha is small.
- To earn a live board blend weight (c > 0 in ev/daily_projections.py): Must pass Stage A (Tracks 1 + 2), Stage B (Track 1 + paired LL improvement ΔLL < 0 with 90% CI LB > 0), AND ≥ 7 verified shadow slates with mean CLV ≥ +1.5c (preserving the RUL-20261201 Tier-2 live-serving bar).

Question 4: PRA at 0.06 Versus "Combos at 0"

Ruling: The Dec 27 RFQ/ladder combos block applies unconditionally to all four combo families (pra, pr, pa, ra) regardless of the 0.06 entry in ev/daily_projections.py. Furthermore, "pra": 0.06 should be retired to 0.00 as a standalone hygiene fix when Luc authorizes the next serving-table cleanup, without waiting for a replacement model.

Why the RFQ block is unaffected: The Dec 27 ruling blocks combos on the RFQ/ladder path because no calibrated joint combo distribution exists. The lingering "pra": 0.06 in BLEND_C_BY_SPORT_STAT is an artifact of MOD-02's gate killing the demotion commit, not evidence of a validated joint model.

Amending RUL-20261124's "upon replacement" clause: That clause assumed a replacement joint model was imminent. Because mod03_joint_v1 failed, MOD-03e leaked, and MOD-36/MOD-37 remain below bar, leaving "pra": 0.06 live creates silent config drift against the stated points/combos live-probability ban and lets an uncalibrated legacy PRA weight leak into board blends while pr/pa/ra sit at 0.00.

Intended steady state: Zero combo family may carry a weight > 0.00 until that specific family passes the Question 3 earn-back bar. When Luc authorizes the cleanup PR (not authorized by this ruling), set "pra": 0.00 in ev/daily_projections.py and verify the deployed Cloud Run revision matches git across all four families.

Question 5: Does the Shadow Record Count?

Ruling: NO. The Dec 3 MOD-36 forward generator rows do NOT count toward the untouched 28-day window or Tier-2 shadow slates. The shadow clock restarts at zero on the repaired candidate's freeze-and-merge date.

Why the Dec 3+ rows are disqualified:
1. Uncorrected and mutated mid-window: Rows banked from Dec 3 were emitted by an uncorrected MOD-36 model already known to fail B1 and B3 (with -10.1pp low-rung bias). MOD-37 fitted isotonic corrections on Dec 4 and OPS-72's PR #401 remained unmerged and paused as of Dec 7. An untouched shadow window requires a frozen, merged artifact from Day 0.
2. Sub-threshold sample: A 300 player-game grade is far below the Question 3 Stage B floor (n >= 800 lines over >= 28 calendar days).

Permitted use: Retain the Dec 3+ banked rows strictly as a diagnostic / development dataset (e.g., to inspect low-rung bias stability or pregame-pool feature parity), never as earn-back shadow credit.

Restart rule: Day 0 of the untouched forward window begins on the first full slate after: (1) the candidate passes Stage A offline holdout on a clean pregame pool, (2) its code and frozen calibration maps are merged to main, and (3) the production shadow generator is unpaused emitting that exact frozen model_id.

Question 6: Dispositions for the Closed Sub-Items

(a) mod03_joint_v1 gate-kill — STANDS AS FINAL. Do not re-run or re-grade. Even setting aside the finite-sample ECE bias on n=551..661, raw candidate slopes (-0.227 to -0.011) and raw LL (0.7093 to 0.7231 vs market 0.6893 to 0.6950) prove zero standalone signal. No serving change.

(b-i) NFL outcome matching (0.9928 pooled PASS) — STANDS AS FINAL. Pre-registered pooled gate (>= 0.98) passed at 0.9928 (1,453 -> 2,572 gradeable rows). Do not reopen MOD-03 for the 0.9759 per-stat rates on interceptions, pass_attempts, and pass_completions. Forward condition: if a future workstream promotes any of those three specific stats toward live serving, that lane must lift that stat's clean-resolution rate to >= 0.98 before grading.

(b-ii) All-rows probability store (ALL_ROWS_BANK default OFF) — STANDS AS FINAL. Build, tests, and Nov 2-24 backfill are complete; MLB banks with p_model null-by-design from the Mar 2027 relaunch. Turning ALL_ROWS_BANK ON for forward grading is an operational decision owned by the consuming lane, not a reason to reopen MOD-03.

(c) XGBoost banked-record studies — STANDS AS FINAL (split). NBA XGBoost (nba/props/train.py): CLOSED / KILLED (worse than market in all 5 trained stats; no serving candidacy). NFL XGBoost (nfl/models/props.py): CLOSED AS UNMEASURED under MOD-03 (outcome master ended at Week 11). Any future NFL XGBoost test must open a new workstream with full-season outcome coverage.

(d) Study 1 (NBA points minutes/usage) — AMEND (strike "permanently"). Study 1 itself (n=715, slope 0.047, z=-3.99, LL 0.7440 vs 0.7204) STANDS AS FINAL / KILLED. However, "permanently" is the wrong operational word. Amend to: "NBA points stays LEVEL-ONLY (and unpriced for RFQ ladders per Dec 27 Addendum (b)) indefinitely until a clean pregame-pool candidate passes the full Tier-2 holdout bar."

Explicit caution on MOD-03e's Dec 2 points numbers: Do not treat MOD-03e's Dec 2 points tie (n=33,690, LL 0.69148 vs 0.69156, slope 1.109, ECE 0.0011) as a passing points model. Because MOD-03e was built on the same box-score pool pipeline that leaked +0.00294 LL/row into PRA, MOD-03e's points numbers are TAINTED / UNVERIFIED until re-run on a strict pregame pool (not authorized here). Meanwhile, MOD-46 failed holdout decisively (LL diff +0.0246, slope 0.179, ECE 0.0807). Also flag the mismatch between MOD-02's LEVEL-ONLY label and any lingering non-zero points weight (0.06) in ev/daily_projections.py for the same hygiene cleanup pass noted in Question 4.

Question 7: Row Hygiene and Ruling File Path

Ruling: YES to both. Amend the MOD-03 row before citing this ruling, and file this ruling in beezy-docs/argon-rulings/.

1. Required amendments to the MOD-03 row (in both beezy-docs/WORKSTREAMS.md and beezy-ops/WORKSTREAMS.md, kept in sync):
- Correct the MOD-03e PRA headline: Add an explicit supersession note stating that MOD-36 (Dec 3) invalidated the Dec 2 "BEAT the panel outright" headline by identifying a +0.00294 LL/row box-score pool leak and an m3 shrinkage no-op, flipping dev to -0.00097 +/- 0.00104 and grading holdout BELOW BAR on B1/B3. Flag MOD-03e's Dec 2 points numbers as sharing the same unverified pool caveat.
- Add successor cross-pointers: Link MOD-36, MOD-37, and OPS-72 (PR #401 open, scheduler paused) explicitly in the MOD-03 status cell so no reader mistakes MOD-03e for the latest state.
- Amend sub-item (d) and config note: Replace "NBA points stays LEVEL-ONLY permanently" with "NBA points stays LEVEL-ONLY indefinitely until a clean pregame-pool candidate passes Tier-2 holdout"; note the lingering "pra": 0.06 cleanup item tracked for Luc's next config-hygiene pass.
- Record the Neon design review outcome: Cite beezy-docs/argon-rulings/2026-12-27-mod03-phase3-design-review-NEON-RULING.md with disposition NEON REVIEW COMPLETE (Dec 27, 2026): MOD-03e REJECTED AS FINAL / SUPERSEDED BY MOD-36/MOD-37; combos remain blocked pending unified Q3 earn-back bar.

2. Ruling file location & checker verification:
- Save the ruling at beezy-docs/argon-rulings/2026-12-27-mod03-phase3-design-review-NEON-RULING.md so the framework checker matches the existing beezy-docs/argon-rulings/ convention and credits the Neon half.
- Before flipping the MOD-03 row status to OK, inspect check_framework.py on the VM to confirm whether the comb half was genuinely satisfied or false-credited via the "REPORT.md" substring in mod03e/BUILD-REPORT.md. If false-credited, attach a brief comb reconciliation note covering the merged PRs (#372 through #375), mod03e/, and the MOD-36/MOD-37/OPS-72 trail so the row closes cleanly on both halves.
