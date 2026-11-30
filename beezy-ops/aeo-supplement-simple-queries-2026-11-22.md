# AEO supplement — the simple/direct query class — Nov 22, 2026

Supplement to ~/workspace/beezy/aeo-diagnostic-2026-11-22.md, covering the
second query class Luc asked about: simple, direct searches ("mlb betting
picks" and 11 cousins), measured today in
~/workspace/beezy/aeo-simple-queries-2026-11-22.md. Method: same text-fetch
audit the diagnostic applied to /results, now applied to the picks pages
Google itself associates with beezy for these queries. Supplement only —
nothing was changed.

## The headline, in plain language

The simple queries are a different sport from the buyer questions, and
beezy is losing them for a different reason. The buyer questions are lost
on form: beezy has the asset (a graded public record) but hasn't written it
down where an answer can quote it. The simple queries — "nba best bets
today," "free betting picks," "sports betting picks" — are won by whoever
publishes fresh picks articles every day on a domain Google has trusted
for years: CBS Sports, Pickswise, Covers, in some order, on essentially
every query. That is a publishing-velocity and domain-authority contest.
beezy is a tool with live boards, not a publisher, and no page fix turns a
live board into a daily editorial operation. The honest call on this class
is hygiene-only: fix the two cheap defects the audit found (one of them is
a page Google points to that no longer exists), keep measuring, and do
not contest the class inside the mission's site-effort cap. The one part
of the audit that does matter for the main fight: the page Google
associates with most picks queries, /picks/games, has the same disease as
/results — a bare live table with nothing an answer engine can quote.

## What this class of queries is

- **Commodity daily intent.** The searcher wants today's picks, free,
  now. The answer is assembled from dated editorial content: a picks
  article published this morning, by a masthead, refreshed tomorrow.
- **What winning takes.** Three things, none of them a page fix: (1) a
  daily publishing cadence per league, sustained for seasons; (2) domain
  authority accumulated over years (CBS, Covers, Pickswise are among the
  most-linked domains in the category); (3) time — Granola's funded,
  dedicated AEO program took seven months to move a less
  authority-dominated category, and this class is the most
  authority-dominated corner of betting search.
- **How that sits with the mission.** Site effort is capped near 30%
  until the exchange lane is live, the exchange lane comes first, and the
  self-funding hurdle lands Feb 14, 2027 — about 84 days out. A daily
  picks-publishing program is precisely the open-ended site commitment
  the cap exists to prevent, and its realistic payoff sits after the
  hurdle date. Contesting this class now would spend the capped budget
  on the class least likely to return anything inside the window, at the
  direct expense of the buyer-question fixes whose payoff (the waitlist
  funnel's proof pages) the diagnostic already sized as small.
- **A seasonal note the measurement itself contains.** The two MLB
  queries were answered with offseason/futures framing because there are
  no daily MLB picks anywhere on Nov 22. The MLB branch of this class
  cannot even be contested until spring — and MLB is beezy's strongest
  league. Any future decision to contest this class starts there, in
  season, not with November's NBA/NHL boards.

## The picks pages' text layer (fetched today, ~4:17 PM CT, as a crawler reads them)

- **/picks/games — bare table, worst of the four, and the one Google
  points to most.** Full substantive text: a 10-row live table (today's
  NBA/NHL games, model side, model probability, gap, best price), one
  sentence explaining the sort, and "192 more games have no side above
  the market." No statement of what the page is, no date in text (games
  carry "Sun 6:00p" only), no record behind the picks, and every row is
  tagged "Unvalidated." This is the /results disease verbatim, on the
  exact page Google associates with "mlb betting picks," "nba best bets
  today," "nhl best bets today," "best bets today," and "sports betting
  picks." It is also absent from the sitemap (checked today: 104 URLs,
  no /picks/games), so Google found and kept it without any sitemap
  signal.
