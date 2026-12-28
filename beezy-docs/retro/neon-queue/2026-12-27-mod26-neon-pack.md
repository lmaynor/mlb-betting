# Neon consult pack: MOD-26 (mod-cbb-props-v3), college basketball rebounds prop model, v3

Date: Dec 27, 2026. Registry: MOD-26 (slug mod-cbb-props-v3; the Dec 18 framework backfill lists it OWED-BOTH, neither comb nor Neon ruling cited). Related IDs, only as they appear in the registry: MOD-23 (mod-cbb-props-v1), MOD-25 (mod-cbb-props-v2), BNK-24 (cbb-props-bank), OPS-39 (fleet-backtest-program), RUL-20261201-models-wiring-calibration, RUL-20261201-B-per-market-refit-program, RUL-20261202-F-neon-cbb-gl-v2-design. Source documents: beezy-ops/cbb-props-model-v3/BUILD-REPORT.md, beezy-ops/cbb-props-model-v3/outputs/metrics.json, beezy-ops/cbb-props-model-v3/outputs/kill_ledger_rows.json, beezy-ops/cbb-props-model-v2/BUILD-REPORT.md, beezy-ops/cbb-props-model/BUILD-REPORT.md, beezy-ops/backtest-program/lanes/cbb_section.md, comb report beezy-docs/research_notes/mod26-comb/REPORT.md (branch beezy-ops/sonnet-comb-mod26).

Decision this unblocks: (1) the Neon design ruling file the framework gate needs for MOD-26 (gate = comb or skip note, Neon ruling file, build/grade report, registry row); (2) what the row's named next check, "forward confirmation on 2026-27", must measure and against which bar. Nothing is wired, served, weighted or ordered on the strength of this pack; the row says "Nothing wired live". This pack asks questions and states evidence only.

This is NOT a skip case: the row carries a design (a weighted recalibration with a stated stability gate and stop rule), a PASS verdict, and bars that are written in more than one place.

READ FIRST, before submitting (what contradicts the item text or the row, and what is not on git):

1. **The row says "Tier-2 bars" but the Tier-2 bars written on git differ between sources, and the build uses the stricter pair.** The build report grades against: |bias| < 1.25 points, ECE < 0.030, slope in [0.85, 1.15], paired gain lower bound above zero, blend uplift lower bound above zero at every weight in [0.15, 0.40]. The Tier-2 of RUL-20261201-models-wiring-calibration (the 3-tier ladder) reads: n >= 2,000 graded lines, slope in [0.80, 1.15], absolute level bias <= 1.5pp, a blend weight in [0.15, 0.40] with bootstrap lower bound > 0, AND a forward gate of 7 verified shadow slates on Kalshi with mean CLV >= +1.5c. The row's PASS covers the walk-forward prongs only; the forward gate has not run (see item 3 below). The numbers 1.25 and [0.85, 1.15] also appear in RUL-20261201-B (b_cal in [0.85, 1.15], level bias < 1.25pp) and in RUL-20261202-F (Tier-2: ECE < 0.022, slope [0.85, 1.15], |bias| < 1.25pp, for game lines). I do not choose among them; this is Question 1.
2. **The 1.25pp bias bar is measured against realized outcomes including did-not-play zeros, and the benchmark itself fails it by a wide margin on the same rows.** The closing consensus carries +4.77pp pooled bias (all rungs) in the same grade, against the candidate's +1.03pp. The fleet backtest (OPS-39, beezy-ops/backtest-program/lanes/cbb_section.md) says an under-side population effect, not a model effect, explains profits on a two-sided fire rule for v1 and v2. The row quotes this only as "consensus +6.56 on the same rows" for the high-line slice. See Question 3.
3. **No Kalshi CBB prop series exists**, per cbb_section.md ("CLV is not applicable: no Kalshi CBB prop series exists"). The ladder's forward gate is written in Kalshi shadow slates and CLV. So the forward check the row names as next ("forward confirmation on 2026-27") has no venue-defined gate on git. The BNK-24 row records that BestBook carried all four CBB prop markets on the live-odds-measurement tape as of Dec 2 (10,005 CBB player-prop rows across 77 events: points 3,147, rebounds 2,557, assists 1,515, threes 1,513, plus combos). I did not check anything captured after Dec 2.
4. **Not independently re-graded.** The fleet backtest (OPS-39, Dec 3) independently re-computed v1 and v2 rebounds and confirmed their kills. Its row lists no v3 re-grade for CBB props (it lists only CBB-GL v3 as "not graded"). The v3 numbers in this pack are the build's own; the build's control check reproduces v2's published numbers exactly, which tests the machinery, not v3's candidate. Its predictions parquet (outputs/preds_rebounds_v3.parquet) and run log (build_run.log) are named in the report but are NOT on git; only code, metrics.json and the kill-ledger rows are.
5. **There is no sealed holdout for this row.** All three folds (2023-24, 2024-25, 2025-26) were graded in v1, again in v2, and the v3 design targets were named from v2's reading of those same folds (the 2025-26 fold's bias and the dilution diagnosis). The only unseen data is the 2026-27 season, which the build report calls "once its outcomes complete". See Question 4.
6. No Neon ruling file for MOD-26 exists on git (none in beezy-docs/argon-rulings or beezy-ops/argon-rulings). The comb report exists on branch beezy-ops/sonnet-comb-mod26 and is not merged; the comb states "a registry note recording this comb is owed", so the registry row does not yet cite the comb.

