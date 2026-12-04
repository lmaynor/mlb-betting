# Rebounds shadow arms — parent verification notes (Iggy, Dec 2, 2026)

Module: `reb_shadow_arms.py`, written by Gemini 4 Neon in the standing
AI Studio chat (owner-approved pilot, Dec 2), landed from the exact
downloaded file (no transcription), compiles clean (693 lines).

## Verification performed on real desk rows (Dec 1 slate, 17,904 rows)

- Row accounting exact: 17,904 in = 17,904 out per arm, no silent drops.
- Wall mechanics proven arithmetically: B2 fires (1,025) minus B1 fires
  (861) = 164, exactly the [0.40, 0.48) slice would-be count; B1 admits
  0 slice fires, B2 admits all 164. B3 (w=0.35) fires 1,197 with its own
  slice membership (238 would-be).
- Grader hand-checked: a "no"-side fire graded CLV -2.0c, matching a
  manual computation through the side-flipped closing mid.
- Ungradeable fires are counted, never dropped (66 B2 fires with no
  closing row in the smoke file reported as ungradeable).
- Smoke probabilities were synthetic (witness median +/- noise); the
  smoke validates mechanics only, never model evidence.

## Two parent rulings on the returned code

1. WALL DIRECTION: the context pack the parent sent said "admitted only
   if p_blend < wall". That was the parent's error. The desk's standing
   rule is Overs admitted [0.48, 0.80] (the wall is a FLOOR), and
   RUL-20261202-C's relaxation (lower to 0.40 to admit the [0.40, 0.48)
   slice) only parses under the floor reading. Neon implemented the
   floor (wall <= p_blend <= 0.80) and flagged the conflict in its note.
   The code is correct; the pack was wrong. Do not "fix" the code back.
2. BOOK-AGE DEFAULT: the module's default freshness bound (30s) rejects
   12,637 of 17,904 real Dec 1 desk rows as FAIL_BOOK_STALE and zeroes
   B1's fires. The desk's banked rows legitimately carry larger book
   ages (its own evaluation already applied freshness discipline). The
   race run MUST pass --max-book-age-s explicitly, set from the desk's
   evaluation semantics, and record the value in the slate summary
   (the module already records its config). Never run with the default.

## Still owed before the Dec 7 race

- The per-slate REB-v2 probability row-builder (produces the
  {date, ticker, player, game, strike, p_reb_cal} file the arms
  consume, from the trunk's forward machinery). The arms' NO_REB_ROW
  hydration accounting is the graded interface.
- The --max-book-age-s value decision (item 2 above).
- A daily run wrapper (score after the slate's evaluations bank; grade
  next morning against closing_snapshots.jsonl).
