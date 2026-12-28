Provenance: Gemini web UI, "Neon Consult Pack" conversation, model Neon High, thinking level High, "Beezy.FYI" NotebookLM notebook attached; consult run Dec 28, 2026, 01:22-01:27 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod06-neon-pack.md (branch beezy-ops/sonnet-neon-pack-mod06).

---

# Neon Design Review Ruling: MOD-06 (cbb-fundamental-model)

Date: December 27, 2026
Registry target: MOD-06 (cbb-fundamental-model; OWED-BOTH today, Neon half ruled here)
Non-authorization notice: This ruling closes the owed Neon half of the framework gate for MOD-06. Nothing in this ruling authorizes a v2 build, model refit, serving change, sizing change, recorder change, or spend. The MOD-06 v1 GATE FAIL verdict ("no CBB shadow and no CBB sizing of any kind"), the MOD-19 / MOD-27 kills, and Luc's Dec 18 MOD-66 Option A closure remain intact.

## Question 1: Skip Question (First)

Ruling: DO NOT SKIP. Close MOD-06 with this real Neon design ruling (disposition: REVIEWED / CLOSED-FAILED-V1), not an explicit skip note.

Why a skip note fails the backfill rule: FRAMEWORK-BACKFILL-2026-12-18.md explicitly divides dormant rows from cited rows: "a row whose lane is dormant and feeds no gate may be closed with an explicit skip note rather than a retroactive comb, provided the note states the reason" — and "a row whose output anyone may still cite gets the real artifact." Both RES-52 (forward open frame builder) and MOD-66 (Dec 19 executable-price confirmation, decision Apr 15, 2027) cite MOD-06 projections in their registry rows. Until those prereg files are inspected and MOD-06 is either removed from or bounded inside those downstream tests, MOD-06 is a cited artifact and ineligible for a clean skip.

Why skipping saves nothing: The comb half is already complete and committed on branch beezy-ops/sonnet-comb-mod06 (commit d55a3076, REPORT.md + INVENTORY.md), and this ruling resolves the open governance questions (Dec 2 kill scope, governing v2 bar, spent-holdout seal, and RES-52 attribution) at zero extra engineering cost.

Conditional answer if Iggy and Luc still prefer a skip after verifying RES-52 / MOD-66 consume MOD-27 instead of MOD-06: The accurate skip reason would be "closed on the record (v1 gate-failed on every prong; no v2 authorized under the Dec 18 MOD-66 Option A closure)", NOT "dormant pending a Luc decision." The comb has already been read and incorporated here, so no further comb read is needed before either is stated.

Required row hygiene before flipping MOD-06 to OK:
1. Repair the 5-cell Markdown table break on WORKSTREAMS.md line 549: merge the stray fifth cell (Phase 2 model, pre-registered gate, and GATE FAIL verdict) back into Cell 3 (Status) and add beezy-ops/cbb/CBB-MODEL-V1.md to Cell 4 (PRs / artifacts) so 4-column parsers do not silently drop the verdict.
2. Cite both framework artifacts: Merge or point to the comb (beezy-docs/research_notes/mod06-comb/REPORT.md, commit d55a3076) and file/cite this ruling at beezy-docs/argon-rulings/2026-12-27-mod06-cbb-fundamental-model-NEON-RULING.md.
3. Correct the two stale Nov 29 facts in the row text: Add explicit date-stamped notes that (a) BestBook CBB close/opener capture went live Nov 30 / Dec 7 (INTEGRATION.md and bestbook_recorder.py), and (b) BNK-17 (Dec 2) expanded historical closes from Action Network's 1,700 games to 11,165 games across 2024-25 and 2025-26. Cross-reference BNK-17, RES-52, MOD-66, and RUL-20261202-H.
4. Log the dev-file discrepancy: Note in the row or build log that metrics_2022_2023_2024_2025.json (0.5107, -0.0600, full-slate 0.5495) and metrics_2025_pg5.json (0.5152, -0.0645, full-slate 0.5485) differ on 2024-25 dev with the cause unverified, while confirming the 2025-26 holdout file (metrics_2026.json) is single-source and unaffected.

