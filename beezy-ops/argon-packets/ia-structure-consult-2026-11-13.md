# Argon consult packet: beezy's product structure / information architecture (2026-11-13)

## SEND TEXT

Question for the notebook: what should beezy's product structure be — the map a first-time reader can actually hold — and which amendments to the map we already have will make the site stop drifting away from it?

Why now, in Luc's words (Nov 12–13, 2026): he spent an evening clicking his own site like a stranger and reported, in order: the SGP proxies "are unusable"; the Tools tab is "unusable and not a feature" (deleted that night); "the daily card and top signals page is muddy as to what's what — and then graded history of what?"; "tiers of signals are murky"; "I don't know how to get my arms around all this"; the Props tab's "filters are muddy and it is circular back to the projections tab"; "the nav is clunky"; and finally: "It's like a UAT test but 'does the product make sense' is a tough question to answer."

His framing of the test, which this consult must answer to: **a stranger must be able to explain the product back from the surfaces alone — candidate, commitment, record — without the owner standing behind them explaining.** (Signals are candidates; the Daily Card is the commitment; Results is the record.)

You have ruled on beezy's models, data, execution, the minutes program, Novig market making, and — earlier tonight — the ladders tab. You have never ruled on the structure itself. Two facts frame why. First, a map already exists: `beezy-vip/lib/ia.ts` declares itself "the ONE place that says which pages exist," organized as five questions and five sections (Section 1 embeds it in full). Luc misremembered it as one of your designs; the record shows it is build-side work that evolved through ordinary PRs, and your only contact with it was reviewing one diff (the Learn addition, Nov 6 batch). Second, two audits run tonight measured the live site against that map: the implementation mostly obeys it, and Luc's confusion is largely **drift plus gaps in the map itself** — the map names pages but never the things on them (the signal tiers are defined nowhere in it), gives all four Scanner views one shared question, and governs nothing below the page level (filters, chrome, mobile). This packet is the evidence: the map as written, the picks-side drift and tier system as the code actually runs it, the boards-side circularity and filter findings, and an external study of how top sportsbooks and sharp terminals structure navigation. Rule on the structure; Luc ratifies.

## SETTLED INPUTS — do not relitigate

1. **The Tools tab is deleted.** Luc's call Nov 12 ("unusable and not a feature"); PR #249 removed all seven /tools routes, their nav/footer/sitemap entries, and the calculator copy; merged under his Nov 13 authorization ("Merge it all"). Where ia.ts still lists Tools as a section, that is a stale line to strike, not a question. (One parked post-launch idea, not part of this consult: a bet tracker that grades the user's own bets against closing lines.)
2. **The ladders ruling you issued tonight stands as the starting point** (verbatim record: `argon-ladders-tab-VERBATIM-2026-11-13.md`). Its load-bearing structure answers: the Alt & Tail Ladders mode **stays a mode inside /ev** (`?view=longshots`), per Luc's binding direction that the submenu format stays and the cards become dynamic by category; Q1 split the tab's job (research/price-comparison by default, gated VERIFIED DISLOCATION action badges only at ≥4 fresh two-sided reference books, net of rung vig, above market-family noise floors); Q5 kept two-sided ladders and one-sided milestones in that same mode behind a segmented control (Two-Sided Curves default | One-Sided Milestones | All); Q6 set NFL-only v1 scope and a nine-item never-do list. One question in this packet (Q7) puts a direct tension against that ruling; everything else in it is settled.

---

## 1. THE MAP AS WRITTEN — `beezy-vip/lib/ia.ts` (full substantive content)

The file's header comment, verbatim:

