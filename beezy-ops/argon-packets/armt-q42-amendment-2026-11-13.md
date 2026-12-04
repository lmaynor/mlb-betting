# Argon re-consult packet: Q4.2 invariance assertion vs Q1(i) — one question

Assembled Nov 13, 2026. Follow-up to the frame-provenance ruling of the same day (chat "Ruling on Arm T Frame Choice"). Self-contained: every number is inline. Luc approved this re-consult Nov 13, 2026.

---

## SEND TEXT

One question, arising from executing your frame ruling this morning. Your Q1(i) instructed us to re-compute Arm S on the canonical rebuilt frame so every number in the graded comparison originates from one frame. Your Q4.2 precondition asserted what that re-computation would show: rebuilt Arm S predictions on the 227 cohort cases matching predictions_export.csv with max abs diff < 1e-9, cohort MAE = 4.96, calibration = 0.045. We executed Q1(i). The assertion does not hold, and the mechanism is proven, not conjectured:

Arm S is a Ridge regression fit on the frame's dev seasons (2021-22 to 2023-24), so its test predictions depend on the dev fit set, not only on the cohort cases' own inputs. Your packet's invariance evidence (and ours) covered the cohort's inputs and outcomes, which are indeed identical across frames. It did not cover the fit side. The complete tree changes the dev fit set: mirror frame 3,172 dev rows vs rebuilt 3,151. Twenty-eight mirror-only dev cases are upgraded to Available pre-decision on the complete tree and never form; 7 cases exist only in the rebuilt set; 7 shared dev cases carry corrected designations. Outcome fields on all 3,144 shared dev cases are identical. Proof of mechanism: rebuilding the case frame from the old mirror tree and running the identical walk_forward reproduces the export's cohort predictions to 4.6e-12. The export's Arm S was fit on the mirror frame; the canonical frame fits on a slightly different dev set, and every cohort prediction moves a little.

Observed on the canonical frame: all 227 cohort predictions differ from the export (mean 0.0956 min, max 0.2681). Cohort MAE is 4.9503, not 4.96 (cut 26.4% vs recorded 26.2%; naive 6.7220). Primary-population calibration max band |diff| is 0.0429, not 0.045; cohort-band calibration max is 0.0409. Season splits of the rebuilt cohort: 2024-25 n=126, MAE 4.6694; 2025-26 n=101, MAE 5.3008.

Everything else in your precondition set is satisfied: the frame lock is recorded (SHA-256 of case_frame.parquet, 5,365 rows / 227 cohort, asserted in the graded path, exit 2 on mismatch, locked before the backfill merge completed); the NBC corpus merge is complete and the loader reads 386/386, complete = True; the grade_t log-loss prong is tightened to your Q1 spec with tests proving it bites; Q4.4's pre-flight passes (all 227 freezes valid and at least 60 minutes pre-tip, every admitted item at or before its freeze, zero migration-stratum items admitted; 40 of 227 cohort cases are zero-subject abstentions, so the evaluated-n ceiling is 187 against the 150 bar); Q4.3's sensitivity exhibit is implemented; Q3's pooled FAIL stands untouched, with the provenance note only (rebuilt primary n=1,874, descriptive pooled cut 6.79%, lineage only). The graded run has NOT executed; the runner stops at the Q4.2 assertion, as it should.

THE QUESTION: Does the rebuilt-frame Arm S re-grade (cohort MAE 4.9503, primary calibration 0.0429, computed on case_frame.parquet under your Q1(i) instruction) stand as the same-case comparator for the Arm T graded run, superseding Q4.2's exact-match assertion, with the bars re-deriving per your Q3(iii) rule (relative target <= 0.90 x MAE_S-same-cases, evaluating to <= 4.4553 at 100% coverage on the rebuilt comparator, alongside the >= 0.40 min absolute prong)? And state the amended form of the Q4.2 precondition exactly as it should read in the pre-registered record: our proposed form is outcome-and-membership invariance (227 identical case_ids, identical outcomes, designations unchanged on all 227) plus fit provenance recorded (dev fit set identified by frame hash) plus both comparators reported in the grade artifact (export-recorded 4.96/0.045 and rebuilt 4.9503/0.0429), with the graded verdict computed against the rebuilt comparator only. Adopt that form, amend it, or replace it with your own exact text. Everything else in the frame ruling stands and is not up for relitigation.

---

## Evidence index (for the record; all numbers above are from these artifacts)

- Graded-run chain deliverable (gate failure analysis, mechanism isolation, rebuilt cohort table): ~/workspace/beezy/armt-graded-run-2026-11-13.md
- Frame ruling verbatim: ~/workspace/beezy/profitability/argon-armt-frame-VERBATIM-2026-11-13.md
- Frame packet (the invariance evidence as originally presented): ~/workspace/beezy/argon-packets/armt-frame-provenance-2026-11-13.md
- Code state: PR #261 (open) — arm_t_config.py frame lock, grade_t.py tightened prong, graded_run.py (lock assert, cohort check, pre-flight, exhibit), tests.
