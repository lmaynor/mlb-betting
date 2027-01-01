# Astra consult packet: Dec 31, 2026 progress review (S2 / OPS-226)
# Commissioned by Luc, Dec 31, 2026 / Jan 1, 2027: "Take today's progress to Astra once done and make sure we're moving in the right direction. Present hard evidence and data and code snippets" and "If Astra suggests new build objects get those done too."
# Every number below is pulled from the named report on disk. The four Neon rulings of Dec 31 are appended verbatim in the Appendix as the position under review, not as settled truth.
# The questions Astra is asked to decide are in the final section, before the Appendix.

## 0. Money and calendar state (verified)

- Realized profit: $2.20 all-time. Automated realized: $0. Fills: 0. Executions: 0, all time.
- Hurdle Month 1 (opened Dec 14, 2026) closed Dec 31 at $0 automated revenue. Hurdle: at least $500/month combined net, sustained 2 consecutive months, within 90 days of Nov 16, 2026; deadline Feb 14, 2027.
- Quotes stop Jan 17, 2027, 23:59Z. Jan 20, 2027 read bar for S2: at least $250/mo run-rate on at least 100 fills, LB95 > 0.
- Frozen S2 terms: $500 pot max cumulative net loss; $25 per-quote bound ($5 canary until one venue-confirmed send with exact-cent reserve match, then $25 restores automatically); $200 concurrent; $100 per game; -$50 daily stop; -$100 intraday brake; 10 fills/day.
- Cash (venue reconciliation, Jan 1, 01:53Z): total $405.4699 exact; shard 1 $300.0000 exact; $0.00 locked; 0 KXMVE positions.
- The arm is LIVE on the Step 0 build (branch tip 2d29281) at the $5 canary. The canary has not cleared. Jan 2, 2027, 06:00Z is the next gate.

## 1. The read-back breach and its fix

Reports: OPS-226-READBACK-BREACH-DIAGNOSIS-2026-12-31.md; OPS-226-STEP0-RESTART-2026-12-31.md.

- Dec 31, 18:23 CT (00:23:09Z): the arm sent its first live quote ever (2-leg cross-game combo MIA@OKC + NYK@PHX, NO at 0.69, target cost $1.00, fee-inclusive). Venue quote id 728242c5-cb28-862a-93ea-66717ea84686.
- The venue derived 3.07 contracts. The local planning bound was 1.43. The read-back guard deleted the quote in the same second (DELETE 200) and tripped the integrity halt; the arm killed itself. Zero executions; the quote's true worst case was $2.1413, inside the $5 canary.
- Root cause, proven to the cent: the venue sizes a target-cost quote on the counter price (1 - p = 0.31) at the requester's taker fee coefficient 0.07. The production estimator used our own NO price (0.69) and the maker coefficient 0.035: trunc2(1 / (0.69 + 0.035 x 0.69 x 0.31)) = 1.43. The probe form, trunc2(1 / (0.31 + 0.07 x 0.31 x 0.69)) = 3.07, is the unique exact match among all candidate formulas tested (table in the diagnosis). The Dec 26, 2026 demo probe had documented the venue's derivation and warned it depends on the requester's fee schedule; the production estimator substituted both variables anyway. The defect was latent from Dec 26 and guaranteed to fire on the first target-cost NO quote above 0.50 against a percentage-schedule requester.
- The fix (Neon ruling RUL-20261231-s2-readback-restart, Appendix A): planning bound = ceil2(T / (1 - p)), exact Decimal, ROUND_CEILING to 0.01 contracts. bound(1.00, 0.69) = 3.23. Proof obligation discharged: all 8 Dec 26 probe cells plus the live cell satisfy venue_derived <= ceil2 (worst cell: T=10 incl, no_bid 0.78, venue 43.47 vs bound 45.46); no integer-ceil fallback needed.
- Mandatory post-read-back reserve true-up wired: record_readback now recomputes reserved_fee and reserved_wc at the read-back count inside the same BEGIN IMMEDIATE transaction. Tonight's cell: reserve worst case 2.2529 before, 2.1413 after, matching the venue to the cent. Disclosed limitation: journal intent rows keep pre-true-up values; the live risk ledger (what the caps read) is trued up.
- Full suite on the exact deploy tree: 710 passed / 2 skipped / 0 failed.
- Venue reconciliation before restart, all four checks passed: 0 open quotes and the flagged id absent; GET quote returns 404; 0 fills; balance exact (above). The $0.9975 residue was closed append-only (event reconciled_cancelled_absent_on_venue; quote cancel_pending to cancelled; hold released).
- Restart: Jan 1, 01:55:41Z through the service guard, $5 canary bound in force. Post-restart: RUNNING and deciding (decisions_total 662,318 and rising at verification), first conservation event on the new build discrepancy 0, orphan outcomes 0.

## 2. Plumbing: the queues (Step 1 audit; Step 2b build)

Reports: OPS-226-STEP1-PLUMBING-AUDIT-2026-12-31.md; OPS-226-STEP2B-INTAKE-FIX-2027-01-01.md.

Population: Dec 31 slate 20:00Z-01:00Z, 90,859 unique claimed RFQs (shed_stale 78,681; fast_abstained 8,279; evicted_deleted 3,395; decided 504).

Shed decomposition (all 78,681 rows accounted):
- Arrived already stale 15-45s at the receive stamp: 31,447 (40.0%). Venue-side: frames arrive in tight batches whose freshest frame is typically ~12s old (batch minimum age p50 11.99s across 933 batches of 20+ frames); arrival age anti-correlates with arrival rate. Clock skew refuted: host-vs-Kalshi offset +0.8s plus/minus ~0.05s (scored ages are understated ~0.5s, so shed is marginally worse than reported).
- Arrived fresh (<=15s), aged past T_fresh in the intake claim queue: 28,794 (36.6%); dwell p50 19.5s, p75 30.2s.
- Arrived already stale >45s: 14,556 (18.5%); arrival age p50 70.6s, p95 145s.
- Restart-stranded claims reconciled as shed: 3,884 (4.9%).
- The gate's steady-state shed population (arrived <=15s): 90.7% aged in queue, 9.3% restart-stranded. Entirely host-side.

Evictions: 100% of the gate population (3,317 of 3,395) is evaluation-queue starvation: evaluation time exactly 0.000s (deletion discovered at pickup; the evaluation never ran); queue wait p50 26.1s, p95 47.3s, against observed venue lifetime p50 28.9s. Under newest-first service, an item not picked up within ~15s is effectively never picked up while inflow continues. At the decided population's pricing rate (86 of 504 = 17.1%), about 566 pricing candidates burned.

