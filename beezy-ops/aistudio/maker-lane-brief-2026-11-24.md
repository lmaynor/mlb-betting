# Consult brief — a compounding market-making lane on Kalshi, ProphetX, and Novig (2026-11-24)

## Luc's direction (Nov 24, 2026, in substance)

Our quoting is too conservative: we only post when the edge is so large nobody takes the other side. Luc directs a higher risk tolerance — accept thinner per-fill edge (fractions of a percent) in exchange for far more fills across the full market surface (game lines, totals, spreads, ladders, props), with **all three venues developed as active lanes in parallel** (Kalshi, ProphetX, Novig — not a pick-one-venue exercise), treated as a compounding exercise: small edge × thousands of fills × recycled bankroll, aimed at the mission hurdle of $500/month in sustained combined net profit (binding since Nov 16, 2026; the ~$500/mo fast data feed unlocks only after the business covers it). The open empirical question is whether our one clean adverse-selection result survives quoting 1–2c closer to consensus; Luc wants that measured with an offset ladder, not assumed. CONSULT AND DESIGN ONLY — no build is authorized by this brief, and any live micro-stake step needs Luc's explicit go at its gate.

## Step-1 evidence (measured Nov 24, 2026, by the coordinator; full memo: maker-diagnosis-2026-11-24.md, attached in pack)

### A. NOV-03 Novig maker study — clean fills, almost no volume (bank: gs://concrete-crow-445205-m4-mlb-data/Novig/maker_study/; metrics by the study's own code, ev/novig/maker_study.py; pre-reg RUL-20261112)

Design: one-sided passive paper bids on Novig, anchored at min(≥4-book leave-Novig-out consensus, EB logit blend) minus an offset with a hard 3.0c floor (typical realized ~4.9c after dispersion/time/news surcharges), wide books only (spread ≥ 8c), ~$5 liability per quote, $1,000 notional paper bankroll. Day 11 of the Nov 14–28 window; this brief does not touch the running study.

| Measure | Value |
|---|---|
| Quotes / filled orders | 336 / 31 (9.2%; every fill partial) |
| Contracts filled | 12.95 of 3,758 intended (**0.34%**) |
| Paper cost deployed | $5.60 total |
| Pickoff drift | **−0.19pp**, CI [−1.04, +0.65] (bar ≤ +1.50pp) ✓ |
| Closing markout | **+4.93c/contract**, CI [+3.92, +5.94]; 30/30 fills positive |
| Markout +30m / +5m | +4.55c / +4.74c |
| News-window pickoff share | 0.0% |
| Winner's-curse gap | −0.65pp (fills drifted *less* than unfilled quotes) |
| Promotion bars | **5 of 6 pass**; volume fails (30 usable fills / 9 game-days vs 150 / ≥10 required) and cannot pass by Nov 28 at ~2.8 fills/day |
| Kill bars | None tripped |

All 31 fills are NHL shots on goal; NFL/NBA/saves quotes never filled. **The bank recorded no settlements: realized P&L does not exist in this evidence.** p_novig_close captured on 0/31 fills (same-book CLV unmeasurable). Quotes die young: median lifetime 14.4 min (~15-min TTL), and 290 of 315 cancels are `reference_snapshot_stale` — the anchor snapshot aging out, not adverse price movement. Closing markout is partly mechanical (buy ~4.7c under consensus, consensus static ⇒ markout ≈ discount); the informative results are the near-zero drift and the negative winner's-curse gap. Scale reference: the Kalshi resting seat killed earlier measured +6.71pp pickoff drift.

### B. NEW — the discount gradient (same bank, computed for this brief)

Fill probability by entry discount (consensus at post minus our price):

