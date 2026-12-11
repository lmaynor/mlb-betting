# Argon ruling VERBATIM, round 2: PRD-04 officials scope
# Ruling ID: RUL-20261115-prd04-officials-scope-R2
# Consulted: Nov 15, 2026 (chat https://gemini.google.com/app/bec65ad5984be73c, notebook "Beezy fyi")
# Packet: ~/workspace/beezy/argon-packets/prd-04-round2-doctrine-evidence-2026-11-15.md
# Evidence annex: ~/workspace/beezy/prd-04-market-evidence-annex-2026-11-15.md
# Saved verbatim before any summary, per the reviewer-consultation rule.

## RUL-20261115-prd04-officials-scope-R2: Tiered Floors, Opener Attack, and Sharp-Reference Rebuild

**Ruling Summary (binding):** Replace Round 1's single `BEEZY_SCORE_FLOOR = 45` with a 3-tier evidence-gated configuration (`40 / 48 / BLOCKED`), **reverse** Round 1's admission of `nba:assists` (Tier 3 / Shadow-Only), **demote** CLV Bar 3 from `+1.00%` to `+0.25%` at 7 days (escalating to `+1.00%` at 30 days), **choose (b)** for the sharp reference (sharp-weighted median + fail-closed `sharp_agrees <= +2.5pp`), **add** a real `MAX_BLEND_EV = 0.100` cap, and **unify** blend tables onto `ev/daily_projections.py`'s Nov 10 live walk-forward table before Day 1 of the shadow week. The opener thesis is **not** accepted on faith — it is accepted as a 14-day stratified shadow experiment with a `c = 0` line-shopping control, with separate OPENER promotion bars.

### 1. Tiered Floors vs. Single Floor of 45

**Ruling: REPLACE Round 1's single floor of `45` with a 3-tier evidence-gated configuration (`40` / `48` / `BLOCKED`), and REVERSE Round 1's admission of `nba:assists` (move `nba:assists` to Tier 3 / Shadow-Only).** The code audit and per-market annex invalidate a single floor of `45` with the allowlist removed:

- **Why internal model-confidence tiers fail:** The Nov 5 confidence-gated evaluations showed that higher internal model-agreement bins do not improve ROI against closing lines, and large model-vs-market gaps (`12%+` edge) suffer severe adverse selection (`61.6%` claimed win rate vs. `49.9%` realized). Tiers must therefore be defined by out-of-sample walk-forward market-anchored evidence (`c`, `t`, engine parity, forward ROI/CI), not internal model confidence.
- **Why a single floor of `45` fails:** At `45`, `nba:assists` contributes 5 of the ~14 replay plays/week (`36%` of the card) despite having a `0.03` live weight, a 2025 walk-forward `c = +0.01` ("now noise"), `0.0%` Novig two-sided coverage, and a statistically significant `-18.8%` forward audit ROI (`n = 133`, 95% CI `[-36.6%, -3.0%]`). Simultaneously, `nhl:sog` contributes 5 plays/week on an unmeasured board engine ("NOT measured at all: NHL sog on the board engine"), while validated NBA markets (`rebounds`, `threes`, `points`) are starved to `4` final-state plays/week (`2 + 1 + 1`).

**Binding Tier Definitions and Floors (`ev/model_picks.py`):**

| Tier | Evidentiary Standard | Admitted Markets (Live Weight) | BEEZY_SCORE_FLOOR | Final-State Replay / Wk | Projected Intraday / Wk |
|---|---|---|---|---|---|
| Tier 1: Live-Board Validated | Walk-forward c >= 0.06 (t >= 3.0) on served engine; forward audit CI spans 0; Novig 2-sided coverage >= 45% | nba:rebounds (0.14), nba:threes (0.07), nba:points (0.06) | 40 | 7 (5 reb, 1 3pm, 1 pts) | ~18–25 |
| Tier 2: Engine-Mismatched / Regime-Dependent | Strong trained/pooled signal (c >= 0.25), but served board engine is unmeasured (sog) or season-regime-dependent (saves) | nhl:sog (0.30 prior, trained flag OFF), nhl:saves (0.15 prior, intraday-only + goalie_confirmed == True) | 48 (drops to 42 once NHL_TRAINED_PROPS=1 or board-engine walk-forward confirms c >= 0.15, t >= 2.5) | ~2–3 (sog at 48) + intraday saves | ~6–10 |
| Tier 3: Degraded / Unfitted (c ≈ 0) | c <= 0.03 on served engine, unfitted priors, 1-sided markets, or forward ROI 95% CI strictly < 0 | nba:assists (REVERSED: OUT), nba:pra (-26.5% ROI), nba:pr/pa/ra/steals/blocks, board-engine nhl:goals/assists/points, production nfl:* (c = 0), nfl:anytime_td | BLOCKED (shadow-only) | 0 | 0 |

