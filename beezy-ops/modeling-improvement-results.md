# Modeling Build 1 — Improvement Results Memo (Nov 28, 2026)

**Status:** Complete (Stage 2 shadow-candidate evaluation only; nothing promoted or served).  
**Branch:** `feat/modeling-build1`  
**Brief:** `~/workspace/beezy/modeling-improvement-brief-2026-11-28.md`  
**Results JSON:** `docs/analysis/modeling_build1/improvement_results.json` (original verdicts `clean_rerun_results.json`, `sweep_results.json`, and `fold_results.json` untouched)

---

## 1. Plain-Language Summary

### Hygiene, Control Reproduction, and Runner Verification
- **Interrupted-run check:** Before executing, the worktree, `docs/analysis/modeling_build1/`, `~/workspace/beezy/`, and `/tmp/` were checked for any partial or stray outputs from the earlier killed session. Only the pre-built input dataset caches (`~/workspace/beezy/modeling-build1-cache/joined_imp_*.parquet`) and the untracked runner `modeling/build1/run_improvements.py` existed; **no partial Fold 2 results file existed anywhere**, so Fold 2 (`2025-08-01..2026-07-31`) was read strictly **once** per surviving family/rule.
- **Runner fixes before execution:** `modeling/build1/run_improvements.py` was audited against the brief and patched in three places before running:
  1. Replaced a stub `PLUS_C_NOTE` with full single-shot Fold 2 Change C scoring + 7-layer gate evaluation (`_grade_conjunction_fold2`), and fixed `_score_custom_fired_gates` to pass `extra_keep_mask=fire_mask` so custom subsets (Change A guard, Change C conjunction, Change E side-aware) compute exact bet metrics and Layer 4–7 gates.
  2. Added explicit per-row open-as-of assertions on every inner split (including `open_peer_max_upd_utc <= open_upd_utc` across windows `W in {15, 30, 60}` and `outcome_max_pb_ns <= open_upd_utc` for MOD-02 conjunction inputs) and inside Change E inner folds.
  3. Gated Change E on Fold 2 behind `inner_improved_vs_base == True`.
- **Control reproduction:** The unchanged pipeline reproduced the frozen Rebounds clean-rerun verdict **exactly**: `n_eval = 17,926`, `delta_ll_open = 0.000671`, `delta_ll_calib = 0.000094`, `slope_close = 0.9865`, `n_bets_1pp = 77`, `ev_1pp = +5.799%`, `roi_1pp = +33.05%`, `overall_phase2_eligible = True` (`exact_match = True`).

