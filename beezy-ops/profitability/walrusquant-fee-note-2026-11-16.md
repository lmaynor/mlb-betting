# WalrusQuant fee post — read Nov 16, 2026

Source: @WalrusQuant (Adam), X post Nov 9, 2026, read read-only via the live browser (no login). Attached cheat-sheet images are from bayesRatings.com; Polymarket figures sourced there from docs.polymarket.com/fees, tiers effective Nov 6, 2026.

## Substance (summary, not a reproduction)
Displayed prediction-market prices are not the all-in cost. Kalshi and Polymarket taker fees follow fee = rate × contracts × price × (1 − price), charged on the trade (win or lose), peaking near 50¢ and rounded per order, so slicing into many small orders pays more. Kalshi general taker rate 0.07 (some markets differ; no settlement fee; selling early can add a second execution fee) — that runs from 6.3% of purchase cost at a 10¢ price to 0.7% at 90¢. Polymarket International sports taker rate 0.05, varies by category. Polymarket US taker rate is volume-tiered on 30-day volume: 0.095 under $10k, 0.085 to $50k, 0.075 to $250k, 0.0695 above; new accounts get 0.0695 for the first 7 days. Resting maker orders pay no fee on Polymarket US; rebates only at high maker volume. Reply-thread color: at 90¢ the fee is ~6% of the winnable 10¢, moving break-even to ~90.6%; flat-% backtest fee assumptions overstate edge in the 30-70¢ zone.

## Why it matters for beezy
- Any taker-side evaluation on Kalshi/Polymarket (AUT-01 venues, the P6 cross-exchange path) must be fee-net with the p(1−p) formula and per-order rounding, not a flat percentage. The AUT-01 design already carries a 1.5% net EV floor; this is the fee schedule that floor has to clear, worst near mid-prices.
- It strengthens the maker-side rationale (NOV-03 on Novig; maker orders pay no fee on Polymarket US) relative to taker harvesting on the exchanges.
- Fold into the profitable-markets paths discussion when the Argon paths ruling lands.
