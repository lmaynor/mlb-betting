# NBA Live Executor (Kalshi) — DARK build

A complete, tested, shadow-capable live executor for the NBA
moneyline stale-price strategy, built DARK: in its shipped state it
cannot submit an order. Arming is a separate, deliberate owner action
(see "How the owner arms it"). Built Nov 29, 2026 at the owner's
direction; logic mirrors the paper desk (`../nba_paper_desk.py`)
decision-for-decision, proven by the replay test (see BUILD-REPORT.md).

## Architecture

```
nba_executor.py   runner: tails the tapes, owns state/summary files,
                  startup reconciliation, mode selection (shadow|live)
engine.py         decision engine: game-state tracking, signal gate,
                  entry test, fill grading, exits, halts, day caps,
                  BestBook witness views (shadow only)
fair.py           fair-value sources behind one interface
                  (FairSource.evaluate). AnchoredSternFair = the desk's
                  anchored Stern, verbatim. LearnedWPFair = adapter
                  point for wp_model_artifact.joblib; evaluate() raises
                  NotImplementedError until the Dec 2-4 engine build
                  maps the artifact's batch features onto the streaming
                  context. Swapping the fair never touches execution.
backends.py       TapeBackend (shadow/replay: fills graded on our own
                  Kalshi tape at signal+2.5s, desk semantics) and
                  LiveBackend (immediate IOC orders via venue.py;
                  outcomes reconciled from venue fills only)
venue.py          Kalshi venue adapter over the proven production
                  client (mlb.execution.kalshi.client.KalshiClient).
                  Keys from Secret Manager (kalshi-prod-api-key-id,
                  kalshi-prod-private-key), in memory only, key-ID
                  length-checked (36) before use. Geo-block detection
                  with bounded fresh-connection retries; deterministic
                  client_order_id per intent.
fills.py          STRICT venue fills/positions parser (count_fp,
                  yes_price_dollars / no_price_dollars, fee_cost).
                  Raises on a malformed fill — never a silent zero.
                  This is the direct fix for the Nov 29 babysitter flaw
                  (it read count/yes_price, fields the venue never
                  sends, and logged two filled exits as blocked).
fees.py           Kalshi taker fee, desk formula verbatim:
                  ceil(0.07 * C * P * (1-P) * 100) / 100; sizing
                  min($10 notional, resting depth).
config.py         ExecutorConfig + the live lock (below). All caps
                  live in executor_config.json, owner-visible.
witness.py        BestBook witness: NormalizedWitness over the
                  integration lane's normalized tape
                  (../bestbook_books.jsonl), RawBestBookWitness
                  fallback over bestbook_stream.jsonl +
                  bestbook_mapping.json when the normalized tape is
                  absent.
replay.py         shadow replay over banked tapes vs the paper desk's
                  trades; writes replay_out/divergence_report.md.
run_executor.sh   flock supervisor — MANUAL START ONLY (see below).
tests/            40 unit tests: fees/sizing vs the desk's booked
                  values, fills-parser regression on a recorded-shape
                  payload, the lock truth table, engine gates/stops,
                  witness veto/promote.
```

Data flow (shadow): ESPN events tape + Kalshi fastml/books tapes +
BestBook normalized tape are tailed in timestamp order; the engine
tracks state, evaluates EVENT-class Q3/Q4 signals against the fair,
tests the touch for staleness, and grades fills on our own tape.
Data flow (live): same engine; the LiveBackend submits IOC orders and
reconciles every outcome against the venue's fills/positions before
anything is logged as filled or closed.

## The live lock (two owner keys + the client's own arm)

`config.live_armed()` is True only when ALL of these hold:

1. `NBA_EXEC_LIVE=1` in the executor process environment, AND
2. `KALSHI_PROD_QUOTES_ARMED=1` in the environment (the production
   Kalshi client itself refuses to construct for order submission
   without it), AND
3. the file `LIVE.LOCK` in this directory has been REMOVED.

Shipped state: `LIVE.LOCK` present, neither env var set. In that
state `--mode live` exits immediately with code 2 and constructs no
client. Nothing in this package sets the env vars or removes the
lock; there is no code path that arms. Shadow mode runs everything
except submission: it reads books/positions, computes would-be
orders, and logs them (signals carry `decision: TAKEN` with
`contracts_intended`; fills/exits are graded on the tape). In shadow
mode the account read is advisory and READ-ONLY (the client is built
in the read-only production env, which refuses non-GET requests in
code).

Kill switch: creating a file named `KILL` in this directory halts all
NEW entries immediately (checked before every entry; logged as
KILL_SWITCH skips). Exits and settlement continue. Remove the file to
resume entries.

