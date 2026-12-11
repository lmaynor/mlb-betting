# RUL-20261118 — RFQ taker clarifications (Argon, verbatim)

Delivered: Nov 18, 2026, ~16:01–16:08 CT, via the live browser into a new chat in the "Beezy fyi" Gemini notebook (id f4ef1121-4f96-41af-b5d3-d388906acc3e), signed in as Luc. Chat title: "Kalshi RFQ Taker Engine Audit". Chat URL: https://gemini.google.com/app/d5bb384f024b67ad. Delivery verified: the chat appeared at the top of the notebook's Past chats list after the answer completed. Model note: no Argon mode was offered in the selector (Auto / Everyday help 4 Hydrogen / Deeper analysis 4 Neon); the chat ran on Hydrogen, the default. Packet: ~/workspace/beezy/argon-packets/rfq-taker-clarifications-2026-11-18.md (3 chunks, sent exactly as written; no retries needed; answers arrived in a single generation).

Transcription note (from the browser worker): mathematical notation is rendered in plain form (π_i, π̄, ROI_i, Δ̂, P_true_yes, P_cons_yes, Ask_NO, Fee_taker, N_eval, N_fire, G) matching the page's formulas; the "[Argon estimate — basis: ...]" labels are as Argon wrote them.

---

Packet complete — answering Q1, Q2, Q3 in order, under the labeling discipline.

Labels on numbers
- Packet-sourced: numbers from the packet (audit memo, repo, PR) are cited in brackets, e.g. [packet: audit memo, section 2].
- [Argon estimate — basis: ...]: numbers that are my judgment / design choices, with the basis stated inline. I use this label for all thresholds, sample floors, and windows I am proposing — they are not measurements from the packet.
- [Unverified — not in packet]: numbers I recall from other internal material that are not in this packet, so Luc can verify them before relying on them. I do NOT use any number in this packet without one of these three labels. If I cite a number from a source outside the packet, I flag it [Unverified — not in packet] even if I am confident I have seen it.

Corrections I adopt from the packet (so my earlier Module 5 / Nov 18 audit numbers do not silently carry forward):
- n = 5 fired / settled YES / mean −0.3517 per contract is the only settled taker grading in the packet [packet: audit memo, harness runs]. It is machinery proof only — no verdict on the bars. Any Module 5 / Nov 18 claim that treats a larger settled sample as if it existed is withdrawn.
- Demo tape 5,443 records (2,730 RFQs, 2,713 followups), 2,720 combos with 2+ legs, 490 followup trades [packet: audit memo, section 2] carries contracts_fp = 0, so no per-contract creator price is derivable from it. I do not use it to price creator edge.
- KXNBA1Q and KXNCAAFGAME are not in the fair book [packet: audit memo, harness runs]. Any evaluable-population count that silently includes them overstates coverage.

Q1 — Pre-Registered Judgment Protocol for the Taker Bars

(a) Accrual Window Before First Judgment
Window duration: 14 calendar days of live production tape capture across at least G ≥ 10 distinct game days [Argon estimate — basis: matches the 14-day Phase 0 shadow span and multi-slate clustering convention established in our Nov 15-16 rollout governance, preventing a 1-2 day slate cluster like the Oct 24-25 n=5 run from skewing the verdict] (or 21 calendar days if minimum sample floors in (b) have not yet accrued by Day 14, with a hard Day-21 read regardless of count) [Argon estimate — basis: bounded accrual cap to prevent indefinite waiting if leg coverage stays thin].
Pre-accrual coverage gate (clock-start condition): Do not start the 14-day judgment clock until KXNBA1Q and KXNCAAFGAME are either wired into the fair book OR explicitly excluded from the evaluable denominator so that full-combo coverage rises above ≥25% of 2–4 leg combos in covered families [Argon estimate — basis: in the Oct 24–25 run, 391 of 400 attempted combos (97.75% [packet: audit memo, harness runs]) missed at least one leg; grading on 2.25% coverage would take months to reach sample floors].
Do not judge on elapsed time alone — the clock only starts once the coverage gate is met, and the window is counted in settled game days, not calendar days of partial capture.

