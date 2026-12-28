# FEED-SOURCES.md — Live and archive data sources: what is verified, what is closed

Canonical reference. Check this file before probing any feed or reporting a source as
untested. Every claim carries its evidence and date. If a probe contradicts an entry
here, the entry's underlying memo wins until a new measurement is banked and this file
is updated in the same turn.

Last updated: Dec 28, 2026 (OPS-235 lane 2: the Rust witness is dual-shape in production and the v2 stream recorder is built and shadow-proven; the stream recorder flip itself is prepared but unexecuted, pending the witness catch-up; REST surfaces and the contest already on v2; see the BestBook entry in the price-source hierarchy. Previous update Dec 27, 2026: BestBook API v2 researched and shadowed: format changes, no v1 deprecation date published, production still on v1 on every surface; see the BestBook entry in the price-source hierarchy. Previous update Dec 24, 2026: OddsBlaze tested: key recognized but carries no plan, data path unmeasured; see the OddsBlaze section. Previous update Dec 23, 2026: BestBook coverage census: leagues unchanged at five, 27 books flowing, CFB full prop menu now flowing, tape volume ~4.2x vs Dec 6–8; see the BestBook entry in the price-source hierarchy. Previous update Dec 11, 2026: SGP menu sources section added, BNK-27: FanDuel catalogue verified as the SGP menu source from this VM, DraftKings league API re-verified Akamai 403; previous update Dec 7, 2026: price-source hierarchy section added, OPS-106; BettingPros library entry added under Archive / box-score sources, OPS-104; open question 3 added: Fox/CBS CBB coverage unmeasured, MAK-07 step a).

## Live play-by-play / score feeds (measured Dec 1, 2026)

Evidence: `~/workspace/research_notes/pbp-candidates-shootout-2026-12-01/report.md`
(final memo, supersedes interim reads) and `~/workspace/beezy/feed-shootout-2026-11-30/MEMO.md`.
Measured as absolute lag from play occurrence, NBA scoring plays, ESPN itself at 38.7s median.

| Source | Status | Measured latency | Notes |
|---|---|---|---|
| Fox Sports (Bifrost API) | PRIMARY live feed, adopted Dec 1 | 12.5s median; ahead of ESPN on 99% | Free with the site's public key; ~99-100% HTTP 200 at 4s polling; live cache max-age=5. Free-throw plays are slow even on Fox (43-69s); tail behavior unsettled. Working route: `api.foxsports.com/bifrost/v1/{sport}/event/{event_id}/data` with the public key; reference poller at `~/workspace/research_notes/pbp-candidates-shootout-2026-12-01/scripts/poller2_fox.py`. |
| CBS (PBP + scoreboard) | Verified second source | 12.0s median; ahead of ESPN on 99% | Keyless. |
| ESPN scoreboard | Verified (score state only) | 16.0s median | No play detail; beats ESPN's own PBP document. |
| ESPN summary (PBP document) | Confirming second ping under the two-ping gate | 38.7s median (44.0s in the Nov 30 run) | The witness, not the trigger. See TWO-PING-GATE.md (game-clock-anchored form, RUL-20261202). |
| theScore box score | Verified, usable as a witness | 25.6s median; ahead of ESPN on 74% | Fetches failed 51-64% from this egress, which inflates its numbers. |
| theScore play-by-play | BANNED (too slow) | 92.1s median; ahead on 23% | Do not use. |
| NCAA.com (henrygd/ncaa-api) | CLOSED for CBB | ~10s behind ESPN (43.7s vs 32.9s) | ESPN-class-minus; measured on 4 games. |
| NHL api-web | Weak | Batching at origin; ESPN beat it to the post-goal state on 8 of 10 goals (Nov 30) | Cache floor max-age=19s confirmed; payload arrives in batches. NHL evidence overall is thin (n=4 goals in the Dec 1 run: Fox 36.0s, CBS 33.1s, api-web 216.6s). |

Not measured on Dec 1, with reasons (do not report these as "blocked" or "slow"):
Yahoo (keyless endpoints decommissioned, 404 all night); FanDuel (no keyless event-ID
discovery); Kambi/BetRivers (429 from this egress); Apple Sports (endpoint carries
metadata only, no score fields); Real Sports (JS shell; websocket gateway rejected the
polling handshake; plausibly fast, no pollable surface).

## League feeds (NBA.com): unreachable from our egress, closed

