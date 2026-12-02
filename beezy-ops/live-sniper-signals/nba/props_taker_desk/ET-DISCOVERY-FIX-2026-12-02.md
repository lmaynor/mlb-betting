# ET-Date Discovery Fix, NBA Props Taker Desk (Dec 2, 2026)

**Owner-approved by Luc on the morning of Dec 2, 2026** (the approval the closing-snapshot lane required before this behavior change). Minimal change, confined to ESPN discovery. No evaluation logic, Verification Layer, floors, band, sizing, closing-snapshot tracker, or order-path code was touched. No process was restarted; no lock was touched (order_path/LIVE.LOCK mtime verified unchanged, 2026-11-30 05:21:04Z, before and after); nothing was armed; no git commits.

## The bug (from CLOSING-SNAPSHOT-BUILD-REPORT.md)

`espn_pregame_games` in `desk.py` built its ESPN scoreboard query window from the **UTC date** (today … today+2). ESPN keys scoreboards to **US/Eastern dates**: a game tipping after 00:00Z sits on the prior ET date's board. At UTC rollover the window rolled past that board, so late games fell out of discovery hours before tip: the desk stopped evaluating them in their final pregame hour and their closing snapshots came out stale (median ≈64 min in the Dec 1 replay; the whole slate's last banked rows were 23:58:52Z; MINPOR, tipping 04:00Z, had 13,653 banked rows before 00:00Z and zero after).

## Files changed

| File | Change |
|---|---|
| `espn_discovery.py` | **New.** Pure-logic helper (same pattern as `closing_snapshot.py`): `query_dates(now, days_ahead=2)` returns the ET date of `now` plus the next `days_ahead` ET dates. No network, no desk imports. |
| `desk.py` | **Two small edits inside discovery only.** Import `espn_discovery`; in `espn_pregame_games`, the UTC-anchored date loop now iterates `espn_discovery.query_dates(datetime.now(timezone.utc), days_ahead)`. The per-event parsing below it (including the existing ET slate-date computation) is untouched, as are the ESPN URL, params shape, and User-Agent header. |
| `tests/test_espn_discovery.py` | **New.** 5 unit tests pinning the regression (post-rollover late-game board, evening next-day coverage, morning anchor, span invariant at every hour, naive-datetime rejection). |

## The new date logic

At any instant, the desk queries the ESPN scoreboard for three ET dates: the current ET date, ET+1, and ET+2 (the same span as the old window, re-anchored from UTC to ET). The current ET date is always in the window, so a game is discoverable from the start of its ET slate day until its tip. Results union into the same `{game_code: ...}` dict as before (an event appears on exactly one ET board, so no new dedupe case arises).

Worked examples (December, EST = UTC−5):

- **07:00Z on a slate day** (02:00 EST, same ET date): queried ET dates are **today, +1, +2 ET**. Tonight's games tipping 00:00Z–05:00Z tomorrow UTC sit on today's ET board, the anchor date, so they are discovered all day and stay discovered through their tips. The old UTC window at this instant queried the same three date strings, so nothing the old code found is lost at this hour.
- **01:00Z on a slate day** (20:00 EST the prior ET day): queried ET dates are **prior ET date, today ET, +1**. A game tipping 04:00Z tonight sits on the prior ET date's board, which is the anchor, so it stays in discovery through its final pregame hour and its tip. The old UTC window at this instant queried UTC today/+1/+2 and had **already dropped that board at 00:00Z**, three hours before the 04:00Z tip. This is the exact gap that produced the stale closes.

## Tests

Run with `~/.build1-venv/bin/python -m pytest`:

| Suite | Before | After |
|---|---|---|
| Desk suite (`tests/`) | 41 passed (30 pre-existing + 11 closing-tracker) | **46 passed** (41 + 5 new discovery tests) |
| Order-path suite (`order_path/tests/`) | 37 passed | **37 passed** (unchanged) |

`desk.py` compiles and imports cleanly in the build venv, and the wired helper returns the correct live window (at the time of the check, 13:22Z Dec 2: ET dates 2026-12-02, 2026-12-03, 2026-12-04).

## Notes for Luc / the parent

- **Activation:** the running desk process predates this patch; the fix takes effect on the desk's next restart under its existing supervisor. This lane did not restart anything, per instructions. Ready for the parent to activate.
- **Behavior change, as approved:** late games (tips after 00:00Z) will now also be *evaluated* in their final pregame hour, not just snapshotted fresher. Expect Dec 2's late slate to produce evaluations the desk previously could not make; that is the intended effect of the approval, and the first night's late-game decision rows should be read with it in mind.
- Nothing else was found entangled with the date logic: the slate-date field the desk already stored per game was already ET-based, so downstream consumers keyed on it see no change.
