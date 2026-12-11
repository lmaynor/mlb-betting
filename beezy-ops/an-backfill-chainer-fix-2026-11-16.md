# BNK-11 chainer fix + backfill relaunch — Nov 16, 2026

Authorized by Luc Nov 16, 09:53 CT. Fix applied and chainer relaunched
16:09:39Z. All times UTC unless noted.

## The defect, as found

Three layers, in causal order:

1. **Completion detection was broken (the stall).** `execution_active()` in
   `gcp_chainer.sh` listed the newest execution with
   `--format='value(name,completionTimestamp)'`. That field is never
   populated in the executions-list value projection: verified live, a
   completed execution returns `name<TAB><empty>` (`cat -A`:
   `an-backfill-b1-jqkrm^I$`). The completion time lives at
   `status.completionTime` in the resource (b1's jqkrm:
   `status.completionTime = 2026-11-16T08:51:21.772886Z`, condition
   "Execution completed successfully in 56m3.55s"). Note: even projecting
   top-level `completionTime` returns empty; the working projection is
   `status.completionTime`. Compounding it, the parser split the output on
   SPACE while gcloud value output is TAB-separated, so the "timestamp"
   always equaled the "name" and the function returned *active* for every
   job that had any execution at all. Net effect: once the initially fired
   executions finished, the chainer never fired another one. Checkpoint
   `updated_at` values froze at NBA 08:51–08:58Z, NHL 08:58Z, NCAAB
   08:59Z, MLB 09:44–09:48Z, WNBA 09:49–09:51Z — matching the morning
   verification's "no backfill progress since ~09:45Z". The morning
   package's hypothesis (key on completionTime) was directionally right;
   the precise field path is `status.completionTime`.

2. **Sweep-4 spurious fires (noise on top of the stall).** At ~09:55Z,
   during a window of egress-proxy distress (sweep 4 took 44 minutes vs
   ~12 typical), the list call returned empty for 7 jobs (b1, b2, b3, c1,
   c2, c3, nhl-b2). The old code read empty as "no executions" and tried to
   fire; all 7 FIRE FAILED, and the gcloud error was discarded
   (`>/dev/null 2>&1`), so the reason is unrecoverable from the log
   (`gcp_chainer.log` lines 163–179).

3. **The chainer process died.** The log ends after "sweep 6 done" at
   10:51:34Z with no error and no ALL COMPLETE; the process was absent at
   diagnosis. The cause is not recoverable from the log. The VM also
   rebooted at 14:56Z (`uptime`: boot Nov 16 14:56), which would have
   killed it regardless — the known detached-process durability gap. The
   stall itself began at ~09:45Z while the chainer was still alive and
   sweeping, so layer 1 is the operative defect.

## The fix (gcp_chainer.sh, minimal)

- `execution_active()` now projects `value(name,status.completionTime)`
  and parses on TAB: empty completion time on the newest execution =
  still running; a populated one = terminal, fire the next execution.
- A FAILED list call (nonzero exit, e.g. proxy outage) now counts as
  *active* for that sweep and logs a line, instead of reading as "no
  executions" and firing blind (the sweep-4 failure mode).
- The fire step captures gcloud's stderr and logs it on failure instead
  of discarding it.
- Football exclusion (two layers; see below).

Pre-relaunch unit check: the fixed function run standalone against
an-backfill-b1 and an-backfill-b3 returned "not active" for both (their
newest executions are terminal) — the exact cases the old code got wrong.

## Football: cancellations and exclusion

**Cancellations: none needed, none performed.** Checked at 16:05Z: no
NFL/NCAAF backfill execution is running. Every football job's newest
execution is terminal — nfl-26, nfl-25a, nfl-25b, nfl-24b completed
~08:59Z; nfl-24a's q5pbq FAILED at 08:41Z; ncaaf-26a's rw6p9 completed
09:41Z; ncaaf-25a completed 09:43Z — and the football checkpoints have
not advanced since 09:43Z. The only banker process on the VM was this
task's NBA b3 probe. On the replication audit's "~16:01Z copies"
observation: the only recent football-prefix write activity identifiable
is the an-daily-ncaaf verification execution `an-daily-ncaaf-d74gf`
(created 15:03:17Z, completed), fired by the daily-banking provisioning
lane. That is a forward-banking (an-daily) job, explicitly outside this
task's scope; no an-daily-nfl execution ran today. If the concern
extends to the daily football jobs' lookback content, that is a separate
decision for the coordinator — they were not touched.

**Exclusion mechanism (structural, two layers):**
1. The 7 football pairs (an-backfill-nfl-26/25a/25b/24a/24b,
   an-backfill-ncaaf-26a/25a) are removed from the chainer's JOBS list.
2. A league guard at the top of the sweep loop hard-skips league
   `nfl|ncaaf` with an EXCLUDED log line and never counts them toward
   `remaining`, so a future relaunch — or a future edit that re-adds a
   football pair to JOBS — cannot resurrect them.

Post-relaunch log contains zero football lines (layer 1 in effect; layer
2 is the backstop). Football checkpoints and banked data were left
exactly as found.

## NBA b3 and 2026-02-19: disposition — BANKED in full, no skip needed

What killed b3 was not the date:

- Execution `an-backfill-b3-pchnm` (07:51:35Z) died instantly on a stale
  image: `can't open file '/app/scripts/bank_action_network.py'`
  (exit 2). It banked nothing.
