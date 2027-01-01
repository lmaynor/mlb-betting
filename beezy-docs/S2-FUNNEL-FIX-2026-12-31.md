# S2 funnel fix (OPS-226) — Dec 31, 2026

Lane executing Neon ruling ~/workspace/beezy/argon-rulings/2026-12-30-s2-funnel-NEON-RULING.md end to end.
Evidence: ~/workspace/beezy/S2-FUNNEL-SINCE-REARM-2026-12-30.md. Frozen terms, anchors, split policy,
caps, and pricing math unchanged. S2_INTAKE_MODE stays python_direct.

## P0 verdicts (read-only, Window A = Dec 31, 02:28:38Z onward; evidence window to 05:06Z)

### Check 1 — Fair-value liveness: NO lookup defect. The misses are legitimate.

Gate execution order (read in the deployed code, s2_runner.py on_rfq_created, then s2_decide.py
decide_s2): the runner builds every leg first (BestBook tape constituents, construction, prop
pricing, fallbacks). If any leg fails with "fv_missing", the decision is S2_ABSTAIN_FV_MISSING
before any decide_s2 gate runs. Only fully-built RFQs reach decide_s2's gates, in this order:
shape/quantity, leg count, same-game, bad leg input, timing, slate, staleness, book count, band,
margin floor, fee bound, per-quote cap, component bridge, ledger caps. FV presence is therefore
effectively the first gate, which is why FV_MISSING absorbs combos that would also have failed
later gates.

Sample and population (journal, Window A evidence window):
- 690 FV_MISSING rows confirmed, matching the evidence pack.
- 50-row random sample inspected leg by leg; full-690 aggregate computed the same way.
- 526 of 690 combos (76.2%) contain at least one built leg whose game was already in play or
  finished at decision time. Those combos were unquotable on timing regardless of fair value.
  Sample: 35 of 50 (70.0%).
- Exact failed-ticker diff on the 22 funnel-recorded FV_MISSING rows: the failed legs are
  dominated by exact player-prop tickers (KXNBAPTS / KXNBAREB / KXNBAAST / KXNBA3PT and the
  PROT families) on the Dec 30 evening games, which were in play during Window A, when exact
  prop books are unposted on BestBook; plus in-play game legs (KXNBAGAME-26DEC30NOPDET-DET,
  three rows) whose tape constituents had rolled off.
- The one next-day game-leg failure, KXNBAGAME-26DEC31SASCHA-SAS (one row), is not a mapping
  defect: SASCHA legs build in 85+ other journal decisions (book count, staleness, timing,
  leg-build outcomes), and NOPDET legs build across 3,000+ decisions including one QUOTE. Both
  mappings exist and work; the Window A failures are transient tape absences on in-play games
  and one not-yet-posted next-day game at 3 AM ET.
- No patch is warranted. Proceeding to the build.

### Check 2 — Shed decomposition: host-side starvation is the dominant identified mechanism.

Funnel store, Window A evidence window, STALE_AT_INTAKE rows (unique by rfq_id; the store's
primary key is rfq_id): 75,745 unique RFQs shed (evidence said 75,711; the small delta is the
window edge basis). All 75,745 carry a venue created_ts (basis = venue_created_ts).

By venue_age_at_recv (receipt_ts minus venue created_ts):
- Arrived fresh (age at receipt <= 15s), shed later at the queue pop-time recheck: 33,181 (43.8%).
- 15-30s: 19,094 (25.2%). 30-60s: 13,999 (18.5%). 60-300s: 9,471 (12.5%). Over 300s: 0.
- Drop stage agrees: 33,180 queue-stage sheds vs 42,565 intake-stage sheds; the intake-stage
  count matches the arrived-stale population (42,564) to within one row.

Reading: 43.8% of unique sheds arrived inside the freshness bound and aged past it waiting in
the serial queue. The arrived-stale remainder concentrates at 15-60s with no tail beyond 300s,
which argues against reconnect snapshots of long-standing RFQs dominating (those would arrive
hundreds to thousands of seconds old); it is consistent with frames waiting in the socket buffer
behind serial main-loop work before their receipt stamp. Either way the lag is host-side.

Clock offset: in-data, venue_age_at_recv goes negative to -1.03s with the 5th percentile at
+0.03s, bounding host-vs-venue skew to about a second. Live check against the Kalshi API Date
header (3 samples): the venue clock runs +0.5 to +0.7s ahead of the host, so measured venue ages
understate true venue age by roughly half a second. Immaterial against a 15s bound, and
conservative in the safe direction for the gate that matters at send time. Not a cause of the
shed rate.