| Bucket | Quotes | Order fill rate | Contract fill-through | Fills | Drift | Closing markout |
|---|---|---|---|---|---|---|
| 3–4c | 9 | **33.3%** | **7.51%** | 3 (2 days) | +0.08pp [−0.43, +0.58] | +3.11c |
| 4–6c | 245 | 10.6% | 0.21% | 25 (9 days) | −0.33pp [−1.37, +0.71] | +5.05c |
| >6c | 82 | 2.4% | 0.01% | 2 (2 days) | +1.11pp | +6.14c |

The gradient is steep and monotone — price distance, not counterparty absence, is the volume constraint. The 3–4c rung shows no pickoff but is n=3. **Nothing below 3.0c has ever been quoted** (config floor, ev/novig/maker.py DELTA_FLOOR = 0.030); the 1–2c region is unobserved. Buckets are observational (post-time consensus), not randomized arms.

### C. Kalshi books — AUT-13 probe (bank: gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe/; 60,486 samples, Nov 22–23 full slates + partial Nov 24)

4,202 unique NBA contracts sampled in the T−4h→T−15m window: 99.7% ever showed an ask; **95.3% ever showed ≥ $25 ask size**; 61.3% of samples two-sided; median spread **2c** (55.6% ≤ 2c). By family (median spread / median ask $ at touch / samples with ask ≥ $25): game moneyline 1c / $3,512 / 60.8% (34 contracts); game spread 1c / $34 / 52.1%; game total 1c / $28 / 50.5%; points 2c / $23 / 49.1%; rebounds 4c / $2 / 25.5%; threes 3c / $1 / 31.1%. Game lines are the deep surface; rebounds/threes are thin at the touch. This contradicts the old AUT-10 record (589 signals, 0 fills, mostly REJ_NO_BOOK via a mapping layer) — direct reads find books nearly everywhere in-window. The probe's admission bar #2 (≥50% of sampled contracts with ≥$25 ask, both days) reads 39–41% per sample-row but 95.3% per unique contract; the Dec 2 checkpoint owns that verdict. NOT measured: NHL (no Kalshi SOG series exists; saves cut by ruling), NFL, depth beyond the best level, depth at prices *we* would post, in-game books, fees (null in 60,486/60,486 payloads).

### D. The counterweight — informed flow is measured on these venues

RFQ combo flow (rfq-review-dossier-2026-11-23.md, G-3): creator-selected NCAAF moneyline favorites hit at **0.882** selected-side; creator-selected overs at **0.788 vs a 0.517 raw rate**. ROTTEN_LEG_V2 banked validation (rfq-prelock-staging-2026-11-24.md): flagged legs' NO prices overconfident by **19.6 / 16.2 / 8.7pp** vs unflagged on holdout (calibration prong met at every θ) while flagged slices were profitable +0.17..+0.20/contract (PnL prong failed at every θ) — prongs conflict, hard-block bar unmet, V2 held shadow-only by Luc Nov 24. The Novig seat's clean result was earned passive, single-market, consensus-anchored, in one prop family; combo flow is the opposite seat (counterparty picks legs, size, and moment). Both facts are load-bearing.

### E. Venue economics (documents cited in the memo)

- **Novig** (docs.novig.com/fees, re-confirmed live Nov 24): fee = c·P·(1−P)·N. **Makers pay 0** and earn a **Maker Credit of 25% of the taker fee** (eff. Oct 22, 2026; ≈ +0.37c/contract on a live fill at P = 0.535). Pregame taker flow free both sides; live straights c = 0.06 (max 1.50c); RFQ/parlay c = 0.10 (max 2.50c). Taker Rebate Program from Dec 1, 2026: tiers on trailing-30d Effective Volume (Σ contracts·P·(1−P); maker fills count toward EV, earn no rebate); Tier 1 = $100K EV ≈ 400K contracts at 50¢ → 5% straight / 10% parlay taker-fee rebate; Tier 3 = $10M EV → 15% / 20%. At our current scale EV ≈ $3/month — a scale-end property, not a launch input.
- **Kalshi** (official fee schedule eff. Jul 7, 2026; kalshi-rfq-mechanics-2026-11-10.md): maker fee roundup(0.0175·C·P·(1−P)), max **0.44c/contract** on singles (combos KXMVE multiplier 2 → max 0.875c); as notional share ≈ 1.75%×(1−P) — ~0.88% at P = 0.50, which exceeds the thinnest net-edge rows in §F before any adverse selection. No cancel or settlement fees. Liquidity Incentive Program and designated-MM program exist (CFTC filings via third-party summaries); eligibility of our markets is **not** in any official public doc we have.
- **ProphetX** (autopilot-venue-facts-novig-prophetx-2026-11-15.md; help center via Covers, Nov 2026): straights **2% of net gains per market**, parlays 0%. No maker/taker split documented in our sources; the memo itself flags re-verification before pricing use. Structurally the friendliest model for high-turnover thin-edge quoting (fee on net market gains, never on turnover) — and our least-verified venue: **zero banked book data**; production keys landed and login-verified Nov 24, 2026.

