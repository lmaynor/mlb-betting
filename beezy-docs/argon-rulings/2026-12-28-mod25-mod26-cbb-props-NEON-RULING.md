Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook attached; consult run Dec 28, 2026, 01:33-01:39 CT; pack: beezy-docs/retro/neon-queue/2026-12-28-mod25-mod26-consolidated-neon-pack.md.

---

Neon Consolidated Design Review Ruling: MOD-25 (mod-cbb-props-v2) and MOD-26 (mod-cbb-props-v3)

Date: December 28, 2026

Registry targets: MOD-25 (mod-cbb-props-v2) and MOD-26 (mod-cbb-props-v3), consolidated under MOD-23 Neon ruling (beezy-docs/argon-rulings/2026-12-27-mod23-cbb-props-NEON-RULING.md) Q4(a)

Non-authorization notice: This ruling closes the owed Neon design review half for both MOD-25 and MOD-26, records the DNP framing erratum established by CBB-DNP-CONDITIONED-AUDIT-2026-12-28.md, queues the single scoped Borrow 5 dispersion challenger inside the MOD-26 lineage, and specifies the frozen 2026-27 SCORECARD.json. Nothing in this ruling authorizes live or shadow wiring, weight changes, deploys, scheduler changes, external code adoption, or orders of any kind.

Evidence-Base Ruling (READ FIRST Item 2: Missing MOD-25 Git Artifacts)

Ruling: The absence of MOD-25 code and JSON outputs from git does NOT block closing MOD-25 or ruling on this consolidated pack.

Why it does not block: Every MOD-25 close-frame metric is independently verified across three records (cbb-props-model-v2/BUILD-REPORT.md, the OPS-39 independent regrade on git, and the Dec 28 audit's exact replication of v2's published figures from the VM prediction files). Moreover, MOD-25 rebounds (R3) is permanently KILLED (superseded control, never promoted or consumed), and MOD-25 points is unchanged from MOD-23 v1 (whose code and outputs are on git).

Binding provenance rule: Record the gap explicitly in the MOD-25 registry row ("v2 code/JSONs not on git; figures verified via BUILD-REPORT, OPS-39 regrade, and Dec 28 audit replication"). Reaffirm that zero VM-only code or parameters are permitted for any candidate entering the Q6 2026-27 freeze (MOD-26 V3a, Borrow 5 if it survives, and MOD-23 points Model B must all be committed on main).

Q1. MOD-25 Dispositions Under the Governing Bar and Final Status Wording
Q1(a) Rebounds (R3)

Ruling: R3 KILL STANDS as MOD-25's final rebounds disposition on BOTH grounds independently (pooled level bias AND per-band cap). The played-only candidacy clearance changes nothing about R3.

Independent failures under MOD-23 ruling Q1:

1. Pooled level bias (<= 1.50pp bar): R3 fails at +1.51pp pooled all-rungs (n = 46,292), +1.73pp main line (n = 35,548), +2.17pp main K >= 3 (n = 24,352), and +2.96pp in the 2025-26 fold.

2. Mandatory line-height band cap (<= 3.00pp per band): R3 fails independently on both upper bands on the saved-probability frame (+3.19pp at 6.5 to 8.5; +3.30pp above 8.5) and on the conditional frame (+4.52pp / +4.44pp).

3. Low-line slice (0.5 to 4.5): Fails calibration slope at 1.335 (above the 1.15 ceiling; bias +1.28pp, paper open executable ROI -1.3% across 3,397 fires).

Why played-only candidacy clearance (z = 6.16 saved-p / 5.14 conditional all-rungs; z = 3.69 main-line conditional) changes nothing: Clearing the Q5 candidacy bar confirms that the lineage's paired log-loss signal survives played-only verification, not that a calibration-failed intermediate build becomes eligible. R3 is strictly dominated by MOD-26 V3a on log-loss, ECE, pooled bias, and every main-line band, and nobody proposes freezing R3 for 2026-27. Its artifacts remain permanently retired and unconsumed.

Exact status wording for MOD-25 rebounds (registry-ready):

