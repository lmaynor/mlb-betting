# PR-1 — Kalshi resting seat: venue/client prerequisites

Built Nov 11, 2026 per Argon's Part A prerequisites (verbatim source: `~/workspace/beezy/profitability/argon-resting-seat-consult-VERBATIM-2026-11-11.md`; demo evidence: `~/workspace/beezy/kalshi-resting-demo-test-2026-11-11.md`).

## PR

- **PR #225 — https://github.com/lmaynor/mlb-betting/pull/225**
- Title: fix(kalshi): resting-order prerequisites — market_ticker cancel, GTC/post-only venue path, queue reads, amend
- State: **OPEN** (verified by reading it back after creation; not merged)
- Base: `main` @ 4effadc9ec4edf38bee32fd998bc243a9704ecde
- Head branch: `fix/kalshi-resting-prereqs`
- Local commit: `9def48fd194111ef01b82910dd38065ecb0e2f53` (worktree `~/workspace/mlb-betting-rest-prereqs`, off base 4effadc9)
- Remote head SHA: `56353816a65f75f8dc322adf5ab5c050ad7861a6` — differs from the local SHA because the connector's `push-files` builds its own snapshot commit from the same three files; the PR file list was read back and matches local exactly.

## Files changed (3, matches PR read-back)

- `mlb/execution/kalshi/client.py` (modified, PR: +156 / −3)
- `mlb/execution/kalshi/venue.py` (modified, PR: +41 / −3)
- `tests/test_kalshi_resting_client.py` (added, 17 tests)

## What was built

1. **cancel_order fix** — query param `ticker` → `market_ticker` on `DELETE /portfolio/events/orders/{order_id}`; signature unchanged. Docstring records the routing rule: an order_id alone cannot identify the exchange shard, auto-routing requires `market_ticker`, and the demo test verified `?market_ticker=<ticker>` returns 200 `{"reduced_by": ...}` while `ticker`/no-param 404.
2. **Resting placement** — `KalshiVenue.submit_resting(intent)` places a GTC limit order with `post_only=True` via `create_order(time_in_force="good_till_canceled", post_only=True)`. `create_order` gained an optional `post_only` parameter that is sent only when True, so the taker payload is unchanged by default. The IOC `submit` path is untouched. Resting orders reuse the deterministic `client_order_id(intent_id)` helper, and the method returns the new `Ack` status `RESTING` when unfilled.
3. **Queue-position reads** — `KalshiClient.get_order_queue_position(order_id) -> float` (`GET /portfolio/orders/{order_id}/queue_position`) and `get_queue_positions(market_tickers) -> list[dict]` (`GET /portfolio/orders/queue_positions?market_tickers=<csv>`, a single string is accepted as one ticker). Both parse the `queue_position_fp` fixed-point strings to float.
4. **Amend** — see design choice below.
5. **Read-after-write lag** — the ~1s visibility lag is documented on `create_order`, on the client's queue/amend section, and on `submit_resting`: callers must reconcile on `client_order_id` and never treat a fast empty read as a rejection.

## Design choice: amend encoding

One low-level method plus four explicit wrappers, all on `KalshiClient`:

- `amend_order(order_id, *, ticker, book_side, price, count, client_order_id=None, updated_client_order_id=None, expiration_time=None, exchange_index=None)` → `POST /portfolio/events/orders/{order_id}/amend`. Payload uses the endpoint's required `ticker` / `side` / `price` / `count` fields (verified against Kalshi's Amend Order V2 doc), with price/count as fixed-point strings matching `create_order` (`"0.5600"` / `"10.00"`); `count` is documented as total/max fillable (filled + desired resting remainder).
- Queue-**preserving** wrappers: `amend_size_down(..., price, current_count, new_count)` — raises ValueError unless `new_count < current_count`, resends price unchanged, and its signature has no price-change parameter; `amend_expiry(..., price, count, expiration_time)` — resends current price/count unchanged, only expiry changes.
- Queue-**forfeiting** wrappers: `amend_price(..., current_price, new_price, count)` — raises ValueError if the price is unchanged; `amend_size_up(..., price, current_count, new_count)` — raises ValueError unless `new_count > current_count`.
- Rationale: the distinction is encoded in the API surface itself (separate validated methods), not in a flag a caller could set inconsistently with the actual change. The low-level `amend_order` docstring states the asymmetry and directs callers to the wrappers.

Queue-position return shapes (from Kalshi's Get Queue Positions doc): single endpoint returns `{"queue_position_fp": "10.00"}`; batch returns `{"queue_positions": [{"order_id", "market_ticker", "queue_position_fp"}]}`.

## Tests (mocked transport only, no live exchange calls)

Commands run from the worktree root with `~/tdvenv-soccer/bin/python`:

- Targeted: `pytest tests/test_kalshi_resting_client.py tests/test_kalshi_client.py tests/test_kalshi_exec_core.py tests/test_kalshi_exec_pipeline.py tests/test_kalshi_rfq.py -q`
  → **264 passed** (17 of them new in `tests/test_kalshi_resting_client.py`: exact `market_ticker` cancel params with `ticker` absent; resting GTC + post_only payload; taker IOC regression; queue single + per-market parsing `"0.00"` → 0.0 and `"4841.00"` → 4841.0; amend preserving/forfeiting encodings + validation; resting client_order_id determinism; lag documentation present).
- Broader: `pytest -q` (full suite)
  → **3758 passed, 5 failed, 3 errors** in 26m41s.
  Baseline given for main @ 4effadc9: 6 failed / 3 errors, all pre-existing environment failures (test_admin_auth malformed-bearer, test_novig_shadow_bank GCS roundtrip, 3× test_parlay_budget, 3× test_monitor_ops errors). The observed run's failures are exactly: `test_admin_auth` malformed-bearer (1), `test_novig_shadow_bank` GCS roundtrip (1), `test_parlay_budget` (3), plus the 3 `test_monitor_ops` errors — i.e. a subset of the baseline-named set, one fewer failure than the stated baseline count, and **zero new failures**.

## Blockers / notes

- None. Push and PR creation were each approved and succeeded on the first attempt.
- No merges, deploys, GCP changes, production credentials, or live exchange calls were made.
- PR-2 (the resting engine) builds on this surface: `submit_resting`, the queue reads, and the amend wrappers.
