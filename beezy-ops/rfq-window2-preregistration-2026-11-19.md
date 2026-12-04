# RFQ Taker — Window 2 Pre-Registration (Portfolio Architecture Package)

**Locked: Nov 19, 2026** (before Window 1 begins — see §1).
**Governing ruling:** RUL-20261119 (Neon, "RFQ Taker Window 2 Machinery Redesign"), verbatim at `~/workspace/beezy/argon-rulings/RUL-20261119-rfq-taker-window2-verbatim.md`.
**Window 1 protocol:** RUL-20261118 Q1, unchanged (see §2).
**Scope of this document:** the Q1 + Q2 + Q5 + Q6 Portfolio Architecture Package from RUL-20261119 — admission ordering, cap structure, claimed-ROI calibration, and per-family trust floors — plus the ROTTEN_LEG_V2 shadow flag (Q4) whose validation protocol is part of the package's shadow logging. Every parameter and estimator formula below is committed here. Dollar figures and thresholds originate as Argon estimates in RUL-20261119 and are locked as stated.

---

## §1. Governance clause (the reason this document exists)

RUL-20261118 Q1(d) allows at most **two** pre-registered parameter changes after an ADJUST verdict. RUL-20261119 Q7 rules that the bundled Q1+Q2+Q5+Q6 Portfolio Architecture Package sits **outside** that 2-change budget **if and only if** all three conditions hold:

1. **Locked pre-Window-1.** Every parameter and estimator formula in the package is committed to this pre-registration before Window 1 begins, with zero post-hoc manual re-tuning to Window 1 P&L. (Q5 calibration *coefficients* may be fit mechanically on Window 1 N_eval rows using only the locked formula in §6.)
2. **Shadow-logged during Window 1.** The full Window 2 package runs read-only shadow on Window 1's live fire stream, logging every would-have-admitted combo (Ledger B-shadow) alongside actual Ledger A and Ledger B outcomes, so its counterfactual P&L is auditable before deployment.
3. **No simultaneous confounding on an admission-only failure.** If Window 1 ends in ADJUST because Ledger A (cap-free) clears PASS while Ledger B (admitted) misses, then 0 Blade 3 changes are consumed and only this package deploys in Window 2.

**Status of the conditions at lock time:**

