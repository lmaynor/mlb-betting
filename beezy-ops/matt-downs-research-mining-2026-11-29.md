# Matt Downs research mining — claims ledger, cross-checks, deltas

Mined Nov 29, 2026 at the owner's direction. Subject: Matt Downs (YouTube @cmattdowns, X @PlusEV), founder of Upside Tools. Only his research output is covered here; his daily picks content is excluded by instruction.

**Evidence levels.** Video transcripts could not be pulled: YouTube's bot check blocked yt-dlp from this machine and no cookies were used. Every claim below is marked with the strongest source actually read:

- **[thread]** — his long X research thread, read in full via Thread Reader (thread 2110180472160481309, Oct 14, 2026).
- **[article]** — his own written versions of the videos, published on upside.tools research pages: "The Sharpest Sportsbook and Exchange, Graded on 27,579 Games" (Oct 14, 2026, the written Part 1), "Beat the Closing Line but Still Losing? The Over Tax" (Oct 27, 2026, the written version of the 252K props video), and "Steam Chasing in Sports Betting: Does It Work? (Backtest)" (Nov 18, 2026, the written version of his steam video).
- **[description]** — the full YouTube description of the named video, including chapters and his methods footnote.
- **[snippet]** — search-result text only; weakest level, flagged where used.

His claims stay attributed to him throughout. The only findings stated as ours are in the cross-check section.

---

## 1. Claims ledger

### (a) The prop over tax

**His claim:** sportsbooks price player-prop overs too high. After the vig is removed, overs hit less often than the price says they should. Exchanges barely show the lean. Measured by grading 252,386 player props against ESPN box scores, September 2024 to October 2026, NFL/NBA/NHL/MLB, closing prices from 6 US sportsbooks (his count in the video methods note), Kalshi prices at kickoff, Novig and ProphetX public trade data, and his own Novig bets. [description: 252K props video]

**By book** (hit rate minus no-vig price, in points; negative means overs hit less often than priced) [article: Over Tax]:

| Book | Over tax | Props graded |
|---|---|---|
| Caesars | −2.3 | 11,259 |
| DraftKings | −1.4 | 215,532 |
| BetRivers | −1.3 | 70,443 |
| Hard Rock | −1.2 | 118,493 |
| FanDuel | −1.1 | 63,256 |
| bet365 | −0.8 | 230,965 |
| Kalshi (exchange) | −0.3 | 21,201 |
| Novig (exchange) | −0.3 | 6,312 |

Headline DraftKings figure: overs were priced to hit 49.6% after devig and hit 48.1% across 215,532 props. [article: Over Tax; thread]

**By sport at DraftKings:** MLB 2.1 points, NFL 1.9, NBA 1.7, NHL 0.3 ("basically nothing"). [article: Over Tax]

**By stat family (worst first):** NFL rushing attempts −3.7, NFL rushing yards −3.3, NBA threes −2.5, MLB hits −2.4, NFL receptions −2.1, NBA points+rebounds+assists −1.8, **NBA rebounds −1.7**. NHL points and NHL assists show no tax at all on 20,000+ props each. [article: Over Tax]

**Which side it favors:** unders, and exchange prices. His stated mechanism: the public loves overs, a sportsbook can charge more for the over and still get action, and devigging does not remove that lean because the lean is inside both prices. On an exchange there is no house setting the price, so there is nothing to lean. [article: Over Tax]

**His practical translations:** an NFL rushing yards over priced only by sportsbooks is about 3 points less likely than the board says, "roughly 6% of EV that was never there"; his quick rule is to knock about 3% off the EV shown on a sportsbook-only over; one video chapter is titled "A +4% Over Is Really Closer to −2%." [article: Over Tax; description: 252K props video]

**Internal inconsistency, flagged:** the thread says "Kalshi showed none of that lean and Novig about half of it" [thread], while the article table puts both exchanges at −0.3 against DraftKings' −1.4 (half of DraftKings would be −0.7, and "none" would be 0.0). The three tellings do not reconcile exactly; treat the exchange figure as "small, somewhere between 0 and −0.7," not a precise −0.3.

### (b) CLV grading: whose close, and why

**His claim:** closing line value is only as good as the closing number you grade against. Grade against an exchange close (Novig or Kalshi) with real money behind it, not the sportsbook close a tracker defaults to. [article: Over Tax]

