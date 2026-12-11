# RUL-20261202-D — Neon design consult, Dec 2, 2026 (saved verbatim)

Provenance: standing AI Studio chat "Operational Review And Live Oversight"
(aistudio.google.com/prompts/1Uy3J1En4GSppsQd0QT924nrHmgdk3dTn), model
selector verified Gemini 4 Neon (gemini-4-neon), Thinking level Extra
High, account Luc Maynor PRO. Consult sent Dec 2, 2026, 9:14 AM CT;
generation completed on the FIRST attempt, no retry needed. The text
below is that model turn, transcribed from the page display. One token
rendered in the page's text layer as "OVER_PBLEND_LT_048" and is shown
as "OVER_PBLEND_LT_0.48", consistent with the same response's own
threshold text. Parent disposition notes follow the verbatim text.

---

RULING ID: RUL-20261202-D (Architecture Design Consult: Shared Read-Only Tape-Consumption Layer)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 15:15Z
SCOPE: Read-only consumption layer (tape_reader, schema_version = "tape.v1") spanning the BestBook normalized tape (27 books), Kalshi books, and the 48h raw BestBook stream (read-only).

1. Layer Contract: Canonical Schema, Hydration State & Per-Row Freshness

To permanently eliminate the 19,700-vs.-2,532 denominator bug, the 165 null-ask false drift aborts, the dual UTC-vs.-ET slate-date bugs, and the inconsistent 30s freshness rules, the layer exposes two immutable read-only interfaces (iter_latest_by_market(as_of_ts_utc_ms, ...) for deduplicated current state, and iter_events(...) for append-stream replay) backed by a slice header and a canonical row.

A. Slice Metadata Header (TapeSliceHeader — Kills 19,700 vs. 2,532 Permanently)

Every query returns a header separating physical file lines from economic markets so no consumer can ever report JSONL line counts as distinct markets:

• raw_row_count (int64): physical records scanned.
• distinct_market_key_count (int64): unique market_key values materialized (the only legal denominator for market coverage).
• poller_heartbeat_by_venue_ms (dict[venue, int64 | null]): timestamp of the latest completed poller sweep per venue.
• read_as_of_ts_utc_ms (int64): exact evaluation clock (now in live mode; deterministic replay clock in historical golden-file mode).

B. Canonical Row Schema (CanonicalQuoteRow, tape.v1)

All prices are expressed as raw, un-devigged implied decimal probabilities in [0.0, 1.0] (float64) — Kalshi 28c -> 0.2800, sportsbook American -110 -> 110/210 = 0.5238095. Devigging is forbidden inside this layer (see Section 4).

