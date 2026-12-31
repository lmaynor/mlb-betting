# OPS-226 wedge fix deploy attempt and rollback — Dec 31, 2026

Deploy lane for the S2 wedge fix (branch `beezy-ops/ops-226-wedge-fix`, tip
`4a6e0e8ebe9ce2554c85eba20651141899256a26`), ordered by Luc Dec 31, 2026,
11:31 AM CT ("Deploy the wedge fix now"). Build and proof record:
~/workspace/beezy/OPS-226-WEDGE-FIX-2026-12-31.md. Wedge evidence on the
prior build: ~/workspace/beezy/OPS-226-POST-DEPLOY-CHECK-2026-12-31.md.

**Bottom line: the deploy was executed cleanly, but the wedge fix did NOT
hold live. Its first two starts stalled in the startup phase and were
stall-restarted by the service guard; no decision was ever verified from
the new build. At 30+ minutes with no decisions, the arm was rolled back
to the funnel-fix tip `0d290bb` under the deploy brief's standing rollback
condition. The arm is live on `0d290bb` now, arming and reconciling
cleanly, with that build's known watchdog-exit cadence continuing. The $5
canary is still unspent, no quote was sent on either build during the
window, fills remain 0, realized remains $2.20.**

## Pre-deploy baseline (Dec 31, 2026, ~17:32Z)

- Live tip `0d290bb`; service MainPID 2416, started 17:07:06Z, NRestarts 1,
  active/running.
- Liveness watchdog exits in runner_error.log: 27.
- runner_status.json: mode armed, killed false, decisions_total 642,463,
  quotes_sent 0, executions 0.
- Last funnel conservation event, 17:00:21Z, closed exactly:
  received_unique 143,790 = shed_stale 118,212 + evicted_deleted 11,395 +
  fast_abstained 13,533 + decided 623 + in_flight 27; discrepancy 0,
  orphan_outcomes 0.
- Pre-checks all passed: kalshi-rate-broker.service active and its socket
  accepted a direct connection; kill latch read the guard's way
  (`health_check.read_kill_state` on the live journal): (False, None),
  untripped; canary marker `canary_5usd.active` present; live worktree
  carried exactly the same 15 pre-existing unrelated deletions recorded
  before the funnel-fix deploy.

## Deploy (17:32-17:33Z)

- 17:32:49Z service stopped; deactivated cleanly 17:32:55Z.
- `git checkout --detach 4a6e0e8ebe9ce2554c85eba20651141899256a26` in the
  live worktree ~/workspace/mlb-betting-mak02-participation. HEAD verified
  at exactly that tip; working-tree status byte-identical to pre-deploy
  (same 15 deletions, nothing else changed).
- Deployed files verified by sha256 against the wedge worktree, all MATCH:
  journal.py d450e35b46a0e1770209cf4759dc71414cf350c84dd2bdbfc32c9ee68c45568c,
  s2_runner.py f340e0c66adc21d25fcc643e0b43c71331106a496893b04f7986acf28202a149,
  manifest.json 231ec8a4c2e914e929bb2ccb8e6b27807fdd159528512ba1552eef4ab4e49f5b.
- Restart through the guard: `s2_service_guard.py --ensure` ->
  service_guard_restored {actions: ["service_started"]}, exit 0; service
  active 17:33:02Z, MainPID 6628, NRestarts 0.
- Frozen terms untouched: no pricing, caps, anchors, split policy, or
  intake changes; S2_INTAKE_MODE stayed python_direct; shard cash
  untouched.

## What happened on the wedge build (17:33-18:05Z)

The failure signature is NOT the 240 s main-loop watchdog wedge the fix
targeted. The liveness watchdog exit count never rose on the new build
(27 throughout). Both of the first two starts stalled in the STARTUP
phase, past the service guard's separate 600 s status-staleness bound:

- Start 1 (MainPID 6628, 17:33:02Z): startup status written 17:33:06Z
  (mode armed, killed false); venue reads healthy (one absorbed 429, then
  read_balance 200 and read_account_limits 200 by 17:33:49Z);
  parlayapi_fallback 17:33:41Z. Then silence: no reconciliation event, no
  status update, no log lines for 12 minutes, while the process burned
  CPU (46.8% average, state D) and wrote ~841 MB (read ~295 MB) with both
  the journal and funnel WALs advancing. At 17:45:50Z the guard fired
  service_guard_stall_restart {bound_s: 600, status_age_s: 643.5}; the
  process ignored SIGTERM in disk wait and systemd SIGKILLed it.
