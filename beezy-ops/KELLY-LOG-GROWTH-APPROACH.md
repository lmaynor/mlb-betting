# Sizing and promo approach: expected log growth (Luc, Nov 29, 2026)

One objective everywhere: expected log bankroll growth. Expected value is an input, never the decision. This replaces the old arbitrary "sacrifice some EV for less variance" haircut on promos with a computed one.

1. **Probabilities get blended first.** Model probability is blended with the market price, weighted heavily to the market (standing tweet doctrine). Log math over-trusts raw model numbers, worst at long prices; the blend is the error cushion.
2. **Straight bets: fixed fractional Kelly.** Size = the standing fraction of full Kelly on the blended probability, bet only when the best live price beats the blend. The fraction is set once, in advance; it is never renegotiated per bet.
3. **Promos: the stake is fixed, so spend the choice.** Pick the outcome/price that maximizes expected log growth at the current bankroll, not max EV and not max conversion rate. Corollary: a promo large relative to the bankroll shades shorter than the EV-max longshot; a promo small relative to the bankroll, the criteria nearly agree, so take the long price without deliberation.
4. **Revisit size when information changes, as often as fees allow.** A size set earlier and left riding is a measurable growth cost (Hsieh-Barmish-Gubner frequency result, arXiv:1801.06737, conjectures proven Nov 2026: absent costs, resizing every round is the growth ceiling; less frequent resizing ties only for bets passing the strong attractiveness test). Fees and spreads set the practical frequency, not the theorem.
5. **Correlated exposure is one bet.** Simultaneous bets and promos on overlapping outcomes are judged as a combined position for sizing; log growth does not decompose per ticket.

Known limits: log is one risk preference (relative risk aversion 1); the fraction in rule 2 is the dial that adjusts it. The framework assumes repeated play with reinvestment; for a genuinely one-off promo it functions as a utility, still defensible, weaker claim.

## Scope (checked Nov 29, 2026)
- COVERS every taker decision: recreational sportsbook bets and promos, Kalshi and ProphetX taking, the live in-play desk's sizing layer, and the sizing method for paper-shadow families (e.g., Rebounds) if they go live. Parlays are covered as one combined position under rule 5, with joint-probability error noted as the weak point.
- DOES NOT price maker quotes. RFQ combo NO-selling, the MAK-01 Novig offset ladder, and ProphetX quoting are decided by spread/offset and adverse-selection math; log growth is only the scoreboard those operations are ultimately judged by, and rule 4's frequency principle maps to requote cadence. Per-quote Kelly fractions do not apply.
- DOES NOT replace gates. A family still has to pass its evidence gate before sizing math is relevant; the approach sizes bets that are already allowed, it never admits one.
- Arbitrage and middling are covered trivially (near-zero variance: take up to venue limits); the binding constraint there is account tolerance, not sizing.
