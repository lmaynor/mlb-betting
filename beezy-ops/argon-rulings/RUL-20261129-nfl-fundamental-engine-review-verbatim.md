# RUL-20261129 NFL fundamental engine review (Neon, Gemini chat 29809721cb33534e, Nov 29, 2026 ~10:13-10:19 CT)

Overall Ruling: The old log-loss result does not convict props_features.py under the ratified doctrine, so the engine earns one time-boxed retest under a corrected two-stage open-to-close grade. Do not restore it to live serving until it passes Stage 1 and Stage 2 on clean 2022-2024 data, and do not expand to QB-driven game lines until WR Receptions/Receiving Yards passes first.

Q1. Design Audit and Ranked Improvements

Plain language: The switched-off engine is a strong usage-and-efficiency skeleton, but it was shipped with three blind spots that alone explain most of the -0.0066 to -0.0447 log-loss gap: it never saw true role (snap share), it never saw who was throwing the ball, and it never saw who was actually available to play. Fix those three, in that order, before judging the model's core.

Core Weaknesses Across the Four Audit Axes

Features (Biggest Immediate Deficit): Reducing snap counts to binary played/DNP flags hides role ramps, pitch counts, and red-zone/third-down personnel splits. Ignoring starting QB names blinds the model to the single largest driver of passing-game volume and efficiency — a backup QB routinely cuts team pass attempts, EPA per dropback, and deep-target rate by double digits. Ignoring schedules-file roof, temperature, and wind fields removes the only free passing-game environment signal you already own. FTN charting (2022-2026) is unused, so there is no separation or coverage matchup signal — no cornerback/safety assignment, no press/man-vs-zone split, no route-type efficiency. Most critically, 0% as-of injury coverage in 2025-2026 means the engine cannot redistribute target or rush share when a teammate is ruled out, nor discount a player who is playing through injury.

Target Design (High Risk if Binary or Mean-Only): Player stats are discrete, zero-inflated, and right-skewed (receptions, pass TDs, rushing yards). If the old engine trained a binary over/under classifier directly at the posted market line, it violated the new doctrine by baking the market line into the target and throwing away distribution tails. If it predicted a single point mean with Gaussian variance, it systematically mispriced alt lines and skewed props. Modeling opportunity (snaps, routes, touches, attempts) separately from efficiency (yards per target, TD rate) stabilizes projections far faster than predicting raw box-score totals directly.

Calibration (Hidden Log-Loss Killer): Log-loss punishes overconfidence exponentially. Bottom-up player models routinely underestimate total outcome variance because they ignore game-script blowouts, in-game injury exits (roughly 4% to 6% of starts end early), and correlated team-pace shocks. Even an unbiased mean with tight variance loses badly to a well-calibrated market on log-loss.

Era and Sample Handling (Regime Mismatch): Banked nflverse data spans 2018-2026, which crosses major structural shifts (the 2021-2022 two-high safety shell takeover that crushed deep passing, evolving passing rates, and 2024+ dynamic kickoff rules). Equal-weighting 2018-2020 alongside 2024-2026, or carrying stale player rolling averages across offseason team, OC, or QB changes without exponential recency decay, drags down current-era calibration. In addition, FTN charting begins in 2022 and nflverse injury timestamps end after 2024, creating a clean historical overlap window (2022-2024) that must not be mixed blindly with un-timestamped 2025-2026 injury data.

Ranked Improvement Order

Priority 1 — Wire banked on-disk fields: continuous snap share (3-game and season rolling + delta), starting QB identity (with QB-level EPA/dropback and depth-of-target), and venue/weather (roof, temp, wind). — Cheap (1-2 days) — Zero new data acquisition; closes the three loudest blind spots immediately using files already on disk.

Priority 2 — Build free forward timestamped injury capture + teammate-absence redistribution (and restrict historical backtests to clean as-of injury eras, 2018-2024, until forward tape builds). — Structural (2-4 days + ongoing capture) — Eliminates the 2025-2026 blind spot without introducing lookahead bias. Start logging official NFL Wed/Thu/Fri injury reports and 90-min pregame inactives with immutable UTC timestamps (freeze at T-13 to T-18 hours, or T-90 minutes pre-kickoff, depending on family). Model teammate absence explicitly as target/rush-share redistribution, not as a binary player flag.

