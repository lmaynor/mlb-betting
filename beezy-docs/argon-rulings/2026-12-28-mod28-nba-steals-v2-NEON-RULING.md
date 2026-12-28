Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 09:54-09:58 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod28-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift. Fidelity notes: the browser's text extraction truncated the end of Question 2 item 3 and the end of Registry Filing Note item 2; both sentences are completed in the saved text from the ruling's own repeated wording elsewhere in the same response (the Q3 gate list and the Q5 standing language).

---

# Neon Design Review Ruling: MOD-28 (mod-stl-v2, NBA Player Steals Count Model)

Date: December 28, 2026

Registry target: MOD-28 (mod-stl-v2 / MOD-STL-v2; listed OWED-BOTH in FRAMEWORK-BACKFILL-2026-12-18.md; comb landed Dec 27 on beezy-ops/sonnet-comb-mod28 at beezy-docs/research_notes/mod28-comb/REPORT.md, verdict "Pass on adoption. Borrow four ideas and one diagnostic. Nothing public beats what we run."; Neon half ruled here)

Record scope: Ruled solely on the MOD-28 consult pack (Parts 1-5) and the git-verified artifacts cited therein.

Non-authorization notice: This ruling closes the owed Neon design review for MOD-28. Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler change, arming of OPS-46 shadow, re-grade, re-run, revision of the five Market 6 bars, MOD-49 design/bar/build ruling, MOD-14 ruling beyond parent context, external repo contact, or order of any kind. MOD-28 remains shadow-only with w_model = 0.00 live and no order path.

## Question 1: Governing Bar, Evaluation Frame, and Steals ECE Threshold

Ruling: Grade MOD-28 explicitly on BOTH frames without collapsing them, and state which frame governs which claim. The five Market 6 bars on the unpriced population (n = 38,022) plus K >= 3 c* (n = 17,969) govern MOD-28's Dec 3 build verdict (BUILD-PASS, 5 of 5, subject to Q2's walk-forward and spent-holdout caveats), while the K >= 3 priced slice (n = 17,969) governs priced readiness and Tier-2 promotion, where MOD-28 FAILS calibration slope (0.731). The binding NBA steals ECE bar is < 0.028.

1. Frame-by-frame adjudication (why both frames must sit on the row):
- Unpriced population frame (n = 38,022 player-games, 114,066 rows across lines 0.5 / 1.5 / 2.5) + K >= 3 c* (RUL-20261201-B Market 6 + Amendment 1 build contract): Shipped MOD-28 clears all five build bars: ECE < 0.028: shipped 0.0040 (PASS; static 0.0139, v1 0.0164); slope in [0.85, 1.15]: shipped 0.9731 (PASS; static 0.9768, v1 0.9798); |bias| < 1.25pp: shipped -0.06pp (PASS via causal monthly layer; static -1.39pp FAIL, v1 -1.64pp); IQR(p | L = 0.5) >= 0.14: shipped 0.1428 (PASS by thin +0.0028 margin; static 0.1447, v1 0.1342); c* >= 0.15, P(c* > 0) >= 0.90, n >= 600 (K >= 3 priced, n = 17,969): shipped c* = 0.28, P = 1.000 (PASS on the point/positivity check; blend LL 0.67079 vs consensus 0.67164, +0.00085 arithmetic gain; no out-of-sample CI on git).
- K >= 3 priced slice (n = 17,969, binding priced-calibration & Tier-2 deployment gate): On the actual lines where consensus blending would execute, MOD-28 reads slope 0.731 (FAIL against both Market 6 [0.85, 1.15] and Tier-2 [0.80, 1.15]), ECE 0.0256 (PASS < 0.028; consensus 0.0185; static 0.0323 FAIL), bias -1.08pp (PASS <= 1.25pp / 1.50pp; static -3.01pp FAIL), and LL 0.6769 vs consensus 0.6716 (does not beat consensus standalone). All-priced lines (n = 37,410) show the same slope failure (0.745, ECE 0.0238, bias -0.67pp, LL 0.6753 vs consensus 0.6714).
- Why unqualified "PASS, all five bars" cannot stand alone: A market used only on priced props cannot claim full priced calibration clearance while its K >= 3 slope is 0.731 (which is exactly why MOD-49 preregistered K >= 3 slope >= 0.85 and |bias| <= 1.25pp as its headline B2 bar). Record both frames side by side: BUILD-PASS (5 of 5 on Market 6 population + c* contract) / PRICED-SLOPE-FAIL (K>=3 slope 0.731 vs [0.85, 1.15]).

