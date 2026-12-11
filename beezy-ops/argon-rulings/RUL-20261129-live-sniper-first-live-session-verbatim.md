# RUL-20261129 live sniper first live session (Neon, Gemini web UI, Nov 29, 2026)
Consult run 2:59-3:07 PM CT, Environment 2, model "Deeper analysis - Neon, High".
Chat: "NFL In-Play Trading Desk Rules", https://gemini.google.com/app/78d55e6e4be3451d
Verbatim response below.

---

1. Class Scope (EVENT vs. VALUE)
Verdict: EVENT only. FLAG: DO NOT TRADE VALUE THIS SESSION.
A 21c divergence from a liquid pregame market is almost certainly model error, not edge. Trading VALUE before the calibration check returns means paying 2.5c to 3.5c in round-trip friction to systematically buy your own bad prior.

- Active class today: EVENT only (verified scoring plays and turnovers).
- Critical EVENT prerequisite (see Q7): Confirm EVENT calculates post-play fair as a market-anchored delta ( pre_event_mid + delta_WP ), not from the uncalibrated pregame preview.
- VALUE re-admission gate:
  1. Complete the pregame calibration check across at least 10 games (ideally 30+): Mean Absolute Error (MAE) vs. Kalshi closing pregame line ≤ 3.0c, mean signed bias within ±1.5c, and zero games with unexplained divergence > 8.0c.
  2. Paper-trade at least 25 closed VALUE trades across ≥ 10 games showing positive net PnL after full round-trip taker fees plus 1.0c slippage, with entry Brier score beating Kalshi market price.
  3. Raise VALUE's entry threshold from single_fee + 1.0c to round_trip_taker_fee + 3.0c (about 6.0c to 6.5c at mid prices). Entering at single_fee + 1.0c is negative EV if you cross the spread to exit.

2. Sizing Inside the $100 Pool
Verdict: Cap total concurrent open outlay at $60 across the 3 games ($15 standard trade, $25 high-edge soft guide per game, $35 hard ceiling after reallocation), max 1 position per game.

- Total bankroll: $100.00.
- Hard cash reserve: $40.00 unencumbered at all times (max $60.00 total open cost including entry fees across all games).
- Standard per-trade max cost (net edge 3.0c to 5.9c after round-trip taker fees): $15.00 all-in (roughly 25 contracts at 60c, 17 at 85c).
- Tier-2 per-trade max cost / Per-game soft guide (net edge ≥ 6.0c): $25.00 all-in (roughly 40 contracts at 60c, 29 at 85c).
- Per-game hard ceiling (post-reallocation only, see Q6): $35.00 single-position outlay.
- Concurrent positions: Max 3 total across the slate, max 1 per game+market. Strictly zero averaging down or adding to a losing position.
- Per-game entry frequency cap: Max 4 round-trip entries per game to guard against event-feed loops.

Because your edge is latency, not conviction, position size should scale with edge, not confidence. A 12.7c gross gap (88.7c - 76c) is Tier-2; a 5c gap is standard. Do not size up a 5c gap to $25 because you 'feel good' about the game — the fee math does not support it.

3. Profit Protection and Profit Recycling
Verdict: Exit-at-fair is NOT sufficient; code a 4-part exit rule and bank 100% of profits.

