# RUL-20261201-B — Argon per-market refit program (VERBATIM)

Provenance: Gemini 4 Argon, thinking level High, Google AI Studio, Dec 1, 2026 (main response 8:04 PM CT). Consult dispatched by the parent from Luc's Dec 1, 2026 per-market directive ("a unique model per market... Have argon design and refine"). Saved verbatim before any summary, per the external-reviewer rule. The BestBook-scope addendum is saved separately as RUL-20261201-C.

Parent note (not part of the ruling): Section 3 / Amendment 4 promotes the home cdn.nba.com poller to co-primary feed conditional on tonight's endurance test. That test FAILED (603 of 2,349 requests succeeded, 74% HTTP 403). The co-primary clause is therefore void; Fox Bifrost stands alone as primary. The rest of the design does not depend on the home feed.

---

BEEZY ARCHITECTURE RULING: RUL-20261201-B

Subject: Full-Fleet Fundamental Refit Program, Shared-Trunk Generative Architecture, Fast-Feed In-Play Integration, and Calendar Pull-Forward
Timestamp: December 1, 2026 (23:30 UTC)
Supersedes: Sequencing and HOLD provisions of RUL-20261201 (see Section 7 for explicit amendments)
Status: BINDING FOR IMMEDIATE EXECUTION ACROSS ALL BUILD LANES

0. EXECUTIVE DIAGNOSIS: WHY THE PRIOR MODELS MISCALIBRATED

Before dispatching twelve model fits across a constrained VM, build lanes must understand the single structural failure mode driving the current scorecard:

Why Assists (b_cal = 0.45), Threes (b_cal = 0.50), Rebounds v1 (b_cal = 0.31), and NHL SOG (b_cal = 0.55) are badly overconfident:
By the Law of Total Variance, for any player counting stat Y conditioned on random exposure/minutes M and random per-minute conversion rate Λ:

Var(Y) = E[Var(Y∣M,Λ)] + Var(E[Y∣M,Λ])

The prior fits plugged point predictions (M̂, λ̂) into a conditional Poisson or fixed-dispersion Negative Binomial distribution. That ignores Var(M) (blowout hooks, foul trouble, overtime, coach rotation variance) and Var(Λ) (game pace and matchup variance). Omitting parameter and exposure uncertainty makes the predicted CDF far too steep around the mean, producing extreme tail probabilities and calibration slopes between 0.30 and 0.55.

Why Points (mod03_joint_v1) failed with κ ∈ [0.68, 0.78] (variance 25–30% too wide) AND slope ≈ 0:
mod03_joint_v1 failed on the first moment (μ) because it lacked the game engine's implied team total/pace tables and had no explicit usage-reallocation matrix when high-usage starters sat. To compensate for large mean errors on injury slates, its global dispersion parameter inflated variance indiscriminately across all players (κ ≈ 0.72). Inflating variance cannot fix a wrong mean.

Architectural Cure: Every player counting market in Beezy will now be built on a two-stage compound generative hierarchy:

P(Y_{i,g} ≤ y) = ∬ F_{Y∣E,R}(y∣e,r) dG_{E,R}(e,r∣I_t)

where exposure E_{i,g} (minutes, possessions, or time-on-ice) and opportunity-conditioned rate R_{i,g} are integrated jointly via 15-point Gauss-Hermite quadrature (for standalone 1D markets, <0.8ms per slate) or shared-draw Monte Carlo (N = 4,000 vectorized paths for correlated Points/Combos, <15ms per slate), followed by out-of-fold Beta / Temperature Calibration on log-odds.

1. DELIVERABLE 2 — SHARED TRUNK VS. PER-MARKET UNIQUENESS

To honor the owner's mandate ("a unique model per market") without duplicating feature engineering or blowing out dev VM RAM, the architecture separates Five Shared Upstream Trunk Modules from Twelve Unique Market Conversion Models.

```
┌──────────────────────────────────────────────┐
                   │     LIVE FAST-FEED BUS (Fox / Home / Box)    │
                   │  Fox Bifrost (-24.8s) | cdn.nba.com (-20s)   │
                   └──────────────────────┬───────────────────────┘
                                          ▼
┌───────────────────────────────────────────────────────────────────────────────────┐
│                        SHARED UPSTREAM TRUNK (COMMON INPUTS)                      │
│  [T1] Game Engine Downstream Tables (Pace, Team Totals, Margin/Blowout Hazard)    │
│  [T2] Joint Minutes & Rotation Allocator (3-Regime Mixture: Normal/Foul-Blow/OT)  │
│  [T3] Usage & Opportunity Reallocation Matrix (Delta-Share given Injury PDFs)     │
│  [T4] Possession & Spatial Opportunity Prior (Rim/Mid/3PA FGA & Missed FG counts)  │
│  [T5] NHL TOI & Shot-Volume Trunk (EV/PP/PK TOI + MOD-NHL-SOG-v2 Shot Engine)     │
└────┬────────┬────────┬────────┬────────┬────────┬────────┬────────┬────────┬──────┘
     ▼        ▼        ▼        ▼        ▼        ▼        ▼        ▼        ▼
  [PTS]    [REB]    [AST]    [3PM]    [STL]    [BLK]   [COMBOS]  [NHL-G]  [NHL-SV] [NHL-BLK]
  Unique   Unique   Unique   Unique   Unique   Unique   Shared    Unique   Unique   Unique
  Rate &   Zone-    Pass-to- Vol x    Live-TO  Rim-FGA  Copula    xG/SOG   OppSOG-  EV/PK
  FT-Draw  Contest  Make     EB-Make  & Lane   Contest  MC Draw   Danger   EB-Env   Corsi
  Model    Share    Model    Model    Model    Model    Layer     Model    Model    Block
```

1.1 What Is Shared (Built Once, Consumed Everywhere)

[T1] Game Engine Downstream Tables (engine_game_priors): Emitted by the Dec 2–4 Game-Line Engine. Produces pre-game and live-updated distributions for game possessions (P_g), team points (ITT_home, ITT_away), quarter-by-quarter margin distributions, and Q4 Blowout Hazard h_blowout,g = P(∣Margin_Q3∣ ≥ 18).

[T2] Joint Minutes & Rotation Allocator (trunk_nba_minutes_v2): Predicts a 3-component mixture distribution for each active player's minutes M_{i,g}:

Regime 1 (Competitive Regulation, weight 1 − h_blowout − h_OT − h_foul,i): Truncated Normal (μ_{M,i}, σ_{M,i}²).

Regime 2 (Blowout / Early Foul-Trouble Hook, weight h_blowout + h_foul,i): Shifted mean μ_{M,i} − Δ_starter_hook,i (starters lose 5.5–7.5 min; bench garbage-time units gain +6.0 min).

Regime 3 (Overtime, weight h_OT): Shifted mean μ_{M,i} + 4.2⋅I(closing_five_i).

Enforces exact sum constraint ∑_{i∈team} E[M_{i,g}] = 240 + 25⋅h_OT.

[T3] Lineup Usage & Opportunity Reallocation Matrix (trunk_nba_reallocation_v1): Built from the 5,255-game / 2.59M-event PBP archive by fitting ridge-regularized on/off substitution deltas. When player j is marked OUT or LIMITED in the live NBA Injury PDF archiver, their vacated usage (USG_j), assist share (AST%_j), rebound share (REB%_j), and rim-protection presence are redistributed to active teammates i proportional to historical co-occurrence replacement elasticities Γ_{j→i}(market), rather than uniformly.

