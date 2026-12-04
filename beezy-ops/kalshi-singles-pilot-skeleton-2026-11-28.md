# Kalshi singles live pilot — SKELETON (Nov 28, 2026)

Status: prepared at the owner's direction ("do it all", Nov 28,
16:03 CT). This is a skeleton, not a proposal. The proposal with
numbers is drafted only after the study grades (see the horizon rule
in the study brief, Neon amendment N4), gets its own Neon pass, and
is enabled only on the owner's confirmation with caps and the shard 0
funding amount in front of him. No orders, quotes, or transfers
before that confirmation.

## Shape
- Venue/surface: Kalshi singles, NBA rebounds (KXNBAREB) first;
  other systems only as the study's verdicts admit them.
- Style: EDGE-SIDE resting quotes only (passive directional limit
  orders on the side where the model has net positive EV). Two-sided
  spread capture is a separate strategy with its own grade; it is
  NOT part of the first pilot unless its paper book clears the same
  bars on its own.
- Window: pregame only, T-4h to T-15m. Spreads >= 5c only.
- Funds: Kalshi shard 0 (singles), strictly separate from the RFQ
  combo bankroll on shard 1 ($271.3163). Funding amount: TO BE NAMED
  in the proposal, sized by maximum tolerable learning loss (fixed
  learning budget), never derived from paper EV.

## Guardrails (Neon RUL-20261128-kalshi-singles-review, binding;
## hard values to be filled in the proposal)
- Stale-feed dead-man's switch: automatic mass-cancel if the
  sportsbook feed, pricing path, or Kalshi connection lags beyond a
  set timeout (seconds; value TBD in proposal).
- Injury/lineup circuit breakers: automatic quote pulls when
  correlated sportsbook props suspend, game totals/spreads jump, or
  lineup news lands; the window sits on the NBA injury report and
  T-30m lineup releases by design, so this is the primary defense.
- Correlated caps: per-player and per-game exposure caps binding
  across all strikes on a player and their teammates; a fill pauses
  or skews re-quoting on that name rather than letting a counterparty
  reload.
- DNP rule: quoting excludes Questionable/Doubtful players unless
  DNP probability is explicitly priced (per the study's settlement
  audit, amendment N3).
- Stop: hard daily stop-loss tied to the learning budget, plus an
  intraday markout stop; post-fill cooldown per name.
- Kill gates from the study (amendment N5) remain live during the
  pilot: breaching one ends the pilot, not just the day.

## Open items for the proposal
- Per-quote cap, aggregate cap, daily stop (dollars, from the study's
  capacity read and the learning budget).
- Shard 0 funding transfer amount (shard 1 -> shard 0 or fresh
  deposit; owner's confirmation names it).
- Neon review pass on the full proposal before it is put to the
  owner as final.
