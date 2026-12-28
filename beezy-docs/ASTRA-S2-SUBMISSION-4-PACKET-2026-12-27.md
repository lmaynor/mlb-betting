# Astra submission 4 packet, OPS-226 S2 target-cost arm (shopping list item 3)

Prepared Dec 27, 2026 from git only, for the parent to run through Codex. This is a packet, not a ruling and not a sign-off request that I can
make on anyone's behalf. Status of S2 and of every claim below is stated in section 1 and section 2 before any objection is answered.

## 0. Plain language first

**What this is.** Astra refused sign-off on S2 in rounds 1, 2 and 3. This packet answers the round-3 refusal objection by objection, using what has
landed since: the venue evidence build, the seven gate fixes, the venue-derived bound amendment, the tape keying join and the no-quote trace.

**The short version of where S2 stands.**

- Of the round-3 objections that apply to S2, **three are fixed in code since the ruling** (final-set recompute, decline holds, penalty labeling),
  **three are partly addressed or only half answerable by code** (confirmation timing, the watchdog, the read's completeness claims), and **three are
  still open** (recovery without terminal evidence, settlement reconciliation, the $500 wording). Details in section 3.
- Two of the open items are not defects to fix but **disagreements with Luc's recorded decisions** (settlement release, $500 wording). They are flagged,
  not resolved, in section 5.
- **S2 has never sent a quote to the venue.** Not one. All 15 baskets that cleared every gate died at a 250 ms send-boundary guard that the pipeline
  cannot meet (289 ms at best). So every measurement Astra's ruling asks for (confirm latency under load, delete-to-terminal time, maker fee, execution
  races) has **zero production data behind it**, and the only venue evidence is the Dec 25 demo probe.
- **S2 is live and armed anyway.** The code and the daily brief say it launched Dec 26, 2026 at 13:38 CT on Luc's decision ("Install the watchdog and launch
  S2 under its halts, evidence build after"), which is about 90 minutes after Astra's round-3 ruling landed (18:10Z). The registry row and two retro lines
  still say "NOT launched, NOT funded". The preregistration lists Astra approval as a launch precondition. See section 5, item D2.

**Decisions this packet needs from Luc before it goes anywhere** (section 6): how to handle the settlement disagreement, whether to submit as a
"post-launch review" given S2 is already armed, and the $500 wording.

## 1. Scope and status of what is being submitted

| Item | Status | Source |
|---|---|---|
| S2 arm (OPS-226) | **Armed since Dec 26 13:38 CT**, mode armed, killed=false, 0 quotes, 0 executions, $0 moved as of Dec 28 01:01Z | `S2-NO-QUOTE-TRACE-2026-12-27.md` (sections 1, 4); `s2_runner.py:194-199`; `ttl_watchdog.py` docstring |
| S1 (OPS-225) | Kill-paused, "permanently" per Luc Dec 25 23:34 CT; not part of this packet | `OPS-226-S2-PREREG`, "The gate this arm proceeds under" |
| Code under review | Branch `beezy-ops/ops-223-mak02-nearfair-participation-live`, tip `21560570` (Dec 27 03:08Z); live suite reported 410 passed | `S2-GATE-AUDIT-SEVEN-FIXES-2026-12-26.md` (reported, not re-run) |
| Frozen terms | Unchanged: $500 envelope, $25/quote, $200 concurrent, $100/game, primary band 0.603-0.90, 10 to 840 min window, 10 s TTL, Jan 17 quote stop | S2 prereg; every fix report says no term changed |
| Frozen-six change | `candidate.py` changed under Luc's Dec 26 20:31 CT authorization (future-timestamp bound only), manifest re-frozen at `2156057`; the other five files' hashes unchanged | gate-audit report; commit message of `21560570` |

Scope note: the consolidated ruling covers S1 and S2 together. Astra's "shared layer" objections apply to S2 and are answered here. S1-only
objections (kill recovery in S1, S1 logic, worked baskets A and B) are out of scope; Luc kept S1 paused. The preregistration's launch gate 3 says
"consolidated Astra approval of the built S2 together with the fixed S1", which cannot be literally met if S1 never runs (flag D5).

## 2. What I read, and what I did and did not check

