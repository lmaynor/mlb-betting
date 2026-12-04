# RFQ Junk Census — 2026-11-25 (first production tape)

## Headline

**A third of everything the recorder ingests is tossable on ratified rules alone, and the true pre-pricing toss share is far higher.** In the window below, the core junk set (preview $10s + denominator-excluded series + duplicate copies + any combo containing a non-sports leg; spam contributed zero) is **2,155 of 6,587 observed RFQs = 32.72%**. The single biggest class is not in the ratified list at all: **5,505 RFQs (83.57%) contain at least one leg the current engine cannot map**, and 5,000 (75.91%) are unmappable on every leg. Core junk plus that unmappable class covers **91.03%** of observed flow. Only 296 RFQs (4.49%) were ever priced, and 184 (2.79%) are Window 1 denominator fires.

Top classes by volume: unmappable-leg combos 83.57% → preview_10 24.37% → past-dated (stale) event legs 22.64% any-leg → 10+ leg combos 27.13% (NOT junk, see class 10) → non-sports legs 4.10% → duplicate copies 3.67% → excluded series 3.57% → spam 0.00%.

## Window and population

- Source: `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-26/`, chunks 1–345 as downloaded 2026-11-26 ~05:33Z (recording still running; this census is a snapshot).
- Window covered: **2026-11-26T03:58:52Z to 2026-11-26T05:31:23Z (92.5 minutes)**, Wednesday-night US slate (Thanksgiving eve).
- Records: 6,587 `rfq`, 6,559 `followup`, 1 `run` header, tape_schema 2. The 28 RFQs without a followup are the final 18 seconds of the download (in flight, not lost).
- Every count below is over these 6,587 observed RFQs unless stated otherwise. Shares are of observed RFQs.

## Authoritative partition (by the banked `in_denominator` flag)

| | Count | Share |
|---|---|---|
| In denominator | 4,840 | 73.48% |
| Out of denominator | 1,747 | 26.52% |

The out-of-denominator set is **exactly** preview ∪ excluded-series, with no remainder: preview only 1,512; excluded-series only 142; both 93; neither 0. No in-denominator record is a preview or carries an excluded series class.

Fires reconcile exactly: **296 fires = 184 in-denominator + 109 preview_10 + 3 KXNCAAFGAME**. Any counter-only design must preserve these counts; counter-only treatment does, by construction.

Reject outcomes for context: `REJ_COMBO_LEG_UNVALIDATED` 6,057 (91.95%), `PLAN` (priced) 296, `REJ_SINGLE_LEG_OFF` 105, `REJ_COMBO_NOT_LONGSHOT` 87, `REJ_SGP_SAME_PLAYER` 42.

---

## Ratified classes

### 1. preview_10 — 1,605 (24.37%)

- **Definition:** Kalshi sends a $10.00 RFQ every time a user adds a parlay leg; these are UI previews, never real demand. Ratified rule: `target_cost_dollars` exactly $10.00 → never quoted, excluded from the Window 1 denominator.
- **Detection fields:** banked flag `preview_10` (present on all 6,587 records). Cross-check: `target_cost_dollars_num == 10.0` agrees perfectly — all 1,605 non-null $10.00 targets are flagged, and no flagged record has a null or non-$10.00 target. Either field detects the class; the flag is the safer one because the numeric field is null on 45.33% of records (class 8).
- **Counter-only loss:** None for Window 1 — the class is excluded from the denominator by the ratified rule, and the count is preserved. The only loss is pricing payload on 109 record-mode would-be quotes (previews the pricer still evaluated); that detail matters only if preview quoting behavior is ever studied for its own sake.

### 2. Denominator-excluded series — 235 (3.57%)

- **Definition:** RFQs the Window 1 rules exclude by series class (college football and NBA first-quarter combos, locked Nov 24).
- **Detection field:** `excluded_series_class != 'none'`. Values present in the window: **KXNCAAFGAME 226, KXNBA1Q 9. No other excluded classes exist in this tape** — the field takes only these three values (`none` 6,352).
- **Counter-only loss:** None for Window 1 (excluded by ratification; count preserved). Payload loss includes 3 fires.

