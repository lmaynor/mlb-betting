# Dataset Hunt Bank Manifest (RES-36, Dec 2, 2026)

Everything below was copied as data files only. No code from any source repository was executed, imported, or run. Downloads used the declared User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)`.

## nba-matchups/ (Gap 3: NBA defensive matchups)

- Source: github.com/shufinskiy/nba_data, `datasets/` folder, downloaded Dec 2, 2026.
- License: Apache-2.0 (LICENSE file in the source repo).
- Contents: stats.nba.com box-score matchup data. One row per offensive player per primary defender per game: partial possessions, matchup minutes, points, assists, turnovers, blocks, FGM/FGA, 3PM/3PA, help stats, switches. File year is the season start year (matchups_2025.csv is the 2025-26 season; verified from game ids, first file game 22500001).
- Files: matchups_2017..2025.tar.xz (regular season) and matchups_po_2017..2025.tar.xz (playoffs), plus the nine regular-season CSVs extracted alongside.
- Rows (data rows, headers excluded): 2017-18: 231,888; 2018-19: 232,985; 2019-20: 181,840; 2020-21: 202,195; 2021-22: 229,901; 2022-23: 229,185; 2023-24: 230,703; 2024-25: 231,961; 2025-26: 240,839. Total about 2.01 million.
- Semantics note: in each row `person_id` is the offensive player and `matchups_person_id` is the defender, per the source endpoint convention. Verify against one known game before any modeling use.
- Not banked from the same repo: its PBP and shot files (nbastatsv3 through 2025-26, shotdetail through 2025-26). They duplicate our DUCK-02 archive, which ends at the same season. There is no NBA 2026-27 PBP in that repo (only WNBA 2026 files).

## sportsleader/ (Gaps 1, 4, 6)

- Source: github.com/WalrusQuant/sportsleader-data, GitHub Release assets, downloaded Dec 2, 2026. Rebuilt nightly upstream; this is a dated snapshot, not a live feed.
- License: MIT (LICENSE file in the source repo).
- Provenance: ESPN game data. All ids are ESPN ids (game_id is the ESPN event id, player_id the ESPN athlete id). Timestamps are UTC.
- CBB files (season number is the year the season ends; 2027 is the current partial season):
  - cbb_player_game_logs_2021..2027.parquet: full player box per game (minutes, points, FG, 3PT, FT, rebounds split, assists, turnovers, steals, blocks, fouls, plus-minus, starter flag, DNP reason). Rows: 132,759 / 188,636 / 194,855 / 197,967 / 207,653 / 196,873 / 53,659.
  - cbb_team_game_stats_2021..2027.parquet: team game stats with opponent columns and a possessions column, so four factors are computable at game grain on both ends. Rows: 8,570 / 11,932 / 12,444 / 12,486 / 12,582 / 12,600 / 3,420.
  - cbb_games_2021..2027.parquet: game index. Rows: 5,282 / 6,387 / 6,261 / 6,249 / 6,298 / 6,318 / 1,786.
- NBA 2026-27 files:
  - nba_lineups_2027.parquet: 4,574 rows of lineup snapshots with role, slot, status, and valid_from / valid_to / last_seen timestamps.
  - nba_player_game_logs_2027.parquet: 8,207 rows (partial season box grain).
  - nba_games_2027.parquet: 322 rows.
- Not banked: the same project's NBA files for 2022-2026 (duplicate our archive), its NFL/MLB/CFB files (out of scope or already covered by nflverse), and its nba_injuries / nba_transactions files (small, current-season only, not a named gap here).

## pucknightly-nhl/ (Gap 7: independent NHL xG witness)

- Source: github.com/nightlydata-official/nhl-analytics-open-data, downloaded Dec 2, 2026 (upstream last update Nov 30, 2026; refreshed weekly).
- License: CC BY 4.0 (LICENSE file banked alongside; attribution: Puck Nightly, pucknightly.com).
- Contents, current 2026-27 season only: shots.csv (35,772 unblocked shots with coordinates, strength, and the Puck Nightly xG value), games.csv (429 games with team xG), skaters.csv (796 skaters with ixG), goalies.csv (79 goalies with GSAx), teams.csv (32 teams), playoff-odds.csv (simulation output, not source data), milestones.csv.
- Role: an independent second xG model for the current season, as a witness next to MoneyPuck (BNK-18) and NHL-XG-01. It carries no QoC or QoT fields.

## minmaxxxer-odds/ (Gap 5: 2026-27 closing lines)

- Source: Hugging Face datasets minmaxxxer/nba-odds-2026-27 and minmaxxxer/nhl-odds-2026-27, downloaded Dec 2, 2026 (cards updated Nov 30, 2026).
- License: CC BY 4.0 (stated on both dataset cards; the same author's nhl-closing-odds-2025-26 card also now states CC BY 4.0, which settles the open license question from the Dec 1 sweep).
- Contents: one row per game, consensus open and close across about 24 bookmakers: open and close home win probability, fair odds, open and close spread and total, close cover and over probabilities, result fields, start_time_utc. NBA: 296 games (Oct 20, 2026 onward). NHL: 429 games (Sep 29, 2026 onward).
- Limits: consensus aggregates only, no per-book lines and no line timestamps beyond game start; game ids are the author's opaque hashes, so joins run on date plus team names.
- Not banked: nhl-closing-odds-2025-26 (already held at nhl-closing-odds/ since Dec 1, 1,394 games) and its Levi1121 duplicate.
