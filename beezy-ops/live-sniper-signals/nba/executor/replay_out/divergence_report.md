# Replay divergence report — Nov 29, 2026 NBA tapes

Desk reference: 8 closed trades (nba_paper_trades.jsonl). Executor parity pass: 6 trades, counters: signals=42 taken=6 fills=6 no_fill_converged=0 net_pnl=$-2.12

## Matched trade-for-trade: 4
- DENTOR home play 401910057603: 20x @50.0c -> TIME_STOP @83.0c pnl $6.05
- LACGS away play 401910059417: 15x @64.0c -> TIME_STOP @61.0c pnl $-0.95
- LACGS away play 401910059442: 18x @55.0c -> TIME_STOP @61.0c pnl $0.46
- LACGS home play 401910059556: 16x @60.0c -> TIME_STOP @42.0c pnl $-3.43

## Diverged: 0

## Desk trades the executor missed: 4
- DENTOR home play 401910057532: 21x @47.0c
- NOPOR away play 401910058577: 14x @67.0c
- DENTOR home play 401910057563: 18x @55.0c
- NOPOR away play 401910058683: 13x @74.0c

## Executor trades the desk did not take: 2
- NOPOR home play 401910058663: 22x @44.0c -> TIME_STOP @26.0c
- DENTOR home play 401910057619: 12x @83.0c -> TIME_STOP @88.0c

## Analyst addendum (executor build, Nov 29, 2026) — cause of every remaining difference

All 42 signals match the desk's signal stream. Touch ask, depth,
wp_pre, wp_post and dwp match the desk's logged values on every
compared signal. Every remaining trade difference traces to ONE root
cause: the anchor.

The executor's anchor rule is textually identical to the desk's
(last pre-tip mid wins). The desk's SIGNAL-TIME anchors for DENTOR
and NOPOR were not the last pre-tip mid:

- NOPOR: every pre-tip snapshot in both Kalshi tapes has mid
  0.825/0.83 (POR home). The desk's signal rows used anchor 54.5
  (home) / 45.5 (away) — an early in-game mid, ingested during the
  desk's startup history pass (live_start 01:00:13Z, ~1h48m after
  NOPOR tipped) before the scoreboard tip row landed in its tail
  order. The desk's own final state file carries the corrected
  0.825/0.175 anchor (a later relaunch re-anchored), which is what
  the executor computes in strict timestamp order.
  - Missed NOPOR 58577 / 58683: with the faithful anchor the away
    fair is 56.48 / 63.28 (desk: 83.48 / 90.28) — not stale, skip.
  - Extra NOPOR 58663: the desk's corrupted anchor made the home
    fair 24.87 (skip); the faithful anchor gives 52.87, stale 8.87c
    — taken. (It lost on the tape: TIME_STOP @26c. The executor
    reports it, it does not hide it.)
- DENTOR: desk signal-time anchor 44.5 vs faithful 43.5 (same
  history-pass mechanism, 1c). Both missed DENTOR takes (57532,
  57563) cleared the staleness gate by 0.74c / 0.44c on the desk's
  anchor and fall 0.26c / 0.56c short on the faithful one.
  - Extra DENTOR 57619 is a cascade: the desk skipped it
    MAX_PER_GAME because it had already taken the two 1c-anchor
    trades; the executor had one DENTOR entry and took it.

The 4 matched trades match on contracts, entry price, exit kind,
exit price and P&L exactly. Net: executor -$2.12 vs desk -$1.92,
fully accounted for by the anchor set above.

Live-config pass (adverse stop, day caps ON): 6 trades, 3 adverse
stops — the live rules change exits exactly as designed; the desk
has no adverse stop, so 2 of the parity-matched trades diverge
there by design, not by defect.

Witness pass: 32 witness_view rows logged; available=0. The
normalized BestBook bank starts 03:39:27Z (archived segment); the
only signal inside the coverage window (LACGS, 03:42:37Z) was
skipped MAX_PER_GAME before the price gates, so no shadow decision
tonight was witness-evaluable. The witness govern/veto/promote
paths are proven by unit tests; the measurement itself needs a
full slate with the witness live from before tip (Nov 30 shadow).
Replay-harness limitation: replay.py reads only the current
normalized tape file, not rotated .gz segments.
