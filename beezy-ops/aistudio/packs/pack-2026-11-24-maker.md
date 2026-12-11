# Beezy context pack — 2026-11-24 (maker lane consult)

Assembled Nov 24, 2026 for the market-making lane consult. Upload with the MASTER-PROMPT. Contents: Part 1 is the consult brief (maker-lane-brief-2026-11-24.md) with the questions for the reviewer; Part 2 is the full diagnosis memo (maker-diagnosis-2026-11-24.md) with every evidence table the brief cites. Self-contained: anything not in this pack is "not in pack."

---

# PART 1 — CONSULT BRIEF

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


---

# PART 2 — DIAGNOSIS MEMO (full evidence)

# Maker-lane diagnosis — quoting the bid-ask spread on Kalshi, ProphetX, and Novig (2026-11-24)

Prepared Nov 24, 2026 (coordinator, read-only; no running system touched — the NOV-03 study window closes Nov 28 untouched, the RFQ recorder work is untouched, no code changed). Every figure below is verified from banked data or a cited document; anything not verified is labeled a gap, not estimated.

## Plain-language summary

**What we asked:** can we make money the way a financial-market maker does — post our own bid and ask prices on the prediction-market exchanges, keep a small edge on every fill, and let thousands of small fills compound into the $500/month the mission needs?

**What the evidence says:**

1. **The one place we have actually quoted, we quoted well.** The Novig paper study (NOV-03) has run 11 of its 14 days. Its fills were bought an average of 4.9 cents per contract below what the rest of the market agreed the contract was worth at the close, all 30 measurable fills were on the right side of the closing price, and — the result the study was built to test — the market did **not** move against us after we were filled. Five of the study's six pre-registered promotion bars pass today. The one failure that kills most market making, being picked off by better-informed traders, did not happen at our current prices.
2. **But we barely traded.** 336 quotes produced 31 filled orders and $5.60 of total paper cost. Every fill was a partial sliver: 12.95 contracts filled out of 3,758 intended (0.34%). The study's volume bar (150 fills) cannot be reached by Nov 28 at the current ~2.8 fills/day. And the study bank recorded **no settlements**, so there is no realized profit number anywhere in this evidence — only proof that we buy at good prices.
3. **The fill rate is a steep function of how close we quote.** New breakout from the study bank (below): quotes priced 3–4c under consensus filled 33% of orders and 7.5% of intended contracts; quotes at 4–6c under filled 10.6% of orders and 0.21% of contracts; quotes beyond 6c under almost never filled (2.4% / 0.01%). Luc's diagnosis — we only get filled when the edge is so large nobody else wants the other side — is visible in our own data. What is *not* in the data: anything quoted closer than 3c under consensus. The study's config has a hard 3.0c floor, so the 1–2c offsets Luc asks about have never been tried. The closest observed rung (3–4c, only 3 fills) shows no pickoff, but n=3 proves nothing either way.
4. **Kalshi's books are real and much deeper than the old bettor believed.** The AUT-13 probe (Nov 22–24, 60,486 book samples) found two-sided books on 61% of in-window samples, a 2c median spread, and 95% of sampled contracts showing at least $25 of ask size at some point in their pre-game window. Game lines are the deepest surface (1c median spreads). The old AUT-10 record (589 signals, 0 fills, mostly "no book found") is not reproduced by direct book reads — the probe memo's own caution stands: either liquidity arrives by game day or the old check was broken.
5. **The counterweight is also real.** In RFQ combo flow, the other side demonstrably knows things: legs creators select hit at 0.882 (NCAAF moneyline favorites) and 0.788 (NCAAF overs) against a 0.517 raw rate. Informed flow exists on these venues; the Novig result says it did not reach *our* seat at *our* prices in *NHL shots on goal*. Generalizing that to every venue and market is exactly what must not be assumed.
6. **Fee structures differ enough to shape lane design.** Novig charges makers nothing and pays a Maker Credit (25% of the taker fee) when a resting order is hit live; pregame taker flow is free. Kalshi charges makers a small formula fee (max ~0.44c/contract on singles) — small in cents, but at mid prices that is ~0.9% of traded notional, larger than the thinnest edge rows in the compounding table, so Kalshi quoting must earn its edge *after* that load. ProphetX charges 2% of net gains per market (straights), which is structurally the friendliest model for high-turnover thin-edge quoting — and the venue we know least about, with zero banked book data.

