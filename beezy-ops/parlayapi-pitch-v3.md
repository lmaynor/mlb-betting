# ParlayAPI pitch, draft v3, Oct 23, 2026
To: Jacob, ParlayAPI. From: Luc Maynor, Founder, beezy.fyi.
Status: DRAFT, not sent. Open slots: LinkedIn URL; launch window length (90 days in draft).
Angle in v3: recalibrated per Luc's Oct 23 evening pushback. Lead with the low cost
of the ask, then the value Jacob gets today (a live reference integration and a
technical write-up), then the case study and attribution framed honestly as his
option on beezy's upside. Includes Luc's correction the same evening: he has no
latency problems on ParlayAPI, slow feeds elsewhere were the blocker, so beezy
can compete head-on with OddsJam, arbitrage included.
v2 is kept at ~/workspace/beezy/parlayapi-pitch.md and is superseded by this draft.

Subject: beezy.fyi runs on ParlayAPI. A low cost proposal.

Hi Jacob,

I am Luc Maynor, founder of beezy.fyi, and I am already your customer. I picked ParlayAPI over The Odds API and I pay $5 a month for the feeds while I finish the production build. ParlayAPI is my selected feed, not one I am still evaluating.

Beezy is a quantitative sports betting terminal. We run bottom-up, walk-forward player prop projections across the NFL, NBA, NHL, and MLB, and a market scanner that re-checks lines every 15 minutes for +EV dislocations across sportsbooks, Kalshi, and Novig. Every result is paper-tracked on a public ledger at beezy.fyi/results. Your feed powers it end to end: WebSocket in, live terminal out.

Straight on where I stand: beezy is pre-launch, pre-revenue, with no subscribers and no following yet. I am not going to dress that up. A case study of a tool nobody uses is worth little today, and attribution nobody sees is worth nothing. So I am not asking you to bet on my current size. I am asking for something that costs you close to nothing at my scale, in exchange for two things that are real now and one option if we grow.

What you get now:

1. A live reference integration you can link today. Most of your customers are invisible scripts and backends. Beezy is a full feed-to-front-end build anyone can open in a browser and watch working. That demonstrates what ParlayAPI can power, even before beezy has an audience.
2. A technical write-up you can publish in your docs. How a live terminal consumes the WebSocket feed, keeps Kalshi and Novig in parity with the books, and renders it in real time. You do not have to write it. I will.
3. Structured QA from a full integration. Front-end rendering surfaces stale data, reconnect behavior, and parity edge cases that backend-only users never report. You get repro steps, not vague reports.

What is yours if we hit:

A "Built on ParlayAPI" case study with production numbers, observed latency, markets scanned per day, and WebSocket uptime, backed by the public results ledger. Permanent "Powered by ParlayAPI" attribution on the terminal board. Launch co-marketing naming ParlayAPI as the data infrastructure. If beezy becomes something, you were there from the start and the showcase is yours.

One technical note, because it is the reason this can work at all. Slow feeds are why most tools at my price cannot touch arbitrage. Arbitrage is a latency race and the discrepancy is gone before a slow feed surfaces it. On your WebSocket, latency stopped being the constraint for me. I have no latency problem with your feed. That parity is what lets a $39 product compete in the same category as OddsJam at $199 to $499. Beezy still leads with model projections and a verified public record, which is the wedge, but arbitrage is a real capability on your feed, not a promise I have to avoid.

Positioning, so you know what you would be powering: OddsJam owns the high-volume arbitrage crowd. Beezy is the model-first alternative at $19 single-sport, $39 all-access, and $299 a year. That price point only works because your feed is priced the way it is.

The ask: production-tier headroom for the launch window. The $5 tier is right for building. It will not be right the week we open. Give me the WebSocket limits the terminal needs at launch scale for the first 90 days. My traffic is tiny, so the real cost to you is close to zero. If we hit, I move to the paid tier those limits belong to. If we miss, you are out almost nothing and you still keep the write-up and the reference integration.

By day I am a senior consultant at Deloitte, where I led GenAI testing on an internal data-migration platform. That is background, not the pitch. The pitch is the product: it is live, it runs on your feed, and the results are public.

If this works, I can send the integration details and proposed dates this week. If you need different terms, tell me what a yes looks like on your side.

Best,
Luc Maynor
Founder, beezy.fyi
LinkedIn: [URL]
X: @beezy_fyi
