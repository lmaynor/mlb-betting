# OPS-226 Rust live wiring — BUILT AND PROVEN (shadow item open on the arm's kill) (Dec 31, 2026)

**Outcome: the four blockers that stopped the Step 5 cutover are closed.**
The Rust front-end can now be started live for real: it builds the same
guarded Kalshi transport the Python arm uses, arms only through the same
startup discipline, writes the same status file the guard and health check
read, and has service wiring that can select it, with the Python unit kept
as the one-step rollback. The wiring ships dark: nothing was installed,
enabled, or started, the live checkout was never edited, and the Rust path
has never transmitted anything (every test ran against fake clients).
**One item is open: the >= 2-hour live shadow re-run did not run, because
the Python arm integrity-killed itself at 00:27Z during this lane (see
below) and the shadow's own guard requires a healthy arm.** Money state
unchanged throughout: quotes_sent 0, executions 0, $5 canary unspent,
fills 0, realized $2.20 all-time.

Authority: Luc, Dec 31, 2026, 6:26 PM CT: "Dispatch the Rust live-wiring
build lane (recommended)" — build and shadow-prove only; the cutover
returns to Luc when the bars pass.

## Live fact recorded during this lane (not caused by it, not touched by it)

At 2027-01-01T00:27Z the live Python arm's journal tripped its integrity
kill: `integrity: read-back breach on
q:4fc6fb7a-889c-4475-8a61-5a95e2137573: count=3.07 (bound=1.43),
wc=2.1413`. The service guard logged `service_guard_killed_no_start` at
00:27:12Z. The runner process (MainPID 4052, started 23:59:12Z) is still
the same process, still writing status every 15 s in state KILLED,
quotes_sent 0. This lane changed nothing on the live arm, its checkout,
or its state dir (the live worktree's git status is exactly the 15 known
deletions the deploy lanes left, plus the gitignored `s2-intake/target/`
build output from item 5 below). Clearing or investigating the kill is
outside this lane; it is flagged here because it is also the shadow
re-run's blocker.

## The four blockers, closed with evidence

Code: branch `beezy-ops/ops-226-wedge-fix`, tip `305fe6d`, in worktree
`~/workspace/mlb-betting-ops226-wedge` (unpushed). Commits: `7381ad1`
(core_runtime wiring), `ae78f62` (status surface), `f0f06f1` (guard +
launcher + unit template), `73bb977` (tests), `305fe6d` (manifest
re-freeze). Baseline suite at 9b6792d re-verified before any edit:
682 passed / 2 skipped. After: **697 passed / 2 skipped** (15 new tests),
plus an independent spot re-run of the most exposed existing files
(launch guards, isolation, manifest, shadow tools, core pool, health
check, new file): 68 passed.

### 1. Live transport — CLOSED

`core_runtime.S2CoreRuntime._live_startup_prep()` mirrors
`s2_runner.main()`'s startup sequence step for step, using a plain
synchronous `Journal` on the same journal path (the async journal opens
afterward, as before):

manifest verify -> canary journal event -> initial status write -> pause
exit -> killed-recovery exit -> probe-pending refusal -> credentials via
`secrets_loader.load_kalshi_credentials` -> env arm flags
(`PROD_QUOTES_ARM_ENV`, `ENABLE_ENV_FLAG`) -> `runner._build_client` ->
`KalshiRFQTransport(client, rfq_meta=self._rfq_cache.get)` -> server
clock offset note -> pre-arm `recovery_protocol` on an unarmed engine ->
halt gates -> transport handed to `_build_state`, whose engine is then
constructed `armed=bool(self.arm)` and does NOT re-run recovery (mirrors
`run_startup_recovery=False`).

Two construction facts make the parity structural rather than
imitative: `S2Engine.__init__` itself wraps the transport in
`S2TransportGuard` when armed, and itself builds the account-wide rate
broker via `make_broker_from_env` when `broker=None` — the exact code
the Python path relies on, now reached by the Rust path with the same
inputs. The old `RuntimeError` is gone from the live path (it remains
only for a non-shadow runtime constructed without prep and without an
explicit transport). `_process_dispatch` now caches each raw RFQ message
into `_rfq_cache` (bounded, FIFO at 4,096) so the transport's
`allowed_leg_misses` lookup finds the RFQ exactly as the Python path's
WS-filled cache does.

Proof (fake clients only, zero network):
`test_live_prep_builds_guarded_transport_and_arms` (prep returns a
`KalshiRFQTransport` over the fake client; `_build_state` then yields an
armed engine whose transport is an `S2TransportGuard` wrapping that same
transport); `test_live_send_shape_matches_python_path` (a send through
the armed engine's guard produces a POST body identical to a bare
`KalshiRFQTransport` over an identical fake — same keys, same
`rest_remainder`/`post_only` values — and gains `allowed_leg_misses`
when the rfq_cache carries it); `test_broker_built_from_env` (engine
broker present iff `KALSHI_RATE_BROKER_SOCKET` is set).

