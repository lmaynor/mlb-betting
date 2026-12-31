# S2 arm liveness fixes, and the deliberate pause (OPS-226)

Date: Dec 31, 2026 (UTC). Lane: the three defects from S2-LIVE-ARM-RECOVERY-2026-12-30.md, plus Luc's two orders of Dec 30, 19:19 CT (pause the arm until the wedge is proven fixed; re-enable the runner health-check cron reconciled with the pause).

## Bottom line

All three defects are fixed. The wedge's root cause is named, fixed, and proven two ways: a replay on a real 2.0 GB tape segment (old code: one poll call of 86.5 s that never advances its offset until it returns; fixed code: 512 calls, slowest 0.753 s, same rows) and a 30-minute run of the fixed reader against the live tape across 3 segment rotations with no call over 0.753 s. The arm itself is DOWN on purpose: Luc ordered a pause at 19:19 CT, the pause marker is set, the runner is stopped, and every automatic restore path now checks the pause marker before it would start anything. The arm does not re-arm on this lane's authority. Re-arming is Luc's decision, on this proof.

Money state is unchanged throughout: realized $2.20 all-time, automated realized $0, fills 0, quotes sent 0. Final decision count 623,382. The $5 canary bound is still in force (marker canary_5usd.active untouched).

## Defect 2, stall without exit: root cause and fix

Root cause, named from the code and proven by replay: `TapeConsensus.poll()` reads the BestBook tape inside the runner's main loop, and its read helper `_read_from` had no per-call bound: it read until EOF. The tape is a firehose (about 3 MB/s, 2.0 GB segments rotating about every 10 minutes). Ingestion under this box's CPU contention runs slower than the write rate, so one poll() call chased the growing tail and never returned. The loop completed no further iterations: journal, funnel, status, and spend froze, the process burned CPU reading, venue keepalives starved into 1011 timeouts, and SIGTERM went unanswered for the full 120 s stop timeout. A rotation made it unrecoverable, because poll() restarts the new segment at offset 0. Replay on the static rotated segment bestbook_books.jsonl.20261231T011550Z.jsonl (2,143,289,201 bytes), same code path:

- Old semantics (budget off): one poll() call took 86.5 s on a static file; the read offset stayed 0 for the whole call while the process read 2,130.9 MB inside it. On the live growing file at the diagnosis lane's measured ~2 MB/s contended ingest, that call never returns at all.
- Fixed semantics: the same segment drained in 512 poll() calls, slowest call 0.702 s, 87.6 s total back-to-back (about 24.5 MB/s aggregate, roughly 8x the write rate), final offset exactly the segment size, and exactly the same 1,426,299 rows ingested. The fix changes no consensus semantics: rotation state carry-over (Dec 26) and the in-place-shrink reset are untouched; only the read is chunked.

The fix (commit 183f062): `_read_from` gains an opt-in per-call byte budget used only by poll() (4 MB, POLL_READ_BUDGET_BYTES). Startup warm-up is unbounded as before. A backlog now drains across poll() calls at the loop's 0.25 s cadence while the loop keeps iterating between calls. If the next rotation arrives first, the identity change abandons the stale remainder, which is the correct failure mode (fresh data wins).

Live-tape window, arm paused, read-only (the fixed TapeConsensus polling the live tape path at production cadence, 01:27:56Z to 01:57:56Z): 5,439 calls, 5,307,454 rows ingested, slowest call 0.753 s, zero calls over 1 s, 3 segment rotations crossed, reader lag peaked at 6,431,624 bytes (one budget plus in-flight growth) and returned to 0 after every rotation. Read against the recurrence pattern (successors wedged within about 3 minutes, always across a rotation), this window covers the trigger three times with the loop's poll step never blocking.

Liveness bound, shipped first and proven firing live before the root fix landed (commit fc4e8ec): an in-process watchdog exits the runner with code 1 when loop progress stalls past 240 s, so systemd restarts it; the service guard carries a 600 s stale-heartbeat backstop restart (its own live regression, a 60 s client timeout shorter than the 120 s wedged stop, was fixed in 3dbe6cf). Traced firing: the wedged successor process (started 00:57:17Z) tripped the watchdog at 01:04:31Z, journal event 1249446 `s2_liveness_watchdog_exit` with stalled_s=249.0, exit code 1, systemd restart began. The guard backstop fired at 00:55:16Z on the previous wedge. Commit 8edcd70 adds a faulthandler stack dump to the watchdog's trip path (the diagnosis lane's recommendation), so any future freeze names its function and line in runner_error.log instead of being inferred.

One coordination flag: the speed-build program's Step 1A.2 also edits consensus_tape.py (an index for lines_for) in its own worktree. This fix touches only _read_from and poll(). The two lines must be reconciled before either deploys over the other.

## Defect 1, no automatic restore, and the pause

