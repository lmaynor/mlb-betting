# RES-14 — PC fit package: blend weights, winner's-curse shrink, mask thresholds

**What this is, in plain words.** Three numbers (or number families) inside the
beezy pricing stack were never measured on our own data, or were measured once
and went stale. This package fits all three on the banked data, on a bigger
machine than the cloud VM, with the reads written down in advance (below) so
nobody can move the goalposts after seeing the results.

1. **Blend weights (Job 1a).** When our model and the market disagree, the
   served price is a blend: `logit(p) = logit(market) + c * (logit(model) -
   logit(market))`. The weight `c` per sport/stat decides how much we trust
   the model. The NBA values in production were fitted Nov 10 and already
   contradicted by Nov 16 refits; the NHL board values for shots on goal and
   saves are priors, never fitted on the serving board at all.
2. **Winner's-curse shrink (Job 1b).** Every official edge is shrunk by
   `exp(-max(0, |gap| - knee) / tau)` with knee = 0.08, tau = 0.04 — an Argon
   formula that was never fitted. This job fits knee and tau on graded rows.
3. **Capability-mask thresholds (Job 2).** The RES-12 mask's Stage-3 damper
   vetoes an Over when the model pops more than 0.120 above the book, damps
   pops above 0.080 at slope 0.50, and requires peer books to sit at least
   0.015 closer to the model with the model no more than 0.060 above the peer
   median. All four numbers are Argon estimates. This job grid-searches them
   against settled outcomes.

