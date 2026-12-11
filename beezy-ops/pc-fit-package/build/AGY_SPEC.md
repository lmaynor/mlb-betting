# AGY SPEC — RES-14 pc-fit-package scripts

Write these files into ~/workspace/beezy/pc-fit-package/ :
  scripts/blend_math.py, scripts/job1_blend_refit.py, scripts/job1b_shrink_fit.py,
  scripts/job2_mask_threshold_fit.py, run_all.sh, run_all.bat, run_all.ps1, requirements.txt

HARD RULES:
- Pure standalone Python. Imports allowed: stdlib, numpy, pandas, scipy. NO imports of any
  mlb-betting repo module. Scripts locate data via paths relative to the package root
  (parent of scripts/), read data/screen_panel.csv and data/board_panel.csv, and write
  outputs into results/ at the package root (create it if missing).
- Every script takes an optional --smoke flag. Smoke mode = coarser grids + restricted data
  slices as specified per script; must finish in a few minutes on a 2-core VM.
- Deterministic: no RNG anywhere except none needed. Sort all outputs stably.
- All log-loss computations clip probabilities to [1e-6, 1-1e-6] unless stated otherwise.

## Data schemas (already built; do not change)

data/screen_panel.csv columns:
  sport (nba/nhl/mlb), stat (points, rebounds, threes, assists, pra, pr, pa,
  shots_on_goal, saves, ...), game_date (YYYY-MM-DD), player, line, p_model, p_mkt,
  n_books, dispersion, med_over_dec, med_under_dec, outcome (1.0/0.0, no NaNs).
  p_model = RES-09 screen model prob; p_mkt = median-book market prob.

data/board_panel.csv columns:
  sport (nba/nhl/nfl), day (YYYY-MM-DD, CT board day), player, player_norm, team, opp,
  game_key, commence, utc_date, et_date, stat_raw (nba: points/rebounds/assists/threes/
  pra/pr/pa/ra/steals/blocks; nhl: sog/goals/assists/points/blocked_shots/pp_points/saves;
  nfl: rec_yds/receptions/rush_yds/rush_attempts/pass_attempts/pass_completions/pass_yds/
  pass_tds/interceptions/anytime_td), line, p_model (production P(over)), p_over_market,
  p_over_blend, best_over_odds (American), best_over_dec, q_book (vig-included implied
  prob of best_over_odds), best_over_book, p_peer_med (may be NaN), peer_src, n_peer_books,
  has_sharp_peer (bool), sharp_ref_book (may be NaN), cons_disp, model_src, engine,
  stat_census, routing, reason_code, stage (stage3_veto / stage3_damped_pass /
  stage2_routing / clean_pass_stage3_not_engaged / NaN), damped, default_driven,
  actual_value, outcome (1.0/0.0, NaN = unsettled or push), settle_method.

## Production constants (embed verbatim in blend_math.py)

BLEND_C_BY_SPORT_STAT = {
  "nba": {"threes": 0.07, "rebounds": 0.14, "assists": 0.00, "ra": 0.00, "pr": 0.00,
          "pa": 0.00, "pra": 0.06, "points": 0.06, "steals": 0.00, "blocks": 0.00},
  "nhl": {"sog": 0.30, "saves": 0.15, "blocked_shots": 0.00, "points": 0.03,
          "goals": 0.03, "assists": 0.06, "pp_points": 0.00},
}
BLEND_C_TRAINED = {"nhl": {"goals": 0.37, "assists": 0.34, "points": 0.175, "saves": 0.35}}
PROD_KNEE, PROD_TAU = 0.08, 0.04                      # winner's-curse shrink
PROD_DAMPER = dict(veto_cap=0.120, knee=0.080, slope=0.50, peer_gap=0.015, corrob_cap=0.060)
SHARP_EXCHANGES = {"pinnacle", "novig", "prophetx"}
STAT_ALIAS = {"shots_on_goal": "sog"}                 # screen-panel NHL stat -> production key

def production_c(sport, stat, trained=False):
    stat = STAT_ALIAS.get(stat, stat)
    if trained:
        v = BLEND_C_TRAINED.get(sport, {}).get(stat)
        if v is not None: return v
    return BLEND_C_BY_SPORT_STAT.get(sport, {}).get(stat, 0.0)

## blend_math.py — required functions