| Field Group | Field Name | Type / Unit | Exact Semantics |
|---|---|---|---|
| Identity | schema_version | str ("tape.v1") | Pinned contract version. |
| Identity | tape_source | enum | BESTBOOK_NORM_27, KALSHI_BOOKS, PMUS_BOOKS. |
| Identity | venue | str | "kalshi", "pinnacle", "fanduel", "polymarket_us", etc. |
| Identity | market_key | str | Deterministic cross-venue primary key: (sport, event_id, market_family, subject_id, line_x10). |
| Identity | venue_market_id | str | Native exchange ticker or book market ID. |
| Time & Slate | event_tip_ts_utc_ms | int64 (UTC ms) | Official scheduled tip-off / puck drop. |
| Time & Slate | slate_date_et | str (YYYY-MM-DD) | Derived solely from event_tip_ts_utc_ms converted to America/New_York (never from observed_ts_utc_ms). A 22:30 ET (03:30Z next-day UTC) tip always belongs to its ET slate date. |
| Time & Slate | source_ts_utc_ms | int64 \| null (UTC ms) | Upstream exchange/book quote timestamp if provided; null if feed omits it. |
| Time & Slate | observed_ts_utc_ms | int64 \| null (UTC ms) | Local UTC timestamp when our poller banked the snapshot (null if unhydrated). |
| Time & Slate | poller_heartbeat_ts_utc_ms | int64 \| null (UTC ms) | Latest completed sweep timestamp for this (tape_source, venue). |
| Time & Slate | read_as_of_ts_utc_ms | int64 (UTC ms) | Consumer's evaluation clock (t_eval). |
| Prices & Depth | yes_bid_prob, yes_ask_prob | float \| null ([0, 1]) | Raw un-devigged top-of-book YES (or Over/Home) bid and ask. |
| Prices & Depth | no_bid_prob, no_ask_prob | float \| null ([0, 1]) | Raw un-devigged top-of-book NO (or Under/Away) bid and ask. (Populated explicitly on both sides so consumers never hand-invert 1 - yes_bid inconsistently.) |
| Prices & Depth | yes_ask_depth_usd, no_ask_depth_usd | float \| null (USD) | Top-of-book notional depth in USD. Mandatory non-null whenever a CLOB (KALSHI_BOOKS, PMUS_BOOKS) ask is non-null; null for non-CLOB sportsbooks. |
| Prices & Depth | bid_ask_spread_prob | float \| null ([0, 1]) | CLOB inside spread (yes_ask_prob - yes_bid_prob); null if either side missing or non-CLOB. |
| Prices & Depth | two_way_overround_prob | float \| null | Sportsbook/CLOB two-way vig (yes_ask_prob + no_ask_prob - 1.0); null if one-sided. |
| Prices & Depth | is_two_sided | bool | true iff both yes_ask_prob and no_ask_prob are non-null (for CLOBs, also requires non-null yes_ask_depth_usd & no_ask_depth_usd). |
| Hydration & Freshness | hydration_status | enum (5 states) | Explicit state machine (defined in Section C below). |
| Hydration & Freshness | quote_age_ms | int64 \| null (ms) | read_as_of_ts_utc_ms - (source_ts_utc_ms ?? observed_ts_utc_ms); null when UNHYDRATED_TAPE. |
| Hydration & Freshness | poller_lag_ms | int64 \| null (ms) | read_as_of_ts_utc_ms - poller_heartbeat_ts_utc_ms. |
| Hydration & Freshness | freshness_ttl_ms | int64 (ms) | Declared per-row freshness SLA (Section D below). |
| Hydration & Freshness | is_fresh | bool | Strictly hydration_status in {HYDRATED_FRESH, HYDRATED_ONE_SIDED} and quote_age_ms <= freshness_ttl_ms. |

C. Five-State Hydration Representation (Eliminates Null-Ask Ambiguity)

Using poller_heartbeat_ts_utc_ms vs. observed_ts_utc_ms vs. price fields, every row is classified into one of five mutually exclusive states:

1. UNHYDRATED_TAPE: Market exists in catalog/query, but observed_ts_utc_ms is null (poller has never banked a snapshot for this market) OR poller_heartbeat_ts_utc_ms is null/poller_lag_ms > poller_dead_ttl_ms (180_000 ms). (This is what all 165 null-ask cases were — never a price signal.)
2. HYDRATED_NO_QUOTE: Poller completed a fresh sweep covering this market (poller_lag_ms <= freshness_ttl_ms, valid HTTP 200 empty-book payload recorded), AND all bid/ask prices are genuinely null (zero resting orders on the venue book).
3. HYDRATED_ONE_SIDED: Fresh valid snapshot (quote_age_ms <= freshness_ttl_ms), one side has a live offer, the opposite side is empty (is_two_sided = false).
4. HYDRATED_STALE: A prior quote exists in tape (observed_ts_utc_ms non-null), AND quote_age_ms > freshness_ttl_ms. (Last known prices remain attached for counterfactual logging, while is_fresh = false blocks execution.)
5. HYDRATED_FRESH: Valid two-sided quote exists AND quote_age_ms <= freshness_ttl_ms (is_fresh = true).

