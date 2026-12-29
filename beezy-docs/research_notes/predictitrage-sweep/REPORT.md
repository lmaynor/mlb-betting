# Predictitrage Free-Surface Sweep — Research Note (Dec 29, 2026)

Ordered by Luc, Dec 29, 2026, 11:50 AM CT: "Do the full sweep of Predictitrage like SGPLab, then adopt what we can." Constraints honored throughout: public pages and free resources only; no account exists to create and none was; nothing paid; the operator and every exchange uncontacted; ordinary research pace; nothing was rate-limited or blocked. Two limits are recorded where they bind: the live gaps table and per-game order books load dynamically and did not render to a text fetch, and the site's terms bar scraping, so this sweep is page reads only, which is also all our adoption below ever calls for.

## What Predictitrage is

Predictitrage (https://predictitrage.com/) is a prediction-market aggregator and arbitrage finder: it matches the same contract across six exchanges, shows each outcome's price per venue with the venue's taker fee folded in, totals volume across exchanges, and ranks cross-exchange pairs whose two sides cost under 100¢ after fees ("gaps"). It is an anonymous solo side project, launched on Product Hunt on Dec 25, 2026, four days before this sweep. It is free by design and by stated intent ("no ads, no paid plans, no referral links, and no payment for order flow... There are no plans to change that"), has no accounts and no paid tier, publishes no API, and its terms say of the market data: "It is here for you to look at: don't scrape, resell or redistribute it."

Standing verdict: Predictitrage is a **witness and a method source only**. Every price it shows is market-derived, so by doctrine none of its prices or gap rankings enters any price, gate, or model input of ours. Its terms independently bar the programmatic use that a feed would require. What is adoptable is its fee and rules documentation, its gap-lifetime measurements, its match-transparency habits, and its matched pair set as an outside check on our own cross-venue matching, read by a person at research pace.

## Free surface (complete enumeration of what could be established)

- **Exchanges harmonized (6):** Kalshi, Polymarket, Crypto.com, Novig, Polymarket US, Hyperliquid (whose sports contracts trade on outcome.xyz, per the site's terms; homepage prices attributed to outcome.xyz are Hyperliquid's). Polymarket US is treated as a separate exchange everywhere on the site: its own prices, its own fee line, its own volume line. The Product Hunt launch copy (Dec 24-25, 2026) listed only five exchanges; Hyperliquid was added after launch.
- **Comparison pages:** the homepage (most-traded across exchanges, biggest gaps), the Gaps scanner, per-sport and per-league slate pages, per-day league pages, per-event (game) pages, and a crypto section.
- **Guides (4, all read in full):** How prediction market arbitrage works; Kalshi vs Polymarket: fees, rules and prices; Prediction market fees compared; Prediction market volume. Plus About and Terms/privacy, read in full.
- **One structured export:** the volume page's free CSV of daily per-exchange contracts, money, fees and open interest. It contains no prices. No other API, export, embed, or feed was found anywhere on the site.

## Venue and market coverage

Categories evidenced on compared pages: **sports and crypto**. No politics or economics comparison surface was found (searches of the domain return nothing; the volume page's own taxonomy is Sports / Crypto / Parlays / Other, and the compared pages I could read are sports and crypto only). Parlays/combos are counted in the exchange volume statistics but no cross-venue matching of combo contracts was evidenced; combos are venue-native constructions and the gap surface is single contracts. Futures (season winners and the like) were not evidenced on any readable page; slate and event pages are day-based.

Market depth within a game is much deeper than game winner:

- **Basketball** (site's own league text): "the winner, spreads, totals, halves and quarters, and player props such as points, rebounds and assists." A Pacers-Lakers slate showed 302 events with 127 compared (listed on 2+ exchanges) across venues.
- **One NCAA game read in full** (Virginia at Clemson, Dec 29, 2026): 20 events, 10 compared; Winner priced on five venues with fee broken out per venue; **Spread: 40 lines; Total: 46 lines**, matched line by line across the ladder, with single-venue lines hidden from the gap view ("3 priced on one exchange only are hidden: they can't have a gap"); an Overtime market listed on Kalshi only.
- **Hockey** (Liiga page text): winner, puck lines, totals, periods and goalscorers.
- **Tennis** (ITF page text): match winner, set winners, and lines on games and sets.
- **Soccer:** three-way winner including draw, across many leagues (Premier League down to Thai and Indonesian leagues on the page read).
- **Crypto:** up/down on 15-minute and hourly windows, above/below strike ladders, and range markets (one BTC event carried 186 range outcomes), across BTC, ETH, SOL, XRP, DOGE, BNB.
- Sports breadth beyond the above: NFL and NCAAF (the gap study universe and the homepage), cricket (homepage). Baseball was not directly evidenced in readable text and is not claimed.

Per-game match transparency is a habit worth copying: every slate and event states "N events · M compared," where compared means listed on more than one exchange, and single-exchange lines are explicitly counted and hidden rather than silently dropped.

## Matching methodology (what the site discloses, and what it does not)

Disclosed, in full: "Matching is automatic and can be wrong. Read the contract on each exchange first." (About). The terms add: "Prices, sizes, fees, scores and gaps are collected and matched automatically. They can be late, incomplete or wrong, and two contracts shown together may have different rules."

Not disclosed anywhere readable: how events are paired (no deterministic keys, no fuzzy-matching description, no curation process), how outcomes are aligned when names or structures differ, any match-accuracy measurement, and any staleness cutoff for a displayed price. Prices are checked every 5 seconds (arbitrage guide); scores and game clocks "can run behind the real game" (About).

### Resolution-rule differences: the critical section

The site does **not** systematically compare contract rules, and it does not claim to. What exists instead is a documented set of divergences in the guides, plus three concrete mitigations:

1. **A reactive exclusion list on the Gaps page.** "It leaves out pairs we know could pay less than 100¢ if a player sits out or a match is abandoned, but it can't catch every difference in the rules." The list is, by its own wording, pairs they *know* about: learned, hand-kept, and necessarily incomplete the day a new divergence appears.
2. **Suppressed "best" marking where rules are known to differ.** For first-half winner markets, Kalshi pays nothing on either team if the half ends tied while Polymarket pays 50¢ on both, so "Predictitrage shows both prices side by side but doesn't mark a best one across the two rules."
3. **The guides document the main divergences**, which is genuinely useful as a checklist:
   - Player doesn't play: Polymarket settles the prop as No; Kalshi, Crypto.com, Novig and Polymarket US settle at a fair price. (So a Polymarket prop and a fair-price venue's prop are *not* the same contract whenever DNP is possible, and their prices *should* differ.)
   - Postponement: Kalshi waits up to 48 hours, then settles at a fair price; Polymarket pays 50¢ a side if not played by the market's deadline.
   - Half ends tied: Kalshi pays nothing on either team; Polymarket pays 50¢ on both.
   - Tennis retirements: on most exchanges the match winner pays the player who advances, but Novig settles at a fair price if the first set wasn't finished; for undecided sets and games, Polymarket pays 50¢ on each side and Kalshi pays a fair price.
   - Crypto settlement feeds: a BTC event page notes the two reference feeds (CF Benchmarks vs Binance) "can be tens of dollars apart, enough to settle a close level differently," while still presenting the venues' prices in one table.
   - The generic trap, named in the arbitrage guide: "'Wins the game' and 'wins in regulation' look alike in a list."

Assessment: the handling is **partial, manual, and reactive**. The display layer still sums both sides of pairs whose equivalence rests on the exclusion list having caught the divergence, and the terms put the residual risk on the reader. For our purposes this is the central caution of the sweep: a Predictitrage pairing is evidence that two contracts *look* alike to an automatic matcher, never evidence that they resolve alike. Any pair we ever rely on needs our own rules check, which is the discipline our fail-closed joins already impose internally.

## Gap methodology

- **Definition:** both sides of one question, bought on two different exchanges, cost less than 100¢ together after each exchange's (taker) fee. Every pair of the six exchanges is compared. The table's columns: Market, Buy both sides, Cost, Size at price, Edge (per contract, after fees).
- **Depth:** top of book only. "Size at price" is what is offered at the best price right now; the arbitrage guide tells the reader "Look at how many contracts are for sale at each price. The smaller number is your limit." Nothing behind the top quote is modeled.
- **Refresh:** prices checked every 5 seconds; gaps logged continuously.
- **"Include covering lines" toggle:** the label is on the Gaps page; no readable page defines it. The reading most consistent with the site's own ladder markets is pairs of non-identical lines whose payoff regions overlap so the combined minimum payoff is still 100¢ (for example Yes over a lower strike on one exchange plus No over a higher strike on another; the overlap pays 200¢). Recorded as inference, not established, and the class is not adopted (below).
- **Their own gap measurements** (the site's log; 97 NFL, NBA and NHL games that finished Dec 19-25, 2026):
  - 10,075 gap events of 1¢ or more after fees across all exchange pairs (arbitrage guide). Between Kalshi and Polymarket alone: 1,804, with at least one in 94 of the 97 games, about three quarters gone within 10 seconds (Kalshi vs Polymarket guide). The two counts reconcile only by universe (all pairs vs one pair); neither page says so, and a careless reader will trip on it.
  - Half of all gaps were gone within about 5 seconds; 88% within a minute; about 1 in 20 lasted five minutes or longer; **97% opened after the game had started**.
  - "Buying everything offered at the best prices would have made 33¢ in total on the typical gap, and more than $10 on about 1 in 8."
  - Stated limits, to their credit: "These are also gaps on screen, not trades: some would have closed before anyone could fill both sides," and the 5-second check cadence misses shorter gaps.

Read plainly: the cross-venue gap surface is real, frequent, and almost entirely an in-game, seconds-lived, top-of-book phenomenon whose typical total value is tens of cents. It is a latency-and-access game. We have neither two-sided cross-venue execution access nor a reason to build for it; what the measurements give us is a prior (cross-venue disagreement on game markets is mostly in-game noise) and a witness, not a lane.

## Fee model (fees guide, last checked Dec 25, 2026)

Most venues use fee = rate × price × (1 − price). Taker fee on one sports contract:

| Exchange | At 10¢ | At 25¢ | At 50¢ | Implied rate |
| --- | --- | --- | --- | --- |
| Kalshi | 0.63¢ | 1.32¢ | 1.75¢ | 0.07 |
| Polymarket | 0.45¢ | 0.94¢ | 1.25¢ | 0.05 |
| Crypto.com | 0.63¢ | 1.32¢ | 1.75¢ | 0.07 |
| Novig, before the game | 0.27¢ | 0.57¢ | 0.75¢ | 0.03 |
| Novig, live | 0.54¢ | 1.13¢ | 1.50¢ | 0.06 |
| Polymarket US | 0.99¢ | 2.07¢ | 2.75¢ | 0.11 |
| Hyperliquid | 0.14¢ | 0.14¢ | 0.14¢ | flat; taken from the payout, buying is free |

Maker fees: Kalshi charges a quarter of its taker fee on the main lines of the big leagues (up to 0.44¢ at 50¢) and nothing on most other sports markets; Crypto.com charges makers a quarter of taker; Polymarket and Novig charge makers nothing. Game pages offer a Taker/Maker toggle; the Gaps page is taker-only. PMUS's table entry is "the rate its sports markets listed when we last checked"; PMUS charges high-volume traders less and changed its rates in November 2026. The guide links Kalshi's and Polymarket's official fee pages as the authorities.

Consequences the guide itself draws (at ~50¢ on both sides, prices must sum under): Kalshi+Polymarket 97.00¢; Kalshi+Polymarket US 95.50¢; Kalshi+Crypto.com 96.50¢; Polymarket+Novig pregame 98.00¢.

### Where their after-fees math can mislead a reader about takeability

1. **Taker basis.** A maker pays less or nothing on the same legs, so a listed gap understates what a maker could capture and overstates what a slow taker can: the binding constraint is the ~5-second median lifetime, which no fee table captures.
2. **Top-of-book size.** The Edge column is per contract at the displayed size; their own log puts the typical gap's total sweep value at 33¢. A reader who multiplies edge by their intended size is inventing depth the page never showed.
3. **PMUS's listed rate.** Volume-tier pricing means PMUS-inclusive gaps are computed at a rate many actual traders don't pay, in the conservative direction, and the rate itself changed a month before the guide's check date.
4. **Novig's split rate.** Pregame and live taker rates differ by 2×; which one the gaps engine applies to a given market state is not stated in any readable text.
5. **Hyperliquid's fee is a different kind of cost** (a share of the payout, not an at-purchase fee); folding it into the same "+ fee" column makes cross-venue cost comparisons look more uniform than they are.
6. **Capital lockup is disclosed but not priced**: the guides warn money is tied up until settlement and that a 2¢ gap tonight differs from 2¢ next year, but the Edge number carries no time term.

None of this is hidden by the site; most of it is stated in its own guides. The point for our note is that their after-fees standard, while the right shape (net of both venues' fees, which matches our executable-line doctrine), is a *screen*, not a takeability proof, by the site's own evidence.

## Volume context (their compilation of the exchanges' own daily reports; 30 days through Dec 28, 2026)

Kalshi: 129B contracts (81% of the six), $20.1B money, ~$545M estimated fees, $1.84B open interest. Polymarket US: 17.4B (11%), $3.75B, $114M, $204M. Crypto.com: 4.95B (3%; contracts only, its report has no prices). Polymarket: 4.08B (3%), $2.06B, $27.9M, $327M. Novig: 2.87B (2%), $787M, $19.5M OI, contracts down 24% against the prior 30 days. Hyperliquid: 773M (<1%), $249M, $211K fees. Category mix worth remembering: on Kalshi, parlays were 71% of contracts but 15% of money, sports 13% of contracts and 35% of money, crypto 14% and 45%; on Novig, sports were 48% of contracts and 85% of money. Their fee estimates for Kalshi and PMUS are published rates applied to reported trades, rebates excluded; Novig's fees "depend on details its reports leave out," and Novig does not appear in their fees-by-month table at all.

## Operator

Anonymous ("Predictitrage and the person who runs it," terms). A side project, made for fun; contact is hello@predictitrage.com or @Predictitrage on X. Launched on Product Hunt Dec 25, 2026 ("I made this project for fun and intend on keeping it free!"). Terms last updated Dec 29, 2026, the day of this sweep, so the site is actively maintained. Published research: the two gap measurements embedded in the guides (above) are the whole track record, one week of games, honestly caveated. There is no accuracy track record for the matching itself, and the terms disclaim one: prices and matches "can be late, incomplete or wrong," the site is provided as is, and it "can change or go offline at any time." Anything we adopt must survive it disappearing tomorrow; everything adopted below is a check we run ourselves, with the site as witness or pointer, never as a dependency.

## Mapping to our lanes

### Cross-venue witness for Kalshi pricing (MAK-02 / S2 world)
S2's actual surface is Kalshi RFQs, which Predictitrage does not see at all; there is no RFQ or combo surface on the site. The witness value is one step over: for Kalshi **game markets** (winner, spreads, totals, the ladders we also price from BestBook), their event pages show where Kalshi sits against PMUS, Novig, Polymarket and Crypto.com after fees, refreshed every 5 seconds, with the matched-set denominators printed. Limits, all binding: top-of-book only; web pages only (terms bar scraping, so this can never be a feed); props carry the DNP non-equivalence; pairings are automatic and unproven. Within those limits it is a legitimate outside disagreement witness, read manually on a named game.
- **Witness check W-P1 (specified, not run):** our PMUS plan already calls for an aligned cross-venue shadow (Stage 3, behind the Stage 2 key blocker). Before trusting our own cross-venue matcher, run it and Predictitrage over the same named slate of NBA/NFL games and compare the matched pair sets (Kalshi↔PMUS and Kalshi↔Novig, game markets only). Bar: at least 95% pair-set agreement, with every disagreement traced to a named cause (identity, market taxonomy, or a rules divergence of the documented classes). Their set is the witness; our matcher stands or falls on its own joins, and any pair in *their* set that our rules check rejects is a B-J1 registry entry, not an error to be averaged away.

### MAK-01 Novig paper maker lane (Jan 1 gate read)
The gate is a measurement of the paper cohort and the restarted Lane 3 clock; Predictitrage publishes no Novig-specific gap statistics, so there is no gap-pattern evidence to bring to it, and none is claimed. What does bear:
- **Witness check W-P2 (specified, not run):** before the gate read, verify the lane's Novig fee and DNP assumptions against Novig's own published rates and rules, using the site's fees guide and league pages as the pointer. The site's claims to check: Novig taker ≈0.75¢ at 50¢ pregame and ≈1.50¢ live, maker zero, and DNP settling at a fair price (the fair-price class, not Polymarket's settle-as-No). MAK-01's unreconciled residue is DNP-class (7 NBA DNP in the archived cohort), so the DNP classification is the load-bearing half of the check. Any lane assumption that differs from Novig's own documents gets flagged in the gate read; the site's numbers are never the authority, Novig's are.
- Context only, not a gate input: Novig's contract volume fell 24% in the last 30 days and its open interest is $19.5M across the exchange (their compilation of Novig's own reports). A shrinking venue is relevant background for a lane decision, recorded as such.

### Polymarket US vs Polymarket international
Checked explicitly, per the brief: the site **distinguishes them rigorously**. Separate exchange in the venue list, separate fee line (2.75¢ vs 1.25¢ at 50¢), separate volume line (17.4B vs 4.08B contracts), and the guides repeat that polymarket.com does not take US positions while PMUS is the regulated US exchange. No harmonization claim found anywhere on the site conflates them. Our PMUS state (close-only access, keys undelivered, Stage 2 blocked) is unaffected by anything here; the site's Kalshi↔PMUS comparisons are the closest public analogue to our planned Stage 3 shadow, and its gap-lifetime findings are a prior for that shadow: on outright game markets, expect disagreement to be mostly in-game and seconds-lived, which is exactly what a 14-day aligned shadow is designed to measure properly on our own capture.

### The canonical-join borrow
Their identity layer is the same problem class as our cross-book canonical IDs, solved more loosely than we solve it. Two borrows and one caution:
- **Borrow B-J1 (known-non-equivalence registry):** an explicit, reason-carrying registry of pair classes that look identical and resolve differently, consulted by the join itself, seeded with the five documented classes: (i) DNP: settle-as-No (Polymarket) vs fair price (Kalshi, Crypto.com, Novig, PMUS); (ii) tied half: 50¢ both sides vs nothing; (iii) postponement: 50¢ by deadline vs wait-48h-then-fair-price; (iv) tennis retirement variants (advance vs fair price; 50¢ vs fair price on undecided sets/games); (v) divergent settlement feeds on crypto levels. Settling test: on a banked cross-venue slate, the join suppresses or flags exactly the seeded classes and no others; a seeded-class pair that passes the join unflagged fails the test. This strengthens our fail-closed alias discipline by giving "known non-equivalent" a first-class home instead of leaving it in lane memory, which is where MAK-01's DNP lessons currently live.
- **Borrow B-J2 (match denominators at the point of use):** every cross-venue comparison output carries its compared/uncompared counts ("N events · M compared"; single-venue lines counted, not vanished), the way their pages do. Our joins already count misses internally; the borrow is surfacing the counts on the witness or shadow report itself, so a reader sees the denominator before the conclusion. Settling test: any cross-venue witness report that lacks both counts fails review until they are added.
- **Caution B-J3 (do not relax toward their model):** automatic matching plus a reactive blocklist is how a bad pair reaches a ranking silently. Our standard (unmapped flow is counted and carried as its own class, never dropped and never force-matched, per the MAK-02 filter spec) is strictly stronger. Nothing in this sweep argues for loosening it; their terms page is the argument for keeping it.

### Fee-model check against what we know
- Their Kalshi taker numbers reproduce our known formula exactly (rate 0.07 × p × (1−p); 1.75¢ at 50¢). No contradiction.
- **Kalshi maker fee is the one open item.** Our side carries it as unmeasured. The site publishes a specific schedule: a quarter of taker on big leagues' main lines, zero on most other sports markets, with Kalshi's official schedule linked as the authority.
  - **Check W-P3 (specified, not run):** read Kalshi's published maker fee schedule and settle it. If the site's reading is right, our Kalshi maker cost models stop carrying the fee as an unknown and S2/MAK-02 economics get a concrete per-market fee line; if it is wrong, the site's maker view is downgraded as a witness everywhere. The settling document is the venue's own, so the check is cheap and decisive either way. The site's number is recorded here as a *claim to verify*, not adopted as fact.

### Contradictions and flags (flagged, not resolved)
1. **Kalshi maker fee (theirs vs ours):** they publish a schedule; we carry the quantity as unmeasured. Not a contradiction of a number we hold, but a gap they claim to close. W-P3 settles it at the venue.
2. **Site-internal, minor:** the launch copy lists five exchanges, the live site six (Hyperliquid added post-launch); and the two gap counts (10,075 all-pairs vs 1,804 Kalshi–Polymarket) sit in different guides with no reconciliation on either page. Both are recorded so nobody here cites the wrong one.
3. **Checked and clean:** PMUS vs Polymarket (no conflation, above); Kalshi taker formula (exact match, above). No contradiction found between any Predictitrage number and a number in our registry or models. Their gap-lifetime picture (in-game, seconds, top-of-book) is consistent with, and sharper than, the latency picture our own Kalshi work assumes.

## Adoption summary

Full buckets are in the summary report (~/workspace/beezy/PREDICTITRAGE-SWEEP-2026-12-29.md). In brief: adopt now = the checks and borrows recorded in this note (W-P1 pair-set agreement witness, W-P2 Novig fee/DNP verification before the MAK-01 Jan 1 gate, W-P3 Kalshi maker-fee verification at the venue, B-J1 known-non-equivalence registry, B-J2 match denominators at point of use) and the standing cautions (a pairing is not an equivalence; gaps are a screen, not takeability; PMUS is never Polymarket in any citation). Standing reference = the named pages for named questions (in the report). Not adopted = gap rankings as trade signals (no two-sided access; PMUS close-only; the surface is a seconds game by their own log), any price as a pricing or gate input (doctrine; also market-derived and top-of-book), any scraping or feed-building on their pages (their terms bar it), and the undefined "covering lines" gap class. No exception to doctrine is requested.
