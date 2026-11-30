# RUL-20261129-nba-live-port-design (Neon, Gemini web app, Nov 29, 2026, 3:43-3:48 PM CT)
Chat: https://gemini.google.com/app/78d55e6e4be3451d ("NFL In-Play Trading Desk Rules")
Part 1 is the port design ruling as first delivered; Part 2 is the addendum ruling under the owner's two binding constraints (bottom-up only; one engine, three markets). Part 2 explicitly withdraws Part 1's market-implied-drift model core. Part 1's Stage 0 gate, timing rewrites, venue decision, and shadow bars stand.

=== PART 1 — NBA PORT DESIGN RULING (VERBATIM) ===

(a) Fair Model and Backtest Pass Bar
Verdict: Build a market-anchored Brownian-motion win-probability model (Stern framework with explicit possession state and market-implied drift), strictly Moneyline-only. Do NOT use an uncalibrated pregame prior and do NOT build a heavy ML stack before proving stale books exist.

Because your edge is an anchored EVENT delta (fair_post = mid_pre + delta_WP), pregame team-strength errors vanish if you invert the live pre-event market mid into an implied drift parameter.

Minimum viable state variables (5 total):

Score differential (D): Home score minus away score.

Seconds remaining (t): Regulation clock t ∈ [0, 2880].

Possession state (p ∈ {+1, -1, 0}): Mandatory in v1. League-average efficiency is ≈1.14 points per possession, so holding the ball is worth +0.57 pts relative to neutral. A made 2-pointer adds +2.0 points and flips possession (-1.14 pts), yielding a net expected margin innovation of only +0.86 pts (a made 3-pointer yields +1.86 pts; a live-ball turnover yields ±1.14 pts). A possession-blind model overstates every made 2-pointer by 2.3x and will spam false entries all night.

Closing game total (T_close): Pace/volatility scalar. Full-game margin standard deviation is σ48 = 13.5 × T_close / 225, scaling to remaining time as σ(t) = σ48 × sqrt(t / 2880).

Market-implied drift (μ_imp): Immediately before each play, invert the Normal CDF at the pre-event Kalshi mid: μ_imp × (t_pre / 2880) = Φ^-1(mid_pre) × σ(t_pre) - (D_pre + 0.57 × p_pre). Evaluate WP_post at (D_post, t_post, p_post) holding μ_imp fixed. By construction, WP_pre ≡ mid_pre with zero prior bias. (Add a free-throw/bonus state only in v1.1 if you later extend inside Q4 1:00.)

Backtest accuracy bars (must clear both before paper shadow):

Play-by-play OOS calibration (≥1 full prior NBA season, ~1,200 games): Overall Brier score ≤0.145, beating a possession-blind baseline by at least 0.004 Brier, with decile Expected Calibration Error (ECE) ≤1.5c.

Kalshi delta-alignment check (using your existing captured NBA books, ≥200 Q3/Q4 scoring/turnover plays): Regress realized 30-second post-event Kalshi mid changes on predicted ΔWP. Require slope β ∈ [0.80, 1.15], intercept within ±0.5c, and R^2 ≥0.65.

(b) Structural Differences from NFL: What Transfers vs. What Breaks
Verdict: NBA delivers 15x more scoring events with 3x to 5x smaller per-play WP jumps, continuous 24-second shot clocks, and far sharper in-play market makers. Keep the anchored EVENT spine and risk rails, but rewrite timing, Q4 cutoffs, and entry filters.

Scoring frequency vs. fee clearance: At P = 50c, Kalshi round-trip taker friction is 3.5c plus ~1.0c spread (4.5c hurdle).

Q1 (t = 2880s, 3.0c/pt): A made 2-pointer (+0.86 pts) moves WP +2.5c (strictly negative EV). A made 3-pointer (+1.86 pts) moves WP +5.5c (barely clears fees + spread).

Q3 8:00 (t = 1200s, 4.6c/pt): 2-pointer = +3.9c, live-ball turnover = +5.2c, 3-pointer = +8.5c.