Conservation note for the build: the +738 break is on the decided side. Shed and evicted rows
always get funnel rows; decided RFQs mostly only bump the funnel class-count table under the
retention rule (only 92 of 830 Window A decisions have funnel rows). True duplicate arrivals are
invisible in the current stores: a repeat arrival of an already-decided rfq_id returns from
on_rfq_created's journal check with no funnel record at all.

## BUILD + PROOF (Dec 31, 2026) — built and proven, NOT deployed

Branch `beezy-ops/ops-226-funnel-fix` in new worktree `~/workspace/mlb-betting-ops226-funnel`,
off live base 5a00fcf. Code commit 5151d55553e36bd72d074d78a90a3e30945fcf2e; manifest re-freeze
commit 2fe97a24e87ff7c5536a945ed27346b20e682d51 (branch tip). The live worktree, the running
service, and the live state dir were not touched. S2_INTAKE_MODE stays python_direct; the Rust
boundary is not engaged. decide_s2, pricing math, anchors, split policy, and caps are unchanged
(s2_decide.py untouched). Code written by agy (gemini-4-hydrogen), reviewed line by line, and
verified by the parent lane.

### (a) Dedup-before-freshness + full timestamping (admission.py, journal.py, kalshi_transport.py)
- DeadlineEventQueue gained an opt-in claim-once set (claim_limit=100_000 in the S2 wiring;
  default off, so S1/control behavior is unchanged). Inside put_rfq_status / the new
  admit_rfq, the claim runs FIRST, under the same queue lock as the tombstone and venue-age
  checks: a second arrival of an rfq_id (reconnect replay or re-poll) returns "duplicate",
  appends a DUPLICATE_RFQ drop record, and is journaled by the main loop as an aggregated
  `dup_ignored` journal event (count + up to 50 rfq_ids per batch). Duplicates never get a
  funnel outcome row. A "full" (queue-full) result releases the claim, so a later re-arrival
  can still be processed; stale/deleted outcomes keep the claim (an outcome was recorded).
- put_rfq_status was split into admit_rfq (claim + tombstone + freshness) and
  enqueue_admitted (tombstone re-check + heap push) for the drain path; the legacy composed
  method keeps its exact prior behavior when the claim is inactive.
- Deadline-expired queue sheds, previously counted only, now also emit a DEADLINE_EXPIRED
  drop record (canonical outcome shed_stale).
- Timestamps: every canonical outcome record (journal funnel_outcomes) carries created_ts
  (venue), ws_recv_ts (wall-clock stamp applied by S2PrefilterWrapper at WS read),
  eval_start_ts, decided_ts, and clock_offset_s. The offset comes from a new
  ServerClockTracker on KalshiRFQTransport, fed by a startup measurement
  (measure_server_clock_offset against /exchange/status via the client session) and by Date
  headers on KalshiAPIError responses thereafter; when no measurement exists the field is
  null, never invented.

### (b) Single-writer canonical funnel accounting (journal.py, runner.py, s2_runner.py)
- New tables in the decision journal itself: funnel_claims (one row per unique claimed RFQ)
  and funnel_outcomes (rfq_id PRIMARY KEY, INSERT OR IGNORE, first writer wins). Every
  unique RFQ gets exactly one canonical outcome: shed_stale (STALE_AT_INTAKE /
  DEADLINE_EXPIRED), evicted_deleted (RFQ_DELETED_EVICTED), fast_abstained, or decided.
  Emission goes through Journal.record_funnel_outcome, called from the runner paths that
  already write decisions (_record_abstain_with_funnel, the engine path in on_rfq_created),
  from record_fast_abstain, and from record_drop_outcomes at the loop's stale-drop drain.
- funnel_rfqs consumers keep working: retention-bumped rows now materialize at decision
  finish (the class-count bump is reversed with n=-1 in the same step), so every decided
  RFQ has a funnel row and decided rows carry consensus_coverage as before.
- Hourly conservation assertion: check_funnel_conservation (hour boundary) computes
  received_unique == shed_stale + evicted_deleted + fast_abstained + decided + in_flight
  from the journal tables, journals an `s2_funnel_conservation` event with every count
  (including in_flight and orphan_outcomes), and logs at warning level whenever the
  discrepancy or the orphan count is nonzero. Nothing passes silently.

