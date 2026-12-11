# MAK-02 — RFQ Filter + Grading Specification (RATIFIED)

## 0. Status

- **Status: RATIFIED by Luc, Nov 25, 2026, 11:56 PM CT** ("Yes take care of all of that"). This document is the single specification Luc and the 72-hour decision read execute against for RFQ ingest filtering, fire admission, and grading.
- **Registry item:** MAK-02 kalshi-rfq-filter-and-grading (Kalshi lane of MAK-01, the three-lane maker program).
- **Design source:** RUL-20261125-neon-rfq-filtering (Neon High consult, Nov 25, 2026: initial design 11:31–11:35 PM CT + follow-up 11:37–11:41 PM CT; verbatim at ~/workspace/beezy/argon-rulings/RUL-20261125-neon-rfq-filtering-verbatim.md). **Where the follow-up and the initial design differ, the follow-up supersedes.**
- **Measured sources:** ~/workspace/beezy/rfq-junk-census-2026-11-25.md (92.5-minute census snapshot, 6,587 observed RFQs) and ~/workspace/beezy/rfq-interim-read-2026-11-25.md (90-minute interim snapshot, 6,436 observed RFQs, 177 admitted fires). The two snapshots cover slightly different windows; every worked number below is labeled with its source window and the two are never mixed inside one calculation.
- **Numbers:** every figure Neon introduced that was not in the measured record carries its **[Assumption]** tag, preserved from the ruling. Measured figures are cited to the census or the interim read. No other numbers appear in this spec.

### Luc's rulings incorporated

- **(a) Nov 25, 2026, 9:40 PM CT — ingest filtering doctrine:** if the recorder host cannot hold the full stream, filter at ingest rather than resize; junk classes get counters only; the counts must reconcile exactly.
- **(b) Nov 25, 2026, 11:36 PM CT — staleness:** "We can get sniped on stale data so should just taper the Kelly percentage in 15 min intervals." No binary fresh/stale cutoff; the sizing/grading weight tapers by 15-minute book-age buckets (Section 3).
- **(c) Nov 25, 2026, 11:56 PM CT — ratification + shadow pricing:** the full Neon package is ratified as written below, and shadow-pricing the unpriceable sports flow is approved, flagged as its own class, reference-first, with non-sports legs and no-reference legs fail-closed (Section 5.3).

### Window-1 deployment constraint (binding)

- **Nothing in this spec deploys to the live recorder before the 24-hour clean-banking clock verdict: Nov 26, 2026, 9:58:51 PM CT** (clock started at the production run header, 2026-11-26T03:58:51Z).
- Until that verdict, the classifier defined here runs **shadow/offline only**: it classifies banked tape and appends `primary_class` + flag bitmask in analysis, while the live recorder continues to bank every record at full fidelity, unchanged.
- After the verdict, deployment still follows the shadow-verification rule (Section 7.3): the live in-memory counter ledger must reconcile against offline tape scans with zero discrepancy before any counter-only mode is enabled.

---

## 1. Definitions and banked fields

Classification at ingest is restricted to fields present on the RFQ record at creation. Predicates that require external book state or future lifecycle events are **not** valid ingest filters (they belong to the pricer or the analysis layer). Banked field names below are the tape schema v2 names as measured by the census.