## 1. The row's bar and status, quoted verbatim from the registry row (beezy-docs/WORKSTREAMS.md, MOD-26, on branch beezy-ops/sonnet-registry-refresh)

Row ID and slug: "MOD-26", "mod-cbb-props-v3". Row artifacts cited: "cbb-props-model-v3/BUILD-REPORT.md; cbb-props-model-v3/outputs/kill_ledger_rows.json; cbb-props-model-v3/outputs/metrics.json".

Status cell, verbatim:

> BUILT Dec 2, 2026 (owner keep-iterating directive; rebounds only, points untouched and its v1 PASS stands; same BNK-24 frames, folds 2023-24 / 2024-25 / 2025-26 vs POWER-devig consensus close, Tier-2 bars, executable grade vs open at v1's cost rule; two pre-specified changes on top of v2's R3, ablated separately then combined). CONTROL: R3 recomputed by v2's own code path reproduces v2 exactly (LL 0.6834, gain +0.0051 LB +0.0037, ECE 0.0169, slope 1.097, bias +1.51pp pooled, per-fold +1.17 / +0.31 / +2.96; R0/R1/R2 also exact). CHANGE 2 (high-line level term for main lines above 6.5): NOT BUILT, stability gate failed on prior data (fold-start prior-pool coefficients on h: +0.004 (SE 0.085, 839 h-rows) / -0.065 (SE 0.042, 2,747) / -0.060 (SE 0.033, 4,200); signs disagree and no fold reaches 2 SE), so V3b/V3c do not exist and the candidate is change 1 alone, per the rule fixed in advance. CHANGE 1 (current-season-weighted recalibration: prior rows weighted w_d with a 250-row ramp to the pool-share target min(1, I/P), in-season rows weight 1, so the current season carries at least half the effective fit mass once the ramp completes): V3a candidate PASSES every Tier-2 prong on all rungs (n=46,292: LL 0.6830 vs cons 0.6885, gain +0.0055 LB +0.0038, ECE 0.0130, slope 1.139, bias +1.03pp vs the 1.25 bar, blend uplift LB > 0 at every w in [0.15, 0.40]); per-fold bias +1.18 / -0.25 / +1.98; main scope bias +1.21 (slope 1.165, over the ceiling on that scope only), main K>=3 bias +1.66. Mechanism read: 2025-26 monthly bias vs control, Nov +2.89 (+3.02, unchanged, structural early-season exposure), Dec +1.75 (+3.26), Jan +2.96 (+4.18), Feb +2.04 (+3.17), Mar +0.98 (+1.81); in-season effective share exactly 0.50 in 2024-25 and 2025-26. HIGH-LINE SLICE still over the bar (main lines above 6.5 pooled +2.76pp, folds +3.44 / +1.25 / +3.25, vs consensus +6.56 on the same rows); the pass is a pooled-population statement and the slice is flagged known-defect. LOW-LINE SLICE (main 0.5-4.5): bias fixed at +0.75 but slope 1.385 fails the ceiling; executable 2,990 fires ROI -0.5%, no edge claimed. EXECUTABLE (main): 4,497 fires, ROI -0.1%, z = -0.03, no bleed and no edge demonstrated. VERDICT: PASS Tier-2 blend-only, shadow; stop rule (exhaustion of the recalibration line on another bias failure) does not fire; no v4 of the recalibration shape proposed; forward confirmation on 2026-27 named as the next check. Nothing wired live