- Entry edge floor: Fire only if fair - ask >= entry_taker_fee + exit_taker_fee + 2.5c (roughly 5.0c to 6.0c gross gap at mid prices, 4.5c near 80c).
- Exit Rule 1 (Immediate passive maker take-profit): Immediately on entry fill, rest a passive limit sell at min(fair_at_entry - 1.5c, entry_price + 0.65 * initial_gross_gap), floored at entry_price + entry_taker_fee + 1.0c.
- Exit Rule 2 (Dynamic convergence taker exit): Continuously recompute fair_now. If bid >= fair_now - 1.0c, OR fair_now - mid < 0.5c, OR edge flips sign, cancel the resting sell and exit via IOC taker limit at bid - 1.0c. Do not fight for the last 1.0c of convergence into the next snap.
- Exit Rule 3 (Time / next-snap stop): Latency edge is a stale-book arb, not a directional hold. If still open 120 seconds after entry, or at the next verified snap/play (whichever comes first), exit via taker IOC limit at bid - 1.0c. Do not hold into the next play hoping for more convergence — the next play reprices fair and can erase the edge.
- Exit Rule 4 (Adverse / review emergency stop): Flatten immediately via IOC limit at bid - 2.0c if (a) bid <= entry_price - 8.0c for 2 consecutive ticks (3 seconds), OR (b) the feed flags a penalty on the scoring play, a booth review, or an injury to a tracked starter.
- Partial profits: None. At 17 to 40 contracts, splitting exits adds state-machine bug risk on Day 1 for ~$0.50 of theoretical benefit. Take the full exit at the first trigger.
- Profit recycling: 0% recycled. Lock 100% of realized profits out of the risk denominator. Base sizing stays on the original $100 pool for the whole session; do not let a $10 early win justify a $35 trade. Profits are banked, not compounded, on a first live day.

4. Session Kill Switches
Verdict: Hard stop at -$20.00 session loss, -$12.00 per-game loss, a dynamic profit-protection ratchet, and fail-closed operational stops.

- Session hard loss limit: -$20.00 (realized + unrealized net of fees). Cancels all orders, flattens all open positions at market, and ends trading for the day. No re-entry after hitting it.
- Session profit-protection ratchet:
  - At +$15.00 realized net PnL, raise the session stop from -$20.00 to $0.00 (breakeven lock).
  - At +$30.00 realized net PnL, lock a trailing floor at 50% of peak realized PnL (e.g., stop the day if PnL falls back to +$15.00 after peaking at +$30.00).
- Per-game loss limit: -$12.00 (realized + unrealized). Flattens and bans that game for the rest of the session. A -$12 game loss is 60% of your -$20 session budget — one bad game cannot be chased.
- Consecutive-loss pause: 2 consecutive losers in one game halts that game; 3 consecutive losers across the slate halts the session for 30 minutes of manual review before any re-entry.
- Operational kill switches (immediate fail-closed entry freeze):
  - Kalshi API error (5xx) or order/cancel timeout > 5.0 seconds: freeze entries and verify positions manually in Kalshi UI.
  - Position reconciliation mismatch between local state and Kalshi /portfolio/positions (poll every 10s and pre-entry): immediate hard halt.
  - Data-feed latency > 3.0 seconds or missed heartbeat > 5.0 seconds: freeze entries.
  - Duplicate-order guard: > 1 entry submitted for the same event_id or > 2 orders in 30 seconds on the same ticker triggers hard kill.
  - Slippage breach: entry fill worse than signal_ask by > 2.0c on 2 trades halts trading for latency inspection.

5. First-Trade Pipe Proof
Verdict: Run a 1-contract pre-kickoff plumbing test, then a 3-contract live EVENT canary. Full size unlocks only after the canary closes clean.

- Stage A (Pre-kickoff plumbing smoke test, non-signal): Buy 1 contract (outlay ≤ $0.85) on any liquid market, confirm fill, verify Kalshi API position = 1, sell 1 contract at bid, confirm Kalshi API position = 0, and confirm round-trip loss ≤ $0.05 in spread/fees). If this fails or is skipped, do not trade today.
- Stage B (First live EVENT canary): 3 contracts (max outlay $2.55 at 85c). Full $15 to $25 sizing unlocks only after ALL of these pass on the canary:
  - Signal-to-ACK latency: ≤ 1,500 ms from event detection to Kalshi order acknowledgment.
  - Entry slippage: fill_price <= signal_ask + 1.0c (enforced via IOC limit order capped at signal_ask + 1.0c).
  - Exit integrity: Exit executes via coded rule and returns Kalshi API position to exactly 0 contracts.
  - Orphan check: Open orders for that ticker = 0 post-exit.
  - Accounting reconciliation: Local net PnL matches Kalshi cash balance delta within $0.01.

