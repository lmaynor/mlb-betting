# IA program implementation: all six stages shipped as stacked PRs, open unmerged

Built Nov 13, 2026 from the ratified IA ruling (Decisions 15-22) in worktree ~/workspace/mlb-betting-ia,
branch stack on main @ ada59aa8: S1 #260, S2 #267, S3 #268, S4 #269, S5 #273, S6 #276. Every PR's base,
head and file count were verified by read-back after creation. One Argon packet per PR sits in
~/workspace/beezy/argon-packets/ for the Decision 20 pre-merge gate, which the orchestrator runs.
Verification per stage: full jest green except the computeMiddles / warm-mode timing flake family in
tests/odds-screen.test.ts (55/55 standalone at every stage), tsc clean, eslint at or below the main
baseline. No ENFORCE_TIERS changes, no launch actions. Luc merges.

## S1: ia.ts amendments and mechanical renames (PR #260, base main, 23 files)

Packet: argon-packets/ia-s1-amendments-2026-11-13.md

- Argon's replacement header block applied verbatim to lib/ia.ts, with the supplementary route notes
  below it. Section gained a label field. NAV 'Odds Terminal' renamed to 'Scanner'; /ev tab 'Odds Screen'.
- Results tabs per Q1(g): Settled Bets (/results), Analytics (/analytics), Models (/models). Analytics'
  four sub-views became internal sub-tabs driving the same ?tab= state.
- Chrome capped at exactly two pinned rows: SectionTabs inside .site-chrome. LiveTicker removed from the
  layout and rendered non-sticky through a route gate (components/layout/ticker-slot.tsx) on the home
  page and Scanner-section routes only.
- Footer columns rebuilt to mirror ia.ts. Mechanical renames across the odds client, manifest shortcuts,
  landing components, articles and filter copy. Tests updated: ia.test.ts, section-tabs, models-and-research.

## S2: the stranger-test standing gate (PR #267, base S1, 2 files)

Packet: argon-packets/ia-s2-gate-2026-11-13.md

- ia.ts gained a PipelineStage type, a stage and strangerQuestion on every nav item and section tab, an
  EV_MODES registry, and a ROUTES registry (36 entries covering every app/ page route, including dynamic
  patterns).
- tests/ia.test.ts enforces: every app/ route registered and every registry entry backed by a real page,
  stage and question present, no duplicate labels across NAV plus tabs, no candidate views under Picks,
  and the /ev MODES set identical to EV_MODES. The gate caught real drift on its first run (a page label
  reading 'Alt & Tail Ladders').

## S3: Picks restructure (PR #268, base S2, 16 files)

Packet: argon-packets/ia-s3-picks-2026-11-13.md

- Top Signals moved to Scanner as Live Candidates at /ev/candidates (fifth Scanner tab), reusing the
  candidates loader and table, with a permanent stamp under the H1: "Live candidate ranking, ungraded.
  Only plays promoted to Today's Card are graded in Results."
- /picks became Today's Card by moving the cheat-sheet page implementation; the loader path is unchanged,
  so PR #254's started-plays visibility survives and its tests pass unmodified. app/cheat-sheet is now a
  permanent redirect to /picks. /picks/history is Past Cards.
- Gate Receipt on /picks in every state (officials today, candidates cleared, sports scanned). Near-miss
  zone on thin days (under 5 officials): up to 5 shadow candidates under a hard divider with a derived
  HOLD reason each. Legacy /picks?tier= and ?type= links redirect to /ev/candidates with the mapping.
  The 30-minute logging floor is untouched.

## S4: tier settlement (PR #269, base S3, 9 files)

Packet: argon-packets/ia-s4-tier-2026-11-13.md

- PickFilters: tier replaced by band (Score Band) and type (Signal Type). Legacy ?tier= is shimmed
  (strong/lean/watch to band, official to type, outliers to type); explicit ?band= and ?type= win.
  matchesType ships in lib/top-picks.ts (official, confluence, outlier) and both boards render the
  four-chip Signal Type control.
- All band text removed from Today's Card; the card legend shows numeric score ranges and rows keep band
  color only. The six Q3(a) glossary definitions ship in components/ui/score-legend.tsx on the candidate
  and sport boards. The backend Pick Tier field is untouched.

## S5: mode and surface cleanup (PR #273, base S4, 24 files)

Packet: argon-packets/ia-s5-cleanup-2026-11-13.md

