# Argon response: Novig market making consult (2026-11-12, verbatim)

Packet: ~/workspace/beezy/argon-packets/novig-market-making-consult-2026-11-12.md
Session: new chat in Gemini notebook "Beezy fyi", run 2026-11-12 12:39-12:47 CT.

---

RULING: NO to simulation-anchored two-sided market making; CONDITIONAL YES only to a 14-day, paper-only, one-sided "passive limit-entry" falsification study—and only after wiring NHL and NBA into the Novig taker executor.

Luc's proposal rests on two premises that fail against the evidence already in our packet and repository:

1. **"Saving fees" is worth 0.00 cents pre-game:** Novig pre-game straight taker fees are already verified at $0.00 (fee.charged == 'WHEN_LIVE'), and Novig's API fee schedule charges $0.00 maker fees with zero pre-game maker rebates (Novig's 25% Maker Credit applies only to live in-game matches where takers pay 0.06 ⋅ P(1−P)). Switching from pre-game taking to pre-game making saves $0.00 in fees while trading away execution certainty for adverse fill selection.

2. **"Anchored on our prop simulations" invites the Winner's Curse:** Our standalone prop simulations have never beaten the de-vigged closing consensus outright on Brier or log-loss across NBA, NHL, or NFL, and our November 10 shutdown of the EDGE disagreement gate proved that large model-vs-market divergences select for model error and unpriced lineup news. Posting resting quotes around a fair that is mostly the market's price concentrates our fills on the exact props where our model residual is wrong or our injury feed is late.

**Why a narrow paper test still survives (and its strict boundary):** The Addendum shows that on NFL candidates, P_model is ≥ 3pp below consensus fair only 0.8% of the time (causing 45 consecutive taker rejections), yet Novig's median November yes_spread is 0.445 (44.5 cents). Because our funded paper subaccount and NovigPaperVenue (ev/novig/paper_orders.py) already exist and record real venue fills at $0 risk, it is worth running a bounded paper experiment testing one-sided passive bidding inside wide spreads (yes_spread ≥ 0.08) where our logit-blend model agrees with the ≥ 4-book consensus. However, it must survive the exact +2.0pp pickoff bar that killed the Kalshi resting seat on November 11, and zero engineering may start until NHL Shots on Goal (our one proven positive study, where Novig was the #1 book) is wired into ev/novig/map.py for the Taker path.

### Q1. Structure vs. the Kalshi Pickoff Verdict & The Single Distinguishing Measurement

**Ruling:** Maker-on-Novig-props does NOT escape the Kalshi pickoff verdict on structure; it escapes Kalshi only on queue depth, not on adverse selection.

**What Novig escapes (Queue Depth):** On Kalshi NFL props, 94% of markets sit at the 1-cent tick floor with near-zero resting depth, so ≥ 1,000-contract informed sweeps blow through the book (−0.71c markout). Novig's wide median yes_spread (0.445) and 0.5c mid-range tick increments allow us to step inside the spread at queue position Q = 0.

**What Novig does NOT escape (Incumbent Automated Makers & Pickoff):** The Addendum's regime-break data proves Novig now has a professional maker. Novig's NFL hold compressed from 7–9% in 2025 to 1.5–2.2% in 2026, Novig is best-or-tied on 45–83% of sides, and quotes "re-price rather than freeze across snapshots". A 1.5–2.2% effective hold alongside a 0.445 median single-book spread means an automated maker is already pricing the active side tightly while leaving the other side wide. Just as our Kalshi resting seat sat through +6.71pp of adverse movement (n = 49, one-way +0.81c, 95% CI [−13.91, +18.48]), any resting quote on Novig that refreshes slower than the incumbent maker or injury feeds will get picked off.

**The Single Distinguishing Measurement (Named in Advance):**

Metric — Post-Placement Consensus Pickoff Drift (Δpickoff): For every venue-matched paper fill on NovigPaperVenue, measure the movement in the leave-Novig-out de-vigged reference consensus (P_cons across ≥ 4 books) on our filled side from the moment the quote was placed (t_post) to the T−15m pre-game close (t_close):