### 2. Arm parity — CLOSED

| Python safeguard (`s2_runner.main`) | Rust-path counterpart | Proof |
| --- | --- | --- |
| manifest.verify() gate, exit 1 | prep step 0, `LiveStartupExit(1)` | code-mirrored; `manifest.verify` itself covered by `tests/test_manifest.py` |
| Canary marker -> $5.00 per-quote cap + `s2_canary_cap_applied` journal event | constructor replace (armed, non-shadow only) + prep journal event | `test_canary_marker_applies_five_dollar_cap` (cap 5.00 with marker, 25.00 without, event journaled) |
| Initial status write (mode armed/observation) | prep step 2, same payload shape | asserted via the pause/killed tests' status files |
| Pause marker -> exit 0, `mode="paused"`, no client built | prep step 3 | `test_pause_marker_exits_before_client` (`_build_client` rigged to raise if called) |
| Kill latch at startup -> recovery sweep, `mode="killed_recovery"`, exit 0 | prep step 4 (recovery transport only when arm + probe allow, as main) | `test_killed_journal_recovery_exit` |
| Probe-pending arm refusal -> exit 1 + alert file + journal event | prep step 5 | `test_probe_pending_refusal` |
| Credentials failure -> exit 1 | prep step 6 | code-mirrored; all prep tests inject credentials through the same seam |
| Env arm flags before client build | prep steps 4 and 7, same flags, same order | code-mirrored |
| Pre-arm recovery gates: killed/integrity/envelope -> `halted_before_arm` exit 0; unresolved -> `arm_blocked_unresolved_recovery` exit 0; engine arms only after an all-terminal recovery | prep steps 9-11 | `test_envelope_halt_blocks_arm` (envelope branch); success branch proven by the armed-engine test; unresolved branch code-mirrored on main's payload |
| Frozen terms bind ($500 pot, $25/quote standing, $5 canary, $200 concurrent, $100/game, -$50 daily stop, 10 fills/day) | the same untouched `S2Config` + `S2Engine`/`S2RiskLedger` code | `s2_config.py`, `s2_engine.py`, `s2_decide.py` unmodified in this lane (diff stat); existing caps suite (`test_s2_caps_25.py` et al.) passes |

Rows marked code-mirrored have no dedicated new test; they are line-level
copies of main's branches, and the branches around them are test-covered.
That is stated plainly rather than rounded up.

### 3. Status surface — CLOSED

`core_runtime` now runs `_status_loop`: an immediate
`write_status_file(<state_dir>/runner_status.json,
runner.status_payload(now))`, then one every `STATUS_INTERVAL_S` (15.0 s,
imported from `runner`), in both shadow and live mode, cancelled cleanly
on shutdown, self-disabling with main's `status_file_disabled` warning on
a write error. `ws_connects` stays at its default 0 (the UDS path has no
websocket; the field is present, so the schema is unchanged).

Proof: `test_status_surface_shadow_run` builds a shadow runtime, runs
the loop against a tmp state dir, then calls the production readers on
the produced file: `health_check.read_heartbeat` returns fresh with a
payload whose key set equals `S2Runner.status_payload`'s, and
`s2_service_guard._status_ts_age_s` returns a small age. The first-quote /
first-fill event watch consumes the same state-dir surfaces (status file
+ journal) and needs no change.

### 4. Service wiring — CLOSED, ships dark

- `s2_service_guard.ensure_service` now selects its managed unit from a
  state-dir `intake_mode` file via `read_intake_mode`: content
  `rust_uds` selects `ops-226-core.service`; anything else (missing,
  unreadable, garbage) selects `ops-226-runner.service` — fail-safe to
  the incumbent. All existing guard logic (canonical install, pause
  precedence, kill-recovery start, stall restart) applies to the
  selected unit; `_service_age_s` is parameterized on it.
- When the counterpart unit is active, the guard stops it through
  systemd (`python_unit_stopped` / `core_unit_stopped`), so the two
  intakes can never run together. Deliberate ordering: the pause check
  still precedes the cross-unit stop, so a cutover performed while
  paused needs the incumbent stopped manually first.
- Legacy parity is exact: with no `intake_mode` file and no core unit
  installed, the guard issues the identical systemctl call sequence as
  before (the cross-unit check is skipped in that state), and
  `tests/test_launch_guards.py` passes unmodified.
- Canonical core unit: `shadow_tools/ops-226-core.service` in the repo.
  The guard installs it from a state-dir canonical copy when one exists,
  else from this template. I diffed the template against the live
  `ops-226-runner.service` during verification: the Environment block
  (egress proxy, TLS bundles, HOME, PYTHONNOUSERSITE, PATH,
  `KALSHI_RATE_BROKER_SOCKET`), WorkingDirectory, UMask, Restart
  discipline, and stop timeout all match; the only differences are the
  Description, the ExecStart (`core_launch.py --state-dir <live state
  dir>`), and the log file names (`core-stdout.log` / `core_error.log`).
