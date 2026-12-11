# Modeling Build 1 — Phase 1 Results Memo

**Date:** 2026-11-28  
**Status:** ADVISORY — coder-generated results until independently reproduced from GCS parquets and settled masters at the frozen SHAs below.  
**Repo / Branch:** `~/workspace/mlb-betting-modeling` (`feat/modeling-build1`)  
**Frozen Code SHA:** `e3c1aade49eacf4a7dbe165aa7fb0e5584075538`  
**Frozen Manifest SHA256:** `6b620a506d6667f1489775dbbf31ffae00e38f54e5dabc570de0ea8e3a7b71ca` (`~/workspace/beezy/bettingpros-library-v1/manifest.json`)  
**Checkpoints:** `docs/analysis/modeling_build1/` (`schema_audit.json`, `parent_book_dedup.csv`, `parent_book_dedup_pairs.csv`, `crosswalk_nba.csv`, `crosswalk_nhl.csv`, `crosswalk_coverage.json`, `dataset_manifest.json`, `fold_results.json`)

---

## Plain-Language Summary & Verdict

1. **Data plumbing & anti-leakage PASSED across all four families.**
   - **Schema:** BettingPros daily parquets **do** carry flagged opening rows (`is_open == True` / `book_kind == 'open'`), populated on virtually every player-game (`1` opening book per player-game in >99.98% of cases — a single opening line/price attributed to whichever book opened first, **not** a multi-book opening panel).
   - **Parent-book deduplication:** Across 7.42M rows and all eras (2021–2026), exactly **two** skin pairs exceed the 90% identical `(line, price)` threshold and collapse cleanly: **BetMGM + PartyCasino (97.63%)** and **BetRivers + SugarHouse (94.27%)**. Every other reference pair sits below 45% agreement.
   - **Player crosswalks:** Deterministic, fail-closed 1-to-1 crosswalks (BettingPros `team` dropped unconditionally on read) clear the **95% main-line coverage bar** on every family: NBA Points **99.67%**, NBA Rebounds **99.68%**, NHL SOG **99.40%**, NHL Assists **99.32%**.
   - **Leakage tests:** Strict chronological guards (`max(train_date) < min(grade_date)`) hold everywhere, and the future-garble test (`cutoff = 2026-01-15`) passes with **0 changed predictions on/before cutoff (`leak=False`)** and **9,268–10,677 changed predictions after cutoff (`power_ok=True`)** on all four families (after fixing LightGBM OpenMP multi-thread non-determinism with `n_jobs=1, deterministic=True`).

2. **Model A (Close Predictor) — ALL FOUR FAMILIES FAIL/KILLED under the pre-registered Phase 1 bars.**
   - **Ship rule (GLM vs LightGBM):** LightGBM never clears `+0.0010` nats over the regularized GLM (`-0.000023` to `+0.000128` nats across the 4 families on Fold 2), so **GLM is the production candidate everywhere**.
   - **Close-prediction edge:** Predicting the closing consensus probability from the single-book opening snapshot + PIT outside features (NBA official injuries <= tip-30m, rest, form; NHL prior-game form + Nov 25 primary/secondary assist split) achieves statistically real gains over calibration-only on NBA Points (`+0.000029` nats, `z = +8.11`) and NBA Rebounds (`+0.000099` nats, `z = +6.73`), but the effect size is **5x–17x smaller** than the pre-registered **`+0.0005` nats vs calibration-only / `+0.0015` nats vs open** bar, and bet firing at a 1pp gap vs vig-inclusive opening odds is sparse (`0.14` to `2.73 plays/week`, all below the `>= 5 plays/week` floor).
   - **Pre-registered Hard Kills (reported cleanly per rule; no post-kill tuning):**
     - **NBA Points — KILLED:** Fails close log-loss bars (`+0.000397 < +0.0015` vs open; `+0.000029 < +0.0005` vs calib), fire rate (`1.01/wk < 5/wk`), and triggers the outcome-calibration slope kill (`3.800` vs `[0.75, 1.33]`, caused by close consensus shrinking noisy single-book openers toward 0.50; close-target calibration slope is `1.181`, ECE `0.0015`).
     - **NBA Rebounds — KILLED:** Fails close log-loss bars (`+0.000675 < +0.0015` vs open; `+0.000099 < +0.0005` vs calib), fire rate (`2.73/wk < 5/wk`), and triggers outcome ECE kill (`0.0183 > 0.015`, while close-target slope `0.987`, ECE `0.0036`). Note: `1pp` bet slice had positive realized CLV (`+8.25%` `[+4.46%, +12.04%]`, `n=92`) and ROI (`+30.78%`), but on only `2.73 plays/week`.
     - **NHL SOG — KILLED:** Fails close log-loss bars (`-0.000008` vs open; `+0.000024` vs calib), fire rate (`0.39/wk`), Lockbox `G = 7 < 8`, and triggers **negative mean CLV** (`-1.73%`, `n=14`).
     - **NHL Assists — KILLED:** Triggers **`z_vs_calib < 1.0`** (`-0.000093` nats, `z = -12.21`) and **negative mean CLV** (`-10.29%`, `n=5`).

