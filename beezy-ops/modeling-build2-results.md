# Modeling Build 1 — Pre-Phase-2 Audits & Phase 2 Disposition Memo

**Date:** 2026-11-28  
**Status:** ADVISORY — coder-generated results on frozen Phase 1 Fold 2 artifacts; **Phase 2 Open-Bet Outcome-Residual Head HALTED (0 clean survivors after Audit A1)**.  
**Repo / Branch:** `~/workspace/mlb-betting-modeling` (`feat/modeling-build1`)  
**Frozen Phase 1 Baseline SHA:** `e3c1aade49eacf4a7dbe165aa7fb0e5584075538`  
**Step 0 Export Commit SHA:** `ede2e6d` (reproduced `fold_results.json` headline metrics identically)  
**Final Audit Commit SHA (`HEAD`):** `ff3c523bd226605c49ec7650a655a547a577c1c4`  
**Frozen Manifest SHA256:** `6b620a506d6667f1489775dbbf31ffae00e38f54e5dabc570de0ea8e3a7b71ca` (`~/workspace/beezy/bettingpros-library-v1/manifest.json`)  
**Audit Artifact SHA256:** `1a9c2895553de26787590bbe15ad0cc3c0673d6b2198a05cdcf80da2af4a2618` (`docs/analysis/modeling_build1/audit_results.json`)  
**Exported Fold 2 Parquets:** `docs/analysis/modeling_build1/fold2_preds_{nba_props_points,nba_props_rebounds,nhl_props_shots,nhl_props_assists}.parquet`  
**Governing Ruling:** `~/workspace/beezy/argon-rulings/RUL-20261128-close-prediction-grading-verbatim.md`

---

## Executive Summary & Phase 2 Stop Decision

1. **Step 0 (Prediction Export & Exact Reproduction) — PASSED.**
   - Extended `modeling/build1/datasets.py`, `models.py`, and `run_phase1.py` to record exact feature-source as-of timestamps (`inj_report_id`, `inj_asof_utc`, `prior_boxscore_last_date`, `prior_boxscore_tip_utc` for NBA; `prior_boxscore_last_date` for NHL), process all four families sequentially with explicit memory release, and dump Fold 2 eval frames to `docs/analysis/modeling_build1/fold2_preds_*.parquet`.
   - Refit reproduced all frozen `docs/analysis/modeling_build1/fold_results.json` headline numbers within floating-point rounding (`< 1e-15`).

2. **Mandatory Audits A1–A5 — BOTH NBA FAMILIES QUARANTINED (0 Survivors for Phase 2).**
   - **Audit A1 (Intraday Timestamp Leakage) FAILS on both NBA Points and NBA Rebounds.** `modeling/build1/datasets.py` called `OA.select_listing(..., lead_min=30.0)`, attaching the **tip − 30m** official NBA injury report to BettingPros `is_open` lines posted a median **19.5–19.6 hours earlier**. As a result, **97.76%** of NBA Points covered eval rows (`17,959 / 18,370`) and **97.91%** of NBA Rebounds covered eval rows (`17,524 / 17,899`) leaked future injury reports (`inj_asof_utc > open_upd_utc`).
   - On the fired `>= 1pp` bets: **33 of 34** NBA Points bets and **83 of 92** NBA Rebounds bets violated `inj_asof_utc <= open_upd_utc`. Dropping violators leaves **`n = 1` bet** on Points (`0/1` won, no CI) and **`n = 9` bets** on Rebounds (`EV-at-close = +5.75%`, 95% CI `[-4.06%, +15.56%]`, `z = 1.35`, `ROI = +24.78% [-66.81%, +116.36%]`).
   - **NBA Points** also fails **A2** (`ΔEV = +0.029pp`, GLM-only `n=7` marginal EV `+1.85% < +2.0%`), **A4** (`outcome_slope(p_glm) = 3.800` CI `[2.954, 4.646]` is `3.26 SE` from `outcome_slope(p_close) = 2.401`, and fired slice `y_bar - p_close_bar = -4.35pp < -3.0pp`), and Gate 2 (`ΔLL_calib = +0.000029 < +0.00005`). **Verdict: QUARANTINED / DIAGNOSTIC HOLD.**
   - **NBA Rebounds** clears A2 (pre-A1 `glm_only` marginal EV `+5.56% >= +2.0%`, though `73/82` leaked), A4 diagnostic (`slope = 0.931 [0.763, 1.099]`, fired slice `+8.39pp`), and A5 (`ECE_out(p_close) = 0.01382`, excess ECE `+0.00448 <= +0.005`), **but fails A1** (`83/92` fired bets leaked, leaving `n = 9` clean bets failing Gate 4 CI and Gate 7 sample size). **Verdict: QUARANTINED BY A1.**