Read: the R3 ruling in full (and confirmed R2 and R3 are different files); `R2-DISPOSITION-2026-12-26.md`;
`OPS-226-S2-PREREG-2026-12-25.md` (gate record, settlement completeness, Amendment 1, decisions records Dec 26 and Dec 27);
`S2-GATE-AUDIT-SEVEN-FIXES-2026-12-26.md`; `TAPE-KEYING-JOIN-BUILD-2026-12-26.md`; `S2-NO-QUOTE-TRACE-2026-12-27.md`; the OPS-226 registry row (first
6,500 characters of 27,712); the retro list's S2 lines. In the code branch: `s2_engine.py` (decline holds, `_venue_quote_lookup`, last-look path),
`s2_risk.py` (planning count, fee bound, worst case), `s2_read.py` header, `ttl_watchdog.py` header and `sweep`, `venue_reconcile.py` and
`confirm_latency.py` headers, `mlb/execution/kalshi/rfq_client.py` on `origin/main` (the venue client's `get_quotes`), the diff of commit `880c219c`
for `s2_engine.py`, and its new test names.

I did **not**: run any test (the 357, 368, 396, 403 and 410 suite counts in the reports are theirs); verify any hash or manifest; read
`R1-FIX-ROUND-2026-12-26.md` or `R1-DISPOSITION-2026-12-26.md` beyond headers (the R2 disposition covers the items I needed); read the gate
integrity audit itself (`S2-GATE-INTEGRITY-AUDIT-2026-12-26.md` is cited by the decisions record but is not on this branch), the first-take fix report,
the venue evidence build's own report (none on this branch; its record is one commit message), `settlement_sweep`'s body (only its definition at
`s2_runner.py:964`), or the contents of the watchdog and venue-evidence test files beyond their names; reproduce the Dec 25 demo probe. Where a
statement below depends on one of these, it is marked "reported" or "unverified".

## 3. Round-3 objections, one by one

Disposition vocabulary: **FIXED** (change in code with a named test, not re-run by me), **PARTLY**, **OPEN**, **DECISION** (Luc's), **VENUE FACT**
(only a measurement can settle it), **DISAGREE** (conflicts with a recorded decision). R3 means the round-3 ruling, quoted in substance.

### Shared layer

**S-1. Confirmation timing.** R3: the half-second allowance is unmeasured; the clock starts at receipt, not venue acceptance; a pre-call boundary check
does not show when confirmation reaches the venue; replace with instrumented latency and a measured budget, or decline rather than claim a
venue-timed guarantee.
- Disposition: **PARTLY. Measurement owed (VENUE FACT).**
- Evidence: monotonic receipt anchor with fail-closed on a missing anchor (R2 fix, test `test_r2fix_s2_missing_receipt_anchor_fails_closed`); effective
  budget is the 3.0 s window less the 0.5 s margin (`s2_engine.py:970`, `confirm_latency.py` constants). **New since R3:** commit `880c219c` emits an
  `s2_confirm_latency` event on every accept-path outcome (receipt to handler, receipt to confirm call, confirm call duration), and `confirm_latency.py`
  reports the distribution against the 3.0 s and 2.5 s figures. It measures only; it never feeds a decision.
- What is not there: any data. S2 has sent nothing, so no accept-path event exists in production (trace, section 4). The only venue timing is the demo
  probe: confirms landed 0.01 to 0.30 s after the call and execution about 1.06 s after confirm; a non-confirm cancelled exactly 3.000 s after acceptance
  (registry row). The demo's own timeout does not measure acceptance-to-receipt plus outbound latency under load, as R3 says.
- Open for Astra: whether "decline rather than claim a venue-timed guarantee" is acceptable as the stated posture until a distribution exists. The
  packet claims no venue-timed guarantee.

**S-2. TTL and watchdog.** R3: the backstop waits more than 12 s (10 s TTL plus 2 s grace plus a sweep interval); `delete_latency_s` is creation to delete
initiation, not deletion to terminal; the unit interval is 2 s while the Python default is 5 s; cannot identify a venue-created quote whose ID was
never persisted; no complete pagination or reconciliation; recovery is unavailable while the arm is dead or hung. Replace with durable attributable
send intents and a supervised, account-aware recovery; keep exposure reserved until authoritative terminal evidence; prove it by killing each runner at
every persistence boundary.
- Disposition: **PARTLY. Facts changed since R3; the core objection stands.**
- New facts: R3 said the watchdog was "built but not installed". It **is installed** (Dec 26, systemd unit `ttl-watchdog.service`, `Restart=on-failure`,
  `RestartSec=15`, guarded by `watchdog_service_guard.py` and a cron; watches the control, S1 and S2 journals read-only). Defaults are TTL 10 s, grace
  2 s, interval 2 s (`ttl_watchdog.py:47-49`), so the 12 s delete-initiation threshold R3 criticised is unchanged. The sweep now uses per-quote polling
  because the production list endpoint **rejects unfiltered queries with HTTP 403** (a `creator_user_id` or `rfq_creator_user_id` filter is required,
  live-verified Dec 26; `ttl_watchdog.py` docstring in `sweep`). Quote intents are persisted before the send check (the journal holds 15
  `quote_intent` rows for the 15 survivors; trace section 2), which supports "durable intents".
- Not addressed: a venue-created quote with no persisted ID is unobservable by construction in per-quote mode (the code says foreign quotes are
  unobservable); the delete-latency definition is unchanged; I found no document showing the boundary-kill matrix (kill at intent, create, ack
  boundaries) was run. A `test_ttl_watchdog.py` (573 lines) exists; I did not read it.
- The watchdog has never deleted anything in production: no venue quote has ever existed (trace, section 4).

**S-3. Status and tape checks, final snapshot.** R3: both arms may drop an aged-out book at the final check without recomputing the median, basket fair
or adverse-move check; build one immutable constituent set at the end and recompute from it.
- Disposition: **FIXED in code after R3, not re-run.**
- Evidence: commit `880c219c` (Dec 26 19:38Z, after R3's 18:10Z), "final-set recompute". Named tests in `tests/test_venue_evidence.py`:
  `test_s2_final_set_recompute_via_market_check_path`, `test_s2_final_set_recompute_passes_and_recomputes_fair`,
  `test_s1_final_set_median_recompute_declines_on_final_set_move`.
- Not confirmed: that the tests build R3's exact scenario (four or more books, one aging out under advancing clocks, three remaining, compared with an
  independent reconstruction); I read test names only. Scratch coverage remains limited to REST status polling (VENUE FACT, demo probe Q5: no scratch
  signal exists in the communications channel).

### S2 code

**C-1. Recovery can release exposure without terminal evidence.** R3: `_venue_quote_lookup` scans status listings without demonstrated complete
pagination; the cancel-pending and uncertain-send paths release on a successful scan returning no row after deletion; intent, orphan and uncertain-send
paths treat repeated absence plus grace as proof. Replace: keep ambiguous cases reserved and disarmed until authoritative terminal status or a complete
paginated history with an established completeness boundary.
- Disposition: **OPEN. Evidence made it more specific.**
- What the code does: `_venue_quote_lookup` (`s2_engine.py:1294`) returns "query succeeded, no match" after scanning `open`, `executed`, `cancelled`,
  `expired` with `reader.get_quotes(status=...)`. The production client's `get_quotes` (`mlb/execution/kalshi/rfq_client.py`, `RFQProdQuoteClient`,
  checked on `origin/main`) issues **one** GET with only a `status` parameter and reads only the `quotes` key: no cursor, no limit, no creator
  filter, no follow-up page. The docstring of `_venue_quote_lookup` claims a "complete status scan"; the code does not establish completeness.
- Two readings, neither tested by me. (a) If the venue paginates `GET /communications/quotes`, a truncated first page looks like "absent" and the
  absent-proof can release a live reservation, which is R3's objection verbatim. (b) The watchdog note says the production endpoint 403s unfiltered
  queries; if a status-only query counts as unfiltered, the lookup raises, `_venue_quote_lookup` returns "query failed", and an uncertain send with no
  venue ID can never be resolved (it stays reserved, which is safe but permanent). Either way R3's replacement (complete paginated history, or keep
  reserved) is not met for quotes. **A venue fact decides which reading is true: does the production list endpoint accept a status-only query and does
  it paginate?**