3. **Decision / Next Step (per Argon RUL-20261127 "Evidence That Changes the Order"):**
   - Nothing live is touched (no pricer weights, no serving, no stakes).
   - Do **not** tune close predictors past these hard kills on NBA/NHL props. The verified Phase 1 assets (canonical manifest reader, parent-book dedup table, >99.3% deterministic player crosswalks, and PIT outside-feature joiners) are ready for Phase 2 or Argon's forward pivot (NCAAB Game Lines Head 1 + Empirical SGP/Combo Correlation Matrix).

---

## 1. Schema Answer on Opening Rows (Deliverable 1)

**Answer:** **YES** — the 24-column BettingPros props schema carries explicitly flagged opening rows (`is_open == True`, exact 1-to-1 match with `book_kind == 'open'`), populated across all eras (2021-10 through 2026-11). **However, `is_open` holds only a single opening book per `(event_id, player_id, market)`** (the BettingPros API `selection.opening_line` field attributed to whichever book opened first, with `is_main=None, is_best=None`), **not** a multi-book opening panel. Each `event_id` appears in exactly `1` daily parquet file (`dates_per_event == {1}` 100%), and `is_open == False` rows hold one closing snapshot per `(event_id, player_id, line, book_id, side)`. Because there is no multi-book opening panel, opening dispersion/depth across multiple openers does not exist in daily BettingPros files.

| Series | Span | Total Rows | Events | `is_open == (book_kind=='open')` | `dates/event` | `open` books/player | Close > +5m post-sched | Open `upd - sched` median (min) | Close `upd - sched` median (min) |
|---|---|---|---|---|---|---|---|---|---|
| `nba/props/points` | 2021-10-19 -> 2026-11-25 | 2,095,087 | 7,133 | `True` (100%) | `{1: 7133}` | `{1: 101454, 2: 8}` | 0.29% | -1,076.5 | -5.1 |
| `nba/props/rebounds` | 2021-10-19 -> 2026-11-25 | 2,049,857 | 7,093 | `True` (100%) | `{1: 7093}` | `{1: 102906, 2: 5}` | 0.29% | -1,083.7 | -6.3 |
| `nhl/props/shots` | 2022-10-07 -> 2026-11-25 | 1,759,181 | 5,970 | `True` (100%) | `{1: 5970}` | `{1: 87945}` | 2.73% | -1,207.9 | -1.9 |
| `nhl/props/assists` | 2022-10-07 -> 2026-11-25 | 1,520,631 | 5,961 | `True` (100%) | `{1: 5961}` | `{1: 96426, 2: 15}` | 3.46% | -1,198.9 | +0.4 |

*(Source: `docs/analysis/modeling_build1/schema_audit.json`. Note: ~3.1% of NBA Points `open` rows carry DFS `book_id`s such as Underdog when a DFS app posted the earliest line; `close` rows in 2025-26 cluster tightly around `+0.4` to `+3.6` minutes post-scheduled tip/puck-drop, cleanly retained by the 5-minute pregame grace cap while clipping the 0.3%–3.5% late tail.)*

