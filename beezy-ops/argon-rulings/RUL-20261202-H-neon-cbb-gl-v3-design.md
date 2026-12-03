RULING ID: RUL-20261202-H (MOD-CBB-GL-v3 Architecture, MID_CONF / PICKEM Calibration Fix & Executable-Line Grading Contract)

TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 23:30Z

STARTING BASELINE (V3_0): Surviving v2 configuration (pruned v1 ratings core + repaired HCA/neutral handling: spread bias +6.41pp -> -0.26pp, spread gain +0.0161; ML -0.0209 ± 0.0018, spread -0.0237, total -0.0361 vs. closes).

PERMANENTLY DEAD (FORBIDDEN IN v3): Availability delta (3 null strikes), v2 state-space core as built (-0.0073, z = -4.37), any feature requiring true PBP shot coordinates (73% null + synthetic placeholders), and subscription height/class-year experience.

1. (a) MOD-CBB-GL-v3 Architecture: Role & Ranking of Four-Factor and Style Layers

Keep the surviving v2 opponent-adjusted efficiency spine + repaired HCA intact (do not rewrite the solver again). Layer the newly banked Four Factors (MAE = 0.0 across 65,180 team-games, poss = FGA + 0.44*FTA - ORB + TOV) and Style data (bench minutes %, minutes continuity, experience proxy) in four distinct architectural roles, ranked by expected gain against executable opening and closing lines:

Rank 1 — Four Factors -> Separate Opponent-Adjusted Luck-Stripped Rating Head (xPPP_O, xPPP_D)
Exact Contribution Beyond Efficiency Core: Compute daily causal (< t_eval) opponent-adjusted Adj_eFG_O/D, Adj_TOV_O/D, Adj_ORB_O/D, Adj_FTR_O/D. Reconstruct expected efficiency xPPP by replacing opponent FT% with league-average FT% (zero defensive skill) and shrinking defensive 3P% 75–85% toward league/shooter expectation while retaining full signal on 2P%, TOV%, ORB%, FTR, and 3PA/FGA. Blend as a regularized companion head (mu = w_eff * mu_eff + w_ff * mu_ff, weights fit < s) with the surviving v2 spine. Strips shooting-luck noise without touching the dead v2 state-space solver.
Pre-Registered Incremental Kill Bar (Paired vs. Preceding Base, Both Folds): Paired at-open ML/spread LL gain >= +0.0040 (>= 2.5 * SE) AND paired at-close ML/spread LL gain >= +0.0030 (>= 2.5 * SE); lifts PICKEM slope strictly above 0.756 (delta_slope >= +0.05) without worsening ECE.

Rank 2 — Style Layer (minutes continuity, experience proxy, bench minutes %) + 3PA/FGA -> Dynamic Prior-Trust Gate & Heteroskedastic Margin Scale Head
Exact Contribution Beyond Efficiency Core: NEVER enter as additive margin-mean shifts. Use in two structural places: (i) Prior-Trust Modulator: replace the surviving fixed 3-game Torvik prior weight with k_prior(i) = k_min + (k_max - k_min) * minutes_continuity(i) (high-continuity teams keep ~8–12 games of prior anchor; portal rebuilds shift rapidly to Four Factors at ~3–4 games); (ii) Epistemic + Style Margin Scale (sigma_game): scale predictive margin variance with bench minutes %, 3PA/FGA (play-type proxy), expected pace, and 1 / (gp + k_prior) — directly curbing PICKEM overconfidence (slope 0.756).
Pre-Registered Incremental Kill Bar (Paired vs. Preceding Base, Both Folds): Paired ML/spread LL gain >= +0.0020 (>= 2.0 * SE) overall (or >= +0.0050 (>= 2.5 * SE) in D3 = EARLY_NONCONF + PICKEM), pushing PICKEM slope into [0.88, 1.12] and pooled ECE < 0.022. Zero degradation in MID_CONF/LATE_TOURNEY (>= -0.0005).