Δpickoff = (1/n) Σ_{i=1}^{n} (P_{cons,side}^{(i)}(t_post) − P_{cons,side}^{(i)}(t_close))

A positive Δpickoff means the true consensus probability of the side we bought dropped after we posted (the world moved against us).

**Accept / Reject Threshold:** On Kalshi, Δpickoff measured +6.71pp against a pre-set bar of +2.00pp. To distinguish Novig as benign retail flow before risking a dollar of real money, Δpickoff across n ≥ 150 paper fills must measure ≤ +1.50pp with a 95% game-day-clustered upper confidence bound ≤ +2.00pp, paired with a positive Closing Consensus Markout (E[P_cons(t_close) − P_fill] ≥ +1.50c).

### Q2. Quote Construction, Half-Spread Sizing, Prop Families & Side Discipline

**1. Pricing Anchor (P_anchor):**

**Anchor on P_blend (Confluence), Never Standalone Simulation:** Because standalone prop models trail the closing market in Brier score on NFL Receptions (0.2520 vs. 0.2461) and NHL SOG (0.24488 vs. 0.24451), anchor every quote on the conservative floor of the leave-Novig-out de-vigged consensus (P_cons, requiring n_books ≥ 4 and book dispersion disp ≤ 0.06) and the out-of-sample Empirical-Bayes logit blend (P_blend):

P_fair_floor = min(P_cons, P_blend), logit(P_blend) = a + b ⋅ logit(P_cons) + c_stat ⋅ (logit(P_model) − logit(P_cons))

**Disagreement Guard:** Enforce the existing RFQ pricer guard: if |P_model − P_cons| > 0.15, abstain completely (missing lineup/injury context).

**2. One-Sided vs. Two-Sided Quoting:**

**Rule:** Quote ONE-SIDED ONLY, and ONLY where our simulation agrees with (or is neutral to) the multi-book consensus.

**Why both alternatives in Q2 fail:** Quoting "two-sided always" forces us to lay short prices on props where our own simulation says the market is already right, and any positive edge in Novig's 25% live Maker Credit is cancelled out the moment we pay a live taker fee (0.06 ⋅ P(1−P)) to hedge. Quoting "where the simulation disagrees with the posted book" when the posted book matches consensus is exactly the EDGE disagreement gate we killed on November 10 and Mechanism (b) from PR #209 (where model-edge-alone gating lost −7.6% to −27.2% ROI at every cut).

**The Confluence Maker Rule:** Post a single resting bid (P_bid) on the side where P_blend >= P_cons, Novig's ask is not already a Taker play (P_fair_floor − P_novig_ask < 0.025), and Novig's book is wide enough (yes_spread >= 0.08) that our resting bid sits at queue position Q = 0.

**3. Half-Spread (Offset δ) Formula & Sizing:**

Set the bid price as P_bid = ⌊P_fair_floor − δ⌋_{0.005}, capped at min(P_fair_floor − δ, P_novig_bid + 0.01) so we never overpay by more than 1.0c over Novig's existing bid unless P_novig_bid is a stub more than 15c below fair.

Compute the required half-spread offset δ dynamically from four inputs:

δ = max(0.030, δ_0 + 0.50 ⋅ disp_books + δ_time(t) + δ_news)

**Base Offset (δ_0):** 2.5c (0.025) for discrete count props (NHL SOG, NFL receptions, NFL pass TDs, NBA threes); 3.5c (0.035) for high-variance continuous/workload props (NHL saves, NFL rec/rush yards, NBA rebounds).

**Book Dispersion Term (0.50 ⋅ disp_books):** Adds +0.5c to +3.0c as inter-book disagreement rises toward the disp ≤ 0.06 ceiling.

**Time-to-Game Term (δ_time(t)):** +1.5c when t > 180m before game start (thin early books); +0.0c in the liquid 60m ≤ t ≤ 180m window; +1.0c inside 15m ≤ t < 60m (only after official lineups/goalies confirm).