**What this package is not.** It changes nothing in production. It produces
fitted numbers and the evidence behind them; adopting any of them is a
separate decision (Luc's), made after the Dec reads that are already
scheduled. It also does not re-price history with the production engines —
that needs the repo. It fits on banked probability panels: rows where a model
probability, a market probability, a price, and a settled outcome were all
banked at the time. Which model produced each panel's probabilities is stated
per panel below and matters when reading the results.

## The data (see MANIFEST.md for sources and row counts)

- `data/screen_panel.csv` — the RES-09 lineage out-of-sample panel
  (Mar 31, 2025 – Nov 16, 2026): per row, the walk-forward screen model's
  probability (`p_model`), the median-book market probability (`p_mkt`), the
  median book's decimal Over price, and the settled outcome. NBA + NHL + a
  thin MLB slice. Here `p_model` is the RES-09 screen model, **not** the
  production engine.
- `data/board_panel.csv` — the production board population banked Oct 17 –
  Nov 17, 2026 (the RES-12 Run 2 census population, re-extracted with prices):
  per row, the production model's P(over) (`p_model`), the best Over price
  (`best_over_dec`, `q_book` its vig-included implied probability), the peer
  consensus (`p_peer_med`), peer book count, sharp-peer flag, the production
  mask's routing for the row, and the settled outcome from the box-score
  masters. NBA + NHL + NFL.

## How to run

Windows: `run_all.bat` (or `powershell -File run_all.ps1`). Linux/macOS:
`./run_all.sh`. First run creates a local venv and installs
`requirements.txt` (pandas, numpy, scipy). Each job also runs alone:

```
python scripts/job1_blend_refit.py
python scripts/job1b_shrink_fit.py
python scripts/job2_mask_threshold_fit.py
```

Add `--smoke` to any of them for a reduced grid on a small slice (minutes).
Outputs land in `results/` as CSV/JSON. The `smoke_results/` folder in this
package holds the coordinator's own smoke run on the build VM — your smoke
run should reproduce its headline numbers exactly (same data, same grids);
your full run is the one that counts.

## Pre-registered reads — written Nov 18, 2026, before any full run

### Job 1a — blend weights

- **Panels.** Fitted separately on the screen panel (multi-season, screen
  model) and the board panel (Oct–Nov 2026, production model). Board-panel
  market anchor `p_mkt` = `p_peer_med` (the sharp-weighted consensus where
  banked, else the unweighted median — the `peer_src` column says which).
- **Fit.** Per (sport, stat) cell with n >= 100 settled rows: grid
  c in [-0.30, 1.20] step 0.01 (smoke: step 0.05), minimizing log-loss of the
  blended probability against outcomes. A joint (a, b, c) fit
  (`logit(p) = a + b*logit(mkt) + c*(logit(model) - logit(mkt))`) via scipy is
  reported as a secondary diagnostic only; production uses the c-only form.
- **Walk-forward.** Expanding window by date: fit on all dates before each
  test date-block, score the block, pooled out-of-sample log-loss reported
  for (i) the walk-forward-chosen c, (ii) the production c, (iii) c = 0
  (pure market). Cells with too few dates report the full-sample fit only and
  are flagged.
- **Outputs.** `results/job1a_fitted_weights.csv` (per cell: n, date span,
  fitted c, full-sample log-loss at fitted / production / 0, walk-forward
  log-loss at the same three, production c), `results/job1a_wf_by_date.csv`,
  `results/job1a_summary.json`.
- **What would change our numbers.** A cell's production c is a change
  candidate if the fitted c differs from production by >= 0.05 AND the
  walk-forward log-loss at the fitted c beats production by >= 0.0005 with
  the per-date log-loss differences positive on a majority of test dates.
  Anything weaker is reported as "consistent with production" and changes
  nothing. Adoption is still a separate decision; this job only nominates.
- **Named sub-read (NHL board fit).** For NHL shots_on_goal and saves on the
  board panel: production carries priors (0.30 / 0.15) flagged
  BLEND_PRIOR_PENDING_BOARD_FIT. The standing rule drops the PRD-04 Tier-2
  floor from 48 to 42 once a board fit confirms c >= 0.15 at t >= 2.5
  (t = mean / SE of per-date log-loss gains of the fitted c over c = 0,
  dates as clusters). This job reports exactly that statistic. If the board
  panel's saves rows were served by the trained bundle rather than the board
  engine (see the `model_src` column), the read is reported for both the
  all-rows population and the non-trained subset, and the all-rows figure is
  the headline only if the two agree in sign.

### Job 1b — winner's-curse shrink (knee, tau)

- **Definitions (both panels).** `gap_raw = p_model - p_mkt`;
  `edge_blend = blend_p(c_ref) - p_mkt` where `c_ref` is the production c for
  the cell on the board panel, and the Job 1a fitted c on the screen panel
  (the screen model has no production c; using its own fitted c keeps the
  shrink read self-consistent, and the board panel is the production read).
  Shrunk probability: `p_adj = clip(p_mkt + edge_blend * exp(-max(0, |gap_raw|
  - knee) / tau))`.
- **Fit.** Grid knee in [0.00, 0.16] step 0.01, tau in [0.01, 0.12] step 0.01
  (smoke: coarser), minimizing walk-forward (expanding window by date)
  log-loss of `p_adj`. Production (0.08, 0.04) is in the grid and is scored
  identically. Secondary display: the binned calibration curve (deciles of
  |gap_raw|: claimed blended edge vs realized edge) and a least-squares fit
  of the same two parameters to that curve.
- **Outputs.** `results/job1b_shrink_fit.csv` (full grid, both panels),
  `results/job1b_calibration_curve.csv`, `results/job1b_summary.json`.
- **What would change our numbers.** The production (knee, tau) is a change
  candidate if the fitted pair's walk-forward log-loss beats production's by
  >= 0.0005 pooled on the board panel AND the fitted pair is not on the grid
  boundary. A boundary fit is reported as "the data wants more shrink than
  the grid allows" (or less), not as a number to adopt.
- **Smoke-test note (added Nov 18, 2026, after the coordinator's smoke run,
  before any full run).** On the raw panels the average claimed edge is
  negative in every calibration bin (the production model sits slightly below
  the peer median on average, and the peer median itself carries book
  margin), so the least-squares fit to the all-rows curve has no qualifying
  bins and returns nothing. The script therefore also writes a clearly
  labeled supplementary curve (`job1b_calibration_curve_claimed.csv`)
  restricted to rows where the blend actually claims a positive edge — the
  only rows production ever applies the shrink to — with its own
  least-squares fit (`ls_fit_claimed` in the summary). The pre-registered
  primary read (walk-forward log-loss) is unchanged, and the all-rows curve
  is still produced exactly as specified above.

### Job 2 — capability-mask Stage-3 thresholds

- **Population.** Board-panel rows the production mask actually sent into
  Stage 3 (census stage `stage3_veto` or `stage3_damped_pass`), settled rows
  only, NBA + NHL (NFL rows are in the extract; if their settlement rate in
  the build log is under 90% they are excluded from the fit population and
  that exclusion is reported, not hidden). Stage 1 and Stage 2 are held at
  production — this job fits the damper only, on exactly the rows the damper
  governed.
- **Replay.** A standalone, parameter-for-parameter replica of the
  production damper (`apply_winners_curse_damper`): veto if
  `pop_delta > veto_cap`; peer lock requires
  `(n_peer_books >= 2 or has_sharp_peer) and (p_peer_med - q_book >=
  peer_gap) and (p_model - p_peer_med <= corrob_cap)`; damping
  `p_eff = q_book + knee + slope * (pop_delta - knee)` for
  `knee < pop_delta <= veto_cap`.
- **Correctness gate (must pass before any fit number is believed).** At the
  production parameters (0.120, 0.080, 0.50, 0.015, 0.060) the replica's
  pass/veto per row must match the banked census verdict (DAMPER_PASSED vs
  the two veto codes) on >= 99.5% of the population. The script prints the
  agreement rate; below the bar, the fit is void and the mismatch is the
  finding.
- **Grid.** veto_cap in {0.09, 0.10, 0.11, 0.12, 0.14, 0.16, 9.99 (off)},
  damper knee in {0.05, 0.065, 0.08, 0.095, 0.11}, slope in
  {0.25, 0.50, 0.75, 1.00}, peer_gap in {0.000, 0.0075, 0.015, 0.0225, 0.030},
  corrob_cap in {0.04, 0.05, 0.06, 0.08, 0.10} — 3,500 combinations, production
  included. Smoke uses a reduced grid (production +/- one step per axis).
- **Scoring.** For each combination: rows passed, mean log-loss of
  `p_effective` vs outcome over passed rows, and flat-stake ROI of betting
  the Over at `best_over_dec` on passed rows. Primary selection: lowest
  passed-row log-loss subject to passed n >= 500. ROI is reported, never the
  selection metric (best-price ROI is a best-quote artifact on this panel).
- **Validation.** Time split at Nov 3, 2026: the grid is selected on
  Oct 17 – Nov 3 rows and both the selected combination and the production
  combination are then scored untouched on Nov 4 – 17 rows. The headline is
  the out-of-sample comparison, not the in-sample argmax.
- **Outputs.** `results/job2_surface.csv` (the full grid — the surface, not
  just the winner), `results/job2_summary.json` (gate agreement, production
  row, in-sample argmax, out-of-sample comparison).
- **What would change our numbers.** A threshold is a change candidate only
  if its combination beats production out-of-sample on log-loss by >= 0.002
  at comparable passed volume (within 25%). An in-sample-only win is
  reported as overfitting evidence and changes nothing.

## Standing caveats (apply to every read above)

- One row is one player-prop at one snapshot, not an independent bet:
  rows cluster by game and date. That is why the reads lean on per-date
  differences and time splits instead of pooled significance alone.
- The board panel is four weeks of one season. A fitted number that
  contradicts a multi-season measurement elsewhere in the program (e.g. the
  NHL trained fits) does not override it; both are reported and the conflict
  is the finding.
- Best prices (`best_over_dec`) are the best quote across books at the
  snapshot; ROI on them is an upper bound, which is why ROI never selects.
