# Predictitrage Sweep and Adoption Pass — Dec 29, 2026

**Outcome in plain words.** Predictitrage's whole free surface was read: the aggregator itself, its gaps scanner, four guides, its volume compilation, and its about and terms pages. There is nothing to buy and no account to create: it is a free, anonymous side project that launched four days ago. It matches the same contract across six exchanges and ranks the pairs whose two sides cost under a dollar after fees. Five findings matter. The biggest is a warning, not an opportunity: their matching is automatic and their protection against pairing two contracts that only *look* alike is a hand-kept list of pairs they already know are different, so a pairing from this site is never proof the two contracts resolve the same way. **No Predictitrage price or gap enters any price, gate, or model input of ours.** What we adopt is checks and habits: use their matched set as an outside witness for our own cross-venue matcher, verify two fee facts at the venues before the Novig gate read, and give "known non-equivalent contracts" a registry of their own in our join discipline. Research note: ~/workspace/research_notes/predictitrage-sweep/REPORT.md and INVENTORY.md.

## The free surface

- **Six exchanges harmonized:** Kalshi, Polymarket, Crypto.com, Novig, Polymarket US (kept rigorously separate from Polymarket everywhere), and Hyperliquid (sports via outcome.xyz; added after the Dec 25 launch, which listed five).
- **Coverage:** sports and crypto comparison pages; no politics or economics surface found. Depth is real: full spread and total ladders matched line by line (40 spread lines and 46 total lines on one college basketball game), halves and quarters, hockey periods and goalscorers, tennis set and game lines, player props (points, rebounds, assists in basketball), and crypto strike ladders and ranges. Per game, the site prints how many events exist and how many are actually compared, and hides single-exchange lines from the gap view instead of dropping them silently.
- **Access:** no accounts, no tiers, no API, no feed. The only structured export is a free CSV of daily volume, fees and open interest by exchange, with no prices in it. The terms bar scraping and redistribution of the market data, so all use by us is page reads.

## The five findings that matter

1. **Resolution equivalence is handled reactively, not systematically.** Matching is automatic ("Matching is automatic and can be wrong," their About page). The Gaps page "leaves out pairs we know could pay less than 100¢ if a player sits out or a match is abandoned, but it can't catch every difference in the rules." The documented divergences are material: a player who doesn't play settles as No on Polymarket but at a fair price on Kalshi, Crypto.com, Novig and Polymarket US; a tied half pays 50¢ on both teams on Polymarket and nothing on Kalshi (for halves they show both prices but refuse to mark a best); postponements and tennis retirements diverge the same way. A list learned from past accidents is exactly how a bad pair reaches a ranking silently, and it is the failure mode our fail-closed joins exist to prevent.
2. **Cross-venue gaps are real, tiny, and gone in seconds.** From their own log of 97 NFL, NBA and NHL games finished Dec 19-25: 10,075 gaps of 1¢ or more after fees across all exchange pairs; half gone within about 5 seconds; 88% within a minute; 97% opened after the game started; and sweeping the entire top of both books on the typical gap would have made 33¢ in total. This is a latency-and-access surface, not a pricing signal, and we have no two-sided cross-venue execution to chase it with in any case.
3. **The matching depth makes their pair set a usable outside witness.** Because they match ladders and props, not just game winners, and print their denominators ("20 events · 10 compared"), their matched set on a named slate can check our own cross-venue matcher's pair set before we trust it (witness check W-P1, in the research note: at least 95% agreement, every disagreement traced to a named cause).
4. **They publish a Kalshi maker-fee schedule we carry as unmeasured.** A quarter of the taker fee on big leagues' main lines, nothing on most other sports markets, with Kalshi's official schedule linked as the authority. That is a claim to verify at the venue, not a fact to adopt (check W-P3): if it holds, our Kalshi maker cost models stop carrying the fee as an unknown.
5. **The operator is four days old, anonymous, and explicitly fragile.** Launched on Product Hunt Dec 25, 2026; a side project "made for fun"; terms updated the day of this sweep; data offered as is, matches admitted fallible, site "can change or go offline at any time." Everything adopted below is a check we run ourselves with the site as witness or pointer, never a dependency.

## Mapping to our lanes