---

## 2. Parent-Book Deduplication Table (Deliverable 2)

Computed over all non-open, non-consensus closing quotes across the four series (`min_shared >= 100` quotes on shared `(event_id, player_id, market, side)`), checking both pooled and single-era identical `(line, odds)` rates (`> 0.90` collapse rule):

| Pair (`book_id_a` / `book_id_b`) | `n_shared` | Pooled Identical `(line, price)` | Pooled Identical `line` | Max Single-Era `(line, price)` (Era) | Action |
|---|---:|---:|---:|---:|---|
| **BetMGM (19) <-> PartyCasino (27)** | 584,444 | **97.63%** | 99.48% | **99.47%** (`2022-23`) | **COLLAPSED -> `parent_book_id=19` (BetMGM)** |
| **BetRivers (18) <-> SugarHouse (15)** | 344,019 | **94.27%** | 99.29% | **98.89%** (`2021-22`) | **COLLAPSED -> `parent_book_id=18` (BetRivers)** |
| PartyCasino (27) <-> Hard Rock (49) (next highest) | 217,400 | 44.54% | 91.92% | 48.81% (`2024-25`) | Independent |
| BetMGM (19) <-> Hard Rock (49) | 217,554 | 44.47% | 91.89% | 48.58% (`2024-25`) | Independent |

**Active Reference Parent Books (14 independent parents across 16 reference `book_id`s):** FanDuel (10), DraftKings (12), Caesars (13), Fanatics (14), BetRivers (18, incl. SugarHouse 15), BetMGM (19, incl. PartyCasino 27), bet365 (24), theScore Bet (33), ProphetX (38, exchange/sharp), Fliff (39), Hard Rock (49), Novig (60, exchange/sharp), Polymarket (73, exchange), Polymarket US (75, exchange).  
**Excluded from reference consensus/depth:** Kalshi (`book_id=68`), DFS pick'em (`Underdog 36`, `PrizePicks 37`, `Betr 45`, `Sleeper 63`), `Consensus (0)`, `open`.  
*(Source: `docs/analysis/modeling_build1/parent_book_dedup.csv`, `parent_book_dedup_pairs.csv`.)*

---

## 3. Player Crosswalks & 95% Coverage Bar (Deliverable 3)