3. **Phase 2 Open-Bet Outcome-Residual Head — NOT BUILT (Zero Clean Survivors).**
   - Per `RUL-20261128` (*"If NBA Rebounds survives all four cleanly, proceed straight into the adapted Phase 2 Open-Time Winner's-Curse Head..."*) and the build rule (*"If an audit kills or quarantines a family, build for the survivors only and report exactly that"*), **no Phase 2 model was fit** on top of the leaked Phase 1 `z0 = logit(p_glm)` predictions.
   - Nothing live was touched; NBA Threes and multi-book RFQ Head 1 were excluded as directed.

---

## 1. Mandatory Fold 2 Audits (A1–A5) — Plain Verdicts

### Audit A1 — Intraday Timestamp Leakage (`feature_asof_ts <= is_open_ts`)

- **NBA Points Verdict: FAIL / QUARANTINE** (`33/34` fired 1pp bets leaked `inj_asof_utc > open_upd_utc`; `n = 1` clean bet remains; `97.76%` of covered eval rows leaked).
- **NBA Rebounds Verdict: FAIL / QUARANTINE** (`83/92` fired 1pp bets leaked `inj_asof_utc > open_upd_utc`; `n = 9` clean bets remain with non-significant CLV/ROI; `97.91%` of covered eval rows leaked).

| Metric (Fold 2 Eval Panel) | NBA Points (`n=18,407`) | NBA Rebounds (`n=17,926`) |
|---|---:|---:|
| Injury-covered rows (`inj_covered == 1`) | 18,370 (37 uncovered) | 17,899 (27 uncovered) |
| `inj_asof_utc <= open_upd_utc` (clean) | 411 (2.24% of covered) | 375 (2.10% of covered) |
| `inj_asof_utc > open_upd_utc` (**LEAKED**) | **17,959 (97.76%)** | **17,524 (97.91%)** |
| `(inj_asof - open_upd)` hours: `p05 / p50 / p95` | `+0.71h / +19.63h / +45.83h` | `+0.93h / +19.45h / +45.83h` |
| Prior boxscore `tip + 3h > open_upd_utc` | 849 / 18,398 (4.62%) | 815 / 17,918 (4.55%) |
| All sources clean (`inj` & `prior_boxscore`) | 436 (2.37%) | 391 (2.18%) |
| `ΔLL_calib` on `inj_clean` rows (`n`, `z`) | `-0.000029` (`n=448`, `z=-1.38`) | `+0.000105` (`n=402`, `z=+0.78`) |
| `ΔLL_calib` on `inj_leaked` rows (`n`, `z`) | `+0.000030` (`n=17,959`, `z=+8.42`) | `+0.000099` (`n=17,524`, `z=+6.71`) |

**Fired Bet-Rule Re-Scoring (Before vs. After Dropping Timestamp Violators):**

| Family & Slice | `n` (`G`) | Win Rate | Prob CLV (pp, 95% CI) | EV-at-Close (%, 95% CI) | Outcome ROI (%, 95% CI) |
|---|---:|---:|---|---|---|
| **Points 1pp — All Fired** | 34 (32) | 44.1% | +2.67 [+1.46, +3.89] | +6.06% [+3.28, +8.84] | -4.15% [-40.22, +31.92] |
| **Points 1pp — Drop Inj Violators** | **1 (1)** | 0.0% | -1.08pp (n=1; no CI) | -2.32% (n=1; no CI) | -100.0% (n=1) |
| Points 1pp — Inj Violators Only | 33 (31) | 45.5% | +2.79 [+1.56, +4.02] | +6.31% [+3.49, +9.14] | -1.24% [-37.95, +35.47] |
| Points 2pp — Drop Inj Violators | **0 (0)** | — | — (8/8 violated) | — | — |
| **Rebounds 1pp — All Fired** | 92 (63) | 53.3% | +2.87 [+1.46, +4.29] | +8.25% [+4.46, +12.04] | +30.78% [+7.03, +54.53] |
| **Rebounds 1pp — Drop Inj Violators** | **9 (9)** | 55.6% | +2.32 [-2.13, +6.77] | **+5.75% [-4.06, +15.56]** (`z=1.35`) | +24.78% [-66.81, +116.36] |
| Rebounds 1pp — Inj Violators Only | 83 (60) | 53.0% | +2.93 [+1.43, +4.43] | +8.52% [+4.49, +12.55] | +31.43% [+5.98, +56.89] |
| Rebounds 2pp — All Fired | 24 (20) | 58.3% | +1.76 [-1.52, +5.04] | +7.99% [-1.30, +17.27] | +46.87% [-15.59, +109.34] |
| **Rebounds 2pp — Drop Inj Violators** | **4 (4)** | 50.0% | +1.45 [-10.71, +13.60] | +3.26% [-22.20, +28.73] | +3.75% [-187.13, +194.63] |