2. Binding steals ECE threshold and secondary build-bar ratification:
- Steals ECE threshold: < 0.028 governs, per RUL-20261201-B Market 6 (the market-specific bar supersedes OPS-39's generic < 0.030 ceiling; < 0.025 belongs to other markets). Shipped MOD-28 clears < 0.028 on both population (0.0040) and K >= 3 priced (0.0256), whereas static fails < 0.028 (and < 0.030) on K >= 3 priced (0.0323).
- Bias and P(c* > 0) prongs: Explicitly ratify |bias| < 1.25pp (matching RUL-20261201-B's general Tier-2 level-bias clause, both v1/v2 build reports, and MOD-49) and P(c* > 0) >= 0.90 as part of Market 6's build contract on git so their provenance is no longer ambiguous.

## Question 2: Does the PASS Stand as a Holdout Pass Given the Walk-Forward Layer and Holdout Reuse?

Ruling: Accept the shipped (causal walk-forward) form as the graded deployment object, NOT the static form, but downgrade the unqualified "PASS" to a CONDITIONED-REFIT / SPENT-HOLDOUT BUILD-PASS. A fresh post-Dec-2026 forward slice is required before any live certification.

1. Shipped form vs. static form as the graded object:
- The shipped causal walk-forward form is legitimate as the graded object. Fitting one per-line logit intercept per calendar month on strictly prior holdout games only (shrunk n / (n + 2000), clip [-0.6, 0.6], and first-block delta = 0) introduces zero future-outcome leakage; it is a valid stateful deployment model (-0.06pp pooled bias; -0.06 / -0.10 / +0.14pp by season; intercepts stabilizing at +0.08 to +0.09 logit from Dec 2024 onward).
- Hard operational dependency (must remain on the row): Because the static form fails bias (-1.39pp pooled; -1.39 / -1.43 / -1.23pp by season) and fails K >= 3 priced calibration (ECE 0.0323, bias -3.01pp), the causal monthly intercept updater is mandatory infrastructure. Any consumer or live pipeline running MOD-28 without the active monthly update loop is executing a FAILED (4 of 5) static model. Both the shipped (5 of 5 build) and static (4 of 5, bias FAIL -1.39pp) grades must stay visible on the row.

2. Why it does NOT stand as a clean, independent holdout pass:
- Outcome-guided reuse of 2024-25 and 2025-26: MOD-28 was designed specifically to repair MOD-14's two observed failures (bias -1.65pp, IQR 0.134) on the identical >= 2024-10-01 holdout rule (34,035 of the 38,022 rows). In particular, Repair 2 (evidence-weighted shrink s_i = s_max * n_prior / (n_prior + k)) cleared the 0.14 dispersion floor by only 0.0028 (0.1428 shipped, 0.1447 static).
- Holdout-diagnostic bug remediation and missing build.log: Catching the unique-games vs. player-games shrinkage bug (-0.83pp bias on the buggy first v2 run) via holdout delta diagnostics and rerunning end to end is honest engineering, but because build.log is absent from git, no audit can confirm from git alone that zero other variants were inspected.
- Status of the semi-fresh 2026-27 trunk slice (Oct 22 to Dec 1, 2026, 3,987 player-games): These 3,987 rows (added by OPS-40 after MOD-14) were unseen by v1 and provide encouraging partial confirmation on bias (+0.14pp shipped vs -1.23pp static). However, they represent only 10.5% of the graded population and carry no standalone ECE, slope, IQR, or priced c* readout on git, so they cannot certify MOD-28 alone.

3. Holdout status going forward: Declare >= 2024-10-01 through Dec 1, 2026 permanently spent for the MOD-14 / MOD-28 thin steals stack. No further tuning or certification of thin steals may rest on it; any live-weight certification must come from a fresh post-Dec-2026 forward slice.

## Question 3: Consistency of "Full Tier-2 Blend Component at ~c* Weight" With the Ladder

Ruling: INCONSISTENT with the Tier-2 ladder as written. Strike "promoted to a full Tier-2 blend component at ~c* weight" and amend it to "TIER-2 BLEND CANDIDATE IN SHADOW (w_model = 0.00 LIVE / TIER-1 EXECUTION HOLD)". c* = 0.28 is a shadow-test parameter under OPS-46, NOT an entitlement to live weight.

1. Audit of MOD-28 against every Tier-2 ladder prong (RUL-20261201-models-wiring-calibration.md Section 2) and Market 6:
- Walk-forward sample (n >= 2,000 graded lines): MET (17,969 K >= 3 priced lines; 38,022 player-games).
- Post-calibration slope [0.80, 1.15] AND |bias| <= 1.5pp: MET on population (0.9731, -0.06pp); FAILED on K >= 3 priced slice (slope 0.731 < 0.80, bias -1.08pp <= 1.5pp).
- Out-of-sample blend uplift (w_model in [0.15, 0.40] with bootstrap 95% LB > 0): UNVERIFIED ON GIT FOR MOD-28. c* = 0.28, P(c* > 0) = 1.000) was fit on the same 17,969 K >= 3 holdout lines (0.67079 vs consensus 0.67164, +0.00085 arithmetic gain) with no out-of-sample blend-uplift 95% CI on git (and notably, static's K >= 3 blend LL 0.67057 was slightly better than shipped 0.67079). The +0.00117 to +0.00233 CI at w = 0.30 in OPS-39 belongs to MOD-14 (v1), not MOD-28.
- Forward gate (7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c): UNMET. Only 1 settled shadow slate is recorded (OPS-191, Dec 3: 78 paper steals fires, 42.3% hit rate, -$166.74 on $355.71 paper stake, -46.9% ROI), and CLV is "honestly not supported on disk" (0 STL/BLK rows in closing_snapshots.jsonl).
- Market 6 Liquidity Gate (Tier 1 shadow until Dec 15 Prop Liquidity Recorder verifies Kalshi bid-ask + fee drag < 65% of model median edge): UNVERIFIED / ABSENT FROM GIT.

2. Exact gates that MUST clear before ANY live weight w_model > 0 is authorized:
a. Out-of-fold / walk-forward K >= 3 blend-uplift 95% LB > 0: Verify LogLoss(p_blend) < LogLoss(p_panel) at a pre-fixed weight in [0.15, 0.35] using strictly out-of-sample / walk-forward weights with dual game-day and player clustered bootstraps (and report the shipped-vs-static K >= 3 blend LL relative to static).
b. Priced-slice slope resolution: Either resolve K >= 3 slope 0.731 via MOD-49 (B2: slope >= 0.85, |bias| <= 1.25pp) or obtain an explicit owner waiver documenting why a blend-only component with priced slope 0.731 is acceptable inside the consensus blend.
c. 7-slate verified forward CLV gate: Fix closing_snapshots.jsonl capture for NBA steals (0 rows today) and accrue >= 7 verified shadow slates achieving mean CLV >= +1.5c on Kalshi (or the target execution venue).
d. Verified Liquidity Gate read: Land the Prop Liquidity Recorder read on git confirming Kalshi bid-ask + fee drag < 65% of model median edge.
e. Explicit owner live-arming order confirming that the active monthly intercept updater is running in production.

## Question 4: Comb Borrows (Items 1 to 5), Interaction With MOD-49, Execution Order, and Multiplicity Tally

Ruling: FREEZE MOD-28's model code untouched so it remains an uncontaminated B3 incumbent paired control for MOD-49. Do NOT run model-modifying borrows (Items 1 and 2) on MOD-28 ahead of MOD-49. Adopt Item 3 as program-level reporting hygiene going forward, and keep Items 4 and 5 strictly as read-only diagnostics. Ruled multiplicity: 2 model variants (not 4).

1. Borrow-by-borrow routing and priority order (zero pre-closure blockers on MOD-28):
- Priority 1 - Item 3 (Dual clustered paired SEs by game day AND by player, reporting the wider; sportsdataverse-py): ADOPT PROGRAM-WIDE GOING FORWARD; optional non-blocking audit on MOD-28. Repeated observations of the same player across games induce positive correlation that game-day clustering alone may miss; apply to MOD-49's B3 paired control and all future prop kill ledgers. On MOD-28 itself, recomputing the 0.00184 flat-prior paired SE (and the missing shipped-vs-consensus SE) is optional offline hygiene when VM parquet access is available; it does not gate closure.
- Priority 2 - Item 4 (Independent dispersion cross-check: median single-game var/mean and train-residual MoM against IQR 0.1428 vs 0.14; sportsdataverse-py / new-wagerproof): OPTIONAL READ-ONLY DIAGNOSTIC ONLY (zero model change). Useful to sanity-check MOD-28's razor-thin +0.0028 IQR margin (0.1428 vs 0.14) and inform MOD-49's dispersion layer, without mutating MOD-28.
- Priority 3 - Item 5 (Poisson / NB / empirical-bucket triple at K >= 1, 2, 3; new-wagerproof idea only, unlicensed): OPTIONAL READ-ONLY DIAGNOSTIC (better routed to MOD-49 dev diagnostics). Examining bucketwise LL gap across train-quantile predicted-mean buckets directly examines why MOD-28's K >= 3 priced slope collapses to 0.731, feeding MOD-49's B2 priced-calibration design without touching MOD-28 or adopting new-wagerproof's ROI-vs-blind-under metric.
- Deferred / Held behind MOD-49 - Item 1 (Tier prior as shrink target) and Item 2 (Role-shift recent-window mixture; both sportsdataverse-py): DO NOT RUN ON MOD-28 NOW. Both modify the model form, would invalidate MOD-28 as MOD-49's frozen B3 paired control, and would add further looks to the spent >= 2024-10-01 holdout. Any model change to thin steals waits strictly until after MOD-49 completes its heavy phase and single-shot 2026-02-01..2026-04-13 grade: If MOD-49 passes and replaces MOD-28, Items 1 and 2 are dropped on MOD-28 (and considered only if MOD-49 later runs a v2). Only if MOD-49 fails may Items 1 and 2 be tested as a new v3 candidate, certified strictly on untouched post-freeze forward data (never on >= 2024-10-01).

2. Multiplicity tally (reconciling the comb's internal contradiction):
- The comb's headline ("four ideas and one diagnostic") and tail ("four model variants") miscount its own 5-item list.
- Ruled multiplicity tally for the comb borrows: 2 model variants (Item 1: tier-prior shrink; Item 2: role-shift recent-window mixture). Item 3 is a 0-variant reporting change; Items 4 and 5 are 0-variant diagnostics.
- Cumulative spent-holdout tally on MOD-14 / MOD-28 (logged for audit completeness): 2 full graded builds (v1, v2) + 1 buggy v2 rerun caught on holdout delta diagnostics + 1 pre-set opponent-TOV context test (gamma = 0.78, paired -0.00060 +/- 0.00013) + fit-window (s_max, k, alpha) search (5 OOF folds), with build.log off-git (any additional exploratory looks unaudited).

## Question 5: Post-Review Row Wording, Standing Until MOD-49, and Ruling File Path

1. (a) Amend "Nothing served or wired"? YES, mandatory fix. Strike "Nothing served or wired" and replace it with the exact shadow-wiring state and cross-pointers:
- Cite OPS-46 (Dec 3, 14:28 CT owner order "Wire it"): wired into the props taker desk in SHADOW mode at 0.28 blend weight, with live pregame steals head applying MOD-28's causal walk-forward monthly intercept layer; no live order path exists (w_model = 0.00 live); post-Dec-16 hard-stop state and Dec 15 Prop Liquidity Recorder read unchecked on git.
- Cite OPS-191 (Dec 3 settled shadow slate, paper): 1 slate, 78 steals fires, 42.3% hit rate, -$166.74 on $355.71 paper stake, -46.9% ROI; 0 STL/BLK rows in closing_snapshots.jsonl (CLV unsupported on disk).
- Clarify OPS-39 (BLEND-ONLY) graded MOD-14 (v1), not MOD-28, and note OPS-193 (Dec 11 steals +0.95% [-0.37%, +2.34%], Holm 0.555) does not specify on git which steals probability artifact it graded.

2. (b) Standing relative to MOD-49: Record MOD-28 as DESIGN OF RECORD IN SHADOW (FREEZE-LOCKED AS MOD-49 B3 CONTROL; SUPERSEDED-IN-WAITING PENDING MOD-49 GRADE). Because MOD-49 has not yet run its heavy phase or graded its sealed 2026-02-01..2026-04-13 holdout, MOD-28 remains the sole active shadow steals design of record and the frozen incumbent paired control (B3) for MOD-49. At the same time, because MOD-28 fails K >= 3 priced slope (0.731) and awaits MOD-49's dedicated thick rebuild, it is frozen against further thin iterations and holds zero live execution weight.

3. (c) Canonical ruling file path for framework-checker credit: YES, file in beezy-docs/argon-rulings/. Exact path: beezy-docs/argon-rulings/2026-12-28-mod28-nba-steals-v2-NEON-RULING.md. Place BOTH explicit file paths into MOD-28's artifact column in beezy-docs/WORKSTREAMS.md (beezy-docs/research_notes/mod28-comb/REPORT.md and beezy-docs/argon-rulings/2026-12-28-mod28-nba-steals-v2-NEON-RULING.md) alongside mod-stl-v2/BUILD-REPORT.md and mod-stl-v2/outputs/kill_ledger_row.json so check_framework.py credits both halves of OWED-BOTH unambiguously.

## Off-Git Blanks & Upstream Data-Defect Record (Audit Hygiene)

Upstream priced-frame defect (inherited from MOD-14, 16.9% attrition): 13,724 of 81,442 priced rungs carry no player bridge or realized outcome (same defect class as MOD-15 blocks at 16.8%). Closed on MOD-28 (no v2 re-run); remains an open upstream data-layer audit (DUCK-02 / OPS-38) required before any live steals promotion or MOD-49 deployment.

Declared off-git blanks (left blank, not estimated): graded_rows.parquet, joined_priced_rows.parquet, build.log; v2 paired shipped-vs-consensus LL SE on all-priced and K >= 3; v2 out-of-sample blend-uplift 95% CI on K >= 3 (only +0.00085 arithmetic point gain on git); per-season n and per-line shipped metrics beyond seasonal bias; OPS-46 shadow decision files and post-Dec-16 state; SETTLED-GRADE-2026-12-11.md; MOD-49 files; check_framework.py; and the Dec 15 Prop Liquidity Recorder read for NBA steals.

## Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod28-nba-steals-v2-NEON-RULING.md and update MOD-28 in beezy-docs/WORKSTREAMS.md:
1. Artifact column: mod-stl-v2/BUILD-REPORT.md; mod-stl-v2/outputs/kill_ledger_row.json; beezy-docs/research_notes/mod28-comb/REPORT.md; beezy-docs/argon-rulings/2026-12-28-mod28-nba-steals-v2-NEON-RULING.md
2. Amended headline status: BUILD-PASS (5 of 5 on Market 6 population + c* contract, spent-holdout conditioned refit; static form 4 of 5) / PRICED-SLOPE-FAIL (K>=3 slope 0.731) — TIER-2 BLEND CANDIDATE IN SHADOW (w_model = 0.00 LIVE) — DESIGN OF RECORD IN SHADOW, FREEZE-LOCKED AS MOD-49 B3 CONTROL, SUPERSEDED-IN-WAITING PENDING MOD-49 GRADE.
This closes the OWED-BOTH framework backfill gate for MOD-28.
