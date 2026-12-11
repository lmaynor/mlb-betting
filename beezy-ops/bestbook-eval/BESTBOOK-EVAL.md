# BestBook API evaluation — interim report (first verification, Nov 29 2026 night)

Status: recorder LIVE and verified against our own Kalshi tape on a partial
window (03:39–03:47Z, two in-progress NBA games). **No pass/fail grade yet** —
the plan's bars need a full slate and 48h of liveness. What remains is listed
at the bottom.

## What was built

- `bestbook_recorder.py` — WebSocket client for `wss://api.bestbook.app/v1/stream`.
  Subscribes to the full NBA and NFL league boards (no books/types narrowing).
  Applies the documented protocol (snapshot → updates, resync = drop state,
  heartbeat live flags). Every message is banked with our UTC receive
  timestamp to `bestbook_stream.jsonl`. The API key comes from the process
  environment only (supervisor pulls it from Secret Manager
  `bestbook-api-key` at each start), is sent as an Authorization header
  (never in the URL), and is never written to disk or logs.
- `run_bestbook.sh` — flock supervisor in the NBA poller pattern: restart on
  crash, clean exit at the hard stop **2026-12-02T08:00Z**.
- `bestbook_feed_health.log` — connect/subscribe/snapshot events, heartbeat
  live flags, live:false episodes, resyncs, API errors, disconnects,
  reconnects, segment rolls, and a stats line every 60s.
- Fleet: registered as `bestbook-recorder` in `~/workspace/beezy/fleet/registry.json`
  (proof = health log, 300s threshold, hard stop 2026-12-02T08:00Z). The
  03:44:44Z watchdog cycle already reports it **OK** (proof age 37.8s).
- Library note: `websockets` 17.4 was installed into `~/.build1-venv`
  (it was absent).

### Volume finding and the one design adjustment

The full two-league board is heavy: each update message is board-wide
(~1,865 price entries, ~0.4 MB) at ~2 messages/s during live play, i.e.
~0.9 MB/s raw. Rather than narrow the subscriptions (which would compromise
the coverage grading), the recorder rolls the bank at 256 MB: closed
segments are gzipped in a background thread
(`bestbook_stream_segNNN.jsonl.gz`, ~9–10x smaller; seg000 rolled at
03:44:06Z, 27.4 MB gz). Every message is still banked with its receive
timestamp; readers must read segments in order, then the active
`bestbook_stream.jsonl`. At the observed live-play rate the stored burn is
~0.1 MB/s; it falls off sharply when games end.

One operator interruption, disclosed: the recorder was restarted once at
03:42:20–03:43:02Z to ship the rotation code (old build had no rotation).
That ~40s gap is in the health/recorder logs and was not a feed failure.

## First verification: BestBook vs our own Kalshi tape (LACGS + MINSAC)

Method: BestBook's Kalshi moneyline prices for `nba:2026-11-29-LAC-GSW` and
`nba:2026-11-29-MIN-SAC`, taken (a) from the stream snapshot banked at
03:39:27Z and (b) from a fresh REST pull at ~03:40:27Z, compared against our
own order-book tapes (fastml + main) at each price's `book_ts`. Our best YES
ask = 1 − best NO bid in our book at that moment. Full numbers in
`first_check.json` (script: `analyze_first_check.py`).

### Correctness — prices agree

| Sample | Side | BestBook | Our ask | Our bid | Diff vs ask |
|---|---|---|---|---|---|
| snapshot | LAC (yes) | 0.36 | 0.37 | 0.36 | −1c (at our bid) |
| snapshot | GSW (no) | 0.63 | 0.64 | 0.63 | −1c (at our bid) |
| snapshot | MIN (yes) | 0.95 | 0.95 | 0.94 | 0 |
| snapshot | SAC (no) | 0.06 | 0.06 | 0.05 | 0 |
| REST | LAC (yes) | 0.39 | 0.39 | 0.38 | 0 |
| REST | GSW (no) | 0.62 | 0.62 | 0.61 | 0 |
| REST | MIN (yes) | 0.97 | 0.97 | 0.96 | 0 |
| REST | SAC (no) | 0.03 | 0.03 | 0.02 | 0 |

