# Kalshi Singles Price Study — Verdicts & Early Kill-Gate Readout (Nov 28, 2026)

**Status:** Census, Settlement/Conversion Audit, Retrospective Joins, and Forward Capture / Paper-Quoting Pipeline **COMPLETE** (read-only public API, paper only, zero orders).  
**Horizon / Sign-off Rule (Neon N4):** This Nov 28 readout is **preliminary** (census + pipeline verification + early kill checks). Forward capture is running continuously through **Dec 2, 2026** (`HARD_STOP_UTC = 2026-12-03T08:00:00Z`). Per Neon ruling `RUL-20261128-kalshi-singles-review` (N4), no route can be finalized or proposed for live shard-0 enablement until **(a)** the upstream 14-day NBA Rebounds `STACK+E` sportsbook shadow passes its validation gates AND **(b)** forward Kalshi paper quoting reaches `>= 10` slates or `>= 100` simulated fills across distinct games.

---

## 1. Plain-Language Executive Answer

1. **How does Kalshi price singles?**
   - **Kalshi tracks the sportsbook close closely in the pregame window—it does NOT sit on the sportsbook open.**
   - On live pregame `T-6h` to `T-15m` top-of-book snapshots (`Kalshi/probe/`, Nov 22–23), **`KXNBAREB` sat 88.6% of the way from sportsbook open to close** (`1.81c` MAE vs close vs `2.86c` vs open, `0.9584` correlation with concurrent sharp books). In the final pregame hour (`T-60m` to `T-15m`) across Nov 15–25 settled candlesticks (`n=343` exact-strike tickers), **`KXNBAREB` sat 92.7% of the way to close (`1.51c` MAE)**.
   - The same close-tracking holds across `KXNBA3PT` (live BBO median lag `0.858`, MAE `1.41c`; last hour `0.878`), `KXNBAAST` (last hour `0.909`), `KXNBABLK` (`1.031`), `KXNBASTL` (`0.830`), and NFL props (`KXNFLREC` `1.240`, `KXNFLPASSCOMP` `1.153`, `KXNFLPASSATT` `1.166`).
   - **Exception — `KXNHLSAVE` (OPS-20 Lane 2):** Kalshi saves books still sit closer to the sportsbook market (`2.14c` MAE on Nov 25 live BBO, `4.30c` last-hour candle MAE) than to our SavesMixture model (`4.70c` MAE), **but** taking vs `p_market` loses `-0.87c` to `-2.88c` EV after taker fees and resting two-sided/wide quotes bleed `-2.92c` CLV (`filled_clv_0c = -2.92c` on 8 fills across Nov 2–25).
2. **Can Taking earn on Kalshi singles?**
   - **NO — dead across every system in scope.** Kalshi's taker fee (`ceil(0.07 * C * P * (1-P))` = `1.75c` at 50c) plus the half-spread (`~1.0c`) completely consumes any residual open-to-close signal. Synchronized executable Taking EV vs sportsbook close is **strictly negative** across every family (`-1.48c` to `-2.11c` on `KXNBAREB`; `-1.82c` to `-2.39c` on `KXNBA3PT`; `-5.77c` on exact-strike `KXNBAPTS`; `-0.87c` to `-2.88c` on `KXNHLSAVE`).
