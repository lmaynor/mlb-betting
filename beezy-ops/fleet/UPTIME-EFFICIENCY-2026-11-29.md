# Uptime and Efficiency — Diagnosis and Fixes (Nov 29, 2026)

Owner direction: "We need better uptime. Find out how to be more efficient
and stop overloading." Everything below is measured on this box tonight
(04:24–04:35Z, Nov 30) unless labeled historical. Plain summary first:
**the reboots are the platform's, not ours; the overload is ours, and it
comes from running too many heavy analysis lanes at once on a very small
box.** Both halves have fixes; only the second half is fully in our hands.

## The box, measured

- 4 vCPUs visible, but the runtime cell is capped at **1.5 shared CPUs**
  and tool processes share a **6 GB** memory limit; the box shows 7.9 GB
  RAM total and 1 GB swap. Home disk: 250 GB, 209 GB free (17% used) —
  disk is not close to full.
- At 04:24Z: load average **9.38 / 6.11 / 4.64** (against a 1.5-CPU
  effective cap, that is roughly 6x oversubscribed), memory 5.8 GB used,
  689 MB free, **swap 429 MB used**, run queue 12 deep, CPU pressure
  (PSI "some") **86.7%** over 10s — tasks spend most of their time
  runnable but waiting.
- Twenty minutes later, with two of the heavy lanes finished, load1 had
  fallen to **2.93**. The load follows lane concurrency almost exactly.

## Failure classes for Nov 29, separated

**(a) Platform reboots — the dominant cause, ~all of the day's fleet
downtime.** The fleet lane's log diagnosis (FLEET.md) found zero
tracebacks in the capture logs; processes stop mid-stream, with
egress-proxy connection-refused warnings as the VM goes down. At least
six boots on Nov 29 (about 18:32Z, 20:33Z, 22:44Z, 00:48Z, 01:39Z by the
session record, and 03:23:45Z instrumented). Every documented fleet
outage of the day sits downstream of a boot: the singles captures' shared
gaps (00:30–01:16Z, 02:34–03:16Z, 04:38–05:16Z), the executor's death at
22:44Z, and the measurement poller's 2.5-hour silence (00:49Z boot, and
nothing relaunched it — that half was our supervision gap, now closed by
the fleet watchdog).

**(b) OOM / resource kills — real on Nov 25, none confirmed on Nov 29.**
The Nov 25 record has exit-137 kills (MOD-04 (d) threes run) and a
harness whose RSS climbed past 1.4 GB before dying. Tonight the box is
under genuine memory pressure (swap engaged, memory PSI "full" avg300
0.29), and the CBB data build was holding 1.03 GB RSS at measurement
time — the conditions for OOM kills exist whenever lanes stack. But no
Nov 29 process death carries OOM evidence, and kernel logs do not
survive a reboot, so an OOM at a reboot boundary cannot be excluded or
confirmed after the fact.

**(c) Single-process defects — one, small.** The homefeed ingest's
status-write race crash-looped for ~5 seconds at 22:41Z and recovered;
its long outage afterward was the 22:44Z reboot plus no watchdog. The
fix is already specified in FLEET.md (unique tmp name + fsync) and is
still unapplied — it belongs to the homefeed owner, not this lane.

**What cannot be known from this box:** why the platform reboots the
cell (no hypervisor visibility; the journal and wtmp start fresh every
boot), the exact pre-instrumentation boot count, and whether any single
mid-stream death at a boot boundary was the boot itself or a coincident
kill. Anyone who claims a root cause for the reboots from inside this
VM is guessing.

## Top load offenders, with numbers

**Transient heavy lanes (the real problem).** At 04:24Z four batch jobs
ran simultaneously on top of the standing fleet:

| Process | RSS | CPU |
|---|---|---|
| CBB data build (build_data.py) | 1,026 MB | 46% |
| Prop-witness-weights study | 618 MB | 27% |
| Props taker desk replay | 310 MB | 4% |
| Kalshi staleness screener replay | 127 MB | 35% |

Combined ~2.1 GB and ~1.1 CPUs of batch demand, arriving uncoordinated.
This is the Nov 25 OOM pattern repeating at lower amplitude.

**Standing fleet (21 registry entries, ~1.35 GB RSS total).** Modest,
with one exception: **bestbook-witness is the #1 standing CPU consumer
at ~26% of a CPU sustained** (153 MB RSS), re-emitting the full firehose
into two normalized tapes. Next: novig-offset-ladder 136 MB, Kalshi
singles capture 129 MB, Novig singles capture 117 MB, aux books poller
84 MB, bestbook-recorder 57 MB, then eight NBA pollers at 22–31 MB each.
The fleet is not the overload; it is the victim of it — when lanes stack,
the pollers' heartbeats are what go stale.

**Disk growth.** BestBook is the only fast grower, measured live over
30s during a slate: raw stream ~350 KB/s, measurement normalized tape
~177 KB/s, NBA normalized tape ~80 KB/s — **~600 KB/s combined, ~2.2
GB/hour during live play** (the witness already rolls and gzips closed
segments at ~15x). Directory leaders: live-sniper-signals 3.1 GB,
novig-singles-study 1.1 GB, live-odds-measurement 711 MB,
kalshi-singles-study 521 MB, cbb 374 MB, bestbook-eval 237 MB. At slate
rates BestBook adds roughly 5–15 GB/week uncompressed-equivalent before
gzip; the integration lane's "5–6 weeks of disk" estimate assumed a far
smaller disk than the 250 GB actually mounted — the honest horizon at
current rates is months, but unbounded growth is still unbounded, so
the retention policy below stands.