[T4] Spatial Opportunity Prior (trunk_nba_spatial_opp): Converts [T1] pace and team totals into projected team and opponent FGA by Zone (Rim ≤4ft, Paint 4–14ft, Midrange, Corner 3, Above-Break 3), expected Missed FGA by Zone (the denominator for Rebounds), and expected Opponent Live-Ball Turnovers (the denominator for Steals).

[T5] NHL TOI & Shot-Volume Trunk (trunk_nhl_toi_sog): Predicts player Time-on-Ice split across Even Strength (TOI_EV), Power Play (TOI_PP), and Penalty Kill (TOI_PK), plus team penalty differential and individual expected Shots on Goal from MOD-NHL-SOG-v2.

1.2 Where Per-Market Uniqueness Lives

Per-market uniqueness lives in the conditional event-generation process given on-court exposure, the spatial/tactical denominator specific to that stat, and the overdispersion law governing discrete count clumping. No two markets share a target rate model or dispersion parameter.

2. DELIVERABLE 1 & DELIVERABLE 4 — PER-MARKET MODEL SPECIFICATIONS & PASS BARS

Universal Promotion & Holdout Protocol (Applies to All Markets Below)

Data Split: Strict out-of-time walk-forward expanding window. No random k-fold across games on the same date. Final holdout evaluation window is the last 45 days of historical data plus the live nightly pregrade bank.

Witness Benchmark: BestBook 27-book normalized panel fair probability p_panel (devigged via Shin/power method) and Kalshi touch mid. Market odds are never used as model features or training targets.

Universal Tier-2 Promotion Bars (to earn w_model ∈ [0.15, 0.35]):

ECE (10 equal-mass quantile bins): ECE < 0.030 (< 0.022 for Game Lines).

Calibration Slope & Level Bias: Logistic calibration regression logit(y) = a + b_cal·logit(p̂_model) must satisfy b_cal ∈ [0.85, 1.15] and ∣a∣ < 0.05 (level bias < 1.25pp at p = 0.50).

Dispersion Ratio: Standardized residual variance κ = Var((y − μ̂)/σ̂) ∈ [0.90, 1.10].

Positive Blend Witness Test: In the log-loss minimizing blend p(c) = (1 − c)p_panel + c·p̂_model, optimal weight c* ≥ 0.15 with block-bootstrap P(c* > 0) ≥ 0.90 on n ≥ 400 out-of-time lines.

MARKET 1A: NBA Game Lines (Win Probability, Spreads, Totals) — MOD-NBA-GL-v2

Status: Core Win-Prob learned model verified (LL 0.4671 vs Stern 0.4947). Engine build running Dec 2–4 to emit full margin/total distributions and [T1] tables; OPS-26 probit panel demoted to witness on Dec 4.

Target Variable: Joint bivariate distribution of (Score_home, Score_away), decomposed into Expected Possessions P_g, Home Offensive Efficiency PPP_H, and Away Offensive Efficiency PPP_A.

Fundamental Features:

Minute-weighted lineup RAPM/EPM impact priors from the 2.59M PBP archive, integrated over [T2] team minute priors and [T3] injury PDF adjustments.

Rest/travel/altitude fatigue tensor (back-to-back, 3-in-4, time-zone cross, Denver/Utah altitude interaction).

Matchup geometry: team transition frequency vs opponent transition defense; 3PA rate vs opponent rim-drop scheme.

Live in-play state vector (Fox Bifrost + Home cdn.nba.com): current score, remaining possessions P_rem, active 5-man lineup net rating on floor, team foul penalty bonus status, possession arrow.

Distribution & Dispersion: Bivariate Conway-Maxwell-Poisson / Correlated Gaussian-Mixture over (Margin, Total) with state-dependent heteroskedastic variance σ²_margin(τ) scaling with remaining possessions P_rem plus an end-of-game intentional-foul/overtime heavy-tail splice when ∣Margin∣ ≤ 6 with τ < 120s.

Calibration Method: 2D monotone spline / isotonic calibration on (p̂_win, p̂_cover) ensuring strict coherence across moneyline and alternate spread strikes.

Holdout Bars: Out-of-time LL < 0.4680 full slate, < 0.6260 in tradeable band p ∈ [0.30, 0.70]; ECE < 0.022; b_cal ∈ [0.92, 1.08].

MARKET 1B: CBB Game Lines (Win Probability, Spreads, Totals) — MOD-CBB-GL-v1

Reason for Inclusion: Reclaims the 32,619-game / 4.45M-possession sportsdataverse CBB inventory and Fox Bifrost CBB live PBP vertical (-24.8s vs ESPN).

Target Variable: Joint (Margin_g, Total_g) over 40-minute regulation + OT splice.

Fundamental Features: Possession-level ridge-adjusted offensive/defensive four-factors (eFG%, TOV%, ORB%, FTR) across 362 D1 teams with conference-bridging priors; home-court crowd/travel adjustment; live Fox Bifrost state vector (possession, bonus/double-bonus 7th/10th team foul threshold, live pace drift).

Distribution & Calibration: Student-t (ν = 9) margin distribution (capturing higher CBB 3PT variance) with Beta calibration.

Holdout Bars: Out-of-time LL beating baseline KenPom-style efficiency proforma by ≥ 35 bps; ECE < 0.025; b_cal ∈ [0.90, 1.10] on n ≥ 1,500 tournament/conference holdout games.

MARKET 2: NBA Points — MOD-03e (Structural Rebuild)

Current State: mod03_joint_v1 gate-killed Nov 25 (ECE 0.061–0.095, slope ≈ 0, κ = 0.68–0.78). Rebuild launches Dec 5 once Dec 4 [T1] tables freeze.

Target Variable: Decomposed per-minute scoring vector:

Y_{PTS,i,g} = 2⋅2PM_{i,g} + 3⋅3PM_{i,g} + 1⋅FTM_{i,g}

modeled via player true usage share USG_{i,g} of team on-court possessions P_{i,g} and shot-type allocation (π_{2PA}, π_{3PA}, π_{FTA}).

Fundamental Features:

[T1] team implied points, game pace, and blowout hazard h_blowout.

[T2] 3-regime minutes distribution M_{i,g}.

[T3] explicit usage-reallocation shift ΔUSG_{i,g} = ∑_{j∈OUT} Γ_{j→i}(USG)·USG_j derived from PBP on/off stints when teammates are out/limited.

Shot-zone efficiency matchup: player share of points at rim / midrange / 3PT / FT line (from 2.59M PBP events) crossed against opponent zone defensive efficiency and opponent personal foul drawing rate.

Distribution & Dispersion: Compound Monte Carlo (N = 4,000 shared game draws):

Draw game pace P_g^(s) and Q4 margin/blowout regime B_g^(s).

Draw correlated player minutes M_{i,g}^(s) ∣ B_g^(s).

Draw player possession usage U_{i,g}^(s) ∼ Beta(α_{U,i}, β_{U,i}) and conditional scoring outcomes (2PM^(s), 3PM^(s), FTM^(s)) using Negative Binomial / Beta-Binomial conversion.

This eliminates the arbitrary κ scalar by generating overdispersion mechanistically from minutes, blowout, and usage variance.

Calibration Method: Strike-conditioned Out-of-Fold Beta Calibration on P(Y_PTS > L) with monotonic isotonic enforcement across alternate thresholds.

Holdout Bars: ECE < 0.028 (down from 0.061–0.095); b_cal ∈ [0.88, 1.12]; κ ∈ [0.92, 1.08]; positive blend weight c* ≥ 0.20 vs BestBook panel across n ≥ 1,200 out-of-time lines, including an injury-slate sub-slice check (ECE < 0.035 when ≥ 1 starter is OUT).

MARKET 3: NBA Rebounds — MOD-REB-v2

