# Neon consult pack: S2 funnel, what stands between here and a first landed quote
# Prepared Dec 30, 2026 night, for the Gemini web UI consult (NotebookLM "Beezy.FYI" context).
# Evidence file: ~/workspace/beezy/S2-FUNNEL-SINCE-REARM-2026-12-30.md

## Setting
S2 (OPS-226) is live on Kalshi RFQs under Luc's frozen terms: $500 pot, $25 per-quote bound ($5 canary until one venue-confirmed send), $200 concurrent, $100/game, -$50 daily stop, 10 fills/day, quotes stop Jan 17, 2027. Split policy stands: fuzzy anchors for game legs, exact-only for prop legs. Your postmortem rule stands: anchors are not to be relaxed; if landed quotes run under 10/day at the Jan 3 pulse check, audit plumbing, do not loosen pricing.

The plumbing is now proven, per your pure-speed ruling's stopgap scope: venue-age freshness at intake (15s bound, your T_fresh), newest-first, serial evaluation. Decision latency receipt-to-decision is a median of about 1.6 seconds (was about 25 minutes). The tape wedge is fixed and proven live; the arm restores itself after machine replacements. Realized profit is still $2.20 all-time, fills 0, and the $5 canary is unsettled because no send has ever been venue-confirmed.

## The funnel evidence, two windows
Window A, since the re-arm on the fixed build (Dec 31, 02:28:38Z, about 2.6 hours): 78,601 RFQs received. Shed at intake as venue-age over 15s: 75,711 (96.3%). Evicted as deleted before decision: 2,798 (3.6%). Decided: 830. Of the decided: no fair value 690 (83.1%); timing abstain 43 (5.2%); quantity out of range 41 (4.9%); same-game 38 (4.6%); stale input 10; leg build failed 5; book count 3. Reached candidate pricing: 0. Priced: 0. Sent: 0. Consensus coverage on decided rows: 72.8%.

Window B, Dec 30 evening on the old intake, which decided everything regardless of age (20:01Z to the 00:30Z stall): 7,927 decisions. No fair value 66.5%; stale input 11.8%; same-game 10.4%. Reached candidate pricing: at least 374 (5 quotes priced + 210 stopped at the per-quote cap + 159 out of band). All 5 priced quotes were sent; every send returned HTTP 409 rfq_closed, decided at RFQ ages of minutes. Coverage 76.7%.

Measurement caveat: the funnel under-records engine decisions against the journal (92 of 830 decided rows in Window A carry a funnel row). The journal is authoritative for decision reasons; the funnel for intake sheds.

## The tension to rule on
Every quote that ever priced came from the aged flow the old intake decided on, and every one of those sends died because the RFQ was already closed. The new intake sheds that aged flow on arrival, as your stopgap specified, and on the fresh flow that remains, five of six decisions die because no fair value forms, and not one decision since the re-arm has reached candidate pricing.

## Questions
1. What is the binding constraint on a first landed quote: fair-value formation failing on 83% of fresh decisions, or the 15-second freshness bound shedding the only flow that ever priced? How do you read your own T_fresh against this evidence?
2. Inside the frozen terms (no anchor relaxation, caps and split policy unchanged), name the next change that moves this funnel to a first landed quote: what changes, what it should do to each funnel stage's numbers, and the measurement that settles whether it worked.
3. Does the Jan 3 pulse check still frame this correctly (landed quotes per day as the metric), or does this evidence call for an earlier or different checkpoint?

Rule in your usual form: the named change, its expected funnel effect, and its settling measurement. Flag anything in the evidence you do not trust.
