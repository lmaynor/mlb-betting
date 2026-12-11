# RUL-20261125 Neon — Kalshi RFQ ingest filter design (VERBATIM)

Consult run by Iggy in the Gemini web app, chat "Kalshi RFQ Ingest Filter Design"
https://gemini.google.com/app/c900b5356d5d204e — model picker verified: Neon High
("Deeper analysis / Neon" + "High — Extra thorough" tier, top tier available).
Run Nov 25, 2026, 11:31–11:35 PM CT (runtime-measured). Signed in as Luc Maynor (Pro).
Response returned complete. Saved verbatim before any summary, per standing rule.

Iggy's consult asked four things: (1) junk taxonomy beyond the three ratified classes,
(2) filter design per class + evaluation order + never-filter list, (3) bias risk and
provably lossless measurement, (4) what tonight's interim read should measure and what
conclusions would be premature. Facts supplied: recorder live on a 1 GB e2-micro at full
fidelity; first-15-min reconciliation 1,091 = 841 + 250 (227 preview_10, 32 excluded
series, 34 fires, 0 spam); measurement contract (exact reconciliation, full fidelity for
denominator/admitted, settlement matching); GO bars (+4.0c pooled / +6.0c NFL; ≥25 NFL
fires or ≥40 total).

---

# Kalshi RFQ Ingest Filter Design — Gemini (Neon High) response

## 1. Junk Taxonomy & First-Sight Detection

At ingest, classification is restricted to the fields present on `rfq_created`: `leg_series_tickers`, `leg_market_ids`, `target_cost`, `creator_id`, timestamps (`ingest_ts`, `created_ts`), `leg_count`, and `event_start_times`. Any predicate requiring external book state or future lifecycle events is not a valid ingest filter.

### Evaluation of Candidate Classes

| Class ID | Candidate Class | Junk Verdict | Cheap First-Sight Detection | Rationale & Edge Cases |
|---|---|---|---|---|
| EX_DUP_RETRY | Duplicate re-submissions (same combo, same creator) | Conditional junk (short window only) | bounded LRU cache (e.g., 10,000 keys [Assumption]) keyed on `(creator_id, sorted(leg_market_ids), target_cost)` with TTL 30s. | Sub-minute identical retries are UI bounces or automated polling. Re-submissions minutes or hours later are legitimate re-asks after a quote expires, or a second creator_id. |
| EX_NON_SPORTS | Combos with any non-sports leg | Definite junk | set membership: any ticker in `leg_series_tickers` not in static sports allowlist (`KXNFL*`, `KXNBA*`, `KXNHL*`, etc.). | A single non-sports leg renders the entire combo unpriceable by a sports engine. Zero state, zero I/O, deterministic. |
| EX_POST_START | Combos referencing already-started or settled events | Conditional (distinct risk class, not UI noise) | timestamp compare: `ingest_ts >= min(event_start_times) - 60s [Assumption]` (buffer absorbs clock skew). | Kalshi supports live combos, which carry severe latency-arbitrage risk for a pre-game NO pricer. Not junk in the UI-noise sense. `event_start_times` alone separates pre-game from in-play/settled, not in-play from settled. Exclude at ingest only if pre-registration defines the scope as pre-game only; otherwise tag and route to a separate live-pricer. |
| DOWNSTREAM_NO_BOOK | Legs lacking a two-sided book | Not ingest junk (pricer rejection) | Cannot detect from ingest fields. Requires live market-data cache or REST/WS book lookup. | Book depth flickers pre-game and on props. Filtering at ingest conflates temporary market illiquidity with a permanently unpriceable combo. Keep at ingest; let the pricer reject with a reason code (`NO_BOOK`, `ONE_SIDED`, `STALE_BOOK`). |
| TAG_MICRO_COST | Micro target_cost other than $10.00 | Not junk (except degenerate dust) | range check: flag `target_cost < $10.00 [Assumption]` (non-excluding); isolate dust only at `target_cost <= $1.00`. | Exact $10.00 is a verified UI leg-add artifact. Other small stakes (e.g., $5.00 or $15.00 [Assumption]) are frequently real retail parlays — potentially the highest NO-side edge segment. Do not exclude without empirical verification that they are also builder previews. |
| LIFECYCLE_FAST_CANCEL | RFQs cancelled or expired within seconds | Not an ingest filter (impossible at first sight) | Impossible at ingest. Requires buffering until `rfq_deleted` / cancel arrives. | Waiting for cancel events bloats RAM on a 512 MB container and introduces severe look-ahead bias: fast cancels are disproportionately price-sensitive users who saw a bad quote. Record the RFQ at ingest; join the cancel event downstream in the settlement/analysis layer, never as an ingest gate. |
| TAG_SUB_SPAM | Creators bursting just under spam threshold | Not junk (telemetry tag only) | rolling counter check: 40–59 [Assumption] requests per rolling 10 minutes. | Quietly lowering the ratified 60+ / 10-minute spam threshold violates pre-registration and risks dropping active retail power users or batch traffic. Tag for concentration analysis; do not exclude. |
| EX_EXTREME_LEGS | Very large leg_count | Extreme-tail conditional only | integer check: `leg_count > 12 [Assumption]`. | Kalshi imposes no hard leg cap, and medium-large retail lotteries (e.g., 5–10 legs [Assumption]) often carry high retail vig. Only extreme tails create severe tail-probability model error, $0.0001 grid rounding distortion, and JSON memory bloat. Keep unless ratified out or under memory shed-load. |