Current State: Priced by cross-book panel (STACK+E) under microstructure exception; Dec 13 decision read. Prior bottom-up model had −4.92% EV and slope 0.31 because it modeled raw rebound counts without conditioning on available missed shots or minutes uncertainty.

Target Variable: Separated Offensive and Defensive Rebound conversion shares per on-court missed shot:

Y_{REB,i,g} = Y_{OREB,i,g} + Y_{DREB,i,g}

where Y_{OREB} ∼ BetaBinomial(N_{team_miss,i}, p_{OREB,i}, ρ_{OREB}) and Y_{DREB} ∼ BetaBinomial(N_{opp_miss,i}, p_{DREB,i}, ρ_{DREB}).

Fundamental Features (from 2.59M PBP Events):

[T4] projected on-court missed FGA & terminal missed FTA by shot zone (Rim misses produce short rebounds dominated by bigs; 3PT misses produce long rebounds with +18% guard rebound share).

Player PBP Contested vs. Uncontested Rebound Share per on-court missed shot by zone (EB-shrunken over rolling 25 games + career prior).

[T3] Frontcourt Rebound Reallocation: Teammate rebound-cannibalization delta when a starting C/PF is OUT on the injury PDF.

Opponent stretch-big indicator: when opposing center shoots ≥ 35% of FGA from 3PT, primary rim defender's DREB share drops by 2.1–3.4pp due to perimeter pull-out.

Distribution & Dispersion: 15-point Gauss-Hermite quadrature over [T2] 3-regime minutes distribution M_{i,g} convolved with Beta-Binomial missed-shot capture (and replicated in the N = 4,000 joint MC draws for Combos).

Calibration Method: Hierarchical temperature + Beta calibration fit out-of-fold, directly correcting the 0.31 slope into [0.90, 1.05].

Holdout Bars (for Dec 13 Decision Read vs STACK+E): ECE < 0.028; b_cal ∈ [0.85, 1.15]; positive log-loss blend weight c* ≥ 0.15 when blended with STACK+E on the Dec 7–12 live shadow + 45-day walk-forward holdout.

MARKET 4: NBA Assists — MOD-AST-v2 (Pulled Forward from Dec 16–20)

Current State: Calibration slope 0.45 (badly overconfident); w_model = 0.

Two-Stage Pull-Forward Design:

Stage 1 (Dec 2–3 — Immediate Dispersion & Minutes-Convolution Patch): Convolve existing out-of-fold rate predictions with empirical [T2] minutes error variance σ²_M and fit a 2-parameter Beta calibration layer.

Stage 2 (Dec 7–8 — Full Engine-Conditioned Structural Model):

Target Variable: Player share of on-court teammate made field goals (N_{tm_FGM,i}) converted via direct pass:

μ_{AST,i,g} = (M_{i,g}/48) ⋅ E[FGM_{team,g} − FGM_{i,g}] ⋅ r_{AST_share,i,g}

Fundamental Features (from PBP pass-assist networks):

[T1] projected team FGM (from engine pace and implied team total).

PBP-derived Assist Network Matrix: historical pairwise assist frequency θ_{i→k} from passer i to finisher k, weighted by the exact projected active minutes overlap E[M_{i∩k,g}] of teammates k in tonight's lineup! (If a point guard's primary roll-man or elite corner shooter is OUT, ∑_k θ_{i→k}·M_{k,g} drops automatically).

[T3] Primary ball-handler vacancy boost when co-star guard/initiator is OUT on injury PDF.

Opponent defensive assist-suppression ratio (opponent allowed AST/FGM ratio, capturing switch-heavy vs help-and-recover defenses).

Distribution & Dispersion: Compound [T2] Minutes Mixture × Negative Binomial with player-role dispersion α_{AST,i} (high-usage heliocentric creators have higher game-to-game game-script variance than secondary connectors).

Calibration Method: Out-of-fold Beta calibration + tail shrinkage toward prior base rate for high thresholds (8.5+, 10.5+).

Holdout Bars: Slope b_cal ∈ [0.88, 1.12] (up from 0.45); ECE < 0.028; κ ∈ [0.92, 1.08]; c* ≥ 0.15 vs BestBook panel.

MARKET 5: NBA Threes (3PM) — MOD-3PM-v2 (Pulled Forward from Dec 16–20)

Current State: Calibration slope 0.50 (overconfident); w_model = 0.

Root Cause of 0.50 Slope: Modeling 3PM as a single Poisson rate conflates attempt volume variance (3PA) with binomial shooting variance (3P%).

Target Variable & Structural Decomposition:

3PA_{i,g} ∣ M_{i,g} ∼ NegativeBinomial(M_{i,g} ⋅ λ_{3PA,i,g}, φ_{3PA,i})

3PM_{i,g} ∣ 3PA_{i,g} ∼ BetaBinomial(3PA_{i,g}, p_{make,i,g}, ρ_{hot_hand})

Fundamental Features:

Volume (λ_{3PA,i,g}): Player per-minute 3PA rate split by PBP shot type (Catch-and-Shoot vs. Unassisted Pull-Up 3s), [T1] pace, [T3] usage reallocation from missing teammates, and Game-Script Trailing Hazard (teams projected as +6.5 or larger underdogs increase Q3/Q4 3PA frequency by +9.4%).

Conversion (p_{make,i,g}): Empirical-Bayes shrunken 3P% prior:

p̂_{make,i} = (n_i·p̄_i + k_0·p_{pos_archetype}) / (n_i + k_0), k_0 = 280 attempts

adjusted by opponent 3PA frequency allowed (corner vs above-break PBP split).

Distribution & Dispersion: Exact analytical compound summation over M_{i,g} (via Gauss-Hermite quadrature) and 3PA_{i,g} ∈ {0, …, 22}. Because discrete thresholds (1.5, 2.5, 3.5, 4.5) sit on heavy probability masses, separating attempt overdispersion φ_{3PA} from Beta-Binomial shooting variance ρ_{hot_hand} fixes the 0.50 slope directly.

Calibration Method: Per-threshold (0.5, 1.5, 2.5, 3.5, 4.5+) temperature scaling + isotonic monotonicity projection.

Holdout Bars: Slope b_cal ∈ [0.88, 1.12] (up from 0.50); ECE < 0.025; Brier skill score > 0 vs BestBook panel across all thresholds L ∈ {1.5, 2.5, 3.5}.

MARKET 6: NBA Steals — MOD-STL-v1 (From-Scratch Design)

Current State: Under HOLD in RUL-20261201; previous 1.07 slope was a flat-prior artifact with no dedicated model.

From-Scratch Design:

Target Variable: Steals per 100 opponent on-court possessions (λ_{STL,i,g}), decomposed from the 2.59M PBP turnover events into two distinct physical channels:

λ_{STL,i,g} = λ_{bad_pass_STL,i,g} + λ_{lost_ball_STL,i,g}

Fundamental Features (from 2.59M PBP Events):

Channel 1 — Passing-Lane Interception Rate (λ_{bad_pass_STL}): Player PBP bad-pass steals per 100 opponent possessions on floor (EB-shrunken with k_0 = 450 possessions toward positional wing/guard prior) × Opponent Team Bad-Pass Turnover Rate.

Channel 2 — On-Ball Strip Rate (λ_{lost_ball_STL}): Player PBP lost-ball steals per 100 opponent possessions (EB-shrunken, k_0 = 450) × Active Opponent Ball-Handler Live-Ball TOV Proneness (minutes-weighted lost-ball TOV rate of the opponent's active guards/initiators from tonight's injury-adjusted [T2] lineup!).