| Term | Meaning / banked source |
|---|---|
| Observed RFQ | Every `rfq` record banked by the recorder. |
| `in_denominator` | Banked boolean; the Window-1 denominator flag. The authoritative partition (Section 6). |
| `preview_10` | Banked boolean flag for the exact-$10.00 preview class. Present on 100% of records. **All preview predicates key on this flag, never on the dollar field** (follow-up §5 change 1). |
| `target_cost_dollars_num` | Banked numeric target cost; **null on 45.33% of records** (census) because it is computed only post-validation. Never a filter key. |
| `excluded_series_class` | Banked field; values measured in the census window: `none` (6,352), `KXNCAAFGAME` (226), `KXNBA1Q` (9). No other values exist in this tape. |
| `creator_id` | Banked creator identifier. The value `e3b0c442…b855` (SHA-256 of the empty string) is the **EMPTY_HASH_CREATOR** bucket: unattributed flow under Kalshi's obscure_creator_id option (116 requests in the census window). |
| `creator_count_10m`, `creator_flagged` | Banked per-record rolling 10-minute creator count and spam flag. Census cross-check: banked max 26 equals the independently recomputed peak (26). |
| `combo_id` | Banked hash of the leg set; the duplicate key together with `creator_id`. |
| `n_legs` | Banked leg count (equals `len(rfq.mve_selected_legs)`). |
| Leg series | Prefix before the first `-` of each `rfq.mve_selected_legs[].market_ticker`. |
| `notes.legs_status[]` | Banked per-leg validation status: `.status` (e.g. `REJ_UNMAPPED_TICKER`, `REJ_LOW_BOOKS`, `REJ_STALE_CONSENSUS`) and `.why` (e.g. `no_game_line`, `no_sport_index`, `sport_not_covered`, `unknown_series`, `no_game`, `no_rung`). |
| Mapped leg | A leg the pricing engine validated against the current fair book. `mapped_legs` = count of legs not carrying `REJ_UNMAPPED_TICKER`. |
| Unpriced leg (on a priced combo) | A leg of a priced combo that carries no fair-book price (bounded-pricing population, Section 4). |
| Book age (`book_age_min`) | Maximum (worst-leg) fair-book age across all priced legs of the combo at `rfq_created`, from the banked leg `age_sec` / `fv_updated_ts`. Interim read: median worst-leg age 455s; fair book rebuilds at roughly 15-minute intervals. |
| `primary_class` | The single mutually exclusive class assigned by the waterfall (Section 2). |
| Flag bitmask | The full set of class flags a record matched, recorded alongside `primary_class` so overlaps are never lost (Section 7.2). |

---

## 2. Ingest waterfall (ratified order)

Execute stages strictly top to bottom. Cheap stateless checks run before stateful lookups, so junk never touches the pricer or the settlement-key pipeline. Each RFQ exits with exactly one `primary_class` plus its full flag bitmask.

**Modes.** Window-1 Mode is the only mode active in Window 1: every record is kept at full fidelity with its class tagged (shadow). Tier-1 Shed and Tier-2 Shed are memory-pressure modes that exist only under Luc's ruling (a); their thresholds are RAM < 350 MB [Assumption] (Window-1 Mode), ≥ 350 MB [Assumption] (Tier-1), ≥ 420 MB [Assumption] (Tier-2), with CPU < 50% [Assumption] as the Normal-mode companion bound in the unmappable policy (Section 5). Audit samples in shed modes are deterministic: `uint64(sha256(rfq_id || salt)) % N == 0` per class stratum.

