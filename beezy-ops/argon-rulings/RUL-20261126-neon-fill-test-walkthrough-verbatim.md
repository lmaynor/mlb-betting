# RUL-20261126 — Neon walk-through of live fill-test cases (VERBATIM)

Source: Gemini web app, new chat https://gemini.google.com/app/531562543504bb18, model picker verified "Neon High" (Deeper analysis — 4 Neon, High, checked/selected) before sending. Ran Nov 26, 2026, 1:01–1:08 PM CT.
Pack sent: ~/workspace/beezy/rfq-walkthrough-pack-2026-11-26.md (six tape cases from the 18:38–18:50 UTC window + live quoter aggregates).
Iggy's arbitration notes are in the delivery message and the follow-up diagnostics; this file is Neon's response exactly as returned.

---

1. Case-by-Case Audit Against Ratified Rules

| Case | Verdict | Follows Rules? | Independent Leg Product (Bid / Mid / Ask) | Reported p_yes_true | Implied YES Price (p_yes_true + EV) | Key Issue |
|---|---|---|---|---|---|---|
| 1 | ADMITTED_FIRE (Tier B) | Yes (with caveats) | 0.2470 / 0.2522 / 0.2574 | 0.2564 | 0.3400 (34c YES / 66c NO) | Unexplained gap above mid (+0.42pp); live quoter cannot size $25 on $21 cap |
| 2 | ADMITTED_FIRE (Tier A) | Rule yes, math no | 0.2604 / 0.2919 / 0.3259 | 0.2704 | 0.3500 (35c YES / 65c NO) | Anti-conservative: p_yes_true is 2.15pp below independent mid and ignores Mahomes–Kelce correlation + PROT rules |
| 3 | FIRE_BOUNDED_OVER_CAP | Yes | 0.1231 / 0.1309 / 0.1390 | 0.1035 | 0.2300 (23c YES / 77c NO) | Pricer bug exposed: p_yes_true is 1.96pp below even the independent bid product |
| 4 | DENOM_NOT_FIRED | Yes | N/A | N/A | N/A | Overloaded reason code (REJ_COMBO_LEG_UNVALIDATED used for unmapped=all) |
| 5 | DENOM_NOT_FIRED | Unratified / gap | N/A | N/A | N/A | unmapped=none yet hard-rejected pre-pricing; no ratified "unvalidated" gate exists |
| 6 | EX_PREVIEW_10 | Yes | N/A | N/A | N/A | Clean pre-pricing exclusion taking precedence over unmapped=all |

Case 1 — ADMITTED_FIRE (Tier B)

Rule compliance: Compliant. Three legs with 1 partial unmapped leg fits Tier B (1 to 3 unpriced legs). 388s (6.47 min) sits inside 0–15 min, so taper = 1.0 is right. Target cost is $25 (not a $10 preview), and both quoted legs belong to the pre-kickoff 3:30 PM CT Eagles–Cowboys game.

Strict-bound logic: Setting p̄_u = 1.0 on the unpriced third leg is mathematically sound for that leg, even under arbitrary correlation: for a U, (A ∩ B ∩ U) ⊆ (A ∩ B), so P(A ∩ B ∩ U) ≤ P(A ∩ B) holds unconditionally. However, the overall bound is only conservative if P(A ∩ B) itself is conservatively bounded. Here the independent products are 0.2470 (bid), 0.2522 (mid), and 0.2574 (ask). Reported p_yes_true = 0.2564 sits 0.42pp above mid and 0.10pp below ask. Because Prescott pass TDs and Barkley rush yards are opposing-team props in the same game, 0.2564 is close to a conservative upper bound—though the exact formula producing 0.2564 rather than 0.2522 or 0.2574 is unclear.

EV coherence: Gross of fees, EV_NO = p_yes,ref − p_yes,true, which implies a reference YES price of 0.2564 + 0.0836 = 0.3400 (exact whole cent: 34c YES / 66c NO). Arithmetically that is consistent, but economically it warrants scrutiny: just two legs multiply to 25.2c, so a 34c YES price embeds at least +8.36c of gross margin even if leg 3 were guaranteed. Confirm whether 34c is a real observed market/counterparty price or merely our own wide quote price (in which case paper ev_per_contract overstates real edge because the reference price is not actually available to trade at).

Case 2 — ADMITTED_FIRE (Tier A)

Rule compliance: Disposition and taper (478s = 7.97 min -> taper = 1.0) match Tier A (0 unpriced legs). Carrying strict_bound=true alongside bounded=false is confusing metadata unless it is just a static mode flag.

Arithmetic & bound failure: Multiplying the three legs gives 0.2604 (bid), 0.2919 (mid), and 0.3259 (ask). Reported p_yes_true = 0.2704 is 2.15pp below the independent mid product and 5.55pp below the ask product. For a NO quoter, understating p_yes_true is anti-conservative and inflates EV (0.2704 + 0.0796 = 0.3500, 35c YES).

