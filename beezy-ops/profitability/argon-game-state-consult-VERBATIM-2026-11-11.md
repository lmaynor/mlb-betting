# Argon game-state consult — VERBATIM (Nov 11, 2026)

Session: Nov 11, 2026, 5:27–5:36 PM CST, new chat inside the Gemini notebook "Beezy fyi" (notebook id f4ef1121-4f96-41af-b5d3-d388906acc3e). Packet: ~/workspace/beezy/argon-packets/game-state-consult-2026-11-11.md (attached, send text verbatim from the packet's SEND TEXT section). Response below is Argon's complete response, unedited.

---

Per-Example Verdict Lines

N1 (QB kneel-downs): KEEP as a build — out-of-sample log-loss gain ≥ 0.0015 (15 bps) on QB rush yards and rush attempts in the Nov 24 holdout, plus a monotonic calibration improvement in the ≤ 15.5 yard line bucket, using Q4 win-state kneels only.

N2 (Clock-killing spikes): KILL — base rate of 0.26 plays per game (0.13 per team-game) is at least an order of magnitude below the noise floor of a 32-to-36 attempt prop line.

N3 (Blowout script: run/pass mix): MEASUREMENT-ONLY (Team-specific PROE slope test) — verify on 2023–2024 PBP whether team-specific pass-rate-over-expectation in extreme score states (±10+) improves out-of-sample Q4 play-call prediction over league-pooled state rates + pregame spread by ≥ 0.0020 Brier score before building a Nov 24 prop feature.

N4 (Garbage-time passing vs prevent): MEASUREMENT-ONLY (YPA/CPOE by score-differential bucket) — compute yards per attempt, completion rate, and air-yards share across the seven N3 score buckets in NFL/nflverse/pbp/; dies immediately if trailing 17+ YPA is within ±0.4 yards of neutral-script YPA.

N5 (Goal-line vulture correlation): MEASUREMENT-ONLY (Shrunk team QB-sneak share inside the 2) — compute empirical-Bayes shrunk team QB rush share on goal-to-go at ≤ 2 yards across 2023–2024; promotes to the Nov 24 TD prop rebuild and SGP L3 only if between-team variance is significant (p < 0.01) (effective team spread ≥ 15 pp after shrinkage).

N6 (Shared weather environment): KEEP as a build (Totals-only for Nov 17; shared residual factor deferred to the Nov 24 prop rebuild if it clears the Nov 17 Kalman judgment) — if allowed by the Nov 17 totals model gate, run the Nov 17 holdout with a numeric weather vector, requiring a positive out-of-sample log-loss improvement across the full 2023–2025 sample (n = 541) log-loss or MAE on Nov 17; only if it clears the Nov 17 gate do we pass its game-level residual into the Nov 24 prop residual regression.

N7 (Overtime probability adding plays): KILL — a 5.3% OT base rate adding 14.0 total scrimmage plays (7.0 per team) equates to +0.37 expected plays per team per game, and the variance between a pick'em (~8% OT) and a −10 spread (~2.5% OT) is ±0.20 team plays (≤ 0.08 touches for a high-usage starter), which is completely unpriceable.

B1 (Blowout minutes truncation): KEEP as a build (Inside Arm S harness) — add abs(closing_spread) * starter_flag and team-level blowout pull-speed random effects to the NBA minutes program's Arm S; must reduce band-mapped MAE by ≥ 0.15 minutes overall and ≥ 0.35 minutes in games with |spread| ≥ 9.5.

B2 (Endgame intentional fouling): KILL — ESPN PBP mirror is unbanked, and the pregame spread already prices late-game foul-induced possession volume; the marginal add is sub-minute noise.

B3 (Overtime expectation): KILL — same arithmetic fatal flaw as N7: a ∼6% NBA OT rate adding 5 starter minutes equals 0.30 expected minutes per game, and the spread-conditional differential (∼0.15 minutes) is below the precision of any rotation model.

B4 (Foul-trouble minutes truncation): KILL — requires unbanked PBP foul timestamps, and pregame player foul-rate priors already price the only signal we could access; no measurable ex-ante edge.

B5 (Shared pace factor): KEEP as an L3 stratification check (KILL as a standalone marginal build) — if team_pace_sum_residual (projected pace minus implied-total expectation) shifts same-game counting-stat residual correlation by ≥ 0.03 inside L3 buckets, keep it as an L3 conditioning variable; otherwise kill it entirely as a marginal build.

H1 (Goalie pull): MEASUREMENT-ONLY (D1 live cohort residual audit) — partition the shipped D1 saves model residuals by pull-state when trailing by 1–2 goals at the 15:00 mark of Period 3. Promotes to a D1 feature only if mean signed residuals shift by ≥ 0.45 saves or tail calibration (≥ 32.5 saves) degrades by ≥ 0.0030 log-loss in the pull-state subset.

H2 (Score effects on shot rates): MEASUREMENT-ONLY (PBP state-duration join for per-60 rates) — join NHL/raw/pbp/ clock durations to shots_2024.csv to compute true 5v5 SOG/60 by score state and team-specific score-effect slopes; promotes to the Nov 24 discovery screen if state terms deliver ≥ 0.0010 out-of-sample log-loss gain over consensus.

H3 (Power-play distribution by discipline matchup): MEASUREMENT-ONLY (Bundled free inside H2 PBP job) — reuse the NHL/raw/pbp/ duration parser and test whether team_penalties_taken_rate * opp_penalties_drawn_rate explains variance beyond additive team rates (F-test p < 0.01, R² lift ≥ 1.5%); otherwise dies with zero standalone engineering spend.

M1 (Pitcher hook state): KEEP inside existing Pack 4 D6 container — no new build or scope expansion; estimated hook probability implements a state-conditional survivor function for replacing Barnhart accounting: confirm real-time game over/under state does not materially bias the D6 hazard if every team is equally at risk to switch closers.

M2 (Position-player pitching in blowouts): KILL — occurs in < 1.5% of MLB team-games, exclusively at 8+ run differentials in the 8th/9th inning, contributing < 0.01 expected hits/total bases pregame.

Measurement Nitpicks (Where the Packet's Math Fails the Claim)

N1 (Kneels) Q2 Contamination & Conditioning Bias: The packet notes that 22.6% of kneels occur in Q2 (end-of-half clock kill) vs 77.1% in Q4. Q2 kneels are driven by field position and remaining clock with < 25 seconds left—they are independent of full-game win probability. Leaving Q2 kneels in the 834-play numerator contaminates the win-probability mechanism. Worse, restricting the denominator to QBs with ≥ 3 rush attempts and ≥ 10 rush yards (n = 893 QB-games) introduces severe selection bias: pocket passers with 0 designed runs who take two Q4 kneels finish with 2 attempts for −2 yards and are excluded from your sample, whereas mobile QBs whose lines sit at 38.5 yards are included (where a −1.91 yard loss is a trivial 5% perturbation). The exact population where kneels cross half-yard lines is low-rushing pocket passers (lines at 1.5 to 7.5 yards), whom your ≥ 10 yard filter threw in the trash.

N3 (Blowout Mix) Endogeneity / Reverse Causality: In Q4 realized states, teams down 10–16 pass 81.0% of the time while teams down 17+ pass 74.9%. That is realized-state conditioning, not pregame predictable variance. Pregame, a −3.5 favorite and a −3.5 underdog have symmetric access to the +10 and −10 buckets; the book's spread and total already integrate the league-average state curve over the implied-win-probability distribution. Realized Q4 pass rates prove only that football coaches call passes when losing; they provide zero evidence that pregame spread predicts the realization.

N5 (Goal-Line Vulture) Selection on Success: Filtering to rushers attempted a pass that season contaminates the 36.7% QB rush share with gadget plays, Philly Tush Push outliers, and mobile QB scrambles from the 2-yard line. Without stripping Jalen Hurts and Josh Allen—whom the market already prices at −140 to −210 Anytime TD—a league-pooled 36.7% says nothing about whether the remaining 30 teams deviate from market TD pricing.

B1 (NBA Blowout Minutes) Realized vs. Ex-Ante Attenuation: You measured a 4.8-minute starter haircut (32.5 vs 27.7 minutes) conditioning on realized final margins (≤ 5 vs 20+). Pregame closing spreads have an RMSE of ∼ 11.5–12.0 points against realized NBA margins. When you project that 4.8-minute realized step function onto pregame closing spreads (e.g., |spread| = 10.5 vs |spread| = 2.5), normal kernel smoothing attenuates the ex-ante expected minutes delta from 4.8 minutes down to ∼ 1.1–1.6 minutes. That is still large enough to test in Arm S, but presenting 4.8 minutes as the effect size overstates the pregame signal by 3×.

B5 (NBA Pace) Denominator Circularity: You defined the possessions proxy as FGA + 0.44 ⋅ FTA − ORB + TOV and split games into quartiles on that ex-post quantity, finding +7% starter points (16.2 vs 15.1). Because made field goals and free throws are simultaneously the numerator of points and the primary driver of your possessions proxy, the correlation between pace quartile and starter points is largely mechanical. The residual test in B5's verdict does not share this flaw because it uses projected (pregame) pace, but the descriptive +7% number cannot be cited as evidence for a 'shared pace factor' at tip-off.

H1 & H2 (NHL Pulls & Score Effects) Exposure Conflation: In H1, saying 33.4% of leading-team SOG in the final 5 minutes of 1-goal games are at an empty net (n = 800) tells us nothing about how the trailing team's 6-on-5 flurry shifts the leading goalie's save distribution. It quantifies which end of the ice shots occur at, not who has to make saves. In H2, accumulating raw shots per game by score state (tied: 21.0, down 1: 17.3, up 1: 14.8) measures how long games sit at 0–0 in Period 1, not shot rates. Acknowledging the caveat in prose does not salvage the table—those numbers are strictly unusable until they are divide by true NHL/raw/pbp/ clock durations to form per-60 rates.

(a) Architecture Per Sport

Section 5's ladder audit is decisive and kills the cross-cutting 'latent script-mixture for fat tails' thesis as a global build. Because books widen vigorish from ∼ 2.0 pp at the main line to 8–9 pp at alt rungs while shrinking consensus deviation from 4.42 pp to 1.72 pp, integrating a continuous latent script mixture to hunt fat tails in single-prop ladders is mathematically negative-EV at the alt prices you would have to pay for them. We are not building a multi-regime simulation engine after the hierarchical NFL model just lost to a market-anchored II / residual on the same banker. The architecture is not 'build a better script simulator': it is 'attach explicit, pregame-predictable state features to the marginals you already have, and let SGP L3 handle realized correlation.'

NFL: Explicit State Features inside the Market-Anchored Residual (Marginal) + Discrete Archetype Conditioned SGP L3. Where a game-state mechanism survives (N1 kneels, and potentially N3/N5 if they pass measurement), add the mechanism as a numeric feature calculated from pregame inputs: E[kneel_yards] = P(win) × team_kneel_rate_given_win × (−1.12) directly into the residual regression against the de-vigged market line. For already-priced environments (weather, OT), the feature is already implicit in the market line, so adding it as a raw column only double-counts. Let SGP L3 handle within-game correlation via discrete environment buckets (implied_total x win_prob). Do not build latent script mixtures. If you are tempted to launch a 90-day script simulator rebuild, instead allocate that capacity to the arbitrage strategy already discovered—testing whether market QB rushing line errors can be converted to a different SGP archetype price.

NBA: Explicit State Features inside the Minutes Program (Arm S) Only. In the NBA, game state operates almost exclusively through truncated playing time. The mechanism is already well-modeled by the NBA minutes program's Arm S, which predicts playing time from the de-vigged market and rotation priors. Because our counting-stat under signals are downstream of the minutes program, projected margin (abs(spread)) and coach blowout-pull propensity belong strictly inside Arm S's minutes prediction model. Do not add script layers to per-minute rate models. The only place where within-game correlation matters is SGP L3, where Starter_Under × Bench_Backup_Over pairs must be stratified by win_prob / spread so the model learns how that negative offset intensifies in blowouts.

NHL: Explicit State Terms inside the D1 / Soft-Layer Workload Models (Post-Measurement Only). Hockey game states operate through identifiable, observable mechanisms (early goalie pulls, score-driven shot surges, and empty-net scoring inflation), but they are conditional on realized states (score, time left, and goal differential), not pregame probabilities. However, because the probability of entering the final 5 minutes within 1 goal varies weakly across the pregame price gradient (favorites at −110 have a 42–50% chance of being within 1 goal at 15:00 of Period 3, vs 33–40% for +220 underdogs — and, once the goal drought is over, the market has priced empty-net scoring rates into the total at roughly −110 and −220), a latent script-mixture adds minimal variance separation across games. If H1/H2 clear their measurement bars, the correct move is to add explicit slope terms (team_score_effect_slope * win_prob, opp_early_pull_coach_flag * win_prob) inside the SOG/saves workload regressions. Do not rebuild SGP L3 for single-similarity hockey environments or migrate L3's NBA starter/bench stratification to hockey.

MLB: Hazard-State Architecture Inside Pack 4 D6 Only. Pitcher outs (M1) is inherently a survival/stopping-time problem, so the hook probability is itself a hazard function evaluated on the state variable at each out. State architecture here means a conditional multivariate hazard-rate vector in log-odds space, with real-time game state (trailing / leading by 3+ runs, called third time through the order, and bullpen's remaining availability) as time-varying covariates in the hazard rate. This is the correct architecture for M1 because the only game-state mechanism that survives is a state-conditional stopping time. No other MLB prop surface warrants game-state architecture. That means no cross-cutting latent script mixture for position players (M2 is a rounding error), no script simulation for bullpen leverage timing, and no within-game correlation layer for batter props.

(c) Sequencing Against the November / December Calendar

Nothing in this packet jumps the queue ahead of existing registered gates, and nothing touches a live cohort. Every surviving example has a delivery date tied to an already-committed evaluation, not to this consult's enthusiasm.

Before Nov 17, 2026 (NFL 2D Kalman Totals Judgment, n = 541): N6 (Structured Weather): Already authorized under Pack 3 D6. Grade the 2D Kalman totals model on Nov 17 with and without the numeric weather vector. If the weather-augmented model improves out-of-sample log-loss on the 2D Kalman totals holdout, retain weather vectors in the Nov 24 prop residual evaluation as a control, not as a prop feature. Zero prop work occurs before Nov 17.

Between Nov 11 and Nov 24, 2026 (NFL Holdout & NHL SOG Discovery Screen): NFL Rebuild Track: Implement N1 (Q4 win-state kneel feature, fixing the < 10 yard filter bug) directly in the Nov 24 holdout evaluation. Run the read-only PBP measurements for N3 (team PROE slopes in ±10+ states), N4 (YPA/CPOE by score bucket), and N5 (shrunk team QB-sneak share inside the 2). Only those that pass their measurement bar get a feature column in the Nov 24 holdout run. If they fail at measurement, they are excluded from the prop feature set, but that does not block N1's already-authorized Q4 win-state kneel feature. NHL SOG Discovery Track: Run the NHL/raw/pbp/ state-duration join (H2+ bundled H3) before Nov 24 so true 5v5 SOG/60 score-effect slopes can be tested on the Nov 24 soft-layer discovery screen; if the join data are not available by Nov 24, the discovery screen proceeds without H2 and without delaying the SOG model. NBA Minutes Track: Run the B1 (abs(spread) * starter_flag) experiment inside the existing Arm S offline harness on the registered 2024–25 / 2025–26 split. It does not wait for NFL/NHL dates because the Arm S harness is already built and merged. The B1 experiment's outcome will not alter the NFL or NHL plans, and the NFL rebuild will not alter the NBA minutes program.

Wait Until After Dec 21 / Dec 28, 2026 (NHL Saves D1 & Skater Judgments): H1 (Goalie Pull): Strictly frozen out of live D1 saves officials until the n = 400 / Dec 21 judgment completes. You may run the read-only residual partition on banked/live D1 predictions in December, but no model change goes live, and no new H1 test can be a blocker for the Dec 21 gate. Do not extend the D1 saves horizon, and do not test any H1 variant outside the D1 live cohort (the Dec 28 skater D1 judgment is similarly gated).

Wait Until Feb 1, 2027: M1 (Pitcher Hook): Remains inside the Pack 4 D6 schedule; do not expedite or de-prioritize a full MLB build based on this consult. H1 and M1 are the only examples with post-December dates, and both are inside already-scheduled evaluations.

(d) Scope Collisions: Marginals vs. SGP L3, NBA Minutes, and Saves D1

Rule on Marginals-First vs. L3-First: Marginals-first is mandatory whenever both claim the same structure, because integrating a team-specific state propensity into the residual model pre-commits the environment distribution; L3's realized-state co-movement must then be conditioned on the marginal's pregame environment, not the realized bucket.

How they split cleanly: Marginal models get the team-specific state propensity integrated over the pregame environment bucket (E[Z_i]). SGP L3 gets the realized state co-movement conditioned on the pregame environment bucket (Cov(Z_i, Z_j | implied_total, win_prob)).

Impact on SGP Proxy Hierarchy L3: B5 (Pace) does not change L3 unless the residual pace diagnostic (≥ 0.03 correlation shift inside implied-total cells) passes; otherwise implied_total x win_prob already captures it.

N5 (Goal-Line Vulture) and B1 (Starter vs. Bench Blowout Truncation) require archetype-pair interaction terms (QB_TD x RB1_TD (same-team) in NFL and Starter_Under x Bench_Backup_Over (same-position-group) in NBA) must be stratified by the win_prob / spread axis of L3, because their negative correlation intensifies non-linearly as |spread| grows. Nothing else in this packet changes SGP L3's existing structure. Do not expand L3's archetypes based on this consult's measurement-only verdicts.

Impact on NBA Minutes Program Scope (B1): Yes, B1 expands Arm S's feature scope to include closing spread features (abs(spread), spread, and abs(spread) * starter_flag) plus a shrunk coach blowout-pull random effect. However, it is governed by Arm S's existing pre-registered evaluation split and band-mapped MAE metric; it does not add a new evaluation, a new left-join, or a new modeling program. Do not add a 'script mixture' to the NBA minutes program or the counting-stat under signals.

Impact on Saves D1 Gate Design (H1): Zero change to the Dec 21 / n = 400 D1 gate. Modifying a live flagship cohort mid-stream invalidates the sequential test. H1 is evaluated strictly as a post-hoc residual partition on the existing D1 live cohort, not as a D1 gate redesign. If the D1 gate fails on its own terms on Dec 21, H1 cannot rescue it.

(e) Evidence Demands for Next Consult & Automatic Kill Triggers

Bring a single summary table per surviving item to the corresponding gate review. Any item failing its auto-kill threshold is dead, regardless of its mechanism's narrative appeal.

N1 (QB Kneels — present at Nov 24 NFL review): Demand: Re-run on NFL/nflverse/pbp/ removing Q2 kneels and removing the ≥ 10 rush-yard filter (include all starting QBs with posted rush lines). Report out-of-sample log-loss delta and calibration curve on QB rush yards and rush attempts in the Nov 24 holdout, using Q4 win-state kneels only, and report the distribution of calibration errors across the ≤ 15.5 yard line bucket. Auto-Kill: Log-loss improvement < 0.0015 on the Nov 24 holdout, or overall NFL prop rebuild fails its Nov 24 gate.

N3 & N4 (Blowout Mix & Prevent Yield — present at Nov 24 NFL review): Demand: State-bucketed table of YPA, CPOE, and team-specific Q4 pass-rate-over-expectation stability from 2023 → 2024. If Year-to-Year team slope correlation r ≥ 0.25 and N4 trailing-17+ YPA delta > 0.4 yards, report Nov 24 holdout log-loss delta for favorites vs underdogs. Auto-Kill: Year-to-year team state-PROE correlation r < 0.20, trailing-17+ YPA within ±0.4 yards of neutral script, or Nov 24 holdout log-loss gain < 0.0010.

N5 (Goal-Line Vulture — present at Nov 24 NFL review): Demand: Empirical-Bayes shrunk team QB rush share at ≤ 2 yards (excluding Hurts/Allen to test non-outlier signal) and log-loss delta on Anytime TD / Rush TD props in the Nov 24 holdout. Auto-Kill: Non-Hurts/Allen between-team variance fails p < 0.01 homogeneity test, or TD prop log-loss gain < 0.0010.

N6 (Weather — present at Nov 17 Kalman review): Demand: 2D Kalman totals holdout (n = 541) log-loss and MAE with vs without numeric weather vector. Auto-Kill: Zero or negative log-loss improvement on the Nov 17 totals holdout kills weather for both the Nov 17 totals model and the Nov 24 prop residual evaluation.

B1 (Blowout Minutes — present at next NBA Minutes check-in): Demand: Arm S band-mapped MAE on the 2024–25 / 2025–26 test split before and after adding spread features, reported separately for the full sample and for |spread| < 9.5 and |spread| ≥ 9.5. Auto-Kill: Overall band-mapped MAE improvement < 0.15 minutes or high-spread (|spread| ≥ 9.5) MAE improvement < 0.35 minutes.

B5 (Pace Residual in L3 — present at Workstream G SGP review): Demand: Within-bucket residual correlation matrix comparing implied_total x win_prob stratification alone vs adding projected_pace_residual. Auto-Kill: Mean absolute pairwise correlation shift < 0.03 across same-game counting-stat pairs.

H1 (Goalie Pull — present at Dec 21 Saves D1 review): Demand: D1 live cohort (n = 400) residual comparison between games within 1–2 goals at the 15:00 mark of Period 3 vs all other games, computed on the post-hoc residual audit. Auto-Kill: Mean signed residual difference < 0.45 saves AND tail log-loss difference < 0.0030.

H2 & H3 (NHL Score Effects & PP Matchup — present at Nov 24 Discovery Screen): Demand: True 5v5 SOG/60 by score state from NHL/raw/pbp/ state durations, team score-effect slope stability, F-test on PP matchup interaction (H3), and log-loss delta on the Nov 24 SOG soft-layer screen. Auto-Kill: H3 dies if interaction R² lift < 1.5% (p ≥ 0.01); H2 dies if Nov 24 SOG screen log-loss gain < 0.0010.

Argon
