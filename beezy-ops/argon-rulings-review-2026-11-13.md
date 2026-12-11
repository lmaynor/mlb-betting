# Argon rulings review: ladders, Decisions routes, product structure

Nov 13, 2026. Three rulings came back overnight. This document is the ratification instrument: what each ruling decides, what changes when it is built, what the build takes, and where a ruling cuts against something you already directed or shipped. Nothing here is authorized to build yet. Your calls are collected as a numbered list at the end.

**Top line:** all three rulings can be ratified as written, with two exceptions that need a pick from you rather than a rubber stamp. First, the ladders ruling and the structure ruling set different default feeds for the Alt Ladders mode (Decision 5 below). Second, the structure ruling moves Top Signals out of Picks, which reverses the placement that PR #254 landed this morning (Decision 15). Everything else is consistent, and several pieces reinforce each other: the same backend `disp` field serves both the ladders gate and the outlier gate, and the Decisions N4 kill and the structure CI gate are the same idea arriving from two directions.

**State since the rulings were issued:** PRs #242 and #243 are on main (merge inventory fully cleared, main at ada59aa8), so the Decisions hard prerequisite is satisfied. The Tools tab is gone from production. The NBC corpus is banked 386 of 386 players; the backfill merge into the stage-1 corpus is still unrun, and that backfill is what the Arm T graded run waits on. The Decisions fixture prep and the Arm T frame-provenance consult are being started in parallel with this review.

