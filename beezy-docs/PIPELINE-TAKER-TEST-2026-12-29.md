# Pipeline Taker Test — Dec 29, 2026: NOT EXECUTED (shard gate)

**Classification:** PIPELINE TEST, segregated from the S2 arm's accounting, caps, and Jan 20 read. This is not an S2 trade and carries no S2 registry row.

**Luc's approval:** Dec 29, 2026, 9:29 PM CT, verbatim: "Yes, run the $5 taker test on tonight's Lakers game."

**Outcome: NO ORDER WAS PLACED.** The brief's funding gate failed: every market on tonight's Lakers game sits on Kalshi exchange shard 3, and shard 3 holds $0.00, below the brief's $10 minimum for the chosen market's shard. Funding shard 3 is a funds movement outside this brief, and the parallel S2 lane owns shard movements; this lane did not touch any balance.

## The game

Houston Rockets at Los Angeles Lakers, Dec 29, 2026 (event KXNBAGAME-26DEC29HOULAL; tip about 9:30 PM CT). Decision reads taken 2026-12-30T03:33Z, just after tip, markets live in-play.

## In-band candidates found (band +170 to +240, about 29c to 37c)

All prices are the best displayed YES ask at decision time, with displayed size at that level:

| Market | Title | YES ask | Implied American | Size at ask (contracts) | Shard |
|---|---|---|---|---|---|
| KXNBATOTAL-26DEC29HOULAL-234 | Full Game: Over 233.5 points scored | 33c | +203 | 2,037.96 | 3 |
| KXNBATOTAL-26DEC29HOULAL-232 | Full Game: Over 231.5 points scored | 37c | +170 | 2,092.40 | 3 |
| KXNBATOTAL-26DEC29HOULAL-236 | Full Game: Over 235.5 points scored | 29c | +245 (just above the band) | 1,604.44 | 3 |

The chosen market would have been KXNBATOTAL-26DEC29HOULAL-234 at 33c (+203): 15 contracts for $4.95 before fees, deep displayed liquidity, settles at tonight's game end. Nearest out-of-band reference: Lakers moneyline KXNBAGAME-26DEC29HOULAL-LAL at 47c (+113).

Series swept for this game, every one on shard 3: KXNBAGAME, KXNBASPREAD, KXNBATOTAL, KXNBATEAMTOTAL, KXNBA1H (game/spread/total), KXNBAPTS, KXNBAREB, KXNBAAST, KXNBASTL, KXNBABLK, KXNBAPRA. There is no market on this game on any funded shard.

## Balances by shard (production credentials, signed read, decision time)

| Shard | Cash |
|---|---|
| 0 | $105.4699 |
| 1 | $300.0000 |
| 2 | $0.0000 |
| 3 | $0.0000 |

Total cash $405.4699; portfolio value $99.2706. Note for the record: the parallel lane's $300 shard 0 to shard 1 transfer has landed (shard 0 fell from $405.47 to $105.47, shard 1 rose from $0 to $300.00). This lane made no transfer and placed no order.

## What did not run

Order placement, fill, position, fee, and settlement stages were never reached, so the post-send chain remains unexercised by this test. No order id exists. Settlement: NOT APPLICABLE (no position).

## What unblocks it

A balance of at least $10 on shard 3 (a $300-class transfer is unnecessary; $25 would cover the $5 test plus fees with headroom), after which this exact test can run as briefed on any night's game, since shard 3 appears to be where Kalshi lists its standard sports game markets (tonight's other NBA games' markets should be confirmed, but every HOULAL market checked sits there). That funding decision belongs to Luc / the S2 lane, not to this brief.

---

# Second run — Dec 29, 2026, ~9:42 PM CT: shard 3 FUNDED; test stopped by a venue 429 before any order

**Classification:** PIPELINE TEST, segregated from the S2 arm's accounting, caps, and Jan 20 read. Not an S2 trade; no S2 registry row.

**Luc's approval:** Dec 29, 2026, 9:37 PM CT, verbatim: "Move $25 to shard 3 and run the test."

## Step 1 — the transfer: DONE and verified

Route: the same proven route as the evening's shard-1 move, the estate client's
`transfer_between_shards` — POST `/portfolio/intra_exchange_instance_transfer`,
amount in centicents, source/destination `event_contract`. Production credentials
from GCP Secret Manager via `secrets_loader.py`, in memory only, never printed
or written. Single attempt, no retry.

