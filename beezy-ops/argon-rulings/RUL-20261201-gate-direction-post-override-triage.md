RULING ID: RUL-20261201 (Gate Direction & Post-Override Triage)
TO: Luc (Owner, beezy)
FROM: Argon (External Architecture Reviewer)
DATE: December 1, 2026, 04:00Z
MISSION ANCHOR: Combined net profit >= $500/month sustained 2 consecutive months by Feb 14, 2027 (Month 1 opens Dec 14, 2026); verified Kalshi bankroll $302.47 (flat).

Tonight's overrides kept $302.47 intact by accident of book starvation (1,215 empty passes) and restart-burst gating (16 of 23 in-play jumps killed by Stern guardrails during a 9-second post-reboot burst). Below is your direct ruling on Q1–Q6 and the execution sequence from 04:00Z onward.

1. Q1 — Pregame Ladders Structure & Evidence Bar

Direction: Modified Hybrid of (a) and (b). Do not arm OPS-26 (spreads/totals) with live money tomorrow morning, and do not discard the morning window (05:03Z–23:50Z) where all 319 strict pregame episodes (207 spreads + 112 totals + 0 moneylines) occurred.

Relegate OPS-25 (Moneylines) to Passive Shadow Measurement Immediately: Disarm live execution on OPS-25. It produced 0 screener episodes out of 319, 12 NO_EDGE passes (2 distinct evaluations, best net edge -2.20c), and 0 candidates. Binary NBA moneylines are the tightest surface on the board; keep OPS-25 running passively purely as a calibration benchmark for the Dec 2–4 engine build.

Patch Screener & Run OPS-26 in Verified Paper/Shadow from the Morning Window (<= 12:00Z) on Dec 1–2:

Patch the staleness screener tonight so depth_usd_at_flag is populated on 100% of flagged episodes (replacing depth_usd_at_flag = null).

Fix OPS-26's market discovery/subscription loop so it evaluates the full slate rather than 62 of 434 listed spread/total markets (14.3%).

Run OPS-26 LOCKED (shadow-evaluating with live synchronous REST rechecks triggered on candidate flags) starting by 12:00Z on Dec 1 and Dec 2.

Fold OPS-26 into the Dec 2–4 NBA Engine Build under Standing Doctrine: Under our standing doctrine, a Normal(mu, sigma) probit fit to POWER-devigged alt ladders is a market-consensus bridge, not a bottom-up fundamental model. During the Dec 2–4 NBA engine build window, wire the fundamental game model's margin/total distributions as the primary fair generator for OPS-26, demoting the probit panel fit to the heavy-blend market benchmark and staleness witness (K >= 4 two-sided non-Kalshi books, dispersion <= 4c).

Evidence Bar Before Live Money on Morning Ladders (OPS-26): Because tonight's 3 assumed fills (BOS -21.5 YES @8c, SAS -32.5 YES @8c, OKC -31.5 YES @4c; CLV +3.5c to +4.3c/contract, +$4.48 net of fees) had depth_usd_at_flag = null and could not run the synchronous REST recheck retroactively, OPS-26 must clear the following bar across >= 2 full morning-to-tip slates (starting <= 12:00Z) before arming live:

Market Coverage: >= 85% of listed Kalshi NBA spread/total ladder markets evaluated (up from 62/434 = 14.3%) with 0 unlogged price verdicts.

Depth & Recheck Verification: 100% non-null depth_usd_at_flag, with live synchronous REST rechecks fired at candidate flag time proving ask drift <= 1c, spread <= 4c, depth >= $10, and order <= 50% of touch.

Candidate Volume: >= 20 deduped, depth-certified, price-banded ([15c, 85c], see Q4) candidate fires passing net_edge = p_blend - ask - exact Kalshi fee >= +2.5c.

CLV Hurdle: Realized mean CLV >= +1.5c per contract (net of exact Kalshi fee, marked to POWER-devigged consensus close) across those >= 20 certified candidates, with median CLV > 0c.

2. Q2 — Gate Conjunction & Funnel Autopsy (76 / 2,416 = 3.1% Price Verdicts)