> Information architecture: the ONE place that says which pages exist in the top nav and which pages are views of the same section. Five questions, five section nav items, plus the guides; everything else is a tab inside one of them.
>
> - **Scanner** — what is mispriced right now? — /ev (Odds Terminal: every book's player-prop price) + /ev/projections (the model's lambda for every player prop and NBA / NHL game line, UNVALIDATED) + /ev/games (every game's lines and prices: board + card, UNVALIDATED) + /edge (prop research view)
> - **Picks** — what does the model say today? — /cheat-sheet (the Daily Card: every official play) + /picks (top signals, all sports) + /picks/history (those plays, graded). Picks is the tracked, graded record; unvalidated estimates live in the Scanner. /picks/games (game picks) still resolves but is HIDDEN: no tab, no link, no sitemap entry, noindex.
> - **Results** — what happened, and is it real? — /results (ledger) + /analytics tabs + /models (methodology)
> - **Tools** — calculators and dashboards — /tools/*  *(deleted Nov 13; see Settled Inputs)*
> - **Learn** — how does this market work? — /learn (the guides: one per market and concept; the system, model and tool pages link back to them)
> - **Home** — proof, nothing else
>
> There is no global sport ribbon: it linked away from the page it sat on. A page that needs a sport filter has its own pills, built from the sports that actually have games. Every sport still lives at /picks/[sport] (picks board); projections are NOT part of it: /picks/[sport]/projections redirects to /ev/projections. /sports/[sport] redirects there.

The coded structure (SECTIONS and NAV, exactly as implemented):

- **SECTIONS** (only three multi-view sections are coded): `scanner` (prefixes /ev, /edge) with tabs Odds Terminal /ev · Projections /ev/projections · Game Lines /ev/games · Prop Research /edge; `picks` (prefixes /picks/history, /cheat-sheet; exact /picks) with tabs Daily Card /cheat-sheet · Top Signals /picks · Graded History /picks/history; `results` (prefixes /results, /analytics, /models) with tabs Ledger /results · Bankroll /analytics?tab=bankroll · Calibration ?tab=calibration · Books ?tab=books · Health ?tab=health · Models /models.
- **NAV** (top level, six items): Home / · Odds Terminal /ev (prefixes /ev, /edge; flagged live) · Picks /picks (prefixes /picks, /cheat-sheet, /sports) · Results /results (prefixes /results, /analytics, /models) · Tools /tools *(deleted)* · Learn /learn.
- Helpers encode the special cases the structure needs: tab-active matching handles the /analytics `?tab=` states and the /ev vs /ev/games distinction; the sport ribbon exists only inside the Picks family (`sportHref`: all-sports → /picks, a sport → /picks/[sport]).

Known internal inconsistencies in ia.ts itself (from the boards audit): the header promises "five section nav items, plus the guides" but NAV has six entries including Home; SECTIONS codes only three sections, and Tools/Learn were standalone routes, not "a tab inside one of them" as the header claims for everything else; the top-level Scanner item is labeled with one of its tabs' names ("Odds Terminal") while the section's own word, Scanner, appears nowhere user-facing except an aria-label ("scanner views"); the Results top item is "Results" while its first tab for the same destination is "Ledger."

---

## 2. PICKS SIDE — drift, the tier system as the code runs it, measured thinness

Source: picks-surfaces alignment pass, Nov 12–13 (audit + build; its build shipped as PR #250 with the Daily Card visibility fix, honest per-tier labels, and a Results "Daily Picks" population filter — those fixes are in the record; the structural questions below are what it deliberately did NOT decide).

### 2.1 The populations (tiers) — defined nowhere in ia.ts; here as the engines actually emit them, in pipeline order

| Population | Definition | Gate as the code runs it | Surfaces | Graded? |
|---|---|---|---|---|
| Board row / candidate | Any player prop scored today with a real line and a US-book price | Projection row with line, side, score > 0, non-offshore book | Sport boards, Top Signals pool | No |
| Confluence row | Model and market independently like the same side | `confluence` true, not edge-capped | Boards, Top Signals | Only via tiers below |
| Tracked pick (winter) | A confluence pick logged on paper and settled, which did not clear the official gate | Backend `qualifies` → tier `tracked`: real line/price, ≥30 min to start; logged as a PROPS ledger bet, quarter-Kelly on blended probability (zero-edge blend sizes to 0, stays a monitoring row) | Mostly invisible before the pass | Yes — settled in the ledger; publicly visible only when stake > 0 |
| Official play | The commitment: cleared the full official gate | Winter: confluence + ≥4 books + market EV 3–10% + model edge ≥1.5% + Beezy Score ≥40 + stat on the measured-signal allowlist (NBA threes/rebounds, NHL saves; NFL none since Nov 10) + no sharp book against + blended EV ≥2.5%. MLB: validated-system bet at 3–10% edge, score ≥68 | Daily Card, Top Signals (Official tier), Discord | Yes — flat 1 unit, Graded History + Results |
| +EV outlier | One book's price out of line with the pack; no model agreement required | Backend: ≥3 books, cross-book dispersion ≤0.06, market EV 2.5–15%, not an official play. The site's copy of this gate omits the dispersion check (served payload carries no dispersion field — drift D6) | Top Signals (Outliers tier), /ev Outliers mode, Results as EV-system alerts | Scanner alerts are paper-tracked in Results; board rows shown on Top Signals are not graded as shown |
| Beezy Score tiers | A strength grade for one flagged price, not a population: STRONG ≥70, LEAN 45–69, WATCH <45. Not a win probability | `lib/beezy-score.ts` (edge ≤60 pts, consensus ≤20, hit probability ≤20) | Score chips/filters on boards, Top Signals, Daily Card | n/a |

**The naming collision:** "tier" names three different things — the backend pick tier (official / tracked), the Top Signals population selector (All actionable / Official / Outliers), and the Beezy Score tier (STRONG / LEAN / WATCH) — and on /picks the last two share the same `?tier=` URL parameter.

**Two records, not one:** Results (`/results`) is the staked paper ledger (every settled paper bet, P&L in dollars at real paper stakes); Graded History (`/picks/history`) is exactly the Daily Card population rebuilt per day at flat 1 unit. They are different surfaces answering different questions, and readers conflate them.

**How it connects:** board rows → (confluence) → tracked picks logged on paper → (official gate) → official plays → Daily Card (today) → Graded History (past days) and Results → Daily Picks (same plays inside the staked ledger). Top Signals hangs off step one: it ranks candidates; it is not a commitment and has no record of its own. Home shows the last six settled plays beside the Command Center's "Today's top plays" — Luc likes that page's arrangement; it is a preserved constraint.

### 2.2 Drift items D1–D8 (implementation vs ia.ts)

- **D1 — Top Signals has no record, and ia.ts's wording blurs whose record Graded History is.** ia.ts lists history as "(those plays, graded)" inside a section whose plays include Top Signals; in code, Graded History grades only the Daily Card's officials. Top Signals' ranked lists are never snapshotted or graded as shown.
- **D2 — Picks carries unvalidated estimates, against ia.ts's stated rule.** "Unvalidated estimates live in the Scanner," but /picks (a Picks tab) is built mostly of unvalidated projection rows, compensated with SHADOW / UNVALIDATED chips.
- **D3 — the commitment evaporated at game start** (fixed in PR #250 for display: started officials now stay on the Daily Card marked STARTED · GRADED AT FINAL; Top Signals deliberately still drops started rows, as a live shopping board, and now says so).
- **D4 — the same row wore two contradictory labels** (an official play chip beside "SHADOW · CALIBRATING — not tracked"; fixed in PR #250 with truthful per-row stamps).
- **D5 — the /picks footnote was wrong** (claimed winter rows untracked since before Nov 2, 2026; fixed in PR #250).
- **D6 — the site's outlier gate is weaker than the backend's** (dispersion ceiling missing client-side; needs a `disp` field in the served row — NOT fixed; see Q5c).
- **D7 — a stale gate in the site's own documentation** (winter score cut documented as 68; backend calibrated it to 40 on 2026-11-09; comment fixed).
- **D8 — Results could not answer the Daily Card question** (winter half of the card never reached /results; no population filter existed; fixed in PR #250 with the Daily Picks filter computed by the same function Graded History uses).

### 2.3 Measured thinness (Nov 12, 2026, full three-sport day, banked board archives replayed through the real gate)

Board rows: NFL 79 (one game), NHL 1,447, NBA 575. Official plays on substance (full gate, only the two clock filters removed): **1 all day** (Jaden McDaniels rebounds Under 5.5, in a game already started at measure time). The logging job's heartbeat that evening: 35 tracked picks selected, **0 official**. Read from the audit: the card is thin mainly because the gate is tight — a research parameter, not loosened — but the structure gives that thinness nowhere honest to live: a reader cannot tell a tight gate from a broken page.

### 2.4 The picks pass's five open questions (they become Q5a–Q5e in this packet)

Q1 there: should Top Signals get its own graded record? Q2: does the Top Signals board belong in Picks at all, given ia.ts's Scanner rule? Q3: close the outlier-gate gap by adding `disp` to the served row? Q4: a play that first qualifies inside the last 30 minutes can never be logged (backend `MIN_MINS_TO_START = 30`) and so can leave no graded record — lower the floor? Q5: the three-way "tier" collision and the shared `?tier=` parameter (labels were disambiguated in copy; the URL parameter was left, to avoid breaking links).

---

## 3. BOARDS SIDE — census vs shortlist, circularity, filters, nav

Source: props/projections/nav audit, Nov 13 (audit only, baseline main after PR #246; PR #249's Tools removal noted as approved-but-not-in-baseline there, since merged). Its verdict, which the picks evidence corroborates: **the implementation mostly does what ia.ts says; Luc's three complaints are substantially designed in or left unspecified at the ia.ts level.** The synthesis in that audit is therefore written as amendments to ia.ts, not a replacement map (Section 3.5).

### 3.1 Definitions as found

- **Projections (`/ev/projections`) is a census:** for one league and one day, the model's expected value (lambda) for every player prop the site prices — priced or not — up to 1,200 rows, in one table against the market, plus a game-lines view for the NBA/NHL game engines. Filters run through the shared picks filter system, URL-backed and shareable.
- **Prop Research / Props (`/edge`) is a shortlist inspector, and two products under one H1:** a cross-sport cockpit built from sweep-flagged rows (default limit 60; the sweep emits a row only when a book hangs a price well off market) **merged with the top 200 priced projection rows per league** for NBA/NHL/NFL (sorted by Beezy Score, then absolute model edge), opened one at a time against L10 game logs, usage trends, and every book's price — plus, for MLB only, a separate Model Board of today's scored predictions, default-filtered to Kelly-qualified rows. MLB projection rows never enter the cockpit.
- **The genuine difference the code draws but ia.ts never states:** census vs shortlist, and reading mode (scan-and-compare table vs pick-one-and-investigate). **What is not different:** the underlying rows — the cockpit literally re-skins projection rows as cards — and the declared question, which ia.ts gives both surfaces identically.

### 3.2 Circularity evidence (condensed; DRIFT = contradicts ia.ts, DESIGN = ia.ts produces/permits it, DECLARED = ia.ts states it)

- **C-1 (DRIFT):** `components/picks/research-tabs.tsx` calls Projections and /edge "the two halves of Prop Research" — a second taxonomy, not in ia.ts, making Projections simultaneously a sibling of Prop Research and a half of it.
- **C-2 (DRIFT):** ResearchTabs renders only on /edge, with `active="cockpit"` hardcoded (claims cockpit active even when the MLB Model Board is showing). /ev/projections does not render it; the only way back is the global section strip.
- **C-3 (DECLARED):** `/edge/projections` permanent-redirects to `/ev/projections`, preserving query params.
- **C-4 (DECLARED):** `/picks/[sport]/projections` permanent-redirects to `/ev/projections?league=<sport>`. ia.ts states this design directly. The redirects work as designed; they make the circle a literal route, and C-1's taxonomy contradicts them.
- **C-5 (DESIGN):** both surfaces consume the same projections feed; the shared filter system drives Projections while the cockpit keeps private local state; the shared board component's own header calls it "the one table every sport's picks, projections and system pages render." ia.ts addresses none of the sharing.
- **C-6 (DRIFT):** the footer groups /ev, /ev/projections, /edge under a column titled "Picks" (a grouping ia.ts does not have); the model detail page links to /ev/projections as being "in the Odds Terminal" — a third umbrella name for the same destination.
- **C-7 (DESIGN, the root):** Scanner's single question covers all four views and /edge's gloss is "(prop research view)." No distinct definitions exist to be circular against.

### 3.3 Filter defects — the structural ones (the audit's full list runs to ~20 named defects; these are the ones with structural causes)

- **F-X1 (the vocabulary failure):** "market" means three things — the stat being priced (cockpit), a model system (the MLB board's chips, which filter `p.system`), and a registry system (the shared FilterBar). Two of the three live on the same page.
- **F-X2 (no state policy):** Projections is URL-backed and shareable; Props is local component state, lost on navigation; the odds screen keeps its mode in the URL and everything else local. ia.ts is silent on state, so each surface chose independently.
- **F-X3 (population gates dressed as display controls):** defaults that redefine the population — the MLB board's Qualified toggle (default ON; the board's defining gate explained only in a hover title, excluded from the active-filter count, and silently re-applied by Clear) and the cockpit's flag-first "BEST +EV" sort — are presented as minor toggles.
- Named instances Argon should know exist: the cockpit sort labeled "BEST +EV" sorts flagged-first, then EV (F-P1); "L10 HIT%" is hollow for projection-derived rows, whose form is null and sorts as −1 (F-P2); there is no filter by source (sweep vs model) even though the inspector's own copy draws that distinction (F-P3); Projections' league pills silently discard all filter state while its DayToggle/GamesStrip preserve it (F-J1); "+EV only" collapses the model-edge vs price-EV distinction the table itself keeps (F-J3); "Book" filters on the single best-price book, and "My books (none set)" is a dead control (F-J4); hidden legacy `tier`/`result` URL params can empty the Projections board with no visible control or Clear path (F-J5); the header's and FilterBar's active-filter counts disagree (F-J6). Positive counterexample inside the same product: the shot-chart panel reports "Filtered: X of Y games" in numbers — the pattern the audit recommends copying.

### 3.4 Navigation defects (condensed)

- **NAV-1 (DESIGN, ia.ts's own choice):** the top-level item for the Scanner section is labeled "Odds Terminal" with /edge in its prefixes, so Prop Research lives under a sibling's name; BottomNav's "Odds" does the same. (See Section 1.)
- **NAV-2 (DESIGN gap):** the working navigation is a three-row stack — product bar (~48–56px) + sticky LiveTicker row + SectionTabs row, ≈131px pinned before content — and Scanner pages then add their own pill rows (/edge stacks section tabs + ResearchTabs + sport tabs + view toggle + filter rows). ia.ts governs the data for the first layers and says nothing about how much chrome a page may stack.
- **NAV-3 (DESIGN gap):** brand presence loses to the right cluster — an 18px wordmark shares the line with Install, Discord, X, account controls, and a bright pricing CTA. (The frontend-design standard in use asks for the brand noticeably stronger than menu links and a quiet right cluster.)
- **NAV-4 (DRIFT + one ia.ts-internal inconsistency):** the same destinations carry different names per layer (Odds Terminal / Projections vs "All projections" / Prop Research vs "Prop cockpit" vs PWA "Cockpit"); inside ia.ts itself, "Results" (top item) vs "Ledger" (its first tab, same destination).
- **NAV-5 (MIXED):** ia.ts's header promise vs its NAV/SECTIONS reality (Section 1); below it, the footer's "Picks" column mixes Scanner, Picks, and Results destinations.
- **NAV-6 (DESIGN gap):** mobile asymmetry — Learn is unreachable from mobile chrome (absent from BottomNav; the burger menu carries no section links). PR #249 frees the BottomNav Tools slot, which makes this cheap to fix — how to spend that slot is contested between the audit and the nav study (Q4b).
- **NAV-7 (DRIFT):** footer ordering contradicts section tab order; its Sports column mixes a canonical href with redirect hrefs; Results appears twice.
- **NAV-8 (DESIGN, ia.ts's own SECTIONS data; inventory only here, ruled on in Q1/Q6):** the Results strip mixes distinct routes (/results, /models) with four query-string states of one route (/analytics?tab=...), presented as identical tabs.

### 3.5 The boards audit's §6 amendment proposals (the starting text for Q1)

1. Give each Scanner view its own question in the ia.ts header (proposed one-sentence definitions for Props and Projections included there: census vs shortlist/inspector, verbatim in §3.1's distinction), and add one **population sentence**: Projections is the census; Prop Research is a shortlist built from that census plus sweep flags, and every cockpit card labels its source — with the zero-overlap alternative (stop backfilling the cockpit from projection boards) stated as a separate build decision to be recorded in ia.ts either way.
2. Name the top level after the section ("Scanner"), demoting Odds Terminal to its tab; or take /edge out of the Odds Terminal prefixes.
3. Delete ResearchTabs in code, and record in ia.ts a rule against second taxonomies: a page may not host a second taxonomy of its section's views.
4. Append a **filter-vocabulary rule**: "market" means the stat being priced, everywhere; model/system selectors are labeled "System"; sort labels name the comparator; any default-on population gate counts as an active filter, appears in the active-filter count, and is reset by Clear; every surface declares one state model in ia.ts.
5. Append a **chrome rule**: the primary nav reads as one compact line, brand noticeably stronger than links, quiet right cluster; the LiveTicker leaves the sticky chrome or moves below the section tabs; section tabs belong to the page header rather than forming a third chrome row; in-page pill rows count against the same budget.
6. Append a **mobile parity rule**: BottomNav plus the burger menu together must reach every NAV destination; the freed Tools slot can carry Learn.
7. Append a **footer rule**: footer columns mirror SECTIONS and NAV exactly, canonical hrefs only, each destination once, order matching section tab order.
Plus a filter fix list (rename system chips to Systems; make Clear mean all non-default state; move Bankroll out of the filter row; rename or fix the cockpit sorts; make the two active-filter counts agree; surface or stop honoring the hidden `tier`/`result` params; rename Book to "Best price at"; preserve-or-announce filter resets on league switches; show "Filtered: X of Y" counts where filters bite).

---

## 4. EXTERNAL EVIDENCE — how top books and sharp terminals sort sports and markets

Source: sportsbook navigation study, Nov 13 (public sources only — operators' help/feature pages, app-store listings, documented walkthroughs, reputable reviews; logged-in chrome was mostly geo/login-walled, and the study flags every unobservable claim rather than filling it in). Subjects: DraftKings, FanDuel, BetMGM, Caesars, Fanatics, ESPN BET (pre-closure record), Pinnacle, and the two terminal comparators OddsJam and Unabated. Beezy is an analysis terminal, not a book: no betslip, no hold, no casino.

### 4.1 Convergent patterns (learned reader expectations)

1. Desktop splits chrome by job: the top bar switches products; the left rail holds the catalog (sport → league inventory). Nobody sorts dozens of sports from the top bar alone.
2. The rail is two-tier: curated on top (Popular / Top Sports), exhaustive alphabetical index underneath (A–Z). Scaling is never a longer curated list.
3. The main-line trio (Spread / Moneyline / Total) is the universal default unit in every list view, with an expansion affordance per game.
4. Inside a game, markets are a named tab row; taxonomy is by subject, then by stat. BetMGM and Caesars independently ship the identical five tabs: Game Lines, Player Props, Team Props, Game Props, Same Game Parlay. Inside Player Props, grouping is by stat category, and **alternate lines live inside the stat as threshold ladders, not as a separate destination**.
5. Category tabs apply at league level too: DraftKings' NFL page "halves" tab shows that market across every game. A market category is a cross-game view in its own right.
6. Props are found three ways — browse (game > Player Props > stat), universal entity search, and curation rails — and entity search is the frontier: Fanatics returns "immediate access to all of his player props" from a name; FanDuel's search, which "will only take you to the game in which the team or player is featured, and not directly to the prop," is documented as the gap.
7. Mobile bottom nav is 4–5 slots spent on jobs: Home first, a full-catalog door, Live, the transaction (My Bets / Betslip), Account or Promos last. Prop drill-down is uniformly four levels (sport > league > game > tab > stat); only search and personalization shorten it.
8. The sticky element is always the transaction or the current context: the bet slip, the bottom nav, at most one bar plus the slip. **Nobody pins three rows of navigation chrome.**
9. The terminals invert the entry point: screen first, sport as a filter (OddsJam: +EV / Arbitrage / Middles / Odds Screen; Unabated: Game / Prop / Futures screens). Props get their own screen or market-type filter, not a home inside game pages.
10. On terminal screens, detail expands in place (inline card expansion, sheets, a player expanded to all his alt markets on the same screen); on book screens, detail is a destination.
11. A fair/reference price is a first-class, always-visible column on terminals (OddsJam users pin Pinnacle and the algo odds as front reference columns; Unabated builds Best Line, Synthetic Hold, and its vig-free line into the screen) and absent at books, where the price is the product.

### 4.2 Transfer analysis for beezy (T-1 – T-9)

- **T-1. Adopt the books' market taxonomy verbatim; it is the vocabulary fix for "market."** Subject buckets Game Lines / Player Props / Team Props / Game Props, stat as the category inside Player Props. If "market" means in beezy exactly what it means at BetMGM/Caesars, the three colliding referents (F-X1) get renamed against an external standard instead of a house invention.
- **T-2. Give market categories a league-level life, DraftKings-style.** A category view at league level — Projections filtered by one stat-market across the day's games, in census form — is the missing middle level between the 1,200-row all-stats census and the cockpit shortlist.
- **T-3. Present Props and Projections as levels of one path, not siblings** — the books' rail > league > game shape. The census and the deep dive are levels in a drill path, never sibling tabs with competing names. The audit's census/shortlist semantics (§3.1) supply the meaning; the books supply the form: navigation expressing Scanner > league census > researched shortlist > one prop's evidence makes the population relationship — the thing ia.ts never states — visible in the structure itself. One taxonomy, expressed once, at one level (the general rule of which deleting ResearchTabs is the local instance).
- **T-4. Entity search for players is the single highest-leverage addition.** Beezy's unit of work is one player's one stat, yet its only player search sits inside the cockpit. A terminal-grade player search (name → every prop for that player today, each row carrying its source and best price) collapses the four-level drill into one step. FanDuel's search-to-the-game is the specification of what to avoid.
- **T-5. From the terminals: one filter bar, one stated state model, saved defaults.** OddsJam runs a single filter bar whose applied state is summarized on screen, plus user-saved quick links and filter sets, and a "Recommended Filters" preset — the honest form of a population-defining default (F-X3): a named, visible preset, not a silent toggle. Terminal-grade means URL-backed and shareable (the audit's direction), because a terminal's readers share links.
- **T-6. From the terminals: expand in place, and pin the fair price as a column.** Extend beezy's inspector pattern (expand-in-place at the evidence level, already its best-labeled surface) upward to the list level; and make the model's lambda and the no-vig consensus permanent, labeled reference columns in Scanner tables — not explanations hidden in hover titles (the F-M2 failure).
- **T-7. Separate the curated default from the exhaustive index — beezy's axis is market depth, not sport count.** Four sports in season; the long tail is markets and players within one league-day. A curated, honest default (today's priced slate, in-season sports) with the complete index (full census, unpriced rows included) one explicit, labeled step away. Several muddy-filter symptoms come from surfaces trying to be both at once.
- **T-8. Spend mobile chrome the way both families do: one bar, job slots, no stacked rows.** Ratifies the audit's chrome rule with external precedent. For the freed BottomNav slot, the study **diverges from the audit's mobile-parity proposal**: books spend bottom-nav slots on jobs and house guides in a panel/menu, never in the bottom bar — the slot arguably belongs to a job surface (the Daily Card is beezy's "act/review" surface and is currently absent from BottomNav), while parity argues for Learn. Open choice, Q4b.
- **T-9. Pinnacle's ladder organization for Alt & Tail Ladders.** Pinnacle handles depth as grouped derivative lines under a parent market (periods, halves, alt handicaps in quarter steps), never as a peer destination; US books do the same (FanDuel's "Alt." labels inside the stat category, dropdown reveals the ladder). The external record agrees: **a ladder is an expansion of a market, not a place.** This is the named tension — see Section 5 and Q7.

### 4.3 Do-not-copy list (patterns that serve a book's commercial job)

- **N-1. SGP-first defaults and parlay chrome** (FanDuel opens every game on the SGP builder; DraftKings' Quick SGP and parlay hubs). Hold/conversion strategy, not IA. (Note: at the books, SGP is a builder attached to a game, never a standalone scanner destination — beezy's /ev has an "SGP Proxies" mode.)
- **N-2. Promotions as permanent chrome.** Acquisition surface; beezy's analogue (the bright waitlist/upgrade CTA competing with the wordmark, NAV-3) should shrink toward the terminal norm, not grow.
- **N-3. Casino cross-sell slots.** Roughly a fifth of book chrome serves a different product; no equivalent tenant should be invented for beezy's slots.
- **N-4. The personalized lobby as default** (Fanatics Discover, ESPN BET FanCenter). A pre-launch terminal whose models are explicitly UNVALIDATED should not rank a reader's home by inferred preference; the transferable personalization is user-authored (saved filters, declared defaults). ia.ts's "Home: proof, nothing else" is the right terminal answer; the study found nothing to contradict it.
- **N-5. The betslip as sticky element.** Beezy has no transaction; its sticky budget belongs to context (current sport/market, applied-filter summary).
- **N-6. Accordion depth.** ESPN BET's per-market dropdowns are the one pattern reviewers across sources call a navigation failure ("too much to click through"). Applies directly to any design that nests alt ladders or long prop lists inside per-item accordions.
- **N-7. Search that resolves to the container, not the thing** (see T-4).

### 4.4 The study's four open choices (they become Q4a–Q4d)

1. **Scanner default order:** census order (books' main-lines-first), popularity order (FanDuel's Popular tab), or edge order (OddsJam's tools)? All three are deliberate elsewhere; ia.ts currently does not choose.
2. **The freed BottomNav slot:** parity (Learn, per the audit) vs job-slot (Daily Card, per the books' pattern). See T-8.
3. **A prop's canonical home:** game (FanDuel), market (DraftKings), or player (Fanatics) — the other two as doors, if T-2 and T-4 are adopted. The audit's census/shortlist definitions imply "market"; the study makes the choice explicit rather than settling it.
4. **Alt ladders:** grouped expansion under the parent market (T-9) vs the existing standalone scanner mode on /ev. See Section 5.

Divergences worth choosing between, from the study, for the record: default in-game view (main lines vs Popular vs SGP builder — N-1 disposes of the third for beezy); tabs vs one long page (Fanatics, praised) vs accordions (N-6); search position and resolution depth (T-4); sport switching on terminals — dropdowns/per-sport boards (Unabated) vs a filter bar plus customizable quick-links (OddsJam) (T-5); depth strategy — prop breadth (US retail) vs alt-line depth (Pinnacle), where navigation follows strategy (T-9).

---

## 5. THE NAMED TENSION — T-9 vs tonight's ladders ruling (resolve in Q7)

State it plainly:

- **The external consensus (nav study T-9, convergent pattern 4):** at Pinnacle and at the US books, alternate ladders are an **expansion grouped under the parent market** — inside the stat category, revealed in place — and never a standalone destination. "A ladder is an expansion of a market, not a place."
- **Luc's direction + your ruling tonight:** Luc directed, as a binding owner input, that the ladders tab **stays a mode (submenu) of the /ev odds screen** with cards dynamic by category, naming the Market Outliers mode's cards as his liked pattern. Your Q1/Q5/Q6 answers designed exactly that: the Alt & Tail Ladders mode persists as its own /ev mode, with grouped (game, player, stat) cards, a Two-Sided | One-Sided segmented control, and gated action badges.

These are in genuine tension only at one joint: whether "Alt & Tail Ladders" remains a **peer mode a reader navigates to**, or becomes an **expansion a reader opens inside a market**. Note what is NOT in tension: your ruling already groups rungs under their parent (player, stat) instead of flattening them into a scanner, and the study's objection is to destination-hood, not to grouping or to the card design. Q7 asks you to resolve the joint directly.

---

## QUESTIONS — rule on each; Luc ratifies

Answer format: a ruling per question (and per lettered sub-question), stated as decisions a build can execute. Where you amend ia.ts, give the amendment as an edit (what the header/section/rule should now say), not a description of one. Where the evidence in this packet is insufficient for a ruling, say what is missing rather than guessing.

### Q1. ia.ts — adopt with amendments, or replace; and the amendments one by one

(a) **The disposition:** adopt ia.ts as canonical with amendments, or replace it with a new map? If replace, supply the replacement's section structure and questions in full. If adopt, confirm the five-questions frame survives (Scanner / Picks / Results / Learn / Home, with Tools struck per Settled Inputs).
(b) **Per-view Scanner questions:** the boards audit (§3.5.1) proposes replacing Scanner's single shared question with one question per view. Rule on each proposed definition — Odds Terminal ("What is every book charging for this prop right now?"), Projections (the census sentence), Game Lines (unchanged in substance), Prop Research (the shortlist sentence) — adopt, amend, or rewrite, and give the final four sentences.
(c) **The population sentence:** does ia.ts gain the census→shortlist population sentence (§3.5.1: Projections is the census; Prop Research is a shortlist built from that census plus sweep flags; every cockpit card labels its source)? And the recorded either-way decision: is the cockpit's backfill from projection boards sanctioned design, or is zero overlap the rule (a build decision to stop backfilling)? Rule, and give the sentence(s) as they should appear in ia.ts.
(d) **Filter-vocabulary and state rules:** rule on appending §3.5.4's rule set (market = the stat; system selectors labeled "System"; sort labels name the comparator; default-on population gates count as active filters and are reset by Clear; one declared state model per surface) — adopt whole, adopt with edits, or reject with the alternative. In the same ruling, dispose of the two state models: is URL-backed-and-shareable the Scanner-wide standard (with named exceptions, if any), and what happens to the hidden legacy `tier`/`result` parameters (F-J5) — surfaced as controls, or stopped?
(e) **Chrome rules:** rule on §3.5.5 (one compact primary line; brand noticeably stronger than links; quiet right cluster; LiveTicker out of the sticky chrome; section tabs in the page header, not a third chrome row; in-page pill rows count against the same budget). Add a number if you can defend one: how much pinned chrome, in rows or pixels, may precede content on a Scanner page?
(f) **Mobile parity:** rule on §3.5.6 (BottomNav + burger together must reach every NAV destination) as a stated ia.ts rule — subject to your Q4b ruling on the freed slot, which may satisfy parity through the burger rather than the bar.
(g) **The ia.ts-internal inconsistencies** (Section 1): rule on each — header's "five items plus guides" vs the six-entry NAV including Home; "Results" vs "Ledger" for the same destination; the Results strip mixing routes with `?tab=` states of one route (NAV-8) — is a tab strip allowed to mix both kinds, and if so under what labeling?

### Q2. Props vs Projections — one drill path, or sibling tabs

Rule: are Projections and Prop Research **levels of one drill path** (nav study T-3: Scanner → league census → researched shortlist → one prop's evidence), expressed in the navigation itself — or **sibling tabs** under amended definitions (§3.5.1)? The evidence for levels: every book treats census and deep dive as levels, never peers; the population relationship (shortlist built from census) is a path by construction. The evidence for siblings: they have different reading modes, different state models today, and different sports coverage (the cockpit is cross-sport; the census is one league at a time). Whichever you rule, state the naming that follows: what the two surfaces are called, what the section strip shows, and the disposition of ResearchTabs (the audit proposes deletion under a no-second-taxonomies rule — confirm or amend). If levels: say what the path's levels are named at each step and what happens to /edge as a URL.

### Q3. The tier system — adopt the code-derived definitions, and kill the collision

(a) **Adopt or amend:** are the Section 2.1 definitions (candidate → confluence → tracked → official, with +EV outlier as a side population and Beezy Score as a strength axis, not a population) the reader-facing standard? Amend any definition that cannot survive the stranger test (Q6), and give the final one-sentence definition of each tier **as a reader should be able to repeat it**.
(b) **The three-way "tier" collision:** backend pick tier (official/tracked), the Top Signals population selector, and the Beezy Score tier (STRONG/LEAN/WATCH) currently share one word and, on /picks, one URL parameter (`?tier=`). Rule the naming: which of the three keeps the word "tier" (if any), what the other two are called in UI copy, and what happens to the shared `?tier=` parameter — split it (with the link-breakage cost accepted), keep it (with the labels carrying the disambiguation, the picks pass's interim state), or another resolution.
(c) **The Beezy Score axis:** STRONG/LEAN/WATCH are strength grades for a flagged price, explicitly not win probabilities, yet they sit on the Daily Card and boards beside actual plays. Rule whether score tiers may appear on the Daily Card (the commitment surface) at all, and if so under what labeling that prevents a reader from reading a score tier as a pick tier.

### Q4. The nav study's four open choices — one ruling each

(a) **Scanner default order:** census order (main lines first, the books' grammar), popularity order (FanDuel's Popular), or edge order (OddsJam's tools)? Rule per Scanner surface if the answer differs by surface (Odds Terminal, Projections census, the cockpit shortlist), and say what "default" means where a surface's population is already a gate (e.g., the cockpit's flag-first sort, F-P1 — is that an edge order, a popularity order, or a defect under your ruling?).
(b) **The freed BottomNav slot** (Tools removed): Learn (the audit's parity proposal, §3.5.6) or the Daily Card (the study's job-slot pattern, T-8 — bottom-nav slots are spent on jobs; guides live in a menu)? Rule, and state where the loser lives on mobile so no destination is orphaned.
(c) **A prop's canonical home:** game (FanDuel), market (DraftKings), or player (Fanatics) — with the other two as doors, assuming T-2 (league-level market categories) and T-4 (player entity search) are on the table. Rule the canonical home, and rule separately whether T-2 and T-4 are adopted, adopted in sequence (which first), or rejected.
(d) **Alt-ladders placement:** reserved — this is the T-9 tension; rule it in Q7, and in this question rule only the general principle it instantiates: may a Scanner mode ever be a *kind of line* (a ladder, an alt, a derivative) rather than a *kind of question* (a census, a shortlist, a comparison)? If never, name the existing /ev modes that violate it.

### Q5. The picks pass's five open questions — rule on each

(a) **Top Signals' own graded record** (picks Q1 / drift D1): today nothing snapshots the daily top-ten lists, so their quality is unanswerable, and Graded History grades only the Daily Card. Rule: does Top Signals get a graded record of its own (a daily snapshot + settler path), or does it stay an ungraded candidate board whose pages say so permanently? If it gets a record, say what exactly is snapshotted (the list as shown, with which filters' state) — a ranking that depends on filter state may not have a well-defined "as shown."
(b) **The board's section** (picks Q2 / drift D2): ia.ts's rule puts unvalidated estimates in the Scanner, but /picks — a Picks tab — is built mostly of them. Rule: move the Top Signals board into the Scanner, split it (tracked rows stay in Picks; board rows move), or amend ia.ts's rule to bless the current placement (and if amended, give the rule's new wording and what then distinguishes a Picks surface from a Scanner surface).
(c) **The outlier-gate gap** (picks Q3 / drift D6): the site's +EV Outlier set is a superset of the backend's because the served row carries no dispersion field. Rule: add `disp` to the served row and align the gates (a backend change + a one-line site fix), or accept the divergence and label the site's outliers as a different, wider population (and if labeled, name it)? Note the interaction with your ladders ruling, where disp ≤ 0.06 is a load-bearing gate for VERIFIED DISLOCATION.
(d) **The 30-minute logging floor** (picks Q4): a play that first qualifies inside the last 30 minutes before start can never be logged (`MIN_MINS_TO_START = 30`), so after PR #250 it can appear on the Daily Card during its game yet leave no graded record — a hole in the record's completeness claim. Rule: lower the floor (to what, and what breaks), keep it (and change what the record claims), or log-but-flag late qualifiers as a distinct, disclosed class in the record?
(e) **Thinness and the honest card** (§2.3): on a full three-sport day the official gate produced one play. No question of loosening the gate — that is a research parameter. The structural question: what does the Daily Card surface owe a reader on a one-play or zero-play day so that a tight gate does not read as a broken page — a stated "the gate passed N of M candidates today" line, the tracked tier shown beneath the card as a clearly-labeled non-commitment, or nothing (an empty card is the honest answer)? Rule, keeping the candidate/commitment line bright.

### Q6. The stranger test as a standing gate

Luc's test: a first-time reader, from the surfaces alone, must be able to explain back what the product is — candidate, commitment, record — with no owner explaining. Two asks:

(a) **One sentence per section:** state the single sentence a stranger should walk away with for each of Scanner, Picks, Results, Learn, and Home — the sentence the surface itself must teach. (These are the acceptance test for every definition you rule on above; if a definition in Q1–Q5 cannot be compressed into the section's sentence, the definition fails.)
(b) **What cannot survive:** name anything in the current map — a section, tab, label, population, or rule from Sections 1–3 — that cannot survive this test no matter how it is labeled, and say what happens to it (renamed, merged, demoted from the nav, or cut). Include in your sweep: the two-records problem (Results vs Graded History — can a stranger hold both, and under what names?), "Top Signals" as a name, the /ev mode names as a set (+EV Scanner, Market Outliers, Arbitrage, Middles, Alt & Tail Ladders, SGP Proxies), and Home's "proof, nothing else" (proof of what, stated how?).
(c) **The gate itself:** should the stranger test be written into ia.ts as a standing rule (every new surface/tab/label must pass it before it ships), and if so, in what operational form — who or what administers it, against what artifact?

### Q7. The T-9 tension — does the external pattern change tonight's ladders ruling?

Directly: the external consensus (Section 4, T-9 and pattern 4) treats alt ladders as an **expansion grouped under the parent market**, never a standalone destination; you ruled tonight, under Luc's binding direction, that Alt & Tail Ladders **stands as its own /ev mode** with grouped cards. Rule one of:

(i) **The ruling stands as a deliberate divergence.** Then state what makes beezy's case different from Pinnacle's and FanDuel's (a terminal's mode is a filter state on one screen, not a book's destination page? the mode's job is cross-game comparison, which an in-market expansion cannot do?) — and, critically, **what keeps the ladders mode from becoming the next circular surface**: the specific structural guard (its relationship to the Odds Terminal mode and the market view stated in ia.ts how?) that prevents a repeat of Props/Projections.
(ii) **The external pattern wins.** Then say what replaces the mode: where the grouped ladder cards live inside the market/stat view, what happens to the cross-game dislocation comparison your Q1 job-split assigned to the mode, and how the transition reads to a reader who learned the mode.
(iii) **A hybrid with the seam named.** Then draw the seam exactly: what part is expansion (inside the market), what part remains a mode (and why that remainder is a kind of question under your Q4d principle, not a kind of line).

Whichever you rule, reconcile it with Q4d's general principle and with the Settled Inputs: Luc's direction fixed the submenu format and the per-category OutlierCard-style cards; it did not fix destination-hood — that joint is yours to rule.