REBOUNDS (R3): KILL STANDS (final disposition under MOD-23 Q1 governing bar; v2 artifacts permanently retired, not to be consumed). Fails pooled bias (+1.51pp all-rungs, +1.73pp main, +2.17pp main K>=3 vs <=1.50pp bar; folds +1.17/+0.31/+2.96pp) AND fails the 3.00pp per-band cap independently (+3.19pp at 6.5-8.5, +3.30pp above 8.5 on saved-p). Low-line slice (0.5-4.5) fails slope at 1.335 (bias +1.28pp; paper open exec ROI -1.3% over 3,397 fires; overall R3 exec -1.2% over 5,145 fires, [-4.3%, +1.5%]). Ablation confirmed R1 within-season recalibration drove the bias drop (+2.56pp to +1.53pp) while R2 minutes-band dispersion was null (+2.61pp). Spent-fold note: Dec 28 audit confirmed R3 cleared the Q5 played-only candidacy hurdle (z=6.16 saved-p / 5.14 conditional) as a superseded control only; lineage continues in MOD-26 (V3a). Provenance note: v2 code/JSONs not on git; figures verified via BUILD-REPORT, OPS-39 regrade, and Dec 28 audit replication.

Q1(b) Points Slope

Ruling: The two characterizations are consistent on mechanism, and MOD-23 Q2's formulation governs for the registry (retiring the phrase "defect waived by diagnostic" in favor of "structural range-restriction property of thin main lines, handled by scope").

Reconciliation: MOD-25's prior-season diagnostic proved why main-line all-books slope reads 0.797 (1.377 / 0.530 / 0.642 by fold) and why separate main-vs-alt Platt layers fail (0.864 -> 0.574 reverse all-rungs): 80% of calibrated main-line points probabilities sit inside [0.46, 0.51]. That compression is a structural range-restriction property of the main-line population, concentrated in thin K < 3 rows (Main K >= 3 recovers cleanly to slope 0.898, ECE 0.0076, bias +0.36pp). Calling it a "waived defect" implies a model bug was forgiven; classifying it as a structural range-restriction artifact handled by grading scope (all-rungs + Main K >= 3) unifies MOD-25's diagnostic and MOD-23 Q2 cleanly.

Exact status wording for MOD-25 points (registry-ready):

POINTS (Model B, carried forward unchanged from MOD-23 v1): PASS Tier-2 blend-only, shadow (PROVISIONAL pending 2026-27 untouched forward confirmation, per MOD-23 ruling Q2). Main-line all-books slope 0.797 (folds 1.377/0.530/0.642) diagnosed as a structural range-restriction artifact of [0.46, 0.51] probability compression concentrated in thin K<3 lines (Main K>=3 slope 0.898 passes [0.80, 1.15]); main-vs-alt Platt split failed prior-season check and rejected. Standalone played-only gain remains null (-0.00063, z=-1.63); provisional status rests on all-rungs calibration (n=64,013, ECE 0.0116, slope 0.977, bias +1.11pp) and blend uplift LB>0 across w in [0.15, 0.40]. Binding 2026-27 condition: all-rungs and Main K>=3 slopes both inside [0.80, 1.15]; any future live use excludes K<3 thin main lines.

Q2. MOD-26 V3a Status, Binding Defects, Certification Frame, and Concentration Condition
Q2(a) Exact Status and Registry Wording

Ruling: V3a's status is strictly DEV-PROVISIONAL CANDIDATE (DO NOT CONSUME; pending 2026-27 untouched certification). STRIKE the row's current "PASS Tier-2 blend-only, shadow" verdict line.

Under MOD-23 Q5, the 2023-24, 2024-25, and 2025-26 folds are spent after sequential iteration across v1, v2, and v3; no Tier-2 calibration pass may be certified on them. Leaving "PASS Tier-2 blend-only, shadow" in the MOD-26 row creates a false certification record.

Exact status wording for MOD-26 (registry-ready):

