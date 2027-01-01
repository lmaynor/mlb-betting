# Intelligent Alternate-Line Extrapolation: Build and Shadow Grade (OPS-226, Workstream 5 Bucket 1)

Jan 1, 2027. Luc's design, approved by his tap on Jan 1, 2027: fit the extrapolation to each market's own ladder instead of assuming a fixed curve. Built and graded only. NOT wired into the live runner, NOT deployed. Live admission is Neon's Jan 4-6 window under RUL-20261231-s2-improvement-plan.md, and only on this grade.

## Bottom line, in plain words

The fitted method beats the plain one, and the bigger win is not accuracy where both can price, it is that the fitted method knows when to refuse. On the identical 59 legs both methods could price, the fitted method's average error is 1.13c against the plain method's 1.53c, with a tighter tail (worst case 2.43c against 3.33c). But the plain method also priced 34 legs the fitted method refused, and on those legs the plain method's average error was 9.47c with a worst case of 32.40c and 38% of them off by more than 8c. Those are the Dec 31 disasters from the scoping (far totals, moved anchors), and the fitted method's refusal rules catch them. Meanwhile the fitted method priced 375 legs the plain method could not touch at all, at an average error of 1.01c. Total coverage: 434 of 877 candidate legs priced (49.5%) against the plain method's 93 (10.6%), at a fraction of the error. Against Neon's admission bars (|bias| at most 1.5c, MAE at most 2.0c), the fitted method's full served set reads bias -0.11c, MAE 1.02c. The plain method on its own served set reads bias -2.31c, MAE 4.43c: it fails the bars it would have to clear.

## What was built

New module `ev/ladder_extrapolation.py` (branch beezy-ops/ops-226-alt-extrapolation, commit fb8d699, on the live 9947524 tip; new files only, no existing file modified, nothing wired in). Approximation class name: **ladder-fitted rung derivation**.

Method: at derivation time, take the market's own ladder (the strikes the books post around the main line, with consensus prices and print ages). Convert each rung price p at strike x to z = Phi^-1(1 - p); under any distribution of the fitted family, z is a smooth function of x. Fit by weighted least squares (weights: delta-method inverse variance phi(z)^2 / (p(1-p)), times a recency factor exp(-age/900s)):

- Linear in x: a Normal distribution whose mu and sigma come from this market's ladder, not from a league table.
- Quadratic in x: a local skew form, P(X > x) = 1 - Phi(a + bx + cx^2), selected only when it cuts weighted SSE by at least 20%, the quadratic coefficient clears |t| >= 2, and the implied density stays positive across the ladder span and at the target strike.
- One robust pass per form: if a single rung's residual exceeds 2.5x the fit RMSE, it is dropped and the fit redone once (a stale pre-move rung is exactly such an outlier).

Code by agy under brief AGY-BRIEF-OPS226-ALT-EXTRAPOLATION.md, diff-reviewed line by line; the range caps (below) were added in review with their own tests. 14 unit tests, all green, including synthetic Normal recovery, synthetic skew selection, and every refusal path.

## Refusal rules (hard, all in the module)

- **Too few rungs / stale ladder:** fewer than 4 usable rungs (6 for the skew form), or rungs surviving the 1,800s age window too few. On this sample this is the largest refusal class (278 + 38), and most of it is journal-index sparsity, not market reality (see Limits).
- **Moved anchor:** the main line's own print at derivation time, or the fitted fair at the main strike, outside [0.35, 0.65] refuses. This is the scoping's disqualifying case (median error 27.8c) carried into the fitted class.
- **Fit residual:** final weighted probit RMSE above 0.10 refuses. This is the gate that does the measured protective work: under the pre-calibration 0.30 gate, served rows with final RMSE in (0.10, 0.30] carried MAE of 8.9c to 9.6c and every one of the (0.20, 0.30] rows missed by more than 8c; at RMSE at most 0.05 (n=425 under the loose gate) MAE was 0.93c with zero misses over 8c. The threshold sits at the measured cliff, not at a round guess.
- **Beyond graded range:** the target strike farther than 1.5 fitted sd from the main strike (totals) or 1.0 fitted sd (spreads, set by the caller), or more than 1.0 fitted sd beyond the ladder's own strike span, refuses. The distance caps are the range this grade proves (below); the span cap is a conservative bound, not a measured break point: outside-span rows that passed the residual gate were accurate (n=132, MAE 1.32c, worst 7.99c), so the cap is kept as the boundary of the proven range, stated as such.
- **Non-monotone / implausible sigma / singular fit:** refuse (fitted sigma outside [3, 45] points refuses).