3. **Can Passive Making (`spread >= 5c`, 1c inside touch) earn on Kalshi singles?**
   - **Two-sided spread capture (`Book B`) is ALREADY FAILING early kill checks (N2/N5):** On the first live Nov 28 pregame capture cycles (`2,376` book snapshots, `324` trades, `90.0s` polling interval), pessimistic touch-fills on two-sided spread capture bled across every series (`KXNBAREB -0.40c`, `KXNBAPTS -3.69c`, `KXNBASTL -4.07c`, `KXNBA3PT -0.38c`, `KXNHLSAVE -1.16c` before stress fees).
   - **Edge-only resting (`Book A`, `KXNBAREB` only candidate):**
     - **Good news:** Kalshi's `/series/KXNBAREB` metadata specifies `fee_type = "quadratic"` (**`0c` maker fee**, NOT `0.44c`!), and training-calibrated NegBin conversion (`r_cal = 16.0`) cuts off-strike conversion ECE from `1.95c` (`r=8.0`) down to `1.11c` (`-0.10c` to `-0.36c` pure step bias vs baseline, `0.00c` on the `49.2%` exact-strike matches).
     - **Hard capacity bottleneck (N5 warning):** Because `KXNBAREB` pregame spreads are tight (`2.0c` median on Nov 28 census; `1.0c` median in final hour), **only ~2.6%–4.8% of pregame `KXNBAREB` books have spreads `>= 5c`** (`78/1,628` snapshots on Nov 22–23; `6/342` exact-strike snapshots; `3–6/151` snapshots on Nov 28). Across 11 days of settled candlesticks (`343` exact-strike tickers), `wide >= 5c` edge-only resting got only **`5` trade-through fills** (`+5.47c` CLV at `0c` fee, `+4.47c` at `0.44c` stress), and in the Nov 22–23 live BBO probe `STACK+E` had **`0` model fires**.
     - **Verdict:** **Keep `nba/props/rebounds` (`KXNBAREB`, `Book A` edge-only) as the sole provisional study candidate** through the Dec 2 forward capture + 14-day sportsbook shadow, **with a likely CAPACITY / BBO-TRACKING KILL** unless Dec 2 forward capture + exact-match `STACK+E` fires demonstrate real positive markout and viable volume. **Every other system in scope is DEAD or NEEDS-NO-FURTHER-KALSHI-WORK.**

---

## 2. Fee Schedule, Settlement Rules & Threshold Conversion Audit (Amendment N3)

### 2.1 Official Kalshi Fee Schedule (Verified via Public API `GET /series/{ticker}`)
Kalshi's live `/series` API distinguishes two fee regimes across sports singles (and non-combo singles are **not** subject to KXMVE's `2x` combo maker multiplier):

| `fee_type` (Kalshi API) | Series in Scope | Taker Fee Formula | Actual Maker Fee | Maker Stress Test (N5) |
|---|---|---|---|---|
| `quadratic` (`M=1`) | **All player prop singles** (`KXNBAREB`, `KXNBAPTS`, `KXNBAAST`, `KXNBA3PT`, `KXNBABLK`, `KXNBASTL`, `KXNBAPRA`, `KXNHLSAVE`, `KXNHLGOAL/PTS/AST`, `KXNFL*` props except `KXNFLANYTD`), plus team totals & quarter/half totals | `ceil_cent(0.07 * C * P * (1-P))` (max `1.75c`/contract at `50c`) | **`0.00c`** (makers pay `$0` on `quadratic` series) | `0.44c`/contract at `50c` (`100`-lot `0.0175*P*(1-P)`); `1.00c` on `1`-lot (`ceil_cent`) |
| `quadratic_with_maker_fees` (`M=1`) | Game moneylines, spreads, totals (`KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`, `KXNHLGAME`, `KXNFLGAME`, `KXNFLSPREAD`, `KXNFLTOTAL`, `KXNCAAFGAME/SPREAD/TOTAL`, `KXNFLANYTD`) | `ceil_cent(0.07 * C * P * (1-P))` | `ceil_cent(0.0175 * C * P * (1-P))` (max `0.44c`/contract at `100`-lot; `1.00c` at `1`-lot) | Same as actual |

*Source: Kalshi `GET /series/{ticker}` (`fee_type`, `fee_multiplier=1`) queried Nov 28, 2026; Kalshi Fee Schedule (`kalshi.com/fee-schedule`, `quadratic` vs `quadratic_with_maker_fees`); `ev/maker_settlement.py`.*

