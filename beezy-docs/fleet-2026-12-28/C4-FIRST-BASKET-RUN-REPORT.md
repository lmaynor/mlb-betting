# C4: First Basket grader mechanical run (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-c4-first-basket-run, based on commit 92c98e8 (fix branch beezy-ops/dec-09-grader-skip-ungradeable).

## Premise check (nothing contradicted)

The item said the fix is unrun against the bank and the bank may be unreachable. Both checked out as stated: the commit message says "has NOT been run against the bank", and the read-only GCS bank WAS reachable from this Mac (gcloud authenticated, bucket concrete-crow-445205-m4-mlb-data). So the real run happened; no fallback was needed.

## Plain-language result

The skip-and-count fix runs end to end on the real bank and no longer dies with the KeyError. It graded 29 of 31 settled arm games and skipped and counted 2 games whose actual first scorer was not in the arm's distribution: 2026-12-19 (Kingston Flemings) and 2026-12-20 (Brayden Burries). These are exactly the two games the commit message names. A rerun of the same command produced byte-identical output (stdout and stderr). Nothing was written to GCS (plan mode, no --execute, FIRST_BASKET_MODEL_ENABLED unset). The fix was not changed and the numbers below are not interpreted: whether skipping is the right treatment is the separate Neon/Luc consult, which this run does not settle.

## Command (exact)

From the repo root at commit 92c98e8, using the main checkout's venv (Python 3.14.7, pandas 3.0.6, pyarrow 25.0.1, google-cloud-storage 3.16.0):

    export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
    unset FIRST_BASKET_MODEL_ENABLED
    python -I beezy-ops/first-basket-v1/grade_bottom_up.py > out.json 2> out.err

Default is plan mode: it reads GCS only and prints JSON. Writing a grade artifact needs both --execute and FIRST_BASKET_MODEL_ENABLED=1; neither was used. Runtime is about 25 minutes per run (about 1.7 s per GCS read, about 890 raw objects read one at a time, a new storage client per read). That is a speed property of mlb_core.storage, not an error.

## Tests on the commit (run first)

    pytest tests/test_first_basket_grader_skip.py tests/test_first_scorer_grader.py
    30 passed in 4.36s

## Input bank (as read, not assumed)

- Arm banked records under FirstScorer/model_arms/bottom_up_v1/ (excluding artifacts/ and grades/): 42 records across 14 date folders, 2026-12-07 to 2026-12-27. Per date: 12-07:2, 12-10:2, 12-13:1, 12-14:2, 12-17:1, 12-18:4, 12-19:3, 12-20:7, 12-21:3, 12-22:1, 12-23:3, 12-25:2, 12-26:5, 12-27:6.
- Raw boards for the grader's own game assembly: FirstScorer/basketball_nba/raw/, 889 objects, 297 banked events (funnel).
- Outcomes (merged view, mirror bank plus FirstScorer/outcomes_live/): 10602 rows, 2018-10-16 to 2026-12-26; 57 rows dated 2026-12-07 to 2026-12-26; 0 rows dated 2026-12-27.
- So the item's "banked Dec 7 to 26 outcomes" is accurate for outcomes (last outcome date 12-26); the arm records run one day later (12-27, 6 records, no outcome yet).
- Where the 42 -> 31 settled drop comes from beyond "no outcome joined" was not examined (not asked, not interpreted).

## Re-graded output (verbatim from the run)

Funnel: banked_events 297, with_t30 296, priced 212, key_collision 0, priced_via_fallback 0, arm_banked 42, arm_settled 31, arm_graded 29, arm_ungradeable_scorer_not_in_arm_support 2.

Skipped and counted (rule skip_scorer_not_in_arm_support):
- event 39a0e94c9494a515b705d88b9e29195c, 2026-12-20, scorer "brayden burries"
- event 47f8749ac4481057fce27319b0452471, 2026-12-19, scorer "kingston flemings"

stderr (both runs, identical):

    WARNING ungradeable 39a0e94c9494a515b705d88b9e29195c (2026-12-20): scorer 'brayden burries' not in arm distribution; skipped under skip_scorer_not_in_arm_support
    WARNING ungradeable 47f8749ac4481057fce27319b0452471 (2026-12-19): scorer 'kingston flemings' not in arm distribution; skipped under skip_scorer_not_in_arm_support

Grader result (n_graded 29, tier "accrual"; all bars null):

    mean log loss: book 2.2568004210968997, book_prop 2.2549489854576352, base 2.3259596837578536, clf (arm) 2.332449271437018
    gains.d1_vs_base: n 29, n_clusters 10, mean -0.00648958767916477, se 0.20356987550821148, t -0.03187891952561025, df 9, ci [-0.4669966396900029, 0.4540174643316734]
    gains.book_power_vs_prop: n 29, n_clusters 10, mean -0.0018514356392645176, se 0.007186339934259788, t -0.2576326274851094, ci [-0.01810806599585303, 0.014405194717323995]
    blend: fit true, w 0.43, n_fit 11, n_held 18, mean_ll_blend 2.232556921036482, gain_vs_book n 18, n_clusters 5, mean 0.030178564743265118, se 0.008723705857354574, t 3.459374403118245, df 4, ci [0.0059576743164277135, 0.05439945517010252]
    staking: n 31, roi 0.06451612903225806, hits 4
    sensitivity_first_point: n 31, mean_ll_arm 2.707917268884167, mean_ll_book 2.190657187336813, mean_ll_base 2.305368633117086

Labels, not interpretation: this is a 29-game, 10-cluster grade, UNVALIDATED, and the grader itself reports every bar as null. The staking line uses 31 records because staking_records are built before the skip rule, so the two skipped games still appear in staking n (this is how the committed code behaves; flagged as an observation, not changed). The blend gain rests on 5 clusters (df 4) and a weight fit on 11 games.

## Verification

Run 1 (20:12 CST) and run 2 (20:35 CST) of the same command: stdout JSON byte-identical (cmp), stderr byte-identical (cmp). Exit code 0 both times.

## Not done / not changed

- The fix and the grader were not edited. No grade artifact was written to GCS. No grading-treatment decision (skip vs residual-mass vs invalidate) was made; that is the queued Neon consult.
- Output JSON and logs were kept in the session scratch area, not committed (the numbers above are the full result).
