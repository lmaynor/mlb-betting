RULING ID: RUL-20261203 (Five Partial Families Refit Design, Dec 3–13 Sequencing & Blend-Only Fleet Doctrine)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 3, 2026
FROZEN / CLOSED (UNTOUCHED HERE): NHL saves (Dec 6 read), NHL SOG v5 (forward grade running), CBB game lines (closed after 3 versions), NBA turnovers (venue probe).

1. Refit Designs & Holdout Decision Bars for the Five Partial Families

Every design below stays strictly bottom-up (zero market inputs or targets), prices every rung from one coherent count/margin distribution, and grades against genuinely takeable timestamped lines net of costs (CLV as witness only). All hyperparameters fit strictly < s.

1.1 NBA Steals (w = 0.26, bias = -1.65pp, dispersion check fails)

Diagnosis: w = 0.26 confirms real orthogonal mean signal. -1.65pp under-prediction of Overs plus dispersion failure on ultra-low discrete counts (0.5, 1.5, 2.5 rungs) indicates mis-specified count variance (Poisson under-dispersing bursty steal counts or failing to integrate T2 minutes variance + Jensen's shift across rungs).

What Stays Fixed: Core rate covariates (priors v2 player steal rate, T1 pace, opponent turnover profile), T2 3-regime minutes distribution, and full-rung ladder pricing (0.5, 1.5, 2.5+).

What Changes:

- Replace plain Poisson/static count dispersion with a Negative Binomial (or Conway-Maxwell-Poisson) count model integrated by quadrature over T2's 3-regime minutes distribution, fitting 1 global dispersion parameter phi and 1 multiplicative log-rate intercept delta_log_lambda strictly out-of-fold in count-parameter space (preserving exact monotonicity across all rungs without per-rung probability patching).
- Replace raw opponent total-TOV covariate with opponent live-ball turnover (steal-allowed) rate if not already separated from dead-ball turnovers.
- Pool into market via log-odds blend (logit(p_blend) = w * logit(p_model) + (1 - w) * logit(p_mkt)) to stop asymmetric tail distortion at 0.5 vs 2.5 rungs.

Holdout Verdict Bars (Same Holdout, All Priced Rungs):

PROMOTE (Blend-Only Shadow): |bias| <= 1.25pp (down from -1.65pp), dispersion check PASS (Pearson/PIT dispersion ratio in [0.90, 1.12], slope [0.88, 1.12]), ECE < 0.022, w >= 0.15 with 95% LB of blend LL uplift > 0, and positive net executable ROI/log-growth (net_edge >= +2.5c) on takeable timestamped lines.

KEEP PARTIAL: Dispersion passes AND |bias| <= 1.50pp with w >= 0.15, or clears 0.5/1.5 rungs while failing only an extreme < 0.15 / > 0.85 tail rung.

KILL: |bias| > 1.50pp OR dispersion still fails after NB/CMP + T2 quadrature + log-rate recentering, OR fixing bias/dispersion drops w < 0.15 (proving 0.26 was a mis-dispersion artifact).

1.2 NBA Blocks (All probability bars pass; blend floor fails at w = 0.11 vs. 0.15 floor)

Diagnosis: Clean calibration with w = 0.11 means the model is well-specified but collinear with market consensus (the panel already prices player baseline BLK/36 and minutes). It lacks orthogonal opponent/lineup rim-exposure features.

What Stays Fixed: The entire calibrated count distribution, T2 minutes quadrature, shrinkage parameters, and full-rung pricing (all probability bars already pass — do not break them).

What Changes (Strictly 3 Orthogonal Rim-Exposure Covariates in Log-Rate Space, Fit < s):

- opp_rim_fga_per_100 (from T4 spatial opportunity trunk — blockers cannot block 3-pointers; rim attempt rate swings block exposure ±30–40%).
- opp_blocked_rate_of_2pa (Empirical-Bayes shrunk opponent team rate of getting 2PA blocked).
- teammate_rim_protector_absent_min (from T3 — absent projected minutes of frontcourt teammates with >= 1.0 BLK/36).

Holdout Verdict Bars (Same Holdout, All Priced Rungs):

PROMOTE (Blend-Only Shadow): All existing probability bars HOLD (ECE < 0.022, |bias| <= 1.25pp, slope [0.88, 1.12]), fitted w >= 0.15 (+0.04+ lift over 0.11) with paired blend LL uplift >= +0.0015 (95% LB > 0), and positive net executable ROI/log-growth at takeable lines.

KEEP PARTIAL: w in [0.13, 0.15) with 95% LB of blend uplift > 0 and positive executable ROI (shadow-only; do not waive the 0.15 floor ad-hoc).

KILL: Adding T4 rim exposure + opp_blocked_rate + T3 frontcourt absence leaves w < 0.13 (or degrades probability calibration). Confirms the blocks market already prices rim exposure efficiently -> clean doctrinal kill.

1.3 NHL Skater Points (population passes; assists passes at w = 0.22; points fails at w = 0.04; copula dead heat)

Diagnosis: Since Points = Goals + Assists, Assists already passes at w = 0.22, and the copula was a dead heat, the Points failure (w = 0.04) lives inside the Goals marginal leg (noisy raw shooting-percentage SH% variance diluting clean Assists signal on NHL's sharpest prop market).

What Stays Fixed: The entire Assists model (w = 0.22) and T5 TOI/PP exposure trunk.

What Changes:

- Immediate Architectural Split: Decouple NHL Skater Assists from NHL Skater Points today so Assists (w = 0.22) promotes on its own track without being blocked by Points.
- Drop the Dead-Heat Copula: Remove the copula layer (zero gain, unneeded complexity); model conditional Goals and Assists jointly via shared T5 (5v5 TOI + PP1 TOI + team-scoring game factor) quadrature, which generates the physical G–A correlation natively and prices every rung (0.5, 1.5, 2.5+).
- Rebuild ONLY the Goals Leg Inside Points: First verify the standalone Goals leg blend weight w_goals; replace realized goal rates with T5 ixG (individual shot volume x per-shot danger model) x heavily shrunk multi-season (< s) career finishing multiplier + opponent goalie GSAx / team xGA.

Holdout Verdict Bars (Same Holdout, All Priced Rungs):

NHL Assists: PROMOTE immediately (already passes at w = 0.22), subject only to executable venue/fee liquidity check (spread <= 4c, depth >= $10).

PROMOTE NHL Skater Points: Points fitted weight jumps from 0.04 to w >= 0.15 (95% LB of blend LL uplift > 0), all probability bars hold (ECE < 0.022, |bias| <= 1.25pp, slope [0.88, 1.12]), and positive net executable ROI/log-growth across priced rungs.

KEEP PARTIAL (Points): w in [0.10, 0.15) with 95% LB > 0 and clean calibration (shadow-only while Assists runs live).

KILL NHL Skater Points (Keeping Assists Alive): ixG-shrunk Goals leg + shared T5 quadrature still yields w < 0.10 (or < 0.15 with non-positive net executable ROI). Proves the flagship Points market is too sharp net of costs.

1.4 NHL Blocked Shots (strong forward-holdout blend w = 0.31, raw bias passes, calibration intercepts do not transfer across split)

Diagnosis: Highest-upside fix in the fleet. Since raw bias passes and forward blend hits w = 0.31, non-transferring calibration intercepts come from (a) overfitting unconstrained post-hoc Platt/Beta intercepts to Fold-1 line/rung composition, and/or (b) temporal/arena drift in official NHL blocked-shot recording (±25–35% arena scorekeeper bias + seasonal defensive tightening).

What Stays Fixed: Core player/opponent blocked-shot rate model and T5 TOI quadrature generating w = 0.31 and passing raw bias; full-rung count distribution pricing (0.5, 1.5, 2.5, 3.5+).

What Changes:

- Lock Post-Hoc Logit Intercept to Zero (intercept = 0.0): Remove unconstrained post-hoc Platt/Beta intercepts; permit at most a 1-parameter bounded temperature scalar gamma in [0.85, 1.15] fit < s (eliminates split-overfit intercept shift directly).
- Add 2 Causal Environment Normalizers Inside the Generative Count Rate (< game_date):
  - Rolling 30-day causal league blocked-shot rate ratio (lg_BLK60_recent / lg_BLK60_train) to absorb seasonal/in-season scoring drift across splits.
  - Causal arena scorekeeper blocked-shot offset (M11 rink factor) shrunk toward 1.0 (k ~ 30 home games, < game_date) so rink-mix differences across splits do not shift intercepts.

Holdout Verdict Bars (Same Split / Forward Holdout, All Priced Rungs):

PROMOTE (Blend-Only Shadow — #1 Priority): Intercept transfer PASSES across both splits (|cal_intercept| <= 0.08 logits, |bias| <= 1.25pp in both splits, |bias_split2 - bias_split1| <= 1.00pp), ECE < 0.022, slope [0.88, 1.12], blend weight holds w >= 0.20 (95% LB > 0), and positive net executable ROI/log-growth (subject to venue liquidity check).

KEEP PARTIAL: Split bias drift shrinks to (1.00pp, 1.50pp] with w >= 0.20 (hold in forward shadow until drift settles).

KILL: Split bias drift remains > 1.50pp or forward |bias| > 1.50pp even with locked intercept = 0 + league-rate & rink-bias normalization (indicating unfixable non-stationary scorer feed noise), OR w drops < 0.15.

1.5 NBA Period Lines (partial across the board, no single named defect)

Diagnosis: "Partial across the board" typically means naive fractional scaling of full-game T1 lines (0.25 for 1Q, 0.50 for 1H), which smears starter-heavy 1Q, bench-heavy 2Q, 1H zero-OT totals, and wider period-line vig without producing one glaring blowup.

What Stays Fixed: Core T1 team efficiency and tempo engine.

What Changes (Diagnostic-Gated Two-Step Refit — Zero Blind Engineering):

Step 1 (<= 2 Hours Diagnostic Gate): Split the holdout explicitly into 1Q vs 1H, Spread vs Total vs ML, graded by SHARD_TAXONOMY v1.0 (B1, D2, E3) to isolate exact w, ECE, bias, and executable ROI per sub-market. If BOTH 1Q and 1H show w < 0.12 across spread/total/ML, STOP and KILL immediately without building Step 2.

Step 2 (ONLY if 1H or 1Q shows w >= 0.12 with a clear structural defect): Replace naive fractional full-game scaling with quarter/half-specific starter-vs.-bench PBP efficiency weights, strip OT mass out of 1H totals, and fit period-specific HCA (h_1Q, h_1H) and margin/total scales strictly < s.

Holdout Verdict Bars (Same Holdout):

PROMOTE (Sub-Family Specific — e.g., 1H only): Clears ALL Tier-2 bars (ECE < 0.022, |bias| <= 1.25pp, slope [0.88, 1.12]), w >= 0.15 (95% LB > 0), and positive net executable ROI/log-growth net of wider period-line costs.

KEEP PARTIAL: 1H clears while 1Q fails (promote 1H, kill 1Q).

KILL: Fails Step 1 (w < 0.12 on both 1Q and 1H) OR Step 2 fails w >= 0.15 / positive net executable ROI.

2. 10-Day Sequencing (Dec 3–13) Around Fixed Anchors & Small Dev VM (2 Fit Slots, ~3.2GB)

Order the five partial families strictly by (Expected Month-1 Lift x Speed to Fix) / VM Contention, never displacing the Dec 5–8 combos structural rebuild, Dec 6 saves read, or Dec 7–13 rebounds shadow race:

| Window | Slot 1 (Primary Dev VM / Anchor) | Slot 2 / Trading VM (Partial Families & Shadow) | Gate / Exit Artifact |
|---|---|---|---|
| Dec 3–4 | Finish T1–T4 trunks + tape_reader migration + 100-game < 900MB RSS stress test for combos MC | 1. NHL Blocked Shots refit (~0.5d, lightweight tabular; #1 priority at w = 0.31) 2. NHL Skater Assists split (~0.25d, instant promotion track) + NHL Skater Points ixG Goals-leg refit (~0.5d, drop copula) | Blocked shots intercept-transfer verdict; NHL Assists live-liquidity check; NHL Points keep/kill read — all closed BEFORE Dec 5. |
| Dec 5–6 | Combos structural rebuild (MOD-03e start, peak RAM priority) Dec 6: NHL Saves Gate Read (frozen mix, RUL-20261202-C 3-prong rule, read-only) | Fee/Capacity Wall Probe (<= 2h, zero RAM) across all 10 blend-only families + newly promoted NHL Assists / Blocked Shots (spread <= 4c, depth >= $10 on Kalshi/PMUS/rec books) | Saves Go/Kill; venue liquidity table ranking which blend-only families can actually print $ on Dec 14. |
| Dec 7–8 | Combos structural rebuild (MOD-03e completion) + full assists/threes shrinkage refits | Dec 7 START: Rebounds Shadow Race (Dec 7–13) (reb_shadow_arms.py on trading VM, zero dev-VM load) 3. NBA Steals refit (~0.75d, NB/CMP + T2 quadrature; runs Slot 2 after combos peak) | NBA Steals promote/partial/kill read; MOD-03e holdout read. |
| Dec 9 | (CBB-GL CLOSED — slot freed!) 4. NBA Blocks refit (~0.75d, T4 rim-exposure + opp_blocked + T3 frontcourt absence) | Rebounds shadow race (Day 3) + Tier 2 live-capture equivalence prep (>= 5 games for in-play) | NBA Blocks promote (w >= 0.15) or clean kill. |
| Dec 10–11 | Live NBA In-Play Canary (Dec 10–11, Tier 2 gated) + 5. NBA Period Lines 2-hour Step-1 diagnostic (Dec 10 AM ONLY) | Rebounds shadow race (Days 4–5). Only run Period Lines Step 2 (Dec 11) if Step 1 clears w >= 0.12 on 1H/1Q; otherwise kill Dec 10 AM. | Period Lines kill or 1H holdout read; in-play canary audit. |
| Dec 12 | Fleet Calibration & Executable-Price Audit (method_kill_ledger.json, full-rung checks, executable takeable ROI) | Rebounds shadow race (Day 6) | Frozen audit pack for every promotion candidate. |
| Dec 13 | Rebounds Shadow Read (Challenger_B1/B2 + 0.48 wall) & Final Fleet Promotions | Arm promoted Month-1 lanes cleanly for Dec 14 Month 1 open. | Final live roster locked ($302.47 bankroll allocation). |

3. Fleet Pattern Ruling (10 Blend-Only, 0 Standalone Holds): How Iteration Must Change

Ruling: YES — shift iteration and grading to an Orthogonal-Blend-First workflow immediately, while keeping model training 100% pure bottom-up (market NEVER an input or fitting target).

10 blend-only families and 0 standalone holds is not a defect; it is the mathematically expected steady state of a one-operator fundamental engine facing a 27-book sharp consensus that aggregates syndicate leaks, private news, and millions in handle. Under Bayesian information pooling (logit(p_blend) = w * logit(p_model) + (1 - w) * logit(p_mkt)), a bottom-up model with strictly positive orthogonal covariance with (y - p_mkt) creates genuine positive EV and Kelly log-growth at w in [0.15, 0.35] even when standalone LL(p_model) > LL(p_mkt).

What MUST Stay Unchanged (Non-Negotiable Doctrine)

- Never fit models on market residuals (y - p_mkt ~ X) and never feed p_mkt into training. Training directly on market residuals (i) breaks whenever book-panel membership or vig shifts, (ii) destroys coherent full-rung count distributions (making it impossible to price alt rungs where panel quotes are thin/absent), and (iii) blinds the model during pre-tip injury/lineup moves when the market lags.

Four Concrete Workflow Changes Effective Immediately

1. Demote Standalone Beat-the-Market to a Hygiene Check; Make Orthogonal Blend Lift the Primary Build Objective: Stop spending build-days chasing standalone parity (LL_model <= LL_mkt). Standalone grading now checks only structural hygiene (ECE < 0.022, |bias| <= 1.25pp, dispersion/PIT pass, full-rung monotonicity, line-free count OLS slope [0.85, 1.15], and s_model >= 0.80 * s_consensus). Every feature iteration is selected strictly on orthogonal lift (delta_LL(p_blend(w*)) and delta_w* — e.g., adding T4 rim-attempt exposure to NBA Blocks instead of tweaking baseline BLK/36 that the market already knows!).
2. Hold the w >= 0.15 Blend Floor Hard (Standardized via Out-of-Fold Log-Odds Pooling): Standardize all 10+ blend-only families on out-of-fold log-odds blending with w in [0.15, 0.40] (w_cap = 0.25–0.35 live). Do NOT lower the 0.15 blend floor: below w = 0.15, moving p_blend by +2.5c past fees requires a standalone disagreement >= +17c–25c, which concentrates firing almost entirely in extreme hallucination / missed-news states (C1 = EXTREME_DIVERGE > 10c) rather than clean structural edge.
3. Run the Executable Fee/Capacity Wall Probe on DAY 1 of Any Iteration: With 10 blend-only families already passing statistical bars 11 days before Dec 14, your binding bottleneck for $500/month is venue spread, depth, and takeable-line edge, not adding family #11. Every refit candidate (starting with Dec 5–6 probe above) must show >= 30 banked executable snapshots with spread <= 4c, depth >= $10, and positive net executable EV at takeable timestamped lines before earning a second iteration cycle.
4. Full-Rung Ladder Execution Advantage: Because your bottom-up count distributions price every rung coherently (whereas market panels are sharpest on the single main 50/50 rung and far thinner/noisier on adjacent alt rungs within [0.15, 0.85]), grade blend uplift and executable net ROI across the full [0.15, 0.85] priced rung ladder—that is where a w = 0.20–0.35 blend-only fundamental model earns its highest dollar ROI net of costs.
