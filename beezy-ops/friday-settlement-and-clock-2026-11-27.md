# Friday verification — segment-2 24h clock + Nov 26 settlement grading (2026-11-27)

Two read-only jobs against the banked tape (gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-26 and 2026-11-27) and Kalshi market results. Method follows ~/workspace/beezy/rfq-24h-verdict/VERDICT.md for the clock and ~/workspace/beezy/rfq-overnight-analysis-2026-11-26.md + ~/workspace/beezy/rfq-filter-spec-ratified-2026-11-26.md for the grading.

## Headlines

1. **Segment-2 24h clock: FAIL.** The tape never broke for more than 60 seconds during the run's first 23 hours 40 minutes, and coverage and schema are perfect — but the run restarted 19 minutes before its 24 hours completed, banking then degraded into two silences over the 60-second limit plus a silent final 5 minutes 22 seconds of the window, and the run's own chunk sequence has 11 unrecovered missing chunks (about 3.2 minutes of flow absent, not delayed) from an every-20-chunks artifact in the early hours of Nov 27.
2. **Settlement grading: the prices held up; the ≥99% resulted check did not.** Of the legs on Nov 26 games, 97.80% carry a yes/no result — below the pre-registered 99% bar, entirely because 31 alternate-rung markets (504 leg instances) finalized with Kalshi result "scalar" instead of yes/no. The fully settled cohort is large (3,141 primary fires, N_eff 2,928.5) and its realized edge clears both bars: **ē_taper +12.69c pooled and NFL** against bars of +4.0c / +6.0c. Tier A settles at +6.85c realized, independently clearing the +6.0c guard; Tier B settles at +17.94c, so Tier B's settlement calibration against Tier A is strongly non-negative.

---

## Job 1 — Segment-2 24h clock verification

Window judged: **2026-11-26T14:50:52.230Z → 2026-11-27T14:50:52.230Z**, banked tape only, top-level chunks (7,521 chunk files across the two day-prefixes; nested duplicate prefixes audited separately below). Zero parse errors in the window; `tape_schema` = 2 on every record scanned (279,723 records across both full day-prefixes, no exceptions).

### What the tape actually contains

Exactly three run headers exist in the two prefixes. Two fall in the window:

| Run | Header (UTC) | git | config hash | Book build |
|---|---|---|---|---|
| Segment 2 (run A) | 2026-11-26T14:50:52.230Z | dc41919 | 7312d4d4… | be14d00b1cfe3158 |
| Restart (run B) | 2026-11-27T14:31:44.990Z | dc41919 | 7312d4d4… (identical) | 8b8f2b197304990a |

Run B is the **same build and same configuration** as segment 2 — a process restart 19m08s before the 24h completed, not a deploy. Run A's last banked record is 14:30:51.758Z; run B's header is 14:31:44.990Z — a 53.2-second gap across the restart, under the 60-second limit.

Window totals (both runs): **200,398 records** — 100,199 RFQ + 100,197 followup + 2 run headers.

- Run A: 199,824 records (99,905 RFQ), chunks seq 1–5281 (5,270 top-level files; 11 seqs missing, below). Reconciliation exact: 99,905 = DENOMINATOR 62,666 + EX_PREVIEW_10 28,564 + EX_EXCLUDED_SERIES 8,675; and 62,666 = ADMITTED_FIRE 3,554 + FIRE_BOUNDED_OVER_CAP 1,379 + DENOM_NOT_FIRED 57,733.
- Run B (in-window portion): 574 records (294 RFQ), chunks seq 1–35, sequence complete.

### Coverage and schema — clean

- `primary_class` present on **100%** of RFQs in the window (99,905/99,905 run A; 294/294 run B).
- `leg_quotes` present on **100%** of RFQs (non-empty on 98,543 of 100,199, 98.3% — the empty remainder are records whose legs carried no Kalshi quote at intake).
- Schema uniform (tape_schema 2 everywhere), zero parse errors, reconciliation exact (above).

### Why it fails

**(1) Two banking silences over the 60-second limit after the restart, and a silent window tail.** Record-level scan of the whole window (all files combined) finds exactly two gaps over 60s, both inside run B's span:

- **213.4s** — 2026-11-27T14:35:18Z → 14:38:51Z
- **308.2s** — 2026-11-27T14:39:31Z → 14:44:39Z