Q4 6:00 (t = 360s, 8.4c/pt): 2-pointer = +7.2c, live-ball turnover = +9.5c, 3-pointer = +15.5c.

Takeaway: Q1 and most of Q2 single-play events are structurally dead on Kalshi taker fees. Expect 70%+ of valid signals to cluster in the final 20 minutes (t ≤1200s) or on rapid multi-play bursts (5-0 runs inside 20s).

The NFL Q4 5:00 rule breaks in NBA: In NFL, final 5:00 is down/distance/timeout chaos. In NBA, Q4 6:00 to 1:00 is where over half your fee-clearing single-play deltas live. Replace the Q4 5:00 ban with a Q4 1:00 ban (avoiding intentional-foul free-throw trees and discrete 1-possession buzzer math), and keep a hard ban on Overtime in v1.

Shot clock vs. time stop: NFL gives you 40 seconds between plays; NBA gives you 8 to 24 seconds. Holding an open latency trade for NFL's 120-second time stop exposes you to 4 to 6 unmodeled NBA possessions, turning an arb into a coin flip. Shrink the time stop to 25 seconds (or flatten immediately on the next verified score/turnover).

Timeouts, reviews, and flag buffers: NFL's 4-second penalty-flag buffer is unnecessary on routine NBA makes (shrink to 1.0 second). Freeze entries immediately on any official_review or coach_challenge feed flag. Conversely, a made 3-pointer or transition dunk that triggers an immediate opponent timeout is your highest-quality setup: the clock stops and next-possession adverse variance drops to zero for 60 to 120 seconds.

Book repricing speed (primary risk): NBA is heavily automated by sub-second Sportradar/Genius syndicates. Do not assume NFL's 85-second stale touch exists here; Kalshi NBA books frequently reprice in 1 to 4 seconds.

Spreads, totals, and garbage time: Hard ban on spreads and totals in v1 (NBA late-game intentional fouling adds 10 to 16 points in the final 2 minutes of close games, replicating your -741c NFL totals failure). Filter garbage time automatically via strict 15c to 85c price bounds plus a hard freeze when |D| > 18 in Q4.

Component | NFL v1 Rule | NBA v1 Ruling | Status
Signal class & market | EVENT-only, Moneyline, anchored gate | EVENT-only, Moneyline, anchored gate | Transfers verbatim
Execution & risk rails | IOC entry, passive TP, -8c stop, kills | IOC entry, passive TP, -6c stop, kills | Transfers (tighter stop)
Late-game entry cutoff | Q4 5:00 hard ban | Q4 1:00 hard ban (OT banned) | Rewrite
Time stop | 120 seconds | 25 seconds (or next score/TO) | Rewrite
Play confirmation delay | 4.0 seconds (penalty flags) | 1.0 second (freeze on review/challenge) | Rewrite
Model state | Score + clock (down-blind) | Score + clock + possession + total | Rewrite

(c) Build Order and Paper-Shadow Pass Bars
Verdict: Run a 48-hour read-only latency audit FIRST before writing fair-model code. Calendar math leaves 15 days to reach live production if NBA is going to carry Month 2 of the February 14 hurdle.

Today is November 29, 2026. To hit +$500/month sustained for two consecutive months by February 14, 2027, Month 1 must start by December 14, 2026 (Dec 14 to Jan 14) and Month 2 runs Jan 14 to Feb 14, 2027. Because the NFL regular season ends January 3 to 4, 2027 (leaving only 7 NFL playoff games in all of Month 2), NFL cannot carry Month 2 alone. You cannot afford to spend two weeks building an NBA model for a race your feed has already lost.

Stage 0 (Nov 30 to Dec 1, 48 hours): Read-Only Latency and Stale-Book Tape Audit.

Join your existing Kalshi NBA book captures against live PBP feed timestamps across ≥15 recent games (≥100 Q3/Q4 plays with ≥5.0c WP jump).

