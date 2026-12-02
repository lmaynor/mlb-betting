# Tape Layer Core — Build Report (RUL-20261202-D, step 1)

Built Dec 2, 2026. Work directory: `~/workspace/beezy/tape-layer/`.
Spec: `~/workspace/beezy/argon-rulings/RUL-20261202-D-neon-tape-layer-design.md`.
Scope: core only (reader + verdict writer + sentinel + tests + live
smoke). No consumer was touched; nothing was scheduled; no order path
exists in this code. All tape access is read-only.

## What was built

| File | Lines | Contents |
|---|---|---|
| `tape_reader.py` | 768 | `TapeReader` (byte-offset tail index, `iter_latest_by_market`, `iter_events`), CanonicalQuoteRow finalizer, five-state hydration machine, (source, phase) freshness TTL table, slate-date helpers, `count` CLI |
| `price_verdicts.py` | 182 | `PriceVerdictWriter`: append-only PriceVerdictRow sink, four-stage vocabulary enforced per stage, both mandatory writer assertions as hard `ValueError`s |
| `raw_tape_sentinel.py` | 163 | Independent sentinel: own parsers, zero shared imports (invokes the reader CLI via subprocess), ±2% count check + slate-date spot-check, prints `TAPE_LAYER_DIVERGENCE` and exits 1 on mismatch |
| `tests/test_tape_layer.py` | — | 21 unit tests, all passing |
| `smoke/smoke_run.py` + 3 JSONs | — | Live smoke harness (one source per process for clean RSS) and its outputs |

Interfaces, per the ruling: `iter_latest_by_market(as_of_ts_utc_ms,
tape_source=None, sport=None, game_phase="PREGAME", catalog=None)`
returns `(TapeSliceHeader, [CanonicalQuoteRow])`;
`iter_events(...)` replays a tape from byte 0 in file order with
hydration evaluated against the running poller heartbeat, so replay is
deterministic. `refresh()` consumes only bytes appended since the last
call (streamed line by line; a trailing newline-less line is held back
as a writer mid-append; if the file shrinks — rotation — the index
resets and rescans).

## Per-source field mapping

### BESTBOOK_NORM_27 — `bestbook_books.jsonl` (measurement + desk copies, same schema)

Source row = one book's ask for one side of one line. Canonical rows
group the latest "yes" and "no" rows per (book, bb_line).

| Canonical field | Source |
|---|---|
| venue | `book` verbatim (27 codes observed: b105, bally, bol, bov, brs, bwy, dk, dkp, fan, fd, fliff, hr, kalshi, mgm, novig, novigp, onyx, parx, pb, pin, polymarket, px, rebet, s888, stake, tsb, ub) |
| venue_market_id | `bb_line` |
| sport / event_id | `bb_event` split on ":" (`nba:2026-12-02-SAC-PHX`) |
| market_family | `market` + "/" + `period` (from bb_line segments) |
| subject_id | bb_line segment 4 (player name, source-normalized lowercase, or team code) |
| line | `line` field / bb_line segment 5; null for e.g. `player_first_td` → key component "NL" |
| event_tip_ts_utc_ms | **null — not in the tape (gap, below)** |
| slate_date_et | date embedded in `bb_event` |
| source_ts_utc_ms | `book_ts` (ms) when present; null for books that omit it (observed: brs, fan) |
| observed_ts_utc_ms | `t` × 1000 (freshest contributing side) |
| yes_ask_prob / no_ask_prob | `prob` of the latest side row |
| bids, depths, spread | null (sportsbook feed: asks only; depth null per ruling §1B) |
| two_way_overround_prob | yes_ask + no_ask − 1 when both quoted |

### KALSHI_BOOKS — `kalshi_books.jsonl`, `nba_kalshi_books*.jsonl`, `nba_kalshi_prop_books.jsonl`, desk `props_taker_books.jsonl` (one schema, path argument selects)

Source row = a full book snapshot. Kalshi ladder semantics: `yes_dollars`
are resting YES bids, `no_dollars` are resting NO bids ([[price, usd]]).

