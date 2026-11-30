# Argon ruling: Q4.2 amendment — rebuilt Arm S comparator (verbatim)

Source: Gemini notebook "Beezy fyi", new chat "Rebuilt Arm S Comparator Ruling" — https://gemini.google.com/app/0692345b84431208
Run: Nov 13, 2026, 1:23–1:29 PM CST (harness-measured). Packet: ~/workspace/beezy/argon-packets/armt-q42-amendment-2026-11-13.md (attached in full; SEND TEXT sent verbatim; the single question answered directly, no continuation needed).
Transcription: via the response's Export to Docs (https://docs.google.com/document/d/1ySA0oTat44SV0ebNcz1kOMDnw4OszJlEvKSJj6iSIBY/edit?tab=t.0), read in full (2 pages) and reproduced exactly, including original punctuation and dash usage inside the ruling text.
Saved verbatim before any summary, per house rule.

---

YES — the rebuilt-frame Arm S re-grade (cohort MAE = 4.9503 min, primary max band calibration |diff| = 0.0429, computed on case_frame.parquet) stands as the sole same-case comparator for the Arm T graded run, superseding Q4.2's exact-prediction-match assertion against predictions_export.csv.

Basis and Re-Derived Bars
- Governing Authority (Q1(i) & Q3(iii)): Q1(i) established that both Arm S and Arm T must draw their evaluation numbers from the single canonical rebuilt frame (case_frame.parquet), and Q3(iii) explicitly specified that if Arm S re-graded on case_frame.parquet moved off 4.96 min, the Q1 relative bar re-derives dynamically on the exact non-abstaining cases evaluated on that frame.
- Why Q4.2's < 1e-9 Assertion Was Erroneous: Q4.2's prediction-equality assertion rested on a false premise in the morning ruling—assuming that identical test-cohort inputs and designations implied identical Arm S predictions, while overlooking that Ridge regression coefficients depend on the 2021-22 through 2023-24 dev fit set (3,172 rows on the mirror frame vs. 3,151 rows on case_frame.parquet, with 28 mirror-only dev cases upgraded to Available pre-decision, 7 rebuilt-only dev cases, and 7 corrected dev designations). Reproducing predictions_export.csv to 4.6e-12 when refit on the mirror tree closes the mechanism completely.
- Active Comparator & Numeric Bars (Evaluated on Non-Abstaining Cohort Subset, n >= 150 of 227):
  - Canonical Comparator (case_frame.parquet, dev n = 3,151): Full-cohort Arm S MAE = 4.9503 min (26.4% cut vs. naive 6.7220 min; 2024-25 n = 126 MAE = 4.6694 min, 2025-26 n = 101 MAE = 5.3008 min); primary-population max band calibration |diff| = 0.0429 (<= 0.050 bar); cohort-band max calibration |diff| = 0.0409.
  - Relative MAE Bar: MAE_T <= 0.90 × MAE_S-same-cases on the non-abstaining evaluated cases (evaluating to <= 4.4553 min at 100% coverage on the full n = 227 cohort).
  - Absolute MAE Bar: MAE_S-same-cases - MAE_T >= 0.40 min on the identical non-abstaining evaluated cases.

Amended Q4.2 Precondition (Verbatim Pre-Registered Record)
Adopt your proposed form with one programmatic tightening so graded_run.py asserts deterministic reproduction of the canonical Arm S re-grade rather than dropping the numeric check altogether. Record the following verbatim in the pre-registered ledger:
2. Rebuilt Arm S Cohort Table, Invariance & Fit-Provenance Assertion — RULED IN (Mandatory Precondition, Amended Nov 13, 2026): Re-run Arm S on the locked canonical case_frame.parquet (dev n = 3,151 across 2021-22–2023-24; test cohort n = 227 across 2024-25–2025-26) before --graded opens and publish the rebuilt Arm S cohort table (overall n = 227, 2024-25 and 2025-26 season splits, and calibration-by-band table) alongside the Arm T grade. Enforce programmatic assertions verifying:
1. Cohort Outcome & Membership Invariance: Exact 227-row case_id match against predictions_export.csv with identical ground-truth outcomes (games_missed, baseline_minutes, realized_minutes within < 1e-9) and identical Arm S designations across all 227 cohort cases;
2. Fit Provenance & Canonical Re-Grade Pin: Recording of the canonical case_frame.parquet SHA-256 hash and dev fit row count (n = 3,151) in the grade artifact, alongside programmatic verification that the canonical Arm S re-grade reproduces cohort MAE = 4.9503 min (within 1e-6), primary max band calibration |diff| = 0.0429 <= 0.050, and cohort max band calibration |diff| = 0.0409; and
3. Dual Reporting & Single-Comparator Verdict Rule: Both the legacy mirror-export comparator (cohort MAE = 4.96 min, primary calibration = 0.045) and the canonical rebuilt comparator (cohort MAE = 4.9503 min, primary calibration = 0.0429) are reported in the grade artifact for audit lineage, with the Arm T pass/fail verdict and Q1 bars (MAE_T <= 0.90 × MAE_S-same-cases and MAE_S-same-cases - MAE_T >= 0.40 min on the non-abstaining evaluated cases, n >= 150) computed strictly against the canonical rebuilt comparator only.

Clearance Status
With the frame lock recorded before backfill completion, the NBC corpus verified at 386/386 (complete = True), grade_t.py tightened and tested, Q4.4 pre-flight passing (40 zero-subject abstentions, evaluated ceiling 187 >= 150), Q4.3's 219 vs. 8 diagnostic exhibit implemented, and Q3's pooled FAIL preserved untouched with its lineage note, updating the Q4.2 assertion to the text above satisfies the final precondition and clears --graded to execute.
