# OPS-226 Step 5 Rust cutover — STOPPED AT STEP 0: the live path was never wired (Dec 31, 2026)

**Outcome: NO CUTOVER TOOK PLACE.** The Step 0 inventory found that the
Rust thin front-end is not in a runnable live state: the live (non-shadow)
path through `core_runtime.py` was never wired, no service definition
starts the Rust intake or the core runtime, and the status surface every
watcher reads is never written by the core runtime. Per the task's Step 0
rule, the lane stopped and did not improvise an integration under a
cutover order. **The Python arm was never stopped or reconfigured.** It
is running now exactly as before the order: ops-226-runner.service
active, MainPID 4052 (started 23:59:12Z), tip 9b6792d,
S2_INTAKE_MODE unset (python_direct), state RUNNING, decisions_total
661,808 at 00:24Z and climbing, quotes_sent 0, executions 0, watchdog
exits 31 (unchanged). Money state unchanged: $5 canary unspent, fills 0,
realized $2.20 all-time.

Authority: Luc, Dec 31, 2026, 6:20 PM CT: "Cut over to the Rust
front-end now" (chosen over the parent's recommendation to hold until
after the Jan 2 gate). The order stands; what is missing is the
integration work the order assumed already existed. That work is a
build lane, listed at the end of this report.

## Step 0 inventory — what exists, verified on disk

- **Rust crate**: `s2-intake/` in the live worktree
  (`~/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation`,
  tip 9b6792d). Its `src/` is byte-identical (diff -rq, clean) to the
  Steps 0-4 build tree (`~/workspace/beezy/s2-read-budget-wt`, branch
  beezy-ops/ops-226-read-budget-build2 tip 8a2db82). A built release
  binary exists ONLY in the build tree
  (`s2-read-budget-wt/.../s2-intake/target/release/s2-intake`, built
  Dec 31 00:03Z, the binary the Step 4 shadow ran). The live tree's
  crate has no `target/` at all: no binary is built from the live
  checkout.
- **Core runtime**: `core_runtime.py` in the live tree is byte-identical
  to the build tree's. It is a standalone entry point
  (`python core_runtime.py --socket-dir D --state-dir S --tape P
  [--shadow]`, gated on `S2_INTAKE_MODE=rust_uds`). It builds the same
  journal/funnel/CLV stores in whatever state dir it is given, runs
  `engine.recovery_protocol` before connecting the UDS intake client
  and issuing the first work credits (Phase C invariant), routes
  STALE_AT_INTAKE / RFQ_DELETED_EVICTED drops through the same
  `_record_stale_drops` funnel code, and evaluates in the speed_core
  worker pool with decision parity proven in Steps 3-4. All of that is
  real and verified by the Steps 0-4 record
  (S2-SPEED-BUILD-STEPS0-4-2026-12-30.md).
- **Launch recipe (shadow only)**: `shadow_tools/shadow_launch.py`
  starts `s2-intake --mode live --socket-dir ... --broker-socket ...
  --freshness-bound-s 15.0` with the Kalshi credentials passed in the
  intake child's environment only (loaded in memory via
  secrets_loader), then `core_runtime.py --shadow` against a SHADOW
  state dir (`~/workspace/beezy/mak02-participation-s2-shadow`). The
  launcher hard-refuses the live state dir.

## What is missing — each item independently blocks a live cutover

1. **The live transport is not wired in core_runtime.py.**
   `_build_state` (line ~424) raises
   `RuntimeError("live non-shadow transport is not wired in
   core_runtime.py yet; pass --shadow")` for any non-shadow run. The
   only transport core_runtime can build is
   `ShadowRecordingTransport`, which records sends and never transmits.
   The real send path the Python runner uses (S2TransportGuard over the
   estate rate broker, credentials via secrets_loader, balance reads,
   read-budget backoff) was never connected to core_runtime. A
   "cutover" tonight could only have run the shadow transport against
   the live state dir: decisions with zero sends, ever. That is a
   shadow wearing the live journal, not a cutover.
2. **The engine is constructed unarmed outside shadow.**
   `S2Engine(..., armed=True if self.shadow else False, ...)`
   (core_runtime.py line ~433). Even with a transport, a live
   core_runtime would run with armed=False. The canary marker, kill
   latch, and arm discipline of s2_runner.py's `--arm` path have no
   counterpart in core_runtime.
