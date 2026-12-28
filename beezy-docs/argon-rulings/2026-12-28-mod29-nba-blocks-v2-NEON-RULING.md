Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 09:59-10:04 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod29-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift.

---

# Neon Design Review Ruling: MOD-29 (mod-blk-v2, NBA Player Blocks Model: Stage-2 Priced Recalibration + Rim-Exposure Block)

Date: December 28, 2026

Registry target: MOD-29 (mod-blk-v2 / MOD-BLK-v2; listed OWED-BOTH in beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md; comb landed on beezy-ops/sonnet-comb-mod29 at beezy-docs/research_notes/mod29-comb/REPORT.md, verdict "Pass on adoption. No public repo found beats or even matches what we run on blocks. Two small process borrows, one corroboration."; Neon half ruled here)

Record scope: Ruled solely on the MOD-29 consult pack (Parts 1-5) and the git-verified artifacts cited therein. All v2-rim figures are ruled as registry-attested pending git commit of RIM-EXPOSURE-REPORT.md and rim_kill_ledger_row.json.

Non-authorization notice: This ruling closes the owed Neon design review for MOD-29. Nothing in this ruling authorizes a serving change, weight change, flag flip, scheduler change, deploy, desk change, new build, re-grade, re-run, retroactive revision of v1/v2 bars, MOD-50 design/bar decision, ruling on Luc's operational override as such, external repo owner contact, live arming, standalone execution, spend, or order. The family remains a shadow-only blend witness at 0.14 behind the Dec 15 liquidity gate with w_model = 0.00 live and no order path.

## Question 1: Attachment of the Neon Pass and Relationship to MOD-50

Ruling: This Neon review attaches directly to MOD-29 as built (both the v2 stage-2 priced recalibration and the rim-exposure block) and closes MOD-29's Neon half of the framework gate on the existing record. MOD-50's pending pass does NOT absorb MOD-29.

1. Why MOD-29 must be reviewed and closed now rather than deferred into MOD-50: MOD-29 (v2-rim at 0.14) is the active artifact currently wired in shadow mode under OPS-46 (Dec 3), carrying an active owner override and unresolved bar contradictions on git. MOD-50 (nba-blocks-thick) had its heavy phase held on a memory gate as of Dec 11 and its own Neon pass remains pending. Leaving MOD-29 open until MOD-50 completes would leave a wired shadow component ungoverned and keep MOD-29 stuck at OWED-BOTH indefinitely. Closing MOD-29 now locks the exact bar governance, spent-holdout record, and shadow-retention conditions for the incumbent MOD-50 is designed to replace.

2. Audit condition attached to the rim half: On git, only v2 stage-2 (BUILD-REPORT.md, metrics.json, fitted_params.json, kill_ledger_row.json, build.py) is verified. The rim-exposure half (RIM-EXPOSURE-REPORT.md, rim_kill_ledger_row.json, rim_graded_priced_rows.parquet) is off-git and attested only by the registry row text. This ruling closes the framework gate for MOD-29 now, with the rim-exposure numbers explicitly tagged REGISTRY-ATTESTED / OFF-GIT PENDING COMMIT until RIM-EXPOSURE-REPORT.md and rim_kill_ledger_row.json are committed to git and cross-checked against the row (including confirmation of the rim variant's IQR >= 0.16 floor).

## Question 2: Governing Bar Set, Dec 3 Ruling Provenance, Classification of the 0.14 Rim Result, and ECE/Slope Thresholds

Ruling: Under git-as-record governance, beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md (Section 1.2 + Section 3) governs the MOD-29 rim build (layered over Market 7's dispersion floor and liquidity gate). Under that governing text, the w = 0.14 rim result with uplift 95% LB <= 0 (-0.00010) is classified as FAIL-TO-KEEP / RULING-KILL (operationally superseded in shadow-only mode by Luc's Dec 3, 13:59 CT override). The binding probability bars are ECE < 0.022, slope in [0.88, 1.12], and |bias| <= 1.25pp.

1. (a) Provenance of "RUL-20261203-A" vs. RUL-20261203-iteration-designs.md on git: On the git branch examined, no file named RUL-20261203-A exists; the sole Dec 3 ruling on git is beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md (ruling ID RUL-20261203, NBA Blocks in Section 1.2, fleet doctrine in Section 3). Because the registry row cites "RUL-20261203-A", "Part I section 2", and "its kill clause names uplift LB <= 0" (wording absent from Section 1.2 on git), it is unproven whether an off-git -A file exists on the VM/desktop or whether the row paraphrased RUL-20261203. Governance rule: Git is the record of truth. RUL-20261203-iteration-designs.md (Sections 1.2 and 3) governs unless and until a separate signed RUL-20261203-A file is committed to git and reconciled. Amend the row to cite beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md explicitly (noting the prior "RUL-20261203-A" alias is unverified on git).

2. (b) Classification of w = 0.14 with uplift +0.00027 (95% CI [-0.00010, +0.00066]) and consensus-fair ROI +1.90% (CI [-0.19%, +3.96%]):

Stage-2 recalibration (v2, git-verified): c* = 0.10, P = 0.976; sensitivities S1 0.10, S2 0.12, S3 0.10) failed Market 7's 0.15 floor (PARTIAL, unchanged from MOD-15), while fixing priced slope (0.748 -> 0.937) and ECE (0.0406 -> 0.0196) but leaving priced bias at -1.44pp (above 1.25pp).

