# Game-Line Canary — Build Report (Nov 30, 2026)

## Owner override

This lane exists on Luc's explicit override, given Nov 30, 2026 at
5:55 PM CT by card tap and message: "Override: build a bounded live
game-line canary tonight." He was told the risks in plain language
first (new code on live money the night it is written; the game-line
lane's planned canary was Dec 10–11 per RUL-20261130). The override
supersedes that ruling's sequencing for this lane only. The deal
attached to the approval: micro caps, pregame only, and the first
candidates are shown to the owner before anything submits. This
build was NOT armed and NOTHING was submitted.

## What was built

`~/workspace/beezy/live-sniper-signals/nba/game_line_canary/`

- `config.py` — triple lock (env `GLC_EXEC_LIVE=1` + env
  `KALSHI_PROD_QUOTES_ARMED=1` + `LIVE.LOCK` absent), KILL file,
  caps, hard stop 2026-12-01T06:00:00Z (no submission after,
  regardless of locks), paths.
- `panel.py` — BestBook moneyline panel from the normalized witness
  tape: latest per (game, book, side), POWER devig imported from the
  prop desk's verification layer (no second devig), Kalshi excluded
  at build, overround >7.5% dropped, median across surviving books
  (no adopted moneyline weight set exists; the panel-fair
  tier-weighted median is recorded as a cross-check only). Side
  convention mirrors the desk tape: "yes" = away win.
- `gate.py` — the full verification gate, mirroring
  `verification.verify_candidate`: hard stop, KILL, night halt,
  entries cap, market status, 5-minute tip window, feed heartbeat
  (<=5.0s, zero disconnects in 60s, from the desk's feed_health),
  panel K>=4 two-sided books, IQR dispersion <=4.0c, steam abort
  (panel moved >=2.0c against the side in 60s), synchronous REST
  book recheck (quote age, ask drift <=1.0c from the tape candidate
  ask — a missing tape touch fails this check closed, exactly as in
  the desk's layer), spread <=4.0c, depth at ask >=$10 from the
  Kalshi book, sizing, and the edge floor
  p_panel − ask − exact fee >= +2.5c with the venue's own taker-fee
  function (ceil(0.07·C·P·(1−P)) economics).
- `sizing.py` — fee-exact quarter Kelly on p_panel against the
  frozen bankroll $302.47 (the verification lane's
  `order_path/canary_bankroll.json`). Caps REFUSE rather than trim:
  $5 max stake per market, 3 entries tonight, $15 max total stake,
  −$10 night halt, order <=50% of resting touch. Every refusal
  carries its reason and the would-be size.
- `venue.py` — production Kalshi client via the NBA executor's
  venue builder (Secret Manager keys, memory only; the executor's
  venue/fills modules are loaded by file path, unmodified).
  Reconcile is read-only and passes only on zero positions and zero
  resting orders. `submit_entry` (arming-time only) re-checks all
  locks, KILL, hard stop, and a fresh clean reconcile before an IOC
  buy-YES at the verified ask, then reads fills back from the venue.
- `canary.py` — driver. Modes: `scan` (one dry pass), `watch`
  (dry passes every 180s until the hard stop; the fleet launch
  mode; cannot submit), `live` (requires all locks turned AND
  `--mode live`), `reconcile` (read-only smoke). Every gate
  snapshot is appended to the immutable audit log.
- `auditlog.py` — append-only audit (append + fsync), atomic state
  file. (Named auditlog, not ledger: the sibling order_path package
  has its own ledger.py and the desk's import chain reorders
  sys.path mid-import; same reason the executor modules load by
  path and `mlb` is pinned to mlb-betting-combined by import order.)
- `run_game_line_canary.sh` — flock-guarded watch-mode launcher.
- Fleet: registered as `nba-game-line-canary` in
  `~/workspace/beezy/fleet/registry.json`, hard stop
  2026-12-01T06:00:00Z, watch mode only.

## Tests

18/18 unit tests pass (`tests/test_canary.py`, run under
~/.build1-venv): lock truth table (all combinations + shipped
LIVE.LOCK present), hard stop, exact fee values, Kelly happy path
(8 contracts / $4.00 at p=0.545, ask=0.50), REFUSED_CAP_5,
REFUSED_SLATE_STAKE, NO_EDGE, touch clip and clip-below-min, panel
pairing/devig/overround-drop/symmetry, gate verified pass, and
every gate abort (hard stop, night halt, entries cap, market
status, tip window, heartbeat, disconnects, panel books,
dispersion, panel history, steam, ask drift, spread, depth, EV
floor, cap passthrough).

## Reconcile smoke (live, read-only)

PASSED at 2026-12-01T00:07Z: `{"ok": true, "balance_dollars":
"302.4684", "positions": {}, "resting_orders": []}` — the account
is flat at exactly the expected balance.

## Dry-run scans, Nov 30 (locked mode)

Three passes (00:09Z, 00:12Z, 00:16Z). Two build defects were found
and fixed during the scans: the ESPN schedule window missed the ET
slate after midnight UTC (now spans yesterday to +2 days), and the
moneyline panel needed a larger, streamed tape tail (moneyline
rows are ~1/1000 of the normalized tape; the desk's 48 MB tail
holds almost none).

Final pass (00:16Z), 5 eligible games, 10 team markets:

- ABORT_PANEL_BOOKS ×6 — BOSDAL (1 one-sided book), LALHOU (2
  books), OKCBKN (2 books). The witness tape's moneyline coverage
  is genuinely sparse tonight: most books emit a moneyline row only
  occasionally, many one-sided.
- ABORT_ASK_DRIFT ×4 — SASMIL (5 books) and NOPSAC (7 books)
  passed the panel, dispersion, and steam checks and the REST book
  was live, but the fastml tape held no current touch for those
  tickers to anchor the candidate ask, so the mirrored drift check
  failed closed.
- ABORT_TIP_WINDOW ×4 in the first pass (WASCHA, DENDET had
  tipped) — correct exclusions.

**No verified candidates.** And the near-misses would not have
cleared on price anyway: on the four markets that reached the REST
recheck, the Kalshi ask sat on the panel consensus (SAS fair
0.7615 vs ask 0.76; MIL 0.2385 vs 0.25; NOP 0.5523 vs 0.54; SAC
0.4477 vs 0.47), so the edge after the exact fee is zero or
negative on every one — under the +2.5c floor before any other
check. The watch-mode fleet entry keeps scanning and audit-logging
until the 06:00Z hard stop; any candidate that verifies will be in
`canary_audit.jsonl`, still unsubmitted.

## Arming procedure (owner step, NOT taken)

1. Review the candidate list above (the deal: candidates first).
2. Confirm the account is still flat: `canary.py --mode reconcile`
   must print ok=true at $302.4684.
3. In the launch environment, in this order:
   a. `export GLC_EXEC_LIVE=1`
   b. `export KALSHI_PROD_QUOTES_ARMED=1` (the production client's
      own arm env, shared with the other Kalshi lanes)
   c. `rm ~/workspace/beezy/live-sniper-signals/nba/game_line_canary/LIVE.LOCK`
   d. Launch `canary.py --mode live` (NOT the fleet watch script).
4. Disarm at any time: recreate `LIVE.LOCK`, or drop a `KILL`
   file in the package dir (checked before every submission), or
   let the 2026-12-01T06:00:00Z hard stop pass — after it, no lock
   combination can submit.

## Registry

WORKSTREAMS.md row OPS-25 (nba-game-line-canary), marked OWNER
OVERRIDE Nov 30.