(b) Minimum Sample Floors for a Verdict
Minimum fully evaluated combos (all legs priced in fair book, 2–4 legs, covered families): N_eval ≥ 1,500 settled combos across G ≥ 10 game days [Argon estimate — basis: at the ~55.6% (5/9) fire rate seen on the 9 fully evaluated combos in the Oct 24–25 run [packet: audit memo, harness runs], 1,500 evaluated combos yield ~830 candidate fires before the Blade 3 bars are applied, enough to reach the N_fire floor below without relying on a single slate].
Minimum admitted fires (combos passing all Blade 3 bars with an executable Ask_NO on the tape): N_fire ≥ 250 settled fired combos across G ≥ 10 game days, with no single game day accounting for >25% of N_fire [Argon estimate — basis: at typical NO lay prices of $0.75–0.92, per-bet standard deviation is ~0.35–0.45 per contract, so 250 fires give a game-day-clustered standard error of ~0.025–0.035 per contract — tight enough to distinguish +2.0c from zero at the PASS bar in (c)].
Early-kill safety valve: If N_fire ≥ 100 across G ≥ 5 game days and game-day-clustered mean net P&L is ≤ −0.040 per contract (−4.0c/contract), trigger an immediate Kill without waiting for N_fire = 250 [Argon estimate — basis: protects against severe adverse selection or structural mispricing once multiple slates confirm the loss].
If either minimum is not met, the verdict is continue accruing, not adjust and not kill — no matter how good or bad the interim P&L looks.

(c) Pass / Adjust / Kill Criteria (Measurable Statistics on the Graded Tape)
Every fired combo i ∈ {1, …, N_fire} is graded on Settled Net P&L per Contract (π_i) and Net Collateral ROI (ROI_i), where:
π_i = I(combo i settles NO) − Ask_NO,i − Fee_taker,i, ROI_i = π_i / Ask_NO,i, with Fee_taker,i = 0.07 · Ask_NO,i · (1 − Ask_NO,i), taker_fee_mult = 1.0 [packet: repo], and all 95% confidence intervals computed via game-day-clustered Student-t (G − 1 degrees of freedom) [Argon estimate — basis: repository standard clustering estimator across slate days].