### F. Compounding arithmetic (computed; net edge = after fees/credits and adverse-selection losses)

Monthly profit: $25K turnover → $62 / $125 / $250 at 0.25% / 0.50% / 1.00% net; $50K → $125 / $250 / **$500**; $100K → $250 / **$500** / $1,000; $250K → $625 / $1,250 / $2,500. The $500 hurdle = $200K @ 0.25%, $100K @ 0.50%, or $50K @ 1.00%, summable across lanes. Fills for $100K turnover: 20,000/mo at $5 average fill notional; 4,000/mo (~133/day) at $25; 2,000/mo at $50. Study-implied scale gap: ~2.8 fills/day observed vs ~133/day needed at $25 — ~48×, to be found across closer offsets (fill-through 0.34% overall vs 7.51% at 3–4c implies ~53K vs ~1.16M intended contracts for the same 4,000 filled), wider surface, longer quote life, and larger size. No single lever in evidence delivers it alone.

### G. Lane sketches (director's cut — Neon is asked to rule on architecture in (a), not to ratify these)

- **Kalshi lane — volume surface:** game lines + points props (proven depth) for singles quoting; RFQ combos under the existing Window 1/2 governance. Constraint: maker fee load (~0.9% of notional at mid prices). Unknown: depth at our prices; LIP eligibility.
- **Novig lane — proven anchor:** only measured clean fills; zero maker fee + Maker Credit; NHL props home turf. Constraint: thin, wide books; no settlement capture yet; study ends Nov 28 and any successor is a new pre-registration.
- **ProphetX lane — unmeasured, friendliest fees:** sports-native surface, net-gains fee model. Constraint: zero book evidence; first deliverable is an AUT-13-style probe, not quotes.

## Questions for Neon

