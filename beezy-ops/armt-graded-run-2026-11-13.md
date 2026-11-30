# Arm T graded-run chain, Nov 13, 2026: STOPPED at the Q4.2 gate. The graded run was not executed.

## Verdict first

**No grade exists.** The chain ran in order and stopped at Step 3, before any classification: Argon's mandatory precondition Q4.2 (the rebuilt-frame Arm S invariance assertion) **fails on real data**. Running the graded run anyway would produce exactly the tainted run the chain instructions forbid. Everything upstream of the gate is done and verified: the NBC backfill merge is complete (386/386, loader-verified), the frame lock is recorded and asserted in code, the grade_t log-loss prong is tightened to the Q1 spec with tests proving it bites, and the Q4.4 pre-flight passes on the real corpus. The code lands as PR #261, open and unmerged. What is needed is a one-question ruling (Luc's or Argon's) on the failed assertion; the evidence and the options are below.

## The gate failure (Q4.2 invariance assertion)

The ruling requires rebuilt Arm S predictions on the 227 cohort cases to match `predictions_export.csv` with max abs diff < 1e-9, cohort MAE = 4.96, calibration = 0.045. Observed on the canonical frame:

| Check | Required | Observed |
|---|---|---|
| Max abs prediction diff, 227 cohort cases | < 1e-9 | **0.2681 min** (all 227 cases differ; mean 0.0956) |
| Cohort MAE | 4.96 | **4.9503** |
| Primary-population calibration max band \|diff\| | 0.045 | **0.0429** |

**Mechanism, proven by isolation.** Arm S is a Ridge fit on the frame's dev seasons, so its test predictions depend on the dev fit set, not only on the cohort cases' own inputs. The packet's invariance claim covered the cohort's inputs (identical, verified again here) but not the fit side:

- Rebuilding the case frame from the **mirror** reports tree and running the identical `walk_forward` reproduces the export's cohort predictions to **4.6e-12**. The export's Arm S was fit on the mirror frame.
- The dev fit sets differ between frames: mirror 3,172 dev rows vs rebuilt 3,151 (28 mirror-only dev cases that the complete tree upgrades to Available pre-decision, 7 rebuilt-only, and 7 shared dev cases with corrected designations). Outcome fields on all 3,144 shared dev cases are identical; only membership and 7 designations move.
- That small fit change shifts every cohort prediction by ~0.1 min on average.

**Materiality.** Small but not zero, and not nothing: rebuilt cohort MAE 4.9503 vs recorded 4.96, rebuilt cohort MAE cut 26.4% vs recorded 26.2%, rebuilt primary calibration 0.0429 vs recorded 0.045. Under Q3(iii) the bars re-derive from the same-case comparator (<= 0.90 x MAE_S-same-cases), so a rebuilt-comparator grade would use a 4.9503-based target at full coverage instead of 4.46. Whether that substitution is legitimate is the open question, not a detail to settle unilaterally.

**Q3 pooled FAIL provenance note** (the only addition the ruling permits; the verdict itself is untouched): on the rebuilt frame the primary test population is n = 1,874, and its descriptive pooled Arm S figure is a 6.79% MAE cut (naive 5.1037 -> Arm S 4.7571), recorded **for lineage only, never as a re-grade**. The recorded entry stands: FAIL, 6.7% vs >= 10% on n = 1,947.

## What completed, step by step