### Additional Classes to Add to the Taxonomy

| Class ID | Added Class | Cheap First-Sight Detection | Why It Matters for a NO-Side Combo Quoter |
|---|---|---|---|
| EX_NON_COMBO | Single-leg or malformed RFQs | `leg_count < 2`, empty `leg_market_ids`, duplicate market IDs within one RFQ, or `target_cost <= $0.00 [Assumption]`. | Kalshi's RFQ feed broadcasts single-market RFQs alongside MVE combos; malformed or single-leg payloads are not combo flow and would corrupt leg-count and edge statistics if counted as combos. |
| TAG_BATCH_CHILD | Kalshi RFQ batch children | string match: `creator_id == BATCH_PLACEHOLDER_ID`. | Kalshi assigns a shared placeholder `rfq_creator_id` to all batch children, enforces a 30-second quote window, and can void confirmed quotes if another leg in the batch fails. Treating the placeholder as one creator destroys concentration stats and trips the spam flag. Exempt from spam counting; tag and price as a batch, not as independent flow. |
| TAG_SGP_CORRELATED | Same-Game Parlays (intra-event correlated legs) | collision check on event prefixes parsed from `leg_market_ids` (or shared `(series, event_start_time)`). | Kalshi supports SGPs. Not UI junk, but if Beezy's pricer assumes independent legs, positively correlated SGPs will systematically overstate NO-side edge. Tag at ingest; price with a correlation haircut or exclude from the pooled edge until the model handles correlation. |
| TAG_PREFIX_LADDER | Non-$10.00 UI builder leg-addition chains | check against creator's last RFQ within 15s [Assumption]: `prev.target_cost == curr.target_cost` and `prev.leg_market_ids` is a strict subset of `curr.leg_market_ids`. | If a user types a custom stake (e.g., $25.00 [Assumption]) before adding legs, each intermediate click generates a non-$10.00 preview RFQ. Start as telemetry-only; promote to exclusion only after empirical verification. |
| TAG_LONG_HORIZON | Far-future / multi-week horizon combos | `max(event_start_times) - ingest_ts > 7 days [Assumption]` (note: Kalshi generally opens combo markets within 7 days of an event). | Combos spanning distant events cannot settle inside the 72-hour decision read and tie up maker collateral (1–12 hours after the last leg resolves). Keep threshold strictly above 7 days [Assumption] so Wednesday-to-Sunday NFL combos are never affected. |

## 2. Filter Design & Ingest Specification

### Mandatory Reconciliation Fix (Exposed in Tonight's Numbers)

In the first 15 minutes, 1,091 observed = 841 denominator + 250 excluded, yet 227 exact-$10.00 previews + 32 denominator-excluded series = 259 — meaning 9 records belonged to both exclusion classes (227 + 32 - 250 = 9). To guarantee exact daily reconciliation without double-counting, the ingest pipeline must enforce a deterministic, mutually exclusive primary-class waterfall: every RFQ gets exactly one `primary_class`, plus a full overlap bitmask recording every flag it matched.

Observed = Admitted_Fires + Denom_Not_Fired (Window-1 Denominator) + Σ_{c ∈ C_excl} Excluded_Primary_c

### Class Dispositions & Safe Evaluation Order

Execute stages strictly top-to-bottom. Cheap stateless checks run before stateful lookups so junk never touches the pricer or the settlement-key pipeline.