### What Changed (Inner Validation `<= 2025-07-31` Gating)
Each of Changes A–E was tuned and gated strictly on `<= 2025-07-31` data; any change that did not improve inner validation never reached Fold 2:
- **Change A (Contemporaneous Peer Consensus-at-Open + Stale-Open Guard):** Passed inner validation **only in Rebounds** (`W = 15m` peer consensus features improved inner CE by `-0.000002`; `guard_tau = None` because the stale-open filter dropped `0` fires in 9 of 10 families and `1` fire in Rebounds without beating the `+0.05%` inner EV threshold). Failed inner validation in the other 9 families.
- **Change B (Line-Move Open-Line Pairing):** Pairing line-move opens with closing prices quoted at `open_line` dramatically increased direct training pairs (`+187` to `+8,764` train pairs per family; up to `+17.09pp` direct coverage). Training on `min3_direct_1` / `min2_direct_1` / `min1_same_only` improved inner validation (`val_y_ll` + `val_same_ll`) in **6 families**: `rebounds` (`min3_direct_1`), `points-assists` (`min3_direct_1`), `blocks` (`min2_direct_1`), `points-assists-rebounds` (`min1_same_only`), `steals` (`min1_same_only`), and `threes` (`min1_same_only`).
- **Change C (MOD-02 Outcome-Model Conjunction):** **Did not reach Fold 2 in any family.** Five families are conjunction-unavailable by MOD-02 design (`c = 0.00` for `assists`, `pa`, `pr`, `ra`, `steals`). Among the five available families (`rebounds` `c=0.14`, `threes` `c=0.07`, `points` `c=0.06`, `pra` `c=0.06`, `blocks` `c=0.03`), the `MOD-02` blend (`p_outcome_blend`) shrinks the outcome projection strongly toward `p_open`, producing `0` inner-val conjunction fires (`>= 2pp` same-direction edge) in `blocks`, `points`, `pra`, and `threes`, and only `1` fire in `rebounds` (below the `n >= 5` inner gate).
- **Change D (Hierarchical Shrinkage + Pre-Declared Interactions):** Passed inner validation in **2 families** (`assists` and `rebounds-assists`), both via `interactions_only` (`int_gap_x_side`, `int_gap_x_cons_dist`, `int_rest_x_form`). Player and player-by-book hierarchical shrinkage did not beat the baseline Ridge penalty on inner validation in any family.
- **Change E (Rebounds Hardening, Inner Folds Only):** Passed inner expanding OOS folds (`<= 2025-07-31`) with asymmetric edge thresholds **`over >= 0.75pp, under >= 2.00pp`** (`+1.86%` inner EV on `20` bets vs `-2.27%` on `23` bets for `1.00pp / 1.00pp`, a `+4.12pp` gain). **BetMGM exclusion was rejected** on inner OOS (`0` BetMGM fires at `1pp` and `3` fires at `0.5pp` averaging `+4.84%` EV).

### Which Families Moved and Which Did Not (Single-Shot Fold 2 Verdict)
1. **Rebounds (`nba/props/rebounds`) — PASS (already passed, substantially strengthened):**
   - **No other NBA prop family passed the 7-layer gate grid.** Rebounds remains the sole Stage 2 shadow candidate (`1 / 10`).
   - Within Rebounds, every passing change (`A`, `B`, `E`, and `STACK = A+B`, `STACK+E = A+B+E`) passed all 7 layers + Audit A1 on Fold 2:
     - **`BASE + E`** (side-aware thresholds on the baseline model) produced the highest risk-adjusted return: **`105` bets (`3.11/wk`, `G=71`)**, **`+7.288%` EV (`CI lo +4.265%`)**, **`+2.529pp` prob CLV (`CI lo +1.450pp`)**, **`+46.18%` ROI (`95% CI [+23.34%, +69.02%]`)**.
     - **`PLUS_B` (`min3_direct_1`)** and **`STACK` (`A+B`)** more than doubled volume (`77 -> 187 / 188` bets, `5.55 / 5.58` per week), bringing Layer 7 well above the `3.0/wk` unconditional cadence bar while tightening EV CI lower bounds (`+1.67% -> +3.08% / +3.12%`).
     - **`STACK + E` (`A+B+E`)** achieved the largest validated shadow rule: **`204` bets (`6.05/wk`, `G=108`)**, **`+5.536%` EV (`CI lo +3.275%`)**, **`+2.010pp` prob CLV (`CI lo +1.116pp`)**, **`+28.04%` ROI (`95% CI [+10.59%, +45.48%]`)**.
2. **Did Rebounds Hardening (Change E) Help or Fail?**
   - **Change E clearly helped.** On `BASE`, lowering Over to `0.75pp` and raising Under to `2.00pp` expanded Over volume (`60 -> 97` bets, `+7.96%` EV, `+44.66%` ROI), cut Under fires (`17 -> 8` bets, EV `-1.71% -> -0.92%`, ROI `+2.65% -> +64.63%`), raised overall EV (`+5.80% -> +7.29%`), tightened EV CI lo (`+1.67% -> +4.27%`), and lifted ROI (`+33.05% -> +46.18%`). On `STACK`, Change E lifted volume (`188 -> 204`), turned Under positive (`5` bets, `+7.33%` EV, `+119.80%` ROI), turned BetMGM positive (`11` bets, `+0.49%` EV, `+63.81%` ROI), raised EV (`+5.43% -> +5.54%`), and lifted ROI (`+25.32% -> +28.04%`).