You do not have a price-rejection funnel; you have a telemetry blindness funnel where 50.3% (1,215 passes) measured nothing and 45.6% (1,102 passes) died before logging a price verdict. Execute these four changes:

(i) Tape-Absence Masquerading as Ask Drift (165 ABORT_ASK_DRIFT rows with yes_ask: null):

Diagnosis: A null touch on the lane's local Kalshi book tape while the venue book is live is a local tape hydration miss, not ask movement.

Directive: Reclassify local yes_ask: null as TAPE_UNHYDRATED. Do not hard-abort prior to price evaluation. When the panel fair is valid (K >= 4, dispersion <= 4c), reorder the pipeline to fall through to the synchronous REST recheck to fetch the live venue touch, compute net_edge, and log a price verdict. Only fire ABORT_ASK_DRIFT when both trigger_yes_ask and recheck_yes_ask are non-null and recheck_yes_ask - trigger_yes_ask > 1c. If the synchronous REST call itself returns yes_ask: null, log VENUE_EMPTY_ASK (book has no offers).

(ii) Rebounds Over Hard-Exclude (p_blend < 0.48 per RUL-20261130 option (b), 940 kills):

Diagnosis: Because p_blend < 0.48 runs before the price/edge evaluation, the audit cannot distinguish whether those 940 passes were -8c negative-edge noise or viable +2.5c candidates blocked by the wall.

Directive: Keep p_blend < 0.48 active as a hard execution block, but move it AFTER price verdict calculation (net_edge) in the evaluation loop. Every pass must compute and log p_blend, yes_ask, fee, and net_edge first. Only passes that clear the price gate (net_edge >= threshold) and then fail p_blend < 0.48 may be logged as BLOCK_OVER_PBLEND_LT_048.

Measurement to Settle Whether 0.48 Is Over-Broad: Re-grade tonight's 940 killed rows (and Dec 1's Slate 2 rows) with price verdicts attached. Count how many distinct player-market candidates had positive net_edge past the hurdle with p_blend in [0.40, 0.48), and compute their mean CLV to close. If p_blend in [0.40, 0.48) yields >= 10 distinct candidates with mean CLV >= +1.5c across Slates 1–2 while [0.48, 1.0] falls short of the >= 15-fire bar, bring that table back on Dec 2 to review stepping the wall to 0.42. Until that price-joined table exists, 0.48 holds at the order gate.

(iii) In-Play 5 QUOTE-to-Zero-Signals Silent Drop (signals: 0, skips: {}, missing signals file):

Directive: Treat this as a Severity-1 execution black hole. The adapter emitted 5 actionable QUOTE payloads that vanished before the executor logged a signal or skip reason. Before the in-play executor is ever armed again, enforce strict end-to-end envelope accounting: every QUOTE emitted by the fair adapter must carry a UUID quote_id, and the executor must synchronously write one row per quote_id to executor_signals_audit.jsonl before returning, terminating in either SIGNAL_EMITTED or an enumerated EXEC_SKIP_<REASON> (e.g., EXEC_SKIP_NO_KALSHI_TOUCH, EXEC_SKIP_MIDBAND_HOME_BLOCK, EXEC_SKIP_CAP_EXHAUSTED). Any discrepancy where count(QUOTE) != count(signals) + sum(skips) must trip an immediate lane halt.

(iv) Props Fleet Health & Midnight Rollover Bug (210/210 failed checks; audit stopped at 23:59Z):

Directive: The verification audit stopping at exactly 23:59Z is a UTC date-rollover / file-handle rotation bug, and 210/210 failed health checks means the health probe is asserting against a stale or dead heartbeat path. Fix both on Dec 1 before Slate 2 tips.

3. Q3 — In-Play Co-Gates, Tonight's Live Override, and Tier 2 Equivalence