## Question 2: Scope of the Dec 2 CBB-GL Kill (RUL-20261202-H)

Ruling: Mechanistically distinct, operationally BOUND by the 2026-27 CBB game-markets freeze. No MOD-06 v2 build or 2026-27 CBB game-line shadow may open without an explicit owner reversal of MOD-66 Option A.

Mechanistic boundary: Technically, MOD-06 (possession-layer ratings with regressed prior-season self-prior, zero Torvik input, zero market input) is mechanistically distinct from the CBB-GL family (MOD-11, MOD-19, MOD-27, which anchor on prior-season Torvik final ratings). Its v1 failure stands on its own Nov 29 pre-registered gate (ML paired LL -0.0846, spread ROI -5.7%, total ROI -8.2%), not by inheritance from MOD-27.

Operational reach of the 2026-27 kill: Allowing a MOD-06 v2 campaign to spin up during 2026-27 solely because its slug is not CBB-GL would be a naming loophole that contradicts both RUL-20261202-H and Luc's Dec 18 MOD-66 Option A closure of the NCAA game-markets slot. On the evidence already on git, MOD-06 v1 is substantially further from the market (-0.0846 ML on AN; 0.5511 full-slate 2025-26 LL vs 0.5287 simple public reference claims) than the killed Torvik-prior CBB-GL family (-0.0209 to -0.0332 ML on BNK-17).

Effect on Questions 3 through 5: MOD-06 is closed for 2026-27 builds. Questions 3, 4, and 5 are ruled below as the binding contract if Luc ever lifts the MOD-66 closure for a future season (e.g., 2027-28) or runs a bounded read-only diagnostic before archiving.

## Question 3: Governing Bar for Any Future MOD-06 v2 and Multiplicity Treatment

Ruling: RETIRE Bar 1 (the Nov 29 realized-CLV OR-gate) for any future v2. Adopt RUL-20261202-H Section 3(c) (the Dec 2 executable-line contract) as the single governing bar for any full-market MOD-06 v2, evaluated on the full multi-book universe (BNK-17 / BestBook), with Holm-Bonferroni multiplicity control across the three markets and any tested variants.

(a) Realized CLV as gate vs. witness: Under Luc's Dec 2 executable-line standard (RUL-20261202-H), CLV is a quality witness, never the pass gate. Bar 1's Nov 29 realized-CLV prong (average cover points against closing lines on a 12% marquee-skewed AN subset) is retired as a gate; CLV becomes a witness only (logged against BNK-17 + BestBook openers/closes).

The single governing bar for any future MOD-06 v2 (RUL-20261202-H contract, full-slate multi-book population):
1. Prong 1 (Calibration, AND-gated across ML, spread, and total): Pooled ECE < 0.022, logistic calibration slope in [0.85, 1.15], and |bias| < 1.25pp.
2. Prong 2 (Executable at-open gate, per qualifying market): Across >= 300 triggered at-open bets (>= 100 in each of two independent folds or chronological season halves), net flat-stake ROI >= +2.0% at actual posted open prices AND realized quarter-Kelly mean log-growth > 0 in both halves/folds individually, clearing the multiplicity-adjusted z-bar below.
3. Prong 3 (At-close floor, AND-gated): Pooled paired LL vs. closing consensus >= -0.0100 on ML and >= -0.0120 on spread and total (preventing noisy models from sneaking through on open-line luck).
4. Witness only: Open-to-close CLV is logged and inspected as a sanity witness; it never substitutes for Prongs 1 through 3. (The RES-52 bar remains strictly scoped to its single pre-registered moderate-underdog pocket and does not govern a MOD-06 v2.)