| Order | Stage / class | Predicate (banked fields) | Window-1 Mode | Tier-1 Shed |
|---|---|---|---|---|
| 0 | EX_MALFORMED | Corrupt JSON, or missing `rfq_id` or legs | Counter-only; drop payload | Counter-only; drop payload |
| 1 | EX_NON_COMBO | `n_legs < 2` | Shadow tag; full record | Counter-only |
| 2 | EX_EXCLUDED_SERIES | `excluded_series_class != 'none'` (measured values: KXNCAAFGAME, KXNBA1Q) | Primary exclusion; full record (shadow) | Counter-only + 1-in-20 [Assumption] sample |
| 3 | Spam State Update | Rolling 10-minute counter over (`creator_id`, `created_ts`); **bypass when `creator_id` is EMPTY_HASH_CREATOR or the batch placeholder** | Update state (no exit) | Update state (no exit) |
| 4 | EX_PREVIEW_10 | Banked `preview_10 == true` — never `target_cost_dollars_num` | Primary exclusion; full record (shadow) | Counter-only + 1-in-20 [Assumption] sample |
| 5 | EX_SPAM_CREATOR | `creator_count_10m` ≥ 60 per rolling 10 minutes sustained across 2 consecutive windows (the ratified rule; banked as `creator_flagged`); **EMPTY_HASH_CREATOR exempt** | Primary exclusion; full record (shadow) | Counter-only + 1-in-10 [Assumption] sample |
| 6 | TAG_NON_SPORTS | Any leg series (from `rfq.mve_selected_legs[].market_ticker`) ending in `15M`, or in the daily-financial set {KXBTCD, KXETHD, KXSOLD, KXXRPD, KXDOGED} — the census detection rule for legs outside the sports allowlist | **Tag only in Window 1**; the pricer fail-closes these combos (never priced, no defaults). Promoted to a formal exclusion at the Window-2 cutover (Section 6.3) | Same (promote in Window-2) |
| 7 | UNMAPPED_ALL_LEGS | `mapped_legs == 0`: every leg carries `notes.legs_status[].status == 'REJ_UNMAPPED_TICKER'` | Short-circuit pricer; bank slim raw v2 record (skip post-validation computations) + per-series counters | Short-circuit pricer; per-series counters + 1-in-20 [Assumption] sample |
| 8 | TAG_DUP_COMBO | (`creator_id`, `combo_id`) seen previously; **bypass EMPTY_HASH_CREATOR** | Tag `is_dup_creator_combo` + `dup_group_id`; pass to pricer (flag, never drop) | Same |
| 9 | Pricer & Admission Gates | Admission per Sections 3–4: `unpriced_legs <= 3` → ADMITTED_FIRE (Tier A/B) if `book_age < 45 min` [Assumption], else FIRE_STALE_ZERO_SIZE; `unpriced_legs >= 4` → FIRE_BOUNDED_OVER_CAP | Full v2 record + settlement keys | Full v2 record + settlement keys |

### Ordering invariants (frozen for Window 1; never changed mid-window)

1. **Ratified-junk precedence ahead of UNMAPPED_ALL_LEGS.** Ratified junk (26.52%, census) and unmappable flow (83.57%, census) overlap by 19.1% (derived in the follow-up). Running Stage 7 before Stages 2/4 would corrupt the exact out-of-denominator count (1,747, census).
2. **EX_EXCLUDED_SERIES (Stage 2) before EX_PREVIEW_10 (Stage 4).** This keeps the preview-noise rate scoped to eligible sports series and reproduces tonight's measured partition exactly (Section 7.2).
3. **Spam State Update (Stage 3) before EX_PREVIEW_10 (Stage 4).** The ratified spam definition counts raw in-scope requests; updating the counter before previews exit guarantees filtering previews early can never change who trips the spam flag.
4. **EX_POST_START is NOT in the active waterfall.** Removed by the follow-up (§5 change 4) until event start times are instrumented: the banked `earliest_commence_ts` and `mins_to_tip_min` are null on 100% of records (census). See the Window-2 cutover list (Section 6.3).
5. **EX_EXTREME_LEGS is removed permanently** (follow-up §5 change 3): combos with 10+ legs are 27.13% of observed flow and 97 of 296 fires (32.8%) in the census window — core edge flow, not junk.
6. **Classes the initial design proposed that the follow-up and census dispose of as follows:** EX_DUP_RETRY (sub-30s identical resubmission) is superseded by TAG_DUP_COMBO (Stage 8: flag, never drop — copies are re-priced at their own timestamps and 11 extra copies in the census window are fires). DOWNSTREAM_NO_BOOK is a pricer rejection (`REJ_LOW_BOOKS` in `notes.legs_status`), never an ingest class. LIFECYCLE_FAST_CANCEL is not an ingest filter (impossible at first sight; look-ahead bias) and is additionally unmeasurable in this tape — no cancel/expire outcome is banked (census class 9). TAG_MICRO_COST, TAG_SUB_SPAM, TAG_SGP_CORRELATED, TAG_BATCH_CHILD, TAG_PREFIX_LADDER, TAG_LONG_HORIZON remain **non-excluding telemetry tags** attached with the bitmask; none of them exits the waterfall.

