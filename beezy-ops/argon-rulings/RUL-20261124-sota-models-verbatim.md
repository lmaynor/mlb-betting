# RUL-20261124-sota-models — VERBATIM (Neon High, Gemini web app)

- Consult: state-of-the-art prop model architecture (MOD-04 design), fresh chat, context pack `~/workspace/beezy/aistudio/packs/pack-2026-11-24-sota.md` + `MASTER-PROMPT.md` attached; single submission, no steering.
- Chat: https://gemini.google.com/app/a55c72685153ba50
- Model as displayed in the picker: **Neon High** (verified before and after sending).
- Times (America/Chicago): message sent Tue Nov 24, 2026, 11:32 PM; response finished 11:42 PM (runtime-measured window 11:31–11:43 PM).
- Fidelity note: transcribed from the rendered chat page by the browser lane; inline code, math symbols, and citation markers render as plain text, and a few words in the page's fragmented DOM rendering are reproduced exactly as displayed (flagged in the transcription's own closing note). Substance is complete; character-perfect fidelity of typographic symbols is not claimed.

---

Executive Ruling & Mission Verdict (MOD-04)

Verdict: APPROVE MOD-04 AS A GATED, FRINGE-FIRST PROGRAM — BUILD CLUSTER (a) AS THE PROOF OF CONCEPT, GATE CLUSTER (e) BEHIND MOD-03 PLUMBING, AND FREEZE CLUSTER (f) UNTIL VENUE AVAILABILITY IS PROVEN.

Under MISSION.md, every piece of engineering must clear the work test: it must directly generate validated profit on Luc's bankroll (via automated exchange execution or Luc's recreational book workflow) or strengthen the waitlist and subscription surface that funds faster data. Right now, across 40,532 graded rows from Nov 2–24, 2026, Beezy's raw probabilities beat the betting market in zero families. The MOD-02 recalibration pass proved that re-weighting old moving averages cannot create edge where no new information exists, and the served blend mostly copies the market under Beezy's label. MOD-04 passes the mission test only if it introduces genuinely new pre-game information (lineups, injury-redistributed minutes, play-by-play opportunity rates, shot quality, and game script) inside full-distribution count models that earn real independent weight on untouched holdout data — sharpening taker bets, owner-grade research, and maker quoting under MAK-01 and NOV-03.

At the same time, Luc's spend authorization does not relax the validation gate or the Nov 16, 2026 self-funding rule (RUL-20261116-mission-refined): at least $500/month combined net profit sustained for two consecutive months within 90 days before. Building models for markets with no observed betting venues (NBA turnovers) or unmeasurable outcomes (current NFL props prior to MOD-03's outcome-matching fix) fails the work test and is explicitly blocked by this ruling.

Plain-language definitions (used throughout this record):

Log-Loss (LL): A scoring rule for probability forecasts; lower is better. It heavily penalizes being confidently wrong (e.g., assigning 95% to an outcome that loses).

Brier Score: The average squared error between predicted probabilities and 0/1 outcomes; lower is better. It is the simplest accuracy measure and punishes both bad ranking and bad calibration.

Expected Calibration Error (ECE): The average gap between predicted probabilities (e.g., "60% likely") and actual frequencies (e.g., those events hit 52% of the time); lower is better.

Recalibration Slope: Measures whether a model's spread of probabilities matches reality. A slope of 1.0 is ideal; below 1.0 means the model is overconfident (its highs are too high and lows too low); near 0 means variation across rows is noise.

Blend Weight (c): How much weight our model gets relative to the betting market in the served probability (0.00 = pure market; 1.00 = pure model).

Overdispersion: When real game counts swing more wildly than a simple Poisson distribution predicts (variance > mean).

Negative Binomial (NB): A discrete count distribution (0, 1, 2, …) with two parameters — mean (μ) and dispersion (α) — built to handle overdispersion cleanly.

Hurdle / Zero-Inflated Model: A two-part count model that separately models the probability of recording zero vs. a positive count, then the size of the positive count. Essential for stats where many players record zero.

Empirical Bayes (EB) Shrinkage: Pulling noisy small-sample player averages toward a stable group prior (position/role archetype) so a 3-game hot streak does not become a forecast.

Gradient-Boosted Decision Tree (GBDT): A tree-ensemble machine learning model (e.g., LightGBM/XGBoost) that can output both the mean (μ) and dispersion (α) from tabular features.

Copula: A mathematical bridge that combines separate single-stat probability distributions into a joint distribution while preserving each single-stat distribution exactly.

Probability Integral Transform (PIT): A diagnostic checking whether realized counts fall uniformly across the model's predicted distribution; systematic clustering at 0 or 1 signals miscalibration.

Sports abbreviations: TOI (time on ice), EV/PP/PK (even strength / power play / penalty kill), SOG (shots on goal), xG (expected goals), RZ (red zone), PROE (Pass Rate Over Expected), CPOE (Completion Percentage Over Expected), NGS (Next Gen Stats).

Universal Engineering Standards for All MOD-04 Clusters

Before detailing clusters (a)–(g), four mandatory standards govern every MOD-04 build:

1. Architectural Leak Prevention (Designing Out the *_post Trap): Never rely on human discipline to exclude post-game variables (*_post). Split data physically into two stores: a Pre-Game Feature Store generated by a pure function build_pregame_features(target_date, cutoff_utc) that cannot read any box-score row with game_date >= target_date or any lineup/injury snapshot timestamped after cutoff_utc, and a separate Label Store joined only inside training and grading. Add a hard runtime schema gate that blocks any column matching *_post, actual_*, or outcome_* from entering a feature matrix, plus an automated CI time-travel test proving that deleting all future box scores does not change pre-game predictions.

2. Full Discrete Distributions & Rung Coherence: Every cluster outputs a full discrete probability mass function over {0, 1, 2, …, K} (or integer-binned yardage for NFL) so alternate rungs price directly from the distribution. Never price alternate lines by re-running a separate binary classifier per line. Do not price the opposite side of a priced market by mirroring — model each side's own distribution. Harder-than-main rungs remain refused until tail calibration passes all-rows grading.

3. Serving Pattern & Pre-Lock Refresh: Keep the existing daily-projections Cloud Run pattern: weekly retrains write versioned model bundles to gs://concrete-crow-445205-m4-mlb-data/Models/, and scoring jobs write predictions JSON files (trained_latest.json pattern) consumed by the board with mandatory truthful per-row engine labels (MOD-01, PR #369). Required upgrade for injury-sensitive clusters (NBA and NHL): add a lightweight pre-lock rescore trigger that runs 60 minutes before each game's lock, re-reading only lineup/injury snapshots (PRD-04's ≤60-minute NBA injury-report guardrail) so late scratches and confirmed goalies/lines update probabilities before serving — never after lock.

4. Standing All-Rows Holdout Gate: Because grading only selected picks inflates level by +4 to +6pp and hides calibration failure, every MOD-04 cluster must pass an untouched forward all-rows holdout gate before serving live. Every candidate logs both its market-free raw probability and its blended probability in parallel shadow so the independent signal is measurable on every row.

Cluster Designs (a) – (g)

(a) Low-Count Defensive Counting Stats — NBA Steals, NBA Blocks, NHL Blocked Shots

