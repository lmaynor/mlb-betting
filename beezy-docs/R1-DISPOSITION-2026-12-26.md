# R1 DISPOSITION — consolidated Astra round 1 blockers vs the current tree (Dec 26, 2026)

Every R1 blocker, marked FIXED (with the named test that proves it),
DECISION ITEM (Luc's, not code), or VENUE FACT (no code can change it; the
evidence is cited). "Fixed before this lane" means the consolidated fix pass
had already landed it and this lane verified it in the current code;
"Fixed in this lane" names the brief that built it.

## Shared layer

1. **Tape consensus mixes events under one ticker — FIXED before this lane;
   named tests added in this lane.** consensus_tape._direct_constituents and
   _complement_constituents require both sides of a book pair to carry the
   same non-empty bb_event and all constituent books to share exactly one
   event, else no consensus. Tests: test_r1fix_tape_mixed_events_across_books_rejected,
   test_r1fix_tape_split_event_within_book_excluded,
   test_r1fix_tape_out_of_order_replay_deterministic (the reused-ticker /
   mixed-event / out-of-order replay Astra prescribed).
2. **Confirm deadline not anchored at receipt — FIXED before this lane.**
   S1: S1DeadlineEventQueue stamps receipt_mono before enqueue; the deadline
   is receipt_mono + CONFIRM_DEADLINE_S - queue delay - handler time, fail
   closed (confirm_anchor_unavailable) when no anchor exists; enforced at the
   transport call. S2: receipt stamp before enqueue, receipt anchor minus
   S2_CONFIRM_SAFETY_MARGIN_S, deadline re-checked inside confirm_quote.
   Tests: test_r4_c2_confirm_deadline_enforced_at_confirm_call (updated in
   this lane to the receipt anchor), test_r3_f8_confirm_deadline_exceeded_declines,
   test_s2_freshness_confirm.py suite. One defect found and fixed in this
   lane: queue delay was double-charged against the S1 budget (elapsed
   already includes it); now charged once.
3. **No leg-market status polling / no authoritative scratch input — FIXED
   before this lane (polling); the scratch input itself is a VENUE FACT.**
   Both arms poll leg-market REST status fresh at last look and fail closed
   without it (S1: KalshiLegMarketStatusProvider / market_status_provider;
   S2: leg_markets_ok from fresh get_market status). Probe Q5 established no
   scratch signal exists on the venue; REST status polling is the only
   authoritative input, which is what the code uses. One defect found and
   fixed in this lane: S1 sampled the freshness clock before the poll, so a
   live poll could read as negative-age and fail closed on a healthy market;
   the sample now follows the poll.
