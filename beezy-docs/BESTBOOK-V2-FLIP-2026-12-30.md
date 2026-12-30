# BestBook v2 recorder flip, Dec 30, 2026 (OPS-235)

Luc's decision (Dec 30, 2026, 11:13 AM CT): "Flip the recorder to
v2 now, fallback script stays armed."

## Verdict

FLIPPED. The BestBook stream recorder of record is now the v2
recorder (bestbook_recorder_v2.py under run_bestbook_v2.sh), the
v1 recorder is stopped, the fleet registry's bestbook-recorder
entry points at v2, and the production follower crossed from the
v1 series to the v2 series (pos LIVE2) inside one segment roll
interval with the tape head at about one second throughout the
post-flip watch. The fallback to v1 was not needed; it is armed
and proven (below). One attempt, no retry required.

## Gate evidence (verified before the flip, not assumed)

- Parity: BESTBOOK-V2-STREAM-CUTOVER-2026-12-27.md and the
  OPS-235 registry row. V1 regression byte-identical through the
  dual-shape witness (seg8474: 204,619 all-league rows, 82,001
  NBA rows, cmp clean). Cross-format replay of the Dec 27 shadow
  window: 519,010 common keys, zero genuine probability
  divergences in the classified sample (300/300 beyond-tolerance
  keys were post-cutoff v1 price changes); traced keys show both
  feeds carrying identical updates and removals within ~100 ms.
  Derivation accuracy on 812,945 sampled exchange prices:
  american exact on 99.35%, off by exactly 1 on 0.65%, never
  more; decimal exactly 1/prob.
- Live shadow: the production v2 recorder file ran 20 minutes
  against the live feed Dec 28 (04:32-04:52Z), live=true
  throughout, heartbeats every 15 s with the full books map,
  bank replayed through the witness with zero parse skips.
- Flip precondition (follower catch-up closed): met Dec 29
  (witness catch-up complete ~17:57Z, seg_lag 0) and re-verified
  live at flip time: follower pos LIVE on the newest v1 segment
  (seg9459), heartbeat fresh, records advancing.
- Consumers: the Rust witness is dual-shape in production (reads
  the v1 and v2 series natively, in order), the OPS-62 INV-11
  coverage guard is series-aware, and the supervisor's caught-up
  test accepts LIVE2. The heartbeat build of the follower
  (FOLLOWER-RESUME-FIX-2026-12-30.md) was deployed and proven in
  production before this flip ran.

## Coordination with the follower lane

The flip was staged first and held while the follower
heartbeat/redeploy lane ran its verification watches. The lane's
report landed 19:09Z with window 2 (the production store-resume
verification) still sampling; execution waited until the
window-2 results were filled into the report at 19:35Z and the
parent declared the lane complete. The follower unit was never
restarted by this lane. (The lane's read-only prod_sampler
process was still resident when the window opened; it only reads
state and tape and did not interact with the flip.)

## Fallback: armed and proven before the flip

- live/fallback_to_v1_recorder.sh passes bash -n; its mechanism
  (stop v2, restore the registry entry, reset the witness to the
  v1 tail, restart both) matches the current estate.
- The backup the fallback restores from did not exist yet, so
  the flip created it as its first action, per the cutover
  procedure: fleet/registry.json.bak-ops235, verified by parse
  to hold the v1 entry (launch run_bestbook.sh, pattern
  bestbook_recorder.py, proof bestbook_feed_health.log) before
  anything was stopped.
- The witness unit the fallback restarts (ops-232-witness) is
  the live production unit. Fallback not executed; it remains
  armed on the same terms.

## The flip (all times UTC, Dec 30, 2026)

- 19:36:29 preconditions re-checked in the flip script: v1
  health tail live=true (19:36:02Z stats), follower pos LIVE /
  seg9459, heartbeat poll 943 fresh. Registry backup taken and
  verified (above).
- 19:36:34 v1 recorder stopped (run_bestbook.sh supervisor
  killed first, then the bestbook_recorder.py child; both
  confirmed gone, no SIGKILL needed).
