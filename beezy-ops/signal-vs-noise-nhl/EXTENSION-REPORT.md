# Signal vs Noise, NHL Edition: Extension (RES-32)

This extension adds the PuckPredict graphic's extra rows to beezy's NHL Signal vs Noise study (RES-31) and splits every skater row by position, forwards against defensemen. Same banks, same design as the original study: 2024-25 stats against 2025-26 outcomes, regular season, no prices. PuckPredict's design differs from the original RotoBot graphic in one important way: it uses a single target, next season's goals per game, for every stat, and its population is forwards only, 40 or more games in both seasons. Our forwards population under the same gate is 338 players, the same headcount they published.

## The headline test: shooting percentage, forwards only

Yes, it falls, essentially all the way. In RES-31's pooled all-skater population, shooting percentage predicted next season's goals per game at 0.55 and repeated at 0.63 (n=441, gate of 50 or more shots on goal in each season). Split by position with the identical gate, forwards come in at 0.32 predicting and 0.35 repeating (n=314), and defensemen at 0.30 and 0.24 (n=127). PuckPredict's forwards-only numbers were 0.36 and 0.38. Our forwards land within 0.04 of theirs on both columns.

The pooled number was a between-position artifact. Defensemen cluster at low shooting percentages and low goal rates; forwards sit higher on both. Pooling the two groups manufactures correlation that neither group carries on its own: the pooled predicts of 0.55 sits above both split values (0.32 and 0.30), which is only possible when the group difference itself is doing the work. RES-31's read on shooting percentage, that full seasons make it look far more real than the split-half study suggested, does not survive the position split. Within a position, shooting percentage is mostly noise with a small real residue, much closer to the folklore than to our pooled figure.

## What replicated from PuckPredict

Run on our forwards population (n=338, their population), five of their rows match ours to both decimals: power-play goals per game (0.64 predicts, 0.69 repeats), assists per game (0.66, 0.84), shots per 60 minutes (0.62, 0.85), goals per game over the final five games (0.37, 0.16), and goals in the final game (0.17, 0.07). Their oddity replicates too: high-danger attempt share predicts goals at -0.17 in our data against their -0.12, while repeating at 0.70 against their 0.74. The share of a forward's attempts that come from in close is a stable trait that carries no goal signal, slightly negative if anything. Unblocked attempts per game predict goals at 0.77 and repeat at 0.90, right alongside total attempts.

Two rows differ for a stated reason. Their danger tiers use cutoffs they do not publish; ours are explicit distance bands, high danger at 10 feet and in, mid danger from 10 to 20 feet. Our mid-danger row matches their mid-danger predicts exactly (0.72) with a lower repeat (0.84 against 0.91). Our high-danger row, on the much tighter 10-foot band, predicts at 0.50, well under their 0.71: most of what standard high-danger definitions capture lives in the 10 to 20 foot band in our split, not inside 10 feet. And pooled across all skaters, high-danger attempt share flips sign to +0.32 predicting, another between-position artifact: defensemen shoot rarely from in close and score rarely, forwards do both more, so the pooled share inherits the position gap.

## What the position splits changed elsewhere

Time on ice is the other big correction. RES-31 read pooled ice time as steady but limited: repeats 0.90, predicts points at 0.41. Within positions it is a real predictor: forwards 0.79 predicting (0.87 repeating), defensemen 0.61 (0.81). The pooled 0.41 was dragged down by defensemen, who play the most minutes and score the least. The honest sentence is narrower than the original: minutes alone do not separate scorers across positions, but inside a position, deployment is close to destiny.

The rest of the original battery is stable under the split. Points per game remains the bar in both groups (forwards 0.86, defensemen 0.82). Attempts per game call next season's shots on goal at 0.89 for forwards and 0.85 for defensemen. Hits per game repeat at 0.91 and 0.89 and predict points negatively in both groups (-0.39 and -0.36), so the wrong-way identity is not a pooling trick. The home/road split is noise in both groups (predicts 0.24 and 0.09). One cell is empty by construction: no defenseman clears the faceoff gate of 20 draw-active games in both seasons, so the defensemen faceoff row is n=0 and flagged rather than filled.

