# Picks surfaces alignment pass — 2026-11-12

Luc's verdict (Nov 12, 2026, ~23:42–23:44 CT): the Daily Card and Top Signals are "muddy as to what's what", Graded History raises "graded history of what?", the Daily Card hides plays after games start and "has still been tight on picks", the Results tab should be leveraged with a Daily Picks filter, tiers of signals are murky, and the page that shows recent picks next to the daily card looks good and must not be regressed.

---

## THE MAP (read this first)

This map does not invent a new architecture. The site already declares one: `beezy-vip/lib/ia.ts`, "the ONE place that says which pages exist" — five questions, five sections. The map below is a reconciliation in three parts: **what ia.ts declares**, **where the implemented surfaces drift from it**, and **what ia.ts never defines at all** (the signal tiers), filled in from the code that actually runs.

### What ia.ts declares

- **Picks** answers "what does the model say today?" and contains exactly three tabs: `/cheat-sheet` (Daily Card: every official play), `/picks` (top signals, all sports), `/picks/history` ("those plays, graded"). Its stated rule: **"Picks is the tracked, graded record; unvalidated estimates live in the Scanner."**
- **Results** answers "what happened, and is it real?": `/results` (the ledger) plus analytics and models.
- **Scanner** (`/ev`, `/ev/projections`, `/ev/games`, `/edge`) is where unvalidated estimates are supposed to live. **Home** is "proof, nothing else."

### The populations (tiers) — undefined in ia.ts, defined here from the code

ia.ts names the pages but never the things on them. These are the populations the engines actually emit, in pipeline order: a **candidate** is anything scored today; a **commitment** is the subset the official gate stamps as a play; the **record** is those commitments graded.

| Population | One-sentence definition | Gate (as the code runs it) | Where it surfaces | Graded? |
|---|---|---|---|---|
| **Board row / candidate** | Any player prop the projection engines scored today with a real line and a US-book price. | Projection row with a line, a side, score > 0, non-offshore book. | Sport boards, Top Signals pool | No |
| **Confluence row** | A candidate where the model and the market independently like the same side. | `confluence` true, not edge-capped | Boards, Top Signals | Only via the tiers below |
| **Tracked pick** (winter sports) | A confluence pick the system logs on paper and settles, which did not clear the official gate. | Backend `ev/model_picks.qualifies` → tier `tracked`: real line/price, ≥30 min to start; logged as a `PROPS` ledger bet, quarter-Kelly sized on the blended probability (a zero-edge blend sizes to 0 and stays a monitoring row) | Mostly invisible before this pass (see findings) | Yes — settled in the ledger; visible publicly only when stake > 0 |
| **Official play** | The commitment: a pick that cleared the full official gate, fit to be the day's card and the public record. | Winter (backend verdict, site reads the stamp): confluence + ≥4 books + market EV 3–10% + model edge ≥1.5% + Beezy Score ≥40, **plus** the stat is on the measured-signal allowlist (NBA threes/rebounds, NHL saves; NFL: none since Nov 10), no sharp book against the side, blended EV ≥2.5%. MLB: a validated-system bet at 3–10% edge with score ≥68 | Daily Card, Top Signals (Official tier), Discord (winter officials only) | Yes — flat 1 unit, Graded History + Results |
| **+EV outlier** | One book's price is out of line with the pack; no model agreement required. | Backend: ≥3 books, cross-book dispersion ≤0.06, market EV 2.5–15%, not an official play. (The site's copy of this gate omits the dispersion check — the served payload carries no dispersion field; finding D6.) | Top Signals (Outliers tier), the /ev Outliers mode, Results (as `EV` system alerts) | The scanner's alerts are paper-tracked in Results; board rows shown on Top Signals are not graded as shown |
| **Beezy Score tiers** | A strength grade for one flagged price, not a population: **STRONG** ≥70, **LEAN** 45–69, **WATCH** <45. Not a win probability. | `lib/beezy-score.ts` (edge ≤60 pts, consensus ≤20, hit probability ≤20) | Score chips and filters on boards, Top Signals, Daily Card | n/a (labels, not picks) |