plus a 44.7s gap at 14:33:51Z → 14:34:35Z. The last record banked inside the window is at **14:45:30Z**; the next banked record anywhere is at 14:53:59Z, so the window's final **5m22s contains no records at all** (that silence runs 8m29s, straddling the window end). Run B banked sparsely throughout its in-window life (294 RFQs in 19 minutes against run A's ~4,250/hour in the preceding hour) — the restarted process was not holding the stream. There is no exchange-inactivity or maintenance record in the tape (record kinds are only run / rfq / followup), and flow resumes at full shape afterward, so the maintenance exemption does not apply. Under the same standard that failed segment 1, these are breaks.

**(2) Eleven unrecovered missing chunks in run A.** Run A's top-level sequence is missing seqs **2576, 2596, 2616, 2636, 2656, 2676, 2696, 2716, 2736, 2756, 2776** — every 20th chunk from 02:21Z to 03:16Z on Nov 27. Each missing chunk is a hole of absent flow between its neighbors' records:

02:21:03→02:21:26 (23.1s), 02:26:47→02:27:04 (17.3s), 02:32:24→02:32:43 (19.0s), 02:37:50→02:38:12 (21.4s), 02:43:26→02:43:42 (15.2s), 02:48:54→02:49:10 (16.0s), 02:54:29→02:54:44 (15.4s), 03:00:02→03:00:18 (16.0s), 03:05:30→03:05:45 (15.2s), 03:10:51→03:11:07 (15.5s), 03:16:21→03:16:39 (17.9s) — ≈191.9s total.

