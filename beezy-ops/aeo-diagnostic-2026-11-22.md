# AEO diagnostic for beezy.fyi — Nov 22, 2026

Method: the Granola playbook Luc supplied (buyer decisions first, diagnose every
miss, fix existing pages before new ones, study the sources AI already trusts,
OWN / CLAIM / EARN / CONTEST, measure Google and AI separately, retest on a loop).
Evidence: today's 10-question prompt test on Google AI Overview
(~/workspace/beezy/aeo-prompt-test-2026-11-22.md), the October audit baseline
(~/workspace/beezy-ai-search-audit/), a fresh read of the winning pages for
questions 1, 2, 4, 7, 9, and a fresh read of beezy.fyi's own pages today.
Diagnostic only — nothing was changed, written for publication, or posted.

## The headline, in plain language

beezy is still invisible to buyers asking AI for help: 0 mentions in 10 answers,
0 page-one organic results, exactly the generic-discovery score from October.
Nothing about that layer has moved. But the reason is more fixable than it
looked in October. The two questions beezy was built to win — "which model has a
verified track record" and "which site publishes its actual results" — are not
being lost because beezy lacks the asset. They are being lost because the asset
is not written down anywhere an answer engine can quote. The page that is the
ledger, read as text, shows "0 bets shown" and contains no numbers at all: no
pick count, no ROI, no win rate, no date range. The competitor that won the
track-record question, PropsBot, publishes one dated page that says, in a
table, "16.8% ROI, 51.7% win rate, 8,571 graded picks" per sport, with a
methodology page behind it. beezy's real numbers exist, scattered and
caveated, on other pages. The cheapest wins in this whole diagnostic are on
beezy's own existing pages, and they come before any outreach.

## Movement against the October baseline

- October (42 prompts, 4 engines): generic discovery 0 of 80 unprompted
  answers. The P0 fixes (entity clarity, pricing in retrievable form, llms.txt)
  then fixed the branded layer: by Oct 31 beezy was cited on every prompt that
  named it on 3 of 4 engines, brand confusion was gone there, and two engines
  could state its prices exactly.
- November (10 buyer questions, Google AI Overview + organic): 0 of 10 and
  0 of 10. This test measures only the generic layer, and on that layer the
  score is identical to October: zero.
