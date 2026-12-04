# PRD-04 trained-skater weights revert — agy packet (Nov 18, 2026)

## Direction
Luc directed this change on Nov 18, 2026. Argon admitted in the flaws-audit answers
(RUL-20261118, Answer 2) that the NHL trained-skater blend weights goals 0.10 /
assists 0.12 / points 0.12 were "an unprompted, unlabeled heuristic shrinkage I
generated in-turn and wrongly presented as a binding build specification," and
withdrew them in full. The measured values, walk-forward fitted on BettingPros
Oct 2022–Oct 2026 and already live in `ev/daily_projections.py` as
`BLEND_C_TRAINED["nhl"]`, are: goals 0.37 (t 5.8), assists 0.34 (t 6.9),
points 0.175 (t 3.5). (BLEND_C_TRAINED also carries saves 0.35; saves is a goalie
stat, NOT a skater stat, and must NOT be added to the skater table.)

## The change (smallest diff wins)
File: `ev/prd04_officials.py`
1. Line 135: `TRAINED_SKATER_WEIGHTS = {"goals": 0.10, "assists": 0.12, "points": 0.12}`
   becomes `{"goals": 0.37, "assists": 0.34, "points": 0.175}` — stat-by-stat:
   goals 0.10 → 0.37, assists 0.12 → 0.34, points 0.12 → 0.175. Keep the dict
   local to this module (do not restructure imports); replace the trailing
   comment with a dated note: these are the measured BLEND_C_TRAINED skater
   values (walk-forward, BettingPros 2022–26); the round-3 0.10/0.12/0.12 values
   were Argon's admitted invention, withdrawn in RUL-20261118 Answer 2, reverted
   at Luc's direction Nov 18, 2026.
2. Module docstring, slice-3 paragraph (~line 44): update the stated weights
   "(goals .10 / assists .12 / points .12)" to the measured values and note the
   Nov 18, 2026 revert in one sentence. Change nothing else in the docstring.
3. `prd04_blend` docstring: the phrase "the round-3 weight" may be adjusted to
   "the trained-skater weight" if it reads wrong after the change; no other
   wording changes. NO logic changes anywhere in the file.

## Tests — `tests/test_prd04_slice3_trained.py`
Several tests encode the invented weights and expectations derived from them.
Update them, recomputing every derived number from the blend formula
`sigmoid(logit(p_mkt) + c * (logit(p_model) - logit(p_mkt)))`, blend_ev =
p_blend * decimal(best price) - 1:
- Header docstring: the repricing bullet now states the measured weights.
- `skater_row` fixture: at c = 0.34 the current default inputs (p_model_side
  0.62, p_mkt_side 0.50, best +110) give blend_ev ≈ +13.7%, OUTSIDE the
  [3%, 10%] band, so the default row would no longer be a passing row. Adjust
  p_model_side minimally so the default row stays a passing row with blend_ev
  inside the band (p_model_side 0.56 gives p_blend ≈ 0.5205, blend_ev ≈ +9.3%
  at +110 — verify by computing, do not trust these figures blindly). Update
  the fixture docstring and the board-stamp fields/comment for coherence.
- `test_trained_blend_uses_the_round3_weights_not_the_board_weights`: rename and
  rework — the officials weights now EQUAL the board's BLEND_C_TRAINED values.
  Assert c == 0.34 for assists and the recomputed p_blend / blend_ev.
- `test_trained_goals_weight_is_010`: becomes 0.37; rename accordingly.
- `test_trained_skater_blend_band_floor_is_3pct_not_2p5`: re-derive fixture
  inputs at goals c = 0.37 so blend_ev lands just below the 3% floor
  (≈ +2.8%) while inside the general band; keep the test's intent identical.
- Any other test whose verdict flips only because the default row's blend_ev
  moved: adjust fixture inputs minimally, preserving each test's intent.
Do not touch any other test file. Do not change any other production file.

## Fences
- This change only: no other PRD-04 parameters, floors, bands, or cadence.
- Do not touch ev/novig/maker.py or anything under ev/novig/.
- No deployments, no job/scheduler changes.
- Run the PRD-04 test files (tests/test_prd04_officials.py,
  tests/test_prd04_slice2_sharp.py, tests/test_prd04_slice3_trained.py,
  tests/test_prd04_slice4_openers.py) with ~/workspace/.minutes-venv/bin/python
  -m pytest and report the result counts.