- cdn.nba.com liveData: 290 attempts / 0 successes on Nov 30 (egress timeouts); the
  standing league poller has drawn Akamai 403s from this egress since Nov 29. Matches
  the Oct 14, 2026 probe documented in `mlb-betting-main/nba/data/espn_players.py` and
  the Nov 15, 2026 evaluation (recommendation against, at Luc's ask).
- Home-PC route: endurance test FAILED Dec 1 (2,349 requests, 25.67% HTTP 200/304,
  74% 403). The home connection is bot-scored, not clean. Route closed as tested; do
  not retry per the runbook.
- swar/nba_api's live module reads the same cdn.nba.com feed; it is a fallback client
  for a residential context only, not a new route.

## ESPN access (archive capture and witness): monitored

- ESPN is the source for the nightly play-by-play bank (BNK-25), trunk top-up
  validation, canary slate identity, and fantasy pulls.
- Declared-UA rule: any User-Agent containing "@" gets a 403 from ESPN. Use
  `bayesratings-models/0.1 Beezy Research` (see AGENTS.md).
- Probe: cron `espn-access-probe` runs every 6 hours from this VM (added Dec 2, 2026):
  yesterday's scoreboard must return 200 with valid JSON and at least 1 event; the
  Dec 1, 2026 summary event 401910068 must return 200 with more than 400 plays.
  Silent on success; one recheck, then a plain-language alert naming the dependents.
- Verified working from this VM on Dec 2, 2026 (scoreboard 200 with 11 events;
  summary 200 with 473 plays). A Twitter report the same day said ESPN tightened
  security against some VPS scraping; our egress was unaffected as of that check.
- ESPN reachability from inside Cloud Run (Google egress): PROVEN Dec 2, 2026 by
  OPS-41 (PR #397). The BNK-25 capture now runs as Cloud Run Job `nba-pbp-capture`
  (us-central1) on a Cloud Scheduler daily 04:30 America/Chicago fire, writing to
  `gs://concrete-crow-445205-m4-mlb-data/NBA/pbp/espn/2026-27/` (raw/<YYYYMMDD>/
  <event_id>.json, games.jsonl, plays.jsonl, capture_log.jsonl). Five manual
  executions all succeeded with real payloads (Dec 1 slate: 8 games, 3,874 plays;
  Dec 2 slate closed 11/11 games, 5,418 plays, failures none). If ESPN blocks
  datacenter IPs later, the job fails loudly (blocked fetches land in the failures
  list, execution exits 1). The local nightly capture cron was retired Dec 3, 2026
  after this proof; the local bank (311 games through Dec 1) stays as the
  historical copy.

## Archive / box-score sources

- llimllib/nba_data (GitHub, verified Nov 23, 2026): DuckDB catalog at
  basketball-data.billmill.org; player_box (ESPN per-player per-game, 2019-2027),
  player_game_logs (stats.nba.com, 1997-2027), rosters, schedule, injuries. One URL,
  parquet per season, no scraping. Production/value data only, no prices.
- Banked in-house archives are listed in the BNK registry rows in WORKSTREAMS.md
  (BNK-13/17/24 BettingPros library, BNK-18 MoneyPuck, BNK-25 ESPN PBP, and the rest).
- BettingPros odds library (`bettingpros-library-v1`, BNK-13): VERIFIED Dec 7, 2026
  (OPS-104 full census: every file listed, every parquet footer recounted, three era
  samples loaded per series). 348 series (152 CORE, 31 FIX, 165 EXCLUDED),
  39,557,530 rows in 177,591 daily files across 8 sports. Capture is LIVE: the
  BNK-13 daily banker (Cloud Run `bp-library-daily` 07:00 CT + futures-weekly Mon
  07:30 CT) writes in-season series through yesterday (Dec 6 at census; Dec 7 files
  landing), WNBA season-complete at Oct 31, 2026, futures as weekly Monday
  snapshots only (no futures history exists). **Coverage authority:
  `~/workspace/beezy/BETTINGPROS-LIBRARY-CATALOG-2026-12-07.md`** — read it before
  probing BettingPros or concluding any BettingPros market is missing: on Dec 7,
  2026 two checks wrongly reported NBA first-basket odds absent while the series
  sat in the library as CORE market 142 (OPS-101). Standing traps: never join on
  `team`; winner markets (first basket, most-points, first/last TD) carry the
  candidate in `side` with `player_id` constant per event; NHL has NO first-scorer
  series and NBA has NO player-first-team-basket series (verified negatives).

## Price-source hierarchy (adopted Dec 7, 2026, OPS-106)

Owner direction, Dec 7, 2026: **BestBook primary, ParlayAPI second filling the gaps BestBook
does not carry, BettingPros third as the historical layer.** Per-market carriage, tier
assignments, and capture state are in the coverage authority:
`~/workspace/beezy/SOURCE-COVERAGE-MATRIX-2026-12-07.md` — read it before concluding any
market lacks a live source.

- BestBook (paid, $22/mo): the primary live price layer wherever the tape carries the market
  (the mainstream NBA/NHL/NFL prop families and game lines; permanent recorder, raw stream
  plus normalized tape). The live desk's witness is BestBook-only.
  - Measured Dec 22, 2026 (PROPHETX-BESTBOOK-COVERAGE-2026-12-22.md, Dec 21 slate):
    in the normalized tape, only kalshi, novig, polymarket and px carry a real book
    timestamp (`quote_ts_src = book_ts`); for the other 22 books `quote_ts` is
    'since'-derived and frozen per line, so book ages on this tape resolve to emission
    time (the tape is change-only; age = time since last price change). Median
    older-side age on NBA/NHL game-line candidate markets in the evening pregame
    window was ~80 min — the "~1.5s" BestBook figure is stream latency for changes,
    not a per-book quote refresh rate. The same measurement found a normalized-tape
    stall on Dec 21: candidate-line emissions nearly stop after ~21:10 UTC and a
    ~2.27M-row flush lands in the Dec 22 00:00 UTC hour stamped at arrival time
    (the OPS-219 witness lag, visible in the data). Any freshness measurement over
    that window must use the raw stream segments, not the normalized tape.
    - Corrected Dec 22, 2026 (PROPHETX-RAWSTREAM-CHECK-2026-12-22.md): the
      Dec 21 measurement above was scored on a grid mislabeled +4h (its
      "Dec 21 20:00Z" constant is Dec 22 00:00Z), so its freshness figures
      and the "~21:10 UTC stall" do not describe the pregame window: on
      true timestamps the Dec 21 tape flows continuously all evening with
      a burst at the 00:10-01:10 UTC tip hour, and the zeros begin at the
      extraction's own 01:11 UTC end. The raw-stream re-measurement on the
      Dec 22 slate's true pregame grid (20:00-23:58 UTC) confirms the
      underlying point with clean numbers: best-construction supply 6.8%
      (arrival-of-change basis) / 4.5% (the feed's own `since` stamps) vs
      a 60-70% bar, median older-side quote age ~95 min / ~2.9h by basis,
      ~90% of quotes older than 1200s. The staleness is in the feed, not
      the bank: the normalized tape on the same slate/grid reads fresher
      (16.7% best construction) and still fails.
  - Coverage census Dec 23, 2026 (BESTBOOK-COVERAGE-CENSUS-2026-12-23.md),
    run at Luc's report that BestBook had added many sports and markets.
    Verified against the live API catalog and the tape, the expansion is
    depth, not breadth. **Leagues: still exactly five** — GET
    api.bestbook.app/v1/leagues returns cbb, cfb, nba, nfl, nhl, unchanged
    since Nov 30, 2026, and only those five flow in the raw stream and the
    normalized tape; no new sport reaches this feed (still no MLB).
    **Books: 27 flowing** (22 sportsbooks + kalshi, polymarket, novig,
    novigp, px), the identical set to a Dec 6–8, 2026 tape census;
    GET /v1/books lists 30 ids, but circa, b365 and propbuilder produced
    zero rows in either window — catalog-listed, not flowing, do not treat
    as carried (the API marketing page also names an "fdp" the books list
    does not carry). **Market types: 46, the identical vocabulary** in
    both windows. What grew: tape volume ~4.2x (97 rolls per 48h Dec 6–8
    vs 407 Dec 21–23; sampled rows 14.55M vs 61.0M) and the **CFB board,
    which now carries the full football prop menu** — 13 → 23 market
    types, 31 → 108 market|period pairs: the volume props (rec_yds,
    rush_yds, pass_yds, receptions, pass/rush TDs) with quarter, half and
    drive (d1–d13) splits, plus longest_reception, pass/rush attempts and
    completions, rush_rec_yds, extra points, field goals and kicking
    points, all at material volume in the Dec 21–23 window (the Dec 6–8
    window was pre-bowl with the CFB board days old, so the split between
    "BestBook added" and "bowl-season books post fuller boards" is not
    separable from the tape). NBA/NHL/NFL/CBB market and period sets are
    unchanged; NFL's missing deep-drive pairs (d10–d15) in the current
    window are a no-Sunday-slate artifact, not a removal. The same census
    corrects the Dec 7 matrix (SOURCE-COVERAGE-MATRIX-2026-12-07.md),
    which understated this tape in its own window: CBB player props
    (points/rebounds/assists/threes and combos) and the NFL
    defense/kicking/longest family (tackles_assists, sacks,
    def_interceptions, extra_points, kicking_points, field_goals,
    longest_reception) were already flowing Dec 6–8, though the matrix
    showed BestBook as not carrying several of them.
  - API v2 (researched and shadowed Dec 27, 2026;
    BESTBOOK-V2-UPGRADE-2026-12-27.md): BestBook now documents a v2
    format alongside v1. Stream: wss://api.bestbook.app/v2/stream;
    REST base https://api.bestbook.app/v2. Same key, auth,
    subscriptions, snapshots and limits (3 sockets counted across both
    versions); **no v1 deprecation or shutdown date is published** —
    the vendor's v1 page says v1 is "still served and unchanged."
    What changes: update `prices` is an object keyed by line id;
    prices lose `line` and `decimal` (decimal = 1/prob); `american`
    is sportsbooks-only (exchanges price by prob); empty fields are
    omitted instead of null; prices whose only change is book_ts/since
    are no longer resent; moneyline moves send just the price;
    heartbeat fires every 15 s carrying each exchange's newest
    book_ts (the v2 way to judge exchange freshness, replacing
    per-price stamp watching); Circa Sports and PropBuilder flow on
    v2 sockets (v1 socket requests for them are refused; both were
    already present on REST in both versions). Shadow evidence,
    Dec 27, 2026, 23:03–23:38Z, v2 recorder beside production v1:
    same flow (genuine value changes 14.78M v1 vs 15.00M v2),
    61% fewer update bytes (206.7 vs 80.7 MB/min), stamp-only resends
    35.2% of v1's classified price traffic vs 1.9% on v2; snapshot
    boards 109,951 lines / 26 books (v1) vs 112,153 / 28 (v2), the
    extra two being circa (940 prices) and propbuilder (11,615).
    REST probed pairwise the same night: /leagues and /books payloads
    identical across versions; /events id sets identical; /lines line
    sets identical with prob agreement 98.2% (NBA in play) and 99.9%
    (CFB) on calls seconds apart. Note the v2 socket `seq` is not the
    shared board counter (REST `seq` is shared). Production remains
    on v1 on every surface as of Dec 27, 2026; cutovers are prepared
    per surface in the upgrade report and are Luc's call each.
    Surfaces on v1 today: stream recorder
    (bestbook-eval/bestbook_recorder.py), mapping build + bbq CLI
    (bestbook-eval/bestbook_query.py: /v1/events, /v1/events/{id}/lines),
    contest pricing (contest/bestbook.py: same two endpoints; under v2
    its `american is not None` filter would silently drop exchange
    prices, 1,760 of 7,243 on the probed CFB event, until it derives
    american from prob), analyze_first_check.py (same lines endpoint),
    and the census method (/v1/leagues, /v1/books).
  - API v2 cutover, REST surfaces and contest (OPS-235, Dec 27, 2026,
    Luc's Option B decision; BESTBOOK-V2-REST-CONTEST-CUTOVER-2026-12-27.md):
    the mapping build and bbq CLI (bestbook_query.py) now call /v2;
    a hand-run v2 build was diffed against the prior v1-built mapping
    before the supervisor's build picked the change up (every
    difference traced to board churn or Kalshi harvest growth; the
    one vanished event, CHA-MIA, was confirmed gone from BOTH
    versions' boards by same-time calls; INV-03 gate pass). The
    contest price pass is on /v2 as of PR #512 (merged to main,
    Vercel success on both projects): contest/bestbook.py derives
    `american` from `prob` where v2 omits it, proven on a captured
    v2 CFB board whose composed quotes match the v1 board's quotes
    exactly. analyze_first_check.py's path moved to /v2 (next run
    uses it), and the census method calls /v2/leagues and /v2/books
    from the next census (payloads proven identical). The stream
    recorder and both witnesses remain on v1 pending the sibling
    lane's native-v2 consumer work. v1 stays served, so each of
    these flips back by reverting its path strings.
  - API v2, stream and witnesses (OPS-235 lane 2, Dec 27-28, 2026;
    BESTBOOK-V2-STREAM-CUTOVER-2026-12-27.md): the Rust witness is
    DUAL-SHAPE in production: it follows the v1 series and the v2
    series natively, in order (v1 segments, v1 tail
    bestbook_stream.jsonl, v2 segments, v2 tail
    bestbook_stream2.jsonl), deriving decimal = 1/prob and
    exchange american from prob where v2 omits them (measured on
    812,945 live exchange prices: derived american exact 99.35%,
    off by exactly 1 on 0.65%). The production v2 recorder
    (bestbook-eval/bestbook_recorder_v2.py + run_bestbook_v2.sh,
    supervisor mirroring the v1 one) banks the v2 series
    (bestbook_stream2_segNNNNNN.jsonl) with its OWN INV-01
    high-water mark (integrity-layer/state/recorder_seg_hwm_v2
    .json), its own health log (bestbook_feed_health_v2.log) and
    state file; it ran a clean 20-minute live shadow on Dec 28
    (live=true, heartbeat books map complete). Parity is proven
    two ways (replay of the Dec 27 shadow window and the live
    shadow): every board difference reconciles to the v2-only
    books (Circa, PropBuilder), the measured derivation deltas,
    or end-time gaps between the two boards, with traced keys
    showing the two feeds carrying the same updates and removals
    within ~100 ms. The OPS-62 coverage guard (INV-11) is
    series-aware (v2 positions measure against the v2 tail and
    the v2 health log; the raw-age check reads the fresher tail).
    THE STREAM ITSELF IS STILL ON V1: the recorder flip is
    prepared but unexecuted, waiting for the production witness
    to close its catch-up (about 150 segments behind at Dec 28,
    08:20Z); the flip procedure and the fallback
    (bestbook-witness-rs/live/fallback_to_v1_recorder.sh) are in
    the lane report. The Python witness is stood down as a
    witness fallback under Option B (it cannot parse v2 update
    prices); the fallback pair is the v1 recorder restart plus
    the dual-shape Rust witness. Under v2, stamp-only refreshes
    stop, so a standing price's book_ts ages: the witness banks
    the heartbeat books map into its state.json and the sidecar
    live/bestbook_books_freshness.json, which is the v2-correct
    per-exchange freshness source.
- ParlayAPI (100k credits/mo pool): the assigned live source ONLY where BestBook does not
  carry the market. DEC-08 micro-markets (NBA first basket, first team basket, NFL first TD;
  FirstScorer banking) and the OPS-106 gap capture (NBA player_minutes; NHL player_hits,
  player_penalty_minutes; NFL player_last_td, player_rush_tds, player_reception_tds;
  GapCapture banking, PR #420, provisioning follows merge) are its live assignments. Its
  copies of BestBook-primary markets (props accumulator core sets) are filler, not the price
  layer of record. Verified Dec 7, 2026: pool header 83,946 credits remaining; December
  ledger spend 15,757 through Dec 7.
- BettingPros (banked library, BNK-13): the historical layer everywhere it has the series
  (see the Archive entry below), and the ONLY source, historical-only, for NBA most-points,
  NBA team-to-score-first and race markets, NHL three-way score, and NFL leader markets —
  no live carrier exists for those (verified Dec 7, 2026).

## OddsBlaze (tested Dec 24, 2026: key recognized, no plan; data path unmeasured)

Evidence: `~/workspace/beezy/ODDSBLAZE-LATENCY-TEST-2026-12-24.md`. Luc supplied
a free OddsBlaze key in chat on Dec 24, 2026 for a latency test (he holds the
key and will roll it; it is stored nowhere in the workspace). The key is
genuine but carries no plan: the Odds API (odds.oddsblaze.com), the
last-polled and health status endpoints, and the Rewind historical endpoint
all answer "Invalid plan" for it, while a bogus-key control answers "Invalid
key" instead — a provisioning state, not a dead key. The SSE push feed
(stream.oddsblaze.com) and the Blaze Data marketplace route reject it as an
invalid key outright. So neither latency nor freshness of actual odds data
could be measured; the only timings taken are the error responses themselves
(roughly 80–290 ms total through this VM's egress proxy on 23–32 byte bodies),
which are not data latency and must not be cited as such. No 429 was seen.
Documented shape (docs.oddsblaze.com, read the same day): REST odds endpoint
keyed one book x one league per call with market/price/live/main filters;
every odd carries its own `updated` timestamp and events/players carry
cross-venue ID mappings (Kalshi, ESPN, league ids); books listed include
Circa, Kalshi, Polymarket, Novig and the mainstream US books; markets include
game lines, player props by stat type, alternates, futures and an SGP pricing
endpoint; an SSE push feed streams updates (plan-gated above the free tier).
Re-test when a key with an Odds API plan exists: 30 timed requests per league
endpoint plus a repeated-poll freshness series and one read of the
polled-status endpoint, per the memo's re-test section.

## SGP menu sources (measured Dec 11, 2026, BNK-27)

- **FanDuel public catalogue — VERIFIED as the SGP menu source from this VM.**
  `GET https://sbapi.il.sportsbook.fanduel.com/api/content-managed-page?customPageId=nfl`
  with the declared Beezy Research UA and FanDuel's public frontend `_ak` key
  (published in FD's own site JS) returns HTTP 200 logged out. Every market
  carries an `sgmMarket` flag (FanDuel's Same Game Multi eligibility): the
  SGP menu as the book publishes it, with full runner prices. First banked
  capture Dec 11, 2026, 23:38 CT: 674 SGP-menu rows over 14 NFL games,
  Anytime Touchdown Scorer SGP-flagged for all 14 (400 player legs). Bank:
  `~/workspace/beezy/sgp-menu-bank/` (BNK-27); banker:
  `capture_sgp_menu.py` (one GET per capture).
- **FanDuel implyBets / DraftKings calculateBets (combined SGP prices):
  still blocked from this VM** (OPS-129, Dec 8, 2026: CloudFront 403 /
  Akamai 403 at the edge). Not re-attempted Dec 11; no retry around either.
- **DraftKings league API: re-verified BLOCKED from this VM Dec 11, 2026.**
  `sportsbook-nash.draftkings.com/api/sportscontent/dkusil/v1/leagues/42644`
  returned Akamai 403 under both a plain declared-UA GET and the curl_cffi
  Chrome recipe. The OPS-157/OPS-181 DK sweeps ran on the owner's desktop
  (CDP route); that remains the only DK SGP route, and it is owner-run.

## Open questions (genuinely untested, as of Dec 2, 2026)

1. Fox box-score endpoint as a clean archive of final player lines for settlement
   grading and backfill. Yesterday's shootout measured Fox's live score/PBP surface
   only; this archive use was never tested. (A Dec 2 probe of the public scores-page
   segment endpoint with a wrongly extracted key returned 401; that is a probe error,
   not evidence about Fox, whose working route is the Bifrost API above.)
2. (Resolved Dec 2, 2026) ESPN reachability from Cloud Run egress: proven by OPS-41,
   see the ESPN section above.
3. (Added Dec 7, 2026) Whether Fox Bifrost or CBS carries CBB events at
   NBA-comparable speed is UNMEASURED. The Dec 1 shootout measured NBA (and
   thin NHL) only; for CBB the only measured PBP source is NCAA.com, closed
   above at ~10 s behind ESPN. The ESPN CBB scoreboard carries score/clock/
   period state and is the state source for the MAK-07 capture (banking from
   Dec 7, 2026), but its CBB state latency is also unmeasured. MAK-07 step a
   is the one-night shootout-method measurement that settles both; update
   this file with the result the same night it runs.
4. (Added Dec 8, 2026, OPS-121) Fox Bifrost for NCAAF: probed Dec 8, 2026 from
   this VM with the working public key. The NBA event route answered a clean
   structured 404 for a bogus event id (key and route alive), while every
   college-football route tried (scoreboard, events, event/{id}/data, with and
   without a date param) returned 503 from Fox's edge. No Fox NCAAF payload is
   banked anywhere in the stack, and no Bifrost event-id discovery or
   Fox-to-ESPN id mapping exists. Verdict for now: Bifrost is not consumable
   for NCAAF; the contest's live state stays on ESPN. The same probe verified
   the ESPN college-football scoreboard carries STRUCTURED state on every
   event: status.period (int), status.displayClock, status.clock (seconds
   remaining in the period), and, on live downs, situation {down, distance,
   yardLine, possession, downDistanceText} — enough for a clock-driven
   betting close and the full live-row state line. NCAAF state latency on
   ESPN remains unmeasured (the Dec 1 numbers are NBA).

## Two-ping gate (context)

Live in-play firing requires Fox (first sighting) plus ESPN (confirmation), under the
game-clock-anchored freeze rules in TWO-PING-GATE.md as amended by RUL-20261202.
Gate A arithmetic still needs re-running against Fox/CBS timestamps before any MAK-05
reopening question is live; not decided.
