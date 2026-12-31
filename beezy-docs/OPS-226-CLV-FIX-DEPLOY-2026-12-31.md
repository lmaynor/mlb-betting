# OPS-226 CLV cold-start fix deploy — Dec 31, 2026

Deploy lane for the S2 CLV cold-start fix (branch
`beezy-ops/ops-226-wedge-fix`, tip
`9b6792dac33de32e3a0e93d074dab3318fa86515`, on top of the live
funnel-conservation build `efadd7f`), ordered by Luc Dec 31, 2026,
4:29 PM CT ("Deploy the CLV fix now"). Build and proof record:
~/workspace/beezy/OPS-226-CLV-COLD-START-FIX-2026-12-31.md. The delta
is only the CLV fix: two indexes in the CLV store schema
(`ix_clv_prints_state_closed` on clv_prints(state, closed),
`ix_clv_prints_filled_state` on clv_prints(filled, state)),
`open_print_legs` rewritten to drive from the prints side with legs
probed by primary key, and the manifest.json re-freeze. No watermark,
no windowing, no CLV number changes.

**Bottom line: the CLV fix is deployed and verified live. The arm is
live on `9b6792d`, deciding continuously, and the verification window
delivered the exact test this fix exists for: a genuine machine
replacement at 22:45:29Z killed the first new-build process, the
guard restored the arm unaided on the surviving `9b6792d` checkout,
and the cold start reached RUNNING in about 85 seconds with zero
watchdog exits — where the pre-fix code took a 242.6 s CLV-sweep
watchdog exit in the identical situation on Dec 31 (exit #31) and
the combined-fix build needed about 143 s. Watchdog exits: 31 at
deploy, 31 at every sample, 31 at window end. The 23:00Z hourly
funnel conservation event closed with discrepancy 0. The live
`open_print_legs` read, timed read-only against the live store,
costs 0.0-0.5 ms via the new index, against 24.23 s cold in the
pre-fix reproduction. No rollback: decisions were verified on the
new build about 2 minutes after process start and never stopped
climbing. The $5 canary is still unspent, quotes_sent 0,
executions 0, fills 0, realized $2.20.**

## Pre-deploy baseline (Dec 31, 2026, ~22:31Z, on `efadd7f`)

- Service MainPID 3758, started 21:10:13Z (the post-replacement
  start from the funnel-conservation deploy window), NRestarts 1,
  active/running.
- runner_status.json: state RUNNING, armed, killed false,
  decisions_total 656,726, quotes_sent 0, executions 0, CLV block
  present with halt_tripped false.
- Liveness watchdog exits in runner_error.log: 31.
- Pre-checks all passed: kalshi-rate-broker.service active and its
  socket accepted a direct connection; kill latch read the guard's
  way (`health_check.read_kill_state` on the live journal):
  (False, None), untripped; canary marker `canary_5usd.active`
  present; live worktree HEAD `efadd7f` carrying exactly the same
  15 pre-existing unrelated deletions as before the prior deploys.

## Deploy (22:31-22:32Z)

- 22:31:23Z service stopped, deactivated cleanly (MainPID 0).
- `git checkout --detach 9b6792dac33de32e3a0e93d074dab3318fa86515`
  in the live worktree ~/workspace/mlb-betting-mak02-participation.
  HEAD verified at exactly that tip; working-tree status identical
  to pre-deploy (same 15 deletions, nothing else).
- Deployed files verified by sha256 against the wedge worktree
  (~/workspace/mlb-betting-ops226-wedge), all MATCH: s2_clv.py
  510ede22bd178a1dcd97df51a046fa852d27cbc2d5d660c8fe08167e21e1d811,
  manifest.json
  97461c0d0dc0e21e5ef515461605fa84148eed8b8d9d71a3315cf37dc6145398.
  journal.py cb8ee467d9b9b0defb6598606846e001b5513111e3f719be9f71f4bb7e793ca5
  and s2_runner.py
  92e3bb55aca234a5b1c90b68957e8c9f364e3d6ebf06313d8b9bd93a5647a670
  unchanged from `efadd7f`, as the fix's delta requires (the branch
  also adds one test file; it is not a runtime file).
- Restart through the guard: `s2_service_guard.py --ensure` ->
  service_guard_restored {actions: ["service_started"]}, exit 0;
  service active 22:32:02Z, MainPID 18030, NRestarts 0.
- Frozen terms untouched: no pricing, caps, anchors, split policy,
  or intake changes; S2_INTAKE_MODE stayed python_direct; shard
  cash untouched.

## First start on the new build (22:32-22:45Z)

- Both new indexes were present in the live CLV store on this start
  (the one-time ~2.65 s index build inside the store open, as
  proven): `ix_clv_prints_state_closed` and
  `ix_clv_prints_filled_state` confirmed by read-only inspection.
- The windowed reconciliation completed at 22:33:24Z (journal meta
  `funnel_reconciled_through_ts` = 1798756404.83, ~82 s after
  process start).
