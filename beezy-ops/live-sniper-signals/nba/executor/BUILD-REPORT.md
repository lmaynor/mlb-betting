# NBA Executor — Build Report (Nov 29, 2026)

## Bottom line

The executor is built, tested, and dark. It runs shadow mode today
against the live tapes with the BestBook witness governing shadow
decisions; it cannot submit an order in its shipped state (live mode
refuses with exit 2 — verified). Nothing about this build moves the
existing schedule: Gate 0 (Dec 1), paper shadow (Dec 5–9), and the
micro-live canary (Dec 10–11) all stand as planned, and the executor
is the natural vehicle for the Dec 5–9 shadow. One finding from the
replay matters for the Gate 0 read — see "Replay finding" below.

## What is ready

- Full executor in `~/workspace/beezy/live-sniper-signals/nba/executor/`:
  engine (desk-mirror decisions), fair interface (desk Stern now;
  learned-WP adapter point stubbed for the Dec 2–4 engine build),
  tape backend (shadow) and live backend (IOC orders, venue-truth
  reconciliation), strict fills parser, geo-block retry, kill
  switch, day caps, canary sizing, flock supervisor (manual start).
- Live lock: `NBA_EXEC_LIVE=1` AND `KALSHI_PROD_QUOTES_ARMED=1` AND
  `LIVE.LOCK` removed — all three required; shipped state has the
  lock present and no env vars. Verified: `--mode live` prints the
  refusal and exits 2 without constructing a client.
- 40 unit tests, all passing: fee/sizing values pinned to the desk's
  8 booked trades; fills-parser regression on a venue-shape payload
  (recovers the ARI 92 @ 20c and SF 48 @ 59c fills the babysitter
  zeroed; raises on malformed fills); the lock truth table; engine
  gates (PRICE_BAND / DEPTH / NOT_STALE / NO_BOOK / NO_ANCHOR /
  FILL_PENDING / POSITION_OPEN / MAX_PER_GAME / DAY_CAP), time stop,
  adverse stop (live config only), settlement, NO_FILL_CONVERGED;
  witness veto / promote / stale-does-not-govern.
- Shadow smoke run (Nov 30, 04:09Z, 25s): witness attached from the
  normalized tape, advisory read-only account read returned balance
  $302.4684 and no open positions on covered tickers (matches the
  known flat state), clean hard-stop exit, state + summary written.
- Replay vs the paper desk on tonight's tapes: all 42 signals match;
  4 of 8 desk trades match trade-for-trade exactly (contracts,
  prices, exit kind, P&L); 0 unexplained divergences. Full report:
  `replay_out/divergence_report.md` (with analyst addendum).
- Fleet registry: the executor is deliberately NOT registered (the
  registry has no manual-only flag; a watchdog must never relaunch a
  live-money executor). Documented in README.

## Replay finding the Gate 0 read should carry

The 6 non-matching trades all trace to one root cause, and it is a
desk artifact, not an executor defect: the desk's signal-time
anchors for DENTOR and NOPOR were not the last pre-tip mid. NOPOR's
desk anchor (54.5 home) was an early in-game mid ingested during the
desk's startup history pass before the scoreboard tip row landed;
every pre-tip snapshot in both tapes is 82.5, which is also the
anchor in the desk's own final state file. Consequences for the
desk's night as evidence: both NOPOR takes were priced off a
corrupted anchor, and both marginal DENTOR takes cleared the
staleness gate by <0.75c only on a 1c-high anchor. The desk's
−$1.92 net stands as booked, but the Stage 0 memo should not treat
the 8 trades as 8 clean rule-faithful samples. The executor's strict
timestamp ordering removes this failure class.

## What the Nov 30 shadow run needs

1. A hand-checked games file in desk GAMES schema (gid → code, ev,
   home, away Kalshi suffixes) for the Nov 30 slate. It must be
   hand-checked: ESPN team codes differ from Kalshi ticker suffixes
   (e.g. ATLNY → NYK), and a home/away flip would trade the wrong
   side. Auto-discovery was rejected for exactly this reason.
2. The capture stack running (ESPN + Kalshi pollers) and the
   BestBook normalized tape live — both already fleet-supervised.
3. Start: `NBA_EXEC_GAMES_FILE=<file> ./run_executor.sh` (shadow is
   the default). The witness governs shadow decisions from the first
   signal; tonight's replay had zero witness-evaluable decisions
   (BestBook bank started 03:39Z, after 41 of 42 signals), so Nov 30
   is the first real witness measurement: how many Kalshi decisions
   the faster feed actually changes.

## What remains before a canary (Dec 10–11)

- Gate 0 verdict (Dec 1) — unchanged dependency; the executor does
  not weaken it. If anything, the replay finding argues the Gate 0
  audit should grade staleness against rule-faithful anchors.
- The Dec 2–4 engine build still owns the learned-WP streaming
  adapter (`LearnedWPFair.evaluate` raises until then). The canary
  can run on the anchored-Stern fair if the owner accepts it, but
  the WP backtest graded Stern worst-in-band — canary fair choice
  is an owner/Neon call, not settled by this build.
- The Dec 5–9 paper shadow should run THIS executor in shadow mode
  (it is the desk's logic plus the live risk rules in shadow form),
  so the canary week is a mode flip, not a new code path.
- Live-mode code paths (order submission, geo-retry, reconcile
  halts) are unit-covered at the parser/lock level and built on the
  proven production client, but by design they have never submitted
  a real order. The canary's first trade is canary-sized (3
  contracts) for exactly this reason; expect the first live session
  to be supervised, with the KILL file ready.
- Known minor items: replay.py reads only the current BestBook
  normalized tape file, not rotated .gz segments (replay harness
  only; the live runner tails the live file). No impact on shadow
  or live runs.

## Hard-constraint compliance

No real order was placed; `LIVE.LOCK` was created and never removed;
no live env var was set anywhere persistent (the smoke/refusal runs
set none); no API key (Kalshi or BestBook) was written to disk, logs,
or this report — keys were loaded from Secret Manager in memory by
the venue code's own read path during the shadow smoke run's
read-only account check.