(b) Multiplicity treatment:
1. OR-gate across 3 markets (ML, spread, total): An unadjusted OR over 3 markets inflates one-sided false-positive risk from 5% to up to 14.3%. Because Prongs 1 and 3 are AND-gated, multiplicity enters on Prong 2 (where passing in any one of the three markets unlocks that market). Apply Holm-Bonferroni across M = 3 markets: the strongest market's date-clustered one-sided test must clear α/3 = 0.0167 (z_date_cluster ≥ +2.13, replacing the unadjusted +1.65; if testing a two-sided 95% CI, require 98.3% CI / z ≥ 2.39).
2. Dev-data choices (v1 conditional-SD + 3 prior weights 5/10/20 + any Comb B2/B3/B4 variants): Choices made strictly inside the development window (2021-22..2025-26, now that 2025-26 is spent) incur zero holdout multiplicity penalty if and only if they are used to select one single frozen v2 candidate committed before an untouched forward evaluation window opens. If K > 1 candidate variants (e.g., separate B2, B3, B4 challengers) are carried into the forward evaluation window, apply Holm-Bonferroni across 3 × K market-variant tests (one-sided α/(3K)), and require a complete variant ledger recording every dev config attempted (including discarded ones).

## Question 4: Benchmark, Holdout Seal, and What Evidence Counts Next

(a) Does 2025-26 stay sealed as "spent, not reusable for a v2 gate"? YES. Permanently spent for gating. MOD-06 v1 was already graded on 2025-26 (both the 756-game AN subset and all 6,299 games), and its failure modes (0.2-0.5 home calibration defect, totals drift, -0.0846 ML gap) are already known. Any v2 designed after inspecting 2025-26 has leaked holdout knowledge; 2026-27 is the only fresh window; treat 2021-22..2024-25 as development/diagnostic history only.

