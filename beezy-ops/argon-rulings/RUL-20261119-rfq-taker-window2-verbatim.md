# RUL-20261119 — RFQ taker Window 2 machinery (Neon, web lane)

Packet: ~/workspace/beezy/argon-packets/rfq-taker-admission-calibration-2026-11-19.md
Chat: "RFQ Taker Window 2 Machinery Redesign", https://gemini.google.com/app/a5b6b51afc5ccb7e (notebook "Beezy fyi", verified as top "Today" entry in the notebook's Past chats list; reopened from the list with the full answer)
Model: Neon, High thinking. Per Luc's Nov 19, 2026 direction, Neon in the web browser is interchangeable with Argon for consults.
Delivered: Nov 19, 2026, ~00:40–00:45 CT, complete in a single generation.

Iggy's verification flags (Nov 19, 2026):
- Labeling discipline followed: new parameters are labeled "[Argon estimate — basis: ...]" throughout; revisions to Module 5 and to RUL-20261118 Q1(d) are declared in the answer's own Supersedes block and inline.
- Arithmetic spot-checked and correct: refused-set mean (533×0.2388 − 188×0.1267)/345 = +0.2999/contract (2.37× the admitted set); implied collateral 0.1267/0.231 ≈ $0.55 and 0.2388/0.397 ≈ $0.60; OR-gate flag math 1 − (1−0.55)^3 = 90.9%; ROI ceiling bound c < 1/9.44 ≈ 0.106; $150/$15 = 10 combos, $75/$15 = 5.
- ACTIONABLE GOVERNANCE POINT: the Q7 exemption for the Window 2 Portfolio Architecture Package requires the package to be LOCKED BEFORE WINDOW 1 BEGINS and shadow-logged during Window 1. Window 1 has not begun (the production recorder does not exist yet), so the lock is still achievable — but only if the Window 2 pre-registration is written before Window 1 starts.
- Q5 opens with a code-audit demand (verify the roi_no_taker formula; the 8.44 mean implies either tiny-Ask_NO rows or a denominator/scaling bug). That check is ours to run against the repo; nothing in the ruling depends on its outcome, but calibration design assumes the audit happens first.
- All new dollar figures ($5/$10 per combo, $35 shared-leg, $50 player, $600 daily pool) are Argon estimates, labeled as such in the text.
- Fidelity note: the browser's text extraction fragmented some rendered math; formulas below are transcribed in plain-text notation matching the page rendering. A full-page PDF of the chat was saved by the delivery task for exact visual verification.

---

## Supersedes / Revisions (Window 2 Pre-Registration Only — Window 1 Remains Frozen)

Window 1 remains strictly frozen under RUL-20261118 (14 calendar days, G >= 10 game days, hard Day-21 read, N_eval >= 1,500, N_fire >= 250, PASS >= +2.0c/contract and >= +2.25% ROI [packet: §2]). The revisions below govern Window 2 machinery only and must be pre-registered before Window 2 begins [packet: §2]:

- [REVISION OF Module 5 Blade 4 — Admission Ordering]: Old: first-come in time order [packet: §3] → New: composite calibrated-ROI × correlation-discount score (S_i) inside 60s [Argon estimate — basis: groups concurrent sweep fires without sacrificing resting liquidity] batch windows with tiered online cap reservation (40% Tier B ceiling prior to T-60m [Argon estimate — basis: prevents early marginal fires from exhausting caps on congested slates]). Basis: first-come caps inverted selection (+0.1267/contract admitted vs +0.2388/contract cap-free; Oct 23 195 fires → 14 admitted [packet: §3]).

- [REVISION OF Module 5 Blade 4 — Cap Structure]: Old: $15/combo, $75/player, $150/game, no daily pool [packet: §3] → New: $5 Tier B / $10 Tier A per combo, $35 per shared (game_id, player_norm, stat) leg, $50 per player, min($150, 25% of daily pool) AND <= 15 admitted combo-legs per game, $600 daily collateral pool [Argon estimate — basis: triples distinct-combo capacity inside the same $150 game envelope while bounding shared-leg and single-game concentration]. Basis: $15/combo limited a $150 game to 10 combos ($150 / $15 [packet: §3]), while the top game touched 29 of 188 admitted legs [packet: §3].