**His metric:** for bets that beat a book's close by 2 or more points, what share of that edge actually showed up in results. Worked example from the article: a book closes an over at a fair 52%, you got 49%, a 3-point edge on paper; if those bets hit 52% the edge was 100% real, at 51% it was 67% real, at 50% only 33% real. The test ran on more than 100,000 bets that beat a sportsbook's close, each graded against the box score. [article: Over Tax]

**Results by whose close** [article: Over Tax]:

| Closing line graded against | Unders: share of edge real | Overs: share of edge real |
|---|---|---|
| DraftKings | 95% (49,769 bets) | 33% (53,495 bets) |
| FanDuel | 89% | 34% |
| Novig | 109% (4,612 bets) | 142% (2,856 bets) |

So in his numbers, 3% of CLV on an over graded against a sportsbook close was really about 1%, while the same overs graded against Novig's close showed no discount at all.

**His own receipts:** from 1,790 of his own prop bets [article: Over Tax]. On his NFL player-prop overs placed on Novig, he beat his tracker's closing line 82% of the time; that CLV implied +$968 on $49,092 risked; he actually lost $7,072 (259 overs, and he flags the small sample himself). His NFL unders beat the close 66% of the time, CLV implied +$191, and he made +$2,733 (198 bets). When 129 of those NFL bets were regraded against Kalshi's price at kickoff instead of the tracker's close, the overs' CLV fell from +3.9% to +0.7% while the unders stayed at +1.4%. Same bets, same results; only the grading line changed. [article: Over Tax; description: 252K props video]

**Method notes:** every price had the vig removed with the Probit method before comparison [thread]. His baseline finding is that the closing line itself is accurate at every major book: at DraftKings, sides that closed around 67% won 68% of the time, around 75% won 74%, around 89% won 90%; and in the 9,907 games where the line moved 3 or more points between open and close, the side it moved toward was priced 51.2% at the open and 57.5% at the close and won 58.0% of the time. [thread; article: Sharpest]

### (c) Exchange thinness: when an exchange price counts

**His criterion is cumulative dollars traded in that market before the game, not the size resting now.** He is explicit that the "amount you can bet at this price" shown under an exchange price on his own tool is money still available, which cannot tell you whether the market cleared his bar; a thin number there is only a prompt to check. [article: Over Tax]

**His numbers** (share of edge that was real, split by traded volume) [article: Over Tax]:

- ProphetX: under $100 traded, 52% real; $100 to $1,000 traded, 47% real; **$1,000 or more traded, 133% real**.
- Novig: under $1,000 traded, 79% real (he flags: smaller sample, wide error bars); **$1,000 or more traded, 134% real**.
- Base rates: 62% of Novig props had $1,000+ traded before the game; the median ProphetX prop had $55 traded.

His summary: once real money hits a market, the exchange close is the sharpest number available; before that, a thin ProphetX price was no better than the sportsbook it disagreed with.

**Kalshi gap, stated plainly:** he publishes no traded-volume split for Kalshi. Kalshi appears in his work as a grading close (the kickoff regrade above) and tied with Novig in the prop head-to-head (section d), but there is no "Kalshi counts above $X traded" number anywhere in the sources read.

### (d) Sharpest book: ranking and metric

He ran two tests, because the first could not separate anyone.

**Test 1, accuracy:** does each book's devigged closing price match realized hit rates? Every major book passed. FanDuel and DraftKings closed 12,883 pro games with nearly identical accuracy, and no sportsbook could be separated from another on closing prices alone. [thread; article: Sharpest]

**Test 2a, game lines, speed ("who the market follows"):** for each game, take each book's price 24 hours, 6 hours, and 1 hour before the start; when a book disagreed with the rest, measure how far the rest of the market moved toward that book by the close. 100% means the market always ended where that book already was; 0% means it never moved toward it. Built from every line move on 6,087 games timed to the second (1.1 million+ moves), 8 sportsbooks plus Kalshi, ProphetX, and Novig. [thread; article: Sharpest]