### 2.2 DNP / 0-Minute Settlement Rule Audit (Verified from Kalshi `rules_secondary` & Settled `scalar` Markets)
- **NBA Player Props (`KXNBAREB`, `KXNBAPTS`, `KXNBAAST`, `KXNBA3PT`, `KXNBABLK`, `KXNBASTL`, `KXNBAPRA`):**
  - Verbatim `rules_secondary`: *"Note: If a player is inactive, or active but never takes the court, the market settles to a fair price. Once a player enters the game the market settles based on the player's [stat] recorded."*
  - **Empirical confirmation (live settled API check):** On `KXNBAREB` (`1,000` sampled settled markets), `24` resolved as `result: "scalar"` with `settlement_value_dollars` near pre-inactive market fair (e.g., `KXNBAREB-26NOV27GSWPOR-PORDLILLARD0-4` -> `scalar`, `settlement=0.5100`, `last_price=0.4800`; `KXNBAREB-26NOV27PHIIND-PHIDWADE45-8` -> `scalar`, `settlement=0.1400`, `last_price=0.1200`).
  - **Risk nuance:** Standard `KXNBAREB` does **not** settle DNPs to `$0.00`, **but** (a) a player who enters for 1 minute and exits injured settles to `$0.00` (whereas `*PROT` protected twins—which carry 6c–15c wide spreads and ~1%–3% of base volume—settle to pre-tip fair on first-half-only play), and (b) Questionable/Doubtful injury swings reprice teammates' books violently right around `T-30m` lineups. **Per N3, `forward_capture.py` / `paper_quoter.py` excludes all Out/Doubtful/Questionable players AND teammates on teams with Questionable/Doubtful/NOT_SUBMITTED designations (`106` players excluded on Nov 28 18:30 ET report).**
- **NHL Props (`KXNHLSAVE`, `KXNHLGOAL`, `KXNHLPTS`, `KXNHLAST`):**
  - Verbatim `rules_secondary`: *"If a player is active but never enters the game, the market settles to the last fair market price before game start. Once a player enters the game, the market settles based on the player's saves recorded."*
  - **Empirical confirmation:** `6` of `903` sampled `KXNHLSAVE` markets settled `scalar` (e.g., `KXNHLSAVE-26NOV15VANVGK-VANKLANKINEN32-27`: `last_price=0.0300` after backup news crashed the book, `settlement_value=0.4700` = pre-news fair price!). Starter-confirmation guarding is mandatory before quoting/taking `KXNHLSAVE`.
- **NFL Props (`KXNFL*`):** Settle to pre-kickoff fair market price if active without taking a snap; once the player takes at least one snap, settles on actual stats.

### 2.3 Main-Line-to-Integer-Threshold Conversion Audit (Fold 2 + 2026-27 NBA Box Scores)
Backtested across `20,849–24,689` non-DNP NBA games per family (`2025-08-01..2026-11-25`) using `joined_imp_nba_props_*.parquet` (`scripts/audit_settlement_and_conversion.py`):

| Family (`Kalshi`) | Ladder Step | `n_eval` | Exact Strike Match (`d=0`) | Baseline Same-Strike Bias (`p_close - y`) | Repo Default Off-Strike `ECE` / Step Bias | Training-Calibrated (`<=2025-07-31`) Off-Strike `ECE` / Step Bias |
|---|---|---:|---:|---:|---|---|
| `rebounds` (`KXNBAREB`) | **2** (`2+,4+,...`) | 24,122 | **49.21%** | +1.33c (`ECE 1.78c`) | `NegBin r=8.0`: **ECE 1.95c** (`up +3.14c`, `dn -0.83c`) | **`r_cal=16.0`: ECE 1.11c** (`up +1.23c`, `dn +0.97c`; pure conv bias `-0.10c`/`-0.36c`) |
| `assists` (`KXNBAAST`) | **2** (`2+,4+,...`) | 21,917 | 53.72% | +0.96c (`ECE 1.41c`) | `NegBin r=8.0`: ECE 1.81c (`up +2.51c`, `dn -0.71c`) | `r_cal=25.0`: ECE 1.04c (`up +0.21c`, `dn +1.65c`) |
| `threes` (`KXNBA3PT`) | **1** (`1+,2+,...`) | 20,849 | **100.0%** | +1.71c (`ECE 1.72c`) | `NegBin r=8.0`: ECE 1.52c (`up +1.68c`, `dn +1.31c`) | `r_cal=12.0`: ECE 1.52c (`up +0.98c`, `dn +2.00c`) |
| `blocks` (`KXNBABLK`) | **1** (`1+,2+,...`) | 21,175 | **100.0%** | +0.95c (`ECE 1.10c`) | `NegBin r=8.0`: ECE 0.88c (`up +0.32c`, `dn +2.95c`) | `r_cal=10.0`: ECE 0.85c (`up +0.14c`, `dn +3.34c`) |
| `steals` (`KXNBASTL`) | **1** (`1+,2+,...`) | 21,661 | **100.0%** | +2.69c (`ECE 2.76c`) | `NegBin r=8.0`: ECE 2.03c (`up +2.36c`, `dn +0.38c`) | `Poisson`: ECE 1.61c (`up +0.60c`, `dn +2.42c`) |
| `points` (`KXNBAPTS`) | **5** (`5+,10+,...`) | 24,689 | **20.05%** | +1.89c (`ECE 2.33c`) | `Normal CV=0.33`: **ECE 7.95c** (`up -7.90c`, `dn +7.80c`) | No single-anchor `r_cal` — **lone-anchor Normal conversion fails catastrophically** |
| `pra` (`KXNBAPRA`) | **5** (`10+,15+,...`) | 23,234 | **20.24%** | +0.94c (`ECE 2.29c`) | `Normal CV=0.28`: **ECE 5.08c** (`up -4.39c`, `dn +5.31c`) | **Lone-anchor Normal conversion fails catastrophically** |