Two naming collisions the reader currently has to survive: **"tier" names three different things** — the backend pick tier (official / tracked), the Top Signals population selector (All actionable / Official / Outliers), and the Beezy Score tier (STRONG / LEAN / WATCH) — and on /picks the last two share the same `?tier=` URL parameter. **"Results" and "Graded History" are two different records** (below), not one surface under two names.

### The surfaces

| Surface | What it is, in one sentence | Population that feeds it | Its record lives in |
|---|---|---|---|
| **Daily Card** — `/cheat-sheet` | Today's commitments: every official play, no count cap, no filler. | Official plays only: ledger-logged officials (with results once graded) + official board rows not yet logged | Graded History (by day) and Results (Daily Picks filter) |
| **Top Signals** — `/picks` | The candidate board: the ten highest-scored plays across all sports right now, ranked by Beezy Score, defaulting to the actionable subset (officials + outliers inside that ten). | Candidates: tracked MLB ledger bets (+EV alerts included) + winter board rows. Winter `PROPS` ledger bets are deliberately excluded — winter sports appear only as board rows | None of its own — see finding D1 |
| **Graded History** — `/picks/history` | The Daily Card's record: each past day's official plays, one row per prop, graded at a flat 1 unit. | Exactly the Daily Card population, rebuilt per day from ledger bets by the same `buildDailyCard` function | It is the record |
| **Results** — `/results` | The staked paper ledger: every settled paper bet (MLB model systems at Kelly stakes, +EV alerts at flat $100), P&L in dollars. | All settled ledger bets in the API's default (MLB) fetch — winter `PROPS` bets were not loaded at all before this pass | It is the record |
| **Recent graded plays** — home page `/` | The last six settled plays, shown under the Command Center's "Today's top plays" on the home page. **This is the layout Luc likes (recent picks next to today's card); it is a preserved constraint — this pass does not touch the home page or the arrangement of the Daily Card page.** | Settled ledger bets (all systems) | Links to Results |

### How it connects

Board rows → (confluence) → **tracked picks** logged on paper → (official gate) → **official plays** → **Daily Card** (today) → **Graded History** (past days, flat 1u) and **Results → Daily Picks** (same plays inside the staked ledger). Top Signals hangs off the side of step one: it ranks candidates, it is not a commitment and has no record of its own. Results is the ledger underneath everything; Graded History is the one slice of it that answers "how is the Daily Card doing?"

### Where the implementation drifts from ia.ts (the headline findings)

- **D1 (= F1) — Top Signals has no record, and ia.ts's own wording blurs whose record Graded History is.** ia.ts lists history as "(those plays, graded)" inside a section whose plays include Top Signals; in the code, Graded History grades **only the Daily Card's** official plays. Top Signals' ranked lists are never snapshotted or graded as shown. The page now says so in place; whether Top Signals should get its own graded record is an open question for Luc (Q1 below).
- **D2 — Picks carries unvalidated estimates, against ia.ts's stated rule.** "Unvalidated estimates live in the Scanner", but /picks (a Picks tab) is full of unvalidated projection rows, marked with SHADOW / UNVALIDATED chips to compensate. The chips were also wrong in places (D4/D5, fixed in this pass). Moving the board itself into the Scanner is a product decision, not taken here (Q2).