| Canonical field | Source |
|---|---|
| venue | "kalshi" |
| venue_market_id | `tk` |
| event_id | `ev` when present, else `tk` minus its last "-segment" |
| market_family | `series` when present, else `tk` prefix |
| sport | series prefix table (KXNBA*→nba, KXNFL*→nfl, KXNHL*→nhl, KXCBB*→cbb, …) |
| subject_id | `player`, else `team`, else `tk` suffix after the event id |
| line | `floor_strike`; null for game markets → "NL" |
| event_tip_ts_utc_ms | **null — not in the tape (gap, below)** |
| slate_date_et | date segment of the event ticker (`26NOV29` → 2026-11-29) |
| source_ts_utc_ms | null (tape carries no upstream quote timestamp) |
| observed_ts_utc_ms | `t` × 1000 |
| yes_bid_prob / depth | best (max) YES bid price / its USD |
| yes_ask_prob / depth | 1 − best NO bid / best NO bid's USD |
| no_bid / no_ask | symmetric |
| empty ladders | both empty → all prices null → HYDRATED_NO_QUOTE evidence (754 such rows in the measurement file alone) |

## Tests — 21 passed, 0 failed

`~/.build1-venv/bin/python -m pytest tests/test_tape_layer.py -q` →
**21 passed**. Coverage: all five hydration states on synthetic tapes
(FRESH/ONE_SIDED/NO_QUOTE/STALE-while-poller-alive/UNHYDRATED via
poller-dead and via catalog); Kalshi ladder inversion and depth
derivation; BestBook two-ask grouping, overround, null bids/depths;
the denominator rule (10 physical rows → raw_row_count 10,
distinct_market_key_count 3); ET slate edge (22:30 ET tip = 03:30Z
next-day → prior ET date; EDT summer case; midday case); both writer
assertions firing (null ask on PRICE_REJECT, null trigger/recheck ask
on GATE_RECHECK_ASK_DRIFT) plus vocabulary and PASS_ORDER_INTENT
quote_id checks; byte-offset tailing incl. torn-line holdback; replay
determinism (iter_events twice → identical; iter_latest twice →
identical); sentinel end-to-end (clean files exit 0; a one-day
ticker-date shift exits 1 with TAPE_LAYER_DIVERGENCE).

## Live smoke (Dec 2, 2026, ~15:30–15:45Z, real tapes)

| Tape | Rows scanned | Distinct markets | Read latency median / p99 | Peak RSS |
|---|---|---|---|---|
| Kalshi desk props (`props_taker_books.jsonl`, 217MB) | 221,278 | 1,132 | 2.2 ms / 52 ms | **14.7 MB** |
| Kalshi measurement (`kalshi_books.jsonl`, stale since Nov 30) | 14,088 | 20 | 0.04 ms / 2.8 ms | 11.3 MB |
| BestBook measurement (live segment at run time) | 94,430 | 15,781 keys / 27,821 venue rows | 116 ms / 244 ms (whole slice) | **91.7 MB** |

BestBook per-sport reads (median): NHL 7.2 ms (1,591 rows), CBB
11.7 ms (2,824), NFL 26.9 ms (6,240), NBA 110 ms (17,166).

Hydration on live data: the first BestBook run, taken while the tape
was current, discriminated across states (HYDRATED_FRESH 1,238 /
HYDRATED_ONE_SIDED 3,155 / HYDRATED_STALE 5,727). Later runs classified
the whole slice UNHYDRATED_TAPE — correctly: by then the freshest
banked BestBook row (15:31:45Z) and the desk props tape's freshest row
(15:29:34Z) were past the ruling's 180 s poller-dead TTL at read time.
The layer surfaces a tape-currency gap instead of calling stale rows
fresh; whether those pollers' cadence is acceptable is a fleet
question, not a layer defect.

