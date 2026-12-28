# Gate audit map: premise check (item stopped on a wrong premise)

**Date:** Dec 27, 2026
**Branch:** beezy-ops/sonnet-gate-audit-map
**Status:** STOPPED. The item text does not match the audit it cites. No gate map was produced. Luc decides how to proceed.

## What the item said

"The Dec 26 gate-integrity audit found 45 gates: 27 proven, 10 corrupt, 8 unproven. Seven of the corrupt gates were fixed the same night. Nobody has mapped the other three corrupt gates or the eight unproven ones against the current code."

## What the documents and the code show

The counts are right. The claim that three corrupt gates are still open is not.

The audit (S2-GATE-INTEGRITY-AUDIT-2026-12-26.md) lists 10 corrupt rows. They split 3 + 7:

| Group | Rows | How it was closed | Commit | Named test |
|---|---|---|---|---|
| In S2's own code, fixed during the audit | 1 ESPN alias table | fix 3 | e1f93f0 | appended to test_s2_espn_alias_snapshot.py |
| | 11 excludes-fees cap bound | fix 1 | ddfa360 | tests/test_s2_excludes_fees_bound.py |
| | 16 sends pause never cleared | fix 2 | 6e3bdf4 | tests/test_s2_sends_pause_resume.py |
| In shared or frozen code, decision items, fixed after Luc's go | 26 twin revocation | seven-fixes 1 | 4dbeba1 | test_twin_arrival_order_cannot_defeat_revocation |
| | 27 negative cache | seven-fixes 2 | ecc238e | test_negative_resolution_does_not_stick |
| | 28 rewrite mixing | seven-fixes 3 | e062bac | test_poll_in_place_rewrite_resets_state |
| | 33 schedule map aliases | seven-fixes 4 | b1c7ff0 | test_schedule_mapping_resolves_espn_alias_games |
| | 41 control alias fallback | seven-fixes 5 | ab1c59c | test_alias_games_reach_the_engine_instead_of_no_espn_state |
| | 42 send-freshness wiring | seven-fixes 6 | 20e3842 | test_queue_lagged_rfq_still_transmits |
| | 39 future bound | seven-fixes 7 | 08a9b09 | test_future_input_rejected |

The "seven" in S2-GATE-AUDIT-SEVEN-FIXES-2026-12-26.md are the seven shared/frozen decision items. The other three corrupt gates were the S2-layer fixes the audit itself landed (its "Fixes landed in this lane" table). So the item text appears to read "seven fixed the same night" as the whole fix set, when it was the second half of it. Nothing is left over: 10 corrupt, 10 fixed.

## What I checked

- All 11 commits (the 10 above plus the manifest re-freeze 2156057) are ancestors of origin/beezy-ops/ops-223-mak02-nearfair-participation-live. Confirmed with `git merge-base --is-ancestor`.
- The seven named regression tests exist by name on that branch (in beezy-ops/mak02-participation/tests/). The three S2-layer test files exist.
- The audit's tallies recount correctly from its own tables: corrupt rows 1, 11, 16, 26, 27, 28, 33, 39, 41, 42 (10); rows marked UNPROVEN: 29, 31, 32, 34, 36, 40, 43, 44 (8); 45 - 10 - 8 = 27 proven.

## What I did not check

- I did not run the test suite. The "403 then 410 passed" figures are the reports' own, not mine.
- I did not read the fixed code line by line. The commits and test names exist; whether each fix is correct is not re-judged here.
- Live behavior. Several fixes are reported live-unexercised (the excludes-fees flag, the sends pause, GSW/NYK/SAS aliases, the twin fix). That is a statement in the reports, not something git can show.

## What is genuinely still open from the audit

Only the eight UNPROVEN rows, which are not defects found but proofs not yet obtained:

- Row 29, strike decoding for prop, team-total and period-total tickers (no catalog evidence exists for those families).
- Row 31, what source_ts means in a witness reprint burst.
- Row 32 and row 43, no age check on the ESPN snapshot in either arm.
- Row 34, timing_known metadata (cosmetic).
- Rows 36 and 40, the control's band and caps, unprovable until it produces a quote.
- Row 44, no Jan 17, 2027 quote stop in the control's code.

## Decision for Luc

Do you want the map narrowed to the eight unproven rows (file and line, what each measures versus claims, what proof settles it)? That is still real, uncontradicted work and I can do it on your word. If you meant something else by "the other three corrupt gates" (for example a newer audit than the Dec 26 one), point me at it.