Projected Combined Live Volume: ~24–35 intraday officials/week (inside the `[18, 45]` target band) with zero leakage from `-18.8%` assists, `-26.5%` PRA, or `c = 0` markets.

Tier 3 Re-Entry Bar: A Tier 3 market advances to Tier 2/1 only after achieving held-out walk-forward `c >= 0.10` (`t >= 2.5`) on the actual served engine against a sharp-weighted consensus, plus `n >= 100` shadow plays with mean CLV `>= +1.00%` and a 95% ROI CI that does not exclude 0 below `0.0%`.

### 2. "Stick to Our Price" vs. Forward Audit Reconciliation

**Ruling: REJECT raw `p_model` pricing and anomaly-chasing; KEEP `p_blend` shrinkage (`ev/daily_projections.py`) and EV/edge caps, and settle Luc's opener-attack thesis via a stratified shadow experiment with a `c = 0` line-shopping control.**

**Reconciliation of Both Facts:**

- **Where the forward audit is incomplete for openers:** The Nov 2 audit (`13 days`) graded hourly `:40 UTC` intraday first sightings against an unweighted retail-heavy median consensus. It does not measure whether `p_blend` at the OPENER (`market_age <= 45 min`, soft-book first post) beats the market.
- **Why raw "stick to our price and attack anomalies" loses:** Our prop models are residual adjustments (`c = 0.06` to `0.14` on validated NBA stats; `c = 0.00` to `0.01` on NFL and 2025 NBA assists), meaning 86% to 94% of the true fair price is the market consensus. Treating `p_model` as "our price" overweights model noise by `7x` to `16x`. Across every repo backtest (Nov 5 confidence evals, Nov 10 EDGE-gate shutdown, and NBA assists/PRA forward audit), no evidence supports uncapped model-vs-market betting. The `-18.8%` (`n = 133`, CI `[-36.6%, -3.0%]`) on assists and `-26.5%` (`n = 107`) on PRA cannot be rescued by clock timing alone without proving positive CLV at open.

**Binding Measurement That Settles It (14-Day Stratified Opener vs. Control Test):** Log `sighting_cohort = "OPENER"` (`market_age <= 45 min`) separately from `"INTRADAY"` (`> 45 min`) alongside a parallel `c = 0` Soft-Book Line-Shopping Control (flagging the best soft book whenever `best_book` beats leave-self-out consensus by `>= +3.0%` using market consensus only). Across `n >= 150` opener sightings and `>= 14` game dates, Luc's model-driven opener thesis is proven if and only if all three hold:

- **Opener CLV vs. Close:** Date-clustered mean price-ratio CLV against `T-15m` sharp/consensus close `>= +1.50%` (`t >= 2.0`).
- **Model Value-Add Over Line Shopping (ΔCLV_model):** Mean CLV of `p_blend` opener picks exceeds the `c = 0` line-shopping control on the same slate by `>= +0.50%` (`+50 bps`). (If the `c = 0` control matches `p_blend`, the edge is soft-book execution, not model pricing.)
- **Paired Log-Loss Gain:** Out-of-sample ΔLL(`p_blend`) − ΔLL(`p_cons,open`) < 0 against settled outcomes (date-clustered `p < 0.05`).

### 3. CLV in the Shadow Week