Rim-exposure build (v2-rim, registry-attested) against RUL-20261203 Section 1.2 + Section 3:

PROMOTE (w >= 0.15, paired blend LL uplift >= +0.0015 with 95% LB > 0, positive net executable ROI/log-growth at takeable lines): FAILS every prong (w = 0.14 < 0.15; uplift +0.00027 < +0.0015; LB -0.00010 <= 0; ROI tested at consensus fair odds, not takeable lines).

KEEP PARTIAL (w in [0.13, 0.15) AND 95% LB of blend uplift > 0 AND positive executable ROI): FAILS (uplift 95% LB is -0.00010 <= 0, and ROI CI [-0.19%, +3.96%] includes zero at frictionless consensus fair odds without takeable-line verification).

KILL (literal Section 1.2 wording: w < 0.13 or degrades probability calibration): literal weight floor 0.13 is not breached (0.14 >= 0.13) and calibration improved.

Binding resolution of the drafting gap: A model cannot pass into survival through an unintended gap between KILL (w < 0.13) and KEEP PARTIAL (LB > 0). Under monotonic gate logic, failing both PROMOTE and KEEP PARTIAL classifies the result as FAIL-TO-KEEP / RULING-KILL (non-surviving sub-floor result). Thus RUL-20261203 on git produces the same functional kill verdict as the row's cited -A reading without relying on off-git text.

Two-line record (no judgment on the override itself): Record both facts cleanly side by side: RULING VERDICT: FAIL-TO-KEEP / KILL for 2026-27 under RUL-20261203 Section 1.2 (w = 0.14 < 0.15 floor, uplift LB -0.00010 <= 0); OPERATIONAL STATUS: operationally superseded in shadow-only mode by Luc's Dec 3, 13:59 CT override at 0.14, blend-only, behind the Dec 15 liquidity gate, no standalone execution.

3. (c) Binding ECE, slope, and bias thresholds: RUL-20261203 Section 1.2 governs the Dec 3 rim build: probability ECE < 0.022, probability calibration slope in [0.88, 1.12], and |bias| <= 1.25pp on both population and priced K >= 3 frames (superseding Market 7's looser 0.028 / [0.85, 1.15] build bars, while retaining Market 7's IQR(p | L = 0.5) >= 0.16 dispersion floor and Dec 15 liquidity gate).

Note for precision: RUL-20261203 Section 3's [0.85, 1.15] applies to the line-free count OLS slope hygiene check, whereas Section 1.2's [0.88, 1.12] is the probability calibration slope bar.

Compliance check: Every reported rim-variant probability metric clears both the tighter Section 1.2 bars and the looser build bars. Population: ECE 0.0041 (< 0.022), slope 0.991 (in [0.88, 1.12]), bias +0.33pp (<= 1.25pp). Priced K >= 3 (n = 14,638): ECE 0.0149 (< 0.022), slope 0.943 (in [0.88, 1.12]), bias -0.98pp (<= 1.25pp, the first blocks version to clear priced bias, improving from v1 -3.06pp and v2 -1.44pp).

## Question 3: Does the 2-Covariate Rim Build Stand as "the" Rim-Exposure Design?

Ruling: YES, accept the 2-covariate build (opponent rim share of 2PA + opponent shots-blocked rate) as the final built design of v2-rim, and record the omitted third covariate (teammate_rim_protector_absent_min, T3 frontcourt absence) as a declared scope deviation rather than an open build requirement on MOD-29.

