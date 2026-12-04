# Signal vs Noise: beezy's own study, from duck02

## The short version

We rebuilt the BasketballPredict "Scoring Signal vs. Noise" study on our own data, same method, same population, and then ran the same stat battery against two more targets: next season's rebounds per minute and assists per minute.

For scoring, the answer is the same one the original graphic found. What a player did per minute last season is the signal: his scoring rate, his shot volume, and how much of the offense ran through him. Those numbers repeat year to year and they predict next season's scoring. Shooting percentages are the trap. Field goal percentage is one of the steadiest stats in the study (it repeats at 0.84) and it predicts next season's scoring at 0.01, which is nothing. Three-point attempt rate repeats at 0.93 and predicts scoring slightly backwards. A stat can be a stable description of a player's style and carry no information about how much he will score.

Recency is weaker than it looks. A player's scoring over his final five games of the season predicts his next season better than his final single game does, but neither comes close to his full-season rate, and the final-game number barely repeats at all (0.36). The home and road split is pure noise: it predicts at -0.02 and repeats at 0.06.

The two extension targets are even more role-driven than scoring. Rebounds per minute is the single most stable number in the whole study (predicts 0.95, repeats 0.95), and the stats that predict rebounding best after rebounding itself are positional fingerprints: high field goal percentage (0.61, the big-man profile) and, in the other direction, three-point attempt rate (-0.63) and free throw percentage (-0.52), which mark perimeter players. Assists per minute predicts itself at 0.90, and after that the best predictors are again usage stats, not efficiency stats. Assist to turnover ratio repeats well (0.76) but predicts next season's assist rate only modestly (0.38).

One honest difference from the original graphic: our two recency rows (final five games, final game) come in higher than theirs. Every other row matches theirs to within a hundredth or two, and our qualified population is exactly their 190 players, so the gap is a definition difference in the recency windows, not a data difference. We define both windows over the player's own final games played; theirs is not documented beyond the label.

## Method

- Data: duck02 `player_game_repaired.parquet` only. Regular season games only. Seasons 2024-25 and 2025-26 as labeled in duck02.
- Minutes: official box-score minutes (`minutes_official`) where present, corrected possession-clock minutes otherwise, per the duck02 build guidance. Assists: official totals (`ast_official`) where present, reconstructed credits otherwise.
- Population: players with 1,000 or more regular-season minutes in BOTH 2024-25 and 2025-26. That is 190 players, the same count as the original study.
- For each 2024-25 stat: PREDICTS is the Pearson correlation with the 2025-26 target; REPEATS is the Pearson correlation with the same stat in 2025-26.
- Possessions used per minute is defined as (FGA + 0.44 x FTA + TOV) / minutes.
- Points, last 5 games: mean points per game over the player's final 5 regular-season games played in 2024-25. Points, final game: points scored in the player's last regular-season game played in 2024-25. Game order within a season follows the game_id sequence, which runs in schedule order.
- Home/road split: home points per minute minus road points per minute.
- Gates, matching the original study: 3-point percentage requires 100 or more attempts in that season; free throw percentage requires 50 or more attempts in that season; the home/road split requires 300 or more minutes at home and 300 or more on the road in that season. A percentage stat is only computed for a season in which its gate is met, which is why n shrinks on those rows.
- Reported values are rounded to 2 decimals. Full precision is in values.json. The aggregates behind every number are in player_season_aggregates.csv, and the computation is in compute_study.py.
- Verification: five headline correlations (scoring rate to scoring, field goal percentage to scoring, home/road split to scoring, rebound rate to rebounds, assist rate to assists) were recomputed by an independent path, pandas correlation against a manual numpy computation. All five agreed to better than 1e-9.

## Target 1: 2025-26 points per minute (the replication)

| Stat (2024-25) | Predicts | n | Repeats | n |
|---|---|---|---|---|
| Points per minute | 0.85 | 190 | 0.85 | 190 |
| Points per game | 0.83 | 190 | 0.85 | 190 |
| Possessions used per minute | 0.82 | 190 | 0.85 | 190 |
| Shot attempts per minute | 0.81 | 190 | 0.84 | 190 |
| Points, last 5 games | 0.75 | 190 | 0.67 | 190 |
| Free throw attempts per minute | 0.72 | 190 | 0.86 | 190 |
| Minutes per game | 0.61 | 190 | 0.71 | 190 |
| Points, final game | 0.58 | 190 | 0.36 | 190 |
| Start rate | 0.46 | 190 | 0.59 | 190 |
| Assists per minute | 0.45 | 190 | 0.90 | 190 |
| Free throw % | 0.37 | 175 | 0.78 | 172 |
| 3-point attempts per minute | 0.31 | 190 | 0.90 | 190 |
| True shooting % | 0.11 | 190 | 0.66 | 190 |
| 3-point % | 0.08 | 168 | 0.51 | 166 |
| Field goal % | 0.01 | 190 | 0.84 | 190 |
| Home/road split | -0.02 | 190 | 0.06 | 190 |
| 3-point attempt rate | -0.13 | 190 | 0.93 | 190 |

