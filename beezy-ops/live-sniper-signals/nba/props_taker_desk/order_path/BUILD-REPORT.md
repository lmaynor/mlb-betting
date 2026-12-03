# BUILD-REPORT — KXNBAREB prop taker order path

Built Nov 29–30, 2026, dark and locked, as the named missing piece
in `../BRIDGE.md` ("If admitted: remaining steps to a tradeable
canary", step 3: prop order path). It clones the NBA game-line
executor's order plumbing and lock pattern; it does not modify the
desk, the bridge, the executor, or any study.

## What was built

`order_path/` in the props taker desk folder:

- **config.py** — the three-key lock (`PROP_EXEC_LIVE=1` +
  `KALSHI_PROD_QUOTES_ARMED=1` + `LIVE.LOCK` absent), the KILL
  switch, and the canary caps. `LIVE.LOCK` ships present.
- **orders.py** — pure construction: desk FIRE row → OrderIntent →
  the exact `KalshiClient.create_order` kwargs + the wire body.
  Single construction site shared by dry and live, so what dry mode
  prints is what live mode sends. YES-terms conversion (buy NO =
  `ask` at 1 − price); deterministic client_order_id per decision.
- **ledger.py** — per-slate ledger (entries, stake, coids, tickers,
  day P&L) and cap enforcement that refuses with named reasons and
  never trims the desk's sizing.
- **prop_venue.py** — venue wrapper importing (not forking) the
  executor's `build_client`, strict `fills` parser, and
  geo-block/duplicate-coid classification, over the shared
  `mlb.execution.kalshi.client.KalshiClient`. GTC limit submit at
  the decision price with the executor's geo-retry discipline, fill
  polling to FILLED / PARTIAL / RESTING / NO_FILL, cancel with
  venue-read confirmation, and read-only reconciliation that halts
  on any KXNBAREB position or resting order the ledger cannot
  explain. Defense in depth: submit re-checks arming and raises
  before any client construction when unarmed.
- **prop_executor.py** — CLI: `--mode dry` (default), `--mode
  live`, `--reconcile-only`, `--cancel`. Dry mode's only "client"
  is a RecordingClient with no network capability.

## Lock proof (shipped state)

- `LIVE.LOCK` present in `order_path/`; neither env var set.
- `config.live_armed(env={})` is False (test
  `test_shipped_default_is_locked`), and the full truth table
  passes: any one key missing or mistyped → not armed.
- CLI live mode in the shipped state exits 2 with REFUSED before
  constructing anything, and writes nothing (test
  `test_cli_live_mode_refused_in_shipped_state`, which also asserts
  the orders log is byte-identical before/after).
- Venue-level: `PropVenue.submit_limit` with an unarmed check and a
  client factory that raises if called → `NotArmedError`, factory
  never invoked (test `test_venue_submit_raises_before_any_client`).
- Dry run over the desk's real Nov 28 replay decisions file
  (601 rows): 10 FIRE rows → 4 WOULD_SUBMIT, 6 REFUSED (all
  `CAP_PER_MARKET_USD` — the desk's paper sizing exceeds the $10
  canary cap on those rows; refused, not resized). Zero network
  calls; no state or orders files created.

## Tests

37 tests, all passing on the builder's own run
(`~/.build1-venv/bin/python -m pytest tests/ -q` → 37 passed):

- **test_payload.py (11)** — construction from the real Nov 28 FIRE
  rows (fixture extracted verbatim from the desk's replay output,
  plus the live replay file itself): YES kwargs + fixed-point wire
  body, NO-side complement pricing, deterministic coid, malformed
  decisions refused (non-FIRE, wrong series, zero size, price 1.0),
  and the dry run's verdict sequence over the real slate.
- **test_locks.py (10)** — lock truth table, shipped-state locked,
  kill switch, venue submit unreachable unarmed, CLI live refusal.
- **test_caps.py (9)** — every cap refuses with its named reason
  (per-market, entries, slate stake, daily-loss halt at exactly
  −$20, kill switch outranking a cap breach), boundary passes
  (exactly $10 per market; P&L 1c above the halt), ledger
  accumulation.
- **test_reconcile.py (7)** — fabricated account: clean account
  passes (non-prop positions ignored), unexplained position halts,
  unexplained resting order halts, flat account passes; a buy-NO
  venue fill (babysitter-shape payload, no `count`/`yes_price`
  keys) summarizes at the NO price through the executor's parser;
  cancel confirms from venue reads.

## Read-only account smoke

Following the game-line executor's shadow-smoke precedent exactly,
`--reconcile-only` was run once against the real account through
the production-readonly client (which refuses every non-GET at the
request layer): **ok=True, balance $302.4684** (matching the
executor's smoke figure), zero KXNBAREB positions, zero resting
orders, nothing unexplained. No order-capable client was
constructed; no write of any kind was made. The first attempt
surfaced a real bug — the repo path was inserted too late for the
builder functions' `mlb` imports — fixed in prop_venue.py (repo
path inserted at module level) and the full suite re-run green
after the fix.

## Remaining steps between this and a canary

This build completes BRIDGE.md step 3 only. Still outstanding, in
order:

1. **Bridge admission (Dec 1, 13:25Z scheduled run).** The Nov 30
   slate verdict (and Dec 2 for Dec 1's slate) must PASS (or the
   owner accepts a MARGINAL with eyes open). A FAIL closes the
   canary path regardless of this build.
2. **Owner go (BRIDGE.md step 1).** Luc's explicit direction to
   trade the desk's selections live. Admission alone authorizes
   nothing.
   Ratified Nov 30, 2026: STACK+E is a Month 1
   market-microstructure exception (RUL-20261130), tradable only
   under the consensus floor; see BRIDGE.md, Owner decisions.
3. **Desk wiring (BRIDGE.md step 2).** Point the desk's probability
   source at the bridge's banked same-day rows — a desk code
   change, owner-approved, shadow-verified first. Until then the
   desk produces decisions only on the morning-after path, which
   cannot feed a pregame canary.
4. **Sizing decision.** The desk's current sizing is paper-grade
   (up to ~$50/market on Nov 28); this path's canary cap is
   $10/market and it refuses rather than trims (6 of 10 Nov 28
   FIREs would refuse). At arming, the owner/desk must either
   re-run desk sizing under canary caps or accept refusal-thinned
   slates. This path will not silently resize.
5. **Arming (owner, in person).** Set `PROP_EXEC_LIVE=1` and
   `KALSHI_PROD_QUOTES_ARMED=1` in the run environment and remove
   `order_path/LIVE.LOCK`. Production keys come through the
   existing secure flow at client build; nothing to install.
6. **First-slate procedure.** (a) Run `--reconcile-only`; require
   ok=True. (b) Run the slate's decisions file in dry mode; read
   every WOULD_SUBMIT payload and every refusal. (c) Run live with
   the KILL file one command away; watch the first submission's
   fill poll to completion in `prop_exec_orders.jsonl`. (d) After
   the slate, `--reconcile-only` again and compare positions
   against the orders log before any second slate. Resting
   unfilled orders are canceled with `--cancel` or left to the
   owner's explicit call — this path never auto-cancels.