Priority 3 — Enforce pure distributional bottom-up target + variance calibration (hierarchical opportunity times efficiency, with per-family temperature scaling and a blowout/bench floor on variance). — Structural (3-5 days) — Fixes doctrine compliance (zero market line in training), unlocks alt-line pricing, and directly repairs the log-loss killer (miscalibrated tails, not a biased mean). Use a hurdle/zero-inflated distribution for low-volume players.

Priority 4 — Wire banked FTN charting (2022-2026) and era-aware recency weighting (exponential decay within season and across seasons; hard reset on team/OC/QB change). — Cheap-to-Moderate (2-3 days) — Aligns the feature set cleanly with the modern two-high NFL era (2022+) without overfitting pre-2021 passing rates. FTN separation and coverage matchup features are the highest-value second-order signal for WR props specifically.

Priority 5 — Bottom-up game-environment sub-model (fundamental team pace, pass rate over expected, and implied score differential from team strength, not market spread). — Moderate / Structural (3-4 days) — Captures game-script volume cleanly without violating the doctrine by importing market odds as features. Required before any spread/total expansion, but not a blocker for the WR prop retest.

Q2. The Grading Question and Two-Stage Framework

Plain language: The old benchmark was the wrong test for an early-market strategy, even though it exposed real calibration problems. A model that loses to the closing line can still beat the opening line to the close — and that open-to-close move is the only edge this operation can actually trade.

Doctrine Alignment Rule (Do Not Train on Close)

To honor both the new doctrine ("market odds are never the model's main input or target") and the owner's distinction (profitability against close is not the same as predicting close), split the pipeline cleanly:

Inside the model: Train exclusively on realized on-field stat outcomes using only fundamental data as-of T0 (e.g., opening-line post or Friday post-injury report). Output a standalone fundamental probability P_fund. Market odds never enter training or feature engineering.

Outside the model (Grading and Execution Layer): Treat the devigged opening price P_open as the baseline witness and test whether P_fund anticipates the subsequent move to the devigged closing price P_close.

Stage 1: Does P_fund Predict the Closing Line Better Than P_open?

Evaluate strictly walk-forward out-of-sample across at least 400 markets per family spanning at least 12 game-weeks. Score the model only on markets where the closing line is sharp and liquid (exclude stale or low-limit closes).

Competing Forecasts (All scored against devigged sharp P_close):

Baseline (Market Martingale): P^0 = P_open (assumes open already embeds all public fundamental information).

Standalone Fundamental: P^1 = P_fund (raw bottom-up probability, zero market input).

Out-of-Sample Information Blend (Witness Test): P^2 = logit^-1((1-w) logit(P_open) + w logit(P_fund)), where the single scalar weight w ∈ [0, 1] is fit strictly on prior training weeks and frozen for the test week.

Primary Metrics:

Relative Cross-Entropy (KL) Skill Score vs P_open: SS_KL = 1 − D_KL(P_close ∥ P^2) / D_KL(P_close ∥ P_open) paired with Brier Skill Score (BSS = 1 − MSE(P^2, P_close) / MSE(P_open, P_close), which equals out-of-sample R^2 on the open-to-close move). Using relative skill scores instead of raw nats keeps the bar valid whether the family is a spread, a total, or a prop.

Directional Move Slope and Hit Rate: Regression slope β of (P_close − P_open) on (P_fund − P_open), plus directional accuracy on non-zero closing moves where |P_fund − P_open| ≥ 3.0c.

Stage 1 Pass Bar (Acquittal, Advance to Stage 2):

Bar 1A (Information Gain): P^2 achieves SS_KL ≥ +3.0% and BSS ≥ +3.0% against P_open, with a 95% game-clustered lower confidence bound strictly above 0%, and an out-of-sample fundamental weight w ≥ 0.10.

Bar 1B (Directional Lead): Slope β > 0 (p < 0.05, game-clustered) AND directional hit rate ≥ 54.0% on markets where |P_fund − P_open| ≥ 3.0c.

