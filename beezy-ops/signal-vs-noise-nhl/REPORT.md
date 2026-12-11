# Signal vs Noise, NHL Edition: Which Stats Actually Carry Over

Beezy's own version of the "which NHL stats matter" study, built from our banks only and designed to fix the two weaknesses of the RotoBot graphic it answers: this one runs season over season (2024-25 stats against 2025-26 outcomes, full seasons on both sides) instead of split-half inside one partial season, and every stat has one declared target stated up front, so the numbers rank cleanly inside each family.

## The short version

Volume and role carry over; efficiency and splits mostly do not.

Points per game is the bar, as scoring rate was in the NBA study: last season's points per game predicts this season's at 0.87. Right behind it, shot attempts per game call next season's shots on goal at 0.84, and close-range shots (attempts from 20 feet and in) call next season's goals at 0.77, better than total shots on goal manage (0.73), while repeating at 0.91, the steadiest of the shot stats. Power-play points per game predict points at 0.81: where a player sits in the power-play hierarchy is close to who he is as a scorer.

Ice time is the clearest case of steady but limited. Time on ice per game repeats at 0.90, nearly the steadiest number in the study, and predicts points at only 0.41. Deployment is stable year to year; minutes alone do not make the scorer. The predictive part of ice time is the power-play share, not the total.

Hits are a stable identity that points the wrong way: hits per game repeat at 0.91 and predict points at -0.35. The hitters are reliably the same players every year, and they are reliably not the scorers.

Save percentage is the loudest noise in the study. Among the 39 goalies with 25 or more starts in both seasons, last year's save percentage repeats at 0.07 and predicts this year's goals allowed per start at -0.13, the right sign with no strength behind it. Saves per start, a workload stat, repeats at 0.40. One honest caution: 39 goalies is a small sample, and each of these correlations carries a standard error of roughly 0.16, so the right reading is "no signal found at this size," not a precise zero.

Shooting percentage looks far better here (predicts goals at 0.55, repeats at 0.63) than in RotoBot's split-half version (0.21 and 0.29). That gap is mostly study design, not disagreement: full seasons on both sides of the comparison stabilize a stat that looks like luck across two-month samples.

The splits and the legacy stats are noise. The home/road split predicts points at 0.22 and repeats at 0.13. Plus-minus predicts points at 0.10 and repeats at 0.34. Points from the last five games of the season predict next season at 0.58 but repeat at only 0.42, the same recency pattern the NBA study found.

At team level (all 32 franchises), shots allowed per game repeats at 0.54 but predicts next season's goal differential at only -0.20, and goal differential itself repeats at just 0.32. With 32 teams the standard error on each correlation is roughly 0.17, so treat the team panel as directional.

## Skaters

Qualification: 40 or more games played in both 2024-25 and 2025-26 (regular season). 500 skaters qualify. Predicts is the correlation of the 2024-25 stat with the 2025-26 target; repeats is the correlation of the stat with itself across the two seasons.

| Stat (2024-25) | Target (2025-26) | Predicts | Repeats | n |
|---|---|---|---|---|
| Points per game | Points per game | 0.87 | 0.87 | 500 |
| Shot attempts per game | Shots on goal per game | 0.84 | 0.90 | 500 |
| Power-play points per game | Points per game | 0.81 | 0.84 | 500 |
| Close-range shots per game | Goals per game | 0.77 | 0.91 | 500 |
| Shots on goal per game | Goals per game | 0.73 | 0.88 | 500 |
| Points, last 5 games (per game) | Points per game | 0.58 | 0.42 | 500 |
| Shooting % | Goals per game | 0.55 | 0.63 | 441 |
| Time on ice per game | Points per game | 0.41 | 0.90 | 500 |
| Home/road split (home minus road points per game) | Points per game | 0.22 | 0.13 | 500 |
| Plus-minus per game | Points per game | 0.10 | 0.34 | 500 |
| Faceoff % | Points per game | -0.18 | 0.61 | 176 |
| Hits per game | Points per game | -0.35 | 0.91 | 500 |

## Goalies

Qualification: 25 or more starts in both seasons. 39 goalies qualify, stated plainly: the pool of true starters who held the job both years is this small, and the gate was not lowered to inflate it. All rates are computed over started games only.