- **Window 1 has not begun.** No production RFQ recorder exists (no production recorder job, no scheduler, no production tape; the production bucket prefix is empty). No Window 1 statistic has been observed. Condition 1 is satisfied by this document's date.
- **Window 1 remains governed by RUL-20261118 unchanged.** Nothing in this pre-registration alters Window 1's bars, floors, or accounting (restated in §2 for reference only).
- **Any change to this package after Window 1 starts forfeits the exemption.** A post-start change takes the changed parameter out of the exempt package; per RUL-20261119 Q7's accounting, each post-Window-1 tweak to a Q1/Q2/Q5/Q6 parameter consumes **1 ADJUST slot**. The package as locked here is the only exempt form.
- **Branch outcomes (RUL-20261119 Q7):** Window 1 = PASS → Window 2 opens as a planned v2 architecture upgrade (ADJUST budget does not apply); this package ships with Blade 3 unchanged. Window 1 = ADJUST → this package ships at 0 budget cost subject to the three conditions, leaving up to 2 slots strictly for Ledger A signal / hard-block adjustments (0 slots used if Ledger A already passed). Window 1 = KILL → the protocol terminates; this machinery is **not** deployed to rescue a killed signal.
- **What counts against the 2-change budget (Ledger A / fire-set changes), for the avoidance of doubt:** moving Blade 3 thresholds (ROI ≥ +3.0%, edge ≥ 0.025), changing leg-count bounds (2–4), promoting ROTTEN_LEG_V2 to a hard block, or adding a hard family exclusion. Each consumes 1 slot.
- **Dual-ledger grading is mandatory in both windows:** every RUL-20261118 statistic is reported on Ledger A (cap-free fire set — signal quality) and Ledger B (admitted-after-caps set — executable portfolio; the primary PASS/KILL ledger), plus Ledger B-shadow (this package's counterfactual admissions) during Window 1.

## §2. Window 1 reference (frozen under RUL-20261118 — restated, not modified)

14 calendar days across G ≥ 10 game days; hard Day-21 read if floors unmet. Floors: N_eval ≥ 1,500, N_fire ≥ 250, no day > 25% of fires. PASS = mean settled net P&L ≥ +2.0c/contract with game-day-clustered 95% lower CI > 0, AND collateral-weighted net ROI ≥ +2.25%, AND calibration check ≥ −1.5pp. Early KILL at N_fire ≥ 100 / G ≥ 5 with mean ≤ −4.0c; KILL also if mean < +0.5c at N_fire ≥ 250, or the unfiltered-pool baseline ≤ −2.0c with no slice clearing +2.0c. ADJUST allows at most two pre-registered parameter changes, re-judged on a fresh 14-day window. Blade 3 fire bar: ROI_no_taker ≥ +3.0% and net edge ≥ 0.025 (fee multiplier 1.0). Blade 4 caps (Window 1): $15/combo, $75/player, $150/game, first-come admission. Assumed-leg fires (Luc's Nov 18, 2026 defaults doctrine for unpriced sports legs) grade as their own class in both ledgers; non-sports legs stay fail-closed.

## §3. Q1 — Composite admission ordering (replaces first-come in Window 2 only)

For every combo *i* clearing Blade 3:

```
S_i = ROI^cal,i × τ_fam,i / (1 + λ_leg · n_shared_leg,i + λ_game,i · n_game,i)
```

- **ROI^cal,i** — calibrated net ROI expectation from §6.
- **τ_fam,i** — family trust multiplier from §7 (1.00 trusted; 0.75 below floor; circuit-broken families are not admitted at all).
- **n_shared_leg,i** — count of already-admitted fires today sharing at least one identical (game_id, player_norm, stat) leg with combo *i*. **λ_leg = 0.50**.
- **n_game,i** — count of already-admitted fires today touching the same game_id (non-identical legs). **λ_game = 0.15**.

**Batching:** fires are collected into **60-second** scanner-cycle batches; within a batch, admission proceeds in descending S_i, recomputing n_shared_leg and n_game greedily after each admission.

**Tiered online reservation:**

- **Tier A** — ROI^cal ≥ **+12.0%** AND family above the §7 trust floor: eligible for 100% of every cap immediately. Per-combo cap $10 (§4).
- **Tier B** — ROI^cal < +12.0% OR family below the trust floor: per-combo cap $5, and while the combo's game has **mins_to_tip > 60**, Tier B admissions may consume at most **40% of every cap** (per-combo usage tracked against the daily pool, the game cap, each shared-leg cap, and each player cap).
- **Release:** when mins_to_tip ≤ 60 (down to the 15-minute start gate), the unused Tier A reservation is released and Tier B fires compete for full caps in descending S_i order.

## §4. Q2 — Cap table (Window 2; collateral dollars = contracts × (Ask_NO + Fee_taker))

| Cap | Locked value |
|---|---|
| Per combo | **$5 Tier B / $10 Tier A**; minimum 1 contract; **maximum 40 contracts** |
| Per shared leg (game_id, player_norm, stat) | **$35** |
| Per player (same game, all stats) | **$50** |
| Per game | **min($150, 25% of the daily pool)** AND **≤ 15 admitted combo-legs** |
| Daily collateral pool | **$600** (if a live bankroll other than $1,000 is allocated, 60% of that bankroll — RUL-20261119 Q2 basis note) |

Caps are configuration, not code literals. Window 1's Blade 4 caps ($15 / $75 / $150, first-come) remain the defaults everywhere outside the Window 2 admission path.

## §5. Q4 — ROTTEN_LEG_V2 (shadow-only until validated)

**Definition.** For each leg *j* of a firing combo, the stressed upper-bound YES probability is

```
p_j^hi = min(0.99, max(p_j, p_j,max, q_j,kalshi, p_j + 1.5 · disp_j) + Δ_stale,j)
```

where p_j is our fair, p_j,max the highest de-vigged YES probability among consensus books for the leg, q_j,kalshi Kalshi's own single-leg YES price if listed, disp_j the cross-book dispersion on the leg, and the staleness pad Δ_stale,j = **+0.030** if age_sec > 1800 while mins_to_tip ≤ 120, else **+0.010** if age_sec > 3600, else **0.000**. Missing components (no Kalshi single, no book panel) drop out of the max; they are never fabricated.

**Stress flip:** recompute the combo's joint YES probability and net per-contract edge once per leg with that leg swapped p_j → p_j^hi; edge_stress = the minimum over legs. **ROTTEN_LEG_V2 = True** if either:

- **Condition A:** edge_stress < **θ_stress** (locked candidate default **θ_stress = 0.000**), or
- **Condition B:** claimed roi_no_taker > **1.50** AND P_mkt_yes / P_true_yes > **2.50**.

**Status: shadow-only.** V2 is logged alongside the legacy Blade 1 flag on every fire; it never blocks, de-ranks, or alters admission until the validation protocol below promotes it.

**Validation protocol (banked data, pre-registered here):** population = all 533 cap-free fires of the full-bank pull, plus a monotonic calibration check on all 2,068 fully evaluated combos. Chronological split: **tune on the first 9 close days, validate on the last 6 close days** (no threshold selection on the holdout). Grid: θ_stress ∈ **{−0.020, 0.000, +0.010}** only. Statistics: game-day-clustered 95% CIs (G−1 df) on the unflagged-minus-flagged mean net P&L gap (Δπ̄) and collateral-weighted ROI gap, plus the flagged slice's realized-vs-predicted NO win-rate calibration gap. **Target flag rate: 5%–25% of fires.** Promotion to a 0.50× score de-rank requires, out-of-sample: Δπ̄ ≥ +0.050/contract OR flagged calibration worse than unflagged by ≥ 3.0pp. Promotion to hard-block requires flagged mean < +0.010/contract on the full bank AND on the holdout — and, per §1, a hard-block promotion is a Ledger A change that consumes an ADJUST slot regardless of this protocol's outcome. If neither bar clears, V2 stays shadow-only into live operation until production tape validates it.

## §6. Q5 — Claimed-ROI calibration (estimator locked; coefficients fit mechanically)

**Audit first (completed Nov 19, 2026 — basis note in §8).** The roi_no_taker formula was verified against its definition before this lock; see §8 for the verdict and the one denominator correction it produced.

**Functional form — winsorized log-compressed Empirical-Bayes shrinkage:**

- Bounded log transform: `x_i = ln(1 + min(max(roi_claimed,i, −0.50), R_max))`, **R_max = 2.00**.
- Pooled base curve: piecewise-linear ridge-regularized weighted least squares, weighted by collateral c_i = Ask_NO + Fee_taker, with a hinge at the Blade 3 floor: `μ̂_pool(x) = α̂ + β̂_1·x + β̂_2·max(0, x − x_0.030)`, x_0.030 = ln(1.030). Non-monotonicity guard: if the top claimed-ROI quartile realizes lower collateral-weighted ROI than the third quartile, x_i is clamped at the Q3 boundary (x_cap) for ranking.
- Per-family curve μ̂_f fit with the same form; Empirical-Bayes combination: `ROI^cal(i,f) = w_f·μ̂_f(x_i) + (1−w_f)·μ̂_pool(x_i)` with **w_f = 0 if n_f < 30**, else **w_f = n_f / (n_f + k_0)**, **k_0 = 100** settled fires.
- **Hard output clamp: ROI^cal ≤ +0.50 (+50%).**
- **Cold-start sizing haircut: 0.50×** applied to ROI^cal when used for capital sizing (rank order for §3 admission is computed on the un-haircutted value) until production tape replaces the banked LTP-proxy prior; the LTP-proxy prior retires completely once Window 1 accrues N_eval ≥ 1,500 production-tape evaluations.

**Estimation population:** ALL fully evaluated settled combos (2,068 in the banked pull; N_eval in production) — never fires-only, never admitted-only.

**Cadence:** strictly **frozen inside each 14-day judgment window**; refit only at window boundaries on an expanding walk-forward bank of settled rows, transitioning to a 60-day rolling window once more than 60 live days have accrued.

## §7. Q6 — Family trust floors

**Families:** NBA_PROP, NHL_PROP, NFL_PROP, GAME_LINE (a leg with a player is its sport's PROP family; a leg without is GAME_LINE). A pure-family combo takes its family; a **mixed-family combo inherits the weakest trust status among its legs**.

| Regime | Condition | Calibration | τ_fam | Tier eligibility |
|---|---|---|---|---|
| Trusted | n_f ≥ **100** settled fires AND G_f ≥ **7** game days (equivalently ≥ 250 fully evaluated combos across G_f ≥ 7) | Hierarchical EB (§6) | **1.00** | Tier A + Tier B |
| Accruing (below floor) | n_f < 100 fires OR G_f < 7 days | Pooled curve if n_f < 30; smooth EB for 30 ≤ n_f < 100 | **0.75** | Tier B only ($5) |
| Circuit-broken | n_f ≥ **50** fires AND G_f ≥ **5** days AND realized mean ≤ **−0.020/contract** | — (excluded) | — | **$0 — shadow-only, no admission, until diagnosed** |

Below-floor families are de-ranked, never excluded: they keep accruing on the pooled curve at $5 so the floor is reachable.

## §8. Basis note — Q5 pre-calibration audit (Nov 19, 2026, coordinator-run)

The ruling required verifying the roi_no_taker formula and logging the distribution before any calibrator was fit. Both were done against the banked full-bank run (`~/workspace/beezy/rfq-fullbank-run/evaluable_records.jsonl`, 2,068 fully evaluated rows) and `ev/combo_taker_scanner.py` (identical on main and on the harness branch):

- **Reproduction:** all 2,068 banked roi_no_taker values recompute **exactly** (0 mismatches) from the banked (p_cons_yes, ask_no) pairs using the code formula — the banked numbers are the code's numbers.
- **Fee consistency:** the scanner's taker fee, 1.0 × 0.07 × Ask_NO × (1 − Ask_NO) per contract, matches the canonical fee model (`mlb/execution/kalshi/fees.py`, multiplier 1.0) up to that module's centicent ceiling rounding (≤ $0.0001). The fee is charged on the NO price, consistent with the grading harness.
- **One denominator deviation (bug, small):** the code computes `roi = net_edge / ask_no`. The governing definition (RUL-20261119 Q5) prices ROI on collateral cost **c = Ask_NO + Fee_taker**, i.e. `roi = net_edge / (ask_no + fee)`. The deviation inflates claimed ROI by a factor 1 + 0.07·(1 − Ask_NO) ≤ 1.07. It is corrected in the Window 2 build's PR, with a test. On the admitted set it moves the mean from 8.4382 to 7.8974 — it does **not** explain the 8.44 mean.
- **The 8.44 mean is honest skew (denominator explosion on tiny-Ask_NO rows):**

| Population | n | mean | median | p90 | p99 | max |
|---|---|---|---|---|---|---|
| All evaluated | 2,068 | 0.8627 | −0.0044 | 0.1404 | 18.5850 | 153.95 |
| Fires | 533 | 3.2158 | 0.1026 | 0.5470 | 116.7919 | 153.95 |
| Admitted | 188 | **8.4382** | 0.1278 | 18.5850 | 149.1602 | 153.95 |

  On the admitted set, 21 of 188 rows (11.2%) have Ask_NO < 0.106 (the ruling's c < 1/9.44 bound); their mean claimed ROI is 72.64 and they contribute **8.11 of the 8.44 mean (96%)**. Excluding them, the admitted mean is 0.3649 (median 0.1114). The extreme row: Ask_NO = 0.0035, P_cons_yes = 0.457, claimed ROI 153.95 — and the YES won. The admitted set is enriched for tiny-Ask_NO rows (11.2% vs 1.2% of evaluated) because the legacy scan sorts by raw roi_no_taker descending — the ranking statistic itself selects the explosion. This is the measured basis for §3's replacement of raw-ROI ranking and for §6's R_max = 2.00 cap and +50% output clamp.

## §9. Composition with standing doctrine

- Luc's Nov 18, 2026 pricing doctrine stands inside this package: unpriced **sports** legs resolve by (1) sharp cross-venue reference, (2) conservative flagged default with assumed-leg fires graded as their own class, (3) approval flow; **non-sports legs stay fail-closed**. Nothing here changes Blade 3's leg-pricing inputs; the Window 2 machinery consumes fires Blade 3 produces.
- Signal/decision only. This package is built behind the existing fences: no live wiring, no production recorder, no scheduler or deploy changes. Window 2 caps live in the new configuration only; Blade 4's caps remain the defaults outside the Window 2 admission path.
- The machinery's shadow logging (Ledger B-shadow, §1 condition 2) is implemented in the replay/harness path first, so the condition is satisfiable before any live loop exists.

---

*Locked Nov 19, 2026. Changes after Window 1 starts are governed by §1.*

---

## Addendum — ratifications of Nov 24, 2026 (pre-Window-1, no ADJUST cost)

Recorded Nov 24, 2026, on Luc's explicit decisions in chat, following the RUL-20261123 review. Window 1 has not begun; nothing here consumes an ADJUST slot.

1. **Item 10 — denominator exclusion RATIFIED.** The evaluable-denominator exclusions for KXNBA1Q and KXNCAAFGAME, implemented in PR-A as an explicit flag on every record, are ratified for Window 1 as locked: combos carrying a leg from either series are graded as their own class and are excluded from the Window 1 evaluable denominator and from every pass/fail bar computed on it. [Ratified: Luc, Nov 24, 2026]
2. **Item 4 — calibration weight unit RATIFIED.** §6's empirical-Bayes weight n_f counts **settled fires**, as §6's words state (k_0 = 100 and min_rows = 30 unchanged, in fires). The evaluated-units alternative (k_0 = 250 / min_rows = 75) is rejected. Implemented on branch feat/rfq-prelock-wiring. [Ratified: Luc, Nov 24, 2026]
3. **$10 preview exclusion RATIFIED.** RFQs carrying target_cost_dollars of exactly $10.00 are Kalshi parlay-construction previews (fired at every leg-add, zero contracts), not genuine requests: they are recorded and tagged, never quoted, and excluded from the Window 1 judgment population and its denominator. RFQs with no target_cost_dollars field (contract-sized) are unaffected. Basis: Luc's flow intel, Nov 24, 2026 (~/workspace/beezy/rfq-flow-intel-2026-11-24.md). [Ratified: Luc, Nov 24, 2026]
4. **Item 13 — Tier B release clarification (adopted).** A retail RFQ is ephemeral: it expires or fills and never rests as a book quote. The T-60m release applies to (a) fires first evaluated at mins_to_tip ≤ 60, and (b) any still-resting book quotes re-scanned at mins_to_tip ≤ 60. A fire evaluated before T-60m carries no reservation credit forward; reservation state is computed per day from fires as evaluated. Fires whose game-start times are synthetic (timing_approx) are never released by this clause.
5. **Item 16 — output floor and V2 edge specification (adopted).** (i) RoiCalibrator.predict clamps output to [output_floor, output_clamp] = [−1.00, +0.50]; the +50% clamp is as registered in §6 and the −1.00 lower clamp is hereby registered. It binds only recorded values: admission refuses ROI^cal ≤ 0 outright (staged pre-lock, item 5). (ii) ROTTEN_LEG_V2 Condition A is computed on the PADDED stress edge: each leg's p_j^hi includes the staleness pad (+0.030 verified-near / +0.010 age-only) before the worst-leg edge is taken, against the fee-inclusive Ask_NO; Condition B's ratio uses the unpadded signal fields. Both as implemented in ev/combo_taker_window2.py.
6. **Item 12 — ROTTEN_LEG_V2 stays SHADOW-ONLY.** On the Nov 24 banked validation (partial flag set: q_kalshi never banked, p_max on 28.8% of legs), the calibration prong passed at every θ while the PnL prong failed at every θ (flagged slices were profitable out-of-sample). Luc's decision: no promotion, no hard block; V2 remains shadow-only, revisited only on live recorder tape that carries q_kalshi. [Decided: Luc, Nov 24, 2026]
