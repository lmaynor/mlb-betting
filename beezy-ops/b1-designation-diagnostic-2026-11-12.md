# B1 diagnostic on the designation-only class — Argon Q6 run (Nov 12, 2026)

**Verdict: B1 does not clear the Q6 standard. Two of the four required prongs fail, so per Argon's ruling the outcome is: log this artifact and close B1 permanently.** The diagnostic was run once, on the pure designation-only class, with the frozen PR #237 machinery. Nothing was merged, wired, or changed in any live cohort.

The two failures are the two that matter most. The blowout bucket, the entire point of B1, improves by only +0.076 minutes against a +0.350 bar. And the viability gate fails decisively: the B1-augmented model cuts naive MAE by 3.71% on this class, against a 10.0% requirement. B1's overall gain on this class is real (+0.175 min, date-clustered z = 3.50), but, exactly as on the return population, it concentrates in competitive games (+0.210) rather than blowouts. The blowout mechanism does not appear in the blowout bucket on either population.

## The four prongs (all four required; pooled test 2024-25 + 2025-26, n = 1,242 joined)

| Prong | Requirement | Observed | Result |
|---|---|---|---|
| 1. Blowout bucket (|spread| ≥ 9.5) | Improvement ≥ +0.350 min, n ≥ 150, positive in both test seasons | **+0.076 min**, n = 325; 2024-25: +0.006 (n = 164, MAE 4.531 → 4.525); 2025-26: +0.149 (n = 161, MAE 4.873 → 4.724) | **FAIL** (magnitude; n and both-seasons-positive conditions met) |
| 2. Competitive bucket (|spread| < 9.5) | Non-degradation, MAE change ≥ 0.000 min | **+0.210 min** (n = 917, MAE 4.697 → 4.487) | PASS |
| 3. Overall | Improvement ≥ +0.150 min with date-clustered one-sided z ≥ 1.96 | **+0.175 min** (MAE 4.698 → 4.523); z = **3.50**, clustered SE 0.050 over 304 game-date clusters, one-sided p ≈ 0.0002 | PASS |
| 4. Viability gate | B1-augmented model on the excluded class cuts naive MAE ≥ 10.0% | **3.71%** (naive 4.697 → B1 4.523) | **FAIL** |

Per-season overall (supplementary): 2024-25 +0.230 (n = 726); 2025-26 +0.098 (n = 516).

