# RUL-20261123-aeo-fixes — Neon implementation package for the five approved AEO fixes (VERBATIM)

Source: Google AI Studio, temporary chat, Nov 23, 2026, ~6:48–6:55 AM CT. Model selector verified: Gemini 4 Neon (gemini-4-neon), Thinking level High. Grounding with Google Search OFF. Attachments (15,541 tokens at send): MASTER-PROMPT.md, pack-2026-11-23.md, aeo-fixes-brief-2026-11-23.md, aeo-diagnostic-2026-11-22.md, aeo-supplement-simple-queries-2026-11-22.md. Transcription note from the session: AI Studio rendered a few dollar amounts in Items 2–3 as math notation; they were transcribed in plain form and match the plain-text prices in the model's own Item 3 intro. Saved verbatim by Iggy Nov 23, 2026 before any summary.

---

## Verdict and Mission Test

Verdict: Build all five approved AEO (Answer Engine Optimization — structuring pages so AI answer engines and search engines can accurately quote them) items on Beezy's existing routes as specified below.

Mission test: Pass. Every item directly strengthens the waitlist and subscription funnel that funds faster data toward Beezy's self-funding hurdle ($500/month combined net profit sustained for two consecutive months within 90 days of November 16, 2026 — February 14, 2027). Today Beezy scores 0 of 10 on buyer questions and 0 of 12 on simple queries in Google AI Overviews and page-1 organic results, primarily because its real proof asset (a timestamped, auto-graded paper ledger and proprietary projections) is invisible in server-rendered text. All five fixes are bounded, live on existing routes with zero new top-level pages, fit within the mission's ~30% site-effort cap noted in the diagnostic, and can be implemented without adding uncached server compute that would threaten Vercel Hobby limits ahead of the December 8, 2026 boost expiry (OPS-05, OPS-11 / PR #313, OPS-16 / PR #331, OPS-17 / PR #333).

Registry note: This work is cited as AEO. The only existing AEO registry entry in WORKSTREAMS.md is AEO-01 (llms-txt-and-pricing-title, merged November 18, 2026); the November 22 diagnostic and this implementation package have no registry row yet, and no ID is invented here.

Definitions (used throughout):

ROI (Return on Investment): Net profit or loss divided by total amount staked, expressed as a percentage.

+EV (Positive Expected Value): A bet whose available sportsbook odds pay more than the estimated true probability justifies over the long run.

CLV (Closing Line Value): The difference between the odds available when a play was published and the final market odds just before game start.

SSR / ISR (Server-Side Rendering / Incremental Static Regeneration): Rendering HTML on the server (and caching it for a set interval) so search crawlers and AI answer engines can read the full text without executing client-side JavaScript.

HTTP 301: A permanent redirect telling browsers and search engines that an old URL has moved permanently to a live destination.

## Item 1: /results — Dated Headline Numbers Block & Empty Default View Fix

### Ruling on Default View

Chosen option: Render the unfiltered Headline Ledger Summary above the filter controls at all times, and change the default table filter to All Time (sorted newest-first, server-rendering the most recent 25–50 graded plays) so /results never defaults to "0 bets shown" during an offseason or quiet slate.

What would change my mind: If loading the default row slice adds measurable Vercel Fluid Active CPU (OPS-16, OPS-17), serve the first 25 rows from a pre-computed or ISR-cached snapshot rather than querying the full ledger per request—but do not revert to an empty date-window filter.

### Final Copy (Verbatim-Ready)

Public Paper-Tracked Ledger

As of [RESULTS_AS_OF_DATE] · Paper record ([STAKING_BASIS])

From [LEDGER_START_DATE] through [LEDGER_END_DATE], beezy has published and graded [TOTAL_GRADED_BETS] paper plays across [GRADED_LEAGUES_LIST], recording [TOTAL_WINS]–[TOTAL_LOSSES]–[TOTAL_PUSHES] ([TOTAL_WIN_RATE]% win rate), [TOTAL_ROI]% [STAKING_BASIS] Return on Investment (ROI), and [AVG_CLV_ALL]% average Closing Line Value (CLV).

How this record is verified: Every flagged play is timestamped and published before game time, then graded automatically against final results—wins and losses alike, with losing systems included and no picks edited or deleted after the fact.

| Sport | Date Range | Graded Plays | Record (W–L–P) | Win Rate | ROI ([STAKING_BASIS], paper) | Avg CLV | Status |
|---|---|---|---|---|---|---|---|
| [SPORT_NAME] | [SPORT_DATE_RANGE] | [SPORT_GRADED_BETS] | [SPORT_WINS]–[SPORT_LOSSES]–[SPORT_PUSHES] | [SPORT_WIN_RATE]% | [SPORT_ROI]% | [SPORT_AVG_CLV]% | [SPORT_STATUS] |
| All Publicly Settled | [LEDGER_START_DATE]–[LEDGER_END_DATE] | [TOTAL_GRADED_BETS] | [TOTAL_WINS]–[TOTAL_LOSSES]–[TOTAL_PUSHES] | [TOTAL_WIN_RATE]% | [TOTAL_ROI]% | [AVG_CLV_ALL]% | Paper-tracked |

Scope and honesty note: All figures are paper-tracked model results, not real-money sportsbook fills. Individual systems include negative-ROI records; every settled public system is counted above. Leagues still in preview or research ([UNSETTLED_SPORTS_LIST]) are excluded from public totals until promoted. Closing Line Value compares each play's published price against [CLV_BENCHMARK_SOURCE]; beezy tracks CLV on its own graded plays and provides CLV data exports on the $299/yr annual plan (beezy does not sync personal sportsbook accounts).

Read full walk-forward methodology, out-of-sample validation, and per-system results on /models →

Empty-filter fallback copy (shown inside the table area only when a user manually applies a filter that matches zero rows):

No graded plays match the active filter ([ACTIVE_FILTER_LABEL]). Showing 0 filtered rows out of [TOTAL_GRADED_BETS] total graded plays. [Reset filters to All Time]

### Placement and Structure Notes

Place the entire block at the top of /results, immediately beneath the page <h1> and outside the client-side filter container so changing a league, date, or tier filter never zeros out or hides the headline numbers.

Repeat the [SPORT_NAME] table row once for every league that has publicly settled graded plays (at least MLB today). Do not add zero-row placeholder rows for unsettled leagues inside the numeric table; list them in [UNSETTLED_SPORTS_LIST] in the scope note directly beneath the table so crawlers do not misread 0% as an active performance figure.

Use standard semantic HTML (<section>, <h2>, <table>, <thead>, <tbody>, <time datetime="...">) rather than canvas/SVG charts or JavaScript-only stat cards.

### Build Notes for the Code Hand

SSR/ISR requirement: The headline paragraph, per-sport table, and initial 25–50 newest graded rows must be present in the initial server-rendered HTML response (curl https://beezy.fyi/results must return the populated figures and rows, never "0 bets shown").

Compute discipline (OPS-11, OPS-16, OPS-17): Pull the summary figures from a cached/pre-aggregated pipeline output or share an ISR revalidate window (300–600s, consistent with OPS-11 PR #313) rather than scanning raw ledger rows on every page request.

Reference pattern: Match the honesty standard already used on /picks/mlb ("7,259 graded +EV alerts", "+25.8% STRONG / +6.4% LEAN / +3.5% WATCH, paper")—always attach paper, sample size, staking basis, and date range to every ROI figure.

Data consistency: Expose this exact same summary payload to Item 2 (homepage) and Item 5 (/picks/games) so all three pages display identical [TOTAL_GRADED_BETS], [TOTAL_ROI], [AVG_CLV_ALL], and date range values.

## Item 2: Homepage (/) — Compact Story Block (Two Framing Variants for Luc)

### Open Choice (Luc's Call Alone)

The diagnostic noted that pre-launch / waitlist framing aligns with the current 200-bet gate, while also capping Beezy's eligibility in "best value subscription" and head-to-head AI answers. Both variants below are word-for-word identical except for the final framing sentence and primary call-to-action button, so Luc can pick one at review.

### Final Copy (Verbatim-Ready)

#### Variant A — Live Product Framing

Quantitative sports betting projections, +EV scanning, and a public graded ledger

beezy (beezy.fyi) is a quantitative sports betting analytics platform for bettors who want proprietary model projections, live positive Expected Value (+EV) line shopping, and verifiable results instead of hit-rate charts or unverified picks. Across [COVERED_LEAGUES_LIST], beezy publishes its model outputs and grades every flagged play automatically on a public paper ledger—[TOTAL_GRADED_BETS] graded plays at [TOTAL_ROI]% [STAKING_BASIS] Return on Investment (ROI) from [LEDGER_START_DATE] through [LEDGER_END_DATE], paper-tracked, wins and losses alike. Plans are **$0/mo Explorer**, **$19/mo single-sport**, **$39/mo all-access**, and **$299/yr annual**.

Get started immediately on the free $0 Explorer tier, or subscribe to a paid plan for full projections, +EV boards, and annual Closing Line Value (CLV) data exports.

See Plans ($0–$39/mo) → · Public Ledger ([TOTAL_GRADED_BETS] graded) → · Methodology →

#### Variant B — Waitlist / Pre-Launch Framing

Quantitative sports betting projections, +EV scanning, and a public graded ledger

beezy (beezy.fyi) is a quantitative sports betting analytics platform for bettors who want proprietary model projections, live positive Expected Value (+EV) line shopping, and verifiable results instead of hit-rate charts or unverified picks. Across [COVERED_LEAGUES_LIST], beezy publishes its model outputs and grades every flagged play automatically on a public paper ledger—[TOTAL_GRADED_BETS] graded plays at [TOTAL_ROI]% [STAKING_BASIS] Return on Investment (ROI) from [LEDGER_START_DATE] through [LEDGER_END_DATE], paper-tracked, wins and losses alike. Plans are **$0/mo Explorer**, **$19/mo single-sport**, **$39/mo all-access**, and **$299/yr annual**.

beezy is currently in pre-launch: use the free $0 Explorer boards now and join the waitlist to lock in launch pricing when paid tiers open.

Join the Waitlist → · Public Ledger ([TOTAL_GRADED_BETS] graded) → · Methodology →

### Placement and Structure Notes

Place directly at the top of / above the first live table (today's props / recent results boards), styled as a compact, low-height header card (roughly 4–6 lines on desktop) so it does not push Luc's operational boards below the fold.

Use <h1> for the block heading if / currently lacks a descriptive <h1>; otherwise use <h2> so the page keeps a single <h1>.

### Build Notes for the Code Hand

SSR requirement: Render the full story block and its ledger slots on the server using the shared cached summary from Item 1.

Framing alignment check: If Luc selects Variant A, verify with Luc whether the existing pre-launch banner on / and /pricing should be removed in the same release so the homepage does not contradict itself. If Luc selects Variant B, ensure the existing pre-launch banner does not duplicate the exact same sentence immediately above this block (consolidate the banner into this block if redundant).

## Item 3: /compare/oddsjam-alternative — Comparison Table & BettingPros Section

### Final Copy (Verbatim-Ready)

Intro Addition (place above or immediately below the existing intro paragraph)

beezy pricing at a glance: $0/mo Explorer, $19/mo single-sport, $39/mo all-access, or $299/yr annual (includes Closing Line Value data exports). Below is a direct comparison of beezy against OddsJam and BettingPros on pricing, projection method, +EV scanning, and public grading. Competitor details last verified [COMPARE_LAST_VERIFIED_DATE].

Price and Feature Comparison Table

| Feature | beezy (beezy.fyi) | OddsJam | BettingPros |
|---|---|---|---|
| Paid Pricing | $19/mo single-sport; $39/mo all-access; $299/yr annual | $199–$499 [ODDSJAM_BILLING_CADENCE] | [BETTINGPROS_PAID_PRICE] |
| Free Tier | Yes — $0/mo Explorer | [ODDSJAM_FREE_TIER_STATUS] | [BETTINGPROS_FREE_TIER_STATUS] |
| Projection & Pricing Method | Proprietary quantitative models (minutes, usage, injury redistribution) + live +EV odds scanner | [ODDSJAM_CORE_METHOD] | Consensus projections and editorial coverage |
| Live +EV Scanner | Yes (/ev and /ev/projections) | [ODDSJAM_EV_SCANNER_STATUS] | [BETTINGPROS_EV_SCANNER_STATUS] |
| Public Graded Model Ledger | Yes — [TOTAL_GRADED_BETS] paper-graded plays ([TOTAL_ROI]% [STAKING_BASIS] ROI, [LEDGER_START_DATE]–[LEDGER_END_DATE]), wins and losses published on /results ([GRADED_LEAGUES_LIST] settled; [UNSETTLED_SPORTS_LIST] not yet in public results) | [ODDSJAM_PUBLIC_LEDGER_STATUS] | [BETTINGPROS_PUBLIC_LEDGER_STATUS] |
| Closing Line Value (CLV) | Publishes [AVG_CLV_ALL]% average CLV on graded plays; CLV data exports on $299/yr plan (no personal sportsbook-sync tracker) | Yes — shows CLV ([ODDSJAM_CLV_DETAILS]) | [BETTINGPROS_CLV_STATUS] |
| Methodology Transparency | Walk-forward validation, out-of-sample figures, and negative-ROI systems disclosed on /models | [ODDSJAM_METHODOLOGY_STATUS] | [BETTINGPROS_METHODOLOGY_STATUS] |
| Platform | Web app (no iOS/Android app) | [ODDSJAM_PLATFORM_STATUS] | [BETTINGPROS_PLATFORM_STATUS] |
| Best Fit For | Bettors wanting proprietary projections, +EV scanning, and a public paper ledger at $19–$39/mo | [ODDSJAM_BEST_FIT] | Bettors wanting consensus projections and broad editorial coverage |

Table note: beezy performance figures are paper-tracked model results, not real-money fills. Competitor pricing and features verified [COMPARE_LAST_VERIFIED_DATE].

New Section: BettingPros Comparison (append on the same /compare/oddsjam-alternative page)

beezy vs. BettingPros for Player Prop Projections

Bettors comparing alternatives to BettingPros for player prop projections are usually choosing between two different approaches: consensus projections with editorial coverage versus proprietary quantitative models tied to a public ledger.

Own model vs. consensus projections: BettingPros centers on consensus projections and editorial analysis. beezy builds its own quantitative models—incorporating minutes, usage, and injury redistribution—and pairs those outputs with a live positive Expected Value (+EV) scanner to surface where sportsbook lines diverge from model and fair prices.

Public, bounded track record: Every flagged beezy play is timestamped before game time and paper-graded automatically on /results ([TOTAL_GRADED_BETS] graded plays, [TOTAL_ROI]% [STAKING_BASIS] ROI from [LEDGER_START_DATE] through [LEDGER_END_DATE], wins and losses alike, including negative-ROI systems). We also state plainly what is not yet graded publicly: [GRADED_LEAGUES_LIST] systems settle in public results, while [UNSETTLED_SPORTS_LIST] projections are currently in research or preview (details on /models).

Pricing: beezy costs $0/mo (Explorer), $19/mo (single-sport), $39/mo (all-access), or $299/yr (annual, including CLV data exports), compared to BettingPros at [BETTINGPROS_PAID_PRICE].

When BettingPros is the better fit: If you want a mobile app, large-scale daily editorial articles, or consensus expert rankings across every sport, BettingPros fits that workflow better. beezy is web-only and built for bettors who want proprietary model outputs, +EV pricing, and auditable paper grading.

Inspect the Public Ledger (/results) → · Compare Plans (/pricing) →

### Placement and Structure Notes

Keep everything on the existing route /compare/oddsjam-alternative (no new top-level page).

Order on page: (1) Page <h1> and intro with Beezy's prices stated immediately, (2) the 4-column HTML <table> above the fold or directly below the intro, (3) existing OddsJam differentiation prose, (4) the new <h2>beezy vs. BettingPros for Player Prop Projections</h2> section, (5) closing links to /results, /models, and /pricing.

Update the page's <title> and <meta name="description"> to reference both OddsJam and BettingPros (for example: beezy vs. OddsJam & BettingPros: Pricing, Projections & Public Ledger ($0–$39/mo)).

### Build Notes for the Code Hand

Pre-merge verification gate: Before deploying, Iggy or Luc must fill in the 16 competitor verification slots ([ODDSJAM_*] and [BETTINGPROS_*]) from live competitor pricing/feature pages and stamp [COMPARE_LAST_VERIFIED_DATE]. Do not publish unresolved brackets or guessed competitor claims.

HTML structure: Render the comparison table as a real <table> with <th> column and row headers (not CSS flex cards without table semantics) so answer engines can extract row-by-row comparisons cleanly.

Downstream alignment note: Once this page and Item 1 ship, llms.txt will match the real pages (scheduled separately as diagnostic item 3, outside this 5-item package).

## Item 4: H1 — /tools Redirect

### Ruling

Recommended redirect target: /ev via an HTTP 301 (permanent) redirect.

One-line reason: /ev is Beezy's live core betting tool (the +EV scanner, accessible on the $0 Explorer tier and already readable in HTML with its paper-graded record), fulfilling the /tools URL honestly without pretending to be a tout-style "free picks" page.

What would change my mind: If /ev requires login or a paid plan to view any content for an anonymous visitor, redirect /tools to /learn (the free educational guides and calculators hub) instead.

### Placement and Structure Notes

Redirect only. Do not create a "free betting picks" landing page.

Confirm /tools remains absent from sitemap.xml (already verified absent in the November 22 supplement).

### Build Notes for the Code Hand

Add a permanent redirect rule in Next.js config (next.config.js / next.config.mjs under redirects()):

source: '/tools'

destination: '/ev'

permanent: true (emits HTTP 308/301; configure statusCode: 301 explicitly if preferred for standard SEO tooling)

Implementing at the routing config layer handles the redirect at the edge with zero Vercel Fluid Active CPU cost (OPS-16, OPS-17).

Verify after deploy: curl -I https://beezy.fyi/tools returns 301 (or 308) pointing to https://beezy.fyi/ev, and https://beezy.fyi/ev returns 200.

## Item 5: H2 — /picks/games Server-Rendered Header Block & Sitemap Fix

### Final Copy (Verbatim-Ready)

Daily Model Game Projections — [TODAY_DATE_LONG]

Date: [TODAY_DATE_SHORT] · Daily card publishes: [GAMES_PUBLISH_TIME_CT] CT · Lines updated: [LINES_LAST_UPDATED_RELATIVE]

This board compares beezy's quantitative game probabilities against current sportsbook prices across today's active slates ([ACTIVE_GAMES_LEAGUES_LIST]), listing matchups where the model price sits above the market. Rows tagged "Unvalidated" come from leagues or models running live for research and preview that are not yet settled in beezy's public results ledger—see Methodology (/models) for each sport's current validation status.

Public ledger record ([GRADED_LEAGUES_LIST] settled systems, [LEDGER_START_DATE]–[LEDGER_END_DATE]): [TOTAL_GRADED_BETS] paper-graded plays at [TOTAL_ROI]% [STAKING_BASIS] ROI and [AVG_CLV_ALL]% average CLV, wins and losses included (View full ledger on /results →).

Reading the table: Model Side is the side beezy prices above the market; Model Prob is beezy's estimated win probability; Gap is the difference between model probability and implied market probability; Best Price is the strongest available sportsbook odds scanned.

Sitemap Fix (One Line)

Add https://beezy.fyi/picks/games to sitemap.xml inside the existing sitemap generator (which currently outputs 104 URLs without /picks/games), with lastmod tied to the daily card publish date.

### Placement and Structure Notes

Place the header block at the very top of /picks/games, directly above the existing 10-row live games table and sort note ("192 more games have no side above the market").

Keep the block visually compact (matching the /picks/mlb template structure, without adding long essays above the live board) so users and Luc still see the live table immediately.

Keep the "Unvalidated" disclosure explicit in the header so answer engines never falsely attribute MLB's settled public ROI to unvalidated NBA/NHL game rows.

### Build Notes for the Code Hand

SSR/ISR requirement: All text in the header block—including [TODAY_DATE_LONG], [GAMES_PUBLISH_TIME_CT], and the reused Item 1 ledger record line—must be server-rendered in the HTML response, not populated solely after client hydration.

Shared data & compute discipline (OPS-11, OPS-16, OPS-17): Reuse the exact same cached ledger summary object built for Item 1 so /picks/games adds no extra database or ledger scan on render. Keep revalidation aligned with existing ISR caching policy.

Template reuse note: Per the November 22 supplement, if /picks/games shares a board header component with other game-market pages, keep the date/publish-time/ledger-link layout reusable while passing each route's accurate validation scope.

## (a) Full List of Number and Data Slots Used

Every bracketed slot used across Items 1–5 is listed below. No number was invented.

Ledger, Date, and Site Slots (from Beezy's grading pipeline / site config)

[RESULTS_AS_OF_DATE] — Date the /results summary was last computed (Item 1).

[TOTAL_GRADED_BETS] — Total count of publicly graded paper plays across all settled leagues (Items 1, 2, 3, 5).

[GRADED_LEAGUES_LIST] — Comma-separated list of leagues with settled plays in /results, e.g., MLB (Items 1, 3, 5).

[LEDGER_START_DATE] — Earliest graded play date in the public ledger (Items 1, 2, 3, 5).

[LEDGER_END_DATE] — Latest graded play date in the public ledger (Items 1, 2, 3, 5).

[TOTAL_WINS] — Total graded wins across all publicly settled plays (Item 1).

[TOTAL_LOSSES] — Total graded losses across all publicly settled plays (Item 1).

[TOTAL_PUSHES] — Total graded pushes/voids across all publicly settled plays (Item 1).

[TOTAL_WIN_RATE] — Overall graded win rate percentage (Item 1).

[TOTAL_ROI] — Overall signed paper ROI percentage across all publicly settled plays (Items 1, 2, 3, 5).

[STAKING_BASIS] — Exact staking basis used in /results, e.g., flat-stake / 1-unit flat (Items 1, 2, 3, 5).

[AVG_CLV_ALL] — Overall signed average CLV percentage across publicly graded plays (Items 1, 3, 5).

[CLV_BENCHMARK_SOURCE] — Closing line reference used to compute CLV, e.g., closing sharp/consensus line (Item 1).

[UNSETTLED_SPORTS_LIST] — Leagues live for research/preview that are not yet publicly settled in /results (Items 1, 3).

[SPORT_NAME] — Per-sport table row: settled league name (Item 1).

[SPORT_DATE_RANGE] — Per-sport table row: date range of settled plays for that league (Item 1).

[SPORT_GRADED_BETS] — Per-sport table row: graded play count for that league (Item 1).

[SPORT_WINS] — Per-sport table row: graded wins for that league (Item 1).

[SPORT_LOSSES] — Per-sport table row: graded losses for that league (Item 1).

[SPORT_PUSHES] — Per-sport table row: graded pushes for that league (Item 1).

[SPORT_WIN_RATE] — Per-sport table row: win rate percentage for that league (Item 1).

[SPORT_ROI] — Per-sport table row: signed paper ROI percentage for that league (Item 1).

[SPORT_AVG_CLV] — Per-sport table row: signed average CLV percentage for that league (Item 1).

[SPORT_STATUS] — Per-sport table row: status label, e.g., Publicly settled or Offseason — settled (Item 1).

[ACTIVE_FILTER_LABEL] — Dynamic label of the user's selected filter when 0 rows match (Item 1).

[COVERED_LEAGUES_LIST] — Active league list displayed on the homepage, matching the site's covered sports (Item 2).

[COMPARE_LAST_VERIFIED_DATE] — Date competitor facts in the Item 3 table were verified (Item 3).

[TODAY_DATE_LONG] — Current server date in long format, e.g., November 23, 2026 (Item 5).

[TODAY_DATE_SHORT] — Current server date in short format, e.g., Nov 23, 2026 (Item 5).

[GAMES_PUBLISH_TIME_CT] — Daily publish time for /picks/games in Central Time (Item 5).

[LINES_LAST_UPDATED_RELATIVE] — Timestamp or relative freshness string for /picks/games odds updates (Item 5).

[ACTIVE_GAMES_LEAGUES_LIST] — Leagues currently appearing on the /picks/games slate, e.g., NBA and NHL (Item 5).

Competitor Verification Slots (must be verified before publishing Item 3)

[ODDSJAM_BILLING_CADENCE] — Verified billing cadence/tier label for OddsJam's $199–$499 tiers.

[ODDSJAM_FREE_TIER_STATUS] — Whether OddsJam offers a permanent free tier or trial only.

[ODDSJAM_CORE_METHOD] — Verified one-line description of OddsJam's core method.

[ODDSJAM_EV_SCANNER_STATUS] — Verified availability and tier gating of OddsJam's +EV scanner.

[ODDSJAM_PUBLIC_LEDGER_STATUS] — Whether OddsJam publishes a public, timestamped, auto-graded model ledger.

[ODDSJAM_CLV_DETAILS] — Verified scope of OddsJam's CLV display.

[ODDSJAM_METHODOLOGY_STATUS] — Verified methodology / out-of-sample disclosure status for OddsJam.

[ODDSJAM_PLATFORM_STATUS] — Verified OddsJam platform availability (web / iOS / Android).

[ODDSJAM_BEST_FIT] — Verified neutral one-line buyer fit description for OddsJam.

[BETTINGPROS_PAID_PRICE] — Verified current BettingPros paid subscription pricing.

[BETTINGPROS_FREE_TIER_STATUS] — Verified BettingPros free tier availability.

[BETTINGPROS_EV_SCANNER_STATUS] — Verified availability of a live devigged +EV scanner on BettingPros.

[BETTINGPROS_PUBLIC_LEDGER_STATUS] — Whether BettingPros publishes a public, timestamped, auto-graded model ledger.

[BETTINGPROS_CLV_STATUS] — Verified availability of CLV display or exports on BettingPros.

[BETTINGPROS_METHODOLOGY_STATUS] — Verified disclosure of BettingPros's projection methodology.

[BETTINGPROS_PLATFORM_STATUS] — Verified BettingPros platform availability (web / iOS / Android).

## (b) Facts Needed That Were Not in the Pack

The following details were not in pack; each was handled via a bracketed slot or a conditional build check rather than assumed:

Exact live /results ledger totals, date range, per-sport splits, win rate, ROI, average CLV, staking basis, and CLV closing-line benchmark: Not in pack. (The diagnostic cited pieces from other pages—7,259 graded +EV alerts on /picks/mlb and 7,367 graded MLB scanner plays at +7.7% ROI on /ev—but did not contain the unified /results ledger figures.) Handled with pipeline-bound slots so /results, /, /compare/oddsjam-alternative, and /picks/games pull one synchronized source of truth.

Exact technical cause of "0 bets shown" on /results: Not in pack (the diagnostic noted it may be a default filter artifact or client-side hydration state). Handled by requiring the Headline Summary Block to sit outside filter state, forcing the default filter to All Time, and requiring SSR for both summary and initial rows.

Current HTML heading hierarchy (<h1> usage) and pre-launch banner markup on / and /compare/oddsjam-alternative: Not in pack. Handled via placement notes directing the code hand to preserve one <h1> per page and avoid duplicating pre-launch banners.

OddsJam full feature specs and billing cadence beyond $199–$499 tiers and CLV support, and all BettingPros pricing/feature specs beyond "consensus projections" and editorial positioning: Not in pack. Handled with explicit competitor verification slots ([ODDSJAM_*], [BETTINGPROS_*]) gated on pre-merge verification.

Whether /ev is publicly readable without login for every anonymous visitor: Partially evidenced (the diagnostic crawler read /ev's MLB scanner record, suggesting public access), but exact auth/tier gating on /ev is not in pack. Handled in Item 4 by naming /ev as the chosen 301 target and specifying /learn as the fallback if /ev is paywalled.

Daily publish time of /picks/games (Central Time) and exact sitemap generator file path: Not in pack. Handled via [GAMES_PUBLISH_TIME_CT] and a generator-agnostic one-line sitemap instruction.

Exact active league list for homepage marketing copy vs. unsettled sports list: The sitemap contains five leagues (MLB, NFL, NHL, NBA, soccer), while OPS-17 mentions NCAAB on /ev/games and /models states NFL/NHL/NBA projections are not yet in public results. Exact public-facing lists are slotted ([COVERED_LEAGUES_LIST], [GRADED_LEAGUES_LIST], [UNSETTLED_SPORTS_LIST]) for verification against /models before build.

===== END VERBATIM =====

Iggy's verification notes (Nov 23, 2026): model and grounding verified by the session report (Gemini 4 Neon, grounding OFF). No number invented — every figure is a bracketed slot or a price Luc supplied. /ev anonymous readability, the one fact Item 4 hinged on, verified by Iggy directly Nov 23: beezy.fyi/ev serves the full board and its MLB record block (7,367 graded, +7.7% ROI flat stakes) to an anonymous text fetch, so the /ev redirect target stands and the /learn fallback is not needed.