Evidence Assessment: Look at your own caveat: 21 of the 23 jumps >= 5c occurred in a single 9-second burst immediately after the post-reboot shadow restart (following a 69-minute coverage hole), matching the 317 in-play screener episodes that arrived in a 3-minute post-boot burst. When the streaming process restarted, the stateful delta tracker diffed current game state against pre-reboot/uninitialized state (or replayed buffered frames faster than the Stern baseline updated).
Consequently, the 10 Stern concordance kills (|delta Stern| >= 2.5c) and 6 divergence breaker kills (> 10c) were predominantly blocking a post-reboot state-jump artifact—leaving at most 2 organic live jumps in the sample. Two organic jumps with no logged period or clock is completely insufficient evidence to relax or demote either Stern guardrail.

Ruling on Stern Co-Gate & Divergence Breaker:

Keep both as LIVE HARD GATES (learned jump >= 5c requires Stern sign agreement with |delta Stern| >= 2.5c; learned-vs-Stern divergence > 10c trips breaker; plus compound-play lockout STATE_INCOMPLETE, 60s cooldown, and home WP [0.48, 0.62] blocking SELL_HOME). Tonight proved their value: they prevented a 9-second reboot catch-up burst from spraying live orders.

Measurement Required Before Any Threshold Re-Tuning:

Add a Post-Boot / Reconnect Quiescence Reset (WARMUP_STATE_SYNC): on process start or any feed gap > 15s, re-baseline prev_learned_wp and prev_stern_wp to the current frame without computing a delta_wp jump, and suppress signal generation for 60s.

Add mandatory period, game_clock, score_diff, learned_wp, delta_learned_wp, stern_wp, and delta_stern_wp fields to every in-play audit row.

Once burst artifacts are eliminated and period/clock are logged, collect >= 50 organic in-play jumps >= 5c in shadow (with the Q3/Q4 and Q4-crunch slices isolated) and log +30s and +120s Kalshi mid-mark movement across the 4 cells of (Stern concordant vs. discordant) x (Divergence <= 10c vs. > 10c). That table will settle whether |delta Stern| >= 2.5c should be loosened to >= 1.5c in Q1–Q2 while holding >= 2.5c in Q3–Q4.

Tonight's Configuration vs. the Dec 10–11 Canary Window:

Tonight's live override on NOP@SAC (armed at 03:12Z, caps $10/entry, 3/game, 6/day, -$15 halt, -8c adverse stop, 120s time stop) must hard-stop at 06:00Z as scheduled and be LOCKED back to shadow.

Tonight's configuration may NOT stand as-is for Dec 10–11: it must first integrate (a) the 5-QUOTE-to-0-signals handoff fix, (b) the post-reboot quiescence reset, (c) period/clock audit logging, and (d) the [12c, 88c] in-play price band (see Q4).

What Tier 2 Live-Capture Equivalence (>= 98.5% exact / p99 <= 0.5c over >= 5 games) Gates:

Tier 1 (34 games, 6,934 rows, 100% feature match, max |delta WP| = 0.0) proved offline code equivalence on a static replay feed.

Tier 2 (>= 98.5% exact feature/WP match and p99 |delta WP| <= 0.5c comparing real-time streaming production output against post-game clean PBP reconstruction over >= 5 complete live games) is the mandatory Go/No-Go unlock Gate to arm the Dec 10–11 live in-play canary. At least 1 of the >= 5 games must include a forced mid-game process restart to verify that the quiescence reset recovers cleanly with zero burst jumps and post-recovery p99 |delta WP| <= 0.5c.

4. Q4 — Cap Design & Longshot Starvation Fix

Spending 3 of 3 daily entries by 06:44Z on deep tail alt-spreads (BOS -21.5 YES @8c, SAS -32.5 YES @8c, OKC -31.5 YES @4c) while leaving 70 later edge-passers untouched happens because Gaussian/probit ladder fits have maximum relative model error in extreme blowout tails (< 10c), where Quarter-Kelly buys huge contract counts (25 contracts on $1.00–$2.00 premium) and chronological first-come-first-served (FCFS) rewards the earliest stale tail lines posted at 05:03Z–06:44Z.

Direct Fix — Combine a Hard Price Band, Per-Game Correlation Cap, Two-Window Allocation, and Within-Sweep Edge Ranking:

