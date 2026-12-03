# BNK-19: Natural Stat Trick keyed API bank

Pulled Dec 2, 2026, through the keyed data API at data.naturalstattrick.com (the website itself still blocks this machine; the keyed host does not). The key lives in Secret Manager and was used in memory only. Nothing in this folder contains the key or a keyed URL.

## The QoC and QoT answer

The keyed API does not expose quality of competition or quality of teammates in any response this key can open. That is a firsthand census, not an inference:

- The standard on-ice player table has exactly 55 columns: player, team, position, games, TOI, and per-60 rates plus percentages for Corsi, Fenwick, shots, goals, expected goals, scoring chances, and the high, medium, and low danger tiers, closing with on-ice shooting and save percentage, PDO, zone starts, and zone faceoffs. No column measures the quality of the opponents faced or the teammates skated with. This matches the RES-33 extracts census exactly.
- The per-player report (playerreport) returns an individual table, an on-ice table, and a teammate view. None of the three carries a QoC or QoT field, and the strings QoC and QoT appear nowhere in any page the API returned, including the full single-game report.
- The one surface that could not be inspected is the relative player table (rate=r), the other plausible home for competition measures. The key refuses it: HTTP 401 on the official test parameters with only the rate changed. Until the key's full approval lands, that table's columns stay unverified either way.

What the API does expose for teammate structure is real: the player report's teammate view (v=t) is a full WOWY table, one row per teammate, with TOI together, TOI away, and with/without splits for CF%, FF%, SF%, GF%, xGF%, and every scoring-chance and danger-tier percentage, in both directions (the subject without the teammate, and the teammate without the subject). A complete example is banked: Scott Clemmensen, 2011-12, even strength, 32 teammate rows by 82 columns. It costs one page per player per situation, so it is a spot and sample tool at current token prices, not a bulk source. Costed below.

## The entitlement finding

The key is live, but only for the six official test queries, verbatim. Every deviation we probed returned HTTP 401 with an 11-byte body: changing the season alone, the situation alone, the rate alone, the TOI filter alone, or the home/away split alone, on playerteams; changing the season alone on teamtable. Authentication is not the issue: the same test query returns 200 with the key in the query string or in the nst-key header, under our declared user agent or a default one. This matches the owner's note that the key's full approval is still pending. The puller stopped on the first 401 by design, which is how the limit was found for the price of one page.

Total spend for the whole lane: 21 pages, 210 tokens of the 2,600 token budget (13 diagnostic probes, 1 discovery attempt, 1 relative-table probe, 6 banked test pages). The ledger and per-page manifest are in this folder (pull_state.json, manifest.csv), counts only.

## What is banked

Under `nst/testset/`, raw HTML saved beside the parsed tables, every file asserted key-free:

| Page | Contents |
|---|---|
| playerteams, 2008-09, 3v3, on-ice rates | 87 players by 55 columns, with the NHL player id attached per row |
| teamtable, 2012-13, 5v4, counts | 30 teams by 72 columns |
| playerreport v=p, player 8460492, 2010-11 window, 4v5 | 2 tables: individual (7 season rows by 32) and on-ice (7 by 52) |
| playerreport v=t, Scott Clemmensen, 2011-12, even strength | the WOWY teammate table, 32 rows by 82 columns |
| games, Toronto, 2012-13 playoffs, 5v5 | 7 games by 59 columns |
| game, 2017-18 game 21138 | the full game centre: about 490 tables, shift-level and per-player, 4.7 MB of HTML |

Two structural notes. The player report returns one row per season across the player's career, not only the requested window: the 2010-11 request returned 2007-08 through 2013-14 season rows. And the game report is a data dump in table form, hundreds of small tables; treat it as a per-game source of last resort.

## Cross-checks against the MoneyPuck bank (BNK-18)

- Team counts agree exactly. NST teamtable 2012-13 at 5v4 against MoneyPuck's 2012 team summary at 5on4, joined on team (29 of 30 matched by name; the thirtieth differs only by a punctuation variant, St Louis Blues): Corsi for, Fenwick for (unblocked attempts), goals for, and TOI are identical for all 29 teams, maximum difference 0.00. NST situation labels are from the subject team's perspective, so NST 5v4 is MoneyPuck 5on4, and the two sources' raw counts are interchangeable at the same manpower state.
- Expected goals do not agree, by design. NST xGF against MoneyPuck xGoalsFor on the same 29 teams: mean absolute difference 2.50 goals, maximum 7.46 (Pittsburgh: NST 27.30, MoneyPuck 26.23). Two different xG models, already flagged in BNK-18. Never mix the two xG flavors in one column.
- Player identity joins directly. NST player ids are NHL ids: the 87 ids on the 2008-09 page include 5 who also appear in the RES-31 qualified list (Sidney Crosby, Evgeni Malkin, Kris Letang, Drew Doughty, Zach Bogosian), and all 5 name-match their NST rows exactly. The overlap is small only because the entitled seasons predate the RES-31 window by 16 years. When the seasons overlap, the join is the same player_id key BNK-18 already uses.
- Definition reminders that still apply: NST even strength bundles 4v4 and 3v3 with 5v5 (MoneyPuck separates manpower states), and NST teamtable TOI is a minutes:seconds string, converted during the cross-check.

## What remains unpulled, and its cost

The puller (`pull_nst.py`, resumable, token-paced at 20 seconds per page, checkpointed per page) already encodes the full matrix from the original brief. When the key's full approval lands, one command banks it:

| Block | Pages | Tokens |
|---|---|---|
| On-ice skaters, counts + rates + relative, 5 situations, 2023-24 to 2025-26 | 45 | 450 |
| On-ice goalies, counts + rates, 5 situations, 3 seasons | 30 | 300 |
| Individual skaters, counts + rates, 5 situations, 3 seasons | 30 | 300 |
| Player bios (identity support), 3 seasons | 3 | 30 |
| Team tables, counts + rates, 5 situations, 3 seasons | 30 | 300 |
| Total | 138 | 1,380 |

That is inside one budget window (2,600 tokens) and about 46 minutes of paced wall clock. The relative tables inside the first block also close the one open question above: whether rate=r carries competition fields.

WOWY at scale is the expensive piece. One playerreport page covers one player at one situation across his career seasons, so a single season situation for the 500 RES-31 skaters is about 500 pages (5,000 tokens, roughly 2.8 hours paced, spread across budget refresh windows). Recommendation: pull WOWY selectively for named players and samples, and treat BNK-18's MoneyPuck linemate bank (top 5 mates, 5on5, already complete) as the bulk linemate source. The shift-chart fallback costed in BNK-18 remains the only route to true QoC and QoT if the relative tables also come back empty.