### 3. Spam-pattern creators — 0 crossed (0.00%)

- **Definition (ratified):** a creator at ≥60 requests per rolling 10 minutes, sustained across 2 consecutive windows → flagged, not quoted.
- **Detection fields:** `creator_id` + `created_ts` (rolling count), banked per record as `creator_count_10m` and `creator_flagged`.
- **Measured:** 5,650 distinct creators; **nobody crossed**. Banked `creator_count_10m` max is 26; an independent rolling-10-minute recomputation from `created_ts` also peaks at 26 — **43% of the threshold**. Creators at ≥50% of threshold (≥30/10min): 0. At ≥25% (≥15/10min): 4 creators. Sustained across two adjacent 10-minute buckets at ≥60: 0. `creator_flagged` is false on all 6,587 records.
- **Shape of creator flow:** 5,251 creators (92.9%) submitted exactly one request; 5,582 (98.8%) submitted ≤2. The largest single "creator" is `creator_id` = e3b0c442…b855, which is the SHA-256 of the empty string — an unattributed bucket holding 116 requests. Next largest real creators: 108 and 103 requests over the full 92.5 minutes (peaks of 26 and 25 per 10 minutes).
- **Counter-only loss:** Not applicable tonight (empty class). When the rule fires, counting is precisely what the ratified treatment needs.

---

## Exploratory classes

### 4. Duplicate submissions — 242 extra copies (3.67%)

- **Definition:** same creator submitting the same combo more than once; copies beyond the first.
- **Detection fields:** (`creator_id`, `combo_id`) group count > 1. `combo_id` is the banked hash of the leg set.
- **Measured:** 6,345 distinct (creator, combo) pairs; 201 groups have >1 submission; **242 extra copies = 3.67%** of observed. Worst case: one creator submitted the same combo **15 times**. Ignoring creator, the same combo_id appears from multiple creators for 1,056 extra copies — that is independent demand from different users, **not** junk, and is reported only to keep the two apart.
- **Counter-only loss:** Small but real. Each copy is re-priced at its own submission time, so a copy's payload is not byte-identical to the first (timestamps and prices differ). Counter-only preserves the count (Window 1 fire and flow accounting survive — 11 of the extra copies are fires) but loses the re-pricing record of repeat submissions.

### 5. Combos containing a non-sports leg — 270 (4.10%)

- **Definition:** any combo with ≥1 leg on a non-sports market. Doctrine is fail-closed on non-sports legs: never priced, no defaults.
- **Detection fields:** leg series from `rfq.mve_selected_legs[].market_ticker` (prefix before the first `-`). Rule: series ends in `15M`, or is in the daily-financial set {KXBTCD, KXETHD, KXSOLD, KXXRPD, KXDOGED}.
- **Measured:** **270 RFQs (4.10%)** carry ≥1 non-sports leg: **228 pure non-sports, 42 mixed sports + non-sports**. 1,546 non-sports leg instances in total. Series by leg count: KXBTC15M 208, KXETH15M 174, KXXRP15M 140, KXDOGE15M 125, KXSOL15M 111, KXBNB15M 98, KXHYPE15M 90, KXZEC15M 88, KXNEAR15M 76, KXGOLD15M 62, KXSILVER15M 55, KXWTI15M 41, KXCOPPER15M 36, KXPLATINUM15M 32, KXPALLADIUM15M 30, KXNATGAS15M 28, KXBRENT15M 24, KXAUDUSD15M 24, KXUSDJPY15M 23, KXEURUSD15M 22, KXGBPUSD15M 20, KXUSDCAD15M 20, KXUSDMXN15M 5, KXBTCD 5, KXETHD 4, KXSOLD 2, KXXRPD 2, KXDOGED 1. All are 15-minute or daily crypto / commodity / FX markets.
- **Denominator note:** 212 of the 270 are `in_denominator = true` — the denominator flag does **not** catch this class; it is stopped only at pricing (fail-closed). An ingest filter on leg series is the only place it can be tossed before pricing work. Fires in this class: 0.
- **Counter-only loss:** None for Window 1 scoring (never priced, never fires; count preserved). The loss is leg detail if cross-asset combo demand ever becomes a study subject.

