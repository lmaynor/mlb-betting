# BUILD PACKET — RES-12 RFQ Taker Window 2 Machinery (RUL-20261119)

Worktree: ~/workspace/mlb-betting-rfq-window2, branch feat/rfq-taker-window2 (base: current main).
Governing documents (read them before coding):
- Pre-registration (LOCKED, the contract for this build): ~/workspace/beezy/rfq-window2-preregistration-2026-11-19.md
- Ruling: ~/workspace/beezy/argon-rulings/RUL-20261119-rfq-taker-window2-verbatim.md

FENCES (hard): signal/decision only. NO venue clients, NO order placement, NO network, NO imports from any execution module. Do NOT change scan_combos or ComboLiabilityGuard behavior/defaults (Window 1 stays frozen). Do NOT touch schedulers, deploy scripts, or any file outside the list below. The ONLY permitted edit to an existing file is the roi_no_taker denominator fix in ev/combo_taker_scanner.py (item 1) plus any test-expectation updates that fix legitimately forces (item 5).

## Item 1 — roi_no_taker denominator fix (ev/combo_taker_scanner.py)

Audit finding (coordinator-verified Nov 19, 2026): evaluate_combo computes
`roi_no_taker = net_cons_edge / ask_no`. The governing definition prices ROI on
collateral cost c = Ask_NO + Fee_taker. Change ONLY the denominator:

    roi_no_taker = (net_cons_edge / (ask_no + fee_taker)) if (ask_no + fee_taker) > 0 else 0.0

Add a short comment citing the audit (collateral-inclusive denominator per
RUL-20261119 Q5; pre-registration §8). Nothing else in the file changes.

## Item 2 — NEW FILE ev/combo_taker_window2.py

Pure, signal-only module implementing the pre-registered Window 2 package.
Imports allowed: stdlib, numpy, and from ev.combo_taker_scanner
(ComboCandidate, ComboLeg, ComboNoSignal, ComboLiabilityGuard, evaluate_combo,
_make_leg_stub) and ev.kalshi_rfq_pricer (pair_rho_true), ev.sgp_book_pricer
(copula_joint). Per-contract taker fee uses the scanner's inline formula
0.07 * ask_no * (1 - ask_no) (multiplier 1.0); do NOT import mlb.execution.

### 2a. Window2Config (frozen dataclass, ALL values are the locked defaults)
- lambda_leg=0.50, lambda_game=0.15, batch_window_sec=60
- tier_a_roi_threshold=0.12, tier_b_cap_fraction=0.40, release_mins_to_tip=60
- combo_cap_tier_a=10.0, combo_cap_tier_b=5.0, max_contracts_per_combo=40
- shared_leg_cap=35.0, player_cap=50.0, game_cap_dollars=150.0,
  game_pool_fraction=0.25, game_max_combo_legs=15, daily_pool=600.0
- r_max=2.00, roi_input_floor=-0.50, hinge_roi=0.030, eb_k0=100.0,
  eb_family_min_rows=30, output_clamp=0.50, output_floor=-1.0,
  cold_start_haircut=0.50
- trust_floor_fires=100, trust_floor_evaluated=250, trust_floor_days=7,
  derank_multiplier=0.75
- breaker_min_fires=50, breaker_min_days=5, breaker_mean_pnl=-0.020
- theta_stress=0.000, stress_dispersion_mult=1.5,
  stale_pad_near=0.030 (age_sec>1800 and mins_to_tip<=120),
  stale_pad_far=0.010 (age_sec>3600), stale_near_age_sec=1800,
  stale_far_age_sec=3600, stale_near_mins_to_tip=120,
  cond_b_roi=1.50, cond_b_ratio=2.50

### 2b. Families
FAMILIES = ("NBA_PROP", "NHL_PROP", "NFL_PROP", "GAME_LINE").
leg_family(leg) -> str: if leg.player_norm: {"nba":"NBA_PROP","nhl":"NHL_PROP",
"nfl":"NFL_PROP"}[leg.sport.lower()] (unknown sport with a player -> raise
ValueError; fail closed, do not guess). Else "GAME_LINE".