**Step 1, NBC backfill merge: DONE, verified by the loader itself.**
- Stage-2 snapshot taken from the finished pull (no drivers running; banked set 35 + 71 + 70 + 70 + 70 + 70 = 386; Anthony Lamb's checkpoint "failed" is superseded by his shard1 banking, as in stage 1). Fresh GCS export: 386 parsed files, 347 mentions files (downloaded via the storage client; the `gcloud` CLI was not on PATH in the exec shell).
- Delta vs the stage-1 manifest: exactly **201 players**; no stage-1 player missing from the new set (the registered red flag did not trigger).
- Merge (`~/workspace/beezy/nbc-merge-work/stage2/merge_stage2.py`, stage-1 logic with ownership seeded from stage 1's merged ledger): 87,128 banked rows in, **73,381 unique records** out, 13,747 cross-shard duplicates removed, 0 orphans, 0 owner-file-lacked. Mentions: 10,080 in, 10,080 out, all resolvable now, 0 pending.
- `merged_ledger_final.json` round-trips through the puller's real `CorpusLedger.from_jsonable` content-losslessly (seen set identical, player_seen identical as sets for all 386 players, counters identical; the only difference is list ordering inside player_seen, which is the puller's own serialization order).
- **The real Arm T loader reads the final corpus at 386 of 386, complete = True** (73,381 rows; 7,850 subject flag/name disagreements, handled by the loader's flag-OR-name rule as designed).
- Procedure step 6 done: the final merged ledger is swapped in as the evidence dir's `ledger_checkpoint.json`; the pre-swap file is kept as `ledger_checkpoint.json.pre-stage2-swap-2026-11-13.bak`. Stage-2 manifest at `~/workspace/beezy/nbc-merge-work/stage2/manifest.json`.
- Incident, for the record: an early verification attempt imported the puller module, which executes its driver at import (no `__main__` guard). It was killed within its resolution phase; the only write was 39 appended probe rows in `nbc_resolution.jsonl` (989 -> 1,028 lines). Ledger, progress, and corpus files verified untouched (checkpoint md5 identical to the pre-incident snapshot). No banking phase ran.

**Frame lock: DONE, before the merge completed, per Q3.**
- Canonical frame SHA-256: **86506b8a15703de7c6cd5f04bccf9b9876db4570ca96b2a4131b33786ad2ec53**; verified 5,365 rows and 227 cohort cases. Recorded in `arm_t_config.py` (CANONICAL_FRAME_*) and asserted by the graded path, which exits 2 on any mismatch.

**Step 2, grade_t tightening: DONE.**
- `paired_logloss_test`: per-case paired log-loss differences clustered by game date, CR1 cluster-robust variance, one-sided Student-t (G-1 df), fail-closed on < 2 clusters. `verdict_for_graded`: PASS requires n >= 150, rel >= 10%, abs >= 0.40 min, gain >= 0.010 nats, p < 0.05 (constants from GRADED_BARS). Legacy `verdict_for` untouched; `grade(..., graded=True)` selects the tightened path.
- Tests prove the prong bites: a synthetic case beating the base rate by 0.005 nats (passes the old bare inequality) grades **KILL**; a 0.05-nat gain concentrated on a single date grades **KILL** on the clustered p; an even 0.05-nat gain grades PASS. 99 minutes tests + 120 adjacent tests pass.

**Step 3 preconditions, status by item:**
1. Frame SHA-256 lock in runner + grade artifact: **wired and asserted** (dry-run lock check passes).
2. Rebuilt Arm S cohort table + invariance assertion: table computed (below); **assertion FAILS** (see above). This is the stop.
3. Sensitivity exhibit: implemented (219/8 breakdown from the grade detail, diagnostic/non-gating); it has no grade to break down until the run happens. The 8 moved cases are identified by the frame-vs-export stamp comparison in code (Embiid +960 among them).
4. Q4.4 pre-flight: **PASSES** on the real corpus and frame, run standalone past the stop point for diagnostic completeness: all 227 cohort cases have a valid freeze <= tip - 60m; 771 admitted subject/mention items checked, every published_ts <= freeze; **0 stratum items admitted**. Loader accounting on the cohort: 40 of 227 cases are zero-subject abstentions under the Q4 rule, so the ceiling on evaluated n is 187 before any API abstentions; the bar needs n >= 150, leaving headroom of 37. 28 cohort mention references are unresolvable (the inert diagnostic-probe keys from stage 1; the loader skips them by design).

Rebuilt Arm S cohort table (computed on the canonical frame; this is the table Q4.2 requires to be published alongside the grade):

| Population | n | Naive MAE | Arm S MAE | Cut |
|---|---|---|---|---|
| Cohort overall | 227 | 6.7220 | 4.9503 | 26.4% |
| 2024-25 | 126 | 5.9859 | 4.6694 | 22.0% |
| 2025-26 | 101 | 7.6403 | 5.3008 | 30.6% |

Calibration-by-band, rebuilt: cohort bands 4-9 diff +0.0240, 10+ diff +0.0409 (max 0.0409). Primary population bands 0 / 1 / 2-3 / 4-9 / 10+: +0.0204 / -0.0298 / -0.0167 / +0.0185 / +0.0429 (max 0.0429, the figure compared against the recorded 0.045 above).

**Step 4, the graded run: NOT EXECUTED.** No Decisions API calls were made. No code state produced a grade.

**Step 5, PR: [#261](https://github.com/lmaynor/mlb-betting/pull/261)**, open, unmerged, base main, branch `feat/arm-t-graded-run`. Files: `nba/minutes_restriction/arm_t_config.py` (frame lock), `nba/minutes_restriction/grade_t.py` (tightened prong), `nba/minutes_restriction/graded_run.py` (new: lock assert, cohort check, slicing, pre-flight, classification, exhibit, artifact), `scripts/minutes_arm_t_run.py` (--graded --execute wiring), `tests/test_minutes_graded.py`. Implementation by agy (gemini-3.8-flash-high) from a written spec, diff reviewed line by line; two review fixes applied by hand (the calibration assertion now compares like-for-like primary-population values on both frames, and the informational combiner's dev weight is fit from an in-sample dev Arm S fit with provenance recorded, since walk_forward emits test predictions only). Pushed content read back and verified.

**Interpreters.** Merge + loader verification: `~/workspace/.minutes-venv` (Python 3.12.3, pandas 2.2.3, pyarrow 26.0.1, numpy 2.1.3) per the AGENTS.md pull recipe. Tests + all gate checks: `~/workspace/.pra-venv` (Python 3.12.3, pandas 2.2.3, pyarrow 17.0.0, numpy 1.26.4, scipy 1.11.4, sklearn 1.9.1), the requirements-pinned environment.

## The decision needed

The ruling's Q1(i) instruction ("re-compute Arm S on the canonical frame so every number originates from one single frame") and its Q4.2 assertion ("predictions match < 1e-9, MAE = 4.96, calibration = 0.045") cannot both hold: the first is an instruction, the second was Argon's expectation about what the re-computation would show, and the re-computation disproves the expectation because the fit set is frame-dependent. Options:

- **(a) Re-consult Argon with the fit-side evidence** (recommended). One question: does the rebuilt-frame Arm S re-grade (cohort MAE 4.9503, primary calibration 0.0429) stand as the same-case comparator under Q1(i), superseding Q4.2's exact-match assertion, with the bars re-deriving per Q3(iii)? The packet writes itself from the numbers above, and pre-registration discipline says the assertion's author resolves its failure.
- **(b) Luc rules the same directly** and the run proceeds on the rebuilt comparator; the Q4.2 assertion is amended in the deliverable record to a fit-aware form (e.g., outcome/membership invariance + report both comparators).
- **(c) Freeze the export predictions as the comparator** and grade Arm T's rebuilt-frame slices against them. Not recommended: it mixes frames inside one comparison, against Q1(i)'s single-frame instruction.

On (a) or (b), the run itself is unblocked immediately: the runner refuses correctly today only because `arm_s_cohort_check` raises; amending that one assertion to the ruled form is a small, reviewable change, after which `--graded --execute` runs end to end (562 classifications: 204 dev-fit + 358 test, of which the 227 cohort is graded).