### 6. Legs on already-started or settled events — 1,029 all-legs-past (15.62%); 1,491 any-leg-past (22.64%)

- **Definition:** combos referencing events that were already over (or underway) when the RFQ arrived.
- **Detection problem:** the direct banked fields exist but are **empty** — `earliest_commence_ts` and `mins_to_tip_min` are null on 100% of the 6,587 records. The class cannot be measured from banked pricing fields in this tape.
- **Proxy used:** event date encoded in each leg's `event_ticker` (Kalshi `YYMMMDD` format) compared to the RFQ's `day_et`. A leg is "past-dated" if its event date is before the RFQ's ET calendar day. Parseable for 6,482 of 6,587 RFQs (5 unparseable legs total).
- **Measured (proxy):** **1,029 RFQs (15.62%) have every leg past-dated**; a further 462 (7.01%) have at least one past-dated leg alongside current ones; total any-past **1,491 (22.64%)**. Same-day legs: 4,047 RFQs; all-future: 944. Of the all-past set, 905 are in-denominator and **fires are 0**.
- **Caveats:** day granularity only — a game dated yesterday ET can still be in its final minutes just after midnight ET, so the proxy slightly overstates "settled" near midnight; and a same-day leg may belong to a game already finished that evening (understates within-day staleness). Treat the numbers as bounds, not exact.
- **Counter-only loss:** Low if the class could be detected at ingest (0 fires; counts preserved) — but detection needs event commence data the current ingest path does not bank. This is an instrumentation gap first, a filter class second.

### 7. Legs on markets with no two-sided book — 261 RFQs with a low-book leg (3.96%); 5 priced records (of 296)

- **Definition:** combos with ≥1 leg whose Kalshi market shows no real two-sided book.
- **Detection fields:** leg-level `notes.legs_status[].status == 'REJ_LOW_BOOKS'` (unpriced path); on priced records, leg `q_kalshi_bid` / `q_kalshi_ask` (a leg lacks a two-sided book if bid ≤ 0 or ask ≥ 1.00).
- **Measured:** 767 leg instances carry `REJ_LOW_BOOKS`, spread over **261 RFQs (3.96%)**. Among the 296 priced records (1,575 legs), only **5 legs in 5 RFQs** lack a two-sided book. Separately, the combo market's own `yes_bid`/`no_bid` are both 0.0 on all 6,291 non-fire records — that is structural for RFQ combo markets and is **not** a junk signal.
- **Counter-only loss:** Not applicable as an ingest class. "No book" is only knowable from the book snapshot itself, so it cannot be filtered before the check that defines it; any saving is downstream of pricing, not at ingest.

### 8. Target-cost distribution (micro and odd sizes)

- **Detection field:** `target_cost_dollars_num` — but it is **null on 2,986 records (45.33%)**: the value is only computed once a record passes early validation (2,901 of the nulls are `REJ_COMBO_LEG_UNVALIDATED`). Distribution below is over all 6,587 with null shown, and shares of the 3,601 computed values where noted.
- **Buckets (count of 6,587):** exactly $10.00 → 1,605 (24.37%, = class 1); null → 2,986 (45.33%); <$1 → 92; $1–5 → 485; $5–<$10 → 333; >$10–25 → 398; $25–100 → 356; $100–500 → 267; ≥$500 → 65.
- **Micro targets:** 92 records under $1.00 (1.40% of observed; 2.55% of computed), including 12 under $0.10 and 8 at exactly $0.01. A candidate micro class, but tiny.
- **Whale targets:** 41 records ≥ $1,000; max $40,000. Not junk — the opposite tail — reported so the filter design does not sweep them up by accident.
- **Counter-only loss:** A <$1 micro rule would lose nothing measurable at this volume, but at 92 records it is not where the compute is. Note the design constraint: preview detection must use the `preview_10` flag, not this field, because of the nulls.

### 9. Short-lived RFQs (cancel/expire within seconds) — NOT MEASURABLE in this tape