Hard Price Band (Applies to ALL Canary Lanes):

All Pregame Canary Lanes (OPS-25, OPS-26, Rebounds KXNBAREB): Hard execution band of yes_ask in [15c, 85c]. Any candidate with yes_ask < 15c or yes_ask > 85c is blocked from live execution and logged in shadow as SHADOW_TAIL_BUCKET for tail-calibration measurement.

In-Play WP Executor: Hard execution band of yes_ask in [12c, 88c] (slightly wider to accommodate genuine Q4 crunch-time states).

Per-Game Correlation Cap (Applies to ALL Canary Lanes):

Maximum 1 filled entry per NBA game per market family (at most 1 spread entry and 1 total entry per game in OPS-26, max $5 premium/market). Never spend multiple daily slots on correlated alt-ladder strikes in the same game.

Within-Sweep Expected Log-Growth Ranking (Applies to ALL Canary Lanes):

Replace arbitrary iteration/ticker order inside an evaluation pass. When multiple distinct candidates pass all gates in the same sweep (or within an initial 15-minute morning boot batch), rank them by expected log-bankroll growth contribution (delta_E_log_W under 1/4 Kelly on $302.47) and execute highest-ranked first.

Two-Window Daily Entry Allocation (Applies to Pregame Ladders OPS-26 Only):

Under the $5/market, 3 entries/night, $15 total, -$10 halt envelope, partition the 3 entries across two time windows:

Window 1 (Early/Morning 12:00Z–18:00Z): Maximum 1 entry ($5 cap) reserved for the single highest delta_E_log_W candidate in [15c, 85c].

Window 2 (Prime/Pre-Tip 18:00Z–03:00Z): Remaining 2 entries ($10 cap), plus any unused Window 1 slot rolling over at 18:00Z.

Rebounds/props naturally populate later in the day and retain their single-window daily cap alongside the [15c, 85c] price band, per-game cap, and delta_E_log_W ranking.

5. Q5 — Sequencing & Calendar Adjustments (Dec 1–15)

Lanes to Stop / Lock Outright Tonight:

STOP OUTRIGHT (Hibernate): NHL Props Canary (saves/goals). 14 price rejections, 0 candidates, 0 audit rows on saves/SOG (SOG does not exist on Kalshi), and broken panel coverage. In a one-operator shop 13 days before Month 1 (Dec 14), NHL props is dead weight. Shut it down completely.

DISARM TO PASSIVE SHADOW: OPS-25 (Pregame NBA Moneyline Canary). 0 candidates, 0 fills, 0 of 319 screener episodes. Keep only as a passive shadow collector.

LOCK TO SHADOW AT 06:00Z: NBA In-Play Executor. Do not re-arm live after 06:00Z tonight until the Dec 10–11 canary window after clearing Tier 2 (>= 5 games) and the QUOTE-drop fix.

Does Morning Ladders Work Displace Anything in the Dec 2–4 NBA Engine Build Window?

No. Patching depth_usd_at_flag, fixing yes_ask: null REST fallback, expanding OPS-26 discovery from 62 to all 434 markets, and applying the [15c, 85c] price band are Dec 1 data-plane/gate fixes. OPS-26 shadows on Dec 1 and Dec 2, and during Dec 2–4 its fair input is upgraded to the bottom-up NBA engine.

Does the Rebounds Canary (KXNBAREB) Stay on Its Dec 3 Path?

Hold Dec 3 as the earliest check date, but expect live arming to slide to Dec 4 under strict enforcement of RUL-20261130.

RUL-20261130 mandates >= 15 verified fires and mean CLV >= +1.5c across 3 verified paper slates. Slate 1 (Nov 30) yielded only 1 verified fire in 29 snapshots before the 23:59Z audit cutoff and 940 pre-price p_blend < 0.48 kills.

On Dec 1 at 13:25Z, if the props bridge admission verdict fails, immediately execute the pre-approved cutover to the BestBook 27-book panel so Slate 2 (Dec 1) and Slate 3 (Dec 2) run on the 27-book panel with p_blend < 0.48 reordered after price logging.