### (c) Hoisted fast screens (s2_runner.fast_screen) — with every narrowing named
The screen runs the runner's OWN _build_leg_inputs_partial (same code, same tape snapshot,
same ESPN snapshot) and then decide_s2's pure gates with ledger=None, components=None. It
abstains only with a reason produced before the component-bridge and ledger gates, which
the full engine reaches identically on the same inputs. Screen precedence matches the live
path exactly because it reuses the live code: leg-build/FV presence (with the runner's own
fv_missing -> book_count -> leg-build-failed selection, factored into _leg_fail_reason and
used by both paths), then shape/quantity, leg count, same-game, bad leg input, timing,
slate, staleness, book count, band, margin floor, fee bound, per-quote cap (decide_s2's own
pre_quote_check against the runner's live s2_cfg, i.e. the $5 canary cap while the marker
applies, $25 otherwise — the same config object the engine reads). Narrowings (each one
falls through to the full engine instead of abstaining):
1. ESPN-snapshot-stale abstain is NOT screened: when the snapshot is stale at screen time
   the RFQ falls through (a refreshed snapshot could change the engine's verdict).
2. Any leg build that would consult ParlayAPI (prop anchor or game-leg fallback) is NOT
   screened: a thread-local guard counts consults during screen builds and suppresses the
   fetch; any consult marks the build non-screenable. Parlay's cache can expire between
   screen and engine, so its results are not snapshot-identical.
3. S2_STALE_INPUT is honored only on the over-age side; if any leg's source_ts is in the
   future at screen time, fall through (age < 0 is not monotone — the engine may see it
   as fresh).
4. S2_TIMING is honored only for non-pregame legs or the too-close side
   (minutes_out < window_min); the too-far side (minutes_out > window_max) falls through
   because the window opens with time.
5. Engine pre-gates are not screened: killed / integrity halt / envelope halt / parked
   read outage / quotes-stop / fee-reconciler pause all fall through so the engine
   produces those outcomes itself.
6. QUOTE results and the component-bridge gate are never screened (bridge and ledger
   state are not visible to the screen); survivors go to the full engine untouched.

### (d) Non-blocking WS drain (runner.py, s2_runner.py)
- WSEventPrefilter gained an optional rfq_created_sink: when wired (S2 main only), NBA
  rfq_created frames are handed to an IntakeDrain (bounded 50k queue; overflow counted,
  never blocking) and the WS thread returns immediately. All other frame types keep the
  existing WS-thread handling.
- The drain thread runs process_rfq_created_intake: admission classification, claim +
  freshness via admit_rfq, the fast screen, and enqueue_admitted for survivors. It does
  no journal or funnel writes; outcomes (claims, dups, fast abstains) go into an
  IntakeOutcomeSink that run_s2_loop drains every iteration (record_intake_outcomes),
  plus a final drain before shutdown. The drain thread therefore never shares a thread
  with decision commits, and the WS reader never waits on the serial worker.

### Proof — deterministic replay parity (parity_replay.py, extended)
The harness gained --window-start/--window-end (loads funnel rows with legs_json in the
window), --intake-mode intake (drives the real prefilter -> queue -> drain-processing ->
handle_event path), and per-side --ref-fast-screen/--cand-fast-screen. Both runs below use
the NEW code in intake mode; the only difference is screens off (ref) vs on (cand), on a
frozen copy of the live BestBook tape. Replay artifacts:
~/workspace/beezy/s2-funnel-replay/windowA/ and .../windowB/ (logs + outcome JSONs +
parity_diff.json).

- Window A (Dec 31, 02:28:38Z-05:06Z): 92 journaled rows, 91 unique claimed. Ref: 91
  decided. Cand: 72 fast_abstained + 19 decided (including the window's 1 QUOTE, which
  correctly fell through and quoted). Outcome diffs: 0 (action, canonical reason,
  fair_no, quote_price, resolved_quantity, eligibility_json all compared). Reader rollup
  diffs: none. Reason mix identical (63 FV_MISSING, 18 TIMING, 8 STALE_INPUT,
  1 OUT_OF_BAND, 1 QUOTE, 1 undecided in both).
- Window B (Dec 30, 20:01Z-00:30:25Z): 2,121 journaled rows, 2,115 unique claimed (6 rows
  are admission-filter exclusions, identical in both paths, holding no claim by design).
  Ref: 2,115 decided. Cand: 2,115 fast_abstained (under the frozen replay tape every
  replayed RFQ abstains at a screenable gate). Outcome diffs: 0. Reader rollup diffs:
  none. Reason mix identical (1,990 FV_MISSING, 100 TIMING, 16 SAME_GAME,
  9 QUANTITY_OUT_OF_RANGE).
- Conservation on replay (all four runs): received_unique == shed_stale + evicted_deleted
  + fast_abstained + decided exactly, discrepancy 0, in_flight 0, orphan_outcomes 0.
  Shed/evicted counts are 0 in replay because reconstructed messages carry no venue
  created_ts, so the freshness check uses the receipt fallback (age 0) and nothing sheds;
  the shed/evicted accounting paths are covered by the unit tests below and by the
  pipeline conservation test. Live, shed and evicted RFQs flow through the same
  record_drop_outcomes emitter the replay exercises for fast abstains, and any claimed
  RFQ without an outcome shows up as named in_flight in the hourly assertion rather than
  passing silently.

### Proof — test suite
Full suite (`.minutes-venv` python, the production runtime) on the final tree:
656 passed, 2 skipped, 0 failed. Clean 5a00fcf baseline: 645 passed, 2 skipped.
Delta: +11 new tests in tests/test_s2_funnel_canonical.py (claim-before-stale ordering,
claim release on full, admit/enqueue split, journal conservation math incl. orphans,
six fast-screen parity cases against handle_event, and an end-to-end intake pipeline
conservation test), all passing. Three existing tests were updated for intentional
schema/behavior changes and pass: test_admission.py (drop records gained the ws_recv_ts
key), test_s2_funnel_banking.py and test_funnel_banking.py (decided RFQs now materialize
their funnel row; class-count totals net to 0). journal.py is a manifest-frozen file, so
manifest.json was re-frozen after the code commit (manifest.py verify: MANIFEST OK),
following the established OPS-223 amendment pattern.

### Not done / left for the deploy lane
No push, no deploy, no restart. The live arm still runs 5a00fcf. Known accepted
behaviors: the clock offset refreshes at startup and on venue error responses only
(success responses do not surface headers through KalshiClient.request); duplicates are
journaled as one aggregated dup_ignored event per sink drain, not one event per frame;
an RFQ claimed in the final milliseconds before an hourly assertion lands in the next
hour's claim window (claim_ts governs), which the assertion handles by construction.

## DEPLOY (Dec 31, 2026) — deployed live, verified in the journal

Deployed tip: `2fe97a24e87ff7c5536a945ed27346b20e682d51` (branch
`beezy-ops/ops-226-funnel-fix`), now the detached HEAD of the live worktree
`~/workspace/mlb-betting-mak02-participation`. Frozen terms, caps, and pricing
unchanged; `S2_INTAKE_MODE` stays python_direct.

### Pre-checks (06:19-06:21Z, all passed before anything was touched)
- Broker: `kalshi-rate-broker.service` active (MainPID 2162, up since
  05:20:45Z); the broker socket at
  `~/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock` accepted a
  direct Unix-socket connection.
- Kill latch, read the way the guard reads it (`health_check.read_kill_state`
  on the live journal): `(False, None)` — untripped.
- Shard balances through the runner's own read path (latest
  `s2_shard_balance` journal event, 06:19:16Z): total cash $405.4699;
  breakdown shard 0 $80.4699, shard 1 (quoting shard) $300.0000, shard 2
  $0.0000, shard 3 $25.0000.
