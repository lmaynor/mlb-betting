# Cross-venue canvass: Novig and ProphetX in-play NFL — Nov 29, 2026

Owner framing: one bankroll, one venue-agnostic live fair. This canvass checked
whether the other two venues' in-play NFL prices can be READ today, recorded
what is readable for the remaining games (NE@LAC 3:05 PM CT, WAS@ARI and
SEA@SF 3:25 PM CT, LV@CLE 7:20 PM CT), and set up tonight's cross-venue
staleness comparison. Read-only throughout; no orders, no quoting.

## Coverage verdicts

### Novig — READABLE in-play, with two caveats (depth sizes not credible; recorder stopped on a rate limit, see below)

- The public catalog API (https://api.novig.com, GET /v3/public/*, no key)
  carries in-play NFL as a first-class state: today's live events report
  status `OPEN_INGAME`, and their markets stay `OPEN` with live bids.
- What is readable per market: best bid price and quantity per outcome in the
  catalog listing (the executable ask for outcome A is 1 − best bid of
  outcome B, standard for this venue since every resting order is a bid to
  buy), plus a full bids-only book at
  `GET /v3/public/catalog/markets/{id}/book?depth=N` carrying a per-market
  sequence number. The book payload has NO venue timestamp; our fetch time is
  the only clock. A WebSocket (`GET /v3/ws`) exists in the docs and is the
  obvious lower-latency path for a future build.
- Catalog quirks that cost time and will again: the full-game moneyline type
  is `MONEY` (`MONEYLINE` returns HTTP 400); the markets endpoint IGNORES an
  `eventId` filter, so per-game sets must be built client-side from
  marketType-filtered listings (MONEY 4 markets, SPREAD 111, TOTAL 111 across
  today's four remaining games). Events paginate future weeks first.
- Fee, verified in today's live payloads (every market carries it):
  coefficient 0.06, charged `WHEN_LIVE`, maker credit 0.25. In-play taker fee
  = 0.06 · P · (1−P) per contract (≈1.50c at even money). Pregame taking is
  free; making is always free.
- Depth honesty: the published bid quantities are NOT credible as executable
  size. Moneyline touches for the four games showed single bids of 4.1M to
  29.4M contracts, and the November singles study repeatedly saw one identical
  quantity (24,590) across unrelated prop markets. Treat Novig prices as real
  and readable; treat Novig sizes as unverified until a fill test measures
  what actually executes.

### ProphetX — READABLE in-play, best-in-class timestamps, thin depth

- The MAK-04 repo client (mlb-betting-prophetx-live) in
  `production-readonly` mode (it refuses every POST except /auth/login, so no
  order is possible through it) logged in with the production key pair from
  Secret Manager (`prophetx-access-key` / `prophetx-secret-key`) and read
  everything on the first attempt.
- The live Baltimore at Houston event reported `status: "live"` with
  `live_disabled: false`; all four remaining games are present with the same
  flag. `GET /v4/mm/get_markets` returns full offer ladders per strike: every
  rung carries American price, quantity, dollar value, and the venue's own
  `updated_at` in NANOSECOND epoch. That per-rung venue timestamp is the best
  repricing-latency evidence any of the three venues exposes.
- Fee: no per-trade taker fee. The documented charge is 2% of net gains per
  market on straight trades (0% on parlays), from ProphetX's help center as
  recorded in the Nov 15 venue-facts memo; flag for re-verification before
  anything is priced on it. In-play taking cost on ProphetX is the spread
  crossed, plus that settlement skim on winnings.
- Depth honesty: real but thin. Moneyline best rungs for the four games were
  worth $100 to $7,232 at the touch (best: Chargers +166, $7,231.84 on
  20,059 contracts). Spread and total touch rungs in the live BAL@HOU book
  were often under $300. ProphetX can be the fastest witness and occasionally
  the best price; it cannot carry size.

### Kalshi (already covered; reference figures)

From the measurement poller and the verified BAL@HOU signal work: taker fee
0.07 · P · (1−P) per contract (≈1.75c at even money); touch depth on the
moneyline ran to tens of thousands of dollars (the Flowers touchdown window
sat at 75/76 with $55k–$77k resting). Kalshi is the deep venue by an order of
magnitude.

## Fee table: in-play taking, all three venues

| Venue | In-play taker fee | Notes |
|---|---|---|
| Kalshi | 0.07 · P · (1−P) per contract | ≈1.75c at 50c; maker side differs |
| Novig | 0.06 · P · (1−P) per contract, charged only while live | ≈1.50c at 50c; pregame 0; maker 0 (payload-verified today) |
| ProphetX | None per trade; 2% of net gains per market (straights) | Help-center figure via Nov 15 memo; re-verify before pricing |

## Recorder status

- **ProphetX: RUNNING.** Supervisor PID 12829 (`cross-venue/run_prophetx.sh`),
  recorder PID 12860, log `cross-venue/prophetx_recorder.log`, output
  `prophetx_books.jsonl`. Cycles measured 9–17s against a 20s target (5 paced
  calls per cycle: one events list, four market pulls). Change-triggered
  ladder rows plus per-game heartbeats and event-status transitions. Started
  2:14 PM CT, so it holds a full pregame baseline for all four games. Hard
  stop 08:00 UTC Nov 30 (supervisor enforces).
- **Novig: STOPPED at 2:14 PM CT on a rate limit, by design of the stop
  rule.** The first configuration fetched full books for ~28 near-the-money
  markets per ~6s cycle on top of the listings; Novig answered HTTP 429 on
  the book endpoint within the first cycles. A 429 is a hard stop for the
  provider in this task, so the recorder and its supervisor were terminated
  rather than retried at a lower rate. Banked before the stop:
  `novig_books.jsonl`, 461 rows over ~7 cycles (345 BBO rows, 107 full-book
  rows) covering all four games' pregame moneyline/spread/total markets.
  The listings (BBO) path never drew a 429; the November singles study polls
  the same listings at a 120s cadence without incident. A compliant relaunch
  in a later task: BBO-only at a 15–20s cadence, books for at most a handful
  of main-line markets per game on a slow rotation, or the documented
  WebSocket stream instead of polling.

## Grading plan for tonight

For each verified event in the ESPN event log (scores, turnovers) in the four
recorded games, and for the moneyline first, then the near-the-money spread
and total:

1. Per venue: the first executable-price change after the event print, and
   the lag from the event to that change. ProphetX can be graded on its own
   rung `updated_at` (venue-side), Kalshi on snapshot/book arrival times,
   Novig only where its banked rows reach (pregame baseline; in-play grading
   for Novig waits on the compliant relaunch).
2. At T_event + 2.7s (our measured submit loop): the best executable price
   per venue, net of that venue's fee from the table above, and whether it
   beat our live fair by more than fee + 1c, i.e. where a one-bankroll sniper
   would actually have fired.
3. Depth at that price, reported per venue with the honesty labels above:
   Kalshi executable as recorded; ProphetX rung value as recorded; Novig
   size marked unverified.

Expected shape of the answer, to be confirmed by the tape: Kalshi is where
size can trade; ProphetX is the fastest clean witness of the true repricing
instant; Novig's fee is the cheapest of the three per contract while live,
but its depth claim cannot be trusted until measured.