---

## 3. Staleness: the Kelly taper (Luc's ruling (b), schedule per RUL-20261125 follow-up §1)

`book_age_min` is the worst-leg fair-book age (Section 1). Because the fair book rebuilds roughly every 15 minutes, 0–15 min is normal operating cadence, not degradation; adverse selection spikes when a leg misses consecutive rebuilds while Kalshi's leg quotes (median age 0.6s at fire time, interim read) have already repriced.

Base scalar: f₀ = 0.25x full Kelly [Assumption]. The bucket multiplier m(bucket) applies identically to grading weight w and to live sizing, so Window 1 grades the strategy that would actually be traded.

| Worst-leg book age | Grading weight w | Live sizing multiplier m | Effective live Kelly (at f₀ = 0.25x [Assumption]) | State |
|---|---|---|---|---|
| 0–15 min | 1.00 [Assumption] | 1.00 × f₀ [Assumption] | 0.250x [Assumption] | Normal rebuild cycle |
| 15–30 min | 0.50 [Assumption] | 0.50 × f₀ [Assumption] | 0.125x [Assumption] | 1 missed rebuild; moderate drift risk |
| 30–45 min | 0.25 [Assumption] | 0.25 × f₀ [Assumption] | 0.0625x [Assumption] | 2 missed rebuilds; elevated snipe risk |
| 45–60 min | 0.00 [Assumption] | 0.00 [Assumption] (no quote) | 0.000x [Assumption] | 3 missed rebuilds; likely stalled/pulled feed |
| 60+ min | 0.00 [Assumption] | 0.00 [Assumption] (no quote) | 0.000x [Assumption] | Hard dead-man cutoff |

- **Zero point: 45 minutes** [Assumption] for both grading and live sizing (three missed rebuild cycles on NFL player props usually means an upstream book pulled a line while Kalshi's quotes repriced). A sensitivity line with the 45–60 min bucket weighted at 0.10 [Assumption] is reported alongside the primary grade, solely to confirm sensitivity.
- **Grading formulas (decision read):**
  - Taper-weighted pooled ex-ante edge: **ē_taper = Σᵢ wᵢ·eᵢ / Σᵢ wᵢ**, over admitted fires, with eᵢ the fire's ex-ante edge in cents (spec formula: (1 − p_yes_true) × 100 − no_bid × 100 − taker_fee_per_contract × 100, from banked fields; interim read verified this equals banked `ev_per_contract` − fee on every fire).
  - Effective fire count: **N_eff = Σᵢ wᵢ** (four fires in the 30–45 bucket at 0.25 [Assumption] contribute 1.0 effective fire, not 4).
  - Bars: ē_taper must clear **+4.0c pooled / +6.0c NFL**, and N_eff must clear **25 NFL / 40 total** (the ratified spec GO bars).
- **Live-sizing translation:** Kalshi RFQ quotes are all-or-nothing at the requested `contracts_fp` / `target_cost_dollars` — a maker cannot quote partial size. The tapered Kelly fraction therefore operates as a **quote/pass exposure ceiling**: MaxRiskDollarsᵢ = (mᵢ · f₀ · f_Kelly*(eᵢ, pᵢ)) × Bankroll. Quote only if the RFQ's full NO-side collateral requirement is ≤ MaxRiskDollarsᵢ; otherwise pass. (Live quoting remains behind Luc's explicit go; this spec authorizes no live orders.)
- **FIRE_STALE_ZERO_SIZE:** a fire whose worst-leg book age is ≥ 45 min is banked at full fidelity under this distinct disposition, never as ADMITTED_FIRE. It is excluded from N_eff and ē_taper, and retained for flow statistics, denominator reconciliation, and quantifying the opportunity cost of the 15-minute rebuild interval.

