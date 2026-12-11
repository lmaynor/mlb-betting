# nba-pbp-capture (BNK-25 / OPS-41)

Nightly banking of ESPN NBA play-by-play for the 2026-27 season, moved off
the dev VM's local cron into a Cloud Run Job.

## What runs

- Cloud Run Job `nba-pbp-capture` (us-central1, project
  concrete-crow-445205-m4), image `gcr.io/concrete-crow-445205-m4/nba-pbp-capture`
  built from this folder's Dockerfile.
- Cloud Scheduler job `nba-pbp-capture`: daily 04:30 America/Chicago,
  firing the Run job through the `scheduler-invoker` service account (same
  wiring as `deploy/setup_nba_injury_bank.sh`).
- Entrypoint `python capture_nightly.py` with no args banks yesterday's
  Eastern-date completed regular-season games. An explicit date argument
  (`--args=capture_nightly.py,YYYYMMDD` on execute) re-runs a specific night.

## Where the data lands

`gs://concrete-crow-445205-m4-mlb-data/NBA/pbp/espn/2026-27/`

- `raw/<YYYYMMDD>/<event_id>.json` one untouched ESPN summary payload per game
- `games.jsonl`, `plays.jsonl` normalized views, rebuilt from raw every run
- `capture_log.jsonl` one line per run; `coverage.json` after a backfill

The prefix follows the bucket layout of the other banks (league-first:
`NBA/injuries/espn`, `NBA/raw`, `NBA/shots`) rather than a root-level folder
named after the bank, so NBA data stays under `NBA/`. The bucket name reaches
the job through the `mlb-gcs-bucket` secret as `MLB_GCS_BUCKET`, exactly as
the other banker jobs receive it.

## Behavior carried over from the VM bank

- ESPN UA discipline: plain named UA, no email, no "@" (ESPN 403s otherwise).
- Idempotent: a game counts as banked only when its raw payload exists in the
  store, parses, and carries a plays list; banked games are skipped.
- Exit code 1 when an expected game fails to bank, so a short night is a
  failed execution, not a silent green. Games still in progress at run time
  do not fail the run; the next run picks them up.
- Local mode still works for backfills: leave `PBP_STORE` unset and the same
  three modules read and write the folder on disk, as the original
  `~/workspace/beezy/nba-pbp-2026-27/` bank did. `backfill.py` in GCS mode is
  the one-time seed for a date range.

## Deploy

```bash
PROJECT_ID=concrete-crow-445205-m4 ./deploy_nba_pbp_capture.sh
```

One command: builds the image with Cloud Build, then create-or-updates the
job and the scheduler. `SKIP_BUILD=1` reuses the published image.