| Book | Share of its disagreement the market closed toward it |
|---|---|
| Novig | 68% (89% at the 6-hour mark) |
| Kalshi | 36% |
| FanDuel | 31% |
| Fanatics | 20% |
| Caesars | 7% |
| BetMGM | 6% |
| DraftKings | 5% |
| bet365 | 0% |
| BetRivers | −1% |
| Hard Rock | −3% |

Detail: in the 1,147 games where Novig and Kalshi disagreed, the rest of the market closed almost entirely on Novig's side. Kalshi and FanDuel did their best work a full day out, where the market moved roughly halfway toward each. [thread]

**Test 2a split by sport** [article: Over Tax]: MLB moneylines, Novig 76%, ProphetX 31%, Polymarket 27% (2,455 games). NHL, Polymarket 64%, Kalshi 45%, FanDuel 28%, DraftKings −19% (1,438 games). NBA, Polymarket 49% and FanDuel 44% essentially tied, Kalshi 33% (1,322 games). College football, ProphetX 40%, Novig 30%, Polymarket 28%. NFL cannot be ranked yet: only 79 games have full line history this season, error bars around ±20 points. Caveat he states: Novig and ProphetX trade history only starts in summer 2026, so both are missing from the NBA and NHL figures.

**Test 2b, props, head-to-head:** when two books close the same player at the same line with different prices, the box score decides who was closer. Graded every time two books were 2+ points apart, which happened more than 400,000 times. Result is the share of edge that was real when a price beat that book's close [thread; article: Sharpest]:

| Book | Share of edge real (props) |
|---|---|
| Novig | 121% (7,468 matchups across 875 games) |
| Kalshi | 91% |
| FanDuel | 68% |
| DraftKings | 63% |
| Caesars | 52% |
| bet365 | 47% |
| BetRivers | 43% |
| Hard Rock | 31% |

Under 50% means the other book had the better number. Novig went head-to-head with DraftKings on 6,247 props and the results sided with Novig; it did the same against FanDuel, bet365, BetRivers, and Hard Rock, and finished level with Kalshi. [thread]

**His final fair-value weights** (the blend whose fair price lands closest to the close, a book earning weight for being early and right and nothing for repeating another book) [thread; article: Sharpest]:

- Game lines: Novig 7.5; FanDuel 1.1; Kalshi 1.1; DraftKings 1; ProphetX, Polymarket, DK Predictions, Pinnacle, Circa, 4Cx, Tailgate, BetOnline 1 each; Caesars 0.3; BetMGM 0.1; Fanatics 0.1; everything else off.
- Player props: Novig 7; Kalshi 7; DraftKings 1.4; ProphetX 1.4; Pinnacle 1.4; FanDuel 1; Caesars, PropBuilder, Rebet, Shuffle, Fliff, Sleeper 0.5 each; bet365 0.3; Hard Rock 0.1; everything else off.

**His two judgment overrides, stated by him:** books that limit winning bettors quickly are capped at the minimum (0.1 in the final sets) no matter how their lines graded, because a price sharp money is barely allowed to bet has never really been tested; and books with only about a week of history (ProphetX, Polymarket, Pinnacle, Circa, others) are parked near FanDuel and DraftKings until there is enough data to rank them. [thread; article: Sharpest]

**His operating rules that come with the ranking:** set the required book to Novig, or Kalshi on props, so the book carrying the weight is actually pricing the line; require a minimum of 3 sportsbooks on a line so one stale price cannot create an edge by itself; grade your own CLV against where Novig and Kalshi closed. [thread]

### (e) Parlays and pick'em

**His tracked results** (his own Pikkit tracker, every settled bet, 2022 to October 2026) [description: Parlay video]:

- 7,259 parlays: +$18,085 profit, which is $34.66 made per $1,000 risked.
- 7,680 straight bets: +$30,498 profit, $21.85 per $1,000 risked.
- Expected value per dollar, graded against Pikkit's closing line: parlays +2.8%, straights +0.6%.
- Excluded from the straights: his exchange market-making (6,692 bets taking both sides on Novig and ProphetX, +$2,588).

**The math he teaches:** a parlay multiplies whatever is in each leg, vig or edge. At +3% per leg with independent legs at even money: 2 legs +6.1%, 3 legs +9.3%, 6 legs +19.4%. Parlaying −110 coin flips instead multiplies the vig: a 6-leg parlay costs about 24% of every dollar. $300 spread on 3 straight bets makes about the same as $100 on one parlay of the same 3 legs, in expectation. [description: Parlay video]

