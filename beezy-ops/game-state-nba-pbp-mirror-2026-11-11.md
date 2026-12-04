# ESPN NBA Play-by-Play Mirror — Banking Report (Lane 8, game-state build-out)

Date: 2026-11-11 (America/Chicago). Scope: BANKING ONLY.

## Result

The ESPN NBA play-by-play dataset is banked in full. Every season the source serves is now mirrored.

- **GCS prefix banked:** `gs://concrete-crow-445205-m4-mlb-data/NBA/hoopr/pbp/` (files: `play_by_play_{season}.parquet`)
- **Seasons banked:** 26 (hoopR seasons 2002–2027; hoopR season = year the season ends, so 2002 = 2001-02 and 2027 = the in-progress 2026-27 season)
- **Totals:** 31,301 games, 14,285,812 rows, 440,166,951 bytes (419.78 MiB)
- **Failed seasons:** none. No gaps in 2002–2027.
- **Code PR needed:** No. `nba/data/hoopr.py` already defines the dataset and its CLI already selects it (`--datasets pbp`); no code change was made and no PR was opened.

## Mirror machinery matched

- Script: `nba/data/hoopr.py` in the mlb-betting repo. Dataset definition: name `pbp`, GitHub release tag `espn_nba_pbp`, file stem `play_by_play`, group `extra`, first season 2002, required columns `game_id`, `season`.
- Contract matched exactly: byte-for-byte copies of the upstream parquet assets (no re-encoding), GCS layout `NBA/hoopr/{dataset}/{stem}_{season}.parquet`, sha256 manifest at `NBA/hoopr/_manifest.json`, run sentinel at `NBA/hoopr/last_refresh.json`.
- The pre-existing bank held the three core datasets (player_boxscores, team_boxscores, schedules) for seasons 2019–2027 only; `pbp/` did not exist. The manifest now holds 53 entries (27 prior, untouched, plus 26 new pbp entries in the identical entry format: url, sha256, bytes, rows, columns, fetched_at, checked_at). `last_refresh.json` was updated with this backfill run's summary (mode backfill, 26 files, counts new=26, status ok), matching what `hoopr.run()` writes.
- Coverage note: the task brief expected the banked window to start around 2019-20, but the PBP source actually serves back to 2002, so per the brief's "take whatever the source actually offers" instruction all 26 served seasons were banked. The 2019–2027 subset alone is 10,399 games / 4,918,321 rows.
- Execution route (disclosed): upstream files were fetched byte-for-byte over HTTPS with User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)` and uploaded with `gcloud storage cp` (never gsutil), per the banking instructions for this VM. The manifest/sentinel updates replicate `hoopr.py`'s own write format field-for-field. Going forward, the normal `python3 -m nba.data.hoopr --mode refresh --datasets pbp` path will pick these files up as already-mirrored (skip/shrink-guard logic applies as usual).

## Per-season table

Season is the hoopR season (ending year). Games = distinct `game_id` count in the file. Source for every row is the sportsdataverse-data GitHub release asset shown.

| Season | Games | Rows | Bytes | Cols | Sample game_id | Source |
|---|---|---|---|---|---|---|
| 2002 | 528 | 222,565 | 5,961,240 | 63 | 220612017 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2002.parquet |
| 2003 | 1,052 | 461,933 | 12,357,747 | 63 | 230615024 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2003.parquet |
| 2004 | 1,257 | 559,098 | 14,916,225 | 63 | 240615008 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2004.parquet |
| 2005 | 1,294 | 586,720 | 15,885,988 | 63 | 250623024 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2005.parquet |
| 2006 | 1,303 | 589,571 | 16,302,510 | 63 | 260615014 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2006.parquet |
| 2007 | 1,294 | 584,903 | 16,160,695 | 63 | 270614005 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2007.parquet |
| 2008 | 1,302 | 581,843 | 16,101,979 | 63 | 280617002 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2008.parquet |
| 2009 | 1,313 | 582,144 | 16,149,105 | 63 | 290614019 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2009.parquet |
| 2010 | 1,308 | 583,489 | 16,200,279 | 63 | 300617013 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2010.parquet |
| 2011 | 1,307 | 583,384 | 16,445,112 | 63 | 310612014 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2011.parquet |
| 2012 | 1,075 | 476,417 | 13,466,767 | 63 | 320621014 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2012.parquet |
| 2013 | 1,312 | 577,054 | 17,528,316 | 64 | 400467339 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2013.parquet |
| 2014 | 1,315 | 591,570 | 18,865,857 | 64 | 400559378 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2014.parquet |
| 2015 | 1,308 | 592,731 | 18,868,809 | 64 | 400796850 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2015.parquet |
| 2016 | 1,314 | 595,518 | 19,031,936 | 64 | 400878160 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2016.parquet |
| 2017 | 1,310 | 596,910 | 19,118,857 | 64 | 400954514 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2017.parquet |
| 2018 | 1,310 | 601,641 | 19,558,107 | 64 | 401034616 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2018.parquet |
| 2019 | 1,314 | 626,302 | 20,828,660 | 64 | 401134820 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2019.parquet |
| 2020 | 1,139 | 545,584 | 18,496,624 | 66 | 401248438 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2020.parquet |
| 2021 | 1,172 | 545,461 | 18,649,937 | 68 | 401344140 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2021.parquet |
| 2022 | 1,324 | 617,779 | 21,189,481 | 68 | 401442535 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2022.parquet |
| 2023 | 1,321 | 620,855 | 20,987,371 | 68 | 401544850 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2023.parquet |
| 2024 | 1,320 | 614,447 | 20,598,361 | 68 | 401656363 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2024.parquet |
| 2025 | 1,324 | 624,997 | 21,409,425 | 68 | 401766128 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2025.parquet |
| 2026 | 1,325 | 642,472 | 22,274,408 | 68 | 401859967 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2026.parquet |
| 2027 | 160 | 80,424 | 2,813,155 | 68 | 401909960 | https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_2027.parquet |

## Integrity verification

- Every file passed the mirror's own validation standard before upload: PAR1 parquet magic at head and tail, readable footer, required columns `game_id` and `season` present, rows > 0, and the file's `season` values match its season label.
- Full-column read of `game_id`/`season` for all 26 files (games counted from distinct game_ids, not metadata alone).
- Post-upload: `gcloud storage ls -l` on the prefix shows 26 objects whose byte sizes match the validated local files exactly (total 440,166,951 bytes). Round-trip spot parse from GCS for seasons 2002, 2019, and 2027: sha256 of the GCS copy equals the local validated file, row/column counts match, required columns present.
- Column-count drift (63 in 2002–2012, 64 in 2013–2019, 66 in 2020, 68 in 2021–2027) is upstream schema evolution in the source files, not corruption; the required columns are present in every season.

## Coverage notes and incidents

- Expected small seasons, all genuine upstream coverage, not failures: 2002 (528 games; ESPN PBP coverage was partial in 2001-02), 2012 (1,075 games; lockout-shortened), 2020 (1,139; COVID-shortened/bubble), 2021 (1,172; 72-game season), 2027 (160 games; 2026-27 season in progress as of Nov 11, 2026, will grow on refresh).
- Incident during banking: the first downloads of seasons 2025 and 2026 arrived truncated through the VM egress proxy (12,693,504 of 21,409,425 bytes and 3,067,904 of 22,274,408 bytes). Both were caught by the parquet footer check before upload, re-downloaded to the exact upstream Content-Length, re-validated, and only then uploaded. No truncated bytes ever reached GCS.
- No season returned 404; the source serves every season from its stated first season (2002) through the current season (2027).

## Scope confirmation

Banking only. No outcomes derivation, no first-basket work, no classifier work, no model runs, and no repository code or behavior changes were made. The in-flight minutes coordinator's worktrees (`mlb-betting-minutes-run`, `mlb-betting-arm-s`, `mlb-betting-arm-t`, `mlb-betting-designations`, `mlb-betting-prose`) were not touched; all scratch work was done in `/tmp/pbp-mirror`.