---

## 4. Admission classes (follow-up §2)

**Cap rule (ratified): a hard cap at 3 unpriced legs for ADMITTED_FIRE. No edge haircut admits a 4+ fire.** Tonight's over-cap fires are a cap-enforcement defect against the pricer's own documented limit of 3, not a validated regime; and the higher apparent edge of the over-cap population (+9.27c bounded vs +7.44c fully priced, interim read) is ambiguous until settled (possible unmodeled same-game correlation / compounding error across unseen legs).

| Unpriced legs | Disposition | Window-1 GO/NO-GO grading | Eventual live sizing |
|---|---|---|---|
| 0 | **ADMITTED_FIRE — Tier A** | Full taper weight; **reported standalone** (Tier A guard below) | 1.00 × [Assumption] staleness-tapered Kelly |
| 1–3 | **ADMITTED_FIRE — Tier B** | Included in the primary pooled count and edge; also reported separately from Tier A | 0.75 × [Assumption] staleness-tapered Kelly |
| 4+ | **FIRE_BOUNDED_OVER_CAP** | Excluded from the primary fire count and pooled edge; graded as a standalone R&D cohort post-settlement; blocked from quoting, logged with full tape + settlement keys | 0.00 [Assumption] (disabled until post-Thanksgiving settlements validate calibration) |

- **Worked example (interim window):** 177 admitted fires = 66 Tier A (0 unpriced) + 49 Tier B (1–3 unpriced) + 62 FIRE_BOUNDED_OVER_CAP (4–11 unpriced). Enforcing the cap leaves 115 admitted fires — 4.6x the 25-fire NFL gate, so sample size is not binding.
- **Deduplicated fire counts:** the decision read reports deduplicated unique-combo fires alongside raw fires (interim window: 166 unique vs 177 raw; 11 duplicate copies are fires, census), so one looping creator cannot artificially satisfy the 25-fire NFL threshold.
- **Tier A standalone guard:** the Tier A subset (+7.44c mean in the interim window) must independently clear the +6.0c NFL bar (or show non-negative settlement calibration vs Tier B once Thanksgiving games settle) before scaling capital on Tier B (consequence recovered from Neon Nov 26, 2026; see Section 8).

---

## 5. Unmappable policy (follow-up §3) and the shadow-pricing class (Luc's ruling (c))

### 5.1 The split

`REJ_UNMAPPED_TICKER` flow splits into two structurally different sub-classes (census window: 5,505 RFQs, 83.57% of observed, carry ≥1 unmapped leg):

- **UNMAPPED_PARTIAL** — 505 RFQs (7.7%, derived in the follow-up from 5,505 − 5,000): at least one mapped leg plus unmapped legs. **Never dropped at ingest** in any regime: this pool feeds Tier B bounded fires and exposes adjacent coverage gaps.
- **UNMAPPED_ALL_LEGS** — 5,000 RFQs (75.91% of observed, census): zero mapped legs (tonight: NBA, NCAAMB, soccer, tennis demand against an NFL-props book). Unpriceable by the fair book today.

Retroactive repricing of banked UNMAPPED_ALL_LEGS payloads is mostly illusory: without historical books for those sports, full payloads provide demand-sizing telemetry (series volume, stake distribution), not prices. The compute saving is real and separate: a hash-set lookup against mapped tickers short-circuits the pricer immediately for this class.

### 5.2 Policy by box regime