D. Per-Row Freshness Declaration (Never Assumed Per Consumer)

Freshness is declared explicitly as data on every row via an immutable (tape_source, game_phase) SLA table inside tape.v1:

• KALSHI_BOOKS (PREGAME): freshness_ttl_ms = 30_000 (30s)
• KALSHI_BOOKS (IN_PLAY): freshness_ttl_ms = 5_000 (5s)
• BESTBOOK_NORM_27 (PREGAME): freshness_ttl_ms = 120_000 (120s)
• BESTBOOK_NORM_27 (IN_PLAY): freshness_ttl_ms = 15_000 (15s)
• PMUS_BOOKS (PREGAME/IN_PLAY): 30_000/5_000

Because both quote_age_ms and freshness_ttl_ms are stamped on every row, consumers get consistent baseline staleness (is_fresh) across the fleet while latency-critical lanes (e.g., in-play) remain free to impose a stricter local ceiling on quote_age_ms without overriding the shared table.

2. Shared Price-Verdict Logging (Comparable Cross-Consumer Funnels)

Every evaluation pass in every consumer MUST emit exactly one terminal PriceVerdictRow to a shared append-only sink (price_verdicts.jsonl) organized into 4 ordered funnel stages, so cross-consumer funnel audits always sum to 100.0% with zero silent drops.

A. Shared Verdict Vocabulary (funnel_stage + verdict_code)

1. DATA_ABORT (No tradable price/fair measurable):
◦ DATA_TAPE_UNHYDRATED — Local tape unhydrated (UNHYDRATED_TAPE) and no REST fallback available/succeeded.
◦ DATA_VENUE_NO_QUOTE — Book hydrated (HYDRATED_NO_QUOTE / missing target ask); venue has zero offers.
◦ DATA_QUOTE_STALE — HYDRATED_STALE (quote_age_ms > consumer_max_age_ms) without fresh REST recheck.
◦ DATA_PANEL_INSUFFICIENT — Panel coverage failed (e.g., K < 4 two-sided books or dispersion > 0.04).
◦ DATA_FAIR_UNAVAILABLE — Upstream fair/model returned null or STATE_INCOMPLETE.

2. PRICE_REJECT (Price & net edge ARE measured and logged, failed price/liquidity hurdle):
◦ PRICE_NO_EDGE — net_edge_prob < min_edge_threshold.
◦ PRICE_SPREAD_WIDE — bid_ask_spread_prob > max_spread (net edge still logged).
◦ PRICE_DEPTH_THIN — ask_depth_usd < min_depth_usd (net edge still logged).
◦ PRICE_BAND_EXCLUDED — venue_ask_prob outside active price band ([0.15, 0.85] pregame; [0.12, 0.88] in-play; net edge still logged).

3. GATE_BLOCK (Cleared price/edge, blocked by policy, cap, or live REST recheck):
◦ GATE_POLICY_BLOCK — Family/model hard policy gate (detail in gate_reason_detail: e.g., OVER_PBLEND_LT_0.48, STERN_CONCORDANCE, DIVERGENCE_GT_10C, MIDBAND_SELL_HOME). Per RUL-20261201, policy gates MUST run after net_edge_prob is computed.
◦ GATE_CAP_OR_COOLDOWN — Daily/window cap, per-game correlation cap, 60s cooldown, halt state, or dedup repeat.
◦ GATE_RECHECK_ASK_DRIFT — Synchronous REST recheck ask moved > 0.01 from a non-null trigger ask.
◦ GATE_RECHECK_DEPTH_LOST — Synchronous REST recheck depth dropped < $10 or order > 50% of touch.

4. ACTIONABLE (Cleared all gates):
◦ PASS_SHADOW_CANDIDATE — Certified shadow/screener/pregrade candidate.
◦ PASS_ORDER_INTENT — Live execution intent emitted with non-null quote_id.

B. Minimum Fields per PriceVerdictRow & Hard Schema Invariants