4. **No independent TTL cancellation watchdog — FIXED in this lane
   (Brief B), built, NOT installed.** New ttl_watchdog.py + ttl-watchdog.service:
   an independent process that reads the S1 and S2 journals read-only
   (SQLite URI mode=ro), owns exactly the venue quote ids in those journals'
   reserved states plus CANCEL_PENDING, deletes owned quotes older than
   ttl + grace from the venue's open list, never touches any other quote
   (the frozen control's quotes are unowned by construction), deletes nothing
   when the venue fetch fails, and writes a durable JSONL action log plus an
   atomic last-run report. Installation is part of the launch decision.
   Tests: tests/test_ttl_watchdog.py, 12 tests incl.
   test_r1fix_watchdog_deletes_stale_owned_quote,
   test_r1fix_watchdog_never_touches_unowned_quote,
   test_r1fix_watchdog_venue_fetch_failure_deletes_nothing,
   test_r1fix_watchdog_cancel_pending_owned_quote_is_eligible.

## OPS-225 (S1) code

5. **Kill recovery could declare success with live exposure — FIXED before
   this lane; one defect found and fixed in this lane.** Every reserved state
   counts unresolved; found-open quotes are deleted and held in
   CANCEL_PENDING until terminal evidence; SEND_UNCERTAIN uses the
   two-round + 120 s grace absent-proof. Defect fixed in this lane: when a
   delete succeeded but the client exposed no per-quote lookup (the real
   RFQClient shape), recovery ignored the delete and waited out the grace;
   it now records the delete and resolves on not-open plus an executed-list
   check (booking any execution found). Test:
   test_r4_c3_kill_recovery_resolves_cancel_pending_and_send_uncertain
   (subtests updated to R1 semantics: a found-open SEND_UNCERTAIN quote is
   deleted and held unresolved until terminal evidence, per R1 defect 1).
6. **Send-boundary clock read before a blocking journal write — FIXED before
   this lane.** The blocking event write moved before the final clock check;
   the outcome is written after the transport call. Test:
   test_s1_send_boundary.py.
7. **CLV validation incomplete; close store overwrote captures — FIXED
   before this lane; one defect found and fixed in this lane.** Full-payload
   print validation (quote_id, band, quote_price, fair_no, legs) with a
   quarantine state excluded from the halt mean and the read; close
   observations retain all captures keyed (bb_event, ticker, side) with
   latest-valid selection. Defect fixed in this lane: the close-observation
   index was created in the schema script before migration ran, so a legacy
   store without capture_ts could never open (OperationalError); the index
   is now created inside _migrate after the rebuild. Test:
   test_r4_c5_event_keyed_close_observations_and_latest_capture_wins
   (test_s1_clv.py, 14 passed).

## OPS-225 (S1) logic (read)

8. **Missingness denominators excluded quarantined/absent legs — FIXED
   before this lane** (s1_read counts quarantined and unresolved legs in
   denominators). Tests: test_s1_read.py.
9. **Settlement completeness ignored filled prints without positions — FIXED
   before this lane** (completeness rebuilt from all journal positions plus
   filled-print reconciliation). Tests: test_s1_read.py.
10. **Integrity check could pass with unknown funnel counters — FIXED
    before this lane** (unknown counters fail the integrity verdict).
    Tests: test_s1_read.py.
11. **Partial leg-build timing misclassified — FIXED before this lane**
    (partial timing goes to unknown_timing; leg-build-failed decisions stay
    in the strata population). Tests: test_s1_read.py.
12. **Missed-confirm penalty not venue-reconciled — CODE FIXED; the venue
    reconciliation itself is a VENUE FACT.** The read counts the
    our-record proxy (confirm_deadline_exceeded events) and labels it as a
    proxy. The venue's escalating maker-timeout penalty could not be
    measured on the demo venue (probe Q4: no counterparty accepted our
    quotes in ~15 minutes of trying; the penalty schedule is docs-only), so
    no venue figure exists to reconcile against. If Luc wants the penalty
    measured, that is a live-venue measurement decision, not a code item.
13. **Settlement pass rule conflated point and interval — FIXED before this
    lane** (point criterion and CR1 interval reported separately under a
    labeled precision convention). Tests: test_s1_read.py.

## OPS-226 (S2) code

14. **Runner loop omitted tape poll / schedule refresh / reconciliation /
    kill recovery / shutdown cancel — FIXED before this lane** (s2_runner
    wires tape.poll, schedule refresh, fee reconciliation, the settlement
    sweep calling engine.on_settlement, periodic kill recovery, and a
    shutdown cancel + reconcile). Tests: test_s2_runner.py.
15. **Fractional venue counts rejected by the integer parser — FIXED before
    this lane** (exact integer hundredths throughout; 21.39 parses to 2139
    and is accepted on the normal path). Tests: test_s2_fractional_counts.py.
16. **Stops did not cancel resting quotes — FIXED before this lane**
    (cancel_resting_on_stop on kill, integrity halt, and confirm failure).
    Tests: test_s2_kill_recovery.py, test_s2_runner.py.
17. **$500 halt overshootable by open positions — FIXED before this lane**
    (envelope headroom check: settled net loss + concurrent worst case +
    new quote worst case against $500 before every send). Tests:
    test_s2_risk.py.
18. **on_settlement not wired — FIXED before this lane** (settlement sweep
    in the runner loop). Tests: test_s2_settlement_wiring.py.
19. **Crash reconciliation could orphan reservations or lose executions —
    FIXED before this lane, except the single-absent-lookup proof, FIXED in
    this lane (Brief A).** Executions are booked into the ledger before
    discrepancy checks. Step D (Q_INTENT) and Step B (orphan reservations)
    previously resolved on one absent lookup; they now mirror Step F's
    absent-proof (two successful absent rounds spanning the 120 s grace,
    durable meta counters, journaled pending events; a found lookup clears
    the counters; a failed lookup counts nothing). Tests:
    tests/test_s2_r1fix_absent_proof.py (6 tests incl.
    test_r1fix_intent_single_absent_lookup_does_not_resolve,
    test_r1fix_orphan_reservation_single_absent_kept_then_released,
    test_r1fix_failed_lookup_counts_no_round); one pre-existing test updated
    to the absent-proof discipline with the reason recorded.
20. **decide_s2 missing inherited controls; fail-open on missing book counts
    — FIXED before this lane** (S2_COMPONENT_BRIDGE and S2_FEE_BOUND exist;
    missing book counts fail closed). Tests: test_s2_decide.py.
21. **CLV print with missing quote fields could validate — FIXED before this
    lane** (missing quote fields quarantine the print). Tests: test_s2_clv.py.
22. **Read completeness ignored settlement/cash reconciliation; projection
    denominator settled-fill dates only; safety read omitted
    s2_confirm_deadline_expired — FIXED before this lane** (operating-day
    denominators including zero-fill days; reconciliation in completeness;
    the deadline-expired counter in the safety read). Tests: test_s2_read.py.

## OPS-226 (S2) logic

23. **$500 maximum needs headroom reservation — FIXED before this lane**
    (same headroom check as item 17).
24. **CLV halt trigger — FIXED before this lane, per Luc's ruling.** The
    halt fires on accumulated fills with an eligible mean and exclusions
    reported, per the frozen prereg text; R1's replacement text conflicted
    with the prereg and the disagreement is recorded, not resolved in the
    replacement's favor.
25. **Projection denominator must include zero-fill operating days — FIXED
    before this lane.** Tests: test_s2_read.py.

## Decision items (Luc's, unchanged by this round)

- Objection 19's largest-game loss-share replacement criterion: not
  approved, still open; the read reports the frozen 35% ratio when defined
  and the loss share as a diagnostic only.
- Installing and starting the TTL watchdog service: part of each arm's
  launch decision.
- Launch of either arm, S1's pause lift, and S2 funding: Luc's taps only.
  Nothing in this round launches, funds, or unpauses anything.

## Venue facts (no code can change these; evidence cited)

- The venue enforces no quote TTL (probe Q3: a quote stayed open at 460 s);
  TTL is client-honored only. Our answer is the in-process sweep plus the
  independent watchdog (item 4).
- No scratch signal exists (probe Q5); REST market status/result polling is
  the only authoritative input, and both arms use it (item 3).
- The maker-timeout penalty schedule is unmeasurable on the demo venue
  (probe Q4); the S1 read's missed-confirm figure is a labeled our-record
  proxy (item 12).
- The venue derives target-cost counts from the quote's prices and the
  read-back is the only authority (probe Q1); the maker fee actually charged
  remains unmeasured and S2 reserves at the taker-fee expression as a
  documented known-unknown in the OPS-226 preregistration (post-freeze note,
  Dec 26, 2026). S2's PROBE_PENDING gate is cleared (PROBE_PENDING = False)
  on the two confirmed items.

## Suite

334 passed, 0 failed (repo-root run, Dec 26, 2026), up from the 284
baseline. Frozen OPS-223 files byte-identical (manifest verify OK).