- SGP Proxies mode deleted from the /ev surface (filters, views, row/card/badge components, hook state);
  the engines and OddsScreenMode stay untouched, and ?view=sgp lands on +EV Scanner. Cleaned five-mode
  set: +EV Scanner, Market Outliers, Arbitrage, Middles, Alt Ladders.
- Warning stamps became pipeline tags (OFFICIAL PLAY; TRACKED or CANDIDATE with MODEL ESTIMATE or MARKET
  SCAN origin). LiveTicker's UNVALIDATED chip removed. The paper-ledger sentence now appears exactly
  twice: footer and /results header. ResearchTabs deleted; its redirects kept.
- /edge cockpit: source badge on every row (MARKET SWEEP / MODEL PROJECTION), a Source filter, "L10: n/a"
  with null-safe L10 sort, and NET EV % as a true numeric sort (the F-P1 fix).
- Results population selector: Official Daily Card (default) | All Tracked Paper | +EV Alerts.
- BottomNav is five slots (Home, Scanner, Daily Card, Results, Menu); Menu opens the nav drawer, which
  now opens with Learn, then the NAV rows, then every section's tabs. Desktop bar quieted (Install,
  Discord, X moved to drawer and footer) and the wordmark uses the new 'bar' size.
- /ev/projections pills preserve shared filter params (F-J1); ?tier= and ?result= are stripped on arrival.

## S6: discovery sequencing (PR #276, base S5, 10 files)

Packet: argon-packets/ia-s6-discovery-2026-11-13.md

- T-4 player-entity search: /api/player-search resolves a name against today's Prop Research universe
  (loadCockpit, viewer cut applied) and returns every prop for the player with flagged price, book and
  source. Results deep-link to /edge?sport=<league>&prop=<row id>; the page reads the params and the
  cockpit opens on that league with the row selected in the inspector. Search box on /ev and /edge.
- T-2 league stat pills: a Stat pill row on /ev/projections built from the day's census with counts,
  setting the board's market filter; the Odds Screen desktop stat control is now a pill group.

## Deviations from the ruling, with reasons

1. S1: no component named TickerTape exists on main @ ada59aa8; the only tape is the settled-results
   LiveTicker. Its "Latest results" label was kept, because renaming it "Live Odds Ticker" would
   misdescribe its content.
2. S1: Picks tab restructure and the wordmark size plus quiet desktop cluster rode with S3 and S5 rather
   than S1, to keep each PR reviewable in its own domain.
3. S2: a sixth stage value, 'utility', was added beyond Argon's five so auth, legal and account routes
   pass the gate. Flagged in the S2 packet for the Argon gate to strike if unwanted.
4. S3: Live Candidates is a named Scanner view at /ev/candidates rather than merged into /edge: the
   board is a ranked TopPick table and /edge rows are a different shape. Consequence: Scanner renders
   five tabs and the phone tab strip scrolls instead of sharing evenly.
5. S3: the thin-day threshold is defined as under 5 officials (THIN_CARD); the ruling gave no number.
6. S3 and S4: the ungraded stamp and the Q3(a) glossary carried em dashes in the ruling text; they were
   rendered with commas per Luc's standing zero-em-dash rule.
7. S4: FilterBar has no Score Band menu of its own; S4 settled the vocabulary in the parser, the board
   chips and the legend rather than adding a new control.
8. S5: the cockpit default sort is Net EV %, not Beezy Score, because CockpitRow carries no score.
   Q4(a) permits the Net EV % alternative; the sort is now honestly labeled and honestly computed.
9. S5: every TopPicksTable row now carries a pipeline tag; previously MLB tracked rows carried none.
10. S6: search coverage is the cockpit universe (sweep rows plus the NBA/NHL/NFL boards the cockpit
    merges). MLB players appear via the sweep feed; the separate MLB model board is not indexed, because
    merging it is a board decision, flagged in the S6 packet rather than taken.
11. S6: the projections stat pills set the board's market filter, whose rows key one-to-one on the stat
    via the registry system derived from (sport, stat); pill labels are the stat market labels.

## Gate status

- Jest gate (S2): passing at every stage; it is the standing enforcement for routes, stages, questions,
  labels and the mode set.
- Argon pre-merge gate (Decision 20): not run by this build, per instructions. Six packets are prepared
  in ~/workspace/beezy/argon-packets/ (ia-s1-amendments, ia-s2-gate, ia-s3-picks, ia-s4-tier, ia-s5-cleanup,
  ia-s6-discovery, all dated 2026-11-13) for the orchestrator to run before Luc merges.
- Merge order if approved: #260, then #267, #268, #269, #273, #276 (each PR's base is the previous stage's
  branch, so the stack lands in order).