Hard GO/KILL Gate 0: At least 15% of qualified plays must leave Kalshi's touch stale by ≥4.5c for ≥3.0 seconds after your feed prints, with resting depth ≥$500 at touch. If Kalshi reprices before your feed on >85% of plays, kill the Kalshi NBA taker sniper immediately and pivot before burning December.

Stage 1 (Dec 2 to Dec 4, 3 days): MVP Anchored WP Model and Backtest.

Code the 5-variable Stern+possession model. Clear the Brier (≤0.145) and Kalshi delta-slope (β ∈ [0.80, 1.15], R^2 ≥0.65) bars from (a).

Stage 2 (Dec 5 to Dec 9, 5 nightly NBA slates): Paper Shadow.

Because NBA runs 6 to 10 games per night, 5 slates delivers 30 to 45 games rapidly. All 5 pass bars must clear before $1 of live capital:

Sample floor: ≥5 slates (≥30 games) and ≥40 qualified EVENT trades.

Anchored gate and edge floor: 100% of entries anchored to mid_pre; trigger only when fair_post - ask >= round_trip_taker_fee + 2.0c (approx. 5.5c gross at mid prices).

Realistic fill grading: Grade every entry at feed_ts + max(2.5s, p75_measured_RTT + 0.5s), capped at actual resting contracts on the stale touch at that timestamp.

Profitability and stability: Average net PnL ≥+1.5c/contract after full round-trip taker fees, win rate ≥55%, net positive on at least 3 of 5 slates, and no single game contributing >40% of total PnL.

Operational integrity: Zero clock desyncs >2.0s and zero duplicate triggers per event_id.

Stage 3 (Dec 10 to Dec 11, 2 slates): Micro-Live Canary.

1-contract pre-tip plumbing test + 5-contract live EVENT canaries ($15/trade max, -$25 session kill). Require entry slippage ≤1.0c vs. signal ask and clean 25-second exit reconciliation.

Stage 4 (Dec 12 to Dec 14): Production Scale.

Scale to $30 to $45/trade ($120 concurrent cap) alongside NFL Weeks 15 to 18 to open Month 1 on time.

(d) Venue Ruling: Kalshi vs. ProphetX / Novig
Verdict: Start on Kalshi for Stage 0 and MVP deployment (zero new plumbing, existing book capture, no artificial sportsbook delay), while running a parallel 48-hour delay and depth probe on ProphetX and Novig.

Dimension | Kalshi (First Venue) | ProphetX / Novig (Parallel Probe)
Round-trip taker friction (50c) | ~3.5c (0.07×P(1−P) per side) | ~0.5c to 1.5c (net-winnings commission / tight P2P spread)
Min gross WP jump to clear +2c edge | ~5.5c (locks out Q1/Q2 2-pointers) | ~2.5c to 3.5c (unlocks 3x to 4x more plays/game)
In-play order delay / suspension risk | Low (exchange matching, no artificial 5s delay) | High risk (sports exchanges routinely enforce 3s to 8s in-play delays or auto-pull quotes)
Touch liquidity (Q3/Q4 ML) | Deep ($10k to $50k+ common) | Thinner / uneven (often $100 to $2,000 at top of book)
Engineering cost to Dec 14 | Near zero (executor + book capture live) | Medium (taker IOC routing + delay-handling logic)

Actionable venue decision tree:

Do not delay Stage 0 to integrate another venue. Run Kalshi Stage 0 on November 30 to December 1 using data you already capture.

In parallel during Stage 0, log a 2-night read-only/1-unit probe on ProphetX and Novig measuring three numbers: (a) in-play order acceptance delay (hard kill for latency sniping if >2.0 seconds), (b) resting touch depth in Q3/Q4 (require ≥$250), and (c) quote reprice speed vs. your feed.

If Kalshi passes Stage 0: Ship Kalshi live by December 12 to lock in Month 1, then add ProphetX/Novig as a second taker venue in late December only if their acceptance delay is ≤2.0s.

