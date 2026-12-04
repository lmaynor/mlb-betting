# Dec 2, 2026 Closing Prices: Tape Extraction (Labeled)

**Bottom line:** the Dec 2 closing prices now exist as a separate, clearly labeled file, `closing_snapshots_extracted_2026-12-02.jsonl`, in this folder. It holds 600 rows covering 10 of the 11 games on the Dec 2 slate. Nothing was written into the production `closing_snapshots.jsonl`, and no grader will touch these rows by accident: every row is stamped as extracted, and the live flag value that makes a row gradeable never appears in this file.

## Why this file exists

On Dec 2 the desk evaluated zero tickers for the first ten games of the slate, because no probability rows for the slate existed (see CLOSING-SNAPSHOT-DIAGNOSIS-2026-12-02.md). The closing-snapshot tracker only snapshots evaluated tickers, so it emitted nothing for those games. The closes themselves were never lost: the desk banked the books it polled all evening in `props_taker_books.jsonl`. Luc approved extracting the closes from that tape on Dec 2, with the label requirement explicit. This file is that extraction.

## The label

Every row carries two provenance marks that cannot be missed:

- `source` is `tape_extraction` (live rows carry `desk_poll_rest`).
- `flag` is `EXTRACTED` (live gradeable rows carry `CLOSING`).

Apart from those two fields, the row schema matches the live snapshot schema field for field, including the `snapshot_id` form (`ticker@tip`). Fields that only exist because of a live evaluation are honestly empty: `audit_ids`, `decision_refs`, and `sides_evaluated` are empty lists and `n_evaluations` is 0, because the desk never evaluated these tickers. `market_status_at_touch` is null because the tape does not bank market status.

## Extraction semantics

The method is the tracker's own, in the replay form used by closing_snapshot_replay.py and by the diagnosis verification:

- The ticker universe is the desk's own Dec 2 polling record: every ticker with at least one banked row in `props_taker_books.jsonl` for a Dec 2 slate game. Nothing was taken from any other source or any other date.
- Scheduled tips are the ESPN scoreboard starts for the Dec 2 Eastern slate, the same source and field the desk uses.
- For each ticker, the chosen touch is the last banked row at or before scheduled tip plus the tracker's 180 second grace window, converted with the desk's own `book_touch`.
- By that rule every extracted row is a touch the live tracker would have flagged CLOSING. The `flag_basis` field says which case applies: 412 rows are `at_or_before_scheduled_tip` and 188 are `polled_while_espn_pre_within_grace` (touches banked shortly after the scheduled tip while ESPN still reported the game as pregame).
- A ticker with no banked row inside the window would be absent and counted, never backfilled. On this slate that happened zero times among polled tickers.

## Coverage

Dec 2 slate (ESPN, Eastern date): 11 games. Games with at least one extracted row: 10. Polled tickers: 600. Extracted rows: 600. Absent polled tickers: 0. Banked tape rows for the Dec 2 events at extraction time: 101,698 (the diagnosis counted 97,802 earlier in the evening; the tape kept growing until the last game departed).

| Game | Scheduled tip (UTC) | Tickers extracted | Touch lag vs tip (s) |
|---|---|---|---|
| MEMDET | 2026-12-03 00:00 | 58 | -112.6 |
| DENPHI | 2026-12-03 00:00 | 48 | -112.6 |
| CHABOS | 2026-12-03 00:30 | 61 | +176.1 |
| ORLDAL | 2026-12-03 01:00 | 69 | -81.7 |
| NYMIL | 2026-12-03 01:00 | 0 | never polled |
| LALNO | 2026-12-03 01:00 | 61 | -81.7 |
| BKNOKC | 2026-12-03 01:00 | 58 | -81.7 |
| INDATL | 2026-12-03 01:00 | 60 | -81.7 |
| TORSA | 2026-12-03 01:00 | 58 | -81.7 |
| SACPHX | 2026-12-03 02:00 | 60 | +144.3 |
| MINLAC | 2026-12-03 03:30 | 67 | +33.8 to +120.8 |

NYMIL is the one uncovered game: the desk never polled it and the tape holds zero rows for it, so there was nothing to extract. It is absent, not reconstructed.

Lag distribution across all 600 rows: earliest touch 112.6 seconds before tip, median 81.7 seconds before tip, latest 176.1 seconds after scheduled tip (inside the grace window). Every touch sits within five minutes on the pre-tip side or inside the grace window on the other side. Within most games the lag is a single value, because the tape banks rows on change or on a 120 second heartbeat, so the last banked row for most tickers in a game comes from the final pregame polling cycle and shares its timestamp. That is a freshness limit of the tape, not a coverage gap: the live tracker, which holds the touch in memory each cycle, would often have had a slightly fresher touch with the same flag.

One conversion note: 33 rows have a null `yes_bid` because the chosen touch had no resting yes bids (a one-sided book). `yes_ask` is present on all 600 rows. The nulls are what the desk's own conversion produces for such a book, and the live tracker writes them the same way.

## Cross-checks

- Replay harness: the same extraction code, run over the 36 known Nov 30 and Dec 1 band candidates from closing_snapshot_replay_output.json, reproduced all 36 exactly (touch time, lag, flag, basis, yes bid and ask, both depths). Zero mismatches.
- Diagnosis demonstration: the diagnosis verified BKNOKC by hand and got 58 rows with the Hartenstein 5.5 touch at lag -81.7 seconds, basis `at_or_before_scheduled_tip`. This extraction produces the same 58 rows and the same Hartenstein values.

## The MINLAC overlap, stated plainly

Late in the night the picture changed for the final game. A same-day probability source (the MOD-REB-v2 pregame generator) came online, the desk loaded Dec 2 probability rows, and it did evaluate MINLAC around its 03:30 UTC tip. When MINLAC departed, the live tracker emitted its own 61 rows into `closing_snapshots.jsonl` at 03:41:05 UTC. All 61 are flagged STALE_INPLAY: ESPN kept reporting the game as pregame well past the scheduled tip, so the tracker's freshest stored touches sat at tip plus 563.8 seconds, beyond the grace window, and the tracker excluded them from closing use by its own rule.

The extracted file holds 67 MINLAC rows built from the last touches at or before tip plus grace, which is the closing price by the tracker's own flag rules. 61 of the 67 share a `snapshot_id` with the live rows. The other 6 are one player's tickers (MINJBERINGER19 strikes) that the desk polled but its probability rows never covered, so the live tracker never tracked them. The live MINLAC rows are the desk's contemporaneous record and this extraction did not modify them; the overlap is a fact a grader has to handle deliberately, per the next section.

## How a grader opts in

Default grading reads only `closing_snapshots.jsonl` and treats rows with flag CLOSING as gradeable closes. Under default grading, the extracted set is invisible, and MINLAC's Dec 2 closes grade as excluded (STALE_INPLAY) while the other nine covered games have no live rows at all.

To use the extracted closes, a grader must deliberately:

1. Also read `closing_snapshots_extracted_2026-12-02.jsonl`.
2. Accept rows with `source` equal to `tape_extraction` and `flag` equal to `EXTRACTED` as closing prices. Their would-be live flag is CLOSING in every case, per the rule and basis above.
3. If both files are read together, dedupe by `snapshot_id`. For the 61 shared MINLAC ids, choose one record per ticker: the live row (the desk's contemporaneous STALE_INPLAY record, touch after the grace window) or the extracted row (the last touch inside the grace window). That choice should be made on purpose and recorded with the grade, not inherited from file order.

## What was not touched

The tracker code, the desk, and the production `closing_snapshots.jsonl` were read but never modified by this extraction. The only files created are the extracted row file and this note.
