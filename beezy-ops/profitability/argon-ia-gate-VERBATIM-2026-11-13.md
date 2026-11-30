# Argon ruling: IA-01 pre-merge review gate (verbatim)

Source: Gemini notebook "Beezy fyi", new chat — https://gemini.google.com/app/821a43922d31fe88
Run: Nov 13, 2026, 3:26–3:33 PM CST (harness-measured); question sent 3:29 PM CST. Packets: the six stage packets under ~/workspace/beezy/argon-packets/ (ia-s1-amendments, ia-s2-gate, ia-s3-picks, ia-s4-tier, ia-s5-cleanup, ia-s6-discovery, all 2026-11-13), attached to the message. Export to Docs: https://docs.google.com/document/d/12VZ6ur8thPsoknRDSMmsFF8huDd6UnnzwP11eq-YLm8/edit?tab=t.0
Registry ID: RUL-20261113-ia-gate. Outcome: ALL SIX STAGES CLEAR TO MERGE in stack order; every documented deviation ADOPT AS BUILT; zero fixes block merge.
Saved verbatim before any summary, per house rule.

---

ALL SIX STAGES (#260 → #267 → #268 → #269 → #273 → #276) ARE CLEAR TO MERGE IN STACK ORDER. Every documented deviation is ruled ADOPT AS BUILT below; zero fixes block merge.

Stage | PR | Branch | Merge Verdict | Documented Deviations Ruled
S1 | #260 | feat/ia-s1-amendments | CLEAR TO MERGE | LiveTicker "Latest results" label (ADOPT AS BUILT)
S2 | #267 | feat/ia-s2-gate | CLEAR TO MERGE | 'utility' stage; S2 Picks exception; sectionless /picks/[sport] (ADOPT AS BUILT)
S3 | #268 | feat/ia-s3-picks | CLEAR TO MERGE | /ev/candidates named view (5th tab); comma in stamp; THIN_CARD < 5 (ADOPT AS BUILT)
S4 | #269 | feat/ia-s4-tier | CLEAR TO MERGE | Commas in Q3(a) glossary; no extra FilterBar band menu (ADOPT AS BUILT)
S5 | #273 | feat/ia-s5-cleanup | CLEAR TO MERGE | Cockpit default Net EV % sort; UNVALIDATED in code comments only (ADOPT AS BUILT)
S6 | #276 | feat/ia-s6-discovery | CLEAR TO MERGE | Cockpit-universe player search; (sport, stat) system-mapped stat pills (ADOPT AS BUILT)

Stage-by-Stage Gate Rulings

Stage S1 — PR #260 (feat/ia-s1-amendments)

Gate Verdict: CLEAR TO MERGE.

Compliance Check: lib/ia.ts carries the ratified amendment block verbatim (Q1); Odds Terminal → Scanner and /ev → Odds Screen are applied across UI, metadata, and manifest (Q6(b)(4)); Results collapses into three clean tabs (Settled Bets, Analytics with internal Bankroll | Calibration | Books | Health sub-tabs, and Models) (Q1(g)); sticky chrome is cut to the two ruled rows with LiveTicker gated to a non-sticky body strip on Home and Scanner only (Q1(e)); and the six-column footer mirrors ia.ts without duplicate destinations.

Deviation Ruling:

LiveTicker keeping "Latest results" (no TickerTape component exists on main @ ada59aa8): ADOPT AS BUILT. Labeling a settled-results strip "Live Odds Ticker" would misdescribe its contents and fail the Stranger Test. Standing condition: if a TickerTape component lands from a parallel branch, it must carry the "Live Odds Ticker" label at merge time.

Stage S2 — PR #267 (feat/ia-s2-gate)

Gate Verdict: CLEAR TO MERGE.

Compliance Check: Every NavItem, SectionTab, EV_MODES entry, and all 36 ROUTES entries declare pipelineStage and strangerQuestion, with Q6(a) section answers verbatim. tests/ia.test.ts enforces full app/ tree route-walk coverage, cross-section label uniqueness, Picks candidate exclusion, and EV_MODES parity.

Deviation Rulings:

Sixth PipelineStage value 'utility' for auth, account, legal, and region-block routes (/login, /signup, /blocked, /legal/*, /dashboard/*): ADOPT AS BUILT. Operational/account routes are not educational guide content (/learn), and 'utility' closes the route-walk gap without diluting the five product stages (restrict 'utility' strictly to auth, account, legal, and geo-block routes).

Transitional, exact-equality Picks candidate exception for Top Signals during S2: ADOPT AS BUILT. Asserting exact equality between the exception list and active candidate tabs enforced the Picks rule on every new tab immediately and self-expired on S3.

/picks/[sport] sport boards registered as candidate-stage routes with no SECTIONS membership: ADOPT AS BUILT. Q6(c) governs SECTIONS.picks membership (Today's Card and Past Cards), while sport landing boards are Scanner-stage candidate views reached from sport landings.

Stage S3 — PR #268 (feat/ia-s3-picks)

Gate Verdict: CLEAR TO MERGE.

Compliance Check: Today's Card lands at /picks with /cheat-sheet permanently redirecting, preserving started-play visibility and the 30-minute floor (Decision 16, Q5(b), Q5(d)); SECTIONS.picks is [Today's Card, Past Cards] with zero candidate views and the S2 exception deleted; every /picks load opens with the numeric Gate Receipt (Decision 17, Q5(e)); and legacy ?tier=/?type= links redirect cleanly to /ev/candidates.

Deviation Rulings:

Live Candidates shipping as a named /ev/candidates view (5th Scanner tab, horizontal scroll on mobile) rather than merged into /edge: ADOPT AS BUILT. Q5(b) and Q6(b)(2) explicitly permitted either a named /ev/candidates view or unification into /edge; separating the ranked TopPick table from /edge's cockpit row schema avoids forcing incompatible shapes together, and SectionTabs already handles 5+ tabs cleanly on mobile.

Permanent ungraded stamp rendered with a comma instead of an em dash ("Live candidate ranking, ungraded. Only plays promoted to Today's Card are graded in Results."): ADOPT AS BUILT. Preserves the exact ruled meaning while obeying the standing zero-em-dash copy rule.

Thin-day near-miss threshold set at fewer than 5 official plays (THIN_CARD < 5): ADOPT AS BUILT. Rendering "Shadow Monitoring · Near-Miss Candidates (Not Official Plays)" below a hard divider whenever a slate has 0–4 official plays prevents dead space on 3–4 play cards without diluting the official zone above the divider.

Stage S4 — PR #269 (feat/ia-s4-tier)

Gate Verdict: CLEAR TO MERGE.

Compliance Check: "Tier" is retired to backend TopPick.tier only; Signal Type (?type=all|official|confluence|outlier) and Score Band (?band=strong|lean|watch) govern URLs, 4-chip board controls, and bidirectional ?tier= shims (Decision 18, Q3(b)); all band words (STRONG, LEAN, WATCH) are stripped from Today's Card in favor of numeric scores and numeric legend ranges (Score 70+, Score 45-69, Score Under 45) (Q3(c)); and the six-term Q3(a) Score Legend glossary renders on Live Candidates and all sport boards.

Deviation Rulings:

Em dashes in the Official and +EV Outlier glossary definitions rendered as commas under the zero-em-dash copy rule: ADOPT AS BUILT. Wording is otherwise verbatim.

Keeping FilterBar without a dedicated Score Band dropdown menu: ADOPT AS BUILT. Preserves the two-row in-page control ceiling (Q1(e)) while keeping band filtering accessible via ?band=, the Signal menu, and the Signal Type chips.

Stage S5 — PR #273 (feat/ia-s5-cleanup)

Gate Verdict: CLEAR TO MERGE.

Compliance Check: SGP Proxies is removed from UI/modes (leaving the 5 ruled modes +EV Scanner, Market Outliers, Arbitrage, Middles, Alt Ladders) while engines stay intact (Decision 19, Q4(d), Q6(b)(7)); warning badges are replaced by factual pipeline/source tags (OFFICIAL PLAY, TRACKED · ..., CANDIDATE · ..., MARKET SWEEP, MODEL PROJECTION) with the paper-ledger disclosure appearing only in the footer and /results header (Q6(b)(5)); ResearchTabs is deleted; /edge fixes BEST +EV sorting, null-aware L10, and exposes the Source filter (Q4(a), F-P1); Results defaults to Official Daily Card across its 3 population chips (Decision 19, Q6(b)(1)); and mobile BottomNav puts Daily Card in slot 3 with Learn at the top of the drawer alongside a quieted desktop primary bar (Q1(e), Q1(f), Q4(b)).

Deviation Rulings:

/edge cockpit default sort set to Net EV % descending rather than Beezy Score: ADOPT AS BUILT. Q4(a) explicitly authorized "Pure Beezy Score descending (or Net Edge % descending)"; because CockpitRow carries no Beezy Score field on sweep rows, true numeric Net EV % descending is the exact compliant default.

Remaining UNVALIDATED occurrences in app/ev/games source-code comments only: ADOPT AS BUILT. Zero user-facing instances remain; code comments do not affect the Stranger Test.

Stage S6 — PR #276 (feat/ia-s6-discovery)

Gate Verdict: CLEAR TO MERGE.

Compliance Check: T-4 player-entity search (/api/player-search?q=) renders at the top of Odds Screen and Prop Research, groups every active prop for a player today with source badges, and deep-links directly to /edge?sport=<league>&prop=<row id> (never a game page, N-7) (Q4(c)). T-2 league stat census pills ship on /ev/projections and desktop /ev Odds Screen (Q4(c)).

Deviation Rulings:

Player search covering the loadCockpit universe (sweep feed + NBA/NHL/NFL projection boards; MLB players surface via the sweep feed only): ADOPT AS BUILT. Indexing unmerged MLB model-board rows before a cockpit schema merge would break /edge?sport=mlb&prop=<row id> resolution on click.

/ev/projections stat pills driving the existing 1-to-1 (sport, stat) -> system market filter while displaying stat market labels and census counts: ADOPT AS BUILT. Satisfies Q4(c)'s stat-category discovery rule on the surface without duplicating underlying board filter state.
