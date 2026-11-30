# ParlayAPI pitch, draft v4 OPTION, Oct 23, 2026
To: Jacob, ParlayAPI. From: Luc Maynor, Founder, beezy.fyi.
Status: PREPARED OPTION ONLY, not sent, does NOT supersede v3.
Why this exists: in the Oct 23 evening side chat Luc asked whether to offer
$1 per subscriber instead of the $300/mo WebSocket tier he cannot afford
pre-revenue, then asked what is in it for Jacob. The assistant gave the math,
the guards, and a copy-ready clause, and asked if Luc wanted the draft rebuilt
around it. Luc has not answered that yet. This file stages that rebuild so his
only step is yes / no / edit. Open slots carried from v3: LinkedIn URL.

Subject: beezy.fyi runs on ParlayAPI - a $1-per-subscriber proposal

Hi Jacob,

I am Luc Maynor, founder of beezy.fyi, and already your customer: I picked
ParlayAPI over The Odds API, I pay $5 a month for the feeds, and the
production build runs on your WebSocket end to end.

What beezy is: a quantitative sports betting terminal. Walk-forward player
prop projections across the NFL, NBA, NHL, and MLB, a market scanner that
re-checks lines every 15 minutes for +EV and arbitrage across sportsbooks,
Kalshi, and Novig, and a public ledger at beezy.fyi/results where every
result is paper-tracked. One technical fact matters: yours is the first feed
we have run where latency stopped being the constraint. Slow feeds are why
tools at our price cannot touch arbitrage. On yours, we can compete.

Now the honest part. We are pre-launch. No subscribers, no audience yet.
Your WebSocket tier is $300 a month. That is only about 8 subscribers at our
$39 all-access price, so it is trivial once we have revenue and impossible
before subscriber number one, because it is a fixed cost sitting on zero
income. I am not asking you to give that tier away. I am proposing a meter
instead:

Unlock the WebSockets now, and I pay you $1 per active paying subscriber
per month, counted at month end from Stripe, never less than the $5 I pay
today. At 300 subscribers that is your full $300. The month it reaches
$300, I move onto the standard tier and the per-subscriber deal retires.
Twelve-month bridge, and you can audit the subscriber count any time.

Why this is not a discount, from your side: you are not discounting a $300
customer. That sale was never going to happen at my scale, so the $300 is a
sticker price, not revenue you lose. You are converting a $5 customer with
a built-in churn date at launch into a percentage of a business, with your
full price waiting at 300 subscribers, a $5 floor so you cannot do worse
than today, and a customer whose integration is already written against
your socket, so every month of growth makes leaving more expensive for me.
Serving one small WebSocket consumer costs you close to nothing, and the
meter grows exactly as my usage and payments grow.

What you get today, regardless of whether we ever matter: a live, public
reference integration you can link whenever a prospect asks what ParlayAPI
can power, a technical integration write-up you can publish as your own
documentation, and structured QA from a full feed-to-front-end integration,
reported with repro steps. If we hit, the case study and the "Powered by
ParlayAPI" attribution are yours too. I am pricing that as an option: cheap
for you now, yours if it pays off.

Background: by day I am a senior consultant at Deloitte, where I led GenAI
testing on an internal data-migration platform. The product is the real
credential. It is live, it is on your feed, and the results are public.

If the shape works, tell me what you need from me and I will send
integration details and dates. If it does not, a plain no is fine, and I
will stay a happy $5 customer either way.

Best,
Luc Maynor
Founder, beezy.fyi
LinkedIn: [URL]
X: @beezy_fyi

---
Guards built into the clause above (from the Oct 23 side-chat analysis):
1. Unit defined: $1 per active paying subscriber per month, month-end count.
   Not per signup.
2. Floor: never less than the current $5/mo.
3. Graduation / cap: at $300 the standard tier takes over and the rev share
   retires, so an uncapped $1 never costs Luc $1,000/mo at 1,000 subs.
4. Verification: Stripe counts, monthly report, audit right for Jacob.
5. Time box: 12 months, then renegotiate as normal customers.
Cost framing for Luc: $1 is 2.6% of a $39 all-access sub, 5.3% of a $19 sub,
payable only when revenue exists.
