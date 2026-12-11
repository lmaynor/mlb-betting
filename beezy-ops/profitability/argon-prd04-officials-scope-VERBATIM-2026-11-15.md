# Argon ruling VERBATIM: PRD-04 officials market scope and score threshold
# Ruling ID: RUL-20261115-prd04-officials-scope
# Consulted: Nov 15, 2026 (chat https://gemini.google.com/app/d99ce3f62c72a415, notebook "Beezy fyi")
# Packet: ~/workspace/beezy/argon-packets/prd-04-officials-scope-2026-11-15.md
# Saved verbatim before any summary, per the reviewer-consultation rule.

1. Configuration (Market Variant & Beezy Score Floor)

Ruling: Remove PROPS_SIGNAL_ALLOWLIST as a gate (Fully Open Market List among served production boards) and set the Daily Card score floor to BEEZY_SCORE_FLOOR = 45.

Binding Variant Definition (OPEN_SERVED_MARKETS): Remove per-stat allowlist filtering in ev/model_picks.py (qualifies()), retaining existing upstream serving gates (excluding unserved/legacy NFL rows) and core consensus/confluence preconditions (confluence == True, n_books >= 4, 0.030 <= market_ev <= 0.100, 0.025 <= blend_ev <= 0.100, sharp_agrees is not False, mins_to_start >= 30).

Binding Replay Numbers (Nov 8–14, 2026, 14,303 board rows):

At Score >= 45, the fully open list and the fitted-blend-plus-saves variant produce the exact same 14 final-state officials/week (2.0/day final state; 2.33x the current 6/week final-state baseline), admitting 0 unvalidated (c = 0) rows.

Why Score 40 is rejected: On the open list, Score 40 balloons to 42 final-state plays/week (7.0x current final state) and admits 10 unvalidated c = 0 rows in the 40–44 band (NHL points 4, NHL assists 3, NBA pr 1, NFL 2) where p_blend == p_market and the model adds zero signal. Even on the fitted-blend-plus-saves variant, 32 final-state plays/week projects to ~70–130+ intraday first-sightings/week at historical intraday-to-final ratios (26 / 6 = 4.33x), flooding the public graded ledger.

Why Score 50 is rejected: At 6 final-state plays/week, half the card (3 of 6) collapses into a single stat (NBA assists), cutting off volume from NHL sog (5 plays at Score 45 vs. 2 at Score 50), which is the strongest final-state producer and the only market that beat Pinnacle closing log-loss in the full search program (0.6806 vs. 0.6823, n = 16,267; soft-layer blend ROI +5.1% [+0.2, +10.0] at the 3–12pp gate).

Automatic Fallback Guardrail: If unvalidated c = 0 markets ever exceed 2 locked plays/week in live production at Score >= 45, enforce c > 0 or (sport == "nhl" and stat == "saves") as the minimum signal floor.

2. NBA Assists

Ruling: Admit NBA assists (c = 0.18, t = +7.65 across 210,886 NBA props) to the Daily Card, subject to four binding injury-freshness, liquidity, and concentration guardrails.

Why It Re-Enters: The Nov 11 trim was driven by broken prose minutes projections, and prior forward audits (-18.8% ROI on n = 133) occurred before official injury-report capture went live. With the prose minutes model killed and 15-minute official NBA injury reports banked in production, the underlying c = 0.18 (t = +7.65) signal is no longer contaminated by synthetic minutes hallucinations.

Binding Extra Conditions for sport == "nba" and stat == "assists":

Injury-Report Freshness & Clean-Status Gate: Official NBA injury report snapshot age <= 60 minutes at evaluation time, with zero unresolved Questionable, Doubtful, or GTD designations on either the target player or any active teammate averaging >= 24.0 MPG or >= 20.0% USG (because assists depend multiplicatively on both the passer's minutes and active finishers' shot-making efficiency).

Hard Pre-Tip Lock Cutoff: Strict mins_to_start >= 30 (never admit an intraday first-sighting inside T-30m before tip).

Tighter Consensus & Dispersion Floor: Require n_books >= 5 (vs. 4 global minimum) and cross-book implied-probability dispersion disp <= 0.04 (vs. 0.06 global ceiling) so assists only locks after liquid market consensus has absorbed lineup updates.

Slate Concentration Cap: max_officials_per_slate = 2 for nba:assists (on top of max 1 per player, max 2 per game dedupe), preventing one stat from accounting for 50% of the card as seen in the Score 50 replay (3 of 6).

3. Longshots and the EV Caps

