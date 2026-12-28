# Sonnet Fleet Verification, Batch 4: the 34 Wave 3 Neon Packs (Dec 28, 2026)

Plain summary: all 34 packs exist on their branches at the stated paths. Every pack's quoted bar and status text matches the current registry; the stale-ref problem the Mac session warned about did not reach the bar text in any pack. All 24 sampled evidence numbers traced exactly to documents on git, and every other cited source document exists on git except the ones the packs themselves disclose as not on git. Every blank or partial grade table carries its disclosure. Every question is answerable from its own pack, with three packs honestly flagging that one of their questions can only be answered as a question about the record because the underlying bar text is not on git. No pack failed. Fourteen packs carry notes, mostly citation-form issues and disclosed evidence limits, itemized below.

Verdict counts: VERIFIED 20, VERIFIED WITH NOTES 14, FAILED 0.

## Method

- Packs read through the GitHub API from branches beezy-ops/sonnet-neon-pack-mod<id>, file beezy-docs/retro/neon-queue/2026-12-27-mod<id>-neon-pack.md. All 34 returned 200.
- Bar check baseline: the current registry, ~/workspace/beezy/WORKSTREAMS.md on this VM. First I proved what "current" means relative to the packs' stated source: the landed registry's 34 rows are byte-identical to the refresh branch's rows (beezy-ops/sonnet-registry-refresh, the base the packs cite, at 60c00dce) except for the wave 2 comb-note sentence inserted in the status cell and the comb citation appended in the artifacts cell. So a pack that faithfully quoted the refresh registry quotes the current registry. I then compared each pack's bar/status sections against its current row sentence by sentence (normalized for the packs' declared ASCII-fication).
- Evidence check: 3 numbers traced per pack for 8 packs (24 numbers) into the source documents on git; for the other 26 packs, every cited source path was checked for existence on git (49 lane files across 28 lane directories on main, plus 3 files on the ops-183-attd-v2 branch, plus the argon-rulings directory).
- Grade tables and questions read for all 34.

## The stale-ref check (first-class, per the Mac session's warning)

No pack quotes a superseded bar. Positive freshness evidence, not just absence of staleness:

- MOD-39's pack found and applied the Dec 19 correction step note inside its own row (bias-gap cut 2.33%, not 2.2%; keep-bar ledger six failures of seven, not five) and used the corrected figures, quoting both the original text and the correction.
- MOD-45a's pack quotes the row's latest card run (the ~1.34 GiB memory-gate PENDING entry), the newest of the row's three card entries.
- MOD-01's and MOD-05's skip notes flag registry row text that is stale against git evidence (MOD-01's row still shows the Nov 25 parity re-sample as outstanding; git records it done, 14 of 14). The staleness they found is in the registry, not in the packs.

## Per-pack verdicts

| Pack | Verdict | Basis / note |
|---|---|---|
| MOD-01 | VERIFIED WITH NOTES | Skip recommendation, reasoning stated (operationalization row, no design fork). Note: closing it needs a Luc decision to extend the framework's explicit-skip provision to the Neon half, plus a registry update the pack specifies. |
| MOD-05 | VERIFIED WITH NOTES | Skip recommendation, reasoning stated (archiver, design already ruled by RUL-20261129 Step 1). Note: the ruling file it cites resolves on the refresh and docs branches' beezy-ops/argon-rulings, not on main's; the archiver cron's existence is unproven on git, disclosed in the pack. |
| MOD-06 | VERIFIED | Bars quoted from the row and CBB-MODEL-V1.md match the current row; sampled numbers traced (dev LL 0.5152 vs close 0.4507; holdout paired diff 0.0846; total ROI 8.2%). |
| MOD-11 | VERIFIED | Row quotes match, including the appendix full status cell; sampled numbers traced to PRICE-GRADE-2026-12-02.md (paired LL 0.0332 and 0.0537, cover ECE 0.1203). |
| MOD-12 | VERIFIED WITH NOTES | Skip recommendation (citation closure), reasoning stated. Both ruling files it relies on confirmed on git (RUL-20261202-E-neon-shard-taxonomy.md, RUL-20261202-G-neon-nhl-gl-v2-design.md). Note: the closure is a registry citation action, not a consult. |
| MOD-13 | VERIFIED | Bar wording matches the row verbatim (pooled LL +0.0055, 40 bps bar, ECE 0.025 bar); the pack's two-frames analysis is sourced from the build and OPS-39, both on git. |
| MOD-14 | VERIFIED WITH NOTES | Row quoted verbatim and matching. Note: the pack documents that MOD-14's own BUILD-REPORT states the bias direction backwards (the row is unaffected) and that the row's Dec 15 liquidity gate read is recorded nowhere on git. Sampled numbers traced to BACKTEST-REPORT.md as the pack cites (priced ECE 0.0315; 21,063 fires; ROI +2.67%). |
| MOD-15 | VERIFIED WITH NOTES | Row quoted verbatim and matching. Note: the pack discloses that one ruling the registry cites for this family is not on git under the name the registry uses. |
| MOD-16 | VERIFIED WITH NOTES | Row quoted verbatim and matching. Note: the pack shows the two governing rulings state different bars (Dec 1: slope [0.85, 1.15], ECE < 0.028; Nov 24: slope [0.75, 1.33], ECE <= 0.035, plus an n and shadow-duration requirement); collected as a conflict below. |
| MOD-17 | VERIFIED WITH NOTES | Row quoted verbatim and matching; sampled numbers traced (T-BAR quartile biases 2.29 / 7.69 and Guard 6.29pp in the build report; paired gain -0.01271 in BACKTEST-REPORT.md; kill-row 0.393463 / 0.406176 / 0.001926 exact). Note: the pack cites that kill-row file as "nba_kill_rows.json"; on main it is beezy-ops/backtest-program/outputs/kill_ledger_rows.json. Values exact, filename wrong. The pack also discloses that T-BAR-2's threshold is cut off in the git copy of RUL-20261201-C. |
| MOD-23 | VERIFIED | Bars and results match the row (points PASS Tier-2 blend-only; rebounds KILL on bias +2.56pp vs the 1.25pp bar); sampled numbers traced to the v1 BUILD-REPORT.md (n = 64,013; ECE 0.0116; 2,855 fires at -1.6%). |
| MOD-25 | VERIFIED | Row quotes match; sampled numbers traced to the v2 BUILD-REPORT.md (R3 LL 0.6834 vs consensus 0.6885, gain +0.0051, LB +0.0037; low-line slice gain +0.0029). |
| MOD-26 | VERIFIED | Row quotes match (control reproduces v2 exactly; V3a PASS Tier-2 blend-only); bar table copied from the build report, which exists on git. |
| MOD-27 | VERIFIED | Contract grade quotes match the row (Prong 1/2/3 FAIL figures); sampled numbers traced to final_grade.json (4,102 fires; roi 0.01131; paired -0.0051). |
| MOD-28 | VERIFIED | Row quoted verbatim and matching; sampled numbers traced to the v2 BUILD-REPORT.md (ECE 0.0040; IQR 0.1428; blend LL 0.67079). |
| MOD-29 | VERIFIED WITH NOTES | Bars A to F quoted from the row accurately. Note: the pack discloses that Bar E's (executable ROI) source is not on git, and that the verdict differs by bar set (collected below). |
| MOD-30 | VERIFIED | Shipped grades and bars match the row (intercepts +0.009 / +0.015 vs the 0.08 bar; ECE 0.0048 vs < 0.022; slope 1.041 in [0.88, 1.12]); ruling text on git. |
| MOD-31 | VERIFIED | Quotes match the row (assists c* = 0.22, uplift CI [+0.00011, +0.00074]; spread leg PASS vs the 4c bar; points c* = 0.04). |
| MOD-32 | VERIFIED WITH NOTES | Row quoted verbatim and matching (margin RMSE 13.354 vs bar 12.95 and kill 13.10; OT miss 6.43pp vs the 2.0pp kill line). Note: the preregistration and results files are not on git; the pack says so and labels every number as registry-sourced. The kill-line versus status tension is the pack's own flag, collected below. |
| MOD-33 | VERIFIED WITH NOTES | Quotes match both rows. Note: same disclosure pattern as MOD-32 (per-fold and per-market detail not on git, stated in the pack). |
| MOD-34 | VERIFIED | Gate quotes match the row (G3 ECE 0.022450 vs 0.019738, delta +0.002712 against the +0.002 guard; G1/G2/G4 PASS). |
| MOD-35 | VERIFIED | Status and gate quotes match the row (Variant B GATE PASSED IN FULL; G3 ECE 0.013804); the missing forward bar is the row's own gap, put to Neon as Question 1. |
| MOD-36 | VERIFIED | Quotes match the row (B1 gain +0.00061 vs the +0.0008 bar; B3 slope 0.631 vs band [0.88, 1.12]); B2's missing pass condition is the row's gap, disclosed. |
| MOD-39 | VERIFIED | The strongest freshness evidence in the batch: the pack caught and applied the Dec 19 in-row correction (2.33%, six of seven) and quotes the keep bar from the MOD-65 row as the row directs. |
| MOD-41 | VERIFIED WITH NOTES | Status quotes match the row (keep bar failed on every prong; ML -0.0011, z -0.17). Note: the pack states plainly that the keep bar's numeric thresholds are not in the row or on git, so it cannot quote them; Question 2 asks whether the bar can be stated. |
| MOD-45a | VERIFIED | "No bar stated in the row" is accurate; the one bar-like object (the protocol code's claim rule, n >= 100 and >= 40 games with interval above zero) is cited to grading_protocol.py, confirmed on git. |
| MOD-45b | VERIFIED | Status quoted verbatim and matching; the parent bar and the witness question are sourced and labeled. |
| MOD-49 | VERIFIED | The preregistered bar (B1 to B5, locked Dec 11) is quoted verbatim and matches the row; grade table blank with the reason stated (no fit has run). |
| MOD-50 | VERIFIED | Preregistered bars quoted verbatim and matching the row and its appendix; blank grade disclosed as by construction. |
| MOD-51 | VERIFIED WITH NOTES | Dev-gate quotes match the row exactly. Note: the build package and report are not on git; the pack discloses this up front, labels its evidence table a transcription of the row, and asks (Q7) whether a design pass on the row text suffices. |
| MOD-52 | VERIFIED WITH NOTES | Every number the row writes is quoted accurately. Note: the pack states plainly that the B1/B2/B3 bar text is not in the row and cannot be quoted; it lists every candidate bar from its source without choosing and asks Neon to name the governing bar (Q1). |
| MOD-53 | VERIFIED WITH NOTES | Gate quotes match the row (slope 1.277 vs [0.85, 1.15]; ECE 0.00306; B4 count floor 5,000 vs 4,526 rows). Note: build report and code are on the VM, not git; disclosed, and Q6 asks whether the review proceeds on the row text. |
| MOD-59 | VERIFIED | Bars quoted verbatim and matching the row, including the engaged-window gate (slope 1.058 +/- 0.508, ECE 0.0070) and the frozen B1-B4 holdout bars. |
| MOD-60 | VERIFIED | Bars quoted verbatim and matching the row (preregistered B1-B4; tier-check slope 0.559, c_oos 0.246 at t 1.42 vs the t >= 2.0 bar; delta LL -0.00026 vs the -0.0005 / -1.96 bar). |

## Evidence tracing detail (the 8 sampled packs)

24 numbers, 24 traced exactly: MOD-06 (3, CBB-MODEL-V1.md on main), MOD-11 (3, PRICE-GRADE-2026-12-02.md), MOD-14 (3, BACKTEST-REPORT.md, the source the pack names for them), MOD-17 (3 sets: build report, BACKTEST-REPORT.md, kill_ledger_rows.json), MOD-23 (3, v1 BUILD-REPORT.md), MOD-25 (3, v2 BUILD-REPORT.md), MOD-27 (3, final_grade.json), MOD-28 (3, v2 BUILD-REPORT.md). No estimated numbers found in any pack; numbers sourced from registry text alone occur in MOD-32, MOD-33, MOD-36, MOD-51, MOD-53, MOD-59 and MOD-60, and in each case the pack says so in the section heading or the table's source label.

For the other 26 packs, cited-source existence: 49 of 49 lane files the packs cite under beezy-ops/ on main exist; the 3 files MOD-45a cites under ops-183-attd-v2 exist on that lane's branch; the ruling files the skips and packs rely on (RUL-20261201-B, RUL-20261201-C, RUL-20261202-E, RUL-20261202-G, RUL-20261202-H, RUL-20261203) exist in beezy-ops/argon-rulings on main, and RUL-20261129-nfl-fundamental-engine-review-verbatim.md exists on the refresh and docs branches. One registry-level citation gap, not a pack error: RUL-20261204-A, cited by ID in the MOD-39 and MOD-41 rows, has no standalone file under that ID in argon-rulings on main, refresh or docs (75 files listed); both packs work from the row text, which they quote accurately.

## Decisions and bar conflicts the packs raise (collected, one line each)

1. **Which Tier-2 bar governs** (the session's named question; MOD-23 Q1, MOD-25 Q1, MOD-26 Q1, and in assists form MOD-52 Q1): the build-report bars (ECE < 0.030, slope [0.85, 1.15], bias < 1.25pp), the Dec 1 ladder (slope [0.80, 1.15], bias <= 1.5pp), and per-market ruling bands ([0.88, 1.12]) all exist on git and disagree; each CBB props row was graded against one of them without the registry saying which governs.
2. MOD-06 Q2: whether RUL-20261202-H's "kill CBB-GL for 2026-27" reaches MOD-06, a different build the ruling was not written about (Neon; Luc if scope widens).
3. MOD-29 Q2: the row's verdict differs by bar set (RUL-20261203-A kills the blocks family for 2026-27; the report's own kill line at w < 0.13 does not, w = 0.14), under Luc's Dec 3 override restoring it as a 0.14 shadow witness; which bar set governs the recorded verdict (Neon).
4. MOD-32 Q2 / MOD-33 Q1: two kill lines read as crossed on the rows' own numbers (margin RMSE 13.354 vs kill 13.10; OT miss 6.43pp vs kill line 2.0pp) while the status stands as BELOW BAR in refinement under the Dec 3 owner posture; disposition of the v1/v2 drive rows (Neon, then Luc).
5. MOD-59 Q2/Q3: on one dev panel the pooled gate failed (slope 0.076) and the engaged-window gate passed (slope 1.058) while Tier 2 failed (Tier 3, c = 0.00); which result governs whether the one sealed holdout grade proceeds (Neon).
6. MOD-17 Q1/Q4: four bar sets (A to D) bear on the row, and T-BAR-2's threshold is cut off in the git copy of RUL-20261201-C, so the translation lock's cap cannot be read from git (Neon; the ruling file itself is incomplete).
7. MOD-16 Q1/Q2: the Nov 24 freeze and the Dec 1 rule state different bars for turnovers, and the row's PASS rests on four of four gradeable bars with the price bar ungradeable (Neon).
8. MOD-52 Q1: B1/B2/B3 are named in the row but defined nowhere on git; Neon must name the governing bar before MOD-52 can be finally graded (Neon).
9. MOD-41 Q2: the Slot 6 keep bar's thresholds are not on git, so the bar cannot be quoted or ruled on from the record alone (Neon, from evidence outside git, or a registry repair).
10. MOD-45a Q1: no forward bar exists for the shadow card; a confirming statistic and threshold must be stated before the card's runs can grade the claim (Neon to propose, Luc to adopt).
11. MOD-35 Q1: no forward bar is stated for the Feb 28, 2027 SOG read (v2 vs v5 vs this refinement) (Neon).
12. MOD-39 Q0: whether the existing MOD-65 ruling already covers MOD-39, making a separate ruling unnecessary (Neon).
13. MOD-01: close the Neon half by explicit skip, which extends the framework's skip provision beyond the comb half it currently names, and update the row to record the Nov 25 parity result (14 of 14) the row still shows as outstanding (Luc).
14. MOD-05: close the Neon half by explicit skip (design already ruled by RUL-20261129); separately, whether the injury archiver's recurring cron exists is unproven on git and needs a liveness check, not a ruling (Luc / parent).
15. MOD-12: close the gate by citation: two Neon ruling files for this family exist on git and the row cites neither; a registry citation edit, no consult (parent, on Luc's word).

## What this batch did not check

Comb quality (batch 3's scope), the numbers inside the source documents themselves (traced, not re-graded), and anything that lives only on the VM or the desktop. Nothing was merged, no worker branch was edited, and no repo owner was contacted.
