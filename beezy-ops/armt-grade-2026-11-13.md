# Arm T graded run, Nov 13, 2026: EXECUTED under the amended Q4.2. Verdict: KILL.

## Verdict first

**Arm T is KILLED on the pre-registered Q1 bars.** The graded run executed end to end on the locked canonical frame against the canonical rebuilt Arm S comparator (the sole comparator under Argon's Nov 13 amendment ruling). Evaluated n = 187 of the 227-case cohort. Two bars pass, three fail, and the failures are not close:

| Bar (canonical comparator) | Required | Observed | Result |
|---|---|---|---|
| Evaluated n | >= 150 (abstention <= 33.9%) | **187** (abstention 17.6%) | PASS |
| Relative MAE | MAE_T <= 0.90 x MAE_S-same-cases (rel >= 10%) | T **4.6155** vs S **4.6989** on the same 187 cases = **+1.78%** | FAIL |
| Absolute MAE | MAE_S - MAE_T >= 0.40 min | **+0.083 min** | FAIL |
| Log-loss (tightened Q1 prong) | gain >= 0.010 nats AND date-clustered paired p < 0.05 | gain **-0.2210 nats**, p = **0.9998** (118 date clusters) | FAIL |

Arm T's point predictions are marginally better than Arm S on the shared cases (+1.8% MAE, a fifth of the required margin), and its band probability distribution is actively worse than the dev empirical base-rate distribution it had to beat (Arm T log-loss 1.3485 vs base-rate 1.1275). The informational S+T combiner (weight 0.58 fitted on dev) lands at MAE 4.6223, between the two arms and far off the bar; no bar reads it.

## What was run

- **Code state:** PR #261 branch `feat/arm-t-graded-run`, remote head `d861ba2` (local commits `755605c` amendment + `8a8bdb1` step-9 fix; the executed files are blob-identical to the pushed snapshots, verified by read-back). PR #261 remains open and unmerged.
- **Interpreter:** `~/workspace/.pra-venv` (Python 3.12.3, pandas 2.2.3, pyarrow 17.0.0, numpy 1.26.4, scipy 1.11.4, sklearn 1.9.1), the requirements-pinned environment, per the prior chain's discipline (merge/loader verification had been done in `.minutes-venv`; gates and the run in `.pra-venv`).
- **Invocation:** `scripts/minutes_arm_t_run.py --corpus nbc --parsed-dir <stage2 corpus/parsed> --mentions-dir <stage2 corpus/mentions> --player-map <stage2 corpus/nbc_player_map.csv> --cases ~/workspace/arm-t-smoke-data/case_frame.parquet --reports-dir ~/workspace/arm-t-smoke-data/reports_gcs --arm-s-export ~/workspace/minutes-run-data/arm_s_index/predictions_export.csv --out ~/workspace/beezy/armt-grade-artifacts-2026-11-13 --graded --execute --workers 12`. The Decisions API key came from GCP Secret Manager (`gemini-api-key`) into the process environment only; it appears in no file or log.
- **Artifacts:** `~/workspace/beezy/armt-grade-artifacts-2026-11-13/` — `grade_artifact.json`, `t_predictions.csv` (358), `dev_t_predictions.csv` (204), `arm_s_predictions_rebuilt.csv`, `prose_audit.csv` (562).

## The amendment (STEP 1 and 2)

`arm_s_cohort_check` now implements Argon's amended Q4.2 verbatim in structure:

1. **Invariance over membership, outcomes, designations — not predictions.** Exact 227-row case_id match vs `predictions_export.csv`; games_missed identical; baseline/realized minutes within < 1e-9 (observed max diff 3.6e-15, float serialization noise); designations identical on all 227 after null normalization (the frame stores None, the CSV an empty field; the distributions match exactly: 86 Available, 46 Questionable, 13 Probable, 82 none). The old prediction-equality check is gone; a test now pins that export prediction drift is NOT gated, because predictions are fit-dependent (dev fit set 3,172 mirror rows vs 3,151 canonical rows).
2. **Fit provenance & re-grade pin.** The artifact records the frame SHA-256 and dev fit row count (3,151; n_train 3,151; fit seasons 2021-22 to 2023-24; no fallback). The check verifies the canonical re-grade reproduces cohort MAE = 4.9503, primary max band calibration = 0.0429 (<= 0.050), cohort max band calibration = 0.0409. Pins are stored at full precision in `arm_t_config.py` (4.9503365644069195 / 0.04293001945280883 / 0.04086340323502713) with Argon's stated tolerance of 1e-6; on the real frame they reproduce with zero difference.
3. **Dual reporting, single-comparator verdict.** The artifact carries both comparators (below); the verdict and every bar are computed strictly against the canonical rebuilt comparator (grade_t reads the rebuilt walk-forward predictions).

Tests: minutes suites 105 passed (20 of them the graded-run suite), adjacent suites 33 passed, all in `.pra-venv`. New tamper tests: an outcome perturbed by 0.01 min fails the gate; a changed designation fails; a dropped cohort row fails; the MAE pin moved by 0.001 fails; a shifted dev fit set fails. The amendment and the ruling are noted on PR #261 (comment 6863018442), and the pushed files were verified by blob-SHA read-back (all four match local).

## Execution incident (for the record)

The first `--execute` attempt (same day, minutes before the successful run) aborted at step 9 with an AttributeError: the dev combiner block merged a helper frame carrying `baseline_minutes` into `dev_fit`, which already has that column; pandas suffixed both copies and `row.baseline_minutes` raised. The path had never executed before (the prior chain stopped at the Q4.2 gate, and the block only runs with non-abstaining dev classifications). The abort happened after dev classification, before any test grading and before any artifact write, so nothing partial exists. Fix (commit `8a8bdb1`, pushed, PR comment 6863163212): the helper frame carries `case_id` + `s_pred_minutes` only. The combiner is informational only; no bar reads it. The fixed path was exercised end to end with a stub classifier (lock, amended check, slicing, preflight, dev calibration + combiner, test grading, exhibit, artifacts all completed) before the live re-run. A later attempt to append this grade's verdict as a PR comment timed out on the connector's approval card and was not performed; the PR record carries the amendment and the fix, and this deliverable carries the grade.

## Evidence

**Classifications and abstentions.** 562 classification rows: 204 dev-fit + 358 test, as registered. Live Decisions API calls: 484 (175 dev + 309 test). All 78 abstentions are the Q4 zero-subject rule (`zero_subject_items`): 29 dev, 49 test, of which 40 are in the graded cohort. Zero timeouts, zero HTTP errors, zero malformed responses. Cohort evaluated n = 187, exactly the ceiling the prior chain's pre-flight predicted (227 - 40).

**Both comparators (from the artifact).**

| Comparator | Cohort MAE | Primary max band calib \|diff\| | Cohort max band calib \|diff\| |
|---|---|---|---|
| Canonical rebuilt (SOLE comparator) | 4.9503 | 0.0429 | 0.0409 |
| Legacy export (lineage only) | 4.9575 (recorded as 4.96) | 0.0449 (recorded as 0.045) | n/a |

**Rebuilt Arm S cohort table (published with the grade, per amended Q4.2).**

| Population | n | Naive MAE | Arm S MAE | Cut |
|---|---|---|---|---|
| Cohort overall | 227 | 6.7220 | 4.9503 | 26.4% |
| 2024-25 | 126 | 5.9859 | 4.6694 | 22.0% |
| 2025-26 | 101 | 7.6403 | 5.3008 | 30.6% |

Calibration-by-band, rebuilt cohort: 4-9 diff +0.0240 (n=134), 10+ diff +0.0409 (n=93). Primary population (n=1,874): bands 0 / 1 / 2-3 / 4-9 / 10+ = +0.0204 / -0.0298 / -0.0167 / +0.0185 / +0.0429; no band flagged.

**Pre-flight (Q4.4).** 227 cohort cases checked, 771 admitted items all at or before their freezes, 0 stratum items admitted.

**Sensitivity exhibit (diagnostic, non-gating, per Q4.3).**

| Subset | Evaluated n | S MAE | T MAE | Rel | Log-loss gain |
|---|---|---|---|---|---|
| All evaluated | 187 | 4.6989 | 4.6155 | +1.78% | -0.2210 |
| Invariant-stamp 219 | 179 | 4.7045 | 4.6089 | +2.03% | -0.2027 |
| Moved-stamp 8 | 8 | 4.5737 | 4.7629 | -4.14% | -0.6306 |

The moved-8 subset (including the Embiid +960-minute case) grades worse on both measures, but the headline verdict does not turn on it: the invariant 179 also fail every performance bar by wide margins.

**Band behavior (factual, from the artifact).** Of the 187 classified cohort cases, the classifier's picked band was full_workload 89, heavy_restriction 52, out 41, light_restriction 5. Dev-fitted calibration (mean realized ratio by predicted band): out 0.785, heavy_restriction 0.720, light_restriction 0.840, full_workload 0.880. The distribution prong's failure is the decisive one: Arm T's probabilities lose to the dev base rates by 0.221 nats per case, so even a passing MAE margin would not have saved the run under the tightened prong — and the MAE margin was not there either (1.78% vs the 10% bar; 0.083 min vs the 0.40 bar).

**Q3 pooled FAIL lineage (untouched, as required).** Recorded entry stands: FAIL, 6.7% vs >= 10% on n = 1,947. The artifact records the rebuilt descriptive figures for lineage only (primary n = 1,874; naive 5.1037 -> Arm S 4.7571; descriptive pooled cut 6.79%), never as a re-grade.

## Program state after this run

Every precondition Argon set is now discharged: frame lock recorded before backfill completion; corpus 386/386 loader-verified; grade_t tightened and tested; amended Q4.2 asserted and passing; Q4.4 pre-flight passing; Q4.3 exhibit emitted. The graded run the program has been building toward since Nov 11 has executed, and Arm T fails it: the prose arm adds +1.8% MAE over the structured arm on identical cases and a band distribution worse than base rates. Under the pre-registered rules the verdict is KILL, computed strictly against the canonical comparator Argon designated.
