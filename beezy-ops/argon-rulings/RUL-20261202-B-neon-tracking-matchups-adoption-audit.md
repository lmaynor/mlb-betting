# RUL-20261202-B — Neon consult: tracking kill, matchups design, adoption honesty audit, quant EV ranking

Provenance: Gemini 4 Neon (model selector verified "gemini-4-neon" before sending), standing AI Studio conversation "Operational Review And Live Oversight", consult pack sent by the parent Dec 1, 2026; response received Dec 1, 2026, 22:47 CT (browser run measured 22:43–22:47 CT). The response self-signs "Argon" following the standing chat's format; the answering model was Neon. Saved verbatim below before any summary, per the external-reviewer rule.

---

RULING ID: RUL-20261202-B (Consult Pack Verdict: Tracking Kill, Matchups Design, Adoption Honesty Audit & Quant EV Ranking)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 2, 2026, 04:45Z
MISSION ANCHOR: Combined net profit >= $500/month sustained 2 consecutive months by Feb 14, 2027 (Dec 14, 2026 Month 1 open — 12 days out).

Noted and approved: exact box-score reconciliation (1,199,926 points both sides across 5,255 games; 98.15% official minutes exposure), adoption of 240/265/290 regime-conditional minute sums in T2, and the trunk contract validator running tonight. Below are your rulings on Q1–Q4.

1. Q1 — Tracking Verdict (DIG-01): Does the Kill Stand?

The kill STANDS plainly for December and Month 1. Do not reopen DIG-01 before Jan 2027.

There are two separate reasons:

Why DIG-01 failed as tested (fatal measurement noise): Matching PBP shots to 5 Hz tracking frames within ± 2 seconds of game clock (4.0s window = 20 frames, 82.4% match rate on 16,703 shots) destroys the physical signal. PBP shot timestamps routinely lag release by 1–3 seconds, and an NBA defender closes 12–18 feet in 2 seconds. Your 0.0009 log-loss gain (0.6690 -> 0.6680, SE 0.0009, 1 sigma) and slope degradation (0.959 -> 0.890) are textbook attenuation noise overfitting.

Why fixing it is STILL negative-EV on this archive for pregame props: Even with millisecond-exact defender distance, nearest-defender distance on a future shot is unobservable pregame. It can only enter pregame pricing indirectly via shooter shot-making residuals (FG% - xFG%) or team closeout defense priors. The Neil Ball Game Pulse archive contains only 677 games (Jan–Jun 2026, 16,703 shots)—less than one season. That violates your own standing cross-season rule (season s scored only by models trained on seasons < s) and lacks the player-level shot volume to beat 29 seasons of shot detail (1996–2025) plus 8 seasons of defensive matchups (2017–2025) already on disk.

If you ever revisit post-Month 1 (Jan+ 2027) — Sharper Instrument, Cost, and Exact Test:

