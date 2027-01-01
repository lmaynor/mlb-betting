# OPS-226 TIMING-order hygiene fix — built, parity-proven, deployed (2027-01-01)

Implements Q1 of Neon ruling RUL-20261231-lakers-pilot-postmortem.md. The
ruling keeps the live-game block as doctrine; this fix does NOT relax it.
Two parts: (1) the TIMING live-game block now fires ahead of pricing in
the S2 fast screen; (2) the pre-tip cutoff was verified to key on
scheduled tip-off time (no change needed). Money state unchanged:
realized $2.20 all-time, automated $0, fills 0, quotes_sent 0.

## Part 1 — gate ordering in the fast screen

Change (branch beezy-ops/ops-226-timing-order-fix, code commit a33fa3f,
manifest re-freeze 9947524 = deploy tip; parent of the branch is the live
Step 0 tip 2d29281):

- New `S2Runner._timing_block_prepass` in s2_runner.py, called from
  `fast_screen` after the ESPN snapshot staleness check and before the
  leg build (`_build_leg_inputs_partial`). It resolves each leg cheaply
  (tape constituents → event → game_key → ESPN game state/start; no
  pricing consults) and fires only when EVERY leg resolves with a valid
  start, at least one leg's game_status is not "pregame", and every
  gate decide_s2 applies before its TIMING gate is provably passed from
  raw values (shape via `_parse_shape`, leg-count bounds, all legs in
  distinct games, all sides in {yes, no}). Any doubt returns None and
  the normal build + decide_s2 path decides, unchanged.
- On firing it returns a fast abstain whose decision is field-identical
  to decide_s2's own S2_TIMING abstain (shape, excl_flag, tc_val with
  decide_s2's sanitization, component_games, minutes_out from leg
  starts, timing_known, event_date; all other fields at dataclass
  defaults), recorded through the same funnel path (via_decide_s2=True,
  funnel check label "s2_engine_decision" preserved).
- Accepted, disclosed consequence: TIMING fast abstains no longer carry
  priced-leg records (leg_inputs empty). The decision record is
  unchanged; only the per-leg diagnostic content of those abstain rows
  is thinner.
- Built by agy under brief AGY-BRIEF-S2-TIMING-ORDER.md; agy's process
  was killed (SIGTERM) after writing code and tests but before running
  them. The parent diff-reviewed every line against the brief, made one
  correction (a test stub used game_status "in_progress" where
  production uses "in"), and ran all verification itself.
- Tests: 9 new tests in tests/test_s2_timing_prepass.py — the pre-pass
  fires with the leg build hard-disabled (monkeypatched to raise) and
  its decision matches decide_s2's field-for-field; the abstain is
  recorded identically to the handle_event path including the funnel
  check label; all-pregame baskets fall through to the build; bail-outs
  covered for unresolved leg, missing game state, shape error
  (contracts=1), same-game legs, and bad side; a resolved-quantity
  basket fires with shape "resolved". Full suite on the exact deploy
  tip: **719 passed, 2 skipped, 0 failed** (Step 0 baseline 710/2, plus
  the 9 new tests). Two launch-guard tests failed once in a parallel
  full run and pass in isolation and on the clean re-run; timing flakes
  under load, not regressions.

## Decision-parity proof (the deploy gate)

Method: the package's own parity_replay.py harness, adapted in the lane
copy (~/workspace/beezy/ops226-timingfix-lane/timing_parity_replay.py)
in three ways: the ESPN snapshot state follows the replay clock ("pre"
before a game's start, "in" from its start — the stock harness hardcodes
"pre", which would make this proof vacuous); fast_screen wall time is
instrumented per code version; the diff is computed on decision fields
(action, reason, fair_no, quote_price, resolved_quantity) in addition to
the harness's full-outcome diff. Sample: every funnel row with recorded
legs in the Dec 31 window 22:00Z → Jan 1 03:30Z (the Lakers pilot
window), replayed through the intake with the fast screen on, old code
(2d29281) vs new code (9947524), one isolated subprocess each, synthetic
clock = max(received_ts, tape head).

Result: **7,368 RFQs replayed per version; outcome diffs 0; decision
diffs 0; eligibility-only diffs 0; reader diff sections none.** Parity
is exact on every recorded field, not just the decision fields.

Disclosed limits of the sample, stated plainly:

- The Dec 31 evening BestBook tape rotated away under the Dec 30
  retention ruling (live file + newest roll only), so the replay ran
  against the surviving tape; under it, most replayed baskets die at
  FV_MISSING in BOTH versions and only 1 of the 7,368 rows reaches a
  TIMING abstain. The replay therefore proves the two code versions
  behave identically on identical inputs across the whole recorded
  sample, and the pre-pass's firing behavior (fires before the build,
  decision field-identical) is proven by the new unit tests, including
  the build-disabled firing case. The live Dec 31 funnel recorded 200
  S2_ABSTAIN_TIMING decisions that night; those rows are inside the
  replayed sample.
- Cycle saving, measured three ways: (a) replay aggregate fast-screen
  wall time 11.37 s (old) → 8.70 s (new) over 7,332 screens, −23.5% —
  direction only, not attributable per row on this sample; (b)
  micro-benchmark on the test fixture's in-progress two-leg basket
  (300 calls, idle box): mean screen time 0.380 ms → 0.264 ms, p50
  0.113 ms → 0.047 ms (−58% at p50) for a basket the pre-pass stops;
  (c) the same basket all-pregame (pre-pass does not fire): p50
  0.186 ms → 0.197 ms, i.e. the pre-pass costs about a hundredth of a
  millisecond per non-firing screen. Under production load the Step 1
  audit measured ~100 ms effective screen cost per item, so the
  avoided leg build is worth materially more per firing live than on
  an idle box; no larger saving is claimed than the measurements show.