Viability, supplementary reading (combined missed < 4 pool, from the graded PR #242 prediction export: n = 1,583 non-game-2 test cases with games_missed ≤ 3, the 1,242 designation cases taking this run's B1 predictions, the rest keeping their graded Arm S predictions): naive MAE 4.805 → Arm S 4.788 (0.35% cut) → B1-augmented 4.635 (**3.53% cut**). Same conclusion under the combined reading: nowhere near 10%.

One more diagnostic fact: on this class, plain Arm S fit on the class alone is a hair worse than the naive baseline (−0.02%: Arm S MAE 4.698 vs naive 4.697). That matches Argon's packet decomposition (near-zero structured signal on dressed Questionable/Probable players); B1's features are the only thing in either arm that moves this class at all, and they move it in the wrong bucket.

For the record, the frozen `blowout.grade_b1` (the original auto-kill bars) run on this same class returns AUTO-KILLED: overall bar passed (+0.175 ≥ 0.15), high-spread bar failed (+0.076 < 0.35).

## Population construction

Cases were built by the frozen `cases.build_cases(box, reports)` over the identical local exports the graded runs used: hoopR player box scores (173,098 rows), the banked official-report CSVs (9,153 stamps, 798,256 rows, the graded Arm S run's own input set), and BettingPros spread partitions re-downloaded from GCS (1,366 day files, 159,600 quote rows; 6,184 games with a consensus closing spread, identical to the original run).

- Total cases built: **5,459**, exactly the graded population. By season and class (season_start: designation / game-2 / return): 2021: 697/114/125; 2022: 811/118/134; 2023: 871/141/161; 2024: 899/177/214; 2025: 639/163/195. The return and game-2 counts match the original PR #237 run season by season.
- Designation-only class, per the frozen definition: a played game whose decision-time designation (last official report at or before tip − 60 min) is Questionable or Probable, not a return case, not game-2, not on a COACH_DECISION spell, rotation baseline ≥ 15 mpg. Designation cases total 3,917; of those, **3,262 have games_missed in {0, 1}** (Argon's class: missed 0 = 2,478, missed 1 = 784; Questionable 1,886, Probable 1,376) and 655 have missed ≥ 2 and sit outside the class.
- Test-season class size before spread matching: **1,287** (2024-25: 759; 2025-26: 528), exactly the graded cohort table's pooled missed 0–1 test count. After consensus-spread matching (the frozen evaluation rule; unmatched cases leave both arms): 1,242 test cases joined, 3,054 of 3,262 class cases matched overall (93.6%). Fit set: dev seasons 2021-22..2023-24, n_train = 1,812 for both arms, single fit, no refit, Ridge alpha 10, ratio clip [0.2, 1.35] — the frozen protocol unchanged.
- Zero overlap with the killed return population by construction (case classes are disjoint in `build_cases`; a game that qualifies as a return case is a return case). The return population (n = 395) was not re-pooled into any verdict input. Bookkeeping only, side by side: return population overall +0.207 / blowout −0.228 (PR #237 run); designation class overall +0.175 / blowout +0.076 (this run). Both fail the blowout standard; the file on B1 is closed on both populations.

## Method and disclosed glue (no frozen code modified)

The run used a fresh detached worktree of PR #237's branch (`feat/minutes-arm-s-b1-blowout`) at `~/workspace/mlb-betting-b1-diag`. Three pieces of driver-side glue were necessary, all in the driver script, none in the frozen code:

1. **The frozen CLI cannot build this population.** `scripts/minutes_arm_s_b1_backtest.py` hard-codes `build_cases(box, None)`, so as shipped it builds only return + game-2 cases (this is precisely why the class was excluded in November). Argon's Q6 authorizes running "the exact frozen PR #237 CLI once on the pure excluded class"; the CLI's own docstring names the follow-up as the same experiment with the reports path wired in. The driver therefore calls the identical frozen functions the CLI calls (`build_cases` now with reports, `consensus_closing_spreads`, `attach_closing_spread`, `arm_s.walk_forward`, `blowout.walk_forward_b1`, `blowout.grade_b1`), on the designation-only frame. Before trusting any of it, the driver reproduced the frozen CLI's original return-population run end-to-end from these inputs: 1,542 cases, 1,455 spread-matched, n_train 732, primary n = 395, overall +0.207, |spread| < 9.5 +0.368, |spread| ≥ 9.5 −0.228 — every published number matched exactly (saved as `repro_return_population.json/.md`).
2. **Indexed designation selection.** The frozen stock `select_designation` full-scans the 798k-row reports frame per call (the graded Arm S run hit the same wall and used the same fix). The driver monkeypatches it with an indexed equivalent (logic ported from PR #242's `build_designation_index`; same cutoff, same last-eligible winner, same frame-order tie-break), after asserting equivalence against the stock scan on 831 sampled real player-games (600 random plus two full game days; 55 designation hits): **0 mismatches**. PR #242's own full-census replay (8,280 replays, 0 mismatches) stands behind the same semantics.
3. **Q6 prong arithmetic** (per-season blowout splits, the date-clustered z, the viability gate) is computed in the driver from the frozen arms' prediction frames, which are saved in full.

Sanity anchor inside the run: the B1 pull-speed effect recomputed from the same box and spreads gives league slope −0.1207 min/pt and shrunk team range −0.238 to +0.007, matching the original run's −0.121 and −0.238…+0.007.

Local note: the worktree's branch snapshot sits at commit `477b626` (the PR's recorded head in the November report was `115c1cff`; the snapshot appears squashed). The operative check is behavioral, not the SHA: the frozen code in this worktree reproduced the original run's published numbers to the third decimal on every cut before the diagnostic was run.

## Artifacts (all under ~/workspace/minutes-run-data/b1_designation_diag/)

- `run_b1_designation_diagnostic.py` — the driver (population construction, glue, prong grading).
- `run.log` — full run log (frame counts, equivalence result, population table).
- `results.json` — every number in this report.
- `joined_predictions.csv` — per-case joined frame (realized, naive, Arm S and B1 predictions, |spread|, per-case errors and deltas), n = 1,242.
- `predictions_before_arm_s.csv`, `predictions_after_b1.csv` — the frozen arms' full prediction frames.
- `all_cases.csv` (5,459), `designation_class_cases.csv` (3,262), `designation_class_cases_spread_matched.csv` (3,054), `population_by_season_class.csv`.
- `pull_speed_diag.csv` — per-team pull-speed effects.
- `repro_return_population.json` / `.md` — the frozen CLI's return-population reproduction.
- BettingPros spread partitions used: `~/workspace/minutes-run-data/bettingpros_spread/` (1,366 files, from `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nba_games/spread/`).

**Disposition: log this artifact and close B1 permanently, per Argon Q6. Any shipping decision would have been Luc's; the prongs do not reach the point where that question arises.**
