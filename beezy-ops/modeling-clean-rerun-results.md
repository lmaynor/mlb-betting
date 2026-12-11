# Modeling Build 1 — Clean Rerun Results Memo (Iteration 1 post-RUL-20261128)

**Date:** 2026-11-28  
**Status:** ADVISORY — coder-generated results on the clean open-as-of Fold 2 rerun until independently reproduced from the frozen SHAs below.  
**Notice on Phase 1 Supersession:** **The Phase 1 NBA Points and NBA Rebounds numbers (`e3c1aad` / `modeling-build1-results.md`) were intraday timestamp-leakage artifacts** (`97.8%` of covered Fold 2 eval rows and `33/34` Points / `83/92` Rebounds fired bets carried post-open `tip - 30m` injury reports, plus `4.6%` eval / `2` fired bets per family carried prior boxscores ending after `is_open`). **Those Phase 1 NBA numbers are superseded in full by this clean run.** NHL SOG and NHL Assists remain dead and excluded per `RUL-20261128`.

**Frozen SHAs & Checkpoints:**
- **Repo / Branch:** `~/workspace/mlb-betting-modeling` (`feat/modeling-build1`)
- **Pre-Clean Audit Baseline SHA:** `ff3c523bd226605c49ec7650a655a547a577c1c4`
- **Clean Rerun Commit SHA:** `8034691` (`fix(build1): enforce open-time as-of discipline and run clean NBA Fold 2`)
- **Final `HEAD` Commit SHA (incl. Phase 2 Rebounds Head + Tests):** `d330ebefc7a18f0c7cc18e8dea4969490e663747`
- **Frozen Manifest SHA256:** `6b620a506d6667f1489775dbbf31ffae00e38f54e5dabc570de0ea8e3a7b71ca` (`~/workspace/beezy/bettingpros-library-v1/manifest.json`)
- **Clean Rerun Results SHA256:** `ec1529558fe0654464c033a7db91fdd1c3c30babd0d17de1ed513e8b652bc171` (`docs/analysis/modeling_build1/clean_rerun_results.json`)
- **Clean Dataset Manifest SHA256:** `73e2b5b3ef0577f80248bcbaa85a8b7c4c8c7059d7a295aef95f91d36215a428` (`docs/analysis/modeling_build1/dataset_manifest_clean.json`)
- **Phase 2 Head Results SHA256:** `ce90b2779669a96c3d36e1d5f61e02c9601414e700b2047d6a833b` (`docs/analysis/modeling_build1/phase2_rebounds_results.json`)
- **Exported Clean Fold 2 Parquets:** `docs/analysis/modeling_build1/fold2_preds_clean_nba_props_{points,rebounds}.parquet`

---

## 1. Plain-Language Verdict per Family

1. **NBA Rebounds (`nba/props/rebounds`) — PASSES ALL 7 CLEAN GATES + A1 (Phase 1 Close Predictor Advances; Phase 2 Head 2 Built & Tested, Ungated P1 Outperforms H2 Gate).**
   - Once restricted strictly to pre-open injury reports (`ts_utc <= open_upd_utc`, `82.23%` eval coverage; otherwise `inj_covered=0` and zero counts) and pre-open finished boxscores (`tip + 3h <= open_upd_utc`, `0` violations across `95,805` full and `17,926` Fold 2 eval rows), **NBA Rebounds retains real out-of-sample close-prediction and economic CLV signal**.
   - **Close accuracy & features:** `ΔLL_open = +0.000671` nats (`z = 16.88`, `16.80%` Oracle KL-capture), `ΔLL_calib = +0.000094` nats (`z = 7.87` — clearing the `+0.00005` bar cleanly without any injury leakage), close-target slope `0.9865` (`ECE_close = 0.002344`).
   - **Bet-rule CLV & attribution (`1pp`, `n = 77` bets across `G = 55` days, `2.28/wk`):** Mean **EV-at-close = `+5.80%`** (`95% CI [+1.67%, +9.93%]`, `z = 2.82`), **Prob CLV = `+1.73pp`** (`[+0.28pp, +3.18pp]`, `z = 2.39`), **Med-Close Price CLV = `+7.76%`** (`n = 53`), and **Outcome ROI = `+33.05%`** (`[+3.21%, +62.89%]`, `53.25%` win rate). Compared against the calibration-only control (`n = 11` bets, EV `+29.83%`), GLM adds **`67` GLM-only bets** (`G = 49`) at **`+2.144%` marginal EV-at-close** (`>= +2.0%`), clearing Gate 5. Outcome excess ECE is `+0.00287 <= +0.005` (Gate 6 pass).
   - **Phase 2 Open-Bet Outcome-Residual Head (`H2`, built per RUL-20261128 Section 4 because Rebounds cleared Gates 1–5 & 7):** Training H2 on `35,836` chronological OOS candidate side-rows (`2022–2024`) and grading on Fold 2 **did not improve** over the ungated Phase 1 rule. H2 degraded candidate-slice outcome log-loss (`-0.000215` nats, `z = -0.71`), penalized `side_is_over` (`-0.04887`), and **vetoed `56/60` Over bets** (`+8.38%` EV-at-close `[+3.60%, +13.16%]`, `+48.54%` ROI) while passing `21` mostly-Under bets (`-1.09%` EV-at-close `[-7.56%, +5.38%]`, `-8.24%` ROI). **Recommendation:** Do **not** ship the H2 gate filter as tested; keep the clean ungated Phase 1 `1pp` Rebounds rule (with `<= 8pp` ceiling and live unparsed-injury veto) as the candidate for Stage 2 shadow, and investigate why 2022–2024 outcome Over-bias penalty misfired on 2025–26.

