# OPS-232 Rust Witness Soak: Restart Under Supervision, 2026-12-27

## Bottom line

The overnight soak died because the machine it was running on went away, and nothing was watching to restart it. The soak is now running under the same supervision pattern as the RFQ runners: a systemd service that restarts its supervisor on failure, plus a guard check every 5 minutes that restores the service itself if a machine replacement wipes it. Liveness is proven by output, not by process listings: the comparison counter advanced continuously for over 20 minutes with zero divergence, a deliberate kill of the Rust follower was detected and the soak relaunched itself in 29 seconds, and the restarted run then caught something real: a timestamp-only divergence, now preserved in place for inspection. The soak is still running. No cutover was made; that stays Luc's call.

## Why the overnight soak died

The 2026-12-27T07:35:45Z run (bare nohup processes, no supervisor) last wrote at 07:43:49Z, with 28,561,513 bytes compared and diverged=false. All three processes (Python follower, Rust follower, differ) stopped mid-poll in the same second, at identical stream positions, with no error, traceback, or panic in any of the three logs. Three unrelated processes do not fail that way on their own; the machine under them ended. That is strong circumstantial evidence for a VM replacement, but it cannot be settled at the log level: the current VM booted 2026-12-27T11:33:44Z and the previous instance's system journal did not survive, so no kernel record of the 07:43Z ending exists. Cause stated plainly: machine-level termination, consistent with VM replacement, not proven from logs.

## Supervision now in place

All files live in ~/workspace/beezy/bestbook-witness-rs/ (the workspace survives machine replacement; /etc does not):

- `ops-232-soak.service`: systemd unit, Restart=always, runs the supervisor. Canonical copy in the project dir, installed to /etc/systemd/system/ and enabled.
- `soak_supervisor.sh`: launches a fresh shadow run via the existing run_live_shadow.sh, then checks every 30 seconds that all three member processes are alive and the differ status is fresh. A dead member or a stale differ triggers a stop of the leftovers and a fresh relaunch, logged to soak/supervisor.log. A divergence is never restarted away: it is logged and the run is left in place for inspection.
- `soak_service_guard.py --ensure`: restores the unit from the canonical copy and starts the service if a VM replacement wiped it; silent when everything is in place. Run every 5 minutes by the new cron job `ops-232-soak-guard`. Its first three runs (16:09Z, 16:14Z, 16:19Z) each verified the unit installed, byte-identical, enabled, and active, with no action needed.

## Liveness evidence (all figures re-verified against the final on-disk state)

Run 1, dir shadow/live-20261227T155624Z, launched by the supervisor at 15:56:25Z:

- 15:57:25Z: 3,047,113 bytes compared, diverged=false
- 16:06:41Z: 61,830,603 bytes compared, diverged=false
- 16:15:22Z: 119,538,378 bytes compared, diverged=false
- 16:18:56Z: 139,169,022 bytes compared, diverged=false (final state when stopped by the kill test)

Kill test: the Rust follower (pid 32827) was killed with SIGKILL at 16:18:33Z. The supervisor logged RUN_DOWN state=dead:rs at 16:19:01Z, stopped the remaining members, and launched run 2 at 16:19:02Z, 29 seconds after the kill. Output resumed in the new run.

Run 2, dir shadow/live-20261227T161901Z:

- 16:20:23Z: 3,156,736 bytes compared, diverged=false
- 16:21:33Z: 4,594,410 bytes compared, diverged=false
- 16:21:54Z: diverged=true at byte offset 4,740,839, line 7362 on both sides
- 16:22:14Z: 5,692,931 bytes compared, diverged=true held, differ still advancing

The supervisor logged DIVERGED at 16:22:02Z and did not restart, as designed. The run is still live with the divergence preserved.

One mid-window background sample (193,990,963 bytes at 16:27:32Z) could not be reconciled with either run's on-disk state and was discarded; every figure above was read back from the run directories after the fact.

## The divergence, characterized

Line 7362 is a ProphetX moneyline record (CAR at PIT, NFL, side NO, prob 0.3817). The Python and Rust lines are identical in 24 of 27 fields. The three differing fields are t, ts, and ingest_ts, all carrying the same value on each side: the Python follower stamped 16:21:43.264254, the Rust follower stamped 16:21:43.889356, 0.63 seconds later, for the same stream record. So on this record the emitted line carries each follower's own ingest stamp, and the two followers ingested it about six-tenths of a second apart. The banked-tape replay proofs never exercised this case, because on tape the stamp is already in the record. Whether this record class lacks the stamp in the stream, or live follow assigns it, is a question for the cutover decision, not something this lane adjudicates.

## OPS-233 and OPS-234 shadow state

Both are one-shot batch extractors, not standing processes, and neither is part of the soak harness; nothing about them was restarted.

- OPS-233 (cbb-closes-rs, Rust closes extractor): built and parity-proven (102,651 rows across Dec 17 and Dec 22, zero differences). No process running, none expected between runs; its parity outputs on disk are from the Dec 27 build verification (last touched 07:32Z). The daily closes job still runs the Python extractor. Not swapped.
- OPS-234 (tape-scanner-rs, Rust snapshot extractor): built and proven; its full shadow run completed Dec 27 (1,111 files, 942.0M lines, 4,593 s; shadow outputs last touched 09:05Z). No process running now. The CBB underdogs daily pipeline still runs the Python extractor. Not swapped.

## What Luc is deciding on, and what remains

The decision: whether to cut the live BestBook witness over from the Python witness to the Rust witness (OPS-232). The evidence for it: byte-identical output on the full 2.69 GB replay chain, about 0.44x the Python CPU per byte, 139 MB of clean live comparison in run 1, and supervision that now survives both process death and machine replacement. The evidence against deciding today: live byte parity is not absolute. A record class exists where the emitted line carries the follower's own ingest stamp, so two followers stamping six-tenths of a second apart produce different bytes. Before the soak can be decision-grade, someone with design authority (Luc, or Neon on his behalf) needs to rule whether the parity bar counts the ingest-stamp fields (t, ts, ingest_ts) or excludes them as follower-local metadata. With that ruling, the remaining soak is one full slate day (about 24 hours) clean under the ruled bar. One practical bound: run 1 wrote about 395 MB of tape output in 22.6 minutes, about 1.0 GB per hour or 25 GB per day, against about 59 GB of free disk, so an unbounded multi-day soak is not possible on this machine; roughly two days is the ceiling before disk pressure, and old run directories would need clearing by hand.

Report by the OPS-232 soak-restart lane, 2026-12-27. Registry row OPS-232 updated with a step note pointing here.