| Regime | UNMAPPED_ALL_LEGS | UNMAPPED_PARTIAL |
|---|---|---|
| Normal (RAM < 350 MB [Assumption], CPU < 50% [Assumption]) — active today | Short-circuit pricer; bank slim raw v2 record (skip post-validation computations) + per-series counters | Pass to pricer (≤3 unpriced legs eligible for Tier B; 4+ → FIRE_BOUNDED_OVER_CAP) |
| Tier-1 Shed (RAM ≥ 350 MB [Assumption] or CPU ≥ 50% [Assumption]) | Short-circuit pricer; counter-only (by series/sport prefix) + 1-in-20 [Assumption] deterministic hash sample (`sha256(rfq_id) % 20 == 0`) | Keep full record; short-circuit pricer immediately if unpriced legs > 3 |
| Tier-2 Shed (RAM ≥ 420 MB [Assumption]) | Counter-only (by series/sport prefix) + 1-in-50 [Assumption] deterministic hash sample | Keep full record for ≤3 unpriced legs; counter-only + 1-in-20 [Assumption] sample for 4+ unpriced legs |

Used as the Tier-1 shed valve, UNMAPPED_ALL_LEGS cuts total tape serialization/writes by ~72% [Assumption] without touching a single priceable RFQ, while per-series counters plus the hash sample preserve unbiased coverage-expansion sizing.

### 5.3 The shadow-pricing class (approved by Luc, ruling (c))

- **Definition:** sports combos the fair book cannot price (in practice, UNMAPPED_PARTIAL combos beyond bounded pricing and UNMAPPED_ALL_LEGS sports combos) may be priced **in shadow only**, under a distinct disposition class defined by this spec: **SHADOW_PRICED**. A SHADOW_PRICED record is never an ADMITTED_FIRE, never enters the Window-1 denominator, N_eff, or ē_taper, and is graded as its own class against settlement.
- **Reference-first resort order** for each unpriced sports leg: (1) a sharp cross-venue reference price where the same market trades; (2) only where the ratified doctrine provides one, a conservative default from measured leg-family frequencies, shaded against us, with the leg flagged as assumed. Every assumed leg is flagged on the record; SHADOW_PRICED fires are graded as their own class, separately from Tier A / Tier B / FIRE_BOUNDED_OVER_CAP.
- **Fail-closed, no exceptions:** any leg carrying a non-sports series (Stage 6 set) fails the whole combo closed — no reference, no default, no shadow price. Any sports leg with **no reference price available** also fails closed: it stays unpriced, and a combo that cannot be fully priced under the resort order does not become a SHADOW_PRICED fire.
- **Purpose:** convert the unpriceable sports flow from blindness into measurement, so a later window can judge assumption-pricing on settled evidence. Shadow only: no quotes, no orders, no live sizing under this class.

---

## 6. Denominator policy

### 6.1 Window 1: denom_v1 is frozen

- The Window-1 denominator definition is **frozen** for the whole window. It is not amended mid-window for any reason in this spec.
- Official reconciliation is against the frozen pre-registered denominator (census window: **denom_v1 = 4,840** of 6,587 observed). Pricing fail-close is sufficient for the non-sports leak in Window 1: 0 of the 212 in-denominator non-sports records fired, so the leak has zero effect on the admitted fire count or the pooled edge; its only effect is a 0.16 percentage-point dilution of the secondary fire-to-denominator ratio (177 / 4,840 = 3.66% vs 177 / 4,628 = 3.82%, interim fires over census-window denominators, as derived in the follow-up).
- **Companion line (published with every Window-1 report):** denom_v1_sports_only = denom_v1 − non_sports_in_denom (census window: 4,840 − 212 = **4,628**, 4.4% removed).

### 6.2 What the denominator flag does and does not catch (measured, census window)

`in_denominator` excludes exactly preview ∪ excluded-series (Section 7.2). It does **not** catch: non-sports-leg combos (212 of 270 in-denominator), unmappable combos (4,185 of the unmappable-any set in-denominator, 3,892 of them unmapped on every leg), or duplicate copies. Those classes are handled at their waterfall stages and at pricing, not by redefining the flag mid-window.

### 6.3 Window-2 cutover items (deferred, in order)