Alongside them sit 11 nested prefixes named for the missing chunks (e.g. `2026-11-27/022126_02576.jsonl/`), holding 8,765 duplicate records copied from the neighboring chunks (seqs 2557–2575 and equivalents). None of those copies fall inside the holes: the missing slices are **absent, not misfiled**. Each hole is under the 60-second break limit on its own, but the ratified spec (§7.3) flags any interval with unrecovered sequence loss as non-reconciling, and the sequence here is not complete. (The first verdict noted these nested copies as a minor anomaly and reported segment 2's sequence as unbroken; a strict seq-by-seq audit does not sustain that — the 11 chunks are not in the bucket in any form.)

**(3) The run never completed 24 hours.** Segment 2 as a run ends at 14:30:51Z, 23h40m59s after its header. The same-build restart covers the clock window's remainder on paper, but it is a new run with a reset sequence, and its banking is exactly where the >60s breaks occur.

### Verdict

**FAIL** for segment 2's 24h. The failure is concentrated in the final 19 minutes (restart + degraded banking) plus the 11-chunk sequence loss at 02:21–03:16Z. Everything else about the run — 23h40m of continuous cadence with no gap over 60s, exact reconciliation, full field coverage, uniform schema — was clean. A clean 24h for this build still has not been banked; the clock restarts from the next run header (run B, 2026-11-27T14:31:44.990Z, same build and config), completing 2026-11-28T14:31:44Z if it holds.

---

## Job 2 — Friday settlement grading of the Nov 26 paper fires

**Cohort** (same definitions as the overnight analysis and the ratified spec): every in-denominator fire banked in the Nov 26 tape day (both segments; 77,664 RFQs, 5,227 in-denominator fires), Tier A (0 unpriced legs) + Tier B (1–3) as primary, over-cap (4+) excluded, deduplicated by (creator_id, combo_id) first occurrence. Reconciliation: 5,227 = 3,929 primary candidates + 1,298 over-cap; primary deduplicated = **3,852 fires** (1,863 Tier A / 1,989 Tier B; 3,831 NFL_PROP + 21 GAME_LINE). Full-day primary ex-ante ē_taper = **+9.39c, N_eff 3,589.5** (the overnight memo's +7.83c / 165.0 was its first-two-hours snapshot only).

**Outcome source:** Kalshi's own market records — a read-only GET of every distinct leg market (1,632 tickers) against the Kalshi trade API, using each market's `status` and `result`. No league-by-league derivation from game results was needed; the only league in the settled cohort is the NFL, and every leg outcome came from its Kalshi market directly.

### The pre-registered resulted check — below the bar

- Every one of the 1,632 distinct primary-leg tickers resolved (zero 404s, zero fetch errors): the join is intact.
- Legs on Nov 26 games: **22,938 leg instances across 1,299 distinct tickers. Resulted (status finalized, result yes/no): 22,434 instances = 97.80%; 1,268 tickers = 97.61%.** The pre-registered bar was ≥99% of legs resulted by Fri 14:00Z. **97.80% < 99% — the check fails**, on a stable terminal state (all 1,299 markets are finalized; the number cannot move).
- The entire shortfall is 31 markets — **504 leg instances** — that finalized with result **"scalar"** instead of yes/no. All 31 are alternate rungs of fractional-settlement (PROT) player props for three players in the two Thanksgiving games, named here in full per the pre-registration:
  - CHI@DET, C. Loveland: KXNFLRECPROT-26NOV26CHIDET-CHICLOVELAND84-3, -4, -5, -6; KXNFLRECYDSPROT-26NOV26CHIDET-CHICLOVELAND84-25, -30, -40, -50, -60; KXNFLTDPROT-26NOV26CHIDET-CHICLOVELAND84-1
  - PHI@DAL, D. Goedert: KXNFLRECPROT-26NOV26PHIDAL-PHIDGOEDERT88-2, -3, -4; KXNFLRECYDSPROT-26NOV26PHIDAL-PHIDGOEDERT88-10, -15, -20, -25, -30; KXNFLTDPROT-26NOV26PHIDAL-PHIDGOEDERT88-1
  - PHI@DAL, S. Barkley: KXNFLRECPROT-26NOV26PHIDAL-PHISBARKLEY26-3; KXNFLRECYDSPROT-26NOV26PHIDAL-PHISBARKLEY26-10, -30; KXNFLRRYDSPROT-26NOV26PHIDAL-PHISBARKLEY26-105, -80; KXNFLRSHYDSPROT-26NOV26PHIDAL-PHISBARKLEY26-100, -40, -50, -60, -80; KXNFLTDPROT-26NOV26PHIDAL-PHISBARKLEY26-1, -2
- Consequence for the cohort: 3,508 primary fires have all legs on Nov 26 games; **422 of them can never grade under the yes/no AND rule** because at least one leg is one of these scalar markets (every one of the 422 is blocked purely by a scalar leg — all their other legs resulted). This is the known PROT simplification from the Nov 26 diagnostics (fractional-settlement legs priced as pure binary) surfacing in settlement, not a join break.
- For completeness, across **all** primary legs (any game date): 23,914 instances, 22,574 resulted (94.40%); the unresulted remainder is mostly legs on Nov 27/29/30 games still open at check time.

### Settled-cohort grade — clears both bars

Settled cohort = primary fires whose every leg carries a yes/no result: **3,141 of 3,852 fires** (3,086 on Nov 26 games alone, 55 more mixing Nov 26 legs with Nov 25-dated legs, all resulted). Realized per-contract P&L graded exactly per the spec: the NO side wins unless every leg's selected side matches its market result; win pays (1 − no_bid − fee), loss pays (−no_bid − fee); taper weights identical to the ex-ante grade.

| Cohort | n | N_eff | Ex-ante ē_taper | **Realized ē_taper** | Realized mean | NO win rate |
|---|---|---|---|---|---|---|
| Settled primary (pooled) | 3,141 | 2,928.5 | +9.57c | **+12.69c** | +12.59c | 92.0% |
| Settled Tier A | 1,520 | 1,387.0 | +8.78c | **+6.85c** | +6.99c | 87.6% |
| Settled Tier B | 1,621 | 1,541.5 | +10.28c | **+17.94c** | +17.85c | 96.1% |
| Settled NFL (= pooled; all settled fires are NFL_PROP) | 3,141 | 2,928.5 | +9.57c | **+12.69c** | +12.59c | 92.0% |

Against the ratified bars:

- **Pooled: +12.69c vs +4.0c bar — clears.** N_eff 2,928.5 vs 40 required — clears.
- **NFL: +12.69c vs +6.0c bar — clears.** N_eff 2,928.5 vs 25 required — clears.
- **Tier A standalone guard: +6.85c realized vs +6.0c — clears**, and Tier B's realized edge (+17.94c) is well above Tier A's, so the guard's alternative condition (non-negative settlement calibration of Tier B vs Tier A) is also met.
- Calibration read: pooled realized ran **above** the same cohort's ex-ante (+12.69c vs +9.57c). The split matters: Tier A realized ran **below** its ex-ante (+6.85c vs +8.78c, a 1.93c drag), while Tier B realized ran far **above** its ex-ante (+17.94c vs +10.28c). Tier B's strict-bound pricing (every unpriced leg at p̄_u = 1.0) was, on this slate, more conservative than reality.

### Caveats, stated plainly

- This is paper grading at each fire's own quoted `no_bid`, not fills. It says the prices were right on Thanksgiving; it says nothing about acceptance or fill rates.
- One slate: every settled fire prices Thanksgiving NFL props. The 711 still-unsettled primary fires (later-game legs, plus the 422 scalar-blocked) grade as their games settle through Nov 30.
- The ≥99% resulted check failing is a real pre-registration miss even though its cause is benign and fully enumerated: any future ≥99% acceptance needs a stated rule for scalar-settled legs (grade them fractionally, or exclude the class by name) rather than the yes/no-only definition used here.
