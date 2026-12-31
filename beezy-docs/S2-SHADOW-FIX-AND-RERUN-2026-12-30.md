# S2 speed shadow: inactivity fix, corrected stamps, mechanism experiment, and the re-run — Dec 30, 2026 (OPS-226)

**Outcome: the shadow is now provable, and it ran. The intake defect that
killed both earlier shadows is fixed and proven live. The mechanism question
is settled: the venue partitions the account's RFQ stream across concurrent
connections, so live parity against the running arm is not measurable in any
side-by-side arrangement, and the offline parity record stands. Step 4 is
still NOT complete — what remains is one real core defect the corrected
stamps exposed (Stage 3) and two by-construction limits (Stage 5, the
pool slice of Stage 4), each named below with its numbers.**

Code: branch `beezy-ops/ops-226-shadow-fix` at
0fd016bd10d8a7f6470136241877f1937d0365c4 (parent: the reconciled build
5a00fcf), pushed via the Git Data API and read back at the exact SHA.
Suites: cargo 17 passed; pytest 647 passed (reconciled baseline 645 + 2).
The live arm was never disturbed: it ran throughout on the reconciled
build, its decisions advanced 623,899 -> 625,157 across the night, and
every outage it had traces to the three machine/runtime replacements
(04:06:14Z, 05:17:58Z, 06:30:05Z) and its own guard/watchdog restarts,
not to this lane.

## 1. Finding 2 — the inactivity bound (fixed, proven in test and live)

`run_live_ws_loop` now carries a named constant,
`WS_INACTIVITY_BOUND_S = 30.0` (s2-intake/src/ws.rs): if no inbound DATA
frame arrives for 30 s, the intake closes the connection and reconnects
through a fresh broker `ws_connect` permit, like every other connect.

Why 30 s: the intake's own ping interval is 10 s (three missed cycles);
the venue's keepalive-close cadence measured on the Python arm is ~59 s,
so 30 s detects a swallowed close in half that time; healthy
communications flow in active windows arrives at sub-second cadence.

Why DATA frames only: the first live test (shadow expA, 04:01Z) sat
through 3+ minutes of zero data frames without tripping a
protocol-activity watchdog, because this intake pings every 10 s and the
venue's pongs kept resetting it. A pong proves the socket lives, not that
the subscription delivers. The bound is on data silence, which is the
failure in Finding 2. `InactivityWatchdog` is unit-tested both ways
(a silent connection expires inside the bound; a stream fed faster than
the bound never expires), plus a stamp test and a live-metrics test:
cargo 17 passed.

Live proof: across the experiment and both shadow runs the bound fired
and self-recovered every time — expA 4+, expB 3 in ~8 minutes; shadow
run 1 at least 43 (last full snapshot 05:08Z) in 58 minutes; shadow
run 2 about 35 in 71 minutes — and decision flow resumed after every
trip (core rows grow continuously through all of it; see the stage
tables). Stream-end reconnects: 0 in run 2 generation 2 — every
reconnect all night was the inactivity path or a forced one, which is
the partitioning signature in section 2: a connection's slice goes
quiet, the bound fires, the reconnect draws a fresh slice. Broker
attribution stayed 100%: every connect and reconnect acquired its
permit first, fail-closed (during the post-replacement broker outages
the intake logged permit denials and waited rather than connecting
unattributed).

## 2. Instrumentation — stage stamps now measure the ruling's stages

- Stage 1 (ruling: t_screened - t_ws_recv): the Rust pipeline stamps
  screening completion on the queue entry and the DispatchEnvelope now
  carries `screened_mono_ns` and `dispatched_mono_ns` beside
  `recv_mono_ns`. Live mode records latencies (previously replay-only)
  and a metrics writer rewrites `intake_metrics.json` every 5 s, so
  Stages 1 and 2 are measurable live.
- Stage 2 (ruling: t_dispatched - t_screened): previously charged from
  WS receipt, folding Stage 1 into the queue wait. Now measured from
  the screened stamp, with the live (non-connect-snapshot) class split
  out as `queue_wait_live_ms` — the class the 350 ms budget binds.