FamilyTrustBook: tracks per-family settled FIRE counts, distinct game days,
summed pnl_per_contract, and settled EVALUATED counts.
- add_fire(family, day, pnl_per_contract), add_evaluated(family, day)
- regime(family) -> "TRUSTED" | "ACCRUING" | "CIRCUIT_BROKEN":
  CIRCUIT_BROKEN if fires>=breaker_min_fires and days>=breaker_min_days and
  mean_pnl <= breaker_mean_pnl; else TRUSTED if days>=trust_floor_days and
  (fires>=trust_floor_fires or evaluated>=trust_floor_evaluated); else ACCRUING.
- tau(family): TRUSTED 1.00, ACCRUING derank_multiplier, CIRCUIT_BROKEN 0.0.
- combo_family(legs, book) -> (family_label, regime, tau): per-leg families;
  weakest regime wins (CIRCUIT_BROKEN < ACCRUING < TRUSTED); label = the
  weakest leg's family (first such leg in leg order on ties).

### 2c. Calibration (Q5 estimator, exactly as pre-registered §6)
fit_calibrator(rows, cfg) where rows are dicts with keys:
  roi_claimed (float), ask_no (float), pnl_per_contract (float, settled),
  family (str).
Per row: fee = 0.07*ask_no*(1-ask_no); collateral = ask_no + fee;
realized_roi = pnl_per_contract / collateral (skip rows with collateral<=0);
x = ln(1 + min(max(roi_claimed, roi_input_floor), r_max)).
Pooled fit: weighted ridge least squares of realized_roi on [1, x,
max(0, x - ln(1+hinge_roi))], weights = collateral, ridge penalty 1e-6 on the
two slope coefficients only (not the intercept). Solve with numpy.
Family fits: same form per family, only for families with >=
eb_family_min_rows rows; otherwise the family curve IS the pooled curve.
Quartile clamp: split fit rows into quartiles by x; collateral-weighted mean
realized_roi per quartile; if Q4 < Q3, x_cap = max x among Q3 rows else None.
RoiCalibrator:
- predict(roi_claimed, family) -> float: x as above, clamp x at x_cap if set;
  w = 0 if family_rows < eb_family_min_rows else
  family_rows/(family_rows + eb_k0); value = w*family_curve(x) +
  (1-w)*pooled_curve(x); return min(output_clamp, max(output_floor, value)).
- sizing_value(roi_claimed, family, cold_start: bool): predict(...) *
  (cold_start_haircut if cold_start else 1.0).
Store per-family row counts on the calibrator. Deterministic; no randomness.

### 2d. ROTTEN_LEG_V2 (Q4, shadow-only)
@dataclass LegStressInputs: p_max: Optional[float]=None,
q_kalshi: Optional[float]=None, disp: Optional[float]=None,
age_sec: float=0.0.
@dataclass RottenLegV2Result: flag: bool, conditions: Tuple[str,...],
edge_stress: float, worst_leg_index: int, p_hi: Tuple[float,...].
rotten_leg_v2(candidate, signal, stress: Sequence[Optional[LegStressInputs]],
cfg) -> RottenLegV2Result:
- mins_to_tip = (min(leg.game_start_ts) - candidate.now_ts)/60.
- Per leg j: components = [p_j]; add p_max if not None; add q_kalshi if not
  None; add p_j + stress_dispersion_mult*disp if disp is not None.
  pad = stale_pad_near if (age_sec>stale_near_age_sec and
  mins_to_tip<=stale_near_mins_to_tip) else (stale_pad_far if
  age_sec>stale_far_age_sec else 0.0).
  p_hi_j = min(0.99, max(components) + pad).
- Stressed edge per leg: rebuild the TRUE copula exactly as evaluate_combo
  does (stubs via _make_leg_stub, Sigma_true via pair_rho_true for same-game
  pairs, copula_joint) with leg j's p_lambda replaced by p_hi_j;
  edge_j = (1 - P_stress_j) - signal.ask_no - fee_per_contract.
  edge_stress = min_j edge_j; worst_leg_index = argmin.