**Key Audit Takeaway:** Using `ev/prop_ladder.py`'s uncalibrated `r=8.0` on off-strike `KXNBAREB` adds `~1.8c` step-up bias (threatening N5's `~1.5c` budget). Recalibrating strictly pre-Fold-2 (`r_cal = 16.0`) eliminates that bias (`-0.10c` step-up, `-0.36c` step-down vs baseline), and restricting to exact-strike (`d=0`, `49.2%`) gives **0.00c** conversion error. Conversely, `points` and `pra` suffer `5.1c–8.0c` off-strike conversion error under lone-anchor Normal conversion—which directly produced the fake `+4c` off-strike edge on `KXNBAPTS` in our live BBO join (while exact-strike `KXNBAPTS` was `-5.77c`).

---

## 3. Complete Census & Retrospective Join Verdicts by System

### 3.1 NBA Close Predictors (All 10 Sweep-Tested Prop Families + NBA Games)

| System | Kalshi Series | Upstream Gate (`Build 1`) | Live Open Census (Nov 28: mkts / ev / 2s% / med spr / vol) | 7d Settled Vol | Price Relationship (Lag Ratio [N1 desc.] & Mid MAE vs Close) | Executable Take EV vs Close (Live BBO / Candlesticks) | Wide (`>=5c`) Make EV (0c / 0.44c stress) | Verdict & Recommendation |
|---|---|---|---|---:|---|---|---|---|
| **`nba/props/rebounds` (`STACK+E` / `BASE`)** | `KXNBAREB` (`quadratic`, **0c maker fee**) | **PASS** (Stage 2 shadow; Fold 2 `STACK+E`: `204` bets, `+5.54%` EV, `+28.04%` ROI) | **273 / 5 ev / 91.6% / 2.0c** / 312k | 8.39M (2,747 mkts) | **Mirrors close late:** Live BBO lag `0.886` (`1.81c` MAE); last-hour candle lag `0.927` (`1.51c` MAE) | **DEAD for taking:** `-2.11c` (`d=0` live BBO), `-2.33c` (last candle) | Candlesticks (`d=0`): `+5.47c` / `+4.47c` on **only 5 fills** in 11d (`1.5%`–`4.8%` wide `>=5c`); Live Nov 28 `Book B`: `-0.40c` (1 pess fill) | **PROVISIONAL CANDIDATE (`Book A` edge-only) pending Dec 2 + 14d shadow; HIGH KILL RISK on thin >=5c capacity** |
| `nba/props/points` | `KXNBAPTS` (`quadratic`) | FAIL (`+5.16%` EV, `-3.39%` ROI, 36 bets) | 251 / 5 ev / 92.4% / 2.0c / 657k | 24.30M | Tracks close late (`0.756` live lag; `0.638` last-hr candle; `3.83c` MAE) | **DEAD:** `-5.77c` (`d=0` live BBO), `-5.73c` (`d=0` candles) | Candlesticks `d=0`: `-2.40c` / `-3.40c` (`-5.39c` realized); Live `Book B`: `-3.69c` | **DEAD** (upstream FAIL + negative BBO/make + 7.95c conv error) |
| `nba/props/assists` (`PLUS_D`) | `KXNBAAST` (`quadratic`) | FAIL (`+6.37%` EV, `-18.89%` ROI, 56 bets) | 221 / 5 ev / 88.2% / 2.0c / 474k | 6.89M | Mirrors close (`0.909` last-hr lag, `1.59c` MAE) | **DEAD:** `-1.94c` (`-5.65c` realized) | Candlesticks `d=0`: `+2.78c` / `+1.78c` (`-13.46c` realized, 13 fills) | **DEAD** (upstream L2/L4/L6 FAIL + negative realized) |
| `nba/props/threes` (`PLUS_B`) | `KXNBA3PT` (`quadratic`) | FAIL (`4` bets, `-1.92%` ROI) | 294 / 5 ev / 86.1% / 2.0c / 197k | 7.61M | Mirrors close (`0.858` live lag `1.41c` MAE; `0.878` last-hr `1.31c`) | **DEAD:** `-2.39c` (`d=0` live BBO), `-1.87c` (candles) | Candlesticks `d=0`: `+2.15c` / `+1.15c`; Live `Book B`: `-0.38c` | **DEAD** (upstream FAIL + Kalshi sits on close) |
| `nba/props/blocks` (`PLUS_B`) | `KXNBABLK` (`quadratic`) | FAIL (`0` Fold 2 bets) | 43 / 5 ev / 97.7% / **7.0c** / 15.9k | 312k | Mirrors close (`0.865` all-hr, `1.031` last-hr, `1.58c` MAE) | **DEAD:** `-2.90c` (`d=0` candles) | Candlesticks `d=0`: `+2.32c` / `+1.32c` (`-5.75c` realized) | **DEAD** (upstream 0-bet FAIL + negative realized) |
| `nba/props/steals` (`PLUS_B`) | `KXNBASTL` (`quadratic`) | FAIL (`0` Fold 2 bets on `PLUS_B`, `2` on `BASE`) | 102 / 5 ev / 97.1% / **8.0c** / 13.1k | 649k | Tracks close (`0.830` last-hr lag, `1.50c` MAE) | **DEAD:** `-3.30c` (`-7.66c` realized) | Candlesticks `d=0`: `+2.56c`; Live `Book B`: **`-4.07c`** (9 pess fills) | **DEAD** (upstream FAIL + heavy live touch adverse selection) |
| `nba/props/points-assists-rebounds` | `KXNBAPRA` (`quadratic`) | FAIL (`0` Fold 2 bets) | 193 / 5 ev / 94.8% / 4.0c / 210k | 1.93M | Tracks close (`0.723` last-hr lag, `2.92c` MAE) | **DEAD:** `-3.35c` (`-4.01c` last-hr) | Candlesticks `d=0`: `+3.74c` (`-4.07c` realized) | **DEAD** (upstream FAIL + 5.08c conv error) |
| `nba/props/points-assists` | `KXNBAPA` | FAIL (`14` bets, `-6.79%` ROI) | **0 / 0** (empty) | **0** | N/A — market empty | N/A | N/A | **DEAD** (no market listed/active) |
| `nba/props/points-rebounds` | `KXNBAPR` | FAIL (`25` bets, `-22.80%` ROI) | **0 / 0** (empty) | **0** | N/A — market empty | N/A | N/A | **DEAD** (no market listed/active) |
| `nba/props/rebounds-assists` | `KXNBARA` | FAIL (`13` bets, `+15.77%` ROI) | **0 / 0** (empty) | **0** | N/A — market empty | N/A | N/A | **DEAD** (no market listed/active) |
| `nba/props/*[prot]` twins | `KXNBAREBPROT`, etc. | — | 218–292 / 5 ev / 63–77% / 6–15c / 8k–36k | 98k–482k | ~1–3% of base volume; wide thin books | Unviable | Unviable | **DEAD** (thin auxiliary protected books) |
| `nba/games/*` (ML, Spread, Total) | `KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL` (`quadratic_with_maker_fees`) | All **FAIL** in sweep | 62–268 / 1.0–2.0c med spr / 0%–3.3% `>=5c` | 42.9M–371M | Institutional tight 1c books (0% `>=5c` on ML) | Negative (`1.75c` taker + spread) | Dead (`0.44c` maker fee + 1c spread) | **DEAD** (upstream FAIL + 1c institutional books) |

