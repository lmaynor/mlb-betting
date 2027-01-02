# OPS-226 Restart-Churn Diagnosis — 2027-01-01

Window covered: Dec 31, 2026 00:00Z through Jan 2, 2027 03:30Z (about 51.5 hours).
Lane type: diagnosis only. No code changes, no guard or watchdog edits, no restarts performed by this lane.
Build-order source: ASTRA-20270101-funnel-followup.md, item 1.

## Bottom line, in plain words

The S2 arm did not have one restart problem. It had three, stacked:

1. **The whole machine underneath the arm was replaced about once every hour and a half** — 32 times in the window. Each replacement wipes the systemd units, so the arm's guard has to reinstall and restart the runner from cold. This is a platform dependency, not something the arm's code caused or can fix. It is reported here as a dependency, with mitigations that only reduce the cost of each replacement.
2. **The runner's main loop regularly stops for more than four minutes inside its own record-keeping** (writing and scanning its journal, its closing-line store, and the price tape). When that happens, the runner's own liveness watchdog kills it and systemd restarts it. This happened 61 times in the window. Each restart throws away whatever the runner was in the middle of evaluating.
3. **On the night of Jan 1 into Jan 2, the first two problems combined into a loop.** Every restart inherits the backlog the last death stranded. Working through that backlog at startup took 10 to 13 minutes, but the guard kills any runner whose status file is more than 10 minutes old. So the guard repeatedly killed runners that were still starting up, in two cases less than a minute after they had finished starting up. Each kill recreated the backlog. The loop, not any single failure, is what ate the $25 canary's first evening.

**The canary raise caused none of tonight's churn.** The $25 raise was applied by a config commit and a marker file at about 01:20Z on Jan 2, with no restart recorded at that time. No quote was sent at any point in the window, so the raised cap never executed anything. Every churn mechanism in the canary window (one machine replacement, five guard stall restarts, watchdog-class exits) is documented running at the same rate before the window opened and after it closed. The churn prevented the canary from being read; the canary did not cause the churn.

**What remains unexplained:** 9 exits left no surviving record of their cause (listed in section 8). The most likely cause for most of them is the same watchdog kill, whose journal record is itself unreliable (only 23 of 61 watchdog kills got journaled, because the journal the record must be written to is the very thing that is blocked). A kernel out-of-memory kill cannot be ruled in or out: the system journal does not survive machine replacements, so no kernel record of Dec 31 or Jan 1 exists anymore.

## 1. How the join was built, and its coverage

Sources joined, all on disk:

- Runner journal and logs: `~/workspace/beezy/mak02-participation-s2/` — runner.log (26,190 lines), runner_error.log (16,482 lines), journal.sqlite3 (1.43M events), funnel.sqlite3, runner_status.json.
- The S2 guard's own action log: `~/workspace/beezy/mak02-participation-s2/health.log` (every guard action in the window: unit installs, service starts, stall restarts, kill-latch actions, with the guard's stated reasons and numbers).
- Two independent arms' guard logs on the same machine, used to corroborate machine replacements: `~/workspace/beezy/mak02-participation/health.log` (OPS-223) and `~/workspace/beezy/ttl-watchdog/health.log`.
- Lane reports on disk: OPS-226-WEDGE-FIX-DEPLOY-2026-12-31.md, OPS-226-FUNNEL-CONSERVATION-STALL-2026-12-31.md, OPS-226-TIMING-ORDER-FIX-2027-01-01.md, OPS-226-WS2-DEPLOY-2027-01-01.md, OPS-226-AGE-BANDED-FUNNEL-2027-01-01.md, OPS-226-RUST-SHADOW-RERUN-2027-01-01.md, OPS-226-CORE-DIAGNOSIS-2027-01-01.md.
- The canary lane's report (OPS-226-CANARY-25-2027-01-01.md) had **not** landed when this diagnosis ran (checked Jan 2, ~03:14Z, and again before writing). The canary facts used here come from the canary marker file (`canary_25usd.active`, written ~01:20Z Jan 2), the git commit 744b007 ("OPS-226 Branch B: $25 canary with max_in_flight_canary_quotes=1 (Luc order Jan 1 2027 19:03 CT)", committed 2027-01-02T01:20:01Z), and the age-banded funnel report, whose canary-segment read (39,057 claims arrived 01:03Z–02:39:51Z, 2 evaluated, 47.4% of that segment's shed restart-stranded) this diagnosis reconciles event by event.

Coverage, stated plainly so the unexplained count is itself evidenced:

- **Guard actions: complete.** The guard's health.log is append-only in the workspace and survives machine replacements. Every guard start, stall restart, and kill-latch action in the window is in it.
- **Machine replacements: complete to within one event.** A replacement is counted when the S2 guard found its systemd unit missing and reinstalled it. All 32 are corroborated by at least one of the other two arms' guards reinstalling their own units inside the same ~30-minute window (the guards run on different cadences, so the restore timestamps differ; the events pair up one-to-one). One replacement is verified against the system itself: `journalctl --list-boots` and wtmp show the current boot began Jan 2, 03:05:59Z, matching the guard restore at 03:07:01Z. The system journal does not survive replacements, which is itself consistent with the replacement count.
- **Starts that stranded work: complete.** 43 starts in the window left a funnel restart-reconciliation event. The reconciliation's shed count is exactly the claims the previous death stranded, and the identity checks hold both ways: the Dec 31 slate-window starts (21:05:26, 21:12:44, 22:48:24) sum to 3,884 shed, the funnel report's Dec 31 RESTART_STRANDED_CLAIM total; the Jan 1 slate-window starts sum to 22,943 shed, the funnel report's Jan 1 total.
- **Starts that stranded nothing: undercounted by construction.** The reconciliation event is only written when there is something to reconcile, and systemd's own start/failure records die with each machine replacement. The true process-start count is therefore a floor, given per class in section 2, not an exact total.
- **Watchdog kills: counted exactly, timestamped partially.** runner_error.log holds a stderr line for all 61 trips. Only 25 carry a trustworthy timestamp (23 journaled, all on Dec 31; 2 more timestamped by the TIMING lane on Jan 1). The rest are placed by build lineage: each trip's stack dump cites the runner source line, which identifies which build was live (Step 0 build: 2 trips; TIMING build: 20; combined WS2 build: 5; canary build: 4; Dec 31 builds: 28 dumped plus 2 without dumps = 30). Lane counts agree with the lineage count (27 trips by Dec 31 ~17:32Z per the wedge lane; 30 cumulative later on Dec 31 per the funnel-stall lane).
- **One false trail, closed:** `shutdown_cancel_sweep` events in runner.log are **not** exits. They also fire on stream teardowns while the process lives on (visible in the log's first lines on Dec 26). They were not used as exit evidence anywhere in this report. The 4 tracebacks in runner_error.log are all disk-class errors from pre-window builds (a 1,939-line and a 2,921-line runner, the Dec 27–30 quota-incident era, against 4,283+ lines for every build in this window). **There is no disk-quota crash evidence inside this window**; the Jan 1 night churn must not be attributed to the quota problem.

## 2. Cause classification, with counts

Window: Dec 31 00:00Z – Jan 2 03:30Z. A "restart" is one start of the runner process. Classes overlap where a lane's deploy was executed through the guard; overlaps are noted rather than double-counted silently.

| Cause class | Count | Evidence |
|---|---|---|
| Machine (VM/runtime) replacement → guard reinstalls unit and starts runner | **32 starts** (Dec 31: 15, Jan 1: 14, Jan 2: 3) | S2 guard `unit_installed` events, each corroborated by OPS-223 and/or TTL-watchdog guard restores in the same window; Jan 2 03:05:59Z boot verified in system records |
| Liveness-watchdog kill (main loop blocked > 240 s) → systemd restart (or guard start after the start limit tripped) | **61 exits, 61 restarts** (Dec 31: 30, Jan 1: 31 of which 4 on the canary-era build) | runner_error.log trip lines (61), faulthandler dumps (59), journaled events (23, all Dec 31), lane counts |
| Guard stall restart (status file stale > 600 s, service older than 600 s) | **8** (Dec 31: 17:45:50, 17:59:13, 23:59:12; Jan 2: 01:45:56, 02:09:42, 02:24:42, 02:39:41, 03:04:03) | Guard health.log with the guard's own status_age/service_age numbers |
| Kill-latch recovery starts (guard starts the service so the runner can run its startup kill-recovery sweep; each exits by design) | **13** (Jan 1, 01:02:15–01:52:15) | Guard health.log `service_guard_killed_recovery_start`; journal startup_kill_recovery events, same integrity breach each time |
| Lane deploy / restart actions | **5** (wedge-fix deploy ~17:33 Dec 31; rollback ~18:05 Dec 31; Step 0 restart Jan 1 01:55:41; TIMING deploy Jan 1 04:24:40; WS2 deploy Jan 1 14:50:01) | Lane reports; several executed through the guard and so also appear in its log |
| Startup credential failures (GCP secret fetch timeouts) | **1 episode, at least 2 failed starts** (Jan 1, 06:14:08 and 06:15:44), closed by guard restore 06:52:25 | runner.log `credentials_failed` (TimeoutExpired) |
| Exit cause unrecorded (start is evidenced; the preceding exit left no record) | **9 exits** (listed in section 8) | Guard restores with no matching watchdog/VM/deploy record; warmup-only starts on the WS2 build |

Guard start actions total 69 (Dec 31: 26 restores + 3 stall restarts; Jan 1: 19 restores + 13 kill-recovery starts; Jan 2: 3 restores + 5 stall restarts). Adding the watchdog restarts systemd performed on its own (RestartSec = 15 s) and the lane restarts not run through the guard, the window holds **well over 110 process starts in ~51.5 hours**. The exact total is not recoverable, for the coverage reason in section 1.

Claims stranded by deaths, by reconciliation (a floor, since zero-strand starts leave no event):

- Dec 31 (calendar day): 26 starts reconciled **48,642 claims** (48,634 shed, 8 decided at reconciliation), plus **7,695 orphan journal claims** cleaned up at the 07:49:03 start (pre-funnel-store backlog from the Dec 30 operating day). The funnel report's Dec 31 slate figure (3,884) is the evening subset of this.
- Jan 1 (calendar day): 8 starts reconciled **562 claims**. The day's watchdog cadence was high (31 trips) but daytime flow was thin and most trips stranded nothing.
- Jan 1 slate window into Jan 2 02:39:51Z: **22,943 claims shed** across 12 starts (the funnel report's figure, reproduced exactly from the per-start shed counts).
- Jan 2 00:00–03:30Z: 9 starts reconciled **22,907 claims**.

## 3. Machine replacements: the dominant external cause

The S2 guard found its systemd unit missing 32 times in the window and reinstalled it. Three independent guards (S2, OPS-223, TTL watchdog) do not simultaneously lose their units to file drift; the one-to-one pairing of their restores, plus the one system-verified boot (Jan 2, 03:05:59Z), plus the shadow lane's four directly observed replacements on Jan 1 (~04:02Z, ~05:12Z, 07:01Z, 08:21Z — all matching S2 guard restores at 04:07, 05:12, 07:02, 08:22) establish the cause: the runtime replaces the whole machine, /etc and systemd state included, and only the workspace survives.

Replacement times (S2 guard restore time; the replacement itself happened between the previous check and the restore):

- Dec 31 (15): 00:23:41, 01:05:40, 02:47:04, 04:07:20, 05:22:13, 06:31:09, 07:48:22, 09:12:13, 13:22:13, 17:02:13, 18:14:21, 19:42:13, 21:02:15, 22:47:12, 23:43:53.
- Jan 1 (14): ~01:02 (kill-recovery restore carried a unit install), 02:27, 04:07, 05:12, 07:02, 08:22, 09:47, 11:02, 12:22, 14:37, 18:47, 20:27, 21:44, 23:07. (01:55:41 also carried a unit install but is confounded with the Step 0 lane's own reinstall and is counted under lane restarts, not here.)
- Jan 2 (3): 00:32:40, 01:25:49, 03:07:01.

That is one replacement every ~1.6 hours across two days, far more frequent than the "four overnight replacements" figure the shadow lane happened to observe. Each replacement costs the arm three ways: the in-flight work at the moment of the replacement is stranded; the next start is a cold start (caches gone) into whatever backlog accumulated; and the guard's restore latency is bounded by its check cadence (the scheduled guard job now runs every 30 minutes, changed from 5 minutes in the Dec 26–28 period; observed restores were often faster because lanes and health checks also invoke the guard, but the scheduled worst case is ~30 minutes down per replacement).

**Verdict for this class: an external dependency to report, not a code fix.** No change to the arm stops the platform from replacing the machine. The honest mitigations are in fix specs S4 and S5: make restarts cheap, and bound the restore latency.

## 4. Watchdog kills: the main loop blocks in its own record-keeping

The liveness watchdog (added Dec 31 after the traced 00:30:25Z wedge) kills the runner when the main loop makes no progress for 240 s. It tripped 61 times in the window. The faulthandler dumps (59 usable) show where the main thread was stuck:

- `_component_index_from_journal` (s2_engine.py, rebuilding the component index by scanning journal history): ~22 trips — the single largest frame.
- Journal write/scan paths (record_funnel_claim, record_funnel_outcome and their bulk variants, record_decision, count_decisions, event, funnel_conservation): ~20 trips.
- Price-tape reads (consensus_tape.py leg/head_ts/ticker_game_keys/leg_detail): ~9 trips.
- Closing-line store (s2_clv.py record_print, open_print_legs): 4 trips.
- Funnel enqueue: 1 trip.

The pattern is not one wedged function. It is main-loop-blocking I/O against stores that grow with history (the journal alone is 1.28 GB / 1.43M events), on a box with 1.5 shared CPUs that other lanes saturate (the TIMING lane measured load ~9 during its two timestamped trips; the SOG lane's Jan 1 night sampling showed memory available mostly 0.19–1.07 GB of ~8 GB with the BestBook witness at ~1.77 GB RSS). A known periodic contributor: the hourly funnel-conservation check scans full history and stalled 249.6 s at an hour boundary on Dec 31 (OPS-226-FUNNEL-CONSERVATION-STALL-2026-12-31.md); its fix build (efadd7f) was built but never deployed.

Journaled watchdog exits (23, all Dec 31; the journal event is attempted on a side thread with a 2 s join, and on Jan 1 it never landed once — the journal is the contended resource, so the record of the kill depends on the thing that is stuck):

Dec 31: 01:04:31, 01:21:51, 05:51:24, 06:27:19, 06:37:58, 06:46:00, 06:59:08, 07:04:38, 07:22:56, 07:28:30, 07:53:03, 07:58:06, 08:03:08, 13:27:08, 13:32:39, 13:53:37, 13:59:54, 14:06:46, 14:13:23, 17:06:50, 18:10:25, 18:19:42, 21:09:57.

Clusters: Dec 31 06:27–07:28 (7 trips in 61 minutes) and 13:27–14:13 (6 journaled of ~9 starts in 52 minutes, section 7). A side effect of clustering: systemd's start limit (5 starts per 600 s) trips, systemd stops restarting the service, and the arm then waits for the guard's next check. The guard restores at Dec 31 07:39:47 and 07:47:52 (service found inactive, no unit missing) carry exactly that signature, as do Jan 1 07:17:44 and 07:22:46 after the 07:01 replacement.

## 5. The Jan 1 night stall loop: the guard's bound is shorter than a loaded startup

The guard restarts the service when the status file is more than 600 s old AND the service itself is more than 600 s old. A healthy steady-state runner rewrites its status every ~15 s, so in steady state the rule is sound. The failure is at startup: a starting runner does not reach its status-writing loop until startup reconciliation finishes, and on Jan 1 night, under backlog and box load, startup took 10–13 minutes (measured warmup-to-reconciliation: 01:09:54→01:21:46 ≈ 11.8 min for 4,386 claims; 01:34:34→01:45:09 ≈ 10.6 min for 9,997; 01:56:16→02:09:11 ≈ 12.9 min for 5,500). The healthy comparison is the WS2 deploy restart at midday Jan 1: first full status write ~5 minutes after the restart, no stall action.

The guard's own numbers for the five Jan 2 stall restarts show status_age ≈ service_age every time (610.2/613.3, 723.2/728.9, 772.8/779.1, 770.6/779.6, 636.3/640.9): the status file had effectively not been written since the process started. Twice the guard fired within a minute of the runner finishing startup reconciliation (01:45:56, 47 s after the 01:45:09 reconciliation; 02:09:42, 31 s after 02:09:11). Two later restarts (02:24:42, 02:39:41) hit processes that had finished small reconciliations and then froze post-startup with the status frozen from their first minutes — the watchdog thread itself starved (it is a Python thread; a main thread holding the interpreter lock inside a long store call starves it), leaving the guard as the only backstop, exactly the case the guard's design names.

The same signature appears a day earlier: the wedge-fix deploy's first two starts on Dec 31 stalled in startup and were stall-restarted at 17:45:50 (643.5/647.2) and 17:59:13 (679.0/682.8), and the Dec 31 23:59:12 stall restart (795.0/798.7) hit a process frozen from its first minutes after the 23:43 replacement. The loop is build-independent: **any start whose startup work exceeds 600 s on this box is killed by the guard, and the kill guarantees the next start inherits at least as much backlog.**

## 6. The canary window, minute by minute (Jan 1 19:03 CT = Jan 2 01:03Z onward)

Context: the canary was tapped at 19:03 CT (01:03Z). The funnel lane's segment runs 01:03Z–02:39:51Z: 39,057 claims arrived, 2 were evaluated, 97.5% were shed, 47.4% of the segment's claims were restart-stranded. Sequence (all Jan 2, UTC):

- **01:00:46** A runner process starts (tape-reader warmup logged). It reconciles 1 stranded claim at **01:02:36**. This process is live when the canary window opens.
- **~01:03–01:09** That process exits with no surviving record (canary-era build watchdog trip is the leading candidate; 4 trips exist on that build in this period). systemd restarts it: warmup **01:09:54**.
- **01:20:01** The canary raise lands: git commit 744b007 and the marker `canary_25usd.active`. **No restart is recorded at or near 01:20** — no guard action, no warmup, no reconciliation. The raise was applied without restarting the arm.
- **01:21:46** The 01:09:54 process finishes startup and reconciles **4,386 stranded claims** (startup took ~11.8 minutes under backlog).
- **~01:23** Machine replacement. Guard reinstalls the unit and starts the service at **01:25:49** (OPS-223 restore 01:31:24 and TTL-watchdog restore 01:31:23 corroborate). A warmup at 01:23:30 belongs to a start that died inside the replacement and left no reconciliation.
- **01:26:12** warmup (the guard's start); **01:27:22** reconciliation, **1,500 stranded**.
- **~01:27–01:34** That process exits, again unrecorded (watchdog-trip candidate). systemd restart: warmup **01:34:34**. Startup takes ~10.6 minutes; **01:45:09** reconciliation, **9,996 stranded** (the backlog the churn itself accumulated).
- **01:45:56** Guard stall restart (status_age 610.2 s ≈ the process's whole life; it fired 47 s after startup completed).
- **01:46:37** warmup; **01:51:16** reconciliation, **1,000 stranded**. The process exits unrecorded before the next warmup (watchdog-trip candidate).
- **01:56:16** warmup; startup ~12.9 minutes; **02:09:11** reconciliation, **5,500 stranded**.
- **02:09:42** Guard stall restart (31 s after startup completed).
- **02:10:44** warmup; **02:13:42** reconciliation, **500 stranded**; the process then freezes post-startup (status frozen from ~02:11:49 by the guard's numbers).
- **02:24:42** Guard stall restart. **02:25:24** warmup; **02:27:32** reconciliation, **1 stranded**; the process freezes post-startup again.
- **02:39:41** Guard stall restart — the end of the funnel lane's 97-minute segment. In the whole segment the arm was in a deciding state only in brief intervals between startup completions and the next kill, which is why 39,057 arrivals produced 2 evaluations.
- After the segment, unchanged: warmup 02:41:01; unrecorded exit; warmup 02:53:52; guard stall restart 03:04:03; warmup 03:05:37; machine replacement (system boot 03:05:59, verified); guard restore 03:07:01; warmup 03:07:27. At the last status check (~03:19Z) the arm was RUNNING, armed, not killed, quotes_sent 0, executions 0.

**Verdict: the canary raise caused none of this.** Three independent reasons: (1) the raise was applied without a restart; (2) no quote was ever sent, so the raised cap's code path never ran; (3) every mechanism in the window is the same one running before it (Dec 31 ran 30 watchdog trips, 15 replacements, 3 stall restarts; Jan 1 evening already had unguarded restarts at 18:03:55 and 22:49:08) and after it (the 02:41–03:07 sequence above). The canary question (does a $25 send survive the venue?) remains unanswered because the arm was almost never up long enough to ask it.

## 7. Per-event reconciliation

Times UTC. "Stranded" is the reconciliation event at that start (reconciled / shed). Guard = S2 guard health.log. WD = watchdog. VM = machine replacement (guard unit reinstall, cross-arm corroborated).

### Dec 31, 2026

| Start (evidence) | Trigger / cause | Stranded |
|---|---|---|
| 00:23:41 guard restore | VM (~00:2x) | no reconciliation record |
| 01:04:31 WD exit (journaled) → systemd restart | Main-loop block > 240 s | — |
| 01:05:40 guard restore | VM (~01:0x); supersedes the 01:04 restart | — |
| 01:21:51 WD exit (journaled) → restart | Main-loop block | — |
| ~02:28:38 guard restore (service inactive) | Preceding exit unrecorded — **unexplained exit #1** | — |
| 02:47:04 guard restore | VM (~02:4x) | — |
| 04:07:20 guard restore | VM (~04:0x) | — |
| 05:22:13 guard restore | VM (~05:2x) | — |
| 05:51:24 WD exit (journaled) → restart | Main-loop block | — |
| 06:21:39 guard restore (service inactive) | Preceding exit unrecorded — **unexplained exit #2** | — |
| 06:27:19, 06:37:58, 06:46:00, 06:59:08, 07:04:38, 07:22:56, 07:28:30 WD exits (all journaled) → restarts | Main-loop block cluster (7 trips in 61 min) | — |
| 06:31:09 guard restore | VM (~06:3x), interleaved with the cluster | — |
| 07:39:47 and 07:47:52 guard restores (service inactive) | systemd start limit tripped by the cluster; guard becomes the restarter | — |
| 07:48:22 guard restore → start completes 07:49:03 | VM (~07:48) | 3,590 rec / 3,589 shed + 7,695 orphans |
| 07:53:03 WD exit → restart 07:54:06 | Main-loop block | 1,782 shed |
| 07:58:06 WD exit → restart 07:59:08 | Main-loop block | 877 shed |
| 08:03:08 WD exit → restart 08:04:16 | Main-loop block | 3,884 shed |
| 08:05:46 guard restore (service inactive) | 08:04 process died within ~90 s; unjournaled trip or start limit — **partially unexplained** | — |
| 09:12:13 guard restore | VM (~09:1x) | — |
| 13:22:13 guard restore → start 13:23:08 | VM (~13:2x) | 9 shed |
| 13:27:08 WD exit; 13:27:24 guard restore → start 13:28:39 | Main-loop block; guard start (start-limit signature) | 3,878 rec / 3,877 shed |
| 13:32:39 WD exit → restart 13:34:04 | Main-loop block | 1,352 shed |
| restart completing 13:39:48 | WD exit, unjournaled (count gap, section 8) | 1,530 shed |
| restart completing 13:49:36 | WD exit, unjournaled | 2,088 shed |
| 13:53:37 WD exit → restart 13:55:53 | Main-loop block | 2,377 shed |
| 13:59:54 WD exit → restart 14:02:45 | Main-loop block | 2,969 rec / 2,968 shed |
| 14:06:46 WD exit → restart 14:09:21 | Main-loop block | 2,709 rec / 2,708 shed |
| 14:13:23 WD exit → restart 14:15:28 | Main-loop block | 2,923 shed |
| 17:02:13 guard restore → start 17:02:50 | VM (~17:0x) | 4 shed |
| 17:06:50 WD exit → systemd restart 17:07:06 → start 17:08:38 | Main-loop block (tripped ~4 min into the VM-restored process's life) | 4,839 shed |
| ~17:33 wedge-fix deploy (lane) → guard restore 17:33:02 | Lane deploy | — |
| 17:45:50 guard stall restart (643.5 / 647.2) → start 17:46:48 | New build stalled in startup past the 600 s bound | 1,537 rec / 1,536 shed |
| 17:59:13 guard stall restart (679.0 / 682.8) → start 18:00:39 | Same | 1,338 rec / 1,337 shed |
| ~18:05 rollback (lane) → guard restore 18:05:40 → start 18:06:25 | Lane rollback to the funnel-fix build | 28 shed |
| 18:10:25 WD exit → restart 18:13:06 | Main-loop block | 176 shed |
| 18:14:21 guard restore → start 18:15:41 | VM (~18:1x) | 1,960 shed |
| 18:19:42 WD exit → restart 18:21:55 | Main-loop block | 4,782 rec / 4,781 shed |
| restart completing 19:08:06 | Preceding exit unrecorded — **unexplained exit #3** | 101 shed |
| 19:19:53 guard restore (service inactive) | Preceding exit unrecorded — **unexplained exit #4** | — |
| 19:42:13 guard restore → start 19:43:14 | VM (~19:4x) | 24 shed |
| 20:06:20 guard restore (service inactive) | Preceding exit unrecorded — **unexplained exit #5** | — |
| 21:02:15 guard restore → start 21:05:26 | VM (~21:0x) | 13 shed |
| 21:09:57 WD exit → restart 21:12:44 | Main-loop block | 3,818 shed |
| 22:32:02 guard restore (service inactive) | Preceding exit unrecorded — **unexplained exit #6** | — |
| 22:47:12 guard restore → start 22:48:24 | VM (~22:4x) | 54 rec / 53 shed |
| 23:43:53 guard restore | VM (~23:4x) | — |
| 23:59:12 guard stall restart (795.0 / 798.7) | Process frozen from its first minutes after the 23:43 start; freeze cause unrecorded (watchdog-starved class) | — |

Dec 31 day totals: 26 reconciliation starts, 48,642 claims reconciled (48,634 shed) + 7,695 orphans; 30 watchdog trips; 15 replacements; 3 stall restarts.

### Jan 1, 2027

| Start (evidence) | Trigger / cause | Stranded |
|---|---|---|
| 00:23:09 (not a restart) | First live quote sent; integrity kill the same second (venue sized 3.07 contracts vs local bound 1.43); arm halted by design | — |
| 00:27:12–00:57:12 guard ×8 | Kill latch holding; guard correctly refuses to start (`killed_no_start`) | — |
| 01:02:15–01:52:15 guard ×13 recovery starts | Kill-latch recovery by design; each start runs the recovery sweep (same unresolved breach) and exits | — |
| 01:55:41 guard restore (unit install) | Step 0 lane restart on the corrected bound (tip 2d29281); unit reinstall confounded with a possible replacement in the same minutes | — |
| 02:27 guard restore | VM (~02:2x) | — |
| 04:07 guard restore → start 04:10:42 | VM (~04:0x) | 3 shed |
| 04:24:40 TIMING deploy (lane) | Lane restart; NRestarts reset | — |
| 04:33:22 WD exit (lane-timestamped; stack in component-index scan; box load ~9) → systemd restart | Main-loop block | 0 recorded |
| 04:46:02 WD exit (same) → restart 04:46:17; instance then ran clean | Main-loop block | 0 recorded |
| 06:14:08, 06:15:44 failed starts | GCP secret fetch timeouts at startup (`credentials_failed`) | — |
| 06:52:25 guard restore (service inactive) | Ends the credential episode (start-limit involvement inferred) | — |
| 07:02:43 guard restore | VM (07:01Z, shadow-lane observed) | — |
| 07:17:44, 07:22:46 guard restores (service inactive) | Post-replacement process exited twice; the Step 0 build carries exactly 2 stderr trips — watchdog episode with start-limit involvement (inferred) | — |
| 08:22:39 guard restore → start 08:24:08 | VM (08:21Z, observed) | 480 shed |
| 09:47:39 guard restore → start 09:49:00 | VM (~09:4x) | 1 rec / 0 shed |
| 11:02:40 guard restore | VM (~11:0x) | — |
| 12:22:39 guard restore → start 12:23:56 | VM (~12:2x) | 26 shed |
| 14:37:40 guard restore | VM (~14:3x) | — |
| 14:50:01 WS2 deploy (lane) → start 14:51:25 | Lane restart; first hour verified clean by the deploy lane (no WD exits, NRestarts 0) | 7 shed |
| TIMING-build trips ×18 more (stderr, untimestamped) between 04:24 and 14:50 | Main-loop blocks; starts mostly stranded 0 (thin daytime flow) — placed in aggregate only | — |
| Combined-build trips ×5 (stderr, untimestamped) between 14:50 and ~01:20 Jan 2 | Main-loop blocks; two are the likely causes of the 18:03:55 and 22:49:08 unguarded starts below | — |
| ~18:03:55 warmup-only start | systemd restart after an unrecorded exit — **unexplained exit #7** (WD candidate) | 0 recorded |
| 18:47:39 guard restore | VM (~18:4x) | — |
| 20:27:39 guard restore → warmup 20:28:02 | VM (~20:2x) | — |
| 21:44:06 guard restore → warmup 21:44:24 → start 21:45:04 | VM (~21:4x) | 32 shed |
| 22:14:05 guard restore (service inactive) → warmup 22:14:29 → start 22:17:15 | Preceding exit unrecorded — **unexplained exit #8** | 10 shed |
| ~22:49:08 warmup-only start → start completes 22:50:26 | systemd restart after an unrecorded exit — **unexplained exit #9** (WD candidate) | 3 shed |
| 23:07:39 guard restore → warmup 23:08:02 | VM (~23:0x) | — |

Jan 1 day totals: 8 reconciliation starts, 562 claims reconciled; 31 watchdog trips (Step 0 build 2, TIMING build 20, combined build 5, canary build 4 falling late); 14 replacements; 13 by-design kill-recovery starts; 0 stall restarts.

### Jan 2, 2027 (to 03:30Z) — see section 6 for the narrated canary sequence

| Start (evidence) | Trigger / cause | Stranded |
|---|---|---|
| 00:32:40 guard restore → warmup 00:33:14 → start 00:34:46 | VM (~00:3x) | 21 rec / 14 shed |
| warmup 01:00:46 → start 01:02:36 | Unrecorded exit (canary-build WD candidate) | 1 shed |
| warmup 01:09:54 → start 01:21:46 | Unrecorded exit (WD candidate); startup 11.8 min | 4,386 shed |
| warmup 01:23:30 (died in startup) | VM replacement ~01:23 | — |
| 01:25:49 guard restore → warmup 01:26:12 → start 01:27:22 | VM | 1,500 shed |
| warmup 01:34:34 → start 01:45:09 | Unrecorded exit (WD candidate); startup 10.6 min | 9,997 rec / 9,996 shed |
| 01:45:56 guard stall restart (610.2 / 613.3) → warmup 01:46:37 → start 01:51:16 | Stall bound fired 47 s after startup finished | 1,000 shed |
| warmup 01:56:16 → start 02:09:11 | Unrecorded exit (WD candidate); startup 12.9 min | 5,500 shed |
| 02:09:42 guard stall restart (723.2 / 728.9) → warmup 02:10:44 → start 02:13:42 | Stall bound fired 31 s after startup finished | 500 shed |
| 02:24:42 guard stall restart (772.8 / 779.1) → warmup 02:25:24 → start 02:27:32 | Post-startup freeze; watchdog starved | 1 shed |
| 02:39:41 guard stall restart (770.6 / 779.6) → warmup 02:41:01 | Post-startup freeze; watchdog starved | — |
| warmup 02:53:52 | Unrecorded exit (WD candidate) | — |
| 03:04:03 guard stall restart (636.3 / 640.9) → warmup 03:05:37 | Frozen from ~02:53 | — |
| 03:07:01 guard restore → warmup 03:07:27 | VM replacement (boot 03:05:59Z, system-verified) | — |

## 8. What remains unexplained

Nine exits have a evidenced restart but no surviving record of why the previous process died: Dec 31 ~02:28 (#1), ~06:21 (#2), ~19:0x (#3), ~19:1x (#4), ~20:0x (#5), ~22:3x (#6); Jan 1 ~18:0x (#7), ~22:1x (#8), ~22:4x (#9). Plus the Jan 2 canary-window exits at ~01:05, ~01:30, ~01:53, ~02:4x, which are counted with the canary build's 4 stderr trips as candidates rather than as unexplained, because the build-lineage count matches the number of unguarded starts in that period.

Why the record is missing, mechanically: a watchdog kill writes its journal event through the same journal whose blockage caused the kill, with a 2 s budget; on Jan 1 that write landed 0 of ~31 times. systemd's own exit records (exit code, signal, OOM) live in the system journal, which each machine replacement destroys. The guard only records what it finds (service inactive), not why it died.

Most likely cause for most of the nine: unjournaled watchdog trips. On Dec 31 the gap is proven arithmetically (30 trips by stderr/lineage vs 23 journaled = 7 unjournaled). A kernel OOM kill remains possible for any individual case and cannot be excluded on surviving evidence; memory pressure was real (section 4). No unexplained exit shows a pattern of its own (no unexplained restart *loop*): every unexplained exit is a single event sitting between explained ones, at a rate consistent with the explained watchdog cadence.

## 9. Resource pressure at the events

- Box: 1.5 shared CPUs, ~8 GB RAM. The runner shares it with the BestBook witness (~1.77 GB RSS on Jan 1 night), the SOG lane, shadow/replay lanes, and retro lanes.
- Load ~9 (on 1.5 CPUs) measured during the Jan 1 04:33/04:46 watchdog trips, attributed by the TIMING lane to other lanes' work.
- Memory available sampled by the SOG lane on Jan 1 night: mostly 0.19–1.07 GB, swap in use; at Jan 2 03:20Z, ~1.26 GB available, 391 MB swap used. No "Killed process" or MemoryError record survives anywhere; see section 8 for what that does and does not prove.
- Disk: no in-window quota or I/O crash (section 1). The state dir holds a 1.28 GB journal and an 880 MB funnel store; the scans that block the main loop grow with those stores.
- Startup cost scales with backlog: ~70 s for 1,500 claims, ~4.6 min for 1,000–4,386 in quieter moments, 10–13 min for 4,386–9,997 under night load. This is the multiplier that turns each death into the next slow start.

## 10. Fix specs (specs only; nothing here was built or deployed by this lane)

Each spec names its settling measurement, per Astra's standard for this item: a stable, representative window with attributable restart events, no unexplained restart loop, and materially lower restart-stranded counts.

**S1 — The stall guard must not be able to kill a runner that is still starting up.**
The guard's 600 s staleness bound is shorter than a loaded startup (10–13 min measured). Spec: the runner writes its status file during startup as well as in the main loop (a `state=STARTING` write, refreshed while startup reconciliation progresses), so a progressing startup never looks stale; the guard's rule stays unchanged for steady state. Fallback if the startup write is judged too invasive: raise the bound above the worst proven startup (≥ 1,500 s) and accept slower true-wedge detection, stated as the trade.
Settling measurement: across one full evening slate at Jan 1-comparable flow, zero stall restarts with the startup signature (status_age ≈ service_age); startup completion rate ≥ 95% of starts; restart-stranded claims for the slate down at least 75% from the Jan 1 slate's 22,943 on comparable arrivals; a deliberately wedged steady-state runner is still restarted within bound + one guard check (traced test case).

**S2 — Take the history-growing scans off the main loop's critical path.**
The watchdog's 61 trips concentrate in three scan families: the component-index rebuild from journal history (~22 dumps), the journal write/scan paths (~20), tape reads (~9), plus the hourly full-history conservation scan (249.6 s traced stall; its fix build efadd7f exists and is undeployed). Spec: deploy the conservation fix; make the component index incremental or persisted rather than rebuilt from journal history; bound every remaining periodic scan under the 240 s watchdog bound with progress heartbeats, or move it off the evaluating thread. (This is the same function family as Astra's endorsed F3 leg-join work; the two should be sequenced together, and per Astra no live improvement may be attributed to either while churn is unresolved.)
Settling measurement: zero watchdog trips across two consecutive full slates (the trip count is a number that exists today: 61 cumulative in stderr); main-loop iteration p99 under 60 s (a 4× margin under the bound); no hour-boundary trip clustering.

**S3 — Fix the start-limit / guard-latency interaction.**
systemd's StartLimitBurst (5 per 600 s) converts watchdog clusters and startup-failure episodes (credentials, Jan 1) into outages that last until the guard's next check, and the scheduled guard cadence is now 30 minutes. Spec: raise the start limit for this unit (unit-file change) so systemd alone absorbs exit clusters, and/or return the guard job to a 5-minute cadence. Both are Luc's calls (unit deploy; standing-job posture).
Settling measurement: in a traced exit-cluster episode, downtime per exit ≤ ~60 s with systemd restarts only; zero guard-restore starts needed outside machine replacements across one full slate.

**S4 — Machine replacements are a platform dependency: report them, and make restarts cheap.**
~32 replacements in 51.5 hours is the environment the arm lives in. No arm-side fix prevents them. Honest mitigations, with limits: (a) cut cold-start cost (spec S5) so a replacement costs minutes, not a stall loop; (b) bound restore latency (spec S3's cadence option). Limit stated plainly: if the replacement cadence holds at ~1 per 1.6 hours, the arm's design target must be "cheap to restart, quick to re-arm," not "never restarts," and any gate that assumes multi-hour uninterrupted running will keep failing for reasons outside the arm.
Settling measurement: replacement-to-deciding latency (guard restore timestamp to first post-start decision) p95 ≤ 3 minutes across one full day of replacements, at Jan 1-night backlog sizes.

**S5 — Startup reconciliation must not cost per-claim journal I/O.**
Startup time scales with the stranded backlog because reconciliation processes claims through the same slow journal path that blocks the main loop. Spec: strand the backlog in bulk (a single watermark advance with counts, the per-claim detail written asynchronously after the runner is deciding, or not at all where the funnel store already holds it), keeping the conservation identity exact (the reconciliation totals matched the funnel report to the claim on both slates; that property must survive).
Settling measurement: on a traced 10,000-claim backlog replay, warmup-to-first-decision ≤ 2 minutes (vs 10.6 min measured live for 9,997), with reconciliation totals still exact against the funnel store.

**S6 — Exit records must not ride the resource whose failure they record.**
The watchdog's journal event landed 23 of 61 times, and 0 of ~31 on Jan 1; systemd's records die with each replacement. Spec: the watchdog writes its exit record synchronously to a small append-only file in the state dir (which survives replacements) before exiting, carrying timestamp, bound, stalled duration, and the blocking frame; the guard appends the service's exit status (from `systemctl show`) to its own log whenever it finds the service inactive.
Settling measurement: on the next 20 watchdog trips, ≥ 19 carry a timestamped exit record; unexplained exits per slate fall to 0–1, each individually accounted.

## 11. What this means for the Jan 2 gate

- The canary read is still owed. The $25 send has never happened, and this diagnosis shows the blocker was stability, not the canary: Astra's build-order item 1 is the precondition for reading Branch B at all.
- F3 (leg-join) evaluation must not be read off live windows until S1/S2 land; churn at this rate makes any live before/after comparison uninterpretable, which is Astra's stated caveat.
- The Rust cutover decision is unaffected in its evidence (the replay parity stands), but a cutover restart lands in the same stall-loop risk unless S1 is in place first: the cutover's own startup would face the same 600 s bound with a cold journal.
- Nothing in this report changes the frozen envelope, the Jan 17 stop, or the Jan 20 bar. Money state is unchanged by this lane: 0 fills, $0 automated realized, realized $2.20 all-time (Luc's manual trades).

## Appendix: source inventory for re-checking

- Guard semantics read from s2_service_guard.py in full (combined tree): stall restart requires status_age > 600 s AND service_age > 600 s; `unit_installed` fires when the unit file is missing or byte-drifted from the canonical copy in the state dir; the guard never signals the runner directly; the deliberate-pause marker suppresses starts but not unit installs; kill-latch starts exist so the runner can run its startup kill-recovery sweep.
- Unit: Restart=on-failure, RestartSec=15, StartLimitBurst=5 per 600 s, TimeoutStopSec=120, KillMode=control-group (ops-226-runner.service in the state dir).
- Watchdog: s2_runner.py `_LivenessWatchdog`, bound 240 s (S2_LIVENESS_BOUND_S), faulthandler dump to stderr, best-effort journal event with a 2 s join, then os._exit(1).
- Extraction scratch retained at /tmp/markers.txt (runner.log markers + guard events), /tmp/watchdog_events.txt (the 23 journaled trips), /tmp/parse_watchdog.py (dump parser).
