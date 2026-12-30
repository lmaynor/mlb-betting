# s2-intake Pre-Decision Screens Inventory (`SCREENS.md`)

Source baseline: branch `beezy-ops/ops-226-read-budget-build2`, HEAD `5adb606`.
Files audited:
- `beezy-ops/mak02-participation/runner.py` (`WSEventPrefilter`, `_classify_rfq_created`, `parse_rfq_msg`)
- `beezy-ops/mak02-participation/admission.py` (`parse_venue_created_ts`, `classify_admission`, `DeadlineEventQueue`)
- `beezy-ops/mak02-participation/candidate.py` (frozen control/S1 candidate; noted for completeness — `s2_decide.py` never routes through `candidate.decide`)
- `beezy-ops/mak02-participation/s2_runner.py` (`S2Runner.handle_event`, `S2Runner.on_rfq_created`, `main` queue wiring)
- `beezy-ops/mak02-participation/s2_decide.py` (`decide_s2`, `_parse_shape`, `_extract_timing`, `_book_count_ok`)
- `beezy-ops/mak02-participation/s2_engine.py` (`S2Engine.process_rfq`)

## Invariant

A screen is marked **RUST** if and only if:
1. It depends solely on the raw WS frame JSON + static configuration (plus `s2-intake`'s own intake state for dedup, tombstones, and venue-age freshness), AND
2. Dropping the frame in `s2-intake` matches what the Python S2 path drops at the top of its waterfall with the same reason code (preserving partition counts and audit sampling).

Anything stateful (journal decided pre-check, BestBook tape, ESPN tipoff snapshot, prop anchors, risk ledger, component index, shard balance), audit-sampled, or preceded in `s2_runner.py` by a stateful check is marked **CORE**.

## Intake Pipeline & Pre-Decision Screens (in exact order)

| # | Screen / Check | Python Source | Reason Code | Disposition | Rationale |
|---|---|---|---|---|---|
| 1 | JSON parse, object check, non-empty `id`/`rfq_id`, `mve_selected_legs`/`legs` must be array if truthy | `runner.py:_classify_rfq_created` (L363-L382), `runner.py:parse_rfq_msg` (L322-L360), `s2_runner.py:on_rfq_created` (L1515-L1519) | `UNPARSED_AT_INTAKE` (Python counter: `unparsed`) | **RUST** | Pure frame syntax check at very top of both prefilter and `on_rfq_created`. Count-only if no `rfq_id` is present; emits `drops.sock` record when an `rfq_id` is extractable. |
| 2 | Claim-once dedup (100k ring) | New in `s2-intake` (Neon ruling §2; brief step 2) | `DUPLICATE_AT_INTAKE` *(new; to be ratified in program report)* | **RUST** | First sight of `rfq_id` claims it in a 100k-entry ring/LRU set. Re-deliveries emit a `drops.sock` record and never consume queue or worker capacity. |
| 3 | Deleted tombstone check at intake | `admission.py:DeadlineEventQueue.put_rfq_status` (L324-L335) | `RFQ_DELETED_EVICTED` (`drop_stage: "intake"`) | **RUST** | Checks `deleted_set` maintained from `rfq_deleted` frames. Mirrors v2 Python tombstone semantics verbatim. |
| 4 | Venue-age freshness drop at intake (`venue_age > 15 s`, offset-corrected; `receipt_fallback` if `created_ts` missing) | `admission.py:parse_venue_created_ts` (L30-L60), `admission.py:DeadlineEventQueue.put_rfq_status` (L336-L353), `s2_config.py:intake_freshness_bound_s` (L130) | `STALE_AT_INTAKE` (`drop_stage: "intake"`) | **RUST** | Exact mirror of v2 dual-timestamp intake drop with WS `Date`-header server offset calibration. |
| 5 | Non-NBA / empty-legs prefilter (no dict legs, or any dict leg whose `event_ticker` does not start with `"KXNBA"`) | `runner.py:_classify_rfq_created` (L375-L382), `s2_runner.py:on_rfq_created` (L1521-L1526) | `S2_ABSTAIN_NOT_NBA` | **RUST** | Pure frame check executed at the very top of both `WSEventPrefilter` and `s2_runner.on_rfq_created`, strictly before journal pre-check, ESPN snapshot check, and leg building. |
| 6 | Queue-saturation eviction (cap 512, evict oldest) | New in `s2-intake` (Neon ruling §2; replaces Python's 20k FIFO-reject overflow) | `STALE_AT_INTAKE` (`drop_stage: "queue"`) | **RUST** | Bounded newest-first `BTreeMap` evicts min `(tier, created_ts, rfq_id)` on saturation without blocking the WS reader. |
| 7 | `rfq_deleted` O(1) eviction while queued | `admission.py:DeadlineEventQueue.evict_rfq` / `_pop_next_locked` (L270-L282, L400-L413) | `RFQ_DELETED_EVICTED` (`drop_stage: "queue"`) | **RUST** | Removes queued RFQ immediately in O(1) via secondary index and emits drop record; forwards to `lifecycle.sock` if already dispatched and active. |
| 8 | Pop-time freshness & queue-wait re-check (`venue_age > bound` or `queue_wait > 1.0 s`) | `admission.py:DeadlineEventQueue._pop_next_locked` (L417-L433), Neon ruling §2 | `STALE_AT_INTAKE` (`drop_stage: "pop"`) | **RUST** | Re-checked immediately before dispatching on `work.sock`; dropped pops do not consume a credit. |
| 9 | Pre-queue `same_game` admission proof A (duplicate non-empty `event_ticker`) | `admission.py:classify_admission` (L128-L143), `runner.py:WSEventPrefilter` (L676-L692) | `excluded_same_game` (prefilter) / `S2_ABSTAIN_SAME_GAME` (`decide_s2`) | **CORE** | Two reasons prevent moving this to Rust without changing Python semantics: (a) `WSEventPrefilter` preserves a deterministic 1% audit sample (`audit_sample_selected(rfq_id, 0.01)`) that flows through the engine and feeds `audit_would_exclude_admitted`; (b) in `s2_runner.py`/`decide_s2`, stateful checks (journal pre-check, ESPN stale, leg build) and shape checks run before `S2_ABSTAIN_SAME_GAME`, so dropping unconditionally in Rust would shift partition counts. |
| 10 | Pre-queue `same_game` admission proof B & `timing_dead` exclusion | `admission.py:classify_admission` (L145-L217) | `excluded_same_game` / `excluded_timing_dead` | **CORE** | Stateful: depends on `GameScheduleCache` built from BestBook tape + ESPN tipoff snapshot. |
| 11 | Parked read-outage skip | `s2_runner.py:S2Runner.handle_event` (L522-L524) | *(skip, no decision)* | **CORE** | Stateful: depends on `outage_tracker.parked`. |
| 12 | Already-decided journal pre-check | `s2_runner.py:S2Runner.handle_event` (L525-L542), `s2_runner.py:on_rfq_created` (L1528-L1531) | *(existing decision)* | **CORE** | Stateful: SQLite journal lookup (`journal.decision_for_rfq`). |
| 13 | ESPN snapshot staleness gate | `s2_runner.py:on_rfq_created` (L1533-L1600) | `S2_ABSTAIN_ESPN_SNAPSHOT_STALE` | **CORE** | Stateful: depends on live ESPN scoreboard snapshot age. Runs before leg build and `decide_s2`. |
| 14 | Leg input construction (tape constituents, prop anchors, FV models, book counts, game start timing) | `s2_runner.py:on_rfq_created` (L1601-L1661) | `S2_ABSTAIN_FV_MISSING` / `S2_ABSTAIN_BOOK_COUNT` / `S2_LEG_BUILD_FAILED` | **CORE** | Stateful: depends on BestBook tape, ESPN snapshot, prop serving artifacts, and ParlayAPI cache. Runs before `decide_s2`. |
| 15 | Fee reconciliation pause | `s2_runner.py:on_rfq_created` (L1670-L1678) | *(skip: `paused_fee_reconciliation`)* | **CORE** | Stateful: depends on `fee_reconciler.paused`. |
| 16 | Engine kill / integrity / envelope halt gate | `s2_engine.py:S2Engine.process_rfq` (L1217-L1228) | `S2_STOP_KILLED` | **CORE** | Stateful: depends on journal kill switch, integrity halt, and risk ledger halt. |
| 17 | Engine parked read-outage gate | `s2_engine.py:S2Engine.process_rfq` (L1230-L1240) | `STATE_PARKED_READ_OUTAGE` | **CORE** | Stateful: depends on `outage_tracker.parked`. |
| 18 | Quotes stop UTC cutoff (`2027-01-17T23:59Z`) | `s2_engine.py:S2Engine.process_rfq` (L1242-L1252) | `S2_ABSTAIN_QUOTES_STOPPED` | **CORE** | Preceded by steps 11-17 in `s2_runner.py` / `s2_engine.py`; dropping at intake would override earlier stateful reason codes (e.g. `S2_STOP_KILLED`). |
| 19 | Shape / quantity validation (`contracts_fp` == 1, out of `[2, 25]`, invalid `target_cost_dollars`, unknown shape) | `s2_decide.py:_parse_shape` (L214-L270), `decide_s2` (L333-L340) | `S2_ABSTAIN_QUANTITY_ONE` / `S2_ABSTAIN_QUANTITY_OUT_OF_RANGE` / `S2_ABSTAIN_INVALID_TARGET_COST` / `S2_ABSTAIN_SHAPE_UNKNOWN` | **CORE** | Although computable from the frame alone, `s2_runner.py` evaluates steps 12-18 (journal, ESPN stale, leg build, kill/outage) **before** calling `decide_s2`. Dropping here in Rust would change the emitted reason code on frames that would fail ESPN/leg-build first. Re-evaluate only if the Python waterfall promotes `_parse_shape` above step 12. |
| 20 | Leg count (`< min_legs` or `> max_legs`) | `s2_decide.py:decide_s2` (L343-L344) | `S2_ABSTAIN_LEG_COUNT` | **CORE** | Preceded by steps 12-19; same reason-code precedence invariant as #19. (Note: 0-leg frames are already caught by #5 as `S2_ABSTAIN_NOT_NBA`, matching `runner.py` and `s2_runner.py:1522`.) |
| 21 | Sport check (`leg.sport != "nba"`) | `s2_decide.py:decide_s2` (L345-L346) | `S2_ABSTAIN_NOT_NBA` | **CORE** | Redundant after #5 (`KXNBA` prefix), kept in Python for defense-in-depth on resolved leg `sport`. |
| 22 | Same-game check on resolved `game_key` | `s2_decide.py:decide_s2` (L347-L348) | `S2_ABSTAIN_SAME_GAME` | **CORE** | Stateful: requires resolved `game_key` from tape/schedule mapping. |
| 23 | Side / `p_cons_yes` validation | `s2_decide.py:decide_s2` (L349-L352) | `S2_ABSTAIN_BAD_LEG_INPUT` | **CORE** | Requires built leg probability `p_cons_yes` (tape/model). |
| 24 | Timing window (`pregame`, 10-840 min out), ET slate date & 14 h span | `s2_decide.py:decide_s2` (L354-L363) | `S2_ABSTAIN_TIMING_UNKNOWN` / `S2_ABSTAIN_TIMING` / `S2_ABSTAIN_SLATE` | **CORE** | Stateful: requires ESPN `game_start_ts` and `game_status`. |
| 25 | Leg source-timestamp staleness (two-sided, 600 s; model-implied exempt) | `s2_decide.py:decide_s2` (L368-L376) | `S2_ABSTAIN_STALE_INPUT` | **CORE** | Stateful: requires per-leg observation `source_ts` and pricing construction marker. |
| 26 | Book count gate (`>= 3`; constructed/FV sources exempt) | `s2_decide.py:decide_s2` (L380-L395) | `S2_ABSTAIN_BOOK_COUNT` | **CORE** | Stateful: requires tape book counts and `price_source`. |
| 27 | Raw consensus NO fair, band `[0.603, 0.90]`, margin-floor pricing (0.035 fee) | `s2_decide.py:decide_s2` (L398-L446) | `S2_ABSTAIN_OUT_OF_BAND` / `S2_ABSTAIN_MARGIN_FLOOR` | **CORE** | Pricing logic (explicitly kept in Python per ruling §1, §5). |
| 28 | Fee bound, winning-payoff check, per-quote worst-case cap | `s2_decide.py:decide_s2` (L448-L479) | `ABSTAIN_FEE_BOUND` / `S2_ABSTAIN_PER_QUOTE_CAP` | **CORE** | Depends on computed quote price and `S2Config` caps. |
| 29 | Component bridge check | `s2_decide.py:decide_s2` (L482-L497) | `ABSTAIN_COMPONENT_BRIDGE` | **CORE** | Stateful: requires `ComponentIndex` built from journal. |
| 30 | Risk ledger caps / atomic reservation / shard balance / send freshness | `s2_engine.py:S2Engine.process_rfq` (L1270+) | `S2_ABSTAIN_*` / `S2_SEND_FRESHNESS_ABORTED` | **CORE** | Stateful: risk ledger, rate broker, Kalshi REST state. |

## Non-S2 Reference (`candidate.py`)

`candidate.py` (frozen control/S1 arm, `mak02_nearfair_participation_v1`) defines `R_LEG_COUNT`, `R_NOT_NBA`, `R_SAME_GAME`, `R_TIMING`, `R_SLATE`, `R_FRESHNESS`, `R_QUANTITY`, `R_QUANTITY_UNKNOWN`, `R_BAND`, `R_FEE_BOUND`, `R_PER_QUOTE_LOSS`, `R_COMPONENT_BRIDGE`, `R_COMPONENT_CAP`, `R_DATE_CAP`, `R_CONTROL_ARM`. `s2_decide.py` explicitly never routes through `candidate.decide`; only `candidate.fee_bound_ok`, `candidate.consensus_no_fair`, `candidate.nearest_tick_ties_down`, `candidate.ComponentIndex`, and `candidate.ET` are shared.

## Note on "Ratified Exclusions and Exact-$10 Preview"

The brief asked to mark the ratified exclusions and exact-$10 preview named in the Neon ruling as **RUST** if and only if they are frame+static-config computable, and otherwise **CORE** with explanation.

Inspection of the current branch (`runner.py`, `admission.py`, `candidate.py`, `s2_decide.py`, `s2_engine.py`, `s2_runner.py`, `s2_config.py`) shows **no** ratified-exclusion screen and **no** exact-$10 preview screen implemented in the Python decision waterfall (`target_cost_dollars == 10.0` appears only in a synthetic fixture in `s2_profile_replay.py:1048` and in recorded `funnel_rfqs` data). Accordingly, neither rule is implemented in Rust; if either is later added to the Python waterfall, it must be promoted here under the same precedence and static-input invariant.

## Implemented Rust Screen Precedence Summary

In `src/screens.rs` and `src/pipeline.rs`:
1. `UNPARSED_AT_INTAKE` (syntax / missing `rfq_id` / non-array legs)
2. `DUPLICATE_AT_INTAKE` (100k claim-once ring)
3. `RFQ_DELETED_EVICTED` (deleted tombstone set)
4. `STALE_AT_INTAKE` (offset-corrected venue age > freshness bound, default 15.0 s; `receipt_fallback` when `created_ts` is missing)
5. `S2_ABSTAIN_NOT_NBA` (no dict legs, or any dict leg with `event_ticker` not starting with `"KXNBA"`)

All 5 match the exact top-of-waterfall behavior in `runner.py`, `admission.py`, and `s2_runner.py` with zero dependency on stateful stores or audit sampling.
