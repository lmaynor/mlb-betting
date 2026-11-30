# IA-03: Per-page design pass

Date: 2026-11-13 · Repo: lmaynor/mlb-betting · Base: main `98bf64f4` · Branch: `feat/ia-03-design-pass`
PR: [#283 "[IA-03] Per-page design pass"](https://github.com/lmaynor/mlb-betting/pull/283) — open, **not merged**, 30 files, head `6917f9fd` (read back from GitHub; remote blob SHAs verified identical to the local worktree HEAD).

Scope held: visual and interaction polish only. IA-01 structure is untouched: `lib/ia.ts` unmodified, no route, page-name, navigation, mode, or gate-semantics changes, no new dependencies. Commits are grouped per page, locally and on the remote branch.

How this run went, for the record: the worktree arrived with a first pass over Scanner, Picks, and /edge already in progress; it was committed mid-run (`70bda33`) and an earlier draft of this report covered only that pass. The pass was then completed (Results, Alt Ladders depth, touch targets, the remaining casing and dash defects) in five further commits. Two "deliberately left" calls from the first pass were reversed in the completion and are flagged where they occur: the Daily Card result stamps and the Inspector stat tiles were sentence-cased after all, for consistency with the sentence-case badges sitting in the same components.

The recurring finding across surfaces: each page was internally inconsistent in small ways a stranger reads as carelessness — adjacent controls disagreeing on casing, copy naming controls that no longer exist, one page overriding the site font, one page stacking three column widths.

## Per-page change list (one-line rationale each)

### Scanner — /ev (Odds Screen)
- Desktop filter bar's second row no longer renders in Alt Ladders mode: it painted an empty hairline band, and Ladders carries its own segment controls in the view itself.
- Filter pills sentence-cased (Both / Over / Under, Live arbs, Near arbs, Include Kalshi / Novig (fee-adjusted), +EV only): the bar's own field labels were already sentence case.
- BookPicker labels sentence-cased (Books (n), Reference books (all)): the mobile sheet already calls the same controls "Sportsbooks" and "Reference books".
- Middles window option "ANY" became "Any": same casing fix in the shared constants.
- Table headers sentence-cased (Prop, Legs, Stake split): "PROP" sat beside sentence-case "Game" and "Fair odds"; "LEGS" disagreed with arb's "Hedge legs" in the same row.
- Ledger strip labels sentence-cased (+EV record (MLB), 1/4 Kelly): they sat in caps beside sentence-case "Flat stakes" in the same strip.
- Row and card micro-labels sentence-cased (Arb / Hold suffix, Over/Under implied / true, Alt / Main line tag, book-picker "Only" buttons): one convention across the surfaces the filter bar controls.
- Mobile filter sheet renamed "Terminal Filters" to "Filters", with section labels and pills matching the desktop bar word for word (View, Show, Outlay ($), Live arbs, Near arbs, +EV only, "Show n results"): one filter vocabulary across breakpoints, per the IA rule.
- Per-mode empty states rewritten to name the controls as labeled on screen (Min gap, Min EV, Reference books, Near arbs, the ladder segment control): the old text pointed at "MIN GAP", "devig books", and a pre-LAD-02 longshots strategy/odds-range/curve text for controls that no longer exist.
- "No prop prices posted" gained a body line (lines post once books open the day's board; the screen refreshes on its own): a blank board previously gave a first-time reader no next step.
- Loading skeleton aligned to the real page frame (1680px, 20px/24px padding from 1600px/16px): the skeleton no longer reflows when content lands.
- Page metadata now says "alt ladders" instead of "alt-line longshots": the mode's IA-01 name.

### Live Candidates — /ev/candidates
- No changes: header hierarchy, the Signal Type switch at 44px touch height, both empty states, and the tracking footnote already meet the pass criteria, and its strings carry no banned terms.
- Left on purpose (from the first pass, still agreed): the shared FilterBar sits above the H1, the same picks-shell pattern as /ev/projections, so moving it here alone would create the inconsistency it claimed to fix; the meta line's trailing "· free" is a deliberate access signal, not filler.

### Alt Ladders mode (inside /ev)
- Rung pills given a 32px touch floor: they are the card's primary control and were ~24px tall, the smallest targets in the Scanner.
- Segment tabs (Two-Sided Curves / One-Sided Milestones / All) and the mobile Cards / Spreadsheet switch given the same 32px floor: same control pattern, same treatment.
- "Full ladder" heading sentence-cased in the row expansion and the mobile compare sheet: matches the heading convention used everywhere else in the pass.
- Card footer labels fixed: "Rung vig" (was "Rung Vig:"), "+x% vs market" (was "vs Mkt", the card's only abbreviation), "One-sided · overround unremovable" (was "1-Sided · Overround Unremovable", internally inconsistent casing).

### Daily Card / Picks — /picks
- Gate Receipt and Near-Miss wrappers narrowed from the 1200px shell column to the card layout's 900px column: receipt, card, and near-miss zone now read as one column system.
- Gate Receipt's duplicated officials span cut ("N Official Plays today" beside "N of M candidates cleared…"): clean-copy rung 2, the value already sits inside the second span.
- "All picks →" link at the card's foot removed: it pointed at /picks, the page the card itself renders on, a leftover from the /cheat-sheet era.
- Share action now uses the canonical /picks URL instead of the /cheat-sheet alias: same destination, no redirect hop.
- Empty-day message set at reading size (text-compact, 1.55 line height) instead of 10px mono, and "Yesterday's plays" set as a sentence-case heading: on a no-plays day that message is the page, and it was its hardest text to read.
- Near-miss H2's "(Not Official Plays)" parenthetical cut: the paragraph directly under it already says the rows are not plays and are not graded (clean-copy rung 2).
- Card badges and actions sentence-cased (plays count, Best edge, Last n days, Graded history link, Copy buttons): they share the card with the already-sentence-case "Official play" badge.
- Result stamps sentence-cased (Win / Loss / Push / Void, Started · graded at final): reversed from the first pass's keep — they sit in the same badge column as "Official play", and the split casing read as a defect, not a system. (Flagged for Luc below in case he prefers status stamps in caps.)
- Social titles are plain "Today's Card" (no em dash, no site suffix): matches the other pages' metadata and the zero-em-dash rule.
- Loading skeleton narrowed to the 900px card width: same column fix as the receipt.

### Results — /results
- Sort chips now show labels (Date, Edge, Odds, P&L) with ↓ / ↑ arrows: they previously rendered the raw state keys (`date`, `pnl`) with ASCII "v" / "^", while the table headers below use labels and real arrows.
- Filter chips given a 36px touch floor: they are the primary controls inside the mobile filter panel and were ~26px tall.
- Empty state restyled to the Scanner / Live Candidates pattern (body-semibold title, body-2 text) and its copy no longer suggests trying a "date range": no date-range control exists on the page.
- Page top padding 40px → 24px: aligns the entry rhythm with Scanner, Picks, and Live Candidates.
- Mobile card badge "DAILY CARD" became "Daily Card": matches the same link's casing in the desktop table.
- Metadata title is plain "Results": it was the only in-scope title still carrying an em dash; the description already covers the settled-bets wording.

### /edge Inspector — Prop Research
- Page font override removed: `.edge` used a system stack while the rest of the site uses `--font-text`; the title weight went 600 → 700 to match `text-title-2-bold` on the other surfaces.
- MLB view toggle renamed: "PROP COCKPIT" / "MODEL BOARD" became "Shortlist" / "Model board": "cockpit" is banned in UI copy, and the audit's own definition of the view is a shortlist.
- Filters section aria-label follows the rename ("Shortlist filters").
- Shortlist segments and status line sentence-cased (All markets n, Net EV %, L10 hit %, Starts soon, Model projection / Market sweep chips, "n props · updated …"): the section mixed dynamically uppercased options with sentence-case segments in adjacent rows.
- Sport tab "ALL SPORTS" became "All sports": league codes (MLB, NFL, NHL, NBA) stay as codes; the one spelled-out label follows the convention.
- Panel titles sentence-cased (game log vs line, multi-book odds matrix, shot chart, contact quality and batted balls): they render in the same ui-heading style as every other label in the pass.
- Usage panel retitled "Opportunity and volume" and its "TREND" stat pill now reads "Change": removes trend wording from the surface without renaming the separate NBA Trends feature (Luc's call, below).
- Stat pills sentence-cased (L5 hit %, L10 hit %, Season avg, Line, Last 3 avg; the usage label is no longer force-uppercased): reversed from the first pass's keep, same reason as the result stamps — the pills sit under sentence-case panel titles and read as one readout family.
- Odds matrix headers sentence-cased (Book, Over, Under, Fair O%).
- Zone grid axis labels unified (High, Low, Left, Right): "LEFT" sat in caps next to a sentence-case "Right" in the same diagram.
- Em dashes removed from five Statcast analysis sentences and the bet-slip bankroll total (", heavy" for " — heavy"): zero-em-dash rule; replacements are commas, a colon, or a sentence break, with no other wording changes.
- Metadata description rewritten without "cockpit" and without "form" ("price, form and volume" was recent-form copy): now "every book price and last-10 log for every flagged line".
- Loading skeleton set to the 1120px content width with the page's top padding, aria-label "Loading prop research": it previously announced the banned word to screen readers and framed at the 1200px shell width.

### Tests updated to follow the copy (assertions unchanged in substance)
- tests/edge-cockpit.test.tsx, tests/aria-pilot.test.tsx, tests/trends.test.tsx (Inspector), tests/cheat-sheet-panel.test.tsx (Daily Card), tests/ladders-render.test.tsx (Ladders).

## Verification
- `tsc --noEmit`: clean.
- `tests/ia.test.ts` (stranger-test gate): green, file unmodified.
- Ladders suites (ladders, ladders-render): green.
- Full jest: 81/82 suites, 1,234 passed / 7 skipped. The only failures are the two odds-screen timing-budget tests in tests/odds-screen.test.ts; that suite passes standalone (56/56, verified again at the end of this run), and the same two tests failed identically on the untouched base commit under load — the tolerated odds-screen timing flake family. No odds-screen logic was touched.
- Copy audit after the pass: no "cockpit" in any UI string in scope (code identifiers unchanged); no em dashes in UI strings (the two remaining `\u2014` glyphs in edge-client.tsx are missing-value placeholders in the odds and Kelly readouts, not prose — see decisions list); no trend/streak/recent-form copy added.
- No screenshot pass was possible (a generic subagent cannot drive the live browser); all findings are code-derived, the same basis as the Nov 13 nav audit.

## Deliberately left, with reasons
- Ladder classification badges (VERIFIED DISLOCATION / MARKET LADDER / THIN LADDER) stay in caps: they are the mode's named states, spelled that way in the IA-01 contract itself (see decisions list).
- The Scanner footnote's "BREAK-EVEN" / "P(WINDOW)" caps quote literal labels rendered in the middle rows, so they stay exact.
- The Daily Card header's gate explainer duplicates the sidebar's "What is this" on desktop, but the card is the shareable artifact and the sidebar is hidden on phones, so the in-card explanation earns its place in both contexts. The PostToX protocol paragraph is operator-facing (canPost only).
- The now-unused `.cheat-sheet-picks-link` CSS class remains in globals.css: removing a global class is design-system surgery for zero visual effect.
- Audit F-M3 (the MLB board's Clear control force-restores Qualified, and Qualified is invisible to the active-filter count): filter behavior, not presentation — still open on /edge, recorded here so it is not lost.
- The `use-odds-screen` longshots empty-state branch is currently unreachable (OddsResults routes the mode to LaddersView, which owns its empty states); its copy was corrected anyway so it cannot resurface stale.

## Needs a design decision from Luc (list only, not built)
1. **NBA "Trends" feature name.** The Inspector has a tab named Trends, a panel titled Trends, and a dedicated trends view. The pass only fixed casing and removed the separate usage "TREND" pill. Renaming the feature (Usage, Last 10, or similar) is a product vocabulary call.
2. **Ladder classification badges in caps.** VERIFIED DISLOCATION / MARKET LADDER / THIN LADDER kept because the IA-01 contract spells the verified state in caps. If the sentence-case convention should win, the badges and the ia.ts wording should change together.
3. **Daily Card result stamps.** The completion sentence-cased Win / Loss / Push / Void and Started · graded at final for consistency with the "Official play" badge; the first pass had kept them as semantic status cells. One-line revert if Luc prefers status stamps in caps.
4. **Inspector stat tiles.** Same question as (3): L5 hit % / L10 hit % / Season avg were sentence-cased in the completion; the first pass had kept the readout family in caps as a coherent set.
5. **Missing-value placeholder glyph.** The live-odds implied % and Kelly stake in the Inspector render "—" when empty. If the zero-em-dash rule should cover glyphs as well as prose, pick a replacement ("n/a" or a middot); it is a two-line follow-up.
6. **Uniform touch floor on desktop controls.** Scanner filter Pills sit at ~27px and book-picker preset buttons at ~22px; they match the 34px control-row rhythm with a mouse, but a uniform 32px+ floor everywhere would change the Scanner's compact density. Mobile-critical controls were raised in this pass; the desktop call is Luc's.
7. **Results section consistency beyond /results.** The per-system table's mono micro-label headers are shared in style with /analytics and /models, which were outside this task's scope. Extending the casing pass there would make the Results section consistent end to end.
8. **Daily Card desktop width.** The 390px card column is a deliberate share-artifact design; on wide screens the page is mostly empty space around card plus sidebar. A wider desktop treatment is a design-direction question, not a defect.