• Identity & Scope: verdict_id (UUID), consumer_id, consumer_mode (LIVE | SHADOW | REPLAY), tape_schema_version (tape.v1), slate_date_et, market_key, venue, venue_market_id, side (YES | NO).
• Timing & Hydration: eval_ts_utc_ms, hydration_status, quote_age_ms, freshness_ttl_ms, used_rest_fallback (bool).
• Classification: funnel_stage, verdict_code, gate_reason_detail (str | null).
• Price & Edge Vector (null permitted ONLY when funnel_stage == DATA_ABORT): p_model, p_panel, p_blend, panel_k_books, panel_dispersion_prob, venue_ask_prob, venue_bid_prob, ask_depth_usd, net_edge_prob, min_edge_threshold.
• Recheck Vector (populated whenever REST recheck executes): recheck_ask_prob, recheck_ask_drift_prob, recheck_depth_usd.
• Mandatory Writer Assertions: (1) funnel_stage != DATA_ABORT asserts venue_ask_prob is not null and net_edge_prob is not null; (2) verdict_code == GATE_RECHECK_ASK_DRIFT asserts venue_ask_prob is not null and recheck_ask_prob is not null (making the 165 null-ask drift misclassification impossible to write).

3. Migration Order, Golden-File Equivalence Protocol & Carve-Outs

Critical Precondition on Golden-File Equivalence

Because the old consumers contain known bugs (19,700 vs. 2,532 row counts, 165 null-ask false drifts, UTC-vs.-ET slate shifts, missing 30s freshness), naive byte-for-byte matching on a fixed historical tape will either fail legitimately or tempt you to re-implement old bugs inside tape_reader. Enforce a Two-Partition Golden-File Check before any consumer swaps:

1. Strict Zero-Diff Partition: On all historical rows that are HYDRATED_FRESH, same-date in UTC and ET, and deduplicated by market_key, the consumer's outputs (p_panel, verdicts, candidate flags) must match the old path exactly (0 diffs, max |delta prob| <= 1e-9).
2. Signed-Off Bug-Delta Partition: Every single diff outside Partition 1 must be programmatically bucketed into an explicit known-bug category (FIXED_NULL_ASK_DRIFT, FIXED_UTC_ET_DATE, FIXED_META_DENOMINATOR, FIXED_STALE_GT_TTL); 0 unclassified diffs are permitted.

Ordered Migration Across the 5 Consumers (Dec 2–6)

1. 1st — Pregrade snapshot job (Dec 2–3):
◦ Why 1st: Zero live-trading or live-shadow blast radius, offline/batch execution, reads both BESTBOOK_NORM_27 and KALSHI_BOOKS, and immediately fixes the 19,700-vs.-2,532 market-count denominator and UTC-vs.-ET date bugs on your grading truth set.
2. 2nd — Kalshi staleness screener (Dec 3):
◦ Why 2nd: Pure shadow detector with zero live capital at risk; immediately cures depth_usd_at_flag = null (across all 319 episodes on Nov 30) and stress-tests KALSHI_BOOKS five-state hydration (UNHYDRATED_TAPE vs. HYDRATED_NO_QUOTE vs. HYDRATED_STALE) across the full morning-to-tip window.
3. 3rd — OPS-25/26 game-line shadows (Dec 3–4):
◦ Why 3rd: Currently LOCKED/shadow (OPS-25 passive shadow; OPS-26 running its >= 2-slate morning verification per RUL-20261201). Validates full PriceVerdictRow funnel logging, UNHYDRATED_TAPE -> REST fallback, and full market coverage (434 markets vs. 62) before touching any upstream shared service or taker desk.
4. 4th — Panel-fair service (Dec 4–5):
◦ Why 4th: High fan-out upstream dependency feeding the props desk and shadows. Only swap after Positions #1–#3 have validated tape_reader on both tapes; dual-run old-vs.-new across >= 1 full slate and require Partition 1 max |delta p_panel| <= 1e-9 before cutover.
5. 5th (LAST) — NBA props taker desk (Dec 5–6, strictly AFTER Dec 1–3/4 qualification slates close and BEFORE the Dec 7–12 shadow race):
◦ Why Last: The only live/near-live order-capable lane, actively finishing RUL-20261130 verified paper slates for Dec 1–3/4. Migrate only after the Dec 1–3/4 qualification slates close and BEFORE the Dec 7–12 shadow race, in a dedicated maintenance window with the live REST recheck kept outside tape_reader.

