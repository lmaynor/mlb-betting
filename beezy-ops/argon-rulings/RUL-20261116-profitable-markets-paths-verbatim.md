# RUL-20261116-profitable-markets-paths — Argon response, VERBATIM

Consult run Nov 16, 2026, 05:28-05:47 CT, Gemini web UI, notebook "Beezy fyi" (f4ef1121-4f96-41af-b5d3-d388906acc3e), new chat from the notebook prompt box, packet submitted once with the 05:30 CT update appended (NBA-05, RES-07, LAD-05 outcomes + AN backfill depth).
Conversation: https://gemini.google.com/app/543894b23e141538
Packet: ~/workspace/beezy/argon-packets/profitable-markets-paths-2026-11-16.md

---

The core problem is not a shortage of research output—it is an asymmetry between high-maintenance predictive modeling in decaying markets and under-built harvesting and calibration plumbing. Over the past two months, your research stack successfully falsified bad ideas before risking live bankroll, while tonight's 05:30 CT update (NBA-05, RES-07, LAD-05, plus the 15.5M-row Action Network backfill) changes the board decisively: bespoke model edges are decaying or firing too rarely to carry a portfolio, whereas multi-book consensus and execution infrastructure just gained massive historical depth.

Q1. Diagnosis Check & Failure-Cluster Ranking

Your three-cluster diagnosis correctly identifies where failures happen, but misses one upstream meta-problem: you have spent ~75% of research cycles building sport-specific predictive models in markets where your own multi-book consensus already beats Pinnacle's close (0.6815 vs 0.6823), while leaving proven/near-proven capture pipes unwired.

Ranking of Failure Clusters (Most to Least Binding)

1. Rank 1 (Most Binding): Cluster 1 — Forward Decay & Adverse Selection.
Why it binds hardest: It reflects market efficiency and microstructure economics, not a missing table. Every standalone or heavily weighted predictive model decays out-of-sample (NHL saves dropping from +12.2% ROI in 2024 to -1.5% in 2025 with negative 2025 log-loss gain in RES-07; NBA trio losing ~40% of blend weight c and losing across Oct–Nov 2026 bins; NBA assists/PRA at -18.8%/-26.5%). Simultaneously, every passive or tail-disagreement execution path suffers adverse selection (Kalshi responder at -40.58c/contract, Kalshi resting at +6.71pp pickoff vs <= +2.0pp, AUT-01 negative post-entry drift, and LAD-05 replicating LAD-04's winner's-curse selection across every milestone band).

2. Rank 2 (Second Most Binding): Cluster 3 — Self-Created Measurement, Calibration & Plumbing Gaps.
Why it outranks sample starvation: You already own signals that are either un-wired or un-centered. NHL SOG (+5.1% soft-layer ROI, n=1,653, where Novig was best price on 37.1% of props) is still absent from the production trained bundle and ev/novig/map.py. NHL saves failed RES-07's 0.015 ECE doctrine in every window because its 2025 91% Under regime drift lacks a rolling 28-day log-odds residual centering. Zero order-book depth is banked on Kalshi or Novig, leaving AUT-01 unable to separate benign venue stickiness from thin-book mirages (L1 ask < $50).

3. Rank 3 (Least Binding Today): Cluster 2 — Sample Starvation.
Why it ranks last: Sample starvation is a temporary clock issue on newly banked feeds (P2 first-basket/TD since Nov 13; P3 FD/HR two-sided ladders), not a structural flaw. Blaming sample size also masks unviable designs: NBA-05 looks starved (n=75 gate) only because its trigger fires once every 4.5–5.5 game days (330–410 game days required), which is a broken gate cadence rather than a data problem. Moreover, tonight's Action Network backfill (65,500 partitions, 15.5M rows, 14 leagues) eliminates sample starvation for consensus and screening work effective immediately.

Evidence That Would Change This Ranking

Cluster 2 → Rank 1: P8 immediately uncovers ≥ 3 new passing (league, stat) edges (c >= 0.25, control-subtracted ROI >= +3%) out of the new 15.5M-row Action Network backfill, AND P2 (n=300) plus P3 two-sided ladders pass all pre-registered bars once accrued.
Cluster 3 → Rank 1: AUT-01's 14-day depth-stratified audit proves Novig's +2.88% consensus-confirm CLV holds on liquid L1 depth (>= $50, hold <= 4.5%) under a <= 15m quote-age cap, AND wiring NHL SOG plus rolling intercept centering on NHL saves produces positive live net ROI.