Built deterministically using `date` (`±1` day alignment) + canonical `(away, home)` event teams (`PHO->PHX`, `NOR->NOP`, `UTH->UTA` for NBA; `LA/NJ/SJ/TB` and dated `ARI/UTA` for NHL) + `mlb_core.data.player_names.PlayerResolver` within event rosters, enforcing strict 1-to-1 mapping and failing closed on any ambiguity or collision (e.g., Vancouver's two Elias Petterssons `8480012` / `8483678` on `bp_player_id=18072`; Herb Jones / Ron Harper Jr. duplicate BettingPros IDs).

| Family | Native ID Space | Main-Line Offers | Game Matched | Crosswalked (1-to-1) | Joint Coverage | Boxscore (incl. DNP) | Played Outcomes | 95% Bar |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `nba/props/points` | ESPN `athlete_id` | 98,319 | 98,319 (100.00%) | 97,996 | **99.67%** | 95,413 | 93,832 | **PASS** |
| `nba/props/rebounds` | ESPN `athlete_id` | 100,799 | 100,799 (100.00%) | 100,472 | **99.68%** | 97,893 | 96,320 | **PASS** |
| `nhl/props/shots` | NHL `player_id` | 86,579 | 86,579 (100.00%) | 86,059 | **99.40%** | 84,519 | 84,518 | **PASS** |
| `nhl/props/assists` | NHL `player_id` | 94,660 | 94,660 (100.00%) | 94,018 | **99.32%** | 92,669 | 92,669 | **PASS** |

*(Source: `docs/analysis/modeling_build1/crosswalk_coverage.json`, `crosswalk_nba.csv` [825 OK / 4 collision / 3 unresolved], `crosswalk_nhl.csv` [902 OK / 1 split / 4 unresolved].)*

---

## 4. Joined Datasets & PIT Outside Features (Deliverable 4)

All four datasets enforce: unconditional drop of BettingPros `team` on read, manifest exclusions, placeholder odds (`-5000 < odds < 10000`), two-way hold `<= 0.12`, 5-minute pregame grace cap, Shin de-vigged parent-book probabilities, DNP voiding, and exact-push separation (`actual == open_line` retained separately from binary `y_open`).

| Family | Paired Open-Close | Same-Line Rate | Crosswalk Joined | DNPs Voided | Pushes Excluded | Graded Non-Push | Eval Depth (`n_books>=4` + disp cap) | Primary PIT Outside Feature Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `nba/props/points` | 98,169 | 70.4% | 97,847 | 4,152 | 118 | **93,577** | 56,138 (F2: 18,407; F3: 1,000) | NBA official injuries `<= tip-30m`: **99.89%** |
| `nba/props/rebounds` | 100,596 | 85.3% | 100,270 | 4,140 | 325 | **95,805** | 64,369 (F2: 17,926; F3: 944) | NBA official injuries `<= tip-30m`: **99.91%** |
| `nhl/props/shots` | 85,305 | 93.8% | 84,809 | 1,496 | 683 | **82,630** | 65,631 (F2: 19,082; F3: 850) | Prior SOG/60 & opp SA/goalie: **99.97%** |
| `nhl/props/assists` | 94,195 | 97.1% | 93,558 | 1,325 | 1,684 | **90,549** | 51,585 (F2: 21,546; F3: 1,078) | Nov 25 primary/sec assist split: **97.0% / 98.7%** |

*(Source: `docs/analysis/modeling_build1/dataset_manifest.json`.)*

---

## 5. Walk-Forward Results — Fold 2 (2025-26 OOS) & Fold 3 (Nov 16–26 Lockbox)

### 5a. Fold 2 Primary OOS (`fit <= 2025-07-31`, `grade 2025-08-01..2026-07-31`, `eval_depth` only)

| Family | `n` (`G`) | Thin `n=3` Strata | Model | ΔLL vs Open (nats, `z`) | ΔLL vs Calib (nats, `z`) | Same-Line ΔLL vs Calib (`z`) | Close-Target Slope / ECE | Outcome Slope / ECE |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| **NBA Points** | 18,407 (212) | 871 | `open` | — | -0.000368 (-20.86) | -0.000309 (-14.68) | 0.415 / 0.0108 | 1.082 / 0.0062 |
| | | | `calib` | +0.000368 (+20.86) | — | — | 1.187 / 0.0016 | 3.098 / 0.0097 |
| | | | **`glm` (ship)** | **+0.000397 (+20.30)** | **+0.000029 (+8.11)** | -0.000004 (-1.95) | **1.181 / 0.0015** | **3.800 / 0.0137** |
| | | | `lgb` | +0.000374 (+18.86) | +0.000006 (+1.53) | -0.000012 (-4.57) | 1.174 / 0.0019 | 3.502 / 0.0128 |
| **NBA Rebounds** | 17,926 (212) | 857 | `open` | — | -0.000576 (-16.92) | -0.000633 (-15.57) | 0.704 / 0.0130 | 0.647 / 0.0215 |
| | | | `calib` | +0.000576 (+16.92) | — | — | 0.992 / 0.0020 | 0.911 / 0.0164 |
| | | | **`glm` (ship)** | **+0.000675 (+16.13)** | **+0.000099 (+6.73)** | +0.000028 (+2.57) | **0.987 / 0.0036** | **0.931 / 0.0183** |
| | | | `lgb` | +0.000667 (+17.99) | +0.000091 (+8.86) | +0.000058 (+8.10) | 0.992 / 0.0018 | 0.926 / 0.0163 |
| **NHL SOG** | 19,082 (211) | 298 | `open` | — | +0.000032 (+4.35) | +0.000027 (+3.92) | 0.978 / 0.0011 | 0.970 / 0.0060 |
| | | | `calib` | -0.000032 (-4.35) | — | — | 1.024 / 0.0039 | 1.016 / 0.0086 |
| | | | **`glm` (ship)** | **-0.000008 (-0.90)** | **+0.000024 (+2.60)** | +0.000012 (+1.45) | **1.011 / 0.0019** | **1.001 / 0.0066** |
| | | | `lgb` | +0.000026 (+6.71) | +0.000058 (+7.11) | +0.000052 (+7.14) | 0.992 / 0.0006 | 0.983 / 0.0047 |
| **NHL Assists** | 21,546 (211) | 347 | `open` | — | +0.000083 (+20.94) | +0.000086 (+23.00) | 0.998 / 0.0007 | 0.940 / 0.0056 |
| | | | `calib` | -0.000083 (-20.94) | — | — | 0.987 / 0.0059 | 0.930 / 0.0097 |
| | | | **`glm` (ship)** | **-0.000176 (-26.05)** | **-0.000093 (-12.21)** | -0.000094 (-13.78) | **0.970 / 0.0031** | **0.914 / 0.0067** |
| | | | `lgb` | -0.000048 (-9.80) | +0.000035 (+6.95) | +0.000032 (+6.80) | 0.985 / 0.0013 | 0.927 / 0.0061 |

**Ship-rule LightGBM minus GLM paired log-loss (Fold 2):** NBA Points `-0.000023` (`z=-7.34`), NBA Rebounds `-0.000009` (`z=-0.78`), NHL SOG `+0.000034` (`z=+5.12`), NHL Assists `+0.000128` (`z=+20.50`). All are far below `+0.0010` nats; GLM is selected everywhere.

### 5b. Fold 3 Untouched Lockbox (`fit <= 2026-11-15`, `grade 2026-11-16..2026-11-26`)

| Family | `n` (`G`) | Model | ΔLL vs Open (nats, `z`) | ΔLL vs Calib (nats, `z`) | Close-Target Slope / ECE | Outcome Slope / ECE | Lockbox Bar (`n>=200, G>=8`) |
|---|---:|---|---:|---:|---:|---:|---|
| **NBA Points** | 1,000 (10) | `glm` | +0.000396 (+9.03) | +0.000053 (+4.15) | 0.997 / 0.0037 | 2.713 / 0.0199 | Size OK; edge below bar |
| **NBA Rebounds** | 944 (10) | `glm` | +0.000609 (+5.04) | +0.000195 (+3.16) | 1.085 / 0.0066 | 1.463 / 0.0187 | Size OK; edge below bar |
| **NHL SOG** | 850 (7) | `glm` | +0.000613 (+2.59) | +0.000367 (+1.82) | 0.942 / 0.0175 | 1.177 / 0.0516 | **`G=7 < 8`** |
| **NHL Assists** | 1,078 (8) | `glm` | +0.000103 (+3.86) | +0.000123 (+3.82) | 0.980 / 0.0053 | 1.004 / 0.0136 | Size OK; edge below bar |

### 5c. Future-Garble Leakage Test (`cutoff = 2026-01-15`, Fold 2 OOS)

| Family | Checked `<= cutoff` | Changed `<= cutoff` | `leak` | Changed `> cutoff` (`power_ok`) |
|---|---:|---:|---|---:|
| `nba/props/points` | 8,477 | **0** | `False` | 9,824 (`True`) |
| `nba/props/rebounds` | 8,556 | **0** | `False` | 9,268 (`True`) |
| `nhl/props/shots` | 9,600 | **0** | `False` | 9,424 (`True`) |
| `nhl/props/assists` | 10,807 | **0** | `False` | 10,677 (`True`) |

*(Note: an initial run flagged 18 bit-level differences in `nba/props/rebounds` under `n_jobs=2` LightGBM; testing identical ungarbled runs proved OpenMP multi-thread reduction non-determinism, and `build_nba_pit_features` had 0 changed feature values `<= 2026-01-15`. Enforcing `n_jobs=1, deterministic=True` eliminated all 18 diffs.)*

---

## 6. Bet-Rule Grading (CLV & Outcome ROI) and Hard-Kill Verdicts (Deliverable 8)

Bet rule: take the side whose predicted close `p_hat` exceeds the available opening implied probability (`imp_open_side`) by at least `1pp` (`0.01`) or `2pp` (`0.02`). Confidence intervals are 95% Student-t clustered by game day (`G - 1` df). `EV CLV` = `(dec_open * p_close - 1) * 100`.

| Family (Fold 2, GLM) | Threshold | `n` (`G`) | Fire/Wk | Win Rate | Prob CLV (pp, 95% CI) | EV CLV (%, 95% CI) | Med-Close CLV% | Outcome ROI (%, 95% CI) | Control `calib` 1pp (`n`) | Final Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| **NBA Points** | **1pp** | 34 (32) | 1.01 | 44.1% | +2.67 [+1.46, +3.89] | +6.06% [+3.28, +8.84] | +11.01% (n=15) | -4.15% [-40.22, +31.92] | n=33, EV CLV +6.03%, ROI -7.55% | **KILLED** (`slope_out=3.800`; fails edge & fire bars) |
| | **2pp** | 8 (8) | 0.24 | 25.0% | +5.37 [+2.74, +8.01] | +12.76% [+6.05, +19.46] | +12.66% (n=2) | -43.62% [-130.90, +43.65] | — | |
| **NBA Rebounds** | **1pp** | 92 (63) | 2.73 | 53.3% | +2.87 [+1.46, +4.29] | +8.25% [+4.46, +12.04] | +12.00% (n=66) | +30.78% [+7.03, +54.53] | n=11, EV CLV +29.83%, ROI +108.64% | **KILLED** (`ece_out=0.0183 > 0.015`; fails edge & fire bars) |
| | **2pp** | 24 (20) | 0.71 | 58.3% | +1.76 [-1.52, +5.04] | +7.99% [-1.30, +17.27] | +9.54% (n=15) | +46.87% [-15.59, +109.34] | — | |
| **NHL SOG** | **1pp** | 14 (12) | 0.39 | 50.0% | -1.22 [-4.40, +1.96] | **-1.73%** [-7.84, +4.38] | +2.87% (n=13) | -14.58% [-67.57, +38.41] | n=0 | **KILLED** (negative mean CLV; fails edge, fire, lockbox `G=7`) |
| | **2pp** | 10 (10) | 0.28 | 50.0% | -0.40 [-4.67, +3.88] | -0.12% [-8.39, +8.14] | +3.84% (n=9) | -15.31% [-79.86, +49.25] | — | |
| **NHL Assists** | **1pp** | 5 (3) | 0.14 | 0.0% | -3.57 [-4.95, -2.19] | **-10.29%** [-15.92, -4.66] | -0.15% (n=5) | -100.00% [-100, -100] | n=0 | **KILLED** (`z_vs_calib=-12.21 < 1.0`, negative mean CLV) |
| | **2pp** | 0 (0) | 0.00 | — | — | — | — | — | — | |

*(Fold 3 lockbox bet rule: 0 bets at 1pp/2pp on NHL SOG and NHL Assists; 1 bet on NBA Points; 6 bets on NBA Rebounds `[4.2/wk, EV CLV +5.08% (-8.95, +19.10), ROI +54.17%]`.)*

---

## 7. Verification & Reproducibility

- **Test suite run in `~/workspace/mod04d-fix/ci-venv`:**
  - `pytest tests/test_modeling_build1.py tests/test_props_residual.py tests/test_nba_official_availability.py tests/test_bettingpros_loader.py tests/test_nhl_market_eval.py tests/test_nhl_props_history.py tests/test_nba_props_identity.py -q` -> **76 passed in 94.63s** (offline synthetic fixtures; zero GCS/network).
  - Re-ran `pytest tests/test_modeling_build1.py -q` after final `models.py` deterministic fix -> **4 passed in 2.45s**.
- **Independent re-run command (from repo root `~/workspace/mlb-betting-modeling`, at commit `e3c1aade49eacf4a7dbe165aa7fb0e5584075538`):**
  ```bash
  PYTHONPATH=. ~/workspace/mod04d-fix/ci-venv/bin/python -m modeling.build1.run_phase1
  ```
