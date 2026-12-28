# Tweet drafter self-check fix (2026-12-27)

Luc's direction, Dec 27, 2026, 09:54 CT: "Pickup the work on tweet
drafter." The fix below is the Dec 26 decision queue's Card 3,
authorized by that pickup. Nothing was posted anywhere; every
verification run was --dry-run. Drafts still go only to the Discord
#tweet-queue for Luc's approval; there is no X path and none was built.

## Why the Dec 27 pass completed zero drafts, in one sentence

The feed was healthy again, but the only Dec 27-slate pass on record
(05:48Z, a dry run on the early 2-game tape) built exactly 3 main-line
drafts and 1 rung draft, and the self-check killed every one of them
on numbers the drafter's own renderer had printed.

Stage counts for that pass (slate 2026-12-27, 05:48:30Z, from
run_log.jsonl): 40 candidates (14 rebounds / 13 assists / 13 threes).
Assists: blend_gate 4, no_measured_thesis 4, no_sanctioned_probability
3, selfcheck_failed 2. Threes: blend_gate 5, no_sanctioned_probability
4, no_measured_thesis 3, selfcheck_failed 1. Rungs: 87 evaluated,
assists selfcheck_failed 1, the rest blend/gate-1. Feed state was
fine: features through 2026-12-26 (gap 1 day, tolerance 5), 43 players
banked per family, 12 injury-Out exclusions applied. The morning
retrospective's read ("restoration failed its first live proof") was
wrong about the feed and right about the zero: the feed worked; the
checker ate the entire output of a thin slate. (The day's scheduled
live pass is 11:00 CT; the 05:48Z run was a restore-lane dry run.)

## The defect, proven on captured drafts

A full pre-fix dry run on today's slate (scratch copy, 10:2x CT)
completed only 4 drafts and captured **49 drafts that failed the
self-check**. Every one of the 49 failed on the unsourced-number rule
and nothing else; there were zero failures of any other kind (no
implied/edge arithmetic, no evidence-recompute mismatches). The
unsourced tokens fall into exactly three classes, all of them numbers
the renderer prints from the trace or from fixed prose:

1. **The price magnitude (the sign defect).** The header prints the
   American price in standard form ("-150"); the checker's token
   scan reads the unsigned magnitude (150), but its allowed set held
   only the signed trace value (-150.0). Every draft whose best
   price was negative failed on its own header price, including
   extreme tape prices (-16567, -8991, -8233). Every completed draft
   on Dec 2 and Dec 26 had a positive price; that is not a
   coincidence, it is the defect's fingerprint.