3. **Families That Moved Without Clearing the Full Grid (`FAIL`):**
   - **`nba/props/threes` (`PLUS_B`):** L1 cleared (`dLL = +0.000317, kl = 10.32%`), EV moved `-3.69% -> +0.63%`, ROI `-24.03% -> -1.92%`, L6 flipped PASS (`y - p_close = +4.09pp`), but fired only `4` bets (`0.12/wk`), failing L2/L4/L5/L7.
   - **`nba/props/rebounds-assists` (`PLUS_D`):** EV moved `+1.16% -> +2.41%`, ROI `-28.53% -> +15.77%`, L6 flipped PASS (`y - p_close = +8.07pp`), but sample remained `13` bets (`0.39/wk`), failing L2/L4/L5/L7.
   - **`nba/props/assists` (`PLUS_D`):** Headline EV moved `+5.83% -> +6.37%` (`56` bets), but conversion worsened (`y - p_close` fell `-5.55pp -> -9.37pp`, ROI `-9.35% -> -18.89%`, EV CI lo `+0.12% -> -0.17%`), still failing L2/L4/L6.
4. **Families That Did Not Move (`FAIL`):**
   - **`nba/props/points`** and **`nba/props/points-rebounds`**: No change improved inner validation, so Fold 2 remained at `BASE` (`36` bets, `+5.16%` EV, `-3.39%` ROI; and `25` bets, `+6.73%` EV, `-22.80%` ROI).
   - **`nba/props/points-assists`**, **`nba/props/blocks`**, **`nba/props/points-assists-rebounds`**, **`nba/props/steals`**: `PLUS_B` passed inner validation, but Fold 2 either stayed flat (`points-assists`: `14` bets, `+9.26%` EV, `-6.79%` ROI, L3/L6/L7 fail) or fired `0` bets (`blocks`, `par`, `steals`).

---

## 2. Before / After Fold 2 Gate Grids (RUL-20261128)

Legend: `L1` Global Close Accuracy (`dLL_open`), `L2` Feature Value-Add (`dLL_calib`), `L3` Close Calibration (`slope / ece`), `L4` Economic CLV (`EV% [CI lo]` / `pCLV pp`), `L5` Calib Attribution, `L6` Outcome Consistency (`y - p_close pp` / `ROI%`), `L7` Sample & Cadence (`n / G / wk`), `A1` Leakage-Free (`0` leaked).