### 3.2 Served MOD-02 Outcome-Model Blend
- **Coverage & Weights:** Only 5 of 10 NBA prop families have nonzero `MOD-02` blend weights (`rebounds` `c=0.14`, `threes` `c=0.07`, `points` `c=0.06`, `pra` `c=0.06`, `blocks` `c=0.03`). Five families (`assists`, `pr`, `pa`, `ra`, `steals`) have `c=0.00`. In `mod02-refit-results.json`, only `nhl:sog`, `nba:blocks`, and `nhl:points[trained_v1]` passed refit gates; `nba:rebounds` and `nba:threes` failed refit calibration (`FAIL`).
- **Live BBO Retrospective Join (`Autopilot/shadow_ledger/latest.jsonl.gz` overlapped with `Kalshi/probe/`, Nov 22–23):**
  - `MOD-02 nba:rebounds` (`n=421` pregame snaps, `143` tickers): **`0` takes `>= 0.5c`** (both `take_0.5c` and `take_1.0c` = `0`).
  - `MOD-02 nba:threes` (`n=630` pregame snaps, `213` tickers): **`0` takes `>= 0.5c`**.
  - Why: With `c in [0.03, 0.14]`, `p_outcome_blend` stays within `0.14 * (p_model - p_open)` of the sportsbook line—literally unable to clear Kalshi's ~1.75c taker fee + spread, and in Build 1 `Change C` produced `0–1` conjunction fires across all 10 families.
