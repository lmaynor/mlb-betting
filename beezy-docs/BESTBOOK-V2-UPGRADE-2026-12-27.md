# BestBook v2 upgrade: research, shadows, and cutover plan

Dec 27, 2026. Prepared at Luc's direction (17:00 CT: BestBook said "we
should upgrade to v2"; 17:21 CT: "We should upgrade all"). Every v1
surface was inventoried, each v2 equivalent was established from
BestBook's own published docs, the stream and the REST surfaces were
shadowed against production with the same key, and no production
surface was changed. Every cutover below is Luc's call on this
evidence.

## Bottom line

v2 is a format revision on the same service, not a new service. The
endpoint moves from `wss://api.bestbook.app/v1/stream` to
`wss://api.bestbook.app/v2/stream` (REST: `/v1/...` to `/v2/...`), the
key, auth, subscriptions, snapshots, resync, errors, close codes and
limits are unchanged, and the two versions run in parallel on one key,
counting together against the same 3-socket limit. What changes is the
shape of prices: in socket updates `prices` becomes an object keyed by
line id instead of an array; a price no longer carries its `line` id
or a `decimal` (decimal odds are `1 / prob`); `american` appears only
on sportsbook prices (exchanges price by `prob` alone); fields without
a value are omitted instead of sent as `null`; a price whose only
change is its exchange timestamp is no longer resent; a moneyline move
sends just the price instead of the whole line; the heartbeat fires
every 15 seconds carrying each exchange's newest `book_ts`; and Circa
Sports and PropBuilder, which the v1 socket refuses, flow on v2.
BestBook publishes no v1 shutdown or deprecation date: its v1 page
says v1 is "still served and unchanged" (checked Dec 27, 2026). The
upgrade is worth doing on the merits (less data for the same board,
two more books, a real exchange-freshness signal), not against a
deadline.

## What v2 changes, from BestBook's docs

Primary sources, all at bestbook.app, read Dec 27, 2026:
`api/docs/v1` (the vendor's own difference table and migration guide,
followed as the spec here), `api/docs/websocket-quickstart`,
`api/docs/subscribe`, `api/docs/snapshot`, `api/docs/update`,
`api/docs/heartbeat`, `api/docs/lines-and-prices`, `api/docs/books`,
`api/docs/events`, `api/docs/rest-quickstart`, `api/docs/limits`,
`api/docs/socket-errors`. Everything below is from those pages; the
docs are public and complete for this task, nothing needed Luc's
account.

| Aspect | v1 | v2 |
| --- | --- | --- |
| Stream endpoint | `wss://api.bestbook.app/v1/stream` | `wss://api.bestbook.app/v2/stream` |
| REST base | `https://api.bestbook.app/v1` | `https://api.bestbook.app/v2` |
| Auth | Bearer header (or `X-API-Key`, or `?key=`) | same |
| Compression | permessage-deflate required | same |
| Subscriptions | subscribe / unsubscribe / ping, 50 per socket | same |
| Snapshot / resync / removed / removed_prices | as deployed | same |
| `prices` in a socket update | array of price objects | object: line id to that line's price array |
| Price's line id | `line` field on every price | taken from where the price sits; no `line` field |
| Price `decimal` | on every price | gone; decimal odds are `1 / prob` |
| Price `american` | on every price | sportsbooks only; exchanges use `prob` |
| Empty fields | sent as `null` | omitted |
| Books-filtered subscription | whole line resent on every change | only the prices that moved |
| Moneyline price move (socket) | whole line resent in `lines` | only that price |
| Only `book_ts` / `since` changed | price resent | nothing sent |
| Heartbeat | after 15 s of silence, no `books` | every 15 s, with `books`: each exchange's newest `book_ts` |
| Circa Sports, PropBuilder | REST only; socket requests for them refused ("only on /v2/stream") | REST and socket |
| Limits | 3 sockets at once, v1 and v2 counted together; 6 connects at once then 1 per 3 min; REST 300 burst refilling 5/s | same pool |