- **Finding:** no cancel, expire, or final-status outcome is banked anywhere. `followup` records carry only `ts`, `since_ts`, `trades`, `market_ticker`, `rfq_id`. The raw RFQ's `status` at creation is `open` (3,324 records) or absent (3,263). There is no field from which an RFQ's lifetime can be computed.
- **What the tape does show:** the followup snapshot lands 15.0–40.3 seconds after creation (median 17.9s) for 6,559 of 6,587 RFQs. 704 RFQs (10.69%) show ≥1 trade in that window; 5,855 followups (89.27%) show zero trades. Zero trades inside ~18 seconds is normal RFQ behavior and is **not** evidence of cancellation.
- **Verdict:** instrumentation gap. A short-lived class needs the recorder to bank an outcome or a second, later followup; it cannot be designed from this tape.

### 10. Leg-count distribution — large combos are real flow, NOT junk

- **Detection field:** `n_legs` (also `len(rfq.mve_selected_legs)`).
- **Distribution:** 1 leg → 105 (exactly the single-leg RFQs, all `REJ_SINGLE_LEG_OFF`); 2 → 991; 3 → 797; 4 → 654; 5 → 561; 6 → 547; 7 → 410; 8 → 415; 9 → 320; ≥8 → 2,522 (38.29%); **≥10 → 1,787 (27.13%)**; ≥12 → 1,335 (20.27%); ≥15 → 851 (12.92%); ≥20 → 413 (6.27%); max **91 legs**.
- **Why it stays out of the junk set:** **97 of the 296 fires (32.8%) have ≥10 legs.** Big combos fire at a healthy rate; they are structurally unlikely to win, which is precisely why the NO side wants them priced, not tossed. The honest cost note: pricing work scales with leg count, so this class is where compute per record is highest — a cost observation for the Neon consult, not a filter candidate.

### 11. Unclassified flow — effectively zero

- Every leg series in the window falls into a known bucket except **KXODIMATCH (2 legs)**, which is ODI cricket — a gap in this census's taxonomy, not a mystery flow. (Curiosity: KXNBASTOCK, 6 legs, sits inside the NBA bucket by prefix.)
- **Full leg-category map** (leg instances / RFQs touched / share of RFQs): NBA 20,716 / 3,385 / 51.39%; NFL 16,205 / 2,789 / 42.34%; soccer (all leagues) 5,205 / 865 / 13.13%; NCAAMB 2,636 / 779 / 11.83%; NHL 1,498 / 548 / 8.32%; tennis 2,297 / 356 / 5.40%; non-sports financial 1,546 / 270 / 4.10%; NCAAF 1,792 / 251 / 3.81%; NCAAWB 261 / 76 / 1.15%; esports (KXCS2GAME, KXDOTA2GAME) 87 / 31 / 0.47%; cricket 31 / 10 / 0.15%; boxing 14 / 5 / 0.08%; golf 5 / 4 / 0.06%.
- RFQs lying entirely within one category: NBA-only 1,874 (28.45%), NFL-only 1,765 (26.80%), soccer-only 369, non-sports-only 228, tennis-only 152, NCAAMB-only 149, NCAAF-only 66, NHL-only 50. The rest are cross-category mixes (the `KXMVECROSSCATEGORY` collection is 6,482 of 6,587 RFQs).

### 12. Emergent class the data insists on: legs the current engine cannot map — 5,505 (83.57%)

Not on the assigned list; it dwarfs everything else, so it is reported as its own class.

