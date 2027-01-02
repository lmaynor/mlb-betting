# A2 alternate-line extrapolation: live shadow, Jan 1, 2027 slate

## Outcome in plain words

The fitted alternate-line pricer was run live, in shadow, against the funnel's real demand for the whole Jan 1 slate. It does not touch the runner; it only reads, derives, and journals. Three findings matter for the Jan 4-6 admission call:

1. **Accuracy held live.** Every one of the 120 legs the method served later printed on the tape, and the derived prices were close: average error 0.74 cents, worst error 2.92 cents, none over 8 cents. The retained bars (bias within 1.5 cents, average error within 2.0 cents) cleared in every market and distance band that had data, including totals priced 1.0 to 1.5 standard deviations from the main line.
2. **Coverage on truly live demand matched the offline grade, it did not beat it.** Legs the observer processed as they arrived were served 50.6% of the time, against the offline grade's 49.5%. The pooled figure reads higher (56.3%) only because legs re-derived after outages saw deeper ladders. On live ladders the binding limit is the fitted span cap, not stale data: the stale-ladder refusal class that dominated the offline run never occurred live.
3. **The divergence guard had nothing to catch.** 106 of the 120 served legs had an independent witness price at demand time. The derived price never came within 5 cents of the guard's 8-cent trip line (largest divergence 2.88 cents), so the trip rate is 0%, same as offline, but now measured against real witnesses instead of the leg's own later print.

Spreads are the weak spot: only 30.9% of demanded spread legs were served, against 65.2% of totals. Spread refusals concentrate in the moved-anchor rule (the main line repriced between the ladder snapshot and the demand) and in markets with no usable ladder at all.

## What was run