| Stat (2024-25) | Target (2025-26) | Predicts | Repeats | n |
|---|---|---|---|---|
| Saves per start | Saves per start | 0.40 | 0.40 | 39 |
| Goals allowed per start | Goals allowed per start | 0.17 | 0.17 | 39 |
| Save % | Goals allowed per start | -0.13 | 0.07 | 39 |

For save percentage, the repeats column is save percentage against itself; the predicts column uses goals allowed per start as the target, matching the original study's design.

## Teams

All 32 franchises, no qualification gate. Standard error on each correlation is roughly 0.17 at this size.

| Stat (2024-25) | Target (2025-26) | Predicts | Repeats | n |
|---|---|---|---|---|
| Shots allowed per game | Goal differential per game | -0.20 | 0.54 | 32 |
| Goal differential per game | Goal differential per game | 0.32 | 0.32 | 32 |

For shots allowed, the repeats column is shots allowed against itself.

## Method

Sources, all beezy banks: the skater, goalie, and team box-score masters and the banked play-by-play shot extracts under res07-work/data/nhlroot/NHL/. Regular season only (game type 2), seasons 2024-25 and 2025-26. No prices anywhere in this study.

Definitions. Shot attempts are all attempts in the play-by-play bank (goal, shot on goal, miss, block) credited to the shooter; shots on goal are goals plus shots on goal. Close-range shots are attempts with a recorded distance of 20 feet or less. Shooting percentage is goals divided by shots on goal. Time on ice, power-play points, hits, plus-minus, points, and the home/road split come from the box-score masters (time on ice is the box score's recorded toi, a real source, so the TOI row is fully computed). Points, last 5 games is the player's points per game over his final five games of each season. Goalie rates use started games only. Teams are paired by abbreviation, which is stable across both seasons for all 32 franchises; team_id is not, because Utah carried id 59 in 2024-25 and 68 in 2025-26.

Gates. Skaters: 40 or more games in both seasons. Shooting percentage adds a gate of 50 or more shots on goal in each season (441 of the 500 qualify). The home/road split is computed only for players with 10 or more home and 10 or more road games in a season; every qualified skater clears it, so its n stays 500. Goalies: 25 or more starts in both seasons.

Cross-checks. Shot-bank shots on goal against box-score shots on goal per player-season: correlation 0.9998, mean absolute difference 0.61 shots over a full season. No expected-goals field is used anywhere in this study (close range is raw distance), so the standing tip-in relabeling rule for xG-derived stats does not apply to any number here.

Verification. Eight headline correlations (attempts, close-range shots, points per game, shooting percentage, faceoff percentage, save percentage, saves per start, team goal differential) were recomputed by an independent path, pandas correlations run directly on the published aggregates file against the study's numpy computation. Worst disagreement across all eight checks: 2.3e-15, with every n identical. The recompute script is verify_study.py, next to compute_study.py.

## Adapted and not computable

Faceoff percentage is the one row that could not be run exactly as specified. The assigned gate was 200 or more faceoffs taken in each season, and no bank we hold records faceoff attempts: the box score carries only a per-game faceoff percentage, and it records 0.0 in games where the player took no draws at all, so attempts cannot be reconstructed. The adapted version, stated openly: a game counts as a faceoff-active game when the player's percentage is above 0 (he won at least one draw, which proves he took at least one); the season stat is his mean percentage across active games; the gate is 20 or more active games in each season, which leaves 176 skaters, essentially the league's regular draw-takers. Two biases ride along: a game where a player took draws and lost every one is indistinguishable from a game where he took none, which pushes the percentage slightly upward for everyone, roughly uniformly among regular draw-takers; and the per-game percentage is unweighted, so a season figure weights a two-draw game the same as a fifteen-draw game. Read the row as directional.

PDO is skipped, by design and in one line: PDO is a team-level luck index (shooting percentage plus save percentage), not a player skill stat, and it has no honest player-level form in this battery.

Nothing else in the assigned battery went uncomputed. In particular, time on ice had a real source in the box-score masters, so the TOI row is a full computation, not a proxy.
