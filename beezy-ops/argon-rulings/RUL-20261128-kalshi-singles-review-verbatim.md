# RUL-20261128 Kalshi singles study design + pilot skeleton review (Neon, Gemini web UI)
# Chat: https://gemini.google.com/app/265c1e46d644da08
# Submitted Nov 28, 2026, ~4:05 PM CT; response returned 4:09 PM CT.
# Packet: study design (census, retrospective lag-ratio join, forward capture,
# shadow Kalshi mapping, paper quoting) + pilot skeleton (resting only, wide
# spreads, pregame window, shard 0). Questions A-D as sent.
# VERBATIM RESPONSE BELOW.

| Question | Verdict | Core Issue |
|---|---|---|
| A. Lag-ratio test | Insufficient / Confounded | Mid/last-trade prices on wide books, threshold mapping error, and timestamp skew create phantom lag; also tests taking, not the maker pilot. |
| B. Paper-fill sim | Systematically Optimistic | Misses toxic sniping at your new penny-improved touch, competitive penny-jumping, and cancel-race latency; Dec 2 is too short to grade PnL. |
| C. Pilot guardrails | Incomplete for Live | Lacks stale-feed kill switches, injury/lineup-window pull triggers, correlated player/game caps, and DNP settlement verification. |
| D. Kill criteria | Hard Gates Required | Kill on negative/flat paper markout, sub-hurdle executable edge vs. live BBO, unmodeled DNP/strike error, thin capacity, or upstream shadow failure. |

## Verdict by Question

### A. Lag-Ratio Measurement

Verdict: Not the right test. Lag ratio on Kalshi's price path will systematically generate false positives for five reasons:

Midpoint and last-trade mirage: On books with spreads of 5c or wider, midpoint and last-trade prices look stale long after the executable bid or ask has moved. A 42c / 52c book with a 44c last print from two hours ago shows a massive lag against a sportsbook move to 50%, even though buying costs 52c plus fees.

Threshold-mapping error: Sportsbook rebounds lines sit at half-integers near 50/50 (e.g., 7.5 or 8.5), while Kalshi KXNBAREB contracts sit at discrete integer steps (e.g., 6+, 8+, 10+). Translating a sportsbook close line into tail probabilities requires a count-distribution model. Any dispersion or skew error in that conversion looks like "Kalshi lag" when Kalshi is simply pricing the tail differently.

Timestamp and simultaneity leakage: Comparing a Kalshi snapshot to an open-to-close path without aligning the exact timestamp of the live sportsbook line conflates two separate questions: whether Kalshi lags the sportsbook, and whether your model beats both markets simultaneously.

Unweighted dead liquidity: Equal-weighting markets lets thin books with 5 contracts at the touch dominate the average lag ratio.

Strategy mismatch: Your retrospective metric pairs lag ratio with hypothetical taking, whereas the pilot skeleton is strictly passive resting quotes. Proving a stale book can be picked off does not prove a resting maker gets benign flow; thin lagging books are often dead until sharp money sweeps them.

What to test instead: Measure executable value at exact matched timestamps using only contemporaneous data—your repriced fair value at time t versus Kalshi's live top-of-book bid/ask (size-weighted) and the concurrent sharp sportsbook line at time t.

### B. Paper-Fill Simulation Honesty

Verdict: Not honest enough to approve live quoting. The simulation is a useful rejection filter (if it loses here, it is dead), but structural upward biases prevent it from proving a resting strategy makes money:

Missing toxic fills at your posted price: Suppose the book is 45c / 55c and you paper-quote 46c. When fair value drops to 44.5c, a sharp trader who ignored 45c will snipe a live 46c bid. Because your quote was never on the live book, no trade prints at 46c—the book simply shifts to 43c / 48c—and your simulator records zero fill on the exact toxic trade that would have bled you live.

Zero competitive reaction: Automated market makers on Kalshi respond to real resting liquidity inside the touch by penny-jumping you or pulling/repricing around you. Paper quoting assumes fictional solo priority for the entire pregame window.

Cancel-race and polling blindness: Polling the book misses intra-interval trade sequencing and completely hides latency sniping. When a starter is ruled out, sharp bots sweep resting quotes in milliseconds; a polling simulator quietly updates fair value on the next tick and assumes you escaped.

Tiny sample and noisy markout benchmark: Forward capture through Dec 2 is only four to five NBA slates. Settlement PnL over four days is pure variance, and markout measured against Kalshi's own wide midpoint (5c+ spread) masks true adverse selection. Markout must be graded against sharp sportsbook de-vigged fair value, not just Kalshi mid.

Uncaptured correlated sweeps: A single injury update hits every threshold for that player and their teammates simultaneously. Per-quote simulation understates tail bleed from correlated multi-contract fills.

### C. Pilot Guardrails and Primary Failure Mode

Verdict: Insufficient for a live pilot. Separating shard 0 from shard 1 and restricting to pregame NBA rebounds are good hygiene, but the skeleton lacks active adverse-selection and operational defenses.

Missing guardrails:

Dead-man's switch / stale-feed cancel: Automatic mass-cancel if your sportsbook odds feed, pricing service, or Kalshi connection lags or drops for even a few seconds.