Q2. Candidate Path Rulings (P1–P9 Ranked by 90-Day EV / Effort)

Rank 1 — P4. Sharp-Anchored Consensus-Outlier Harvesting — PROMOTE TO TOP PRIORITY (Amend Anchor)
Highest 90-day EV/effort. Zero sport-model decay risk; already validated in wave-2 (+4.7% sharp-anchored vs -2.7% market-average) and in your MLB system="EV" ledger (+7.56% flat ROI over 7,546 bets). Tonight's 15.5M-row Action Network backfill lets you backtest across 14 leagues immediately. Amendment: Anchor on leave-target-out, sharp-weighted de-vigged consensus (weight sharp books 2x), not your raw consensus; use Power devig (method="log" on skewed lines), cap quote age <= 15m, and cap max edge gap at <= 10pp to avoid stale-line ghosts.

Rank 2 — P8. Standing Discovery Screen Engine — BUILD & AUTOMATE
Second-highest EV/effort. Directly solves Cluster 1's shelf-life problem by industrializing screening so new edges are found at machine cadence, not hand-picked cadence. RES-01 judges Nov 24. Amendment: Require no-model line-shopping control subtraction (stripping out pure best-price effects, which were +15.9% in NBA) and enforce ECE <= 0.015.

Rank 3 — P2. First-Basket / First-TD Classifier — BUILD GRADER (Amend De-Vig)
Low engineering effort (only the grading build is missing; outcomes go back to 2018/2019; pre-registered bars at n=150/n=300 already exist). Amendment: Use parameter-free Power devig (method="log") instead of proportional devig so high-hold longshot skew does not create phantom +EV, and use game-clustered SEs.

Rank 4 — P3. Alt-Rung Model-Distribution Surface — KILL MILESTONES / HOLD 2-SIDED LADDERS
Milestone arm KILLED per 05:30 CT update (LAD-05). Failure mode: Winner's-Curse / Adverse-Selection on Tail Disagreements (-2.5% to -5.7% ROI; books over-imply probabilities by 4.5–5.4pp and model gaps select model error, repeating LAD-04 and /edge-analysis). Surviving scope: Keep passive accrual of FanDuel/Hard Rock two-sided ladders ($0 effort for 3–4 weeks) and evaluate with Power devig (method="log").

Rank 5 — P1. Novig Maker Expansion (NOV-03) — HOLD UNTIL NOV 28 GATE
Zero expansion work before Nov 28. Failure mode risk: Passive-Quote Adverse Selection / Pickoff (killed Kalshi responder at -40.58c and Kalshi resting NOV-04 at +6.71pp pickoff). Let NOV-03 finish its pre-registered falsification test (n=150 fills; kill if pickoff > +2.00pp or closing markout <= 0.00c). Making remains strictly subordinate to 0%-fee Taker execution.

— P6. Cross-Exchange Dislocation — KILL (Fold into P4 / AUT-01)
Failure modes: Fee-Eaten Edge + Depth Blindness + Post-Entry Drift (AUT-01). Kalshi's quadratic taker fee (3.5%–6.3%) eats 2%–4% cross-venue gaps, ProphetX is gated on partner certification, and unbanked depth creates mirage arbs on thin books. Any viable 0%-fee Novig leg is already captured automatically by P4.