**Pick'em break-evens:** on PrizePicks, Underdog, DraftKings Pick6, and Betr, a 3-pick power slip paying 6x needs about 55% per leg to break even, the same as paying −122 on every pick. The Pick6 written guide (his site) shows the same arithmetic: a 3-pick at 6x must hit 1 time in 6 (16.7%), which spread across three legs is about 55% per leg; any leg the market prices above 55% is a good leg, any leg below is costing money. [description: Parlay video; article: Pick6 live betting]

**Where parlaying breaks, per him:** legs carrying the sportsbook over tax (section a), same-game parlays (his compounding math assumes independent legs), and any leg that is not +EV against a sharp price such as Novig or Kalshi. [description: Parlay video]

**Sizing and variance claims:** his worst parlay stretch would have been a $46,000 hole if every parlay had been sized at his average straight-bet size (a what-if he states as such); the lesson he draws is that parlays must be sized much smaller than straights, on Kelly logic. His losing-streak figures are simulated, per his own footnote. [description: Parlay video]

### (f) Sample size and variance math

All from the Over Tax article, assuming even-money bets at equal stakes [article: Over Tax]:

- With a real 3% edge: 38% chance you are still down after 100 bets, 17% after 1,000 bets, 5% after 3,000 bets.
- With 3% CLV on sportsbook overs, where only about 1% of the edge was real: still down 38% of the time after 1,000 bets and 29% after 3,000; it takes about 27,000 bets to be 95% sure you are ahead. Video chapter title: "A 1% Edge Needs About 27,000 Bets." [description: 252K props video]
- His own small-sample warning from the thread: one week of data told him sportsbooks were off by 4 to 6 points on props; a quarter million props later, the real gap was half a point. That is why the study used 27,579 games and 252,387 props: "the major books close within a point of each other, and small samples lie when the gaps are that thin." [thread]

### (g) Steam chasing and live betting

**Definitions, his:** steam is a fast, sharp move in a line. The sharpest books move within seconds of sharp money arriving; slower books keep dealing the old price for minutes, sometimes longer. Steam chasing is betting that old price at the slow book before it catches up. [article: Steam]

**What counts as steam, and the trigger hierarchy:**

- The trigger is a **Pinnacle** move toward the bet. **FanDuel** is second. In his backtest, Pinnacle's moves paid at DraftKings, BetMGM, ProphetX, and Novig; FanDuel's paid at DraftKings and BetMGM. [article: Steam]
- **Exchange moves alone do not count.** When Novig, Kalshi, or ProphetX moved on their own, the old prices did no better than a normal +EV bet, even when two or three of them agreed. His stated reason: exchange prices change every few seconds as orders come and go, so a single move often means nothing. Exchange moves only helped when Pinnacle had moved too. Following the exchanges gives more plays, not better ones. [article: Steam]

**The backtest** (every price change from October 10 to 28, 2026, replayed across 281 games, player props and moneylines; +EV old prices taken at six big US books: DraftKings, FanDuel, BetMGM, Caesars, Fanatics, Hard Rock; each graded against the closing line) [article: Steam]:

| Condition | Beat the closing line |
|---|---|
| Right after Pinnacle moved toward the bet | 76.9% (1,547 plays) |
| Same books and EV, no Pinnacle move | 64.9% |
| Right after Pinnacle moved the other way | 57.2% |
| After a Pinnacle move, plays showing under 1% EV | 71.0% |

His read: the Pinnacle move by itself was worth about 12 points of beat-the-close rate, and it held even for plays showing under 1% EV, because the displayed EV had not caught up to the move yet.

**How long the lag lasts** (median time until the book moved or pulled its old price, after Pinnacle moved) [article: Steam]:

| Book | Median lag |
|---|---|
| Fanatics | 2.7 minutes |
| Caesars | 3.8 minutes |
| FanDuel | 15.8 minutes |
| DraftKings | 18.1 minutes |
| Hard Rock | 38.6 minutes |

45.7% of old prices were gone within 15 minutes. His rule: if you see a steam play, take it or let it go, because waiting usually means the price is gone.