Basis:
1. On the fit window, opponent shots-blocked rate carried nearly the entire signal (b = +0.96, +101.8 of +103.1 joint fit LL; opponent rim share of 2PA contributed b = -0.16, +2.3 alone).
2. No new build or re-run is authorized on MOD-29, and its >= 2024-10-01 holdout is already spent (Question 5). Adding a third covariate to MOD-29 now would add a fourth outcome-guided iteration to a spent holdout rather than cleanly closing the row.
3. Lineup/frontcourt-absence interaction (teammate_rim_protector_absent_min) belongs structurally in MOD-50 (nba-blocks-thick) or a future dedicated rebuild, not as an after-the-fact patch on thin MOD-29.

Required row disclosure: State explicitly on the MOD-29 row: "Implements 2 of 3 RUL-20261203 Section 1.2 covariates (opp_rim_share_2pa, opp_blocked_rate); teammate_rim_protector_absent_min omitted / deferred to MOD-50."

## Question 4: Sub-Floor 0.14 Weight in the Ladder and Required Forward Shadow Evidence

Ruling: A sub-floor 0.14 weight does NOT sit inside Tier 2 as written. Strike "Tier-2 blend component" from the row's status and classify v2-rim accurately as TIER-1 EXECUTION HOLD / OWNER-OVERRIDDEN SHADOW-ONLY BLEND WITNESS AT 0.14 (w_model = 0.00 LIVE). Retaining the 0.14 shadow witness (and any future move to live weight > 0) requires the four concrete forward gates below, which apply at the family desk-slot level (to MOD-29 while it occupies OPS-46, and carrying forward to MOD-50 if MOD-50 replaces it).

1. Why 0.14 is outside the Tier-2 ladder: RUL-20261203 Section 3 explicitly instructs "Hold the w >= 0.15 Blend Floor Hard" and "Do NOT lower the 0.15 blend floor". The Tier-2 ladder (RUL-20261201-models-wiring-calibration.md) requires w_model in [0.15, 0.40] with bootstrap 95% LB > 0, n >= 2,000 graded lines (met offline at 14,638), slope [0.80, 1.15] and |bias| <= 1.5pp (met offline on rim at 0.943 and -0.98pp), AND 7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c (unmet: zero graded slates, zero CLV on git; only 35 ungraded decision rows / 2 shadow FIREs reported on Dec 3 21:05Z). Calling an overridden 0.14 shadow witness with LB = -0.00010 <= 0 and zero graded slates a "Tier-2 blend component" misstates the ladder. Under Luc's override, it operates strictly as an owner-authorized shadow-only blend witness (0.14 shadow, w_model = 0.00 live, no order path, no standalone execution).

2. Forward shadow evidence required before the 0.14 status is retained (and mandatory before ANY live weight > 0):
a. Off-git artifact commit (immediate): Commit RIM-EXPOSURE-REPORT.md and rim_kill_ledger_row.json to git (verifying every row-cited rim figure and population IQR >= 0.16).
b. Liquidity Gate & Executable Wall Probe (Market 7 + RUL-20261203 Section 3): Land the Dec 15 Prop Liquidity Recorder blocks read on git verifying (a) Kalshi bid-ask + fees < 65% of model median edge, AND (b) >= 30 banked executable snapshots with spread <= 4c and depth >= $10.
c. Verified Forward Shadow Slates & CLV (Tier-2 forward gate + fire-count floor): Accrue >= 7 verified shadow slates on the target venue with on-disk closing snapshots (avoiding zero-CLV disk gaps) achieving mean CLV >= +1.5c AND positive net executable ROI / log-growth at takeable timestamped lines net of costs. Because blocks is low-frequency (2 shadow FIREs on Dec 3), require >= 7 verified slates AND at least 100 graded shadow fires (or an explicit time-boxed evaluation cutoff) before declaring shadow retention complete.
d. Blind-under skill check (Question 6, Borrow 1): Verify on the banked K >= 3 priced rows (rim_graded_priced_rows.parquet) and on forward shadow fires that model ROI beats a blind-under control on identical rows.

