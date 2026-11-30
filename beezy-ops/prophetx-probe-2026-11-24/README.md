# ProphetX first-light book probe — raw samples

Run: Tue Nov 24, 2026, ~9:26–9:30 PM CT (2026-11-25T03:26–03:30Z). Read-only API reads against the production ProphetX Trading API with Luc's verified production keys (Secret Manager: `prophetx-access-key` / `prophetx-secret-key`, project concrete-crow-445205-m4). No orders, quotes, or account writes. Account balance read at the time: $0.

## Endpoint map used (base https://cash.api.prophetx.co/partner)

- `POST /auth/login` — body {access_key, secret_key} → data.access_token (Bearer, ~20 min TTL)
- `GET /mm/get_tournaments` — 397 tournaments
- `GET /mm/get_sport_events?tournament_id=` — NBA 132, NHL 234, NFL 31, NCAAB 648, NCAAF 27653 (the separate NBA/NHL/NFL "Props" tournaments return 404 data_not_found here; props live inside the league events)
- `GET /v4/mm/get_markets?event_id=` — full aggregated book per event: each market's `selections` are per-outcome price ladders (price = American odds, quantity = total resting liquidity at the level, per official docs); spread/total game lines instead carry `market_strikes`, a ladder of ~33 fixed binary lines per event, each with singleton quotes per side
- `GET /v4/mm/get_price_ladder` — the allowed price grid (not depth)
- `GET /mm/get_balance` — read-only balance check

Rate behavior: unpaced calls hit HTTP 429 quickly; ~1.2s pacing with backoff ran clean.

## Files

- `tournaments_raw.json` — full tournament list as returned
- `events_<LEAGUE>_raw.json` — sport events per tournament as returned
- `markets_<LEAGUE>.jsonl` — one row per market as returned (36 events, 3,071 markets), each row stamped with sampled_at_utc, tournament, event, status, scheduled_utc
- `books.jsonl` — normalized: one row per binary book (21,168 after expanding market_strikes), with best price/probability per outcome, touch quantity, depth within 3c of the touch, and the implied two-sided spread in probability cents (best-ask prob of side A + best-ask prob of side B − 1) × 100
- `analysis.json` / `addendum.json` — aggregates and ranked quotable list behind the memo
- `sample_run.json` — run summary and error log

## Field-semantics caveats

- `quantity` is treated as resting size in the venue's reported units (docs: "quantity at a given price level is the total resting liquidity there"). On fixed-strike markets the companion `value` field exactly equals the dollar stake needed to take the full touch quantity (e.g. +280: value = quantity / 2.8), which suggests quantity ≈ dollars-to-win; the same relation did not hold exactly on every moneyline ladder level, so dollar conversions are labeled approximate in the memo.
- Prices are American odds on this API; all "cents" in the memo are probability cents.
