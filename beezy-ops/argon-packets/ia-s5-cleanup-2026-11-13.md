# Argon review packet: IA S5, mode and surface cleanup (Decisions 19, 21, 22)

PR: feat/ia-s5-cleanup, stacked on the S4 branch.

## What shipped vs the ruling

1. **SGP Proxies mode deleted (Decision 19).** The cleaned 5-mode set renders everywhere: +EV Scanner,
   Market Outliers, Arbitrage, Middles, Alt Ladders (renamed from Alt & Tail Ladders in the same pass,
   MODES and the ia.ts registry together). Removed: the mode's filters (desktop bar and mobile sheet),
   its results views, its row/card/badge components, its hook state and badge counter. ?view=sgp now
   fails mode validation and lands on +EV Scanner. The engines stay: OddsScreenMode still carries 'sgp'
   and computeSgpProxies and its tests are untouched, exactly as ruled (surface only).
2. **Warning badges became pipeline tags.** TopPicksTable stamps: OFFICIAL PLAY for official rows,
   TRACKED · MODEL ESTIMATE / TRACKED · MARKET SCAN for tracked rows, CANDIDATE · MODEL ESTIMATE /
   CANDIDATE · MARKET SCAN for the rest, origin from the row's basis. The Prop Research card's gold
   "Unvalidated" label is replaced by a source badge on every row (MARKET SWEEP / MODEL PROJECTION), and
   the LiveTicker's UNVALIDATED chip is gone. The paper-ledger sentence now appears exactly twice: the
   footer and the /results header.
3. **ResearchTabs deleted**, component and its one render; /edge/projections and /picks/[sport]/projections
   redirects to /ev/projections are untouched and still tested.
4. **/edge cockpit (Q4(a), F-P1).** The sort labeled BEST +EV no longer sorts flagged rows first: NET EV %
   is a true numeric sort. L10 sort is null-aware (a row with no L10 log sinks below every measured row;
   it never sorts as a rate), and the card reads "L10: n/a" with no log. A visible Source filter
   (All sources | Market Sweep | Model Projection) sits beside Confidence.
5. **Results population selector (Decision 19).** Three chips: Official Daily Card (the default view,
   including bare /results), All Tracked Paper, +EV Alerts (the ledger's EV-system pool). ?population=
   daily from PR #254 still works; the population sections (metric strip, season curve, per-system table)
   stay with All Tracked Paper.
6. **BottomNav and drawer (Q4(b)).** Five slots: Home, Scanner, Daily Card (/picks), Results, Menu. Menu
   is a button firing window event 'beezy:open-menu', which the Nav listens for to open its drawer. The
   drawer now opens with Learn, then the NAV tree, then every section's tabs, then the existing Install /
   Discord / X / account rows. The desktop bar's right cluster is quieted (Install, Discord, X removed;
   all three remain in the drawer and footer) and the wordmark uses a new 'bar' size (32px mark, 23px font).
7. **Projections hygiene (F-J1 + the URL standard).** League/view/sport pills preserve the shared filter
   params instead of rebuilding the URL; ?tier= and ?result= are stripped by redirect on arrival.

## Deviations to rule on

1. **Cockpit default sort is Net EV %, not Beezy Score.** Q4(a) allows "Pure Beezy Score descending (or
   Net Edge % descending)"; cockpit rows carry no Beezy Score (sweep rows are explicitly score-less in
   the feed type), so the default is the permitted alternative, now honestly labeled and honestly sorted.
2. **The Game Lines model pane still says UNVALIDATED in code comments only.** Every rendered instance
   was replaced; the remaining occurrences are source comments in app/ev/games, not UI. Flagging in case
   the gate wants comments scrubbed too.

## Stranger answers for touched routes

No stage or question changed. /edge rows now answer "where did this row come from" on the row itself
(MARKET SWEEP / MODEL PROJECTION), which is the Q1(b) population sentence made visible.