## Not computable: power-play and even-strength ice time

Both rows are not computable from our banks, and the gap matters beyond this study. The box-score master records total time on ice per player per game (toi_sec) and nothing else: there is no strength split anywhere in it, and a total cannot be decomposed after the fact. The only shift-level bank we hold (beezy/nhl-shifts) covers 163 games, all in November 2026, built for the OPS-20 saves bank; it sits in the wrong seasons, at the wrong scale, and its rows carry no strength state per shift in any case. PuckPredict's rows (power-play ice time predicts goals at 0.73, even-strength at 0.68) cannot be checked, extended, or used by us until that source exists.

What would fill it: full-season shift data for 2024-25 and 2025-26. Two routes produce it. The NHL shiftcharts JSON for all roughly 1,312 regular-season games per season, merged with penalty events so each shift can be assigned a strength state; or the official NHL HTML time-on-ice reports (the TV and TH report pair for every game), which print per-player even-strength, power-play, and shorthanded time directly and need no merge. The HTML route is the cheaper build: it is the same report family the shifts pull already parses for its fallback games. Until one of those is banked, any model feature that wants power-play deployment, including the shots-on-goal model's known missing split, stays unbuilt rather than proxied.

## Tables

Predicts is the correlation of the 2024-25 stat with the 2025-26 target; repeats is the correlation of the stat with itself across the two seasons. Gates: 40 or more games played in both seasons everywhere; shooting percentage adds 50 or more shots on goal in each season; faceoff percentage keeps RES-31's adapted gate (20 or more games with at least one draw won, each season). Position groups: forwards are listed C, L, or R; defensemen are listed D; the group comes from the player's 2024-25 listing. The box master carries exactly these four position values in both seasons, so there are no hybrid listings to map.

### Part 1 rows (PuckPredict battery), target: goals per game

| Stat (2024-25) | PuckPredict predicts | PuckPredict repeats | Forwards predicts | Forwards repeats | Forwards n | All skaters predicts | All skaters repeats | All skaters n |
|---|---|---|---|---|---|---|---|---|
| Unblocked attempts per game | 0.76 | 0.90 | 0.77 | 0.90 | 338 | 0.73 | 0.90 | 500 |
| Mid-danger attempts per game (10-20 ft) | 0.72 | 0.91 | 0.72 | 0.84 | 338 | 0.78 | 0.87 | 500 |
| High-danger attempts per game (10 ft and in) | 0.71 | 0.86 | 0.50 | 0.79 | 338 | 0.67 | 0.88 | 500 |
| High-danger attempt share | -0.12 | 0.74 | -0.17 | 0.70 | 338 | 0.32 | 0.87 | 500 |
| Power-play goals per game | 0.64 | 0.69 | 0.64 | 0.69 | 338 | 0.70 | 0.72 | 500 |
| Assists per game | 0.66 | 0.84 | 0.66 | 0.84 | 338 | 0.59 | 0.82 | 500 |
| Shots per 60 minutes | 0.62 | 0.85 | 0.62 | 0.85 | 338 | 0.72 | 0.89 | 500 |
| Goals per game, final 5 games | 0.37 | 0.16 | 0.37 | 0.16 | 338 | 0.48 | 0.25 | 500 |
| Goals, final game | 0.17 | 0.07 | 0.17 | 0.07 | 338 | 0.24 | 0.09 | 500 |
| Power-play ice time per game | 0.73 | 0.92 | not computable | not computable | n/a | not computable | not computable | n/a |
| Even-strength ice time per game | 0.68 | 0.83 | not computable | not computable | n/a | not computable | not computable | n/a |

PuckPredict's danger cutoffs are unpublished; the distance bands in our rows are our approximation, disclosed in the method notes. Their population is forwards only, so their columns belong next to our forwards columns, not the all-skater ones.

### Original RES-31 battery, split by position