- **MOD-02 NHL families:** `nhl:sog` (`PASS`) has **no Kalshi series** (verified across full 4,331-series Sports catalog). `nhl:points[trained_v1]` (`KXNHLPTS`, 576 open, 2.0c spread) and `nhl:assists[trained_v1]` (`KXNHLAST`, `FAIL` in MOD-02 and `KILLED` in sweep) sit on tight 2–3c books.
- **MOD-02 Verdict:** **DEAD for Kalshi singles.**

### 3.3 NHL Saves Outcome Model (OPS-20 Lane 2 — `KXNHLSAVE`)
- **Census:** `KXNHLSAVE` (`quadratic`, **0c maker fee**) lists single binary strikes per starting goalie on game day (`26` open across `13` events on Nov 28, `92.3%` two-sided, `3.0c` median spread, `10.3k` open vol; `106` settled over 7d, `71.9k` vol). Twin `KXNHLSAVES` is dormant (`0`/`0`).
- **Retrospective Join (`ops20-wf-bank` Nov 2–25, `n=410` rows -> `238` matched `KXNHLSAVE` markets + `Kalshi/probe_saves/` Nov 25 live BBO):**
  - **Live BBO (Nov 25, `44` exact-line pregame snaps, `6` goalies):** Kalshi mid vs `p_market` MAE = `2.14c` vs `p_model` MAE = `4.70c`. **Taking (`take_1.0c`) = `-0.87c` EV vs `p_market` (`-25.7c` realized)**. Only `2/44` snaps had spread `>= 5c`.
  - **Settled Candlesticks (Nov 2–25, `41` tickers with pregame candles / `131` hourly candles):** Descriptive lag ratio `1.882` (Kalshi moves independently/wildly around starter news, `4.86c` MAE vs `p_market`), **Taking (`take_1.0c`) = `-2.88c` EV vs `p_market`**, **Wide `>=5c` Making = `-2.92c` CLV on `8` trade-through fills (`-3.50c` realized)**!
  - **Live Nov 28 Paper Quoting (`Book B`):** `4` pessimistic fills, **`-1.16c` markout** (`-1.59c` at 0.44c stress).