2. **NBA Points (`nba/props/points`) — FAILS GATES 2, 5, 6, 7 & A4 BENCHMARK (Remains Killed / Diagnostic Quarantine; No Phase 2 Head Built).**
   - With strict open-as-of discipline (`82.14%` injury coverage at open, `0` violations across `93,577` full and `18,407` Fold 2 eval rows), NBA Points's already-weak feature gain over calibration-only shrinks in half from `+0.000029` to **`+0.000016` nats** (`z = 6.66`, **fails Gate 2** `< +0.00005`).
   - At `1pp`, GLM fires `n = 36` bets (`G = 34`, `1.07/wk`, **fails Gate 7** `n < 50`, `G < 35`) with `+5.16%` EV-at-close (`[+2.37%, +7.94%]`) and `-3.39%` ROI (`[-38.49%, +31.72%]`), while `p_calib` fires `n = 33` bets with **`+6.03%` EV-at-close** — meaning GLM trails calibration-only (`ΔEV = -0.875pp`) and its `7` GLM-only bets earn only **`+0.556%` marginal EV** (`< +2.0%`, **fails Gate 5**).
   - It also **fails Gate 6 / A4**: fired-slice win rate trails close probability (`y_bar - p_close_bar = -3.628pp < -3.0pp`) and `outcome_slope(p_glm) = 3.503 [2.641, 4.365]` sits `2.52 SE` above `outcome_slope(p_close) = 2.401 [2.054, 2.747]`.
   - **No Phase 2 head was built for NBA Points.**

3. **NHL SOG & NHL Assists (`nhl/props/shots`, `nhl/props/assists`) — EXCLUDED / DEAD (Untouched per RUL-20261128).**

---

## 2. Open-Time As-Of Discipline & Timestamp Gap Audit (0 Violations)

Changes from Phase 1 (the **only** change from Phase 1):
- `modeling/build1/datasets.py` (`_nba_official_injury_features`, `_select_open_injury_versions`): replaced `OA.select_listing(..., lead_min=30.0)` with exact open-time version selection (`report_ts_utc <= open_upd_utc`, matching game date and matchup; if no report exists `<= open_upd_utc` or team status is `NOT_SUBMITTED`, the row takes the explicit no-report state `inj_covered = 0.0` and zero counts `own_inj_listed = own_inj_q_or_worse = team_out_count = team_q_count = team_missing_min_l10 = 0.0`).
- `modeling/build1/datasets.py` (`build_nba_pit_features`, `_nba_official_injury_features`): joined prior player boxscores, `games_in_7d`, and `team_missing_min_l10` strictly on `prior_boxscore_end_utc = prior_boxscore_tip_utc + 3h <= open_upd_utc` (eliminating the `4.6%` eval / `2` fired-bet boxscore window leaks).
- Hard pipeline assertion (`assert_open_asof_discipline`) enforced at dataset assembly and inside `fit_predict_walkforward_fold` on both training and eval splits.