- The release rule R3 rejected is still the rule: two successful absent rounds spanning the 120 s grace (R2 fix; tests in
  `tests/test_s2_r1fix_absent_proof.py`, not read). The decline-hold path keeps it deliberately (test `test_s2_decline_hold_releases_on_absent_proof`, see C-2).
- Related new work: `venue_reconcile.py` paginates fills, settlements, positions and balance with cursor chains (`MAX_PAGES = 50`,
  `PAGE_LIMIT = 1000`) and marks the whole run incomplete if a chain does not terminate (`test_venue_reconcile_incomplete_pagination_is_not_clean`).
  That is the right pattern, but it feeds the **read**, not the recovery lookups.

**C-2. Last-look decline releases the reservation immediately.** R3: `Q_DECLINED` and immediate release; the demo says a non-confirm cancels at
acceptance plus 3 s, not at the local decline; retain the reservation until authoritative terminal cancellation or execution.
- Disposition: **FIXED in code after R3, with one residual.**
- Evidence: commit `880c219c`: every decline path now calls `_hold_decline_reservation` (`s2_engine.py` around lines 940-1010 of the branch); the hold
  is released only on venue status cancelled or expired, or after an executed fill is booked, or after the absent-proof; a still-open declined quote is
  deleted and held. `all_terminal` now includes `decline_held_count == 0`. Tests: `test_s2_decline_reservation_held_until_venue_terminal_and_latency_recorded`,
  `test_s2_decline_hold_books_execution_when_venue_executed`, `test_s2_decline_hold_releases_on_absent_proof`.