**News-Sensitivity Surcharge (δ_news):** +1.5c on any NFL skill player or NBA rebounder/shooter whose team has a starter listed as Questionable (out-of-sample news beta).

**Hard Floor:** δ ≥ 3.0c (0.030) below P_fair_floor at all times.

**Per-Quote Sizing:** $5.00 notional liability per resting quote (~8–12 contracts at mid-range prices), governed by ev/novig/liability.py hard caps (1.0% / $10 per bet, 1.5% / $15 per player, 3.0% / $30 per game on a $1,000 notional bankroll).

**4. Prop Families Order of Entry:**

**First (Tier 1 — High Coverage + Proven Orthogonal Signal or Low News Shock):**

NHL Shots on Goal (80.0% archive coverage, c = +0.31, t = 4.9) & NHL Saves (63.1% coverage, c = +0.75, t = 7.3): Best model calibration in the repo and lowest mid-day injury redistribution once morning skate / starting goalies are set. (Precondition: resolve the 80% archive vs. 38% Nov 11 live board SOG discrepancy and add NHL to ev/novig/map.py first.)

NFL Receptions (84.3% coverage) & Passing TDs (90.5% coverage): Highest Novig contested coverage and already mapped in ev/novig/map.py; anchor on pure P_cons (c = 0) unless the stat clears the November 13 vs-market c ≥ 0.12 gate.

**Second (Tier 2 — Strict Post-Lineup Window Only):** NBA Rebounds (59.3% coverage, c = +0.13 walk-forward) & NBA Threes (67.1% coverage, c = +0.19 walk-forward): High usage-redistribution sensitivity; quote only inside T−60m to T−10m when team injury reports are clean.

**Excluded (Never):** NBA Assists (0.0% Novig coverage and banned as a fair input), NBA Points (46.7% coverage, weak c = +0.07 blend, extreme late-scratch sensitivity), NFL Passing Yards (37.9% coverage), and all alternate/milestone ladders lacking ≥ 4 exact reference books.

### Q3. Adverse-Selection Controls: Mandatory vs. Decoration

**MANDATORY (Load-Bearing — Must Be Live Before First Paper Quote Rests):**

**Reference-Book Velocity & Dispersion Pull (<= 30s Poll):** Immediately cancel any resting quote if P_cons moves against our side by ≥ 1.5pp, if any single sharp reference book (Pinnacle, FanDuel, DraftKings) moves by ≥ 3.0pp, or if reference book count drops below 4.

**Whole-Game Injury/Lineup Cancel Trigger (hot_game_pks):** If any rotation player (≥ 15 mpg in NBA, any QB/RB/WR/TE in NFL, any starting goalie or top-6 skater in NHL) on either team in game_key experiences a status change (GTD, Questionable, Out, Available, or goalie confirmation), cancel all resting quotes across that entire game_key (because teammate usage redistributes instantly) and lock out re-quoting for 15 minutes until ≥ 4 reference books publish post-news timestamps.

**Hard Event Blackout Windows (Quoting Simply OFF):**

NBA: Quoting is OFF on any game with an unresolved Questionable / GTD rotation player prior to the T-60 decision cutoff, and OFF inside T−5m before tip-off.

NFL: Quoting is OFF from T−100m to T−75m before kickoff (the 90-minute inactive list drop window) and OFF inside T−5m.

NHL: Quoting is OFF on Saves until starting goalies are confirmed and OFF from T−35m to T−15m (warm-up line rushes).

**Hard T−5m Pre-Game Cancel & WHEN_LIVE Guard:** Unconditionally cancel all resting orders at commence_ts - 300s (T−5m). Novig evaluates fee and live status at match time (OPEN_INGAME), so a resting pre-game order that leaks into live play suffers instant in-game play-by-play pickoff and a 25% live Maker Credit that does not cover that adverse selection.

