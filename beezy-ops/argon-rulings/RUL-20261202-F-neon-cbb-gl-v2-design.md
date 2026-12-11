RULING ID: RUL-20261202-F (MOD-CBB-GL-v2 Feature Design, Ablation Bars & Build Sequence)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 21:30Z
DOCTRINE ANCHOR: Strictly bottom-up fundamental model; the 11,165-game closing archive is grading witness ONLY, never a model input or fitting target. Every addition ships only by clearing its pre-registered paired ablation bar across both folds (10,747+ price-graded games).

Forensic Read of the v1 Failure Shape: More than one-third (~0.0125 of the -0.0332 ML deficit) came from self-inflicted training overfits (rest -1.424 at t = -37, postseason -2.00, availability -0.0002, intercept +0.29), which degraded LL from 0.5339 (Ratings+HCA) to 0.5464. The remaining ~-0.0207 ML gap (and -0.0537 spread / -0.0362 total, slopes -0.03 / -0.08, spread bias +6.41pp, +3.8pp pick'em bias, monthly home residuals +4.9 Nov -> -3.1 Feb -> +4.5 Apr) has two root causes: (1) an inflated +6.09 HCA with no neutral-site 0.0 handling (causing the ~2-pt home-hot bias and absorbing early buy-game strength selection), and (2) an under-damped, un-decayed within-season rating core (3-game fixed prior weight chasing stale prior-season Torvik without blowout damping or shooting-luck stripping), driving the ~0.049 gap to final-season Torvik.

1. Ranking of Candidate Feature Families by Expected Gain Against Closing Price

(Adding missing family (h) Efficiency Target Hygiene — Blowout Margin Damping & Luck-Stripped xPPP, bundled into Tier 1 alongside (a).)

Rank 1 — Top — (d) Home Court Done Properly + Exact Neutral-Site Handling — Est. Gain vs. Close (Post-V2_0 Prune): +0.008 to +0.014 ML LL; +0.015 to +0.025 Spread LL — Highest gain per build-day. Eliminates phantom +6.09 (+4.09 postseason) HCA on neutral courts and shrinks true home HCA from 6.09 into ~3.2–3.8 plus shrunk team venue HCA. Directly kills +6.41pp spread bias, +3.8pp pick'em bias, ~2-pt home-hot bias, and ECE 0.0236 > 0.022.

Rank 2 — Top — (a) + (h) Within-Season State-Space Ratings Dynamics + Luck-Stripped / Margin-Damped Efficiency Core (xPPP) — Est. Gain: +0.008 to +0.015 ML LL; +0.015 to +0.025 Spread LL; +0.010 to +0.018 Total LL — Core alpha engine attacking the ~0.049 within-season gap. Replaces fixed 3-game blend with game-count-varying prior weight + recency decay + margin capping + luck-stripped xPPP (stripping opponent FT% luck and heavily shrinking 3P% defense) + asymmetric tempo control. Required to move spread (-0.03) and total (-0.08) slopes decisively positive.

Rank 3 — Top — (b) Player-Level Roster Construction, Returning Production & Continuity-Scaled Prior Variance — Est. Gain: +0.004 to +0.008 ML LL overall (+0.012 to +0.020 in Nov–Dec 0–11 games) — Fixes Transfer-Portal stale priors (+4.9 Nov residual). Explains why v1 collapsed prior weight to 3 games: unadjusted prior-season Torvik fails for portal rebuilds. Returning minutes + conference-adjusted transfer-in box-score priors + continuity-scaled Kalman prior weight directly unlock early-season accuracy (Month 1 = December).

Rank 4 — Tier 2 — (c) Four Factors Matchup Interactions & Pace-Control Interactions — Est. Gain: +0.001 to +0.003 ML/Spread; +0.005 to +0.010 Total LL — Secondary — build ONLY after Tier 1. Once xPPP luck-stripping is inside Rank 2, explicit matchup cross-terms (ORB% vs DRB%, TOV% vs press, FTR vs foul rate) mainly lift totals (-0.0362 baseline) rather than ML.

Rank 5 — Tier 2 — (g) Distribution Work (Heteroskedastic Margin Scale + Spread-Conditioned OT Total Skew) — Est. Gain: +0.002 to +0.005 Spread/Total LL — Build ONLY after Tier 1 fixes the mean. Polishing Student-t(nu=7, 12.25) or Normal(17.65) while spread slope is -0.03 and bias is +6.41pp wastes time. Once the mean tracks close, re-estimate pace-scaled margin sigma and add an explicit close-game OT mixture to totals (~7–8% OT in pick'ems adds +15 pts).

Rank 6 — Tier 3 — (e) Direct Rest & Travel (True Days Rest, MTE B2Bs, Venue Distance / Time Zones) — Est. Gain: +0.0005 to +0.0015 ML LL — Defer until post-price-parity. True CBB rest/travel magnitude (~0.5–1.0 pt on tournament B2Bs / multi-timezone flights) is tiny relative to the -0.0332 gap and carries proven overfit risk (v1 t = -37 disaster). Enforce strict bounded priors (`

[Parent note, Dec 2: the Rank 6 row ends mid-sentence in Neon's reply as displayed in AI Studio; the truncation is in the source, not in this copy.]

Rank 7 — Tier 3 — (f) Season-Phase & Game-Context Additive Terms (Conference / Tournament) — Est. Gain: ~0.000 (net negative risk) — Do NOT add standalone additive margin shifts. Verify first whether the +4.9 / -3.1 / +4.5 monthly home residual swing vanishes once neutral sites (#1), clean HCA (#1), dynamic ratings (#2), and roster priors (#3) are fixed. Only a multiplicative HCA_conf delta inside #1 is permitted.

2. Build Specs, Free Data Sources & Pre-Registered Kill Criteria (Top-Tier Families)

All ablations run sequentially from V2_0 (pruned v1 retaining ONLY ratings scaffold + single HCA, dropping rest, postseason, M17, intercept — expected baseline ~0.5339 ML LL). Every hyperparameter is fit strictly on seasons < s (standing cross-season rule); all SEs are paired across both folds (10,747+ price-graded games).

Top-Tier #1 — V2_1: Neutral-Site Zeroing + True Base & Shrunk Team HCA ((d))

What to Build:

Hard zero HCA on neutral courts: HCA_game = 0.0 whenever is_neutral == True (strict symmetry enforced: neutral P(A wins) == 1 - P(B wins), zero global intercept).

Non-neutral base HCA h_0 fit strictly on non-neutral training games < s (must land in physical ~3.0–4.2 pt range), plus an ablated h_conf_delta (conference vs. non-conference true home games).

Empirical-Bayes shrunk team venue HCA: h_team(i) = (n_home_i * h_raw_i + k_hca * h_0) / (n_home_i + k_hca) computed strictly on prior seasons < s (k_hca tuned < s, expected ~40–60 home games, capturing altitude/venue effects cleanly without overfitting).

Free Data Used: ESPN schedules/scores (neutralSite, homeTeam, conferenceCompetition) + historical game results (2019–2026). Zero market inputs.

Pre-Registered Kill Criterion (V2_1 vs. V2_0):

Mandatory Ship Bar (Base + Neutral): Paired ML LL gain >= +0.0050 (>= 3.0 * SE), paired spread LL gain >= +0.0100 (>= 3.0 * SE), absolute spread bias reduced from +6.41pp to <= 2.0pp, neutral-site mean residual within ± 0.50 pts, and monthly home-residual span (max - min across Nov–Apr, currently 8.0 pts) compressed by >= 40% (<= 4.8 pts).

Sub-Component Kill Bars: Keep h_team(i) and h_conf_delta ONLY if each individually adds >= +0.0010 paired ML or spread LL (>= 2.0 * SE) over uniform h_0 * (1 - is_neutral) without increasing ECE. Otherwise drop the sub-term.

Top-Tier #2 — V2_2: State-Space Within-Season Ratings + Margin-Damped Luck-Stripped xPPP ((a) + (h))

What to Build:

Blowout Margin Damping & Luck-Stripped Efficiency Target (xPPP): For every completed game (< target_game_date), construct:

Smoothly damped game efficiency (capping/Huber-damping game margin influence beyond ±20 pts so buy-game garbage time does not corrupt team ratings).

Box-score expected efficiency xPPP: compute offensive/defensive PPP from eFG%, TOV%, ORB%, FTR, replacing opponent FT% with league-average FT% (zero defensive skill) and shrinking game 3P% defense 70–85% toward shooter/league expectation (stripping 3PT variance). Blend y_eff = (1 - alpha) * damped_PPP + alpha * xPPP (alpha tuned < s).

Opponent-Adjusted State-Space / Time-Decayed Ridge Rating Engine (O_t, D_t, T_t): Replace v1's fixed 3-game blend with a daily causal (< game_date) opponent-adjusted solver parameterized by (k_prior, half_life_games, ridge_lambda) tuned strictly on seasons < s:

Prior weight scales naturally with effective games played (w_prior = k_prior / (k_prior + n_eff) with k_prior ~ 8–14 games-equivalent, NOT 3).

Exponential recency decay (half_life_games ~ 12–20) weights recent form over early November while maintaining opponent-adjustment consistency across the whole schedule graph.

Pace-Asymmetric Expected Tempo: T_game = w_slow * min(T_A, T_B) + (1 - w_slow) * max(T_A, T_B) (testing w_slow > 0.5 fit < s) feeding both margin scaling and total mean.

Free Data Used: Full game results & team box scores (FGA, FGM, 3PA, 3PM, FTA, FTM, ORB, DRB, TOV, PTS) + prior-season Torvik final ratings (2019–2026). Zero market inputs.

Pre-Registered Kill Criterion (V2_2 vs. V2_1):

Mandatory Ship Bar (Full Core): Paired ML LL gain >= +0.0060 (>= 3.0 * SE), paired spread LL gain >= +0.0120 (>= 3.0 * SE), paired total LL gain >= +0.0080 (>= 3.0 * SE); spread cover slope >= +0.35 (up from -0.03) and total slope >= +0.35 (up from -0.08); ML Tier-2 ECE < 0.022 and slope inside [0.85, 1.15].

Sub-Component Kill Bars: Ablate dynamic prior + recency decay, margin damping, xPPP luck-stripping, and w_slow pace asymmetry sequentially; kill any sub-component failing >= +0.0010 paired LL (>= 2.0 * SE) on its target market (ML/spread or total) or degrading ECE by > 0.0010.

Top-Tier #3 — V2_3: Player-Level Roster Continuity, Transfer-In Prior & Dynamic Prior Weight ((b))

What to Build:

Returning Minutes & Production (ret_min_pct, ret_val_pct): Match active season-s roster players to season-s - 1 box-score minutes and box-score efficiency (BPM/value proxy or free Torvik player file < s). Strict anti-leakage rule: Game 1 weights use pre-tip roster/prior-season minutes ONLY (never realized season-s minutes!); Games 2..N may use causal cumulative pre-game minutes < target_game_date.

Conference-Adjusted Transfer-In Prior (Prior_O_v2, Prior_D_v2): Translate transferring D-I players' season-s - 1 box-score value across origin-to-destination conference strength differential (translation curve fit < s), aggregate minutes-weighted returning + incoming player value, shrink unobserved freshmen/JUCO minutes to program/conference recruiting baseline, and blend with prior-season team Torvik (w_roster fit < s).

Continuity-Scaled Prior Weight: Replace constant k_prior with k_prior(i) = k_min + (k_max - k_min) * ret_min_pct(i) (low prior trust ~4–5 games for portal rebuilds; high trust ~12–15 games for high-continuity rosters).

Free Data Used: Free 2019–2026 box scores with player minutes (already in store) + free Torvik season/player files (2019–2026) + ESPN pre-tip rosters/schedules. Zero paid data, zero market inputs.

Pre-Registered Kill Criterion (V2_3 vs. V2_2):

Mandatory Ship Bar: Overall paired ML LL gain >= +0.0025 (>= 2.5 * SE) AND D3 = EARLY_NONCONF (0–11 games) paired ML LL gain >= +0.0080 (>= 3.0 * SE), cutting November mean home residual to |Nov_resid| <= 1.5 pts; zero mid/late-season drag (MID_CONF / LATE_TOURNEY paired LL delta >= -0.0005); Tier-2 ECE < 0.022, |bias| < 1.25pp.

Automated Leakage Assertion: CI test verifying max(player_stat_date) < target_game_date and zero use of realized full-season s minutes for Game 1 weights.

3. What v2 Must DROP From v1 (Besides Availability Delta M17)

Drop all five of the following immediately before starting V2_1:

Rest differential term (-1.424, t = -37 in training): Confirmed harmful proxy for season phase/scheduling selection; non-monotone; directly drove the ~0.012 out-of-sample LL collapse (0.5339 -> 0.5464).

Postseason indicator (-2.00): Broken offset attempting to patch +6.09 HCA on neutral tournament games while still leaving +4.09 phantom HCA. Replaced by exact is_neutral (HCA = 0.0).

Global intercept (+0.29): Violates neutral-site symmetry and distorts pick'em calibration (+3.8pp mid-band bias). Enforce exact zero intercept.

Fixed 3-game-equivalent prior weight: Overfits 3-game November noise to escape stale unadjusted priors; replaced by dynamic k_prior / (k_prior + n_eff) state-space updating.

Single unconstrained 6.09-point HCA constant: ~2.5 points above true CBB HCA; replaced by 0.0 neutral + ~3.2–3.8 base + shrunk team venue HCA.

(Hold Student-t(nu=7, 12.25) and Normal(17.65) frozen ONLY as a constant evaluation link during V2_0 -> V2_3 mean ablations so mean improvements are unconfounded; re-estimate both distributions out-of-time only after the mean clears its bars.)

4. Two-Item Build Sequence Before Re-Grading

If you can build only two things before re-grading against the 11,165-game closing archive:

First — Establish V2_0 (drop rest, postseason, M17, intercept) and build #1: Exact Neutral-Site Handling (HCA = 0) + True Base & Shrunk Team HCA (V2_1`).

Second — Build #2: Dynamic State-Space Within-Season Ratings with Margin Capping, Recency Decay & Luck-Stripped xPPP (V2_2`).

Why these two first (and NOT #3 Roster Continuity or #5 Distribution yet):

Maximum price-gap coverage with zero player-ID join risk: Together, pruning V2_0 (~+0.0125) + #1 (HCA/neutral) + #2 (state-space + xPPP) operate 100% on already-verified team box scores and ESPN schedules and attack ~85% of the -0.0332 ML / -0.0537 spread / -0.0362 total deficit across the entire season.

Strict dependency ordering: You cannot calibrate #3's continuity-scaled prior weight k_prior(i) until #1 removes neutral-site residual corruption and #2's dynamic solver exists; nor can you fit #5's margin/total distributions until #2 makes spread (-0.03) and total (-0.08) slopes positive.

Clean Go/Kill Decision Read Before Investing in Transfer Matching (#3): Re-grade V2_2 on the closing archive partitioned by SHARD_TAXONOMY v1.0 D3 (EARLY_NONCONF 0–11 vs. MID_CONF 12–25):

Proceed to #3 (Roster/Transfer Prior) ONLY IF V2_2 clears Tier-2 (ECE < 0.022, slope in [0.85, 1.15], |bias| < 1.25pp) AND achieves non-negative blend uplift vs. closing consensus (lower bound > 0) on D3 = MID_CONF (12–25 games)—proving the within-season engine is genuinely market-competitive and that #3 is the exact missing piece for early-season (Nov–Dec) alpha.

Kill CBB-GL for Month 1–2 IF V2_2 still posts negative blend uplift against the close across MID_CONF (12–25 games) even with clean HCA, neutral sites, recency decay, and xPPP—saving 3–5 build-days of player-transfer engineering and protecting core NBA launch lanes.

5. Final Ship Gate Summary (MOD-CBB-GL-v2)

No version of MOD-CBB-GL-v2 may enter shadow/live promotion unless the final build clears ALL of the following on both folds (10,747+ price-graded games):

1. Tier-2 Calibration: ECE < 0.022, probability slope in [0.85, 1.15], |bias| < 1.25pp (ML and spread).
2. Non-Negative Price Read (Binding): Paired ML log-loss vs. closing consensus >= 0.0000 OR optimal out-of-fold consensus blend p_blend(w*) (w* in [0.10, 0.35]) achieves strictly positive paired log-loss uplift vs. closing consensus with 95% lower bound > 0 (game-clustered SE) in both folds.
3. Directional Signal Integrity: Spread cover-probability slope >= +0.35 (no negative/flat slope like -0.03), neutral-site residual within ± 0.50 pts, and every shipped feature passed its pre-registered incremental ablation bar above.

---
Provenance (parent record): Consult run by Iggy via the standing AI Studio chat "Operational Review And Live Oversight", Gemini 4 Neon, Thinking Extra High, Grounding with Google Search OFF. Prompt sent Dec 2, 2026 ~14:03 CT; answer returned 14:08 CT. Saved verbatim by the parent Dec 2, 2026; the Rank 6 row truncation is in the source reply as displayed.