8 of 8 within 0–1c of our best ask, zero wrong-side, zero stale or wild
prices. The two snapshot deviations sat exactly at our best bid (1c inside
the ask) — consistent with a price that moved between BestBook's exchange
timestamp and our freshest book row, not with a mapping error.

### Freshness — BestBook is fresher than our own capture

- Snapshot sample: BestBook's `book_ts` was 03:39:26.2Z; the prices reached
  our disk at 03:39:27.7Z (~1.5s end to end). Our freshest tape rows at that
  instant were already 3.6–4.3s old.
- REST sample: our freshest tape rows trailed BestBook's `book_ts` by
  10.8–12.6s.
- Our own cadence for reference: fastml moneyline tape median gap 5.0s,
  main book tape ~32s. BestBook pushes updates ~2/s while prices move.

On tonight's evidence their Kalshi view is both correct and several seconds
fresher than the freshest tape we produce ourselves.

### Size caveat — semantics not yet pinned down

BestBook's `size` did **not** match our top-of-book ask size on the same
rows (e.g. SAC REST sample: theirs 95,127 vs our top level 10,750; LAC
snapshot: 1,447 vs 1,631; in both directions). The price is the ask, but the
size looks like some deeper aggregation. This must be resolved before any
execution use; it does not affect the witness/freshness grading.

### Coverage tonight (snapshot, 03:39:27Z)

- NBA board: 5,982 lines across 13 events; NFL board: 15,619 lines across
  16 events (snapshot sizes: NBA 3 messages, NFL 8 messages).
- LACGSW: 798 lines, 19 books present, 649 lines carrying a Kalshi price.
- MINSAC: 1,631 lines, 23 books present, 699 lines carrying a Kalshi price.
- Our own capture for the same games is Kalshi-only: 320 game-line markets
  per event in our meta (165 spread + 145 total + 10 game tickers), plus the
  separate props tape. BestBook's per-game Kalshi line count is ~2x our
  game-line markets because it also carries Kalshi period lines (quarters/
  halves) and player props on the same event, alongside 18–22 other books
  we do not capture for NBA at all.

### Feed health, first window (03:39–03:47Z)

- `live: true` from the first message and throughout; **zero live:false
  episodes, zero resyncs, zero API errors, zero disconnects** (other than
  the disclosed operator restart). No heartbeat lines yet — expected:
  heartbeats only follow 15s of silence and the feed has been continuously
  busy; the 60s stats lines carry the live flag meanwhile.
- Message rate while two NBA games were live: ~2/s sustained
  (361 updates in the first ~3 min after relaunch; 241 in the comparable
  window before it).

## What remains for the full pass/fail grading (per BESTBOOK-EVAL-PLAN.md)

1. **Freshness, full**: median arrival vs our tapes across a full slate,
   including Novig and ProphetX (tonight's check was Kalshi moneyline only).
2. **Correctness, full**: the 200-line sample against venue sources
   (tonight: 8 moneyline prices, all clean).
3. **Coverage %**: a full NBA slate (Dec 1) + MNF for NFL; per-family
   percentages, Tier-1 props especially. Tonight's counts are encouraging
   but are two late games, not a slate.
4. **Liveness honesty**: 48h of the health log — live:false episodes (none
   yet), resyncs, disconnect/reconnect behavior, and spot-checking any
   live:false window against venue tapes.
5. **Size semantics**: determine what BestBook's exchange `size` aggregates
   before the feed is trusted for anything execution-adjacent.
6. Grading against the plan's pass bars happens only after 1–4; the
   recorder and fleet watchdog run unattended to the Dec 2 08:00Z hard
   stop in the meantime.