(Diagnostic note: If standalone P^1 beats P_open outright, that is an elite pass; if P^1 trails P_open by worse than −0.0200 log-loss even when P^2 passes, fix variance calibration before Stage 2.)

Explicit Stage 1 Verdict Line:

Convicts the engine (KILL the family): Once Priority #1 to #3 fixes are in place on clean as-of data, SS_KL ≤ 0% (or 95% CI includes 0%), OR w < 0.05, OR β ≤ 0. That proves the fundamental features contain no usable lead over opening lines, and the family is dead under the doctrine — no further retest on that family.

Acquits the engine (ADVANCE to Stage 2): Both Bar 1A and Bar 1B clear out-of-sample across at least 12 game-weeks.

Stage 2: Does Trading the Predicted-Close Gap Make Money After Fees?

Run Stage 2 only for families that pass Stage 1. Generate live-equivalent trade triggers whenever P^2 − P_avail_net ≥ τ (where P_avail_net is the actual executable ask at T0 including venue fees: 0c pregame on Novig, full vig/fee on sportsbooks or Kalshi; test τ ∈ [1.5c, 3.0c]).

Hard Stage 2 Pass Bars (All 3 Required for Paper Shadow / Live Promotion):

Realized Net CLV: Mean (devigged_P_close − P_avail_net) ≥ +1.5c across at least 150 triggered bets spanning at least 10 game-weeks, with a 95% game-clustered lower confidence bound > 0.0c.

Monotonicity and Concentration: Top quartile of predicted gap (P^2 − P_avail_net) beats the second quartile in realized CLV, CLV-implied net ROI is ≥ +2.5%, and no single game-week accounts for more than 25% of total positive CLV.

Execution Survival: Realized outcome ROI does not contradict CLV beyond sampling noise (and on forward paper, at least one full week of live-equivalent trading), plus fee-adjusted win rate and drawdown sanity vs. a no-trade baseline. The hard bar is CLV, not realized outcome ROI, because realized outcomes on 150 bets are too noisy to gate on alone.

Q3. Restart Sequence and First Milestone

Plain language: Rebuild player props first, not QB-driven spreads and totals. Use the schedules file's starting QB and weather fields inside the prop engine (where they change individual opportunity), not as a standalone game-line model (where they face the sharpest market in the sport).

Why Player Props Beat Game Lines Right Now

Market efficiency and free-data edge: NFL spreads and totals are the sharpest, highest-limit betting markets in the world. Fundamental data freely available in nflverse (and basic weather/QB) is already priced into those lines within minutes of open — your banked nflverse data plus basic schedule weather and QB names will not outrun global syndicates from open to close on spreads/totals. Player props, by contrast, are lower-limit, slower-moving, and far more sensitive to the exact blind spots you already own on disk (snap share, QB identity, injury-driven redistribution, FTN matchup). That is where a fundamental model can still lead the close.

Sample velocity: Week 12 kicks off in two hours, leaving only six regular-season NFL slates (Weeks 13-18) to prove the retest before the season ends. Props give you roughly 10x the market count per slate versus spreads/totals, so you can clear the 400-market Stage 1 bar in a single clean historical season (2022-2024) instead of needing multiple seasons of game lines.

Existing asset reuse: props_features.py (914 lines), banked snap counts, and FTN charting already point directly at player props. Rebuilding game lines first would mean building a new team-strength, pace, and scoring model from scratch while leaving a working prop skeleton switched off.

Concrete Restart Sequence (Protected Against Mission-Hurdle Drift)

Step 1 (Immediate, Today/Monday, under 2 hours): Start the free timestamped injury archiver. Before Week 13 kicks off, set up a simple UTC-timestamped logger for official NFL injury reports (Wed/Thu/Fri) and 90-minute pregame inactives. This is a one-time setup cost with zero marginal cost per week, and without it every 2025-2026 forward test is contaminated by lookahead. Do not wait for a perfect feed — log raw reports with timestamps first, structure later.

Step 2 (Days 1-3): Wire cheap banked fields into ONE flagship prop family: WR Receptions and Receiving Yards. Add continuous snap share (3-game and season rolling + delta), starting QB identity and QB-level EPA/dropback, and roof/temp/wind into props_features.py. Do not touch all nine prop families at once. WR receiving props sit right on top of your strongest existing features (target share, air-yards share, WOPR, red-zone targets, defense-vs-position) and benefit most from QB and weather.