Correlation & contract leaks: Mahomes pass yards and Kelce receptions (KCBUF) are same-team QB-to-TE props with strong positive correlation. Realistic correlation (ρ ≈ 0.35–0.45) lifts P(Mahomes ∩ Kelce) from 0.405 to ~0.47–0.49, pushing the 3-leg YES probability to ~0.34–0.35 and wiping out the apparent +7.96c edge at 35c. In addition, all three legs are PROT (Protected Player Markets), which settle at a fractional fair value rather than $0 if a player plays in the first half and misses the second half due to injury.

Case 3 — FIRE_BOUNDED_OVER_CAP

Rule compliance: Compliant. Five unpriced legs exceed the Tier B cap of 3. Worst leg age of 412s (6.87 min) correctly gets taper = 1.0.

Arithmetic failure: Multiplying the 7 quoted legs (× 1.0^5 for the 5 unpriced legs) yields 0.1231 (bid), 0.1309 (mid), and 0.1390 (ask). Reported p_yes_true = 0.1035 is 1.96pp below even the independent bid product (and 21% below mid). Implied YES price is 0.1035 + 0.1265 = 0.2300 (23c YES / 77c NO).

Why exclusion is right despite the highest EV (+12.65c):
- It violates the ratified 3-unpriced-leg cap (5 unpriced legs).
- The +12.65c EV is artificially inflated: even independent mid (0.1309) or ask (0.1390) cuts EV to +9.91c / +9.10c, and the combo contains same-player SGP legs (Barkley rush yards + Barkley TD), 5 total PHIDAL legs, and 2 KCBUF legs. Positive correlation on Barkley alone pushes the joint probability substantially higher.
- Five invisible legs create severe adverse-selection risk (live/started legs, injury scratches, or sharp-informed legs that the book has already pulled).

Case 4 — DENOM_NOT_FIRED (REJ_COMBO_LEG_UNVALIDATED)

Rule compliance: Compliant. All 8 legs are unmappable (KXUELBTTS European soccer), and cross-category/non-NFL combos stay in the Window-1 denominator while short-circuiting before pricing, so DENOM_NOT_FIRED is right. REJ_COMBO_LEG_UNVALIDATED here is a telemetry problem, not a disposition error.

Case 5 — DENOM_NOT_FIRED (REJ_COMBO_LEG_UNVALIDATED)

Rule compliance: Inconsistent with the ratified package as written. Every leg is in the map (unmapped=none), yet the pricer hard-rejected the combo before pricing. The ratified rules only define all-unmappable as a short-circuit condition; they contain no pre-pricing validation gate for fully mapped combos. If validation is meant to require a live snapshot quote on every leg, that rule was never ratified — and it is the single largest rule in practice, since it drives 928/1,043 (89.0%) of live skips. This is the central gap in the package.

Case 6 — EX_PREVIEW_10

Rule compliance: Compliant. target_cost == $10.00 and preview_10=true excludes the RFQ before pricing, properly superseding unmapped=all.

2. Case 5: "Unpriced" vs. "Unvalidated"

What "validation" must mean for Case 5 and the 928/1,043 skips to be coherent

Being in the map (unmapped=none) only establishes static identity (the ticker is recognized). For a fully mapped combo to be rejected REJ_COMBO_LEG_UNVALIDATED — and for that same reason to block 89% of live quoter evaluations — validation must be a live state/integrity check on top of mapping, not mapping itself. The only coherent candidates are:
- Missing or invalid live book: The leg is in the static market catalog (for example, an NFL game line/side or a player prop in the map), but the current polled snapshot has no valid two-sided book for that exact ticker/threshold — no bid/ask, a one-sided book, or a stale book beyond the taper window. This is the most likely explanation for the 928: retail combos routinely mix a priced NFL prop with a moneyline, a game total, or a different threshold that is in the map but not in the snapshot.
- Failed contract/state validation: The leg is closed/halted, has an unknown game-start state, resolves with a non-binary payoff (for example, a PROT leg that can settle at a fractional fair value), or is a YES-only or NO-only leg (for example, a leg that can only be quoted on the NO inside a combo) the pricer does not support.

In a 25-leg combo (Case 5), if validation requires a valid live snapshot quote on every mapped leg, a single missing quote fails the whole combo — which explains both Case 5 and the 928. The fact that Case 4 (unmapped=all) and Case 5 (unmapped=none) share the same reason code, you currently have an inversion: an unmapped leg in Case 1 is admitted under p̄_u = 1.0, while a mapped leg that fails validation hard-rejects the whole combo.

Fail-closed hard-reject vs. Tier B strict bound: what breaks either way

You should not treat "unvalidated" as a single bucket. Split it into two failure classes:

| Failure Class | Examples | Correct Action | What Breaks If You Get It Wrong |
|---|---|---|---|
| Safety / structural failure | Live or unknown game state; halted/suspended market (injury news); unverified leg side or non-binary payoff (for example, PROT fractional settlement) | Hard-reject (fail closed) | Routing to Tier B bypasses the live-game blocker and exposes you to toxic sniping on correlated pre-game / live legs. |
| Benign missing snapshot quote | Verified pre-game, standard binary YES leg that simply lacks a two-sided book in our current snapshot (for example, a moneyline or a non-priced threshold in a retail combo) | Treat as Tier B unpriced (p̄_u = 1.0, subject to cap of 3) | Hard-rejecting kills Tier B on normal retail combos (which routinely mix 2–3 NFL props with 1 moneyline / non-priced leg) — producing exactly the 928/1,043 skip wall and zero live quotes. |

For Case 5 specifically (n_legs=25), routing benign missing-book legs to Tier B only changes the verdict if 1 to 3 legs lack quotes (and the other 22–24 are priced) — in which case it would become a Tier B ADMITTED_FIRE. If 4 or more legs lack quotes, it correctly becomes FIRE_BOUNDED_OVER_CAP. Either way, the current DENOM_NOT_FIRED verdict is wrong: a 25-leg fully mapped combo should not be silently dropped as "unvalidated" without a count of how many legs failed validation and why.

3. Depth Check on the 3:30 PM CT (PHIDAL) Prop Universe

The window tallies and Cases 1–3 give weak, incomplete support for the depth claim — they prove presence, not coverage, for PHIDAL.

What is supported: Across all 59 fires (249 priced leg-hits), all core prop families appear: TDs (103), receiving yards (58), rushing yards (41), passing yards (27), passing TDs (9), receptions (9), and passing INTs (2). Cases 1–3 explicitly confirm PHIDAL pricing for pass TDs (Prescott), pass yards (Prescott, Milton), rush yards (Barkley, J. Williams), anytime TD (Barkley), and receptions (Lamb, KXNFLRECPROT).

Why this does not prove PHIDAL depth:
- Pooled across two games: The tallies combine PHIDAL and KCBUF without a game split.
- Demand-weighted, not market-count-weighted: 249 leg appearances across 59 fires can easily come from a small set of popular tickers (for example, Barkley rush yards, Prescott pass yards) repeated across many retail combos.
- Missing PHIDAL categories in the examples: Cases 1–3 show zero PHIDAL receiving-yards legs (Shakir and Kelce are both KCBUF) and zero standard non-PROT PHIDAL reception legs.
- Survivorship bias: The tallies only count legs inside fired combos; they hide how many PHIDAL prop legs landed inside the 486 DENOM_NOT_FIRED combos or the unpriced slots of Tier B and FIRE_BOUNDED_OVER_CAP (like the 5 unpriced legs in Case 3).

