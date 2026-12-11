# RUL-20261129-nba-live-props-design

Source: Gemini web app chat "NFL In-Play Trading Desk Rules" (https://gemini.google.com/app/78d55e6e4be3451d), Neon High, consulted 2026-11-29 ~4:30-4:37 PM CT at Luc's direction ("We could also trade props live I suppose" + his earlier instruction to ask Neon). Verbatim response below, including the browser lane's fidelity note at the end (three table-cell values did not render in Gemini's page and were NOT invented).

---

Verdict: Defer live player props to Phase 2 (fast-follow starting Dec 16, targeting early January production). Building player-level minutes, foul-trouble, usage, and rebound-allocation machinery alongside the Dec 2-14 game-line build would jeopardize the $500/month Month 1 launch (Dec 14-Jan 14) for a family whose in-game books are unproven and whose first bottom-up build already graded negative. Do the 2-hour Stage 0 prop-book capture now, protect the game-line schedule, and let the prop tape decide the Dec 15 Go/Kill gate.

(a) Engine: Extra State, Machinery, and Family Priceability
Verdict: Live props require four new simulation subsystems on top of the game-line possession engine — minutes/rotation, foul-trouble policy, per-player possession allocation, and blowout coupling. Points, Rebounds, and Threes are priceable off v1; Assists and Combos are Tier 2; Steals/Blocks are NOT tradeable live in v1.

Four Subsystems Required Beyond the Game-Line Engine

Player Minutes and Rotation State Machine (dominant source of live prop error):
Added live state per tracked player: on_court (bool), sec_played_game, sec_played_current_stint, sec_since_last_sub, personal_fouls (0 to 6), pregame_proj_minutes, and rotation_tier (starter, 6th man, bench).
Machinery: Fit a dead-ball substitution hazard model P(subout/in | period, clock, stint_len, fouls, |D_t|, role) from 2022-23 through 2025-26 PBP v3 stint logs so every Monte Carlo path steps active 5-man lineups forward, not a static pregame minutes prior. A starter sitting at Q3 8:00 with 4 fouls has a materially different remaining-minutes distribution than the same player sitting at Q3 8:00 with 1 foul — the pregame close model cannot see this.

Foul-Trouble Substitution Policy:
Encode empirical coach benching thresholds learned from PBP v3: 2 fouls in Q1, 3 fouls in Q2, 4 fouls in Q3 (before Q3 6:00) triggers immediate benching with mean return delay of 5 to 7 minutes of game clock, modeled as a deterministic 6-minute rest-of-game minutes haircut (capped at 40% of remaining projected minutes) plus a stochastic re-entry time ~ N(6, 2) minutes applied to E[remaining_minutes] = Σ_path min_remaining × (1 - bench_prob) and Var(remaining_minutes) with a floor of (6 - f_p) to capture both immediate bench-time loss (typically 4 to 8 fewer remaining minutes on early foul trouble) and late-game foul-out risk.

Player-Level Possession Allocation Layer (leveraging PBP v3 + shot detail + matchup data):
Termination & shot location: Renormalize active 5-man usage shares u_p on court (capturing usage spikes when high-usage teammates sit or foul out), then split each player's possession-terminating events into rim_2pt, mid_2pt, 3pt, shooting_foul/FT, and turnover conditioned on opponent defensive matchup profiles.
Assist attribution: Conditional on a made field goal by player i, sample assisted probability by shot location (rim and catch-and-shoot 3PT heavily assisted; pull-up mid-range unassisted), then assign the assist to a teammate j ≠ i proportional to on-court potential-assist share.
Endogenous rebound attribution: Conditional on a missed FG or final missed FT (excluding ~12% to 15% team rebounds), draw the rebounder from the on-court OREB/DREB share vector conditioned on OREB vs. DREB by shot distance (missed 3-pointers produce longer rebounds shifting shares from centers to guards/wings). This is the v1.1 fix for the failed chances x conversion rebounds build.

Blowout Pull Curves and Event Freezes:
Blowout coupling: Because the Monte Carlo engine simulates (D_t, t) jointly on each path, starter bench-pull probabilities trigger automatically along paths where |D_t| ≥ 20 in Q4 8:00 or ≥ 16 in Q4 5:00.
Freeze flags: Halt player entries immediately on any official_review or coach_challenge feed flag, and on unexpected mid-stint exits (see Section d).

Prop Family Priceability (v1)

Prop Family | v1 Status | Rationale & Requirements
Points (PTS) | Priceable (Tier 1) | Direct output of usage, shot-location, FT rate, and minutes. Cleanest Q3/Q4 single-play jumps (+5c to +12c on a made 3PT or and-1 at a 20+ PTS strike).
Rebounds (REB) | Priceable (Tier 1) | Direct output of endogenous missed-shot volume + shot distance + on-court OREB/DREB shares. Requires the v1.1 rebound-allocation fix (see below) to clear calibration; do not ship the naive chances × conversion build.
Threes Made (3PM) | Priceable (Tier 2) | Direct output of shot-location module. Low discrete counts create huge single-play WP jumps (+15c to +25c on a made 3PT at 2+ or 3+ strikes in Q3/Q4), making it prime EVENT latency fuel if books stay open.
Assists (AST) | Priceable (Tier 2) | Direct output of made-FG assist attribution, but deferred to v2.1 due to higher official-scorer subjectivity (5.0s confirmation delay, 8% revision rate) and dependence on teammates' shooting variance.
Combos (PRA, Double-Double) | Priceable (Tier 2, zero extra math) | Falls out automatically from the joint per-path (PTS, REB, AST) sample, preserving shared minutes, blowout pull, and OT correlations.
Steals (STL), Blocks (BLK), Stocks | NOT TRADEABLE LIVE IN v1 | Rare Poisson events (0.5 to 1.5/game) need a dedicated defensive-matchup event engine; Kalshi's core prop ladders rarely list them as binary strikes, and Novig's are thin.

What evidence re-admits Steals/Blocks: Verified in-game books on Kalshi or Novig clearing ≥ $500 touch depth and ≤ 4.0c spread across ≥ 15 games, a defensive event model clearing OOS calibration bars, and measured PBP stat-reversal rate < 3% within 5 minutes of print.

Rebounds note: The negative standalone grade on the first bottom-up rebounds build (chances × conversion) does not kill the family — it kills that architecture. Chances × conversion fails because it treats rebound chances as exogenous and ignores that missed-shot volume, shot distance, and on-court shares are jointly endogenous to the possession simulation. The v1.1 fix is endogenous rebound attribution inside the Monte Carlo path: each simulated missed FG/FT draws a rebounder from the on-court OREB/DREB share vector conditioned on shot distance, so REB inherits the correct minutes, pace, and blowout-pull covariance automatically. Re-grade only after that fix; do not re-grade the naive build.

(b) Market Reality: Measuring In-Game Prop Books on Kalshi and Novig
Verdict: Extend the existing Stage 0 passive recorder immediately (2 hours of config work during Nov 30-Dec 1) — do not run a separate prop audit slate.
Kalshi lists binary NBA player props across star and key rotation players (PTS, REB, AST, 3PM, PRA, Double-Double), where pregame books already show wide dispersion from 1c-2c spreads on headline props to 10c-24c spreads on bench/secondary ladders, with a round_up(0.07 * C * P * (1-P)) taker fee (and ~0.25x maker fees on designated sports markets). Novig lists standalone single-player props (PTS, REB, AST, 3PM, PRA) with a flat 0.06 * P * (1-P) charged to 5 decimal places (1.50c at 50c, zero cent round-up), $0 maker fees, and a Maker Credit (10% at [clause as rendered on the page — truncated after "at"].
Capture method (piggyback Stage 0): Subscribe the existing book recorder to the top 4 starters per team across PTS, REB, AST, 3PM, and PRA (roughly 25 to 40 prop tickers per game) from tipoff through final buzzer at 1-second snapshots (or event-driven on book change if the venue API supports it), timestamped to cdn.nba.com cloud_ingest_utc.
Metrics logged per venue and prop family across ≥ 15 live games:
In-game openness: % of live game minutes (Q1 tip through Q4 2:00) with active two-sided quotes (bid > 0 and ask < 100).
Effective spread: Median and p75 bid-ask spread in cents.
Touch depth: Median and p25 resting dollars at best bid and best ask.
Event staleness: Share of plays producing ≥ 6.0c prop WP jump where the book stays stale by ≥ 5.0c at cloud_ingest_utc + 3.0s.
Suspension behavior: Frequency and duration of quote pulls on timeouts, free throws, and live play.

Hard Prop Liquidity Pass Bars (Per Venue, Per Family)
Taker EVENT Path (must clear all four):
Openness: ≥ 65% of live clock minutes from tipoff through Q4 2:00.
Median in-game spread: ≤ 4.0c (anything > 6.0c is not tradeable live as a taker).
Resting depth: ≥ $250 on both bid and ask on ≥ 50% of open ticks.
Stale-book hit rate: ≥ 15% of qualified ≥ 6.0c plays leave the touch stale by ≥ 5.0c at cloud_ingest_utc + 3.0s with ≥ $250 resting depth.
Maker Pivot Condition (do not kill prematurely if spreads are wide): If a venue's live prop books pass Openness ≥ 65% and Depth ≥ $250, but fail the taker spread bar (median spread 5c to 10c), mark that family NOT TRADEABLE LIVE AS A TAKER — pivot to passive maker quoting at the prop ladder (collect spread, pay $0 maker on Novig) and re-grade after 5 maker slates. Do not force taker entries into 8c spreads.

(c) Gates: Calibration Bars, Paper Shadow Design, and Kill Criteria
Verdict: Live props CANNOT ride the Dec 5-9 game-line shadow. They require player-level OOS backtest bars plus a dedicated 7-slate prop shadow (Dec 23-30) with separate graduation bars.

1. Per-Family Live Backtest Calibration Bars
Train on 2022-23 through 2024-25; test strictly out-of-sample on 2025-26 (~1,300 games) evaluated at 4 live checkpoints (End Q1, Halftime, End Q3, Q4 6:00) strictly on unresolved contracts priced 15c to 85c (excluding already-clinched Overs so banked stats do not inflate Brier).

Prop Family | OOS Live Brier (15c-85c) & Baseline Lift | Max Decile ECE | Rest-of-Game Conditional Bias | 30s Post-Event Market Delta Alignment
Points (PTS) | ≤ 0.175 (beat naive per-min pace baseline by ≥ 0.008) | ≤ 2.0c | Within ± 0.35 pts | β ∈ [0.80, 1.15], R² ≥ 0.60
Rebounds (REB) | ≤ 0.180 (beat naive per-min pace baseline by ≥ 0.008) | ≤ 2.0c | Within ± 0.30 reb | β ∈ [0.80, 1.15], R² ≥ 0.60
Threes (3PM) | ≤ 0.190 (beat static Poisson baseline by ≥ 0.010) | ≤ 2.5c | Within ± 0.25 3PM | β ∈ [0.75, 1.15], R² ≥ 0.55
Assists (AST) | ≤ 0.185 (beat naive per-min pace baseline by ≥ 0.008) | ≤ 2.5c | Within ± 0.35 ast | β ∈ [0.75, 1.15], R² ≥ 0.55
Combos (PRA / DD) | ≤ 0.175 (beat independent-sum baseline by ≥ 0.008) | ≤ 2.0c | Within ± 0.60 PRA | β ∈ [0.80, 1.15], R² ≥ 0.60

Mandatory stress-slice gate (all families): On the two hardest live regimes, (1) foul trouble (≥ 3 fouls in Q2 or ≥ 4 in Q3) and (2) blowouts (|D_t| ≥ 15 in Q3/Q4), decile ECE must stay ≤ 3.5c.

2. Dedicated Paper Shadow Design (Own Slates, Own Bars)
Do not mix props into the Dec 5-9 game-line shadow; mixing adds bugs to the Dec 14 launch and contaminates game-line PnL attribution.
Sample floor: 7 nightly slates (≥ 40 games) and ≥ 50 qualified EVENT trades per family.
Layer 2 anchored gate: Anchor each prop strike strictly to its own mid_pre (fair_post = mid_pre + delta_F_fund). Require pre-event spread ≤ 4.0c, resting depth ≥ $250, and quote freshness ≤ 60s.
Fill grading: Grade at cloud_ingest_utc + max(2.5s, p75_RTT + 0.5s) capped at actual resting size, charging exact venue round-trip taker fees (including Kalshi cent round-up).
Graduation bars: Mean net PnL ≥ +2.0c/contract (higher than game lines' +1.5c to buffer stat-revision drag), win rate ≥ 55%, net positive on at least 4 of 7 slates, no single player or game exceeding 35% of total PnL, and stat-revision reversals affecting < 5% of triggered trades.

3. Per-Family Failure and Kill Criteria (Post-Fundamental Build)
Kill a prop family for live trading (until venue liquidity or feed rules change) if any condition triggers:
Venue Structure Kill (Stage 0 Prop Tape): Openness < 65%, median spread > 6.0c (taker path), or stale-book hit rate < 10% across ≥ 15 games.
Shadow EV Kill: Across ≥ 50 shadow trades from the calibrated bottom-up model, net PnL is < +0.5c/contract OR 30-second post-event market convergence moves against the model on > 45% of trades.
Stat-Revision Toxicity Kill: Official PBP corrections reverse the triggering stat on > 8% of entries or erase > 40% of gross shadow profit.
Canary Slippage Kill: Average entry slippage exceeds 1.5c vs. signal ask or average exit slippage exceeds 2.0c (tighter than game lines due to thinner books).

(d) Sequencing and Prop-Specific Risks
Verdict: Strict fast-follow (Phase 2). Protect the Dec 14 game-line launch 100%; ship live props right after Month 1 opens, not before.

Schedule Sequencing
1. Nov 30 to Dec 1 (2 hours side-task): Wire Kalshi and Novig live prop tickers into the passive Stage 0 recorder; start 15-day in-game liquidity tape.
2. Dec 2 to Dec 14 (100% Game Lines): Build game-line possession engine (Dec 2-4), game-line shadow (Dec 5-9), game-line canary (Dec 10-11), game-line production (Dec 12-14) to start Month 1 on time.
3. Dec 15 (Prop Liquidity Go/Kill Gate): Grade the 15-day live prop-book tape. If Kalshi and Novig both fail the Liquidity Pass Bars, kill live taker props immediately with zero sunk modeling cost.
4. Dec 16 to Dec 22 (Phase 2 Engine Extension, if gate passes): Add minutes/rotation, foul-trouble, usage, and rebound-allocation modules into the live possession engine for PTS, REB, and 3PM first (plus PRA/Double-Double free off the joint path; defer AST to v2.1).
5. Dec 23 to Dec 30 (7-slate Prop Paper Shadow): Run standalone prop shadow across high-volume holiday NBA slates.
6. Jan 2 to Jan 5, 2027 (Prop Canary -> Production): Micro-live canary ($10 to $15 max trade) scaling just as NFL regular season ends, reinforcing Month 2 (Jan 14 to Feb 14).

Four Risks Worse for Live Props Than Game Lines (and Coded Guards)

1. Minutes Shocks (injury, coach doghouse, blowout pull)
Why props suffer more: A team plays 48 minutes regardless of who sits; a single player tweaking an ankle or getting benched drops a prop fair 30c to 60c before any PBP injury note prints.
Mandatory coded guard: Absence & Blowout Watchdog: Freeze entries on a player if: (a) player subs out with < 3 min in current stint and < 2 fouls, (b) player misses expected Q3/Q4 return by > 90s game clock, (c) pregame questionable/minutes-cap tag is active, or (d) [this clause is truncated in Gemini's own rendered response — the cell ends with "(d) `"].

2. Stat-Revision Corrections
Why props suffer more: Game scores rarely change 2 minutes later; NBA official scorers routinely reassign assists, flip contested rebounds to team rebounds, or downgrade a 3PT to a 2PT within 2 to 5 minutes of the print.
Mandatory coded guard: Staggered Confirmation Delays & Revision Flatten: Enforce 1.5s confirmation delay on PTS (2pt/FT), 3.0s on 3PM and REB, and 5.0s on AST. Hash the last 10 actionNumber records on every cdn.nba.com poll; if an open player position's triggering stat is revised downward, fire an immediate IOC flatten at bid - 2c.

3. Thin Books & Vanishing Exit Bids
Why props suffer more: Game-line books hold $10k to $50k+ at touch; prop books hold far less, and makers pull bids immediately after a big play, leaving you long with no exit.
Mandatory coded guard: Depth & Concentration Caps: Require resting depth [multiplier value not rendered in the page's table cell] target trade size on BOTH bid and ask at entry. Cap prop trade outlay at $15.00 ($25.00 max after 2 profitable canary slates), cap total concurrent prop exposure at $60.00, and cap any single player at 25% of that ($15.00).

4. Fee Drag & Cent-Rounding Toxicity
Why props suffer more: Prop ladders have wider spreads (2c to 4c+) and smaller ticket sizes. Kalshi rounds 0.07 * C * P * (1-P) up to the next cent, inflating small-lot effective fees, while round-trip taker fees + 3c-4c spread consume 5c to 8c of every 6c to 12c prop EVENT jump.
Mandatory coded guard: Price Bounds, Min Lot, & Venue Priority: Restrict taker entries to 20c to 80c strikes. Require fair_post - ask >= exact_round_trip_fee + current_spread + 2.5c. Enforce [minimum-contracts number not rendered in the page's table cell] contracts minimum order size on Kalshi to eliminate cent-rounding tax, and route live props to Novig first when its books clear the Liquidity Pass Bars (0.06 * P * (1-P) exact to 5 decimals, $0 maker).

Fidelity note (from the browser lane): the response above is reproduced as Gemini rendered it. Three small values in Gemini's own table cells did not render as readable text on the page and were not invented: the (d) sub-clause of the Minutes Shocks guard (cell ends mid-clause), the depth multiplier in the Thin Books guard, and the minimum-contracts number in the Fee Drag guard; the Novig Maker Credit clause in section (b) is likewise truncated in the page rendering after "10% at". All other numbers in the response are as shown on the page.
