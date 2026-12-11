# Audit: flawed Argon responses in the "Profitable Market Diagnosis and Path Audit" conversation

- Date: Nov 18, 2026. Author: Iggy, at Luc's direction.
- Source material: the full conversation archived at `RUL-20261117-profitable-market-conversation-verbatim.md`, plus the compiled spec at `RUL-20261117-profitable-market-spec-verbatim.md`, checked against Luc's original packet (User Prompt 1) and against the repo.
- Scope: flaws that were NOT already corrected — not by Luc's pushbacks during the conversation (Prompts 2 and 3), and not by build verification during RES-12. Items already caught at build time are listed in section E only so the record is complete in one place.
- Purpose: the findings packet for a refined-judgment consult with Argon. Questions for him are at the end.

## A. Substantively wrong

**A1. The queue-position rule (Response 2, maker section).** Argon states the condition for resting a quote safely as: post only if our bid is at or above Novig's current best bid, and describes that as putting us at queue position Q=0. Under price-time priority that is wrong: matching the best bid joins the BACK of the queue at that price; only a strictly better price takes the front. The distinction is the whole ballgame in a section about avoiding pickoff — a reader who internalized the prose would rest quotes believing they are first in line when they are last. Mitigation: the compiled spec and the built waterfall handle behind-book as its own state, so the code is safer than the prose. The prose is what needs correcting.

**A2. The 44.5c transplant (Responses 1 and 2).** In Luc's packet, the 44.5c median spread belongs to the killed Kalshi resting seat (NOV-04): the orders that got picked off sat at a 44.5c median spread. Argon reuses the same figure as Novig's "median prop spread," adds "0.5c ticks," and then builds the Novig maker case partly on that spread profile ("house edge, $0 pre-game fee, 44.5c median spread"). Novig's actual spread distribution was never in the packet and was never measured in this conversation. A number migrated across venues and became a load-bearing premise.

**A3. "Pure arbitrage" (Response 1, P6 ruling).** Cross-exchange dislocation is described as "a pure arbitrage on the same event priced three ways," on the strength of a +1.2% MEDIAN best-price gap. A median gap is a statistical edge, not an arbitrage: legs cannot be locked simultaneously, fills can fail independently, and fees and account limits differ by venue. Argon's own kill bar for the path (median under +0.5% over 14 days) quietly concedes it is a statistical edge. The word overstates the certainty of the smallest edge in the stack.

**A4. The Blade 3 strike formula is malformed as written (Response 3).** The combo-taker fire condition is written as ROI_collateral = (1 − P_cons_yes) − Ask_NO − Fee_taker / Ask_NO ≥ +3.0%. As written, operator precedence subtracts a ratio (Fee/Ask) from two probabilities; the units do not compose, and a literal implementation computes nonsense. The compiled spec restated the test as two separate conditions (return on collateral ≥ +3.0% AND per-contract edge ≥ 0.025), which is what RES-12 built and tested. Response 3 standing alone would mislead an implementer.

## B. Unsupported precision — figures with no source in the packet or our records

