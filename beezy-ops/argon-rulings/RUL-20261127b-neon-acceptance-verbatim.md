# RUL-20261127b — Neon on the RFQ acceptance problem (why 3 landed quotes drew zero acceptances)

Consult run by Iggy via the Gemini web app, model picker "Neon High", 2026-11-27 9:45–9:50 AM CT. Packet: the measured facts (20 attempts / 3 landed / 0 accepted; landed quotes rested to the ~3h auto-close; settlement grading +12.69c realized, NO win rate 92.0%; new policy fair-minus-1c; caps $10 per quote / $100 aggregate / balance $171; ~4,400 RFQs/hr with $10 preview flow excluded; 3s confirm window; quotes price-only for the full RFQ amount). Questions: ranked causes of zero acceptances; what raises fill probability under the new policy without surrendering edge; 48h diagnostic telemetry. Response below is VERBATIM.

---

Flawed Assumptions in the Current Setup

Your $10 per-quote collateral cap locks you out of almost all real retail bets. Because you are quoting the NO side at ~90c, $10 of maker collateral covers at most 11 contracts ($11 total payout). When a recreational bettor stakes $10 on a +800 parlay (11c YES / 89c NO), they are requesting ~90 contracts, which requires $80.10 in NO collateral. Since Kalshi combo RFQs allow no partial fills, a $10 collateral cap restricts you strictly to $1-$2 micro-stakes (which explains why your 3 landed quotes were $0.75, $3.66, and $9.96).

You are competing against other Kalshi makers, not DraftKings' 12% hold. Retail users do not manually compare your quote to a sportsbook; Kalshi's matching engine surfaces only the single best maker price to the buyer's confirmation screen. Beating a sportsbook by 10% earns zero fills if another quant maker on Kalshi quotes fair-minus-0.5c or ties your price 1.5 seconds faster.

A flat 1-cent shade on the NO side is huge at the tails. With a 92.0% NO win rate, your typical fair NO price sits around 90c-95c (YES = 5c-10c). Shading NO down by 1c (e.g., bidding 94c instead of 95c) forces the YES buyer to pay 6c instead of 5c, which is a 20% markup on their wager (turning +1900 into +1566). For 4-to-6 leg longshots (2c-3c YES), a 1c shade is a 33%-50% tax, which is worse than a recreational sportsbook.

Tier B "strict worst-case bounds" cannot clear at fair-minus-1c. Applying a 1c shade on top of a worst-case probability bound for 1-3 unpriced legs produces a lowball NO bid that is 5c-15c below true fair. No buyer or matching engine will accept it unless the book is completely empty.

Waiting 3 hours for an acceptance is a UX mirage. Retail parlay execution is synchronous. A user builds a slip, sees a price within 1-2 seconds, and either clicks buy immediately or edits/abandons the slip. Quotes resting past 60 seconds are almost exclusively attached to abandoned app sessions.

1. Why the 3 Landed Quotes Drew Zero Acceptances (Ranked by Impact)

Extreme Survivor Bias from 19.8s-90.5s Latency (Abandoned Preview Flow)

Mechanism: Your 17 409 rfq_closed errors prove that every active, committed buyer executed with sub-second makers (or edited their slip) long before your serial evaluator finished. The only 3 RFQs still open after 20+ seconds were orphaned sessions where the user closed the app or walked away, leaving the RFQ dangling until Kalshi's ~3-hour auto-close.

Distinguishing Evidence: Plot the survival curve (rfq_terminal_ts - rfq_created_ts) across the full 4,400 RFQs/hr firehose. Real fills will cluster in the 0.5s-10s bucket; abandoned previews will spike at the exact ~10,800-second (3-hour) timeout mark.

Uncompetitive Pricing vs. Faster Makers (Bar-Margin Pricing)

Mechanism: Demanding the full +4.0c to +6.0c evidence bar as margin pushed your NO bid 4c-6c below sharp consensus. Even if a user had stayed on the screen, Kalshi's UI displays the best available combo price, leaving your quote buried behind tighter makers.

Distinguishing Evidence: Compare rfq_terminal_state (executed vs. expired/canceled) for fast-submitted quotes at fair-minus-1c against quotes at fair-minus-4c. If RFQs transition to executed while your quote is active, another maker beat your price (or beat you to the same cent).

Price-Time Priority & Single-Best Quote Ranking

Mechanism: Kalshi routes the best executable price to the user rather than letting users browse an order book of competing makers. If you and a faster maker both quote fair-minus-1c, the maker who landed at 300ms gets the fill over your 1.8s quote via price-time priority.

Distinguishing Evidence: Track how often an RFQ transitions to executed while you hold an active resting quote at your target price. A high executed-while-resting rate at fair-minus-1c confirms you are losing either on a 1c penny-jump or on sub-second time priority.

Micro-Size / Tier B Class Mix

Mechanism: Your $10 collateral limit forced you onto sub-$2 retail stakes, which disproportionately consist of users testing the parlay UI rather than placing real wagers. If any of those 3 quotes also used Tier B worst-case bounds, the implied YES markup was prohibitive.

Distinguishing Evidence: Segment execution rates by contract count / implied retail stake (contracts * (1 - fair_no)) and by Tier A vs. Tier B.

