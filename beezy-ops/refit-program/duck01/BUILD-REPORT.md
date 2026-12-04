# DUCK-01 Build Report — PBP/CBB Parquet Materialization

Fit order 0 of the per-market refit program (RUL-20261201-B). Built Dec 1, 2026
(evening, CT) by the DUCK-01 build lane. One-pass DuckDB out-of-core streaming
SQL (memory_limit 1.2GB, threads 2, spill on the home filesystem); no raw
archive was ever loaded into pandas. Build script: `build_duck01.py` in this
directory; independent verification script: `verify_duck01.py` (fresh DuckDB
session, outputs reloaded from disk and reconciled against source).

## Inputs found on disk (verified before building)

NBA — `~/workspace/beezy/live-sniper-signals/nba/data/` (read
DATA_DICTIONARY.md + CONFORMITY_STATUS.md first):
- `events/` hive parquet (season × season_type), 2,594,446 events total.
- `possessions/` hive parquet, 1,045,567 stitched possessions with verified
  on-court lineups (99.07–99.29% resolved).
- `games.parquet` 5,541 rows = 5,255 core games (splits train/oos) + 286
  ramirobentes holdout games. All DUCK-01 NBA outputs cover the 5,255 core
  games only; the holdout was not touched.
- The quarantined ramirobentes stint table was NOT used (per the source
  lane's do-not-ingest ruling). Stints below are built from the verified
  possessions lineups.

CBB — found at `~/workspace/beezy/cbb/data/` (MOD-06 data layer, located via
WORKSTREAMS.md): `possessions/` hive parquet by season (6 files),
4,454,203 segmented possessions; `team_game_logs.parquet` 65,180 team-game
rows (box-score lines + four factors + PBP-reconciled possession counts);
`games.parquet` 37,179 schedule rows. Coverage 2021-22 through 2026-27 YTD,
32,590 distinct games in the team-game output.

## Outputs (all zstd parquet, measures as float32, in this directory)

| File | Rows | Size | Contents |
|---|---|---|---|
| `player_game.parquet` | 112,345 | 2.50 MB | One row per player per game: pts, fgm2/fga2, fgm3/fga3, fgm/fga, ftm/fta (+ non-technical FTA), oreb/dreb/reb, ast, stl, blk, tov, pf; exposure from the possessions lineups (seconds/minutes on floor, possessions on floor split team/opponent, team/opponent points while on floor); starter flag (in the first possession's lineup), team/opponent/home context, season/season_type/split. |
| `lineup_stint.parquet` | 158,856 | 3.30 MB | One row per maximal run of possessions with unchanged 5-man lineups on both sides (~30.2 stints/game): sorted lineup keys (dash-joined player ids, home/away), n_poss (total/home/away), duration_seconds, start/end absolute clock, points scored by each team during the stint, lineup_resolved flag. |
| `hunting_inputs.parquet` | 6,946 | 0.09 MB | Q4 9-stat hunting inputs: player-games where, entering the final 6:00 of Q4, the player had ≥10 in one of pts/reb/ast and 8–9 in another. Carries the entering stat line (pts/reb/ast/stl/blk), the score and the player's team margin at the boundary, and final-game pts/reb/ast. ~1,650–1,790 rows per season. |
| `jump_ball_log.parquet` | 9,266 | 0.15 MB | One row per jump-ball event group (all periods): both jumper ids where the feed recorded them, parsed "Tip to" name, resolved tip-winner person/team where the name matches exactly one roster player in that game (90.1% resolved), opening-tip flag (5,243 games), raw description kept for audit. |
| `period_splits.parquet` | 10,510 | 0.18 MB | One row per team-game: Q1 and 1H possessions, points for/against, margin, combined total, and game-clock minutes, plus full-game possessions/points. |
| `cbb_team_game.parquet` | 65,180 | 2.31 MB | One row per team-game: box-score line (points, opp points, fgm/fga, fg3m/fg3a, ftm/fta, orb, drb, tov, ast, stl, blk, fouls), the archive's reconciled possession count + source flag, four factors (ppp, efg_pct, tov_pct, orb_pct, ft_rate), and PBP-possession-derived columns alongside (poss_pbp, pts_pbp, 2PT/3PT/FT splits, orb_pbp, efg_pct_pbp, ft_rate_pbp) so fits can see both provenances. |

## How the non-obvious stats were derived

- **Assists** have no column in the source events; they exist only as
  "(Lastname N AST)" credits on made-FG descriptions. Each credit was
  resolved to a player only when exactly one roster player on the shooter's
  team in that game carries that published last name. 261,545 of 274,538
  credits resolved (95.3%); the other 4.7% were dropped, never guessed.
  Steals and blocks come from the feed's STEAL/BLOCK annotation rows, which
  carry the defender's person_id directly.
- **Minutes/exposure** are summed possession `duration_seconds` over
  possessions whose on-court five contains the player. The player universe
  is roster ∪ on-court: it includes 2,020 player-games of players who were
  on the floor but recorded zero events (all-zero stat lines, real minutes),
  and excludes 11,234 junk person_ids the feed attaches to INSTANT_REPLAY /
  review rows (not players; zero stats). 77 player-game rows have events
  but no lineup exposure (minutes NULL, honest unknown).
- **Stints** are runs over `poss_seq` where both sorted lineups are
  unchanged from the previous possession.

## Verification (fresh session, outputs vs source)

- **Points reconcile exactly.** player_game total points 1,199,926 =
  source events points_scored over core games, diff 0. Three spot games
  checked player-by-player against `games.parquet` finals: 22200001
  (126/117), 22300555 (124/115), 42400101 (121/100) — all exact.
  (Note: in games.parquet the live final-score columns are
  `final_home_score`/`final_away_score`; `final_home`/`final_away` are
  NULL despite the dictionary calling them canonical.)
- **Stints reconcile exactly.** Sum of stint possessions 1,045,567 =
  source possession count, diff 0; stint points 1,195,846 =
  source poss_points_exact sum, diff 0.
- **Period splits** use possession start-period attribution; against
  events period-end scores the Q1 total differs by ≤5 points in the worst
  game (sum |diff| 1,131 over 5,255 games) — possessions that start in Q1
  and score in Q2, plus the source's known 80 off-by-one team-games.
- **CBB:** 65,180 rows = the archive's team-game logs exactly (the
  registry's ~65,238 expectation is 58 higher than what the MOD-06 layer
  actually banked). Possession-archive totals: 4,454,203 rows /
  4,649,641 points; 4,453,170 possessions and 4,648,620 points join to a
  team-game row. 1,033 team-games have no PBP possession match (games the
  PBP layer never covered, consistent with the source's 97.5–99.6% PBP
  coverage) and 1,033 possession rows carry team keys absent from the
  logs. PBP points run 14,651 below box points in aggregate (avg 0.22 per
  team-game; 1,711 team-games differ by >3) — the source's documented
  feed-labeling defects, shown side by side in the output rather than
  blended away.

## Known defects and surprises (read before fitting)

1. **Minutes are possession-clock sums, not official minutes.** The
   stitcher trims possession tails, so most team-games sum a few percent
   under 240 (distribution over 10,510 team-games: 4,930 sum to
   200–235, 4,404 to 235–275, none under 200; mean 247.2 including OT).
   Fits that need exact minutes should rescale per game (240 + 25 per OT
   period, from games.n_periods) or treat minutes as relative exposure.
2. **428 games (8.1%) have implausible total possession durations in the
   SOURCE possessions table** (outside 2,700–3,400s for a 2,880s
   regulation game; worst: game 22300835 at 8,222s, then 22200225 at
   6,353s, 22500493 at 6,112s). In those games minutes and stint
   durations are proportionally inflated for both teams (team sums up to
   685 "minutes"). The defect is in the source durations, faithfully
   carried through; fits should drop or rescale those games' exposure.
3. **12 games have no opening jump ball in the feed** (5 with no
   JUMP_BALL event at all, 7 whose first jump ball is after period 1);
   the Bradley-Terry table gets 5,243 opening tips, not 5,255.
4. **Hunting rows are inputs, not the indicator itself**: they mark who
   was in 9-stat range entering the last 6:00 of Q4; whether the coach
   actually extended the stint is for the T2 allocator fit to measure
   against `lineup_stint.parquet`.
5. The ruling's planning estimate of ~420k player-game rows was wrong;
   the true count is 112,345 (5,255 games × ~21.4 players). Total output
   footprint is 8.5 MB against the ~95 MB estimate.

Nothing else was touched: no fleet or recorder processes were disturbed,
no git operations performed.
