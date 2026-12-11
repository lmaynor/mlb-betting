# Argon consult packet: Arm T frame provenance — which case frame is canonical for the graded run

Assembled Nov 13, 2026. Self-contained: every number Argon needs is inline, with its artifact named. Argon has no repo access. This packet is ASSEMBLED ONLY; it is sent in a future session, not with this file's creation.

---

## SEND TEXT

Question for the notebook: the Arm T machinery build (Nov 12) found a provenance fork in the minutes program's case frame, and the build record left the call to you or Luc. The graded run cannot be specified until it is answered. Rule on it.

The recorded Arm S prediction export (2,287 rows) — the export your Q1/Q3 rulings graded, and the source of the locked comparator, cohort Arm S MAE 4.96 on n=227 — was built from a local mirror of 9,153 RotoWire report files. That mirror turns out to be a strict subset of the completed GCS backfill of 13,729 files (0 local-only, 4,576 GCS-only). Rebuilding the case frame from the complete tree changes the test population (primary n falls 1,947 → 1,874, because fuller reports upgrade some Questionable/Probable designation cases to Available before decision time and the case never forms) and moves the decision stamp on 215 of the 1,811 shared cases stamped in both frames. Every one of the 215 moves in the same direction: later. The mirror was missing reports, so the export's recorded decision time fell back to an earlier official report; the complete tree finds the later one. Median move +60 minutes, p90 +180, max +960.

The graded cohort itself is untouched in membership and outcomes: the Q1 cohort (test, missed ≥ 4, injury-classified, non-game-two) is the identical 227 case_ids in both frames, with identical games_missed, baseline, and realized minutes. But 8 of those 227 cases carry a different decision stamp on the rebuilt frame (one of them, an Embiid return, moves +960 minutes), and under your Q5 rule the decision stamp is the freeze for both arms — so on the rebuilt frame, Arm T's prose slice for those 8 cases freezes later and admits more prose than the stamp at which Arm S's recorded prediction was made.

Four questions, each needing a ruling, not a discussion:

Q1. Which frame does the Arm T graded run use, and what happens to Arm S's recorded grades? Options as the machinery left them: (a) rebuild the frame on the complete backfill and re-grade Arm S on it, so both arms' numbers come from one frame; (b) keep the export frame as registered, decision times as recorded, and grade Arm T against the recorded comparator. Or specify a hybrid exactly. Separately: does the exact cohort reproduction (same 227 cases, same outcomes) settle comparability despite the 8 moved freezes — and does your Q3 pooled FAIL ledger entry stand untouched under any of these, or does it get restated?

Q2. Is the packet's diff characterization (Section 3) sufficient for you to rule, or do you require a further diff audit before the graded run? If you require one, specify it exactly: what is computed, over which cases, and what result would change your Q1 ruling.

Q3. Must the frame choice be locked (pre-registered) before the NBC backfill merge completes — the last mechanical step before the `--graded` gate can open — or is locking it any time before the graded run executes sufficient? And if a graded run were executed on the frame you did not choose, what is its status: void, or valid with a stated discount? Include this sub-question: if Arm S is re-graded on the rebuilt frame and its cohort MAE moves off 4.96, do the Q1 bars re-derive from the new same-case MAE (your Q1 spec already contains "≤ 0.90 × MAE_S-same-cases"), or does the ≤ 4.46 target stay frozen?