- Condition A: edge_stress < cfg.theta_stress -> "EDGE_COLLAPSE".
  Condition B: signal.roi_no_taker > cfg.cond_b_roi and signal.p_true_yes > 0
  and (candidate.bid_yes / signal.p_true_yes) > cfg.cond_b_ratio
  -> "TAIL_RATIO_ANOMALY". flag = any condition. NEVER raises on missing
  stress inputs (None entry = all-None defaults for that leg).

### 2e. Admission engine + shadow log (Q1/Q2/Q6 + Ledger B-shadow)
@dataclass Window2Fire: candidate: ComboCandidate, signal: ComboNoSignal,
stress: Tuple[Optional[LegStressInputs],...] = (), day: str = "".
@dataclass Window2Decision (the shadow-log record; one per fire):
combo_id, day, batch_start_ts, tier ("A"/"B"), family, family_regime,
tau_fam, roi_claimed, roi_cal, sizing_roi, score, n_shared_leg, n_game,
discount (the 1/(1+...) factor), contracts, collateral, admitted (bool),
refusals (Tuple[str,...] of cap/reason names), rotten_leg_v2 (bool),
rotten_leg_v2_conditions, edge_stress, legacy_rotten_leg (signal.has_rotten_leg),
window1_admitted (Optional[bool]).
class Window2Admission:
- __init__(cfg, calibrator, trust_book, cold_start=True)
- run_day(fires, day) -> List[Window2Decision]:
  * Only fires with signal.fires True are candidates for admission; non-fires
    get NO decision record (the harness logs them separately).
  * ALSO run the Window 1 shadow comparison: a fresh ComboLiabilityGuard,
    iterating fires in now_ts order, liability convention stake =
    min(15.0, ask_no*100.0) set on a COPY of the candidate (do not mutate the
    caller's candidate), guard.admit -> window1_admitted per combo_id.
  * Batching: batch key = floor(now_ts / batch_window_sec); process batches
    in ascending order. Within a batch: repeat until no candidate remains:
    compute S_i for every remaining candidate against CURRENT day state
    (n_shared_leg = admitted fires today sharing >=1 identical
    (game_id, player_norm, stat) leg key; n_game = admitted fires today
    touching the same game_id), pick max S_i (ties: earlier now_ts, then
    combo_id), attempt admission; on refusal record the decision with
    refusals and remove from the batch pool (do NOT retry within the day).
  * Tier: "A" iff roi_cal >= tier_a_roi_threshold and regime == "TRUSTED"
    else "B". Circuit-broken regime -> admitted=False,
    refusals=("FAMILY_CIRCUIT_BROKEN",), contracts=0, collateral=0.0.
  * Contracts: unit = ask_no + fee; cap_dollars = tier combo cap;
    contracts = min(max_contracts_per_combo, max(1, floor(cap_dollars/unit)));
    collateral = contracts * unit.
  * Cap checks (all must pass at that collateral; refusal names in order):
    "DAILY_POOL" (day collateral + collateral <= daily_pool),
    "GAME_CAP" (game collateral + collateral <= min(game_cap_dollars,
    game_pool_fraction*daily_pool)),
    "GAME_LEG_COUNT" (game admitted combo-legs + len(legs) <=
    game_max_combo_legs),
    "SHARED_LEG_CAP" per distinct leg key (usage + collateral <=
    shared_leg_cap),
    "PLAYER_CAP" per distinct (game_id, player_norm) (usage + collateral <=
    player_cap).
    Tier B reservation: if tier=="B" and mins_to_tip > release_mins_to_tip,
    additionally require tier-B usage of EACH cap + collateral <=
    tier_b_cap_fraction * that cap's value (daily pool fraction uses
    tier_b_cap_fraction*daily_pool; game uses fraction of the game cap;
    leg-count is not a dollar cap — apply the fraction to it too:
    tier-B game combo-legs + len(legs) <= floor(tier_b_cap_fraction *
    game_max_combo_legs)); refusal name "TIER_B_RESERVATION" when only the
    reservation check fails.
    Track tier-B usage separately from total usage for every cap key.
  * On admission, update all usage counters (total + tier-B if tier B),
    admitted combo-leg structures for n_shared_leg/n_game computation.
  * sizing_roi in the record uses cold_start=self.cold_start.
- The engine NEVER calls evaluate_combo and NEVER mutates candidates.