If Kalshi fails Stage 0 (books too fast or too few 5.5c+ stale touches) AND ProphetX/Novig enforce ≥3s delays: Taker latency sniping in NBA is structurally dead across all three venues. Do not force it; repurpose the Stage 1 anchored NBA WP fair immediately to drive two-sided passive maker quoting on ProphetX, Novig, or Kalshi maker tiers so you collect spread rather than paying 3.5c taker fees.

=== PART 2 — ADDENDUM RESPONSE: BOTTOM-UP ONLY, ONE ENGINE, THREE MARKETS (VERBATIM) ===

Verdict: Design confirmed under both constraints, with a strict architectural wall between Layer 1 (pure bottom-up joint possession engine) and Layer 2 (execution-time anchored gate).

My prior turn's shortcut (inverting Kalshi mid_pre into mu_imp inside the model) is formally withdrawn. It violates Constraint 1. Under the revised design, market prices never enter the model's training loss, parameters, or state vector. Instead, a single fundamental possession simulator outputs the joint distribution of (Final Margin, Final Total) for all three markets, and market mids act strictly as an external witness and execution-time delta anchor.

1. Architecture Confirmation and Honest Schedule Flag

Layer 1 (Pure Bottom-Up Engine): A discrete possession-level simulator running vectorized Monte Carlo with Common Random Numbers (CRN) (N = 10,000 paths, p99 runtime budget ≤25 ms per play in Numba/Cython). Because every path steps through remaining possessions with explicit overtime recursion when regulation ends tied, the output is a single coherent joint sample {(M_i, T_i)}_i=1^10,000 from which all three markets derive directly:

Moneyline: F_ML^fund = P(M > 0)

Spread strike k: F_SP(k)^fund = P(M > k) (with half-point Kalshi strikes avoiding pushes; explicit push mass 0.5 · P(M = k) if integer strikes appear)

Total strike m: F_TOT(m)^fund = P(T > m)

Why CRN is mandatory: Evaluating S_pre and S_post on identical random draws eliminates Monte Carlo jitter (±0.5c) from ΔF_fund = F_post^fund - F_pre^fund.

Why a Gaussian/Brownian shortcut fails Constraint 2: In NBA, Margin and Total are strongly coupled in the final 3 minutes. Close games (|D| ≤6) trigger intentional fouling (+8 to +16 extra points) and overtime (+20 to +24 extra points), while blowouts (|D| ≥18) depress pace. Only a possession engine with endgame fouling and OT regimes prices totals and spreads without replicating the -741c NFL totals blowup.

Layer 2 (Execution-Time Anchor Wall): Market prices are read only in the execution gate to anchor event deltas (mid_pre + delta_F_fund) and grade OOS calibration. They never feed back into Layer 1.

Schedule and Rollout Flag: Moving from a 5-variable analytical WP formula to a calibrated bottom-up joint possession engine adds 5 to 7 engineering days, compressing the path to the December 14 Month 1 start. Keep two hard rules in place:

Still run Stage 0 (48-hour Kalshi NBA stale-book latency audit) first. Do not spend 10 days building a bottom-up possession engine if Kalshi NBA books reprice faster than your feed on >85% of plays.

One engine builds all three markets, but each market clears its own shadow gate independently. If Moneyline clears the 5-slate shadow bar (+1.5c/contract net) while Totals still overshoot, deploy Moneyline live and hold Totals in shadow.

2. Historical Play-by-Play Training Set

Seasons (strict regime cutoff at 2022-23): Use 4 complete seasons (2022-23 through 2025-26), roughly 5,200 regular-season and playoff games (~1.05M possessions). Do not train on pre-2022-23 data; the 2022-23 transition take-foul rule, modern 3PA volume, and current ~1.14 to 1.15 league ORtg create structural drift in pace and free-throw rates.

Train / Dev split: 2022-23, 2023-24, and 2024-25 (~3,900 games) for fitting possession scoring distributions, pace regimes, and endgame intentional-foul policies.

