# RUL-20261130-prop-taking-architecture

Source: Gemini web app, chat "NFL In-Play Trading Desk Rules", Neon High, Nov 30, 2026 (consult ran 9:06-9:12 AM CT). Verbatim below, saved before any summary. Response 2 is the amended Q2 ruling issued after the owner's Kelly-sizing update was sent as a follow-up in the same conversation.

--- RESPONSE 1 (ORIGINAL RULING) — VERBATIM ---

NEON ARCHITECTURE RULING: PROP TAKING ARCHITECTURE & PRE-CANARY GATES (2026-11-30)

Q1. Target Architecture, Component Boundaries, and Verification Abort Rules

Verdict: CONFIRMED as the target architecture, with one boundary split: isolate the raw Model Service strictly from the Market-Blending and Sizing Gate so unblended calibration is never obscured.

Enforce four clean, one-way component boundaries:

Model Service (Stateless, Pure): Consumes fundamental and feature inputs; emits (market_key, p_model, model_version, feature_ts, lineup_injury_ts). Reads zero Kalshi order books and zero sizing state.

Verification Layer (Point-in-Time Gatekeeper): Runs synchronously at decision time against two independent live sources: (a) our own Kalshi tape/orderbook (sole authority for Kalshi price, spread, status, and depth) and (b) the BestBook normalized panel (sole authority for multi-book consensus fair and steam detection, using Power devig, excluding Kalshi, Downs' weights for REB/PTS and equal weights for AST/3PM).

Decision & Log-Growth Gate: Blends p_model with verified live p_panel (p_blend = w * p_model + (1 - w) * p_panel, heavily weighted to the panel with w ∈ [0.15, 0.30] until probability-only calibration is proven), computes exact Kalshi fee ceil(0.07 * C * P * (1 - P)) in cents, enforces the EV floor, and sizes via 0.25x fractional Kelly bounded by hard dollar and touch-depth caps.

Execution Layer: Submits IOC limit orders only at the verified ask (zero GTC resting buys on a taker desk), runs pre-entry and post-fill position reconciliation against /portfolio/positions, and writes an immutable audit log of the exact verification snapshot.

Point-in-Time Recheck: Mandatory Pass Conditions (Abort Trade on Any Failure)

Kalshi market status & window: Market must be open, zero active halt, and at least 5 minutes prior to tipoff (pregame) unless live starter/injury confirmation is explicitly verified.

Kalshi price drift: Verified live ask must be within ≤1.0c of the candidate signal ask (and still clear the EV floor below).

Kalshi spread: Bid-ask spread ≤4.0c (pregame and in-play). Abort if wider.

Kalshi depth (own tape only): Resting dollars at the exact ask level ≥$10.00 and order size ≤50% of resting touch depth (pregame); ≥$250 on both bid and ask and ≥5× order size (in-play). Minimum order size ≥10 contracts on Kalshi (or exact cent-rounded fee check clearing the EV floor) to prevent cent-rounding fee distortion.

BestBook panel health: At least K≥4 active two-sided non-Kalshi books (pregame) or K≥3 (in-play); two-way overround ≤7.5% (pregame) / ≤9.0% (in-play); cross-book interquartile dispersion ≤4.0c (pregame) / ≤5.0c (in-play).

Anti-stale-model & anti-steam abort:

Abort if |p_model − p_panel| > 12.0c (almost always an uningested injury, minutes scratch, or line-mapping mismatch, not alpha).

Abort if p_panel moved ≥2.0c against our side in the last 60 seconds (pregame injury/lineup news) or 10 seconds (in-play).

Net EV and consensus floor: Require p_blend - ask - exact_fee >= +2.5c (pregame) or +2.5c over round-trip friction (in-play). Until a family earns probability-only gating, also require p_panel >= ask + exact_fee (strictly prohibit buying above the live 27-book consensus).

Q2. What Blocks a Pregame Rebounds Canary Today & Parallel Sequencing

Verdict: BLOCKED TODAY on three concrete defects. A tightened parallel micro-canary MAY start on Dec 5 (ahead of the Dec 13 full shadow read) ONLY if all four gating conditions below clear; otherwise wait for Dec 13.

Three Hard Blockers Today (Nov 30):

Unadmitted same-day bridge (verdicts Dec 1 and Dec 2 at 13:25Z): Dropping from ~21 books (daily file) to 6 books (live crawl) carries high probability of missing the max |delta p| <= 0.001 bar. No live order may fire before the same-day input path passes admission.

Active 4 to 9 percentage point Over bias in the 0.20 to 0.45 band: The Nov 28 replay (13 of 13 fires Overs, -$68 on 11 graded) is a live calibration defect, not benign variance. Firing real money into a known 4c to 9c systematic overstatement violates basic desk risk discipline.

Zero post-verification-layer paper slates: BestBook was wired on Nov 29, after the Nov 28 replay. You have not yet observed a single slate where the live Verification Layer filters candidate fires.

Conditions to Run a Parallel Micro-Canary Starting Dec 5 (Ahead of Dec 13 Read):
Because the canary dollar risk is bounded and Month 1 begins Dec 14, parallel execution is justified ONLY if all four bars clear:

Bridge Admission: Both Dec 1 and Dec 2 (13:25Z) verdicts clear the pre-registered bar (identical evaluated set, max |delta p| <= 0.001; marginal <= 0.005 allowed only if zero trades flip across the EV threshold).

Mid-Band Over Bias Neutralized: Either (a) apply out-of-sample isotonic/Platt recalibration on 2022-23 through 2025-26 data bringing 0.20 to 0.45 Over ECE to ≤2.0c, OR (b) hard-exclude Overs with p_blend < 0.48 from the canary (allowing Overs only in [0.48, 0.80] and Unders in [0.20, 0.80]) while logging the excluded band in paper.

3 Clean Verified Paper Slates (Dec 2, Dec 3, Dec 4): Run with the BestBook Verification Layer active; require ≥15 verified paper fires, positive mean CLV vs. closing BestBook panel fair (≥+1.5c), and no single-side distortion (neither side exceeding 80% of fires unless verified by panel consensus).

Tightened Parallel Canary Caps (Dec 5 through Dec 12): Keep $10/market (capped at ≤50% of resting touch depth), tighten slate caps to 3 entries/slate, $30 stake/slate, -$15 daily halt, and a -$40 cumulative pre-Dec 13 canary halt. Unlock full $40/slate (and scaling toward touch capacity) only after the Dec 13 14-day read confirms positive net PnL and positive CLV.

OWNER DECISION REQUIRED (Dec 1 Contingency): If the 6-book BettingPros live crawl fails its 0.001 admission bar on Dec 1 at 13:25Z, approve an immediate swap of the bridge's live panel input from BettingPros (6 books) to BestBook (27 books) rather than spending days patching a 6-book scraper.

Q3. Admitting Additional Prop Families & Paper-Desk Design

Verdict: ZERO families beyond Rebounds may enter live execution today. DO NOT run a "verify-then-trade PAPER desk" driven by unvalidated Points, Assists, or Threes models; run a passive Verification Tape + Liquidity Recorder instead.

Running a paper trading desk off unproven models repeats the exact NFL VALUE failure (-57c/contract): it generates noisy negative PnL that teaches you nothing about whether a real fundamental model would work. Separate market-microstructure measurement (valid now) from model-driven paper trading (earned only after OOS backtest clearance).

What to run now toward the Dec 15 gate (zero unproven models): Run a passive recorder across Points, Rebounds, Assists, Threes, and PRA that logs Kalshi own-tape books paired with BestBook live consensus and cdn.nba.com event timestamps. This cleanly measures both the Dec 15 live liquidity gate (openness ≥65%, spread ≤4.0c, depth ≥$250, stale hit rate ≥15%) and whether pure pregame BestBook-vs-Kalshi mispricings exist.

Admission Gate for Any New Prop Family (Points, Assists, Threes, PRA):

Track A (Bottom-Up Fundamental Model, per Doctrine): Must be built on the newly validated 2022-23 through 2025-26 PBP v3 + shot-detail + matchup data (not legacy feature-starved datasets) and clear all four bars:

Walk-forward 2025-26 OOS backtest (≥150 bets): EV ≥+3.0% net of exact Kalshi fees, 95% CI lower bound >+1.0%.

Calibration: Max decile ECE ≤2.0c across all active probability bands (zero 4c to 9c band biases).

Standalone fundamental lift: Positive marginal log-loss/Brier improvement when blended with closing panel odds (proving the fundamental signal adds information rather than dragging the blend negative).

Verified shadow: 7 slates post-Verification Layer with mean CLV ≥+1.5c and net positive paper PnL.

Track B (Pure Market-Microstructure Screen, if separately authorized): Must be explicitly tagged MICROSTRUCTURE (zero fundamental model claims) and clear 10 slates, ≥50 distinct (game, player, prop) clusters, mean net CLV ≥+2.0c after exact Kalshi fees and cent rounding, and game-clustered 90% bootstrap lower bound >0.0c using Kalshi own-tape depth.

OWNER DECISION REQUIRED (Doctrine Classification on STACK+E): Because the standalone fundamental layer on Rebounds graded negative and STACK+E's surviving edge reads as market microstructure on top of BettingPros probabilities, explicitly ratify whether STACK+E is authorized to trade live in Month 1 as a verified market-microstructure exception (capped strictly by the live BestBook consensus floor p_panel >= ask + fee) while the true PBP-v3 bottom-up prop models are built cleanly in Phase 2 (Dec 16+).

Q4. Depth Semantics and Exact Verification Freshness Bounds

Verdict: Depth MUST be read strictly from our own Kalshi tape (100% permanent ban on BestBook size fields for gating or sizing). Enforce separate connection-freshness and quote-recency bounds because BestBook is change-only.

Because BestBook pushes change-only updates, a valid pregame prop line can legitimately remain unchanged for 15 minutes without being stale. Confusing "time since last price change" with "feed staleness" will reject clean pregame trades; confusing "feed alive" with "active market" will trade dead books.

Verification Dimension | Pregame Prop Bar | In-Play Prop Bar | Abort Action
Kalshi depth source | Own Kalshi tape / REST book ONLY | Own Kalshi WS tape ONLY | Hard ban on BestBook size
Kalshi quote age at submit | ≤3.0s tape age, plus synchronous REST book check (≤0.5s at submit) | ≤1.5s WS book state (WS heartbeat ≤2.0s) | Abort submit
BestBook connection freshness | Global WS heartbeat ≤5.0s; zero disconnects in prior 60s | Global WS heartbeat ≤3.0s; zero disconnects in prior 30s | Abort submit
BestBook market liveness | Snapshot-initialized + ≥4 active two-sided non-Kalshi books (unchanged line OK) | ≥3 active two-sided non-Kalshi books + ≥1 non-Kalshi update on that game within 30s (outside breaks) | Abort submit
Kalshi touch depth | ≥$10.00 at ask; order ≤50% of touch | ≥$250 on BOTH bid & ask; order ≤20% of touch | Abort or clip size (pregame min 10 cts)

Q5. Mission Fit, Highest-Value Next Build, and What to Stop/Demote

Verdict: The architecture serves the hurdle path, but pregame Rebounds alone cannot carry $500/month. The single highest-value next build after the Dec 2 to 4 game-line engine is shipping Novig Live Maker Quoting (MAK-03) off the BestBook panel fair on Dec 5 to 8.

Mission Hurdle Math (Month 1: Dec 14 to Jan 14):

Pregame KXNBAREB at canary caps ($40/slate at ~4% to 5% net EV) yields roughly $40 to $60/month; even scaled to full $526/slate capacity across thin $25 median touches, realistic net yield is $150 to $300/month before adverse-selection erosion. It is a solid supporting contributor, not a solo hurdle engine.

Single Highest-Value Next Build (Dec 5 to Dec 8, post-game-line build): Complete the Dec 4 to 6 MAK-01 Arm B (BestBook panel fair) merge read and promote MAK-03 (Novig live maker) into micro-live production by Dec 7 to 8. Zero Novig maker fees plus Maker Credits on liquid nightly NBA and NFL game lines offer the cleanest scalable path to $250 to $500+/month inside Month 1, and the execution code already passed dark review.

Zero-Delay Parallel Win (Today, Nov 30, ~0.5 day): If Gambly best-price routing into Luc's logged recreational flow is not yet live, wire it before Dec 2 starts (immediate hurdle dollars, zero shadow wait). Keep KXNBAREB moving with ~0.5 day of wiring (Verification Layer + 0.20-0.45 Over fix) since its dark order path is already built.

Stop or Demote Immediately to Protect Month 1:

STOP debugging the 6-book BettingPros live crawl if Dec 1 admission fails; cut over to BestBook's 27-book panel immediately.

STOP all modeling work on unproven prop families (Points, Assists, Threes, live prop simulation) until after the Dec 15 liquidity gate.

DEMOTE the BestBook mechanical taker-screener and spread-ladder mapping to passive nightly logging only (zero engineering hours before Dec 14; night-one evidence was -$962 across every leader class).

DEMOTE MAK-04 (ProphetX live quoting, 4 open blockers) past Dec 14 until Novig MAK-03 is live and net positive.

STOP iterating on the negative v0 standalone rebounds fundamental layer; defer rebuilt PBP-v3 bottom-up prop models cleanly to Phase 2 (Dec 16+).

OWNER DECISION REQUIRED (Hard Blocker for #1 Post-Dec 4 Build): Re-store the corrupt Novig key ID for MAK-03 on or before Dec 5. Every day past Dec 5 that key remains unfixed directly delays the highest-EV automated revenue engine for Month 1 (Dec 14 to Jan 14).

--- RESPONSE 2 (FOLLOW-UP ON OWNER KELLY-SIZING UPDATE) — VERBATIM ---

NEON AMENDED RULING: Q2 (PREGAME REBOUNDS CANARY BLOCKERS, SIZING & SEQUENCING) (2026-11-30)

Verdict: STILL BLOCKED TODAY (Nov 30). Switching sizing to 0.25x Kelly on the actual ~$302 Kalshi bankroll removes the need to manually tighten the standing order-path caps, and moves the earliest parallel canary start up to Dec 3 (after both bridge verdicts and 3 clean verified paper slates), ahead of the Dec 13 full shadow read.

1. Why Today's Three Blockers Do Not Change Under $302 Kelly

Quarter-Kelly on a real $302 bankroll fixes dollar exposure, not negative EV. Because binary Kelly scales linearly with apparent edge (p_blend - c), a 4c to 9c Over calibration bias still turns negative-EV Overs into positive stakes. All three blockers from Q2 remain binding before $1 of live money fires:

1. Bridge admission (Dec 1 and Dec 2 at 13:25Z): Both verdicts must pass (identical evaluated set, max |delta p| <= 0.001; marginal <= 0.005 only if zero candidate trades flip across the EV floor).

2. Mid-band Over bias neutralized: Before the first canary trade, either (a) apply OOS recalibration bringing 0.20 to 0.45 Over ECE to ≤2.0c, OR (b) hard-exclude Overs with p_blend < 0.48 from live routing (allowing Overs only in [0.48, 0.80] and Unders in [0.20, 0.80]) while logging the excluded band in paper.

3. Post-Verification paper proof: Complete 3 clean verified paper slates with the BestBook Verification Layer and the Over-band fix both active (Nov 30, Dec 1, Dec 2 if deployed before tonight's slate; otherwise Dec 1, Dec 2, Dec 3). Require ≥15 verified fires, mean CLV vs. closing BestBook panel ≥+1.5c, and no single-side distortion >80% unless backed by consensus.

2. Exact $302 Quarter-Kelly Sizing Mechanics & Ceiling Interactions

Define all-in contract cost c = ask + f(C, ask), where f is Kalshi's exact per-contract fee (ceil(0.07 * C * ask * (1 - ask)) / (100 * C)), and real bankroll B_real as pre-slate settled Kalshi account equity (~$302, frozen pre-slate so intraday fills do not jitter Kelly, never the $1,000 paper bankroll).

target_dollars = 0.25 ⋅ (p_blend − c) / (1 − c) ⋅ B_real, C = ⌊target_dollars / c⌋

All-In Cost (c) | Net Edge (p_blend − c) | 0.25x Kelly % | Target Outlay (B=$302) | Contracts (C) | Interaction with $10 Refuse-Only Cap
30c | +2.5c | 0.89% | $2.70 | 9 | Passes cleanly
50c | +2.5c | 1.25% | $3.78 | 7 | Passes cleanly
50c | +5.0c | 2.50% | $7.55 | 15 | Passes cleanly
70c | +2.5c | 2.08% | $6.29 | 8 | Passes cleanly
70c | +4.5c | 3.75% | $11.33 | 16 | REFUSED (> $10.00)
75c | +3.5c | 3.50% | $10.57 | 14 | REFUSED (> $10.00)

Four concrete rules follow directly from this math:

Standing ceilings hold untouched (no artificial cap tightening needed): Under $302 quarter-Kelly, typical 2.5c to 5.0c edges size at $3.00 to $7.50 per market, putting a full 5-entry slate at roughly $18 to $32 total stake. Keep the standing refuse-only safety ceilings intact ($10/market, 5 entries/slate, $40 stake/slate, -$20 daily halt).

Minimum lot revision (supersedes prior 10-contract floor): Drop the prior 10-contract floor to C ≥4 contracts (or ≥$2.00 stake). At 5 to 9 contracts on a $302 bankroll, Kalshi cent-rounding adds ≤0.10c/contract, which is absorbed directly by enforcing p_blend - ask - exact_ceil_fee(C)/C >= +2.5c. Never round up above quarter-Kelly just to hit a lot floor.

Refuse-only boundary at favorite prices (treat as an audit signal, not a sizing input): Because the order path caps are strictly refuse-only, any signal with (p_blend − c) / (1 − c) > 13.25% breaches $10.00 and will be rejected (edge >6.6c at 50c, >4.0c at 70c, >3.3c at 75c, >2.7c at 80c). Do not weaken the refuse-only cap during canary: an apparent 3.5c+ net edge on a 75c to 80c favorite carries sharp adverse-selection tail risk on Day 1. Log every refusal as REFUSED_CAP_10 with closing BestBook CLV so the Dec 13 read tells you whether real favorite EV was blocked.

Touch-depth rule remains a sizing constraint: If target_dollars > 0.50 * resting_kalshi_touch_dollars, clip target_dollars to 0.50 * resting_kalshi_touch_dollars (still requiring resting_kalshi_touch_dollars >= $10.00 and C ≥4).

3. Pregame Settlement Risk vs. the -$20 Daily Halt

Operational Risk Flag: On pregame props, all 5 entries are typically submitted before the first tipoff and settle hours later. That means the -$20 realized daily halt cannot fire mid-submission; an 0-for-5 slate sized at ~$28 to $35 loses -$28 to -$35 all at once, bypassing -$20.

Standing guard for this gap: Enforce a pre-Dec 13 cumulative canary halt of -$45.00 (15% of the $302 bankroll) across the parallel window, and verify kalshi_free_cash >= order_cost + $50.00 pre-entry so pregame prop settlements never starve live game-line execution margin.

4. Parallel Canary Start Conditions & Graduation to Dec 13

A parallel real-bankroll quarter-Kelly canary is APPROVED to launch on Dec 3 (or Dec 4) once all four conditions clear:

Both bridge verdicts (Dec 1 and Dec 2 at 13:25Z) pass admission.

Mid-band Over bias (0.20 to 0.45) is fixed via OOS recalibration or hard-excluded below p_blend = 0.48.

3 clean verified paper slates complete post-fix with ≥15 fires and mean CLV ≥+1.5c.

No scaling before Dec 13: Hold quarter-Kelly on B_real, the standing refuse-only ceilings ($10/market, 5/slate, $40/slate, -$20 daily halt), and the -$45 cumulative halt through Dec 12. Only after the Dec 13 14-day shadow read confirms positive net PnL and positive CLV may you widen the refuse-only slate/market ceilings or re-admit the excluded Over band (if recalibrated).

OWNER DECISION REQUIRED (Unchanged from Q2, Dec 1 Trigger): If the 6-book BettingPros live crawl fails admission at 13:25Z on Dec 1, confirm immediate cutover of the same-day bridge input to BestBook's 27-book panel rather than burning Dec 2 to Dec 4 debugging a 6-book feed.