Corrected scorer (two scorer defects found and fixed in the audit; both prior null readings were scorer artifacts):
- Candidate receipt-to-decision: n=86, p95 = 298,854.5 ms. Bar 500 ms: FAIL on a real measurement.
- Venue age at POST: n=1, p95 = 120.78s (the single send's decision-to-send alone was 113.6s). Bar 5.0s: FAIL.
- Settling measurement verdicts on the Dec 31 slate: Accounting & Plumbing FAIL (accounting itself perfect: discrepancies [0,0,0], orphans [0,0,0]); Funnel Unblock PASS (86 reached candidate pricing vs bar 20); Canary Clearance FAIL (0 venue-confirmed sends).

Step 2b (Python queue fix, built, tested green, NOT deployed): branch tip 6730242, suite 720 passed / 2 skipped. Contents: newest-first IntakeDrain pickup; DeadlineEventQueue klass-0 switched to earliest-venue-created-first; AsyncEventJournal for audit event() writes (sync event write 57.3 ms/call vs async enqueue 0.007 ms/call); the Step 1 quotes_sent counter fix. Measured costs on this box: fast screen ~2 ms idle; evaluation (handle_event) mean 345-916 ms under load, of which synchronous journal commits are ~391 ms per evaluation (Journal.event 3 calls ~150 ms; record_decision ~122 ms; record_funnel_claim ~64 ms; record_funnel_outcome ~56 ms); threaded screening is slower (689 items/s at 1 thread vs 366/s at 2). Calibrated replay of the real Dec 31 arrival stream (reproduces the night: 503 decided modeled vs 504 real; contention multiplier 50, i.e. effective screen ~100 ms/item under load; peak arrival 4,451 claims in the peak minute):
- This package: decided 702 (vs 503 old), steady-state shed 0.726 (bar <0.10), evicted share of screen-passing 0.711 (bar <0.15), receipt-to-decision p95 23.6s (bar 0.5s).
- No variant approaches any bar, including tripled intake workers (shed 0.514) and doubled evaluation availability (shed 0.723, p95 17s). The gap is a factor of roughly 5-10 in effective throughput at peak.
- The lane stopped at its own deploy gate: the Jan 2 gate reads the Step 0 build.

## 3. Staleness decomposition: where the old odds actually come from

Report: WITNESS-STALENESS-DECOMPOSITION-2027-01-01.md.

Method: 117 journal legs decided Jan 1, 03:30-03:58Z, joined exactly to the surviving tape; recorded age splits into tape-visible age plus reader excess. The direct_2book subset's recorded median (190.7s) reproduces Step 2c's published 193s, so the sample is the right population.

| Component | Median | Mean | Share of mean |
|---|---|---|---|
| Recorded newest-quote age (n=117) | 307.0s | 534.0s | 100% |
| Tape-visible age (freshest stamp already on tape) | 10.4s | 79.2s | ~15% |
| Reader excess (fresher quote on tape, runner had not read it) | 191.3s | 454.9s | ~85% |

- In 98.3% of legs a fresher quote was already on the tape than the one the runner used. Same-book control (n=80): the very book the runner quoted from had a fresher quote on the tape by a median of 139.2s. Not a book-selection artifact.
- Reader excess grew across the hour: median 185s (03:30-03:46Z) to 941s (03:46-03:58Z).
- Upstream stages, all measured the same night: book stamps reach our recorder a median of 0.08s old (kalshi 0.12s, polymarket 0.0s, novig 0.12s; p99 ~8s). Follower fold latency p50 0.134s, p99 1.07s (n=10,044). Tape ingest lag for NBA game lines: median ~0s, p95 4.1s. The Dec 29 failure mode (follower ~64 minutes behind) is verified absent.
- The binding stage: the runner's tape reader polls with a per-call budget of 4 MB (POLL_READ_BUDGET_BYTES, added Dec 30 as the wedge fix) inside the same main loop carrying the ~391 ms/evaluation synchronous journal cost, against tape growth of 1.43-1.9 MB/s. The reader needs a full-budget poll at least every ~2.8s just to hold position; restarts and rotations add ~320 MB warm-tail re-reads through the same gate.
- Source cadence: republication medians 1-7s per (book, line, side) for the books dominating consensus; per-key median stamp-change interval 14.2s (game lines), 16.4s (props); only 4.3% of game-line keys and 5.9% of prop keys have median change intervals over 300s.
- The 600s bound: 35.0% of joined legs recorded a newest age over 600s, but only 4.3% were over 600s on the tape; for 30.8% of legs, reader lag alone carried the newest stamp across the bound. On genuine two-book markets the bound almost never binds on substance (Dec 31 pilot: oldest stamp over 600s in 0.3% of direct_2book legs). Where it does reject the freshest price available anywhere is the lastknown_tape population (median newest 509s): a coverage absence, not a cadence artifact.
- Expected recovery if the reader merely kept up: the priced population's median newest age falls from ~193s to the tape-visible ~3-31s range.

## 4. Direct pull vs tape, live (NYK@PHX)

Report: BESTBOOK-DIRECT-VS-TAPE-LIVE-2027-01-01.md. Luc's order: poll BestBook directly at 1-2s cadence for a live game and compare against the tape at matched instants; premise stated by Luc: "We have no rate limiting with bestbook."

- Game: NYK@PHX, tipped 02:10:39Z, still live at 04:54:09Z (overtime). Direct side: production REST route GET /v2/events/{id}/lines, polled continuously; sustained median inter-poll gap 2.01s, payload-bound (median round trip 1.88s for 2,444 lines, ~14,000 prices). Roughly 1,900 polls across the night: zero errors, zero HTTP 429, zero throttling. Luc's no-rate-limiting statement confirmed at sustained maximum polling.
- Direct newest-quote ages (04:03:38-04:38:37Z, 1,004 polls): moneyline median 1.3s old, 100% of polls at most 10s; spread per-line median 2.1s; total freshest line 0.9s but per-line median 67.4s, because the board carries ~265 alternate totals the books stop updating late (a board property, identical in the tape).
- 44 matched pairs (04:34-04:59Z): moneyline tape 4.3s vs direct 2.3s; spread 8.6s vs 4.8s; total 65.2s vs 70.8s. Direct materially fresher (>30s) in 0-3 pairs per market; tape materially fresher in 12-13 pairs per market (a push stream beating a 2s poll).
- BestBook's own live cadence on this game: value changes per minute, totals ~5,060, spreads ~3,770, team totals ~3,112, player points ~2,290. Median interval between value changes per active price: totals 3.3s, spreads 4.2s, moneyline 8.8s.
- Conclusion in the report: the REST board and the stream are the same feed. Direct pull at decision time would have shown the runner the same ages the tape showed, single-digit seconds on moneyline/spread. The test does not reach the pre-game combo/prop legs S2 actually prices, and it is one marquee game; a low-attention game's source cadence is unmeasured.
- A VM replacement at ~04:02Z destroyed the first sampling window; two surviving snapshot rows show the same pattern.

## 5. FV_MISSING: triage and gap scoping

Reports: OPS-226-FV-ATTRIBUTION-TRIAGE-2027-01-01.md; FV-GAP-SCOPING-2027-01-01.md.

The Lakers pilot (LAL@NOP, Dec 31): 5,539 unique game-touching candidates traced; 4,961 (89.6%) stopped FV_MISSING; zero quotes in every phase. In zero of the 4,961 was the Lakers leg itself the missing one.

Mechanism, proven at code level (see Snippet 2): in _build_leg_inputs_partial, a leg whose ticker has fewer than 2 contributing books on the consensus tape (tape.leg_constituents returns None), with no midpoint construction, no prop build, and no fallback, is assigned leg_failures[ticker] = "fv_missing" and is never appended to the built leg list, so it cannot appear in any decision record or trace. The per-leg failure map is computed on every build and was never journaled. Triage sample of 50 of the 3,546 unattributable baskets: every basket died on at least one leg with no constituents at arrival; 0 of 50 coverable at arrival; 0 false rejects. Duplicate leg rows in the pilot trace are a harness re-emission artifact; the pricer contains no duplicates.

Full-slate scoping (decided population, Dec 31 18:00Z to Jan 1 06:00Z): 15,533 FV_MISSING baskets; 60,570 failing leg instances across 15,499 baskets.

| Bucket | Legs | Share | Content |
|---|---|---|---|
| A: derivable from sanctioned machinery we already have | 17,198 | 28.4% | A1 rebounds/assists/threes props 15,414 (25.4%; 1,537 baskets); A2 alternate spread/total rungs 1,703 (2.8%); A3 team totals 81 (0.1%) |
| B: derivable only from a model we own that has not cleared its gate | 39,405 | 65.1% | B1 moneylines via the game engine 25,134 (41.5%; 5,739 baskets); points 10,467; PRA 2,040; double-doubles 941; steals 394; blocks 286; triple-doubles 143 |
| C: needs a model that does not exist | 3,568 | 5.9% | 1H/1Q game markets 2,417 (468 baskets); race-to 1,029 (196); steals+blocks combos 122 |
| D: genuinely unpriceable | 399 | 0.7% | Legs on games already final (Dec 29/30 dates circulating Dec 31) |

Cumulative basket recovery if served: A alone 1,863 baskets (12.0%); A+B 14,067 (90.8%); A+B+C 15,349 (99.0%). The residual 150 baskets each contain a settled-game leg and should never price.

Bucket facts Astra should weigh:
- A1 needs no building. The rebounds/assists/threes models (MOD-REB-v2/MOD-08, MOD-AST-v2/MOD-09, MOD-3PM-v2/MOD-10) are finished, graded, and already wired into the live runner as an unanchored fair-value source (price_source model_fv_prop, live since Dec 29, exempt from the book-count gate by design). They produced nothing on Dec 31 because that night's serving file was never generated (Section 8). Scoping's FV-first verdict for A1: defensible on its recorded calibration (Tier-2 outcome ECE 0.009 to 0.015); a witness-divergence bound cannot gate this bucket because measured model-vs-market disagreement where a witness exists is a 12-15c median.
- B1 is the biggest single lever by baskets (5,739) and the weakest evidence. There is no model-implied path for game legs in code. MOD-39's totals claim failed its paired grade (gain -0.00203, verdict REVERT_TO_REFINEMENT); its refinement MOD-65 has never been fitted or graded (heavy phase held since Dec 17; registry: taking closed, maker-fair only); live w_model = 0.00. Two thirds of B1 legs (16,893) were priced later that night, so a witness-retention fix is the cheaper first answer for most of the bucket; the model is the only answer for the never-keyed third (8,241 legs; e.g. SAS@CHA moneyline appears in 1,219 pilot-window baskets, priced in none). Scoping's adverse-selection note: a moneyline RFQ on a game the tape is not carrying is the most informed-looking flow in the inventory.
- B2-B7 each fail FV-first on their own evidence, not on witness absence: MOD-46 (points) below bar and never Neon-reviewed; MOD-36 (PRA) below bar, weight-ineligible; MOD-48 (double-doubles) missed its B2 bias sub-clause by 0.03pp (-0.766pp against a -0.74pp floor), the shortest refinement path in B; MOD-28 (steals) fails the priced slice; MOD-50 (blocks) failed all four bars on Dec 31 (paired gain -0.03845, CI entirely below zero; slope 0.818; ECE 0.0397); MOD-54 (triple-doubles) failed its dev gate. None has a serving generator.
- C1 (period markets) is the cheapest unbuilt item: a two-parameter construction (first-half share and sigma) plus a derivation-error grade; days of scope. C2 (race-to) needs a real scoring-process model. C3 cannot be scoped until the steals/blocks models clear.
- Luc's doctrine correction, verbatim, delivered during the scoping: "That was the point of the models" and "So we don't need odds always." The scoping's one-sentence answer: nothing technical stops us from pricing the gaps from our own fair value; the biggest block is an ungenerated nightly file, the second is that most of our models have not passed the tests we set for them, and the funnel's habit of treating a market price as a precondition is a policy choice that Luc's Dec 29 orders already reversed for the three finished prop families.

## 6. Intelligent alternate-line extrapolation: built and shadow-graded

Report: ALT-EXTRAPOLATION-GRADE-2027-01-01.md. Luc's design, approved by his tap Jan 1: fit the extrapolation to each market's own ladder instead of assuming a fixed curve. New module ev/ladder_extrapolation.py (branch beezy-ops/ops-226-alt-extrapolation, tip fb8d699; new files only; NOT wired into the runner, NOT deployed). Approximation class name: ladder-fitted rung derivation. Method: convert each rung price p at strike x to z = Phi^-1(1 - p); fit weighted least squares (delta-method inverse-variance weights times recency exp(-age/900s)); linear form = a Normal whose mu and sigma come from this market's ladder; quadratic (skew) form selected only when it cuts weighted SSE by at least 20%, |t| >= 2 on the quadratic coefficient, and the implied density stays positive. One robust pass drops a rung whose residual exceeds 2.5x fit RMSE.

Grade: the scoping's 877 alternate spread/total leg instances from Dec 31 FV_MISSING baskets that printed later that night; contemporaneous method (derive at the moment the demanded strike first prints at least 60s after its basket, from the rest of the ladder; the demanded ticker never enters its own ladder). Control: the scoping's plain fixed-curve method replicated exactly (fixed sd 18.0 totals / 12.0 margin).

| Population | n | Bias | MAE | p95 | Max | Share >8c |
|---|---|---|---|---|---|---|
| Identical sample, fitted | 59 | +0.53c | 1.13c | 2.20c | 2.43c | 0.0% |
| Identical sample, plain | 59 | +0.28c | 1.53c | 3.33c | 3.33c | 0.0% |
| Fitted, all served | 434 | -0.11c | 1.02c | 2.97c | 7.99c | 0.0% |
| Plain, all served | 93 | -2.31c | 4.43c | 27.82c | 32.40c | 14.0% |
| Plain-only (fitted refused), plain errors | 34 | -6.79c | 9.47c | 27.82c | 32.40c | 38.2% |
| Fitted-only (plain could not serve) | 375 | -0.21c | 1.01c | 2.97c | 7.99c | 0.0% |

- Coverage: fitted 434 of 877 (49.5%) vs plain 93 (10.6%).
- Neon's admission bars (|bias| <= 1.5c, MAE <= 2.0c): the fitted method's full served set clears both; the plain method fails both on its own served set.
- Earned range, per band: totals to 1.5 fitted sd (bands <=0.5 / 0.5-1.0 / 1.0-1.5 sd: n=141/148/60, MAE 1.13c / 0.90c / 1.31c, all clear); spreads to 1.0 fitted sd (n=35/20, MAE 0.79c / 1.02c; beyond 1.0 sd unproven, sample too thin). Skew serves (n=104) grade MAE 0.64c vs Normal serves (n=330) 1.14c.
- Refusal stack (hard): fewer than 4 usable rungs (6 for skew); anchor fair at the main strike outside [0.35, 0.65] (the moved-anchor case; scoping measured median error 27.8c there); final weighted probit RMSE above 0.10 (calibration found the cliff: serves with RMSE in (0.10, 0.30] carried MAE 8.9-9.6c and every (0.20, 0.30] row missed by more than 8c; at RMSE <= 0.05, MAE 0.93c with zero misses over 8c); distance caps (1.5 sd totals / 1.0 sd spreads; at most 1.0 sd beyond the ladder's own strike span); fitted sigma outside [3, 45] points.
- Witness divergence guard (live design abstains/flags above 8c): 0 of 434 fitted serves would have tripped it; worst observed divergence 7.99c. Plain trips it on 14.0% of serves.
- Cost: mean 0.38 ms, p95 0.47 ms per derivation on 300 real ladders (plain derivation measured 0.0003 ms; the fit is ~1,000x that and still three orders inside the ~29s median venue lifetime). No precompute needed.
- Grader verified independently: a numpy reimplementation of both fits agrees with the module to under 1e-6 on all 324 served cases where the robust pass dropped nothing. Split-half stability: fitted MAE 1.09c (half A, 247 serves) / 0.94c (half B, 187 serves).
- Limits, stated in the report: Dec 31 only (one slate, 28 market groups; the Jan 1 slate had not been played when the grade ran). The journal index understates the live ladder: 316 of 443 refusals are index sparsity (278 ladder-stale, 38 too-few-rungs), so live coverage should exceed 49.5% (an expectation with a mechanism, not a measurement). The grade's witness is the strike's own later print: it proves the derivation reproduces the market's own ladder pricing, not that the price was takeable or right against settlement. Team totals (A3) untouched: no margin-total correlation exists on record.
- Remaining before live: Neon's admission call in the Jan 4-6 window; a one-slate live shadow (derive and journal without quoting; measures real ladder coverage and the 8c guard's live trip rate; also supplies the second slate); the uncertainty shade size (evidence base: p95 2.97c, max 7.99c); then wiring behind the same kill and cap machinery.

## 7. WS2: decoupled tape reader + async journal + Q3 rules (built, replay-proven, NOT deployed)

Report: OPS-226-WS2-DECOUPLED-READER-2027-01-01.md. Branch beezy-ops/ops-226-ws2-decoupled-reader, tip 161663c, base = live Step 0 tip 2d29281; 13 files, +1,531 / -112; manifest verifies; suite 725 passed / 2 skipped.

What was built:
- TapeReaderService (new tape_reader.py): a daemon thread drains the tape continuously with no byte cap (poll_read_budget_bytes=None); the decision loop reads an in-memory snapshot and never touches the tape file; the main loop's 0.25s poll() call becomes a documented no-op. main() waits (bounded, 120s cap) for first catch-up before the loop.
- Async funnel records (journal_async.py; journal.py untouched): record_funnel_claim and record_funnel_outcome (the two funnel singles on the decision path, ~120 ms of the ~391 ms) enqueue onto the same strict-FIFO single-writer queue as audit events, with a sequence-barrier flush backing read-your-writes overrides. Writes that stay synchronous, with reasons recorded: record_decision (~122 ms; raises on duplicate rfq_id, its decision_id is consumed by persist_intent on the send path), persist_intent, all quote/execution/cash/position writes, kill latches, bulk funnel writes. Net: ~270 ms of the measured ~391 ms per-evaluation journal cost leaves the decision path.
- Three clocks logged per decided RFQ (s2_tape_clocks event): acted_on_age_s (the quote actually used to price; the 600s guard still evaluates exactly this, unchanged), tape_held_age_s, reader lag (instant and p95), tape head age, silence seconds. Two new fail-closed gates, evaluated in fast_screen and at the head of on_rfq_created: S2_TAPE_SILENT (no tape bytes for >60s) and S2_READER_LAG_STALE (reader lag >30s, armed only after first catch-up).
- Q3 lastknown two-regime rule: a game-leg pair whose both side stamps are within 90s builds the leg with price_source = tape_carry_90s; if a pair exists only beyond 90s, the leg fails as the new reason S2_ABSTAIN_NO_LIVE_TWO_SIDED (mapped ahead of fv_missing; no fall-through to the ParlayAPI fallback). Deliberate delta: the carry leg now prices from the <=90s qualifying subset rather than the <=1800s blend.

Replay proof (the recorded Dec 31 tape no longer exists under rolling retention, so the replay ran against the live BestBook tape read-only, running at 1.4-2.0 MB/s, at and above the bar's 1.9 MB/s class; system under test = TapeReaderService feeding a real unarmed S2Runner with the async journal on scratch stores; RFQs pooled from the live arm's own funnel). Two runs totaling 2h04m (run 1 killed at t+5,027s of 7,200s by a VM reboot; run 2 completed 2,400s). Combined: 10,650 decisions, 0 errors, 0 conservation discrepancy (0 orphans, 0 unresolved after flush and after WAL recovery from the unclean shutdown).

| Bar (ruling) | Run 1 (84 min) | Run 2 (40 min) | Verdict |
|---|---|---|---|
| reader_lag p50 <= 2s | 0.0s (n=5,304) | 0.0s (n=2,286) | PASS |
| reader_lag p95 <= 5s | 0.0s; worst sample 3.14s | 0.0s; worst sample 0.56s | PASS |
| 0 watchdog stalls | continuous deciding for 84 min until the VM rebooted | max loop gap 0.034s | PASS |
| reader-induced 600s rejects ~31% to <1% | 0.099% (1 of 1,009; pair-completeness, not lag) | 0.0% (0 of 894) | PASS |
| journal enqueue p95 <= 10 ms | in-memory samples lost with the reboot; unit burst test p95 <10 ms; 10,608 funnel writes, 0 fallbacks | 0.0076 ms (10,692 ops, 0 fallbacks) | PASS |
| full suite green | 725 passed / 2 skipped | (same tree) | PASS |

- Honest soft spot, in the report: the decision path itself (leg building and lazy join resolution, not journal or tape) still costs p50 272 ms / p95 3.3s per full evaluation on this loaded 1.5-CPU VM (worst single evaluation 29.4s). The reader stayed caught up while the evaluator crawled; closing evaluator latency is the Rust intake's job at the same gate, not WS2's bars.
- The new reason code earned its keep in replay: 356 of run 1's 5,304 decisions are S2_ABSTAIN_NO_LIVE_TWO_SIDED (recycled pool RFQs carrying dead markets).

The 90s audit (live journal, read-only): Dec 31: 13,340 baskets carried a lastknown leg; 26,936 lastknown legs. Primary proxy (book_newest_age_sec; the recorded legs do not carry the pair's newest constituent stamp): recovered (<=90s) 6,014 legs, 22.3%; rejected (>90s) 20,922 legs, 77.7%. Baskets fully recovered 2,120 of 13,340 (15.9%). Conservative cross-check (anchor_age_sec): only 259 legs (1.0%) at <=90s; median anchor age 885.6s. Jan 1 partial day: recovered 204 of 1,492 legs (13.7%). Interpretation in the report: the rule keeps roughly one in five lastknown legs priceable and converts the rest, previously priced off anchors with median acted-on age ~886s, into explicit coverage-absence rejections.

The 04:02Z quiet audit: root cause is the VM rebooting. Evidence: exactly one tape gap over 5s in 03:58-04:14Z, 295.57s, from the row stamped 04:02:41.89Z to the row stamped 04:07:37.46Z, adjacent lines, zero bytes appended between, heavy flow on both sides; uptime -s = 2027-01-01 04:01:52; wtmp system boot 04:02:04Z; the runner's log stops ~04:02:39Z and resumes 04:09:26Z; the S2 guard logged service_guard_restored at 04:07:15Z and the witness guard live_guard_restored at 04:07:45Z. This VM rebooted three times during the WS2 lane alone (04:02Z, 05:11Z, 07:01Z), the estate's documented runtime-replacement class. The reboot's own trigger is not determinable from surviving records (only one boot exists in the journal). Guard coverage going forward: TAPE_SILENT covers restart-with-witness-down and follower-death-with-runner-alive; READER_LAG_STALE covers the partial case.

File-overlap flags (reported, not merged): s2_runner.py is touched by three lanes on three lineages (WS2, the TIMING hygiene lane, WS4) at the same seams (_build_leg_inputs_partial G.5.a; _record_abstain_with_funnel). WS2's changes are additive at each seam and do not change the 4-value return, so the WS4 signature change applies on top in either order with minor conflict resolution. The co-deploy merge owns this.

Readiness verdict in the report: ready for the one-restart co-deploy with the Rust intake, on Luc's call (Jan 2 gate, or the ruling's pre-authorization acceleration).

## 8. Prop serving restored (WS4), name-matching fix, trunk top-up

Reports: OPS-226-WS4-PROP-SERVING-2027-01-01.md; OPS-226-NAME-MATCHING-FIX-2027-01-01.md; PROP-TRUNK-TOPUP-2027-01-01.md.

WS4 Part 1 (landed live): the daily prop serving artifact was never automated. The generator (prop-model-serving/prop_forward.py) is a manual command; the Dec 29 and Dec 30 artifacts were built by hand by the Dec 29 pricing-package lane, whose own completion report recorded that no nightly build was scheduled and that a slate with no artifact prices no prop legs (fail-closed, no alarm). On Dec 31, prop legs were 60.2% of all failing FV_MISSING leg instances in the triage sample. Restoration: on Jan 1, 04:27-04:28Z the unchanged generator was run for the three missing dates (Dec 31: 9 games, 259 rostered players; Jan 1: 6 games, 175; Jan 2: 10 games, 286; all injuries_status ok), into the live serving directory. The runner's PropServingStore stats the file on every lookup and caches by (date, mtime), so the running runner picked the artifacts up with no restart; a direct probe with the production class returned Jan 1 rows. Replay bar (ruling: at least 50% of Dec 31 exact-strike prop legs priceable): served families (rebounds/assists/threes) 76.6% (5,505 of 7,183); across all prop legs 38.4%, because 49.9% of prop legs sit in families the artifact never served by design (points alone 35.5%). Luc approved a nightly build on Jan 1 (approval card tap); the cron job prop-serving-nightly-build now exists (daily, ~07:50 CT; first run Jan 1, 07:49:58 CST).

WS4 Part 2 (built, tested, NOT deployed): every FV_MISSING rejection now journals the failing legs and the failing check, on both the Python runner path and the Rust core runtime path (the lane's diff review caught a second recording path agy's first pass left uncovered; without the follow-up commit, attribution would have failed in exactly the co-deploy configuration). Parity on a replayed Dec 31 sample: 82 of 82 decisions identical to unmodified code; attribution 77 of 77 FV_MISSING decisions carrying the failure-map record (100%, 0 unattributed). Deploys with the co-deploy restart.

Name-matching fix (built, proven, NOT deployed): the mismatch lived in one function. prop_pricing.surname_of is the surname identity used by every serving match; the generator's normalizer, the tape's name-code builder, and Kalshi ticker subjects all ASCII-fold (NFKD), but surname_of never applied the fold its own docstring's cited token defines. So an artifact row written with diacritics could never equal the ASCII ticker subject, and vice versa. Folding only the artifact would have regressed the tape-name path (the live stream provably carries diacritic name forms), so the fold lives in the shared identity function: a runner code change, commit 9400ee7 on beezy-ops/ops-226-name-matching, one production file, suite 731 passed / 2 skipped. Replay (WS4 method and population, before-run reproduced WS4's numbers exactly): served-family priceability 76.6% to 87.5% (5,505 to 6,286 of 7,183 legs); 783 legs newly resolved, 0 regressed; the 341 surname-ambiguity refusals are the identical count as pre-fix, every one still refusing (a normalized match resolving to more than one distinct player refuses, never guesses). False-match audit on the full census of 783 newly resolved legs, three independent identity checks each (ticker name-code equality; team and game agreement; bank person_id cross-check): 783 of 783 pass all three; zero wrong-player matches. No artifact regeneration needed: the fold applies at lookup time, so existing artifacts resolve correctly the moment the fixed code runs. It rides the co-deploy.