| As-Of Metric (Fold 2 Eval Panel) | NBA Points (`n=18,407`, `G=212`) | NBA Rebounds (`n=17,926`, `G=212`) |
|---|---:|---:|
| Open timestamp missing (`open_upd_utc` NaT) | **0** | **0** |
| Pre-open injury covered (`inj_covered == 1`) | **15,120 (82.14%)** | **14,741 (82.23%)** |
| No-report state at open (`inj_covered == 0`, counts `= 0`) | 3,287 (17.86%) | 3,185 (17.77%) |
| Injury report leaked (`inj_asof_utc > open_upd_utc`) | **0 (0.00%)** | **0 (0.00%)** |
| Prior boxscore leaked (`pb_end > open_upd_utc`) | **0 (0.00%)** | **0 (0.00%)** |
| Teammate missing-min boxscore leaked (`inj_min_asof_utc > open_upd_utc`) | **0 (0.00%)** | **0 (0.00%)** |
| Max feature as-of leaked (`max_feature_asof > open_upd_utc`) | **0 (0.00%)** | **0 (0.00%)** |
| **Injury report age at open** `(open_upd - inj_asof)` h: `p05 / p25 / p50 / p75 / p95 / mean` | `0.08 / 0.37 / 0.72 / 1.40 / 8.70 / 1.52h` | `0.08 / 0.39 / 0.76 / 1.61 / 9.29 / 1.78h` |
| **Fired `1pp` bets** leaked (`inj` / `pb_end`) | **0 / 36** (`0` inj, `0` pb) | **0 / 77** (`0` inj, `0` pb) |
| **Future-garble test** (`cutoff = 2026-01-15`) | `leak = False` (`0` / `8,477`), `power_ok = True` (`9,800`) | `leak = False` (`0` / `8,556`), `power_ok = True` (`9,247`) |

*(Full assembled datasets `2021–2026`: Points `n=93,577`, `80.66%` covered, `0` violations; Rebounds `n=95,805`, `79.62%` covered, `0` violations.)*

---

## 3. Clean Fold 2 Close-Prediction, Calibration, Bet-Rule & Control Metrics

### 3a. Global Close-Prediction & Calibration Summary (`2025-26` OOS Eval)

| Family (`n`, `G`) | Model | `ΔLL_open` (nats, `z`) | Oracle KL Cap | `ΔLL_calib` (nats, `z`) | Close Slope / `ECE_close` | Outcome Slope (`95% CI`) | `ECE_out` |
|---|---|---:|---:|---:|---:|---|---:|
| **NBA Points** (`18,407`, `212`) | `p_open_ctrl` | — | — | -0.000368 (-20.86) | 0.4145 / 0.01077 | 1.082 [0.773, 1.391] | 0.00622 |
| *(Oracle KL = 0.001326)* | `p_calib` | +0.000368 (+20.86) | — | — | 1.1869 / 0.00156 | 3.098 [2.213, 3.984] | 0.00969 |
| | **`p_glm` (ship)** | **+0.000384 (+20.67)** | **28.93%** | **+0.000016 (+6.66)** | **1.1726 / 0.00135** | **3.503 [2.641, 4.365]** | **0.01515** |
| | `p_lgb` | +0.000362 (+18.78) | — | -0.000006 (-1.79) | 1.1609 / 0.00184 | 3.277 [—] | 0.01494 |
| **NBA Rebounds** (`17,926`, `212`) | `p_open_ctrl` | — | — | -0.000576 (-16.92) | 0.7041 / 0.01297 | 0.647 [0.524, 0.770] | 0.02153 |
| *(Oracle KL = 0.003992)* | `p_calib` | +0.000576 (+16.92) | — | — | 0.9924 / 0.00203 | 0.911 [0.738, 1.085] | 0.01644 |
| | **`p_glm` (ship)** | **+0.000671 (+16.88)** | **16.80%** | **+0.000094 (+7.87)** | **0.9865 / 0.00234** | **0.937 [0.770, 1.103]** | **0.01669** |
| | `p_lgb` | +0.000658 (+17.76) | — | +0.000082 (+8.39) | 0.9982 / 0.00147 | 0.938 [—] | 0.01592 |