Deprecation: no date published anywhere reachable (docs, API page,
terms). v1 is described as the "older format," "still served and
unchanged." BestBook's stated change policy in its docs is that new
books, fields and market types arrive without notice and breaking
changes ship as a new version; there is no changelog or status page.
The vendor's migration guide is six steps, socket-first: change the
URL, read update `prices` as an object, take a price's line from its
position, treat a missing field as null, use `prob` where `decimal`
or exchange `american` was used, and judge exchange freshness from
the heartbeat's `books`.

## The stream shadow

A copy of the production recorder, pointed at v2, ran bounded under a
flock supervisor mirroring `run_bestbook.sh` (key from Secret Manager
into the environment only), Dec 27, 2026, 23:03:40Z to 23:38:25Z
(34.8 minutes, evening NBA/NHL flow), banking to
`~/workspace/beezy/bestbook-v2-shadow/` only. Production's socket
count went from 1 to 2 of the allowed 3 for the run; the production
recorder was not touched. The v2 recorder connected once, took all
five league snapshots (112,153 lines: NBA 51,306; NFL 30,583; NHL
12,679; CBB 1,773; CFB 15,812), and stayed live with no disconnects
and no live:false episodes: 4,398 messages (164 snapshot, 4,098
update, 136 heartbeat) and 2.62 GB of wire bytes. The v2 heartbeat
arrived every 15 seconds carrying the `books` freshness map
(kalshi, novig, novigp, polymarket, px), as documented.

## The stream comparison

`compare_v2_shadow.py` (same directory) classified every price both
recorders banked over the overlap window, Dec 27, 2026, 23:03:40Z to
23:38:25Z (34.7 minutes), each against its own running board. Full
output: `comparison.json` in the shadow directory.

Traffic for the same board activity:

| Measure (34.7 min window) | v1 (production) | v2 (shadow) |
| --- | --- | --- |
| Update messages | 4,136 | 4,168 |
| Update bytes banked | 7.18 GB (206.7 MB/min) | 2.80 GB (80.7 MB/min) |
| Price objects carried | 30,821,927 | 18,116,930 |
| Genuine value changes | 14,775,929 | 14,997,148 |
| Stamp-only resends | 10,277,746 | 316,003 |
| Pure duplicate resends | 4,109,976 | 1,374,953 |
| removed_prices / removed_lines | 1,167,679 / 177,393 | 1,189,038 / 174,284 |
| Heartbeats banked | 0 | 139 |

The two streams carried the same market: update counts within 1%,
genuine value changes within 1.5% (v2 slightly higher, consistent
with the two extra books), removals within 2%. The difference is
bulk. v2 banked 61% fewer update bytes and 41% fewer price objects
for that same flow, and the mechanism is exactly the documented one:
on v1, 10.28 million of the classified price entries (35.2%) were
stamp-only resends, a price resent because its `book_ts` or `since`
moved while its value stood still; on v2 that class is 316,003
entries (1.9%), the residue arriving inside whole-line resends sent
for a sibling price. v1 also resent 4.11 million pure duplicates
against v2's 1.37 million. One classification caveat: entries a
stream showed for the first time inside the window are excluded from
the shares (1.66M on v1, 1.43M on v2); the v1 share is therefore a
lower bound, because v1's running board entered the window already
warm from its 22:16Z connect while v2's was built by its in-window
snapshots.

Heartbeats: v1 banked none in the window (its heartbeat fires only
after 15 seconds of silence, and flow never paused that long), while
v2 banked 139, one every 15.0 seconds, each carrying the `books`
freshness map with exactly the five exchange keys (kalshi, novig,
novigp, polymarket, px). Sequence numbers: v1's socket `seq`
advanced monotonically, 204,218 to 208,380 across the window. The v2
socket's `seq` sat in a different, much smaller range (43,765 on the
first message, 43,764 on the last) and does not advance like the
board counter; whatever it counts, it is not the shared sequence.
The shared counter does exist on REST, where the probe's `/events`
calls seconds apart returned `seq` 207,493 (v1) and 207,495 (v2).
Nothing downstream of ours reads socket `seq` except the recorder's
own health log, but the cutover plan notes it so nobody mistakes the
v2 value for a stalled board.

