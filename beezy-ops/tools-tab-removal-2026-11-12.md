# Tools tab removal — beezy-vip (2026-11-12)

**Outcome:** PR [#249](https://github.com/lmaynor/mlb-betting/pull/249) — open, not draft, not merged. Luc merges himself.
**Branch:** `feat/remove-tools-tab` off verified remote main `5aa3ddd0486dc9ea7d749d99782faf4453306562` (confirmed via the GitHub connector `list_commits`; local origin/main was stale at 2c20d87 before fetch).
**Local commit:** `5f64f6e8171b0e1e74d979de6412282a5fb50a7f` in worktree `~/workspace/remove-tools-wt`. The connector snapshot route cannot carry deletions, so the remote branch is the same tree pushed as 17 commits: remote head `15ec4d8873`. Verified: `git diff HEAD FETCH_HEAD` = 0 lines (remote tree byte-identical to the local commit), PR read back as 43 changed files (27 modified, 16 removed), +42 / −1,276.

**How the code was written (process note):** Per Luc's Nov 12 standing instruction, the deletion edits were executed by the Antigravity CLI coder (`agy-coder`, model `gemini-3.8-flash-high`) working from an exact edit list I built from my own inventory/sweep below. Agy completed cleanly (exit 0, no quota error). I then reviewed its full diff line by line and made two one-line fixes myself that my edit list had missed: (1) the `tools|` exclusion in middleware's second matcher pattern (the /api pattern), (2) a "/tools pages" comment in the kept tests/slate-clv-auth.test.ts. All verification below is from my own runs.

## Inventory of everything removed

Routes and page components — `beezy-vip/app/tools/` (13 files, 7 routes):

| Route | Files |
|---|---|
| /tools (index) | app/tools/page.tsx, app/tools/error.tsx |
| /tools/bet-tracker (placeholder) | app/tools/bet-tracker/page.tsx |
| /tools/boost-ev | app/tools/boost-ev/page.tsx, layout.tsx |
| /tools/kelly-calculator | app/tools/kelly-calculator/page.tsx, layout.tsx |
| /tools/odds-calculator | app/tools/odds-calculator/page.tsx, layout.tsx |
| /tools/clv-tracker | app/tools/clv-tracker/page.tsx, clv-client.tsx |
| /tools/slate | app/tools/slate/page.tsx, slate-client.tsx |

Calculator API endpoints (2 files): `app/api/tools/kelly/route.ts` (/api/tools/kelly), `app/api/tools/odds-calc/route.ts` (/api/tools/odds-calc).

Tools-only component (1 file): `components/ui/tool-header.tsx` (ToolHeader).

Navigation entries:
- `lib/ia.ts`: NAV entry `{ label: 'Tools', href: '/tools' }` + Tools line in the IA doc comment
- `components/layout/bottom-nav.tsx`: Tools tab + its `Wrench` icon import
- `components/layout/footer.tsx`: the entire Tools column (Odds & Vig Calculator, Kelly Calculator, Boost EV Calculator, Slate)

Sitemap entries (`lib/sitemap.ts` STATIC_PATHS): `/tools`, `/tools/boost-ev`, `/tools/odds-calculator`, `/tools/kelly-calculator` (4 of the 84 UAT-counted pages' static paths).

Other references removed:
- `public/robots.txt`: Disallow lines for /tools/slate, /tools/clv-tracker, /tools/bet-tracker
- `middleware.ts`: protected-route entries `/tools/bet-tracker(.*)`, `/tools/clv-tracker(.*)`, `/tools/slate(.*)` (these were the gating redirects to /login); `tools` exclusions in both matcher patterns
- `next.config.ts`: permanent redirects `/tools/edge-finder` → kelly-calculator, `/tools/nrfi-conditions` → slate, `/tools/pitcher-matchups` → slate
- `app/learn/[slug]/page.tsx`: six RELATED entries sending guide readers to the calculators/trackers
- Learn article bodies, in both `content/learn/*.md` and the mirrored `lib/articles-static.ts`: Kelly Calculator link (kelly-criterion), Odds & Vig Calculator links (implied-probability, how-to-remove-vig; its "## Tools to help" heading became "## The method"), CLV Tracker links (closing-line-value, line-movement), Boost EV Calculator links (odds-boost-ev, two places). Sentences rephrased so the guides still read correctly with no dead link.
- Copy advertising the feature: Explorer tier lines in `components/landing/pricing.tsx` and `components/landing/pricing-summary.tsx`; blocked page (`app/blocked/page.tsx`) Calculators link + "free calculators" sentence; `app/legal/responsible-gambling/page.tsx` "Kelly calculators on this site" line; `PRODUCT.md` primary task 4 ("Use tools — odds calculator, Kelly calculator, edge finder")

## Reference sweep results

Before (my grep over beezy-vip, excluding node_modules): 73 lines matched `/tools|Tools` outside app/tools itself, across nav, footer, sitemap, middleware, next.config, robots, learn pages/content, pricing copy, blocked page, legal page, PRODUCT.md, two API-route comments, and 5 test files. All were inventoried and either edited or consciously kept (below).

After (same grep, run post-deletion): only 4 lines remain:
- `NO_SLOP_CHECKLIST.md` lines 33, 34, 44 — dated 2026-10-15 / 2026-11-03 historical audit entries mentioning /tools. Historical record; they link nowhere and resolve nowhere. Left intentionally.
- `app/compare/oddsjam-alternative/page.tsx:19` — an external link to `https://tools.unabated.com/pricing` (a competitor's site), not a beezy route.

`grep -rn "ToolHeader|tool-header"` after: zero hits. Deleted directories confirmed absent (`app/tools`, `app/api/tools`, `components/ui/tool-header.tsx` — ls returns No such file or directory). Production build route table: zero tools routes (the word "tools" appears 0 times in the full build log).

## Kept shared code — imports checked

Every import of every tools file was listed before deletion. What the tools pages imported, and its fate:

| Import | Used by tools for | Non-tools importers (grep evidence) | Verdict |
|---|---|---|---|
| `lib/odds.ts` (kellyStake, americanToImpliedProb, removeVig, probToAmerican, formatProb, formatOdds) | kelly, odds, boost-ev pages + /api/tools routes | 30+ files: app/edge/cockpit.tsx, app/ev/* (odds-rows, odds-cells, game-detail, best-board…), app/dashboard/picks, app/api/og/ev-recap-card, components/picks/*, components/landing/*, lib/ev-math, lib/odds-screen, lib/board-rows… | KEPT, untouched |
| `lib/use-bankroll.ts` (useBankroll) | kelly page | app/ev/games/best-board.tsx, app/ev/games/game-prices-client.tsx, app/ev/use-odds-screen.ts | KEPT, untouched |
| `lib/betting-api.ts` (apiGetCLVData, apiGetTodaySlate) | clv-tracker, slate pages | apiGetTodaySlate: app/edge/page.tsx, lib/sport-board-data.ts. apiGetCLVData: no remaining caller, but it is one function in the shared API client | KEPT whole file, untouched |
| `lib/types`, `lib/tokens`, `lib/auth`, `lib/auth-mode`, `lib/dates` | clv/slate pages | site-wide | KEPT |
| `components/ui/primitives` (ResultPill) | slate-client | site-wide | KEPT |
| `components/ui/tool-header.tsx` | 4 tools pages | none — grep showed the deleted pages were its only importers | DELETED with the feature |

Also kept: `app/api/slate/today/route.ts` and `app/api/stats/clv/route.ts` — login-gated backend data routes (not /tools routes); their only change is the header comment, which no longer describes them as tools data planes. Their auth test suite survives (see below).

## Test changes

No test suite was deleted — no suite existed solely for a tools page. Baseline (given, pre-change): 78 suites / 1,211 tests / 1,203 passed / 7 skipped / 1 failed. After: 78 suites / 1,201 tests. The −10 delta, exact:

Removed tests (all tools-only cases inside surviving suites):
- tests/api-proxy-caching.test.ts: `/api/tools/kelly` and `/api/tools/odds-calc` tests (−2)
- tests/middleware-matcher.test.ts: `/tools/slate`, `/tools/clv-tracker` from the runs list (−2); `/tools/kelly-calculator`, `/tools/odds-calculator`, `/tools/boost-ev` from the excluded list (−3); `/tools/bet-tracker`, `/tools/clv-tracker`, `/tools/slate` from the still-runs list (−3) = −8

Incidental updates (no count change):
- tests/ia.test.ts: expected NAV labels now `['Home', 'Odds Terminal', 'Picks', 'Results', 'Learn']`; Learn index `NAV[5]` → `NAV[4]`; test retitled; `sectionFor('/tools')` assertion removed; two comments updated
- tests/aeo.test.ts: private-paths array drops the three /tools paths (robots.txt changed to match)
- tests/slate-clv-auth.test.ts: one header comment line (the suite itself is for the kept API routes and is otherwise unmodified)

## Verification (my own runs, worktree ~/workspace/remove-tools-wt/beezy-vip)

- `npx tsc --noEmit` — clean, exit 0, no output.
- eslint on all 19 touched files/areas — no new errors. Two pre-existing findings, both in lines this change did not touch: error `@typescript-eslint/no-require-imports` at tests/aeo.test.ts:120, warning `'_req' is defined but never used` in app/api/slate/today/route.ts.
- Full jest (`npx jest`): **Test Suites: 1 failed, 77 passed, 78 total. Tests: 2 failed, 7 skipped, 1,192 passed, 1,201 total.** Both failures are computeMiddles timing assertions in tests/odds-screen.test.ts (one received 144.31 ms against a 120 ms budget) — the known timing-flake family from the baseline (baseline's single failure was the same test group; this run two timing assertions in it tripped on the shared 1.5-CPU VM). Standalone rerun: `npx jest tests/odds-screen.test.ts` → **54 passed, 54 total**, matching the baseline's standalone behavior. No other suite failed.
- Production build (`npm run build`): exit 0, "Compiled successfully", 68 static pages generated; zero tools routes in the route table. (Two prerender warnings about BETTING_API_URL not being set in this local env, on /api/picks/today and /api/stats/summary — unrelated to this change.)
- npm install in the fresh worktree: 767 packages, clean.

## PR

- PR #249: https://github.com/lmaynor/mlb-betting/pull/249
- Read back after creation (and after a body correction fixing the diff totals to +42 / −1,276): state **open**, draft **false**, merged **false**, head **feat/remove-tools-tab** (15ec4d8873), base **main** (5aa3ddd048).
- PR body carries the removal inventory, kept-code rationale, test delta, verification counts, and the #247 note: PR #247 (feat/clean-copy-cuts) edits copy inside app/tools/boost-ev, kelly-calculator, odds-calculator, clv-tracker, slate and the tools index; this branch was cut from main as it stands, was not merged or rebased with #247, and if #247 merges first this PR's deletion of those files supersedes its calculator edits.
- Not merged. Luc merges.

## Parked post-launch note (NOT to be built now)

Luc's one keeper idea from the Tools tab, recorded Nov 12, 2026: a **bet tracker that grades the user's own bets against closing lines** — the public-ledger wedge turned inward. The site already proves its own record against the close in public; the personal version would let a user log their bets and see their own CLV record graded the same way. Parked with the Tools deletion; do not build until Luc resurfaces it.
