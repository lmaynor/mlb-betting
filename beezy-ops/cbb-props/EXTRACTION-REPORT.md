# BNK-24 cbb-props-bank: CBB player-prop extraction report

## The short version

We do hold college basketball player-prop odds, for two markets only. The
BettingPros library we banked earlier this year contains CBB **points** and
**rebounds** props, dated 2021-11-09 through 2026-12-01, and this lane has now
extracted both into the same grade-ready frame shape the NBA prop families
use, with closing and opening consensus prices, every rung (alt lines
included), and realized outcomes joined for grading.

The library contains **no CBB assists series and no CBB three-pointers
series**. Those two markets were never in the manifest and do not exist in
the bucket. Anyone screening CBB assist or threes props historically cannot
do it from our library. Going forward is a different story: BestBook carries
all four CBB prop markets live today, including assists and threes (counts
below). Kalshi has no standalone CBB player-prop series at all.

Coverage is real but selective. Books hang CBB props on a minority of games:
about 13% of completed games in 2021-22, rising to about a third of games
from 2023-24 onward. The priced games skew toward conference games, neutral
sites, and the postseason, which matches where books actually post player
props. One honest hole: in 2022-23 the rebounds board exists for only 95
games, essentially just the 2023 NCAA tournament.

Outcomes are banked for every priced player-game we could join (98.3% of
points player-games, 98.5% of rebounds), from the sportsdataverse player
logs already in the house. That source was cross-checked against the
WalrusQuant/sportsleader logs banked by the dataset hunt and against ESPN
directly; it agrees at 99.96% or better and its team totals match final
scores more exactly than the alternative, so it is the source shipped.

On the low-line question: for points, books almost never hang a main line
between 0.5 and 4.5 (161 of 53,141 player-games, 0.3%). For rebounds, that
band is the center of the market: 24,515 of 41,675 player-games (58.8%)
have a main line in 0.5 to 4.5. The low-line population the Twitter board
screens on lives in rebounds among the markets we hold, and in assists and
threes among the markets we do not hold historically but can capture live
from BestBook starting now.

## What was verified in the library itself

Manifest claims checked against the bucket (local mirror of
`Odds/bettingpros_ncaab` in gs://concrete-crow-445205-m4-mlb-data, pulled
with `gcloud storage cp`):

| Check | Points | Rebounds |
|---|---|---|
| Rows on the manifest span (dates to 2026-11-26) | 676,137, exact match | 516,117, exact match |
| Empty (zero-row) files, measured | 195 of 932, exact match | 320 of 932, exact match |
| Files in the bucket now | 937 | 937 |
| Rows including post-manifest banking (to 2026-12-01) | 681,141 | 519,590 |

The library kept banking after the manifest was written; the extraction
uses the fuller snapshot through 2026-12-01 for both markets so the two
frames share one snapshot date. File dates in the raw series are Eastern
game dates (99.5% agreement with the scheduled time converted to ET).

## The extracted frames

Conventions are the backtest-frame conventions from
`backtest-frame/extract_bp.py`, reused rather than reinvented: one row per
(event, player, line) consensus rung; POWER devig of each book's over/under
pair, averaged across independent books (skins collapsed to parents:
PartyCasino to BetMGM, SugarHouse to BetRivers; the BettingPros consensus
pseudo-book excluded; DFS books such as PrizePicks and Sleeper kept as
books, same as the NBA lane); K>=3 flag carried, never enforced; all rungs
kept, alt lines included. One documented deviation from the NBA lane: both
files carry opening AND closing snapshots in one file with a `snapshot`
column (the NBA lane emitted closes only), because CBB closes land a median
of 37 to 42 minutes before tip rather than the NBA's ~4 minutes, and opens
a median of 10 to 12 hours before tip; graders should pick the snapshot
deliberately.

| Frame | Rows | Player-games priced | Games | Close rungs | of which K>=3 | Open rungs |
|---|---|---|---|---|---|---|
| cbb_prices_points.parquet | 134,273 | 53,185 | 8,430 | 81,236 | 33,229 | 53,037 |
| cbb_prices_rebounds.parquet | 96,284 | 41,790 | 7,154 | 54,642 | 26,535 | 41,642 |
| cbb_prices_points_books.parquet | 340,826 | per-book pairs, both snapshots | | | | |
| cbb_prices_rebounds_books.parquet | 260,048 | per-book pairs, both snapshots | | | | |