*(Note: On 88.4% of Rebounds Fold 2 rows, an earlier game-day official injury report existed on/before `open_upd_utc`, median `+8.03h` earlier, so `datasets.py` simply pulled the wrong report by stamping `tip - 30m` instead of `<= open_upd_utc`.)*

---

### Audit A2 — Calibration-Only Control & Gate 5 Attribution

- **NBA Points Verdict: FAIL** (`ΔEV = +0.029pp < +0.50pp`, and the `7` GLM-only bets yield `+1.85% < +2.0%`).
- **NBA Rebounds Verdict: PASS pre-A1 / TAINTED by A1** (GLM adds `82` bets at `+5.56%` marginal EV `>= +2.0%`, but `73/82` GLM-only bets and `10/10` overlap bets leaked post-open injury reports).

| Family & Threshold | Model | `n` (`G`) | Fire/Wk | Win Rate | Prob CLV (pp) | EV-at-Close (%) | ROI (%) | Gate 5 Attribution |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **Points (1pp)** | `p_glm` | 34 (32) | 1.01 | 44.1% | +2.67 [+1.46, +3.89] | +6.06% [+3.28, +8.84] | -4.15% [-40.22, +31.92] | `ΔEV = +0.029pp`; overlap `n=27` (+7.15%); `glm_only n=7` (**+1.85% < +2.0%**) → **FAIL** |
| | `p_calib` | 33 (32) | 0.98 | 42.4% | +2.66 [+1.41, +3.92] | +6.03% [+3.15, +8.92] | -7.55% [-45.24, +30.15] | (`calib_only n=6`, EV +0.99%) |
| **Points (2pp)** | `p_glm` | 8 (8) | 0.24 | 25.0% | +5.37 [+2.74, +8.01] | +12.76% [+6.05, +19.46] | -43.63% [-130.90, +43.65] | — |
| | `p_calib` | 7 (7) | 0.21 | 28.6% | +5.85 [+3.01, +8.69] | +13.95% [+6.68, +21.21] | -35.57% [-137.34, +66.20] | — |
| **Rebounds (1pp)** | `p_glm` | 92 (63) | 2.73 | 53.3% | +2.87 [+1.46, +4.29] | +8.25% [+4.46, +12.04] | +30.78% [+7.03, +54.53] | `ΔEV = -21.58pp`; overlap `n=10` (+30.29%, `0/10` A1-clean); `glm_only n=82` (**+5.56%**, `9/82` A1-clean) → **PASS pre-A1 / A1-tainted** |
| | `p_calib` | 11 (10) | 0.33 | 63.6% | +8.52 [+5.60, +11.44] | +29.83% [+19.51, +40.15] | +108.64% [+3.40, +213.87] | (`calib_only n=1`, EV -9.8%, ROI -100%) |
| **Rebounds (2pp)** | `p_glm` | 24 (20) | 0.71 | 58.3% | +1.76 [-1.52, +5.04] | +7.99% [-1.30, +17.27] | +46.87% [-15.59, +109.34] | — |
| | `p_calib` | 6 (5) | 0.18 | 50.0% | +8.87 [+7.24, +10.50] | +35.94% [+26.25, +45.63] | +102.50% [-112.84, +317.84] | — |

---

### Audit A3 — Stratification by Opening Book, Side, and Taken-Odds Bucket