- Residual: the third release path is the absent-proof, which is C-1's open question (with the same lookup).

**C-3. Settlement is not independently reconciled.** R3: `settlement_sweep` can reconstruct an outcome from leg results, write a local settlement, run
local cash reconciliation and pass the cashflow to the risk ledger, so "ambiguous positions always stay reserved" is too broad. Replace with ingesting
authoritative settlement and cash records, keeping the position open and reserved when missing or ambiguous; local reconstruction diagnostic only.
- Disposition: **DISAGREE with a Luc decision (flag D1); read-side half FIXED.**
- Luc's decision, Dec 26 about 19:04 CT, "Card 2": leave the settlement release as is; the audit path is enough; reconciliation is an input to the read and
  an integrity check, not a gate on ledger release. Recorded in the preregistration's decisions record, item 1. The R2 disposition had already
  classed this as an input build.
- What changed on the read side after R3: `venue_reconcile.py` joins journal executions and settlements to venue fills and settlement rows **by
  venue identifier**, field-checks count and fee per execution, reports venue-only fills, and treats an incomplete run as inconclusive. The S2
  read gates integrity on it (`test_read_integrity_gates_on_venue_reconciliation`) and excludes venue-unreconciled settled fills from the
  projection (`test_read_projection_excludes_venue_unreconciled_settled_fills`).
- Not changed (as far as I could see): `settlement_sweep` (`s2_runner.py:964`) still releases from local reconstruction. I did not read its body,
  and the evidence-build commit touched `s2_runner.py` by 26 lines; I did not confirm the sweep is untouched.

### S2 logic

**L-1. The $500 maximum remains conditional.** R3: headroom reservation is useful, but read-back and deletion happen after creation, the anomaly fixture
allows an execution larger than the pre-bound before a halt reacts, five demo executions do not establish a universal maximum or measure the maker fee;
for a hard maximum, obtain a venue-enforced pre-acceptance limit or reserve against a demonstrated enforceable upper bound; otherwise state the
conditionality. Whether to change the preregistered wording is Luc's.
- Disposition: **DECISION (Luc), unchanged. New code facts below.**
- Since R3, Amendment 1 (Luc, Dec 26 19:04 CT) moved the per-quote bound from the census's ceiling estimate to the venue-derived count, and the gate
  audit then found the planning count had to branch on the RFQ's `target_cost_excludes_fees` flag (commit `ddfa3600`): with fees excluded the venue
  derives a larger count and the true worst case can exceed T (audit example: T = $25 at p = 0.65 plans 37.54 / $24.9989 fee-inclusive but derives
  38.46, worst case $25.6115, which would breach the $25 cap). The read-back remains the authority in both modes and any breach deletes the quote and
  halts. The maker fee is still unmeasured (never filled as maker).
