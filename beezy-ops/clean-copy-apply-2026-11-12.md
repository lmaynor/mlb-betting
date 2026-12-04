# Clean-copy review applied — PR #247 (Nov 12, 2026)

**Result: PR #247 is OPEN against main, not merged (Luc merges).**
https://github.com/lmaynor/mlb-betting/pull/247

- Branch: `feat/clean-copy-cuts`, created from main's real head `5aa3ddd0486dc9ea7d749d99782faf4453306562` (PR #246's merge, confirmed through the connector's `list_commits`; the local clone's origin/main pointer was stale, so the local branch was built on local commit `2f7812d`, whose tree is the merged tree — spot-verified byte-identical against remote main on `beezy-vip/app/error.tsx` before pushing).
- Local commit: `19ccea46f796ffd22f29e0edb8b468740d951d6b` ("Clean-copy pass: apply the approved clean-copy review (24 cuts, 30 rewrites)").
- Pushed via the GitHub connector snapshot route: remote head `c594852b485bb902e267e4de653357a689426e85`, same content (read-back of `app/error.tsx` on the branch matches the local file exactly). Sync record saved at `~/workspace/clean-copy-apply-wt.muse-github-snapshot-sync.json`.
- PR read-back: state open, draft false, merged false, head `feat/clean-copy-cuts` @ `c594852b485b`, base `main` @ `5aa3ddd0486d`, 38 changed files, +63 / −87, 1 commit.

## Per-item accounting — reconciles to 24 CUTs + 30 rewrites

Applied = the finding's proposed text used verbatim, or the string/element removed as directed. Nothing was improvised: every edit below traces to a finding in `~/workspace/beezy/clean-copy-review-2026-11-12.md` / `~/workspace/beezy/clean-copy-work/findings-*.md`.

### CUT entries — 24 of 24 applied

Surface 1 — Edge/Cockpit (3):
1. `app/edge/edge-client.tsx:948` — "Prop Research" H1 title tooltip removed.
2. `app/edge/edge-client.tsx:1025` — title "Jump to the top pick" removed.
3. `app/edge/edge-client.tsx:1193` — title "Open this pick" removed.

Surface 2 — EV/Games (6):
4. `app/ev/games/best-board.tsx:229` — title "Open the card (or double-click the row)" removed.
5. `app/ev/games/game-detail.tsx:110` — chip tooltip "Prices are market data; the model is an estimate with no tested edge." removed.
6. `app/ev/odds-filters.tsx:226` — NEAR ARBS pill title removed.
7. `app/ev/odds-results.tsx:219` — "Outlier book" header title removed.
8. `app/ev/odds-results.tsx:240` — "Best action" header title removed.
9. `app/ev/odds-results.tsx:~290` — empty-state body "No book has posted player props for the games on the board yet." removed; the local `Empty` component's `body` prop became optional (rendered only when present), which is the CUT's inherent element handling — all other call sites pass a body and render unchanged.

Surface 3 — Tools/member (3):
10. `app/tools/page.tsx:32` — "3 free calculators · 2 Pro dashboards · 1 coming soon" span removed.
11. `app/tools/clv-tracker/clv-client.tsx:190` — H1 title removed.
12. `app/results/results-client.tsx:588` — checkbox label title removed.

