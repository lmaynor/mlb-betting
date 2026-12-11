# Kalshi futures inventory — can Kalshi bank our futures prices?

**Date:** Nov 19, 2026 (~1:10–1:20 AM CT, live API reads). **Asked by:** Luc, Nov 19, 2026: "I think we can grab futures with kalshi maybe?" **Method:** read-only inventory of Kalshi's public market-data API (`api.elections.kalshi.com/trade-api/v2`, no auth, declared User-Agent), full Sports series catalog (4,304 series) classified systematically, then live event/market probes of ~85 futures series with nested markets, plus orderbook and board-sum checks. Raw samples: `~/workspace/beezy/kalshi-futures-work/` (`series_sports.json`, `probe_summary.json`, `events_raw.json`, `probe2_detail.json`, `kxnflwins_sample.json`).

## Bottom line

**Recommendation: Kalshi as the PRIMARY futures source for the banking P5 wants, starting now; BettingPros stays a supplement for the short list Kalshi does not list (NCAAF championship and conference winner, the Wooden Award, a few NFL stat-leader categories) and as a cross-check board where both exist.** Kalshi lists nearly every futures family in the BNK-13 Appendix A — all six leagues' championships (except NCAAF), conferences, divisions, playoff qualification, win-total ladders, and the major awards — with full fields (every team, not just favorites), real two-sided books on every plausible contender, and 1-cent median spreads on the headline boards. Its access pattern is a solved problem (one nested-events call per series), unlike BettingPros futures, whose offers do not attach to game-day events and whose access pattern is still an open probe in the sibling lane. And doctrine is not an obstacle: the RES-12 Module 8 spec that defines the futures sleeve names Kalshi first among its snapshot sources ("Collect daily snapshots of Kalshi (KXNBA*, KXNFL*), Novig futures, and sportsbook futures"), and the sleeve's consumer (`ev/futures_sleeve.py`) takes venue-tagged implied probabilities, so a Kalshi board slots in as its own venue without touching the props-consensus rule that excludes Kalshi from prop pricing. Every day of delay is permanently lost futures history (P5's premise), and Kalshi is the only source that can start today.

## What "live" means in the tables

Market counts are the current season's open event(s) as of the read. "Two-sided" = a real bid above zero and an ask above the bid on the YES side. Spreads are the median YES bid/ask spread across two-sided markets, in cents. Volume / open interest are lifetime contracts on the event's markets (the API's `volume_fp` / `open_interest_fp`). Seasonality is stated per league: November is in-season for NBA/NFL/NHL/NCAAF/NCAAB and off-season for MLB/WNBA, and the reads reflect exactly that.

## Inventory — team futures

| League | Family | Kalshi series | Markets | Two-sided | Med. spread | Volume | Open interest | Note |
|---|---|---|---|---|---|---|---|---|
| NBA | Champion | KXNBA | 30 (all teams) | 17 | 1.0¢ | 68.5M | 51.9M | Board sums: Σ YES bids 0.92, Σ YES asks 1.22 |
| NBA | Conference | KXNBAEAST / KXNBAWEST | 15 + 15 | 11 / 9 | 1.0¢ | 5.9M / 3.5M | 4.5M / 2.8M | |
| NBA | Division | KXNBAATLANTIC, CENTRAL, SOUTHEAST, NORTHWEST, PACIFIC, SOUTHWEST | 5 each | 2–4 each | 1.0–3.5¢ | 42k–169k | 38k–104k | All six divisions listed |
| NBA | Make playoffs | KXNBAPLAYOFF | 30 | 30 | 2.0¢ | 527k | 320k | Every team two-sided |
| NBA | Win totals | KXNBAWINS | 312 (30 team events) | 258 | 4.0¢ | 3.19M | 1.97M | Threshold ladders ("20+ wins", "25+ wins", …), not single O/U lines |
| NFL | Super Bowl | KXSB | 32 (all teams) | 15 | 1.0¢ | 254.6M | 183.0M | Deepest board in the inventory |
| NFL | Conference | KXNFLAFCCHAMP / KXNFLNFCCHAMP | 16 + 16 | 8 / 11 | 1.0¢ | 15.7M / 18.7M | 12.4M / 13.1M | |
| NFL | Division | KXNFL{AFC,NFC}{NORTH,SOUTH,EAST,WEST} | 4 each | 4 (NFC North sampled) | 1.0¢ | 5.56M (NFC N) | 3.41M | All eight divisions listed |
| NFL | Make playoffs | KXNFLPLAYOFF | 32 | 29 | 1.0¢ | 4.42M | 1.97M | |
| NFL | Win totals | KXNFLWINS | 541 listed / 244 live | 222 | 2.0¢ | 15.0M | 8.2M | Single series, per-team events, "N+ wins" ladders. The per-team series tickers (KXNFLWINS-DEN etc.) are empty legacy shells — the live product is this series |
| MLB | World Series | KXMLB | 30 (all teams) | 30 | 0.7¢ | 417k | 322k | The only MLB board live in November (2027 event already open) |
| MLB | Pennant | KXMLBAL / KXMLBNL | 15 + 15 | 0 now | — | — | — | 2026 markets finalized; no 2027 event yet — lists in spring |
| MLB | Division | KXMLBALEAST, ALCENT, ALWEST, NLEAST, NLCENT, NLWEST | 5 each | 0 now | — | — | — | Same seasonality as pennant |
| MLB | Make playoffs | KXMLBPLAYOFFS | 30 | 0 now | — | — | — | Same seasonality |
| MLB | Win totals | KXMLBWINS-<team> (30 series) | ~4 rungs each | 0 now | — | — | — | Per-team series here (unlike NFL); finalized for 2026 |
| NHL | Stanley Cup | KXNHL | 32 (all teams) | 19 | 1.0¢ | 6.69M | 5.87M | |
| NHL | Conference | KXNHLEAST / KXNHLWEST | 16 + 16 | 11 / 11 | 1.0¢ | 273k / 227k | 215k / 185k | |
| NHL | Division | KXNHLATLANTIC, METROPOLITAN, CENTRAL, PACIFIC | 8 each | 6 (Atlantic) | 1.5¢ | 85k | 70k | All four divisions listed |
| NHL | Presidents' Trophy | KXNHLPRES | 32 | 9 | 3.0¢ | 91k | 87k | BP carries this too |
| NHL | Make playoffs | KXNHLPLAYOFF | 32 | 31 | 3.0¢ | 188k | 131k | |
| NHL | Season points O/U | KXNHLSEASONPTS | 320 (32 team events) | 274 | 7.0¢ | 213k | 127k | Threshold ladders ("70+ points", …) |
| NCAAF | National champion | — | — | — | — | — | — | **No series exists.** Only CFP qualifiers / seed / top-seed (below) |
| NCAAF | Conference winner | — | — | — | — | — | — | **No series.** Kalshi lists conference-championship-game *qualifiers* (KXNCAAF<CONF>QUAL), a different contract |
| NCAAF | Make the CFP | KXNCAAFPLAYOFF | 61 | 24 | 1.0¢ | 4.90M | 2.91M | |
| NCAAF | Top seed | KXNCAAFTOPSEED | 52 | 46 | 1.0¢ | 134k | 96k | |
| NCAAF | Win totals | KXNCAAFWINS | 621 listed / 148 live | 142 | 5.0¢ | 2.41M | 1.31M | 73 team events |
| NCAAB | Tournament champion | KXMARMAD | 74 | 44 | 0.1¢ | 25.9M | 21.9M | Sub-cent pricing exists on this board |
| NCAAB | Final Four | KXMARMADROUND ("Semifinals Qualifiers") | part of 811 | — | — | 410k (all rounds) | 385k | Reach-a-round form, same contract as BP's Final Four future |
| NCAAB | Top seed | KXMARMAD1SEED | listed | — | — | — | — | "March Madness 1 Seeds" |
| NCAAB | Conference (reg. season) | KXBIG10REG, KXACCREG, KXBIG12REG, KXBIGEASTREG, KXA10REG, KXAACREG, KXMWREG, … | event exists | 0 now | — | — | — | KXBIG10REG-26 event is listed with no markets populated yet (mid-November) |
| NCAAB | Win totals | KXNCAAMBWINS | 172 (32 events) | 150 | 8.0¢ | 28k | 23k | |
| WNBA | Champion | KXWNBA | 15 | 8 | 6.0¢ | 2.6k | 2.3k | 2027 event open but thin (off-season) |
| WNBA | Conference | KXWNBAEAST / KXWNBAWEST | — | 0 | — | — | — | Series exist; no events currently listed |
| WNBA | Make playoffs | KXWNBAPLAYOFF | 15 | 3 | wide | 11 | 11 | Effectively untraded right now |
| WNBA | Win totals | KXWNBAWINS | 12 | 0 now | — | — | — | 2026 markets finalized |

## Inventory — player futures (awards, leaders, season totals)

| League | Family | Kalshi series | Markets | Two-sided | Med. spread | Note |
|---|---|---|---|---|---|---|
| NBA | MVP | KXNBAMVP | 54 | 9 | 1.0¢ | Vol 7.80M, OI 6.67M. Two-sided only on real contenders — true of every award board |
| NBA | Def. POY / ROY / Most Improved / Sixth Man / Clutch | KXNBADPOY / KXNBAROY / KXNBAMIMP / KXNBASIXTH / KXNBACLUTCH | 48 / 18 / 49 / 86 / 54 | 7 / 6 / 12 / 15 / 6 | 1.0–3.0¢ (Clutch 12.5¢, vol only 1.5k) | ROY vol 3.48M. Clutch is listed but nearly untraded |
| NBA | Stat leaders | KXNBASTATLEADER (11 events) + KXLEADER{NBAPTS,NBAREB,NBAAST,NBABLK,NBASTL,NBA3PT} | 693 | 75 | 5.0¢ | **Per-game-average leaders** (PPG/RPG/APG/SPG/BPG/3PM) + total double-/triple-doubles. See the settlement caveat: BP's most-X are season *totals* |
| NBA | Finals MVP (extra vs BP) | KXNBAFINMVP / KXNBAFINALS… | listed | seasonal | — | Not a BP family; opens in June |
| NFL | MVP | KXNFLMVP | 49 | 10 | 1.0¢ | Vol 47.4M, OI 36.7M |
| NFL | Off. POY | KXNFLOPOTY (AP series; an unsuffixed legacy twin KXNFLOPOY also exists) | 69 | 10 | 1.0¢ | Vol 6.63M |
| NFL | Def. POY | KXNFLDPOY | listed | — | — | In the catalog with the other AP awards; not separately probed |
| NFL | Off. ROY / Def. ROY | KXNFLOROTY / KXNFLDROTY | 43 / 40 | 14 / — | 1.0¢ | DROTY-27 event carries 40 markets (the unsuffixed KXNFLDROY is an empty legacy shell) |
| NFL | Comeback POY | KXNFLCPOTY | 21 | 8 | 1.0¢ | Vol 2.96M |
| NFL | Super Bowl MVP | KXNFLSBMVP | event exists, 0 markets now | 0 | — | Populates near the Super Bowl |
| NFL | Stat leaders | KXLEADER{NFLPYDS,NFLPTDS,NFLRUSHYDS,NFLRUSHTDS,NFLRYDS,NFLRTDS,NFLINT,NFLSACKS,PINT,APYDS} | 29 (pass yds sampled) | 7 | 3.0¢ | Missing vs BP: most receptions, most tackles, most kicking points |
| NFL | Season O/U totals | KXNFLSEASON{PASSYDS,PASSTDS,RECYDS,RECTD,RSHYDS,RSHTD,REC,…} | 120 (pass yds: 4 threshold events) | 82 | 13.0¢ | Threshold ladders per player ("3000+ / 3500+ / 4000+ pass yards"); wide spreads — these are thin |
| NFL | Next team | in catalog (KXNBANEXTTEAM pattern; NFL equivalent listed) | — | — | — | BP carries "Next Team" for NFL; Kalshi carries next-team series across leagues |
| MLB | MVP / Cy Young / ROY (× AL, NL) | KXMLBALMVP, KXMLBNLMVP, KXMLBALCY, KXMLBNLCY, KXMLBALROTY, KXMLBNLROTY | 49 / 42 / 30 sampled | 0 now | — | All listed; 2026 finalized, 2027 not yet active |
| MLB | Stat leaders (most-X) | KXLEADER{MLBHR,MLBHITS,MLBRBI,MLBRUNS,MLBSTEALS,MLBKS,MLBSTRIKEOUTS,MLBSAVES,MLBWINS,MLBAVG,MLBERA,MLBOPS,MLBWAR,MLBDOUBLES,MLBTRIPLES} | 33 (HR sampled) | 0 now | — | **Broader than BP** (15 leader categories vs BP's 8), same seasonality |
| NHL | Hart / Norris / Vezina / Calder | KXNHLHART (dup KXNHLMVP) / KXNHLNORRIS / KXNHLVEZINA / KXNHLCALDER | 39 / 35 / 48 / 40 | 15 / 7 / 10 / 11 | 1.8¢ / 3.0¢ / 3.5¢ / 1.0¢ | All live now |
| NHL | Conn Smythe | KXCONNSMYTHE | 0 now | 0 | — | Playoff-seasonal (June) |
| NHL | Ross / Richard (extra vs BP) | KXNHLROSS / KXNHLRICHARD | listed | — | — | Points / goals leader trophies BP does not carry as futures |
| NCAAF | Heisman | KXHEISMAN | 52 | 6 | 1.0¢ | Vol 46.7M, OI 33.9M — deep where it matters |
| NCAAF | Season O/U totals | in catalog (3 BP templates) | — | — | — | Threshold-ladder form, same as NFL |
| NCAAB | Player of the year | KXNCAAMBNAISMITH (Naismith) | event exists, 0 markets now | 0 | — | **Not the Wooden Award** — a different NPOY award; see gaps |
| WNBA | MVP / DPOY / ROY / MIP / Sixth | KXWNBAMVP / KXWNBADPOY / KXWNBAROY / KXWNBAMIMP / KXWNBA6POY | 83 / 85 / 20 / 24 / 29 | 4 / 2 / 0 / 0 / 0 | 6.5¢ / 17.5¢ / — | Listed for 2027; books not yet posted in the off-season |
| WNBA | Stat leaders | KXLEADER{WNBAPTS,WNBAREB,WNBAAST,WNBA3PT} | 30 (PTS sampled) | 0 now | — | Same seasonality |

Draft (BNK-13 counts 49 draft specials separately from the 97): Kalshi lists the NBA pick-position family (KXNBADRAFT1…10, KXNBADRAFTOU, KXNBATOPPICK — events exist for the 2026 draft, markets populate in the spring) and the NFL draft family (KXNFLDRAFT1ST is live now: 32 markets, 9 two-sided, 1.0¢ median; first-position-drafted series KXNFLDRAFT{QB,RB,WR,DB,…} are in the catalog). BP-only draft specials (fastest-40 markets, several round-1 position counts) were not matched to Kalshi series. Draft is seasonal either way and is not the sleeve's input; it is noted for the library's completeness, not as a blocker.

## Coverage vs the 97 BettingPros futures (BNK-13 Appendix A)

BP's 97 = 31 team-future templates + 66 player-future templates (conference/division templates expand per league). Against that list:

**Team futures (31): Kalshi covers 28, partially covers 1, misses 2.**
- Covered outright: NBA 5/5, NFL 5/5, NHL 6/6 (incl. Presidents' Trophy and the points ladder), WNBA 1/1, NCAAB championship + Final Four (reach form) + top seed.
- Covered but seasonal (listed, dormant until the season approaches): MLB 5/5 — only the World Series board is live in November; pennant, division, playoffs, and win totals are finalized 2026 markets with no 2027 event yet.
- Partial: NCAAB conference — regular-season conference-champion series exist for the major conferences but their current events carry no markets yet (mid-November).
- **Missed: NCAAF national champion and NCAAF conference winner.** No series exists for either. Kalshi's NCAAF outrights stop at CFP qualification, seeding, and win totals.

**Player futures (66): Kalshi covers ~61, with 5 named misses and two definition differences.**
- Awards: every BP award family is listed — NBA 6/6 (MVP, DPOY, ROY, MIP, Sixth Man, Clutch), NFL AP awards (MVP, OPOY, DPOY, OROY, DROTY, Comeback; Super Bowl MVP seasonal), MLB 6/6 across both leagues (MVP, Cy Young, ROY), NHL 4/4 (Hart, Norris, Vezina, Calder), Heisman, WNBA awards. Award boards carry two-sided books only on plausible contenders (typically 6–15 of 18–86 listed candidates); the tail is listed but untraded, which is also how BP's book boards look in practice.
- Stat leaders: NBA covered via per-game leader markets (definition difference, below); NFL covered except **most receptions, most tackles, most kicking points**; MLB covered and broader than BP (15 leader categories vs 8); WNBA covered (4 leader series); NHL's Ross/Richard are Kalshi extras BP does not carry.
- Season O/U totals: NFL covered as per-player threshold ladders across 8 stat series; NCAAF's 3 templates in the same form.
- **Missed: the Wooden Award (NCAAB).** Kalshi's college player-of-the-year market is the Naismith (KXNCAAMBNAISMITH), a different award with a different voter body. Economically adjacent, contractually distinct — it is not a bankable substitute for a Wooden board.
- Also BP-only: NFL "Next Team" has Kalshi equivalents in other leagues' next-team series; the NFL-specific one was not separately verified.

**Every team is listed.** The specific worry — that Kalshi might list only favorites — does not hold for team outrights: championship, conference, playoff, and win-total events carry the full field (30 NBA / 32 NFL / 30 MLB / 32 NHL teams). What the tail lacks is not listing but two-sided books: e.g., 13 of 30 NBA championship markets are ask-only at 1¢ (bid 0.00 / ask 0.01). A banked snapshot records that honestly (one-sided), the same `price_kind` honesty BNK-12 already specifies.

## The gaps that matter, ranked

1. **NCAAF championship + conference winner — no Kalshi series at all.** If the sleeve ever wants a college-football title board, BP (or another book source) is the only route. This is the one structural hole in an otherwise complete catalog.
2. **MLB and WNBA are dormant in November.** Everything is listed, but beyond the World Series winner there is no live MLB book until spring, and WNBA books are effectively untraded in the off-season. A bank starting today accrues NBA/NFL/NHL/NCAAF/NCAAB immediately and MLB/WNBA when their markets activate — which is still months before BP's unproven futures access pattern is scheduled to land anything.
3. **Thin tails and thin families.** Clutch Player (vol 1.5k), WNBA playoffs (vol 11 contracts), NFL season-total ladders (13¢ median spread), and NCAAB conference champions (events listed, markets unpopulated) are bankable as records but are not yet prices you would grade a sleeve against.
4. **Small named misses:** Wooden Award; NFL most-receptions / most-tackles / most-kicking-points leaders; BP's fastest-40 and some round-1-count draft specials.

## Translation caveats — what a banked Kalshi price is

1. **A Kalshi price is an exchange binary price, not a bookmaker's outright quote.** Each market is a separate YES/NO contract paying $1. The YES bid/ask are two real, tradable sides posted by market participants; there is no house overround set by a book. The bankable implied probability for outcome *i* is a choice the bank must fix by convention: YES mid ((bid+ask)/2) for valuation, YES ask for the cost of buying, YES bid for the cost of laying. The sleeve's entry rule compares P_sim against q_market with an EV term, so the bank should store bid, ask, and last separately (all three are in the API response) rather than collapsing to one number at capture time.
2. **The board does not sum to 1, and the sleeve's devig does not transfer mechanically.** On the NBA championship board at read time, the 30 YES bids summed to 0.92 and the 30 YES asks to 1.22 (the gap lives in ask-only longshots at 1¢). `bank_futures_board` applies an n-way Power devig per (venue, market) board, which assumes a single quoter's overround. For the Kalshi venue the honest construction is: build the board from YES mids, normalize, and treat the Power devig as a no-op-to-light adjustment — or skip devig for the Kalshi venue and let the entry gate's 8pp dislocation bar absorb the ~2–7% mid-board excess. What must not happen is feeding YES asks (sum 1.22) into a devig calibrated for book boards and reading the output as a fair probability.
3. **Fees exist but do not change a banked benchmark.** Kalshi charges trading fees under a per-series schedule (the series objects expose `fee_type` — "quadratic" / "quadratic_with_maker_fees" on the probed series — and `fee_multiplier` 1). Fees matter to execution economics (the sleeve's EV_net ≥ +12% gate, if ever executed on Kalshi, should be computed net of the fee at the trade price), but a banked *price* is a price; no fee adjustment belongs in the snapshot itself.
4. **Settlement definitions differ in named places.** Kalshi settles from named sources per series (the API returns them: e.g., KXSB settles on ESPN / Fox Sports / AP; KXNBA on the governing league). The differences that matter for the sleeve:
   - **NBA stat leaders are per-game averages** (PPG, RPG, APG leaders), while BP's most-points / most-rebounds / most-assists futures are season *totals*. A player can win one and not the other. These are different markets sharing a name — the bank's market vocabulary must not merge them.
   - **Win totals and season totals are threshold ladders, not two-way O/U lines.** Kalshi sells "20+ wins", "25+ wins", … as separate binaries; a book sells one line (e.g., O/U 44.5) at one price. The ladder is strictly richer (it prices the whole distribution), but any single q the sleeve consumes needs a stated rung convention (e.g., the rung whose YES mid brackets 0.50, interpolated). Ladders also contain decided rungs in-season (a "1+ wins" market in Week 12) whose quotes go stale (0.00 bid / 1.00 ask, last price frozen) — the bank records them; consumers must use live rungs.
   - **Award markets settle on the official award** (NFL series are explicitly the AP awards, matching book settlement). NBA/NHL/MLB award series follow their leagues' official announcements. No material divergence from books here.
   - **Sub-cent pricing exists** on some boards (KXMARMAD median spread 0.1¢): prices are not guaranteed to be whole cents.
5. **One-sidedness is information, not a defect.** A 0.00/0.01 longshot quote means "nobody will bid", which the bank should record as a one-sided price (BNK-12's `price_kind` already has the vocabulary), never as a 0.5¢ mid treated as a fair price.

## Doctrine check

- The futures sleeve's own spec (Argon RUL-20261117, Module 8) instructs: "Collect daily snapshots of Kalshi (KXNBA*, KXNFL*, KXNHL*, KXMLB*, KXEPL*, KXUCL*), Novig futures, and sportsbook futures (outrights)." Kalshi is the spec's first-named source. (Soccer note: Kalshi also lists EPL/UCL outrights, per the spec's prefixes; they were outside this inventory's league scope.)
- The standing rule "Kalshi is never in our props consensus" governs the PRD-04 prop-pricing consensus. It does not restrict the futures sleeve: the sleeve consumes one venue's board at a time (`bank_futures_board` groups by (venue, market)), and RES-15's P5 complaint was that *no* futures prices were banked anywhere and no P_sim source exists — a data gap, not a venue prohibition. Nothing found in the registry or memos bars Kalshi prices as the sleeve's market input.
- RES-15 also records that the Module 8 entry thresholds (|P_sim − q| ≥ 0.080, EV ≥ +12%) were Argon's admitted-illustrative numbers and that the P_sim (rest-of-season simulation) source remains unbuilt. Banking prices does not depend on either: P5's argument is to bank before a model exists, because the prices cannot be recovered later.

## Banking path — what already exists and what a snapshot takes

Existing machinery a daily Kalshi futures snapshot rides on, all already in the repo:
- `scripts/kalshi_explore.py` — a prior one-off enumerator over exactly these public endpoints (series → events → markets, no auth) that already reports counts, volume, and open interest per group. The snapshotter is this script's shape, pointed at the futures series set.
- AUT-11's mapping refresh (`ev/ownbettor/propmap.py`) — already performs a full Kalshi series-catalog scan and banks a derived artifact to the bucket (`OwnBettor/mapping/kalshi_props.json`) on a >24h refresh cycle inside the ownbettor-paper job. A futures snapshot is the same pattern with a different series filter and a price payload.
- The Kalshi client stack (`mlb/execution/kalshi/client.py`, `ev/kalshi_rfq_pricer.py`'s verified series handling) — the repo already speaks to this API in production paths; market-data reads need no credentials at all.

Snapshot shape (one row per market per capture, mapping 1:1 onto the sleeve's `FuturesSnapshot`):
`{venue: "kalshi", series_ticker, event_ticker, market_ticker, outcome (yes_sub_title), strike/rung where applicable, yes_bid, yes_ask, last_price, volume_fp, open_interest_fp, status, captured_at}` → sleeve row `{venue, market, outcome, q, quote_ts}` with q derived by the stated convention at read time, not capture time.

Size estimate: the probed core set carries roughly 6,000–7,500 listed markets in-season (NBA ~2,100 incl. stat leaders and win ladders; NFL ~2,700 incl. win and season-total ladders; NHL ~620; NCAAF ~790; NCAAB ~1,060 incl. round-reach; MLB ~1,000 in-season, ~30 in November; WNBA ~250). At one nested-events call per series (~110 series, a few paginated), a full daily snapshot is **~120 requests/day** — smaller than the existing daily Kalshi catalog scan the mapping refresh already performs. Storage is a few MB/day raw. The Module 8 spec asks for daily snapshots; BNK-13 chose weekly for BP. Kalshi daily + BP weekly (if its access pattern lands) compose without conflict, since the sleeve board is per-venue.

## Recommendation

**Make Kalshi the primary futures banking source and start the daily snapshot now; keep BettingPros futures as a supplement for the named gaps (NCAAF championship and conference winner, Wooden Award, the three NFL leader categories) if and when its access pattern is solved, and as a second board where both exist.** The reason in one paragraph: P5's entire premise is that unbanked futures prices are lost forever, and as of today Kalshi is the only source that is simultaneously (a) catalog-complete for the families the sleeve trades — 28 of 31 team templates and ~61 of 66 player templates, full fields, real two-sided books at 1-cent median spreads on the headline boards; (b) mechanically trivial to capture (~120 public requests/day on machinery patterns the repo already runs); and (c) the source the sleeve's own spec named first. BettingPros futures may still land and would add the NCAAF title board and a book-priced cross-check, but waiting for its unresolved access pattern spends the one resource P5 says cannot be recovered: time.

*Verification note: all counts, spreads, volumes, and quotes in this memo are from live API responses captured Nov 19, 2026, ~1:10–1:20 AM CT, saved under `~/workspace/beezy/kalshi-futures-work/`. Prices move; the inventory's structural findings (series existence, field coverage, ladder form, settlement sources) are the durable part.*