- logit(p), sigmoid(x): numerically stable; clip p to [0.005, 0.995] inside logit
  (the study form's CLIP).
- blend_p(p_model, p_mkt, c, a=0.0, b=1.0): sigmoid(a + b*logit(p_mkt) +
  c*(logit(p_model)-logit(p_mkt))); vectorized over numpy arrays. NOTE in docstring:
  production serving additionally clamps |p_blend - p_mkt| <= 0.08; the fit follows the
  study form without the clamp, as the Nov 10 / Nov 16 fits did.
- log_loss(p, y): mean binary log-loss with clip [1e-6, 1-1e-6].
- fit_c_grid(p_model, p_mkt, y, grid): returns (best_c, ll_array) minimizing log-loss of
  blend_p(c) — vectorized: for each row, logit terms are linear in c, so compute the
  (n_rows x n_grid) matrix in chunks of at most 20,000 rows to bound memory.
- concave_shrink_factor(gap_raw, knee, tau): exp(-max(0, |gap_raw|-knee)/tau); tau>0.
- damper(p_model, q_book, p_peer_med, n_peer_books, has_sharp_peer, sharp_ref_book,
         veto_cap, knee, slope, peer_gap, corrob_cap) -> (passed: bool array,
         p_effective: array, reason: array of str). EXACT replica of production
         ev/capability_mask.apply_winners_curse_damper as invoked by the census via
         apply_capability_mask:
           * Where p_peer_med is NaN, substitute p_peer_med = q_book (production does
             this when stage 3 engages without a peer median).
           * pop_delta = p_model - q_book
           * if pop_delta > veto_cap -> (False, q_book, "DAMPER_VETO_UPPER_DIVERGENCE")
           * eff_sharp = has_sharp_peer OR (sharp_ref_book present and
             str(sharp_ref_book).lower().strip() in SHARP_EXCHANGES)
           * peer_count_ok = (n_peer_books >= 2) or eff_sharp
           * peer_closer = (p_peer_med - q_book) >= peer_gap
           * model_corroborated = (p_model - p_peer_med) <= corrob_cap
           * if not all three -> (False, q_book, "DAMPER_VETO_PEER_CORROBORATION")
           * if knee < pop_delta <= veto_cap: p_eff = q_book + knee + slope*(pop_delta-knee)
             else p_eff = p_model
           * -> (True, p_eff, "DAMPER_PASSED")
         Vectorize with numpy; reason as numpy str array.

## job1_blend_refit.py

Panels: "screen" (screen_panel.csv; date col game_date; market col p_mkt) and "board"
(board_panel.csv; date col day; market col p_peer_med — drop rows with NaN p_peer_med or
NaN outcome; screen panel: drop NaN outcome rows).
Cells: group by (sport, stat) using stat_raw for board, stat for screen. Keep cells with
settled n >= 100. For board NHL rows, a row counts as trained-served if
model_src == "trained_v1".
Grid: full c in arange(-0.30, 1.2001, 0.01); smoke: arange(-0.30, 1.2001,  0.05) and only
dates in the first 60% of each panel's sorted unique dates.
Per cell:
  - full-sample: fitted_c = argmin LL over grid; ll at fitted_c, at production_c
    (production_c(sport, stat, trained=False); for board NHL cells ALSO the trained table
    value production_c(sport, stat, trained=True) as a second reference column), at c=0.
  - joint (a,b,c) secondary fit on the full sample with scipy.optimize.minimize
    (method "Nelder-Mead", x0 = (0, 1, fitted_c), maxiter 2000): report a, b, c, ll.
    Skip in smoke mode (report NaN).
  - walk-forward: unique dates sorted; test each date d (in order) once the training set
    (dates < d) has >= 200 rows AND >= 5 prior dates (board) / >= 30 prior dates (screen);
    smoke: min train rows 100, prior dates >= 3 (board) / >= 10 (screen). Choose c on
    train by the same grid; record per test date: n_test, ll at wf-chosen c, at
    production c, at 0. Pool all test rows for the cell's WF summary.
Outputs:
  results/job1a_fitted_weights.csv: panel, sport, stat, n, n_dates, date_min, date_max,
    fitted_c, ll_full_fitted, ll_full_prod, ll_full_prod_trained (board NHL only, else
    blank), ll_full_zero, joint_a, joint_b, joint_c, joint_ll, wf_n, wf_dates,
    wf_ll_chosen, wf_ll_prod, wf_ll_zero, prod_c.
  results/job1a_wf_by_date.csv: panel, sport, stat, date, n_test, c_chosen, ll_chosen,
    ll_prod, ll_zero.
  results/job1a_summary.json: per panel: rows used, cells fitted, and the NHL board
    sub-read for (nhl, sog) and (nhl, saves): for populations "all" and "non-trained"
    (model_src != "trained_v1"): fitted_c, n, n_dates_used, mean_daily_gain, t_stat where
    per-date gain_d = mean LL(c=0) - mean LL(c=fitted_c) over that date's rows (dates with
    >= 10 rows only), t = mean(gain)/(std(gain, ddof=1)/sqrt(n_dates)); plus
    floor_test_pass = (fitted_c >= 0.15 and t_stat >= 2.5).
Print a short console summary per panel.

## job1b_shrink_fit.py

