# NHL props canary (goals / saves / shots on goal)

Bounded canary extension of the NBA prop order path to the NHL
families, built Nov 30, 2026 on the owner's explicit direction.
SHADOW ONLY as shipped: LIVE.LOCK is present and the package
contains no submission code. The owner sees candidates first;
arming is a separate owner action.

## Shape (mirrors props_taker_desk + order_path)

- `panel.py` — BestBook NHL panel from the normalized all-leagues
  tape: Kalshi excluded, per-book overround cap 7.5%, POWER devig
  (mirrors panel-fair, fixed-point tested against it), Poisson
  line->strike bridge, IQR dispersion, feed heartbeat/disconnect
  health identical to the NBA verification layer. BestBook `size`
  is never read.
- `kalshi_side.py` — Kalshi public REST reads only: event markets,
  orderbook_fp touch and depth (stage-0 semantics, same as the NBA
  desk). Price/depth come from the venue, never from BestBook.
- `verify.py` — the gate stack: market active, >= 5 min pre-drop,
  feed heartbeat <= 5s with zero disconnects in 60s, panel >= 4
  two-sided non-Kalshi books, dispersion <= 4.0c, anti-steam vs the
  panel 60s ago, synchronous REST recheck (ask drift <= 1.0c,
  spread <= 4.0c, depth >= $10 at the ask), ask band [0.20, 0.80],
  EV floor p_panel - ask - exact fee >= +2.5c. Every evaluation
  appends its full snapshot to `verification_audit.jsonl`.
  Difference from the NBA layer, stated plainly: there is no NHL
  model probability tonight, so p IS the panel fair (probability-
  first gating on consensus), and sizing is quarter Kelly on it.
- Sizing reuses the NBA order path's `canary_sizing.kelly_size`
  verbatim (fee-exact fixed point, min lot 4, 50% touch clip),
  with this desk's tighter caps on top: $5/market refuse-only,
  3 entries/night, $15 stake/night, -$10 nightly halt, frozen real
  bankroll $302.47 (`canary_bankroll.json`, shared record with the
  NBA canary).
- `config.py` — the triple lock (NHL_PROP_EXEC_LIVE=1 +
  KALSHI_PROD_QUOTES_ARMED=1 + LIVE.LOCK removed), KILL file.
- `shadow.py` — the runner: pregame only, cycles every 60s,
  enforces the nightly caps in evaluation order, writes
  `candidates.json` (candidate list + refusal funnel) each cycle.
- `reconcile_smoke.py` — read-only account truth via the
  production-readonly client (refuses non-GET at the request
  layer). Build-time result: flat, $302.4684, zero positions,
  zero resting orders.
- `games_2026-11-30.json` — tonight's slate, hand-verified
  (ESPN scoreboard drop times; Kalshi event tickers).

## Families and venues (verified live, Nov 30, 2026)

- Goals: Kalshi series KXNHLGOAL. Saves: KXNHLSAVE.
- Shots on goal: Kalshi lists NO NHL SOG series (catalog checked;
  shot series exist only for World Cup / UCL soccer). SOG runs as
  a panel-only family here — coverage is measured and reported,
  and there is nothing to trade against tonight.

## Run

    bash run_shadow.sh        # fleet entry: nhl-props-canary
    ~/.build1-venv/bin/python -m pytest tests/ -q   # 26 tests
    ~/.build1-venv/bin/python reconcile_smoke.py

Hard stop: 2026-12-01T06:00:00Z (config.HARD_STOP_TS, fleet
registry, and the runner's exit condition all carry it).
