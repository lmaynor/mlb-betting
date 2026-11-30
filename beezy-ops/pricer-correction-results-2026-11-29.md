# Pricer Correction Results — Kill Screen, Not Validation (Nov 29, 2026)

## Headline verdict

**SCREEN ONLY — the re-scoped package FAILS the Gate 2 screen on today's tape.** Inside the hard scope ceiling (2 to 4 legs, 0 unpriced legs, bar NO at or below 88c), only 96 of the 1,043 tape executions remain. On those 96, quoting 1c plus fees under our own leg-book fair would have been at or below the executed print 93.8% of the time (win-rate bar: pass), but our fair sits a median of **2.51c BELOW** the executed print, where the screen requires it to sit **1.5c to 3.0c ABOVE**. In plain words: even in the safest slice of the combo flow, the market still clears richer than our fair, so fills at fair-minus-a-cent would be fills the market's own pricing says are underpriced. The ceiling shrinks the problem (the out-of-scope median gap is −7.78c) but does not fix it. What could legitimately move the fair up is per-leg calibration against independent truth, and that join is not feasible on the data on hand (section 3). Nothing here is a validation: one 24-hour window at a 4.14% follow-up attach rate cannot satisfy the multi-day gates regardless of the screen result.

## 1. What changed mid-lane (RUL-20261129, fourth follow-up)

This lane first built the originally briefed prototype: a per-leg shrinkage exponent plus a leg-count/same-game haircut, fitted by least squares to the 1,043 tape executions (train/validation split by combo ticker), which produced corrected fairs landing within ~1c of the execution prints on held-out rows. **That component was scrapped on Neon's ruling before any use, and its fitted parameter files were deleted.** The ruling: fitting fair value to competitor prints and then measuring margin against that fitted fair is circular — it proves only that we can bid high enough to get filled, not that the fills are +EV — and the split itself was structurally broken (565 of 1,043 executions are two extreme NBA tickers; the whole sample is one day). No fair-value parameter in the surviving prototype is fitted to Kalshi combo prints. The surviving code is `corrected_pricer.py` (scope ceiling + the pricer's own fair + the >3c breaker + the Gate-2-form quote) and `kill_screen.py`; the scrapped fit is kept, bannered, as `fit_backtest.SCRAPPED.py` for provenance only. Tape data is used in the surviving package only as a guardrail (the circuit breaker) and as the kill screen's print population, both allowed uses.

## 2. Kill screen results (Gate 2 bars, in-scope population)

Fair used throughout: the pricer's own leg-book + copula fair, recovered exactly from the fire records (fair NO = 1 − p_yes_cons; the bar price is that fair minus the demanded edge and fee reserve, median gap +6.65c at the 6c edge cap, verified across all 1,043 rows). Quote graded: fair NO − fee − 1.0c, fee recovered per row from pricer accounting (median 0.55c in scope). A "win" means the quote is at or below the first captured trade print on the same combo market within 300s — print-compatible, an upper bound on fills, not a fill probability (the live test's zero fills at print-compatible asks is the standing proof).

Scope funnel: 1,043 executed fires → 249 with 2–4 legs → 247 with 0 unpriced legs → **96 with bar NO ≤ 88c**.

| Population | n | Win rate (bar ≥20%) | Median (fair NO − exec NO) (bar +1.5c to +3.0c) | Mean | Breaker would refuse |
|---|---|---|---|---|---|
| In-scope, all | 96 | 90 = 93.8% PASS | **−2.51c FAIL** | −2.56c | 23 (24%) |
| In-scope, cross-game | 74 | 71 = 95.9% PASS | **−2.05c FAIL** | −1.68c | 2 (3%) |
| In-scope, same-game (SGP) | 22 | 19 = 86.4% PASS | **−6.89c FAIL** | −5.52c | 21 (95%) |
| Out-of-scope (context) | 947 | 944 = 99.7% | −7.78c FAIL | −5.42c | 634 (67%) |

Reads:

- **Bar A (win rate) passes everywhere and proves little.** Prints sit above a fair-minus-1c quote almost by construction when the fair is below the market; the out-of-scope population "passes" at 99.7% while being the worst merchandise on the tape. Bar B is the binding bar, and it fails on every cut.
- **Cross-game is the least-bad slice** (median −2.05c, breaker quiet at 3%): the residual bias there is a couple of cents, the size a genuine leg calibration could plausibly explain or not. Same-game inside the ceiling is still bad (−6.89c) and the breaker refuses 95% of it, which is the breaker doing its job: on SGP rows the model and the market disagree by more than 3c nearly always.
- **The ceiling works as a filter, not a fix.** It removes 91% of executions, including both dominant longshot tickers, and cuts the median gap from −7.78c to −2.51c. The remaining −2.5c is the honest size of the problem inside the safest slice.

## 3. Per-leg calibration: not feasible on this data, stated plainly

The non-circular form of component 1 (calibrate leg fairs against the sharp closing panel and realized leg outcomes) could not be run. The tape carries no leg settlement outcomes; the clean-window legs are mostly Nov 29 NFL/NBA games that had not been played when the tape ends (Nov 29 06:58 UTC); and no local dataset joins fire legs to timestamped closing panels by settle key. The BettingPros library holds odds panels but not outcomes, and wiring it to 96 fires' legs by settle key is a build, not a join available in this run. So the fair graded above is the **uncorrected** leg-book fair, and the screen result is a grade of the ceiling plus the uncorrected fair. Gate 3 (closing markout on won fills) is likewise **ungradeable on this data** for the same reason: no timestamped closing leg panel is joined to these fires.

## 4. What this means for the deployment decision

- The structural package (ceiling + breaker) is safe to keep as a **guardrail shape**: it confines any future quoting to 96-of-1,043-style flow and refuses the SGP disagreements almost automatically. It is not, on this screen, a money-making pricer: Gate 2 Bar B fails.
- The next real step is the independent-truth leg calibration (closing panel + realized outcomes joined by settle key), because it is the only correction allowed to move the fair. If calibrated fairs land 1.5–3.0c above prints on a multi-day in-scope sample, the screen can pass honestly; if they land where today's uncorrected fair lands, the combo slice stays dead and the ceiling becomes the permanent answer.
- Do not read the scrapped tape fit's numbers (held-out MAE ~0.8–1.4c) as evidence about anything except the circularity: a fit to prints tracks prints.

## 5. Sources and files

- Data: `~/workspace/beezy/tape-join-work/tape2/` (clean 24h tape, Nov 28 06:58 UTC to Nov 29 06:58 UTC), extracted to `~/workspace/beezy/pricer-correction-work/executions.jsonl` (1,043 executed fires with per-leg probabilities, joint estimates, bar, and first-print price; extraction reconciles exactly with the tape-join memo: 21,356 fires / 2,571 resolved / 1,043 executed).
- Code: `~/workspace/beezy/pricer-correction-work/` — `extract_executions.py`, `corrected_pricer.py`, `kill_screen.py`, `kill_screen_results.json`, `fit_backtest.SCRAPPED.py` (provenance only, do not use).
- Rulings: RUL-20261129 (diagnosis + third follow-up mechanism correction + fourth follow-up re-scope of this lane).
- Limits honored: offline only; no live quoter, pricer, or worktree code modified; nothing deployed. This memo is evidence for Luc's Sunday verdict process, not a deploy recommendation.
