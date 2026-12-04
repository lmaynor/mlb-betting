# RUN-NOTE — NFL injury self-capture poller

## What this is

`poll_injuries.py` snapshots nflverse's published `injuries_<season>.csv`
release file and diffs each capture against the previous one. Every
changed, new, or removed player-week row is appended to `change_log.csv`
with the UTC time of our capture.

These timestamps are **our first-seen / change-detected stamps, not the
league's ModifiedDt**. The league stamp cannot be restored for 2025+ (see
REPORT.md). The resolution of this log is bounded by (a) how often the
poller runs and (b) how often nflverse rebuilds the file (daily, ~07:00
UTC, Sep–Feb). A change logged at time T happened somewhere between the
previous capture and T.

## How to run

```sh
cd ~/workspace/beezy/nfl-injuries/upstream
python3 poll_injuries.py                  # current season (auto by date)
python3 poll_injuries.py --season 2026    # explicit season(s)
```

Stdlib only, no credentials. Downloads go to `snapshots/` as
`injuries_<season>__<UTCSTAMP>.csv`; the log is `change_log.csv`.
A run whose download is byte-identical to the last snapshot logs nothing
and prints "no change". No cron or fleet process is registered; this is
ready to schedule when wanted.

## Recommended cadence

- **In season (Sep–Feb): once daily at ~08:00 UTC**, one hour after
  nflverse's own 07:00 UTC rebuild. More frequent runs add nothing while
  the source file only changes once a day.
- A second run ~21:00 UTC Wed–Fri (the days team reports move) only helps
  if nflverse re-runs its workflow manually that day; treat as optional.
- **Offseason (Mar–Aug): monthly** is plenty; the files are static except
  for rare retroactive corrections, which the differ will still catch.
- Each January/February, add the postseason weeks by simply continuing to
  poll the same season file (it accumulates POST rows).

## Seeded state (Dec 2, 2026)

- 2025: baseline registered from our existing banked capture of
  2026-12-02T04:53:47Z (6,068 rows). A live re-poll the same day was
  byte-identical, so the 2025 file is confirmed static and fully banked.
- 2026: first baseline captured 2026-12-02T15:21:10Z (3,857 rows, through
  the then-current week). All future within-week changes to the 2026 file
  will land in `change_log.csv` from this point on.