Coverage, from each recorder's own connect snapshots (v1 at
22:16:37Z, v2 at 23:03:40Z, so the boards are 47 minutes apart and
line-set differences include ordinary churn):

| Snapshot board | Lines | Prices | Books |
| --- | --- | --- | --- |
| v1 | 109,951 | 616,720 | 26 |
| v2 | 112,153 | 615,359 | 28 |

103,619 lines are common; 6,332 appear only on v1's board and 8,534
only on v2's, the expected shape of 47 minutes of line churn on a
live evening (the league mixes differ the same way, e.g. NFL lines
28,055 vs 30,583). The structural difference is the book list: Circa
Sports (940 prices) and PropBuilder (11,615 prices) appear only on
v2, 12,555 prices, 2.0% of the v2 board, from books the v1 socket
cannot carry at all. Per-book counts for the shared books move both
ways between the two boards (Polymarket 30,205 vs 35,430; ProphetX
38,887 vs 35,180; Onyx 55,907 vs 50,795), consistent with board age,
not format. On the 564,518 (line, book, side) price keys present on
both boards, 54.0% agreed on `prob` within 0.0001 and the median
absolute difference was 0.0 (p90: 0.0222); with live NHL and NBA
games in play across a 47-minute gap, that is the signature of the
same board at two times, and the REST probe below is the same-time
evidence (98.2% and 99.9% agreement on calls seconds apart).

Latency, measured on a deterministic 1-in-16 sample of
(line, book, side) keys (225,416 matched first changes to an
identical `prob`): the median first sighting was 5.0 seconds earlier
on v2 than v1, but the spread is wide (10th percentile 38.9 s
earlier on v2, 90th percentile 382.1 s earlier on v1) and only
23.8% of matches landed within a second of each other. In-play
prices revisit the same `prob` repeatedly, so first-change pairing
across two independent sockets is a loose instrument at this scale.
The honest reading: both streams deliver the same changes within
seconds of each other, v2 shows no latency penalty, and this method
cannot prove a sub-minute advantage either way.

## The REST shadows

`rest_probe.py` (same directory as the stream shadow) called each
v1/v2 pair back to back with the stored key and the declared agent
User-Agent on Dec 27, 2026, about 23:30Z. Raw results:
`rest_probe.json` in the shadow directory.

- `/leagues`: byte-identical payloads. Five leagues, same event
  counts (cbb 66, cfb 28, nba 24, nfl 20, nhl 25).
- `/books`: identical 30 book ids on both versions.
- `/events?league=nba` and `?league=cfb`: identical event id sets
  (20 and 28), identical event object keys; the two calls' `seq`
  values sat 2 apart, the same board counter seconds apart.
- `/events/{id}/lines`, NBA ATL-SAS (in play): 4,770 lines on both
  versions, zero lines unique to either; 35,010 common
  (line, book, side) price keys; 34,378 of them (98.2%) agreed on
  `prob` within 0.0001, the rest being live movement between the two
  calls seconds apart. Field shape is the whole story: v1 put all 10
  fields on all 35,035 prices, with explicit nulls for `book_ts`,
  `fee` and `size` on the 27,673 sportsbook prices; v2 had no `line`
  and no `decimal` anywhere, `american` on exactly the 27,672
  sportsbook prices and on no exchange price, and `book_ts` / `fee` /
  `size` only on the 7,351 exchange prices. Circa (30 prices) and
  PropBuilder (671) were present on REST in both versions, as the
  docs say; their v1 absence is a socket-only gap.
