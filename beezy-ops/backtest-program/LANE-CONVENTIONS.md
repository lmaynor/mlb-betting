# Backtest lane conventions (all lanes read this first)

Program: fleet backtest per ~/workspace/beezy/BACKTEST-PROGRAM-2026-12-02.md.
Machinery: ~/workspace/beezy/backtest-frame/frame.py (paired_ll, blend_uplift,
roi_block, clv_block, kill_ledger_row, validate_frame, power_devig). Use it;
do not reinvent metrics. Python: ~/.build1-venv/bin/python.

FRAME per family (frame.py ROW SCHEMA): date, cluster (game id), season
(start year: Oct-Jun season -> start year), family, entity, strike, y
(1 = over/home side won, pushes excluded), p_model (AS SHIPPED calibrated
output only), p_model_raw where the build saved it, p_cons (POWER-devigged
consensus), best_over_dec / best_under_dec / med_over_dec / med_under_dec
where banked prices exist, fit_max_season (from the build's stated fit
window; validate_frame asserts fit_max_season < season on every row).

GRADES per family:
1. paired_ll (B=2000): LL cons, LL model, gain, paired SE, CI; ECE both;
   slope + bias of p_model via frame.calib_slope_bias.
2. blend_uplift (weights 0.15..0.40): best w, gain, CI, lb_above_zero.
3. ROI where best/med odds exist, ONE uniform fire rule: for each row,
   edge_best = max(p_model - 1/best_over_dec, (1-p_model) - 1/best_under_dec);
   fire if edge_best >= 0.025; side = argmax. roi_block settles those fires
   at best odds (roi_best) and at median-book odds for the fired side
   (roi_med). Report n_fires. Where the build published its own executable
   grade under a different rule, reconcile in text.
4. CLV only where kalshi entry/close columns exist (historical frames: none;
   state forward-only where relevant).
5. Kill-ledger row per family via frame.kill_ledger_row where a consensus
   exists. Where no consensus exists (turnovers, tip-off), build the row
   against the build's stated baseline (flat prior / base share) and mark
   baseline identity in the section text; where no paired test is possible
   at all (first-basket: no outcome bank), emit the row with null metrics
   and verdict UNVERIFIED.

RECONCILIATION: read the family's BUILD-REPORT.md first. Where your frame
number differs from the build's published number, report BOTH and the cause
(population, price basis, shipped-column choice, K>=3 restriction). The
spec frame governs; never silently replace.

VERDICT per family (pick one, justify in one line):
- HOLDS-ON-PRICE: Tier-2 accuracy bars pass (ECE < 0.030, or < 0.022 for
  game lines; slope in [0.85, 1.15]; |bias| < 1.25pp) AND executable ROI at
  best price has CI lower bound >= 0 (or ROI not computable but the build's
  own executable grade cleared its pre-registered bar; say which).
- BLEND-ONLY: blend uplift LB > 0 but ROI unproven (CI crosses 0, or ROI
  not computable on the common frame).
- DEAD-ON-PRICE: ROI CI upper bound < 0, or paired gain CI excludes 0
  against the model, or Tier-2 bars fail decisively, or the build's kill
  is confirmed on the price frame.
- UNGRADEABLE-ON-PRICE: no banked prices or no outcome bank; accuracy
  grade reported, price verdict stated as ungradeable, never skipped.

OUTPUTS per lane, in ~/workspace/beezy/backtest-program/lanes/:
- <lane>_results.json: per family {n, seasons, ll_cons, ll_model, gain,
  paired_SE, ci, ece_model, ece_cons, slope, bias_pp, blend{best_w, gain,
  ci_lo, lb_above_zero}, roi{n_fires, roi_best, ci, roi_med, ci} or null,
  build_published{...}, reconciliation note, verdict}
- <lane>_section.md: prose section for the consolidated report, one
  subsection per family, verdict first, numbers after, zero em dashes.
- <lane>_kill_rows.json: list of kill-ledger row dicts.

MEMORY: this box has ~1.8 GB available. One family at a time, chunk big
frames, del + gc between families. Never kill another lane's process.