*(Ship rule check: `p_lgb` minus `p_glm` paired LL is `-0.000022` on Points and `-0.000012` on Rebounds — GLM ships in both.)*

### 3b. A4 Outcome-Slope Benchmark & A5 ECE Excess Context

- **NBA Points (A4):** `outcome_slope(p_glm) = 3.5032` (`SE = 0.4372`, CI `[2.6413, 4.3651]`, `SD(logit(p)) = 0.0337`); `outcome_slope(p_close) = 2.4007` (`SE = 0.1759`, CI `[2.0540, 2.7474]`). `p_glm` CI excludes `1.0` and sits `2.52 SE` above `p_close` (`> 2.0 SE`), so `slope_clear = False` (no hard kill since `p_close` slope is `2.401`). Fired slice `y_bar - p_close_bar = -3.628pp < -3.0pp` (**FAIL**).
- **NBA Rebounds (A4 & A5):** `outcome_slope(p_glm) = 0.9369` (`SE = 0.0845`, CI `[0.7703, 1.1034]`), clearing both `1.0 ∈ CI` and within `1.76 SE` of `outcome_slope(p_close) = 1.0859 [0.9575, 1.2143]`. On A5: `ECE_out(p_close) = 0.013821` (`mean(Y) - mean(p_close) = -1.377pp`, `z = -3.76`), `ECE_out(p_glm) = 0.016693`, **excess ECE = `+0.002872 <= +0.005`** (**PASS**). Fired slice `y_bar - p_close_bar = +9.622pp` (**PASS**).

### 3c. Bet-Rule CLV/ROI (`1pp` and `2pp`) & Gate 5 Attribution

| Family & Rule | Model | `n` (`G`) | Fire/Wk | Win Rate | Prob CLV (pp, 95% CI) | EV-at-Close (%, 95% CI) | Med-Close CLV% | Outcome ROI (%, 95% CI) | Gate 5 Attribution |
|---|---|---:|---:|---:|---|---|---:|---|---|
| **Points 1pp** | **`p_glm`** | 36 (34) | 1.07 | 44.4% | +2.26 [+1.05, +3.48] | **+5.16%** [+2.37, +7.94] | +16.34% (n=17) | -3.39% [-38.49, +31.72] | `ΔEV = -0.87pp`; `both n=29` (+6.27%); `glm_only n=7` (**+0.56% < +2.0%**) → **FAIL** |
| | `p_calib` | 33 (32) | 0.98 | 42.4% | +2.66 [+1.41, +3.92] | +6.03% [+3.15, +8.92] | +10.46% (n=13) | -7.55% [-45.24, +30.15] | (`calib_only n=4`, EV +4.32%) |
| **Points 2pp** | `p_glm` | 8 (8) | 0.24 | 25.0% | +5.37 [+2.74, +8.01] | +12.76% [+6.05, +19.46] | +12.66% (n=2) | -43.63% [-130.90, +43.65] | — |
| | `p_calib` | 7 (7) | 0.21 | 28.6% | +5.85 [+3.01, +8.69] | +13.95% [+6.68, +21.21] | — (n=1) | -35.57% [-137.34, +66.20] | — |
| **Rebounds 1pp** | **`p_glm`** | **77 (55)** | **2.28** | **53.2%** | **+1.73 [+0.28, +3.18]** | **+5.80% [+1.67, +9.93]** | **+7.76% (n=53)** | **+33.05% [+3.21, +62.89]** | `ΔEV = -24.03pp`; `both n=10` (+30.29%); `glm_only n=67` (**+2.14% >= +2.0%**) → **PASS** |
| | `p_calib` | 11 (10) | 0.33 | 63.6% | +8.52 [+5.60, +11.44] | +29.83% [+19.51, +40.15] | +20.00% (n=2) | +108.64% [+3.40, +213.87] | (`calib_only n=1`, EV -9.8%, ROI -100%) |
| **Rebounds 2pp** | `p_glm` | 18 (16) | 0.53 | 66.7% | +1.83 [-2.28, +5.95] | +7.85% [-2.95, +18.64] | +9.89% (n=10) | +70.94% [+1.82, +140.06] | — |
| | `p_calib` | 6 (5) | 0.18 | 50.0% | +8.87 [+7.24, +10.50] | +35.94% [+26.25, +45.63] | — | +102.50% [-112.84, +317.84] | — |

