# RES-12a — Batch 1 Packet (for agy / Gemini Flash)

Source spec: ~/workspace/beezy/argon-rulings/RUL-20261117-profitable-market-spec-verbatim.md (RUL-20261117-profitable-market-spec, Argon's compiled master build spec, Modules 0-10). Read Modules 0, 1, 2, 3, and the Batch-1 parts of Module 10 from that file. Build ONLY what is listed here.

Worktree: ~/workspace/mlb-betting-res12, branch feat/res-12-profitable-market-engine, base b044e99 (local HEAD; local refs are stale vs GitHub main — do not fetch, do not rebase).

## Scope

1. **Module 0 — `data/market_capability_matrix.csv`** (create the `data/` directory; it does not exist in this repo). Schema: `sport,market_group,junk_filter_gate,primary_execution_mode,combo_role`. Include the 12 grouped rows Argon listed in Module 0 of the spec, expanded so each distinct market named in the 47-market expansion has a row where the grouping makes that practical; at minimum ship Argon's 12 rows verbatim. Plus a small loader is NOT required in this batch; the CSV is the deliverable.

2. **Module 1 — `ev/capability_mask.py`** (new, standalone). Implement exactly as specced:
   - `CapabilityDecision` dataclass: `p_over_masked`, `p_under_masked`, `routing` in {"OVER_ELIGIBLE","ROUTE_TO_NO_TAKER","SGP_PROXY_ONLY","CONSENSUS_OUTLIER_ONLY"}, `reason_code`, `disp`, `edge_pp`.
   - Stage 1 `check_empirical_ceiling`: minutes-matched history (±6.0 min, fallback trailing 50 games if <15 matched), q95 and max_obs; hard ceiling rule: line > max(1.15*q95, max_obs + 1.0) AND zero exceedances across >= 30 games → clamp p_over_masked = min(p_over_raw, 0.005), routing ROUTE_TO_NO_TAKER, reason CAPABILITY_CEILING_ZERO.
   - Stage 2 `evaluate_archetype_gate`: all sport/stat rules in spec §1.3 with the exact thresholds (NBA points/rebounds/threes/assists-family/DD/TD; NFL rec/rush/pass/anytime_td; NHL sog/saves/goals-points; MLB k/outs/er and hr/tb/hits/sb; soccer consensus-only with >= 5 two-sided books).
   - Stage 3 `apply_winners_curse_damper`: pop_delta > 0.120 hard veto; peer corroboration lock (n_peer_books >= 2 or >= 1 sharp in {pinnacle, novig, prophetx}; (p_peer_med - q_book) >= 0.015 AND (p_model - p_peer_med) <= 0.060); concave damper for 0.080 < pop_delta <= 0.120: p_effective = q_book + 0.080 + 0.50*(pop_delta - 0.080).
   - `apply_capability_mask(...)` applies the three stages in order and returns the CapabilityDecision (P_lambda = p_over_masked).

3. **Module 2 — `ev/lambda_crossing.py` + `scripts/lambda_crossing_eval.py`** (new, standalone).
   - `QuoteSnapshot` input shape and `TrajectoryGrade` dataclass per spec §2.2 (including dislocation_retention property and settled ROI fields).
   - `evaluate_intraday_trajectory`: D_strike(lambda, tau) = 1.0 + tau / P_lambda; tau default 0.045 retail / 0.025 Novig taker; first-passage t_0 in [T-14h, T-30m] with freshness age_sec <= 300 and consensus-velocity lockout |P_cons(t_k) - P_cons(t_{k-1})| < 0.025; two-snapshot persistent t_1 (>= 300s later, still clears strike, no adverse consensus move >= 1.0pp); peak-odds t_max with offset minutes.
   - The eval script: a CLI that loads snapshot rows from a CSV/JSON file path given on the command line, applies the capability mask + trajectory evaluation, and prints the side-by-side table (unmasked close ROI, masked close ROI, t_0 ROI, t_1 ROI, t_max ROI, grouped by (book, hour_before_tip)) plus realized calibration gap. It must run offline on a synthetic input file; do NOT wire it to GCS/banked data in this batch.

4. **Module 3 — Power devig ROUTING ONLY (coordinator correction; Argon's "create" is wrong here).**
   - `mlb_core/odds/utils.py` ALREADY contains `devig_two_way(..., method="log")` (power) and `devig_three_way(..., method="power"/"shin"/"proportional")`. Do NOT rewrite or duplicate them. Only audit: if `devig_two_way(method="log")` does not actually solve sum q_i^k = 1, note it in your final message; do not change its behavior in this batch.
   - In `ev/props.py`: add, additively, a helper (e.g. `ladder_devig_fair(p_over_raw, p_under_raw, book, stat)`) that returns the Power-devig fair (method="log") when the book is in LADDER_DEVIG_BOOKS = {"novig","fanduel","hardrock","draftkings","bet365"} AND the stat is a skewed continuous-stat rung AND the proportional fair sits at p_prop <= 0.35 or >= 0.65; otherwise returns the existing proportional fair. Define LADDER_DEVIG_BOOKS as a module constant. Do NOT change any existing function's default behavior or any existing call site's result; the helper is new and unused by live paths in this batch. The rolling 14-day shadow circuit breaker from §3.1 is OUT of scope for Batch 1 (no live data wiring); note it as deferred in a code comment.

5. **Module 10 tests for this batch** (new files):
   - `tests/test_capability_mask.py`: all cases in spec Module 10 item 1 (Drummond 49.5 clamp; high-3PAr wing OVER_ELIGIBLE at spread -3.0 vs ROUTE_TO_NO_TAKER at spread -15.5; high-aDOT WR OVER_ELIGIBLE on 80+ rec_yds; low-aDOT TE ROUTE_TO_NO_TAKER; damper veto > 0.120 and peer gate).
   - `tests/test_lambda_crossing.py`: the synthetic 20-snapshot case in Module 10 item 2 (opens +145 crossing at t_0, persists at t_1 = t_0 + 6m, peaks +155 at t_max, steams to +105 by close; assert crossed_t0/crossed_t1 True, d_t0 = 2.45, d_peak = 2.55, dislocation_retention and settled ROI fields computed).

## HARD FENCES

- Standalone new modules only. Do NOT wire the capability mask or lambda-crossing into any live or served path, the officials flow, PRD-04, AUT-01, RES-11 shadow, NOV-03, or any scheduler/job.
- Do NOT touch gated evidence windows (RES-11 shadow, AUT-01 capture, PRD-04, NOV-03 maker study) or any file belonging to them.
- No new standing jobs or schedulers; no GCP, Vercel, or deploy changes.
- Existing-file edits must be additive and must not change existing callers' default behavior (Module 3 helper only).
- Do not create Batch 2/3 files in this run: no ev/tail_taker_layer.py, no ev/combo_taker_scanner.py, no ev/novig/waterfall.py, no ev/news_sniper.py, no ev/futures_sleeve.py, no scripts/discovery_screen.py.
- Do not edit ev/sgp_book_pricer.py, ev/sgp_proxy_builder.py, or ev/kalshi_rfq_pricer.py in this batch.

## Later batches (for the record — NOT this run)

- Batch 2 (RES-12b): Modules 4+5+6. Corrections baked in: ev/sgp_book_pricer.py (786 lines) and ev/sgp_proxy_builder.py (985 lines) ALREADY EXIST (copula_joint, SGP_ARCHETYPES, fit_book_sgp_params, predict_book_sgp_odds) — Module 6 is a gap audit, not a create; the copula lives in ev/sgp_book_pricer.py, NOT mlb_core/risk/copula_parlay.py as Argon wrote. ev/kalshi_rfq_pricer.py bug list is largely real (allow_same_game_combos=False confirmed; REJ_SGP_SAME_PLAYER exists; _pair_rho already has a `signed` parameter — check before "fixing").
- Batch 3 (RES-12c): Modules 7+8+9. Note: scripts/discovery_screen.py was already built under RES-09 (it is absent from this stale local base but exists on GitHub main) — Module 9 will be an upgrade audit, not a create.

## Verification (agy must do, coordinator will re-run)

Run: ~/workspace/.minutes-venv/bin/python -m pytest tests/test_capability_mask.py tests/test_lambda_crossing.py -q
Report the exact pass/fail counts and list every file created or modified.