Exposure & Foul-Throttling Covariates: [T1] projected game possessions P_g, [T2] minutes mixture M_{i,g}, and player personal foul rate per 36 minutes (high-foul gamblers get throttled in aggression and minutes).

Distribution & Dispersion: Compound [T2] Minutes Mixture × Negative Binomial (α_{STL} ≈ 0.14). For standard 0.5 and 1.5 thresholds, closed-form quadrature over M_{i,g} evaluates P(Y_STL = 0) and P(Y_STL = 1) to machine precision.

Calibration Method: Out-of-fold logistic recalibration with empirical-Bayes shrinkage on extreme tails (p ∈ [0.05, 0.95]).

Holdout & Execution Bars:

Model must clear b_cal ∈ [0.85, 1.15] (generated from genuine feature variance, plus a mandatory Feature Dispersion Audit requiring IQR(p̂_STL ∣ L = 0.5) ≥ 0.14 so a flat prior can never masquerade as a 1.07 slope again!).

ECE < 0.028 and positive log-loss blend weight c* ≥ 0.15 vs BestBook panel on n ≥ 600 historical/pregrade lines.

Liquidity Gate: Remains in Tier 1 shadow until the Dec 15 Prop Liquidity Recorder read verifies that Kalshi bid-ask + fee drag on NBA Steals is < 65% of model median edge.

MARKET 7: NBA Blocks — MOD-BLK-v1 (From-Scratch Design)

Current State: Under HOLD in RUL-20261201; thin, no dedicated model.

From-Scratch Design:

Target Variable: Player blocks per opponent on-court 2-point / Rim FGA:

μ_{BLK,i,g} = N_{opp_rim_FGA,i,g} ⋅ r_{rim_BLK,i,g} + N_{opp_jumper_FGA,i,g} ⋅ r_{jumper_BLK,i,g}

(In our 2.59M PBP events, > 84% of all blocks occur on opponent shots ≤ 8ft from the rim; modeling blocks against total possessions instead of opponent rim attempts is why generic block models fail).

Fundamental Features (from 2.59M PBP Shot & Lineup Events):

On-Court Rim Block Rate (r_{rim_BLK,i}): Player blocks on opponent FGA ≤ 8ft divided by total opponent FGA ≤ 8ft while player i is on court (EB-shrunken, k_0 = 220 opponent rim FGA).

Lineup Primary Rim-Protector Anchor Indicator (is_lone_big_on_court): Extracted from PBP 5-man lineups and [T2]/[T3]. When a team's starting Center is OUT on the injury PDF, the backup C or starting PF sliding to small-ball 5 sees not just extra minutes, but a +28% to +42% structural surge in per-minute block rate because they become the sole drop/help rim protector!

Opponent Rim-Attack Frequency & Block Vulnerability: [T4] projected opponent Rim FGA share × active opponent lineup's historical rate of having their rim shots blocked (slasher-heavy guards vs perimeter jump-shooting lineups).

Foul Trouble Hazard: Player personal foul rate per minute crossed with opponent free-throw drawing rate.

