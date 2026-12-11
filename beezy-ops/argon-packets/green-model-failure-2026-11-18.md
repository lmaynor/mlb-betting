# Argon packet — Josh Green model failure: how to tackle it (Nov 18, 2026)

Delivery: 2 chunks, sequential, hold-until-complete. All numbers below are packet-sourced (our measurements tonight) — Argon labels anything else per the checklist.

## Chunk 1 — context and facts

Tonight we priced a 7-leg Kalshi combo a recreational bettor built, as a test of our production stack. Five of seven legs: our fair sat within a few points of every market (one, Darryn Peterson 4+ threes, matched Kalshi's leg price almost exactly: our fair 25.2%, Kalshi 25.3%). One leg failed badly:

- Josh Green (Utah Jazz, vs LA Lakers tonight), 10+ points. Our production distribution: 0.8%. Kalshi's own leg price: 12.7%. Sportsbooks: mid-teens implied. His banked game logs this season: 10+ points in 1 of 13 games (7.7%).
- A second leg we were low on: Keyonte George 8+ assists — our fair 31.0%, market 44.0%, his empirical rate 50.0% (7 of 14).
- A third leg cuts the other way: Immanuel Quickley 8+ assists — empirical 8.3% (1 of 12) against our model 31.6% and the market 37-39%.

Why it matters beyond one combo: the same production distributions feed our prop EV board and the Kalshi combo taker scanner. A stale or broken role-player distribution silently poisons both, and in combo pricing the damage multiplies across legs. Luc's hypothesis: we are missing news — a player's own return from injury, a minutes ramp, a teammate's absence changing his role, or a team change — and it is not reaching the projection for role players. Our diagnostic on the specific Green cause is running now. Candidate causes: (A) stale projection or a frozen injury designation in our pipeline; (B) team/role mapping error after a team change; (C) a minutes ramp on return that the blend's history window dilutes; (D) a tonight-specific teammate absence the projection never ingests.

Doctrine constraints your answer must respect: our projections are market-anchored residuals; the sharp anchor set is Pinnacle, Novig, ProphetX (DraftKings/FanDuel are not sharp in our doctrine); being a few points off the market is the normal, intended posture — the residual is the business. A blanket "trust the market" override that kills the residual is not acceptable; any guard must be surgical. The failure signature here was an order of magnitude in the tail (0.8% vs 12.7%), not a few points. Also: our quote path cannot fetch data at pricing time (a live combo quote has seconds); fixes must live in the projection/snapshot layer, not the pricing call.

## Chunk 2 — questions

Q1 (Triage): For each candidate cause A–D, name the fastest confirmatory check against data a stack like ours banks, and the immediate fix if confirmed.

Q2 (Detection): Design a standing divergence monitor comparing, per player-market: (i) our fair vs the sharp-anchor market, and (ii) our fair vs the player's trailing empirical hit rate at the line. Give thresholds and minimum samples that separate "our edge" from "our error." What divergence (ratio or absolute, in the tail vs mid-range), on what n, should quarantine a distribution from prop EV and combo pricing?

Q3 (Treatment): When a distribution is quarantined or flagged, what replaces it in (a) prop EV and (b) combo leg pricing? Candidates: the empirical rate with shrinkage; the sharp-market price shaded against us (note: Luc's standing combo doctrine already prefers a cross-venue sharp reference first, then a conservative default, for UNPRICED legs); or fail-closed exclusion. Which fits a market-anchored-residual doctrine without importing the market's margin into our fair wholesale — and does the answer differ for a leg that is merely flagged vs fully quarantined?

Q4 (News ingestion): Where should injury/role news enter the projection? Candidate banked sources: the official NBA injury report, RotoWire prose pulls, sportsbook board player statuses, confirmed-lineup refreshes. Which is timely enough to matter on game day, and what is the update path when a rotation player's status changes — specifically the Green-shaped case: a starter's absence redistributes minutes to bench players, so how should the blend reallocate minutes across the rotation instead of just zeroing the absent player?

Q5 (Scope and tracking): Is this a role-player-only failure class (low minutes, low usage, high variance), or should the same guards cover starters? And name the single metric we should track weekly to know whether this failure class is shrinking.

Label every number per the standing discipline (packet-sourced / [Argon estimate — basis] / [Unverified — not in packet]), and tag any change to your earlier guidance with [REVISION OF ...].