- Read together: the OWN-layer fixes worked on the layer they targeted and
  changed nothing on the layer they didn't, which is what October predicted.
  The third-party layer (October's "P2") was gated on the rerun and never
  started. This diagnostic adds one new finding to October's: the wedge
  questions are also being lost at home, on citable form, not only abroad.
- Limit, stated plainly: today's surface is Google AI Overview plus organic
  results only. Perplexity was login-walled and ChatGPT was not tested. The
  October 42-prompt set remains the multi-engine instrument; the two sets
  should not be blended.

## Per-question diagnosis

Classes: **missing information** (no beezy content answers it), **weak
coverage** (a page exists but lacks the quotable claim or structure),
**ecosystem absence** (the answer is assembled from third-party or app-store
sources beezy is not in), **something else**.

1. **Best tool for NBA player prop projections?** Won by Outlier, Unabated,
   PropsMadness, Props.Cash; sources included the Apple App Store. beezy's
   /ev/projections is a live table with no prose at all — no sports covered,
   no method, no accuracy figure — and /models states NBA projections are
   "not yet part of the public results." beezy also has no app listing, and
   this answer is partly an app-store contest (Outlier carries 14.6k reviews).
   **Missing information**, plus ecosystem absence.
2. **Which sports betting model has a verified track record?** (wedge) Won by
   PropsBot, whose /track-record page is the single most citable page found
   in this diagnostic: dated canonical numbers per sport and signal (NFL
   16.8% ROI on 8,571 graded picks; NBA 25.9% ROI on 81,410), a methodology
   page defining grading, and a live per-pick ledger behind it. TrustMyRecord
   won on verification mechanism (timestamped, locked, auto-graded, losses
   visible). beezy's /results carries no numbers in its text layer and no
   sentence of the form "beezy has published and graded N picks at X% ROI."
   **Weak coverage** — the asset is real; its citable form does not exist.
3. **Best website for NHL player prop projections?** Won by BettingPros,
   FantasyPros, RotoWire, SportsLine, NHL.com — big editorial publishers.
   beezy's NHL pages are live tables with no claims layer. **Ecosystem
   absence**; the hardest question type here for a small tool site, and the
   lowest priority in the fix order.
4. **Analytics site that publishes its actual results?** (wedge) Won by
   Pikkit, Juice Reel, Betstamp on verification-mechanism language ("synced,
   not self-reported," "bettors can't hide losing bets"), and by EV Analytics
   on little more than longevity and positioning. beezy's mechanism exists
   and /about states it in one sentence ("Every flagged play is paper-tracked
   and graded on the results page, wins and losses alike"), but /results
   shows no figures and there is no "how the record is verified" statement
   with numbers anywhere. **Weak coverage**, same root as question 2.
5. **Best value subscription for sports betting projections?** Only
   BettingPros and VSiN were named. beezy's prices are now retrievable when
   it is asked about by name, but /pricing and the homepage lead with
   "Pre-launch: join the waitlist. Prices lock at launch," which argues
   against beezy in a question about subscribing now, and there is no
   value-framed comparison content. **Something else** (launch framing —
   Luc's standing call, flagged in October and still priced into results),
   plus weak coverage.
6. **Best site for MLB betting model projections?** Won by Unabated, Sandlot
   Analytics, Fantasy Six Pack, Action Network, and named systems (The BAT X,
   Ballpark Pal, ATC); sources included Reddit and Medium. This is beezy's
   strongest real area — MLB is the only league whose systems settle publicly,
   and /models carries genuine methodology and out-of-sample figures — but
   the numbers are mixed (three of five detailed MLB systems show negative
   ROI) and nothing states them as a projections claim a buyer answer could
   lift. **Weak coverage**, plus ecosystem absence (named-system reputation
   lives in community sources).
7. **How do I find positive EV bets on player props?** Won by guides with
   worked math: Avo's prop strategy article devigs a sharp price to fair
   odds, prices a soft book, and shows the EV and Kelly stake in dollars;
   OddsShopper's EV guide does the same and ends at its tool. beezy teaches
   CLV, vig removal, and Kelly in /learn but has no prop-specific +EV guide
   with a worked example, and /ev itself carries no teaching prose.
   **Missing information** — the citable unit (the guide) does not exist.
8. **Which betting tools show closing line value?** Won by Pikkit, OddsJam,
   PropsBot, Betstamp, Unabated. beezy's CLV article teaches readers to track
   CLV by hand and never claims beezy offers it; the only product trace is a
   pricing bullet ("CLV data exports" on the annual tier). beezy does compute
   closes for its own grading, so a truthful claim exists to be made — the
   graded plays' average CLV, published on /results — but today there is no
   liftable CLV claim anywhere. **Missing information**, with a product
   caveat: beezy has no user-facing CLV tracker, and the fix must not pretend
   otherwise.
9. **Best alternatives to BettingPros for player prop projections?** Won by
   brands that are named as alternatives in citable comparison content
   (Outlier, Unabated, Rithmm — which publishes its own category comparison)
   plus app stores. beezy has a compare page, but it is aimed at OddsJam, is
   prose-only as read (the promised prices and table do not appear in the
   text), carries no beezy price, and says nothing about BettingPros.
   **Weak coverage** — the asset exists, aimed at the wrong comparator and
   missing its table.
10. **Which sports prop projections are the most accurate?** Won by
    FantasyPros' named, publicly graded systems and Unabated. beezy /models
    holds real accuracy data (live MAE vs last-5 by sport, out-of-sample AUCs
    for MLB) but never states it as a dated accuracy claim. **Weak coverage**.

Pattern: five of ten are weak coverage, three are missing information, one is
primarily ecosystem absence, one is the launch-framing problem. The
center of gravity is at home, not abroad — the reverse of October's emphasis,
because October's OWN-layer fixes (entity, pricing) already landed and this
test exposes the next layer down: claims with numbers.

## Existing-page audit (fix existing first)

- **/results → questions 2, 4, 8.** The page that should answer them. As read
  today its full substantive text is "0 bets shown · as of Nov 22, 2026 ·
  paper" plus filter language. Lacks: headline numbers (total graded, per-
  sport record, ROI, date range) in server-rendered text, a verification
  sentence (published before the game, graded, wins and losses, nothing
  deleted), and a methodology link. If the empty state is a filter artifact,
  the summary numbers still must exist outside the filtered view.
- **Homepage → questions 5, 9, and everything by halo.** As read, the text
  layer is live tables and a pre-launch banner; there is no sentence stating
  what beezy is, who it serves, or any aggregate number. October found Google
  surfaces cite the homepage almost exclusively, which makes this the
  highest-leverage paragraph on the domain.
- **/compare/oddsjam-alternative → question 9.** Good differentiation prose
  (own projections vs hit-rate tools; ledger vs trackers), but no price or
  feature table in the text despite the intro promising competitor prices,
  no beezy price on the page, and no BettingPros section. Note: llms.txt
  describes this page as a comparison table with prices — the description
  and the page disagree.
- **/ev/projections → question 1.** A bare table. Lacks any claim header:
  sports and markets covered, how projections are built (the minutes / usage
  / injury-redistribution language already exists on /pricing), update
  cadence, and a pointer to accuracy figures.
- **/models → questions 6, 10, 2.** Real methodology (walk-forward, no future
  data) and real figures, stated as page furniture rather than claims. Only
  MLB settles publicly; the page says three times that NFL/NHL/NBA
  projections are not part of the public results — honest, and a hard limit
  on what questions 1 and 2 can ever win until that changes.
- **/learn → question 7 (and 8).** The CLV article is genuinely good and
  quotable on method; the +EV prop guide that Avo and OddsShopper win with
  does not exist. A new article under /learn is inside an existing route.
- **/pricing → question 5.** Prices are now in the title (AEO-01) and the
  body; what it lacks is a value frame (what $39 buys against OddsJam's
  $199–$499 tiers — the comparison fragments live on the compare page).
- **/picks/nhl and league hubs → question 3.** Live tables only. No fix
  proposed in this round; publisher-owned question, worst effort-to-win.
- **llms.txt.** The single most liftable paragraph on the domain (category,
  prices, ledger, all in four lines) — and it over-promises twice: it calls
  /results a ledger "with full P&L history, win rates," which the page does
  not display, and the compare page a table, which it is not. It also omits
  /ev and the CLV article. Aligning llms.txt with the pages (or the pages
  with llms.txt) is a tiny fix with trust consequences if an engine checks.

## The sources AI already trusts (and what presence there would take)

- **Unabated (named in 6 of 10).** Not a source to earn presence in — it is
  the winning competitor. The lesson is its pattern: a named sharp line, a
  founder with 20 years of public betting history, an education library.
  Authority of that kind is built in years, not pitched.
- **Reddit (cited in 4 of 10; r/algobetting named as an opinion source in
  question 2).** The honest version: r/algobetting's rules ban advertising
  outright and ban bragging about individual days; the sanctioned formats
  are method write-ups, engineering posts, and season-or-year model reviews
  framed around what was learned. beezy's methodology-and-ledger story fits
  exactly one of those formats, written by Luc in person, with the full
  record including losses and no sales pitch. r/sportsbook is anti-tout and
  anti-affiliate-link; presence there is answering questions well over
  months with no links. r/EVbetting and r/arbitragebetting recurred as
  source cards in October. None of this is a content channel; it is slow,
  disclosed, in-person participation, and any of it is Luc's call, not a
  lane's. (Research only — nothing was posted.)
- **The comparison/listicle ecosystem** (October's source layer, still the
  assembly material for these answers: OddsShopper's best-tools guide,
  BetQL, BetSmart, XCLSV Media, ProfitDuel, BetResearcher, OddsPlays; a
  TipsterGPT blog audit was a cited source on question 2 today). Presence =
  a complete, accurate listing earned with a data packet: prices, the ledger
  headline numbers, differentiators. Several are affiliate/review operations
  where an accurate listing is legitimately earnable. This is the EARN lane
  with the clearest precedent.
- **Pikkit (won question 4).** A different kind of presence: beezy's record
  tracked on the platform itself would be third-party verification of the
  wedge claim. Feasibility is genuinely unknown — Pikkit syncs sportsbook
  accounts and beezy's record is paper — so this is a check, not a plan.
- **App stores (cited on questions 1 and 9).** beezy has no app; winners
  carry 5.5k–14.6k ratings, and store descriptions function as citable
  evidence of "best tool." Building an app for this fails the spend test
  today. Recorded as a structural gap, not a fix.
- **YouTube (cited on question 7) and X (cited on question 7).** The winning
  guides pair with video. @Beezy_fyi exists; consistent public posting of
  the card and results is the low-cost version of presence. Video is a
  larger commitment and is deferred in the fix order.
- **BettingPros / FantasyPros / OddsJam.** Contest targets, not sources.
  FantasyPros additionally owns the "accuracy" frame by grading named
  systems publicly — the pattern question 10 rewards.

## OWN / CLAIM / EARN / CONTEST for beezy

- **OWN:** Half-owned. /about owns the story properly (category, scanner,
  projections, ledger, disambiguation, pricing — all liftable sentences) and
  llms.txt owns it in one paragraph. The homepage, the page engines actually
  cite, owns none of it in text. The story lives on the second-most-cited
  pages.
- **CLAIM:** Prices are claimable and claimed ($19/$39/$299, in the pricing
  title since AEO-01). The differentiator claim is not: "verified public
  ledger" appears as a mechanism sentence with no numbers attached anywhere
  an engine can lift, its home page displays no figures, and llms.txt
  asserts contents the page does not show. PropsBot is the standard to
  match: one dated table, per sport, ROI + win rate + sample, losers
  included. beezy's honest numbers exist in pieces — the /ev MLB scanner
  record (7,367 graded, +7.7% ROI, paper, duplicates counted, all caveated
  on the page), the card's last-7-days line on /cheat-sheet, per-system
  out-of-sample figures on /models, some of them negative. The claim has to
  be assembled from those, with scope stated, or not made.
- **EARN:** Zero, measured twice (October and today). No third-party
  coverage, no listicle listings, no app presence, no Reddit footprint on
  record. This is the layer October said was the whole remaining game; it is
  still untouched, and it is why fixing OWN/CLAIM is necessary but not
  sufficient — with one encouraging exception: PropsBot's track-record page
  is a first-party page being cited directly, which proves a well-built
  first-party page can enter the answer without third-party help.
- **CONTEST:** One compare page, aimed at OddsJam, prose-only, missing its
  own promised table and prices. Missing: the BettingPros comparison that
  question 9 actually asks for, a real price/feature table for OddsJam
  ($39 vs $199–$499 was October's strongest head-to-head material), and the
  ledger-vs-screenshots contrast that TrustMyRecord and Juice Reel win
  question 4 with.

## The fix order

Sized in effort; every item on existing routes; the set is designed to fit
inside the mission's site-effort cap (~30% until the exchange lane is live).
Nothing here needs a net-new top-level route. Items touching launch framing
are flagged, not assumed.

**(a) Page fixes on existing routes, in order**

1. **Put the ledger's numbers on /results.** Dated headline block in
   server-rendered text: total graded plays, per-sport record and ROI, date
   range, the verification sentence (published before the game, graded
   automatically, wins and losses, nothing deleted), average CLV of graded
   plays, methodology link. Figures pulled from the grading pipeline; paper
   scope stated as plainly as the page states it today. Also fix the empty
   default view so the summary exists outside the filters. *Effort: small.*
   Mission test: this is the waitlist funnel's proof page — the wedge
   questions 2 and 4 are subscription-buying questions.
2. **One story block on the homepage.** What beezy is, who it serves, the
   prices line, the ledger count — in text, matching /about and llms.txt.
   *Effort: small.* Mission test: the homepage is the page AI cites and the
   page the waitlist lands on; one paragraph serves both. (Wording of the
   launch frame inside it is Luc's call — flagged, see item 9.)
3. **llms.txt truth pass.** Descriptions match the pages (after items 1
   and 4 land), add /ev and the CLV article. *Effort: tiny.* Mission test:
   protects the credibility every other item depends on, at near-zero cost.
4. **Finish the compare page.** The actual price/feature table its intro
   promises, beezy's price on the page, and a BettingPros section on the
   same page answering the alternatives question with the real
   differentiator (own model + public ledger vs consensus projections).
   *Effort: small–medium.* Mission test: head-to-head questions are where
   engines already split the verdict conditionally in October's branded
   tests; a citable table is funnel ammunition.
5. **Claim header on /ev/projections.** Sports and markets covered, how the
   projections are built, update cadence, link to /models accuracy figures.
   *Effort: small.* Mission test: question 1 is the highest-volume buyer
   question type for the product beezy sells.
6. **A worked-math +EV prop guide in /learn.** One article: devig a sharp
   prop, derive fair odds, price a soft book, show EV% and a Kelly stake in
   dollars, end at the /ev scanner. The Avo/OddsShopper pattern, with
   beezy's own numbers. *Effort: medium (one article).* Mission test: it
   teaches the exact skill the product automates — research surface and
   funnel in one page.
7. **Accuracy summary on /models.** A dated per-sport accuracy block (MAE
   vs market/last-5, MLB out-of-sample AUCs) stated as claims at the top.
   *Effort: small.* Mission test: questions 6 and 10 are where beezy's real
   methodology is currently invisible; honesty about the negative systems
   stays in place below the summary.
8. **CLV, truthfully, on /results and in the CLV article.** The graded
   plays' average CLV joins item 1's block; the article gains one accurate
   product note (CLV exports on the annual tier; beezy gates its own
   systems partly on CLV — already in the article). No tracker claim.
   *Effort: small.* Mission test: question 8's audience is the serious
   bettor the $39 tier is priced for.
9. **FLAGGED — needs Luc's explicit call, not a fix item:** the pre-launch /
   waitlist framing. It is beezy's own copy, it is currently true to the
   200-bet gate, and it is the stated reason engines give for not picking
   beezy in head-to-heads and for question 5's shutout. No recommendation
   is made here; the diagnostic only records that while it stands, some
   questions have a ceiling no page fix can lift.
10. **Deliberately not fixed this round:** question 3 (NHL projections).
    Publisher-owned; revisit only after the wedge questions move.

**(b) EARN plays, in order**

1. **Listicle inclusion packet.** One packet (prices, ledger headline
   numbers from a1, differentiators, the /results and /compare links)
   offered to the comparison ecosystem the answers actually cite —
   OddsShopper's tools guide, BetQL, BetSmart, XCLSV Media, ProfitDuel,
   BetResearcher, OddsPlays — for a complete, accurate listing. Legitimate
   inclusion only. *Effort: medium, mostly one-time.* Mission test: this is
   the layer both measurements say the answers are assembled from; it feeds
   the waitlist funnel directly. Best effort-to-trust ratio of any EARN
   play here.
2. **One r/algobetting season/method post, by Luc, in person.** Method
   write-up plus the full record including losses, in the format the sub's
   rules sanction, after a1 gives it a citable page. Not a campaign, not
   delegated posting. *Effort: small to produce, real in judgment.*
   Mission test: the sub was named as an opinion source on the wedge
   question itself; one honest post is the only door in.
3. **Pikkit feasibility check only.** Whether a paper, model-published
   record can be tracked publicly there. *Effort: tiny.* Mission test: if
   it works, the wedge claim gains a third-party stamp on the platform that
   won question 4; if it doesn't, the check cost almost nothing.

**(c) The retest loop**

- Same 10 prompts, same surface (Google AI Overview + page-1 organic),
  monthly, filed as aeo-prompt-test-YYYY-MM-DD.md beside this memo, with
  per-question movement scored against today (0/10, 0/10) and against
  October's generic baseline (0).
- Keep the two instruments separate: the October 42-prompt set stays the
  multi-engine measure (add Perplexity and ChatGPT legs to today's set only
  when access stops being login-walled; record the surface honestly each
  run, as today).
- First-cycle success definition: any wedge question (2 or 4) moving from
  absent to cited. Second: question 9's compare page cited. Everything else
  is trend.
- The loop is the deliverable, per the method: each retest re-points the
  next fix (page, technical, or third-party), in that order of preference.

**Supplement note (Nov 22, 2026 — simple/direct query class).** The
fix order above is unchanged in rank: items 1–10 and the EARN order
stand as written. The supplement
(~/workspace/beezy/aeo-supplement-simple-queries-2026-11-22.md) adds two
hygiene items only: **H1**, redirect /tools, which returns 404 while
Google associates it with "free betting picks" (tiny; rides with
item 3's tier); **H2**, a server-rendered header block for /picks/games
on the /picks/mlb pattern — what the page is, today's date, publish
time, one record line reusing item 1's numbers (small; slots after
item 4). The simple-query class itself is ruled hygiene-only — a
publishing-velocity and domain-authority contest that does not fit the
site-effort cap or the Feb 14, 2027 hurdle — and the retest loop in
section (c) now covers both classes: 22 prompts (the 10 above plus the
supplement's 12), same surface, monthly, baselines 0/10 and 0/12.

## What in the Granola method does not transfer

- **Category trust.** Granola's buyers research a meeting tool; betting
  answers are assembled under gambling caution from established publishers,
  trackers, and community sources, and vendor superlatives are discounted
  (Unabated's "most accurate anywhere" rides on founder authority beezy
  doesn't have). beezy's only durable currency is verifiable numbers.
- **Freedom to claim.** Granola could close gaps by writing clearer product
  pages. beezy's record is paper, scoped, and partly negative; CLAIM here
  is bounded by what the grading data supports, and an overstated claim
  (llms.txt already flirts with this) costs more than a missing one.
- **Reddit as a channel.** In Granola's world, showing up where buyers talk
  is a marketing motion. In betting subs it is rule-bound: advertising
  banned outright in r/algobetting, touting banned in r/sportsbook. It
  transfers only as slow, disclosed, in-person participation by Luc.
- **The app-store path.** Two of ten answers cite app stores; beezy is
  web-only and an app fails today's spend test. That citation route simply
  does not transfer.
- **Pace.** Granola's seven-month numbers came from a funded team running
  AEO as a program. beezy's site effort is capped near 30% by the mission
  until the exchange lane is live; the same loop, run honestly, will move
  slower. The fix order above is sized for that cap.

## Registry note

The AEO program's only row in ~/workspace/beezy/WORKSTREAMS.md is AEO-01
(llms-txt-and-pricing-title, merged Nov 18, 2026). The October AI-search
audit line — and now this diagnostic and its retest loop — has no registry
row of its own. No entry was added and no ID invented, per instructions;
registering the diagnostic/retest loop as the next AEO item is recommended
so the monthly loop has a home.