- **Verdict:** **DEAD for passive making & taking under current model/spreads** (fails N5 markout kill gate both historically `-2.92c` and live `-1.16c`, plus starter-news adverse selection and scalar-settlement spikes like `VANKLANKINEN32-27`). Revisit only if starter-confirmed large dislocations (`>= 8–10pp`) are tested as a gated taker, not a passive maker.

### 3.4 NFL Prop Close Predictors (9 Sweep-Tested + `KXNFLRRYDS` + NFL Games)
- **Census:** **ALL 9** sweep-tested NFL prop families + `KXNFLRRYDS` **EXIST AND ARE LIQUID** on Kalshi (`KXNFLPASSYDS`, `KXNFLPASSATT`, `KXNFLPASSCOMP`, `KXNFLPASSTDS`, `KXNFLPASSINT`, `KXNFLRECYDS`, `KXNFLREC`, `KXNFLRSHATT`, `KXNFLRSHYDS`, `KXNFLRRYDS`): `89%–100%` two-sided, **`2.0c–3.0c` median spreads**, up to `18.9M` 7d settled volume (`KXNFLRECYDS`).
- **Upstream Model Status:** **ALL 9 FAILED** Build 1 (`0/9` passed, even after the Nov 28 `nflverse` injury rerun—`nflverse` dropped `date_modified` in 2025–2026 so 2025–26 injury coverage is `0.0%`, and `n_eval = 136–2,643` falls far short of Layer 7's `10,000` floor).
- **Retrospective Settled Candlesticks (Nov 16–26):** On discrete exact-matched props, Kalshi sits on or past the sportsbook close (`KXNFLREC`: `21` tickers, lag `1.240`, `mid_vs_close_mae = 2.18c`; `KXNFLPASSCOMP`: lag `1.153`, `0.36c` MAE; `KXNFLPASSATT`: lag `1.166`, `0.92c` MAE).
- **Verdict:** **DEAD** (no passing upstream alpha model + tight `2–3c` close-tracking books).

### 3.5 Other Discovered Systems
- **`bayesratings` Witness Feed (`KXNBAGAME`, `KXNHLGAME`, `KXNFLGAME`):** Passive game-line witness (`408` rows in `witness.db` Nov 27–Dec 10). Kalshi game lines run **1c–3c spreads** (`0.0%` `>=5c` on `KXNBAGAME`) with **`quadratic_with_maker_fees`** (`0.44c` maker fee). **DEAD** for Kalshi singles quoting.
- **NBA Turnovers (`MOD-04` probe) & NHL SOG (`AUT-01`/`MOD-02`):** **NO Kalshi series exists** (`0` markets).
- **College / WNBA (`KXNCAAFGAME/SPREAD/TOTAL`, `KXNCAABGAME`, `KXWNBAGAME`):** All NCAAF/NCAAB/WNBA sweep models **FAILED** Build 1; WNBA is off-season (`0` open); NCAAB has `0` prop series and `0` open `KXNCAABGAME` markets in this query. **DEAD**.

---

## 4. Neon Kill-Gate Scorecard (Amendment N5) & Live Forward Capture Verification

| N5 Kill Gate | Threshold | Current Status (Nov 28, 2026) |
|---|---|---|
| **1. Mean paper markout** | `< +0.5c` net vs sharp close = KILL (`< +1.5c` = presumptive kill) | **TRIGGERED on `Book B` (two-sided)** across all active series (`-0.38c` to `-4.07c` live Nov 28; `-2.92c` historical `KXNHLSAVE`). **`Book A` (`KXNBAREB` edge-only):** `0` fills in first 3 cycles (`2` quotes) — accumulating through Dec 2. |
| **2. Synchronized BBO lead/lag** | Kalshi tracking or leading sharps kills open-to-close edge | **NEAR-KILL / WARNING:** `KXNBAREB` live BBO tracks **`88.6%`** (`0.9584` corr vs sharp) and **`92.7%`** in the final hour (`1.51c` MAE vs close). Only wide/stale dislocations (`>=5c` spread) remain un-tracked. |
| **3. Conversion error + DNP risk** | Consuming `> ~1.5c` of `~2.3c` net edge budget | **MITIGATED for `KXNBAREB` ONLY:** `0c` actual maker fee saves `+0.44c`; `r_cal=16.0` cuts off-strike conversion ECE to `1.11c` (`-0.10c`/`-0.36c` bias); `d=0` (`49.2%`) has `0.00c` error; Q/D excluded (N3). **KILLS `KXNBAPTS` (`7.95c`) & `KXNBAPRA` (`5.08c`).** |
| **4. Census executable capacity** | Daily theoretical net EV too small to justify dedicated stack | **WARNING / PROBABLE KILL:** Only **`1.5%–4.8%`** of pregame `KXNBAREB` books have spreads `>= 5c` (`3–6` out of `151` books on Nov 28; `5` trade-through fills across 11 settled days). |
| **5. Upstream 14-day sportsbook shadow** | Shadow failing CLV gates kills Kalshi branch immediately | **PENDING (Day 1 starts tonight Nov 28 -> reads Dec 12, 2026 per N4).** |

### Forward Capture Poller & Paper Quoter Status (N6 Compliance)
- **Workspace & Scripts:** All study code and data live strictly in `~/workspace/beezy/kalshi-singles-study/`:
  - `scripts/run_census.py` -> `outputs/census_2026-11-28.json`
  - `scripts/audit_settlement_and_conversion.py` -> `outputs/settlement_conversion_audit.json`
  - `scripts/retrospective_live_bbo.py` -> `outputs/retrospective_live_bbo_join.json`
  - `scripts/retrospective_settled_candlesticks.py` -> `outputs/retrospective_settled_candlesticks.json`
  - `scripts/forward_capture.py` + `scripts/run_forward_daemon.sh` -> running detached (`setsid nohup` + `flock`), hard stop `2026-12-03T08:00:00Z`.
  - `scripts/paper_quoter.py` -> `outputs/paper_quoting_summary.json` & `outputs/paper_quotes_ledger.parquet`.
- **N6 Polling Limitation Explicitly Recorded:** Unauthenticated `wss://api.elections.kalshi.com/trade-api/ws/v2` returns `HTTP 401 token_authentication_failure`. Per the read-only public-API directive, `forward_capture.py` polls REST (`/markets`, `/markets/{ticker}/orderbook`, and `/markets/trades` for millisecond-timestamped trade sequencing) at **`poll_interval_sec = 90.0`**, which is stamped on every snapshot and fill grade as a stated cancel-latency limitation.
- **Verified Live Capture (first 3 cycles, Nov 28 23:46Z–23:50Z):** `2,376` book rows (`792` pregame tickers/cycle; `151` `KXNBAREB` books/cycle with `3–6` wide `>=5c`), `324` live trades, `259` concurrent BettingPros sharp player-lines (`Novig`/`ProphetX`/books), and `106` official NBA injury exclusions.

---

## 5. Next Steps Through Dec 2 & Dec 12 (No Live Enablement)
1. **Through Dec 2, 2026:** Keep `forward_capture.py` running (zero manual intervention needed until `HARD_STOP_UTC`); re-run `python3 scripts/paper_quoter.py` after each evening's slate settles to accumulate `KXNBAREB` `Book A` (`edge_only`) fills and realized markouts across Nov 28–Dec 2.
2. **Dec 2 Checkpoint (N4):** Review accumulated `Book A` vs `Book B` fill rates, markouts at `+5m/+15m/+60m/close`, and `>=5c` capacity. If `Book A` `KXNBAREB` fails N5 markout (`< +1.5c`) or capacity stays `< 10` fills across 5 slates, **kill the Kalshi singles branch outright** and focus exclusively on sportsbooks / Novig (`0c` maker fee) / RFQ combos.
3. **Dec 12 Gate (N4):** No live pilot proposal or shard-0 funding request may be submitted until the 14-day Rebounds `STACK+E` sportsbook shadow passes AND forward paper quoting clears `>= 10` slates or `>= 100` simulated fills.