Surface 4 — Public/shared (12: ten standalone + the two grouped patterns counted once each, per the review's convention):
13. `app/cheat-sheet/cheat-sheet-client.tsx:267` — history link title removed.
14. `app/compare/oddsjam-alternative/page.tsx:71` — vendor-date sentence removed; the "beezy.fyi pricing" link kept, as directed.
15. `app/error.tsx:6` — "An error occurred. Please try again." paragraph removed (heading + button carry the state).
16. `app/not-found.tsx:9` — "The page you're looking for doesn't exist or has moved." paragraph removed.
17. `app/signup/page.tsx:42` — "Paid access launches when systems clear the 200-bet gate." paragraph removed (also a pattern-3 instance; counted here only).
18. `components/landing/pricing.tsx:176` — PRE_LAUNCH note block removed (also a pattern-1 and pattern-3 instance; counted here only).
19. `components/layout/install-app-button.tsx:137` — button title removed (button text and aria-label kept).
20. `components/picks/filter-bar.tsx:205` — ONLY button title removed (aria-label "Only +EV alerts" kept).
21. `components/picks/sport-projections-board.tsx:200` — footer paragraph removed. **Partial:** the finding's conditional rider ("keep the last sentence if it moves into the empty/status line") was not executed — the board's status and empty lines are caller-supplied props and no in-component status line covers the mixed-rows state the sentence describes, so there was nowhere verbatim-safe to move it. The CUT itself is applied in full.
22. `components/picks/sport-projections-board.tsx:242` — detail-panel note "Unvalidated model output. Paper only, not in the public results." removed (also a pattern-1 instance; counted here only).
23. **Grouped pattern 1** — the repeated unvalidated/paper disclaimer. Long-form badge titles removed, visible badges kept: `components/landing/recent-picks-table.tsx:73`, `components/picks/picks-table.tsx:124` (UnvalidatedTag), `components/picks/top-picks-table.tsx:82`, `components/picks/top-picks-table.tsx:85`, `components/picks/sport-board-page.tsx:91`. Plus `components/models/projection-model-detail.tsx:159`: the trailing "Paper mode." tag removed; the paragraph's unique content (no graded history published, no win rate or ROI to show) kept as that page's one note. Kept deliberately, per the findings themselves: `components/picks/market-prices.tsx:52` (the findings pass it as the canonical instance for its section) and the `app/models/page.tsx` Training Methodology note (the findings' per-file section passes it). Kept on the pattern's own "one note per surface" rule: `components/picks/system-page.tsx:102` ("not tracked in the public results") — the system page's only statement of the fact, in stat-line position among the counts it qualifies.
24. **Grouped pattern 2** — the "this number does not mean what you fear" repeats. Repeat clauses removed: `components/picks/system-methodology.tsx:71` (sentence after `{live.method}.`), `components/picks/systems-table.tsx:66` (final sentence of the LIVE MAE header title), `components/models/projection-model-detail.tsx:132` (sentence removed; the paragraph now renders only when live data exists, carrying the method line). Kept per the findings: the canonical legends `components/ui/edge-ev-legend.tsx` and `components/ui/score-legend.tsx` untouched, and `components/picks/system-methodology.tsx:82` (the BLEND c title — the sole statement of the blend-vs-tradable distinction on that component, "kept in the group count only"). The pattern's one concrete rewrite is item R28 below.

Composition note (one sentence, for audit): the review's Surface-4 tally reached 12 cuts via 11 standalone items including the odds-boost article CUT plus pattern 1 grouped; this ledger reaches the same 12 via 10 standalone items plus both grouped patterns, with the article item held out by the scope exclusion below. Same total, no item double-counted, no edit made that a finding does not direct.

### Rewrite entries — 29 of 30 applied, 1 held out by scope

Surface 1 — Edge/Cockpit (8):
- R1 `app/edge/cockpit.tsx:389` → "No game log is available for this player and stat yet."
- R2 `app/edge/cockpit.tsx:318` → "{label}: {last 3} over the last 3 games vs {prior} before that." — applied to the takeaway and to the sparkline's aria-label (which carried the same verdict, as the finding notes). The no-prior variant renders "{label}." with the verdict removed by the same construction. The TREND stat pill (label + % value + color) is untouched: the findings explicitly clear it as a label for a computed value. The `trend`/`trendColor` variables remain in use by that pill.
- R3 `app/edge/cockpit.tsx:454` → "No Statcast batted-ball charts for this player today."
- R4 `app/edge/cockpit.tsx:613` → "This page retries every minute."
- R5 `app/edge/edge-client.tsx:222` → "Cleared the {line} line in {overCount} of {games} ({pct}%)." — the " — {trend}" clause removed in both the with-line and no-line variants, as the finding directs; the computation that existed only to produce the verdict (`n3`/`f3`/`l3`/`trend`) was removed with it.
- R6 `app/edge/edge-client.tsx:436` → "Lives {spot}."
- R7 `app/edge/shot-chart.tsx:521` → "The shot chart could not be loaded."
- R8 `app/edge/shot-chart.tsx:481` → third sentence removed.

Surface 2 — EV/Games (10):
- R9 `app/ev/games/best-board.tsx:54` → "Since the board first saw this game."
- R10 `app/ev/games/best-board.tsx:~146` → "Game-line prices are not published yet. Check back shortly."
- R11 `app/ev/games/best-board.tsx:148` → "No book has posted game lines for this slate yet."
- R12 `app/ev/games/best-board.tsx:158` → "Nothing clears the bar right now."
- R13 `app/ev/games/game-detail.tsx:~230` → "Pinnacle is a reference, never a place to bet. Lines move: check the price at the book."
- R14 `app/ev/games/game-popup.tsx:193` → "Market fair price, de-vigged from the books."
- R15 `app/ev/games/ladder-chart.tsx:91` → "Our model is above the best price"
- R16 `app/ev/games/model-pane.tsx:126` → final sentence "Model output is unvalidated." removed.
- R17 `app/ev/odds-results.tsx:~14` (SgpNotice, line 19) → second sentence removed; the `SGP_UNVALIDATED_LABEL` sentence kept. Booked as a rewrite (a sentence removed from a surviving element) — this is the classification that reconciles the surface to the review header's 6 CUT / 10 rewrite split; the findings file labels it CUT. Disclosed here rather than silently reclassified.
- R18 `app/ev/projections/page.tsx:~140` → clause "nothing here is a recommendation, and" removed.

Surface 3 — Tools/member (7):
- R19 `app/tools/boost-ev/page.tsx:42` → "Example values shown"
- R20 `app/tools/boost-ev/page.tsx:88` → "Max out the boost limit if the Kelly fraction supports it." / "Skip it."
- R21 `app/tools/kelly-calculator/page.tsx:29` → "Example values shown"
- R22 `app/tools/odds-calculator/page.tsx:25` → "Example values shown"
- R23 `app/tools/slate/slate-client.tsx:284` → "Check back after 10 AM ET."
- R24 `app/picks/games/game-picks-table.tsx:98` → final clause "Not financial advice." removed.
- R25 `app/dashboard/error.tsx:13` → "Failed to load this page." (This item was flagged independently by two surface reviewers and appears in both the Surface-3 and Surface-4 tallies in the review; it is applied once and counted here.)

Surface 4 — Public/shared (5 tallied; 3 applied here, 1 applied as R25, 1 held out):
- R26 `app/cheat-sheet/cheat-sheet-client.tsx:264` → only "{n} Official Play(s) today." kept.
- R27 `components/layout/install-app-button.tsx:178` → "Add beezy.fyi to your home screen or dock."
- R28 `components/picks/top-picks-table.tsx:74` → title rewritten to "Beezy Score {n}" (`title={`Beezy Score ${p.score}`}`), pattern 2's concrete action.
- (tallied) `app/dashboard/error.tsx:13` — same edit as R25, applied once.
- R29 **HELD OUT** — `content/learn/odds-boost-ev.md:7` rewrite. Not applied: the task scope excludes the learn articles from this PR. The file is untouched.

### Skipped items

- **Skipped outright: none.** Every in-scope proposal's target string was found verbatim at (or, for the "~" citations, immediately adjacent to) its cited location — no drift skips were needed.
- **Partial:** item 21's relocation rider (see above) and item R29 held out by scope. The second article item in the review (CUT at `content/learn/odds-boost-ev.md:40`) is likewise untouched, per the same exclusion; it is not counted in the 24 above (see the composition note under item 24).

### Exclusions honored (verified untouched — neither file appears in the diff)

1. **The L5/L10 "Form" column question** — `components/picks/sport-projections-board.tsx:158` tooltip, `components/picks/lambda-bar.tsx:82`, `components/ui/edge-ev-legend.tsx:27`, and the compare page's "instead of recent hit rate" line (`app/compare/oddsjam-alternative/page.tsx:58`): all left exactly as they were. (The compare page's :71 sentence, item 14, is a separate ladder CUT and was applied.)
2. **Learn articles** — no file under `beezy-vip/content/learn/` was modified; the trend/streak flags and both odds-boost-ev ladder items are left for Luc's separate call.

## Test-assertion updates (in scope, listed in full)

Two test files changed, assertions only, each because the test asserted copy this change removes:

1. `tests/edge-cockpit.test.tsx` (UsageSparkline test): the aria-label expectation `/Targets over the last 10 games, trending up/` → `/Targets over the last 10 games/`; the takeaway expectation `getByText(/Targets are/)` + "trending up" → `getByText(/Targets:/)` + "9 over the last 3 games vs 6 before that." The TREND pill assertion (`+50%`) is unchanged.
2. `tests/winter-props-bets.test.tsx` (detail-row test): the test name drops "and the unvalidated note"; `expect(d.getByText(/Unvalidated model output/)).toBeInTheDocument()` → `expect(d.queryByText(/Unvalidated model output/)).not.toBeInTheDocument()`. All behavior assertions (tap opens, `aria-expanded`, second tap closes, remaining contents) unchanged.

No behavior-asserting test failed; no test was bent.

## Verification (all from my own runs in the apply worktree)

- `npx tsc --noEmit`: **clean.** (One defect caught by this run and fixed before pushing: my first removal of the game-detail.tsx:110 title also dropped the span tag's closing bracket; restored — the pushed file is correct, and the final tsc run over the pushed tree is clean.)
- `npx eslint` on all 38 changed files: **12 problems (6 errors, 6 warnings), identical to the same files on the base tree** — the only difference is one pre-existing warning's line number (`<img>` in edge-client.tsx, 490 → 486 after the lines removed above it). All 12 are pre-existing; zero introduced. eslint on the two updated test files: clean.
- Full jest suite, final run: **78 suites — 77 passed, 1 failed; 1,211 tests — 1,203 passed, 7 skipped, 1 failed.** The single failure is the known flake: `computeMiddles › scans 9,000 rows in under 50 ms` in `tests/odds-screen.test.ts`, a wall-clock threshold that trips under full-suite parallel load. That suite passes standalone, **54/54, run twice**. In the first full run, two additional suites failed on the old-copy assertions listed above; after the in-scope assertion updates, both pass (58/58 together), and no other suite is affected.
- Baseline comparison: the #246 baseline was 1,204 passed / 0 failed in a run where the flake did not trip; the delta here is the flake alone, not a regression.

## Working notes

- Local checks ran with `node_modules` symlinked from the pilot worktree (same dependency tree). The symlink was caught in the first local commit draft and removed by amendment before anything was pushed; the pushed snapshot contains exactly the 38 files listed in the PR, no symlink.
- Pattern-3 (the 200-bet gate / pre-launch fact) required no edits beyond standalone items 17 and 18: its remaining instances are the canonical homes the findings pass (About, the landing pricing summary, the login sign-in box), all untouched.
- Nothing else changed: no behavior, styling, or structure edits beyond what the CUTs inherently remove (the emptied `Empty` body prop at item 9, the emptied error/404 paragraphs, and the dead trend computation at R5).