Injury and lineup-window circuit breakers: T-4h to T-15m covers the official NBA injury report (~5:30 PM ET) and starting lineup releases (~T-30m). You need automatic quote pulls when correlated sportsbook props suspend, game totals/spreads jump rapidly, or lineup news hits.

Per-player and per-game exposure caps + inventory skew: Caps must bind across correlated strikes (e.g., 6+, 8+, 10+ on the same player and teammates in the same game), and getting filled on one side should pause or skew re-quoting rather than letting a sharp repeatedly reload against you.

DNP settlement rule audit: Sportsbooks void player props on 0-minute DNPs. Kalshi player prop contracts can settle NO on DNP depending on series rules. An unpriced DNP rule mismatch turns a questionable player's 50c bid into an instant zero.

Fixed learning-budget sizing: Do not derive live caps from optimistic paper EV. Size the first pilot strictly by maximum tolerable learning loss (small fixed contract counts and hard daily stop-loss).

One-sided vs. two-sided specification: Your proven edge is directional (+5.54% EV vs. close, roughly 2.77c on a 50c contract, or ~2.3c net of the 0.44c maker fee). Resting only on the edge side (passive directional limit orders) carries far less adverse-selection risk than blind two-sided spread capture on a 2.3c edge budget.

Single failure mode that worries me most: A pregame injury or lineup-announcement sweep compounding polling latency and DNP settlement mismatch. Because your active window (T-4h to T-15m) sits directly on top of NBA lineup drops, a starter scratch immediately shifts both that player's and their backup's rebound distributions by 20c to 40c. If your feed or cancel path lags sharp books by even a few seconds, automated takers achieve a 100% fill rate across your entire stack of correlated quotes right as fair value collapses—wiping out weeks of 2.3c expected edge in one second.

### D. Study Results That Should Kill This Route Outright

Kill the Kalshi singles route immediately if any of the following trigger:

Zero or negative markout in the paper sim: Because the paper simulator is strictly optimistic, any average markout below +1.5c per contract (net of fees, measured against sharp sportsbook close) means live adverse selection will bleed. Below +0.5c or negative is an unconditional kill.

No live executable edge after fees and mapping error: If contemporaneous fair value fails to beat Kalshi's live executable quote—or if threshold-conversion error plus DNP risk consumes more than ~1.5c of your ~2.3c net edge budget—there is nothing left to harvest.

Kalshi tracks or leads sharp sportsbooks: If synchronized BBO timestamps show Kalshi KXNBAREB quotes adjust in step with sharp sportsbook moves, your open-to-close signal has no incremental cross-venue advantage over simply betting sportsbooks.

Sub-scale executable capacity: If census plus realistic fill rates yield daily theoretical net EV too small to justify maintaining a dedicated streaming/quoting stack alongside your RFQ combo operation, kill it on engineering ROI.

Upstream 14-day sportsbook shadow fails: Your proven model rests on 204 backtest bets and starts its 14-day paper shadow tonight. If that shadow fails to produce positive closing line value against sharp sportsbooks, kill the Kalshi branch immediately—never port unverified alpha to a thinner venue.

## Required Design Changes Before Treating Study Results as Final

Replace lag ratio with synchronized executable-edge grading.
Log exact synchronized timestamps for Kalshi live BBO (with top-of-book size), Kalshi trade prints, and concurrent sharp sportsbook lines. Grade (a) executable EV vs. sharp sportsbook close and (b) BBO lead/lag—never last-trade or midpoint lag.

Separate passive directional quoting from two-sided market making.
Simulate two distinct books in Step 4: (a) edge-only resting (post only on the side where your close predictor has net positive EV) and (b) two-sided spread capture. Treat them as separate strategies with separate go/no-go grades.

Add an adverse-selection stress test to the paper simulator.
Upgrade forward capture from polling to WebSocket orderbook and trade streaming so cancel latency is measurable. Count a simulated fill not only when a print trades through your price, but also under a pessimistic touch-fill mode whenever the opposing Kalshi quote or sharp sportsbook fair crosses your posted price. Grade markout at T+5m, T+15m, T+60m, and sharp sportsbook close.

Audit Kalshi KXNBAREB settlement rules and strike-conversion error.
Confirm exact DNP/0-minute resolution rules before grading. Backtest your main-line-to-integer-threshold conversion separately on historical NBA box scores and report its calibration error in cents. Exclude Questionable/Doubtful players (and teammates of questionable high-usage starters) from quoting unless DNP probability is explicitly modeled.

Extend the sign-off horizon past Dec 2.
Use Dec 2 strictly for the census, pipeline verification, and early kill checks. Do not treat study results as final—or enable shard 0—until (a) the 14-day NBA rebounds sportsbook paper shadow passes its validation gates and (b) forward Kalshi quoting clears a minimum sample threshold (at least 10 to 14 slates or 100+ simulated fills across distinct games).

Bake operational circuit breakers into the pilot skeleton now.
Before owner sign-off, specify hard values for: stale-feed auto-cancel timeout, sportsbook-suspension quote pull, per-player and per-game correlated risk caps, post-fill cooldown/skew, and an intraday markout stop-loss tied to a fixed learning budget rather than paper EV.

Want me to draft the exact metrics schema and circuit-breaker thresholds for the revised study and pilot config?
