# OPS-226 WS2 — Decoupled Tape Reader + Async Journal + Q3 Staleness Fixes — 2027-01-01

## Plain-language summary

The S2 runner was spending its life waiting on its own bookkeeping: every
decision paid roughly 391 ms of synchronous journal writes, and the tape
reader only got to read the BestBook tape in 4 MB bites between decisions,
so the prices it priced from fell minutes behind the tape (the staleness
decomposition measured a median reader excess of about 191 s, about 85% of
the recorded quote age). Workstream 2 of Neon ruling
RUL-20261231-s2-improvement-plan.md fixes both, plus the Q3 staleness rules:

- The tape now drains on its own background thread with no byte cap; the
  decision loop reads an in-memory snapshot and never touches the tape file.
- The two funnel writes that sat on the decision path (about 120 ms of the
  391) now enqueue to the same single-writer background thread that already
  carried audit events; everything money-shaped stays synchronous, listed
  below with reasons.
- Three clocks are now logged on every decided RFQ, and two fail-closed
  pauses exist that did not before: the runner stops deciding if its reader
  falls more than 30 s behind the tape head, or if no tape bytes arrive for
  more than 60 s.
- The last-known-anchor rule is now the ruling's two-regime rule: a market
  whose last live two-sided tick is at most 90 s old may carry its last
  valid quote forward (priced as `tape_carry_90s`); beyond 90 s the leg is
  rejected with the new reason `S2_ABSTAIN_NO_LIVE_TWO_SIDED`, distinct from
  `S2_ABSTAIN_STALE_INPUT` (a priced leg whose acted-on quote is too old).