| Order | Stage / Class ID | Action (Normal Mode: < 350 MB [Assumption]) | Action (Tier-1 Filter: 350–420 MB [Assumption]) | Action (Tier-2 Shed: > 420 MB [Assumption]) | Complexity |
|---|---|---|---|---|---|
| 0 | EX_MALFORMED (corrupt JSON / missing required fields) | Drop payload; counter-only | Drop payload; counter-only | Drop payload; counter-only | O(1) |
| 1 | EX_NON_COMBO (`leg_count < 2` or `target_cost <= 0 [Assumption]`) | Keep full + tag (shadow) | Counter-only | Drop payload; counter-only | O(1) |
| 2 | EX_NON_SPORTS (any leg outside sports allowlist) | Keep full + tag (shadow) | Counter-only + 1-in-50 [Assumption] sample | Counter-only + 1-in-100 [Assumption] sample | O(k) |
| 3 | EX_EXCLUDED_SERIES (ratified excluded series: CFB game, NBA Q1, etc.) | Keep full + tag (shadow) | Counter-only + 1-in-20 [Assumption] sample | Counter-only + 1-in-50 [Assumption] sample | O(1) |
| 4 | Spam State Update (side effect, not an exit) | Update creator rolling 10-min counter (skip if TAG_BATCH_CHILD) | Same | Same | O(1) |
| 5 | EX_PREVIEW_10 (`target_cost == $10.00` exact) | Keep full + tag (shadow) | Counter-only + 1-in-20 [Assumption] sample | Counter-only + 1-in-50 [Assumption] sample | O(1) |
| 6 | EX_SPAM_CREATOR (60+ / rolling 10m across 2 consecutive windows; exempt TAG_BATCH_CHILD) | Keep full + tag (shadow) | Counter-only + 1-in-10 [Assumption] sample | Counter-only + 1-in-50 [Assumption] sample | O(1) |
| 7 | EX_POST_START (only if pre-reg excludes live combos; else telemetry tag) | Keep full + tag | Counter-only + 1-in-20 [Assumption] sample (if excluded) / Keep full (if in-scope) | Same as Tier-1 | O(k) |
| 8 | EX_DUP_RETRY (identical creator+legs+cost within 30s [Assumption]; exempt TAG_BATCH_CHILD) | Keep full + tag | Keep full + tag | Counter-only + 1-in-10 [Assumption] sample (only if ratified) | O(1) |
| 9 | Non-Excluding Tags (`TAG_MICRO_COST`, `TAG_SUB_SPAM`, `TAG_SGP_CORRELATED`, `TAG_BATCH_CHILD`, `TAG_PREFIX_LADDER`, `TAG_LONG_HORIZON`, `EX_EXTREME_LEGS`) | Keep full + attach bitmask | Keep full + attach bitmask | Keep full + attach bitmask | O(k) |
| 10 | Window-1 Denominator Survivor | Write full v2 record; run pricer & settlement-key pipeline | Write full v2 record; run pricer & settlement-key pipeline | Write full v2 record; run pricer & settlement-key pipeline | Pricer |

Two critical ordering invariants:

1. Precedence between EX_EXCLUDED_SERIES (Order 3) and EX_PREVIEW_10 (Order 5): Placing EX_EXCLUDED_SERIES first keeps the preview-noise rate strictly scoped to eligible sports series; placing EX_PREVIEW_10 first isolates UI noise globally. Either order is valid, provided it is frozen once before Window-1 closes and never changed mid-window.
2. Spam State Update (Order 4) before EX_PREVIEW_10 (Order 5): Confirm whether the ratified 60+ / 10-minute spam definition counts raw requests or post-preview requests. If it counts raw in-scope requests, the update must run before EX_PREVIEW_10 exits so that filtering previews early does not silently change who trips the spam flag. If the definition is post-preview, move the update to after Order 5. Either way, freeze it and document it.

### What Must Never Be Filtered (Even Under Memory Pressure)

- Any Window-1 denominator-eligible record (in-scope sports series, non-preview, non-spam): Shedding denominator records directly falsifies the denominator, the fire rate, and the pooled edge — the exact quantities the GO/NO-GO decision is gated on.
- All admitted fires and their settlement keys: Directly govern the >= 25 NFL / >= 40 total fire gates and the +4.0c / +6.0c edge thresholds.
- Non-fired denominator records (pricer passes/rejects): Required to compute fire conversion rate (tonight: 34 / 841 ≈ 4.0%), diagnose book-coverage gaps, and preserve exact reconciliation.
- Daily/hourly reconciliation counters, overlap bitmasks, and system-health watermarks: Occupy kilobytes (< 1 MB [Assumption]); losing them makes any downstream count unverifiable.
- Bounded 1-in-N audit samples of excluded classes: Essential to detect silent upstream drift (e.g., if Kalshi alters its $10.00 preview behaviour or shifts series naming conventions).
- All pre-registered NFL flow: NFL is the binding sample bottleneck (>= 25 fires, +6.0c bar). If extreme OOM pressure ever forces triage beyond Tier-2, flush tape synchronously to disk and shed non-NFL flow first — never NFL.

## 3. Bias Risk & Provably Lossless Measurement

### How Ingest Filtering Can Bias Measurement