2. **The "2" in fixed prose.** The blend sentence every blend-family
   draft prints ("21% from the MOD-AST-v2 model and 79% from the
   cross-book consensus, the weight this family earned in its Dec 2
   refit") contains two bare 2s that are identifiers, not
   statistics: the version numeral in MOD-AST-v2 / MOD-3PM-v2 and
   the calendar day in "Dec 2". Drafts passed only when an unrelated
   evidence value happened to equal 2.0 (a hit count, a games-without
   count) and coincidentally sourced it.
3. **The "3" in MOD-3PM-v2.** Threes drafts print "MOD-3PM-v2", whose
   "3PM" numeral is a third identifier numeral (captured: Ace Bailey
   and Keyonte George threes drafts, killed on 3.0 alongside 2.0).

47 of the 49 captured drafts failed only on classes 1-2; the other 2
also carried class 3. No other token class appears.

## The fix (checker side; the renderer and the rule both stand)

In `tweet-drafter/selfcheck.py`, inside verify()'s sourced-number
construction:

- The trace price's **magnitude** is now in the allowed set alongside
  the signed value, with a comment: the header prints "-150", the
  token scan reads 150, and the magnitude is sourced by the trace
  price.
- The structural-constant set {5, 8, 10, 36} (window sizes and the
  per-36 normalization, already blessed as format constants) gains
  **2.0 and 3.0**, with a comment naming their only sources: the
  "Dec 2" calendar day, the "v2" version numerals, and the "3PM"
  numeral in the model names the fixed blend sentence prints.

Nothing else changed. The rule still rejects any number that is in
neither the evidence record nor the format's constants: new tests
prove a fabricated decimal (9.9 in a bullet) and a fabricated count
(7 straight games) still fail, on the fixed checker. One honest
tradeoff, stated plainly: a bare 2 or 3 printed as a *statistic*
would now pass the token scan; in this anatomy every genuine
bare-integer statistic (hit counts, games-without, the outlier game)
is independently carried in the trace and recomputed from the game
log by checks 1-3, so the token scan is not the only guard on them.
This matches the tradeoff the code already accepted for 5/8/10/36.

Tests: new `tweet-drafter/test_selfcheck.py` (5 tests: negative
price, positive price, threes model-name numerals at a -8991 price
mirroring the captured George draft, fabricated decimal, fabricated
count). Against the pre-fix checker the three legitimate-draft tests
fail and the two fabrication tests pass; against the fixed checker
all pass. Full drafter suite: 27 passed (test_selfcheck +
test_post_queue + test_rung_pricing).

## Proof

1. **Offline re-verification:** all 49 captured pre-fix failures were
   re-run through the fixed checker from their captured text and
   traces: **49 pass, 0 fail**, no failure of any kind.
2. **Full dry pass, real tree, fixed code** (slate 2026-12-27,
   16:28Z, run_log.jsonl): 528 candidates evaluated (186 rebounds /
   176 assists / 166 threes); feed banked 344 players per family,
   features through 2026-12-26. **54 main-line drafts completed**
   (28 assists, 26 threes) and **28 rung drafts completed and kept**;
   **selfcheck_failed: 0** in every family and on the ladder (the
   pre-fix run on the same slate an hour earlier: 4 main-line drafts,
   0 rung drafts, 49 self-check kills including 14 on rungs). Drafts
   posted: 0 (dry run by design). The samples file records 82
   "Self-check: PASS" lines, 54 + 28.
3. Rebounds stopped at gate 1 on all 186 main-line and 1,251 rung
   sides, as designed: still unwired, no probability source, not
   touched.

## Remaining blockers and notes

- **Draft volume is now the open question, and it is Luc's.** A live
  pass on a full slate at today's rate would queue on the order of
  80 drafts (54 main-line + 28 rungs) for 1-tap review, against
  roughly 10 on Dec 2's smaller slate. Nothing in the pipeline is
  broken at that volume, but the review burden is a real product
  question (a per-day cap or a stricter thesis bar), not decided
  here.
- The blend gate remains the largest honest stop (93 main-line and
  1,235 rung sides today): most lines have no two-sided cross-book
  panel to blend against. That is the design working, not a defect.
- The consolidated injury parquet fallback
  (nba_official_injuries_all.parquet, newest game date 2026-11-25)
  is still stale, as noted in the Dec 26 restoration report; the
  desk official bank both consumers consult first is current.

## Addendum, Dec 27, 2026: the fix is on git now

Verification batch 1 (SONNET-FLEET-VERIFY-BATCH1-2026-12-27.md,
item 15) found the gap this report left open: the self-check fix
existed only in the live copy in this directory. The git-tracked
selfcheck.py in mlb-betting-main was byte-identical to main, and
test_selfcheck.py existed nowhere in the repo, so the fix would
have been lost the first time anyone rebuilt the drafter from git.

Closed the same evening. The live selfcheck.py and
test_selfcheck.py were copied into
mlb-betting-main/beezy-ops/tweet-drafter/ unchanged (post-copy
diff against the live files: empty), the drafter suite in that
tree passes 32 (test_selfcheck 5, test_post_queue 5,
test_rung_pricing 17, test_run_daily_queue 5), and the pair was
committed together with the two Dec 27 fixes already riding as
working-tree modifications (post_queue.py declared-UA webhook
fix; run_daily.py main-line-only queue policy) as commit
d6583c469ef4527b18737cca7ab4d8a929567b16 on branch
beezy-ops/tweet-drafter-dec27-fixes. Pushed through the Git Data
API route (plain git transport cannot authenticate from this VM);
the remote ref reads back at the same SHA and the remote
selfcheck.py blob is the fixed 9,116-byte file. No PR opened;
Luc merges.

One remainder, named rather than fixed here:
test_run_daily_queue.py, the queue policy's test, is still
untracked in the mlb-betting-main working tree; it was outside
this landing's named file set.