- **Definition:** combos with ≥1 leg the pricing engine could not validate against the current feed (tonight's feed is the NFL props sweep, `EVSweep/nfl_props/latest.json`).
- **Detection fields:** `notes.legs_status[].status == 'REJ_UNMAPPED_TICKER'`, with the reason in `notes.legs_status[].why`.
- **Measured:** **5,505 RFQs (83.57%) have ≥1 unmapped leg; 5,000 (75.91%) are unmapped on every leg.** 32,165 unmapped leg instances. RFQ-level reasons (an RFQ can carry several): `no_game_line` 3,774 (57.29%); `no_sport_index` 1,026 (15.58%); `sport_not_covered` 960 (14.57%); `unknown_series` 959 (14.56%); `no_game` 802 (12.18%); `no_rung` 25 (0.38%). This is why 91.95% of all RFQs end `REJ_COMBO_LEG_UNVALIDATED` and only 296 were ever priced. 4,185 of the unmapped-any set sit **inside** the denominator (3,892 in-denominator with every leg unmapped) — the denominator flag does not catch them either.
- **Character:** this is uncovered demand, not junk by doctrine — it is NBA, NCAAMB, soccer, and tennis flow (class 11 map) that an NFL-props feed cannot price. But for compute it is the dominant pre-pricing toss candidate: a series allowlist at ingest would counter-only 83.57% of flow before any pricing work.
- **Counter-only loss:** the real trade-off in this census. Counts, denominator accounting, and fire counts all survive (the unmapped class contains 0 fires by definition, since a fire requires every leg priced). What is lost is retroactive repricing: if coverage expands to NBA or soccer later, the payloads needed to re-score tonight's flow at the new coverage would be gone. Related smaller emergent signal: `REJ_STALE_CONSENSUS` legs appear in 221 RFQs (3.35%) — legs whose consensus price was too old to use.

---

## Combined junk shares and overlap structure

The denominator flag is the authoritative partition (above). Within it, the ratified out-of-denominator classes overlap each other by 93 records (preview ∩ excluded-series).

| Set | Count | Share of observed |
|---|---|---|
| Ratified only: preview ∪ excluded-series ∪ spam (= the out-of-denominator set exactly) | 1,747 | 26.52% |
| **Core junk set: ratified + duplicate extra copies + non-sports-any-leg** | **2,155** | **32.72%** |
| Core + stale, all legs past-dated (proxy) | 3,004 | 45.60% |
| Core + stale, any leg past-dated (proxy) | 3,335 | 50.63% |
| Core + 10+ leg combos (NOT recommended — class 10 fires) | 3,313 | 50.30% |
| Core + unmappable-any-leg (context ceiling) | 5,996 | 91.03% |

Overlap notes:

- The core junk set contains 408 in-denominator records (duplicate copies and non-sports-leg combos, which the denominator flag does not exclude). Counter-only treatment keeps their counts, so denominator accounting is untouched.
- The core junk set contains 119 of the 296 record-mode fires (109 preview + 3 excluded-series + duplicate copies of fires, with small overlaps among those). All 119 are fires Window 1 already excludes or duplicates of counted fires; the 184 denominator fires are untouched by every set above except the unmappable ceiling (which contains no fires at all).
- Stale-any ∩ unmappable-any = 1,328 of 1,491 stale-any RFQs (89.1%): past-dated flow is mostly unmappable anyway, so a series-allowlist filter would incidentally toss most of the stale class. Stale-any ∩ core junk = 311.
- Duplicate detection is creator-scoped by design; the 1,056 cross-creator repeat combos are demand, not duplication.

## Instrumentation gaps the filter design should know about

1. `earliest_commence_ts` and `mins_to_tip_min` are null on 100% of records — no commence-based filtering or measurement is possible from this tape (class 6 ran on a ticker-date proxy).
2. No RFQ outcome (cancel / expire / filled-final) is banked — RFQ lifetime is unmeasurable (class 9).
3. `target_cost_dollars_num` is null on 45.33% of records — any size-based filter must key on fields banked universally (the `preview_10` flag is; target cost is not).
4. The single largest creator bucket (116 requests) is the empty-string hash — unattributed flow that per-creator rules cannot see properly.

## Method note

Counts are computed from the records' own banked fields (`preview_10`, `excluded_series_class`, `in_denominator`, `is_fire`, `creator_count_10m`, `notes.legs_status`, `combo_id`, leg `q_kalshi_bid`/`q_kalshi_ask`, `n_legs`, `target_cost_dollars_num`). The spam rolling window and the stale-date proxy were recomputed independently from `created_ts` / `day_et` and leg `event_ticker`s; the recomputed spam peak (26) matches the banked `creator_count_10m` max (26) exactly. All figures describe the 92.5-minute window above only — a Wednesday-night slate; shares will move on an NFL Sunday.
