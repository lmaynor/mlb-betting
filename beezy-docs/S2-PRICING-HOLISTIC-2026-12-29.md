# S2 Holistic Pricing Read (OPS-226) — Dec 29, 2026

Luc's ask, Dec 29, 2026, 9:07 PM CT: categorize the markets, analyze where the gaps are, and put four numbers side by side — our fair value, the market odds we present, the combo RFQ odds, and what is on chain — to judge whether we are too aggressive, too conservative, or squeezing too much profit out of the market. Read-only analysis. Nothing was changed, sent, or tuned.

## Bottom line

On the only category that actually quotes — cross-game baskets of game legs (moneyline, spread, total) — **we present richer than the venue itself**. In every one of the 7 post-re-aim quotes where Kalshi's own combo market had a book at the decision minute, our presented price sat **above the venue's own ask for the identical combo** (median +1.5c, range +1.1c to +1.8c). Against the cost of replicating the same combo from Kalshi's leg books, we presented above in 11 of 14 cases (median +1.7c). Our fair value, by contrast, sat **below** both the venue's combo ask (7 of 7, median −0.76c) and replication cost (14 of 14, median −0.70c). The chain already carries a markup of roughly 0.7c to 1.5c over fair value; we stack our full margin on top of fair value (gross 1.9c to 2.8c over FV, 1.23c to 1.97c after the verified fee) and land above the ask. If quotes are not taking, price level against the venue's own displayed ask is a sufficient explanation for game legs. We are not leaving money on the table there; we are asking about 1.5c more than the venue asks for the same risk.

Props are the opposite shape of problem: not aggressive pricing but near-total absence, plus a real model-versus-market valuation gap. Post-re-aim, exactly **1 of 15 quotes** contains prop legs. The serving models price rebounds and threes materially under the market at the same line (anchor model-minus-market medians: rebounds −5.0c, threes −7.6c, threes PROT −11.9c), and the single prop quote we did produce presented **below** replication cost (−2.9c), with its two legs sitting −2.4c and −7.2c under their Kalshi book mids. If the model is right, that is edge; if the market is right, we would be the cheap side of the venue on every prop fill. Nothing in the record discriminates between those two readings, because there are no fills.

And the largest gap in the system is not a price at all: post-re-aim, **3,792 decisions produced 250 priced baskets (6.6%) and 15 quotes (0.4%)**. The ESPN snapshot gate (1,726 decisions, 45.5%) and FV_MISSING (1,389, 36.6%) remove 82% of flow before price is ever considered.

## Populations and method