- Tape freshness through `TapeConsensus` on the default BestBook tape:
  head_ts 06:21:10Z, age 2.3 s at the 06:21:13Z check — live and flowing.

### Checkout switch (06:21:30Z)
- `git checkout --detach 2fe97a24e87ff7c5536a945ed27346b20e682d51` in the live
  worktree. HEAD verified at exactly that tip. The 15 pre-existing unrelated
  working-tree deletions are exactly the same 15 after the switch (listed in
  `git status` before and after; none of the deleted paths is touched by the
  deploy diff) and nothing else in the tree changed.
- Deployed files verified by reading them, not just the git ref, and by
  sha256 against the source worktree (all MATCH): journal.py carries the
  `funnel_claims` / `funnel_outcomes` tables, `record_funnel_outcome`, and
  the conservation aggregation; admission.py carries the claim-once dedup
  (`_claim_locked`, `claim_limit`, `admit_rfq` returning "duplicate");
  s2_runner.py carries `fast_screen`, `record_fast_abstain`, and the
  `IntakeDrain` / `rfq_created_sink` wiring (runner.py sink side also
  present); manifest.json matches.

### Restart through the guard — and a VM replacement mid-verification
- First restart: service stopped 06:21:30Z, then
  `s2_service_guard.py --ensure` → `service_guard_restored`
  {actions: ["service_started"]}, exit 0; `ops-226-runner.service` active
  06:21:39Z, MainPID 15706.