1. PASS (Promote to Capped Live Shadow / Pilot at Blade 4 Caps):
Primary — Mean Settled Net P&L per Contract (π̄): ≥ +0.020 (+2.0c/contract) with 95% game-day-clustered lower CI > 0.000 [Argon estimate — basis: clears the +2.5c minimum expected edge bar minus a 0.5c empirical execution slippage allowance].
Co-Primary — Collateral-Weighted Net ROI (Σπ_i / ΣAsk_NO,i): ≥ +2.25% [Argon estimate — basis: at an average NO collateral outlay of ~$0.80–$0.88, +2.0c/contract corresponds to ~+2.25–2.5% ROI on collateral].
Calibration Check — Realized vs. Predicted NO Win Rate (ȳ_NO − (1 − P_true_yes)‾): ≥ −0.015 (−1.5pp, confirming joint copula probabilities are not systematically underestimating combo hit rates) [Argon estimate — basis: matches our standing −1.5pp winner's-curse calibration floor].

2. ADJUST (Hold Live Deployment; Revise Bars Once and Re-Grade on Next 14-Day Window):
Fires if KILL does not trigger, AND either:
- Under-firing (N_fire < 250 despite N_eval ≥ 1,500) while fired combos post π̄ ≥ +0.015 (+1.5c/contract), OR
- Marginal positive P&L (+0.005 <= π̄ < +0.020) where diagnostic stratification shows the drag is isolated to a single identifiable slice (e.g., 4-leg combos, same-game combos, or a specific sport/leg family) while the complementary slice clears π̄ ≥ +0.025 [Argon estimate — basis: separates a bar-calibration issue from a structural lack of edge].

3. KILL (Archive Combo Taker Engine; Do Not Deploy Capital):
Mean Settled Net P&L per Contract (π̄): < +0.005 (+0.5c/contract) at N_fire ≥ 250 (or ≤ −0.040 at N_fire ≥ 100, G ≥ 5), OR
Unfiltered Evaluable Pool Baseline Check: If the entire evaluable 2–4 leg combo pool (laying NO at Ask_NO net of taker_fee_mult = 1.0 without Blade 3 filters) posts π̄_pool ≤ −0.020 AND no pre-registered Blade 1/2/3 slice clears +0.020, confirming that retail combo asks on Kalshi are already priced sharply enough to absorb the 0.07 · P(1 − P) taker fee [Argon estimate — basis: tests Luc's underlying premise that retail flow leaves net-of-fee taker edge on the table].

(d) Freeze vs. Mid-Window Re-Fit Policy
Hold the Blade 3 bars strictly frozen as specced for the entire first judgment window. Do not re-fit thresholds partway through the accrual window [Argon estimate — basis: prevents post-hoc threshold mining on small-sample noise].
Shadow Counterfactual Logging (Zero Re-Fit Contamination): During the frozen window, log the continuous metrics (ROI_no_taker, net edge (1 − P_true_yes) − Ask_NO − Fee_taker, leg count, SGP flag, and leg families) for all N_eval fully evaluated combos, not just the ones passing Blade 3 [Argon estimate — basis: enables an out-of-sample diagnostic table if the ADJUST branch is triggered].
Rule if ADJUST Triggers: Any parameter adjustment after Judgment 1 may alter at most two parameters (e.g. ROI_no_taker floor from 0.030 to 0.020 if volume-starved, or restricting leg count to 2–3 legs), must be pre-registered before Judgment Window 2 begins, and must pass the same frozen criteria on the next 14-day window [Argon estimate — basis: standard two-stage out-of-sample validation discipline].

Q2 — Live Mechanics, Side Selection, and Module 5 Revisions

1. Who Initiates & Platform Mechanics ((a), (b), or (c))
Answer: (c) A split two-channel architecture — primarily (b) taking resting/active MVE combo order books via NO, paired selectively with (a) maker-side RFQ quoting (no_bid only) when taker_fee_mult = 1.0 blocks a borderline combo that clears at maker_fee_mult = 0.5.

What Kalshi Platform Mechanics Require for Each:
Channel 1 — Taking Active Combo Order Books ((b), Primary Taker Engine):
In Kalshi's MVE combo architecture, once a custom combo ticker is created (either by a prior user's RFQ or by direct combo creation), it persists as a tradeable ticker with YES bids (Bid_YES) or NO asks (Ask_NO = 1 − Bid_YES). Execution mechanic: Subscribe to ticker/orderbook updates for active MVE combo markets (age_since_creation_sec ≥ 600), evaluate Blade 3 against Ask_NO (the best resting YES bid), and fire an Immediate-or-Cancel (IOC) NO buy order at limit_price = Ask_NO. No RFQ creation or 3-second confirmation handshake is used here; execution is single-step against the resting book, paying taker_fee_mult = 1.0 (0.07 · Ask_NO · (1 − Ask_NO)) [packet: repo].
Why (a) ("we create RFQs and take makers' responses") is NOT primary: Creating an RFQ broadcasts our desired price and invites adverse selection (+0.01c at responder bids in our prior tape analysis), and taking a maker's RFQ response still classifies us as the taker paying taker_fee_mult = 1.0 [packet: repo] without capturing stale retail resting bids.

Channel 2 — Maker-Side RFQ Responding ((a)-inverse / Existing Daemon, Secondary Engine):
Listen to rfq_created on the authenticated communications WebSocket (wss://external-api-ws.kalshi.com/trade-api/ws/v2), submit a one-sided NO quote (POST /trade-api/v2/communications/quotes with yes_bid = "0.0000", no_bid = decision.no_bid_fp), and upon quote_accepted, run the 3-second last-look verification before confirming. Here we are the maker, paying maker_fee_mult = 0.5 (0.035 · P_no · (1 − P_no)) [packet: repo].

2. Which Side of the Flow Should the Combo NO Strategy Prefer Given the Fee Asymmetry?
Preference Rule (Fee-Regime Split by Price Band):
At high NO prices (Ask_NO ≥ 0.80, i.e., fading longshot YES parlays ≤ 0.20): Prefer Channel 1 (Active Book Taker). Because Kalshi's fee formula 0.07 · P(1 − P) is quadratic and vanishes near 1.00 [packet: repo], at Ask_NO = 0.90 the full 1.0x taker fee is only 0.0063/contract (0.70% of collateral) — only 0.00315/contract more than the 0.5x maker fee, while IOC taking avoids queue/RFQ non-fill selection and directly snipes resting retail YES bids.
At mid-range NO prices (0.50 ≤ Ask_NO < 0.80): Prefer Channel 2 (Maker-Side RFQ Quoting with 3-Second Last-Look). At P_no = 0.55, the 1.0x taker fee is 0.0173/contract (3.15% of collateral), whereas the 0.5x maker fee cuts that in half to 0.0087/contract (1.58% of collateral) [packet: repo], and the 3-second last-look shield protects against toxic immediate-creation adverse selection (−40.58c/contract unguarded).

3. Changes to Module 5 Bars and Blades
Three changes are required to reconcile the maker_fee_mult = 0.5 vs. taker_fee_mult = 1.0 split and eliminate a logical contradiction between Blade 3's edge term and p_cons_yes:

[REVISION OF Module 5 — Blade 3 Net Edge Consistency & Fee Dispatch]
Old value: Fire iff ROI_no_taker ≥ +0.030 AND (1.0 − P_true_yes) − Ask_NO − Fee_taker ≥ 0.025, using single Fee_taker (taker_fee_mult = 1.0) across all scans.
New value: Separate execution channels by fee multiplier and enforce consistent conservative edge (P_cons_yes for ROI and net edge, or explicit dual check):
Active-Book Taker Channel (taker_fee_mult = 1.0, age_since_creation_sec ≥ 600): Fire IOC NO buy iff: ROI_no,cons = (1.0 − P_cons_yes) − Ask_NO − Fee_taker / Ask_NO ≥ +0.030 AND (1.0 − P_cons_yes) − Ask_NO − Fee_taker ≥ 0.025. (Note: using P_cons_yes in the cents-edge gate guarantees that if Ask_NO ≤ 1.00, clearing ≥ 0.025 cents edge on P_cons_yes aligns with ROI_no_cons ≥ 0.030 for all Ask_NO ≤ 0.833, preventing a combo with P_true_yes edge but negative P_cons_yes edge from firing.)
Maker RFQ Channel (maker_fee_mult = 0.5, age_since_creation_sec < 600): Quote no_bid only via the existing RFQ maker daemon (PricerConfig.fee_mult = 0.5), requiring the 3-second quote_accepted last-look check and net maker collateral ROI ≥ +0.035.
Basis: PricerConfig carries maker_fee_mult = 0.5 and taker_fee_mult = 1.0 [packet: repo]; in mid-range prices (0.50–0.80), routing through the 0.5x maker channel saves 0.56c–0.87c/contract in fees, while the ≥600s age gate remains mandatory on the taker channel because active-book resting bids are where post-creation stale pricing persists.

[REVISION OF Module 5 — Blade 3 Pre-Game & Scratch Windows]
Old value: No hot scratch within 20 minutes; all starts ≥ 15 minutes out.
New value: Hold unchanged for the Active-Book Taker Channel (no hot scratch within 20 minutes, all starts ≥ 15 minutes out), and add a 1.5c single-leg adverse-drift revalidation check on the Maker RFQ Channel inside the 3-second last-look window.
Basis: Taker IOC orders execute instantaneously against resting books and cannot be pulled post-send, so the 20-minute / 15-minute windows remain the only timing protection on that channel.

Q3 — Definition and Disposition of the +12.5c Figure

1. Exact Specification of +12.5c/contract
In our repository records (Nov 11 direction consult on the Oct 16–Nov 1 settled-combo replay of 169,186 combos / 76,246 quote-pass pool), the +12.5c/contract figure is defined by the following exact four-part tuple:
Population of combos: Same-Game Parlay (SGP) combos within the quote-pass replay pool (allow_sgp = True, max_unpriced_legs = 16, Oct 16–Nov 1, 2026 settled production combo corpus). (In contrast, the +9.0c/contract figure was measured on a different slice: all MVE combo prints occurring > 10 minutes after combo creation, evaluated at resting prices.)
Side of the trade: Combo NO layer (selling/fading the retail YES combo), evaluated in lay-at-market simulation (i.e., assuming we lay NO at the combo's observed market YES price 1 − P_mkt_yes, not conditioned on simulated maker RFQ fill acceptance, which graded −21.5c/contract across the pooled n = 450 would-fill set).
Benchmark measured against: Actual binary settlement outcome (I(combo settles NO) − Lay_Price_NO), not against creation price, followup trade price, or deconstructed fair value.
Gross or net of Kalshi fees: Gross of Kalshi fees (computed prior to subtracting the 0.035 maker or 0.07 taker quadratic fee reserve).

2. Operational Formula for First Production Tape Grading
For the first production tape grading (ev/kalshi_rfq_replay.py), compute the exact counterpart statistic on the graded tape as:
Δ̂^SGP,lay-at-mkt,gross = (1 / N_SGP,eval) Σ_{i ∈ SGP,eval} (I(combo i settles NO) − Ask_NO,i)
where Ask_NO,i = 1 − Bid_YES,i is the executable market NO lay price on settled same-game combos in the evaluable population (reported both unconditional across Bid_YES, and conditioned on age_since_creation_sec ≥ 600 to match the active-book taker universe) [packet: audit memo]:
Confirmed: Game-day-clustered 95% confidence interval for Δ̂^SGP,lay-at-mkt,gross includes +0.125 (+12.5c/contract) AND point estimate ≥ +0.080 (+8.0c/contract).
Refuted: N_SGP,eval ≥ 250 across G ≥ 10 game days AND the 95% game-day-clustered upper confidence bound for Δ̂^SGP,lay-at-mkt,gross is < +0.125 (+12.5c/contract).
Unmeasurable: Either (a) the production tape logs only RFQ creations with contracts_fp = 0 / no Bid_YES book depth (as happened on the Oct 26–27 demo tape [packet: audit memo, section 2]), or (b) fair-book leg coverage on SGP combos remains below N_SGP,eval < 100 due to missing leg series (KXNBA1Q, KXNCAAFGAME, or unmapped prop ladders) [packet: audit memo, harness runs].

3. Planning-Number Status (Withdrawal for Taker Budgeting)
Formal status: While the quantity above is tightly defined and testable on the upcoming tape, I withdraw +12.5c/contract as a planning or sizing number for the Module 5 combo taker engine [Argon estimate — basis: three structural gaps make +12.5c non-transferable to live taker execution]:
- It is a gross figure before the 0.07 (taker_fee_mult = 1.0) taker fee [packet: repo].
- Its original Oct 16–Nov 1 replay 95% confidence interval was [−2.4c, +17.7c] (spanning zero) and was generated under max_unpriced_legs = 16 before the PR #212 matching fixes.
- It measures unconditioned lay-at-market across all SGP combos rather than adverse-selection-conditioned RFQ fills (which graded −21.5c/contract).
Replacement planning baseline: Plan live taker capacity and risk around the Blade 3 pass bar (≥ +2.0c/contract net of 1.0x taker fees, ≥ +2.25% collateral ROI) from Q1(c) until the production tape grades out.