Sanity: mean closing consensus probability is 0.493 (points) and 0.502
(rebounds), properly centered for a devigged two-way market. Mean realized
values on priced player-games: 12.6 points, 4.8 rebounds.

Game identity: BettingPros event ids were matched to ESPN game ids for
8,500 of 8,595 events (98.9%) using the house matcher stages (exact
abbreviation pair on the ET date, learned abbreviation dictionary,
swap-safe fuzzy pair matching from the CBB odds backfill, single-side
anchor). Player outcomes were then joined inside matched games on
normalized full name, with surname fallbacks: 98.3% of points player-games
and 98.5% of rebounds player-games carry a realized outcome (52,257 and
41,032 player-games respectively on the close snapshot). Unjoined residue
is mostly the newest November/December 2026 games, whose box scores had
not yet landed in the logs bank, plus 95 events with no ESPN match.

Spot check, end to end: BettingPros event 58228 is ESPN game 401638585
(2024-03-21, Michigan State vs Mississippi State). Cameron Matthews'
closing points rungs are 7.5 / 8.5 / 9.0 / 9.5; he scored 8. That same game
was the direct-ESPN validation sample below.

## Coverage by season

Points (games with at least one priced player, share of all completed
games that season):

| Season | Games priced | Share | Player-games | Players |
|---|---|---|---|---|
| 2021-22 | 790 | 13.2% | 4,777 | 727 |
| 2022-23 | 1,080 | 17.3% | 5,999 | 760 |
| 2023-24 | 2,165 | 34.7% | 13,932 | 1,244 |
| 2024-25 | 2,028 | 32.2% | 12,601 | 1,211 |
| 2025-26 | 2,032 | 32.3% | 13,301 | 1,452 |
| 2026-27 (Nov to Dec 1) | 335 | 21.2% of games played so far | 2,002 | 582 |

Rebounds:

| Season | Games priced | Share | Player-games | Players |
|---|---|---|---|---|
| 2021-22 | 792 | 13.3% | 2,730 | 501 |
| 2022-23 | 95 | 1.5% | 759 | 403 |
| 2023-24 | 2,098 | 33.6% | 13,110 | 1,127 |
| 2024-25 | 1,922 | 30.6% | 11,174 | 1,049 |
| 2025-26 | 1,936 | 30.7% | 11,799 | 1,287 |
| 2026-27 (Nov to Dec 1) | 311 | 19.7% of games played so far | 1,783 | 537 |

Which games carry props: about 65% of priced games are conference games;
neutral-site games are roughly twice as common among priced games as among
all games (21 to 26% vs ~12%); postseason games are 5 to 9% of the priced
set vs ~2% of all games. Early seasons also carry thinner player panels
(2021-22 rebounds averaged 3.4 priced players per game vs ~6 later). The
2022-23 rebounds hole is total outside March: 92 of its 95 priced games
are in March and 3 in April, 100% postseason. Treat that season's rebounds
board as tournament-only in any grading design.

## Outcomes bank and the cross-check

Shipped: `cbb_player_outcomes.parquet`, 1,040,861 player-games, 32,597
games, 42,300 athletes, seasons 2021-22 through 2026-27 (partial), with
points, rebounds (plus offensive/defensive split), assists, made and
attempted threes, minutes, starter and did-not-play flags. Source:
sportsdataverse player game logs (the MOD-06 bank), ESPN-sourced.

Cross-check against the WalrusQuant/sportsleader-data logs (MIT,
ESPN-sourced, banked by RES-36), over seasons ending 2022 to 2026:

- 984,165 player-games matched across the two sources; 621,512 where both
  say the player played.
- Exact agreement on those: points 99.983%, rebounds 99.963%, assists
  99.970%, threes 99.995%; minutes exact 99.88%.
- Team totals rebuilt from player rows vs final scores: sportsdataverse
  exact in 99.89% of 62,032 team-games; WalrusQuant exact in 96.40%.
- Direct ESPN check (game 401638585, 2024-03-21): 25 players compared per
  source, all 25 exact on all four stats in BOTH sources.

Verdict: the two sources are the same ESPN data with a small disagreement
tail (a handful of rows differ by a lot, e.g. one rebounds row differs by
40; treat isolated outliers as data errors, not signal). The shipped
sportsdataverse bank is marginally cleaner on the finals test and is
already keyed to our games master, so it ships; WalrusQuant stands as a
verified-equivalent fallback. Detail in `crosscheck_outcomes.json`.