- First RUNNING status at 22:34:08Z, about 126 s after process
  start, inside the expected envelope; the status file wrote
  startup payloads from the first seconds and never went silent.
- decisions_total: 656,726 (baseline) -> 657,021 in the journal
  meta minutes after the start, climbing with no counter reset.
- **Live CLV sweep cost, measured read-only against the live
  store:** the exact `open_print_legs` query from the deployed
  code plans as SEARCH clv_prints USING INDEX
  ix_clv_prints_state_closed with legs probed by their primary-key
  index (no legs scan), and timed 0.5 / 0.0 / 0.0 ms returning
  0 rows — the true live state (41,882 prints, 240,314 legs, zero
  unclosed VALID prints). The pre-fix form of this read cost
  24.23 s cold on the copied store and was the statement caught at
  242.6 s in the Dec 31 live stall. Status ages through this
  stretch cycled 8-61 s; no CLV-related stall in the logs, the CLV
  block present in every status with halt_tripped false, and no
  new CLV-path errors.

## The machine replacement and the cold restart (22:45-22:50Z)

- At 22:45:29Z the host was replaced (boot time). The `9b6792d`
  process (MainPID 18030) died with the machine; no watchdog exit
  was recorded for the death itself. (The sampling monitor this
  lane was running died with the old host; its partial log is at
  ~/workspace/beezy/ops226-clv-deploy-monitor.log, samples
  22:37-22:45Z all clean.)
- The guard reinstalled the unit and restarted the service unaided
  at 22:47:12Z (service_guard_restored {unit_installed,
  service_started}), MainPID 1945, NRestarts 0, on the surviving
  `9b6792d` checkout — HEAD and both changed files' sha256
  re-verified after the replacement, still exact.
- Cold start on the replaced machine, the scenario this fix
  targets: startup status payload written 22:47:19Z (~8 s after
  process start); windowed reconciliation completed 22:47:53Z
  (~41 s); **first RUNNING status 22:48:37Z, about 85 s after
  process start on a fully cold machine.** The decisions counter
  continued across the restart with no reset (657,761 at the
  start, 657,774 by 22:50:17Z). Watchdog exits stayed 31.
  Comparison on the same test: the funnel-conservation build's
  first post-replacement start on Dec 31 died by watchdog exit #31
  in this same CLV sweep (242.6 s stall) and its second start
  needed about 170 s to RUNNING; the combined-fix build's
  post-replacement start needed about 143 s. This build: 85 s,
  first start, no exit.

## Verification window, steady running (22:50-23:17Z)

- Watchdog exits flat at 31 at every sample from the deploy
  through the end of the window (45 minutes from the 22:32:02Z
  restart, including the replacement and both starts). No guard
  stall-restart fired at any point after the deploy.
- decisions_total climbed continuously: 657,774 (22:51:17Z) ->
  658,386 at window end (23:17:12Z), with the status counter and
  the journal meta counter in exact agreement at the final read.
  Status ages cycled 3-85 s, never near the guard's 600 s bound.
- **The 23:00Z `s2_funnel_conservation` event — the first hourly
  conservation event on the `9b6792d` build — landed at 23:00:54Z
  on MainPID 1945:** received_unique 302,860 = shed_stale 252,572
  + evicted_deleted 17,296 + fast_abstained 31,997 + decided 965
  + in_flight 30; discrepancy 0, orphan_outcomes 0.
- CLV outputs continuous throughout: the status CLV block present
  at every read (fills_total 0, the true live state with zero
  fills; halt_tripped false; mean_leg_clv_fills null), no CLV
  errors in the runner logs on either start.

## Rollback decision

Not triggered, and not taken. The rollback rule fires on 30+
minutes with no verified decisions on the new build; decisions
were verified on `9b6792d` about 2 minutes after the deploy start
and never stopped climbing afterward (656,726 -> 658,386 across
the window, continuous across the machine replacement with no
counter reset).

## State at the end of the window (23:17:42Z)

- Service active on `9b6792d`, MainPID 1945, NRestarts 0, state
  RUNNING, armed, killed false, decisions_total 658,386 and
  climbing, status age 18 s.
- Watchdog exits 31 total (unchanged from pre-deploy).
- Money state unchanged throughout: quotes_sent 0, executions 0,
  $5 canary unspent, fills 0, realized $2.20.

## What this means

- All four history-proportional stalls found on Dec 31 are now
  fixed live: the journal flush wedge (chunked), the startup path
  (counter + windowed reconciliation), the hourly conservation
  check (running counters), and the CLV sweep reads (prints-side
  indexes). No known startup or sweep cost on the arm still scales
  with total history.
- The Jan 2, 2027 06:00Z Active-Slate Plumbing & Canary Gate now
  reads on the `9b6792d` build with all four fixes live, a clean
  deploy, and a survived machine replacement whose cold start was
  the fastest of the day (85 s to RUNNING, no watchdog exit).
