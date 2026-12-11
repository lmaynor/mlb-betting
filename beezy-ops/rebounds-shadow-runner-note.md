# NBA Rebounds STACK+E Stage 2 Paper Shadow — Runner Note

**Status:** Ready for Day 1 (Nov 28, 2026 slate; first graded report lands morning of Nov 29, 2026).  
**Mode:** Paper only. No orders, no stakes, no serving changes.  
**Spec:** [rebounds-shadow-spec-2026-11-28.md](file:///home/hatch/workspace/beezy/rebounds-shadow-spec-2026-11-28.md)  
**Grading standard:** Forward-shadow column of [RUL-20261128](file:///home/hatch/workspace/beezy/argon-rulings/RUL-20261128-close-prediction-grading-verbatim.md) (minimum read at day 14, Dec 12, 2026; early read only if cumulative fires pass 50).

---

## 1. Exact One-Day Command

Run from `/home/hatch/workspace/mlb-betting-modeling` after the previous day's BettingPros daily file (`Odds/bettingpros_nba/rebounds/{YYYY-MM-DD}.parquet`), hoopR boxscores (`NBA/hoopr/player_boxscores/player_box_2027.parquet`), and official injury reports (`NBA/injuries/official/{YYYY-MM-DD}/`) have landed in GCS:

```bash
cd /home/hatch/workspace/mlb-betting-modeling && \
/home/hatch/.build1-venv/bin/python -m modeling.build1.rebounds_shadow --date 2026-11-28
```

- Omitting `--date` defaults to yesterday (UTC).
- Add `--smoke` to run in isolated smoke mode (writes only under `~/workspace/beezy/rebounds-shadow/smoke/`, never touches the live shadow log).
- To mark a fire voided under the live unparsed-injury veto (kept in log with `grade_status=void_injury_veto`, never deleted), record the veto and re-run that day with `--no-refresh`:

```bash
cd /home/hatch/workspace/mlb-betting-modeling && \
/home/hatch/.build1-venv/bin/python -m modeling.build1.rebounds_shadow \
  --veto-fire-id 2026-11-28:EVENT_ID:PLAYER_ID:over \
  --veto-reason "post-open pre-tip injury report update" \
  --date 2026-11-28 --no-refresh
```

---

## 2. Log & Output Paths

### Live Shadow Outputs (Day 1 = `2026-11-28` onward)
- **Shadow root:** `/home/hatch/workspace/beezy/rebounds-shadow/`
- **Daily shadow log (one line per day, CSV & Markdown):**
  - `/home/hatch/workspace/beezy/rebounds-shadow/shadow_daily_log.csv`
  - `/home/hatch/workspace/beezy/rebounds-shadow/shadow_daily_log.md`
- **Per-fire CSVs (daily + cumulative):**
  - `/home/hatch/workspace/beezy/rebounds-shadow/fires/fires_{YYYY-MM-DD}.csv`
  - `/home/hatch/workspace/beezy/rebounds-shadow/fires_all.csv`
- **Cumulative RUL-20261128 7-layer forward-shadow grid (JSON):**
  - `/home/hatch/workspace/beezy/rebounds-shadow/cumulative_grade.json`
- **Plain-language chat summaries (for beezy side chat):**
  - `/home/hatch/workspace/beezy/rebounds-shadow/summaries/summary_{YYYY-MM-DD}.txt`
- **Daily evaluated panel parquets (for cumulative L1/L2/L3/L5/L6/A1 grid):**
  - `/home/hatch/workspace/beezy/rebounds-shadow/panels/panel_{YYYY-MM-DD}.parquet`
- **Persisted manual injury vetoes:**
  - `/home/hatch/workspace/beezy/rebounds-shadow/vetoes.csv`

### Frozen Model Artifact & Code
- **Runner module:** `/home/hatch/workspace/mlb-betting-modeling/modeling/build1/rebounds_shadow.py`
- **Frozen STACK+E artifact (no retuning during shadow):** `/home/hatch/workspace/mlb-betting-modeling/docs/analysis/modeling_build1/rebounds_shadow_model_20261128.json`
  - Rule: Change A (`W=15m` open peer consensus, `guard_tau=None`) + Change B (`min3_direct_1` pairing) + Change E (Over `>= 0.75pp`, Under `>= 2.00pp`, `8.00pp` ceiling, no book exclusions).
  - Hyperparameters frozen from commit `0301ba9`: `half_life=180.0`, `lam_main=30.0`, `lam_book=100.0`.
  - Fit cutoff: `fit_end_date=2026-11-25` (`n_train_fit=83,348`, `line_shift_beta=0.4586`), strictly prior to the `2026-11-27` smoke day and `2026-11-28` Day 1.
  - Fold 2 parity check (`--verify-fold2-parity`): exact match (`204` bets, `+5.5361%` EV-at-close, `+28.0375%` ROI).

---

## 3. Smoke Run Verification (`2026-11-27`, Marked `[SMOKE TEST]`)

Executed on the most recent complete banked NBA day (`2026-11-27`; `2026-11-26` was Thanksgiving with 0 games):

```bash
cd /home/hatch/workspace/mlb-betting-modeling && \
/home/hatch/.build1-venv/bin/python -m modeling.build1.rebounds_shadow --date 2026-11-27 --smoke
```

- **Smoke outputs (isolated under `smoke/`):**
  - Per-fire CSV: `/home/hatch/workspace/beezy/rebounds-shadow/smoke/fires/fires_2026-11-27.csv`
  - Daily log: `/home/hatch/workspace/beezy/rebounds-shadow/smoke/shadow_daily_log.csv` and `shadow_daily_log.md`
  - Cumulative grid: `/home/hatch/workspace/beezy/rebounds-shadow/smoke/cumulative_grade.json`
  - Summary: `/home/hatch/workspace/beezy/rebounds-shadow/smoke/summaries/summary_2026-11-27.txt`
- **Observed smoke result:**
  - `139` evaluated non-push depth-passing rows across 11 games (`81/139` pre-open injury covered, including day-prior reports from `2026-11-26`; `0` timestamp leaks on Audit A1).
  - `0` STACK+E fires on `2026-11-27` (median opening hold was `7.05%`, max predicted Over edge `+0.034pp`, max Under edge `+0.236pp`).
  - Global close accuracy on those 139 rows: `delta_ll_open = +0.000219`, `delta_ll_calib = +0.000322`.
- **Kalshi `KXNBAREB` mapping check:**
  - Read-only mapper checks `~/workspace/beezy/kalshi-singles-study/` forward capture first, then falls back to Kalshi public `KXNBAREB` market/candlestick API (`User-Agent: Beezy Research (beezy.fyi; research@beezy.fyi)`), reprices `p_glm` and `p_close_target` onto the nearest Kalshi integer threshold (`N-0.5`) via NegBin dispersion inversion (`phi_table`), and logs unmapped/unquoted markets honestly without forcing.
  - Confirmed end-to-end on a separate temporary `/tmp` run over `2026-11-23` (1 fire: Brice Sensabaugh OVER 3.5 -> mapped to `KXNBAREB-26NOV23UTALAL-UTABSENSABAUGH28-4`, `kalshi_result=yes`, `kalshi_quote_source=not_open_at_fire_time` since BettingPros opened at `21:25Z` before Kalshi opened at `22:01Z`; temp dir deleted afterwards).