Step 3 (Days 4-6): Run the clean walk-forward Stage 1 and Stage 2 audit on 2022-2024. Use 2022-2024 banked nflverse + FTN data with as-of nflverse injury timestamps (avoiding the 2025-2026 un-timestamped injury hole). Require zero lookahead and exact as-of feature freezes (no post-kickoff data, no closing-line leakage into training). Score WR Receptions/Receiving Yards against the Stage 1 bars above.

Step 4 (Conditional Expansion, Week 14+): Only if WR Receptions/Receiving Yards clears Stage 1 and Stage 2, expand in this order: (a) QB Passing Yards/Attempts (uses the same QB and weather fields), (b) RB Rushing/Receiving (uses snap share + FTN), (c) TE Receptions. Only after at least two prop families pass both stages should you even scope a QB-driven spread/total model — and only as a separate, explicitly time-boxed experiment with its own Stage 1 bar.

First Milestone That Proves the Restart Is Real

Target Date: Sunday, December 6, 2026 (7 days from today, strictly time-boxed so Kalshi singles and NBA Reboot are not starved).

Deliverable: A completed, leak-free walk-forward Stage 1 + Stage 2 report on WR Receptions and Receiving Yards (2022-2024, ≥400 markets, ≥12 game-weeks) showing a clear pass or a clear kill — Bar 1A (SS_KL ≥ +3.0%, BSS ≥ +3.0%, w ≥ 0.10, 95% CI above 0%), Bar 1B (β > 0, ≥54% directional hit rate on ≥3c gaps), and Stage 2 (≥ +1.5c realized net CLV across ≥150 triggered bets), alongside a verified Week 13 UTC-timestamped injury capture log.

Binary Fork on December 6: Pass launches Week 14 paper shadow against live opens and unlocks QB Passing Yards as the next family. Fail kills WR Receptions/Receiving Yards under the doctrine (no second retest on that family) and forces a hard choice: either pivot the same fundamental stack to the next-best prop family (RB or TE) with a fresh 7-day box, or accept that the fundamental NFL engine has no open-to-close lead and redeploy the engineering time to Kalshi singles and NBA.

Q4. Doctrine Verdict on the Old Log-Loss Result

Plain language: No, the old log-loss result does not convict this engine. Under the ratified doctrine, a family is killed only by evidence against a fundamentally built model or a directly measured fee/capacity wall — and the old run was neither.

Three concrete reasons the old verdict does not meet the doctrine's kill standard:

Unfinished fundamental build (data gap treated as verdict): The earlier run stripped snap counts down to played/DNP flags, ignored starting QB names entirely, read only dates and teams from a schedules file that already carried roof, temperature, wind, lines, and QB names, and ran with 0% as-of injury coverage in 2025-2026. Under the doctrine, a data gap is a task, not a verdict. You cannot kill a family for failing to predict what it was never given the inputs to predict. The -0.0066 to -0.0447 log-loss gap is exactly the size of error you would expect from those three missing inputs alone.

Wrong benchmark for the strategy: Scoring raw standalone probabilities against the closing line measures whether the model beats the sharpest price in the market at the hardest moment. That is the wrong test for an early-market strategy whose only tradeable edge is open-to-close movement. A model can trail P_close by -0.0066 (your best prior family) and still carry substantial orthogonal CLV against opening lines once properly blended (P^2) — and a model can beat P_close in-sample while being untradeable at T0 because the edge only appears after the line has already moved. The old benchmark never tested the actual strategy.

Diagnostic realism (why the retest is strictly bounded): Earning a retest is not an endorsement of the engine. The -0.0066 log-loss behind close is squarely within range of what missing snap share, QB/weather, injuries, and variance calibration can explain — a plausible fix. The -0.0447 on the worst prior family is a massive gap that almost certainly reflects broken target modeling or a family with no fundamental signal at all, and that family should be deprioritized (not retested first). If the rebuilt WR family still fails to beat P_open in predicting P_close on clean 2022-2024 data, the doctrine's kill standard is satisfied and the family stays dead.