REBOUNDS (V3a, current-season-weighted recalibration; change 2 high-line level term NOT BUILT after stability gate failure; V3b/V3c unbuilt): DEV-PROVISIONAL CANDIDATE (DO NOT CONSUME; supersedes prior "PASS Tier-2 blend-only, shadow" line under MOD-23 ruling Q5 spent-fold rule). Spent-fold candidacy hurdle CLEARED via Dec 28 audit (n=46,292 all-rungs played-only LL 0.6830 vs 0.6885, gain +0.00550, z=6.29 saved-p / z=5.62 conditional; main-line z=5.50 / 4.44; clears M=7 and M=8 Holm-Bonferroni hurdles; blend uplift LB>0 across [0.15, 0.40]; paper open exec ROI -0.1% over 4,497 fires, no edge claimed). Known defects attached to candidacy (binding at 2026-27 certification): main-line all-books slope 1.165 (>1.15), Main K>=3 bias +1.66pp (>1.50pp), low-line slice (0.5-4.5) slope 1.385, high-line (>6.5) pooled bias +2.76pp (folds +3.44/+1.25/+3.25; saved-p bands +2.74/+2.84pp; conditional +4.06/+3.96pp), and single-fold concentration (2023-24 conditional -0.00062, 2024-25 +0.00241, 2025-26 +0.01276). Recalibration stop rule stands (no v4 recalibration). Next: run single scoped Borrow 5 dispersion challenger on spent folds per Q3, then freeze hashed 2026-27 SCORECARD.json for one-shot Stage 1 certification.

Q2(b) What Binds Now vs. What Binds at 2026-27 Certification