The row carries no standalone numbered "bar" line. The bars the row refers to are "Tier-2 bars", "the 1.25 bar" ("bias +1.03pp vs the 1.25 bar"), and the stability-gate rule for change 2. The build report states them in full (copied here, not paraphrased):

- Verdict rule, fixed in advance: "rebounds passes iff the candidate clears every Tier-2 prong on the all-rungs scope (|bias| < 1.25 points, ECE < 0.030, slope in [0.85, 1.15], paired gain lower bound above zero, blend uplift lower bound above zero at every weight in [0.15, 0.40])."
- Stop rule, fixed in advance: "if the candidate fails the bias bar, this recalibration line of attack is exhausted and no v4 of the same shape is to be proposed."
- Change 2 stability gate: "for every fold: (i) the prior pool holds at least 300 rows with h = 1; (ii) the three fold-start coefficients on h share one sign; (iii) each is at least twice its standard error ...; and (iv) each has absolute value at most 1.0."

Because the bars are written differently in different sources, "which bar governs" is Question 1. The competing written forms are in the table in Section 3.

## 2. Landed evidence (from git; all numbers walk-forward on banked closing prices, i.e. paper; nothing live, nothing realized in money)

Population: BNK-24 CBB rebounds frame, folds 2023-24 / 2024-25 / 2025-26 pooled, all priced close rungs, n = 46,292, graded against the POWER-devig consensus close. Priced games are about a third of completed games from 2023-24 on, skewed to conference and neutral-site games (BNK-24 row; v1 report). Pushes on integer lines are dropped from log-loss grading (v1 report: 1,124 rebounds rows, 513 points rows; metrics.json push_rows_dropped_close, rebounds 1,124). All grades describe the priced population only.

What v3 changed (BUILD-REPORT.md): one change, a current-season-weighted recalibration (prior-season rows weighted w_d, in-season rows weight 1, ramp I_MIN = 250, pool-share target min(1, I/P)). The second change, a high-line level term, was NOT built because its pre-registered stability gate failed.

**Control check (build report):** R3 (v2 configuration) recomputed inside the build reproduces v2: LL 0.6834 vs consensus 0.6885, gain +0.0051 (LB +0.0037), ECE 0.0169, slope 1.097, bias +1.51pp, per-fold bias +1.17 / +0.31 / +2.96; R0/R1/R2 bias +2.56 / +1.53 / +2.61 also reproduce.

**Change 2 stability gate (metrics.json change2_gate; report table):**

| Fold | Prior pool rows | Rows with h = 1 | Coefficient on h | Std. error |
|---|---|---|---|---|
| 2023-24 | 3,700 | 839 | +0.004 | 0.085 |
| 2024-25 | 21,657 | 2,747 | -0.065 | 0.042 |
| 2025-26 | 34,917 | 4,200 | -0.060 | 0.033 |

Gate supported: false (metrics.json). The report says it failed on sign agreement and on the 2-SE condition.

**Candidate (V3a) by scope, walk-forward close (metrics.json, report):**