Strict OOS backtest: 2025-26 full season (~1,300 games).

Live-regime holdout: 2026-27 YTD (untouched during model tuning; used to validate current-season calibration and join against your captured Kalshi books).

Required Granularity (event-level PBP + possession stitching + lineups):

Sub-second event stream: game_id, period (1-4, OT1+), game_clock_tenths, event_type (2pt/3pt make/miss, FT k of n including and-1/technical/flagrant, OREB/DREB, live-ball vs. dead-ball turnover, shooting/personal/take foul, timeout, substitution).

Stitched possession table: Clean possession_id, offense_team_id, poss_start_clock, poss_end_clock, poss_duration_sec, and discrete poss_points ∈ {0, 1, 2, 3, 4+} (grouping offensive rebounds and free throws inside the parent possession so duration and scoring variance are exact).

On-court lineup and foul/timeout state: 10-man on-court player IDs (or at minimum starter counts per team), running team_fouls_in_period, explicit in_bonus flag, and timeouts_remaining.

Timestamped pre-tip fundamentals (zero lookahead): Rolling prior-game team ORtg, DRtg, pace, 3PA rate, FT rate, turnover rate, OREB rate, rest/back-to-back flag, home-court flag, and active rotation availability / player-level prior impact ratings (regularized RAPM or box-plus-minus prior) frozen before tipoff.

Witness join (evaluation harness only, zero model access): Historical closing ML/spread/total lines for 2025-26 and your captured Kalshi in-play NBA order books for 2026-27 YTD.

3. Live Engine State Variables

Group | State Variable | Modeling Role
Core Coordinates | period, sec_rem_period (0.1s resolution in final 1:00) | Determines remaining possessions and OT entry
Core Coordinates | score_home, score_away (D_t, S_t) | Current margin and running total
Possession State | poss_team (HOME, AWAY, NONE) | Exact ~1.14 pt possession equity; prevents 2.3x over-reaction on 2pt makes
Possession State | shot_clock_rem (24s / 14s reset) | Governs remaining partial possession duration and 2-for-1 counts
Possession State | ft_pending ({count, shooter_ft_pct, retains_poss}) | Prevents false firing between foul whistle and FT completion
Endgame & Foul State | team_fouls_qtr_home, team_fouls_qtr_away | Triggers bonus at 5th quarter foul OR 2nd foul in final 2:00 of any period
Endgame & Foul State | timeouts_rem_home, timeouts_rem_away | Drives clock stoppage and frontcourt advance probability in final 2:00
Endgame & Foul State | review_or_challenge_active (execution flag) | Freezes entries immediately during booth review
Fundamental Priors | poss_pts_dist_home, poss_pts_dist_away | Discrete scoring probabilities P(0,1,2,3,4+) from bottom-up matchup ORtg/DRtg
Fundamental Priors | base_poss_duration_sec | Matchup pace prior, modulated by learned (D_t, t) regime multipliers (stall, push, intentional foul, garbage time)
Fundamental Priors | starters_on_court_home, starters_on_court_away (0 to 5) | Captures bench stints and Q4 garbage-time pull cleanly in v1 without noisy 5-man stint overfitting
Fundamental Priors | top_player_foul_count (v1.1 optional) | Adjusts rotation quality if top-2 usage player hits 3 fouls in Q3/Q2 or 5 in Q3

Backtest Accuracy Bars (all three markets must pass on 2025-26 OOS + 2026-27 Kalshi witness before shadow):

Moneyline: Brier ≤0.145, decile ECE ≤1.5c, Kalshi 30s delta-regression slope β ∈ [0.80, 1.15] with R^2 ≥0.65.

Spreads (20c to 80c strikes): Brier beating a pure Gaussian margin baseline by ≥0.005, closing-line MAE ≤3.0c, Kalshi delta slope β ∈ [0.80, 1.15].

