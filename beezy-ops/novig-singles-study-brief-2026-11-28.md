# Novig Singles Study — Brief (Nov 28, 2026)

Owner direction: Luc, Nov 28, 2026, 18:07 CT ("Dispatch both
tonight"). This extends the Kalshi singles study (verdicts at
~/workspace/beezy/kalshi-singles-study-verdicts.md) to Novig, the
venue with 0c maker fees and proven clean fills (NOV-03: 31/31).
Same question as Kalshi, same Neon-hardened method
(RUL-20261128-kalshi-singles-review amendments N1-N6 apply in full):
where do Novig's prices sit versus the sportsbook close, and does
resting a quote on Novig singles make or bleed?

## Scope
- Rebounds first (NBA, STACK+E fires and the close predictor), then
  every other system we run that maps to a Novig single market:
  the other 9 NBA close-predictor families, the served MOD-02
  outcome blend where it covers a family, NHL saves, NFL prop
  families (noting the served NFL board's current state), NHL SOG
  (the refused taker cell; maker side only, as evidence).
- Novig market data via the repo client (ev/novig/client.py, public
  catalog, read-only) with the declared agent User-Agent. Paper
  sandbox only for any order-shaped simulation; production trading
  is refused by the client and stays refused. NO live orders.

## Work
1. CENSUS: Novig singles per in-scope system: existence, strikes vs
   sportsbook lines, live bid/ask, spread distribution, depth at
   touch, two-sided share. Compare directly against the Kalshi
   census numbers (same table shape).
2. SYNCHRONIZED EXECUTABLE EDGE (N1): at matched timestamps, our
   repriced fair value vs Novig's live top-of-book (size-weighted)
   and the concurrent sharp sportsbook line. Grade executable EV
   vs the sharp close for taking (net of Novig's taker fee at the
   market's own coefficient) and BBO lead/lag vs the sharps. No
   midpoint or last-trade grading.
3. PAPER QUOTING (N2): two books, graded separately: (a) edge-only
   resting, (b) two-sided spread capture; 1c inside the touch on
   spreads >= 5c (report the >= 5c capacity share explicitly; if
   Novig's capacity is structurally larger than Kalshi's ~3-5%,
   quantify it). Fills counted under trade-through AND pessimistic
   touch-fill rules; markout vs sharp de-vigged fair at +5m, +15m,
   +60m, and close, net of fees (maker fee 0c; state the maker
   credit where the market carries one). Forward capture through
   Dec 2, 2026 alongside the Kalshi capture, streaming where the
   API allows, polling interval stamped on every grade if polled.
4. SETTLEMENT AUDIT (N3): Novig's DNP / void rules per market type
   from its own docs/API fields (the catalog carries a voids field;
   record it), and the same strike-conversion calibration used in
   the Kalshi audit where Novig strikes differ from sportsbook
   lines. Questionable/Doubtful players excluded from quoting.
5. VERDICT MEMO at ~/workspace/beezy/novig-singles-study-verdicts.md:
   per system: candidate for a maker shadow / dead / needs more
   data, with the N5 kill gates scored (markout < +0.5c kill,
   < +1.5c presumptive kill; tracking/leading sharps; capacity).
   Plain language first. Horizon (N4): Dec 2 is census + early kill
   checks; nothing is final until the 14-day Rebounds shadow passes
   and paper quoting reaches >= 10 slates or >= 100 simulated fills.

## Constraints
- Standalone workspace: ~/workspace/beezy/novig-singles-study/.
  Read ~/workspace/mlb-betting-modeling artifacts read-only; do not
  modify the modeling worktree (the Kelly build is active there).
- Read-only against Novig production data; paper sandbox for any
  order simulation. No live orders, no production enablement, no
  credential changes (the live key ID is corrupt; do not touch it;
  this study must not need it).
