# BUILD PACKET — RES-12 RFQ ingest filter (ratified RUL-20261125 Neon package)

Worktree: ~/workspace/mlb-betting-rfq-filter (branch feat/res-12-rfq-ingest-filter, base 7a00c81).
Work ONLY in this worktree. Do not deploy anything, do not touch any VM/GCP resource, do not
modify scripts/kalshi_rfq_daemon.py. Validate tests ONLY with the CI-spec pinned venv:
~/workspace/mod04d-fix/ci-venv/bin/python -m pytest (pytest 9.1.1). Never run system python's pytest.

## What you are building

The ratified Kalshi RFQ ingest filter (Neon design RUL-20261125, ratified by Luc Nov 25, 2026),
as three deliverables: (1) a new classifier module, (2) a new shadow-pricing module, (3) additive
stamping integration in the recorder tape + finalize summaries, plus unit tests and an offline
proof script. Window-1 mode is SHADOW: every record is kept at full fidelity; the shed tiers are
built but ARMED OFF.

## Sources of truth (read before coding)

- Spec: ~/workspace/beezy/argon-rulings/RUL-20261125-neon-rfq-filtering-verbatim.md — the FOLLOW-UP
  (second half of the file) supersedes the initial response where they differ, especially its
  Section 5 revised waterfall.
- Census field definitions: ~/workspace/beezy/rfq-junk-census-2026-11-25.md.
- Recorder record shape: mlb/execution/kalshi/rfq_maker.py, RFQTape.record_rfq (fields the tape
  banks: preview_10, excluded_series_class, in_denominator, is_fire, bounded, notes{n_unpriced,
  n_priced, legs_status[{ticker,status,why}], same_game, bounded}, legs[] enriched with age_sec,
  series, pricing_source, assumed_leg, game_key; creator_id, combo_id, rfq_id, ts, n_legs, is_combo,
  target_cost_dollars_num, rfq{mve_selected_legs[{market_ticker, side}], market_ticker}).

## Module 1: ev/kalshi_rfq_filter.py

Pure, deterministic, no I/O, no network. Contents:

### Constants
- EMPTY_HASH_CREATOR = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
  (SHA-256 of the empty string; Kalshi's obscure_creator_id bucket).
- EXEMPT_CREATOR_IDS = frozenset({EMPTY_HASH_CREATOR}) — exempt from spam counting AND dedup.
  (A literal batch-placeholder id is not verifiable from the tape; the config field
  `extra_exempt_creator_ids` exists so one can be added without a code change. Do NOT invent a
  placeholder value.)
- DAILY_FINANCIAL_SERIES = {"KXBTCD", "KXETHD", "KXSOLD", "KXXRPD", "KXDOGED"}.
- is_non_sports_series(series) -> bool: series.endswith("15M") or series in DAILY_FINANCIAL_SERIES.
  (This is exactly the census class-5 predicate; it reproduces 270 / 212-in-denom on tonight's tape.)
- TAPER_BUCKETS: worst-leg book age seconds -> weight: [0,900) -> 1.0; [900,1800) -> 0.5;
  [1800,2700) -> 0.25; [2700,inf) -> 0.0. BASE_FRACTIONAL_KELLY = 0.25 (Neon tagged assumption).
  taper_weight(age_sec) -> float | None (None when age is None).
- STALE_ZERO_AGE_SEC = 2700 (45 min).
- BOUNDED_CAP = 3 (max unpriced legs for ADMITTED_FIRE).
- Spam rule (ratified, mirrors RFQTape._creator_state): flagged when trailing [ts-600, ts] count
  >= 60 AND preceding [ts-1200, ts-600) count >= 60.
- RAM thresholds: TIER1 at >= 350 MB, TIER2 at >= 420 MB. Audit sample Ns:
  {EXCLUDED_SERIES: 20, PREVIEW_10: 20, SPAM_CREATOR: 10, NON_SPORTS: 50, UNMAPPED_ALL_LEGS: 20}.

### Flag bitmask (int) + names
Bits: MALFORMED, NON_COMBO, EXCLUDED_SERIES, PREVIEW_10, SPAM_CREATOR, NON_SPORTS, UNMAPPED_ANY,
UNMAPPED_ALL, DUP_COMBO, EMPTY_HASH_CREATOR, BATCH_EXEMPT (set when creator is in the exempt set),
SGP_CORRELATED (>= 2 priced legs sharing a game_key), MICRO_COST (target_cost_dollars_num is not
None and < 10.00; non-excluding tag), SHADOW_ELIGIBLE (sports combo with >= 1 unmapped leg).
Provide FLAG_BITS: dict[str, int] and flag_names(mask) -> list[str].

### RFQFilterState
Streaming state: per-creator timestamp deques (spam), seen (creator_id, combo_id) -> first
rfq_id (dup; exempt creators never inserted), and a ReconciliationLedger.

### classify_rfq_record(record, state, cfg) -> dict (the "stamp")
Compute, in the FOLLOW-UP's revised waterfall order:
0. MALFORMED: rfq_id empty/missing or legs unparseable -> primary_class EX_MALFORMED.
1. NON_COMBO: n_legs < 2 (use len of raw legs when present else n_legs) -> bit only in Window-1
   (shadow tag; NOT a primary exclusion in Window-1 mode).
2. EXCLUDED_SERIES: record's excluded_series_class != "none" -> primary candidate (bit always set
   from the banked field).
3. Spam state update (side effect, no exit): update the creator's deque UNLESS creator exempt.
4. PREVIEW_10: keyed on the banked preview_10 flag ONLY (never target_cost_dollars_num) -> primary
   candidate (bit set from the flag).
5. SPAM_CREATOR: creator flagged by the ratified rule at this record (recomputed from state; the
   banked creator_flagged must agree on tonight's tape: both false everywhere) -> primary candidate.
Primary = first matching candidate in stage order 0, 2, 4, 5; else DENOMINATOR.
6. NON_SPORTS bit: any leg series (from raw rfq legs' market_ticker prefixes; fall back to the
   record's legs[].series) satisfies is_non_sports_series. Tag only in Window-1.
7. UNMAPPED: from notes.legs_status — UNMAPPED_ANY if any status == "REJ_UNMAPPED_TICKER";
   UNMAPPED_ALL if legs_status non-empty and every status == "REJ_UNMAPPED_TICKER"
   (unmapped_class: "all" / "partial" / "none"). UNMAPPED_ALL denom survivors get
   pricer_short_circuit=True in the stamp.
8. DUP: (creator_id, combo_id) seen before in state (exempt creators bypass) -> DUP_COMBO bit,
   is_dup_creator_combo=True, dup_group_id = combo_id; else False/None. Insert first occurrences.
9. Disposition (denominator survivors only; primary-excluded records get disposition =
   the primary class name):
   - not is_fire -> DENOM_NOT_FIRED
   - is_fire and notes.n_unpriced >= 4 -> FIRE_BOUNDED_OVER_CAP
   - is_fire and 1 <= n_unpriced <= 3 and NOT strict_bound -> FIRE_BOUNDED_NONSTRICT, where
     strict_bound = every priced leg has pricing_source == "book" and assumed_leg is falsy.
     (OPEN-1, recovered Neon text: Tier B requires the strict worst-case bound p_u = 1.0 on
     unpriced legs; the shipped pricer drops unpriced legs from the joint, which IS the x1.0
     bound; a fire priced off any assumed leg fails strictness and is rejected from Tier B.)
   - is_fire and worst_leg_age_sec >= 2700 -> FIRE_STALE_ZERO_SIZE (check AFTER the cap and
     strictness checks, matching waterfall stage 9: unpriced <= 3 and age >= 45 min -> stale-zero;
     >= 4 is over-cap regardless of age)
   - is_fire and n_unpriced == 0 -> ADMITTED_FIRE, fire_tier "A"
   - is_fire and 1 <= n_unpriced <= 3 and strict_bound -> ADMITTED_FIRE, fire_tier "B"
   worst_leg_age_sec = max age_sec over the record's legs (None when no leg carries age_sec).
   taper_weight stamped on every fire disposition (None when age unknown).
   Order note: evaluate over-cap, then nonstrict, then stale-zero, then admitted tiers.
Return the stamp dict: {primary_class, flag_bitmask, flag_names, disposition, fire_tier,
taper_weight, worst_leg_age_sec, is_dup_creator_combo, dup_group_id, unmapped_class,
pricer_short_circuit, strict_bound (fires only, else None), shadow_eligible}.
Update state.ledger with the record (observed, primary, disposition, bitmask histogram,
per-series counters for UNMAPPED_ALL records keyed by each distinct leg series, dup counters,
admitted raw vs deduped: deduped admitted = admitted fires whose is_dup_creator_combo is False).

### ReconciliationLedger
Counters + bitmask histogram + assert_reconciles(): observed == sum(primary counts) and
denom survivors == admitted + over_cap + nonstrict + stale_zero + not_fired. summary() -> dict.

### Storage / modes (built, ARMED OFF)
FilterMode enum: WINDOW1_SHADOW, TIER1_SHED, TIER2_SHED.
mode_for_ram(ram_mb, armed: bool) -> FilterMode: WINDOW1_SHADOW unless armed and thresholds met.
AuditSampler: sampled(rfq_id, class_name) -> bool via int(sha256(rfq_id).hexdigest()[:8], 16) % N == 0
(deterministic; document the truncation choice).
decide_storage(classification, mode, sampler) -> "FULL" | "SLIM" | "COUNTER_ONLY":
- WINDOW1_SHADOW: always "FULL" (zero records dropped in Window 1 — hard invariant).
- TIER1_SHED: primary exclusions and UNMAPPED_ALL -> "COUNTER_ONLY" unless sampled -> "FULL";
  EX_NON_COMBO -> "COUNTER_ONLY"; denominator survivors always "FULL".
- TIER2_SHED: same as TIER1 except EX_NON_COMBO -> "COUNTER_ONLY" (drop payload is represented by
  COUNTER_ONLY; there is no fourth state) and UNMAPPED partial with > 3 unpriced -> COUNTER_ONLY
  unless sampled.
Config dataclass FilterConfig(shed_armed: bool = False, extra_exempt_creator_ids: frozenset = frozenset()).

## Module 2: ev/kalshi_rfq_shadow_pricing.py

Shadow-pricing for unpriceable SPORTS combos (Luc approved Nov 25). Analysis records only: this
module has no admission concept and must never produce an ADMITTED_FIRE.
- Leg input shape: {"ticker", "side" ("yes"/"no"), "series"}.
- ReferenceProvider protocol: reference_win_p(leg) -> tuple[float, str] | None, returning the leg
  WIN probability and a source label.
- KalshiLegMidProvider(book_by_ticker: dict[str, tuple[bid, ask]]): win p from the two-sided
  single-leg market: p_yes = (bid + ask) / 2 (the YES mid); win p = p_yes if side == "yes" else
  1 - p_yes. Fail (None) when the ticker is missing or the book is not two-sided
  (bid is None or ask is None or bid <= 0 or ask >= 1.0 or bid >= ask). Source label "kalshi_leg_mid".
- FamilyFrequencyProvider(table: dict[str, float], shade: float = 0.10): table maps series ->
  measured YES base rate. win p raw = rate if side == "yes" else 1 - rate; then shade AGAINST the
  NO quoter: p_win_used = min(0.99, raw * (1 + shade)). Source label "family_default".
  build_family_frequency_table(rows) -> dict[str, float]: rows of {"series", "won"} (won = the YES
  side won at settlement); empirical rate per series; series with no rows are absent (no default
  may be invented).
- shadow_price_combo(legs, book_win_p: dict[str, float], providers: list) -> dict | None:
  - Any leg with is_non_sports_series(leg.series) -> fail closed: return {"status":
    "FAIL_CLOSED_NON_SPORTS", ...} (a result dict, not an exception).
  - Each leg: book_win_p hit -> source "book", assumed False. Else try providers in order;
    family_default hits get assumed=True, source "family_default"; kalshi_leg_mid hits assumed=False,
    source "kalshi_leg_mid". Any leg unresolved -> {"status": "FAIL_CLOSED_NO_REFERENCE", ...}.
  - Joint p_yes: product over legs of (win p if side == "yes" else 1 - win p)... careful: win p is
    already side-adjusted. Define per-leg yes_p = win_p if side == "yes" else 1 - win_p, and
    p_yes_shadow = prod(yes_p). fair_no = 1 - p_yes_shadow.
  - correlation_unmodeled = True when >= 2 legs share the same event prefix (ticker up to the
    second "-" segment is NOT reliable; use the event_ticker when provided in the leg dict, else
    derive event key as ticker.rsplit("-", 1)[0] — document the approximation).
  - Success: {"status": "SHADOW_PRICED", "disposition": "SHADOW_PRICED", "p_yes_shadow",
    "fair_no", "legs": [per-leg {ticker, side, source, assumed_leg, yes_p}], "n_assumed",
    "correlation_unmodeled"}.

## Integration (additive only)

### mlb/execution/kalshi/rfq_maker.py
- RFQTape.__init__: create self._filter_state (RFQFilterState) and self._filter_cfg (FilterConfig()).
- RFQTape.record_rfq: build the record dict into a local `record` variable (same content as today),
  then stamp: record.update(classify_rfq_record(record, self._filter_state, self._filter_cfg))
  BEFORE self.append(record). Field names on the record: primary_class, flag_bitmask, flag_names,
  disposition, fire_tier, taper_weight, worst_leg_age_sec, is_dup_creator_combo, dup_group_id,
  unmapped_class, pricer_short_circuit, strict_bound, shadow_eligible.
- RFQTape._account / day_summary: additively count by_primary_class and by_disposition from the
  stamped fields when present (records without them count under "UNCLASSIFIED"), plus
  fires_deduped (admitted fires with is_dup_creator_combo falsy). New summary keys:
  by_primary_class, by_disposition, fires_deduped. Do not change any existing key or value.
- classify must never raise on a well-formed record; guard the stamp call so a classifier bug can
  never take down recording: wrap in try/except, on exception stamp primary_class="UNCLASSIFIED"
  and log a warning (mirror the day-summary sidecar's best-effort style). Unit tests call the
  classifier directly (unguarded) so bugs still surface in CI.

### scripts/rfq_tape_finalize.py
- In its summary builder, additively count by_primary_class / by_disposition / fires_deduped from
  banked records when the fields exist (absent -> "UNCLASSIFIED"). No existing key changes.

## Tests: tests/test_rfq_ingest_filter.py (new file)

Cover at minimum:
- Waterfall precedence: a record both excluded-series and preview -> primary EXCLUDED_SERIES,
  both bits set; preview-only -> primary PREVIEW_10; neither -> DENOMINATOR.
- Preview keyed on the flag: preview_10=True with target_cost_dollars_num=None -> PREVIEW_10 bit;
  preview_10=False with target exactly 10.0 -> no bit.
- EMPTY_HASH exemption: 130 records from EMPTY_HASH_CREATOR inside 10 minutes -> never
  SPAM_CREATOR, never DUP_COMBO; a normal creator at the same rate -> dup flagged on repeats and
  spam primary once the ratified two-window rule is met (construct timestamps to satisfy
  [ts-600,ts] >= 60 and [ts-1200,ts-600) >= 60).
- Cap: fire with n_unpriced=3 -> Tier B; n_unpriced=4 -> FIRE_BOUNDED_OVER_CAP; n_unpriced=0 -> Tier A.
- OPEN-1 strictness: Tier B fire whose priced legs include an assumed_leg=True leg ->
  FIRE_BOUNDED_NONSTRICT; all-book legs -> Tier B stands.
- Taper boundaries: worst-leg ages 899/900/1799/1800/2699/2700 sec -> weights 1.0/0.5/0.5/0.25/0.25/0.0
  and age 2700 -> FIRE_STALE_ZERO_SIZE (with n_unpriced <= 3); age 2700 with n_unpriced=4 ->
  FIRE_BOUNDED_OVER_CAP (cap dominates).
- Non-sports: a KXBTC15M leg -> NON_SPORTS bit, primary unchanged (DENOMINATOR when nothing else
  matches); mixed sports+non-sports also tagged.
- Unmapped: all legs REJ_UNMAPPED_TICKER -> unmapped_class "all" + pricer_short_circuit True;
  mixed statuses -> "partial".
- Reconciliation identity on a synthetic mixed stream: ledger.assert_reconciles() passes and
  observed == admitted + denom_not_fired + over_cap + nonstrict + stale_zero + sum(primary
  exclusions).
- Sampler: determinism (same id twice -> same result) and rough rate (over 2,000 synthetic ids,
  sampled share for N=20 within [2%, 9%]).
- decide_storage: WINDOW1_SHADOW returns FULL for every class incl. UNMAPPED_ALL and previews;
  with shed armed and ram 400, UNMAPPED_ALL unsampled -> COUNTER_ONLY, sampled -> FULL;
  denominator survivors FULL at every tier.
- Shadow pricing: book+mid combo prices and flags sources; family-default leg gets assumed=True
  and the shade math is exact (rate 0.40, side yes, shade 0.10 -> yes_p contribution uses
  min(0.99, 0.40*1.10) as win p); non-sports leg -> FAIL_CLOSED_NON_SPORTS; unresolvable leg ->
  FAIL_CLOSED_NO_REFERENCE; result never contains an admission disposition.
- Tape integration: drive RFQTape.record_rfq with a stub decision (mirror the fixtures in
  tests/test_rfq_tape_v2.py) and assert the stamped fields exist and existing fields are unchanged;
  day_summary carries the new keys.

## Proof script: scripts/rfq_filter_shadow_proof.py

CLI: --tape-dir DIR [--max-chunk N] [--out PATH]. Reads kind:"rfq" records from the chunk files in
filename order, runs the classifier in Window-1 shadow mode, and prints a report (also written to
--out when given):
(a) primary partition + bitmask overlap cell (PREVIEW_10 & EXCLUDED_SERIES both set);
(b) fire re-grade: counts of Tier A / Tier B strict / Tier B nonstrict / over-cap / stale-zero
    among in-denominator fires, raw admitted vs deduped admitted;
(c) storage decisions in Window-1 mode: count by decision (must be all FULL; dropped = 0);
(d) OPEN-1 numeric corroboration: for every fire, ratio = p_yes_true / prod(min(0.99, p_leg) over
    priced legs), grouped by notes.n_unpriced — median/min/max per group (a per-unpriced-leg
    default d < 1.0 would show as geometric decay of the median in n_unpriced; the shipped
    drop-leg bound shows none);
(e) shadow-pricing census: over sports combos with >= 1 unmapped leg, build a KalshiLegMidProvider
    from every priced leg's banked (q_kalshi_bid, q_kalshi_ask) and run shadow_price_combo with an
    EMPTY family table; report eligible / SHADOW_PRICED / fail-closed counts by reason.
Print a final "RECONCILIATION: PASS/FAIL" line from ledger.assert_reconciles() (return code 0/1).

## Fences

- No changes to ev/kalshi_rfq_pricer.py (the classifier reads its outputs; OPEN-1 is satisfied by
  the shipped drop-leg bound — do not touch pricer behavior).
- No changes to scripts/kalshi_rfq_daemon.py, no Dockerfile changes, no new dependencies.
- Existing tests must stay green: run tests/test_rfq_tape_v2.py, tests/test_rfq_image_packaging.py,
  tests/test_kalshi_rfq.py, tests/test_kalshi_rfq_replay.py, tests/test_kalshi_rfq_taker_replay.py,
  tests/test_kalshi_rfq_taker_window2_wiring.py, tests/test_rfq_nfl_unlocks_rul20261123.py,
  tests/test_rfq_prelock_rul20261123.py plus the new test file, all with the pinned venv, and
  report exact pass/fail counts. If an existing test fails because of your change, fix your change,
  not the test (unless the test asserts the exact pre-stamp record shape — then report it instead
  of editing silently).
- Commit nothing; leave the worktree dirty for coordinator review. List every file you created or
  modified in your final output, with per-file line counts.
