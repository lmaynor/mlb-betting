# Closing-Snapshot Silence on Dec 2: Diagnosis and Fix

**Bottom line:** the tracker did not fail. It never had anything to emit, because the desk evaluated zero tickers on the Dec 2 slate. The desk only evaluates markets it has probability rows for, and no probability rows for Dec 2 existed from either source. The tracker code ran every cycle, logged no error, and tracked nothing. The silence itself was the defect worth fixing: a full slate of games tipped and departed with the tracker holding nothing, and nothing anywhere said so. That silence is now removed.

## What was checked, and what each check ruled out

1. **Was the desk running, and on what code?** Yes, and on the patched code. The supervisor (`run_props_taker_desk.sh`) and `desk.py` started 2026-12-03T00:14:44Z (18:14 CT), after both the closing-snapshot patch (`desk.py` mtime Dec 2 13:23Z) and `closing_snapshot.py` (07:04Z). Desk restarts at Dec 2 21:40Z and 23:36Z were also post-patch. The build report's warning that capture waits for the next restart was satisfied several times over on Dec 2. A stale pre-patch process is not the cause.
2. **Was the tracker erroring?** No. The log carries no "closing snapshot tracker disabled" line and no "closing snapshot hook error" line. The hook ran every cycle: `state/closing_tracker.json` was rewritten on every cycle and stayed `{"games": {}}` the whole evening. That state file is the live one the hook writes (path confirmed in `desk.py`: `DESK_DIR / "state" / "closing_tracker.json"`).
3. **Why was the tracked set empty?** The trigger chain has a hard dependency. Snapshots are emitted per *evaluated* ticker. `desk.evaluate()` returns immediately when `self.probs` is empty, and `_note_evaluated` is only ever called from inside the probability-row loop. Every cycle on Dec 2 logged `probs_slates=[]` while still polling books (456 tickers in the first evening cycle, 111 by 19:30 CT). Polling happened; evaluation never did; the tracker was handed nothing to track, so no game could ever depart from its set and no snapshot could ever fire.
4. **Why were there no probability rows for Dec 2?** Neither source had any:
   - The validated path reads the BettingPros daily rebounds panel, which lands in GCS at about 13:02Z the day *after* the slate (documented in `probabilities.py`). The desk's build attempts for 2026-12-02, 2026-12-03, and 2026-12-04 all failed with `FileNotFoundError` on the GCS blob, exactly as that cadence predicts. The local `probs/` folder holds only Nov 27 and Nov 28 files.
   - The bridge, the only same-day source, was a bounded experiment covering the Nov 30 and Dec 1 slates only. Its daemon hit its hard stop at 2026-12-02T06:00Z and exited; `bridge/banked/` contains no Dec 2 file. Its Dec 1 admission verdict, recorded in `BRIDGE.md`, was FAIL, so it was an unadmitted input path in any case. On Dec 1 the desk evaluated all evening on bridge rows; on Dec 2 there was simply no equivalent feed.

## The fix (emission path only)

No grading, admission, pricing, or probability logic was touched. Two small additions make an untracked departure loud instead of silent:

- `closing_snapshot.py`: the tracker now keeps a `seen_pre` registry (game code to scheduled tip) of every game the desk saw in the pregame set. `note_evaluated` removes a game from that registry the moment it gains evaluated tickers, so the emission path owns it from then on. `departed_untracked()` reports each remaining game exactly once when it leaves the pregame set (or once its tip plus the 180s grace has passed while absent from the scoreboard map, so one missed ESPN fetch cannot trigger a false report). The registry persists in the tracker state file and survives restarts.
- `desk.py` (`_closing_hook` only): each cycle now registers every pregame game with the tracker, and logs one line per game that departs untracked: `closing snapshots: game <CODE> departed with no evaluated tickers tracked (no probability rows); no snapshots emitted`.

Tests: four new tracker tests cover report-once semantics, the absent-game grace rule, tracked games never being reported untracked, and registry persistence. Full desk suite: 50 passed (was 41 plus the 4 new, with the rest of the suite unchanged in outcome). Order-path suite: 37 passed, unchanged.

Activation: the desk's last old-code cycle was 2026-12-03T01:34:56Z and it restarted under its existing supervisor and fleet watchdog at 01:40:58Z on the patched code. First new-code cycle completed 01:43:42Z, and `state/closing_tracker.json` now reads `{"games": {}, "seen_pre": {...}}` with seven watched games registered (SACPHX and MINLAC from tonight's remaining slate, plus the Dec 3 and Dec 4 ET slates in the discovery window). When tonight's late games tip with no probability rows, the log will carry the new line for each of them instead of another silent evening.

## Verification that emissions fire

Tonight's Dec 2 games cannot produce live rows retroactively (see below), so the trigger was demonstrated with the real tracker code and tonight's real data, in a temp directory so the production log was not polluted:

- Game BKNOKC, tipped 2026-12-03T01:00:00Z, ESPN state "in" at check time. From the desk's own banked tape (`props_taker_books.jsonl`), the last pre-tip touch for each of the game's 58 tickers was converted with the desk's own `book_touch` and noted into a fresh `ClosingTracker`, exactly as `_closing_hook` does. On the departure call, the tracker appended 58 rows, all flagged CLOSING (sample: Isaiah Hartenstein strike 5.5, snapshot lag -81.7s, basis `at_or_before_scheduled_tip`). The untracked-departure path was exercised in the same run and reported its game.
- The build's replay harness was re-run after the patch: 36 of 36 BAND-CLV candidates WOULD-BE CLOSING, matching the build report exactly.

## What is not recovered, and what remains open

- **Dec 2's closing snapshots are not recoverable through the live path.** The desk evaluated nothing that evening, and `closing_snapshots.jsonl` by design holds one row per evaluated ticker. Writing rows for tickers the desk never evaluated would falsify what the log means, so none were written. The underlying closes do exist in the desk's banked tape (97,802 Dec 2 book rows), and a tape-based extraction of the replay kind could be produced for Dec 2 as a separate, clearly labeled artifact if the graders want it. That is a decision for the parent, not something this fix assumed.
- **The probability-source gap is untouched and is the real open item.** With the bridge shut down after a FAIL verdict and the validated panel arriving a day late by construction, the desk currently evaluates nothing on any same-day slate, which means the tracker will emit nothing on those slates either. It will now say so, game by game, in the log. Choosing or building an admitted same-day probability source is an owner-level decision outside this fix's scope.
