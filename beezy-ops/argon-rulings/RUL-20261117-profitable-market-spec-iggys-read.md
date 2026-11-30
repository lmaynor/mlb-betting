# Iggy's close read: the "Profitable Market Diagnosis and Path Audit" conversation

Read Nov 18, 2026, from the verbatim archive (RUL-20261117-profitable-market-conversation-verbatim.md) and the compiled spec (RUL-20261117-profitable-market-spec-verbatim.md, RUL-20261117-profitable-market-spec). The point of this memo: what Luc's pushback in that conversation teaches about how Argon goes wrong, what the project is actually for, and what changes in how I work.

## (a) Where Argon claimed without a basis, and how Luc corrected him

**The parlay dismissal.** Argon treated parlays as structurally bad because of compounded hold. Luc's correction: when the legs are genuinely +EV and independent, the edges compound multiplicatively too; the hold argument describes how retail books price pre-built parlays, not the math of a parlay built from real edges. Argon conceded he had conflated retail parlay pricing with parlay math. The failure shape: a true-sounding general rule applied where its premise does not hold.

**The one-sided reading of LAD-05.** Argon read the milestone result as a dead surface. Luc's correction: on a two-sided venue, proving that buying YES loses mathematically is the same measurement as proving that laying NO wins. The test had only ever been run from one side. Argon rebuilt the conclusion as a taker engine (the tail NO layer) instead of a kill.

**The over-generalized pickoff lesson.** Argon carried the Kalshi resting-seat kill across venues as a general verdict on making. Luc's correction: that kill was instrument-specific. Novig's wide-spread, Q=0 case is a different situation. Argon's concession produced the three conditions that actually decide whether a resting quote survives: queue position, a post-lineup/news shield, and a wide spread. The failure shape: a verdict earned in one set of mechanics exported to a venue where the mechanics differ.

**Futures judged by research speed.** Argon downgraded futures because the research loop is slow. Luc's correction: a futures position is a tradable swing position, judged on return on capital over its life, not a daily engine judged on iteration speed. Argon conceded he had conflated iteration speed with return on capital.

**Unsourced figures.** Across the conversation Argon introduced confident numbers that were not in Luc's packet and had no source behind them: a +12.5c/contract RFQ figure, a +8.0pp Kalshi futures dislocation, and a "169,000+ tickets" claim. None of them survived being asked where they came from. This is the pattern to catch in future consults: Argon's reasoning structure is usually sound, but his specific numbers can be invented, and they arrive with the same confidence as the sourced ones.

## (b) What Luc's side of the conversation establishes about goals and purpose

- **Grade at the moment a price is actually available, not at close.** Point-in-time value is the standard: what could we really have bet, at what price, when the signal fired. Closing-line value is a diagnostic, not the verdict. A strategy that only looks good against the close may never have been executable.
- **Never evaluate on an unmasked population.** Structural zeros (the Drummond 50 problem: players who cannot reach a rung no matter what the price says) poison every aggregate they sit in. Mask first, then measure; an unmasked average is not evidence about anything.
- **Every one-sided result has a tradable other side on an exchange.** A surface is never killed from a one-sided test. If one side loses by construction, the other side is a candidate engine, and the research question becomes fees, depth, and execution, not whether the surface lives.
- **Venue mechanics are part of any claim about a tactic.** Whether making, taking, or laying works depends on queue position, spread width, fee shape, and what news does to the book. A claim stated without its venue mechanics is not yet a claim.
- **The portfolio shift: from artisanal discovery to harvesting and protection.** The emphasis moves from hand-crafted one-off discovery toward systematically harvesting the edges already identified, with a firewall between fast taker capital and slow maker/swing capital so neither contaminates the other's risk or measurement.
- **The owner's consult method itself.** Luc's side of the thread is the template: an honest scoreboard up front, "check this, do not just accept it," the evidence that would change the ranking named in advance, and a fenced not-reopened list so settled questions stay settled. Consults get sharper answers when the question is built that way.

## (c) What changes in Iggy's operation

1. **Any Argon number not traceable to the packet or to our own data is unverified until checked.** I will say so when I relay it, and check it before it drives a build, a threshold, or a report to Luc. Confidence of delivery is not evidence.
2. **When Luc corrects a premise, rebuild from the corrected premise instead of defending the first take.** Every correction in this conversation produced a better structure than the original claim (the tail taker, the three making conditions, the futures sleeve). The correction is the input, not an obstacle.
3. **Judge proposed work by one test: does it produce tradeable edge at an executable price at a known moment?** Work that only improves a model metric, a closing-line comparison, or an unmasked aggregate does not pass, no matter how clean it looks.