3. **No service wiring selects the Rust path.** The live unit
   (canonical copy in the state dir, reinstalled by s2_service_guard.py
   after machine replacements) runs
   `python s2_runner.py --env production --arm`. s2_runner.py contains
   no reference to S2_INTAKE_MODE, core_runtime, or rust_uds at all:
   setting the variable on the current unit would change nothing.
   s2_service_guard.py likewise has no rust_uds / core_runtime /
   s2-intake path. No unit, guard branch, or cron launches s2-intake or
   core_runtime anywhere on this machine (grep of /etc/systemd/system
   and ~/workspace/cron.d: no matches).
4. **core_runtime writes no runner_status.json.** The health-check cron,
   the service guard's heartbeat verification, and the first-quote /
   first-fill event watch all read the Python runner's status file in
   the live state dir. core_runtime has no status-payload code (grep:
   no runner_status / status_payload / write_status). A live
   core_runtime would be invisible to all three, and the guard's
   heartbeat check would read a frozen status as a dead runner.
5. **No built binary in the live tree** (item in the inventory above).
   Minor next to 1-4, but a real cutover needs the binary built from
   the live checkout and hash-verified, not borrowed from the build
   tree.

## Stage budgets as measured (the cutover record the task asked for)

From the Steps 0-4 record, stress run 2 (the honest as-stamped
numbers; the record's boundary analysis is part of the measurement):

- Stage 1 (Rust intake): p95 0.05 ms vs 15 ms bar — PASS.
- Stage 2 (queue wait, live-injected class): p95 513 ms vs 350 ms bar —
  FAIL as stamped (sustained ~15/s stress demand, above live flow
  rates; at parity-run load the same wait measured p95 1.25-1.5 ms).
- **Stage 3 (IPC): p95 102 ms vs 25 ms bar — FAIL as stamped.** The
  stamp is taken after main-process leg assembly, so it charges
  assembly to the IPC budget; the UDS hop itself is sub-ms. The stamp
  must move to its named boundary before the number is quoted as an
  IPC verdict; as recorded, Stage 3 does not meet its bar.
- Stage 4 (evaluation): p95 151 ms vs 850 ms bar — PASS.
- Stage 5 (broker + send): UNMEASURED in shadow by construction; live
  evidence remains Step 0's POST p95 111 ms vs the 600 ms budget.
- Stage 6 (journal): p95 108 ms vs 10 ms bar — FAIL as stamped (stamp
  taken after the commit tail; the async enqueue it names was
  unit-proven at p95 <= 10 ms in Step 1A).
- End-to-end receipt-to-decision: p95 1,087 ms overall / 662 ms
  live-injected vs the 1,250 ms bar — PASS where it binds.

Step 4's live shadow also never completed its own bar: ~6 minutes of
connected live flow (Dec 31, 00:06-00:14Z) before the shadow guard
stopped it over the then-live arm's stall (a stall the shadow did not
cause; the Dec 31 stall fixes have since landed live). The stated
re-run condition (>= 2 h shadow on a healthy arm and stable broker,
forced reconnect at ~1 h) has never been executed.

## What a real cutover requires (the follow-up build lane)

1. Wire the live transport into core_runtime: build S2TransportGuard
   (broker client from KALSHI_RATE_BROKER_SOCKET, credentials via
   secrets_loader) exactly as s2_runner.py builds it, pass it as the
   transport, and remove the RuntimeError.
2. Arm discipline parity: core_runtime must apply the same arm path as
   s2_runner --arm (canary_5usd.active marker and $5 bound, kill latch
   read at startup, pause marker, recovery-before-arm), with the
   engine constructed armed only through that path.
3. Status surface parity: core_runtime must write runner_status.json
   in the state dir on the same cadence and schema as
   S2Runner.status_payload, so the health check, the guard, and the
   event watch keep working unchanged.
4. Service wiring: a unit (or a guard-owned branch in
   s2_service_guard.py + canonical unit copy) that starts s2-intake
   (credentials in its environment only, per the shadow recipe) and
   core_runtime against the LIVE state dir with S2_INTAKE_MODE=rust_uds,
   with the Python unit as the one-command rollback.
5. Build the s2-intake release binary from the live checkout,
   hash-record it, and re-run the Step 4 live shadow to its bar
   (>= 2 h, forced reconnect at ~1 h) on the now-healthy arm before
   the cutover is re-attempted.

Until items 1-4 exist, there is nothing to cut over to. The Jan 2,
06:00Z gate and the Dec 31 slate settling measurement (scorer fires
Jan 1, 01:15Z) are unaffected: both read on the Python arm, tip
9b6792d, which never stopped deciding (661,808 decisions at 00:24Z).
