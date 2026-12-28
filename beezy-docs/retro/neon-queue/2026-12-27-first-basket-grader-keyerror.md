# Neon consult: First Basket grader crashes when the actual first scorer is missing from the banked distribution (DEC-09 / DEC-08)

Date: 2026-12-27 morning retro
Registry: DEC-09 (first-scorer grader), DEC-08 (first-basket banking)

## Verified state
- 36 banked games, 36 now have outcomes banked through Dec 26, 2026 (merged view 10,602 rows, up from 10,545). The earlier blocker (outcomes ending Dec 6) is closed.
- Regrade re-run crashed, exit 1, no new artifact: `KeyError: 'brayden burries'` at `ev/first_scorer_grader.py` line 605.
- Concrete examples (2 of 36 games):
  - 2026-12-19, Orlando @ Atlanta: actual first scorer Kingston Flemings is not a key in the arm's banked distribution.
  - 2026-12-20, Golden State @ Milwaukee: actual first scorer Brayden Burries is not a key in the arm's banked distribution.
- Final count: 36 banked, 36 with outcomes, 0 graded by artifact. No hit rate, log-loss, or paper P&L exists. Any claim of a regrade result would be wrong.
- The on-disk note flags a one-condition change to `grade_bottom_up.py` as the unblock; it was not applied (Luc's call on whether that change is a grader fix or a grading-rule change).

## Exact question
When the actual first scorer is absent from a game's banked distribution, what is the correct grading treatment: (a) assign that scorer the residual / other-player probability mass and grade normally, (b) exclude the game fail-closed (as DEC-09 already does for key collisions), or (c) treat absence as a distribution-coverage defect that invalidates that game's distribution? Which treatment keeps the pre-registered bars (Decision 1 vs base rates, blend vs book-only) honest?

## Decision it unblocks
Whether the fix is a one-condition code patch the build lane can apply directly, or a grading-rule change that must be recorded before any First Basket grade is reported. Until answered, First Basket paper profit stays unproven and 0 graded stands.

---

## Evidence addendum, 2026-12-27 (build lane: root cause pinned per game; crash reproduced; fix prepared, not applied)

### Crash reproduced exactly
Using the grader's own functions (`ev.first_scorer_grader.extract_board` / `book_fairs` / `base_rates` / `grade`) on the real banked T-30 payloads and the real banked arm records, one game at a time: `grade()` raises `KeyError: 'kingston flemings'` for the Dec 19 game and `KeyError: 'brayden burries'` for the Dec 20 game. The bridge's admission test is `scorer in book` only (`grade_bottom_up.py` line 115); the unsafe lookup is the arm ("clf") slot inside `grade()` (grader line 605). The book, book_prop, and base dicts are all built over the grader's listed set, so they always carry the scorer; only the arm distribution can lack the key.

### Why each scorer is absent (different mechanism per game; neither is a name mismatch)
Outcome rows as banked: Dec 19 `first_fg_player='Kingston Flemings'`, team ATL; Dec 20 `first_fg_player='Brayden Burries'`, team MIL. Both names normalize to exactly the keys the grader's current T-30 books carry (`kingston flemings` is in hardrock's T-30 set; `brayden burries` is in both books' T-30 sets), so there is no key/spelling mismatch on either side. In both games the arm's banked support is simply an earlier, smaller board state than the T-30 board the grader reads:

**Dec 19, ORL@ATL (Flemings) — the T-30 snapshot payload was overwritten after the arm banked.**
- Arm record `FirstScorer/model_arms/bottom_up_v1/2026-12-19/47f8749ac4481057fce27319b0452471.json`: banked 2026-12-19T23:45:35Z, `decision_snapshot=T-30`, `grading_book=bovada`, support = 8 keys (bane, daniels, bitadze, suggs, dort, alexander-walker, okongwu, da silva). Flemings is not among them, so the board the arm projected onto (bovada, at its read moment) listed 8 players and did not list him. (By the projection code, every listed key lands in the banked distribution, floored; support size = listed size.)
- The T-30 raw payload object the grader now reads (`FirstScorer/basketball_nba/raw/2026-12-19/47f8749ac4481057fce27319b0452471_T-30.json`) has GCS timeCreated **2026-12-19T23:46:27Z, about 52 seconds after the arm record was written**. Bucket versioning is off, so the earlier payload is unrecoverable; the current one is a later write. Its grading book is hardrock with 10 listed, including Flemings and Wendell Carter (the two names the arm support lacks).
- Color: bovada's own board was thin and shifting all evening — at T-120 bovada listed exactly 1 player (Flemings himself); at T-5 bovada listed 4 (bane, bitadze, alexander-walker, da silva) while hardrock listed the full 10. The arm happened to read the one board state (bovada T-30, first write) that both qualified as grading book (8 or more listed) and lacked the eventual scorer.

**Dec 20, GSW@MIL (Burries) — the arm banked off the T-120 fallback snapshot before the T-30 board existed; the books added Burries later.**
- Arm record `.../2026-12-20/39a0e94c9494a515b705d88b9e29195c.json`: banked 2026-12-20T23:25:41Z, `decision_snapshot=T-120`, `grading_book=hardrock`, support = 9 keys, exactly hardrock's T-120 listed set.
- Snapshot object creation times: T-120 written 2026-12-20T23:16:54Z (the only board in existence when the arm banked; tip was 2026-12-21T01:10Z); T-30 written 2026-12-21T00:46:23Z; T-5 written 01:02:36Z. The banking path (predict_slate) is the only caller allowed snapshot fallback, and banking is idempotent, so the record was never re-banked once the T-30 board landed.
- At T-120 no book listed Burries (hardrock 9; bovada 2: bassey, kuzma). At T-30 both books list 10 including Burries (bovada is the grader's book; its set also swaps in gui santos for tyler herro versus the T-120 set). Burries is a late board addition, not a model-universe absence: the arm's support is book-defined, and no book carried him at the arm's decision snapshot.

### Bearing on the question above
Both cases are the same seam (support defined by an earlier board state than the grader's T-30 book) but they differ in a way that matters for treatment (c): the Dec 20 case is the designed fallback behaving as documented (the fallback game is even flagged via `decision_snapshot` in the arm record, and the grader's docstring says grading may shard or exclude fallback games), while the Dec 19 case is a capture-integrity wrinkle — a banked raw snapshot changing after it was read, with the earlier version unrecoverable. If absence-as-coverage-defect (option c) is the ruling, note it would rest on two different defects, only one of which is a property of the arm.

### Fix prepared (not merged, not run against the bank)
Branch `beezy-ops/dec-09-grader-skip-ungradeable` (worktree `~/workspace/mlb-betting-dec09-skip`, commit 92c98e8, base 58dedd6): the one-condition bridge change for treatment (b) — `logloss_admission()` in `grade_bottom_up.py` admits a game only when the scorer is also in the arm's distribution; a game excluded solely for that reason is counted in the funnel (`arm_ungradeable_scorer_not_in_arm_support`) and reported by event in the result's `ungradeable` list under the named rule `skip_scorer_not_in_arm_support`. The DEC-09 grader file is untouched. Tests in `tests/test_first_basket_grader_skip.py`: the two real shapes reproduce the KeyError through the grader's own `grade()`; 5 of 7 tests fail on unpatched code, all 7 pass patched, and the existing DEC-09 grader suite still passes (30 tests total). The patched grader was NOT run against the bank and nothing was graded: the arm's grades prefix still holds only the 2026-12-27T05:49:49Z artifact, 0 of 36 graded. If the ruling picks treatment (a) or (c) instead, this branch should be discarded, not adapted silently.
