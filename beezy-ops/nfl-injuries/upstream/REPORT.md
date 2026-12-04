# Upstream NFL injury-feed poller — build report (Dec 2, 2026)

## Verdict up front

**The 2025+ modification stamps cannot be restored. The chain breaks at
the source.** The only system that ever carried the per-record
`ModifiedDt` stamp — the NFL's data-exchange web service — has been
retired: it returns HTTP 404 for every season probed, including 2024,
which it served while nflverse's old pipeline was live. nflverse's
replacement source (the NFL Shield API at api.nfl.com) does not expose an
equivalent per-record modification stamp in its injury records, and is
auth-gated besides. No backfill for the 2025 file (6,068 rows) or the
2026 file is possible from any reachable upstream.

What was built instead is the forward fix: a self-capture poller that
snapshots the published injury file and timestamps every change
ourselves, so within-week injury-report changes are timestamped from
Dec 2, 2026 onward. Details and evidence below.

## Step 1 — Where the injuries table actually comes from

Two pipeline generations, both identified from nflverse's own source
(`nflverse/nflverse-rosters`, `exec/update-injuries.R`, current and
pre-rewrite versions):

**Through 2024 (the timestamped era).** The old `update-injuries.R`
scraped the NFL data exchange directly:

- Host/path: `https://www.nfl.info/nfldataexchange/dataexchange.asmx/getInjuryData?lseason={year}&lweek={week}&lseasontype={PRE|REG|POST}`
- Auth: HTTP Basic with the "media" account published in nflverse's
  public source.
- Response: XML, parsed row-per-player-week. The row field `ModifiedDt`
  is epoch seconds, converted in the pipeline with
  `lubridate::as_datetime(ModifiedDt, format='%s')` and published as
  `date_modified`.
- Grain: exactly one stamp per player-week row, at second resolution
  (e.g. our banked 2024 file: `2024-09-06T19:05:30Z`). It is the last
  time that player-week record was modified in the league's system.

**2025 onward (the stamp disappears).** The current
`update-injuries.R` is a thin wrapper over `nflapi::nflapi_injuries()`.
The `nflapi` package is **private**: the rosters repo's own workflow
file describes it as "private nflapi" accessed with a read-only token
for nflverse's automation, and the repo is not publicly readable. Its
roster function lives in `rosters_shield.R` — i.e. it wraps the NFL
Shield API at `api.nfl.com`. Our banked files carry the fingerprint of
the switch: the 2025 file has the new schema (an added `season_type`
column) and no `date_modified`; every file through 2024 has the old
schema with `date_modified` at 100% fill (spot-verified this run: 2015
5,232/5,232; 2020 5,661/5,661; 2024 6,215/6,215; 2025 has no column at
all, 6,068 rows).

## Step 2 — Probing the upstreams for 2025+ stamps

**The data exchange (the original upstream): dead.** Probes run Dec 2,
2026 with the declared Beezy user agent, saved in `probes/`:

| Probe | Result |
|---|---|
| `getInjuryData?lseason=2025&lweek=1&lseasontype=REG` | HTTP 404, ASP.NET "The resource cannot be found" |
| `getInjuryData?lseason=2024&lweek=1&lseasontype=REG` | HTTP 404, identical error page |
| `getInjuryData?lseason=2026&lweek=1&lseasontype=REG` | HTTP 404, identical error page |

The 2024 control matters: this is not a 2025 data gap, the service
itself (`/nfldataexchange/dataexchange.asmx`) has been removed from
www.nfl.info. This is almost certainly why nflverse rewrote the
pipeline.

**The successor (Shield API): auth-gated, and no stamp in the record.**
The modern endpoint, derived from sportsdataverse's public client docs
(a maintained third-party client catalogued from a full crawl of the
API surface), is `GET https://api.nfl.com/football/v2/injuries?season=
&seasonType=&week=`. Probed directly for 2025 week 1 (evidence in
`probes/probe_api_nfl_2025_*`): **HTTP 401 Unauthorized**. There is no
public self-service token route (an independent route test on
2026-11-02, sportsapis.dev, found the same 401 wall on every api.nfl.com
path). And even with access, the injury record schema that crawl
documents contains **no modification or creation timestamp at any
level**: season/week, team and person identifiers, an `injuries` array,
`injury_status`, and practice entries whose finest time field is the
practice *date* (a calendar day, not a modification stamp). The Shield
API simply does not carry a ModifiedDt equivalent for injuries.

## Step 3 — Backfill: not possible (condition failed)

Because no reachable upstream carries 2025+ stamps, no enriched files
were written and the banked originals are untouched. For the record:
the banked 2025 file (6,068 rows) was re-verified byte-identical to the
live nflverse release on Dec 2, 2026, so our copy is current; what is
missing from it is only the stamp column, and nothing upstream can
supply it retroactively.

## Step 4 — Where the chain breaks, and the remaining options

The chain breaks at the first link: the NFL data exchange was the sole
carrier of `ModifiedDt`; it is gone; the successor API dropped the
field. Remaining options, in order of practicality:

1. **Self-capture from now on (built, see below).** Poll the published
   file on a schedule and timestamp changes ourselves. Fixes the future
   only, at day-level grain (bounded by the publisher's daily rebuild).
2. **Finer self-capture.** Teams publish reports Wed–Fri and nfl.com
   pages move intraday; a dedicated scraper of those could beat daily
   grain, but it is a new, fragile build and still only fixes the
   future.
3. **Shield API access** (commercial/partner route, or asking nflverse)
   would buy fresher records but **not** timestamps — the field does
   not exist there — so it does not solve this problem at any price.
4. **For backtests:** treat 2015–2024 as the timestamped era (honest
   as-of joins work) and 2025+ as untimestamped season-file state. Any
   2025+ "as-of" claim finer than the capture log we are now building
   would be fabricated precision.

## What was built: the self-capture poller

`~/workspace/beezy/nfl-injuries/upstream/`

- `poll_injuries.py` — stdlib-only poller. Downloads the season file
  from the nflverse-data release, hashes it against the last snapshot,
  and on any change appends per-row diffs (NEW / CHANGED with
  field-level old→new values / REMOVED) to `change_log.csv`, stamped
  with our capture time. Rows are keyed on
  (season, season_type, game_type, team, week, gsis_id). The differ was
  unit-tested on synthetic rows: CHANGED, NEW, and REMOVED all fire
  correctly.
- `snapshots/` — banked captures. Seeded Dec 2, 2026:
  - 2025 baseline = our existing capture of 2026-12-02T04:53:47Z
    (6,068 rows; a live re-poll hours later was byte-identical).
  - 2026 baseline = first capture 2026-12-02T15:21:10Z (3,857 rows) —
    the in-progress season is under capture from today.
- `change_log.csv` — the banked change log (baseline entries recorded;
  diffs accrue from the next change onward).
- `RUN-NOTE.md` — run instructions and cadence: **daily ~08:00 UTC in
  season** (one hour after nflverse's 07:00 UTC rebuild), monthly in
  the offseason. No cron or fleet process was registered, per the
  build instructions; it is ready to schedule.
- `probes/` — raw probe evidence (the three data-exchange 404 pages and
  the api.nfl.com 401 headers/body).

## Honest characterization of the stamps we now produce

2015–2024 `date_modified` is the league's own per-record modification
time at second resolution. Our 2026+ change-log stamps are
**detection times**: a change stamped T occurred between the previous
capture and T. At the recommended daily cadence that is day-level
resolution — good enough to order within-week report changes (Wed vs
Thu vs Fri reports), not good enough to reconstruct intraday timing.
