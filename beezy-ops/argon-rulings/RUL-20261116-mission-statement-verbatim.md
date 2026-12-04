# RUL-20261116-mission-statement — Argon verbatim (saved Nov 16, 2026, before any summary)

Consult: hone Luc's mission restatement into a mission statement. Conversation run via the Beezy fyi Gemini notebook, Nov 16, 2026.

---

1. The Mission Statement

Build a full-stack betting engine that makes Luc money—by whatever method works, on exchanges first—and sell subscriptions only to fund better data that sharpens the engine.

2. The Work Test (Every Task, Model, or Feature)

Does this directly generate validated profit for Luc's own bankroll—or remove a proven bottleneck in the pipeline that places those bets?

(If a workstream neither improves edge/execution on exchanges nor supplies data that feeds that engine, pause or kill it.)

3. The Spend Test (Every Dollar & Data Feed)

Will this feed pay for itself in measurable betting P&L on our bankroll—or can subscription revenue cover its cost while sharpening our own fills?

(Concretely for the $500/mo websocket feed: prove the latency gap on existing shadow/live exchange tapes first; until then, spend stays constrained to zero-new-budget reallocation or is gated on subscription revenue covering the invoice.)

4. Tensions & Missing Pieces in Luc’s Framing

Product Identity Tension: Public SaaS vs. Private Betting Engine

The tension: Beezy.fyi currently carries extensive SaaS surface area (onboarding funnels, tiered pricing, Discord role sync, public daily cards, multi-sport UI workstreams). Selling a "pick card" or consumer terminal requires UI polish, support, and predictable daily volume—which is the exact sprawl pulling you into the weeds.

Resolution: Demote the website/SaaS from a parallel build priority to a read-only byproduct of the trading engine. Expose only what the engine already produces (settled ledger + live mispriced price feed) behind a single flat tier, and freeze all cosmetic/SaaS feature work until the engine generates real P&L.

Method Agnosticism vs. Risk Discipline ("We don't care how" without a ruin guardrail)

The tension: "We don't care how" rightly frees you from clinging to bespoke models when simple mispriced-price hunting on Kalshi and Novig works better. Taken literally without a risk bar, however, "whatever makes money" invites chasing unverified backtest noise, illiquid tail fills, or adverse selection that blows up capital before an edge is proven.

Resolution: Keep the method completely open (models, consensus dislocations, intraday pops, exchange taker/maker), subject to one non-negotiable invariant: positive out-of-sample CLV / post-fill drift on shadow tape before scaling real bankroll. Method is agnostic; risk and proof are not.

Data Latency Circularity ($500/mo Websocket Catch-22)

The tension: You want subscriptions to pay for faster feeds so the engine wins on fast prediction markets, yet nobody buys a subscription until the engine already shows a winning record—and you haven't proven whether faster data actually fixes your exchange fill rate versus simple order-book/latency mechanics.

Resolution: Break the circle in two steps: (a) measure how much edge decays between your current snapshot timestamps and exchange quote movement on existing logs (zero spend); (b) if latency is the proven bottleneck, fund the first 60–90 days of the $500/mo feed as an R&D capital expense against Luc's trading bankroll, not a SaaS prerequisite. Use subscriptions later to subsidize ongoing feed overhead, not to bootstrap the first test.

Missing Piece: Capital Allocation & "Winning" Definition

What's missing: "Makes money" has no time horizon, bankroll target, or risk-of-ruin boundary. $200/month in paper edge is technically "making money", yet it won't justify engineering hours or a $500/mo data bill.

Resolution: Attach a concrete hurdle to the mission in your operating doc: e.g., net positive realized P&L after fees on deployed exchange capital within 60 days, scaling toward ≥ $X/month net of data costs.