How to falsify the claim
- Exchange-vs-snapshot coverage ratio for PHIDAL: Pull every open Kalshi PHIDAL market across the six core series (standard and PROT separately) and measure the percentage of distinct tickers with a valid two-sided book in the polled snapshot. A low ratio (for example, <50% on KXNFLRECYDS) immediately falsifies it.
- Miss rate on retail-demanded PHIDAL legs: Audit the unpriced legs in Tier B / FIRE_BOUNDED_OVER_CAP and the failing legs inside REJ_COMBO_LEG_UNVALIDATED. Compute (unpriced or unvalidated PHIDAL prop leg requests) / (total PHIDAL prop leg requests).
- Spread and book-age distribution by series: Measure median and p90 bid-ask spreads for PHIDAL tickers (note Case 2's PROT spreads are already 4–6c wide vs. 1–2c on standard props). Wide or one-sided books inflate nominal coverage without providing usable pricing.
- Split and deduplicate the window tallies: Break the 249 fired leg counts into PHIDAL vs. KCBUF and report unique tickers per series.

4. Bugs, Leaks, and Inconsistencies With the Ratified Package

Systematic downward distortion of p_yes_true on favorites (Cases 2 & 3):
- Case 1 (one leg under 0.50, one at 0.655) sits 1.7% above independent mid (0.2564 vs. 0.2522).
- Case 2 (three legs over 0.50) sits 7.4% below mid (0.2704 vs. 0.2919).
- Case 3 (six heavy favorites 0.765–0.905) sits 20.9% below mid (0.1035 vs. 0.1309) and below even the independent bid product (0.1231).
This pattern matches an inverted favorite-longshot adjustment / shrinkage toward 0.50 (pulling favorites down and longshots up) — the exact opposite of empirical prediction-market bias, and directly toxic for a NO quoter because it manufactures fake positive EV on favorite parlays. (Alternatively, if Case 3's unpriced legs are not being set to 1.0, the Tier B strict bound itself is broken — though that still would not explain Case 2's 0-unpriced-leg drop.)

Zero RFQ-ID overlap between tape and live quoter: Kalshi broadcasts RFQs to all connected market makers. Two connections listening over the same 12-minute window should see nearly identical RFQ IDs. Zero overlap indicates either competing-consumer load-balancing across connections (meaning the tape is stealing RFQs from the live quoter, or vice versa), different endpoints/environments, or locally generated UUIDs instead of Kalshi's server-assigned rfq_id. Until fixed, the tape cannot validate live quoter behavior.
[Source link shown in the response: Kalshi's API Documentation]

The $21 bankroll cap makes the live test structurally unquotable (0 quotes): Under quarter-Kelly on the NO side (f* = EV / p_yes,ref), max NO capital risk on a $21 bankroll is roughly $1.29 on Case 1 (0.25 * 0.0836 / 0.34 * $21) and $1.19 on Case 2 (0.25 * 0.0796 / 0.35 * $21). Because Kalshi RFQ quotes are all-or-nothing and NO quotes typically cost 65c–90c, our capital outlay is multiples of the retail user's target_cost: Case 2's $5 YES RFQ requires $9.29 of NO capital (7.8x our Kelly limit), and Case 1's $25 RFQ requires $48.53 (2.3x the entire $21 bankroll). That explains why all 17 surviving combos died at KELLY_CEILING.

Unratified rule drift between tape and live quoter: The live quoter enforces gates absent from both the ratified rules and the tape: REJ_COMBO_NOT_LONGSHOT (20 skips — which would reject tape-admitted Cases 1 and 2), REJ_SGP_SAME_PLAYER (13 skips), and REJ_SINGLE_LEG_OFF (26 skips). SIZE_UNKNOWN (16 skips) points to a payload-parsing leak — likely failing to derive contract quantity from cash-size (for example, target_cost / CashOrderQty) when contract count is omitted.

EX_PREVIEW_10 vanishes in live quoter telemetry: It accounts for 28.0% (221/788) of tape records, yet does not appear in the live quoter's 1,043 evaluations. Either it is excluded upstream before evaluation, or preview RFQs are being misclassified into REJ_COMBO_LEG_UNVALIDATED (pushing that bucket to 89.0%).

Live-game blocker blind spot + "ESPN tip-off gate" smell: The 12:00 PM CT Bears–Lions Thanksgiving game kicked off before the live quoter started at 12:13 PM CT, so a large share of the early 928 may simply be live-game legs that the pre-game snapshot cannot validate. If so, the blocker is working — but it is being reported as REJ_COMBO_LEG_UNVALIDATED (because live props drop out of the pre-game snapshot) or whether the "ESPN tip-off gate" is an NBA-only gate that is being misapplied to NFL games. Either way, you cannot tell from the telemetry whether the 928 are live legs, missing books, or a bad gate — and the claim "No stale-snapshot failures; the ESPN tip-off gate snapshot is fresh" is unverifiable from the data given.

Direct rule conflict on Tier B unmapped legs: If a leg is unmapped (as in Case 1), its game state is unknown. Under "fail closed on unknown game state," the live quoter should hard-reject it — yet the tape admits it under Tier B. One of these two rules has to give: either unmapped legs are exempt from the live-game blocker (in which case the blocker is not fail-closed), or Tier B cannot admit unmapped legs in the live quoter (in which case Case 1 would not fire live).

Same-team correlation leak and PROT settlement mismatch: REJ_SGP_SAME_PLAYER blocks same-player combos (Barkley + Barkley) but allows high-correlation same-team combos (Mahomes pass yards + Kelce receptions in Case 2). Protected Player Markets (PROT) represent 31.3% (78/249) of fired legs and all 3 legs of Case 2. Because PROT legs can settle at fractional fair values rather than $0 on halftime injuries, pricing them as pure 0/1 binary legs understates expected combo payout and leaks EV on every PROT-heavy combo.

Missing fee deduction & opaque rejection telemetry: In all three priced cases, p_yes_true + ev_per_contract lands on exact whole cents (0.3400, 0.3500, 0.2300), indicating EV is reported gross of Kalshi exchange fees and without logging the reference YES/NO quote that produced it. You cannot audit EV without the reference price, the fee schedule, and the bid/ask used for each leg.

Overloading REJ_COMBO_LEG_UNVALIDATED across unmapped non-NFL combos (Case 4), mapped-but-unquoted combos (Case 5), and potentially preview or live-game combos blinds 89% of production telemetry.

To resolve the highest-impact leaks next:
- Diagnose the p_yes_true favorite-haircut bug across Cases 1 to 3
- Redesign the validation taxonomy and Tier B boundary
- Calculate the minimum viable test bankroll for live quoting

END OF VERBATIM GEMINI RESPONSE.