- Execution `an-backfill-b3-r8s7m` (07:57:25Z) banked 2026-02-16/17/18,
  then 37 of 57 partitions for 2026-02-19, then crashed on a transient
  GCS connection abort: its log traceback ends in
  `requests.exceptions.ConnectionError: ('Connection aborted.',
  RemoteDisconnected('Remote end closed connection without response'))`
  inside `storage.write_bytes` during a raw upload. That write sits
  outside the banker's per-partition failure handling, so one network
  blip killed the execution mid-date, and because the checkpoint saves
  only at date boundaries, 02-19 was never recorded in it.

Direct attempt (local probe, shard b3, full window 20260216–20260415,
600s budget, 15:58–16:08Z, log `b3_probe.jsonl`): resumed from the
checkpoint plus the bucket's banked-partition listing, fetched exactly
the 20 missing markets for 2026-02-19 — all banked — and continued
through 2026-02-26 (11 dates recorded) before stopping cleanly at the
budget with status `partial-time-budget`. No checkpoint surgery was
needed or performed. The probe's pacer stepped 1.0s → 1.8s → 3.08s on
latency triggers (the adjust-don't-hammer rule working as designed).

Verification: 2026-02-19 now holds 57 raw + 57 parquet partitions,
identical in count to the fully banked 2026-02-20; the checkpoint
records the date with games=10. One bookkeeping nuance: the checkpoint's
market map for 02-19 lists only the 20 probe-fetched markets, because
r8s7m's 37 were banked raw-first but never checkpoint-saved before the
crash. Bucket coverage is complete, and the banker skips by bucket
listing, so this is cosmetic.

## Relaunch and verification

Relaunched 16:09:39Z, detached:
`setsid nohup ./gcp_chainer.sh >> gcp_chainer.log 2>&1 &`
(PID 24468 at handoff; marker line written to `gcp_chainer.log`).

Sweep 1 fired all 15 incomplete genuine-league jobs, zero FIRE FAILED:
b1 16:09:47, b2 16:11:48, b3 16:14:04, c1 16:15:10, c2 16:16:53,
c3 16:18:34, nhl-b2 16:20:20, nhl-c2 16:21:57, ncaab-25a 16:23:32,
ncaab-24a 16:25:14, mlb-26 16:26:51, mlb-25 16:28:32, mlb-24 16:30:12,
wnba-26 16:31:52, wnba-25 16:33:32.

Verified by banked data, not process existence (checkpoint dump ~16:31Z
vs the pre-relaunch baseline):

| shard | before | at ~16:31Z | state |
|---|---|---|---|
| nba/b1 | 50 dates, max 2025-12-08 | 57 dates, max 2025-12-15 (range end) | all dates recorded |
| nba/b2 | 49, max 2026-02-02 | 62, max 2026-02-15 (range end) | all dates recorded |
| nba/c1 | 53, max 2024-12-12 | 56, max 2024-12-15 (range end) | all dates recorded |
| nba/c3 | 52, max 2025-04-08 | 59, max 2025-04-15 (range end) | all dates recorded |
| nhl/nhl-b2 | 155, max 2026-06-04 | 181, max 2026-06-30 (range end) | all dates recorded |
| nba/b3 | 11, max 2026-02-26 | 23, max 2026-03-10 | progressing, ~36 dates left |
| nba/c2 | 51, max 2025-02-04 | 60, max 2025-02-13 | progressing, 2 dates left |
| nhl/nhl-c2 | 142, max 2025-05-22 | 160, max 2025-06-09 | progressing, ~21 dates left |
| ncaab/24a | 76, max 2025-01-15 | 79, max 2025-01-18 | progressing, ~13 dates left |
| ncaab/25a | 79, max 2026-01-18 | 87, max 2026-01-26 | progressing, ~5 dates left |
| mlb/24, 25, 26 | 62 each, frontier ~May 1 | fired 16:26–16:30; mlb-25/26 checkpoints re-saved 16:30Z | running, ~213 dates left each |
| wnba/25, 26 | 66 / 58 dates | fired 16:33 / 16:31 | running, ~117 / ~137 dates left |

Shards with "all dates recorded" still show status
`partial-time-budget` until their current execution walks the (fully
banked) remainder of its loop and saves the final status as `complete`;
that flip is expected on execution exit. Already-complete shards
(b4, c4, nhl-b1, nhl-c1, ncaab-24b/25b/26, all soccer, ncaaw) were
confirmed complete by the sweep and not re-fired.

Sweep cadence: a full sweep takes ~35 min (29 sequential checkpoint
reads + execution-list calls) plus the 10-min sleep, so a ~45-min
cycle; executions run 55 min, meaning a shard typically re-fires every
other sweep after its execution ends.

## Completion outlook

Estimates, assuming no VM reboot: NBA, NHL, and NCAAB finish recording
within the current executions (~30–60 min from handoff), with status
flips on exit; b3 may need one more chain cycle. WNBA needs ~2–3
chained executions per shard (~2–3.5 h). MLB is the long pole at ~4
chained executions per shard (~4–6 h). The chainer exits on its own
when every listed checkpoint reads complete (or after 200 sweeps).

**Reboot caveat:** the chainer is a detached VM process and does not
survive a VM reboot (one occurred today at 14:56Z). Checkpoints persist
in the bucket, so a reboot loses no banked work; recovery is re-running
the same setsid command, and the fixed `execution_active` prevents
double-firing against any execution still running. No new supervision
infrastructure was built, per the brief; if reboot-proofing is wanted,
the standing pattern is a health-check cron that restarts the chainer
when pgrep finds nothing — flagged here, not built.

## Untouched, per scope

The an-daily-{league} jobs and schedulers, all banked data (nothing
deleted; the probe and relaunch only added partitions), PRs, the
registry, and the replication audit's work.