1. **Promote TAG_NON_SPORTS → EX_NON_SPORTS**: a formal ingest exclusion defining denom_v2, effective at a **logged UTC cutover timestamp** after the 72-hour read.
2. **Hydrate event start times** from Kalshi market/event metadata so `earliest_commence_ts` / `mins_to_tip_min` are banked (null on 100% of records tonight). **Blocking pre-live engineering ticket:** EX_POST_START stays out of the active waterfall until this lands, and real-money quoting must not turn on without it — live-game sniping cannot be mitigated by fair-book age alone.
3. **Bank an RFQ outcome** (cancel / expire / final status): no outcome is banked anywhere in tape v2 (census class 9), so RFQ lifetime is unmeasurable and no lifecycle class can be designed until this exists.
4. **EX_PREVIEW_10 purity audit:** run the pricer offline on the 1-in-20 [Assumption] deterministic sample of preview records, splitting standalone $10.00 RFQs (not followed within 30s [Assumption] by an L+1-leg combo from the same creator) from leg-builder clicks, to bound how much real $10.00 edge sits inside the preview bucket before any counter-only preview mode is trusted.
5. Telemetry tags (TAG_MICRO_COST, TAG_SUB_SPAM, TAG_SGP_CORRELATED, TAG_BATCH_CHILD, TAG_PREFIX_LADDER, TAG_LONG_HORIZON) stay telemetry-only; promotion of any tag to an exclusion requires its own ratification with shadow-mode evidence, never a mid-window change.

---

## 7. Never-filter list and reconciliation

### 7.1 Never filtered, at any tier, under any memory pressure

- All Window-1 denominator-eligible records with `mapped_legs >= 1` — including all 10+ leg combos, which drive a third of fires. Shedding denominator records falsifies the denominator, the fire rate, and the pooled edge the GO/NO-GO decision is gated on.
- All admitted fires (Tier A and Tier B) and their settlement keys — they govern the ≥25 NFL / ≥40 total fire gates and the +4.0c / +6.0c edge bars.
- Non-fired denominator records (pricer passes/rejects) — required for the fire conversion rate, book-coverage diagnosis, and exact reconciliation.
- The non-quoting fire cohorts at full fidelity with settlement keys: FIRE_STALE_ZERO_SIZE, FIRE_BOUNDED_OVER_CAP, SHADOW_PRICED, and duplicate-tagged fires (TAG_DUP_COMBO).
- UNMAPPED_PARTIAL combos with ≤3 unpriced legs — they directly generate Tier B bounded fires.
- EMPTY_HASH_CREATOR traffic — never dropped or flagged via the spam or dedup gates (a shared identity; Sunday NFL volume would falsely trip both).
- The exact reconciliation ledger and overlap bitmask histogram, and the bounded 1-in-N audit samples of shed classes — kilobytes of state whose loss makes every downstream count unverifiable and hides upstream drift (e.g. Kalshi changing its $10.00 preview behavior or series naming).
- All pre-registered NFL flow. If triage beyond Tier-2 is ever forced, flush tape synchronously to disk and shed non-NFL flow first — never NFL.

### 7.2 Reconciliation identity and tonight's worked example

Every RFQ receives exactly one `primary_class` (the waterfall exit) plus a full overlap bitmask of every flag it matched. The identity that must hold exactly, per UTC day and per hour, with an automated assertion on every flush:

**Observed = Admitted_Fires + Denom_Not_Fired + Σ_{c ∈ C_excl} Excluded_Primary_c**

Worked example — census window (2026-11-26T03:58:52Z–05:31:23Z, 92.5 min, 6,587 observed RFQs), the authoritative partition by the banked `in_denominator` flag:

| Partition | Count |
|---|---|
| In denominator (denom_v1) | 4,840 |
| Out of denominator — preview only (primary class EX_PREVIEW_10 after Stage 2 precedence) | 1,512 |
| Out of denominator — excluded-series only | 142 |
| Out of denominator — both preview and excluded-series (dual-flagged in the bitmask; primary class EX_EXCLUDED_SERIES) | 93 |
| **Out of denominator, total** | **1,747** |
| **Observed** | **6,587 = 4,840 + 1,512 + 142 + 93** |

