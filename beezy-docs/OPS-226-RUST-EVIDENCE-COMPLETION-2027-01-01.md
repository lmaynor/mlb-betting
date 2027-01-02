# OPS-226 Rust intake evidence completion — 2027-01-01 (runs 2027-01-02 01:16–02:15Z)

Plain language first. The Jan 2, 06:00Z cutover gate no longer has to judge
the Rust intake on a wall-clock shadow window that the VM kept interrupting.
Each gap Astra named is now measured directly:

- **The two paths make the same decisions.** On a controlled common-input
  replay (407 recorded RFQs, same frozen tape, same game-state snapshot),
  every frame both paths decided got the identical decision: 405 of 405 in
  the pregame run and 398 of 398 in the live-game run, matching on the
  decision, the reason, and the full record including price and size
  fields. The only divergences anywhere were frames the Rust intake shed
  before the core ever saw them (its 1-second queue-wait cap, by design);
  those are enumerated, not hidden. This replay is the parity proof of
  record. It is not live parity: Kalshi partitions the live RFQ stream per
  connection, so no two live connections ever see the same stream.
- **The stage timings are now separated correctly.** The old stamp charged
  core assembly time to the IPC line. With the boundary fixed, the IPC hop
  itself measures p50 0.5 ms / p95 5–10 ms against its 25 ms budget. The
  time actually sits in core assembly (p50 about 196–236 ms), which is now
  reported on its own informational line and never charged to the IPC line.
- **The intake is not the throughput bottleneck; the core is.** Fed fresh
  claims at the Step 2b Python peak (4,450/min) and at double that
  (8,900/min), the Rust intake screened every frame at p95 0.06–0.07 ms
  with 12–18 MB of memory, and the system decided about 220 claims/min in
  both runs. Doubling the feed changed the decided rate by less than 5%.
  The rest was shed at the intake by the 1-second queue-wait cap, by
  design, because the Python core behind either intake drains at about
  220 decisions/min on this box. Anyone quoting the intake numbers as
  decision throughput would be making exactly the mistake Astra flagged.
- **Two measured budget failures remain, both in the core, not the
  intake.** Stage 6 journal enqueue measures p95 101–172 ms against a
  10 ms budget in every run tonight. Stage 3 (dispatch to core pickup)
  passes when the core keeps up (p95 5–10 ms) and fails under sustained
  overload (p95 619–798 ms) because the single core loop is busy doing
  assembly when the next envelope arrives. End-to-end decided p95 stayed
  inside its 1,250 ms budget in every run (557–1,297 ms; the one marginal
  fail, 1,297 ms, was the first fast-feed run where 350 of 407 frames were
  shed and the decided sample was 57).
- **Startup catch-up is measured, not guessed.** The core warms in
  14–20 s on the frozen tape copy (four stack starts), and the tape warm
  alone takes about 26 s on that copy under load. The live-scale warning
  stands: shadow attempt 1 needed about 21 minutes to crawl a 1.03 GB live
  tape under contention.

Money state is unchanged by this lane (measurement only): realized $2.20,
automated $0, fills 0. Nothing here flips the live intake; the cutover
decision stays Luc's at the Jan 2, 06:00Z gate, now with complete evidence.

All runs: measurement harness only. The live arm was not touched, no
`intake_mode` was written, and the live intake was not flipped. Every run
shared the box with the live lanes (load average roughly 2–10, including
one more VM replacement at 01:23Z that killed the first parity attempt;
the runs were restarted and completed).

Artifacts: `~/workspace/beezy/rust-evidence-2027-01-01/` (frozen tape copy,
per-run outcomes, parity analyses, stage budget reports, stress outputs).

---

## Gap 1 — Stages 1/2 metrics tooling and the Stage 3 boundary

**Defect.** Live mode wrote no `intake_metrics.json`, so Stage 1 (intake
screen) and Stage 2 (queue wait) were NO_DATA in every shadow attempt; and
the Stage 3 stamp (`t_eval_start − t_recv`) charged main-process assembly
to the IPC line.

**Fix (harness and shared stamping, live runner behavior unchanged).**

- `s2-intake` live mode now records Stage 1 / Stage 2 latencies
  (capped at 4,194,304 samples, overflow counted) and writes
  `intake_metrics.json` every 30 s and on shutdown when `--metrics-out`
  is passed. `shadow_launch.py` now passes `--metrics-out` on every
  shadow spawn, including reconnect respawns, and records the path in the
  session file.