- **/picks/mlb — the exception: a real text layer, seasonally empty.**
  The league-hub template carries genuine prose: a "Reading Model edge,
  Price EV and Score" explainer, a full "How the Beezy Score works"
  section, plain-language definitions (Candidate, Confluence, Tracked,
  Official, +EV Outlier), and one citable record statistic — "On 7,259
  graded +EV alerts the bands realised +25.8% (STRONG), +6.4% (LEAN) and
  +3.5% (WATCH) flat-stake ROI, paper," with its own caveats attached.
  Two limits: at fetch time it showed "0 rows · No picks are logged yet
  today" (correct for the MLB offseason, and the page says when the card
  publishes), and the one record number is buried mid-explainer as a
  scoring-band statistic, not stated as a dated headline record for the
  picks themselves. Form exists here; a quotable headline claim does not.
- **/picks/nba/total — boilerplate plus an empty state.** Title renders
  as "NBA NBA Game Total" (the doubled league name is in the page's own
  heading). Text layer: the same shared "Reading Model edge…" explainer
  as /picks/mlb, a "Market prices — Preview" note, and a "Methodology"
  heading with no text under it in the fetched layer. At fetch time —
  an afternoon with NBA games tipping at 5:00–7:30 PM CT, games the
  /picks/games table was already showing — this page read "0 projections
  · 0 with a posted line · not tracked in the public results" and
  "Nothing to show." (Reported as fetched; the cause of the two pages
  disagreeing about the same slate is not diagnosed here.) No date, no
  record numbers, and the page itself disclaims a public record.
- **/ev/projections (the props board) — bare table, zero prose.** Forty-
  plus live rows at fetch time and not one sentence: no sports or markets
  covered, no method, no accuracy pointer, no date — the only temporal
  text is "Lines updated 9 min ago." Exactly as the diagnostic found for
  buyer question 1; this class's audit confirms it from the other side.

Supporting fetches:

- **/picks/nba/pts ("NBA Player Points Picks") — text exists, and it is
  the wrong kind for this class.** The per-stat props pages (ten NBA
  stat pages in the sitemap) carry real methodology and validation text:
  33,416 player-games, MAE 5.261 vs 5.520 (−4.7%), research-model
  validation, all dated to an Oct 14, 2026 evaluation. But the text is a
  validation document, not a picks page: it states the live engine "has
  not been validated against prices" and closes with "**Record.** No
  graded history is published for NBA projections… there is no win rate
  or ROI to show." Citable as method; unusable as a "props today"
  answer, and honest about why.
- **Homepage — confirms why Google maps "nba player props today" here.**
  Its top table at fetch time literally is today's NBA props plays
  (assists and points unders with book prices and edges), above a second
  live table of recent results. The diagnostic's finding stands: no
  story sentence in the text layer, only tables, an "MLB system records
  (12)" heading, and the pre-launch line under "How it works."

**One-sentence verdict:** the picks pages are uneven — the league-hub
template carries real explainer prose and even a record statistic, but
the two boards Google and buyers actually land on (/picks/games and
/ev/projections) are bare live tables with no date, no record, and
nothing quotable.

## The associations, judged

- **/picks/games for the generic picks queries — the right page, in the
  wrong form.** It is the cross-league daily board, the closest thing
  beezy has to "picks today," and Google chose it for five of the twelve
  queries including both "best bets today" variants. The targeting is
  not the problem; the page gives an answer engine nothing to quote and
  gives Google no sitemap entry. If any picks page earns a text layer,
  it is this one.
- **/picks/mlb for "mlb picks today" — right page, right form, wrong
  month.** The association is correct and the page is the best-formed
  picks page on the site; it is empty because it is November. No action
  follows from this association until the season does.
- **Homepage for "nba player props today" — Google's choice is
  understandable, and partly beezy's own doing.** No dedicated,
  text-carrying NBA props page exists: the props live on /ev/projections
  (zero text), the per-stat pages are methodology documents that
  disclaim any record, and the homepage's own top table displays today's
  NBA props plays. Google mapped the query to the page that visibly
  shows NBA props today. The remedy is already in the diagnostic's fix
  order — the claim header on /ev/projections (item 5) and the homepage
  story block (item 2) — not a new props page, which route discipline
  forbids and this class does not justify.