Rank 3 — Four Factors -> Bounded Matchup & Tempo-Control Head (Primary Totals Fix)
Exact Contribution Beyond Efficiency Core: Zero-centered, L2-shrunk matchup cross-terms fit strictly < s: (Adj_TOV_O_A * Adj_TOV_D_B) (press havoc), (Adj_ORB_O_A * Adj_ORB_D_B) (glass dominance), (Adj_FTR_O_A + Adj_FTR_D_B) (foul-rate / clock-stoppage total driver), plus slower-team tempo asymmetry (T_game = w_slow * min(T_A, T_B) + (1 - w_slow) * max(T_A, T_B), w_slow > 0.5) modulated by bench minutes % (thin benches slow tempo). Directly attacks the -0.0361 total deficit.
Pre-Registered Incremental Kill Bar (Paired vs. Preceding Base, Both Folds): Paired Total LL gain >= +0.0050 (>= 2.5 * SE) (at-open AND at-close), moving total slope positive (>= +0.35); retain margin matchup terms ONLY if ML/spread paired LL adds >= +0.0010 (>= 2.0 * SE).

Rank 4 — Play-Type Shot Profile Proxy (3PA/FGA, FTA/FGA only)
Exact Contribution Beyond Efficiency Core: Restrict strictly to box-score 3PA/FGA and FTA/FGA inside Rank 1 (3P% luck weight) and Rank 2 (sigma_game variance driver). Do NOT build a separate PBP play-type shot-quality head — noisy ESPN play-type text proxies without real coordinates risk replicating DIG-01 overfitting.
Pre-Registered Incremental Kill Bar (Paired vs. Preceding Base, Both Folds): No standalone ship slot; audited strictly via Rank 1 & Rank 2 ablations above.

2. (b) Specific Fix for the MID_CONF / PICKEM Calibration Concentration

Forensic Mechanism: MID_CONF (ECE 0.0402, 49.1% of total error mass, bias +3.84pp) and PICKEM (ECE 0.0394, slope 0.756) share one overlapping root cause while blowouts stay clean:

1. Unmodeled Conference-Tier x Phase HCA Compression (+3.84pp bias): v2 fixed pooled spread bias to -0.26pp by averaging stronger non-conference / high-major home advantage against weaker true HCA (~2.4–3.0 pts) in conference play (MID_CONF) and lower-attendance mid-major arenas. On PICKEMs (CDF slope ≈ 3.1pp/pt), a +1.25-pt excess HCA produces +3.88pp bias (matching +3.84pp exactly), whereas on 20-point blowouts it is invisible (~0.3pp).

2. Weakly Connected Mid-Major Subgraphs + Constant Scale (0.756 slope): Inside MID_CONF, mid-major teams play closed conference schedules with noisy 3PT/FT% efficiency swings and zero epistemic variance scaling in Student-t(nu=7, 12.25), inflating predicted margins on true toss-ups.

Exact Three-Component Fix (Low-DOF, Strictly < s, Zero Per-Shard Refitting):

1. Hierarchical Conference-Tier x Phase HCA (3 parameters total): HCA_game = (1 − is_neutral) ⋅ (h_base + δ_conf ⋅ I(conf_game) + δ_tier(conf_tier_{s−1})) where conf_tier_{s-1} is a static 3-bucket prior-season Torvik conference strength tier (HIGH_MAJOR / MID_MAJOR / LOW_MAJOR, strictly < s, zero market input). Neutral courts remain strictly 0.0.

2. Luck-Stripped Four-Factor Anchor + Conference-Tier Rating Shrinkage: Replace raw-only margin means with the Rank 1 luck-stripped Four-Factor blend and apply a prior-season-fit shrinkage factor gamma_mid_major (<= 1.0, fit < s) to noisy low-connectivity mid-major rating diffs.