Reconciliation: live mode reconciles local state against venue
positions and balance at startup and before every entry. Any
unexplained mismatch halts entries and logs HALT_RECONCILE; exits
continue. After any submission, the outcome is read back from the
venue's own fills (after the verified ~2.5s read-after-write lag)
before it is logged — venue records outrank local logs, always.

Geo-block handling: Kalshi intermittently 403s order POSTs from this
VM (egress geolocates to Washington). A submission whose error
matches the geo markers is logged distinctly as a geo-block (not a
rejection), retried on a fresh client connection up to
`geo_block_retries` (3), and a final failure starts a 300s entry
cooldown (`geo_block_cooldown_s`).

## Caps and live risk rules (executor_config.json)

| Rule | Value | Source |
|---|---|---|
| Qualification | ΔWP ≥ 5.0c, EVENT plays, Q3/Q4, ML only | paper desk |
| Entry staleness | ≥ round-trip taker fee + 2.0c | paper desk |
| Price band | 15c – 88c | paper desk |
| Resting depth | ≥ $250 (our own tape's ask rung) | paper desk |
| Size | min($10 notional, depth); profits never recycled into size | paper desk + live ruling |
| Fill grading (tape) | touch at signal + 2.5s | paper desk |
| Per game | 1 open position, max 3 entries | paper desk |
| Time stop | exit at bid at fill + 120s | desk + live ruling |
| Adverse stop | exit when bid ≤ entry − 8c (live config only) | live-session ruling |
| Canary | first live entry after arming: 3 contracts | live-session ruling |
| Per day | max 6 entries; halt entries at −$15 realized day P&L | live config |
| Geo-block | 3 fresh-connection retries, then 300s cooldown | venue behaviour |

Desk-parity mode (`parity_mode: true`) turns OFF every live-only rule
(adverse stop, canary, day caps) so shadow decisions can be compared
trade-for-trade with the paper desk; the replay uses it. The parity
adjustments apply in `ExecutorConfig.__post_init__`, so they hold on
every construction path.

## BestBook witness (shadow mode only)

Per the owner's Nov 29 direction, shadow mode consumes the BestBook
WebSocket feed (via the normalized tape) as its witness input:

- When the witness's Kalshi price for a ticker was received FRESHER
  than our own tape touch, the witness view GOVERNS the shadow entry
  decision, and the decision row logs both views (`kind:
  witness_view`: tape decision/reason/ask/stale vs witness
  decision/reason/ask/stale, a `changed` flag, and which view
  governed). A tape-TAKEN overridden by the witness is logged as a
  WITNESS_VETO skip.
- Execution truth stays Kalshi's own book: fills, depth, and
  reconciliation always grade against our Kalshi tape / the venue.
  BestBook `size` is NEVER used for depth gates (its semantics are
  unverified); depth always comes from our own tape.
- Live mode never attaches the witness.
- Disable with `--no-witness`.

## Running shadow mode

```bash
# games file: desk GAMES schema, hand-checked (see BUILD-REPORT.md)
NBA_EXEC_GAMES_FILE=/path/to/games.json ./run_executor.sh
# (NBA_EXEC_MODE defaults to shadow)
```

Outputs in this directory: `nba_exec_signals.jsonl` (signals,
witness_view rows, fill results), `nba_exec_trades.jsonl`,
`nba_exec_orders.jsonl` (live only), `nba_exec_summary.json`,
`nba_exec_state.json`, `nba_executor.log`.

## How the owner arms it (NOT part of the build; do not do casually)

1. Read BUILD-REPORT.md and the current gate schedule (Gate 0 verdict
   Dec 1; paper shadow Dec 5–9; canary Dec 10–11).
2. Remove `LIVE.LOCK` from this directory.
3. Start the supervisor with the environment set in the shell:
   `NBA_EXEC_LIVE=1 KALSHI_PROD_QUOTES_ARMED=1 NBA_EXEC_MODE=live
   NBA_EXEC_GAMES_FILE=... ./run_executor.sh`
4. The first live entry is canary-sized (3 contracts). The KILL file
   stops new entries at any moment.

## Supervision: deliberately NOT in the fleet registry

`run_executor.sh` is a flock supervisor like the other lanes', but it
is NOT registered in `~/workspace/beezy/fleet/registry.json` and must
never be: a watchdog must never relaunch a live-money executor
unprompted. The registry schema has no manual-only flag (every entry
carries a launch command the watchdog executes), so the executor is
excluded from the registry entirely rather than added in a form the
watchdog could auto-start. A human starts it, in the mode they
intend. The supervisor refuses to retry a rc=2 (not-armed) exit.

## Tests

```bash
~/.build1-venv/bin/python -m unittest discover -s tests   # 40 tests
~/.build1-venv/bin/python replay.py --live-config          # parity + live-config replay
~/.build1-venv/bin/python replay.py --with-witness --out replay_out_witness
```
