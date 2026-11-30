# MAK-04 prophetx-live-two-sided-quoting: live package, built dark

**Built Nov 26, 2026** on Luc's direction ("Do both" + "Use agy and neon to review"), mirroring the MAK-02 Kalshi $21 fill-test pattern (PR #389). Code hand: agy (gemini-4-hydrogen-high); verified on disk by the coordinator with its own test runs, the full repo suite, and offline dry-runs against banked probe snapshots. A coordinator patch after agy delivery added a duplicate-market guard and 60-minute quote TTL expiry (both covered by new tests); see "Coordinator patch" below.

**Posture: production enablement is OFF. Nothing in this package has placed an order, posted a quote, or contacted ProphetX except one read-only login + balance GET (below). The PR is to be opened UNMERGED, and the GitHub push itself is pending Luc's approval on the connector write cards (the create_branch approval expired unanswered on Nov 26; branch `feat/prophetx-live-quotes` is committed locally as 6dbb18c in ~/workspace/mlb-betting-prophetx-live).**

## What was built

New files only; no existing file was modified.

- `mlb/execution/prophetx/client.py`: ProphetX partner-API client. Three environments: `sandbox`; `production-readonly` (the default: reads work, every order verb and every non-login POST raises `ProductionNotEnabled`); `production-orders` (construction itself is refused unless env `PROPHETX_PROD_ORDERS_ARMED=1`). Login via POST /auth/login with keys from env only (never logged, never in code). 1.2s pacing (the venue 429s unpaced calls), one retry on 429, one re-login on 401. Batch submit deliberately not implemented: batch endpoints are disabled on the default self-serve key tier, so orders go one at a time.
- `mlb/execution/prophetx/quoter.py`: the quoting engine. Pure evaluator `evaluate_market` (first-failure-wins skip reasons), `ExposureBook` (open quotes + filled-unsettled, per-market net inventory), flag sources (GCS objects under prefix `ProphetX/live_quotes`, keys `ENABLE` / `STOP`; file-based twin for offline use; unreadable flags fail closed as stopped), JSONL `DecisionLog` banking locally and to the GCS prefix (same shape as the Kalshi fill-test log), settlement sweep + reconcile, and the live `ProphetXQuoter` (cycle: flag check, TTL expiry, per-market evaluation, two-sided submit, STOP triggers cancel-all).
- `mlb/execution/prophetx/fairs.py`: `FileFairProvider` (model fair snapshot JSON keyed `"<event_id>:<market_id>:<line>"`; this is the live path's fair source) and `BookMidFairProvider` (normalized book mid; offline stand-in only, explicitly not a model).
- `mlb/execution/prophetx/books.py`: venue payload parsing (best level = highest American price; main rung = the ladder rung whose normalized mid is closest to 0.5), conservative probability-to-American conversion (rounds toward longer odds, never through the invalid -99..+99 gap), and the offline probe-snapshot adapter (latest sample per event/market/line; strike ids are synthetic `probe:<outcome_id>` because probe rows carry no strike_id).
- `scripts/prophetx_live_quotes.py`: CLI with `check` (read-only posture), `dry-run` (offline against probe snapshots; never imports the live client), and `live` (refuses with exit 2 naming the first missing precondition).
- `tests/test_prophetx_live_quotes.py`: 25 tests.

## Pricing and risk rules (from RUL-20261124-maker-lane)

- Two-sided quoting on Game Lines only (moneyline / spread / total, main rung): a buy order on EACH outcome of the binary market (ProphetX is buy-only; each outcome is its own instrument), priced at model fair minus a configurable offset (default 1c of probability), order type ALO (post-only), external_id as the idempotency key.
- **Fee: config parameter `fee_rate=0.02`, labeled UNVERIFIED in code and config.** It is never a baked-in constant. Expected fee drag is modeled conservatively as `fee_rate x (1 - p)` per $1 staked (the one-sided 50c-fill case, ~1.00% at p=0.5); the netted two-sided round trip in the ruling (~0.04% of turnover) is NOT assumed. A side is dropped when its expected fee drag eats the whole offset.
- Pregame only: quote window opens T-4h, closes T-15m before start; unknown start time fails closed. Snapshot older than 240s is stale and skipped (the ruling's ~4-minute hard kill).
- Inventory: per-market net cap = 2x base quote size; past the cap the inventory-increasing side is pulled. Skew: target price shifts 0.5c per base-size unit held, against the held side. Residuals are never crossed to flatten.
- Quote lifetime: 60-minute TTL (the ruling's price-band TTL) with expiry cancelling stale open quotes; a market with resting quotes is never re-quoted (no stacking).
- Book quality gates: minimum book spread 1.5c of probability, minimum touch quantity $25 (config values).
- Caps are config placeholders for Luc to set at enablement: base quote $5.00/side, per-quote cap $10.00, aggregate committed cap $50.00, venue minimum stake $1.00. Worst-case exposure accounting uses full stake (buy-only orders risk the stake).

## Verification (coordinator's own runs, pinned venv ~/workspace/mod04d-fix/ci-venv)

- Targeted suite: **25 passed** (`tests/test_prophetx_live_quotes.py`), including the full lifecycle (quote, fill, settle, reconcile, STOP cancel-all), the enablement-refusal paths, and the coordinator-patch tests.
- Full repo suite on the final tree: **5,652 passed, 2 skipped, 0 failed** (1,353.76s). Baseline on main was 5,468 passed / 2 skipped; the delta includes the merged fill-test tests plus these 25.
- `live` refusal proven: exit 2, first missing precondition named (`PROPHETX_LIVE_QUOTES_ENABLE`), zero network calls.

## Dry-run proof (offline, banked probe snapshots, zero live calls)

Balance assumption $200 (the ruling's ProphetX baseline allocation) because the real account is $0 (below).

- Today's chunks (Nov 26, 18:31-19:01 UTC): 6 Game Lines views, 0 quoted. Skips: 3 SPREAD_TOO_TIGHT (the Eagles at Cowboys main-rung books are ~1c wide), 3 TOO_EARLY (an event sampled before the T-4h window opened). Correct behavior on both counts.
- Nov 25 chunks (17:01, 20:47, 00:31 UTC samples): 72 Game Lines views, **3 markets quoted two-sided (6 sides, $30.00 committed)** under the caps; 68 SPREAD_TOO_TIGHT, 1 TOUCH_TOO_THIN. Example: an NBA spread (Philadelphia 76ers +1) quoted both sides at +110 / +108, $5.00 each.
- Sensitivity on the Nov 25 set (defaults unchanged; floor varied only for measurement): spread floor 1.5c -> 3 markets / $30; 1.0c -> 5 markets / $50 (aggregate cap binds, 12 AGGREGATE_CAP skips); 0.5c -> 5 markets / $50 (51 AGGREGATE_CAP skips). ProphetX game-line books are tight; the spread floor and the aggregate cap are the two binding constraints, in that order.

## Read-only account check

Login + GET /v4/mm/get_balance with the stored production keys (Secret Manager `prophetx-access-key` v3 / `prophetx-secret-key` v2), Nov 26, 2026: **balance $0** (balance 0, matched 0, unmatched 0). The account is unfunded. No orders, no quotes, no test orders were placed.

## Enablement checklist (in order; every step is Luc's or later)

1. **Probe tally reviewed.** The read-only probe runs to its hard stop EOD Nov 28 CT; final tally lands Sun Nov 29, 12:10 AM CT. This build did not disturb it.
2. **Fee verified directly with ProphetX.** The 2% of net gains figure is secondhand (third-party adapter + community report). Confirm the rate, the netting basis, and whether ALO maker orders are treated the same, then set `fee_rate` accordingly. This lane did not contact ProphetX.
3. **Sandbox verification of the fenced unknowns:** (a) order `quantity` semantics (sent as USD stake per the best available reading; venue minimum $1; resting-level quantity/value ratios fit no clean formula yet); (b) order / order-history / trades payload shapes (the settlement sweep deliberately consumes normalized rows `{"external_id", "settled", "won"}` and does not guess the venue mapping); (c) whether the production key tier enables batch endpoints (assumed disabled; orders submit individually).
4. **Model fairs wired.** Live mode refuses to start without `--fairs-file` (a model fair snapshot). The book-mid provider is a stand-in for offline proof only and must never be the live fair source.
5. **Funding.** The account holds $0. Fund only to the level the caps below imply.
6. **Caps set by Luc** in `ProphetXQuoterConfig` / CLI flags (per-quote, aggregate, base size). The shipped values are placeholders ($10 / $50 / $5).
7. **Keys and flags:** keys in env (`PROPHETX_ACCESS_KEY`, `PROPHETX_SECRET_KEY`) via the secure flow; `PROPHETX_PROD_ORDERS_ARMED=1`; `PROPHETX_LIVE_QUOTES_ENABLE=1`; create the GCS ENABLE object at `ProphetX/live_quotes/ENABLE` (bucket concrete-crow-445205-m4-mlb-data) with no STOP object present.
8. **Luc's final go**, then start: `python scripts/prophetx_live_quotes.py live --bucket concrete-crow-445205-m4-mlb-data --fairs-file <model snapshot> --out data/prophetx_live/decisions.jsonl` (tournaments default NFL / NBA / NCAAF).
9. **Posture verification:** confirm the SESSION_START decision-log record shows enabled true / stopped false and the live balance, and that the first cycle's evaluations match expectations, before leaving it running.
10. **Stop routes (any one):** create the GCS object `ProphetX/live_quotes/STOP` (the runner cancels all open quotes and exits), delete the ENABLE object, or SIGTERM the process (signal handlers cancel open quotes). The runner is not reboot-supervised on this VM; a quoter that runs beyond a single day belongs on the GCE host class (the MAK-02 host-failure lesson).

## Coordinator patch (disclosed)

Agy's delivered quoter re-seeded and re-quoted every cycle with no guard against stacking duplicate quotes on a market whose earlier quotes were still resting, and `quote_ttl_sec` was configured but never enforced. The coordinator patched `quoter.py` directly: per-market ALREADY_OPEN skip, `_open_ts` tracking, and `_expire_ttl` cancelling quotes older than the 60-minute TTL at cycle start, with two new tests (25 total). Everything else is agy's code as delivered.

## Open items for the Neon review

1. **Spread floor vs market reality.** 68 of 72 main-rung Game Lines views in the Nov 25 sample were tighter than the 1.5c floor (the ruling's two-sided bar was a median spread of ~2c). Stay main-rung-only at 1.5c, lower the floor toward 1.0c (where the aggregate cap becomes the binder), or extend quoting to near-main rungs where books run 2-6c wide? The fair source for off-main rungs needs a ruling too (book-mid is circular there; a model fair is well-defined).
2. **Fee model conservatism.** The evaluator charges the one-sided expected drag `fee_rate x (1 - p)` per side. If the verified fee nets per market, a two-sided pair that fills both sides is overcharged in the model by roughly an order of magnitude; is the conservative model the right gate, or should paired fills price the netted fee?
3. **Quantity semantics** (fenced above): the whole sizing path assumes quantity = USD stake. If the sandbox shows shares/contracts instead, `base_quote_usd` sizing and the exposure book need rework before any live step.
4. **Settlement payload mapping** is deliberately unguessed. The normalized-row seam in `sweep_settlements` is where the verified venue mapping lands.
5. **Mixed drop-reason attribution** in `evaluate_market`: when both sides drop for different reasons, the reported reason follows a fixed precedence (INVENTORY_CAP, then AGGREGATE_CAP, then MIN_STAKE). Cosmetic, but Neon may prefer per-side reasons in the log.
6. **Balance default in `live`:** before SESSION_START the quoter assumes the $200 baseline until the first balance read; the first read happens at `start()`, so the assumption never governs a quote, but Neon should confirm the ordering is airtight.