Verdict & Architecture: Rate × Exposure Decomposition with Shared Exposure Backbone + Distributional Hurdle-NB GBDT.

Why these families can carry real weight (not just "honest small weight forever"): Recreational books price these fringe markets thinly. NBA steals already shows real signal (slope 1.07 ± 0.12, ECE 0.038 beating market 0.048, n = 996) yet sits at blend weight c = 0.00, discarding live signal. NBA blocks (n = 544, slope 0.59 ± 0.14) just moved c: 0.00 → 0.03 via MOD-02, and NHL blocked shots (n = 242, slope 0.67 ± 0.29) sits at c = 0.00 with no trained model in GCS. High single-game randomness caps predictability below elite volume stats, so the realistic ceiling is a moderate independent weight (c ∈ [0.20, 0.45]) — well above "small weight forever," and directly valuable for 0c maker quoting on Novig (MAK-01, NOV-03).

Model class & distribution family: Two-stage model. Stage 1 is the sport's shared Expected Exposure Model (NBA minutes distribution: μ^min, σ^min; NHL EV + PK TOI). Stage 2 is a Distributional GBDT (LightGBM/XGBoost with custom log-likelihood) outputting per-player (π_i, per-minute rate λ_i, dispersion α_i) for NBA blocks and steals (handling structural zeros for perimeter guards on blocks and low-usage players) and (λ_i, α_i) for NHL blocked shots. Integrating Stage 2 across a 5-point Gauss-Hermite quadrature of Stage 1's predicted minutes distribution to produce the final count distribution, with a hurdle component for structural zeros. This design directly targets the observed calibration failures: NBA blocks (slope 0.59) and NHL blocked shots (slope 0.67).

Hierarchy, game environment, and pre-game injuries: Initialize per-minute rates with Hierarchical Empirical Bayes shrinkage toward position/role archetype priors (rim-protecting bigs vs. perimeter guards for blocks; ball-hawking guards vs. low-steal wings for steals; defensemen vs. forwards for NHL blocked shots). Opponent pace, total, and spread set the game environment. Pre-game injury reports and minutes restrictions update the exposure backbone directly — a vacated starter's minutes flow to the backup's expected exposure before any rate is applied.

Feature Set (traced to §4 banked inventory):

Banked NBA: Rolling prior-window per-36 steals and blocks (L5, L15, L40, season, EB-shrunk), rolling minutes and starter status from NBA/player_boxscores_master.csv; opponent turnover rate, pace, and live-ball vs dead-ball turnover share from NBA/hoopr/pbp/ and team masters; opponent rim/paint shot-attempt share from NBA/shots/shots_2019..2026.parquet; pre-game injury/out flags and vacated teammate minutes from NBA/injuries/official/ and NBA/injuries/espn/; minutes cap/ramp status from NBA/minutes_restriction/arm_s_index/; spread, total, and back-to-back rest from EVSweep/nba_games and schedules.

Banked NHL: Rolling prior-window blocked shots per-60 TOI and TOI from NHL/skater_boxscores_master.csv; defenseman vs forward position from Rosters/nhl.json; opponent shot-attempt volume and point-shot share from NHL/shots/shots_2019..2026.csv; defensive pairings and unit assignments from NHL/lineups/rotowire/; implied team totals and moneyline from EVSweep/nhl_games.

Named DATA BUILDs & Gaps (registry IDs not in pack):

Fringe-Verification Audit — pack §4 notes this memo had not landed at pack assembly (facts not in pack — verify Novig/ProphetX/Kalshi panels and recreational book coverage for NBA steals/blocks and NHL blocked shots before finalizing the proof-of-concept scope).

NHL EV vs PK TOI Split (DATA BUILD if absent) — whether NHL/skater_boxscores_master.csv already splits PK TOI is not in pack; if missing, ingest situation-split TOI from the NHL game API.

NBA Hustle / Deflections & Contested Shots (v2 DATA BUILD, source: NBA.com Stats Hustle API) — not in §4 banked inventory; add as a v2 upgrade once the base Hurdle-NB model clears holdout.

Training & Walk-Forward Calibration Protocol:

Expanding multi-season training window (prior 2–3 seasons + current season); weekly retrain on Sunday; train strictly on pre-game features only (no *_post leakage).

Train strictly prop-market-free (p_model). Apply a constrained logit blend (c fit on prior out-of-fold rows) to produce p_served, then shift the NB/Hurdle-NB location parameter so P(Y > L_main) = p_served across all rungs.

Pre-registered holdout gate: Untouched forward window of ≥ 28 calendar days AND n ≥ 500 all-rows per family. Arithmetic basis from Nov 2–24 (23 days): NBA steals averages 996 / 23 ≈ 43.3 rows/day and NBA blocks averages 544 / 23 ≈ 23.7 rows/day (both clear n = 500 within 28 days), whereas NHL blocked shots averages 242 / 23 ≈ 10.5 rows/day (requires an interim check at n = 250 around day 24 and full gate at n = 500 around 500 / 10.5 ≈ 48 days). Must beat the MOD-02 serving blend on paired LL and Brier with raw slope in [0.75, 1.33] and ECE ≤ 0.035.

Expected Failure Modes & Measurements:

Blowout or foul-trouble minutes truncation — star plays 22 minutes instead of 34, causing over-prediction on favorites. Measurement: residual bias on games with |actual_min - pred_min| > 6 and games with |closing_spread| >= 10.

Arena scorekeeper bias — NBA steals/blocks exhibit persistent arena-level scoring differences. Measure per-arena residual bias by home_team_id with χ² heterogeneity test (p < 0.01 triggers explicit arena random-effect shrinkage).

Chasing 3–5 game defensive spikes — overfitting noisy trailing runs drags holdout slope below 0.75. Measurement: holdout recalibration slope < 0.75 and elevated LL in extreme probability bins (p < 0.35 or p > 0.65).

Compute Plan:

Weekly retrain on 1 Cloud Run Job (4 vCPU, 8 GiB RAM, ~10–15 min per sport); daily + pre-lock score jobs reuse the shared NBA/NHL exposure backbone.

Cost estimate: ~$3–$6/month incremental GCP compute (estimate basis: OPS-15 verified 164 jobs / 5,592 executions cost $27.88/week ≈ $120/month across the entire fleet; adding 2 weekly retrains and lightweight daily scoring is < 5% of fleet runtime).

What would change my mind: If Hurdle-NB shows zero out-of-fold log-loss gain over a simpler Negative Binomial on NBA blocks, ship the simpler NB; if the Fringe-Verification Audit finds no liquid Novig or recreational panel for NHL blocked shots, demote NHL blocked shots to research-only and keep the PoC NBA-only.

(b) Volume Counting Stats — NHL Shots on Goal, NHL Saves, NBA Rebounds

Verdict & Architecture: Opportunity × Rate Decomposition with Covariate-Dependent Dispersion (Two-Parameter Distributional GBDT).

Model class & distribution family: Each stat decomposes into Opportunity × Conversion/Share inside a Two-Parameter Distributional GBDT outputting mean μ_i and game-specific dispersion α_i(x):

