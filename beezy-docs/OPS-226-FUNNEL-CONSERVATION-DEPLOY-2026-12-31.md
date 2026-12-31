# OPS-226 funnel-conservation fix deploy — Dec 31, 2026

Deploy lane for the S2 funnel-conservation fix (branch
`beezy-ops/ops-226-wedge-fix`, tip `efadd7f9d81124636b6976db34386531833a4bc1`,
on top of the combined fix `2c059ab`), ordered by Luc Dec 31, 2026,
1:48 PM CT ("Deploy the funnel-conservation fix after this one
verifies"). The order's condition was honored: this deploy started
only after the combined-fix deploy verified good. Build and proof
record: ~/workspace/beezy/OPS-226-FUNNEL-CONSERVATION-STALL-2026-12-31.md.
Gate record: ~/workspace/beezy/OPS-226-COMBINED-FIX-DEPLOY-2026-12-31.md.

**Bottom line: the funnel-conservation fix is deployed and its
mechanism is proven live. The arm is live on `efadd7f`, deciding
continuously, and the 22:00Z hourly conservation event — the first on
this build — landed 2 seconds after the hour boundary and closed
exactly (received_unique 272,664, discrepancy 0, orphan_outcomes 0),
served from the running counters in about 3 ms instead of the old
37.8-75.5 s full-history join. No rollback: decisions never stopped
being verified on the new build. The verification window was NOT
clean, and this report does not dress it up: a machine replacement at
~20:59Z killed the first efadd7f process minutes before the 21:00Z
boundary, the guard restored the arm unaided on the surviving
efadd7f checkout, and the first post-replacement start took one
liveness watchdog exit in its first CLV sweep (s2_clv.py
`open_print_legs` — code this deploy does not touch; s2_runner.py is
byte-identical between `2c059ab` and `efadd7f`) before the next start
reached RUNNING and settled. Watchdog exits: 30 at deploy, 31 at
window end, the single rise traced to that cold-start CLV sweep.
The $5 canary is still unspent, quotes_sent 0, executions 0,
fills 0, realized $2.20.**

## Step 0 — the gate (combined fix verified good before anything was touched)

The combined-fix deploy report was polled from 19:49Z until it landed
at 20:04Z, and the live state was checked alongside it. Per that
report: `2c059ab` deployed 19:19:53Z, held a 45-minute verification
window with zero new watchdog exits (30 throughout), survived a
machine replacement mid-window (guard restored unaided 19:42:13Z,
windowed reconcile of 24 claims, orphan_claims 0, first RUNNING
~143 s on a cold machine), the decisions counter matched a real
COUNT(*) exactly (650,558 = 650,558), and the 20:00:39Z funnel
conservation event closed with discrepancy 0. No rollback. My own
live checks agreed: worktree HEAD `2c059ab`, process RUNNING and
armed, decisions_total climbing (649,927 pre-deploy → 653,147 at
20:04:23Z), watchdog exits flat at 30. Gate passed at ~20:05Z.

## Pre-deploy baseline (Dec 31, 2026, ~20:06Z, on `2c059ab`)

- Service MainPID 2842, started 19:42:13Z (the post-replacement
  start), NRestarts 0, active/running.
- runner_status.json: state RUNNING, armed, killed false,
  decisions_total 653,170, quotes_sent 0, executions 0.
- Liveness watchdog exits in runner_error.log: 30.
- Last funnel conservation event, 20:00:39Z, closed exactly:
  received_unique 239,857 = shed_stale 196,720 + evicted_deleted
  15,191 + fast_abstained 27,209 + decided 737 + in_flight 0;
  discrepancy 0, orphan_outcomes 0.
- Pre-checks all passed: kalshi-rate-broker.service active and its
  socket accepted a direct connection; kill latch read the guard's
  way (`health_check.read_kill_state` on the live journal):
  (False, None), untripped; canary marker `canary_5usd.active`
  present; live worktree carried exactly the same 15 pre-existing
  unrelated deletions as before the prior deploys.

## Deploy (20:06Z)

- 20:06:04Z baseline read; service stopped, deactivated cleanly
  (MainPID 0).
- `git checkout --detach efadd7f9d81124636b6976db34386531833a4bc1`
  in the live worktree ~/workspace/mlb-betting-mak02-participation.
  HEAD verified at exactly that tip; working-tree status identical
  to pre-deploy (same 15 deletions, nothing else).
- Deployed files verified by sha256 against the wedge worktree
  (~/workspace/mlb-betting-ops226-wedge), all MATCH: journal.py
  cb8ee467d9b9b0defb6598606846e001b5513111e3f719be9f71f4bb7e793ca5,
  manifest.json 8fdc02f6ab902c5f9d53656e0cf210f72fc280fc3a9587caa1f739ddf33f891a,
  s2_runner.py 92e3bb55aca234a5b1c90b68957e8c9f364e3d6ebf06313d8b9bd93a5647a670
  (unchanged from `2c059ab`, as the fix's delta requires: journal.py
  + manifest.json only, plus a new test file that is not a runtime
  file).
- Restart through the guard: `s2_service_guard.py --ensure` ->
  service_guard_restored {actions: ["service_started"]}, exit 0;
  service active 20:06:20Z, MainPID 8015, NRestarts 0.
- Frozen terms untouched: no pricing, caps, anchors, split policy,
  or intake changes; S2_INTAKE_MODE stayed python_direct; shard
  cash untouched.

## First start on the new build (20:06-20:10Z)

- Startup status written 20:06:26Z (mode armed, killed false);
  venue reads healthy (one absorbed 429); funnel writes flowing by
  20:08:37Z.
- The windowed reconciliation completed at 20:07:18Z
  (`funnel_reconciled_through_ts` = 1798747638.6, ~58 s after
  process start — the cold-start fix's steady state, as proven).
- First RUNNING status by ~20:08:5xZ with decisions_total 653,198
  and climbing.
- The conservation counters were seeded and live in the journal
  meta on this start, verified read-only at ~20:10Z:
  `funnel_conservation_counters` = claims 244,900, joined 244,656
  (shed_stale 200,817 + evicted_deleted 15,567 + fast_abstained
  27,527 + decided 745), orphans 0, in_flight 244 — closing exactly
  by construction, and maintained inside the same transactions as
  the funnel writes themselves.

## Verification window, part 1 — steady running (20:06-20:59Z)

- 53 minutes on MainPID 8015 with zero new watchdog exits (30 at
  every sample). decisions_total climbed continuously:
  653,170 (baseline) → 653,198 → 654,670 (20:56:45Z sample).
- Status ages cycled 10-97 s with one 215 s sample at 20:14:25Z
  that recovered by the next sample; never near the guard's 600 s
  bound.
- No conservation event fell inside this stretch: the next hourly
  boundary was 21:00Z.

## The machine replacement and the cold restart (20:59-21:13Z)

- At ~20:59Z the host was replaced (uptime 1 min at 21:00:07Z).
  The efadd7f process died with the machine minutes before the
  21:00Z conservation boundary; no watchdog exit was recorded for
  the death itself. The /tmp monitor watching the window was wiped
  with the machine; monitoring resumed from the workspace.
- The guard reinstalled the unit and restarted the service unaided
  at 21:02:15Z (service_guard_restored {unit_installed,
  service_started}) on the surviving `efadd7f` checkout — file
  hashes re-verified after the replacement: journal.py and
  manifest.json still exactly the efadd7f values above.
- Start 1 after the replacement (MainPID 2539, 21:02:15Z):
  windowed reconciliation completed 21:04:03Z (watermark set;
  event at 21:06:06Z: reconciled 13, shed 13, orphan_claims 0),
  decisions counter continuous (meta 654,699 at 21:03:55Z, no
  reset). The start then died by liveness watchdog exit #31: the
  faulthandler dump in runner_error.log catches the main thread at
  s2_clv.py:680 `open_print_legs`, called from s2_runner.py:2980
  `clv_sweep` inside `run_s2_loop`, stalled 242.6 s. That path is
  in none of the three fixes: the conservation delta is
  journal.py-only, and s2_runner.py / s2_clv.py are byte-identical
  across `0d290bb`, `2c059ab`, and `efadd7f`. It is the same
  cold-start class the earlier lanes kept exposing — on a fully
  cold machine with a prime-time backlog, the first CLV sweep is
  now the slowest startup phase in the loop.
- Start 2 (MainPID 3758, systemd restart 21:10:13Z, NRestarts 1):
  intake flowing by 21:13:5xZ, first RUNNING status 21:13:02Z
  with decisions_total 655,122. Its first loop iterations ran
  slowly (status writes at 21:13:02Z and 21:20:01Z, ~7 min apart,
  while the counter kept climbing — the main thread was beating
  the liveness watchdog but iterating slowly against the backlog);
  cadence then tightened steadily: status ages 190 s → 60 s →
  45 s → 10 s between 21:28Z and 21:37Z, and 8-67 s thereafter.

## Verification window, part 2 — the hourly conservation event (to 22:00Z)

- Watchdog exits flat at 31 from 21:10Z through the end of the
  window (50 minutes, including the event below). No guard
  stall-restart fired at any point after the deploy.
- decisions_total climbed throughout: 655,122 (first RUNNING) →
  656,236 in the 22:00:28Z status read; meta counter 656,251.
- **The 22:00Z `s2_funnel_conservation` event — the first hourly
  conservation event on the efadd7f build — landed at 22:00:02Z,
  2 seconds after the hour boundary:** received_unique 272,664 =
  shed_stale 225,581 + evicted_deleted 15,992 + fast_abstained
  30,275 + decided 816 + in_flight 0; discrepancy 0,
  orphan_outcomes 0. On the pre-fix code this call measured
  37.8-75.5 s cold (2.3-3.2 s warm) on a copy of the live state
  and was the stall that produced watchdog exit #30; on this
  build the check's work is a single meta read — measured
  read-only against the live journal at 22:00:28Z at 2.8 ms —
  and no status gap opened around the boundary (status ages
  18 s / 67 s / 29 s across it).
- Counter agreement, read-only at 22:00:28Z:
  `funnel_conservation_counters` = claims 272,682, joined
  272,679 (shed_stale 225,581 + evicted_deleted 15,992 +
  fast_abstained 30,288 + decided 818), orphans 0, in_flight 3 —
  ahead of the 22:00:02Z event by exactly the 26 seconds of
  funnel writes in between (+18 claims, +13 fast_abstained,
  +2 decided, in_flight 0 → 3), same source, closing exactly.

## Rollback decision

Not triggered, and not taken. The rollback rule fires on 30+
minutes with no verified decisions on the new build; decisions
were verified on efadd7f from ~3 minutes after the deploy start
and never stopped climbing afterward (653,170 → 656,251 across
the window, continuous across both restarts with no counter
reset). The one watchdog exit is traced to a code path this
deploy does not change, on a start the machine replacement
forced; rolling back to `2c059ab` would have restarted onto the
same cold machine with the same CLV sweep and lost the
conservation fix for no traced benefit.

## State at the end of the window (22:00:28Z)

- Service active on `efadd7f`, MainPID 3758, NRestarts 1, state
  RUNNING, armed, killed false, decisions_total 656,236 and
  climbing, status age 29 s.
- Watchdog exits 31 total (30 pre-deploy + 1 cold-start CLV
  sweep exit after the machine replacement).
- Money state unchanged throughout: quotes_sent 0, executions 0,
  $5 canary unspent, fills 0, realized $2.20.

## What this means and what is Luc's

- All three history-proportional stalls found today are now fixed
  live: the journal flush wedge (chunked), the startup path
  (counter + windowed reconciliation), and the hourly conservation
  check (running counters). The conservation check's cost no
  longer grows with funnel history.
- The next exposed cold-start phase is the first CLV sweep
  (`open_print_legs`) after a machine replacement: it cost one
  watchdog exit tonight on a cold machine under a prime-time
  backlog. It self-recovered (systemd restart, next start
  settled), and it exists identically on the prior builds — but
  if replacements keep landing near slate peaks it will keep
  costing the first minutes after each one. Whether to spend a
  fix lane on it is Luc's call; nothing about it blocks the
  Jan 2, 2027 06:00Z Active-Slate Plumbing & Canary Gate, which
  now reads on the efadd7f build with all three fixes live.
