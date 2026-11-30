# Novig paper executor: scheduled runs turned on, Nov 12, 2026

## Bottom line

Scheduled runs for `novig-paper-executor` are live. Three Cloud Scheduler triggers now fire the job 10 minutes after each NFL props sweep snapshot lands, on the same cadence as the sweep itself, America/Chicago time. The confirmation run fired through the scheduler completed cleanly: 32 plans considered, all 32 rejected by the shipped EV gate (REJ_EV_LOW), 0 orders, 0 fills, ledger banked. The step that ran out of memory on Nov 11 completed this time, so the 2 GiB memory fix is now confirmed live, not just set in config.

Paper money only throughout. No code changes. No gate defaults changed. No other job or scheduler was modified; `novig-shadow-nfl` and its triggers are untouched.

## The sweep cadence, as found

The executor feeds on snapshots banked by `ev-nfl-props-sweep`, which runs on three scheduler triggers (all America/Chicago, all ENABLED):

| Sweep trigger | Cron | When |
|---|---|---|
| ev-nfl-props-sweep-weekly | `0 */2 * * 1-6` | Every 2 hours on the hour, Mon–Sat |
| ev-nfl-props-sweep-sun-am | `*/30 6-11 * * 0` | Every 30 minutes, Sun 06:00–11:30 |
| ev-nfl-props-sweep-sun-rest | `0 0,2,4,12-20,22 * * 0` | Sun 00, 02, 04, 12, 14, 16, 18, 20, 22 |

On Nov 11 the 22:00 CT sweep's snapshot was banked at 22:02 CT, about 2 minutes after the trigger. The executor's driver also waits internally for a fresh snapshot (25-minute deadline, 30-second polls) and rejects stale ones, so a trigger 10 minutes after the sweep starts leaves roughly 8 minutes of buffer after the snapshot lands while keeping the snapshot young (the confirmation run accepted its snapshot at 13.4 minutes old).

## The schedule created

Three triggers, each an HTTP POST to the Cloud Run Admin API (`.../jobs/novig-paper-executor:run`) with an OAuth token from the same `scheduler-invoker@concrete-crow-445205-m4` service account the sweep and shadow triggers use. Each mirrors one sweep trigger with a 10-minute offset:

| New trigger | Cron (America/Chicago) | Fires |
|---|---|---|
| novig-paper-executor-sweep-weekly | `10 */2 * * 1-6` | 10 min after each Mon–Sat sweep |
| novig-paper-executor-sweep-sun-am | `10,40 6-11 * * 0` | 10 min after each Sun-morning sweep (every 30 min) |
| novig-paper-executor-sweep-sun-rest | `10 0,2,4,12-20,22 * * 0` | 10 min after each remaining Sunday sweep |

All three are ENABLED. Next fires at creation time: weekly today 14:10 CT (after the 12:10 CT first attempt, below), sun-rest Sun 00:10 CT, sun-am Sun 06:10 CT.

## One configuration fix was needed

The first natural trigger (today, 12:10 CT) attempted and failed with PERMISSION_DENIED, and created no execution. Cause: `novig-paper-executor` had no IAM policy bindings at all, while every scheduler-triggered job carries a job-level binding for the invoker account. The fix applied was the identical binding the shadow job carries, nothing broader:

- `novig-paper-executor`: `scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com` granted `roles/run.invoker` (job-level, this job only).

After the fix, the weekly trigger was force-run once from the scheduler, which is the run reported below. That force-run is the one re-run after a configuration fix; no further re-runs were made.

## Confirmation run: novig-paper-executor-78ls7

Fired 12:13:44 CT on Thu Nov 12, 2026 by force-running `novig-paper-executor-sweep-weekly`, so the exact production path (scheduler → invoker service account → job) is what was tested. Execution record: 1 task, completed successfully, elapsed 6 minutes, container exit 0, driver logged exit_code 0.

From the execution's own step log:

- Restore: prior ledger restored from GCS (the Nov 11 chunk).
- Venue: paper session OK, trading key live, paper risk gate not killed. Exec gate: disabled in shipped config, unchanged.
- Snapshot: the 12:00 CT sweep snapshot accepted at age 13.4 minutes, 1 game in window (Thursday night). No waiting was needed.
- Legs loaded: 4,346 production, 4,333 paper.
- Pass: 32 plans considered, 0 executed. Rejection histogram: REJ_EV_LOW 32. The shipped EV gate rejected everything, same as Nov 11 (13 of 13 then), so 0 orders were sent and 0 fills occurred.
- Banked: 32 decisions, 0 orders, 0 fills, chunk `Novig/shadow_ledger/2026-11-12/20261112T181530Z-1_e94bc512.jsonl.gz`.
- Gate status: the NOVIG_CLV_GATE report printed at 12:19 CT, about 4 minutes after banking. This is the step that was killed by the 1 GiB memory limit on Nov 11. At 2 GiB it completed, and the execution closed cleanly. **The 2 GiB fix is confirmed.**

A 0-order run is the expected success shape here: the gate, not the plumbing, is what says no.

## Behavior worth knowing

- On triggers where no game is in the driver's window or no fresh snapshot appears, the driver polls for up to 25 minutes and then exits with code 3 (fail-closed by design). Those attempts will show as failed executions in the console. That is the shipped behavior working as written, not breakage, and it is most of what the off-hours triggers will produce.
- The paper account's order path is still unexercised end to end: across both runs (Nov 11 and today), no plan has ever cleared the EV gate, so no paper order has been placed and the fill-reconciliation path has never run against a real order.
- Scope is unchanged: NFL player props only, paper host only, production refused in code.