---

Note on transcription (from the browser task): formulas in the reply were rendered on the page as mathematical notation; they are reproduced in plain notation (e.g. P^2, SS_KL, D_KL, logit^-1, β, τ) preserving the same values and bars.

---

# FOLLOW-UP (same chat, Nov 29, 2026 ~10:26-10:28 CT): revised priorities + doctrine ruling on closing-line context

Overall Ruling: Throw out the -0.0066 to -0.0447 log-loss range as non-evidence and re-anchor the retest on the two real stacks on disk (hierarchical_props.py and props_features.py). Closing spread/total and implied team totals must be stripped 100% before Stage 1 runs: they are both a hard doctrine violation and fatal temporal lookahead that would produce a fake Stage 1 pass. Priority 1 becomes a leak purge plus a clean head-to-head Stage 1 baseline across both existing stacks using your banked open/close prop file. FTN charting moves up from #4 to #3, behind replacing the stripped game-script context with a fundamental game-environment block.

Q1. Revised Priority Order for the Retest Build

Plain language: Because snap share, starting QB identity/efficiency, and venue features are already wired, do not build new features first. Your highest-leverage move is purging the two active lookahead leaks in props_features.py, turning on the opt-in pace block, and running the first-ever Stage 1 predict-the-close benchmark on both existing stacks. FTN charting moves up one slot to Priority 3, strictly after you replace the stripped closing-line game-script features with fundamental team context.

Revised Priority Sequence (Inside the December 6 Time-Box)