- The intake stamps each dispatch envelope with `dispatched_mono_ns` at
  pop time. The core records it as `t_intake_dispatch` on every stage
  metric row (pool and early-exit paths). Stage 3 is now
  `t_recv − t_intake_dispatch` (UDS transport + core pickup). Assembly is
  reported separately as informational line 3a
  (`t_eval_start − t_recv`). Rows recorded before this stamp existed read
  Stage 3 NO_DATA instead of silently mischarging assembly; two new unit
  tests lock both behaviors in.
- A live-class queue-wait series (`queue_wait_live_ms`, non-snapshot
  frames only) is now emitted in both replay and live metrics, matching
  what `stage_budgets.py` already preferred.

**Measured (corrected stamps, tonight's runs).**

| Run | Stage 1 p95 (budget 15 ms) | Stage 2 live p95 (350 ms) | Stage 3 IPC p50 / p95 (25 ms) | Stage 3a assembly p50 / p95 (info) |
|---|---|---|---|---|
| Parity pregame, slow feed | 0.11 ms PASS | 2.09 ms PASS | 0.46 / 4.85 ms PASS | 196 / 459 ms |
| Parity live-game, slow feed | 0.12 ms PASS | 3.55 ms PASS | 0.50 / 9.61 ms PASS | 236 / 441 ms |
| Parity pregame, fast feed (40/s) | 0.12 ms PASS | 336.75 ms PASS | 303.54 / 797.81 ms FAIL | 176 / 424 ms |
| Stress 4,450/min fresh | 0.07 ms PASS | 68.29 ms PASS | 428.93 / 707.16 ms FAIL | 97 / 230 ms |
| Stress 8,900/min fresh | 0.06 ms PASS | 60.68 ms PASS | 315.36 / 619.03 ms FAIL | 76 / 164 ms |

Reading: the IPC hop is fast whenever the core loop is free to pick the
envelope up. Under sustained overload the Stage 3 span grows because the
single core loop is occupied in assembly (line 3a); that is a core
throughput fact, not a transport defect, and it is now visible as such
instead of being smeared across the old stamp (which read p95 413–705 ms
FAIL in the shadow attempts with no way to attribute it).

**Still unproven.** The live-mode metrics writer has not yet run in a real
shadow (no shadow was launched tonight; that was out of scope). The code
path is the same one replay mode uses, the writer is covered by the
build, and the next shadow run will emit `intake_metrics.json` from its
first 30 s. Stage 5 (broker) and the confirm lane remain UNMEASURED in
shadow by construction (the recording transport does not stamp them);
Stage 7b dry-sent remains NO_DATA until a quote-class frame is dry-sent
in a measured run.

## Gap 2 — Stage 4 pricing on a controlled common-input replay

**Method.** One recorded window (2027-01-02 00:30–00:45Z), 407 decided
RFQs from the live funnel DB, one frozen tape copy (the live file's full
content at 01:16Z, 187 MB, head 01:13:51Z; both readers warm from the
same bytes), one identical synthetic ESPN snapshot per mode. Python path:
the runner's own intake (serial worker). Rust path: `s2-intake` replay +
the same core over UDS. Label: **controlled common-input replay** —
never live parity (Kalshi partitions the live RFQ stream per connection).

The window's live-recorded context: of 12,703 funnel rows in the window,
11,877 were shed stale at intake and 419 deleted/evicted live; the 407
replayed rows are the ones the live runner actually decided. The replay
does not reproduce the live decisions (the live FV store, in-flight caps,
and tape state at receipt time are not part of the recorded inputs; the
replay's reason mix differs from the live-recorded mix for exactly those
reasons). The replay answers the parity question: given identical inputs
and state, do the two paths decide identically?

**Results.**

| Run | Both decided | Agreement (action / +reason / full record) | Divergences |
|---|---|---|---|
| Pregame snapshot, slow feed (1/s), production bounds | 405 | 405/405 = 100% | 2 intake sheds (STALE_AT_INTAKE), enumerated |
| Live-game snapshot, slow feed (1/s), production bounds | 398 | 398/398 = 100% | 9 intake sheds (STALE_AT_INTAKE), enumerated |
| Pregame snapshot, fast feed (40/s) | 57 | 57/57 = 100% | 350 intake sheds (queue-wait cap under backlog) |

Full divergence lists: `parity-pre-slow/parity_analysis.json`,
`parity-live/parity_analysis.json`, `parity-pre/parity_analysis.json`.
Every divergence is the same shape: the Rust intake shed the frame before
dispatch (reason recorded in its drop funnel); the Python worker, which
feeds serially with no queue, decided it. There were zero decision-logic
divergences in 860 frames decided by both paths across the three runs.

Reason mix (slow pregame run, both paths identical): FV_MISSING 341,
TIMING 34, SAME_GAME 25, QUANTITY_OUT_OF_RANGE 5, plus 2 sheds. No frame
in this window reached a quote in either path, so Stage 4b
(quote-eligible eval) is NO_DATA here; Stage 4 was exercised on the
stress corpus instead (below).

**Stage timings per path (slow pregame run).** Rust path, corrected
stamps: Stage 4 pool eval p50 2.6 ms / p95 54.6 ms (n=64 pool rows,
budget 850 ms PASS); end-to-end decided p50 200 ms / p95 557 ms
(budget 1,250 ms PASS). Python path: per-decision wall p50 184 ms /
p95 287 ms (serial, no queueing; 407 decisions in 75.5 s of worker wall).
The two end-to-end numbers are not the same measurement — the Rust
path's includes queueing, the Python worker's cannot queue — and are
reported side by side for exactly that reason.

**Why the fast-feed run shed 350.** The intake dispatches only frames
that waited ≤1.0 s in its queue (`pop_max_queue_wait_s`, SCREENS.md
design) and re-checks the 15 s freshness bound at pop. At 40 claims/s
into a core draining at ~2–4/s, frames cross the 1 s cap waiting and are
shed as STALE_AT_INTAKE. Raising the freshness bound to 3,600 s in a
control run changed nothing (344 sheds), confirming the queue-wait cap,
not the freshness bound, is the binding screen. This is the production
shed pattern reproduced faithfully: in the live window itself, 93.5% of
rows were shed the same way.

## Gap 3 — Fresh-flow throughput at and above the Step 2b peak

**Method.** Fresh (non-stale) claims only, built from recorded templates
whose legs resolve on the tape (the stress harness's resolved-only
filter), fed at a fixed rate for 120 s. Rust path: the stress replay
(intake + core) against the live tape. Python path: the same-rate feed
through the runner's own queue machinery (drop worker) against the
frozen tape; template filter difference disclosed in the artifact notes.

**Rust path results.**

| Feed | Frames | Intake Stage 1 p95 | Dispatched | Decided | Shed at intake | Decided rate | E2E decided p95 (1,250 ms) | Stage 4 p95 (850 ms) |
|---|---|---|---|---|---|---|---|---|
| 4,450/min (74.17/s) | 8,900 | 0.07 ms | 439 | 439 (408 pool + 31 early-exit) | 8,461 (95.1%) | ≈220/min | 1,099 ms PASS | 263 ms PASS |
| 8,900/min (148.33/s) | 17,800 | 0.06 ms | 459 | 459 (441 pool + 18 early-exit) | 17,341 (97.4%) | ≈224/min | 974 ms PASS | 204 ms PASS |

Lag and shed behavior: the intake never backpressured (Stage 1 flat,
peak RSS 12–18 MB, zero drop-buffer overflows). The queue-wait cap shed
the excess at the intake, so the core's queue never grew: dispatched
frames waited p95 61–68 ms. The decided rate is set entirely by the
core's serial assembly loop; doubling the feed moved it less than 5%.
Conservation was exact in both runs (dispatched = pool + early-exit;
intake drops = core drop funnel).

**Python path results (same feed rate, 4,450/min).** 8,900 fresh claims
fed over 119.99 s through the runner's own queue machinery (drop worker,
frozen tape): 416 decided (≈208/min), 8,484 shed (95.3%), every shed
STALE_AT_INTAKE at queue claim; drain finished 13.9 s after the feed
ended; per-decision wall p50 302 ms / p95 504 ms. The decided rate is
the Rust path's rate within noise (416 vs 439). The behavioral
difference is where the shed happens and what it costs: the Python
queue holds items until the serial consumer reaches them, so shed items
record queue waits of 20–128 s (dead long before discard), while the
Rust intake caps queue wait at 1 s, so dispatched frames waited p95
68 ms and the excess died at the intake in p95 0.07 ms of screening.
Counts close exactly: 416 + 8,484 = 8,900. Disclosure: the Python feed
cycled the full recorded-template pool (2,000 templates), because the
resolved-only filter judges quote freshness on the wall clock and
rejects every leg-set against a frozen tape (0/1,551); the Rust stress
runs applied the filter against the live tape as designed (224–334 of
1,551 leg-sets resolved). The decided-reason mixes differ for that
reason and are not compared; the rates are the comparison.