Ruling: No carve-out lane. Keep MAX_MARKET_EV = 0.10 (10.0%) and MAX_BLEND_EV = 0.10 (10.0%) absolute on the Daily Card, and add an explicit bet-side odds ceiling of MAX_OFFICIAL_AMERICAN_ODDS = +500 (decimal 6.00, implied probability >= 16.67%).

Judgment Against This Week's Evidence:

All 10 of 10 rows in the 14,303-row replay carrying bet-side odds >= +2000 (9 NHL goals o0.5 on defensemen, 1 NFL anytime TD) failed confluence (0/10) and scored 0, with claimed market EVs spanning -0.3% to +87.4% from thin books and model disagreement. Zero rows pass even with the allowlist disabled and the score floor set to 0.

Luc's 2% fair at +20000 (+302% market EV) illustrates why the cap must hold: proportional de-vig inflates tail probabilities under favorite-longshot bias, 12%+ claimed edges historically hit at only 49.9% (n = 2,474) due to stale/thin lines, one-sided milestone markets like anytime_td have 0.0% two-sided quotes (n = 27,170), and our dedicated RES-06 bake-off already rejected promoting a tail lane.

Extreme-odds outliers (> +500 or market_ev > 10%) belong exclusively in the ungraded Scanner (Market Outliers / Alt Ladders) as raw payout comparisons, never on a 1u flat-graded public card where 2%–5% hit rates introduce multi-month variance ruin.

4. NHL Goalie Saves

Ruling: Keep NHL saves (c = +0.75, t = +7.27, paired closing log-loss 0.6879 vs. 0.6920) as an intraday first-sighting Daily Card product—do not drop it and do not require final-board survival.

Why Disappearance by Final Board Is Expected Signal, Not Defect: NHL saves officials fire intraday when morning-skate starter confirmations drop and soft books lag; by final pre-game state, sharp and retail books have moved to close the discrepancy (0 final-state survivors across every threshold in the replay). Requiring final-board survival would discard positive-CLV captures before puck drop.

Binding Conditions for Intraday nhl:saves Locks:

Confirmed-Starter Gate: Require explicit Confirmed starter status (reject Projected/Expected or any illness/scratch flag) prior to intraday lock.

Consensus Depth & Dispersion: Require n_books >= 4 two-sided quotes and disp <= 0.05 at first sighting so single-book openers cannot trigger premature locks.

Intraday Lock Window & CLV Audit: Lock via the hourly job at Beezy Score >= 45, 0.030 <= market_ev <= 0.100, 0.025 <= blend_ev <= 0.100, and mins_to_start >= 30, while logging the final T-15m pre-drop consensus price on every locked play to verify sustained positive closing line value (CLV >= +1.0%).

5. Rollout

Ruling: Require a mandatory 7-day (168-hour, one full NBA/NHL/NFL weekly cycle) parallel shadow week before switching the live public Daily Card (PRD-04).

Why Shadow Is Mandatory: The replay measured final board state (14 officials/week at Score 45), whereas production locks at intraday first sighting (where today's 6 final-state plays expand 4.33x to ~26 logged plays/week). Because intraday first-sighting firing rates and live injury-report latency for newly admitted NBA assists and NHL sog were not exercised in the final-board replay, a 7-day shadow run is required to bound live card volume and CLV without risking the public ledger.

Pre-Registered Shadow Week Pass Bars (all 4 must hold over n = 7 consecutive days):

Weekly & Daily Volume Bounds: Total intraday shadow officials in [18, 45] plays/week (2.6 to 6.4 plays/day average), with <= 10 locked officials on any single calendar day.

Unvalidated Market Leakage: 0 locked plays (or <= 5.0% of total shadow volume) originating from c = 0 markets.

Closing Line Value (CLV): Mean de-vigged CLV vs. final pre-game consensus >= +1.0% (+100 bps) across all settled shadow plays (n >= 20 minimum), with neither NBA assists nor NHL sog posting a negative cohort mean CLV (>= 0.0%).

Operational & Lineup Integrity: 0 locks on players/goalies already ruled Out on official reports prior to lock timestamp, and 0 breaches of mins_to_start >= 30, MAX_MARKET_EV = 0.10, MAX_BLEND_EV = 0.10, or MAX_OFFICIAL_AMERICAN_ODDS = +500.

Cutover Rule on Day 8: Promote PRD-04 live immediately if all 4 bars pass. If Bar 1 exceeds 45 plays/week while Bars 2–4 pass, step BEEZY_SCORE_FLOOR from 45 to 48 at cutover without a second shadow week; if NBA assists fails Bar 3 or Bar 4 in isolation, ship PRD-04 at Score >= 45 with nba:assists held out until its injury-freshness check is patched.