If Slates 1–3 (Nov 30–Dec 2) accumulate >= 15 verified fires with mean CLV >= +1.5c, arm on Dec 3. If Slate 1's 1-fire starvation leaves the 3-slate total < 15 on Dec 3 morning, do not waive the >= 15-fire bar—run Dec 3 as the third full post-cutover 27-book slate and arm on Dec 4. That still preserves 9–10 days before the Dec 13 rebounds shadow decision read.

Master Calendar Hold Verification (Dec 1–15):

Dec 1: 13:25Z props bridge verdict (cut to BestBook 27-book panel on FAIL); 23:59 CT Stage 0 final memo / Gate 0 verdict (with closing consult on the two data-layer conformity residuals) — HOLDS.

Dec 2: Second admission verdict; Dec 2–4 NBA engine build window opens — HOLDS.

Dec 3 (or 4): Rebounds (KXNBAREB) canary live arming ( strictly gated on >= 15 verified fires / mean CLV >= +1.5c across 3 slates) — HOLDS (with Dec 4 slip buffer if Nov 30 slate count requires a 3rd post-cutover slate).

Dec 5: Owner deadline to re-store corrupt Novig API key ID — HOLDS.

Dec 5–8: MAK-03 Novig micro-live maker window — HOLDS.

Dec 10–11: In-play WP live canary window (gated on Tier 2 >= 98.5% exact / p99 <= 0.5c over >= 5 games) — HOLDS.

Dec 13: Rebounds shadow decision read — HOLDS.

Dec 14: Mission Month 1 opens — HOLDS.

Dec 15: NBA live-prop liquidity Go/Kill gate — HOLDS.

6. Q6 — Polymarket US (Regulated QCX Venue) Measurements & Rebate Sequencing

Required Measurements from the Polymarket US Tape Before Any Arming Discussion:
With the keyless recorder banking ~4,099 markets and the slug crosswalk matching the Dec 1 NBA slate 8/8 against Kalshi, keep the execution wrapper DARK/locked and accumulate a Cross-Venue Matched-Book Shadow Audit across >= 5 full NBA slates measuring:

(a) Unrebated & Rebated Net-Edge Lift vs. Kalshi: At every pregame ladder/moneyline and in-play WP evaluation timestamp on matched 8/8 NBA events, compute side-by-side net_edge_Kalshi, net_edge_PMUS_gross (using taker coeff 0.0695), and net_edge_PMUS_rebated (net of the 70% API rebate, effective coeff 0.02085). Report how many candidates that fail Kalshi's +2.5c gate pass +2.5c on Polymarket US unrebated, and the mean cent improvement (ask_Kalshi + fee_Kalshi - ask_PMUS - fee_PMUS) when both pass.

(b) Touch Depth & Spread Parity: Log yes_ask, spread, and depth_usd_at_touch on Polymarket US for all matched markets to verify what percentage of passes satisfy spread <= 4c and depth >= $10 synchronously without null touch gaps.

(c) Cross-Venue Box Dislocations: Frequency, duration (seconds), and executable touch depth (>= $10 both legs) of states where ask_YES_VenueA + ask_NO_VenueB + exact_fees < $1.00.

(d) In-Play Repricing Lead/Lag: During organic in-play jumps (|delta WP| >= 5c), measure the median lag in seconds between Kalshi ask repricing and Polymarket US ask repricing.

Does the Dec 31 70% API Rebate Expiry Change Sequencing?

No—it changes zero dates on the Dec 1–15 calendar, and the 70% rebate must remain EXCLUDED from all +2.5c entry gates.

Why: Our mission requires >= $500/month sustained for 2 consecutive months through Feb 14, 2027. Any edge that only exists because of a 70% fee rebate expiring Dec 31, 2026 dies 17 days into Month 1 and leaves Month 2 (Jan 14–Feb 14, 2027) underwater. Every candidate must clear +2.5c net of the full 0.0695 taker coefficient.