- Options for the wording (Luc's, not mine): state "$500 holds conditional on the pre-bound plus read-back chain" (R3's second route), or obtain a
  venue-enforced limit (R3's first route; no document shows one exists).

**L-2. The projection and safety read can overstate evidence.** R3: operating days detected from the journal's own window do not establish
availability or an independently complete eligible calendar; the read calls internal confirmation failures "penalties" and can return safety MET with no
independent penalty evidence; integrity MET rests on local execution and cash consistency. Replace: freeze an eligible-day definition and reconcile it
day by day against independent service, availability and slate evidence (inconclusive when unknown); label confirm events a proxy; make the
venue-penalty criterion inconclusive without venue evidence; gate venue-completeness on identifier-level reconciliation.
- Disposition: **PARTLY.**
- Fixed after R3 (`880c219c`): the read labels the count a proxy (`missed_confirm_penalties_is_proxy: True`), the venue-penalty criterion is always
  `"inconclusive"` because the venue penalty schedule is unmeasured (`s2_read.py` header, lines 32-36), and integrity is gated on identifier-level venue
  reconciliation (C-3).
- Not addressed: a frozen eligible-day calendar reconciled against independent service and slate evidence. The R2 fix (denominator = recorded
  operating days inside the service-active window, missing dates make it inconclusive; test
  `test_r2fix_f3_missing_operating_day_makes_projection_inconclusive`) is the version R3 judged insufficient. No document since describes a
  frozen calendar.

### Worked target-cost basket cfe38cb1

R3's calculation (T = $10, raw NO fair 0.6590190, four books per leg, 742.4 minutes, two game keys) used the **superseded ceiling bound**. I recomputed
it with R3's own expressions and with the amended basis in `s2_risk.py`. My ceiling-bound figures reproduce R3's to the cent, which checks the
method. Fee bound = `ceil` to $0.0001 of `0.07 * C * p * (1 - p)`, as R3 states it; I did not run the code's `candidate.fee_max`.

| Step | R3 (ceiling bound) | Amendment 1, fees inside the budget | Amendment 1, `target_cost_excludes_fees` |
|---|---:|---:|---:|
| Price p after reserve and tick | $0.64 | $0.64 | $0.64 |
| Planning count C | 28 (`ceil(10 / 0.36)`) | 15.24 (`trunc2(10 / (0.64 + max(0.016128, 0.01)))`) | 15.62 (`trunc2(10 / 0.64)`) |
| Fee bound | $0.4516 | $0.2458 | $0.2520 |
| Principal, `C * p` | $17.92 | $9.7536 | $9.9968 |
| Planned worst case | $18.3716 | **$9.9994** | **$10.2488** |
| NO-win cashflow, `(1 - p) * C - fee` | | +$5.2406 | |
| YES-win cashflow, `-(p * C) - fee` | | -$9.9994 | |

All three bases fit the $25 per-quote cap, the $200 concurrent cap and the $100 per-game cap with an empty ledger. Gates not evidenced in the retained row (same
ET slate date, which needs actual scheduled start times, since the tickers date Dec 26 and Dec 25) remain open, as R3 says. The actual maker fee is
unmeasured, so cashflows are conditional. An unfilled quote needs client-side cancellation; venue expiry cannot be assumed (demo probe Q3).

## 4. What has landed since R3 and is not an R3 objection, so Astra should see it

1. **Tape keying join, live Dec 26 19:43 CT (Luc).** Commit `b63bae41` (replay `1ca0f33`): tickerless player-prop, spread, period and team-total rows are
   keyed by exact identity; demanded tickers the reader could price rose from 72 of 4,652 to 521 of 4,652 on a banked snapshot (reported; the
   replay's own limits are stated in its report). Zero ambiguous, zero poisoned claims on the snapshot. Strike conventions checked against 13,838 of
   13,838 catalog entries. PROT series deliberately unkeyed. `consensus_tape.py` is shared with the frozen control, which changed its tape reader with it.
2. **Seven gate-audit fixes, Dec 26 to 27 03:20Z (Luc, 20:31 CT).** Twin revocation order, negative-cache expiry, in-place rewrite reset, schedule
   aliases, control alias fallback, send-freshness wiring in the control, future-timestamp bound in the frozen candidate. Each has a named test that
   fails on the pre-fix code (reported). The audit that produced them examined 45 gates: 27 proven, **10 corrupt**, 8 unproven (decisions record,
   item 2). Seven decision items were fixed; **I cannot map the other three corrupt and eight unproven gates from this branch** because the audit file is
   not on it.
3. **Amendment 1 and the excludes-fees branch** (section L-1).
4. **The no-quote trace (Dec 27).** S2 made 304,874 decisions across two days; the leg stage (build plus book count) accounts for 86.6% of the
   Dec 27 decisions; **15 baskets passed every gate and produced a QUOTE decision; all 15 were aborted at the send-boundary freshness check
   (250 ms) before any venue call.** The pipeline's own decision-to-send time ran from 289 ms to 2.2 s. The 250 ms figure is an inherited code constant
   (`candidate.py:91`, copied to `s2_config.py:46`), not a frozen preregistration term. The control has 0 QUOTE decisions in 445,903 and would meet the
   same bound if its separate filter (NO_ESPN_STATE) were repaired.

## 5. Disagreements and flags (never averaged)

- **D1. Astra R3 versus Luc, settlement release.** R3 wants positions held open and reserved until independent basket settlement and cash arrive.
  Luc decided (Dec 26, Card 2) to leave release as is and treat reconciliation as a read and integrity input. Both are on the record; the packet states
  both and does not choose. Astra should be told the decision exists.
- **D2. Launch versus the preregistered gates.** The preregistration lists four conditions before any S2 quote: demo probe answers, S2's own halts,
  consolidated Astra approval, and Luc's launch tap. Luc's tap came with an explicit "evidence build after", about 90 minutes after R3, so condition 3
  was not met at launch. The preregistration's decisions record and the OPS-226 registry row ("Status: building ... NOT launched, NOT funded") do not record
  the launch; the retro list says "NOT launched" at the Dec 26 midday addendum and "S2 is live" later. The launch is recorded only in a code
  docstring (`ttl_watchdog.py`), a code comment (`s2_runner.py:194`), and the no-quote trace. I found **no dated decision record** for it on this branch.
- **D3. The post-fix claim versus the journal.** The deployment note in `TAPE-KEYING-JOIN-BUILD-2026-12-26.md` says the S2 leg-build failure share
  was 25-32% in the first post-restart windows (100 of 393, 160 of 495) against 41.5% before, and the no-quote trace attributes the same 25-32% figure to
  the first-take fix report. The trace says that was a 372-decision post-restart sample and that the full Dec 27 journal shows the leg stage at 86.6%
  (leg build failed alone 54.8%). The trace is the later and fuller record; the earlier figure should not be repeated to Astra.
- **D4. R3's premise is out of date on the watchdog.** R3 says it is not installed; it is (S-2). The packet states the new fact and keeps R3's
  objections on what the installation does not cover.
- **D5. Gate 3 wording versus S1's permanent pause** (section 1).
- **D6. The trace's top fix is a de facto first live send.** The trace ranks "raise or redefine the 250 ms bound" first and says the replacement is
  Luc's decision. The only thing that has kept S2 from sending real quotes is that guard; there is no pause flag (journal `meta` empty, no `sends_paused`).
  Changing it before Astra's objections are answered would be the first real transmission by an arm that Astra has refused three times. I am not asking
  anyone to hold it; I am flagging that the decision and the sign-off interact, and Luc should make that call deliberately.
- **D7. Frozen files changed.** `candidate.py` was amended under authorization and the manifest re-frozen (`2156057`). It is recorded openly, but a
  reviewer who assumes "frozen six untouched" will be wrong.

## 6. Decisions this packet needs from Luc, in order

1. **D1:** may the packet present the settlement release as "decided by Luc, Dec 26, with the audit path as the control", leaving Astra's replacement as
   an open disagreement, or does Luc want to revisit it?
2. **D2 and D6:** is this a submission for a gate that has already been passed by Luc's decision (a post-launch review), or does Luc want the 250 ms
   guard change held until Astra answers? That framing changes what Astra is being asked.
3. **L-1:** the $500 wording ("conditional on the pre-bound plus read-back chain", or stay as is).
4. Record the Dec 26 launch decision in the preregistration's decisions record and the OPS-226 registry row, so the registry stops saying "NOT launched".

## 7. Measurements Astra asked for that no document shows have been done

All need live or demo traffic, which S2 cannot generate until it sends. Listed once so nothing is claimed that was not measured.

1. Acceptance-to-receipt and call-to-venue latency distribution under normal and stressed traffic (instrumentation exists; no data).
2. Quote age at delete initiation, delete-to-terminal time, expiry lateness, rate limits and control impact.
3. Kill or hang each runner at every intent, create and ack boundary with concurrent control traffic, reconcile all pages, and show no reservation
   released before terminal evidence.
4. Whether `GET /communications/quotes` paginates and whether a status-only query is accepted in production (C-1).
5. Advancing-clock final-set scenario against an independent reconstruction (S-3; the named tests were not read).
6. Actual maker fee, create-to-read-back races and simultaneous executions (L-1).
7. A frozen eligible-day calendar reconciled against independent service and slate evidence (L-2).
8. Reconciliation of the complete lifecycle to venue statements across voids, allowed leg misses, delayed fees and restarts (C-3).

## 8. What this packet does not claim

No edge, no profitability, no live money outcome, no venue-timed guarantee, and no claim that any suite passes (I ran none). It does not request
Astra's sign-off on anything I cannot show; it asks Astra to rule on the changed facts above and to confirm or retire each remaining objection.
