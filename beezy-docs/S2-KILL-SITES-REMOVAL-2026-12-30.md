# OPS-226 S2: the three CLV kill sites are removed — Dec 30, 2026

**Outcome, plainly: the three kill sites Luc ordered removed are gone. On the Build 2
branch's new tip `1caf9e1`, nothing in the S2 runner can permanently halt except Neon's five
hard-stop conditions. A CLV database hiccup or a bad CLV reading now writes a loud journal
event and the runner keeps quoting. The arm was not started and nothing live was touched;
the re-arm lane consumes this tip.**

Decision: Luc, Dec 30, 2026, 11:12 AM CT — "Remove all three and follow Neon's list exactly."
The three sites were the ones flagged under Divergences in
`S2-READ-BUDGET-BUILD-2026-12-30.md`. Built by agy (`~/.local/bin/agy`) as the code hand from
`S2-KILL-SITES-REMOVAL-AGY-BRIEF-2026-12-30.md`; the parent reviewed the full diff line by
line and re-ran the suite independently. Commit `1caf9e1` on
`beezy-ops/ops-226-read-budget-build2` (on `08754a1`).

## The three sites, before and after

1. **CLV adverse-selection auto-halt — removed.** In `S2Runner.clv_sweep`
   (`s2_runner.py`), when the frozen CLV rule trips (20+ accumulated fills, mean leg CLV
   below -1.5c) the runner previously tripped a ledger CLV halt, emitted a halt alert,
   cancelled resting quotes, and killed the engine. Now it journals the same
   `s2_clv_auto_halt` event with the full evaluation payload plus `"action":
   "advisory_no_halt"`, edge-triggered (one event per trip transition, latch resets when the
   evaluation untrips), exposed as `clv_advisory_tripped` in the runner status — and takes
   no halt action of any kind. The CLV store still records and evaluates; its data still
   feeds the Jan 3 pulse check, whose adverse-selection kill rule is a separate reviewed
   gate and is untouched.
2. **`s2_clv_record_failed` kill — removed.** A `record_print` exception in
   `on_rfq_created` previously killed the engine and returned an S2_KILLED abstain. Now it
   logs the error and journals an `s2_clv_record_failed` event, and processing continues
   into `process_rfq` exactly as if the outbox write had succeeded.
3. **`s2_clv_update_failed` kill — removed.** An `update_print_send` / `void_print`
   exception previously killed the engine. Now it logs and journals an
   `s2_clv_update_failed` event; flow continues unchanged.

**Deliberately kept:** the zero-eligible-fills case inside `evaluate_auto_halt`
(`integrity_halt=True` — 20+ accumulated fills with zero fully observed) still trips the
engine integrity halt via the same sweep block (journal payload now carries `"action":
"integrity_halt"`). That is Neon item (c), unreconcilable state corruption, not an
adverse-selection reading; the pre-existing test pinning it
(`test_s2_code6_auto_halt_accumulated_20_and_zero_eligible_integrity_halt`, Case B) passes
unmodified.

**Machinery deleted with site 1:** the ledger CLV-halt state existed only to serve the
auto-halt, so it is removed outright — `S2RiskLedger.trip_clv_halt`, the `clv_halted`
property, `REJ_CLV_HALT` and its `_check_locked` rejection, the `"clv_halt"` entries in
`evaluate_stops` and `snapshot()` (all `s2_risk.py`), and every consumer:
`s2_engine.py`'s `process_rfq` killed-gate, the `recovery_ledger_clv_halt` recovery sync
kill, the recovery Step G stop keys, and the `recovery_protocol` cancel condition;
`s2_runner.py`'s operating-day gate and the pre-arm halted-before-arm block (including the
`"clv_halted"` status field). A pre-existing risk DB may still carry a `clv_halt` row in
`risk_meta`; nothing reads that key anymore, so legacy state is inert — proven by test
(below), no migration needed. S1's own CLV halt machinery is untouched (different arm).

## The five-item proof (grep-level enumeration, tip 1caf9e1)

Kill mechanism: `S2Engine.kill()` (`s2_engine.py:2800`) trips the journal kill switch, runs
the recovery sweep, and emits the halt alert. `trip_integrity_halt` (`s2_engine.py:1067`)
and `trip_envelope_halt` (`s2_engine.py:1094`) set their halt state and call `kill()`.
Every kill/halt call site in `s2_runner.py`, `s2_engine.py`, and `s2_risk.py`, enumerated by
grep on the new tip and classified against Neon Q4 item 5:

- **(a) Terminal auth / contract failure** — `engine.kill("terminal_auth_{status}")` at
  `s2_runner.py:471, 478, 2122, 2457, 2485, 2545`; `kill("terminal_auth_{status}")` at
  `s2_engine.py:1015, 1038, 1565`; `journal.trip_kill("terminal auth on confirm ...")` at
  `s2_engine.py:1899` (inside S2's own `on_quote_accepted` override).
- **(b) Financial / risk cap breach** — `trip_envelope_halt` (`s2_engine.py:1094`, kill at
  1101), tripped from ledger envelope state at `s2_engine.py:2091, 2129` and recovery sync
  at 2489 (the cumulative -$500 envelope). The ledger's daily stops
  (`daily_settled_stop` = the $50 daily stop, `daily_intraday_brake`, `daily_fill_budget`)
  and the concurrent / per-game / per-quote caps are enforced as reservation rejections in
  `S2RiskLedger._check_locked` plus cancel-resting in recovery Step G — stops inside item
  (b)'s family; the envelope halt is the only permanent financial kill.
- **(c) Unreconcilable state corruption** — `trip_integrity_halt` called from
  `s2_engine.py:1728` (read-back breach), `1772` (wrong-side acceptance), `1972, 1995,
  2002, 2019, 2026` (execution reconciliation: executed count over read-back, unreconciled
  price, fee beyond bound), `2484` (recovery sync of a ledger integrity halt), and
  `s2_runner.py:2355` (the preserved CLV zero-eligible-fills integrity case); plus
  `journal.trip_kill("fee unreported at execution ... unreconciled state")` at
  `s2_engine.py:2010`.
- **(d) Explicit operator STOP** — `s2_runner.py` `main()`: SIGTERM/SIGINT set
  `stop_requested` (lines 3258-3264), passed as the loop's `stop_checker` (line 3279); loop
  exit runs shutdown cleanup with resting quotes cancelled.
- **(e) Risk-journal disk exhaustion over 15 minutes** — no implementing path exists on
  this branch (grep finds no ENOSPC/EDQUOT handling anywhere in the S2 files). The five
  items are a ceiling — nothing outside them may halt — and item (e) remains permitted but
  unimplemented, exactly as the Build 2 report already noted.

Verified non-kills: read-path 429/5xx/timeout degrades through the read-budget backoff and
PARKED_READ_OUTAGE, and the main loop's `except RateLimitStop` (`s2_runner.py:2937`) logs
`s2_rate_limit_stop_suppressed` without killing; the CLV paths above journal and continue.
Scope note: the frozen OPS-223 base `engine.py` carries its own `trip_kill` sites, but they
are not reachable from S2 — `S2Engine` overrides `on_quote_accepted` (`s2_engine.py:1751`)
and `on_execution` (`s2_engine.py:2034`), and the S2 runner calls the overrides.

Grep contract on the new tip: `trip_clv_halt`, `ledger.clv_halted`, `REJ_CLV_HALT`, and
`recovery_ledger_clv_halt` return zero matches across `s2_*.py`; remaining `clv_halt`
matches in `s2_runner.py` are only the config field names (`clv_halt_min_fills`,
`clv_halt_mean_c`, still used by the advisory evaluation) and the integrity latch fields
(`_clv_halt_tripped`, `_clv_halt_reason`) and their status keys.

## Tests

Suite: **546 passed** (parent's own run; baseline on `08754a1` was 543). Frozen manifest
verifies inside the suite. Changes:

- New `tests/test_s2_clv_no_halt.py` (3 tests): adverse-selection trip is advisory only
  (no kill, no halts, no cancels, no alert file, exactly one journaled event, dedup on a
  second sweep, latch reset when the rule untrips); `record_print` failure journals
  `s2_clv_record_failed` and the RFQ still returns an S2_QUOTE decision;
  `update_print_send` and `void_print` failures journal `s2_clv_update_failed` and never kill.
- `tests/test_r2fix_f_s2_startup.py`: the ledger-CLV-halt half is rewritten against legacy
  state — a `clv_halt` row inserted directly into `risk_meta` no longer blocks startup
  (the loop is entered armed, status carries no `clv_halted` key and no ledger `clv_halt`).
  The ledger-integrity-halt half is untouched.
- `tests/test_s2_isolation.py` (one adaptation, flagged here because it sits outside the
  original edit list): its fault-injection test previously relied on the CLV record kill to
  trip S2. It now injects `s2_eng.kill("s2_injected_fault")` directly; every original
  assertion (S2 killed, no sends, control and S1 journals byte-identical, control still
  quotes) is unchanged. Agy made this edit when the suite surfaced the dependency; the
  parent reviewed it and concurs — the test's subject is cross-arm isolation, not the CLV kill.

## Push

**Pushed.** `beezy-ops/ops-226-read-budget-build2` was created on GitHub at `1caf9e1` via
the Git Data API route: the 8 missing commits (`4dffa1c`, `42fe125`, `387280a`, `e760582`,
`7c2e348`, `9338505`, `08754a1`, `1caf9e1`) were recreated parent-first and every recreated
SHA matched the local SHA exactly (the push script aborts otherwise); the chain anchors at
`447af3f`, which was already remote. Read-back verified: the remote ref returns
`1caf9e151d95eea9b4207e49a60c5f9359a7a1a7`. The known local/remote divergence on the
OPS-223 nearfair branch does not touch this stack's ancestry.

## Not done, by design

The runner was not armed or started; the broker service and all Kalshi state are untouched;
the follower is untouched. The re-arm lane consumes tip `1caf9e1`.
