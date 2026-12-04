# Argon consult: Autopilot — which CLV definition governs the Phase 0 bar?

Date: Nov 15, 2026. Follow-up to RUL-20261115-autopilot-design (the Autopilot design ruling from earlier today). One primary question, one secondary. This is a measurement-design question only; no build is authorized by it.

## What happened since the ruling

Your ruling set the Phase 0 (shadow) pass bar at net CLV >= +1.50% at close, with a hard kill at mean post-fee CLV < 0.0% after >= 150 fills in Phases 1–2. Before writing any Phase 0 code, we ran the pre-build replay you required, and then a full execution backtest (Nov 1–15) under production semantics: first-sighting signals, the executor's own shrunk probabilities, a reconstructed leave-Novig-out consensus, per-book prices from banked raw snapshots at ~5-minute cadence. Volume is not in doubt: 417 first-sighting signals pass the execution gates (NHL 120, NBA 297), cross-validated against the one real executor pass we have banked (Nov 12, reproduced exactly). The full record is aut-01-execution-backtest-2026-11-15.md in our workspace.

## The problem: the bar's verdict flips with the CLV definition

Our house CLV tooling (clv_gate) treats same-book price CLV as the primary definition: the fill price against the closing price at the same book the bet would be placed at (Novig). The backtest measured both definitions on the same simulated fills:

- **Consensus-confirm CLV** (fill vs the closing multi-book consensus fair): clears +1.50% in every eligible market. NHL shots on goal +3.6% to +4.3% (two independent consensus constructions), NBA threes +2.7% to +3.0%, NBA rebounds +1.7% to +2.2%.
- **Same-book price CLV** (fill vs Novig's own closing quote): fails in every market. SOG +0.85% to +1.41%, threes +1.10% to +1.17%, rebounds +0.78% to +1.58%, with medians at or near zero.

The mechanism is visible in the data: Novig's closing quote is sticky. The broader market moves toward our fills by close; Novig's own price mostly does not move at all. So the same fills either beat the close by 2–4% or by ~1%, depending entirely on which close you grade against.

## Why we are not just picking the friendlier number

Two readings are both defensible, and they imply opposite build decisions:

1. **Same-book is the honest measure.** CLV exists to test whether the price you took was wrong. If the venue you actually bet at never moves off its price, perhaps its price was never wrong in the way the consensus believed, or the fills are adversely selected in a way the consensus fair does not capture. Grading against consensus fair would then be grading ourselves against our own model's inputs.
2. **Same-book is broken for a sticky book.** The entire Autopilot thesis is executing against dislocations at exchanges whose quotes update slowly. If Novig's quote is stale by construction, its failure to move toward the fill is the opportunity persisting, not evidence of no edge; the consensus close is the market's verdict on where the price should have been. On this reading, same-book CLV systematically understates the edge of exactly the strategy being tested, and would kill a working executor at the Phase 1 kill bar.

Realized win/loss would arbitrate eventually, but at Phase 0/1 sample sizes it is far too noisy, which is why your design uses CLV as the bar in the first place.

## Questions

1. **Which CLV definition governs the Phase 0 pass bar and the Phase 1–2 kill bar?** Rule one of: (a) same-book price CLV as written; (b) consensus-confirm CLV; (c) a dual bar, in which case name which measure governs the pass, which governs the kill, and the numeric bars for each. If the answer differs by venue type (a true exchange close vs a sticky quote book like Novig), say so and define the split. Restate the affected bars numerically under your ruling.
2. **Secondary: the sample regime.** The NHL half of the eligible stream has existed only since Nov 13, when a book-set change in our capture pipeline first made a 4-book consensus possible (before that, 0 of 5,822 NHL evaluations satisfied the anchor), and 77% of NHL signals still sit at exactly 4 books. Consensus age is also material: requiring the consensus to be <= 15 minutes old at firing cuts NBA signals from 297 to 98 over the same window. Should the Phase 0 volume and CLV bars be evaluated only on the post-Nov-13 regime, and should a consensus-age cap be part of the eligible-signal definition for measurement purposes? Give the cap if so.

Rule decisively with numbers. Where a ruling turns on a fact about Novig's price behavior we have not established (for example, whether its stickiness is uniform or concentrated in low-liquidity markets), name the measurement that would settle it; we are standing up scheduled executor captures and a banked NHL/NBA closing panel now, so the measurement can be added to that capture if you specify it.