- `/events/{id}/lines`, CFB ARIZ-DUKE (the contest's league): 1,314
  lines on both, zero unique to either; 7,243 common price keys,
  7,236 (99.9%) agreeing on `prob`. In v2, Kalshi's 489, ProphetX's
  725, Polymarket's 366 and Novig's 180 prices on this event carry
  no `american` at all. That is the contest surface's one real
  exposure (see the table).

## Per-surface inventory and verdicts

| # | Surface | v1 endpoint | v2 endpoint | What changes | Shadow verdict | Cutover readiness |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Stream recorder, `bestbook-eval/bestbook_recorder.py` (supervised by `run_bestbook.sh`, fleet registry) | `wss://api.bestbook.app/v1/stream` | `wss://api.bestbook.app/v2/stream` | Update `prices` array to object; prices lose `line` and `decimal`; exchange prices lose `american`; nulls omitted; stamp-only resends stop; moneyline moves stop resending whole lines; heartbeat gains `books`; Circa and PropBuilder start flowing | Shadowed 34.7 min against production: same flow (value changes within 1.5%), 61% fewer update bytes, stamp-only resends 35.2% of v1 classified traffic vs 1.9% on v2, Circa + PropBuilder present only on v2 (12,555 snapshot prices) | Ready to prepare, not a flip: the recorder banks raw messages, so the banked format changes under the witness. Needs the translation decision in the plan below before any cut |
| 2 | Mapping build harvest, `bestbook-eval/bestbook_query.py` `build_mapping` (run as `bbq build-mapping` by the Rust witness supervisor when the mapping ages past 3 h) | `GET /v1/events?league=`, `GET /v1/events/{id}/lines` | `GET /v2/events?league=`, `GET /v2/events/{id}/lines` | Same payloads modulo the price format: no `line` / `decimal` on prices, exchange prices without `american`, no explicit nulls. The build reads line ids, team/player identity and price presence, so its exposure is the field-presence rules, not values | REST probe covered both endpoints for nba and cfb with identical line sets and 98-100% prob agreement | Ready: smallest blast radius of any surface. Change the two path strings, treat missing fields as null (the code already reads with `.get`), rerun one build against v2 and diff the mapping against the v1-built one before letting the supervisor use it |
| 3 | `bbq` operator CLI (same file, `events` / `lines` subcommands) | `GET /v1/events`, `GET /v1/events/{id}/lines` | same paths on `/v2` | Same as #2; output is read by a human or an analysis script | Covered by the same probe | Ready with #2: it shares `api_get` and the path constants, so it moves in the same edit |
| 4 | Contest pricing, `contest/bestbook.py` (live tree `mlb-betting-main/contest/`, deployed with the contest) | `GET /v1/events?league=`, `GET /v1/events/{id}/lines` | `GET /v2/events?league=`, `GET /v2/events/{id}/lines` | Events payload identical. Lines payload: exchange prices lose `american`, and the contest's price filter is `american is not None`, so Kalshi, ProphetX, Polymarket and Novig prices (1,760 of 7,243 on the probed CFB event) would silently drop out of contest pricing medians and best-price picks unless the filter learns to derive american from `prob` | REST probe covered cfb exactly: line sets identical, the american gap measured | Not ready as a bare flip: one contained code change first (derive american from prob where american is absent), with a test on a v2 payload. Then it is a path change. Contest deploys remain Luc's go, as today |
| 5 | First-check analysis, `bestbook-eval/analyze_first_check.py` | `GET /v1/events/{ev}/lines?types=moneyline&books=kalshi` | `GET /v2/events/{ev}/lines?types=moneyline&books=kalshi` | It reads `prob`, `size`, `fee`, `book_ts`, `since` from Kalshi prices, all of which v2 keeps; the books filter behaves the same | Endpoint and fields covered by the probe (Kalshi lines payload compared) | Ready whenever it is next run: a path change only. It is a one-off analysis tool, not standing infrastructure, so nothing breaks if it moves last |
| 6 | Coverage census method (ad hoc, documented in `BESTBOOK-COVERAGE-CENSUS-2026-12-23.md`; no standing script) | `GET /v1/leagues`, `GET /v1/books` | `GET /v2/leagues`, `GET /v2/books` | Nothing: payloads byte-identical today | Probed directly: identical | Ready trivially: the next census should call v2 and say so |
| 7 | Book-name reference in `panel-fair/panel_fair.py` | comment citing the `/v1/books` list | `/v2/books` list | No code call exists; the tier table's book names come from the books list, whose ids are identical across versions | Covered by the books probe | No action beyond noting the source is version-identical |

Copies that are not separate surfaces: `bestbook_query.py` also sits
in `bestbook-witness-rs/reference/`, `.witness-r2/{old,new}/` and the
ops55 cloud batch build tree, and `contest/bestbook.py` sits in
dozens of worktrees. They move when their live originals move (the
reference copies should be refreshed at the stream cutover so the
witness's reference stays honest); none of them speaks to BestBook on
its own. One non-surface: `scan-work/clones/TransferSportal/dk.py` is
a third-party clone that mentions the host; it is not our code and
not in scope.

## What downstream depends on, and the translation decision

The stream is the only surface whose format change propagates. The
witnesses read the banked raw stream, and both are built on the v1
price shape:

- The Rust witness's price model holds exactly the 10 v1 fields
  (american, book, book_ts, decimal, fee, line, prob, side, since,
  size), and its update path reads `prices` as an array of objects
  each carrying `line`. A raw v2 update (prices as an object, no
  `line`, no `decimal`) does not fit that reader.
- The Python witness and `bestbook_query.py`'s tape state use the
  same shape, and the witness's change detection keys on the tuple
  (american, decimal, prob, fee). The normalized tape emits american
  and decimal for every price, exchange prices included.

So the stream cutover has two honest shapes, and the choice between
them is the decision this report puts to Luc:

**Option A, translate at the recorder (recommended).** The v2
recorder rewrites each v2 message into the exact v1 shape before
banking: update `prices` object becomes an array with `line`
injected from the key; `decimal` is computed as `1 / prob`;
`american` for exchange prices is derived from `prob` by the
standard conversion; missing fields are written back as explicit
nulls. The banked segment series then continues unbroken (same
directory, same naming, the INV-01 high-water mark untouched), the
witness, the tape and every desk see the format they already read,
and the only new code is one translation layer in the recorder,
testable against the shadow bank: translate the 34.8 shadow minutes
and diff the result against what v1 banked in the same window. Two
honest costs: the translation re-adds bytes v2 saved (the banked
stream stays v1-sized; the saving lands on the vendor wire and the
recorder's socket, not on disk), and stamp-only exchange refreshes
are gone for good, so a price's `book_ts` can sit older while the
price still stands. That second cost is real for the staleness work:
the heartbeat's `books` map is the vendor's replacement signal, and
the translation should bank it (the v1-shaped heartbeat can carry
`books` as an extra field; both witnesses ignore unknown fields).

**Option B, teach the consumers v2.** The recorder banks raw v2, a
new segment series starts, and the Rust witness (plus the Python
reference paths) learns the v2 shapes: prices object, decimal as
`1 / prob` at emission, american derived or nulled for exchanges.
This is the cleaner end state and the only one that banks the
smaller format, but it reopens the witness weeks after its own
cutover, changes the normalized tape's provenance mid-stream, and
makes the fallback a format conversion instead of a URL change. It
is a project, not a flip.

## Cutover plan (prepared, not performed)

Recommended order, least downstream risk first. Each step is
independent, reversible, and Luc's call.

1. **Census method (surface 6).** Next census calls `/v2/leagues`
   and `/v2/books`. No code, no risk. Do it whenever the next census
   runs.
2. **Mapping build and bbq CLI (surfaces 2 and 3).** One edit in
   `bestbook_query.py`: the two `/v1` path templates become `/v2`.
   Verification: run `bbq build-mapping` once by hand and diff the
   resulting mapping against the current v1-built mapping (events,
   lines and Kalshi tickers should match line for line; any diff is
   investigated before the supervisor's hourly build picks it up).
   Fallback: revert the two strings; the mapping file itself is
   rebuilt hourly and the previous file stays on disk.
3. **First-check tool (surface 5).** Path change the next time it is
   run. No standing effect.
4. **Contest pricing (surface 4).** First the contained fix: in
   `contest/bestbook.py`, where a price lacks `american`, derive it
   from `prob` before the `american is not None` filter, with a test
   fed a captured v2 CFB lines payload (the probe's event is a
   fixture). Then the two path strings move to `/v2`. Verification:
   price one bowl slate on v2 and diff the contest's composed prices
   against the v1-priced slate; exchange-influenced medians should
   move only where a price genuinely moved. Ships with a normal
   contest deploy, which stays Luc's go.
5. **Stream recorder (surface 1), Option A.** Mechanics: build
   `bestbook_recorder.py`'s successor with the v2 URL and the
   translation layer, proven first against the shadow bank (offline
   replay: translate the shadow's 4,098 updates and compare the
   reconstructed board against the v1 board over the same window).
   The swap itself is a supervisor restart: stop `run_bestbook.sh`,
   start the v2 supervisor; the new recorder connects, takes fresh
   snapshots, and appends to the same `bestbook_stream.jsonl`, so the
   segment series and the witness's position continue with no
   directory change and no witness restart. Expect one snapshot bulk
   (about 360 MB) at the swap. Socket budget: the swap never holds
   two production sockets at once if done as a stop-then-start; a
   parallel-run variant (v2 recorder banking to the shadow directory
   while v1 still banks production, then a pointer flip) is possible
   within the 3-socket limit but buys little, because the witness
   follows files, not sockets.
   First-hour verification: feed-health log shows the five snapshots
   done and `live: true`; the witness's lag holds or improves against
   its pre-swap trend; the normalized tape's per-book row counts for
   the first full hour match the prior day's same hour within normal
   variance, with circa and propbuilder rows appearing for the first
   time; the drift guard does not trip on witness coverage.
   Fallback: stop the v2 supervisor, restart `run_bestbook.sh`
   exactly as it is today. The v1 recorder reconnects, snapshots, and
   appends to the same series; the only scar is a gap of the swap's
   minutes plus one v1 snapshot bulk. Fallback stays this cheap for
   as long as BestBook serves v1, which today has no published end.

## Risks and open items

- No v1 shutdown date exists, so none of this is deadline-driven;
  the risk of waiting is that v1 is the "older format" and new books
  (Circa, PropBuilder today) land on v2 only.
- Exchange staleness semantics change under v2 no matter which
  option is chosen: stamp-only refreshes stop arriving. Any consumer
  reading a price's `book_ts` age as "the exchange is still quoting
  this" should move to the heartbeat `books` map. The Dec 22
  freshness work already established that most books' tape ages
  resolve to emission time; the exchange books are the ones with
  real `book_ts`, and they are exactly the ones affected.
- The v2 shadow ran 34.8 minutes on a live evening. It did not cover
  an overnight quiet stretch (where the every-15-seconds heartbeat
  matters most) or a Sunday NFL window. A longer shadow is cheap to
  run before the stream cutover if Luc wants the quiet-hours
  evidence; the REST surfaces need nothing more.
- Socket discipline: the account allows 3 sockets across both
  versions. Production uses 1. Any future shadow or parallel run must
  count against that pool, and the connect rate limit (6 at once,
  then 1 per 3 minutes) punishes restart loops on either version.
- The v2 socket's `seq` is not the shared board counter (observed
  range ~43.7k, non-advancing, vs v1's monotonic ~204k-208k in the
  same window; REST `seq` is shared). Any future health check that
  treats socket `seq` growth as a liveness signal must be re-based
  on heartbeat arrival and `live` before the stream cutover.

## Files

- This report: `~/workspace/beezy/BESTBOOK-V2-UPGRADE-2026-12-27.md`
- Stream shadow bank, recorder, supervisor, comparison script and
  results: `~/workspace/beezy/bestbook-v2-shadow/`
  (`bestbook_recorder_v2.py`, `run_bestbook_v2_shadow.sh`,
  `compare_v2_shadow.py`, `comparison.json`, `rest_probe.py`,
  `rest_probe.json`, banked segments `bestbook_stream_seg000-009`
  and the live tail)
- Production recorder (untouched):
  `~/workspace/beezy/bestbook-eval/bestbook_recorder.py`
