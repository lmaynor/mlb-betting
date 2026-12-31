# S2 re-arm on the reconciled build — Dec 30, 2026 (OPS-226)

**Outcome: S2 is ARMED and RUNNING on the reconciled build,
beezy-ops/ops-226-reconciled at 5a00fcf4fae96bff865fbf1e72ae9f6484369ef0,
under the $5 canary bound. It has now run live on the fixed build for two
windows totalling ~47 minutes, including one continuous 30+ minute
single-process window crossing three tape rotations with decisions flowing
throughout and no stall. The arm side of the speed-build shadow gate is
CLEARED (verdict in step 5). Sends: 0. Fills: 0. Losses: $0. The canary is
NOT settled: no venue-confirmed 201 yet, the $5 bound stays in force.**

Authority: Luc's Dec 30, 2026 decision (20:23 CT: "Re-arm once the
reconciled build is ready"), following his pause order of 19:19 CT. The
reconciliation lane's re-arm statement named exactly this build and
nothing else. No term, cap, stop, or envelope value was changed; no
pricing change was made (fixes-only freeze to Jan 17 stands);
S2_INTAKE_MODE stays at its python_direct default, so the Step 5 cutover
was not taken, pre-staged, or defaulted into this arm.

## Step 1 — reconciled build deployed and identified

Live worktree `/home/hatch/workspace/mlb-betting-mak02-participation`
(the runner unit's WorkingDirectory) switched from 8edcd70 (liveness tip)
to **5a00fcf4fae96bff865fbf1e72ae9f6484369ef0** on
beezy-ops/ops-226-reconciled (detached HEAD, same posture as before). The
15 pre-existing unrelated working-tree deletions (notebooks, test
fixtures, docs) carried over untouched; `git status` after the switch
shows exactly those 15 deletions and nothing else. Verified in the
deployed tree, not just the git ref:

- `consensus_tape.py`: `POLL_READ_BUDGET_BYTES = 4 * 1024 * 1024`
  (line 130); `_read_from` carries the `max_bytes` keyword with the
  budget break inside the locked read loop; `poll`'s steady-state return
  passes `max_bytes=self.poll_read_budget_bytes` (line 809). The speed
  line's lines_for prefix index is present in the same file
  (`_lines_by_prefix`, lines 503/549/646).
- Pause-marker checks: `s2_config.read_pause_state`;
  `s2_runner.py` line 3277 reads the marker at startup and journals
  `s2_pause_startup_exit`; `s2_service_guard.py` line 170 checks it
  before every start path.
- `s2_runner.py`: the `canary_5usd.active` hook is present (line 3221);
  the `_LivenessWatchdog` with its faulthandler stack dump is present
  (line 2855). `s2_config.py`: `VERIFIED_MAKER_FEE_COEF = 0.035`; the
  cushion survives only as `fee_reserve_cushion_per_contract = 0.01`.
- `core_runtime.py`: the intake mode resolves to `python_direct` unless
  S2_INTAKE_MODE is set to rust_uds; the variable is not set in the unit.

## Step 2 — pre-arm checks (all passed before the pause was cleared)

- Broker: `/etc/systemd/system/ops-226-runner.service` carries
  `KALSHI_RATE_BROKER_SOCKET=/home/hatch/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock`
  (line 44); `kalshi-rate-broker.service` is **active**; the socket file
  exists. Post-start, the arm's own spend journal records its reads under
  consumer_id `ops226_s2` (step 3).
- Kill latch: `health_check.read_kill_state` against the live journal
  returned `(False, None)` — not tripped. No reset was needed and none
  was performed; no state file was hand-edited.
- Shard cash, from the runner's own read path (release code, the unit's
  environment, credentials via `secrets_loader`, client built by
  `runner._build_client`, balance read through
  `S2TransportGuard.get_portfolio_balance` with the broker client built
  from env): $405.4699 total; shard 0 $80.4699, **shard 1 (the quoting
  shard) $300.0000 exactly**, shard 2 $0.0000, shard 3 $25.0000.
- Tape: `TapeConsensus` on the runner's default tape path
  (`~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl`): the
  newest stored row in the warm-tail sample was ~20 s old, and the tape
  file itself advanced ~87 MB in 20 s at the check — live and flowing.

## Step 3 — pause cleared and service started, through the guard only

- `s2_service_guard.py --clear-pause` → `{"cleared": true}`; the marker
  file is gone.
- `s2_service_guard.py --ensure` → `service_guard_restored`
  {actions: ["service_started"]}, exit 0. `ops-226-runner.service`
  active from 02:28:38Z, MainPID 19533.
- Journal evidence from the start: 02:28:47Z `s2_canary_cap_applied`
  {per_quote_cap: 5.0, standing_per_quote_cap: 25.0, marker:
  canary_5usd.active} — the $5 canary bound is in force. 02:29:03Z
  `s2_shard_balance` {exchange_index: 1, shard_cash: 300.0} — the
  runner's own post-arm read agrees with step 2. 02:29:04Z
  `s2_recovery_protocol` clean (killed false, 0 orphan reservations).
  One transient venue 429 on the startup balance read was absorbed by
  the read-budget backoff (`s2_read_retry_backoff`, then a 200);
  `kill_tripped` events since the arm: 0. 02:30:12Z `s2_runner_start`
  {armed: true}.