For each panel (screen, board) separately:
  rows: settled rows with non-NaN market prob (board: p_peer_med as p_mkt; drop NaN).
  c_ref per row: board -> production_c(sport, stat_raw); screen -> the cell's full-sample
    fitted c from fit_c_grid over the c grid below (fit per (sport, stat) cell with
    n >= 100; rows in smaller cells use production_c). Compute:
    gap_raw = p_model - p_mkt
    edge_blend = blend_p(p_model, p_mkt, c_ref) - p_mkt
    p_adj(knee, tau) = clip(p_mkt + edge_blend * concave_shrink_factor(gap_raw, knee, tau),
                            0.001, 0.999)
  Grid: knee in arange(0.00, 0.1601, 0.01), tau in arange(0.01, 0.1201, 0.01) (204 combos);
    smoke: knee step 0.02, tau in [0.02, 0.04, 0.06, 0.08, 0.12], and first 60% of dates.
  Walk-forward exactly as job1a's scheme (same min-train rules per panel): for each test
    date, for each (knee, tau): LL of p_adj on the test date using parameters CHOSEN on
    train? NO — simpler and pre-registered: score EVERY (knee, tau) on every test date
    (parameters are global, not refit per fold); the WF log-loss of a parameter pair is
    its pooled LL over all test rows (rows in dates that have a valid train window before
    them). Also compute the full-sample LL surface for reference. Production (0.08, 0.04)
    is in the grid.
  Calibration curve (full sample): decile bins of |gap_raw| (numpy quantile edges,
    duplicates dropped); per bin: n, mean_abs_gap, mean_claimed_edge (edge_blend),
    mean_realized_edge (mean(outcome) - mean(p_mkt)). LS fit: over bins with
    mean_claimed_edge > 0.01, minimize sum n * (realized - claimed * factor(mean_abs_gap,
    knee, tau))^2 over the same grid.
Outputs:
  results/job1b_shrink_fit.csv: panel, knee, tau, wf_ll, full_ll, is_production.
  results/job1b_calibration_curve.csv: panel, bin, n, mean_abs_gap, mean_claimed_edge,
    mean_realized_edge.
  results/job1b_summary.json: per panel: argmin (knee, tau) by wf_ll, its wf_ll,
    production wf_ll, delta, on_grid_boundary flag (knee or tau at a grid edge),
    ls_fit (knee, tau) from the curve.
Print console summary.

## job2_mask_threshold_fit.py

Population: board_panel rows with stage in {stage3_veto, stage3_damped_pass}, outcome
not NaN, sport in {nba, nhl}. (NFL excluded per pre-registration; print how many NFL
stage-3 settled rows were excluded.)
Correctness gate FIRST: run damper() at PROD_DAMPER over the population; compare passed
vs the banked census verdict (passed_expected = (reason_code == "DAMPER_PASSED")); also
compare veto reason where both veto. Print agreement rate; write it into the summary;
if < 0.995 print a loud warning (still finish).
Grid: veto_cap in [0.09, 0.10, 0.11, 0.12, 0.14, 0.16, 9.99], knee in
[0.05, 0.065, 0.08, 0.095, 0.11], slope in [0.25, 0.50, 0.75, 1.00], peer_gap in
[0.0, 0.0075, 0.015, 0.0225, 0.03], corrob_cap in [0.04, 0.05, 0.06, 0.08, 0.10]
(3,500 combos). Smoke: veto_cap [0.11, 0.12, 0.14], knee [0.065, 0.08, 0.095],
slope [0.50], peer_gap [0.0075, 0.015, 0.0225], corrob_cap [0.05, 0.06, 0.08] (81 combos)
and population restricted to days <= 2026-11-03.
Scoring per combo (vectorized): passed mask from damper(); over passed rows:
  n_passed, ll = log_loss(p_effective, outcome), roi = mean((best_over_dec - 1) where
  outcome==1 else -1). If n_passed == 0: ll/roi = NaN.
Selection: among combos with n_passed >= 500 (smoke: >= 100), argmin ll (in-sample, on
the fit window). Windows: fit window day <= "2026-11-03"; validation window
day >= "2026-11-04". Compute the surface on the FIT window; then score the selected
combo and the production combo on the VALIDATION window (damper + metrics on validation
rows only). In smoke mode, still do the same split on the restricted population.
Outputs:
  results/job2_surface.csv: veto_cap, knee, slope, peer_gap, corrob_cap, n_passed,
    ll_fit, roi_fit, is_production.
  results/job2_summary.json: gate_agreement, n_population, n_fit, n_validation,
    production {params, ll_fit, roi_fit, n_passed_fit, ll_val, roi_val, n_passed_val},
    selected {same fields}, delta_ll_val (production ll_val - selected ll_val).
Print console summary including the gate agreement and the out-of-sample comparison.

## Runners

requirements.txt:
  pandas>=2.0
  numpy>=1.24
  scipy>=1.10

run_all.sh: bash, set -e, cd to script dir; if .venv missing: python3 -m venv .venv and
  .venv/bin/pip install -r requirements.txt; then run the three job scripts with
  .venv/bin/python, forwarding "$@" (so ./run_all.sh --smoke works).
run_all.bat: same for Windows cmd: python -m venv .venv, .venv\Scripts\pip install -r
  requirements.txt, run the three scripts with .venv\Scripts\python.exe, forward %*.
run_all.ps1: same in PowerShell, forward $args.

Code style: type hints where cheap, docstrings citing the production source file for each
replicated formula (ev/daily_projections.py, mlb_core/risk/calibration.py,
ev/capability_mask.py). No prints of data rows. Exit non-zero on missing input files.