- At ~06:30Z the VM was replaced (uptime 1 min at 06:31:02Z; the systemd
  unit was wiped from /etc — the known replacement pattern, not a code
  fault). The checkout, the state dir, and the deployed tip survived. The
  guard was run again: `s2_service_guard.py --ensure` →
  `service_guard_restored` {actions: ["unit_installed", "service_started"]},
  exit 0; service active 06:31:09Z, MainPID 1845, still on the deployed tip.
  No rollback was needed at any point: every start on the new code armed
  cleanly (below).

### Post-restart journal evidence (both starts on the new code)
- Start 1: 06:21:46Z `s2_canary_cap_applied` {per_quote_cap: 5.0,
  standing_per_quote_cap: 25.0, marker: canary_5usd.active} — the $5 canary
  bound is in force. 06:21:58Z `s2_shard_balance` shard 1 $300.0, total
  $405.4699. 06:21:59Z `s2_recovery_protocol` clean: killed false, 0 orphan
  reservations released, 0 flagged, all quote-state counts 0, unresolved 0.
  06:22:48Z `s2_runner_start` {armed: true}. One transient venue 429 on a
  startup balance read was absorbed by the read-budget backoff
  (`s2_read_retry_backoff`, then successful balance reads) — same pattern as
  the Dec 30 re-arm; no kill resulted.
- Start 2 (after the VM replacement): 06:31:12Z `s2_canary_cap_applied`
  {per_quote_cap: 5.0}; 06:31:19Z `s2_shard_balance` shard 1 $300.0, total
  $405.4699; 06:31:19Z `s2_recovery_protocol` clean (killed false, 0
  orphans, 0 unresolved); 06:32:28Z `s2_runner_start` {armed: true}.