## Part 2 — pre-tip cutoff verification: ALREADY CORRECT, no change

Verified against the pristine Step 0 tree (script:
~/workspace/beezy/ops226-timingfix-lane/verify_tipoff_cutoff.py):

- decide_s2's gate order puts the minutes-to-tip check (S2_TIMING)
  before slate, staleness, book-count, and pricing gates.
  window_min_minutes = 10.0 (s2_config WINDOW_MIN_MINUTES), so the
  cutoff fires at T−10 minutes, satisfying the ruled "at least T−5m."
- minutes_out is computed from the legs' scheduled start timestamps;
  timing_known fails closed (TIMING_UNKNOWN) if any leg lacks a valid
  start. The ESPN GameState.start_ts comes from the scoreboard event's
  `date` field (the scheduled start) via parse_scoreboard in
  mlb/execution/kalshi/espn_tipoff.py — verified state-independent:
  identical start_ts for state "pre" and "in".
- Executable cases, all as required: status "pregame" at tip−6m →
  S2_TIMING (cutoff fires before tip, no status flip needed); status
  "pregame" at tip+3m with ESPN never flipping → S2_TIMING; status
  "in" at tip−30m → S2_TIMING; controls at tip−30m and tip−11m with
  status "pregame" pass both timing gates. s2_engine.evaluate_rfq
  computes minutes_out the same way. The cutoff keys on tip-off time,
  not on the ESPN status flip; nothing was changed in this part.

## Deploy (2027-01-01, ~04:24Z)

By the established route: deploy tip 9947524 checked out in the live
worktree (~/workspace/mlb-betting-mak02-participation); sha256 verified
for every changed file against the branch tree (s2_runner.py
f82543b4…, manifest.json 2217dc4d…, tests/test_s2_timing_prepass.py
6c080b34…); `manifest.py verify` → MANIFEST OK. Restart through the
guard: service stopped, `s2_service_guard.py --ensure` →
service_guard_restored at 2027-01-01T04:24:40Z, new MainPID 10327,
NRestarts 0. No latches were cleared (none were set) and the Step 0
close record was not touched.

Post-restart verification:

- runner_status.json: state RUNNING, killed False, integrity_halted
  False; canary_5usd.active present ($5 canary bound in force, $25 not
  restored); decisions_total climbed from 663,725 (pre-stop) to 663,739
  on the first full status and the journal shows 15 decisions recorded
  since the restart (latest 04:32:04Z), with live screening events in
  runner.log (intake sheds of the stop-window backlog, a prop pricing
  refusal at 04:30:01Z).
- Cold start was slower than the ~85 s seen on Dec 31: the box was
  under heavy load from other lanes (load average ~9 on 1.5 CPUs; a
  PM-arb tape scan, the Rust shadow runtime, and the BestBook witness
  follower all running). The runner's main thread sat in I/O wait on
  the tape/journal during startup; it came up RUNNING without a
  watchdog exit or a systemd restart.
- Conservation: the hourly s2_funnel_conservation events before the
  restart all read discrepancy 0 / orphan_outcomes 0 (latest
  04:00:27Z). The first post-restart event landed at 05:01:45Z on the
  new build: **discrepancy 0, orphan_outcomes 0** (received_unique
  363,490; decided 1,359; fast_abstained 37,308).
- Two watchdog exits in the first 22 minutes, disclosed: the runner's
  liveness watchdog exited the process at 04:33:22Z and 04:46:02Z
  (main thread stalled 248.7 s past the 240 s bound), and systemd
  restarted it 15 s later each time. The watchdog's stack dump puts
  the stalled main thread in s2_engine._component_index_from_journal
  inside evaluate_rfq — the pre-existing journal-scan path under
  heavy I/O contention (the box was at load ~9 on 1.5 CPUs from other
  lanes' work), not in the fast screen or the new pre-pass, which this
  change does not touch and only removes work from. The designed
  recovery (watchdog exit → systemd restart → startup reconciliation)
  worked both times; conservation stayed exact across both restarts.
  The current instance (MainPID 17082, started 04:46:17Z) has run
  clean since: RUNNING, decisions_total 663,812 and climbing at the
  final check (05:03Z), NRestarts stable at 2.
- Step 0 close record untouched: journal event
  reconciled_cancelled_absent_on_venue (2027-01-01T01:54:28Z) still
  present; quote 728242c5-cb28-862a-93ea-66717ea84686 still in state
  'cancelled'; no kill/halt meta keys set.
- systemd: ops-226-runner.service active, NRestarts 0 since the deploy
  start.

## Records

- Code: branch beezy-ops/ops-226-timing-order-fix, commits a33fa3f
  (code + tests) and 9947524 (manifest re-freeze). The Step 2b package
  (branch beezy-ops/ops-226-step2b-intake) is not part of this deploy;
  the quotes_sent counter fix was not duplicated.
- Lane scratch (replay driver, benchmark, verification script, replay
  outputs): ~/workspace/beezy/ops226-timingfix-lane/.
- Registry: OPS-226 row in WORKSTREAMS.md updated with a step note;
  report + registry pushed to beezy-ops/reference-docs-2026-12-27.