6. Reallocation Mechanics
Verdict: Release inactive games formally at Q4 15:00 (start of Q4) or earlier on blowout / freeze, and raise the remaining games' ceiling to $35 only if you are not in drawdown.

- Formal game release triggers (mark game INACTIVE when any condition hits):
  - Clock: Game reaches Q4 15:00 with 0 live entries, OR reaches Q4 5:00 (hard entry cutoff).
  - Blowout: Market mid sits < 12c or > 88c continuously for 5 minutes in the 2nd half (win-prob deltas shrink below fee hurdles).
  - External freeze: Starter injury freeze or game final whistle.
- Allocation effect: Because you run one pool ($60 max concurrent open), standard $15/$25 sizing is already flexible — you do not need to 'move' dollars. On release, the remaining active games' per-game ceiling rises from $25.00 to $35.00 (Tier-2, ≥ 6.0c net edge only), still capped at $60.00 total open outlay across the slate.
- Conditions blocking reallocation (keep ceiling locked at $25.00):
  - Negative session PnL: Realized + unrealized session PnL < $0.00. Never increase concentration in drawdown.
  - Loss-stop release: If a game went INACTIVE because it hit its -$12.00 per-game loss stop, do NOT raise limits on the other games.
  - Thin book: Resting depth at the entry touch is < 5 × your target order size (e.g., < 225 contracts for a $35 order at 75c).
  - Latency degradation: Any recent order ACK > 1,500 ms or feed lag warning.

7. Pre-Flight Desk Requirements and Additional No-Trade Flags
Verdict: Enforce two conditional DO NOT TRADE flags, IOC-only entries, a 4-second penalty buffer, and a hard OT ban.

- FLAG 1 (DO NOT TRADE THE 10-MINUTE KICKOFF GAME AT FULL SIZE): If the execution pipe is still being worked on at kickoff, that game is canary-only (3 contracts max, Stage B rules) or skipped entirely. Do not let a kickoff deadline force you to trade on an unproven pipe. The 30-minute game is your first real game if the pipe is not proven by then.
- FLAG 2 (DO NOT TRADE EVENT THIS SESSION IF UNANCHORED): If your EVENT model computes post-play fair using the uncalibrated pregame preview as its anchor, do not trade EVENT either. The verified anchor must be: fair_post = kalshi_mid_pre_event + (WP_post - WP_pre). If you cannot confirm that formula is what is live, the session is a no-trade.
- IOC entries only (zero resting buys): Submit every entry as an IOC (Immediate-or-Cancel) limit order at signal_ask + 1.0c. Never leave a GTC resting buy order on the book; if the book reprices away before you arrive, a resting buy becomes an adverse fill.
- Penalty / scoring-review buffer: NFL TDs and turnovers are frequently negated by flags thrown on the play. Wait for a verified no_flag / XP-ready state). On a book that stayed stale 85+ seconds today, burning 4 seconds to avoid an instant -76c reversal is cheap insurance.
- Price bounds and spread filter: Trade only contracts priced between 15c and 88c, with bid-ask spread ≤ 3.0c at signal time. Outside 15c to 88c, fee drag and tail reversal asymmetry break the strategy.
- In-progress games, halftime, and overtime:
  - In-progress cold start: Allowed only after ingesting ≥ 2 consecutive clean plays with verified clock/down-and-distance sync and > 5:00 left in Q4.
  - Halftime: No new entries during halftime; flatten any open position at least 30 seconds before Q2 0:00.
  - Overtime: Hard ban on OT entries, consistent with the Q4 5:00 rule. Flatten any open position before Q4 0:00.
- Cross-game correlation: NFL games are statistically near-independent, so your real correlation risk across the 3 games is execution/operational (one bad feed, one API bug, one fat-finger kills all 3), not market correlation. The $60 total concurrent cap is your correlation control. Do not run 3 simultaneous $25 trades even if 3 signals fire at once.
