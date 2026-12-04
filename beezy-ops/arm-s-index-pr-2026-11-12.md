# Arm S designation index PR + prediction export + the 137-case grade — Nov 12, 2026

**PR #242 — OPEN, unmerged (merging is Luc's call):** https://github.com/lmaynor/mlb-betting/pull/242
Branch `feat/arm-s-designation-index` off main `2c20d87f`. A completion comment with the full
equivalence census is posted on the PR.

## What landed in the PR

1. **The index, in repo code** (`nba/minutes_restriction/cases.py`): `build_designation_index`
   pre-groups the normalized reports frame by `(name_key, team_code, game_date)` once;
   `select_designation(..., index=...)` scans only the player-game's own ≤13-version group;
   `build_cases` builds the index once and routes all of its selections through it. Cutoff,
   last-eligible-winner, and last-in-frame-order tie-break semantics are unchanged; without an
   index, `select_designation` runs the original full-frame scan verbatim (kept as the
   reference path). The full graded configuration now runs end-to-end in **66 seconds** on the
   stock CLI — the pre-index CLI burned 52 CPU-minutes without finishing, which is why the
   Nov 11 graded run needed the run-time monkeypatch.
2. **Per-case prediction export** (`scripts/minutes_arm_s_backtest.py`):
   `--export-predictions <path>` writes the walk-forward predictions joined with each case's
   designation, `decision_report_ts`, absence/injury class fields (CSV) — the fields Arm T
   wiring needs. Default behavior (no flag) unchanged.
3. **Tests:** 4 new (index-vs-scan battery incl. same-timestamp ties and the exact-cutoff edge;
   build-level indexed-vs-scan frame equality with the index forced off; CLI export shape).
   `tests/test_minutes_arm_s.py` + `tests/test_minutes_arm_t.py`: **49 passed**.

## Equivalence — Argon's standard, and then the full census

- **The 1,947 graded test cases (Q2 merge prerequisite): 1,947 selection calls replayed
  against the original scan, 0 mismatches** (None-ness, designation, decision_report_ts,
  report_reason, reason_cat all compared; 122 of the 1,947 graded selections are Nones, so
  the None path is covered, not just hits). Artifact: `equivalence.json`.
- **Full census:** the graded configuration's `build_cases` makes **94,164 unique selection
  calls** over the five seasons, partitioned by result shape: 8,242 hits, 38
  group-exists Nones, 85,884 no-group Nones. Every hit was replayed against the scan
  (graded hits inside the phase-1 replay; test-season remainder 1,973 and dev-season 4,444
  in supplementary replays) and every group-exists None was replayed (38; 19 test / 19 dev):
  **8,280 empirical replays, 0 mismatches.** The 85,884 no-group Nones are proven rather
  than replayed: the index key set was verified identical to an independently built
  row-level `(name_key, team_code, game_date)` triple set from the 798,256-row frame
  (67,404 triples, 0 violations), so for those keys the scan's candidate set is empty and
  both implementations return None by construction. Summary artifact: `equivalence_full.json`.
- Provenance note, for the record: the supplementary replay script mislabeled two strata
  (a string-vs-date key bug in its bookkeeping) and died on a KeyError after completing the
  test-season hit stratum cleanly. The remainder was covered by two targeted scripts and
  the constructive proof above; every comparison itself was run by code that reconstructs
  proper date objects, and the census arithmetic closes exactly
  (8,242 + 38 + 85,884 = 94,164).

## Reproduction of the recorded verdict

Stock CLI on this branch (in-repo index, no monkeypatch), same graded inputs, same
fit/judge split: the report JSON matches the Nov 11 recorded report with **zero differing
fields** (whole-file walk, 1e-9 tolerance). n_cases 5,459 · n_train 3,172 · n_predictions
2,287 · pooled MAE cut **6.7%** · missed ≥4 injury cohort cut **26.2%** · calibration max
|diff| **0.045** · verdict **FAIL** (stands, per Argon Q3).

## The disputed 137 — Argon's merge rule applied

Population (harness-exact): non-game-2 test cases with `games_missed >= 4` and
`is_injury_return == False` — **n = 137**, all designation-class cases: 136 UNLISTED
absence spells (ESPN carried no DNP reason for the spell) + 1 NOT_WITH_TEAM.

| Test (Argon Q3) | Required | Observed | Result |
|---|---|---|---|
| MAE cut vs naive | ≥ 15.0% | **29.6%** (naive 5.756 → Arm S 4.053 min) | PASS |
| Calibration max band \|diff\| | ≤ 0.050 | **0.0509** (10+ band, n=49: pred 0.8205 vs realized 0.7696; 4-9 band, n=88: 0.0019) | **FAIL** |

Both prongs are required, so **the 137 do NOT merge. The specialist gate stays
`missed_games >= 4 AND injury-classified`, n = 227** — which also keeps Argon Q1's
Arm T scope (test n = 227, abstention cap ≤ 33.9%) exactly as ruled. The calibration
failure is by 0.0009 on the small 10+ sub-band; the number is reported as computed,
not rounded into a pass.

## MAE by missed cohort (the table the consult packet marked UNMEASURED)

Pooled test seasons, graded population n = 1,947, from the exported frame:

| Missed cohort | n | Naive MAE (min) | Arm S MAE (min) | MAE cut |
|---|---|---|---|---|
| 0-1 | 1,287 | 4.691 | 4.712 | **-0.4%** |
| 2-3 | 296 | 5.298 | 5.116 | **+3.4%** |
| 4-9 | 222 | 5.665 | 4.594 | **+18.9%** |
| 10+ | 142 | 7.442 | 4.654 | **+37.5%** |

(Harness bands alongside in `cohort_table.csv`: band 0, n=964, -0.1%; band 1, n=323, -1.5%.
The 0-1 result confirms Argon's decomposition point: Arm S is slightly worse than naive
there, not pinned at a zero-error floor.)

## Artifacts

Workspace: `~/workspace/minutes-run-data/arm_s_index/` — predictions_export.csv (2,287 rows),
arm_s_report_repro.json/.md, equivalence.json, equivalence_rest.json, equivalence_full.json,
dev_hits_replay.json, group_nones_replay.json, cohort_table.csv/.md, grade_137.json,
calls_recorded.pkl, and all driver scripts (run_equivalence.py, run_equivalence_rest.py,
run_dev_hits.py, run_group_nones.py, verify_nogroup_nones.py, grade_137.py).
GCS mirror: `gs://concrete-crow-445205-m4-mlb-data/NBA/minutes_restriction/arm_s_index/`
(19 objects, same set).
Fresh worktree used: `~/workspace/mlb-betting-arm-s-index` (the NBC coordinator's
worktree and the `NBA/news/nbcsports_archive/` prefix were not touched).