- **B1.** "+12.5c/contract on Kalshi MVE combos >10m post-creation," attributed to the RFQ pricer (Response 1, P9 row). No such figure appears in the packet.
- **B2.** "+8.0pp dislocation on Kalshi futures vs season simulations" (Response 1, P7 row), presented as an observed property of the market. The packet says only that futures are soft and season simulations exist. The 8.0pp number later became the futures sleeve's ENTRY threshold — legitimate as a chosen decision bar, but Response 1 presented it as a measurement.
- **B3.** "169,000+ tickets are open" on Kalshi (Response 3). Unsourced.
- **B4.** "Novig was #1 best-price venue on NHL SOG (37.1% of props)" (Response 2). A precise venue share, never supplied in this conversation. (Our own banking does track best-price shares; this number was not among the packet's contents and was never verified against them.)
- **B5.** Effort estimates stated as fact: fixing the measurement gaps is "a $0, 2–3 day engineering job"; P4 is "1–2 days to wire"; P8 is "3–5 days." The build that followed took three coordinated batches with independent verification and still closed with follow-ups owed. Directionally useful, numerically baseless.

## C. Mislabeled and garbled evidence in Response 1

- **C1.** The Q1 meta-argument ("you are optimizing for model accuracy") cites as an exhibit "NBA saves: 0.6879 vs 0.6904." Those are the packet's NHL saves log-loss numbers. There is no NBA saves line; the sport is mislabeled in the paragraph carrying the diagnosis.
- **C2.** The same passage cites "RES-07: 0.6815 vs 0.6823" as a log-loss pair. The packet's RES-07 update reports a calibration error (1.0 pp at 20–30% probability), not a log-loss pair, and the cited numbers appear nowhere in the packet. Two of the three exhibits under the response's central argument are mislabeled or unsourced.
- **C3.** Posture, not error: Response 1 ranks the measurement-gap cluster as most binding while specifying that the ranking flips if an unrun replay goes the other way. The ranking was invited by the packet; the ruling tone outran the evidence Argon himself named.

## D. Internal inconsistencies across responses

- **D1. The triple-double proxy correlation flips sign.** Response 2 gives the rebounds-plus-assists proxy a true correlation of +0.22 and builds the "proxy pays +25% to +37% more than the direct market" thesis on the book underpricing that relationship. Response 4 renders the same proxy as correlation "near 0.08 vs 0.22 true," which inverts the economics: if the true correlation were the larger number, the two-leg proxy would be worth LESS than the direct market, not more. One of the two statements is wrong. The compiled spec carried Response 2's version, and that is what was built — but Argon never noticed the contradiction.
- **D2. The production-gap threshold drifts.** Response 3's NFL archetype gate uses a production gap of at least 6.0 yards; Response 4 and the spec use at least 8.0 for the receiving-ladder strike. Never acknowledged. The build followed the spec.
- **D3.** Response 4 announces "one of three execution modes" and immediately lists four (its own table uses five columns). Cosmetic, but symptomatic of compile-by-assertion.
- **D4. The NHL early-market opener rule exists in two incompatible forms** in Response 4's renderings: strike at least 6 hours before puck drop, versus never use model lines in the first 15 minutes of a new market with dispersion and book-count conditions. The two readings prescribe different behavior. Nothing in our standing work took this bullet as a rule, so no harm was done; as written it cannot be implemented without choosing.

## E. Stack-fact errors — mostly caught during RES-12 build verification (for completeness)

- **E1.** Response 3 directs building the combo scanner "on top of your existing mlb_core/risk/copula_parlay.py." That file does not exist (verified Nov 18, 2026: the risk package holds calibration, clv, exposure, gates, ou_bets, residual, threshold_bets). The copula lives in ev/sgp_book_pricer.py.
- **E2.** Response 2's build line names functions that do not exist under those names (the repo's are copula_joint and build_sgp_proxy_candidates). Close enough to find, wrong enough to fail a literal build.
- **E3.** In the compiled spec (Response 5), already adjudicated during the build and recorded in the RES-12 registry row: the strike formula as literally written (Luc accepted the corrected form); Modules 3 and 6 framed as new builds for machinery that already existed; a same-player correlation stated as 0.68 against our measured 0.78 (the build kept the measured value).

## What is NOT flawed (checked, holds up)

- The Kalshi fee math: 0.70% of stake at a 90c NO versus 6.3% at a 10c YES is exactly right under the quadratic fee.
- The parlay compounding math after Luc's correction is right, including the rotten-leg scale factor (0.12/0.22 = 0.545).
- The headline Luka NO-lay example: the built engine's tested return on collateral (0.0922 with the Kalshi fee) sits inside the band the example implies.
- The core architecture — capability mask, point-in-time crossing grading, the four combo blades, the waterfall states — survived contact with the repo and 271 passing tests.

## Iggy's own miss, stated plainly

During the build I verified Argon's claims about our CODE because they were checkable and the build depended on them — and caught E1–E3 and the spec deviations. I did not apply the same standard to his claims about MARKET FACTS (spreads, ticket counts, venue shares, dislocation sizes), because the build did not depend on them. That is exactly how figures like 44.5c and 37.1% drift into future packets as established facts. The standing fix, already recorded in the close-read memo: any Argon number not traceable to the packet or our data is unverified until checked, whatever it is about.

## Questions for Argon's refined judgment

1. Re-derive the Novig maker case without the 44.5c figure: what does the maker study's own data need to show about Novig's actual spread distribution for the wide-spread quoting case to hold?
2. Restate the queue rule correctly (joining a price vs. improving it), and confirm whether the waterfall's behind-book behavior matches the corrected rule or needs the prose's logic.
3. Withdraw or source the Response 1 exhibits (C1, C2). On corrected exhibits, does the failure-cluster ranking survive?
4. Resolve D1: which correlation is right for the rebounds-plus-assists proxy, and does the proxy thesis survive the correct version? Resolve D2: is the production-gap bar 6.0 or 8.0 yards, and on what evidence?
5. Withdraw or source B1–B4. If they cannot be sourced, what should the packet discipline be so unsourced figures stop entering as premises?
