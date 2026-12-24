# CBB props extension: DATA AUDIT (Dec 23, 2026)

Question: is there ANY historical CBB player-prop price for assists, threes, steals, blocks? Read-only `gsutil ls/cp`
against gs://concrete-crow-445205-m4-mlb-data. Everything below was measured in this lane unless marked (cited).

## Headline

BNK-24's "no ncaab assists or three-pointer series at all" is true of the BettingPros (BP) library and still true today
for history. But it is not true of the bank as a whole: **Action Network (AN) NCAAB props (BNK-11 / an-backfill) carry
two-sided assists and threes series from 2024-11-04**, which BNK-24 and the MOD-23/25/26 reports never used. Steals and
blocks have no historical price source anywhere.

## Per-stat table

| Stat | Historical price source? | Source | Rows (close = consensus book 15; open = book 30) | Date span | Priced player-games (close pairs) | Verdict path |
|---|---|---|---|---|---|---|
| Assists | YES, thin | Odds/actionnetwork_ncaab/assists (2-sided O/U, one main line per player-game, AN consensus + opener + bet365/caesars/betmgm/fanduel in places) | 52,242 rows (consensus 15,196; open 19,402; bet365 13,188) in 303 day files | 2024-11-04 to 2026-12-22 | 1,753 (2024-25) + 4,076 (2025-26) + 1,616 (2026-27 YTD) = 7,445 after one-line dedupe and ESPN join (16,929 pairs incl. open) | price grade (Tier-2) |
| Threes made | YES, thin | Odds/actionnetwork_ncaab/threes | 47,961 rows (consensus 13,979; open 17,920) in 301 day files | 2024-11-04 to 2026-12-22 | 1,652 + 3,687 + 1,497 = 6,836 (15,584 pairs incl. open) | price grade (Tier-2) |
| Steals | NO | AN: not in verified_markets (41 markets: points, rebounds, assists, threes, PR, PA, milestones); BP library: no ncaab steals history, only 6 daily files 2026-12-17..22 (2,289 rows, 75 events, forward capture) | 0 historical | none | 0 | PROBABILITY-ONLY |
| Blocks | NO | AN: not present; BP library: 6 daily files 2026-12-17..22 (642 rows, 53 events) | 0 historical | none | 0 | PROBABILITY-ONLY |

For reference (same BP library, cited from BNK-24, file counts re-verified here at 958 day files each): BP ncaab points
and rebounds 2021-11-01 to 2026-12-22. BP ncaab assists and threes: 6 daily files each (2026-12-17..22; 3,332 and 3,053
rows, 83 and 85 events), also turnovers, double-double, steals-blocks (forward capture, started Dec 17, six days).
BNK-24's statement predates that capture.

## Prefix-by-prefix

- `BettingPros/`: only `_calls/` (API call logs). No props.
- `Odds/bettingpros_ncaab/`: points and rebounds 958 day files (2021-11-01 to 2026-12-22). assists/blocks/steals/threes/
  turnovers/double-double/steals-blocks: 6 files each (2026-12-17 to 2026-12-22). points-rebounds, points-assists,
  rebounds-assists, points-assists-rebounds present (combos; not this lane).
- `Odds/actionnetwork_ncaab/`: props points / rebounds / assists / threes (two-sided) + `*_milestone_Nplus` ladders
  (one-sided "noside" yes prices, verified on a sample: 525 rows, side = noside) + pr/pa + gamelines. Banked by the
  an-backfill (checkpoints/daily.json updated 2026-12-23, daily banking continues). No steals, no blocks (see verified_markets.json).
  Day files 2024-11-04 to 2026-12-22; first ~600 partitions per market, about 300 non-empty.
- `Odds/bettingpros_live/ncaab/`: only `game_lines_latest.json`. `Odds/bestbook_live/cbb/`: `latest.json` (a 2026-11-04
  snapshot with zero priced events) and game lines; the BestBook CBB prop tape BNK-24 cites (10,005 rows, Dec 2) is not
  in the bucket (desktop tape; not verified here).
- `OddsAccum/`: nfl, mlb, nba, nhl, soccer only. No ncaab.
- `Research/`: `sportsleader_export/` (mlb only). `desktop-mirror/`: mod48/mod60 inputs (NBA frames), modeling-build1-cache
  (NFL BP props), er-revival-mlb. No CBB. `quoter-tapes/`: nba, polymarket-us, pregrade. No CBB props found.
- `Kaggle/`: closing-odds-vs-results-14-sports (game-level), market-calibration, line-movement (game-level). No player props.
- Kalshi: no standalone CBB player-prop series (cited, BNK-24).

## Quality checks on the AN series (needed because it is a new, single-aggregate source)

- Event match to ESPN game ids by date and roster-name overlap: 1,701 of 1,720 AN events (98.9%); two-sided pair join to
  ESPN athlete ids: assists 16,929 of 17,160 (98.7%), threes 15,584 of 15,782 (98.7%), points 20,960 of 21,262.
- Cross-check of the AN consensus close against the BP library consensus close on POINTS (the only market in both),
  8,959 joined player-games: identical line on 76.4%; where the line is the same, mean difference in fair P(over) +0.12pp,
  MAE 1.0pp, 95th percentile 3.4pp, correlation 0.82; AN mean hold 6.9% on the close pair. So AN consensus tracks the BP
  consensus closely. (`outputs/crosscheck_an_vs_bp_points.json`.)
- What is NOT verified: the exact quote time of the AN "consensus" (scraped after the fact: scraped_at is Nov 16, 2026 for
  2024 dates; the AN backfill audit validated the scoreboard as final/closing lines for game markets, props assumed to
  match), and which books constitute the AN consensus. It is a single aggregated quote, not a POWER-devig across
  independent books, and there is no K>=3 flag. Coverage is a minority of games (about 330 to 660 priced games per season
  vs ~6,300 completed; skewed to the games AN's props page shows).
- Consensus level bias on the MOD-23 convention (DNP = under): realized over rate is 3.0pp (assists) and 4.1pp (threes)
  below the mean fair price, same sign as the BP rebound/points bias in MOD-23 (+4.8pp for rebounds).

## Outcomes: where and rebuildable?

- Not in GCS under any prefix inspected (the MOD-06 data layer and BNK-24's `cbb_player_outcomes.parquet` live under
  `/home/hatch/workspace/beezy`, another machine; not reachable from this laptop). A bucket-wide glob was abandoned (too slow).
- REBUILDABLE LOCALLY and rebuilt: sportsdataverse-data public GitHub release files (same source and loader pin as MOD-06),
  fetched with `code/fetch_raw.py`, SHA-256 in `outputs/SHA256SUMS.txt`: player box, team box, schedule, 2021-22 to 2026-27.
  1,077,388 player-games through 2026-12-22 (MOD-06 had 1,040,861 through 2026-11-28; upstream rebuilds nightly), columns
  include assists, three_point_field_goals_made, steals, blocks, minutes, did_not_play. DNP rows are 36% of rows (rosters).
- The BNK-24 frames (cbb_prices_points/rebounds) are not needed for this lane and were not rebuilt.

## Consequences (decision rule, fixed before any model ran)

1. Assists and threes: historical prices exist, thin: two-plus folds with >= 1,500 close player-games each, so they go to
   the price grade with the same Tier-2 bars (PREREGISTRATION.md), with the single-aggregate-price caveat.
2. Steals and blocks: no historical price. Probability-only grade, price bar UNGRADEABLE, no panel fabricated.
3. Forward step (not built): the BP steals/blocks/assists/threes capture is live since 2026-12-17; any price grade for
   steals and blocks needs a full season of it first.