— P9. SGP / Combo Selection — KILL
Failure modes: Compounded Hold + Marginal Selection Bias + Unbanked Surface. Buying parlays at retail compounded hold (8%–25%+ compounded vig on a surface with zero banked prices, while marginal probabilities inside combos suffer +3.18pp to +9.94pp selection bias even when single-leg marginals calibrate.

— P5. In-Play Markets — KILL (90-Day Horizon)
Failure modes: Feed-Latency Pickoff + Unmeasured Execution Delay. Trading live lines off a sub-5s aggregated feed without decision-time timestamping or slippage modeling invites pickoff (plus 3%–6% live taker fees). Reclassifying one n=83 WNBA slice with zero execution-delay modeling does not justify a 90-day build.

— P7. Slow Markets (Futures / Awards) — KILL (90-Day Horizon)
Failure mode: Season-Length Sample Starvation & Capital Lockup. One outcome per season repeats the power problem that killed NBA-05 (50–280 seasons required) while locking capital for months in high-vig markets.

Q3. Operational Test Specs for Top Two Paths (P4 & P8)

1. Path P4 — Sharp-Anchored Consensus-Outlier Harvesting
Cheapest Decisive Test (2-Stage: 48-Hour Offline Replay → 14-Day Live Shadow):
Offline Replay (Days 1–2, $0): Run a batch replay over tonight's 15.5M-row Action Network backfill (>= 30m pre-game, >= 5 two-sided books). Compute leave-target-out, sharp-weighted de-vigged consensus fair (pfair, weighting sharp books/exchanges 2×, using Power devig method="log" when p ≤ 0.35 or p ≥ 0.65). Trigger a simulated bet on any executable soft book (DK, FD, MGM, Caesars, Hard Rock, Novig) where pbook ≤ pfair − δ for δ ∈ [0.03, 0.10], consensus quote age ≤ 15m, and dispersion ≤ 0.06. Score against both T-15m closing consensus CLV and realized outcomes (game-clustered SEs).
Forward Shadow (Days 3–16): Log live ParlayAPI + BettingPros triggers at stake = 0 alongside Novig L1 ask size and T-15m closing consensus.
Sample Bar:
Offline replay: n ≥ 2,500 triggers across ≥ 150 slate dates and ≥ 4 leagues.
Forward shadow: n ≥ 300 settled shadow triggers across ≥ 14 game days (including ≥ 50 triggers on Novig with L1 ask ≥ $50).
Kill Criterion:
Kill offline immediately if pooled game-clustered ROI is < +2.0% (or 95% lower CI < 0.0%) OR mean T-15m price-ratio CLV is < +1.0% across every δ ∈ [0.03, 0.10].
Kill forward shadow at n = 300 if realized price-ratio CLV is < +1.0%, post-entry consensus drift is < −0.50pp, or median-available soft-book ROI is ≤ 0.0%.

2. Path P8 — Standing Discovery Screen Engine
Cheapest Decisive Test (7-Day Automated Batch Screen):
Extend RES-01 (judging Nov 24) into a single deterministic CLI batch script (scripts/discovery_screen.py) scanning every (league, stat) pair in the 14-league Action Network + ParlayAPI + league-outcome tables with >= 4-book two-sided coverage and >= 1,000 settled rows. Fit a walk-forward ridge/logistic residual on the de-vigged median market logit (out-of-sample blend c) and output four game-clustered metrics per cell: (1) paired out-of-sample ΔLL vs de-vigged consensus, (2) blend ECE, (3) median-book ROI at the 3–12pp gate, and (4) control-subtracted best-price ROI (ROIbest,model − ROIbest,no-model). Schedule quarterly thereafter.
Sample Bar:
Per screened (league, stat) cell: n ≥ 1,000 out-of-sample prop rows across ≥ 40 game dates (and n ≥ 250 gated bets).
Engine-level acceptance: surfaces ≥ 2 new passing (league, stat) candidates from the 14-league backfill within 14 days of build.
Kill Criterion:
Per candidate cell: Permanent kill if walk-forward blend c < 0.25 (t < 2.0), ΔLL ≥ 0, blend ECE > 0.015, or control-subtracted ROI < +2.0%.
Engine-level kill: If the full scan of the 14-league backfill yields zero new passing candidates (and RES-01 also fails Nov 24), freeze model discovery for 90 days and allocate 100% of quant effort to P4 harvesting and execution infrastructure.

Q4. High-Leverage Paths Missing From P1–P9 (Using Existing Assets)

Wire Verified Near-Edge (NHL SOG) & Fix NHL Saves Calibration/Starter Plumbing:
Before building 9 new ideas, finish wiring the two edges you already have. NHL SOG (LL 0.6806 vs 0.6823, +5.1% soft-layer ROI, n=1,653) is still absent from the production trained bundle and ev/novig/map.py (while live NHL SOG mapping coverage fell from 80% to 38%). Simultaneously, NHL saves failed RES-07's 0.015 ECE bar because its 2025 Under regime drift lacks the 20-line rolling 28-day log-odds residual centering.

Event-Triggered Availability & Goalie-Confirmation Micro-Window Sniping ([0, +10m] Burst Taker):
P1–P9 treats pre-game hours as uniform, ignoring that ~70% of sharp prop repricing happens in discrete bursts after lineup/starter/injury news. Triggering an event-driven 0%-fee Novig taker + soft-book sweep strictly inside the [0, +10m] window after a verified lineup/starter state change uses your existing workload/redistribution models and your existing Novig/Kalshi taker stack, with zero new model discovery.

Productizing the "Super-Pinnacle Consensus" on beezy.fyi (Candidate -> Outlier -> Commitment -> Record):
You have a pre-launch product with zero users and a multi-book consensus that beat Pinnacle's close (0.6815 vs 0.6823). Rather than positioning beezy.fyi around fragile ML picks that decay forward, anchor the public product around consensus-outlier pricing as a transparent, auditable edge screen (Candidate -> Outlier -> Commitment -> Record, with a public decision log and lag_sec) — giving a first-time visitor an immediately verifiable, non-decaying edge screen.

Power-Devig Skew Arbitrage on Lopsided Main-Line Props:
RES-06 proved parameter-free Power devig (method="log") beats proportional devig by -0.0045 to -0.010 nats on skewed quotes (p <= 0.35 or p >= 0.65). Applying Power devig across your multi-book consensus on lopsided main lines (-250 / +195) isolates soft books that shade favorites/longshots asymmetrically, requiring zero new models or feeds.

Q5. The Data Question: Is Any Missing Source Binding?

No — zero new paid external data sources are binding today. Paying for additional feeds right now would violate the $0 spend rule and repeat the exact lesson of rejecting Pinnacle historical credits (your own multi-book consensus measured sharper than Pinnacle's close, 0.6815 vs 0.6823).

Where the Actual Binding Constraint Lives ("The Elsewhere")

Internal Order-Book Depth & Quote-Update Telemetry ($0, engineering-only): Your Kalshi and Novig APIs already expose L1/L2 depth and quote updates, but collecting and persisting it (depth_snapshot, quote_ts) unlocks fill realism, AUT-01 capacity caps, and slippage bars.
Deterministic Sub-2-Minute Official Availability Ingestion ($0, public feeds): Wiring official NBA T-60 injury PDFs, ESPN/RotoWire NHL starter corroboration, and NFL inactives into a single availability_feed table unblocks NHL saves calibration hygiene and micro-window taker sniping.
Non-Binding Owner Unblock ($0): Supplying the BestBook browser cookie unlocks historical DK/FD retail alt-ladder rungs immediately, but it is not on the critical path — P4 and P8 need zero BestBook data to run tonight.

Q6. Portfolio Resource Allocation (Discovery vs. Harvesting Infrastructure)

Yes — shift decisively from artisanal model discovery to automated harvesting and promotion infrastructure. Reallocate from ~75% discovery / 25% harvesting to 65% harvesting & automated pipelines / 35% automated screening & decay governance over the next 90 days.

Keep a strict firewall inside that 65% harvesting allocation between fast taker capture (proven/low-pickoff) and maker experimentation, and execute in this order:
- 40% — Taker Harvesting, Depth Telemetry & Near-Edge Execution (P4, NHL SOG, NHL saves centering, AUT-01): Build the sharp-weighted consensus-outlier engine (P4) on the 15.5M-row panel, wire NHL SOG and NHL saves rolling intercept centering into production, persist Kalshi/Novig L1/L2 depth, and add event-driven [0, +10m] burst taker sweeps (with NOV-03 maker work frozen at maintenance-only until its Nov 28 gate passes.)
- 25% — Automated Screening & Fast Promotion Pipelines (P8 standing screen + P2 grader + RES-07 calibration gates): Compress the loop from banked panel → walk-forward control-subtracted screen → pre-registered gate → production bundle from months to days so short-shelf-life edges are harvested while active.
- 35% — Disciplined Discovery & Decay Circuit Breakers: Run the standing quarterly screen (P8), execute pre-registered accruals (P2 at n=300, P3 two-sided ladders, NBA-05 Dec 15 / RES-07 Dec 21), and enforce rolling 21/28-day log-loss and ECE circuit breakers that automatically clamp model weight c → 0 the moment any fitted model decays forward.