(a) **Parallel three-lane architecture.** Given §§A–G, how should the three lanes run in parallel: what role does each lane own (by market type — which lane leads for game lines, totals, spreads, ladders, player props, combos), how should capital and quoting effort split across lanes at our scale, in what order should build effort land, and what **per-lane proof bars** should each lane be judged by (the lanes' evidence bases differ by an order of magnitude — should their bars differ too)? Venue elimination is off the table by the owner's direction; sequencing and role differentiation are the questions.

(b) **Offset ladder design.** Design the experiment that answers the owner's question: which offset rungs (candidate set: 1c, 2c, 3c, and the incumbent 4–6c formula as control), on what population (venue, families, book-width strata), quoted how (simultaneous rungs on split population vs sequential windows — address contamination and comparability), with what **per-rung drift/markout bars** (promotion, kill) and what **sample sizes** per rung before a rung's net edge can be distinguished from 0.25% of turnover. Use §B's gradient as the prior and §D as the adverse-selection prior. State what result would make you rule that sub-3c quoting is unsafe at any size.

(c) **Surface and quote-lifetime rules.** Which families on which lanes enter the quoting surface first (use §C's depth table and §A's family record — note all Novig fills were NHL SOG while Kalshi's depth is NBA game lines), and what refresh/staleness policy replaces the incumbent one (15-min TTL; 290/315 cancels on `reference_snapshot_stale`; filled quotes filled in ~6 minutes) so quotes live long enough to meet flow without leaving stale prices exposed into news? Address pregame vs live windows per venue, given Novig's fee asymmetry (pregame free, live carries the Maker Credit) and the probe's pregame-only Kalshi evidence.

(d) **One-sided vs two-sided quoting at our scale.** NOV-03 quoted one-sided passive bids only, anchored under consensus. Under the compounding frame, when (if ever) should a lane quote two-sided — posting both bid and ask around our fair — given inventory risk, our bankroll scale, and the fee structures in §E (Kalshi maker fee on both legs of a round trip; Novig zero maker fee; ProphetX net-gains model)? If two-sided quoting belongs anywhere first, where and under what inventory limits?

(e) **Settlement capture as a hard prerequisite.** NOV-03 banked no settlements, so the portfolio's only maker evidence contains no realized P&L. Specify the minimum settlement/outcome capture (per fill: outcome, settlement price, realized P&L, fees/credits actually assessed) that must be live **before** any new quoting window — paper, shadow, or micro-stake — opens on any lane, and how realized P&L should be reported alongside markout so the two can never be conflated again. Is there any lane where you would waive this? If so, why?

(f) **Size scaling and inventory caps.** Under the compounding frame and a bankroll that must also respect the mission's risk posture, design the size path: starting size per quote, the fill-evidence milestones that earn size increases, per-market / per-game / per-lane inventory caps, and the aggregate daily-loss or drift-based circuit breakers. Use §F's fills-needed table — which average fill notional should the design target first ($5 / $25 / $50), and what does that choice imply for quote count and monitoring load?

(g) **Promotion and kill bars for a first live micro-stake step.** Design the gate for the first real-money step on whichever lane earns it first: entry bars (which paper/shadow results, over what sample, with what realized-P&L requirement given (e)), stake caps, kill criteria (drift, markout, realized loss, operational), and the review cadence. The gate is designed here; opening it needs Luc's explicit go, and nothing in this brief pre-authorizes it. Also rule on whether the NOV-03 promotion/kill framework (RUL-20261112 bars, §A) carries over, is amended, or is replaced for the multi-lane design.

(h) **Interaction with Window 1 RFQ and the Dec 2 checkpoint.** The Kalshi lane shares a venue, a fair-value engine, and calendar with two governed efforts: the Window 1 RFQ combo operation (pre-registration locked Nov 19, 2026; Nov 24 ratifications locked the $10-preview exclusion, the spam flag, and V2 shadow-only status; recorder provisioning is the open step) and the Dec 2 own-bettor redesign checkpoint (where the AUT-13 probe readout, §C, is already an input). Rule on sequencing: what must not compete with Window 1's start, what the maker lane may reuse from the RFQ machinery (anchor, calibration, trust book) versus must build separately, and whether the Dec 2 checkpoint is the right venue for this consult's output to land or whether the maker lane needs its own dated gate.

## Standing context

Master prompt + context pack (pack-2026-11-24-maker.md, containing this brief and the full diagnosis memo with all evidence tables) attached. Prior relevant rulings in the record: RUL-20261112 (NOV-03 pre-registration; study window closes Nov 28, 2026, untouched by this consult); RUL-20261122 own-bettor redesign (Dec 2 checkpoint; AUT-13 probe was its Step 1); Window 2 RFQ pre-registration locked Nov 19, 2026 with Nov 24 ratification addendum; the Nov 24 non-main-lines ruling (RUL-20261124) on probability-space guards is adjacent but separate — this consult is about making, not the taker officials surface. Gated windows stay gated: NOV-03 to Nov 28, AUT-01 scoring Dec 1, PRD-04 reads Nov 24 / Dec 16. Anything not in this brief or the pack: answer "not in pack" rather than guessing.
