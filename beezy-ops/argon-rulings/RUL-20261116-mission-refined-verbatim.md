# RUL-20261116-mission-refined — Argon pushback response, VERBATIM

Consult run Nov 16, 2026, 12:35–12:37 CT via the "Beezy fyi" Gemini notebook (new chat).
Packet: owner pushback on RUL-20261116-mission-statement — Luc overruled the tension-1
resolution (site demotion/freeze) and added the site's three jobs, the two-lane execution
model, the own-account bettor build (Kalshi first, Kelly on $1,000, dry-run until his
switch-on call after Dec 1), and subscribers as researchers. Asked for: (a) refined mission,
(b) tension 1 re-resolved with a measurable polish/sprawl line, (c) blind spots, (d) two or
three hurdle options. Saved verbatim before any summary, per standing rule.

---

(a) Refined Mission Statement & Tests

Mission Statement:

Build a full-stack betting engine that makes Luc money—by whatever method works, led by automated prediction-market execution and an owner-grade research and execution front end—and sell subscriptions to fund faster data that sharpens the engine.

(Why this works: two clauses, plain language, zero jargon, preserves "by whatever method works," names the primary venue and the front end's dual job without turning the mission into a feature list, and keeps the data-funding loop intact.)

The Work Test (Unchanged in structure, updated in scope):

Does this directly generate validated profit for Luc's own bankroll—via automated exchange execution, Luc's own book execution/research workflow, or the waitlist/subscription funnel that funds faster data?
(If a workstream neither improves betting edge/execution nor clears a measured bottleneck in one of those three jobs, pause or kill it.)

The Spend Test (Stands):

Will this feed pay for itself in measurable betting P&L on our bankroll—or can subscription revenue cover its cost while sharpening our own fills?
(Concretely for the ~$500/month fast feed: zero new spend until existing tapes prove a latency bottleneck and the engine earns its keep first.)

(b) Re-Resolving Tension 1: Where Polish Stops and Sprawl Starts

The prior resolution misdiagnosed the site as a "read-only byproduct" because it missed that the site is simultaneously the top of the funding funnel, Luc's own execution cockpit, and a self-serve odds/research terminal. Demoting it to a read-only ledger broke Luc's own manual betting workflow and starved the pre-launch waitlist.

Replace the blanket UI freeze with a Three-Job Gate + Measurable Sprawl Fence:

The Three-Job Admission Gate (Every Site PR Must Declare One):

Job 1 — Waitlist & Conversion: Landing, pricing, public ledger credibility, signup/waitlist capture, and Stripe/Discord plumbing required so early visitors join and convert.

Job 2 — Owner Execution Front End: Legible at-a-glance slate/EV views, fast filters, and one-touch Gambly/Unabated deeplink slips so Luc can actually fire his own recreational bets without friction.

Job 3 — Subscriber Research Surface: Exposing existing engine outputs (de-vigged consensus, multi-book comparison, game logs/projections, and ladders) cleanly enough that a user can research their own sports and players without hand-holding.

Measurable Boundary Between Polish and Sprawl:

Polish (Allowed): Work on existing canonical routes (governed by beezy-vip/lib/ia.ts) that either (a) reduces time-to-bet or visual clutter on a surface Luc uses daily (table alignment, scan density, working Gambly deeplinks, accurate timestamps/counts), (b) fixes trust-destroying defects on acquisition pages (broken links, blank charts, defensive "unvalidated" copy), or (c) surfaces data the backend already computes and banks.

Sprawl (Banned until live P&L or paying subscribers fund it):

Zero net-new top-level routes or standalone tools beyond the canonical IA map (no bespoke calculators, social content bots, or experimental side tabs).

Zero UI features requiring new backend models or unbanked data (if the engine does not already emit the field, the UI cannot ask for it).

One canonical card/row primitive per surface (no duplicate "Top Signals" vs. "Daily Card" vs. "Scanner" views of the same rows).

Cap front-end engineering share: No more than 30% of weekly engineering cycles on site/polish work until the Kalshi/exchange lane is live post-Dec 1 and Luc has logged ≥2 consecutive weeks of regular personal use on the site.

(c) Blind Spots & Risks in the Owner's Corrections

The Two-Lane Execution Trap (Automation Bias vs. Manual Bottleneck):

Prediction markets are automated (Kalshi own-account bettor, Kelly-sized on $1,000, hard caps + kill switch), while recreational books rely on Luc manually firing Gambly deeplink slips.

The hidden risk: Manual execution at recreational books introduces human selection bias, missed-line latency, and unlogged fills. If Luc cherry-picks from the site's list or fires 10 minutes after a soft line appears, realized P&L will diverge sharply from paper EV—and if manual fills aren't reconciled back into the ledger, you won't know whether a loss came from bad engine pricing or slow manual execution. Furthermore, soft books limit winners fastest on niche player props and obvious outlier off-market lines (the exact Gambly deeplink targets), meaning recreational accounts have a short half-life regardless of UI polish.

Required discipline: Treat recreational books explicitly as a harvest-while-alive cash bridge (not a scalable pillar), and require every Gambly deeplink click/fill to log a timestamped intent so manual slippage and account-limit decay are measured separately from Kalshi's automated tape.

The "Research Product" Framing Quietly Dilutes the Proof Bar:

If subscribers are buying a research tool ("exploring odds in sports and players they know") rather than a picks service, two things shift:

Proof bar shift: A pure signals product lives or dies by verified pick ROI/CLV. A research terminal lives or dies by data freshness, multi-book coverage, consensus accuracy, and zero-lag UX—even on slates with zero official picks. If the site still plaster-stamps SHADOW / UNVALIDATED disclaimers across research screens, research buyers bounce even if the odds data is sharp.

Scope creep risk: "Research for any sport and player they know" is an infinite backlog (every stat, every historical split, every league). Without a hard boundary, building a "research product" recreates the exact SaaS sprawl Luc wants to stop. Fence it: Subscribers get read-only access to the exact same multi-book consensus, projections, and dislocation screens Luc uses himself—zero custom research features built exclusively for external users.

Sequencing Risk Around Dec 1:

Right now, three critical tracks converge between Nov 24 and Dec 1 (RES-01 discovery screen, NOV-03 Novig maker test, and the Dec 1 AUT-01 shadow scoring that gates switching on the $1,000 Kalshi bettor). Spending heavy cycles polishing the research UI or Gambly flow before Dec 1 risks starving the exact instrumentation needed for Luc's switch-on decision. Sequence strictly: Dec 1 exchange switch-on readiness first; site polish capped at owner-usability + waitlist capture until Dec 1 clears.

(d) Tension 4: Three Concrete Hurdle Options for Luc to Choose From

Pick one as the binding operating hurdle in the mission doc:

Option 1: Proof-of-Edge Gate (60-Day Exchange Validation) — Net positive realized P&L after fees on the $1,000 Kalshi bankroll AND ≥+1.0% mean closing CLV across ≥250 settled automated trades within 60 days of switch-on (max drawdown ≤25%). Proves the automated exchange lane beats fees and closing lines on real money before scaling capital or spending a dollar on faster data. Best fit if Luc wants a strict near-term go/no-go checkpoint on the $1,000 automated bettor before committing more time or bankroll.

Option 2: Self-Funding Engine Bar (90-Day Data-Payback Hurdle) — ≥$500/month in combined net profit (realized Kalshi + logged recreational P&L + paid subscriptions) sustained over 2 consecutive months within 90 days. Ties directly to Luc's circular funding rule: the engine + early subscribers must demonstrably cover the ~$500/mo fast-feed invoice before the feed is unlocked. Best fit if Luc wants financial self-sufficiency—no external capital or data upgrades until the business pays its own data bill.

Option 3: Scale-or-Pivot Hurdle (6-Month North Star) — ≥$2,500/month net realized betting P&L (across scaled exchange capital + active recreational accounts) OR ≥75 paying subscribers by May 16, 2027. Sets an explicit economic materiality bar so the project doesn't drift along making $150/month on hundreds of engineering hours. Best fit if Luc wants a true business-viability bar to decide by spring whether Beezy is a real income engine or a hobby to wind down.
