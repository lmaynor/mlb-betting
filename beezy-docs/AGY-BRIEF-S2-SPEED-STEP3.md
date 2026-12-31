# AGY BRIEF: OPS-226 S2 pure-speed build, Step 3 — S2_INTAKE_MODE adapter (rust_uds intake client in s2-core)

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: Step 1B commits at tip).
Python: /home/hatch/workspace/.rw-venv/bin/python.
Spec: Neon ruling ~/workspace/beezy/argon-rulings/2026-12-30-s2-pure-speed-NEON-RULING.md,
section 4 Phase A and Step 3 of section 6. The Rust intake is
beezy-ops/mak02-participation/s2-intake (Step 2, commit bcf7687); its
lane protocol is implemented in src/ipc.rs / src/framing.rs — read them
and match the wire format exactly (4-byte big-endian length prefix +
one NDJSON object per frame; envelope fields as in the Step 2 brief).

Hard constraints:
- python_direct is UNTOUCHED: s2_runner.py's existing main loop, the
  DeadlineEventQueue path, and every default stay exactly as they are.
  All new code lives in new modules (core_runtime.py, intake_client.py;
  never s2_*.py at the package root, never edits to the frozen manifest
  set: candidate.py, journal.py, risk.py, engine.py, settlement.py,
  manifest.py). s2_engine.py edits are allowed only if the evaluate/
  commit seam from Step 1B needs a hook; prefer none.
- The live runner is NOT restarted or reconfigured; nothing deploys.
  Do NOT push. Full suite before/after; report both counts.

## Deliverables

1. intake_client.py — RustIntakeClient:
   - Connects to lifecycle.sock, work.sock, drops.sock in a socket dir
     (intake is the server; the client connects, with reconnect/backoff
     if intake is not up yet).
   - work.sock credit protocol: sends {"type":"credit","n":K}; initial
     K = pool size (from speed_core); each completed evaluation earns
     exactly one more credit. Receives dispatch envelopes
     {"type":"rfq", rfq_id, receipt_ts, created_ts, recv_mono_ns,
     is_connect_snapshot, msg}.
   - lifecycle.sock: receives verbatim lifecycle envelopes
     (quote_accepted / quote_executed / rfq_deleted-for-active) with
     receipt timestamps.
   - drops.sock: receives batched drop envelopes {"type":"drops",
     "drops":[...]}.
   - Framing reader/writer matching the Rust side byte-for-byte, with
     unit tests that round-trip against fixtures generated from the
     Rust framing code's test vectors if present (else construct from
     src/framing.rs semantics and cross-check by running the real
     s2-intake binary in replay mode against your client in an
     integration test — do that; it is the real contract test).
2. core_runtime.py — S2CoreRuntime (the rust_uds mode):
   - Selected by env S2_INTAKE_MODE=rust_uds (python_direct otherwise;
     this module is only entered when explicitly invoked:
     `python core_runtime.py --socket-dir D --state-dir S --tape P
     [--shadow]`; --shadow = dry-run sends through a recording fake
     transport, used by Step 4 and by the parity runs).
   - Startup: build S2Runner-equivalent state in the given state dir
     (journal = AsyncEventJournal(async_events=True) from
     journal_async.py, funnel, risk ledger, engine, tape =
     TapeSnapshotService), run engine hydration/recovery BEFORE the
     first credit is issued (ruling Phase C invariant, applied here:
     no credits until hydration completes), then connect the intake
     client and issue initial credits.
   - Dispatch flow: envelope -> main-process assembly (reuse
     S2Runner.handle_event's rfq path by composition: construct the
     S2Runner with its queue bypassed and call the same code the queue
     consumer calls — read s2_runner.py and mirror the exact call,
     including the admission dict fields the queue would supply, built
     from the envelope's receipt_ts / recv_mono_ns /
     is_connect_snapshot) -> evaluation in the speed_core pool ->
     commit in dispatch sequence order in the main process
     (commit_evaluation from Step 1B). If the Step 1B seam's shape
     makes the pool wiring force a behavior change, fall back to
     calling evaluate_rfq in-process (serial) through the same seam
     and say so plainly in your report; the adapter's external
     behavior (decisions, journal, funnel) must be identical either
     way.
   - Lifecycle flow: quote_accepted -> engine.on_quote_accepted with
     the envelope's timestamps (receipt_mono from recv_mono_ns);
     quote_executed -> the runner's existing execution handling;
     rfq_deleted-for-active -> the runner's existing deletion handling.
     Use the same calls the WS path makes today (find them in
     s2_runner.py / runner.py).
   - Drops flow: each drop record is journaled EXACTLY as the v2
     Python path journals its own drops: STALE_AT_INTAKE and
     RFQ_DELETED_EVICTED go through the same funnel-row + log-event
     shapes as S2Runner._record_stale_drops (reuse that code path by
     feeding it record dicts in the v2 shape — the Rust drop records
     were specified to mirror it; adapt field names in intake_client
     if needed, do not fork the journaling logic). DUPLICATE_AT_INTAKE
     and UNPARSED_AT_INTAKE (with rfq_id) produce a journal log event
     only (kind "s2_intake_drop", payload with reason and ages), never
     a funnel decision row.
   - Stage timing: per dispatched RFQ, record mono timestamps
     (CLOCK_MONOTONIC_RAW via time.clock_gettime) for t_dispatched
     (from envelope recv_mono_ns this is intake-side; core records
     t_recv, t_eval_start, t_eval_done, t_committed, t_journal_enqueued)
     into a per-run JSONL metrics file in the state dir
     (core_stage_metrics.jsonl). This feeds Step 4's budget table.
   - Shutdown: on SIGTERM, stop issuing credits, drain in-flight
     evaluations, flush the async journal, close cleanly.
3. Parity (extend parity_replay.py with a --rust-uds mode):
   - Run 1 (decisions): the Step 1B Cohort A corpus, frames
     reconstructed all-fresh (created_ts = received_ts - 1.0), driven
     (a) through the 5adb606 reference worktree (python serial path)
     and (b) through s2-intake replay mode -> core_runtime --shadow
     with a frozen tape copy. Compare per-RFQ outcomes AND the
     Jan 3 / Jan 20 reader outputs over both journals: 0 diffs.
   - Run 2 (drop accounting): a mixed corpus (the make_replay.py
     profile: 55% snapshot-stale, 35% fresh, 10% deleted) driven
     (a) through the branch tip's python_direct v2 path (in-process,
     the way parity_replay already drives handle_event, letting the
     v2 queue shed/evict) and (b) through the rust_uds stack. Compare
     the STALE_AT_INTAKE / RFQ_DELETED_EVICTED funnel rows (rfq_id,
     reason, drop_stage, venue_age_s within 0.5 s, queue_wait_s
     within 1.0 s — clock bases differ) and the decided outcomes for
     the fresh frames: 0 unexplained diffs (any tolerance-based match
     must be reported as such, with counts).
   - Report both runs' diff counts verbatim. Any unexplained diff:
     STOP and report the rows; do not tune to the harness silently.

Commits on the branch:
1. "OPS-226 S2 speed Step 3: intake_client + core_runtime (S2_INTAKE_MODE=rust_uds)"
2. "OPS-226 S2 speed Step 3: parity harness rust_uds mode (0-diff runs)"
Report: commit SHAs, suite counts, how the assembly/commit wiring was
done (pool vs serial fallback and why), both parity runs' results, and
any deviation.