## Live sources for the missing markets (checked Dec 2, 2026)

BestBook: the CBB-inclusive normalized tape is
`live-odds-measurement/bestbook_books.jsonl` (the NBA-path tape under
live-sniper-signals carries zero CBB lines). Today's tape holds 97,846 CBB
rows across 77 events (Dec 2 and Dec 3 slates), of which 10,005 rows are
player props:

| BestBook CBB market today | Rows |
|---|---|
| player_points | 3,147 |
| player_rebounds | 2,557 |
| player_assists | 1,515 |
| player_threes | 1,513 |
| player_points_rebounds | 620 |
| player_points_assists | 358 |
| player_points_rebounds_assists | 293 |
| player_double_double | 2 |

So assists and threes props exist live right now and can be captured from
the tape we already pay for; only the historical library lacks them.
(Standing rule unchanged: BestBook prices verified, its `size` field is
never used for depth gating.)

Kalshi: the full series catalog (17,324 series, 375 NCAA-ish) has CBB game
markets (game, spread, total, half markets, team totals), a same-game
parlay wrapper, and futures including Most Outstanding Player. There is no
standalone CBB player-prop series for points, rebounds, assists, or
threes.

## The low-line population (descriptive only)

Main line = the closing consensus rung with the most books, per
player-game.

Points: main lines in 0.5 to 4.5 are rare and recent: 161 of 53,141
player-games (0.30%); 194 player-games (211 rungs) have any rung in the
band. By season the share is 0.03% (2022-23), 0.04% (2023-24), 0.13%
(2024-25), 0.82% (2025-26), 1.31% (2026-27 so far). Points main lines
effectively start at 5.5; books do not hang sub-5 points lines as mains.

Rebounds: the band is the market's center. 24,515 of 41,675 player-games
(58.8%) have a main line in 0.5 to 4.5; 24,908 player-games have any rung
in the band; 29,012 rungs sit in the band. Main-line counts by value: 1.5:
544; 2.5: 6,634; 3.5: 9,580; 4.5: 7,620 (plus a handful at 0.5, 2.0, 3.0,
4.0). The band share is stable across seasons at roughly 58 to 64% (32%
in the thin 2021-22 panel).

Read together with the missing markets: the Twitter board's screen
(threes over 0.5, assists over 1.5, rebounds over 2.5 class lines) draws
on one market we hold deeply (rebounds), one we hold barely at all at
those lines (points), and two we do not hold historically (assists,
threes). A historical replication of that screen is possible for rebounds
today, and possible for all four markets only on forward BestBook capture.

## Files and rerunning

All in `~/workspace/beezy/cbb-props/`:

- `cbb_prices_points.parquet`, `cbb_prices_rebounds.parquet`: consensus
  frames (open + close snapshots, realized outcomes joined).
- `cbb_prices_points_books.parquet`, `cbb_prices_rebounds_books.parquet`:
  per-book devigged pairs.
- `cbb_player_outcomes.parquet`: the outcomes bank.
- `extraction_coverage_cbb_props.json`: every count in this report,
  including per-season tables and the low-line histograms.
- `live_source_check.json`, `crosscheck_outcomes.json`: the live-source
  scan and the outcomes cross-check detail.
- `extract_cbb_props.py`: the reference extraction on the extract_bp
  machinery (slow path; produced the original points frame).
- `finish_rebounds_fast.py`: the shipped run. Loads from the local mirror
  in `library_mirror/` (byte-identical to the bucket), validates its
  vectorized consensus against the slow-path points frame before writing
  (all 133,289 compared rows agreed to 2.2e-16 with zero book-count
  mismatches; its 984 additional rows were rungs from dates the library
  banked between the two loads), then regenerates both markets from the
  single mirror snapshot.
- `check_live_sources.py`, `crosscheck_outcomes.py`,
  `diagnose_fastpath.py`: the checks above, rerunnable.

Known limits: 2026-27 is partial (prices through Dec 1, 2026; outcomes
through Nov 28, 2026, so the newest priced games join at a lower rate);
2022-23 rebounds is tournament-only; ~1.1% of BettingPros events never
matched an ESPN game; the frames inherit the library's own coverage
choices, so absence of a prop means no book in the BettingPros panel
posted it, not that no price existed anywhere.
