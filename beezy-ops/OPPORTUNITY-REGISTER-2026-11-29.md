# Opportunity Register — the Nov 29 unlock (BestBook WebSocket + verified price layer)

Owner direction Nov 29, 2026: "tons of opportunity here, I want to capture it all." This register is the capture list. Every item has an owner and a trigger. Sequencing is governed by the uptime/efficiency work: heavy lanes run under a concurrency cap, not all at once.

## In motion (lanes running or standing)
1. NBA live desk + executor — executor BUILT dark (40/40 tests, lock verified); Nov 30 shadow with BestBook witness; Dec 1 Gate 0 verdict; Dec 5-9 shadow; Dec 10-11 canary (owner arms).
2. Kalshi prop singles desk (rebounds) — building; shadow Dec 1 slate; feeds Dec 2 checkpoint + Dec 15 props gate.
3. Kalshi staleness screener — building; live NBA + pregame NBA/NFL/NHL surfaces; steam + first-mover classification (owner-approved additions Nov 29).
4. CBB fundamental model — building (sportsdataverse PBP 2003+, owner's Nov 27 find); data layer then walk-forward verdict vs closes.
5. Prop witness weights study — running; our derived weights vs Downs' published weights, walk-forward; recommendation to owner; prop desk blend provisional until it lands.
6. BestBook evaluation grading — recorder standing; full pass/fail needs a full slate + 48h liveness; size semantics still to pin.
7. LVCLE backfill + post-game gap analysis — running; closes the SNF outage record.
8. Downs research deltas — ENACTED Nov 29: rebounds Dec 12 read side-split (spec amended); screener first-mover (in build); weights study (item 5).

## Registered, trigger named (not yet lanes)
9. Gambly best-price routing — BestBook query layer already answers best-price-per-side; build the routing consumer when the Gambly front end work resumes. Trigger: owner or site-lane priority call.
10. Maker-lane reference prices — BestBook panel as reference for MAK-01 ladder / future quoting; trigger: MAK-01 Dec 4 checkpoint / Dec 6 merge read.
11. Steam-episode live variant — IF Dec 1 Gate 0 passes AND screener shows Kalshi lagging on Pinnacle-led episodes specifically, the live desk's hunting population is defined by those episodes. Trigger: Dec 1 verdict + first screener summaries.
12. Pick'em static-line steam (Gambly/promo side) — the slowest counterparty class (fixed lines vs live steam); Downs/Kirby evidence base; trigger: owner's call on promo-side priority vs Kalshi side.
13. CBB pregame screener surface — add CBB to the staleness screener once the CBB model verdict exists (a model fair makes CBB flags actionable). Trigger: CBB Phase 2 verdict.
14. NHL witness expansion — BestBook NHL board is banked; saves program (Dec 21 gate, 349/400) gains the panel witness when its read is assembled. Trigger: Dec 21 read prep.
15. Tick-level lead-lag study — BestBook tape is the first tick-resolution multi-book data we have owned; the weights study designs it; trigger: ~2 weeks of banked tape (mid-Dec).

## Parked by standing gates (do not revive without the gate)
- NFL in-play taking (Gate A fail; Kalshi too fast in-play; BestBook does not change Kalshi's speed).
- Live money anywhere ahead of its gate (Dec 1 / Dec 2 / Dec 10-11 / Dec 15).
- BestBook size figures for depth gating (semantics unproven).
- Subscriber-facing display of BestBook prices (redistribution terms unchecked).

## Parked addition (Nov 29, 2026, owner-shared)
- **Agent-searchable public surface (Cloudflare "Search for Agents", blog post Nov 25, 2026):** a zone toggle that indexes your site and advertises a /.well-known/search endpoint to AI agents (Markdown results, HTTP QUERY support). Relevance: beezy.fyi's waitlist/conversion surface could become discoverable by other people's agents, the agent-era analogue of SEO. Blockers/notes: beezy.fyi is on Vercel, not Cloudflare, so adoption rides on a hosting/DNS decision; subscriber-facing content only, never the price layer (BestBook redistribution terms still unchecked). Parked until the Vercel Pro decision (cliff Dec 8) settles the hosting question; no build time during the hurdle window.