**Cron collisions.** Every 5-minute watchdog anchored at the same phase
(:33 seconds, minutes ≡ 4 mod 5): six agent-worker spin-ups landed in
the same minute every five minutes (fleet watchdog, discord health,
LVCLE watchdog, paper-desk watchdog, signal relay, AUT-12 health). The
two 15-minute capture watchdogs shared a phase exactly (both anchored
00:16:07), as did the two 10-minute watchdogs (both at minutes ≡ 0 mod
10). Each cron run is a full agent worker, so a shared phase is a
six-worker pile-up on a 1.5-CPU box, every five minutes, all day.

## Implemented tonight (verified)

1. **BestBook retention policy.** New script
   [bestbook_retention.py](sandbox://workspace/beezy/fleet/bestbook_retention.py):
   ages out closed segments only — raw stream segments kept **7 days**,
   both normalized tape rolls kept **30 days** — never touches the
   active files, caps each run (500 files / 20 GB), and logs every
   action to `fleet/retention_log.jsonl`. Dry run executed first:
   **0 files eligible, 0.0 MB would be freed, 13 segments inventoried**
   (the feed is hours old; the first real deletions occur around Dec 7).
   Cron `bestbook-retention-daily` created, daily 09:23 CT (a quiet
   minute), apply mode, silent unless it errors or frees >5 GB.
2. **Headroom in every fleet check.** `fleet_check.py` now reads
   /proc/loadavg and /proc/meminfo and prints headroom in its summary
   line and stores it in every `fleet_log.jsonl` record. Verified by a
   dry run: "headroom: load1 2.93 on 4 cpu, mem avail 2941 MB, swap used
   306 MB". The watchdog's alert behavior is unchanged; headroom is
   visibility, not a new alarm.
3. **Cron phases staggered.** discord-bot-health moved to minutes ≡ 1
   mod 5; novig-capture-watchdog moved 5 minutes off the Kalshi
   watchdog's phase (07/22/37/52 vs 01/16/31/46); recorder-tape-watchdog
   moved to minutes ≡ 3 mod 10, off nba-capture-watchdog's phase.
   Verified in the returned next-run times. The three Nov-29-only 5m
   jobs still share the fleet phase but expire tonight.
4. **Batch jobs deprioritized.** An efficiency rule was prepended to the
   seven recurring batch crons (MOD-04 (d) bank, (g) bank, (g) weekly
   fit, (c) rescore early + late, turnovers probe, rebounds shadow):
   heavy Python commands run under `nice -n 10`; downloads and log
   appends are not niced; no command, schedule, or study logic changed.
   Schedules verified unchanged in the update receipts.

Nothing was killed, restarted, or reconfigured among running studies,
recorders, or lanes. The live executor was not touched.

## Proposals (not enacted), ranked by recommendation

1. **Concurrency cap for heavy lanes: max 2, with a memory-headroom
   gate.** A lane counts as heavy if it is expected to exceed ~400 MB
   RSS or ~50% of a CPU sustained (every entry in the offender table
   above qualifies). A heavy lane starts only when MemAvailable ≥
   **2.5 GB** — the MOD-04E runner's ~2.2 GB headroom gate is the
   in-house precedent, and tonight's numbers say it was sized right.
   This is an orchestration rule for the parent: **never more than 2
   heavy lanes at once; the third waits for headroom, it does not
   squeeze in.** Cost: some lanes finish later in wall-clock time.
   Effect: load stays near the cap instead of 6x over it, the fleet's
   heartbeats stop going stale under lane load, and the Nov 25 OOM
   pattern loses its trigger. This is the single highest-value change
   available and it costs nothing.
2. **Move heavy batch work to GCP.** The candidates are all batch,
   all already GCS-coupled, and none needs this box's live tapes:
   the CBB data build (tonight's 1 GB RSS offender), MOD-04
   walk-forward backtests and fits, the win-probability backtest and
   training runs, and the prop-weights study class. The project
   (concrete-crow-445205-m4) already runs Cloud Run jobs for the
   pipelines; a Cloud Run job or Batch task on a 4-CPU / 8–16 GB shape
   runs roughly **$0.10–0.25 per hour** at list prices (estimate, not
   quoted from inside), so a two-hour backtest costs well under a
   dollar and stops competing with live capture entirely. Effect:
   removes the offender class from the box; the concurrency cap then
   governs only the genuinely local work.
3. **A bigger VM.** Not discoverable from inside: this is a managed
   runtime cell, not a GCE instance (no metadata endpoint answers), so
   there is no `gcloud` resize path from here. The lever is a platform
   request to raise the cell (the binding numbers are the 1.5 shared
   CPUs and the 6 GB shared memory limit). Doubling either would
   roughly halve the pressure; it is the only fix that also helps the
   standing fleet's headroom, and the only one whose price and
   feasibility the owner must check outside this box. Worth asking;
   not a substitute for proposal 1, because uncapped lanes expand to
   fill any box.
4. **Apply the already-specified homefeed fix** (unique tmp name +
   fsync in `write_status()`), and consider trimming the duplicate
   normalized-tape emission in bestbook-witness (the same firehose
   written twice, ~26% of a CPU standing). Both are small, owned by
   their lanes, and listed here so they are not lost.

**Flagged, not touched:** the `aut12-demo-taker-health` cron still
fires every 5 minutes for a demo loop that was stopped on Nov 20. It
is one of the six same-phase spin-ups. Disabling it is the owner's
call; it was left running.

## Bottom line

Uptime splits into two problems with two owners. The reboots belong to
the platform: at least six on Nov 29, invisible from inside, and the
correct defense is the one now in place — supervision that assumes the
box will vanish and bounds recovery to one 5-minute cadence. The
overload belongs to us: four heavy lanes at once on a 1.5-CPU box is a
scheduling choice, and the cap in proposal 1 ends it for free.