**Still unproven.** Sustained decided throughput above ~224/min is
unproven for the system as a whole on this box, on either intake: the
binding constraint is the Python core's assembly loop, and no replay can
raise it. A faster core (or a wider pool that actually parallelizes
assembly) is a build decision, not a measurement gap. Quote-class
throughput is also unproven: no quote-eligible frame occurred in any run
tonight (Stage 4b NO_DATA throughout), so send-path timing under load
rests on the Dec 30 stress stamp and the shadow design, not on tonight's
evidence.

## Gap 4 — Startup catch-up and live-game-state behavior

**Startup catch-up (measured).** Core warm (state build incl. tape
snapshot catch-up, recovery, pool fork) on the frozen copy: 14.0 s,
20.2 s, 19.7 s, 16.8 s across the four stack starts tonight.
Standalone tape warm on the same copy: TapeConsensus 25.9 s;
TapeSnapshotService `caught_up()` 25.5 s (construction 0.17 s; the warm
is the cost). The frozen copy (187 MB) is smaller than the 320 MB warm
tail, so these are whole-file warms; on the live file the warm reads the
last 320 MB. Live-scale data point of record: shadow attempt 1's core
needed about 21 minutes to crawl a 1.03 GB live tape under contention
(OPS-226-RUST-SHADOW-RERUN-2027-01-01.md). Both paths share this
machinery; catch-up is a common startup cost, not an intake difference.