3. Heteroskedastic Epistemic + Style Margin Scale (sigma_game): σ_game^2 = σ_0^2 ⋅ (T_game / T_lg) + c_3pa ⋅ 3PA/FGA‾ + c_epist ⋅ (1/n_eff,A + 1/n_eff,B) where n_eff = gp + k_prior * minutes_continuity. Widens predictive scale automatically in low-continuity / mid-major / high-3PA toss-ups, pulling PICKEM slope from 0.756 toward 1.00.

Pre-Registered Kill Bar for the MID_CONF / PICKEM Fix: MID_CONF ECE 0.0402 -> <= 0.022 AND MID_CONF bias +3.84pp -> |bias| <= 1.25pp; PICKEM ECE 0.0394 -> <= 0.022 AND PICKEM slope 0.756 -> [0.88, 1.12]; BLOWOUT ECE degradation <= +0.0020.

3. (c) Complete Grading Contract Under the Executable-Line Standard

Honors the owner's Dec 2, 2026 executable-line ruling (at-open first-class, CLV as quality witness not gate, zero post-hoc cherry-picking) and our frozen SHARD_TAXONOMY v1.0 (RUL-20261202-E). All evaluations run strictly across both walk-forward folds (10,747+ games, parameters < s).

1. Timestamp & Executable-Price Integrity (Hard Precondition):
- Strict Feature Cutoff: Every box score, Four-Factor update, and style input scoring an opening signal at timestamp t_open MUST satisfy max(feature_ts_utc) < t_open (never merely < tip_off — prevents overnight box-score leakage into evening opens).
- Single-Book Takeable Ask Only: Grade at-open strictly at the banked single-book timestamped opening ask/price net of actual vig/taker fee (net_edge = p_eval_side - ask_open - cost). Multi-book cherry-picking or mid-price fill assumptions are forbidden.
- Clustered Inference: Compute game-clustered SEs (cluster = game_id) for log-loss/calibration and date-clustered SEs (cluster = slate_date_et) for ROI/Kelly log-growth (accounts for same-day slate correlation).

2. Prong 1 — Tier-2 Calibration Floor (Mandatory Gate on Both Open & Close Populations):
- Pooled ECE < 0.022, logistic calibration slope in [0.85, 1.15], |bias| < 1.25pp (ML, spread, total).
- Targeted concentration floors: MID_CONF |bias| <= 1.50pp, PICKEM slope >= 0.85.

3. Prong 2 — Primary Pass Gate: At-Open Executable-Line Prong (First-Class Gate):
Evaluated on the pre-registered firing rule (ask_open in [0.15, 0.85], net_edge = p_eval_side - ask_open - cost >= +0.025, quarter-Kelly sizing on frozen bankroll):
- Probability Accuracy vs. Open: Paired log-loss vs. devigged single-book open >= 0.0000 OR optimal out-of-fold open-blend p_blend(w*) (w* in [0.10, 0.35], fit < s) achieves strictly positive paired LL uplift vs. open with 95% lower bound > 0 in both folds.
- Executable Net Profit & Log-Growth (Binding): Across >= 300 triggered at-open bets (>= 100 per fold), net flat-stake ROI >= +2.0% (z_date_cluster >= +1.65, one-sided p < 0.05) AND realized quarter-Kelly mean log-growth > 0 in BOTH folds individually.
- Directional Signal vs. Open: Spread and total cover-probability slopes against opening lines >= +0.50.

4. Prong 3 — At-Close Witness & Sanity Prong (Quality Witness, Not the Pass Gate):
- CLV Quality Witness on At-Open Fires: Report mean CLV (p_close_devig_side - p_open_devig_side and p_close_devig_side - ask_open) on all at-open fires.
  - mean CLV >= +1.0c (95% LB > 0): standard >= 10 forward live shadow slates (>= 30 games, >= 12 REST-verified fires) before live arming.
  - mean CLV in [0.0c, +1.0c): elevated >= 15 forward shadow slates (>= 45 games, >= 20 fires).
  - mean CLV < 0.0c (profitable at open ONLY against closing consensus movement — high luck/timing-artifact risk): mandatory extended >= 20 forward shadow slates (>= 60 games, >= 25 fires) proving positive realized live ROI/LL before any real capital.
