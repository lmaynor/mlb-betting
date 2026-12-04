# Argon review packet: IA program stage S1 (ia.ts amendments + mechanical renames)

For the Q6(c) pre-merge review gate (Decision 20). PR: feat/ia-s1-amendments (base main @ ada59aa8). Pipeline stage touched: all (contract layer). This packet is the review instrument; the consult itself is run by the orchestrator.

## What changed

1. **lib/ia.ts header replaced with the ruling's amendment block, byte for byte** (Q1). A short supplementary route-notes comment follows it (sport ribbon absence, hidden /picks/games, redirect facts the block does not state). No rule in the block was altered.
2. **NAV rename (Q6b item 4):** top-level item "Odds Terminal" becomes "Scanner" (href /ev unchanged). The /ev section tab becomes "Odds Screen" (short label "Odds" kept).
3. **Q1(g) fixes:** Results first tab "Ledger" renamed "Settled Bets"; the four /analytics?tab= section tabs collapse into one "Analytics" tab, and AnalyticsClient gains internal sub-tabs (Bankroll | Calibration | Books | Health) driving the same ?tab= state. `Section` gains a `label` so the tab strip's accessible name reads "Scanner views" etc., not the internal id. `tabActive` generalized: a tab href with no ?tab= query is active on its path.
4. **LiveTicker un-sticky (Q1(e)):** removed from the sticky chrome in app/layout.tsx; SectionTabs moved inside the sticky chrome so pinned chrome is exactly the two ruled rows. The ticker now renders through a route gate (components/layout/ticker-slot.tsx) as a non-sticky strip at the top of the body on Home and Scanner routes only, scrolling away with the page. (First implementation embedded it in each page component; that broke the /ev/games page tests, which render the page in a client test renderer that cannot host an async server component. The gate keeps placement identical with no page-level coupling.) Its label stays "Latest results" because its content is settled results.
5. **Mechanical renames everywhere the old names were user-facing:** /ev H1 and metadata ("Odds Screen"), landing links and buttons, pricing summary, filter-bar and market-prices references, the model detail link ("Every {sport} projection in the Scanner"), sport board empty-state copy, /edge empty-state link, two Learn article link texts, PWA manifest shortcuts ("Odds Screen", "Prop Research" with short "Props", "Settled Bets").
6. **Footer mirrors ia.ts (audit NAV-4/NAV-7):** columns are now Scanner / Picks / Results / Sports / Company / Legal with canonical labels in section tab order, each destination once (Results and Models no longer duplicated into other columns). Grid widened to six link columns.

## Stranger-question answers for touched routes

- Scanner (/ev): "What is every book charging for this prop right now, and where does a price break from consensus?" The nav item now names the section (Scanner), not this one view.
- Results (/results): "What happened, and is it real?" First tab now reads Settled Bets, the same words the header block uses; Analytics is one destination whose four sub-views switch inside the page.

## Deviations and open flags

- **"TickerTape labeled Live Odds Ticker" (from the build brief): no component named TickerTape exists on main @ ada59aa8** (searched app/, components/, lib/ and every worktree). The only tape-like components are the two settled-results tickers. Relabeling a results ticker "Live Odds Ticker" would misdescribe its content, so no rename was applied. Flagged for the orchestrator: if a TickerTape lands from a parallel branch, it should carry the "Live Odds Ticker" label there.
- Picks tabs are unchanged in this stage (Daily Card / Top Signals / Graded History); the Picks restructure is stage S3, and the amended header already states the target.
- Brand wordmark size and the quiet right cluster (Q1(e) row 1 detail) ride with stage S5 (chrome), not this rename stage.
