# CBB Data Layer — Data Dictionary

Assembled 2026-11-29 for MOD-06 (CBB fundamental model, Phase 1).
Data engineering only; no model was fit on this set in Phase 1.
All sources are free. Retrieval date for every source below: **2026-11-29**.

Source: sportsdataverse-data GitHub release files (the hoopR pipeline),
consumed via the pinned loader package **sportsdataverse==0.2.0b1**
(installed in ~/.build1-venv) but downloaded as plain release files for
reproducibility. Every downloaded file is hashed (SHA-256) in
`raw/manifest.json` with its retrieval timestamp, because upstream rebuilds
these files nightly and bytes can drift between downloads.
Per the Nov 27, 2026 named-repos eval: we take sportsdataverse's DATA only,
never its bundled models.

Seasons (sportsdataverse ending-year convention): 2022 = 2021-22 …
2026 = 2025-26 (complete), 2027 = 2026-27 (in progress, through Nov 28, 2026).

## Headline counts (verified, see validation.json)

| Season | Sched. completed | PBP games | PBP coverage | Possessions | Team-game logs |
|---|---|---|---|---|---|
| 2021-22 | 5,976 | 5,830 | 97.6% | 807,327 | 11,930 |
| 2022-23 | 6,228 | 6,116 | 98.2% | 844,016 | 12,440 |
| 2023-24 | 6,243 | 6,151 | 98.5% | 857,304 | 12,480 |
| 2024-25 | 6,292 | 6,136 | 97.5% | 847,381 | 12,572 |
| 2025-26 | 6,300 | 6,275 | 99.6% | 873,817 | 12,598 |
| 2026-27* | 1,580 | 1,573 | 99.6% | 224,358 | 3,160 |
| **Total** | **32,619** | **31,081** | | **4,454,203** | **65,180** |

*partial season. Player game logs: 1,040,861 rows across all seasons.
Team universe per season is 679–727 team ids: ~360 Division I programs plus
non-D1 opponents (D2/D3/NAIA) that appear on D1 schedules. Non-D1 teams have
very few games each; any rating system must shrink them hard.

## Tables

### games.parquet
One row per scheduled game (37,179 rows incl. unplayed 2026-27 fixtures).
- `game_id` ESPN game id (int64). `season` ending year, `season_label`.
- `season_type` ESPN code (2 = regular season, 3 = postseason).
- `game_date` US local date (str), `game_datetime_utc`.
- `neutral_site`, `conference_competition` flags from the schedule.
- `home_id`/`away_id` ESPN team ids; `home_name`/`away_name` are ESPN
  *location* names ("South Carolina"), `home_abbrev`/`away_abbrev` ESPN
  abbreviations. `home_conf_id`/`away_conf_id` ESPN conference ids (-1 null).
- `home_score`/`away_score` final scores (null until played),
  `completed` flag, and the schedule's own `has_pbp_flag` /
  `has_team_box_flag` / `has_player_box_flag` coverage flags.

### possessions/ (hive parquet: season=YYYY/data.parquet)
One row per possession segmented from ESPN play-by-play by
`build_scripts/build_data.py: segment_game`. Identity (game_id, poss_idx).
- `team_id` possessing team (ESPN id), `is_home`, `period_start`.
- `points` points scored in the possession (from scoring flags, NOT from
  the running-score column).
- Component counts: `fga2/fga3/fgm2/fgm3/fta/ftm/orb`.
- `outcome`: def_rebound (36.1%), make (34.2%), turnover (17.7%),
  ft (10.2% — possession resolved by a free-throw trip), end_period (1.4%),
  unresolved (0.52% — ball changed hands with no terminal event in the
  feed; kept and counted, not smoothed over).

Segmentation rules: a possession opens on the jump ball or the first ball
event after a close, and closes on a made FG (after any and-1 FT resolves),
a defensive or dead-ball rebound credited to the defense, a turnover, or
period end. Offensive rebounds (incl. team dead-ball rebounds credited to
the offense) continue the possession. Steal and Block Shot rows are
annotations of a turnover / shot row and never open or close a possession.
Missed shots whose rebound row is missing are continued as implicit team
offensive rebounds when the same team shoots next, and closed as
def_rebound when the ball goes the other way.