Totals (20c to 80c strikes): Live remaining-points RMSE within ≤0.5 pts of market-implied remaining total across Q1 to Q4, close-game Q4 <2:00 residual bias within ±1.0 pt, Kalshi delta slope β ∈ [0.75, 1.15].

4. Anchored Gate Inheritance When ML and Ladder Anchors Disagree

Every contract c ∈ {ML, Spread k, Total m} inherits the anchored gate through four strict rules, keeping Layer 1 completely unpolluted:

Rule 1 (Own-Contract Delta Anchor as Base):
Every strike anchors its post-event fair to its own pre-event Kalshi mid using the joint engine's fundamental delta for that exact strike:

fair_local_post(c) = mid_pre(c) + ΔF_fund(c)

Never replace a strike's own pre-event mid with an ML-projected fair to create synthetic pre-play edge.

Rule 2 (ML-Coherence Witness and Conservative Cap for Spreads):
Because Spreads and Moneyline price the exact same margin distribution, disagreements between mid_pre(ML) and mid_pre(SP_k) usually mean the thinner spread strike was already stale before the play. Inside the Layer 2 execution gate only:

Solve for the single scalar margin shift δM that aligns the engine's pre-event margin distribution to mid_pre(ML) (diagnostic witness only; discarded immediately after the gate check).

Evaluate the ML-coherent pre-event spread price P̂_pre^ML(SP_k) under that shifted margin distribution.

Measure cross-market disagreement D_cross = |mid_pre(SP_k) - P̂_pre^ML(SP_k)|:

D_cross ≤3.0c: Normal spread/vig tolerance. Trade off fair_local_post(SP_k).

3.0c < D_cross ≤6.0c: Apply the conservative (minimum-edge) anchor. For a YES buy, cap post-event fair at:

fair_eff(SP_k) = min(mid_pre(SP_k), P̂_pre^ML(SP_k)) + ΔF_fund(SP_k)

(and take max for YES sells / NO buys). This guarantees you never buy a spread strike that was already trading rich relative to a sharper ML book, and never rely on pre-existing cross-market basis to clear fees.

D_cross >6.0c: Hard freeze on that spread strike (indicates stale/broken ladder quoting or strike-mapping mismatch). Also hard-freeze if pre-event strikes violate monotonicity (e.g., Home -1.5 priced above Home ML).

Rule 3 (Totals Cross-Check and Late-Game Coupling Guard):
Totals are nearly orthogonal to Moneyline for the first 44 minutes, so they do not take an ML shift. Instead:

Ladder monotonicity & smoothness check: Require adjacent Total strikes (e.g., 222.5, 224.5, 226.5) to be strictly monotone with implied step probability within ±3.0c of the engine's local tail density. If the target strike deviates by >3.0c from its own adjacent strikes, take the conservative anchor (or freeze above 5.0c).

Endgame closeness guard (t ≤180s and |D| ≤8): In the final 3 minutes of close games, ΔF_fund(Total) depends heavily on intentional-foul and OT probabilities. If |mid_pre(ML) - F_pre^fund(ML)| >8.0c, freeze Total EVENT entries because the model and market disagree on whether the game is in the fouling/OT zone.

Rule 4 (Ladder Anchor Freshness Prerequisite and Single-Game Exposure Cap):

Valid anchor bar: A Spread or Total mid_pre is valid only if pre-event bid-ask spread ≤3.0c, resting depth on both sides ≥$250 (and ≥5× trade size), and the ticker logged a quote update within the prior 60 seconds. If a ladder strike fails this bar, skip the trade; never synthesize a ladder anchor from ML to enter an illiquid strike you cannot exit in 25 seconds.

Correlated firing rule: A single 3-pointer will fire signals on ML and multiple Spread strikes simultaneously. Enforce a hard cap of 1 live position per game across ML and Spreads combined (route strictly to the single contract with the highest net edge after fees that passes depth checks). Allow at most 1 separate Total position on the same game only after Totals independently pass Stage 2 shadow bars, sharing the same per-game loss limit.
