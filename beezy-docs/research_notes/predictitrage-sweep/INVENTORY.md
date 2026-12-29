# Predictitrage Free-Surface Sweep — Inventory (Dec 29, 2026)

Every page below was fetched and read on Dec 29, 2026, at an ordinary research pace. Nothing was rate-limited or blocked. No account exists on the site and none was created; nothing was paid; the operator was not contacted. Two rendering limits: the live gaps table and per-game order books load dynamically and did not render to a text fetch (their column structure and surrounding methodology text did), and per-game prop tables below the first markets were not read line by line. The site's terms bar scraping and redistribution of its market data; this sweep is page reads only. Full findings: REPORT.md in this folder.

## Core pages

| Page | URL | What it is |
| --- | --- | --- |
| Homepage | https://predictitrage.com/ | Most-traded events across exchanges (24h volume, estimated), biggest gaps (both sides under 100¢ across exchanges, after fees). Prices attributed per venue (Polymarket, Kalshi, Novig, Crypto.com, Polymarket US, outcome.xyz for Hyperliquid sports). |
| Gaps | https://predictitrage.com/gaps | Live arbitrage scanner: every pair of the six exchanges compared; columns Market / Buy both sides / Cost / Size at price / Edge (per contract after each exchange's taker fee); "Include covering lines" toggle (term not defined in any readable text). Table body is dynamic and did not render; methodology text around it did. |
| About | https://predictitrage.com/about | What it is, who makes it, how gaps work, fees in prices, data sources, contact. Key lines: "Matching is automatic and can be wrong"; "It's a side project, made for fun. It's free, and it doesn't make money: no ads, no paid plans, no referral links"; prices include the taker fee; volumes are estimates; scores/clocks can lag. |
| Terms and privacy | https://predictitrage.com/terms | Last updated Dec 29, 2026. Information only, not advice; prices/matches "can be late, incomplete or wrong, and two contracts shown together may have different rules"; "don't scrape, resell or redistribute" the market data; no accounts; PostHog analytics, cookieless; Cloudflare hosting; operator anonymous ("the person who runs it"). |

## Guides (all read in full)

| Page | URL | What it establishes |
| --- | --- | --- |
| How prediction market arbitrage works | https://predictitrage.com/learn/prediction-market-arbitrage | Worked example (45¢ Kalshi Yes + 50¢ Polymarket No: 5¢ gross becomes ~2¢ after 2.99¢ fees). Gap log over 97 NFL/NBA/NHL games finished Dec 19-25, 2026: 10,075 gaps ≥1¢ after fees across all pairs; half gone in ~5 s, 88% within a minute, ~1 in 20 lasted ≥5 min, 97% opened after the game started; typical gap worth 33¢ total if the whole top of book were swept, >$10 on ~1 in 8; prices checked every 5 s. Both-sides-lose taxonomy (one leg fills, different settlement, not the same question, access, lockup). Gaps page "leaves out pairs we know could pay less than 100¢ if a player sits out or a match is abandoned, but it can't catch every difference in the rules." |
| Kalshi vs Polymarket: fees, rules and prices | https://predictitrage.com/learn/kalshi-vs-polymarket | Rules table: US access (Polymarket US is separate); taker at 50¢ 1.75¢ vs 1.25¢; maker "None on most sports markets, up to 0.44¢ on big leagues' main lines" vs none; DNP: fair price vs settles as No; postponement: waits 48h then fair price vs 50¢ a side by deadline; tied half: pays nothing vs 50¢ both. Halves shown side by side with no best marked across the two rules. Gap log, Kalshi–Polymarket only: 1,804 gaps ≥1¢ after fees in the same 97 games, at least one in 94 games, ~3/4 gone within 10 s. Last checked Dec 25, 2026. |
| Prediction market fees compared | https://predictitrage.com/learn/prediction-market-fees | Taker table at 10/25/50¢ for all six exchanges (Kalshi 1.75¢, Polymarket 1.25¢, Crypto.com 1.75¢, Novig 0.75¢ pregame / 1.50¢ live, Polymarket US 2.75¢, Hyperliquid flat 0.14¢ at 50¢); formula rate × p × (1−p); maker: Kalshi and Crypto.com a quarter of taker (Kalshi only on big-league main lines, zero on most other sports), Polymarket and Novig zero; Hyperliquid's fee comes out of the payout; PMUS entry is the sports rate at last check, volume tiers exist, rates changed Nov 2026; price-sum thresholds per venue pair (97.00¢ / 95.50¢ / 96.50¢ / 98.00¢). Links Kalshi's and Polymarket's official fee pages. Last checked Dec 25, 2026. |
| Prediction market volume | https://predictitrage.com/volume | Daily-updated compilation of the exchanges' own reports (Kalshi and PMUS daily files, Crypto.com via Nadex bulletin, Novig exchange data, Polymarket and Hyperliquid via DefiLlama). 30 days through Dec 28, 2026: Kalshi 129B contracts (81%), $20.1B, ~$545M fees, $1.84B OI; Polymarket US 17.4B (11%), $3.75B, $114M, $204M; Crypto.com 4.95B (3%, contracts only); Polymarket 4.08B (3%), $2.06B, $27.9M, $327M; Novig 2.87B (2%, −24%), $787M, $19.5M OI; Hyperliquid 773M, $249M, $211K fees. Category mix by exchange (Kalshi parlays 71% of contracts / 15% of money; Novig sports 85% of money). Fees for Kalshi/PMUS are estimates from published rates, rebates excluded; Novig fees not derivable from its reports. Free CSV download of every day (contracts, money, fees, OI; no prices): the site's only structured export. |