- [REVISION OF Module 5 Blade 1 — Rotten-Leg Flag]: Old: current Blade 1 annotation flagging 500 of 533 fires (93.8% [packet: §3]) → New: ROTTEN_LEG_V2 worst-leg counterfactual stress-flip flag targeting a 5%–25% fire flag rate [Argon estimate — basis: separates single-leg edge artifacts from benign feed noise], shadow-only until validated on banked data. Basis: 500/533 does not discriminate [packet: §3].

- [REVISION OF Module 5 Ranking/Sizing — Claimed-ROI Calibration & Family Trust Floors]: Old: uncalibrated roi_no_taker (8.44 mean claimed vs +23.1% realized [packet: §3]), no per-family trust floor → New: Winsorized log-compressed Empirical-Bayes shrinkage calibrated on N_eval rows with per-family trust floor n_family >= 100 fires (G_family >= 7 game days) [Argon estimate — basis: minimum clustered precision for binary NO outcomes] and 0.75× ranking discount below floor [Argon estimate — basis: prevents sparse uncalibrated families from crowding out validated families].

- [REVISION OF RUL-20261118 Q1(d) — Governance Scope for Window 2 ADJUST Budget]: Old: at most 2 pre-registered parameter changes after an ADJUST verdict [packet: §2], with machinery scope unspecified → New: 2-change budget binds strictly on signal-selection / fire-set changes (Blade 3 thresholds, leg counts, hard blocks, hard family exclusions) and does NOT bind on the bundled Q1+Q2+Q5+Q6 Portfolio Architecture Package if and only if locked before Window 1 closes, shadow-logged during Window 1, and never re-tuned to Window 1 P&L. Each post-Window-1 tweak to that package consumes 1 ADJUST slot. Full rule in Q7.

## Q1. Admission Ordering

The cap-free fire set (533 fires) averaged +0.2388/contract (+39.7% ROI), whereas the 188 first-come admitted fires averaged +0.1267/contract (+23.1% ROI) [packet: §3]. Assuming unweighted per-fire means, the 345 refused fires (533 - 188 [packet: §3]) averaged ((533 × 0.2388) - (188 × 0.1267)) / 345 = +0.2999/contract ([packet: §3] arithmetic) — 2.37× the admitted set. On Oct 23, 195 fires collapsed to 14 admitted [packet: §3] because early fires consumed the game and player caps before higher-edge afternoon combos arrived.

### Candidate Ranking

| Rank | Candidate | Verdict | Core Failure or Strength |
|---|---|---|---|
| 1 | (d) Correlation-aware diversification + (b) Calibrated edge + (e) Tiered online reservation | ADOPT (Composite) | Solves both the 8.44 vs +23.1% miscalibration [packet: §3] and the 29-leg single-game stacking [packet: §3] while working in live streaming flow, not just offline batch replay. |
| 2 | (b) Calibrated edge (per Q5) alone | Core input, incomplete | Fixes raw-ROI tail explosion, but without a correlation penalty it stacks the entire game/day budget on one slate. |
| 3 | (e) Time order within edge tiers alone | Operational layer | Solves the live online-knapsack problem (early weak fires cannot steal cap from late strong fires), but without calibrated ranking it cannot distinguish +4% from +40% fires within a tier. |
| 4 | (c) Per-contract edge in cents alone | Reject as primary | Bounded in [-1, +1] (immune to 1 / Ask_NO blowup), but ignores collateral efficiency (+5c on $0.25 collateral is +20% ROI vs +5.9% on $0.85 [Argon estimate — basis: illustrative binary collateral math]) and correlation. |
| 5 | (a) Claimed ROI / edge as-is | Hard Reject | With mean claimed 8.44 (+844%) against +23.1% realized [packet: §3], sorting descending by raw claimed ROI selects denominator-explosion and broken-leg outliers (winners on paper, losers live). |

### Selected Composite Admission Rule

[REVISION OF Module 5 Blade 4 — Admission Ordering: first-come time order → composite S_i ranking with 60s batching and tiered online reservation; basis: fixes +0.1267 admitted vs +0.2388 cap-free inversion and Oct 23 195 → 14 starvation [packet: §3]]