- **Opening Book Supply (Eval Panel):** Across all 18,407 Points / 17,926 Rebounds eval rows, `is_open` comes primarily from **FanDuel** (53.3% / 52.6%), **Fanatics** (19.0% / 15.0%), **DraftKings** (16.4% / 18.4%), **BetMGM** (8.2% / 10.8%), **Caesars** (1.9% / 2.0%), **theScore Bet** (0.7% / 0.6%), **BetRivers** (0.7% / 0.7%), plus 1 row each from Underdog / Hard Rock.
- **Verdict (Confirming Reviewer Diagnosis):** NBA Rebounds is overwhelmingly concentrated in **Over** bets (**73/92 = 79.3%**, EV +10.34%, vs Under **19/92 = 20.7%**, EV +0.23%) and **plus-money > +115** dogs (**74/92 = 80.4%**, `mean_taken_prob = 0.4004`, EV +10.36%, ROI +43.58%, vs `-115..+115` EV +1.10% / ROI -29.93%). Shin de-vigging did **not** manufacture the EV (`mean_ev_shin = +2.94%` vs `multiplicative = +3.57%` on `n=66` same-line bets). On Points (`n=34`), `mean_taken_prob = 0.4579`, `median_taken_odds = +115`.

| Family | Dimension | Stratum | `n` (`G`) | Mean Taken Prob | EV-at-Close (%, 95% CI) | ROI (%) |
|---|---|---|---:|---:|---|---|
| **NBA Points (n=34)** | Book | BetMGM (id=19) | 12 (11) | 0.4600 | +5.05% [+0.76, +9.34] | +26.25% |
| | Book | DraftKings (id=12) | 10 (10) | 0.4627 | +6.67% [-0.06, +13.40] | -13.00% |
| | Book | Fanatics (id=14) | 10 (10) | 0.4619 | +4.81% [-0.78, +10.40] | -35.00% |
| | Book | Caesars (1), theScore (1) | 2 (2) | 0.4018 | +13.38% (n=1 ea) | 0.00% |
| | Side | `over` | 18 (17) | 0.4600 | +7.75% [+3.95, +11.56] | -39.11% |
| | Side | `under` | 16 (15) | 0.4555 | +4.16% [-0.17, +8.48] | +35.19% |
| | Odds | `< -115` | 0 (0) | — | — | — |
| | Odds | `-115..+115` | 20 (19) | 0.4685 | +3.93% [+0.87, +7.00] | -3.45% |
| | Odds | `> +115` | 14 (14) | 0.4428 | +9.10% [+3.93, +14.26] | -5.14% |
| **NBA Rebounds (n=92)** | Book | FanDuel (id=10) | 58 (42) | 0.4200 | +8.18% [+4.18, +12.17] | +22.17% |
| | Book | BetMGM (id=19) | 12 (10) | 0.4593 | **-2.28% [-8.82, +4.26]** | +32.92% |
| | Book | DraftKings (id=12) | 9 (9) | 0.4666 | +3.90% [-8.79, +16.58] | +46.78% |
| | Book | Caesars (id=13) | 7 (7) | 0.3605 | +20.14% [+6.62, +33.65] | +37.86% |
| | Book | Fanatics (id=14) | 4 (3) | 0.3441 | +26.32% [-31.24, +83.89] | -2.50% |
| | Book | theScore Bet (id=33) | 2 (2) | 0.3333 | +15.39% [-229.55, +260.34] | +237.50% |
| | Side | `over` | 73 (55) | 0.4065 | **+10.34% [+6.25, +14.42]** | +34.84% |
| | Side | `under` | 19 (17) | 0.4719 | **+0.23% [-6.68, +7.14]** | +15.21% |
| | Odds | `< -115` | 3 (3) | 0.5565 | -8.10% [-14.06, -2.14] | +18.68% |
| | Odds | `-115..+115` | 15 (14) | 0.4894 | +1.10% [-6.05, +8.24] | -29.93% |
| | Odds | `> +115` | 74 (57) | 0.4004 | **+10.36% [+6.36, +14.36]** | +43.58% |

---

### Audit A4 — NBA Points Benchmark-Relative Outcome Slope