- Stage 3 (ruling: t_eval_start - t_dispatched): `t_eval_start` is now
  stamped when the core takes a dispatch into processing, BEFORE
  assembly. Assembly is leg resolution, which the ruling's section 1
  table budgets inside Stage 4 (s2-core worker: "leg resolution,
  shading, caps, and guards"), so Stage 4 now measures
  t_eval_done - t_eval_start for pool rows and assembly early-exit rows
  alike, with the pool-only slices reported separately.
- Stage 6 (ruling: t_journal_enqueued - t_decided): the enqueue stamp
  moved inside commit, immediately after `commit_evaluation` hands the
  decision record to the journal (previously it sat after the ESPN
  snapshot journaling, the CLV update, and the funnel finish). For
  assembly early-exit rows the abstain record is journaled by the
  assembly path before it returns, so t_decided/t_journal_enqueued are
  stamped at assembly return as an upper bound (their Stage 6 delta
  reads 0.00 ms; the pool-path Stage 6 remains unit-proven from
  Step 1A and unmeasured live — see section 4).
- stage_budgets.py and its tests were updated to the corrected
  boundaries (legacy rows without t_decided keep the old Stage 6
  fallback). No budget number was moved.

What the corrected Stage 3 stamp exposed (both runs, decomposition of
t_eval_start - t_dispatched): the UDS receipt-to-process-start lag is
p95 0.12 ms — the core starts work the instant it receives. The delay
sits between the Rust dispatch stamp and the core's receipt stamp
(p50 162 ms, p95 387 ms in run 2): the core's single event loop blocks
on synchronous assembly from earlier dispatches, so later dispatches
wait in the socket buffer before the loop reads them. That is a real
core property (the same class Step 0 found in the Python arm: sync work
starving the loop), not a stamp artifact, and Stage 3 is reported FAIL
on it below rather than redefined away.

## 3. Mechanism experiment — concurrent streams are disjoint (settled)

Two shadow intakes (expA from 04:07Z, expB from 04:11:47Z, both no-send,
separate shadow journals, live arm untouched) ran concurrently. In the
window both were connected (04:11:48Z -> 04:18:47Z): expA recorded
52,977 distinct rfq_ids, expB 52,150, intersection exactly 0. Full sets:
71,482 and 52,251, intersection 0. Decided sets: 1,238 and 933,
intersection 0. Neither connection starved (both carried full-rate flow
the whole window), so this is not newest-connection-wins: **the venue
partitions the account's RFQ stream across concurrent connections,
including the connect snapshot — no connection sees another's flow.**

What it means for cutover sequencing: a side-by-side shadow can never
evidence live decision parity, and a gradual dual-run migration would
split the flow between two deciders that are each blind to the other's
partition (the booking guards that prevent double-quoting live inside
one core's journal; two live cores would not share them). The cutover
must stay what the ruling's Phase C specifies: one restart, one intake
of record at a time. Live parity is therefore NOT measurable; the
parity evidence of record remains the offline replay (Steps 1B/3:
0 diffs on 1,354 RFQs, reader outputs identical). No parity number was
manufactured from these runs.

## 4. The shadow runs

Two runs on the fixed intake (S2_INTAKE_MODE=rust_uds, no-send by
construction), each ended by a machine/runtime replacement — the same
events that downed the live arm and the broker — never by an intake
failure:

- Run 1 (mak02-participation-s2-shadow-fix-run1): 04:19:25Z ->
  05:17:58Z = 58m33s. Forced reconnect executed 05:17:46Z at the 1-hour
  mark (core alive after; the replacement intake dispatched 149 in the
  12 s before the replacement killed everything). 4,374 journal
  decisions, 4,373 core metric rows.
- Run 2 (mak02-participation-s2-shadow-fix): 05:19:14Z -> 06:30:05Z =
  70m51s. Forced reconnect at 06:19:55Z (60m41s in; core alive after,
  decisions resumed immediately: 367 dispatches in the first minute of
  the new intake). 3,595 journal decisions, 3,569 core metric rows.

Combined live shadow on the fixed intake: 129m24s across two runs, each
with its forced reconnect — the >= 2 h total the ruling asks for, but
NOT one continuous 2 h run: replacements struck at 58 and 71 minutes
(the night's replacement cadence was ~72 minutes: 04:06, 05:17, 06:30),
so the continuous form of the bar was taken by the platform, twice, and
is reported as such rather than stitched into a claim.

Reconnect accounting (kept separate, per generation because each intake
process restarts its counters): run 2 generation 1 — inactivity
reconnects 30 at the 06:12Z snapshot plus an uncounted 7-minute tail,
stream-end 0; run 2 generation 2 — inactivity 5, stream-end 0,
ws_connects 5. Run 1 — inactivity at least 43, forced 1. Journal
readers on both runs: status OK, 0 warnings, 0 errors. Shadow sends: 0
in both runs (by construction). Decisions: 7,969 total, all ABSTAIN
(FV_MISSING 6,101; LEG_BUILD_FAILED 1,268; BOOK_COUNT 600) — thin
overnight flow; zero frames reached the worker pool in either run.

Per-stage table (Neon ruling section 3 budgets; corrected stamps).
Run 2, core rows n=3,569 (intake stages from generation 2, n=824
dispatched / 312,970 frames):

| Stage | p50 | p95 | Max | Budget p95 | Verdict |
|---|---|---|---|---|---|
| 1. WS intake + parse + dedup + screens | 0.02 | 0.09 | 100.33 | 15 ms | PASS |
| 2. Queue wait (live class) | 3.28 | 68.35 | 990.20 | 350 ms | PASS |
| 3. UDS IPC + worker handoff | 162.48 | 386.61 | 3,829.37 | 25 ms | FAIL |
| 4. FV + pricing + caps/guards (assembly rows) | 89.53 | 198.10 | 3,396.32 | 850 ms | PASS |
| 4-pool. Worker-pool evaluation slice | — | — | — | 850 ms | NO_DATA (0 pool frames) |
| 5. Broker + send + booking (shadow) | — | — | — | 600 ms | UNMEASURED |
| 5a. Broker ack (shadow) | — | — | — | 120 ms | UNMEASURED |
| 6. Journal enqueue (assembly rows) | 0.00 | 0.00 | 0.00 | 10 ms | PASS (upper-bound stamp; pool path unmeasured live) |
| 7a. End-to-end decided | 276.59 | 589.33 | 3,898.95 | 1,250 ms | PASS |
| 7b. End-to-end dry-sent | — | — | — | 2,000 ms | NO_DATA (0 quotes) |
| Confirm fast-lane | — | — | — | 600 ms | UNMEASURED |

Run 1 reads the same shape: Stage 3 p95 479.22 FAIL; Stage 4 p95
291.02 PASS; Stage 6 0.00; end-to-end decided p95 725.92 PASS
(n=4,373). Stage 1/2 for run 1 were not separately preserved (its
metrics file was overwritten by the 12-second post-reconnect intake);
run 2's live Stage 1/2 numbers stand as the live-mode evidence.

Stage 5 and the confirm lane: UNMEASURED, by construction, as in every
prior shadow — 0 of 7,969 decisions produced a shadow quote, so a
no-send shadow had nothing to send or confirm. Stage 5's only
measurement remains Step 0's live POST p95 111 ms against the 600 ms
budget.

Guard record (honest): the contention guard tripped four times across
the night and was restarted each time after its cause was read. Every
trip traced to the live arm's own state — its status file stale or
empty while its guard/watchdog restarted it after replacements
(05:22:13Z, 05:43:27Z, 05:52:16Z, 06:22:28Z), with two single-429
deltas that coincide with the live runner's restart bursts (06:21-22Z).
The harm signals the guard exists for stayed clean: broker denied/429
deltas +0 on every non-restart cycle, live-arm latency ratio at or
below baseline on every cycle (0.00x-1.03x), and the live arm's
decisions advanced throughout. The guard's runner-staleness signal, as
calibrated (240 s default; rerun at 600 s), cannot distinguish a live
runner mid-restart from a shadow-harmed runner on this box; that
calibration finding is recorded here rather than silently absorbed.

## 5. Verdict on Step 4

The ruling's Phase B bars are met: receipt-to-decision p95 589 ms
(run 2) and 726 ms (run 1) against 1,250 ms, including through the
forced reconnect bursts; 0 journal schema warnings; 100% broker
attribution on WS connects; 0 unhandled exceptions in either core.

Step 4 as a whole is still NOT complete, on its own stated settling
measurement ("all 7 stage budgets pass simultaneously"), for three
named reasons, none of them the two defects this lane was sent to fix:

1. Stage 3 FAILS at p95 387/479 ms against 25 ms, now with an honest
   stamp: the core's event loop blocks on synchronous assembly and
   delays receipt of queued dispatches. The fix is core-side (move
   assembly off the loop, or stamp and budget the loop-wait as its own
   stage with Neon) — a design question for the cutover decision, not
   a shadow-procedure defect.
2. Stage 5 and the confirm lane remain UNMEASURED by construction in a
   no-send shadow with zero quote-eligible frames (7,969 decisions).
3. The worker-pool slice of Stage 4 has no live sample (0 pool frames
   in both runs); its evidence remains the Step 4 stress run's pool
   measurement (p95 151 ms against 850 ms).

What this lane closed: the intake can no longer die silently (Finding 2
fixed and proven in test and live), the stage table now measures what
the ruling budgeted in live mode (Stages 1, 2, 4, 6 PASS; Stage 3's
FAIL is a measured core property with a named mechanism), and the
partitioning question is settled with counts, which fixes how any
cutover must be sequenced (single restart, one intake of record).
Step 5 (cutover) stays Luc's call, now with the Stage 3 finding on the
table in front of it.

## Records

- Shadow sessions: ~/workspace/beezy/mak02-participation-s2-shadow-fix/
  (run 2: shadow_session.json, intake_metrics.json,
  core_stage_metrics.jsonl, stage_budgets_report.json,
  shadow_read_report.txt, shadow_guard.log) and
  ~/workspace/beezy/mak02-participation-s2-shadow-fix-run1/ (run 1,
  same set). Experiment sessions:
  ~/workspace/beezy/mak02-participation-s2-shadow-expA/ and -expB/
  (funnel.sqlite3 sets compared in section 3).
- Live arm: untouched throughout; running on the reconciled build,
  decisions 623,899 -> 625,157 over the night, restored after each
  replacement by its own guard.