**Extreme example he documents:** Franz Wagner points+rebounds, October 28. At 1:04 PM, FanDuel, Fanatics, and ProphetX all pulled the 30.5 line within about a minute of each other and Novig's under jumped from −115 to −174. DraftKings and Hard Rock pulled it by 2:52 PM. BetMGM was still dealing under 30.5 at −105 at 3:24 PM, more than two hours after the first move. That BetMGM price was the steam chase. [article: Steam]

**His three rules:** (1) follow Pinnacle first and FanDuel second; an exchange moving by itself is mostly noise. (2) Only bet the old price; if your book has already moved or is showing a different line, there is nothing left to take. (3) Keep the size small: about a quarter Kelly, spread across the books you have, because books know what steam chasing looks like and betting small keeps accounts open longer. [article: Steam]

**His tool setup numbers** (how he configures his Steam Chaser to match the backtest): reference books Pinnacle and FanDuel with books-moved set to 1 or more; a 1-hour window; a 1% minimum move; minimum EV set to 0; sorted by most recent. For game lines, the slow book is usually Novig, so take the main number only and move fast. [article: Steam]

**His worked examples** [article: Steam]:

- Karl-Anthony Towns over 12.5 rebounds: FanDuel moved the over from −112 to −136, fair price after the move −117, Novig still selling the old price at −104 with only $205 available at that number. Downs bet $100; Towns had 16 rebounds; the bet paid $196.07.
- Jamal Murray over 28.5 points plus rebounds: FanDuel moved −108 to −118, fair −105, Novig still at +102. Murray finished with 34.
- Matthew Golden touchdown (Thursday Night Football): Pinnacle moved +176 to +150 and 15 other books moved with it; Betr was still paying +256 against a fair price of +180, a +27.1% EV price. Golden scored.

**Live betting claims:** his free playbook's third step is titled "Live Betting Is Where The Books Lag Behind The Most" [snippet: upside.tools/playbook]. The detailed live-betting write-up on his site (DraftKings Pick6 live strategy, Nov 18, 2026) is about a different practitioner, Alex, who streams as Cine on Upside's Twitch, so these numbers are Alex's as reported by Downs' site, not Downs' own tracker: up $7,341.58 on Pick6 in November 2026 at a 39.86% ROI, with live betting the biggest reason. The mechanism claimed: once games start, sportsbooks adjust on every possession while Pick6's live lines move more slowly, leaving a short window where a leg is much more likely to hit than Pick6 prices it; a live +EV slip usually lasts seconds, not minutes. [article: Pick6 live betting]

---

## 2. Cross-checks against our own data

### Check 1 — His over-tax direction on NBA rebounds overs, against our BettingPros bank

**CONFIRMED, in direction and in size.**

What we hold: the Build 1 joined rebounds panel (BettingPros lines joined to realized box-score rebounds), 95,805 player-games across the 2021–2026 seasons, each row carrying the panel's devigged closing probability for the over at the modal closing line and the realized outcome.

Our numbers: across all 95,805 graded rows, overs were priced at a mean no-vig probability of 49.64% and hit 47.85%. That is an over tax of **1.79 points** (approximate standard error 0.16 points). It is positive in every season in the panel: +2.62 (2021), +2.16 (2022), +1.45 (2023), +1.89 (2024), +1.21 (2025), +0.28 (2026, partial season, 3,699 rows). The same test on the panel's single-book opening prices gives +1.75 points.

His number for the same family: NBA rebounds at DraftKings, −1.7 points (hit rate minus price). Our panel is a multi-book median close at the modal line rather than DraftKings alone, so the two figures are not the same measurement; but they land within a tenth of a point of each other, in the same direction, on independent data. His claim that NBA rebounds overs are overpriced by roughly 1.5 to 2 points at sportsbooks holds in our bank.

### Check 2 — His exchange thinness criteria vs our standing depth bars

**MEASURING A DIFFERENT THING. Neither stricter nor looser; the two can disagree in both directions.**

His bar is a property of the market's history: cumulative dollars traded in that exchange market before the game ($1,000+ traded is where his ProphetX and Novig closes became trustworthy). It answers the question "has real money tested this price?"

Our bars are properties of the book at the moment of decision: the NBA paper desk requires at least $250 of resting depth on the Kalshi book before it will take a signal, and Stage 0 Gate 0 uses a $500 touch-depth bar. They answer the question "can we actually get filled at this price, in size, right now?"