Trunk top-up (landed): the prop models' form inputs (ENGINE-01 trunk) verified stopped at 2026-12-01 in all four trunk tables (every serving artifact carried states_asof = 2026-12-01). Extended through Dec 30, 2026 via the established OPS-40 pipeline: +186 games, +4,063 player-game rows (player_game_repaired 119,217 to 123,280; team_game 11,130 to 11,502; priors_v2_final 937 to 946 players). Integrity: finals cross-checked against ESPN 497/497 and games.parquet 286/286 with zero mismatches; cross-source agreement points 99.95%, rebounds 98.75%, assists 99.58%, minutes within one minute 100%; the frozen trunk validator passes all 21 checks; every pre-existing row in the derived tables reproduces with maximum difference 0.0 and the refit parameters return digit-for-digit. Continuity Dec 1-30 matches the ESPN scoreboard count game for game (Dec 9 and Dec 24 genuinely dark). Served numbers moved materially for 67% of returning players on the Jan 1 artifact and 196 of 279 (70%) on Jan 2, and the movers check out against December reality (minutes and role changes; one mechanism example: the old artifact rostered only 11 Hawks because four teammates' last banked games fell outside the generator's 45-day lookback under the Dec 1 trunk, so the 240-minute allocator had spread their minutes over the 11; with December banked, 15 Hawks roster and the starters' served minutes drop 8-10 back toward actual). Remaining gap: Dec 31's 9 games exist in no upstream copy yet (the WalrusQuant nightly rebuild had not published them); artifacts carry states_asof 2026-12-30, a two-day lag instead of a month. Two operational notes: the nightly cron reads the trunk live through the unchanged generator, so the top-up flows in with no instruction change; the cron's plausible player-count check range (175-286, from pre-top-up artifacts) is now too narrow (the topped-up Jan 2 artifact carries 323 players) and would draw a false failure alert until widened.

## 9. Rust shadow re-run: the 2h bar NOT met (estate reboots), partial proof banked

Report: OPS-226-RUST-SHADOW-RERUN-2027-01-01.md. Recipe: OPS-226-RUST-LIVE-WIRING-2026-12-31.md. Binary SHA-256 c6ffb7e3...cbfcf2, verified identical to the build of record; rustc 1.100.0. Shadow only: the state-dir intake_mode file was never written (verified absent at close, so the guard still defaults to Python); shadow_sent_count 0 in every attempt; the Rust path has still never transmitted.

The formal bar was not met: no attempt reached a continuous 2 hours, because the VM was replaced four times in one night (reboots ~04:02Z, 05:12Z, 07:01Z, 08:21Z; inter-reboot gaps ~70, ~109, ~80 minutes, all shorter than the window). Five attempts ran; total connected shadow time ~3h50m across attempts, never stitched into a claimed window. Longest continuous window: attempt 4, ~1h43m, killed by a reboot 17 minutes short.

| # | Connected window | Decisions | Funnel rows | How it ended |
|---|---|---|---|---|
| 1 | never connected | 0 | 0 | Core stuck in tape catch-up 21 min under box contention (1.03 GB tape crawl); guard tripped on arm-side status staleness; VM reboot ~04:02Z |
| 2 | ~04:16-04:42Z | 0 | 9,577 | Coordinator stop after two guard trips on arm-side artifacts; connect burst 100% drops (post-reboot stale book) |
| 3 | ~04:43-05:12Z | 0 | 1,130 | VM reboot |
| 4 | ~05:18-07:01Z | 381 | 112,361 | VM reboot at ~1h43m; forced reconnect at 06:18:31Z PASSED |
| 5 | ~07:07-08:21Z | 976 | 140,167 | VM reboot at ~1h14m; forced reconnect at 08:07:06Z PASSED |

Proven on live flow:
- Reconnect survival, twice: forced reconnects in attempts 4 and 5 both passed with the core process intact (reconnect_count 1; +21,883 funnel rows and +161 decisions within about a minute after the attempt-4 reconnect).
- Burst absorption: peak arrival minute 41,807 funnel rows (attempt 4) and 40,739 (attempt 5), about 9.3x the Step 2b Python peak of ~4,450 claims/min; busiest sustained 10-minute window 11,744 rows/min (attempt 5), about 2.6x the peak rate. No crash, no journal corruption (shadow reader OK, 0 warnings, 0 errors in both measured attempts), funnel conservation exact (received = decided + dropped in both attempts).
- End-to-end latency: attempt 5 decided-path p50 685 ms / p95 1,132 ms, inside the 1,250 ms bar. Attempt 4: p50 902 ms / p95 2,100 ms, FAIL, under the night's worst contention (load average 5-10, the live arm restart-looping, tape crawl).