Verbatim sources, for depth:
- Ladders: [argon-ladders-tab-VERBATIM-2026-11-13.md](sandbox://workspace/beezy/profitability/argon-ladders-tab-VERBATIM-2026-11-13.md)
- Decisions: [argon-decisions-api-expansion-VERBATIM-2026-11-13.md](sandbox://workspace/beezy/profitability/argon-decisions-api-expansion-VERBATIM-2026-11-13.md)
- Structure: [argon-ia-structure-VERBATIM-2026-11-13.md](sandbox://workspace/beezy/profitability/argon-ia-structure-VERBATIM-2026-11-13.md)

---

## 1. The ladders tab

### The decision

The Alt & Tail Ladders mode stays where it is (`/ev?view=longshots`), as a grouped ladder research and price-comparison surface by default, with an action badge that unlocks only on rungs where at least 4 books quote that exact line two-sided, dispersion is at most 0.06, quotes are fresh, and net EV after the rung's own vig clears a market noise floor (+2.5% for yardage, +5.0% for counts). The Novig execution waterfall states (take, rest, witness, off) are rejected for the UI as a category error, and the word "mispriced" is banned from ladder copy permanently, because the measured record says 83% to 94% of large off-main deviations are stale openers and fading them lost 6.9% ROI. Cards keep the OutlierCard skeleton you approved, dynamic by category: a survival strip for yardage, a discrete step strip for counts, payout bars only for one-sided milestones.

### What changes when implemented

- Every ladder becomes one grouped card per (game, player, stat), with rung selector pills instead of flattened single-rung scanner rows. Card header always shows the main line's movement (Open to Now) so an alt rung is never read without its anchor.
- Three display states replace any generic deviation badge: VERIFIED DISLOCATION (emerald, shows net EV), MARKET LADDER (slate, prices and rung vig only, no EV claim), and MILESTONE / THIN (muted, raw prices and raw implied probability only).
- Ladders under the 4-book floor are shown, not hidden, with an "N/4 ref books, Prices only" pill and zero fair value. The old scalar curve fallback ("Est. fair") is removed entirely.
- Staleness becomes visible and enforced: amber lag badges on books trailing the freshest peer by more than 30 minutes, badges stripped past 30 minutes, quotes greyed out and excluded from consensus past 120 minutes, post-kickoff quotes dropped, and a factual "Unmoved since open" pill on stale openers.
- One segmented control inside the mode: Two-Sided Curves (default), One-Sided Milestones, All. Anytime TD and similar one-sided markets never show fair odds or EV, only payout bars and, at 4+ books, a payout premium badge (+8% over peer average and +3% over runner-up).
- Scope is NFL only, six markets in a fixed order (receiving yards, rushing yards, receptions, passing yards, passing TDs, anytime TD in the milestones segment). Rushing attempts, passing attempts, and completions are excluded for negligible coverage.
- Dirt is handled in the open: placeholder caps (Novig -99900 class, Bovada +15000) are hidden from display and excluded from fitting, plateau rungs get a "Flat rung" tag, and non-monotonic Novig clusters pass a three-step pre-filter (overround screen, PAVA check, fail-closed fit gate) before any curve work.

### The build it implies

Already done: the ladder extractor and sink are live (PR #245), 182,985 banked rows with quote timestamps at 100%, and the OutlierCard pattern exists in production code.

1. **Backend payload PR (the v1 gate).** Per-quote timestamps in the served payload, group eligibility metadata computed before the row cap in `ev/odds_board.py`, group-atomic capping or a dedicated ladder endpoint, and `is_one_sided` / `is_placeholder_cap` flags. About 1 to 2 days. Nothing ships on today's payload; Argon was explicit on this.
2. **Consensus and gate math.** Leave-one-out de-vigged consensus at the exact rung, the Net EV formula, dispersion, noise floors, stale-opener detection. About 1 day, overlaps the backend PR.
3. **Frontend cards.** The grouped LadderCard in three category forms, rung pills, segmented control, the 4-book and All Ladders filters, staleness badges, movement subheader. About 2 to 3 days.
4. **Fit pre-filter.** Overround screen, PAVA, plateau collapse, and the tightened fit range in `fit_ladder`. About half a day to 1 day.
5. **V1.1 follow-on.** Curve points and fit metadata for the continuous survival strip. About 1 day after v1. Explicitly deferrable.

Rejected inside the ruling, so no build: a per-rung model probability feed. Market consensus is the anchor; the compound-tail thesis stays insufficient-data.

### Tensions and interactions

- **Default feed: the two rulings disagree.** This ruling's defaults open the mode on "Two-Sided Ladders (4+ Ref Books)", which includes MARKET LADDER cards, sorted with verified cards pinned first. The structure ruling (Q7) says the mode's default feed filters strictly to VERIFIED DISLOCATION ladders, with all ladders behind an explicit toggle. Both cannot be the default. Decision 5 asks you to pick.
- **Mode principle.** The structure ruling's general rule says a Scanner mode must be an analytical question, never a line format, and alt lines are a line format. The ladders mode survives only through the structure ruling's own hybrid seam (Section 3), which redefines the mode by its dislocation question and adds an inline ladder expansion inside Odds Screen and Prop Research. Ratifying both means ratifying a named exception, not pretending the principle has no cost.
- **Your Nov 12 direction holds.** You directed the submenu format and per-category dynamic cards before this consult; the ruling follows that direction rather than the books' pattern of burying ladders inside game pages.

---

## 2. Decisions-API routes

### The decision

Of the ten uses judged: three of the four November 11 deferrals are now killed outright (support triage, screenshot and bet-slip verification, promo and boost grading), and the fourth (injury return timelines) stays deferred with a harder precondition. Five new routes are adopted, all behind hand-labeled fixtures with numeric kill bars: a ladder market-identity adjudicator (standalone), a game-event prose gate and an NHL line-change verifier (both folded into Build #2, the PlayerAvailabilityClassifier), an internal research-claim auditor (standalone), and a post-settlement correction sentinel (shadow-only). One new candidate, a surface and population-claim auditor, is killed because deterministic tests own that ground. The queue order from November 11 stands: Build #1 (SettlementRulesAuditor) first, Build #2 second, nothing jumps.

### What changes when implemented

- **Kills close real backlog.** Support triage dies because there is no support load pre-launch and no sandboxing design for untrusted Discord text; it may be re-proposed from zero only if support load passes 15 minutes a day post-launch. Bet-slip verification dies because the Decisions model emits no text and every upstream piece (OCR, intake surface, tamper corpus) is unbuilt. Promo grading dies because its only consumer, the Boost EV calculator, was deleted with the Tools tab, and the CLV banker (PR #221, now merged as code) is still unprovisioned.
- **D7 stays parked, with a two-part trigger.** A passed Arm T grade discharges none of its calibration precondition. It reopens only when Arm T passes on the full 386-corpus AND official injury-report ingestion exists in production, and then only as a 60-day read-only shadow.
- **N1 (ladder identity)** runs hourly over only the parser's ambiguity set. Deterministic code must match the rung and side numerically first; the model call needs a probability of at least 0.95 (raised from the proposed 0.90) with exact stat agreement, and any doubt quarantines the row. It is gated on a 500-label hand fixture with a false canonicalization bar of 0.5%.
- **N2 (game-event prose)** folds into Build #2's single batched call at zero extra API cost. At a probability of 0.75 or higher it moves a game to witness/off for the executor and flags the board event-unconfirmed until the structured schedule feed rules. Gate: a 250-item fixture with 100% recall on postponements and suspensions, then a live shadow with a false-flag bar of 1.0%.
- **N6 (NHL line changes)** also folds into Build #2, shadow-only, and fails closed by suspending line-mate eligibility rather than inventing lines. Power-play-only changes are isolated so they never suppress 5v5 eligibility. The SGP 5v5 lines artifact it waited on has since landed (PR #255), so its remaining gate is the 100-blurb fixture and shift-chart scoring over 100 team-games.
- **N3 (research-claim auditor)** is an internal tool, not a product surface: it gates packets and build briefs, blocking any load-bearing claim that scores under 0.90 supported, and it may never auto-repair text it flags. This is aimed at a failure mode we have already had, delegated summaries making attribution and scope errors caught only by human audit.
- **N5 (correction sentinel)** runs nightly in shadow: a flag only quarantines a settled row for human review; it never republishes a grade. Quarantines auto-reinstate after 48 hours if no correction materializes. Gate: a 25-correction historical fixture at 90% recall, then a 60-day shadow with a false-quarantine bar of 0.5%.

### The build it implies

Already done: the Decisions client is fixed and on main (#243), which was the hard prerequisite for all route code. The four November 11 builds (SettlementRulesAuditor, PlayerAvailabilityClassifier, PublicationComplianceGate, weather classifier) are designed but unbuilt.

1. **Fixtures and input capture (started in parallel with this review).** Five fixtures: 500 ladder labels, 50 disruption items plus 200 normal blurbs, 100 seeded claims, 25 historical corrections, 100 morning-skate blurbs. Plus deterministic capture of decision-time inputs for N5 (settled row paired with boxscore diffs at first-final, +24h, +48h) and N6 (morning-skate blurbs paired with realized shift-chart trios). About 2 to 4 days in total across all of them, mostly labeling and assembly, all parallelizable.
2. **Build #1, SettlementRulesAuditor.** First in queue because settlement divergence mislabels wins and losses at scale and threatens CLV integrity. About 1 to 2 days on the existing design.
3. **Build #2, PlayerAvailabilityClassifier, with N2 and N6 folded in.** One job, one batched call, three question packs. About 2 to 3 days including shadow wiring.
4. **N3 standalone CLI.** Buildable in parallel now that #243 is merged; it contends for no production runner. About 1 to 2 days.
5. **Build #3 (PublicationComplianceGate) and Build #4 (weather), then N1 and N5.** N1 is about 1 to 2 days including fixture evaluation against its kill bars; N5 is about 1 day of build plus its 60-day shadow clock. Per the ruling, both sit behind Build #3.

Whole program: roughly two to three weeks of build slots if run in sequence, materially less calendar time with the fixtures and N3 in parallel. No build is needed for the kills or the deferral; ratifying them just closes the backlog entries.

### Tensions and interactions

- **N4's kill and the structure ruling's CI gate are the same work wearing two coats.** Argon killed the Decisions-based surface auditor because static strings and manifest mismatches belong in deterministic Jest tests, and then, in the structure ruling, mandated exactly those tests (every route and mode declaring a pipeline stage and a stranger question, enforced in `tests/ia.test.ts`). Ratifying both means the auditing work still gets built; it just gets built as tests inside the structure program, not as a Decisions route. No Decisions budget should be allocated to it.
- **N1's stated gate mentioned the ladders consult as pending.** That consult has now ruled (Section 1), so N1's only remaining gate is its 500-label fixture.
- **D7 and Arm T are now coupled to live work.** The NBC corpus is banked; the backfill merge and the frame-provenance call are the two steps between here and the graded run that forms half of D7's reopening trigger. Ratifying the deferral means accepting that D7 cannot move this season unless both of those land and Arm T passes.

---

## 3. Product structure (ia.ts)

### The decision

`beezy-vip/lib/ia.ts` is adopted as the canonical product map with amendments, not replaced. The skeleton (Home, Scanner, Picks, Results, Learn, organized as candidate, commitment, record) was never the problem; the gaps were unstated populations, one shared question for four Scanner views, and no rules below the page level. The ruling supplies per-view questions, a census-to-shortlist population sentence that sanctions the /edge projection backfill with mandatory source labels, a fixed filter vocabulary, a chrome budget of two pinned rows and 96px, and the stranger test written into ia.ts as a standing gate, enforced by a CI test and by an Argon review pass on structure PRs. Picks becomes commitment only: Top Signals moves to Scanner, and the Daily Card gains a gate receipt and a near-miss zone instead of a loosened gate.

### What changes when implemented

- **Names settle.** Top-level nav item becomes Scanner (not Odds Terminal); the /ev tab becomes Odds Screen; the /results tab becomes Settled Bets (not Ledger); /picks/history becomes Past Cards. "Cockpit" and "All projections" are banned from user-facing headers. ResearchTabs is deleted.
- **Picks holds two views only.** Today's Card at /picks (/cheat-sheet aliases there) and Past Cards. The Top Signals board moves to Scanner as Live Candidates, or folds into Prop Research as its default ranked feed. It gets no graded record of its own; candidate boards carry a permanent stamp: "Live candidate ranking, ungraded. Only plays promoted to Today's Card are graded in Results."
- **One record, not two.** Results becomes the canonical graded ledger with a population selector (Official Daily Card at 1u flat as default, All Tracked Paper, +EV Alerts). Past Cards is a daily archive that links into it.
- **The Daily Card on thin days.** Zone 1 always shows a gate receipt: how many official plays passed, out of how many candidates scanned, across which sports. Zone 2, below a hard divider labeled "Shadow Monitoring, Near-Miss Candidates (Not Official Plays)", shows up to 5 tracked or confluence rows, each badged with the exact hold reason (for example, model in shadow calibration, or 3 of 4 reference books) and a link into Scanner. The research gate itself does not move. The 30-minute logging floor stays for both the logging job and card admission.
- **Tiers get one owner.** Only the backend commitment (Official vs Tracked) keeps the word "Tier" (Pick Tier). The candidate selector becomes Signal Type (`?type=`), the score grade becomes Score Band (`?band=`), with a backward-compatible shim for old `?tier=` links. The Daily Card shows the numeric Beezy Score but never the STRONG / LEAN / WATCH text bands. The six tier definitions are adopted as exact reader-facing sentences (Candidate, Confluence, Tracked, Official, +EV Outlier, Beezy Score).
- **Filter and state rules apply everywhere in Scanner.** "Market" always means the stat being priced; model selectors are "System"; row origin is "Source". Any default-on population gate renders as a named preset chip, counts in the active-filter badge, and clears with Clear. Every filtered list shows "Showing X of Y". Filter state lives in URL parameters; switching leagues on Projections preserves shared filters instead of wiping them. Legacy `?tier=` and `?result=` params stop being honored on Scanner routes.
- **Sorts get honest labels and defaults.** The /edge sort labeled "BEST +EV" that actually sorted flagged-first is ruled a defect: /edge defaults to Beezy Score descending with Net EV % as a true numeric sort and a visible Source filter. Odds Screen defaults to edge order over actionable rows; Projections to census order grouped by game; Game Lines to slate order with the main-line trio per game.
- **Chrome and mobile.** Pinned chrome drops from about 131px across three rows to at most 92px across two. LiveTicker leaves the sticky stack and becomes an inline strip. At most two control rows precede data on any Scanner page. The freed BottomNav slot goes to Daily Card (Home, Scanner, Daily Card, Results, Menu); Learn goes to the top of the menu drawer, and BottomNav plus the drawer together must reach every destination.
- **The outlier gate closes.** `disp` joins the served payload and the frontend enforces the same 0.06 cap as the backend, so the site and the backend run one outlier definition. This is the same field the ladders backend PR computes.
- **Two bigger doors, sequenced.** A prop's canonical home is its market (league plus stat). Player entity search is built first (T-4): one search returns a player's lines across books, projections, and best bet per market. League stat category pills come second (T-2).
- **Modes after the audit.** The /ev mode set is five: +EV Scanner, Market Outliers, Arbitrage, Middles, Alt Ladders. SGP Proxies is deleted as a mode (a construction format, not an analytical question). Note this deletes the /ev surface only; the SGP engine work in PRs #248 and #255, real line mates included, is untouched.
- **Warning badges become pipeline tags.** "UNVALIDATED" and "PAPER MODE" badges on primary cards are replaced with factual tags (Candidate, Model Estimate / Candidate, Market Scan), with the paper-ledger legal copy kept once in the footer and the Results header.

### The build it implies

Already done: ia.ts exists and anchors route matching and tests; the alignment pass (PR #254) shipped truthful labels, the started-play visibility fix, the Results Daily Picks filter, and winter bets in Results; the Tools deletion (PR #253) already struck that section in production.

1. **ia.ts amendment pass.** Paste the ruling's amendment block, update SECTIONS and NAV naming, add the pipeline stage and stranger question fields, and extend `tests/ia.test.ts` into the CI gate. About half a day to 1 day.
2. **Picks restructure.** Move the candidate board to Scanner, land /picks on Today's Card, alias /cheat-sheet, rename history to Past Cards, and merge the two records behind the Results population selector. About 1 to 2 days.
3. **Vocabulary and state pass.** Market / System / Source labels, preset chips, Showing X of Y, honest sort labels and defaults, URL parameter standard, the `?type=` / `?band=` split with shim, param preservation on league switch. About 1 to 2 days across surfaces.
4. **Gate receipt and near-miss zone.** The receipt is a display of counts the pipeline already knows; the near-miss zone needs each held row's reason surfaced from the gate, which is the fiddly part. About 1 day.
5. **Chrome and mobile.** Two-row budget, un-sticky LiveTicker, control-row budget, BottomNav slot, drawer parity. About 1 day plus half a day for mobile.
6. **Drill path and ResearchTabs deletion.** Projections rows deep-link into the /edge inspector; the duplicate tab strip is removed. About half a day to 1 day.
7. **`disp` in the payload.** Shared with the ladders backend PR (Section 1, item 1); counted there, not double-counted here.
8. **Deferred doors.** Player entity search (T-4), about 2 to 3 days, then stat pills (T-2), about half a day to 1 day. The inline ladder expansion from the hybrid seam rides on the ladders v1 card and is counted in Section 1.

Core program: about one and a half to two weeks. T-4 is a separate slot after the core.

### Tensions and interactions

- **This reverses work that landed this morning.** PR #254 shipped the alignment pass with Top Signals in Picks, deliberately, because the placement question was open. Q5(b) now answers it the other way. The labels, stamps, and Results filter from #254 survive; the board's home does not. Ratifying means spending a second build on the same surface within days.
- **The gate receipt makes thinness the headline.** Measured on Nov 12, the boards produced exactly one substance-official play all day. The ruling's answer to thinness is honesty, not volume: the receipt prints that number (0 or 1 of roughly two thousand candidates) at the top of the card every day, and the near-miss zone becomes the visible substance of the page on most days. The safeguards are the hard divider, the "Not Official Plays" label, and per-row hold reasons. Ratify this knowing the Daily Card's public face is, most days, a funnel with very little at the bottom of it. The alternative, loosening the gate, was measured and rejected in the picks pass and Argon holds it closed here too.
- **The Argon PR review gate is a standing process cost.** Q6(c) makes Argon the pre-merge reviewer for any PR touching routes, tabs, modes, badges, or filter presets, on top of the automated CI gate. That is a consult per structure PR, indefinitely. It is cheap per instance and it is also a permanent dependency in the merge path; ratify it as a process commitment, not a one-time fix.
- **The ladders exception.** As noted in Section 1, Alt Ladders survives the mode principle only through the hybrid seam: inline expansion under the parent prop in Odds Screen and Prop Research, plus the /ev mode redefined as a slate-wide dislocation scan, both rendering the same LadderCard. Ratifying the seam means accepting one mode whose existence is justified by its question rather than its form, with the guard that the two surfaces never overlap jobs.
- **Warning-badge removal cuts against the pre-launch caution posture.** Replacing UNVALIDATED badges with neutral pipeline tags is a deliberate honesty trade: the tags say what a row is (a candidate, a model estimate) instead of warning what it is not, with the legal copy consolidated to the footer and Results header. Pre-launch framing elsewhere is unchanged, but this is the one place the ruling makes the surfaces read more confident, and it should be a conscious yes.

---

## Ratification list

One line each. Answer per item: ratify as-is, amend, or reject.

**Ladders**
1. Ratify the split job: research and price comparison by default, VERIFIED DISLOCATION badge only past the 4-book, dispersion, freshness, and net-EV gates.
2. Ratify the claim rules: Net EV net of rung vig, noise floors of +2.5% (yards) and +5.0% (counts), the payout premium badge for milestones, and the permanent ban on the word "mispriced".
3. Ratify prices-only treatment under the 4-book floor, with the "N/4 ref books" pill and no estimated fair fallback anywhere.
4. Ratify the backend v1 set (timestamps, pre-cap eligibility, group-atomic cap, dirt flags) as a single prerequisite PR; curve points deferred to v1.1; per-rung model probability feed rejected for good.
5. Pick the Alt Ladders default feed: (a) this ruling's Two-Sided Ladders at 4+ books including research cards, or (b) the structure ruling's verified dislocations only, all ladders behind a toggle.
6. Ratify NFL-only v1 scope, the six-market order, and removal of the scalar curve fallback from the fair source default.

**Decisions routes**
7. Ratify the kills: support triage (D10), bet-slip verification (D11), and promo grading (D12) closed, re-proposable only on the stated conditions.
8. Ratify the D7 deferral: no shadow runner now; reopening requires Arm T passing on the full corpus plus production injury-report ingestion, then a 60-day read-only shadow.
9. Ratify N1, the ladder identity adjudicator, standalone, at the tightened 0.95 gate behind deterministic rung matching and the 500-label fixture.
10. Ratify N2 and N6 folded into Build #2's single batched call, N2 at the 0.75 trigger, N6 shadow-only behind its fixture.
11. Ratify N3, the internal research-claim auditor, as a standalone tool that blocks flagged packets and never auto-repairs.
12. Ratify N5, the correction sentinel, shadow-only, quarantine-and-reinstate mechanics as specified, behind its fixture and 60-day shadow bars.
13. Ratify the N4 kill with its consequence: surface auditing is funded as deterministic tests inside the structure program (Decision 20), not as a Decisions route.
14. Ratify the queue order: fixtures and input capture first, Build #1 before Build #2, N3 in parallel, N1 and N5 behind Build #3.

**Product structure**
15. Ratify moving Top Signals out of Picks into Scanner as Live Candidates, Picks reduced to Today's Card and Past Cards, accepting the partial reversal of PR #254.
16. Ratify no graded record for Top Signals, with the permanent ungraded stamp on candidate boards.
17. Ratify the honest Daily Card: gate receipt always on, near-miss zone with named hold reasons on thin slates, research gate and 30-minute floor unchanged.
18. Ratify the tier settlement: Pick Tier as the only "tier", Signal Type and Score Band renames with the `?tier=` shim, numeric score only on the Daily Card, and the six reader-facing definitions as written.
19. Ratify the filter, state, chrome, and mobile rules as a block: vocabulary (Market, System, Source), preset chips, Showing X of Y, URL state, two-row 96px chrome budget, un-sticky LiveTicker, Daily Card in the BottomNav slot, Learn in the drawer.
20. Ratify the stranger test as a standing gate: the `tests/ia.test.ts` CI enforcement plus an Argon review pass on every structure PR before merge.
21. Ratify the ladders hybrid seam: one LadderCard component serving both the inline prop expansion and the /ev dislocation mode, with the non-overlap guard.
22. Ratify the remaining structure items as a block: sibling Props and Projections with the drill path, ResearchTabs deleted, one canonical record at Results with the population selector, pipeline tags replacing warning badges, SGP Proxies mode deleted, and T-4 player search built before T-2 stat pills.

---
RATIFIED: Luc approved all 22 decisions as written, Nov 13, 2026 (~12:36 CT), and directed building to start. Decision 5 composition (stated to Luc in chat, overridable): the IA/ladders shared guard wins the default feed (VERIFIED DISLOCATION only), with the ladders ruling's segmented control intact as the view control (Two-Sided Curves default segment; wider sets behind the toggles). Decision 15 ratified knowingly (partial reversal of PR #254's placement). Builds launched Nov 13: ladders v1, IA implementation, Decisions queue.