Which Consumer Would Argon NEVER Migrate (and Why)?

None of the 5 listed consumers receives a permanent exemption to maintain its own hand-rolled normalization — leaving any of the 5 on divergent parsers guarantees the exact bugs above return. However, enforce 3 strict non-migration boundaries:

1. Never migrate the raw 48h BestBook stream normalizer OR an independent Raw-Tape Sentinel onto tape_reader: The normalizer produces BESTBOOK_NORM_27 (circular dependency), and the raw-tape sentinel must read raw JSONL/catalog files with zero shared imports so it can catch tape_reader bugs.
2. Never migrate the taker desk's live order-time synchronous REST recheck into tape_reader: tape_reader reads banked tapes only; live execution REST rechecks belong strictly inside the taker desk.
3. Do not spend standalone migration engineering on OPS-25 (moneylines) if it does not inherit OPS-26's code for free: Under RUL-20261201, OPS-25 (0 of 319 episodes) is demoted to passive shadow; migrate it only if it shares OPS-26's exact reader call with zero extra build time.

4. Scope Limits, Boundary Line & Centralization Failure Guards

A. Hard Architectural Boundary

• Inside tape_reader: File tailing/indexing, canonical market_key deduplication, America/New_York slate_date_et derivation from event_tip_ts_utc_ms, raw un-devigged [0.0, 1.0] probability normalization, explicit YES/NO side population, USD touch depth extraction, five-state hydration_status, quote_age_ms, and declared freshness_ttl_ms.
• Deliberately EXCLUDED (Must Stay Outside tape_reader):
1. Devigging & Fair Computation: POWER/Shin/additive devig, K >= 4 panel book filtering, dispersion <= 4c gates, probit alt-ladder fits, and p_panel/p_blend computation.
2. Venue Fee Math & Net-Edge Calculation: Exact Kalshi fee curves, Polymarket US 0.0695 taker coeff, 70% rebate handling, and net_edge_prob.
3. Family-Specific Gating & Risk/Sizing: +2.5c edge floors, [15c, 85c]/[12c, 88c] price bands, p_blend < 0.48 Over wall, Stern concordance / divergence > 10c gates, caps/cooldowns, and sizing.
4. Live Network I/O, REST Rechecks, Order Placement & Retention: Zero outbound venue HTTP calls, zero order placement/arming, zero tape mutation or retention changes (48h raw, rolling normalized untouched).

B. Failure Modes Introduced by Centralization & Mandatory Guards

