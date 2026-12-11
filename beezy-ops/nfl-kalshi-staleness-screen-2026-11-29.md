# NFL Kalshi Staleness Screen — Sunday, Nov 29, 2026

Run at Luc's direction (~9:55 AM CT). Question: on Sunday morning, does Kalshi's NFL pricing lag the sportsbook consensus anywhere by more than the taker fee plus 1c, especially around QB and injury news? Read-only screen. No orders, no quotes, no account actions.

## Verdict

No. On every comparison where the reference is a real multi-book consensus and the Kalshi strike matches the book line exactly, there is not one fee-net flag. Kalshi is sitting on top of the books this morning, including in the games where the line has moved the most on QB news. The median Kalshi price sits about 1.3 to 1.8 cents from fair at the touch, which is inside the roughly 1.75c taker fee, so the fee eats the whole typical gap. The abundance of stale prices is not there in the markets that can be checked cleanly.

What does show up is a large set of apparent gaps on Kalshi's alternate-strike markets for secondary players. Those come in matched pairs on the same player (cheap at a low strike, rich at a high strike), which is the signature of wide, formulaic quotes on illiquid alternate markets disagreeing with any smooth distribution, not one-sided staleness after news. They are listed separately below as apparent only, not certified, with the reason.

## Flag table (certified screen: exact strike match, fee-net, flag = gap > fee + 1c)

Props reference: BettingPros sharp consensus (Shin de-vigged; median of Novig/ProphetX when present, else median of all books), snapshot 9:54 AM CT, refreshed every ~4 minutes by the study capture. Game-line reference: DraftKings via ESPN, pulled live (no BettingPros game-line panel exists in our bank; see Methods).

| Tier | Compared | Flags | Median gap net of fee |
|---|---|---|---|
| Props, exact strike, consensus of 3+ books | 204 | **0** | 1.81c |
| Props, exact strike, 1-book reference | 3 | 1 (see note) | n/a |
| Game moneylines vs DraftKings (10 games, both teams) | 20 | **0** | (combined below) |
| Game spreads, exact strike vs DraftKings | 10 | **0** | (combined below) |
| Game totals, exact strike vs DraftKings | 6 | **0** | (combined below) |
| Game lines combined | 36 | **0** | 1.24c |

The single exact-strike flag: Michael Mayer over 24.5 receiving yards (LV at CLE), Kalshi ask 51c vs a fair of about 54c, gap about 3.5c net of fee, with about 4,000 contracts of depth at the touch. Its reference is one book, so it is a single book's opinion against Kalshi, not a consensus dislocation. Two other 1-book flags from the first pull (Mayer receptions, Jack Bech receptions) fell back under the bar on the second pull minutes later. Treat all three as noise-level.

## The negative space