Q4. Beyond the known gates (NBC corpus complete at 386/386, the grade_t log-loss prong tightened to your Q1 spec, Luc's go), do you add any precondition before `--graded` opens? For example: a with/without sensitivity report on the 8 moved-freeze cohort cases, or a restated Arm S cohort table on the chosen frame published alongside the Arm T grade.

Judge against your own standing rulings, which are not up for relitigation: Q1's bars and comparator lock, Q3's pooled verdict, Q5's decision-time definition and fallback amendment. The machinery is built and frame-agnostic; nothing about the loader changes with your answer. What changes is which numbers the graded comparison is allowed to use.

---

## 1. THE TWO FRAMES

| | Export frame (as recorded) | Rebuilt frame (complete backfill) |
|---|---|---|
| Reports source | Local mirror, **9,153 files** | GCS mirror, **13,729 files** |
| Relation | Strict subset of the rebuilt source (0 local-only files; 4,576 files exist only in GCS) | Superset |
| Case construction | The frame Arm S was graded on (Nov 11) | PR #242's `build_cases` over hoopR box scores (173,098 rows) + the complete reports tree, run Nov 12 |
| Recorded artifact | Arm S per-case prediction export, **2,287 rows** (`minutes-run-data/arm_s_index/predictions_export.csv`) | Full case frame, **5,365 cases** (`arm-t-smoke-data/case_frame.parquet`, checks in `case_frame_checks.json`) |
| Case mix | Test-season predictions (the graded set) | Designation 3,823 / return 829 / game_two 713; dev seasons 3,151 cases |
| Test primary n | **1,947** | **1,874** |

The dev-season frame is not part of the dispute: the export contains only test-season predictions, and both arms fit on dev under your Q5 split (2021-22 → 2023-24) regardless of this ruling. The fork concerns the test frame and the recorded Arm S comparator numbers derived from it.

## 2. OVERLAP ACCOUNTING (verified Nov 12–13 by direct join on case_id)

- Shared case_ids: **2,211 of 2,287** export rows.
- **76 export rows have no rebuilt counterpart.** All 76 are designation-class (58 in 2024-25, 18 in 2025-26). On the complete tree, fuller reports show those players Available before decision time, so the case never forms. This is the mechanism behind test primary falling 1,947 → 1,874 (a drop of 73 primary cases; the remaining 3 of the 76 sit outside the primary set).
- On all 2,211 shared cases, the outcome fields are **identical**: games_missed, baseline_minutes, and realized_minutes match exactly (max abs diff < 1e-9). Nothing about what actually happened on the court differs between frames.
- The designation string differs on **6 of 2,211** shared cases, each an upgrade at the later rebuilt stamp: 4× Questionable → Probable, 2× (Probable or Questionable) → Available. All 6 are missed ≤ 3 cases; none is in the graded cohort.
- **1,811** shared cases carry a decision stamp in both frames; **400** carry one in neither; **0** are stamped in exactly one. The 215 differences below are 215 of the 1,811.

## 3. THE 215 DIFFERING DECISION STAMPS, CHARACTERIZED

Decision time is your Q5 definition: the last official injury report published at least 60 minutes before tip; it freezes both the structured designation Arm S consumes and the prose window Arm T consumes.

- **Direction: 215 of 215 move later on the rebuilt frame. Zero move earlier.** Mechanism: the subset mirror was missing reports, so the export's decision time fell back to the most recent report the mirror happened to hold; the complete tree holds a later official report for the same game.
- **Magnitude:** median **+60 min**; p25 +60; p75 +120; p90 +180; max **+960 min** (16 h). Buckets: 109 cases at ≤ 60 min; 93 at 60–180 min; **none** between 3 and 12 hours; 13 at 12–24 h (12 of the 13 in 2024-25; 10 designation, 2 return, 1 game_two).
- **Population:** all 215 are test-season cases (2024-25: 169; 2025-26: 46). 212 of 215 are export test-primary cases.
- **By case class:** designation 194, return 18, game_two 3.
- **By games missed:** missed 0: 113; missed 1: 39; missed 2–3: 31; missed 4–9: 21; missed 10+: 11. So **183 of 215 sit in the pooled bands your Q2 ruling killed for the specialist screen (missed ≤ 3)**; 32 are missed ≥ 4.
- **Clustering:** 128 distinct players (most frequent: Jokic 9, Anthony Davis 8, Giannis 7, Aaron Gordon 7; no player above 4.2% of the set) across 92 distinct game dates. By team the largest share is Denver 30 of 215 (14%), then Golden State 24, Charlotte 16, LA Lakers 16. No single team, player, or date dominates; the pattern is what a uniformly incomplete mirror produces, not a localized corruption.

## 4. THE GRADED COHORT: EXACT MEMBERSHIP, 8 MOVED FREEZES

- The Q1 cohort (test seasons, missed ≥ 4, injury-classified, non-game-two) is the **identical set of 227 case_ids** in both frames, with identical games_missed, baseline_minutes, and realized_minutes. The n = 227 denominator your Q1 and Q3 rulings use is frame-invariant.
- **8 of the 227 carry a different decision stamp on the rebuilt frame:**

| Case | Season | Missed | Stamp move | Designation at stamp |
|---|---|---|---|---|
| Shaedon Sharpe | 2024-25 | 53 | +60 min | unchanged |
| Vince Williams Jr. | 2024-25 | 30 | +60 min | unchanged |
| Nick Richards | 2024-25 | 14 | +180 min | unchanged |
| Joel Embiid | 2024-25 | 7 | **+960 min** | unchanged |
| Tari Eason | 2024-25 | 13 | +120 min | unchanged |
| Kristaps Porzingis | 2024-25 | 8 | +180 min | unchanged |
| Brandin Podziemski | 2024-25 | 5 | +120 min | unchanged |
| Shaedon Sharpe | 2025-26 | 4 | +60 min | unchanged |

- The designation Arm S consumed is unchanged on all 8, and Arm S's inputs (designation, games missed, injury class, baseline) are stamp-derived but, for these cases, stamp-insensitive: its recorded predictions stand as computed regardless of frame. What moves is only Arm T's freeze. On the export frame, Arm T slices prose at the earlier stamp for these 8; on the rebuilt frame, at the later stamp, and up to 16 additional hours of prose becomes admissible for the Embiid case.
- Symmetric point in the other direction: the 219 cohort cases whose stamps do not move, and the 1,596 stamped shared cases overall whose stamps are identical, are unaffected by the choice. The entire dispute, for the graded comparison, reduces to these 8 freezes plus the principle of which frame is canonical.

## 5. THE RECORDED GRADES AND THE BARS (all computed on the export frame)

Arm S grades as recorded (your Q3 ruling: the pooled verdict stands as FAIL, unamended):

| Grade | Bar | Observed | Verdict |
|---|---|---|---|
| Pooled full-population MAE cut (n = 1,947) | ≥ 10.0% | **6.7%** (naive 5.10 → Arm S 4.76 min) | FAIL |
| Specialist cohort MAE cut (missed ≥ 4 injury, n = 227) | ≥ 15.0% | **26.2%** (naive 6.72 → Arm S **4.96 min**) | PASS |
| Cohort calibration, max band \|diff\| | ≤ 0.050 | 0.045 | PASS |

The 137-case merge grade (Nov 12, applying your Q3 merge rule to the non-injury missed ≥ 4 group, n = 137): MAE cut 29.6% (passes ≥ 15%), but calibration max band |diff| **0.0509 vs the ≤ 0.050 cap — FAIL by 0.0009** (10+ band, n = 49: predicted 0.8205 vs realized 0.7696; 4–9 band: 0.0019). The 137 do not merge; the specialist gate stays missed ≥ 4 AND injury-classified, n = 227.

The Q1 bars the Arm T graded run will be judged against (your Q1 ruling, encoded verbatim in `arm_t_config.py` GRADED_BARS on main):

- **Relative:** ≥ 10.0% MAE reduction vs cohort Arm S-alone on the identical non-abstaining cases (4.96 → **≤ 4.46 min**; your spec's own words: "if coverage is 100%, or ≤ 0.90 × MAE_S-same-cases").
- **Absolute:** ≥ 0.40 min on the same cases.
- **Distribution:** Arm T's 4-band log-loss on test beats the dev empirical base-rate log-loss by **≥ 0.010 nats, p < 0.05, date-clustered paired test**.
- **Sample:** n ≥ 150 non-abstaining of the 227 (abstention ≤ 33.9%).
- **Comparator lock:** cohort Arm S-alone (4.96) — never the naive predictor (6.72), never pooled Arm S (4.76).

## 6. STATE OF THE REMAINING GATES (context, not questions)

- **NBC corpus:** the pull is complete, **386 of 386 players banked** (87,128 records). The corpus merge is staged: stage 1 merged the first 185 players (40,782 records); the backfill merge of the remaining 201 players follows a registered 7-step procedure and ends with the loader itself reading 386/386, complete = True. Until then the graded runner refuses: `--graded` on an incomplete corpus exits 2, and on the wrong corpus exits 2 (both verified by execution during the build).
- **Log-loss prong wiring (open, known):** the shipped `grade_t.py` encodes only "Arm T log-loss < base-rate log-loss" (a bare inequality). Your Q1 spec requires the ≥ 0.010-nat margin and the date-clustered paired test at p < 0.05. The bars are already encoded in `arm_t_config.py`; tightening the grader to the spec is graded-run wiring that lands before the run, under either frame answer.
- **Machinery:** frame-agnostic. The Nov 12 smoke ran on the rebuilt frame (one self-consistent frame for both corpora) and is not a grade. PRs #242 and #243 are merged; the loader and config are on main.
- **Luc's go** on the graded run itself is a separate gate this consult does not touch.

## 7. THE OPTION SPACE FOR Q1 (as the machinery left it, stated neutrally)

- **(a) Rebuild and re-grade.** The graded run uses the rebuilt frame throughout; Arm S is re-graded on the complete backfill so every number in the comparison comes from one frame. Cost: Arm S's recorded cohort MAE may move off 4.96 (its predictions for shared cases are inputs-identical, but the re-grade's cohort is computed against the rebuilt frame's stamps and the 1,874-case primary population for any pooled restatement); the pooled FAIL would need an explicit disposition (restated, or kept as the export-frame ledger entry).
- **(b) Keep the export frame as registered.** The graded comparison uses the case set, decision times, and Arm S numbers exactly as recorded when the bars were set. Cost: the frame is known to be built on an incomplete mirror; 76 phantom designation cases and 215 known-late freezes stay in the registered record, and Arm T is graded slicing prose at freezes now known to be earlier than the true last-report-at-T-60 for 215 cases (8 of them in the cohort).
- **(c) A hybrid you specify** — for example: grade Arm T on the rebuilt frame against the recorded export-frame cohort comparator on the strength of the exact 227-case reproduction, with the 8 moved freezes handled by a stated rule. The prep side does not propose a hybrid; if one is right, its terms are yours to state exactly.

---

## QUESTIONS (rulings required, in this form)

**Q1 — Frame and restatement.** Rule (a), (b), or (c) with exact terms. Your ruling must answer all three parts: (i) which frame the Arm T graded run's case set and decision stamps come from; (ii) whether Arm S's cohort numbers (MAE 4.96, calibration 0.045) must be recomputed on that frame before they may serve as the comparator, or whether the exact cohort reproduction at n = 227 settles comparability as recorded; (iii) the disposition of the pooled FAIL (6.7%, n = 1,947): stands as the permanent ledger entry under any frame answer, is restated on the chosen frame, or carries a provenance note with both numbers.

**Q2 — Diff audit sufficiency.** State whether Sections 2–4 characterize the 215 differences sufficiently for your Q1 ruling. If not, specify the additional audit exactly: the computation, the case set it runs over, and the threshold or finding that would change your Q1 answer. "Insufficient" without a specified audit will be treated as sufficient.

**Q3 — Lock timing and wrong-frame consequences.** Rule: (i) the frame choice must be locked before the NBC backfill merge completes, or locking any time before the graded run executes is sufficient — pick one and say why in one sentence; (ii) a graded run executed on the unchosen frame is void, or valid with a stated discount — pick one; (iii) if Arm S is re-graded and its cohort MAE moves off 4.96, the Q1 target re-derives as ≤ 0.90 × the new same-case MAE, or stays frozen at ≤ 4.46 — pick one.

**Q4 — Added preconditions.** List any precondition you add before `--graded` opens, beyond: corpus complete at 386/386 (loader-verified), grade_t log-loss prong tightened to the Q1 spec and tested, and Luc's go. Candidates the prep side surfaces without endorsing: a with/without sensitivity grade on the 8 moved-freeze cohort cases reported alongside the headline grade; a restated Arm S cohort table on the chosen frame published with the Arm T grade; a hard rule that the graded run's frame hash (case_frame.parquet or its successor) is recorded in the grade artifact. Rule each in or out, and add any of your own.