3. Scope (MOD-29 vs. MOD-50): These forward gates attach to the NBA blocks shadow/blend desk slot: they govern v2-rim (at 0.14) immediately while it remains wired in OPS-46, and carry forward unchanged to MOD-50 (matching MOD-50's own registry statement that the standing Dec 15 liquidity gate for blocks is separate and unchanged). Once MOD-50 clears its own heavy phase, Neon review, and holdout grade, MOD-50 replaces MOD-29 in the desk slot and inherits these forward gates; until then, MOD-29 stays bound by them.

## Question 5: Multiplicity Count and Holdout Status

Ruling: The >= 2024-10-01 blocks holdout (n = 14,638 K >= 3 priced rows) carries a minimum documented tally of 3 sequential build iterations comprising at least 7 holdout evaluations (with internal rim-build variant counts unaudited off-git). The >= 2024-10-01 holdout is PERMANENTLY SPENT for any further blocks certification or tuning; no sealed vault exists for MOD-15 / MOD-29.

1. Documented multiplicity tally behind the +0.00027 (CI [-0.00010, +0.00066]) uplift read:
- MOD-15 (v1): 1 primary holdout grade (c* = 0.11, P = 0.988).
- Stage-2 (v2): 1 primary holdout grade (c* = 0.10, P = 0.976) + 3 computed holdout sensitivities (S1 all-priced 0.10, S2 pooled Beta 0.12, S3 fit on raw 0.10) = 4 holdout evaluations.
- Rim build (v2-rim): 1 new 2-covariate block (covariates selected via RUL-20261203 after reading v1's holdout failure) graded in 2 blend spaces (probability c* = 0.14, log-odds w* = 0.14) plus 1 frozen-calibration sensitivity (>= 2 distinct holdout checks, with any additional exploratory rim variants unaudited because RIM-EXPOSURE-REPORT.md is off-git).
- Minimum tally: 3 outcome-guided sequential builds / at least 7 documented holdout evaluations on the identical 14,638-row K >= 3 slice.

Statistical implication: Even at k = 1 (zero multiplicity penalty), the nominal 95% lower bound (-0.00010) already crosses zero (implied z ~ 1.4). Under any multiplicity correction across 3 sequential stages / 7+ evaluations, the adjusted lower bound moves well below zero. The +0.00027 point estimate is statistically indistinguishable from zero on this holdout.

2. Holdout status and sealed-vault check: No sealed vault exists on MOD-15 or MOD-29, and >= 2024-10-01 did not stay sealed (it was graded and used to direct design choices across v1, v2, and v2-rim). Status: >= 2024-10-01 is PERMANENTLY SPENT for one-shot certification of any further thin-blocks iteration. It may serve only as a paired-control / historical reference.

Boundary note regarding MOD-50's 2026-02-01 to 2026-04-12 holdout (without ruling on MOD-50): Because 2026-02-01..2026-04-12 lies temporally inside >= 2024-10-01, those dates were already included inside MOD-15 / MOD-29's 14,638 holdout rows (rim_graded_priced_rows.parquet). Therefore, 2026-02-01..2026-04-12 serves as a valid single-shot paired replacement test comparing MOD-50 head-to-head against frozen MOD-29, NOT an unseen-era family vault. True unseen-era certification for blocks requires untouched post-freeze 2026-27+ forward banked slates.

## Question 6: Governing Executable-ROI Standard and Disposition of the Comb Borrows

Ruling: RUL-20261203 Section 1.2's takeable-line standard (positive net executable ROI and log-growth at takeable timestamped lines net of costs) governs; the row's +1.90% ([-0.19%, +3.96%]) at consensus fair odds is rejected as an executable pass. Zero comb borrows block closing MOD-29's framework gate, while Borrow 1 is a mandatory pre-retention/pre-promotion audit and Borrow 2 is a program-level standard for MOD-50 and future prop builds.

1. Governing executable-ROI standard: RUL-20261203 Section 1.2 governs: positive net executable ROI and positive log-growth measured at takeable timestamped lines net of costs.

Why +1.90% ([-0.19%, +3.96%]) at consensus fair odds does NOT clear:
a. Consensus fair odds are devigged paper midpoints, not takeable executable lines; realistic bid-ask + fees would erode the +1.90%.
b. Even on its own frictionless paper basis, +1.90% (LB = -0.19%) fails the row's own cited "+2.0%-or-positive-LB" bar (whose source ruling is absent from git and unverified).

2. Disposition of the comb borrows (Items 1 to 3; 0 new model variants):
Comb scope caveat logged: Because the comb read only the registry row (not BUILD-REPORT.md, RIM-EXPOSURE-REPORT.md, or kill ledgers), its "no contradiction" remark reflects row text only and does not clear the off-git discrepancies noted in Questions 1-3.

Borrow 1 (Blind-under and blind-over control on identical K >= 3 priced rows at consensus and best-line venues separately): MANDATORY CONDITION BEFORE RELYING ON +1.90% OR RETAINING/PROMOTING MOD-29 at 0.14 (not a pre-closure blocker on MOD-29's ruling file); MANDATORY STANDARD FOR MOD-50. Run on the VM's rim_graded_priced_rows.parquet (and on forward shadow fires): compute paired model ROI - blind-under ROI with event/date-clustered 95% CI. If the paired CI contains zero (consistent with new-wagerproof's finding of +0.05 ROI points over blind-under), +1.90% is a blind-under base-rate artifact rather than model skill.

Borrow 2 (Harder naive recent-block-rate x expected-minutes NB baseline alongside the 0.75781 flat prior in the kill ledger): ADOPT AS PROGRAM-LEVEL KILL-LEDGER STANDARD FOR MOD-50 AND FUTURE PROP BUILDS; OPTIONAL DIAGNOSTIC ON CLOSED MOD-29. Reporting only a -0.1027 gain against a 0.75781 flat prior masks how thin the incremental rim gain (0.6566 -> 0.6551, 0.0015 LL) actually is against a basic player-rate x minutes model. Do not reopen MOD-29 to regenerate its ledger, but enforce this dual baseline on MOD-50 and future builds.

Borrow 3 (Empirical-bucket shape check near lines 0.5 and 1.5 vs. NB / zero-inflation pi = 0.00 check): LOW-PRIORITY OPTIONAL DIAGNOSTIC; out of scope for closed MOD-29, available as a dev check for MOD-50.

## Off-Git Blanks & Upstream Data-Defect Record (Audit Hygiene)

Upstream priced-frame defect (inherited from MOD-15, 16.8% attrition): 13,105 of 78,110 blocks frame rungs carry no player bridge or realized outcome (shared with MOD-14 / MOD-28 steals at 16.9%). Logged as an open upstream data-layer audit (DUCK-02 / OPS-38) required prior to any live blocks promotion; does not reopen MOD-29.

Declared off-git blanks (recorded blank, not estimated): mod-blk-v2/RIM-EXPOSURE-REPORT.md; mod-blk-v2/outputs/rim_kill_ledger_row.json; mod-blk-v2/outputs/rim_graded_priced_rows.parquet; verification of any off-git RUL-20261203-A file; source of the "+2.0%-or-positive-LB" ROI bar; rim population IQR (>= 0.16 floor); rim consensus LL on n = 14,638 (not printed in row, presumed 0.6449 from v2); v1/v2 paired uplift CIs; OPS-46 shadow decision files after Dec 3; shadow slates graded, shadow mean CLV, takeable-line executable ROI; MOD-50 post-Dec-11 heavy-phase status; and check_framework.py.

## Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod29-nba-blocks-v2-NEON-RULING.md and update MOD-29 in beezy-docs/WORKSTREAMS.md:
1. Artifact column: mod-blk-v2/BUILD-REPORT.md; mod-blk-v2/outputs/kill_ledger_row.json; beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md; beezy-docs/research_notes/mod29-comb/REPORT.md; beezy-docs/argon-rulings/2026-12-28-mod29-nba-blocks-v2-NEON-RULING.md (tag mod-blk-v2/RIM-EXPOSURE-REPORT.md and mod-blk-v2/outputs/rim_kill_ledger_row.json as PENDING GIT COMMIT).
2. Amended headline status: BUILT + GRADED (v2 stage-2 PARTIAL c* = 0.10 < 0.15; v2-rim REGISTRY-ATTESTED OFF-GIT: w = 0.14, uplift +0.00027 [-0.00010, +0.00066], FAIL-TO-KEEP / RULING-KILL under RUL-20261203 Section 1.2; operationally superseded in shadow-only mode by Luc's Dec 3, 13:59 CT override at 0.14, blend-only, behind Dec 15 liquidity gate, w_model = 0.00 live; Tier-1 execution hold / owner-overridden shadow-only blend witness, NOT Tier-2; holdout >= 2024-10-01 permanently spent).

This completes the OWED-BOTH framework backfill gate for MOD-29.
