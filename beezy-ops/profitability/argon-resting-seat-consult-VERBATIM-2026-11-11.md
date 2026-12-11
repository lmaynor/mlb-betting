# Argon resting-seat consult + same-player re-ruling — VERBATIM

Session: Nov 11, 2026, new chat inside the Gemini notebook "Beezy fyi" (f4ef1121-4f96-41af-b5d3-d388906acc3e), chat 915f5f743fa212ef (https://gemini.google.com/app/915f5f743fa212ef). Packet: ~/workspace/beezy/argon-packets/resting-seat-consult-2026-11-11.md (attached via Upload files; exact SEND TEXT used). Browser run 11:59 AM–12:06 PM CT. Transcription note from the browser report: mathematical symbols duplicated by Gemini's rendered equation display were collapsed to a single instance; all numbers, thresholds, dates and verdicts are as shown on the page. A PDF of the chat page is saved with the browser task artifacts.

---

PART A — Resting-Seat Architecture Consult

VERDICT

BUILD (Demo Resting Engine + Tape-Delayed Resting Simulator). Keep the RFQ responder seat permanently closed (−40.58c/contract on <10m fills). Build the resting post_only limit-order path on KalshiVenue atop the three accepted prerequisites (market_ticker cancel fix, GTC/post-only venue method, queue-position endpoint reads).

Order of Build: Combo resting quotes first; single-market resting never on Kalshi (single-leg NFL tape proved 94% of quotes sit at the 1c tick floor with 4,841 median queue depth and −0.71c markout).

DESIGN DECISIONS

Market Classes (First vs. Never):

FIRST (Tier 1 — Fully-Priced SGP-Anchored & Cross-Game Combos, 2–4 Legs): Post resting NO limit orders (post_only=True) on already-created MVE combo tickers (discovered via public market poll or rfq_created stream after the 10-minute RFQ toxicity window expires) where unpriced_legs == 0, leg count k ∈ [2,4], and every leg meets n_books >= 4. Same-game combos (SGPs) lead (+12.5c lay-at-market); cross-game combos (k ∈ [2,4]) are included only when fully priced at n_books >= 4 and p_yes ≤ 0.35.

SECOND (Tier 2 — NHL Saves-Anchored Combos): Any 2–3 leg fully-priced combo containing an NHL goalie saves leg where our trained model beats the ≥4-book median by ≥3.0pp (c=+0.75, t=7.3).

NEVER:

Bounded / Unpriced-Leg Combos (unpriced_legs >= 1): Hard-exclude from resting. Candidate 1's 1–3 unpriced-leg cohort failed its +5.0c bar at +4.19c [−0.26, +6.63] and graded −28.71c on would-fills—once the MVE maker fee (up to 0.88c/side, 1.75c roundtrip at 50c) is deducted, bounded combos have insufficient margin of safety.

Single-Leg Markets on Kalshi: Never post resting orders on single-leg props or game lines (4,841 contract queues, −0.71c markout); route NHL saves and NBA rebounds/threes single-leg edges to 0%-fee Novig instead.

NFL Hierarchical Props, NBA Assists, NHL Skater Models: Hard-excluded as fair inputs.

Unmeasured Same-Player Pairs & Long-Leg Tails (k ≥ 5): Hard-reject all unmeasured same-player pairs (including NHL goals×points and assists×goals) and any combo with k ≥ 5 legs unless every leg is exact-priced with p_yes ≤ 0.15.

Quote Construction & Fee-Adjusted Unit Economics:

Admissible Fairs: Leave-Kalshi-out de-vigged consensus (n_books ≥ 4, dispersion ≤ 0.08) for game lines and main-line props; walk-forward logit-blend (p_blend) for NBA rebounds (c=+0.13) and NBA threes (c=+0.19) inside the soft-book filter; trained model for NHL saves; relation-keyed Gaussian copula ρ table (PR #214) for SGP joints. Zero blanket bias correction applied to Population-A calibrated marginals.

MVE Maker Fee Formula (Inside Unit Economics): Every resting NO bid at price P_no = 1 − P_yes reserves the exact KXMVE maker fee (fee_mult = 2 → coefficient 0.035):

Fee_entry(P_no) = 0.035 ⋅ P_no ⋅ (1 − P_no)

At P_no = 0.50, one-way entry fee is 0.875c and roundtrip maker fee is 1.75c. For held-to-settlement parlay lays at P_no = 0.85 (P_yes = 0.15), entry fee is 0.035 × 0.85 × 0.15 = 0.45c (roundtrip 0.89c). Reserve 2 × Fee_entry(P_no) on any position subject to pre-settlement unwind, and 1 × Fee_entry(P_no) on hold-to-settlement lays.

Pricing Formula & Class Offsets: Let P_true_yes be the unbiased joint probability (with PR #214 ρ and prot_yes_pad = 0.008 on *PROT legs) and P_cons_yes include the 0.008/leg uncertainty pad:

P_no_bid = ⌊(1.0 − P_cons_yes) − Edge_class − Fee_reserve(P_no)⌋_0.01

Subject to net collateral ROI (1.0 − P_true_yes) − P_no_bid − Fee_reserve ≥ 0.035 (+3.5% net of MVE maker fees).

Class Offsets (Edge_class net of fees): 4.0c for 2–4 leg exact-priced SGPs (different-player); 4.5c for approved same-player SGPs; 5.0c for 2–4 leg exact-priced cross-game combos (3.5c minimum when anchored by NHL saves).

Queue Priority & Amend vs. Cancel-and-Repost Policy:

Hold-in-Place Band (Preserve Queue): If fair value drifts but remains within ±1.0c of our resting order's implied fair AND net edge after MVE fee stays ≥2.5c, do not reprice (preserving FIFO queue priority).

Size Reductions / Expiry Shifts: Always use AMEND (preserves queue position).

Adverse Fair Move (>1.5c against our resting NO bid) or Velocity Trip: Immediately CANCEL using market_ticker and repost at the wider price only after the cooldown clears (sacrificing queue priority to avoid pickoff).

Adopted OSS Risk Controls (All 3 Load-Bearing):

30s Reconciliation Kill Switch: Poll /portfolio/balance, /portfolio/positions, and /portfolio/orders every 30s (accounting for ~1s read-after-write lag via client_order_id keying); any orphan fill or uncancelled resting order trips kill_reason:kalshi_resting.

Full Revalidation Loop on Book/Leg Tick: Re-evaluate fresh leg prices and all game/player exposure caps on every odds update (<200ms target); cancel any resting order that fails.

Leg-Price Velocity Gate: If any component leg's consensus probability moves ≥3.0pp within ≤5s (or a Kalshi single-leg print jumps ≥15c in ≤2s), immediately cancel all resting combo orders containing that game_key and enforce a 120s cooldown.

Order of Build Justification:

Combo Resting First: While an RFQ arrives pre-addressed, answering it within 10 minutes of creation costs −40.58c/contract in adverse selection. However, prints occurring >10 minutes after combo creation grade +0.01c at responder bids and +9.0c at resting prices, proving that popular MVE tickers receive secondary retail follow-on flow after the creator's initial RFQ print. Posting resting post_only NO orders on active MVE combo tickers captures the +9.0c gross (+7.25c to +8.55c net of MVE maker fees) structural parlay overpricing (Moshrefi 2026: 0.99× at 2 legs to 1.22× at 10 legs) with zero confirm-timer penalty risk and full anytime cancellation.

Demo-Test Sizing & Inventory Limits:

Given the $97.7850 demo balance and 2,997 synthetic 2-leg KXMVECROSSCATEGORY markets:

Per-Order Size: 2 contracts (max liability ≤ $1.90/order).

Max Open Resting Orders: 20 concurrent orders (max total open collateral ≤ $35.00).

Per-Market Cap: 4 contracts (≤ $3.80 liability per combo ticker).

Per-Game / Per-Event Cap: $10.00 aggregate liability across all combos sharing a leg.

Daily Demo Loss / Drawdown Limit: $15.00 realized + mark-to-market loss trips kill_reason:kalshi_resting.

What Demo CAN vs. CANNOT Measure: Demo cannot measure real sports SGP fill rates, retail follow-on flow, or real adverse selection (synthetic cross-category books are near-empty with no sports SGP inventory). Demo can measure order-lifecycle mechanics (GTC/post_only placement, market_ticker cancellation reliability, AMEND queue preservation, queue_position polling, partial-fill field parsing, and the 30s reconciliation kill switch). Therefore, economic validation must run concurrently on a Historical Tape-Delayed Resting Simulator over the 208,272-combo production corpus.

PRE-REGISTERED TEST + THRESHOLDS

Prong 1 — Live Demo Mechanical Soak (72 Hours, KXMVECROSSCATEGORY):

Design: Execute ≥200 resting post_only order lifecycles across the 2,997 demo MVE tickers (post, poll queue_position, AMEND size down from 2 to 1 verifying queue_position == 0.00 preserved, AMEND price by 1c verifying queue reset, and CANCEL via market_ticker under simulated leg-velocity spikes).

Pass Thresholds: 100.0% cancel success rate (0 404s or orphan resting orders after 2s), median cancel roundtrip latency < 250ms (p99 < 600ms), 100% reconciliation match across all 30s ticks over 72h, and 0 post-only cross penalties.

Prong 2 — Offline Historical Post-RFQ Resting Replay (Oct 16–Nov 1 Corpus, 208,272 Combos):

Design: Simulate posting our resting NO limit order (PricerConfig with Tier-1/Tier-2 rules, unpriced_legs == 0) starting 10 minutes after combo creation (skipping the RFQ creation print) and grading every subsequent public tape trade that crosses our resting no_bid (i.e., public yes_price >= 1.00 - no_bid) net of the exact KXMVE maker fee (0.035 ⋅ P ⋅ (1 − P) per leg/side, i.e., deducting 0.88c one-way hold-to-maturity or 1.75c roundtrip at 50c).

Pass Thresholds (Escalation Gate to Luc):

Net Resting Fill P&L (After MVE Maker Fee): Day-clustered mean P&L ≥ +3.50c/contract under one-way settlement fee AND ≥ +2.50c/contract under full 1.75c roundtrip fee deduction, with 95% lower confidence bound ≥ +0.50c/contract across n ≥ 50 post-10m crossing fills.

Pickoff Ratio: Realized hit rate on crossed resting orders exceeds our priced P_true_yes by ≤ +2.0pp (proving post-10m fills are retail liquidity demand, not informed steam pickoffs).

Judgment Date: November 15, 2026 (96 hours from today: 24h for prerequisite patches + offline post-10m resting replay; 72h for live demo mechanical soak).

KILL RULES

Economic Kill Rule (Kills Resting Seat Outright): If the offline post-10m resting replay on fully-priced combos (n ≥ 50 fills) grades ≤ 0.0c/contract net of the MVE maker fee (coefficient 0.035), OR if its 95% lower confidence bound is < −2.0c/contract, kill the Kalshi MVE resting seat permanently and reallocate all maker engineering to Novig (0% maker fee, proven +4% volume witness benchmark).

Mechanical Kill Rule: Any uncancelled orphan order persisting >5s after a cancel call or any reconciliation state mismatch during the 72h demo soak halts the resting daemon immediately.

EVIDENCE BASIS

Seat Inversion Spread (~50c/contract): Tape-verified RFQ-window fills (≤10m from creation, median 30s) lose −40.58c/contract ([−56.1, −26.5], n=131), whereas prints >10m after creation grade +0.01c ([−6.0, +13.7], n=65) and laying at resting traded prices on fully-priced combos earns +9.0c/contract ([+0.1, +16.4]).

Bounded-Tail Vulnerability: Candidate 1 replay (207,868 combos) showed 1–3 unpriced-leg combos missed both the 80% coverage bar (40.6% quoted) and the +5.0c lay-at-market bar (+4.19c [−0.26, +6.63], n=2,611) while losing −28.71c on would-fills (n=37), confirming unpriced legs cannot absorb a 0.88c–1.75c MVE maker fee.

Fee Load: KXMVE maker multiplier of 2 sets the maker coefficient to 0.035 (0.875c one-way, 1.75c roundtrip at 50c), consuming ~19% of the +9.0c gross resting edge at mid-prices.

PART B — Same-Player Candidate 2: Re-Ruling the Calibration Prong

VERDICT

CONDITIONAL ADVANCE BY PAIR (Population-B Calibration Failure Vacated as Selection Artifact; Replaced with Population-A Residual Joint Calibration Control).

NFL rec_yds x receptions: ADVANCE IMMEDIATELY to shadow/replay defaults (allow_same_player = True via pair allowlist SAME_PLAYER_ALLOWED_PAIRS = {("nfl", "rec_yds", "receptions")}) at ρ=0.78 with 0.00 buffer.

NBA pts x threes: HOLD IN ISOLATED REPLAY UNTIL NOV 13 pending the Population-A residual calibration control run (specified below); deploy with ρ=0.75 (ρ=0.70 base + 0.05 safety buffer) if it passes on November 13.

All Other Same-Player Pairs (NBA pts x reb, pts x ast, reb x ast; NHL goals x points, assists x goals): HARD-REJECT (False).

RE-RULING

Disposition Per Pair:

Why Population-B Calibration Is Vacated: The Nov 10 audit proved that the +9.2pp joint calibration error on traded combo legs (Population B, n=3,515) is the additive sum of requester-selected marginal biases (+5.0pp to +10.2pp per leg; +6.8pp across all 13,623 B legs), whereas the identical consensus builder on the full pre-commence settled prop universe (Population A, n=5,919) is calibrated at −0.30pp (≥4 books) and −2.95pp overall. Because NBA threes flips by 15.58pp between populations (−5.64pp in Population A vs. +9.94pp in Population B), scoring raw joint calibration on Population B tests requester leg selection, not copula specification.

NFL rec_yds x receptions Advances Now: Realized ρ=0.78 [0.70, 0.85] produces a realized lift of 1.30×, which sits 0.23× below Kalshi's measured implied market lift of 1.53× (n=55 2-leg sample). Kalshi structurally overcharges this pair; coupled with the cohort's +5.92c [+2.94, +8.41] lay-at-market PASS and −10.05c would-fill PASS (vs. −21.5c baseline), it advances immediately once its standalone pair slice confirms lay-at-market ≥ +4.0c.

NBA pts x threes Gated on Population-A Control (Nov 13): Fresh realized ρ=0.70 [0.60, 0.80] (corroborated by Haber's +0.65 to +0.71 over ~22,500 player-games, and PR #186's empirical box-score residual correlation of +0.640 ± 0.003 over 47,222 pairs) yields 1.47× fresh lift vs. 1.58× in the Nov 2 study set. Because its threes marginal flips sign across populations and its lift straddles Kalshi's 1.53× charge, it must clear the Population-A control and the standalone by-pair replay split on Nov 13 before joining SAME_PLAYER_ALLOWED_PAIRS.

The Corrected Calibration Test (Control, Bar, Sample):

Primary Control (Population-A Full Settled Universe): Construct all same-player pair instances from Population A (every settled player-game in the Oct 16–Nov 1 corpus where both component props were priced pre-commence at n_books >= 4, regardless of whether a combo was requested on Kalshi).

Controlled Metric (Residual Copula Calibration Error, Δcopula): To isolate copula dependence error from any residual marginal offset (p̄_A − ȳ_A, such as NBA threes' −5.64pp Over-bias in Population A), compute the predicted Gaussian-copula joint probability using empirically demeaned marginals p̃_i,k = clip(p_i,k + (ȳ_k(A) − p̄_k(A)), 0.01, 0.99) alongside the raw unadjusted joint error:

Δcopula(A) = (1 / N_A) Σ_i=1 to N_A ( I(Y_i,1 = 1 ∧ Y_i,2 = 1) − C_ρ(p̃_i,1, p̃_i,2) )

Cross-Check on Population B (Demeaned B Control): On the n=3,515 Population-B instances, score Δcopula(B) after plugging in empirical B-demeaned marginals p̃_i,k(B) (or realized marginal hit rates) into C_ρ.

Numeric Bar: |Delta_copula| <= 2.0pp on Population A (with 95% game-clustered CI upper bound ≤ +3.0pp) AND |Delta_copula| <= 2.5pp on marginal-demeaned Population B.

Sample Requirement: Oct 16–Nov 1, 2026 settled prop universe (5,919 unique A legs; supplemented by archived BettingPros/ParlayAPI pre-commence closes if needed), requiring n >= 250 settled player-game pair instances per stat pair in Population A and n >= 150 combo instances per stat pair in Population B.

Ruling on the +0.05 Rho Safety Buffer & Governing Comparison:

Lift Is the Governing Comparison (Not Raw ρ): A Gaussian copula maps (ρ, p1, p2) → Lift = C_ρ(p1, p2) / (p1 p2), which is steep in the tail (p≈0.25) and flat near the median (p≈0.60). That is why NFL rec_yds x receptions has realized ρ=0.78 above Kalshi's implied ρ=0.52–0.54 yet realized lift (1.30×) is well below Kalshi's 1.53× market charge. Rule: The +0.05 ρ buffer attaches whenever a pair's 95% game-clustered upper confidence bound on realized lift (in either Population A or B) exceeds 1.50×.

Per-Pair Buffer Assignment:

NFL rec_yds x receptions: Realized lift 1.30× vs. 1.53× implied market charge → Buffer OFF (ρ=0.78).

NBA pts x threes: Realized lift is 1.47× fresh and 1.58× on the Nov 2 set, straddling 1.53× with a 95% upper bound >1.53× → Buffer STAYS ON (ρ=0.70+0.05=0.75).

Gating Split (Decidable Now vs. Gated on Production Key):

Decidable Now (Offline Replay Only, Zero Production Key Required): Promotion of SAME_PLAYER_ALLOWED_PAIRS in PricerConfig defaults is 100% decidable offline on the existing rebuilt evidence store (208,272 combos, 13,623 B legs, 5,919 A legs). We do NOT block code/config promotion on a non-existent production key.

Gated on Production Key (Deferred Post-Key Check): The n=200 live shadow quote requirement is converted from a pre-merge blocker into a post-key live-shadow validation gate once Luc provisions a production key.

Judgment Date:

CONFIRMED: November 13, 2026 stands. Both missing inputs—(1) the ~10-minute by-pair replay split of the 7,386 REJ_SGP_SAME_PLAYER combos and (2) the Population-A same-player instance join across the 5,919 settled pre-commence legs—are fast offline reruns on the persisted evidence store.

PRE-REGISTERED TEST + THRESHOLDS
To promote a pair into SAME_PLAYER_ALLOWED_PAIRS on November 13, 2026, that specific pair must pass all four prongs offline on the Oct 16–Nov 1 corpus:

Per-Pair Lay-at-Market P&L (Net of MVE Maker Fee 0.035 ⋅ P(1−P)): Day-clustered mean ≥ +4.0c/contract with 95% lower confidence bound ≥ −3.0c/contract.

Per-Pair Would-Fill P&L: Strictly better than the −21.5c/contract baseline (pooled cohort already at −10.05c).

Population-A Residual Copula Calibration (|Delta_copula^(A)|): Within ±2.0pp (95% upper bound ≤ +3.0pp) over n ≥ 250 Population-A settled player-game instances at ρ=0.78 (NFL rec_yds x receptions) and ρ=0.75 (NBA pts x threes), AND marginal-demeaned Population-B copula error |Delta_copula^(B)| <= 2.5pp.

Realized Lift vs. Priced Copula Lift: Priced copula lift (including the +0.05 buffer on NBA pts x threes) must be ≥ Realized Lift − 0.05× on Population A.

KILL RULES

Restated Per-Pair Kill Criterion (Immune to Population-B Marginal Artifacts): Permanently hard-reject (allow_same_player = False) any stat pair if:

Its standalone replay lay-at-market P&L (net of MVE maker fee) is ≤ 0.0c/contract, OR

On Population A (full settled pre-commence prop universe, n_books >= 4), its marginal-demeaned realized joint hit rate exceeds the Gaussian-copula predicted joint probability by > +1.5pp (Δcopula(A) > +1.5pp) even after applying the +0.05 ρ buffer, OR

On Population B, its marginal-demeaned joint calibration error Δcopula(B) (evaluating the copula on realized/demeaned B marginals so selection bias is stripped out) exceeds +2.0pp, OR

The pair exhibits mechanical containment where a Gaussian copula is structurally misspecified (specifically NHL goals x points at 2.38× lift and NHL assists x goals at n=48—both are killed permanently under this rule).

EVIDENCE BASIS

Cohort Economics Pass: Across 7,386 REJ_SGP_SAME_PLAYER combos, lay-at-market earned +5.92c/contract (95% CI [+2.94, +8.41], clearing the +4.0c bar and −3.0c floor) and simulated would-fills graded −10.05c ([−32.76, +25.57], n=71, beating the −21.5c baseline by +11.45c).

Population A vs. B Marginal Decomposition: Consensus marginals are calibrated on the full pre-commence universe (Population A, n=5,919: −0.30pp at ≥4 books, −2.95pp overall) but exhibit +3.18pp overall and +5.47pp mid-band bias inside traded combos (Population B, n=13,623), with NBA threes flipping from −5.64pp (A) to +9.94pp (B). The +9.2pp raw B joint error is the sum of two +5.0pp to +10.2pp marginal selection errors, leaving the MLE ρ table unimpeached.

Independent Rho & Lift Verification: NBA pts x threes MLE ρ=0.70 [0.60, 0.80] matches Haber's latent ρ ∈ [+0.65, +0.71] (n≈22,500) and PR #186's empirical residual correlation +0.640 ± 0.003 (n=47,222); NFL rec_yds x receptions MLE ρ=0.78 [0.70, 0.85] produces 1.30× realized lift against Kalshi's 1.53× implied market charge (n=55).

Argon
