# S2 fee unification on the verified 0.035 — Dec 30, 2026 (OPS-226)

## Outcome

Every fee number in the S2 stack now comes from one verified input: the
KXMVECROSSCATEGORY combo maker coefficient 0.035. The old 0.07 stand-in in
the capital/reserve layer is retired. The one deliberate cushion above the
true fee is kept, but as its own named setting ($0.01 per contract), held
only at the shard-cash check and never inside a fee, a cap, or the reserve
prediction. That makes the canary's test exact: the predicted reserve for a
quote is now principal + verified fee, with the cushion journaled as a
separate line, so a venue-confirmed send can be compared to the prediction
to the cent with no ambiguity about what the prediction contains.

Code: commit `023f10909daaac1197c02446bc772b425e38d3ca` on
`beezy-ops/ops-226-read-budget-build2`, stacked on `1caf9e1` (kill-site
removal), pushed via the Git Data API route with exact SHA match and
read-back verified. This is the commit the re-arm deploys. Suite: 550
passed (546 baseline + 4 new canary tests). Frozen manifest verifies. The
runner was not armed or started; the broker, the follower, and Kalshi
state were not touched.

Authority: Astra ruling Dec 30, 2026
(`astra-rulings/2026-12-30-rfq-launch-ASTRA-RULING.md`, disagreement (b)):
fee calculation on the verified 0.035 before the canary, any reserve
cushion separate and tested, and do not remove a cushion merely to make
the test pass. Luc's order: get RFQ ready (Dec 30, 2026).

## The fee map (traced before changing anything)