| Scope | n | Model LL | Cons LL | Paired gain | Gain LB | ECE | Slope | Bias pp | Consensus bias pp |
|---|---|---|---|---|---|---|---|---|---|
| All rungs | 46,292 | 0.6830 | 0.6885 | +0.0055 | +0.0038 | 0.0130 | 1.139 | +1.03 | +4.77 |
| Main line | 35,548 | 0.6833 | 0.6876 | +0.0044 | +0.0028 | 0.0139 | 1.165 | +1.21 | +4.49 |
| Main, K>=3 | 24,352 | 0.6837 | 0.6888 | +0.0051 | +0.0034 | 0.0166 | 1.128 | +1.66 | +4.76 |

Consensus slope on all rungs: 0.956 (metrics.json). Per-fold candidate bias (report): +1.18 (2023-24), -0.25 (2024-25), +1.98 (2025-26); control +1.17 / +0.31 / +2.96. Blend uplift, all rungs, gain (lower bound) by weight (metrics.json): 0.15: +0.0021 (+0.0017); 0.20: +0.0026 (+0.0023); 0.25: +0.0032 (+0.0027); 0.30: +0.0037 (+0.0031); 0.35: +0.0041 (+0.0035); 0.40: +0.0045 (+0.0037). The report states the blend lower bound is above zero at every weight in [0.15, 0.40] on all three scopes.

**Where the repair operates (report, 2025-26 monthly bias, candidate vs control):** Nov +2.89 (+3.02), Dec +1.75 (+3.26), Jan +2.96 (+4.18), Feb +2.04 (+3.17), Mar +0.98 (+1.81). In-season effective fit share exactly 0.50 in 2024-25 and 2025-26. The report states November is "structural to any recalibration of this shape". metrics.json also holds April values (all rungs, candidate): 2023-24 -2.87, 2024-25 -8.85, 2025-26 -5.72 pp; the report does not discuss April, and I did not compute the April row counts (unproven what share of n they are).

**Known-defect slices stated by the report (candidate):**

| Slice | n | Result |
|---|---|---|
| Main lines above 6.5 | 5,225 | bias +2.76pp pooled (folds +3.44 / +1.25 / +3.25) vs consensus +6.56 on the same rows |
| Main lines 0.5 to 4.5 (60.3% of fold main lines) | 21,419 | paired gain +0.0031 (LB +0.0014), ECE 0.0188, bias +0.75pp, slope 1.385 (above the 1.15 ceiling) |

Main-line bias by line band, control to candidate (report): up to 4.5: +1.28 to +0.75; 4.5 to 6.5: +1.92 to +1.42; 6.5 to 8.5: +3.19 to +2.74; above 8.5: +3.30 to +2.84.

**Executable grade vs the open (main lines, over side only, paper; cost rule = consensus open probability plus 1 point, fire at edge >= +0.025, open probability in [0.15, 0.85]):**

| Config | Fires | Mean price paid | Flat-stake ROI | ROI 95% interval (date-clustered) | z |
|---|---|---|---|---|---|
| R3 control | 5,145 | 0.451 | -1.2% | [-4.3%, +1.5%] | -0.75 |
| V3a candidate | 4,497 | 0.448 | -0.1% | [-3.4%, +2.8%] | -0.03 |
| V3a low-line slice (0.5 to 4.5) | 2,990 | 0.440 | -0.5% | [-4.3%, +3.1%] | -0.24 |

Quarter-Kelly log growth, candidate: +0.0002. Report: "no bleed, and no demonstrated edge. None is claimed."

**Lineage on the same frame (for context; each from its own report or the OPS-39 section):** v1 (MOD-23) rebounds KILL on bias: gain +0.0041 (LB +0.0024), slope 1.008, bias +2.56pp, executable 7,077 fires ROI -2.5% (z = -1.95). v2 (MOD-25) rebounds KILL on bias: gain +0.0051 (LB +0.0037), slope 1.097, bias +1.51pp, executable 5,145 fires ROI -1.2%. OPS-39 independently re-graded v1 and v2 (DEAD-ON-PRICE) and reports a uniform two-sided fire rule's ROI at the open of +7.0% (v1) and +7.9% (v2), whose composition it attributes to the under side (v1: unders +11.5% over 8,103 fires, overs -4.0% over 3,345; v2: unders +10.0% over 9,872, overs -1.9% over 2,112), "a population effect". No two-sided or under-side read exists for v3 on git.