- Pre-transfer balances (signed read): shard 0 $105.4699, shard 1 $300.0000,
  shard 2 $0.0000, shard 3 $0.0000. Exactly as expected; shard 1 untouched.
- Transfer: $25.00, shard 0 → shard 3. Venue response: transfer id
  `70a48402-2d4e-4f8f-b0c8-8e27eae11de1`.
- Post-transfer balances (immediate re-read): shard 0 **$80.4699**, shard 1
  $300.0000, shard 2 $0.0000, shard 3 **$25.0000**. Confirmed exactly; the
  funding gate that stopped the first attempt is now satisfied.

## Step 2 — the test: NOT EXECUTED (venue rate limit; no order placed)

Market discovery never completed: the bulk scan of open KXNBATOTAL markets
(GET /markets) returned **HTTP 429 `too_many_requests`** at ~03:43Z. Under the
estate's standing rule, a 429 is a hard stop for that provider for the task, so
no further Kalshi calls were made: the live book was never re-picked, **no
order was placed**, and there is nothing ambiguous to reconcile (no order id
exists, no fill, no position). The post-send chain remains unexercised by this
test, now for a rate-limit reason rather than a funding reason.

Facts gathered before the stop: the KXNBATOTAL series carries fee_type
`quadratic_with_maker_fees` with fee_multiplier 1, so the standard verified
taker coefficient (0.07) is the one a fill would be charged against.

## Step 3 — settlement

NOT APPLICABLE: no order, no position. Nothing is pending; there are no
identifiers to follow up. The $25 now sits on shard 3, so the next attempt at
this test starts at Step 2 (live-book pick and a single IOC taker order) with
the funding gate already passed, on this game if its markets are still open or
on any later night's game, since shard 3 is where Kalshi lists its standard
sports game markets.

---

# Third run — Dec 29, 2026, ~10:00 PM CT: the one authorized retry; stopped by a second venue 429 before any pick or order

**Classification:** PIPELINE TEST, segregated from the S2 arm's accounting, caps, and Jan 20 read. Not an S2 trade; no S2 registry row.

**Luc's approval:** Dec 29, 2026, 9:46 PM CT, verbatim: "Retry the test once tonight." Exactly one retry was authorized; this was it, and there is no second retry tonight.

## Discipline applied

- Shard 3 already funded ($25.00, verified in run 2); no transfer in this run.
- Request footprint kept minimal: no bulk series scan. Markets were to be read directly by event ticker (KXNBATOTAL-26DEC29HOULAL and KXNBAGAME-26DEC29HOULAL, nested markets), then one chosen market's book directly.
- The estate client's internal 429 retry/backoff was disabled for this run (single attempt per request), so any 429 would surface immediately and halt ALL further Kalshi requests for the task, per the brief.

## Outcome: NOT EXECUTED (venue rate limit again; no order placed)

- The first request, the totals event fetch (GET /events/KXNBATOTAL-26DEC29HOULAL, nested markets), succeeded.
- The second request, the game event fetch (GET /events/KXNBAGAME-26DEC29HOULAL), returned **HTTP 429 `too_many_requests`** at ~04:00Z. Per the brief's hard-stop rule, the run stopped at that instant: no further Kalshi requests of any kind were made — the live book was never read, no market was picked, and **no order was placed**. There is no order id, no fill, no position, and nothing ambiguous to reconcile.
- The in-band pick therefore never happened. (For reference only, the pregame/first-run in-band candidate was the Over 233.5 at 33c = +203; its live price at this run's execution time was never read, because the stop came first.)

## Settlement

NOT APPLICABLE: no order, no position, no identifiers to follow up. The $25.00 remains on shard 3, untouched by this run.

## State of the test after three runs

The post-send chain (order, fill, position, fee, settlement) remains unexercised. Run 1 stopped at the shard funding gate (since satisfied), runs 2 and 3 both stopped on venue 429s during market discovery, before any order. The venue's rate limiting on this account/session — not funding, not price, not liquidity — is now the binding blocker for the test. Any future attempt starts funded on shard 3 and should go straight to a single market/book read by ticker; whether and when to make that attempt is a fresh decision, not carried authorization.