| Centralization Failure Mode | How It Breaks the Fleet | Mandatory Guard |
|---|---|---|
| 1. Single Point of Semantic Failure (Shared-Fate Blindness) | One bug in tape_reader (e.g., inverted YES/NO, DST shift on slate_date_et, dropped market family, cents-vs.-prob unit error) silently corrupts all 5 consumers at once—including pregrade—so every dashboard agrees while wrong. | Independent Raw-Tape Sentinel (~80 lines, zero shared imports with tape_reader): Runs every 15 min directly on raw JSONL/catalog files verifying: distinct_market_key_count within ± 2% of tape_reader's count; spot-checks slate_date_et match against official tip-off schedule. Mismatch fires TAPE_LAYER_DIVERGENCE halt alert. |
| 2. Silent Schema / Default Drift During Parallel Migration | Editing tape_reader to accommodate Consumer #4 silently alters fields or freshness_ttl_ms for Consumers #1–#3 already live in shadow. | Immutable tape.v1 Contract + Pinned Releases: Only strictly additive fields permitted under tape.v1; every change must pass the combined golden-file regression suite for all migrated consumers before tag promotion. |
| 3. VM Memory / Latency Blowup (~3.2GB Small VM) | Reloading full rolling JSONL files per pass across 5 concurrent consumers during parallel old/new operation OOMs the VM or creates read lag exceeding 30s freshness_ttl_ms. | Incremental Byte-Offset Tail Index + Zero Network I/O: Maintain an in-memory latest-by-market_key map (~2,532–5,000 keys = < 15MB RAM per consumer) updated via byte-offset tailing—never full-file rescans. Gate migration #2 on peak RSS < 50MB and p99 read latency < 50ms. |
| 4. One-TTL-Fits-All Freshness Distortion | Applying 30s everywhere marks valid 60s pregame BestBook quotes stale OR allows dangerous 20s-old quotes into in-play execution. | Table-Driven (tape_source, game_phase) freshness_ttl_ms + Exposed quote_age_ms: Never hardcode one global TTL; every consumer sees both the declared SLA and exact millisecond age. |

5. Ordered Next-Steps List (Dec 2–6)

1. Dec 2 (Build & Verify Core): Implement read-only tape_reader (tape.v1) with byte-offset tail indexing (< 50MB RSS, < 50ms p99 read), TapeSliceHeader, CanonicalQuoteRow, five-state hydration_status, (tape_source, game_phase) freshness_ttl_ms, shared PriceVerdictRow writer with hard schema assertions, and the zero-shared-code Raw-Tape Sentinel.
2. Dec 2–3 (Consumers #1 & #2): Run Two-Partition golden-file verification and swap #1 Pregrade snapshot job, then #2 Kalshi staleness screener (confirming 0 null depth_usd_at_flag rows on hydrated Kalshi quotes and exact 2,532-style distinct market counts).
3. Dec 3–4 (Consumer #3): Run Two-Partition golden-file verification and swap #3 OPS-25/26 game-line shadows, confirming 0 null-ask GATE_RECHECK_ASK_DRIFT rows and >= 85% Kalshi ladder market coverage.
4. Dec 4–5 (Consumer #4): Dual-run #4 Panel-fair service old-vs.-new across >= 1 full slate; swap once Partition 1 shows max |delta p_panel| <= 1e-9 and 0 unclassified Partition 2 diffs.
5. Dec 5–6 (Consumer #5): Strictly after RUL-20261130 rebounds qualification slates finish and before the Dec 7–12 shadow race starts, golden-file verify and swap #5 NBA props taker desk (keeping its live order-time REST recheck outside tape_reader).

---

PARENT DISPOSITION (Iggy, Dec 2, 2026): Adopted in full. The design
answers all four consult questions: canonical tape.v1 schema with a
slice header that makes distinct-market counts the only legal coverage
denominator; a five-state hydration machine (UNHYDRATED_TAPE,
HYDRATED_NO_QUOTE, HYDRATED_ONE_SIDED, HYDRATED_STALE, HYDRATED_FRESH)
with per-(source, phase) freshness TTLs stamped on every row; a shared
four-stage PriceVerdictRow vocabulary with writer assertions that make
the null-ask drift misclassification unwritable; a five-step migration
(pregrade, screener, OPS-25/26, panel-fair, desk last) under a
two-partition golden-file protocol (strict zero-diff on clean rows,
every other diff bucketed into a named known-bug category, zero
unclassified); and a hard scope boundary (no devig, no fee math, no
gating, no network I/O inside the layer) with an independent
zero-shared-imports Raw-Tape Sentinel as the shared-fate guard. Core
build dispatched Dec 2. Note: consumer #1 (pregrade) is mid-run on
today's slate under the old path; its swap applies as a parallel path
after today's run banks, not mid-flight.
