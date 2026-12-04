# RUL-20261129-discretionary-value-frame (Neon, Gemini web app, Nov 29, 2026, ~3:34 PM CT)
Chat: https://gemini.google.com/app/78d55e6e4be3451d ("NFL In-Play Trading Desk Rules")
Context: owner overrode the VALUE bar by direct order for today's late window (ARI + SF discretionary VALUE live, ~$26 each; LAC discretionary already open when the consult was sent, closed +$9.23 at 54c before the ruling arrived). Verbatim response:

(a) "Base Hits and Entropy" vs. Flat VALUE Bar
Verdict: No. Entropy does not create edge; it accelerates loss on a negative-EV signal. FLAG: DO NOT OPEN NEW DISCRETIONARY VALUE POSITIONS TODAY; manage the 3 open trades as a capped exit-only book.
Running many small, independent positions ("entropy") only reduces variance around your true expected value. On a miscalibrated signal, the Law of Large Numbers removes lucky right-tail saves and guarantees convergence to negative round-trip friction. Today's backfill already delivered the empirical verdict: moneyline VALUE closed -57c/contract, with kickoff-minute preview disagreements as the worst cluster, and both Arizona (25c gap) and San Francisco (17c gap) sit squarely inside that cluster.

For "base hits" with profit target G, stop loss L, and round-trip friction F (fees plus spread) to break even, required hit rate is p = (L + F) / (G + L) versus a fair-market martingale baseline of L / (G + L):

- Double-taker example (G = 7c, L = 8c, F = 3.5c): Breakeven requires a 76.7% win rate against a 53.3% random baseline (+23.4 percentage points of pure mean-reversion alpha).
- Taker-in / 0c-maker-out example (G = 7c, L = 8c, F = 1.75c): Breakeven still requires a 65.0% win rate (+11.7 percentage points of alpha).

The "base hits and entropy" framing only changes the VALUE bar if all three numeric conditions hold simultaneously (zero of three hold today):

1. Calibrated prior: Pregame preview MAE against Kalshi closing lines at or below 3.0c across at least 10 games (ideally 30+), OR a hard ban on kickoff-minute gaps (require at least 15 minutes of game clock elapsed and an in-game price move of at least 8.0c from kickoff before VALUE can trigger).
2. Low-friction execution: Passive maker execution on at least one leg so total round-trip friction stays at or below 2.0c (taker-in/taker-out plus 1c spread is 4.0c to 4.5c, which eats base hits alive).
3. Verified mean-reversion edge: Paper backfill over at least 25 closed VALUE trades showing net positive PnL after full fees and a hit rate exceeding (L + F) / (G + L) by at least 5 percentage points.

(b) Maximum Concurrent Discretionary VALUE Exposure and Per-Position Cap
Verdict: Hard cap discretionary VALUE at $76.00 concurrent (frozen at current $75.58 outlay; $0.00 net new capital). If the owner overrides to rotate capital after an existing position closes, cap any replacement trade at $15.00 all-in and keep total concurrent VALUE at or below $75.00.
The automated EVENT executor (+36c/contract in backfill) is the only validated edge in the building; its $120.00 allocation and $40.00 drawdown runway must stay strictly ring-fenced inside the $300.00 pool.

Pool budget breakdown ($300.00 total):

- Automated EVENT executor concurrent cap: $120.00 (40.0%).
- Discretionary VALUE concurrent hard ceiling: $76.00 today (currently $75.58 deployed, 25.2%). Never allow VALUE to breach $76.00 simultaneously.
- Unencumbered cash reserve: $104.42 (34.8%) to absorb drawdown and prevent cross-strategy liquidity blocks.

Per-position cap (remaining window): $15.00 max all-in for any new discretionary VALUE entry if the owner overrides the freeze after a current position closes (down from the ~$25 size taken on AZ/SF).

Scaling / averaging rule: Strictly $0.00 added to Chargers, Arizona, or San Francisco. Zero averaging down on a moving game.

Max concurrent VALUE positions: 3 at current ~$25 sizing (or up to 4 only if total concurrent cost remains at or below $75.00).