- **D3 — the commitment evaporates at game start.** A board-sourced official play leaves the Daily Card the moment its game starts (mechanism in the audit section); only the copy the hourly logging job already wrote to the ledger survives. The card shown at 6pm is not necessarily the card of record at 9pm.
- **D4 — the same row wears two contradictory labels.** A winter official play on Top Signals shows an "Official play" chip and, next to it, "SHADOW · CALIBRATING — not tracked in the public results yet". It is in fact logged, staked on paper, and graded in Graded History.
- **D5 — the /picks footnote is wrong.** It says NFL/NHL/NBA rows "are not tracked in the public results yet". Official and tracked winter rows have been paper-tracked and graded since Nov 2, 2026; only plain board rows are untracked.
- **D6 — the site's outlier gate is weaker than the backend's.** Python's Tier-2 gate includes a dispersion ceiling (≤0.06); the TypeScript copy omits it because the served row type carries no dispersion field. Outliers on the site are therefore a superset of the backend's.
- **D7 — a stale gate in the site's own documentation.** `lib/top-picks.ts` described the winter official gate with a Beezy Score cut of 68; the backend calibrated that cut to 40 on 2026-11-09 (the 68 cut admitted nothing). Behavior was safe (the site reads the backend's tier stamp), but anyone reading the site code got the wrong gate. Fixed as a comment in this pass.
- **D8 — Results could not answer the Daily Card question.** The winter half of the card never reached /results at all, and no population filter existed. This pass adds the Daily Picks filter and the winter fetch behind it.

---

## AUDIT DETAIL

### Routes, components, loaders