- At-Close Structural Floor: Pooled paired ML LL vs. closing consensus must improve from surviving v2 (-0.0209) to >= -0.0100 (spread/total >= -0.0120). Trailing the close by > 100 bps indicates a fundamentally noisy core regardless of open-line timing.

5. Slice Rules (SHARD_TAXONOMY v1.0) & Master Kill Criteria:
- Pooled Kill Binds: Failing Prong 1 (Tier-2 calibration) OR Prong 2 (At-Open Executable Gate) pooled kills MOD-CBB-GL-v3 globally across all shards — no shard carve-out may rescue a pooled loser (RUL-20261202-E).
- Defensive Shard Gating Only (Post-Pooled Pass): Once Prongs 1–3 pass pooled, grade all 13 active CBB shards (n_games >= 200, BH-FDR q <= 0.10). Exclude any shard confirming z_cluster <= -2.0 vs. open or |bias| >= 2.0pp (>= 2 SE) on >= 3 forward slates (>= 25 games).
- Master 2026–27 Kill Switch: If v3 fails Prong 1, Prong 2 (negative net ROI or negative Kelly log-growth in either fold), or the -0.0100 at-close sanity floor, kill CBB-GL permanently for 2026–27 (and do not let CBB v3 engineering displace core NBA Month 1 launch lanes before Dec 14).

4. (d) If Only ONE Increment Ships: Which One, and Why?

Ship Rank 1: The Opponent-Adjusted, Luck-Stripped Four-Factor Rating Head (Adj_eFG with 3P%-defense shrinkage + opp-FT% stripping + Adj_TOV + Adj_ORB + Adj_FTR, blended alongside the surviving v2 efficiency spine). (Run the zero-build at-open benchmark grade on surviving V3_0 simultaneously as its paired control.)

Why Rank 1 — and NOT the pure MID_CONF / PICKEM calibration fix alone:

1. Calibration alone cannot manufacture positive alpha: Surviving v2 lost on price and had negative blend uplift in EVERY shard—including BLOWOUTs, its best-calibrated shard. Rescaling HCA and sigma_game alone can pull ECE under 0.022, turning an uncalibrated loser into a well-calibrated loser; it adds zero new fundamental signal against the market.

2. Rank 1 attacks BOTH signal deficit and PICKEM over-dispersion in one shot: Built from 65,180 team-games already validated at MAE = 0.0, stripping opponent FT% luck and 75–85% of 3P% defensive noise injects the single largest genuinely orthogonal basketball signal available in free box scores—lifting ML, spread, AND total accuracy while simultaneously curing the noisy mid-major shooting swings that collapse PICKEM slope to 0.756.

3. Cleanest Go/Kill Read Under the New At-Open Standard: Pairing V3_0 vs. V3_0 + Rank 1 on the timestamped opening-line archive answers the decisive question immediately: does fundamental box-score Four-Factor efficiency beat CBB opening lines net of costs? If yes (clearing Prong 2 or landing within striking distance with residual error isolated strictly to MID_CONF +3.84pp bias), immediately stack Rank 2 (MID_CONF HCA-tier + minutes continuity prior/scale) to finish Tier-2 calibration. If no (even luck-stripped Four Factors fail to lift at-open ROI/LL cleanly), shut down CBB-GL immediately without sinking days into style/matchup plumbing.

Verified settings: Model: Gemini 4 Neon; Thinking level: Extra High; Grounding with Google Search: OFF.

---
Landed verbatim by the parent Dec 2, 2026 (consult run in the standing AI Studio conversation "Operational Review And Live Oversight"; browser task measured 5:09-5:14 PM CST; the ruling's internal date line reads 23:30Z, the measured completion was ~23:14Z).