Sentinel live run: counts agree (BestBook sentinel 41,897 vs reader
42,087 = 0.45%, the delta is file growth between two sequential scans
of a live-appending file; Kalshi exact 1,132 = 1,132); slate-date
spot-check 10/10 sampled NBA events agree, exit 0.

## Where the spec met tape reality (named, not silently deviated)

1. **No tip timestamps exist in any tape.** Neither BestBook rows nor
   Kalshi rows/meta carry a tip time, so `event_tip_ts_utc_ms` is null
   on every real row and `slate_date_et` falls back to the date each
   source embeds in its own event identity (bb_event date; Kalshi
   ticker date segment). The ruling's canonical derivation
   (`slate_date_et_from_tip_ms`, ET conversion of a true tip time) is
   implemented and unit-tested, ready for any source that carries one.
2. **No game_phase exists in any tape.** Phase is a caller parameter
   (default PREGAME); the ruling's TTL table is implemented verbatim.
3. **PMUS_BOOKS has no tape on this VM.** It is in the contract (enum
   + TTLs), but `add_source` refuses PMUS rather than guessing a
   format for a file that does not exist here.
4. **The ruling's size math assumes ~2.5–5k keys; BestBook is bigger.**
   The <50MB RSS / <50ms p99 gates PASS at Kalshi scale (14.7MB,
   2.2ms median) and for NHL/CBB/NFL BestBook slices, and DO NOT hold
   for whole-tape BestBook materialization in stdlib Python (91.7MB,
   116ms median over 27,821 rows; NBA slice alone is 17,166 rows).
   Mitigations already in: streamed byte-offset refresh (an earlier
   whole-file read peaked at 440MB on the Kalshi file; now 14.7MB),
   base-row caching, pre-materialization sport filtering. Whole-slice
   BestBook reads remain over the gate; migration lanes should read
   filtered slices.
5. **BestBook `size` is deliberately not surfaced as depth.** Some
   books' rows carry `size`, but the ruling sets depth null for
   non-CLOB feeds, and the standing fleet rule bans BestBook size for
   depth purposes (it does not match Kalshi depth). Depth is null on
   every BESTBOOK_NORM_27 row, including the exchange books (novig,
   px, polymarket) inside the feed.
6. **Hydration precedence** where the ruling's prose overlaps,
   documented in code: poller-dead → UNHYDRATED_TAPE takes precedence
   over STALE; a banked empty book is NO_QUOTE while the poller lives,
   regardless of the snapshot's age.
7. **UNHYDRATED rows for never-banked markets require a catalog.**
   The reader cannot invent markets it has never seen;
   `iter_latest_by_market(..., catalog=[...])` emits UNHYDRATED_TAPE
   rows for catalog markets with no snapshot. Without a catalog,
   UNHYDRATED still occurs fleet-wide when a poller dies (state 1's
   second clause).
8. **`iter_latest_by_market`'s as_of is the evaluation clock**, used
   for all age math; the latest map holds the freshest banked state.
   True historical as-of reconstruction is `iter_events`' job.
9. **The BestBook measurement tape rotates under the reader** (a
   538MB segment rotated at 15:31Z mid-smoke; the live file restarted
   small). The reader's shrink→reset path handles it; a consumer
   holding an index across rotation rescans the new segment.
   Appends are bursty: the file grew 13.9MB → 43.9MB while the newest
   row timestamp stayed at 15:31:45Z.
10. **Sentinel is 163 lines, not ~80.** Two fully independent parsers
    plus subprocess plumbing did not fit in 80; the independence
    property (zero shared imports, verified) was kept over the line
    target. Its spot-check treats a one-day cross-source date
    difference as the divergence signature and skips rematches further
    apart (same teams, genuinely different games).
11. **Older Kalshi poller files lack `ev`/`series`** (measurement
    file: 14,088/14,088 rows); both are derived from `tk`. Newer files
    carry them and they are preferred.
12. **First-load parse cost** (steady-state refresh is incremental):
    BestBook segment 94,430 rows in 2.3 s; desk props 221,278 rows in
    ~15 s.