- Decisions flowing, advancing over 10+ minutes on start 2 (low-flow
  overnight window, ~1-7 decisions/min, consistent with start 1's rate):
  sample A 06:37:30Z — 32 decisions since start 2, journal total 625,189,
  latest decision 06:36:09Z; sample B 06:42:14Z — 33 decisions since start
  2, journal total 625,191, latest decision 06:42:20Z; runner_status.json
  state RUNNING, decisions_total 625,190 at 06:39:12Z, killed false.
  (Pre-deploy baseline: journal total 625,145 at 06:19:06Z.)
- Canonical accounting live: `funnel_claims` and `funnel_outcomes` rows are
  being written continuously. Totals at sample B (06:42:14Z): 4,573 claims;
  outcomes — decided 10, fast_abstained 37, shed_stale 3,030,
  evicted_deleted 2,438 (first-writer-wins rows; the claim/outcome gap is
  in-flight claims whose outcomes had not yet materialized). At least one
  fast_abstained outcome is confirmed: e.g. rfq a7800138-3d86-4b02-b87a-
  d926b9262418, outcome fast_abstained, reason S2_ABSTAIN_FV_MISSING, with
  created_ts / ws_recv_ts / eval_start_ts / decided_ts and
  clock_offset_s 0.6186 all populated. Latest outcome recorded 06:42:35Z.
- Hourly conservation: no `s2_funnel_conservation` event yet. By
  construction (`check_funnel_conservation` in s2_runner.py) the first one
  fires at the first hour boundary after the start: 07:00:00Z.
- Kill: zero `kill_tripped` events since the deploy; kill state re-read at
  sample B: `(False, None)`. Latest post-deploy `s2_shard_balance`
  (06:38:24Z): shard 1 $300.0, total cash $405.4699 — unchanged.

## CLAIM-BOUNDARY FIX (Dec 31, 2026) — built, proven, deployed live, proven live

Deployed tip: `0d290bb` (branch `beezy-ops/ops-226-funnel-fix`), detached HEAD of the
live worktree `~/workspace/mlb-betting-mak02-participation`. Commits on top of 2fe97a2:
5f22185 (claim-boundary fix), 207c5b1 (manifest re-freeze), 09504f4 (bulk reconciliation +
orphan-claim synthesis), dc298c7 (manifest re-freeze), d7b03bd (bulk hot-path writes),
0d290bb (manifest re-freeze). Frozen terms, caps, pricing, decide_s2 untouched;
S2_INTAKE_MODE stays python_direct. Code written by agy (gemini-4-hydrogen) and reviewed
line by line; the throughput iteration (d7b03bd) was written by the parent lane under
live crash-loop time pressure and is byte-reviewed in this section.

### Traced leak paths and the fix per path
1. Orphan outcomes (outcomes with no claim): 1,701 at the 07:01:56Z conservation event
   (852 evicted_deleted, 799 shed_stale, ~50 decided), growing to 7,695 by 07:44Z.
   record_drop_outcomes emitted funnel outcomes for admission-queue drop records with no
   guarantee a journal claim existed; any drop record whose intake path never journaled
   a claim (claims only reach the journal through the intake sink) became a permanent
   orphan. FIX: S2Runner._emit_funnel_outcome now calls journal.record_funnel_claim
   (INSERT OR IGNORE) in the same write path before every outcome, using the drop
   record's own created/ws_recv timestamps (claim_ts = receipt_ts, else shed_ts) for
   drop outcomes. Every emitter goes through _emit_funnel_outcome, so orphan outcomes
   are structurally impossible on new writes. Legacy orphan rows already in the live
   journal are repaired by the startup reconciliation (path 5), which synthesizes their
   claims from the outcome rows' own timestamps.
2. Queue-full claim release: enqueue_admitted released the in-memory claim, but the
   intake path had no explicit same-path release and no test pinned it. FIX: public
   DeadlineEventQueue.release_claim / has_claim added; process_rfq_created_intake's
   "full" fall-through now explicitly releases the claim in the same path that drops
   the frame, so the claim never persists (no journal claim is written for a full drop,
   verified by test). A later re-arrival of the same RFQ is admitted fresh, not treated
   as a duplicate.
3. Deadline-expired sheds in DeadlineEventQueue._pop_next_locked already produced
   DEADLINE_EXPIRED drop records, but their outcomes orphaned the same way as path 1 and
   were lost entirely if the process died before the funnel-flush drain. FIX: the
   claim-ensuring emission of path 1 (outcome class shed_stale, reason stays
   DEADLINE_EXPIRED, never relabeled STALE_AT_INTAKE), plus run_s2_loop's finally block
   now drains pending queue drop records into record_drop_outcomes before
   shutdown_cleanup closes the journal.
4. Main-loop claimed exits with no outcome: S2Runner.handle_event's parked-read-outage
   drop, the already-decided pre-check return, and S2Runner.on_rfq_created's
   unparseable drop, non-NBA drop, already-decided return, and fee-reconciler-paused
   return all exited claimed RFQs silently. FIX: new S2Runner._resolve_claimed_drop
   emits the truthful canonical outcome ONLY when a journal claim exists and has no
   outcome yet (never creates claims for unclaimed direct calls): parked ->
   fast_abstained / S2_PARKED_READ_OUTAGE; unparseable -> fast_abstained /
   S2_UNPARSEABLE_RFQ; non-NBA -> fast_abstained / S2_ABSTAIN_NOT_NBA; fee-paused ->
   fast_abstained / S2_FEE_RECONCILIATION_PAUSED; already-decided -> decided with the
   existing decision's own reason and action.
5. Restart-stranded claims: 2,523 claims with no outcome and no journal decision at
   last count (connect-burst claims whose queue/sink state died with the process).
   FIX: S2Runner.reconcile_stranded_funnel_claims runs unconditionally at
   run_s2_loop start with cutoff = loop-start time (current-process claims, claim_ts
   >= start, are never touched): each older unresolved claim gets decided (the journal
   decision's reason/action) when a decision exists, else shed_stale /
   RESTART_STRANDED_CLAIM; orphan outcomes get synthesized claims (path 1). Journaled
   as s2_funnel_restart_reconciliation. First live run (07:48:54Z start): reconciled
   3,590 (decided 1, shed 3,589) and synthesized 7,695 orphan claims; later crash-loop
   starts reconciled 877 and 3,884 more.
6. Intake-drain bounded handoff overflow (IntakeDrain.submit full at 50k): traced and
   cleared — the frame is dropped BEFORE any claim exists (claims are taken in the
   drain thread), so it cannot strand a claim; a venue redelivery is processed fresh.
   No change.
7. Throughput wedge found during the first redeploy (the one allowed iteration): the
   first claim-boundary build (207c5b1) crash-looped — watchdog stack (07:53Z) shows
   the main thread inside record_intake_outcomes -> record_funnel_claim; per-record
   journal commits (~150 ms each on the live DB) across thousand-row sink/drop batches
   wedged iterations past the 240 s liveness bound (exits 07:53:03Z and 07:58:06Z,
   systemd restarts between). FIX (d7b03bd): the two batch hot paths now write in ONE
   transaction each — record_intake_outcomes bulk-inserts claims via
   Journal.record_funnel_claims_bulk; record_drop_outcomes bulk-inserts claims then
   outcomes via record_funnel_claims_bulk / record_funnel_outcomes_bulk (same rows,
   same first-writer-wins semantics). The reconciliation was bulked the same way in
   09504f4 after its first per-claim form measured ~6 claims/s live (would have blocked
   loop start ~20 min on 7,692 stranded claims). After the fix the 08:05:46Z start has
   run with NRestarts=0 through the 09:00Z conservation event.

### Proof
- New tests: tests/test_s2_claim_boundary.py, 8 tests (orphan-outcome path,
  deadline-expired path, queue-full path, restart-stranded path incl. current-process
  claim exclusion, claimed non-NBA drop, claimed fee-pause drop, end-state conservation,
  orphan-claim synthesis). All 8 fail individually on the pre-fix code (verified by
  stashing the fix: 7 failed + the synthesis test added with the iteration) and pass on
  the final code.
- Full suite on the final tree (dc298c7 code + d7b03bd): 664 passed, 2 skipped,
  0 failed (baseline 656 passed / 2 skipped; delta +8 new tests). Intermediate trees:
  663 passed / 2 skipped before the synthesis test.
- Replay parity (parity_replay.py, intake mode, screens off vs on, frozen tape):
  Window A (Dec 31, 02:28:38Z-05:06Z): 92 rows, outcome diffs 0, reader diffs none;
  conservation both sides discrepancy 0, in_flight 0, orphan_outcomes 0.
  Window B (Dec 30, 20:01Z-00:30:25Z): 2,121 rows, outcome diffs 0, reader diffs none;
  conservation both sides discrepancy 0, in_flight 0, orphan_outcomes 0.
  Window A re-run on the final bulk-write tree (0d290bb): outcome diffs 0 again
  (write batching changes no compared field). Artifacts:
  ~/workspace/beezy/s2-claim-boundary-replay/windowA/, .../windowB/, .../windowA-final/.

### Redeploy evidence (final, tip 0d290bb)
- Pre-checks (repeated before each deploy, all passed): kalshi-rate-broker.service
  active; kill latch via health_check.read_kill_state = (False, None); shard balances
  via the runner's read path: shard 1 $300.00, total $405.4699 (unchanged at 09:00:39Z
  poll); tape fresh (BestBook file mtime age ~1-2 s at each check).
- Checkout: git checkout --detach 0d290bb in the live worktree; the 15 pre-existing
  working-tree deletions byte-identical before and after every switch; deployed files
  sha256-verified against the source worktree (journal.py, s2_runner.py, admission.py,
  runner.py, manifest.json all MATCH); manifest verify True in the live tree.
- Restart: s2_service_guard.py --ensure -> service_guard_restored
  {actions: ["service_started"]}, exit 0; ops-226-runner.service active 08:05:46Z,
  MainPID 5733, NRestarts=0 since.
- Post-start journal: 08:05:48Z s2_canary_cap_applied {per_quote_cap: 5.0};
  recovery clean; s2_runner_start 08:06:21Z {armed: true}; reconciliation at this
  start found nothing stranded (previous starts had cleared the backlog), unresolved
  claims 0 and orphan outcomes 0 from 08:09Z onward; decisions flowing (journal total
  625,710 at 08:02Z under the crash-looping build -> 626,172 at 09:02Z; latest
  s2_shard_balance 09:00:39Z shard 1 $300.00, total $405.4699; runner_status RUNNING,
  killed false).

### Live conservation verdict
First s2_funnel_conservation event on the final code, 09:00:04Z (journaled 09:00:00Z):
{"since_ts": null, "until_ts": null, "received_unique": 35082, "shed_stale": 25603,
"evicted_deleted": 8452, "fast_abstained": 778, "decided": 249, "in_flight": 0,
"orphan_outcomes": 0, "discrepancy": 0} — logged at info level (the assertion passes
clean). Compare the pre-fix event (07:01:56Z): received_unique 9,079, in_flight 3,621,
orphan_outcomes 1,701. The arithmetic closes without netting: 25,603 + 8,452 + 778 +
249 = 35,082 exactly, with in_flight genuinely 0 (not bounded-and-falling — zero) and
orphan_outcomes structurally 0. The arm stays running on 0d290bb.

## SETTLING MEASUREMENT (Jan 1, 2027) — gate read for the Dec 31, 2026 20:00Z to Jan 1, 2027 01:00Z slate

The canary-sizing deadlock branch did not materialize as defined in the ruling: plumbing does not pass, 1 candidate did price (QUOTE), and per-quote-cap abstains are 65 of 86 candidates reaching pricing (75.6%), not ~100% of in-band candidates with 0 priced. No "canary-sizing deadlock" verdict is entered. Scorer: `python3 ~/workspace/beezy/s2_gate_score.py` with its defaults, exactly the slate window above, reading the live journal read-only at ~/workspace/beezy/mak02-participation-s2/journal.sqlite3. It completed cleanly (GATE_SCORE_DONE, exit 0); no script changes were needed. Deployed tip read from this report's latest section before scoring: CLAIM-BOUNDARY FIX tip `0d290bb` (branch `beezy-ops/ops-226-funnel-fix`). T_fresh was not amended, regardless of the trigger result below.

Population in window: received_unique 90,859 unique claimed RFQs; canonical outcomes: shed_stale 78,681, evicted_deleted 3,395, fast_abstained 8,279, decided 504; unresolved older than 120s at window end 0, in-flight tail 0.

### Accounting & Plumbing Pass — FAIL

Ruling text: "0 funnel-vs-journal discrepancy across 100% of unique RFQs; steady-state unique >15s shed rate <10%; evicted_deleted among screen-passing candidate-eligible RFQs <15%; candidate receipt-to-decision ≤500 ms p95 and venue_age at POST /quotes ≤5.0s p95."

Numbers:
- Conservation discrepancy and orphan outcomes: 3 `s2_funnel_conservation` events in the window, discrepancies [0, 0, 0], orphan_outcomes [0, 0, 0]. The accounting component passes on its own.
- Steady-state unique >15s shed rate: as scored, fresh arrivals lost to shed_stale 0.7251 (31,737 / 43,767), against the <10% bar — FAIL. For context from the same scorer run: 47,092 unique RFQs arrived already stale, of which 46,944 were shed.
- Evicted_deleted share among screen-passing: 0.8686 — 3,317 / (502 decided + 3,317 evicted) among fresh screen-passing RFQs, against the <15% bar — FAIL. Unrestricted for context: 3,395 / (504 + 3,395).
- Candidate receipt-to-decision p95: none scored — n=0 candidate outcomes with both receipt and decision timestamps in the funnel outcomes for this window, so p95 is null, against the ≤500 ms bar — FAIL (no qualifying latency sample).
- Venue_age at POST /quotes p95: none scored — 0 venue-confirmed sends in the window, so p95 is null, against the ≤5.0s bar. The scorer treats the send-age component as not applicable with no sends (send_age=None); the overall pass still fails on shed, eviction, and latency.
- Overall: PASS Accounting & Plumbing: False (accounting=True, shed=False, evict=False, latency=False, send_age=None).

### Funnel Unblock Pass — PASS

Ruling text: "≥20 fresh RFQs reach candidate pricing on that active pre-game slate (refuting Window A's 0-candidate freeze)."

Numbers: fresh candidates reaching pricing 86, against the ≥20 bar — PASS. Deadlock-check detail from the same run: candidates reaching pricing 86; priced (QUOTE decisions) 1; per-quote-cap abstains 65.

### Canary Clearance Pass — FAIL

Ruling text: "≥1 venue-confirmed send lands (0 409 rfq_closed rejects with venue_age > 10s), settling the $5 canary and automatically restoring the frozen $25 per-quote bound."

Numbers: venue-confirmed sends 0 — FAIL on the send count. 409 rejects with venue_age >10s: 0 (send_rejected_final events in window: 0). The canary did not settle in this window; the $5 canary bound therefore does not restore to $25 on this evidence.

### T_fresh amendment trigger — does NOT fire

Ruling trigger: amend only if >20% of unique, newly-created RFQs arrive cleanly in the 15s–45s age band, pass fair value, and remain un-deleted at the venue.

Numbers: band (15–45s) arrivals 32,534; passing fair value and un-deleted 0; share of all unique newly-created 0.0; share within band 0.0. FIRES (literal reading, >20% of all unique) = False. T_fresh stays at 15s, unamended.
