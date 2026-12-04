# Props, Projections, and navigation audit

Date: 2026-11-13. Status: audit only. No code was changed and no PR was opened.
Baseline: commit `5aa3ddd0486dc9ea7d749d99782faf4453306562` (origin/main after PR #246 merged). All file and line references are against that commit, read from a read-only `git archive` extract.
Method: code-derived findings (routes, components, data paths, class names, state code). Nothing here is screenshot-verified; a generic subagent cannot drive the live browser, so visual claims are stated as what the code builds, not what a rendered page was seen to do.
Scope: the boards side (Scanner section) plus global navigation structure. The picks side (Daily Card, Top Signals, Graded History, Results, signal tiers) is covered by a sibling alignment pass; overlaps are noted, picks-side changes are not proposed here.
Baseline note on Tools: PR #249 (Tools tab removal) is approved and open but is NOT in this baseline commit, so Tools still appears in the navigation inventory below. Its entries are already condemned by that PR and are not treated as new findings to redesign.

## Verdict first

Luc's three complaints, measured against the canonical IA in `beezy-vip/lib/ia.ts`:

| Complaint | Drift from ia.ts | Gap in ia.ts itself |
|---|---|---|
| Props is circular back to Projections | Partly. `ResearchTabs`, the footer grouping, and link naming contradict ia.ts. | Root cause. ia.ts gives all four Scanner views ONE shared question and gives /edge no definition of its own, and it never states how the two populations relate. |
| Filters are muddy | Partly. Several labels contradict the surface's own code (sort comparators, Clear, "market" chips). | Mostly. ia.ts governs pages and tabs only. It says nothing about filter vocabulary, filter state, or defaults, so every surface invented its own. |
| Nav is clunky | Partly. The footer and a duplicate in-page tab system contradict ia.ts's grouping and labels. | Mostly. ia.ts itself names the top-level item after one of its tabs, and it is silent on chrome stacking, mobile navigation, and the footer. |

The short version: the implementation mostly does what ia.ts says. The circularity and the clunk are substantially designed in, or left unspecified, at the ia.ts level. The fixes in the synthesis section are therefore written as amendments to ia.ts, not as a replacement map.

## 1. The declared design (ia.ts) vs what the code does

`lib/ia.ts:1-20` declares itself "the ONE place that says which pages exist in the top nav and which pages are views of the same section." Its Scanner section answers one question, "what is mispriced right now?", and contains four views:

- `/ev` Odds Terminal: "every book's player-prop price"
- `/ev/projections` Projections: "the model's lambda for every player prop and NBA / NHL game line, UNVALIDATED"
- `/ev/games` Game Lines: "every game's lines and prices: board + card, UNVALIDATED"
- `/edge` Prop Research: glossed only as "(prop research view)"

Three facts about the declared design matter for everything below:

1. **One question covers four views.** ia.ts never gives Projections and Prop Research distinct questions. Their distinctness rests entirely on the parenthetical glosses, and the /edge gloss is a label, not a definition. This is the design gap at the root of the circularity complaint.
2. **ia.ts is silent on the population relationship.** Nothing in ia.ts says the Prop Research cockpit is built out of projection rows, or forbids it. The data overlap documented in section 3 is neither sanctioned nor prohibited by the declared design. It is simply unaddressed.
3. **ia.ts governs pages and tabs, nothing below that.** It says nothing about filters, filter state, in-page mode systems, chrome stacking, mobile navigation, or the footer. Sections 4 and 5 show each surface filling that silence differently.

Where the implementation does follow ia.ts, for the record: there is no global sport ribbon (ia.ts forbids it; sport is chosen with in-page pills); the SectionTabs strip is rendered from ia.ts's SECTIONS data; and the projections redirects (section 3, C-3 and C-4) are the behavior ia.ts's header describes.

## 2. Definitions as found

### Projections, `/ev/projections`

Declared (ia.ts): the model's lambda for every player prop and NBA/NHL game line, unvalidated. Page metadata at `app/ev/projections/page.tsx:16-19`; doc comment at lines 42-48.

As found, in one sentence: **Projections shows, for one league and one day, the model's expected value (lambda) for every player prop the site prices, priced or not, in one table against the market, with a separate game-lines view for the NBA/NHL game engines.**

- Props view (default): loads `loadSportBoard(league, viewer, { view: 'projections' })` (`app/ev/projections/page.tsx:113-141`). Non-MLB boards come from `apiGetSportProjections` with a 1,200-row limit (`lib/sport-board-data.ts`) and include rows with no line. MLB is a different lineage: `apiGetTodayAllPredictions()` adapted through `fromMlbProjections(buildMlbProjections(...))`.
- Columns and visuals: lambda range, model vs market, form bars, best price, edge (`SportProjectionsBoard` with `visuals`).
- Game lines view: NBA/NHL game-engine projections via `apiGetGameProjections` (lines 85-110).
- Filters run through the shared picks filter system (`FilterBar`, `parsePickFilters`, `applyPickFilters`), URL-backed.

### Props (Prop Research), `/edge`

Declared (ia.ts): "prop research view." Page metadata at `app/edge/page.tsx:15-21` describes a multi-sport prop research cockpit: lines with L10 game logs, volume trends, every book price.

As found, in one sentence: **Prop Research is two products under one H1: a cross-sport shortlist inspector (the cockpit) built from sweep-flagged rows plus the top 200 priced projection rows per league for NBA, NHL, and NFL, opened one at a time against game logs and every book's price; and, for MLB only, a separate model board of today's scored predictions, default-filtered to Kelly-qualified rows.**

The cockpit population is neither of the two things a reader would guess:

- It is not "every flagged line." `lib/cockpit-loader.ts:12-20` merges the outlier-sweep cockpit feed (`apiGetEdgeCockpit`, default limit 60) with the daily projection boards for NBA/NHL/NFL (`apiGetSportProjections`, limit 400 each). The header of `lib/cockpit-players.ts:1-6` states the sweep only emits a row when a book hangs a price well off market, so the list is built from the projection board.
- It is not "all projections" either. `projectionToCockpitRow` (`lib/cockpit-players.ts:29-55`) requires a priced line, converts the row to `source: 'model'`, `shadow: true`, `flag: false`, and shows EV only when the edge is not capped and at least 3 books quote it. `withProjectionPlayers` (lines 74-108) sorts each board by Beezy Score then absolute model edge and adds at most 200 players per league. A sweep row for the same sport, player, and stat replaces the projection row and keeps its flag, form, and all-books data.
- MLB projection rows are never added to the cockpit (the boards list is nba/nhl/nfl). MLB reaches the cockpit only through sweep rows. MLB's second product, the Model Board, loads `apiGetTodayAllPredictions()` filtered to `system !== 'EV'`, enriched and sorted by edge descending (`app/edge/page.tsx:59-64`, `128-131`), and the client default-filters it to Kelly-qualified rows.
- Cockpit display rule (`app/edge/edge-client.tsx:929`): the cockpit shows for every non-MLB sport unconditionally, and for MLB only when the internal view toggle is set to 'cockpit'. State at lines 781-782 defaults `sport` to 'all' and `view` to 'cockpit' when a feed exists.

### Where the jobs genuinely differ, and where they do not

Genuinely different:

- **Census vs shortlist.** Projections is a one-league, one-day census table (up to 1,200 rows, including unpriced rows). Props is a cross-sport shortlist with a deep-dive inspector (priced rows only for projection-derived entries, top 200 per league, plus sweep rows carrying richer book and form payloads).
- **Reading mode.** Projections is scan-and-compare in a table. Props is pick-one-and-investigate: L10 game log against the line, opportunity and volume trend (or MLB Statcast), and a multi-book odds matrix in `app/edge/cockpit.tsx`.
- **State model.** Projections filters live in the URL and are shareable. Every Props control is local component state (section 4).

Not different:

- **The underlying rows.** The same NBA/NHL/NFL projection rows appear on both surfaces, under different names and different cuts. The cockpit literally re-skins projection rows as cards. MLB overlaps too, through different adapters and different sub-populations.
- **The declared question.** ia.ts assigns both surfaces the same question ("what is mispriced right now?"), so at the design level there is currently no stated difference for a reader to learn.

## 3. Circularity evidence

Each item is tagged: DRIFT (implementation contradicts ia.ts), DESIGN (ia.ts itself produces or permits it), or DECLARED (ia.ts states this behavior outright).

- **C-1, taxonomy contradiction. DRIFT.** ia.ts makes Projections and Prop Research sibling tabs of Scanner. `components/picks/research-tabs.tsx:5-11` calls them "The two halves of Prop Research": `{ id: 'cockpit', label: 'Prop cockpit', href: '/edge' }` and `{ id: 'projections', label: 'All projections', href: '/ev/projections' }`. Projections is simultaneously a sibling of Prop Research and a half of it. The component is not in ia.ts at all; it is a second, competing taxonomy living inside one of the two pages.
- **C-2, one-way local link with a hardcoded active state. DRIFT.** `ResearchTabs` renders only on `/edge` (`app/edge/edge-client.tsx:954`) with `active="cockpit"` hardcoded, so even when the MLB Model Board is on screen the tab strip claims the cockpit is active. `/ev/projections` does not render ResearchTabs at all; its local pills are Player props / Game lines plus league pills (`app/ev/projections/page.tsx:61-83`). The only way back from Projections to Props is the global SectionTabs strip.
- **C-3, literal circular route. DECLARED.** `app/edge/projections/page.tsx:3-7`: `/edge/projections` permanent-redirects to `/ev/projections`, preserving all query params. A reader on Props who follows a "projections" path lands on the sibling tab, whose section strip offers Prop Research straight back.
- **C-4, second redirect funnel. DECLARED.** `app/picks/[sport]/projections/page.tsx:6-12` permanent-redirects to `/ev/projections?league=<sport>`, preserving filters. ia.ts's header (lines 17-18) states this design directly: projections are not part of the picks pages. The redirects work as designed; they are listed because they make the circle a literal route, and because C-1 teaches the reader a taxonomy the redirects then contradict.
- **C-5, shared data and shared components under different names. DESIGN.** Both surfaces consume `apiGetSportProjections`. The shared picks filter system drives Projections; the cockpit ignores it and keeps private local state. `SportProjectionsBoard`'s own header comment (`components/picks/sport-projections-board.tsx:36-40`) calls it "the one table every sport's picks, projections and system pages render." ia.ts never addresses any of this sharing, so nothing tells a reader (or a future builder) which parts are meant to be common and which are meant to distinguish the surfaces.
- **C-6, naming drift in links. DRIFT.** The footer groups `/ev`, `/ev/projections`, and `/edge` under a column titled "Picks" (`components/layout/footer.tsx:45`), a grouping ia.ts does not have. The model detail page links to `/ev/projections?league=...` as "Every {sport} projection in the Odds Terminal" (`components/models/projection-model-detail.tsx:165`), a third umbrella name for the same destination; in ia.ts, Odds Terminal is `/ev`, not the Scanner section.
- **C-7, the root: no distinct definitions to be circular against. DESIGN.** Scanner's single question in ia.ts covers all four views, and /edge's gloss is "(prop research view)". Props and Projections are circular partly because the declared design never separated them. Any build that only removes links (C-1, C-2, C-6) without amending the definitions leaves the root in place.

## 4. Filter inventory and defect list

"Muddy" resolves into three causes: the word "market" means three different things across the two surfaces (the stat being priced in the cockpit, a model system on the MLB board and in FilterBar); two sibling tabs use opposite state philosophies (URL-backed and shareable on Projections, local and disposable on Props) with nothing in ia.ts governing either; and several labels promise behavior their code does not deliver. Defects are numbered F-P (Props cockpit), F-M (MLB Model Board), F-J (Projections), F-X (cross-cutting).

### 4.1 Props cockpit controls (`app/edge/cockpit.tsx`, `app/edge/edge-client.tsx`)

All cockpit controls are local `useState` (cockpit.tsx:533-537; sport in the parent). Nothing is in the URL, nothing is shareable, everything is lost on navigation.

| Control | What it actually does | Default |
|---|---|---|
| Sport tabs (parent, edge-client.tsx:955-969) | All Sports / MLB / NFL / NHL / NBA with counts; selects the sport subset | 'all' if a feed exists, else 'mlb' |
| Market (cockpit.tsx:621-625) | Segmented control over stats present in the current sport subset, with counts; filters `r.stat === activeMarket` (lines 560-563) | All markets |
| Sort (lines 628-630) | BEST +EV / L10 HIT% / STARTS SOON segmented control | BEST +EV |
| Confidence (lines 630-631) | Options "All players" / "Flagged only"; filters `r.flag` only (line 562) | All players |
| Search (lines 633-638) | Matches player, team, and matchup (line 563); placeholder says "Search player or team" | Empty |

Defects:

- **F-P1, "BEST +EV" is not an EV sort.** The comparator (lines 565-569) sorts flagged rows first, then EV. The label promises a pure EV ranking the code does not produce.
- **F-P2, "L10 HIT%" is hollow for most of the list.** Projection-derived rows carry `recentForm: null` (`lib/cockpit-players.ts:48`), so their L10 rate is null, sorts as -1, ties, and falls back to EV. The majority of the list cannot support the ranking the label implies.
- **F-P3, "Confidence" is a group name the control does not earn.** The only cut available is sweep-flag status. There is no filter by source (sweep vs model) even though the two populations carry different validation status, a distinction the inspector itself draws in copy (`cockpit.tsx:419`, tracked vs preview/model rows). A reader can narrow to flagged rows but cannot ask for "model rows only" or "sweep rows only."
- **F-P4, market selection silently evaporates and reappears.** On a sport switch, a selected market that does not exist in the new sport is coerced to 'all' through a derived fallback (`activeMarket`, lines 555-556) with no visible notice. The stored selection is not cleared, so switching back to the original sport silently restores the old market. Neither behavior is announced.
- **F-P5, search is broader than its label.** The code also matches matchup. Harmless, but undocumented; listed because the same pattern (label narrower than code) recurs across both surfaces in less harmless forms.

### 4.2 MLB Model Board controls (`app/edge/edge-client.tsx`)

State at lines 781-799; rendered at lines 1036-1108. All local state.

| Control | What it actually does | Default |
|---|---|---|
| Players / Games mode tabs | Switches the row population | Players |
| Matchup select (lines 484-533, 1049) | Filters `game_pk` | All matchups |
| Pos (players mode only) | Filters `p.position` | All |
| Sort | Edge / Start time / Longest odds | Edge |
| Min edge slider | Filters model edge, 0 to 20% (line 868) | 0% |
| Qualified toggle | Filters `p.kelly_triggered` (line 870) | ON |
| Active only toggle | Excludes status out / il (line 869) | Off |
| Top 10 toggle | Truncates after sort (line 889) | Off |
| "Market" chips (lines 1091-1108) | Filter `p.system` (line 867); chips render `systemLabel(m)` | None selected |
| Search | Matches player, teams, and system | Empty |
| Bankroll $ input (line 789) | Not a filter. It sizes stakes in the detail view and slip. | n/a |

Defects:

- **F-M1, the "market" chips are not markets.** The state variable is named `markets` (line 787) and the code comment says "Market chips" (lines 1091-1108), but the control selects model SYSTEMS (`p.system`). On the same page, in the cockpit, "market" means the stat. A reader moving between the two halves of /edge meets the same word doing two jobs, and on the Model Board the word is simply wrong for what the chips contain.
- **F-M2, the board's defining gate is a minor toggle.** Qualified defaults ON, so the board's first impression is a gated subset of the scored predictions, and the gate is explained only in a hover `title` (line ~1080). The population definition of the whole surface rides on a control most readers will never hover.
- **F-M3, Clear does not clear.** `hasFilters` (line 895) excludes `qualifiedOnly` and sort, so a reader who only turned Qualified off sees no Clear button at all. The Clear handler (lines 1086-1088) resets matchup, position, systems, min edge, hide-inactive, query, and top-only, and forces `qualifiedOnly` back to TRUE: a reader who deliberately opened the gate and hits Clear gets the gate silently re-applied.
- **F-M4, a non-filter sits in the filter row.** Bankroll $ changes stake sizing, not the visible rows. Its placement teaches readers to read it as a filter and to wonder why the list does not change.
- **F-M5, mode switching resets inconsistently.** Switching Players/Games resets position and systems but not matchup, min edge, query, or toggles. There is no stated rule for what a mode switch should preserve, and the current split is not discoverable from the UI.
- **F-M6, search placeholder understates the match.** The code matches system as well as player and team; the placeholder names only player and team.

### 4.3 Projections filters (shared picks filter system)

The props view stacks DayToggle, GamesStrip, and FilterBar above the board (`app/ev/projections/page.tsx:121-130`).

| Control | What it actually does |
|---|---|
| DayToggle (`components/picks/day-toggle.tsx`) | Day chips; switching day deletes `game`/`date`/`day` and preserves other filters |
| GamesStrip (`components/picks/games-strip.tsx:42-49`) | Game cards toggle `?game=`; preserves all other params |
| League / view pills (`app/ev/projections/page.tsx:66-83`) | Links built from `league`/`view`/`sport` only |
| FilterBar Search (`components/picks/filter-bar.tsx`) | Applies on Enter or blur only |
| FilterBar Market | Filters `BoardRow.system` via `applyPickFilters` (`lib/board-rows.ts`) |
| FilterBar Show (Signal) | Options in `lib/picks-filters.ts:20-26`: Has a line / Model + market agree / +EV only / Strong (cut+) / Lean or better (cut+) |
| FilterBar Book | Filters on the row's single displayed best-price book |
| FilterBar Sort + direction | URL-backed |
| Result | Not rendered on Projections (no `showResult` passed) |

Defects:

- **F-J1, two persistence models on one page.** DayToggle and GamesStrip preserve the rest of the filter state; the Player props / Game lines / league pills discard all of it, silently, because they are constructed from only `league`/`view`/`sport`. Switching league is the most common action on the page and it is the one that wipes the reader's work.
- **F-J2, "Market" again means system.** The FilterBar Market control filters `BoardRow.system`. The label never says the options are model/system categories. Same word, third surface, same problem as F-M1.
- **F-J3, "+EV only" does not say which EV.** `matchesSignal` (`lib/picks-filters.ts:92-101`) tests `modelEdge ?? marketEv > 0`. The Projections table itself distinguishes "Model edge" and "Price EV" as separate columns. The filter label collapses a distinction the table is careful to keep.
- **F-J4, "Book" filters on one book, and "My books" is a dead control.** The filter tests the row's single best-price book (`BoardRow.book`; offshore books are nulled in `fromSportProjections`), not the set of books quoting the prop. The accurate label is "Best price at." Worse, "My books (none set)" cannot be selected: with no books set, choosing MY deletes the params and sets nothing, so the control silently snaps back, and the explanatory note's render condition (`bookValue === 'MY'`) is unreachable through the UI in that state.
- **F-J5, hidden legacy params can filter the page invisibly.** `parsePickFilters` (`lib/picks-filters.ts:63-83`) still honors `tier` and `result`/`status`, and `applyPickFilters` enforces both, but Projections renders no control for either. `result=win|loss` empties the projections board entirely (every row has `result: null`); `result=pending` keeps everything. A shared link can put the page in a filtered state no visible control can explain or clear.
- **F-J6, the two active-filter counts disagree.** The page header counts with `activeFilterCount(f)` (`lib/picks-filters.ts:106-109`), which includes game, tier, result, and sport. FilterBar's own count excludes game and tier. With only a game (or only a legacy tier) active, the header says results are "after filters" while FilterBar renders no Clear button, even though its `clear()` would remove them.
- **F-J7, the phantom `sport` param.** `parsePickFilters` reads `sp.sport` into `f.sport` and counts it as an active filter, but `applyPickFilters` never uses `f.sport` and the fixed-league FilterBar renders no sport select. On the props view, `?sport=nba` changes nothing (the `league` param chooses the league) yet can register as a filter. On the games view the same `sport` param legitimately selects NBA/NHL via `parseGameSport`. One param, two meanings, one of them inert.
- **F-J8, search gives no feedback model.** It applies only on Enter or blur, with no live filtering and no hint that this is the behavior.
- **F-J9, a third state model on the same page.** Board pagination is separate local state (`SportProjectionsBoard`, page size 80, "Show more"): URL filters, local pagination, and reset-on-click league pills coexist on one surface.

### 4.4 Deep-dive filters inside the Props inspector (for completeness)

The NBA inspector's nested panels are the best-labeled filtering on either surface, and worth naming as the pattern to copy:

- Shot chart filter bar (`app/edge/shot-chart.tsx:362-380`): Games chips (Last 10, Home, Away, vs {opponent}) and Period chips (All, 1st to 4th), a season select, and, when any filter is active, a status line that reports "Filtered: X of Y games" with attempt counts (lines 432-436). The effect of every control is visible in numbers.
- Trends panel (`app/edge/trends.tsx:319-341`): a single Sample window control (default last 20) that drives the game log, distribution, and minutes views together.

Both are local state, consistent with the rest of /edge, but neither mislabels what it does. The mud is concentrated at the list level, not the evidence level.

### 4.5 Cross-cutting filter defects

- **F-X1, "market" has three meanings.** Stat (cockpit), model system (MLB board chips), registry system (FilterBar). One word, three referents, two of them on the same page.
- **F-X2, no state policy exists.** Projections is URL-backed and shareable; Props is local and disposable; the odds screen (for comparison) keeps its mode in the URL via `history.replaceState` and everything else local. ia.ts is silent on state, so each surface chose independently. Verdict: DESIGN gap, with the per-surface inconsistencies above as its local symptoms.
- **F-X3, defaults that redefine populations are not treated as filters.** Qualified ON (F-M2) and the cockpit's flag-first sort (F-P1) both change what the surface IS, not just how it is arranged, and both are presented as minor controls. Nothing in ia.ts or in the surfaces' own conventions distinguishes a population gate from a display preference.

## 5. Navigation inventory and defect list

Judged against two standards only: the gemini-frontend-design skill (single compact desktop nav line; brand wordmark noticeably stronger than menu links; content and dashboard formats open directly into live content; no decorative clutter) and internal consistency with ia.ts and with the surface definitions in section 2.

### 5.1 Inventory (baseline `5aa3ddd`)

**Shell order** (`app/layout.tsx:61-71`): sticky `.site-chrome` containing Nav + LiveTicker; then SectionTabs (outside the sticky chrome, scrolls away); main; Footer; BottomNav.

**Desktop header.** NAV data at `lib/ia.ts:53-60`, rendered at `components/layout/nav.tsx:84-176`. One bar, h-12 / md:h-14, max width 1280. Order: Home `/`; Odds Terminal `/ev` (active prefixes /ev and /edge, `live: true`); Picks `/picks` (prefixes /picks, /cheat-sheet, /sports); Results `/results` (prefixes /results, /analytics, /models); Tools `/tools`; Learn `/learn`. Brand at left: 28px mark, 18px wordmark (`components/ui/brand-mark.tsx`). Links centered. Right cluster: InstallAppButton, Discord icon, X icon, then Sign In or Dashboard + UserButton, and a bright pricing CTA ("Join waitlist" pre-launch, "Upgrade to Pro" otherwise). Mobile header: brand, signed-in user button, burger. The burger menu contains Install, Discord, X, Dashboard or Sign In, and pricing, and no main navigation links at all (comment at nav.tsx:136: "BottomNav handles routing").

**LiveTicker** (`components/layout/live-ticker.tsx`): a desktop-only second row inside the sticky chrome: "Latest results" scrolling W/L ticks plus an "All results" link to `/results`.

**SectionTabs** (`components/layout/section-tabs.tsx`; data in `lib/ia.ts:22-50`). Scanner: Odds Terminal (short "Odds") `/ev`; Projections `/ev/projections`; Game Lines `/ev/games`; Prop Research (short "Props") `/edge`. Picks: Daily Card `/cheat-sheet`; Top Signals `/picks`; Graded History `/picks/history`. Results: Ledger `/results`; Bankroll `/analytics?tab=bankroll`; Calibration `/analytics?tab=calibration`; Books `/analytics?tab=books`; Health `/analytics?tab=health`; Models `/models`. Sections with 4 or fewer tabs render an even grid on phone with short labels; Results (six tabs) scrolls horizontally with a right-edge fade. The strip's `aria-label` is `${section.id} views`, which exposes internal ids ("scanner views") as the accessible name. `tabActive` needs special cases (`lib/ia.ts:69-76`) to handle the mixed href styles.

**BottomNav** (`components/layout/bottom-nav.tsx:9-15`): mobile only, fixed, 60px plus safe area. Home `/`; Odds `/ev`; Picks `/picks`; Results `/results`; Tools `/tools`. No Learn.

**Footer** (`components/layout/footer.tsx:17-71`): brand blurb "Model picks and a live +EV scanner, with every result public.", socials, install, pre-launch waitlist form. Columns: "Picks" (Odds Terminal, Projections, Prop Research, Top Signals, Graded History, Daily Card, Results, Analytics); "Sports" (MLB `/picks/mlb`; NFL `/sports/nfl`; NHL `/sports/nhl`; NBA `/sports/nba`, the last three being redirect routes); "Tools" (Odds & Vig Calculator, Kelly Calculator, Boost EV Calculator, Slate; condemned by PR #249); "Company" (Models, Results again, Pricing, Learn, Contact); "Legal" (Terms, Privacy, Responsible Gambling, Refunds, Support, X handle).

**PWA shortcuts** (`app/manifest.ts:29-52`): Odds Terminal ("Odds") `/ev`; Daily Card `/cheat-sheet`; "Prop Research Cockpit" (short "Cockpit") `/edge`; "Public Results Ledger" ("Results") `/results`. Sitemap (`lib/sitemap.ts:14-17`) lists both `/edge` and `/ev/projections`.

**In-page mode systems.** /ev MODES (`app/ev/odds-constants.ts:63-70`): +EV Scanner, Market Outliers, Arbitrage, Middles, Alt & Tail Ladders, SGP Proxies, rendered as a "Mode" pill group in the filter card (`app/ev/odds-filters.tsx`); mode lives in `?view=` via `use-odds-screen.ts` (switchMode uses `history.replaceState`), all other odds filters are local state. /ev/games has its own GamesNav (Board / All lines plus sport tabs: All sports, NBA, NHL, NCAAB, Soccer), URL-backed. /ev/projections has Player props / Game lines pills plus league pills. /edge has ResearchTabs, sport tabs, and for MLB a PROP COCKPIT / MODEL BOARD toggle; the NBA inspector adds Trends / Shots / Prices tabs (`app/edge/cockpit.tsx:375-448`).

### 5.2 Defects

- **NAV-1, the umbrella carries a sibling's name. DESIGN (ia.ts itself).** The top-level item highlighted on `/edge` is "Odds Terminal," because ia.ts's own NAV entry sets `label: 'Odds Terminal'` with prefixes `['/ev', '/edge']`. BottomNav's "Odds" does the same. Prop Research therefore lives under another page's name at the top level while the section strip insists the two are peers. The implementation is faithful to ia.ts here; the flaw is in the declared design. Relatedly, "Scanner," the IA's own umbrella word, appears nowhere user-facing except the aria-label "scanner views."
- **NAV-2, the effective nav is a three-row stack. DESIGN gap.** The desktop primary bar alone is one compact line, but the working navigation is product bar (about 48 to 56px) + LiveTicker row + SectionTabs row before content (a layout comment puts the pinned header at about 131px), and the Scanner pages then add their own pill rows: /edge stacks SectionTabs + ResearchTabs + sport tabs + (MLB) view toggle + filter rows; /ev/projections stacks SectionTabs + type pills + league pills + DayToggle + GamesStrip + FilterBar. ia.ts defines the data for the first two layers and says nothing about how much chrome a page may stack. This is the structural substance of "clunky," and it runs against the design skill on both counts: navigation should read as a single compact line, and dashboard formats should open directly into live content.
- **NAV-3, brand presence loses to the right cluster. DESIGN gap (ia.ts silent).** The wordmark is 18px, only modestly larger than the nav links, and it shares the line with a high-contrast green pricing CTA plus Install, Discord, X, and account controls. The design skill asks for the brand to be noticeably stronger than menu links. Nothing in ia.ts speaks to chrome composition, so the competition was never governed.
- **NAV-4, taxonomy drift across layers. DRIFT, with one ia.ts-internal inconsistency.** The same destinations carry different names per layer: Odds Terminal (top nav, section tab, /ev H1, footer); Projections (section tab) vs All projections (ResearchTabs) vs "in the Odds Terminal" (model detail link); Prop Research (section tab, H1, footer) vs Prop cockpit (ResearchTabs) vs Prop Research Cockpit / Cockpit (PWA shortcuts). ia.ts supplies canonical labels and the lower layers do not hold them. The one naming inconsistency inside ia.ts itself: the Results top item is "Results" while its first section tab is "Ledger" for the same destination.
- **NAV-5, grouping contradictions, in ia.ts and below it. MIXED.** ia.ts's header promises "Five questions, five section nav items, plus the guides," but NAV has six entries including Home, and SECTIONS defines only three multi-view sections; Tools and Learn pages are standalone routes, not "a tab inside one of them" as the header claims for everything else. Below ia.ts, the footer's "Picks" column mixes Scanner, Picks, and Results destinations, contradicting the grouping the footer supposedly mirrors. (Tools items are noted for inventory only; PR #249 removes them.)
- **NAV-6, mobile asymmetry. DESIGN gap.** Learn is unreachable from mobile chrome: absent from BottomNav, and the burger menu carries no section links at all. A mobile reader reaches Learn only through the footer or in-content links. ia.ts never specifies a mobile navigation set, so desktop and mobile destination sets differ without a stated reason. Note: when PR #249 merges, the Tools slot in BottomNav frees up, which makes parity cheap to restore.
- **NAV-7, footer order and href inconsistency. DRIFT.** The Picks section order is Daily Card, Top Signals, Graded History; the footer lists Top Signals and Graded History before Daily Card. The Sports column mixes a canonical href (`/picks/mlb`) with redirect hrefs (`/sports/nfl` and siblings) for the same kind of destination, and Results appears twice (Picks column and Company column).
- **NAV-8, mixed tab semantics at one level. DESIGN (ia.ts's own SECTIONS data), inventory only.** The Results strip mixes distinct routes (`/results`, `/models`) with four query-string states of one route (`/analytics?tab=...`), all presented as identical tabs; `tabActive` needs a special case to tell them apart. Recorded because it is part of the global structure; any change belongs to the picks/results side, and none is proposed here.

## 6. Synthesis: proposals, as amendments to ia.ts

Everything in this section is a PROPOSAL for Luc's call, to be read alongside the picks-side alignment pass's canonical product map. The form is deliberate: ia.ts stays the one place; these are edits to its header comment, its NAV and SECTIONS data, and new short rules appended to it, not a replacement document.

### 6.1 Proposed definitions (amend the Scanner gloss in the ia.ts header)

Give each Scanner view its own question, replacing the single shared question:

- `/ev` Odds Terminal: "What is every book charging for this prop right now?" A live price census.
- `/ev/projections` Projections: **"Read the model's number for the full slate: every player-prop projection for one league and one day, priced or not, in one table against the market."**
- `/ev/games` Game Lines: "What is every book charging for this game?" (unchanged in substance).
- `/edge` Prop Research: **"Research a shortlist of priced props across leagues: flagged outliers and the highest-ranked priced projections, opened one at a time with game logs, usage, and every book's price."**

Add one population sentence to the header: Projections is the census; Prop Research is a shortlist built from that census plus sweep flags, and every cockpit card labels its source (sweep flag or model board). Stated plainly: definitions alone do not erase the data overlap, because the cockpit is built from projection rows. The honest distinction is census vs shortlist/inspector. If Luc wants zero overlap, that is a separate build decision (stop backfilling the cockpit from the projection boards), and it should be recorded in ia.ts either way so the relationship is designed rather than discovered.

### 6.2 Proposed ia.ts structural amendments

1. **Name the top level after the section, or stop lending the name.** Either the NAV item for the Scanner section is labeled "Scanner" (the word ia.ts already uses internally) with Odds Terminal demoted to its tab, or `/edge` comes out of the Odds Terminal prefixes and Prop Research gets its own top-level presence. Proposal favors "Scanner": the section id and question already exist; only the label is missing.
2. **Delete ResearchTabs in code, and record the rule in ia.ts:** a page may not host a second taxonomy of its section's views. The section strip already names both surfaces; the MLB internal toggle should be renamed so "Prop Cockpit" appears exactly once as a concept (it is a view inside /edge, not a sibling of Projections).
3. **Append a filter vocabulary rule to ia.ts:** "market" means the stat being priced, everywhere; model/system selectors are labeled "System"; sort labels name the comparator; any default-on gate that changes the population (Qualified) counts as an active filter, appears in the active-filter count, and is reset by Clear; every surface declares one state model in ia.ts (URL-backed and shareable, as Projections, or explicitly session-only).
4. **Append a chrome rule to ia.ts (or a layout note it points to):** the primary nav reads as one compact line with the brand noticeably stronger than the links and a quiet right cluster; the LiveTicker leaves the sticky chrome or moves below the section tabs; section tabs belong to the page header rather than forming a third chrome row; in-page pill rows count against the same budget.
5. **Append a mobile parity rule:** BottomNav plus the burger menu together must reach every NAV destination. With PR #249 removing Tools, the freed BottomNav slot can carry Learn.
6. **Append a footer rule:** footer columns mirror SECTIONS and NAV exactly, canonical hrefs only, each destination once, order matching section tab order.

### 6.3 Filter fixes the defects imply (build brief input)

- One state model per surface, stated on the surface (proposal 3 above).
- Rename the MLB board's system chips from "market" vocabulary to Systems (F-M1); same rename in FilterBar (F-J2).
- Make Qualified part of the active-filter count; make Clear mean all non-default state, or rename Clear to name what it resets (F-M3, F-X3).
- Move Bankroll out of the filter row, or label it as stake sizing (F-M4).
- Rename the cockpit sort "BEST +EV" to what the comparator does ("Flagged, then +EV"), or change the comparator in the build (F-P1). Gate the L10 HIT% sort to rows that carry form, or label the fallback (F-P2). Add a source filter, or label source on every card per proposal 6.1 (F-P3).
- Make FilterBar's active count match `activeFilterCount` and always offer Clear when any URL filter, including game and tier, is active (F-J6). Either surface controls for `tier` and `result` on Projections or stop honoring them there (F-J5). Drop the phantom `sport` param from the props view's filter parsing, or make it do what it appears to do (F-J7).
- Rename Book to "Best price at" (F-J4); disambiguate "+EV only" as model-edge or price-EV (F-J3); remove or repair the dead "My books (none set)" state (F-J4).
- Make league and view switching on Projections preserve filters, or visibly announce the reset (F-J1).
- Copy the shot chart's pattern where counts matter: when filters are active, show "Filtered: X of Y" in numbers (section 4.4).

### 6.4 Overlap with the picks-side alignment pass

Noted, not proposed here: NAV-8 (mixed tab semantics in the Results strip) and the footer's Picks column ordering (NAV-7) touch surfaces the sibling pass owns; the definitions in 6.1 are written to slot into its canonical product map rather than compete with it. The Daily Card, Top Signals, Graded History, Results, and signal tiers themselves are out of scope for this audit.

## 7. Bottom line

Props and Projections are not two names for one page; they are a census and a shortlist built from the same rows, and the code knows the difference even though ia.ts never says it. The circularity is a missing paragraph in ia.ts, made visible by one rogue component (ResearchTabs) and a footer that ignores the IA. The muddy filters are an ungoverned layer: ia.ts stops at the page level, so vocabulary, state, and defaults were invented per surface, and three surfaces invented three meanings for "market." The clunky nav is a faithful implementation of an ia.ts that names a section after one of its tabs and says nothing about chrome, mobile, or footer. Amend ia.ts first (definitions, population rule, vocabulary rule, chrome rule), and the build pass has a standard to be checked against; skip that step and the same drift reassembles itself one component at a time.