### team_game_logs.parquet
One row per team per game (65,180). Box-score counting stats as published
(`points`, `opp_points`, fgm/fga, fg3m/fg3a, ftm/fta, orb, drb, tov, ast,
stl, blk, fouls) plus:
- `poss_pbp` possessions counted by segmentation; `poss_formula` =
  FGA + 0.44·FTA − ORB + TOV; `poss` = poss_pbp where present else formula;
  `poss_source` records which. `pts_pbp` points summed from possessions.
- `ppp` = points / poss. Four factors (offense): `efg`, `tov_pct`,
  `orb_pct` (vs opponent DRB), `ftr`. Defensive factors are the same
  columns read from the opponent's row.
- `neutral_site`, `season_type` joined from games.

### player_game_logs.parquet
One row per player per game (1,040,861), ESPN `athlete_id` keyed, with
minutes, counting stats, `starter`, `did_not_play`. DNP rows carry zeroed
counting stats (source leaves them null; ~37% of rows are DNP).
44 source rows with null athlete_id were dropped (placeholder rows).

### benchmark/ (grading benchmark — NOT model input)
- `an_closes.parquet`: 1,727 Action Network events with closing consensus
  lines, extracted from the banked GCS mirror
  (Odds/actionnetwork_ncaab/gamelines/, 683 daily files, 2024-11-01 →
  2026-11-28). Fields: closing ML / spread / total with prices from AN's
  consensus state, plus opening lines for 1,621 events (AN 'open' book).
- `an_matched.parquet`: 1,700 of those events matched to ESPN `game_id`
  (98.4%) by date + normalized location names, lines re-expressed in ESPN
  home/away orientation (`swapped` flags the 87 neutral-site designation
  flips).

## Defects and gaps (written down, not smoothed over)

1. **Missed free throws are mislabeled in the source.** In the hoopR
   pipeline PBP, missed FTs carry type_text='MadeFreeThrow' (57,465 rows in
   2021-22 alone, verified against the text field). FT make/miss must be
   read from `scoring_play` + text. The segmentation does this.
2. **ESPN display odds/probability fields were dropped, by doctrine.**
   The raw PBP carries `home_team_spread`, `game_spread`, `home_favorite`,
   `home_win_prob`, `pregame_home_prob` — a display line and ESPN's own
   model outputs. None are carried into any table; odds are never a model
   input (Nov 29 modeling doctrine).
3. **PBP running-score noise in early seasons.** PBP final running score
   agrees exactly with the schedule final in 95.9–98.9% of games, and
   possession-summed points equal box points exactly in 87.1% (2021-22)
   rising to 99.9% (2026-27) of team-games. Team logs use box-score points
   (box vs schedule agreement is 100.0%), so PPP is unaffected; per-
   possession `points` in early seasons carries small attribution noise.
4. **PBP coverage is 97.5–99.6% of completed games**, not 100%. The
   missing games are concentrated in low-major/non-D1 matchups. Team logs
   cover ~99.8% of games via box scores, and `poss_source` marks the
   formula-filled rows.
5. **Possession counts validate well**: mean 69.0–69.7 per team-game
   (2026-27 partial: 71.3), p01 ≈ 57, p99 ≈ 86–88, only 0.1–0.35% of
   team-games outside [50, 95]; |PBP − formula| median ≈ 1.1 possessions,
   p90 ≈ 2.8.
6. **Records are final game records** (the Nov 27 eval's standing caveat):
   right for outcomes and completed-game features, not point-in-time.
   Nothing in this layer is as-known-then.
7. **Closing-line history is thin** (see CBB-DATA.md benchmark inventory):
   no banked closes exist for 2021-22 → 2023-24 at all, and the Action
   Network bank covers only ~12% of games in 2024-25 / 2025-26, skewed to
   marquee matchups. BettingPros banks NCAAB props only, no game lines.
