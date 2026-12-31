# ENGINE-01 / MOD-39 shared NBA totals design notes

Created Dec 31, 2026 (no prior shared notes file existed; the ENGINE-01
record lived in engine-build/BUILD-REPORT.md and the MOD-39 record in
nba-game-lines-ot-mixture/). Cross-lane notes for the NBA totals path:
ENGINE-01 T1 is the totals path of record; MOD-39 owns the grading
frame and the sealed vault.

## 2026-12-31 — Gaussian tie-mass OT warning (from the MOD-68 pilot grade)

Continuous Gaussian tie mass evaluated on T1's own margin_mean and
reg_margin_sigma systematically under-predicts NBA regular-season
overtime frequency: across the MOD-68 graded archive (n = 3,686),
mean predicted P(OT) was 0.0280 vs a realized OT rate of 0.0532, a
47.4% under-prediction (1.90x shortfall), landing where the Part 1
design review predicted in advance (~2.8-3.0% predicted vs ~5.5-6.0%
realized). Any future NBA totals, OT-mixture, or OT-sensitive
derivative construction must use a training-window empirically
calibrated P(OT | margin_mean, sigma) model, never raw
continuity-corrected Normal density at margin 0. Evidence:
mod-68-nba-pace-efficiency-totals/outputs/grade.json (mean_pred_p_ot,
realized_ot_rate); ruling argon-rulings/RUL-20261231-mod68-part2-disposition.md
Q3/Q5.

## 2026-12-31 — MOD-39 grading frame coverage and vault-masking note

The vault-excluded banked MOD-39 grading frame grades three active
seasons, 2022-23..2024-25 (n = 3,685 graded games), plus n = 1 in
2025-26. It is not four full seasons: no future lane should state a
four-season coverage or gate anything on the 1-game 2025-26 slice.

Also recorded, without weakening the seal: MOD-68 masked the 1,229
interleaved vault games out of both training and evaluation
(vault_mask_scope = train_and_eval; 0 vault games in the eval frame or
the variant's state history). That masking conservatively thins a
newly fit variant's state history relative to pre-banked T1, which was
fit on full history; future lanes comparing state models against
pre-banked incumbents on this frame should keep that conservative bias
in mind. MOD-39's vault remains permanently sealed and untouched.

## 2026-12-31 — T1 passive health read (no action)

From the saved MOD-68 rows (zero refit), T1 standalone per-season:
2022-23 MAE 14.7447, RMSE 18.9049, bias -0.7435 (n = 1,226);
2023-24 MAE 15.0755, RMSE 18.8128, bias +1.5023 (n = 1,229);
2024-25 MAE 15.0123, RMSE 18.7298, bias -1.7385 (n = 1,230).
Pooled T1 bias -0.3332 sits inside the ±0.50 pt band; no recentering
or patch is obligated. Full read:
mod-68-nba-pace-efficiency-totals/outputs/reg_only_decomposition.json
(t1_standalone_by_season).
