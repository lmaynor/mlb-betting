# OPS-226 combined fix deploy — Dec 31, 2026

Deploy lane for the combined S2 fix (branch `beezy-ops/ops-226-wedge-fix`,
tip `2c059abe12dacb4df40d27f713c2126b40a92a42`), ordered by Luc Dec 31,
2026, 1:16 PM CT ("Deploy the combined fix now"). The build carries both
fixes: the main-loop wedge fix from `4a6e0e8` (500-row chunked journal
flushes with progress beats) and the cold-start fix on top (decisions
total as an O(1) running counter in journal meta; startup reconciliation
windowed to the last completed watermark minus 1 h overlap; new indexes
on funnel_claims(claim_ts) and funnel_outcomes(recorded_ts)). Build and
proof records: ~/workspace/beezy/OPS-226-WEDGE-FIX-2026-12-31.md and
~/workspace/beezy/OPS-226-COLD-START-FIX-2026-12-31.md. First attempt's
failure and rollback: ~/workspace/beezy/OPS-226-WEDGE-FIX-DEPLOY-2026-12-31.md.

**Bottom line: the combined fix is deployed and it held. The arm is live
on `2c059ab`, deciding continuously, with zero new watchdog exits across
a 45-minute verification window that included a full machine
replacement: the guard reinstalled the unit and restarted the arm
unaided, the windowed reconciliation resolved 24 claims with 0 orphans,
and the arm was back to a RUNNING status about 143 s after process
start on a cold machine. The decisions counter matches a real COUNT(*)
exactly. The 20:00Z funnel conservation event closed with discrepancy
0. No rollback. The $5 canary is still unspent, quotes_sent 0,
executions 0, fills 0, realized $2.20.**

## Pre-deploy baseline (Dec 31, 2026, ~19:16Z)

- Live tip `0d290bb` (funnel-fix build), service MainPID 18537, started
  19:05:15Z after that build's 30th liveness watchdog exit at 19:05:00Z.
- runner_status.json: state RUNNING, armed, killed false,
  decisions_total 649,927, quotes_sent 0, executions 0.
- Liveness watchdog exits in runner_error.log: 30.
- Pre-checks all passed: kalshi-rate-broker.service active and its
  socket accepted a direct connection; kill latch read the guard's way
  (`health_check.read_kill_state` on the live journal): (False, None),
  untripped; canary marker `canary_5usd.active` present; live worktree
  carried exactly the same 15 pre-existing unrelated deletions as
  before the first attempt.

## Deploy (19:17-19:20Z)

- 19:17:40Z service stop issued; process exited cleanly (MainPID 0).
- `git checkout --detach 2c059abe12dacb4df40d27f713c2126b40a92a42` in
  the live worktree ~/workspace/mlb-betting-mak02-participation. HEAD
  verified at exactly that tip; working-tree status identical to
  pre-deploy (same 15 deletions, nothing else).
- Deployed files verified by sha256 against the wedge worktree
  (~/workspace/mlb-betting-ops226-wedge), all MATCH:
  journal.py 554bda0392f0be5846c7df5aafed5c3b864e4592532906b4c7817ef51ac450ad,
  s2_runner.py 92e3bb55aca234a5b1c90b68957e8c9f364e3d6ebf06313d8b9bd93a5647a670,
  manifest.json b6e9249225fcfe6dfa88bc47bf9aed65418b63226e7881ff2414531d2c3e4643.
  (The branch also adds two test files; they are not runtime files.)
- Restart through the guard: `s2_service_guard.py --ensure` ->
  service_guard_restored {actions: ["service_started"]}, exit 0;
  service active 19:19:53Z, MainPID 21961, NRestarts 0.
- Frozen terms untouched: no pricing, caps, anchors, split policy, or
  intake changes; S2_INTAKE_MODE stayed python_direct; shard cash
  untouched.

## First start on the new build (the one-time-cost envelope, as proven)

- Startup status payloads (the pre-RUNNING shape) were being written
  from ~19:20Z: unlike the first attempt, the status file never went
  silent.
- The one full reconciliation completed at 19:20:45Z and set the
  watermark: journal meta `funnel_reconciled_through_ts` =
  1798744845.8 (19:20:45Z). Both new indexes exist in the live journal
  (ix_funnel_claims_claim_ts, ix_funnel_outcomes_recorded_ts).
- First RUNNING status at ~19:22:48Z, about 175 s after process start
  (proof on the copied state: ~152 s; the difference is live load and
  a slightly larger journal). Far inside the guard's 600 s bound.
  decisions_total at that first status: 650,101, the seeded counter
  plus new decisions, already climbing.
- Counter spot check, one read transaction off the status path:
  SELECT COUNT(*) FROM decisions = 650,558; journal meta
  decisions_total = 650,558. Exact match.

## Verification window (19:19:53Z-20:04:53Z, 45 minutes)

- Watchdog exits: 30 at deploy, 30 at every sample through 20:04:23Z.
  Zero new exits, across multiple journal flush cycles. The old
  build's cadence (exits 28, 29, 30 in the preceding hours) stopped.
- Status writes continued all window; status age cycled with the loop
  (about 10-160 s), never approaching the 600 s stall bound.
- decisions_total climbed continuously: 649,927 (pre-deploy) ->
  650,101 (first RUNNING) -> 650,558 (spot check) -> 653,147 at
  20:04:23Z. quotes_sent 0 and executions 0 throughout.
- **Machine replacement mid-window (the natural restart test):** the
  host was replaced at 19:38:33Z (boot time; the 19:19Z process died
  with the machine, no watchdog exit recorded). The guard reinstalled
  the unit and started the service unaided at 19:42:13Z
  (service_guard_restored {unit_installed, service_started}), MainPID
  2842, NRestarts 0 on the fresh boot. The windowed reconciliation
  completed at 19:43:14Z: reconciled 24 claims, shed 24,
  orphan_claims 0 (24 claims in the watermark window, not a 198k full
  scan). First RUNNING status at ~19:44:36Z: time-to-RUNNING about
  143 s from process start on a fully cold machine. That is slower
  than the proof's ~58 s steady state (warm OS, only the state cache
  evicted) and is reported as measured; it is still about 4x inside
  the guard's 600 s bound, status writes flowed throughout startup,
  and decisions_total continued from 650,904 (last pre-replacement
  value) to 650,996 with no counter reset.
- Funnel closure: the 20:00Z `s2_funnel_conservation` event landed at
  20:00:39Z on the post-replacement process: received_unique 239,857
  = shed_stale 196,720 + evicted_deleted 15,191 + fast_abstained
  27,209 + decided 737 + in_flight 0; discrepancy 0,
  orphan_outcomes 0.

## State at the end of the window

- Service active on `2c059ab`, MainPID 2842, NRestarts 0, state
  RUNNING, armed, killed false, decisions_total 653,147 and climbing.
- No rollback was triggered or needed. The rollback rule (30+ minutes
  with no verified decisions) never came close: the first verified
  decisions on the new build landed about 3 minutes after process
  start.
- Money state unchanged: no sends on the new build yet, $5 canary
  unspent, fills 0, realized $2.20. The Jan 2, 2027 06:00Z
  Active-Slate Plumbing & Canary Gate now reads on the combined-fix
  build with a clean deploy and a survived machine replacement on the
  record; the canary half of that gate (a venue-confirmed send, a
  first fill) is still open.