## Comparison surface sampled

| Page | URL | What it showed |
| --- | --- | --- |
| Basketball | https://predictitrage.com/sports/basketball | NBA, NCAA, Euroleague and other leagues' slates with per-game edges; league text: winner, spreads, totals, halves and quarters, and player props (points, rebounds, assists); DNP divergence stated (Polymarket settles as No; Kalshi, Crypto.com, Novig, Polymarket US at a fair price). |
| NBA day page | https://predictitrage.com/sports/basketball/nba/2026-12-14 | "No NBA games are listed on more than one exchange for this day" (a past date; compared means listed on 2+ exchanges), plus the same NBA market text. A Dec 29 slate snippet showed one NBA game at 302 events · 127 compared. |
| Event page (NCAA) | https://predictitrage.com/event/2786865/virginia-cavaliers-at-clemson-tigers | Virginia at Clemson, live: 20 events · 10 compared; Winner priced on Novig, Kalshi, Polymarket, Crypto.com, Polymarket US with per-venue fee broken out and both-sides sum (102.9¢); Spread 40 lines and Total 46 lines matched across the ladder, single-venue lines counted and hidden (3 and 8); Overtime market on Kalshi only; "Not listed on Hyperliquid" stated for the event. Taker view default ("Buy now. Taker fee included"); order book body dynamic. |
| Soccer | https://predictitrage.com/sports/soccer | Three-way winner markets across many leagues, per-event compared counts (e.g., 49 events · 5 compared). |
| Hockey (Liiga) | https://predictitrage.com/sports/hockey/liiga | League text: winner, puck lines, totals, periods and goalscorers; overtime counts in full-game bets; shootout adds a goal to the winner's score for totals; DNP divergence restated. |
| Tennis (ITF) | https://predictitrage.com/sports/tennis/itf/2026-12-22 | League text: match winner, set winners, lines on games and sets; retirement divergences (winner pays the player who advances on most; Novig fair price if the first set wasn't finished; undecided sets/games: Polymarket 50¢ each side, Kalshi fair price). |
| Crypto | https://predictitrage.com/sports/crypto | BTC/ETH/SOL/XRP/DOGE/BNB up-or-down (15-min and hourly) with per-series event and compared counts. |
| Event page (BTC) | https://predictitrage.com/event/3060164/btc-2026-12-26t02-00 | Strike ladder ("Above": Kalshi / Poly US / Polymarket columns, per-level price + fee, both-sides sums), "Range" section (186 outcomes), up/down with per-venue gaps and "Not listed" cells; note that the two settlement feeds (CF Benchmarks vs Binance) "can be tens of dollars apart, enough to settle a close level differently." |

## Operator and launch (third-party, recorded as such)

| Source | URL | Facts |
| --- | --- | --- |
| Product Hunt launch | https://www.producthunt.com/products/predictitrage/launches/predictitrage | Launched Dec 25, 2026 (posted Dec 24); launch copy lists five exchanges (Kalshi, Polymarket, Polymarket US, Novig, Crypto.com), Hyperliquid added later; maker quote: "I made this project for fun and intend on keeping it free!" Price $0. |
| Site's own pages | About and Terms above | Anonymous solo operator; contact hello@predictitrage.com and @Predictitrage on X; independent of all six exchanges; no revenue, no accounts, no paid plans, "no plans to change that"; terms updated Dec 29, 2026. |

## Access surface

- **No API, docs, embed, or feed found.** No accounts exist; there is no free/paid tier distinction because there is no tier at all.
- **Only export:** the volume CSV (daily aggregates, no prices), linked from https://predictitrage.com/volume.
- **Terms constraint:** the market data "is here for you to look at: don't scrape, resell or redistribute it." Any use by us is human-paced page reads, which is all the adopted witness checks call for.

## Not established (flagged, not guessed)

- The definition of "covering lines" on the Gaps page (no readable text defines it; the overlapping-strike reading in REPORT.md is inference).
- Any staleness cutoff for a displayed price; which Novig rate (pregame vs live) the gaps engine applies per market state; the matching algorithm itself (keys, fuzzy logic, curation), beyond "automatic."
- Futures and politics/economics comparison surfaces (none found); cross-venue matching of parlay/combo contracts (none evidenced); baseball coverage (not directly evidenced in readable text).
- The operator's identity, and any matching-accuracy track record (none published; the only published measurements are the gap-lifetime counts in the guides).
