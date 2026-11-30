# Beezy Fleet Supervisor

Built 2026-11-30 after the Nov 29 uptime failures: five-plus VM reboots, both
singles captures restarted repeatedly by narrow per-study watchdogs, the
live-odds-measurement poller dead for 2.5 hours with no watchdog at all
(starving both NFL signal runners), and the live executor never relaunched
after an afternoon reboot.

**How it works.** One registry ([registry.json](sandbox://workspace/beezy/fleet/registry.json)),
one check script ([fleet_check.py](sandbox://workspace/beezy/fleet/fleet_check.py)),
one cron: `beezy-fleet-watchdog`, every 5 minutes. Each run, for every
registry entry not past its hard stop, the checker decides:

- **OK** — a matching process exists in /proc AND its proof is fresh.
- **DOWN** — no matching process.
- **STALE** — process alive but proof older than its threshold. A
  live-but-deaf process counts as down; this VM has produced deaf hangs
  before, so process existence alone never counts as healthy.

Proof is a file whose mtime must stay younger than the threshold (a capture
log with per-cycle heartbeats, a data tape, a persisted state file) or, for
the homefeed ingest, a live TCP answer on port 8643. On DOWN or STALE the
checker restarts the process through its own existing flock supervisor
command, then verifies recovery: process alive AND proof advanced (new
mtime at or after the restart, or TCP answering) within 120 seconds. Every
run is logged to [fleet_log.jsonl](sandbox://workspace/beezy/fleet/fleet_log.jsonl);
per-process failure counts live in `fleet_state.json`; restarts are appended
to the day's `~/memory` note as one aggregate line per run.

**Delivery rule.** Silent on routine restarts and healthy checks. The chat
is messaged only when a restart verification fails or the same process
fails two consecutive checks (re-alerting at most every ~hour after that):
one line naming the process.

**Boot log.** Each run records the VM boot time (btime from /proc/stat) to
[boots.jsonl](sandbox://workspace/beezy/fleet/boots.jsonl) when it changes.
Instrumentation starts with the current boot, **2026-11-30T03:23:45Z**
(count 1). The session record for Nov 29 shows at least five earlier boots
that day (about 18:32Z, 20:33Z, 22:44Z, 00:48Z, and 03:23:45Z); those
predate instrumentation and are not in the log.

**Overlap with existing watchdogs.** The per-study crons
(kalshi-capture-watchdog, novig-capture-watchdog, nba-capture-watchdog,
lvcle-snf-watchdog, nba-paper-desk-watchdog, novig-ladder-watchdog) are
unchanged and keep running. Every launch goes through the process's own
flock supervisor, so double supervision cannot double-start anything. The
fleet cron is the backstop and this registry is the single inventory;
several fleet entries (measurement poller, signal runners, homefeed
ingest) previously had no watchdog at all.

## Inventory (17 processes, enumerated from disk)

| Process | Launch (flock supervisor) | Proof of work | Stale after | Hard stop (UTC) |
|---|---|---|---|---|
| kalshi-singles-capture | kalshi-singles-study/scripts/run_forward_daemon.sh | data/forward_capture/capture.log | 20m | 2026-12-03 08:00 |
| novig-singles-capture | novig-singles-study/scripts/run_forward_daemon.sh | data/forward_capture/capture.log | 20m | 2026-12-03 08:00 |
| nba-espn-poller | nba/run_espn.sh | nba/espn_poller.log heartbeat | 12m | 2026-11-30 08:00 |
| nba-espn-poller-v2 | nba/run_espn_v2.sh | nba/espn_poller_v2.log heartbeat | 12m | 2026-12-02 08:00 |
| nba-kalshi-poller | nba/run_kalshi.sh | nba/kalshi_poller.log heartbeat | 12m | 2026-11-30 08:00 |
| nba-kalshi-poller-v2 | nba/run_kalshi_v2.sh | nba/kalshi_poller_v2.log heartbeat | 12m | 2026-12-02 08:00 |
| nba-kalshi-fastml-poller | nba/run_kalshi_fastml.sh | nba/kalshi_fastml_poller.log heartbeat | 12m | 2026-12-02 08:00 |
| nba-kalshi-props-poller | nba/run_kalshi_props.sh | nba/kalshi_props_poller.log heartbeat | 12m | 2026-12-02 08:00 |
| nba-league-live-poller | nba/run_nba_live.sh | nba/nba_live_poller.log heartbeat | 12m | 2026-11-30 08:00 |
| nba-paper-desk | nba/run_nba_paper.sh | nba/nba_paper_state.json (persisted every 5s) | 5m | 2026-11-30 05:40 |
| measurement-poller | live-odds-measurement/run.sh | live-odds-measurement/poller.log heartbeat | 15m | 2026-11-30 07:30 |
| nfl-signal-runner | live-sniper-signals/run_signals.sh | live-sniper-signals/runner_state.json | 30m | 2026-11-30 08:00 |
| nfl-signal-runner-v2 | live-sniper-signals/run_v2_follow.sh | live-sniper-signals/v2_state.json | 15m | 2026-11-30 08:00 |
| nfl-aux-books-poller | live-sniper-signals/run_aux_books.sh | live-sniper-signals/spread_total_books.jsonl | 5m | 2026-11-30 08:00 |
| parlay-odds-capture | live-sniper-signals/run_parlay_odds.sh | live-odds-measurement/parlay_usage.jsonl (one API call/min) | 5m | 2026-11-30 05:40 |
| homefeed-ingest | nba/homefeed/run_ingest.sh | TCP connect, port 8643 | n/a | none (infrastructure) |
| novig-offset-ladder | novig-offset-ladder/run.sh | novig-offset-ladder/logs/runner.log | 20m | none (MAK-01, owner-managed) |

Deliberately NOT in the registry:

- **Live executor** (live-sniper-signals/live/live_executor.py). A watchdog
  must never relaunch a live-money executor unprompted. Arming stays
  owner-directed; per the Nov 29 standing fix, any future live session gets
  its flock supervisor and watchdog before money is armed.
- **GCP Kalshi recorder VM** — remote, already covered by the
  recorder-tape-watchdog cron.
- **Scheduled batch work** (Rebounds shadow daily, NFL injury archiver,
  MOD-04 probes) — cron jobs, not daemons; a missed run is visible in run
  history, not a supervision gap.
- **iMessage agent** — not beezy; has its own health cron.

## Death diagnosis, Nov 29–30 (from logs on disk; diagnosis only, nothing modified)

Dominant cause class: **VM reboot**. Zero tracebacks exist in the Kalshi
capture log, the Novig capture log, or the measurement poller log. Dying
processes simply stop mid-stream; the Kalshi capture's last warnings before
two deaths (20:30:58Z, 22:43:05Z) are egress-proxy connection-refused as
the VM went down. No OOM or rate-limit deaths were found in these logs
(the Novig recorder's 429 stop is a different process on a different host
pattern and was already owner-handled).

| Process | Deaths / gaps found | Cause class |
|---|---|---|
| kalshi-singles-capture | Log gaps 00:30–01:16Z, 02:34–03:16Z, 04:38–05:16Z (shared with Novig, so VM-level); watchdog restarts 01:01Z, 01:40Z, 03:31Z Nov 30 after reboot deaths | Reboot; recovered by its 15m watchdog each time |
| novig-singles-capture | Log gaps 02:33–03:16Z, 04:39–05:16Z (same windows as Kalshi); restarts 22:46Z, 01:01Z, 01:40Z | Reboot; recovered by its 15m watchdog |
| measurement-poller | Starts in poller.log at 16:43, 17:57, 18:33, 20:35, 22:45Z track manual relaunches; last heartbeat 00:46:08Z Nov 30, then nothing until manual relaunch 03:16:25Z | Reboot (00:48Z) + **no watchdog** — its run.sh supervisor died with the VM and nothing relaunched either. The 2.5h silent outage that starved both signal runners |
| nfl-signal-runners (both) | Alive but parked at end-of-file on the measurement poller's frozen tapes from 00:49Z to 03:16Z | Downstream starvation, not a crash — the freshness check exists precisely for this shape |
| live executor | live_state.json and logs end 21:33Z; process gone after the 22:44Z reboot; no relaunch existed | Reboot + no supervision (by the day's design; cost zero, games were decided) |
| homefeed-ingest | Crash loop 22:41:18–22:41:23Z: `FileNotFoundError` in `write_status()` on `os.replace(tmp, homefeed_status.json)` (rc=1, supervisor restarted it, it recovered); then killed by the 22:44Z reboot and never relaunched until this build (03:34:37Z, port 8643 verified listening) | **Code defect** (status-write race) + reboot with no watchdog |
| parlay-odds-capture | Never died — polls kept firing every 60s; the event left ParlayAPI's odds board about 5 min after kickoff and empty polls log nothing | Not a death; a silent-by-design coverage loss (see proposals) |

Recoveries made during this build, before the cron existed: measurement
poller relaunched 03:34:29Z (new heartbeat verified 03:34:34Z) and
homefeed ingest relaunched 03:34:37Z (TCP 8643 verified). A manual dry run
of the checker against the live fleet then passed **17 OK, 0 problems,
nothing restarted**; a real run seeded boots.jsonl and fleet_state.json
with the same result.

## Proposed code fixes (NOT applied — diagnosis only)

1. **Homefeed ingest status-write race.** `write_status()` replaces a
   shared tmp path; two overlapping writers (or a tmp cleanup) make
   `os.replace` throw and kill the server. Give the tmp file a per-process
   unique name and fsync before replace.
2. **ParlayAPI capture logs nothing on empty polls.** Tonight's board exit
   was invisible in its own log for two hours. Log every empty poll with a
   count; the fleet freshness check already catches the symptom via the
   usage file, but the study's own log should not be silent.
3. **Signal runner state persistence is sparse** (runner_state.json can sit
   ~10 minutes between writes), forcing a wide 30-minute staleness
   threshold. A per-cycle heartbeat line in runner.log would let the fleet
   check tighten to ~10 minutes.
4. **NBA v1 supervisors stop at 2026-11-30 08:00Z by design** while v2 runs
   to Dec 2. The registry mirrors the scripts. If Stage 0 wants the v1
   pollers' distinct coverage past 08:00Z, their run scripts' STOP_EPOCH
   values need extending — an owner/study decision, not made here.
5. **Reboot gap.** Nothing user-level survives a VM reboot; the fleet
   cron bounds any outage to about one 5-minute cadence plus verification
   time. Closing the remaining gap would need a boot-time relaunch hook,
   which this cron system does not provide.

## Addendum — uptime/efficiency lane, Nov 29, 2026

Full findings: [UPTIME-EFFICIENCY-2026-11-29.md](sandbox://workspace/beezy/fleet/UPTIME-EFFICIENCY-2026-11-29.md).
What changed or was corrected after this document was written:

- **Registry count.** The registry now holds **21 entries**, not 17
  (bestbook-recorder, bestbook-witness, nba-props-taker-desk, and
  kalshi-staleness-screener were added after the inventory above). The
  table above is the build-time inventory; registry.json is current.
- **Residual limit, sharpened.** The reboot gap is a platform property,
  not a supervision gap: this is a managed runtime cell (no GCE metadata
  endpoint answers from inside), the journal and wtmp start fresh every
  boot, and no root cause for the reboots is obtainable from inside the
  VM. The 5-minute cadence bound stands as the defense.
- **Second residual limit: CPU starvation under lane load.** The cell is
  capped at 1.5 shared CPUs; measured load reached 9.38 with four heavy
  analysis lanes running concurrently (PSI CPU "some" 86.7%), and fleet
  heartbeats are the first casualties. Mitigations landed Nov 29:
  fleet_check.py now prints and logs memory/load **headroom** on every
  run; batch crons run heavy commands under `nice -n 10`; same-phase
  watchdog crons were staggered. The structural fix (a max-2 heavy-lane
  concurrency rule with a 2.5 GB MemAvailable start gate) is proposed
  in the addendum's companion report and awaits the owner's adoption.
- **BestBook retention** now exists (the integration's open ops item):
  `fleet/bestbook_retention.py`, raw segments 7 days, normalized rolls
  30 days, daily cron `bestbook-retention-daily`, every action logged
  to `fleet/retention_log.jsonl`.