Binds NOW (mandatory known-defect disclosures attached to V3a's candidacy; bars consumption; triggers Borrow 5):

1. Main-line all-books slope 1.165 (above 1.15).

2. Main K >= 3 bias +1.66pp (above 1.50pp).

3. Low-line slice (0.5 to 4.5) slope 1.385 (above 1.15).

4. Persistent high-line bias (> 6.5 pooled +2.76pp, breaching 3.00pp in two of three folds at +3.44pp and +3.25pp, and breaching 3.00pp on the conditional frame at +4.06pp / +3.96pp).

5. Per-fold gain concentration (2023-24 conditional -0.00062, pooled clearance driven by 2025-26 +0.01276).
(None of these spent-fold readings retroactively kills V3a's candidacy today because V3a cleared the Q5 played-only candidacy bar and spent folds neither certify nor finalize calibration.)

Binds as HARD PASS/KILL GATES ONLY AT 2026-27 CERTIFICATION (Stage 1 one-shot opening):

1. All-rungs scope: n >= 2,000 lines across >= 14 game-days, ECE < 0.030, slope in [0.80, 1.15], |bias| <= 1.50pp, blend uplift date-clustered bootstrap LB > 0 across every w in [0.15, 0.40].

2. Main K >= 3 scope: Slope in [0.80, 1.15] AND |bias| <= 1.50pp. (If V3a repeats its +1.66pp Main K >= 3 bias on 2026-27, it fails certification.)

3. Per-line-height band cap (main lines): |bias| <= 3.00pp in every pre-specified band (<= 4.5, 4.5 to 6.5, 6.5 to 8.5, > 8.5).

4. Chronological half-split stability (see Q2(d)).
(All-main-books slope and low-line 0.5 to 4.5 slice slope are required mandatory diagnostics in the 2026-27 report; gating slope on all-rungs and Main K >= 3 matches Q1(b)'s treatment of thin K < 3 rows while still penalizing over-steep liquid main-line calibration.)

Q2(c) Primary Frame for the Band-Cap Reading at Certification

Ruling: The calibration-consistent saved-probability frame (saved p, evaluated strictly on the played-only minutes > 0 population) IS the primary frame for certification and for the 3.00pp per-band cap.

Mathematical reason: The Dec 28 audit proved that all three builds excluded minutes == 0 rows upstream of calibration fitting. Consequently, the Platt / current-season-weighted recalibration layers were fit directly against played-only (minutes > 0) outcomes, meaning saved p is already calibrated to P(over | play). Applying p / (1 - dnp_prob) after calibration strips the DNP discount a second time, mechanically inflating bias by +1.1pp to +1.3pp across every band.

Standing hygiene rule: Use saved p on minutes > 0 as the primary certification probability for V3a. For any new build (Borrow 5), strip the trailing DNP zero-mass upstream of calibration when targeting played-only sportsbook parity so that saved p and P(over | play) are identical by construction. Retain the post-hoc p / (1 - dnp_prob) transform solely as a secondary diagnostic on legacy V3a, not as a certification gate.

Q2(d) Condition Attached for Per-Fold Concentration

Ruling: YES. Per-fold concentration does not block V3a's candidacy today, but attaches a mandatory chronological-stability gate to 2026-27 certification.

Because every rebounds variant was negative in 2023-24 on the conditional frame (-0.00062 for V3a; also burdened by the 95-game tournament-only 2022-23 calibration pool) and derived most of its pooled clearance from 2025-26 (+0.01276), a single hot month or slate regime on 2026-27 must not carry a pass.

Attached condition for 2026-27 certification: Split the settled 2026-27 season into two chronological halves at the median tip date. The candidate must achieve point-estimate positive standalone paired LL gain AND point-estimate positive blend uplift (at w = 0.25) in BOTH halves individually (statistical significance is evaluated on the full season; directional positivity is required in both halves).

Q3. Borrow 5 (Variance-Law Challenger) Inside the MOD-26 Lineage

(a) Queuing confirmation: CONFIRMED. Queue Borrow 5 (walk-forward fitted variance law Var = a * mu^c for rebounds, fit strictly on prior seasons and evaluated out-of-time on the next season, replacing the single global NegBin dispersion r = 4.73 while holding V3a's current-season-weighted recalibration logic fixed) as one single scoped challenger (MOD-26-V3b-varlaw) inside the MOD-26 lineage, executed before the Q6 scorecard freeze. Zero changes to the recalibration architecture (honoring MOD-26's stop rule), and strip the redundant trailing DNP zero-mass upstream of calibration so played-only parity is exact.

(b) Settling test: CONFIRMED (harmonized MOD-23 Q7 test, superseding the comb's older 1.25pp per-fold wording). On the spent 2023-24..2025-26 folds, evaluated on the played-only (minutes > 0) calibration-consistent saved p frame, the challenger clears if and only if ALL four hold:

1. High-line bias (> 6.5 AND > 8.5 main-line bands) is inside <= 1.50pp pooled across the three folds.

2. High-line bias (> 6.5 AND > 8.5) is inside <= 3.00pp in every fold (2023-24, 2024-25, 2025-26).

3. Non-degradation of paired LL: All-rungs paired LL gain vs. consensus is >= +0.0050 (within 0.0005 of V3a's +0.0055, or better) with blend uplift LB > 0 across w in [0.15, 0.40].

4. Clears the updated spent-fold candidacy hurdle (z >= 2.74, see (d) below).

Immediate kill rule: Miss any prong and the variance-law challenger dies immediately with zero functional-form retuning; proceed directly to freezing SCORECARD.json with V3a alone.

(c) Spent-fold status: CONFIRMED. Passing the settling test on the spent folds grants at most DEV-PROVISIONAL CANDIDATE status (never calibration certification).

(d) Lineage variant count (M = 7 to M = 8):

YES, the lineage family enlarges to M = 8 (two-sided Holm-Bonferroni alpha = 0.05 / 8 = 0.00625, threshold z >= 2.74).

This enlarged hurdle binds the Borrow 5 challenger and any subsequent rebounds claim in this lineage. It does not disturb V3a's already-recorded candidacy clearance (and V3a clears z >= 2.74 easily on every scope and frame: z = 6.29 / 5.62 all-rungs, 5.50 / 4.44 main-line).

(e) Same freeze and scorecard vs. separate freeze event:

SAME Q6 freeze event and SAME SCORECARD.json (single one-shot 2026-27 opening). Because 2026-27 is a one-shot sealed holdout for the CBB props lineage, opening 2026-27 for V3a first would spend 2026-27 and leave no untouched holdout for the challenger. Complete the Borrow 5 spent-fold settling test first; if it passes, commit both V3a and MOD-26-V3b-varlaw under the same frozen git SHA and single hashed scorecard.

Q4. Record Correction on the Did-Not-Play Framing and Standing Played-Only Rule

(a) Confirm corrected framing and placement of the correction note:

CONFIRMED IN FULL. The lineage record is formally corrected to state:

1. All historical v1, v2, and v3 graded close frames were 100% played-only (minutes > 0) by construction, because the upstream feature join ran from box-score outcomes, excluding all 497 rebounds (1.04%) and 729 points (1.11%) priced DNP rows before calibration and grading.

2. The +4.77pp consensus bias on those frames is not a DNP-voiding artifact; it is a played-but-short-minutes effect (consensus bias +48.98pp at < 10 min, +34.12pp at 10-20 min, +20.28pp at 20-25 min, and -0.20pp unbiased at >= 25 min where v1 model reads -2.36pp), which sportsbooks do not void.

3. Rebounds' paired log-loss edge over consensus is real predictive content on this frame, driven substantially by superior low-minutes-tail pricing (legitimate non-voided probability skill, though harder to monetize at posted retail prices).

Where the note goes: Append a short dated Erratum block directly to beezy-docs/argon-rulings/2026-12-27-mod23-cbb-props-NEON-RULING.md (referencing CBB-DNP-CONDITIONED-AUDIT-2026-12-28.md and this consolidated ruling), AND cite the corrected framing in the MOD-25 and MOD-26 registry rows. Updating only MOD-25 and MOD-26 would leave a disproved factual premise standing inside the parent MOD-23 ruling file.

(b) Does the standing played-only rule stand as written?

YES, it stands as written, and is operationally stricter on forward data than on historical data. Historical grades excluded DNPs implicitly because features were joined from realized box scores. Forward 2026-27 capture must generate predictions pre-tip (before box scores exist), so forward predictions will exist for players who later register minutes == 0. Explicitly filtering the primary certification grade to minutes > 0 is therefore essential to keep 2026-27 on the exact same population definition as 2023-24..2025-26 and aligned with void-on-DNP sportsbook rules.

(c) Rewording Q6 Item 3 and other Q6 freeze updates:

YES. Replace Q6 Item 3 verbatim with:

3. Forward DNP-parity and population-alignment verification: Before unsealing 2026-27, confirm on a dry-run schema check (zero 2026-27 outcome peeking) that (i) the forward pre-tip pipeline emits predictions for all priced players without dropping on future outcomes, and (ii) the forward grader explicitly separates minutes > 0 (primary sportsbook-parity certification population, matching the historical graded frames) from minutes == 0 (DNP rows logged separately as void-rate telemetry and excluded from primary LL, bias, and calibration grading), with exact push and missing-outcome accounting.

One additional Q6 freeze update from the audit: Lock in SCORECARD.json that saved p on minutes > 0 is the primary scored probability (per Q2(c)), and require the minutes < 20 vs minutes >= 20 diagnostic breakdown (per Q5(c)).

Q5. Contents of the Frozen 2026-27 SCORECARD.json
Q5(a) Candidate Slate and Pre-Registered Multiplicity / Winner Rule

Bundle both CBB prop markets into ONE single frozen SCORECARD.json and ONE single one-shot 2026-27 opening (after the 2026-27 regular season settles, April 2027):

1. Rebounds block:

MOD-26-V3a (always entered).

MOD-26-V3b-varlaw (entered alongside V3a in the same opening only if it clears Q3's spent-fold settling test before freeze).

Pre-registered multiplicity & winner selection (if 2 rebounds candidates enter):

Raise the rebounds blend-uplift and standalone LL lower-bound confidence level from 95% to 97.5% two-sided (Bonferroni across 2 competing rebounds candidates, one-sided alpha = 0.0125, z >= 2.24 on standalone paired LL and 97.5% bootstrap LB > 0 on blend uplift). If V3a enters alone, standard 95% two-sided / one-sided alpha = 0.025 applies.

Winner rule if both pass all bars: Promote MOD-26-V3b-varlaw over V3a if its maximum absolute bias across the two upper bands (6.5-8.5, > 8.5) is strictly lower than V3a's AND its all-rungs paired LL is within 0.0005 of (or better than) V3a; otherwise promote V3a. Exactly one rebounds model graduates to shadow model of record.

2. Points block:

MOD-23-PTS-B (MOD-23 / MOD-25 Points Model B, pinned to its exact main commit SHA). Entered in the same SCORECARD.json as an independent stat block (zero multiplicity interaction with rebounds), keeping all CBB prop forward grading synchronized under one freeze and one opening.

Q5(b) Exact Per-Candidate Certification Bars Written Into SCORECARD.json

Universal frame & sample rules (both stats):

Primary frame: Played-only (minutes > 0), calibration-consistent saved p, comparator = BestBook / POWER-devig consensus close. (Log minutes == 0 DNP count and push count separately.)

Minimum sample: n >= 2,000 all-rungs graded lines across >= 14 distinct game-days. If the settled 2026-27 regular season yields < 2,000 priced lines for a stat, the grade is recorded as UNDERPOWERED / NO-PASS (no relaxed bar).

Rebounds certification prongs (MOD-26-V3a, and MOD-26-V3b-varlaw if entered):

1. All-rungs scope: ECE < 0.030, slope in [0.80, 1.15], |bias| <= 1.50pp, blend uplift date-clustered bootstrap LB > 0 at every w in [0.15, 0.40] (95% CI if 1 candidate; 97.5% CI if 2 candidates).

2. Main K >= 3 scope: Slope in [0.80, 1.15] AND |bias| <= 1.50pp. (Report all-main and low-line 0.5 to 4.5 scopes as required diagnostics.)

3. Main-line band cap: |bias| <= 3.00pp in every pre-specified band (<= 4.5, 4.5 to 6.5, 6.5 to 8.5, > 8.5, evaluated on bands with n >= 100 rows; sparse bands < 100 reported without gating).

4. Chronological stability: Point-estimate positive standalone paired LL gain AND positive blend uplift (at w = 0.25) in both chronological halves of 2026-27 (split at median tip date).

Binary rule: Pass all 4 prongs = PASS Stage 1 (Shadow Blend-Only). Miss any prong = KILL (no post-hoc re-slicing or re-tuning on 2026-27).

Points certification prongs (MOD-23-PTS-B):

1. All-rungs scope: ECE < 0.030, slope in [0.80, 1.15], |bias| <= 1.50pp, blend uplift 95% date-clustered bootstrap LB > 0 at every w in [0.15, 0.40]. (No standalone LL gain required.)

2. Main K >= 3 scope: Slope in [0.80, 1.15] AND |bias| <= 1.50pp. (All-main slope reported as diagnostic only, per Q1(b).)

3. Main-line band cap: |bias| <= 3.00pp in every pre-specified points main-line band with n >= 200 rows.

Binary rule: Pass all 3 prongs = PASS Stage 1 (Confirmed Shadow Blend-Only; future live use excludes K < 3). Miss any prong = KILL / REVOKE PROVISIONAL PASS.

Q5(c) Mandatory Minutes-Stratified Reporting

Ruling: YES. Require minutes-stratified reporting as a mandatory diagnostic block in SCORECARD.json (not a Stage 1 pass/kill gate, but a required input before any Stage 2 venue proposal).

For every graded candidate, report n, model bias, consensus bias, standalone paired LL gain (with date-clustered SE), and blend uplift at w = 0.25 across:

Primary split: Realized minutes < 20 vs. >= 20.

Granular sub-bins: < 10, 10 to 20, 20 to 25, and >= 25 minutes.

Purpose: Exposes cleanly on untouched 2026-27 data whether any rebounds gain lives exclusively in short-minutes games or extends into full-workload (>= 20 / >= 25 min) starters, preventing over-extrapolation into Stage 2 sportsbook execution.

Q5(d) What a Stage 1 Pass Confers (Written Verbatim in SCORECARD.json)

Stage 1 pass confers Shadow Probability-Source Status (Blend-Only) ONLY. It authorizes zero live wiring, zero serving weights, zero automated execution, and zero capital allocation.

Stage 2 remains owed in full before any live or executable use (per MOD-23 ruling Q1): naming a live execution venue and clearing >= 14 verified forward shadow slates (>= 150 triggered bets) graded against timestamp-aligned posted two-way open-to-close snapshots with mean closing consensus CLV >= +1.5c (95% date-clustered LB > 0), positive expected ROI at actual posted two-way prices, strict DNP-void parity, and (for points) exclusion of K < 3 thin main lines.

Registry Filing Note

File this consolidated ruling at beezy-docs/argon-rulings/2026-12-28-mod25-mod26-cbb-props-NEON-RULING.md, append the Q4(a) Erratum block to beezy-docs/argon-rulings/2026-12-27-mod23-cbb-props-NEON-RULING.md, and cite this ruling file on both the MOD-25 and MOD-26 rows in WORKSTREAMS.md so the framework checker credits the Neon half for both rows.
