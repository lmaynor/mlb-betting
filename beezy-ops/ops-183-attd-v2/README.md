# OPS-183 — NFL Anytime TD v2

Dedicated ("thick") fundamental model for NFL anytime-touchdown scorer probabilities and player TD-count distributions (`0 / 1 / 2+`), implementing `RUL-20261210-OPS-183-attd-v2-agy.md`.

## Doctrine Note (Odds Are Witness Only)

- **Market odds are never a model input and never a fitting target.** No Vegas spreads, game totals, team totals, or prop odds enter feature construction, team-TD expectations, shrinkage targets, or probability calibration anywhere in `attd_v2.py`.
- All expectations are built bottom-up from nflverse play-by-play, injuries, snap counts, player stats, and schedules.
- The BettingPros panel (`bp_nfl_props_touchdown-scored.parquet`) is used solely in `walkforward.py` as an out-of-sample grading witness (cross-book median implied probability across `book` quotes with main lines preferred, clipped, and **never** normalized against the panel's own implied base rate).

## Construction Summary

1. **Field-Position xTD Valuation (`attd_v2.py`)**
   - Separate 7-bucket `yardline_100` rates (`1-2`, `3-5`, `6-10`, `11-20`, `21-35`, `36-55`, `56-99`) estimated strictly causally for carries and targets, Beta-shrunk (`m = 50`) toward a 3-bucket coarse parent (`1-5`, `6-20`, `21-99`).
   - Memory-light ingestion (`process_pbp_season`) loads only required columns from one `pbp_<season>.parquet` at a time and aggregates immediately to compact team-game and player-bucket tables.

2. **QB Rushing Carve-Out & Team-TD Expectation**
   - Offensive scrimmage TDs (`rush_touchdown == 1 | pass_touchdown == 1`, `two_point_attempt == 0`) modeled as `matched pace * (r_off * r_def / r_0) * M_home * M_backup_qb`.
   - Trailing 34-game-week league baselines (`r_0`, `P_0`), team offense half-life `8` games (`k_off = 625` plays), defense `10` games (`k_def = 875` plays), pace `8` / `10` games (`k = 8` / `12` games), global home/away bounds (`[1.02, 1.07]` / `[0.93, 0.98]`), offseason retention `0.45`, and `0.50` offensive carryover discount on starting-QB changes.
   - Non-QB shares operate over `T_non_QB = T_team_off - lambda_QB_rush`; starting QB rushing is modeled separately and combined with rare receiving xTD additively before NB conversion.

3. **Per-Position Player Recency, Stabilization & Role Changes**
   - Active-game half-lives: `RB = 4.0`, `WR = 6.0`, `TE = 7.0`, `QB = 8.0` games (excluding `Out` injury weeks from the denominator), prior-season retention `0.40`, position-slot shrinkage (`k = 3.5` RB/WR, `4.5` TE, `6.0` QB).
   - Stabilized blend of raw `xTD_share` (`N_eff / (N_eff + 4)`) with `opportunity_share * shrunk_xTD_per_opportunity` (`m_opp = 35`).
   - Trade reset (`H = 2.5` for 4 games) and causal snap-surge trigger (`>= +20 pp` snap% jump -> `0.35` discount on prior weights).

4. **Teammate-Out Reallocation**
   - Pregame injury weights (`Out/IR/SUS = 1.00`, `Doubtful = 0.85`, `Questionable + DNP = 0.25`, else `0.00`) strictly from `injuries` parquet.
   - `4x4` non-negative Ridge (`alpha = 25`) redistribution matrix across `RB / WR / TE` (no QB rushing redistribution to RBs; backup-QB team multiplier shrunk toward `0.85`, bounded `[0.78, 0.92]`).
   - `70%` proportional-to-baseline / `30%` uniform-over-top-3 depth allocation, without renormalizing surviving shares to `1.0`, plus multi-week IR decay `(1 - W_without_j)`.

5. **Negative Binomial Count Distribution**
   - Causal `kappa in [0.95, 1.05]` mean conservation and per-position `theta_pos` (`RB`, `WR/TE`, `QB`) fit on `0/1/2+` log-likelihood, emitting `lam`, `p_anytime`, `p_0`, `p_1`, `p_2plus`.

## How to Run

Run unit tests (uses synthetic data, fast and low-memory):
```bash
~/workspace/.rw-venv/bin/python -m pytest beezy-ops/ops-183-attd-v2/test_attd_v2.py -v
```

Run walk-forward evaluation (Fold A: train `<=2023`, grade `2024`; Fold B: train `<=2024`, grade `2025`):
```bash
~/workspace/.rw-venv/bin/python beezy-ops/ops-183-attd-v2/walkforward.py \
  --cache /home/hatch/workspace/beezy/modeling-build1-cache \
  --out /tmp/attd_v2_walkforward
```

Outputs written to `--out`:
- `results.json` — fold metrics (`log_loss`, `brier`, `ece_10`, `bias`, `calibration_slope`, `n`, `0/1/2+` count metrics), position/teammate-out/season-phase/probability-band slices, `incumbent_ewm_approx` and `naive_actual_td_share` baselines, and matched BettingPros panel witness metrics (`panel_prob` and blend weight `w_star`).
- `preds_fold_A_2024.parquet` and `preds_fold_B_2025.parquet`.
