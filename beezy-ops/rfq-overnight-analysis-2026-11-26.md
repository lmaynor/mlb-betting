# RFQ Overnight Analysis — 2026-11-26 (ratified re-grade, settlement join, shadow feasibility, Sunday readiness)

OVERNIGHT ANALYSIS under the rules Luc ratified Nov 25, 2026 (Neon filter package, RUL-20261125 follow-up sections 1–2). Read-only throughout; nothing on the VM or in GCP was changed. This is a PARTIAL-WINDOW orientation over the first ~2 hours of the 72-hour Window-1 read. It is NOT a GO / NO-GO verdict.

Snapshot: chunks 1–448 of gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-26/, downloaded ~06:00Z while the recorder kept banking. Window 2026-11-26T03:58:51Z → 05:59:17Z (120.4 minutes, Wed Nov 25, 9:58–11:59 PM CT). 17,126 records: 8,575 RFQ + 8,550 followup + 1 run header. Reconciliation exact: 8,575 observed = 6,202 in-denominator + 2,054 preview-only + 195 excluded-only + 124 both. Working files and scripts: ~/workspace/beezy/rfq-overnight-data-2026-11-26/.

## Headline findings

1. **Under the ratified rules, the primary population clears every bar on this partial window, as orientation only.** Primary = Tier A + Tier B (≤3 unpriced legs), deduplicated, taper-weighted: **ē_taper +7.83¢, N_eff 165.0** against bars of +4.0¢ pooled / +6.0¢ NFL / 40 total fires / 25 NFL fires. The window is one family (all 264 admitted fires are NFL player props), so pooled and NFL figures are the same numbers. Zero fires have settled; the edge is ex-ante only; ~70 hours of the window, including Sunday, are still ahead.
2. **Tier A clears the NFL bar standalone, as the ratified guard requires.** Fully priced fires only: 139 raw (138 unique), raw mean **+6.85¢**, taper-weighted **+7.04¢**, N_eff 102. The decision does not depend on bounded pricing.
3. **The staleness taper binds lightly tonight and the zero bucket is still empty.** Worst-leg book age across admitted fires: median 10.9 minutes, max 24.5 minutes. 174 fires sit in the 0–15 bucket (weight 1.00), 90 in 15–30 (weight 0.50); none reach 30 minutes, so FIRE_STALE_ZERO_SIZE = 0 and the 0.25 / 0.00 buckets are unexercised. The taper retained 79.7% of the primary fire count as effective count (166.5 of 209).
4. **One recount correction to the interim memo.** Re-deriving unpriced-leg counts from the banked fields (three derivations agree exactly: notes.n_unpriced ≡ non-OK legs_status count ≡ n_legs − priced legs; Tier A matches the interim read's 66 exactly), the interim window splits **A=66 / B=59 / OC=52**, not the memo's 66 / 49 / 62. The interim lane's saved script contains no unpriced-leg computation, and its 62 could not be reproduced from the tape. The re-grade below uses the banked-field split throughout. Effect: Tier B is 10 fires larger in-window than the memo said; no headline changes direction.
5. **Settlement: 0 of 264 admitted fires can be settled, verified, and the join machinery is proven end to end on settled examples from the same tape.** Every fire references games on Nov 26–30; the earliest (Thanksgiving) had not kicked off at snapshot time. Signed Kalshi GETs: 3 admitted-fire leg tickers resolve live (status active, result empty), and 4 Wednesday Nov 25 tickers taken from tonight's tape return status finalized with results (yes / yes / no / yes). The exact Friday check is specified in section 2.
6. **Shadow pricing from banked data is impossible tonight: the priceable cohort is zero.** Of 29,337 unmapped leg instances in the sports-only unvalidated cohort (4,920 combos excluding previews), exactly **5 legs (0.02%)** have a two-sided Kalshi quote banked anywhere in the tape, and **0 combos** are fully covered. The tape holds quotes only for legs the engine priced. Luc's shadow-pricing approval therefore converts into a forward instrumentation change (capture Kalshi bid/ask for every selected leg at intake), specified in section 3 — not an offline pricing run.
7. **Sunday volume is not the binding risk; book behavior is.** Projected Sunday observed flow: ~60k (low) / ~105k (mid) / ~180k (high), with ~1,700–6,700 admitted fires. Recorder RAM is volume-independent at steady state (~220 MB at chunk 56 and at chunk 345+, slope ≈ 0 MB per 1,000 RFQs), so the Tier-1 shed threshold (350 MB) is not expected to trigger at any projected volume; the realistic peak failure mode is vCPU saturation showing up as chunk-cadence gaps, which the clock checks already watch. The instrumentation gaps that will actually blind parts of the Sunday read are the null commence fields and the missing cancel outcomes (section 4).

## 1. Ratified re-grade

Rules applied, exactly as ratified: Tier A = 0 unpriced legs; Tier B = 1–3; over-cap = 4+ (FIRE_BOUNDED_OVER_CAP, excluded from primary, graded as its own cohort). Taper weight by worst-leg book age: 1.00 (0–15 min) / 0.50 (15–30) / 0.25 (30–45) / 0.00 (45+). ē_taper = Σ wᵢeᵢ / Σ wᵢ; N_eff = Σ wᵢ. Edge per fire = (1 − p_yes_true) − no_bid − taker_fee_per_contract, identical to banked ev − fee on every fire (max difference 0.0000¢). Replication check: the interim subwindow (to 05:29:16Z) reproduces the interim read exactly — 177 admitted fires, mean +8.59¢.

| Population | n (raw) | Mean edge | ē_taper | N_eff |
|---|---|---|---|---|
| All admitted fires | 264 | +7.97¢ | +8.21¢ | 219.0 |
| Tier A (0 unpriced) | 139 | +6.85¢ | +7.04¢ | 102.0 |
| Tier B (1–3 unpriced) | 70 | +9.04¢ | +9.05¢ | 64.5 |
| Over-cap (4+ unpriced), excluded | 55 | +9.47¢ | +9.43¢ | 52.5 |
| **Primary (A+B)** | **209** | **+7.58¢** | **+7.82¢** | **166.5** |
| Primary, deduplicated | 207 | +7.59¢ | **+7.83¢** | **165.0** |
| Tier A, deduplicated | 138 | +6.85¢ | +7.04¢ | 101.0 |

- **NFL only = pooled.** All 264 admitted fires are family NFL_PROP; there is no second family to split. NFL ē_taper (primary, dedup) +7.83¢, N_eff 165.0.
- **Against the bars (orientation only, partial window):** pooled ē_taper +7.83¢ vs +4.0¢ bar — above. NFL ē_taper +7.83¢ vs +6.0¢ — above. N_eff 165.0 vs 40 total / 25 NFL — above. Tier A standalone ē_taper +7.04¢ vs the +6.0¢ NFL guard — above. Sensitivity line (45–60 min at 0.10) is identical to the primary line because no fire reaches 45 minutes.
- **Deduplication.** Primary definition: (creator_id, combo_id), first occurrence kept, within the graded set — 2 duplicate copies among admitted fires (both in Tier B range), primary 209 → 207. Sensitivity: counting a fire as a duplicate when the same creator submitted the same combo in ANY earlier record (the census's wider population) gives 8 copies among admitted, 6 in primary (primary unique 203); no figure changes direction under either definition. For scale, the census's "11 duplicate fires" counted copies among all 296 fires (admitted + non-admitted) in its own window.
- **Over-cap cohort (55 fires, mean +9.47¢)** is excluded from every primary figure above and carries its own settlement keys; it grades standalone after Thanksgiving settlement, per the ratified spec. Its edge remains the highest of the three tiers and the least validated — the same pattern the interim read flagged, now with the boundary recounted (in-window over-cap is 52, not 62).
- **Hour-two drift, stated without a cause:** the second hour's 87 admitted fires averaged ≈ +6.72¢ against the first window's +8.59¢. The pooled figure is decaying toward the bars, not away from them; the full window will arbitrate.
- **Standing caveat from the interim read, unchanged:** on the 8 interim-window fires with usable followup prints, NO traded above our bid every time (competitive 0/8, tiny n). Ex-ante edge is not fill evidence.

## 2. Settlement join status

- **Settled tonight: 0 of 264 admitted fires (0 of 396 fires overall).** Verified two ways. From the tape: fire legs reference game dates 2026-11-26 (1,896 leg appearances), 11-27 (64), 11-29 (72), 11-30 (4); the earliest slate (Thanksgiving, first kickoff 17:30Z Nov 26) had not started at snapshot time. From Kalshi directly: signed GETs on 3 admitted-fire leg tickers (KXNFLPASSTDSPROT-26NOV26CHIDET-…, -26NOV26KCBUF-…) all return status=active, result='' — live, unsettled markets.
- **Join machinery, proven end to end on settled examples in the same record.** The join path is: fire leg → (settle_key, ticker) pair banked side by side in the record and in legs.parquet after finalize → GET /markets/{ticker} → status/result → leg outcome by the leg's selected side → combo outcome = AND over legs. Four Wednesday Nov 25 tickers lifted from tonight's tape (legs_status of unvalidated RFQs) return status=finalized with determinate results: KXNBAGAME-26NOV25BKNMIL-BKN → yes; KXNCAAMBGAME-26NOV25EMUUTEP-UTEP → yes; KXNFLTOTAL-26NOV25GBLAR-52 → no; KXNBAGAME-26NOV25SACGSW-GSW → yes. Both branches of the join (settled and unsettled) are demonstrated against live Kalshi state; nothing about the machinery is assumed. Inventory: 482 distinct settle_keys across all fires, 341 among admitted fires, 477 distinct leg tickers.
- **The exact check that runs Friday** (after the Thanksgiving games go final Thursday night CT; last game ends ~04:30Z Fri):
  1. Build the derived layer: `python scripts/rfq_tape_finalize.py --day 2026-11-26` (legs.parquet carries settle_key + ticker for every fire leg).
  2. For every distinct ticker among admitted-fire legs with game date 2026-11-26, signed GET /markets/{ticker}; a leg counts settled iff status = finalized and result ∈ {yes, no}.
  3. Acceptance: 100% of tickers resolve (zero 404s — tonight's probes resolved 7 of 7); ≥99% of legs on final games carry a result by Friday 14:00Z; every exception named by ticker.
  4. Grade: combo settles YES iff every leg's selected side matches its market result; the NO side wins otherwise. Realized per-contract P&L = (1 − no_bid − fee) on a NO win, (−no_bid − fee) on a loss; pooled realized vs ex-ante feeds the Window-1 Z_cal.
  5. Any settle_key whose ticker 404s, or whose (series, game, player, stat, strike) disagrees with the returned market, is a join break and is reported by key. Repeat per day-prefix as the Nov 27 / 29 / 30 legs settle.

## 3. Shadow-pricing feasibility (unpriceable sports flow)

Cohort: sports-only combos rejected REJ_COMBO_LEG_UNVALIDATED with ≥1 unmapped leg, non-sports legs excluded (fail-closed, per doctrine): 6,380 combos including previews; **4,920 excluding preview_10**. Those combos carry **29,337 unmapped leg instances across 3,175 distinct tickers**.

Coverage split — unmapped legs by sport, and what would price each group:

| Group (unmapped legs) | Legs | Share | Resort that would price it | Priceable from tonight's tape? |
|---|---|---|---|---|
| NBA | 14,266 | 48.6% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| NFL (game lines + out-of-index props) | 6,576 | 22.4% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| NCAAMB | 2,581 | 8.8% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| Soccer (all leagues) | ≈2,211 | 7.5% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| Tennis (ATP/WTA + ITF) | ≈1,831 | 6.2% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| NHL | 1,095 | 3.7% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| NCAAF | 552 | 1.9% | Kalshi's own leg book, de-vigged | No — quotes not banked |
| NCAAWB / esports / cricket / other | ≈225 | 0.8% | Kalshi's own leg book, de-vigged | No — quotes not banked |

Combo-level shape: single-sport combos — NBA 1,649, NFL 1,000, NCAAMB 240, soccer 215, NHL 44, NCAAF 38, tennis ≈150; the remaining ≈1,580 are mixed-sport, led by NBA+NFL (347) and NBA+NCAAMB (212).

Why the legs are unmapped (leg instances): no_game_line 15,280 (52.1%) — Kalshi game-line markets the props feed does not index; no_sport_index 4,749 (16.2%); no_game 4,313 (14.7%); sport_not_covered 2,558 (8.7%); unknown_series 2,364 (8.1%); no_rung 51.

The decisive measurement: the tape banks a two-sided Kalshi quote for 473 tickers — the NFL prop universe the engine priced. Intersecting that universe with the 3,175 unmapped tickers: **5 leg instances (0.02%) covered; 0 of 4,920 combos fully covered.** There is no meaningful banked-priceable cohort, so no shadow edge distribution is reported — manufacturing one would require prices the tape does not hold. The other resorts do not rescue tonight either: the only banked cross-venue reference is the EVSweep NFL props feed (that is the mapped set itself), and no measured-frequency default table exists for any unmapped family (no settled leg history is banked for them yet).

**Forward instrumentation the recorder needs** (feeds the deploy after the 24h clock verdict):
1. **Bank a Kalshi quote for every selected leg at intake, mapped or not.** Today legs_status carries only status / ticker / why for unmapped legs. Extend the existing priced-leg capture (q_kalshi_bid, q_kalshi_ask, q_kalshi_ts) to all legs in mve_selected_legs. This single change makes the entire table above priceable in shadow from the next night's tape, via Kalshi-book de-vig, flagged as its own class with assumed legs counted per combo.
2. **Hydrate event commence times into the same leg records** (from the market payload already fetched). Fixes the 100%-null earliest_commence_ts / mins_to_tip_min and enables the post-start separation Sunday needs (section 4).
3. **Bank leg settlement results at finalize** (the section-2 join, run as a banking step, not an analysis step). Without settled leg outcomes banked, shadow classes can never be graded and measured-frequency defaults can never be built — the third resort stays permanently unavailable.
4. Optional, later: cross-venue consensus joins for NBA / NCAAMB (kalshi_map equivalents). The Kalshi-book resort covers the feasibility question first; cross-venue is a quality upgrade, not a coverage prerequisite.

## 4. Sunday readiness

**Projection method.** Tonight's sustained rate: 4,272 RFQs/hour across two full evening hours (4,264 and 4,203 in the two full UTC hours; peak rolling 10 minutes 756). Sunday Nov 29 carries 13 NFL games against tonight's 3 priced Thanksgiving games, plus full NBA/NHL slates, over a ~14-hour active window (10:00–24:00 CT). Observed = tonight's rate × 14h × slate multiplier (1.0 low / 1.75 mid / 3.0 high). Admitted fires at tonight's admitted share of observed (2.8–3.7% across the two windows measured tonight).

| Sunday case | Observed RFQs | Admitted fires | Primary (cap-applied, ≈79%) |
|---|---|---|---|
| Low (1.0×) | ≈60,000 | ≈1,700 | ≈1,350 |
| Mid (1.75×) | ≈105,000 | ≈3,300 | ≈2,600 |
| High (3.0×) | ≈180,000 | ≈6,700 | ≈5,300 |

Every case clears the 25-NFL-fire gate by two orders of magnitude. Volume is not Sunday's constraint; the fair book's coverage of 13 games and the grading machinery are.

**Headroom and the shed trigger.** The recorder held ~210–231 MB at the first check (chunk 56) and ~220 MB at the one-hour check (chunk 345), while cumulative banked records grew ~6×: steady-state RAM does not move with volume (streaming flush every ~16 seconds; measured slope ≈ 0 MB per 1,000 RFQs). The Tier-1 shed triggers at 350 MB container RAM — roughly +130 MB above steady state. On tonight's evidence **no projected Sunday volume triggers it**: the shed is a guard against stalls, not a volume valve. The plausible triggers are a blocked GCS flush backing up the write buffer, or fair-book growth (Sunday's book spans ~13 NFL games vs tonight's 4 game keys — even several× growth is single-digit MB). The realistic peak risk is CPU, not RAM: the e2-micro's shared vCPU (0.25 baseline) saturating in the 12:00 CT kickoff burst (high-case peak ≈ 2,270 RFQs per 10 minutes, ~4/second) would surface as ingest lag and chunk-cadence gaps — exactly what the 24h / 72h clock checks already flag at >60 seconds. Tape growth is a non-issue: ~3.7 KB per RFQ → ~390 MB (mid) to ~670 MB (high) for the day against a 30 GB disk.

**Instrumentation gaps that will blind parts of the Sunday read:**
- **Commence fields null (100% of records).** Sunday RFQs will include combos on games already in progress, and the tape cannot separate pre-game from in-play fires. Consequence for the decision memo: pooled edge will contain an unquantified in-play share unless the read joins a public kickoff schedule by game_key (feasible for NFL — fixed slate, game_key carries date and teams — but a manual step that must be built into the read, and unavailable for the other sports). Neon's pre-live ticket to hydrate commence times remains blocking for live quoting.
- **No cancel / expire outcomes banked.** The fast-cancel share of Sunday flow is unmeasurable, so fill-window survivorship cannot be estimated; competitiveness evidence stays limited to followup prints (interim window: 8 usable, all above our bid).
- **target_cost_dollars null on ~45% of records.** Per-fire size and collateral weighting on Sunday remains partial; edge reporting stays per-contract for the contract-sized class.
- **Empty-hash creator bucket** (116 requests tonight; Sunday's anonymous flow will be much larger). The ratified spam/dedup exemptions keep flags clean, but creator-concentration reporting carries this caveat into the memo.
- **Book rebuild cadence ~15 min, one ~27-min gap observed tonight.** Expect the 30–45 and 45+ taper buckets — empty tonight — to populate on Sunday. Their appearance is the taper working as ratified, not an anomaly; the read should report the FIRE_STALE_ZERO_SIZE count explicitly.

## Method notes

- Unpriced-leg count = notes.n_unpriced, verified identical to the non-OK legs_status count and to n_legs − len(priced legs) on all 264 admitted fires (no missing values).
- Worst-leg book age = max leg age_sec (the banked fv age at intake), matching the interim read's definition; the ruling's taper is applied to that measure.
- Sport classification for section 3 is by leg series prefix (KXNBA / KXNFL / KXNCAAMB / soccer league series / KXATP+KXWTA+KXITF* / KXNHL / KXNCAAF), with ITF tennis and the long-tail soccer leagues folded into their sports.
- All Kalshi calls were signed GETs through the recorder's own read-only client (production-readonly; non-GET is refused in code). Credential values were never printed; the key ID was checked by length and shape only.
- Scripts: analyze.py, reconcile.py, dedupB.py, settle_probe.py in ~/workspace/beezy/rfq-overnight-data-2026-11-26/, alongside the snapshot chunks.
