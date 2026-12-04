# BNK-11 — Forward daily Action Network banking: provisioning memo

**Status at 2026-11-16 ~10:20 CT: PROVISIONED AND VERIFIED.** Luc's
decision (Nov 16, 08:50 CT: "We should bank every day on action network")
is live. All 14 leagues bank daily into
`gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_{league}/`
through one Cloud Run job + one Cloud Scheduler per league, on the same
banker, market manifests, pacing, and checkpoint mechanics the BNK-11
backfill proved. Verification was by **new banked rows** (490 partitions /
47,999 rows on the NCAAF verification run), not by job existence.

## What was provisioned

Jobs `an-daily-{league}` and schedulers `an-daily-{league}` in project
`concrete-crow-445205-m4`, region `us-central1`, all schedulers **ENABLED**,
all in time zone America/Chicago, staggered 4 minutes apart from 06:00 CT
(07:00 ET — by then the prior ET day's boards are final):

| League | Scheduler cron (CT) | League | Scheduler cron (CT) |
|---|---|---|---|
| nba | 0 6 * * * | wnba | 24 6 * * * |
| nhl | 4 6 * * * | epl | 28 6 * * * |
| nfl | 8 6 * * * | mls | 32 6 * * * |
| ncaab | 12 6 * * * | laliga | 36 6 * * * |
| ncaaf | 16 6 * * * | bundesliga | 40 6 * * * |
| mlb | 20 6 * * * | seriea | 44 6 * * * |
| | | ligue1 | 48 6 * * * |
| | | ncaaw | 52 6 * * * |

First scheduled fires: **Tue Nov 17, 2026, 06:00–06:52 CT**
(an-daily-nba's `scheduleTime` at creation: 2026-11-17T12:00:00Z).

Job shape (identical to the backfill jobs): image
`gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:bnk11-an-daily-20261116`
(digest sha256:4762ab2d4cbffc10f8964904b8c131adafac068e93915af3c1674431e04abdb8;
Cloud Build 3c962bdc-4b23-48e2-b68f-d61adc291afb, SUCCESS), service account
`mlb-betting-sa`, 1 Gi / 1 CPU, task timeout 3600 s, max retries 0, env
`ACTION_NETWORK_BANK_ENABLED=1, AN_SHARD=daily, AN_LOOKBACK_DAYS=7,
AN_TIME_BUDGET_S=3300, AN_SITE=gcp` plus the standard bucket/project vars.
Scheduler shape (house pattern, copied from autopilot-shadow-daily): POST
to `https://run.googleapis.com/v2/projects/concrete-crow-445205-m4/locations/us-central1/jobs/an-daily-{league}:run`
with an OAuth token for `scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com`,
**plus a per-job `roles/run.invoker` grant to that SA on each job** (see
the incident below — the grant is per-job in this project, not
project-wide).

## How the daily run works

- **Window (lookback): 7 ET dates ending yesterday**, resolved at run
  time by the new `--lookback-days` mode in
  `scripts/bank_action_network.py` (`resolve_window`: end = yesterday in
  America/New_York, start = end − 6 days). Explicit `--start/--end`
  still win, for catch-up and verification runs.
- Each run loads the league's verified-markets manifest from the bucket
  (written during the backfill), so the market set is exactly the proved
  matrix: NBA 56 props + milestones + game lines, NHL 19 + GL, NFL 87 +
  GL, NCAAB 41 + GL, NCAAF 70 (manifest-narrowed from the NFL keyspace),
  MLB 45, WNBA 55, soccer ×6 and NCAAW game lines only; books
  15/30/68/69/75/123/79, one customPickType per call, declared UA,
  ~1 req/s/stream adaptive pacing, raw-first banking — all unchanged
  from the backfill.
- **Self-healing:** banked partitions (raw object present) are skipped,
  so a run banks the new date plus any date in the 7-day window a
  previous run missed or failed. A date only ages out of the window
  after 7 days; beyond that, a one-off catch-up run with explicit
  AN_START/AN_END on the same job (or a backfill-style job) closes it.
- **Checkpoints:** `Odds/actionnetwork_{league}/checkpoints/daily.json`
  per league (shard name `daily`), saved after every date, accumulating
  per-date records — separate from all backfill shard checkpoints. The
  backfill chainer and its 36 jobs were not touched.
- **Offseason / empty dates:** the gamelines probe returns no games →
  the date is recorded empty, prop calls are skipped, cost is 1 call.
  Expected and silent (2026-11-03 precedent). NCAAF/NFL/MLB/WNBA will
  record mostly empty dates out of season; that is the design, not an
  error.

## Verification evidence

1. **New-rows run (an-daily-ncaaf, direct execute, provisioned config).**
   Baseline before the run: **0 objects** under
   `Odds/actionnetwork_ncaaf/` for every date 2026-11-09..2026-11-15
   (the backfill's ncaaf-26a shard has only reached 2026-09-09).
   Execution `an-daily-ncaaf-d74gf` completed successfully (~12 min).
   After: checkpoint `daily.json` reads **status complete, 490 calls,
   490 new partitions, 47,999 new rows** across the 7 dates
   (~70 partitions and ~6.85k rows per date; 45 parquet files listed for
   2026-11-14 alone, raw present for all 70 markets). The backfill shard
   will skip these partitions when it arrives (raw-existence
   idempotency) — normal operation, no conflict.
2. **Scheduler-path run (an-daily-nba, fired via `gcloud scheduler jobs
   run`).** Execution `an-daily-nba-2r5pd`, created **by
   scheduler-invoker**, completed 1/1. Its checkpoint resolved the
   window to exactly 2026-11-09..2026-11-15 and recorded all 7 dates
   with 0 calls / 0 new partitions — correct steady state: the backfill
   already banked those dates, and the run read the game counts back
   from the banked gamelines raws (8/6/10/4/9/5/9 games). This proves
   the scheduler → job invocation path and the lookback resolution in
   the deployed image.
3. **Incident caught by verification:** the first scheduler attempt
   (before the fix) recorded scheduler status code 7
   (PERMISSION_DENIED) and created no execution — the scheduler-invoker
   grant is per-job in this project (autopilot-shadow's policy is the
   pattern). The setup script now grants `roles/run.invoker` per job;
   the grant was applied to all 14 jobs and the re-fire above is the
   proof. Code fix committed (dcc4f29).

## Daily size estimate (from backfill yields)

Basis: NBA proving-window read-back per-date records (BNK-11 memo) and
backfill checkpoint totals elsewhere; partitions = raw objects banked per
date (parquet follows for markets with rows). "Game date" = a date with
games; empty dates cost 1 probe call and bank nothing.

| League | Partitions / game date | Rows / game date | Notes |
|---|---|---|---|
| NBA | 57 | ~52–74k (Nov 9–15 slates) | full matrix every date in season |
| NHL | ~20 | ~10.3k | 3.75M rows / ~365 dates banked |
| NFL | ~88 | ~33k | game dates only (Thu/Sun/Mon mostly) |
| NCAAB | ~42 | ~3.6k avg | big Saturday slates well above the average |
| NCAAF | 70 | ~6.85k | measured on the verification run (see caveat) |
| MLB | ~46 | ~15–20k (in-season estimate) | backfill shards still running; roughest figure here |
| WNBA | ~56 | ~3.2k | |
| Soccer ×6 | 1 each | ~194 each | game lines only |
| NCAAW | 1 | ~143 | game lines only |

Peak overlap (Nov–Mar: NBA + NHL + NCAAB + NFL/NCAAF tails) is roughly
**200–270 partitions and ~75–110k rows per day** across all leagues, a
few MB of parquet — small next to the 15.5M-row backfill. Fetch load is
~1–2 paced minutes per league for the one new date (the other six window
dates are skips); a full 7-date heal for one league is the NCAAF
verification run's ~12 min worst case.

## Failure and observability

- **Where a failure shows:** the league's Cloud Run executions list
  (failed execution), its scheduler's `lastAttemptTime`/`status` in the
  console, and `checkpoints/daily.json` — status `partial` /
  `stopped: …`, with per-date, per-market records (`failed`,
  `hard_stop_403`, per-book row counts) and the pacer's adjustment log.
- **Healing:** the next day's run re-covers the whole 7-day window;
  nothing needs a human for any failure shorter than a week. Beyond 7
  days, run one catch-up execution with AN_START/AN_END set explicitly.
- **No paging/alerting is wired** — consistent with the rest of the
  banking fleet (odds-bank etc. have none either). The checkpoint +
  executions list are the observability surface; the morning coverage
  snapshot reads the same checkpoints.
- Hard stops are unchanged from the backfill: a 403 wall (3 consecutive)
  or a 10-failure streak stops that league's run for the day; the
  pacer steps down on throttle signals and recovers, logging every
  adjustment into the checkpoint.

## Caveats on the record

- **2026-11-16 itself:** backfill shards whose ranges end 20261116
  banked that date intraday (e.g., the NBA proving shard's early-morning
  snapshot). Raw-existence idempotency means the daily runs will fill
  only what's missing for Nov 16, not refresh it — a one-date snapshot
  caveat inherited from the backfill, accepted rather than changing
  idempotency semantics in this lane.
- **NCAAF board shape:** AN serves what looks like the week's slate
  board for each date in the week (~70 games, near-identical rows on
  Mon–Sun dates). The backfill banked the same shape; the daily numbers
  above reflect it as served.
- **Checkpoint `totals` anomaly (inherited, cosmetic):** under
  concurrent shards a checkpoint's totals block can mis-aggregate;
  per-date records and bucket listings are authoritative (the
  verification counts above come from the daily shard's own records +
  listings, single-writer, so they are exact).
- **Checkpoint growth:** each league's `daily.json` accumulates one
  record per date (~12 KB/date for NBA) and is rewritten per run —
  a few MB per year per league. No pruning is implemented; revisit only
  if it ever becomes load latency.
- The daily checkpoint for a league records a date as done when its
  markets are banked or the date is empty; a date whose gamelines call
  *failed* is not marked empty, so it retries inside the window.

## Code and PR state

- Branch **`feat/bnk-11-an-daily-banking`**, stacked on
  `feat/bnk-11-action-network-backfill` (PR #316) — the harvester code
  is not in main yet, so the daily delta branches off the #316 branch;
  the PR targets that branch and retargets to main when #316 merges.
- Local commits: 746b23f (banker lookback mode + setup script + tests),
  dcc4f29 (per-job invoker grant fix). Pushed via the connector as
  snapshot commit 6f2fccc8 (3 paths: `scripts/bank_action_network.py`,
  `tests/test_action_network.py`, `deploy/setup_action_network_daily.sh`);
  sync entry appended to
  `~/workspace/mlb-betting-bnk11.muse-github-snapshot-sync.json`.
- **PR #319 OPEN, unmerged** (https://github.com/lmaynor/mlb-betting/pull/319)
  for Luc's review. Provisioning is already live and does not wait on
  the merge; the PR is the code record.
- Tests: `tests/test_action_network.py` 20/20 pass (2 new window tests).
- The feeds image was rebuilt from this branch's worktree with the new
  tag only; no `:latest` tag moved, no other job's image changed.