- `core_launch.py` (new, package root) supervises the pair exactly like
  `shadow_launch.py` supervises the shadow: `s2-intake --mode live` gets
  the Kalshi credentials ONLY in its own child environment (loaded via
  `secrets_loader`, never logged or written); `core_runtime.py --env
  production --arm` (no `--shadow`) runs with those variables scrubbed
  and loads its own credentials through `secrets_loader`, like
  `s2_runner.py`. The pause marker refuses the start before any spawn
  (`test_live_launch_refuses_when_paused`, via the `build_launch_plan`
  seam). Shutdown is core-first, then intake; if either child exits, the
  other is terminated. It writes `core_session.json` (pids and metadata,
  no secrets).
- Dark state verified: no `intake_mode` file was written anywhere, no
  unit was installed or enabled, no canonical copy was placed in the
  live state dir, and the live guard code on disk is unchanged (the
  selection logic exists only on the branch).

### 5. Binary — BUILT FROM THE LIVE CHECKOUT

`~/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation/s2-intake/target/release/s2-intake`

- SHA-256: `c6ffb7e3cada6b2a786d37673497c8bb0eb1fef968e43a438af266cf000925d8`
- Size: 4,862,064 bytes; built 2027-01-01T00:40:49Z-00:49Z (8m 40s,
  `cargo build --release`, one pre-existing deprecation warning in the
  lib).
- Toolchain: rustc 1.100.0 (0ef1bc386 2026-11-09), cargo 1.100.0
  (3acc79c0c 2026-11-05), from `~/.cargo/bin`.
- Provenance: live checkout HEAD `9b6792dac33de32e3a0e93d074dab3318fa86515`;
  crate `src/` and `Cargo.toml` verified byte-identical between the live
  checkout and the branch worktree before the build (diff -rq clean).

### 6. Shadow re-run — OPEN, with the exact blocker

The Step 4 re-run bar (>= 2 h of connected live flow on a healthy arm
and stable broker, forced reconnect at ~1 h) did not run. Blocker, with
evidence: the live arm integrity-killed itself at 2027-01-01T00:27Z
(kill_reason in the live fact section above), and
`shadow_tools/shadow_guard.py` — the monitor the Step 4 run is defined
with — aborts the shadow on its first cycle unless the live runner
status is fresh AND `state == "RUNNING"` (its Step 4 predecessor was
stopped the same way over a stale status). The re-run condition in the
Steps 0-4 record is explicit: a fresh >= 2 h shadow on a healthy arm.
Launching into a known 60-second abort would produce no evidence, so
the run was not started. Nothing about the kill is this lane's to clear.

Ready-to-fire recipe, the moment the live status reads RUNNING again
(all from the branch worktree, so the NEW core_runtime is what runs;
shadow transport only; the Python arm stays intake of record):

```
cd ~/workspace/mlb-betting-ops226-wedge/beezy-ops/mak02-participation
~/workspace/.minutes-venv/bin/python shadow_tools/shadow_launch.py \
  --intake-bin /home/hatch/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation/s2-intake/target/release/s2-intake
~/workspace/.minutes-venv/bin/python shadow_tools/shadow_guard.py \
  >> ~/workspace/beezy/mak02-participation-s2-shadow/shadow_guard.log 2>&1 &
# at ~1 h:  shadow_launch.py --force-reconnect   (core must survive it)
# at >= 2 h: shadow_launch.py --stop
# then: shadow_tools/shadow_read.py for the read report; stage numbers
# from core_stage_metrics.jsonl, reported as measured (Stage 3 IPC was
# stamped 102 ms vs the 25 ms bar with its boundary caveat — restamp at
# the named boundary or quote with the caveat, never relabel).
```

The status-surface half of the run's evidence can be collected from the
same session: the shadow dir's `runner_status.json` (new in this lane)
should stay fresh for the whole run.

## Noted differences left out of scope (flagged, not fixed)

- `core_runtime` still decides on the injected ESPN snapshot (empty by
  default) rather than `s2_runner.main`'s live `EspnGameStatePoller`.
  Steps 3-4 parity was proven in exactly this configuration, and it was
  not one of the four blockers; the cutover lane should weigh it before
  Luc's cutover word, not discover it after.
- The branch is unpushed and the live checkout is still at 9b6792d; a
  cutover first needs the normal deploy of tip `305fe6d`.

## What remains before a cutover can be re-attempted on Luc's word

1. The arm restored to RUNNING (the kill's resolution — not this lane).
2. The >= 2 h shadow re-run above, to its bar, with decision parity and
   stage measurements reported as measured.
3. Deploy branch tip `305fe6d` to the live checkout by the usual route.
4. Optionally place the canonical `ops-226-core.service` copy in the
   state dir (the guard falls back to the repo template if absent).
5. Luc's word, then: write `rust_uds` into `<state_dir>/intake_mode`
   and let a guard cycle perform the switch (it stops the Python unit,
   installs and starts the core unit); rollback is rewriting the file
   to `python_direct` and letting the next guard cycle reverse it.
