# R2 DISPOSITION — consolidated Astra round 2 blockers vs the current tree (Dec 26, 2026)

Every round-2 blocker, marked FIXED (with its named test), DECISION ITEM
(Luc's), or VENUE FACT / INPUT BUILD (not closable inside a fix cycle; the
fail-closed half that code can carry is noted). Suite at this disposition:
357 passed (repo-root run), frozen files byte-identical, manifest OK.

## Shared layer

1. **Last-look event identity not checked — FIXED (Brief D1).** Both arms
   now compare the current constituents' bb_event, normalized as the
   decision path normalizes it, against the quote leg's saved game
   identity before using last-look prices; mismatch or missing identity
   declines with reason leg_event_mismatch. Tests:
   test_r2fix_s1_last_look_event_mismatch_declines,
   test_r2fix_s2_last_look_event_mismatch_declines.
2. **Confirm clock at the venue — FIXED in code (Brief D4, D5); the latency
   measurement itself is a VENUE FACT.** S2 no longer manufactures a
   handler-entry anchor when the receipt stamp is missing: the event fails
   closed (confirm_anchor_unavailable). S1 now subtracts a 0.5 s safety
   margin inside the frozen 3.0 s budget (S1_CONFIRM_SAFETY_MARGIN_S),
   mirroring S2, with the deadline still re-checked at the transport
   boundary. Tests: test_r2fix_s2_missing_receipt_anchor_fails_closed,
   test_r2fix_s1_confirm_safety_margin. What code cannot supply: measured
   acceptance-to-receipt and call-to-venue latency distributions under
   load. Those are live-venue measurements; the margins are set
   conservatively inside the frozen budgets until such a measurement
   exists.