- Kalshi NFL markets pulled live for today's 10 games: 2,998 prop markets across 10 series plus 470 game-line markets (20 moneyline, 260 spread, 190 total).
- 2,743 prop markets matched a BettingPros consensus for the same player and stat; 255 had no consensus (including Jake Browning, the Chargers' backup QB, who has no book lines at all).
- Of the matched props, only 207 sit exactly on the book's main line. The other 2,536 are alternate strikes and can only be compared through a distribution conversion; see the next section for why those do not certify.
- Across all 2,743 matched props, the median absolute gap net of fees is about 2.2c, and that figure is inflated by the alternate-strike books described next. On the clean tiers it is 1.2 to 1.8c.

## Apparent only: alternate-strike conversions (not certified)

Converting a main line to an alternate strike needs a distribution shape. Using the study's standard conversions (Normal with per-stat coefficient of variation for yardage, Poisson for counts), 1,553 of 2,536 converted markets nominally clear the fee + 1c bar, and 334 survive credibility filters (3+ books, a real main line, strike within one standard deviation). They still do not certify, for one structural reason: the flags come in opposite pairs on the same player. Examples from the pull:

| Player | Market | Kalshi | Converted fair | Apparent gap |
|---|---|---|---|---|
| Treylon Burks | Rec yards over 14.5, YES | ask 67c | ~79c | +10.3c |
| Treylon Burks | Rec yards over 39.5, NO | bid 31c | fair YES ~16c | +13.2c |
| Tommy DeVito | Rush yards over 9.5, YES | ask 74c | ~87c | +12.0c |
| Tommy DeVito | Rush yards over 39.5, NO | bid 16c | fair YES ~2c | +13.3c |
| Mac Jones | Rush yards over 14.5, NO | bid 23c | fair YES ~0c | +21.5c |
| Mac Jones | Rush yards over 9.5, NO | bid 35c | fair YES ~14c | +19.1c |

A market that is stale in one direction cannot be stale in both directions at once. What these pairs actually say: Kalshi's alternate-strike books for secondary players are priced off a much wider distribution than the books' main-line shape (or are simply formulaic quotes: the same 31c / 67c price points recur across dozens of players), and depth is real but modest (100 to 2,700 contracts at the touch on the examples checked). Certifying any one of these as value requires a player-level distribution model we have not validated for NFL alts. That is a modeling project, not a Sunday-morning staleness fact.

## QB and injury overlay

From ESPN's injury feed this morning (statuses as of the pulls; team inactives for the noon games post ~10:30 AM CT, after the second pull):

| Game | QB situation | DraftKings spread, open to now | Kalshi today |
|---|---|---|---|
| New England at LA Chargers | **Both starters out.** Drake Maye out (leg fracture), Tommy DeVito starts. Justin Herbert out (concussion), Jake Browning starts. | LAC -2.5 to LAC +3.0 (NE now favored) | ML, total, and DeVito's exact-strike props all inside the fee bar (best net gaps -0.4c to -2.6c). Kalshi moved with the news. |
| Seattle at San Francisco | **Brock Purdy out** (ankle), Mac Jones starts. | SF -1.5 to SF +1.5 | SF/SEA moneylines and the SEA spread inside the bar (net gaps -0.2c to -1.2c). Mac Jones exact-strike props: no flags. |
| NY Giants at Indianapolis | Line flipped 7 points since open (IND -2.5 to IND +4.5). | NYG now -4.5 | Moneyline, spread, total all inside the bar (net gaps -0.04c to -1.8c). |
| Tennessee at Jacksonville | Line moved 8 points since open (JAC -5.5 to -13.5), the week's biggest move. | JAC -13.5 | Moneyline, spread (-13.5), total all inside the bar (net gaps -0.2c to -2.1c). |
| New Orleans at Cincinnati | Tyler Shough and Joe Burrow both active. | CIN -6.5 to -9.5 | Covered in the game-line screen: no flags. |

DraftKings "open" here is the first posted line, days old, so the open-to-now moves are cumulative, not this morning's news tape. The point for the hypothesis is narrower and it holds: wherever the line now sits after all that movement, Kalshi's current price matches it within about 2 cents. On the two backup-QB games, the backups' own exact-strike props (DeVito attempts 27.5, touchdowns 0.5, interceptions 0.5; Mac Jones attempts 31.5, touchdowns 1.5, interceptions 0.5) all price inside the fee bar against 6 to 8 book consensus. Kalshi was not caught behind on the QB news anywhere we can measure.

## Methods, sources, staleness

- **Kalshi pull:** public API, all open markets for the Nov 29 events across KXNFLGAME, KXNFLSPREAD, KXNFLTOTAL and 10 prop series (pass/rec/rush yards, attempts, completions, receptions, pass TDs, interceptions, rush+rec yards). Two pulls: 9:54 AM CT and 10:03 AM CT, both pre-inactives. Executable prices are the live bid/ask; depth at the touch was read from the order book for every named flag.
- **Prop consensus:** BettingPros /v3/offers via the study's running capture (the freshest banked consensus in the building; it polls every 90 seconds and stamps 9:54 AM CT), plus a direct BettingPros fetch at pull time for pass TDs, attempts, interceptions, and rush+rec yards. Fair = Shin de-vigged two-way consensus at the main line, median across books with sharp books (Novig, ProphetX) preferred when present, the same construction the singles study uses.
- **GCS panels could not be used for today:** the BettingPros GCS files are slate-dated and bank the following morning, so no Nov 29 panel exists yet, and the Nov 28 NFL files are empty (no Nov 28 games). The live capture consensus above is strictly fresher than the banked panel Luc asked about; its staleness is minutes, and every comparison above uses it. The one cost: the capture's consensus exists only for props, so game lines use DraftKings (single book, via ESPN) as the reference instead of a multi-book consensus.
- **Strike honesty:** the certified tier compares only identical strikes (Kalshi floor strike equal to the book main line, or the DraftKings line). Off-strike pairs were never compared as if equal; they went to the conversion tier with the method stated (Normal, coefficient of variation 0.28 pass yards / 0.55 receiving yards / 0.45 rushing yards; Poisson for count stats) and are reported as apparent only.
- **Fees:** taker fee per contract = 0.07 x P x (1 - P), rounded up to the nearest 0.01c, fee multiplier 1.0 on every series screened (the study's established formula; maximum 1.75c at a 50c price). A flag needs fair minus executable price minus that fee to exceed 1.0c. Maker fees do not apply to takes and are not in the math.
- **What this screen cannot see:** alternate-strike value that depends on a player's true yardage distribution (needs a validated distribution model, not a conversion), and any market whose book consensus does not exist (255 props).

## Amendment: post-inactives verification pass (10:33 AM CT)

Re-ran the full screen after the noon games' inactives posted. The certified tiers did not change: props exact strike with a 3+ book consensus, 200 compared, **0 flags**, median net gap 1.81c; game lines, 36 compared, **0 flags**, median net gap 1.50c. The only new exact-strike flags were the same thin-reference class as before (Tee Higgins receiving yards against a 1-book reference, Jack Endries receptions against 2 books). The inactives produced no Kalshi staleness either.

Screen artifacts: /tmp/nflscreen/screen_props.json, screen_games.json, credible_flags.json (ephemeral; this memo is the durable record).