**Live-game-state behavior (measured, with a named limit).** The
live-game run injected a snapshot marking games as in-progress and both
paths produced decisions identical to the all-pregame snapshot on every
common frame (398/398 agreement; the reason mix did not shift by a
single frame in either path). The TIMING abstains (34) fired identically
under both snapshots, so on this corpus the timing gate is driven by
tipoff/clock state, not by the snapshot's state field. Named limit: the
funnel records only each combo's earliest leg start, not a per-game
start map, so the synthetic live snapshot attaches approximate start
times (a game is marked started if any combo mentioning it had an
earliest leg start at or before the tape head; all 12 games in the
window were marked in-progress, including next-day games). A sharper
live-state discrimination test needs recorded per-game start times or a
recorded real ESPN snapshot from a live slate; neither survives in the
recorded material, so that test is stated as missing material, not
estimated. Behavior against the live ESPN poller on a real live slate
remains unproven by replay, by construction.

## What the gate still does not have

1. Any live two-connection evidence (structurally impossible; the
   replay above is the parity proof of record).
2. Quote-class / send-path timing under load (no quote-eligible frame
   in any recorded window or stress corpus tonight).
3. Stage 5 broker and confirm-lane stamps in shadow (unmeasured by
   design of the recording transport).
4. A live-mode metrics file from a real shadow run of the fixed
   harness (the writer is built and replay-proven; the next shadow
   emits it).
5. Stage 6 journal enqueue inside its 10 ms budget — measured at
   p95 101–172 ms in every run; a real core-side defect or a mis-set
   budget, now visible on correct stamps, for the gate to weigh.
6. Decided throughput above ~224/min on this box (core-bound).

## Code changed (wedge worktree, branch beezy-ops/ops-226-wedge-fix)

- `s2-intake/src/pipeline.rs`: dispatch stamp on the envelope; live-class
  queue-wait series; latency samples capped with an overflow counter.
- `s2-intake/src/replay.rs`: `queue_wait_live_ms` in replay metrics; new
  live-mode metrics emitter with the schema `stage_budgets.py` consumes.
- `s2-intake/src/main.rs`: live mode honors `--metrics-out` (30 s
  periodic write + final write on shutdown) and records latencies.
- `core_runtime.py`: stage rows carry `t_intake_dispatch` (pool and
  early-exit paths).
- `shadow_tools/stage_budgets.py`: Stage 3 = dispatch→recv only;
  assembly split to informational line 3a; legacy rows read NO_DATA.
- `shadow_tools/shadow_launch.py`: shadow spawns pass `--metrics-out`.
- `parity_replay.py`: window support on the Rust-stack path,
  `--espn-mode {pre,live}` shared by both paths, Python-path wall-clock
  decision timings, core warm time in the stack summary, drop-worker
  feed/drain timing block.
- `tests/test_shadow_tools.py`: stage-budget helper and assertions moved
  to the corrected boundary; two new tests (IPC-not-assembly; NO_DATA
  without the dispatch stamp). Package suite: 718 passed, 0 failed
  (shadow-tools subset 20 passed). Rust: `cargo build --release` clean,
  `cargo test --release` all suites pass.

The live arm, the live runner's behavior, and all caps are untouched.
