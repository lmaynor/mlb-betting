# OPS-226 Venue Evidence Build — 2026-12-26

## Bottom line

The venue-evidence layer Astra's R2/R3 rulings demanded is built, tested, and live. S2's January 20 read now grades against Kalshi's own history, joined by venue identifiers, instead of the arm's records alone. S2 was restarted onto the new code at 2026-12-26 (pid 24569) and is armed and deciding; it has still sent 0 quotes, so nothing about its live behavior changed. The frozen control OPS-223 was not disturbed (pid 2404 throughout, manifest verifies, decisions advancing). S1 stays paused; its code received the same final-set fix but it was not relaunched. Full test suite: 378 passed (368 at launch + 10 new evidence tests). No frozen term and no live cap changed; the six frozen control files are byte-identical (git diff against the launch commit is empty for them).

One item is deliberately NOT built and is listed below as a decision item for Luc: hard-gating the live settlement sweep's ledger release on reconciliation. The read-side gate is built; changing live release timing hours after launch is a behavior change, not evidence machinery.

## What was built

### (a) Identifier-level venue reconciliation — `venue_reconcile.py` (new)

Pulls the account's actual fills, settlements, and positions from Kalshi's cursor-paginated history (plus balance), recording for each section how many pages were fetched and whether the cursor chain terminated cleanly. A section that errors or hits the page cap marks the run incomplete; absence of a record is never treated as proof of absence.

The join to the arm journal is by venue identifier: each journal execution's `venue_execution_id` is matched to venue fills by `trade_id` / `order_id`, and matched fills are field-checked (count and fee) per execution. Outcomes per execution: MATCHED, FIELD_MISMATCH, NOT_FOUND_IN_VENUE_HISTORY, JOURNAL_ID_MISSING. Venue fills on arm tickers (leg tickers from the arm's decisions plus combo tickers from its funnel) that no journal execution claims are reported as VENUE_ONLY_FILL for review; fills on unrelated tickers (Luc's own trading on the shared account) are counted and ignored. Settled positions are checked against the venue settlement row for their combo ticker: market result first; cash is compared only when every venue fill on that ticker is arm-matched, so a shared account never makes an aggregate look attributable when it is not. Runs and per-item results persist in an append-only sqlite store (`venue_reconcile.sqlite3` in the arm's state dir).

Live proof run (2026-12-26, production, read-only): run `d340802a6f034475` completed with all three history sections terminating cleanly. S2 has 0 executions, so the result is a clean zero-execution reconciliation: 0 matched, 0 unreconciled, 0 discrepancies, 0 venue-only fills across 393 watched arm tickers; the account's 11 fills all belong to other activity and were ignored; balance read back $405.47 cash / $99.27 portfolio, matching the launch read.

### (b) The Jan 20 read is gated on the reconciliation — `s2_read.py`

`build_read` now accepts a `venue_reconciliation` summary. Without one, the integrity verdict and the projection bar are capped at INCONCLUSIVE (reason `venue_reconciliation_unavailable`) whenever the arm has executions: the read no longer certifies from its own records alone. With one: identifier-level discrepancies (execution field mismatches, settlement result mismatches, attributable cash mismatches) force integrity NOT MET; an incomplete run, executions the venue history does not show, or unexplained venue fills on arm tickers cap integrity at INCONCLUSIVE. Settled fills the reconciliation could not verify are excluded from the projection's settled count and PnL and counted explicitly as `venue_unreconciled_settled_excluded`; they are never silently dropped and never counted as verified. The completeness block carries the full reconciliation section.

DECISION ITEM (not built): gating the LIVE settlement sweep's ledger release on this reconciliation. The sweep releases reservations as positions settle; holding those releases until a reconciliation run passes would change live money-adjacent behavior hours after launch. The audit path is built (reconciliation runs, read gate, journal events); making it a live hard gate is Luc's call.

### (c1) Final-set median recompute after age revalidation — both arms

In S2's last-look (`s2_runner.py::_basket_state_for_rfq_s2`) and S1's (`s1_runner.py::_basket_state_for_rfq`), age revalidation at the final wall clock can drop books, but the median, adverse-move check, and basket fair were still computed from the initial set. Both now recompute all three from the final qualifying set; an adverse move on the final set declines with reason `leg_adverse_move` (S1 journals it with `final_revalidation: true`). Named tests: `test_s2_final_set_recompute_via_market_check_path`, `test_s2_final_set_recompute_passes_and_recomputes_fair`, `test_s1_final_set_median_recompute_declines_on_final_set_move` (a book aged out during polling flips the decision in each).