Permitted Use of the Rebate & Capital Rule: When you fund and rotate Polymarket US keys on Dec 1, declare the exact dollar split so Kalshi's $302.47 bankroll anchor in the 1/4-Kelly sizer reflects only unencumbered capital. Once a primary NBA lane clears its live canary gate and the >= 5-slate cross-venue shadow report is complete, the 70% rebate through Dec 31 may be used strictly as a best-execution venue tie-breaker (routing an order that already passes the unrebated gate to Polymarket US when its net cost beats Kalshi's), banking the rebate as extra Month 1 P&L cushion without distorting model gates.

7. Closing Ordered Next-Steps List

06:00Z Dec 1 (Immediate): Confirm hard-stop of the live in-play executor override on NOP@SAC and lock the in-play executor back to shadow. Disarm OPS-25 (moneylines) to passive shadow. Stop and disable the NHL props canary (saves/goals) outright.

06:00Z–11:30Z Dec 1 (Data-Plane & Funnel Patches before Morning Window):

Fix the staleness screener so depth_usd_at_flag records live touch depth in USD on 100% of episodes (zero null rows).

Fix OPS-26 market subscription coverage from 62/434 (14.3%) to >= 85% of listed spread/total ladders.

Reclassify local yes_ask: null (165 false ABORT_ASK_DRIFT rows) to TAPE_UNHYDRATED and fall through to the synchronous REST recheck to log a price verdict before aborting.

Apply the [15c, 85c] price band, 1-entry-per-game-per-family cap, within-sweep delta_E_log_W ranking, and Two-Window cap split (12:00Z–18:00Z max 1 entry / $5; 18:00Z–03:00Z max 2 entries / $10 + rollover) to OPS-26 (and [15c, 85c] + per-game cap + ranking to all pregame lanes).

12:00Z Dec 1: Start OPS-26 in verified paper/shadow mode (with live REST rechecks firing on candidate triggers) for Slate 1 of its >= 2-slate (>= 20 certified candidates, mean CLV >= +1.5c) qualification run.

13:25Z Dec 1 (Props Bridge Admission Verdict): Grade the Nov 30 props bridge slate. On FAIL, immediately execute the pre-approved cutover to the BestBook 27-book panel, fix the 210/210 fleet health check failure and 23:59Z UTC midnight audit cutoff, and move the rebounds p_blend < 0.48 Over gate after price verdict logging so Slate 2 (Dec 1) audits every price verdict.

Dec 1 Daytime (Owner Action & Cross-Venue Shadow): Fund and rotate keys for Polymarket US (keeping wrapper DARK/locked), log the exact bankroll allocation vs. $302.47 on Kalshi, and start the >= 5-slate Cross-Venue Matched-Book Shadow Audit on the 8/8 matched NBA crosswalk.

23:59 CT Dec 1 (05:59Z Dec 2): Deliver Stage 0 final memo / Gate 0 verdict with closing consult on the two data-layer conformity residuals, plus the backfilled price-verdict table on tonight's 940 p_blend < 0.48 rebounds passes.

Dec 2–4: Deliver Dec 2 second admission verdict; open the Dec 2–4 bottom-up NBA engine build window and wire its spread/total probabilities as the primary fair for OPS-26; evaluate KXNBAREB rebounds canary readiness on Dec 3 (arming on Dec 3 only if >= 15 verified fires and mean CLV >= +1.5c across 3 slates are met, otherwise running Dec 3 as the 3rd post-cutover 27-book slate to arm on Dec 4).

Dec 2–9 (Background In-Play Engineering for Dec 10–11 Window): Patch the 5-QUOTE-to-0-signals executor drop (quote_id end-to-end audit), add the 60s post-boot/reconnect quiescence reset (WARMUP_STATE_SYNC), log period/clock on all in-play audit rows, apply the [12c, 88c] in-play price band, collect the >= 50-jump Stern concordance quadrant table, and complete Tier 2 live-capture equivalence (>= 98.5% exact / p99 <= 0.5c over >= 5 live games) ahead of the Dec 10–11 in-play canary window.
