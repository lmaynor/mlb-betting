# BestBook integration (OPS-21) — standing price layer

Built Nov 29, 2026 (night) by the integration lane, on top of the
evaluation lane's recorder. Owner direction: Luc subscribed to BestBook
($22/mo) and directed integration explicitly, reopening the Nov 17
BestBook stop and the Nov 27 free-data-only rule for this line item.

## Source hierarchy (owner correction, Nov 29)

- **BestBook is the PRIMARY witness / execution price source.**
- **ParlayAPI is the SECONDARY filler** — Luc is still paying for it
  and directed it stay on "for a little bit." The retirement step in
  the original integration brief is CANCELLED and reversed: nothing
  about the ParlayAPI capture was disabled, blocked, or changed. Its
  supervisor/watchdog situation was left exactly as found, and its
  banked rows are untouched. Use ParlayAPI where BestBook coverage is
  thin or during BestBook `live: false` episodes.

BestBook prices are witness, benchmark, staleness measurement, and
best-price routing data ONLY — never a model input (modeling
doctrine: market odds are the benchmark to beat and a witness to
check against, never the model's main input or target).

The API key lives in Secret Manager as `bestbook-api-key` (project
concrete-crow-445205-m4). Every consumer reads it into the process
environment at launch only (supervisors pull it via `gcloud secrets
versions access latest`); the query layer passes it to curl through a
stdin config (`curl -K -`). It never appears in argv, on disk, or in
any log.

## What is standing now

All in `~/workspace/beezy/bestbook-eval/`, all fleet-registered in
`~/workspace/beezy/fleet/registry.json`:

1. **Recorder (standing)** — `bestbook_recorder.py` under the flock
   supervisor `run_bestbook.sh`, fleet name `bestbook-recorder`,
   `hard_stop: null` (converted from the evaluation build: the
   2026-12-02T08:00Z hard stop was removed from both the recorder and
   the supervisor). Subscriptions: **NBA + NFL + NHL** (NHL added in
   the conversion — it is the saves lane's witness). **CBB added
   Nov 30, 2026** (league `cbb`, same league-board shape) for the
   MOD-06 forward closing-line bank: first CBB snapshot 04:47:23Z
   (1,614 lines, 11 events), rows bank into the same raw stream and
   the all-leagues normalized tape with `game: null` (no Kalshi CBB
   meta exists; `build_mapping` now includes `cbb` and a
   league-equality guard prevents cross-league code collisions).
   Measured late-evening increment: ~150–200k normalized rows/hr
   (~70–90 MB/hr), driven mainly by Novig price flapping on CBB
   totals/spreads; retention patterns are file-based and cover the
   new segments unchanged. The raw stream
   banks verbatim with our UTC receive timestamps to
   `bestbook_stream.jsonl`, rolling at 256MB to
   `bestbook_stream_segNNN.jsonl`, gzipped in a background thread
   (~9–10x). Health events (connects, snapshot completions, live
   flags, live:false episodes, resyncs, 60s stats) go to
   `bestbook_feed_health.log`, which is also the fleet freshness
   proof (300s threshold). Verified after conversion (03:58Z):
   subscribe_sent for nhl, NHL snapshot_done (5,331 lines), all
   three leagues `live: true`, fresh rows banking.
2. **Witness / normalizer (standing)** — `bestbook_witness.py` under
   `run_bestbook_witness.sh`, fleet name `bestbook-witness`,
   `hard_stop: null`, proof `bestbook_witness_state.json` (600s
   threshold; state is rewritten at least every 10s, including
   mid-pass during catch-up). It tails the raw bank and emits the
   normalized tapes described below. It also refreshes the mapping
   in-process at startup and every ~20h (when the key is in its
   environment), which is how the mapping stays daily-fresh.
3. **Query layer** — `bestbook_query.py` + the `bbq` CLI wrapper
   (below).

Not touched, by design: the frozen Kalshi/Novig singles forward
captures (pre-registered protocols — BestBook banks alongside them,
never into them) and the live executor (not modified, not
fleet-registered by this lane; the fleet watchdog deliberately
excludes live-money executors).

## Query layer interface

Module: `bestbook_query.py` (importable; `BoardState`, `tape_files`,
`iter_records`, `best_per_side`, `build_mapping`, `resolve_game`).
CLI: `./bbq <cmd>` from the bestbook-eval folder (the wrapper pulls
the key from Secret Manager into the environment and execs the
module; REST goes through curl because urllib's chunked reads
truncate through this VM's egress proxy).

- `bbq state-info` — replay/refresh the board state from the banked
  tape (segment-aware: rolled `.jsonl` and `.jsonl.gz` segments plus
  the live file, with rollover recovery) and report message count,
  lines/events in state, `live` flag, seq. State caches to
  `bestbook_state_cache.json`.
- `bbq game <our code | bb event id>` — the game's lines from current
  state, each with its best price per side. Accepts our codes
  (`LVCLE`, `MINSAC`) or BestBook event ids.
- `bbq price <line id>` — the full line object: every book's current
  price for that line.
- `bbq best <line id>` — best available price per side:
  `{book, american, decimal, prob, fee, size, fee_adj_decimal,
  book_ts, since, n_books}`. `fee_adj_decimal = decimal × (1 − fee)`
  for exchange prices (fee is per $1 of payout); null for
  sportsbooks.
- `bbq lines <event id>` / `bbq events [--league]` — raw REST passthroughs.
- `bbq build-mapping` — rebuild the identifier mapping (below).

Verified live Nov 29 night against the tape: state-info replayed
1,839 messages → 21,181 lines / 34 events, live=true; `game LVCLE`
returned 1,640 lines with per-line bests (moneyline best yes bol
-150 over 21 books, best no fan +160 over 22 books); `best` on the
LVCLE moneyline returned Kalshi -108 (size 87,369, fee-adj decimal
1.8894) / rebet +205; `price` returned all 45 book prices for the
line. Note: concurrent `bbq` invocations share the state cache; a
reader can briefly see the previous rebuild's state.

## Identifier mapping

`bestbook_mapping.json`, **bidirectional and versioned by date**:
top-level `by_our_code` and `by_bb_event` indexes over the same
entries, a `mapping_version` (the build's US date), and a dated
snapshot `bestbook_mapping_<YYYY-MM-DD>.json` written alongside on
every build. Built from the events endpoint + per-event line
structure + our Kalshi meta files
(`live-odds-measurement/kalshi_market_meta.jsonl`,
`live-sniper-signals/nba/nba_kalshi_market_meta.jsonl`), with a
team-alias normalization table (GSW↔GS, NYK↔NY, WAS↔WSH, LV↔OAK,
JAX↔JAC, UTA↔ARI, …). Each matched entry carries our code, the
BestBook event id, the Kalshi game event, all Kalshi tickers for the
game (grouped by event, with floor strikes), per-type line counts,
and the full game-line ids (moneyline/spread/total/team_total).

Coverage, first build 2026-11-30T03:42Z (6 matched): **every
still-listed Nov 29 game that had Kalshi meta matched cleanly —
NBA 2/2 live (LACGSW, MINSAC), NFL 1/1 live (LVCLE)** — plus three
Nov 30 games (LALHOU, OKCBKN, WASCHA). Unmatched ours (29): finished
Nov 29 games already off BestBook's board plus past NFL games in our
meta (the events endpoint lists only the current board). Unmatched
BestBook (29): future Dec 3–7 NFL and Dec 4–25 NBA games with no
Kalshi meta banked yet, plus all 6 Nov 30 NHL events (no KXNHL game
meta exists in the harvested meta files yet — the mapping gains NHL
entries as soon as NHL Kalshi meta is banked). The mapping is a
living file: finished games drop off on rebuild by design (a 04:03Z
rebuild showed 5 matched as LACGSW ended). It serves live/upcoming
witness use; historical resolution lives in the tapes themselves,
which carry both id systems on every row.

## Normalization layer (owner design requirement)

The raw stream stays banked verbatim as evidence. The witness emits
a **normalized tape derived from it in our own book-tape
conventions** — the same field names and semantics as the Kalshi
book tapes (`kalshi_books.jsonl` / `kalshi_snapshots.jsonl`) — one
row per book-side price state, so the LVCLE post-game join, the
Stage 0 audit, and signal grading read BestBook rows with the same
code that reads the other tapes, no per-consumer glue.

Two additive files (nothing existing is rewritten):

- `~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl` — all leagues
- `~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl` — NBA only (Stage 0 audit book side)

### Field mapping

| Normalized field | Semantics | BestBook source |
|---|---|---|
| `t`, `ts` | OUR UTC receive time (epoch + ISO) — the join timestamp | raw record's receive stamp |
| `source` | `"bestbook"` | constant |
| `game` | our game code (`LVCLE`, `MINSAC`) or null | mapping (by_bb_event) |
| `ev` | our Kalshi event ticker or null | mapping |
| `tk` | our Kalshi market ticker or null — moneyline always (winning team's ticker); totals when the strike matches a Kalshi floor_strike exactly; spreads null (Kalshi's spread series is a margin ladder, no 1:1 main-spread market) | mapping + strikes |
| `bb_event`, `bb_line` | BestBook event / line ids | line object |
| `book` | venue id (`dk`, `fd`, `kalshi`, `novig`, `px`, …) | price object |
| `market` | market type (`moneyline`, `spread`, `total`, `player_points`, …) | line object |
| `period`, `team`, `player`, `line` | period / team / player id / the number | line object |
| `side` | `"yes"` / `"no"` | price object |
| `prob`, `american`, `decimal` | the price, three ways (`prob` is pre-fee) | price object |
| `size` | contracts available at the price (exchanges), else null | price object |
| `fee` | fee per $1 of payout (exchanges), else null | price object |
| `book_ts` | the exchange's own timestamp, ms — THE staleness field | price object |
| `removed` | `true`, only on removal rows | derived |

**`since` is deliberately NOT carried.** It is documented as
approximate on exchanges and must never be used for staleness math;
joins use `book_ts` plus our receive time (`t`/`ts`).

### Emission semantics

- A row is emitted when a book-side's price identity (american,
  decimal, prob, fee) changes, when it is removed, or on a resync
  flush. Size is carried on each row as of emission but never
  triggers one by itself (exchange sizes wobble constantly without
  the price moving; this is a price-state tape — depth history
  lives in the raw bank and the venue-direct Kalshi book tapes).
  Verified clean on a 419k-row sample: zero exact duplicates, mean
  4.1 rows per book-side key.
- **Resync handling:** a `resync` message first emits removal rows
  for every held price, then state clears and the rebuilt snapshot
  re-emits as new — a feed restart never leaves stale prices
  readable across the boundary.
- **Seq resets** cannot corrupt or double-count the tape: emission
  diffs against held state, never against seq. Regressions are only
  counted in `bestbook_witness_state.json` (`seq_resets`,
  `resyncs`) for diagnostics.
- Reconstruction: take the latest row per (`bb_line`, `book`,
  `side`) at or before the join timestamp — the same read pattern
  as our other tapes.
- Outputs roll at 512MB to `<name>.<UTC stamp>.jsonl` and gzip in a
  background thread (the recorder's segment pattern).
- Tonight's files contain stacked partial replays from the build
  iterations (the witness was restarted several times while its
  emission rule was tuned; each restart re-asserts held prices
  once). Every row carries its receive timestamp and reconstruction
  is latest-row-wins, so joins are unaffected. Steady-state
  operation from the final build is append-only.

### Volume reality (measured)

The 27-book firehose during live play is heavy: the raw bank grows
~0.9 MB/s uncompressed (~0.1 MB/s gzipped) with two leagues live,
and the normalized tapes accrue on the order of 1 GB per live-slate
hour before roll+gzip (~6x reduction). Quiet hours are a trickle.
Retention beyond the roll+gzip now in place is an open operations
item (below).

## What remains

- **Gambly best-price routing** — named later consumer, NOT built.
  The query layer's `best` output (book, fee-adjusted price, size)
  is the interface it will consume.
- **Maker-lane reference prices** — named later consumer, NOT built.
- **Evaluation grading** — the eval lane's full pass/fail bars
  (freshness vs our Kalshi cadence, 200-line correctness sample,
  coverage %, 48h liveness) still need a full slate + 48h; see
  BESTBOOK-EVAL.md. Integration does not pre-judge the grade.
- **Retention policy** — rolled `.jsonl.gz` archives (raw segments
  and normalized tapes) have no expiry yet; at measured rates the
  disk (210GB free Nov 30) holds roughly 5–6 weeks of slates.
  Needs an owner/ops call before it becomes urgent.
- **NHL Kalshi meta** — banking KXNHL game meta would let the
  mapping resolve NHL games to our codes/tickers (BestBook NHL rows
  currently carry `game: null` and resolve only via `bb_event`).
- **Per-line Kalshi tickers for spreads** — intentionally null
  (margin-ladder mismatch, above); revisit only if a consumer
  needs spread-level Kalshi linkage, and then as strike-table work.
