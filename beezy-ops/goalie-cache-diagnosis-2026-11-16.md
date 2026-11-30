# Confirmed-goalie cache: diagnosis (Nov 16, 2026)

Follow-up to OPS-15, which found the projections job asking for a goalie file that does not exist, 54 times per run, with no job writing it.

## What the file is

`EVSweep/nhl_games/confirmed_goalies.json` in the data bucket: the day's confirmed NHL starting goalies (team -> goalie name), plus power-play units and injuries per team. Two readers, both fail-open (a missing or stale file changes nothing and breaks nothing):

- The NHL game model (`nhl/game/run_daily.py`, inside the daily-projections job) reads the confirmed starters and prices each game with the actual starting goalie. Without the file, every game is priced on an inferred 75/25 blend of the starter and backup.
- The NHL prop board (`ev/daily_projections.py`) reads the same file for display-only annotations: which power-play unit a skater is on, and whether he is OUT / IR / day-to-day. Without the file, those fields are always blank.

## What was supposed to write it

A refresh module (`nhl/data/rotowire_lineups.py`, `--refresh`): one request to RotoWire's NHL lineups page, keep only goalies marked "Confirmed," write the cache. A complete, idempotent deploy script (`deploy/setup_nhl_lineups_refresh.sh`) creates its Cloud Run job and a twice-hourly scheduler (15 and 45 minutes past the hour, 9 AM to 7:45 PM Eastern, ahead of the projections runs). Code, tests, and deploy script were all committed on Nov 4, 2026.

## What happened

Nothing broke. The deploy script was simply never run. Verified Nov 16, 2026:

- No `nhl-lineups-refresh` job and no matching scheduler exist in the project.
- The cache file has never existed in the bucket, and the per-day archive the refresh also writes (`NHL/lineups/rotowire/`) is empty. The writer has never once run in production.
- The repo's own Nov 4 notes already describe the job as "undeployed."

So the confirmed-goalie feature has been absent for its entire life (12 days), not lost at some later point. The likely reason it stalled: the deploy script refuses to run unless an operator sets `CONFIRM_ROTOWIRE_CONSENT=1`, and its header says to get RotoWire's written consent to automated access on file first. The owner holds a verbal OK from RotoWire, and on Nov 11, 2026 he directed reliance on the verbal approval with no written consent draft. That decision was never connected back to this script, so the last step sat untaken.

## The writer still works today (proven, not assumed)

- Live check, Nov 16, 2026 (~4:36 PM CT): the module fetched and parsed today's RotoWire page and returned exactly the day's slate as the NHL's own schedule API reports it: 2 games, 4 goalies, 3 marked Confirmed (Jacob Fowler MTL, Joonas Korpisalo NYR, Karel Vejmelka UTA), 1 Expected correctly excluded.
- All 7 existing tests for the module pass.
- Full dry run against scratch bucket keys: the real writer produced the file in the expected shape, and the real reader functions read it back identically (confirmed goalies and lineups). Scratch objects deleted afterward. No production key was touched.

## What users have been missing

- NHL game prices built on the actual confirmed starter instead of a 75/25 guess blend, and the "goalie confirmed" flags on the games board (never set).
- Power-play unit and injury-status annotations on NHL prop board rows (always blank).
- The daily archive of pre-game lineups, which was meant to start building the history any future power-play pricing adjustment would be validated against. It is still empty.

## The decision for Luc

No code is broken or missing, so no PR was shipped; a code change would be theater. Restoring the feature is one command that already exists in the repo:

```
PROJECT_ID=concrete-crow-445205-m4 CONFIRM_ROTOWIRE_CONSENT=1 bash deploy/setup_nhl_lineups_refresh.sh
```

Cost: about $0.12/month (22 short runs a day plus one scheduler definition). The one judgment in it is the consent flag: setting it asserts RotoWire consent is on file. RotoWire's terms ask for written consent; the standing owner direction (Nov 11) is to rely on the verbal OK. That call is Luc's, and it is the whole decision. The alternative is retiring the feature: a small cleanup PR removing the two readers, so the board stops asking for a file nobody writes. Recommendation: restore it. The data feeds the NHL game model directly, the cost is a dime a month, and the scrape posture (one request per run, identifiable user agent, names-only cache) is the most defensible one in the fleet.

The 54 repeated reads per run (~$0.15/mo) are a separate hygiene item, already specced in OPS-15; they stop mattering either way once the writer exists or the readers are retired.
