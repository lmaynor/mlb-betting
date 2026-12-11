# Repo scan: shufinskiy/nba_data (Nov 29, 2026)

**Verdict: ADOPT as primary source for the historical play-by-play core (nbastatsv3 + cdnnba + shotdetail, 2022-23 → 2025-26). Keep the training lane's own assembled set as a cross-check on overlapping seasons, not as the primary.**

Verified from the repo itself via the GitHub connector plus direct file downloads (README, description_fields.md, LICENSE, commit history, and full inspection of the nbastatsv3_2025 and nbastatsv3_2022 archives; header inspection of cdnnba_2025).

## What it is

A long-running public dataset repo (maintainer: Vladislav Shufinskiy) publishing NBA play-by-play scraped from stats.nba.com, data.nba.com, cdn.nba.com, and pbpstats.com, plus shot detail and defensive matchups. Actively maintained: latest commit 2026-11-06; the 2025-26 season was updated roughly monthly in arrears during the season (commits 2026-01-31, 02-25, 03-19, 04-25 "full regular season 2025/26", 07-17 "full nba PO 2025/26").

## Datasets and season coverage (NBA, regular season + playoffs)

File naming uses the season's start year: `_2025` = the 2025-26 season.

| Family | Source | Seasons | 2022-23 | 2023-24 | 2024-25 | 2025-26 |
|---|---|---|---|---|---|---|
| nbastatsv3 | stats.nba.com playbyplayv3 | 1996-97 → 2025-26 + PO | yes | yes | yes | yes |
| cdnnba | cdn.nba.com liveData PBP | 2020-21 → 2025-26 + PO | yes | yes | yes | yes |
| shotdetail | stats.nba.com shotchartdetail | 1996-97 → 2025-26 + PO | yes | yes | yes | yes |
| matchups | stats.nba.com defensive matchups | 2017-18 → 2025-26 + PO | yes | yes | yes | yes |
| nbastats | stats.nba.com playbyplayv2 | 1996-97 → 2024-25 + PO | yes | yes | yes | NO |
| pbpstats | pbpstats.com possession rows | 2000-01 → 2024-25 + PO | yes | yes | yes | NO |
| datanba | data.nba.com PBP (with court coordinates) | 2016-17 → 2024-25 + PO | yes | yes | yes | NO |

All four target seasons (2022-23, 2023-24, 2024-25, 2025-26) are present in the families that matter for the possession engine (v3, cdnnba, shotdetail). Completeness spot-verified by full download: nbastatsv3_2025 = 621,887 rows, exactly 1,230 games, gameIds 22500001-22501230 (the complete 2025-26 regular season); nbastatsv3_2022 = 603,785 rows, exactly 1,230 games. 2025-26 is COMPLETE (regular season + playoffs), not partial.

Not present: any 2026-27 NBA files yet (the current in-progress season), and no box-score dataset family and no lineup/stint files. Stints must be derived from the v3 substitution rows (64,706 substitution rows in 2025-26) plus box-score starters, which is the method our design already specifies.

## Format, size, distribution

- One `.tar.xz` per family per season in the repo's `datasets/` folder; each archive contains a single CSV of the same name.
- Compressed sizes, regular season: nbastatsv3 8.6-9.0 MB/season (2025-26 CSV is 93.8 MB uncompressed); cdnnba 18.6-19.3 MB/season; shotdetail ~2.8 MB/season; matchups ~4.0-4.2 MB/season; playoffs add ~0.6 MB (v3) / ~0.9-1.3 MB (cdnnba) per season.
- Total download footprint for the whole training need (v3 + cdnnba + shotdetail, regular + playoffs, 2022-23 → 2025-26): roughly 120 MB. Trivial.
- Distribution: the repo files themselves (raw.githubusercontent URLs indexed in `list_data.txt`, with loader functions for R and Python in the README and the maintainer's `nba-on-court` Python package); a full archive on Google Drive; a Kaggle mirror that is stale (1996-2021). GitHub Releases were not enumerated (the connector's read set excludes them); the README documents no Releases channel.

## Play-by-play v3 schema (actual columns, verified from the 2025-26 file)

`actionNumber, clock, period, teamId, teamTricode, personId, playerName, playerNameI, xLegacy, yLegacy, shotDistance, shotResult, isFieldGoal, scoreHome, scoreAway, pointsTotal, location, description, actionType, subType, videoAvailable, shotValue, actionId, gameId`

Every field the possession parser needs is present: action number and unique actionId, ISO-duration clock (e.g. `PT06M40.00S`), period, team and player IDs, shot fields (shotDistance, shotResult, shotValue, isFieldGoal, xLegacy/yLegacy), running scores (scoreHome/scoreAway), and substitution events as `actionType = "Substitution"` rows whose description names both players ("SUB: Eason FOR Smith Jr."). Action types in the data are title-case ("Made Shot", "Missed Shot", "Rebound", "Free Throw", "Foul", "Turnover", "Timeout", ...). Free throws are per-attempt rows with subType like "Free Throw 1 of 1" and cause detail in the description.

Two data-quality notes, both expected in raw v3 and both already on our parser trap checklist:
- 32,622 rows in 2025-26 (~5%) have an EMPTY actionType: these are the auxiliary steal/block credit rows (e.g. "Sengun STEAL (1 STL)" as its own row). Unhandled, they corrupt possession segmentation.
- scoreHome/scoreAway are blank on non-scoring rows (substitutions etc.); running score must be carried forward.

The cdnnba files carry the richer CDN schema, including `timeActual` (real UTC timestamps per action) and a `possession` team field, plus assist/steal/block player attribution columns. That makes cdnnba the better cross-check for the v3 parse and the only historical source here with true event timestamps.

## License

Apache License 2.0 (LICENSE file in repo root). No additional usage restrictions stated in the repo. Underlying data is the NBA's own published data, scraped by the maintainer; fine for internal research and model training.

## Update cadence and currency

- 2025-26: complete through the Finals (full regular season committed 2026-04-25; full playoffs 2026-07-17).
- In-season cadence is roughly monthly in arrears (updates landed Jan 31, Feb 25, Mar 19, Apr 25 during 2025-26), not daily or weekly.
- 2026-27 (the design's year-to-date holdout): not yet in the repo as of the Nov 6, 2026 commit. The holdout still needs our own capture for now.

## Why ADOPT (and the limits)

1. It is the realistic route to raw playbyplayv3 at all: stats.nba.com times out from this VM's egress, so re-scraping four seasons game-by-game ourselves was never a live option; this repo hands us the identical source data in ~120 MB.
2. Completeness is verified, not claimed: two of the four seasons were fully downloaded and counted (1,230/1,230 games each), and the file pattern is uniform across seasons from one build pipeline.
3. It covers all three PBP dialects the design wants (v3 for the parser, cdnnba for timestamps/possession cross-checks, pbpstats possession rows for 2022-23 → 2024-25 validation).
4. Limits that keep the training lane's work valuable: no box scores, no stints (derive from subs), v2/pbpstats/datanba stop at 2024-25 so cross-source joins narrow in 2025-26, no 2026-27 yet, and the raw v3 traps (empty-actionType auxiliary rows, blank scores) still require our parser checklist. Hence: adopt as primary for PBP, cross-check against the lane's assembled set on overlapping seasons, keep the lane's box/team tables.
