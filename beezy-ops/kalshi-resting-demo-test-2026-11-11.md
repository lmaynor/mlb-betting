# Kalshi demo resting-order placement test (Nov 11, 2026)

Workstream D, authorized by Luc Nov 11, 2026. Question: can a member post a RESTING limit order directly on a Kalshi MVE combo ticker, with no RFQ involved? Official docs implied it and never confirmed it (see `kalshi-rfq-mechanics-2026-11-10.md` Q6); one third-party source claimed app users can only take on combos.

Environment: Kalshi DEMO exchange only (`https://external-api.demo.kalshi.co/trade-api/v2`), demo credentials from Secret Manager (`kalshi-demo-api-key-id` / `kalshi-demo-private-key`, project `concrete-crow-445205-m4`). No production endpoint was contacted for any write; no production secret exists on this stack and none was created or requested. All times UTC, Nov 11, 2026. Credential values are never reproduced here; scratch evidence (scripts + JSONL log, no secrets) is in `/tmp/kalshi-resting-test/`.

## Verdict: RESTING WORKS

A member API key can post a resting limit order directly on an MVE combo ticker on the demo exchange. It was accepted, it rested on the book, it was visible in the PUBLIC (unsigned) orderbook, its queue position was readable, and it was cancelled cleanly. Both placement variants worked: a plain `good_till_canceled` order through the repo's own client code, and a second order with `post_only: true` sent raw (the repo client cannot express `post_only` on book orders). The third-party "takers only" claim is, at most, a retail-app UI restriction; it is not an API restriction on demo.

Two qualifications, stated plainly:

1. **Demo inventory is synthetic and narrow.** All 2,997 active MVE markets on demo are `KXMVECROSSCATEGORY` (collection `KXMVECROSSCATEGORY-R`), all on exchange shard 1, all 2-leg in the sample. There is no KXMVE-series object on demo (the series lookup 404s) and no sports same-game combo inventory of the kind production RFQ flow carries. The placement *mechanism* is the generic V2 order API on an MVE market object, which is exactly what was in question; whether production enables the same flow for the same account class is not proven by a demo test and remains Luc's production-key decision.
2. **The repo has two defects this test exposed** (details below): `KalshiVenue` is IOC-only by design, and `KalshiClient.cancel_order` sends the wrong query parameter, so cancels 404 against the current API. Both are fixable in an afternoon; neither blocks the resting seat conceptually.

## What the repo client supports today (Task 1)

Code read in worktree `~/workspace/mlb-betting-rfqmatch`:

- `mlb/execution/kalshi/client.py` (`KalshiClient`): DEMO-only by construction. Any env other than `demo`, `public-data` (unsigned reads), or `production-readonly` (signed GETs only, non-GET refused in code before any network call) raises `ProductionNotEnabled`. Auth is RSA-PSS-SHA256 over `timestamp + METHOD + full path`, headers `KALSHI-ACCESS-KEY / -TIMESTAMP / -SIGNATURE`. Base URL for demo: `https://external-api.demo.kalshi.co/trade-api/v2`.
- Order surface exists and is generic: `create_order` -> `POST /portfolio/events/orders` (ticker, side `bid`/`ask`, count and price as fixed-point strings, `time_in_force`, `self_trade_prevention_type`), `get_orders` -> `GET /portfolio/orders`, `cancel_order` -> `DELETE /portfolio/events/orders/{order_id}`, plus fills, positions, balance, and intra-exchange shard transfers. So order placement is supported in code, not just RFQ operations (`rfq_client.py` / `rfq_maker.py` are the separate RFQ surface).
- But the venue layer never rests anything: `venue.py` states "TAKER ONLY: every order is immediate_or_cancel; there is no resting-order path," and `KalshiVenue.submit` hardcodes `time_in_force="immediate_or_cancel"`. `create_order` itself accepts any `time_in_force`, so a resting path is a venue-level addition, not a client rewrite. The runner's `probe` command even asserts "no resting orders left behind (taker only)" as a pass condition.
- Credentials: the runner/daemon load `KALSHI_API_KEY_ID` + `KALSHI_PRIVATE_KEY_PATH` (or the PEM env var) from env or a named env file. On this VM there is no `~/.kalshi/` key and no `~/market-maker/.env` (both existed on Luc's Mac, not here). The usable source is Secret Manager: the demo recorder's deploy script (`deploy/setup_kalshi_rfq_recorder.sh`, demo variant) names `kalshi-demo-api-key-id` / `kalshi-demo-private-key`; both exist, and the demo Cloud Run recorder job exists only as that demo variant. The secrets were fetched to a 0600 scratch directory for this test and used only against the demo host.

## Demo exchange state (Task 2)

- Exchange status: active, trading active on shards 0-3.
- Demo account: $97.7850 total, split by shard {0: $34.8381, 1: $0.00, 2: $0.00, 3: $62.9469} before the test. Order history is old (18 orders, Sep 19 - Oct 4, 2026: MLB game and NYC-high-temperature markets from the executor's earlier demo verification). Zero resting orders at start.
- MVE inventory: 2,997 active markets with 2+ legs, 100% `KXMVECROSSCATEGORY`, 100% on shard 1, close times Nov 13, 2026 to Nov 3, 2027. Because demo cash sat on shards 0 and 3 and Kalshi demo is sharded (a market trades only against cash on its own shard), a $5.00 intra-exchange transfer (shard 0 -> 1, transfer id `a21660c6-14e5-45a4-a8dc-259121011a1a`, via the repo client's `transfer_between_shards`) was needed before any MVE order could be placed. Demo money only.
- Test target: `KXMVECROSSCATEGORY-S2026N75VSMNHXALCKVHL-GV4IPWQCM` ("yes Ball St., yes Sacramento St."), collection `KXMVECROSSCATEGORY-R`, shard 1, close 2026-11-13T20:00:00Z. Legs: `KXNCAAFGAME-26NOV11BUFFBALL-BALL` (yes) and `KXNCAAFGAME-26NOV11SACCMU-SAC` (yes). Public orderbook before: completely empty (no bids, no asks). Market object quoted yes bid/ask 0.0000/0.0000.

## The test (Task 3)

One contract, YES bid at $0.0100 (the minimum grid price; non-crossing by construction on an empty book, maximum possible loss 1 cent of demo money). Two placements, each a single POST with no blind retry; any ambiguous outcome was reconciled from the venue before proceeding.

**Attempt 1, plain GTC through the repo client** (`KalshiClient.create_order`, `time_in_force="good_till_canceled"`, `exchange_index=1`):

```json
POST /portfolio/events/orders
{"ticker": "KXMVECROSSCATEGORY-S2026N75VSMNHXALCKVHL-GV4IPWQCM",
 "client_order_id": "kxrest927fb08f243147ea95939622", "side": "bid",
 "count": "1.00", "price": "0.0100", "time_in_force": "good_till_canceled",
 "self_trade_prevention_type": "taker_at_cross", "exchange_index": 1}

-> {"client_order_id": "kxrest927fb08f243147ea95939622", "fill_count": "0.00",
    "order_id": "01a1c988-33c8-7b55-9a2a-c7cc4d2cfac8",
    "remaining_count": "1.00", "ts_ms": 1794382509128}
```

**Attempt 2, GTC + `post_only: true`** (raw signed request, same shape plus `"post_only": true`, new client_order_id): accepted identically, `order_id` `01a1c988-33c8-7382-9b9f-8ce8222eb6d4`, `fill_count` 0.00, `remaining_count` 1.00.

**Readback** (`GET /portfolio/orders?ticker=...&status=resting`, ~1s after the second POST) showed BOTH orders resting:

```json
{"order_id": "01a1c988-33c8-7382-9b9f-8ce8222eb6d4", "status": "resting",
 "type": "limit", "action": "buy", "book_side": "bid", "side": "yes",
 "outcome_side": "yes", "yes_price_dollars": "0.0100", "no_price_dollars": "0.9900",
 "initial_count_fp": "1.00", "fill_count_fp": "0.00", "remaining_count_fp": "1.00",
 "exchange_index": 1, "client_order_id": "kxrestd29851d0f34f4ac692675102",
 "created_time": "2026-11-11T07:35:09.447955Z", "maker_fees_dollars": "0.000000", ...}
```

(The first order's object is identical in shape, created 07:35:09.128Z.) Note the read-after-write lag: a resting poll issued in the same second as the first POST returned 0 orders; the next poll showed both. Any future resting daemon must tolerate ~1s of visibility lag and reconcile on client_order_id rather than assuming a fast empty read means rejection.

**Public visibility:** the unsigned public orderbook for the ticker, while both orders rested, returned `{"orderbook_fp": {"no_dollars": [], "yes_dollars": [["0.0100", "2.00"]]}}` — our two 1-contract bids aggregated as the book's only level. A resting combo order is a real book order, displayed to everyone, not a private quote.

**Cancellation:** see Task 4 for the failure and the fix. With the corrected call, each cancel returned `{"order_id": ..., "reduced_by": "1.00"}` with HTTP 200. Final verified state: both orders `status: "canceled"`, `fill_count_fp` 0.00, `remaining_count_fp` 0.00; resting orders account-wide: 0; public orderbook empty again; positions empty; balance unchanged at $97.7850 (shards {0: 29.8381, 1: 5.0000, 2: 0.0, 3: 62.9469} after the $5 transfer). Nothing filled, nothing is open, nothing is owed.

## Cancellation defect (Task 4, the failure branch)

Cancelling through the repo client failed, and the failure is a repo bug, not an exchange rejection of resting orders:

- `KalshiClient.cancel_order` issues `DELETE /portfolio/events/orders/{order_id}` with query param `ticker`. Result for both orders: HTTP 404 `{"error": {"code": "not_found", "message": "not found"}}`. Same 404 with no params at all.
- Kalshi's current Cancel Order (V2) doc states the routing rule: "To auto-route the cancellation, provide `market_ticker` and omit `exchange_index` or set it to `-1`. An `order_id` alone cannot identify the exchange shard." The repo sends `ticker`, which the exchange does not recognize as the routing field, so the cancel cannot be routed to shard 1 and 404s.
- Corrected call, `DELETE /portfolio/events/orders/{order_id}?market_ticker=<ticker>`: HTTP 200, `reduced_by: "1.00"`, for both orders (verified above).
- Control check: `DELETE /portfolio/orders/{order_id}` (the legacy path) returns HTTP 410 `deprecated_v1_order_endpoint`, so the repo's V2 path is right and only its parameter is stale.

Risk note: an IOC-only executor never exercises cancel on a resting order, which is why this survived. A resting seat built on this client without the fix would be able to post orders it cannot cancel through its own code path. One-line fix: rename the param to `market_ticker` in `cancel_order` (keeping the order-id-only behavior documented as shard-unroutable), plus a demo regression test next to the existing probe.

Also recorded for completeness: the first exploratory run of this test (script v1) died on a 15-second read timeout during its single create POST. Reconciliation showed no order existed for that client_order_id (order list unchanged, balance unchanged), and v2 was written with a 60s timeout, `max_retries=0` on POSTs, incremental JSONL evidence, and mandatory reconcile-after-ambiguity. No duplicate or orphaned order resulted from the timeout.

## Partial fills and queue position (Task 5)

- Partial-fill observability: YES, structurally. The order object carries `initial_count_fp`, `fill_count_fp`, and `remaining_count_fp` as separate fields (plus `maker_fill_cost_dollars` / `taker_fill_cost_dollars` and maker/taker fee fields), and the create response returns `fill_count` / `remaining_count` directly. A partial fill would therefore be visible as `0 < fill_count_fp < initial_count_fp` with status still resting. Not exercised live: both test orders rested at a 1-cent bid on an empty book and never traded, so `fill_count_fp` stayed 0.00. This closes, at the field level, the mechanics note's gap about unhandled partial-size outcomes for BOOK orders (the RFQ-side `contracts_accepted_fp` question is separate and untouched by this test).
- Queue position: YES, via a dedicated endpoint, not the order object. The order object has no queue field. `GET /portfolio/orders/{order_id}/queue_position` returned HTTP 200 `{"queue_position_fp": "0.00"}` for a test order, and `GET /portfolio/orders/queue_positions?market_tickers=<ticker>` returned both orders at `queue_position_fp` 0.00 — correct semantics (0 contracts ahead of us; the book was empty). The repo client has no method for either endpoint today.
- Amend exists in the current API (`POST /portfolio/events/orders/{order_id}/amend`): per the docs summary, amending only expiry or decreasing size preserves queue position; increasing size or changing price forfeits it. Not exercised in this test; noted because it is the repricing lever a resting seat would use.

## Implication for the resting-seat Argon consult

The mechanical premise of the resting seat is now proven on demo: direct resting placement on MVE combo tickers works through the standard V2 order API, with post-only supported, public book visibility, readable queue position, observable partial-fill fields, and free cancellation (no penalty regime attaches to book orders, per the fee schedule in the mechanics doc). The open empirical question from Nov 10 is closed at the mechanism level.

What this does NOT settle, and what the consult packet should carry as the remaining unknowns:

1. **Production enablement.** Demo proves the API flow, not that Luc's production account (different key class, no key provisioned) can place resting combo orders, nor that production MVE sports inventory behaves identically. That is decidable only with the read-only production key step already proposed, and ultimately a production placement decision that stays Luc's.
2. **Fill reality.** The +9.0c [+0.1, +16.4] lay-at-resting figure from the Nov 10 audit was reproduced from the trade tape, not from our own resting fills. Demo books are synthetic (cross-category only, near-empty), so fill rate, queue dynamics against real flow, and adverse selection in the resting seat are all still unmeasured. The demo test removes the "can we post" risk; the "will it fill at the modeled prices" risk is untouched.
3. **Build prerequisites if the seat is ever built:** fix `cancel_order` (`market_ticker` param), add a resting path to `KalshiVenue` (GTC + post_only, replacing the IOC-only assumption and the probe's no-resting assertion), add queue-position reads, and handle the ~1s read-after-write lag in order reconciliation.
4. The RFQ responder seat stays closed: nothing in this test bears on its measured -40.6c result, and this workstream did not revive it. Resting inverts the responder's terms (cancellable any time, no 3-second confirm obligation, taker pays taker fee), which is precisely why it was worth testing separately.

Recommended packet contents for Argon: this file plus `kalshi-rfq-mechanics-2026-11-10.md` Q6 (now resolved) and the audit's resting-price reproduction, with the three adopted risk controls from the OSS review (reconciliation kill switch, full-revalidation last look adapted to a cancel/reprice discipline, leg-price velocity no-quote rule adapted to a pull-orders rule).