**The package is built, tested, and replay-proven. It is NOT deployed.**
Deployment is the one-restart co-deploy with the Rust intake on Luc's call
(Jan 2 gate, or the ruling's pre-authorization acceleration). Money state is
untouched by this lane: realized $2.20 all-time, automated $0, fills 0.

## What was built (branch beezy-ops/ops-226-ws2-decoupled-reader)

Base: live Step 0 tip 2d29281. Commits: 8a34800 (async journal records),
67c80b1 (reader service, health gate, Q3 carry rule, race fixes), 161663c
(manifest re-freeze at 67c80b1, manifest hash
9957d85796399389b42ad779067865b2cd052c4bd5d1ce0697f1e0a114d37917;
`manifest.verify()` passes on the package tree, verified independently by
this lane). 13 files changed, +1,531 / −112. Code hand: agy, briefed and
diff-reviewed by this lane (~/workspace/beezy/ws2-state/AGY-BRIEF-WS2.md).

### 1. Decoupled tape reader — tape_reader.py (new)

`TapeReaderService` wraps a `TapeConsensus(external_poll_only=True,
poll_read_budget_bytes=None)`. A daemon thread (`s2-tape-reader`) drains the
tape continuously; a throttled (~1/s) tail peek tracks the tape file's head
timestamp; lag samples (file head minus reader cursor) feed p50/p95 stats.
The evaluator-facing surface is delegated to the consensus object, so
`leg_detail`, `leg_constituents`, `raw_books_*`, `construction_plan`,
`prop_identity`, `player_for`, `player_names_for_key`, `books_for_market`,
`head_ts` and the rest work unchanged; `poll()` on the service is a
documented no-op, so the main loop's 0.25 s poll call becomes inert.

Snapshot semantics: one writer thread mutates consensus state; evaluator
reads are per-call consistent under TapeConsensus's existing RLock; the
evaluator never performs tape I/O. `main()` starts the reader and waits
(bounded, 120 s cap) for first catch-up before the loop; an empty tape
counts as caught up (nothing to catch up to), so startup never burns the
timeout on a quiet tape. Two lag-accounting races found by the new tests
were fixed during the build: the tail peek is taken before each poll and
the lag recorded after it (no phantom lag from rows landing mid-cycle), and
`start()` seeds one sample synchronously so the gate arms deterministically.
The reader thread now also survives any poll exception (counted in
`poll_errors`, surfaced in health) instead of dying silently.

Health (also in `status_payload` as `tape_reader`): running, tape head ts,
reader cursor ts, instantaneous and p50/p95 reader lag, last-byte wall time,
silence seconds, poll errors, caught-up flag.

### 2. Async journal — journal_async.py (journal.py untouched, frozen)

`AsyncEventJournal` gains an opt-in `async_records` flag (default off; the
Rust core path's existing `async_events`-only behavior is byte-identical).
When on, `record_funnel_claim` and `record_funnel_outcome` — the two funnel
singles called on the decision path at s2_runner.py:457/464, together about
120 ms per evaluation — enqueue onto the same strict-FIFO single-writer
queue as audit events. Ordering rule: the writer commits any held event
batch before executing a funnel op, and funnel ops execute through the
base-class methods, so the SQL and the funnel conservation counters are the
base class's own logic. A sequence-barrier flush backs read-your-writes
overrides on `funnel_claim_for`, `funnel_outcome_for`,
`funnel_conservation`, `unresolved_funnel_claims`, and
`orphan_funnel_outcomes`. Queue-full or dead writer falls back to the
synchronous base call, as events already did.

**Writes that stay synchronous, and why** (also in the module docstring):
`record_decision` (raises on duplicate rfq_id — a hard contract — and its
decision_id is consumed by `persist_intent` on the send path);
`persist_intent` (must commit before any transport call); quote / execution
/ cash / position writes (the venue money state machine, read back
immediately by recovery and read-back); `meta_set` / `meta_del` /
`trip_kill` / `reset_kill` (latches read every loop iteration and by the
external guard); `register_component`; and the bulk funnel writes (already
single-transaction batches from flush/reconcile paths; the wedge-fix
chunking depends on their synchronous completion). Net effect: about
270 ms of the measured ~391 ms per-evaluation journal cost leaves the
decision path (events were already async; the funnel singles now join
them); `record_decision`'s ~122 ms stays, deliberately.

### 3. Three clocks + gates (Q3)

Per decided RFQ, a `s2_tape_clocks` journal event records, per leg:
`acted_on_age_s` (now minus the stamp of the quote actually used to price —
the 600 s guard in decide_s2 still evaluates exactly this, unchanged) and
`tape_held_age_s` (now minus the freshest stamp for that ticker on the
tape), plus the scalar reader lag (instant and p95), tape head age, and
silence seconds. The clocks are also live in `status_payload`.

Gates, evaluated in `fast_screen` and at the head of `on_rfq_created`
(duck-typed: a tape object without `gate_reason` behaves exactly as today,
so every existing construction and test is unaffected):
- `S2_TAPE_SILENT` — no tape bytes for > 60 s: abstain, fail-closed.
- `S2_READER_LAG_STALE` — reader lag > 30 s (armed only after the reader
  has caught up once, so warm-up cannot trip it): abstain, fail-closed.
The 600 s acted-on guard is untouched and is never evaluated against
tape-held age.

### 4. Q3 lastknown two-regime rule

In `_build_leg_inputs_partial` G.5.a (game legs only, entry conditions
unchanged): a constituent pair qualifying with both side stamps within
`lastknown_carry_max_absence_s` (new S2Config field, default 90.0) builds
the leg exactly as before but with `price_source = "tape_carry_90s"`
(added to `FV_PRICE_SOURCES`; `anchor_source`/`approx_kind` unchanged).
If no pair qualifies within 90 s but a pair exists at any age (existence
check only, unbounded qualify), the leg fails as `no_live_two_sided` and
`_leg_fail_reason` maps it — ahead of `fv_missing` — to the new abstain
reason `S2_ABSTAIN_NO_LIVE_TWO_SIDED`; the leg does not fall through to the
ParlayAPI fallback. If no two-sided pair with at least 2 books was ever
recorded, behavior is exactly as today (ParlayAPI fallback / fv_missing).
One deliberate pricing-input delta: the carry leg now prices from the
≤90 s qualifying subset rather than the ≤1800 s set, which is the ruling's
rule implemented literally (carry-forward of the last valid two-sided
quote, not of an 1800 s blend).

## Replay proof (the ruling's bars)

Method, stated plainly: the recorded Dec 31 tape no longer exists (rolling
retention, Luc's Dec 30 ruling), so the replay ran against the **live
BestBook tape read-only** — the same stream, running at 1.4–2.0 MB/s
tonight, at and above the bar's 1.9 MB/s class. The system under test was
this package's `TapeReaderService` feeding a real, unarmed S2Runner whose
journal was `AsyncEventJournal(async_events=True, async_records=True)` on
scratch stores. Decision load: RFQs pooled from the live arm's own funnel
(3,000 most recent, ~1,750 tickers), cycled with fresh ids through
`fast_screen` → `record_fast_abstain` / `on_rfq_created` on one thread, as
production runs them. A second, independent uncapped TapeConsensus polled
the same file as ground truth for the crossing measurement. The harness
never arms, never sends, and writes only to its scratch directory
(~/workspace/beezy/ws2-state/replay_harness.py).

**Interruption, disclosed:** this VM rebooted three times tonight (04:02Z,
05:11Z, 07:01Z — see the quiet audit; all the same event class). The first
replay run was killed by the 07:01:27Z reboot at t+5,027 s of 7,200 s. A
second run of 2,400 s completed the measurement. Combined coverage:
**2 h 04 m of live-stream replay in two runs**, every bar measured in both.
Run 1's numbers come from its surviving scratch journal (closed uncleanly
by the reboot; WAL recovery yields exact accounting) and its progress log;
run 2's from its own results file
(~/workspace/beezy/ws2-state/replay-run2/replay_results.json).

| Bar (ruling) | Run 1 (05:37Z–07:01Z, 84 min) | Run 2 (07:04Z–07:44Z, 40 min) | Verdict |
|---|---|---|---|
| reader_lag p50 ≤ 2 s | 0.0 s (n=5,304 persisted per-decision samples) | 0.0 s (sampler n=2,286) | PASS |
| reader_lag p95 ≤ 5 s | 0.0 s; worst single sample 3.14 s; worst windowed p95 0.40 s | 0.0 s; worst single sample 0.56 s; windowed p95 max 0.0 s | PASS |
| 0 watchdog stalls | loop decided continuously for 84 min until the VM itself rebooted; no iteration approached the 240 s liveness bound | max loop gap 0.034 s; 0 gaps over 240 s; worst single evaluation 29.4 s (first-touch join resolution), still ~8x under the bound | PASS |
| reader-induced 600 s rejects ~31% → < 1% | 1 of 1,009 tape-fresh priced legs (0.099%) had an acted-on stamp over 600 s while the tape held a fresher print — and that one is pair-completeness (fresh newest side, old conservative side), not reader lag | 0 of 894 ground-truth-fresh ticker samples (0.0%) | PASS |
| journal enqueue p95 ≤ 10 ms | enqueue samples are in-memory and died with the harness at the reboot; supporting evidence: 10,608 funnel writes with zero fallbacks and zero conservation discrepancy (below), plus the unit burst test (1,000 ops, p95 < 10 ms) | **0.0076 ms** (10,692 record ops enqueued, 10,692 written, 0 fallbacks) | PASS |
| full suite green | 725 passed / 2 skipped on the package tree (Suite section) | — | PASS |

Run 1 detail: 5,036 RFQs offered per the progress log (3,259
fast-abstained, 1,777 fully evaluated, 0 errors); the journal recorded
**5,304 decisions with 5,304 funnel claims and 5,304 funnel outcomes —
0 orphan outcomes, 0 unresolved claims** after an unclean shutdown and
WAL recovery (the decision count exceeds the progress log's offered count
because the log's last checkpoint precedes the reboot by ~3 min). The
persisted per-decision lag series (n=5,304) is p50 0.0 s / p95 0.0 s /
max 3.14 s. Tape silence peaked at 24.6 s during start-up warm-up and
never approached the 60 s gate; the tape itself never stopped during the
run. The new reason code earned its keep in realistic flow: 356 of run 1's
5,304 decisions are `S2_ABSTAIN_NO_LIVE_TWO_SIDED` (recycled pool RFQs
carrying dead markets — the coverage-absence class the code exists to
name).

Run 2 detail: 5,346 offered, 3,679 fast-abstained, 1,667 fully evaluated,
**0 errors**; 5,346 decisions recorded, funnel conservation discrepancy 0
(0 orphans, 0 in flight after flush); sampler lag p50/p95 both 0.0 s over
2,286 one-second samples; tape silence max 2.71 s; poll errors 0. Combined
across both runs: **10,650 decisions, 0 errors, 0 conservation discrepancy,
reader lag p95 = 0.0 s in both runs** against a Dec 31 baseline where the
reader's own excess was a median ~191 s.

Reading of the one soft spot: the decision path itself (leg building and
lazy join resolution, not journal or tape) still costs a few hundred ms per
full evaluation on this loaded 1.5-CPU VM (run 2: p50 272 ms, p95 3.3 s,
worst single evaluation 29.4 s), so the harness's offered rate
self-limited to what the path sustains. That is production's own condition and the one the
reader design insulates: while the evaluator crawled, the reader stayed
caught up. Closing the evaluator's own latency is the Rust intake's job at
the same gate, not WS2's bars.

## The 90 s audit (ruling Q3): Dec 31 / Jan 1 lastknown distribution

Measured on the live journal (read-only copy,
~/workspace/beezy/ws2-state/lastknown_90s_audit.py): every recorded decision
carrying at least one `price_source = "lastknown_tape"` leg, split at 90 s.
Proxy, stated explicitly: the recorded legs do not carry the pair's newest
constituent stamp; the primary proxy is `book_newest_age_sec` (age at
decision time of the newest constituent quote print across the qualifying
books — the closest recorded measure of "time since this two-sided market
last printed"). The conservative cross-check is `anchor_age_sec` (age of
the conservative stamp the 600 s guard acted on — the pair's stalest side),
which understates recovery. The implemented rule (≥2 books with BOTH sides
≤90 s old) lands between the two.

Dec 31, 2026 (UTC): 37,333 decisions; 13,340 baskets carried a lastknown
leg; 26,936 lastknown legs.
- Primary proxy: median newest-print age 231.5 s (p90 868.5 s).
  Recovered (≤90 s): 6,014 legs, 22.3%. Rejected (>90 s): 20,922 legs, 77.7%.
- Baskets: fully recovered 2,120 of 13,340 (15.9%); still rejected 11,220
  (84.1%).
- Cross-check (anchor age): only 259 legs (1.0%) ≤90 s; median 885.6 s.

Jan 1, 2027 (UTC, partial day to ~04:29Z): 3,072 decisions; 919 baskets;
1,492 legs. Recovered 204 legs (13.7%); rejected 1,288 (86.3%); baskets
fully recovered 144 of 919 (15.7%). Anchor cross-check: 10 legs (0.7%).

Interpretation: the new rule keeps roughly one in five lastknown legs
priceable (the genuinely just-went-quiet markets) and converts the rest —
legs that were being priced off anchors with a median acted-on age of
about 886 s — into explicit NO_LIVE_TWO_SIDED rejections. That is the
ruling's intent: the recovered share is the ≤90 s slice; the rejected share
was never live flow, it was stale-anchor pricing.

## The 04:02Z quiet audit

**Root cause found: the VM rebooted.** Evidence
(~/workspace/beezy/ws2-state/quiet_audit_evidence.md):

- The tape itself: exactly one gap over 5 s in 03:58Z–04:14Z — 295.57 s,
  from the row stamped 04:02:41.89Z to the row stamped 04:07:37.46Z, and
  the two rows are adjacent lines in the file (zero bytes appended in
  between), with heavy flow (~1,000–3,900 rows per 10 s) on both sides.
- `uptime -s` = 2027-01-01 04:01:52; wtmp system boot 04:02:04Z;
  `journalctl --list-boots` shows exactly one boot — the pre-reboot journal
  did not survive. This is the estate's documented runtime-replacement
  class (Dec 30–31: replacements wipe the systemd units).
- The runner's log also stops at ~04:02:39Z and resumes at 04:09:26Z.
- The guards did their job: the S2-side guard logged `service_guard_restored`
  (unit_installed + service_started) at 04:07:15Z and the witness guard
  logged `live_guard_restored` at 04:07:45Z; the witness unit's current
  incarnation starts 04:07:45Z with NRestarts = 0 on the reinstalled unit.
- One residue: the first post-gap tape row is stamped ~8 s before the
  witness unit's systemd start stamp; not resolvable from surviving records
  (supervisor start vs unit start vs stamp basis) and immaterial to the
  mechanism. The reboot's own trigger is not determinable from surviving
  records; only one boot exists in the journal.

Guard coverage: in this instance the runner died with the machine, so no
in-process guard could fire during the silence. The TAPE_SILENT pause
covers the two adjacent paths: (1) on any restart, the reader's silence
clock starts at start; if the witness is still down, decisions pause
fail-closed 60 s after start instead of pricing a frozen snapshot while
warming; (2) the follower-only death or wedge with the runner alive — the
Dec 30 one-poll wedge class, process alive, tape bytes frozen — now pauses
the live runner within 60 s of the last tape byte, and READER_LAG_STALE
covers the partial case (bytes flowing, reader >30 s behind). Two further
reboots hit this VM during this lane's work (05:11:14Z, which killed the
first agy build run, and 07:01:27Z, which killed the first replay run);
the same guard-restore pattern repeated both times.

## Suite

Baseline at 2d29281 (this lane, ~/workspace/.rw-venv/bin/python):
710 passed / 2 skipped is the true baseline — a full run under load showed
709/1/2 with `test_startup_work_bounded_on_large_history` (wall-clock
bound) failing under contention and passing standalone (5 passed, 114 s).
Final on the package tree: **725 passed / 2 skipped** (agy's final run;
the cold-start test passed inside the full run), with 15 net new tests:
tests/test_tape_reader.py (7), tests/test_journal_async_records.py (3),
tests/test_lastknown_carry.py (3), tests/test_tape_health_gate.py (2).
This lane independently re-ran the new and touched files: 62 passed in
13.3 s, including the three startup tests that previously burned 120 s
each on the empty-tape warm-up. Two existing tests were updated to the
ruled behavior change (a fresh 2-book leg's source is now `tape_carry_90s`;
a 900 s-old pair now rejects instead of carrying) — behavior changes from
the ruling, not weakened assertions.

## File-overlap flags (reported, not merged)

- **s2_runner.py is now touched by three lanes on three lineages.** The
  TIMING-order hygiene lane (worktree mlb-betting-ops226-timingfix, base
  9947524) edits the fast_screen prepass in the same function WS2's gate
  hooks into. The WS4 lane (worktree mlb-betting-ops226-ws4, also on
  9947524) changes `_build_leg_inputs_partial` to return a 5th value
  (leg_failure_detail), extends `_ScreenOutcome`, and adds a parameter to
  `_record_abstain_with_funnel` — the same three seams WS2 edits (G.5.a
  inside `_build_leg_inputs_partial`; the clocks emit inside
  `_record_abstain_with_funnel`). Whoever stacks these branches for the
  co-deploy must expect a real merge at those seams; WS2's changes are
  additive at each seam (new block in G.5.a, new try/except emit, new gate
  blocks) and do not change the 4-value return, so the WS4 signature change
  applies cleanly on top in either order with minor conflict resolution.
- journal.py: not touched by WS2 (frozen). The wedge worktree
  (mlb-betting-ops226-wedge) carries a parallel lane's uncommitted
  quotes_sent edits in journal.py/s2_runner.py; WS2 did not touch that
  worktree. If that counter fix deploys, it stacks under WS2's base
  (2d29281 already contains the wedge lineage) — no overlap with WS2's
  journal_async.py extension.

## Readiness verdict

**Ready for the one-restart co-deploy.** All five of the ruling's replay
bars pass on the live-stream replay; the full suite is green on the package
tree; the manifest verifies; the package is committed on
beezy-ops/ops-226-ws2-decoupled-reader (tip 161663c). Deploying is Luc's
call at the Jan 2 06:00Z gate (or the ruling's pre-authorization
acceleration): one restart that flips the Rust intake and this reader
together. Nothing in this lane restarts, deploys, or changes any live
state. Known limits, stated once: the warm-up wait in main() is bounded at
120 s and proceeds unwarmed if exceeded (the gate and fv_missing fail
closed meanwhile); `record_decision`'s ~122 ms stays synchronous by
design; the reader's `rows_ingested` health field reads None (the wrapped
consensus exposes no public counter) — cosmetic only.