Priority 1 (Replaces old #1) | Leak purge + clean Stage 1 baseline on BOTH stacks (hierarchical_props.py vs leak-purged props_features.py) across the 3-stat allowlist (receiving yards, rushing yards, pass TDs). | Cheap (1 day) | Strip closing spread/total, closing implied team totals, and realized outdoor temp/wind from props_features.py; enable the opt-in pace block. Run the walk-forward Stage 1 grade (SS_KL, BSS, out-of-sample w, slope β) directly against your banked open/close prop file. This establishes an uncontaminated floor and reveals immediately whether hierarchical_props.py or XGBoost is the real carrier.
Priority 2 | Fundamental game-environment / game-script module + free UTC-timestamped injury archiver. | Structural (2-3 days; <2 hrs for archiver) | Stripping closing spread/total leaves a real game-script vacuum (expected plays, pass/run tilt, expected team scoring). Replace it bottom-up using only as-of fundamental team inputs: rolling offensive/defensive EPA per play, pace (from the opt-in block), neutral-script pass rate over expected (PROE), and red-zone conversion efficiency to project fundamental team plays, score margin, and scoring environment. In parallel, start snapshotting official Week 13+ injury reports and 90-minute inactives with immutable UTC timestamps before Wednesday practice reports drop.
Priority 3 (Moved up from #4) | Wire banked FTN charting (2022-2026) and measure exact incremental Stage 1 lift. | Cheap-to-Moderate (1-2 days) | Wire high-signal play-level context that separates skill/role from noisy box scores: n_defense_box (rushing yards), is_catchable_ball, is_contested_ball, and is_drop (receiving yards), plus is_play_action, pre-snap motion, and qb_location (pass TDs and passing efficiency). Note two schema rules from nflverse FTN charting: games are charted within ~48 hours of completion (clean for midweek modeling), and primary-read 0 coding in read_thrown starts in 2023 (it is NA in 2022), so guard 2022 rows explicitly. Keep only features that deliver positive out-of-sample ΔSS_KL and ΔBSS on top of Priority 2.
Priority 4 | Consolidate to one winning stack + fix tail calibration and injury redistribution. | Structural (2-3 days, only if Priorities 1-3 show signal) | Retire the losing stack from this lane (strong prior toward hierarchical_props.py because it is generative, distributional, and already leak-clean on weather, unless XGBoost decisively beats it in Stage 1). Audit whether the rushing-yards blend finding ("calibration, not edge") holds across open-to-close moves once variance tails and teammate-absence share redistribution are properly modeled.
Priority 5 (Deferred) | As-of historical pregame weather forecast feed. | Moderate (Defer post-Dec 6) | Do not spend pre-December 6 time hunting historical weather forecast archives. Static roof / venue metadata already captures the indoor-vs-outdoor split; add timestamped forecast wind/temp only if a family passes Stage 1 and justifies the engineering.

Why FTN charting is #3 and not #1 or #2: Testing FTN charting on top of closing-line leakage gives fake lift, and testing it before replacing stripped game-script features tests it inside a crippled model missing team play volume. Running Clean Baseline (#1) -> Fundamental Game-Script (#2) -> FTN Charting (#3) gives you clean ablation numbers at every step by December 6.

Q2. Doctrine Ruling on Closing-Line Context and Realized-Weather Lookahead

Plain language: Closing spread/total and closing implied team totals are strictly inadmissible and must be stripped before Stage 1 runs. They fail both the ratified doctrine and basic causal validity. Realized game-day weather must also be stripped from props_features.py immediately so both stacks operate on strictly known-at-T0 static venue features.

1. Closing Spread/Total and Implied Team Totals: Hard Strip (Two Independent Reasons)

Reason A: Fatal Temporal Lookahead (Invalidates Stage 1 Mechanically). Stage 1 tests whether fundamental information available at prediction time T0 (opening / midweek) predicts where the prop market will close better than P_open does. Closing spread, closing total, and closing implied team totals are T_close market prices that already embed late-week injury news, sharp syndicate steam, and kickoff weather. Feeding T_close game lines into a model graded on predicting T_close prop lines leaks the answer into the features. Any resulting Stage 1 pass would be fraudulent and impossible to reproduce live at T0.

Reason B: Doctrine Violation Even if Swapped to Opening Game Lines. Under the ratified doctrine ("market odds are the benchmark to beat and a witness, never the model's main input or target"), opening spread/total and opening implied team totals are also not admissible inside P_fund. Game-line implied team total is typically the single dominant driver of volume in a prop tree; making it an input means market odds are driving your model's core probability rather than acting as an external benchmark.

The One Permitted Use of Opening Game Lines (Separate Comparator Only): If you want to check whether opening game lines disagree with opening prop lines (cross-market misalignment), build that as a separate market-only benchmark (P̂_game_open) outside the fundamental stack. Keep P_fund 100% market-free so Stage 1 measures genuine fundamental edge rather than cross-market plumbing.

2. Realized Game-Day Weather Lookahead: Match hierarchical_props.py Immediately

Realized kickoff temperature and wind in props_features.py training rows create two simultaneous errors: In-sample lookahead (training rows see actual kickoff gusts and temperatures that do not exist when opening lines post) and train/serve skew (the model learns sharp tree splits on exact realized kickoff weather, then degrades in live pregame serving).

Exact Retest Rule for Weather: Strip realized outdoor temp and wind from props_features.py immediately before running Priority 1, matching the clean behavior hierarchical_props.py already enforces. Retain only static, zero-lookahead venue fields: roof (dome, closed, outdoors, retractable coded strictly as venue type, not post-hoc roof-open outcome), surface, and stadium/elevation metadata. Re-entry bar for dynamic weather: temperature, wind, and precipitation may re-enter either stack only when backed by an immutable, as-of timestamped pregame forecast archive (matched identically at T0 in both training and live inference).

3. Locked Stage 1 Verification Check Before You Trust Any Output

Before reporting Priority 1 results on December 6, enforce a two-line automated schema assertion on the feature matrix for both stacks: Zero market columns present (spread, total, implied_total, moneyline, prop_line, open_prob, close_prob must all assert absent from X_train and X_test). Zero post-kickoff columns present (realized temp, realized wind, actual roof_state_at_kickoff, and un-timestamped 2025-2026 injury flags must all assert absent from X_train and X_test).

If either stack clears the Stage 1 bars (SS_KL ≥ +3.0%, BSS ≥ +3.0%, w ≥ 0.10 with 95% game-clustered CI above 0%, β > 0, and ≥ 54.0% directional hit rate on ≥ 3.0c gaps) cleanly past those two assertions, you have a verified fundamental signal worthy of Stage 2 CLV grading.