Priority Score (S_i): For every candidate combo i clearing Blade 3 (ROI_no_taker >= +3.0% and edge >= 0.025 [packet: §3]):

S_i = ROI^cal,i × τ_fam,i × 1 / (1 + λ_leg · n_shared_leg,i + λ_game · n_game,i)

- ROI^cal,i: Q5 calibrated net ROI expectation.
- τ_fam,i: Q6 family trust multiplier (1.00 above trust floor; 0.75 below trust floor [Argon estimate — basis: de-ranks uncalibrated families without starving their accrual]).
- n_shared_leg,i: count of already-admitted fires today sharing at least one identical (game_id, player_norm, stat) leg with combo i, penalized at λ_leg = 0.50 [Argon estimate — basis: identical-leg combos share high outcome covariance; a 0.50 penalty forces a second identical-leg combo to clear roughly double the calibrated ROI of the first].
- n_game,i: count of already-admitted fires today touching the same game_id (non-identical legs), penalized at λ_game = 0.15 [Argon estimate — basis: moderate game-script/pace correlation discount that curbs single-game piling without banning multi-combo games outright].

Live Online Execution Mechanic ((e) Tiered Reservation + Short Batching): Offline replay sees all 195 Oct 23 fires [packet: §3] simultaneously; a live taker daemon does not.