*(A3 clean Rebounds 1pp composition: `60` Over `[EV +7.93%, ROI +41.67%]` vs `17` Under `[EV -1.71%, ROI +2.65%]`; `62` bets at `> +115` `[mean_taken_prob = 0.3977, EV +7.96%, ROI +46.00%]`; FanDuel `n=48` `[EV +3.95%, ROI +29.83%]`, DraftKings `n=9` `[+3.32%, +22.00%]`, Caesars `n=7` `[+20.14%, +37.86%]`, BetMGM `n=9` `[-3.67%, -1.67%]`, Fanatics `n=2`, theScore `n=2`.)*

---

## 4. Full 7-Layer Recalibrated Gate Grid (`RUL-20261128`, Walk-Forward Column)

| Gate Layer | Walk-Forward Bar (`RUL-20261128`) | NBA Points (Clean Rerun) | NBA Rebounds (Clean Rerun) |
|---|---|---|---|
| **1. Global Close Accuracy** | `ΔLL_open >= +0.00020`, `KL-cap >= 10%`, `z >= 3.0` | `+0.000384`, `28.93%`, `z=20.67` (**PASS**) | `+0.000671`, `16.80%`, `z=16.88` (**PASS**) |
| **2. Feature Value-Add** | `ΔLL_calib >= +0.00005` AND `z >= 3.0` | `+0.000016`, `z=6.66` (**FAIL**) | `+0.000094`, `z=7.87` (**PASS**) |
| **3. Close-Target Calibration** | `Slope ∈ [0.85, 1.20]`, `ECE_close <= 0.008` | `1.1726` / `0.00135` (**PASS**) | `0.9865` / `0.00234` (**PASS**) |
| **4. Primary Economic CLV** | `EV >= +2.00% (lo > +0.50%)`, `Prob >= +1.00pp (lo > 0)` | `+5.16% [+2.37]`, `+2.26pp [+1.05]` (**PASS**) | `+5.80% [+1.67]`, `+1.73pp [+0.28]` (**PASS**) |
| **5. Control Attribution** | `ΔEV >= +0.50pp` OR added vol `>= +2.0%` | `ΔEV = -0.87pp`, `glm_only = +0.56%` (**FAIL**) | `glm_only n=67` at `+2.14%` (**PASS**) |
| **6. Outcome Consistency** | `y_bar - p_close_bar >= -3.0pp`, `excess_ECE <= +0.005` | `-3.63pp` / `-0.00619` (**FAIL**; +A4 fail) | `+9.62pp` / `+0.00287` (**PASS**) |
| **7. Sample & Fire Rate** | `n >= 50`, `G >= 35`, `N >= 10k`, `G_panel >= 100`, `>= 1.0/wk` | `n=36, G=34, 1.07/wk` (**FAIL**) | `n=77, G=55, 2.28/wk` (**PASS**) |
| **A1. Open As-Of Discipline** | `0` leaked eval/fired rows (`inj` & `pb_end <= open_upd_utc`) | `0 / 18,407` eval, `0 / 36` fired (**PASS**) | `0 / 17,926` eval, `0 / 77` fired (**PASS**) |
| **Phase 2 Eligibility** | Passes Gates 1–5, 7 + A1 (and 6) | **NO (FAIL)** | **YES (ALL PASS)** |

---

## 5. Phase 2 Open-Bet Outcome-Residual Head (`nba/props/rebounds` ONLY)

