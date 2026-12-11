# Argon ruling: product structure / information architecture (verbatim)

Source: Gemini notebook "Beezy fyi", new chat "Beezy Product Structure and IA Ruling" — https://gemini.google.com/app/c601893e6606a11a
Run: Nov 13, 2026, 12:21–12:30 AM CST. Packet: ~/workspace/beezy/argon-packets/ia-structure-consult-2026-11-13.md (attached in full; SEND TEXT sent verbatim; all of Q1–Q7 including lettered sub-questions answered in one finished response).
Transcription note from the session: the full text was verified against the response exported to Google Docs (9 pages, read end to end), because the Gemini page view truncates long lines; citation chips shown in the Gemini UI are interface elements, not Argon's words, and are not reproduced.
Saved verbatim before any summary, per house rule.

---

## Q1. beezy-vip/lib/ia.ts — Disposition and Line-by-Line Amendments

### Q1(a) Disposition

**Adopt** beezy-vip/lib/ia.ts as the single canonical product map with targeted structural amendments — do not replace it from scratch. The five-destination skeleton (Home, Scanner, Picks, Results, Learn, with Tools struck per Settled Input #1) already anchors route matching and tests/ia.test.ts, and both audits confirm the live site largely obeys ia.ts where ia.ts actually specifies a rule. Luc's confusion comes from unstated population definitions, shared view questions, and missing sub-page rules, not from a broken skeleton. Fix the map; keep the map.

### Q1(b) Per-View Scanner Questions

Replace Scanner's single shared question with an overarching section question ("What is mispriced right now — across live sportsbook odds and unvalidated model projections?") plus four distinct view-level questions so every tab owns one non-overlapping job:

- **Odds Screen (/ev):** "What is every book charging for this prop right now, and where does a single price break from market consensus?"
- **Projections (/ev/projections):** "What is the model's expected stat line (lambda) and fair probability for every player prop and game line today?"
- **Game Lines (/ev/games):** "What are the full-game spreads, totals, and moneylines across books and game engines for today's slate?"
- **Prop Research (/edge):** "Which flagged or top-ranked candidate props merit a bet, and what do their L10 game logs, usage trends, and model inputs say?"

### Q1(c) The Population Sentence & Projection-Backfill Decision

Adopt the census-to-shortlist population sentence in ia.ts, and sanction the projection backfill in /edge as intentional design (do NOT switch to zero-overlap) — conditioned on mandatory source labeling and null form handling. Sweep flags alone can be sparse between line moves, so backfilling /edge with the top 200 priced projection rows per league keeps the research cockpit populated; the defect was hiding which engine emitted each row (F-P3) and sorting null L10 hit rates as -1 (F-P2).

### Q1(d) Filter-Vocabulary and State Rules

Adopt §3.5.4's rule set with two additions (Source vocabulary and named Preset chips from nav study T-5):

- **Vocabulary:** "Market" means the stat or bet type being priced (Rebounds, Receiving Yards, Spread), everywhere — never a model system or registry (F-X1). Model/algorithm selectors are labeled "System" (plural "Systems" on multi-select chips). Row origin is labeled "Source" (Market Sweep | Model Projection).
- **Population-Defining Defaults:** Any default-on gate that filters the underlying population (such as MLB Kelly Qualified filter) must render as an explicit named preset chip (Preset: Qualified Only), count toward the active-filter badge, and clear when Clear is clicked (F-X3).
- **Comparators & Counts:** Sort labels must name their exact comparator (Beezy Score, Net EV %, Model Edge %). Every filtered list renders "Showing X of Y" in tabular numbers, and header/FilterBar active counts read from the same state selector (F-J6).
- **State Model:** URL query parameters (searchParams) are the Scanner-wide standard so every filtered view is shareable and reload-safe (F-X2). Named exceptions kept in local component state: open modal/sheet state, hover state, and /edge's active inspector selection (optional ?prop= deep-link). Switching leagues on /ev/projections must preserve shared filter params (market, ev_only, book) rather than wiping them (F-J1).
- **Legacy tier / result URL Params (F-J5):** Stop honoring tier and result on all Scanner routes (/ev, /ev/projections, /edge) and strip them via redirect/sanitization. Those parameters belong to commitment/grading surfaces (Picks / Results), never unvalidated Scanner boards.

### Q1(e) Chrome Rules & Numeric Budget

Adopt §3.5.5 with a hard pinned-chrome ceiling of 2 rows / 96px maximum height above content on desktop (88px on mobile):

- **Row 1 — Primary Product Bar (52px):** Brand mark + beezy.fyi wordmark visually dominant (22px–24px bold geometric sans + #57F287 fin tile) over the 5 top-level NAV links (13px–14px), with a quiet right cluster (single Sign in / account pill; move Discord, X, and Install links out of the primary bar into the footer and mobile NAV-3).
- **Row 2 — Section View Tabs (40px):** Rendered inside the page header strip for multi-view sections (Scanner, Picks, Results), cutting pinned chrome from 131px across 3 rows (NAV-2) down to 92px across 2 rows.
- **LiveTicker Disposition:** Remove LiveTicker from the sticky header stack; render it as a non-sticky inline strip inside Home and Scanner body content.
- **In-Page Control Budget:** At most 2 inline control rows may precede the first data row on any Scanner page (Row A: Sport + Market/Mode selector; Row B: Search + Filter pills + "Showing X of Y").

### Q1(f) Mobile Parity Rule

Adopt as a binding ia.ts rule: BOTTOM_NAV (5 job slots) plus MobileMenu (burger drawer) together must reach 100% of top-level NAV destinations and every section's child views. Satisfied via Q4(b)'s slot assignment (Daily Card in BottomNav, Learn + full section trees in MobileMenu).

### Q1(g) Resolving ia.ts -Internal Inconsistencies (Section 1)

1. **"Five items plus guides" vs. six-entry NAV including Home:** Update the header comment to state five top-level NAV destinations (Home, Scanner, Picks, Results, Learn), three of which (Scanner, Picks, Results) are multi-view sections.
2. **"Results" vs. "Ledger" for the same destination:** Keep the top-level NAV item named Results and rename its first child tab (/results) from "Ledger" to Settled Bets so the parent section and child view no longer use conflicting synonyms (NAV-4).
3. **Results strip mixing routes with ?tab= states (NAV-8):** Allow a section tab strip to mix routes and ?tab= states ONLY when every tab renders a real <Link> with an explicit match rule (exact | prefix | param), AND collapse the four /analytics?tab= entries into a single Analytics (/analytics) section tab (with internal sub-tabs Bankroll | Calibration | Books | Health). Results then has 3 clean section tabs: Settled Bets (/results) · Analytics (/analytics) · Models (/models).

### Exact beezy-vip/lib/ia.ts Amendment Block

```TypeScript
/**
 * Information architecture: the ONE canonical contract governing top-level navigation,
 * section views, population boundaries, filter vocabulary, and chrome budgets.
 *
 * Product Loop (the Stranger Test):
 *   CANDIDATE (Scanner) -> COMMITMENT (Picks) -> RECORD (Results) [+ Learn guides + Home proof]
 *
 * Five top-level NAV items (Tools removed per PR #249):
 *   - Home (/): Live proof of the Candidate -> Commitment -> Record loop (headline settled ROI/CLV,
 *     today's Daily Card or Gate Receipt, and top live Scanner candidates).
 *   - Scanner (/ev, /ev/projections, /ev/games, /edge): What is mispriced right now?
 *     * Odds Screen (/ev): What is every book charging for this prop right now, and where does a price break from consensus?
 *     * Projections (/ev/projections): What is the model's expected stat line (lambda) for every prop and game line today?
 *     * Game Lines (/ev/games): What are the full-game spreads, totals, and moneylines across books and game engines?
 *     * Prop Research (/edge): Which flagged or top-ranked candidate props merit a bet, backed by L10 logs and usage?
 *   - Picks (/picks, /picks/history): What is the model officially committing to today?
 *     * Today's Card (/picks; /cheat-sheet aliases here): Official plays that cleared every validation & consensus gate.
 *     * Past Cards (/picks/history): Daily archive of past official Daily Cards (1u flat).
 *     * Rule: Unvalidated estimates and candidate boards NEVER live in Picks; they live in Scanner.
 *   - Results (/results, /analytics, /models): What happened, and is it real?
 *     * Settled Bets (/results): Canonical graded ledger (toggleable: Official Daily Card 1u | All Tracked Paper | +EV Alerts).
 *     * Analytics (/analytics): Bankroll, calibration, book performance, and system health sub-views.
 *     * Models (/models): Methodology, validation status, and live accuracy specs.
 *   - Learn (/learn): How do these markets, de-vigged consensus, and models work?
 *
 * Population & Backfill Rule:
 *   Projections (/ev/projections) is the exhaustive league-day census (up to 1,200 rows/league, priced or unpriced).
 *   Prop Research (/edge) is a cross-sport shortlist combining Market Sweep flags + top 200 priced projection rows/league
 *     (plus MLB's scored Model Board). Every row/card in /edge MUST badge its source ("MARKET SWEEP" vs "MODEL PROJECTION"), expose a Source filter, and display "L10: n/a" (never sorting null as -1) when box-score logs are absent.
 *
 * Taxonomy, Filter, State & Chrome Rules:
 *   1. No Second Taxonomies: No page may render a secondary tab strip re-grouping its parent SECTIONS views (ResearchTabs deleted).
 *   2. Filter Vocabulary: "Market" = the stat/bet type being priced everywhere; model selectors = System(s); row origin = "Source".
 *   backend commitment = "Pick Tier" (Official/Tracked); candidate filter = "Signal Type" (?type=); score grade = "Score Band" (?band=).
 *   3. Population Defaults: Any default-on gate (e.g., MLB Qualified Only) renders as a named Preset chip, counts in active filters,
 *     and resets on Clear. Filtered views display "Showing X of Y."
 *   4. State Policy: URL query params are the Scanner-wide standard (shareable, reload-safe). Legacy ?tier= and ?result= params
 *     are ignored/stripped on all Scanner routes.
 *   5. Chrome & Mobile Parity: Max 2 pinned rows (<= 96px desktop, <= 88px mobile) above content. LiveTicker is non-sticky;
 *     at most 2 in-page control rows precede data. BOTTOM_NAV (5 job slots) + MobileMenu must reach every NAV and SECTIONS route.
 */
```

## Q2. Props vs. Projections — Sibling Views with an In-Page Drill Path

**Ruling: Keep Projections (/ev/projections) and Prop Research (/edge) as sibling views inside Scanner — NOT nested nav levels — while connecting them via a one-click drill path and deleting ResearchTabs.**

- **Why siblings in SECTIONS.scanner:** Projections is a single-league-at-a-time census (?league=nba, up to 1,200 rows), whereas Prop Research (/edge) is a cross-sport morning shortlist (plus MLB's Model Board). Nesting /edge beneath /ev/projections would force users to pick one league before opening a cross-sport shortlist.
- **How the Census → Shortlist → Evidence drill path works:** Clicking any player row in Projections (/ev/projections) either opens an inline/sheet quick-inspector or deep-links directly to /edge?sport=<league>&prop=<id> with that prop loaded in the inspector.
- **Naming & Section Strip:** SECTIONS.scanner renders 4 tabs: Odds Screen (/ev) · Projections (/ev/projections) · Game Lines (/ev/games) · Prop Research (/edge).
- Ban "Prop cockpit", "Cockpit", and "All projections" from user-facing headers, nav items, and manifests (NAV-4).
- **Disposition of ResearchTabs:** Delete components/picks/research-tabs.tsx. Permanent redirects /edge/projections → /ev/projections and /picks/[sport]/projections → /ev/projections?league=[sport] remain intact.

## Q3. The Tier System — Stranger-Repeatable Definitions & Collision Fix

### Q3(a) Standardized Definitions (Stranger-Repeatable One-Sentence Glossary)

Adopt the Section 2.1 pipeline (Candidate → Confluence → Tracked → Official, with +EV Outlier as a market-only side signal and Beezy Score as a 0–100 rating), using these exact reader-facing definitions:

1. **Board Candidate (Candidate):** "Any prop or game line on today's slate where our model has calculated a fair projection and compared it against live sportsbook odds."
2. **Confluence Signal (Confluence):** "A candidate where both our projection model and the broader sportsbook market independently favor the same side of a bet."
3. **Tracked Paper Bet (Tracked):** "A confluence play logged automatically in our background paper ledger to test model calibration, with no official standing or public grading."
4. **Official Play (Official):** "A play that cleared every validation, multi-book consensus, and edge gate to earn a 1-unit spot on the Daily Card and permanent grading in Results."
5. **+EV Outlier (Market Outlier):** "A single sportsbook price that sits well above the de-vigged consensus of peer books, flagged purely by market comparison — not by model edge."
6. **Beezy Score (0–100 Rating):** "A 0–100 composite strength rating combining edge size, book consensus, and hit probability — a ranking signal, not a commitment status."

### Q3(b) Resolving the Three-Way "Tier" Collision

**Who keeps "Tier":** Only the backend commitment hierarchy (Official vs. Tracked) keeps the word "Tier" (Pick Tier).

Rename the other two across UI copy and URLs: Candidate population selector → Signal Type (URL parameter: ?type= with values all, official, confluence, outlier). Beezy Score band (STRONG ≥70, LEAN 45–69, WATCH <45) → Score Band (URL parameter: ?band= with values strong, lean, watch).

**URL Parameter Migration:** Split ?tier= immediately into ?type= and ?band=, while retaining a lightweight backward-compatible parser shim (?tier=strong|lean|watch maps to band; ?tier=official|outliers maps to type) so existing shared links never break.

### Q3(c) Beezy Score Bands on the Daily Card

**Ruling: Display the numeric Beezy Score (e.g., Score 74) on the Daily Card, but BAR the text band labels (STRONG, LEAN, WATCH) from the Daily Card.** Every row on the Daily Card has already cleared the official commitment gate; printing LEAN or WATCH on an OFFICIAL PLAY creates contradictory status labels. Keep STRONG / LEAN / WATCH score-band chips exclusively on Scanner candidate boards.

## Q4. The Nav Study's Four Open Choices

### Q4(a) Scanner Default Order & Cockpit Sort Ruling

- **Odds Screen (/ev):** Edge order (Net +EV % descending, default-filtered to actionable rows with ≥3 reference books and EV ≥ +2.5%).
- **Projections (/ev/projections):** Census order grouped by Game (chronological kickoff) → Standard Stat category (Points, Rebounds, Assists, Threes / Passing, Rushing, Receiving / Saves, SOG), with sortable Model Edge and Beezy Score columns.
- **Game Lines (/ev/games):** Chronological game slate order displaying the universal main-line trio (Spread | Total | Moneyline) per game.
- **Prop Research (/edge):** Pure Beezy Score descending (or Net Edge % descending).
- **Disposition of F-P1 (cockpit sort labeled "BEST +EV" sorting flagged-first then EV): Defect — fix it.** Sorting sweep-flagged rows above higher-EV model projections under the label "BEST +EV" misrepresents the comparator. Default /edge to Beezy Score (High → Low), offer Net EV % (High → Low) as a true numeric sort, and expose Source: All | Market Sweep | Model Projection as a visible filter chip.

### Q4(b) The Freed Mobile BottomNav Slot

**Ruling: Assign the freed 5th BottomNav slot to Daily Card (/picks, formerly /cheat-sheet), and place Learn (/learn) at the top of the mobile Menu drawer.**

5-slot Mobile BottomNav: Home (/) · Scanner (/ev) · Daily Card (/picks) · Results (/results) · Menu (drawer).

**Why:** Matches mobile betting/terminal norms (T-8: spend bottom-bar slots on daily high-frequency user jobs; house guides in the drawer) while keeping Learn and all section sub-views one tap away in MobileMenu (Q1f).

### Q4(c) A Prop's Canonical Home + Adoption & Sequencing of T-2 and T-4

**Canonical Home:** Market (League + Stat Category, e.g., NBA Rebounds, NFL Receiving Yards), with Game and Player as cross-cutting entry doors. Models, vig floors, and calibration weights operate by stat market.

**Adoption & Sequencing:** Adopt both T-4 and T-2, building T-4 first and T-2 second:

- **First — T-4 (Global Player Entity Search):** Searching a player name in the header/Scanner opens a unified entity drawer with that player's full stat history, all current lines across books, current model projections, and the optimal bet per market — one door to every entry (N-7).
- **Second — T-2 (League-Level Stat Category Pills on /ev/projections and /ev):** One-click stat pills per league (Points | Rebounds | Assists | Threes, etc.) so readers can inspect a cross-game stat census in one tap.

### Q4(d) General Principle for Scanner Modes & Audit of /ev Modes

**Principle:** A Scanner view or /ev mode must represent a distinct analytical question / edge mechanism (how a price is compared or exploited), never a line format or stat subtype. Line subtypes (alt rungs, periods/halves) belong in grouped expansions or filters.

**Audit of Existing /ev Modes:**

- **+EV Scanner / Market Outliers / Arbitrage / Middles: VALID** — each asks a distinct price-comparison or multi-book execution question.
- **SGP Proxies: VIOLATION — DELETE.** SGP is a parlay construction format (and unusable per Luc's Nov 12 review; N-1 places SGP builders on game cards, never standalone scanner tabs).
- **Alt & Tail Ladders:** Resolved via hybrid seam in Q7.

## Q5. The Picks Pass's Five Open Questions

### Q5(a) Top Signals' Own Graded Record (D1)

**Ruling: Do NOT create a graded record for Top Signals.** A dynamic, filter-dependent candidate ranking that updates every 15–30 minutes has no single canonical "as shown" snapshot, and a second track record recreates the exact multi-record confusion UAT flagged. Stamp candidate boards permanently: "Live candidate ranking — ungraded. Only plays promoted to Today's Card are graded in Results."

### Q5(b) Moving Top Signals Out of Picks into Scanner (D2)

**Ruling: Move the Top Signals candidate board out of Picks and into Scanner (as a named Scanner view /ev/candidates or unified into Prop Research /edge), and make Picks (/picks) land directly on Today's Card (absorbing /cheat-sheet via redirect/alias).**

Picks then has exactly two views — Today's Card (/picks) and Past Cards (/picks/history) — enforcing ia.ts's rule that zero unvalidated estimates live in Picks.

### Q5(c) Closing the Outlier-Gate Dispersion Gap (D6)

**Ruling: Add disp (cross-book probability dispersion) to the served row payload in the backend and enforce disp <= 0.06 on the frontend so site and backend +EV Outlier gates are identical.** Do not maintain a wider, uncorroborated client-side outlier definition — especially since our ladders ruling (Q7) treats disp <= 0.06 as a load-bearing safety gate.

### Q5(d) The 30-Minute Logging Floor (MIN_MINS_TO_START = 30)

**Ruling: Keep MIN_MINS_TO_START = 30 for both the background logging job AND Daily Card admission.** Do not lower the floor into the volatile T-30m pre-game scratch window, and do not admit a play to the Daily Card if it first crossed the threshold inside 30 minutes of start. Every play on Today's Card must have a 1-to-1 entry in the logged record (and remain visible on the card as STARTED · GRADED AT FINAL once games tip off, per PR #250).

### Q5(e) Thinness and the Honest Daily Card (§2.3)

**Ruling: Keep the research gate untouched, and render a two-zone honest Daily Card on thin (0–2 play) slates:**

1. **Zone 1 — Official Commitment + Gate Receipt (top):** Always display a numeric funnel receipt above the card (e.g., "Today's Gate Receipt: 1 Official Play passed all 7 validation & consensus gates out of 2,101 candidates scanned across NBA, NHL, and NFL" — or "0 Official Plays today — 0 of 2,101 candidates cleared our minimum edge and consensus gates" on a zero-play day).
2. **Zone 2 — Below a hard divider: Shadow Monitoring · Near-Miss Candidates (Not Official Plays):** Show up to 5 top Tracked / Confluence rows that cleared model confluence but missed the official allowlist/book floor, each badged with the exact reason it was held back (e.g., HOLD: NHL model in shadow calibration or HOLD: 3/4 reference books) and a link to Inspect all candidates in Scanner →.

## Q6. The Stranger Test as a Standing Gate

### Q6(a) One Sentence Per Section (Acceptance Test)

- **Home (/):** "Beezy scans every sportsbook and model projection to surface verified betting edges, commits to strict daily plays, and grades every single one in public."
- **Scanner (/ev, /ev/projections, /ev/games, /edge):** "Explore every live prop price, model projection, and market dislocation across books before deciding what merits a bet."
- **Picks (/picks, /picks/history):** "See today's official plays — the exact bets that cleared every model and consensus gate — and inspect past daily cards."
- **Results (/results, /analytics, /models):** "Verify the permanent, settled track record, bankroll performance, calibration, and model methodology behind every graded play."
- **Learn (/learn):** "Understand the math, market mechanics, and grading rules behind +EV betting, de-vigged consensus, and Beezy's models."

### Q6(b) What Cannot Survive the Stranger Test (and Disposition)

1. **Two unlinked records (Results vs. Graded History):** Merge into one canonical record at Results (/results) with a top-level population selector: Official Daily Card (1u Flat) (default) | All Tracked Paper Bets (Kelly) | +EV Market Alerts. Rename /picks/history to Past Cards inside Picks (a daily card archive linking to Results).
2. **"Top Signals" inside Picks:** Move to Scanner and rename Live Candidates (or merge as the default ranked feed of Prop Research /edge).
3. **"SGP Proxies" mode in /ev:** Delete from /ev modes.
4. **"Odds Terminal" as the parent name of Scanner:** Rename top-level NAV to Scanner and /ev tab to Odds Screen.
5. **"UNVALIDATED" / "PAPER MODE" warning badges on primary cards:** Replace with factual pipeline tags (CANDIDATE · MODEL ESTIMATE / CANDIDATE · MARKET SCAN), keeping hypothetical paper-ledger legal copy once in the footer and /results header.
6. **Home's vague "proof, nothing else":** Amend to specify live proof of the Candidate → Commitment → Record loop (headline settled ROI/CLV, today's Daily Card or Gate Receipt, and top live Scanner candidates).
7. **Cleaned /ev Mode Set (5 modes):** +EV Scanner · Market Outliers · Arbitrage · Middles · Alt Ladders.

### Q6(c) Standing Gate Enforcement in ia.ts

Write the Stranger Test into ia.ts and enforce it via two gates:

1. **Automated CI Gate (tests/ia.test.ts):** Every route, tab, and /ev mode in ia.ts must declare pipelineStage (candidate | commitment | record | guide | proof) and strangerQuestion; Jest fails if any app/ route is unregistered, if Picks registers any candidate view, or if duplicate labels exist across sections.
2. **PR Review Gate (administered by Argon before merge):** Any PR touching routes, tabs, modes, badges, or filter presets must include in the PR summary which pipeline stage (Candidate / Commitment / Record) it modifies and how a first-time reader distinguishes it from neighboring surfaces.

## Q7. Resolving the T-9 Tension — Hybrid Seam Ruling

**Ruling: (iii) Hybrid with the seam named** — reconciling Pinnacle/book inline expansions (T-9), Luc's binding /ev submenu direction, and Q4(d)'s analytical-question rule.

- **Seam Side A — Inline Market Expansion (inside Odds Screen /ev and Prop Research /edge):** When a reader inspects any player prop on Odds Screen or Prop Research, clicking that prop expands his grouped (game, player, stat) ladder drawer/card in place (showing the survival curve or discrete step strip + all rungs + peer book bars). In this context, the ladder is an expansion of the parent market (T-9), requiring zero navigation away from the player's main prop.
- **Seam Side B — Cross-Slate Dislocation Mode (Alt Ladders on /ev, ?view=longshots):** Keep Alt Ladders as a mode pill on /ev per Luc's binding direction, defined in ia.ts by a strict analytical question under Q4(d): "Where across the entire slate do alternate or tail rungs break from a ≥4-book two-sided consensus (VERIFIED DISLOCATION) or offer a ≥+8% one-sided payout premium?"
- **Anti-Circularity Guard in ia.ts:**
  1. Both surfaces render the exact same LadderCard component and backend payload (never a second card design or competing taxonomy).
  2. In Alt Ladders mode (?view=longshots), the default feed filters strictly to VERIFIED DISLOCATION ladders (≥4 two-sided reference books, disp <= 0.06) (with All Ladders (Research) as an explicit toggle), whereas the inline expansion in Odds Screen / Prop Research opens that specific player's full ladder regardless of dislocation status.
  3. Their jobs never overlap: inline expansion = inspect this player's distribution; /ev Alt Ladders mode = scan the whole slate for verified tail dislocations.

(Note on packet evidence: exact mobile viewport height of the dismissible InstallAppButton banner and live query-param traffic counts for ?tier= are not in the packet; the backward-compatible ?tier= shim in Q3b and 88px mobile sticky cap in Q1e handle both safely without blocking implementation.)
