# BNK-25: 2026-27 NBA play-by-play bank (ESPN)

Status: COMPLETE for the backfill window, Dec 2, 2026. Nightly capture script is in this folder and ready for the parent to schedule.

## What this closes

The fleet had no 2026-27 NBA play-by-play from any free source. The archive sources top out at 2025-26 and stats.nba.com is unreachable from this machine. This bank pulls the current season directly from ESPN's public site API, game by game, so the season now exists in our own storage and grows nightly.

## Coverage (verified from the files on disk)

- Window: opening night Oct 20, 2026 through Dec 2, 2026 (44 scoreboard dates).
- Expected completed regular-season games: 311. Banked: 311. Failures: 0.
- Total plays: 153,964 (412 to 611 per game). The play count summed from the raw files matches the normalized table exactly.
- Every raw file on disk parses and carries a plays list; a game was counted as banked only after its written file passed that check.
- Two dates in the window had no games at all: Nov 3, 2026 (Election Day) and Nov 26, 2026 (Thanksgiving).
- Dec 2, 2026: the date's 11 games were still in progress or not yet started when the backfill ran (early evening Central), so none are in this bank yet. They are listed as not_final in coverage.json and the nightly capture picks them up once they are final. First nightly run for Dec 2 closes the window completely.
- Per-date detail (expected vs banked, play counts, the not-final list) is in coverage.json in this folder.

## Files

- raw/<YYYYMMDD>/<event_id>.json: the untouched ESPN summary response per game, one file per game, 311 files. Banked first, never modified after banking.
- plays.jsonl: normalized plays table, 153,964 rows, rebuilt from raw by espn_pbp.py.
- games.jsonl: one row per game with date, start time, home and away team ids, abbreviations, and final scores.
- coverage.json: machine-readable coverage from the backfill run.
- capture_log.jsonl: one line per nightly capture run (appended by the script).
- espn_pbp.py: shared capture and normalization library. backfill.py: the one-time window driver. capture_nightly.py: the nightly script.

## Normalized plays schema (plays.jsonl)

One row per play, sorted by date, game, sequence.

- game_id: ESPN event id (for example 401909088).
- date: scoreboard date, YYYYMMDD.
- sequence: play sequence number within the game; play_id: ESPN play id.
- period: quarter or overtime number. clock: time remaining in the period as displayed (for example "11:24"); clock_seconds_remaining: the same value in seconds.
- team_id: ESPN team id for the play's team; team_side: home or away.
- athlete_ids: ESPN athlete ids of the play's participants, in the order ESPN lists them (one for most plays, more for jump balls, assists, substitutions, and fouls with a shooter).
- play_type_id and play_type: ESPN play type (for example "Jump Shot", "Out of Bounds - Lost Ball Turnover"). text: the full play description. short_description: ESPN's short label.
- shot_x, shot_y: shot coordinates in ESPN's court units where present, null otherwise. ESPN marks missing coordinates with a large negative sentinel value; the normalizer nulls any value outside the court range. Of 69,741 shooting plays, 54,841 carry real coordinates.
- scoring_play, shooting_play: ESPN's flags. score_value: points scored on the play. points_attempted: points the shot was worth.
- home_score, away_score: the score after the play. wallclock: the real-world UTC timestamp of the play, where ESPN provides one.

## Nightly capture

Run from this folder:

    python3 capture_nightly.py

With no argument it banks yesterday's completed regular-season games (Eastern date, matching ESPN's scoreboard dates), skips any game whose raw file is already on disk and valid, rebuilds plays.jsonl and games.jsonl, and appends a line to capture_log.jsonl. Pass an explicit date (python3 capture_nightly.py 20261202) to bank or re-run a specific night. Re-running a date is safe and changes nothing for games already banked; this was verified against Dec 1, 2026 (8 expected, 8 already banked, 0 newly banked, totals unchanged). No cron was created; scheduling is the parent's step.

Requests go gently: one retry on a transient failure, short sleeps between game downloads. The ESPN endpoints return 403 to any User-Agent containing an email address or "@", so the scripts send the plain declared agent string used across the beezy fetchers' ESPN exception (see the note at the top of espn_pbp.py).

## Derived uses this bank supports

- First basket and first scoring play: directly extractable. Every one of the 311 banked games has scoring plays flagged, so the first scoring play of a game is the lowest-sequence row with scoring_play set, and the first made basket is the lowest-sequence shooting play with score_value above zero. This gives the first-basket family the outcome bank it has been missing, for this season at least.
- Stint reconstruction: possible from the play stream. Substitution plays appear in sequence with the entering and leaving athletes in participants, and every play carries period and clock, so on-court five-man units can be walked forward from the starting units the same way standard play-by-play stint builders work. Lineup and on/off work for 2026-27 no longer has to wait for an external archive to publish the season.
- Shot charts and shot-quality inputs: coordinates on 54,841 shooting plays, joined to the shooter through athlete_ids and to game state through period, clock, and the running score.

## Caveats

- Athlete ids are ESPN's own id system. They are banked exactly as given and no bridge to any other id system (duck02, NBA, BettingPros) was attempted in this lane. Any consumer that needs to join these plays to another source must build that bridge separately and treat it as its own verified artifact.
- Team ids are also ESPN's. games.jsonl carries abbreviations alongside, which is the practical join key for team-level work.
- ESPN's summary for a game is a finished-game record. Games are only banked once the scoreboard marks them final, so a night's games exist here the morning after, not live.
- The raw bank starts at Oct 20, 2026. Nothing before opening night of 2026-27 exists in this source lane, and preseason games are excluded by design (regular season only, scoreboard season type 2).