What was actually wrong: the runner's service guard did have an automatic path, the `ops-226-runner-health-check` hook; its poll cadence was 30 minutes, and both Dec 31 VM replacements fell between polls. The disabled cron of the same name is the older mechanism. Fix: the hook's poll interval is now 300 s (the broker's guard hook was shortened the same way, same exposure). Automatic restore is proven on real incidents, not just mechanism: after the 01:04:45Z replacement, the guard reinstalled the runner's unit and started the service at 01:05:40Z with no human in the loop; the broker's guard hook restored the broker unaided at 22:57:06Z on Dec 30 after an earlier wipe.

The originally specified controlled stop test (stop the service, watch the guard restart it) was not run: Luc's pause order superseded it, because a test whose success is the arm restarting contradicts a deliberate pause. What was run instead is the pause-state proof below, and the restore path's positive operation is proven by the two real replacement recoveries above.

Luc's pause, and how the restore paths coexist with it (commit 8edcd70):

- The pause state is a marker file, `pause.active` in the S2 state dir, set at 01:26:47Z with `s2_service_guard.py --set-pause` (reason recorded in the marker). The runner was stopped at 01:27:13Z and has stayed down: service inactive, no process, verified repeatedly through 01:58:02Z.
- Before the guard would start anything, it checks, in order: (1) the unit file (it still reinstalls a wiped unit while paused, so a replacement during the pause loses nothing); (2) the pause marker. While the marker exists it takes no start path at all: no normal restore, no kill-recovery start, no stall restart. It alerts only if the service is somehow active while paused. A hand run of the guard against the paused state at about 01:27Z returned exit 0, printed nothing, and started nothing.
- Second line: the runner itself checks the same marker at startup, before credentials and arming, and exits 0 without arming (journal event `s2_pause_startup_exit`, status mode "paused"). A boot-time start (the unit is enabled) or a manual start therefore cannot resurrect the arm either.
- The health-check hook additionally short-circuits to silent while the marker exists (its stale-heartbeat wake fired twice at 01:30:32Z and 01:35:32Z before the short-circuit; its dedupe has never fired in the log's history, so without the short-circuit it would have woken the Ops chat every 300 s for the whole pause). Live polls at 01:42:02Z and 01:47:02Z were silent with the pause reason.
- The cron `ops-226-runner-health-check` is RE-ENABLED (30-minute interval, verified enabled), per Luc's order. Its body gained a step 0: if the pause marker exists, the run ends silently and runs no checks. Its first run under the new state, 01:43:45Z, succeeded in 6 s and reported nothing. When the pause is cleared, the cron and the hook are both live restore paths again with no further change.

Re-arm procedure (Luc's decision, not this lane's): run `s2_service_guard.py --clear-pause`, then let the next guard poll start the arm on the fixed build (or start the service directly), then verify the journal's `s2_canary_cap_applied` (per-quote cap 5.0), `s2_shard_balance` (shard 1, $300.00), and `s2_runner_start` after the start.

## Defect 3, ttl-watchdog wiped

Restored, twice. The watchdog guard hook's 00:31:20Z poll had already reinstalled it after the first replacement (the recovery report's "not installed" was stale by its own close). The 01:04:45Z replacement wiped it again; it was reinstalled at about 01:07Z via `watchdog_service_guard.py --ensure` (unit installed, service started), unit byte-identical to the canonical copy, and it is active and sweeping (PID 2302 at last check). There were no live quotes at any point, so no stale-quote exposure arose.

## Broker restore verdict

The broker's restore path is automatic in mechanism and was manual in the Dec 31 incident. Its guard hook restored it unaided at 22:57:06Z on Dec 30. In the 00:04:17Z Dec 31 incident, a lane ran its guard by hand at 00:08:05Z, ahead of the hook's next poll (the 23:57Z and 00:27:06Z polls bracket the incident; the 00:27:06Z poll found it in place and stayed silent). Worst-case automatic latency was the old 1800 s cadence; both guard hooks now poll every 300 s. The broker is active now (PID 1142) and its reads are returning 200.

## Gate statement for the speed-build shadow re-run

Not cleared by this lane. The gate needs a healthy arm plus a stable broker. The broker side holds. The wedge fix is proven offline (replay plus the 30-minute live-tape window across 3 rotations) and the liveness bound is proven firing live, but the arm is deliberately paused on Luc's order and has not run live on the fixed build. The live clean window (decisions flowing on the fixed build) still requires Luc's re-arm decision. Nothing in this report re-arms it.

## Code and records

- Commits on top of the live stopgap build 839fb09: fc4e8ec (liveness watchdog plus guard backstop), 3dbe6cf (guard timeout fix), 183f062 (poll budget root fix), 8edcd70 (deliberate pause plus watchdog stack dump). Full suite: 588 passed.
- Pushed to a new branch, beezy-ops/ops-226-liveness-fixes, tip 8edcd707b077bb2a0a6445241f943492964d5cf5, read-back verified exact. The branch name beezy-ops/ops-226-read-budget-build2 belongs to the speed-build line (remote tip 8a2db82) and was not force-updated.
- Proof artifacts: ~/workspace/beezy/s2-poll-proof/ (replay.py, live_window.py, live_window_progress.jsonl with the window_done summary).
- Open forensic detail carried from the diagnosis lane, not resolved here: a runner PID 17090 reportedly started 01:04:47Z and vanished by 01:05:39Z with its exit reason uncaptured, interleaved with the 01:04:45Z VM replacement.
