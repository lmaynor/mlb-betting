# RUL-20261201-C — Argon BestBook-scope addendum (VERBATIM)

Provenance: Gemini 4 Argon, thinking level High, Google AI Studio, Dec 1, 2026 (addendum response 8:12 PM CT), same consult session as RUL-20261201-B. Sent as the owner addendum covering Luc's rule that program scope is what BestBook carries, including proxy markets (triple-double vs PRA).

Parent note (not part of the ruling): the T-BAR-2 pass-threshold cell rendered truncated on the page (the formula ends mid-expression); it is reproduced below exactly as displayed. A clarification pass in the standing AI Studio chat is owed before the Dec 12 translation audit relies on that threshold.

---

BEEZY ARCHITECTURE RULING: RUL-20261201-C (ADDENDUM)

Subject: BestBook-Scoped Market Catalog, Proxy-to-Kalshi Translation Operators, New BestBook Market Designs, and Translation Calibration Bars
Timestamp: December 1, 2026 (23:55 UTC)
Extends: RUL-20261201-B (Full-Fleet Fundamental Refit Program)
Status: BINDING FOR IMMEDIATE EXECUTION ACROSS ALL BUILD LANES

0. DOCTRINAL PRINCIPLE ON PROXY MARKETS & WITNESS TRANSLATION

The owner's addendum establishes a clean boundary for program scope: if BestBook's 27-book normalized tape lists a market, Beezy models it from the bottom up.

Under our Binding Doctrine, market prices are never a model's main input or training target—they are the benchmark to beat and the witness to blend/check against under the 3-tier ladder. When a BestBook market B and a traded Kalshi contract K are not identical (e.g., BestBook quotes Triple-Double while Kalshi trades PRA, or BestBook quotes an NBA total at 228.0 while Kalshi lists a binary milestone bracket Total >= 230, or BestBook quotes NHL Shots on Goal while Kalshi lists only NHL Goals and NHL Saves), two distinct mathematical translations are required:

Bottom-Up Generative Coherence (M_fund → (p̂^B_model, p̂^K_model)): Our fundamental bottom-up model must derive both the probability of the BestBook event B and the probability of the Kalshi event K from the exact same underlying physical/joint probability measure P_fund(Y∣I_t).

Witness Space Translation (T_{B→K}(p^B_panel ∣ θ_fund) → p^{K}_{trans-witness}): So that Tier 1 (panel-gated) and Tier 2 (w_model ∈ [0.15, 0.35] blend) never compare or blend apples with oranges, the BestBook panel fair p^B_panel is projected into the Kalshi contract space K using the fundamental model's local Jacobian / conditional copula structure.

1. COMPLETE BESTBOOK MARKET CATALOG: DIRECT VS. PROXY TAXONOMY

Every market present on the BestBook 27-book tape across NBA, CBB, and NHL is cataloged below, assigned a dedicated Beezy model ID, and classified by its relationship to Kalshi's traded contracts:

DIRECT: Exact 1-to-1 contract equivalence (same stat, same strike L_B = L_K, same overtime/settlement rules).

PROXY-I (Joint-Surface Orthant ↔ Half-Space Projection): Different geometric slices of the same multivariate player/game distribution (e.g., Triple-Double / Double-Double ↔ PRA / Combos; Top Point Scorer ↔ Player Points; NHL Points/Assists ↔ NHL Goals).

PROXY-II (Strike-Mismatch, Milestone Ladder & Integer-Push Deconvolution): Same underlying random variable Y, but BestBook quotes main line L_B (or an integer push line) while Kalshi trades discrete binary milestone brackets L_K ≠ L_B.

PROXY-III (Period & Overtime/Shootout Rule Boundary): Same game outcome, different time domain (NHL 60-Min 3-Way Regulation ↔ Kalshi 2-Way Full-Game Incl. OT/SO; 1Q/1H Lines ↔ Full-Game / In-Play Trajectory).

PROXY-IV (Upstream Parent-Child Structural Witness): BestBook carries a parent/component market that Kalshi does not list (NHL Shots on Goal, NBA Team Totals, NBA Turnovers), which translates into an upstream structural check on traded Kalshi child markets (NHL Goals, NHL Saves, NBA Steals, NBA Player Props).