A market can pass his test and fail ours (heavy trading all day, $12 resting when we want to trade) or pass ours and fail his (a fresh market with a large resting quote and almost nothing traded). His criterion is about trusting a price as a reference; ours is about executing against it. One gap worth naming: nothing in our current bars measures how much has traded in a Kalshi market, and nothing in his measures whether size is available now. They are complements, not substitutes.

Also note: he publishes no traded-volume threshold for Kalshi at all, so there is no Kalshi-specific version of his bar to compare ours against.

### Check 3 — His sharpest-book ranking vs the panel BestBook actually carries for NBA

**CONFIRMED, with two gaps. The panel carries every book he weights at 1.0 or higher on props.**

From the normalized BestBook NBA tape banked Nov 29, 2026, the books present include: DraftKings (dk), FanDuel (fd), Kalshi (kalshi), Novig (novig), ProphetX (px), Pinnacle (pin), Polymarket (polymarket), BetRivers (brs), Hard Rock (hr), BetMGM (mgm), Fanatics (fan), and others (bally, bov, dkp, novigp, onyx, parx, pb, rebet, s888, stake, tsb, ub, b105, bwy).

Against his prop weights: Novig (7) present, Kalshi (7) present, DraftKings (1.4) present, ProphetX (1.4) present, Pinnacle (1.4) present, FanDuel (1) present. Against his game-line weights, the same six plus Polymarket (1) are all present. The two books carrying three quarters of his game-line weight and the overwhelming share of his prop weight, Novig and Kalshi, are both in the panel.

Gaps: Caesars (0.5 on props, 0.3 on game lines) and bet365 (0.3 on props, 0 on game lines) do not appear under recognizable codes in the Nov 29 NBA tape, and neither does Circa (1.0 on game lines). A Downs-weighted fair blend is buildable from the BestBook panel today; it would be missing only small weights.

---

## 3. Deltas — where his findings, if they hold, would change something we run

Recommendations only. Nothing below has been changed.

1. **Prop CLV grading convention.** Our rebounds grading measures EV at the close against the book panel's close. If Downs is right, grading overs against a sportsbook-panel close overstates realized edge by roughly two thirds (his 33%-real figure for overs at DraftKings; our own panel confirms the underlying 1.8-point tax on rebounds). Where a Kalshi close exists for the same line (KXNBAREB), grading prop CLV against the Kalshi close, or reporting the share-real split by side alongside headline CLV, would make the Dec 12 shadow read harder to fool.

2. **Rebounds shadow read, split by side.** STACK+E's edge (204 bets, EV-at-close +5.54%) is currently read as a single number. Given that our own bank shows a 1.79-point over tax on exactly this family, the Dec 12 decision read should split fires by side. If the edge concentrates in overs whose prices come from sportsbook closes, part of what looks like staleness edge may be the tax, which does not pay out the way CLV says it should. (The fundamental rebounds build already concluded the family's edge reads as market microstructure rather than a fundamental mispricing; the side split is the cheap test that separates those two stories.)

3. **Witness blend weights for the prop singles desk.** The desk's BestBook witness blend is currently an unweighted panel view. Downs' prop weights (Novig 7, Kalshi 7, DraftKings 1.4, ProphetX 1.4, Pinnacle 1.4, FanDuel 1) are a concrete, published prior, and Check 3 confirms the panel carries all of those books. Worth testing as a candidate weighting against our current blend on banked tape before any adoption; his weights were fit to land closest to the close, which is a benchmark objective, not an edge objective, so they should be treated as a hypothesis, not a setting.

4. **A traded-volume condition next to our depth bars.** His $1,000-traded bar and our $250/$500 resting-depth bars measure different things (Check 2), and the staleness screener and prop desk currently only have the depth side. Adding cumulative traded volume in the Kalshi market as a witness-quality field is cheap from our own tapes. Whether his $1,000 threshold predicts anything for Kalshi specifically is **UNTESTABLE-cheap**: he published no Kalshi volume split, and testing it would take a graded join of Kalshi market volume against realized prop outcomes over a real sample, which is a study, not a lookup.