| Family | Variant | Overall | L1 (dLL_open) | L2 (dLL_calib) | L3 (slope) | L4 (EV% [CI lo]) | L5 | L6 (y-pc / ROI%) | L7 (n / G / wk) | A1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `assists` | `BASE` | **FAIL** | PASS (`0.000683`) | FAIL (`0.000022`) | PASS (`0.9199`) | FAIL (`+5.83% [0.12]`) | PASS | FAIL (`-5.55pp / -9.35%`) | PASS (`64 / 51 / 1.90`) | PASS |
| `assists` | `PLUS_D` | **FAIL** | PASS (`0.000681`) | FAIL (`0.000020`) | PASS (`0.9214`) | FAIL (`+6.37% [-0.17]`) | PASS | FAIL (`-9.37pp / -18.89%`) | PASS (`56 / 45 / 1.66`) | PASS |
| `blocks` | `BASE` | **FAIL** | FAIL (`-0.000108`) | FAIL (`-0.000056`) | FAIL (`0.9210`) | FAIL (`n=0`) | FAIL | FAIL (`n=0`) | FAIL (`0 / 0 / 0.00`) | PASS |
| `blocks` | `PLUS_B` | **FAIL** | FAIL (`0.000054`) | FAIL (`-0.000016`) | PASS (`0.9506`) | FAIL (`n=0`) | FAIL | FAIL (`n=0`) | FAIL (`0 / 0 / 0.00`) | PASS |
| `points` | `BASE` | **FAIL** | PASS (`0.000384`) | FAIL (`0.000016`) | PASS (`1.1726`) | PASS (`+5.16% [2.38]`) | FAIL | FAIL (`-3.63pp / -3.39%`) | FAIL (`36 / 34 / 1.07`) | PASS |
| `points-assists` | `BASE` | **FAIL** | PASS (`0.000375`) | FAIL (`0.000006`) | FAIL (`0.7762`) | PASS (`+9.26% [5.52]`) | PASS | FAIL (`-7.29pp / -6.79%`) | FAIL (`14 / 13 / 0.42`) | PASS |
| `points-assists` | `PLUS_B` | **FAIL** | PASS (`0.000373`) | FAIL (`0.000005`) | FAIL (`0.7732`) | PASS (`+9.26% [5.52]`) | PASS | FAIL (`-7.29pp / -6.79%`) | FAIL (`14 / 13 / 0.42`) | PASS |
| `points-assists-rebounds` | `BASE` | **FAIL** | PASS (`0.000310`) | FAIL (`0.000010`) | PASS (`0.8522`) | FAIL (`n=0`) | FAIL | FAIL (`n=0`) | FAIL (`0 / 0 / 0.00`) | PASS |
| `points-assists-rebounds` | `PLUS_B` | **FAIL** | FAIL (`-0.000491`) | FAIL (`0.000047`) | FAIL (`4.0462`) | FAIL (`n=0`) | FAIL | FAIL (`n=0`) | FAIL (`0 / 0 / 0.00`) | PASS |
| `points-rebounds` | `BASE` | **FAIL** | PASS (`0.000369`) | FAIL (`0.000010`) | PASS (`0.9091`) | PASS (`+6.73% [4.22]`) | PASS | FAIL (`-13.40pp / -22.80%`) | FAIL (`25 / 24 / 0.74`) | PASS |
| **`rebounds`** | **`BASE`** | **PASS** | PASS (`0.000671`) | PASS (`0.000094`) | PASS (`0.9865`) | PASS (`+5.80% [1.67]`) | PASS | PASS (`+9.62pp / +33.05%`) | PASS (`77 / 55 / 2.28`) | PASS |
| **`rebounds`** | **`BASE+E`** | **PASS** | PASS (`0.000671`) | PASS (`0.000094`) | PASS (`0.9865`) | PASS (`+7.29% [4.27]`) | PASS | PASS (`+15.26pp / +46.18%`) | PASS (`105 / 71 / 3.11`) | PASS |
| **`rebounds`** | **`PLUS_A`** | **PASS** | PASS (`0.000671`) | PASS (`0.000095`) | PASS (`0.9861`) | PASS (`+6.09% [1.88]`) | PASS | PASS (`+10.94pp / +36.60%`) | PASS (`75 / 54 / 2.22`) | PASS |
| **`rebounds`** | **`PLUS_B`** | **PASS** | PASS (`0.000668`) | PASS (`0.000101`) | PASS (`1.0641`) | PASS (`+5.41% [3.08]`) | PASS | PASS (`+7.21pp / +23.58%`) | PASS (`187 / 99 / 5.55`) | PASS |
| **`rebounds`** | **`STACK`** | **PASS** | PASS (`0.000669`) | PASS (`0.000102`) | PASS (`1.0637`) | PASS (`+5.43% [3.12]`) | PASS | PASS (`+7.97pp / +25.32%`) | PASS (`188 / 100 / 5.58`) | PASS |
| **`rebounds`** | **`STACK+E`** | **PASS** | PASS (`0.000669`) | PASS (`0.000102`) | PASS (`1.0637`) | PASS (`+5.54% [3.28]`) | PASS | PASS (`+9.09pp / +28.04%`) | PASS (`204 / 108 / 6.05`) | PASS |
| `rebounds-assists` | `BASE` | **FAIL** | PASS (`0.000701`) | FAIL (`0.000042`) | PASS (`0.8870`) | FAIL (`+1.16% [-5.50]`) | FAIL | FAIL (`-12.75pp / -28.53%`) | FAIL (`15 / 15 / 0.44`) | PASS |
| `rebounds-assists` | `PLUS_D` | **FAIL** | PASS (`0.000702`) | FAIL (`0.000043`) | PASS (`0.8862`) | FAIL (`+2.41% [-4.98]`) | FAIL | PASS (`+8.07pp / +15.77%`) | FAIL (`13 / 13 / 0.39`) | PASS |
| `steals` | `BASE` | **FAIL** | FAIL (`-0.000292`) | FAIL (`-0.000177`) | FAIL (`0.9536`) | FAIL (`+28.09% [-335.35]`) | PASS | FAIL (`+37.17pp / +101.75%`) | FAIL (`2 / 2 / 0.06`) | PASS |
| `steals` | `PLUS_B` | **FAIL** | FAIL (`0.000071`) | FAIL (`-0.000025`) | PASS (`0.9399`) | FAIL (`n=0`) | FAIL | FAIL (`n=0`) | FAIL (`0 / 0 / 0.00`) | PASS |
| `threes` | `BASE` | **FAIL** | FAIL (`0.000157`) | FAIL (`-0.000007`) | PASS (`0.9537`) | FAIL (`-3.69% [-16.40]`) | FAIL | FAIL (`-6.01pp / -24.03%`) | FAIL (`10 / 5 / 0.30`) | PASS |
| `threes` | `PLUS_B` | **FAIL** | PASS (`0.000317`) | FAIL (`0.000035`) | PASS (`0.9652`) | FAIL (`+0.63% [-44.21]`) | FAIL | PASS (`+4.09pp / -1.92%`) | FAIL (`4 / 3 / 0.12`) | PASS |