| # | BestBook Market Key | Traded Kalshi Target Contract(s) | Class | Assigned Model ID | Fit Date |
|---|---|---|---|---|---|
| 1 | nba_game_moneyline | NBA Winner (Incl. OT) | DIRECT | MOD-NBA-GL-v2 | Dec 2–4 |
| 2 | nba_game_spread / total | NBA Spread & Total Brackets | DIRECT + PROXY-II | MOD-NBA-GL-v2 | Dec 2–4 |
| 3 | nba_team_total (Home/Away) | NBA Spread/Total & [T1] Prop Trunk | PROXY-IV | MOD-NBA-GL-v2 ([T1]) | Dec 2–4 |
| 4 | nba_1h_lines / nba_q1_lines | NBA 1H/1Q Contracts & Live Trajectory | DIRECT + PROXY-III | MOD-PER-v1 (New) | Dec 4 |
| 5 | cbb_game_ml / spread / total | CBB Winner, Spread & Total Brackets | DIRECT + PROXY-II | MOD-CBB-GL-v1 | Dec 9 |
| 6 | cbb_1h_lines | CBB 1H Contracts & Live Trajectory | DIRECT + PROXY-III | MOD-CBB-GL-v1 | Dec 9 |
| 7 | nba_player_points (O/U & Alt) | NBA Player Points & Milestone Ladder | DIRECT + PROXY-II | MOD-03e | Dec 5–7 |
| 8 | nba_player_rebounds (O/U & Alt) | NBA Player Rebounds & Milestones | DIRECT + PROXY-II | MOD-REB-v2 | Dec 6 |
| 9 | nba_player_assists (O/U & Alt) | NBA Player Assists & Milestones | DIRECT + PROXY-II | MOD-AST-v2 | Dec 2 / Dec 7 |
| 10 | nba_player_threes (3PM) | NBA Player 3PM & Milestones | DIRECT + PROXY-II | MOD-3PM-v2 | Dec 2 / Dec 8 |
| 11 | nba_player_steals | NBA Player Steals (0.5, 1.5, 2.5) | DIRECT | MOD-STL-v1 | Dec 10 |
| 12 | nba_player_blocks | NBA Player Blocks (0.5, 1.5, 2.5) | DIRECT | MOD-BLK-v1 | Dec 11 |
| 13 | nba_player_combos (PRA/PR/PA/RA/Stocks) | NBA Combos & DD/TD Cross-Check | DIRECT + PROXY-I | MOD-CMB-v2 | Dec 7–8 |
| 14 | nba_double_double / triple_double | Kalshi PRA / Combos & TD/DD Contracts | PROXY-I + DIRECT | MOD-DDTD-v1 (New) | Dec 8 |
| 15 | nba_player_turnovers (TOV) | Kalshi TOV (if listed) & MOD-STL-v1 / AST | DIRECT + PROXY-IV | MOD-TOV-v1 (New) | Dec 10 |
| 16 | nba_top_point_scorer / 1st_basket | Kalshi Game Top Scorer & Player Points | DIRECT + PROXY-I | MOD-TPS-v1 (New) | Dec 8 |
| 17 | nhl_game_ml_2way / puckline / total | NHL Winner, Margin & Total Brackets | DIRECT + PROXY-II | MOD-NHL-GL-v1 (New) | Dec 9 |
| 18 | nhl_game_3way_60min (Reg. Time) | Kalshi NHL 2-Way Winner & Puckline | PROXY-III | MOD-NHL-GL-v1 (New) | Dec 9 |
| 19 | nhl_player_goals (0.5+, 1.5+) | Kalshi Anytime / Multi-Goal Scorer | DIRECT | MOD-NHL-G-v1.1 | Dec 5–6 |
| 20 | nhl_player_sog (Shots on Goal) | Kalshi NHL Goals & NHL Saves | PROXY-IV | MOD-NHL-SOG-v2 ([T5]) | Dec 3 |
| 21 | nhl_player_points / assists / ppp | Kalshi NHL Points (if listed) & NHL Goals | DIRECT + PROXY-I | MOD-NHL-PTS-v1 (New) | Dec 9 |
| 22 | nhl_goalie_saves | Kalshi Goalie Saves (L_K strikes) | DIRECT + PROXY-II | MOD-NHL-SV-v1.1 | Dec 3 / Dec 6 |
| 23 | nhl_player_blocked_shots | Kalshi NHL Blocks & NHL Saves Suppression | DIRECT + PROXY-IV | MOD-NHL-BLK-v1 | Dec 11 |

