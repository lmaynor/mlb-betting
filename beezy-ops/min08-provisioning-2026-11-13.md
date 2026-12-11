# MIN-08 provisioning — official NBA injury-report T-60 capture (2026-11-13)

Outcome: **live.** Cloud Run job `nba-official-capture` + Cloud Scheduler job
`nba-official-capture` created in project concrete-crow-445205-m4, us-central1, verified by
two real executions against the bank (details below). Scheduler is ENABLED. No other job or
scheduler was touched. GCP timestamps are UTC; CT = UTC−6, ET = UTC−5 (EST).

Code provisioned: PR #288, merged on main 682e5315 — library
`nba/data/official_report_capture.py`, entrypoint `scripts/capture_official_reports.py`.

## Pattern mirrored

Inspected the live BNK/DEC-08 jobs first (describe, not docs): `decisions-n6-capture`,
`decisions-n5-capture`, `first-scorer-nba`, `prop-clv-close-nba`, `nba-injury-bank`
(+ `deploy/setup_nba_injury_bank.sh`). The shared conventions, all applied here:

- Image: `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds` (never `mlb-betting:latest`).
  This tag was rebuilt from merged main 682e5315 in the final merge batch (Cloud Build
  604c1ec0, digest sha256:c5361353…), so it contains the MIN-08 library: the repo
  Dockerfile copies the whole `nba/` package. **Image used: mlb-betting-feeds at that
  digest, because it is the only image that carries the merged code and it is the image
  every other banker runs.**
- Service account: `mlb-betting-sa@concrete-crow-445205-m4.iam.gserviceaccount.com`.
- Secret: `MLB_GCS_BUCKET=mlb-gcs-bucket:latest` (mlb_core.storage reads MLB_GCS_BUCKET
  first, then GCS_BUCKET).
- Scheduler: HTTP POST to the job's `:run` URI, OAuth token from
  `scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com`, scope
  cloud-platform, attempt-deadline 320s, plus the per-job `roles/run.invoker` binding for
  scheduler-invoker (verified present on the new job).

## The one gap found, and how the job invokes the code

The merged Dockerfile copies only five named scripts into the image;
`scripts/capture_official_reports.py` is **not** among them (the same COPY-gap class as
DEC-08, fixed there by PR #289). The library module has no CLI of its own. So the job
cannot literally run `python scripts/capture_official_reports.py` until a one-line COPY
fix lands.

Provisioning therefore follows the project's own established glue pattern — the
`decisions-n5-capture` / `decisions-n6-capture` precedent, where the job invokes the
merged library through `python -c` with the code carried in a `CAPTURE_CODE` env var
(N5's job does exactly `python -c "import os;exec(os.environ['CAPTURE_CODE'])"`). The
MIN-08 job's args are the same two items, and its CAPTURE_CODE replicates the script's
`main()` faithfully and thinly over the merged library:

- resolves the ET day (today ET, or `CAPTURE_DATE` env when set — the script's `--date`);
- enforces the env half of the dual gate itself: if `MINUTES_RUN_ENABLED` != `1` it
  prints PLAN ONLY and exits 0 with zero fetches/writes (the `--execute` half is embodied
  by the job's fixed args, the same way `first-scorer-nba` carries `--execute` as a fixed
  arg alongside its enable env);
- otherwise calls `official_report_capture.capture_day(day, now=now, delay=0.1)` — all
  banking, ledger, and idempotency logic is the merged library's, none re-implemented —
  prints the summary, and exits 1 iff the result's `failed` list is non-empty (the
  script's exit semantics).

The glue was smoke-tested on the VM before any cloud execution (plan-only path:
`day: 2026-11-13 | due: 52`, gate held, exit 0). One create-time defect was caught and
fixed before first execution: gcloud splits `--args` values on commas, which shredded
the first version of the inline code; the CAPTURE_CODE form above is the fix, verified by
describe (args are exactly `-c` + the exec one-liner; CAPTURE_CODE intact).

**Durable fix (repo, one line, not done here — code changes are outside this lane):**
add `COPY scripts/capture_official_reports.py ./scripts/capture_official_reports.py` to
the Dockerfile (following the PR #289 pattern), rebuild the feeds image, then switch the
job's args to `scripts/capture_official_reports.py --execute` and drop CAPTURE_CODE.
Until then the glue is the invocation; behavior is identical because the script is a
thin shell over the same library call.

## Job and scheduler as created

- Job `nba-official-capture`: image above; SA above; command `python`, args
  `-c`, `import os;exec(os.environ['CAPTURE_CODE'])`; 1 CPU / 1Gi; task timeout 1800s;
  max retries 0 (the 15-minute cadence is the retry).
- Env: `MINUTES_RUN_ENABLED=1`, `GCS_BUCKET=concrete-crow-445205-m4-mlb-data`,
  `GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4`, `GCP_PROJECT=concrete-crow-445205-m4`,
  `GCP_REGION=us-central1`, secret `MLB_GCS_BUCKET`, `CAPTURE_CODE` (above). No
  `CAPTURE_DATE` set on the job itself (defaults to today ET).
- Scheduler `nba-official-capture`: `*/15 11-23 * * *`, time zone **America/New_York**
  (covers every grid stamp 11:00–23:45 ET), **ENABLED** (verified by describe).

## Verification (banked output, not exit codes alone)

Baseline before any execution (the build's Nov 13 live proof): ledger
`NBA/injuries/official/_capture/2026-11-13.json` held 48 versions / 5,316 rows,
runs=1; grid stamps 2300, 2315, 2330, 2345 not yet captured.

1. **Plain execution** `nba-official-capture-vgmc4` (the scheduler's exact invocation;
   today ET = 2026-11-14 at 00:44 EST, zero stamps due): completed successfully
   2026-11-14T05:44:13Z, and wrote the day's ledger
   `NBA/injuries/official/_capture/2026-11-14.json` — `{captured: {}, runs: 1,
   last_run_at_utc: 2026-11-14T05:44:09Z}`. A clean no-op that proves imports, gates,
   and the storage write path end to end.
2. **Dated execution** `nba-official-capture-tb8sh` (one-off `--update-env-vars
   CAPTURE_DATE=2026-11-13`; the job definition was not changed): "Execution completed
   successfully in 1m3.86s", succeededCount 1 (exit 0). Ledger for 2026-11-13 after the
   run: **52 versions / 5,804 rows, runs=2, last_run_at_utc 2026-11-14T05:45:51Z** —
   the four outstanding stamps (2300, 2315, 2330, 2345) banked with 488 additional
   rows; no grid stamps missing. Nov 13 is now captured 52/52 from the live job.

## Watcher coverage

- **Scheduler failure: covered.** `mlb/runners/monitor_ops.py` `_check_schedulers()`
  iterates EVERY enabled scheduler in the project (no allowlist) and alerts when the
  last run errored; the new ENABLED scheduler is inside that sweep, so a dead or
  PERMISSION_DENIED scheduler cannot fail silently.
- **Data freshness: NOT covered — follow-up, stated plainly.** No monitor_ops check
  reads the `_capture/<date>.json` ledgers or the official-report bank. By design the
  capture exits 0 when stamps are merely unpublished, so a failure mode where the job
  runs green but banks nothing new (e.g. the league changes its URL/filename pattern
  and every stamp reads as not-yet-published) would not alert anywhere. Closing this
  needs a small monitor_ops freshness check on the capture ledger (game-day aware),
  which was not built here per scope.