*Note on `points` and `points-rebounds`: no changes passed inner validation, so only `BASE` was read on Fold 2.*

---

## 3. Rebounds Hardening (Change E) — Inner Selection & Fold 2 Breakdown

- **Inner expanding OOS (`<= 2025-07-31`) threshold grid** (`min_inner_bets = 10`):
  - `1.00pp / 1.00pp` (baseline): `n=23` (`7` Over, `16` Under), EV `-2.27%`, ROI `+18.73%`
  - `0.75pp / 1.00pp`: `n=34` (`18` Over, `16` Under), EV `-0.21%`, ROI `+7.85%`
  - `0.75pp / 1.50pp`: `n=23` (`18` Over, `5` Under), EV `+0.54%`, ROI `-4.39%`
  - **`0.75pp / 2.00pp` (selected):** `n=20` (`18` Over, `2` Under), EV **`+1.86%`** (`+4.12pp` vs baseline), ROI `-20.60%`
  - `1.00pp / 1.50pp`: `n=12`, EV `-2.71%`; `1.00pp / 2.00pp`: `n=9` (below `min_inner_bets`), EV `-0.86%`
- **Inner BetMGM exclusion test:** `0` BetMGM fires at `1pp` and `3` BetMGM fires at `0.5pp` (EV `+4.84%`). Excluded = `False`.
- **Fold 2 side & BetMGM attribution:**
  - `BASE`: Over `60` (`+7.93%` EV, `+41.67%` ROI) | Under `17` (`-1.71%` EV, `+2.65%` ROI) | BetMGM `9` (`-3.67%` EV, `-1.67%` ROI).
  - `BASE + E`: Over `97` (`+7.96%` EV, `+44.66%` ROI) | Under `8` (`-0.92%` EV, `+64.63%` ROI) | BetMGM `7` (`-2.30%` EV, `+63.57%` ROI).
  - `STACK`: Over `133` (`+6.87%` EV, `+28.65%` ROI) | Under `55` (`+1.95%` EV, `+17.27%` ROI) | BetMGM `22` (`+0.61%` EV, `+14.63%` ROI).
  - `STACK + E`: Over `199` (`+5.49%` EV, `+25.73%` ROI) | Under `5` (`+7.33%` EV, `+119.80%` ROI) | BetMGM `11` (`+0.49%` EV, `+63.81%` ROI).