- Short Batching (60 seconds [Argon estimate — basis: groups fires from one odds-update cycle without losing resting combo liquidity]): Collect all fires generated within a 60s scanner cycle and admit in descending S_i order (recomputing n_shared_leg,i and n_game,i greedily after each admission).
- Two-Tranche Online Cap Reservation:
  - Tier A (ROI^cal >= +12.0% [Argon estimate — basis: targets roughly the top half of the +23.1% admitted realized distribution in §3] AND family above Q6 floor): Eligible for 100% of every cap immediately.
  - Tier B (ROI^cal < +12.0% [Argon estimate] OR below Q6 floor): Capped at 40% of any daily, game, or shared-leg cap while mins_to_tip > 60 [Argon estimate — basis: reserves 60% of capacity for higher-edge afternoon/pre-tip flow so early Tier B fires cannot exhaust the day's caps].
- Pre-Tip Tranche Release (mins_to_tip <= 60 down to the 15-minute start gate [packet: §2]): Release unused Tier A reservation to Tier B fires in descending S_i order.

What this optimizes: Expected realized P&L per unit of game-day-clustered variance (portfolio Sharpe, not raw P&L): it buys the highest calibrated ROI per dollar of correlated risk, diversifies across games/players, and preserves cap for late-arriving high-edge flow.

What it sacrifices: (1) Immediate fill capture on early Tier B fires if a resting bid vanishes during the 60s batch or gets deferred by the 40% tranche cap; (2) full capital utilization on thin slates if Tier A fires never materialize before T-60m (mitigated by the T-60m release); (3) implementation simplicity relative to stateless FIFO.

## Q2. Cap Redesign

Verdict: Reshape the structure — keep collateral dollars as the denomination, shrink per-combo chunk size, add a shared-leg cap tighter than the game cap, add a per-day collateral pool, and cap game exposure in both dollars and admitted combo-legs.

### Why the Current Caps Failed

Chunkiness caused the Oct 23 bottleneck: At $15/combo inside a $150/game cap and $75/player cap [packet: §3], a single game hits its dollar ceiling after at most 10 combos ($150 / $15 [packet: §3]) and a single player after 5 combos ($75 / $15 [packet: §3]). On a 195-fire slate [packet: §3] concentrated on a handful of games, first-come $15 chunks fill the box in 14 trades.

Dollars vs. Contracts: Keep caps denominated in collateral dollars (contracts × (Ask_NO + Fee_taker)), not raw contracts. On a binary NO buy, collateral outlay is the exact maximum dollar loss. Contracts are a misleading risk unit: 20 contracts at Ask_NO = $0.85 and 20 contracts at $0.25 differ 3×–5× across price bands (20 contracts at $0.85 risks $17.00 vs $5.00 at $0.25 [Argon estimate — basis: binary payout arithmetic]). Note also the implied average collateral in the banked pull was ~$0.55/contract admitted (0.1267 / 0.231 [packet: §3]) and ~$0.60/contract cap-free (0.2388 / 0.397 [packet: §3]). Add only a secondary contract ceiling per combo (<= 40 contracts [Argon estimate — basis: caps notional sweep size on low-Ask_NO books so a $10 cap at Ask_NO = $0.10 cannot sweep 100 contracts]).

Game Cap vs. Shared-Leg Exposure: A game cap alone is too coarse—two combos in the same game with disjoint legs can be nearly independent, while five combos sharing Player X Over 25.5 Pts share direct event risk (if that leg hits YES, all five lose a protective leg simultaneously). Conversely, a shared-leg cap alone misses game-script correlation (pace, blowout, weather). The top game touching 29 of 188 admitted legs [packet: §3] is the empirical proof that a single game can concentrate a portfolio. You need both, with shared-leg tighter than game.

### Window 2 Cap Hierarchy

[REVISION OF Module 5 Blade 4 — Cap Structure: $15/combo, $75/player, $150/game, no daily pool → tiered four-level hierarchy below; basis: increases distinct-combo capacity 1.5×–3.0× inside the same single-game loss envelope while capping shared-leg and slate-day concentration]

| Cap Level | Module 5 Old [packet: §3] | Window 2 New | Denomination & Basis |
|---|---|---|---|
| Per-Combo | $15 flat | $5 (Tier B) / $10 (Tier A), min 1 contract, max 40 contracts | Collateral $ [Argon estimate — basis: cuts combo chunk size 33%–67% from $15 so a $150 game holds 15–30 diversified combos instead of 10] |
| Per-Shared-Leg (game_id, player_norm, stat) | None | $35 | Collateral $ [Argon estimate — basis: caps direct shared-outcome exposure to 3.5 Tier A or 7 Tier B combos per exact leg] |
| Per-Player (same game, all stats) | $75 | $50 | Collateral $ [Argon estimate — basis: trims multi-stat same-player correlation (e.g., pts + threes) by 33% from $75 while allowing 5–10 small combos] |
| Per-Game Sub-Cap | $150 | min($150, 25% of daily pool) AND <= 15 admitted combo-legs | Collateral $ + leg count [Argon estimate — basis: retains the $150 dollar ceiling, forces >= 4 games to fill a full slate, and the 15-leg count cap stops leg-count inflation inside the dollar cap] |
| Per-Day Collateral Pool | None | $600 baseline (or 60% of allocated taker bankroll if live bankroll differs from $1,000 [Unverified — not in packet]) | Collateral $ [Argon estimate — basis: equals 4× the $150 game cap, bounding single-slate drawdown and preventing one congested day from consuming the bankroll] |

## Q3. What Was the Rotten-Leg Flag Meant to Catch?

### Reconstructed Failure Mode

In a 2–4 leg combo [packet: §3], our fair joint probability is P_true_yes = C_ρ(p_1, …, p_k). When laying NO, our claimed edge is (1 − P_true_yes) − Ask_NO − Fee. Blade 1's rotten-leg flag exists to catch phantom NO edge manufactured by a single corrupted leg: if p_j is severely underestimated because of a stale snapshot (up to 120 min old in the banked pull [packet: §3]), thin/single-book noise, unpriced lineup/injury steam, or a series/line mapping mismatch, then P_true_yes collapses artificially—making a fairly priced or sharp YES combo look like a massive NO bargain.

### Judgment: Sound Concept, Broken Implementation (Plus a Structural NO-Lay Nuance)

The concept is sound—especially for live production execution, where real counterparties and breaking news can pick off stale quotes (the LTP-proxy grading in §2 cannot capture this pickoff risk, so the banked pull understates the live value of the flag).

The implementation is far too loose (500 of 533 fires = 93.8% [packet: §3]): Any loose per-leg data-hygiene condition OR-gated across 2–4 legs mathematically approaches 100% combo flag rate (even a 55% per-leg trigger fires on 1 − (1 − 0.55)^3 = 90.9% of 3-leg combos [Argon estimate — basis: binomial independence math]). On a 120 min snapshot bank with 1.9% coverage [packet: §3], nearly every multi-leg combo contains at least one imperfect leg.

Why the flagged set still profited: Retail combo overpricing on Kalshi is large enough (+39.7% cap-free ROI [packet: §3]) that symmetric, mild estimation noise on one leg does not erase structural multi-leg vig. What destroys a NO lay is not a leg that is 3 books instead of 5; it is directional YES-underestimation where one questionable leg accounts for nearly all of the claimed edge. The current flag cannot tell those apart, so it flags nearly everything and discriminates nothing.

## Q4. Repair or Replace the Flag

[REVISION OF Module 5 Blade 1 — Rotten-Leg Flag: current 500/533 (93.8% [packet: §3]) flag → ROTTEN_LEG_V2 worst-leg counterfactual stress-flip flag, shadow-annotated until banked validation clears]

### Discriminating Replacement (ROTTEN_LEG_V2)

Instead of checking whether any leg has imperfect metadata, test at fire time whether the combo's edge survives a worst-leg repricing.

Per-Leg Upper-Bound Stress Probability (p_j^hi): For each leg j ∈ {1, …, k} at fire time t:

p_j^hi = min(0.99, max(p_j, p_j,max, q_j,kalshi, p_j + 1.5 · disp_j) + Δ_stale,j)

- p_j,max: highest de-vigged YES probability among consensus books for leg j (catches a sharp book that already moved on news/steam).
- q_j,kalshi: Kalshi's own single-leg YES price for leg j, if listed (catches mapping/line-mismatch errors).
- disp_j: cross-book dispersion (MAD or SD) on leg j, scaled by 1.5 [Argon estimate — basis: ~1.5-sigma upper-tail stress on leg uncertainty].
- Δ_stale,j: time-to-tip-scaled staleness pad (+0.030 if age_sec > 1800 while mins_to_tip <= 120, else +0.010 if age_sec > 3600, else 0.000 [Argon estimate — basis: penalizes late-window staleness where injury/lineup news actually breaks, while tolerating early-window staleness]).

Counterfactual Worst-Leg Stress Re-Pricing: Recompute the combo's joint YES probability and net per-contract edge k times—swapping one leg at a time from p_j to p_j^hi—and take the minimum:

edge_stress = min_j edge(p_j → p_j^hi).

Fire-Time Trigger (ROTTEN_LEG_V2 = True): Fires if either:

- Condition A (Single-Leg Edge Collapse): edge_stress < θ_stress (candidate default θ_stress = 0.000 [Argon estimate — basis: flags only when stressing a single leg wipes out 100% of net positive edge]), OR
- Condition B (Extreme Tail-Ratio / Claimed-ROI Anomaly): claimed_roi_no_taker > 1.50 (+150%) AND P_mkt_yes / P_true_yes > 2.50 [Argon estimate — basis: isolates extreme phantom-edge artifacts driving the 8.44 mean in §3; aligns with the denominator-explosion audit in Q5].

### Banked-Data Validation Protocol (Before Blocking or De-Ranking)

Population: All 533 cap-free fires [packet: §3] (avoiding first-come admission bias in the 188 subset), across all 15 close days [packet: §3]. Run a secondary monotonic calibration check on all 2,068 fully evaluated combos [packet: §3].

Chronological Split (Zero Threshold Overfitting): Tune/select threshold on the first 9 close days (60% of 15 close days [packet: §3] [Argon estimate]); validate strictly out-of-sample on the last 6 close days (40% [Argon estimate]).

Grid: Test a pre-registered 3-point stress-edge grid θ_stress ∈ {−0.020, 0.000, +0.010} [Argon estimate — basis: small discrete grid prevents threshold mining on n=533].

Statistics (Game-Day-Clustered 95% CIs on G−1 df [packet: §2]):

- Unflagged-minus-flagged mean net P&L per contract (Δπ̄ = π̄_unflagged − π̄_flagged) and collateral-weighted ROI gap (ΔROI).
- Realized-vs-predicted NO win-rate calibration gap on the flagged slice (ȳ_NO,flagged − (1 − P_true_yes)̄_flagged).

Evidence of Discrimination (Target Flag Rate vs. 500/533 = 93.8% Baseline [packet: §3]):

Target flag rate: 5% to 25% of fires (27 to 133 of 533 fires [Argon estimate — basis: below 5% lacks statistical power and portfolio impact; above 35%–40% indicates routine noise tagging rather than rotten-leg isolation]).

Promotion to De-Rank (0.50× score penalty in Q1 [Argon estimate]): Out-of-sample held-out split shows Δπ̄ ≥ +0.050/contract (+5.0c) OR flagged calibration worse than unflagged by >= 3.0pp [Argon estimate — basis: separation must exceed 2× the 2.5c Blade 3 edge bar].

Promotion to Hard-Block: Full-bank flagged mean π̄_flagged < +0.010/contract (+1.0c) AND held-out flagged mean < +0.010/contract [Argon estimate — basis: never hard-block a slice that remains materially profitable net of taker fees]. If neither bar clears on banked data (likely if LTP-proxy grading misses live news pickoff), hold ROTTEN_LEG_V2 as shadow-only into Window 1/2 until production tape validates it.

## Q5. Claimed-ROI Calibration

### Mandatory Pre-Calibration Audit (Why Mean Claimed ROI Is 8.44)

For a binary NO contract paying 1.00 at collateral cost c = Ask_NO + Fee, the mathematical ceiling on ROI is (1 − c) / c. Achieving a mean claimed roi_no_taker of 8.44 (+844%) [packet: §3] when implied mean collateral is ~$0.55 (0.1267 / 0.231 [packet: §3]) requires either (a) a subset of tiny-Ask_NO rows (c < 0.106, i.e., < 10.6c [packet: §3] algebraic bound) producing 20×–90× claimed ROIs that explode the arithmetic mean, or (b) a denominator/scaling bug in roi_no_taker. Before fitting any calibrator, verify the roi_no_taker formula in code and log the median, p90, and p99 alongside the 8.44 mean [packet: §3].

### Selected Functional Form: Winsorized Log-Compressed Empirical-Bayes Linear Shrinkage

Why NOT Isotonic Regression: On n = 533 fires (15 close days [packet: §3]), isotonic regression creates jagged step plateaus (causing ranking ties in Q1) and enforces global monotonicity that the data likely violates at the extreme tail—where the highest claimed ROIs (+300% to +1,000%) represent broken legs whose realized ROI bends downward (the same upper-tail collapse documented in Q4 Condition B).

Adopted Functional Form:

Bounded Log Transform (Kills Denominator Explosion):
x_i = ln(1 + min(max(roi_claimed,i, −0.50), R_max)), R_max = 2.00 [Argon estimate — basis: capping input at +200% prevents tiny Ask_NO outliers from dominating slope estimation while preserving rank order below the cap].

Pooled Base Curve (Piecewise Linear with Hinge at Blade 3 Floor 0.030 [packet: §3]): Fit ridge-regularized weighted least squares (weighted by collateral c_i so predictions target collateral-weighted ROI [packet: §2]):

μ̂_pool(x_i) = α̂_pool + β̂_1 · x_i + β̂_2 · max(0, x_i − x_0.030) where x_0.030 = ln(1.030). Add a non-monotonicity check: bin fires into quartiles of x_i; if the top quartile (Q4) realizes lower collateral-weighted ROI than Q3, clamp x_i at the Q3 boundary (x_cap) for ranking so broken extreme claims never outrank clean high-edge fires.

Hierarchical Per-Family Empirical-Bayes Shrinkage:
ROI^cal(i, f) = w_f · μ̂_f(x_i) + (1 − w_f) · μ̂_pool(x_i), w_f = 0 if n_f < 30; n_f / (n_f + k_0) if n_f ≥ 30; k_0 = 100 settled fires [Argon estimate — basis: yields 50% family weight exactly at the Q6 n=100 trust floor and shrinks noisy small-family curves toward the pooled curve].

Hard Output Ceiling: Clamp ROI^cal ≤ +0.50 (+50.0%) [Argon estimate — basis: anchored near the +39.7% cap-free realized ROI in §3 plus modest top-quartile headroom].

Cold-Start Sizing Haircut (Banked LTP-Proxy → Live): Until Window 1 production tape replaces the banked LTP-proxy prior, multiply ROI^cal by 0.50× when used for capital sizing (preserving 100% of rank order for Q1) [Argon estimate — basis: discounts LTP-proxy optimism noted in §2 without altering relative rankings].

### Estimation Population & Update Cadence

Estimation Population: All fully evaluated settled combos (2,068 in the banked pull [packet: §3]; N_eval >= 1,500 in production [packet: §2]) with counterfactual settled grades—NOT fires-only (533) and never admitted-only (188) [packet: §3].

Why: Admitted-only (188) bakes in first-come selection bias (+23.1% vs +39.7% [packet: §3]). Fires-only (533) truncates the predictor below +3.0%, inflating intercept error near the Blade 3 boundary. The hinge knot at 0.030 [packet: §3] lets the 1,503 sub-bar rows [packet: §3] anchor the intercept without distorting the above-bar slope.

Update Cadence:
- Strictly frozen inside each 14-day judgment window [packet: §2] (zero mid-window refitting, honoring our fit-set invariance and pre-registration discipline).
- Refit only at window boundaries (14-day cadence [packet: §2]) on an expanding walk-forward bank of strictly settled production-tape N_eval rows (transitioning to a 60-day rolling window once > 60 live days accrue [Argon estimate — basis: balances estimation stability against forward market decay]).
- Retire the banked LTP-proxy prior completely once Window 1 accrues N_eval >= 1,500 production-tape evaluations [packet: §2].

## Q6. Per-Family Trust Floors

### Family Assignment Rule for Multi-Leg Combos (2–4 Legs [packet: §3])

Classify constituent legs into primary families (NBA_PROP, NHL_PROP, NFL_PROP, GAME_LINE [packet: §3]).

- Pure-family combo: Assigned directly to its family f.
- Mixed-family combo: Inherits the minimum trust status (weakest-link rule) among its constituent legs—because a single uncalibrated leg can manufacture the combo's claimed edge (Q3/Q4), the combo cannot be more trustworthy than its least-trusted leg.

### Trust Floor & Basis

Minimum Family Trust Floor: n_family >= 100 settled fires (or >= 250 fully evaluated combos) across G_family >= 7 distinct game days [Argon estimate — basis: at the ~67.6% NO win rate observed on admitted fires (127/188 in §3), binary-outcome standard errors are still wide at n<100: a 100-fire family gives roughly ±4.9pp [Argon estimate — basis: binomial SE at p≈0.676] on its NO win rate, the minimum precision for a stable family intercept; G_family >=7 prevents a single 2–3-day hot streak from certifying a family].

### Treatment Below the Trust Floor (De-Ranked on Pooled Calibration — Not Excluded)

| Family Regime | Calibration Curve Used | Q1 Admission Ranking Treatment | Cap Tier Eligibility |
|---|---|---|---|
| Trusted (n_f >= 100 fires AND G_f >= 7 days [Argon estimate]) | Hierarchical EB (weighted by w_f [Argon estimate]) | Full weight (τ_fam = 1.00) | Tier A ($10) & Tier B ($5) [Argon estimate] |
| Untrusted / Accruing (n_f < 100 fires OR G_f < 7 days [Argon estimate]) | Pooled global curve (below n_f = 30; smooth EB for 30 <= n_f < 100 [Argon estimate]) | De-ranked (τ_fam = 0.75, 25% penalty [Argon estimate]) | Capped at Tier B ($5/combo) [Argon estimate] |
| Circuit-Broken / Excluded (n_f >= 50 fires, G_f >= 5 days, realized mean <= -0.020/contract [Argon estimate — basis: stops active bleed before n=100 while avoiding tiny-sample kills]) | Excluded from live admission | Shadow-Only (0 admission) | $0 until diagnosed |

Why de-rank rather than exclude below floor: Hard-excluding families below n = 100 creates permanent sample starvation (especially for NFL props, which accrue only 2–3 game days per week [Argon estimate — basis: NFL weekly schedule]). De-ranking by 0.75× and capping at $5 protects congested slates (like Oct 23 [packet: §3]) from uncalibrated families while allowing steady accrual on lighter slates.

## Q7. Interaction with the Frozen Protocol

[REVISION OF RUL-20261118 Q1(d) — Governance Scope Clarification for Window 2: clarifies what counts against the 2-parameter ADJUST budget; Window 1 frozen bars remain 100% untouched [packet: §2]]

Changing admission ordering (Q1), cap structure (Q2), and calibration (Q5) materially alters which subset of the 533 fires becomes the 188 admitted — and therefore the realized mean (+0.1267/contract (188 admitted) and +0.2388/contract (533 cap-free) [packet: §3]). Calling those changes unconditionally "free" after observing Window 1 outcomes would violate the anti-overfitting intent of the 2-change ADJUST cap [packet: §2]. Conversely, forcing 3+ interlocking portfolio-plumbing fixes (that were already diagnosed on banked data before Window 1 started [packet: §1, §2]) into a 2-knob signal budget would paralyze Window 2 with known broken FIFO caps.

### Unambiguous Pre-Registration Rule for Window 2

Dual-Ledger Grading (Mandatory in Both Window 1 and Window 2): Report every RUL-20261118 statistic (mean net P&L, game-day-clustered 95% lower CI, collateral-weighted ROI, win-rate calibration [packet: §2]) on two parallel ledgers:

- Ledger A — Cap-Free Fire Set (Signal Quality): All combos passing Blade 3 (ROI >= +3.0%, edge >= 0.025 [packet: §3]).
- Ledger B — Admitted-After-Caps Set (Executable Portfolio): The cap-admitted subset (primary PASS/KILL ledger).

Exact Accounting Against the 2-Parameter ADJUST Budget [packet: §2]:

Counts AGAINST the 2-change budget (Signal-Selection / Fire-Set Changes): Any change that adds or removes combos from Ledger A — including moving Blade 3 thresholds (ROI >= +3.0%, edge >= 0.025 [packet: §3]), changing leg-count bounds (2–4 [packet: §3]), promoting Q4 ROTTEN_LEG_V2 to a hard block, or adding a Q6 hard family exclusion. Each such change consumes 1 of the 2 allowed ADJUST slots.

Counts as 0 against the 2-change budget (Pre-Registered Portfolio Architecture Package): The bundled Q1 (admission ordering) + Q2 (cap structure) + Q5 (calibration) + Q6 (trust floors, de-rank-only, 0.75× haircut) machinery sits outside the 2-change Blade 3 budget if and only if all three conditions are met:

1. Locked Pre-Window-1: Every parameter and estimator formula in Q1, Q2, Q5, and Q6 is committed to the Window 2 pre-registration document before Window 1 begins [packet: §1], with zero post-hoc manual re-tuning to Window 1 P&L; Q5 coefficients may be fit mechanically on Window 1 N_eval rows using the locked formula only).
2. Shadow-Logged During Window 1: The full Window 2 portfolio package runs in read-only shadow on Window 1's live fire stream, logging every would-have-admitted combo (Ledger B-shadow) alongside actual Ledger A and Ledger B outcomes, so its counterfactual P&L is auditable before deployment.
3. No Simultaneous Confounding on an Admission-Only Failure: If Window 1 ends in ADJUST because Ledger A (cap-free) clears PASS (>= +2.0c / >= +2.25% [packet: §2]) while Ledger B (admitted) misses, then consume 0 Blade 3 changes and deploy only the pre-registered Q1+Q2+Q5+Q6 Portfolio Package in Window 2 so Window 2 cleanly isolates the cap/ordering fix.

Branch Outcomes Summary:

- Window 1 = PASS: Window 2 opens as a planned v2 Architecture Upgrade (ADJUST budget does not apply); the pre-registered Q1+Q2+Q5+Q6 package ships with Blade 3 unchanged.
- Window 1 = ADJUST: The pre-registered Q1+Q2+Q5+Q6 package ships at 0 budget cost (subject to the three lock conditions above), leaving up to 2 slots strictly for Ledger A signal/hard-block adjustments (0 slots used if Ledger A already passed). Any post-Window-1 tweak to Q1/Q2/Q5/Q6 parameters voids the exemption and consumes 1 ADJUST slot per tweaked parameter.
- Window 1 = KILL: Protocol terminates [packet: §2]; Window 2 machinery is not deployed to rescue a killed signal.