- **MAK-02 / S2 (Kalshi):** Predictitrage does not see Kalshi RFQs or combos at all, so it touches S2 only as an outside witness on Kalshi game markets (winner, spreads, totals) against Polymarket US, Novig, Polymarket and Crypto.com, read manually on a named game. Limits: top-of-book only, 5-second polling, web pages only.
- **MAK-01 Novig (Jan 1 gate read):** no Novig gap statistics exist on the site, so no gap evidence is brought to the gate. What bears is verification (check W-P2): the lane's Novig fee and DNP assumptions get checked against Novig's own documents before the gate read, using the site as the pointer. Its claims: taker about 0.75¢ at 50¢ before the game and 1.50¢ live, maker free, and DNP settling at a fair price. The DNP half is load-bearing, since MAK-01's unreconciled residue is DNP-class. Novig's shrinking volume (contracts down 24% in 30 days, $19.5M open interest, from Novig's own reports via the site) is recorded as context, not a gate input.
- **Polymarket US:** checked explicitly, the site never conflates PMUS with Polymarket international: separate prices, fees (2.75¢ vs 1.25¢ at 50¢), and volume (17.4B vs 4.08B contracts). Their Kalshi–PMUS comparison is the closest public analogue to our planned Stage 3 aligned cross-venue shadow, and their gap findings are a prior for it: expect disagreement on outrights to be mostly in-game and seconds-lived, which is what a 14-day shadow on our own capture is designed to measure properly.
- **Canonical joins:** two borrows. B-J1, a known-non-equivalence registry: pair classes that look identical and resolve differently get a first-class, reason-carrying home that the join itself consults, seeded with the five documented classes (DNP, tied half, postponement, tennis retirements, divergent crypto settlement feeds); settling test in the note. B-J2, match denominators at the point of use: every cross-venue comparison we publish carries its compared and uncompared counts, the way their pages do. And a caution, B-J3: do not relax toward their model; our counted-miss, never-force-match standard is strictly stronger.

## Contradictions

- **Kalshi maker fee (theirs vs ours):** they publish a schedule; we carry the quantity as unmeasured. A gap they claim to close, not a number of ours they contradict. W-P3 settles it against Kalshi's own fee schedule.
- **Site-internal, minor:** launch copy lists five exchanges, the live site six; and two gap counts (10,075 across all pairs vs 1,804 for Kalshi–Polymarket) sit in different guides unreconciled. Both recorded so nobody here cites the wrong figure.
- **Checked and clean:** the PMUS/Polymarket separation (no conflation anywhere), and the Kalshi taker formula (their 1.75¢ at 50¢ is exactly rate 0.07 × p × (1−p), matching ours). No Predictitrage number contradicts any number in our registry or models.

## Adoption buckets

**1. Adopt now, recorded in the research note (~/workspace/research_notes/predictitrage-sweep/):**
- W-P1: pair-set agreement witness for our own cross-venue matcher (bar: ≥95% agreement on a named slate, every disagreement traced to a named cause), feeding the PMUS Stage 3 shadow prep.
- W-P2: Novig fee and DNP verification against Novig's own documents before the MAK-01 Jan 1 gate read, with the site as pointer.
- W-P3: Kalshi maker-fee verification against Kalshi's published schedule, settling a quantity we carry as unmeasured.
- B-J1: the known-non-equivalence registry for cross-venue joins, seeded with the five documented divergence classes, with its settling test.
- B-J2: compared/uncompared counts on every cross-venue comparison output we produce.
- The standing cautions: a pairing is not an equivalence; a gap is a screen, not takeability; Polymarket US is never cited as Polymarket.

**2. Standing reference (consult on demand, free, no account):**
- The Gaps page (https://predictitrage.com/gaps) for a live read on whether Kalshi is off-market on a named game right now.
- Event pages for cross-venue price context on a named game, with the fee broken out per venue.
- The fees guide (https://predictitrage.com/learn/prediction-market-fees) for cross-venue fee schedules, verified at the venue before any use in a cost model.
- The Kalshi vs Polymarket guide (https://predictitrage.com/learn/kalshi-vs-polymarket) for the rules-divergence table whenever a cross-venue pair is under consideration.
- The volume page and its CSV (https://predictitrage.com/volume) for venue share and liquidity context (Kalshi 81% of contracts; PMUS second and growing; Novig shrinking).

**3. Not adopted, with reasons:**
- Their gap rankings as trade signals: we have no two-sided cross-venue execution access (Polymarket US is close-only, keys undelivered; Polymarket international takes no US positions), and their own log shows the surface is a seconds-lived, top-of-book game whose typical total value is 33¢.
- Any price from the site as a pricing or gate input: market-derived, top-of-book, and automatically matched; doctrine limits it to witness duty.
- Any scraping, feed, or programmatic pull from their pages: their terms bar it outright.
- The "covering lines" gap class: the term is defined nowhere readable; on the most consistent reading these are overlapping-line pairs (middles), not pure arbitrage, and we do not trade them.
- No exception to doctrine is requested.

## Method and limits

Comb discipline throughout: every claim above carries the evidence the page itself printed (their fee table and check dates, their gap log's game count and window, the exchanges' reported volumes). The live gaps table and per-game order books load dynamically and did not render to a text fetch; the sweep worked from the methodology text, guides, and the pages that do render, and the research note flags each place a fact could not be established (the covering-lines definition, the matching algorithm, any staleness cutoff, futures and politics coverage) rather than filling it in. The site's own terms bound the whole sweep: prices and matches can be wrong, matched contracts may have different rules, and nothing shown is a promise of profit.
