# Argon consult packet: market making on Novig with our prop simulations (2026-11-12)

## SEND TEXT

Question for the notebook: should beezy's Novig path be taking prices, making them, or both, and if making deserves a test, what does the test look like?

Context in one paragraph. Luc has settled the venue question on Novig: it is an exchange (winners are not limited the retail way), it was the largest best-price source in our one clearly positive study (NHL shots on goal, soft layer), pregame straights carry zero fees there per our Nov 11 verification, and our paper infrastructure on it is built and live: a funded paper subaccount whose trading key is ours, plus an executor that currently TAKES (it mirrors gated plans as immediate orders). Scheduled paper taker runs were just turned on. Luc's proposal, in his words: dive into market making; maybe the better way is to post our own prices and let the market come to us, anchored on our prop simulations, saving fees and capturing more of the value.

Our own evidence, stated before the questions because it cuts against the idea and any ruling has to survive it:

1. The Kalshi resting seat, killed Nov 11 on its own pre-registered test. Full-coverage re-grade: n=49 fills-that-would-have-been, one-way +0.81 cents, 95% CI [-13.91, +18.48]. The kill fired on the confidence prong (unprovable, not proven loser) AND independently on pickoff: resting quotes sat through adverse moves +6.71 percentage points against a pre-set bar of +2.0. The responder (taking) side measured -40.6 cents, but that was a fill-mechanism artifact; the seat lesson that survives is about POSTING: quotes that sit still get hit exactly when the world moves.
2. The pricing anchor would be our prop simulations, which are market-anchored residual models, not independent oracles. Their honest grade: they have never beaten the de-vigged consensus outright anywhere; their value so far is in ranking and screening. A maker quoting around a fair that is itself mostly the market's price is running a spread-capture business with model error concentrated in exactly the fills he gets (winner's curse).
3. Novig specifics that might make this a different animal from Kalshi: the counterparty flow on Novig props is plausibly retail and slower than Kalshi's news-driven markets; the prop book there is thinner; our executor, ledger, and paper account already exist, so a paper quoting study is cheap to run and its fills are recorded by the venue rather than simulated by us. Fees: pregame straights verified at zero on the taker side; we have NOT verified a maker fee schedule and assert nothing about one.

## QUESTIONS

Q1. Does maker-on-Novig-props escape the Kalshi pickoff verdict on structure (counterparty mix, market speed, thinness), or is it the same trade wearing a friendlier venue? What single measurement, available from a paper quoting study, would you accept as distinguishing the two before any real money?

Q2. Quote construction, if tested: anchor on the market-anchored simulation fair; how should the half-spread (offset from fair) be set and sized — fixed cents, a function of the book's own spread, of time to game, of the prop's news sensitivity? Which prop families first (high-volume liquid vs thin), and should quoting be two-sided always or one-sided only where the simulation disagrees with the posted book?

Q3. Adverse-selection controls: we already operate injury and availability feeds and a T-60 decision discipline in the NBA minutes program. Which controls are mandatory before a quote can rest (news-triggered pull rules, maximum quote lifetime, event windows where quoting is simply off), and which are decoration?

Q4. The paper-first measurement design: define the study (duration, quote population, what gets logged per fill: fill rate, markout at fixed horizons and at close, pickoff share around news). Set the promotion bar (what markout/pickoff numbers justify real money) and the kill bar (what ends market making permanently, the way the resting seat ended). We will not re-litigate bars after the fact; name them now.

Q5. Portfolio question: is making a replacement for the taker path, a complement (make where the simulations are strongest, take where outside books are softest), or a distraction from the one positive study we own? If complement, what decides which mode a given prop market is in on a given day?

Declared gaps: maker fee schedule on Novig unverified; Novig prop depth at quoted sizes unmeasured (a companion analysis of Novig for our prop betting, coverage and best-price share from our banked data, is being assembled and can be appended); our simulations have no calibration grade yet on the exact prop families a maker would quote first.

## ADDENDUM (Nov 12, 12:29 CT): the Novig prop-venue analysis landed

Full analysis: ~/workspace/beezy/novig-prop-analysis-2026-11-12.md. The numbers that bear directly on the questions above:

- Coverage is real: NHL shots on goal two-sided on 80.0% of 23,019 main-line prop-days (2025-26 archive); NFL 2026 contested props: receptions 84.3%, passing TDs 90.5%, receiving yards 47.5%, rushing yards 49.4%, passing yards 37.9%; NBA: points 46.7%, rebounds 59.3%, threes 67.1%, assists 0.0% (a true hole); NHL saves 63.1%.
- Price quality has a regime break: Novig's NFL hold ran 7-9% in 2025 but 1.5-2.2% in 2026, best-or-tied on 45-83% of sides where present, against retail holds of 5.7-7.0%. In the re-verified NHL SOG study, Novig was the largest best-price source (527 of 1,653 gated bets; next FanDuel 316) and best on at least one side of 37.1% of all matched props.
- For the TAKER path the tail is thin: at our own decision times (2,447 graded NFL candidates), Novig's ask sat below consensus fair 55.5% of the time but 3+ points below only 0.8% of the time — consistent with the paper executor's 45 consecutive rejections under the current gate.
- FOR Q1/Q2 SPECIFICALLY: the book is WIDE even though its ask is sharp — median yes spread 0.445 in November cross-snapshot data — and quotes re-price rather than freeze across snapshots. There is physical room inside that spread for a maker; whether the flow inside it is survivable is exactly the pickoff question.
- Fill evidence remains ZERO: every "fill" in our shadow ledger is locally simulated; depth at the ask was never recorded. One unresolved discrepancy: SOG coverage 80% in the season archive vs 38% on our Nov 11 live board.
- Fees, restated from verified terms: pregame taker fee $0; in-play fee is a per-market coefficient times P(1-P) with no coefficient value in our records; maker fee: none in Novig's API fee model as integrated (working term, not a published schedule). A Kalshi-style 3.5% taker fee would have cost about 22% of the SOG study's profit on its Novig-routed bets.