- **Verdict: HOLD / NOT CLEARABLE (no Hard Kill, fails Clear + fails Fired-Slice Check).**
  - On all `n = 18,407` (`G = 212`) Fold 2 Points rows:
    - `outcome_slope(p_glm) = 3.7997` (`SE_clustered = 0.4292`, 95% CI **`[2.9536, 4.6459]`**), `SD(logit(p_glm)) = 0.034485`.
    - `outcome_slope(p_close) = 2.4007` (`SE_clustered = 0.1759`, 95% CI **`[2.0540, 2.7474]`**), `SD(logit(p_close)) = 0.095348`.
    - `outcome_slope(p_open) = 1.0821` (`SE = 0.1569`, 95% CI `[0.7729, 1.3914]`); `outcome_slope(p_calib) = 3.0985` (`SE = 0.4491`, 95% CI `[2.2131, 3.9838]`).
  - **Ruling clear/hold/kill check:** `p_glm` CI `[2.954, 4.646]` **does NOT include `1.0`**, AND sits **`3.26 SEs` above `outcome_slope(p_close)`** (`> 2.0 SEs`). It does **not** trigger the Hard Kill because `p_close` itself has slope `2.401` (not `≈ 1.0`). Thus Points fails to clear and remains in **diagnostic HOLD**.
  - **Fired-slice outcome check (`n=34`):** `y_bar_bet = 44.12%`, `p_close_bar_bet = 48.47%` → **`y_bar_bet - p_close_bar_bet = -4.349pp < -3.0pp`** (**FAIL**).
  - *(Diagnostic comparison on NBA Rebounds `n=17,926`: `outcome_slope(p_glm) = 0.9311` [0.7630, 1.0993], `outcome_slope(p_close) = 1.0859` [0.9575, 1.2143], `SD(logit(p_glm)) = 0.1691`, fired-slice `y_bar - p_close_bar = +8.389pp`.)*

---

### Audit A5 — NBA Rebounds ECE Benchmark

- **Verdict: PASS (the 0.0183 outcome ECE was predominantly closing-panel seasonal Under bias, not model miscalibration).**
  - On all `n = 17,926` (`G = 212`) Fold 2 Rebounds rows:
    - **`ECE_out(p_close) = 0.013821`**
    - **`mean(Y) - mean(p_close) = -0.01377` (`-1.377pp`, SE `0.366pp`, `z = -3.76`, 95% CI `[-2.10pp, -0.66pp]`)**
    - `ECE_out(p_glm) = 0.018300` (`ECE_out(p_calib) = 0.016441`, `ECE_out(p_open) = 0.021531`)
    - **Excess ECE over panel floor:** `0.018300 - 0.013821 = +0.004480 <= +0.005` (**PASS**).

---

## 2. Phase 2 Open-Bet Outcome-Residual Head Status

**NOT BUILT — HALTED AT AUDIT A1.**

- **NBA Points:** Quarantined by **Audit A1** (`33/34` fired bets leaked; `n=1` clean), **Audit A2** (`ΔEV = +0.029pp`, `glm_only` `+1.85% < +2.0%`), **Audit A4** (slope `3.800` fails clear rule; fired slice `-4.35pp < -3.0pp`), and **Layer 2 / Layer 7** (`ΔLL_calib = +0.000029 < +0.00005`, `n = 34 < 50`). Stays in **diagnostic HOLD**.
- **NBA Rebounds:** Quarantined by **Audit A1** (`83/92` fired bets leaked `inj_asof_utc > open_upd_utc`, and `97.91%` of covered Fold 2 training/eval rows leaked post-open injury reports; dropping violators leaves **`n = 9` clean bets** with `EV-at-close = +5.75% [-4.06%, +15.56%]`, failing **Layer 4** and **Layer 7**).
- **NHL SOG & NHL Assists:** Excluded per `RUL-20261128` Section 4 and user instruction.
- Because **0 families** survived Audit A1 cleanly, building Phase 2 Head 2 on top of a leaked `z0 = logit(p_glm)` offset would train and grade on future-leaked injury features (`97.9%` leaked across 2021–2026) and violate the gating rule.

---

## 3. Recalibrated Gate Grid (`RUL-20261128` Section 1, Fold 2)

