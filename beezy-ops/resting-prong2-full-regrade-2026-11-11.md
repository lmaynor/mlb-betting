# Prong 2 full-coverage re-grade — COMPLETE: KILL (lower-bound prong), on a ~breakeven point estimate

**Verdict in Argon's mapping: KILL.** Full coverage (all 269 admitted tickers) grades n=49 fills at **+0.81c one-way / +0.25c roundtrip** — the mean prong of the kill rule does NOT fire, and the initial subset's −11.70c headline does not survive full coverage. The kill fires on the **lower-bound prong**: both 95% lower bounds (−13.91c / −14.46c) are far below the −2.0c kill line. PASS fails on every prong. The incremental 251 tickers grade **+13.84c** against the audit-selected 18's **−11.70c**: the selection bias suspected in the initial grade is confirmed in direction and size.

Date: 2026-11-11 (fetch 19:33–19:41 UTC, simulator run immediately after; retry authorized after the first attempt's 429 stop at 19:01 UTC). Measurement only. No PR changes, no merges, no deploys, no GCP changes, no orders, no credentials. The simulator (PR #226) was run **unchanged**; the only edits anywhere were pacing sleeps (0.12s → 1.2s between tickers, 0.1s → 1.0s between pages) in the scratch fetch script.

## Method and provenance

- Fetch: `~/workspace/argon-evidence/resting_sim/fetch_full_tapes.py`, Kalshi public trades endpoint, declared UA, pacing as above. Result: **269 of 269 tickers fetched, all status ok, 435 trades total, zero errors, no 429.** Output: `resting_sim/full_tapes.json` (166,557 bytes). The original audit tape file is untouched (555,411 bytes, mtime 2026-11-10 21:46 UTC, verified before and after).
- Simulator: `scripts/kalshi_resting_replay.py` from the PR #226 worktree, `--tapes resting_sim/full_tapes.json`, fresh out-dir `~/workspace/argon-evidence/resting_sim_full/`. (It requires the `--storage-module ~/workspace/argon-evidence/rest_storage.py` GCS shim, as the initial run did; without it the store build dies on this VM's missing `google` module. The shim is the runner's own documented option, not a code change.) Same corpus as the initial run and Candidate 1: 207,868 combos → 42,419 priced records → 269 admitted.
- Analysis: `~/workspace/argon-evidence/resting_sim/analyze_regrade.py` (pre-written), grading subsets with the simulator's own `grade_fills`. Full output saved at `resting_sim/regrade_analysis.json`.
- Cross-checks, all clean: admitted sets identical across runs (269 = 18 + 251); **zero admission mismatches** (no_bid, tier, edge_class, p_true identical for every ticker); **zero overlap tape diffs** (the freshly fetched tapes for the 18 audit tickers match the audit tapes exactly on time and price); the 18 graded inside the new run reproduce the initial grade to the digit (−11.70c / −12.16c, pickoff +18.3pp, n=25, 6 days). Pipeline parity holds; every difference below is coverage, not computation.

## Tape coverage (of 269 admitted tickers)

| Measure | Result |
|---|---|
| Tapes returned | **269** (all non-empty) |
| Tickers with any trades | 269 |
| Tickers with any post-creation trades | 269 |
| Tickers with trades after the +600s posting boundary | **135** |
| Total trades across all tapes | 435 |
| Tickers producing fills | 24 |

## Re-graded Prong 2 result (full coverage)

| Metric | Full coverage (269 tickers) |
|---|---|
| Fills | **n = 49**, 24 tickers, **9 cluster days** (Oct 16, 18, 21, 23, 25, 27, 30, 31, Nov 1) |
| One-way mean net P&L | **+0.81c** (day-weighted +0.33c, 95% CI [−13.91, +18.48]) |
| Roundtrip mean net P&L | **+0.25c** (day-weighted −0.34c, 95% CI [−14.46, +17.83]) |
| Pickoff ratio | **+6.71pp** |
| Verdict | **KILL** (lower-bound prong) |

Against Argon's thresholds, prong by prong:

- **PASS: fails all five.** One-way +0.81c < +3.50c; roundtrip +0.25c < +2.50c; lower bounds −13.91c / −14.46c < +0.50c; n = 49 < 50; pickoff +6.71pp > +2.0pp.
- **KILL: fires on one of two prongs.** Mean ≤ 0.0c: NO (both means marginally positive). Lower bound < −2.0c: **YES**, under both fee treatments, by a wide margin.

Fills by tier: Tier 1: 42, long-k escape hatch: 7, **Tier 2: 0** (zero saves-anchored admissions, as in the initial run). By edge class: cross-game 33, SGP different-player 16.

One structural note: n = 49 is one fill short of the n ≥ 50 basis Argon's thresholds were written for, and at this variance the lower bound could not have cleared even the kill line, let alone the pass bar, at any plausible n from this corpus. The binding constraint on the verdict is variance, not the point estimate.

## Comparison vs the initial subset grade

| Metric | Initial subset (18 of 269) | Full coverage (269) |
|---|---|---|
| Fills / days | 25 / 6 | 49 / 9 |
| One-way | −11.70c [−50.89, +10.11] | +0.81c [−13.91, +18.48] |
| Roundtrip | −12.16c [−51.55, +9.68] | +0.25c [−14.46, +17.83] |
| Pickoff | +18.3pp | +6.71pp |
| Verdict | KILL (mean prong) | KILL (lower-bound prong) |

Full coverage moved the point estimates by roughly +12.5c under both fee treatments and cut the pickoff ratio by two-thirds. The seat's full-coverage point estimate is approximately breakeven, not the subset's −11.70c. The verdict label is unchanged, but its basis is entirely different: mean-negative on a selected subset then, lower-bound-negative on a ~zero mean at full coverage now.

## Selection-bias check: the incremental 251 tickers

| Metric | Audit-selected 18 | Incremental 251 |
|---|---|---|
| Fills / days | 25 / 6 | **24 / 6** |
| One-way | −11.70c (dw −13.07c) [−50.89, +10.11] | **+13.84c** (dw +5.05c) [−8.73, +36.26] |
| Roundtrip | −12.16c (dw −13.58) [−51.55, +9.68] | **+13.17c** (dw +4.27c) [−9.47, +35.40] |
| Pickoff | +18.3pp | **−5.37pp** |

The incremental population grades opposite in sign to the audit-selected subset on every metric. That is the expected fingerprint of the selection: the audit's 18 were covered precisely because they sat on would-fill tickers, so the initial grade measured the adversely selected tail of the admitted set, not the set. Its −11.70c should not be quoted as the seat's grade. The honest caveats cut the other way too: the incremental subset's own interval spans zero (and its lower bound would trip the kill mapping's LB prong on its own), and neither subset alone is statistically distinguishable from zero. Pooled at full coverage, the estimate is +0.81c with an interval that covers both meaningful profit and meaningful loss.

## What this means for the Nov 15 judgment

- The escalation gate to Luc for the production key is **not passed**: Argon's pass bar requires net ≥ +3.50c / +2.50c with a +0.50c lower bound at n ≥ 50 and pickoff ≤ +2.0pp; the full-coverage grade is nowhere near any of those.
- Argon's kill rule as written **does trigger** (lower bound < −2.0c), which per his pre-registration kills the Kalshi MVE resting seat permanently and reallocates maker engineering to Novig. That is now a judgment on a full-coverage grade, not on the underpowered subset — the caveat that kept the question open is resolved.
- What the full grade does NOT support is the stronger claim that the seat loses money on average: its point estimate is ~breakeven, and the incremental population grades positive. If the seat is killed on Nov 15, the accurate reason is "cannot demonstrate a positive lower bound at any attainable sample," not "measured negative."

## First attempt (for the record)

The first run of this re-grade (2026-11-11 19:01 UTC) stopped on a Kalshi HTTP 429 on its first request and produced no grade, per the stop rule. This retry, ~30 minutes later with slower pacing, completed all 269 fetches with no rate limiting. No cause for the earlier 429 is established beyond it being transient at that timescale.