Against the original graphic, 15 of these 17 rows match to within 0.02 on both numbers. The two exceptions are the recency rows (last 5 games: ours 0.75 and 0.67, theirs 0.66 and 0.51; final game: ours 0.58 and 0.36, theirs 0.39 and 0.17), explained in the lead: a window-definition difference.

## Target 2: 2025-26 rebounds per minute

| Stat (2024-25) | Predicts | n | Repeats | n |
|---|---|---|---|---|
| Rebounds per minute | 0.95 | 190 | 0.95 | 190 |
| Rebounds per game | 0.84 | 190 | 0.91 | 190 |
| Field goal % | 0.61 | 190 | 0.84 | 190 |
| True shooting % | 0.26 | 190 | 0.66 | 190 |
| Free throw attempts per minute | 0.23 | 190 | 0.86 | 190 |
| Start rate | 0.13 | 190 | 0.59 | 190 |
| Points, last 5 games | 0.08 | 190 | 0.67 | 190 |
| Points per minute | 0.07 | 190 | 0.85 | 190 |
| Home/road split | 0.06 | 190 | 0.06 | 190 |
| Points per game | 0.03 | 190 | 0.85 | 190 |
| Possessions used per minute | 0.03 | 190 | 0.85 | 190 |
| Points, final game | -0.01 | 190 | 0.36 | 190 |
| Minutes per game | -0.03 | 190 | 0.71 | 190 |
| Shot attempts per minute | -0.05 | 190 | 0.84 | 190 |
| Assists per minute | -0.12 | 190 | 0.90 | 190 |
| 3-point % | -0.17 | 168 | 0.51 | 166 |
| Free throw % | -0.52 | 175 | 0.78 | 172 |
| 3-point attempts per minute | -0.57 | 190 | 0.90 | 190 |
| 3-point attempt rate | -0.63 | 190 | 0.93 | 190 |

Read: rebounding is a position and role stat. Nothing about scoring volume predicts it. The negative rows are perimeter-player markers, not causes.

## Target 3: 2025-26 assists per minute

| Stat (2024-25) | Predicts | n | Repeats | n |
|---|---|---|---|---|
| Assists per minute | 0.90 | 190 | 0.90 | 190 |
| Assists per game | 0.85 | 190 | 0.88 | 190 |
| Possessions used per minute | 0.50 | 190 | 0.85 | 190 |
| Points per game | 0.42 | 190 | 0.85 | 190 |
| Shot attempts per minute | 0.41 | 190 | 0.84 | 190 |
| Points, last 5 games | 0.41 | 190 | 0.67 | 190 |
| Free throw attempts per minute | 0.40 | 190 | 0.86 | 190 |
| Assist/turnover ratio | 0.38 | 190 | 0.76 | 190 |
| Points per minute | 0.37 | 190 | 0.85 | 190 |
| Minutes per game | 0.37 | 190 | 0.71 | 190 |
| Points, final game | 0.31 | 190 | 0.36 | 190 |
| Start rate | 0.23 | 190 | 0.59 | 190 |
| 3-point attempts per minute | 0.11 | 190 | 0.90 | 190 |
| Free throw % | 0.09 | 175 | 0.78 | 172 |
| Home/road split | -0.04 | 190 | 0.06 | 190 |
| 3-point attempt rate | -0.11 | 190 | 0.93 | 190 |
| Field goal % | -0.14 | 190 | 0.84 | 190 |
| 3-point % | -0.20 | 168 | 0.51 | 166 |
| True shooting % | -0.20 | 190 | 0.66 | 190 |

Read: playmaking follows the ball. The best non-assist predictors of next season's assist rate are how much of the offense a player used and how much he scored, which is the profile of a primary ball handler.

## Not computable from box scores

The original graphic includes five stats that need shot-location or player-tracking data. duck02 carries neither: its shooting fields split only into two-point and three-point attempts, with no zone or tracking fields. These are therefore NOT COMPUTABLE in this study:

- Drives per minute
- Touches per minute
- Rim shot share
- Open shot share
- Mid-range share

In the original, drives per minute (predicts 0.59, repeats 0.89) and touches per minute (0.53, 0.87) sat in the steady-and-predictive quadrant, and rim share, open shot share, and mid-range share repeated strongly (0.92, 0.91, 0.89) while predicting scoring at or below zero. Our box-score battery cannot test any of the five.

## Robustness footnote (Spearman, primary target only)

Rank correlations tell the same story as the Pearson numbers above, with no change in ordering that matters. Points per minute: predicts 0.81, repeats 0.81. Possessions used per minute: 0.80 and 0.83. Field goal percentage: 0.05 and 0.72. Three-point attempt rate: -0.18 and 0.90. Home/road split: -0.04 and 0.05. Full Spearman values for every base-battery stat are in values.json under `spearman_primary_target`.

## Files

- values.json: full-precision values per target per stat, with n for both correlations.
- player_season_aggregates.csv: the 380 qualified player-season rows (190 players, two seasons) with raw totals and every derived stat, so any correlation here can be recomputed from the aggregates alone.
- compute_study.py: the full computation, rerunnable against duck02.