### (c2) S2 decline reservations held to venue terminal state — `s2_engine.py`

A last-look decline is a local decision; the reservation behind it is no longer released at decline time. All four decline paths (last-look, anchor unavailable, deadline exceeded pre-transport and in-transport) now hold the reservation, journaled as `s2_decline_reservation_held`. The recovery sweep resolves holds only on venue evidence: venue status executed books the execution (`s2_decline_hold_executed_booked`), cancelled/expired releases it, still-open sends a delete and keeps holding, and absence releases only through the standard two-round absent-proof spanning the 120 s grace. The sweep's all-terminal verdict now also requires zero held declines. Testing caught one real defect in this item, fixed in the same build: quote rows carry the executed count as `no_contracts_fp`, which the generic booking parser does not read, so an executed-during-hold quote would have been dropped unbooked; the hold now books from the read-back count and, if booking fails outright, keeps holding instead of dropping the reservation. Named tests: `test_s2_decline_reservation_held_until_venue_terminal_and_latency_recorded`, `test_s2_decline_hold_books_execution_when_venue_executed`, `test_s2_decline_hold_releases_on_absent_proof`.

### (c3) S2 read penalty labeling — `s2_read.py`

Mirrors S1's E4 fix. The internal confirm-failure/deadline count is now reported as a labeled proxy (`missed_confirm_penalties_is_proxy: true`); the missed-confirm venue-penalty criterion is always `inconclusive` with reason `venue_penalty_measurement_unavailable` (the venue's maker-timeout penalty schedule was never measured, per the demo probe), and the proxy count no longer forces the safety verdict NOT MET by itself.

### (d) Confirm-latency instrumentation — `s2_engine.py` + `confirm_latency.py` (new)

Every accept-path outcome now journals an `s2_confirm_latency` event with the receipt-to-handler span, the receipt-to-confirm-call span, the confirm-call duration, and the outcome. `confirm_latency.summarize_confirm_latency` reports the distribution (n, p50/p90/p99, max) against the frozen budgets the rulings questioned: the 3.0 s venue window and the 2.5 s effective budget after the frozen 0.5 s margin. Measurement only; nothing was retuned. Live distribution at build time: n = 0 events (S2 has had no acceptances yet). The instrumentation collects from the first acceptance forward; the first daily brief after an acceptance will carry real numbers.

## Prespecification changes to existing tests

Eight existing tests encoded the pre-R3 behavior and were updated to the behavior the rulings ordered; each update is commented at the assertion site: decline tests in `test_r2fix_d_lastlook.py` (3), `test_s2_consolidated_fix_b.py` (shared2, code6 safety labeling, shared4 watchdog note text now reading INSTALLED 2026-12-26), `test_s2_freshness_confirm.py` (deadline decline now holds; that fake returns no terminal status, so the hold correctly persists), `test_r2fix_f_s2_startup.py` and `test_s2_read.py` (MET verdicts now supplied a clean reconciliation input).

## Known limitation carried forward

S2 engine recovery's `get_quotes` full-scan fallback would hit the same venue list-endpoint wall the watchdog hit on install day (unfiltered list queries are rejected with 403); its preferred per-quote path works and is what the decline-hold processor uses. Not changed in this build: it is recovery plumbing, not evidence machinery, and the primary path is proven live.

## Live state after the build

- ops-226-runner: active, pid 24569, mode armed, killed false, probe_pending false, known_unknowns [maker_fee_schedule] (the preregistration's reserved treatment), 0 quotes sent, decisions advancing (7,976 journaled at restart check).
- ops-223-runner (control): active, pid 2404 (unchanged), manifest verify True, 137,065 decisions and advancing.
- ttl-watchdog: active. ops-225 (S1): inactive, paused, untouched.
- Suite: 378 passed. Frozen files byte-identical. Code committed on branch `beezy-ops/ops-223-mak02-nearfair-participation` (push remains blocked estate-wide: no GitHub credentials on the VM).