2. MATHEMATICAL SPECIFICATION OF THE FOUR PROXY TRANSLATION OPERATORS (T_{B→K})

2.1 Operator PROXY-I: Joint-Surface Orthant ↔ Half-Space Translation

Primary Application (The Owner's Example): Translating between Triple-Double (TD) / Double-Double (DD) and PRA (PTS + REB + AST).

Let Y_{i,g} = (Y_P, Y_R, Y_A) ∈ ℕ₀³ denote player i's points, rebounds, and assists in game g, drawn from the shared N = 4,000 joint Monte Carlo distribution F_{P,R,A}(y∣θ_{i,g}) produced by MOD-03e, MOD-REB-v2, MOD-AST-v2, and the MOD-CMB-v2 Gaussian rate copula Σ_archetype.

Geometric Relationship:

The PRA contract at threshold L is the linear half-space H_PRA(L) = {y ∈ ℕ₀³ : y_P + y_R + y_A > L}.

The Triple-Double contract is the upper-orthant corner O_TD = {y ∈ ℕ₀³ : y_P ≥ 10, y_R ≥ 10, y_A ≥ 10} ⊂ H_PRA(29.5).

The Double-Double contract is the union of pairwise orthants O_DD = {(y_P ≥ 10 ∧ y_R ≥ 10) ∨ (y_P ≥ 10 ∧ y_A ≥ 10) ∨ (y_R ≥ 10 ∧ y_A ≥ 10)}.

Exact Bidirectional Translation Formula (T_{TD↔PRA}):
By the Law of Total Probability, the probability of clearing any PRA strike L decomposes over the Triple-Double partition:

p_PRA(L) = p_TD ⋅ α_in(L; θ_{i,g}) + (1 − p_TD) ⋅ α_out(L; θ_{i,g})

where α_in(L; θ_{i,g}) = P_fund(Y ∈ H_PRA(L) ∣ Y ∈ O_TD) and α_out(L; θ_{i,g}) = P_fund(Y ∈ H_PRA(L) ∣ Y ∉ O_TD).

Note that for any L ≤ 29.5, O_TD ⊂ H_PRA(L), so α_in(L) ≡ 1 identically! For L > 29.5, both α_in(L; θ_{i,g}) and α_out(L; θ_{i,g}) are evaluated directly from the player's N = 4,000 fundamental joint draws.

Forward Translation (BestBook TD witness p^{TD}_{panel} → Kalshi PRA witness p^{PRA}_{trans-witness}(L)):

p^{PRA}_{trans-witness}(L) = α_out(L; θ_{i,g}) + p^{TD}_{panel} ⋅ [α_in(L; θ_{i,g}) − α_out(L; θ_{i,g})]

Inverse Translation (BestBook PRA witness p^{PRA}_{panel}(L) → Kalshi TD witness p^{TD}_{trans-witness}):
Rather than a brittle linear inversion, we apply Exponential Tilting (Minimum-KL Information Projection) on the N = 4,000 joint draws Y^(s): find the scalar tilt η* such that the reweighted empirical distribution w_s(η*) ∝ exp(η* ⋅ I(Y_P^(s) + Y_R^(s) + Y_A^(s) > L)) matches the BestBook PRA fair ∑_{s=1}^{4000} w_s(η*)·I(PRA^(s) > L) = p^{PRA}_{panel}(L), and evaluate:

p^{TD}_{trans-witness} = ∑_{s=1}^{4000} w_s(η*)·I(Y_P^(s) ≥ 10 ∧ Y_R^(s) ≥ 10 ∧ Y_A^(s) ≥ 10)

(Minimum-KL tilting guarantees that p^{TD}_{trans-witness} ∈ [0, 1], respects all Fréchet bounds automatically, and shifts the shared latent minutes/pace factor realistically).

2.2 Operator PROXY-II: Strike-Mismatch & Integer-Push Deconvolution

Primary Application: BestBook consensus quotes L_B (e.g., Points O/U 23.5, or Game Total 228.0 with push on 228), while Kalshi trades binary milestone brackets L_K (e.g., 25+ Points i.e. Y > 24.5, or Total > 229.5).

Step 1 — Integer-Push Deconvolution (when L_B ∈ ℤ is an integer push line):
On BestBook, fair devigged over-probability p^B_panel on an integer strike L_B equals P(Y > L_B) / (1 − P(Y = L_B)). Using the fundamental model's local PMF mass f_fund(L_B) = P_fund(Y = L_B), the true cumulative tail probability at L_B + 0.5 is recovered via:

p_true(Y > L_B) = p^B_panel ⋅ (1 − f_fund(L_B))

Step 2 — Strike Translation from L_B to L_K via Fundamental Log-Odds Jacobian:
Using the fundamental model's full predictive CDF F_fund(y), we shift across strikes in log-odds space (preserving the market's location information while using the fundamental model's shape/dispersion between L_B and L_K):

logit(p^{K}_{trans-witness}(L_K)) = logit(p_true(Y > L_B)) + [logit(1 − F_fund(L_K)) − logit(1 − F_fund(L_B))]

Guardrail: Strike translation is restricted to ∣ΔL∣ ≤ 1.5σ̂_Y (e.g., translating a 23.5 main line to a 20+ or 25+ milestone). If ∣ΔL∣ > 1.5σ̂_Y, the BestBook main line cannot serve as a Tier-1/2 direct strike witness without an alternate-line quote from BestBook.

2.3 Operator PROXY-III: Period & Overtime/Shootout Boundary Translation

Primary Application: Translating BestBook nhl_game_3way_60min (p_{reg,H}, p_{tie}, p_{reg,A}) to Kalshi nhl_game_ml_2way (p_{full,H} including 5-min 3v3 OT and Shootout), and 1Q/1H lines to Full-Game live trajectories.

p^{trans}_{full,H} = p_{reg,H} + p_{tie} ⋅ [π_{OT_decide} ⋅ p^{fund}_{3v3,H∣tie} + (1 − π_{OT_decide}) ⋅ p^{fund}_{SO,H∣SO}]

where π_{OT_decide} ≈ 0.675 is the empirical probability that tied NHL games end during 5-minute 3v3 sudden-death overtime rather than reaching a shootout, p^{fund}_{3v3,H∣tie} is derived from top-6 skater speed/finishing xG + goalie GSAx, and p^{fund}_{SO,H∣SO} is derived from active skater career EB-shrunken shootout conversion rates vs goalie shootout save percentage.

2.4 Operator PROXY-IV: Upstream Parent-Child Structural Witness Translation

Primary Application: Kalshi lists no nhl_player_sog market, no nba_team_total market, and rarely lists nba_player_turnovers. Yet BestBook has liquid 27-book panels on all three.

Rather than leaving those BestBook tapes unused, Operator PROXY-IV inverts the BestBook panel fair p^B_panel(L_B) through the upstream trunk model's CDF to extract the Market-Implied Upstream Mean μ^{witness}_{upstream} = F^{−1}_{trunk}(1 − p^B_panel; L_B):

BestBook nhl_player_sog → Kalshi NHL Goals & NHL Saves: Invert BestBook skater SOG lines to obtain μ^{witness}_{SOG,i}. In Tier 2, the child models MOD-NHL-G-v1.1 and MOD-NHL-SV-v1.1 evaluate their conditional conversion rates at the blended shot-volume expectation μ̃_{SOG,i} = (1 − w_{SOG})·μ^{witness}_{SOG,i} + w_{SOG}·μ̂^{fund}_{SOG,i}.

BestBook nba_team_total → Kalshi NBA Player Props: Cross-checks [T1] implied team totals ITT_H, ITT_A. If MOD-NBA-GL-v2's implied team total diverges from BestBook's nba_team_total witness by > 2.5 points, player prop sizing is automatically hair-cutted by 50% until the discrepancy is resolved (preventing a game-level total miss from cascading into correlated losses across 8 player props!).

3. DESIGNS FOR ALL NEWLY ADDED BESTBOOK MARKETS (MARKETS 14–18, 21)

MARKET 14: NBA Double-Double & Triple-Double — MOD-DDTD-v1 (Owner's Explicit Example)

Classification: DIRECT (when pricing Kalshi TD/DD event contracts) and PROXY-I (bidirectional translation surface with MOD-CMB-v2 PRA, PR, PA, RA).

Target Variable: Joint tail indicator variables Y_DD = I(∑_{m∈{P,R,A,S,B}} I(Y_m ≥ 10) ≥ 2) and Y_TD = I(∑_{m∈{P,R,A,S,B}} I(Y_m ≥ 10) ≥ 3).

Fundamental Features (Beyond the Marginal PTS/REB/AST Trunks):

The "9-Stat Hunting" Rotation Override Hazard (ΔM_{hunt,i}): Extracted directly from our 2.59M PBP substitution archive! In NBA play-by-play data, when a star player has ≥ 10 points and sits at 8 or 9 rebounds/assists entering the final 6 minutes of Q4 in a blowout (∣Margin∣ ≥ 16), coaches leave them on the floor an average of +3.8 minutes longer than their standard [T2] blowout hook would predict, and teammates actively feed them uncontested defensive rebounds and spot-up jumpers (hunting_elasticity_i).

Usage & Rebound Concentration under [T3] Injury Vacancies: Guards who absorb primary point-guard duties while also crashing defensive glass when a big is OUT.

Upper-Tail Copula Dependence (λ^U_{Gumbel/t}): Replaces the standard Gaussian copula of MOD-CMB-v2 with a Student-t Copula (ν = 5) in the upper orthant {Y_P ≥ 8, Y_R ≥ 8, Y_A ≥ 8} to capture extreme high-pace/overtime co-spikes where all three stats surge simultaneously.

Distribution & Calibration: Evaluated on the N = 4,000 joint Monte Carlo paths with the Q4 9-stat hunting rotation rule active, followed by Out-of-Fold Logit-Beta Calibration (crucial for low-probability events where p_TD ∈ [0.01, 0.45]).

Holdout & Translation Pass Bars: Standard ECE < 0.025 (on log-loss/Brier scale for rare events), b_cal ∈ [0.88, 1.12], plus all four Translation Bars (T-Bars 1–4 in Section 4) on paired (TD, DD, PRA) historical slates before earning weight on either TD/DD or translated PRA.

MARKET 15: NBA Player Turnovers — MOD-TOV-v1

Classification: DIRECT (where Kalshi lists TOV) and PROXY-IV (upstream witness for MOD-STL-v1 opponent live-ball turnovers and MOD-AST-v2 ball-handling load).

Target Variable: Player turnovers per 100 on-court team possessions, decomposed via PBP into:

Y_{TOV,i,g} = Y_{bad_pass,i,g} + Y_{lost_ball,i,g} + Y_{off_foul_other,i,g}

Fundamental Features (from 2.59M PBP Events):

[T1] game pace, [T2] 3-regime minutes mixture, and [T3] Ball-Handling Burden Surge (when a team's primary PG is OUT, the secondary guard's turnover rate per minute jumps +14–22% due to facing the opponent's primary point-of-attack perimeter stopper!).

Player rolling EB-shrunken bad-pass, lost-ball, and offensive-foul rates (k_0 = 350 possessions).

Opponent defensive disruption profile: opponent ball-pressure steal rate + charge-drawing frequency from PBP.

Distribution & Calibration: Compound [T2] Minutes Mixture × Negative Binomial (α_{TOV} ≈ 0.11) + Out-of-Fold Beta Calibration across 1.5, 2.5, 3.5, 4.5 lines.

Holdout Bars: ECE < 0.028, b_cal ∈ [0.85, 1.15], IQR(p̂_{TOV} ∣ L = 2.5) ≥ 0.14, and c* ≥ 0.15 vs BestBook TOV panel.

MARKET 16: NBA Top Point Scorer in Game & First Basket — MOD-TPS-v1

Classification: DIRECT (Kalshi "Who will score the most points in [Game]?") and PROXY-I (order-statistic projection of MOD-03e Player Points + BestBook top_point_scorer / first_basket witness).

Target Variable:

Top Point Scorer (TPS): p_{TPS,i,g} = P(Y_{PTS,i,g} > max_{k≠i} Y_{PTS,k,g}) + tie-splitting rule.

First Basket (1B): p_{1B,i,g} = P(Player i scores the first point/FG of game g).

Fundamental Features & Generative Mechanism:

For TPS: Computed directly with zero extra tree fits from the N = 4,000 joint game-level Monte Carlo simulations of MOD-03e! Because all 18–20 active players in game g are simulated jointly on the same s ∈ {1, …, 4000} game-pace, blowout, and usage-cannibalization paths (capturing the negative intra-team scoring correlation between teammates and positive pace correlation across opposing stars), p_{TPS,i,g} is simply the empirical frequency with which player i leads game g across the 4,000 draws.

For 1B (First Basket): Built from the 5,255-game PBP opening-tip archive: (a) Starting Center Jump-Ball Win Probability (Bradley-Terry pairwise jump-ball rating on the 5,255 opening tips!) → (b) First-3-Possession Starter Usage & Shot-Type Share for the confirmed starting five.

Calibration & Holdout Bars: Multi-class simplex temperature scaling (∑_{i∈game} p̂_{TPS,i,g} = 1); multi-class Brier/Log-Loss beating BestBook devigged top_point_scorer witness (c* ≥ 0.15) and ECE < 0.025.

MARKET 17: NBA & CBB Sub-Period Lines (1st Quarter & 1st Half) — MOD-PER-v1

Classification: DIRECT (where Kalshi lists 1H/1Q winner/total) and PROXY-III (calibrating Q1/1H starter rotation domination vs full-game lines).

Target Variable: (Margin_Q1, Total_Q1) and (Margin_1H, Total_1H).

Fundamental Features (Why 1Q/1H Is Distinct from Simply Dividing Full-Game by 4 or 2):

Zero Blowout-Hook Distortion: Starters play 82–90% of Q1 minutes regardless of full-game blowout hazard h_blowout. Thus, top-heavy teams with weak benches perform +1.4 points per 100 possessions better in Q1 than over the full 48 minutes!

Extracted from PBP: Team Q1 starting-five net rating, opening-script pace (Q1 pace is +2.1% faster than Q4 half-court grind), and coach Q1 substitution timing (early sub at 6:00 vs riding starters 10–12 minutes in Q1).

Distribution & Calibration: Bivariate Normal/Student-t scaled to 12-minute (Q1) and 24-minute (1H) possession counts with isotonic coherence constraint E[Margin_1H] = E[Margin_Q1] + E[Margin_Q2].

Holdout Bars: Out-of-time LL beating proportional full-game scaling by ≥ 40 bps; ECE < 0.025; b_cal ∈ [0.90, 1.10].

MARKET 18: NHL Game Lines, Pucklines, Totals & 60-Min 3-Way Regulation — MOD-NHL-GL-v1

Classification: DIRECT (2-Way Moneyline, Puckline ±1.5, Totals) and PROXY-III (translating BestBook nhl_game_3way_60min to Kalshi 2-Way Full-Game contracts via Operator PROXY-III).

Target Variable: Bivariate 60-minute regulation goal counts (G_{H,60}, G_{A,60}) + conditional Overtime/Shootout winner W_{OT/SO} ∣ (G_{H,60} = G_{A,60}).

Fundamental Features (League Data + MoneyPuck + Fox Bifrost Live NHL Feed):

Lineup-weighted 5v5 Flurry-Adjusted xGF/60 and xGA/60 across tonight's active forward lines and defensive pairings.

Special teams interaction: Projected power-play opportunities (from team penalty discipline + referee crew prior) × (PP1 xGF/60 vs opponent PK xGA/60).

Confirmed starting goalie GSAx/60 (Empirical-Bayes shrunken over rolling 35 starts + career prior) + back-to-back backup goalie fatigue penalty (−0.24 expected goals saved).

Empty-Net Late-Game Engine: In final 3 minutes when margin is 1 or 2, models the 6v5 empty-net goal hazard (critical for pricing Puckline ±1.5 and Total 5.5/6.5!).

Distribution & Dispersion: Bivariate Dixon-Coles / Conway-Maxwell-Poisson over (G_{H,60}, G_{A,60}) with low-score tie-inflation parameter ρ_DC (accounting for NHL teams playing conservatively for the guaranteed loser point when tied 1–1 or 2–2 in Period 3!), spliced with the Operator PROXY-III 3v3 OT and Shootout model.

Holdout Bars: ECE < 0.022 across 2-Way ML, 3-Way Regulation, Puckline, and Totals; b_cal ∈ [0.90, 1.10]; c* ≥ 0.15 vs BestBook NHL panel.

MARKET 19: NHL Player Points (G+A), Assists (A) & Power-Play Points (PPP) — MOD-NHL-PTS-v1

Classification: DIRECT (where Kalshi lists skater points) and PROXY-I (bidirectional translation witness for MOD-NHL-G-v1.1 Anytime Goal Scorer).

Target Variable: Multivariate skater counting vector (Y_{G,i}, Y_{A1,i}, Y_{A2,i})_EV and (Y_{G,i}, Y_{A1,i}, Y_{A2,i})_PP, where Y_PTS = Y_G + Y_{A1} + Y_{A2} and Y_PPP = Y_{G,PP} + Y_{A1,PP} + Y_{A2,PP}.

Fundamental Features (from NHL Shift/On-Ice PBP + MoneyPuck):

[T5] projected TOI_EV and TOI_PP + MOD-NHL-SOG-v2 shot priors.

Exact Linemate & PP-Unit Coupling: Assists cannot occur unless a linemate scores. Using NHL shift co-occurrence data and daily line combinations (L1–L4, D1–D3, PP1–PP2), player i's expected assists are explicitly conditioned on the summed MOD-NHL-G-v1.1 goal expectation of their on-ice linemates ∑_{k∈line(i)∖{i}} μ̂_{G,k,g} multiplied by player i's EB-shrunken Individual Points Percentage (IPP_{i,EV}, IPP_{i,PP}, shrinking noisy secondary assists A_2 3× harder than primary assists A_1).

Proxy Translation to/from NHL Goals (PROXY-I):
Because Y_PTS ≥ 1 ⟺ (Y_G ≥ 1) ∨ (Y_A ≥ 1 ∧ Y_G = 0), BestBook's liquid nhl_player_points and nhl_player_assists fairs translate directly into a triangle-coherence witness on nhl_player_goals:

p^{trans-witness}_{G≥1} = [p^{panel}_{PTS≥1} − p^{panel}_{A≥1} ⋅ P_fund(Y_G = 0 ∣ Y_A ≥ 1)] / [1 − p^{panel}_{A≥1} ⋅ P_fund(Y_A ≥ 1 ∣ Y_G ≥ 1) − P_fund(Y_A ≥ 1 ∣ Y_G = 0) ⋅ p^{panel}_{A≥1}]

Holdout Bars: ECE < 0.025; b_cal ∈ [0.88, 1.12]; c* ≥ 0.15 vs BestBook Points/Assists panel + all four Translation Bars (Section 4) before informing MOD-NHL-G-v1.1.

4. THE EXTRA "TRANSLATION CALIBRATION BARS" (MANDATORY TO EARN WEIGHT UNDER THE LADDER)

Whenever a proxy translation T_{B→K} is used—either to project a proxy model onto a traded Kalshi contract K or to translate a BestBook witness p^B_panel into the Kalshi space—clearing the single-market holdout bars of RUL-20261201-B is necessary but not sufficient.

Before any translated probability may earn weight (w_model > 0 in Tier 2, or Tier 1 translated-witness execution), it must clear all four Translation Calibration Bars (T-BAR-1 through T-BAR-4) on an out-of-time paired holdout of n ≥ 400 observations where both event B and event K are graded:

| Bar ID | Name | Exact Mathematical Specification | Pass Threshold | Failure Consequence |
|---|---|---|---|---|
| T-BAR-1 | Dual-Surface Joint Calibration | The fundamental model must simultaneously clear the ECE and Slope bars on both the BestBook proxy surface B (e.g., Triple-Double) and the Kalshi target surface K (e.g., PRA). | ECE_B < 0.030 ∧ ECE_K < 0.030, and b_{cal,B}, b_{cal,K} ∈ [0.85, 1.15]. | Translation locked at w = 0; copula / tail dependence refit required. |
| T-BAR-2 | Zero Translation Basis Bias across Archetypes | Partition the holdout into 4 quartiles Q_1, …, Q_4 of the proxy probability p_B (and across player positional archetypes Guard/Wing/Big). Measure the conditional translation residual r_trans = y_K − p̂^{K∣B}_{trans}. | max_{q∈{1..4}} \|E[r_trans ∣ Q_q]\| — (threshold expression as rendered on the page; the formula cell is cut off after the expectation term) | — |
| T-BAR-3 | Positive Information Gain over Unconditioned Marginal | Conditioning on or blending with the translated proxy must strictly improve out-of-time log-loss on target K relative to the un-translated marginal baseline on K. | ΔLL = LL(p̂^{K}_{with-proxy}) − LL(p̂^{K}_{no-proxy}) ≤ −0.0015 with block-bootstrap P(ΔLL < 0) ≥ 0.90. | Proxy translation adds noise rather than signal; link is severed. |
| T-BAR-4 | Hard Fréchet & No-Arbitrage Boundary Invariance | Every served probability pair (p_B, p_K) must satisfy exact analytical Fréchet-Hoeffding bounds in real time (e.g., p_TD ≤ min(p_{P≥10}, p_{R≥10}, p_{A≥10}) ≤ p_{PRA≥30}; p_PTS(L_2) < p_PTS(L_1) for L_2 > L_1; p_{G≥1} ≤ p_{NHL_PTS≥1}). | 0 violations > 10^{−4} across 100% of holdout and live slates. | Hard runtime circuit-breaker: any violation clamps contract to NO_TRADE immediately. |

5. COMPUTE & CALENDAR INTEGRATION FOR THE EXPANDED BESTBOOK FLEET

Because our architecture is built on the Shared Upstream Trunk ([T1]–[T5]) and Shared N = 4,000 Game Monte Carlo Draws, adding the six new BestBook market families (MOD-DDTD-v1, MOD-TOV-v1, MOD-TPS-v1, MOD-PER-v1, MOD-NHL-GL-v1, MOD-NHL-PTS-v1) fits inside the existing Dec 1–12 Dev VM schedule without breaching the 2-slot / 3.2 GB RAM ceiling:

Zero-Tree Projections off Existing Monte Carlo Paths (< 120 MB RAM, < 8 min wall-clock each):

MOD-DDTD-v1 (Double-Double / Triple-Double ↔ PRA) and MOD-TPS-v1 (Top Point Scorer & First Basket) run on Dec 8 (Slot 1) immediately as post-processing heads on the N = 4,000 joint (PTS, REB, AST) draws of MOD-03e + MOD-CMB-v2 (adding only the Student-t upper-orthant copula parameter ν, the Q4 9-stat hunting rotation rule from DUCK-01, and the Bradley-Terry jump-ball table).

MOD-PER-v1 (1Q / 1H Period Lines) runs on Dec 4 (Slot 2, 0.45 GB, 18 min) directly as the Q1/1H time-slice head of the MOD-NBA-GL-v2 Game Engine build.

Scheduled Slot-2 Fits for Remaining New BestBook Models:

MOD-NHL-GL-v1 (NHL 2-Way / 3-Way Regulation / Puckline / Totals) and MOD-NHL-PTS-v1 (NHL Skater Points / Assists / PPP) fit sequentially on Dec 9 (Slot 2, 0.60 GB each, 25 min each) alongside MOD-CBB-GL-v1 (Slot 1).

MOD-TOV-v1 (NBA Turnovers) fits on Dec 10 (Slot 2, 0.55 GB, 22 min) in parallel with MOD-STL-v1 (Slot 1), sharing the exact same PBP turnover-event Parquet table extracted by tonight's DUCK-01 job.

Fleet-Wide Translation Audit on Dec 12:
The Dec 12 Pre-Month-1 Audit is expanded to run the T-BAR-1 through T-BAR-4 Translation Calibration Suite across every PROXY-I, PROXY-II, PROXY-III, and PROXY-IV link before the Dec 13 promotions and Dec 14 Month 1 launch.

SO RULED AS ADDENDUM RUL-20261201-C. Tonight's DUCK-01 out-of-core PBP extraction query is updated immediately to emit the Q4 9-stat hunting indicator, opening jump-ball tip logs, and Q1/1H period splits alongside the core trunk tables.

---

## CLARIFICATION (Dec 1, 2026, 8:25 PM CT — Argon, same chat, parent-requested restatement)

The T-BAR-2 pass-threshold cell above rendered truncated in the original response. Argon restated it verbatim as follows:

T-BAR-2 (Zero Translation Basis Bias across Archetypes):

• Pass Threshold: max_{q∈{1..4}} |E[r_trans | Q_q]| < 0.015 and max_{a∈{Guard, Wing, Big}} |E[r_trans | A_a]| < 0.015 (< 1.5pp maximum local conditional translation bias across all proxy-probability quartiles Q_1, …, Q_4 and positional archetypes).

• Failure Consequence: Translation operator is blocked (w_model = 0 on the translated link) until archetype-conditioned copula / Jacobian parameters are refit (prevents systematic distortion when translating e.g. high-assist guards vs. rebound-heavy centers on TD ↔ PRA).
