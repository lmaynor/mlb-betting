# OPS-226 read-back breach diagnosis, Dec 31, 2026 (read-only)

## Bottom line

The arm's integrity check worked exactly as designed. The number it compared
against was wrong. The venue sized the arm's first-ever live quote by the
requester's side of the trade, exactly as the Dec 26, 2026 demo probe
documented; the arm's planning bound was computed on the maker's own side
with the wrong fee coefficient, a substitution made when the probe's formula
was coded into the estimator and then compounded by the Dec 30 fee
unification. The check read a true venue count of 3.07 contracts against a
planning bound of 1.43, deleted the quote in the same second, and killed
the arm. No money was endangered beyond the design's intent: the quote's
true worst case was $2.1413, under the $5 canary cap, it never executed
(zero executions in the journal, all time), and the venue now returns 404
for it. Verdict: (ii) clear only after a named estimator fix. Clearing as-is
re-arms a check that will breach again on essentially the next target-cost
quote it sends.

## 1. The check itself

- Site: `s2_engine.py`, `S2Engine._verify_readback_or_delete` (line ~1890),
  in the live checkout `~/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation`.
  It runs once per send, immediately after `transport.send_quote` returns:
  it re-reads the created quote via `transport.get_quote(venue_quote_id)`,
  parses `no_contracts_fp` from the venue response
  (`_parse_no_contracts_fp`, exact integer hundredths), and breaches if
  `readback_hundredths > c_bound_hundredths` OR the read-back worst case
  exceeds `per_quote_cap`. On breach it journals `s2_readback_breach`,
  issues a venue delete (`_delete_after_readback_failure`, quote held in
  Q_CANCEL_PENDING, reservation preserved), and calls
  `trip_integrity_halt`, which sets journal meta `s2_integrity_halt`,
  trips the risk-ledger integrity halt, and kills the arm
  (meta `kill_reason:mak02_participation`).
- The send itself carries no count and no cost: `kalshi_transport.send_quote`
  POSTs only `{rfq_id, yes_bid, no_bid, rest_remainder, post_only}` to
  `/communications/quotes`. For a target-cost RFQ the venue derives the
  contract count itself. The read-back is therefore the first moment anyone
  sees the true count, which is the design's stated intent (Amendment 1:
  "the post-send read-back remains the authority... this count is an
  estimator of the venue's derivation, not a promise of it").
- What `q:4fc6fb7a-889c-4475-8a61-5a95e2137573` is: the arm's first live
  quote ever. Journal `quotes` row: decision `dec:4fc6fb7a-...`, RFQ
  `4fc6fb7a-...`, venue quote `728242c5-cb28-862a-93ea-66717ea84686`,
  side NO at price 0.69, planned quantity 1.43, reserved fee 0.0108,
  reserved exposure 0.9975, band primary, component
  `comp:a97f83b202c46aa0`, event date 2026-12-31. The RFQ is a 2-leg
  cross-game NBA combo (MIA@OKC leg OKC yes, p_cons 0.5499; NYK@PHX leg
  NYK yes, p_cons 0.5173; fair_no 0.71552), target-cost shape,
  `target_cost_dollars = 1.0`, `target_cost_excludes_fees` null
  (fee-inclusive). Decision at 2027-01-01T00:21:16Z; the send completed at
  00:23:09Z (decision-to-send 113,592 ms, freshness re-check passed,
  `s2_send_freshness_ok`); the breach event and the kill are timestamped
  00:23:09Z (alert files `integrity_halt_alert.json` / `kill_halt_alert.json`,
  ts 1798762989.67). Note: the handoff that commissioned this diagnosis
  said 00:27Z; the journal's own timestamps say 00:23:09Z.
- What "count" is: the venue's `no_contracts_fp` on the created quote, the
  number of NO contracts the venue derived for the quote. Read-back:
  3.07 contracts (307 hundredths). Read-back worst case 2.1413
  (= 3.07 x 0.69 + fee 0.035 x 3.07 x 0.69 x 0.31), under the $5.00
  per-quote (canary) cap in the same event, so only the count prong fired.
- How the 1.43 bound was derived: `s2_decide.py:450` ->
  `s2_risk.bound_contracts` -> `s2_risk.venue_derived_count`
  (fee-inclusive branch): `trunc2(T / (p + r*p*(1-p)))` with T = 1.0,
  p = the NO price 0.69, r = 0.035: trunc2(1 / 0.697487) = trunc2(1.43372)
  = 1.43. The arithmetic is internally exact. The inputs are the problem
  (next section).

## 2. Does the bound measure what the venue does? No. Traced proof

The governing measurement is the Dec 26, 2026 demo probe
(`~/workspace/beezy/KALSHI-DEMO-PROBE-2026-12-26.md`, Finding 1 and the Q1
tables), which the estimator's own docstring cites as its source:

- The venue sizes a target-cost quote so the REQUESTER's spend fits the
  target: count = largest 2-decimal count whose principal plus the
  REQUESTER's taker fee fits T, with p = "the price the requester pays".
  In every probe cell p was the counter price (for a NO quote,
  1 - no_bid). Requester-seat fit: `trunc2(T / (p + 0.07*p*(1-p)))`,
  coefficient 0.07 (the taker fee coefficient), exact to the cent in
  3 of 4 cells and 0.01 low in the fourth, never above.
- The probe explicitly warned the derivation depends on the REQUESTER's
  fee schedule: a counterparty bot on a flat $0.01/contract schedule drew
  `trunc2(T / (counter_p + 0.01))` instead. "No single derivation formula
  is safe to hard-code; the quote read-back is the only authority."

The production estimator substituted both variables:

1. Wrong price: `venue_derived_count(target_cost, no_price, ...)` plugs
   the maker's own NO price (0.69) into a formula the probe fit on the
   counter price (0.31). On its own this understates the count ~2.15x
   at this price.
2. Wrong coefficient: the Dec 30, 2026 fee unification (git 023f109,
   "OPS-226 fee unification: S2 fee input on the verified 0.035 maker
   coefficient") set the estimator's fee_rate to 0.035, the MAKER
   coefficient. The probe's 0.07 was the REQUESTER's taker coefficient,
   a different quantity that happens to share the fee formula's shape.

Recomputation against tonight's traced values (T = 1.0, no_bid = 0.69,
counter price 0.31), all candidates:

| formula | count | trunc2 |
|---|---|---|
| production estimator: p=0.69, r=0.035 | 1.43372 | 1.43 (the bound) |
| p=0.69, r=0.07 | 1.41849 | 1.41 |
| p=0.31, r=0.035 | 3.14974 | 3.14 |
| p=0.31, r=0.07 (probe form) | 3.07718 | **3.07 = venue actual** |
| p=0.31, flat $0.01 (probe's other schedule) | 3.12500 | 3.12 |
| p=0.31, no fee | 3.22581 | 3.22 |
| p=0.30 or 0.32, r=0.07 | 3.17763 / 2.98301 | 3.17 / 2.98 |

The probe form at the counter price is the unique exact match. Tonight's
requester was evidently on the percentage taker schedule. The venue's
number is not anomalous; it is the documented derivation, reproduced to
the cent from records on disk.

## 3. The state behind it: no corruption, no series, no deploy step

- This was the first send in the arm's life. Journal `quotes`: 42 rows,
  41 `unsent` (never transmitted) and exactly 1 with `sent_ts` set,
  tonight's. Journal `events`: exactly 1 `s2_readback_breach`, 1
  `s2_send_freshness_ok`, 0 `s2_readback_verified`, all time. There is no
  count series to drift: the read-back count has existed exactly once,
  and it breached on first contact. The mismatch was latent from the
  estimator's introduction (Amendment 1, Dec 26) and was guaranteed to
  fire on the first target-cost NO quote at a price above 0.50 against a
  percentage-schedule requester, because the true count grows with
  T/(1-p) while the bound grows with T/p.
- Today's three deploys are exonerated by diff: `git diff --name-only
  0d290bb..9b6792d` touches only journal.py, manifest.json, s2_clv.py,
  s2_runner.py and tests. s2_engine.py, s2_decide.py and s2_risk.py are
  byte-identical across all of today's builds. The running counters and
  CLV indexes changed what local bookkeeping reads; the read-back reads
  the venue, and the bound comes from code none of today's lanes touched.
- The journal's own records are mutually consistent: decision event,
  s2_decision_meta (c_bound 1.43, worst_case 0.9975, reserved_fee 0.0108),
  the quotes row (quantity 1.43, reserved_exposure 0.9975) and the breach
  event all agree. No duplicate, torn, or inconsistent record was found
  on the flagged quote or its decision.
- Venue-side state of the flagged quote: the engine issued its delete in
  the breach second; kill recovery's delete retries now return Kalshi
  HTTP 404 `not_found` (quote note, updated 01:02:27Z), i.e. the venue no
  longer holds the quote. It never executed: journal `executions` is
  empty (0 rows, all time), recovery reports executions_booked 0, and the
  RFQ's first leg tipped at 01:00Z, closing the RFQ. Locally the quote
  remains Q_CANCEL_PENDING with unresolved_exposure 0.9975 (the arm's own
  $0.9975 reservation, held because local reconcile classifies the venue
  404 as `reconcile_ambiguous` rather than terminal evidence). That is a
  bookkeeping residue, not a live position.

## 4. Causation verdicts, tested

- (a) Real state corruption the check correctly caught: REFUTED. The
  venue count is reproduced exactly by the probe-documented derivation;
  the journal is internally consistent; nothing is duplicated or torn.
- (b) Defective / miscalibrated bound: PROVEN. The check's comparison is
  faithful; the bound it compares against misderives the venue's count
  on two independent axes (own price instead of counter price; maker
  coefficient 0.035 instead of the requester taker coefficient the probe
  measured). Either error alone breaks the bound at tonight's price
  (1.41 or 3.14 vs true 3.07); together they produced 1.43.
- (c) Expected transient the bound does not fit (machine-replacement
  replay etc.): REFUTED. The count came from a live venue response to a
  send at 00:23:09Z on a process that had been up since 22:32Z; no
  replacement or restart intervenes in the send path, and the estimator
  code path is identical on every build the arm has run since Dec 30.

## 5. Restart mechanics and risk

What is latched now (all read from the live state dir
`~/workspace/beezy/mak02-participation-s2` and journal meta):

- Journal meta `s2_integrity_halt` = the breach reason; journal meta
  `kill_reason:mak02_participation` = "integrity: ..."; the risk ledger's
  own integrity halt is tripped (s2_risk.sqlite3). The runner process
  (MainPID 4052) never exited; it is in `killed_recovery` mode, writing
  runner_status.json with killed: true and sweeping the one
  cancel_pending quote.
- Clearing is manual by construction: `S2Engine.clear_integrity_halt(operator, reason)`
  requires a named operator and journals an `s2_integrity_halt_cleared`
  event ("Explicit operator clearance... never automatic"), and
  `Journal.reset_kill()` ("Manual reset only. Nothing in the engine
  calls this on its own"). Nothing in the guard or cron clears either.
- On any start, s2_runner's pre-arm check refuses to arm while killed or
  integrity-halted and stays in killed-recovery. Startup reconciliation
  on a cleared start would face exactly one item: the cancel_pending
  quote above, whose venue state already reads 404.

Risk if cleared as-is, without the fix: the arm re-arms and will send
again, and the same breach recurs with near-certainty on the next
target-cost quote (any NO price above 0.50 against a percentage-schedule
requester; S2's bands live at 0.603-0.97). Each recurrence places a real
quote at the venue-derived count before the read-back deletes it, and
the probe proved the executed count equals the read-back count exactly
if acceptance lands inside that window. The maker's true worst case is
count x own bid, which the misderived bound does not cap: at tonight's
price it was $2.1413 (safe), but the same $1 target at NO 0.90 derives
~9.17 contracts for a ~$8.25 worst case, over the $5 canary bound, and a
$25-target RFQ at NO 0.90 derives a worst case near $206 against the
$25 frozen per-quote cap, with the breach only detected after the send.
The read-back + delete limits the exposure window; it does not prevent
the over-cap quote from existing at the venue.

## 6. Verdict and the named fix

**Verdict (ii): clear only after the estimator fix below. Do not clear
as-is.** The state is clean and the venue side is settled; the only
defect is the planning bound, and it is deterministic, not transient.

The fix (specified, not made; code lane, Luc's call to dispatch):

- File: `s2_risk.py`, `venue_derived_count` / `bound_contracts`
  (call site `s2_decide.py:450`). Derive the planning count on the
  counter price `1 - no_price` instead of `no_price`.
- Fee-inclusive branch: the bound must cover every requester schedule
  the probe observed, so take the max of the percentage form at the
  taker coefficient 0.07, `trunc2(T / ((1-p) + 0.07*(1-p)*p))`, and the
  flat form `trunc2(T / ((1-p) + 0.01))`. (Tonight: max(3.07, 3.12) =
  3.12.) The estimator's own 0.035 maker coefficient stays where it
  belongs: maker fee and reserve prediction, not the venue count.
- Excludes-fees branch: `trunc2(T / (1-p))` (tonight's shape would have
  been 3.22), replacing `trunc2(T / p)`.
- Acceptable simpler alternative with probe backing: restore Neon's
  original planning bound `ceil(T / (1 - no_bid))`, which the probe
  recorded was never breached in any cell (tonight: 4). Either way the
  post-send read-back stays the authority and the worst-case cap test
  on the read-back count (rb_wc vs per_quote_cap, already in the check)
  stays the money gate.
- Tests: unit cells reproducing tonight exactly (T=1.0, p=0.69 ->
  bound >= 3.12; a 3.07 read-back verifies, no breach, no halt), the
  probe's Q1 requester-seat cells (21.39 / 10.69 / 54.66 fits) and
  maker-seat cells re-derived on the corrected basis, the excludes-fees
  siblings (11.11 / 55.55 on the counter basis), and a regression test
  that a read-back whose worst case exceeds the cap still deletes and
  halts (cap enforcement must not weaken with the wider bound).

After the fix: clear both latches via the operator path (named operator,
reason recorded), restart through the guard, and let startup reconcile
the single cancel_pending residue; its venue 404 is already the
terminal fact recovery keeps re-reading.