**Maximum Quote Lifetime (TTL = 900s / 15 Minutes):** Every resting quote expires or is explicitly re-validated every 15-minute ParlayAPI sweep; a quote expires the moment its 900s TTL hits, restarts valuation from P_cons, and separates resting orders (post-price) from elapsed time. If the reference snapshot age exceeds max_staleness_sec = 300 (5 minutes) at quote placement or 900s while resting, pull all quotes.

**Confirm-Cancel-Before-Replace Idempotency Guard:** Because Novig's POST /v3/orders has no idempotency key, never re-quote a price revision until the prior order's cancellation is confirmed in /v3/portfolio/orders, backed by the isolated PaperRiskGate (kill_reason:novig_paper).

**DECORATION (Do Not Build):**

**Continuous Inventory-Skew Curves (Avellaneda-Stoikov):** Useless on pre-game props held to settlement; ev/novig/liability.py hard caps ($10 / $15 / $30) already bound correlation and player concentration.

**Sub-Second Order-Book Queue Scraping:** Pointless when we only quote wide books (yes_spread >= 0.08) at Q = 0 and step aside whenever Novig's spread is already tight (< 6c).

**LLM Prose Parsing in the Cancel Loop:** Deterministic status-flag diffs and 1.5pp book-price velocity checks are faster and cannot fail silently on API quotas.

### Q4. Pre-Registered Paper Measurement Design, Promotion Bar & Permanent Kill Bar

**1. Study Specification:**

**Duration & Target Sample:** 14 calendar days (November 14 – November 28, 2026) or n = 150 venue-matched paper fills on NovigPaperVenue with usable T−15m closing consensus, whichever comes first, with a mandatory early-kill check at Day 7 or n = 50 fills.

**Quote Population:** Tier-1 and Tier-2 main-line props across NHL (sog, saves), NFL (receptions, pass_tds, rec_yds, rush_yds), and NBA (rebounds, threes) meeting n_books >= 4, disp <= 0.06, yes_spread >= 0.08, and Taker EV < +2.5pp.

**What Gets Logged (Durable SQLite + Nightly GCS Sync):**

**Every Posted Quote (Filled & Unfilled):** order_id, game_key, sport, stat, player_norm, line, side, t_post, t_end, quote_price, novig_bid_at_post, novig_ask_at_post, novig_spread_at_post, p_cons_at_post, p_blend_at_post, p_cons_close, and terminal status.

**Every Paper Fill (/v3/portfolio/fills):** fill_rate = filled quotes / posted quotes (by sport, stat, spread decile, and time-to-game bucket).

markout_5m and markout_30m = P_cons(t_fill + h) − P_fill (cents/contract).

markout_close = P_cons(t_close) − P_fill (cents/contract) and clv_same_book vs. Novig's T−15m close.

pickoff_drift (Δpickoff) = P_cons(t_post) − P_cons(t_close) (percentage points of adverse move while resting).

pickoff_news_share = fraction of fills occurring within [−10m, +15m] of a player status change on game_key or followed by a ≥ 3.0pp adverse consensus drop within 15m.

winners_curse_gap = E[Δpickoff | Filled] − E[Δpickoff | Unfilled] on the same slate.

**2. Pre-Registered Numeric Bars (Named in Advance — Zero Re-Litigation):**

| Criterion | PROMOTION BAR (Must Pass ALL 6 to Escalate to Micro-Live) | PERMANENT KILL BAR (Any 1 Ends Novig Market Making Permanently) |
|---|---|---|
| 1. Executable Volume | n ≥ 150 venue-matched paper fills across ≥ 10 game-days | < 30 fills over 14 full days (< 2.1 fills/day = dead distraction) |
| 2. Adverse Pickoff Drift (Δpickoff) | Mean ≤ +1.50pp AND 95% day-clustered upper CI ≤ +2.00pp | Mean > +2.00pp at n ≥ 45 fills (matches Nov 11 Kalshi kill bar) |
| 3. Closing Consensus Markout | Day-clustered mean ≥ +1.50c with 95% lower CI ≥ +0.25c | Day-clustered mean ≤ 0.00c at n ≥ 50 fills, or 95% lower CI < −1.50c at n = 150 |
| 4. 30-Min Post-Fill Markout | Mean ≥ +1.00c /contract | Mean ≤ −0.50c /contract at n ≥ 50 fills (informed sweep signature) |
| 5. News-Window Pickoff Share | ≤ 12.0% of fills inside news/steam windows | > 25.0% of fills inside news/steam windows at n ≥ 45 fills |
| 6. Winner's Curse Gap | Filled drift within ≤ +1.25pp of Unfilled drift | Filled quotes suffer worse open-to-close drift than Unfilled quotes by > +2.50pp |