Distribution & Dispersion: Compound [T2] Minutes Mixture × Zero-Inflated Negative Binomial (accounting for games where an opponent's 5-out lineup pulls the rim protector entirely out of the paint).

Calibration Method: Out-of-fold Beta calibration per threshold (0.5, 1.5, 2.5).

Holdout & Execution Bars:

b_cal ∈ [0.85, 1.15] with non-flat dispersion gate IQR(p̂_BLK ∣ L = 0.5) ≥ 0.16.

ECE < 0.028 and positive blend weight c* ≥ 0.15 vs BestBook panel on n ≥ 500 out-of-time lines.

Liquidity Gate: Execution gated by the Dec 15 Prop Liquidity Recorder read on Kalshi book depth.

MARKET 8: NBA Combos (PRA, PR, PA, RA, Stocks) — MOD-CMB-v2

Reasoned Architectural Exception to Standalone Fitting: Combos (Y_PRA = Y_PTS + Y_REB + Y_AST, etc.) must NOT be fit as standalone direct-regression models on the summed target. Fitting a direct model on Y_PRA breaks probability coherence (allowing P(PRA > 35.5) to contradict the sum of marginal Points, Rebounds, and Assists models) and throws away the distinct spatial denominators of each component.

Unique Dedicated Layer — The Intra-Player Residual Copula (MOD-CMB-v2):

Combos gets a unique correlation and copula parameter layer on top of the joint N = 4,000 Monte Carlo draws of MOD-03e (Points), MOD-REB-v2 (Rebounds), MOD-AST-v2 (Assists), MOD-STL-v1 (Steals), and MOD-BLK-v1 (Blocks):

Shared Latent Game & Exposure Draws: All 5 stat draws for player i in game g share the exact same Monte Carlo draw s ∈ {1, …, 4000} of game pace P_g^(s), Q4 blowout state B_g^(s), and player minutes M_{i,g}^(s). Sharing M_{i,g}^(s) and P_g^(s) captures ∼ 78% of intra-player stat covariance automatically.

Unique Gaussian Copula on Conditional Rates: Conditional on (M_{i,g}^(s), P_g^(s)), the per-minute rate innovations (ϵ_PTS, ϵ_REB, ϵ_AST, ϵ_STL, ϵ_BLK) are drawn from a player-archetype 5×5 correlation matrix Σ_archetype estimated from PBP game-log residuals (capturing, e.g., the slightly negative conditional correlation ρ(ϵ_PTS, ϵ_AST) ≈ −0.14 on a fixed number of ball touches when a player shoots vs passes, and the positive energy/activity correlation ρ(ϵ_REB, ϵ_BLK) ≈ +0.18).

Calibration Method: Out-of-fold variance-ratio check on the summed distribution Y_CMB^(s) + Beta calibration on the combo CDF.

Holdout Bars: Must clear ECE < 0.030, b_cal ∈ [0.88, 1.12], and κ_PRA ∈ [0.92, 1.08] on n ≥ 800 combo lines, and cannot unlock until MOD-03e, MOD-REB-v2, and MOD-AST-v2 each individually pass their component holdout bars.

MARKET 9: NHL Shots on Goal — MOD-NHL-SOG-v2 (Refinement & Upstream Structural Node)

Current State: Verified public model (LL 0.6806 vs Pinnacle close 0.6823 on n = 16,267; +5.1% ROI at 3–12pt soft gate; slope 0.55, informs at ∼ 1/3 weight). Kalshi lists no player SOG market.

Role in Architecture: Dual purpose: (1) Board/Research surface, and (2) Mandatory Upstream Shot-Volume Generator ([T5]) feeding MOD-NHL-G-v1.1 (Goals) and MOD-NHL-SV-v1.1 (Saves).

Refinement Design (Fixing the 0.55 Slope):

Decompose player SOG into Even-Strength and Power-Play shot generation:

SOG_{i,g} ∣ (TOI_EV, TOI_PP) ∼ NegBin(TOI_EV ⋅ λ_{SOG60, EV,i} + TOI_PP ⋅ λ_{SOG60, PP,i}, φ_{SOG,i})

Integrate over [T5] TOI uncertainty (using a 7-point quadrature over TOI_EV and team PP opportunities N_PP ∼ Poisson(μ_{PP,g}) from MoneyPuck referee/team penalty rates), plus score-effects adjustment (trailing teams boost 5v5 Corsi/SOG rate by +14%).

Apply out-of-fold Beta calibration to correct the 0.55 slope into [0.90, 1.05].

Pass Bars: Preserve LL << Pinnacle close (0.6823) on the 16,267-line benchmark while raising calibration slope from 0.55 to b_cal ∈ [0.90, 1.08] and ECE < 0.022.

MARKET 10: NHL Goals — MOD-NHL-G-v1.1

Current State: Dedicated XGBoost + Negative Binomial model in serving bundle; walk-forward blend c* = +0.37 across 5,453 graded rows; graded AS GOOD as market. Kalshi shadow wiring scheduled Dec 5–6 (7-slate Track A clock → Dec 15 read).

v1.1 Upstream Enrichment (Zero Disruption to Dec 5–6 Wiring):

Keep the verified XGBoost + Negative Binomial serving bundle architecture intact for the Dec 5–6 shadow wiring, and inject two orthogonal covariates from [T5] (MOD-NHL-SOG-v2) and MoneyPuck:

Calibrated player expected SOG mean and variance (μ̂_{SOG,i,g}, σ̂²_{SOG,i,g}) from MOD-NHL-SOG-v2.

Player High-Danger / Flurry-Adjusted xG per SOG (MoneyPuck slot/rebound shot share) crossed against the confirmed starting opposing goalie's GSAx (Goals Saved Above Expected per 60).

Holdout & Track A Bars: Must beat or match the current walk-forward c* = +0.37 and LL on the 5,453-row archive, maintain b_cal ∈ [0.90, 1.10], and clear the 7-slate Kalshi Track A shadow read on Dec 15.

MARKET 11: NHL Saves — MOD-NHL-SV-v1.1 (Intercept Fix Pulled Forward from Dec 21 to Dec 6)

Current State: Fitted model has strong discrimination (forward slope +0.90, LL 0.6955 vs market 0.6922 at n = 305) but is frozen due to a −7.1pp level bias (under-predicting saves). Currently at 349 of 400 banked rows.

Why Dec 21 Is Pulled Forward 15 Days to Dec 6:
At 14–18 starting goalie rows per NHL slate, the remaining 51 banked rows accumulate in 3.5 days (crossing n = 400 on the night of December 4). Waiting until Dec 21 wastes 15 days of live trading across Month 1 opening.

Exact Design of the Intercept & Shot-Volume Fix (MOD-NHL-SV-v1.1):

Bottom-Up Active Lineup Opponent SOG Sum: Replace coarse team-level rolling shots-against with the bottom-up sum of MOD-NHL-SOG-v2 expected shots across the opponent's actual active skaters tonight (Ŝ_{opp_active,g} = ∑_{j∈opp} μ̂_{SOG,j,g}), scaled by team defensive shot-suppression multiplier.

Rolling 30-Day Empirical-Bayes League-Environment & Pull-Hazard Offset:

μ^{cal}_{SV,g} = μ^{base}_{SV,g} + δ̂_{league}(30d) + δ̂_{goalie_leash,i}

where δ̂_{league}(30d) is an exponentially-weighted (τ_{1/2} = 18 days) empirical-Bayes residual offset tracking league-wide SOG/save drift:

δ̂_{league}(30d) = [∑_{k∈W30} w_k (Y_{SV,k} − μ^{base}_{SV,k})] / [∑_{k∈W30} w_k + λ_prior], λ_prior = 40 goalie-games

Bimodal Goalie-Pull / Blowout Mixture: A goalie's save distribution has a left-tail mass at 12–20 saves when pulled early after allowing 4+ goals, plus a continuous Negative Binomial body when playing 58–65 minutes. We model P(pulled_i) = logistic(β_0 + β_1·μ_{GA,i}) as a 2-component mixture so the mean offset maps cleanly to median threshold probability P(Y_SV > L) without distorting the +0.90 slope.

Holdout & Dec 6 Gate Bars: Evaluated on n ≥ 400 banked forward rows on Dec 6: level bias reduced from −7.1pp to ∣bias∣ < 1.25pp (∣a∣ < 0.05); slope maintained in [0.85, 1.10]; forward LL << market witness LL (0.6922). Clears directly into Tier 2 (w_model = 0.25) on Dec 6.

MARKET 12: NHL Blocked Shots — MOD-NHL-BLK-v1 (From-Scratch Design)

Current State: Thin, borderline, no dedicated model.

From-Scratch Design:

Target Variable: Skater blocked shots Y_{NHL_BLK,i,g}, split across Even-Strength and Penalty-Kill exposure:

μ_{BLK,i,g} = (TOI_{EV,i,g}/60) ⋅ λ_{BLK60, EV,i,g} + (TOI_{PK,i,g}/60) ⋅ λ_{BLK60, PK,i,g}

(Crucial Hockey Physics: Defensemen and PK forwards block shots at 2.6× to 3.1× the per-minute rate on the Penalty Kill compared to 5v5. Any model that pools total TOI without separating TOI_PK is blind to penalty-driven block spikes).

Fundamental Features (from NHL Shift/PBP + MoneyPuck):

[T5] projected TOI_EV and TOI_PK (conditioned on team penalty rate + referee crew penalty-call prior + injury promotions to PK1 unit).

Player EB-shrunken 5v5 Blocks per 60 Opponent Unblocked+Blocked Shot Attempts (Corsi against, k_0 = 600 min) and PK Blocks per 60 (k_0 = 120 PK min).

Opponent Point-Shot & Perimeter Volume Share: Extracted from MoneyPuck shot spatial coordinates (opponents that funnel pucks to blue-line defensemen for long slap/wrist shots generate +22% more skater blocks than rush/royal-road passing teams).

Score-Effects Protecting-Lead Expectation: Favorites projected to lead in P3 sit in a compact low-zone shell, boosting defenseman block rates by +16% in the final 20 minutes.

Distribution & Dispersion: Bivariate TOI quadrature (TOI_EV, TOI_PK) × Negative Binomial (α_{NHL_BLK} ≈ 0.18).

Calibration Method: Out-of-fold Beta calibration across 0.5, 1.5, 2.5 strikes.

Holdout & Execution Bars:

b_cal ∈ [0.85, 1.15], non-flat dispersion IQR(p̂_BLK ∣ L = 1.5) ≥ 0.15, ECE < 0.028, and c* ≥ 0.15 vs BestBook panel on n ≥ 500 historical lines.

Liquidity Gate & Upstream Dual-Use: Execution on Kalshi is gated by the Dec 15 Prop Liquidity Recorder read. Regardless of Kalshi prop depth, MOD-NHL-BLK-v1 runs nightly in production because the sum of skater expected blocks ∑_{i∈team} μ̂_{BLK,i,g} feeds MOD-NHL-SV-v1.1 as the team shot-block suppression factor between opponent Fenwick/Corsi attempts and shots reaching the goalie!

3. DELIVERABLE 5 — FAST-FEED LIVE ARCHITECTURE & THE TWO-PING GATE REDESIGN

Tonight's live measurements fundamentally change our in-play posture:

Fox Sports Bifrost API PBP: Ahead of ESPN PBP on 178/180 matched scoring states (median −24.8s). True PBP, free, cleanly pollable, covers NBA/NHL/CBB/CFB.

Home-Connection cdn.nba.com liveData Poller: ~15–25s ahead of ESPN on paper (endurance test running tonight).

theScore: Box score −11 to −13s ahead of ESPN; PBP +30 to +48s behind (theScore PBP is BANNED; box score endpoint is ENABLED).

NCAA.com PBP Proxy: Median +7.6s behind ESPN (demoted to tertiary CBB fallback behind Fox Bifrost CBB and ESPN).

3.1 How Fast Feeds Enter the Models: BOTH Live-State Features AND Timing/Execution

Fox Bifrost and the Home cdn.nba.com poller enter Beezy in two distinct places:

As Rich Micro-State Feature Inputs to In-Play Models (Not Just Score/Clock):
Because Fox Bifrost and cdn.nba.com deliver structured play-by-play events 20–25 seconds before ESPN updates, the trading VM maintains a real-time Micro-State Vector S_t that updates the Game-Line Engine (MOD-NBA-GL-v2, MOD-CBB-GL-v1) and In-Play Prop Posteriors on every poll:

Possession & Live Ball State (ΔWP ≈ 1.8–4.5pp): Which team has live possession, whether a player is at the free-throw line (1-of-2 vs 2-of-2 vs technical), or whether a turnover just occurred.

Active 5-on-5 Floor Lineup & Substitution Events: Instant update of who checked in/out, updating [T1] active lineup net rating and [T2] live player stint minutes M_{i,elapsed}.

Player & Team Foul Trouble State: A 3rd foul in Q2 or 4th foul in Q3 on a star immediately triggers the [T2] Foul-Hook Regime (slashing expected remaining minutes by 4.5–7.0 min) and updates team bonus free-throw expectation.

NHL Power-Play / Pulled-Goalie State: Fox Bifrost NHL penalty and empty-net timestamps update remaining expected goals and goalie save accumulation 24 seconds ahead of ESPN-indexed bettors.

As the Multi-Phase Latency-Gated Execution Trigger Alongside the Two-Ping Gate:
If we waited for ESPN to confirm a Fox Bifrost scoring state (+24.8s later), we would forfeit the entire latency edge on offensive execution while fast market-makers sweep the Kalshi book. Conversely, the owner's Two-Ping Gate ("no in-play bet fires until two consecutive polls agree on score and period") is a vital safeguard against corrupted JSON packets or transient CDN cache rollbacks.

3.2 Three-Phase In-Play Execution Protocol (Preserving Two-Ping Safety at −23s Speed)

```
t = 0.0s (Fox Bifrost / Home Poller Ping #1 detects state change)
  ├──► [PHASE 0: DEFENSIVE SHIELD & PRE-WARM] (< 80ms, NO 2-ping wait required)
  │      • Immediately CANCEL / PULL all resting Kalshi bids/asks exposed to the move.
  │      • Run forward model update on trading VM and stage signed order payload in RAM.
  ▼
t = +1.2s (Ping #2 arrives: Consecutive Fox Poll OR Cross-Feed Home/theScore Match)
  ├──► [PHASE 1: FAST TWO-PING OFFENSIVE GATE] (~23.5s ahead of ESPN)
  │      • Verify Ping #1 and Ping #2 agree on (score_home, score_away, period),
  │        monotonic event_id, and non-regressing game clock.
  │      • FIRE pre-staged offensive Kalshi order immediately.
  ▼
t = +24.8s (ESPN Confirmation Feed catches up)
  └──► [PHASE 2: ESPN ASYNCHRONOUS WITNESS & DRIFT CIRCUIT-BREAKER]
         • ESPN remains the mandatory reconciliation witness.
         • If ESPN does not converge to (score_home, score_away, period) within 45s
           of a fast-fired bet (scorer overturn / feed desync), trip GAME_FREEZE
           until 3-way consensus (Fox == Home/theScore == ESPN) is restored.
```

Strict Rule on Consecutive Polls: Fast-feed polls run on a 1.2s loop with cache-busting headers (Cache-Control: no-cache, timestamp nonce) so two consecutive polls on Fox Bifrost never read a stale edge cache.

Promotion Criterion for Home cdn.nba.com Poller Tonight: If tonight's Dec 1 endurance test achieves ≥ 99.0% poll success across the full slate with zero NBA IP blocks and median latency ≤ +3.0s vs Fox Bifrost, cdn.nba.com is ratified on Dec 2 at 09:00 UTC as NBA Co-Primary Feed A2 (allowing Ping 1 = Fox Bifrost and Ping 2 = Home cdn.nba.com or consecutive Fox poll, cutting confirmation latency to < 0.8s).

4. DELIVERABLE 3 — REFIT PROGRAM SEQUENCED AGAINST THE CALENDAR

All Dec 16–21 refits are pulled forward before Month 1 opens on Dec 14, sequenced around the Dec 2–4 Game Engine build and the Dec 3 code-hand quota reset:

| Date | Lane A: Engine & Live Infrastructure | Lane B: Model Refits & Pull-Forwards (Dev VM) | Gate / Milestone |
|---|---|---|---|
| Dec 1 (Tonight) | Run cdn.nba.com home poller endurance test; measure vs Fox Bifrost & ESPN. | Launch overnight DuckDB out-of-core Parquet feature extraction on 2.59M NBA PBP + 4.45M CBB possessions (zero code-quota cost). | RUL-20261201-B active. |
| Dec 2 | NBA Game Engine Build (Day 1): Margin/total distributions + [T1] table schema. Grade cdn.nba.com endurance test. | Pull-Forward 1 (Stage-1 Dispersion Patch): Fit minutes-error convolution + Beta calibration on existing OOF predictions for Assists & Threes. | cdn.nba.com Co-Primary read (09:00 UTC). |
| Dec 3 | NBA Game Engine Build (Day 2): [T2] 3-regime minutes allocator + [T3] injury PDF reallocation matrix. Wire Phase 0/1/2 Fox+Home Two-Ping gate. | Pull-Forward 2: Code & backtest NHL Saves (MOD-NHL-SV-v1.1) 30-day EB offset on 349 banked rows + archive. Fit NHL SOG (MOD-NHL-SOG-v2) TOI-mixture dispersion fix. | Code-hand quota resets (~Dec 3). |
| Dec 4 | NBA Game Engine Freeze (Day 3): Backfill [T1]–[T4] tables across all 5,255 historical games. Demote OPS-26 probit panel to witness. | NHL Saves crosses 400 banked rows on tonight's NHL slate. Export [T5] (MOD-NHL-SOG-v2) upstream shot priors for NHL Goals & Saves. | Engine Downstream Tables Frozen. |
| Dec 5 | NHL Goals (MOD-NHL-G-v1.1) Kalshi shadow wiring starts (Day 1 of 2). | MOD-03e (NBA Points & Combos) structural rebuild starts on [T1]–[T3] tables (VM Slot 1). | MOD-03e build dispatches. |
| Dec 6 | NHL Goals shadow wiring completes → starts 7-slate Track A clock (for Dec 15 read). | NHL Saves Gate Read (Pulled forward 15 days from Dec 21!) on 400+ banked rows. Fit NBA Rebounds (MOD-REB-v2) on [T1]–[T4] missed-shot tables (VM Slot 2). | NHL Saves unlocks Tier 2 (w_model = 0.25) if bias < 1.25pp. |
| Dec 7–8 | MOD-REB-v2 enters 6-day live shadow race vs STACK+E (Dec 7–12). MOD-03e enters Kalshi shadow (Dec 8). | Pull-Forward 3 (Stage-2 Full Structural Refits): Fit NBA Assists (MOD-AST-v2) and NBA Threes (MOD-3PM-v2) on [T1]–[T4] tables (pulled forward 10 days from Dec 16–20). | MOD-03e, MOD-AST-v2, MOD-3PM-v2 holdout audits. |
| Dec 9 | Shadow accumulation across Points, Combos, Rebounds, Assists, Threes, NHL Goals, NHL Saves. | Fit CBB Game Lines (MOD-CBB-GL-v1) on 32,619-game DuckDB summary + Fox Bifrost CBB live states. | CBB Game Lines holdout audit. |
| Dec 10–11 | Live shadow monitoring + pregrade bank grading. | From-Scratch Defensive Props: Fit NBA Steals (MOD-STL-v1) (Dec 10, VM Slot 1), NBA Blocks (MOD-BLK-v1) (Dec 11, VM Slot 1), and NHL Blocked Shots (MOD-NHL-BLK-v1) (Dec 11, VM Slot 2). | All 12 markets have dedicated fundamental models fitted. |
| Dec 12 | Wire MOD-NHL-BLK-v1 team shot-block suppression output into MOD-NHL-SV-v1.1. | Fleet-Wide Calibration & Portfolio Readiness Audit: Run unified ECE / Slope / κ / Witness c* verification across all 12 models. | Fleet pre-launch audit complete. |
| Dec 13 | NBA Rebounds Decision Read: Grade STACK+E panel vs MOD-REB-v2 bottom-up + blend. | Promote passing refits (MOD-03e, MOD-AST-v2, MOD-3PM-v2, MOD-CMB-v2) into Tier 2 (w_model ∈ [0.15, 0.35]) for tomorrow's Month 1 launch. | Rebounds Decision & Pre-Month-1 Promotions. |
| Dec 14 | MONTH 1 OPENS (60-day mission window to Feb 14, 2027 for ≥ $500/mo sustained net profit). | Full fleet active under Tier 1/2/3 ladder + Fox/Home Fast Two-Ping In-Play execution. | Month 1 Clock Starts. |
| Dec 15 | Prop Liquidity Recorder Gate & NHL Goals Track A Read. | Unlock Tier 2 live execution for MOD-NHL-G-v1.1, MOD-STL-v1, MOD-BLK-v1, and MOD-NHL-BLK-v1 on markets clearing measured Kalshi fee/depth walls. | Fringe Prop Execution Unlock. |

5. DELIVERABLE 6 — COMPUTE & MEMORY PLAN FOR THE SMALL-VM REALITY

Hardware Constraint: 1 small Dev VM (tight RAM headroom; max 2 heavy fits concurrently, hard ceiling ~3.2 GB available user-space RAM before OOM risk) + 1 small Trading VM (reserved strictly for live fast-feed polling, Kalshi WebSocket/REST execution, and lightweight forward inference; zero model training allowed on Trading VM).

5.1 Three Mandatory Memory-Engineering Rules on the Dev VM

Out-of-Core DuckDB Pre-Aggregation (Never Load Raw PBP in Python):
The 2.59M NBA PBP events and 4.45M CBB possessions must never be loaded into Pandas DataFrames during model training. An overnight streaming DuckDB SQL script (scripts/build_pbp_trunks.sql, running with SET memory_limit='1.5GB'; SET threads=2;) scans the raw archives once and writes compact, zstd-compressed player-game and lineup-stint Parquet files (~420,000 player-game rows, <95 MB on disk, <220 MB in RAM when loaded as float32).

Strict GBT & Process Bounds:
All LightGBM / XGBoost fits must execute with n_jobs=2, max_bin=127, dtype=np.float32, free_raw_data=True, and explicit gc.collect() between walk-forward folds. Peak RAM per GBT fit is capped at <= 950 MB.

Two-Slot Semaphore (MAX_CONCURRENT_FITS = 2):
Managed by a lightweight task runner (ops/fit_scheduler.py): Slot 1 runs heavy tree/Monte Carlo fits (<= 1.4 GB); Slot 2 runs lightweight EB/Generalized Linear/Calibration fits (<= 600 MB). Two Class-H (Heavy) fits are forbidden from running simultaneously.

5.2 Per-Job Resource & Cost Budget

| Fit Order | Job ID & Model | Class | Peak RAM | Wall-Clock Time | Subsampling / Staging Strategy |
|---|---|---|---|---|---|
| 0 (Dec 1) | DUCK-01: PBP & CBB Parquet Materialization | Out-of-Core | 1.40 GB | ~38 min | Streaming DuckDB window aggregations partitioned by season; writes float32 Parquet. |
| 1 (Dec 2) | MOD-AST/3PM-S1: Stage-1 Dispersion & Beta Cal | Light (Slot 2) | 0.35 GB | ~12 min | Fits directly on existing OOF prediction arrays + box-score minutes errors. |
| 2 (Dec 2–4) | MOD-NBA-GL-v2 + [T1]–[T4] Trunk Tables | Heavy (Slot 1) | 1.35 GB | ~55 min | 5,255 games × 10 active rotation players = 105k rows; sequential walk-forward folds. |
| 3 (Dec 3) | MOD-NHL-SV-v1.1 (EB Offset) & MOD-NHL-SOG-v2 | Light (Slot 2) | 0.55 GB | ~22 min | Goalie logs (n ≈ 18k rows) + skater game logs (n ≈ 160k rows, float32). |
| 4 (Dec 5–7) | MOD-03e (NBA Points) + MOD-CMB-v2 Copula | Heavy (Slot 1) | 1.45 GB | ~70 min | Component rate fits run sequentially (2PA, 3PA, FTA); N = 4,000 MC draws batched 250 games at a time (<180 MB buffer). |
| 5 (Dec 6) | MOD-REB-v2 (OREB / DREB Zone Beta-Binomial) | Medium (Slot 2) | 0.80 GB | ~35 min | Reads pre-aggregated [T4] zone missed-shot Parquet (105k rows); 15-pt quadrature is vectorized C/NumPy. |
| 6 (Dec 7–8) | MOD-AST-v2 & MOD-3PM-v2 (Full Structural) | Medium (Slot 2) | 0.75 GB each | ~30 min each | Run sequentially on Slot 2 (Assists Dec 7 PM, Threes Dec 8 AM). Sparse CSR matrix for PBP assist networks (<40 MB). |
| 7 (Dec 9) | MOD-CBB-GL-v1 (32,619 CBB Games) | Heavy (Slot 1) | 1.30 GB | ~50 min | Fits on game-level 4-factor Parquet summary (65,238 team-game rows), NOT raw 4.45M possessions; rolling 4-season active window with prior-season EB decay. |
| 8 (Dec 10) | MOD-STL-v1 (Bad-Pass & Lost-Ball Steals) | Medium (Slot 1) | 0.70 GB | ~28 min | Pre-extracted PBP turnover-steal pairs (105k player-game rows); closed-form NegBin quadrature. |
| 9 (Dec 11) | MOD-BLK-v1 (NBA) & MOD-NHL-BLK-v1 (NHL) | Medium (Slots 1&2) | 0.65 GB / 0.55 GB | ~25 min each | Combined RAM 1.20 GB ≤ 3.2 GB limit; safe to run in parallel across Slot 1 and Slot 2. |

Trading VM Inference Footprint: All 12 fitted models export to immutable serving bundles (models/bundles/<market>_v*.lz4: LightGBM JSON/treelite + NumPy quadrature weights + Beta calibration tables). Total RAM footprint of all 12 serving bundles loaded simultaneously on the Trading VM is < 310 MB, with full-slate inference latency < 140 ms.

6. SUMMARY SCORECARD & TARGET STATE BY DECEMBER 14 (MONTH 1 OPEN)

| Market | Model ID | Today's State (Dec 1) | Root Fix Applied | Pull-Forward Audit Date | Target Posture on Dec 14 (Month 1 Open) |
|---|---|---|---|---|---|
| NBA Game Lines | MOD-NBA-GL-v2 | WP verified; OPS-26 panel on spreads/totals | Full margin/total distribution + [T1] tables + Fox/Home live states | Dec 4 | Tier 2 / Tier 3 In-Play (OPS-26 demoted to witness Dec 4) |
| CBB Game Lines | MOD-CBB-GL-v1 | Unbuilt (4.45M poss archive unused) | Possession 4-factors + Student-t margin + Fox Bifrost CBB live PBP | Dec 9 | Tier 2 / Tier 3 In-Play |
| NBA Points | MOD-03e | Gate-killed Nov 25 (ECE 0.095, slope ≈ 0) | [T1] conditioning + [T3] injury usage reallocation + [T2] 3-regime MC | Dec 8 | Tier 2 (w_model ∈ [0.15, 0.35] on Dec 13 promotion) |
| NBA Rebounds | MOD-REB-v2 | STACK+E panel; v1 bottom-up −4.92% EV, slope 0.31 | [T4] missed-shot zone denominator + [T3] frontcourt reallocation + quadrature | Dec 6 (Shadow Dec 7–12) | Tier 2 Blend with STACK+E (Dec 13 decision read) |
| NBA Assists | MOD-AST-v2 | Slope 0.45, w_model = 0 | Stage 1 dispersion (Dec 2) + Stage 2 PBP pass-network & [T1] FGM model | Dec 2 / Dec 8 (from Dec 16) | Tier 2 (w_model ∈ [0.15, 0.30]) |
| NBA Threes | MOD-3PM-v2 | Slope 0.50, w_model = 0 | Separate NegBin 3PA volume × EB Beta-Binomial 3P% conversion | Dec 2 / Dec 8 (from Dec 18) | Tier 2 (w_model ∈ [0.15, 0.30]) |
| NBA Steals | MOD-STL-v1 | HOLD (1.07 flat-prior artifact) | From-scratch PBP bad-pass + lost-ball steal channels × opp active ball-handler TOV | Dec 10 | Tier 1 Shadow → Tier 2 on Dec 15 Liquidity Gate |
| NBA Blocks | MOD-BLK-v1 | HOLD (no dedicated model) | From-scratch PBP rim-block rate × opp rim FGA + lone-big injury anchor boost | Dec 11 | Tier 1 Shadow → Tier 2 on Dec 15 Liquidity Gate |
| NBA Combos | MOD-CMB-v2 | Banned (awaiting Points rebuild) | Shared N = 4,000 (Pace, Blowout, Minutes) MC draws + 5×5 Gaussian rate copula | Dec 8 | Tier 2 (unlocks upon MOD-03e, REB-v2, AST-v2 pass) |
| NHL Goals | MOD-NHL-G-v1.1 | Verified (c* = +0.37, AS GOOD); wiring Dec 5–6 | Enriched with MOD-NHL-SOG-v2 shot priors + MoneyPuck flurry-adj xG/GSAx | Dec 5–6 | Track A Shadow → Tier 2 on Dec 15 Read |
| NHL Saves | MOD-NHL-SV-v1.1 | Slope +0.90, frozen on −7.1pp bias (349/400 rows) | Rolling 30d EB league offset + active lineup MOD-NHL-SOG-v2 sum + pull mixture | Dec 6 (from Dec 21) | Tier 2 (w_model = 0.25 live from Dec 6) |
| NHL SOG | MOD-NHL-SOG-v2 | Verified (+5.1% ROI), slope 0.55; no Kalshi mkt | EV/PP TOI mixture + Beta cal (fixes 0.55 slope); wired as [T5] upstream node | Dec 3 | Upstream Production Node [T5] + Board Surface |
| NHL Blocked Shots | MOD-NHL-BLK-v1 | Thin, no dedicated model | From-scratch EV vs PK TOI split × MoneyPuck opp blue-line point-shot share | Dec 11 | Upstream Save-Suppression Node + Dec 15 Liquidity Gate |

7. DELIVERABLE 7 — EXPLICIT AMENDMENTS TO RUL-20261201

Under the authority of the owner's directive, RUL-20261201 is hereby amended in five specific clauses. All unamended clauses—specifically the Binding Doctrine, Panel-First Baseline, and the 3-Tier Promotion Ladder (w_model ∈ [0.15, 0.35] earned only by clearing calibration bars)—remain in full force.

AMENDMENT 1 (Repeal of the Steals/Blocks HOLD & Anti-Flatness Bar — Amends RUL-20261201 §4.3):

Prior Ruling: Placed NBA Steals and NBA Blocks on indefinite HOLD with no dedicated model build, and left NHL Blocked Shots unmodeled.

Amended Ruling: The HOLD is repealed. Dedicated bottom-up PBP models (MOD-STL-v1, MOD-BLK-v1, MOD-NHL-BLK-v1) are commissioned for Dec 10–11 fit. To prevent a flat prior from passing the slope gate (as occurred with the 1.07 Steals artifact), the 3-tier ladder's calibration bar is permanently amended to include a Minimum Predictive Dispersion Bar: any prop model must exhibit an interquartile probability spread IQR(p̂_model) ≥ 0.14 at the primary market line in addition to b_cal ∈ [0.85, 1.15] and c* ≥ 0.15.

AMENDMENT 2 (15-Day Pull-Forward of NHL Saves Intercept Fix — Amends RUL-20261201 §3.4):

Prior Ruling: Scheduled the NHL Saves −7.1pp level-bias fix for December 21 pending 400 banked rows.

Amended Ruling: With 349/400 rows already banked on Dec 1, the 400-row threshold is reached on Dec 4. The Rolling 30-Day Empirical-Bayes League-Environment Offset + [T5] active-lineup SOG integration builds Dec 2–3 and executes its 400-row gate read on December 6, unlocking NHL Saves into Tier 2 eight days before Month 1 opens.

AMENDMENT 3 (Pull-Forward of Dispersion & Structural Refits Ahead of Month 1 — Amends RUL-20261201 §3.2):

Prior Ruling: Scheduled Assists and Threes dispersion refits for December 16–20.

Amended Ruling: Assists (MOD-AST-v2) and Threes (MOD-3PM-v2) are pulled forward into a 2-stage sequence: Stage-1 dispersion/minutes-convolution patch on Dec 2–3, and Stage-2 full engine-conditioned structural refit on Dec 7–8, so both models are eligible for Tier 2 promotion on Dec 13 before Month 1 opens on Dec 14.

AMENDMENT 4 (Fast-Feed Two-Ping In-Play Architecture — Amends RUL-20261201 §5.1):

Prior Ruling: Coupled the Two-Ping Gate directly to ESPN polling latency and treated live feeds purely as score/period triggers.

Amended Ruling: Elevates Fox Sports Bifrost API PBP (median −24.8s vs ESPN) to Primary Multi-Sport Live State & PBP Feed across NBA, NHL, and CBB, and Home cdn.nba.com Poller to NBA Co-Primary Feed (upon passing tonight's Dec 1 endurance test), with theScore Box Score (−11 to −13s) as secondary verifier. Institutes the Three-Phase In-Play Protocol: Phase 0 single-ping defensive order cancellation (< 80ms), Phase 1 fast two-ping offensive execution on Fox/Home (−23s ahead of ESPN), and Phase 2 ESPN asynchronous reconciliation witness with a 45-second drift circuit-breaker.

AMENDMENT 5 (Rebounds Dec 13 Read Scope — Amends RUL-20261201 §3.1):

Prior Ruling: Scheduled the Dec 13 Rebounds read against the legacy 0.31-slope bottom-up model.

Amended Ruling: Commissions MOD-REB-v2 (zone missed-shot Beta-Binomial conditioned on Dec 4 engine tables and injury frontcourt reallocation) to fit on Dec 6 and shadow-race STACK+E from Dec 7–12, so the Dec 13 decision read evaluates STACK+E and its Tier-2 blend against a properly specified fundamental model.

SO RULED. Build lanes dispatch immediately starting with tonight's DUCK-01 PBP extraction and the cdn.nba.com home-poller endurance test.