## Step 4 — the live windows (two, because the box was replaced again)

### Window 1: 02:28:38Z → 02:44:49Z (~16 min), ended by the replacement

- Decisions: **12** (decisions table and journal `decision` events
  agree), 02:31:18Z–02:44:37Z, flowing from the first minute to the last
  journal write before the box died.
- Tape rotations crossed: **2** (rolls cut 02:34:16Z and 02:41:09Z).
- Sheds (all funnel-recorded): stale_at_intake **16,109** dropped;
  rfq_deleted_evicted **435**; worst shed queue wait 101.4 s.
- Reconnects: ws_connects 2 → 15 across the window's ws_health samples
  (~13 reconnects, the known venue-1011 keepalive churn).
- Sends 0; venue responses to sends 0; fills 0; kills 0.
- **No stall and no watchdog firing.** Intake flushes and status writes
  continue at ~45–90 s cadence right up to the replacement; the journal
  holds exactly one `s2_runner_start` and no watchdog event. The two
  `s2_liveness_watchdog_exit` lines in runner_error.log both predate
  this arm (the pre-pause evening stall cycle; one is the 01:04:31Z
  firing the liveness lane documented). Their count is still 2 after
  both windows.

### The replacement and the unaided restore

PID 1 dates from 02:44:49Z — the third box replacement tonight. It
killed the runner mid-window and wiped /etc again. Nobody restarted the
arm by hand: the guard hook restored it on the new boot, health.log
`service_guard_restored` at 02:47:04Z {actions: ["unit_installed",
"service_started"]}. The broker was likewise back (active at first
check; attributed reads at 200 through window 2). The restored process
runs the same live worktree at 5a00fcf (the checkout lives on the
persistent home volume; only /etc was wiped, and the guard reinstalls
the unit from the state dir's canonical copy).

### Window 2: 02:47:04Z → 03:18:09Z (31+ min, one process, MainPID 2123)

- The restored process re-applied the canary itself: 02:47:09Z
  `s2_canary_cap_applied` {per_quote_cap: 5.0, standing_per_quote_cap:
  25.0}; 02:47:20Z recovery protocol clean (three startup balance-read
  429s absorbed by backoff, no kill); 02:48:00Z `s2_runner_start`
  {armed: true}.
- Decisions: **190** (decisions table and journal `decision` events
  agree), 02:48:30Z–03:18:09Z, advancing at every 2-minute monitor
  sample with no gap. MainPID never changed; the service was active at
  every sample.
- Tape rotations crossed: **3** (rolls cut 02:50:16Z, 02:59:42Z,
  03:11:38Z).
- Sheds: stale_at_intake **25,968** dropped over 65 flushes;
  rfq_deleted_evicted **884**; worst shed queue wait 44.2 s.
- Reconnects: ws_connects 1 → 25 (~24 reconnects). The keepalive churn
  persists on the reconciled build, and the loop progresses through it —
  sheds and decisions never stop — which is the distinction from the
  wedge.
- Sends 0; fills 0; kills 0; **watchdog firings 0**.
- Poll behavior: no per-poll timing is journaled. The observable
  evidence is cadence: 65 intake flushes, 14 `s2_shard_balance` events,
  status rewrites every ~15 s, and the 240 s watchdog bound never
  approached (the longest observed gap between flushes is ~2 min at the
  monitor's sampling resolution). The bound itself was verified in the
  deployed code in step 1 and re-proven on this exact code by the
  reconciliation lane's replay (512 bounded calls, slowest 0.514 s,
  identical 1,426,299 rows).
- Monitor samples: ~/workspace/beezy/s2-window-monitor/window2.jsonl.

## Step 5 — shadow-gate verdict

**The arm side is CLEARED.** The liveness lane's stated blocker was that
the arm had not run live on the fixed build. It now has: ~47 minutes of
armed live operation across two windows, the second a continuous 30+
minute single-process window crossing three tape rotations, decisions
flowing throughout, no stall, no watchdog firing, no kill, the $5
canary bound in force, and the broker side already holding (active,
attributed reads at 200 in both windows, restored unaided after the
replacement). The shadow was **not** started in this lane; the re-run
is the parent's to schedule.

Two caveats travel with the verdict, stated plainly:

1. Window 1 was cut at ~16 minutes by the box replacement, not by the
   arm. The 30-minute continuous proof rests on window 2.
2. The ~1/minute WS keepalive reconnect churn persists on the
   reconciled build (the Step 0 pattern, also present in the Dec 30
   arm). It does not stall the loop, but it is the largest remaining
   live-behavior wart, and the shadow's forced-reconnect hour will
   exercise exactly it.

Money state: unchanged. Fills 0, sends 0, realized $2.20 all-time; the
marker `canary_5usd.active` remains in force; the first venue-confirmed
201 with an exact-cent reserve match remains the outstanding canary
proof, and the Jan 3 pulse check and Jan 17 stop stand as ordered.