(c) Exit Discipline for Discretionary VALUE
Verdict: Do NOT mirror the paper SELL alone. Primary rule: immediate passive limit take-profit at min(50% of entry gap, +7.0c gross) above entry price, paired with a mandatory -7c/-8c hard stop and a 20-minute time stop.
Mirroring the paper SELL (gap below 0.5c or sign flip) is dangerous on uncalibrated priors: if Arizona's true fair is 27c while the paper model prints 53c, the paper SELL will not fire until Arizona is trading at 5c, turning a "base hit" into riding a loser to near-zero. Treat the paper SELL strictly as an early exit accelerator if it fires first, never as permission to hold past your hard stop or time stop.

Apply these exact exit orders to the three live positions immediately (maker net assumes 0c maker fee; subtract ~$0.20 to $0.36 if your tier assesses 0.0175x maker fees):

Position | Size & Entry (All-In) | Passive Take-Profit Limit | Est. Net PnL at Target (Maker / Taker) | Hard Stop (IOC at Bid - 1c) | Est. Net PnL at Stop (Taker)
Chargers YES | 63 @ 36c ($23.68) | 42c (currently ~40c bid) | +$2.78 / +$1.71 | 38c bid (protect green trade) | -$0.78
Arizona YES | 92 @ 27c ($26.10) | 34c (+7c cap; ignore 53c fair) | +$5.18 / +$3.73 | 20c bid (-7c gross) | -$8.73
San Francisco YES | 48 @ 52c ($25.80) | 59c (+7c cap; ignore 67c fair) | +$2.52 / +$1.71 | 44c bid (-8c gross) | -$5.51
Total Book | $75.58 deployed | Passive resting sells | +$10.48 / +$7.15 | Worst-case clean stops | -$15.02

Universal time stop: 20 minutes of wall-clock time from entry (or Q4 15:00, whichever comes first). If mean reversion has not printed within 20 minutes of live snaps, the market is rejecting the prior; flatten via IOC at bid - 1c.

Hard settlement ban: Flat all discretionary VALUE positions no later than Q4 5:00 (zero exceptions, matching the owner's rule).

Chargers immediate management: At 40c bid, Chargers is already net positive (+$0.46 even on a taker exit). Rest the 42c passive sell now, and flatten immediately if bid touches 38c so a green discretionary call never turns into a meaningful loss.

(d) Hard Stops to Cease Discretionary VALUE Entirely Today
Verdict: Shut down discretionary VALUE for the rest of the day on -$20.00 VALUE loss, 2 closed losers out of the current 3, a -$45.00 combined desk drawdown, or any automated EVENT pipe incident.

VALUE Session Kill Switch: -$20.00 combined realized plus unrealized net PnL across discretionary VALUE (separate from the automated EVENT executor's -$40.00 kill). Note that clean stops on all three open positions lose -$15.02 (~-$17.50 with 1c to 2c slippage), so hitting all three stops automatically triggers the shutdown.

2-Strike Cohort Failure Stop: If 2 of the 3 currently open positions close negative (specifically if both kickoff-gap trades, Arizona and San Francisco, lose), cease all new VALUE entries immediately for the day. Two live losses on top of a -57c paper backfill is confirmation of the broken prior.

Combined Desk Drawdown Stop: -$45.00 combined realized plus unrealized net PnL across EVENT plus VALUE together (15% of the $300 pool). At -$45.00 combined, discretionary VALUE flattens and shuts off immediately so the automated EVENT pipe retains capital and focus.

Profit-Protection Ratchet: If discretionary VALUE reaches +$10.00 realized net PnL, move the VALUE stop from -$20.00 up to $0.00 (breakeven lock). If it reaches +$15.00, lock a trailing floor at +$8.00. Do not recycle VALUE profits into bigger size.

Single-Operator Bandwidth Kill: If the automated EVENT executor throws a canary failure, API error, or position mismatch, flatten or halt discretionary VALUE immediately. A one-person desk cannot babysit three manual live tickets while triaging an automated execution engine.

Hard Window & Gap Cutoffs: Zero new VALUE entries on any game with a kickoff-minute preview divergence above 8.0c, and zero new VALUE entries after Q3 5:00 (preserving the 20-minute exit window before Q4 5:00).