| Gate Layer | Bar (Walk-Forward Fold) | NBA Points (Raw Frozen) | NBA Points (Post-A1 Clean) | NBA Rebounds (Raw Frozen) | NBA Rebounds (Post-A1 Clean) |
|---|---|---|---|---|---|
| **1. Global Close Accuracy** | `ΔLL_open >= +0.00020`, `KL-cap >= 10%`, `z >= 3.0` | `+0.000397`, `29.93%`, `z=20.30` (**PASS**) | — (97.8% leaked) | `+0.000675`, `16.91%`, `z=16.13` (**PASS**) | — (97.9% leaked) |
| **2. Feature Value-Add** | `ΔLL_calib >= +0.00005` AND `z >= 3.0` | `+0.000029`, `z=8.11` (**FAIL**) | `-0.000029`, `z=-1.38` (**FAIL**, `n=448`) | `+0.000099`, `z=6.73` (**PASS**) | `+0.000105`, `z=+0.78` (**FAIL** power, `n=402`) |
| **3. Close Calibration** | `Slope in [0.85, 1.20]`, `ECE_close <= 0.008` | `1.1809 / 0.00147` (**PASS**) | — | `0.9874 / 0.00356` (**PASS**) | — |
| **4. Primary Economic CLV** | `EV >= +2.00% (ci_lo > +0.50%)`, `Prob >= +1.00pp (ci_lo > 0)` | `+6.06% [+3.28]`, `+2.67pp [+1.46]` (**PASS**) | `n=1` (`-2.32%`, no CI) (**FAIL**) | `+8.25% [+4.46]`, `+2.87pp [+1.46]` (**PASS**) | `n=9`, `+5.75% [-4.06, +15.56]` (**FAIL**) |
| **5. Control Attribution** | `ΔEV >= +0.50pp` OR added vol `>= +2.0%` | `ΔEV=+0.029pp`, `glm_only=+1.85%` (**FAIL**) | — (`n=1`) | `glm_only n=82` at `+5.56%` (**PASS**; 73/82 leaked) | — (`n=9`) |
| **6. Outcome Consistency** | `y_bar - p_close_bar >= -3.0pp`, `excess_ECE <= +0.005` | `-4.35pp` / `-0.00764` (**FAIL**; +A4 slope fail) | `-45.43pp` (`n=1`) (**FAIL**) | `+8.39pp` / `+0.00448` (**PASS**) | `+7.46pp` (`n=9`) |
| **7. Sample & Fire Rate** | `n >= 50`, `G >= 35`, `>= 1.0/wk` (if `EV >= 4%`) | `n=34, G=32, 1.01/wk` (**FAIL**) | `n=1, G=1, 0.03/wk` (**FAIL**) | `n=92, G=63, 2.73/wk` (**PASS**) | `n=9, G=9, 0.27/wk` (**FAIL**) |
| **A1. Intraday Leakage** | `feature_asof_ts <= open_upd_utc` | `33/34` fired leaked, `97.76%` eval (**FAIL**) | — | `83/92` fired leaked, `97.91%` eval (**FAIL**) | — |
| **Overall Disposition** | All 7 Layers + A1 | **HOLD / QUARANTINE** | **QUARANTINE** | **QUARANTINED BY A1** | **QUARANTINE** |

---

## 4. Verification & Recommended Clean Next Step

- **Tests Run After Final Code Edits:**
  - `PYTHONPATH=. ~/workspace/mod04d-fix/ci-venv/bin/pytest tests/test_modeling_build1.py tests/test_props_residual.py tests/test_nba_official_availability.py tests/test_bettingpros_loader.py tests/test_nhl_market_eval.py tests/test_nhl_props_history.py tests/test_nba_props_identity.py -q` → **77 passed in 36.33s**.
- **Required Remediation Before Any Phase 2 Run:**
  1. Fix `modeling/build1/datasets.py` (`_nba_official_injury_features` and `build_nba_pit_features`) to select the newest official injury report stamped `<= open_upd_utc` (rather than `<= tip - 30 min`) and exclude any prior boxscore whose game end (`tip + 3h`) post-dates `open_upd_utc` (or drop rows with no pre-open injury report). Note that 88.4% of Rebounds Fold 2 rows already have a pre-open game-day injury report available in the banked archive.
  2. Re-run Phase 1 cleanly on that PIT-safe NBA dataset (plus optional NBA Threes Phase 1), verify A1 shows 0 timestamp violations, and only then build the Phase 2 Open-Bet Outcome-Residual Head on any clean survivors.