**Kill-ledger rows (outputs/kill_ledger_rows.json):** slot MOD-CBB-PROPS-v3-rebounds, baseline_LL 0.6885, treatment_LL 0.683, paired_SE 0.00087, slope_before 0.956, slope_after 1.139, verdict "PASS (Tier-2 blend-only, shadow)"; control row MOD-CBB-PROPS-v3-rebounds-control-R3, treatment_LL 0.6834, paired_SE 0.00077, slope_after 1.097.

**Points** is untouched by this build; the row says its v1 PASS stands (MOD-23). Points is not asked about here.

## 3. The bars as each source writes them (copied; I am not choosing among them)

| Source | Slope | Level bias | ECE | n | Other |
|---|---|---|---|---|---|
| MOD-26 build report (used for the PASS) | [0.85, 1.15] | abs < 1.25 points | < 0.030 | not stated in the verdict rule (n = 46,292 graded) | paired gain LB > 0; blend uplift LB > 0 at every w in [0.15, 0.40]; scope = all rungs |
| RUL-20261201-models-wiring-calibration, Tier 2 | [0.80, 1.15] | abs <= 1.5pp | not stated | n >= 2,000 graded lines | blend weight in [0.15, 0.40] with bootstrap LB > 0; Track A forward gate: 7 verified shadow slates on Kalshi, mean CLV >= +1.5c |
| RUL-20261201-B-per-market-refit-program (b_cal text) | b_cal in [0.85, 1.15] | level bias < 1.25pp at p = 0.50 (abs a < 0.05) | various per market (0.028 in places) | various | per market |
| RUL-20261202-F (CBB game lines Tier-2) | [0.85, 1.15] | abs < 1.25pp | < 0.022 | n/a | game lines, not props |

Candidate values for comparison (from Section 2): all rungs slope 1.139, bias +1.03pp, ECE 0.0130, n 46,292; main-line slope 1.165, bias +1.21pp; forward gate: not run.

## 4. Comb verdict and borrow list (beezy-docs/research_notes/mod26-comb/REPORT.md, branch beezy-ops/sonnet-comb-mod26, combed Dec 27, 2026)

Comb verdict, as the report states it: "Pass on adoption; borrow process and two construction checks; nothing found beats what we run." The public field for this exact market is almost empty: of 12 distinct repo queries, three returned anything on men's college basketball props. The one serious find is Risky-Scout/cbb-originator (12 markets including rebounds; no license, so ideas only). Its README-level gates grade against a naive baseline, not the market; a source comment in its repo says an internal audit dated 2026-11-22 found no selection rule whose out-of-sample proper scores beat the de-vigged market (information slope 0.14 +- 0.13). All of this is the other repo's own claim, unreproduced and unread beyond README text and the first lines of two files. The comb also records "convergence": cbb-originator weights the current season most heavily in its marginal layer, which matches change 1 (README-level only).

Borrows, each with its settling test (stated neutrally; none is adopted or recommended here):

1. **Pre-registered forward scorecard with pinned frozen gates.** Settling test: draft the scorecard with the existing Tier-2 prongs and v3's numbers as control (pooled bias +1.03pp vs 1.25), and check it runs end to end on the 2025-26 fold with fits disabled before any 2026-27 row arrives.
2. **Exact-line PMF pricing with push semantics.** Settling test: for integer main lines, compare held-out log loss of PMF-derived no-push probabilities against v3's recalibrated probabilities on the same BNK-24 rows; adopt only if the paired gain has a lower bound above zero. Evidence on git for scale: the build drops pushes from grading (1,124 rebounds rows, v1 report); I did not check whether v3's probabilities price pushes (unproven).
3. **Offensive/defensive rebound split (idea only).** Settling test: fit the two components separately and sum; compare held-out log loss with the single-count fit on the same folds. The comb expects nothing and calls it cheap to rule out.
4. **Consensus hygiene rules (benchmark side).** Exact-line-only consensus, a stale-move "superseded quote" rule, median-cluster outlier handling when the median absolute deviation is zero. Settling test: rebuild the BNK-24 consensus close with and without the stale-move rule; report rows changed and whether benchmark log loss moves (the comb notes a moving benchmark changes every grade built on it).
5. **Repeat-fit determinism check and explicit exclusion accounting.** Settling test: run the v3 fit twice on one fold and diff the artifacts.