---

## 4. Pair-Count Gains from Change B (`line-move` open-line pairing)

Expanding `min_n_close_at_open` from `>= 3` (prior requirement) to `>= 1` direct closing quote at `open_line` recovers substantial line-move training and Fold 2 pairing coverage:

| Family | Train Total (`<= 2025-07-31`) | Same-Line | LM Total | LM `ge3` | LM `ge1` | **Train Pairs Added (`ge1 - ge3`)** | Direct Cov (`ge3 -> ge1`) | Fold 2 Pairs Added (`ge1 - ge3` / Total) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `assists` | 62,294 | 55,921 | 6,373 | 488 | 3,507 | **+3,019** | `90.55% -> 95.40%` | `+988` / 13,194 |
| `blocks` | 48,551 | 47,414 | 1,137 | 9 | 196 | **+187** | `97.68% -> 98.06%` | `+55` / 3,269 |
| `points` | 61,343 | 45,461 | 15,882 | 1,156 | 9,920 | **+8,764** | `75.99% -> 90.28%` | `+3,109` / 18,407 |
| `points-assists` | 46,237 | 35,263 | 10,974 | 739 | 6,323 | **+5,584** | `77.86% -> 89.94%` | `+1,588` / 9,646 |
| `points-assists-rebounds` | 47,148 | 34,480 | 12,668 | 897 | 8,953 | **+8,056** | `75.03% -> 92.12%` | `+1,747` / 9,695 |
| `points-rebounds` | 43,772 | 31,340 | 12,432 | 842 | 7,306 | **+6,464** | `73.52% -> 88.29%` | `+2,282` / 12,993 |
| `rebounds` | 65,214 | 56,620 | 8,594 | 598 | 4,828 | **+4,230** | `87.74% -> 94.23%` | `+1,480` / 17,926 |
| `rebounds-assists` | 46,929 | 40,271 | 6,658 | 380 | 3,919 | **+3,539** | `86.62% -> 94.16%` | `+1,194` / 10,072 |
| `steals` | 49,525 | 47,498 | 2,027 | 32 | 550 | **+518** | `95.97% -> 97.02%` | `+83` / 5,058 |
| `threes` | 51,648 | 48,418 | 3,230 | 277 | 1,373 | **+1,096** | `94.28% -> 96.40%` | `+452` / 13,620 |

---

## 5. Change C (MOD-02 Outcome Conjunction) Availability per Family

Reconstructed strictly open-as-of (`pb_end_utc <= open_upd_utc`, `inj_ts <= open_upd_utc`, `spread_open <= open_upd_utc`) using exact PR #370 (`6d717ba`) `MOD02_BLEND_C_NBA` weights.