- Start 2 (MainPID 9018, 17:45:50Z): status written 17:45:53Z;
  parlayapi_fallback 17:46:38Z; restart reconciliation completed
  17:46:48Z (reconciled 1,537, shed 1,536, decided 1, orphan_claims 0).
  Then the same stall: ~1.07 GB written in 11.5 minutes (state R/D,
  ~38-41% CPU), no status update, no log lines, no venue reads after
  17:46:48Z. Guard stall-restarted it at 17:59:13Z (status_age_s: 679).
- Start 3 (MainPID 11383, 17:59:13Z): this one did reach the main loop —
  counters at 18:04:41Z (rfqs_seen 364, ws_connects 6, stale_at_intake
  4,663, quotes_sent 0, executions 0) — but it never produced a full
  RUNNING status update, and no decision from any wedge-build process was
  ever verified (the only "decided" recorded on the build is the single
  reconciliation-resolved claim in start 2).

What the evidence does and does not settle: the stalled processes were
progressing I/O, not deadlocked (0.8-1.1 GB written per start to the
918 MB journal and 640 MB funnel stores). Which startup phase consumed
them was not identified from outside the process (no py-spy on this VM;
the runner's faulthandler only dumps on a watchdog exit, which never
fired). The fix lane's proof (suite 668 passed, replay diffs 0) exercised
the main-loop flush paths, not a cold start against the live journal and
funnel at their current size; the startup path is where this build
failed. Whether start 3 would have settled into steady deciding if left
running is unknown; it had produced no verified decision in its first
5.5 minutes, and starts 1-2 had already consumed the guard's patience
twice.

## Rollback (18:03-18:06Z)

Trigger: no verified decisions for 30+ minutes (last verified
decisions_total 642,463 at 17:32Z, on the old build) — the deploy brief's
hard-wedge condition.

- Service stopped (start 3's shutdown sweep logged 18:05:29Z).
- `git checkout --detach 0d290bb` -> HEAD
  0d290bbdbc5ffc14567de064f201e5abf2a550ae; working-tree status identical
  to pre-deploy; sha256 of journal.py (20b2d6dc...), s2_runner.py
  (424a3293...) and manifest.json (e00d7744...) match the pre-deploy live
  files exactly.
- Guard restart: service_guard_restored {service_started} 18:05:40Z,
  MainPID 13238.

## Post-rollback state (verified through 18:23Z)

- Start on `0d290bb` reconciled in 45 s (28 claims, orphan_claims 0) —
  this build's normal fast start. It later watchdog-exited (28th exit
  overall; this build's known defect) and its systemd restart reconciled
  176 claims at 18:13:06Z, orphan_claims 0.
- A VM replacement at ~18:13:30Z (uptime 1 min at 18:14:31Z) wiped the
  systemd unit; the guard reinstalled it and started the service unaided
  at 18:14:21Z (MainPID 1768) on the surviving `0d290bb` checkout; that
  start reconciled 1,960 claims at 18:15:41Z, orphan_claims 0.
- That process watchdog-exited in turn; the current process (MainPID
  3532, started ~18:20:11Z, NRestarts 1) reconciled 4,782 claims at
  18:21:55Z (shed 4,781, decided 1, orphan_claims 0). Service active on
  `0d290bb` at last check, 18:23:10Z; watchdog exits 29 total.
- Funnel accounting: the last hourly conservation event on record is the
  pre-deploy 17:00:21Z closure above (discrepancy 0, orphan_outcomes 0);
  every post-rollback reconciliation closed with orphan_claims 0. The
  next hourly conservation event on the rolled-back build lands 19:00Z.
- Money state unchanged throughout: zero sends on either build during
  the deploy window, quotes_sent 0 and executions 0 in every counters
  event, fills 0, $5 canary unspent, realized $2.20.

## What this means and what is Luc's

- The wedge fix (beezy-ops/ops-226-wedge-fix at 4a6e0e8) should NOT be
  re-deployed as-is. Before any second attempt, a lane needs to reproduce
  the startup stall against a copy of the live journal/funnel state,
  identify the phase that writes ~1 GB without logging or status
  progress, and fix it there; the fix's main-loop chunking proof stands,
  but its cold-start behavior on the live stores is now the open defect.
- The arm continues on `0d290bb`, whose in-loop wedge (240 s watchdog
  exits under post-restart backlog) remains live and unrepaired: exits
  28 and 29 landed after the rollback. The exits recover unaided
  (systemd restart + clean reconciliation each time) but interrupt
  deciding while they cycle.
- The Jan 2, 2027 06:00Z Active-Slate Plumbing & Canary Gate reads on
  this state: plumbing proven, canary unspent, and now a failed
  wedge-fix deploy on the record. No decision is taken here; the gate
  read and any re-deploy are Luc's.