The out-of-denominator set is exactly preview ∪ excluded-series, with no remainder; no in-denominator record is a preview or carries an excluded series class. Class totals for reference (overlapping, from the bitmask side): `preview_10` total 1,605 (1,512 + 93); excluded-series total 235 (142 + 93; KXNCAAFGAME 226 + KXNBA1Q 9). Fires reconcile exactly in the same window: **296 fires = 184 in-denominator + 109 preview_10 + 3 KXNCAAFGAME**.

### 7.3 Shadow verification and audit trail

- The classifier runs in shadow mode through Window 1 (full fidelity, `primary_class` + bitmask appended). The live in-memory counter ledger is reconciled against offline tape scans; **zero discrepancy is required before any counter-only mode is enabled** (and, per Section 0, nothing deploys before the 24-hour clock verdict regardless).
- Sampling, where a shed mode applies, is the deterministic hash sample of Section 2 — stateless, reproducible across replays, and yielding unbiased Horvitz–Thompson population estimates (T̂_c = N_c · Σ_{i ∈ S_c} y_i) for each shed class.
- The daily ledger footer logs sequence gaps, process restarts, and every mode transition (Normal → Tier-1 → Tier-2). Any interval with unrecovered sequence loss is flagged non-reconciling — never silently interpolated.
- Known bias risks the design answers, for the record: exact-$10.00 censoring of genuine retail $10 stakes (answered by the Section 6.3 purity audit); batch-placeholder distortion of concentration and spam (answered by the Stage 3/5 bypasses); peak-hour selection bias under reactive shedding (answered by shadow-mode proof and by shedding UNMAPPED_ALL_LEGS, never denominator flow); look-ahead bias from book/cancel-conditioned exclusions (answered by keeping both out of the waterfall).

---

## 8. Open items (transcription truncations in RUL-20261125 — do not reconstruct)

Two passages of the follow-up ruling were cut off in Gemini's own page rendering and transcribed with the truncation noted. Both were recovered from Neon in the same thread on Nov 26, 2026 (12:00–12:01 AM CT) and are recorded below in their completed form; the recovery is also appended to the verbatim ruling file.

- **OPEN-1 — Tier B pricer requirement (Section 4). RECOVERED Nov 26, 2026, 12:00–12:01 AM CT** (re-asked in the same Neon thread; appended to the verbatim ruling file). Complete cell: "Must verify strict conservative upper bound (p̄_u = 1.0 [Assumption] on unpriced legs; reject if using an assumed default < 1.0)." Tier B admission therefore requires the strict worst-case bound (every unpriced leg at probability 1.0); any Tier B fire priced off a softer assumed default is rejected from the class.
- **OPEN-2 — Tier A standalone guard consequence (Section 4). RECOVERED Nov 26, 2026, 12:00–12:01 AM CT** (same recovery). Complete sentence: "Require the 0-unpriced Tier A subset (+7.44c tonight) to independently clear the +6.0c NFL bar (or show non-negative settlement calibration vs Tier B once Thanksgiving games settle) before scaling capital on Tier B." The guard gates capital scaling on Tier B (the 1–3 unpriced-leg class); it does not gate the Window-1 GO/NO-GO read itself.

Lesser truncations in the same transcription (a clause in the follow-up §3 trade-off passage, the tail of the final never-filter bullet, and a clause in the §4 mid-window mutation sentence) do not remove any operative rule: the dispositions they sit inside are fully stated elsewhere in the ruling and in Sections 5–7 above. They are noted here for completeness and are not open spec items.

---

*End of spec. Companion records: RUL-20261125-neon-rfq-filtering (verbatim), rfq-junk-census-2026-11-25.md, rfq-interim-read-2026-11-25.md, rfq-filter-spec source sequence in ~/workspace/beezy/argon-rulings/RUL-20261125-rfq-widespread-spec-verbatim.md (Half 1).*