**Where the opportunity is real:** a quoting lane anchored to our multi-book consensus, run in parallel on all three venues with venue-specific roles (per Luc's direction), is supported by the only direct evidence we have. **Where it is unproven:** realized profit (never measured), fills at 1–2c offsets (never quoted), Kalshi and ProphetX quoting (never done), and fill size at any venue (the study's fills were slivers, for reasons — queue position, quote lifetime, Novig's thin books — the bank cannot separate).

## Owner's direction (Luc, Nov 24, 2026, in substance)

Our quoting is too conservative — we only post when the edge is so large nobody takes the other side. Luc directs a higher risk tolerance: accept thinner per-fill edge (fractions of a percent) in exchange for far more fills across the full market surface — game lines, totals, spreads, ladders, props — on all three venues, each developed as an active lane, treated as a compounding exercise: small edge × thousands of fills × recycled bankroll, aimed at the $500/month mission hurdle. The open empirical question is whether the study's zero-adverse-selection result survives quoting 1–2c closer to consensus; that is to be measured with an offset ladder, not assumed. Real money still needs Luc's explicit go; this diagnosis and consult design the gates, they do not open them.

## 1. NOV-03 Novig maker study — full interim evidence

Sources: bank `gs://concrete-crow-445205-m4-mlb-data/Novig/maker_study/` (1,285 chunks, 497 run summaries, 0 bank errors, downloaded and parsed Nov 24, 2026; final quote states = last state per order, the bank's own loader semantics); metric math = the study's own `compute_metrics` / `evaluate_study` in `~/workspace/mlb-betting-aut10/ev/novig/maker_study.py`; quoting config in `~/workspace/mlb-betting-aut10/ev/novig/maker.py`; pre-registration RUL-20261112 (`~/workspace/beezy/profitability/argon-novig-market-making-VERBATIM-2026-11-12.md`). Window Nov 14–28, 2026; this is day 11. Data runs through the last banked firing Nov 25, 02:58 UTC; fill game-days Nov 14–24 (9 days).

Study design (from code): one-sided passive paper bids on Novig, anchored at min(≥4-book leave-Novig-out consensus, EB logit blend) minus an offset of max(3.0c floor, 2.5–3.5c base by stat + 0.50 × cross-book dispersion + time and news surcharges); only in wide books (Novig spread ≥ 8c); ~$5 notional liability per quote; $1,000 notional paper bankroll.

### 1.1 Activity

| Measure | Value |
|---|---|
| Quotes posted | 336 |
| Filled orders | 31 (9.2% of orders; every fill PARTIAL) |
| Cancelled | 286 final states (312 in run summaries) |
| UNKNOWN (never reconciled, never re-quoted, by design) | 19 (5.7%) |
| Intended contracts | 3,758 |
| Filled contracts | 12.95 (**0.34%** fill-through) |
| Mean filled per filled order | 0.42 contracts vs 121 intended |
| Quotes per filled order | 10.8 |
| Total paper cost of fills | **$5.60** ($5.55 on the 30 fills with usable closes) |
| Markout-implied value at T−15m close | +$0.51 on that $5.55 (a price-quality measure, not profit) |

Population: NHL SOG 279 quotes, NHL saves 14, NFL 36 (receiving yards 16, rushing yards 11, receptions 9), NBA 7 (threes 5, rebounds 2). **All 31 fills are NHL SOG.** Zero fills in any other family.

Quote lifetime is short by design and by trigger: median post-to-end 14.4 minutes (p90 15.0, max 35.5 — a ~15-minute TTL); filled quotes were filled in a mean of 5.7 minutes (range 2–12). Cancel reasons: `reference_snapshot_stale` on 290 of 315 recorded cancels (22 more combined with TTL expiry) — quotes die because the reference snapshot ages out, not because prices moved against them.

### 1.2 Quality (the pre-registered measurements; n=30 fills with usable T−15m closes, 9 game-days; CIs day-clustered per the study's own code)

| Metric | Value | Promotion bar | Pass? |
|---|---|---|---|
| Pickoff drift | **−0.19pp**, CI [−1.04, +0.65] | mean ≤ +1.50pp, upper CI ≤ +2.00pp | ✓ |
| Closing markout | **+4.93c/contract**, CI [+3.92, +5.94]; 30/30 positive (min +0.94c, max +10.95c) | mean ≥ +1.50c, lower CI ≥ +0.25c | ✓ |
| Markout +30m | +4.55c | mean ≥ +1.00c | ✓ |
| Markout +5m | +4.74c | (reported, no bar) | — |
| News-window pickoff share | 0.0% (0/31) | ≤ 12% | ✓ |
| Winner's-curse gap | −0.65pp (filled quotes drifted *less* adversely than unfilled, +0.46pp mean on 250 unfilled with closes) | ≤ +1.25pp | ✓ |
| Volume | 30 usable fills / 9 game-days | ≥ 150 fills / ≥ 10 game-days | ✗ |

No kill bar is tripped; the day-7 early-kill check is due and survived on every quality dimension. The volume kill bar (<30 fills over 14 days) sits at 31 filled orders — just above the tripwire on the order count, at 30 on the usable-close count.

Honest caveats, stated in the readout and repeated here: the closing-markout figure is partly mechanical (buy ~4.7c under consensus; if consensus does not move, markout ≈ the discount). The genuinely informative results are the near-zero drift and the negative winner's-curse gap. For scale, the Kalshi resting seat whose failure killed that program measured +6.71pp of pickoff drift — a different world from −0.19pp.

### 1.3 NEW — fill rate and quality by entry-discount bucket (computed Nov 24, 2026 from the same bank)

Entry discount = leave-Novig-out consensus at post minus our price, in cents. This is the closest thing in the data to the offset ladder Luc asks for.

Quotes (fill probability by how far under consensus we sat):

| Discount bucket | Quotes posted | Filled orders | Order fill rate | Intended contracts | Filled contracts | Contract fill-through |
|---|---|---|---|---|---|---|
| <4c (observed range 3.0–4.0c) | 9 | 3 | **33.3%** | 96 | 7.21 | **7.51%** |
| 4–6c | 245 | 26 | 10.6% | 2,682 | 5.66 | 0.21% |
| >6c | 82 | 2 | 2.4% | 980 | 0.08 | 0.01% |

Fills (quality by the discount actually obtained; n=30 with usable closes):

| Discount bucket | Fills | Game-days | Mean discount | Pickoff drift | Closing markout |
|---|---|---|---|---|---|
| <4c | 3 | 2 | 3.18c | +0.08pp, CI [−0.43, +0.58] | +3.11c, CI [+2.85, +3.36] |
| 4–6c | 25 | 9 | 4.73c | −0.33pp, CI [−1.37, +0.71] | +5.05c, CI [+3.90, +6.21] |
| >6c | 2 | 2 | 7.25c | +1.11pp, CI [+0.27, +1.95] | +6.14c, CI [+6.01, +6.27] |

All markouts positive in every bucket. Read this carefully:

- The **fill-probability gradient is steep and monotone**: moving from the 4–6c mass to the 3–4c rung multiplied order fill rate ~3× and contract fill-through ~36×. Most of the study's volume problem is price distance, not absence of counterparties.
- The **3–4c rung shows no adverse selection** (drift ≈ 0, markout +3.11c on all 3 fills) — but it is 3 fills on 2 days. It is a reason to test closer offsets, not evidence they are safe.
- **Nothing below 3.0c exists in the data.** `DELTA_FLOOR = 0.030` in `ev/novig/maker.py` makes sub-3c offsets unquotable in the current config, and the surcharge formula (dispersion, time, news) pushes the typical quote to ~4.9c (observed quote discounts: min 3.03c, median 4.94c, mean 5.85c, max 13.74c). The 1–2c region Luc asks about is unobserved territory, by construction.
- Bucket membership is measured against post-time consensus; the <4c quotes are ones where the floor bound and surcharges were ~zero, not a separately randomized arm. Treat the gradient as observational, not experimental.

### 1.4 What the study bank cannot say

- **No settlements or game outcomes were banked.** Realized P&L does not exist in this data and is not estimated here. Whether the 31 positions won is unrecorded.
- `p_novig_close` was captured on **0 of 31 fills** — same-book CLV is unmeasurable.
- 1 of 31 fills (William Karlsson) lacks a closing consensus and drops out of drift/markout.
- The 19 UNKNOWN orders were never reconciled; the true fill count is a floor.
- Markout quality rests on the leave-Novig-out consensus capture; if that reference is biased, markouts inherit the bias.
- Why fills are slivers (queue position vs Novig book thinness at our price vs partial-fill mechanics) cannot be separated from this bank.

## 2. Kalshi book evidence — AUT-13 liquidity probe (Nov 22–24, 2026)

Sources: bank `gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe/` (60,486 book samples, 63 sample timestamps, downloaded and parsed Nov 24, 2026); design and admission bar in `~/workspace/beezy/kalshi-liquidity-probe-2026-11-22.md`. The probe read the public book (best bid/ask and best-level sizes only) every 15 minutes inside the T−4h to T−15m pre-game window, on the Nov 22 and Nov 23 NBA slates (the Nov 24 partition is a partial morning slice — the probe hard-stopped at 08:00 UTC — and is not comparable to the full days). Families: KXNBAPTS, KXNBAREB, KXNBA3PT, plus pivots KXNBAGAME, KXNBASPREAD, KXNBATOTAL.

### 2.1 Pooled in-window results (58,975 in-window samples; 4,202 unique contracts)

| Measure | Value |
|---|---|
| Contracts ever showing any ask in-window | 99.7% (4,191 of 4,202) |
| Contracts ever showing ≥ $25 ask size in-window | **95.3%** (4,004 of 4,202) |
| Samples with a two-sided book | 61.3% |
| Samples with ask size ≥ $25 | 39.4% |
| Samples with both sides ≥ $25 | 21.9% |
| Spread (two-sided samples) | median **2c** (p25 1c, p75 6c); 55.6% ≤ 2c; 74.1% ≤ 5c |

Per full day: Nov 22 — 42 events, 63.0% two-sided, 41.1% of samples with ask ≥ $25. Nov 23 — 60 events, 60.9% two-sided, 39.0%.

### 2.2 By family (in-window samples)

| Family | Contracts | Two-sided | Ask ≥ $25 (samples) | Median spread | Median ask size ($) | Median bid size ($) |
|---|---|---|---|---|---|---|
| NBA game moneyline (KXNBAGAME) | 34 | 62.0% | 60.8% | 1c | 3,512 | 7,162 |
| NBA game spread (KXNBASPREAD) | 564 | 58.7% | 52.1% | 1c | 34 | 148 |
| NBA game total (KXNBATOTAL) | 526 | 57.6% | 50.5% | 1c | 28 | 235 |
| NBA points (KXNBAPTS) | 993 | 76.9% | 49.1% | 2c | 23 | 15 |
| NBA rebounds (KXNBAREB) | 1,046 | 59.2% | 25.5% | 4c | 2 | 6 |
| NBA threes (KXNBA3PT) | 1,039 | 52.1% | 31.1% | 3c | 1 | 7 |

Game lines are the deep, tight surface (1c spreads; moneyline depth in the thousands of dollars at the touch, on a small 34-contract slate sample). Points is the deepest prop family. Rebounds and threes are materially thinner — median ask size at the touch is $1–2, which caps how much size a quoter can expect to trade there regardless of price.

### 2.3 Against the old bettor's record and the probe's admission bar

AUT-10 (the old paper bettor) recorded 589 signals and 0 fills, mostly REJ_NO_BOOK, looking for resting books through a mapping layer (`~/workspace/beezy/aut-10-ownbettor-paper-operation-2026-11-16.md`). The probe's direct reads contradict that record: in the real pre-game window, books exist on essentially every contract. The probe memo's own caution is the honest read: either liquidity genuinely arrives by game day (the old bettor judged stale morning snapshots) or the old book check was broken. Either way, "Kalshi has no books" is no longer a supported claim.

The ruling's admission bar #2 asks for ≥50% of sampled contracts showing ≥$25 of ask size in-window on both days. The bank supports two readings and they disagree: per sample-row, 41.1% / 39.0% on the full days (below 50%); per unique contract ever-in-window, 95.3% (above). The Dec 2 checkpoint owns the verdict; this memo presents both readings without pre-judging which unit the bar intends.

### 2.4 What the probe did NOT measure (evidence gaps)

- **NHL: nothing.** Kalshi lists no shots-on-goal series (verified in the AUT-11 mapping work) and saves were cut by the ruling as too thin to bet into — unmeasured, not measured-thin.
- **NFL and all non-NBA surfaces:** not probed. (Kalshi futures are banked daily under BNK-14, but futures books are not game-day quoting evidence.)
- **Depth beyond the touch:** only best-level sizes were recorded. A quoter joining or improving the touch cares about the queue ahead and the second level; neither exists in this bank.
- **Depth at off-consensus prices:** the probe reads the existing touch. It says nothing about how much size would trade against a *new* quote placed 1–2c inside or outside the current market — the maker question proper.
- **In-game windows:** pre-game only (T−4h to T−15m).
- **Fees:** the probe's fee fields were null in 60,486 of 60,486 rows (Kalshi's live payloads do not carry them). All Kalshi fee figures in §4 come from the published fee schedule, not the probe.

## 3. The counterweight — informed flow in RFQ combos

Source: `~/workspace/beezy/rfq-review-dossier-2026-11-23.md` (G-3), measured on the settled demo-tape population behind the Window 2 pre-registration (`~/workspace/beezy/rfq-window2-preregistration-2026-11-19.md`).

- Creators stack the legs that hit: **NCAAF moneyline favorites chosen by creators hit at 0.882** (selected-side), and **NCAAF overs at 0.788 selected-side against a 0.517 raw over rate**. The legs that go unpriced are not a random sample; they are selected precisely because they hit. A default priced off raw family frequencies would systematically overpay for the other side.
- The ROTTEN_LEG_V2 validation (banked, Nov 24; `~/workspace/beezy/rfq-prelock-staging-2026-11-24.md`) sharpens the point and complicates it: flagged legs' NO prices were overconfident versus unflagged by **19.6 / 16.2 / 8.7pp** at the three tested thresholds on holdout (the calibration prong, met at every θ) — yet the flagged slices were *profitable* (+0.17 to +0.20 per contract; the PnL prong failed at every θ). The prongs conflict; the hard-block bar was not met; Luc held V2 shadow-only in the Nov 24 ratifications.

What this means for a maker lane: adverse selection on these venues is real and measurable in combo flow, where the counterparty picks the legs, the size, and the moment. The Novig study's clean result was earned in a different seat — passive, single-market, anchored under a multi-book consensus, in one prop family. Both facts belong in the design; neither cancels the other. The offset ladder (§1.3, brief question (b)) is how the lane finds out where the Novig seat's protection ends.

## 4. Venue economics — fees, credits, rebates

### 4.1 Novig

Source: `~/workspace/beezy/autopilot-venue-facts-novig-prophetx-2026-11-15.md` (from docs.novig.com/fees, official), with the formula and the 0.06 live coefficient re-confirmed on the live fees page Nov 24, 2026 (page modified 2026-11-24T21:40Z), and the Taker Rebate Program terms at docs.novig.com/taker-rebate-program (read Nov 24, 2026).

- Trading fee = c × P × (1−P) × N per fill, exact to sub-cent amounts, no minimum.
- **Makers pay no fee.** Makers may earn a **Maker Credit of 25% of the taker fee collected** (effective Oct 22, 2026). On a live fill at the study's typical price (P = 0.535), the taker fee is 1.49c/contract, so the credit is worth ≈ **0.37c/contract** to the maker (computed from the documented formula). Pregame taker flow pays no fee, so pregame fills earn no credit; the credit is a live-window revenue leg.
- Takers: pregame straight trades are **free for both sides**; live straights c = 0.06 (max 1.50c/contract at 50¢); RFQ/parlay contracts c = 0.10 regardless of liveness (max 2.50c/contract).
- **Taker Rebate Program** (from Dec 1, 2026): rebate on *taker* fees by trailing-30-day Effective Volume, EV = Σ contracts × P × (1−P). Maker fills count toward EV but earn no rebate. Tier 1 at $100K EV (≈ **400,000 contracts at 50¢** in 30 days): 5% back on straight taker fees, 10% on parlay. Tier 2 at $1M EV: 10% / 15%. Tier 3 at $10M EV: 15% / 20%. Paid monthly as cash; rates fixed through Nov 30, 2027 (CFTC filing). At the study's current scale (13 filled contracts a month) our EV is about $3 — the rebate is a scale-end feature, not a starter edge. It matters to lane design only as a reason the Novig lane's *taker* activity (e.g., hedging or crossing) gets cheaper if the lane ever reaches six-figure monthly EV.

### 4.2 Kalshi

Source: `~/workspace/beezy/kalshi-rfq-mechanics-2026-11-10.md`, from Kalshi's official fee schedule (kalshi.com/docs/kalshi-fee-schedule.pdf, effective Jul 7, 2026) and KalshiEX's Jul 12, 2026 RFQ fee amendment.

- Taker fee = roundup(0.07 × C × P × (1−P)); **maker fee = roundup(0.0175 × C × P × (1−P))**, charged only when a resting order executes; no fee to cancel; no settlement fee.
- Maxima at P = 0.50: taker 1.75c/contract, **maker 0.44c/contract**. As a share of traded notional the maker fee is 1.75% × (1−P): ~0.88% at P = 0.50, ~1.40% at P = 0.20, ~0.35% at P = 0.80. This is the load any Kalshi maker edge must clear before it is profit (see §5).
- Combos (KXMVE): maker multiplier 2 → 0.035 coefficient (max 0.875c/contract); an accepted RFQ quoter pays the same maker-equivalent. The Window 1/2 RFQ design already prices this in.
- Programs: a Liquidity Incentive Program (pays eligible members for resting orders in eligible markets, scored on size and distance from a reference price) and a designated Market Maker Program exist per CFTC filings as summarized by third parties in the mechanics memo; **whether the markets we would quote are eligible is not stated in any official public document we have** — a gap to close before counting program income.

### 4.3 ProphetX

Source: `~/workspace/beezy/autopilot-venue-facts-novig-prophetx-2026-11-15.md` (ProphetX help center as reported by Covers, Nov 2026).

- Straight trades: **2% trading fee on net gains per market**. Parlay trades: **0% on net gains**.
- The memo's own caution stands: treat 2%-on-net-gains as current and re-verify against the help center before pricing anything on it. Our sources document **no maker/taker split** for ProphetX, and no per-fill fee schedule. Direct help-center verification is an open gap.
- Structural note (interpretation, labeled as such): a fee levied on *net gains per market* rather than per fill is the friendliest of the three structures for a high-turnover, thin-edge quoting book, because losing fills inside a market offset winning ones before any fee is due, and the fee can never exceed 2% of what the market actually made. It is also the structure about which we have the least verified detail.

### 4.4 Fee load against the compounding rows (formula arithmetic, labeled)

Per-contract maker cost at P = 0.50, the worst case for the P×(1−P) formulas: Novig **0c** (plus up to +0.375c credit on live fills); Kalshi **0.44c** on singles (0.875c on combos); ProphetX **0c per fill** (2% of net market gains instead). A 0.5%-of-turnover net edge target at 50¢ prices is 0.25c per contract — *less than the Kalshi maker fee alone*. On Kalshi, the gross edge a quote must capture is therefore roughly fee (~0.9% of notional at mid prices) plus target net; on Novig pregame it is the target net plus nothing; on ProphetX it is the target net grossed up by at most ~2% of profits. Lane roles in §6 are assigned with this arithmetic in view.

## 5. Compounding arithmetic (assumptions labeled; all figures computed Nov 24, 2026)

Definitions: *turnover* = dollars traded (contracts × price) in a month. *Net edge* = profit kept per dollar of turnover **after** venue fees/credits and after adverse-selection losses — i.e., the rows below are targets for what is left, and §4.4 shows what gross capture each venue's fee load requires to leave them. No compounding of bankroll within the month is assumed; recycling winnings into size is a growth path, not an input.

### 5.1 Monthly profit = turnover × net edge

| Monthly turnover | 0.25% net | 0.50% net | 1.00% net |
|---|---|---|---|
| $25,000 | $62 | $125 | $250 |
| $50,000 | $125 | $250 | **$500** |
| $100,000 | $250 | **$500** | $1,000 |
| $250,000 | $625 | $1,250 | $2,500 |

The $500/month mission hurdle is reached at $200K turnover at 0.25%, $100K at 0.50%, or $50K at 1.00% — or any mix across the three lanes summing to the same product.

### 5.2 Fills needed to reach $100,000 of monthly turnover

| Average fill notional | Fills / month | Fills / day |
|---|---|---|
| $5 (the study's per-quote liability) | 20,000 | ~666 |
| $25 | 4,000 | ~133 |
| $50 | 2,000 | ~66 |

### 5.3 What the study's observed rates imply about quotes-needed

Measured study rates: 10.8 quotes posted per filled order; contract fill-through 0.34% overall (7.51% in the 3–4c bucket, 0.21% in the 4–6c bucket); ~2.8 filled orders/day across the whole study.

- To fill 4,000 contracts in a month (the $25-notional row at ~50¢ prices) at the study's overall 0.34% fill-through would require ≈ **1.16M intended contracts** posted; at the 3–4c bucket's 7.51% fill-through, ≈ **53K intended contracts**. The offset question is therefore not a refinement — at observed rates it is a ~20× lever on the quoting volume required, before any change in market surface or quote lifetime.
- The activity gap is equally stark: ~133 fills/day needed (at $25 average) versus ~2.8/day observed — roughly a 48× increase, to be found across some combination of closer offsets, more markets, longer quote life, and larger size per fill. No single lever in the evidence delivers 48× alone; the design question for Neon (brief) is the combination.
- Cross-check against observed edge: the study's fills carried +4.93c of closing markout on an average fill price near 53.5¢ — roughly 9% of price, gross of settlement reality (no settlements were banked). Luc's compounding frame does not need anywhere near that per fill; it needs 0.25–1.0% *net* to survive at 20–200× the fill count. Whether net edge compresses below 0.25% as offsets tighten is precisely the unmeasured quantity.

## 6. Surface inventory — what we have actually observed books for

Observed = our own banked or probe data contains that venue's book for that family. Anything else is unobserved, however confident we are the market exists.

| Venue | Observed books (source) | Quoted by us | Filled |
|---|---|---|---|
| Kalshi | NBA points / rebounds / threes props incl. milestone strikes; NBA game moneyline / spread / total (AUT-13 probe bank) | No (RFQ combo quoting is designed and governed under Window 1/2; the recorder is not yet provisioned) | No |
| Kalshi | Combo (KXMVE) RFQ flow — demo tape, 5,443 records (Oct 26, 2026) + replay populations | Designed (Window 2 machinery built) | Paper/replay only |
| Kalshi | Futures series (BNK-14 daily banking from Nov 19) | No | No |
| Novig | NHL SOG, NHL saves, NFL receiving/rushing/receptions, NBA threes/rebounds (NOV-03 study bank) | Yes — paper, one-sided bids | Yes — NHL SOG only (31 orders) |
| ProphetX | **None.** API/auth verified Nov 16 (`~/workspace/beezy/prophetx-api-check-2026-11-16.md`); production keys loaded and login-verified Nov 24, 2026 | No | No |

Not observed anywhere: NHL books on Kalshi (no SOG series exists; saves unprobed), NFL game books on Kalshi, any in-game book on any venue, book depth beyond the best level on any venue, and ProphetX books of any kind.

## 7. The three lanes — role, evidence, gaps, what it takes

Per Luc's direction, all three venues are developed as active lanes in parallel. They are not interchangeable: the evidence gives each a different natural job.

### 7.1 Kalshi lane — the volume surface

- **Role:** the compounding core for singles (game lines and points props, where depth is proven) and the already-governed RFQ combo operation (Window 1/2). The only venue where we have exchange-grade book data at scale.
- **Evidence:** probe §2 — 1c median spreads on game lines, $28–$3,512 median ask size at the touch by family, 95.3% of contracts ever showing ≥$25 ask in-window. Combo flow and its adverse-selection profile are measured (§3).
- **Costs:** maker fee up to 0.44c/contract on singles (0.875c combos) — the lane's gross capture must clear ~0.9% of notional at mid prices before profit (§4.4). Possible offset: Liquidity Incentive Program income, eligibility unverified.
- **Gaps:** depth beyond the touch; depth at *our* prices (nobody has ever posted a quote); NHL absent entirely; live quoting infrastructure is the own-bettor redesign's territory (Dec 2 checkpoint) and does not exist yet as a maker.
- **What it takes:** a quoting engine on the shared fair-value anchor, the offset ladder run in shadow/paper first, and sequencing that does not collide with Window 1's start or the Dec 2 checkpoint (brief question (h)).

### 7.2 Novig lane — the proven anchor

- **Role:** the lane with the only measured clean fills in the portfolio; NHL props are its home turf (it is the only venue where we have observed NHL SOG books at all). The natural first place to run the offset ladder, because the baseline at 3–6c is already measured there.
- **Evidence:** §1 in full — 5 of 6 promotion bars passing, zero pickoff at current offsets, the discount-bucket gradient.
- **Costs:** none on the maker side — zero maker fee, pregame taker flow free, Maker Credit on live fills (≈0.37c/contract at study prices). The Taker Rebate Program rewards *taker* volume at a scale ($100K EV/month) far above the lane's start; treat it as a later property of scale, not a launch input.
- **Gaps:** no settlement capture (the lane cannot yet prove a dollar of profit); books are thin and wide (mean spread at post 15.1c) — the width is the opportunity and the ceiling; fill size is slivers for unexplained reasons; the current study's scheduler ends Nov 28 and any successor design is a new pre-registration, not an edit.
- **What it takes:** settlement/outcome capture wired before any new window opens; an offset-ladder pre-registration spanning 1c/2c/3c/4–6c rungs; quote-lifetime rules that stop the stale-snapshot cancel cascade (§1.1) without leaving stale prices exposed to news.

### 7.3 ProphetX lane — the unknown with the friendliest fee model

- **Role:** the sports-native exchange lane: game lines and props in a sportsbook-shaped market, under the only fee model (2% of net gains per market, 0% on parlays) that does not tax turnover. Candidate home for market types the other two carry poorly — but that is a hypothesis, not a finding.
- **Evidence:** auth and API verified (Nov 16 check; production login verified Nov 24, 2026). Book evidence: **none**. No spreads, no depth, no fill data of ours exists for ProphetX.
- **Costs:** 2% of net gains per market on straights per the help-center figure in our Nov 15 memo — secondhand (via Covers) and flagged for re-verification before any pricing use.
- **Gaps:** everything empirical. The lane's first deliverable is measurement, not quoting: an AUT-13-style book probe on ProphetX's surface, plus direct verification of the fee schedule and any maker/taker distinctions from the help center.
- **What it takes:** a bounded probe (read-only, like AUT-13) to give this lane the same evidentiary footing the other two have; quoting design only after the probe reads out.

## 8. What is unproven — the honest list

1. Realized profit from making, anywhere (no settlements were banked in NOV-03).
2. Fill behavior and adverse selection at offsets below 3c (never quoted; config floor).
3. Quoting on Kalshi or ProphetX in any form (never done; Kalshi evidence is book observation only).
4. Fill *size* at closer offsets or on other venues (study fills averaged 0.42 contracts against 121 intended).
5. ProphetX books, depth, and fee details (no data; fee figure secondhand).
6. Kalshi depth beyond the best level, and program (LIP/MM) eligibility for our markets.
7. Whether the Novig anchor (leave-one-out multi-book consensus) transfers to venues whose books *are* the consensus — on Kalshi, the reference and the venue overlap, and the anchor design needs thought, not copying.

## 9. Design questions carried to the Neon consult

The consult brief (`~/workspace/beezy/aistudio/maker-lane-brief-2026-11-24.md`) puts eight questions to the reviewer: (a) parallel three-lane architecture — roles, capital split, sequencing of effort, per-lane proof bars, lane-by-market-type leadership; (b) offset-ladder design; (c) surface and quote-lifetime rules; (d) one-sided vs two-sided quoting at our scale; (e) settlement capture as a hard prerequisite; (f) size scaling and inventory caps under the compounding frame; (g) promotion/kill bars for a first live micro-stake step (the consult designs the gate; real money needs Luc's explicit go); (h) interaction with Window 1 RFQ and the Dec 2 own-bettor checkpoint.
