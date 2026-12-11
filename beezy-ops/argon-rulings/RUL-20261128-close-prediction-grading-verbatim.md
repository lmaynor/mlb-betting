# RUL-20261128 — Close-prediction grading conflict (Argon/Neon consult)

- Consult run: Sat Nov 28, 2026, 1:01-1:10 AM CST (runtime-measured), Gemini web UI,
  Beezy.FYI notebook, new chat https://gemini.google.com/app/7f2f8db41c93967f,
  model "Deeper analysis (Neon)" at High thoroughness.
- Packet: ~/workspace/beezy/modeling-refinement-packet-2026-11-28.md
- Verbatim response below, saved before any summary per the reviewer skill.

---

Realized bet-rule CLV governs close-prediction promotion, subject to recalibrated close-target accuracy hygiene bars and a mandatory pre-Phase-2 audit for intraday timestamp leakage and calibration-only attribution. The original Stage 1 log-loss bars (+0.0015 vs. open / +0.0005 vs. calibration-only) are vacated for close-prediction models because they were scaled for outcome fair-value models and sit near the theoretical clairvoyant ceiling for open-to-close moves. Under the recalibrated regime, NHL SOG and NHL Assists remain hard-killed, NBA Rebounds advances conditionally (pending two zero-cost Fold 2 diagnostics), and NBA Points sits in diagnostic HOLD—not retroactively passed, because Fold 2 has already been inspected.

1. Governing Grade and Pre-Registered Bars for Close-Prediction Models

For an open-to-close predictor around p ≈ 0.50, expected paired log-loss gain over the open is bounded above by the clairvoyant oracle ceiling:

E[D_KL(p_close ∥ p_open)] ≈ 2 Var(p_close − p_open)

If typical open-to-close movement has SD ≈ 2.5–3.5pp, an oracle that knows the exact future close earns only +0.00125 to +0.00245 nats. Requiring +0.0015 nats vs. open (and +0.0005 over a calibrated open) mathematically guarantees false kills on real open-to-close signals.

