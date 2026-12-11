# NFL Prop Rerun with nflverse Injuries — Results Memo

**Date:** 2026-11-28  
**Branch / Code:** `feat/modeling-build1` (rerunning the 9 tested NFL line props from sweep baseline `7782175`; results stored under `injury_rerun` in `docs/analysis/modeling_build1/sweep_results.json` with original verdicts preserved)  
**Scope:** 9 tested NFL line props (`interceptions`, `passing-attempts`, `passing-completions`, `passing-touchdowns`, `passing-yards`, `receiving-yards`, `receptions`, `rushing-attempts`, `rushing-yards`). Excluded per directive: `rushing-receiving-yards` (`NOT TESTED`, `0` pre-2025 train/val rows) and novelty TD markets (`first-touchdown-scored`, `last-touchdown-scored`, `touchdown-scored`).  
**Status:** Research/backtest only. **Nothing goes live.**

---

## 1. Plain-Language Summary & Straight Verdict

**Straight verdict: Injuries did not move anything.** All **9 of 9** tested NFL prop families remain **FAIL** under the `RUL-20261128` 7-layer gate table (`0` passes, `0` new Stage 2 candidates). Across all 72 individual gate checks (`9 families × 8 gates`), only **one** gate changed anywhere—and it was a **regression**: `nfl/props/receiving-yards` lost Layer 4 (`layer_4_primary_economic_clv`: `PASS -> FAIL`) as its 1pp fire count fell from `6` to `4` bets and its 95% EV-at-close CI dropped below `+0.50%` (`[-5.04%, +45.81%]`).

**Why nflverse injuries could not move 2025 walk-forward grading:**
1. **nflverse dropped injury timestamps in 2025–2026.** While `injuries_2021..2024.parquet` carry `date_modified` on 100% of rows (`5,587` / `5,682` / `5,599` / `6,215` rows), `injuries_2025.parquet` (`6,068` rows) and `injuries_2026.parquet` (`3,833` rows) omit the `date_modified` column completely (`0` valid timestamps). Under strict open-as-of discipline, every 2025 grade-eval row receives the **no-report state** (`0.0%` injury coverage at grading time).
2. **Pre-2025 training coverage is partial (`14.9%–45.5%`).** Even in 2021–2024, nflverse stores only the final weekly game-status snapshot (`date_modified` median `46.7` hours before kickoff, typically Friday afternoon). Props whose BettingPros `is_open` quote precedes that Friday report rightly fall back to the no-report state.
3. **Structural sample ceiling remains untouched.** NFL prop eval panels only have `136–2,643` rows across `41–64` game days—far below Layer 7's `n_eval >= 10,000`, `G_eval >= 100`, and `n_bets >= 50` minimums.

What *did* happen in training was clean and directional: on 2021–2024 data, `receptions` slightly improved inner-validation cross-entropy (`0.687072 -> 0.687064`) with sensible coefficients (`own_inj_q_or_worse = -0.00879`, `qb_prac_dnp_or_lp = +0.00858`, `team_missing_min_l10 = +0.00612`), and nudged 2025 receptions ROI from `-4.61%` to `+0.16%` (`+5.02% -> +5.31%` EV-at-close). Without timestamped 2025–2026 NFL injury reports, however, injury features are zero at inference time and cannot move any NFL prop family toward Stage 2 eligibility.

---

## 2. Timestamp Audit, As-Of Rule, and Coverage

### nflverse `injuries_*.parquet` Timestamp Audit (`2021–2026`)
| Season | Rows | `date_modified` Non-Null | `date_modified` UTC Span | Intra-Team Spread (q95) | Median Lead to Kickoff |
|---:|---:|---:|---|---:|---:|
| 2021 | 5,587 | 5,587 (100%) | `2021-09-08 18:04Z .. 2022-02-12 00:47Z` | 48.57 h | 46.9 h |
| 2022 | 5,682 | 5,682 (100%) | `2022-09-06 18:44Z .. 2023-02-10 21:33Z` | 48.30 h | 46.7 h |
| 2023 | 5,599 | 5,599 (100%) | `2023-09-06 19:49Z .. 2024-01-13 20:46Z` | 47.97 h | 46.7 h |
| 2024 | 6,215 | 6,215 (100%) | `2024-09-04 12:55Z .. 2025-02-07 20:32Z` | 48.03 h | 46.7 h |
| 2025 | 6,068 | **0 (0%, column absent)** | `None` | — | — |
| 2026 | 3,833 | **0 (0%, column absent)** | `None` | — | — |

*(Note: `rosters_weekly_2025.parquet` has no timestamps; `depth_charts_2025.parquet` carries depth-chart timestamps only, not injury/practice designations.)*