- Exact-$10.00 censoring of real retail bets: Retail users naturally bet round $10.00 stakes. Filtering all exact-$10.00 RFQs conflates UI leg-add previews with genuine $10.00 submissions, biasing the denominator downward, overstating average stake size, and potentially excluding the segment where $10.00 tickets carry wider NO-side edge than larger stakes.
- Batch-child placeholder distortion of concentration & spam: Kalshi's shared placeholder `rfq_creator_id` on batch children aggregates many distinct users under one ID. If fed into the 60+ / 10-minute spam gate, normal batch traffic will trip the spam flag — simultaneously erasing legitimate flow from the denominator and inflating creator-concentration statistics.
- Peak-hour selection bias under reactive shedding: If filtering activates dynamically only when RAM crosses a threshold, the filtered population is not a random sample of the day — it is the peak-hour, high-velocity population. Sunday NFL peak flow would be disproportionately censored, biasing pooled edge and fire counts downward exactly when the sample matters most.
- Look-ahead and liquidity-survivorship bias: Excluding RFQs that lack a two-sided book or cancel quickly conditions the denominator on future information (book arrival, cancel arrival) that was not available at `rfq_created`. This selects for liquid, patient flow and overstates executable edge.
- Double-counting drift: Non-exclusive exclusion counters (like tonight's 227 + 32 = 259 vs 250) silently break additive reconciliation and make daily flow trends non-comparable whenever overlap rates shift.

### Provably Lossless Reconciliation & Sampling Architecture

- Deterministic Hash-Based 1-in-N Audit Sampling: Instead of random draws, sample excluded records deterministically via `uint64(sha256(rfq_id || salt)) % N == 0` using class-specific strata (e.g., N = 20 [Assumption] for EX_PREVIEW_10 and EX_EXCLUDED_SERIES, N = 10 [Assumption] for EX_SPAM_CREATOR, N = 50 [Assumption] for EX_NON_SPORTS). Stateless (zero RAM overhead), reproducible across replays, and yields unbiased Horvitz-Thompson population estimates (T̂_c = N_c Σ_{i ∈ S_c} y_i) with exact confidence bounds.
- Bias audit on EX_PREVIEW_10: Run the pricer offline on the 1-in-20 [Assumption] sample of exact-$10.00 records, splitting standalone $10.00 RFQs (not followed within 30s [Assumption] by an L+1 leg combo from the same creator) from leg-builder clicks. This mathematically bounds how much real $10.00 edge is hidden inside the preview bucket.
- Dual-Accounting Ledger (Waterfall + Bitmask Histogram): Maintain a per-UTC-day (and per-hour) counter struct storing:
  - Exact mutually exclusive primary counts (observed, admitted_fires, denom_not_fired, and excluded_primary[c] for every class c), with an automated assertion checking equality on every hourly flush.
  - A 16-bit [Assumption] overlap bitmask histogram (counting occurrences of every observed flag combination, e.g., EX_PREVIEW_10 | EX_EXCLUDED_SERIES = 9 in tonight's first 15 minutes). Memory footprint is bounded by a few dozen active bitmask combinations (< 64 KB [Assumption]).
- Shadow-Mode Verification Through Window-1: Because the container sits at ~220 MB / 512 MB (~43% derived from 220/512) and ~2% CPU, run the full classifier in shadow mode during the entire 72-hour Window-1 (write every record at full fidelity with primary_class and flag_bitmask appended). Reconcile the live in-memory counter ledger against offline tape scans to prove zero discrepancy before enabling any counter-only mode.
- Sequence-Gap & Mode-Transition Audit Trail: Log WebSocket/FIX sequence gaps (MsgSeqNum), process restarts, and any NORMAL -> TIER1 -> TIER2 transitions into the daily ledger footer. Any interval with unrecovered sequence loss is explicitly flagged as non-reconciling — never silently interpolated.

## 4. Interim Read: Wednesday NBA/NHL Night (~6,000 RFQs)

### Decision-Useful Measurements to Run First

- Reconciliation & Plumbing Audit (Tape Integrity): Verify exact reconciliation across the full ~1.4-hour (~6,049 RFQs) and full Wednesday session; resolve the 9-record overlap between EX_PREVIEW_10 and EX_EXCLUDED_SERIES into the canonical waterfall order. Audit clock integrity (ingest_ts vs created_ts vs event_start_times), duplicate rfq_ids, WebSocket disconnects, and container memory slope (MB per 1,000 RFQs [Assumption]) to forecast whether Sunday NFL volume (e.g., 3x–5x [Assumption] midweek rate) will approach the 512 MB ceiling.
- Traffic Anatomy & Concentration Baseline: Full-night shares of EX_PREVIEW_10 (checking stability vs the initial ~21%), EX_EXCLUDED_SERIES, EX_NON_SPORTS, pre-game vs in-play (EX_POST_START), and SGP vs cross-game combos. Creator concentration (top-1, top-5, top-10 [Assumption] shares of denominator flow and fires), max creator velocity relative to the 60+ / 10-minute spam ceiling, and presence of Kalshi's batch-child placeholder ID.
- Exact-$10.00 purity check: Because full tape is banked tonight, measure what share of exact-$10.00 RFQs are true leg-builder steps (followed within 30s [Assumption] by a leg_count + 1 combo from the same creator) vs standalone terminal requests.
- Pricer Conversion Funnel & Model Sanity Checks: Decompose the non-fired denominator (807 of 841, or ~96.0% in the first 15 minutes): break out failures by reason — insufficient edge, missing two-sided leg book, unmodelled correlation (SGP), or stale underlying data. Inspect the upper tail of ex-ante edge on tonight's admitted fires (e.g., any fire claiming > +20.0c [Assumption] edge). Extreme positive outliers on day one more often indicate stale underlying books, inverted side mapping, unpriced correlation, or a pricer bug (e.g., a fair-value error exceeding 0.07 × p × (1 - p)) than genuine alpha. Profile admitted fires by leg_count, target_cost bucket, and sport (NBA vs NHL).
- End-to-End Settlement Pipeline Smoke Test: After Wednesday's NBA/NHL games finish and Kalshi settles combos (1–12 hours after the final leg resolves), verify 100% settlement-key matching for tonight's fires — specifically, confirm no fire is orphaned (no matching settlement), no settlement is double-counted, and the settlement-key join survives the full lifecycle from RFQ to payout.

### Conclusions That Would Be Premature

- Making any GO/NO-GO inference on pooled edge or sport viability: Zero NFL observations exist until Sunday, so the >= 25 NFL fires gate and the +6.0c NFL edge bar are unmeasured. Even if NBA/NHL fires exceed 40 tonight, a single midweek slate has high intra-slate correlation and cannot stand in for a 72-hour cross-sport read.
- Drawing alpha conclusions from Wednesday's realized win/loss outcomes: Dozens of NO-side combo fires are far too few for realized P&L to distinguish edge from variance; ex-ante edge is the decision variable, not one night's settlements.
- Extrapolating Wednesday flow rates, ticket sizes, or creator concentration to Sunday NFL: NFL exhibits different creator mix, stake distribution, and peak-hour burstiness; Wednesday NBA/NHL is a plumbing baseline, not a volume forecast.
- Ratifying new exclusion filters (e.g., dropping micro-stakes, capping leg counts, or lowering spam thresholds) on one night of data: Any new exclusion changes the pre-registered denominator definition and must wait for the 72-hour read, with shadow-mode evidence.
- Equating recorded ex-ante edge with executable live edge: Observing an RFQ that the pricer would quote NO on is not the same as winning the quote race, filling at that price, and surviving adverse selection; live execution slippage is unmeasured until real-money quoting begins.

---

End of Gemini response (per the browser transcription; the page also displayed
source-citation chips attached to two passages in Sections 3/4 — UI citations,
not body text).


---

# FOLLOW-UP — same Neon High thread, Nov 25, 2026, 11:37–11:41 PM CT (runtime-measured)

Iggy's follow-up carried: the measured junk census (6,587 observed over 92.5 min),
the interim read's two definition gaps, and Luc's staleness ruling ("taper the Kelly
percentage in 15 min intervals"). Five questions: (1) concrete taper schedule,
(2) bounded-fire treatment, (3) unmappable disposition, (4) non-sports denominator
fix now or later, (5) waterfall/never-filter revisions. Verbatim below; two cells
were truncated in Gemini's own page rendering (noted inline by the transcription);
nothing was invented to fill them.

---

# Follow-up response — Gemini (Neon High)

## 1. Kelly Taper Schedule by Book-Age Bucket

Define `book_age_min` as the maximum (worst-leg) fair-book age across all priced legs in the combo at `rfq_created` (matching tonight's 455s, or 7.6 min derived from 455 / 60, metric). Because the fair book rebuilds roughly every 15 minutes, 0–15 min is normal operating cadence rather than degradation; adverse selection spikes when a leg misses consecutive rebuilds while Kalshi's 0.6s-fresh leg quotes have already repriced.

Let f₀ be the base fractional Kelly scalar (0.25x full Kelly [Assumption], standard variance and model-error protection for correlated props). Apply multiplier m(bucket) to both grading and live sizing:

| Worst-Leg Book Age | (a) Decision-Read Grading Weight (w) | (b) Live Sizing Multiplier (m) | Effective Live Kelly (at f₀ = 0.25x [Assumption]) | Operational State |
|---|---|---|---|---|
| 0–15 min | 1.00 [Assumption] | 1.00 × f₀ [Assumption] | 0.250x [Assumption] | Normal rebuild cycle |
| 15–30 min | 0.50 [Assumption] | 0.50 × f₀ [Assumption] | 0.125x [Assumption] | 1 missed rebuild; moderate drift risk |
| 30–45 min | 0.25 [Assumption] | 0.25 × f₀ [Assumption] | 0.0625x [Assumption] | 2 missed rebuilds; elevated snipe risk |
| 45–60 min | 0.00 [Assumption] | 0.00 [Assumption] (no quote) | 0.000x [Assumption] | 3 missed rebuilds; likely stalled/pulled feed |
| 60+ min | 0.00 [Assumption] | 0.00 [Assumption] (no quote) | 0.000x [Assumption] | Hard dead-man cutoff |

**Where it reaches zero (45+ min):** Cut both live sizing and primary GO/NO-GO grading to 0.00 [Assumption] at 45 minutes (both 45–60 and 60+), not 60. Three missed 15-minute rebuild cycles on NFL player props usually means an upstream book pulled a line (injury/inactivity/news) while Kalshi's 0.6s quotes have already repriced. Keeping primary grading weights identical to live sizing guarantees Window-1 grades the strategy that would actually be traded (no look-ahead grading of untradeable edge). Report a sensitivity line with 45–60 min weighted at 0.10 [Assumption] solely to confirm sensitivity.

**(a) Decision-read grading formulas:** Compute taper-weighted pooled ex-ante edge and effective fire count: ē_taper = Σᵢ wᵢ·eᵢ / Σᵢ wᵢ, N_eff = Σᵢ wᵢ. Require ē_taper to clear +4.0c pooled / +6.0c NFL and N_eff to clear 25 NFL / 40 total (so 4 fires in 30–45 min at 0.25 [Assumption] contribute 1.0 effective fire, not 4).

**(b) Live sizing translation on Kalshi RFQs:** On Kalshi, RFQ makers cannot quote partial size — every quote is all-or-nothing at the requested contracts_fp or target_cost_dollars. Therefore, the tapered Kelly fraction operates as a quote/pass exposure ceiling: MaxRiskDollarsᵢ = (mᵢ · f₀ · f_Kelly*(eᵢ, pᵢ)) × Bankroll. Quote only if the RFQ's full NO-side collateral requirement is ≤ MaxRiskDollarsᵢ; otherwise pass.

**Recording fires past zero (45+ min):** Yes — bank at full fidelity under a distinct disposition FIRE_STALE_ZERO_SIZE, never as ADMITTED_FIRE. They must be excluded from N_eff and ē_taper, but retained for flow statistics, denominator reconciliation, and to quantify exact opportunity cost of the 15-minute rebuild interval.

## 2. Bounded Fires: Treatment & Grading Spec

**Ruling: Enforce a hard cap at 3 unpriced legs (unpriced_legs <= 3) for ADMITTED_FIRE, and split 4+ into a separate shadow class (FIRE_BOUNDED_OVER_CAP). Do not use an edge haircut to admit 4+ unpriced-leg fires.**

### Why Hard Cap Beats an Edge Haircut

- Enforces the existing contract: The pricer's own documented limit is 3, and 2–3 is the outer boundary of graded history. Tonight's 62 fires at 4–11 unpriced legs are a cap-enforcement bug, not a validated regime.
- Higher apparent edge (+9.27c vs +7.44c) is ambiguous until settled: It may reflect genuine long-shot retail vig (since 10+ leg combos are 1/3 of fires), or unmodeled positive same-game correlation / compounding default-probability error across 4–11 unseen legs. Inventing a per-leg edge haircut without settled data creates false precision.
- Sample size is not binding: Enforcing unpriced_legs <= 3 on tonight's 92.5-minute window still leaves 115 admitted NFL fires (177 - 62: 66 fully priced + 49 with 1–3 unpriced legs) — already 4.6x (115 / 25) the 25-fire NFL gate.

### Specification & Grading Matrix

| Unpriced Leg Count | Disposition | Pricer Requirement | Window-1 GO/NO-GO Grading | Eventual Live Sizing |
|---|---|---|---|---|
| 0 (66 tonight: 177 - 111) | ADMITTED_FIRE (Tier A) | Full fair-book pricing | Full weight (from staleness taper); must be reported standalone | 1.00 × [Assumption] staleness-tapered Kelly |
| 1–3 (49 tonight: 111 - 62) | ADMITTED_FIRE (Tier B) | Must verify strict conservative upper bound ([Assumption] on unpriced legs; reject if using an assumed default — cell truncated in the page's rendering) | Included in primary pooled count & edge; also reported separately from Tier A | 0.75 × [Assumption] staleness-tapered Kelly (extra cushion for unseen correlation/voids) |
| 4+ (62 tonight) | FIRE_BOUNDED_OVER_CAP | Blocked from quoting; logged with full tape & settlement keys | Excluded from primary GO/NO-GO fire count and pooled edge; graded as standalone R&D cohort post-settlement | 0.00 [Assumption] (disabled until post-Thanksgiving settlements validate calibration) |

**Additional Window-1 guard:** Require the 0-unpriced Tier A subset (+7.44c tonight) to independently clear the +6.0c NFL bar (or show non-negative settlement calibration vs Tier B once Thanksgiving games settle) before [a GO — sentence truncated in the page's rendering].

## 3. Unmappable Flow (83.6%): Counter-Only, Full-Record, or Sampled?

Split REJ_UNMAPPED_TICKER into two structurally different sub-classes before choosing a storage policy:

- **UNMAPPED_PARTIAL (505 RFQs / 7.7%, derived from 5,505 - 5,000):** At least one mapped NFL-prop leg plus unmapped legs. Never drop at ingest — this pool feeds bounded fires (1–3 unpriced legs) and exposes immediate adjacent NFL coverage gaps.
- **UNMAPPED_ALL_LEGS (5,000 RFQs / 75.9%):** Zero mapped legs (NBA, CBB, soccer, tennis). Unpriceable today.

### Trade-Off & Concrete Policy

- Retroactive repricing is mostly illusory here: Banking full v2 RFQ payloads for NBA/CBB/soccer/tennis [records] at the rfq_created timestamp. Without historical books, full payloads only provide demand-sizing telemetry (series volume, stake distribution — passage truncated in the page's rendering).
- Compute vs. storage separation: An O(k) hash-set lookup against mapped tickers short-circuits the pricer immediately at microseconds per RFQ [passage truncated in the page's rendering] (75.9% of traffic). With the box sitting at ~220 MB / 512 MB (292 MB headroom, derived) and ~2% CPU, do not drop full records today.

| Box Regime | UNMAPPED_ALL_LEGS (75.9%) Action | UNMAPPED_PARTIAL (7.7%) Action |
|---|---|---|
| Normal Mode (RAM < 350 MB [Assumption], CPU < 50% [Assumption]) — Active today | Short-circuit pricer; bank slim raw v2 record (skip post-validation computations) + increment per-series counters | Pass to pricer (<= 3 unpriced legs eligible for Tier B; 4+ -> FIRE_BOUNDED_OVER_CAP). |
| Tier-1 Shed (RAM >= 350 MB [Assumption] or CPU >= 50% [Assumption]) | Short-circuit pricer; counter-only (by series/sport prefix) + 1-in-20 [Assumption] deterministic hash sample (sha256(rfq_id) % 20 == 0). | Keep full record; short-circuit pricer immediately if unpriced_legs > 3. |
| Tier-2 Shed (RAM >= 420 MB [Assumption]) | Counter-only (by series/sport prefix) + 1-in-50 [Assumption] deterministic hash sample. | Keep full record for <= 3 unpriced legs; counter-only + 1-in-20 [Assumption] sample for 4+ unpriced legs. |

Using UNMAPPED_ALL_LEGS as the Tier-1 shed valve cuts total tape serialization/writes by ~72% [Assumption] (75.9% × 95%) without touching a single priceable RFQ, while the per-series counters + 1-in-20 [Assumption] sample preserve unbiased coverage-expansion sizing.

## 4. Non-Sports Legs Inside the Denominator (212 Records)

Keep the Window-1 denominator definition frozen; do NOT amend it mid-window. Pricing fail-close is sufficient.

- Zero impact on GO/NO-GO gates: Because 0 of the 212 non-sports records fired, they have zero effect on admitted fire count (177) or pooled ex-ante edge (+8.59c). Their only effect is a 0.16 percentage-point dilution of the secondary fire-to-denominator ratio (177 / 4,840 = 3.66% vs 177 / 4,628 = 3.82%, derived from 6,587 - 1,747 = 4,840).
- Mid-window mutation risk: Patching the live denominator rule mid-72-hour window introduces a step-change [passage truncated in the page's rendering].
- Exact two-step remedy:
  1. Window-1 reporting: Reconcile officially against the frozen pre-registered denominator (denom_v1 = 4,840 tonight), and publish a deterministic offline companion line denom_v1_sports_only = denom_v1 - non_sports_in_denom (4,628 tonight, 4.4% removed, derived from 212 / 4,840).
  2. Window-2 cutover (post-72h read): Promote EX_NON_SPORTS to a formal ingest exclusion (denom_v2) with a logged UTC cutover timestamp.

## 5. Revisions to Filter Waterfall Ordering & Never-Filter List

Tonight's census invalidates five assumptions from the initial design and forces concrete spec changes:

### Critical Changes Driven by Census

1. **Key EX_PREVIEW_10 on the banked preview_10 flag, never target_cost_dollars:** Because target_cost_dollars is null on 45.3% of records (computed post-validation), keying on the dollar field would fail silently on nearly half the stream.
2. **Exempt EMPTY_HASH_CREATOR (116 requests) from spam and dedup:** Kalshi's obscure_creator_id option replaces a requester's public ID with a shared empty-input SHA-256 hash prior to execution. Feeding that shared hash into the 60+ / 10-minute spam gate or (creator, combo) dedup will falsely ban anonymous retail traffic once Sunday NFL volume exceeds 60 anonymous requests per 10 minutes.
3. **Remove EX_EXTREME_LEGS permanently:** Combos with 10+ legs are 27.1% of flow and 1/3 of all fires — core edge flow, not junk.
4. **Remove EX_POST_START from the active waterfall until instrumented:** event_commence_time is 100% null. Log a blocking pre-live engineering ticket to hydrate event start times from Kalshi market/event metadata before turning on real-money quoting, since live-game sniping cannot be mitigated by fair-book age alone.
5. **Preserve ratified-junk precedence ahead of UNMAPPED_ALL_LEGS:** Ratified junk (26.5%) and unmappable flow (83.6%) overlap by 19.1% (26.5 + 83.6 - 91.0, derived). Running UNMAPPED_ALL_LEGS before EX_PREVIEW_10 or EX_EXCLUDED_SERIES would corrupt the exact out-of-denominator count (1,747).
6. **Flag — do not drop — duplicate fires (11 of 177, or 6.2%, derived):** Because duplicates (242 extra copies, up to 15 from one creator) are re-priced at fresh timestamps, keep them at ingest with is_dup_creator_combo + dup_group_id tags, and report deduplicated unique-combo fires (166 tonight: 177 - 11) alongside raw fires in the GO/NO-GO read so one looping creator cannot artificially satisfy the 25 NFL fire threshold.

### Revised Ingest Waterfall Specification (Strict Top-to-Bottom)

| Order | Stage / Class | Predicate | Window-1 Mode (< 350 MB [Assumption]) | Tier-1 Shed (>= 350 MB [Assumption]) |
|---|---|---|---|---|
| 0 | EX_MALFORMED | Corrupt JSON / missing rfq_id or legs | Counter-only; drop | Counter-only; drop |
| 1 | EX_NON_COMBO | leg_count < 2 | Shadow tag; full record | Counter-only |
| 2 | EX_EXCLUDED_SERIES | Any leg in ratified excluded series (142 + 93 = 235 tonight) | Primary excl; full record (shadow) | Counter-only + 1-in-20 [Assumption] sample |
| 3 | Spam State Update | Rolling 10-min counter (bypass if creator_id == EMPTY_HASH_CREATOR or batch placeholder) | Update state (no exit) | Update state (no exit) |
| 4 | EX_PREVIEW_10 | Banked preview_10 == true (1,512 primary after Stage 2; 93 dual-flagged in bitmask) | Primary excl; full record (shadow) | Counter-only + 1-in-20 [Assumption] sample |
| 5 | EX_SPAM_CREATOR | >= 60 / rolling 10 min across 2 consecutive windows (exempt EMPTY_HASH_CREATOR) | Primary excl; full record (shadow) | Counter-only + 1-in-10 [Assumption] sample |
| 6 | TAG_NON_SPORTS | Any leg outside sports allowlist (212 in-denom tonight) | Tag-only in Window-1 (fail-closed in pricer); promote to EX_NON_SPORTS in Window-2 | Same (promote in Window-2) |
| 7 | UNMAPPED_ALL_LEGS | mapped_legs == 0 (5,000 raw; post-junk subset enters here) | Short-circuit pricer; slim raw v2 + per-series counters | Short-circuit pricer; per-series counters + 1-in-20 [Assumption] sample |
| 8 | TAG_DUP_COMBO | (creator_id, sorted_legs) seen previously (bypass EMPTY_HASH_CREATOR) | Tag is_dup_creator_combo + dup_group_id; pass to pricer | Same |
| 9 | Pricer & Admission Gates | unpriced_legs <= 3 -> ADMITTED_FIRE (if book_age < 45 min [Assumption]) or FIRE_STALE_ZERO_SIZE (>= 45 min); unpriced_legs >= 4 -> FIRE_BOUNDED_OVER_CAP | Full v2 record + settlement keys | Full v2 record + settlement keys |

### Updated Never-Filter List

- All Window-1 denominator-eligible records with mapped_legs >= 1 (including all 10+ leg combos, which drive 1/3 of fires).
- EMPTY_HASH_CREATOR (obscure_creator_id) traffic (116 requests tonight) — never drop via spam or dedup gates.
- UNMAPPED_PARTIAL combos (<= 3 unpriced legs) — directly generate Tier B bounded fires.
- Non-quoting fire cohorts (FIRE_STALE_ZERO_SIZE, FIRE_BOUNDED_OVER_CAP) and duplicate-tagged fires (TAG_DUP_COMBO) — required at full fidelity with settlement keys for flow accounting, rebuild-ROI measurement, bounded [passage truncated in the page's rendering].
- Exact reconciliation ledger & overlap bitmask histogram (preserving the exact 1,512 / 142 / 93 partition) plus 1-in-N [Assumption] audit samples of shed classes.

---

End of follow-up verbatim (per the browser transcription; source-citation chips on
the page are UI elements, not body text).


---

# RECOVERY — same Neon High thread, Nov 26, 2026, 12:00–12:01 AM CT (runtime-measured)

The two passages truncated in the follow-up's page rendering were re-asked in the
same chat and restated in full by Neon. Verbatim:

1. Bounded Fires table — Tier B (1–3 unpriced legs), Pricer Requirement:
Must verify strict conservative upper bound (p̄_u = 1.0 [Assumption] on unpriced legs; reject if using an assumed default < 1.0).

2. Additional Window-1 guard:
Require the 0-unpriced Tier A subset (+7.44c tonight) to independently clear the +6.0c NFL bar (or show non-negative settlement calibration vs Tier B once Thanksgiving games settle) before scaling capital on Tier B.