Frozen configuration (the module's defaults): age window 1,800s; min rungs 4 / 6; residual gate 0.10; recency tau 900s (measured better than none: MAE 1.04c vs 1.18c, and better than 300s); anchor band [0.35, 0.65]; skew gain 0.20, t 2.0; robust drop z 2.5; extrapolation cap 1.0 sd; distance cap 1.5 sd (totals) / 1.0 sd (spreads). Calibration was swept on the full sample (residual gate {0.05, 0.075, 0.10, 0.15} x span cap {0.25, 0.5, 1.0, none} x window {900, 1800}) under a pre-stated selection rule (maximize coverage subject to the Neon bars overall and in every populated band cell, and at most 1% of serves missing by >8c), then frozen; the split-half check below is a stability check on that frozen choice, not a fresh holdout, and is labeled as such.

## The grade

Population and method: the FV-gap scoping's A2 candidates, all 877 alternate spread/total leg instances from Dec 31 FV_MISSING baskets that printed later that night (the unit is the leg instance; the same strike demanded by several baskets counts several times, as in the scoping). Contemporaneous method, extended: at t2, the demanded strike's first print at least 60s after its basket, derive from the rest of the market's ladder as the journal index held it just before t2 (nearest print per other strike; the demanded ticker never enters its own ladder), and score derived minus the t2 print. Control: the scoping's plain method replicated exactly (night-identified main line, mu fitted to its nearest print within 1,800s, fixed sd 18.0 / 12.0). The fitted method identifies its main line from the night record where that exists (87 of its serves) and from the ladder itself otherwise (347 serves; that subset grades at MAE 1.05c vs 0.91c, so the substitution costs little).

Verification of the grader itself: an independent numpy reimplementation of both fits agrees with the module's price to under 1e-6 on every served case where the robust pass dropped nothing (324 cases, worst disagreement 1.5e-10; the other 110 served cases used a robust drop and are excluded from that comparison by construction). Split-half stability: half A, fitted MAE 1.09c (247 serves) and plain-only disaster MAE 11.45c; half B, fitted MAE 0.94c (187 serves) and plain-only 8.38c. The frozen configuration behaves the same on both halves.

### Headline numbers (full sample, frozen configuration)

| Population | n | Bias | MAE | p95 | Max | Share >8c |
|---|---:|---:|---:|---:|---:|---:|
| Identical sample, fitted | 59 | +0.53c | 1.13c | 2.20c | 2.43c | 0.0% |
| Identical sample, plain | 59 | +0.28c | 1.53c | 3.33c | 3.33c | 0.0% |
| Fitted, all served | 434 | -0.11c | 1.02c | 2.97c | 7.99c | 0.0% |
| Plain, all served | 93 | -2.31c | 4.43c | 27.82c | 32.40c | 14.0% |
| Plain-only (fitted refused), plain errors | 34 | -6.79c | 9.47c | 27.82c | 32.40c | 38.2% |
| Fitted-only (plain could not serve) | 375 | -0.21c | 1.01c | 2.97c | 7.99c | 0.0% |

By form: Normal serves grade MAE 1.14c (n=330); skew serves, where the selection rule fires, grade MAE 0.64c (n=104) — the fitted skew is the most accurate part of the class, which is the direct answer to Luc's premise: the ladder's own shape carries real information the fixed curve misses.

### Errors by market type and distance (fitted serves; distance from the main strike on the shared fixed-sd yardstick, 18 totals / 12 margin)

| Market | Band | n | Bias | MAE | p95 | Clears bars |
|---|---|---:|---:|---:|---:|---|
| Totals | <= 0.5 sd | 141 | -0.32c | 1.13c | 2.97c | yes |
| Totals | 0.5-1.0 sd | 148 | +0.37c | 0.90c | 2.20c | yes |
| Totals | 1.0-1.5 sd | 60 | -0.77c | 1.31c | 2.97c | yes |
| Totals | 1.5-2.0 sd | 11 | -1.49c | 1.49c | 5.28c | not claimed (n=11, bias at the bar) |
| Spreads | <= 0.5 sd | 35 | +0.14c | 0.79c | 1.87c | yes |
| Spreads | 0.5-1.0 sd | 20 | +0.33c | 1.02c | 3.12c | yes |
| Spreads | > 1.0 sd | 0 served | — | — | — | not claimed (cap refuses; sample too thin to prove) |

### Claimed admissible range (what this grade proves)

- **Totals: target strike within 1.5 fitted sd of the main strike.** All three bands to 1.5 clear both bars with n >= 60 per band.
- **Spreads: within 1.0 fitted sd.** Both bands to 1.0 clear; beyond 1.0 the Dec 31 sample is too thin to prove anything (the plain method's 1.0 sd spread claim from the scoping stands as the boundary).
- Both only under the full refusal stack above (ladder depth, age window, residual gate, anchor band, span cap). The range is a property of the stack, not of the fit alone: with the residual gate loosened to 0.30, the same fits produced 25c errors.

### Witness divergence guard

Where a witness exists for a derived leg, the live design (per the ruling) abstains/flags above 8c divergence. In this grade the witness is the demanded strike's own contemporaneous tape print, so the divergence distribution is the error distribution: **0 of 434 fitted serves (0.0%) would have tripped the 8c guard; the worst divergence observed was 7.99c.** The plain method trips it on 14.0% of its serves. (At decision time in live operation the witness will usually be a neighboring-strike bracket or a second source rather than the strike's own print; the guard's trip rate there is a live-shadow measurement, listed below.)

### Cost per leg

Warmed benchmark on 300 real Dec 31 ladders: mean 0.38 ms, p50 0.10 ms, p95 0.47 ms per derivation. (The plain derivation measured 0.0003 ms in the scoping; the fit is roughly a thousand times that and still three orders of magnitude inside the ~29s median venue lifetime and the ~100 ms per item the intake path already spends.) No precompute is needed; the fit runs on the tape state the runner already holds. One cold-process call measured 64.6 ms (first-call warm-up on the largest ladder); p95 is the operative figure.

### Worked case (for the record)

KXNBATOTAL-26DEC31MIAOKC-213 (over 212.5), t2 = the strike's first print after its basket: tape 0.7832, fitted 0.7815, error -0.17c, skew form, 7 rungs used (an eighth rung at 224.5 was 16,618s old and age-excluded): strikes 202.5 / 210.5 / 216.5 / 218.5 / 220.5 / 226.5 / 228.5 at prices 0.9208 / 0.8148 / 0.6974 / 0.6656 / 0.6341 / 0.4950 / 0.4466.

## Limits, stated plainly

- **Dec 31 only.** The Jan 1 slate had not been played when this grade ran (the journal ends Jan 1, 06:03Z), so the requested two-slate expansion was not possible; the grade is one slate, 877 candidate instances across 28 market groups. A second slate is the cheapest confidence this class can still buy.
- **The journal index understates the live ladder.** The index samples the tape at decision times; at the 1,800s window the median candidate market shows 5 usable rungs, and 316 of the 443 refusals are ladder-stale (278) or too-few-rungs (38) on index sparsity. On the live tape the ladder is continuous, so live coverage should exceed 49.5% and simultaneity should be better than this grade assumes. That is an expectation with a mechanism, not a measurement.
- **The grade's witness is the strike's own later print.** It proves the derivation reproduces the market's own ladder pricing at the moment the strike appears. It does not prove the price was takeable, fillable, or right against settlement; that is what the Jan 20 markout read is for, after fills exist.
- **Team totals (scoping bucket A3) are untouched.** This class covers alternate spread/total strikes only; the team-total construction still has no verified dispersion on record.

## What remains before it could serve live

1. Neon's admission call in the Jan 4-6 window, on this grade (the ruling's Bucket 1 bar: |bias| <= 1.5c and MAE <= 2.0c within the claimed range — met for totals to 1.5 sd and spreads to 1.0 sd — plus the divergence-bounded witness guard, whose shadow trip rate here is 0.0%).
2. A one-slate live shadow: derive and journal (fv_source = derived_no_witness, with the fit's form, RMSE, and rung count per leg) without quoting, on the live tape. This measures the two things the index grade cannot: real ladder coverage/simultaneity, and the 8c guard's trip rate against live witnesses. It also supplies the second slate.
3. The uncertainty shade for derived prices (the ruling requires a conservative shade when no witness exists): this grade's p95 of 2.97c and max of 7.99c are the evidence base; the shade's size is part of the admission call, not this lane's.
4. Wiring, when admitted: a new leg-source path in S2 calling derive_from_ladder with the per-series distance cap, journaling under the class name, behind the same kill and cap machinery as every other source. No wiring exists today and none was attempted.

## Records

- Code: ev/ladder_extrapolation.py + ev/test_ladder_extrapolation.py, branch beezy-ops/ops-226-alt-extrapolation, commit fb8d699, held in this VM's worktree (~/workspace/mlb-betting-ops226-altex); nothing deployed, and the branch has not been pushed to GitHub — the docs-branch push below is this lane's git record, and the code branch push is part of the admission/wiring step if Neon admits the class.
- Grading harness and rows: ~/workspace/beezy/alt-extrapolation-state/ (grade.py, sweep.py, final_grade.py, grade_rows_frozen.json).
- Registry: step note appended to the OPS-226 row in WORKSTREAMS.md (no new row: this is a step of OPS-226 Workstream 5, and the class name is recorded there and in the module docstring).
- This report pushes to beezy-ops/reference-docs-2026-12-27 (beezy-docs/) via the Git Data API route, read-back verified.