### As-Of Rule & Features
Because intra-team `date_modified` spans up to ~48 hours (players removed earlier in the week carry Wednesday/Thursday timestamps while final game-status designations carry Friday timestamps), a team-week report `(season, week, team)` is valid **only** if every row in that team-week carries a non-null `date_modified`, and its effective report timestamp is **`team_max(date_modified)`**:
- **Inclusion rule (per row):** `inj_covered = 1.0` iff `team_max(date_modified) <= open_upd_utc` (and `inj_asof_utc = team_max(date_modified)`).
- **No-report fallback:** Any row where `date_modified` is missing (all 2025–2026 rows) or `open_upd_utc < team_max(date_modified)` receives `inj_covered = 0.0`, `inj_asof_utc = NaT`, and `0.0` on all 8 numeric injury columns (`INJURY_ZERO_COLS`), asserted per row by `assert_open_asof_discipline`.
- **Features joined via GSIS crosswalk:**
  - Base (`NFL_INJURY_BASE_FEATURES`, all 9 families): `inj_covered`, `own_inj_listed`, `own_inj_q_or_worse`, `own_prac_dnp_or_lp`, `team_out_count`, `team_q_count`, `team_missing_min_l10` (trailing L10 `offense_snaps` of Out/Doubtful teammates strictly `pb_end_utc <= open_upd_utc`).
  - Starting QB companion (`NFL_INJURY_QB_FEATURES`, added for `receiving-yards`, `receptions`, `rushing-attempts`, `rushing-yards`): `qb_inj_q_or_worse`, `qb_prac_dnp_or_lp` (team's highest-attempts QB from most recent completed game `pb_end_utc <= open_upd_utc`).

### Per-Family Injury Coverage (`non_push` rows)
| Series | Train `<=2024` Rows | Train Covered | Own Listed / Q+ / Prac | QB Q+ / Prac | Inner Val `2024` Covered | Grade `2025` Eval Rows | Grade `2025` Covered |
|---|---:|---:|---:|---:|---:|---:|---:|
| `nfl/props/interceptions` | 2,144 | 320 (**14.93%**) | 81 / 20 / 24 | 0 / 0 | 27 / 562 (**4.80%**) | 498 | 0 (**0.0%**) |
| `nfl/props/passing-attempts` | 1,273 | 340 (**26.71%**) | 75 / 22 / 19 | 0 / 0 | 89 / 554 (**16.06%**) | 465 | 0 (**0.0%**) |
| `nfl/props/passing-completions` | 2,049 | 619 (**30.21%**) | 138 / 26 / 32 | 0 / 0 | 76 / 555 (**13.69%**) | 474 | 0 (**0.0%**) |
| `nfl/props/passing-touchdowns` | 2,227 | 365 (**16.39%**) | 92 / 29 / 30 | 0 / 0 | 25 / 562 (**4.45%**) | 505 | 0 (**0.0%**) |
| `nfl/props/passing-yards` | 1,887 | 295 (**15.63%**) | 75 / 26 / 25 | 0 / 0 | 26 / 456 (**5.70%**) | 136 | 0 (**0.0%**) |
| `nfl/props/receiving-yards` | 12,220 | 4,896 (**40.07%**) | 1,142 / 411 / 499 | 301 / 366 | 1,059 / 3,338 (**31.73%**) | 1,973 | 0 (**0.0%**) |
| `nfl/props/receptions` | 11,232 | 5,112 (**45.51%**) | 1,190 / 395 / 521 | 294 / 368 | 1,075 / 3,253 (**33.05%**) | 2,643 | 0 (**0.0%**) |
| `nfl/props/rushing-attempts` | 3,437 | 1,486 (**43.24%**) | 391 / 100 / 143 | 79 / 97 | 403 / 1,283 (**31.41%**) | 699 | 0 (**0.0%**) |
| `nfl/props/rushing-yards` | 5,482 | 2,030 (**37.03%**) | 513 / 162 / 200 | 137 / 166 | 479 / 1,588 (**30.16%**) | 979 | 0 (**0.0%**) |

---

## 3. Per-Family Before / After Gate Comparison (Walk-Forward 2025 Grade)

All runs use identical panels, open/close construction, walk-forward split (`fit <= 2025-03-01`, inner val `>= 2024-08-01`, grade `2025-08-01..2026-03-01`), calibration-only control (`p_calib`), and `RUL-20261128` 7-layer gates + Audit A1.

### Economic & Fire-Rate Comparison (1pp Edge Rule, 8pp Cap)
| Series | Verdict (Before -> After) | `n_eval` (`G`) | 1pp Bets (`G`, `/wk`) Before -> After | EV-at-Close (95% CI) Before -> After | ROI (1pp) Before -> After | Calib Control (1pp) Before -> After | Gates Changed |
|---|---|---:|---|---|---|---|---|
| `nfl/props/interceptions` | FAIL -> FAIL | 498 (64) | 0 (0, 0.00) -> 0 (0, 0.00) | — -> — | — -> — | 0 bets -> 0 bets | None |
| `nfl/props/passing-attempts` | FAIL -> FAIL | 465 (64) | 0 (0, 0.00) -> 0 (0, 0.00) | — -> — | — -> — | 1 bet -> 1 bet | None |
| `nfl/props/passing-completions` | FAIL -> FAIL | 474 (64) | 16 (12, 0.71) -> 16 (12, 0.71) | -0.82% [-3.27, +1.64] -> -0.82% [-3.27, +1.64] | -8.80% -> -8.80% | 8 bets (-2.30% EV, -46.50% ROI) -> unchanged | None |
| `nfl/props/passing-touchdowns` | FAIL -> FAIL | 505 (64) | 0 (0, 0.00) -> 0 (0, 0.00) | — -> — | — -> — | 0 bets -> 0 bets | None |
| `nfl/props/passing-yards` | FAIL -> FAIL | 136 (41) | 0 (0, 0.00) -> 0 (0, 0.00) | — -> — | — -> — | 0 bets -> 0 bets | None |
| `nfl/props/receiving-yards` | FAIL -> FAIL | 1,973 (64) | 6 (5, 0.27) -> **4** (4, 0.18) | +18.50% [+4.70, +32.30] -> **+20.39% [-5.04, +45.81]** | -8.33% -> **-27.50%** | 9 bets (+17.60% EV, -38.89% ROI) -> 8 bets (+17.85% EV, -31.25% ROI) | **L4: True -> False** |
| `nfl/props/receptions` | FAIL -> FAIL | 2,643 (64) | 21 (18, 0.93) -> **20** (17, 0.89) | +5.02% [-1.93, +11.97] -> **+5.31% [-3.50, +14.13]** | -4.61% -> **+0.16%** | 1 bet -> 1 bet | None |
| `nfl/props/rushing-attempts` | FAIL -> FAIL | 699 (64) | 5 (4, 0.22) -> 5 (4, 0.22) | +5.51% [-8.99, +20.02] -> +5.51% [-8.99, +20.02] | +41.60% -> +41.60% | 5 bets (+2.90% EV, +43.00% ROI) -> unchanged | None |
| `nfl/props/rushing-yards` | FAIL -> FAIL | 979 (64) | 0 (0, 0.00) -> 0 (0, 0.00) | — -> — | — -> — | 0 bets -> 0 bets | None |

### Close-Prediction & Gate Grid Detail (Layers 1–7 + Audit A1)
| Series | L1 `dLL_open` (`z_open`) Before -> After | L2 `dLL_calib` (`z_calib`) Before -> After | L3 `slope / ece` Before -> After | Passing Gates (After) |
|---|---|---|---|---|
| `nfl/props/interceptions` | +0.000020 (0.34) -> +0.000021 (0.35) | +0.000007 (0.30) -> +0.000008 (0.34) | 1.000 / 0.0026 -> 1.000 / 0.0026 | L3, A1 |
| `nfl/props/passing-attempts` | +0.000159 (6.23) -> +0.000076 (5.01) | +0.000011 (0.19) -> -0.000060 (-0.89) | 0.624 / 0.0046 -> 0.548 / 0.0067 | A1 |
| `nfl/props/passing-completions` | -0.000041 (-0.40) -> -0.000048 (-0.46) | -0.000096 (-2.58) -> -0.000103 (-2.62) | 1.155 / 0.0057 -> 1.128 / 0.0056 | L3, L5, A1 |
| `nfl/props/passing-touchdowns` | +0.000071 (1.35) -> +0.000070 (1.34) | -0.000025 (-0.89) -> -0.000025 (-0.91) | 0.996 / 0.0024 -> 0.997 / 0.0025 | L3, A1 |
| `nfl/props/passing-yards` | +0.000007 (0.10) -> -0.000000 (-0.00) | -0.000124 (-1.86) -> -0.000131 (-1.91) | 1.572 / 0.0092 -> 1.569 / 0.0094 | A1 |
| `nfl/props/receiving-yards` | +0.000122 (2.52) -> +0.000113 (2.60) | -0.000022 (-2.52) -> -0.000023 (-2.20) | 0.735 / 0.0027 -> 0.686 / 0.0023 | L5, A1 *(lost L4)* |
| `nfl/props/receptions` | +0.000378 (5.76) -> +0.000381 (5.79) | +0.000084 (2.72) -> +0.000087 (2.76) | 1.044 / 0.0053 -> 1.043 / 0.0053 | L1, L3, L5, A1 |
| `nfl/props/rushing-attempts` | +0.000460 (4.39) -> +0.000467 (4.42) | +0.000032 (0.97) -> +0.000038 (1.17) | 1.037 / 0.0021 -> 1.039 / 0.0023 | L1, L3, L5, L6, A1 |
| `nfl/props/rushing-yards` | +0.000020 (2.37) -> +0.000021 (2.34) | -0.000024 (-2.63) -> -0.000023 (-2.57) | 0.608 / 0.0056 -> 0.608 / 0.0056 | A1 |

---

## 4. Integrity Checks

- **Open-as-of assertions:** `0` violations across `asof_full_audit` and `fold2_meta.open_asof_audit` on all 9 families (`inj_leaked_gt_open = 0`, `uncov_has_ts = 0`, `uncov_nonzero = 0`, `pb_leaked_gt_open = 0`).
- **Future-garble test (`cutoff = 2025-11-15`):** Passed on all 9 families (`leak = False`, `n_changed_before = 0`, `power_ok = True`, `n_changed_after = 63..1,280`).
- **Baseline preservation:** All original baseline fields and `verdict` values in `docs/analysis/modeling_build1/sweep_results.json` were preserved untouched; rerun outputs live solely under `families[series]["injury_rerun"]`.