3. **Watchdog does not by itself establish the 10 s TTL — ANSWERED BY
   DESIGN, with the watchdog tightened (Brief D6).** The TTL's primary
   enforcement is each arm's in-process tick sweep (engine.tick runs in
   both runners' loops and cancels resting quotes at expiry); the
   independent watchdog is the backstop for a hung or dead runner, which
   is the failure the in-process sweep cannot cover. The watchdog now
   sweeps every 2 s and records per-quote delete latency
   (delete_latency_s, max_delete_latency_s) in its durable report, so
   expiry lateness is measured, not asserted. Test:
   test_r2fix_watchdog_report_records_delete_latency. Two limits are
   stated plainly: the watchdog is NOT INSTALLED (installation rides with
   Luc's launch decision), and a quote whose venue creation succeeded but
   whose ID was never persisted is identifiable only through the arm's
   own recovery (which reconciles ambiguous sends against venue history);
   no journal-based watchdog can own an ID it never saw, and guessing
   ownership across accounts would risk the frozen control's quotes,
   which the design refuses by construction.
4. **Market-status polling is not a scratch oracle; S2 sampled clocks
   before polling — FIXED in code (Brief D2, D3); the oracle limit is a
   VENUE FACT.** Both arms now sample clocks after each poll and
   re-validate every leg's status age and tape constituent age against
   one final clock sample immediately before the confirm decision; S2
   evaluates tape freshness at the last-look instant, not receipt time.
   Tests: test_r2fix_s2_status_clock_sampled_after_poll,
   test_r2fix_s1_last_look_final_revalidation,
   test_r2fix_s2_tape_freshness_at_last_look. The residual limitation is
   stated as the ruling asks: REST status polling is the only input the
   venue offers (probe Q5); a market can read active while scratch-
   relevant information exists elsewhere, and polling carries latency.
   The preregistrations already name REST polling as the scratch input;
   no stronger input exists to code against.

## OPS-225 (S1) code

5. **Kill recovery could release exposure on a failed executed-list fetch;
   rapid absent rounds could resolve — FIXED (Brief E1).** Any venue fetch
   failure (open list, executed list, per-quote lookup) now leaves the
   quote unresolved with its reservation intact and journals
   kill_recovery_fetch_failed; the deleted-and-not-open path requires a
   successful executed-list fetch; every absent-proof path enforces two
   successful absent rounds spanning the 120 s grace from the first
   absent timestamp. Tests:
   test_r2fix_e1_executed_list_failure_keeps_cancel_pending,
   test_r2fix_e1_rapid_absent_rounds_do_not_resolve,
   test_r2fix_e1_absent_proof_resolves_after_grace.
6. **Close selector accepted post-tip captures — FIXED (Brief E2).**
   Validity now also requires capture_ts strictly before the leg's start;
   a missing start fails closed. Tests:
   test_r2fix_e2_post_tip_capture_rejected,
   test_r2fix_e2_pregame_capture_still_selected.

## OPS-225 (S1) logic

7. **Read integrity could be `met` without venue reconciliation — FIXED in
   the fail-closed direction (Brief E4).** compute_read now takes an
   optional venue_reconciliation input; without it the integrity verdict
   is inconclusive (venue_reconciliation_unavailable), never met; with
   it, venue executions and cash are compared against the journal. The
   missed-confirm venue-penalty criterion is reported inconclusive (the
   our-record count stays, labeled proxy). Tests:
   test_r2fix_e4_integrity_inconclusive_without_venue_reconciliation,
   test_r2fix_e4_missed_confirm_penalty_criterion_inconclusive,
   test_r2fix_e4_integrity_met_with_matching_venue_reconciliation.
   The venue-reconciliation INPUT itself (an authoritative venue
   execution/cash feed wired into the read) is an input build, listed
   below with S2's settlement item as one combined item.
8. **CLV halt trigger read the CLV store's fill count — FIXED (Brief E3).**
   The trigger now counts accumulated journal fills (quarantined and
   missing prints included); the mean stays over eligible prints; trigger
   met with no eligible mean routes to the existing clv_record_missing
   integrity halt. Test: test_r2fix_e3_halt_trigger_counts_quarantined_fills.

## OPS-226 (S2) code

9. **main() read halt status from a closed ledger — FIXED (Brief F1).**
   All pre-arm recovery and halt status is evaluated and retained while
   the ledger is open; the ledger closes afterward. Tests drive the real
   main() startup path: test_r2fix_f1_main_startup_clean_does_not_raise,
   test_r2fix_f1_main_startup_halted_stays_disarmed.
10. **Arming ignored all_terminal; recovery ran only when killed — FIXED
    (Brief F2).** Startup with unresolved recovery stays disarmed and
    journals s2_arm_blocked_unresolved_recovery; the loop runs the
    cross-store recovery sweep on a 15 s cadence whenever unresolved
    reserved states exist, killed or not. Tests:
    test_r2fix_f2_startup_unresolved_recovery_blocks_arming,
    test_r2fix_f2_periodic_recovery_runs_without_kill.
11. **Last-look clock ordering and receipt-time tape freshness — FIXED**
    (Brief D2/D3, item 4 above).
12. **Settlement reconciliation is local, not independent venue cash —
    INPUT BUILD (not a fix-cycle item).** The sweep reconciles positions
    against leg results and local cash events. An authoritative venue
    basket-settlement and cash feed (durable identifiers, voids and
    leg-miss rules) does not exist in the frozen transport today; wiring
    one is a new input build against the venue API, not a defect repair.
    Until it exists, unmatched or ambiguous positions stay open and
    reserved (the fail-closed direction the code already takes), and the
    read's settlement completeness is local-consistency only. Combined
    with item 7's read input, this is one venue-reconciliation build,
    scoped for Luc's decision with the launch question.

## OPS-226 (S2) logic

13. **$500 as a hard maximum — DECISION ITEM (Luc).** The ruling's own
    replacement offers two routes: describe $500 as conditional on the
    pre-bound plus read-back chain, or obtain a venue-enforced maximum.
    The probe measured the venue's derived counts at or under the
    planning bound in every executed cell (5/5 executions, both fee
    modes), and the code reserves at that bound, deletes on any
    read-back breach, and halts on integrity breach; the 40-contract
    race in the test suite is a synthetic venue-anomaly defense, not an
    observed venue behavior. Whether the preregistration's $500 wording
    becomes "conditional on the bound holding" is a preregistered-term
    wording change, which is Luc's to make; no code change can make a
    venue-side bound harder than the venue's own derivation. The item is
    carried to Luc with this evidence, unchanged in code.
14. **Operating-day projection completeness — FIXED (Brief F3).** The
    denominator is now the recorded operating days inside the arm's
    service-active window (runner start/stop journal events); slate
    dates are no longer unioned in; any uncovered calendar day in the
    window makes the projection inconclusive with the missing dates
    listed. Tests:
    test_r2fix_f3_missing_operating_day_makes_projection_inconclusive,
    test_r2fix_f3_zero_fill_day_counts_and_slate_dates_not_unioned.

## Decision items carried to Luc (unchanged or new)

- Objection 19's replacement criterion: still open, unadopted.
- $500 wording (item 13): conditional-language change to the OPS-226
  preregistration, or leave as is with the probe evidence noted.
- The venue-reconciliation input build (items 7 and 12): scope and
  sequence with the launch decision.
- Watchdog installation, either arm's launch, S1's pause lift, S2
  funding: Luc's taps only. Nothing in this round installs, launches,
  funds, or unpauses anything.
