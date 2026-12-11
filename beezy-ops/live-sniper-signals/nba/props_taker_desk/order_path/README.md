# KXNBAREB prop taker order path (DARK)

The live order path for the NBA prop singles taker desk
(`../SINGLES-PROPS-DESK.md`), built dark and shipped locked. It is
BRIDGE.md's named missing piece between the prop bridge's admission
verdict and a tradeable canary: the desk decides, the bridge (if
admitted) supplies same-day probabilities — this path is what would
place the orders. **Nothing about this build arms or enables
trading.** In its shipped state it cannot submit: it can dry-run
decision files and read the account through a GET-only client, and
that is all.

## What it does

Given a desk decisions file (JSONL of desk decision rows), for each
FIRE row it:

1. builds the order intent — the desk's ticker, side, price
   (`ask_side`, the decision's price) and size (`size_contracts`),
   used as-is; sizing and price are never re-derived here;
2. enforces the canary caps (below), refusing with a named reason
   rather than trimming;
3. in dry mode, records the fully-formed order payload (the exact
   `KalshiClient.create_order` kwargs plus the wire body) against a
   `RecordingClient` that has no network capability at all;
4. in live mode (owner-armed only), reconciles the account first
   (any unexplained KXNBAREB position or resting order halts all
   entries), then submits a good_till_canceled limit order at the
   decision price and polls venue fills. All accounting — contracts,
   VWAP, fees — comes from venue fills parsed by the game-line
   executor's strict fills parser, never from the request. Venue
   fills outrank local logs.

Orders speak YES terms, as the Kalshi client requires: buying the
over is a `bid` at the YES price; buying the under is an `ask`
(sell YES) at 1 − the NO price. Client order IDs are deterministic
per decision, so a retry or restart resubmits the same coid and the
venue dedupes instead of doubling. Geo-blocked order POSTs (the
dev VM's egress intermittently geolocates to WA) are retried on
fresh connections with the executor's classification; ambiguous
outcomes are reconciled from the venue, never blindly resubmitted.

## The locks

Live submission requires ALL THREE owner keys (config.py, cloned
from the game-line executor's pattern):

1. `PROP_EXEC_LIVE=1` in the process environment;
2. `KALSHI_PROD_QUOTES_ARMED=1` in the process environment (the
   Kalshi client itself also refuses to construct a
   production-quotes client without it);
3. `LIVE.LOCK` in this directory **removed by the owner**.

Shipped state: `LIVE.LOCK` present, both env vars unset → dry mode
only. Arming is an owner action, never a code path: nothing in this
package sets the env vars or removes the lock. Defense in depth:
the venue wrapper re-checks arming at submit time and raises before
any client is constructed if the check fails.

A file named `KILL` in this directory blocks all new submissions
the moment it appears (checked before every entry).

## Caps (prop_exec_config.json)

Canary-grade, at least as tight as the game-line executor's:

| Cap | Value | Refusal reason |
|---|---|---|
| Stake per market per decision (contracts × limit price) | $10 | `CAP_PER_MARKET_USD` |
| Entries per slate | 5 | `CAP_ENTRIES_PER_SLATE` |
| Total stake per slate | $40 | `CAP_SLATE_STAKE_USD` |
| Daily loss halt (realized day P&L at/below) | −$20 | `HALT_DAILY_LOSS` |
| Kill switch file present | — | `KILL_SWITCH` |

The desk's own paper caps ($50 group / $250 day) do not carry over.
Note the consequence, visible in the Nov 28 dry run (BUILD-REPORT):
desk decisions sized under paper caps often exceed $10 per market,
and this path refuses them rather than resizing them. Whether the
canary instead wants the desk's sizing re-run under canary caps is
an owner/desk decision at arming time, not something this path does
silently.

## Files

```
config.py            locks, caps, kill switch (executor pattern)
orders.py            FIRE row -> intent -> create_order kwargs /
                     wire body (pure, single construction site)
ledger.py            slate ledger + cap enforcement + the record
                     reconciliation explains the account against
prop_venue.py        venue wrapper: reuses the executor's
                     build_client, fills parser, geo/duplicate
                     classification; GTC limit submit + fill poll,
                     cancel, read-only reconcile
prop_executor.py     CLI: --mode dry|live, --reconcile-only,
                     --cancel ORDER_ID --ticker T
prop_exec_config.json  cap values (loaded by config.py)
LIVE.LOCK            shipped present (see The locks)
tests/               37 unit tests (see BUILD-REPORT.md)
dry_run_orders.jsonl dry-mode payload records (appended per run)
prop_exec_orders.jsonl  live-mode records (created only when armed)
prop_exec_state.json    live-mode slate ledger (created only when armed)
```

## Usage

```
# dry run over a desk decisions file (default mode; no network)
~/.build1-venv/bin/python prop_executor.py \
    --decisions ../replay/replay_decisions_2026-11-28.jsonl

# read-only account reconciliation (GET-only client; the executor's
# shadow-smoke precedent)
~/.build1-venv/bin/python prop_executor.py --reconcile-only

# live (refused unless all three owner keys are turned)
PROP_EXEC_LIVE=1 KALSHI_PROD_QUOTES_ARMED=1 \
  ~/.build1-venv/bin/python prop_executor.py \
    --decisions decisions.jsonl --mode live

# cancel one resting order (a write; full arm required)
... prop_executor.py --cancel ORDER_ID --ticker KXNBAREB-...
```

## Supervision: deliberately NOT in the fleet registry

This path is manual-only, like the game-line executor, and is NOT
registered in `~/workspace/beezy/fleet/registry.json`: a watchdog
must never relaunch a live-money order path unprompted, and the
registry schema has no manual-only flag (every entry carries a
launch command the watchdog executes). A human starts it, in the
mode they intend, per slate. There is no supervisor script.

## Reuse, not forks

The Kalshi client is `mlb.execution.kalshi.client.KalshiClient`,
constructed by the executor's `venue.build_client` (production keys
from Secret Manager into memory only; never on disk, never logged).
Fill/position parsing is the executor's `fills.py` imported, not
copied — the strict parser from the Nov 29 babysitter flaw
(contracts in `count_fp`, prices in `*_price_dollars`; malformed
fills raise). Geo-block and duplicate-coid classification are the
executor's `venue.is_geo_block` / `is_duplicate_coid`. What is new
here is only what props require: GTC limit submission at a decision
price with fill polling, NO-side orders, and the slate ledger/caps.