Briefs for owner contact: the comb lists none (every borrow is a reimplementation).

## 5. Questions for Neon

Each question carries the evidence needed to answer it inline. The ruling unblocks: the Neon ruling file for the framework gate, and the specification of the forward check the row names.

**Q1. Which bar governs MOD-26's PASS, and does the forward gate apply?** Evidence: Section 3 table. The build graded against bias < 1.25 points, slope [0.85, 1.15], ECE < 0.030 (the report says "Tier-2 bars"). The ladder's Tier 2 is bias <= 1.5pp, slope [0.80, 1.15], n >= 2,000, plus 7 verified Kalshi shadow slates with mean CLV >= +1.5c. Candidate: bias +1.03pp, slope 1.139, ECE 0.0130, n 46,292; no Kalshi CBB series exists (cbb_section.md) so the slate/CLV gate cannot be run as written. What is the single bar, and what takes the place of the Kalshi forward gate for a market with no Kalshi series (for example the BestBook live tape, which carried CBB rebounds rows as of Dec 2)?

**Q2. Which scope governs, and are the known-defect slices bars or footnotes?** Evidence: the verdict scope was fixed in advance as all rungs. On all rungs every prong reads inside the build's bars (bias +1.03, slope 1.139). On the main-line scope the slope is 1.165 (over the 1.15 ceiling) and bias is +1.21; on main K>=3 bias is +1.66 (above 1.25 and above the ladder's 1.5). The 2025-26 fold alone is +1.98. Main lines above 6.5 are +2.76 (n 5,225; consensus +6.56 on the same rows). The 0.5-to-4.5 slice has slope 1.385 (n 21,419; 60.3% of main lines). November 2025 bias is +2.89, structural per the report. Which scope and which slices must meet the bar before the row can read "Tier-2 blend-only, shadow", and does a pooled-population pass stand with the slices flagged, or must the slices be gated (for example by line height or date) in any shadow consumer?

**Q3. Is realized-outcome level bias against a 1.25pp bar the right level prong for a market where the benchmark carries +4.77pp?** Evidence: bias here is mean(p_model) minus mean(outcome) with did-not-play zeros inside the outcomes. On the same all-rungs rows the closing consensus reads +4.77pp, the candidate +1.03pp. OPS-39 attributes two-sided open-price profits for v1 and v2 to an under-side population effect, and the candidate's own over-side executable grade reads -0.1% (interval [-3.4%, +2.8%]). No under-side or two-sided read exists for v3 on git. Should the level prong be graded against outcomes, against the consensus's level, or against both, and does the answer change what "Tier-2 blend-only" means for a blend whose weight (0.15 to 0.40) moves toward the model's lower level?

**Q4. Multiplicity, fold reuse, and a sealed holdout.** Evidence: the same three folds were graded in v1, v2 and v3; v3's two changes were the leads named in v2's report after reading those folds; the row states a pre-specified design, a stability gate and a stop rule fixed in advance, and I_MIN = 250 is stated as fixed before grading (whether other values were tried is not recorded on git; unproven). My count from the three reports, not stated in the row: rebounds configurations graded on these folds are model A and model B (v1 ablation; B rejected), R1, R2, R3 (v2; R0 = A), and V3a (v3), so six candidates over three versions, with V3b/V3c not built. The row applies no multiple-testing adjustment and states none. The candidate's paired gain is +0.0055 with SE 0.00087 (LB +0.0038). No sealed holdout exists; the 2026-27 season is the only unseen data. Does a penalty or a re-bar apply to the walk-forward PASS given fold reuse, and should the 2026-27 outcomes stay sealed (no look, no refit) until a scorecard is fixed?