- **/tools for "free betting picks" — a real defect, worse than a
  mismatch: the URL returns 404 (verified today).** Google associates a
  page that no longer exists; it is also absent from the sitemap, so the
  association is a stale leftover being served to a live query. Worth
  fixing, cheaply and only as hygiene: redirect /tools to a live page
  that honestly fits (the /learn calculators or /ev), so the association
  lands somewhere real. What not to do: build a "free picks" landing to
  chase the query — beezy's free offer is the $0 Explorer tier and its
  model, not a free-picks page, and a tout-shaped free-picks page would
  contradict the CLAIM discipline the diagnostic set.
- **College football — no page, and correctly so; not a gap.**
  Confirmed from the site itself: the sitemap's 104 URLs cover five
  leagues (MLB, NFL, NHL, NBA, soccer) and contain zero college routes;
  beezy does not make or sell college football picks. The absence is
  scope, not oversight. Contesting "college football picks today" would
  require standing up an entire new sport's picks operation to enter
  the most authority-dominated class in the category — the clearest
  defer of the twelve queries.

## Effect on the diagnostic's fix order

**No existing item changes rank.** The buyer questions remain the
highest-value targets: they are subscription-buying questions, they are
lost on form, and their fixes are small. This class changes nothing
about items 1–10 or the EARN order, because nothing in it is winnable by
the means those items use. Two hygiene additions ride along (both small,
both on existing infrastructure, both recorded in a dated note appended
to the diagnostic's fix-order section):

- **H1. Fix the /tools 404.** Redirect to a live page. *Effort: tiny.*
  Slots with diagnostic item 3 (the llms.txt truth pass) in the tiny-fix
  tier. Mission test: a dead page as the site's associated answer for
  any query is pure loss; the redirect costs nothing and protects every
  other item's credibility.
- **H2. A header block for the picks boards, on the /picks/mlb
  pattern.** A short server-rendered block for /picks/games (and the
  per-market board template where it is shared): what the page is,
  today's date, when the card publishes, and one record line pointing
  to /results — the dated headline numbers from diagnostic item 1,
  reused, not new numbers. *Effort: small.* Slots after diagnostic
  item 4. Mission test: /picks/games is the front door Google already
  chose for the highest-volume query class; giving it the same
  citable form as the rest of the funnel is hygiene, and it is the
  only spend this class gets until a re-check trigger fires.

**The call on the class: hygiene-only.** Fix H1 and H2, run no
publishing program, write no picks content for this class, and let the
monthly retest watch it. Re-check triggers, any one of which reopens
the question: (1) beezy appears on page 1 or in an AI Overview for any
of the 12 simple queries in a monthly retest (halo from the buyer-class
fixes would mean the class is cheaper to contest than it looks today);
(2) the exchange lane is live and the site-effort cap lifts, freeing
budget this class could honestly use; (3) the MLB season approaches
(March 2027), when the MLB branch of this class becomes contestable
with beezy's strongest league in season and its best-formed picks page
live.

## The combined retest instrument

The loop now covers both classes, one run, one file, monthly:

- **22 prompts:** the diagnostic's 10 buyer questions (verbatim from
  ~/workspace/beezy/aeo-prompt-test-2026-11-22.md) plus the 12 simple
  queries (verbatim from
  ~/workspace/beezy/aeo-simple-queries-2026-11-22.md).
- **Same surface:** Google AI Overview (mentioned or not; who was named;
  sources cited) plus page-1 organic (present or not), recorded per
  prompt, with the surface stated honestly each run — Perplexity and
  ChatGPT legs join only when access stops being login-walled.
- **Baselines on record:** buyer class 0/10 answers, 0/10 page 1
  (Nov 22, 2026); simple class 0/12 answers, 0/12 page 1 (Nov 22,
  2026); October's 42-prompt multi-engine set stays a separate
  instrument and is not blended with either.
- **Scoring per run:** per-class movement against baseline, per-prompt
  movement, and the diagnostic's success definitions unchanged (first:
  any wedge buyer question, 2 or 4, moving from absent to cited; for
  this class: any single appearance anywhere counts as the trigger-1
  signal above, not as a win to chase).
- **Filing:** aeo-retest-YYYY-MM-DD.md beside the diagnostic, both
  classes in one table set, so movement in either class is visible on
  one page.
