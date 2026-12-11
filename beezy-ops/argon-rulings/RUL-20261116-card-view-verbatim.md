Argon Design Confirmation: NBA Prop Card View (/ev/projections)

Context & Fences: RUL-20261116 mission-refined (Job 2: Luc's execution front end; Job 3: subscriber research) [cite: 98]; 30% site effort ceiling [cite: 98]; zero net-new routes [cite: 98]; zero unbanked fields [cite: 98]; zero trend/streak/hit-rate copy [cite: 98].

Part 1: Rulings on the 6 Design Questions

1. Placement: Main View vs. Toggle
Ruling: CHANGE (Viewport-Responsive Default with URL State)
The Ruling: Do not make cards the unconditional default across all devices. Make the default viewport-aware:
Mobile (<= 768px): Default to Cards view [cite: 52, 53]. Dense 14-column tables on a phone require 2D scrolling that breaks Luc's rapid scan-and-tap Gambly workflow [cite: 52, 53, 98].
Desktop (>= 769px): Default to Table view [cite: 38]. A league census carries up to 1,200 rows [cite: 15]; defaulting to cards on desktop turns /ev/projections into an un-scannable 60-screen wall of tiles, violating ia.ts Q1(b) ("Census order") [cite: 13, 15, 17].
State Management: Bind the view to a standard URL query param (?view=cards or ?view=table) [cite: 13, 15], persisted in local component state if omitted so manual toggling via the Row B segmented chip ([ Cards | Table ]) is sticky across reloads [cite: 13, 15].

2. Fields: EV %, Points Edge, and Price Dominance
Ruling: CHANGE (Strict Price-Pop Hierarchy; Suppress Raw "Points Edge")
Price Dominance: The Best Live Price (+108 Novig) must be the visually dominant hero element (large bold monospace font, e.g., 18px–20px #f3f4f6 with emerald #57F287 book chip) [cite: 21, 23, 52]. The Blended Fair Price (-110) sits immediately adjacent in muted fog (13px #9ca3af) [cite: 21, 52]. A bet is a price check against a fair hurdle; the hero number is the price you take [cite: 13, 52].
EV % vs. Points Edge:
Show: Net EV % (+4.8% EV) in a high-contrast badge [cite: 21, 52].
Suppress: Do NOT display "Edge in Points" (e.g., "+1.02 pts") as a badge or hero metric.
Why: In discrete and skewed count distributions (NegBin for rebounds/threes, skewed marginal for points) [cite: 60, 74, 75], a 1.0-point raw gap on a 3.5 line represents a completely different probability mass than on a 24.5 line. Furthermore, raw model-vs-market projection gaps are systematically contaminated by winner's curse and model overconfidence (documented in calibration audits across 362k props) [cite: 29, 60, 83]. The executable edge is strictly probability price-to-fair, not stat-point separation [cite: 13, 29, 60]. Place projected Mean: 4.52 in the secondary footer metadata, but do not frame a raw point differential as the betting rationale [cite: 29, 60].
Banned Copy: Zero "L10 hit rate", "hit in 8 of last 10", or "streak" proof numbers on the card face [cite: 38].

3. Distribution Strip: P10 / Mean / P90 Honest Labeling
Ruling: CONFIRM WITH MANDATORY LABELS
The Construction: A 1D horizontal density track spanning [P10, P90] with the projected Mean and the sportsbook Line tick is mathematically sound and directly utilizes fields already computed in daily_projections.py::proj_range [cite: 74, 75].
Mandatory Labeling:
The bar represents the model's 80% Range (P10–P90), never labeled a "confidence interval", "expected floor", or "guarantee" [cite: 78].
The betting line tick must be explicitly labeled Line: 3.5 (tinted gold/amber #f59e0b or cyan #38bdf8 to visually decouple it from the model distribution).
The center indicator is labeled Proj: 4.52.

4. Scope & Card Admission Gate
Ruling: CONFIRM NBA ONLY; CHANGE GATING FLOOR
Sport Scope: Strictly NBA player props for v1 [cite: 13, 17]. NFL and NHL keep the table view until their hierarchical and trained distribution percentiles are formally aligned in proj_range [cite: 1, 56, 59].
Card Population Gating: Do not render all 1,200 census rows as cards. An actionable card view must filter out noise:
Must be priced: Unpriced census rows (books: []) render only in the Table view [cite: 15].
Book Breadth: Must satisfy n_books >= 3 [cite: 17, 90]. Single-book and 2-book rows stay in the table to prevent uncorroborated stale quotes from masquerading as cards [cite: 17, 90].
Signal Floor: For default card presentation, enforce market_ev > 0.0% OR beezy_score >= 35 [cite: 81, 84]. Low-score, negative-EV rows remain discoverable via search or toggling to the table [cite: 17, 81].

5. Interactions: Sort, Filters, and Expansion
Ruling: CONFIRM SORT & FILTERS; REJECT EXPANDED CARD ACCORDION IN V1
Default Sort: Net EV % descending [cite: 4, 5, 17]. Secondary sort: Beezy Score descending [cite: 5, 17]. Include a 3-way sort selector: [ Net EV % ▾ | Beezy Score | Tip Time ] [cite: 5, 17].
Filters: Use the ratified T-2 Stat Category Pills (ALL | PTS | REB | AST | 3PT | PRA) directly beneath the league bar, showing active census counts [cite: 6, 17].
Expanded State: WAIT (Explicitly Do NOT Build an Accordion).
Why: Building nested accordions inside cards creates massive DOM weight, scroll jank on phones, and violates the 30% site work cap [cite: 38, 98].
Action: Tapping the card should either (a) trigger the existing <MobileBottomSheet> multi-book comparison modal [cite: 53, 95], or (b) deep-link directly to the cockpit inspector at /edge?sport=nba&prop=<row_id> [cite: 6, 16], honoring the established Census → Shortlist → Evidence architecture (ia.ts Q2) [cite: 16].

6. Priority Check Under Mission & 30% Effort Cap
Ruling: CONFIRM AS NEXT FRONT-END BUILD
Justification: AUT-01 Phase 0 is in its quiet 14-day live shadow window (closing Nov 30, scored Dec 1) [cite: 45, 46], and NOV-03 maker study is in its fixed capture window through Nov 28 [cite: 1, 84]. No core engine architecture requires heavy feature code today.
Building this view directly unblocks Job 2 (Luc's daily execution) by giving him an instant mobile-scannable card surface to fire recreational picks into Gambly slips [cite: 97, 98], while simultaneously upgrading Job 1 (waitlist/demo screenshots for X) [cite: 55, 98].
Time Box: Budget exactly 2 developer days (max 16 engineering hours). If it requires more, scope is leaking.

Part 2: Minimal v1 Build Specification

1. File Structure
beezy-vip/components/ev/projections-cards.tsx (Card list wrapper)
beezy-vip/components/ev/prop-card.tsx (Atomic card component)
beezy-vip/components/ev/distribution-strip.tsx (Lightweight SVG/HTML bar)
Integrated into beezy-vip/app/ev/projections/projections-client.tsx

2. Layout & Styling Tokens (Strict no-slop-ui Compliance)
Card Frame: Single solid surface background: #11131a, border: 1px solid #1e2230, borderRadius: 10px, padding 14px 16px [cite: 21, 23, 38]. No neon glows, no gradient backgrounds [cite: 38].
Typography: font-family: var(--font-inter) for text; var(--font-mono) with tabular-nums for all prices, lines, and probabilities [cite: 21, 23, 38].
Grid: Single-column stacked on mobile (width: 100%); 2-column grid (grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)), gap: 12px) on desktop viewports if the user explicitly toggles to cards [cite: 21, 52].

3. Component Architecture & Fields
+-----------------------------------------------------------------------+
| 7:30 PM CT · BKN @ NYK                                Score 62 [Pill] |  <- Header
|                                                                       |
| [40px Headshot]  Noah Clowney                  [ +108 NOVIG ] (Hero)  |  <- Player & Hero Price
| [14px Logo]      BKN · PF                      Fair -110 · 7 Books    |
|                                                                       |
| REBOUNDS OVER 3.5                              +4.8% Net EV [Emerald] |  <- Market & Value Band
| Blended Prob: 52.3% (Model 54.1%)                                     |
|                                                                       |
| [=====|=======================O================|==============]       |  <- Distribution Strip
|      P10: 1                Line: 3.5          P90: 8                  |
|                                                                       |
| Proj: 4.52 · 21.0 Projected Mins                [ Compare 7 Books ↗ ] |  <- Footer & Action
+-----------------------------------------------------------------------+

Field Mapping & Hierarchy
Header Row (height: 20px):
Left: Game time & matchup (7:30 PM CT · BKN @ NYK, 11px #9ca3af).
Right: Beezy Score pill (Score 62, 11px mono, tinted per Score Band) [cite: 4, 21].
Player & Best Price Row (margin: 8px 0):
Left: Player Headshot (40x40px, rounded-full, border: 1px solid #2e3446) + Team Logo (16x16px) [cite: 21, 33]; Player Name (15px bold #f3f4f6); Team & Position (12px #9ca3af) [cite: 21].
Right: Best Price Chip (Hero display: 18px bold mono #f3f4f6 inside a #171a24 container with book logo and ${bookColor}55 border) [cite: 21]; underneath: Fair -110 · 7 Books (11px mono #9ca3af) [cite: 21, 52].
Market & Dislocation Band:
Left: Proposition (REBOUNDS OVER 3.5, 14px 700 tracking-wide #57F287 or #f3f4f6); secondary: Blended Prob 52.3% (11px mono #9ca3af).
Right: +4.8% EV badge (solid emerald wash rgba(87, 242, 135, 0.15), text #57F287, border: 1px solid rgba(87, 242, 135, 0.4)) [cite: 21, 23].
Distribution Strip (<DistributionStrip />):
Height: 28px container.
Visual: Hairline track (background: #1e2230, height: 4px, borderRadius: 2px).
P10–P90 Range: Highlighted segment (background: #2e384d, height: 4px).
Mean Dot: White circle (width: 8px, height: 8px, borderRadius: 4px, background: #f3f4f6).
Line Tick: Distinct amber/gold vertical pin (width: 3px, height: 12px, borderRadius: 1px, background: #f59e0b).
Labels below track: P10: {proj_p10} (left), Line: {line} (aligned under tick), P90: {proj_p90} (right) (10px mono #7d8596).
Footer Row:
Left: Proj: {proj_mu} · {proj_mins} Mins (11px mono #9ca3af).
Right: Tap trigger button [ Compare {n_books} Books ↗ ] (11px ghost button, #9ca3af text, border: 1px solid #2e3446).

4. Image Fallbacks
Headshots: Read from local /headshots/{slug}.png [cite: 33]. Fallback: render a crisp SVG avatar tile with player initials (12px bold mono #9ca3af on #171a24 background) [cite: 21, 33]. Never render broken image icons.
Team Logos: Read from local /logos/{team_abbr}.svg [cite: 21, 33]. Fallback: display uppercase 3-letter abbreviation text pill (BKN, NYK) [cite: 21, 33].

5. Empty & Loading States
Zero Qualifying Cards: When filters or threshold return 0 cards:
Render an honest empty container (border: 1px dashed #1e2230, borderRadius: 8px, padding 32px, text-center) [cite: 38].
Copy: "0 NBA prop cards meet active filters (min 3 books, positive EV). [Switch to Table View] to inspect the full 1,200-row census."
Loading Skeleton: 4 placeholder card frames with pulsing #171a24 boxes (aria-busy="true").

Part 3: Explicit "DO NOT BUILD" Fences (P0 Enforcement)
DO NOT build hit-rate strips or game-log streaks: Zero "Hit 7 of L10", "80% in last 5", or green/red W/L dot arrays [cite: 38]. They violate core doctrine and mislead bettors on mean-reverting props [cite: 38].
DO NOT build an expandable inline card accordion: Do not render collapsible book tables inside the card list [cite: 38]. Tap-to-inspect must reuse <MobileBottomSheet> or route to /edge?prop=<id> [cite: 6, 16, 53].
DO NOT import heavy charting libraries: Zero recharts, chart.js, or canvas engines for the distribution strip [cite: 32, 53]. Construct the P10/Line/Mean/P90 track purely with native CSS flex/absolute divs or a 10-line inline <svg> [cite: 53].
DO NOT add net-new routes or API endpoints: Feed this view 100% from the existing data payload returned by loadSportBoard('nba', ..., view='projections') [cite: 72, 98].
DO NOT invent an "Edge in Points" hero badge: Keep edge strictly denominated in probability-derived Net EV % [cite: 4, 5, 29].