**Q5. What the forward check must contain.** Evidence: the row names "forward confirmation on 2026-27" as the next check, without a bar, an n, a window, or an owner. The report's own cautions: the newest fold is +1.98 on its own, slope is near its ceiling (1.139 vs 1.15; 1.165 on main), and above-6.5 is a known defect. Comb borrow 1 is a pinned scorecard. What bar, minimum n, window (the season completes in spring 2027), and slice set define a confirmation, and what outcome would count as failing to confirm?

**Q6. Do any comb borrows come first?** Evidence: Section 4. Borrow 4 changes the benchmark every grade is built on (a moving benchmark changes all of v1 to v3 and the OPS-39 re-grade); borrow 2 concerns pushes (1,124 rebounds rows dropped); borrows 3 and 5 are cheap and mechanical. Which, if any, must be settled before the forward scorecard is fixed, and which can wait?

(Not a question, a note: the stop rule fixed in the build says no v4 of the recalibration shape is proposed; the report says what remains for strengthening the pass is forward evidence and "a separate answer for the above-6.5 level". No question here asks for a v4.)

## 6. Landed-grade table

Filled from git (walk-forward, paper; source metrics.json and BUILD-REPORT.md). The forward and live columns are blank because no forward 2026-27 grade for this row is on git.

| Scope | Population | Candidate | n | Paired gain (LB) | Slope | ECE | Level bias pp | Blend uplift LB > 0 at all w in [0.15, 0.40] | Open-price over-side ROI | Source label |
|---|---|---|---|---|---|---|---|---|---|---|
| All rungs, 3 folds pooled | 2023-24 to 2025-26 close | V3a | 46,292 | +0.0055 (+0.0038) | 1.139 | 0.0130 | +1.03 | yes (report) | main only: 4,497 fires, -0.1%, z -0.03 | walk-forward paper |
| Main line | same | V3a | 35,548 | +0.0044 (+0.0028) | 1.165 | 0.0139 | +1.21 | yes (report) | as above | walk-forward paper |
| Main, K>=3 | same | V3a | 24,352 | +0.0051 (+0.0034) | 1.128 | 0.0166 | +1.66 | yes (report) | as above | walk-forward paper |
| Forward 2026-27 season (confirmation named in the row) | | V3a | | | | | | | | forward: blank |
| Live | | | | | | | | | | none exists; nothing wired live |

The forward 2026-27 numbers do not exist on git (the season's outcomes are incomplete, and no forward scorecard is on git); the table rows are left blank and nothing is estimated.

## 7. What is NOT being asked

- No wiring, weighting, flag, deploy, scheduler, or order action. The row says nothing is wired live and this pack does not change that.
- No ruling on CBB points (the row says its v1 PASS stands) or on assists or threes (absent from the historical library; forward BestBook capture only).
- No v4 of the recalibration shape (the build's stop rule: none proposed).
- No re-run of change 2 or of the stability gate; the gate failed on pre-registered terms and is read as a finding, not a near miss.
- No contact with any repo owner (the comb lists none needed).
- No question on CBB game lines (MOD-27) or on any NBA, NHL or NFL row.

## 8. What I did not check

- Anything not on git: outputs/preds_rebounds_v3.parquet, build_run.log, the BNK-24 bank files and the sportsdataverse outcome files, the VM and desktop copies, and any forward 2026-27 rebounds capture or grade (none read).
- I did not re-run build_model.py or recompute any number; every figure is copied from the reports, metrics.json or kill_ledger_rows.json, and metrics.json matches the report on the figures I compared (all-rungs, main, K>=3, executable, gate fits).
- I did not read the cbb-originator repo, its 2026-11-22 audit, or any of the comb's external claims; they are the other repo's statements as relayed by the comb.
- Whether v3's probabilities price integer-line pushes, how many April rows sit in n, and whether alternative I_MIN values were tried before the design was fixed: not on git (unproven).
- Where the 1.25pp / [0.85, 1.15] pair was first set for CBB props: the v1 report uses it without a citation; I found the same numbers in RUL-20261201-B and RUL-20261202-F, but did not establish that they are the source.
- Whether the row's "Tier-2" label was intended to include the ladder's forward gate: not stated in the row.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change. No one was contacted.