- Lifetime journal: 615,201 decisions, Dec 26 19:17Z to Dec 30 ~03:20Z; 30 QUOTE decisions lifetime; **1 transmission ever** (the Dec 29 19:35Z quote, rejected by Kalshi for insufficient shard balance); **0 fills**. Every quote row in the journal is state `unsent`.
- Primary slice (P1): post-re-aim decisions, Dec 29 19:14:33Z (FV-first deploy) onward: 3,792 decisions, 15 QUOTE decisions. Fourteen are from the 19:35–19:57Z window before the balance latch (all game-leg baskets); one is from Dec 30 02:39Z, after the shard transfer and activation (a 2-leg prop basket, priced from unanchored model FV under the split policy).
- Context slice: Dec 29 pre-re-aim flow (86,486 decisions, 0 quotes; LEG_BUILD_FAILED 72.6%, BOOK_COUNT 24.6%) and the Dec 26–27 quote era (15 QUOTEs under the old reserve-tier pricing).
- Four-way assembly per basket: (1) our FV = journaled `fair_no` (presented here as fair YES = 1 − fair_no) with per-leg basis from the journaled legs; (2) presented price = journaled `quote_price` (a NO price; presented YES = 1 − quote_price), margin after fee = fair_no − quote_price − 0.035·p·(1−p) at the verified KXMVECROSSCATEGORY combo maker coefficient; (3) RFQ terms = the requester's target-cost commitment (every P1 quote is a target-cost RFQ; the instrument carries no requester limit price, so the requester's effective ask is "best quote wins" against a fixed dollar commitment); (4) on chain = Kalshi 1-minute candlestick books at the decision minute for the combo market itself (KXMVECROSSCATEGORY) and for each leg market, best bid/ask; replication cost = product of the side-appropriate leg asks. Market reference for FV comparisons is the de-vigged BestBook consensus (Pinnacle counts as an ordinary book in it, per Luc's standing instruction).
- Where a leg of the comparison does not exist, it is counted, not estimated. Funnel `hypothetical_price` values are a shadow pricer's output, not the runner's price, and are labeled "shadow" wherever used.

## Category map (post-re-aim slice)

Decisions by outcome: ESPN_SNAPSHOT_STALE 1,726 (45.5%) · FV_MISSING 1,389 (36.6%) · OUT_OF_BAND 186 · SAME_GAME 152 · QUANTITY_OUT_OF_RANGE 121 · BOOK_COUNT 73 · STALE_INPUT 45 · COMPONENT_BRIDGE 37 · TIMING 33 · **QUOTE 15 (0.4%)** · PER_QUOTE_CAP 12 · QUANTITY_ONE 3.

Legs across the slice (11,679): moneyline 5,317 (45.5%) · points 1,324 · spread 943 · assists 889 · rebounds 801 · threes 528 · assists PROT 482 · total 333 · PRA 274 · threes PROT 270 · rebounds PROT 195 · 1H spread 62 · team total 61 · double-double 54 · 1H total 54 · 1Q total 36 · steals 27 · blocks 20 · 1Q spread 5 · triple-double 4.

Baskets (kind | shape | legs; n, priced, quotes):

| Category | n | Priced | Quotes |
|---|---|---|---|
| game legs, cross-game, 2 legs | 106 | 20 | **10** |
| game legs, cross-game, 4 legs | 82 | 17 | **3** |
| game legs, cross-game, 3 legs | 72 | 21 | **1** |
| prop legs, cross-game, 2 legs | 102 | 8 | **1** |
| game legs, cross-game, 5+ legs | 346 | 139 | 0 |
| prop legs, cross-game, 4 legs | 138 | 39 | 0 |
| prop legs, cross-game, 3 legs | 116 | 1 | 0 |
| prop legs, cross-game, 5+ legs | 67 | 0 | 0 |
| mixed, cross-game, 2 legs | 23 | 4 | 0 |
| prop legs, same-game, 1 leg | 212 | 0 | 0 |
| game legs, same-game, 1 leg | 104 | 0 | 0 |
| no legs journaled (early abstains) | 760 | 0 | 0 |
| remainder (shape unattributed in journal, mostly unpriced) | ~1,728 | ~5 | 0 |

All 15 quotes are cross-game. Same-game baskets are excluded by design. The 5+ leg game baskets price often (139 of 346) and quote never: band, per-quote cap, and component-bridge rules bind before price does.

## The four-way table, post-re-aim quotes (n=15)

All figures in cents per contract, YES terms. Presented − X > 0 means we ask more than X.

| Comparison | n | Median | Range | Reading |
|---|---|---|---|---|
| Margin demanded (presented over FV, after verified fee) | 15 | **+1.70** | +1.23 to +1.97 | The 1c floor working as built |
| Presented − FV (gross) | 15 | +2.33 | +1.90 to +2.76 | |
| Presented − venue combo ask | 7 | **+1.50** | +1.1 to +1.8, 7 of 7 above | We are richer than the venue's own ask in every observable case |
| Presented − leg replication cost | 14 | **+1.70** | −2.9 to +2.5, 11 of 14 above | The one deep negative is the prop quote |
| FV − venue combo ask | 7 | **−0.76** | −1.66 to −0.65, 7 of 7 below | The venue's ask already sits above our FV |
| FV − leg replication cost | 14 | **−0.70** | −4.89 to −0.13, 14 of 14 below | Same, against the leg books |

Worked example, the first quote ever transmitted (Dec 29 19:35Z, CHI@ATL + ORL@CHA moneylines, both legs last-known tape): FV YES 0.3124 · venue combo ask 0.327 · replication cost 0.3234 · **we presented 0.340**. The requester's $10 target buys 32.0 contracts at FV, 30.6 at the venue's ask, 29.4 at our price. We offered the requester fewer contracts than both fair value and the venue's own displayed ask.

Coverage honesty: the combo market had a book at the decision minute for only 7 of 15 P1 quotes (the books are one-sided — asks only; the combo yes_bid was 0.00 in every candle observed — and absent entirely for the other 8). Replication was assemblable for 14 of 15. Dec 26–27 context quotes: combo book 5 of 15, replication 15 of 15; presented − combo ask median +1.0c, presented − replication median +0.8c, margin median +0.70c with one quote at −1.26c (priced through FV under the old tiers). **The re-aim made presented prices more aggressive against the chain than the old pricing was** (roughly +1.5/+1.7c now vs +0.8/+1.0c then), while making the margin uniformly positive. The 1c floor did not make us cheaper than the venue; it made us uniformly, defensibly expensive relative to our own FV, and the venue's ask lives between the two.

## Leg-level gaps

Quoted legs against their own Kalshi book mids at the decision minute (side-corrected): moneyline median −0.08c (n=16), spread median −0.66c (n=18). Our game-leg FVs sit essentially on the venue's leg books. There is no leg-level mispricing story on game legs; the gap opens at the basket level, where our margin stacks on top of a combo ask that already carries its own markup.

Prop legs against the BestBook witness (legs carrying a journaled witness, whole slice): FV by source — anchored_dist_prop mean −3.19c vs witness (n=345), prot_adjusted mean −1.77c (n=230), model_fv_prop median **+11.97c** (n=116), prot_model_fv median **+11.6c** (n=76). Unanchored model FVs diverge from the tape witness by double digits at the median, in both directions across legs (range roughly −35c to +24c). At the anchor line itself, model-minus-market by family: assists +0.35c median (n=364, at market) · rebounds **−5.00c** (n=314) · assists PROT −3.94c (n=271) · rebounds PROT −3.48c (n=114) · threes **−7.63c** (n=227) · threes PROT **−11.88c** (n=173). The models systematically price rebounds and threes under the market at the same line. Game legs against the witness are 0.0c at the median by construction (spread n=310, total n=117): game-leg FV is a function of the consensus, not an independent view of it.

The one prop quote (Dec 30 02:39Z, threes + rebounds legs, both unanchored model FV): FV YES 0.1401, presented YES 0.160, margin +1.51c after fee, replication cost 0.189 — presented **2.9c under** what the same combo costs to replicate on the venue, legs −2.4c and −7.2c under their Kalshi mids. This is the split policy's live prop basis working exactly as ordered; whether it is edge or giveaway is a model-versus-market question that only fills or a closing-line read can settle.

## Lakers slice (HOU@LAL, Dec 29; the quoted basket also carries a MIA@DAL leg)

540 post-re-aim decisions touch a Lakers game; 213 of them post-activation (Dec 30 02:30Z onward). Outcomes: FV_MISSING 368 (68.1%) · OUT_OF_BAND 72 · SAME_GAME 36 · QUANTITY_OUT_OF_RANGE 19 · STALE_INPUT 19 · BOOK_COUNT 11 · QUOTE 2. Post-activation: **193 of 213 (90.6%) FV_MISSING, zero quotes** — the Lakers flow after activation was overwhelmingly baskets with no FV basis (first-half and prop legs), so the Lakers game produced no fired quote for coverage reasons, not price reasons.

The 2 quote decisions are the same basket decided twice (19:52Z, pre-latch): MIA@DAL moneyline (p 0.535, direct tape) + HOU@LAL spread, Houston by over 1.5 (p 0.478, last-known tape). FV YES 0.2559 · presented YES 0.280 · margin +1.70c after fee · replication cost 0.2646, so presented sat **+1.54c over replication**, the same signature as every other game-leg quote. The combo market had no book at that minute, so no combo-ask comparison exists for this basket. (The funnel shadow pricer, on 127 sampled Lakers baskets, tracks the chain closely — presented-minus-ask median 0.0c, n=70 — but those are shadow prices on mostly longshot multi-leg baskets, not runner quotes, and they are not evidence about the runner's price level.)

**Lakers verdict:** nothing Lakers-specific is mispriced. The one real basket was priced like all game-leg quotes, about 1.5c over the chain. The Lakers story is the coverage story: nine of ten post-activation Lakers baskets could not be priced at all.

## The three largest gaps

1. **Presented price vs the venue's own combo ask, game legs: +1.5c median, 7 of 7 cases.** Our FV is under that ask in every case, so the entire gap is our margin stack (1.9c to 2.8c gross) exceeding the markup the chain itself carries (~0.7c to 1.5c over FV/replication). This is the "squeezing too much" candidate, and it is a level effect, not a model effect: leg FVs match the venue's leg books to within a cent.
2. **Prop model FV vs the market: −5c to −12c medians on rebounds and threes at the anchor line; ±double-digit dispersion on unanchored model legs.** The largest valuation uncertainty in the system. It cuts the other way from gap 1: on props we would present cheap against the venue (the one observed prop quote was 2.9c under replication). Unresolvable without fills or a closing-line grade.
3. **The coverage gap: 82% of flow dies before pricing** (ESPN gate 45.5%, FV_MISSING 36.6%), and only 0.4% of decisions reach a quote. The ESPN shadow audit journaled 70 would-quote baskets among the 1,726 blocked, but the audit does not journal the would-be prices, so those 70 cannot enter the four-way table — counted here as missing, not estimated.

## Verdicts by category

- **Game legs, cross-game, 2–4 legs (the live quoting category): too aggressive relative to the venue.** Not relative to our own FV — the margin is the ordered 1c floor, uniformly delivered at 1.23c to 1.97c after fee — but relative to what the requester can pay on the venue's own book for identical risk, in every observable case. If the goal is quotes that take, this category's presented level is the first place to look; the honest counterweight is that combo books are one-sided and half the time absent, and RFQ requesters may not be book-aware.
- **Game legs, cross-game, 5+ legs: no pricing verdict available.** They price (139) and never quote; rules bind first.
- **Prop legs (all families): not aggressive — absent, and cheap where present.** One quote, presented under replication. The risk here is the opposite of squeezing: model FV far from every market reference, direction unresolved.
- **Mixed baskets: no quotes, thin priced sample (4 of 23 two-leg). No verdict.**
- **Same-game: excluded by design. No verdict.**
- **Lakers slice: aligned with the game-leg pattern on its one basket; dominated by the coverage gap.**

## Limits, stated plainly

One quote has ever been transmitted (rejected on account balance) and there are zero fills and zero observed requester accept/reject decisions. "Would have been taken" throughout this report is inference from price comparisons against the venue's displayed books, not observed acceptance. Combo books are one-sided (asks only) and missing at the decision minute for 8 of 15 P1 quotes. Replication cost uses top-of-book leg asks with no depth, and assumes the legs are simultaneously takeable. On-chain books are 1-minute candlestick closes, the closest reconstructable snapshot to decision time, not tick data. The ESPN audit's 70 would-quote baskets carry no journaled prices and are excluded from every price table.

Evidence that would sharpen this: (1) transmitted quotes with venue/requester outcomes — the funded shard now makes this possible, and the first handful of accept/reject observations outweighs every comparison in this report; (2) the ESPN audit journaling its shadow prices, so the 70 would-quotes enter the table; (3) a closing-line grade of the 30 lifetime quote baskets (the CLV bank exists; grading it is separate work); (4) combo book depth, to test whether the venue's ask was takeable in the requester's size or only nominal.