| Stat (2024-25) | Target (2025-26) | Forwards predicts | Forwards repeats | Forwards n | Defensemen predicts | Defensemen repeats | Defensemen n |
|---|---|---|---|---|---|---|---|
| Points per game | Points per game | 0.86 | 0.86 | 338 | 0.82 | 0.82 | 162 |
| Shot attempts per game | Shots on goal per game | 0.89 | 0.92 | 338 | 0.85 | 0.87 | 162 |
| Power-play points per game | Points per game | 0.81 | 0.84 | 338 | 0.80 | 0.83 | 162 |
| Close-range shots per game (20 ft and in) | Goals per game | 0.68 | 0.85 | 338 | 0.61 | 0.81 | 162 |
| Shots on goal per game | Goals per game | 0.76 | 0.89 | 338 | 0.62 | 0.84 | 162 |
| Points, last 5 games (per game) | Points per game | 0.57 | 0.42 | 338 | 0.48 | 0.32 | 162 |
| Shooting % | Goals per game | 0.32 | 0.35 | 314 | 0.30 | 0.24 | 127 |
| Time on ice per game | Points per game | 0.79 | 0.87 | 338 | 0.61 | 0.81 | 162 |
| Home/road split | Points per game | 0.24 | 0.13 | 338 | 0.09 | 0.12 | 162 |
| Plus-minus per game | Points per game | 0.23 | 0.38 | 338 | -0.02 | 0.23 | 162 |
| Faceoff % | Points per game | -0.18 | 0.61 | 176 | n/a | n/a | 0 |
| Hits per game | Points per game | -0.39 | 0.91 | 338 | -0.36 | 0.89 | 162 |

### Part 1 rows, defensemen (target: goals per game)

| Stat (2024-25) | Predicts | Repeats | n |
|---|---|---|---|
| Unblocked attempts per game | 0.63 | 0.86 | 162 |
| Mid-danger attempts per game (10-20 ft) | 0.58 | 0.78 | 162 |
| High-danger attempts per game (10 ft and in) | 0.56 | 0.66 | 162 |
| High-danger attempt share | 0.15 | 0.43 | 162 |
| Power-play goals per game | 0.60 | 0.63 | 162 |
| Assists per game | 0.62 | 0.79 | 162 |
| Shots per 60 minutes | 0.55 | 0.80 | 162 |
| Goals per game, final 5 games | 0.31 | 0.11 | 162 |
| Goals, final game | 0.03 | -0.06 | 162 |

No split cell falls in the flagged small range (below n=30) except the defensemen faceoff cell at n=0, which is empty by construction and shown as such. At n=162 the standard error on a defensemen correlation is roughly 0.08; at n=127 (defensemen shooting percentage) roughly 0.09.

## Method notes

Sources, all beezy banks: the skater box-score master and the banked play-by-play shot extracts under res07-work/data/nhlroot/NHL/, plus RES-31's published aggregates, which this extension extends rather than recomputes. Regular season only, seasons 2024-25 and 2025-26.

New fields. The shot bank's event column carries a block value for blocked attempts (43,877 of 156,622 regular-season events in 2024-25), so unblocked attempts are total attempts minus blocked attempts, an exact count, not an estimate. Blocked events carry a blocking player id on 99.97 percent of rows, confirming the event semantics. Danger tiers come from the bank's recorded shot distance, present on every shot row: high danger is distance of 10 feet or less, mid danger is over 10 and up to 20 feet, and RES-31's close-range row (20 feet and in) is the sum of the two. Power-play goals come from the box master's power_play_goals column. Shots per 60 minutes is box shots on goal divided by box time on ice, scaled to 60. The recency rows use goals rather than RES-31's points: goals per game over the player's final five games of each season, and the raw goal count in his final game of each season.

Consistency check: the extension rebuilds total attempts independently from the shot bank and compares against RES-31's banked attempts for every player-season. Mismatches: zero. The all-skater column of every original row reproduces RES-31's published values exactly, as it must, since the populations and gates are unchanged.

Verification. Five headline cells were recomputed by an independent path (wide pivot plus pandas correlations run on the published extended aggregates, against the study engine's row-loop numpy computation): forwards shooting percentage predicts and repeats, forwards high-danger attempt share predicts and repeats, forwards final-five goals predicts and repeats, defensemen high-danger attempts predicts, and all-skater unblocked attempts predicts. Worst disagreement across all ten numbers: 7.8e-16, with every n identical. The recompute script is verify_extension.py, next to compute_extension.py.