| # | Site | Coefficient before | Feeds |
|---|------|------|-------|
| 1 | `s2_decide.MAKER_FEE_COEF_VERIFIED` / `verified_fee_per_unit()` | 0.035 (verified) | Pricing floor: the margin-floor price construction in `decide_s2` step 4 |
| 2 | `S2Config.fee_rate` (s2_config.py) | 0.07 stand-in | Everything below |
| 3 | `s2_candidate_config()` projection → `candidate.fee_max` | 0.07 (via #2) | `s2_risk.fee_bound()` → ledger `reserved_fee`, `worst_case()`, the `fee_bound_ok` entry test (decide step 5), the execution fee cap in `_check_execution_discrepancies`, the `book_execution` fallback |
| 4 | `s2_risk.venue_derived_count()` / `bound_contracts()` fee term `max(fee_rate·p·(1−p), $0.01 flat)` | 0.07 via callers; 0.07 defaults | Planning count `c_bound` (decide step 5, `pre_quote_check`) → worst case → predicted reserve |
| 5 | Ledger `check_and_reserve` → `res_fee` (fee_bound), `res_wc` (worst case = principal + fee) | 0.07 (via #3) | Journal: `persist_intent(reserved_fee, reserved_exposure = res_wc)`, the `s2_decision_meta` event's `worst_case`, the decision record |
| 6 | Engine pre-send shard check: `reserve = res_wc` vs `effective_free_cash` | 0.07 (via #5) | Send/abstain; `_reserved_since_read` |
| 7 | Canary comparison (operator-side, per the runner's canary-marker comment) | predicted reserve = journaled `reserved_exposure` (0.07-based) | The $25-restore decision after the first venue-confirmed 201 |

Grounding facts the map rests on:

- The Dec 26, 2026 demo probe (`KALSHI-DEMO-PROBE-2026-12-26.md`) measured
  the venue's count derivation from the REQUESTER seat: the fee term there
  was the requester's taker fee (0.07 fit 3 of 4 cells exactly), and a
  counterparty account drew a flat $0.01/contract shape. The maker fee
  actually charged was explicitly unmeasured by the probe.
- W-P3 (Dec 29, 2026) verified the combo maker coefficient 0.035 from the
  official Kalshi fee schedule (effective Jul 7, 2026) and the Jul 12, 2026
  KXMVE filing: exactly KXMVECROSSCATEGORY and variants, the quoter pays,
  fees ceiling-round to the centicent ($0.0001).

## What changed

- `s2_config.py`: new module constant `VERIFIED_MAKER_FEE_COEF = 0.035`
  with provenance. `S2Config.fee_rate` default is now that constant. New
  field `fee_reserve_cushion_per_contract: float = 0.01`, validated,
  included in `as_dict()` and the optional override keys.
- `s2_decide.py`: `MAKER_FEE_COEF_VERIFIED` now binds the shared constant;
  the stale comment claiming the 0.07 worst-case rate "remains unchanged"
  is rewritten.
- `s2_risk.py`: `venue_derived_count` / `bound_contracts` defaults are
  0.035 and the fee-inclusive fee term is the percentage shape only; the
  `max(...)` flat floor and `FLAT_FEE_RESERVE_PER_CONTRACT` are deleted,
  with the comment block rewritten to state the seat distinction (probe
  shapes were requester-seat; S2 predicts its own quoter-seat derivation
  at the verified maker coefficient; the read-back remains the authority).
  New `fee_cushion(count, cfg)` and `reserve_requirement(count, price,
  cfg)` = worst case + cushion. `worst_case` itself is unchanged in
  formula: principal + verified fee.
- `s2_engine.py`: the `s2_decision_meta` journal event now carries
  `reserved_fee`, `reserved_cushion`, `predicted_venue_reserve` (= the
  ledger worst case), and `reserve_requirement` as separate fields. The
  pre-send shard-cash sufficiency comparison and `_reserved_since_read`
  use the reserve requirement (prediction + cushion); the
  `s2_shard_balance_abstain` event keeps `reserve` as the predicted venue
  reserve and adds `reserve_requirement` / `reserved_cushion`. The header
  docstring and the `maker_fee_schedule` known-unknown text now record the
  partial resolution (marker key unchanged; the PROBE_CONFIRMED markers,
  which are the probe's historical record, are untouched).
- Frozen modules (`candidate.py`, `journal.py`, `risk.py`, `engine.py`,
  `settlement.py`, `manifest.py`) and all S1 files are untouched; the
  frozen manifest still verifies. No cap, stop, band, window, or envelope
  value changed.

## The cushion: disposition and value

Kept, made explicit, and moved to the one place it belongs.

- **What it was:** two hidden cushions. The 0.07-vs-0.035 spread (worth
  0.32c to 0.84c per contract across the quoting band) sat inside every
  fee, reserve, and cap computation. Separately, the count estimator's
  flat $0.01/contract floor sat inside the predicted count, so the
  predicted reserve mixed a fee prediction with an unlabeled margin.
- **What it is now:** one named parameter,
  `S2Config.fee_reserve_cushion_per_contract = $0.01 per contract`, equal
  to the largest per-contract fee reserve shape the probe observed (the
  counterparty account's flat $0.01). It is held only at the pre-send
  shard-cash sufficiency check, on top of the predicted venue reserve:
  the engine will not send unless the shard's effective free cash covers
  prediction + cushion.
- **Why it is not inside the predicted reserve:** at the canary's own
  numbers ($5 bound, p = 0.75) the requirement is $5.0594, above the $5
  canary cap. Putting the cushion inside the worst case would make the
  ledger's audit invariant (reserved worst case ≤ per-quote cap)
  integrity-halt the canary itself, and would blur the exact-cent
  comparison Astra requires. As a cash-availability margin it costs
  nothing in correctness: shard 1 holds $300 against a $5.06 requirement.
- **What it protects against:** the one genuinely unmeasured quantity left,
  the venue's live reserved-cash composition on combo quotes. If the venue
  reserves more than principal + verified fee on the canary send, the
  cushion is the first line of evidence about by how much, and the
  journal now separates the three lines so the read is unambiguous.

## The canary settling test

`tests/test_s2_canary_fee_settling.py` (new, 4 tests). Every expectation is
hand-computed inside the test with Decimal from the stated formulas, never
by calling the code under test. Config is the runner's canary shape
(`per_quote_cap = 5.00`).

- **Case A (target_cost, T = $5.00, p = 0.75):** fee term 0.0065625; count
  trunc2(5 / 0.7565625) = 6.60; principal $4.95; fee
  ceil-centicent(0.035 · 6.60 · 0.1875 = 0.0433125) = $0.0434; predicted
  venue reserve $4.9934; cushion 6.60 × $0.01 = $0.066; reserve
  requirement $5.0594. Asserted through `bound_contracts`, `fee_bound`,
  `worst_case`, `fee_cushion`, `reserve_requirement`, `pre_quote_check`
  (cap passes on the fee-only worst case, $4.9934 ≤ $5.00, even though the
  cash requirement exceeds $5: that separation is the design), and through
  the ledger end to end: `check_and_reserve` returns res_fee $0.0434 /
  res_wc $4.9934 and the stored `risk_quotes` row carries the same.
- **Case B (resolved, count 6, p = 0.75):** fee
  ceil-centicent(0.039375) = $0.0394; predicted reserve $4.5394; cushion
  $0.06; requirement $4.5994.
- **Case C (centicent boundary):** fee_bound(8, 0.5) = $0.0700 exactly
  (raw fee lands on a centicent boundary and must not round up);
  fee_bound(5.28, 0.75) = $0.0347 (raw 0.034650 rounds up).
- **Case D (single coefficient):** `S2Config().fee_rate`,
  `s2_candidate_config().fee_rate`, and
  `s2_decide.MAKER_FEE_COEF_VERIFIED` are all 0.035; the cushion default
  is 0.01; `fee_bound(6.60, 0.75)` = $0.0434 with the cushion nowhere
  inside the fee.

## Test updates beyond the new file

Legacy expectations that encoded the 0.07 stand-in or the flat-floor
estimator were re-based on independently recomputed (Decimal) values:
`test_s2_probe_resolution.py` (fee grid now the verified maker expression;
the probe record itself is unchanged history), `test_s2_venue_bound.py`
(estimator cells, named basket 27.14 / $19.9995, decide path 27.88 /
$19.9958, read-back cells 27.88 / 27.89 / count 2788, envelope points,
over-cap point 40.71 / $29.9992), `test_s2_excludes_fees_bound.py`
(fee-inclusive values only; the excludes-fees branch has no fee term and
is unchanged), `test_s2_worst_case_bound.py`, `test_s2_caps_25.py`
(planning bound 37.84 / WC $24.8974; the executed-quantity fixture left
untouched). Two execution fixtures encoded venue-reported fees above the
verified maker bound and were lowered under it with the basis noted in
comments (`test_s2_consolidated_fix_b.py` fee_actual 0.03 → 0.016 against
bound 0.0164 and its read-back breach cell 15.48 → 15.68 against the new
bound 15.67; `test_s2_readback.py` fee_actual 0.223 → 0.114 against bound
0.1143). No cap, halt, or read-back invariant was weakened: every gate
that refused before still refuses, at the recomputed boundary.

## Deploy record

- Re-arm deploys commit `023f10909daaac1197c02446bc772b425e38d3ca` on
  `beezy-ops/ops-226-read-budget-build2` (parent `1caf9e1`). Recreated
  through the Git Data API with tree and commit SHA matching exactly;
  remote ref read back at the same SHA.
- Worktree: `~/workspace/beezy/s2-read-budget-wt`. The arm was not
  started. The remaining re-arm preconditions (follower verification,
  recorder v2 flip, broker estate-wide, worktree switch, kalshi_429 kill
  reset) belong to their own lanes.