| Family | Available | MOD-02 `c` | Inner Val Scored / Rows | Inner Close Fires | Blend Conj Fires (`>=2pp`) | Raw Outcome Conj Diag (Fires / EV) | Status / Reason |
|---|---:|---:|---:|---:|---:|---|---|
| `assists` | `False` | `0.00` | 11,909 / 11,911 | 27 | 0 | `21` / `+11.01%` | Conjunction-unavailable (`c=0.00`, level-only / unserved outcome blend) |
| `blocks` | `True` | `0.03` | 3,560 / 3,564 | 217 | 0 | `72` / `-2.87%` | Available (`ok`), failed inner val (`0` blend conj fires) |
| `points` | `True` | `0.06` | 11,502 / 11,509 | 4 | 0 | `0` / `None` | Available (`ok`), failed inner val (`0` blend conj fires) |
| `points-assists` | `False` | `0.00` | 8,031 / 8,032 | 1 | 0 | `0` / `None` | Conjunction-unavailable (`c=0.00`, level-only / unserved outcome blend) |
| `points-assists-rebounds` | `True` | `0.06` | 8,006 / 8,007 | 1 | 0 | `0` / `None` | Available (`ok`), failed inner val (`0` blend conj fires) |
| `points-rebounds` | `False` | `0.00` | 10,694 / 10,698 | 4 | 0 | `2` / `+23.13%` | Conjunction-unavailable (`c=0.00`, level-only / unserved outcome blend) |
| `rebounds` | `True` | `0.14` | 13,926 / 13,935 | 5 | 1 | `4` / `-2.68%` | Available (`ok`), failed inner val (`1 < 5` blend conj fires) |
| `rebounds-assists` | `False` | `0.00` | 9,587 / 9,589 | 0 | 0 | `0` / `None` | Conjunction-unavailable (`c=0.00`, level-only / unserved outcome blend) |
| `steals` | `False` | `0.00` | 5,287 / 5,288 | 37 | 0 | `20` / `-4.96%` | Conjunction-unavailable (`c=0.00`, level-only / unserved outcome blend) |
| `threes` | `True` | `0.07` | 13,489 / 13,490 | 15 | 0 | `8` / `+6.92%` | Available (`ok`), failed inner val (`0` blend conj fires) |

**Exploratory forward-shadow hypothesis (observed on inner val only, not tested on Fold 2):** Because `MOD02_BLEND_C_NBA` assigns `c in [0.03, 0.14]`, `p_outcome_blend` stays within `0.14 * (p_model - p_open)` of `p_open`, making a `>= 2pp` edge against the opening vigged implied probability (`imp_open`) nearly impossible unless the raw model diverges by `~15–20pp` from `p_open`. A forward shadow test could evaluate `p_outcome_model` (`c = 1.0`, or requiring outcome-model *directional sign agreement* rather than `>= 2pp` post-blend edge) where inner-val raw model diagnostics showed signal (`assists`, `threes`).

---

## 6. Frozen SHAs, Manifest, and Verification Tests

- **Branch:** `feat/modeling-build1`
- **Change A:** `07050a08706c732cd2f10e9004d6a71f6eb244b8` (`build1(change-a): add open-as-of peer consensus features and stale-open guard`)
- **Change B:** `affabdda044728b8f05578c63ee6257e14aff50d` (`build1(change-b): pair line-move opens with open-line close quotes`)
- **Change C:** `d83d29c9f411c0f157dda1a77e43016c689f1c9c` (`build1(change-c): add open-as-of served outcome engine and conjunction rule`)
- **Change D:** `3b88d49105ffa5ac3a3bc1326166b780b2ac7a17` (`build1(change-d): add hierarchical shrinkage GLM and pre-declared interactions`)
- **Change E:** `092283eee4ae2c991d9849a87ffb5e8e3b40a038` (`build1(change-e): add inner-fold Rebounds side-aware hardening and book check`) — also `code_sha_at_run` recorded in `improvement_results.json`
- **Runner + Results commit:** `0301ba9` (`build1: add improvement evaluation runner and Fold 2 results`)
- **Manifest SHA-256:** `6b620a506d6667f1489775dbbf31ffae00e38f54e5dabc570de0ea8e3a7b71ca`
- **Test suites verified after runner edits (`.build1-venv/bin/pytest`):**
  - `tests/test_modeling_build1_improvements.py`, `tests/test_modeling_build1.py`, `tests/test_modeling_build1_sweep.py`, `tests/test_nba_props_hierarchical.py`: **40 passed** in 5.12s.