NHL Saves: Preserve the proven nhl_trained_v1 backbone (26 leak-free features; archive Oct 2022–Oct 2026 n = 7,350, c = +0.75, t = 7.3; forward slope +0.90 ± 0.43). Upgrade global NegBin dispersion to covariate-dependent dispersion α(x) (capturing goalie-pull and blowout variance), ablate compact shot-quality/rebound-shot features from xgfeat.py, and add a Damped Weekly Regime-Intercept Monitor (a Bayesian/Kalman prior-only global log-rate offset, capped at ±0.05, updated solely from settled prior games) to address the −7.1pp November level bias without reintroducing the broken +6–7pp post-processing bias removed by MOD-01 (PR #369). Critical governance rule: deploy any new saves architecture as a parallel shadow engine (e.g., nhl_saves_sota_v2) until after the Dec 21 promotion judgment at n = 400 (at 305 rows and ~14/day, the live paper track crosses n = 400 in (400 − 305) / 14 ≈ 7 game days; current LL gain is 0.6922 − 0.6955 = −0.0033, making the Dec 21 bar of ≥ +0.0020 already at risk — do not contaminate that live track).

NHL Shots on Goal (SOG): Currently has no trained bundle in GCS and serves hierarchical_v1 at c = 0.29 with an overconfident slope of 0.55 ± 0.08 (n = 3,037). Build nhl_sog_trained_v1 decomposing Expected EV + PP TOI (from line/PP1 deployment) × Unblocked Shot-Attempt Rate × On-Target Rate, integrated over TOI uncertainty to pull slope cleanly back toward 1.0. (Per Hard Constraint 5, the Novig × NHL SOG refusal remains in force regardless of model upgrades.)

NBA Rebounds: Currently slope 0.31 ± 0.10 (n = 1,859), and MOD-02's refit (c = 0.13) failed holdout at slope 1.68. Decompose into Expected Missed Shots Available (team/opponent pace × missed-shot rates split by rim vs 3-point misses, because long misses go to guards/wings while rim misses go to bigs) × Minutes-Integrated Rebound Share (split into offensive vs defensive rebound rates, adjusted explicitly for on-floor teammates' rebound shares and opponent rebounding).

Hierarchy, game environment, and pre-game injuries: Hierarchical EB shrinkage on player shot/rebound rates by position and role; confirmed starters and line/PP1 deployment from NHL/lineups/rotowire/ govern NHL; pre-game frontcourt injury reports and minutes restrictions govern NBA.

Feature Set (traced to §4 banked inventory):

Banked NHL Saves: Existing 26 leak-free features from NHL/goalie_boxscores_master.csv and team masters + confirmed starter from NHL/lineups/rotowire/ + candidate xgfeat.py shot-quality/rebound features from NHL/shots/shots_2019..2026.csv + game total/moneyline from EVSweep/nhl_games.

Banked NHL SOG: NHL/skater_boxscores_master.csv, NHL/shots/shots_2019..2026.csv (individual Corsi/Fenwick attempts, SOG conversion, shot distance, opponent shots allowed by position), NHL/lineups/rotowire/ (top-6 / PP1 deployment), BettingPros 2022–2026 archive, and NHL/sog_backfill/.

Banked NBA Rebounds: NBA/player_boxscores_master.csv (ORB, DRB, minutes, starter), NBA/shots/shots_2019..2026.parquet (team/opponent 3PA vs rim-attempt mix), NBA/hoopr/pbp/ (team missed-shot rates on floor), NBA/injuries/official/ and NBA/injuries/espn/ (vacated frontcourt minutes/rebounds), NBA/minutes_restriction/arm_s_index/, EVSweep/nba_games.

Named DATA BUILDs & Gaps (registry IDs not in pack):

NBA Rebound Chances Tracking (high-value v2 DATA BUILD, source: NBA.com Stats Rebounding API) — not in §4; first verify whether NBA/shots/ already banks rebound chances, then add Rebound Chances as a prioritized DATA BUILD.

Historical NHL/lineups/rotowire/ Depth Check — historical span is not in pack; if history is short, train historical SOG/saves rows on confirmed-starter proxies and restrict Rotowire-dependent features to the available span.

Training & Walk-Forward Calibration Protocol:

Weekly retrain; expanding walk-forward across Oct 2022–present (NHL) and multi-season NBA/training/full_dataset_clean.parquet + boxscores (NBA).

Regime-intercept monitor (Saves & SOG): weekly rolling 14-day all-rows bias alert at ±3.5pp; damped log-rate offset (max ±0.05) enabled only if backtest on the 7,350-row saves archive proves it improves walk-forward LL.

Pre-registered holdout gate: ≥ 28 days untouched AND n ≥ 500 all-rows (SOG, rebounds) or n ≥ 400 (saves post-Dec-21), slope in [0.75, 1.33], ECE ≤ 0.030, paired LL and Brier win over the MOD-02 serving blend.

Expected Failure Modes & Measurements:

Regime-monitor whiplash — chasing a 1-week scoring anomaly worsens forward LL. Measurement: compare weekly regime-offset vs no-offset walk-forward LL.

Late goalie or PP1 scratch after daily scoring — pricing the backup or second-unit skater under starter assumptions. Measurement: pre-lock rescore coverage and residual bias on late-scratch games.

Small-ball lineup shifts in NBA rebounds — team replaces an injured center with a switchable wing instead of the backup big, breaking rebound-share assumptions. Measurement: residual bias on games with a starting center out.

Compute Plan:

Weekly retrain on 1 Cloud Run Job (4 vCPU, 8 GiB RAM, ~15–25 min across all three families); daily + pre-lock scoring reuses the shared exposure backbone.

