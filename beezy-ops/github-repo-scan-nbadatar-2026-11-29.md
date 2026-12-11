# Repo scan: ramirobentes/nbadatar (+ companion data repo ramirobentes/nba_data)

Date: 2026-11-29. Method: GitHub connector (repo tree, commits) + raw file reads + live HEAD/download checks of the release assets, with parquet schemas and row counts read from the actual 2025-26 files. Nothing was run from either repo.

## What it is

An R package (v0.0.0.9000, dev) with exactly three data loaders — `load_pbp()`, `load_possessions()`, `load_lineup_stats()` — plus a data dictionary and action-type code table. The loaders are thin: each builds one URL and calls `arrow::read_parquet()` on it. Last commits 2026-10-01 (data dictionary work); R-CMD-check badge in the README.

It does NOT wrap shufinskiy/nba_data and does NOT touch stats.nba.com at runtime. All data comes from the same author's separate data repo, **ramirobentes/nba_data**, as Parquet files on GitHub Releases (one release per table):

```
https://github.com/ramirobentes/nba_data/releases/download/{table}/{table}_{regular|playoffs}_{season}.parquet
```

`{season}` is the season END year (2026 = 2025-26). Files are directly readable from Python/pyarrow at the same URLs; the R package is not needed.

## Datasets and seasons

Three tables, 1996-97 through 2025-26 complete, regular season + playoffs, uniform schema per table across all seasons:

| Table | Grain | 2025-26 regular (verified) |
|---|---|---|
| `pbp` | one row per event, 61 cols | 622,187 rows, 20.4 MB |
| `possessions` | one row per possession, 16 cols | 247,585 rows, 5.1 MB |
| `lineup_stats` | one row per stint (same 10 players on floor), 17 cols | 79,202 rows, 1.6 MB |

**2026-27 exists and is partial/current**: `pbp_regular_2027.parquet` (5.4 MB) and `possessions_regular_2027.parquet` (1.1 MB) both return 200 today. The data repo states the current season's files are updated **daily** during the season; past seasons are frozen.

PBP provenance is a harmonized merge across feed generations, not raw v3: stats-feed schema (msg_type/act_type) as the backbone, shot location (locX/locY) from 2016-17, and for 2025-26 onward the build switches to the CDN feed (action_type, sub_type, time_actual, shot_result, area/area_detail, foul_drawn_person_id, etc.). Source stated as "the NBA's public play-by-play feeds," processed by the author.

## What it carries that shufinskiy/nba_data lacks

Verified from the actual file schemas:

1. **Lineups attached to every event and every possession.** `pbp` carries `lineup_home` / `lineup_away` per event plus `total_starters_home/away`, a `possession` counter, `start_poss` trigger flag, `margin_before`, and a `garbage_time` flag. `possessions` carries `lineup_team` / `lineup_opp` per possession. Shufinskiy has no lineup data at all; our builder derives lineups from substitution rows and currently resolves only ~79.9% of 2025-26 possessions.
2. **A ready-made stint table.** `lineup_stats`: per stint, both lineups, secs_played, possessions and points for both teams. This is the direct input for rotation/substitution-hazard modeling; shufinskiy has no stint family.
3. **An independent possession segmentation.** 247,585 possessions for 2025-26 regular vs our builder's 245,871 (~0.7% apart), with `type_end`, `pts_poss`, and an `events_seq` per possession that makes disagreements diagnosable. A third reference alongside cdnnba's possession field and pbpstats.
4. **Current-season (2026-27) data, updated daily.** Shufinskiy's repo has no 2026-27 files yet and updates monthly in arrears; this fills the design's 2026-27 YTD holdout gap.
5. **Parquet-native distribution.** No tar.xz extraction step; per-season files are small (1.6–20 MB).

What it does NOT add: no shotdetail-equivalent table (shot location is in pbp as locX/locY, but no defender-distance shot detail), no matchups family, no box scores, no player bios/draft data. Its PBP is a processed derivative, so for the 2022-23 → 2025-26 training core shufinskiy's raw nbastatsv3 + cdnnba remain the more direct source.

## License

- nbadatar package: **MIT** (LICENSE.md in repo).
- ramirobentes/nba_data repo: **no license file found** (LICENSE at repo root returns 404). The underlying data is the NBA's published play-by-play; treat the processed tables as fine for internal research/training, but the absence of a stated license is a caveat shufinskiy (Apache-2.0) does not have.

## Verdict

**USE — as a supplement and cross-check, not a replacement.** Concretely:

1. Adopt its `possessions` table as the second independent segmentation cross-check for the parser validator (alongside cdnnba's possession field), and use its per-possession lineups + the `pbp` event lineups to fix and verify our lineup resolution (the 79.9% problem).
2. Adopt `lineup_stats` as the stint/rotation input layer (the props design's substitution-hazard fit consumes exactly this shape).
3. Adopt its daily-updated 2026-27 files as the YTD holdout source the adopted set lacks.
4. Keep shufinskiy/nba_data as the primary historical source (raw v3 + cdnnba, Apache-2.0, verified complete).

The R package itself is a SKIP for our Python stack — everything it loads is reachable as plain parquet URLs without it.