- Module: `ev/ladder_extrapolation.py` at commit fb8d699 (branch beezy-ops/ops-226-alt-extrapolation), unchanged, at its frozen configuration (totals served to 1.5 fitted sd, spreads to 1.0 fitted sd, full refusal stack).
- Harness: a standalone observer in the Lakers pilot pattern (`~/workspace/beezy/alt-shadow-2027-01-01/shadow.py`), read-only against the live BestBook tape and the runner's journal and funnel stores, journaling only in its own directory. Nothing was wired into the S2 runner; nothing was restarted on the runner's side.
- Demand definition, identical to the offline grade: a decision recorded S2_ABSTAIN_FV_MISSING whose funnel basket contains a full-game spread or total leg (series KXNBASPREAD / KXNBATOTAL on the six Jan 1 games) that the production path did not price. A demanded leg whose strike is its market's main line is flagged, not counted as alternate demand; none occurred (0 of 213).
- Window: decisions from 2027-01-01T06:00Z (after the Dec 31 slate window) through the last final (games tipped 22:00Z Jan 1 and 00:30Z Jan 2; last finals about 03:00-03:30Z Jan 2). Finalization at about 04:00Z Jan 2.
- Scoring print: the first production-grade consensus for the demanded strike at least 60 seconds after the basket (the scoping's contemporaneous method), taken from the observer's live tape tracking; backfilled legs (below) were additionally checked against the journal priced index at finalization. All 120 served legs were scored from live tape prints; the journal index was not needed for any served leg.
- Estate conditions: the VM was replaced nine times during the day and the observer restarted eleven times in total (each restart resumes from its on-disk state; nothing already journaled is lost or duplicated). 132 of the 213 captured legs were derived during catch-up after a gap, against ladders minutes to hours fresher than the demand; they are flagged `backfilled` in the journal and reported separately wherever the split matters. The live runner itself stalled after about 02:14Z Jan 2; by then all six games had tipped and pre-game demand was complete, so the stall cost this shadow only post-final flow.

## 1. Demand

After-the-fact count from the journal (the complete record, including rows the observer could not capture live):

- 5,529 FV_MISSING decisions touched the six Jan 1 games. Their failing legs are dominated by moneylines and player props, as the FV-gap scoping found on Dec 31.
- Alternate spread/total legs on the six games: **270 leg instances across 165 baskets**. By game (captured legs): SAS@WAS 52, DAL@HOU 43, ORL@DET 40, LAC@TOR 29, BOS@UTA 26, PHI@MIL 23. By series (captured): totals 158, spreads 55.
- The observer captured and derived **213 of the 270 (79%)**. The 57 missed instances were skipped because the basket's funnel row had not yet landed when the observer passed its decision row during catch-up bursts (the observer never revisits a decision row). The misses cluster in the three catch-up windows (the 08:47Z launch backlog and the recoveries after the 12:20Z and 14:35Z replacements) and are a timing artifact of the harness, not a selection on priceability; every measurement below is computed on the 213 captured legs, and the reconciliation is stated here so the demand total is not understated.

## 2. Coverage

Served means the fitted module returned a price under its full refusal stack.

| Population | Demanded | Served | Share |
|---|---|---|---|
| All captured legs | 213 | 120 | 56.3% |
| Processed live (derive lag under 15 min) | 81 | 41 | 50.6% |
| Processed in catch-up (backfilled) | 132 | 79 | 59.8% |
| Totals | 158 | 103 | 65.2% |
| Spreads | 55 | 17 | 30.9% |

The offline grade served 49.5% of its Dec 31 candidates and expected the live figure to run higher because live ladders are continuous. The clean live read is the processed-live row: **50.6%, in line with the grade, not above it.** The pooled 56.3% is lifted by catch-up derivations against deeper ladders (median ladder depth on live flow was 17 usable rungs per demanded market, against the journal index's median of about 5, yet the serve rate barely moved). The binding constraint live is not ladder depth; it is the refusal stack below.

Refusals, 93 of 213, by rule:

| Refusal | Count | Share of refusals | Notes |
|---|---|---|---|
| Beyond fitted span cap (`beyond_range`) | 42 | 45% | All sit beyond 1.5 fixed-yardstick sd; 36 of 42 are totals demanded past the proven 1.5 sd range |
| No ladder at all (`no_rungs_at_all`) | 24 | 26% | The strike's market had no other strike with a two-book consensus |
| Thin ladder (`too_few_rungs`) | 14 | 15% | Fewer than 4 usable rungs (6 for the skew form) |
| Moved anchor (`anchor_moved`) | 13 | 14% | All 13 are spreads; the ladder's main line repriced outside [0.35, 0.65] at demand time |
| Fit-residual gate (`fit_residual_high`) | 0 | 0% | Never fired live |
| Stale / non-simultaneous ladder (`ladder_stale`) | 0 | 0% | Never fired live; this was the largest offline refusal class and is confirmed as a journal-index artifact |

By distance band (fitted sd for served legs; the fixed yardstick, totals 18 points / spreads 12 points, for refused legs that never produced a fit): served legs split 46 at 0.5 sd or less, 24 at 0.5-1.0, 46 at 1.0-1.5, and 4 beyond 1.5 (skew-form serves whose effective distance reads past the cap on the anchor-to-target slope; the module's own span check, which uses the local slope between bracketing prints, passed them). Refused legs with a measurable distance split 9 / 12 / 6 / 42 across the same bands, plus the 24 no-ladder legs with no measurable distance.

Served forms: normal 61, skew 59.

## 3. Accuracy on live prints

All 120 served legs later printed (100% scoring rate; 83 of the 93 refused legs also printed eventually, so refusals were the stack's choice, not the tape's absence). Error is derived price minus the later print, in cents.

| Cell | n | Bias | MAE | p95 | Max |
|---|---|---|---|---|---|
| All served | 120 | -0.22c | 0.74c | 2.41c | 2.92c |
| Totals | 103 | -0.24c | 0.77c | 2.41c | 2.92c |
| Spreads | 17 | -0.10c | 0.55c | 1.93c | 1.93c |
| Totals, 0.5 sd or less | 34 | +0.33c | 0.59c | 1.65c | 1.65c |
| Totals, 0.5-1.0 sd | 19 | -0.26c | 0.36c | 1.11c | 1.11c |
| Totals, 1.0-1.5 sd | 46 | -0.72c | 1.06c | 2.56c | 2.92c |
| Totals, beyond 1.5 sd (skew) | 4 | +0.64c | 0.85c | 1.31c | 1.31c |
| Spreads, 0.5 sd or less | 12 | -0.37c | 0.56c | 1.93c | 1.93c |
| Spreads, 0.5-1.0 sd | 5 | +0.53c | 0.53c | 0.78c | 0.78c |
| Spreads beyond 1.0 sd | 0 | (cap binds; no serves) | | | |
| Processed live only | 41 | -0.20c | 0.74c | 2.41c | 2.42c |
| Catch-up (backfilled) only | 79 | -0.22c | 0.74c | 2.56c | 2.92c |
| Normal form | 61 | -0.35c | 0.80c | 2.40c | 2.42c |
| Skew form | 59 | -0.08c | 0.67c | 2.56c | 2.92c |

Against the retained bars (|bias| at most 1.5c, MAE at most 2.0c): **every populated cell clears both bars**, and the share of legs with error over 8 cents is 0.0% (offline: 0.0% on 434). The live and catch-up subsets score identically (MAE 0.74c both), so the VM-replacement gaps did not contaminate the accuracy read. The 1.0-1.5 sd totals band, the outer edge of the claimed admissible range, is the weakest cell and still clears with room (bias -0.72c, MAE 1.06c on 46 legs, against the offline grade's 1.13c MAE on its 59-leg identical sample).

## 4. Witness-divergence guard

Where an independent witness for the derived leg existed at demand time (the strike's own sub-threshold consensus in 49 cases, a single valid book pair in 51, bracketing-rung interpolation in 6), the guard compares the derived price against it and trips past 8 cents.

- Witnessed served legs: 106 of 120. **Trips: 0. Trip rate 0.0%.** Largest observed divergence: 2.88 cents.
- The tripped-subset question is therefore empty on this slate: there were no trips to grade. On the 106 witnessed legs that did score, the witness itself sat slightly closer to the later print than the derived value (witness MAE 0.44c vs derived 0.60c on that subset); both are far inside any plausible trip line. The guard neither caught an error nor blocked a good price on Jan 1; its live value is unproven in the catching direction because the fitted prices never diverged enough to test it. Offline this number was 0.0% by construction (the witness was the leg's own later print); live it is a measurement.

## 5. Cost

Per-leg derivation latency on live ladders (189 derivations; the 24 no-ladder refusals never reach the fit): **mean 2.14 ms, p50 0.61 ms, p95 6.93 ms, max 62.5 ms.** The offline grade measured mean 0.38 ms. The live figure does not reproduce the offline one: live ladders are deeper (median 17 rungs vs about 5) and the box was loaded all day (nine VM replacements, load average 4-6 during the slate). At 2 ms mean the cost remains roughly four orders of magnitude inside the funnel's decision budget, so the difference is a reporting correction, not a blocker.

## What the Jan 4-6 admission call now has that the offline grade did not give it

1. **A live coverage number, split honestly.** Processed-live coverage is 50.6%, totals 65.2%, spreads 30.9%. The grade's expectation that live coverage would beat its 49.5% because live ladders are continuous is not borne out for legs processed in real time; ladder depth was not the binding constraint. Any admission math should use the live split, and any spread admission should reckon with the moved-anchor refusal class, which does not exist in the offline data.
2. **Accuracy on contemporaneous live prints at slate scale.** 120 of 120 served legs scored, bars cleared in every populated cell, worst single error 2.92 cents. The grade's accuracy rested on the sparse journal index (877 candidates, 434 served, prints recovered after the fact); this run's prints were observed as they happened, and the live-only and catch-up subsets agree to the second decimal.
3. **A guard measurement against independent witnesses.** Offline the trip rate was 0% by construction. Live, against single-book and sub-threshold witnesses that production itself could not use, the trip rate is 0% with a maximum divergence of 2.88 cents. The call can now treat the 8-cent guard as untested-in-anger rather than validated: it has never seen a divergence worth catching, in either dataset.
4. **The live refusal mix.** The distance cap (42) and missing ladders (24) bind live; the residual gate and the stale-ladder rule (0 and 0) do not. The offline run's largest refusal class, stale/non-simultaneous ladders, is confirmed as an artifact of the journal index. If coverage is to be raised, the lever the live data points at is the span cap on totals, which is a risk decision about the proven range, not a data-quality fix.
5. **Live cost.** 2.14 ms mean under real load, replacing the 0.38 ms offline figure.
6. **Demand truth for a six-game slate.** 270 alternate-leg instances (213 captured) against 5,529 FV_MISSING decisions touching the slate: A2 remains a small slice of the missing-FV problem (about 2% of failing legs), which keeps the scoping's basket-recovery math as the right frame for what admission is worth.

## Caveats

- 57 of 270 demand instances were not captured live (funnel-row timing during catch-up bursts; section 1). Coverage and accuracy are computed on the captured 213; the misses are not selected on priceability, but the demand total should be quoted as 270.
- 132 captured legs were derived against ladders fresher than their demand time (catch-up after VM replacements). Their coverage reads high (59.8% vs 50.6% live) for that reason; their accuracy does not differ from the live subset.
- One slate, six games, a light Friday. The Dec 31 grade's sample was larger; the two agree where they overlap.
- The four totals serves recorded beyond 1.5 fitted sd are skew-form serves measured on the anchor-to-target slope; the module's own span check passed them on its local-slope basis. If the admission call wants a hard 1.5 sd ceiling on the recorded basis, that is a one-line tightening, and it would have refused 4 of 120 serves (scored MAE 0.85c, so no accuracy harm either way on this slate).

## Records

- Journal: `~/workspace/beezy/alt-shadow-2027-01-01/shadow.jsonl` (213 demand rows, 203 print records, 10 no-print close-outs, observer and finalize markers), with `shadow.py`, `finalize.py`, and `summary.json` beside it.
- Module under test: `ev/ladder_extrapolation.py`, commit fb8d699, branch beezy-ops/ops-226-alt-extrapolation.
- Predecessors: `ALT-EXTRAPOLATION-GRADE-2027-01-01.md` (offline grade), `FV-GAP-SCOPING-2027-01-01.md` (demand scoping).