5. **Steam trigger hierarchy for the staleness screener.** The screener keys on panel consensus movement. Downs' backtest says the identity of the mover matters more than the move: a Pinnacle-led move was worth about 12 points of beat-the-close rate, and exchange-led moves (Novig, Kalshi, ProphetX, even several agreeing) added nothing over a normal +EV price. If that holds, the screener's witness logic should record which book moved first and weight Pinnacle- and FanDuel-led moves above exchange-led ones. One caution against over-reading him here: his lag numbers (DraftKings median 18.1 minutes) are pregame sportsbook lags. They do not contradict Gate A's in-play finding (Kalshi repricing in a median 8.8 seconds); they are a different regime and should not be quoted across it.

6. **Pick'em break-even in Gambly slip construction.** His ~55% per leg break-even for a 3-pick power slip paying 6x is plain arithmetic, and it matches the fixed-payout math our promo work already uses. No change suggested; noted because his tracked sample (7,259 slips) is the largest public one we have seen put next to that arithmetic, and his parlay-versus-straight EV-per-dollar gap (+2.8% vs +0.6%) was graded against his tracker's close, which section (b) says flatters overs-heavy slips. Treat his parlay outperformance figure as an upper bound.

---

## 4. Credibility appendix

**What is self-reported.** All of it, at one remove or another. His personal results come from his own Pikkit tracker exports (7,259 parlays, 7,680 straights, 1,790 prop bets in the receipts section). The big studies were run, by his own account in the thread, "through Claude on my own computer," with his bet history and read-only access to internal data sources, meaning Upside's proprietary in-house odds feed. The code, the raw extracts, and the grading pipeline are not published. Nothing in the research has been independently reproduced except the one claim we could test ourselves (Check 1, which confirmed).

**The conflict.** Downs is the founder of Upside Tools, and the research is the product's marketing: the fair-value weights ship as presets in his paid tool, the steam research launches a feature (Steam Chaser) that sits on the top Diamond plan, the videos carry his tool's trial links and a Novig promo code, and he discloses referral links in the video descriptions. Plans run $59.99 to $199.99 a month per a third-party review. This does not make the numbers wrong, and Check 1 cuts in his favor; it does mean every study was published by the person selling the tool the study recommends, with no outside audit, and the studies that exist are the ones that make the tool's approach look right. Studies that found nothing would not be on the site.

**What is independently verifiable.** The over-tax claim is verifiable and, on NBA rebounds, verified against our own bank (Check 1). Novig and ProphetX trade data and Kalshi prices are public per his methods notes, so the exchange-side studies are reproducible in principle by anyone willing to rebuild the pipeline. His personal profit figures (+$18,085 parlays, +$30,498 straights, the −$7,072 NFL overs month) are not verifiable; they rest on his tracker alone. His worked steam examples name real games, prices, and timestamps (the Wagner timeline, the Towns bet with a stated $205 available and a $196.07 payout), which makes them checkable against banked tapes in principle, though we did not re-grade them.

**Rounding and retelling drift.** The numbers move slightly between his tellings: 252,386 props in the video methods note, 252,387 in the thread and Part 1; Kalshi's over-tax lean is "none" in the thread, −0.3 in the article table, "about half of Novig's" nowhere consistent. Read his figures as rounded retellings of one underlying analysis, not as a frozen table; the second decimal place is not load-bearing in any of them.

**Independent practitioner data point (owner-supplied, Nov 29, 2026).** An X user, Kirby (@KirbyGuy123), posted a one-month tracker graph showing +$6,663 at +13.5% ROI on $100 units, from "live betting and steam chasing" only, and wrote that his strategy is inspired by @PlusEV (Matt Downs) videos: "tweaked some things personally but it's all in plain sight for 70% of it." Logged here as a practitioner data point consistent with Downs' steam claims. It is **self-reported and unaudited**: a tracker screenshot, no bet list, no denominator. The implied volume math: at 13.5% ROI, +$6,663 implies roughly $49,000 wagered in the month; at flat $100 units that is roughly 490 unit bets, about 16 bets a day. Two cautions: winning months get posted and losing months mostly do not, so a single posted graph carries survivorship bias; and at roughly 490 bets, Downs' own variance math (section f) says a month like this is well inside what luck alone can produce at a small real edge, so the graph is weak evidence about the size of any edge even if every number on it is honest.