Module docstring: state the governing ruling + pre-registration path, the
shadow-only fence, and that Window 1 defaults are untouched.

## Item 3 — NEW FILE tests/test_combo_taker_window2.py
Use the existing test style (see tests/test_tail_and_combo_taker.py helpers:
_leg/_candidate with sport="nfl", game_start_ts=NOW+3600). Build signals by
calling evaluate_combo on constructed candidates (choose p_lambda/bid_yes so
combos fire Blade 3: roi>=0.030 and net_true_edge>=0.025, age>=600,
game_start >= now+900). Fit calibrators on small synthetic settled-row sets.
Required tests:
1. test_tier_b_reservation_caps_at_40_percent_before_release: many Tier B
   fires, one game, mins_to_tip>60; assert tier-B collateral <= 0.40*150 game
   cap and <= 0.40*600 pool; then the same fires with game_start within 60
   min admit strictly more collateral.
2. test_shared_leg_cap_stops_pileup_at_35: >=10 fires sharing one
   (game, player, stat) leg; assert total admitted collateral charged to that
   leg <= 35.0 and at least one refusal names SHARED_LEG_CAP.
3. test_rotten_leg_v2_shadow_never_blocks: a fire whose stress inputs make
   V2 flag True (huge p_max on one leg) is still admitted when caps allow;
   decision.rotten_leg_v2 is True and admitted is True.
4. test_rotten_leg_v2_condition_b: claimed roi > 1.50 and
   bid_yes/p_true_yes > 2.50 -> flag with TAIL_RATIO_ANOMALY.
5. test_calibration_clamps_at_plus_50_percent: calibrator fit on rows with
   high realized ROI; predict(roi_claimed=150.0) <= 0.50.
6. test_calibration_shrinks_explosion_rows: fit on synthetic rows where
   tiny-ask rows realized poorly; predict for a huge claimed ROI is far below
   the raw claim and below predict for a moderate clean claim's ratio
   (assert predict(50.0) < 5.0).
7. test_circuit_breaker_excludes_family: trust book with a family at
   fires>=50, days>=5, mean<=-0.020 -> its fires refused with
   FAMILY_CIRCUIT_BROKEN, contracts 0.
8. test_below_floor_family_deranked_and_tier_b_only: ACCRUING family ->
   tau 0.75 in decisions, tier "B" even with roi_cal >= 0.12.
9. test_composite_discount_second_identical_leg: two fires in one 60s batch
   sharing a leg; the second decision's n_shared_leg >= 1 and its discount
   factor == 1/(1+0.50*1+0.15*1) (within 1e-9) if it shares the game too.
10. test_game_leg_count_cap: fires whose legs would push one game past 15
    admitted combo-legs -> refusal names GAME_LEG_COUNT.
11. test_daily_pool_cap: enough fires across games -> cumulative admitted
    collateral <= 600 and a refusal names DAILY_POOL.
12. test_window1_shadow_logged_and_legacy_defaults_untouched: decisions
    carry window1_admitted as bool; ComboLiabilityGuard() defaults still
    75/150/15 after a run_day.
13. test_roi_denominator_includes_fee (scanner fix): construct a firing
    candidate with ask_no=0.50 (bid_yes=0.50); fee=0.0175; assert
    signal.roi_no_taker == net_cons_edge/(0.50+0.0175) recomputed from
    signal.p_cons_yes, within 1e-9; and assert it differs from
    net_cons_edge/0.50.

## Item 4 — run the tests
Run: ~/workspace/.minutes-venv/bin/python -m pytest
tests/test_combo_taker_window2.py tests/test_tail_and_combo_taker.py
tests/test_kalshi_rfq.py -q  (from the worktree root). Fix failures in your
own new code. 

## Item 5 — existing-test fallout from Item 1
If the denominator fix changes any existing test expectation in
tests/test_tail_and_combo_taker.py or tests/test_kalshi_rfq.py, update ONLY
the affected numeric expectation, and list every such change (file, test,
old, new) in a short markdown file WINDOW2_BUILD_NOTES.md in the worktree
root, together with: files created/changed, the test command you ran and its
result counts. Do not commit anything; leave the worktree dirty for review.