(b) Does a one-shot descriptive re-grade of frozen v1 on BNK-17 closes count as measuring the benchmark gap, or does any re-ask need a fresh forward window only? Both are true in distinct roles: A one-shot, read-only re-grade of already-frozen v1 predictions on BNK-17 (11,165 games across 2024-25 and 2025-26) IS valid as a descriptive diagnostic to separate the AN marquee-subset population effect from the underlying model deficit (placing MOD-06 v1 directly beside CBB-GL's -0.0209 to -0.0332 ML gap on the identical games). It CANNOT serve as a gate pass or re-ask regardless of how it scores. Any v2 promotion or shadow re-ask requires a fresh, untouched forward window only.

(c) Is Comb B6 (Murphy decomposition on the spent 756-game holdout) permissible? YES. Computing the Brier decomposition (Brier = Reliability − Resolution + Uncertainty) on already-saved frozen holdout predictions changes zero parameters and spends zero fresh data. It distinguishes whether MOD-06 loses to the close because of fixable miscalibration (Reliability) or missing predictive information (Resolution).

## Question 5: Smallest Next Step to Settle the Row (and Freeze Spec if a v2 Is Ever Opened)

Ruling: Settle MOD-06 as (i) CLOSED ON THE RECORD (v1 failed; no v2 authorized for 2026-27 under MOD-66 Option A). Do NOT queue Comb B2, B3, B4, or B5.

Why B1 already points to closure: The full-slate numbers already on git (2025-26 n=6,299: LL 0.5511, Brier 0.1869, acc 71.6%) sit roughly 0.022 log-loss worse than the simple public claims cited in Comb B1 (0.5287 LL / 0.1796 Brier), more than double the comb's own 0.01 rule of thumb for attributing the gap to the AN subset.

Why B5 (ESPN odds scrape) is rejected: BNK-17 (11,165 historical closes, ~89% slate coverage) and the live BestBook CBB recorder (running since Nov 30) already supply the benchmark; an ESPN scrape adds ToS risk for no needed coverage.

Smallest optional diagnostic if Luc wants total empirical closure before archiving (zero build, zero spend, zero 2026-27 touch): Run Comb B6 (Murphy decomposition) + the one-shot descriptive join of frozen v1 onto BNK-17 (2025-26, n=5,612).

Settling rule: If frozen MOD-06 v1 trails BNK-17 closes by worse than -0.025 paired ML LL (worse than killed CBB-GL v2's -0.0209) AND > 60% of the Brier deficit vs. the close sits in Resolution (missing information rather than calibration), archive the possession-only v1 architecture permanently. Only if > 60% of the gap is pure Reliability or v1 materially outperforms CBB-GL's -0.0209 on BNK-17 would a future v2 even warrant a proposal after 2026-27.

Mandatory pre-registration spec if Luc ever lifts MOD-66 Option A to authorize (iii) a future v2 (e.g., for 2027-28):
Freeze event: Exact git commit SHA on main (code, feature pipeline, parameters, complete dev variant ledger) plus a SHA-256 hashed SCORECARD.json committed prior to Day 1 of the evaluation window (for 2027-28, frozen before Nov 1, 2027).
Evaluation window: Full untouched forward season (2027-28 regular season, Nov through Mar), with daily pre-tip projections written append-only before tipoff and banked against bestbook_openers.jsonl and bestbook_closes.jsonl.
Minimum sample: n >= 2,000 graded pre-tip games across >= 45 game-days for Prongs 1 and 3, AND >= 300 triggered at-open executable bets (>= 100 in each chronological half split by tip date) clearing the Q3 RUL-20261202-H contract with Holm-Bonferroni adjustment (z_date_cluster ≥ +2.13 for K = 1).

## Question 6: Does "No Forward Shadow" Bind Banking MOD-06 Projections for RES-52 / Dec 19 Pocket Tests?

Ruling: NO, MOD-06's "no forward shadow" verdict does NOT prohibit zero-stakes research capture of frozen projections under the guardrails below, provided the model-identity check is completed first.

1. Governance separation (shadow vs. research instrumentation): In CBB-MODEL-V1.md, "no CBB shadow and no CBB sizing of any kind" bars MOD-06 from running a promotion-eligible full-slate shadow, accruing shadow slates toward live sizing, or deploying any sizing. Using frozen MOD-06 v1 numbers purely as a read-only, zero-stakes input to an independently pre-registered pocket test (RES-52 / Dec 19 confirmation) is research instrumentation, not a MOD-06 shadow, under three hard guardrails: Zero capital, zero sizing, and zero promotion credit for MOD-06 full-slate game lines. Passing the Apr 15, 2027 RES-52 read can certify only the exact pre-registered moderate-underdog pocket under its own bar, never MOD-06 generally. Projections are tagged research_input_only and generated from strictly frozen v1 code (no tuning).
2. Mandatory Model-Identity Check (binding prerequisite before any projection refresh): The pack exposes a critical risk: RES-52's pocket was discovered on MOD-27 (Rank-1 CBB-GL, Torvik-prior) frames, whereas the registry rows for RES-52 and MOD-66 reference "MOD-06 projections" (possession-only, stopped Nov 28). Whoever holds RES-52-MODERATE-DOG-FORWARD-PREREG-2026-12-07.md, CBB-UNDERDOGS-CONFIRM-PREREG-2026-12-19.md, and cbb/benchmark/build_forward_open_frame.py on the VM must verify which model the prereg actually specifies: If the prereg specifies MOD-27 (CBB-GL) and MOD-06 is a miswiring or stale label: Do NOT refresh or bank MOD-06 for RES-52 / MOD-66. Feeding a different model (MOD-06) into a pocket discovered on MOD-27 silently invalidates the Apr 15, 2027 confirmation; correct the registry label and this question becomes moot. If the Dec 19 prereg explicitly and intentionally locked frozen MOD-06 v1 projections as the pocket generator: Refreshing and banking frozen MOD-06 v1 projections strictly for that zero-stakes capture is permitted under the three research-instrumentation guardrails above.