Cost estimate: ~$5–$10/month incremental GCP compute (estimate basis: comparable to existing weekly Models/nhl_props/ training cadence inside OPS-15's $27.88/week fleet).

What would change my mind: If covariate-dependent dispersion α(x) fails to improve tail Brier/LL over fixed per-family NegBin dispersion, revert to fixed dispersion; if xgfeat.py fails to improve walk-forward LL on the 7,350-row saves archive, keep the 26-feature no-xG set.

(c) Playmaking — NBA Assists, NHL Assists

Verdict & Architecture: Two-Stage Creation × Conversion Decomposition (Distributional Negative-Binomial GBDT).

Why Creation × Conversion beats raw lineup-unit random effects: Assists are uniquely dependent on other players finishing. Model Expected Possessions × Opportunity Creation Rate × On-Floor Teammate Conversion Rate, using hierarchical shrinkage on player creation skill and explicit teammate shooting quality, so a playmaker is not punished when teammates miss open shots — and not rewarded when they run hot.

NBA Assists: Currently slope 0.45 ± 0.10 (n = 1,589), serving at c = 0.00; MOD-02's refit (c = 0.16) produced a real LL gain but failed on slope (1.49, overshot). Splitting creation from teammate shooting separates true playmaking from teammates running hot/cold and should pull slope back inside [0.75, 1.33] while preserving the LL gain. This cluster is injury-sensitive: enforce PRD-04's NBA assists guardrails (injury-report snapshot ≤ 60 min before lock with zero unresolved Q/D).

NHL Assists: Currently trained model serves at c = 0.34 (n = 3,331, slope 0.84, hairline deficit ΔLL +0.006, z = +2.2, our ECE better than market; both MOD-02 candidates failed). Primary assists reflect repeatable playmaking far better than noisy secondary assists; model Primary Assists as the core count and Secondary Assists as a separate, heavily shrunk add-on.

Hierarchy, game environment, and pre-game injuries: EB shrinkage on creation rates by role archetype; team implied totals (EVSweep/*_games) because higher team scoring linearly scales available assists; pre-game injuries and NHL/lineups/rotowire/ update active teammates and PP1 units directly.

Feature Set (traced to §4 banked inventory):

Banked NBA: NBA/hoopr/pbp/ (assist-to-scorer network edges, assisted shot types — rim vs 3PT, team assist ratio, ball-handling usage); NBA/shots/shots_2019..2026.parquet (active teammates' expected eFG% by zone, opponent paint/3PT defense allowed); NBA/player_boxscores_master.csv (rolling AST/36, TOV/36 as ball-dominance proxy, minutes, starter); NBA/injuries/official/ and NBA/injuries/espn/ (vacated primary-handler minutes vs vacated finisher FGA); NBA/minutes_restriction/arm_s_index/; EVSweep/nba_games (implied team total).

Banked NHL: NHL/skater_boxscores_master.csv, NHL/shots/shots_2019..2026.csv (on-ice team xG rate, opponent xGA, opposing goalie save% above expected), NHL/lineups/rotowire/ (linemates' rolling xG rates and PP1 assignment), EVSweep/nhl_games (implied team goals).

Named DATA BUILDs & Gaps (registry IDs not in pack):

NBA Potential Assists & Passes Made (required v2 DATA BUILD for sustained NBA assist edge, source: NBA.com Stats Passing API) — NBA/hoopr/pbp/ records only made assisted baskets, not missed shots after a pass; without Potential Assists, creation rate is confounded by teammate shooting variance. Ship the banked-feature version first, then add this DATA BUILD and re-gate.

NHL Primary vs Secondary Assist Split (DATA BUILD if absent) — whether NHL/skater_boxscores_master.csv splits primary/secondary assists is not in pack; if not, parse from NHL game PBP API.

Training & Walk-Forward Calibration Protocol:

Weekly retrain; mandatory pre-lock rescore (≤ 60 min pre-tip/puck drop) to honor PRD-04 and capture confirmed active teammates.

Market-free p_model blended via walk-forward constrained logit blend; full discrete NegBin PMF shifted to match p_served at the main line.

Pre-registered holdout gate: ≥ 28 days untouched AND n ≥ 500 all-rows per family; slope in [0.75, 1.33], ECE ≤ 0.030, paired LL and Brier win over MOD-02 serving blend (c = 0.00 NBA, c = 0.34 NHL).

Expected Failure Modes & Measurements:

Unresolved Questionable/Doubtful teammate at score time — flips projected assists by 1.5–2.5 per game. Measurement: residual bias on games with any unresolved Q/D at lock; enforce PRD-04's zero-unresolved-Q/D gate.

Teammate shooting variance bleeding into creation rate (prior to Potential Assists DATA BUILD). Measurement: holdout slope drifting below 0.75 or overshooting above 1.33 (repeating MOD-02's 1.49 failure).

In-game NHL line blending — coaches shuffle lines mid-game, invalidating pre-game Rotowire linemate features. Measurement: residual bias on games where linemate TOI share deviates sharply from pre-game expectation.

Compute Plan:

Weekly retrain on 1 Cloud Run Job (4 vCPU, 8 GiB RAM, ~15 min); daily + pre-lock score (~2 min); optional v2 Passing API ingestion adds one lightweight daily job.

Cost estimate: ~$4–$8/month incremental GCP compute (estimate basis: ~5% incremental load on OPS-15's $27.88/week fleet).

What would change my mind: If banked PBP + injury/teammate features alone achieve NBA assists holdout slope in [0.85, 1.15] with ΔLL ≤ −0.0030 vs market, skip the NBA Passing API DATA BUILD. If NHL primary/secondary splitting fails to beat a unified assists model on walk-forward LL, keep the unified model.

(d) Scoring — NBA Points, NBA Threes, NHL Goals, NHL Points

Verdict & Architecture: Split Structurally — Generative Minutes × Usage × Shot-Quality Backbone for NBA Points/Threes (with NBA Points on One Strict Proving Gate, Demote to c = 0.00 if Proving Gate Fails); Shot-Quality Distributional NegBin GBDT for NHL Goals & Points.

Honest mission ruling on NBA Points: NBA points is currently the audit's worst single-stat row: slope −0.07 ± 0.07 (n = 1,937), LL 0.744 vs market 0.692 (z = +5.0), carrying c = 0.06 only because MOD-02's demotion fell within noise. NBA points is also the sharpest, most liquid prop market in sports. Ruling: Build the shared Minutes × Usage × Shot-Quality backbone (which clusters (a), (b), (c), and (g) also need), benchmark it against the unserved repo XGBoost baseline (nba/props/train.py, audited under MOD-03), and give NBA points one strict proving shot: holdout raw slope must jump from −0.07 to ≥ 0.50 AND blended LL must beat market consensus. If it fails, formally accept LEVEL-ONLY (c = 0.00) as NBA points' honest ceiling and stop burning cycles trying to out-price the sharpest market on the board.

Model class & distribution family:

NBA Points: Structural decomposition (Minutes × Pace × [FGA/Min + 0.44·FTA/Min] × Shot-Zone Expected Efficiency) feeding a Two-Parameter Distributional GBDT (compare direct Negative Binomial vs discretized Skew-Normal on FT + 2·2PM + 3·3PM sum on out-of-fold LL, shipping whichever wins tail + main-line calibration).

NBA Threes: Currently slope 0.50 ± 0.10 (n = 1,625, c = 0.07). Attempt-driven discrete count (Expected Minutes × 3PA/Min × EB-Shrunk Zone-Adjusted 3P%) outputting a Negative Binomial (or Beta-Binomial over NegBin attempts) PMF.

NHL Goals & NHL Points: NHL goals is our healthiest volume family (n = 5,364, slope 0.83 ± 0.05, ECE 0.011 beating market 0.016, trained c = 0.37); NHL points moved c: 0.175 → 0.43 provisionally in MOD-02 (n = 3,945, slope 0.86). Upgrade both to Covariate-Dispersion Distributional NegBin GBDTs incorporating shot-level xG and Rotowire line/PP1 deployment.

Hierarchy, game environment, and pre-game injuries: EB shrinkage on shooting percentages (critical in small samples); pace, implied team total, and spread set the game environment; pre-game injuries and minutes restrictions redistribute usage to remaining scorers.

Feature Set (traced to §4 banked inventory):

Banked NBA: NBA/player_boxscores_master.csv (FGA, 3PA, FTA, minutes, starter, rest/B2B); NBA/shots/shots_2019..2026.parquet (player shot distribution across rim/midrange/corner-3/above-break-3, player shooting skill over expected); NBA/hoopr/pbp/ (pace, free-throw drawing rate, historical on/off usage shifts when key teammates sit); NBA/injuries/official/ and NBA/injuries/espn/ (vacated usage/FGA); NBA/minutes_restriction/arm_s_index/; EVSweep/nba_games (implied team total & spread).

Banked NHL: NHL/skater_boxscores_master.csv; NHL/shots/shots_2019..2026.csv (individual xG/60, high-danger attempts, EB-shrunk shooting talent above xG, opponent xGA/60); NHL/goalie_boxscores_master.csv (opposing starter save% above expected); NHL/lineups/rotowire/ (line, PP1 status, linemates); EVSweep/nhl_games.

Named DATA BUILDs: None required to start — all shot-level, PBP, injury, and lineup inputs are already banked.

Training & Walk-Forward Calibration Protocol:

Weekly retrain; pre-lock injury/lineup rescore. First complete MOD-03's banked-record audit of existing unserved nba/props/train.py models (Models/NBA/props/ is currently empty) to establish the exact benchmark floor.

Pre-registered holdout gate: ≥ 28 days untouched, n ≥ 500 all-rows per family; slope in [0.75, 1.33], ECE ≤ 0.030, paired LL and Brier win over MOD-02. NBA Points special kill clause: if raw holdout slope < 0.50 or blended LL fails to beat market, demote NBA points permanently to LEVEL-ONLY (c = 0.00).

Expected Failure Modes & Measurements:

Blowout 4th-quarter benching (NBA points/threes) — creates a heavy left tail missed by symmetric distributions. Measurement: residual bias on games with |closing_spread| >= 8.5.

Hot shooting-percentage mirage (NHL goals & NBA threes) — chasing 10-game shooting streaks drags slope below 0.75. Measurement: calibration slope isolated to top-decile trailing SH% / 3P% players.

Usage cannibalization errors when multiple stars return from injury. Measurement: residual bias on games with ≥ 2 starters returning from injury or under arm_s_index restriction.

Compute Plan:

Weekly retrain on 1 Cloud Run Job (4 vCPU, 8 GiB RAM, ~20–30 min across NBA & NHL scoring); daily + pre-lock scoring.

Cost estimate: ~$6–$12/month incremental GCP compute (estimate basis: equivalent to existing NHL training cadence inside OPS-15's $27.88/week fleet).

What would change my mind: If NBA points clears raw holdout slope ≥ 0.75 and beats market LL on untouched data using the minutes/usage/shot-quality backbone, promote it out of probation to a normal gated cluster; if the discretized Skew-Normal beats direct NegBin on tail LL by ≥ +0.0020, ship Skew-Normal for points.

(e) NFL Fringe — Pass Attempts, Completions, Interceptions, Rush Attempts, Rush Yards, Receptions, Receiving Yards, Anytime TD

Verdict & Architecture: Hierarchical Game-Script Opportunity Model (Team Play Volume × Pass/Run Script × Snap/Target/Carry Share × Efficiency) with Heavy Market Anchoring — STRICTLY GATED BEHIND MOD-03's Outcome-Matching Fix and Historical Odds Verification.

Why pure per-player ML fails here: Weekly cadence produces tiny forward samples (37–41 rows/family for the Nov 2–24 window), and current NFL rows are unmeasurable: outcome-matching gaps make active-zero games indistinguishable from inactives, and the audit's NFL ΔLL range (−0.0066 to −0.0447) is computed on contaminated rows and is barred from live serving. Meanwhile, Beezy's banked NFL data (NFL/nflverse/ PBP, participation/snap counts, depth charts, injuries, FTN charting, Next Gen Stats, PFR advanced) is the deepest in the program. The only viable SOTA construction is a multi-season Hierarchical Game-Script Opportunity Model (strong team-level priors, player shares shrunk toward depth-chart role).

Distribution families by sub-type:

Count props (Pass Attempts, Completions, Rush Attempts, Receptions, Interceptions): Negative Binomial (or Hurdle-NB for interceptions and low-target receivers).

Yardage props (Rush Yards, Receiving Yards): Hurdle-Gamma / Compound Poisson-Gamma (Tweedie) discretized to integer yards.

Anytime TD: Poisson / NegBin Touchdown Count Model decomposed into RZ Carries × RZ Rush TD% + RZ Targets × RZ Rec TD% + Explosive Non-RZ TD Rate, outputting P(TD ≥ 1) = 1 − P(TD = 0) while pricing 2+ TD rungs coherently.

Mandatory measurement prerequisites before ANY NFL family serves at c > 0.00:

Zero-Stat vs Inactive Resolution (MOD-03): Currently NFL/nflverse/player_stats/ omits zero-stat players, making active-zero games indistinguishable from inactives (pack notes anytime TD rows are the worst affected). Join NFL/nflverse/ participation (snap counts) + official inactive lists until ≥ 98% of board rows match cleanly before grading or serving any NFL model.

Replace arbitrary default c = 0.10 with c = 0.00 immediately until earned; run a multi-season walk-forward backtest against banked historical NFL prop odds (verify BNK-11 coverage first) and require n ≥ 200 cleanly matched all-rows per family (prioritizing high-volume families first: receptions, receiving yards, rush attempts, anytime TD) before any live weight.

Feature Set (traced to §4 banked inventory):

Banked NFL: NFL/nflverse/pbp/ (team plays/game, Pass Rate Over Expected [PROE], red-zone share, air yards, CPOE, sack/pressure rate, opponent defensive tendencies); NFL/nflverse/ participation (snap counts, 11 vs 12 personnel rates); NFL/nflverse/ depth charts and injuries (vacated target/carry share when WR1/RB1 sits); NFL/nflverse/ FTN charting (play-action, blitz rate, contested targets); NFL/nflverse/ Next Gen Stats passing/receiving/rushing (separation, cushion, time to throw, rush yards over expected); NFL/nflverse/ PFR advanced defense/passing/receiving; EVSweep/nfl_games (spread and total driving pass/run script).

Named DATA BUILDs & Gaps (registry IDs not in pack):

MOD-03 NFL Outcome-Matching Fix (existing MOD-03 scope — hard prerequisite).

Historical NFL Prop Odds Span Audit / DATA BUILD — whether BNK-11 (Action Network backfill) holds multi-season NFL player prop odds is not in pack; verify first, and if missing, ingest a multi-season historical odds source before backtesting.

90-Minute Pre-Kickoff Official Inactive Feed (DATA BUILD) — §4 banks weekly practice injury reports (NFL/nflverse/), not real-time 90-minute Sunday inactive announcements (not in pack); required for live Sunday execution.

Pre-Game Outdoor Weather Feed (DATA BUILD) — stadium wind/precipitation forecasts for live Sunday scoring (not in pack); required for outdoor games.

Training & Walk-Forward Calibration Protocol:

Multi-season expanding walk-forward (train seasons S−3 … S−1 + weeks 1 … w−1; score week w untouched). Weekly retrain Tuesday/Wednesday after Monday Night Football data lands; score Thu/Sun-morning with a 90-minute pre-kickoff inactive rescore. Benchmark against the repo's unserved NFL XGBoost models (MOD-03 audit) and market consensus.

Pre-registered holdout gate: Multi-season walk-forward LL win over market PLUS live forward gate of ≥ 200 cleanly matched all-rows (≥ 98% match rate), raw slope in [0.75, 1.33], ECE ≤ 0.035.

Expected Failure Modes & Measurements:

Residual DNP/active-zero contamination — inflates hit-rate bias. Measurement: unmatched board-row rate > 2% or disagreement against official gamebook actives.

Coaching/QB regime breaks — multi-season team pass-rate priors fail when a team swaps head coach or starting QB. Measurement: residual bias in the first 4 weeks after a coaching/QB change.

Unmodeled wind/weather games — suppresses pass volume and shifts carries upward. Measurement: residual bias on games with sustained wind ≥ 15 mph.

Compute Plan:

Weekly Tuesday/Wednesday retrain on 1 Cloud Run Job (4 vCPU, 8 GiB RAM, ~15–20 min); 3 scoring runs/week (Thu, Sun-morning, Sun pre-kickoff rescore).

Cost estimate: ~$3–$5/month incremental GCP compute (estimate basis: runs 1–3 days/week during NFL season only, inside OPS-15's $27.88/week fleet).

What would change my mind: If multi-season walk-forward using NGS + FTN + snap counts + injury-vacated share fails to beat market LL on cleanly matched rows, accept NFL fringe as LEVEL-ONLY (c = 0.00) and stop building NFL models; if it beats market LL by ≥ +0.0050 with slope in [0.75, 1.33], promote receptions and anytime TD to normal gated serving.

(f) Turnovers — NBA Turnovers (Greenfield)

Verdict & Mission Test Ruling: DO NOT BUILD NOW — FAILS THE MISSION.md WORK TEST TODAY. FREEZE BEHIND A 7-DAY VENUE AVAILABILITY PROBE.

Plain mission verdict: Tonight's venue probes observed zero book panels for NBA turnovers (EVSweep/nba_props has n = 0 priced rows, and no active exchange or recreational book surface is evidenced in the pack). Under MISSION.md, building a model with no taker or maker venue cannot produce a single dollar of bankroll profit or subscription value. Even though outcomes exist in NBA/player_boxscores_master.csv and NBA/hoopr/pbp/, building this model before proving liquid pricing exists wastes engineering time.

Unlock Gate — 7-Day Venue Availability Probe (registry ID not in pack): Monitor Novig, Kalshi, ProphetX, and recreational books (via BNK-11, BNK-12, VND-02, VND-03) for 7 NBA game days. Unlock Cluster (f) only if turnovers props are posted on ≥ 1 automated exchange or ≥ 3 recreational books on ≥ 5 nights/week with two-way vig ≤ 7% and playable limits.

Conditional Architecture (ONLY IF Venue Probe Passes):

Model class & distribution: Negative Binomial (or Hurdle-NegBin for low-usage wings) Distributional GBDT decomposing E[TOV_i] = Minutes_i × BallHandlingPossessions/Min_i × TurnoverRatePerTouch_i.

Hierarchy, game environment, injuries: Hierarchical EB player priors shrunk toward ball-handling archetype; opponent forced-turnover rate and pace set the game environment; pre-game injuries redistribute ball-handling possessions to remaining handlers.

Conditional Feature Set (traced to §4):

Banked NBA: NBA/player_boxscores_master.csv (rolling TOV/36, AST/TOV ratio, usage proxy, minutes, starter, fouls, rest); NBA/hoopr/pbp/ (individual bad-pass vs lost-ball vs offensive-foul turnovers, opponent forced turnover rate, pace); NBA/injuries/official/ and NBA/injuries/espn/; NBA/minutes_restriction/arm_s_index/; EVSweep/nba_games.

Named DATA BUILDs (registry IDs not in pack): (1) Turnovers Odds Ingestion Pipeline wired into EVSweep/nba_props and BNK-12 (mandatory prerequisite); (2) optional v2 NBA Touches / Time of Possession (NBA.com Stats — not in §4 banked inventory).

Conditional Training & Holdout Protocol: Train initially on historical box-score outcomes, then run mandatory shadow grading against captured live lines for ≥ 28 days AND n ≥ 500 all-rows before serving at c > 0 (same gate: slope [0.75, 1.33], ECE ≤ 0.035, beat market LL & Brier).

Expected Failure Modes & Measurements: (1) Prohibitive vig / low limits killing realizable EV (measured by realized vig and fill rates on probe nights); (2) Foul-driven turnovers (offensive fouls) behaving differently from ball-handling turnovers (measured by separate bad-pass vs lost-ball vs offensive-foul calibration in NBA/player_boxscores_master.csv); (3) Blowout benching of high-usage stars (measured by bias on |closing_spread| >= 10).

Conditional Compute Plan: Piggybacks on the NBA weekly retrain and daily score Cloud Run jobs (~3–5 min incremental). Cost estimate: ~$1–$2/month incremental GCP compute if unlocked (estimate basis: negligible incremental load inside OPS-15's $27.88/week fleet).

What would change my mind: Verified multi-night turnovers liquidity (vig ≤ 7%) on Novig, ProphetX, Kalshi, or ≥ 3 recreational books during a 7-day probe would immediately unlock Cluster (f) right after Cluster (a).

(g) Combos as a Joint-Model Cluster — NBA PR, PA, PRA, RA, plus Double-Double / Triple-Double

Verdict & Architecture: Confirm MOD-03's Joint-Model Direction — Implement a Shared-Latent-Minutes Mixture + 3D Gaussian Copula (Upgradable to Student-t Copula) Over the Calibrated Single-Stat Marginals.

Why our current combos fail and why this design solves coherence permanently: NBA combos are the worst-calibrated families in the audit (slopes −0.12 PR, −0.17 PA, −0.11 PRA, +0.04 RA; ECE 0.065–0.103) for two reasons: they inherit broken single-stat marginals (especially NBA points at slope −0.07), and they sum component distributions as if independent. In reality, points, rebounds, and assists move sharply together because they share playing time, game pace, and team scoring — and because a player who stays on the floor in a high-scoring game accumulates all three.

How the Shared-Latent-Minutes + Copula guarantees 100% marginal consistency (Sklar's Theorem):

Take the exact calibrated discrete marginal CDFs (F_P|M, F_R|M, F_A|M) from Clusters (b), (c), and (d) conditioned on the shared playing-time draw M from the NBA minutes backbone. Conditioning on shared M captures the bulk of cross-stat correlation (~60–75%, estimate based on standard playing-time variance decomposition).

Model the residual within-minute correlation between (P, R, A) via a 3D Gaussian Copula with correlation matrix Σ_role shrunk hierarchically by player archetype (primary guard, wing, stretch big, rim big — just 3 off-diagonal correlations per archetype, fit on historical joint residuals).

Draw S = 2,000 quasi-Monte-Carlo (Sobol) samples (M^(s), U_P^(s), U_R^(s), U_A^(s)) per player-game and invert through the exact conditional marginal CDFs to obtain integer triples (P^(s), R^(s), A^(s)).

From those exact same 2,000 simulated integer triples, compute full discrete PMFs for PR (P+R), PA (P+A), PRA (P+R+A), RA (R+A), plus Double-Double and Triple-Double probabilities (extend trivially to 5D with steals/blocks from Cluster (a) for rare defensive DDs/TDs).

Why not a standalone direct PRA model or a vine copula? A standalone PRA model contradicts the single-stat marginals the moment they are updated — the combo would price a different PRA distribution than P+R+A implied by the marginals. A vine copula adds 3 extra pair-copula parameters with no measurable gain on 3 variables; upgrade only to a Student-t copula (only 1 extra degrees-of-freedom parameter ν) if tail dependence demands it.

Smart fallback if NBA Points stays LEVEL-ONLY: Even if NBA points fails its proving gate and reverts to c = 0.00, the combo cluster still ships using market-anchored points marginals (the served blend distribution) so combos are not blocked by the points probation.

Feature Set (traced to §4 banked inventory):

Banked NBA: Calibrated marginal distributions from Clusters (b), (c), (d) + shared NBA minutes backbone (NBA/player_boxscores_master.csv, NBA/injuries/official/, NBA/injuries/espn/, NBA/minutes_restriction/arm_s_index/) + historical joint box-score residuals from NBA/player_boxscores_master.csv to fit archetype copula matrices Σ_role + pace/spread/OT proxy from EVSweep/nba_games.

Named DATA BUILDs & Gaps: None required for PR/PA/PRA/RA. Gap: exact priced-row counts for DD/TD in EVSweep/nba_props are not in pack — verify DD/TD panel coverage before pre-registering a DD/TD holdout gate.

Training & Walk-Forward Calibration Protocol:

Fit archetype copula matrices Σ_role (and ablate Student-t ν) weekly on strictly out-of-fold PIT residuals from prior-window games.

Keep combo serving weight at c = 0.00 (eliminating PRA's lingering c = 0.06 upon replacement) until passing MOD-03's standing holdout bar: ≥ 28 days untouched, n ≥ 500 all-rows per combo family, slope in [0.75, 1.33] AND ECE < 0.03, beating market-priced constructs on paired LL and Brier.

Expected Failure Modes & Measurements:

Garbage-in marginals — uncalibrated single-stat distributions corrupt every combo built from them. Measurement: combo holdout fails whenever any constituent marginal has ECE > 0.035 (or market-anchored marginals).

Underpriced joint tails (DD/TD) — Gaussian copula has zero asymptotic tail dependence during overtime / blowout games. Measurement: tail bias on ≥ 90th-percentile combo rungs; trigger Student-t copula upgrade if tail bias exceeds −3pp.

Understated minutes variance (σ^min) — produces overly narrow combo spreads. Measurement: predicted vs realized Var(P+R+A) and combo recalibration slope < 0.75.

Compute Plan:

Vectorized NumPy/SciPy Sobol sampling (2,000 draws × ~250 NBA players/night) runs in < 5 seconds inside the existing daily NBA scoring Cloud Run job; weekly copula MLE takes < 1 minute.

Cost estimate: ~$1/month incremental GCP compute (estimate basis: negligible CPU inside existing NBA scoring jobs in OPS-15's $27.88/week fleet).

What would change my mind: If a Student-t copula beats the Gaussian copula by ≥ +0.0020 log-loss on DD/TD and combo tails in walk-forward validation, adopt Student-t permanently; if a standalone direct PRA GBDT beats the coherent copula by ≥ +0.0050 log-loss on PRA main lines, audit the shared minutes backbone for missing blowout/pace interactions rather than shipping the incoherent model.

Cross-Cutting Rulings (h) – (k)

(h) One Backbone or Many Models?

Ruling: Modular Sport-Level Shared Exposure Backbone + Per-Cluster Distributional Heads.

Choice: Build one shared pre-game exposure backbone per sport (NBA: minutes distribution, pace, injury-redistributed usage; NHL: TOI, line/PP deployment, confirmed starter; NFL: team play volume and game script) feeding per-cluster distributional heads for clusters (a)–(g).

Why: Sharing the exposure backbone prevents contradictory predictions on the same player on the same night (e.g., a player projected for 34 minutes in points but 22 minutes in rebounds), reuses the hardest engineering (leak-free pre-game features, pre-lock rescore) once, and makes every cluster's failure diagnosable as exposure vs. rate.

Trade-off accepted: We give up end-to-end joint gradient sharing across weakly related skill rates (e.g., steals rate vs. points rate) — a small accuracy cost for large coherence and debuggability gains.

What would change my mind: If a multi-task neural/transformer model trained on NBA/training/full_dataset_clean.parquet + NBA/hoopr/pbp/ beats the modular backbone + per-cluster heads by ≥ +0.0050 pooled log-loss across at least 3 NBA families on untouched holdout rows while keeping every family's slope in [0.75, 1.33].

(i) The Market Blend — Architecture of the Served Number

Ruling: Strict Dual-Output Architecture — Market-Free Model Training (p_model) Paired with a Constrained Out-of-Sample Logit Blend (p_served), Earning Raw Serving Only Above an Independence Bar.

Prop market prices are strictly banned as model training features. Putting the prop line or prop odds into a model as a feature leaks the market's private information into the "independent" model and destroys the audit's ability to measure real edge. Game-environment inputs from EVSweep/*_games (spread, total, implied team total) are permitted only as explicit game-environment inputs, and must be ablated during validation so player-level edge is not confounded with game-total information.

Every board row logs two numbers truthfully: the independent raw model probability p_model (derived directly from the model's full count distribution) AND the served probability p_served, computed via the constrained logit blend logit(p_served) = a + b·logit(p_market) + c·(logit(p_model) − logit(p_market)), with c ∈ [0, 1] fit strictly on prior out-of-fold rows. To preserve full-distribution rung pricing, shift the model distribution's location parameter (μ or λ) by the exact scalar offset needed so P(Y > L_main) = p_served, keeping the model's dispersion shape intact across alternate rungs.

Path to raw serving: A family may graduate from blended serving to raw p_model serving (with level-only calibration if needed) only when untouched all-rows holdout evidence proves: (i) p_model strictly beats market consensus on paired log-loss (p < 0.05), (ii) raw slope lands inside [0.75, 1.33], and (iii) optimal out-of-sample blend weight c ≥ 0.70. Until then, blending protects Luc's bankroll against private late-breaking market information while keeping p_model completely transparent for grading.

What would change my mind: If live taker or maker (MAK-01) P&L on thin fringe markets proves that blending toward noisy, wide-vig fringe consensus degrades holdout-earned edge, raise the raw-serving bar to p_model (optimal holdout c > 0.85 with t ≥ 2.5).

(j) Sequencing Inside Fringe-First ((a) + (f) + (e))

Ruling: Build Cluster (a) (NBA Steals & Blocks) First as the Proof-of-Concept Gatekeeper; Gate Cluster (e) Behind MOD-03; Freeze Cluster (f) Behind a 7-Day Venue Probe.

Step 1 — Proof-of-Concept Gatekeeper: Cluster (a) (NBA Steals & NBA Blocks, followed immediately by NHL Blocked Shots).

Why this gates MOD-04: NBA steals (n = 996, ~43.3 rows/day) and blocks (n = 544, ~23.7 rows/day) already have live market panels, verified banked data (boxscores, hoopR PBP, shots, injuries), clear the n = 500 holdout inside 28 days, and the clearest existing proof of life (steals already beats market ECE at 0.038 vs 0.048). Building the NBA shared minutes/injury backbone here immediately pays forward into Clusters (b), (c), (d), and (g). NHL blocked shots follows immediately once the NBA PoC pipeline stabilizes (accepting its slower ~48-day path to n = 500).

Step 2 — Cluster (e) (NFL Fringe — Receptions, Receiving Yards, Rush Attempts, Rush Yards, Anytime TD only) AFTER MOD-03 Outcome Matching Ships.

Why second and gated: Do not start NFL model builds until MOD-03 resolves the active-zero vs inactive matching gap (≥ 98% match rate) and BNK-11's historical NFL prop odds coverage is verified.

Step 3 — Frozen / Conditional: Cluster (f) (NBA Turnovers).

Why frozen: Run the 1-week Venue Availability Probe in parallel with Step 1. Only if liquid venues are proven does Cluster (f) enter the queue directly behind Cluster (a).

Post-Fringe Program Order (once Cluster (a) PoC clears holdout): Cluster (b) (NHL SOG + NBA Rebounds + post-Dec-21 NHL Saves upgrade — highest immediate bankroll impact across 5,000+ rows), then Cluster (d) (NHL Goals/Points + NBA Threes + NBA Points one-shot probation), Cluster (c) (NBA/NHL Assists), and Cluster (g) (NBA Combos + DD/TD riding on the validated marginals).

What would change my mind: If MOD-03's NFL outcome-matching fix ships this week AND BNK-11 already holds 3+ seasons of clean NFL prop odds, NFL receptions/anytime TD could run in parallel with Cluster (a) — though Cluster (a) still remains the faster forward-holdout gatekeeper.

(k) Program-Wide Kill Criteria (MOD-04)

Ruling: Hard Program Stop After the First Two Gated Clusters Clear Their Forward Windows if Neither Earns Independent Weight.

Evaluated clusters: The first two clusters shipped through untouched forward holdout windows — Cluster (a) (NBA Steals & Blocks) and the second gated cluster (Cluster (b) [NHL SOG & NBA Rebounds], or Cluster (e) [NFL Receptions & Anytime TD] if Luc prioritizes NFL directly after MOD-03's matching fix).

Window: Minimum 28 calendar days of strictly untouched forward games AND minimum n = 500 graded all-rows per family (whichever is longer; n = 200 floor if an NFL family is the second cluster).

Exact Kill Bar (Stop Trigger): STOP MOD-04 expansion (keep only validated winners running, stop building new clusters, and redirect engineering capacity to MAK-01, NOV-03, and BNK-12) if NEITHER of the first two shipped clusters produces at least one family meeting ALL THREE conditions:

Log-Loss Gain: Beats the MOD-02 serving blend by ΔLL ≤ −0.0020 (gain ≥ +0.0020, matching the standing Dec 21 NHL saves promotion bar) with paired one-sided z ≥ 1.65 (p < 0.05);

Calibration Integrity: Raw p_model recalibration slope lands cleanly inside [0.75, 1.33] with ECE ≤ 0.030 (or strictly lower than market ECE on identical rows);

Earned Independent Weight: Out-of-sample logit blend weight c_oos ≥ 0.20 with t ≥ 2.0 against market consensus.

Plain reasoning: If two full SOTA builds incorporating PBP, shot-level data, injuries, and confirmed lineups cannot beat the market by +0.0020 log-loss or earn c ≥ 0.20, then publicly banked pre-game data is insufficient to beat prop market consensus, and continuing MOD-04 fails MISSION.md's work test.

Program Summary Matrix (MOD-04)

Cluster | Families | Recommended Architecture & Distribution | Primary Pre-Build Blocker / DATA BUILD | Holdout Gate (All-Rows, Untouched) | Est. Monthly Compute
(a) Defensive Fringe (PoC Gatekeeper) | NBA Steals, NBA Blocks, NHL Blocked Shots | Shared exposure backbone + Distributional Hurdle-NB GBDT (NBA) / NB GBDT (NHL) | Fringe-verification audit (not in pack); check NHL PK TOI split (registry ID not in pack) | ≥ 28 d & n ≥ 500 (NHL blk: interim n ≥ 250, full n ≥ 500); slope [0.75, 1.33]; beat MOD-02 LL & Brier | ~$3–$6
(b) Volume Counting | NHL SOG, NHL Saves, NBA Rebounds | Opportunity × Rate Two-Param NB GBDT + damped weekly regime-intercept monitor (Saves shadow until post-Dec-21) | Check NHL/lineups/rotowire/ depth; optional v2 NBA Rebound Chances DATA BUILD (IDs not in pack) | ≥ 28 d & n ≥ 500 (Saves post-Dec-21 n ≥ 400); slope [0.75, 1.33]; ECE ≤ 0.030; beat MOD-02 | ~$5–$10
(c) Playmaking | NBA Assists, NHL Assists | Creation × Conversion NB GBDT; PBP pass network + teammate shooting; NHL primary/secondary split | Keep PRD-04 ≤ 60 m Q/D guardrails; v2 NBA Potential Assists & NHL assist-split DATA BUILDs (IDs not in pack) | ≥ 28 d & n ≥ 500; slope [0.75, 1.33]; ECE ≤ 0.030; beat MOD-02 | ~$4–$8
(d) Scoring | NBA Points (probation), NBA Threes, NHL Goals, NHL Points | Minutes × Usage × Shot-Quality NB/Discretized GBDT; NHL xG NB GBDT | Audit unserved nba/props/train.py under MOD-03 first | ≥ 28 d & n ≥ 500; slope [0.75, 1.33]; NBA Points demoted permanently to c = 0.00 if slope < 0.50 or no LL beat | ~$6–$12
(e) NFL Fringe | Pass/Rush/Rec Volume & Yards, Anytime TD | Multi-season Hierarchical Game-Script Opportunity Model (NB / Hurdle-Gamma / RZ-TD Poisson) | HARD GATE: MOD-03 outcome-matching fix (≥ 98%); verify BNK-11 odds span; 90m inactive & weather DATA BUILDs (IDs not in pack) | Multi-season walk-forward LL win + live n ≥ 200 cleanly matched; slope [0.75, 1.33]; keep c = 0.00 until passed | ~$3–$5
(f) Turnovers | NBA Turnovers | FROZEN (fails mission test today); conditional Usage × Ball-Security NB GBDT | HARD GATE: 7-day Venue Availability Probe + Turnovers Odds Ingestion (IDs not in pack) | Shadow ≥ 28 d & n ≥ 500 vs captured live lines; slope [0.75, 1.33]; beat market LL | ~$1–$2 (if unlocked)
(g) Combos | NBA PR, PA, PRA, RA, DD/TD | Shared-Latent-Minutes + 3D Gaussian (or Student-t) Copula over calibrated (b)–(d) marginals | Standalone marginal ECE ≤ 0.035 (or market-anchored marginals); verify DD/TD panel count (not in pack) | MOD-03 bar: ≥ 28 d & n ≥ 500; slope [0.75, 1.33] & ECE < 0.03; beat market LL | ~$1

Total estimated incremental GCP compute if all seven clusters are built and running in parallel is $23–$44/month — well inside MISSION.md's spend test relative to OPS-13 (Oct actual $62.07; Nov 1–16 actual $66.09) and OPS-15 ($27.88/week fleet cost). No build is authorized by this ruling; the next action is for Luc to ratify MOD-04 and authorize the agy build plan starting strictly with Cluster (a) (NBA steals and blocks) plus the 7-day Cluster (f) venue probe in parallel.

[End of Gemini response. Note on fidelity: the response above is transcribed from the rendered chat page; inline code, math symbols and citation markers in the page are rendered as plain text here, and a few words in the page's fragmented DOM rendering (e.g. "agy" in the final sentence, and the self-funding-rule sentence ending "within 90 days before.") are reproduced exactly as displayed.]
