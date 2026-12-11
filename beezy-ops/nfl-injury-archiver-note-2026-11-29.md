# NFL Timestamped Injury Archiver — Step 1 Note (Nov 29, 2026)

Step 1 of the fundamental engine restart (Neon RUL-20261129-nfl-fundamental-engine-review). Problem: nflverse dropped its injury modification timestamps for 2025–2026, so as-of injury coverage for the current era is 0% and every forward test risks lookahead. From today we capture injuries ourselves, with immutable UTC capture stamps, raw payload first.

## What was built

Workspace: `~/workspace/beezy/nfl-injury-archiver/` (Python, `~/.build1-venv`)

- `capture.py` — pulls ESPN sources, saves each pull RAW as received plus a JSON sidecar (`source`, `url`, `captured_at_utc`, `week`, `slate`, `event_id`/`team_id` where applicable, `http_status`, `bytes`, `sha256`, and ESPN's own payload `timestamp` when present). Local mirror at `mirror/NFL/injuries_forward/<utc-date>/`; every file is banked to `gs://concrete-crow-445205-m4-mlb-data/NFL/injuries_forward/<utc-date>/` via `gcloud storage cp`. Run log per run in `mirror/logs/`. Exit 0 if at least one capture succeeded, 2 if all failed.
- `parse.py` — turns any raw capture into structured rows (player, player_id, team, status, designation, position, injury_type, source_date, captured_at_utc, kind, week, slate, event_id) as CSV + JSONL under `parsed/<date>/`. `captured_at_utc` always comes from the sidecar, never from the payload's own clock.
- UA rule honored: all endpoints are ESPN, so the User-Agent carries no email address (`Beezy Research (beezy.fyi)`). The ESPN fallback is built in: if the league endpoint fails, the script falls back to per-team injury endpoints and logs the failure (not exercised today; the league endpoint never failed).

Capture kinds: `league` (league-wide injury report), `gameday` (scoreboard + per-game summaries), `roster` (ESPN core-API game-day rosters), `all`.

## The inactives finding (the part that took testing)

Four candidate inactive sources were tested against today's early slate, whose official lists posted at 16:30 UTC:

1. **ESPN game-summary `injuries` sections: NOT an inactives source.** They are a static headline list (exactly 5 players per team). The 16:32 UTC capture is row-identical to the 16:21 UTC capture for all six early games; Questionable players stay "Questionable." Banked anyway as evidence, but nothing downstream should read inactives from summaries.
2. **ESPN league injury report: unchanged by inactives.** The 16:34 UTC pull is content-identical to 16:21 UTC (800 rows, 0 status changes). It is the report layer, not the inactive list.
3. **Sleeper public player pool: rejected.** Its `status` field is season roster status (3,650 "Inactive" incl. practice-squad and IR players), not the game-day designation.
4. **nfl.com/inactives landing page: rejected.** Reachable (HTTP 200) but carries no embedded lists; the data sits behind client-side services.
5. **ESPN core-API game-day roster (`events/{id}/competitions/{id}/competitors/{team}/roster`): WORKS.** At 16:35 UTC (T-85m for the noon slate) each team's roster carries `didNotPlay=true` on the unavailable players. Validated by joining on the ESPN athlete id against the paired league report: the didNotPlay set contains the Out players, the Questionable players who were ruled out (Tee Higgins, Taliese Fuaga, Asim Richards), emergency/third QBs and other report-"Active" scratches, and a few players not on the injury report at all (true healthy scratches: e.g. CIN Foster, Stewart, Lew). That composition is the official inactive list as ESPN models it.

Two honest caveats on the roster signal:

- The roster pool is 54–60 entries (53-man roster plus elevations), so didNotPlay counts run 9–12 per team vs ~7 official inactives. Treat didNotPlay as "did not dress" (a superset of the announced inactives), which is the model-relevant fact; the Questionable→inactive resolutions, the signal that moves lines, are exact.
- Rosters for games more than ~24h out return HTTP 404 (today: both MNF teams). The cadence below only pulls rosters on game day, so this is expected behavior, logged as a failure line in the run log.
- Late-slate and SNF rosters captured at 16:35 UTC show partial didNotPlay (already-ruled-out players only). Their healthy scratches land at their own T-90, which is what the recurring game-day captures are for.

Join key for downstream work: the ESPN athlete id is the same id space in both APIs (site API carries it only inside `athlete.links[].href` as `/player/_/id/<id>/`; core API exposes it as `playerId`). parse.py extracts it from the href.

## Seed captures — today, Week 12 (all banked, 48 raw + 48 sidecars in GCS)

| Capture (UTC) | Kind | Contents | Structured rows |
|---|---|---|---|
| 16:21:39–16:21:56 | all | scoreboard (Week 12, 16 events); league report; 11 game summaries | league 800; summaries 110 |
| 16:32:04–16:32:13 | gameday | scoreboard + 11 summaries, post-inactives (identical content; see finding 1) | summaries 110 |
| 16:34:09–16:34:14 | league | league report re-pull for the inactives diff (identical; see finding 2) | 800 |
| 16:35:33–16:35:49 | roster | core rosters, 20 of 22 teams (MNF 404 ×2, expected) | 1,147 |

Parsed total for 2026-11-29: **2,967 structured rows**. League report composition at capture: 800 entries, 32 teams (Active 588, Out 113, Questionable 54, Injured Reserve 42, Doubtful 3). Early-slate didNotPlay counts at T-85m: CIN 11, NO 12, IND 9, NYG 11, MIA 9, NYJ 9, MIN 9, ATL 11, JAX 8, TEN 10, HOU 11, BAL 9.

Failures today: only the two expected MNF roster 404s. No source was unreachable; no fallback was needed; nothing was scraped against a stated block.

Coverage note: my seed covers the morning report and the **early slate's** inactive lists. Today's late slate (inactives ~18:35–18:55 UTC) and SNF (~23:50 UTC) will only be captured if the recurring job below is created today; the 13:40 CT and 17:55 CT roster lines are written for exactly that.

## Proposed recurring schedule (cron-ready; parent creates the cron)

All times America/Chicago. Command prefix for every line:
`cd ~/workspace/beezy/nfl-injury-archiver && ~/.build1-venv/bin/python`

```cron
# Wed/Thu/Fri evening practice reports
0 19 * * 3,4,5   capture.py --kind league
# Friday official game-designation report (posts Friday afternoon)
30 16 * * 5      capture.py --kind league
# Sunday morning: full baseline (report + summaries + roster pools)
0 9 * * 0        capture.py --kind all
# Sunday inactives, T-85m per slate (early / late / night) + paired report at the early slate
35 10 * * 0      capture.py --kind roster
35 10 * * 0      capture.py --kind league
0 14 * * 0       capture.py --kind roster
55 17 * * 0      capture.py --kind roster
# Thursday night game (fires weekly; harmless 404-quiet weeks with no TNF on the scoreboard pull)
50 17 * * 4      capture.py --kind roster
# Monday night game inactives + Tuesday wrap (post-week report state)
50 17 * * 1      capture.py --kind roster
0 9 * * 2        capture.py --kind league
# Parse the day's captures (capture days only)
30 23 * * 0,1,2,3,4,5  parse.py
```

Notes for whoever creates the cron: roster runs enumerate games from that moment's scoreboard response, so a roster line on a day with no games saves only the scoreboard and exits 0. Each run is independent and idempotent (timestamped filenames, nothing overwritten).

## Week 13 verification (how the parent checks the log is real)

1. After the Wed Dec 2, 19:00 CT run, confirm a new `league_injuries_week13_*.json` + sidecar exist in GCS under `NFL/injuries_forward/2026-12-03/` (UTC date folder) and parse.py emits ~800 rows for it.
2. After the Sun Dec 6, 10:35 CT roster run, pick one early game, parse its two roster captures, and confirm the Questionable players from the paired 10:35 league capture resolve into didNotPlay (or dressed) with no third state.
3. The as-of rule for all downstream modeling: a row may only be used for a prediction stamped at time T if its `captured_at_utc` ≤ T. That is the property nflverse no longer gives us and this archive now does.