Governing rule: Realized bet-rule CLV governs economic advancement, gated by (1) close-target global accuracy/calibration hygiene bars, (2) a calibration-only bet-rule control subtraction (essential because 85%–93% of Fold 2's NBA log-loss gain came from calibration-only, not features), and (3) a fired-slice outcome-consistency floor to block stale-line traps. Because Fold 2 is now inspected, these bars are pre-registered for the clean rerun / forward lockbox and Phase 2, not used to retroactively declare Fold 2 a pass.

Gate Layer | Metric | Pre-Registered Bar (Walk-Forward Fold) | Pre-Registered Bar (Forward Shadow) | Rationale / Basis
1. Global Close Accuracy (Hygiene) | Paired ΔLL_open (vs. raw open) | ≥+0.00020 nats, Oracle KL-Capture ≥10%, z≥3.0 | ≥+0.00020 nats, z≥2.0 | Scales to achievable open-to-close variance; prevents noise models (+0.000008) from slipping through
2. Feature Value-Add (Hygiene) | Paired ΔLL_calib (vs. calibration-only) | ≥+0.00005 nats AND z≥3.0 | >0.00000 nats AND z≥1.65 | Separates real feature signal (Rebounds +0.000099) from noise (SOG +0.000024). Failing this while passing CLV reclassifies the strategy as a zero-feature opener-shade rule.
3. Close-Target Calibration | Close-target slope & ECE | Slope ∈[0.85,1.20], ECE_close ≤0.008 | Slope ∈[0.80,1.25], ECE_close ≤0.010 | Tighter than outcome slope because continuous close targets have far lower residual variance
4. Primary Economic Gate (CLV) | Mean EV-at-close & Prob CLV (fired bets) | EV-at-close ≥+2.00% (95% lo CI >+0.50%); Prob CLV ≥+1.00pp (lo CI >0.00pp) | EV-at-close ≥+2.00% (lo CI >+0.25%); Prob CLV ≥+1.00pp | Stricter than the +1.50% multi-book exchange bar because single-book openers carry higher stale-trap risk
5. Control Attribution | Full GLM vs. Calibration-Only Bet Rule | Full rule beats calib-only by ΔEV≥+0.50% (or adds volume with marginal EV≥+2.0%) | Same | Prevents shipping injury/rest/form complexity if all CLV comes from opening-book shade
6. Outcome Consistency (Anti-Trap) | Fired-slice win rate vs. p_close; Panel excess ECE | ȳ_bet − p̄_close,bet ≥−3.0pp (kill if ROI 95% hi CI <0% at n≥100); ECE_out(p̂)−ECE_out(p_close)≤+0.005 | Same | Catches stale-line winner's curse without punishing a close predictor for closing-market seasonal bias
7. Sample & Fire Rate | Minimum n, game days G, weekly cadence | n_bets ≥50 across G_bet ≥35 days (panel N≥10k, G≥100); cadence ≥1.0/wk if EV ≥+4.0% (else ≥3.0/wk) | n_bets ≥50 across G_bet ≥25 days (pooled across active NBA families if single-family takes >16 weeks) | Drops the arbitrary 5/week per family kill bar; preserves high-margin sniper signals while requiring statistical power

All CIs use the repository's two-sided 95% game-day-clustered Student-t estimator on G−1 degrees of freedom.

Disposition of Fold 2 under this framework (diagnostic read, not retroactive pass):

NBA Rebounds: Clears global accuracy (+0.000675), feature gain (+0.000099), close-target slope (0.987), CLV (+8.25%, z=4.34), outcome ROI (+30.78%), and volume (n=92, 2.73/wk at EV >= +4%). Advances conditionally once the three Fold 2 diagnostic checks in Section 5 pass.

NBA Points: Clears close-target slope (1.181) and CLV (+6.06%), but misses ΔLL_calib (+0.000029 < +0.00005), misses n≥50 (n=34), and carries the unresolved 3.800 outcome slope. HOLD / Diagnostic Quarantine (neither killed nor promoted).

NHL SOG & NHL Assists: HARD KILL (both miss accuracy bars and post negative EV-at-close: -1.73% and -10.29%).

2. NBA Points: The 3.800 Outcome Calibration Slope

Ruling: The 3.800 global outcome slope does NOT automatically disqualify NBA Points as a close predictor—it triggers a mandatory benchmark check rather than an automatic kill.

By the law of iterated expectations, if logit(p_close) ≈ 1.181 ⋅ logit(p̂) + ε and the closing market p_close is calibrated for binary outcomes Y, then logistic attenuation forces the expected outcome slope of p̂ to be strictly ≤1.181, never 3.800. Furthermore, a slope >1 indicates under-confidence (predictions too close to 0.50), not the over-confidence (slope <1) that creates winner's curse.

Observing outcome slope = 3.800 alongside close-target slope = 1.181 and a tiny ECE = 0.0015 on n = 18,407 means one of three specific things happened:

Range compression (most likely): NBA Points lines are high-count continuous props where books adjust the .5 point number rather than the juice, packing almost all p̂ tightly around 0.50. Since SE(β̂_outcome) ≈ 2 / (√n · SD(logit(p̂))), if SD(p̂) ≈ 0.003–0.005 (SD(logit(p̂)) ≈ 0.012–0.020), the standard error of the outcome slope explodes to ±0.74 to ±1.23, making 3.800 noisy denominator blow-up rather than real miscalibration.

Closing-line outcome slope anomaly: p_close itself has an outcome slope near ~3.2 on Fold 2 (due to the same compression or seasonal outcome variance), in which case your model is faithfully matching its target.

Metric/specification bug: Outcome slope was computed on a mismatched scale (e.g., residual vs. full logit) or driven by a handful of extreme high-leverage rows.

Replacement check (run immediately on Fold 2 before deciding Points's fate):

Benchmark-Relative Outcome Slope: Report outcome_slope(p_close), SD(logit(p_pred)), and the game-day-clustered 95% CI for outcome_slope(p_pred) on the exact same 18,407 rows.

Clear if the 95% CI of outcome_slope(p_pred) includes 1.0 OR outcome_slope(p_pred) sits within 2 SEs of outcome_slope(p_close).

Hard Kill / Bug Audit if outcome_slope(p_close) ≈ 1.0 with a tight CI while outcome_slope(p_pred)'s 95% CI excludes 1.33.

Fired-Slice Outcome Check (Primary Guard for Close Predictors): Evaluate ȳ_bet − p̄_close,bet ≥ −3.0pp on the fired slice (replacing global outcome slope as the anti-trap check). Points's -4.15% ROI on n=34 sits well within 1 SE of its +6.06% EV-at-close, so n=34 is underpowered—keep Points in HOLD until it reaches n≥50 (or joins Phase 2's winner's-curse audit).

3. Fire Rate, Venue Selection, and Exact Execution Rule

Ruling: Accept low per-family volume (1.0–2.7/week) because EV-at-close (+6% to +8%) is high; do NOT blindly lower the threshold, do NOT straddle both sides, and do NOT route this single-book opener model to Kalshi RFQ as a primary pricer.

Why NOT blindly lower the threshold: Because the rule triggers on p̂_close − q_open,raw ≥ 1pp, it already clears ~2.4–3.5pp of single-side vig plus a 1pp buffer. You may inspect a marginal bucket sensitivity ([0.5pp, 1.0pp) evaluated separately from >= 1.0pp), and only lower to 0.75pp if that marginal bucket independently delivers ≥+2.5% EV-at-close without degrading outcome calibration. Never drop below 0.5pp on retail openers.

Why NOT bet both sides simultaneously: Evaluate both Over and Under independently so either side can qualify (if Phase 1 didn't already), but execute one-sided only per prop. Simultaneous two-sided quoting/taking on a vigged opener guarantees negative EV on at least one leg and repeats the two-sided adverse selection already ruled out on exchanges.

Why NOT Kalshi RFQ as the primary venue: Kalshi RFQ quotes intraday against active multi-book consensus and sharp taker flow. Here, 85%–93% of the model's log-loss gain is calibrating a single opening book, which disappears once multi-book consensus forms, and NBA Points carries weak historical blend signal and high late-scratch risk. The only legitimate Kalshi RFQ use for Phase 1 is feeding the feature-only directional residual on NBA Rebounds (stripped of opening-book effects) as a defensive toxicity/skew modifier—widening your ask when the feature residual predicts steam against your quote, never pricing aggressively off a single-book opener model.

Exact Venue and Rule to Run (post-Section 5 audit & Phase 2 Winner's-Curse gate):

Venue: Early-window taker on the exact tradeable soft recreational books and low-vig exchanges (Novig / ProphetX) verified in the is_open book-attribution audit.

Universe: NBA Rebounds first; NBA Points shadow-only until its HOLD diagnostics clear. Scale volume horizontally by testing the identical close-predictor architecture on NBA Threes (historically the strongest NBA prop alpha at c = +0.28, t = 8.3) rather than forcing low-edge bets out of Rebounds or dead NHL markets.

Execution Rule:

Score both Over and Under on live opening quotes (quote age ≤5 min, tradeable venue confirmed).

Fire one-sided when p̂_close − q_open,raw ∈ [+0.010, +0.080] (1.0pp floor; 8.0pp hard ceiling to block broken quotes and unpriced injury traps).

Require Phase 2 Open-Time Winner's-Curse Head to confirm positive post-adjustment outcome EV (p̂_outcome,H2 − q_open,raw ≥ +0.005).

Hard-veto any row with an unparsed late injury/starter status change between feature freeze and quote time.

4. Phase 2 Restructure and NHL Disposition

Yes—the single-book open makes the Winner's-Curse Residual Head the main event for NBA opening-line taking, and forces a split in Phase 2's structure.

In the original RUL-20261127 build, Head 2 relied on multi-book leave-book-out dispersion (gap_vs_second_best_book, prob_dispersion_iqr) to separate isolated stale traps from genuine mispricing. At open time (n_indep_books = 1), you have zero concurrent peer books. Every time Phase 1 flags a ≥1pp edge against a single opening book, you face binary adverse-selection risk: either the opener posted a lazy/shaded line, or the opener knows something your static features don't.

Adapted Phase 2 Architecture for the Open-Taking Track (NBA):

Merge Head 1 (open-time outcome fair) and Head 2 (winner's curse) into a single Open-Bet Outcome-Residual Head: Fix the base offset at z0 = logit(p̂_close^Phase 1) and train a heavily L2-regularized hierarchical GLM predicting binary outcome Y_side ∈ {0,1} on the residual Δz = f_θ(X_open).

Training slice (avoiding small-n overfit): Do NOT fit Head 2 on just the 34 or 92 fired bets. Fit on the broader candidate slice (all rows where p̂_close − q_open,devig ≥ +0.005, or p̂_close − q_open,raw ≥ −0.010) so the residual learner has thousands of rows to estimate book/skew/trap penalties cleanly.

Single-book trap features (replacing multi-book dispersion): open_book_parent_id × side, raw_open_hold, open_price_skew (|q_open − 0.5|), nonlinear spline/piecewise term on pred_close_minus_open (captures extreme-gap winner's curse), teammate_questionable_flag, hours_to_tip_at_open, and line_minus_player_l10_median.

Keep Original Multi-Book Head 1 Separate: Retain the simplex-constrained multi-book pooling Head 1 on the closing/intraday panel (n_books >= 3) strictly for Kalshi RFQ pricing, intraday dislocation screens, and auditing ECE_out(p_close)—do not conflate it with the single-book opener model.

NHL Disposition for Phase 2:

Open-to-Close Track (Phase 1 → Open-Time Head 2): Exclude BOTH NHL SOG and NHL Assists completely. Both failed Phase 1 with negative CLV (-1.73% and -10.29%); a winner's-curse filter cannot manufacture edge out of a negative-CLV signal.

Multi-Book Closing/Intraday Panel Track (if built separately for Kalshi RFQ / Novig):

NHL Assists: Exclude permanently. Historically negative best-price ROI (-0.3% across 16,403 bets), dead in Phase 1 (z = -12.21 vs. calib), and no live edge case.

NHL SOG: Keep eligible ONLY for the multi-book intraday/closing panel track, not the opener track. NHL SOG remains the strongest multi-book intraday dislocation and exchange surface (80.0% Novig coverage, +4.55% un-dragged consensus-confirm CLV, trained model beat Pinnacle close 0.6806 vs. 0.6823); Phase 1 only proved that BettingPros's single opener cannot be predicted from free pre-open features.

5. Five Readings of These Results You Need to Audit Immediately

Before writing a single line of Phase 2 code, run these five checks on the frozen Fold 2 file—items 1, 2, and 3 could completely change what you think Phase 1 actually found:

Audit Priority #1 — Intraday Timestamp Leakage Fits the Exact Numerical Fingerprint of Both NBA Families.
Your future-garble test guarantees zero leakage across future game days (post-cutoff). It does not automatically guarantee that same-day injury/lineup features were stamped strictly before the is_open quote timestamp. Check the math: if a same-day injury report posted at 1:30 PM leaked into a 10:00 AM is_open line on just 0.33% of rows (~60 player-games) with a 6pp line move, the global log-loss gain over calibration-only would be 0.0033 × 2 × (0.06)^2 = +0.000024 nats—producing tiny global feature gain (+0.000029 Points / +0.000099 Rebounds), tiny fire rate (34 and 92 bets), and massive realized CLV (+6% to +8%) on those exact rows. Mandatory pre-Phase-2 check: Verify feature_asof_ts <= is_open_ts on all 34 NBA Points and 92 NBA Rebounds fired rows (and drop/re-score any row where injury data arrived after is_open).

85%–93% of the NBA Log-Loss Gain Over Open Is Calibration-Only, Not Outside Features.

NBA Points: +0.000029 / +0.000397 = 7.3% from features (92.7% calibration-only).

NBA Rebounds: +0.000099 / +0.000675 = 14.7% from features (85.3% calibration-only).
We do not yet know whether the +6.06% and +8.25% EV-at-close comes from injuries/rest/form or purely from correcting a single opening book's systematic shade/offset. Run the identical >= 1pp bet rule on the calibration-only control model on Fold 2 and compare bet counts, CLV, and ROI head-to-head.

The Bet-Rule Arithmetic Shows You Are Heavily Firing on Plus-Money / Skewed Underdogs—Not Balanced Main Lines.

Because EV ≈ prob_CLV / q_taken:

At standard -110 (q = 0.524), +2.87pp prob CLV yields +5.48% EV-at-close (not +8.25%), and a 53.3% win rate yields +1.75% ROI (not +30.78%).

On NBA Rebounds, 8.25% / 2.87pp implies an effective average taken probability near q ≈ 0.35 (~+187), and 1.3078 / 0.533 implies average winning decimal odds of 2.45 (~+145).

On NBA Points, 6.06% / 2.67pp implies an effective average taken probability near q ≈ 0.44 (~+127).
Stratify all 34 Points and 92 Rebounds bets by opening book, Over vs. Under, and taken odds bucket (< -115, -115..+115, > +115). Verify (a) that Shin de-vigging at close vs. raw opening vig isn't manufacturing a plus-money artifact, (b) which exact book(s) supply BettingPros's single is_open row (and whether we can actually execute there—remember RES-10's BetMGM-specific Under pattern), and (c) treat Rebounds's +30.78% ROI as a ~+2 SE outcome overshoot over its +8.25% EV-at-close, not the true expected ROI.

NBA Rebounds's ECE_out = 0.0183 Kill Likely Blames the Model for the Closing Panel's Own Outcome Bias.
With n = 17,926 and close-target slope = 0.987, a 0.0183 outcome ECE is not sampling noise—it is a real ~1.8pp gap between predicted close and outcomes (likely an intercept shift, Shin vs. Power de-vig skew, or 2025–26 league rebound shift). Compute ECE_out(p_close) and mean(Y) - mean(p_close) on the same 17,926 rows before treating 0.0183 as a model failure; as established in prior single-book vs. multi-book calibration reviews, ECE gates must be benchmarked against the target panel's own floor.

Do Not Over-Read z = 16–20 as Economic Certainty.
Against binary outcomes Y, a paired log-loss gain of +0.000397 on n = 18,407 produces z ≈ √(n ⋅ ΔLL/2) ≈ 1.9, not 20.3. The z = 16–20 precision is strictly a property of scoring soft cross-entropy against continuous p_close (whose residual noise is ~10–20x smaller than Bernoulli outcome noise). The real precision of the tradeable claim is the bet-rule CLV z-score (z = 4.34 on Rebounds) and its outcome CI, and Fold 3's 7–10 day lockbox (0–6 bets) has near-zero power to validate a 1–3/week strategy on its own.

Run the timestamp-leakage audit, calibration-only bet-rule control, is_open book/odds stratification, and p_close outcome-calibration benchmark on the frozen Fold 2 artifact first. If NBA Rebounds survives all four cleanly, proceed straight into the adapted Phase 2 Open-Time Winner's-Curse Head on NBA Rebounds (plus an optional NBA Threes Phase 1 build), keep NBA Points in diagnostic quarantine until its slope and sample clear, and keep both NHL families out of the open-to-close build.