### Q5. Portfolio Ruling: Replacement, Complement, or Distraction?

**Ruling:** Making is NEVER a replacement for the taker path; it is a DISTRACTION today until NHL/NBA Taker wiring is complete, and only then a CONDITIONAL COMPLEMENT.

**Why Making Is a Distraction Right Now (Until 2 Taker Tasks Finish):**

Our only proven positive exchange prop study is NHL Shots on Goal as a Taker, where Novig was the #1 book on 12 of 19 sides (63%) vs. Kalshi (12%) in the Nov 9 NHL SOG study. Yet per docs/analysis/novig_exec_gate_2026-11-05.md, ev/novig/map.py and load_novig_legs are still hard-wired to 5 NFL stats only! Building a maker engine while our proven NHL SOG taker edge isn't even mapped into ev/novig/ is backwards.

The Addendum flags an unresolved discrepancy: NHL SOG coverage is 80.0% in the season archive vs. 38.9% on the Nov 11 live board. Fixing that live-board ingestion/mapping gap and banking the Novig shadow ledger nightly to GCS outranks all maker work.

**Why Taking Always Takes Priority Over Making on Novig:** Because pre-game taker fees on Novig are $0.00, any prop where Novig's ask already offers ≥ +2.5pp net edge over P_fair_floor must be taken immediately. Taking captures the edge with 100% fill certainty on favorable lines and 0% resting pickoff risk.

**Deterministic Daily Mode-Selection Rule (The 4-State Waterfall):** On every sweep pass, each candidate (game_key, player_norm, stat, line, side) is assigned to exactly one mode by deterministic code:

**STATE 1 — TAKE IMMEDIATELY (mode = TAKER):** If n_books >= 4, disp <= 0.06, fee.charged == 'WHEN_LIVE' ($0.00 fee), and P_fair_floor − P_novig_ask ≥ +0.025 (+2.5c net edge, with allow_wide_book_on_consensus = True so a wide bid never blocks a cheap ask) → Cancel any resting bid and execute Taker order immediately.

**STATE 2 — REST ONE-SIDED BID (mode = MAKER_PAPER):** If State 1 fails (P_fair_floor − P_novig_ask < +0.025, which holds on 99.2% of NFL candidates), AND all four conditions hold: (a) Novig's book is wide (yes_spread >= 0.08), (b) the prop is in an approved Tier-1/Tier-2 stat with P_model ≥ P_cons (or neutral c = 0) and |P_model − P_cons| ≤ 0.15, (c) our offset bid P_bid = ⌊P_fair_floor − δ⌋_{0.005} sits ≥ P_novig_bid (putting us at queue position Q = 0 without crossing the ask), and (d) the game is outside all Q3 blackout/news windows → Post one-sided resting bid on NovigPaperVenue.

**STATE 3 — WITNESS ONLY / SINK A (mode = WITNESS):** If Novig's book is already tight (yes_spread < 0.08, such as the 1.5–2.2% hold NFL lines) and neither side clears the Taker gate → Do not trade on Novig; include Novig in the Sink A outlier scanner to snipe lagging retail books (FanDuel, DraftKings, BetMGM, Caesars) when Novig moves first.

**STATE 4 — OFF (mode = ABSTAIN):** If n_books < 4, disp > 0.06, |P_model − P_cons| > 0.15, or inside an active injury/lineup blackout window → Pull all quotes and abstain.