2. Raising Fill Probability Under Fair-Minus-1c Without Surrendering Edge

Recycle Collateral Every 45-60 Seconds (Stop Locking Your $100 Cap)

With a $171 balance and a $100 aggregate cap, holding 10 resting quotes on dead 3-hour RFQs paralyzes the bot and blocks you from quoting fresh buyers.

Action: Set a hard 60-second TTL auto-cancel on unaccepted resting quotes. If a retail buyer has not clicked accept within 60 seconds, they are gone. Freeing that collateral turns $100 of cap into ~180x more quoting throughput over a 3-hour slate.

Raise Per-Quote Collateral Cap on High-Confidence Tier A Combos

A $10 collateral cap restricts you to ~$1 retail bets. To capture actual $5-$15 retail parlay buyers (which require $35-$90 in NO collateral at ~88c-90c NO), you need room for at least 1-2 mid-sized quotes at a time.

Action: Raise the per-quote collateral cap to $35-$50 exclusively for Tier A combos with ≥10 consensus books and zero unpriced legs, while keeping the $100 aggregate cap.

Use Tail-Aware Shading Instead of a Flat 1c Tax

A flat 1c shade overcharges longshot parlays (killing conversion) and undercharges 50/50 parlays (exposing you to adverse selection).

Action: Scale your shade to the YES price (100 - fair_no):

When fair_no is 50c-85c: shade 2c (captures ~13%-4% of YES stake).

When fair_no is 86c-92c: shade 1c (captures ~7%-12% of YES stake).

When fair_no ≥93c: quote 0c shade (exact copula fair) only when positive leg correlation exists (where independent-leg pricers underprice YES and overprice NO, giving you hidden correlation edge even at copula fair).

Filter Out Slip-Building Bursts and Target Committed Signatures

Users adding legs sequentially generate a burst of RFQs within 5-15 seconds; only the final RFQ in the burst is ever bought.

Action:

Keep the hard exclusion on exact-$10.00 preview RFQs.

Add a 1.5-second intake debounce (or prioritize non-round implied stakes like $12.50, $15, $25, $50 over $1-$2 test clicks).

Prioritize niche/cross-market Tier A combos (player props + totals, or cross-sport mixes) where institutional makers lack full 13-book copula coverage and either abstain or quote wide, rather than vanilla 3-leg NFL spreads where sharp makers compete down to 0c edge.

Fix or pause Tier B: replace worst-case bounds with a calibrated empirical prior (vig-free Kalshi single-market mid + correlation haircut), because worst-case bounds will not fill.

Focus on T-90m to T-5m Before Start and Protect the 3-Second Confirm

Recreational parlay conversion peaks in the final 90 minutes before kickoff/tipoff, when sportsbook consensus is sharpest. Tighten your stale-book blocker from 45 minutes to 10 minutes inside T-60m so late injury scratches do not pick off your resting quotes.

Do not price-improve resting quotes over time. Chasing an unaccepted quote downward after 10 seconds only gives free optionality to news snipers. Only cancel-and-replace if fair value moves by ≥1c, and dedicate a non-blocking fast-path worker to the 3-second confirmation handshake so a hard-won acceptance never times out.

3. 48-Hour Diagnostic Telemetry Schema

Log one structured record per observed RFQ (including skipped/rejected RFQs) with these fields so a single group-by query after 48 hours isolates the exact bottleneck:

Category — Fields to Log — Diagnostic Purpose (48-Hour Readout)

Mechanics & Latency — rfq_created_ts, ingest_ts, quote_post_ts, quote_ack_ts, rfq_terminal_ts, http_status, skip_reason, confirm_latency_ms, confirm_status — Separates slow ingestion (quote_ack_ts - rfq_created_ts > 2.5s), capital starvation (skip_reason = aggregate_cap_full or collateral_over_cap), and failed 3-second confirmations.

Requester Intent — contracts, implied_yes_stake_usd, is_exact_10_preview, rfq_lifetime_ms, rfq_terminal_state (executed, canceled, expired), leg_count, mins_to_earliest_start, sport_mix — Identifies ghost flow: if >80% of quoted RFQs end in canceled under 15s (leg editing) or expired at 3h (abandoned app), non-acceptance is an intent/filtering problem.

Price & Competition — tier (A/B), fair_no_cents, quoted_no_cents, shade_cents, yes_markup_pct, tier_b_bound_penalty_cents, executed_price_cents (if exposed on close/tape) — Proves price competitiveness: if RFQs transition to executed while your quote is active (quote_ack_ts < rfq_terminal_ts), another maker beat you on price or time priority.

Decision Rules at Hour 48:

High executed-while-resting rate (>15% of quoted RFQs execute elsewhere): Pure price/speed problem. Tighten shade to 0c-1c on Tier A, cut Tier B bounds, and trim submit latency below 1.0s.

High expired/canceled rate with zero executed events on the tape: Pure intent problem. Tighten size/burst filters and deploy the 60-second auto-cancel so you stop wasting cap on dead slips.

High skip_reason counts on cap limits (collateral_over_cap / aggregate_cap_full): Pure capital-allocation problem. Raise per-quote collateral limit to $35-$50 and enforce short resting TTLs.