- **Daily Card**: `app/cheat-sheet/page.tsx` (server; loads via `loadTopPlayerPicks`) + `app/cheat-sheet/cheat-sheet-client.tsx` (card UI, `PickCard`). Population: `todaysDailyCard(ledger, projected)` in `lib/top-picks-data.ts` — `dailyPlaysFromBets(ledger)` merged with unlogged official board rows, deduped by the backend `row_key`, run through `buildDailyCard`.
- **Top Signals**: `app/picks/page.tsx` + `components/picks/top-picks-table.tsx`. Population: `loadTopPlayerPicks(date).candidates` = `rankTopPicks([...topFromBets(mlbToday), ...projected], 1000)`, where `mlbToday` excludes `PROPS` bets, then `filterTopPicks` (top 10 after filters), then the tier selector cuts to officials ∪ outliers by default.
- **Graded History**: `app/picks/history/page.tsx` + `history-table.tsx` (reuses `TopPicksTable` per day). Population: `loadDailyPlaysHistory(dates)` → per date, `dailyPlaysFromBets(loadLedgerBets(date))`, days with no plays dropped, today excluded.
- **Results**: `app/results/page.tsx` + `results-client.tsx`. Population: `apiGetPicks({ status: 'settled', limit: 500 })` (API default sport = MLB) + `apiGetStats()` by-system totals + the season bankroll curve. Filters before this pass: system, result, `?date=`, sort. P&L is real paper stakes (models Kelly-sized, EV flat $100), not flat units.
- **Home**: `app/page.tsx` → `CommandCenter` ("Today's top plays": today's unsettled picks + the +EV feed) and `components/landing/recent-picks-table.tsx` ("Recent graded plays": `apiGetRecentSettled(60)`, first 6 after book-collapsing). Untouched by this pass.

### What each row actually is (as-found definitions)

- **A "pick" on Top Signals** is one of three different objects wearing one row format: a tracked MLB ledger bet (model system or `EV` alert, `fromBet`), or a winter board row (`fromProjection`, `tracked: false` even when the backend has logged that same prop as a tracked or official `PROPS` bet — the two representations are linked only on the Daily Card path, by `row_key`).
- **A "top signal"** is a rank, not a kind: top 10 of the filtered candidate pool by Beezy Score (ties: edge, then tracked-first, then key). The "Official Plays Only" tier shows the officials *inside that ten*, which is not the same list as the Daily Card when more than ten candidates outscore an official.
- **An official play** is `isOfficialCardPlay` (`lib/top-picks.ts:158`): winter → `tier === 'official'` (the backend stamp; the gate itself is `ev/model_picks.py:qualifies` on top of `ev/daily_card.py:is_official_card_play`); MLB → edge 3–10%, score ≥68, `validated !== false`.
- **A grade** is the settler's result on the logged bet, expressed two ways: flat 1 unit in Graded History (`recordOf` / `flatUnits` in `lib/top-picks.ts`), dollars at paper stakes in Results.

### The hiding mechanism (exact)

`lib/top-picks.ts`, `fromProjection`: `if (r.mins_to_start != null && r.mins_to_start <= 0) return null // already started`. Every board row is dropped at game start, so an official play that exists only as a board row (not yet written to the ledger by the hourly `model_picks` job) vanishes from both Top Signals and the Daily Card at first pitch/kickoff/puck drop. Ledger-logged plays survive (`dailyPlaysFromBets` has no clock filter and carries the result). Compounding it on the backend: `model_picks` only logs a pick at ≥30 minutes to start (`MIN_MINS_TO_START = 30`), so a play that first qualifies inside the last half hour can never be logged at all — backend behavior, noted here, not changed by this pass.

### Thinness, measured (Nov 12, 2026, 23:46 CT)

Measured from the banked board archives (`EVSweep/{sport}_props/archive/2026-11-12.json` — each board's last pre-game state) by replaying the repo's own `ev.model_picks.qualifies`:

- Board rows today: NFL 79 (one game), NHL 1,447, NBA 575.
- Official plays on substance (the full gate with only the two clock filters removed): **1 all day across all three sports** — Jaden McDaniels, rebounds Under 5.5 (DAL@MIN), in a game that had already started at measure time; its last archived snapshot sat 2.6 minutes before tip.
- The logging job's heartbeat at 23:42 CT: 35 tracked picks selected across the three sports, **0 official**.
- Read: the card is thin mainly because the gate is tight (one official on a full three-sport day) — that is a research parameter and this pass does not loosen it. The vanish-at-start mechanism is the secondary cause: it guarantees the card can only shrink as games start, and tonight's single official was exactly the kind of play it erases from the board path.

---

---

## WHAT THIS PASS CHANGED (PR #250 — https://github.com/lmaynor/mlb-betting/pull/250, open, unmerged)

**1. The visibility fix (Daily Card).** `fromProjection` (`lib/top-picks.ts`) gains an opt-in: with `{ includeStarted: true }` a started game’s row maps with `started: true` instead of returning null. `loadTopPlayerPicks` (`lib/top-picks-data.ts`) maps the boards twice — the Top Signals candidates keep the default pre-start behavior; the Daily Card path uses the inclusive mapping. A started official play therefore stays on the card at its last pre-start price, and `PickCard` shows a **STARTED · GRADED AT FINAL** chip until the ledger copy (same `row_key`) takes over with the graded result. Selection is untouched: no gate, threshold, or ranking changed. **Top Signals deliberately keeps vanishing at start** — it is a live shopping board and a started game’s price is not bettable; the difference is now stated on the page itself ("Rows leave this board when their game starts; the Daily Card keeps its plays").

**2. Labels and definitions, in place.**
- Top Signals: a per-tier definition line under the header (what the ten are; what the Official tier is; what an outlier is), the tier chip renamed "Official Plays (Daily Card)", and the false footnote (D5) replaced with the actual tracking rules per row stamp.
- `TopPicksTable` source chips are now truthful per row: a board row stamped official shows **DAILY PLAY · PAPER**, stamped tracked shows **TRACKED · PAPER**, and only an unstamped row shows SHADOW · CALIBRATING (fixes D4).
- Daily Card: the visible heading now says "Daily Card" (was "Daily plays"); the score legend’s WATCH line no longer claims watch rows are "listed for reference" on a card they can never make; the sidebar links to Results filtered to Daily Picks.
- Graded History: a subhead names the population ("The Daily Card's record… Top Signals are not graded here") and the footer cross-links the Results Daily Picks view.

**3. Results as the graded-history home (fixes D8).** `/results` gains a **Population** filter — All bets / **Daily Picks** — also reachable as `/results?population=daily` (the Daily Card and Graded History link straight to it). The page now also fetches settled winter `PROPS` bets and computes the Daily Picks set server-side with `dailyBetsFromLedger` (new export in `lib/top-picks-data.ts`: bets grouped by day, run through the same `dailyPlaysFromBets` rules Graded History uses, so the two surfaces cannot disagree). In Daily Picks mode the all-ledger summaries (metric strip, season curve, per-system tables) hide rather than describe a population they don't cover; rows that were Daily Card plays carry a "Daily Card" marker (linking to Graded History) in both populations, on desktop and mobile.

**4. Documentation fix (D7).** The `isOfficialCardPlay` comment in `lib/top-picks.ts` now states the real winter gate (score ≥40 per `ev/daily_card.py`, calibrated 2026-11-09, plus the Python-only signal/blend/sharp checks). Comment only.

**Preserved layouts.** The home page is untouched, and the Daily Card page keeps its exact arrangement (card column + sidebar) — changes there are one chip inside the existing pick card, one heading word, and copy inside existing boxes.

## VERIFICATION (all runs mine, 2026-11-13 ~00:05–00:25 CT)

- Full jest: **79 suites, 1,217 tests — 1,209 passed, 7 skipped, 1 failed**. The one failure is `tests/odds-screen.test.ts` in the full run; run standalone it passes **54/54** — the known `computeMiddles` timing flake, not a regression (baseline before this pass: 78 suites / 1,211 tests; the +1 suite / +6 tests are this pass's additions).
- `npx tsc --noEmit`: clean. `npx eslint` on every touched file: clean.
- Behavior checks, traced in tests: a started official board row survives into `todaysDailyCard` with `started: true` and is displaced by its logged bet on the shared key (`tests/daily-plays.test.tsx`); `fromProjection` default still drops started rows while the opt-in keeps tier + started flag (`tests/top-picks.test.ts`); the Daily Card **renders** "STARTED · GRADED AT FINAL" for a started ungraded play and the WIN tag once graded (`tests/cheat-sheet-panel.test.tsx`); Results with `?population=daily` shows only the daily bet and hides the non-daily one, and the default view marks daily rows (`tests/results-population.test.tsx`).

## OPEN QUESTIONS FOR LUC (not guessed, not built)

- **Q1 — Should Top Signals get its own graded record?** Today nothing snapshots the daily top-ten lists, so their quality is unanswerable. Grading them means a new daily snapshot + settler path. The pages now state plainly that they are not graded; whether they should be is a product call.
- **Q2 — Does the Top Signals board belong in Picks at all?** ia.ts's rule puts unvalidated estimates in the Scanner, but /picks is a Picks tab built mostly of them. This pass made the labels honest in place; moving the surface (or splitting tracked rows from board rows) is a bigger IA decision.
- **Q3 — The site's outlier gate can't match the backend's** (D6): the served projection payload carries no dispersion field, so the site's +EV Outlier set is a superset of Python's Tier 2. Closing it needs `disp` added to the served row (backend change), then a one-line gate fix in `isEvOutlier`.
- **Q4 — A play that first qualifies inside the last 30 minutes can never be logged** (backend `MIN_MINS_TO_START = 30` in `ev/model_picks.py`). With this pass it still shows on the card while its game runs (board path), but if it was never logged it leaves no graded record. Lowering that floor is a research/infra parameter, not touched here.
- **Q5 — "Tier" still names three things** (backend pick tier, the /picks `?tier=` population selector, and the score-tier filter that shares the same URL parameter). The labels now disambiguate for readers ("Official Plays (Daily Card)" vs STRONG/LEAN/WATCH), but renaming the URL parameter would break old links; left as-is deliberately.

## PROCESS NOTE

Code was written via `agy-coder` (gemini-3.8-flash-high) in three scoped steps and every diff reviewed line by line; all verification above was run by me, not taken from the coder's reports. Two coder defects were caught in review and repaired by hand: a `.map(fromProjection)` call that the new two-argument signature silently broke (fixed to an explicit lambda; caught by tsc), and test files whose late-arriving writes replaced my versions with a set containing a syntax error (repaired; the surviving tests assert the same behaviors and pass). The coder's initial completion report also claimed tests that did not yet exist on disk — every claim in the verification section traces to a run I executed.