Built per `RUL-20261128` Section 4 (`modeling/build1/phase2_head.py`):
- **Offset & Target:** Fixed offset `z0 = logit(p_hat_close_side)` predicting binary outcome `Y_side ∈ {0, 1}`.
- **Chronological OOS Training Data:** Generated strictly chronological expanding-window OOS `p_hat_close` predictions across seasons `2022–23`, `2023–24`, `2024–25` (`<= 2025-07-31`), yielding `n = 35,836` broad candidate side-rows (`(p_hat_close - q_open_devig >= 0.005) OR (p_hat_close - q_open_raw >= -0.010)`). Inner validation tuned on `2024-08-01..2025-07-31` (`n = 14,056`, fit `<= 2024-07-31` `n = 21,780`); best hyperparameters `half_life = 365.0`, `lam_main = 3000.0`, `lam_book_side = 10000.0`.
- **Single-Book Trap Features:** `side_is_over`, `raw_open_hold`, `open_price_skew` (`|q_open_raw - 0.5|`), `pred_close_minus_open` + piecewise hinge knots at `+1.5pp` and `+3.0pp`, `teammate_questionable_flag`, `hours_to_tip_at_open`, `line_minus_player_l10_median` (open-as-of `pb_end <= open_upd_utc`), and `10` shrunk `open_parent_book_id × side` cells.
- **Top Learned Residual Coefficients:** `side_is_over = -0.04887`, `pred_close_minus_open = -0.02105`, `intercept = -0.01669`, `bk_33_x_over = -0.01576`, `bk_19_x_under = +0.01414`, `bk_10_x_under = +0.00831`, `open_price_skew = -0.00656`.

### 5a. Fold 2 Candidate-Slice Outcome Grade (`n = 14,691` side-rows, `G = 212`)

- **Outcome Log-Loss Gain (`p_outcome_H2` vs `p_hat_close` offset):** **`-0.000215` nats** (`SE = 0.000304`, `z = -0.71`, 95% CI `[-0.000814, +0.000384]`).
- **Candidate-Slice Outcome Calibration:** `p_hat_close` slope `0.7339` (`ECE = 0.00225`) vs `p_outcome_H2` slope `0.5831` (`ECE = 0.00705`).

### 5b. H2-Gated Execution Rule vs. Ungated Phase 1 `1pp` Rule (Fold 2 Rebounds)

*(Note: `0` of the `77` fired bets exceeded the `+0.080` edge ceiling.)*

| Execution Slice | `n` (`G`) | Fire/Wk | Side Mix (O / U) | Win Rate | Prob CLV (pp, 95% CI) | EV-at-Close (%, 95% CI) | Med-Close CLV% | Outcome ROI (%, 95% CI) |
|---|---:|---:|---|---:|---|---|---|---|
| **Ungated Phase 1 (`p_close - q_raw >= +0.010`)** | **77 (55)** | **2.28** | 60 O / 17 U | **53.2%** | **+1.73 [+0.28, +3.18]** | **+5.80% [+1.67, +9.93]** | **+7.76% (n=53)** | **+33.05% [+3.21, +62.89]** |
| **H2-Gated (`+ H2_pred - q_raw >= +0.005`)** | 21 (18) | 0.62 | 4 O / 17 U | 42.9% | -0.93 [-3.67, +1.80] | **-1.09% [-7.56, +5.38]** | -2.10% (n=15) | **-8.24% [-68.36, +51.88]** |
| **H2-Vetoed (`fired P1 & failed H2`)** | 56 (42) | 1.66 | 56 O / 0 U | 57.1% | +2.72 [+1.13, +4.32] | **+8.38% [+3.60, +13.16]** | +11.66% (n=38) | **+48.54% [+13.04, +84.04]** |

**Head 2 Finding:** Because 2022–2024 training outcomes carried an `Over` penalty (`side_is_over = -0.04887`, `pred_close_minus_open = -0.02105`), Head 2 systematically vetoed `56/60` Over bets (including `40` FanDuel Over bets) — discarding the exact `+8.38%` EV-at-close / `+48.54%` ROI slice and retaining `21` bets (`17` Under / `4` Over) with negative realized CLV (`-1.09%`) and negative ROI (`-8.24%`). Head 2 as specified therefore **hurts** execution on Fold 2 and should **not** gate Phase 1 Rebounds without revising/removing the non-stationary historical Over penalty.

---

## 6. Verification

- **Tests Run After Final Code Edits (`d330ebe`):**
  - `PYTHONPATH=. ~/workspace/mod04d-fix/ci-venv/bin/pytest tests/test_modeling_build1.py tests/test_props_residual.py tests/test_nba_official_availability.py tests/test_bettingpros_loader.py tests/test_nhl_market_eval.py tests/test_nhl_props_history.py tests/test_nba_props_identity.py -q` → **79 passed in 36.44s** (includes new `test_open_asof_injury_and_boxscore_discipline` and `test_phase2_open_outcome_residual_head` plus all existing Build 1 and related tests).
- **Nothing live touched:** No pricer weights, stakes, serving paths, or NHL models were modified.
