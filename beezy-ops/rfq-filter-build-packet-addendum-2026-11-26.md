# BUILD PACKET ADDENDUM — RES-12 instrumentation (analysis lane, Nov 26)

Apply AFTER the main packet (~/workspace/beezy/rfq-filter-build-packet-2026-11-26.md) is complete,
in the same worktree (~/workspace/mlb-betting-rfq-filter). Same fences: no deploy, no daemon changes,
no pricer changes, no commits, tests only with ~/workspace/mod04d-fix/ci-venv/bin/python -m pytest.

Source: ~/workspace/beezy/rfq-overnight-analysis-2026-11-26.md section 3. Finding: of 29,337 unmapped
leg instances in the sports-only unvalidated cohort, only 5 (0.02%) have a banked two-sided Kalshi
quote anywhere in the tape and 0 combos are fully covered — the tape banks quotes only for legs the
engine priced. These items fix that forward. All additive; Window-1 behavior otherwise unchanged.

## Item 1 — bank q_kalshi for EVERY selected leg at intake (LANDS; no new live calls)

The recorder already fetches quotes for every parsed leg (RFQRecorder._q_by_ticker iterates all
rfq.legs, mapped or not); the capture is simply not banked for unpriced legs. In
RFQTape.record_rfq (mlb/execution/kalshi/rfq_maker.py), add a top-level record field:

  leg_quotes: {ticker: {"ts": ..., "bid": ..., "ask": ...}} for EVERY distinct ticker in the raw
  selected legs (leg_tickers), normalized from the q_by_ticker argument with the same tolerance as
  _enrich_leg (accept {"ts","bid","ask"} dicts and (ts, bid, ask) tuples).

Rules:
- q_by_ticker is None (no client / capture not attempted) -> leg_quotes is None.
- A selected ticker with no successful capture -> present in the map with null ts/bid/ask (this
  distinguishes "attempted, no book" from "not attempted").
- Priced legs keep their existing legs[] enrichment unchanged; leg_quotes is the universal banking
  (it is what makes the unpriceable flow shadow-priceable from the next tape forward, via the
  KalshiLegMidProvider in ev/kalshi_rfq_shadow_pricing.py reading leg_quotes).
- Do NOT mutate decision.notes or legs_status (placement decision: top-level field only).

## Item 2 — bank leg settlement results at finalize (LANDS as an opt-in banking step)

In scripts/rfq_tape_finalize.py, add an OPTIONAL settlement-banking step to finalize_day:

- New parameter market_resolver=None: a callable ticker -> {"status": str, "result": str} | None
  (result in {"yes", "no", ""}). When None, the step is skipped entirely and the return dict gains
  "leg_settlements": "skipped_no_resolver". Existing behavior and outputs are byte-identical when
  no resolver is given (existing finalize tests must pass unmodified).
- When a resolver is given: collect every selected leg of every kind="rfq" record from
  rec["rfq"]["mve_selected_legs"] (fallback: rec["legs"] entries' ticker/side when
  mve_selected_legs is absent), resolve each DISTINCT ticker once, and write a new derived file
  dt={day}/leg_settlements.parquet, one row per (rfq_id, ticker):
  {rfq_id, ts, day_utc, ticker, side, series (ticker prefix before the first "-"),
   legs_status (from notes.legs_status for that ticker, else the priced-leg marker "PRICED"),
   market_status, market_result, leg_won}
  where leg_won is True/False when market_status == "finalized" and market_result in {"yes","no"}
  (leg_won = (side == "yes") == (market_result == "yes")), else None.
- Return dict gains "leg_settlements": <row count> and "leg_settlements_settled": <rows with
  leg_won not None>. The day_summary gains additive keys leg_settlements_banked /
  leg_settlements_settled ONLY when the step ran.
- CLI: --settle-legs flag; when set, main() builds a resolver from the repo's read-only Kalshi
  client (mlb.execution.kalshi.client.KalshiClient public GET /markets/{ticker}) using the same
  env-based credential resolution the recorder daemon uses; any failure to construct it prints a
  clear message and exits non-zero WITHOUT writing a partial derived layer. Default (no flag):
  no resolver, exactly today's behavior.
- Purpose (docstring): banked leg outcomes are what let shadow classes be graded later and what
  ev.kalshi_rfq_shadow_pricing.build_family_frequency_table consumes ({series, won} rows with
  won = market_result == "yes") to build measured-frequency defaults.

## Item 3 — commence hydration (DOES NOT LAND — record only, no code)

Hydrating earliest_commence_ts requires fetching event/market metadata in the recording path (the
quote capture fetches orderbook payloads only, which carry no commence field). That is a new live
call in the recording path, excluded by the task fence. No code for this item; the build memo
records it as not landed, with this reason.

## Tests (extend tests/test_rfq_ingest_filter.py or a sibling test file)

- leg_quotes: record_rfq with a stub decision and a q_by_ticker covering an unmapped ticker ->
  leg_quotes contains that ticker with its bid/ask/ts; a selected ticker missing from q_by_ticker
  -> present with nulls; q_by_ticker=None -> leg_quotes is None; priced legs' legs[] enrichment
  unchanged.
- Finalize settlements: finalize_day over a fake storage client (mirror the existing finalize test
  fixtures) with a stub resolver -> leg_settlements.parquet rows carry the right market_result and
  leg_won for both a yes-side and a no-side leg; unsettled market (status "active", result "") ->
  leg_won None; finalize_day WITHOUT a resolver writes no leg_settlements file and returns
  "skipped_no_resolver".
- Re-run the packet's full RFQ test list plus any existing finalize tests; report exact counts.

## Proof anchor correction (no code change — coordinator note)

The analysis lane's recount of the interim window (chunks 1-337) from banked fields is
Tier A=66 / Tier B=59 / over-cap=52, correcting the interim memo's 66/49/62. The proof script
already derives counts from notes.n_unpriced; no change needed. (Coordinator verifies the match.)
