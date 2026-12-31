# Framework Backfill Backlog (Dec 18, 2026)

Luc authorized the full framework repair package on Dec 18, 2026, backfill first. The framework: a build/model lane is not complete, and must not be reported complete, without four artifacts on disk: (a) its GitHub comb inventory (REPORT.md + INVENTORY.md) or an explicit skip note with a reason, (b) its Neon ruling file saved verbatim in `~/workspace/beezy/argon-rulings/`, (c) its build/grade report, (d) its registry row in WORKSTREAMS.md.

This file is the owed list produced by the first run of `~/workspace/beezy/text-audit/checks/check_framework.py` (Dec 18, 2026). The checker reads each MOD registry row and credits only artifacts the row actually cites and that exist on disk. An artifact that exists somewhere but is not cited in the row does not close the item; citing it does.

## Closure test (applies to every item below)

- OWED-COMB closes when the row cites a comb artifact that exists on disk (a `*-comb` REPORT.md or INVENTORY.md, or a `*-COMB-*.md` report), or the row gains an explicit comb skip note stating the reason.
- OWED-NEON closes when the row cites a ruling file that exists in `~/workspace/beezy/argon-rulings/` (or a cited `*RULING*.md` that exists on disk).
- Closure is verified by re-running check_framework.py and the row reading OK. Record each closure here with the artifact path that closed it.

## First-run result (Dec 18, 2026)

69 MOD rows scanned: 56 active, 13 closed. **All 56 active rows are owed at least one artifact.** Exit code 1 (FAIL), as designed. The audit-named debts are all present: MOD-56 (futures, OWED-BOTH; its Neon review has been owed since Dec 13, 2026 and no futures comb was ever run), MOD-62 through MOD-66 (OWED-BOTH; reported with no Neon pass), MOD-55, MOD-57, MOD-61 (OWED-BOTH; covered only by program-level rulings their rows do not cite as per-model reviews).

## Closures recorded (Dec 18, 2026, second pass)

Eleven closures: the ten owed Neon review passes and the MOD-56 futures comb. Each closure was recorded by citing the artifact in the model's WORKSTREAMS.md row and verified by re-running check_framework.py (second-run result below).