- 19:36:34 v2 supervisor started the registry way
  (cd bestbook-eval && setsid nohup bash run_bestbook_v2.sh).
  v2 recorder process (pid 8193) up by 19:36:42.
- 19:36:37 fleet registry bestbook-recorder entry repointed:
  launch run_bestbook_v2.sh, match pattern
  bestbook_recorder_v2.py, proof path
  bestbook_feed_health_v2.log.
- 19:36:42 watchdog-race check: no v1 process reappeared; none
  did at any later sample either.
- v2 recorder connect: live_flag_init live=true 19:36:40,
  league snapshots complete by ~19:36:48, first heartbeat with
  the books map inside 15 s. Stream-side gap between the v1
  stop (19:36:34) and v2 live (19:36:40): about 6 seconds.
- INV-01: the v2 segment high-water mark initialized at
  integrity-layer/state/recorder_seg_hwm_v2.json (hwm_index 0,
  updated at the first roll, 19:43:36).

## Continuity proof

Follower records (state.json), monotonic across the flip with no
rewind: 4,452,001 at 19:36:28 (v1 LIVE, seg9459) -> 4,452,007 at
19:36:49 (v1 tail fully folded, at_eof=true) -> 4,452,757 at
19:39:26 (LIVE2, v2 tail) -> 4,454,797 at 19:55:53 ->
4,454,913 at 19:56:49 (by then positioned inside v2 segment
bestbook_stream2_seg000001.jsonl, having crossed the first v2
roll as well). The follower-side crossover completed within
about 3 minutes of the v1 stop, inside the one-segment gap
budget (the v1 segment roll interval at flip time was ~3.3
minutes); no unfolded gap was taken by design or otherwise.

Post-flip watch, 17 samples at 60 s, 19:39:52 to 19:55:53:

- Tape head age (the S2 runner's read path, the emitted
  bestbook_books.jsonl): median 0.93 s, max 1.11 s across all
  samples.
- Follower: pos LIVE2 in every sample, heartbeat polls strictly
  increasing 1023 -> 1503, at_eof false in every sample,
  emitted rows 5,080,009 -> 6,330,283.
- v2 recorder: supervisor and recorder alive in every sample,
  live=true in every heartbeat, heartbeat age max 13.7 s
  against the 15 s cadence, zero error/exception/traceback
  lines in bestbook_recorder_v2.log, health log kinds for the
  window: 76 heartbeats, 19 stats, 1 segment roll, zero
  disconnects.
- v2 segment cadence: first segment
  (bestbook_stream2_seg000000.jsonl.gz) rolled at 19:43:36,
  about 7 minutes after connect (the first segment carries the
  connect snapshots); the live tail was ~200 MB at watch end
  with seg000001 open.
- Books on the emitted tape during the watch: 30 books,
  including PropBuilder, a v2-only book, present from the first
  crossover sample. Circa rows were not observed in the 1 MB
  tail samples taken; that is a sampling note, not an absence
  finding (Circa carried 345 board keys in the Dec 28 shadow).
- Final snapshot 19:56:49: v2 uptime 1204 s, live=true, 2,889
  msgs banked; follower poll 1531, records_last_poll 4.

Coverage guard note, stated honestly: the OPS-62 witness
coverage guard's state file (integrity-layer/state/
witness_coverage_guard_state.json) was last written 10:58Z,
before the flip, with all INV-11 legs at zero consecutive trips;
no post-flip guard run occurred inside the watch window, so no
fresh guard verdict is claimed. The guard is series-aware
(Dec 27 lane) and its next run measures the v2 series.

## What is left in place

- v2 is the recorder of record; the registry owns it (the fleet
  watchdog's proof is now the v2 health log).
- The v1 series stays on disk, frozen at seg9459's tail, as the
  fallback's re-entry point; the v1 recorder can be relaunched
  by the fallback script at any time.
- BESTBOOK_V2_DONE does not exist (the v2 supervisor removes it
  at start and writes it only on a clean stop).
- The S2 runner, the broker, and all Kalshi state were not
  touched.