Honest limits, in the report:
- About 96% of the burst rows were stale book-dump rows screened at intake (attempt 5: 134,015 of 140,167 = 95.6% STALE_AT_INTAKE). Fresh dispatched flow peaked at roughly 15 decisions/min. A sustained fresh-claim rate of 4,450/min never occurred, so fresh-flow throughput at the Step 2b peak remains unproven; what is proven is burst absorption an order of magnitude above it in raw rows, with the intake screen never the constraint.
- Stage verdicts as stamped: Stage 3 (UDS IPC + handoff) FAIL in both measured attempts (p95 705 ms attempt 4, 413 ms attempt 5, against a 25 ms budget) with the standing caveat that the stamp (t_eval_start - t_recv) charges main-process assembly to the IPC line; the hop itself was sub-ms in the Dec 30 stress record (whose own as-stamped Stage 3 figure was 102 ms). Stages 1 and 2: NO_DATA (live mode writes no intake_metrics.json; a tooling gap). Stage 4 (pool evaluation): NO_DATA on live flow, because 0 of 1,357 decided frames reached pool evaluation in either attempt (every frame exited at assembly); live evidence remains the offline stress run (151 ms p95, PASS, 98 frames). Stage 5 (broker+send) and the confirm fast lane: unmeasurable in shadow by construction. Stage 6: NO_DATA (no pool rows to stamp).
- Parity: Kalshi partitions the RFQ stream per connection, so shadow and arm receive mostly disjoint RFQs (the same property recorded for cutover). Attempt 4 overlap: 0 of 381. Attempt 5 overlap: 6 of 976; action agreement 6 of 6 (all ABSTAIN both sides); full action+reason agreement 2 of 6; the 4 divergences are timing artifacts (3: shadow LEG_BUILD_FAILED vs arm STALE_INPUT evaluating 4-19s later; 1: BOOK_COUNT vs QUANTITY_OUT_OF_RANGE). No QUOTE action was produced by either side in either window, so quote-path parity has no live sample at all. Parity of record remains the offline Phase A parity_replay proof on recorded cohorts.
- ESPN snapshot difference (flagged at wiring): core_runtime decides on the injected ESPN snapshot (default empty), not the live ESPN poller. No game-state-gated cases occurred in the overnight sample (no TIMING or game-state reason in any shadow decision; none of the 6 divergences attributable to game state). Observed impact nil; the difference is unquantified by this run, not cleared. A daytime slate with live games is the window that would exercise it.
- Attempt 1 exposed a startup cost staging did not face at this tape size: the core's tape catch-up did not complete in 21 minutes on the contended 1.5-CPU box.
- The recipe's shadow guard tripped three times, every trip traced to the live arm's own post-reboot behavior (status payloads with no state key on reconnect, status write gaps of 187-370s, single venue 429s inside the arm's own reconnect bursts), not to shadow-caused harm; after the third trip the lane substituted its own ~10-minute monitoring and states that deviation plainly. The live arm restart-looped on every boot (systemd NRestarts reached 10 on the 05:12Z boot) while returning to RUNNING and deciding (664,470 decisions by close, quotes_sent 0, no integrity kill). The lane does not attribute the arm's fragility to the shadow, and does not fully exonerate the shadow core's tape poller as a minor CPU tenant on a saturated box.

Gate consequence, in the report's own words: the re-run does not clear the way for the cutover on the ruling's trigger, which fires "as soon as the >=2h shadow re-run clears parity and latency bars." A further re-run needs a machine that stays up for 2 hours; on the night's reboot cadence (70-109 minutes), no scheduling choice could have produced the window.

## 10. PM arb tape scan

Report: PM-ARB-TAPE-SCAN-2026-12-31.md. Luc's question: "Do PM arbs exist on our tape? Widely speaking." Corpus: the frozen Dec 29, 2026 peak-hour sample (stream segments 9189-9243, 0.99h, 27 books, Dec 29 evening US slate), full book state reconstructed message by message; 24,561,783 market evaluations; 62,732 distinct markets ever two-sided in state. Tiers: raw (both legs simultaneously current in reconstructed state); simultaneity-screened (the two legs' book-side "since" stamps within 10s, and a 2s variant, at peak edge); net of cost (tape-recorded per-quote fees added; sportsbook quotes carry fee = null, charged 0, vig inside the price); single-book (one book's own YES+NO below 1.00). Sane band: both legs 3-97c.

| Tier | Episodes | Distinct markets | Share of 62,732 | Median peak edge | p90 |
|---|---|---|---|---|---|
| 1. Raw | 541,857 | 13,514 | 21.5% | 2.30c | 8.12c |
| 2. Screened, stamps within 10s | 279,301 | 10,484 | 16.7% | 2.27c | 7.45c |
| 2b. Screened, stamps within 2s | 115,895 | n/c | n/c | 2.27c | 7.47c |
| 3. Net of tape fees (10s screen) | 224,213 | 10,081 | 16.1% | 2.39c | 7.94c |
| 3b. Net of tape fees (2s screen) | 92,627 | n/c | n/c | 2.38c | 7.94c |

- About 14.3% of all market-moments evaluated sat in a raw arb state.
- Net-tier depth (10s screen, closed episodes): 174,057 episodes at >=1c net; 127,909 at >=2c; 51,396 at >=5c; 12,838 at >=10c. Nearly all sane-band (222,749 of 224,213). 55,583 net episodes carry a Kalshi or Polymarket leg; the firm core (sane band, exchange leg, >=2c net) is about 24,500 episodes in the hour.
- By market type (net episodes): alternate lines, team totals, period markets and other derivatives 99,802; game lines 89,074; player props 35,337. By distinct market, "other" dominates (5,570 of 10,081). The arb mass lives on alternate and derivative lines, not main lines.
- Top raw book pairs are retail book vs Kalshi (FanDuel-Kalshi 20,671 episodes; Fanatics-Kalshi 13,620; Hard Rock-Kalshi 9,676; DraftKings-Kalshi 9,392): a retail book's standing quote sitting through a Kalshi standing quote.
- Single-book crosses: raw 3,841 episodes on 1,930 markets, but on the two firm venues effectively zero: Kalshi 8 simultaneity-screened episodes all hour, Polymarket 4 net. The thousands of retail single-book crosses (FanDuel 878, Fanatics 474, Onyx 464 screened) read as feed-assembly artifacts inside one book's own alt-line feed, not offers; a book does not cross itself.
- ProphetX is not the story: 1.55% of raw episodes, median peak edge 2.2c vs 2.3c for all other pairs, survival under screening lower than average. The Dec 5 phantom-fair defect does not replicate under state reconstruction (it lived in card assembly pairing quotes that never coexisted; here only simultaneously current quotes are ever paired).
- Hand-verified episode: NHL DAL-OTT total 5.5, MGM over vs Kalshi under, recorded net peak 4.39c, episode 01:59:35-02:05:23Z; Kalshi NO stood at 0.12 (fee 0.0074) with size $369-$8,757 across the window, price set at 01:41:32Z and never repriced; MGM's over repriced six times across the same minutes; pair sums 0.987 down to 0.961 gross. A real overlap of two standing quotes lasting minutes with real size on the exchange leg. The same episode exposes the screen's limit: at its best moments the pair's stamp gap was far over 10s despite both quotes being live and standing the whole time, so strict stamp-proximity undercounts exactly the standing-exchange-quote cases that are most executable.
- The takeability wall, stated in the report: the tape cannot prove the sportsbook leg's standing quote was still an offer that book would honor; books move main lines and pull alt strikes without the tape necessarily carrying a removal, and the Dec 17 audit found the cheapest leg in a panel is systematically its stalest quote. Treat every sportsbook leg as "priced as recorded," not "fillable as recorded." Exchange legs are different: a standing Kalshi/Polymarket quote with recorded size is a firm order while it stands. Net-of-cost also excludes slippage, sportsbook limits and account standing, and any cost of moving money between venues. One peak hour on a rich live slate is the friendliest possible window; the rates are an upper-bound read on "widely."

## 11. Code snippets (from the live Step 0 tree, ~/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation, deploy tip 2d29281)

### Snippet 1: the ceil2 sizing bound and the reserve true-up (s2_risk.py)

venue_derived_count (line 208) and bound_contracts (line 237), as amended by commit 143bfc0 under RUL-20261231-s2-readback-restart:

```python
def venue_derived_count(
    target_cost: float,
    no_price: float,
    fee_rate: float | None = None,
    *,
    excludes_fees: bool = False,
) -> float:
    """Fee-schedule-free fractional upper bound `ceil2(T / (1 - no_price))`.

    Computed in exact Decimal arithmetic with `ROUND_CEILING` to `0.01`
    contracts, unified across fee-inclusive and fee-exclusive target-cost RFQs
    per ruling `RUL-20261231-s2-readback-restart` Q2.

    Both `fee_rate` and `excludes_fees` are retained in the signature for
    call-site compatibility and are intentionally unused for the count because
    the requester's fee schedule is unobservable pre-send and the bound must
    cover the supremum at `f_req = 0`.
    """
    del fee_rate, excludes_fees
    t_val = _validate_positive_finite("target_cost", target_cost)
    p_val = _validate_price(no_price)
    t_dec = Decimal(str(t_val))
    counter_dec = Decimal("1") - Decimal(str(p_val))
    with localcontext() as ctx:
        ctx.rounding = ROUND_CEILING
        ratio = t_dec / counter_dec
    return float(ratio.quantize(Decimal("0.01"), rounding=ROUND_CEILING))


def bound_contracts(
    target_cost: float,
    no_price: float,
    fee_rate: float | None = None,
    *,
    excludes_fees: bool = False,
) -> float:
    """Planning contract upper bound for a target-cost quote: `ceil2(T / (1 - p))`."""
    return venue_derived_count(target_cost, no_price, fee_rate=fee_rate, excludes_fees=excludes_fees)
```

The pre-fix estimator this replaced computed, in s2_risk.venue_derived_count's fee-inclusive branch: trunc2(T / (p + r*p*(1-p))) with p = our NO price and r = 0.035 (our maker coefficient), giving 1.43 on the live cell. The venue's documented derivation (Dec 26 probe) is on the counter price at the requester's coefficient: trunc2(1 / (0.31 + 0.07 x 0.31 x 0.69)) = 3.07.

record_readback (s2_risk.py line 742), the post-read-back reserve true-up added by the same commit:

```python
    def record_readback(self, quote_id: str, readback_hundredths: int, now: float | None = None) -> None:
        """Persist venue read-back count and true up the local reserve (two-stage contract).

        Mandatory two-stage reserve contract per ruling
        `RUL-20261231-s2-readback-restart` Q2:
          1. Pre-send: gate against the per-quote cap and reserve locally on
             `bound_contracts = ceil2(T / (1 - p))`.
          2. Post-read-back: on a passing read-back, record `readback_count` as
             exact integer hundredths (e.g. 3.07 -> 307) and true up the row's
             `reserved_fee` and `reserved_wc` to `rb_contracts =
             hundredths_to_contracts(readback_hundredths)` in the same
             `BEGIN IMMEDIATE` transaction so the canary's exact-cent reserve
             match compares the trued-up reserve against Kalshi's actual held
             collateral. If the quote row does not exist, 0 rows are affected.
        """
        ...
        rb_contracts = hundredths_to_contracts(readback_hundredths)
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                row = self._conn.execute(
                    "SELECT price FROM risk_quotes WHERE quote_id = ?",
                    (str(quote_id),),
                ).fetchone()
                if row is not None:
                    price = float(row["price"])
                    res_fee = fee_bound(rb_contracts, price, cfg=self.cfg)
                    res_wc = worst_case(rb_contracts, price, cfg=self.cfg)
                    self._conn.execute(
                        "UPDATE risk_quotes "
                        "SET readback_count = ?, reserved_fee = ?, reserved_wc = ?, updated_ts = ? "
                        "WHERE quote_id = ?",
                        (int(readback_hundredths), float(res_fee), float(res_wc), cur_now, str(quote_id)),
                    )
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise
```

### Snippet 2: the fv_missing assignment site (s2_runner.py, _build_leg_inputs_partial, line 1508)

The terminal branch, reached when tape.leg_constituents(ticker) returns None (fewer than MIN_CONTRIBUTING_BOOKS = 2 contributing books), no midpoint construction produced a price, prop pricing did not build the leg, and neither fallback built it. The leg is not appended to built legs; the basket maps to S2_ABSTAIN_FV_MISSING at s2_runner.py line 489 (`if any(v == "fv_missing" for v in leg_failures.values())`):

```python
            if cons is None:
                if ticker in shadow_candidates:
                    sc = shadow_candidates[ticker]
                    self._log(
                        "info",
                        "midpoint_shadow_candidate",
                        ticker=ticker,
                        shadow_p_cons_yes=float(sc["p_cons_yes"]),
                        bracket_low_books=list(sc["bracket_low_books"]),
                        bracket_high_books=list(sc["bracket_high_books"]),
                    )
                    leg_failures[ticker] = "book_count"
                elif c_result is not None and not (
                    str(c_result["price_source"]) == "midpoint_single_book_shadow"
                ):
                    leg_failures[ticker] = "other"
                else:
                    leg_failures[ticker] = "fv_missing"
                all_complete = False
                continue
```

Context from the triage: legs that have constituents but fail freshness or book-count checks take a different branch (appended as partial legs with failure "other" or "book_count"; the basket reason is LEG_BUILD_FAILED or BOOK_COUNT, never FV_MISSING). The per-leg failure map (leg_failures) is computed on every build; until WS4 Part 2 (Section 8) it was never journaled.

### Snippet 3: the 4 MB-capped tape poll (consensus_tape.py)

The constant (line 130) and the enforcement inside the read loop:

```python
# calls (capacity ~16 MB/s at the 0.25 s cadence, well above the firehose)
# while the loop keeps iterating between calls. Rotation backlog (a fresh
# segment noticed late) drains the same way; if the next rotation arrives
# first, the identity change abandons the stale remainder, which is the
# correct failure mode (fresh data wins).
POLL_READ_BUDGET_BYTES = 4 * 1024 * 1024
```

```python
                    pos = fh.tell()
                    if self._ingest_line(line):
                        ingested += 1
                    if max_bytes is not None and pos - start_offset >= max_bytes:
                        # Per-call budget exhausted (poll path only): stop at
                        # this complete-line boundary; the next poll resumes
                        # from self._offset. See POLL_READ_BUDGET_BYTES.
                        break
                self._offset = pos
            return ingested
```

And poll()'s own docstring records the trade: "Per-call bound (2026-12-31, stall root fix): the read is capped at poll_read_budget_bytes per call... The from-0 rotation read above is unchanged semantically; it now drains across as many poll() calls as it needs instead of holding the main loop inside one call until EOF." WS2 (Section 7) removes this from the decision loop entirely: the reader thread runs with poll_read_budget_bytes=None and the evaluator reads a snapshot.

### Snippet 4: the synchronous journal write on the decision path (journal.py)

The journal's stated contract (module docstring): "SQLite, one file, WAL mode. Every mutating method commits before returning, so a persisted intent survives a crash between journaling and sending." Every mutating method follows this shape; event() (line 159) and record_decision() (line 202):

```python
    def event(self, kind: str, ref: str | None, payload: dict, ts: float | None = None) -> None:
        ts = time.time() if ts is None else ts
        with self._lock:
            self._c.execute("INSERT INTO events (ts, kind, ref, payload_json) VALUES (?,?,?,?)",
                            (ts, kind, ref, json.dumps(payload, default=str)))
            self._c.commit()
```

```python
    def record_decision(self, d, legs: list, ts: float) -> str:
        """Persist a candidate decision (quote or abstain). Raises on a duplicate
        rfq_id: one response per unique RFQ is a hard rule, not a preference."""
        decision_id = f"dec:{d.rfq_id}"
        ...
        with self._lock:
            self._c.execute(
                "INSERT INTO decisions (decision_id, rfq_id, ts, action, reason, arm, band, fair_no,"
                " quote_price, tick_delta, component_id, event_date, resolved_quantity, games_json,"
                " players_json, legs_json)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (...))
            self._bump_decisions_total_locked()
            self._c.commit()
        self.event("decision", d.rfq_id, {"action": d.action, "reason": d.reason, "arm": d.arm,
                                          "band": d.band, "price": d.quote_price}, ts)
        return decision_id
```

Measured cost of this pattern on the production filesystem (Step 2b bench): a synchronous Journal.event costs 57.3 ms/call; per evaluation the synchronous commits total ~391 ms (Journal.event 3 calls ~150 ms, record_decision ~122 ms, record_funnel_claim ~64 ms, record_funnel_outcome ~56 ms) while the pricing math itself is noise. WS2's async path (Section 7) moves the funnel singles and the audit events to a single-writer queue (enqueue 0.007 ms/call; replay enqueue p95 0.0076 ms) and deliberately keeps record_decision synchronous.

## 12. Questions for Astra (decide each)

You are the second design boss. Neon (Gemini) ruled four times on Dec 31, 2026; those rulings are appended verbatim in the Appendix as the position under review, not as settled truth. Where you disagree with Neon, state the disagreement as a disagreement, with the evidence you are standing on. Do not average the two positions.

Q1. Direction: on the evidence in this packet, is the program moving in the right direction toward the Jan 20 bar (at least $250/mo run-rate on at least 100 fills, LB95 > 0) and the Feb 14 hurdle (at least $500/month combined net, sustained 2 consecutive months)? Answer with the numbers, not adjectives: what does the current trajectory actually produce by Jan 17 and by Feb 14?

Q2. The critical path: Neon ruled (improvement plan, Appendix D) that the single critical path is the Rust s2-intake cutover (305fe6d) co-deployed in one restart with the WS2 decoupled reader and async journal; that the Jan 2, 06:00Z gate converts into the unified Cutover + Branch B decision point; dated checkpoints at Jan 2 / Jan 3 / Jan 7 / Jan 14; and a slip fallback (if the cutover slips past Jan 3, the Jan 20 bar stops being credibly reachable under the frozen terms; re-scope Jan 20 to a bounded unit-economics and execution read, and put the Feb 14 fork to Luc on Jan 4: extend/amend S2 only if early fills show positive unit economics, or hold the Jan 17 stop and grade honestly). Is that critical path the right one? What is wrong, missing, or mis-sequenced in it?

Q3. The shadow evidence problem: the Rust re-run did not meet its 2h bar because the VM was replaced four times in one night, Stage 3 fails as stamped in both measured attempts (with its stamp-boundary caveat), Stages 1/2/4 have no live measurements, and per-quote parity rests on a 6-case overlap because Kalshi partitions the RFQ stream per connection. The WS2 reader, by contrast, cleared every one of its replay bars on the live tape. Should the co-deploy still wait on a clean 2h Rust shadow, should the WS2 reader deploy first on its own evidence (it is Python; it does not need the Rust cutover to ship), should the cutover proceed on the partial shadow evidence banked, or something else? Name the settling measurement for whichever you choose, and what evidence would change your answer.

Q4. The FV-first frontier: bucket A1 is already wired and was blocked only by an ungenerated file (now fixed operationally). The ladder-fitted extrapolation (Bucket A2) cleared Neon's accuracy bars in shadow on one slate. Bucket B (65.1% of failing legs) is models that failed their own preregistered tests, with MOD-48 missing by 0.03pp and the game engine (B1, 5,739 baskets) never fitted in its refined form. Given 17 days to the stop and the fills bar, where does FV-first expansion rank against plumbing and the canary? Which bucket, if any, earns build hours before Jan 17, and what is its settling measurement?

Q5. The arb scan: apparent cross-venue arbs are widespread on the tape (16.1% of two-sided markets net of tape fees at a 2.39c median), the firm core is about 24,500 episodes in one peak hour, and the wall is that the tape cannot prove the sportsbook leg was fillable. Is there a build object here that belongs in this program before Jan 17, or is this a research artifact to bank? If there is one, name it and its settling measurement, including how the sportsbook-leg honor-ability question gets settled rather than assumed.

Q6. New build objects: name any build object this evidence calls for that neither Neon's plan nor the lanes above already contain, each with (a) what it is, (b) the evidence in this packet that calls for it, and (c) its settling measurement (the observation that proves or kills it). If the honest answer is that the plan's objects suffice and the gap is execution and calendar, say that plainly instead.

Q7. Missing evidence: what is absent from this packet that you would need to judge direction with confidence? Name the specific measurement, not a category.

## Appendix: the Neon rulings of Dec 31, 2026, verbatim (the position under review)

### Appendix A: RUL-20261231-s2-readback-restart.md

# Neon ruling: S2 (OPS-226) read-back breach, restart, canary and Jan 2 sequence
# Consult run Dec 31, 2026, 7:20-7:26 PM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: model menu showed Neon checked (highest tier offered); Thinking level High checked; composer read "Neon High".
# Conversation: https://gemini.google.com/app/e5c0e63f7b1ac7fb
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-s2-readback-restart-decision.md
# Commissioned by Luc's instruction: "Have neon decide."
# SAVED VERBATIM BELOW.

NEON RULING — S2 (OPS-226) READ-BACK BREACH, RESTART, CANARY & JAN 2 SEQUENCE (2026-12-31)

Verdict: RESTART TONIGHT through the guard at the $5 canary cap after a brief (~30–45 minute) pre-restart patch and venue reconciliation—do not deploy 303d3c3 verbatim and do not hold the arm killed waiting on intake-freshness work. Replace 303d3c3's dual-fee-schedule bound with the fee-schedule-free upper bound ceil2(T / (1 - p)) (exact Decimal, rounded up to 0.01 contracts) paired with post-read-back reserve true-up to venue_contracts. Tonight's send does not clear the $5 canary; close the cancel_pending $0.9975 hold only after a single broker-attributed venue confirmation. Once armed, attack the 72.51% steady-state shed and 86.86% screen-passing eviction failures in parallel on Jan 1 ahead of the unchanged Jan 2, 06:00Z Active-Slate Plumbing & Canary Gate.

Q1. Restart Decision

Ruling: Amend the bound (Q2), verify post-read-back reserve true-up, reconcile the $0.9975 hold against the venue (Q3), clear clear_integrity_halt + Journal.reset_kill(), and restart through the guard TONIGHT at the $5 canary bound.

Why restart tonight rather than holding killed until intake plumbing is fixed: Separate live-money safety defects from throughput defects.

The read-back breach was a live-money safety defect (understating contract count by 2.15× tonight and up to 9×–10× at NO = 0.90). Once the planning bound is moved to ceil2(T / (1 - p)) with _verify_readback_or_delete still armed, every transmitted quote is strictly capped at $5 worst case (and $25 post-canary).

The 72.51% shed and 86.86% eviction failures destroy capture rate, not capital safety. Tonight's single priced quote arrived fresh enough to return 201 Created (not 409 rfq_closed).

Calendar cost of staying killed: Only 17 quoting days remain before 2027-01-17T23:59Z, Month 1 closes tonight at $0 automated revenue, and tomorrow's Jan 1 holiday slate (NBA + CFP bowls) is high-volume retail parlay flow. Holding killed burns the Jan 1 canary window and guarantees the Jan 2 06:00Z gate reads on a dead arm.

Named pre-restart conditions (all required before clearing latches):

1. Swap 303d3c3's dual-schedule estimator to ceil2(T / (1 - p)) (Q2) and confirm 100% pass across the Dec 26 probe cells and the full test suite.

2. Confirm (or wire) post-read-back reserve true-up to venue_contracts (see Q2/Audit below) so a passing target-cost send can actually satisfy the exact-cent reserve match.

3. Complete the read-only venue confirmation of the $0.9975 residue and write the append-only close record (Q3).

Q2. Governing Bound Form

Ruling: NEITHER as written. Govern with the single fee-schedule-free fractional upper bound:

N_bound = ceil2(T / (1 - p)) = ⌈100 ⋅ T / (1 - p)⌉ / 100

computed in exact Decimal arithmetic (ROUND_CEILING to 0.01 contracts), unified across both fee-inclusive and fee-exclusive target-cost RFQs.

Why Both Candidates in the Pack Fail the Engineering Test

| Form | Tonight's Cell (T=$1, p=0.69, actual 3.07) | Worst-Case Cost (p=0.69) | Verdict & Reason |
|---|---|---|---|
| As-built 303d3c3 (max(0.07 pct, $0.01 flat)) | 3.12 | $2.1762 | REJECT. Still hard-codes an unobservable requester fee floor. Any requester on a discounted taker tier (e.g., 0.035 derives 3.14), sub-penny flat tier, or 0% fee promo (3.22) exceeds 3.12 and triggers a spurious DELETE + integrity halt—all to save just 2.5%–6.6% of cap headroom across S2's 0.603–0.97 band. Directly repeats the failure mode the Dec 26 probe warned against. |
| Original integer ceil(T / (1 - p)) | 4.00 | $2.7899 | REJECT as primary (keep as fallback only). Mathematically unbreachable, but adds up to +0.99 contracts (+$0.60–$0.96) of dead padding per quote—wasting 14%–19% of the $5 canary cap (+30.3% on tonight's cell) when Kalshi's live derivation is proven fractional (trunc2 to 0.01). |
| Ruled: ceil2(T / (1 - p)) | 3.23 | $2.2529 | ADOPT. Provably unbreachable for every non-negative requester fee schedule (f_req ≥ 0, percentage, flat, discounted, zero, or fee-exclusive) plus 0.01-contract rounding, at only +$0.077 above 303d3c3 on tonight's cell. |

Mathematical proof: For any non-negative requester fee f_req ≥ 0 and target-cost budget T, a venue enforcing N ⋅ ((1 - p) + f_req) ≤ T satisfies

N_venue ≤ T / ((1 - p) + f_req) ≤ T / (1 - p) ≤ ceil2(T / (1 - p)).

Pre-deploy probe check (2 minutes): Verify venue_derived <= ceil2(T / (1 - p)) held on 100% of recorded Dec 26 probe cells. Only if any probe cell ever exceeded T / (1 - p) (indicating a venue rounding rule that charges requesters above T) fall back to integer ceil(T / (1 - p)).

Mandatory two-stage reserve contract (critical catch): Because the requester's fee schedule is unobservable pre-send, no pre-send upper bound can equal venue_contracts to the exact cent across all requesters (even 303d3c3's 3.12 misses tonight's 3.07 by 3.5¢, and ceil2's 3.23 sits 11.2¢ above 3.07). Therefore:

1. Pre-send: Gate against the per-quote cap and reserve locally on bound_contracts = ceil2(T / (1 - p)).

2. Post-read-back: Verify venue_contracts <= bound_contracts (if violated -> DELETE + integrity halt, unchanged). On pass, true up the local ledger reservation down to venue_contracts and run the canary's exact-cent reserve match against the trued-up venue_contracts reserve vs. Kalshi's actual reserved balance delta. Verify this true-up exists (and unit-test it on tonight's 3.07 <= 3.23 cell) before deploying; otherwise the canary can pass read-back and still stall permanently on an 11¢ planning-buffer diff.

Q3. Canary Clearance and cancel_pending Residue

1. Canary Status: STAYS AT $5 (NOT CLEARED)

Tonight's send does not restore the $25 bound. The $5 canary remains locked until at least 1 send on the fixed build rests venue-confirmed (sent/acked) with a verified exact-cent reserve match (post-read-back trued-up local reserve matching Kalshi's actual held collateral to $0.00).

Tonight's send failed the frozen terms on every substantive prong: it breached its planning bound by 2.15× (3.07 vs 1.43; $1.1438 reserve error), was deleted by our own safety guard 1 second after creation, never rested confirmed, was scored 0 confirmed sends by the scorer, and executed on the unfixed estimator. Waiving the canary on an integrity-halted send would unlock $25 exposure on untested code.

2. Closing the cancel_pending Residue ($0.9975 Local Hold): CONFIRM AT VENUE FIRST, THEN CLOSE BY APPEND-ONLY RECORD

Do not clear the local $0.9975 hold purely on historical DELETE 200 + 404 logs when a 2-second read-only venue check gives formal proof.

1. Run one broker-attributed read-only reconciliation pass checking: (a) open/resting quotes list (GET /quotes, confirming this quote_id is absent), (b) GET /quotes/{id} (confirming 404 or terminal deleted/cancelled), (c) fills/executions for this quote_id (0), and (d) GET /portfolio/balance + GET /portfolio/positions (confirming unencumbered balance matches expected all-time $2.20 realized state to the exact cent with $0.00 locked).

2. If all four checks pass: Append an explicit operator-reconciled terminal event (reconciled_cancelled_absent_on_venue, logging the timestamped venue check output) that closes cancel_pending and releases the $0.9975 hold. Never mutate or delete prior journal rows—conservation of mass must remain 0 discrepancies for the Jan 2 / Jan 3 / Jan 20 readers. Then run clear_integrity_halt + Journal.reset_kill().

3. If any check fails (resting quote, fill, or unexplained balance hold): Hold killed and resolve before arming.

Q4. Ordered Sequence After Restart (Before Jan 2 Gate and Jan 20 Read)

Ruling: Do NOT gate tonight's restart on intake-freshness work. Restart tonight on the corrected bound so the $5 canary can clear on live flow, and execute the following four-step attack strictly in order inside the fixes-only freeze.

Hidden Traps Flagged in Tonight's Settling Measurement

Before touching intake code, note three diagnostic signals in S2-FUNNEL-FIX-2026-12-31.md:

The 31,737 steady-state shed_stale vs. 32,534 (15–45s band) signature: Fresh Kalshi WS frames do not naturally arrive 15–45 seconds old. Having 72.51% of steady-state unique arrivals land specifically in 15–45s screams either (a) ~15–20s host-vs-Kalshi clock skew / missing server-header offset calibration, or (b) Python event-loop / TCP socket-buffer starvation leaving frames unread for 15–30s.

Suspicious T_fresh 0.0 fair-value count on 15–45s: If those 32,534 rows were shed at intake before fair-value evaluation, the scorer reporting 0 passing fair value is an artifact of shedding—not proof that the 15–45s band has zero priceable flow. Hold T_fresh = 15s unchanged now, but do not cite 0.0 as evidence until clock offset and socket lag are ruled out.

The 86.86% evicted_deleted hemorrhage (3,317 of 3,819): Only 502 screen-passing RFQs reached decision, yet 86 of those 502 (17.1%) reached candidate pricing. Starving 3,317 screen-passing RFQs in the queue likely burned ~500+ candidates on a single slate. Fixing this is mandatory to have any shot at the Jan 20 >= 100 fills bar (~6+ fills/day over the 16–17 days left), especially since the corrected bound caps $25 quotes at roughly $11 target cost at p = 0.69 (~$6.20 at p = 0.80, ~$2.75 at p = 0.90).

Ordered Steps and Measurable Bars

| Step | Window | Action | Measurable Pass Bar |
|---|---|---|---|
| Step 0: Safe Restart | Tonight (Dec 31, ~30–45 min) | Amend 303d3c3 to Decimal ceil2(T / (1 - p)), verify Dec 26 probe cells + post-read-back reserve true-up, run venue residue reconciliation (Q3), append terminal close for $0.9975, clear latches, restart under guard at $5 canary. | Full test suite green (0 fails, including ceil2, 0%-fee requester, over-cap halt, and post-read-back true-up tests); 0 venue open quotes / $0.00 balance discrepancy; arm live with 0 conservation errors. |
| Step 1: Read-Only Plumbing & Scorer Audit | Tonight / Early Jan 1 AM (while live arm runs) | Decompose the Dec 31 logs (90,859 RFQs) without stopping the arm: (1) measure host-vs-Kalshi clock offset and ws_recv_ts - created_ts distribution on the 31,737 shed_stale rows; (2) measure queue wait (eval_start_ts - ws_recv_ts), eval time, and venue lifetime (deleted_ts - created_ts) on the 3,317 evicted_deleted screen-passing rows; (3) diagnose why receipt-to-decision p95 scored n=0 and patch the quotes_sent = 0 status counter defect (distinguishing transmitted vs. resting/acked). | Root-cause table accounting for at least 90% of shed_stale and at least 90% of evicted_deleted; clock offset measured to under 100 ms; scorer emits valid receipt-to-decision and venue_age at POST p95 counts (n matching decisions/sends). |
| Step 2: Targeted Intake-Freshness Fix | Jan 1 before 17:00Z (main holiday slate) | Ship only what Step 1 proves (keeping T_fresh = 15s, anchors, split policy, and caps frozen): (a) if clock skew -> apply server-header offset calibration immediately; (b) if Python buffer/queue starvation (eval_start - ws_recv high) -> decouple non-blocking WS drain + zero-I/O in-memory fast-screens from pricing (or execute the Dec 30 Rust s2-intake cutover if Python GIL/buffer stalls cannot meet budget); (c) only if clock offset is under 1s AND socket drain is under 50 ms, run offline fair-value replay on a sample of 15–45s arrivals and return to Neon before touching T_fresh. | Evaluated on Jan 1 active slate (20:00Z–01:00Z): 0 conservation / orphan errors; steady-state unique shed_stale under 10%; evicted_deleted among screen-passing under 15%; candidate receipt-to-decision p95 at most 500 ms (venue_age at POST at most 5.0s p95); fresh candidates at least 20. |
| Step 3: Active-Slate Plumbing & Canary Gate | Jan 2, 06:00Z (date unchanged) | Score the Jan 1 post-fix active slate verbatim against the Dec 30 funnel ruling + canary bar. Branch A (Pass + Canary Cleared): $25/quote restores automatically; start clean clock for the Jan 3 Pulse Check (at least 10 landed quotes/day normalized to post-canary $25 hours; 409 rfq_closed under 30%). Branch B (Plumbing Passes, Candidates at least 20, 0 Sends due to $5 Cap): Under ceil2, $5 canary limits target cost to ~$2.22 at p = 0.69 (~$1.24 at 0.80); if ~100% of in-band candidates cap-abstain, surface immediately as canary-sizing deadlock for an owner ruling on a single-send canary bump inside $25. Branch C (Plumbing Still Fails): Cut over immediately to Rust s2-intake (Dec 30 spec); do not run blind into Jan 3–17. | Plumbing: all Step 2 bars pass simultaneously. Canary: at least 1 resting venue-confirmed send with 0.00-cent trued-up reserve match. |

Hold T_fresh = 15s, anchors, split policy, and all standing caps unchanged through Step 3. Execute Step 0 tonight so the arm is safely hunting its canary send before tomorrow's slate opens, and bring the Step 1 decomposition only if it points to Branch (c) (genuine upstream Kalshi lag) or a Jan 2 06:00Z canary-sizing deadlock.


### Appendix B: RUL-20261231-s2-tfresh-canary-coupling.md

# Neon ruling: Step 2c band replay, the T_fresh decision, and its coupling to the canary
# Consult run Dec 31, 2026, 8:54-8:57 PM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: model menu showed Neon checked (highest tier offered); Thinking level High checked; composer read "Neon High".
# Conversation: https://gemini.google.com/app/c5e3d0a79a5c3bb9
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-s2-step2c-tfresh-decision.md
# Follows RUL-20261231-s2-readback-restart.md (Step 2c return-to-Neon instruction).
# SAVED VERBATIM BELOW.

Ruling: Approve a conditional amendment of T_fresh from 15s to 45s (applied to venue_age_at_recv across all arrivals and all legs, paired with a separate <= 5s host-queue drop ceiling and newest-first priority), but hold deployment until after the Jan 2 06:00Z gate reads. Ship Step 2b alone before Jan 1, 17:00Z so the Jan 1 active slate measures the queue fix unconfounded. Do not escalate the $5 canary to Luc ahead of the Jan 2 gate; let Jan 1 test whether Step 2b's fresh-flow recovery clears the canary organically, and fire Branch B at Jan 2 06:00Z only if the measured slate deadlocks—at which point the canary bump and T_fresh = 45s go to Luc as one coupled decision.

Evidence Audit: Two Load-Bearing Gaps in Step 2c

- Unmeasured venue survival in 15–45s (and zero direct reads in 25–45s): The prior amendment trigger required three proofs: >20% unique steady-state arrivals in 15–45s, fair-value formation, and venue survival. Step 2c clears the first two decisively (flat pricing rates, ~31,447 band arrivals), but the third remains unverified because 0 of 32,534 shed rows carry a deletion stamp and 0 of 15,449 25–45s rows were evaluated. Historical Kalshi tape shows a 131s median time-to-trade and 109s median rest before venue-gone, alongside a 24% submit-reject (409 rfq_closed) rate even at 1.4s submit age and live 409s observed as early as 19.8s. The counterfactual's quote counts are therefore attempts, not guaranteed landed sends, and 25–45s carries real 409 risk that must be gated live.
- Uncounted Step 2b recovery on <15s flow: Comparing the 15–45s band (~290 candidates) against Dec 31's evaluated 86 candidates omits the 36.6% of sheds (~28,800 fresh arrivals) that aged out inside our own intake queue plus 100% of evaluation-queue evictions. Step 2b recovers that fresh <15s flow on Jan 1 without touching T_fresh, which shrinks the marginal lift of amending T_fresh ahead of the gate and gives Jan 1 a clean shot at clearing the $5 canary on fresh flow alone.

Q1. T_fresh Ruling: Amend to 45s (Gated on Jan 2 Read & $25 Unlock)

Decision: Amend T_fresh_arrival from 15s to 45s—not permanently held at 15s, and never widened past 45s.

Exact scope & decoupling:

All arrivals on receive stamp (venue_age_at_recv <= 45s), with a separate host-side SLA (host_queue_age <= 5s hard drop; target <= 500 ms p95 receipt-to-decision): Do not relax a single combined now - created_ts bound to 45s, or host queue lag can silently consume 30s without tripping alarms. Keep intake priority strictly newest-first so 0–15s arrivals always preempt 15–45s arrivals under burst load.

All legs (no game-leg vs. prop-leg branch at intake): Step 2c confirms prop-carrying band flow already dies immediately at FV_MISSING under exact-only serving coverage (21/70 evaluated band RFQs; 1/86 pricing rows). With Step 2b's sub-millisecond fast-screen, leg-agnostic intake freshness avoids special-case branching, preserves clean canonical funnel accounting, and keeps the frozen split policy intact.

Evidentiary basis:

Pricing rates are flat across arrival age (1.04% at 0–5s, 0.93% at 5–15s, 0.68% at 15–45s) with no cliff at 15s and identical failure mechanics (uncovered witness legs).

No band-specific input-staleness hazard exists: adding up to 30s over the current 15s bound is negligible against 193–407s witness-quote medians and production's 600s leg-staleness bound. (The real staleness hygiene items—24.9% >300s witness quotes and lastknown_tape fallbacks—are age-independent and belong in separate reporting, not as a block on T_fresh.)

Under the post-canary $25 bound, the 15–45s band represents ~290 candidates (214–308) and ~37 quote attempts (24–39) per slate—material volume toward the standing Jan 3 bar of >= 10 landed quotes/day inside the finite window ending Jan 17.

Expected addition on the Jan 1 slate specifically:

Under Q3's sequencing (held through Jan 1): 0 added on Jan 1 by design, preserving an unconfounded Step 2b measurement.

Counterfactual on a Jan 1-equivalent slate if active:

At the $5 canary cap: ~214–308 pricing candidates (~290 central), ~143–236 quotable-track (~224 central), converting to only ~2–4 quote attempts (~3 central) and roughly ~1–3 landed sends after discounting for unmeasured 15–45s 409 attrition (assuming 25–50% 409s vs. the 24% baseline at 1.4s)—while manufacturing ~220 per-quote-cap abstains.

At the $25 steady-state bound: ~24–39 quote attempts (~37 central), or roughly ~18–29 landed sends after 25–50% 409 attrition, subject to Jan 1 matching Dec 31's final-hour cross-game combo density (81/86 candidates in the 00:00Z hour across three matchups).

Q2. Canary Coupling & Owner Ruling Timing

Decision: Read the Jan 2 06:00Z gate first. Do not put an owner card to Luc before Jan 2 06:00Z; let Branch B fire only if the post-Step-2b Jan 1 slate actually deadlocks at $5.

Why wait 24 hours: Even with a broken intake queue on Dec 31, <15s flow produced 1 $5-eligible quote. Once Step 2b recovers the ~28,800 fresh host-side sheds and eliminates evaluation starvation on Jan 1, <15s flow has a genuine shot at landing >= 1 venue-confirmed <= $5 send organically—automatically unlocking $25 under already-frozen terms with zero owner intervention. Escalating before seeing Step 2b run live trades away the cleanest possible test to chase ~1–3 expected landed sends from an unverified 409 band.

Coupling rule (binding after Jan 2 06:00Z): T_fresh_arrival = 45s activates only when the $25 regime is unlocked (either organically via a Jan 1 canary send, or via Luc's approval of the Branch B card below). If Branch B fires and Luc chooses to hold the $5 canary, hold T_fresh at 15s as well—there is no operational gain in doubling evaluator load to manufacture ~220 cap abstains per slate.

Pre-drafted Branch B Owner Card (put to Luc at Jan 2 06:00Z ONLY if Step 2b plumbing passes, fresh candidates >= 20, and 0 sends land due to the $5 cap):

| Card Field | Exact Specification |
|---|---|
| Ask (Single Coupled Decision) | (1) Raise only the unsettled canary per-quote ceiling from $5 → $25 as a single-send canary (max_in_flight_canary_quotes = 1: at most one active/sent quote until one venue-confirmed send clears, which then unlocks normal concurrency); and (2) co-deploy T_fresh_arrival = 45s (T_host_queue <= 5s) ahead of the Jan 2 20:00Z slate. |
| Why $25 (Not $10–$15) | Even at $25, 83% of Dec 31 quotable flow still cap-abstains (55/66). An intermediate bump risks a second deadlock and a second owner ping. Capping unsettled canary concurrency at 1 send limits worst-case single-send loss to $25—identically the already-ratified per-quote cap and half the -$50 daily stop. |
| Frozen Terms Untouched | $500 pot, $25 steady-state per-quote cap, $200 concurrent, $100/game, -$50 daily stop, 10 fills/day, Jan 17 stop date, split policy, and anchors remain unchanged. |
| Mandatory Supporting Exhibit | Attach the measured Jan 1 <15s cap-abstain collateral histogram ($5–$10, $10–$15, $15–$25, >$25) so Luc can verify exact blocked counts per bucket (and optionally pick $15 on the same card if >= 5 in-band candidates sit in $5–$15). |
| If Declined | Hold both $5 canary and T_fresh = 15s; do not widen intake into a cap-deadlocked funnel. |

Q3. Sequencing & Pass/Rollback Bars

Decision: Hold T_fresh = 15s through the Jan 1 active slate (20:00Z–01:00Z). Deploy Step 2b alone before Jan 1, 17:00Z so the Jan 2 06:00Z gate measures the queue fix cleanly on a fixed population. Roll out T_fresh_arrival = 45s before the Jan 2 active slate (20:00Z) once Jan 2 06:00Z confirms Step 2b passed and the $25 bound is unlocked (organically or via Branch B).

Gate 1 — Jan 2, 06:00Z (Step 2b Alone, T_fresh = 15s)

Because Step 1 proved 58.5% of sheds arrive already stale venue-side, replace the prior ruling's <10% unique >15s shed bar with a direct host-aging metric:

Funnel-to-journal parity: 100.0% (0 row delta on unique rfq_id).

Host-side intake-queue aging: < 1.0% of unique arrivals with venue_age_at_recv <= 15s aging past 15s before evaluation (down from 36.6% of sheds).

Candidate-eligible eviction rate: < 15%.

Latency: Candidate receipt_to_decision <= 500 ms p95 (<= 10 ms p95 fast-abstained); venue_age at POST <= 5.0s p95 on any submits.

Funnel unblock: >= 20 fresh (<= 15s) RFQs reach candidate pricing on the Jan 1 slate.

Routing at 06:00Z:

Plumbing fails: Fix Step 2b; touch neither T_fresh nor the canary.

Plumbing passes + >= 1 venue-confirmed send lands ($25 unlocked): Deploy T_fresh_arrival = 45s immediately ahead of Jan 2 20:00Z.

Plumbing passes + >= 20 candidates + 0 sends due to $5 cap: Fire Branch B card to Luc; deploy T_fresh_arrival = 45s together with the single-send canary upon approval.

Gate 2 — Jan 3, 06:00Z (Amended Config: T_fresh_arrival = 45s, T_host_queue <= 5s, $25 Regime)

Log all funnel counts, pricing rates, quote attempts, landed sends, and HTTP 409 rfq_closed rates stratified into three arrival-age buckets: 0–15s, 15–25s, and 25–45s. The amended configuration must clear every bar below on the Jan 2 active slate (feeding directly into the standing Jan 3 pulse check):

| Metric | Pass Bar (T_fresh = 45s Holds) | Mechanical Rollback Trigger |
|---|---|---|
| Fresh-Flow Protection (0–15s) | receipt_to_decision <= 500 ms p95, host aging < 1.0%, candidate eviction < 15% | If 0–15s p95 latency > 1.0s or eviction > 20%, revert T_fresh_arrival to 15s immediately. |
| Band Survival (15–45s HTTP 409 Rate) | Pooled 15–45s 409 rfq_closed reject rate < 50% (and 0–15s < 30%) | If pooled 15–45s 409 rate >= 65% (at n >= 10 band attempts), revert T_fresh_arrival to 15s. |
| Sub-Band Audit (25–45s Specific) | 25–45s 409 rate < 65% and contributes >= 3 landed quotes (at n >= 10 attempts) | If 25–45s 409 rate >= 65% (or < 3 landed at n >= 10) while 15–25s passes < 50%, clip T_fresh_arrival from 45s → 25s. |
| Landed-Quote Yield (Post-Canary $25) | 15–45s band adds >= 10 landed quotes, and total 0–45s landed quotes clear the standing >= 10/day pulse-check floor (>= 20/day expected) | If total post-canary landed quotes run < 10/day despite clean plumbing and < 50% 409s, invoke the standing postmortem rule: audit leg-mapping/witness coverage, do not loosen anchors or pricing. |

Alongside Gate 2, emit a non-gating staleness exhibit comparing >300s witness-quote share and lastknown_tape fallback share on landed quotes across 0–15s versus 15–45s to verify on live submits that no band-specific input-staleness divergence emerges.


### Appendix C: RUL-20261231-lakers-pilot-postmortem.md

# Neon ruling: Lakers single-game pilot post mortem (LAL@NOP, Dec 31, 2026)
# Consult run Dec 31, 2026, 9:35-9:38 PM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: model menu showed Neon checked (highest tier offered); Thinking level High checked; composer read "Neon High".
# Conversation: https://gemini.google.com/app/474b7d42da06c162
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-lakers-pilot-postmortem.md
# Commissioned by Luc's instruction: "Stop the test and send post mortem to neon."
# SAVED VERBATIM BELOW.

NEON RULING: LAKERS SINGLE-GAME PILOT POST MORTEM (LAL@NOP, DEC 31, 2026)

Q1. Live-Game Guard (TIMING on game_status == "in")

Verdict: Intended doctrine — keep the hard block on any basket containing an in-progress leg. Do not relax it or add a live-leg carve-out.

Why it is doctrine, not a defect or miscalibration: S2 prices off a slow multi-book witness tape whose newest-quote age medians run 193s for pricing legs (246s decided, 407s band-evaluated), with 24.9% of pricing legs over 300s old against a 600s staleness bound — and tonight's worst Lakers game-leg freshest quote was 628.1s (>10 minutes). In an active NBA game, 3–10 minutes spans 6–25 possessions and routine 5c–20c win-probability swings; quoting live legs without a low-latency feed repeats the +6.71pp pickoff failure that killed the resting seat.

Why both proposed relaxations fail:

Allowing an in-progress leg when paired with a pre-game leg breaks mathematically: a parlay's joint probability P(A∩B) inherits the full repricing error of its live leg. If an in-progress leg shifts from 0.50 to 0.70 while our witness tape still reads 0.50 alongside a static 0.50 pre-game leg, true combo YES jumps from 0.25 to 0.35 (+10pp / +40% relative) — giving live takers a deterministic free option on our NO quote.

A per-game-state freshness rule (e.g., requiring ≤5s witness quotes on "in" legs) yields zero safe volume on current infrastructure because the witness feed does not run at sub-second live latency.

One non-relaxing hygiene fix: Sequence the TIMING live-game block ahead of pricing in the fast-screen so in-progress baskets never burn Python evaluator cycles (consistent with standing gate-ordering discipline), and verify that pre-tip cutoff triggers on scheduled/actual tip-off (at least T−5m pre-tip) rather than waiting for a lagging ESPN game_status: "in" flip.

Flow forfeited post-restart under this reading: Zero admissible maker flow. Every one of the 36 post-restart TIMING stops carried game_status: "in" and was strictly toxic live flow. Tonight's actual forfeited pre-game Lakers flow was caused by the 00:23:09Z integrity kill and the 01:02Z–01:55Z dead-arm blackout spanning the final pre-tip hour (when 81 of 86 slate candidates arrived), compounded by the $5 canary blocking all 48 pre-kill Lakers baskets.

Q2. Canary Timing and Jan 2 06:00Z Gate Trigger

Verdict: Timing STANDS — wait for the Jan 2 06:00Z gate; send nothing to Luc tonight. Amend the Branch B execution rule to account for Step 2b not deploying.

The 48 pre-kill Lakers baskets stopped at $5 do not justify escalating tonight: they are already contained inside Dec 31's slate-wide 65 ceil2 cap abstains, and Dec 31 was cut short at 00:23:09Z before tip. Even on broken intake, Dec 31 still produced 1 $5-eligible quote before the kill. Let Jan 1 run an uninterrupted pre-tip slate on the corrected ceil2 Step 0 build so an organic ≤$5 send still has a clean shot at unlocking $25 automatically.

However, because Step 2b was not deployed (calibrated replay: ~72% shed vs <10%, ~71% eviction vs <15%, ~24s p95 vs 0.5s), Jan 2 06:00Z will read the Step 0 build, which cannot clear Step 2 plumbing bars. Adjust the Jan 2 06:00Z Branch B trigger and T_fresh coupling exactly as follows:

Consolidated Jan 2 06:00Z Owner Card (maximum one ping to Luc): Put both pending owner decisions on a single card at Jan 2 06:00Z only if triggered:

Trigger 1 — Rust s2-intake cutover (305fe6d): Fires as soon as the >=2h shadow re-run clears parity and latency bars (motivated directly by Step 2b's ~72% shed / ~24s p95 replay failure).

Trigger 2 — Branch B ($5 → $25 single-send canary, max_in_flight_canary_quotes = 1): Decouple deadlock detection from Step 2b's <10% shed bar. Branch B fires at Jan 2 06:00Z if Jan 1 runs without an active-slate integrity kill, logs ≥20 fresh priced candidates on Step 0, and records 0 venue-confirmed sends because 100% of otherwise-quotable candidates exceed $5 (or ≥95% cap-abstain with 0 landed sends after 409s), accompanied by the measured $5–$10 / $10–$15 / $15–$25 / >$25 collateral histogram.

Binding T_fresh = 45s safety interlock (critical update): Do NOT co-deploy T_fresh_arrival = 45s onto single-threaded Python Step 0, which is already 7x oversubscribed at 4,450 claims/min (~100 ms/item). T_fresh = 45s (host_queue_age <= 5s) activates only when both conditions hold: (1) $25 is unlocked (organically or via Branch B), and (2) Rust s2-intake is cut over and clearing <10% shed and <= 500 ms p95.

Q3. Ordered Attack Before Jan 17 (and Screen Attribution Status)

Direct answer on attribution: No — the FV_MISSING attribution gap is NOT a prerequisite for trusting flow, plumbing, or canary measurements, unlike the Step 1 scorer defects. Step 1 scorer defects corrupted headline funnel/journal reconciliation itself. Here, the headline reject counts (4,961 / 5,539 = 89.6%), cap-stage counts (48), and Lakers game-leg coverage (COVERED, 7,799 / 7,799 legs priced, median 20 books) are already intact. The gap is diagnostic sub-attribution inside the 3,546 rows where emitted leg records show no missing leg — important to inspect quickly in case a screen defect is silently false-rejecting covered game combos, but not a blocker on proving Rust intake throughput.

Execute strictly in this order across the remaining 17 days before Jan 17:

Rank | Workstream | Time-Box / Scope | What It Unblocks
1 | Rust s2-intake >=2h shadow re-run (305fe6d) | Immediate (2–4h wall clock) | Unblocks Luc's cutover decision, clears the actual binding bottleneck (4,450 claims/min vs 100 ms/item Python), unlocks Step 2 plumbing bars (<10% shed, <15% eviction, <=0.5s p95), and makes T_fresh = 45s (~37 quotes/slate at $25) safe to turn on.
2 | FV_MISSING attribution triage + duplicate-leg check | Time-boxed 2–4h (run right after Rank 1 starts/completes) | Inspect a 50-row sample of the 3,546 unattributed FV_MISSING rows and the cap-stage duplicate ticker leg rows. If duplicate legs exist in the pricer (not just trace serialization), or if ≥10% of the 3,546 rows are covered game-leg combos falsely rejected as FV_MISSING, promote immediately to P0 bugfix. If ≥95% are unemitted exact-only prop partner legs, log the failing leg/check explicitly and move on. Unblocks trustworthy coverage diagnosis if post-Rust quotes stay <10/day at Jan 3.
3 | Narrow harness accuracy fixes only | <2h total (post-Rank 2) | Fix only the two defects that distort multi-run reports: (a) deterministic RFQ-ID/run-ID dedupe in aggregation (eliminating cross-run inflation like tonight's 101 priced vs 69 decided), and (b) time-windowed coverage reads replacing the unstable 150 MB byte-tail (which flipped covered false → true 79s apart). Unblocks clean future single-game diagnostics.
4 (Defer past Jan 17) | Dead-arm funnel recorder + taker-test harness defects | 0h before Jan 17 | Do not build a parallel dead-man intake recorder for process outages — solve uptime through Rust/process supervision instead. Taker-test defects close per Q4.

Q4. Taker Test Disposition

Verdict: CLOSE the taker-test line. The proof-of-chain goal rides on S2's maker canary.

Why it closes now:

Wrong execution path: A single-market REST taker order via BrokerClient does not exercise S2's RFQ quote submission, 409 handling, quote cancellation, or MVE combo settlement. Even a clean $5 taker fill tomorrow would leave S2's $5 maker canary unsettled (which requires a venue-confirmed RFQ send).

Connectivity is already proven: Attempt 2 confirmed live balance reads (shard 3 = $25.00), and S2's Dec 30–31 RFQ sends already confirmed live production Kalshi auth and wire reachability.

Opportunity cost before Jan 17: Patching BrokerClient.report(), reconciling the undocumented attempt-2 script variant, adding continuous polling, and hardening exit-path JSON writes just to fire one +200 taker ticket burns hours needed for the Rust s2-intake shadow re-run.

Mandatory pre-flight bar (binding ONLY if Luc explicitly overrides and orders another live taker run):

Single committed script SHA: Run strictly from a clean, committed taker_test.py (log git SHA in output; ban ad-hoc variants like attempt 2's totals-only runner).

Full call-path pre-flight test: Automated dry-run test exercising every wrapper method — explicitly including BrokerClient.report() with exact signature validation — must pass before market open.

Unconditional artifact write: Wrap execution in try/finally so taker_test.json writes a timestamped record on every exit path (exception, empty band, timeout, or fill), including git SHA, series/market counts swept, and snapshot count.

Continuous monitoring window: Replace one-shot snapshots with a bounded polling loop (e.g., 15-second cadence across a 30–60 minute pre-tip window) that exits immediately on first in-band order (29c–37c, $5 max) or hard timeout, never chasing outside the band.


### Appendix D: RUL-20261231-s2-improvement-plan.md

# Neon ruling: S2 / OPS-226 improvement plan, staleness and live-game revision, Jan 2-17 critical path
# Consult run Dec 31, 2026, 10:13-10:18 PM CT, Gemini web UI, NotebookLM "Beezy.FYI" notebook context.
# Selector verified before send: model menu showed Neon checked (highest tier offered); Thinking level High checked; composer read "Neon High".
# Conversation: https://gemini.google.com/app/458f1c098752ec8a
# Pack: ~/workspace/beezy/retro/neon-queue/2026-12-31-what-needs-to-improve.md
# Commissioned by Luc's instruction: "What needs to improve then. Ask neon for next steps."
# SAVED VERBATIM BELOW.

NEON RULING: S2 / OPS-226 IMPROVEMENT PLAN, STALENESS & LIVE-GAME REVISION, AND JAN 2–17 CRITICAL PATH (DEC 31, 2026)

Month 1 closed at $0 automated revenue with 17 days left to the Jan 17 stop, and tonight's evidence collapsed five apparent problems into two concrete bottlenecks: (1) single-threaded Python loop saturation—which simultaneously drives intake/evaluation starvation and 85% of quote staleness—and (2) capital/coverage starvation from the unsettled $5 canary, the absent Dec 31 prop serving artifact, and witness-gated leg drops. The single critical path is the Rust s2-intake cutover (305fe6d) co-deployed with a decoupled s2-core tape reader and async journal writer; the Jan 2, 06:00Z gate converts into the unified Cutover + Branch B decision point; the live-game hard block stands through Jan 17; and the staleness bound stays strictly on acted_on_age (never unread tape-held age).

Q1. Ordered Improvement Plan (Critical Path vs. Parallel Tracks)

Single critical path: Workstream 1 — (a) Rust s2-intake cutover (305fe6d). Step 2b's calibrated replay proved single-threaded Python (~100 ms/item under load) cannot clear 4,450 claims/min (~72% shed, ~71% eviction, ~24s p95). Nothing else produces durable quote velocity until intake leaves Python, and T_fresh = 45s remains interlocked behind it.

Mandatory co-dependency (not an alternative to Rust): Workstream 2 — (b) Decoupling the s2-core tape reader and synchronous journal writer off the decision loop. Moving intake to Rust without fixing s2-core leaves the ~391 ms synchronous journal commit and the inline 4 MB-capped tape reader on the evaluator loop—meaning s2-core will still stall on 1.4–1.9 MB/s tape growth and falsely push ~31% of legs across the 600s bound. Build (b) in parallel right now while the Rust shadow runs (it is Step 1 of the Dec 30 pure-speed architecture) and co-deploy (a) + (b) in one restart.

| Rank | Workstream | Path Type | Action & Scope | Measurable Pass Bar | What It Unblocks |
|---|---|---|---|---|---|
| 1 | (a) Rust s2-intake cutover (305fe6d) | CRITICAL PATH | Complete the in-flight ≥2h live shadow against the live arm; prepare one-restart cutover (S2_INTAKE_MODE=rust_uds) for Luc's call. | 100% ID/decision/journal parity; 0 schema warnings; 100% broker WS attribution; steady-state host intake aging < 1.0%, candidate eviction < 15%, receipt_to_decision p95 <= 500 ms (hard ceiling <= 1,250 ms under forced reconnect burst). | Eliminates the 4,450 claims/min intake wall, stops ~566-candidate/slate eviction burn, and satisfies half of the T_fresh = 45s interlock. |
| 2 | (b) s2-core decoupled tape reader + async journal + 04:02Z quiet audit | PARALLEL (Co-deploy with Rank 1) | Move BestBook tape tailing into a dedicated background thread/process draining continuously without the 4 MB poll cap and swapping an immutable in-memory snapshot; move the 391 ms synchronous journal commit to a single-writer background thread; verify root cause of the 04:02Z 6-min tape quiet. | reader_lag (tape_head_ts - reader_cursor_ts) p50 <= 2s, p95 <= 5s across a 2h peak-rate replay (1.9 MB/s); 0 watchdog stalls; reader-induced 600s rejects drop from ~31% to < 1%; t_journal_enqueued p95 <= 10 ms; TAPE_SILENT heartbeat guard wired. | Drops acted-on quote age median from ~307s (peaking 941s) to ~3–31s, recovers ~31% of priced legs without loosening any staleness bound, and clears s2-core eval throughput. |
| 3 | (e) Canary unlock + T_fresh = 45s interlock | SEQUENCED (Gate on Rank 1+2) | Hold current interlock: activate T_fresh_arrival = 45s (host_queue_age <= 5s, newest-first) only when BOTH Rank 1+2 are live/green AND $25 is unlocked (organically on Jan 1, or via Branch B single-send $25 canary at Jan 2 06:00Z). | Canary clears (>= 1 venue-confirmed send with exact-cent reserve match); then first full $25 + 45s slate clears >= 10 landed quotes/day (target >= 20–35), pooled 15–45s HTTP 409 rate < 50% (0–15s < 30%), and 0–15s p95 <= 500 ms. | Removes the $5 cap wall (65/66 Dec 31 candidates blocked) and adds ~3x pre-game flow (~37 attempts/slate at $25 on Dec 31's mix) to reach first fills. |
| 4 | (d) Restore prop serving coverage + fv_missing failure-map journaling | PARALLEL (Ops Recovery) | Restore the missing daily prop serving artifact pipeline (exact-only under frozen split policy) ahead of Jan 2 17:00Z; journal the already-computed fv_missing failure map onto every rejected basket; carry last-seen valid tape quote across transient poll absences (<= 90s grace) to stop bursty-presence drops (e.g., Lakers ML). | Non-empty daily prop artifact built and loaded pre-slate (<= 17:00Z) for 100% of active slates; >= 50% of Dec 31 exact-strike prop legs priceable on replay; fv_missing failure attribution = 100% (0 unattributed rows); transient Lakers-ML-style absence rate drops by >= 80%. | Recovers the 60.2% prop-leg FV_MISSING blackout caused by a missing file—zero new modeling risk, pure operational recovery. |
| 5 | (c) FV-first gap serving by bucket (tiered admission) | PARALLEL (Staged on Scoping Output) | Execute Luc's FV-first doctrine strictly by risk tier once the in-flight scoping report lands (see tiered rules below). | Bucket 1 (sanctioned derivations): worked-sample accuracy check clears \|bias\| <= 1.5pp, MAE <= 2.0pp, plus divergence-bounded witness sanity guard. Bucket 2 (ungated c = 0.00 models): shadow-logged only until out-of-sample calibration clears slope ∈ [0.85, 1.15], \|bias\| <= 1.5pp. Buckets 3–4: deferred past Jan 17. | Expands game-leg coverage (the 39.8% unkeyed markets: alt strikes, 1H/1Q/team-totals) safely without exposing live capital to uncalibrated c = 0.00 models. |

Governing rule for Workstream 5 (honoring Luc's doctrine without blowing the -$50 daily stop):

Bucket 1 (Sanctioned Derivations — admissible Jan 4–6 if scoping passes): Use existing sanctioned machinery (e.g., Normal-distribution rung interpolation for alt spreads/totals already built in ev/kalshi_game_legs.py, plus mathematically grounded 1H/1Q/team-total derivations if verified in the worked sample). When Bucket 1 produces a fair value and no witness exists, price FV-first (fv_source = derived_no_witness) with a conservative uncertainty shade; whenever witness does exist, enforce it as a divergence circuit breaker (abstain/flag if |p_fv − p_witness| > 8pp, catching breaking scratches/news that derived lines miss).

Bucket 2 (Existing Ungated Models, live weight 0.00 — shadow-only until graded): Never turn live money onto a c = 0.00 model without an out-of-sample calibration pass. Shadow-log them FV-first on Jan 3–7 slates against closing witness and settlement; promote a bucket before Jan 17 only if it clears calibration and positive simulated lay-EV with owner sign-off.

Buckets 3 & 4 (Missing models / unpriceable markets like races): Zero build hours before Jan 17. A new model cannot be built, calibrated, and validated inside two weeks.

Q2. Live-Game Doctrine Revisited on Corrected Numbers

Verdict: The hard block (TIMING on game_status == "in") STANDS UNCHANGED through Jan 17. Do not change its form now, and do not auto-open live legs when the reader fix lands.

Why the corrected numbers do not overturn the block:

Tonight's decomposition overturns one premise of the Lakers ruling—acted-on medians of 193–407s were ~85% reader lag, whereas the tape held a 10.4s median with active NBA books republishing every 1–7s.

It does not overturn the live-making microstructure physics, for three reasons:

Right now, the reader is still broken: Live production still acts on ~307s–941s stale quotes. Relaxing the block now would quote 5–15 minute stale live games.

Even at a 10.4s tape median, active NBA play is too fast: A single NBA possession runs ~12–14s; a 3-pointer, foul, or turnover moves win probability 5c–20c in 1–2s. A 10.4s median (with half of quotes older than 10.4s) still hands courtside and sub-second takers a deterministic free option—the same adverse selection that killed the resting seat (+6.71pp pickoff).

Decision-time freshness solves only half the clock: S2 is a maker whose quotes rest on the RFQ until accepted, canceled, or expired (TTL). Even if decision-time pricing were 1.0s fresh, a resting live-game quote with no sub-second cancel-on-book-move loop gets picked off 5–15 seconds later while sitting open.

Keep the Lakers ruling's non-relaxing hygiene fix: hoist the live-game TIMING block ahead of pricing in the fast-screen and key it to scheduled/actual tip-off rather than waiting on a lagging ESPN status flip.

Exact admissibility bar for future live-leg consideration (all four required; shadow first, never auto-live):

Acted-on data freshness: Live-leg acted_on_age <= 3.0s p50 and <= 5.0s p95 across >= 3 active live books with cross-book dispersion <= 2.0pp and zero lastknown_tape fallbacks.

End-to-end execution speed: receipt_to_send <= 500 ms p95 (Rust s2-intake + decoupled s2-core).

Resting-quote protection: Either (a) live-quote TTL capped at <= 5–10s paired with an automated < 1s cancel-on-book-move guard (> 1.0c reference move cancels immediately), or (b) strictly restricted to clock-stopped dead windows (NBA halftime / quarter breaks verified by live clock state).

Shadow proof: >= 50 shadow-logged live-leg quotes demonstrating non-negative 30s post-quote markout (no adverse-selection cliff) before committing live capital.

What the pending NYK@PHX direct-pull test could still change:

If direct 1–2s BestBook polling proves true decision-time live ages <= 2–3s (p95 <= 5s) with tight multi-book convergence and zero silent stalls, it clears Condition 1 and removes the "upstream data is too slow" objection.

Even then, it does not lift the hard block immediately: it only promotes live legs (starting with clock-stopped halftime/quarter-break windows or short-TTL cancel-on-move quotes) to a post-Jan-3 shadow test, triggered only if clean pre-game flow after Rust + reader fix + prop restoration still fails to sustain >= 10 landed quotes/day.

Q3. Staleness Bound Input & lastknown_tape Treatment

1. Acted-On Age vs. Tape-Held Age

Verdict: NO — keep the 600s trade-admission staleness bound strictly on acted_on_age (the exact quote timestamp used to price). Never evaluate a pricing guard against unread tape-held age.

The safety trap: If a breaking scratch moves a line on our tape 10 seconds ago (tape_held_age = 10s), while a lagging runner still holds the pre-news 650s-old quote in memory (acted_on_age = 650s), evaluating the 600s guard against tape_held_age would pass the guard and submit a live quote off a 650-second-old price. A newer quote sitting unread on disk gives zero financial protection.

The right separation (plumbing bar vs. market-age bar):

Fix the reader (Workstream 2) so reader_lag drops to <= 2s p50 / <= 5s p95. Once the reader keeps up, acted_on_age converges to tape_held_age, safely recovering the ~31% of legs that reader lag pushed over 600s because the pricer actually consumes the 10.4s quote.

Log and gate three separate clocks:

tape_held_age (upstream market freshness — diagnostic),

reader_lag = tape_head_ts - reader_cursor_ts (our plumbing bar: alert > 5s p95; fail-closed pause with distinct reason code READER_LAG_STALE if > 30s), plus a TAPE_SILENT heartbeat pause if no tape bytes arrive for > 60s (catching anomalies like tonight's 04:02Z 6-minute quiet),

acted_on_age (the hard pricing-admission staleness guard, untouched at 600s for live two-sided markets).

2. The lastknown_tape Population (No Live Two-Sided Market; Median Newest 509s)

Verdict: The 600s bound is simultaneously mislabeling a coverage absence AND letting stale off-board lines slip through below 600s.

Why it is broken in both directions: When a leg has no live two-sided market on the tape, the root event is loss of live coverage (either transient poll burstiness or a pulled/off-board market due to lineup/injury news). Rejecting it at 601s as STALE_INPUT hides a coverage failure behind a staleness label; worse, admitting it at 509s (the median of the 375 lastknown_tape decided legs) quotes an 8.5-minute-old off-board line into potential breaking news.

Exact fix:

Split the reason code immediately: Separate NO_LIVE_TWO_SIDED (coverage absence) from STALE_INPUT (live market with aged ticks) in the journal and funnel.

Replace the 600s bound on lastknown_tape with a two-regime rule:

0–90s without a live two-sided tick (transient bursty presence): Permit carry-forward of the last valid two-sided tape quote in memory (fv_source = tape_carry_90s) to eliminate Lakers-ML-style transient poll drops without exposing the arm to prolonged off-board drift.

> 90s without a live two-sided tick (genuine absence / pulled market): Reject immediately as NO_LIVE_TWO_SIDED (do not wait until 600s)—unless and until a sanctioned FV-first bucket with a live status/injury check explicitly covers that leg. Audit the Dec 31 / Jan 1 lastknown_tape distribution (0–90s vs. > 90s) to quantify exact recovered vs. rejected share.

Q4. Calendar, Jan 2 Gate Disposition, Date-by-Date Critical Path & Honest Fallback

1. What the Jan 2, 06:00Z Gate Is Now Used For

Verdict: Convert Jan 2, 06:00Z into the unified Cutover & Branch B Decision Point. Log Step 0's Jan 1 plumbing numbers strictly for the historical record, not as a pass/fail plumbing gate (we already know Step 0 fails).

Use the Jan 1 Step 0 slate for the three measurements that are meaningful on this build, and roll all pending owner actions into one consolidated Jan 2, 06:00Z Owner Card to Luc:

Did the $5 canary clear organically on Jan 1? (Exact-cent venue-confirmed send → $25 unlocks automatically; Branch B not needed.)

If not, did the amended Branch B deadlock trigger fire? (Zero Jan 1 integrity kills, >= 20 fresh priced candidates on Step 0, 0 confirmed sends with ~100% of quotable candidates > $5, $5–$10 / $10–$15 / $15–$25 / >$25 collateral histogram attached.)

Cutover readiness package: Rust 305fe6d >= 2h shadow verdict + decoupled s2-core reader/journal replay pass + prop serving restoration status + FV-gap scoping and NYK@PHX direct-pull readouts.

One authorized acceleration (no extra unsolicited ping): Because Luc is actively directing next steps tonight, if both the Rust 305fe6d shadow and the decoupled s2-core reader pass green before Jan 1, 15:00Z, Luc may pre-authorize flipping S2_INTAKE_MODE=rust_uds + decoupled reader ahead of the Jan 1, 20:00Z slate (reclaiming an entire slate under the $5 canary, while still holding Branch B / T_fresh = 45s for the Jan 2, 06:00Z read if $5 doesn't clear organically).

2. Critical Path by Date (Working Back from the Jan 20 Bar)

The frozen cap is 10 fills/day. From Jan 2 through Jan 17 inclusive, exactly 16 active slates remain (160 fills theoretical ceiling); from Jan 3 through Jan 17, 15 slates (150 ceiling). Clearing >= 100 fills and a >= $250/mo run-rate (~$125 realized net profit across 15–16 days, or ~$1.25/fill on 100 fills) with LB95 > 0 leaves almost zero slack:

| Milestone | What Must Be True to Keep Jan 20 Reachable | Hard Diagnostic Trigger if Missed |
|---|---|---|
| Jan 2, 06:00Z (Cutover & Branch B Gate) | Rust 305fe6d shadow PASSED; decoupled s2-core reader + async journal green; 04:02Z quiet root-caused/guarded; Owner Card approves Rust + reader cutover (and Branch B single-send $25 canary + interlocked T_fresh = 45s if Jan 1 deadlocked at $5); prop serving artifact restored ahead of Jan 2 17:00Z. | Any shadow parity/latency failure blocks cutover; enter immediate P0 triage with a hard 24h recovery ceiling (Jan 3 06:00Z). |
| Jan 3, 06:00Z (Standing Pulse Check — post Jan 2 slate) | Plumbing green in live prod: host aging < 1.0%, eviction < 15%, p95 <= 500 ms, reader_lag p95 <= 5s, acted-on quote age p50 <= 30s, 0 kills. Canary CLEARED ($25 steady-state active). T_fresh = 45s passing Gate 2 (>= 10 landed quotes/day, target 20–35; pooled 15–45s 409 < 50%). First fills banked (>= 1–5). | If >= 20 landed quotes yield 0 fills, launch immediate Jan 3 morning quote-competitiveness / venue-mechanics audit (do not burn Jan 3–6 quoting uncompetitive prices). If Rust is still not live, invoke the fallback below. |
| Jan 7, 06:00Z (Mid-Window Velocity & Edge Gate — 5 slates done, 11 left) | >= 30–35 cumulative fills banked (>= 6–7 fills/day average across Jan 2–6); sustained >= 25–40 landed quotes/day (with prop serving + verified FV-gap Bucket 1 live by Jan 5 if needed); realized net P&L positive or within -1.5 SD of expected edge; positive fill-vs-close markout; zero mispricing -$50 stops. | If cumulative fills < 20 (requiring > 7.3 fills/day across 11 slates against a 10/day cap), flag >= 100 fills as off-pace immediately; escalate coverage vs. fill-rate diagnosis rather than drifting to Jan 14. |
| Jan 14, 06:00Z (Pre-Close Gate — 12 slates done, 4 left) | >= 75–80 cumulative fills banked (final 4 slates need only 5–6.25 fills/day); cumulative net P&L >= +$95–$110 (on >= $250/mo run-rate) with LB95 > 0 or within 0.5 SD; >= 98% fills settled and exact-cent reconciled; code freeze through Jan 17 23:59Z stop. | If fills < 65 or net P&L <= $0 with negative closing markout, freeze changes and prepare an honest non-passing Jan 20 read; zero late-window parameter loosening. |

3. Honest Fallback Read if Rust Shadow or Cutover Slips Past Jan 3

Plain truth: If Rust + decoupled reader cutover slips past Jan 3, 06:00Z (live only on Jan 4–5+), at most 12–13 $25-regime slates remain before Jan 17, 23:59Z. Clearing >= 100 fills inside 12–13 slates under a hard 10 fills/day cap requires averaging 7.7–8.3 fills/day every single day (77–83% of the daily ceiling across thin and thick slates) from a baseline of zero observed fills. Under frozen terms, the Jan 20 >= 100 fills / >= $250/mo / LB95 > 0 bar stops being credibly reachable once cutover slips past Jan 3.

If that slip occurs, execute this exact fallback on Jan 4 (do not wait for Jan 20 to admit it):

Hard guardrail against panic: Do not loosen anchors, activate uncalibrated c = 0.00 models, or lift the live-game block to chase fill counts—that turns a calendar miss into avoidable cash loss.

Re-scope Jan 20 to a Bounded Unit-Economics & Execution Read: Complete the cutover cleanly, run through Jan 17, and judge whatever clean post-cutover sample lands (e.g., n = 30–70 fills) on (a) plumbing & exact-cent reconciliation integrity, (b) quote-to-fill conversion and 409 attrition, and (c) realized net cents/fill plus closing markout (mean > 0, Z_cal > -2.0).

Put the explicit Feb 14 hurdle fork to Luc on Jan 4 (since Month 1 closed tonight at $0 automated revenue):

Path 1 (Extend / Amend S2 only if early fills show positive unit economics): Once live fills confirm positive markout and clean plumbing, request an owner amendment extending the Jan 17 quote-stop (and/or lifting the 10 fills/day cap after n >= 25 clean fills) so S2 can bank a real 100-fill sample before Feb 14.

Path 2 (Hold Jan 17 Stop): Keep the Jan 17 stop intact, grade Jan 20 honestly as UNDERPOWERED / INCOMPLETE (or KILL if per-fill markout is negative), and reallocate late-January engineering directly to whichever parallel lane has live-ready positive unit economics.

Neon
High