- MOD-56 comb CLOSED by `~/workspace/research_notes/nba-futures-comb/REPORT.md` + `~/workspace/research_notes/nba-futures-comb/INVENTORY.md` (named repo lianlianliann/nba-26-27-predictor rejected; nothing in the field beats MOD-56; cited on the MOD-56 row by the comb lane).
- MOD-55 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-55-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: VOID for classification, PROVISIONAL G0 FAIL; UNCLASSIFIABLE stands; identical zero-retune artifact-retention rerun is the gating next step.
- MOD-56 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-56-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: stands as final (Tier 3, c = 0.00; 2025 holdout stays sealed). With the comb above, MOD-56 is fully framework-closed and reads OK in the checker.
- MOD-57 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-57-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: VOID for classification, PROVISIONAL dev-gate FAIL; UNCLASSIFIABLE stands; artifact-retention rerun of the identical frozen design is the gating next step.
- MOD-61 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-61-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: stands as final (Tier 3 both markets, carries frozen at c = 0; receptions routed to one final conditional refinement check, zero-refit executable check first).
- MOD-62 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-62-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: light phase stands as final; heavy phase proceeds as frozen.
- MOD-63 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-63-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: light phase stands as final; heavy phase proceeds as frozen, bar unchanged.
- MOD-64 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-64-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: light phase stands as final; heavy phase proceeds as frozen, per market, bar unchanged.
- MOD-65 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-65-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: design does NOT stand as written; heavy phase held for one preregistration correction (joint-MLE sigma_reg0 inside the OT mixture, plus a pre-vault dev OT-vs-regulation decomposition); MOD-39 Keep bar and the sealed-vault gate stand verbatim.
- MOD-66 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-66-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: stands as sound (Option B upheld, Option C closed; final Option A vs Option B ruling is Luc's).
- MOD-67 Neon CLOSED by `~/workspace/beezy/argon-rulings/MOD-67-REVIEW-NOTEBOOKLM-RULING-2026-12-18.md`. Disposition: light phase stands as final; heavy phase proceeds as specified (record the B3 w-star determination in the heavy-phase spec, since 2024 dev has no prices).

Still owed after this pass: the comb half for MOD-55, MOD-57, MOD-61, MOD-62, MOD-63, MOD-64, MOD-65, MOD-66, MOD-67 (each now reads OWED-COMB). No comb artifacts were manufactured for this bookkeeping pass; those closures need a real comb run or an explicit skip note per the closure test above.

## Second-run result (Dec 18, 2026, after the closures above)

69 MOD rows scanned: 56 active, 13 closed. **55 active rows still owed at least one artifact** (was 56). MOD-56 reads OK, the only fully closed active row. Breakdown: OWED-COMB 18 (was 9), OWED-NEON 2 (unchanged), OWED-BOTH 35 (was 45). Exit code 1 (FAIL), as designed, until the burn-down clears.

## Burn-down list: active rows owed (55)

### OWED-COMB (Neon cited, comb missing): 18
MOD-04, MOD-42, MOD-43, MOD-44, MOD-45, MOD-46, MOD-47, MOD-48, MOD-54, MOD-55, MOD-57, MOD-61, MOD-62, MOD-63, MOD-64, MOD-65, MOD-66, MOD-67

### OWED-NEON (comb cited, Neon ruling missing): 2
MOD-03, MOD-58

### OWED-BOTH (neither artifact cited): 35
MOD-01, MOD-05, MOD-06, MOD-11, MOD-12, MOD-13, MOD-14, MOD-15, MOD-16, MOD-17, MOD-23, MOD-24, MOD-25, MOD-26, MOD-27, MOD-28, MOD-29, MOD-30, MOD-31, MOD-32, MOD-33, MOD-34, MOD-35, MOD-36, MOD-39, MOD-41, MOD-45a, MOD-45b, MOD-49, MOD-50, MOD-51, MOD-52, MOD-53, MOD-59, MOD-60

## Historical record: closed rows also missing citations (13, not exit-gating)

MOD-02, MOD-07, MOD-08, MOD-09, MOD-10, MOD-18, MOD-19, MOD-20, MOD-21, MOD-22, MOD-37, MOD-38, MOD-40 (all OWED-BOTH). These lanes are closed; the missing citations are recorded here so the gap is visible, not silent. Closing them is optional citation repair, at the parent's discretion; they are not part of the active burn-down.

## Priority order for the burn-down

Work in the order the retro cycles already use (money-proximity to the hurdle, then correctness risk). The named audit debts went first as a group because Luc has already seen them: MOD-56 (futures comb, this morning's repo first, plus its owed Neon pass), then the owed Neon passes for MOD-55, MOD-57, MOD-61 and the MOD-62 to MOD-66 light phases. All of those Neon passes and the MOD-56 comb closed on Dec 18, 2026 (see Closures recorded above; MOD-67's pass closed the same day). What remains of the named group is the comb half for MOD-55, MOD-57, MOD-61, MOD-62 to MOD-67; then the remaining rows as their lanes next become active. A row whose lane is dormant and feeds no gate may be closed with an explicit skip note rather than a retroactive comb, provided the note states the reason; a row whose output anyone may still cite gets the real artifact.

## Addendum, Dec 26, 2026 (documentation catch-up; the Dec 18 snapshot above is preserved unchanged)

Re-ran check_framework.py on Dec 26, 2026 (documentation audit, DOCUMENTATION-AUDIT-2026-12-26.md): 70 MOD rows scanned, **57 active, 55 active rows still owed** at least one artifact. Only MOD-56 and MOD-58 read fully clean. The headline owed count has not moved since the Dec 18 second run (55), but the active population grew by one (56 -> 57) and three rows changed state underneath:

- **MOD-58 CLOSED fully** since Dec 18 (was OWED-NEON in the Dec 18 second run; now reads OK). It is the one net closure of the period.
- **MOD-24 improved from OWED-BOTH to OWED-COMB** (its Neon pass got cited; the comb is still owed).
- **MOD-68 opened as a new active row already owing its Neon ruling** (OWED-NEON), which is why the total stayed flat while MOD-58 closed.

Current breakdown (Dec 26, 2026): **OWED-BOTH 34** (MOD-01, 05, 06, 11, 12, 13, 14, 15, 16, 17, 23, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 39, 41, 45a, 45b, 49, 50, 51, 52, 53, 59, 60); **OWED-COMB 19** (MOD-04, 24, 42, 43, 44, 45, 46, 47, 48, 54, 55, 57, 61, 62, 63, 64, 65, 66, 67); **OWED-NEON 2** (MOD-03, MOD-68). No artifacts were closed by this bookkeeping pass; closing the 55 is the standing backfill program, sequenced by money proximity, not part of the documentation catch-up.

## Retro integration paragraph (for the parent to add to all three retro job bodies, verbatim)

FRAMEWORK COMPLIANCE (standing, added Dec 18, 2026): every cycle, run python3 ~/workspace/beezy/text-audit/checks/check_framework.py and treat its output as part of the inventory. Every active MOD row it flags (OWED-COMB, OWED-NEON, OWED-BOTH) goes on WRONG-LIST.md tied to that registry ID until the artifact exists on disk and is cited in the row. Never report a build or model lane complete, in the cycle report or anywhere else, unless all four framework artifacts are on disk: (a) the lane's GitHub comb inventory (REPORT.md + INVENTORY.md) or an explicit skip note with a reason, (b) its Neon ruling file saved verbatim in ~/workspace/beezy/argon-rulings/, (c) its build/grade report, (d) its registry row in WORKSTREAMS.md. A lane that reports completion with any artifact missing is a wrong item, not a completion. The backfill backlog is ~/workspace/beezy/FRAMEWORK-BACKFILL-2026-12-18.md; burn it down in money-proximity order and record each closure there with the artifact path that closed it.

## Addendum, Dec 30, 2026 (Neon-half skips accepted by Luc; the Dec 18 and Dec 26 snapshots above are preserved unchanged)

Luc accepted the batch-4 skip recommendations on Dec 30, 2026 (card tap, 11:14 AM CT: "Accept the three skips and close them"), extending the framework's explicit-skip provision to the Neon half for these three rows. Three OWED-NEON closures, each verified by re-running check_framework.py:

- MOD-01 Neon CLOSED by explicit skip: `~/workspace/beezy/argon-rulings/2026-12-30-mod01-NEON-SKIP-NOTE.md`, cited in the MOD-01 row. Reasoning: the Dec 27, 2026 skip pack (beezy-docs/retro/neon-queue/2026-12-27-mod01-neon-pack.md, branch beezy-ops/sonnet-neon-pack-mod01), verified in SONNET-FLEET-VERIFY-BATCH4-2026-12-28.md: MOD-01 is an operationalization row, not a model row; no design fork left to adjudicate. The row update also records the Nov 25, 2026 lined-saves parity re-sample (14 of 14) the pack specified.
- MOD-05 Neon CLOSED by explicit skip: `~/workspace/beezy/argon-rulings/2026-12-30-mod05-NEON-SKIP-NOTE.md`, cited in the MOD-05 row. Reasoning: the Dec 27, 2026 skip pack (beezy-docs/retro/neon-queue/2026-12-27-mod05-neon-pack.md), verified in batch 4: no per-lane design review owed; the design was ruled by RUL-20261129 Step 1 and MOD-05 implements it; the row has no model, bar or holdout.
- MOD-12 Neon CLOSED by citation (no new consult): `~/workspace/beezy/argon-rulings/2026-12-30-mod12-NEON-SKIP-NOTE.md`, cited in the MOD-12 row, which now also cites the family's existing ruling files `argon-rulings/RUL-20261202-E-neon-shard-taxonomy.md` and `argon-rulings/RUL-20261202-G-neon-nhl-gl-v2-design.md`. Reasoning: the Dec 27, 2026 skip pack (beezy-docs/retro/neon-queue/2026-12-27-mod12-neon-pack.md), verified in batch 4: Neon already ruled on this family; the closure is a citation repair, not a skip of review.

## Addendum, Dec 31, 2026 (MOD-49 Neon closure; the Dec 18, Dec 26 and Dec 30 snapshots above are preserved unchanged)

- MOD-49 Neon CLOSED by `~/workspace/beezy/argon-rulings/RUL-20261231-mod49-design-review.md`, cited in the MOD-49 row. Disposition: design and bars stand as final; heavy phase held on the memory gate plus the pre-fit locks. The row now reads AWAITING HEAVY PHASE (NEON DESIGN REVIEW COMPLETE — HELD ON 1.5 GB MEMORY GATE + PRE-FIT PANEL AUDIT), not final, and records the Q4(a) priors/T2 fallback condition, the Q4(b) 13,724-row reconciliation precondition, and the pre-fit amendment requirement (borrows 1-5, Class A / Class B split, variants-tried cap 3, zero holdout rescue, DNP/M>0 conditioning and Beta-calibrator scope checks). Verified by re-running check_framework.py (MOD-49 ACTIVE OK; 8 active rows still owed overall) and check_registry.py (PASS, 501 rows).

## Addendum, Dec 31, 2026 (MOD-45b Neon closure; the Dec 18, Dec 26 and Dec 30 snapshots above are preserved unchanged)

One OWED-NEON closure, verified by re-running check_framework.py (MOD-45b now reads OK; check_registry.py PASS, 501 rows):

- MOD-45b Neon CLOSED by `~/workspace/beezy/argon-rulings/RUL-20261231-mod45b-design-review.md` (Neon design review, Dec 31, 2026, pack `~/workspace/beezy/retro/neon-queue/2026-12-31-backfill-mod45b.md`), cited in the MOD-45b row. Disposition in one line: the claim does NOT stand as written — the row is demoted to PROVISIONAL — RAW-WITNESS ONLY (DE-VIG & RB-REBASE PENDING, OPS-195), 2024 reclassified DESCRIPTIVE ONLY, honesty flags expanded 2 to 6, and the MOD-45b-hist-window-median vs MOD-45a-live-latest definition split recorded, all per the ruling's Q6(vi) in the same amendment. The ruling's buildable follow-ons (OPS-195 de-vigged re-grade, the 2026 audit, the forward pipeline fix) are executed in `~/workspace/beezy/MOD45B-RULING-EXECUTION-2026-12-31.md`.

## Addendum, Dec 31, 2026 (MOD-50 Neon closure; the Dec 18, Dec 26 and Dec 30 snapshots above are preserved unchanged)

- MOD-50 Neon CLOSED by `~/workspace/beezy/argon-rulings/RUL-20261231-mod50-design-review.md`, cited in the MOD-50 row. Disposition: design, holdout, and numeric bars stand as final; execution amended to the Track A/B split and the two-stage retirement. The row now reads AWAITING HEAVY PHASE (NEON DESIGN REVIEW COMPLETE — ROUTED TO DESKTOP RUNNER; PRE-FIT AMENDMENT & PANEL AUDIT PENDING), not final, no fit or grade claimed, and records the Track A (2025-26-complete bank, hard date ceiling 2026-04-12, desktop runner under the 1.5 GB floor with SHA-256 input parity) vs Track B (2026-27 shotdetail refresh, forward-only for Stage 2, desktop/residential egress only, stats.nba.com not an operable container fallback) split; the two-stage B4 retirement protocol (Stage 1 holdout pass plus dev-frozen w_dev OOS beat promotes MOD-50 to shadow co-runner; Stage 2 BestBook witness at >= 14 game days and >= 300 settled rungs plus owner sign-off before MOD-29 v2's 0.14 is retired); the >0.40 leakage quarantine; B1 paired with Borrow 1 (rim-feature null flag); Borrows 1/3/4 into the pre-fit amendment, Borrow 2 post-grade/dev-only (MOD-50v2 candidate), Borrow 5 rejected out of scope; and the 13,105-row panel reconciliation precondition. The ruling's desktop routing is recorded on the row as the design direction only: the desktop pipeline stays PAUSED at Luc's Dec 27, 2026 direction, nothing was routed to it, and resuming it for MOD-50 is Luc's separate decision. Verified by re-running check_framework.py (MOD-50 ACTIVE OK; 6 active rows still owed overall) and check_registry.py (PASS, 501 rows).

## Addendum, Dec 31, 2026 (MOD-51 Neon closure; the Dec 18, Dec 26 and Dec 30 snapshots above are preserved unchanged)

- MOD-51 Neon CLOSED by `~/workspace/beezy/argon-rulings/RUL-20261231-mod51-design-review.md`, cited in the MOD-51 row. Disposition: the A/B verdict stands as final; B1 witness lock, B3+B4 triage, and the tightened re-gate govern any refinement. The row retains its verdict (NEITHER ARM CLEARS; BOTH ARMS ARE LEADS; 2026 HOLDOUT SEALED FOR BOTH) with NEON POST-GRADE DESIGN REVIEW COMPLETE appended, and records (a) B1 (out-of-sample proportional vs power vs causal Platt de-vig shape test plus 0-snap/DNP parity audit) as a mandatory pre-refinement and family-wide witness precondition for MOD-51 / MOD-45 / MOD-45b, (b) the B3 + B4 read-only triage before any Arm A Platt test or Arm B Phase-2 build, (c) variants_tried = 2 baseline with the family cap <= 5 on spent 2024 and the tightened w_2023 OOS LB95 > 0.00000 re-gate, and (d) the 2026 unseal preconditions (untouched Weeks 13+ backfill clearing n >= 2,500 settled rows, a single champion clearing the tightened dev bar, and the spent-2025 non-catastrophe screen). Verified by re-running check_framework.py (MOD-51 ACTIVE OK) and check_registry.py (PASS, 501 rows).

## Addendum, Dec 31, 2026 (MOD-45b OPS-195 outcome; the addenda above are preserved unchanged)

- OPS-195 RAN Dec 31, 2026 (`~/workspace/beezy/backtests-dec11-lane6/run_ops195_devig.py`, results `ops195_results.json`, design_fingerprint 34750de567dccd36): MOD-45b is CLOSED AS REJECTED (VIG ARTIFACT). Governing screen, served (post-RB-revert) blend vs de-vigged witness on the 2025 outlier shard: paired gain -0.01097, game-clustered 95% CI [-0.01714, -0.00449] (reps=5000, seed=42); the vig-subtraction control reads -0.00015 (the model leg adds nothing past vig subtraction), and the Q5 robustness grid was NOT run (the frozen cell died, per the ruling). Witness note: the de-vig witness OPS-195 used is causal Platt; the family-wide B1 shape audit (`backtests-dec11-lane6/b1_devig_audit.json`, artifact_sha256 3e2a6c078dc2c6) confirmed Platt on shape (no candidate cleared the dual-season switch rule), but its 0-snap parity check FAILED on a cross-panel position-label mismatch (4 zero-snap rows per season labeled WR/TE in the lined panel but RB in the MOD-45 spine; no pipeline drops 0-snap rows, and OPS-195's all-position spine population contains all of them), so B1's formal lock stays UNLOCKED pending the MOD-51 lane's label fix. Full record: `~/workspace/beezy/MOD45B-RULING-EXECUTION-2026-12-31.md`.

## Addendum, Dec 31, 2026 (MOD-52 Neon closure; the Dec 18, Dec 26 and Dec 30 snapshots above are preserved unchanged)

- MOD-52 Neon CLOSED by `~/workspace/beezy/argon-rulings/RUL-20261231-mod52-design-review.md`, cited in the MOD-52 row. Disposition in one line: v1 below bar stands as final with the amended diagnosis; R1 governs under Gate 1 plus the post-run checks; claims settle only on R4 forward tape. The row now reads v1 BELOW BAR (FINAL — NEON DESIGN REVIEW COMPLETE); R1 (w2-22r) QUEUED (DEV-GATE REFINEMENT PENDING OWNER SCHEDULING), and records (a) the amended defect diagnosis (raw generative overconfidence, s = 0.914, alpha = 0.0415 / variance loading 0.579, masked on dev by in-sample Beta compression b = 0.3639; holdout slope 0.734, bias +1.72pp, ECE 0.0206; B3 tie at w* = 0.26), (b) R1's post-run OOF checks (raw pre-Beta OOF slope floor 0.75, |bias| <= 1.5pp, causal OOF blend read with fold-frozen w_OOF; DEV-GATE PASS vs CALIBRATION REPAIRED classifications) and the R4 forward settlement requirement (n >= 1,500, >= 28 game days, >= 150 games, B1 calibration, B3 w_dev blend LB95 > 0), (c) the reordered sequence (Borrows 3 & 4 read-only hygiene and Borrow 1 Phase A ceiling screen before R2 and any R3 build; R3 hard kill if Phase A < +0.0015 nats or LB95 <= 0; Borrow 2 deferred out of scope), and (d) the permanent historical restriction to outcome-validated joins, the pre-citation attrition manifest requirement, and the forward canonical player_id crosswalk lock. The ruling's step-1 read-only audits ran the same day (`~/workspace/beezy/MOD52-STEP1-AUDITS-2026-12-31.md`): tape player_assists one-sided share 22.57% at record level (R4's two-sided gate is the control; the panel is two-sided-complete by construction); panel snapshot timing is tight (median update 2.0 min before tip) and market log loss is flat across staleness tiers, so no staleness footnote was added to v1's grade; the RES-07 attrition manifest reads surname-collision attrition at 6.38% of the active-player base (dev window 7.50%), above the ruling's 2.0% threshold, so the permanent selection-bias footnote is appended to the row, noting the dropped pool skews toward high-assist starters (3.62 realized assists, 78.1% starters, vs 3.40 and 69.1% on panel rows). R1, Borrow 1 Phase A, R2 and R3 were not run; the desktop pipeline stays paused at Luc's direction.