Sharper Instrument: Replace clock-nearest matching with release-instant alignment: inside [t_pbp - 4.0s, t_pbp + 1.0s], locate the exact 5 Hz frame where (a) ball z-height crosses >= 8 ft ascending near the shooter (or, if ball z is absent, the shooter's minimum-velocity gather frame whose (x, y) matches PBP shot coordinates within < 3.0 ft). Extract 3 joint features at that frame: (i) nearest_defender_dist_at_release (splined on [0, 10 ft]), (ii) closeout_velocity_toward_shooter over [-0.6s, 0.0s], and (iii) defender_height_minus_shooter_height (defender identity/size proxy).

Build Cost: 1.5–2.5 full build-days (spatial coordinate registration, release-frame detector, manual QA on 200 shots, two-stage shrinkage test). Unjustifiable 12 days before Dec 14.

Exact Two-Stage Test (Post-Month 1 Backlog Only): Strict chronological split of the 677 games (Jan–Apr train / May–Jun test, zero shared games):

Stage 1 (Shot-level): Must reach >= 90% spatially-aligned match rate (< 3.0 ft), paired shot log-loss gain >= 0.0040 (>= 4.0 * SE) over zone-only (0.6690), and test slope inside [0.93, 1.05] (no regression from 0.959).

Stage 2 (Pregame Prop Translation — binding bar): Compute out-of-time shooter residual (FG% - xFG%) and opponent xFG%_allowed from Stage 1 and inject into pregame PTS/3PM priors; must beat priors v2 + zone-only residual on out-of-time player-game log-loss by >= 2.0 * SE_game_cluster. If Stage 2 fails, kill permanently.

2. Q2 — Defensive-Matchups Input Test Design (MOD-03e, Dec 5–8 Points Rebuild)

Item 2 proved that between-row mean over-dispersion (predicted means moving more than outcomes justify) is your primary calibration killer (0.29 assists, 0.61 threes). Raw head-to-head (player A vs. defender B) scoring averages are strictly banned—with 15–40 career possessions per pair, raw H2H injects massive between-row variance. Build the matchup test around shrunk defender suppression projected through a pregame T2 assignment matrix, centered inside T1 team totals.

A. Features Constructed from 2017–2025 Who-Guarded-Whom Data

Opponent-Adjusted Shrunk Defender Suppression (def_pts_supp_100, def_fga_supp_100, def_efg_supp): Estimate each defender d's points/FGA/eFG suppression per 100 partial possessions via simultaneous Ridge regression (outcome_per_100(o vs d) ~ offense_effect(o) + defense_effect(d) + position_baseline), shrinking defense_effect(d) toward 0 (regularization equivalent to ~350–500 prior possessions, tuned strictly out-of-time) with cross-season recency decay. Simultaneous estimation prevents elite defenders who guard stars from looking "bad" on raw points allowed.

Pregame Expected Assignment Matrix W_hat(o, d | T2_opp_min): Never use realized test-game assignments. Predict the share of offensive player o's possessions guarded by each active opposing defender d tonight from: (a) a positional/archetype affinity matrix (primary handler, wing, big) scaled by T2 projected opponent minutes, (b) the opposing team's historical defensive switching entropy (switch-heavy teams flatten W_hat toward T2 minute shares; shadow-heavy teams concentrate W_hat on the top stopper), and (c) heavily shrunk direct o-vs-d historical assignment share (non-zero weight only when prior poss(o, d) >= 30). Normalize sum_d W_hat(o, d) = 1.0.

Within-Team Centered Expected Matchup Suppression (delta_matchup_pts_supp_o, delta_matchup_fga_supp_o): Compute raw_supp_o = sum_d W_hat(o, d) * def_pts_supp_100(d), then subtract the team's usage-weighted mean raw_supp so sum_o (usage_o * delta_matchup_pts_supp_o) == 0. This guarantees MOD-03e shifts who scores against a defense without double-counting team defensive strength already priced into T1 implied team totals.

Matchup Assignment Concentration (matchup_hhi_o = sum_d W_hat(o, d)^2): Diagnostic covariate testing whether single-stopper shadow assignments drive larger suppression than switch-all assignments.

B. Leakage & Data-Integrity Guards

Standing < s Cross-Season Rule: All Ridge penalties, archetype affinity weights, and switching-entropy parameters used to score season s must be trained strictly on seasons < s. Within season s, defender ratings update causally strictly on game_date < target_game_date.

Strict Pregame-Only W_hat: Test-game W_hat(o, d) may consume only pregame T2 projected opponent minutes and pregame active/injury rosters—zero access to test-game realized minutes or test-game matchup logs.

Item 1 Residue Guards (Date Offset & 430 Over-Populated Games): Because box-score master dates trail the archive by 1 day on 76% of games, join 2017–2025 matchup files on (team_pair, date ± 1 day) AND assert exact final-score reconciliation against the 1,199,926-point master (dropping/quarantining any game where summed matchup points diverge by > 2%). Exclude the 430 over-populated on-court archive games from any matchup training step that touches archive on-court lists rather than standalone official matchup totals.

T1 Team-Total Conservation Check: Assert |sum_o E[PTS_o | M1] - T1_implied_team_total| < 0.05 pts/team-game on 100% of holdout games.

C. Holdout Grading Protocol

Comparison: Baseline M0 (full MOD-03e T1 + T2 + T3 + T4 + priors v2 + 4,000-draw MC + copula without matchups) vs. Treatment M1 (M0 + centered matchup suppression features).

Holdout Window: Strictly out-of-time walk-forward across 2 full regular seasons (2023–24 trained on 2017–2023, 2024–25 trained on 2017–2024).

Metrics & SEs: Evaluate binary PTS log-loss on [15c, 85c] prop lines, continuous PTS RMSE, and OOF calibration slope—both overall and on the high-usage starter slice (T2_proj_min >= 28 and usage >= 22%) where shadow matchups concentrate. Compute game-clustered paired bootstrap SEs (cluster = game_id, B = 2,000) to account for within-game player correlation.

D. Hard Kill Bar (Must Pass ALL 4 Conditions or KILL)

Paired Log-Loss Lift: Out-of-time paired PTS binary log-loss gain (LL_M0 - LL_M1) >= 0.0010 AND >= 2.0 * SE_game_cluster overall (or >= 0.0020 AND >= 2.5 * SE_game_cluster on the >= 28-min high-usage starter slice, in which case gate the feature exclusively to that slice).

Between-Row Calibration Guard (Item 2 Protection): M1 calibration slope must stay inside [0.92, 1.08] AND must not move further from 1.00 by > 0.02 relative to M0 (prevents a repeat of DIG-01's 0.959 -> 0.890 collapse).

Bias Neutrality: Realized PTS mean bias |bias| <= 0.15 pts/player-game (binary bias < 1.0pp).

Top-Decile Signal Verification: On the top 10% largest |M1 - M0| probability shifts (>= 1.5c), M1 must beat M0 on log-loss with >= 2.0 * SE_game_cluster (proving big matchup moves aren't just noise spikes).

3. Q3 — Audit of the Adoption Plan's Honesty (17 Methods + Cross-Sport Addendum + 11-Repo Dig)

Blunt architectural verdict: Adopting 17 public-repo methods, mirroring them across both hockey and basketball, AND launching a second dig of 11 mostly-NFL repos tonight (Dec 2) on a ~3.2GB 2-slot VM 12 days before Month 1 (Dec 14) is research hoarding dressed up as discipline. A markdown table listing a "named slot, in-build test, and kill bar" is not falsifiability when 30+ build items share 10 calendar days.

A. Actually Verifiable as Implemented Inside December Builds

These slots are concrete, already running or tightly scoped, and have unambiguous pass/fail math:

T1 downstream tables, per-game margin sigma head vs. global sigma, and T2 240/265/290 minutes allocator (running tonight, Dec 2–4): Verifiable via trunk contract validator + out-of-time log-loss/slope.

Empirical-Bayes mean shrinkage (priors v2 mean + layoff-scaled variance -> Dec 7–8 assists/threes refits): Directly falsifiable against Item 2's exact failure (assists 0.29, threes 0.61 -> must land in [0.90, 1.10]).

NHL per-shot danger model & dangerous-chance aggregates (running tonight -> Dec 3 / Dec 6 saves gate): Directly falsifiable out-of-time vs. distance-only, vs. MoneyPuck xG, and on saves calibration.

WP Q4/clutch state-feature block (foul/bonus/possession, running tonight -> Dec 10–11 canary): Clean binary out-of-time log-loss ablation on one slice.

Defensive matchups (MOD-03e, Dec 5–8) and NBA shrunk copula (Dec 5–8): Verifiable inside MOD-03e provided each gets a standalone M0 vs. M1 holdout ablation (not bundled silently together!).

Regulation-only fitting discipline (NHL + NBA game lines): Fast, falsifiable ablation (regulation-only vs. full-game on T1 margin distribution).

B. At High Risk of Being "Scheduled Forever" Without a Test That Can Fail — The 5 Weakest Slots

Weakest Slot #1 — Tonight's Second Dig of 11 Mostly-NFL Repos (STOP OUTRIGHT): NFL has zero Month 1 live launch slot (Dec 14). Running an 11-repo NFL dig while the primary code hand is quota-exhausted (~Dec 3) and Dec 2–4 trunks are building is pure distraction. Kill the second dig immediately.

Weakest Slot #2 — Cross-Sport Mirroring Mandate (Copula -> NHL Combos): On Nov 30, NHL props produced 0 candidates and 0 saves/SOG audit rows due to broken panel coverage. Slotting an NHL combo copula when you do not even have a verified, liquid NHL combo market surface means there is no live/CLV test that can fail—only offline vanity plots. Cut from December.

Weakest Slot #3 — Rink-Bias Correction -> NBA Scorekeeper-Bias Diagnostic: Rink shot-counting bias in NHL is a first-order saves covariate (±2–3 SOG/arena). NBA arena scorekeeper bias on assists/blocks/steals is a small second-order effect slotted as a "diagnostic" inside an overcrowded Dec 7–11 sprint—virtually guaranteed to stay a chart without a falsifiable holdout kill bar. Defer NBA scorekeeper bias to post-Dec 14; keep NHL rink bias.

Weakest Slot #4 — Player-State -> Goalie State: Bolted onto the Dec 3–6 saves sprint alongside the danger aggregates and -7.1pp intercept fix, goalie state will either be bundled without an isolated ablation (hiding whether it helped or hurt) or continually kicked down the road past Dec 6.

Weakest Slot #5 — Any Adopted Method Slotted Into the Dec 9–11 Five-Market Greenfield Pileup (CBB game lines, NHL game lines/points, steals, blocks, NHL blocked shots) & Unenforced < s Standing Rule: Five greenfield builds in 72 hours alongside the live Dec 10–11 in-play canary leaves < 4 hours per market—too little time to run real ablations or kill anything. Likewise, the standing < s cross-season rule will silently erode under Dec 12 crunch unless enforced by an automated CI assertion (assert max(train_season) < score_season) inside every training script.

Mandatory Honesty Gate for Dec 12: Freeze active December adoptions to the 6 verifiable items in Section A. Require a single machine-generated method_kill_ledger.json for the Dec 12 audit where every adopted method must print {slot, baseline_LL, treatment_LL, paired_SE, slope_before, slope_after, verdict}—any method missing a recorded paired test is automatically marked UNVERIFIED / BARRED FROM DEC 13 PROMOTION.

4. Q4 — Ranking of Open High-End Candidates by Expected Value per Build-Day

Ranked strictly by E[Month 1–2 Net Dollar Edge] / Build-Day given Kalshi/Polymarket US/recreational liquidity, remaining build cost, and probability of clearing a >= 2 sigma out-of-time bar:

Rank 1 — WP State Features (foul/bonus/possession, Q4/clutch): 0.25–0.5 days (running tonight). NBA In-Play Game Winner (Highest live liquidity; 8/8 Kalshi/PMUS match; $10/entry Dec 10–11 canary). Highest EV/day by far. Bonus + possession in Q4/clutch causes deterministic 2c–6c true WP jumps that simple score-clock models and slow books systematically misprice. Virtually zero small-sample overfitting risk, already running tonight, directly feeds the highest-cap live lane.

Rank 2 — Shrunk Copula for Combos (MOD-03e, layered over shared T2 minutes draws): ~1.0 day (inside Dec 5–8 MC). NBA PRA/PR/PA/RA Combos (High rec P&L + prop volume). Strong structural edge per day. Rides inside the 4,000-draw MC already scheduled Dec 5–8. Driving PTS/REB/AST from a shared T2 minutes draw plus a position-archetype shrunk residual copula captures joint exposure & usage correlation that independent/linear pricing misses—while preventing Item 2 variance blowup.

Rank 3 — NHL Danger Aggregates (per-shot xG / HD chances -> Goals & Saves): 0.5–1.0 day (running tonight). NHL Goals & Saves (Dec 6 saves gate; caveat: unverified Kalshi liquidity). Real physics, discounted by market viability and intercept math. Critical warning: Adding zero-mean danger covariates will not fix a -7.1pp overall intercept bias in saves—audit target definition (OT/shootout saves, empty-net pulls, opponent shot volume offset, rink bias) separately tonight rather than expecting danger features to cure a level shift. Ranked #3 only because NHL saves had 0 Kalshi audit rows on Nov 30.

Rank 4 — Defensive Matchups (2017–2025 who-guarded-whom, MOD-03e): 1.5–2.0 days (date-offset QA, Ridge + W_hat). NBA Points (Massive market, high efficiency). High market size, modest net lift per build-day. Modern NBA switching and pregame W_hat assignment uncertainty dilute defender suppression by 40–60% after T1 team defense + T2 minutes + T3 usage are conditioned. High cost to guard against 76% date-offset joins and between-row variance inflation. Worth running the strict Q2 test in MOD-03e, but expect incremental lift mainly on >= 28-min high-usage starters.

Rank 5 — Goalie State for Saves (workload / B2B / rolling GSAA): 1.0–1.5 days. NHL Saves (Thin Kalshi surface, Dec 6 gate). Lowest EV/day — DEFER PAST Dec 14. Goalie SV% has the lowest signal-to-noise ratio in pro sports, and total goalie saves is ~85% driven by opponent shot volume (T5), score-state, empty-net pulls, and rink scorekeeper bias vs. only ~15% goalie SV% state. Chasing noisy goalie form on an unverified Kalshi surface is a clear negative-EV use of December build days.

Where the Next Real Quant Gain Actually Lives

Do not mistake feature count for quant edge. Your next two largest real dollar-EV gains are:

1. Finishing the Item 2 Between-Row Mean Shrinkage (priors v2 + T1/T2/T3 Conservation): Moving calibration slopes from 0.29 (assists) and 0.61 (threes) into [0.92, 1.05] eliminates phantom +5c tail edges where fractional Kelly currently bleeds log-growth. That single structural fix is worth 5x–10x more Month 1–2 P&L than any matchup, tracking, or goalie-state covariate.

2. Pre-Tip Injury / Lineup-Scratch Latency into T2 + T3 (After the Core Trunks Close): Once T1–T3 + priors v2 are calibrated (slope ~0.95–1.05), the highest-alpha quant edge left on Kalshi, Polymarket US, and recreational prop books is speed of structural repricing—ingesting late injury scratches and starting-lineup confirmations 15–60 minutes pre-tip and re-running T2 minutes + T3 usage reallocation inside < 30 seconds to hit stale alt-ladders and prop lines before retail markets re-anchor. Every 10 minutes of injury-repricing speed beats a 0.001 log-loss historical covariate.

5. Ordered Next-Steps List (Effective Immediately)

1. Tonight (Dec 2): STOP the 11-repo mostly-NFL dig immediately. Cut NHL combo copula, NBA scorekeeper-bias diagnostic, and goalie state for saves from the Dec 2–13 calendar.

2. Tonight (Dec 2): Keep the DIG-01 tracking kill closed; let the running T1/T2/priors v2/WP Q4 state/margin sigma and NHL danger builds finish out-of-time grading.

3. Dec 2 Daytime (NHL -7.1pp Saves Intercept Root-Cause Check): Do not rely on NHL danger covariates alone to explain a -7.1pp intercept bias—audit T5 saves target definition (empty-net pulls, OT/shootout inclusion, arena shot bias, opponent shot volume mean) before the Dec 3 saves offset build.

4. Dec 3: Execute the Frozen Trunk Contract Validator (trunk_contract_check.py) on T1–T4 (verifying 240/265/290 sums, T1 conservation, < s programmatic CI check, and zero contamination from the 430 over-populated on-court games and 76% 1-day box-score date offset).

5. Dec 5–8 (MOD-03e): Run standalone paired holdout ablations (M0 vs. M1) for (a) shrunk combo copula and (b) Q2 defensive-matchups design, logging exact results to method_kill_ledger.json under the 4-part kill bar.

6. Dec 5: Run the 15-minute Kalshi/Polymarket US liquidity audit on the Dec 9–11 greenfield list (CBB, NHL lines/points, steals, blocks, NHL blocked shots) and cut any surface without executable depth (spread <= 4c, depth >= $10, K >= 4) to protect Dec 10–11 in-play execution and Dec 14 Month 1 launch.