**Ruling: CLV SURVIVES as a mandatory Shadow Week Pass Bar (Bar 3)—NOT downgraded to reported-only—and is RECALIBRATED: lower the 7-day cutover bar from `+1.0%` to `+0.25%` (`n >= 20`) with a `-0.50%` per-market floor, escalating to `+1.00%` at 30 days (`n >= 100`). (Explicit adjustment to Round 1 Bar 3.)**

**Why CLV Stays a Pass Bar:** Luc's own hypothesis—"we probably will get CLV anyways because we attacked a bad line that they ran"—is testable only via CLV. With a projected live card of only `n ≈ 24–35` plays, 1 standard deviation of realized ROI is `~20 percentage points`, making weekly ROI useless. Post-hoc price-ratio CLV (`(dec_entry / dec_close) - 1`) against the `T-15m` sharp/consensus close directly measures whether the market moved toward our locked prices or ran us over.

**Binding Bar 3 Thresholds:**

- **7-Day Shadow Cutover Bar (`n >= 20` settled shadow plays):** Pooled mean price-ratio CLV `>= +0.25%` (`+25 bps`) (lowered from Round 1's `+1.0%` to avoid false-failing a valid rollout on 25-bet weekly variance), AND every individual admitted market with `n >= 8` settled shadow plays must post mean CLV `>= -0.50%`. Any single market below `-0.50%` is held out at Day 8 cutover while passing markets ship.
- **30-Day Live Sustaining Bar (`n >= 100` settled plays):** Pooled mean CLV must reach `>= +1.00%` (`+100 bps`) with date-clustered `t >= 1.65`; failure automatically tightens that tier's `BEEZY_SCORE_FLOOR` by `+5` points (`40 -> 45`, `48 -> 53`).

### 4. Sharp Reference Consensus and Kalshi Inclusion

**Ruling: CHOOSE (b) — upgrade `p_cons` from unweighted median to a sharp-weighted median while keeping multi-book consensus coverage, and make `sharp_agrees` FAIL-CLOSED with a tight probability tolerance (`<= +2.5pp`). Exclude Kalshi from `p_cons` and `SHARP_BOOKS`. (Explicit upgrade to Round 1's sharp check.)**

**Why (a) and (c) Are Rejected:**

- **(a) Sharp-only consensus (`{pinnacle, novig, prophetx}`):** Every walk-forward blend weight in `ev/daily_projections.py` was fit against a multi-book median consensus, not a sharp-only denominator. Switching `p_cons` to sharp-only invalidates all fitted `c` weights and wipes out `20%` (`nhl:sog`) to `53%` (`nba:points`) of the board where Novig/Pinnacle lack two-sided coverage.
- **(c) Change nothing:** Leaves a fail-open check with a loose 1-point tolerance where DraftKings/FanDuel retail prices can pass as `+EV` against sharp books.

**Binding Parameters for Choice (b):**

- **SHARP_BOOKS Set:** `{"pinnacle", "novig", "prophetx"}` (DraftKings and FanDuel strictly excluded).
- **Sharp-Weighted Median Consensus (`p_cons`):** Keep `n_books >= 4` (`>= 3` at open) and `disp <= 0.06`, but replace unweighted median with weighted median:
  - Weight `2.0`: `SHARP_BOOKS` with a two-sided quote and two-way hold `<= 0.065` (`6.5%`).
  - Weight `1.0`: Primary US regulated retail (`draftkings`, `fanduel`, `betmgm`, `caesars`, `espnbet`, `betrivers`).
  - Weight `0.5`: Secondary/soft retail books (DFS/offshore remain `0.0` / excluded).
- **Tightened Sharp Agreement (`sharp_agrees`):** Replace the unvalidated 1-point tolerance with exact-line (`line_diff == 0`) probability comparison against the sharpest available two-sided reference (`p_sharp_ref`, priority: Pinnacle > lowest-hold Novig/ProphetX with hold `<= 0.065` and `age_sec <= 1800` intraday / `<= 900` opener):
  - `p_blend - p_sharp_ref <= 0.025` (`+2.5pp`) (blocks locks where our blended fair exceeds sharp fair by more than 2.5pp), AND
  - `p_sharp_ref * dec_best >= 1.005` (our locked book price must offer at least `+0.5%` positive EV against sharp fair itself).
- **Fail-Closed Rule:** `sharp_agrees` is FAIL-CLOSED (`no sharp quote -> False`) for all `INTRADAY` plays and whenever `n_sharp >= 1` at open. Only `OPENER` plays (`market_age <= 45 min`) with `n_sharp == 0` may bypass if `n_books >= 3` and `disp <= 0.045`, tagged `OPENER_UNCONFIRMED_SHARP`. Validate the filter during the 7-day shadow week by requiring `sharp_agrees == True` rows to outperform `sharp_missing` rows by `>= +0.50%` CLV.
- **Kalshi Ruling:** Keep Kalshi OUT of `p_cons` and `SHARP_BOOKS`. Kalshi prop order books sit on wide spreads/1c tick floors with thin depth, reflect retail flow bias (`0.035–0.07 * P * (1 - P)`), and were absent from all walk-forward `c` fits. Use Kalshi strictly as a downstream execution/price-comparison venue.

### 5. Opener Attack Design (~11pm–12am CT vs. Actual League Posting Windows)

**Ruling: Replace the single `:40 UTC` hourly loop with league-specific 10-minute opener polling windows (`22:30–01:30 CT` overnight NBA + `09:00–13:00 CT` daytime NBA/NHL + NFL Wed/Sun drops), tighten opener dispersion to `0.045` at `n_books = 3`, lock per cohort, and gate `OPENER` promotion on a separate shadow bar.**

**Corrected Opener Windows (11pm–12am CT Captures NBA Overnight Openers Only):**

- **NBA Wave 1 (Overnight Openers):** `22:30–01:30 CT` (`04:30–07:30 UTC`) — polls every 10 minutes.
- **NBA Wave 2 & NHL Morning Openers:** `09:00–13:00 CT` (`15:00–19:00 UTC`) — polls every 10 minutes (NHL skater/goalie props do not post at 11pm CT; they drop after morning skates / goalie confirmations.)
- **NFL Openers:** Wednesday `12:00–16:00 CT` and Sunday `07:30–10:00 CT` — polls every 10 minutes (when NFL hierarchical rows are active).
- **Intraday Baseline:** `:40 UTC` hourly outside opener windows.
- **Payload Freshness Gate:** `<= 900s` (`15 min`) inside opener windows; `<= 1800s` (`30 min`) intraday (tightened from `45 min`).

**Opener-Window Gate Parameters (`lock_cohort = "OPENER"`):**

- **Cohort Definition:** `market_age <= 45 min` since the prop's first `>= 3`-book sighting, with `mins_to_start >= 180` (`>= 600` for overnight NBA locks).
- **Eligible Markets:** Tier 1 (`nba:rebounds`, `nba:threes`, `nba:points`) and Tier 2 (`nhl:sog`, `nhl:saves` with `goalie_confirmed == True`) only.
- **Minimum Book Count:** `n_books >= 3` two-sided books (relaxed from `4` intraday to catch early openers; `n_books <= 2` is strictly blocked).
- **Cross-Book Dispersion:** `disp <= 0.045` (`4.5pp`) when `n_books == 3`; `disp <= 0.060` (`6.0pp`) when `n_books >= 4`.
- **Unconfirmed-Sharp Buffer (`n_sharp == 0` at open):** Require `market_ev >= 0.035` (`3.5%`, vs. `3.0%` intraday) and `blend_ev >= 0.030` (`3.0%`, vs. `2.5%` intraday).
- **Lineup/Injury Guard:** Block opener lock if the player carries `QUESTIONABLE`, `DOUBTFUL`, or `GTD` on the latest injury report, or if the player's team finished a back-to-back game `< 60 min` prior.

**First-Sighting Locking Change:** Store `lock_cohort` (`"OPENER"` or `"INTRADAY"`), `n_books_at_lock`, `disp_at_lock`, `sharp_status_at_lock`, and `open_cons_fair` on every shadow/official pick.

- **Within-cohort immutability:** First qualifying sighting in a cohort locks permanently at that sighting's price.
- **Cross-cohort dedupe:** An `"OPENER"` lock suppresses duplicate logging in `"INTRADAY"` (`1` official play per `(game_id, player_id, stat, side)`). Conversely, a prop rejected at open (`n_books == 2` or `disp > 0.045`) remains eligible to lock later in `"INTRADAY"` once `n_books >= 4` and sharp books post.

**Shadow Week Opener Cohort Measurement & Separate Promotion Bar:** Report `OPENER` and `INTRADAY` as disjoint cohorts, logging `CLV_to_1h` (price-ratio CLV vs. `T+60m` consensus), `CLV_to_close` (vs. `T-15m` sharp/consensus close), `Control_Delta_CLV` (vs. `c = 0` line-shopping control), and `Adverse_News_Rate` (`>= 4.0pp` post-lock adverse move on injury news).

**Separate Opener Promotion Bar:** `OPENER` promotes live on Day 8 (or once `n >= 25` opener shadow plays accrue across Weeks 1–2, minimum `n >= 15` in Week 1) only if:

- Mean `CLV_to_close >= +0.50%` (`+50 bps`),
- Mean `CLV_to_1h >= +0.25%` (`+25 bps`) (confirming post-open market drift moves toward our price), and
- `OPENER_UNCONFIRMED_SHARP` sub-cohort mean `CLV_to_close >= 0.00%`.

If `INTRADAY` passes Bar 3 while `OPENER` fails, cut `INTRADAY` over to live on Day 8 and keep `OPENER` in shadow-only.

### 6. Explicit Blended-EV Cap (MAX_BLEND_EV) and Blend-Table Unification

**Ruling: (1) ADD an explicit `MAX_BLEND_EV = 0.100` (`10.0%`) cap in code, and (2) UNIFY onto `ev/daily_projections.py`'s Nov 10 live walk-forward table before Day 1 of the shadow week, retiring `calibration.py BLEND_C`. (Explicit correction to Round 1's false premise that `MAX_BLEND_EV = 0.10` already existed.)**

**Binding Blended-EV Cap (`ev/model_picks.py` and `ev/daily_card.py`):** Enforce `0.025 <= blend_ev <= 0.100` (`MIN_BLEND_EV = 0.025`, `MAX_BLEND_EV = 0.100`) alongside `0.030 <= market_ev <= 0.100` and `EDGE_CAP = 0.150` (`model_edge <= 0.150` and `market_ev <= 0.150`).

**Why `0.100` binds:** For Tier 1 NBA stats (`c <= 0.14`), `market_ev <= 0.100` and `model_edge <= 0.150` already bound `blend_ev` near `0.106`. However, for Tier 2 `nhl:sog` (`c = 0.30` prior), `market_ev = 0.095` with `model_edge = 0.148` produces `blend_ev ≈ 0.111`, admitting winner's-curse tail divergences. Hard-coding `MAX_BLEND_EV = 0.100` closes that leak and aligns code enforcement with the standing `10%` EV ceiling.

**Mandatory Blend-Table Unification (Pre-Shadow Blocker):**

- **Canonical Table:** `ev/daily_projections.py` (the Nov 10 walk-forward table: `rebounds = 0.14`, `threes = 0.07`, `points = 0.06`, `pra = 0.06`).
- **Retire `calibration.py BLEND_C`:** Remove the stale Oct 15 `BLEND_C` dictionary (`threes = 0.28`, `assists = 0.18`, `rebounds = 0.19`, fit against a Pinnacle-free feed) from executable code and import the unified table from `ev/daily_projections.py` everywhere (`daily_projections.py`, `calibration.py`, `model_picks.py`, `daily_card.py`).

**Binding Weight Adjustments in the Unified Table:**

- Set `nba:assists = 0.00` (down from `0.03`, reflecting its `c = +0.01` 2025 walk-forward and `-18.8%` forward audit ROI).
- Set all unfitted `c = 0` markets (`nba:pr/pa/ra/steals/blocks`, board-engine `nhl:goals/assists/points`, production `nfl:*`) to `0.00`.
- Keep `nhl:sog = 0.30` and `nhl:saves = 0.15` explicitly flagged `status = "prior_pending_board_fit"` under Tier 2's `BEEZY_SCORE_FLOOR = 48` until their served-engine walk-forward fits complete.
