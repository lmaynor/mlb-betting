# Argon Review Packet (SLIM) - lmaynor/mlb-betting - 2026-11-06

All 12 currently open PRs, rebuilt to cut token cost: diffs use 1 line of context, PR bodies are verbatim, no full-file dumps. Per-PR files are in the argon-packets folder for one-at-a-time feeding. Generated results JSONs in #198/#199 are ~1.2-1.4k lines each (comparable to the #187 file included whole on Nov 5), so they are kept in full; nothing is truncated.

## Index (review order)

PR #205 is first because it is deadline-driven (Vercel Hobby CPU pause threatened Nov 7, 2026); the rest follow in numeric order. Note: #198 and #199 are stacked on #197 (their diffs against main include the #197 core); #189, #191, #194, #201 branch from an older main (merge base 273cdf6a2).

- **PR #205** - fix(perf): cut Fluid Active CPU - cache hot API routes - Vercel Fluid Active CPU fix: cache the hot picks pages/API routes. DEADLINE-DRIVEN (Hobby pause threatened Nov 7). Section: 49,733 chars (~12,433 tokens). Standalone file: `argon-packets/pr-205.md` (48,097 chars).
- **PR #189** - feat(nba): right-skewed points marginal from the #186 calibration study - Right-skewed NBA points marginal (3 x threes + nonthree) replacing the Normal, from the #186 calibration study. Section: 33,325 chars (~8,331 tokens). Standalone file: `argon-packets/pr-189.md` (33,134 chars).
- **PR #191** - docs(nba): verify PR #189 skewed points marginal on held-out player-games - Docs: held-out verification of PR #189's skewed points marginal on real player-games. Section: 25,083 chars (~6,271 tokens). Standalone file: `argon-packets/pr-191.md` (25,008 chars).
- **PR #194** - feat(novig): durable GCS banking of the shadow ledger + scheduled Cloud Run shadow job (shadow/paper only) - Novig shadow path: durable GCS banking of the shadow ledger + scheduled Cloud Run shadow job (shadow/paper only). Section: 83,102 chars (~20,776 tokens). Standalone file: `argon-packets/pr-194.md` (82,583 chars).
- **PR #197** - Gated-eval core: sport-agnostic gates, max-T, freeze/held driver, garble test (infra) - Gated-eval core infra: sport-agnostic gates, max-T, freeze/held driver, garble test. Section: 48,816 chars (~12,204 tokens). Standalone file: `argon-packets/pr-197.md` (48,496 chars).
- **PR #198** - NFL gated eval: no gate beats the close (INCONCLUSIVE), replay does not leak (stacked on core) - NFL gated eval (stacked on #197): no gate beats the close (INCONCLUSIVE); replay does not leak. Section: 167,231 chars (~41,808 tokens). Standalone file: `argon-packets/pr-198.md` (165,948 chars).
- **PR #199** - NBA gated eval: no gate beats the close (NO), replay does not leak (stacked on core) - NBA gated eval (stacked on #197): no gate beats the close (NO); replay does not leak. Section: 181,287 chars (~45,322 tokens). Standalone file: `argon-packets/pr-199.md` (179,954 chars).
- **PR #200** - tests: make the suite order-independent and hermetic (env scrub, network block) - Tests: make the suite order-independent and hermetic (env scrub, network block). Section: 12,922 chars (~3,230 tokens). Standalone file: `argon-packets/pr-200.md` (12,683 chars).
- **PR #201** - feat(nhl): BettingPros NHL game-line backfill + NHL engine vs the closing line - NHL: BettingPros game-line backfill + NHL engine vs the closing line. Section: 110,465 chars (~27,616 tokens). Standalone file: `argon-packets/pr-201.md` (110,025 chars).
- **PR #202** - feat(analytics): header-level anonymous traffic identification (no identity, no fingerprinting) - Analytics: header-level anonymous traffic identification (no identity, no fingerprinting). Section: 33,995 chars (~8,499 tokens). Standalone file: `argon-packets/pr-202.md` (33,514 chars).
- **PR #203** - feat(launch): opt-in waitlist email capture (pricing CTAs + signup) - Launch: opt-in waitlist email capture wired into pricing CTAs + signup. Section: 34,135 chars (~8,534 tokens). Standalone file: `argon-packets/pr-203.md` (33,483 chars).
- **PR #204** - feat(seo): align Learn articles to search-relevant systems + restore Learn nav - SEO: align the 12 Learn articles to search-relevant systems + restore Learn in nav. Section: 91,487 chars (~22,872 tokens). Standalone file: `argon-packets/pr-204.md` (90,119 chars).

## PR #205: fix(perf): cut Fluid Active CPU - cache hot API routes

- URL: https://github.com/lmaynor/mlb-betting/pull/205 | State: OPEN, unmerged | Branch: `fix/fluid-cpu-burn` @ 228450a7c -> main @ 4499b5b3a

### PR body

## Deadline context: Hobby pause threatened Nov 7, 2026; Argon review requested urgently.

Luc's directive: fix the burn in code, do not upgrade — and stay away from limits, not just under them. Honest caveat up front: **the current period is already at 100% of the 4h allowance (4h 0m 48s at last check); nothing in code refunds CPU already consumed.** This PR cuts the burn rate from the next request onward.

## What is actually burning (live Vercel data + code audit)

30-day split: functions 80.6% (3h 14m), middleware 19.4% (46m 53s). Last 7 days: 1h 27m total, a pace of **~6h 13m per 30 days** even after PR #161. Last-12h Observability (2K invocations) ranks the consumers:

| Route | Invocations | Active CPU |
|---|---|---|
| `/picks/[sport]` | ~1.3K | 4m |
| `/picks/[sport]/[system]` | ~400 | 2m |
| `/ev/projections` | 53 | 12s |
| `/` (homepage) | 20 | 8s |
| `/ev` | 25 | 4.4s |
| `/cheat-sheet` | 12 | 4.3s |

1. **The picks PAGES are the burner (~92% of sampled function CPU), not the API.** They render per request for three stacked reasons: (a) `export const dynamic = 'force-dynamic'`; (b) the board shells read `searchParams` (filters/day), a dynamic API, so the Full Route Cache can never hold them while filters are server-side — verified by build (the routes stay ƒ even with `revalidate` + `generateStaticParams` added, while `/picks/[sport]/systems`, which reads neither, flips to ●); (c) every render resolved the Clerk session via `getViewer()` (including a `currentUser()` Backend API call for signed-in users) and re-ran the full board load: two projection-board fetches (1,200 rows each; payloads plausibly over the ~2MB Data Cache entry limit, so effectively uncached), the EV feed, and the shaping transforms.
   The saving grace, verified in code: while tier gating is OFF (pre-launch, `ENFORCE_TIERS` unset), the viewer reaches the board **only** through `limitRows`/`canViewFull` in `lib/access.ts`, which return the full board for every viewer. The rendered HTML is currently identical for anonymous, free, and paid viewers.
2. **Middleware:** 102,524 invocations in 30 days (53.8% of ALL invocations), ~80ms average in the 12h sample, all "rewrite" outcomes (Clerk's handshake rewrite — visible locally as `x-middleware-rewrite`). Per request it ran the geo check AND unconditionally resolved the session (`await auth()`), even on public pages where `userId` is never used. The matcher also still ran on purely static pages (learn, legal, pricing, calculators) and on two self-authenticating routes (Stripe webhook, cron).
3. **API proxies:** 10 browser-facing routes fetched Cloud Run with `cache: 'no-store'` per request although `lib/betting-api.ts` already shares the same endpoints server-side (60s/300s). The landing command center calls `/api/picks` + `/api/ev` on every homepage view. (In the current 12h sample these are no longer the top burners — fixed anyway, cheaper per request from now on.)
4. **`/api/bets` does not exist** — not at HEAD, not at the Nov 4 audit commit, no git history for that path, and no data in the current Functions list. The Nov 4 reading was a stale/different window. The routes serving pick data to browsers are `/api/picks` and `/api/picks/today`.
5. **Cron:** one daily stripe-reconcile — negligible CPU.
6. **Functions Storage 9.02 GB / 10 GB (90.2%): not a code problem.** The app source contains no file over 1MB outside `node_modules`; a full local production build's `.next` is 66MB total (including source maps Vercel does not ship in functions). 9 GB is consistent with retained per-deployment function copies across this team's many deployments/projects, i.e. platform retention, not bundle bloat. No file was deleted to chase it; the remedy, if wanted, is deleting old deployments in the dashboard (Luc's call), not a code change.

## The fix

**Picks boards (the ~92%):**
- **Edge CDN cache for canonical board URLs** (`middleware.ts`): `GET /picks/<sport>` and `/picks/<sport>/<system>` with **no query string**, **no Clerk session cookie**, and **tier gating off** get `Cache-Control: public, s-maxage=60, stale-while-revalidate=300`. Repeat anonymous hits (the crawler/SEO traffic that dominates these routes) are then served by the CDN and the function never executes. Every condition is a hard requirement: a filtered variant is never shared, a signed-in visitor always gets a fresh render, geo redirects return before the header is set, and the moment `ENFORCE_TIERS=1` is set the header stops being emitted. Verified locally end-to-end: canonical URLs return the public header; query variants and session-cookie requests return `private, no-store`.
- **Result-cached board loader** (`lib/board-page-loader.ts`): while gating is off, `loadSportBoardForPage` serves the computed board from a 60s `unstable_cache` (keyed by sport/day/date/view/kind) and never resolves the Clerk session — removing the fetch + parse + transform cost from every remaining (filtered or signed-in) render in the window. When gating turns on it loads per-viewer via `getViewer()`, uncached, and both board components `await connection()` in that state, so a per-viewer cut can never be cached or shared.
- **`/picks/[sport]/systems` is now true ISR**: it reads no viewer and no searchParams, so adding `generateStaticParams` (closed sport registry) flipped it to ● with `revalidate = 60` — verified in the build table and by a local `x-nextjs-cache: HIT`.

**Middleware (~19% and 53.8% of invocations):**
- The Clerk session is now resolved **only** on auth pages and protected routes — the only two branches that use `userId`. Behavior identical; the per-request session work on public pages/proxies is gone.
- Matcher narrowed: `/api/webhooks/*` (verifies its own Stripe signature) and `/api/cron/*` (checks `CRON_SECRET` itself) are excluded, as are the purely static public pages (`/learn/**`, `/about`, `/legal/**`, `/pricing`, `/compare/**`, `/blocked`, the boost-ev/Kelly/odds calculator pages) — no session reads, none are geo-gated paths. `/picks` stays matched (the geo redirect lives there), and all session-reading routes stay matched (pinned by tests).
- Merge note: PR #202 also edits this matcher (to exclude `/api/collect`). The exclusion sets compose; whichever merges second needs a small rebase of the matcher comment/lines.

**API proxies:** upstream fetch `cache: 'no-store'` → Data Cache `next: { revalidate }` on `/api/picks` (60s), `/api/ev` (60s), `/api/projections` (60s), `/api/trends` (300s), `/api/shot-chart` (300s), `/api/edge-enrich` (300s), `/api/analytics` (300s), `/api/sparkline` (300s), `/api/stats/clv` (300s), `/api/slate/today` (300s) — in each case the exact window `lib/betting-api.ts` already uses server-side for the same endpoint. Anonymous, parameter-only routes (`/api/sparkline`, `/api/stats`, `/api/stats/summary`, `/api/analytics`, plus the pure-math `/api/tools/kelly` and `/api/tools/odds-calc`) additionally emit CDN-shared `Cache-Control` (`s-maxage=300, stale-while-revalidate=600`; tools 3600/86400).

## Deliberately NOT done, and why

- **No shared caching of any viewer-cut response** (`/api/picks`, `/api/ev`, `/api/projections`, `/api/odds-board`, `/api/games/*`, `/api/edge-cockpit`, the gated pages): only upstream fetches / loader results in the gating-off state are shared; per-viewer cuts still run per request whenever gating is on. That is the leak class PR #181 closed.
- **Board filters were NOT moved client-side.** That is the refactor that would make the boards true ISR for every variant, but it rewrites the hottest pages' interaction model — a product change, not an urgent perf fix. `/picks`, `/picks/history`, `/models` stay `force-dynamic` for the same reason (they read `searchParams`; their data loads are already Data-Cache-shared, so their cost is render-only).
- **`/picks` was not excluded from middleware** (would drop state geo-blocking for the picks surface — a legal/product call), and `/api/collect` handling is left to PR #202.
- **No storage fix** (see finding 6).

## Projected pace (estimates, assumptions named)

Baseline: 1h 27m per 7 days → **~6h 13m / 30d** (functions ~5h 14m, middleware ~59m). Target: ≤2h / 30d.

- Canonical-board CDN caching removes an estimated **50–80% of board render executions** (depends on the repeat rate of bare URLs, which crawler sweeps of a ~45-URL canonical set make high); boards are ~92% of hot-window function CPU.
- The loader result cache removes the fetch/parse/transform share of the renders that remain.
- Proxy caching collapses upstream round trips to one per 60–300s per URL across 13 routes.
- Middleware narrowing + lazy session resolution: an estimated **−30–45%** of middleware CPU.

Central estimate: **~2h–3h per 30 days, roughly a 55–65% cut** — at or near the target, but I will not promise under 2h from code alone. The remaining gap, if the first post-merge week lands above 2h, is structural: filtered/signed-in board renders still execute per request (loader-cached only), middleware still runs on every `/picks` hit including CDN-cached ones (the geo gate's price), and crawler rate is unbounded. The levers that would guarantee <2h are the named product/platform calls: client-side board filters (true ISR), geo-blocking moved off middleware or dropped for `/picks`, or Vercel WAF/bot rate rules. One week of post-merge Observability will show exactly where it landed.

## Tests / build

- New/extended suites (65 targeted tests): `tests/api-proxy-caching.test.ts` (14 — pins every changed route's fetch window and CDN headers, and that gated routes emit no `s-maxage`), `tests/middleware-board-cache.test.ts` (13 — every cache condition, incl. session cookie, query string, gating-on), `tests/board-loader.test.ts` (gating off never touches Clerk; gating on resolves the viewer), `tests/middleware-matcher.test.ts` (extended pins: webhooks/cron/static excluded; `/picks/mlb`, member tools, session APIs still matched).
- Full jest: **1,145 passed, 7 skipped, 1 failed** — the one failure is the known `tests/odds-screen.test.ts` timing flake under full-suite load; it passes 54/54 standalone.
- `npx tsc --noEmit`: clean.
- `npx next build`: succeeds. Route table: `/picks/[sport]/systems` now ● (ISR 1m); boards remain ƒ by design (see above) with their cost removed at the edge and in the loader; the #161 ISR set unchanged. Local `next start` verification: canonical board responses carry `public, s-maxage=60, stale-while-revalidate=300`; query/cookie variants stay `private, no-store`; systems serves `x-nextjs-cache: HIT`. (Sandbox note: local renders used a dead backend URL + AUTH_DISABLED/plain middleware branch, since the sandbox has no Clerk keys; the Clerk-branch header path is covered by the middleware unit tests.)

**Not merged.** For Argon review, with the deadline context above.

### Commits

- 228450a fix(perf): CDN-cache canonical picks boards, cache board loader, narrow middleware
- d6b9f72 fix(perf): cut Fluid Active CPU - cache hot API routes

### Diffstat

```
 beezy-vip/app/api/analytics/route.ts            |  10 +-
 beezy-vip/app/api/edge-enrich/route.ts          |   4 +-
 beezy-vip/app/api/ev/route.ts                   |   5 +-
 beezy-vip/app/api/picks/route.ts                |   4 +-
 beezy-vip/app/api/projections/route.ts          |   4 +-
 beezy-vip/app/api/shot-chart/route.ts           |   4 +-
 beezy-vip/app/api/slate/today/route.ts          |   5 +-
 beezy-vip/app/api/sparkline/route.ts            |   9 +-
 beezy-vip/app/api/stats/clv/route.ts            |   5 +-
 beezy-vip/app/api/stats/route.ts                |   4 +-
 beezy-vip/app/api/stats/summary/route.ts        |   4 +-
 beezy-vip/app/api/tools/kelly/route.ts          |   4 +-
 beezy-vip/app/api/tools/odds-calc/route.ts      |   4 +-
 beezy-vip/app/api/trends/route.ts               |   4 +-
 beezy-vip/app/picks/[sport]/[system]/page.tsx   |   2 +
 beezy-vip/app/picks/[sport]/page.tsx            |   4 +
 beezy-vip/app/picks/[sport]/systems/page.tsx    |   7 +-
 beezy-vip/components/picks/sport-board-page.tsx |  12 +-
 beezy-vip/components/picks/system-page.tsx      |  10 +-
 beezy-vip/lib/board-page-loader.ts              |  38 ++++++
 beezy-vip/middleware.ts                         |  59 ++++++++--
 beezy-vip/tests/api-proxy-caching.test.ts       | 146 ++++++++++++++++++++++++
 beezy-vip/tests/board-loader.test.ts            |  38 ++++++
 beezy-vip/tests/middleware-board-cache.test.ts  |  64 +++++++++++
 beezy-vip/tests/middleware-matcher.test.ts      |  28 +++++
 25 files changed, 443 insertions(+), 35 deletions(-)
```

### Diff (1-line context)

#### beezy-vip/app/api/analytics/route.ts (+8/-2)

```diff
diff --git a/beezy-vip/app/api/analytics/route.ts b/beezy-vip/app/api/analytics/route.ts
index 6de5e49..90beef5 100644
--- a/beezy-vip/app/api/analytics/route.ts
+++ b/beezy-vip/app/api/analytics/route.ts
@@ -10,6 +10,12 @@ export async function GET(req: NextRequest) {
     headers: { 'X-API-Key': API_KEY },
-    cache: 'no-store',
+    // Share one upstream fetch for 300s (the window lib/betting-api.ts uses server-side for this endpoint).
+    next: { revalidate: 300 },
   })
   const data = await res.json()
-  return NextResponse.json(data, { status: res.ok ? 200 : res.status })
+  // Anonymous and a pure function of the query string (the same aggregates the ISR /analytics page shows;
+  // no viewer is read here), so a successful response may be shared by the CDN for the same 300s window.
+  return NextResponse.json(data, {
+    status: res.ok ? 200 : res.status,
+    headers: res.ok ? { 'Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600' } : undefined,
+  })
 }
```

#### beezy-vip/app/api/edge-enrich/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/edge-enrich/route.ts b/beezy-vip/app/api/edge-enrich/route.ts
index 0d9235f..caf0bcd 100644
--- a/beezy-vip/app/api/edge-enrich/route.ts
+++ b/beezy-vip/app/api/edge-enrich/route.ts
@@ -16,3 +16,5 @@ export async function GET(req: NextRequest) {
       headers: { 'X-API-Key': API_KEY },
-      cache: 'no-store',
+      // Enrichment (season stats, recent form, weather) is slow-moving: share one upstream fetch for 300s
+      // (the window lib/betting-api.ts uses server-side for this endpoint).
+      next: { revalidate: 300 },
     })
```

#### beezy-vip/app/api/ev/route.ts (+4/-1)

```diff
diff --git a/beezy-vip/app/api/ev/route.ts b/beezy-vip/app/api/ev/route.ts
index 20e04fb..0598b60 100644
--- a/beezy-vip/app/api/ev/route.ts
+++ b/beezy-vip/app/api/ev/route.ts
@@ -14,3 +14,6 @@ export async function GET(req: NextRequest) {
     headers: { 'X-API-Key': API_KEY },
-    cache: 'no-store',
+    // Share ONE upstream fetch across viewers for 60s (the same window lib/betting-api.ts uses server-side for
+    // this endpoint; the backend alert loop itself runs on a 15-minute cadence). The per-viewer cut below
+    // still runs on every request, so no response is ever shared across viewers.
+    next: { revalidate: 60 },
   })
```

#### beezy-vip/app/api/picks/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/picks/route.ts b/beezy-vip/app/api/picks/route.ts
index 52b9479..27cfd00 100644
--- a/beezy-vip/app/api/picks/route.ts
+++ b/beezy-vip/app/api/picks/route.ts
@@ -15,3 +15,5 @@ export async function GET(req: NextRequest) {
     headers: { 'X-API-Key': API_KEY },
-    cache: 'no-store',
+    // Share ONE upstream fetch across viewers for 60s (the same window lib/betting-api.ts uses server-side for
+    // this endpoint). The response itself is never shared: the per-viewer cut below still runs on every request.
+    next: { revalidate: 60 },
   })
```

#### beezy-vip/app/api/projections/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/projections/route.ts b/beezy-vip/app/api/projections/route.ts
index 73e4f73..9cba4b4 100644
--- a/beezy-vip/app/api/projections/route.ts
+++ b/beezy-vip/app/api/projections/route.ts
@@ -16,3 +16,5 @@ export async function GET(req: NextRequest) {
       headers: { 'X-API-Key': API_KEY },
-      cache: 'no-store',
+      // Share ONE upstream fetch across viewers for 60s (the same window lib/betting-api.ts uses server-side
+      // for this endpoint). The per-viewer cut below still runs on every request.
+      next: { revalidate: 60 },
     })
```

#### beezy-vip/app/api/shot-chart/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/shot-chart/route.ts b/beezy-vip/app/api/shot-chart/route.ts
index e506004..fbaa3fe 100644
--- a/beezy-vip/app/api/shot-chart/route.ts
+++ b/beezy-vip/app/api/shot-chart/route.ts
@@ -16,3 +16,5 @@ export async function GET(req: NextRequest) {
       headers: { 'X-API-Key': API_KEY },
-      cache: 'no-store',
+      // Shot charts are historical aggregates: share one upstream fetch for 300s (the window
+      // lib/betting-api.ts uses server-side). The access gate above still runs per request.
+      next: { revalidate: 300 },
     })
```

#### beezy-vip/app/api/slate/today/route.ts (+4/-1)

```diff
diff --git a/beezy-vip/app/api/slate/today/route.ts b/beezy-vip/app/api/slate/today/route.ts
index d863054..50fb46b 100644
--- a/beezy-vip/app/api/slate/today/route.ts
+++ b/beezy-vip/app/api/slate/today/route.ts
@@ -14,3 +14,6 @@ export async function GET(_req: NextRequest) {
     headers: { 'X-API-Key': API_KEY },
-    cache: 'no-store',
+    // The slate payload is the same for every signed-in viewer, so the upstream fetch can be shared for
+    // 300s (the window lib/betting-api.ts uses server-side). The login gate above still runs on every
+    // request and the response itself is never CDN-shared.
+    next: { revalidate: 300 },
   })
```

#### beezy-vip/app/api/sparkline/route.ts (+7/-2)

```diff
diff --git a/beezy-vip/app/api/sparkline/route.ts b/beezy-vip/app/api/sparkline/route.ts
index 66fb836..640cfea 100644
--- a/beezy-vip/app/api/sparkline/route.ts
+++ b/beezy-vip/app/api/sparkline/route.ts
@@ -11,6 +11,11 @@ export async function GET(req: NextRequest) {
     headers: { 'X-API-Key': API_KEY },
-    cache:   'no-store',
+    // Trailing daily P&L changes only when bets settle: share one upstream fetch for 300s (the window
+    // lib/betting-api.ts uses server-side for this endpoint).
+    next: { revalidate: 300 },
   })
   const data = await res.json()
-  return NextResponse.json(data)
+  // Anonymous and a pure function of the query string (no viewer is read here), so the CDN may share the
+  // response itself: s-maxage matches the 300s data window, SWR serves the last copy while one background
+  // revalidation refreshes it. Function invocations collapse to ~1 per window per URL instead of 1 per hit.
+  return NextResponse.json(data, { headers: { 'Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600' } })
 }
```

#### beezy-vip/app/api/stats/clv/route.ts (+4/-1)

```diff
diff --git a/beezy-vip/app/api/stats/clv/route.ts b/beezy-vip/app/api/stats/clv/route.ts
index d4322b6..6069320 100644
--- a/beezy-vip/app/api/stats/clv/route.ts
+++ b/beezy-vip/app/api/stats/clv/route.ts
@@ -16,3 +16,6 @@ export async function GET(req: NextRequest) {
     headers: { 'X-API-Key': API_KEY },
-    cache: 'no-store',
+    // The payload is global CLV aggregates (days/systems), not per-user data, so the upstream fetch can be
+    // shared for 300s (the window lib/betting-api.ts uses server-side). The login gate above still runs on
+    // every request and the response itself is never CDN-shared.
+    next: { revalidate: 300 },
   })
```

#### beezy-vip/app/api/stats/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/stats/route.ts b/beezy-vip/app/api/stats/route.ts
index 11d91ba..a5f64a5 100644
--- a/beezy-vip/app/api/stats/route.ts
+++ b/beezy-vip/app/api/stats/route.ts
@@ -12,3 +12,5 @@ export async function GET(req: NextRequest) {
   const data = await res.json()
-  return NextResponse.json(data)
+  // Anonymous season aggregates (no viewer is read here): let the CDN share the response for the same
+  // 300s window the upstream fetch already uses, with SWR covering the refresh.
+  return NextResponse.json(data, { headers: { 'Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600' } })
 }
```

#### beezy-vip/app/api/stats/summary/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/stats/summary/route.ts b/beezy-vip/app/api/stats/summary/route.ts
index 09f8e3a..6869bf3 100644
--- a/beezy-vip/app/api/stats/summary/route.ts
+++ b/beezy-vip/app/api/stats/summary/route.ts
@@ -8,3 +8,5 @@ export async function GET() {
     const stats = await apiGetStats()
-    return NextResponse.json(stats)
+    // Anonymous season aggregates (no viewer is read here): let the CDN share the response for the same
+    // 300s window the upstream fetch already uses, with SWR covering the refresh (as on /api/stats).
+    return NextResponse.json(stats, { headers: { 'Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600' } })
   } catch (err) {
```

#### beezy-vip/app/api/tools/kelly/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/tools/kelly/route.ts b/beezy-vip/app/api/tools/kelly/route.ts
index 27583b1..956b06e 100644
--- a/beezy-vip/app/api/tools/kelly/route.ts
+++ b/beezy-vip/app/api/tools/kelly/route.ts
@@ -21,3 +21,5 @@ export async function GET(req: NextRequest) {
   const result = kellyStake(bankroll, odds, prob)
-  return NextResponse.json(result)
+  // Pure function of the query params (no viewer, no upstream): the CDN may share the response, so repeat
+  // calculations cost no function invocation at all.
+  return NextResponse.json(result, { headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' } })
 }
```

#### beezy-vip/app/api/tools/odds-calc/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/tools/odds-calc/route.ts b/beezy-vip/app/api/tools/odds-calc/route.ts
index 9e10b05..7372617 100644
--- a/beezy-vip/app/api/tools/odds-calc/route.ts
+++ b/beezy-vip/app/api/tools/odds-calc/route.ts
@@ -30,3 +30,5 @@ export async function GET(req: NextRequest) {
     vig: `${vig.toFixed(2)}%`,
-  })
+  // Pure function of the query params (no viewer, no upstream): the CDN may share the response, so repeat
+  // calculations cost no function invocation at all.
+  }, { headers: { 'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=86400' } })
 }
```

#### beezy-vip/app/api/trends/route.ts (+3/-1)

```diff
diff --git a/beezy-vip/app/api/trends/route.ts b/beezy-vip/app/api/trends/route.ts
index 6498dbf..46428bd 100644
--- a/beezy-vip/app/api/trends/route.ts
+++ b/beezy-vip/app/api/trends/route.ts
@@ -16,3 +16,5 @@ export async function GET(req: NextRequest) {
       headers: { 'X-API-Key': API_KEY },
-      cache: 'no-store',
+      // Game-log trends change on a settlement cadence, not a tick cadence: share one upstream fetch for
+      // 300s (the window lib/betting-api.ts uses server-side). The access gate above still runs per request.
+      next: { revalidate: 300 },
     })
```

#### beezy-vip/app/picks/[sport]/[system]/page.tsx (+2/-0)

```diff
diff --git a/beezy-vip/app/picks/[sport]/[system]/page.tsx b/beezy-vip/app/picks/[sport]/[system]/page.tsx
index 1ea7b40..97a7d82 100644
--- a/beezy-vip/app/picks/[sport]/[system]/page.tsx
+++ b/beezy-vip/app/picks/[sport]/[system]/page.tsx
@@ -1 +1,3 @@
+// Per-request rendering, same as the sport board page: SystemPage reads searchParams. Canonical no-query
+// URLs are CDN-cached at the edge while gating is off (middleware.ts); the loader is result-cached.
 export const dynamic = 'force-dynamic'
```

#### beezy-vip/app/picks/[sport]/page.tsx (+4/-0)

```diff
diff --git a/beezy-vip/app/picks/[sport]/page.tsx b/beezy-vip/app/picks/[sport]/page.tsx
index 6cecc51..492fa1a 100644
--- a/beezy-vip/app/picks/[sport]/page.tsx
+++ b/beezy-vip/app/picks/[sport]/page.tsx
@@ -1 +1,5 @@
+// Per-request rendering: SportBoardPage reads searchParams (filters/day), which is a dynamic API, so this
+// route cannot be ISR while filters are server-side. The CPU fix for the canonical no-query URLs is at the
+// edge instead: middleware puts a short CDN cache on them while tier gating is off (see middleware.ts), and
+// the board loader itself is result-cached (lib/sport-board-data.ts loadSportBoardForPage).
 export const dynamic = 'force-dynamic'
```

#### beezy-vip/app/picks/[sport]/systems/page.tsx (+6/-1)

```diff
diff --git a/beezy-vip/app/picks/[sport]/systems/page.tsx b/beezy-vip/app/picks/[sport]/systems/page.tsx
index d9930c5..88f1b5e 100644
--- a/beezy-vip/app/picks/[sport]/systems/page.tsx
+++ b/beezy-vip/app/picks/[sport]/systems/page.tsx
@@ -5,3 +5,8 @@ import { notFound } from 'next/navigation'
 import { SystemsPage } from '@/components/picks/systems-page'
-import { isSportSlug, SPORT_PILLARS } from '@/lib/sports'
+import { isSportSlug, SPORT_PILLARS, SPORT_SLUGS } from '@/lib/sports'
+
+/** Closed sport registry: prerender every sport's systems index; revalidate = 60 above keeps it ISR. */
+export function generateStaticParams() {
+  return SPORT_SLUGS.map(sport => ({ sport }))
+}
 
```

#### beezy-vip/components/picks/sport-board-page.tsx (+9/-3)

```diff
diff --git a/beezy-vip/components/picks/sport-board-page.tsx b/beezy-vip/components/picks/sport-board-page.tsx
index 051e61e..bd18817 100644
--- a/beezy-vip/components/picks/sport-board-page.tsx
+++ b/beezy-vip/components/picks/sport-board-page.tsx
@@ -11,3 +11,4 @@ import { ScoreLegend } from '@/components/ui/score-legend'
 import { EdgeEvLegend } from '@/components/ui/edge-ev-legend'
-import { getViewer } from '@/lib/auth'
+import { connection } from 'next/server'
+import { gatingOn } from '@/lib/access'
 import { withCounts } from '@/lib/board-games'
@@ -17,3 +18,4 @@ import type { PickKind } from '@/lib/pick-systems'
 import { activeFilterCount, parsePickFilters } from '@/lib/picks-filters'
-import { loadSportBoard, type BoardView } from '@/lib/sport-board-data'
+import { loadSportBoardForPage } from '@/lib/board-page-loader'
+import { type BoardView } from '@/lib/sport-board-data'
 import { SPORT_PILLARS, STATUS_LABEL, type ProjectionSport, type SportSlug } from '@/lib/sports'
@@ -38,3 +40,7 @@ export async function SportBoardPage({ sport, view, searchParams, kind }: {
   const tierParam = rawParams.tier || 'all'
-  const board = await loadSportBoard(sport, await getViewer(), { day: f.day, date: f.date, view, kind })
+  // Tier gating on = the board is cut per viewer: connection() guarantees per-request rendering so the cut
+  // can never be cached or shared (the loader also branches on gatingOn). Gating off, the loader serves a
+  // 60s result cache and never resolves the Clerk session.
+  if (gatingOn()) await connection()
+  const board = await loadSportBoardForPage(sport, { day: f.day, date: f.date, view, kind })
   const copy = COPY[view]
```

#### beezy-vip/components/picks/system-page.tsx (+7/-3)

```diff
diff --git a/beezy-vip/components/picks/system-page.tsx b/beezy-vip/components/picks/system-page.tsx
index c27a6ba..02efaa0 100644
--- a/beezy-vip/components/picks/system-page.tsx
+++ b/beezy-vip/components/picks/system-page.tsx
@@ -12,3 +12,4 @@ import { SystemMethodology } from '@/components/picks/system-methodology'
 import { SystemStrip } from '@/components/picks/system-strip'
-import { getViewer } from '@/lib/auth'
+import { connection } from 'next/server'
+import { gatingOn } from '@/lib/access'
 import { apiGetStats } from '@/lib/betting-api'
@@ -20,3 +21,3 @@ import { liveAccuracy } from '@/lib/prop-model-specs'
 import { parsePickFilters } from '@/lib/picks-filters'
-import { loadSportBoard } from '@/lib/sport-board-data'
+import { loadSportBoardForPage } from '@/lib/board-page-loader'
 import { SPORT_PILLARS, type ProjectionSport } from '@/lib/sports'
@@ -39,4 +40,7 @@ export async function SystemPage({ system, searchParams }: { system: PickSystem;
   const today = siteDateKey()
+  // Same rule as the sport board: a per-viewer cut (gating on) is never cached; gating off, the loader
+  // serves its 60s result cache and never resolves the Clerk session.
+  if (gatingOn()) await connection()
   const [board, allStats] = await Promise.all([
-    system.gap ? null : getViewer().then(v => loadSportBoard(sport, v, { day: f.day, date: f.date, view: 'picks' })),
+    system.gap ? null : loadSportBoardForPage(sport, { day: f.day, date: f.date, view: 'picks' }),
     tracked ? apiGetStats().then(s => s.bySystem).catch(() => []) : Promise.resolve([]),
```

#### beezy-vip/lib/board-page-loader.ts (+38/-0)

```diff
diff --git a/beezy-vip/lib/board-page-loader.ts b/beezy-vip/lib/board-page-loader.ts
new file mode 100644
index 0000000..651602b
--- /dev/null
+++ b/beezy-vip/lib/board-page-loader.ts
@@ -0,0 +1,38 @@
+/**
+ * The board loader the picks PAGES use (SportBoardPage / SystemPage). Kept apart from lib/sport-board-data.ts
+ * so the pure loader stays importable anywhere (tests included) without pulling in next/cache or Clerk.
+ *
+ * While tier gating is OFF, the access policy ignores the viewer (limitRows/canViewFull in lib/access.ts
+ * return the full board for everyone), so the rendered board is a pure function of (sport, day, date, view,
+ * kind) -- and an expensive one: two projection-board fetches plus the EV feed, transformed and shaped on
+ * every render. In that state the result is cached for 60s (the data layer's own window) and the Clerk
+ * session is never resolved. The moment gating turns ON this falls back to the per-viewer load, uncached:
+ * a per-viewer cut is never stored or shared. If the cache is unavailable (unit tests, odd runtimes) the
+ * direct load runs instead -- same result, just uncached.
+ */
+import { unstable_cache } from 'next/cache'
+import { gatingOn, viewerOf } from '@/lib/access'
+import { getViewer } from '@/lib/auth'
+import type { PickDay } from '@/lib/picks-filters'
+import type { PickKind } from '@/lib/pick-systems'
+import { loadSportBoard, type BoardView, type SportBoard } from '@/lib/sport-board-data'
+import type { SportSlug } from '@/lib/sports'
+
+const loadBoardResultCached = unstable_cache(
+  async (sport: SportSlug, day: PickDay, date: string, view: BoardView, kind: string) =>
+    loadSportBoard(sport, viewerOf('public', null), { day, date: date || undefined, view, kind: (kind || undefined) as PickKind | undefined }),
+  ['sport-board-result-v1'],
+  { revalidate: 60 },
+)
+
+export async function loadSportBoardForPage(
+  sport: SportSlug,
+  opts: { day?: PickDay; view?: BoardView; kind?: PickKind; date?: string } = {},
+): Promise<SportBoard> {
+  if (gatingOn()) return loadSportBoard(sport, await getViewer(), opts)
+  try {
+    return await loadBoardResultCached(sport, opts.day ?? 'today', opts.date ?? '', opts.view ?? 'picks', opts.kind ?? '')
+  } catch {
+    return loadSportBoard(sport, viewerOf('public', null), opts)
+  }
+}
```

#### beezy-vip/middleware.ts (+47/-12)

```diff
diff --git a/beezy-vip/middleware.ts b/beezy-vip/middleware.ts
index 33f827c..9faca0f 100644
--- a/beezy-vip/middleware.ts
+++ b/beezy-vip/middleware.ts
@@ -3,2 +3,3 @@ import { NextResponse } from 'next/server'
 import type { NextRequest } from 'next/server'
+import { gatingOn } from '@/lib/access'
 import { AUTH_DISABLED } from '@/lib/auth-mode'
@@ -58,2 +59,23 @@ function geoRedirect(req: NextRequest): NextResponse | undefined {
 
+// The canonical picks boards (/picks/<sport> and /picks/<sport>/<system>, no query string) are the site's
+// Fluid CPU hot spot: they render per request (their filters live in searchParams), and anonymous crawlers
+// re-hit the same bare URLs all day. While tier gating is OFF their HTML is identical for every viewer (the
+// access policy ignores the viewer -- lib/access.ts), so the CDN may cache it briefly. Every condition below
+// is a hard requirement, not a preference: GET only, no query string (a filtered variant is never shared),
+// gating off (the moment ENFORCE_TIERS=1 lands, per-viewer cuts return and this stops applying), and no
+// Clerk session cookie (signed-in visitors always get a fresh per-request render). Geo redirects return
+// before this is reached, so blocked states are unaffected. Keep BOARD_SPORTS in step with SPORT_SLUGS in
+// lib/sports.ts; 'games'/'history' are not sports and 'systems' is already ISR, 'projections' a redirect.
+const BOARD_SPORTS = new Set(['mlb', 'nfl', 'nhl', 'nba', 'soccer'])
+function withBoardCdnCache(req: NextRequest, res: NextResponse): NextResponse {
+  if (req.method !== 'GET' || gatingOn() || req.nextUrl.search) return res
+  const parts = req.nextUrl.pathname.split('/').filter(Boolean)
+  if (parts[0] !== 'picks' || parts.length < 2 || parts.length > 3) return res
+  if (!BOARD_SPORTS.has(parts[1])) return res
+  if (parts.length === 3 && (parts[2] === 'systems' || parts[2] === 'projections')) return res
+  if (req.cookies.get('__session')) return res
+  res.headers.set('Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
+  return res
+}
+
 // AUTH_DISABLED (lib/auth-mode.ts): no Clerk at all, geo-blocking still applies. Only the chosen branch is evaluated, so
@@ -61,6 +83,4 @@ function geoRedirect(req: NextRequest): NextResponse | undefined {
 export default AUTH_DISABLED
-  ? (req: NextRequest) => geoRedirect(req) ?? NextResponse.next()
+  ? (req: NextRequest) => geoRedirect(req) ?? withBoardCdnCache(req, NextResponse.next())
   : clerkMiddleware(async (auth, req) => {
-      const { userId } = await auth()
-
       const geo = geoRedirect(req)
@@ -68,11 +88,20 @@ export default AUTH_DISABLED
 
-      // Redirect authenticated users away from auth pages
-      if (isAuthRoute(req) && userId) {
-        return NextResponse.redirect(new URL('/dashboard', req.url))
-      }
+      // userId is used ONLY by the two branches below (signed-in users off the auth pages, anonymous users
+      // off the member routes). Resolving the session on every other matched request -- every public picks
+      // page and API proxy hit -- was pure per-request cost, so it now happens only on those routes.
+      if (isAuthRoute(req) || isProtectedRoute(req)) {
+        const { userId } = await auth()
+
+        // Redirect authenticated users away from auth pages
+        if (isAuthRoute(req) && userId) {
+          return NextResponse.redirect(new URL('/dashboard', req.url))
+        }
 
-      // Protect dashboard and member routes
-      if (isProtectedRoute(req) && !userId) {
-        return NextResponse.redirect(new URL('/login', req.url))
+        // Protect dashboard and member routes
+        if (isProtectedRoute(req) && !userId) {
+          return NextResponse.redirect(new URL('/login', req.url))
+        }
       }
+
+      return withBoardCdnCache(req, NextResponse.next())
     })
@@ -88,4 +117,10 @@ export const config = {
     // /api/stats (the summary proxies) stays excluded: it serves public season aggregates and never reads the viewer.
-    '/((?!_next|api/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools)(?:/|$)|results$|analytics$|tools$|models(?:/|$)|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
-    '/(api(?!/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools)(?:/|$))|trpc)(.*)',
+    // Also excluded: /api/webhooks (the Stripe webhook verifies its own signature) and /api/cron (checks
+    // CRON_SECRET itself) -- neither reads a Clerk session, so a middleware run bought them nothing. The purely
+    // static public pages (learn, about, legal, pricing, compare, blocked, the three calculator pages) read no
+    // session and are not geo-gated paths, so they are excluded too; /picks stays matched because the geo
+    // redirect above applies to it. NOTE for whoever merges the anon-traffic PR: keep /api/collect excluded
+    // from this same list when it lands -- the two exclusion sets compose.
+    '/((?!_next|api/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools|webhooks|cron)(?:/|$)|results$|analytics$|tools$|tools/(?:boost-ev|kelly-calculator|odds-calculator)$|models(?:/|$)|learn(?:/|$)|about$|legal(?:/|$)|pricing$|compare(?:/|$)|blocked$|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
+    '/(api(?!/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools|webhooks|cron)(?:/|$))|trpc)(.*)',
   ],
```

#### beezy-vip/tests/api-proxy-caching.test.ts (+146/-0)

```diff
diff --git a/beezy-vip/tests/api-proxy-caching.test.ts b/beezy-vip/tests/api-proxy-caching.test.ts
new file mode 100644
index 0000000..4627cdb
--- /dev/null
+++ b/beezy-vip/tests/api-proxy-caching.test.ts
@@ -0,0 +1,146 @@
+/** @jest-environment node */
+/**
+ * Fluid Active CPU guardrails: the browser-facing proxy routes must share their upstream Cloud Run fetch
+ * through the Next Data Cache (never `cache: 'no-store'`), and the anonymous, parameter-only routes must
+ * let the CDN share the response itself. The windows mirror lib/betting-api.ts's server-side fetchers for
+ * the same endpoints (60s live boards, 300s aggregates). If a route regresses to no-store, this fails.
+ */
+import { NextRequest } from 'next/server'
+import type { Viewer } from '../lib/access'
+
+const getViewerMock = jest.fn()
+const getUserIdMock = jest.fn()
+jest.mock('@/lib/auth', () => ({
+  getViewer: () => getViewerMock(),
+  getUserId: () => getUserIdMock(),
+}))
+
+const free: Viewer = { tier: 'public', sport: null }
+
+let fetchMock: jest.Mock
+beforeEach(() => {
+  jest.resetModules()
+  process.env.BETTING_API_URL = 'https://api.example.test'
+  process.env.BETTING_API_KEY = 'server-secret'
+  delete process.env.ENFORCE_TIERS
+  getViewerMock.mockResolvedValue(free)
+  getUserIdMock.mockResolvedValue('user_1')
+  fetchMock = jest.fn().mockResolvedValue({ ok: true, status: 200, json: async () => ({}) })
+  global.fetch = fetchMock as unknown as typeof fetch
+})
+
+async function call(routePath: string, url: string, payload: unknown = {}) {
+  fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => payload })
+  const mod = await import(routePath)
+  return mod.GET(new NextRequest(url))
+}
+
+function upstreamInit() {
+  expect(fetchMock).toHaveBeenCalledTimes(1)
+  return fetchMock.mock.calls[0][1] as { cache?: string; next?: { revalidate?: number } }
+}
+
+describe('live-board proxies share the upstream fetch for 60s (viewer cut still runs per request)', () => {
+  it('/api/picks', async () => {
+    const res = await call('@/app/api/picks/route', 'http://localhost/api/picks?sport=all', { picks: [] })
+    expect(res.status).toBe(200)
+    const init = upstreamInit()
+    expect(init.cache).toBeUndefined()
+    expect(init.next?.revalidate).toBe(60)
+  })
+
+  it('/api/ev', async () => {
+    const res = await call('@/app/api/ev/route', 'http://localhost/api/ev?sport=all', {})
+    expect(res.status).toBe(200)
+    const init = upstreamInit()
+    expect(init.cache).toBeUndefined()
+    expect(init.next?.revalidate).toBe(60)
+  })
+
+  it('/api/projections', async () => {
+    const res = await call('@/app/api/projections/route', 'http://localhost/api/projections?sport=nba', { rows: [] })
+    expect(res.status).toBe(200)
+    const init = upstreamInit()
+    expect(init.cache).toBeUndefined()
+    expect(init.next?.revalidate).toBe(60)
+  })
+})
+
+describe('aggregate proxies share the upstream fetch for 300s', () => {
+  it('/api/trends (access gate still runs first)', async () => {
+    const res = await call('@/app/api/trends/route', 'http://localhost/api/trends?player=x&stat=points', { ok: 1 })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+  })
+
+  it('/api/shot-chart (access gate still runs first)', async () => {
+    const res = await call('@/app/api/shot-chart/route', 'http://localhost/api/shot-chart?player=x', { ok: 1 })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+  })
+
+  it('/api/edge-enrich', async () => {
+    const res = await call('@/app/api/edge-enrich/route', 'http://localhost/api/edge-enrich?date=2026-11-02', { date: '2026-11-02', players: {} })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+  })
+
+  it('/api/stats/clv (login gate still runs first; response is not CDN-shared)', async () => {
+    const res = await call('@/app/api/stats/clv/route', 'http://localhost/api/stats/clv?days=90', { data: [] })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+    expect(res.headers.get('cache-control') ?? '').not.toContain('s-maxage')
+  })
+
+  it('/api/slate/today (login gate still runs first; response is not CDN-shared)', async () => {
+    const res = await call('@/app/api/slate/today/route', 'http://localhost/api/slate/today', { games: [] })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+    expect(res.headers.get('cache-control') ?? '').not.toContain('s-maxage')
+  })
+})
+
+describe('anonymous parameter-only routes are CDN-shared (s-maxage + SWR)', () => {
+  it('/api/sparkline', async () => {
+    const res = await call('@/app/api/sparkline/route', 'http://localhost/api/sparkline?days=30', { sparkline: [] })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+    expect(res.headers.get('cache-control')).toContain('s-maxage=300')
+    expect(res.headers.get('cache-control')).toContain('stale-while-revalidate=600')
+  })
+
+  it('/api/stats', async () => {
+    const res = await call('@/app/api/stats/route', 'http://localhost/api/stats', { overall: {} })
+    expect(res.status).toBe(200)
+    expect(res.headers.get('cache-control')).toContain('s-maxage=300')
+  })
+
+  it('/api/stats/summary', async () => {
+    const res = await call('@/app/api/stats/summary/route', 'http://localhost/api/stats/summary', { overall: {}, bySystem: [] })
+    expect(res.status).toBe(200)
+    expect(res.headers.get('cache-control')).toContain('s-maxage=300')
+  })
+
+  it('/api/analytics', async () => {
+    const res = await call('@/app/api/analytics/route', 'http://localhost/api/analytics', { deep: true })
+    expect(res.status).toBe(200)
+    expect(upstreamInit().next?.revalidate).toBe(300)
+    expect(res.headers.get('cache-control')).toContain('s-maxage=300')
+  })
+
+  it('/api/tools/kelly (pure math, longer window)', async () => {
+    const { GET } = await import('@/app/api/tools/kelly/route')
+    const res = await GET(new NextRequest('http://localhost/api/tools/kelly?bankroll=1000&odds=-110&prob=0.55'))
+    expect(res.status).toBe(200)
+    expect(res.headers.get('cache-control')).toContain('s-maxage=3600')
+    expect(fetchMock).not.toHaveBeenCalled()
+  })
+
+  it('/api/tools/odds-calc (pure math, longer window)', async () => {
+    const { GET } = await import('@/app/api/tools/odds-calc/route')
+    const res = await GET(new NextRequest('http://localhost/api/tools/odds-calc?odds1=-110&odds2=-110'))
+    expect(res.status).toBe(200)
+    expect(res.headers.get('cache-control')).toContain('s-maxage=3600')
+    expect(fetchMock).not.toHaveBeenCalled()
+  })
+})
```

#### beezy-vip/tests/board-loader.test.ts (+38/-0)

```diff
diff --git a/beezy-vip/tests/board-loader.test.ts b/beezy-vip/tests/board-loader.test.ts
new file mode 100644
index 0000000..d1f95cd
--- /dev/null
+++ b/beezy-vip/tests/board-loader.test.ts
@@ -0,0 +1,38 @@
+/** @jest-environment node */
+/**
+ * loadSportBoardForPage is the picks pages' loader: while tier gating is OFF it must never resolve the
+ * Clerk session (the access policy ignores the viewer, and the board result is cached instead); the moment
+ * ENFORCE_TIERS=1 turns gating on it must load per-viewer through getViewer().
+ */
+const getViewerMock = jest.fn()
+jest.mock('@/lib/auth', () => ({ getViewer: () => getViewerMock() }))
+jest.mock('@/lib/betting-api', () => ({
+  apiGetPicks: async () => [],
+  apiGetTodayAllPredictions: async () => [],
+  apiGetTodaySlate: async () => null,
+  apiGetEvFeed: async () => null,
+  apiGetSportProjections: async () => null,
+}))
+
+import { loadSportBoardForPage } from '../lib/board-page-loader'
+
+beforeEach(() => {
+  jest.clearAllMocks()
+  delete process.env.ENFORCE_TIERS
+  getViewerMock.mockResolvedValue({ tier: 'public', sport: null })
+})
+
+describe('loadSportBoardForPage', () => {
+  it('gating OFF: loads the board without resolving the Clerk session', async () => {
+    const board = await loadSportBoardForPage('mlb', { day: 'today', view: 'picks' })
+    expect(board.rows).toEqual([])
+    expect(getViewerMock).not.toHaveBeenCalled()
+  })
+
+  it('gating ON (ENFORCE_TIERS=1): resolves the viewer and loads per-viewer', async () => {
+    process.env.ENFORCE_TIERS = '1'
+    const board = await loadSportBoardForPage('mlb', { day: 'today', view: 'picks' })
+    expect(board.rows).toEqual([])
+    expect(getViewerMock).toHaveBeenCalled()
+  })
+})
```

#### beezy-vip/tests/middleware-board-cache.test.ts (+64/-0)

```diff
diff --git a/beezy-vip/tests/middleware-board-cache.test.ts b/beezy-vip/tests/middleware-board-cache.test.ts
new file mode 100644
index 0000000..6d53b69
--- /dev/null
+++ b/beezy-vip/tests/middleware-board-cache.test.ts
@@ -0,0 +1,64 @@
+/** @jest-environment node */
+/**
+ * The canonical picks boards are CDN-cached at the edge ONLY under the exact conditions middleware.ts
+ * documents: GET, no query string, tier gating off, no Clerk session cookie, a real sport slug, and not
+ * the systems/projections subpaths. Anything else must come back without a shared Cache-Control header.
+ * (The matcher test mocks Clerk the same way; here the callback itself is exercised.)
+ */
+jest.mock('@clerk/nextjs/server', () => ({
+  clerkMiddleware: (fn: unknown) => fn,
+  createRouteMatcher: () => () => false,
+}))
+
+import middleware from '@/middleware'
+
+type Handler = (auth: () => Promise<{ userId: string | null }>, req: unknown) => Promise<Response | undefined>
+const handler = middleware as unknown as Handler
+
+function req(path: string, opts: { cookie?: string; method?: string } = {}) {
+  return {
+    method: opts.method ?? 'GET',
+    nextUrl: new URL(`http://localhost${path}`),
+    url: `http://localhost${path}`,
+    headers: new Headers(),
+    cookies: { get: (name: string) => (opts.cookie && name === '__session' ? { name, value: opts.cookie } : undefined) },
+  }
+}
+
+const cacheControl = async (path: string, opts?: { cookie?: string; method?: string }) =>
+  (await handler(async () => ({ userId: null }), req(path, opts)))?.headers.get('cache-control') ?? ''
+
+beforeEach(() => { delete process.env.ENFORCE_TIERS })
+
+describe('board CDN cache (middleware)', () => {
+  it.each(['/picks/nfl', '/picks/mlb', '/picks/mlb/sb', '/picks/nba/points'])(
+    'caches the canonical board %s',
+    async (path) => { expect(await cacheControl(path)).toContain('s-maxage=60') },
+  )
+
+  it.each([
+    '/picks/nfl?tier=official',   // filtered variants are never shared
+    '/picks/nfl/systems',         // already ISR
+    '/picks/nfl/projections',     // a redirect, not a board
+    '/picks/games',               // not a sport board
+    '/picks/history',
+    '/picks',                     // Top Signals: not covered by the board rule
+    '/ev',
+    '/picks/golf',                // not a registered sport
+  ])('does not cache %s', async (path) => {
+    expect(await cacheControl(path)).not.toContain('s-maxage')
+  })
+
+  it('never caches for a signed-in visitor (session cookie present)', async () => {
+    expect(await cacheControl('/picks/nfl', { cookie: 'sess_123' })).not.toContain('s-maxage')
+  })
+
+  it('never caches a non-GET', async () => {
+    expect(await cacheControl('/picks/nfl', { method: 'POST' })).not.toContain('s-maxage')
+  })
+
+  it('stops caching the moment tier gating turns on', async () => {
+    process.env.ENFORCE_TIERS = '1'
+    expect(await cacheControl('/picks/nfl')).not.toContain('s-maxage')
+  })
+})
```

#### beezy-vip/tests/middleware-matcher.test.ts (+28/-0)

```diff
diff --git a/beezy-vip/tests/middleware-matcher.test.ts b/beezy-vip/tests/middleware-matcher.test.ts
index 8db167c..45a3d64 100644
--- a/beezy-vip/tests/middleware-matcher.test.ts
+++ b/beezy-vip/tests/middleware-matcher.test.ts
@@ -38,2 +38,16 @@ describe('middleware matcher coverage for session-reading API routes', () => {
     '/',
+    // Self-authenticating routes: the Stripe webhook verifies its signature, the cron checks CRON_SECRET.
+    '/api/webhooks/stripe',
+    '/api/cron/stripe-reconcile',
+    // Purely static public pages: no session read, not geo-gated paths.
+    '/learn',
+    '/learn/f5-betting-mlb',
+    '/about',
+    '/legal/privacy',
+    '/pricing',
+    '/compare/oddsjam-alternative',
+    '/blocked',
+    '/tools/kelly-calculator',
+    '/tools/odds-calculator',
+    '/tools/boost-ev',
   ])('middleware stays excluded for the public surface %s', (path) => {
@@ -41,2 +55,16 @@ describe('middleware matcher coverage for session-reading API routes', () => {
   })
+
+  it.each([
+    // Member tools stay matched even though other /tools pages are excluded.
+    '/tools/bet-tracker',
+    '/tools/clv-tracker',
+    '/tools/slate',
+    '/api/user/bankroll',
+    '/api/picks',
+    '/api/ev',
+    '/login',
+    '/signup',
+  ])('middleware still runs for %s', (path) => {
+    expect(runs(path)).toBe(true)
+  })
 })
```

## PR #189: feat(nba): right-skewed points marginal from the #186 calibration study

- URL: https://github.com/lmaynor/mlb-betting/pull/189 | State: OPEN, unmerged | Branch: `feat/nba-skewed-points-marginal` @ 554cc0326 -> main @ 273cdf6a2

### PR body

**Awaiting Argon review per Luc's process - do not merge before that.**

## Why

PR #186's walk-forward (docs/analysis/nba_joint_simulator_2026-11-05.md, section 3) showed the board prices NBA points with a symmetric Normal (sd = cv x mu) that is badly calibrated, while the simulator's points draws - points built as 3 x threes + nonthree points, each leg calibrated to the engine's own (mu, sd) - are not:

| lines | ECE Normal -> skewed | log-score gain | z |
|---|---|---|---|
| L10 proxy | 0.0471 -> 0.0053 | +0.0047 | +9.0 |
| model-centred | 0.026 -> 0.011 | +0.0071 | +25.3 |

34,429 held-out player-games (2024-25 + 2025-26). The study's own reading: the finding is "the points Normal is miscalibrated", and "the same gain should be available from a skewed points marginal without any simulator." This PR is that marginal.

## The construction (ev/daily_projections.py)

Points X = 3T + N, priced at the board's own (mu, sd) - the projected mean and the measured spread are preserved exactly; only the shape changes.

- **T** = the player's own threes component (mu3, sd3 from _nba_component("threes")), as a NegBin - the identical distribution that prices his threes leg, so the points leg and the threes leg share one threes distribution.
- **N** = residual mean max(mu - 3 mu3, 0.05 mu) (the simulator's floor, joint_sim.py verbatim) and residual variance sd^2 - 9 sd3^2 under independence, as a NegBin when over-dispersed and a continuity-corrected gamma (nba.props.dist's device for points) when not. Gamma legs are Sheppard-corrected (var - 1/12) so binning does not inflate the variance.
- Wiring: _nba_component("points") carries mu3/sd3; p_over / proj_range use the skewed marginal only when a split is supplied (make_row scales mu3 by the same calibration multiplier as mu; proj_p10/p90 now come from the priced distribution). engine_eval._p_over forwards the split, so the walk-forward harness measures the board as served. Whole-number lines follow the repo's count-family convention (push mass is neither over nor under).

## Adaptation from the study's version (flagged per instructions)

The simulator has no closed-form (mu, cv) -> distribution mapping: its marginal is emergent from the joint mechanism (team pies, multinomial splits, minutes and form factors). This is the closest faithful adaptation: same decomposition, same component targets, same mean and sd. Differences: (1) the two legs are independent here; in the simulator's draws corr(T, N) measures 0.05-0.13 (shared minutes/form vs pie competition roughly cancel), a second-order effect on the sum's shape; (2) degenerate board inputs the simulator never faces (its calibration can let variance float) are handled by an explicit ladder - shrink the threes variance so the nonthree leg keeps a floor of dispersion, else a single discretised gamma on the total, which still keeps the mean, the sd and a right skew.

## Flag

NBA_SKEWED_POINTS, default ON. "0" -> _nba_component supplies no split and every price is the exact old Normal (pinned bit-for-bit in tests).

## NOT changed

- pra / pr / pa / ra: stay on their moment-matched Normal. #186's anchored mode showed the dependence alone is worth ~0 on combos and the structural combo gain was the points shape flowing through the sums; a skewed combo needs a convolution this change does not build. (Their component moments are untouched - the points component's mu and sd do not change.)
- Every other stat and sport; all projected means and sds; the threes/rebounds/assists legs themselves.
- nba/sim's anchored mode still reads the board's points leg as a Normal (its Marginal inputs are unchanged) - a research-tool nuance, not a serving path.

Cost note: _nba_component("points") now also computes the threes component (including when points is a combo member).

## Validation

- New tests/test_nba_skewed_points.py (15 tests): mean/variance preservation across archetypes and degenerate inputs, positive skew with the expected P(over) directions vs the Normal, CDF/push conventions, the kill switch at component level, and the closed form against the simulator's own structural draws.
- Closed form vs simulator (offline, synthetic consistent archetypes, 20k draws): mean |P(over) error| across five model-centred lines 0.007-0.016 for the skewed form vs 0.022-0.029 for the Normal - the study's direction and rough magnitude. One archetype is pinned as a regression test at 6k draws.
- Existing suites: NBA/projection set 136 passed; full repo suite 3,511 passed with a failure set byte-identical to clean main (41 failed + 9 errors pre-existing, incl. 5 in test_nba_inseason_gamelogs.py; zero regressions, +15 new passes).
- NOT re-run: the 34k-game calibration itself. The held-out masters live in GCS, not in the repo, so this relies on the study's published numbers plus the unit and simulator-shape checks above.

### Commits

- 554cc03 feat(nba): right-skewed points marginal from the #186 calibration study

### Diffstat

```
 CONTEXT.md                      |   9 ++
 ev/daily_projections.py         | 169 +++++++++++++++++++++++++++++--
 nba/props/engine_eval.py        |   2 +-
 tests/test_nba_skewed_points.py | 214 ++++++++++++++++++++++++++++++++++++++++
 4 files changed, 385 insertions(+), 9 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+9/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 6347e66..2dd6aa1 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4549 +4549,10 @@ Code: `mlb_core/odds/props_residual.py` (model, features, expanding-window proto
   game being priced; this study uses `ship_noabs` only. (6) NFL identity loses ~31% of consensus rows (names that do not resolve to a player-week).
+
+## 26. NBA points: skewed 3 x threes + nonthree marginal replaces the Normal (2026-11-05)
+
+PR #186's walk-forward showed the board's symmetric Normal for NBA points is miscalibrated (ECE 0.047 at the L10 proxy line) where the simulator's points shape -- points built as 3 x threes + nonthree points, each leg calibrated to the engine's own (mu, sd) -- cut ECE to 0.005 and gained +0.0047 / +0.0071 log score (z +9.0 / +25.3) on 34,429 held-out player-games. `ev/daily_projections.py` now prices NBA points with the closed form of that marginal: the threes leg is the player's own NegBin threes marginal (the same distribution that prices his threes leg), the nonthree leg takes the residual mean (simulator's floor: max(mu - 3 mu3, 0.05 mu)) and the residual variance under independence (the simulator's measured corr(threes, nonthree) is 0.05-0.13), as a NegBin when over-dispersed and a continuity-corrected gamma when not. The projected mean and the board sd are preserved exactly; only the shape changes. `proj_range` for points reads the same distribution, so the shown p10/p90 and the shown probabilities agree.
+
+- **Wiring:** `_nba_component("points")` also computes the player's threes component and carries it as `mu3` / `sd3`; `p_over` / `proj_range` price the skewed marginal only when a split is supplied. `engine_eval._p_over` (and through it `scripts/nba_engine_vs_market.py`) forwards the split, so the walk-forward harness measures the board as served.
+- **Kill switch:** `NBA_SKEWED_POINTS=0` -- `_nba_component` then supplies no split and every price is the exact old Normal (pinned bit-for-bit in tests).
+- **Scope:** points only. pra / pr / pa / ra stay on their moment-matched Normal: #186's anchored mode showed the dependence alone is worth ~0 on combos (the structural combo gain was the points shape flowing through the sums), and a skewed combo would need a convolution this change does not build. No other sport changes. `nba/sim`'s anchored mode still treats the board's points leg as a Normal (its Marginal inputs are unchanged); that is a research-tool nuance, not a serving path.
+- **Validation:** `tests/test_nba_skewed_points.py` (15 tests): mean/variance preservation across archetypes and degenerate inputs, skew direction vs the Normal, the whole-line push convention, the kill switch, and the closed form vs the simulator's own structural draws (mean |P(over) error| roughly a third of the Normal's, as in the study). The study's held-out masters live in GCS, not the repo, so the 34k-game calibration was not re-run; the numbers above are the study's published ones.
```

#### ev/daily_projections.py (+161/-8)

```diff
diff --git a/ev/daily_projections.py b/ev/daily_projections.py
index d30ae70..817384b 100644
--- a/ev/daily_projections.py
+++ b/ev/daily_projections.py
@@ -39,3 +39,5 @@ load them. It runs an empirical estimator instead -- engine "empirical_ewm_v2":
             fit from the league's own within-player game-to-game variance in the same master. The NORMAL family's spread
-            is tied to the UNCALIBRATED mean (cv was measured against raw trailing means).
+            is tied to the UNCALIBRATED mean (cv was measured against raw trailing means). One exception: NBA points
+            prices the right-skewed 3 x threes + nonthree marginal from the PR #186 study (same mu, same sd, skewed
+            shape; NBA_SKEWED_POINTS=0 reverts), see the block above p_over.
     evidence: python -m nfl.props.engine_eval (walk-forward replay of THIS code, accuracy only -- see
@@ -70,3 +72,3 @@ import numpy as np
 import pandas as pd
-from scipy.stats import nbinom, norm
+from scipy.stats import gamma, nbinom, norm
 
@@ -169,2 +171,10 @@ def trained_enabled() -> bool:
 
+def nba_skewed_points_enabled() -> bool:
+    """NBA_SKEWED_POINTS=0 reverts NBA points pricing to the symmetric Normal; anything else (the default) prices points
+    with the right-skewed 3 x threes + nonthree marginal from the PR #186 calibration study (see _nba_component, which
+    only supplies the threes split while this is on, so every consumer falls back to the exact old Normal when it is off)."""
+    import os
+    return os.environ.get("NBA_SKEWED_POINTS", "1").strip() != "0"
+
+
 def load_trained(now: datetime | None = None) -> dict:
@@ -887,4 +897,121 @@ def project_mu(hist: list, halflife: float, opp_factor: float = 1.0, ewm_weight:
 
+# -------------------------------------------------------------------------------- NBA points skewed marginal
+# The PR #186 walk-forward (nba/sim, docs/analysis/nba_joint_simulator_2026-11-05.md) found the board's symmetric
+# Normal for NBA points badly calibrated (ECE 0.047 at the L10 proxy line) where the simulator's points draws --
+# points built as 3 x threes + nonthree points, each leg calibrated to the engine's own (mu, sd) -- cut ECE to
+# 0.005 and gained +0.0047 / +0.0071 log score (z +9.0 / +25.3) on 34,429 held-out player-games. This is the closed
+# form of that marginal at the board's (mu, sd), so the projected mean and the measured spread are preserved
+# exactly and only the shape changes:
+#   threes leg    = the board's own NegBin threes marginal (mu3, sd3 from the player's threes component);
+#   nonthree leg  = residual mean max(mu - 3 mu3, 0.05 mu) (the simulator's floor) and residual variance
+#                   sd^2 - 9 sd3^2 under independence (the simulator's measured corr(threes, nonthree) in its
+#                   draws is 0.05-0.13, second-order), as a NegBin when over-dispersed and a continuity-corrected
+#                   gamma (nba.props.dist's device for points) when it is not;
+#   degenerate inputs (the board's threes dispersion leaves no room for the split) shrink the threes variance so
+#   the nonthree leg keeps a floor of dispersion, and beyond that fall back to a single discretised gamma on the
+#   total, which still keeps the mean, the sd and a right skew. Kill switch: NBA_SKEWED_POINTS=0 (see
+#   nba_skewed_points_enabled); _nba_component then supplies no split and every price is the old Normal.
+_SKEW_NT_VAR_FRAC = 0.35          # floor on the nonthree leg's variance, as a fraction of its mean
+
+
+def _negbin_n_p(mu: float, var: float) -> tuple[float, float]:
+    """(n, p) of a NegBin with this mean and variance (alpha clipped at 1e-6, the nba.sim.Marginal convention)."""
+    a = max((var - mu) / max(mu * mu, 1e-9), 1e-6)
+    n = 1.0 / a
+    return n, n / (n + mu)
+
+
+def _gamma_disc_params(mu: float, var: float) -> tuple[float, float]:
+    """(shape, scale) of a gamma to be read through the continuity correction P(Y <= k) = F(k + 0.5): binning a
+    continuous density onto the integers adds ~1/12 of variance (Sheppard), so the shape is fit to var - 1/12."""
+    gv = var - 1.0 / 12.0 if var > 0.5 else var
+    gv = max(gv, 1e-6)
+    return mu * mu / gv, gv / mu
+
+
+def _skew_comp_cdf(comp: tuple, k) -> np.ndarray:
+    """P(Y <= k) for integer k (array) under a ("negbin", n, p) or ("gamma", shape, scale) component; k < 0 -> 0."""
+    kind, a, b = comp
+    if kind == "negbin":
+        return nbinom.cdf(k, a, b)
+    return gamma.cdf(np.asarray(k, dtype=float) + 0.5, a, scale=b)
+
+
+def _nba_points_skew_components(mu: float, sd: float, mu3: float, sd3: float):
+    """(threes, nonthree) components of the skewed points marginal; threes is None when the player has no threes
+    leg (the total is then the nonthree component alone). Returns None when the split cannot be carried at all."""
+    var = sd * sd
+    if not (mu > 0 and var > 0):
+        return None
+    if mu3 <= 0 or sd3 <= 0:
+        nt = ("negbin",) + _negbin_n_p(mu, var) if var >= mu else ("gamma",) + _gamma_disc_params(mu, var)
+        return None, nt
+    var3 = sd3 * sd3
+    mu_nt = max(mu - 3.0 * mu3, 0.05 * mu)
+    var_nt = var - 9.0 * var3
+    if var_nt < _SKEW_NT_VAR_FRAC * mu_nt:
+        if var < 9.0 * mu3 + _SKEW_NT_VAR_FRAC * mu_nt:
+            return None
+        var3 = (var - _SKEW_NT_VAR_FRAC * mu_nt) / 9.0
+        var_nt = _SKEW_NT_VAR_FRAC * mu_nt
+    t = ("negbin",) + _negbin_n_p(mu3, var3)
+    nt = ("negbin",) + _negbin_n_p(mu_nt, var_nt) if var_nt >= mu_nt else ("gamma",) + _gamma_disc_params(mu_nt, var_nt)
+    return t, nt
+
+
+def nba_points_skew_cdf(k: float, mu: float, sd: float, mu3: float, sd3: float) -> float:
+    """P(X <= k) for NBA points X = 3T + N under the skewed marginal above. k is floored, matching the count
+    families' convention in p_over: a whole-number line is a push, neither over nor under."""
+    k = math.floor(k)
+    comps = _nba_points_skew_components(mu, sd, mu3, sd3)
+    if comps is None:
+        var = max(sd * sd, 1e-9)
+        shape, scale = _gamma_disc_params(mu, var)
+        return float(gamma.cdf(k + 0.5, shape, scale=scale)) if mu > 0 else (0.0 if k < 0 else 1.0)
+    t, nt = comps
+    if t is None:
+        return float(_skew_comp_cdf(nt, np.array([float(k)]))[0])
+    top = int(nbinom.ppf(1.0 - 1e-10, t[1], t[2])) + 2
+    ts = np.arange(top + 1)
+    pmf = nbinom.pmf(ts, t[1], t[2])
+    return float(np.sum(pmf * _skew_comp_cdf(nt, k - 3.0 * ts)))
+
+
+def _nba_points_skew_pmf(mu: float, sd: float, mu3: float, sd3: float, kmax: int) -> np.ndarray:
+    """P(X = x) for x = 0..kmax under the skewed marginal (proj_range's quantiles)."""
+    out = np.zeros(kmax + 1)
+    xs = np.arange(kmax + 1)
+    comps = _nba_points_skew_components(mu, sd, mu3, sd3)
+    if comps is None:
+        var = max(sd * sd, 1e-9)
+        shape, scale = _gamma_disc_params(mu, var)
+        cdf = gamma.cdf(xs + 0.5, shape, scale=scale) if mu > 0 else (xs >= 0).astype(float)
+        out[0] = cdf[0]
+        out[1:] = np.diff(cdf)
+        return out
+    t, nt = comps
+    if nt[0] == "negbin":
+        pmf_n = nbinom.pmf(xs, nt[1], nt[2])
+    else:
+        cdfn = gamma.cdf(xs + 0.5, nt[1], scale=nt[2])
+        pmf_n = np.empty(kmax + 1)
+        pmf_n[0] = cdfn[0]
+        pmf_n[1:] = np.diff(cdfn)
+    if t is None:
+        return pmf_n
+    top = int(nbinom.ppf(1.0 - 1e-10, t[1], t[2])) + 2
+    for tt in range(top + 1):
+        w = float(nbinom.pmf(tt, t[1], t[2]))
+        if w <= 1e-13:
+            continue
+        shift = 3 * tt
+        if shift > kmax:
+            break
+        out[shift:] += w * pmf_n[:kmax + 1 - shift]
+    return out
+
+
 def p_over(family: str, mu: float, line: float, ctx: StatContext, sd_mu: float | None = None,
-           sd: float | None = None, alpha: float | None = None, zi: float = 0.0) -> float | None:
+           sd: float | None = None, alpha: float | None = None, zi: float = 0.0,
+           mu3: float | None = None, sd3: float | None = None) -> float | None:
     """P(X > line) under the stat's family. `line` is the book's number (x.5 for nearly everything). `sd_mu` is the mean
@@ -892,3 +1019,5 @@ def p_over(family: str, mu: float, line: float, ctx: StatContext, sd_mu: float |
     `sd` / `alpha` (NBA hierarchical path) replace the league-wide Normal sd / NegBin dispersion outright. `zi` > 0 makes
-    the NegBin zero-inflated while keeping `mu` the overall mean (the NegBin part has mean mu / (1 - zi))."""
+    the NegBin zero-inflated while keeping `mu` the overall mean (the NegBin part has mean mu / (1 - zi)).
+    `mu3` / `sd3` (the player's own threes marginal, supplied only by _nba_component and only for NBA points) switch
+    the price to the skewed 3 x threes + nonthree marginal above; without them the price is exactly what it was."""
     if mu is None or not math.isfinite(mu) or line is None:
@@ -907,2 +1036,4 @@ def p_over(family: str, mu: float, line: float, ctx: StatContext, sd_mu: float |
         return float(1.0 - nbinom.cdf(math.floor(line), n, n / (n + mu)))
+    if mu3 is not None and sd3 is not None and sd is not None:
+        return float(1.0 - nba_points_skew_cdf(line, mu, sd, mu3, sd3))
     if sd is not None:
@@ -1000,3 +1131,4 @@ def blend_side_ev(p_blend_over: float | None, side: str | None, best: dict) -> t
 def proj_range(family: str, mu: float, ctx: StatContext, lo: float = 0.10, hi: float = 0.90,
-               sd_mu: float | None = None, sd: float | None = None, alpha: float | None = None, zi: float = 0.0):
+               sd_mu: float | None = None, sd: float | None = None, alpha: float | None = None, zi: float = 0.0,
+               mu3: float | None = None, sd3: float | None = None):
     """(floor, ceiling) = the lo / hi quantiles of the projection's own distribution, or (None, None) for the
@@ -1021,2 +1153,8 @@ def proj_range(family: str, mu: float, ctx: StatContext, lo: float = 0.10, hi: f
         sd = max(ctx.cv * ref, MIN_SD_FRAC * ref, 1e-6)
+    if mu3 is not None and sd3 is not None:
+        # NBA points: quantiles of the same skewed marginal p_over prices, so the shown range and the shown
+        # probabilities describe one distribution.
+        kmax = int(mu + 12.0 * sd) + 20
+        cdf = np.cumsum(_nba_points_skew_pmf(mu, sd, mu3, sd3, kmax))
+        return float(min(int(np.searchsorted(cdf, lo)), kmax)), float(min(int(np.searchsorted(cdf, hi)), kmax))
     return float(max(norm.ppf(lo, mu, sd), 0.0)), float(norm.ppf(hi, mu, sd))
@@ -1204,2 +1342,3 @@ def _nba_component(stat: str, pn: str, rows: list, logs: GameLogs, team, opp, gk
     """One NBA stat's calibrated marginal -> {"mu", "family", "sd", "alpha", "proj"} or None (thin history).
+    Points rows also carry "mu3" / "sd3" (the player's threes marginal) while NBA_SKEWED_POINTS is on.
 
@@ -1249,2 +1388,3 @@ def _nba_component(stat: str, pn: str, rows: list, logs: GameLogs, team, opp, gk
     zi = 0.0
+    mu3 = sd3 = None
     if family == "negbin":
@@ -1263,3 +1403,10 @@ def _nba_component(stat: str, pn: str, rows: list, logs: GameLogs, team, opp, gk
         sd = math.sqrt(sd * sd + extra * mu * mu)
-    return {"mu": mu, "family": family, "sd": sd, "alpha": alpha, "zi": zi, "proj": proj}
+    if stat == "points" and nba_skewed_points_enabled():
+        # the threes split of the skewed points marginal (see the block above p_over): the player's OWN threes
+        # component, so the points leg and the threes leg share one threes distribution. Left None when the kill
+        # switch is off, and every consumer then prices the exact old Normal.
+        t3 = _nba_component("threes", pn, rows, logs, team, opp, gk, start)
+        if t3 is not None:
+            mu3, sd3 = t3["mu"], t3["sd"]
+    return {"mu": mu, "family": family, "sd": sd, "alpha": alpha, "zi": zi, "proj": proj, "mu3": mu3, "sd3": sd3}
 
@@ -1461,5 +1608,11 @@ def make_row(sport, stat, player, pn, rows, sdef, logs, line, cons, at_pt, team,
     if nb is not None:
-        p_model_over = (p_over(nb["family"], mu, line, ctx, sd=nb["sd"], alpha=nb["alpha"], zi=nb["zi"])
+        # NBA points only: the threes split of the skewed marginal, scaled like mu itself (the spread is not
+        # scaled, as with sd). Combo dicts carry no split, so pra / pr / pa keep the Normal.
+        s_mu3 = nb["mu3"] * mult if nb.get("mu3") is not None else None
+        s_sd3 = nb.get("sd3")
+        p_model_over = (p_over(nb["family"], mu, line, ctx, sd=nb["sd"], alpha=nb["alpha"], zi=nb["zi"],
+                               mu3=s_mu3, sd3=s_sd3)
                         if line is not None else None)
-        p_floor, p_ceil = proj_range(nb["family"], mu, ctx, sd=nb["sd"], alpha=nb["alpha"], zi=nb["zi"])
+        p_floor, p_ceil = proj_range(nb["family"], mu, ctx, sd=nb["sd"], alpha=nb["alpha"], zi=nb["zi"],
+                                     mu3=s_mu3, sd3=s_sd3)
     elif dist is not None:
```

#### nba/props/engine_eval.py (+1/-1)

```diff
diff --git a/nba/props/engine_eval.py b/nba/props/engine_eval.py
index 88a1789..571ba81 100644
--- a/nba/props/engine_eval.py
+++ b/nba/props/engine_eval.py
@@ -133,3 +133,3 @@ def _p_over(res: dict, line: float, ctx) -> float:
     return DP.p_over(res["family"], res["mu"], line, ctx, sd=res.get("sd"), alpha=res.get("alpha"),
-                     zi=res.get("zi", 0.0)) or 0.0
+                     zi=res.get("zi", 0.0), mu3=res.get("mu3"), sd3=res.get("sd3")) or 0.0
 
```

#### tests/test_nba_skewed_points.py (+214/-0)

```diff
diff --git a/tests/test_nba_skewed_points.py b/tests/test_nba_skewed_points.py
new file mode 100644
index 0000000..9833a90
--- /dev/null
+++ b/tests/test_nba_skewed_points.py
@@ -0,0 +1,214 @@
+"""NBA skewed points marginal (ev.daily_projections) -- offline, synthetic numbers only.
+
+The construction is the closed form of PR #186's simulator points marginal (points = 3 x threes + nonthree
+points) at the board's own (mu, sd): see the block above p_over in ev/daily_projections.py and
+docs/analysis/nba_joint_simulator_2026-11-05.md. Pins: exact mean / variance preservation, positive skew with
+the expected P(over) directions vs the Normal it replaces, the whole-line push convention of the repo's other
+count families, the degenerate-input fallbacks, the NBA_SKEWED_POINTS kill switch (off = the exact old Normal
+everywhere), and a shape check of the closed form against the simulator's own draws.
+"""
+import math
+from datetime import datetime, timedelta, timezone
+
+import numpy as np
+import pytest
+from scipy.stats import norm
+
+from ev import daily_projections as dp
+from mlb_core.data import cockpit_form as cf
+from nba.sim.joint_sim import GameInput, Marginal, PlayerInput, simulate_game
+
+CTX = dp.StatContext()
+# (mu, sd, mu3, sd3): mutually consistent archetypes (var = 9 var3 + var_nt + a small positive covariance),
+# spanning a star, a three-heavy shooter, a low-threes big and a volatile bench scorer.
+ARCHETYPES = [
+    (27.0, 8.95, 2.8, math.sqrt(5.15)),
+    (20.0, 9.19, 3.6, math.sqrt(7.49)),
+    (18.0, 5.93, 0.4, math.sqrt(0.45)),
+    (10.0, 5.19, 1.2, math.sqrt(1.63)),
+]
+
+
+def _moments(mu, sd, mu3, sd3):
+    kmax = int(mu + 14 * sd) + 30
+    pmf = dp._nba_points_skew_pmf(mu, sd, mu3, sd3, kmax)
+    xs = np.arange(kmax + 1)
+    mean = float((xs * pmf).sum())
+    var = float(((xs - mean) ** 2 * pmf).sum())
+    skew = float(((xs - mean) ** 3 * pmf).sum()) / max(var ** 1.5, 1e-12)
+    return float(pmf.sum()), mean, var, skew
+
+
+@pytest.mark.parametrize("mu,sd,mu3,sd3", ARCHETYPES)
+def test_mean_and_variance_are_the_projections_own(mu, sd, mu3, sd3):
+    mass, mean, var, _ = _moments(mu, sd, mu3, sd3)
+    assert mass == pytest.approx(1.0, abs=1e-6)
+    assert mean == pytest.approx(mu, abs=0.02)
+    assert var == pytest.approx(sd * sd, rel=0.02)
+
+
+@pytest.mark.parametrize("mu,sd,mu3,sd3", ARCHETYPES)
+def test_positive_skew_and_p_over_directions_vs_normal(mu, sd, mu3, sd3):
+    _, _, _, skew = _moments(mu, sd, mu3, sd3)
+    assert skew > 0.2
+    # median below the mean: P(over) at the first half-line above mu is BELOW the Normal's
+    line_mid = math.floor(mu) + 0.5
+    p_skew = dp.p_over("normal", mu, line_mid, CTX, sd=sd, mu3=mu3, sd3=sd3)
+    p_norm = 1.0 - norm.cdf((line_mid - mu) / sd)
+    assert p_skew < p_norm
+    # and the far right tail is FATTER than the Normal's
+    line_tail = math.floor(mu + 2.5 * sd) + 0.5
+    p_skew = dp.p_over("normal", mu, line_tail, CTX, sd=sd, mu3=mu3, sd3=sd3)
+    p_norm = 1.0 - norm.cdf((line_tail - mu) / sd)
+    assert p_skew > p_norm
+
+
+def test_cdf_is_a_cdf_and_whole_lines_push():
+    mu, sd, mu3, sd3 = ARCHETYPES[0]
+    ks = np.arange(-2, 80)
+    cdf = np.array([dp.nba_points_skew_cdf(k, mu, sd, mu3, sd3) for k in ks])
+    assert np.all(np.diff(cdf) >= -1e-12)
+    assert cdf[0] == 0.0 and cdf[-1] > 0.999
+    # whole-number line: P(over) = 1 - CDF(line) (the push mass belongs to neither side), the same
+    # convention as the NegBin branch of p_over; a half line just above it prices identically.
+    p_int = dp.p_over("normal", mu, 24.0, CTX, sd=sd, mu3=mu3, sd3=sd3)
+    assert p_int == pytest.approx(1.0 - dp.nba_points_skew_cdf(24, mu, sd, mu3, sd3))
+    assert p_int == pytest.approx(dp.p_over("normal", mu, 24.5, CTX, sd=sd, mu3=mu3, sd3=sd3))
+
+
+def test_degenerate_inputs_stay_valid_distributions():
+    cases = [
+        (25.0, 7.5, 0.0, 0.0),        # no threes leg at all: the total is the nonthree component
+        (20.0, 6.4, 3.6, 2.74),       # inconsistent board pair (threes dispersion too big for the points sd)
+        (12.0, 3.0, 3.4, 2.9),        # deeply inconsistent: single discretised-gamma fallback
+        (30.0, 36.0, 4.0, 3.0),       # cv > 1
+        (5.0, 1.2, 0.2, 0.5),         # small mu, tight sd
+    ]
+    for mu, sd, mu3, sd3 in cases:
+        mass, mean, var, skew = _moments(mu, sd, mu3, sd3)
+        assert mass == pytest.approx(1.0, abs=1e-3)          # the cv > 1 case's tail outruns the pmf window
+        assert mean == pytest.approx(mu, rel=0.02)
+        assert var == pytest.approx(sd * sd, rel=0.05)
+        assert skew > 0.0
+        for line in (0.5, mu - 1.5, mu + 0.5, mu + 3 * sd):
+            p = dp.p_over("normal", mu, line, CTX, sd=sd, mu3=mu3, sd3=sd3)
+            assert 0.0 <= p <= 1.0
+
+
+def test_no_split_is_the_exact_old_normal():
+    # the kill switch works by _nba_component supplying no split; every price without one must be
+    # bit-identical to the pre-change Normal, on both the explicit-sd and the cv paths.
+    for mu, line in [(24.0, 22.5), (10.0, 12.5), (31.0, 31.5)]:
+        assert dp.p_over("normal", mu, line, CTX, sd=7.0) == 1.0 - norm.cdf((line - mu) / 7.0)
+        ctx = dp.StatContext(cv=0.3)
+        sd = max(0.3 * mu, dp.MIN_SD_FRAC * mu, 1e-6)
+        assert dp.p_over("normal", mu, line, ctx) == 1.0 - norm.cdf((line - mu) / sd)
+        lo, hi = dp.proj_range("normal", mu, CTX, sd=7.0)
+        assert lo == max(norm.ppf(0.10, mu, 7.0), 0.0) and hi == norm.ppf(0.90, mu, 7.0)
+
+
+def test_proj_range_quantiles_match_the_priced_cdf():
+    mu, sd, mu3, sd3 = ARCHETYPES[0]
+    lo, hi = dp.proj_range("normal", mu, CTX, sd=sd, mu3=mu3, sd3=sd3)
+    assert dp.nba_points_skew_cdf(lo - 1, mu, sd, mu3, sd3) < 0.10 <= dp.nba_points_skew_cdf(lo, mu, sd, mu3, sd3) + 1e-9
+    assert dp.nba_points_skew_cdf(hi - 1, mu, sd, mu3, sd3) < 0.90 <= dp.nba_points_skew_cdf(hi, mu, sd, mu3, sd3) + 1e-9
+
+
+# --------------------------------------------------------------------------- wiring: _nba_component and the flag
+START = datetime(2026, 2, 20, 1, 0, tzinfo=timezone.utc)
+
+
+def _mk_rows(name, team, n=30, pts=20.0, fg3a=6.0, fg3m=2.2, seed=1):
+    rng = np.random.default_rng(seed)
+    out = []
+    for i in range(n):
+        m = float(np.clip(32.0 + rng.normal(0, 3.0), 10, 44))
+        k = m / 32.0
+        out.append({"name": name, "team_abbr": team,
+                    "_date": (datetime(2026, 1, 1) + timedelta(days=i)).strftime("%Y-%m-%d"),
+                    "_sort": (datetime(2026, 1, 1) + timedelta(days=i)).strftime("%Y-%m-%d"),
+                    "_opp": "BOS", "season_year": 2025, "minutes": m,
+                    "points": float(max(round(pts * k + rng.normal(0, 3.0)), 0)),
+                    "rebounds": float(max(round(5.0 * k + rng.normal(0, 1.5)), 0)),
+                    "assists": float(max(round(5.0 * k + rng.normal(0, 1.2)), 0)),
+                    "three_points_attempted": float(max(round(fg3a * k + rng.normal(0, 1.2)), 0)),
+                    "three_points_made": float(max(round(fg3m * k + rng.normal(0, 0.9)), 0)),
+                    "free_throws_made": float(max(round(3.0 * k + rng.normal(0, 1.0)), 0)),
+                    "steals": 1.0, "blocks": 0.5, "fouls": 2.5})
+    return out
+
+
+def _logs():
+    idx = {}
+    for j, nm in enumerate(["Pat Guard", "Bo Backup", "Cy Center", "Pf Forward", "Wes Wing"]):
+        idx[cf.norm_name(nm)] = _mk_rows(nm, "LAL", seed=10 + j)
+    idx[cf.norm_name("Opp Man")] = _mk_rows("Opp Man", "BOS", seed=99)
+    return dp.GameLogs("nba", {"all": idx})
+
+
+def _points_component(logs):
+    pn = cf.norm_name("Pat Guard")
+    rows, _ = logs.rows_for("points", pn)
+    return dp._nba_component("points", pn, rows, logs, "LAL", "BOS", "nba:2026-02-19:BOS@LAL", START), pn, rows
+
+
+def test_component_supplies_the_players_own_threes_split(monkeypatch):
+    monkeypatch.delenv("NBA_SKEWED_POINTS", raising=False)
+    logs = _logs()
+    comp, pn, rows = _points_component(logs)
+    assert comp["mu3"] is not None and comp["sd3"] is not None and comp["mu3"] > 0
+    t3 = dp._nba_component("threes", pn, rows, logs, "LAL", "BOS", "nba:2026-02-19:BOS@LAL", START)
+    assert comp["mu3"] == t3["mu"] and comp["sd3"] == t3["sd"]          # one shared threes distribution
+    proj = dp._nba_projection("points", pn, rows, logs, "LAL", "BOS", "nba:2026-02-19:BOS@LAL", START)
+    assert proj["mu3"] == comp["mu3"]
+    combo = dp._nba_projection("pra", pn, rows, logs, "LAL", "BOS", "nba:2026-02-19:BOS@LAL", START)
+    assert combo.get("mu3") is None                                      # combos stay on the Normal
+
+
+def test_kill_switch_restores_the_normal_exactly(monkeypatch):
+    logs = _logs()
+    comp_on, _, _ = _points_component(logs)
+    monkeypatch.setenv("NBA_SKEWED_POINTS", "0")
+    assert not dp.nba_skewed_points_enabled()
+    comp_off, _, _ = _points_component(logs)
+    assert comp_off["mu3"] is None and comp_off["sd3"] is None
+    assert comp_off["mu"] == comp_on["mu"] and comp_off["sd"] == comp_on["sd"]
+    line = math.floor(comp_off["mu"]) + 0.5
+    p = dp.p_over(comp_off["family"], comp_off["mu"], line, logs.context("points"), sd=comp_off["sd"],
+                  mu3=comp_off["mu3"], sd3=comp_off["sd3"])
+    assert p == 1.0 - norm.cdf((line - comp_off["mu"]) / comp_off["sd"])
+
+
+# --------------------------------------------------------------------------- shape vs the simulator itself
+def _nb_marginal(mu, var):
+    a = (var - mu) / (mu * mu)
+    return Marginal("negbin", mu, math.sqrt(var), a)
+
+
+def test_closed_form_tracks_the_simulators_points_marginal():
+    """The simulator's structural draws for one archetype are the ground truth the closed form approximates:
+    across the five model-centred lines its mean |P(over) error| must beat the Normal's, as in the study."""
+    mu, sd, mu3, sd3 = ARCHETYPES[0]
+    tgt = PlayerInput("TGT", "home", 36.0, {
+        "points": Marginal("normal", mu, sd),
+        "rebounds": _nb_marginal(6.0, 6.8), "assists": _nb_marginal(6.0, 7.3),
+        "threes": _nb_marginal(mu3, sd3 * sd3)})
+
+    def generic(name, team, pts_mu):
+        return PlayerInput(name, team, 24.0, {
+            "points": Marginal("normal", pts_mu, 0.32 * pts_mu),
+            "rebounds": _nb_marginal(5.0, 5.8), "assists": _nb_marginal(3.5, 4.0),
+            "threes": _nb_marginal(1.5, 1.8)})
+
+    home = [tgt] + [generic(f"H{i}", "home", 12.0) for i in range(7)]
+    away = [generic(f"A{i}", "away", 13.0) for i in range(8)]
+    draws = simulate_game(GameInput("skew-test", home + away), n=6000, seed=11, marginals="structural")
+    pts = draws.series("TGT", "points")
+    err_skew, err_norm = [], []
+    for z in (-1.0, -0.5, 0.0, 0.5, 1.0):
+        line = math.floor(mu + z * sd) + 0.5
+        p_sim = float((pts > line).mean())
+        err_skew.append(abs(dp.p_over("normal", mu, line, CTX, sd=sd, mu3=mu3, sd3=sd3) - p_sim))
+        err_norm.append(abs((1.0 - norm.cdf((line - mu) / sd)) - p_sim))
+    assert float(np.mean(err_skew)) < float(np.mean(err_norm))
+    assert float(np.mean(err_skew)) < 0.02
```

## PR #191: docs(nba): verify PR #189 skewed points marginal on held-out player-games

- URL: https://github.com/lmaynor/mlb-betting/pull/191 | State: OPEN, unmerged | Branch: `docs/nba-skewed-points-verification` @ d08abcdc0 -> main @ 273cdf6a2

### PR body

Docs-only. Re-runs the NBA walk-forward that #189 said it could not (masters are in GCS): `nba.props.engine_eval.replay` on #189's own `ev.daily_projections`, `NBA_SKEWED_POINTS=0` vs `1`, 2024-25 + 2025-26 (34,451 points rows), L10-proxy lines, model-centred lines and 11,828 real BettingPros book lines. Does not touch, push to or comment on #189.

**Verdict: partially reproduces.**

- L10 proxy: ECE 0.0472 -> 0.0072, log-score +0.0043 (z +7.7) vs the quoted +0.0047. Reproduces.
- Model-centred (stacked z = -1, 0, +1): ECE 0.0259 -> 0.0101 reproduces; log-score is +0.0023 (z +11.3), not +0.0071. The closed form has a thin left tail (P(0 pts) 0.3% vs 2.9% observed) and loses to the Normal at lines <= mu - 1.5 sd.
- Real banked lines: +0.0016 (z +1.8), not significant; ECE ~0.095 either way; both worse than a constant 0.5, the de-vigged market beats both by ~0.037 log loss.
- A Normal shifted by one constant (-0.11 sd, fit on 2024-25) recovers ~90% of the proxy gain and ~65% of the model-centred gain.
- Combos pra/pr/pa/ra, and every other stat, are exactly unchanged (34,451 rows each; `make_row` differential: only points p_over_model / side / proj_p10 / proj_p90 move; 54 of 205 points rows flip over -> under with no market).
- Defects with failing inputs: fallback ladders (8% of rows) lose to the Normal; the 0.05 x mu floor breaks mean preservation (mu 10.45 -> mean 11.63); NaN mu3/sd3 raises ValueError (no try/except around make_row); kill switch only recognises "0"; whole-number lines; under-dispersed threes inflate sd.
- Recommendation: default-ON only with the NaN guard, mean-preserving cap and fallback ladders fixed/dropped and the gain restated; otherwise ship OFF and flip after review. Calibration only, no edge claim.

Report: `docs/analysis/nba_skewed_points_verification_2026-11-05.md`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- d08abcd docs(nba): verification of PR #189 skewed points marginal on held-out player-games

### Diffstat

```
 .../nba_skewed_points_verification_2026-11-05.md   | 226 +++++++++++++++++++++
 1 file changed, 226 insertions(+)
```

### Diff (1-line context)

#### docs/analysis/nba_skewed_points_verification_2026-11-05.md (+226/-0)

```diff
diff --git a/docs/analysis/nba_skewed_points_verification_2026-11-05.md b/docs/analysis/nba_skewed_points_verification_2026-11-05.md
new file mode 100644
index 0000000..48d47e1
--- /dev/null
+++ b/docs/analysis/nba_skewed_points_verification_2026-11-05.md
@@ -0,0 +1,226 @@
+# Verification of PR #189 (skewed NBA points marginal) on the held-out player-games (2026-11-05)
+
+**What this is.** PR #189 (`feat/nba-skewed-points-marginal`, head `554cc032`, not merged, awaiting Argon) replaces the NBA points Normal with a 3 x threes + nonthree
+marginal at the board's own (mu, sd), and says it did NOT re-run the 34k-game calibration because the masters live in GCS. This note re-runs that walk-forward on the board
+AS SERVED: the PR's own `ev.daily_projections` through `nba.props.engine_eval.replay`, `NBA_SKEWED_POINTS=0` versus `=1`, on 2024-25 + 2025-26.
+Nothing in #189 was touched or commented on. **Accuracy, not edge: no price, CLV or ROI is claimed here.**
+
+## Verdict
+
+**Partially reproduces. Recommendation: default-ON is defensible but only after the two fixes below, and the PR's gain figures should be restated.**
+
+| Claim in #189 | Re-run | Result |
+|---|---|---|
+| L10-proxy line: ECE 0.0471 -> 0.0053, log-score +0.0047 | ECE 0.0472 -> 0.0072, +0.0043 (z +7.7) | **Reproduces** (91% of the gain) |
+| Model-centred lines: ECE 0.026 -> 0.011, log-score +0.0071 (z +25) | ECE 0.0259 -> 0.0101, **+0.0023 (z +11.3)** | **ECE reproduces, log-score gain is one third of the quoted figure** |
+| Mean and sd preserved | mean error 9e-5 (max +1.18; 6 rows off by > 0.25), sd ratio 0.999 - 1.003 | **Reproduces** (with a floor bug, below) |
+| pra / pr / pa / ra unchanged | exactly equal (p_over, mu, sd, log score) on all 34,451 rows each | **Confirmed** |
+| Nothing else in `make_row` moves | only `p_over_model`, `p_model_side`, `side`, `proj_p10`, `proj_p90` (points) | **Confirmed**, but `side` flips on 26% of points rows (below) |
+| (not claimed) real banked lines | n = 11,828: ECE 0.0965 -> 0.0947, log-score +0.0016 (z +1.8, not significant) | **No demonstrated benefit on real lines** |
+
+Why partially: (1) the gain is concentrated at lines at or above the board's mean; the closed form has a **thin left tail** (P(0 points) = 0.3% against 2.9% observed), so it is
+*worse* than the Normal for lines far below the mean (z <= -1.5: log-score -0.017, z -11.5), which the simulator's minutes mixture did not have; (2) a Normal merely shifted by
+-0.11 sd (one constant, fit on 2024-25 only) recovers about 90% of the proxy-line gain and about two thirds of the model-centred gain, so most of what #189 buys is the median
+offset, not detailed shape; (3) against the real BettingPros book lines neither variant has any resolving power (actual over-rate is 0.42 - 0.54 in every bucket with n > 100; both are
+worse than always saying 0.5) and the de-vigged market beats both by 0.036 - 0.038 log loss.
+
+## Setup
+
+* Code: PR #189 head `554cc032` in a detached worktree; `engine_eval.replay` with variant `eta_0.4+shot_0.5` (= the shipped `NBA_FEATURES` defaults), stats points / rebounds /
+  assists / threes / pr / pa / ra / pra, `HISTORY_SEASONS=2`, oracle absences, no spreads (all as `engine_eval` documents; the absolute numbers are an upper bound, the pairing is fair).
+* Data (read-only): `gs://concrete-crow-445205-m4-mlb-data/NBA/player_boxscores_master.csv` (refreshed 2026-11-05; 34,451 eligible points rows, #186 had 34,429: 17,037 in
+  2024-25, 17,414 in 2025-26, same eligibility rule L10 minutes >= 20). Real lines: `Odds/bettingpros_nba/points/*.parquet` (BettingPros historical crawl), per (date, player) the
+  modal line across `book_kind == "book"` rows, 2024-10-22..2026-06-13; every modal line is x.5; **covers 34% of the replay rows** (11,828).
+* Four replays (flag 0 / 1 x two seasons), every `res` dict kept, so the Normal and skewed prices are computed on identical (mu, sd, mu3, sd3). Flag-1 served `p_over` equals the
+  recomputed skewed price to 0.0, and the hand-computed Normal equals the flag-0 served `p_over` to 0.0.
+* Lines: L10 proxy (`floor(L10 mean)+0.5`, as `engine_eval`), model-centred `floor(mu + z sd)+0.5`, and the real modal line. Metrics: ECE with 10 equal-width bins; paired
+  binary log loss of P(over) against `y > line`; **date-clustered** SE (the #186 note clustered on games, so the z values here are somewhat smaller for the same effect).
+
+## 1. Calibration of P(over), points (Normal -> skewed)
+
+| lines | n | actual over | mean P(over) N / S | ECE N -> S | log loss N / S | paired gain (z) |
+|---|---|---|---|---|---|---|
+| L10 proxy, pooled | 34,451 | 0.458 | 0.502 / 0.453 | 0.0472 -> 0.0072 | 0.6797 / 0.6754 | +0.0043 (+7.7) |
+| L10 proxy 2024-25 | 17,037 | 0.458 | 0.502 / 0.453 | 0.0466 -> 0.0090 | 0.6781 / 0.6740 | +0.0041 (+5.1) |
+| L10 proxy 2025-26 | 17,414 | 0.457 | 0.502 / 0.453 | 0.0479 -> 0.0079 | 0.6813 / 0.6767 | +0.0045 (+5.9) |
+| model z = -1 | 34,451 | 0.832 | 0.841 / 0.850 | 0.0088 -> 0.0173 | 0.4517 / 0.4516 | +0.0001 (+0.4) |
+| model z = 0 | 34,451 | 0.447 | 0.500 / 0.447 | 0.0529 -> 0.0034 | 0.6922 / 0.6866 | +0.0057 (+10.0) |
+| model z = +1 | 34,451 | 0.144 | 0.159 / 0.154 | 0.0160 -> 0.0095 | 0.4133 / 0.4122 | +0.0011 (+12.1) |
+| **model-centred, stacked z = -1, 0, +1** | 103,353 | | | **0.0259 -> 0.0101** | 0.5191 / 0.5168 | **+0.0023 (+11.3)** |
+| REAL banked lines, pooled | 11,828 | 0.495 | 0.526 / 0.480 | 0.0965 -> 0.0947 | 0.7298 / 0.7282 | +0.0016 (+1.8) |
+| REAL 2024-25 / 2025-26 | 5,890 / 5,938 | 0.496 / 0.493 | | 0.097 -> 0.099 / 0.096 -> 0.091 | | +0.0012 (+0.9) / +0.0020 (+1.6) |
+
+The study's model-centred log loss for the Normal (0.5190) is reproduced exactly (0.5191); the simulator reached 0.5119, the closed form reaches 0.5168. The missing 0.0049 is the
+left side (section 2).
+
+Real lines against the de-vigged market (same 11,828 rows, mean of two-sided real books at the modal line): log loss market **0.6921**, Normal 0.7298 (+0.0377, z +14.1), skewed 0.7282
+(+0.0361, z +13.5); market ECE 0.0083. A constant 0.5 scores 0.6931, so on real lines both model variants are worse than a coin. The skewed price roughly halves the average bias
+(Normal +0.031, skewed -0.015 against the actual 0.495) but adds no resolution.
+
+### Reliability by predicted-probability bucket (pooled; pred = mean P(over), act = realised over-rate)
+
+L10 proxy lines:
+
+| bucket | n N | pred N | act N | n S | pred S | act S |
+|---|---|---|---|---|---|---|
+| 0.1-0.2 | 142 | 0.161 | 0.310 | 221 | 0.168 | 0.321 |
+| 0.2-0.3 | 748 | 0.261 | 0.302 | 1,433 | 0.264 | 0.320 |
+| 0.3-0.4 | 3,504 | 0.363 | 0.350 | 7,539 | 0.361 | 0.359 |
+| 0.4-0.5 | 11,768 | 0.457 | 0.397 | 15,198 | 0.450 | 0.448 |
+| 0.5-0.6 | 13,666 | 0.545 | 0.498 | 8,220 | 0.540 | 0.551 |
+| 0.6-0.7 | 4,216 | 0.635 | 0.594 | 1,673 | 0.633 | 0.634 |
+| 0.7-0.8 | 388 | 0.726 | 0.691 | 152 | 0.725 | 0.730 |
+| 0.8-0.9 | 14 | 0.823 | 0.857 | 13 | 0.833 | 0.846 |
+
+The Normal over-predicts over in every bucket from 0.4 up by 0.035-0.06; the skewed price sits on the diagonal from 0.3 to 0.9 and under-predicts over below 0.3 (0.17 against 0.32).
+
+REAL banked lines (the 10 buckets are almost flat at 0.43 - 0.54 for both):
+
+| bucket | n N | pred N | act N | n S | pred S | act S |
+|---|---|---|---|---|---|---|
+| 0.1-0.2 | 139 | 0.157 | 0.446 | 175 | 0.159 | 0.457 |
+| 0.3-0.4 | 960 | 0.359 | 0.514 | 1,832 | 0.361 | 0.506 |
+| 0.4-0.5 | 2,924 | 0.459 | 0.493 | 4,331 | 0.453 | 0.497 |
+| 0.5-0.6 | 4,506 | 0.548 | 0.496 | 3,268 | 0.544 | 0.485 |
+| 0.6-0.7 | 2,229 | 0.641 | 0.484 | 1,179 | 0.641 | 0.502 |
+| 0.7-0.8 | 590 | 0.741 | 0.536 | 353 | 0.743 | 0.538 |
+| 0.8-0.9 | 109 | 0.837 | 0.422 | 95 | 0.841 | 0.432 |
+
+The real modal line already sits near the median (line z = (line - mu)/sd has median -0.08, 5-95% range -0.56 to +0.49), so a model that moves P(over) by 0.1-0.4 away from 0.5
+against the market is mostly wrong; the skew shifts those probabilities, it does not make them informative.
+
+## 2. Behaviour at low and high lines, and P(over) direction vs the Normal
+
+Model-centred lines `floor(mu + z sd) + 0.5`, pooled 2024-25 + 2025-26, 34,451 rows each (bias = mean predicted - actual over-rate):
+
+| z of line | actual over | bias Normal | bias skewed | skewed minus Normal log loss gain (z) |
+|---|---|---|---|---|
+| -2.5 | 1.000 | -0.006 | 0.000 | +0.0063 (n/a, base rate 1) |
+| -2.0 | 0.992 | -0.014 | +0.008 | -0.0031 (-1.7) |
+| **-1.5** | 0.940 | -0.007 | **+0.029** | **-0.0166 (-11.5)** |
+| -1.0 | 0.832 | +0.009 | +0.017 | +0.0001 (+0.4) |
+| -0.5 | 0.662 | +0.029 | -0.007 | +0.0016 (+3.8) |
+| 0 | 0.447 | +0.053 | 0.000 | +0.0057 (+10.0) |
+| +0.5 | 0.263 | +0.046 | +0.011 | +0.0056 (+13.8) |
+| +1.0 | 0.144 | +0.015 | +0.010 | +0.0011 (+12.1) |
+| +1.5 | 0.076 | -0.009 | +0.005 | +0.0006 (+2.0) |
+| +2.0 | 0.040 | -0.017 | 0.000 | +0.0050 (+8.6) |
+| +2.5 | 0.021 | -0.015 | -0.003 | +0.0105 (+12.2) |
+
+* **Direction.** At lines inside about +-0.5 sd of the mean the skewed P(over) is lower than the Normal's by 0.05 on average (it is lower on 99.9% of the L10-proxy rows; mean
+  -0.049; at the real lines -0.046, 5-95% range -0.062 to -0.020). Above +0.5 sd the two nearly agree (-0.009, -0.003) and above +1.5 sd the skewed price is higher (right tail).
+  Below -1 sd the skewed price is *higher* (+0.012 at -1.5..-1) and wrong.
+* **High lines.** L10-proxy lines >= 26.5: actual over 0.398, Normal predicts 0.495 (bias +0.097), skewed 0.435 (+0.037), gain +0.0163 (z +5.7). Real lines >= 26.5 (n = 610): Normal bias
+  +0.022, skewed -0.038, gain -0.0022 (z -0.4).
+* **Low lines.** Real lines <= 10.5 (n = 4,248): Normal bias +0.058, skewed +0.018, gain +0.0040 (z +2.4). Real lines 11.5-15.5: bias +0.006 / -0.037, gain 0.0000.
+  The failure is further out: at z = -1.5 the Normal predicts 0.933, the skewed price 0.968, actual 0.940; the skewed rows with P(over) in [0.9, 0.95) (n = 1,468) predict 0.946 and
+  realise 0.868, those >= 0.95 (n = 32,983) predict 0.969 and realise 0.943.
+* **Cause (left tail).** 2.9% of eligible player-games have 0 points (995 rows; early exits, DNP-after-tip) and 6.4% have <= 2. The skewed marginal gives P(Y = 0) = 0.3% and
+  P(Y <= 2) = 3.1%; the Normal's mass below zero leaks onto 0 and gives 6.1% for <= 2 by accident. The PIT histogram confirms it: lowest 5% bin holds 7.9% of outcomes under the skewed
+  price (Normal 4.2%), while the overall PIT is much flatter (KS distance 0.029 against 0.055).
+* **Own-distribution log score of the outcome** (`engine_eval._logp` still scores points with the Normal, so `engine_eval`'s own points log score cannot see this change): skewed
+  -3.380 against Normal -3.343 (gain -0.037, z -8.4). Excluding the 995 zero-point rows the gain is **+0.067 (z +27.9)**; on the zero rows alone it is -3.54 per row. So the shape is
+  much better for every game in which the player plays, and the price of 0 points is badly short.
+
+## 3. Mean / sd preservation and which route each row takes
+
+Moments of the served skewed pmf against the board's (mu, sd), all 34,451 points rows: mean error mean +0.0001, 0.1%..99.9% range -0.0015..+0.0098, max +1.18; sd ratio 0.9991..1.0028
+(no row outside +-5%). Board mean 14.60, sd 7.27, 3 x mu3 is 36.9% of mu on average.
+
+| route in `_nba_points_skew_components` | rows | share | actual over / P(over) N / S (proxy) | log-score gain at proxy (z) | at z = 0 (z) |
+|---|---|---|---|---|---|
+| split: 3 x NegBin(threes) + NegBin/gamma(nonthree), as described | 31,018 | 90.0% | 0.455 / 0.504 / 0.455 | **+0.0055 (+9.2)** | **+0.0069 (+11.4)** |
+| threes variance shrunk to leave the nonthree leg dispersion | 1,178 | 3.4% | 0.487 / 0.489 / 0.440 | -0.0058 (-2.1) | -0.0055 (-1.9) |
+| single gamma on the total (the threes variance does not fit) | 1,583 | 4.6% | 0.491 / 0.475 / 0.415 | -0.0101 (-3.0) | -0.0091 (-2.5) |
+| no threes leg (mu3 or sd3 <= 0) | 672 | 2.0% | 0.460 / 0.492 / 0.448 | +0.0028 (+0.8) | +0.0026 (+0.7) |
+
+The 90% of rows that take the described construction carry the whole gain. The two "degenerate input" ladders the PR added (8% of rows; 36% of players with mu <= 8 take the single-gamma route) **lose** to the Normal and push P(over) to 0.415-0.44 against an actual 0.49; they have no validation behind them.
+
+## 4. Everything else in `make_row` / combos
+
+* **Flag 0 vs flag 1, all 8 stats, 34,451 rows each (exact array equality):** mu, sd, `p_over`, `logp`, `abs_err`, outcome identical for rebounds, assists, threes, **pr, pa, ra,
+  pra** (max |d p_over| = 0, 0 rows differ); for points only `p_over` differs (34,451 rows, max 0.091) and mu / sd / logp are identical. flag-0 prices equal the hand-computed pre-#189 Normal formula to 0.0.
+* **`make_row` differential**, 1,640 board rows (205 players x 8 stats, December 2025, real replay inputs, real BettingPros line for points where banked, `cons=None`), 88,560 field
+  comparisons: the only fields that differ are on points: `p_over_model` (mean -0.049, range -0.076..-0.009), `p_model_side` (mean +0.016), `side` (**54 of 205 points rows flip
+  over -> under**, this test has no market so `side` is decided by P(over) against 0.5), `proj_p10` (+0.87, up to +2.8) and `proj_p90` (+0.42). Every combo row and every other stat is
+  field-for-field identical. With a real consensus the market-relative edge fields (`model_edge`, `market_ev`, blend EV, tier gates) will follow `p_over_model`: expect the points
+  board to lean toward Under by about 4.6 probability points on average at the real lines (5-95%: 2.0 - 6.2) relative to today. That was not run with a market.
+* **`proj_p10` / `proj_p90`** (replay, all rows): p10 mean 5.28 -> 6.15 (shift +0.87, 1-99%: -0.09..+2.52), p90 23.92 -> 24.29 (+0.37, -0.25..+1.06), and they are now integers.
+  Empirical coverage: y < p10 10.6% (Normal 10.1%), y > p90 8.3% (Normal 10.1%); inclusive (y <= p10 / y >= p90) 14.6% / 10.6%. Neither claims validated coverage.
+* `NBA_SKEWED_POINTS` is read each call (`os.environ`), so the kill switch works in-process; with it off `_nba_component` supplies no split and prices are bit-identical.
+* `calibration("nba", ...)` returns None for every non-NFL sport, so `mult` is 1.0 for NBA today and the "calibration multiplier on mu3" path is not exercised (it is proportional, so it
+  would be correct if an NBA coefficient were added).
+* No other caller of `_nba_component` / `p_over` prices NBA points; `nba/sim/adapter.py` reads `mu` / `sd` only, which are unchanged. The unit file `tests/test_nba_skewed_points.py`
+  passes (15 / 15).
+
+## 5. Control: is it the shape or just a median offset?
+
+Normal with its mean moved by k sd, k = -0.11 fitted on 2024-25 L10-proxy lines only (the median of (y - mu)/sd is -0.127), scored on 2025-26:
+
+| lines | ECE N / shifted N / skewed | log loss N / shifted N / skewed |
+|---|---|---|
+| L10 proxy | 0.0479 / 0.0115 / 0.0079 | 0.6813 / 0.6772 / 0.6767 |
+| model z = 0 | 0.0522 / 0.0109 / 0.0023 | 0.6920 / 0.6867 / 0.6864 |
+| model-centred stacked | 0.0258 / 0.0153 / 0.0096 | 0.5182 / 0.5167 / 0.5159 |
+| REAL banked | 0.0959 / 0.0893 / 0.0906 | 0.7295 / 0.7279 / 0.7275 |
+
+A one-parameter shift recovers 89% (proxy) / 95% (z = 0) / 65% (stacked) of the skewed price's gain. The skewed shape adds real ECE improvement in the tails (stacked 0.0153 -> 0.0096) but
+this is why the real-line benefit is nil: the market has already done the median correction.
+
+## 6. Defects found in the diff (failing inputs)
+
+1. **Fallback ladders lose to the Normal (8% of rows).** The `gamma_total` and threes-variance-shrink routes (section 3) are unvalidated and score -0.006..-0.010 against the Normal
+   (z -2 to -3), lowering P(over) by ~0.06 with no support. Failing example: `mu=7.5, sd=3.9, mu3=1.9, sd3=1.7` (9 x sd3^2 = 26 > 15.2 total variance) returns no split and prices a single gamma, P(over 6.5) = 0.537
+   against the Normal's 0.601.
+2. **Left tail too thin / zero-point games.** P(0) = 0.3% vs 2.9%; any line at or below mu - 1.5 sd is over-priced as an Over (0.968 predicted, 0.940 realised; >= 0.95 buckets).
+   Not reachable at main lines (real lines never sit below z = -1.4, 5th percentile -0.56), reachable by alt rungs or low-line props if they are ever priced from `p_over`.
+3. **The 0.05 x mu floor breaks mean preservation when threes and points projections disagree** (3 x mu3 > ~0.95 mu): 78 rows (0.23%), 6 rows off by more than 0.25 points. Failing input
+   (AJ Green 2026-02-13 replay row): `mu=10.4467, sd=5.8223, mu3=3.7268, sd3=2.3020` -> the served pmf has mean **11.63** (+1.18, +11%), sd 5.835; P(over) is inflated accordingly. The
+   mean of the construction is 3 x mu3 + 0.05 mu whenever the floor binds. Cap mu3 at mu/3 (or rescale the threes leg) rather than flooring N.
+4. **NaN in the split raises, it does not degrade.** `p_over("normal", 20, 19.5, None, sd=7, mu3=float("nan"), sd3=2.0)` -> `ValueError: cannot convert float NaN to integer`
+   (`int(nbinom.ppf(...))` in `nba_points_skew_cdf`; same in `_nba_points_skew_pmf` via `proj_range`, with a NaN `sd3` too). The Normal path returns NaN for a NaN sd. Neither
+   `make_row` call site (`slate_rows`, `rotation_rows`) has a try/except, so one NaN threes projection would abort the sport's board build. Zero such rows in the 34,451 replayed
+   (threes component was never None either), so latent; guard with `math.isfinite` and fall back to the Normal.
+5. **Under-dispersed threes inflate the sd (unreachable today).** `_negbin_n_p` clips alpha to 1e-6, so a threes leg with sd3^2 < mu3 is priced at variance mu3: `mu=20, sd=7, mu3=2,
+   sd3=0.3` -> total sd **8.14** (+16%). The board's threes component is a NegBin (sd3 >= sqrt(mu3)), replay sd ratio is 0.999-1.003, so this only bites if the threes family changes.
+6. **Whole-number lines.** `p_over(24.0) == p_over(24.5) == 0.4427` while `p_over(23.5) = 0.4922` (Normal: 0.5000 / 0.4751 / 0.5249): the push mass (pmf(24) = 0.0495) is on
+   neither side, and anything computing under as `1 - p_over` books it as an Under win. Same convention as the count stats, so deliberate; 1 of 74,950 banked NBA points book lines is
+   a whole number, so immaterial for points.
+7. **Kill switch only recognises "0".** `NBA_SKEWED_POINTS=false`, `off`, `no` or empty leave the skewed price ON (`!= "0"`).
+8. **Harness gap.** `engine_eval._logp` and `levels()` still score points with the Normal; only the Brier at the proxy line sees the change. The own-distribution score in section 2 was
+   computed outside `engine_eval`. Worth a `family="points_skew"` branch so future replays measure the served distribution (and would have shown the zero-point cost).
+9. Cost: points now also computes the threes component (2 components instead of 1 on points rows; pra / pr / pa each gain one extra threes component through `_nba_component("points")`); when the threes component is None the row silently
+   prices the Normal (0 rows in the replay).
+
+## 7. Recommendation on default-ON
+
+* **For ON:** at the lines the board actually posts (real lines sit within -0.6..+0.5 sd) the skewed price removes a clear 3-5 point over-bias (Normal mean P(over) 0.526 against 0.495
+  realised; skewed 0.480), ECE falls 0.047 -> 0.007 at the proxy line in both seasons, the real-line log score moves the right way (+0.0016, both seasons positive, z +1.8) and
+  nothing else on the board changes. It is a lower-bias price than the Normal on 90% of rows.
+* **Against ON as written:** the headline gains are overstated by the PR description (+0.0071 model-centred is +0.0023 here); the real-line benefit is not statistically established;
+  8% of rows take unvalidated ladders that lose; the left tail is wrong for low lines; one NaN can abort a board build; and it systematically moves the points board toward Under
+  with no demonstrated edge (the model is worse than 0.5 against real lines either way).
+* **Position:** keep default ON only if the PR (a) guards non-finite mu3/sd3, (b) replaces the floor with a cap so the mean is preserved, (c) drops or validates the two fallback ladders
+  (falling back to the Normal on those rows would recover 0.006-0.010 of log loss per row on 8% of rows), (d) restates the model-centred gain as +0.0023 and describes it as a median/skew correction, not
+  an edge, and (e) either adds a zero-minute/early-exit mass or limits the skewed price to lines >= mu - 1 sd. Without (a)-(c) ship default OFF and flip it after review. This
+  note supports calibration only; it says nothing about CLV or profit, which the repo's own rule requires before any pick-quality claim.
+
+## What was NOT verified
+
+* No price, CLV or ROI; real lines are the BettingPros modal book line per day (snapshot timing is not closing-line exact), 34% coverage, and only points were banked for this test
+  (no real pra lines were scored, combos were checked for equality, not calibration).
+* The closed form was not re-compared with the simulator's draws (the `nba/sim` replay was not re-run); the "one third" figure compares the closed form's model-centred gain against the
+  simulator's published +0.0071, from the #186 note.
+* Oracle absences (upper bound), no spreads, 2026-27 season not replayed, one engine variant (`eta_0.4+shot_0.5`).
+* The `make_row` differential had no market (`cons=None`), so edge / EV / tier / blend fields were not exercised end to end; `side` flips are therefore a P(over)-vs-0.5 proxy.
+* ECE uses 10 equal-width bins and is sensitive to bucket occupancy; log-loss gains are the more reliable column. z values are date-clustered (#186 used game clusters).
+* The full repo test suite was not re-run (the PR's own 15 tests pass; PR reports 3,511 passed with a failure set identical to main).
+
+## Reproduce
+
+    gcloud storage cp gs://concrete-crow-445205-m4-mlb-data/NBA/player_boxscores_master.csv .          # read-only
+    gcloud storage cp -r "gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nba/points/*" bp_points/
+    git fetch origin pull/189/head:pr189 && git worktree add --detach ../pr189wt pr189
+    # in the worktree: for FLAG in 0 1, SEASON in 2024 2025: NBA_SKEWED_POINTS=$FLAG, wrap nba.props.engine_eval._p_over to keep each `res`
+    # (family, mu, sd, mu3, sd3) and its line, then engine_eval.replay(index, dnp, [SEASON], {"ship": ("new", parse_variant("eta_0.4+shot_0.5"), STATS)});
+    # price other lines with DP.nba_points_skew_cdf (served) and scipy.stats.norm (the old Normal); score `y > line`.
```

## PR #194: feat(novig): durable GCS banking of the shadow ledger + scheduled Cloud Run shadow job (shadow/paper only)

- URL: https://github.com/lmaynor/mlb-betting/pull/194 | State: OPEN, unmerged | Branch: `feat/novig-shadow-banking` @ e26837b05 -> main @ 273cdf6a2

### PR body

## What
Closes two of the gaps named in `docs/analysis/novig_exec_gate_2026-11-05.md`: the Novig forward-CLV gate had no data because the shadow loop was a laptop process with one local sqlite ledger.

- `ev/novig/shadow_bank.py`: append-only, idempotent banking of the shadow ledger (orders, decisions, fills, `grp:*` position holds) to `Novig/shadow_ledger/{ET day}/{run}_{hash}.jsonl.gz`. Chunks are create-only, hold only rows not already banked, natural-key dedupe on read. Restore / read path (`banked_ledger`, `restore_into`, CLI `bank|restore|status`). Kill switch deliberately not banked.
- `ev/novig/clv_gate.py`: `compute --bank --gcs-raw` reads the banked copy + GCS closing payloads (thresholds untouched: n>=250, clustered CI, consensus confirm).
- `ev/novig/shadow_job.py` + `deploy/setup_novig_shadow.sh`: Cloud Run Job `novig-shadow-nfl` and 5 Chicago-time schedulers (6 min after each NFL sweep cycle). Restores state, reads the sweep's `consensus.json`, reads the PUBLIC Novig book, runs the unchanged `run_pass` with `paper_venue=None`, banks after each pass, prints a `NOVIG_CLV_GATE` status line. `PAUSE=1`, run.invoker per job, feeds image. Only secret mounted: `MLB_GCS_BUCKET`.
- `ev/props_exec.py`: `bank` subcommand and `run --bank` for the laptop loop.
- `cloudbuild.yaml`: new `_TAG` substitution (default `latest`, behaviour unchanged) so a branch build does not move `mlb-betting-feeds:latest`.

## Safety
Shadow/paper only. No order client, signing or credential in the new modules (a test scans them); no Novig paper-sandbox mirror (needs a key not in Secret Manager); no Kalshi RFQ/demo gate changes; no ParlayAPI credit spend.

## Deployed (2026-11-05)
Image `mlb-betting-feeds:novig-shadow` (feeds `:latest` untouched), job + schedulers created, one manual execution succeeded (6 passes, 4563 legs, 40 candidates, all REJ_EV_LOW, 240 decisions banked, status line printed, exit 0). The 2 historical laptop fills were banked and `clv_gate compute --bank --gcs-raw` reproduces the earlier verdict (rec_yds n=2, -1.10% / +2.70%, CLOSED).

## Tests
Full suite: 3594 passed on this branch (before the last small fix; targeted suites re-run after it); clean main in the same env: 3561 passed, 0 failed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- e26837b fix(novig): shadow job waits for a fresh sweep snapshot only before its first pass
- 5253dd7 feat(novig): durable GCS banking of the shadow ledger + scheduled Cloud Run shadow job with CLV-gate status line

### Diffstat

```
 CONTEXT.md                                  |  30 ++-
 cloudbuild.yaml                             |   8 +-
 deploy/setup_novig_shadow.sh                | 111 ++++++++
 docs/analysis/novig_exec_gate_2026-11-05.md |  15 ++
 ev/novig/clv_gate.py                        |  27 +-
 ev/novig/shadow_bank.py                     | 404 ++++++++++++++++++++++++++++
 ev/novig/shadow_job.py                      | 261 ++++++++++++++++++
 ev/props_exec.py                            |  27 +-
 tests/test_novig_shadow_bank.py             | 277 +++++++++++++++++++
 tests/test_novig_shadow_job.py              | 209 ++++++++++++++
 10 files changed, 1358 insertions(+), 11 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+27/-3)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 6347e66..861fe2e 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -2,3 +2,3 @@
 
-_Last updated: 2026-11-02 CST_
+_Last updated: 2026-11-05 CST_
 
@@ -376,2 +376,4 @@ mlb-betting/
 │                             props_exec --refresh-consensus = opt-in per-game consensus refresh (s15.11).
+│                             ev/novig/shadow_bank.py + shadow_job.py = durable GCS bank of the Novig shadow ledger + the scheduled
+│                             Cloud Run Job `novig-shadow-nfl` (deploy/setup_novig_shadow.sh; s15.11).
 ├── scripts/                      One-off ops scripts (cleanup_discord, debug_ops, ...).
@@ -457,2 +459,3 @@ gs://concrete-crow-445205-m4-mlb-data/
 ├── Rosters/{sport}.json                Active-roster cache for the picks boards {fetched_at, source, partial, teams, players, ambiguous}
+├── Novig/shadow_ledger/{ET day}/{run}_{hash}.jsonl.gz   banked Novig SHADOW ledger (orders/decisions/fills/grp holds), create-only chunks; _verdicts/latest.json = derived forward-CLV verdicts (s15.11)
 ├── EVSweep/{sport}_props/projections_latest.json   the board payload (rewritten every 30 min by the daily-projections job)
@@ -3585,4 +3588,25 @@ Kai-Wei Teng, Sawyer Gipson-Long. `player_map.json` keys and
   holds 2 filled Novig plans (NFL rec_yds, 2026-10-12), mean CLV -1.10% vs Novig's own close / +2.70% vs closing consensus, 1 game
-  day, no CI. Missing: a running shadow loop, a durable (GCS) copy of the ledger, any non-NFL Novig mapper. See
-  docs/analysis/novig_exec_gate_2026-11-05.md.
+  day, no CI. Missing then: a running shadow loop, a durable (GCS) copy of the ledger (both built 2026-11-05, next bullet), any non-NFL
+  Novig mapper (still missing). See docs/analysis/novig_exec_gate_2026-11-05.md.
+- **Novig shadow banking + scheduled shadow job (2026-11-05, shadow/paper only).** Closes two of the gate's three gaps (a running loop,
+  a durable ledger). `ev/novig/shadow_bank.py`: banks the `novig`/`novig_paper` ledger rows (orders, decisions, fills, plus the `grp:*`
+  position-hold markers; NOT the kill switch) to `Novig/shadow_ledger/{ET day}/{run_id}_{sha8}.jsonl.gz`. Chunks are CREATE-ONLY
+  (`if_generation_match=0`), hold only rows not already banked, and every row has a natural key (orders `intent_id`, fills `fill_id`,
+  decisions = hash of the row, kv key), so banking twice writes nothing and a duplicate writer is deduped on restore. Read path:
+  `shadow_bank.banked_ledger(store)` (in-memory `Ledger`), `restore_into`, CLI `python -m ev.novig.shadow_bank {bank,restore,status}`,
+  `python -m ev.novig.clv_gate compute --bank --gcs-raw` (the gate over the banked copy + GCS closing payloads; `--raw-store`/`--store`
+  pick ADC `gcs`, the `gcloud` CLI, or `dir:PATH`). Laptop: `python -m ev.props_exec bank` (one-off) or `run ... --bank` (each pass).
+  `ev/novig/shadow_job.py` = Cloud Run Job `novig-shadow-nfl` (`deploy/setup_novig_shadow.sh`, `PAUSE=1`, run.invoker per job, feeds image,
+  Chicago-time crons 6 min after each NFL sweep cycle on Sun/Mon/Thu/Fri/Sat game windows): restores the day's orders/fills/holds from
+  the bank, reads the SWEEP's `EVSweep/nfl_props/consensus.json` (no Kalshi join -- Kalshi's CDN blocks some Cloud Run IPs and the
+  Novig pass does not use it), reads the PUBLIC Novig catalog/books (`NovigClient("public-data")`, no key), runs the unchanged
+  `ev.novig.exec.run_pass` with `paper_venue=None`, banks after every pass, and prints one `NOVIG_CLV_GATE ...` status line (slice status,
+  n, game days, mean CLV, lower CI, consensus CLV; recomputed only when a new fill arrived, else the banked verdict is reused). The only
+  secret it mounts is `MLB_GCS_BUCKET`. It works only on a snapshot younger than `cons_max_age_min` (25 min) minus a 2 min margin, so it
+  fires right after a sweep; a firing with no game in the window, a stale snapshot, or an unchanged held position is a no-op. Exit 1 (a
+  FAILED execution) on: missing consensus, Novig unreachable for every pass, any banking failure. NOT included, deliberately: the Novig
+  PAPER-sandbox mirror (needs the paper trading key, not in Secret Manager), `--refresh-consensus` (ParlayAPI credits), any live path,
+  any change to the gate thresholds (n >= 250, clustered CI). Do not run the laptop loop and the job against the same games at once:
+  intent ids are deterministic so the bank dedupes, but the two would each pay the same ask. Image: build a TAG
+  (`cloudbuild.yaml` now takes `_TAG`, default `latest`) so `mlb-betting-feeds:latest` is not moved by a feature branch.
 
```

#### cloudbuild.yaml (+6/-2)

```diff
diff --git a/cloudbuild.yaml b/cloudbuild.yaml
index a36d9d3..7a7caea 100644
--- a/cloudbuild.yaml
+++ b/cloudbuild.yaml
@@ -26,7 +26,11 @@ steps:
         docker pull ${_IMAGE}:latest || echo "no previous image to cache from (first build)"
-        docker build --cache-from ${_IMAGE}:latest -t ${_IMAGE}:latest .
+        docker build --cache-from ${_IMAGE}:latest -t ${_IMAGE}:${_TAG} .
 images:
-  - '${_IMAGE}:latest'
+  - '${_IMAGE}:${_TAG}'
 substitutions:
   _IMAGE: 'gcr.io/${PROJECT_ID}/mlb-betting'
+  # Default 'latest' == the historical behaviour (deploy_service.sh, build_all_images.sh pass only _IMAGE). A non-latest tag builds
+  # a branch image WITHOUT moving :latest, which every scheduled job on that repo resolves at its next execution
+  # (docs/solutions/conventions/cloud-run-job-image-tag-resolution.md). The layer cache still comes from :latest.
+  _TAG: 'latest'
 options:
```

#### deploy/setup_novig_shadow.sh (+111/-0)

```diff
diff --git a/deploy/setup_novig_shadow.sh b/deploy/setup_novig_shadow.sh
new file mode 100644
index 0000000..4430afe
--- /dev/null
+++ b/deploy/setup_novig_shadow.sh
@@ -0,0 +1,111 @@
+#!/usr/bin/env bash
+# setup_novig_shadow.sh -- provision the Novig SHADOW loop as a Cloud Run Job + Cloud Scheduler on NFL game days.
+#
+#   job  novig-shadow-nfl   python -m ev.novig.shadow_job
+#
+# WHAT IT DOES (ev/novig/shadow_job.py): one firing restores the banked shadow ledger from GCS, reads the NFL props sweep's
+# published consensus (EVSweep/nfl_props/consensus.json), reads the PUBLIC Novig catalog/books (no key), runs the same
+# paper-fill shadow pass as `python -m ev.props_exec run --novig`, banks every new order / decision / fill to
+#   gs://<bucket>/Novig/shadow_ledger/{ET day}/{run}_{hash}.jsonl.gz      (append-only, create-only, idempotent)
+# and prints a NOVIG_CLV_GATE status line. It is SHADOW/PAPER ONLY: it holds no Novig key, no Kalshi key, no order client
+# and never mirrors orders to the Novig paper sandbox. Nothing here enables, configures or approaches live trading.
+#
+# CREDENTIALS: exactly one secret, MLB_GCS_BUCKET (secret mlb-gcs-bucket, already used by every feeds job) -- the bucket name.
+# GCS access is the job's service account (mlb-betting-sa), the same one every other job uses. NOT mounted on purpose:
+#   * Novig paper trading key (~/.novig/paper.env; the --novig-paper-orders mirror) -- not in Secret Manager, not needed;
+#   * PARLAY_API_KEY (the --refresh-consensus credit spend) -- off; the job works only on the sweep's own snapshots;
+#   * MLB_DB_URL / Cloud SQL, Kalshi anything.
+# The script fails loudly if mlb-gcs-bucket is missing instead of creating or guessing a secret.
+#
+# TIMING: gates reject consensus older than 25 min, and the sweep (deploy/setup_nfl_sweep_schedule.sh) republishes every 30 min
+# on Sunday mornings, hourly on Sunday afternoon/evening and every 2 h Mon-Sat. Each firing below starts 6 min AFTER a sweep
+# cycle and works while that snapshot is fresh (max-runtime 1500 s < the 30 min gap, so executions do not overlap; the job also
+# exits at once when no NFL game is inside its window, so an offseason firing costs one object read).
+#   Sun  6,36 6-11 * * 0    and   6 12-20 * * 0
+#   Thu  6 12-18/2 * * 4        (Thursday night + Thanksgiving)
+#   Mon  6 12-18/2 * * 1        (Monday night)
+#   Fri/Sat 6 10-20/2 * * 5,6   (Black Friday, late-season Saturdays)
+#
+# IMAGE: defaults to the feeds image per docs/solutions/conventions/cloud-run-job-image-tag-resolution.md. To run a branch build
+# without moving feeds:latest (which odds banking / NHL ingest / props alerts resolve at every execution), build a TAG:
+#   gcloud builds submit --config=cloudbuild.yaml --substitutions=_IMAGE=gcr.io/$PROJECT_ID/mlb-betting-feeds,_TAG=novig-shadow --project=$PROJECT_ID .
+#   IMAGE=gcr.io/$PROJECT_ID/mlb-betting-feeds:novig-shadow PROJECT_ID=... bash deploy/setup_novig_shadow.sh
+#
+# Usage:
+#   PROJECT_ID=concrete-crow-445205-m4 bash deploy/setup_novig_shadow.sh
+#   PAUSE=1 PROJECT_ID=... bash deploy/setup_novig_shadow.sh          # pause all schedulers (offseason / emergency)
+#   Run once now:  gcloud run jobs execute novig-shadow-nfl --region=us-central1 --project=$PROJECT_ID --wait
+set -euo pipefail
+
+PROJECT_ID="${PROJECT_ID:?Set PROJECT_ID env var}"
+REGION="${REGION:-us-central1}"
+SERVICE_NAME="mlb-betting"
+JOB="novig-shadow-nfl"
+IMAGE="${IMAGE:-gcr.io/${PROJECT_ID}/mlb-betting-feeds}"
+SA_EMAIL="${SERVICE_NAME}-sa@${PROJECT_ID}.iam.gserviceaccount.com"
+SCHED_SA="scheduler-invoker@${PROJECT_ID}.iam.gserviceaccount.com"
+MAX_RUNTIME_SEC="${MAX_RUNTIME_SEC:-1500}"
+TASK_TIMEOUT="${TASK_TIMEOUT:-1800}"
+
+SCHEDULES=(
+  "sun-am|6,36 6-11 * * 0"
+  "sun-rest|6 12-20 * * 0"
+  "thu|6 12-18/2 * * 4"
+  "mon|6 12-18/2 * * 1"
+  "fri-sat|6 10-20/2 * * 5,6"
+)
+
+if [ "${PAUSE:-0}" = "1" ]; then
+  for row in "${SCHEDULES[@]}"; do
+    gcloud scheduler jobs pause "${JOB}-${row%%|*}" --location="$REGION" --project="$PROJECT_ID" --quiet
+  done
+  echo "Novig shadow schedulers paused."; exit 0
+fi
+
+gcloud iam service-accounts describe "$SA_EMAIL" --project="$PROJECT_ID" --quiet >/dev/null \
+  || { echo "ERROR: $SA_EMAIL not found."; exit 1; }
+gcloud container images describe "$IMAGE" --quiet >/dev/null 2>&1 \
+  || { echo "ERROR: image $IMAGE not found (build it first; see the IMAGE note at the top of this script)."; exit 1; }
+gcloud secrets describe mlb-gcs-bucket --project="$PROJECT_ID" --quiet >/dev/null 2>&1 \
+  || { echo "ERROR: secret mlb-gcs-bucket is missing. This script never creates secrets; provision it (the bucket name) and re-run."; exit 1; }
+
+FLAGS=(
+  --image="$IMAGE" --region="$REGION" --service-account="$SA_EMAIL"
+  --set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"
+  --set-env-vars="GCP_PROJECT=${PROJECT_ID},GCP_REGION=${REGION}"
+  --command="python" --args="-m,ev.novig.shadow_job,--max-runtime-sec,${MAX_RUNTIME_SEC}"
+  --memory=1Gi --cpu=1 --task-timeout="${TASK_TIMEOUT}" --max-retries=0 --parallelism=1 --tasks=1 --quiet
+)
+if gcloud run jobs describe "$JOB" --region="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
+  echo "Job $JOB exists -- updating..."; gcloud run jobs update "$JOB" "${FLAGS[@]}" --project="$PROJECT_ID"
+else
+  echo "Job $JOB not found -- creating..."; gcloud run jobs create "$JOB" "${FLAGS[@]}" --project="$PROJECT_ID"
+fi
+
+# scheduler-invoker needs run.invoker ON THE JOB or every firing is PERMISSION_DENIED (code 7); see
+# docs/solutions/runtime-errors/scheduler-invoker-needs-run-invoker-per-job.md. Idempotent.
+gcloud run jobs add-iam-policy-binding "$JOB" --region="$REGION" --project="$PROJECT_ID" \
+  --member="serviceAccount:${SCHED_SA}" --role="roles/run.invoker" --quiet >/dev/null
+
+URI="https://run.googleapis.com/v2/projects/${PROJECT_ID}/locations/${REGION}/jobs/${JOB}:run"
+for row in "${SCHEDULES[@]}"; do
+  IFS='|' read -r TAG CRON <<<"$row"
+  SJOB="${JOB}-${TAG}"
+  SFLAGS=(--location="$REGION" --schedule="$CRON" --time-zone="America/Chicago" --uri="$URI" --http-method=POST
+          --oauth-service-account-email="$SCHED_SA" --oauth-token-scope="https://www.googleapis.com/auth/cloud-platform"
+          --attempt-deadline=320s --project="$PROJECT_ID")
+  if gcloud scheduler jobs describe "$SJOB" --location="$REGION" --project="$PROJECT_ID" --quiet >/dev/null 2>&1; then
+    gcloud scheduler jobs update http "$SJOB" "${SFLAGS[@]}" --quiet
+  else
+    gcloud scheduler jobs create http "$SJOB" "${SFLAGS[@]}" --quiet
+  fi
+  echo "scheduler ${SJOB} @ '${CRON}' America/Chicago -> ${JOB}"
+done
+
+echo ""
+echo "=== Done: job $JOB (${IMAGE}) + ${#SCHEDULES[@]} schedulers ==="
+echo "Run once now: gcloud run jobs execute $JOB --region=$REGION --project=$PROJECT_ID --wait"
+echo "Logs:         gcloud logging read 'resource.type=\"cloud_run_job\" AND resource.labels.job_name=\"$JOB\"' --project=$PROJECT_ID --limit=40 --freshness=2h"
+echo "Bank:         gcloud storage ls -r gs://<bucket>/Novig/shadow_ledger/"
+echo "Gate:         python -m ev.novig.clv_gate compute --bank --gcs-raw   (reads the banked ledger; status line is in every job's log)"
+echo "Not enabled:  Novig paper-sandbox mirror (needs the paper trading key), ParlayAPI consensus refresh, any live path."
```

#### docs/analysis/novig_exec_gate_2026-11-05.md (+15/-0)

```diff
diff --git a/docs/analysis/novig_exec_gate_2026-11-05.md b/docs/analysis/novig_exec_gate_2026-11-05.md
index c865a6f..e32e5a8 100644
--- a/docs/analysis/novig_exec_gate_2026-11-05.md
+++ b/docs/analysis/novig_exec_gate_2026-11-05.md
@@ -127 +127,16 @@ Verdict file: `NOVIG_GATE_VERDICT_FILE` (default `~/.kalshi_exec/novig_gate_verd
 - Nothing was run against the live Novig API; `props_exec run --novig` with the gate on was exercised only through `run_pass` fakes.
+
+## Addendum 2026-11-05 (later): banking + a scheduled shadow loop (items 1 and 2 of "Missing")
+
+- **Durable ledger.** `ev/novig/shadow_bank.py` banks the `novig` shadow rows to `Novig/shadow_ledger/{ET day}/{run}_{hash}.jsonl.gz`
+  (create-only chunks, natural-key dedupe on read; see CONTEXT.md 15.11). The gate now reads it:
+  `python -m ev.novig.clv_gate compute --bank --gcs-raw` (laptop file no longer required). The two 2026-10-12 laptop fills were banked
+  from a copy of the laptop ledger and the banked path reproduced the table above exactly (rec_yds n=2/2, 1 game day, mean CLV -1.10%,
+  consensus CLV +2.70%, CLOSED).
+- **Running loop.** `ev/novig/shadow_job.py` (Cloud Run Job `novig-shadow-nfl`, `deploy/setup_novig_shadow.sh`) runs the same shadow pass on NFL
+  game windows. It needs no secret beyond the bucket name: consensus is the sweep's `consensus.json`, Novig data is the public catalog,
+  there is no Kalshi join and no paper-sandbox mirror. Every firing prints a `NOVIG_CLV_GATE` status line.
+- **Still true.** The gate thresholds (n >= 250, clustered 95% CI, consensus confirmation) are unchanged, every slice is still CLOSED, and
+  nothing here has any order or live path. Still missing: any non-NFL Novig mapper; the close is still a proxy; shadow fills are still
+  optimistic. The job only helps if consensus is fresh when it fires (25 min age gate), so Sunday-afternoon coverage is bounded by the
+  sweep's hourly cadence there; an opt-in consensus refresh (ParlayAPI credits) is deliberately NOT enabled.
```

#### ev/novig/clv_gate.py (+22/-5)

```diff
diff --git a/ev/novig/clv_gate.py b/ev/novig/clv_gate.py
index b17eae1..e4f4be0 100644
--- a/ev/novig/clv_gate.py
+++ b/ev/novig/clv_gate.py
@@ -28,3 +28,4 @@ the point is not a clean close.
 Verdict persistence: a local JSON file (NOVIG_GATE_VERDICT_FILE).  A missing, unreadable or stale file means CLOSED.
-No network, no GCS write, no credentials anywhere in this module.
+Inputs: a local ledger file, or (CLI `--bank`) the GCS-banked copy written by ev.novig.shadow_bank; closing lines from a local
+raw mirror or (`--gcs-raw`) GCS.  This module only READS those; no GCS write, no order path, no credentials anywhere in it.
 """
@@ -401,5 +402,11 @@ def main(argv=None) -> int:
     c = sub.add_parser("compute", help="build the verdict table from a ledger and a local raw-payload mirror")
-    c.add_argument("--db", required=True, help="shadow ledger sqlite (opened read-only)")
+    src = c.add_mutually_exclusive_group(required=True)
+    src.add_argument("--db", help="shadow ledger sqlite (opened read-only)")
+    src.add_argument("--bank", action="store_true", help="read the BANKED ledger (ev.novig.shadow_bank, GCS) instead of a local file")
+    c.add_argument("--store", default="gcs", help="with --bank / --gcs-raw: gcs (ADC) | gcloud (CLI) | dir:PATH")
+    c.add_argument("--bucket", default=None, help="with --bank / --gcs-raw: bucket (default MLB_GCS_BUCKET)")
     c.add_argument("--raw-dir", default=None, help="local mirror laid out <dir>/raw/<ET day>/<event>_<HHMMSS>.json "
                                                   "(gcloud storage cp of EVSweep/nfl_props/raw/<day>/*); omit = no closing data")
+    c.add_argument("--gcs-raw", action="store_true", help="read the closing-line payloads straight from GCS (EVSweep/nfl_props/raw/)")
+    c.add_argument("--raw-store", default="gcs", help="with --gcs-raw: gcs (ADC) | gcloud (CLI) -- independent of --store")
     c.add_argument("--start", default=None)
@@ -418,7 +425,17 @@ def main(argv=None) -> int:
         return 0
-    bets = ledger_bets(_readonly_conn(a.db))
+    if a.bank:
+        from ev.novig import shadow_bank as sb
+        store = sb.make_store(a.store, a.bucket)
+        bets = ledger_bets(sb.banked_ledger(store, tables=("orders", "decisions", "fills"))._c)
+    else:
+        bets = ledger_bets(_readonly_conn(a.db))
     series = books = None
-    if a.raw_dir:
+    if a.raw_dir or a.gcs_raw:
         from nfl.props import lines as L
-        lister, reader = _dir_source(a.raw_dir)
+        if a.raw_dir:
+            lister, reader = _dir_source(a.raw_dir)
+        else:
+            from ev.novig import shadow_bank as sb
+            st = sb.make_store(a.raw_store, a.bucket)
+            lister, reader = st.list, st.read
         series, books, _ = L.build_from_source(lister, reader, a.start, a.end, 0.0, False)
```

#### ev/novig/shadow_bank.py (+404/-0)

```diff
diff --git a/ev/novig/shadow_bank.py b/ev/novig/shadow_bank.py
new file mode 100644
index 0000000..fb2c2a2
--- /dev/null
+++ b/ev/novig/shadow_bank.py
@@ -0,0 +1,404 @@
+"""
+ev.novig.shadow_bank -- durable, append-only, idempotent banking of the shadow ledger (orders / decisions / fills) to GCS.
+
+WHY: the Novig forward-CLV gate (ev.novig.clv_gate) is computed from the shadow ledger's filled plans, and that ledger
+was one sqlite file on a laptop.  This module banks it under
+
+    Novig/shadow_ledger/{ET day}/{run_id}_{sha8}.jsonl.gz        (chunks; never overwritten, never deleted)
+    Novig/shadow_ledger/_verdicts/latest.json                    (derived gate verdicts; overwritten)
+
+and restores it, so the gate (and a later scheduled run of the shadow loop) reads the banked copy instead of the laptop.
+
+APPEND-SAFE / IDEMPOTENT.  A chunk holds only rows that were not already banked, named by run id plus a hash of its own
+content, written CREATE-ONLY (GCS `if_generation_match=0`), so concurrent or repeated runs can never clobber an earlier
+chunk.  Every row has a natural key (orders: intent_id, fills: fill_id, decisions: hash of the row, kv: key); restore
+dedupes on it, so a row banked twice (two writers, a retried run, the laptop and the cloud job) is read once.  Banking
+the same ledger twice writes nothing the second time.
+
+WHAT IS BANKED.  `orders`, `decisions`, `fills` of every ledger mode, and the `grp:*` position-hold markers of the kv table
+(they are what stops a later run from re-buying a player/stat it already holds).  The kill switch is NOT banked: a trip is a
+per-process safeguard and the manual-reset semantics cannot be expressed in an append-only bank.
+
+SHADOW / PAPER RECORDS ONLY.  No order client, no network beyond the object store, no credentials in this module.
+"""
+
+from __future__ import annotations
+
+import argparse
+import gzip
+import hashlib
+import io
+import json
+import os
+import re
+import subprocess
+import sys
+import time
+from datetime import datetime, timezone
+from zoneinfo import ZoneInfo
+
+from mlb.execution.kalshi.ledger import Ledger
+
+PREFIX = "Novig/shadow_ledger"
+VERDICT_KEY = f"{PREFIX}/_verdicts/latest.json"
+SCHEMA = 1
+_ET = ZoneInfo("America/New_York")
+_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
+_CHUNK_RE = re.compile(rf"^{re.escape(PREFIX)}/(\d{{4}}-\d{{2}}-\d{{2}})/[^/]+\.jsonl\.gz$")
+
+ORDER_COLS = ("ts", "day", "mode", "intent_id", "client_order_id", "order_id", "ticker", "game_pk", "side", "contracts",
+              "limit_price", "status", "fill_count", "filled_cost", "fee", "raw_json")
+DECISION_COLS = ("ts", "day", "mode", "intent_id", "ticker", "series", "market", "game_pk", "side", "outcome", "reason",
+                 "p_cons", "p_hat", "n_books", "ask", "ev", "contracts", "limit_price", "lag_class", "inputs_json")
+FILL_COLS = ("fill_id", "order_id", "ticker", "side", "count", "price", "fee", "ts", "mode")
+KV_PREFIX = "grp:"
+DEFAULT_MODES = ("novig", "novig_paper")          # Novig ledger modes; the laptop ledger also holds Kalshi 'shadow' / 'demo' rows
+COLS = {"orders": ORDER_COLS, "decisions": DECISION_COLS, "fills": FILL_COLS, "kv": ("k", "v")}
+TABLES = ("orders", "decisions", "fills", "kv")
+
+
+# ----------------------------------------------------------------------------------------------- object stores
+class DirStore:
+    """A local directory as the bank (tests, a local mirror).  Same contract as GcsStore."""
+
+    def __init__(self, root: str):
+        self.root = root
+
+    def _p(self, key: str) -> str:
+        return os.path.join(self.root, *key.split("/"))
+
+    def list(self, prefix: str) -> list:
+        out = []
+        for d, _dirs, files in os.walk(self.root):
+            for f in files:
+                key = os.path.relpath(os.path.join(d, f), self.root).replace(os.sep, "/")
+                if key.startswith(prefix):
+                    out.append(key)
+        return sorted(out)
+
+    def read(self, key: str) -> bytes:
+        with open(self._p(key), "rb") as fh:
+            return fh.read()
+
+    def write_new(self, key: str, data: bytes) -> bool:
+        p = self._p(key)
+        os.makedirs(os.path.dirname(p), exist_ok=True)
+        try:
+            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
+        except FileExistsError:
+            return False
+        with os.fdopen(fd, "wb") as fh:
+            fh.write(data)
+        return True
+
+    def put(self, key: str, data: bytes) -> None:
+        p = self._p(key)
+        os.makedirs(os.path.dirname(p), exist_ok=True)
+        with open(p, "wb") as fh:
+            fh.write(data)
+
+
+def default_bucket() -> str:
+    b = os.environ.get("MLB_GCS_BUCKET") or os.environ.get("GCS_BUCKET") or ""
+    if not b:
+        raise RuntimeError("no GCS bucket: set MLB_GCS_BUCKET (or pass --bucket)")
+    return b
+
+
+class GcsStore:
+    """GCS through google-cloud-storage (Application Default Credentials; on Cloud Run the job's service account)."""
+
+    def __init__(self, bucket: str | None = None, client=None):
+        self.bucket_name = bucket or default_bucket()
+        self._client = client
+
+    def _cl(self):
+        if self._client is None:
+            from google.cloud import storage
+            self._client = storage.Client()
+        return self._client
+
+    def _blob(self, key: str):
+        return self._cl().bucket(self.bucket_name).blob(key)
+
+    def list(self, prefix: str) -> list:
+        return sorted(b.name for b in self._cl().list_blobs(self.bucket_name, prefix=prefix))
+
+    def read(self, key: str) -> bytes:
+        return self._blob(key).download_as_bytes(timeout=120)
+
+    def write_new(self, key: str, data: bytes) -> bool:
+        from google.api_core.exceptions import PreconditionFailed
+        try:
+            self._blob(key).upload_from_string(data, content_type="application/gzip" if key.endswith(".gz") else "application/json",
+                                               if_generation_match=0, timeout=120)
+            return True
+        except PreconditionFailed:
+            return False                                         # already there: same name == same content
+
+    def put(self, key: str, data: bytes) -> None:
+        self._blob(key).upload_from_string(data, content_type="application/json", timeout=120)
+
+
+class GcloudStore:
+    """GCS through the `gcloud storage` CLI (a laptop with user credentials but no Application Default Credentials)."""
+
+    def __init__(self, bucket: str | None = None):
+        self.bucket_name = bucket or default_bucket()
+
+    def _u(self, key: str) -> str:
+        return f"gs://{self.bucket_name}/{key}"
+
+    def _run(self, args: list, data: bytes | None = None) -> bytes:
+        return subprocess.run(["gcloud", "storage", *args], input=data, capture_output=True, timeout=180, check=True).stdout
+
+    def list(self, prefix: str) -> list:
+        try:
+            out = self._run(["ls", "--recursive", self._u(prefix)]).decode()
+        except subprocess.CalledProcessError:
+            return []                                            # nothing under the prefix yet
+        base = f"gs://{self.bucket_name}/"
+        return sorted(line[len(base):] for line in out.splitlines() if line.startswith(base) and not line.endswith(":") and not line.endswith("/"))
+
+    def read(self, key: str) -> bytes:
+        return self._run(["cat", self._u(key)])
+
+    def write_new(self, key: str, data: bytes) -> bool:
+        if self.list(key):
+            return False
+        self._run(["cp", "-", self._u(key)], data)
+        return True
+
+    def put(self, key: str, data: bytes) -> None:
+        self._run(["cp", "-", self._u(key)], data)
+
+
+def make_store(kind: str = "gcs", bucket: str | None = None):
+    if kind == "gcs":
+        return GcsStore(bucket)
+    if kind == "gcloud":
+        return GcloudStore(bucket)
+    if kind.startswith("dir:"):
+        return DirStore(kind[4:])
+    raise ValueError(f"unknown store {kind!r} (gcs | gcloud | dir:PATH)")
+
+
+# ----------------------------------------------------------------------------------------------- row keys / (de)serialisation
+def et_day(now: datetime | None = None) -> str:
+    return (now or datetime.now(timezone.utc)).astimezone(_ET).date().isoformat()
+
+
+def row_key(table: str, rec: dict) -> str:
+    """Natural key of a banked row (the dedup identity)."""
+    if table == "orders":
+        return f"orders:{rec['intent_id']}"
+    if table == "fills":
+        return f"fills:{rec['fill_id']}"
+    if table == "kv":
+        return f"kv:{rec['k']}"
+    body = json.dumps(rec, sort_keys=True, default=str, separators=(",", ":"))
+    return "decisions:" + hashlib.sha1(body.encode()).hexdigest()[:24]
+
+
+def _select(ledger: Ledger, table: str, modes=None) -> list:
+    """Rows of one table as dicts (no autoincrement id), optionally only those of the given ledger modes.  The Novig
+    position-hold markers are `grp:{day}:novig|{game}|{player}|{stat}` (Kalshi's carry no venue prefix)."""
+    cols = COLS[table]
+    where, args = [], []
+    if table == "kv":
+        where.append("k LIKE 'grp:%'")
+        if modes:
+            where.append("(" + " OR ".join("k LIKE ?" for _ in modes) + ")")
+            args += [f"grp:%:{m}|%" for m in modes]
+    elif modes:
+        where.append(f"mode IN ({','.join('?' * len(modes))})")
+        args += list(modes)
+    q = f"SELECT {','.join(cols)} FROM {table}" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY rowid"
+    with ledger._lock:
+        return [dict(zip(cols, tuple(r))) for r in ledger._c.execute(q, args).fetchall()]
+
+
+def _day_of(table: str, rec: dict, order_day: dict, fallback: str) -> str:
+    if table in ("orders", "decisions"):
+        d = str(rec.get("day") or "")
+    elif table == "fills":
+        d = order_day.get(rec.get("order_id")) or str(rec.get("ts") or "")[:10]
+    else:
+        parts = str(rec["k"]).split(":", 2)
+        d = parts[1] if len(parts) > 2 else ""
+    return d if _DAY_RE.match(d) else fallback
+
+
+def _encode(run_id: str, day: str, items: list) -> tuple:
+    """-> (object key, gzip bytes) for one day's new rows.  gzip mtime is pinned so equal content is byte-identical."""
+    lines = [json.dumps({"hdr": {"schema": SCHEMA, "run_id": run_id, "day": day, "rows": len(items)}}, sort_keys=True)]
+    lines += [json.dumps({"t": t, "r": rec}, sort_keys=True, default=str) for t, rec in items]
+    raw = ("\n".join(lines) + "\n").encode("ascii", "backslashreplace")
+    buf = io.BytesIO()
+    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
+        gz.write(raw)
+    return f"{PREFIX}/{day}/{run_id}_{hashlib.sha1(raw).hexdigest()[:8]}.jsonl.gz", buf.getvalue()
+
+
+def new_run_id(now: datetime | None = None) -> str:
+    return (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ") + f"-{os.getpid()}"
+
+
+# ----------------------------------------------------------------------------------------------- read the bank
+def chunk_keys(store, days=None) -> list:
+    """Chunk object keys, oldest first.  `days` (ET YYYY-MM-DD strings) restricts to those day folders."""
+    prefixes = [f"{PREFIX}/{d}/" for d in days] if days else [f"{PREFIX}/"]
+    keys = sorted({k for p in prefixes for k in store.list(p) if _CHUNK_RE.match(k)})
+    return sorted(keys, key=lambda k: (k.split("/")[-2], k.split("/")[-1]))
+
+
+def read_chunk(store, key: str) -> list:
+    """[(table, record)] of one chunk (header skipped).  A corrupt chunk raises: a silently dropped chunk would silently
+    drop fills from the gate's n."""
+    raw = gzip.decompress(store.read(key)).decode("ascii")
+    out = []
+    for line in raw.splitlines():
+        if not line.strip():
+            continue
+        o = json.loads(line)
+        if "hdr" in o:
+            continue
+        out.append((o["t"], o["r"]))
+    return out
+
+
+def iter_banked(store, days=None, tables=None):
+    """Yield (key, table, record) for every banked row, deduped on the natural key (first occurrence wins)."""
+    seen: set = set()
+    for ck in chunk_keys(store, days):
+        for t, rec in read_chunk(store, ck):
+            if tables is not None and t not in tables:
+                continue
+            k = row_key(t, rec)
+            if k in seen:
+                continue
+            seen.add(k)
+            yield k, t, rec
+
+
+def load_known(store, days=None, tables=None) -> set:
+    return {k for k, _t, _r in iter_banked(store, days, tables)}
+
+
+# ----------------------------------------------------------------------------------------------- bank
+def bank(ledger: Ledger, store, *, known: set | None = None, run_id: str | None = None, now: datetime | None = None,
+         modes=DEFAULT_MODES) -> dict:
+    """Write every ledger row whose natural key is not in `known` as create-only per-day chunks.  `known=None` reads the
+    whole bank first (always safe, just slower); callers that restored the ledger from the bank pass the restore's key set.
+    The set is updated in place with what was written, so a second call in the same process writes nothing new.
+    `modes` limits banking to those ledger modes (default: the Novig ones); None banks every mode."""
+    run_id = run_id or new_run_id(now)
+    run_day = et_day(now)
+    if known is None:
+        known = load_known(store)
+    order_rows = _select(ledger, "orders", modes)
+    order_day = {r["order_id"]: r["day"] for r in order_rows if r.get("order_id")}
+    by_day: dict = {}
+    counts = {t: 0 for t in TABLES}
+    total = 0
+    for t in TABLES:
+        rows = order_rows if t == "orders" else _select(ledger, t, modes)
+        total += len(rows)
+        for rec in rows:
+            k = row_key(t, rec)
+            if k in known:
+                continue
+            by_day.setdefault(_day_of(t, rec, order_day, run_day), []).append((k, t, rec))
+    chunks = []
+    for day in sorted(by_day):
+        items = by_day[day]
+        key, blob = _encode(run_id, day, [(t, rec) for _k, t, rec in items])
+        created = store.write_new(key, blob)          # False == an identical chunk is already there (a retried run)
+        chunks.append({"key": key, "rows": len(items), "created": created, "bytes": len(blob)})
+        for k, t, _rec in items:
+            known.add(k)
+            counts[t] += 1
+    return {"run_id": run_id, "ledger_rows": total, "new_rows": counts, "chunks": chunks,
+            "skipped_known": total - sum(counts.values())}
+
+
+# ----------------------------------------------------------------------------------------------- restore
+def restore_into(ledger: Ledger, store, *, days=None, tables=None) -> dict:
+    """Insert banked rows the ledger does not have yet (original timestamps preserved).  Returns
+    {'known': <natural keys that are in the bank>, 'restored': {table: n}, 'chunks': n}."""
+    want = set(tables) if tables else set(TABLES)
+    existing = {t: {row_key(t, r) for r in _select(ledger, t)} for t in want}
+    known, restored = set(), {t: 0 for t in want}
+    n_chunks = len(chunk_keys(store, days))
+    with ledger._lock:
+        for k, t, rec in iter_banked(store, days, want):
+            known.add(k)
+            if k in existing[t]:
+                continue
+            cols = COLS[t]
+            if t == "decisions":
+                ledger._c.execute(f"INSERT INTO decisions ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
+                                  [rec.get(c) for c in cols])
+            elif t == "orders":
+                ledger._c.execute(f"INSERT OR IGNORE INTO orders ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
+                                  [rec.get(c) for c in cols])
+            elif t == "fills":
+                ledger._c.execute(f"INSERT OR IGNORE INTO fills ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
+                                  [rec.get(c) for c in cols])
+            else:
+                ledger._c.execute("INSERT OR IGNORE INTO kv (k, v) VALUES (?,?)", (rec["k"], rec["v"]))
+            existing[t].add(k)
+            restored[t] += 1
+        ledger._c.commit()
+    return {"known": known, "restored": restored, "chunks": n_chunks}
+
+
+def banked_ledger(store, days=None, tables=None) -> Ledger:
+    """A fresh in-memory Ledger holding the banked rows: the read path for the CLV gate (ev.novig.clv_gate.ledger_bets)."""
+    led = Ledger(":memory:")
+    restore_into(led, store, days=days, tables=tables)
+    return led
+
+
+# ----------------------------------------------------------------------------------------------- CLI
+def summarise(ledger: Ledger) -> dict:
+    with ledger._lock:
+        return {"orders": ledger._c.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
+                "filled_orders": ledger._c.execute("SELECT COUNT(*) FROM orders WHERE fill_count > 0").fetchone()[0],
+                "decisions": ledger._c.execute("SELECT COUNT(*) FROM decisions").fetchone()[0],
+                "fills": ledger._c.execute("SELECT COUNT(*) FROM fills").fetchone()[0]}
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description="Bank / inspect the Novig shadow ledger bank (GCS).  Shadow records only.")
+    ap.add_argument("--store", default="gcs", help="gcs (ADC) | gcloud (CLI) | dir:PATH")
+    ap.add_argument("--bucket", default=None)
+    sub = ap.add_subparsers(dest="cmd", required=True)
+    b = sub.add_parser("bank", help="bank a local sqlite ledger (append-only; re-running writes nothing new)")
+    b.add_argument("--db", required=True)
+    b.add_argument("--all-modes", action="store_true", help="also bank the Kalshi 'shadow' / 'demo' rows (default: Novig modes only)")
+    sub.add_parser("status", help="what is banked (rows by table, filled orders by ledger mode)")
+    r = sub.add_parser("restore", help="restore the bank into a local sqlite ledger (rows it lacks only)")
+    r.add_argument("--db", required=True)
+    a = ap.parse_args(argv)
+    store = make_store(a.store, a.bucket)
+    if a.cmd == "bank":
+        led = Ledger(a.db)
+        res = bank(led, store, modes=None if a.all_modes else DEFAULT_MODES)
+        print(json.dumps(res, indent=1, default=str))
+        return 0
+    if a.cmd == "restore":
+        led = Ledger(a.db)
+        res = restore_into(led, store)
+        print(json.dumps({"restored": res["restored"], "chunks": res["chunks"], "ledger": summarise(led)}, indent=1))
+        return 0
+    led = banked_ledger(store)
+    with led._lock:
+        modes = [tuple(x) for x in led._c.execute(
+            "SELECT mode, COUNT(*), SUM(fill_count > 0), MIN(day), MAX(day) FROM orders GROUP BY mode")]
+    print(json.dumps({"banked": summarise(led), "orders_by_mode(mode,n,filled,first_day,last_day)": modes}, indent=1))
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
```

#### ev/novig/shadow_job.py (+261/-0)

```diff
diff --git a/ev/novig/shadow_job.py b/ev/novig/shadow_job.py
new file mode 100644
index 0000000..6279977
--- /dev/null
+++ b/ev/novig/shadow_job.py
@@ -0,0 +1,261 @@
+"""
+ev.novig.shadow_job -- the Novig SHADOW loop as a Cloud Run Job (python -m ev.novig.shadow_job), plus the CLV-gate status line.
+
+WHAT IT IS.  One scheduled firing of the same shadow pass `python -m ev.props_exec run --novig` runs on the laptop, minus
+everything the laptop needed that a job should not have:
+
+  * consensus comes from the cloud sweep's own `EVSweep/nfl_props/consensus.json` (ev.sweep_nfl_props publishes it every
+    cycle); there is NO Kalshi join (the Novig pass reads only the snapshot's per-book fair prices, and Kalshi's CDN blocks
+    some Cloud Run egress IPs),
+  * Novig data is the PUBLIC read-only catalog (`NovigClient("public-data")`: no key, GET /v3/public/* only),
+  * state is restored from the GCS bank (ev.novig.shadow_bank) at start and banked again after every pass, so the
+    per-day position-hold markers and caps survive between firings and every fill is durable,
+  * the Novig PAPER-sandbox order mirror is NOT available here (it needs the paper trading key, which is not in Secret
+    Manager); the venue is never constructed.
+
+NEVER LIVE.  This module has no order client, no signing, no credentials, and passes `paper_venue=None` to
+ev.novig.exec.run_pass.  Everything it writes is a SHADOW record (a paper fill against the production public book) under
+`Novig/shadow_ledger/`.
+
+TIMING.  Props consensus older than `cons_max_age_min` (25 min) is rejected by the gates, and the sweep republishes every
+30-120 min.  A firing is therefore scheduled a few minutes AFTER a sweep cycle (deploy/setup_novig_shadow.sh) and works only
+while the published snapshot is fresh; it exits early when no game is inside the window or no fresh snapshot arrives.
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import logging
+import sys
+import time
+from datetime import datetime, timedelta, timezone
+
+from ev.novig import clv_gate as cg
+from ev.novig import exec as nx
+from ev.novig import shadow_bank as sb
+from ev.props_config import props_config
+from mlb.execution.kalshi.ledger import Ledger
+from mlb.execution.kalshi.risk import RiskGate
+
+log = logging.getLogger("ev.novig.shadow_job")
+CONSENSUS_KEY = "EVSweep/nfl_props/consensus.json"
+VERDICT_MAX_AGE_H = 24.0                 # reuse the banked verdict when no new fill arrived and it is younger than this
+STATUS_TAG = "NOVIG_CLV_GATE"
+
+
+# ----------------------------------------------------------------------------------------------- snapshot
+def load_snapshot(read=None) -> dict | None:
+    """The sweep's published book consensus {'ts', 'cycle', 'events': [...]}, or None (missing / unreadable)."""
+    if read is None:
+        from mlb_core import storage
+        read = storage.read_bytes
+    try:
+        snap = json.loads(read(CONSENSUS_KEY))
+        datetime.fromisoformat(snap["ts"])
+        return snap if isinstance(snap.get("events"), list) else None
+    except Exception:                                                                # noqa: BLE001
+        log.exception("consensus snapshot unavailable")
+        return None
+
+
+def snapshot_age_min(snap: dict, now: datetime) -> float:
+    return (now - datetime.fromisoformat(snap["ts"])).total_seconds() / 60.0
+
+
+def games_in_window(snap: dict, cfg, now: datetime, horizon_h: float) -> int:
+    """Games in the snapshot that have not reached the pre-kick buffer and kick off within `horizon_h`."""
+    n = 0
+    for ev in snap.get("events", []):
+        try:
+            mins = (datetime.fromisoformat(ev["commence"]) - now).total_seconds() / 60.0
+        except (KeyError, ValueError):
+            continue
+        if cfg.close_buffer_min < mins <= horizon_h * 60.0:
+            n += 1
+    return n
+
+
+# ----------------------------------------------------------------------------------------------- CLV-gate status
+def format_status(verdicts: dict, banked_rows: dict | None = None, cached: bool = False) -> str:
+    """One ASCII line: how far each Novig slice is from the forward-CLV gate.  Slices with no filled bets are collapsed."""
+    cov = verdicts.get("coverage", {})
+    sl = verdicts.get("slices", {})
+    open_n = sum(1 for v in sl.values() if v.get("open"))
+    parts = [f"{STATUS_TAG} filled_bets={cov.get('filled_bets', 0)} usable_close={cov.get('with_usable_close', 0)} "
+             f"open_slices={open_n}/{len(sl)} min_n={verdicts.get('rule', {}).get('min_n')} "
+             f"computed_at={str(verdicts.get('computed_at'))[:19]}{' (cached)' if cached else ''}"]
+    f = lambda x: "n/a" if x is None else f"{x:+.2f}%"                               # noqa: E731
+    empty = []
+    for k, v in sl.items():
+        if not v.get("n_bets"):
+            empty.append(k)
+            continue
+        parts.append(f"{k}: {v.get('status')} n={v.get('n')}/{v.get('n_bets')} days={v.get('n_days')} "
+                     f"meanCLV={f(v.get('mean_clv_pct'))} loCI={f(v.get('ci_lo'))} consCLV={f(v.get('mean_clv_cons_pct'))}")
+    if empty:
+        parts.append(f"no_fills: {','.join(empty)}")
+    if banked_rows:
+        parts.append("banked_rows=" + ",".join(f"{k}:{v}" for k, v in sorted(banked_rows.items())))
+    return " | ".join(parts)
+
+
+def _cached_verdicts(store, now: datetime):
+    try:
+        v = json.loads(store.read(sb.VERDICT_KEY))
+        age_h = (now - datetime.fromisoformat(v["computed_at"])).total_seconds() / 3600.0
+        return v if -1.0 <= age_h <= VERDICT_MAX_AGE_H else None
+    except Exception:                                                                # noqa: BLE001
+        return None
+
+
+def gate_status(store, *, now: datetime | None = None, new_fills: int = 0, source=None, gate_cfg=None) -> str:
+    """Compute (or reuse) the forward-CLV verdict from the BANKED ledger and return the status line.  Never raises: a
+    failure is reported in the line, because the status line must not be able to fail the shadow run.
+    Recomputed when this run produced a new fill or the cached verdict is missing/old; the raw closing-line payloads are
+    only read when there is at least one filled bet."""
+    now = now or datetime.now(timezone.utc)
+    try:
+        cfg = gate_cfg or cg.load_gate_config()
+        cached = None if new_fills else _cached_verdicts(store, now)
+        if cached is not None:
+            return format_status(cached, cached=True)
+        led = sb.banked_ledger(store, tables=("orders", "decisions", "fills"))
+        bets = cg.ledger_bets(led._c)
+        series = books = None
+        if bets:
+            from nfl.props import lines as L
+            lister, reader = source or L.storage_source()
+            days = sorted({b["day"] for b in bets})
+            series, books, _ = L.build_from_source(lister, reader, days[0], days[-1], 0.0, False)
+        v = cg.compute_verdicts(bets, series, books, cfg, now)
+        store.put(sb.VERDICT_KEY, json.dumps(v, sort_keys=True, default=str).encode("ascii", "backslashreplace"))
+        return format_status(v, sb.summarise(led))
+    except Exception as e:                                                           # noqa: BLE001
+        log.exception("clv gate status failed")
+        return f"{STATUS_TAG} unavailable: {type(e).__name__}: {str(e)[:160]}"
+
+
+# ----------------------------------------------------------------------------------------------- the run
+def run(args, *, store=None, nc=None, snapshot_fn=None, clock=None, sleep=time.sleep, ledger=None, gate_source=None) -> int:
+    """One firing.  Returns the process exit code: 0 ok / nothing to do, 1 when a game was in the window but no pass
+    could run (Novig unreachable, ...) or the bank could not be written -- so a broken job is a FAILED execution."""
+    clock = clock or (lambda: datetime.now(timezone.utc))
+    snapshot_fn = snapshot_fn or load_snapshot
+    store = store or sb.make_store(args.store, args.bucket)
+    cfg = props_config()
+    t_end = time.monotonic() + args.max_runtime_sec
+    wait_step = max(1.0, min(30.0, args.loop_seconds))
+    waits_left = int(args.wait_fresh_sec // wait_step)
+    day = sb.et_day(clock())
+    prev = (clock().astimezone(sb._ET) - timedelta(days=1)).date().isoformat()
+    nxt = (clock().astimezone(sb._ET) + timedelta(days=1)).date().isoformat()
+
+    ledger = ledger or Ledger(":memory:")
+    # Orders/fills/kv are what the caps and the one-position-per-player/stat-per-day rule read; decisions are history
+    # (never read by a pass), so they are neither restored nor re-read: everything this process records is new.
+    rs = sb.restore_into(ledger, store, days=[prev, day, nxt], tables=("orders", "fills", "kv"))
+    known = rs["known"]
+    log.info("NOVIG shadow job: restored %s from %s chunk(s) of the bank (days %s..%s)", rs["restored"], rs["chunks"], prev, nxt)
+
+    if nc is None:
+        from ev.novig.client import NovigClient
+        nc = NovigClient("public-data")            # no credentials: GET /v3/public/* only (the client enforces it)
+    risk = RiskGate(cfg, ledger, nx.MODE)
+    from ev.novig.gate import load_exec_gate
+    ngate = load_exec_gate()                        # None unless NOVIG_GATE_ENABLED=1; restrictions only
+
+    legs, legs_loaded = None, 0.0
+    passes = pass_errors = filled_new = 0
+    bank_errors = 0
+    hist: dict = {}
+    window_seen = snapshot_missing = False
+    n_fill_before = _filled(ledger)
+
+    def _bank():
+        nonlocal bank_errors
+        try:
+            res = sb.bank(ledger, store, known=known)
+            if res["chunks"]:
+                log.info("banked %s", json.dumps({"new_rows": res["new_rows"], "chunks": [c["key"] for c in res["chunks"]]}))
+        except Exception:                                                            # noqa: BLE001
+            bank_errors += 1
+            log.exception("BANKING FAILED -- rows stay in this process only")
+
+    while True:
+        now = clock()
+        snap = snapshot_fn()
+        if snap is None:
+            log.error("no consensus snapshot (EVSweep/nfl_props/consensus.json): the sweep has never published or GCS is unreadable")
+            snapshot_missing = True
+            break
+        in_window = games_in_window(snap, cfg, now, args.horizon_hours)
+        if not in_window:
+            log.info("no NFL game between +%.0f min and +%.0f h of the sweep snapshot: nothing to do", cfg.close_buffer_min, args.horizon_hours)
+            break
+        window_seen = True
+        age = snapshot_age_min(snap, now)
+        if age > cfg.cons_max_age_min - args.fresh_margin_min:
+            if passes == 0 and waits_left > 0:          # only wait for the sweep at the START; after a pass the snapshot just aged out
+                waits_left -= 1
+                log.info("snapshot is %.1f min old (limit %.0f - margin %.0f); waiting for the sweep", age, cfg.cons_max_age_min, args.fresh_margin_min)
+                sleep(wait_step)
+                continue
+            log.info("snapshot is %.1f min old and no fresher one arrived: stopping", age)
+            break
+        try:
+            if legs is None or time.monotonic() - legs_loaded > 600:
+                legs, legs_loaded = nx.load_novig_legs(nc, clock()), time.monotonic()
+            cands = nx.candidates(snap["events"], legs, cfg, clock())
+            ns = nx.run_pass(snap_ts=snap["ts"], cands=cands, cfg=cfg, nc=nc, ledger=ledger, risk=risk, clock=clock,
+                             pace_s=args.pace_s, paper_venue=None, paper_risk=None, gate=ngate)
+            passes += 1
+            for k, v in ns["hist"].items():
+                hist[k] = hist.get(k, 0) + v
+            log.info("NOVIG pass %s legs=%s candidates=%s hist=%s executed=%s", passes, len(legs), ns["considered"],
+                     ns["hist"], len(ns["executed"]))
+            for e in ns["executed"]:
+                log.info("  NOVIG %s", e)
+        except Exception:                                                            # noqa: BLE001
+            pass_errors += 1
+            log.exception("novig pass failed")
+        _bank()
+        if risk.killed or time.monotonic() + args.loop_seconds >= t_end:
+            break
+        sleep(args.loop_seconds)
+
+    _bank()
+    filled_new = _filled(ledger) - n_fill_before
+    status = gate_status(store, now=clock(), new_fills=filled_new, source=gate_source)
+    print(status, flush=True)
+    log.info("NOVIG shadow job done: passes=%s pass_errors=%s new_filled_orders=%s hist=%s bank_errors=%s",
+             passes, pass_errors, filled_new, hist, bank_errors)
+    if bank_errors or snapshot_missing:
+        return 1
+    if window_seen and passes == 0 and pass_errors:
+        return 1
+    return 0
+
+
+def _filled(ledger: Ledger) -> int:
+    with ledger._lock:
+        return int(ledger._c.execute("SELECT COUNT(*) FROM orders WHERE mode=? AND fill_count>0", (nx.MODE,)).fetchone()[0])
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description="Novig SHADOW loop as a Cloud Run job (paper fills vs the public book; never live)")
+    ap.add_argument("--store", default="gcs", help="gcs | gcloud | dir:PATH  (the bank)")
+    ap.add_argument("--bucket", default=None)
+    ap.add_argument("--max-runtime-sec", type=float, default=1500.0, help="stop starting passes after this (keep < the schedule gap)")
+    ap.add_argument("--loop-seconds", type=float, default=120.0)
+    ap.add_argument("--wait-fresh-sec", type=float, default=240.0, help="wait this long for a fresh sweep snapshot at start")
+    ap.add_argument("--fresh-margin-min", type=float, default=2.0, help="stop trading when the snapshot is within this of the age limit")
+    ap.add_argument("--horizon-hours", type=float, default=30.0, help="only act on games kicking off within this window")
+    ap.add_argument("--pace-s", type=float, default=0.7, help="pause between Novig book reads (same as the laptop loop)")
+    a = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
+    return run(a)
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### ev/props_exec.py (+26/-1)

```diff
diff --git a/ev/props_exec.py b/ev/props_exec.py
index f87c8fb..ffc5b5d 100644
--- a/ev/props_exec.py
+++ b/ev/props_exec.py
@@ -15,2 +15,5 @@ risk caps and kill switch as the MLB executor (mlb.execution.kalshi.*), and:
   are synthetic). Requires --novig; production Novig is refused in code.
+  python -m ev.props_exec bank [--bank-store gcs|gcloud]   # bank this ledger to GCS Novig/shadow_ledger/ (append-only, idempotent)
+  python -m ev.props_exec run --novig --bank ...           # same, after every pass (laptop loop); the scheduled Cloud Run job is
+                                                           # ev.novig.shadow_job (deploy/setup_novig_shadow.sh)
   python -m ev.props_exec pnl            # grade shadow fills on Kalshi's own settled result
@@ -401,2 +404,5 @@ def main(argv=None) -> int:
     r.add_argument("--env-file", default=None)
+    r.add_argument("--bank", action="store_true",
+                   help="bank the ledger to GCS (Novig/shadow_ledger/) after every pass; failures are logged, never fatal")
+    r.add_argument("--bank-store", default="gcloud", help="gcs (Application Default Credentials) | gcloud (CLI) | dir:PATH")
     r.add_argument("--db", default=DEFAULT_DB)
@@ -404,5 +410,7 @@ def main(argv=None) -> int:
     r.add_argument("--until", default="")
-    for name in ("pnl", "status"):
+    for name in ("pnl", "status", "bank"):
         p = sub.add_parser(name)
         p.add_argument("--db", default=DEFAULT_DB)
+        if name == "bank":
+            p.add_argument("--bank-store", default="gcloud", help="gcs (Application Default Credentials) | gcloud (CLI) | dir:PATH")
     a = ap.parse_args(argv)
@@ -416,2 +424,6 @@ def main(argv=None) -> int:
 
+    if a.cmd == "bank":
+        from ev.novig import shadow_bank as sb
+        print(json.dumps(sb.bank(ledger, sb.make_store(a.bank_store, _bucket())), indent=1, default=str))
+        return 0
     if a.cmd == "pnl":
@@ -446,2 +458,6 @@ def main(argv=None) -> int:
     refresher = None
+    bank_store = bank_known = None
+    if a.bank:
+        from ev.novig import shadow_bank as sb
+        bank_store = sb.make_store(a.bank_store, _bucket())
     if a.refresh_consensus:
@@ -511,2 +527,11 @@ def main(argv=None) -> int:
                 log.exception("pass failed; retrying next cycle")
+        if bank_store is not None:
+            try:                                                                     # banking must never stop the shadow loop
+                if bank_known is None:
+                    bank_known = sb.load_known(bank_store)
+                br = sb.bank(ledger, bank_store, known=bank_known)
+                if br["chunks"]:
+                    log.info("BANKED %s", br["new_rows"])
+            except Exception:                                                        # noqa: BLE001
+                log.exception("banking failed; will retry next cycle")
         if not a.loop_seconds or (until and datetime.now(timezone.utc) >= until) or risk.killed:
```

#### tests/test_novig_shadow_bank.py (+277/-0)

```diff
diff --git a/tests/test_novig_shadow_bank.py b/tests/test_novig_shadow_bank.py
new file mode 100644
index 0000000..e715877
--- /dev/null
+++ b/tests/test_novig_shadow_bank.py
@@ -0,0 +1,277 @@
+"""ev.novig.shadow_bank: append-only, idempotent GCS banking of the Novig shadow ledger and its restore / gate read path.
+Local DirStore / fake GCS client only: no network, no credentials."""
+import gzip
+import json
+import os
+import re
+from datetime import timedelta
+from pathlib import Path
+
+import pytest
+
+from ev.novig import clv_gate as cg
+from ev.novig import exec as nx
+from ev.novig import shadow_bank as sb
+from ev.props_config import props_config
+from mlb.execution.kalshi.ledger import Ledger
+from mlb.execution.kalshi.risk import RiskGate
+from tests.test_novig_exec import LEG, T0, FakeNC, point
+
+
+def make_pass(ledger, nc=None, p=None, dt=0.5):
+    cfg = props_config(env={})
+    risk = RiskGate(cfg, ledger, nx.MODE)
+    return nx.run_pass(snap_ts=T0.isoformat(), cands=[(LEG, p or point(), 300.0)], cfg=cfg, nc=nc or FakeNC(0.50, 0.48),
+                       ledger=ledger, risk=risk, clock=lambda: T0 + timedelta(seconds=dt), pace_s=0)
+
+
+def counts(ledger):
+    with ledger._lock:
+        return {t: ledger._c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("orders", "decisions", "fills", "kv")}
+
+
+@pytest.fixture
+def store(tmp_path):
+    return sb.DirStore(str(tmp_path / "bank"))
+
+
+# ------------------------------------------------------------------ round trip
+def test_bank_then_restore_reproduces_the_ledger_and_the_gate_reads_the_same_bets(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    s = make_pass(led)
+    assert s["hist"].get("EXECUTED") == 1
+    res = sb.bank(led, store, now=T0)
+    assert res["new_rows"] == {"orders": 1, "decisions": 1, "fills": 1, "kv": 1} and res["skipped_known"] == 0
+    assert [c["key"].split("/")[:3] for c in res["chunks"]] == [["Novig", "shadow_ledger", s["day"]]]
+
+    back = sb.banked_ledger(store)
+    assert counts(back) == counts(led)
+    assert cg.ledger_bets(back._c) == cg.ledger_bets(led._c) and len(cg.ledger_bets(back._c)) == 1
+    with led._lock, back._lock:                                    # original timestamps survive, they are the entry time
+        q = "SELECT ts, day, mode, intent_id, filled_cost, fill_count, fee, raw_json FROM orders"
+        assert [tuple(r) for r in back._c.execute(q)] == [tuple(r) for r in led._c.execute(q)]
+        assert [tuple(r) for r in back._c.execute("SELECT * FROM kv")] == [tuple(r) for r in led._c.execute("SELECT * FROM kv")]
+
+
+def test_every_decision_is_banked_not_only_the_fills(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led, FakeNC(0.30, 0.30), p=point(p_over=0.50))        # no edge: a rejection decision, no order
+    res = sb.bank(led, store, now=T0)
+    assert res["new_rows"]["decisions"] == 1 and res["new_rows"]["orders"] == 0
+    back = sb.banked_ledger(store)
+    assert back.histogram(back._c.execute("SELECT day FROM decisions").fetchone()[0]) == led.histogram(
+        led._c.execute("SELECT day FROM decisions").fetchone()[0])
+
+
+# ------------------------------------------------------------------ idempotent / append-safe
+def test_banking_twice_writes_nothing_new_and_never_rewrites_a_chunk(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    first = sb.bank(led, store, now=T0)
+    keys = store.list(sb.PREFIX + "/")
+    blobs = {k: store.read(k) for k in keys}
+    again = sb.bank(led, store, run_id="other-run")                 # cold: reads the bank, finds everything already there
+    assert again["chunks"] == [] and again["skipped_known"] == 4 and sum(again["new_rows"].values()) == 0
+    assert store.list(sb.PREFIX + "/") == keys                     # no new object
+    assert {k: store.read(k) for k in keys} == blobs               # no object changed
+    assert first["new_rows"]["orders"] == 1
+    # a writer that does NOT know the bank (known=set()) may write a duplicate chunk, but never touches the old ones and the
+    # restored ledger is unchanged: reads dedupe on the natural key
+    blind = sb.bank(led, store, known=set(), run_id="blind-run")
+    assert blind["chunks"][0]["created"] and all(store.read(k) == v for k, v in blobs.items())
+    assert counts(sb.banked_ledger(store)) == {"orders": 1, "decisions": 1, "fills": 1, "kv": 1}
+
+
+def test_incremental_bank_writes_only_the_new_rows(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led, FakeNC(0.30, 0.30), p=point(p_over=0.50))        # a rejection: a decision, no order
+    known = set()
+    r1 = sb.bank(led, store, known=known, run_id="r1")
+    make_pass(led, dt=1.5)                                          # later: the same player now fills
+    r2 = sb.bank(led, store, known=known, run_id="r2")
+    assert r1["new_rows"] == {"orders": 0, "decisions": 1, "fills": 0, "kv": 0}
+    assert r2["new_rows"] == {"orders": 1, "decisions": 1, "fills": 1, "kv": 1}
+    back = sb.banked_ledger(store)
+    assert counts(back) == counts(led) == {"orders": 1, "decisions": 2, "fills": 1, "kv": 1}
+
+
+def test_two_writers_banking_the_same_fill_are_deduped_on_restore(store, tmp_path):
+    a, b = Ledger(str(tmp_path / "a.sqlite")), Ledger(str(tmp_path / "b.sqlite"))
+    make_pass(a)
+    make_pass(b)                                                   # same intent_id (deterministic), same fill ids
+    sb.bank(a, store, run_id="writer-a")
+    sb.bank(b, store, known=set(), run_id="writer-b")                # concurrent writer: did not see a's chunk
+    assert len([k for k in store.list(sb.PREFIX + "/") if k.endswith(".gz")]) >= 2     # both wrote, neither clobbered
+    back = sb.banked_ledger(store)
+    c = counts(back)
+    assert c["orders"] == 1 and c["fills"] == 1 and c["kv"] == 1
+    assert len(cg.ledger_bets(back._c)) == 1                        # n counts the bet once
+
+
+def test_create_only_never_overwrites(store):
+    assert store.write_new("Novig/shadow_ledger/2026-11-05/x.jsonl.gz", b"one") is True
+    assert store.write_new("Novig/shadow_ledger/2026-11-05/x.jsonl.gz", b"two") is False
+    assert store.read("Novig/shadow_ledger/2026-11-05/x.jsonl.gz") == b"one"
+
+
+def test_identical_content_in_a_retried_run_is_a_noop(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    r1 = sb.bank(led, store, known=set(), run_id="same-run")
+    r2 = sb.bank(led, store, known=set(), run_id="same-run")        # a crashed-and-retried run that forgot what it banked
+    assert [c["key"] for c in r1["chunks"]] == [c["key"] for c in r2["chunks"]]
+    assert r1["chunks"][0]["created"] is True and r2["chunks"][0]["created"] is False
+    assert counts(sb.banked_ledger(store)) == {"orders": 1, "decisions": 1, "fills": 1, "kv": 1}
+
+
+# ------------------------------------------------------------------ modes
+def test_only_novig_modes_are_banked_by_default(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    led.record_order(day="2026-10-12", mode="shadow", intent_id="kalshi-1", client_order_id="c", order_id="o", ticker="KX",
+                     game_pk="g", side="yes", contracts=1, limit_price=0.5, status="FILLED", fill_count=1.0, filled_cost=0.5)
+    led.record_decision(day="2026-10-12", mode="shadow", outcome="EXECUTED", intent_id="kalshi-1")
+    led.kv_set("grp:2026-10-12:g|p|rec_yds", "kalshi-1")                    # a Kalshi hold marker (no venue prefix)
+    led.kv_set("kill_reason", "x")                                          # never banked
+    sb.bank(led, store, now=T0)
+    back = sb.banked_ledger(store)
+    with back._lock:
+        assert {r[0] for r in back._c.execute("SELECT mode FROM orders")} == {"novig"}
+        assert [r[0] for r in back._c.execute("SELECT k FROM kv")] == [f"grp:{nx_day(led)}:novig|{LEG.game_key}|{LEG.player_norm}|{LEG.stat}"]
+    full = Ledger(":memory:")
+    allstore = sb.DirStore(str(store.root) + "_all")
+    sb.bank(led, allstore, modes=None, now=T0)
+    sb.restore_into(full, allstore)
+    with full._lock:
+        assert {r[0] for r in full._c.execute("SELECT mode FROM orders")} == {"novig", "shadow"}
+        assert "kill_reason" not in {r[0] for r in full._c.execute("SELECT k FROM kv")}
+
+
+def nx_day(led):
+    with led._lock:
+        return led._c.execute("SELECT day FROM orders WHERE mode='novig'").fetchone()[0]
+
+
+# ------------------------------------------------------------------ restore keeps the run state
+def test_restored_ledger_still_holds_the_position_and_the_intent(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    sb.bank(led, store, now=T0)
+    fresh = Ledger(":memory:")
+    res = sb.restore_into(fresh, store, days=[nx_day(led)], tables=("orders", "fills", "kv"))
+    assert res["restored"] == {"orders": 1, "fills": 1, "kv": 1} and counts(fresh)["decisions"] == 0
+    s = make_pass(fresh)                                           # a later firing, a different process
+    assert s["hist"] == {"REJ_GROUP_HELD": 1} and counts(fresh)["orders"] == 1
+    # decisions of the new process are banked, the restored rows are not re-written
+    r = sb.bank(fresh, store, known=res["known"], run_id="later")
+    assert r["new_rows"]["orders"] == 0 and r["new_rows"]["fills"] == 0 and r["new_rows"]["decisions"] == 0
+    assert counts(sb.banked_ledger(store))["orders"] == 1
+
+
+def test_restore_into_a_populated_ledger_adds_only_missing_rows(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    sb.bank(led, store, now=T0)
+    before = counts(led)
+    res = sb.restore_into(led, store)
+    assert counts(led) == before and sum(res["restored"].values()) == 0 and len(res["known"]) == 4
+
+
+def test_day_filter_reads_only_those_day_folders(store, tmp_path):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    sb.bank(led, store, now=T0)
+    assert sb.chunk_keys(store, days=["1999-01-01"]) == []
+    assert len(sb.chunk_keys(store, days=[nx_day(led)])) == 1
+    assert sb.chunk_keys(store) == sb.chunk_keys(store, days=[nx_day(led)])
+
+
+def test_a_corrupt_chunk_raises_instead_of_silently_dropping_fills(store):
+    store.write_new(f"{sb.PREFIX}/2026-11-05/bad_deadbeef.jsonl.gz", b"not gzip")
+    with pytest.raises(Exception):
+        sb.banked_ledger(store)
+
+
+def test_verdict_object_is_not_mistaken_for_a_chunk(store):
+    store.put(sb.VERDICT_KEY, b"{}")
+    assert sb.chunk_keys(store) == []
+    assert counts(sb.banked_ledger(store)) == {"orders": 0, "decisions": 0, "fills": 0, "kv": 0}
+
+
+# ------------------------------------------------------------------ the gate reads the banked copy
+def test_clv_gate_cli_compute_can_read_the_bank(store, tmp_path, capsys):
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    sb.bank(led, store, now=T0)
+    out = tmp_path / "v.json"
+    assert cg.main(["compute", "--bank", "--store", f"dir:{store.root}", "--out", str(out)]) == 0
+    v = json.loads(out.read_text())
+    assert v["coverage"]["filled_bets"] == 1 and v["coverage"]["dropped_reasons"] == {"no_closing_snapshot": 1}
+    assert v["slices"]["nfl|rec_yds"]["status"] == "insufficient_data" and not any(s["open"] for s in v["slices"].values())
+
+
+# ------------------------------------------------------------------ GCS store contract (fake client)
+class _Blob:
+    def __init__(self, bucket, name):
+        self.bucket, self.name = bucket, name
+
+    def upload_from_string(self, data, content_type=None, if_generation_match=None, timeout=None):
+        from google.api_core.exceptions import PreconditionFailed
+        if if_generation_match == 0 and self.name in self.bucket.objs:
+            raise PreconditionFailed("exists")
+        self.bucket.objs[self.name] = data
+
+    def download_as_bytes(self, timeout=None):
+        return self.bucket.objs[self.name]
+
+
+class _Bucket:
+    def __init__(self):
+        self.objs = {}
+
+    def blob(self, name):
+        return _Blob(self, name)
+
+
+class _Client:
+    def __init__(self):
+        self.b = _Bucket()
+
+    def bucket(self, _name):
+        return self.b
+
+    def list_blobs(self, _bucket, prefix=""):
+        return [_Blob(self.b, n) for n in self.b.objs if n.startswith(prefix)]
+
+
+def test_gcs_store_writes_create_only_and_roundtrips(tmp_path):
+    client = _Client()
+    gs = sb.GcsStore("bkt", client=client)
+    led = Ledger(str(tmp_path / "src.sqlite"))
+    make_pass(led)
+    r = sb.bank(led, gs, now=T0)
+    assert r["chunks"][0]["created"] and list(client.b.objs) == [r["chunks"][0]["key"]]
+    assert gs.write_new(r["chunks"][0]["key"], b"clobber") is False and client.b.objs[r["chunks"][0]["key"]] != b"clobber"
+    assert counts(sb.banked_ledger(gs)) == {"orders": 1, "decisions": 1, "fills": 1, "kv": 1}
+    assert gzip.decompress(client.b.objs[r["chunks"][0]["key"]]).decode("ascii").startswith('{"hdr"')
+
+
+def test_bucket_is_required_not_guessed(monkeypatch):
+    monkeypatch.delenv("MLB_GCS_BUCKET", raising=False)
+    monkeypatch.delenv("GCS_BUCKET", raising=False)
+    with pytest.raises(RuntimeError):
+        sb.GcsStore()
+
+
+# ------------------------------------------------------------------ safety: shadow records only
+def test_bank_and_job_modules_have_no_order_client_or_credential_code():
+    root = Path(__file__).resolve().parent.parent / "ev" / "novig"
+    banned = re.compile(r"place_order|paper_orders|PaperVenue|NovigPaperVenue|trading_client|novig\.setup|signing|private_key|"
+                        r"api_key|password|os\.environ\[|KEXEC_RFQ|load_ed25519|requests|urllib|httpx|socket", re.I)
+    for name in ("shadow_bank.py", "shadow_job.py"):
+        src = (root / name).read_text(encoding="ascii")                                # also proves ASCII-only
+        code = re.sub(r'"""[\s\S]*?"""', "", "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#")))
+        assert not banned.search(code), (name, banned.search(code).group(0))
+    job = (root / "shadow_job.py").read_text(encoding="ascii")
+    assert "NovigClient(\"public-data\")" in job and "paper_venue=None" in job
+    assert os.path.exists(root / "shadow_bank.py")
```

#### tests/test_novig_shadow_job.py (+209/-0)

```diff
diff --git a/tests/test_novig_shadow_job.py b/tests/test_novig_shadow_job.py
new file mode 100644
index 0000000..2783ad1
--- /dev/null
+++ b/tests/test_novig_shadow_job.py
@@ -0,0 +1,209 @@
+"""ev.novig.shadow_job: one scheduled firing of the Novig SHADOW loop (restore -> pass -> bank -> CLV-gate status line).
+Fake Novig client, local DirStore, injected clock/snapshot: no network, no credentials, no orders of any kind."""
+import json
+import os
+import types
+from datetime import timedelta
+
+import pytest
+
+from ev.novig import shadow_bank as sb
+from ev.novig import shadow_job as sj
+from ev.novig.client import Book
+from tests.test_novig_exec import FX, LEG, T0, point
+
+NOW = T0 + timedelta(seconds=0.5)
+
+
+class FakeNovig:
+    """The public-catalog surface the pass uses. `down=True` simulates an unreachable Novig (every call raises)."""
+
+    def __init__(self, over_bid=0.50, under_bid=0.48, down=False):
+        self.b = {LEG.over_id: [{"price": str(over_bid), "qty": 100_000}], LEG.under_id: [{"price": str(under_bid), "qty": 100_000}]}
+        self.down, self.calls = down, 0
+
+    def list_events(self, league, **kw):
+        self._ok()
+        return FX["events"]
+
+    def list_markets(self, league, **kw):
+        self._ok()
+        return FX["markets"]
+
+    def get_book(self, market_id, depth=10):
+        self._ok()
+        return Book(market_id, self.b, 1, T0.timestamp())
+
+    def _ok(self):
+        self.calls += 1
+        if self.down:
+            raise RuntimeError("novig unreachable")
+
+
+def snapshot(age_min=6.0, with_game=True, p_over=0.55):
+    ev = {"game_key": LEG.game_key, "commence": LEG.start_utc.isoformat(), "event_id": "e1", "points": [point(p_over=p_over)]}
+    return {"ts": (NOW - timedelta(minutes=age_min)).isoformat(), "cycle": 1, "events": [ev] if with_game else []}
+
+
+def args(**kw):
+    d = dict(store="dir:x", bucket=None, max_runtime_sec=0.0, loop_seconds=0.01, wait_fresh_sec=0.0, fresh_margin_min=2.0,
+             horizon_hours=30.0, pace_s=0.0)
+    d.update(kw)
+    return types.SimpleNamespace(**d)
+
+
+def fire(store, nc=None, snap=None, **kw):
+    nc = nc if nc is not None else FakeNovig()
+    snap = snap if snap is not None else snapshot()
+    return sj.run(args(**kw), store=store, nc=nc, snapshot_fn=lambda: snap, clock=lambda: NOW, sleep=lambda s: None,
+                  gate_source=(lambda prefix: [], lambda key: b"")), nc
+
+
+@pytest.fixture
+def store(tmp_path):
+    return sb.DirStore(str(tmp_path / "bank"))
+
+
+def banked_counts(store):
+    led = sb.banked_ledger(store)
+    with led._lock:
+        return {t: led._c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("orders", "decisions", "fills", "kv")}
+
+
+# ------------------------------------------------------------------ the happy path
+def test_a_firing_paper_fills_banks_everything_and_prints_the_gate_line(store, capsys):
+    rc, nc = fire(store)
+    out = capsys.readouterr().out
+    assert rc == 0 and nc.calls > 0
+    assert banked_counts(store) == {"orders": 1, "decisions": 1, "fills": 1, "kv": 1}
+    line = [l for l in out.splitlines() if l.startswith(sj.STATUS_TAG)]
+    assert len(line) == 1 and "filled_bets=1" in line[0] and "open_slices=0/5" in line[0] and "min_n=250" in line[0]
+    assert "nfl|rec_yds: insufficient_data n=0/1" in line[0]                 # filled, but no banked closing payloads in this fake
+    assert "banked_rows=decisions:1,filled_orders:1,fills:1,orders:1" in line[0]
+    assert all(ord(c) < 128 for c in line[0])
+    v = json.loads(store.read(sb.VERDICT_KEY))                         # the derived verdict is banked too
+    assert v["coverage"]["filled_bets"] == 1 and not any(s["open"] for s in v["slices"].values())
+
+
+def test_the_next_firing_restores_state_and_does_not_buy_the_same_prop_twice(store, capsys):
+    fire(store)
+    capsys.readouterr()
+    rc, _ = fire(store)
+    out = capsys.readouterr().out
+    assert rc == 0
+    assert banked_counts(store)["orders"] == 1 and banked_counts(store)["fills"] == 1       # still ONE position
+    line = [l for l in out.splitlines() if l.startswith(sj.STATUS_TAG)][0]
+    assert "filled_bets=1" in line and "(cached)" in line                                    # no new fill: verdict reused
+
+
+def test_a_new_fill_recomputes_the_verdict_instead_of_serving_the_cache(store, capsys):
+    fire(store, snap=snapshot(with_game=True))
+    capsys.readouterr()
+    # a firing that fills nothing reuses the cache ...
+    fire(store)
+    assert "(cached)" in capsys.readouterr().out
+    # ... and the cache is ignored once the run itself produced a fill (here: wipe the bank's orders by using a new bank)
+    other = sb.DirStore(str(store.root) + "_2")
+    other.put(sb.VERDICT_KEY, store.read(sb.VERDICT_KEY))
+    fire(other)
+    assert "(cached)" not in capsys.readouterr().out
+
+
+# ------------------------------------------------------------------ nothing to do / loud failures
+def test_no_game_in_the_window_touches_neither_novig_nor_the_bank(store, capsys):
+    rc, nc = fire(store, snap=snapshot(with_game=False))
+    assert rc == 0 and nc.calls == 0 and banked_counts(store)["orders"] == 0
+    assert sj.STATUS_TAG in capsys.readouterr().out                    # the status line is still printed
+
+
+def test_a_stale_snapshot_is_never_traded(store):
+    rc, nc = fire(store, snap=snapshot(age_min=24.0))                    # limit 25 - margin 2 = 23
+    assert rc == 0 and nc.calls == 0 and banked_counts(store)["decisions"] == 0
+
+
+def test_the_job_waits_for_a_fresh_snapshot_only_before_its_first_pass(store):
+    sleeps = []
+    sj.run(args(wait_fresh_sec=90.0, loop_seconds=30.0), store=store, nc=FakeNovig(), snapshot_fn=lambda: snapshot(age_min=40.0),
+           clock=lambda: NOW, sleep=sleeps.append, gate_source=(lambda p: [], lambda k: b""))
+    assert len(sleeps) == 3 and banked_counts(store)["decisions"] == 0          # waited 3 x 30 s, then gave up
+    seq = iter([snapshot(age_min=6.0)] + [snapshot(age_min=40.0)] * 20)
+    sleeps.clear()
+    sj.run(args(max_runtime_sec=3600.0, wait_fresh_sec=90.0, loop_seconds=30.0), store=store, nc=FakeNovig(),
+           snapshot_fn=lambda: next(seq), clock=lambda: NOW, sleep=sleeps.append, gate_source=(lambda p: [], lambda k: b""))
+    assert sleeps == [30.0]                                                     # one inter-pass sleep, no wait loop after the pass
+
+
+def test_a_fresh_enough_snapshot_is_traded(store):
+    rc, nc = fire(store, snap=snapshot(age_min=22.0, p_over=0.57))      # an old snapshot widens the EV hurdle
+    assert rc == 0 and nc.calls > 0 and banked_counts(store)["orders"] == 1
+
+
+def test_missing_snapshot_fails_the_execution(store):
+    rc = sj.run(args(), store=store, nc=FakeNovig(), snapshot_fn=lambda: None, clock=lambda: NOW, sleep=lambda s: None,
+                gate_source=(lambda p: [], lambda k: b""))
+    assert rc == 1
+
+
+def test_unreachable_novig_fails_the_execution_and_banks_nothing(store):
+    rc, _ = fire(store, nc=FakeNovig(down=True))
+    assert rc == 1 and banked_counts(store) == {"orders": 0, "decisions": 0, "fills": 0, "kv": 0}
+
+
+def test_a_bank_write_failure_fails_the_execution_loudly(store, monkeypatch):
+    monkeypatch.setattr(store, "write_new", lambda key, data: (_ for _ in ()).throw(OSError("gcs down")))
+    rc, _ = fire(store)
+    assert rc == 1
+
+
+def test_the_status_line_never_raises(store, monkeypatch):
+    monkeypatch.setattr(sb, "banked_ledger", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
+    line = sj.gate_status(store, now=NOW)
+    assert line.startswith(sj.STATUS_TAG + " unavailable") and "ValueError" in line
+
+
+# ------------------------------------------------------------------ pure helpers
+def test_games_in_window_respects_the_pre_kick_buffer_and_horizon():
+    from ev.props_config import props_config
+    cfg = props_config(env={})
+    s = snapshot()
+    assert sj.games_in_window(s, cfg, NOW, 30.0) == 1
+    assert sj.games_in_window(s, cfg, LEG.start_utc - timedelta(minutes=10), 30.0) == 0       # inside the 20 min buffer
+    assert sj.games_in_window(s, cfg, LEG.start_utc - timedelta(hours=40), 30.0) == 0         # beyond the horizon
+    assert sj.games_in_window({"events": [{"commence": "garbage"}]}, cfg, NOW, 30.0) == 0
+
+
+def test_format_status_collapses_empty_slices_and_stays_ascii():
+    v = {"computed_at": "2026-11-05T12:00:00+00:00", "rule": {"min_n": 250},
+         "coverage": {"filled_bets": 3, "with_usable_close": 2, "dropped_reasons": {}},
+         "slices": {"nfl|rec_yds": {"status": "insufficient_data", "open": False, "n": 2, "n_bets": 3, "n_days": 1,
+                                    "mean_clv_pct": -1.1, "ci_lo": None, "mean_clv_cons_pct": 2.7},
+                    "nfl|pass_yds": {"status": "no_data", "open": False, "n": 0, "n_bets": 0, "n_days": 0,
+                                     "mean_clv_pct": None, "ci_lo": None, "mean_clv_cons_pct": None}}}
+    line = sj.format_status(v, {"orders": 3})
+    assert "open_slices=0/2" in line and "nfl|rec_yds: insufficient_data n=2/3 days=1 meanCLV=-1.10% loCI=n/a consCLV=+2.70%" in line
+    assert "no_fills: nfl|pass_yds" in line and "banked_rows=orders:3" in line and all(ord(c) < 128 for c in line)
+
+
+def test_the_job_never_constructs_a_paper_venue_or_a_keyed_client(store, monkeypatch):
+    seen = {}
+    real = sj.nx.run_pass
+
+    def spy(**kw):
+        seen.update(kw)
+        return real(**kw)
+    monkeypatch.setattr(sj.nx, "run_pass", spy)
+    fire(store)
+    assert seen["paper_venue"] is None and seen["paper_risk"] is None
+    from ev.novig.client import NovigClient, NovigProductionNotEnabled
+    with pytest.raises(NovigProductionNotEnabled):
+        NovigClient("public-data", key_id="k")                           # the only client the job builds refuses credentials
+
+
+def test_setup_script_is_shadow_only_and_wired_per_repo_convention():
+    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
+    sh = open(os.path.join(root, "deploy", "setup_novig_shadow.sh"), encoding="ascii").read()
+    assert 'PAUSE:-0' in sh and "roles/run.invoker" in sh and "mlb-betting-feeds" in sh
+    assert 'set-secrets="MLB_GCS_BUCKET=mlb-gcs-bucket:latest"' in sh                       # the ONLY secret mounted
+    code = "\n".join(l for l in sh.splitlines() if not l.lstrip().startswith("#"))
+    assert "gcloud secrets create" not in code and "NOVIG" not in code.replace("novig-shadow", "").replace("ev.novig", "")
+    assert "build_all_images" not in code
```

## PR #197: Gated-eval core: sport-agnostic gates, max-T, freeze/held driver, garble test (infra)

- URL: https://github.com/lmaynor/mlb-betting/pull/197 | State: OPEN, unmerged | Branch: `feat/gated-eval-core` @ 547f9fc94 -> main @ 4499b5b3a

### PR body

## Summary
Infra half of the split of #196 (merge this FIRST; the NFL and NBA PRs are stacked on it). Sport-agnostic machinery for "does a model beat the closing line when it is confident", pre-registered and forking-paths-aware:

- `mlb_core/eval/gating.py`: six gates (EDGE, SD, AGREE, PHASE, DQ, COMBO) with one dev-quantile threshold each (outcomes never read), dev screen, Holm over survivors, and a date-clustered max-T sign-flip over the whole family of cells; per cell: coverage, clustered paired log loss vs the close, blend c, MDE, edge-tercile monotonicity, ROI at close / best price with CI, no-model line-shopping control.
- `mlb_core/eval/gated_run.py`: two-stage driver (`GatedSource` -> `run_dev` / `run_held`) that freezes thresholds before held-out, refuses an edited freeze, a different records file or season split, and a second look without `allow_rescore`.
- `mlb_core/eval/garble.py`: post-kickoff garble leakage test primitives (non-null cells only: moving a NaN score onto a game masqueraded as a leak on the first real NFL run).
- `docs/analysis/gated_eval_methodology_2026-11-05.md`; `tests/test_gating_core.py` (11 tests, no sport package); CONTEXT.md entry.

Takes event frames / callables as arguments; imports no sport package, no `engine` identifier. The per-sport phase minimum is an argument, not a constant here.

## Not in this PR
Any `nfl/` or `nba/` file, replay glue, results or verdicts (PRs `feat/nfl-gated-eval` and `feat/nba-gated-eval`). Pointer only: first-run outcome was NBA = NO, NFL = INCONCLUSIVE.

## Deploy impact
None. Offline research tooling; UNVALIDATED; nothing in serving reads it.

## Test evidence
`pytest tests/test_gating_core.py` -> 11 passed (planted signal found by the EDGE gate and surviving max-T; market-exact world has no winning gate; family-wise error under the null controlled; thresholds never read y; freeze / one-look / tamper guards).

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- 547f9fc feat: sport-agnostic gated-eval core (gates, max-T, freeze/held driver, garble test)

### Diffstat

```
 CONTEXT.md                                         |   2 +
 docs/analysis/gated_eval_methodology_2026-11-05.md |  51 +++
 mlb_core/eval/garble.py                            |  54 ++++
 mlb_core/eval/gated_run.py                         | 114 +++++++
 mlb_core/eval/gating.py                            | 357 +++++++++++++++++++++
 tests/test_gating_core.py                          | 170 ++++++++++
 6 files changed, 748 insertions(+)
```

### Diff (1-line context)

#### CONTEXT.md (+2/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 453acf7..7e7fd22 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4154,2 +4154,4 @@ separate, later effort. Full detail lives in `nba/README.md`; plan + decisions i
 
+- **Gated-eval core (2026-11-05, `mlb_core/eval/{gating,gated_run,garble}.py`, branch `feat/gated-eval-core`, infra only):** sport-agnostic machinery for "does a model beat the close when confident": 6 pre-registered gates with dev-quantile thresholds, a two-stage driver that freezes thresholds before held-out and refuses a second look, Holm + max-T sign-flip over the whole family, and a post-kickoff garble leakage test. Takes event frames / replay callables as arguments; imports no sport package. Each sport's adapter and verdict is its own PR. See docs/analysis/gated_eval_methodology_2026-11-05.md.
+
 - **Shot charts (2026-11-03, branch `feat/edge-shot-charts`, undeployed):** `nba/shots/` turns a shot table (the supplied `NBA_2004_2025_Shots.csv`, stats.nba.com lineage, ends 2025-04-13) into per-season artifacts under `NBA/shots/`; `nba/shots/charts.py` serves them to the `/edge` inspector (made/missed map, hex map vs league with the -9/-3/0/+3/+9 breaks and an FG% / points-per-shot colour toggle, heat map, zone map, matchup map, assisted-basket map (2025-26 on), filters for last 10 / home / away / vs opponent / quarter, distance curve, quarter table, expected FG% and shot-making) beside the `Trends` tab (game log vs line with rolling means, distribution, splits, minutes fit, teammate-out, variance drivers); the inspector for NBA rows is now Trends / Shots / Prices. 2025-26 and 2026-27 shots come from ESPN play-by-play (`nba/shots/espn.py`). Licensing and source facts: `docs/solutions/integration-issues/nba-shot-chart-source-and-licensing.md`.
```

#### docs/analysis/gated_eval_methodology_2026-11-05.md (+51/-0)

```diff
diff --git a/docs/analysis/gated_eval_methodology_2026-11-05.md b/docs/analysis/gated_eval_methodology_2026-11-05.md
new file mode 100644
index 0000000..cae6d08
--- /dev/null
+++ b/docs/analysis/gated_eval_methodology_2026-11-05.md
@@ -0,0 +1,51 @@
+# Confidence-gated evaluation: shared methodology (2026-11-05)
+
+Infra only: `mlb_core/eval/gating.py`, `gated_run.py`, `garble.py`. Sport-agnostic, no sport package imported, nothing deployed, UNVALIDATED research tooling.
+Each sport's adapter, replay glue, results and verdict live in that sport's own PR / doc (`docs/analysis/nfl_confidence_gated_eval_2026-11-05.md`,
+`docs/analysis/nba_confidence_gated_eval_2026-11-05.md`). Pointer only: the pre-registered outcome of the first runs was NBA = NO, NFL = INCONCLUSIVE.
+
+## Question
+"The model does not need to beat the market on every game, only when it is confident." Legitimate and testable, and a classic garden of forking paths, so the
+protocol is fixed in code before any outcome is scored.
+
+## Event frame (what an adapter supplies)
+One row per (game, market) event: `date, p_model, p_mkt, y, season`, price columns `dec_{a,b}_{med,best}` (decimal odds of the event / its opposite at the median and best
+price), and pre-game confidence inputs `c_kal c_feat c_mu` (component and blended expected margin or total on the line's scale), `c_line` (the market line on that scale),
+`c_sd` (rating uncertainty), `c_phase` (games played this season), `c_dq` (1 = hole in recent data; NaN if the sport has no such flag). Scoring itself is
+`mlb_core.eval.market_scoring` (date-clustered paired log loss, de-vigged close).
+
+## Gates (one threshold each; thresholds are never tuned on outcomes)
+| gate | rule |
+|---|---|
+| EDGE | `abs(p_model - p_mkt)` in the top quartile of the DEV distribution, per market |
+| SD | `c_sd` in the lowest DEV tercile, per market |
+| AGREE | `c_kal`, `c_feat` and `c_mu` on the same side of `c_line` as the bet. Not applicable where `c_feat` is missing |
+| PHASE | `c_phase >= phase_min`, a constant the adapter fixes up front |
+| DQ | `c_dq == 0`; declared degenerate (not tried) when it keeps more than 98% of games |
+| COMBO | EDGE and PHASE and (AGREE where applicable) |
+
+## Pre-registration
+1. `freeze_thresholds` reads DEV-split features only (a test pins that the outcome column is never read) and returns the frozen dict.
+2. DEV screen: a cell advances only if its dev log-loss gain > 0, dev blend c > 0 and n >= 100. Held-out is scored once, for every cell (exhibit) and, as the confirmatory
+   family, for the survivors (Holm).
+3. `gated_run.run_held` refuses to run without an unedited `frozen.json` made from the same records file and the same season split, and refuses a second look
+   unless `allow_rescore` is passed (the report then says "RE-SCORED").
+4. Chronological splits only (`split_by_season` rejects overlap). Commit the protocol before computing results, and say what you had already seen.
+
+## Multiplicity
+Holm over the dev survivors, plus a max-statistic sign-flip over EVERY cell tried (the honest penalty for the forks): one random sign per game day shared across cells
+(overlapping gates stay dependent), date-clustered z recomputed per flip, 4,000 flips; a cell's adjusted p is the share of flips whose maximum z reaches its observed z.
+Null: paired log-loss differences are symmetric about 0 within a day. The family is one sport's cells (each sport is siloed).
+
+## Per-cell report
+Coverage; paired log loss vs the close with 95% CI (positive = model better); blend c with the market coefficient fixed at 1 (identified on spread / total where `p_mkt` is
+about 0.5) and robust z; minimum detectable effect (one-sided 5%, 80% power) and games needed to reach a break-even-sized gain (0.001 nats, about a 4.5% vig); edge-tercile
+monotonicity inside the gate; flat-stake ROI of the model's side at the close (median) and best price with clustered 95% CI; the no-model both-sides control.
+Verdict rule: YES = a survivor is confirmed (Holm p < .05, c z > 1.645, ROI at close > 0); NO = nothing confirmed and every cell's 95% upper bound on the gain is below
+0.001 nats; INCONCLUSIVE otherwise.
+
+## Leakage garble test (`garble.py`)
+For a cut-off day T, scramble every post-kickoff field of every game on or after T (final scores, box / play-by-play statistics; never ids, dates, teams or lines), re-run the
+replay, and require the predictions for every game on or before T to be identical. A power check requires predictions after T to change. `garble_columns` permutes only
+non-null cells: moving a missing score onto a game made a replay skip it and masqueraded as a leak on the first real NFL run. Each sport's adapter supplies the replay and
+the list of columns to scramble, and should include an injected-leak test (an oracle reading the game's own result) to show the test has power.
```

#### mlb_core/eval/garble.py (+54/-0)

```diff
diff --git a/mlb_core/eval/garble.py b/mlb_core/eval/garble.py
new file mode 100644
index 0000000..fbfb016
--- /dev/null
+++ b/mlb_core/eval/garble.py
@@ -0,0 +1,54 @@
+"""Leakage 'garble' test for walk-forward replay loops.
+
+A replay is leak-free only if the prediction for a game does not depend on anything that happens at or after its kickoff. The
+test: take a cut-off day T, SCRAMBLE every post-kickoff field (final scores, box / play-by-play statistics) of every game on or
+after T -- including the games that are being predicted -- re-run the replay, and require the predictions for every game on or
+before T to be bit-for-bit identical. A POWER check requires predictions AFTER T to change (otherwise the scramble did nothing and
+the test proves nothing). Identifier / pre-game columns (ids, dates, teams, closing lines) are never touched.
+"""
+from __future__ import annotations
+
+from typing import Iterable, Sequence
+
+import numpy as np
+import pandas as pd
+
+
+def garble_columns(df: pd.DataFrame, cols: Iterable[str], mask: Sequence[bool], seed: int = 0) -> pd.DataFrame:
+    """Permute each listed column's values among the masked rows (independently per column, so row-level structure -- e.g. a
+    score matching its own play -- is destroyed while marginal distributions survive). Unmasked rows are untouched. MISSING values
+    stay where they are (only non-null cells are permuted): a replay legitimately skips games with no final score, so moving a NaN
+    onto a game would drop that game from the replay and masquerade as a leak (it did, on the first real-data NFL run)."""
+    out = df.copy()
+    base = np.asarray(mask, dtype=bool)
+    rng = np.random.default_rng(seed)
+    for c in cols:
+        if c not in out.columns:
+            continue
+        idx = np.flatnonzero(base & out[c].notna().to_numpy())
+        if len(idx) < 2:
+            continue
+        vals = out[c].to_numpy(copy=True)
+        vals[idx] = vals[rng.permutation(idx)]
+        out[c] = vals
+    return out
+
+
+def prediction_diff(a: pd.DataFrame, b: pd.DataFrame, key: str, cols: Sequence[str], date_col: str, upto: str,
+                    after: bool = False) -> pd.DataFrame:
+    """Rows (by `key`) whose any `cols` value differs between the two runs, restricted to games with date <= upto (or > upto when
+    after=True, used by the power check). NaN == NaN. Games present in only one run count as differences."""
+    m = a.merge(b, on=key, how="outer", suffixes=("_a", "_b"), indicator=True)
+    dates = m[f"{date_col}_a"].fillna(m[f"{date_col}_b"]).astype(str)
+    m = m[(dates > upto) if after else (dates <= upto)]
+    bad = m["_merge"] != "both"
+    for c in cols:
+        x, y = m[f"{c}_a"].astype(float), m[f"{c}_b"].astype(float)
+        bad = bad | ~((x == y) | (x.isna() & y.isna()))
+    return m[bad]
+
+
+def summarize(before: pd.DataFrame, after: pd.DataFrame, n_checked: int) -> dict:
+    """One cut-off: leak = any pre-cutoff prediction changed; power_ok = some post-cutoff prediction changed."""
+    return {"n_checked_before": int(n_checked), "leak": len(before) > 0, "n_changed_before": int(len(before)),
+            "power_ok": len(after) > 0, "n_changed_after": int(len(after))}
```

#### mlb_core/eval/gated_run.py (+114/-0)

```diff
diff --git a/mlb_core/eval/gated_run.py b/mlb_core/eval/gated_run.py
new file mode 100644
index 0000000..2d7b644
--- /dev/null
+++ b/mlb_core/eval/gated_run.py
@@ -0,0 +1,114 @@
+"""Two-stage driver for the confidence-gated evaluation (protocol in mlb_core.eval.gating), ONE model / sport at a time.
+
+A sport adapter builds a `GatedSource` (event frames, the records file they came from, its season split and its PHASE minimum) and calls:
+
+    run_dev(source, out_dir)    reads the DEV seasons only, freezes thresholds from features, screens every gate, writes
+                                out_dir/frozen.json, dev_results.json, dev_report.md
+    run_held(source, out_dir)   refuses to run unless frozen.json exists and is unedited and the records file is the one the
+                                thresholds were frozen on; scores the held-out seasons with exactly those thresholds and survivors;
+                                writes held_results.json, held_report.md and held_scored.lock. A second run is refused unless
+                                allow_rescore=True (and the report says so): re-scoring the held-out split after looking at it is how
+                                a forking-paths result gets manufactured.
+
+Nothing here imports a sport package; the family of cells (and so the max-T penalty) is the one source's own cells.
+UNVALIDATED research tool.
+"""
+from __future__ import annotations
+
+import hashlib
+import json
+import os
+import time
+from dataclasses import dataclass
+from typing import Callable, Dict, List, Tuple
+
+import pandas as pd
+
+from mlb_core.eval import gating as G
+
+
+@dataclass
+class GatedSource:
+    label: str                                         # names the cells, e.g. "nfl"; never interpreted
+    events_fn: Callable[[], Dict[str, pd.DataFrame]]   # market -> event frame with a `season` column (see gating.py)
+    records_path: str                                  # file the events were built from (its hash is frozen)
+    dev_seasons: List[int]
+    held_seasons: List[int]
+    phase_min: float
+
+
+def _strip(res: Dict[Tuple[str, str, str], dict]) -> Dict[str, dict]:
+    return {"|".join(k): {a: b for a, b in v.items() if a != "diffs"} for k, v in res.items()}
+
+
+def _sha(obj) -> str:
+    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]
+
+
+def _file_sha(path: str) -> str:
+    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
+
+
+def _jsonable(o):
+    import numpy as np
+    if isinstance(o, (np.floating, np.integer)):
+        return o.item()
+    if isinstance(o, np.bool_):
+        return bool(o)
+    raise TypeError(type(o))
+
+
+def run_dev(src: GatedSource, out_dir: str) -> Dict[str, object]:
+    dev, _held_unused = G.split_by_season(src.events_fn(), src.dev_seasons, src.held_seasons)
+    th = G.freeze_thresholds(src.label, dev, src.phase_min)           # features only
+    dev_res = G.run_split(src.label, dev, th)
+    surv = G.screen_dev(dev_res)
+    frozen: Dict[str, object] = {
+        "spec_version": G.SPEC_VERSION, "label": src.label, "dev_seasons": src.dev_seasons, "held_seasons": src.held_seasons,
+        "thresholds": th, "survivors": ["|".join(k) for k in surv], "dev_cells_tried": len(G.tried(dev_res)),
+        "dev_cells_not_applicable": ["|".join(k) for k, v in dev_res.items() if v.get("not_applicable")],
+        "inputs_sha": _file_sha(src.records_path)}
+    frozen["frozen_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
+    frozen["frozen_sha"] = _sha({k: v for k, v in frozen.items() if k != "frozen_at"})
+    os.makedirs(out_dir, exist_ok=True)
+    json.dump(frozen, open(os.path.join(out_dir, "frozen.json"), "w"), indent=1, default=_jsonable)
+    json.dump(_strip(dev_res), open(os.path.join(out_dir, "dev_results.json"), "w"), indent=1, default=_jsonable)
+    lines = [f"# DEV split ({G.SPEC_VERSION}, {src.label})", "",
+             f"gate cells tried on dev: {frozen['dev_cells_tried']}; survivors (dev gain > 0, c > 0, n >= {G.MIN_N_SCREEN}): "
+             f"{len(surv)}", "", G.render_table(src.label, dev_res), ""]
+    open(os.path.join(out_dir, "dev_report.md"), "w").write("\n".join(lines) + "\n")
+    print("\n".join(lines))
+    return frozen
+
+
+def run_held(src: GatedSource, out_dir: str, allow_rescore: bool = False, B: int = 4000) -> Dict[str, object]:
+    fz_path = os.path.join(out_dir, "frozen.json")
+    if not os.path.exists(fz_path):
+        raise SystemExit("frozen.json missing: run the dev stage first (thresholds must be frozen before held-out is scored)")
+    frozen = json.load(open(fz_path))
+    lock = os.path.join(out_dir, "held_scored.lock")
+    if os.path.exists(lock) and not allow_rescore:
+        raise SystemExit(f"held-out split already scored ({open(lock).read().strip()}); pass allow_rescore to repeat (it is flagged)")
+    check = {k: v for k, v in frozen.items() if k not in ("frozen_at", "frozen_sha")}
+    if _sha(check) != frozen["frozen_sha"]:
+        raise SystemExit("frozen.json was edited after freezing")
+    if _file_sha(src.records_path) != frozen["inputs_sha"]:
+        raise SystemExit("records file differs from the one the thresholds were frozen on")
+    if src.label != frozen["label"] or list(src.dev_seasons) != list(frozen["dev_seasons"]) \
+            or list(src.held_seasons) != list(frozen["held_seasons"]):
+        raise SystemExit("label / season split differs from the frozen one")
+    _dev_unused, held = G.split_by_season(src.events_fn(), src.dev_seasons, src.held_seasons)
+    held_res = G.run_split(src.label, held, frozen["thresholds"])
+    surv = [tuple(s.split("|")) for s in frozen["survivors"]]
+    conf = G.confirm(held_res, surv, B=B)
+    v = G.verdict(conf, held_res)
+    open(lock, "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + (" (re-score)" if allow_rescore else ""))
+    json.dump({"verdict": v, "label": src.label, "n_family": conf["n_family"], "n_survivors": conf["n_survivors"],
+               "any_strict": conf["any_strict"], "cells": {"|".join(k): c for k, c in conf["cells"].items()},
+               "results": _strip(held_res)}, open(os.path.join(out_dir, "held_results.json"), "w"), indent=1, default=_jsonable)
+    lines = [f"# HELD-OUT split ({G.SPEC_VERSION}, {src.label})" + (" -- RE-SCORED, not a clean single look" if allow_rescore else ""),
+             "", f"verdict: {v}; family of gate cells tried: {conf['n_family']}; dev survivors: {conf['n_survivors']}; "
+             f"any max-T-adjusted p < .05 over the family: {conf['any_strict']}", "", G.render_table(src.label, held_res, conf), ""]
+    open(os.path.join(out_dir, "held_report.md"), "w").write("\n".join(lines) + "\n")
+    print("\n".join(lines))
+    return {"verdict": v, "conf": conf}
```

#### mlb_core/eval/gating.py (+357/-0)

```diff
diff --git a/mlb_core/eval/gating.py b/mlb_core/eval/gating.py
new file mode 100644
index 0000000..405a213
--- /dev/null
+++ b/mlb_core/eval/gating.py
@@ -0,0 +1,357 @@
+"""Confidence-gated scoring of a probability model against the closing line: "does the model beat the market WHEN it is confident?"
+
+Sport-agnostic: nothing here imports a sport package. A sport's adapter supplies event frames (see below) and its own PHASE minimum;
+the label strings ("nfl", "nba", ...) only name cells and are never interpreted.
+
+This is a garden of forking paths, so the protocol is fixed in code BEFORE any outcome is looked at (PRE-REGISTRATION):
+
+  1. Gates are the small closed family in GATES below; every gate has exactly ONE threshold.
+       EDGE   |p_model - p_mkt| >= the DEV 75th percentile of that statistic (per market)
+       SD     Kalman rating uncertainty (c_sd) <= the DEV 33rd percentile (per market)
+       AGREE  the Kalman-only margin/total, the feature-side margin/total and the blended prediction are all on the same side of
+              the market line AND that side is the side the model bets (not applicable where the model has one variant)
+       PHASE  games already played this season >= phase_min  (a constant the sport adapter fixes up front, not fitted)
+       DQ     no dropped box-score game in either team's last 10  (declared degenerate when it removes < 2% of games)
+       COMBO  EDGE & AGREE & PHASE (AGREE omitted where not applicable)
+  2. Thresholds come from freeze_thresholds(), which reads DEV-split FEATURES only (never y) and returns a JSON-able dict that
+     is frozen before the held-out split is scored. Seasons: chronological, earlier = DEV, later = HELD-OUT.
+  3. Screen on DEV: a cell advances only if its DEV paired log-loss gain > 0, DEV blend c > 0 and n >= MIN_N_SCREEN. The held-out
+     split is then scored ONCE, for every cell (an exhibit) and, as the confirmatory family, for the survivors only.
+  4. Multiplicity: Holm over the confirmatory family; AND a Westfall-Young style max-statistic sign-flip over the WHOLE family of
+     gates tried (date-clustered, so overlapping gates are handled), which is the honest penalty for every fork.
+
+Event frame = mlb_core.eval.market_scoring's (date, p_model, p_mkt, y, dec_*) plus the confidence inputs, all pre-game:
+    c_kal c_feat c_mu   Kalman-only / feature-side / blended expected margin (ML, spread) or total, on the line's scale
+    c_line              the market's line on that scale (home margin the market implies, or the total line)
+    c_sd                Kalman rating sd of that quantity     c_phase  games played this season     c_dq  1 = hole in recent data
+UNVALIDATED research tool: nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import math
+from typing import Dict, Iterable, List, Optional, Sequence, Tuple
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.eval import market_scoring as ms
+
+SPEC_VERSION = "gates-v1-2026-11-05"
+GATES = ("EDGE", "SD", "AGREE", "PHASE", "DQ", "COMBO")
+EDGE_Q = 0.75            # EDGE: keep the top quartile of dev |edge|
+SD_Q = 1.0 / 3.0         # SD: keep the lowest tercile of dev Kalman sd
+DQ_DEGENERATE = 0.98     # a gate that keeps more than this share of games is not a gate
+MIN_N_SCREEN = 100       # dev cells smaller than this do not advance
+SESOI = 0.001            # nats / game: the paired log-loss gain that is roughly break-even against a ~4.5% two-way vig
+Z_ONE_SIDED_05, Z_POWER_80 = 1.6449, 0.8416
+EPS = 1e-6
+
+
+# ---------------------------------------------------------------------------------------------------- features
+def derive_conf(df: pd.DataFrame) -> pd.DataFrame:
+    """Add edge and the agreement flag (1 / 0 / NaN where not applicable) from the c_* inputs. No outcomes are used."""
+    d = df.copy()
+    d["edge"] = (d["p_model"] - d["p_mkt"]).abs()
+    bet = np.sign(d["p_model"] - d["p_mkt"])
+    s_mu = np.sign(d["c_mu"] - d["c_line"])
+    s_k = np.sign(d["c_kal"] - d["c_line"])
+    s_f = np.sign(d["c_feat"] - d["c_line"])
+    ok = d[["c_mu", "c_line", "c_kal", "c_feat"]].notna().all(axis=1) & (bet != 0)
+    d["agree"] = np.where(ok, ((s_mu == bet) & (s_k == bet) & (s_f == bet)).astype(float), np.nan)
+    return d
+
+
+def freeze_thresholds(label: str, dev: Dict[str, pd.DataFrame], phase_min: float) -> Dict[str, object]:
+    """Thresholds from DEV FEATURES ONLY (the y column is never read here; a test pins that)."""
+    per: Dict[str, dict] = {}
+    for market, df in dev.items():
+        d = derive_conf(df)
+        per[market] = {
+            "n_dev": int(len(d)),
+            "edge_min": float(d["edge"].quantile(EDGE_Q)),
+            "sd_max": float(d["c_sd"].quantile(SD_Q)) if d["c_sd"].notna().any() else None,
+            "agree_applicable": bool(d["agree"].notna().mean() > 0.5),
+            "dq_share_flagged": float(d["c_dq"].mean()) if d["c_dq"].notna().any() else None,
+        }
+    return {"version": SPEC_VERSION, "label": label, "phase_min": phase_min, "edge_q": EDGE_Q, "sd_q": SD_Q,
+            "markets": per}
+
+
+def gate_masks(df: pd.DataFrame, th: Dict[str, object], market: str) -> Dict[str, Optional[pd.Series]]:
+    """Boolean mask per gate for one market; None = gate not applicable / degenerate on this market (not tried)."""
+    d = derive_conf(df)
+    m = th["markets"][market]
+    out: Dict[str, Optional[pd.Series]] = {}
+    out["EDGE"] = d["edge"] >= m["edge_min"]
+    out["SD"] = (d["c_sd"] <= m["sd_max"]) if m["sd_max"] is not None else None
+    out["AGREE"] = (d["agree"] == 1.0) if m["agree_applicable"] else None
+    out["PHASE"] = d["c_phase"] >= th["phase_min"]
+    dq_ok = m["dq_share_flagged"] is not None and (1.0 - m["dq_share_flagged"]) < DQ_DEGENERATE
+    out["DQ"] = (d["c_dq"] == 0.0) if dq_ok else None
+    combo = out["EDGE"] & out["PHASE"]
+    if out["AGREE"] is not None:
+        combo = combo & out["AGREE"]
+    out["COMBO"] = combo
+    return out
+
+
+# ---------------------------------------------------------------------------------------------------- statistics
+def normal_sf(z: float) -> float:
+    return 0.5 * math.erfc(z / math.sqrt(2.0)) if np.isfinite(z) else float("nan")
+
+
+def mde(se: float) -> float:
+    """Minimum detectable true mean (one-sided alpha 0.05, power 80%) for an estimator with standard error se."""
+    return (Z_ONE_SIDED_05 + Z_POWER_80) * se
+
+
+def n_needed(n: int, se: float, target: float) -> float:
+    """Games needed (same coverage) for the MDE to fall to `target`, assuming se ~ 1/sqrt(n)."""
+    return float(n * (mde(se) / target) ** 2) if target > 0 and np.isfinite(se) else float("nan")
+
+
+def blend_c_offset(df: pd.DataFrame, iters: int = 50) -> Dict[str, float]:
+    """Logistic fit  y ~ logit(p_mkt) + c * (logit(p_model) - logit(p_mkt))  with the market coefficient FIXED at 1 (offset), so c is
+    identified in every market including spread / total where p_mkt ~ 0.5. c > 0: the model adds information; c < 0: noise.
+    Date-clustered robust SE."""
+    lm = ms._logit(df["p_model"])
+    lk = ms._logit(df["p_mkt"])
+    x = lm - lk
+    y = df["y"].to_numpy(dtype=float)
+    c = 0.0
+    for _ in range(iters):
+        p = 1 / (1 + np.exp(-(lk + c * x)))
+        w = np.clip(p * (1 - p), 1e-9, None)
+        h = float((w * x * x).sum())
+        if h <= 0:
+            return {"c": float("nan"), "se_c": float("nan"), "z_c": float("nan"), "n": int(len(y))}
+        step = float((x * (y - p)).sum() / h)
+        c += step
+        if abs(step) < 1e-9:
+            break
+    p = 1 / (1 + np.exp(-(lk + c * x)))
+    w = np.clip(p * (1 - p), 1e-9, None)
+    h = float((w * x * x).sum())
+    sc = pd.Series(x * (y - p)).groupby(np.asarray(df["date"])).sum().to_numpy()
+    g = len(sc)
+    var = float((sc ** 2).sum()) * (g / (g - 1) if g > 1 else 1.0) / (h * h)
+    se = math.sqrt(max(var, 0.0))
+    return {"c": float(c), "se_c": se, "z_c": float(c / se) if se > 0 else float("nan"), "n": int(len(y))}
+
+
+def model_roi(df: pd.DataFrame) -> Dict[str, float]:
+    """Flat 1u on the side the model prefers over the market: ROI at the median (close) and best available price, with
+    date-clustered SE and 95% CI, plus the both-sides no-model control at the same prices."""
+    d = ms._side_frame(df)
+    out: Dict[str, float] = {}
+    for kind in ("med", "best"):
+        col = f"dec_{kind}"
+        if col in d and d[col].notna().any():
+            r = ms.clustered_mean(d["win"] * d[col] - 1.0, d["date"])
+            out[f"roi_{kind}"], out[f"roi_{kind}_se"] = r["mean"], r["se"]
+            out[f"roi_{kind}_lo"], out[f"roi_{kind}_hi"] = r["mean"] - 1.96 * r["se"], r["mean"] + 1.96 * r["se"]
+    ctl = ms.line_shop_control(df)
+    for k in ("roi_med", "roi_best", "shopping_worth"):
+        if k in ctl:
+            out[f"ctl_{k}"] = ctl[k]
+    return out
+
+
+def evaluate_cell(sub: pd.DataFrame, n_all: int) -> Dict[str, object]:
+    """Everything the protocol asks for on one (label, market, gate) subset."""
+    n = len(sub)
+    out: Dict[str, object] = {"n": int(n), "coverage": float(n / n_all) if n_all else float("nan"),
+                              "dates": int(sub["date"].nunique()) if n else 0}
+    if n < 10:
+        out["too_small"] = True
+        return out
+    ll = ms.paired_logloss(sub)
+    out.update({"gain": ll["mean"], "gain_se": ll["se"], "gain_z": ll["z"], "gain_lo": ll["mean"] - 1.96 * ll["se"],
+                "gain_hi": ll["mean"] + 1.96 * ll["se"], "p_one_sided": normal_sf(ll["z"]),
+                "ll_model": ll["ll_model"], "ll_market": ll["ll_market"], "mde80": mde(ll["se"]),
+                "n_for_sesoi": n_needed(n, ll["se"], SESOI)})
+    try:
+        b = blend_c_offset(sub)
+        out.update({"c": b["c"], "c_se": b["se_c"], "c_z": b["z_c"]})
+    except Exception:   # noqa: BLE001 - a degenerate subset must not kill the report
+        out.update({"c": float("nan"), "c_se": float("nan"), "c_z": float("nan")})
+    out.update(model_roi(sub))
+    if "roi_med_se" in out:
+        out["roi_mde80"] = mde(out["roi_med_se"])
+    # edge-bucket monotonicity inside the subset, buckets = subset edge terciles (fixed cut points would leave empty bins)
+    e = (sub["p_model"] - sub["p_mkt"]).abs()
+    cuts = sorted(set(float(x) for x in e.quantile([1 / 3, 2 / 3]).to_numpy()))
+    edges = [0.0] + [c for c in cuts if c > 0] + [1.0]
+    if len(edges) >= 4 and n >= 90:
+        eb = ms.edge_buckets(sub, edges)
+        out["mono_gap_rho"] = eb["monotonic"].get("gap_spearman", float("nan"))
+        out["mono_roi_rho"] = eb["monotonic"].get("roi_med_spearman", float("nan"))
+        out["buckets"] = [{k: (float(v) if not isinstance(v, str) else v) for k, v in r.items()}
+                          for r in eb["table"].to_dict("records")]
+    return out
+
+
+def cell_diffs(sub: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
+    """(dates, d_i = ll_market - ll_model) for the sign-flip family."""
+    d = ms._ll(sub["p_mkt"], sub["y"]) - ms._ll(sub["p_model"], sub["y"])
+    return np.asarray(sub["date"]).astype(str), np.asarray(d, dtype=float)
+
+
+# ---------------------------------------------------------------------------------------------------- multiplicity
+def holm(pvals: Dict[object, float]) -> Dict[object, float]:
+    """Holm step-down adjusted p-values."""
+    items = sorted(((p, k) for k, p in pvals.items() if np.isfinite(p)), key=lambda t: t[0])
+    m = len(items)
+    adj: Dict[object, float] = {k: float("nan") for k in pvals}
+    run = 0.0
+    for i, (p, k) in enumerate(items):
+        run = max(run, min(1.0, (m - i) * p))
+        adj[k] = run
+    return adj
+
+
+def maxt_signflip(cells: Dict[object, Tuple[np.ndarray, np.ndarray]], B: int = 4000, seed: int = 20261105
+                  ) -> Dict[object, Dict[str, float]]:
+    """Max-statistic sign-flip over the whole family. One random +-1 per game DAY is shared by every cell (so cells that overlap in
+    games stay dependent); each cell's date-clustered z is recomputed on the flipped data; the adjusted p-value of a cell is the share
+    of flips whose MAXIMUM z over all cells reaches its observed z. Null: paired differences are symmetric about 0 within a day."""
+    days = sorted({str(x) for dates, _ in cells.values() for x in dates})
+    pos = {d: i for i, d in enumerate(days)}
+    rng = np.random.default_rng(seed)
+    eps = rng.choice(np.array([-1.0, 1.0]), size=(B, len(days)))
+    zobs: Dict[object, float] = {}
+    zflip: Dict[object, np.ndarray] = {}
+    for key, (dates, d) in cells.items():
+        n = len(d)
+        if n < 10:
+            continue
+        idx = np.array([pos[str(x)] for x in dates])
+        s = np.bincount(idx, weights=d, minlength=len(days))
+        cnt = np.bincount(idx, minlength=len(days)).astype(float)
+        present = cnt > 0
+        g = int(present.sum())
+        if g < 2:
+            continue
+        corr = g / (g - 1)
+
+        def zstat(sv: np.ndarray) -> np.ndarray:        # sv: (R, D) cluster sums
+            m = sv.sum(axis=1) / n
+            r = (sv - cnt[None, :] * m[:, None])[:, present]
+            se = np.sqrt(corr * (r ** 2).sum(axis=1)) / n
+            return np.where(se > 0, m / np.where(se > 0, se, 1.0), np.nan)
+
+        zobs[key] = float(zstat(s[None, :])[0])
+        zflip[key] = zstat(eps * s[None, :])
+    if not zflip:
+        return {}
+    mat = np.vstack(list(zflip.values()))
+    mx = np.nanmax(mat, axis=0)
+    out = {}
+    for key, z in zobs.items():
+        out[key] = {"z": z, "p_maxt": float((1 + (mx >= z).sum()) / (B + 1)),
+                    "p_single_flip": float((1 + (zflip[key] >= z).sum()) / (B + 1))}
+    return out
+
+
+# ---------------------------------------------------------------------------------------------------- the protocol
+def split_by_season(events: Dict[str, pd.DataFrame], dev_seasons: Iterable[int], held_seasons: Iterable[int]
+                    ) -> Tuple[Dict[str, pd.DataFrame], Dict[str, pd.DataFrame]]:
+    dev_s, held_s = set(dev_seasons), set(held_seasons)
+    if dev_s & held_s or (dev_s and held_s and max(dev_s) >= min(held_s)):
+        raise ValueError("dev seasons must all precede held-out seasons")
+    dev = {k: v[v["season"].isin(dev_s)].reset_index(drop=True) for k, v in events.items()}
+    held = {k: v[v["season"].isin(held_s)].reset_index(drop=True) for k, v in events.items()}
+    return dev, held
+
+
+def run_split(label: str, events: Dict[str, pd.DataFrame], th: Dict[str, object]) -> Dict[Tuple[str, str, str], dict]:
+    """Evaluate the ungated baseline and every applicable gate on every market of one split. Key = (label, market, gate)."""
+    res: Dict[Tuple[str, str, str], dict] = {}
+    for market, df in events.items():
+        if len(df) == 0:
+            continue
+        d = derive_conf(df).reset_index(drop=True)
+        masks = gate_masks(d, th, market)
+        res[(label, market, "NONE")] = dict(evaluate_cell(d, len(d)), diffs=cell_diffs(d))
+        for g in GATES:
+            m = masks[g]
+            if m is None:
+                res[(label, market, g)] = {"n": 0, "not_applicable": True}
+                continue
+            sub = d[m.fillna(False).to_numpy()]
+            res[(label, market, g)] = dict(evaluate_cell(sub, len(d)), diffs=cell_diffs(sub))
+    return res
+
+
+def tried(res: Dict[Tuple[str, str, str], dict]) -> List[Tuple[str, str, str]]:
+    return [k for k, v in res.items() if k[2] != "NONE" and not v.get("not_applicable")]
+
+
+def screen_dev(dev_res: Dict[Tuple[str, str, str], dict]) -> List[Tuple[str, str, str]]:
+    """Pre-registered advancement rule."""
+    out = []
+    for k in tried(dev_res):
+        v = dev_res[k]
+        if v.get("n", 0) >= MIN_N_SCREEN and v.get("gain", -1) > 0 and v.get("c", -1) > 0:
+            out.append(k)
+    return out
+
+
+def confirm(held_res: Dict[Tuple[str, str, str], dict], survivors: Sequence[Tuple[str, str, str]], B: int = 4000) -> Dict[str, object]:
+    """Held-out verdict objects: Holm over the survivors, max-statistic sign-flip over every gate tried, per-cell pass flags."""
+    fam = tried(held_res)
+    p_hold = holm({k: held_res[k].get("p_one_sided", float("nan")) for k in survivors})
+    mt = maxt_signflip({k: held_res[k]["diffs"] for k in fam if "diffs" in held_res[k]}, B=B)
+    rows = {}
+    for k in fam:
+        v = held_res[k]
+        r = {"survivor": k in survivors, "p_holm_confirm": p_hold.get(k, float("nan")),
+             "p_maxt_all": mt.get(k, {}).get("p_maxt", float("nan"))}
+        r["confirmed"] = bool(r["survivor"] and r["p_holm_confirm"] < 0.05 and v.get("c_z", -9) > Z_ONE_SIDED_05
+                              and v.get("roi_med", -1) > 0)
+        r["strict"] = bool(r["p_maxt_all"] < 0.05)
+        rows[k] = r
+    return {"n_family": len(fam), "n_survivors": len(survivors), "cells": rows,
+            "any_confirmed": any(r["confirmed"] for r in rows.values()), "any_strict": any(r["strict"] for r in rows.values())}
+
+
+def verdict(conf: Dict[str, object], held_res: Dict[Tuple[str, str, str], dict]) -> str:
+    """YES = a pre-registered survivor is confirmed on held-out (Holm p < .05, blend c z > 1.645, ROI at close > 0).
+    NO = nothing confirmed AND every tried gate's 95% CI upper bound is below SESOI (we can reject a break-even-sized effect).
+    INCONCLUSIVE = nothing confirmed but some tried gate cannot rule a break-even-sized effect out."""
+    if conf["any_confirmed"]:
+        return "YES"
+    for k in tried(held_res):
+        hi = held_res[k].get("gain_hi")
+        if hi is None or not np.isfinite(hi) or hi >= SESOI:
+            return "INCONCLUSIVE"
+    return "NO"
+
+
+# ---------------------------------------------------------------------------------------------------- rendering
+def _f(x, spec="+.4f"):
+    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else format(x, spec)
+
+
+def render_table(label: str, res: Dict[Tuple[str, str, str], dict], conf: Optional[Dict[str, object]] = None) -> str:
+    cols = ["market", "gate", "n", "cover", "LL gain", "95% CI", "z", "MDE80", "c (z)", "ROI close [95% CI]",
+            "ROI best", "ctl best", "gap rho"]
+    if conf:
+        cols += ["p maxT", "p Holm"]
+    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
+    for (s, market, gate), v in res.items():
+        if s != label:
+            continue
+        if v.get("not_applicable"):
+            out.append(f"| {market} | {gate} | - | not applicable / degenerate |" + " |" * (len(cols) - 4))
+            continue
+        row = [market, gate, str(v["n"]), _f(v.get("coverage"), ".0%"), _f(v.get("gain")),
+               f"[{_f(v.get('gain_lo'))}, {_f(v.get('gain_hi'))}]", _f(v.get("gain_z"), "+.2f"), _f(v.get("mde80"), ".4f"),
+               f"{_f(v.get('c'), '+.2f')} ({_f(v.get('c_z'), '+.1f')})",
+               f"{_f(v.get('roi_med'), '+.1%')} [{_f(v.get('roi_med_lo'), '+.1%')}, {_f(v.get('roi_med_hi'), '+.1%')}]",
+               _f(v.get("roi_best"), "+.1%"), _f(v.get("ctl_roi_best"), "+.1%"), _f(v.get("mono_gap_rho"), "+.2f")]
+        if conf:
+            c = conf["cells"].get((s, market, gate))
+            row += [_f(c["p_maxt_all"], ".3f") if c else "-", _f(c["p_holm_confirm"], ".3f") if c and c["survivor"] else "-"]
+        out.append("| " + " | ".join(row) + " |")
+    return "\n".join(out)
```

#### tests/test_gating_core.py (+170/-0)

```diff
diff --git a/tests/test_gating_core.py b/tests/test_gating_core.py
new file mode 100644
index 0000000..ac22f5c
--- /dev/null
+++ b/tests/test_gating_core.py
@@ -0,0 +1,170 @@
+"""Shared gated-evaluation machinery (mlb_core/eval/gating.py, gated_run.py, garble.py), offline and sport-free: planted signal / null
+behaviour, family-wise error, pre-registration guards, the two-stage driver and the garble primitives."""
+from __future__ import annotations
+
+import json
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.eval import garble as gb
+from mlb_core.eval import gated_run as gr
+from mlb_core.eval import gating as G
+
+PHASE_MIN = 6
+
+
+def _events(n=4000, days=200, informative_when_confident=False, seed=0, season=2021):
+    """Spread-like events. The market is exact, or the model knows the truth only when it deviates a lot from the market."""
+    rng = np.random.default_rng(seed)
+    p_mkt = np.clip(rng.normal(0.5, 0.08, n), 0.2, 0.8)
+    e = rng.normal(0, 0.06, n)
+    p_model = np.clip(p_mkt + e, 0.02, 0.98)
+    p_true = np.where(np.abs(e) > 0.05, p_model, p_mkt) if informative_when_confident else p_mkt
+    y = (rng.random(n) < p_true).astype(int)
+    kal = rng.normal(0, 3, n)
+    return pd.DataFrame({
+        "date": [f"{season}-{1 + (i % days) // 28:02d}-{1 + (i % days) % 28:02d}" for i in range(n)], "p_model": p_model,
+        "p_mkt": p_mkt, "y": y, "season": season, "dec_a_med": 1.909, "dec_b_med": 1.909, "dec_a_best": 1.909,
+        "dec_b_best": 1.909, "c_kal": kal, "c_feat": kal + rng.normal(0, 3, n), "c_mu": kal, "c_line": 0.0,
+        "c_sd": rng.uniform(3, 6, n), "c_phase": rng.integers(1, 18, n), "c_dq": 0.0})
+
+
+def test_planted_signal_is_found_by_the_edge_gate_and_survives_the_family_correction():
+    ev = {"spread": _events(informative_when_confident=True, seed=1)}
+    th = G.freeze_thresholds("x", ev, PHASE_MIN)
+    res = G.run_split("x", ev, th)
+    edge, none = res[("x", "spread", "EDGE")], res[("x", "spread", "NONE")]
+    assert edge["gain"] > 0 and edge["gain_z"] > 2.5 and edge["c"] > 0 and edge["c_z"] > 2.5
+    assert edge["gain"] > none["gain"]                       # the gate rescues a signal the ungated book hides
+    conf = G.confirm(res, G.screen_dev(res), B=500)
+    assert conf["cells"][("x", "spread", "EDGE")]["p_maxt_all"] < 0.05 and conf["any_strict"]
+
+
+def test_market_exact_world_has_no_gate_that_wins():
+    ev = {"spread": _events(seed=2)}
+    res = G.run_split("x", ev, G.freeze_thresholds("x", ev, PHASE_MIN))
+    conf = G.confirm(res, G.screen_dev(res), B=500)
+    assert not conf["any_strict"] and not conf["any_confirmed"]
+    assert all(res[k]["gain"] < 0 for k in G.tried(res) if res[k].get("gain") is not None and res[k]["n"] > 500)
+    assert G.verdict(conf, res) in ("NO", "INCONCLUSIVE")
+
+
+def test_family_wise_error_under_the_null_is_controlled():
+    hits = 0
+    for s in range(30):
+        ev = {"spread": _events(n=900, days=90, seed=100 + s)}
+        res = G.run_split("x", ev, G.freeze_thresholds("x", ev, PHASE_MIN))
+        hits += G.confirm(res, [], B=300)["any_strict"]
+    assert hits <= 5            # nominal 5% of 30 = 1.5; allow Monte-Carlo slack
+
+
+def test_thresholds_never_read_outcomes():
+    ev = {"spread": _events(seed=3)}
+    th1 = G.freeze_thresholds("x", ev, PHASE_MIN)
+    assert G.freeze_thresholds("x", {"spread": ev["spread"].assign(y=1 - ev["spread"]["y"])}, PHASE_MIN) == th1
+    assert G.freeze_thresholds("x", {"spread": ev["spread"].drop(columns=["y"])}, PHASE_MIN) == th1
+
+
+def test_gate_masks_and_degenerate_dq_gate():
+    ev = {"m": _events(seed=4)}
+    th = G.freeze_thresholds("x", ev, PHASE_MIN)
+    mk = G.gate_masks(ev["m"], th, "m")
+    cov = {k: float(v.mean()) for k, v in mk.items() if v is not None}
+    assert abs(cov["EDGE"] - 0.25) < 0.02 and abs(cov["SD"] - 1 / 3) < 0.02
+    assert mk["DQ"] is None                                  # c_dq all 0 -> removes no games -> degenerate, not tried
+    assert (G.derive_conf(ev["m"])["agree"].dropna().isin([0.0, 1.0])).all()
+    nf = {"t": ev["m"].assign(c_feat=np.nan)}                # a single-variant market: AGREE is not applicable
+    assert G.gate_masks(nf["t"], G.freeze_thresholds("x", nf, PHASE_MIN), "t")["AGREE"] is None
+
+
+def test_holm_mde_and_blend_offset():
+    adj = G.holm({"a": 0.01, "b": 0.04, "c": 0.03})
+    assert adj["a"] == pytest.approx(0.03) and adj["c"] == pytest.approx(0.06) and adj["b"] == pytest.approx(0.06)
+    assert G.mde(0.01) == pytest.approx(0.02485, abs=1e-4)
+    assert G.n_needed(1000, 0.01, 0.01) == pytest.approx(1000 * (0.02485 / 0.01) ** 2, rel=5e-3)
+    rng = np.random.default_rng(5)
+    n = 20000
+    pm = np.clip(rng.normal(0.5, 0.1, n), 0.1, 0.9)
+    pq = np.clip(pm + rng.normal(0, 0.05, n), 0.05, 0.95)
+    y = (rng.random(n) < pq).astype(int)                     # the model IS the truth -> c = 1
+    out = G.blend_c_offset(pd.DataFrame({"p_model": pq, "p_mkt": pm, "y": y, "date": rng.integers(0, 300, n).astype(str)}))
+    assert 0.8 < out["c"] < 1.2 and out["z_c"] > 5
+
+
+def test_split_must_be_chronological():
+    ev = {"m": _events(seed=6)}
+    with pytest.raises(ValueError):
+        G.split_by_season(ev, [2022, 2023], [2023, 2024])
+    with pytest.raises(ValueError):
+        G.split_by_season(ev, [2024], [2021])
+
+
+# ---------------------------------------------------------------------------------------------------- driver
+def _source(tmp_path, label="x"):
+    rec = tmp_path / "records.csv"
+    rec.write_text("placeholder records file\n")
+    frames = [_events(n=900, days=90, seed=10 + s, season=2021 + s) for s in range(5)]
+    ev = {"m": pd.concat(frames, ignore_index=True)}
+    return gr.GatedSource(label=label, events_fn=lambda: ev, records_path=str(rec), dev_seasons=[2021, 2022, 2023],
+                          held_seasons=[2024, 2025], phase_min=PHASE_MIN)
+
+
+def test_two_stage_driver_freezes_then_scores_once(tmp_path):
+    src, out = _source(tmp_path), str(tmp_path / "o")
+    fz = gr.run_dev(src, out)
+    assert fz["spec_version"] == G.SPEC_VERSION and fz["dev_cells_tried"] > 0
+    assert json.load(open(f"{out}/frozen.json"))["frozen_sha"] == fz["frozen_sha"]
+    res = gr.run_held(src, out, B=200)
+    assert res["verdict"] in ("YES", "NO", "INCONCLUSIVE")
+    with pytest.raises(SystemExit):                          # a second look at held-out is refused
+        gr.run_held(src, out, B=200)
+    gr.run_held(src, out, allow_rescore=True, B=200)
+    assert "RE-SCORED" in open(f"{out}/held_report.md").read()
+    fz2 = json.load(open(f"{out}/frozen.json"))
+    fz2["survivors"] = ["x|m|EDGE"]                                  # tampering after the freeze is refused
+    json.dump(fz2, open(f"{out}/frozen.json", "w"))
+    with pytest.raises(SystemExit):
+        gr.run_held(src, out, allow_rescore=True, B=200)
+
+
+def test_held_refuses_without_a_freeze_or_with_other_records(tmp_path):
+    src = _source(tmp_path)
+    with pytest.raises(SystemExit):
+        gr.run_held(src, str(tmp_path / "none"))
+    out = str(tmp_path / "o")
+    gr.run_dev(src, out)
+    open(src.records_path, "w").write("a different records file\n")
+    with pytest.raises(SystemExit):
+        gr.run_held(src, out)
+
+
+def test_core_modules_do_not_import_a_sport_package():
+    import importlib
+    import sys
+    for mod in ("mlb_core.eval.gating", "mlb_core.eval.gated_run", "mlb_core.eval.garble"):
+        importlib.import_module(mod)
+    for name in ("nfl", "nba", "nhl"):
+        src = open(sys.modules["mlb_core.eval.gating"].__file__).read() + open(sys.modules["mlb_core.eval.gated_run"].__file__).read() \
+            + open(sys.modules["mlb_core.eval.garble"].__file__).read()
+        assert f"import {name}" not in src and f"from {name}" not in src and f"from {name}." not in src
+
+
+# ---------------------------------------------------------------------------------------------------- garble primitives
+def test_garble_primitives():
+    df = pd.DataFrame({"a": np.arange(10.0), "k": list("abcdefghij")})
+    g = gb.garble_columns(df, ["a"], [False] * 4 + [True] * 6, seed=1)
+    assert g["a"].iloc[:4].tolist() == [0, 1, 2, 3] and sorted(g["a"].iloc[4:]) == [4, 5, 6, 7, 8, 9]
+    assert g["a"].iloc[4:].tolist() != [4, 5, 6, 7, 8, 9] and g["k"].tolist() == df["k"].tolist()
+    nn = pd.DataFrame({"a": [1.0, np.nan, 3.0, 4.0, np.nan, 6.0]})
+    gn = gb.garble_columns(nn, ["a"], [True] * 6, seed=2)
+    assert gn["a"].isna().tolist() == nn["a"].isna().tolist()          # missing stays missing: no game is dropped by the garble
+    a = pd.DataFrame({"id": [1, 2, 3], "d": ["2024-01-01", "2024-01-02", "2024-01-03"], "x": [1.0, np.nan, 3.0]})
+    b = a.assign(x=[1.0, np.nan, 9.0])
+    assert len(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02")) == 0       # NaN == NaN, change is after the cut-off
+    assert len(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02", after=True)) == 1
+    only_a = a.iloc[:2]                                                              # a game missing from one run is a difference
+    assert len(gb.prediction_diff(a, only_a, "id", ["x"], "d", "2024-01-03")) == 1
+    s = gb.summarize(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02"), gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02", after=True), 2)
+    assert s["leak"] is False and s["power_ok"] is True
```

## PR #198: NFL gated eval: no gate beats the close (INCONCLUSIVE), replay does not leak (stacked on core)

- URL: https://github.com/lmaynor/mlb-betting/pull/198 | State: OPEN, unmerged | Branch: `feat/nfl-gated-eval` @ c733397a5 -> feat/gated-eval-core @ 547f9fc94
- Note: STACKED on PR #197 (base branch `feat/gated-eval-core`). The diff below is computed against the merge base with current `main` (4499b5b3a), so it includes PR #197's core changes as well as this PR's own commits.

### PR body

## Summary
NFL half of the split of #196. **Stacked on `feat/gated-eval-core`: that PR merges first, then retarget this one to `main`.** Until then the diff against main also shows the core PR's files; the NFL-only diff is `git diff feat/gated-eval-core...feat/nfl-gated-eval`.

- `nfl/game/gated_eval.py`: NFL adapter (`nfl_source`, CLI `python -m nfl.game.gated_eval dev|held`); dev 2021-23, held-out 2024-25, PHASE = week >= 6.
- `nfl/game/market_eval.py`: replay exports confidence inputs (`kal_*`, `feat_margin`, `kal_std_*`, `n_prior_min`) and `to_events` carries `c_*` columns (additive, tolerant of old record files); local `engine` renamed `nfl_engine`.
- `nfl/game/leak_check.py`: garble leakage test of the NFL replay.
- `tests/test_nfl_gated_eval.py`, results and doc: `docs/analysis/nfl_confidence_gated_eval_2026-11-05.md` + `.../nfl_confidence_gated_eval_2026-11-05/`; CONTEXT.md entry.

## Result (UNVALIDATED)
**INCONCLUSIVE, no evidence for any gate.** 0 of 14 cells pass the dev screen or have a positive held-out log-loss gain vs the nflverse close; max-T adjusted p min 0.991; the EDGE gate is worse than ungated in 3 of 3 markets. Gates are only 79-268 games (min detectable gain 0.037-0.15 nats), so no modest edge can be excluded; +3% ROI needs 4-11k gated games. Leakage garble test: no leak (2 cut-offs, real data); an early false alarm was the garble moving NaN scores onto games (fixed in the core PR).

## Not in this PR
Anything NBA / NHL, any serving change. The replay still passes no schedule / injury / weather inputs (same as #183).

## Deploy impact
None. Offline research; UNVALIDATED.

## Test evidence
`pytest tests/test_gating_core.py tests/test_nfl_gated_eval.py tests/test_game_market_eval.py tests/test_nfl_game_model.py` -> 56 passed, run on this branch with no NBA gated-eval files present. Held-out cell statistics are identical to the digit to the first combined run in #196.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- c733397 docs: NFL garble results re-run from the branch code (identical)
- bfd92ab feat: NFL gated eval adapter, garble leak check, NFL results and doc
- 547f9fc feat: sport-agnostic gated-eval core (gates, max-T, freeze/held driver, garble test)

### Diffstat

```
 CONTEXT.md                                         |    4 +
 docs/analysis/gated_eval_methodology_2026-11-05.md |   51 +
 .../nfl_confidence_gated_eval_2026-11-05.md        |   76 ++
 .../dev_report.md                                  |   28 +
 .../dev_results.json                               | 1208 +++++++++++++++++++
 .../frozen.json                                    |   54 +
 .../garble_results.json                            |   16 +
 .../held_report.md                                 |   28 +
 .../held_results.json                              | 1275 ++++++++++++++++++++
 .../held_scored.lock                               |    1 +
 mlb_core/eval/garble.py                            |   54 +
 mlb_core/eval/gated_run.py                         |  114 ++
 mlb_core/eval/gating.py                            |  357 ++++++
 nfl/game/gated_eval.py                             |   54 +
 nfl/game/leak_check.py                             |   66 +
 nfl/game/market_eval.py                            |   32 +-
 tests/test_gating_core.py                          |  170 +++
 tests/test_nfl_gated_eval.py                       |  139 +++
 18 files changed, 3721 insertions(+), 6 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+4/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 453acf7..72571b2 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4154,2 +4154,6 @@ separate, later effort. Full detail lives in `nba/README.md`; plan + decisions i
 
+- **Gated-eval core (2026-11-05, `mlb_core/eval/{gating,gated_run,garble}.py`, branch `feat/gated-eval-core`, infra only):** sport-agnostic machinery for "does a model beat the close when confident": 6 pre-registered gates with dev-quantile thresholds, a two-stage driver that freezes thresholds before held-out and refuses a second look, Holm + max-T sign-flip over the whole family, and a post-kickoff garble leakage test. Takes event frames / replay callables as arguments; imports no sport package. Each sport's adapter and verdict is its own PR. See docs/analysis/gated_eval_methodology_2026-11-05.md.
+
+- **NFL gated eval (2026-11-05, `nfl/game/{gated_eval,leak_check}.py` + confidence inputs in `nfl/game/market_eval.py`, branch `feat/nfl-gated-eval`, stacked on `feat/gated-eval-core`, research only):** NFL adapter for the core protocol. Result: 0 of 14 pre-registered gate cells pass the dev screen or show a positive held-out log-loss gain vs the nflverse close; the EDGE gate is worse than ungated in 3 of 3 markets; verdict INCONCLUSIVE (gates are 79-268 games; +3% ROI needs 4-11k gated games, so only a forward test can settle it). Garble leakage test: NO leak in the NFL replay (an early false alarm was the garble moving NaN scores onto games; fixed in core). The replay still passes no schedule/injury/weather inputs. See docs/analysis/nfl_confidence_gated_eval_2026-11-05.md.
+
 - **Shot charts (2026-11-03, branch `feat/edge-shot-charts`, undeployed):** `nba/shots/` turns a shot table (the supplied `NBA_2004_2025_Shots.csv`, stats.nba.com lineage, ends 2025-04-13) into per-season artifacts under `NBA/shots/`; `nba/shots/charts.py` serves them to the `/edge` inspector (made/missed map, hex map vs league with the -9/-3/0/+3/+9 breaks and an FG% / points-per-shot colour toggle, heat map, zone map, matchup map, assisted-basket map (2025-26 on), filters for last 10 / home / away / vs opponent / quarter, distance curve, quarter table, expected FG% and shot-making) beside the `Trends` tab (game log vs line with rolling means, distribution, splits, minutes fit, teammate-out, variance drivers); the inspector for NBA rows is now Trends / Shots / Prices. 2025-26 and 2026-27 shots come from ESPN play-by-play (`nba/shots/espn.py`). Licensing and source facts: `docs/solutions/integration-issues/nba-shot-chart-source-and-licensing.md`.
```

#### docs/analysis/gated_eval_methodology_2026-11-05.md (+51/-0)

```diff
diff --git a/docs/analysis/gated_eval_methodology_2026-11-05.md b/docs/analysis/gated_eval_methodology_2026-11-05.md
new file mode 100644
index 0000000..cae6d08
--- /dev/null
+++ b/docs/analysis/gated_eval_methodology_2026-11-05.md
@@ -0,0 +1,51 @@
+# Confidence-gated evaluation: shared methodology (2026-11-05)
+
+Infra only: `mlb_core/eval/gating.py`, `gated_run.py`, `garble.py`. Sport-agnostic, no sport package imported, nothing deployed, UNVALIDATED research tooling.
+Each sport's adapter, replay glue, results and verdict live in that sport's own PR / doc (`docs/analysis/nfl_confidence_gated_eval_2026-11-05.md`,
+`docs/analysis/nba_confidence_gated_eval_2026-11-05.md`). Pointer only: the pre-registered outcome of the first runs was NBA = NO, NFL = INCONCLUSIVE.
+
+## Question
+"The model does not need to beat the market on every game, only when it is confident." Legitimate and testable, and a classic garden of forking paths, so the
+protocol is fixed in code before any outcome is scored.
+
+## Event frame (what an adapter supplies)
+One row per (game, market) event: `date, p_model, p_mkt, y, season`, price columns `dec_{a,b}_{med,best}` (decimal odds of the event / its opposite at the median and best
+price), and pre-game confidence inputs `c_kal c_feat c_mu` (component and blended expected margin or total on the line's scale), `c_line` (the market line on that scale),
+`c_sd` (rating uncertainty), `c_phase` (games played this season), `c_dq` (1 = hole in recent data; NaN if the sport has no such flag). Scoring itself is
+`mlb_core.eval.market_scoring` (date-clustered paired log loss, de-vigged close).
+
+## Gates (one threshold each; thresholds are never tuned on outcomes)
+| gate | rule |
+|---|---|
+| EDGE | `abs(p_model - p_mkt)` in the top quartile of the DEV distribution, per market |
+| SD | `c_sd` in the lowest DEV tercile, per market |
+| AGREE | `c_kal`, `c_feat` and `c_mu` on the same side of `c_line` as the bet. Not applicable where `c_feat` is missing |
+| PHASE | `c_phase >= phase_min`, a constant the adapter fixes up front |
+| DQ | `c_dq == 0`; declared degenerate (not tried) when it keeps more than 98% of games |
+| COMBO | EDGE and PHASE and (AGREE where applicable) |
+
+## Pre-registration
+1. `freeze_thresholds` reads DEV-split features only (a test pins that the outcome column is never read) and returns the frozen dict.
+2. DEV screen: a cell advances only if its dev log-loss gain > 0, dev blend c > 0 and n >= 100. Held-out is scored once, for every cell (exhibit) and, as the confirmatory
+   family, for the survivors (Holm).
+3. `gated_run.run_held` refuses to run without an unedited `frozen.json` made from the same records file and the same season split, and refuses a second look
+   unless `allow_rescore` is passed (the report then says "RE-SCORED").
+4. Chronological splits only (`split_by_season` rejects overlap). Commit the protocol before computing results, and say what you had already seen.
+
+## Multiplicity
+Holm over the dev survivors, plus a max-statistic sign-flip over EVERY cell tried (the honest penalty for the forks): one random sign per game day shared across cells
+(overlapping gates stay dependent), date-clustered z recomputed per flip, 4,000 flips; a cell's adjusted p is the share of flips whose maximum z reaches its observed z.
+Null: paired log-loss differences are symmetric about 0 within a day. The family is one sport's cells (each sport is siloed).
+
+## Per-cell report
+Coverage; paired log loss vs the close with 95% CI (positive = model better); blend c with the market coefficient fixed at 1 (identified on spread / total where `p_mkt` is
+about 0.5) and robust z; minimum detectable effect (one-sided 5%, 80% power) and games needed to reach a break-even-sized gain (0.001 nats, about a 4.5% vig); edge-tercile
+monotonicity inside the gate; flat-stake ROI of the model's side at the close (median) and best price with clustered 95% CI; the no-model both-sides control.
+Verdict rule: YES = a survivor is confirmed (Holm p < .05, c z > 1.645, ROI at close > 0); NO = nothing confirmed and every cell's 95% upper bound on the gain is below
+0.001 nats; INCONCLUSIVE otherwise.
+
+## Leakage garble test (`garble.py`)
+For a cut-off day T, scramble every post-kickoff field of every game on or after T (final scores, box / play-by-play statistics; never ids, dates, teams or lines), re-run the
+replay, and require the predictions for every game on or before T to be identical. A power check requires predictions after T to change. `garble_columns` permutes only
+non-null cells: moving a missing score onto a game made a replay skip it and masqueraded as a leak on the first real NFL run. Each sport's adapter supplies the replay and
+the list of columns to scramble, and should include an injected-leak test (an oracle reading the game's own result) to show the test has power.
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05.md (+76/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05.md b/docs/analysis/nfl_confidence_gated_eval_2026-11-05.md
new file mode 100644
index 0000000..5fe7cca
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05.md
@@ -0,0 +1,76 @@
+# NFL game engine: does it beat the close when it is confident? (2026-11-05)
+
+Research only. Nothing deployed, no serving engine changed, nothing written to GCS or the bets table. Every number is UNVALIDATED.
+Shared protocol: `docs/analysis/gated_eval_methodology_2026-11-05.md` (PR `feat/gated-eval-core`). Baseline: `docs/analysis/game_line_harness_2026-11-04.md` (#183).
+Superseded combined run: #196 (NFL and NBA in one PR); the NBA half is its own PR and doc.
+
+## Verdict (NFL)
+**INCONCLUSIVE, with no evidence for any gate.**
+- 0 of 14 gate cells have a positive held-out log-loss gain versus the close; 0 of 14 passed the dev screen, so the confirmatory family was empty. Max-T adjusted p over the 14 cells: min 0.991.
+- Confidence makes it worse: the EDGE gate (top quartile of |model - market|) is -0.116 / -0.080 / -0.148 on moneyline / spread / total, against -0.040 / -0.033 / -0.042 ungated.
+- The label is INCONCLUSIVE rather than NO only because the gates are small (79-268 held-out games, minimum detectable gain 0.037-0.15 nats per game): they can say there is no LARGE edge, not that there is no modest one.
+- Settling it by backtest is not feasible: detecting a true +3% ROI at 80% power needs 4,000-11,000 gated games (about 50-280 NFL seasons at a 15-30% gate). Only a forward test with one frozen gate and timestamped picks can.
+
+## What was run
+- Replay: `nfl.game.market_eval.replay` (Kalman ratings + PBP features + key-number matrix, game by game from 2018; state for a game uses only earlier games), scored against nflverse closing spread / total / moneyline and their prices (one price per game, undocumented book, so best price = close price).
+- Splits (fixed first): dev 2021-2023, held-out 2024-2025. Gates (one threshold each, dev-quantile, outcomes never read): EDGE, SD (Kalman rating sd), AGREE (Kalman-only margin, PBP-feature margin and the blend on the same side of the line as the bet; not applicable to the total, which has one variant), PHASE (week >= 6), COMBO (EDGE and PHASE and AGREE where applicable). The DQ gate does not exist for the NFL replay (no data-quality flag), so 3 markets x 6 gate slots = 18, 14 applicable.
+- Number of gate variants tried: **14 cells**; max-T sign-flip penalty is over all 14, Holm over survivors (none).
+- Provenance note: the held-out split was first scored inside #196 jointly with the NBA (family of 29). This directory is the per-sport re-run from the same records file and the same frozen thresholds (the dev freeze reproduces); every cell statistic is identical to the digit, only the max-T family changed (14 cells, min p 0.991 vs 1.000 over 29). The disclosure that matters: I had already seen the UNGATED all-season results of #183 (the engine loses overall), so the held-out seasons were not blind in aggregate, only to every gated number.
+
+## Held-out results (every cell)
+Positive LL gain = engine better than the close. `ctl best` = ROI of both sides of everything in that subset at the best price (the vig a no-model bettor pays).
+
+| market | gate | n | cover | LL gain | 95% CI | z | MDE80 | c (z) | ROI close [95% CI] | ROI best | ctl best | gap rho | p maxT | p Holm |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| moneyline (home wins) | NONE | 543 | 100% | -0.0398 | [-0.0638, -0.0158] | -3.25 | 0.0304 | +0.02 (+0.1) | -5.8% [-14.6%, +3.1%] | -5.8% | -6.5% | -0.50 | - | - |
+| moneyline (home wins) | EDGE | 157 | 29% | -0.1160 | [-0.1945, -0.0375] | -2.89 | 0.0996 | -0.01 (-0.1) | -8.2% [-28.3%, +11.9%] | -8.2% | -5.2% | +1.00 | 1.000 | - |
+| moneyline (home wins) | SD | 166 | 31% | -0.0256 | [-0.0592, +0.0080] | -1.50 | 0.0426 | +0.18 (+0.9) | -1.5% [-15.4%, +12.4%] | -1.5% | -2.6% | +1.00 | 1.000 | - |
+| moneyline (home wins) | AGREE | 268 | 49% | -0.0699 | [-0.1087, -0.0310] | -3.52 | 0.0493 | -0.01 (-0.1) | -11.2% [-23.0%, +0.5%] | -11.2% | -8.4% | +0.50 | 1.000 | - |
+| moneyline (home wins) | PHASE | 388 | 71% | -0.0507 | [-0.0799, -0.0215] | -3.41 | 0.0370 | -0.14 (-0.8) | -10.8% [-21.6%, +0.1%] | -10.8% | -8.7% | -0.50 | 1.000 | - |
+| moneyline (home wins) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| moneyline (home wins) | COMBO | 94 | 17% | -0.1469 | [-0.2467, -0.0471] | -2.89 | 0.1266 | -0.12 (-0.5) | -17.3% [-43.2%, +8.5%] | -17.3% | -9.5% | +0.50 | 1.000 | - |
+| spread (home covers) | NONE | 539 | 100% | -0.0326 | [-0.0591, -0.0061] | -2.41 | 0.0336 | +0.18 (+1.5) | +1.2% [-6.6%, +8.9%] | +1.2% | -4.4% | +0.50 | - | - |
+| spread (home covers) | EDGE | 155 | 29% | -0.0798 | [-0.1655, +0.0059] | -1.82 | 0.1087 | +0.21 (+1.5) | +7.5% [-7.5%, +22.5%] | +7.5% | -4.4% | +0.50 | 1.000 | - |
+| spread (home covers) | SD | 165 | 31% | -0.0067 | [-0.0524, +0.0391] | -0.29 | 0.0580 | +0.42 (+1.7) | +7.8% [-5.9%, +21.5%] | +7.8% | -4.3% | +0.50 | 0.991 | - |
+| spread (home covers) | AGREE | 267 | 50% | -0.0573 | [-0.1048, -0.0099] | -2.37 | 0.0602 | +0.17 (+1.3) | -0.4% [-9.9%, +9.0%] | -0.4% | -4.4% | +1.00 | 1.000 | - |
+| spread (home covers) | PHASE | 384 | 71% | -0.0443 | [-0.0754, -0.0133] | -2.80 | 0.0394 | +0.08 (+0.6) | -2.3% [-11.6%, +7.0%] | -2.3% | -4.5% | +0.50 | 1.000 | - |
+| spread (home covers) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| spread (home covers) | COMBO | 96 | 18% | -0.0958 | [-0.2059, +0.0143] | -1.70 | 0.1397 | +0.19 (+1.2) | +10.1% [-7.1%, +27.2%] | +10.1% | -4.4% | -0.50 | 1.000 | - |
+| total (over) | NONE | 541 | 100% | -0.0418 | [-0.0679, -0.0158] | -3.15 | 0.0330 | +0.11 (+0.9) | -1.0% [-9.2%, +7.2%] | -1.0% | -4.5% | +0.50 | - | - |
+| total (over) | EDGE | 104 | 19% | -0.1483 | [-0.2479, -0.0487] | -2.92 | 0.1264 | +0.07 (+0.5) | +1.0% [-14.0%, +16.0%] | +1.0% | -4.6% | +0.50 | 1.000 | - |
+| total (over) | SD | 166 | 31% | -0.0240 | [-0.0747, +0.0266] | -0.93 | 0.0643 | +0.26 (+1.1) | -2.0% [-19.6%, +15.7%] | -2.0% | -4.4% | +1.00 | 1.000 | - |
+| total (over) | AGREE | - | not applicable / degenerate | | | | | | | | | | | |
+| total (over) | PHASE | 385 | 71% | -0.0432 | [-0.0743, -0.0121] | -2.72 | 0.0395 | +0.11 (+0.8) | +0.3% [-8.5%, +9.1%] | +0.3% | -4.5% | -0.50 | 1.000 | - |
+| total (over) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| total (over) | COMBO | 79 | 15% | -0.1446 | [-0.2640, -0.0252] | -2.37 | 0.1515 | +0.08 (+0.5) | +1.7% [-16.0%, +19.5%] | +1.7% | -4.5% | n/a | 1.000 | - |
+
+- No cell has a positive LL gain. Least bad: spread SD -0.007 [-0.052, +0.039], total SD -0.024, moneyline SD -0.026.
+- Blend c: no cell reaches z > 1.645 (max spread SD c = +0.42, z +1.67; about 0.7 of 14 cells would cross 1.645 by chance).
+- Spread ROI at the close looks positive in three cells (EDGE +7.5%, SD +7.8%, COMBO +10.1%; control -4.4%) but every 95% CI spans roughly -7% to +27% on 96-165 games and the same cells lose on log loss.
+- Inside a gate the edge terciles have 30-90 games each, so the monotonicity rho is not interpretable; the cross-gate dose-response (EDGE worse than ungated in 3 of 3 markets) is the usable signal and points the wrong way.
+
+## Power
+Minimum detectable log-loss gain: ungated 0.030-0.034, gated 0.037-0.15 nats per game. Minimum detectable ROI at the close 11-33%. A break-even-sized gain (0.001 nats) needs 0.3-1.9 million games.
+
+## Leakage garble test (NFL replay)
+`nfl/game/leak_check.py`: scramble every play-by-play column except ids / dates / teams, and the schedule's final scores, for every game on or after the cut-off; re-run the replay; predictions on or before the cut-off must be identical.
+
+| cut-off | games on or before | predictions changed before | predictions changed after (power) |
+|---|---|---|---|
+| 2024-10-20 | 105 | 0 | 437 |
+| 2025-10-26 | 392 | 0 | 151 |
+
+**No leak.** Injected-leak unit test (an oracle reading the game's own final margin) is caught. The first real-data run reported 3 and 1 changed predictions before the cut-off; they were games MISSING from the garbled run, because the garble had permuted the schedule's final scores including missing ones and moved a NaN onto a played game. `garble_columns` now permutes only non-null cells (core PR), and the re-run above is clean. Results: `nfl_confidence_gated_eval_2026-11-05/garble_results.json` (re-run from this branch's own code after the `engine` -> `nfl_engine` rename: identical counts).
+
+## Limits
+- The replay calls `compute_matchup_pbp_features` without `schedules`, so bye / short-week / divisional / wind and QB terms sit at defaults: not the engine as the live board runs it.
+- Closing lines are nflverse closes with an undocumented source book; no CLV (no open-to-close pair); no Pinnacle.
+- The gate family is mine. Injury flags and engine versions across retrains are not testable here (no injury input, no second version).
+- Single replay, parameters as shipped; the SESOI (0.001 nats) comes from a ~4.5% vig, not from this data.
+
+## Reproduce
+    GCS_BUCKET=<bucket> python -m nfl.game.market_eval --seasons 2021-2025 --records-csv nfl_rec.csv
+    python -m nfl.game.gated_eval dev  --records nfl_rec.csv --out-dir docs/analysis/nfl_confidence_gated_eval_2026-11-05
+    python -m nfl.game.gated_eval held --records nfl_rec.csv --out-dir docs/analysis/nfl_confidence_gated_eval_2026-11-05
+    GCS_BUCKET=<bucket> python -m nfl.game.leak_check --seasons 2024-2025 --cutoffs 2024-10-20,2025-10-26
+Committed outputs in `docs/analysis/nfl_confidence_gated_eval_2026-11-05/`: `frozen.json`, `dev_report.md`, `dev_results.json`, `held_report.md`, `held_results.json`, `garble_results.json`.
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_report.md (+28/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_report.md b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_report.md
new file mode 100644
index 0000000..e9e6bb8
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_report.md
@@ -0,0 +1,28 @@
+# DEV split (gates-v1-2026-11-05, nfl)
+
+gate cells tried on dev: 14; survivors (dev gain > 0, c > 0, n >= 100): 0
+
+| market | gate | n | cover | LL gain | 95% CI | z | MDE80 | c (z) | ROI close [95% CI] | ROI best | ctl best | gap rho |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| moneyline (home wins) | NONE | 812 | 100% | -0.0407 | [-0.0568, -0.0246] | -4.96 | 0.0204 | -0.09 (-0.7) | -5.6% [-13.8%, +2.6%] | -5.6% | -3.1% | -0.50 |
+| moneyline (home wins) | EDGE | 203 | 25% | -0.1022 | [-0.1555, -0.0490] | -3.76 | 0.0676 | -0.00 (-0.0) | -4.7% [-19.7%, +10.4%] | -4.7% | -2.7% | +1.00 |
+| moneyline (home wins) | SD | 271 | 33% | -0.0523 | [-0.0805, -0.0241] | -3.63 | 0.0358 | -0.16 (-0.8) | -8.0% [-22.0%, +6.0%] | -8.0% | -4.2% | -0.50 |
+| moneyline (home wins) | AGREE | 378 | 47% | -0.0626 | [-0.0918, -0.0333] | -4.19 | 0.0371 | -0.07 (-0.5) | -5.6% [-21.0%, +9.8%] | -5.6% | -1.9% | -0.50 |
+| moneyline (home wins) | PHASE | 575 | 71% | -0.0384 | [-0.0575, -0.0193] | -3.94 | 0.0242 | -0.10 (-0.7) | -6.0% [-15.6%, +3.6%] | -6.0% | -2.8% | -0.50 |
+| moneyline (home wins) | DQ | - | not applicable / degenerate | | | | | | | | | |
+| moneyline (home wins) | COMBO | 105 | 13% | -0.1121 | [-0.1860, -0.0382] | -2.97 | 0.0938 | -0.06 (-0.3) | -6.5% [-29.9%, +17.0%] | -6.5% | -3.4% | +0.50 |
+| spread (home covers) | NONE | 787 | 100% | -0.0350 | [-0.0565, -0.0134] | -3.18 | 0.0273 | +0.12 (+1.0) | -3.0% [-9.4%, +3.3%] | -3.0% | -3.2% | +0.50 |
+| spread (home covers) | EDGE | 197 | 25% | -0.0732 | [-0.1456, -0.0007] | -1.98 | 0.0919 | +0.23 (+1.8) | +5.4% [-8.0%, +18.8%] | +5.4% | -2.9% | +1.00 |
+| spread (home covers) | SD | 263 | 33% | -0.0314 | [-0.0705, +0.0076] | -1.58 | 0.0495 | +0.19 (+1.0) | -3.1% [-15.6%, +9.5%] | -3.1% | -3.1% | +0.50 |
+| spread (home covers) | AGREE | 364 | 46% | -0.0542 | [-0.0946, -0.0138] | -2.63 | 0.0512 | +0.15 (+1.2) | -1.5% [-11.7%, +8.7%] | -1.5% | -3.2% | +0.50 |
+| spread (home covers) | PHASE | 557 | 71% | -0.0420 | [-0.0668, -0.0171] | -3.31 | 0.0315 | +0.01 (+0.1) | -4.9% [-12.0%, +2.1%] | -4.9% | -3.3% | +0.50 |
+| spread (home covers) | DQ | - | not applicable / degenerate | | | | | | | | | |
+| spread (home covers) | COMBO | 109 | 14% | -0.1279 | [-0.2330, -0.0229] | -2.39 | 0.1332 | +0.04 (+0.2) | -5.5% [-25.3%, +14.2%] | -5.5% | -3.1% | -0.50 |
+| total (over) | NONE | 807 | 100% | -0.0764 | [-0.1035, -0.0494] | -5.54 | 0.0343 | -0.10 (-1.1) | -7.1% [-13.6%, -0.6%] | -7.1% | -3.4% | +0.50 |
+| total (over) | EDGE | 202 | 25% | -0.1987 | [-0.2913, -0.1060] | -4.20 | 0.1176 | -0.06 (-0.5) | -2.7% [-15.8%, +10.4%] | -2.7% | -3.7% | -0.50 |
+| total (over) | SD | 269 | 33% | -0.0661 | [-0.1125, -0.0197] | -2.79 | 0.0589 | -0.22 (-0.9) | -9.9% [-23.0%, +3.2%] | -9.9% | -3.3% | -0.50 |
+| total (over) | AGREE | - | not applicable / degenerate | | | | | | | | | |
+| total (over) | PHASE | 570 | 71% | -0.0808 | [-0.1137, -0.0479] | -4.81 | 0.0417 | -0.08 (-0.8) | -6.6% [-13.6%, +0.4%] | -6.6% | -3.5% | +1.00 |
+| total (over) | DQ | - | not applicable / degenerate | | | | | | | | | |
+| total (over) | COMBO | 153 | 19% | -0.2115 | [-0.3181, -0.1050] | -3.89 | 0.1351 | -0.06 (-0.5) | -1.9% [-15.8%, +12.0%] | -1.9% | -3.8% | -1.00 |
+
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_results.json (+1208/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_results.json b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_results.json
new file mode 100644
index 0000000..c783291
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/dev_results.json
@@ -0,0 +1,1208 @@
+{
+ "nfl|moneyline (home wins)|NONE": {
+  "n": 812,
+  "coverage": 1.0,
+  "dates": 165,
+  "gain": -0.040714137291338555,
+  "gain_se": 0.008213016161421964,
+  "gain_z": -4.957269837429553,
+  "gain_lo": -0.0568116489677256,
+  "gain_hi": -0.024616625614951506,
+  "p_one_sided": 0.9999996425467236,
+  "ll_model": 0.6599019072159726,
+  "ll_market": 0.6191877699246341,
+  "mde80": 0.020421664685375714,
+  "n_for_sesoi": 338640.0434798003,
+  "c": -0.09152327689673369,
+  "c_se": 0.12221022902269259,
+  "c_z": -0.748900297697169,
+  "roi_med": -0.05632592389688976,
+  "roi_med_se": 0.04175951846313226,
+  "roi_med_lo": -0.13817458008462896,
+  "roi_med_hi": 0.025522732290849462,
+  "roi_best": -0.05632592389688976,
+  "roi_best_se": 0.04175951846313226,
+  "roi_best_lo": -0.13817458008462896,
+  "roi_best_hi": 0.025522732290849462,
+  "ctl_roi_med": -0.03106991609259537,
+  "ctl_roi_best": -0.03106991609259537,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.10383504265857836,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 271.0,
+    "mean_edge": 0.02569722576536613,
+    "win_rate": 0.5018450184501845,
+    "mkt_implied": 0.5044468499509194,
+    "gap": -0.002601831500734897,
+    "roi_med": -0.05916270783718485,
+    "roi_med_se": 0.05971914377490805,
+    "roi_best": -0.05916270783718485,
+    "roi_best_se": 0.05971914377490805
+   },
+   {
+    "bucket": "5%-11%",
+    "n": 270.0,
+    "mean_edge": 0.07739527477506669,
+    "win_rate": 0.4740740740740741,
+    "mkt_implied": 0.4909570700395077,
+    "gap": -0.016882995965433634,
+    "roi_med": -0.04349220094008545,
+    "roi_med_se": 0.08214254118392225,
+    "roi_best": -0.04349220094008545,
+    "roi_best_se": 0.08214254118392225
+   },
+   {
+    "bucket": "11%+",
+    "n": 271.0,
+    "mean_edge": 0.18157711478362595,
+    "win_rate": 0.41697416974169743,
+    "mkt_implied": 0.43112674828560754,
+    "gap": -0.01415257854391011,
+    "roi_med": -0.06627550600211923,
+    "roi_med_se": 0.06536457093023547,
+    "roi_best": -0.06627550600211923,
+    "roi_best_se": 0.06536457093023547
+   }
+  ]
+ },
+ "nfl|moneyline (home wins)|EDGE": {
+  "n": 203,
+  "coverage": 0.25,
+  "dates": 93,
+  "gain": -0.10221961526302094,
+  "gain_se": 0.027173866191748997,
+  "gain_z": -3.7616883273701642,
+  "gain_lo": -0.15548039299884897,
+  "gain_hi": -0.048958837527192905,
+  "p_one_sided": 0.9999156148632276,
+  "ll_model": 0.7416814801583145,
+  "ll_market": 0.6394618648952934,
+  "mde80": 0.06756781828578388,
+  "n_for_sesoi": 926778.2437838444,
+  "c": -0.001269181448512928,
+  "c_se": 0.13495210838503136,
+  "c_z": -0.009404680398855505,
+  "roi_med": -0.04662614232885552,
+  "roi_med_se": 0.07673166737382837,
+  "roi_med_lo": -0.19702021038155915,
+  "roi_med_hi": 0.10376792572384809,
+  "roi_best": -0.04662614232885552,
+  "roi_best_se": 0.07673166737382837,
+  "roi_best_lo": -0.19702021038155915,
+  "roi_best_hi": 0.10376792572384809,
+  "ctl_roi_med": -0.02655530352470619,
+  "ctl_roi_best": -0.02655530352470619,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.19079329092502426,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-16%",
+    "n": 68.0,
+    "mean_edge": 0.14467512388374876,
+    "win_rate": 0.4264705882352941,
+    "mkt_implied": 0.45630052733263454,
+    "gap": -0.02982993909734044,
+    "roi_med": -0.07492850509792073,
+    "roi_med_se": 0.1495756174362632,
+    "roi_best": -0.07492850509792073,
+    "roi_best_se": 0.1495756174362632
+   },
+   {
+    "bucket": "16%-22%",
+    "n": 67.0,
+    "mean_edge": 0.18553081246422645,
+    "win_rate": 0.3880597014925373,
+    "mkt_implied": 0.4004120854101728,
+    "gap": -0.01235238391763549,
+    "roi_med": -0.1499853669577036,
+    "roi_med_se": 0.12789528626228208,
+    "roi_best": -0.1499853669577036,
+    "roi_best_se": 0.12789528626228208
+   },
+   {
+    "bucket": "22%+",
+    "n": 68.0,
+    "mean_edge": 0.27427690639149516,
+    "win_rate": 0.4117647058823529,
+    "mkt_implied": 0.38071679928529056,
+    "gap": 0.031047906597062358,
+    "roi_med": 0.08351545647157475,
+    "roi_med_se": 0.14892661823367542,
+    "roi_best": 0.08351545647157475,
+    "roi_best_se": 0.14892661823367542
+   }
+  ]
+ },
+ "nfl|moneyline (home wins)|SD": {
+  "n": 271,
+  "coverage": 0.33374384236453203,
+  "dates": 56,
+  "gain": -0.052285627284302486,
+  "gain_se": 0.014397616781505777,
+  "gain_z": -3.631547364940643,
+  "gain_lo": -0.08050495617605381,
+  "gain_hi": -0.02406629839255116,
+  "p_one_sided": 0.9998591365317754,
+  "ll_model": 0.6810192554016706,
+  "ll_market": 0.6287336281173681,
+  "mde80": 0.03579967412721411,
+  "n_for_sesoi": 347318.11692359,
+  "c": -0.16084454216599975,
+  "c_se": 0.19006451700188273,
+  "c_z": -0.8462628622280216,
+  "roi_med": -0.080077547156467,
+  "roi_med_se": 0.07156755815707277,
+  "roi_med_lo": -0.22034996114432964,
+  "roi_med_hi": 0.06019486683139563,
+  "roi_best": -0.080077547156467,
+  "roi_best_se": 0.07156755815707277,
+  "roi_best_lo": -0.22034996114432964,
+  "roi_best_hi": 0.06019486683139563,
+  "ctl_roi_med": -0.04155322092941411,
+  "ctl_roi_best": -0.04155322092941411,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.17795273335756145,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 90.0,
+    "mean_edge": 0.0272296123659419,
+    "win_rate": 0.5222222222222223,
+    "mkt_implied": 0.5154263051953284,
+    "gap": 0.006795917026893861,
+    "roi_med": -0.073439640662346,
+    "roi_med_se": 0.10011227439944766,
+    "roi_best": -0.073439640662346,
+    "roi_best_se": 0.10011227439944766
+   },
+   {
+    "bucket": "5%-12%",
+    "n": 90.0,
+    "mean_edge": 0.07991647106288084,
+    "win_rate": 0.45555555555555555,
+    "mkt_implied": 0.49773208011244446,
+    "gap": -0.04217652455688892,
+    "roi_med": -0.088297081056517,
+    "roi_med_se": 0.11295978169393117,
+    "roi_best": -0.088297081056517,
+    "roi_best_se": 0.11295978169393117
+   },
+   {
+    "bucket": "12%+",
+    "n": 91.0,
+    "mean_edge": 0.19596689492883818,
+    "win_rate": 0.4175824175824176,
+    "mkt_implied": 0.4291509551500904,
+    "gap": -0.011568537567672788,
+    "roi_med": -0.07851330027148232,
+    "roi_med_se": 0.11525308329813516,
+    "roi_best": -0.07851330027148232,
+    "roi_best_se": 0.11525308329813516
+   }
+  ]
+ },
+ "nfl|moneyline (home wins)|AGREE": {
+  "n": 378,
+  "coverage": 0.46551724137931033,
+  "dates": 114,
+  "gain": -0.06257982698359288,
+  "gain_se": 0.01492004574408337,
+  "gain_z": -4.194345517232028,
+  "gain_lo": -0.09182311664199629,
+  "gain_hi": -0.03333653732518947,
+  "p_one_sided": 0.9999863169710606,
+  "ll_model": 0.6953242089656004,
+  "ll_market": 0.6327443819820076,
+  "mde80": 0.037098693742663294,
+  "n_for_sesoi": 520246.34326170746,
+  "c": -0.06758573024281363,
+  "c_se": 0.14708747311325307,
+  "c_z": -0.4594934484378189,
+  "roi_med": -0.05571701670684457,
+  "roi_med_se": 0.0784659979356592,
+  "roi_med_lo": -0.20951037266073658,
+  "roi_med_hi": 0.09807633924704745,
+  "roi_best": -0.05571701670684457,
+  "roi_best_se": 0.0784659979356592,
+  "roi_best_lo": -0.20951037266073658,
+  "roi_best_hi": 0.09807633924704745,
+  "ctl_roi_med": -0.01878086283036938,
+  "ctl_roi_best": -0.01878086283036938,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.1951057038670166,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-9%",
+    "n": 126.0,
+    "mean_edge": 0.05647702921282808,
+    "win_rate": 0.4126984126984127,
+    "mkt_implied": 0.3960879552181053,
+    "gap": 0.016610457480307372,
+    "roi_med": 0.072768333969518,
+    "roi_med_se": 0.14754428406975617,
+    "roi_best": 0.072768333969518,
+    "roi_best_se": 0.14754428406975617
+   },
+   {
+    "bucket": "9%-15%",
+    "n": 126.0,
+    "mean_edge": 0.11892518235083063,
+    "win_rate": 0.35714285714285715,
+    "mkt_implied": 0.4150765468680666,
+    "gap": -0.05793368972520946,
+    "roi_med": -0.13445640001631942,
+    "roi_med_se": 0.11684526670350562,
+    "roi_best": -0.13445640001631942,
+    "roi_best_se": 0.11684526670350562
+   },
+   {
+    "bucket": "15%+",
+    "n": 126.0,
+    "mean_edge": 0.22687797090620768,
+    "win_rate": 0.3492063492063492,
+    "mkt_implied": 0.36266513112342946,
+    "gap": -0.013458781917080276,
+    "roi_med": -0.10546298407373234,
+    "roi_med_se": 0.09973591976255312,
+    "roi_best": -0.10546298407373234,
+    "roi_best_se": 0.09973591976255312
+   }
+  ]
+ },
+ "nfl|moneyline (home wins)|PHASE": {
+  "n": 575,
+  "coverage": 0.708128078817734,
+  "dates": 120,
+  "gain": -0.038399312814083444,
+  "gain_se": 0.009742710677097945,
+  "gain_z": -3.9413376920191396,
+  "gain_lo": -0.057495025741195416,
+  "gain_hi": -0.019303599886971473,
+  "p_one_sided": 0.9999594857721114,
+  "ll_model": 0.6528185261898279,
+  "ll_market": 0.6144192133757446,
+  "mde80": 0.024225250098604042,
+  "n_for_sesoi": 337446.0768454512,
+  "c": -0.10446671408409505,
+  "c_se": 0.15847330007046312,
+  "c_z": -0.6592070338514139,
+  "roi_med": -0.05990448877580785,
+  "roi_med_se": 0.04903845755473554,
+  "roi_med_lo": -0.1560198655830895,
+  "roi_med_hi": 0.03621088803147381,
+  "roi_best": -0.05990448877580785,
+  "roi_best_se": 0.04903845755473554,
+  "roi_best_lo": -0.1560198655830895,
+  "roi_best_hi": 0.03621088803147381,
+  "ctl_roi_med": -0.027862959653095494,
+  "ctl_roi_best": -0.027862959653095494,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.12193412470984992,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 192.0,
+    "mean_edge": 0.024961834513996955,
+    "win_rate": 0.484375,
+    "mkt_implied": 0.5015269459471071,
+    "gap": -0.017151945947107117,
+    "roi_med": -0.0727373380383307,
+    "roi_med_se": 0.07047890750217016,
+    "roi_best": -0.0727373380383307,
+    "roi_best_se": 0.07047890750217016
+   },
+   {
+    "bucket": "5%-11%",
+    "n": 191.0,
+    "mean_edge": 0.07582390692762517,
+    "win_rate": 0.49214659685863876,
+    "mkt_implied": 0.49063493376749995,
+    "gap": 0.0015116630911388151,
+    "roi_med": -0.024386982268245014,
+    "roi_med_se": 0.08324850643818013,
+    "roi_best": -0.024386982268245014,
+    "roi_best_se": 0.08324850643818013
+   },
+   {
+    "bucket": "11%+",
+    "n": 192.0,
+    "mean_edge": 0.17396574517325183,
+    "win_rate": 0.4010416666666667,
+    "mkt_implied": 0.4309283008480491,
+    "gap": -0.029886634181382432,
+    "roi_med": -0.08240415900778758,
+    "roi_med_se": 0.08774448465083375,
+    "roi_best": -0.08240415900778758,
+    "roi_best_se": 0.08774448465083375
+   }
+  ]
+ },
+ "nfl|moneyline (home wins)|DQ": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nfl|moneyline (home wins)|COMBO": {
+  "n": 105,
+  "coverage": 0.12931034482758622,
+  "dates": 58,
+  "gain": -0.11213484469201443,
+  "gain_se": 0.03771108996523473,
+  "gain_z": -2.973524361013957,
+  "gain_lo": -0.1860485810238745,
+  "gain_hi": -0.03822110836015437,
+  "p_one_sided": 0.9985279948193264,
+  "ll_model": 0.7313046314301526,
+  "ll_market": 0.6191697867381382,
+  "mde80": 0.09376862519855615,
+  "n_for_sesoi": 923218.2825208664,
+  "c": -0.06005186564979102,
+  "c_se": 0.19063387951053185,
+  "c_z": -0.3150115068946775,
+  "roi_med": -0.06457961454017833,
+  "roi_med_se": 0.1195112982696791,
+  "roi_med_lo": -0.29882175914874937,
+  "roi_med_hi": 0.16966253006839271,
+  "roi_best": -0.06457961454017833,
+  "roi_best_se": 0.1195112982696791,
+  "roi_best_lo": -0.29882175914874937,
+  "roi_best_hi": 0.16966253006839271,
+  "ctl_roi_med": -0.034206188951833125,
+  "ctl_roi_best": -0.034206188951833125,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.2971648431475571,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-16%",
+    "n": 35.0,
+    "mean_edge": 0.1474051084004273,
+    "win_rate": 0.42857142857142855,
+    "mkt_implied": 0.3952754962350307,
+    "gap": 0.03329593233639783,
+    "roi_med": 0.04313213811747103,
+    "roi_med_se": 0.24601106515771626,
+    "roi_best": 0.04313213811747103,
+    "roi_best_se": 0.24601106515771626
+   },
+   {
+    "bucket": "16%-22%",
+    "n": 35.0,
+    "mean_edge": 0.18733725581193023,
+    "win_rate": 0.2571428571428571,
+    "mkt_implied": 0.36672205493569787,
+    "gap": -0.10957919779284075,
+    "roi_med": -0.36683747412008283,
+    "roi_med_se": 0.18465785469154178,
+    "roi_best": -0.36683747412008283,
+    "roi_best_se": 0.18465785469154178
+   },
+   {
+    "bucket": "22%+",
+    "n": 35.0,
+    "mean_edge": 0.2731976569910055,
+    "win_rate": 0.4,
+    "mkt_implied": 0.3605745672204633,
+    "gap": 0.039425432779536695,
+    "roi_med": 0.1299664923820768,
+    "roi_med_se": 0.2099584527673268,
+    "roi_best": 0.1299664923820768,
+    "roi_best_se": 0.2099584527673268
+   }
+  ]
+ },
+ "nfl|spread (home covers)|NONE": {
+  "n": 787,
+  "coverage": 1.0,
+  "dates": 162,
+  "gain": -0.03497982892295501,
+  "gain_se": 0.010995861487483691,
+  "gain_z": -3.1811812983249794,
+  "gain_lo": -0.05653171743842304,
+  "gain_hi": -0.013427940407486974,
+  "p_one_sided": 0.9992666209627963,
+  "ll_model": 0.726926924978737,
+  "ll_market": 0.6919470960557822,
+  "mde80": 0.027341209588628197,
+  "n_for_sesoi": 588315.3507724347,
+  "c": 0.11696334236019565,
+  "c_se": 0.11813738594237039,
+  "c_z": 0.990062048751041,
+  "roi_med": -0.030209696560951592,
+  "roi_med_se": 0.03244832583564808,
+  "roi_med_lo": -0.09380841519882183,
+  "roi_med_hi": 0.033389022076918635,
+  "roi_best": -0.030209696560951592,
+  "roi_best_se": 0.03244832583564808,
+  "roi_best_lo": -0.09380841519882183,
+  "roi_best_hi": 0.033389022076918635,
+  "ctl_roi_med": -0.0321748175954945,
+  "ctl_roi_best": -0.0321748175954945,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.08068276219033894,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-6%",
+    "n": 262.0,
+    "mean_edge": 0.029698187666623424,
+    "win_rate": 0.5152671755725191,
+    "mkt_implied": 0.4989993459301178,
+    "gap": 0.01626782964240131,
+    "roi_med": -0.0009387112015210785,
+    "roi_med_se": 0.05466231388507228,
+    "roi_best": -0.0009387112015210785,
+    "roi_best_se": 0.05466231388507228
+   },
+   {
+    "bucket": "6%-14%",
+    "n": 262.0,
+    "mean_edge": 0.0954596607548093,
+    "win_rate": 0.44656488549618323,
+    "mkt_implied": 0.4992439902086162,
+    "gap": -0.05267910471243298,
+    "roi_med": -0.13584524483780072,
+    "roi_med_se": 0.05846682911699151,
+    "roi_best": -0.13584524483780072,
+    "roi_best_se": 0.05846682911699151
+   },
+   {
+    "bucket": "14%+",
+    "n": 263.0,
+    "mean_edge": 0.21311642943946169,
+    "win_rate": 0.5399239543726235,
+    "mkt_implied": 0.5008970595006532,
+    "gap": 0.03902689487197031,
+    "roi_med": 0.045864506801647956,
+    "roi_med_se": 0.059940437747988726,
+    "roi_best": 0.045864506801647956,
+    "roi_best_se": 0.059940437747988726
+   }
+  ]
+ },
+ "nfl|spread (home covers)|EDGE": {
+  "n": 197,
+  "coverage": 0.2503176620076239,
+  "dates": 89,
+  "gain": -0.0731695377820195,
+  "gain_se": 0.03695044034086407,
+  "gain_z": -1.9802074645670775,
+  "gain_lo": -0.14559240085011307,
+  "gain_hi": -0.0007466747139259211,
+  "p_one_sided": 0.9761598892759206,
+  "ll_model": 0.7662860548348726,
+  "ll_market": 0.6931165170528534,
+  "mde80": 0.0918772699075585,
+  "n_for_sesoi": 1662962.2469562718,
+  "c": 0.22513400356062238,
+  "c_se": 0.12763955102986474,
+  "c_z": 1.7638263511906758,
+  "roi_med": 0.05389543581658009,
+  "roi_med_se": 0.06831447464267558,
+  "roi_med_lo": -0.08000093448306404,
+  "roi_med_hi": 0.1877918061162242,
+  "roi_best": 0.05389543581658009,
+  "roi_best_se": 0.06831447464267558,
+  "roi_best_lo": -0.08000093448306404,
+  "roi_best_hi": 0.1877918061162242,
+  "ctl_roi_med": -0.02937469330953756,
+  "ctl_roi_best": -0.02937469330953756,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.16986394119901282,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 1.0,
+  "buckets": [
+   {
+    "bucket": "0%-21%",
+    "n": 66.0,
+    "mean_edge": 0.18101298598171975,
+    "win_rate": 0.5151515151515151,
+    "mkt_implied": 0.5005487819315504,
+    "gap": 0.014602733219964747,
+    "roi_med": -0.0014449507340622862,
+    "roi_med_se": 0.12072151867094272,
+    "roi_best": -0.0014449507340622862,
+    "roi_best_se": 0.12072151867094272
+   },
+   {
+    "bucket": "21%-24%",
+    "n": 65.0,
+    "mean_edge": 0.22254460078405022,
+    "win_rate": 0.5384615384615384,
+    "mkt_implied": 0.5004455521472307,
+    "gap": 0.03801598631430769,
+    "roi_med": 0.04722873436555736,
+    "roi_med_se": 0.13438427620766746,
+    "roi_best": 0.04722873436555736,
+    "roi_best_se": 0.13438427620766746
+   },
+   {
+    "bucket": "24%+",
+    "n": 66.0,
+    "mean_edge": 0.2990430879515671,
+    "win_rate": 0.5757575757575758,
+    "mkt_implied": 0.5008652790444188,
+    "gap": 0.074892296713157,
+    "roi_med": 0.11580151319019939,
+    "roi_med_se": 0.10880433053287121,
+    "roi_best": 0.11580151319019939,
+    "roi_best_se": 0.10880433053287121
+   }
+  ]
+ },
+ "nfl|spread (home covers)|SD": {
+  "n": 263,
+  "coverage": 0.3341804320203304,
+  "dates": 55,
+  "gain": -0.031441915002587924,
+  "gain_se": 0.019923005242717506,
+  "gain_z": -1.5781712959233871,
+  "gain_lo": -0.07049100527831423,
+  "gain_hi": 0.007607175273138388,
+  "p_one_sided": 0.9427368686840718,
+  "ll_model": 0.723214882634899,
+  "ll_market": 0.6917729676323111,
+  "mde80": 0.04953855253601708,
+  "n_for_sesoi": 645419.9332766595,
+  "c": 0.18726039238859482,
+  "c_se": 0.18671055622679752,
+  "c_z": 1.0029448584638643,
+  "roi_med": -0.030702708764502665,
+  "roi_med_se": 0.06401820464852362,
+  "roi_med_lo": -0.15617838987560895,
+  "roi_med_hi": 0.09477297234660363,
+  "roi_best": -0.030702708764502665,
+  "roi_best_se": 0.06401820464852362,
+  "roi_best_lo": -0.15617838987560895,
+  "roi_best_hi": 0.09477297234660363,
+  "ctl_roi_med": -0.031359224787057806,
+  "ctl_roi_best": -0.031359224787057806,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.15918126585855397,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-6%",
+    "n": 88.0,
+    "mean_edge": 0.031620195085743916,
+    "win_rate": 0.48863636363636365,
+    "mkt_implied": 0.5006586450629026,
+    "gap": -0.012022281426538939,
+    "roi_med": -0.058702492487791844,
+    "roi_med_se": 0.1075030286869588,
+    "roi_best": -0.058702492487791844,
+    "roi_best_se": 0.1075030286869588
+   },
+   {
+    "bucket": "6%-14%",
+    "n": 87.0,
+    "mean_edge": 0.09627956623248723,
+    "win_rate": 0.47126436781609193,
+    "mkt_implied": 0.501421520957312,
+    "gap": -0.030157153141220028,
+    "roi_med": -0.09093319735197318,
+    "roi_med_se": 0.11658288849106074,
+    "roi_best": -0.09093319735197318,
+    "roi_best_se": 0.11658288849106074
+   },
+   {
+    "bucket": "14%+",
+    "n": 88.0,
+    "mean_edge": 0.22395555202262118,
+    "win_rate": 0.5454545454545454,
+    "mkt_implied": 0.5019861390397691,
+    "gap": 0.04346840641477634,
+    "roi_med": 0.05684312617594487,
+    "roi_med_se": 0.09534396618156352,
+    "roi_best": 0.05684312617594487,
+    "roi_best_se": 0.09534396618156352
+   }
+  ]
+ },
+ "nfl|spread (home covers)|AGREE": {
+  "n": 364,
+  "coverage": 0.4625158831003812,
+  "dates": 112,
+  "gain": -0.05421297948406621,
+  "gain_se": 0.02060145661144939,
+  "gain_z": -2.6315119608550885,
+  "gain_lo": -0.09459183444250702,
+  "gain_hi": -0.013834124525625414,
+  "p_one_sided": 0.9957497062545866,
+  "ll_model": 0.7461959742372194,
+  "ll_market": 0.6919829947531533,
+  "mde80": 0.051225521864368906,
+  "n_for_sesoi": 955155.6888608051,
+  "c": 0.15080225480006318,
+  "c_se": 0.12858294342678828,
+  "c_z": 1.1728013901464776,
+  "roi_med": -0.015273228465625992,
+  "roi_med_se": 0.052065941052748296,
+  "roi_med_lo": -0.11732247292901266,
+  "roi_med_hi": 0.08677601599776066,
+  "roi_best": -0.015273228465625992,
+  "roi_best_se": 0.052065941052748296,
+  "roi_best_lo": -0.11732247292901266,
+  "roi_best_hi": 0.08677601599776066,
+  "ctl_roi_med": -0.032002750423289074,
+  "ctl_roi_best": -0.032002750423289074,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.12946196242765864,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-11%",
+    "n": 121.0,
+    "mean_edge": 0.07409847477089876,
+    "win_rate": 0.5206611570247934,
+    "mkt_implied": 0.49854033104396006,
+    "gap": 0.02212082598083337,
+    "roi_med": 0.009619008767205665,
+    "roi_med_se": 0.08557604969151872,
+    "roi_best": 0.009619008767205665,
+    "roi_best_se": 0.08557604969151872
+   },
+   {
+    "bucket": "11%-20%",
+    "n": 121.0,
+    "mean_edge": 0.1505472347264044,
+    "win_rate": 0.4462809917355372,
+    "mkt_implied": 0.5010361685131679,
+    "gap": -0.0547551767776307,
+    "roi_med": -0.13989651623520968,
+    "roi_med_se": 0.08319293328851787,
+    "roi_best": -0.13989651623520968,
+    "roi_best_se": 0.08319293328851787
+   },
+   {
+    "bucket": "20%+",
+    "n": 122.0,
+    "mean_edge": 0.2610953357377228,
+    "win_rate": 0.5573770491803278,
+    "mkt_implied": 0.5001660561092414,
+    "gap": 0.05721099307108646,
+    "roi_med": 0.08364035444377554,
+    "roi_med_se": 0.09932625975791384,
+    "roi_best": 0.08364035444377554,
+    "roi_best_se": 0.09932625975791384
+   }
+  ]
+ },
+ "nfl|spread (home covers)|PHASE": {
+  "n": 557,
+  "coverage": 0.7077509529860229,
+  "dates": 118,
+  "gain": -0.04195692153900398,
+  "gain_se": 0.012669283063213925,
+  "gain_z": -3.311704484749306,
+  "gain_lo": -0.06678871634290327,
+  "gain_hi": -0.01712512673510469,
+  "p_one_sided": 0.9995363527850043,
+  "ll_model": 0.7336192067671494,
+  "ll_market": 0.6916622852281453,
+  "mde80": 0.03150217233668143,
+  "n_for_sesoi": 552759.4820949968,
+  "c": 0.014230460134974053,
+  "c_se": 0.14908081227155176,
+  "c_z": 0.09545467265802905,
+  "roi_med": -0.049146129413187405,
+  "roi_med_se": 0.035923283815223916,
+  "roi_med_lo": -0.11955576569102627,
+  "roi_med_hi": 0.02126350686465147,
+  "roi_best": -0.049146129413187405,
+  "roi_best_se": 0.035923283815223916,
+  "roi_best_lo": -0.11955576569102627,
+  "roi_best_hi": 0.02126350686465147,
+  "ctl_roi_med": -0.032765980635178306,
+  "ctl_roi_best": -0.032765980635178306,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.08932324520655427,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-6%",
+    "n": 186.0,
+    "mean_edge": 0.028829220295604478,
+    "win_rate": 0.5053763440860215,
+    "mkt_implied": 0.4984406193310117,
+    "gap": 0.006935724755009809,
+    "roi_med": -0.018219287091370336,
+    "roi_med_se": 0.05935182336308702,
+    "roi_best": -0.018219287091370336,
+    "roi_best_se": 0.05935182336308702
+   },
+   {
+    "bucket": "6%-14%",
+    "n": 185.0,
+    "mean_edge": 0.09434872962167401,
+    "win_rate": 0.44324324324324327,
+    "mkt_implied": 0.49811301622217596,
+    "gap": -0.054869772978932696,
+    "roi_med": -0.1409454847509545,
+    "roi_med_se": 0.0635127524885761,
+    "roi_best": -0.1409454847509545,
+    "roi_best_se": 0.0635127524885761
+   },
+   {
+    "bucket": "14%+",
+    "n": 186.0,
+    "mean_edge": 0.2073014146831311,
+    "win_rate": 0.521505376344086,
+    "mkt_implied": 0.49959016871342254,
+    "gap": 0.021915207630663458,
+    "roi_med": 0.011232838681591866,
+    "roi_med_se": 0.07486542413421673,
+    "roi_best": 0.011232838681591866,
+    "roi_best_se": 0.07486542413421673
+   }
+  ]
+ },
+ "nfl|spread (home covers)|DQ": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nfl|spread (home covers)|COMBO": {
+  "n": 109,
+  "coverage": 0.13850063532401524,
+  "dates": 57,
+  "gain": -0.12793559216159564,
+  "gain_se": 0.05357911857184678,
+  "gain_z": -2.3877882946140807,
+  "gain_lo": -0.2329506645624153,
+  "gain_hi": -0.022920519760775956,
+  "p_one_sided": 0.9915249486564465,
+  "ll_model": 0.821072298229417,
+  "ll_market": 0.6931367060678214,
+  "mde80": 0.13322447832889703,
+  "n_for_sesoi": 1934615.017234736,
+  "c": 0.03980980823561042,
+  "c_se": 0.18854653316204228,
+  "c_z": 0.2111404944337891,
+  "roi_med": -0.055407158158870706,
+  "roi_med_se": 0.10085429521705748,
+  "roi_med_lo": -0.2530815767843034,
+  "roi_med_hi": 0.14226726046656196,
+  "roi_best": -0.055407158158870706,
+  "roi_best_se": 0.10085429521705748,
+  "roi_best_lo": -0.2530815767843034,
+  "roi_best_hi": 0.14226726046656196,
+  "ctl_roi_med": -0.030541463387901188,
+  "ctl_roi_best": -0.030541463387901188,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.25077420505721343,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-21%",
+    "n": 36.0,
+    "mean_edge": 0.1851908279932023,
+    "win_rate": 0.5277777777777778,
+    "mkt_implied": 0.4995225941619833,
+    "gap": 0.028255183615794488,
+    "roi_med": 0.022970317326238308,
+    "roi_med_se": 0.17821602197877018,
+    "roi_best": 0.022970317326238308,
+    "roi_best_se": 0.17821602197877018
+   },
+   {
+    "bucket": "21%-24%",
+    "n": 36.0,
+    "mean_edge": 0.22413072305430756,
+    "win_rate": 0.4444444444444444,
+    "mkt_implied": 0.5003481154887515,
+    "gap": -0.055903671044307046,
+    "roi_med": -0.1327509026593923,
+    "roi_med_se": 0.19286883513161865,
+    "roi_best": -0.1327509026593923,
+    "roi_best_se": 0.19286883513161865
+   },
+   {
+    "bucket": "24%+",
+    "n": 37.0,
+    "mean_edge": 0.29525784253659765,
+    "win_rate": 0.4864864864864865,
+    "mkt_implied": 0.4989084820639915,
+    "gap": -0.012421995577505007,
+    "roi_med": -0.05641295046819905,
+    "roi_med_se": 0.14074525410463273,
+    "roi_best": -0.05641295046819905,
+    "roi_best_se": 0.14074525410463273
+   }
+  ]
+ },
+ "nfl|total (over)|NONE": {
+  "n": 807,
+  "coverage": 1.0,
+  "dates": 164,
+  "gain": -0.07641376035968055,
+  "gain_se": 0.013802053972270462,
+  "gain_z": -5.536404980968956,
+  "gain_lo": -0.10346578614533065,
+  "gain_hi": -0.04936173457403044,
+  "p_one_sided": 0.9999999845628393,
+  "ll_model": 0.7687509694750723,
+  "ll_market": 0.6923372091153918,
+  "mde80": 0.0343188072020505,
+  "n_for_sesoi": 950468.8859116113,
+  "c": -0.10078901032311413,
+  "c_se": 0.09333145914019265,
+  "c_z": -1.0799039386250195,
+  "roi_med": -0.07122003381641483,
+  "roi_med_se": 0.03310232443961996,
+  "roi_med_lo": -0.13610058971806993,
+  "roi_med_hi": -0.0063394779147597086,
+  "roi_best": -0.07122003381641483,
+  "roi_best_se": 0.03310232443961996,
+  "roi_best_lo": -0.13610058971806993,
+  "roi_best_hi": -0.0063394779147597086,
+  "ctl_roi_med": -0.03427267798731755,
+  "ctl_roi_best": -0.03427267798731755,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.08230892971911503,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-8%",
+    "n": 269.0,
+    "mean_edge": 0.03975062861138168,
+    "win_rate": 0.48698884758364314,
+    "mkt_implied": 0.49967857047268577,
+    "gap": -0.012689722889042632,
+    "roi_med": -0.05777267711727364,
+    "roi_med_se": 0.06237483143469089,
+    "roi_best": -0.05777267711727364,
+    "roi_best_se": 0.06237483143469089
+   },
+   {
+    "bucket": "8%-17%",
+    "n": 269.0,
+    "mean_edge": 0.12448936308356211,
+    "win_rate": 0.44609665427509293,
+    "mkt_implied": 0.5000988665762149,
+    "gap": -0.05400221230112201,
+    "roi_med": -0.1374598252490335,
+    "roi_med_se": 0.06057022953958042,
+    "roi_best": -0.1374598252490335,
+    "roi_best_se": 0.06057022953958042
+   },
+   {
+    "bucket": "17%+",
+    "n": 269.0,
+    "mean_edge": 0.2425554189771783,
+    "win_rate": 0.5092936802973977,
+    "mkt_implied": 0.4998818135360661,
+    "gap": 0.009411866761331655,
+    "roi_med": -0.018427599082937316,
+    "roi_med_se": 0.05719276530834098,
+    "roi_best": -0.018427599082937316,
+    "roi_best_se": 0.05719276530834098
+   }
+  ]
+ },
+ "nfl|total (over)|EDGE": {
+  "n": 202,
+  "coverage": 0.2503097893432466,
+  "dates": 89,
+  "gain": -0.19867461556288057,
+  "gain_se": 0.04727631640252721,
+  "gain_z": -4.202413188694629,
+  "gain_lo": -0.2913361957118339,
+  "gain_hi": -0.10601303541392725,
+  "p_one_sided": 0.999986795773188,
+  "ll_model": 0.8906138474753567,
+  "ll_market": 0.691939231912476,
+  "mde80": 0.1175525607348839,
+  "n_for_sesoi": 2791358.1161363707,
+  "c": -0.05827610309111745,
+  "c_se": 0.11311090533699282,
+  "c_z": -0.5152120648092656,
+  "roi_med": -0.026943743509118583,
+  "roi_med_se": 0.06698597834659502,
+  "roi_med_lo": -0.1582362610684448,
+  "roi_med_hi": 0.10434877405020763,
+  "roi_best": -0.026943743509118583,
+  "roi_best_se": 0.06698597834659502,
+  "roi_best_lo": -0.1582362610684448,
+  "roi_best_hi": 0.10434877405020763,
+  "ctl_roi_med": -0.03701985320647504,
+  "ctl_roi_best": -0.03701985320647504,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.1665606351588085,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-23%",
+    "n": 67.0,
+    "mean_edge": 0.21436180527379364,
+    "win_rate": 0.5074626865671642,
+    "mkt_implied": 0.5009667590914011,
+    "gap": 0.006495927475763108,
+    "roi_med": -0.0226398111639822,
+    "roi_med_se": 0.12014601983802907,
+    "roi_best": -0.0226398111639822,
+    "roi_best_se": 0.12014601983802907
+   },
+   {
+    "bucket": "23%-27%",
+    "n": 67.0,
+    "mean_edge": 0.2485012320756056,
+    "win_rate": 0.6417910447761194,
+    "mkt_implied": 0.4998563300094453,
+    "gap": 0.14193471476667407,
+    "roi_med": 0.236301612509421,
+    "roi_med_se": 0.1084649830032634,
+    "roi_best": 0.236301612509421,
+    "roi_best_se": 0.1084649830032634
+   },
+   {
+    "bucket": "27%+",
+    "n": 68.0,
+    "mean_edge": 0.32115556498858927,
+    "win_rate": 0.36764705882352944,
+    "mkt_implied": 0.4987529024451646,
+    "gap": -0.1311058436216352,
+    "roi_med": -0.2905584835145052,
+    "roi_med_se": 0.11405833606499177,
+    "roi_best": -0.2905584835145052,
+    "roi_best_se": 0.11405833606499177
+   }
+  ]
+ },
+ "nfl|total (over)|SD": {
+  "n": 269,
+  "coverage": 0.3333333333333333,
+  "dates": 56,
+  "gain": -0.06612999500060934,
+  "gain_se": 0.023683203168889694,
+  "gain_z": -2.7922741078993,
+  "gain_lo": -0.11254907321163314,
+  "gain_hi": -0.019710916789585545,
+  "p_one_sided": 0.9973830501114073,
+  "ll_model": 0.7594968240983794,
+  "ll_market": 0.6933668290977699,
+  "mde80": 0.05888828467944422,
+  "n_for_sesoi": 932846.2894990742,
+  "c": -0.2169652488161687,
+  "c_se": 0.24882711848544967,
+  "c_z": -0.8719517797609181,
+  "roi_med": -0.09899289782043558,
+  "roi_med_se": 0.06687090679680177,
+  "roi_med_lo": -0.23005987514216705,
+  "roi_med_hi": 0.0320740795012959,
+  "roi_best": -0.09899289782043558,
+  "roi_best_se": 0.06687090679680177,
+  "roi_best_lo": -0.23005987514216705,
+  "roi_best_hi": 0.0320740795012959,
+  "ctl_roi_med": -0.03265291533410572,
+  "ctl_roi_best": -0.03265291533410572,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.1662745097502476,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-7%",
+    "n": 90.0,
+    "mean_edge": 0.037122291956023554,
+    "win_rate": 0.5333333333333333,
+    "mkt_implied": 0.49887745889016566,
+    "gap": 0.03445587444316767,
+    "roi_med": 0.03531475859711057,
+    "roi_med_se": 0.11462093987389081,
+    "roi_best": 0.03531475859711057,
+    "roi_best_se": 0.11462093987389081
+   },
+   {
+    "bucket": "7%-15%",
+    "n": 89.0,
+    "mean_edge": 0.10945981651987315,
+    "win_rate": 0.4044943820224719,
+    "mkt_implied": 0.4999723090458054,
+    "gap": -0.09547792702333352,
+    "roi_med": -0.2180074826288364,
+    "roi_med_se": 0.09977966212205033,
+    "roi_best": -0.2180074826288364,
+    "roi_best_se": 0.09977966212205033
+   },
+   {
+    "bucket": "15%+",
+    "n": 90.0,
+    "mean_edge": 0.21394908678522306,
+    "win_rate": 0.45555555555555555,
+    "mkt_implied": 0.49876888107379735,
+    "gap": -0.04321332551824181,
+    "roi_med": -0.11560835370522977,
+    "roi_med_se": 0.12580942432100103,
+    "roi_best": -0.11560835370522977,
+    "roi_best_se": 0.12580942432100103
+   }
+  ]
+ },
+ "nfl|total (over)|AGREE": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nfl|total (over)|PHASE": {
+  "n": 570,
+  "coverage": 0.7063197026022305,
+  "dates": 119,
+  "gain": -0.08078471427653071,
+  "gain_se": 0.016784222638968144,
+  "gain_z": -4.813134097075894,
+  "gain_lo": -0.11368179064890827,
+  "gain_hi": -0.047887637904153145,
+  "p_one_sided": 0.9999992570924152,
+  "ll_model": 0.7725856969456621,
+  "ll_market": 0.6918009826691314,
+  "mde80": 0.04173396959179429,
+  "n_for_sesoi": 992782.8041966221,
+  "c": -0.07775809896962327,
+  "c_se": 0.09789086665667494,
+  "c_z": -0.7943345648612778,
+  "roi_med": -0.06582827425027456,
+  "roi_med_se": 0.03582955575685278,
+  "roi_med_lo": -0.136054203533706,
+  "roi_med_hi": 0.004397655033156894,
+  "roi_best": -0.06582827425027456,
+  "roi_best_se": 0.03582955575685278,
+  "roi_best_lo": -0.136054203533706,
+  "roi_best_hi": 0.004397655033156894,
+  "ctl_roi_med": -0.0349839950412337,
+  "ctl_roi_best": -0.0349839950412337,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.08909019038941443,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 1.0,
+  "buckets": [
+   {
+    "bucket": "0%-8%",
+    "n": 190.0,
+    "mean_edge": 0.041262483342152545,
+    "win_rate": 0.45789473684210524,
+    "mkt_implied": 0.49981260423541796,
+    "gap": -0.04191786739331271,
+    "roi_med": -0.1156585252437094,
+    "roi_med_se": 0.06488138520126469,
+    "roi_best": -0.1156585252437094,
+    "roi_best_se": 0.06488138520126469
+   },
+   {
+    "bucket": "8%-18%",
+    "n": 190.0,
+    "mean_edge": 0.12924487672725435,
+    "win_rate": 0.4842105263157895,
+    "mkt_implied": 0.5000342964490846,
+    "gap": -0.015823770133295112,
+    "roi_med": -0.06347805232615113,
+    "roi_med_se": 0.06996504232920797,
+    "roi_best": -0.06347805232615113,
+    "roi_best_se": 0.06996504232920797
+   },
+   {
+    "bucket": "18%+",
+    "n": 190.0,
+    "mean_edge": 0.2522354348431946,
+    "win_rate": 0.5105263157894737,
+    "mkt_implied": 0.5003837422055492,
+    "gap": 0.010142573583924563,
+    "roi_med": -0.01834824518096313,
+    "roi_med_se": 0.06219888159238163,
+    "roi_best": -0.01834824518096313,
+    "roi_best_se": 0.06219888159238163
+   }
+  ]
+ },
+ "nfl|total (over)|DQ": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nfl|total (over)|COMBO": {
+  "n": 153,
+  "coverage": 0.1895910780669145,
+  "dates": 69,
+  "gain": -0.2115308499182751,
+  "gain_se": 0.054352236234114226,
+  "gain_z": -3.891851827533594,
+  "gain_lo": -0.31806123293713895,
+  "gain_hi": -0.10500046689941121,
+  "p_one_sided": 0.9999502590015847,
+  "ll_model": 0.9032756870725895,
+  "ll_market": 0.6917448371543145,
+  "mde80": 0.13514683539612501,
+  "n_for_sesoi": 2794494.068990858,
+  "c": -0.056171119324589354,
+  "c_se": 0.11945990361280957,
+  "c_z": -0.4702089791286771,
+  "roi_med": -0.018890862401667596,
+  "roi_med_se": 0.07110447329835547,
+  "roi_med_lo": -0.1582556300664443,
+  "roi_med_hi": 0.12047390526310911,
+  "roi_best": -0.018890862401667596,
+  "roi_best_se": 0.07110447329835547,
+  "roi_best_lo": -0.1582556300664443,
+  "roi_best_hi": 0.12047390526310911,
+  "ctl_roi_med": -0.037541065121699684,
+  "ctl_roi_best": -0.037541065121699684,
+  "ctl_shopping_worth": 0.0,
+  "roi_mde80": 0.17680127285636085,
+  "mono_gap_rho": -1.0,
+  "mono_roi_rho": -1.0,
+  "buckets": [
+   {
+    "bucket": "0%-23%",
+    "n": 51.0,
+    "mean_edge": 0.21557965002393498,
+    "win_rate": 0.5686274509803921,
+    "mkt_implied": 0.5012667024539157,
+    "gap": 0.06736074852647644,
+    "roi_med": 0.09401348189234315,
+    "roi_med_se": 0.12247641902729398,
+    "roi_best": 0.09401348189234315,
+    "roi_best_se": 0.12247641902729398
+   },
+   {
+    "bucket": "23%-29%",
+    "n": 51.0,
+    "mean_edge": 0.254650859223541,
+    "win_rate": 0.5490196078431373,
+    "mkt_implied": 0.5005291321161539,
+    "gap": 0.048490475726983395,
+    "roi_med": 0.056221944493245246,
+    "roi_med_se": 0.1329239283319,
+    "roi_best": 0.056221944493245246,
+    "roi_best_se": 0.1329239283319
+   },
+   {
+    "bucket": "29%+",
+    "n": 51.0,
+    "mean_edge": 0.3326193720853493,
+    "win_rate": 0.4117647058823529,
+    "mkt_implied": 0.4990450055187473,
+    "gap": -0.08728029963639439,
+    "roi_med": -0.20690801359059113,
+    "roi_med_se": 0.12891878885825137,
+    "roi_best": -0.20690801359059113,
+    "roi_best_se": 0.12891878885825137
+   }
+  ]
+ }
+}
\ No newline at end of file
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/frozen.json (+54/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/frozen.json b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/frozen.json
new file mode 100644
index 0000000..511f847
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/frozen.json
@@ -0,0 +1,54 @@
+{
+ "spec_version": "gates-v1-2026-11-05",
+ "label": "nfl",
+ "dev_seasons": [
+  2021,
+  2022,
+  2023
+ ],
+ "held_seasons": [
+  2024,
+  2025
+ ],
+ "thresholds": {
+  "version": "gates-v1-2026-11-05",
+  "label": "nfl",
+  "phase_min": 6,
+  "edge_q": 0.75,
+  "sd_q": 0.3333333333333333,
+  "markets": {
+   "moneyline (home wins)": {
+    "n_dev": 812,
+    "edge_min": 0.13347961586663665,
+    "sd_max": 8.413290498016469,
+    "agree_applicable": true,
+    "dq_share_flagged": null
+   },
+   "spread (home covers)": {
+    "n_dev": 787,
+    "edge_min": 0.16195412211431343,
+    "sd_max": 8.412773217948583,
+    "agree_applicable": true,
+    "dq_share_flagged": null
+   },
+   "total (over)": {
+    "n_dev": 807,
+    "edge_min": 0.2019791443510236,
+    "sd_max": 8.412959289810553,
+    "agree_applicable": false,
+    "dq_share_flagged": null
+   }
+  }
+ },
+ "survivors": [],
+ "dev_cells_tried": 14,
+ "dev_cells_not_applicable": [
+  "nfl|moneyline (home wins)|DQ",
+  "nfl|spread (home covers)|DQ",
+  "nfl|total (over)|AGREE",
+  "nfl|total (over)|DQ"
+ ],
+ "inputs_sha": "3da832264ef804d8",
+ "frozen_at": "2026-11-05T17:32:04",
+ "frozen_sha": "925f42329894aa52"
+}
\ No newline at end of file
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/garble_results.json (+16/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/garble_results.json b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/garble_results.json
new file mode 100644
index 0000000..3b1a1ee
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/garble_results.json
@@ -0,0 +1,16 @@
+{
+ "2024-10-20": {
+  "n_checked_before": 105,
+  "leak": false,
+  "n_changed_before": 0,
+  "power_ok": true,
+  "n_changed_after": 437
+ },
+ "2025-10-26": {
+  "n_checked_before": 392,
+  "leak": false,
+  "n_changed_before": 0,
+  "power_ok": true,
+  "n_changed_after": 151
+ }
+}
\ No newline at end of file
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_report.md (+28/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_report.md b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_report.md
new file mode 100644
index 0000000..1e5da64
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_report.md
@@ -0,0 +1,28 @@
+# HELD-OUT split (gates-v1-2026-11-05, nfl)
+
+verdict: INCONCLUSIVE; family of gate cells tried: 14; dev survivors: 0; any max-T-adjusted p < .05 over the family: False
+
+| market | gate | n | cover | LL gain | 95% CI | z | MDE80 | c (z) | ROI close [95% CI] | ROI best | ctl best | gap rho | p maxT | p Holm |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| moneyline (home wins) | NONE | 543 | 100% | -0.0398 | [-0.0638, -0.0158] | -3.25 | 0.0304 | +0.02 (+0.1) | -5.8% [-14.6%, +3.1%] | -5.8% | -6.5% | -0.50 | - | - |
+| moneyline (home wins) | EDGE | 157 | 29% | -0.1160 | [-0.1945, -0.0375] | -2.89 | 0.0996 | -0.01 (-0.1) | -8.2% [-28.3%, +11.9%] | -8.2% | -5.2% | +1.00 | 1.000 | - |
+| moneyline (home wins) | SD | 166 | 31% | -0.0256 | [-0.0592, +0.0080] | -1.50 | 0.0426 | +0.18 (+0.9) | -1.5% [-15.4%, +12.4%] | -1.5% | -2.6% | +1.00 | 1.000 | - |
+| moneyline (home wins) | AGREE | 268 | 49% | -0.0699 | [-0.1087, -0.0310] | -3.52 | 0.0493 | -0.01 (-0.1) | -11.2% [-23.0%, +0.5%] | -11.2% | -8.4% | +0.50 | 1.000 | - |
+| moneyline (home wins) | PHASE | 388 | 71% | -0.0507 | [-0.0799, -0.0215] | -3.41 | 0.0370 | -0.14 (-0.8) | -10.8% [-21.6%, +0.1%] | -10.8% | -8.7% | -0.50 | 1.000 | - |
+| moneyline (home wins) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| moneyline (home wins) | COMBO | 94 | 17% | -0.1469 | [-0.2467, -0.0471] | -2.89 | 0.1266 | -0.12 (-0.5) | -17.3% [-43.2%, +8.5%] | -17.3% | -9.5% | +0.50 | 1.000 | - |
+| spread (home covers) | NONE | 539 | 100% | -0.0326 | [-0.0591, -0.0061] | -2.41 | 0.0336 | +0.18 (+1.5) | +1.2% [-6.6%, +8.9%] | +1.2% | -4.4% | +0.50 | - | - |
+| spread (home covers) | EDGE | 155 | 29% | -0.0798 | [-0.1655, +0.0059] | -1.82 | 0.1087 | +0.21 (+1.5) | +7.5% [-7.5%, +22.5%] | +7.5% | -4.4% | +0.50 | 1.000 | - |
+| spread (home covers) | SD | 165 | 31% | -0.0067 | [-0.0524, +0.0391] | -0.29 | 0.0580 | +0.42 (+1.7) | +7.8% [-5.9%, +21.5%] | +7.8% | -4.3% | +0.50 | 0.991 | - |
+| spread (home covers) | AGREE | 267 | 50% | -0.0573 | [-0.1048, -0.0099] | -2.37 | 0.0602 | +0.17 (+1.3) | -0.4% [-9.9%, +9.0%] | -0.4% | -4.4% | +1.00 | 1.000 | - |
+| spread (home covers) | PHASE | 384 | 71% | -0.0443 | [-0.0754, -0.0133] | -2.80 | 0.0394 | +0.08 (+0.6) | -2.3% [-11.6%, +7.0%] | -2.3% | -4.5% | +0.50 | 1.000 | - |
+| spread (home covers) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| spread (home covers) | COMBO | 96 | 18% | -0.0958 | [-0.2059, +0.0143] | -1.70 | 0.1397 | +0.19 (+1.2) | +10.1% [-7.1%, +27.2%] | +10.1% | -4.4% | -0.50 | 1.000 | - |
+| total (over) | NONE | 541 | 100% | -0.0418 | [-0.0679, -0.0158] | -3.15 | 0.0330 | +0.11 (+0.9) | -1.0% [-9.2%, +7.2%] | -1.0% | -4.5% | +0.50 | - | - |
+| total (over) | EDGE | 104 | 19% | -0.1483 | [-0.2479, -0.0487] | -2.92 | 0.1264 | +0.07 (+0.5) | +1.0% [-14.0%, +16.0%] | +1.0% | -4.6% | +0.50 | 1.000 | - |
+| total (over) | SD | 166 | 31% | -0.0240 | [-0.0747, +0.0266] | -0.93 | 0.0643 | +0.26 (+1.1) | -2.0% [-19.6%, +15.7%] | -2.0% | -4.4% | +1.00 | 1.000 | - |
+| total (over) | AGREE | - | not applicable / degenerate | | | | | | | | | | | |
+| total (over) | PHASE | 385 | 71% | -0.0432 | [-0.0743, -0.0121] | -2.72 | 0.0395 | +0.11 (+0.8) | +0.3% [-8.5%, +9.1%] | +0.3% | -4.5% | -0.50 | 1.000 | - |
+| total (over) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| total (over) | COMBO | 79 | 15% | -0.1446 | [-0.2640, -0.0252] | -2.37 | 0.1515 | +0.08 (+0.5) | +1.7% [-16.0%, +19.5%] | +1.7% | -4.5% | n/a | 1.000 | - |
+
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_results.json (+1275/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_results.json b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_results.json
new file mode 100644
index 0000000..a259c20
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_results.json
@@ -0,0 +1,1275 @@
+{
+ "verdict": "INCONCLUSIVE",
+ "label": "nfl",
+ "n_family": 14,
+ "n_survivors": 0,
+ "any_strict": false,
+ "cells": {
+  "nfl|moneyline (home wins)|EDGE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|moneyline (home wins)|SD": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|moneyline (home wins)|AGREE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|moneyline (home wins)|PHASE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|moneyline (home wins)|COMBO": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|spread (home covers)|EDGE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|spread (home covers)|SD": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 0.9910022494376406,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|spread (home covers)|AGREE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|spread (home covers)|PHASE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|spread (home covers)|COMBO": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|total (over)|EDGE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|total (over)|SD": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|total (over)|PHASE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nfl|total (over)|COMBO": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  }
+ },
+ "results": {
+  "nfl|moneyline (home wins)|NONE": {
+   "n": 543,
+   "coverage": 1.0,
+   "dates": 115,
+   "gain": -0.03982730592409837,
+   "gain_se": 0.012238794255423286,
+   "gain_z": -3.254185428147874,
+   "gain_lo": -0.063815342664728,
+   "gain_hi": -0.01583926918346873,
+   "p_one_sided": 0.9994314098691521,
+   "ll_model": 0.6382432051095408,
+   "ll_market": 0.5984158991854424,
+   "mde80": 0.03043176191611,
+   "n_for_sesoi": 502868.02839210996,
+   "c": 0.015083800388753243,
+   "c_se": 0.1378352595119588,
+   "c_z": 0.1094335400256895,
+   "roi_med": -0.057573191649646624,
+   "roi_med_se": 0.04520881910708169,
+   "roi_med_lo": -0.14618247709952673,
+   "roi_med_hi": 0.031036093800233477,
+   "roi_best": -0.057573191649646624,
+   "roi_best_se": 0.04520881910708169,
+   "roi_best_lo": -0.14618247709952673,
+   "roi_best_hi": 0.031036093800233477,
+   "ctl_roi_med": -0.06516134756135139,
+   "ctl_roi_best": -0.06516134756135139,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.11241172870975862,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 181.0,
+     "mean_edge": 0.025256199409650633,
+     "win_rate": 0.4972375690607735,
+     "mkt_implied": 0.47560937620875415,
+     "gap": 0.021628192852019335,
+     "roi_med": -0.035414024702756265,
+     "roi_med_se": 0.09359640679235638,
+     "roi_best": -0.035414024702756265,
+     "roi_best_se": 0.09359640679235638
+    },
+    {
+     "bucket": "5%-12%",
+     "n": 181.0,
+     "mean_edge": 0.08118706046719865,
+     "win_rate": 0.5414364640883977,
+     "mkt_implied": 0.5088491912181405,
+     "gap": 0.0325872728702572,
+     "roi_med": -0.0034738323345859983,
+     "roi_med_se": 0.07312445508071534,
+     "roi_best": -0.0034738323345859983,
+     "roi_best_se": 0.07312445508071534
+    },
+    {
+     "bucket": "12%+",
+     "n": 181.0,
+     "mean_edge": 0.2024737808473437,
+     "win_rate": 0.39226519337016574,
+     "mkt_implied": 0.41197082801042895,
+     "gap": -0.019705634640263203,
+     "roi_med": -0.13383171791159765,
+     "roi_med_se": 0.08757562360718339,
+     "roi_best": -0.13383171791159765,
+     "roi_best_se": 0.08757562360718339
+    }
+   ]
+  },
+  "nfl|moneyline (home wins)|EDGE": {
+   "n": 157,
+   "coverage": 0.289134438305709,
+   "dates": 68,
+   "gain": -0.11598786946528275,
+   "gain_se": 0.040067204854926125,
+   "gain_z": -2.894833065726631,
+   "gain_lo": -0.19451959098093796,
+   "gain_hi": -0.03745614794962755,
+   "p_one_sided": 0.9981031989107864,
+   "ll_model": 0.7385200721681867,
+   "ll_market": 0.6225322027029038,
+   "mde80": 0.09962710487177381,
+   "n_for_sesoi": 1558312.9239456325,
+   "c": -0.009720939514816226,
+   "c_se": 0.17263726319727746,
+   "c_z": -0.056308466288114374,
+   "roi_med": -0.08202853016914685,
+   "roi_med_se": 0.1023228501333153,
+   "roi_med_lo": -0.2825813164304448,
+   "roi_med_hi": 0.11852425609215111,
+   "roi_best": -0.08202853016914685,
+   "roi_best_se": 0.1023228501333153,
+   "roi_best_lo": -0.2825813164304448,
+   "roi_best_hi": 0.11852425609215111,
+   "ctl_roi_med": -0.05162445662984423,
+   "ctl_roi_best": -0.05162445662984423,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.2544257668564885,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-18%",
+     "n": 52.0,
+     "mean_edge": 0.15536532418044785,
+     "win_rate": 0.38461538461538464,
+     "mkt_implied": 0.44128065601854904,
+     "gap": -0.05666527140316441,
+     "roi_med": -0.14927726819901027,
+     "roi_med_se": 0.17140322670288716,
+     "roi_best": -0.14927726819901027,
+     "roi_best_se": 0.17140322670288716
+    },
+    {
+     "bucket": "18%-22%",
+     "n": 52.0,
+     "mean_edge": 0.19821407357095452,
+     "win_rate": 0.4230769230769231,
+     "mkt_implied": 0.41292999102739497,
+     "gap": 0.010146932049528101,
+     "roi_med": -0.11594660339378647,
+     "roi_med_se": 0.15117026404541492,
+     "roi_best": -0.11594660339378647,
+     "roi_best_se": 0.15117026404541492
+    },
+    {
+     "bucket": "22%+",
+     "n": 53.0,
+     "mean_edge": 0.2882059267075582,
+     "win_rate": 0.39622641509433965,
+     "mkt_implied": 0.3629410890658243,
+     "gap": 0.03328532602851536,
+     "roi_med": 0.017229473325837255,
+     "roi_med_se": 0.19432057648632112,
+     "roi_best": 0.017229473325837255,
+     "roi_best_se": 0.19432057648632112
+    }
+   ]
+  },
+  "nfl|moneyline (home wins)|SD": {
+   "n": 166,
+   "coverage": 0.30570902394106814,
+   "dates": 34,
+   "gain": -0.02562828767043709,
+   "gain_se": 0.017137359459289004,
+   "gain_z": -1.4954630397593562,
+   "gain_lo": -0.059217512210643544,
+   "gain_hi": 0.007960936869769359,
+   "p_one_sided": 0.9326031805383896,
+   "ll_model": 0.6739837793228102,
+   "ll_market": 0.648355491652373,
+   "mde80": 0.04261204429552211,
+   "n_for_sesoi": 301420.5289612274,
+   "c": 0.1816543153112437,
+   "c_se": 0.20360661183794077,
+   "c_z": 0.8921827914696119,
+   "roi_med": -0.01509610575925989,
+   "roi_med_se": 0.0709190424126957,
+   "roi_med_lo": -0.15409742888814348,
+   "roi_med_hi": 0.12390521736962369,
+   "roi_best": -0.01509610575925989,
+   "roi_best_se": 0.0709190424126957,
+   "roi_best_lo": -0.15409742888814348,
+   "roi_best_hi": 0.12390521736962369,
+   "ctl_roi_med": -0.026299580706313278,
+   "ctl_roi_best": -0.026299580706313278,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.17634019895916786,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-4%",
+     "n": 55.0,
+     "mean_edge": 0.021272556306180707,
+     "win_rate": 0.43636363636363634,
+     "mkt_implied": 0.45659126182508764,
+     "gap": -0.020227625461451293,
+     "roi_med": -0.059135462559167545,
+     "roi_med_se": 0.15284367433570656,
+     "roi_best": -0.059135462559167545,
+     "roi_best_se": 0.15284367433570656
+    },
+    {
+     "bucket": "4%-12%",
+     "n": 55.0,
+     "mean_edge": 0.07812375372105292,
+     "win_rate": 0.5454545454545454,
+     "mkt_implied": 0.5310611726940747,
+     "gap": 0.014393372760470702,
+     "roi_med": 0.0005490261437164841,
+     "roi_med_se": 0.10149459346923251,
+     "roi_best": 0.0005490261437164841,
+     "roi_best_se": 0.10149459346923251
+    },
+    {
+     "bucket": "12%+",
+     "n": 56.0,
+     "mean_edge": 0.20275145973867906,
+     "win_rate": 0.48214285714285715,
+     "mkt_implied": 0.44508308354534404,
+     "gap": 0.03705977359751311,
+     "roi_med": 0.012791079407369075,
+     "roi_med_se": 0.16234498574038017,
+     "roi_best": 0.012791079407369075,
+     "roi_best_se": 0.16234498574038017
+    }
+   ]
+  },
+  "nfl|moneyline (home wins)|AGREE": {
+   "n": 268,
+   "coverage": 0.49355432780847147,
+   "dates": 86,
+   "gain": -0.06986879593737721,
+   "gain_se": 0.019834069585532122,
+   "gain_z": -3.522665665564807,
+   "gain_lo": -0.10874357232502017,
+   "gain_hi": -0.030994019549734256,
+   "p_one_sided": 0.999786385031407,
+   "ll_model": 0.6652499696299221,
+   "ll_market": 0.5953811736925448,
+   "mde80": 0.04931741402442562,
+   "n_for_sesoi": 651831.5633831721,
+   "c": -0.012993055766087959,
+   "c_se": 0.1449217438284985,
+   "c_z": -0.08965566810639568,
+   "roi_med": -0.11215766607520453,
+   "roi_med_se": 0.059999955598819855,
+   "roi_med_lo": -0.22975757904889144,
+   "roi_med_hi": 0.0054422468984823835,
+   "roi_best": -0.11215766607520453,
+   "roi_best_se": 0.059999955598819855,
+   "roi_best_lo": -0.22975757904889144,
+   "roi_best_hi": 0.0054422468984823835,
+   "ctl_roi_med": -0.0836562578806921,
+   "ctl_roi_best": -0.0836562578806921,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.14918988959646556,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-9%",
+     "n": 89.0,
+     "mean_edge": 0.057830009062542126,
+     "win_rate": 0.47191011235955055,
+     "mkt_implied": 0.456108000193672,
+     "gap": 0.015802112165878568,
+     "roi_med": -0.04673163583624747,
+     "roi_med_se": 0.09116710839241862,
+     "roi_best": -0.04673163583624747,
+     "roi_best_se": 0.09116710839241862
+    },
+    {
+     "bucket": "9%-18%",
+     "n": 89.0,
+     "mean_edge": 0.13502297115201617,
+     "win_rate": 0.30337078651685395,
+     "mkt_implied": 0.3869121315587196,
+     "gap": -0.08354134504186567,
+     "roi_med": -0.30450736697129305,
+     "roi_med_se": 0.11621506310461678,
+     "roi_best": -0.30450736697129305,
+     "roi_best_se": 0.11621506310461678
+    },
+    {
+     "bucket": "18%+",
+     "n": 90.0,
+     "mean_edge": 0.25315641943096673,
+     "win_rate": 0.4222222222222222,
+     "mkt_implied": 0.37584815834914453,
+     "gap": 0.04637406387307769,
+     "roi_med": 0.013355741574625437,
+     "roi_med_se": 0.13145513804416403,
+     "roi_best": 0.013355741574625437,
+     "roi_best_se": 0.13145513804416403
+    }
+   ]
+  },
+  "nfl|moneyline (home wins)|PHASE": {
+   "n": 388,
+   "coverage": 0.714548802946593,
+   "dates": 83,
+   "gain": -0.050730932209842025,
+   "gain_se": 0.014898419803231023,
+   "gain_z": -3.405121675980697,
+   "gain_lo": -0.07993183502417484,
+   "gain_hi": -0.02153002939550922,
+   "p_one_sided": 0.9996693271028172,
+   "ll_model": 0.6228149614048771,
+   "ll_market": 0.5720840291950351,
+   "mde80": 0.037044920840733936,
+   "n_for_sesoi": 532462.5501173425,
+   "c": -0.14250936965855457,
+   "c_se": 0.17155113604766115,
+   "c_z": -0.8307107311662567,
+   "roi_med": -0.10750415931644733,
+   "roi_med_se": 0.05558483478407012,
+   "roi_med_lo": -0.21645043549322476,
+   "roi_med_hi": 0.001442116860330106,
+   "roi_best": -0.10750415931644733,
+   "roi_best_se": 0.05558483478407012,
+   "roi_best_lo": -0.21645043549322476,
+   "roi_best_hi": 0.001442116860330106,
+   "ctl_roi_med": -0.08670309563853604,
+   "ctl_roi_best": -0.08670309563853604,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.13821169169059036,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 129.0,
+     "mean_edge": 0.025836028585752745,
+     "win_rate": 0.49612403100775193,
+     "mkt_implied": 0.4779938526765226,
+     "gap": 0.01813017833122932,
+     "roi_med": -0.07549210712608175,
+     "roi_med_se": 0.11727359497950092,
+     "roi_best": -0.07549210712608175,
+     "roi_best_se": 0.11727359497950092
+    },
+    {
+     "bucket": "5%-11%",
+     "n": 129.0,
+     "mean_edge": 0.07965758884754459,
+     "win_rate": 0.5348837209302325,
+     "mkt_implied": 0.5010422941314505,
+     "gap": 0.03384142679878199,
+     "roi_med": -0.01700225276515646,
+     "roi_med_se": 0.09215018481316051,
+     "roi_best": -0.01700225276515646,
+     "roi_best_se": 0.09215018481316051
+    },
+    {
+     "bucket": "11%+",
+     "n": 130.0,
+     "mean_edge": 0.19896443459396382,
+     "win_rate": 0.34615384615384615,
+     "mkt_implied": 0.3979340696886971,
+     "gap": -0.051780223534850955,
+     "roi_med": -0.2290757029908603,
+     "roi_med_se": 0.0954030019157983,
+     "roi_best": -0.2290757029908603,
+     "roi_best_se": 0.0954030019157983
+    }
+   ]
+  },
+  "nfl|moneyline (home wins)|DQ": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nfl|moneyline (home wins)|COMBO": {
+   "n": 94,
+   "coverage": 0.1731123388581952,
+   "dates": 43,
+   "gain": -0.14694245440867426,
+   "gain_se": 0.050921833959801044,
+   "gain_z": -2.885647334003608,
+   "gain_lo": -0.24674924896988432,
+   "gain_hi": -0.04713565984746422,
+   "p_one_sided": 0.9980469520758058,
+   "ll_model": 0.7173715735244398,
+   "ll_market": 0.5704291191157657,
+   "mde80": 0.1266171401410453,
+   "n_for_sesoi": 1506998.6166847278,
+   "c": -0.11665128217032963,
+   "c_se": 0.21567551761678183,
+   "c_z": -0.5408647372651672,
+   "roi_med": -0.17334197237965707,
+   "roi_med_se": 0.13180689355953393,
+   "roi_med_lo": -0.4316834837563436,
+   "roi_med_hi": 0.08499953899702942,
+   "roi_best": -0.17334197237965707,
+   "roi_best_se": 0.13180689355953393,
+   "roi_best_lo": -0.4316834837563436,
+   "roi_best_hi": 0.08499953899702942,
+   "ctl_roi_med": -0.09467534194690211,
+   "ctl_roi_best": -0.09467534194690211,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.3277378408357811,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-18%",
+     "n": 31.0,
+     "mean_edge": 0.15925881087390667,
+     "win_rate": 0.2903225806451613,
+     "mkt_implied": 0.3515860828505834,
+     "gap": -0.06126350220542209,
+     "roi_med": -0.20685537104915855,
+     "roi_med_se": 0.25103961023422633,
+     "roi_best": -0.20685537104915855,
+     "roi_best_se": 0.25103961023422633
+    },
+    {
+     "bucket": "18%-22%",
+     "n": 31.0,
+     "mean_edge": 0.20340198131351145,
+     "win_rate": 0.41935483870967744,
+     "mkt_implied": 0.36100255819576316,
+     "gap": 0.05835228051391428,
+     "roi_med": -0.012220750806933018,
+     "roi_med_se": 0.21707130826711055,
+     "roi_best": -0.012220750806933018,
+     "roi_best_se": 0.21707130826711055
+    },
+    {
+     "bucket": "22%+",
+     "n": 32.0,
+     "mean_edge": 0.3052645410714999,
+     "win_rate": 0.28125,
+     "mkt_implied": 0.3404101712211086,
+     "gap": -0.059160171221108615,
+     "roi_med": -0.296962050817154,
+     "roi_med_se": 0.21458721120608715,
+     "roi_best": -0.296962050817154,
+     "roi_best_se": 0.21458721120608715
+    }
+   ]
+  },
+  "nfl|spread (home covers)|NONE": {
+   "n": 539,
+   "coverage": 1.0,
+   "dates": 114,
+   "gain": -0.03258897357294599,
+   "gain_se": 0.013521038185344038,
+   "gain_z": -2.4102419596943676,
+   "gain_lo": -0.0590902084162203,
+   "gain_hi": -0.006087738729671676,
+   "p_one_sided": 0.9920290280087882,
+   "ll_model": 0.7263868733458204,
+   "ll_market": 0.6937978997728744,
+   "mde80": 0.03362006144785795,
+   "n_for_sesoi": 609236.2986174242,
+   "c": 0.17786978328481765,
+   "c_se": 0.12089457807063522,
+   "c_z": 1.4712800699870383,
+   "roi_med": 0.011579886949267735,
+   "roi_med_se": 0.03965616272503524,
+   "roi_med_lo": -0.06614619199180134,
+   "roi_med_hi": 0.0893059658903368,
+   "roi_best": 0.011579886949267735,
+   "roi_best_se": 0.03965616272503524,
+   "roi_best_lo": -0.06614619199180134,
+   "roi_best_hi": 0.0893059658903368,
+   "ctl_roi_med": -0.04400945674341336,
+   "ctl_roi_best": -0.04400945674341336,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.09860504861580012,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-6%",
+     "n": 180.0,
+     "mean_edge": 0.03210373485791994,
+     "win_rate": 0.5222222222222223,
+     "mkt_implied": 0.49967390156920216,
+     "gap": 0.022548320653020093,
+     "roi_med": -0.0007718156674548461,
+     "roi_med_se": 0.07469918823188676,
+     "roi_best": -0.0007718156674548461,
+     "roi_best_se": 0.07469918823188676
+    },
+    {
+     "bucket": "6%-14%",
+     "n": 179.0,
+     "mean_edge": 0.09723426530357196,
+     "win_rate": 0.5083798882681564,
+     "mkt_implied": 0.5006294303306783,
+     "gap": 0.0077504579374780835,
+     "roi_med": -0.03078934272219217,
+     "roi_med_se": 0.07119101897193474,
+     "roi_best": -0.03078934272219217,
+     "roi_best_se": 0.07119101897193474
+    },
+    {
+     "bucket": "14%+",
+     "n": 180.0,
+     "mean_edge": 0.2269824796150217,
+     "win_rate": 0.5555555555555556,
+     "mkt_implied": 0.4986239252566084,
+     "gap": 0.056931630298947156,
+     "roi_med": 0.06606543462816433,
+     "roi_med_se": 0.06894973388904772,
+     "roi_best": 0.06606543462816433,
+     "roi_best_se": 0.06894973388904772
+    }
+   ]
+  },
+  "nfl|spread (home covers)|EDGE": {
+   "n": 155,
+   "coverage": 0.287569573283859,
+   "dates": 66,
+   "gain": -0.07977267252875929,
+   "gain_se": 0.043732546551564125,
+   "gain_z": -1.8241030724040048,
+   "gain_lo": -0.16548846376982496,
+   "gain_hi": 0.005943118712306392,
+   "p_one_sided": 0.9659317544281194,
+   "ll_model": 0.7733695318192353,
+   "ll_market": 0.693596859290476,
+   "mde80": 0.10874097700046419,
+   "n_for_sesoi": 1832813.0122473997,
+   "c": 0.21457257970236168,
+   "c_se": 0.1387227864213139,
+   "c_z": 1.5467724174072237,
+   "roi_med": 0.07522524871250086,
+   "roi_med_se": 0.07650246631152861,
+   "roi_med_lo": -0.07471958525809522,
+   "roi_med_hi": 0.22517008268309693,
+   "roi_best": 0.07522524871250086,
+   "roi_best_se": 0.07650246631152861,
+   "roi_best_lo": -0.07471958525809522,
+   "roi_best_hi": 0.22517008268309693,
+   "ctl_roi_med": -0.0442617770360349,
+   "ctl_roi_best": -0.0442617770360349,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.1902233824836159,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-21%",
+     "n": 52.0,
+     "mean_edge": 0.1838443384991536,
+     "win_rate": 0.5,
+     "mkt_implied": 0.5004180602006689,
+     "gap": -0.0004180602006689238,
+     "roi_med": -0.042172400868053024,
+     "roi_med_se": 0.12719491879174794,
+     "roi_best": -0.042172400868053024,
+     "roi_best_se": 0.12719491879174794
+    },
+    {
+     "bucket": "21%-25%",
+     "n": 51.0,
+     "mean_edge": 0.22718639532966647,
+     "win_rate": 0.6078431372549019,
+     "mkt_implied": 0.49795638351436033,
+     "gap": 0.10988675374054158,
+     "roi_med": 0.1610214357945164,
+     "roi_med_se": 0.13796803485931594,
+     "roi_best": 0.1610214357945164,
+     "roi_best_se": 0.13796803485931594
+    },
+    {
+     "bucket": "25%+",
+     "n": 52.0,
+     "mean_edge": 0.30600660088763354,
+     "win_rate": 0.5769230769230769,
+     "mkt_implied": 0.4977027071096505,
+     "gap": 0.0792203698134264,
+     "roi_med": 0.10847663788569332,
+     "roi_med_se": 0.13551867441944565,
+     "roi_best": 0.10847663788569332,
+     "roi_best_se": 0.13551867441944565
+    }
+   ]
+  },
+  "nfl|spread (home covers)|SD": {
+   "n": 165,
+   "coverage": 0.30612244897959184,
+   "dates": 34,
+   "gain": -0.0066589305739709614,
+   "gain_se": 0.023344771995251423,
+   "gain_z": -0.28524290472082825,
+   "gain_lo": -0.05241468368466375,
+   "gain_hi": 0.03909682253672183,
+   "p_one_sided": 0.6122709740716685,
+   "ll_model": 0.7019948031246891,
+   "ll_market": 0.6953358725507182,
+   "mde80": 0.058046775566192664,
+   "n_for_sesoi": 555955.6453492704,
+   "c": 0.416791165878666,
+   "c_se": 0.2502831892845244,
+   "c_z": 1.6652783076247828,
+   "roi_med": 0.07786475449797738,
+   "roi_med_se": 0.06998231779033605,
+   "roi_med_lo": -0.05930058837108128,
+   "roi_med_hi": 0.21503009736703604,
+   "roi_best": 0.07786475449797738,
+   "roi_best_se": 0.06998231779033605,
+   "roi_best_lo": -0.05930058837108128,
+   "roi_best_hi": 0.21503009736703604,
+   "ctl_roi_med": -0.0426275444462911,
+   "ctl_roi_best": -0.0426275444462911,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.17401103318567057,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-6%",
+     "n": 55.0,
+     "mean_edge": 0.030487796386985143,
+     "win_rate": 0.5636363636363636,
+     "mkt_implied": 0.5007093228155266,
+     "gap": 0.062927040820837,
+     "roi_med": 0.07940413161745212,
+     "roi_med_se": 0.11215434209822842,
+     "roi_best": 0.07940413161745212,
+     "roi_best_se": 0.11215434209822842
+    },
+    {
+     "bucket": "6%-14%",
+     "n": 55.0,
+     "mean_edge": 0.09045033844755786,
+     "win_rate": 0.509090909090909,
+     "mkt_implied": 0.500864841166789,
+     "gap": 0.008226067924120062,
+     "roi_med": -0.02728560092905791,
+     "roi_med_se": 0.13530646490095036,
+     "roi_best": -0.02728560092905791,
+     "roi_best_se": 0.13530646490095036
+    },
+    {
+     "bucket": "14%+",
+     "n": 55.0,
+     "mean_edge": 0.2217126604595908,
+     "win_rate": 0.6181818181818182,
+     "mkt_implied": 0.5001579101230115,
+     "gap": 0.11802390805880669,
+     "roi_med": 0.18147573280553786,
+     "roi_med_se": 0.1323085060280849,
+     "roi_best": 0.18147573280553786,
+     "roi_best_se": 0.1323085060280849
+    }
+   ]
+  },
+  "nfl|spread (home covers)|AGREE": {
+   "n": 267,
+   "coverage": 0.49536178107606677,
+   "dates": 86,
+   "gain": -0.05734597457337476,
+   "gain_se": 0.024191271518340277,
+   "gain_z": -2.3705233736845415,
+   "gain_lo": -0.1047608667493217,
+   "gain_hi": -0.009931082397427814,
+   "p_one_sided": 0.9911185396185027,
+   "ll_model": 0.7516012061143084,
+   "ll_market": 0.6942552315409335,
+   "mde80": 0.0601515966303531,
+   "n_for_sesoi": 966063.2921072484,
+   "c": 0.16766597009822368,
+   "c_se": 0.12730244584206396,
+   "c_z": 1.3170679399690102,
+   "roi_med": -0.004017517429524315,
+   "roi_med_se": 0.04820812044686035,
+   "roi_med_lo": -0.0985054335053706,
+   "roi_med_hi": 0.09047039864632196,
+   "roi_best": -0.004017517429524315,
+   "roi_best_se": 0.04820812044686035,
+   "roi_best_lo": -0.0985054335053706,
+   "roi_best_hi": 0.09047039864632196,
+   "ctl_roi_med": -0.04355880591334575,
+   "ctl_roi_best": -0.04355880591334575,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.11986949149111825,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-11%",
+     "n": 89.0,
+     "mean_edge": 0.0674978407327394,
+     "win_rate": 0.47191011235955055,
+     "mkt_implied": 0.5011704201878705,
+     "gap": -0.029260307828319954,
+     "roi_med": -0.10173600169773048,
+     "roi_med_se": 0.09483900445087928,
+     "roi_best": -0.10173600169773048,
+     "roi_best_se": 0.09483900445087928
+    },
+    {
+     "bucket": "11%-21%",
+     "n": 89.0,
+     "mean_edge": 0.16428849187365438,
+     "win_rate": 0.48314606741573035,
+     "mkt_implied": 0.5006576009396337,
+     "gap": -0.01751153352390339,
+     "roi_med": -0.07302567506452676,
+     "roi_med_se": 0.09474997364112783,
+     "roi_best": -0.07302567506452676,
+     "roi_best_se": 0.09474997364112783
+    },
+    {
+     "bucket": "21%+",
+     "n": 89.0,
+     "mean_edge": 0.2750025709386253,
+     "win_rate": 0.6067415730337079,
+     "mkt_implied": 0.49785189929767687,
+     "gap": 0.10888967373603103,
+     "roi_med": 0.16270912447368427,
+     "roi_med_se": 0.09537247217978885,
+     "roi_best": 0.16270912447368427,
+     "roi_best_se": 0.09537247217978885
+    }
+   ]
+  },
+  "nfl|spread (home covers)|PHASE": {
+   "n": 384,
+   "coverage": 0.712430426716141,
+   "dates": 82,
+   "gain": -0.0443239927023508,
+   "gain_se": 0.015847444080710957,
+   "gain_z": -2.796917438333205,
+   "gain_lo": -0.07538498310054428,
+   "gain_hi": -0.013263002304157327,
+   "p_one_sided": 0.9974203642374965,
+   "ll_model": 0.737191510653132,
+   "ll_market": 0.6928675179507812,
+   "mde80": 0.039404669706687795,
+   "n_for_sesoi": 596247.5499621729,
+   "c": 0.07939967677963725,
+   "c_se": 0.13519492242911707,
+   "c_z": 0.5872977723794814,
+   "roi_med": -0.02316710603269335,
+   "roi_med_se": 0.047580756541737025,
+   "roi_med_lo": -0.11642538885449792,
+   "roi_med_hi": 0.07009117678911121,
+   "roi_best": -0.02316710603269335,
+   "roi_best_se": 0.047580756541737025,
+   "roi_best_lo": -0.11642538885449792,
+   "roi_best_hi": 0.07009117678911121,
+   "ctl_roi_med": -0.04485961998223378,
+   "ctl_roi_best": -0.04485961998223378,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.1183095511410291,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-7%",
+     "n": 128.0,
+     "mean_edge": 0.03258293612448378,
+     "win_rate": 0.5078125,
+     "mkt_implied": 0.4990494574975378,
+     "gap": 0.008763042502462182,
+     "roi_med": -0.028872408192311953,
+     "roi_med_se": 0.09187243538397494,
+     "roi_best": -0.028872408192311953,
+     "roi_best_se": 0.09187243538397494
+    },
+    {
+     "bucket": "7%-13%",
+     "n": 128.0,
+     "mean_edge": 0.09728384853734623,
+     "win_rate": 0.4921875,
+     "mkt_implied": 0.500016241757774,
+     "gap": -0.007828741757774038,
+     "roi_med": -0.06231523132629385,
+     "roi_med_se": 0.0851201826325261,
+     "roi_best": -0.06231523132629385,
+     "roi_best_se": 0.0851201826325261
+    },
+    {
+     "bucket": "13%+",
+     "n": 128.0,
+     "mean_edge": 0.22708693835580937,
+     "win_rate": 0.53125,
+     "mkt_implied": 0.4980822373724402,
+     "gap": 0.03316776262755983,
+     "roi_med": 0.021686321420525748,
+     "roi_med_se": 0.07565425452412157,
+     "roi_best": 0.021686321420525748,
+     "roi_best_se": 0.07565425452412157
+    }
+   ]
+  },
+  "nfl|spread (home covers)|DQ": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nfl|spread (home covers)|COMBO": {
+   "n": 96,
+   "coverage": 0.17810760667903525,
+   "dates": 43,
+   "gain": -0.09577181186643147,
+   "gain_se": 0.056174783617707454,
+   "gain_z": -1.7048897334113133,
+   "gain_lo": -0.20587438775713807,
+   "gain_hi": 0.014330764024275147,
+   "p_one_sided": 0.9558925042554788,
+   "ll_model": 0.7896013452776071,
+   "ll_market": 0.6938295334111756,
+   "mde80": 0.13967859946542957,
+   "n_for_sesoi": 1872970.6702678944,
+   "c": 0.19181064975676937,
+   "c_se": 0.15601979972667904,
+   "c_z": 1.229399410156852,
+   "roi_med": 0.10058856222798727,
+   "roi_med_se": 0.0872983929968411,
+   "roi_med_lo": -0.07051628804582129,
+   "roi_med_hi": 0.27169341250179585,
+   "roi_best": 0.10058856222798727,
+   "roi_best_se": 0.0872983929968411,
+   "roi_best_lo": -0.07051628804582129,
+   "roi_best_hi": 0.27169341250179585,
+   "ctl_roi_med": -0.04397113270408467,
+   "ctl_roi_best": -0.04397113270408467,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.2170674541866454,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-21%",
+     "n": 32.0,
+     "mean_edge": 0.18748672561719143,
+     "win_rate": 0.59375,
+     "mkt_implied": 0.49891332805996613,
+     "gap": 0.09483667194003387,
+     "roi_med": 0.14049576379739426,
+     "roi_med_se": 0.16184043860530894,
+     "roi_best": 0.14049576379739426,
+     "roi_best_se": 0.16184043860530894
+    },
+    {
+     "bucket": "21%-27%",
+     "n": 32.0,
+     "mean_edge": 0.23650149899317421,
+     "win_rate": 0.625,
+     "mkt_implied": 0.49538128411484483,
+     "gap": 0.12961871588515517,
+     "roi_med": 0.20038353368356565,
+     "roi_med_se": 0.1778121059972025,
+     "roi_best": 0.20038353368356565,
+     "roi_best_se": 0.1778121059972025
+    },
+    {
+     "bucket": "27%+",
+     "n": 32.0,
+     "mean_edge": 0.3214436203158785,
+     "win_rate": 0.5,
+     "mkt_implied": 0.4973535754060955,
+     "gap": 0.0026464245939045172,
+     "roi_med": -0.03911361079699814,
+     "roi_med_se": 0.16395513280570922,
+     "roi_best": -0.03911361079699814,
+     "roi_best_se": 0.16395513280570922
+    }
+   ]
+  },
+  "nfl|total (over)|NONE": {
+   "n": 541,
+   "coverage": 1.0,
+   "dates": 115,
+   "gain": -0.04183307157782192,
+   "gain_se": 0.013288727623402238,
+   "gain_z": -3.148011815980892,
+   "gain_lo": -0.06787897771969031,
+   "gain_hi": -0.015787165435953536,
+   "p_one_sided": 0.9991780747581134,
+   "ll_model": 0.7351692010992068,
+   "ll_market": 0.6933361295213849,
+   "mde80": 0.03304242123558966,
+   "n_for_sesoi": 590664.6662005892,
+   "c": 0.10616528564187838,
+   "c_se": 0.11480682681791694,
+   "c_z": 0.924729727181259,
+   "roi_med": -0.010078939668586716,
+   "roi_med_se": 0.04196427381727775,
+   "roi_med_lo": -0.0923289163504511,
+   "roi_med_hi": 0.07217103701327768,
+   "roi_best": -0.010078939668586716,
+   "roi_best_se": 0.04196427381727775,
+   "roi_best_lo": -0.0923289163504511,
+   "roi_best_hi": 0.07217103701327768,
+   "ctl_roi_med": -0.04486507249248439,
+   "ctl_roi_best": -0.04486507249248439,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.10434416684666112,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-8%",
+     "n": 180.0,
+     "mean_edge": 0.036583871450946374,
+     "win_rate": 0.5333333333333333,
+     "mkt_implied": 0.49954759003332455,
+     "gap": 0.033785743300008775,
+     "roi_med": 0.020865468348772072,
+     "roi_med_se": 0.08416114304735842,
+     "roi_best": 0.020865468348772072,
+     "roi_best_se": 0.08416114304735842
+    },
+    {
+     "bucket": "8%-16%",
+     "n": 180.0,
+     "mean_edge": 0.11458561932975554,
+     "win_rate": 0.4722222222222222,
+     "mkt_implied": 0.4985885743344295,
+     "gap": -0.02636635211220728,
+     "roi_med": -0.09604082385273834,
+     "roi_med_se": 0.06808392435791052,
+     "roi_best": -0.09604082385273834,
+     "roi_best_se": 0.06808392435791052
+    },
+    {
+     "bucket": "16%+",
+     "n": 181.0,
+     "mean_edge": 0.22711416485450428,
+     "win_rate": 0.5469613259668509,
+     "mkt_implied": 0.49989177134715224,
+     "gap": 0.04706955461969864,
+     "roi_med": 0.044634572541483564,
+     "roi_med_se": 0.06382284325325586,
+     "roi_best": 0.044634572541483564,
+     "roi_best_se": 0.06382284325325586
+    }
+   ]
+  },
+  "nfl|total (over)|EDGE": {
+   "n": 104,
+   "coverage": 0.1922365988909427,
+   "dates": 48,
+   "gain": -0.14832521971562168,
+   "gain_se": 0.050828482829501725,
+   "gain_z": -2.9181516240246927,
+   "gain_lo": -0.24794904606144508,
+   "gain_hi": -0.0487013933697983,
+   "p_one_sided": 0.9982394345646559,
+   "ll_model": 0.8407488292426452,
+   "ll_market": 0.6924236095270232,
+   "mde80": 0.12638502255555603,
+   "n_for_sesoi": 1661210.0883423144,
+   "c": 0.07141550283570729,
+   "c_se": 0.13661435908603634,
+   "c_z": 0.5227525372404783,
+   "roi_med": 0.009668938856918382,
+   "roi_med_se": 0.07654194385479765,
+   "roi_med_lo": -0.140353271098485,
+   "roi_med_hi": 0.15969114881232177,
+   "roi_best": 0.009668938856918382,
+   "roi_best_se": 0.07654194385479765,
+   "roi_best_lo": -0.140353271098485,
+   "roi_best_hi": 0.15969114881232177,
+   "ctl_roi_med": -0.04569197370277825,
+   "ctl_roi_best": -0.04569197370277825,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.19032154339495436,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-23%",
+     "n": 35.0,
+     "mean_edge": 0.21691844573929867,
+     "win_rate": 0.5428571428571428,
+     "mkt_implied": 0.5012389243473981,
+     "gap": 0.041618218509744676,
+     "roi_med": 0.03526943495887593,
+     "roi_med_se": 0.1576521520430379,
+     "roi_best": 0.03526943495887593,
+     "roi_best_se": 0.1576521520430379
+    },
+    {
+     "bucket": "23%-29%",
+     "n": 34.0,
+     "mean_edge": 0.25758692816166834,
+     "win_rate": 0.5,
+     "mkt_implied": 0.5005133713827457,
+     "gap": -0.0005133713827456532,
+     "roi_med": -0.04308296596170824,
+     "roi_med_se": 0.16234256459104213,
+     "roi_best": -0.04308296596170824,
+     "roi_best_se": 0.16234256459104213
+    },
+    {
+     "bucket": "29%+",
+     "n": 35.0,
+     "mean_edge": 0.31833829500865984,
+     "win_rate": 0.5428571428571428,
+     "mkt_implied": 0.497580982784063,
+     "gap": 0.04527616007307983,
+     "roi_med": 0.0353131502930553,
+     "roi_med_se": 0.15318078251794617,
+     "roi_best": 0.0353131502930553,
+     "roi_best_se": 0.15318078251794617
+    }
+   ]
+  },
+  "nfl|total (over)|SD": {
+   "n": 166,
+   "coverage": 0.3068391866913124,
+   "dates": 34,
+   "gain": -0.02404308394825324,
+   "gain_se": 0.025842106433314763,
+   "gain_z": -0.9303840617751545,
+   "gain_lo": -0.07469361255755017,
+   "gain_hi": 0.026607444661043693,
+   "p_one_sided": 0.8239138661203583,
+   "ll_model": 0.718650896594531,
+   "ll_market": 0.6946078126462776,
+   "mde80": 0.06425639764643716,
+   "n_for_sesoi": 685394.8499905112,
+   "c": 0.2553063061485426,
+   "c_se": 0.2379188299216853,
+   "c_z": 1.0730815473183886,
+   "roi_med": -0.01983569490148235,
+   "roi_med_se": 0.09010199806039439,
+   "roi_med_lo": -0.19643561109985536,
+   "roi_med_hi": 0.15676422129689066,
+   "roi_best": -0.01983569490148235,
+   "roi_best_se": 0.09010199806039439,
+   "roi_best_lo": -0.19643561109985536,
+   "roi_best_hi": 0.15676422129689066,
+   "ctl_roi_med": -0.04367720350888316,
+   "ctl_roi_best": -0.04367720350888316,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.22403861817717063,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-8%",
+     "n": 55.0,
+     "mean_edge": 0.033864961664548915,
+     "win_rate": 0.45454545454545453,
+     "mkt_implied": 0.4998002238383828,
+     "gap": -0.045254769292928265,
+     "roi_med": -0.12723067680379935,
+     "roi_med_se": 0.15474519733007325,
+     "roi_best": -0.12723067680379935,
+     "roi_best_se": 0.15474519733007325
+    },
+    {
+     "bucket": "8%-15%",
+     "n": 55.0,
+     "mean_edge": 0.11025687354174768,
+     "win_rate": 0.4727272727272727,
+     "mkt_implied": 0.4975540542933324,
+     "gap": -0.024826781566059664,
+     "roi_med": -0.09042318089051408,
+     "roi_med_se": 0.14231903496584325,
+     "roi_best": -0.09042318089051408,
+     "roi_best_se": 0.14231903496584325
+    },
+    {
+     "bucket": "15%+",
+     "n": 56.0,
+     "mean_edge": 0.22220255387465274,
+     "win_rate": 0.6071428571428571,
+     "mkt_implied": 0.50131474145022,
+     "gap": 0.10582811569263706,
+     "roi_med": 0.1549685146346637,
+     "roi_med_se": 0.11495514354072836,
+     "roi_best": 0.1549685146346637,
+     "roi_best_se": 0.11495514354072836
+    }
+   ]
+  },
+  "nfl|total (over)|AGREE": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nfl|total (over)|PHASE": {
+   "n": 385,
+   "coverage": 0.711645101663586,
+   "dates": 83,
+   "gain": -0.04319694894974906,
+   "gain_se": 0.015879490585940487,
+   "gain_z": -2.720298155407777,
+   "gain_lo": -0.07432075049819242,
+   "gain_hi": -0.01207314740130571,
+   "p_one_sided": 0.9967388461288555,
+   "ll_model": 0.736154141242129,
+   "ll_market": 0.69295719229238,
+   "mde80": 0.03948435334194102,
+   "n_for_sesoi": 600220.4511500308,
+   "c": 0.10708964989195349,
+   "c_se": 0.13550198756538978,
+   "c_z": 0.790317926814725,
+   "roi_med": 0.003137930156380172,
+   "roi_med_se": 0.04476592502928377,
+   "roi_med_lo": -0.08460328290101601,
+   "roi_med_hi": 0.09087914321377635,
+   "roi_best": 0.003137930156380172,
+   "roi_best_se": 0.04476592502928377,
+   "roi_best_lo": -0.08460328290101601,
+   "roi_best_hi": 0.09087914321377635,
+   "ctl_roi_med": -0.04521198781622648,
+   "ctl_roi_best": -0.04521198781622648,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.11131047258531408,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-8%",
+     "n": 128.0,
+     "mean_edge": 0.03750344802176946,
+     "win_rate": 0.5546875,
+     "mkt_implied": 0.49914475673627207,
+     "gap": 0.055542743263727934,
+     "roi_med": 0.061348462341007805,
+     "roi_med_se": 0.09541237263461678,
+     "roi_best": 0.061348462341007805,
+     "roi_best_se": 0.09541237263461678
+    },
+    {
+     "bucket": "8%-16%",
+     "n": 128.0,
+     "mean_edge": 0.11664162222396829,
+     "win_rate": 0.4765625,
+     "mkt_implied": 0.49932080830240644,
+     "gap": -0.022758308302406438,
+     "roi_med": -0.08973057357912982,
+     "roi_med_se": 0.07994640356821182,
+     "roi_best": -0.08973057357912982,
+     "roi_best_se": 0.07994640356821182
+    },
+    {
+     "bucket": "16%+",
+     "n": 129.0,
+     "mean_edge": 0.23067165507824688,
+     "win_rate": 0.5426356589147286,
+     "mkt_implied": 0.4996131963980213,
+     "gap": 0.04302246251670733,
+     "roi_med": 0.03752723526113165,
+     "roi_med_se": 0.07339221014069532,
+     "roi_best": 0.03752723526113165,
+     "roi_best_se": 0.07339221014069532
+    }
+   ]
+  },
+  "nfl|total (over)|DQ": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nfl|total (over)|COMBO": {
+   "n": 79,
+   "coverage": 0.14602587800369685,
+   "dates": 36,
+   "gain": -0.14457767124302925,
+   "gain_se": 0.06091995282508793,
+   "gain_z": -2.3732400394028144,
+   "gain_lo": -0.2639807787802016,
+   "gain_hi": -0.02517456370585691,
+   "p_one_sided": 0.9911835997565464,
+   "ll_model": 0.8381204382956771,
+   "ll_market": 0.6935427670526477,
+   "mde80": 0.15147746269958112,
+   "n_for_sesoi": 1812688.314766336,
+   "c": 0.08157546481166969,
+   "c_se": 0.16369087511491448,
+   "c_z": 0.4983507159724204,
+   "roi_med": 0.01725620953339557,
+   "roi_med_se": 0.09061212212388255,
+   "roi_med_lo": -0.1603435498294142,
+   "roi_med_hi": 0.19485596889620535,
+   "roi_best": 0.01725620953339557,
+   "roi_best_se": 0.09061212212388255,
+   "roi_best_lo": -0.1603435498294142,
+   "roi_best_hi": 0.19485596889620535,
+   "ctl_roi_med": -0.04454955193911963,
+   "ctl_roi_best": -0.04454955193911963,
+   "ctl_shopping_worth": 0.0,
+   "roi_mde80": 0.22530704166103394
+  }
+ }
+}
\ No newline at end of file
```

#### docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_scored.lock (+1/-0)

```diff
diff --git a/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_scored.lock b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_scored.lock
new file mode 100644
index 0000000..79d05e7
--- /dev/null
+++ b/docs/analysis/nfl_confidence_gated_eval_2026-11-05/held_scored.lock
@@ -0,0 +1 @@
+2026-11-05T17:32:07
\ No newline at end of file
```

#### mlb_core/eval/garble.py (+54/-0)

```diff
diff --git a/mlb_core/eval/garble.py b/mlb_core/eval/garble.py
new file mode 100644
index 0000000..fbfb016
--- /dev/null
+++ b/mlb_core/eval/garble.py
@@ -0,0 +1,54 @@
+"""Leakage 'garble' test for walk-forward replay loops.
+
+A replay is leak-free only if the prediction for a game does not depend on anything that happens at or after its kickoff. The
+test: take a cut-off day T, SCRAMBLE every post-kickoff field (final scores, box / play-by-play statistics) of every game on or
+after T -- including the games that are being predicted -- re-run the replay, and require the predictions for every game on or
+before T to be bit-for-bit identical. A POWER check requires predictions AFTER T to change (otherwise the scramble did nothing and
+the test proves nothing). Identifier / pre-game columns (ids, dates, teams, closing lines) are never touched.
+"""
+from __future__ import annotations
+
+from typing import Iterable, Sequence
+
+import numpy as np
+import pandas as pd
+
+
+def garble_columns(df: pd.DataFrame, cols: Iterable[str], mask: Sequence[bool], seed: int = 0) -> pd.DataFrame:
+    """Permute each listed column's values among the masked rows (independently per column, so row-level structure -- e.g. a
+    score matching its own play -- is destroyed while marginal distributions survive). Unmasked rows are untouched. MISSING values
+    stay where they are (only non-null cells are permuted): a replay legitimately skips games with no final score, so moving a NaN
+    onto a game would drop that game from the replay and masquerade as a leak (it did, on the first real-data NFL run)."""
+    out = df.copy()
+    base = np.asarray(mask, dtype=bool)
+    rng = np.random.default_rng(seed)
+    for c in cols:
+        if c not in out.columns:
+            continue
+        idx = np.flatnonzero(base & out[c].notna().to_numpy())
+        if len(idx) < 2:
+            continue
+        vals = out[c].to_numpy(copy=True)
+        vals[idx] = vals[rng.permutation(idx)]
+        out[c] = vals
+    return out
+
+
+def prediction_diff(a: pd.DataFrame, b: pd.DataFrame, key: str, cols: Sequence[str], date_col: str, upto: str,
+                    after: bool = False) -> pd.DataFrame:
+    """Rows (by `key`) whose any `cols` value differs between the two runs, restricted to games with date <= upto (or > upto when
+    after=True, used by the power check). NaN == NaN. Games present in only one run count as differences."""
+    m = a.merge(b, on=key, how="outer", suffixes=("_a", "_b"), indicator=True)
+    dates = m[f"{date_col}_a"].fillna(m[f"{date_col}_b"]).astype(str)
+    m = m[(dates > upto) if after else (dates <= upto)]
+    bad = m["_merge"] != "both"
+    for c in cols:
+        x, y = m[f"{c}_a"].astype(float), m[f"{c}_b"].astype(float)
+        bad = bad | ~((x == y) | (x.isna() & y.isna()))
+    return m[bad]
+
+
+def summarize(before: pd.DataFrame, after: pd.DataFrame, n_checked: int) -> dict:
+    """One cut-off: leak = any pre-cutoff prediction changed; power_ok = some post-cutoff prediction changed."""
+    return {"n_checked_before": int(n_checked), "leak": len(before) > 0, "n_changed_before": int(len(before)),
+            "power_ok": len(after) > 0, "n_changed_after": int(len(after))}
```

#### mlb_core/eval/gated_run.py (+114/-0)

```diff
diff --git a/mlb_core/eval/gated_run.py b/mlb_core/eval/gated_run.py
new file mode 100644
index 0000000..2d7b644
--- /dev/null
+++ b/mlb_core/eval/gated_run.py
@@ -0,0 +1,114 @@
+"""Two-stage driver for the confidence-gated evaluation (protocol in mlb_core.eval.gating), ONE model / sport at a time.
+
+A sport adapter builds a `GatedSource` (event frames, the records file they came from, its season split and its PHASE minimum) and calls:
+
+    run_dev(source, out_dir)    reads the DEV seasons only, freezes thresholds from features, screens every gate, writes
+                                out_dir/frozen.json, dev_results.json, dev_report.md
+    run_held(source, out_dir)   refuses to run unless frozen.json exists and is unedited and the records file is the one the
+                                thresholds were frozen on; scores the held-out seasons with exactly those thresholds and survivors;
+                                writes held_results.json, held_report.md and held_scored.lock. A second run is refused unless
+                                allow_rescore=True (and the report says so): re-scoring the held-out split after looking at it is how
+                                a forking-paths result gets manufactured.
+
+Nothing here imports a sport package; the family of cells (and so the max-T penalty) is the one source's own cells.
+UNVALIDATED research tool.
+"""
+from __future__ import annotations
+
+import hashlib
+import json
+import os
+import time
+from dataclasses import dataclass
+from typing import Callable, Dict, List, Tuple
+
+import pandas as pd
+
+from mlb_core.eval import gating as G
+
+
+@dataclass
+class GatedSource:
+    label: str                                         # names the cells, e.g. "nfl"; never interpreted
+    events_fn: Callable[[], Dict[str, pd.DataFrame]]   # market -> event frame with a `season` column (see gating.py)
+    records_path: str                                  # file the events were built from (its hash is frozen)
+    dev_seasons: List[int]
+    held_seasons: List[int]
+    phase_min: float
+
+
+def _strip(res: Dict[Tuple[str, str, str], dict]) -> Dict[str, dict]:
+    return {"|".join(k): {a: b for a, b in v.items() if a != "diffs"} for k, v in res.items()}
+
+
+def _sha(obj) -> str:
+    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]
+
+
+def _file_sha(path: str) -> str:
+    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
+
+
+def _jsonable(o):
+    import numpy as np
+    if isinstance(o, (np.floating, np.integer)):
+        return o.item()
+    if isinstance(o, np.bool_):
+        return bool(o)
+    raise TypeError(type(o))
+
+
+def run_dev(src: GatedSource, out_dir: str) -> Dict[str, object]:
+    dev, _held_unused = G.split_by_season(src.events_fn(), src.dev_seasons, src.held_seasons)
+    th = G.freeze_thresholds(src.label, dev, src.phase_min)           # features only
+    dev_res = G.run_split(src.label, dev, th)
+    surv = G.screen_dev(dev_res)
+    frozen: Dict[str, object] = {
+        "spec_version": G.SPEC_VERSION, "label": src.label, "dev_seasons": src.dev_seasons, "held_seasons": src.held_seasons,
+        "thresholds": th, "survivors": ["|".join(k) for k in surv], "dev_cells_tried": len(G.tried(dev_res)),
+        "dev_cells_not_applicable": ["|".join(k) for k, v in dev_res.items() if v.get("not_applicable")],
+        "inputs_sha": _file_sha(src.records_path)}
+    frozen["frozen_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
+    frozen["frozen_sha"] = _sha({k: v for k, v in frozen.items() if k != "frozen_at"})
+    os.makedirs(out_dir, exist_ok=True)
+    json.dump(frozen, open(os.path.join(out_dir, "frozen.json"), "w"), indent=1, default=_jsonable)
+    json.dump(_strip(dev_res), open(os.path.join(out_dir, "dev_results.json"), "w"), indent=1, default=_jsonable)
+    lines = [f"# DEV split ({G.SPEC_VERSION}, {src.label})", "",
+             f"gate cells tried on dev: {frozen['dev_cells_tried']}; survivors (dev gain > 0, c > 0, n >= {G.MIN_N_SCREEN}): "
+             f"{len(surv)}", "", G.render_table(src.label, dev_res), ""]
+    open(os.path.join(out_dir, "dev_report.md"), "w").write("\n".join(lines) + "\n")
+    print("\n".join(lines))
+    return frozen
+
+
+def run_held(src: GatedSource, out_dir: str, allow_rescore: bool = False, B: int = 4000) -> Dict[str, object]:
+    fz_path = os.path.join(out_dir, "frozen.json")
+    if not os.path.exists(fz_path):
+        raise SystemExit("frozen.json missing: run the dev stage first (thresholds must be frozen before held-out is scored)")
+    frozen = json.load(open(fz_path))
+    lock = os.path.join(out_dir, "held_scored.lock")
+    if os.path.exists(lock) and not allow_rescore:
+        raise SystemExit(f"held-out split already scored ({open(lock).read().strip()}); pass allow_rescore to repeat (it is flagged)")
+    check = {k: v for k, v in frozen.items() if k not in ("frozen_at", "frozen_sha")}
+    if _sha(check) != frozen["frozen_sha"]:
+        raise SystemExit("frozen.json was edited after freezing")
+    if _file_sha(src.records_path) != frozen["inputs_sha"]:
+        raise SystemExit("records file differs from the one the thresholds were frozen on")
+    if src.label != frozen["label"] or list(src.dev_seasons) != list(frozen["dev_seasons"]) \
+            or list(src.held_seasons) != list(frozen["held_seasons"]):
+        raise SystemExit("label / season split differs from the frozen one")
+    _dev_unused, held = G.split_by_season(src.events_fn(), src.dev_seasons, src.held_seasons)
+    held_res = G.run_split(src.label, held, frozen["thresholds"])
+    surv = [tuple(s.split("|")) for s in frozen["survivors"]]
+    conf = G.confirm(held_res, surv, B=B)
+    v = G.verdict(conf, held_res)
+    open(lock, "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + (" (re-score)" if allow_rescore else ""))
+    json.dump({"verdict": v, "label": src.label, "n_family": conf["n_family"], "n_survivors": conf["n_survivors"],
+               "any_strict": conf["any_strict"], "cells": {"|".join(k): c for k, c in conf["cells"].items()},
+               "results": _strip(held_res)}, open(os.path.join(out_dir, "held_results.json"), "w"), indent=1, default=_jsonable)
+    lines = [f"# HELD-OUT split ({G.SPEC_VERSION}, {src.label})" + (" -- RE-SCORED, not a clean single look" if allow_rescore else ""),
+             "", f"verdict: {v}; family of gate cells tried: {conf['n_family']}; dev survivors: {conf['n_survivors']}; "
+             f"any max-T-adjusted p < .05 over the family: {conf['any_strict']}", "", G.render_table(src.label, held_res, conf), ""]
+    open(os.path.join(out_dir, "held_report.md"), "w").write("\n".join(lines) + "\n")
+    print("\n".join(lines))
+    return {"verdict": v, "conf": conf}
```

#### mlb_core/eval/gating.py (+357/-0)

```diff
diff --git a/mlb_core/eval/gating.py b/mlb_core/eval/gating.py
new file mode 100644
index 0000000..405a213
--- /dev/null
+++ b/mlb_core/eval/gating.py
@@ -0,0 +1,357 @@
+"""Confidence-gated scoring of a probability model against the closing line: "does the model beat the market WHEN it is confident?"
+
+Sport-agnostic: nothing here imports a sport package. A sport's adapter supplies event frames (see below) and its own PHASE minimum;
+the label strings ("nfl", "nba", ...) only name cells and are never interpreted.
+
+This is a garden of forking paths, so the protocol is fixed in code BEFORE any outcome is looked at (PRE-REGISTRATION):
+
+  1. Gates are the small closed family in GATES below; every gate has exactly ONE threshold.
+       EDGE   |p_model - p_mkt| >= the DEV 75th percentile of that statistic (per market)
+       SD     Kalman rating uncertainty (c_sd) <= the DEV 33rd percentile (per market)
+       AGREE  the Kalman-only margin/total, the feature-side margin/total and the blended prediction are all on the same side of
+              the market line AND that side is the side the model bets (not applicable where the model has one variant)
+       PHASE  games already played this season >= phase_min  (a constant the sport adapter fixes up front, not fitted)
+       DQ     no dropped box-score game in either team's last 10  (declared degenerate when it removes < 2% of games)
+       COMBO  EDGE & AGREE & PHASE (AGREE omitted where not applicable)
+  2. Thresholds come from freeze_thresholds(), which reads DEV-split FEATURES only (never y) and returns a JSON-able dict that
+     is frozen before the held-out split is scored. Seasons: chronological, earlier = DEV, later = HELD-OUT.
+  3. Screen on DEV: a cell advances only if its DEV paired log-loss gain > 0, DEV blend c > 0 and n >= MIN_N_SCREEN. The held-out
+     split is then scored ONCE, for every cell (an exhibit) and, as the confirmatory family, for the survivors only.
+  4. Multiplicity: Holm over the confirmatory family; AND a Westfall-Young style max-statistic sign-flip over the WHOLE family of
+     gates tried (date-clustered, so overlapping gates are handled), which is the honest penalty for every fork.
+
+Event frame = mlb_core.eval.market_scoring's (date, p_model, p_mkt, y, dec_*) plus the confidence inputs, all pre-game:
+    c_kal c_feat c_mu   Kalman-only / feature-side / blended expected margin (ML, spread) or total, on the line's scale
+    c_line              the market's line on that scale (home margin the market implies, or the total line)
+    c_sd                Kalman rating sd of that quantity     c_phase  games played this season     c_dq  1 = hole in recent data
+UNVALIDATED research tool: nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import math
+from typing import Dict, Iterable, List, Optional, Sequence, Tuple
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.eval import market_scoring as ms
+
+SPEC_VERSION = "gates-v1-2026-11-05"
+GATES = ("EDGE", "SD", "AGREE", "PHASE", "DQ", "COMBO")
+EDGE_Q = 0.75            # EDGE: keep the top quartile of dev |edge|
+SD_Q = 1.0 / 3.0         # SD: keep the lowest tercile of dev Kalman sd
+DQ_DEGENERATE = 0.98     # a gate that keeps more than this share of games is not a gate
+MIN_N_SCREEN = 100       # dev cells smaller than this do not advance
+SESOI = 0.001            # nats / game: the paired log-loss gain that is roughly break-even against a ~4.5% two-way vig
+Z_ONE_SIDED_05, Z_POWER_80 = 1.6449, 0.8416
+EPS = 1e-6
+
+
+# ---------------------------------------------------------------------------------------------------- features
+def derive_conf(df: pd.DataFrame) -> pd.DataFrame:
+    """Add edge and the agreement flag (1 / 0 / NaN where not applicable) from the c_* inputs. No outcomes are used."""
+    d = df.copy()
+    d["edge"] = (d["p_model"] - d["p_mkt"]).abs()
+    bet = np.sign(d["p_model"] - d["p_mkt"])
+    s_mu = np.sign(d["c_mu"] - d["c_line"])
+    s_k = np.sign(d["c_kal"] - d["c_line"])
+    s_f = np.sign(d["c_feat"] - d["c_line"])
+    ok = d[["c_mu", "c_line", "c_kal", "c_feat"]].notna().all(axis=1) & (bet != 0)
+    d["agree"] = np.where(ok, ((s_mu == bet) & (s_k == bet) & (s_f == bet)).astype(float), np.nan)
+    return d
+
+
+def freeze_thresholds(label: str, dev: Dict[str, pd.DataFrame], phase_min: float) -> Dict[str, object]:
+    """Thresholds from DEV FEATURES ONLY (the y column is never read here; a test pins that)."""
+    per: Dict[str, dict] = {}
+    for market, df in dev.items():
+        d = derive_conf(df)
+        per[market] = {
+            "n_dev": int(len(d)),
+            "edge_min": float(d["edge"].quantile(EDGE_Q)),
+            "sd_max": float(d["c_sd"].quantile(SD_Q)) if d["c_sd"].notna().any() else None,
+            "agree_applicable": bool(d["agree"].notna().mean() > 0.5),
+            "dq_share_flagged": float(d["c_dq"].mean()) if d["c_dq"].notna().any() else None,
+        }
+    return {"version": SPEC_VERSION, "label": label, "phase_min": phase_min, "edge_q": EDGE_Q, "sd_q": SD_Q,
+            "markets": per}
+
+
+def gate_masks(df: pd.DataFrame, th: Dict[str, object], market: str) -> Dict[str, Optional[pd.Series]]:
+    """Boolean mask per gate for one market; None = gate not applicable / degenerate on this market (not tried)."""
+    d = derive_conf(df)
+    m = th["markets"][market]
+    out: Dict[str, Optional[pd.Series]] = {}
+    out["EDGE"] = d["edge"] >= m["edge_min"]
+    out["SD"] = (d["c_sd"] <= m["sd_max"]) if m["sd_max"] is not None else None
+    out["AGREE"] = (d["agree"] == 1.0) if m["agree_applicable"] else None
+    out["PHASE"] = d["c_phase"] >= th["phase_min"]
+    dq_ok = m["dq_share_flagged"] is not None and (1.0 - m["dq_share_flagged"]) < DQ_DEGENERATE
+    out["DQ"] = (d["c_dq"] == 0.0) if dq_ok else None
+    combo = out["EDGE"] & out["PHASE"]
+    if out["AGREE"] is not None:
+        combo = combo & out["AGREE"]
+    out["COMBO"] = combo
+    return out
+
+
+# ---------------------------------------------------------------------------------------------------- statistics
+def normal_sf(z: float) -> float:
+    return 0.5 * math.erfc(z / math.sqrt(2.0)) if np.isfinite(z) else float("nan")
+
+
+def mde(se: float) -> float:
+    """Minimum detectable true mean (one-sided alpha 0.05, power 80%) for an estimator with standard error se."""
+    return (Z_ONE_SIDED_05 + Z_POWER_80) * se
+
+
+def n_needed(n: int, se: float, target: float) -> float:
+    """Games needed (same coverage) for the MDE to fall to `target`, assuming se ~ 1/sqrt(n)."""
+    return float(n * (mde(se) / target) ** 2) if target > 0 and np.isfinite(se) else float("nan")
+
+
+def blend_c_offset(df: pd.DataFrame, iters: int = 50) -> Dict[str, float]:
+    """Logistic fit  y ~ logit(p_mkt) + c * (logit(p_model) - logit(p_mkt))  with the market coefficient FIXED at 1 (offset), so c is
+    identified in every market including spread / total where p_mkt ~ 0.5. c > 0: the model adds information; c < 0: noise.
+    Date-clustered robust SE."""
+    lm = ms._logit(df["p_model"])
+    lk = ms._logit(df["p_mkt"])
+    x = lm - lk
+    y = df["y"].to_numpy(dtype=float)
+    c = 0.0
+    for _ in range(iters):
+        p = 1 / (1 + np.exp(-(lk + c * x)))
+        w = np.clip(p * (1 - p), 1e-9, None)
+        h = float((w * x * x).sum())
+        if h <= 0:
+            return {"c": float("nan"), "se_c": float("nan"), "z_c": float("nan"), "n": int(len(y))}
+        step = float((x * (y - p)).sum() / h)
+        c += step
+        if abs(step) < 1e-9:
+            break
+    p = 1 / (1 + np.exp(-(lk + c * x)))
+    w = np.clip(p * (1 - p), 1e-9, None)
+    h = float((w * x * x).sum())
+    sc = pd.Series(x * (y - p)).groupby(np.asarray(df["date"])).sum().to_numpy()
+    g = len(sc)
+    var = float((sc ** 2).sum()) * (g / (g - 1) if g > 1 else 1.0) / (h * h)
+    se = math.sqrt(max(var, 0.0))
+    return {"c": float(c), "se_c": se, "z_c": float(c / se) if se > 0 else float("nan"), "n": int(len(y))}
+
+
+def model_roi(df: pd.DataFrame) -> Dict[str, float]:
+    """Flat 1u on the side the model prefers over the market: ROI at the median (close) and best available price, with
+    date-clustered SE and 95% CI, plus the both-sides no-model control at the same prices."""
+    d = ms._side_frame(df)
+    out: Dict[str, float] = {}
+    for kind in ("med", "best"):
+        col = f"dec_{kind}"
+        if col in d and d[col].notna().any():
+            r = ms.clustered_mean(d["win"] * d[col] - 1.0, d["date"])
+            out[f"roi_{kind}"], out[f"roi_{kind}_se"] = r["mean"], r["se"]
+            out[f"roi_{kind}_lo"], out[f"roi_{kind}_hi"] = r["mean"] - 1.96 * r["se"], r["mean"] + 1.96 * r["se"]
+    ctl = ms.line_shop_control(df)
+    for k in ("roi_med", "roi_best", "shopping_worth"):
+        if k in ctl:
+            out[f"ctl_{k}"] = ctl[k]
+    return out
+
+
+def evaluate_cell(sub: pd.DataFrame, n_all: int) -> Dict[str, object]:
+    """Everything the protocol asks for on one (label, market, gate) subset."""
+    n = len(sub)
+    out: Dict[str, object] = {"n": int(n), "coverage": float(n / n_all) if n_all else float("nan"),
+                              "dates": int(sub["date"].nunique()) if n else 0}
+    if n < 10:
+        out["too_small"] = True
+        return out
+    ll = ms.paired_logloss(sub)
+    out.update({"gain": ll["mean"], "gain_se": ll["se"], "gain_z": ll["z"], "gain_lo": ll["mean"] - 1.96 * ll["se"],
+                "gain_hi": ll["mean"] + 1.96 * ll["se"], "p_one_sided": normal_sf(ll["z"]),
+                "ll_model": ll["ll_model"], "ll_market": ll["ll_market"], "mde80": mde(ll["se"]),
+                "n_for_sesoi": n_needed(n, ll["se"], SESOI)})
+    try:
+        b = blend_c_offset(sub)
+        out.update({"c": b["c"], "c_se": b["se_c"], "c_z": b["z_c"]})
+    except Exception:   # noqa: BLE001 - a degenerate subset must not kill the report
+        out.update({"c": float("nan"), "c_se": float("nan"), "c_z": float("nan")})
+    out.update(model_roi(sub))
+    if "roi_med_se" in out:
+        out["roi_mde80"] = mde(out["roi_med_se"])
+    # edge-bucket monotonicity inside the subset, buckets = subset edge terciles (fixed cut points would leave empty bins)
+    e = (sub["p_model"] - sub["p_mkt"]).abs()
+    cuts = sorted(set(float(x) for x in e.quantile([1 / 3, 2 / 3]).to_numpy()))
+    edges = [0.0] + [c for c in cuts if c > 0] + [1.0]
+    if len(edges) >= 4 and n >= 90:
+        eb = ms.edge_buckets(sub, edges)
+        out["mono_gap_rho"] = eb["monotonic"].get("gap_spearman", float("nan"))
+        out["mono_roi_rho"] = eb["monotonic"].get("roi_med_spearman", float("nan"))
+        out["buckets"] = [{k: (float(v) if not isinstance(v, str) else v) for k, v in r.items()}
+                          for r in eb["table"].to_dict("records")]
+    return out
+
+
+def cell_diffs(sub: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
+    """(dates, d_i = ll_market - ll_model) for the sign-flip family."""
+    d = ms._ll(sub["p_mkt"], sub["y"]) - ms._ll(sub["p_model"], sub["y"])
+    return np.asarray(sub["date"]).astype(str), np.asarray(d, dtype=float)
+
+
+# ---------------------------------------------------------------------------------------------------- multiplicity
+def holm(pvals: Dict[object, float]) -> Dict[object, float]:
+    """Holm step-down adjusted p-values."""
+    items = sorted(((p, k) for k, p in pvals.items() if np.isfinite(p)), key=lambda t: t[0])
+    m = len(items)
+    adj: Dict[object, float] = {k: float("nan") for k in pvals}
+    run = 0.0
+    for i, (p, k) in enumerate(items):
+        run = max(run, min(1.0, (m - i) * p))
+        adj[k] = run
+    return adj
+
+
+def maxt_signflip(cells: Dict[object, Tuple[np.ndarray, np.ndarray]], B: int = 4000, seed: int = 20261105
+                  ) -> Dict[object, Dict[str, float]]:
+    """Max-statistic sign-flip over the whole family. One random +-1 per game DAY is shared by every cell (so cells that overlap in
+    games stay dependent); each cell's date-clustered z is recomputed on the flipped data; the adjusted p-value of a cell is the share
+    of flips whose MAXIMUM z over all cells reaches its observed z. Null: paired differences are symmetric about 0 within a day."""
+    days = sorted({str(x) for dates, _ in cells.values() for x in dates})
+    pos = {d: i for i, d in enumerate(days)}
+    rng = np.random.default_rng(seed)
+    eps = rng.choice(np.array([-1.0, 1.0]), size=(B, len(days)))
+    zobs: Dict[object, float] = {}
+    zflip: Dict[object, np.ndarray] = {}
+    for key, (dates, d) in cells.items():
+        n = len(d)
+        if n < 10:
+            continue
+        idx = np.array([pos[str(x)] for x in dates])
+        s = np.bincount(idx, weights=d, minlength=len(days))
+        cnt = np.bincount(idx, minlength=len(days)).astype(float)
+        present = cnt > 0
+        g = int(present.sum())
+        if g < 2:
+            continue
+        corr = g / (g - 1)
+
+        def zstat(sv: np.ndarray) -> np.ndarray:        # sv: (R, D) cluster sums
+            m = sv.sum(axis=1) / n
+            r = (sv - cnt[None, :] * m[:, None])[:, present]
+            se = np.sqrt(corr * (r ** 2).sum(axis=1)) / n
+            return np.where(se > 0, m / np.where(se > 0, se, 1.0), np.nan)
+
+        zobs[key] = float(zstat(s[None, :])[0])
+        zflip[key] = zstat(eps * s[None, :])
+    if not zflip:
+        return {}
+    mat = np.vstack(list(zflip.values()))
+    mx = np.nanmax(mat, axis=0)
+    out = {}
+    for key, z in zobs.items():
+        out[key] = {"z": z, "p_maxt": float((1 + (mx >= z).sum()) / (B + 1)),
+                    "p_single_flip": float((1 + (zflip[key] >= z).sum()) / (B + 1))}
+    return out
+
+
+# ---------------------------------------------------------------------------------------------------- the protocol
+def split_by_season(events: Dict[str, pd.DataFrame], dev_seasons: Iterable[int], held_seasons: Iterable[int]
+                    ) -> Tuple[Dict[str, pd.DataFrame], Dict[str, pd.DataFrame]]:
+    dev_s, held_s = set(dev_seasons), set(held_seasons)
+    if dev_s & held_s or (dev_s and held_s and max(dev_s) >= min(held_s)):
+        raise ValueError("dev seasons must all precede held-out seasons")
+    dev = {k: v[v["season"].isin(dev_s)].reset_index(drop=True) for k, v in events.items()}
+    held = {k: v[v["season"].isin(held_s)].reset_index(drop=True) for k, v in events.items()}
+    return dev, held
+
+
+def run_split(label: str, events: Dict[str, pd.DataFrame], th: Dict[str, object]) -> Dict[Tuple[str, str, str], dict]:
+    """Evaluate the ungated baseline and every applicable gate on every market of one split. Key = (label, market, gate)."""
+    res: Dict[Tuple[str, str, str], dict] = {}
+    for market, df in events.items():
+        if len(df) == 0:
+            continue
+        d = derive_conf(df).reset_index(drop=True)
+        masks = gate_masks(d, th, market)
+        res[(label, market, "NONE")] = dict(evaluate_cell(d, len(d)), diffs=cell_diffs(d))
+        for g in GATES:
+            m = masks[g]
+            if m is None:
+                res[(label, market, g)] = {"n": 0, "not_applicable": True}
+                continue
+            sub = d[m.fillna(False).to_numpy()]
+            res[(label, market, g)] = dict(evaluate_cell(sub, len(d)), diffs=cell_diffs(sub))
+    return res
+
+
+def tried(res: Dict[Tuple[str, str, str], dict]) -> List[Tuple[str, str, str]]:
+    return [k for k, v in res.items() if k[2] != "NONE" and not v.get("not_applicable")]
+
+
+def screen_dev(dev_res: Dict[Tuple[str, str, str], dict]) -> List[Tuple[str, str, str]]:
+    """Pre-registered advancement rule."""
+    out = []
+    for k in tried(dev_res):
+        v = dev_res[k]
+        if v.get("n", 0) >= MIN_N_SCREEN and v.get("gain", -1) > 0 and v.get("c", -1) > 0:
+            out.append(k)
+    return out
+
+
+def confirm(held_res: Dict[Tuple[str, str, str], dict], survivors: Sequence[Tuple[str, str, str]], B: int = 4000) -> Dict[str, object]:
+    """Held-out verdict objects: Holm over the survivors, max-statistic sign-flip over every gate tried, per-cell pass flags."""
+    fam = tried(held_res)
+    p_hold = holm({k: held_res[k].get("p_one_sided", float("nan")) for k in survivors})
+    mt = maxt_signflip({k: held_res[k]["diffs"] for k in fam if "diffs" in held_res[k]}, B=B)
+    rows = {}
+    for k in fam:
+        v = held_res[k]
+        r = {"survivor": k in survivors, "p_holm_confirm": p_hold.get(k, float("nan")),
+             "p_maxt_all": mt.get(k, {}).get("p_maxt", float("nan"))}
+        r["confirmed"] = bool(r["survivor"] and r["p_holm_confirm"] < 0.05 and v.get("c_z", -9) > Z_ONE_SIDED_05
+                              and v.get("roi_med", -1) > 0)
+        r["strict"] = bool(r["p_maxt_all"] < 0.05)
+        rows[k] = r
+    return {"n_family": len(fam), "n_survivors": len(survivors), "cells": rows,
+            "any_confirmed": any(r["confirmed"] for r in rows.values()), "any_strict": any(r["strict"] for r in rows.values())}
+
+
+def verdict(conf: Dict[str, object], held_res: Dict[Tuple[str, str, str], dict]) -> str:
+    """YES = a pre-registered survivor is confirmed on held-out (Holm p < .05, blend c z > 1.645, ROI at close > 0).
+    NO = nothing confirmed AND every tried gate's 95% CI upper bound is below SESOI (we can reject a break-even-sized effect).
+    INCONCLUSIVE = nothing confirmed but some tried gate cannot rule a break-even-sized effect out."""
+    if conf["any_confirmed"]:
+        return "YES"
+    for k in tried(held_res):
+        hi = held_res[k].get("gain_hi")
+        if hi is None or not np.isfinite(hi) or hi >= SESOI:
+            return "INCONCLUSIVE"
+    return "NO"
+
+
+# ---------------------------------------------------------------------------------------------------- rendering
+def _f(x, spec="+.4f"):
+    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else format(x, spec)
+
+
+def render_table(label: str, res: Dict[Tuple[str, str, str], dict], conf: Optional[Dict[str, object]] = None) -> str:
+    cols = ["market", "gate", "n", "cover", "LL gain", "95% CI", "z", "MDE80", "c (z)", "ROI close [95% CI]",
+            "ROI best", "ctl best", "gap rho"]
+    if conf:
+        cols += ["p maxT", "p Holm"]
+    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
+    for (s, market, gate), v in res.items():
+        if s != label:
+            continue
+        if v.get("not_applicable"):
+            out.append(f"| {market} | {gate} | - | not applicable / degenerate |" + " |" * (len(cols) - 4))
+            continue
+        row = [market, gate, str(v["n"]), _f(v.get("coverage"), ".0%"), _f(v.get("gain")),
+               f"[{_f(v.get('gain_lo'))}, {_f(v.get('gain_hi'))}]", _f(v.get("gain_z"), "+.2f"), _f(v.get("mde80"), ".4f"),
+               f"{_f(v.get('c'), '+.2f')} ({_f(v.get('c_z'), '+.1f')})",
+               f"{_f(v.get('roi_med'), '+.1%')} [{_f(v.get('roi_med_lo'), '+.1%')}, {_f(v.get('roi_med_hi'), '+.1%')}]",
+               _f(v.get("roi_best"), "+.1%"), _f(v.get("ctl_roi_best"), "+.1%"), _f(v.get("mono_gap_rho"), "+.2f")]
+        if conf:
+            c = conf["cells"].get((s, market, gate))
+            row += [_f(c["p_maxt_all"], ".3f") if c else "-", _f(c["p_holm_confirm"], ".3f") if c and c["survivor"] else "-"]
+        out.append("| " + " | ".join(row) + " |")
+    return "\n".join(out)
```

#### nfl/game/gated_eval.py (+54/-0)

```diff
diff --git a/nfl/game/gated_eval.py b/nfl/game/gated_eval.py
new file mode 100644
index 0000000..4077de4
--- /dev/null
+++ b/nfl/game/gated_eval.py
@@ -0,0 +1,54 @@
+"""NFL adapter for the confidence-gated evaluation (shared machinery: mlb_core.eval.gating / gated_run).
+
+Reads the per-game replay records written by `python -m nfl.game.market_eval --records-csv`, turns them into event frames with
+`nfl.game.market_eval.to_events`, and runs the pre-registered two-stage protocol for the NFL alone.
+
+    GCS_BUCKET=<bucket> python -m nfl.game.market_eval --seasons 2021-2025 --records-csv nfl_rec.csv
+    python -m nfl.game.gated_eval dev  --records nfl_rec.csv --out-dir docs/analysis/nfl_confidence_gated_eval_2026-11-05
+    python -m nfl.game.gated_eval held --records nfl_rec.csv --out-dir docs/analysis/nfl_confidence_gated_eval_2026-11-05
+
+Splits (fixed before any outcome was scored): dev 2021-2023, held-out 2024-2025. PHASE = NFL week >= 6 (at least 5 games played).
+UNVALIDATED research tool; nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import argparse
+from typing import Dict, List, Optional
+
+import pandas as pd
+
+from mlb_core.eval import gated_run
+from nfl.game import market_eval as nfl_market_eval
+
+NFL_DEV_SEASONS = [2021, 2022, 2023]
+NFL_HELD_SEASONS = [2024, 2025]
+NFL_PHASE_MIN = 6
+
+
+def nfl_events(records_csv: str) -> Dict[str, pd.DataFrame]:
+    return nfl_market_eval.to_events(pd.read_csv(records_csv))
+
+
+def nfl_source(records_csv: str) -> gated_run.GatedSource:
+    return gated_run.GatedSource(label="nfl", events_fn=lambda: nfl_events(records_csv), records_path=records_csv,
+                                 dev_seasons=NFL_DEV_SEASONS, held_seasons=NFL_HELD_SEASONS, phase_min=NFL_PHASE_MIN)
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("stage", choices=["dev", "held"])
+    ap.add_argument("--records", required=True)
+    ap.add_argument("--out-dir", required=True)
+    ap.add_argument("--allow-rescore", action="store_true")
+    ap.add_argument("--B", type=int, default=4000)
+    a = ap.parse_args(argv)
+    nfl_src = nfl_source(a.records)
+    if a.stage == "dev":
+        gated_run.run_dev(nfl_src, a.out_dir)
+    else:
+        gated_run.run_held(nfl_src, a.out_dir, a.allow_rescore, a.B)
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nfl/game/leak_check.py (+66/-0)

```diff
diff --git a/nfl/game/leak_check.py b/nfl/game/leak_check.py
new file mode 100644
index 0000000..80db7d4
--- /dev/null
+++ b/nfl/game/leak_check.py
@@ -0,0 +1,66 @@
+"""Garble test for the NFL game replay (nfl.game.market_eval.replay): scramble every post-kickoff field of the games on / after a
+cut-off day -- all play-by-play columns except identifiers, and the schedule's final scores -- and require the engine's predictions
+for every game on / before that day to be identical. See mlb_core.eval.garble.
+
+    GCS_BUCKET=<bucket> python -m nfl.game.leak_check --seasons 2024-2025 --cutoffs 2024-10-20,2025-11-02
+
+Nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import argparse
+import json
+from typing import Dict, Iterable, List, Optional
+
+import pandas as pd
+
+from mlb_core.eval import garble as gb
+from nfl.game import market_eval as me
+
+PBP_KEEP = {"game_id", "season", "week", "game_date", "home_team", "away_team", "season_type", "game_type"}
+SCHED_POST = ("home_score", "away_score", "result", "total", "overtime")
+PRED_COLS = ("mu_margin", "mu_total", "p_home_ml", "p_home_cover", "p_away_cover", "p_over", "p_under", "kal_margin",
+             "kal_total", "feat_margin", "kal_std_margin", "kal_std_total", "n_prior_min")
+
+
+def garble_inputs(pbp: pd.DataFrame, sched: pd.DataFrame, cutoff: str, seed: int = 0):
+    """(pbp, sched) with every post-kickoff field of games on / after `cutoff` scrambled."""
+    sd = sched["gameday"].astype(str).str[:10]
+    gids = set(sched.loc[sd >= cutoff, "game_id"])
+    p2 = gb.garble_columns(pbp, [c for c in pbp.columns if c not in PBP_KEEP], pbp["game_id"].isin(gids).to_numpy(), seed)
+    s2 = gb.garble_columns(sched, [c for c in SCHED_POST if c in sched.columns], sched["game_id"].isin(gids).to_numpy(), seed)
+    return p2, s2
+
+
+def run_check(pbp: pd.DataFrame, sched: pd.DataFrame, test_seasons: List[int], cutoffs: Iterable[str], seed: int = 0
+              ) -> Dict[str, dict]:
+    base = me.replay(test_seasons, pbp=pbp, sched=sched)
+    out: Dict[str, dict] = {}
+    for t in cutoffs:
+        p2, s2 = garble_inputs(pbp, sched, t, seed)
+        got = me.replay(test_seasons, pbp=p2, sched=s2)
+        before = gb.prediction_diff(base, got, "game_id", PRED_COLS, "date", t)
+        after = gb.prediction_diff(base, got, "game_id", PRED_COLS, "date", t, after=True)
+        out[t] = gb.summarize(before, after, int((base["date"].astype(str) <= t).sum()))
+    return out
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("--seasons", default="2024-2025")
+    ap.add_argument("--cutoffs", required=True, help="comma-separated YYYY-MM-DD days")
+    ap.add_argument("--seed", type=int, default=0)
+    a = ap.parse_args(argv)
+    lo, _, hi = a.seasons.partition("-")
+    seasons = list(range(int(lo), int(hi or lo) + 1))
+    from nfl.data.read import load as nfl_load
+    all_s = list(range(me.WARM_FROM, max(seasons) + 1))
+    pbp = pd.concat([nfl_load("pbp", seasons=[s]) for s in all_s], ignore_index=True)
+    sched = nfl_load("schedules", seasons=all_s)
+    res = run_check(pbp, sched, seasons, a.cutoffs.split(","), a.seed)
+    print(json.dumps(res, indent=1))
+    return 1 if any(v["leak"] or not v["power_ok"] for v in res.values()) else 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nfl/game/market_eval.py (+26/-6)

```diff
diff --git a/nfl/game/market_eval.py b/nfl/game/market_eval.py
index 36e1c1e..0b6ba47 100644
--- a/nfl/game/market_eval.py
+++ b/nfl/game/market_eval.py
@@ -22,3 +22,3 @@ from nfl.data.read import load as nfl_load
 from nfl.game.kalman_ratings import KalmanNFLTracker
-from nfl.game.model import NFLGameEngine
+from nfl.game.model import NFLGameEngine, W_KALMAN, W_ZFEAT
 from nfl.game.pbp_features import PBPFeatureStore, aggregate_team_game_pbp, compute_matchup_pbp_features
@@ -57,3 +57,3 @@ def replay(test_seasons: List[int], pbp: Optional[pd.DataFrame] = None, sched: O
 
-    tracker, store, engine = KalmanNFLTracker(), PBPFeatureStore(), NFLGameEngine()
+    tracker, store, nfl_engine = KalmanNFLTracker(), PBPFeatureStore(), NFLGameEngine()
     out: List[dict] = []
@@ -70,3 +70,3 @@ def replay(test_seasons: List[int], pbp: Optional[pd.DataFrame] = None, sched: O
             line_home = -float(g.spread_line)                     # nflverse: positive = home favoured
-            priced = engine.price_game(g.game_id, k, feats, market_odds={
+            priced = nfl_engine.price_game(g.game_id, k, feats, market_odds={
                 "spreads": {"line": line_home}, "totals": {"line": float(g.total_line)}})
@@ -75,2 +75,8 @@ def replay(test_seasons: List[int], pbp: Optional[pd.DataFrame] = None, sched: O
                 "away": away, "mu_margin": priced.mu_margin, "mu_total": priced.mu_total,
+                # confidence inputs (pre-game state only; see mlb_core.eval.gating)
+                "kal_margin": float(k.exp_margin), "kal_total": float(k.exp_total),
+                # the PBP-feature side of the margin blend (bye / QB terms are 0 here: schedules are not passed)
+                "feat_margin": float((priced.mu_margin - W_KALMAN * k.exp_margin) / W_ZFEAT),
+                "kal_std_margin": float(k.std_margin), "kal_std_total": float(k.std_total),
+                "n_prior_min": int(min(feats.home_profile.n_games, feats.away_profile.n_games)),
                 "p_home_ml": _model_p(priced, "NFL_ML", "home"), "p_home_cover": _model_p(priced, "NFL_SPREAD", "home"),
@@ -103,2 +109,13 @@ def _two_way(df: pd.DataFrame, a_odds: str, b_odds: str):
 
+def _conf_cols(d: pd.DataFrame, kind: str) -> Dict[str, object]:
+    """Confidence inputs for mlb_core.eval.gating, on the scale of the market (all pre-game state)."""
+    nan = pd.Series(np.nan, index=d.index)
+    col = lambda name: d[name] if name in d.columns else nan          # noqa: E731  (old record files lack them)
+    if kind == "margin":
+        return {"c_kal": col("kal_margin"), "c_feat": col("feat_margin"), "c_mu": col("mu_margin"),
+                "c_line": d["mkt_margin"], "c_sd": col("kal_std_margin"), "c_phase": col("week"), "c_dq": nan}
+    return {"c_kal": col("kal_total"), "c_feat": nan, "c_mu": col("mu_total"), "c_line": d["mkt_total"],
+            "c_sd": col("kal_std_total"), "c_phase": col("week"), "c_dq": nan}
+
+
 def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
@@ -111,3 +128,4 @@ def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
         "date": d["date"], "p_model": d["p_home_ml"], "p_mkt": pk, "y": (d["margin"] > 0).astype(int),
-        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db}).dropna(subset=["p_mkt"])
+        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db,
+        "season": d["season"] if "season" in d.columns else np.nan, **_conf_cols(d, "margin")}).dropna(subset=["p_mkt"])
     # spread: event = home covers the closing line
@@ -118,3 +136,4 @@ def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
         "date": d["date"], "p_model": pm, "p_mkt": pk, "y": ((d["margin"] - d["mkt_margin"]) > 0).astype(int),
-        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db}).dropna(subset=["p_mkt"])
+        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db,
+        "season": d["season"] if "season" in d.columns else np.nan, **_conf_cols(d, "margin")}).dropna(subset=["p_mkt"])
     # total: event = over
@@ -125,3 +144,4 @@ def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
         "date": d["date"], "p_model": pm, "p_mkt": pk, "y": (d["total"] > d["mkt_total"]).astype(int),
-        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db}).dropna(subset=["p_mkt"])
+        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db,
+        "season": d["season"] if "season" in d.columns else np.nan, **_conf_cols(d, "total")}).dropna(subset=["p_mkt"])
     return out
```

#### tests/test_gating_core.py (+170/-0)

```diff
diff --git a/tests/test_gating_core.py b/tests/test_gating_core.py
new file mode 100644
index 0000000..ac22f5c
--- /dev/null
+++ b/tests/test_gating_core.py
@@ -0,0 +1,170 @@
+"""Shared gated-evaluation machinery (mlb_core/eval/gating.py, gated_run.py, garble.py), offline and sport-free: planted signal / null
+behaviour, family-wise error, pre-registration guards, the two-stage driver and the garble primitives."""
+from __future__ import annotations
+
+import json
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.eval import garble as gb
+from mlb_core.eval import gated_run as gr
+from mlb_core.eval import gating as G
+
+PHASE_MIN = 6
+
+
+def _events(n=4000, days=200, informative_when_confident=False, seed=0, season=2021):
+    """Spread-like events. The market is exact, or the model knows the truth only when it deviates a lot from the market."""
+    rng = np.random.default_rng(seed)
+    p_mkt = np.clip(rng.normal(0.5, 0.08, n), 0.2, 0.8)
+    e = rng.normal(0, 0.06, n)
+    p_model = np.clip(p_mkt + e, 0.02, 0.98)
+    p_true = np.where(np.abs(e) > 0.05, p_model, p_mkt) if informative_when_confident else p_mkt
+    y = (rng.random(n) < p_true).astype(int)
+    kal = rng.normal(0, 3, n)
+    return pd.DataFrame({
+        "date": [f"{season}-{1 + (i % days) // 28:02d}-{1 + (i % days) % 28:02d}" for i in range(n)], "p_model": p_model,
+        "p_mkt": p_mkt, "y": y, "season": season, "dec_a_med": 1.909, "dec_b_med": 1.909, "dec_a_best": 1.909,
+        "dec_b_best": 1.909, "c_kal": kal, "c_feat": kal + rng.normal(0, 3, n), "c_mu": kal, "c_line": 0.0,
+        "c_sd": rng.uniform(3, 6, n), "c_phase": rng.integers(1, 18, n), "c_dq": 0.0})
+
+
+def test_planted_signal_is_found_by_the_edge_gate_and_survives_the_family_correction():
+    ev = {"spread": _events(informative_when_confident=True, seed=1)}
+    th = G.freeze_thresholds("x", ev, PHASE_MIN)
+    res = G.run_split("x", ev, th)
+    edge, none = res[("x", "spread", "EDGE")], res[("x", "spread", "NONE")]
+    assert edge["gain"] > 0 and edge["gain_z"] > 2.5 and edge["c"] > 0 and edge["c_z"] > 2.5
+    assert edge["gain"] > none["gain"]                       # the gate rescues a signal the ungated book hides
+    conf = G.confirm(res, G.screen_dev(res), B=500)
+    assert conf["cells"][("x", "spread", "EDGE")]["p_maxt_all"] < 0.05 and conf["any_strict"]
+
+
+def test_market_exact_world_has_no_gate_that_wins():
+    ev = {"spread": _events(seed=2)}
+    res = G.run_split("x", ev, G.freeze_thresholds("x", ev, PHASE_MIN))
+    conf = G.confirm(res, G.screen_dev(res), B=500)
+    assert not conf["any_strict"] and not conf["any_confirmed"]
+    assert all(res[k]["gain"] < 0 for k in G.tried(res) if res[k].get("gain") is not None and res[k]["n"] > 500)
+    assert G.verdict(conf, res) in ("NO", "INCONCLUSIVE")
+
+
+def test_family_wise_error_under_the_null_is_controlled():
+    hits = 0
+    for s in range(30):
+        ev = {"spread": _events(n=900, days=90, seed=100 + s)}
+        res = G.run_split("x", ev, G.freeze_thresholds("x", ev, PHASE_MIN))
+        hits += G.confirm(res, [], B=300)["any_strict"]
+    assert hits <= 5            # nominal 5% of 30 = 1.5; allow Monte-Carlo slack
+
+
+def test_thresholds_never_read_outcomes():
+    ev = {"spread": _events(seed=3)}
+    th1 = G.freeze_thresholds("x", ev, PHASE_MIN)
+    assert G.freeze_thresholds("x", {"spread": ev["spread"].assign(y=1 - ev["spread"]["y"])}, PHASE_MIN) == th1
+    assert G.freeze_thresholds("x", {"spread": ev["spread"].drop(columns=["y"])}, PHASE_MIN) == th1
+
+
+def test_gate_masks_and_degenerate_dq_gate():
+    ev = {"m": _events(seed=4)}
+    th = G.freeze_thresholds("x", ev, PHASE_MIN)
+    mk = G.gate_masks(ev["m"], th, "m")
+    cov = {k: float(v.mean()) for k, v in mk.items() if v is not None}
+    assert abs(cov["EDGE"] - 0.25) < 0.02 and abs(cov["SD"] - 1 / 3) < 0.02
+    assert mk["DQ"] is None                                  # c_dq all 0 -> removes no games -> degenerate, not tried
+    assert (G.derive_conf(ev["m"])["agree"].dropna().isin([0.0, 1.0])).all()
+    nf = {"t": ev["m"].assign(c_feat=np.nan)}                # a single-variant market: AGREE is not applicable
+    assert G.gate_masks(nf["t"], G.freeze_thresholds("x", nf, PHASE_MIN), "t")["AGREE"] is None
+
+
+def test_holm_mde_and_blend_offset():
+    adj = G.holm({"a": 0.01, "b": 0.04, "c": 0.03})
+    assert adj["a"] == pytest.approx(0.03) and adj["c"] == pytest.approx(0.06) and adj["b"] == pytest.approx(0.06)
+    assert G.mde(0.01) == pytest.approx(0.02485, abs=1e-4)
+    assert G.n_needed(1000, 0.01, 0.01) == pytest.approx(1000 * (0.02485 / 0.01) ** 2, rel=5e-3)
+    rng = np.random.default_rng(5)
+    n = 20000
+    pm = np.clip(rng.normal(0.5, 0.1, n), 0.1, 0.9)
+    pq = np.clip(pm + rng.normal(0, 0.05, n), 0.05, 0.95)
+    y = (rng.random(n) < pq).astype(int)                     # the model IS the truth -> c = 1
+    out = G.blend_c_offset(pd.DataFrame({"p_model": pq, "p_mkt": pm, "y": y, "date": rng.integers(0, 300, n).astype(str)}))
+    assert 0.8 < out["c"] < 1.2 and out["z_c"] > 5
+
+
+def test_split_must_be_chronological():
+    ev = {"m": _events(seed=6)}
+    with pytest.raises(ValueError):
+        G.split_by_season(ev, [2022, 2023], [2023, 2024])
+    with pytest.raises(ValueError):
+        G.split_by_season(ev, [2024], [2021])
+
+
+# ---------------------------------------------------------------------------------------------------- driver
+def _source(tmp_path, label="x"):
+    rec = tmp_path / "records.csv"
+    rec.write_text("placeholder records file\n")
+    frames = [_events(n=900, days=90, seed=10 + s, season=2021 + s) for s in range(5)]
+    ev = {"m": pd.concat(frames, ignore_index=True)}
+    return gr.GatedSource(label=label, events_fn=lambda: ev, records_path=str(rec), dev_seasons=[2021, 2022, 2023],
+                          held_seasons=[2024, 2025], phase_min=PHASE_MIN)
+
+
+def test_two_stage_driver_freezes_then_scores_once(tmp_path):
+    src, out = _source(tmp_path), str(tmp_path / "o")
+    fz = gr.run_dev(src, out)
+    assert fz["spec_version"] == G.SPEC_VERSION and fz["dev_cells_tried"] > 0
+    assert json.load(open(f"{out}/frozen.json"))["frozen_sha"] == fz["frozen_sha"]
+    res = gr.run_held(src, out, B=200)
+    assert res["verdict"] in ("YES", "NO", "INCONCLUSIVE")
+    with pytest.raises(SystemExit):                          # a second look at held-out is refused
+        gr.run_held(src, out, B=200)
+    gr.run_held(src, out, allow_rescore=True, B=200)
+    assert "RE-SCORED" in open(f"{out}/held_report.md").read()
+    fz2 = json.load(open(f"{out}/frozen.json"))
+    fz2["survivors"] = ["x|m|EDGE"]                                  # tampering after the freeze is refused
+    json.dump(fz2, open(f"{out}/frozen.json", "w"))
+    with pytest.raises(SystemExit):
+        gr.run_held(src, out, allow_rescore=True, B=200)
+
+
+def test_held_refuses_without_a_freeze_or_with_other_records(tmp_path):
+    src = _source(tmp_path)
+    with pytest.raises(SystemExit):
+        gr.run_held(src, str(tmp_path / "none"))
+    out = str(tmp_path / "o")
+    gr.run_dev(src, out)
+    open(src.records_path, "w").write("a different records file\n")
+    with pytest.raises(SystemExit):
+        gr.run_held(src, out)
+
+
+def test_core_modules_do_not_import_a_sport_package():
+    import importlib
+    import sys
+    for mod in ("mlb_core.eval.gating", "mlb_core.eval.gated_run", "mlb_core.eval.garble"):
+        importlib.import_module(mod)
+    for name in ("nfl", "nba", "nhl"):
+        src = open(sys.modules["mlb_core.eval.gating"].__file__).read() + open(sys.modules["mlb_core.eval.gated_run"].__file__).read() \
+            + open(sys.modules["mlb_core.eval.garble"].__file__).read()
+        assert f"import {name}" not in src and f"from {name}" not in src and f"from {name}." not in src
+
+
+# ---------------------------------------------------------------------------------------------------- garble primitives
+def test_garble_primitives():
+    df = pd.DataFrame({"a": np.arange(10.0), "k": list("abcdefghij")})
+    g = gb.garble_columns(df, ["a"], [False] * 4 + [True] * 6, seed=1)
+    assert g["a"].iloc[:4].tolist() == [0, 1, 2, 3] and sorted(g["a"].iloc[4:]) == [4, 5, 6, 7, 8, 9]
+    assert g["a"].iloc[4:].tolist() != [4, 5, 6, 7, 8, 9] and g["k"].tolist() == df["k"].tolist()
+    nn = pd.DataFrame({"a": [1.0, np.nan, 3.0, 4.0, np.nan, 6.0]})
+    gn = gb.garble_columns(nn, ["a"], [True] * 6, seed=2)
+    assert gn["a"].isna().tolist() == nn["a"].isna().tolist()          # missing stays missing: no game is dropped by the garble
+    a = pd.DataFrame({"id": [1, 2, 3], "d": ["2024-01-01", "2024-01-02", "2024-01-03"], "x": [1.0, np.nan, 3.0]})
+    b = a.assign(x=[1.0, np.nan, 9.0])
+    assert len(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02")) == 0       # NaN == NaN, change is after the cut-off
+    assert len(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02", after=True)) == 1
+    only_a = a.iloc[:2]                                                              # a game missing from one run is a difference
+    assert len(gb.prediction_diff(a, only_a, "id", ["x"], "d", "2024-01-03")) == 1
+    s = gb.summarize(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02"), gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02", after=True), 2)
+    assert s["leak"] is False and s["power_ok"] is True
```

#### tests/test_nfl_gated_eval.py (+139/-0)

```diff
diff --git a/tests/test_nfl_gated_eval.py b/tests/test_nfl_gated_eval.py
new file mode 100644
index 0000000..f4bf241
--- /dev/null
+++ b/tests/test_nfl_gated_eval.py
@@ -0,0 +1,139 @@
+"""NFL side of the confidence-gated evaluation, offline: event confidence columns, the adapter's two-stage run, the blend-weight constants the
+agreement gate relies on, and the leakage garble test of the NFL replay (with an injected leak to prove the test has power)."""
+from __future__ import annotations
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.eval import gated_run
+from nfl.game import gated_eval as nfl_gated_eval
+from nfl.game import leak_check as nfl_leak_check
+from nfl.game import market_eval as nfl_market_eval
+
+
+# ---------------------------------------------------------------------------------------------------- records -> events -> driver
+def _nfl_records(seed=0):
+    rng = np.random.default_rng(seed)
+    rows = []
+    for season in range(2021, 2026):
+        for i in range(260):
+            wk = 1 + i // 15
+            mkt = float(np.round(rng.normal(0, 6) * 2) / 2)
+            mu = mkt + rng.normal(0, 2.5)
+            tot_l = float(np.round(rng.normal(45, 3) * 2) / 2)
+            margin = float(np.round(mkt + rng.normal(0, 13)))
+            rows.append(dict(game_id=f"{season}_{i}", date=f"{season}-{9 + (i // 30) % 3:02d}-{1 + i % 28:02d}", season=season,
+                             week=wk, home="A", away="B", mu_margin=mu, mu_total=tot_l + rng.normal(0, 2), p_home_ml=0.5,
+                             p_home_cover=float(np.clip(0.5 + (mu - mkt) * 0.025, 0.05, 0.95)),
+                             p_away_cover=float(np.clip(0.5 - (mu - mkt) * 0.025, 0.05, 0.95)), p_over=0.5, p_under=0.5,
+                             mkt_margin=mkt, mkt_total=tot_l, margin=margin, total=float(np.round(tot_l + rng.normal(0, 13))),
+                             home_ml=-150, away_ml=130, home_sp_odds=-110, away_sp_odds=-110, over_odds=-110, under_odds=-110,
+                             kal_margin=mu + rng.normal(0, 2), kal_total=tot_l, feat_margin=mu + rng.normal(0, 2),
+                             kal_std_margin=float(rng.uniform(3, 6)), kal_std_total=float(rng.uniform(3, 6)), n_prior_min=wk))
+    return pd.DataFrame(rows)
+
+
+def test_nfl_events_carry_the_confidence_inputs():
+    ev = nfl_market_eval.to_events(_nfl_records())
+    for name, kind in (("spread (home covers)", "margin"), ("total (over)", "total"), ("moneyline (home wins)", "margin")):
+        df = ev[name]
+        assert {"season", "c_kal", "c_feat", "c_mu", "c_line", "c_sd", "c_phase", "c_dq"} <= set(df.columns)
+        assert df["c_dq"].isna().all()                        # the NFL replay has no data-quality flag
+    assert ev["total (over)"]["c_feat"].isna().all()           # one variant for the total: AGREE not applicable
+    assert ev["spread (home covers)"]["c_feat"].notna().all()
+
+
+def test_nfl_two_stage_run_freezes_then_scores_once(tmp_path):
+    rec = tmp_path / "nfl.csv"
+    _nfl_records().to_csv(rec, index=False)
+    out = str(tmp_path / "o")
+    nfl_src = nfl_gated_eval.nfl_source(str(rec))
+    assert nfl_src.label == "nfl" and nfl_src.phase_min == 6 and nfl_src.held_seasons == [2024, 2025]
+    fz = gated_run.run_dev(nfl_src, out)
+    assert fz["label"] == "nfl" and fz["dev_cells_tried"] > 0
+    assert "nfl|total (over)|AGREE" in fz["dev_cells_not_applicable"]
+    res = gated_run.run_held(nfl_src, out, B=200)
+    assert res["verdict"] in ("YES", "NO", "INCONCLUSIVE")
+    with pytest.raises(SystemExit):
+        gated_run.run_held(nfl_src, out, B=200)
+    assert nfl_gated_eval.main(["held", "--records", str(rec), "--out-dir", out, "--allow-rescore", "--B", "100"]) == 0
+
+
+# ---------------------------------------------------------------------------------------------------- blend constants
+def test_nfl_blend_weight_constants_match_the_engine():
+    from dataclasses import replace
+    from nfl.game.kalman_ratings import KalmanNFLTracker
+    from nfl.game.model import NFLGameEngine, W_KALMAN, W_ZFEAT
+    from nfl.game.pbp_features import MatchupPBPFeatures
+    assert W_KALMAN + W_ZFEAT == pytest.approx(1.0)
+    nfl_k = KalmanNFLTracker().predict_game("KC", "BAL", 2024, 3, "2024-09-22")
+    nfl_f = MatchupPBPFeatures("KC", "BAL", "2024-09-22", 2024, 3, z_ed_pass_diff=0.7)
+    nfl_engine = NFLGameEngine()
+    m0 = nfl_engine.compute_means(nfl_k, nfl_f)[0]
+    m1 = nfl_engine.compute_means(replace(nfl_k, exp_margin=nfl_k.exp_margin + 2.0), nfl_f)[0]
+    assert (m1 - m0) / 2.0 == pytest.approx(W_KALMAN)
+    assert (m0 - W_KALMAN * nfl_k.exp_margin) / W_ZFEAT == pytest.approx(nfl_k.hca_pts + 3.20 * 0.7)
+
+
+# ---------------------------------------------------------------------------------------------------- garble
+def _nfl_fixture(seed=0, nan_score_game=True):
+    rng = np.random.default_rng(seed)
+    teams = ["KC", "BAL", "BUF", "MIA", "DAL", "PHI", "SF", "SEA"]
+    sched, pbp = [], []
+    for wk in range(1, 9):
+        order = rng.permutation(teams)
+        for gi in range(4):
+            home, away = order[2 * gi], order[2 * gi + 1]
+            gid = f"2023_{wk:02d}_{away}_{home}"
+            day = (pd.Timestamp("2023-09-07") + pd.Timedelta(days=7 * (wk - 1) + gi)).date().isoformat()
+            hs, as_ = int(rng.integers(10, 38)), int(rng.integers(10, 38))
+            sched.append(dict(game_id=gid, season=2023, week=wk, gameday=day, game_type="REG", home_team=home, away_team=away,
+                              home_score=hs, away_score=as_, spread_line=float(rng.integers(-6, 7)) + 0.5,
+                              total_line=float(rng.integers(40, 50)) + 0.5, home_moneyline=-140, away_moneyline=120,
+                              home_spread_odds=-110, away_spread_odds=-110, over_odds=-110, under_odds=-110))
+            n = 44
+            pos = np.where(np.arange(n) % 2 == 0, home, away)
+            pbp.append(pd.DataFrame({
+                "game_id": gid, "season": 2023, "week": wk, "game_date": day, "home_team": home, "away_team": away,
+                "posteam": pos, "defteam": np.where(pos == home, away, home), "home_score": hs, "away_score": as_,
+                "play_type": np.where(np.arange(n) % 3 == 0, "run", "pass"), "pass": (np.arange(n) % 3 != 0).astype(int),
+                "rush": (np.arange(n) % 3 == 0).astype(int), "down": rng.integers(1, 5, n), "epa": rng.normal(0, 1, n),
+                "wp": rng.uniform(0.2, 0.8, n), "score_differential": rng.integers(-6, 7, n), "qtr": rng.integers(1, 4, n),
+                "yardline_100": rng.integers(1, 99, n), "touchdown": (rng.random(n) < 0.05).astype(int),
+                "sack": (rng.random(n) < 0.05).astype(int), "qb_hit": (rng.random(n) < 0.1).astype(int),
+                "qb_dropback": 1, "fumble_lost": 0, "interception": (rng.random(n) < 0.03).astype(int),
+                "drive": np.arange(n) // 6, "game_seconds_remaining": 3600 - 80 * np.arange(n), "play_clock": "10"}))
+    sched = pd.DataFrame(sched)
+    if nan_score_game:                  # an unplayed game: the replay skips it, and the garble must not move its NaN onto a real game
+        sched.loc[len(sched) - 1, ["home_score", "away_score"]] = np.nan
+    return pd.concat(pbp, ignore_index=True), sched
+
+
+def test_nfl_replay_passes_the_garble_test_and_the_test_has_power():
+    pbp, sched = _nfl_fixture()
+    res = nfl_leak_check.run_check(pbp, sched, [2023], ["2023-10-05", "2023-10-19"])
+    for t, v in res.items():
+        assert not v["leak"], (t, v)
+        assert v["power_ok"] and v["n_checked_before"] > 0, (t, v)
+
+
+def test_nfl_garble_test_catches_an_injected_leak(monkeypatch):
+    real_replay, real_price = nfl_market_eval.replay, nfl_market_eval.NFLGameEngine.price_game
+    nfl_oracle = {}
+
+    def leaky_replay(test_seasons, pbp=None, sched=None):
+        nfl_oracle.clear()
+        nfl_oracle.update({g.game_id: float(g.home_score - g.away_score) for g in sched.itertuples()})
+        return real_replay(test_seasons, pbp=pbp, sched=sched)
+
+    def leaky_price(self, game_key, kalman, pbp, market_odds=None):
+        pg = real_price(self, game_key, kalman, pbp, market_odds)
+        pg.mu_margin += 0.3 * nfl_oracle.get(game_key, 0.0)       # reads the game's own final margin
+        return pg
+
+    monkeypatch.setattr(nfl_market_eval, "replay", leaky_replay)
+    monkeypatch.setattr(nfl_market_eval.NFLGameEngine, "price_game", leaky_price)
+    pbp, sched = _nfl_fixture(nan_score_game=False)
+    res = nfl_leak_check.run_check(pbp, sched, [2023], ["2023-10-12"])
+    assert res["2023-10-12"]["leak"] and res["2023-10-12"]["n_changed_before"] > 0
```

## PR #199: NBA gated eval: no gate beats the close (NO), replay does not leak (stacked on core)

- URL: https://github.com/lmaynor/mlb-betting/pull/199 | State: OPEN, unmerged | Branch: `feat/nba-gated-eval` @ b8a534053 -> feat/gated-eval-core @ 547f9fc94
- Note: STACKED on PR #197 (base branch `feat/gated-eval-core`). The diff below is computed against the merge base with current `main` (4499b5b3a), so it includes PR #197's core changes as well as this PR's own commits.

### PR body

## Summary
NBA half of the split of #196. **Stacked on `feat/gated-eval-core`: that PR merges first, then retarget this one to `main`.** Until then the diff against main also shows the core PR's files; the NBA-only diff is `git diff feat/gated-eval-core...feat/nba-gated-eval`.

- `nba/game/gated_eval.py`: NBA adapter (`nba_source`, CLI `python -m nba.game.gated_eval dev|held`); dev 2021-22..2023-24, held-out 2024-25 and 2025-26, PHASE = both teams >= 20 games.
- `nba/game/evaluate.py`: records carry confidence inputs (additive); local `engine` renamed `nba_engine`.
- `nba/game/market_eval.py`: `to_events` carries `c_*` columns, `dropped_history_flags` (data-quality flag), `--records-pkl`, and an O(N^2) away-game lookup in the replay replaced by a dict.
- `nba/game/leak_check.py`: garble leakage test of the NBA replay (team box and player box).
- `tests/test_nba_gated_eval.py`, results and doc: `docs/analysis/nba_confidence_gated_eval_2026-11-05.md` + `.../nba_confidence_gated_eval_2026-11-05/`; CONTEXT.md entry.

## Result (UNVALIDATED)
**NO.** 0 of 15 cells pass the dev screen or have a positive held-out log-loss gain vs the BettingPros close (2021-26); every gate's 95% upper bound is <= +0.0007 nats (break-even is about +0.001); max-T adjusted p min 1.000; the EDGE gate is worse than ungated in 3 of 3 markets. A +3% ROI is not excluded (needs 6-16k gated games). Leakage garble test: no leak (2 cut-offs, real data).

## Not in this PR
Anything NFL / NHL, any serving change. The replay passes no tip times or injury report.

## Deploy impact
None. Offline research; UNVALIDATED.

## Test evidence
`pytest tests/test_gating_core.py tests/test_nba_gated_eval.py tests/test_game_market_eval.py tests/test_nba_game_model.py tests/test_nba_inseason_gamelogs.py` -> 42 passed, run on this branch with no NFL gated-eval files present. Held-out cell statistics are identical to the digit to the first combined run in #196.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- b8a5340 docs: NBA garble results re-run from the branch code (identical)
- a4fc13e docs: move NBA gated-eval CONTEXT entry to avoid an adjacent-hunk conflict with the NFL entry
- 6f5796b feat: NBA gated eval adapter, garble leak check, NBA results and doc
- 547f9fc feat: sport-agnostic gated-eval core (gates, max-T, freeze/held driver, garble test)

### Diffstat

```
 CONTEXT.md                                         |    4 +
 docs/analysis/gated_eval_methodology_2026-11-05.md |   51 +
 .../nba_confidence_gated_eval_2026-11-05.md        |   81 ++
 .../dev_report.md                                  |   28 +
 .../dev_results.json                               | 1274 ++++++++++++++++++
 .../frozen.json                                    |   53 +
 .../garble_results.json                            |   16 +
 .../held_report.md                                 |   28 +
 .../held_results.json                              | 1388 ++++++++++++++++++++
 .../held_scored.lock                               |    1 +
 mlb_core/eval/garble.py                            |   54 +
 mlb_core/eval/gated_run.py                         |  114 ++
 mlb_core/eval/gating.py                            |  357 +++++
 nba/game/evaluate.py                               |   31 +-
 nba/game/gated_eval.py                             |   54 +
 nba/game/leak_check.py                             |   73 +
 nba/game/market_eval.py                            |   71 +-
 tests/test_gating_core.py                          |  170 +++
 tests/test_nba_gated_eval.py                       |  154 +++
 19 files changed, 3990 insertions(+), 12 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+4/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 453acf7..42dc0b9 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4154,2 +4154,4 @@ separate, later effort. Full detail lives in `nba/README.md`; plan + decisions i
 
+- **Gated-eval core (2026-11-05, `mlb_core/eval/{gating,gated_run,garble}.py`, branch `feat/gated-eval-core`, infra only):** sport-agnostic machinery for "does a model beat the close when confident": 6 pre-registered gates with dev-quantile thresholds, a two-stage driver that freezes thresholds before held-out and refuses a second look, Holm + max-T sign-flip over the whole family, and a post-kickoff garble leakage test. Takes event frames / replay callables as arguments; imports no sport package. Each sport's adapter and verdict is its own PR. See docs/analysis/gated_eval_methodology_2026-11-05.md.
+
 - **Shot charts (2026-11-03, branch `feat/edge-shot-charts`, undeployed):** `nba/shots/` turns a shot table (the supplied `NBA_2004_2025_Shots.csv`, stats.nba.com lineage, ends 2025-04-13) into per-season artifacts under `NBA/shots/`; `nba/shots/charts.py` serves them to the `/edge` inspector (made/missed map, hex map vs league with the -9/-3/0/+3/+9 breaks and an FG% / points-per-shot colour toggle, heat map, zone map, matchup map, assisted-basket map (2025-26 on), filters for last 10 / home / away / vs opponent / quarter, distance curve, quarter table, expected FG% and shot-making) beside the `Trends` tab (game log vs line with rolling means, distribution, splits, minutes fit, teammate-out, variance drivers); the inspector for NBA rows is now Trends / Shots / Prices. 2025-26 and 2026-27 shots come from ESPN play-by-play (`nba/shots/espn.py`). Licensing and source facts: `docs/solutions/integration-issues/nba-shot-chart-source-and-licensing.md`.
@@ -4172,2 +4174,4 @@ separate, later effort. Full detail lives in `nba/README.md`; plan + decisions i
 
+- **NBA gated eval (2026-11-05, `nba/game/{gated_eval,leak_check}.py` + confidence inputs in `nba/game/{evaluate,market_eval}.py`, branch `feat/nba-gated-eval`, stacked on `feat/gated-eval-core`, research only):** NBA adapter for the core protocol, on 2021-26 BettingPros closes (full history via the player-box backfill). Result: 0 of 15 pre-registered gate cells pass the dev screen or show a positive held-out log-loss gain; every gate's 95% upper bound is <= +0.0007 nats; the EDGE gate is worse than ungated in 3 of 3 markets; verdict NO (a +3% ROI is not excluded: needs 6-16k gated games). Garble leakage test: NO leak in the NBA replay. Also replaces an O(N^2) away-game lookup in the replay. See docs/analysis/nba_confidence_gated_eval_2026-11-05.md.
+
 When NBA gains odds + a model it graduates to the full "adding a new system"
```

#### docs/analysis/gated_eval_methodology_2026-11-05.md (+51/-0)

```diff
diff --git a/docs/analysis/gated_eval_methodology_2026-11-05.md b/docs/analysis/gated_eval_methodology_2026-11-05.md
new file mode 100644
index 0000000..cae6d08
--- /dev/null
+++ b/docs/analysis/gated_eval_methodology_2026-11-05.md
@@ -0,0 +1,51 @@
+# Confidence-gated evaluation: shared methodology (2026-11-05)
+
+Infra only: `mlb_core/eval/gating.py`, `gated_run.py`, `garble.py`. Sport-agnostic, no sport package imported, nothing deployed, UNVALIDATED research tooling.
+Each sport's adapter, replay glue, results and verdict live in that sport's own PR / doc (`docs/analysis/nfl_confidence_gated_eval_2026-11-05.md`,
+`docs/analysis/nba_confidence_gated_eval_2026-11-05.md`). Pointer only: the pre-registered outcome of the first runs was NBA = NO, NFL = INCONCLUSIVE.
+
+## Question
+"The model does not need to beat the market on every game, only when it is confident." Legitimate and testable, and a classic garden of forking paths, so the
+protocol is fixed in code before any outcome is scored.
+
+## Event frame (what an adapter supplies)
+One row per (game, market) event: `date, p_model, p_mkt, y, season`, price columns `dec_{a,b}_{med,best}` (decimal odds of the event / its opposite at the median and best
+price), and pre-game confidence inputs `c_kal c_feat c_mu` (component and blended expected margin or total on the line's scale), `c_line` (the market line on that scale),
+`c_sd` (rating uncertainty), `c_phase` (games played this season), `c_dq` (1 = hole in recent data; NaN if the sport has no such flag). Scoring itself is
+`mlb_core.eval.market_scoring` (date-clustered paired log loss, de-vigged close).
+
+## Gates (one threshold each; thresholds are never tuned on outcomes)
+| gate | rule |
+|---|---|
+| EDGE | `abs(p_model - p_mkt)` in the top quartile of the DEV distribution, per market |
+| SD | `c_sd` in the lowest DEV tercile, per market |
+| AGREE | `c_kal`, `c_feat` and `c_mu` on the same side of `c_line` as the bet. Not applicable where `c_feat` is missing |
+| PHASE | `c_phase >= phase_min`, a constant the adapter fixes up front |
+| DQ | `c_dq == 0`; declared degenerate (not tried) when it keeps more than 98% of games |
+| COMBO | EDGE and PHASE and (AGREE where applicable) |
+
+## Pre-registration
+1. `freeze_thresholds` reads DEV-split features only (a test pins that the outcome column is never read) and returns the frozen dict.
+2. DEV screen: a cell advances only if its dev log-loss gain > 0, dev blend c > 0 and n >= 100. Held-out is scored once, for every cell (exhibit) and, as the confirmatory
+   family, for the survivors (Holm).
+3. `gated_run.run_held` refuses to run without an unedited `frozen.json` made from the same records file and the same season split, and refuses a second look
+   unless `allow_rescore` is passed (the report then says "RE-SCORED").
+4. Chronological splits only (`split_by_season` rejects overlap). Commit the protocol before computing results, and say what you had already seen.
+
+## Multiplicity
+Holm over the dev survivors, plus a max-statistic sign-flip over EVERY cell tried (the honest penalty for the forks): one random sign per game day shared across cells
+(overlapping gates stay dependent), date-clustered z recomputed per flip, 4,000 flips; a cell's adjusted p is the share of flips whose maximum z reaches its observed z.
+Null: paired log-loss differences are symmetric about 0 within a day. The family is one sport's cells (each sport is siloed).
+
+## Per-cell report
+Coverage; paired log loss vs the close with 95% CI (positive = model better); blend c with the market coefficient fixed at 1 (identified on spread / total where `p_mkt` is
+about 0.5) and robust z; minimum detectable effect (one-sided 5%, 80% power) and games needed to reach a break-even-sized gain (0.001 nats, about a 4.5% vig); edge-tercile
+monotonicity inside the gate; flat-stake ROI of the model's side at the close (median) and best price with clustered 95% CI; the no-model both-sides control.
+Verdict rule: YES = a survivor is confirmed (Holm p < .05, c z > 1.645, ROI at close > 0); NO = nothing confirmed and every cell's 95% upper bound on the gain is below
+0.001 nats; INCONCLUSIVE otherwise.
+
+## Leakage garble test (`garble.py`)
+For a cut-off day T, scramble every post-kickoff field of every game on or after T (final scores, box / play-by-play statistics; never ids, dates, teams or lines), re-run the
+replay, and require the predictions for every game on or before T to be identical. A power check requires predictions after T to change. `garble_columns` permutes only
+non-null cells: moving a missing score onto a game made a replay skip it and masqueraded as a leak on the first real NFL run. Each sport's adapter supplies the replay and
+the list of columns to scramble, and should include an injected-leak test (an oracle reading the game's own result) to show the test has power.
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05.md (+81/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05.md b/docs/analysis/nba_confidence_gated_eval_2026-11-05.md
new file mode 100644
index 0000000..4785978
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05.md
@@ -0,0 +1,81 @@
+# NBA game engine: does it beat the close when it is confident? (2026-11-05)
+
+Research only. Nothing deployed, no serving engine changed, nothing written to GCS or the bets table. Every number is UNVALIDATED.
+Shared protocol: `docs/analysis/gated_eval_methodology_2026-11-05.md` (PR `feat/gated-eval-core`). Baseline: `docs/analysis/game_line_harness_2026-11-04.md` (#183).
+Superseded combined run: #196 (NFL and NBA in one PR); the NFL half is its own PR and doc.
+
+## Verdict (NBA)
+**NO. No gate beats the closing line, and the data are large enough to say so.**
+- 0 of 15 gate cells have a positive held-out log-loss gain; 0 of 15 passed the dev screen, so the confirmatory family was empty. Max-T adjusted p over the 15 cells: min 1.000.
+- Every gate's 95% upper bound on the log-loss gain is at most +0.0007 nats per game (best: total with low Kalman uncertainty, -0.0176 [-0.0358, +0.0006]); a break-even-sized edge is about +0.001. Under the pre-registered rule that is NO.
+- Confidence makes it worse: the EDGE gate (top quartile of |model - market|) is -0.067 / -0.096 / -0.103 on moneyline / spread / total, against -0.024 / -0.031 / -0.025 ungated. The engine's large disagreements with the line are mostly its own noise.
+- What this does NOT rule out: a +3% ROI. ROI is far noisier than log loss (minimum detectable ROI 5-17% here); detecting a true +3% needs 6,000-16,000 gated games (about 16-67 NBA seasons at a 20-30% gate). Only a forward test with one frozen gate and timestamped picks could add information.
+
+## What was run
+- Replay: `nba.game.evaluate.evaluate_walk_forward` on the team-game history (2019-20 onward; the 2019-24 rebounds / turnovers backfilled from the player box, so `nan_stats` drops are 0 of 17,730 team-games), scored against BettingPros closing quotes (fresh books only, >= 3 books on the same main line, Consensus excluded, PHO/NOR/UTH mapped; median across books is the close, best across books the best price).
+- Splits (fixed first; season = start year): dev 2021-22 .. 2023-24, held-out 2024-25 and 2025-26. NBA 2026-27 games (in progress) are excluded.
+- Gates (one threshold each, dev-quantile, outcomes never read): EDGE, SD (Kalman rating sd), AGREE (Kalman-only, feature-side and blended margin / total on the same side of the line as the bet), PHASE (both teams >= 20 games played this season), COMBO. The DQ gate (no dropped box-score game in either team's last 10) is degenerate on every market (nothing is dropped after the backfill), so it is not tried: 3 markets x 6 slots = 18, **15 cells tried**.
+- Max-T sign-flip penalty over all 15 cells; Holm over survivors (none).
+- Provenance note: the held-out split was first scored inside #196 jointly with the NFL (family of 29). This directory is the per-sport re-run from the same records file and the same frozen thresholds; every cell statistic is identical to the digit, only the max-T family changed (15 cells). I had already seen the UNGATED all-season results of #183, so the held-out seasons were not blind in aggregate, only to every gated number.
+
+## Held-out results (every cell)
+Positive LL gain = engine better than the close. `ctl best` = ROI of both sides of everything in that subset at the best price (what line shopping alone earns a no-model bettor).
+
+| market | gate | n | cover | LL gain | 95% CI | z | MDE80 | c (z) | ROI close [95% CI] | ROI best | ctl best | gap rho | p maxT | p Holm |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| moneyline (home wins) | NONE | 2641 | 100% | -0.0242 | [-0.0339, -0.0144] | -4.86 | 0.0124 | +0.08 (+0.9) | -4.9% [-10.2%, +0.4%] | -1.2% | -0.5% | +1.00 | - | - |
+| moneyline (home wins) | EDGE | 665 | 25% | -0.0668 | [-0.0992, -0.0343] | -4.03 | 0.0412 | +0.11 (+1.1) | -0.8% [-12.5%, +11.0%] | +3.5% | +4.8% | +1.00 | 1.000 | - |
+| moneyline (home wins) | SD | 838 | 32% | -0.0295 | [-0.0480, -0.0110] | -3.12 | 0.0235 | +0.09 (+0.7) | -11.0% [-21.0%, -1.0%] | -7.5% | -4.6% | +1.00 | 1.000 | - |
+| moneyline (home wins) | AGREE | 1772 | 67% | -0.0343 | [-0.0480, -0.0205] | -4.89 | 0.0174 | +0.06 (+0.7) | -4.9% [-11.5%, +1.8%] | -1.0% | +0.1% | +0.50 | 1.000 | - |
+| moneyline (home wins) | PHASE | 2021 | 77% | -0.0323 | [-0.0434, -0.0213] | -5.74 | 0.0140 | -0.04 (-0.4) | -7.8% [-14.0%, -1.6%] | -4.2% | -0.0% | +1.00 | 1.000 | - |
+| moneyline (home wins) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| moneyline (home wins) | COMBO | 500 | 19% | -0.0895 | [-0.1257, -0.0533] | -4.85 | 0.0459 | -0.01 (-0.1) | -8.9% [-22.0%, +4.1%] | -5.5% | +3.9% | +0.50 | 1.000 | - |
+| spread (home covers) | NONE | 2556 | 100% | -0.0305 | [-0.0409, -0.0201] | -5.74 | 0.0132 | +0.06 (+0.8) | -4.5% [-8.1%, -0.9%] | -3.3% | -3.4% | +1.00 | - | - |
+| spread (home covers) | EDGE | 677 | 26% | -0.0955 | [-0.1293, -0.0618] | -5.55 | 0.0428 | +0.02 (+0.2) | -4.7% [-11.9%, +2.6%] | -3.4% | -3.4% | -0.50 | 1.000 | - |
+| spread (home covers) | SD | 822 | 32% | -0.0387 | [-0.0595, -0.0178] | -3.64 | 0.0265 | +0.05 (+0.5) | -6.1% [-13.0%, +0.8%] | -4.9% | -3.3% | +1.00 | 1.000 | - |
+| spread (home covers) | AGREE | 1788 | 70% | -0.0434 | [-0.0579, -0.0288] | -5.85 | 0.0185 | +0.04 (+0.5) | -4.6% [-9.1%, -0.2%] | -3.4% | -3.4% | +0.50 | 1.000 | - |
+| spread (home covers) | PHASE | 1957 | 77% | -0.0381 | [-0.0504, -0.0258] | -6.08 | 0.0156 | -0.02 (-0.2) | -6.7% [-11.0%, -2.4%] | -5.4% | -3.4% | +0.50 | 1.000 | - |
+| spread (home covers) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| spread (home covers) | COMBO | 536 | 21% | -0.1121 | [-0.1504, -0.0739] | -5.75 | 0.0485 | -0.04 (-0.5) | -7.0% [-15.0%, +1.1%] | -5.8% | -3.4% | -0.50 | 1.000 | - |
+| total (over) | NONE | 2416 | 100% | -0.0247 | [-0.0352, -0.0142] | -4.62 | 0.0133 | +0.08 (+0.9) | -2.4% [-6.2%, +1.4%] | -1.5% | -3.7% | +0.50 | - | - |
+| total (over) | EDGE | 497 | 21% | -0.1034 | [-0.1460, -0.0609] | -4.77 | 0.0540 | -0.00 (-0.0) | -4.9% [-13.5%, +3.8%] | -3.8% | -3.6% | -0.50 | 1.000 | - |
+| total (over) | SD | 766 | 32% | -0.0176 | [-0.0358, +0.0006] | -1.89 | 0.0231 | +0.21 (+1.4) | +0.1% [-6.5%, +6.8%] | +1.1% | -3.7% | +1.00 | 1.000 | - |
+| total (over) | AGREE | 1544 | 64% | -0.0383 | [-0.0542, -0.0223] | -4.70 | 0.0202 | +0.05 (+0.6) | -2.7% [-7.6%, +2.2%] | -1.8% | -3.7% | +0.50 | 1.000 | - |
+| total (over) | PHASE | 1838 | 76% | -0.0260 | [-0.0387, -0.0134] | -4.03 | 0.0161 | +0.09 (+0.9) | -2.0% [-6.5%, +2.4%] | -1.1% | -3.7% | +0.50 | 1.000 | - |
+| total (over) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| total (over) | COMBO | 386 | 16% | -0.1064 | [-0.1574, -0.0553] | -4.08 | 0.0648 | +0.02 (+0.2) | -3.1% [-13.1%, +6.8%] | -2.1% | -3.6% | -0.50 | 1.000 | - |
+
+- No cell has a positive LL gain. Least bad: total SD -0.018, total ungated -0.025, moneyline SD -0.030.
+- Blend c: no cell reaches z > 1.645 (max total SD, c = +0.21, z +1.4). On dev the best was the same cell at z +1.9, and it still lost on log loss (-0.016).
+- ROI at the close is negative or indistinguishable from the no-model control in every cell (0 of 15 have a positive lower CI bound); several NBA cells look better at the best price, but the both-sides control earns that too (`ctl best`), so best-price ROI is mostly line shopping.
+- Inside a gate the edge terciles have 130-290 games each, but rho takes only the values +-1 / +-0.5 with 3 buckets; the cross-gate dose-response (EDGE worse than ungated in 3 of 3 markets) is the usable signal and points the wrong way.
+
+## Power
+Minimum detectable log-loss gain: ungated 0.012-0.013, gated 0.014-0.065 nats per game; minimum detectable ROI 5-17%. A break-even-sized gain (0.001 nats) needs about 0.4-1.6 million games.
+
+## Leakage garble test (NBA replay)
+`nba/game/leak_check.py`: scramble every numeric box-score statistic of the team box AND the player box (which backfills rebounds / turnovers) for every game on or after the cut-off; re-run `build_team_game_stats_from_raw` + `evaluate_walk_forward`; predictions on or before the cut-off must be identical.
+
+| cut-off | games on or before | predictions changed before | predictions changed after (power) |
+|---|---|---|---|
+| 2023-12-01 | 5,005 | 0 | 3,810 |
+| 2025-12-01 | 7,671 | 0 | 1,144 |
+
+**No leak.** Injected-leak unit test (an oracle reading the game's own final margin) is caught. Results: `nba_confidence_gated_eval_2026-11-05/garble_results.json` (re-run from this branch's own code after the `engine` -> `nba_engine` rename: identical counts).
+
+## Limits
+- The replay passes no tip times (8,865 games used the UTC master date, so rest / back-to-back are approximate) and no injury report; not the engine as the live board runs it.
+- Closes are BettingPros last-quote medians (updated within 4 h before / 15 min after the scheduled tip), not Pinnacle; no CLV (single-side opening quotes give no open-to-close pair).
+- NBA coverage now spans 2021-22..2025-26 because #183's player-box backfill merged, so these numbers are not comparable to #183's 2025-26-only NBA table.
+- The gate family is mine. Injury flags and engine versions across retrains are not testable here (no injury input, no second version).
+- Single replay, parameters as shipped; the SESOI (0.001 nats) comes from a ~4.5% vig, not from this data.
+- Also in this PR: `nba/game/market_eval.py` replaced an O(N^2) away-game lookup with a dict (the replay is much faster), and `evaluate.py` records the confidence inputs (additive).
+
+## Reproduce
+    GCS_BUCKET=<bucket> gcloud storage cp -r gs://<bucket>/Odds/bettingpros_nba_games/{moneyline,spread,total} nba_q/
+    GCS_BUCKET=<bucket> python -m nba.game.market_eval --local-dir nba_q --records-pkl nba_rec.pkl
+    python -m nba.game.gated_eval dev  --records nba_rec.pkl --out-dir docs/analysis/nba_confidence_gated_eval_2026-11-05
+    python -m nba.game.gated_eval held --records nba_rec.pkl --out-dir docs/analysis/nba_confidence_gated_eval_2026-11-05
+    GCS_BUCKET=<bucket> python -m nba.game.leak_check --cutoffs 2023-12-01,2025-12-01
+Committed outputs in `docs/analysis/nba_confidence_gated_eval_2026-11-05/`: `frozen.json`, `dev_report.md`, `dev_results.json`, `held_report.md`, `held_results.json`, `garble_results.json`.
+The replay takes about 10 minutes on a laptop.
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_report.md (+28/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_report.md b/docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_report.md
new file mode 100644
index 0000000..a347ccd
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_report.md
@@ -0,0 +1,28 @@
+# DEV split (gates-v1-2026-11-05, nba)
+
+gate cells tried on dev: 15; survivors (dev gain > 0, c > 0, n >= 100): 0
+
+| market | gate | n | cover | LL gain | 95% CI | z | MDE80 | c (z) | ROI close [95% CI] | ROI best | ctl best | gap rho |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| moneyline (home wins) | NONE | 3718 | 100% | -0.0324 | [-0.0405, -0.0244] | -7.88 | 0.0102 | -0.07 (-0.9) | -3.6% [-7.8%, +0.7%] | -0.7% | -1.6% | -0.50 |
+| moneyline (home wins) | EDGE | 930 | 25% | -0.0985 | [-0.1261, -0.0708] | -6.99 | 0.0351 | -0.08 (-0.9) | -5.3% [-15.2%, +4.6%] | -2.3% | -1.1% | -0.50 |
+| moneyline (home wins) | SD | 1240 | 33% | -0.0385 | [-0.0535, -0.0234] | -5.02 | 0.0191 | -0.11 (-0.9) | -3.7% [-11.7%, +4.3%] | -0.5% | -1.0% | -0.50 |
+| moneyline (home wins) | AGREE | 2374 | 64% | -0.0434 | [-0.0550, -0.0318] | -7.33 | 0.0147 | -0.05 (-0.6) | -4.0% [-9.6%, +1.6%] | -1.2% | -1.3% | -0.50 |
+| moneyline (home wins) | PHASE | 2849 | 77% | -0.0315 | [-0.0412, -0.0219] | -6.41 | 0.0122 | -0.04 (-0.4) | -1.3% [-6.3%, +3.8%] | +1.8% | -1.2% | -1.00 |
+| moneyline (home wins) | DQ | - | not applicable / degenerate | | | | | | | | | |
+| moneyline (home wins) | COMBO | 663 | 18% | -0.0980 | [-0.1299, -0.0660] | -6.01 | 0.0406 | -0.06 (-0.6) | -3.0% [-15.0%, +9.1%] | +0.2% | -0.7% | -0.50 |
+| spread (home covers) | NONE | 3407 | 100% | -0.0386 | [-0.0479, -0.0293] | -8.12 | 0.0118 | -0.06 (-1.0) | -5.0% [-8.0%, -2.1%] | -4.2% | -3.8% | -1.00 |
+| spread (home covers) | EDGE | 852 | 25% | -0.1211 | [-0.1536, -0.0886] | -7.30 | 0.0412 | -0.09 (-1.2) | -7.2% [-13.7%, -0.8%] | -6.4% | -3.8% | -1.00 |
+| spread (home covers) | SD | 1136 | 33% | -0.0480 | [-0.0663, -0.0297] | -5.14 | 0.0232 | -0.11 (-1.0) | -9.1% [-14.7%, -3.5%] | -8.3% | -3.8% | -0.50 |
+| spread (home covers) | AGREE | 2404 | 71% | -0.0506 | [-0.0634, -0.0378] | -7.74 | 0.0163 | -0.04 (-0.7) | -3.9% [-7.5%, -0.2%] | -3.0% | -3.8% | -1.00 |
+| spread (home covers) | PHASE | 2624 | 77% | -0.0411 | [-0.0521, -0.0300] | -7.30 | 0.0140 | -0.08 (-1.1) | -6.5% [-10.0%, -3.0%] | -5.7% | -3.7% | +0.50 |
+| spread (home covers) | DQ | - | not applicable / degenerate | | | | | | | | | |
+| spread (home covers) | COMBO | 664 | 19% | -0.1194 | [-0.1567, -0.0821] | -6.28 | 0.0473 | -0.07 (-0.9) | -6.0% [-13.2%, +1.3%] | -5.1% | -3.8% | -0.50 |
+| total (over) | NONE | 3310 | 100% | -0.0309 | [-0.0402, -0.0215] | -6.45 | 0.0119 | +0.02 (+0.3) | -4.4% [-7.7%, -1.1%] | -3.9% | -4.0% | +1.00 |
+| total (over) | EDGE | 828 | 25% | -0.0871 | [-0.1192, -0.0551] | -5.33 | 0.0406 | +0.04 (+0.5) | -2.8% [-9.5%, +3.8%] | -2.3% | -4.0% | -0.50 |
+| total (over) | SD | 1104 | 33% | -0.0156 | [-0.0301, -0.0011] | -2.11 | 0.0184 | +0.23 (+1.9) | +0.4% [-5.1%, +5.9%] | +1.0% | -4.0% | +1.00 |
+| total (over) | AGREE | 1980 | 60% | -0.0474 | [-0.0623, -0.0324] | -6.21 | 0.0190 | +0.00 (+0.0) | -6.3% [-10.6%, -1.9%] | -5.7% | -4.0% | +1.00 |
+| total (over) | PHASE | 2539 | 77% | -0.0245 | [-0.0345, -0.0145] | -4.79 | 0.0127 | +0.10 (+1.2) | -3.5% [-7.3%, +0.2%] | -3.0% | -4.0% | +1.00 |
+| total (over) | DQ | - | not applicable / degenerate | | | | | | | | | |
+| total (over) | COMBO | 550 | 17% | -0.0681 | [-0.1076, -0.0287] | -3.39 | 0.0500 | +0.14 (+1.4) | +1.9% [-6.3%, +10.1%] | +2.5% | -4.0% | -0.50 |
+
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_results.json (+1274/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_results.json b/docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_results.json
new file mode 100644
index 0000000..8898588
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/dev_results.json
@@ -0,0 +1,1274 @@
+{
+ "nba|moneyline (home wins)|NONE": {
+  "n": 3718,
+  "coverage": 1.0,
+  "dates": 623,
+  "gain": -0.03244973105749153,
+  "gain_se": 0.004119099323449517,
+  "gain_z": -7.877870502602175,
+  "gain_lo": -0.04052316573145258,
+  "gain_hi": -0.024376296383530473,
+  "p_one_sided": 0.9999999999999983,
+  "ll_model": 0.6387942733514875,
+  "ll_market": 0.6063445422939959,
+  "mde80": 0.010242140467757224,
+  "n_for_sesoi": 390023.5589812025,
+  "c": -0.06685657234250171,
+  "c_se": 0.07311277456654605,
+  "c_z": -0.9144307918672947,
+  "roi_med": -0.03556399969826378,
+  "roi_med_se": 0.021812154589605903,
+  "roi_med_lo": -0.07831582269389134,
+  "roi_med_hi": 0.007187823297363789,
+  "roi_best": -0.0074451074781226026,
+  "roi_best_se": 0.022874075254352283,
+  "roi_best_lo": -0.052278294976653074,
+  "roi_best_hi": 0.03738808002040787,
+  "ctl_roi_med": -0.040473659932596086,
+  "ctl_roi_best": -0.016229028516730224,
+  "ctl_shopping_worth": 0.02424463141586586,
+  "roi_mde80": 0.054235922387055074,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-4%",
+    "n": 1239.0,
+    "mean_edge": 0.021162698180856667,
+    "win_rate": 0.5068603712671509,
+    "mkt_implied": 0.4871881593052946,
+    "gap": 0.019672211961856312,
+    "roi_med": -0.0015154819140342664,
+    "roi_med_se": 0.034626185957350314,
+    "roi_best": 0.028202479600176546,
+    "roi_best_se": 0.036499286688722425
+   },
+   {
+    "bucket": "4%-10%",
+    "n": 1239.0,
+    "mean_edge": 0.07058626030698593,
+    "win_rate": 0.44229217110573044,
+    "mkt_implied": 0.453403329835074,
+    "gap": -0.01111115872934354,
+    "roi_med": -0.06404624927676526,
+    "roi_med_se": 0.03506038513858915,
+    "roi_best": -0.03823814848706886,
+    "roi_best_se": 0.03645908389241352
+   },
+   {
+    "bucket": "10%+",
+    "n": 1240.0,
+    "mean_edge": 0.16761918429924538,
+    "win_rate": 0.38548387096774195,
+    "mkt_implied": 0.3931085838410312,
+    "gap": -0.007624712873289252,
+    "roi_med": -0.041125778978019445,
+    "roi_med_se": 0.04302136673716197,
+    "roi_best": -0.012295738590967956,
+    "roi_best_se": 0.044836252181151004
+   }
+  ]
+ },
+ "nba|moneyline (home wins)|EDGE": {
+  "n": 930,
+  "coverage": 0.25013448090371165,
+  "dates": 444,
+  "gain": -0.09847426022995333,
+  "gain_se": 0.014097321404877215,
+  "gain_z": -6.9853170968978855,
+  "gain_lo": -0.12610501018351267,
+  "gain_hi": -0.07084351027639399,
+  "p_one_sided": 0.9999999999985789,
+  "ll_model": 0.7118041725289225,
+  "ll_market": 0.613329912298969,
+  "mde80": 0.035052989673227196,
+  "n_for_sesoi": 1142702.2390791764,
+  "c": -0.07580702479089266,
+  "c_se": 0.08673719753264159,
+  "c_z": -0.8739851753034146,
+  "roi_med": -0.05257536448114134,
+  "roi_med_se": 0.05051581057064786,
+  "roi_med_lo": -0.15158635319961114,
+  "roi_med_hi": 0.04643562423732845,
+  "roi_best": -0.02316894871662452,
+  "roi_best_se": 0.05265518254710841,
+  "roi_best_lo": -0.126373106508957,
+  "roi_best_hi": 0.08003520907570796,
+  "ctl_roi_med": -0.034782437857559086,
+  "ctl_roi_best": -0.010683946997777265,
+  "ctl_shopping_worth": 0.024098490859781822,
+  "roi_mde80": 0.1256075629839159,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-15%",
+    "n": 310.0,
+    "mean_edge": 0.1340581903791947,
+    "win_rate": 0.4161290322580645,
+    "mkt_implied": 0.41163493062366174,
+    "gap": 0.004494101634402781,
+    "roi_med": -0.011656156474644207,
+    "roi_med_se": 0.08503946219592297,
+    "roi_best": 0.016453501609784774,
+    "roi_best_se": 0.08724848427191673
+   },
+   {
+    "bucket": "15%-20%",
+    "n": 310.0,
+    "mean_edge": 0.1704389753149339,
+    "win_rate": 0.34516129032258064,
+    "mkt_implied": 0.3939224606784257,
+    "gap": -0.04876117035584504,
+    "roi_med": -0.1420645437773677,
+    "roi_med_se": 0.07959004280514353,
+    "roi_best": -0.11592599404621087,
+    "roi_best_se": 0.08404498592130272
+   },
+   {
+    "bucket": "20%+",
+    "n": 310.0,
+    "mean_edge": 0.2549431811166752,
+    "win_rate": 0.34516129032258064,
+    "mkt_implied": 0.3413703313405694,
+    "gap": 0.003790958982011261,
+    "roi_med": -0.004005393191412092,
+    "roi_med_se": 0.09198692418144971,
+    "roi_best": 0.02996564628655253,
+    "roi_best_se": 0.09609729920876868
+   }
+  ]
+ },
+ "nba|moneyline (home wins)|SD": {
+  "n": 1240,
+  "coverage": 0.3335126412049489,
+  "dates": 368,
+  "gain": -0.038472359357528865,
+  "gain_se": 0.007667908660869771,
+  "gain_z": -5.0173210270301976,
+  "gain_lo": -0.053501460332833616,
+  "gain_hi": -0.023443258382224115,
+  "p_one_sided": 0.99999973801513,
+  "ll_model": 0.6394150004076373,
+  "ll_market": 0.6009426410501085,
+  "mde80": 0.019066254885252685,
+  "n_for_sesoi": 450767.3734332832,
+  "c": -0.10925633970876186,
+  "c_se": 0.12388109624937998,
+  "c_z": -0.8819452121155142,
+  "roi_med": -0.03714283908043182,
+  "roi_med_se": 0.04096440766984433,
+  "roi_med_lo": -0.1174330781133267,
+  "roi_med_hi": 0.04314739995246306,
+  "roi_best": -0.005447610431092714,
+  "roi_best_se": 0.04284010003004189,
+  "roi_best_lo": -0.08941420648997482,
+  "roi_best_hi": 0.0785189856277894,
+  "ctl_roi_med": -0.03558417647718363,
+  "ctl_roi_best": -0.009560505902877641,
+  "ctl_shopping_worth": 0.026023670574305987,
+  "roi_mde80": 0.10185799967106791,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-4%",
+    "n": 413.0,
+    "mean_edge": 0.021788408159286968,
+    "win_rate": 0.4891041162227603,
+    "mkt_implied": 0.4649607049669171,
+    "gap": 0.024143411255843183,
+    "roi_med": 0.014246951422894907,
+    "roi_med_se": 0.06611381240193172,
+    "roi_best": 0.04940956550030633,
+    "roi_best_se": 0.0694988426011713
+   },
+   {
+    "bucket": "4%-11%",
+    "n": 413.0,
+    "mean_edge": 0.07394172205668913,
+    "win_rate": 0.3898305084745763,
+    "mkt_implied": 0.41356428678121526,
+    "gap": -0.023733778306638975,
+    "roi_med": -0.11247782403444986,
+    "roi_med_se": 0.06393473596525939,
+    "roi_best": -0.08568280919420196,
+    "roi_best_se": 0.06618853728658286
+   },
+   {
+    "bucket": "11%+",
+    "n": 414.0,
+    "mean_edge": 0.1761585829391254,
+    "win_rate": 0.35507246376811596,
+    "mkt_implied": 0.3666944548949732,
+    "gap": -0.011621991126857245,
+    "roi_med": -0.013255483263679367,
+    "roi_med_se": 0.08488182009233847,
+    "roi_best": 0.019869112828560232,
+    "roi_best_se": 0.08880552776013978
+   }
+  ]
+ },
+ "nba|moneyline (home wins)|AGREE": {
+  "n": 2374,
+  "coverage": 0.6385153308230231,
+  "dates": 572,
+  "gain": -0.04340831209130802,
+  "gain_se": 0.005918554604583787,
+  "gain_z": -7.33427584797296,
+  "gain_lo": -0.055008679116292244,
+  "gain_hi": -0.0318079450663238,
+  "p_one_sided": 0.9999999999998885,
+  "ll_model": 0.6508555228373976,
+  "ll_market": 0.6074472107460894,
+  "mde80": 0.014716486024297586,
+  "n_for_sesoi": 514148.9571845438,
+  "c": -0.0455059298712247,
+  "c_se": 0.07644741990136471,
+  "c_z": -0.5952578900627141,
+  "roi_med": -0.04027774848181608,
+  "roi_med_se": 0.028499017670344705,
+  "roi_med_lo": -0.0961358231156917,
+  "roi_med_hi": 0.015580326152059537,
+  "roi_best": -0.011709753897474492,
+  "roi_best_se": 0.029764698735893037,
+  "roi_best_lo": -0.07004856341982484,
+  "roi_best_hi": 0.046629055624875855,
+  "ctl_roi_med": -0.03716613923733423,
+  "ctl_roi_best": -0.012839711590703679,
+  "ctl_shopping_worth": 0.024326427646630552,
+  "roi_mde80": 0.0708628074373121,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-7%",
+    "n": 791.0,
+    "mean_edge": 0.04315093316429122,
+    "win_rate": 0.4804045512010114,
+    "mkt_implied": 0.4828181612876584,
+    "gap": -0.0024136100866470334,
+    "roi_med": -0.03644539369459852,
+    "roi_med_se": 0.04534879303117463,
+    "roi_best": -0.0102411472884733,
+    "roi_best_se": 0.04720249919962588
+   },
+   {
+    "bucket": "7%-13%",
+    "n": 791.0,
+    "mean_edge": 0.09738901116709274,
+    "win_rate": 0.42098609355246525,
+    "mkt_implied": 0.42184138799055326,
+    "gap": -0.0008552944380880168,
+    "roi_med": -0.043285439421152865,
+    "roi_med_se": 0.0485339268493573,
+    "roi_best": -0.013757388570803608,
+    "roi_best_se": 0.05068674660465533
+   },
+   {
+    "bucket": "13%+",
+    "n": 792.0,
+    "mean_edge": 0.19192472584375847,
+    "win_rate": 0.369949494949495,
+    "mkt_implied": 0.380511518338739,
+    "gap": -0.010562023389244002,
+    "roi_med": -0.041101371087464665,
+    "roi_med_se": 0.05472044758730772,
+    "roi_best": -0.011131456929187357,
+    "roi_best_se": 0.0570592818857956
+   }
+  ]
+ },
+ "nba|moneyline (home wins)|PHASE": {
+  "n": 2849,
+  "coverage": 0.7662721893491125,
+  "dates": 501,
+  "gain": -0.03152307201777894,
+  "gain_se": 0.004918368008928069,
+  "gain_z": -6.40925444386363,
+  "gain_lo": -0.04116307331527795,
+  "gain_hi": -0.021883070720279924,
+  "p_one_sided": 0.9999999999268835,
+  "ll_model": 0.6359286810758589,
+  "ll_market": 0.60440560905808,
+  "mde80": 0.012229522054199643,
+  "n_for_sesoi": 426099.88636166893,
+  "c": -0.038255469542330556,
+  "c_se": 0.08505392887763041,
+  "c_z": -0.4497789819606079,
+  "roi_med": -0.012535967375487145,
+  "roi_med_se": 0.025892875155375868,
+  "roi_med_lo": -0.06328600268002385,
+  "roi_med_hi": 0.03821406792904956,
+  "roi_best": 0.017541192216078746,
+  "roi_best_se": 0.027171859912940716,
+  "roi_best_lo": -0.035715653213285056,
+  "roi_best_hi": 0.07079803764544254,
+  "ctl_roi_med": -0.03701791026100852,
+  "ctl_roi_best": -0.011895805713658706,
+  "ctl_shopping_worth": 0.025122104547349818,
+  "roi_mde80": 0.0643826340738421,
+  "mono_gap_rho": -1.0,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-4%",
+    "n": 950.0,
+    "mean_edge": 0.021160379664924688,
+    "win_rate": 0.5063157894736842,
+    "mkt_implied": 0.4803738213798112,
+    "gap": 0.025941968093872947,
+    "roi_med": 0.01882286843823034,
+    "roi_med_se": 0.04152413684456529,
+    "roi_best": 0.05088672044902026,
+    "roi_best_se": 0.04380704306173037
+   },
+   {
+    "bucket": "4%-10%",
+    "n": 949.0,
+    "mean_edge": 0.07117675010823095,
+    "win_rate": 0.44783983140147526,
+    "mkt_implied": 0.44617741418572643,
+    "gap": 0.0016624172157488348,
+    "roi_med": -0.030728547584208843,
+    "roi_med_se": 0.04151431199695331,
+    "roi_best": -0.0020886283442631717,
+    "roi_best_se": 0.04327018486626381
+   },
+   {
+    "bucket": "10%+",
+    "n": 950.0,
+    "mean_edge": 0.16932059210186942,
+    "win_rate": 0.38421052631578945,
+    "mkt_implied": 0.38702729096129934,
+    "gap": -0.002816764645509895,
+    "roi_med": -0.025721373064913136,
+    "roi_med_se": 0.05021236702293715,
+    "roi_best": 0.0038048215744682537,
+    "roi_best_se": 0.05233040044352814
+   }
+  ]
+ },
+ "nba|moneyline (home wins)|DQ": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nba|moneyline (home wins)|COMBO": {
+  "n": 663,
+  "coverage": 0.17832167832167833,
+  "dates": 336,
+  "gain": -0.09797540191026641,
+  "gain_se": 0.01631011451341977,
+  "gain_z": -6.007033355262675,
+  "gain_lo": -0.12994322635656916,
+  "gain_hi": -0.06600757746396366,
+  "p_one_sided": 0.9999999990552567,
+  "ll_model": 0.7075989280645745,
+  "ll_market": 0.609623526154308,
+  "mde80": 0.040555099737618255,
+  "n_for_sesoi": 1090446.784064773,
+  "c": -0.05897266754300582,
+  "c_se": 0.09827829619330322,
+  "c_z": -0.6000578950515452,
+  "roi_med": -0.02976947477305725,
+  "roi_med_se": 0.061507225130196894,
+  "roi_med_lo": -0.15032363602824317,
+  "roi_med_hi": 0.09078468648212866,
+  "roi_best": 0.0015034991221180493,
+  "roi_best_se": 0.06424282386236155,
+  "roi_best_lo": -0.1244124356481106,
+  "roi_best_hi": 0.1274194338923467,
+  "ctl_roi_med": -0.032284390958436104,
+  "ctl_roi_best": -0.007111937256601183,
+  "ctl_shopping_worth": 0.02517245370183492,
+  "roi_mde80": 0.15293771528623457,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -1.0,
+  "buckets": [
+   {
+    "bucket": "0%-15%",
+    "n": 221.0,
+    "mean_edge": 0.13425299982949782,
+    "win_rate": 0.416289592760181,
+    "mkt_implied": 0.4006826818505299,
+    "gap": 0.015606910909651106,
+    "roi_med": 0.02167629408551987,
+    "roi_med_se": 0.10907602165958767,
+    "roi_best": 0.050804375156003966,
+    "roi_best_se": 0.11177705838852288
+   },
+   {
+    "bucket": "15%-20%",
+    "n": 221.0,
+    "mean_edge": 0.17241144244815249,
+    "win_rate": 0.3755656108597285,
+    "mkt_implied": 0.39079689620425884,
+    "gap": -0.015231285344530332,
+    "roi_med": -0.04368581237401381,
+    "roi_med_se": 0.10132524402494535,
+    "roi_best": -0.011066720676329628,
+    "roi_best_se": 0.10771930963796031
+   },
+   {
+    "bucket": "20%+",
+    "n": 221.0,
+    "mean_edge": 0.2582316717495671,
+    "win_rate": 0.3167420814479638,
+    "mkt_implied": 0.3319034521552633,
+    "gap": -0.015161370707299504,
+    "roi_med": -0.06729890603067784,
+    "roi_med_se": 0.10355467706457282,
+    "roi_best": -0.03522715711332023,
+    "roi_best_se": 0.10811184616567657
+   }
+  ]
+ },
+ "nba|spread (home covers)|NONE": {
+  "n": 3407,
+  "coverage": 1.0,
+  "dates": 606,
+  "gain": -0.03855719747479492,
+  "gain_se": 0.004747871923409114,
+  "gain_z": -8.120943044965227,
+  "gain_lo": -0.047863026444676784,
+  "gain_hi": -0.029251368504913056,
+  "p_one_sided": 0.9999999999999998,
+  "ll_model": 0.7316020264315138,
+  "ll_market": 0.693044828956719,
+  "mde80": 0.011805583537556761,
+  "n_for_sesoi": 474839.7316702217,
+  "c": -0.0625267895175522,
+  "c_se": 0.06322549254089574,
+  "c_z": -0.9889490299677522,
+  "roi_med": -0.05045520055416251,
+  "roi_med_se": 0.01522279416117663,
+  "roi_med_lo": -0.08029187711006872,
+  "roi_med_hi": -0.020618523998256318,
+  "roi_best": -0.04216657859454769,
+  "roi_best_se": 0.015354880138700377,
+  "roi_best_lo": -0.07226214366640044,
+  "roi_best_hi": -0.012071013522694952,
+  "ctl_roi_med": -0.045901831271223895,
+  "ctl_roi_best": -0.03753502314605753,
+  "ctl_shopping_worth": 0.008366808125166367,
+  "roi_mde80": 0.037851477681765694,
+  "mono_gap_rho": -1.0,
+  "mono_roi_rho": -1.0,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 1136.0,
+    "mean_edge": 0.026544712031952567,
+    "win_rate": 0.5052816901408451,
+    "mkt_implied": 0.4999941418151554,
+    "gap": 0.005287548325689728,
+    "roi_med": -0.03584903374154661,
+    "roi_med_se": 0.026641625073467862,
+    "roi_best": -0.027897971698095367,
+    "roi_best_se": 0.026847423377313315
+   },
+   {
+    "bucket": "5%-12%",
+    "n": 1135.0,
+    "mean_edge": 0.08526705432478605,
+    "win_rate": 0.49427312775330395,
+    "mkt_implied": 0.49993116219413336,
+    "gap": -0.005658034440829407,
+    "roi_med": -0.056656691770637715,
+    "roi_med_se": 0.02699167002412917,
+    "roi_best": -0.048209811075925146,
+    "roi_best_se": 0.027220599369141247
+   },
+   {
+    "bucket": "12%+",
+    "n": 1136.0,
+    "mean_edge": 0.18502234672521642,
+    "win_rate": 0.49295774647887325,
+    "mkt_implied": 0.49970409341349126,
+    "gap": -0.006746346934618008,
+    "roi_med": -0.05886533520947263,
+    "roi_med_se": 0.02811131776140482,
+    "roi_best": -0.05039727275652522,
+    "roi_best_se": 0.02836172161107501
+   }
+  ]
+ },
+ "nba|spread (home covers)|EDGE": {
+  "n": 852,
+  "coverage": 0.2500733783387144,
+  "dates": 423,
+  "gain": -0.1211312238401942,
+  "gain_se": 0.016588195115751665,
+  "gain_z": -7.302254584959128,
+  "gain_lo": -0.15364408626706746,
+  "gain_hi": -0.08861836141332094,
+  "p_one_sided": 0.9999999999998586,
+  "ll_model": 0.8143035345617841,
+  "ll_market": 0.6931723107215901,
+  "mde80": 0.04124654715531651,
+  "n_for_sesoi": 1449488.5597048579,
+  "c": -0.09155285378651429,
+  "c_se": 0.07508331375236864,
+  "c_z": -1.2193502019431859,
+  "roi_med": -0.072214817614772,
+  "roi_med_se": 0.03284275392791934,
+  "roi_med_lo": -0.13658661531349392,
+  "roi_med_hi": -0.00784301991605009,
+  "roi_best": -0.06400796856748941,
+  "roi_best_se": 0.03314321014359587,
+  "roi_best_lo": -0.12896866044893732,
+  "roi_best_hi": 0.0009527233139584868,
+  "ctl_roi_med": -0.045759919365901715,
+  "ctl_roi_best": -0.03772407984052894,
+  "ctl_shopping_worth": 0.008035839525372776,
+  "roi_mde80": 0.08166350764177144,
+  "mono_gap_rho": -1.0,
+  "mono_roi_rho": -1.0,
+  "buckets": [
+   {
+    "bucket": "0%-17%",
+    "n": 284.0,
+    "mean_edge": 0.1550293262985005,
+    "win_rate": 0.5105633802816901,
+    "mkt_implied": 0.500011695116539,
+    "gap": 0.010551685165151148,
+    "roi_med": -0.025711546201660093,
+    "roi_med_se": 0.05571771843844767,
+    "roi_best": -0.016916709777103862,
+    "roi_best_se": 0.05618982204031844
+   },
+   {
+    "bucket": "17%-22%",
+    "n": 284.0,
+    "mean_edge": 0.19215697402409943,
+    "win_rate": 0.4753521126760563,
+    "mkt_implied": 0.49976168037462865,
+    "gap": -0.024409567698572332,
+    "roi_med": -0.09239850060887576,
+    "roi_med_se": 0.056637526143313716,
+    "roi_best": -0.08458878028574922,
+    "roi_best_se": 0.057094428240551
+   },
+   {
+    "bucket": "22%+",
+    "n": 284.0,
+    "mean_edge": 0.26323858689971175,
+    "win_rate": 0.47183098591549294,
+    "mkt_implied": 0.49945935634674893,
+    "gap": -0.02762837043125599,
+    "roi_med": -0.09853440603378014,
+    "roi_med_se": 0.05528021877537313,
+    "roi_best": -0.09051841563961517,
+    "roi_best_se": 0.055763322782881576
+   }
+  ]
+ },
+ "nba|spread (home covers)|SD": {
+  "n": 1136,
+  "coverage": 0.3334311711182859,
+  "dates": 355,
+  "gain": -0.04801281432642829,
+  "gain_se": 0.009344809711418215,
+  "gain_z": -5.137912467897821,
+  "gain_lo": -0.06632864136080799,
+  "gain_hi": -0.029696987292048588,
+  "p_one_sided": 0.9999998610963899,
+  "ll_model": 0.7409427860445815,
+  "ll_market": 0.6929299717181532,
+  "mde80": 0.02323586934744139,
+  "n_for_sesoi": 613332.7892404322,
+  "c": -0.11152145207905718,
+  "c_se": 0.10784187614368136,
+  "c_z": -1.034120103126483,
+  "roi_med": -0.0907862618462539,
+  "roi_med_se": 0.02868007100971816,
+  "roi_med_lo": -0.14699920102530148,
+  "roi_med_hi": -0.0345733226672063,
+  "roi_best": -0.08292418185979983,
+  "roi_best_se": 0.028915619583757133,
+  "roi_best_lo": -0.13959879624396382,
+  "roi_best_hi": -0.02624956747563585,
+  "ctl_roi_med": -0.045973919006904514,
+  "ctl_roi_best": -0.03752133864157603,
+  "ctl_shopping_worth": 0.008452580365328484,
+  "roi_mde80": 0.07131299656566421,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-6%",
+    "n": 379.0,
+    "mean_edge": 0.02812091727523468,
+    "win_rate": 0.49340369393139843,
+    "mkt_implied": 0.49982156273352735,
+    "gap": -0.006417868802128912,
+    "roi_med": -0.05810698606758714,
+    "roi_med_se": 0.04750417827981483,
+    "roi_best": -0.05052673087697857,
+    "roi_best_se": 0.04782895052650708
+   },
+   {
+    "bucket": "6%-13%",
+    "n": 378.0,
+    "mean_edge": 0.08940961582739963,
+    "win_rate": 0.4470899470899471,
+    "mkt_implied": 0.4998630951114348,
+    "gap": -0.05277314802148769,
+    "roi_med": -0.14675814161427422,
+    "roi_med_se": 0.04821872655729065,
+    "roi_best": -0.13827816151647124,
+    "roi_best_se": 0.04868549313529492
+   },
+   {
+    "bucket": "13%+",
+    "n": 379.0,
+    "mean_edge": 0.19598937186817825,
+    "win_rate": 0.48812664907651715,
+    "mkt_implied": 0.4993688657615839,
+    "gap": -0.011242216685066753,
+    "roi_med": -0.06764134091697425,
+    "roi_med_se": 0.048406018691742714,
+    "roi_best": -0.06011370590272191,
+    "roi_best_se": 0.0487874113483228
+   }
+  ]
+ },
+ "nba|spread (home covers)|AGREE": {
+  "n": 2404,
+  "coverage": 0.705606105077781,
+  "dates": 574,
+  "gain": -0.0506252264280129,
+  "gain_se": 0.0065424190353570956,
+  "gain_z": -7.737998155486489,
+  "gain_lo": -0.0634483677373128,
+  "gain_hi": -0.03780208511871299,
+  "p_one_sided": 0.999999999999995,
+  "ll_model": 0.7437130662805657,
+  "ll_market": 0.6930878398525527,
+  "mde80": 0.016267724931415418,
+  "n_for_sesoi": 636191.8541638444,
+  "c": -0.042978768487896446,
+  "c_se": 0.06433330004166886,
+  "c_z": -0.668064104593717,
+  "roi_med": -0.03867106403324709,
+  "roi_med_se": 0.018548820767868873,
+  "roi_med_lo": -0.07502675273827009,
+  "roi_med_hi": -0.002315375328224102,
+  "roi_best": -0.030085152345467082,
+  "roi_best_se": 0.018726523798877095,
+  "roi_best_lo": -0.06678913899126618,
+  "roi_best_hi": 0.00661883430033202,
+  "ctl_roi_med": -0.04585736778283405,
+  "ctl_roi_best": -0.037628449225298434,
+  "ctl_shopping_worth": 0.008228918557535617,
+  "roi_mde80": 0.046121642839305955,
+  "mono_gap_rho": -1.0,
+  "mono_roi_rho": -1.0,
+  "buckets": [
+   {
+    "bucket": "0%-9%",
+    "n": 801.0,
+    "mean_edge": 0.05485784433092754,
+    "win_rate": 0.519350811485643,
+    "mkt_implied": 0.500334615673862,
+    "gap": 0.019016195811781045,
+    "roi_med": -0.009692693876981219,
+    "roi_med_se": 0.03316902028375939,
+    "roi_best": -0.001079736111124652,
+    "roi_best_se": 0.03345417866501198
+   },
+   {
+    "bucket": "9%-14%",
+    "n": 801.0,
+    "mean_edge": 0.11393226429022628,
+    "win_rate": 0.50187265917603,
+    "mkt_implied": 0.4998109107932352,
+    "gap": 0.0020617483827947702,
+    "roi_med": -0.04193572359675567,
+    "roi_med_se": 0.03319809684815264,
+    "roi_best": -0.03308724646862464,
+    "roi_best_se": 0.03348710356580381
+   },
+   {
+    "bucket": "14%+",
+    "n": 802.0,
+    "mean_edge": 0.20702138200716724,
+    "win_rate": 0.49002493765586036,
+    "mkt_implied": 0.49973309333217514,
+    "gap": -0.009708155676314778,
+    "roi_med": -0.06435271264272166,
+    "roi_med_se": 0.03333089645755604,
+    "roi_best": -0.05605605136175022,
+    "roi_best_se": 0.03364114561247938
+   }
+  ]
+ },
+ "nba|spread (home covers)|PHASE": {
+  "n": 2624,
+  "coverage": 0.7701790431464631,
+  "dates": 484,
+  "gain": -0.0410714044945379,
+  "gain_se": 0.005624169308475179,
+  "gain_z": -7.302661467293764,
+  "gain_lo": -0.05209477633914925,
+  "gain_hi": -0.030048032649926552,
+  "p_one_sided": 0.9999999999998589,
+  "ll_model": 0.734125306210185,
+  "ll_market": 0.6930539017156471,
+  "mde80": 0.013984496985523532,
+  "n_for_sesoi": 513165.5931816183,
+  "c": -0.08076510082637443,
+  "c_se": 0.07258310039609947,
+  "c_z": -1.1127259704480006,
+  "roi_med": -0.06526608151302349,
+  "roi_med_se": 0.01775785977176495,
+  "roi_med_lo": -0.1000714866656828,
+  "roi_med_hi": -0.030460676360364182,
+  "roi_best": -0.05698396241654315,
+  "roi_best_se": 0.017914233676164126,
+  "roi_best_lo": -0.09209586042182484,
+  "roi_best_hi": -0.021872064411261466,
+  "ctl_roi_med": -0.045893475217107335,
+  "ctl_roi_best": -0.037482108613538824,
+  "ctl_shopping_worth": 0.008411366603568511,
+  "roi_mde80": 0.04415491832249355,
+  "mono_gap_rho": 0.5,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 875.0,
+    "mean_edge": 0.02719490959878481,
+    "win_rate": 0.49142857142857144,
+    "mkt_implied": 0.500077493213772,
+    "gap": -0.008648921785200603,
+    "roi_med": -0.062356873681398105,
+    "roi_med_se": 0.030021069886863583,
+    "roi_best": -0.05442218408001687,
+    "roi_best_se": 0.03026721660369179
+   },
+   {
+    "bucket": "5%-12%",
+    "n": 874.0,
+    "mean_edge": 0.08693774495184199,
+    "win_rate": 0.4816933638443936,
+    "mkt_implied": 0.49983872161229065,
+    "gap": -0.018145357767897052,
+    "roi_med": -0.08043623703454643,
+    "roi_med_se": 0.031126467364043047,
+    "roi_best": -0.0719915545802271,
+    "roi_best_se": 0.031391417316421255
+   },
+   {
+    "bucket": "12%+",
+    "n": 875.0,
+    "mean_edge": 0.18743109487075987,
+    "win_rate": 0.496,
+    "mkt_implied": 0.49962772624838614,
+    "gap": -0.0036277262483861428,
+    "roi_med": -0.053022471143721946,
+    "roi_med_se": 0.03216004661327268,
+    "roi_best": -0.04455530012328687,
+    "roi_best_se": 0.032462694271330396
+   }
+  ]
+ },
+ "nba|spread (home covers)|DQ": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nba|spread (home covers)|COMBO": {
+  "n": 664,
+  "coverage": 0.19489286762547695,
+  "dates": 333,
+  "gain": -0.11939521884969298,
+  "gain_se": 0.019017354553249023,
+  "gain_z": -6.2782243721325,
+  "gain_lo": -0.15666923377406106,
+  "gain_hi": -0.0821212039253249,
+  "p_one_sided": 0.9999999998287693,
+  "ll_model": 0.8124296140008144,
+  "ll_market": 0.6930343951511212,
+  "mde80": 0.0472866520966537,
+  "n_for_sesoi": 1484722.2377626156,
+  "c": -0.07238226727365656,
+  "c_se": 0.08380464249066631,
+  "c_z": -0.8637023573212914,
+  "roi_med": -0.05961194523939876,
+  "roi_med_se": 0.037077398833451146,
+  "roi_med_lo": -0.132283646952963,
+  "roi_med_hi": 0.013059756474165483,
+  "roi_best": -0.051231857986593715,
+  "roi_best_se": 0.03743258232987824,
+  "roi_best_lo": -0.12459971935315507,
+  "roi_best_hi": 0.022136003379967642,
+  "ctl_roi_med": -0.045875743111088635,
+  "ctl_roi_best": -0.03765743766170582,
+  "ctl_shopping_worth": 0.008218305449382818,
+  "roi_mde80": 0.09219295219937627,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-17%",
+    "n": 221.0,
+    "mean_edge": 0.1557331044602973,
+    "win_rate": 0.5113122171945701,
+    "mkt_implied": 0.4998474547297892,
+    "gap": 0.011464762464780898,
+    "roi_med": -0.024109518275053556,
+    "roi_med_se": 0.06491297136239205,
+    "roi_best": -0.015465591507993278,
+    "roi_best_se": 0.0654423652434924
+   },
+   {
+    "bucket": "17%-22%",
+    "n": 221.0,
+    "mean_edge": 0.1941101577959101,
+    "win_rate": 0.5113122171945701,
+    "mkt_implied": 0.49969685746491865,
+    "gap": 0.011615359729651442,
+    "roi_med": -0.023472859998480047,
+    "roi_med_se": 0.06536158788902384,
+    "roi_best": -0.015240927885432982,
+    "roi_best_se": 0.06587178295976066
+   },
+   {
+    "bucket": "22%+",
+    "n": 222.0,
+    "mean_edge": 0.2652469002812795,
+    "win_rate": 0.45495495495495497,
+    "mkt_implied": 0.4993343636469979,
+    "gap": -0.04437940869204293,
+    "roi_med": -0.13093074793022452,
+    "roi_med_se": 0.0621278642262976,
+    "roi_best": -0.1226658239511307,
+    "roi_best_se": 0.06271768227049508
+   }
+  ]
+ },
+ "nba|total (over)|NONE": {
+  "n": 3310,
+  "coverage": 1.0,
+  "dates": 606,
+  "gain": -0.03085794753569685,
+  "gain_se": 0.004785083030736519,
+  "gain_z": -6.448779955851091,
+  "gain_lo": -0.04023671027594043,
+  "gain_hi": -0.021479184795453275,
+  "p_one_sided": 0.999999999943623,
+  "ll_model": 0.7239856423568041,
+  "ll_market": 0.6931276948211073,
+  "mde80": 0.011898108955926355,
+  "n_for_sesoi": 468580.1391666842,
+  "c": 0.021444135744637348,
+  "c_se": 0.06919003365163408,
+  "c_z": 0.3099309916888716,
+  "roi_med": -0.04395006968325365,
+  "roi_med_se": 0.016953856422089828,
+  "roi_med_lo": -0.07717962827054972,
+  "roi_med_hi": -0.010720511095957584,
+  "roi_best": -0.03864878752060515,
+  "roi_best_se": 0.017056665202218293,
+  "roi_best_lo": -0.072079851316953,
+  "roi_best_hi": -0.0052177237242573005,
+  "ctl_roi_med": -0.04583985205329994,
+  "ctl_roi_best": -0.04032416326011142,
+  "ctl_shopping_worth": 0.00551568879318852,
+  "roi_mde80": 0.04215576399352636,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 1.0,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 1103.0,
+    "mean_edge": 0.026064659478896655,
+    "win_rate": 0.48685403445149594,
+    "mkt_implied": 0.5000165171365317,
+    "gap": -0.013162482685035781,
+    "roi_med": -0.07083709741905114,
+    "roi_med_se": 0.030126567243890384,
+    "roi_best": -0.06567299344430778,
+    "roi_best_se": 0.030312381201625594
+   },
+   {
+    "bucket": "5%-12%",
+    "n": 1103.0,
+    "mean_edge": 0.08260574301148282,
+    "win_rate": 0.5077062556663645,
+    "mkt_implied": 0.5002028604081029,
+    "gap": 0.007503395258261603,
+    "roi_med": -0.031574927185018385,
+    "roi_med_se": 0.02792204138377289,
+    "roi_best": -0.026225733531704785,
+    "roi_best_se": 0.028088526092028276
+   },
+   {
+    "bucket": "12%+",
+    "n": 1104.0,
+    "mean_edge": 0.18191165494037928,
+    "win_rate": 0.5090579710144928,
+    "mkt_implied": 0.5004137631855016,
+    "gap": 0.008644207828991224,
+    "roi_med": -0.02945132926927616,
+    "roi_med_se": 0.02838443812585298,
+    "roi_best": -0.024060861266903256,
+    "roi_best_se": 0.028559644188677662
+   }
+  ]
+ },
+ "nba|total (over)|EDGE": {
+  "n": 828,
+  "coverage": 0.2501510574018127,
+  "dates": 418,
+  "gain": -0.08711837401470973,
+  "gain_se": 0.016347470324293498,
+  "gain_z": -5.329165448017095,
+  "gain_lo": -0.119159415850325,
+  "gain_hi": -0.055077332179094475,
+  "p_one_sided": 0.9999999506674568,
+  "ll_model": 0.7800760601443018,
+  "ll_market": 0.6929576861295922,
+  "mde80": 0.04064798496135578,
+  "n_for_sesoi": 1368070.1882146052,
+  "c": 0.04143605902260136,
+  "c_se": 0.08170576178769896,
+  "c_z": 0.507137539825737,
+  "roi_med": -0.02834602250406532,
+  "roi_med_se": 0.0338675852281517,
+  "roi_med_lo": -0.09472648955124265,
+  "roi_med_hi": 0.038034444543112014,
+  "roi_best": -0.02322110703320735,
+  "roi_best_se": 0.03408152860212796,
+  "roi_best_lo": -0.09002090309337815,
+  "roi_best_hi": 0.04357868902696344,
+  "ctl_roi_med": -0.045980703719184564,
+  "ctl_roi_best": -0.04022549240549214,
+  "ctl_shopping_worth": 0.005755211313692422,
+  "roi_mde80": 0.08421175066979919,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-17%",
+    "n": 276.0,
+    "mean_edge": 0.15389267182274224,
+    "win_rate": 0.5434782608695652,
+    "mkt_implied": 0.5006617460068021,
+    "gap": 0.042816514862763055,
+    "roi_med": 0.03508884402420498,
+    "roi_med_se": 0.05787160231292014,
+    "roi_best": 0.04088862232726084,
+    "roi_best_se": 0.05823322044080285
+   },
+   {
+    "bucket": "17%-21%",
+    "n": 276.0,
+    "mean_edge": 0.18725358159995578,
+    "win_rate": 0.48188405797101447,
+    "mkt_implied": 0.5004944561628143,
+    "gap": -0.018610398191799826,
+    "roi_med": -0.08103397278041667,
+    "roi_med_se": 0.06191146593107141,
+    "roi_best": -0.07667911428943955,
+    "roi_best_se": 0.06220504113149744
+   },
+   {
+    "bucket": "21%+",
+    "n": 276.0,
+    "mean_edge": 0.25613446269728296,
+    "win_rate": 0.5036231884057971,
+    "mkt_implied": 0.5001439640395643,
+    "gap": 0.003479224366232825,
+    "roi_med": -0.03909293875598429,
+    "roi_med_se": 0.060418035850102414,
+    "roi_best": -0.03387282913744333,
+    "roi_best_se": 0.06076232310463196
+   }
+  ]
+ },
+ "nba|total (over)|SD": {
+  "n": 1104,
+  "coverage": 0.33353474320241694,
+  "dates": 353,
+  "gain": -0.015608841279387189,
+  "gain_se": 0.007405026883784398,
+  "gain_z": -2.1078709806668745,
+  "gain_lo": -0.030122693971604608,
+  "gain_hi": -0.0010949885871697675,
+  "p_one_sided": 0.9824789245084065,
+  "ll_model": 0.7087890346581626,
+  "ll_market": 0.6931801933787755,
+  "mde80": 0.018412599346529907,
+  "n_for_sesoi": 374282.2914242002,
+  "c": 0.22769013452358192,
+  "c_se": 0.12183553013352957,
+  "c_z": 1.868831975976446,
+  "roi_med": 0.0038314241650944762,
+  "roi_med_se": 0.0280695026690286,
+  "roi_med_lo": -0.051184801066201574,
+  "roi_med_hi": 0.05884764939639053,
+  "roi_best": 0.01010237283743259,
+  "roi_best_se": 0.028238952062729285,
+  "roi_best_lo": -0.04524597320551681,
+  "roi_best_hi": 0.06545071888038198,
+  "ctl_roi_med": -0.04578888782939761,
+  "ctl_roi_best": -0.03992054950218864,
+  "ctl_shopping_worth": 0.005868338327208976,
+  "roi_mde80": 0.06979481838653961,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 0.5,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 368.0,
+    "mean_edge": 0.024733524344790838,
+    "win_rate": 0.5135869565217391,
+    "mkt_implied": 0.5002239172017685,
+    "gap": 0.013363039319970627,
+    "roi_med": -0.020126794735208148,
+    "roi_med_se": 0.04996842024771661,
+    "roi_best": -0.014114806952981451,
+    "roi_best_se": 0.050309621117939345
+   },
+   {
+    "bucket": "5%-11%",
+    "n": 368.0,
+    "mean_edge": 0.07971868070351168,
+    "win_rate": 0.5135869565217391,
+    "mkt_implied": 0.5002154042012972,
+    "gap": 0.01337155232044196,
+    "roi_med": -0.020512575811562454,
+    "roi_med_se": 0.04799298509979748,
+    "roi_best": -0.014694363142932784,
+    "roi_best_se": 0.04828608523335791
+   },
+   {
+    "bucket": "11%+",
+    "n": 368.0,
+    "mean_edge": 0.17464145552528496,
+    "win_rate": 0.5516304347826086,
+    "mkt_implied": 0.5003428458673784,
+    "gap": 0.05128758891523022,
+    "roi_med": 0.05213364304205401,
+    "roi_med_se": 0.04866668257166321,
+    "roi_best": 0.059116288608212,
+    "roi_best_se": 0.048966493732268856
+   }
+  ]
+ },
+ "nba|total (over)|AGREE": {
+  "n": 1980,
+  "coverage": 0.5981873111782477,
+  "dates": 563,
+  "gain": -0.04736827084136266,
+  "gain_se": 0.007621781708344764,
+  "gain_z": -6.214855351931839,
+  "gain_lo": -0.0623069629897184,
+  "gain_hi": -0.032429578693006916,
+  "p_one_sided": 0.9999999997431402,
+  "ll_model": 0.7405115347742603,
+  "ll_market": 0.6931432639328977,
+  "mde80": 0.018951560217799257,
+  "n_for_sesoi": 711140.0366839655,
+  "c": 0.0008386284195808604,
+  "c_se": 0.07536866346615018,
+  "c_z": 0.011127017264376832,
+  "roi_med": -0.0627163414970236,
+  "roi_med_se": 0.022194188653946827,
+  "roi_med_lo": -0.10621695125875938,
+  "roi_med_hi": -0.019215731735287817,
+  "roi_best": -0.05739444719413,
+  "roi_best_se": 0.02232139974907695,
+  "roi_best_lo": -0.10114439070232081,
+  "roi_best_hi": -0.013644503685939183,
+  "ctl_roi_med": -0.045806057343375846,
+  "ctl_roi_best": -0.04023984152408809,
+  "ctl_shopping_worth": 0.005566215819287755,
+  "roi_mde80": 0.055185850088038786,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 1.0,
+  "buckets": [
+   {
+    "bucket": "0%-9%",
+    "n": 660.0,
+    "mean_edge": 0.053627404413823215,
+    "win_rate": 0.47424242424242424,
+    "mkt_implied": 0.50015746471828,
+    "gap": -0.0259150404758558,
+    "roi_med": -0.09523501562486704,
+    "roi_med_se": 0.039213214559318386,
+    "roi_best": -0.09011940303067568,
+    "roi_best_se": 0.03941318576965539
+   },
+   {
+    "bucket": "9%-15%",
+    "n": 660.0,
+    "mean_edge": 0.11801923912085491,
+    "win_rate": 0.4984848484848485,
+    "mkt_implied": 0.500278076420296,
+    "gap": -0.0017932279354475056,
+    "roi_med": -0.04921674863306916,
+    "roi_med_se": 0.03652914086472337,
+    "roi_best": -0.04356232016811543,
+    "roi_best_se": 0.03675996640068166
+   },
+   {
+    "bucket": "15%+",
+    "n": 660.0,
+    "mean_edge": 0.20985644926946548,
+    "win_rate": 0.5015151515151515,
+    "mkt_implied": 0.5003743220854259,
+    "gap": 0.0011408294297255983,
+    "roi_med": -0.043697260233134604,
+    "roi_med_se": 0.03997801849345858,
+    "roi_best": -0.0385016183835989,
+    "roi_best_se": 0.04022723992858791
+   }
+  ]
+ },
+ "nba|total (over)|PHASE": {
+  "n": 2539,
+  "coverage": 0.7670694864048339,
+  "dates": 484,
+  "gain": -0.024463857422601397,
+  "gain_se": 0.005108357168854666,
+  "gain_z": -4.788987264194446,
+  "gain_lo": -0.03447623747355654,
+  "gain_hi": -0.014451477371646251,
+  "p_one_sided": 0.9999991618744105,
+  "ll_model": 0.7175116901667111,
+  "ll_market": 0.6930478327441097,
+  "mde80": 0.012701930100357127,
+  "n_for_sesoi": 409639.79278859607,
+  "c": 0.09654024252006335,
+  "c_se": 0.07926609401770633,
+  "c_z": 1.2179260718775715,
+  "roi_med": -0.035452138778976086,
+  "roi_med_se": 0.018979234876378624,
+  "roi_med_lo": -0.07265143913667818,
+  "roi_med_hi": 0.0017471615787260156,
+  "roi_best": -0.029834181491491293,
+  "roi_best_se": 0.01910219059667559,
+  "roi_best_lo": -0.06727447506097545,
+  "roi_best_hi": 0.00760611207799286,
+  "ctl_roi_med": -0.04592167737984974,
+  "ctl_roi_best": -0.040314266356540035,
+  "ctl_shopping_worth": 0.005607411023309708,
+  "roi_mde80": 0.04719186752011545,
+  "mono_gap_rho": 1.0,
+  "mono_roi_rho": 1.0,
+  "buckets": [
+   {
+    "bucket": "0%-5%",
+    "n": 846.0,
+    "mean_edge": 0.024639070229438054,
+    "win_rate": 0.4858156028368794,
+    "mkt_implied": 0.5000805500920649,
+    "gap": -0.014264947255185456,
+    "roi_med": -0.07302563881902718,
+    "roi_med_se": 0.03396963270295238,
+    "roi_best": -0.06749942362931509,
+    "roi_best_se": 0.03421190777125467
+   },
+   {
+    "bucket": "5%-11%",
+    "n": 846.0,
+    "mean_edge": 0.079220985065121,
+    "win_rate": 0.5059101654846335,
+    "mkt_implied": 0.5001718985423129,
+    "gap": 0.005738266942320602,
+    "roi_med": -0.03503924468687387,
+    "roi_med_se": 0.03246725487668411,
+    "roi_best": -0.029645454806222226,
+    "roi_best_se": 0.03266877411727915
+   },
+   {
+    "bucket": "11%+",
+    "n": 847.0,
+    "mean_edge": 0.17734154508609934,
+    "win_rate": 0.525383707201889,
+    "mkt_implied": 0.5003981282438514,
+    "gap": 0.024985578958037546,
+    "roi_med": 0.0016645939624226665,
+    "roi_med_se": 0.032176505696865074,
+    "roi_best": 0.007598087779891591,
+    "roi_best_se": 0.03238456145021289
+   }
+  ]
+ },
+ "nba|total (over)|DQ": {
+  "n": 0,
+  "not_applicable": true
+ },
+ "nba|total (over)|COMBO": {
+  "n": 550,
+  "coverage": 0.1661631419939577,
+  "dates": 310,
+  "gain": -0.06813682160223589,
+  "gain_se": 0.020116828782732448,
+  "gain_z": -3.38705579980489,
+  "gain_lo": -0.10756580601639149,
+  "gain_hi": -0.028707837188080287,
+  "p_one_sided": 0.9996467649129607,
+  "ll_model": 0.7610954916792796,
+  "ll_market": 0.6929586700770438,
+  "mde80": 0.05002049476826423,
+  "n_for_sesoi": 1376127.443274072,
+  "c": 0.1434936782783444,
+  "c_se": 0.09922383897886286,
+  "c_z": 1.4461613232774848,
+  "roi_med": 0.0191269959609783,
+  "roi_med_se": 0.04185415036897501,
+  "roi_med_lo": -0.06290713876221271,
+  "roi_med_hi": 0.10116113068416932,
+  "roi_best": 0.024681255457574405,
+  "roi_best_se": 0.04212282838795436,
+  "roi_best_lo": -0.05787948818281613,
+  "roi_best_hi": 0.10724199909796495,
+  "ctl_roi_med": -0.045982114352158494,
+  "ctl_roi_best": -0.040177983779565496,
+  "ctl_shopping_worth": 0.005804130572592998,
+  "roi_mde80": 0.10407034489245635,
+  "mono_gap_rho": -0.5,
+  "mono_roi_rho": -0.5,
+  "buckets": [
+   {
+    "bucket": "0%-17%",
+    "n": 183.0,
+    "mean_edge": 0.15448425459696746,
+    "win_rate": 0.5956284153005464,
+    "mkt_implied": 0.5006759677044033,
+    "gap": 0.09495244759614319,
+    "roi_med": 0.13487643442605565,
+    "roi_med_se": 0.06903416331883938,
+    "roi_best": 0.14098073579449227,
+    "roi_best_se": 0.06947501667293794
+   },
+   {
+    "bucket": "17%-21%",
+    "n": 183.0,
+    "mean_edge": 0.18949806766563032,
+    "win_rate": 0.4808743169398907,
+    "mkt_implied": 0.500536579953726,
+    "gap": -0.019662263013835335,
+    "roi_med": -0.08336002287175424,
+    "roi_med_se": 0.075417920681296,
+    "roi_best": -0.07887651415344933,
+    "roi_best_se": 0.07577150689858235
+   },
+   {
+    "bucket": "21%+",
+    "n": 184.0,
+    "mean_edge": 0.2583873816790816,
+    "win_rate": 0.5271739130434783,
+    "mkt_implied": 0.5001134326102317,
+    "gap": 0.027060480433246603,
+    "roi_med": 0.005936654696200522,
+    "roi_med_se": 0.07157259946125363,
+    "roi_best": 0.012008793159538395,
+    "roi_best_se": 0.07204206856636086
+   }
+  ]
+ }
+}
\ No newline at end of file
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/frozen.json (+53/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/frozen.json b/docs/analysis/nba_confidence_gated_eval_2026-11-05/frozen.json
new file mode 100644
index 0000000..a0d0fae
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/frozen.json
@@ -0,0 +1,53 @@
+{
+ "spec_version": "gates-v1-2026-11-05",
+ "label": "nba",
+ "dev_seasons": [
+  2021,
+  2022,
+  2023
+ ],
+ "held_seasons": [
+  2024,
+  2025
+ ],
+ "thresholds": {
+  "version": "gates-v1-2026-11-05",
+  "label": "nba",
+  "phase_min": 20,
+  "edge_q": 0.75,
+  "sd_q": 0.3333333333333333,
+  "markets": {
+   "moneyline (home wins)": {
+    "n_dev": 3718,
+    "edge_min": 0.12186890633826708,
+    "sd_max": 3.514887300723635,
+    "agree_applicable": true,
+    "dq_share_flagged": 0.0
+   },
+   "spread (home covers)": {
+    "n_dev": 3407,
+    "edge_min": 0.14087496140866496,
+    "sd_max": 3.5164120703302,
+    "agree_applicable": true,
+    "dq_share_flagged": 0.0
+   },
+   "total (over)": {
+    "n_dev": 3310,
+    "edge_min": 0.1417094407629371,
+    "sd_max": 3.5148155783318478,
+    "agree_applicable": true,
+    "dq_share_flagged": 0.0
+   }
+  }
+ },
+ "survivors": [],
+ "dev_cells_tried": 15,
+ "dev_cells_not_applicable": [
+  "nba|moneyline (home wins)|DQ",
+  "nba|spread (home covers)|DQ",
+  "nba|total (over)|DQ"
+ ],
+ "inputs_sha": "a904af70d9d93336",
+ "frozen_at": "2026-11-05T17:34:52",
+ "frozen_sha": "0396860e32ece5aa"
+}
\ No newline at end of file
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/garble_results.json (+16/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/garble_results.json b/docs/analysis/nba_confidence_gated_eval_2026-11-05/garble_results.json
new file mode 100644
index 0000000..8180d12
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/garble_results.json
@@ -0,0 +1,16 @@
+{
+ "2023-12-01": {
+  "n_checked_before": 5005,
+  "leak": false,
+  "n_changed_before": 0,
+  "power_ok": true,
+  "n_changed_after": 3810
+ },
+ "2025-12-01": {
+  "n_checked_before": 7671,
+  "leak": false,
+  "n_changed_before": 0,
+  "power_ok": true,
+  "n_changed_after": 1144
+ }
+}
\ No newline at end of file
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/held_report.md (+28/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_report.md b/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_report.md
new file mode 100644
index 0000000..783074e
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_report.md
@@ -0,0 +1,28 @@
+# HELD-OUT split (gates-v1-2026-11-05, nba)
+
+verdict: NO; family of gate cells tried: 15; dev survivors: 0; any max-T-adjusted p < .05 over the family: False
+
+| market | gate | n | cover | LL gain | 95% CI | z | MDE80 | c (z) | ROI close [95% CI] | ROI best | ctl best | gap rho | p maxT | p Holm |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| moneyline (home wins) | NONE | 2641 | 100% | -0.0242 | [-0.0339, -0.0144] | -4.86 | 0.0124 | +0.08 (+0.9) | -4.9% [-10.2%, +0.4%] | -1.2% | -0.5% | +1.00 | - | - |
+| moneyline (home wins) | EDGE | 665 | 25% | -0.0668 | [-0.0992, -0.0343] | -4.03 | 0.0412 | +0.11 (+1.1) | -0.8% [-12.5%, +11.0%] | +3.5% | +4.8% | +1.00 | 1.000 | - |
+| moneyline (home wins) | SD | 838 | 32% | -0.0295 | [-0.0480, -0.0110] | -3.12 | 0.0235 | +0.09 (+0.7) | -11.0% [-21.0%, -1.0%] | -7.5% | -4.6% | +1.00 | 1.000 | - |
+| moneyline (home wins) | AGREE | 1772 | 67% | -0.0343 | [-0.0480, -0.0205] | -4.89 | 0.0174 | +0.06 (+0.7) | -4.9% [-11.5%, +1.8%] | -1.0% | +0.1% | +0.50 | 1.000 | - |
+| moneyline (home wins) | PHASE | 2021 | 77% | -0.0323 | [-0.0434, -0.0213] | -5.74 | 0.0140 | -0.04 (-0.4) | -7.8% [-14.0%, -1.6%] | -4.2% | -0.0% | +1.00 | 1.000 | - |
+| moneyline (home wins) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| moneyline (home wins) | COMBO | 500 | 19% | -0.0895 | [-0.1257, -0.0533] | -4.85 | 0.0459 | -0.01 (-0.1) | -8.9% [-22.0%, +4.1%] | -5.5% | +3.9% | +0.50 | 1.000 | - |
+| spread (home covers) | NONE | 2556 | 100% | -0.0305 | [-0.0409, -0.0201] | -5.74 | 0.0132 | +0.06 (+0.8) | -4.5% [-8.1%, -0.9%] | -3.3% | -3.4% | +1.00 | - | - |
+| spread (home covers) | EDGE | 677 | 26% | -0.0955 | [-0.1293, -0.0618] | -5.55 | 0.0428 | +0.02 (+0.2) | -4.7% [-11.9%, +2.6%] | -3.4% | -3.4% | -0.50 | 1.000 | - |
+| spread (home covers) | SD | 822 | 32% | -0.0387 | [-0.0595, -0.0178] | -3.64 | 0.0265 | +0.05 (+0.5) | -6.1% [-13.0%, +0.8%] | -4.9% | -3.3% | +1.00 | 1.000 | - |
+| spread (home covers) | AGREE | 1788 | 70% | -0.0434 | [-0.0579, -0.0288] | -5.85 | 0.0185 | +0.04 (+0.5) | -4.6% [-9.1%, -0.2%] | -3.4% | -3.4% | +0.50 | 1.000 | - |
+| spread (home covers) | PHASE | 1957 | 77% | -0.0381 | [-0.0504, -0.0258] | -6.08 | 0.0156 | -0.02 (-0.2) | -6.7% [-11.0%, -2.4%] | -5.4% | -3.4% | +0.50 | 1.000 | - |
+| spread (home covers) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| spread (home covers) | COMBO | 536 | 21% | -0.1121 | [-0.1504, -0.0739] | -5.75 | 0.0485 | -0.04 (-0.5) | -7.0% [-15.0%, +1.1%] | -5.8% | -3.4% | -0.50 | 1.000 | - |
+| total (over) | NONE | 2416 | 100% | -0.0247 | [-0.0352, -0.0142] | -4.62 | 0.0133 | +0.08 (+0.9) | -2.4% [-6.2%, +1.4%] | -1.5% | -3.7% | +0.50 | - | - |
+| total (over) | EDGE | 497 | 21% | -0.1034 | [-0.1460, -0.0609] | -4.77 | 0.0540 | -0.00 (-0.0) | -4.9% [-13.5%, +3.8%] | -3.8% | -3.6% | -0.50 | 1.000 | - |
+| total (over) | SD | 766 | 32% | -0.0176 | [-0.0358, +0.0006] | -1.89 | 0.0231 | +0.21 (+1.4) | +0.1% [-6.5%, +6.8%] | +1.1% | -3.7% | +1.00 | 1.000 | - |
+| total (over) | AGREE | 1544 | 64% | -0.0383 | [-0.0542, -0.0223] | -4.70 | 0.0202 | +0.05 (+0.6) | -2.7% [-7.6%, +2.2%] | -1.8% | -3.7% | +0.50 | 1.000 | - |
+| total (over) | PHASE | 1838 | 76% | -0.0260 | [-0.0387, -0.0134] | -4.03 | 0.0161 | +0.09 (+0.9) | -2.0% [-6.5%, +2.4%] | -1.1% | -3.7% | +0.50 | 1.000 | - |
+| total (over) | DQ | - | not applicable / degenerate | | | | | | | | | | | |
+| total (over) | COMBO | 386 | 16% | -0.1064 | [-0.1574, -0.0553] | -4.08 | 0.0648 | +0.02 (+0.2) | -3.1% [-13.1%, +6.8%] | -2.1% | -3.6% | -0.50 | 1.000 | - |
+
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/held_results.json (+1388/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_results.json b/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_results.json
new file mode 100644
index 0000000..7f0fa62
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_results.json
@@ -0,0 +1,1388 @@
+{
+ "verdict": "NO",
+ "label": "nba",
+ "n_family": 15,
+ "n_survivors": 0,
+ "any_strict": false,
+ "cells": {
+  "nba|moneyline (home wins)|EDGE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|moneyline (home wins)|SD": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|moneyline (home wins)|AGREE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|moneyline (home wins)|PHASE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|moneyline (home wins)|COMBO": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|spread (home covers)|EDGE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|spread (home covers)|SD": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|spread (home covers)|AGREE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|spread (home covers)|PHASE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|spread (home covers)|COMBO": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|total (over)|EDGE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|total (over)|SD": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|total (over)|AGREE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|total (over)|PHASE": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  },
+  "nba|total (over)|COMBO": {
+   "survivor": false,
+   "p_holm_confirm": NaN,
+   "p_maxt_all": 1.0,
+   "confirmed": false,
+   "strict": false
+  }
+ },
+ "results": {
+  "nba|moneyline (home wins)|NONE": {
+   "n": 2641,
+   "coverage": 1.0,
+   "dates": 432,
+   "gain": -0.02416853492414003,
+   "gain_se": 0.004972677419751439,
+   "gain_z": -4.8602659863161,
+   "gain_lo": -0.03391498266685285,
+   "gain_hi": -0.01442208718142721,
+   "p_one_sided": 0.9999994138592927,
+   "ll_model": 0.6065730640157574,
+   "ll_market": 0.5824045290916173,
+   "mde80": 0.012364562404211953,
+   "n_for_sesoi": 403762.427505248,
+   "c": 0.08173110801077353,
+   "c_se": 0.08962087282422528,
+   "c_z": 0.9119650973615705,
+   "roi_med": -0.04913108352074048,
+   "roi_med_se": 0.02710521061251368,
+   "roi_med_lo": -0.10225729632126729,
+   "roi_med_hi": 0.003995129279786333,
+   "roi_best": -0.011794963145606942,
+   "roi_best_se": 0.02854380507736234,
+   "roi_best_lo": -0.06774082109723713,
+   "roi_best_hi": 0.044150894806023244,
+   "ctl_roi_med": -0.055318334627355935,
+   "ctl_roi_best": -0.004535472091861683,
+   "ctl_shopping_worth": 0.05078286253549425,
+   "roi_mde80": 0.06739710618801527,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-4%",
+     "n": 880.0,
+     "mean_edge": 0.02033789987622843,
+     "win_rate": 0.48522727272727273,
+     "mkt_implied": 0.4870614147899674,
+     "gap": -0.0018341420626946658,
+     "roi_med": -0.057037170340806596,
+     "roi_med_se": 0.04401673878762719,
+     "roi_best": -0.0213215853124696,
+     "roi_best_se": 0.04672739309433486
+    },
+    {
+     "bucket": "4%-10%",
+     "n": 880.0,
+     "mean_edge": 0.06771998421545784,
+     "win_rate": 0.4636363636363636,
+     "mkt_implied": 0.4536628266782429,
+     "gap": 0.009973536958120699,
+     "roi_med": -0.07204658936641546,
+     "roi_med_se": 0.04339493809713799,
+     "roi_best": -0.037046059189495495,
+     "roi_best_se": 0.04569164205209134
+    },
+    {
+     "bucket": "10%+",
+     "n": 881.0,
+     "mean_edge": 0.1671728508454557,
+     "win_rate": 0.39841089670828606,
+     "mkt_implied": 0.38065315035587,
+     "gap": 0.01775774635241606,
+     "roi_med": -0.018344475636685818,
+     "roi_med_se": 0.05102153841997801,
+     "roi_best": 0.022943279789082113,
+     "roi_best_se": 0.05384257073881528
+    }
+   ]
+  },
+  "nba|moneyline (home wins)|EDGE": {
+   "n": 665,
+   "coverage": 0.2517985611510791,
+   "dates": 311,
+   "gain": -0.06677203618121466,
+   "gain_se": 0.016564477372533797,
+   "gain_z": -4.031037905966896,
+   "gain_lo": -0.09923841183138091,
+   "gain_hi": -0.03430566053104842,
+   "p_one_sided": 0.9999722344570142,
+   "ll_model": 0.675777863248788,
+   "ll_market": 0.6090058270675733,
+   "mde80": 0.04118757298680528,
+   "n_for_sesoi": 1128116.7520813688,
+   "c": 0.11376975160552424,
+   "c_se": 0.1026673522971799,
+   "c_z": 1.108139530823854,
+   "roi_med": -0.007826597262062786,
+   "roi_med_se": 0.05993979120929119,
+   "roi_med_lo": -0.12530858803227352,
+   "roi_med_hi": 0.10965539350814793,
+   "roi_best": 0.03482218273526778,
+   "roi_best_se": 0.06334015782020641,
+   "roi_best_lo": -0.08932452659233678,
+   "roi_best_hi": 0.15896889206287235,
+   "ctl_roi_med": -0.04274179396845761,
+   "ctl_roi_best": 0.04756197851999124,
+   "ctl_shopping_worth": 0.09030377248844886,
+   "roi_mde80": 0.14904029084190254,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-15%",
+     "n": 222.0,
+     "mean_edge": 0.13553537404188407,
+     "win_rate": 0.4189189189189189,
+     "mkt_implied": 0.4000710591187552,
+     "gap": 0.018847859800163735,
+     "roi_med": -0.049474454083737525,
+     "roi_med_se": 0.09236407427534375,
+     "roi_best": -0.006775234521400759,
+     "roi_best_se": 0.09818804499414549
+    },
+    {
+     "bucket": "15%-19%",
+     "n": 221.0,
+     "mean_edge": 0.16763833951828835,
+     "win_rate": 0.40271493212669685,
+     "mkt_implied": 0.38337927166019176,
+     "gap": 0.01933566046650509,
+     "roi_med": 0.01917146259575711,
+     "roi_med_se": 0.09051754300079619,
+     "roi_best": 0.0639749592036855,
+     "roi_best_se": 0.09696332011388284
+    },
+    {
+     "bucket": "19%+",
+     "n": 222.0,
+     "mean_edge": 0.2531698174071372,
+     "win_rate": 0.35135135135135137,
+     "mkt_implied": 0.3313298922526624,
+     "gap": 0.020021459098688965,
+     "roi_med": 0.006944812584034498,
+     "roi_med_se": 0.10565566206369538,
+     "roi_best": 0.047398142336439374,
+     "roi_best_se": 0.11006222200515829
+    }
+   ]
+  },
+  "nba|moneyline (home wins)|SD": {
+   "n": 838,
+   "coverage": 0.3173040514956456,
+   "dates": 228,
+   "gain": -0.02945625968357312,
+   "gain_se": 0.00943649516973808,
+   "gain_z": -3.1215254343621637,
+   "gain_lo": -0.047951790216259754,
+   "gain_hi": -0.010960729150886483,
+   "p_one_sided": 0.9991004164711694,
+   "ll_model": 0.5826612003052097,
+   "ll_market": 0.5532049406216366,
+   "mde80": 0.02346384523955374,
+   "n_for_sesoi": 461362.60401076055,
+   "c": 0.09495602750770075,
+   "c_se": 0.1399731415059873,
+   "c_z": 0.6783874855279936,
+   "roi_med": -0.109712582872719,
+   "roi_med_se": 0.05105592515794494,
+   "roi_med_lo": -0.20978219618229108,
+   "roi_med_hi": -0.00964296956314692,
+   "roi_best": -0.07457153087679808,
+   "roi_best_se": 0.053661913809192475,
+   "roi_best_lo": -0.17974888194281533,
+   "roi_best_hi": 0.030605820189219174,
+   "ctl_roi_med": -0.07637844471308007,
+   "ctl_roi_best": -0.046296780492451804,
+   "ctl_shopping_worth": 0.030081664220628267,
+   "roi_mde80": 0.12695055790523008,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 279.0,
+     "mean_edge": 0.02387006562294091,
+     "win_rate": 0.4551971326164875,
+     "mkt_implied": 0.47342175275303083,
+     "gap": -0.018224620136543357,
+     "roi_med": -0.11964101774612979,
+     "roi_med_se": 0.07907544629577462,
+     "roi_best": -0.08818046352977824,
+     "roi_best_se": 0.08397579953330259
+    },
+    {
+     "bucket": "5%-11%",
+     "n": 279.0,
+     "mean_edge": 0.0753948089159875,
+     "win_rate": 0.4050179211469534,
+     "mkt_implied": 0.3990966931403737,
+     "gap": 0.005921228006579682,
+     "roi_med": -0.1646600129351915,
+     "roi_med_se": 0.07614109959566684,
+     "roi_best": -0.12906813204109135,
+     "roi_best_se": 0.08079503897055668
+    },
+    {
+     "bucket": "11%+",
+     "n": 280.0,
+     "mean_edge": 0.1847662522235903,
+     "win_rate": 0.36428571428571427,
+     "mkt_implied": 0.350654985861325,
+     "gap": 0.013630728424389282,
+     "roi_med": -0.04506841745446392,
+     "roi_med_se": 0.09071250300304146,
+     "roi_best": -0.006709231108872046,
+     "roi_best_se": 0.09534295231851958
+    }
+   ]
+  },
+  "nba|moneyline (home wins)|AGREE": {
+   "n": 1772,
+   "coverage": 0.6709579704657327,
+   "dates": 408,
+   "gain": -0.034269105133204046,
+   "gain_se": 0.007011981209302342,
+   "gain_z": -4.887221472833019,
+   "gain_lo": -0.04801258830343664,
+   "gain_hi": -0.020525621962971453,
+   "p_one_sided": 0.9999994886548619,
+   "ll_model": 0.6140598107604941,
+   "ll_market": 0.5797907056272901,
+   "mde80": 0.017435291276930272,
+   "n_for_sesoi": 538669.1847470022,
+   "c": 0.06494619810832059,
+   "c_se": 0.09411259787723292,
+   "c_z": 0.690090376561924,
+   "roi_med": -0.04892560317039656,
+   "roi_med_se": 0.033917480215374045,
+   "roi_med_lo": -0.1154038643925297,
+   "roi_med_hi": 0.017552658051736565,
+   "roi_best": -0.009896514062571596,
+   "roi_best_se": 0.03573165458740324,
+   "roi_best_lo": -0.07993055705388194,
+   "roi_best_hi": 0.06013752892873875,
+   "ctl_roi_med": -0.05747276520141998,
+   "ctl_roi_best": 0.0011036769628849333,
+   "ctl_shopping_worth": 0.058576442164304916,
+   "roi_mde80": 0.08433581455552756,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-7%",
+     "n": 591.0,
+     "mean_edge": 0.03950523204726972,
+     "win_rate": 0.47884940778341795,
+     "mkt_implied": 0.4712469263336707,
+     "gap": 0.007602481449747234,
+     "roi_med": -0.05225381269267639,
+     "roi_med_se": 0.05254154809630652,
+     "roi_best": -0.016978473157547226,
+     "roi_best_se": 0.05540642777570738
+    },
+    {
+     "bucket": "7%-13%",
+     "n": 590.0,
+     "mean_edge": 0.09443129301329121,
+     "win_rate": 0.43559322033898307,
+     "mkt_implied": 0.421799179565667,
+     "gap": 0.013794040773316085,
+     "roi_med": -0.06903083240310104,
+     "roi_med_se": 0.04909156832798718,
+     "roi_best": -0.02862968812880526,
+     "roi_best_se": 0.05200274176019855
+    },
+    {
+     "bucket": "13%+",
+     "n": 591.0,
+     "mean_edge": 0.18973292471253259,
+     "win_rate": 0.377326565143824,
+     "mkt_implied": 0.36677149744570503,
+     "gap": 0.01055506769811898,
+     "roi_med": -0.025526183415806033,
+     "roi_med_se": 0.06349863102310235,
+     "roi_best": 0.015886921680589926,
+     "roi_best_se": 0.06706840501397236
+    }
+   ]
+  },
+  "nba|moneyline (home wins)|PHASE": {
+   "n": 2021,
+   "coverage": 0.7652404392275653,
+   "dates": 353,
+   "gain": -0.032324755439226874,
+   "gain_se": 0.005633482049521168,
+   "gain_z": -5.7379707887725315,
+   "gain_lo": -0.04336638025628836,
+   "gain_hi": -0.021283130622165386,
+   "p_one_sided": 0.9999999952091182,
+   "ll_model": 0.6124055849880095,
+   "ll_market": 0.5800808295487826,
+   "mde80": 0.014007653116134383,
+   "n_for_sesoi": 396549.19290615956,
+   "c": -0.041508768671685556,
+   "c_se": 0.10063615121696243,
+   "c_z": -0.41246379327639837,
+   "roi_med": -0.07811041424673541,
+   "roi_med_se": 0.03164398806762599,
+   "roi_med_lo": -0.14013263085928235,
+   "roi_med_hi": -0.01608819763418847,
+   "roi_best": -0.04219702073295354,
+   "roi_best_se": 0.03329082375191732,
+   "roi_best_lo": -0.10744703528671148,
+   "roi_best_hi": 0.023052993820804397,
+   "ctl_roi_med": -0.054607697552182734,
+   "ctl_roi_best": -0.0003541189635242809,
+   "ctl_shopping_worth": 0.05425357858865845,
+   "roi_mde80": 0.07868277633015203,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-4%",
+     "n": 674.0,
+     "mean_edge": 0.0207078725549339,
+     "win_rate": 0.47032640949554894,
+     "mkt_implied": 0.4768745788418638,
+     "gap": -0.006548169346314858,
+     "roi_med": -0.06410557204144893,
+     "roi_med_se": 0.05146458007634881,
+     "roi_best": -0.028048878494686742,
+     "roi_best_se": 0.05475772066269233
+    },
+    {
+     "bucket": "4%-10%",
+     "n": 673.0,
+     "mean_edge": 0.06893065193719389,
+     "win_rate": 0.4413075780089153,
+     "mkt_implied": 0.44511340123583676,
+     "gap": -0.0038058232269214676,
+     "roi_med": -0.09172960369867651,
+     "roi_med_se": 0.05250685424231653,
+     "roi_best": -0.056815768224938355,
+     "roi_best_se": 0.05524167035885159
+    },
+    {
+     "bucket": "10%+",
+     "n": 674.0,
+     "mean_edge": 0.1708863152524119,
+     "win_rate": 0.3724035608308605,
+     "mkt_implied": 0.37270417696289004,
+     "gap": -0.00030061613202952975,
+     "roi_med": -0.0785162735126208,
+     "roi_med_se": 0.0563860263478252,
+     "roi_best": -0.04174810501557374,
+     "roi_best_se": 0.05923225262637516
+    }
+   ]
+  },
+  "nba|moneyline (home wins)|DQ": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nba|moneyline (home wins)|COMBO": {
+   "n": 500,
+   "coverage": 0.18932222642938282,
+   "dates": 244,
+   "gain": -0.08951131847550019,
+   "gain_se": 0.018473640440614756,
+   "gain_z": -4.845353505890877,
+   "gain_lo": -0.1257196537391051,
+   "gain_hi": -0.05330298321189526,
+   "p_one_sided": 0.9999993680678049,
+   "ll_model": 0.6728309849524733,
+   "ll_market": 0.583319666476973,
+   "mde80": 0.045934706955588586,
+   "n_for_sesoi": 1054998.6515478992,
+   "c": -0.0070424082508776875,
+   "c_se": 0.1173106321243616,
+   "c_z": -0.060032139656463486,
+   "roi_med": -0.08929933427242716,
+   "roi_med_se": 0.06644590951053385,
+   "roi_med_lo": -0.21953331691307348,
+   "roi_med_hi": 0.04093464836821918,
+   "roi_best": -0.054996637391769056,
+   "roi_best_se": 0.06944958409495416,
+   "roi_best_lo": -0.1911178222178792,
+   "roi_best_hi": 0.08112454743434111,
+   "ctl_roi_med": -0.0655522916178794,
+   "ctl_roi_best": 0.03886753245796083,
+   "ctl_shopping_worth": 0.10441982407584023,
+   "roi_mde80": 0.16521775399794242,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-15%",
+     "n": 167.0,
+     "mean_edge": 0.1358486182335146,
+     "win_rate": 0.39520958083832336,
+     "mkt_implied": 0.39513409536525984,
+     "gap": 7.548547306351905e-05,
+     "roi_med": -0.1388510538778594,
+     "roi_med_se": 0.10462842590772121,
+     "roi_best": -0.10578281994823151,
+     "roi_best_se": 0.11126198479463714
+    },
+    {
+     "bucket": "15%-20%",
+     "n": 166.0,
+     "mean_edge": 0.17064299502507943,
+     "win_rate": 0.35542168674698793,
+     "mkt_implied": 0.3791847605887323,
+     "gap": -0.023763073841744364,
+     "roi_med": -0.11312133420108583,
+     "roi_med_se": 0.10203369916706784,
+     "roi_best": -0.08527645366851126,
+     "roi_best_se": 0.10585277346382055
+    },
+    {
+     "bucket": "20%+",
+     "n": 167.0,
+     "mean_edge": 0.25813798844523356,
+     "win_rate": 0.32934131736526945,
+     "mkt_implied": 0.3190144608952975,
+     "gap": 0.010326856469971946,
+     "roi_med": -0.016068261444495843,
+     "roi_med_se": 0.12390135676952133,
+     "roi_best": 0.025888045176305437,
+     "roi_best_se": 0.12977211480268439
+    }
+   ]
+  },
+  "nba|spread (home covers)|NONE": {
+   "n": 2556,
+   "coverage": 1.0,
+   "dates": 431,
+   "gain": -0.030494339288833494,
+   "gain_se": 0.005309046656238022,
+   "gain_z": -5.743844660510426,
+   "gain_lo": -0.040900070735060017,
+   "gain_hi": -0.02008860784260697,
+   "p_one_sided": 0.9999999953724651,
+   "ll_model": 0.7234976051519705,
+   "ll_market": 0.6930032658631369,
+   "mde80": 0.013200944510735842,
+   "n_for_sesoi": 445421.1763534463,
+   "c": 0.05613198834763896,
+   "c_se": 0.07193763605662501,
+   "c_z": 0.7802868070818342,
+   "roi_med": -0.04506778572228432,
+   "roi_med_se": 0.018565384022018745,
+   "roi_med_lo": -0.08145593840544106,
+   "roi_med_hi": -0.008679633039127582,
+   "roi_best": -0.03254762252452337,
+   "roi_best_se": 0.018815149415392116,
+   "roi_best_lo": -0.06942531537869191,
+   "roi_best_hi": 0.004330070329645178,
+   "ctl_roi_med": -0.04609323895159398,
+   "ctl_roi_best": -0.03376404628572245,
+   "ctl_shopping_worth": 0.012329192665871527,
+   "roi_mde80": 0.04616282737074961,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 852.0,
+     "mean_edge": 0.026639063818574775,
+     "win_rate": 0.48708920187793425,
+     "mkt_implied": 0.5002467467255237,
+     "gap": -0.013157544847589464,
+     "roi_med": -0.07118811971084527,
+     "roi_med_se": 0.031758279403635035,
+     "roi_best": -0.0576323826467669,
+     "roi_best_se": 0.03224866900196234
+    },
+    {
+     "bucket": "5%-12%",
+     "n": 852.0,
+     "mean_edge": 0.08522046801218329,
+     "win_rate": 0.5070422535211268,
+     "mkt_implied": 0.49983056563555084,
+     "gap": 0.0072116878855759126,
+     "roi_med": -0.032277600069301624,
+     "roi_med_se": 0.03075001170711615,
+     "roi_best": -0.02041508783786426,
+     "roi_best_se": 0.031163138319473115
+    },
+    {
+     "bucket": "12%+",
+     "n": 852.0,
+     "mean_edge": 0.1871248583540726,
+     "win_rate": 0.5070422535211268,
+     "mkt_implied": 0.4994061421418849,
+     "gap": 0.007636111379241861,
+     "roi_med": -0.03173763738670608,
+     "roi_med_se": 0.03157382698024738,
+     "roi_best": -0.01959539708893893,
+     "roi_best_se": 0.03199181276512264
+    }
+   ]
+  },
+  "nba|spread (home covers)|EDGE": {
+   "n": 677,
+   "coverage": 0.26486697965571204,
+   "dates": 306,
+   "gain": -0.09553422416366325,
+   "gain_se": 0.017226721083248957,
+   "gain_z": -5.545699828887315,
+   "gain_lo": -0.1292985974868312,
+   "gain_hi": -0.06176985084049529,
+   "p_one_sided": 0.999999985360963,
+   "ll_model": 0.7881489262288986,
+   "ll_market": 0.6926147020652353,
+   "mde80": 0.04283424197349853,
+   "n_for_sesoi": 1242140.837245739,
+   "c": 0.016937701795634703,
+   "c_se": 0.08230373500318627,
+   "c_z": 0.20579505650598948,
+   "roi_med": -0.046509077871659345,
+   "roi_med_se": 0.03710457053141098,
+   "roi_med_lo": -0.11923403611322486,
+   "roi_med_hi": 0.02621588036990618,
+   "roi_best": -0.0341837992278142,
+   "roi_best_se": 0.03760085624593075,
+   "roi_best_lo": -0.10788147746983846,
+   "roi_best_hi": 0.039513879014210065,
+   "ctl_roi_med": -0.046433101832295216,
+   "ctl_roi_best": -0.03401897489844486,
+   "ctl_shopping_worth": 0.012414126933850356,
+   "roi_mde80": 0.0922605146263534,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-17%",
+     "n": 226.0,
+     "mean_edge": 0.1559899000487436,
+     "win_rate": 0.5088495575221239,
+     "mkt_implied": 0.49971741537653186,
+     "gap": 0.009132142145592048,
+     "roi_med": -0.02904088879214555,
+     "roi_med_se": 0.06362203666434559,
+     "roi_best": -0.018342268040705715,
+     "roi_best_se": 0.06440548906873517
+    },
+    {
+     "bucket": "17%-21%",
+     "n": 225.0,
+     "mean_edge": 0.18793634958201122,
+     "win_rate": 0.49333333333333335,
+     "mkt_implied": 0.49969673492971095,
+     "gap": -0.006363401596377605,
+     "roi_med": -0.058631349112126856,
+     "roi_med_se": 0.0609746297453773,
+     "roi_best": -0.0460788957635264,
+     "roi_best_se": 0.061781292803539674
+    },
+    {
+     "bucket": "21%+",
+     "n": 226.0,
+     "mean_edge": 0.26053992176191226,
+     "win_rate": 0.49557522123893805,
+     "mkt_implied": 0.49868806254191095,
+     "gap": -0.003112841302972902,
+     "roi_med": -0.05190863407902626,
+     "roi_med_se": 0.0603829132932461,
+     "roi_best": -0.03818286704972251,
+     "roi_best_se": 0.061401070840718976
+    }
+   ]
+  },
+  "nba|spread (home covers)|SD": {
+   "n": 822,
+   "coverage": 0.3215962441314554,
+   "dates": 228,
+   "gain": -0.03868694201469092,
+   "gain_se": 0.010639808355954747,
+   "gain_z": -3.6360562822580467,
+   "gain_lo": -0.05954096639236222,
+   "gain_hi": -0.017832917637019614,
+   "p_one_sided": 0.9998615780652121,
+   "ll_model": 0.7317156609521211,
+   "ll_market": 0.6930287189374301,
+   "mde80": 0.026455883477081478,
+   "n_for_sesoi": 575329.1193944943,
+   "c": 0.054993505868929884,
+   "c_se": 0.11302356141391988,
+   "c_z": 0.4865667404297254,
+   "roi_med": -0.061084468665973515,
+   "roi_med_se": 0.03499363250634726,
+   "roi_med_lo": -0.12967198837841415,
+   "roi_med_hi": 0.0075030510464671185,
+   "roi_best": -0.048604260006919496,
+   "roi_best_se": 0.03545386665835072,
+   "roi_best_lo": -0.1180938386572869,
+   "roi_best_hi": 0.020885318643447913,
+   "ctl_roi_med": -0.045873716946004506,
+   "ctl_roi_best": -0.03321211356723283,
+   "ctl_shopping_worth": 0.012661603378771674,
+   "roi_mde80": 0.08701166722703246,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-6%",
+     "n": 274.0,
+     "mean_edge": 0.030355915755867012,
+     "win_rate": 0.4635036496350365,
+     "mkt_implied": 0.4999848899459193,
+     "gap": -0.03648124031088279,
+     "roi_med": -0.11542580500167232,
+     "roi_med_se": 0.06003425846967084,
+     "roi_best": -0.10338786903752038,
+     "roi_best_se": 0.06094174048110225
+    },
+    {
+     "bucket": "6%-14%",
+     "n": 274.0,
+     "mean_edge": 0.09740928282018067,
+     "win_rate": 0.5,
+     "mkt_implied": 0.4994367993132908,
+     "gap": 0.0005632006867091754,
+     "roi_med": -0.044576910659409996,
+     "roi_med_se": 0.05773234185107098,
+     "roi_best": -0.03328030263691504,
+     "roi_best_se": 0.05845532583753435
+    },
+    {
+     "bucket": "14%+",
+     "n": 274.0,
+     "mean_edge": 0.20813065611329426,
+     "win_rate": 0.5109489051094891,
+     "mkt_implied": 0.49888668036944417,
+     "gap": 0.012062224740044925,
+     "roi_med": -0.023250690336838218,
+     "roi_med_se": 0.057368806458966005,
+     "roi_best": -0.009144608346323073,
+     "roi_best_se": 0.05819887964778219
+    }
+   ]
+  },
+  "nba|spread (home covers)|AGREE": {
+   "n": 1788,
+   "coverage": 0.6995305164319249,
+   "dates": 408,
+   "gain": -0.04337832481898249,
+   "gain_se": 0.0074203372547368565,
+   "gain_z": -5.8458697131712505,
+   "gain_lo": -0.05792218583826673,
+   "gain_hi": -0.02883446379969825,
+   "p_one_sided": 0.9999999974803582,
+   "ll_model": 0.7361377625721416,
+   "ll_market": 0.6927594377531593,
+   "mde80": 0.018450668583903193,
+   "n_for_sesoi": 608683.7820931415,
+   "c": 0.03882650852121409,
+   "c_se": 0.07377363913269046,
+   "c_z": 0.5262924396528699,
+   "roi_med": -0.0462926601709603,
+   "roi_med_se": 0.02259123225935623,
+   "roi_med_lo": -0.09057147539929851,
+   "roi_med_hi": -0.0020138449426220922,
+   "roi_best": -0.03402633586176092,
+   "roi_best_se": 0.022876437502756346,
+   "roi_best_lo": -0.07886415336716335,
+   "roi_best_hi": 0.01081148164364152,
+   "ctl_roi_med": -0.04634911818741181,
+   "ctl_roi_best": -0.03403007222470848,
+   "ctl_shopping_worth": 0.012319045962703327,
+   "roi_mde80": 0.05617309901288926,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-9%",
+     "n": 596.0,
+     "mean_edge": 0.05300464353218648,
+     "win_rate": 0.48322147651006714,
+     "mkt_implied": 0.5006675812286997,
+     "gap": -0.01744610471863256,
+     "roi_med": -0.07973428919244352,
+     "roi_med_se": 0.038127034471906115,
+     "roi_best": -0.06660664031118974,
+     "roi_best_se": 0.03869962948331297
+    },
+    {
+     "bucket": "9%-15%",
+     "n": 596.0,
+     "mean_edge": 0.11667851788618365,
+     "win_rate": 0.5285234899328859,
+     "mkt_implied": 0.4999960384901923,
+     "gap": 0.028527451442693585,
+     "roi_med": 0.00808872726438832,
+     "roi_med_se": 0.03901528708399923,
+     "roi_best": 0.019501427003589346,
+     "roi_best_se": 0.03946323128197417
+    },
+    {
+     "bucket": "15%+",
+     "n": 596.0,
+     "mean_edge": 0.2087667311650792,
+     "win_rate": 0.48825503355704697,
+     "mkt_implied": 0.4992394914702584,
+     "gap": -0.010984457913211454,
+     "roi_med": -0.06723241858482569,
+     "roi_med_se": 0.03965585670637969,
+     "roi_best": -0.054973794277682377,
+     "roi_best_se": 0.04018867242295248
+    }
+   ]
+  },
+  "nba|spread (home covers)|PHASE": {
+   "n": 1957,
+   "coverage": 0.7656494522691706,
+   "dates": 353,
+   "gain": -0.03813048735227416,
+   "gain_se": 0.006267943401561858,
+   "gain_z": -6.083412837258985,
+   "gain_lo": -0.0504156564193354,
+   "gain_hi": -0.025845318285212915,
+   "p_one_sided": 0.9999999994117456,
+   "ll_model": 0.7308845920408561,
+   "ll_market": 0.6927541046885819,
+   "mde80": 0.01558524126798356,
+   "n_for_sesoi": 475354.8017111216,
+   "c": -0.019557009433235222,
+   "c_se": 0.07934635567199423,
+   "c_z": -0.24647646722529923,
+   "roi_med": -0.06674597689028554,
+   "roi_med_se": 0.021906692319323372,
+   "roi_med_lo": -0.10968309383615935,
+   "roi_med_hi": -0.02380885994441173,
+   "roi_best": -0.05428070397669307,
+   "roi_best_se": 0.022198701675788496,
+   "roi_best_lo": -0.09779015926123852,
+   "roi_best_hi": -0.010771248692147621,
+   "ctl_roi_med": -0.04630015669169834,
+   "ctl_roi_best": -0.033682246589500586,
+   "ctl_shopping_worth": 0.012617910102197753,
+   "roi_mde80": 0.05447099045199756,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 652.0,
+     "mean_edge": 0.02699123578886994,
+     "win_rate": 0.47699386503067487,
+     "mkt_implied": 0.500152093801869,
+     "gap": -0.02315822877119411,
+     "roi_med": -0.0906615970035773,
+     "roi_med_se": 0.036673342092903315,
+     "roi_best": -0.07724514410544392,
+     "roi_best_se": 0.03725545371586551
+    },
+    {
+     "bucket": "5%-13%",
+     "n": 652.0,
+     "mean_edge": 0.08721964083374056,
+     "win_rate": 0.5015337423312883,
+     "mkt_implied": 0.49962337209364155,
+     "gap": 0.0019103702376467857,
+     "roi_med": -0.042583151442111666,
+     "roi_med_se": 0.03643289623357017,
+     "roi_best": -0.03074834989250267,
+     "roi_best_se": 0.03690939221656428
+    },
+    {
+     "bucket": "13%+",
+     "n": 653.0,
+     "mean_edge": 0.1923659822956558,
+     "win_rate": 0.4885145482388974,
+     "mkt_implied": 0.4992810516469814,
+     "gap": -0.010766503408083994,
+     "roi_med": -0.06699280365650775,
+     "roi_med_se": 0.03615578575310337,
+     "roi_best": -0.05484774823235401,
+     "roi_best_se": 0.036631207630566785
+    }
+   ]
+  },
+  "nba|spread (home covers)|DQ": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nba|spread (home covers)|COMBO": {
+   "n": 536,
+   "coverage": 0.20970266040688576,
+   "dates": 246,
+   "gain": -0.11214803908844442,
+   "gain_se": 0.01951924023404851,
+   "gain_z": -5.745512517071145,
+   "gain_lo": -0.1504057499471795,
+   "gain_hi": -0.07389032822970934,
+   "p_one_sided": 0.9999999954178511,
+   "ll_model": 0.8045656622409486,
+   "ll_market": 0.6924176231525042,
+   "mde80": 0.04853459084196162,
+   "n_for_sesoi": 1262605.0883933906,
+   "c": -0.04178934341702879,
+   "c_se": 0.0897065260713453,
+   "c_z": -0.46584507557223803,
+   "roi_med": -0.06959350652122841,
+   "roi_med_se": 0.04106052853270763,
+   "roi_med_lo": -0.15007214244533534,
+   "roi_med_hi": 0.010885129402878543,
+   "roi_best": -0.05755109166207104,
+   "roi_best_se": 0.041597677976773745,
+   "roi_best_lo": -0.13908254049654759,
+   "roi_best_hi": 0.023980357172405493,
+   "ctl_roi_med": -0.04653178853720944,
+   "ctl_roi_best": -0.033726646193944304,
+   "ctl_shopping_worth": 0.012805142343265137,
+   "roi_mde80": 0.10209700419657751,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-17%",
+     "n": 179.0,
+     "mean_edge": 0.15715394017919537,
+     "win_rate": 0.5083798882681564,
+     "mkt_implied": 0.49962448266161985,
+     "gap": 0.008755405606536537,
+     "roi_med": -0.030057459827554325,
+     "roi_med_se": 0.07278304934939138,
+     "roi_best": -0.020010572214067265,
+     "roi_best_se": 0.07355153356083571
+    },
+    {
+     "bucket": "17%-22%",
+     "n": 178.0,
+     "mean_edge": 0.19143503273385795,
+     "win_rate": 0.47191011235955055,
+     "mkt_implied": 0.49940140283632306,
+     "gap": -0.027491290476772512,
+     "roi_med": -0.09901654638351419,
+     "roi_med_se": 0.07266127586483613,
+     "roi_best": -0.08658176753920492,
+     "roi_best_se": 0.07364771844713847
+    },
+    {
+     "bucket": "22%+",
+     "n": 179.0,
+     "mean_edge": 0.26551037818515144,
+     "win_rate": 0.48044692737430167,
+     "mkt_implied": 0.49826992645629725,
+     "gap": -0.017822999081995583,
+     "roi_med": -0.07987088787698701,
+     "roi_med_se": 0.06856462229031572,
+     "roi_best": -0.06622311777974066,
+     "roi_best_se": 0.06974599851283371
+    }
+   ]
+  },
+  "nba|total (over)|NONE": {
+   "n": 2416,
+   "coverage": 1.0,
+   "dates": 424,
+   "gain": -0.02471803699620599,
+   "gain_se": 0.0053553907140236265,
+   "gain_z": -4.615543163168159,
+   "gain_lo": -0.0352146027956923,
+   "gain_hi": -0.014221471196719683,
+   "p_one_sided": 0.9999980396572942,
+   "ll_model": 0.7178802838638797,
+   "ll_market": 0.6931622468676737,
+   "mde80": 0.013316179010419748,
+   "n_for_sesoi": 428406.6262251049,
+   "c": 0.07934657945475786,
+   "c_se": 0.08426374988400943,
+   "c_z": 0.9416454829506146,
+   "roi_med": -0.02395403224479737,
+   "roi_med_se": 0.019279594192300013,
+   "roi_med_lo": -0.061742036861705395,
+   "roi_med_hi": 0.013833972372110655,
+   "roi_best": -0.014765665399661369,
+   "roi_best_se": 0.019471331068605265,
+   "roi_best_lo": -0.05292947429412769,
+   "roi_best_hi": 0.02339814349480495,
+   "ctl_roi_med": -0.04590562369621512,
+   "ctl_roi_best": -0.03659424301212574,
+   "ctl_shopping_worth": 0.009311380684089376,
+   "roi_mde80": 0.04793871095915398,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 805.0,
+     "mean_edge": 0.02331902928235285,
+     "win_rate": 0.4956521739130435,
+     "mkt_implied": 0.4999350945008106,
+     "gap": -0.004282920587767081,
+     "roi_med": -0.05364003475107275,
+     "roi_med_se": 0.032987762047794154,
+     "roi_best": -0.04471426714894535,
+     "roi_best_se": 0.03327912585356725
+    },
+    {
+     "bucket": "5%-11%",
+     "n": 805.0,
+     "mean_edge": 0.07413663561761707,
+     "win_rate": 0.5304347826086957,
+     "mkt_implied": 0.5001243652865011,
+     "gap": 0.030310417322194638,
+     "roi_med": 0.01186214673881799,
+     "roi_med_se": 0.03379870583206143,
+     "roi_best": 0.020595021839984688,
+     "roi_best_se": 0.03408340933765637
+    },
+    {
+     "bucket": "11%+",
+     "n": 806.0,
+     "mean_edge": 0.17292801502704933,
+     "win_rate": 0.5086848635235732,
+     "mkt_implied": 0.5002092967984836,
+     "gap": 0.008475566725089645,
+     "roi_med": -0.030076603044125738,
+     "roi_med_se": 0.03418240897393383,
+     "roi_best": -0.020171036143757447,
+     "roi_best_se": 0.03458019628574075
+    }
+   ]
+  },
+  "nba|total (over)|EDGE": {
+   "n": 497,
+   "coverage": 0.20571192052980133,
+   "dates": 303,
+   "gain": -0.10342857845759174,
+   "gain_se": 0.021705186998350234,
+   "gain_z": -4.76515491276132,
+   "gain_lo": -0.1459707449743582,
+   "gain_hi": -0.06088641194082528,
+   "p_one_sided": 0.999999056456956,
+   "ll_model": 0.7964846148103072,
+   "ll_market": 0.6930560363527156,
+   "mde80": 0.053969947471397856,
+   "n_for_sesoi": 1447639.3493425252,
+   "c": -0.002184095157953152,
+   "c_se": 0.09871858692537107,
+   "c_z": -0.022124457267649875,
+   "roi_med": -0.04853894132084699,
+   "roi_med_se": 0.04403318113381231,
+   "roi_med_lo": -0.13484397634311912,
+   "roi_med_hi": 0.03776609370142514,
+   "roi_best": -0.03823802395276119,
+   "roi_best_se": 0.04457805166403552,
+   "roi_best_lo": -0.12561100521427082,
+   "roi_best_hi": 0.04913495730874843,
+   "ctl_roi_med": -0.04615052224886761,
+   "ctl_roi_best": -0.03633338918162797,
+   "ctl_shopping_worth": 0.009817133067239643,
+   "roi_mde80": 0.10948850488922432,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-17%",
+     "n": 166.0,
+     "mean_edge": 0.15513771450982464,
+     "win_rate": 0.4819277108433735,
+     "mkt_implied": 0.5001511785272745,
+     "gap": -0.01822346768390104,
+     "roi_med": -0.08123711219820655,
+     "roi_med_se": 0.07558009144109924,
+     "roi_best": -0.07134028872665121,
+     "roi_best_se": 0.07635527899819329
+    },
+    {
+     "bucket": "17%-21%",
+     "n": 165.0,
+     "mean_edge": 0.18810935617891186,
+     "win_rate": 0.5333333333333333,
+     "mkt_implied": 0.5002266076495329,
+     "gap": 0.033106725683800464,
+     "roi_med": 0.016771055055544454,
+     "roi_med_se": 0.07144106763823199,
+     "roi_best": 0.02814770331397102,
+     "roi_best_se": 0.07226958652273076
+    },
+    {
+     "bucket": "21%+",
+     "n": 166.0,
+     "mean_edge": 0.26925218474547924,
+     "win_rate": 0.4819277108433735,
+     "mkt_implied": 0.5002252682916022,
+     "gap": -0.018297557448228696,
+     "roi_med": -0.08075733310676807,
+     "roi_med_se": 0.076016197652214,
+     "roi_best": -0.07112157242592432,
+     "roi_best_se": 0.07694200668846843
+    }
+   ]
+  },
+  "nba|total (over)|SD": {
+   "n": 766,
+   "coverage": 0.3170529801324503,
+   "dates": 224,
+   "gain": -0.01757771628318482,
+   "gain_se": 0.009296724010628359,
+   "gain_z": -1.890743047022728,
+   "gain_lo": -0.0357992953440164,
+   "gain_hi": 0.0006438627776467615,
+   "p_one_sided": 0.9706706734460082,
+   "ll_model": 0.7107181180951636,
+   "ll_market": 0.6931404018119788,
+   "mde80": 0.023116304252427413,
+   "n_for_sesoi": 409322.45807474793,
+   "c": 0.20667484460973368,
+   "c_se": 0.14527955493319925,
+   "c_z": 1.4226010308523074,
+   "roi_med": 0.0012613211660541036,
+   "roi_med_se": 0.034050971853622665,
+   "roi_med_lo": -0.06547858366704633,
+   "roi_med_hi": 0.06800122599915452,
+   "roi_best": 0.01108777105995467,
+   "roi_best_se": 0.034386566794663724,
+   "roi_best_lo": -0.05630989985758623,
+   "roi_best_hi": 0.07848544197749557,
+   "ctl_roi_med": -0.045934197327183304,
+   "ctl_roi_best": -0.036665406880360595,
+   "ctl_shopping_worth": 0.00926879044682271,
+   "roi_mde80": 0.08466774151403275,
+   "mono_gap_rho": 1.0,
+   "mono_roi_rho": 1.0,
+   "buckets": [
+    {
+     "bucket": "0%-4%",
+     "n": 255.0,
+     "mean_edge": 0.021060176857792805,
+     "win_rate": 0.5176470588235295,
+     "mkt_implied": 0.5002377534947247,
+     "gap": 0.017409305328804803,
+     "roi_med": -0.012385623988457781,
+     "roi_med_se": 0.057257654305304134,
+     "roi_best": -0.002391993055346155,
+     "roi_best_se": 0.057743337944140466
+    },
+    {
+     "bucket": "4%-11%",
+     "n": 255.0,
+     "mean_edge": 0.07162402342839974,
+     "win_rate": 0.5254901960784314,
+     "mkt_implied": 0.4997620179410844,
+     "gap": 0.025728178137347013,
+     "roi_med": 0.003095975824970744,
+     "roi_med_se": 0.059367654426654655,
+     "roi_best": 0.011888410257177618,
+     "roi_best_se": 0.059933763609777875
+    },
+    {
+     "bucket": "11%+",
+     "n": 256.0,
+     "mean_edge": 0.17713113319341983,
+     "win_rate": 0.53125,
+     "mkt_implied": 0.5001624329879955,
+     "gap": 0.031087567012004547,
+     "roi_med": 0.013027469901900937,
+     "roi_med_se": 0.05823206390140122,
+     "roi_best": 0.023717368146321284,
+     "roi_best_se": 0.05897205220932301
+    }
+   ]
+  },
+  "nba|total (over)|AGREE": {
+   "n": 1544,
+   "coverage": 0.6390728476821192,
+   "dates": 412,
+   "gain": -0.03825035791232798,
+   "gain_se": 0.00813893818456673,
+   "gain_z": -4.699674213628914,
+   "gain_lo": -0.05420267675407878,
+   "gain_hi": -0.022298039070577192,
+   "p_one_sided": 0.9999986971157543,
+   "ll_model": 0.7313394315306785,
+   "ll_market": 0.6930890736183505,
+   "mde80": 0.020237469795925174,
+   "n_for_sesoi": 632353.2036960787,
+   "c": 0.05306682959070872,
+   "c_se": 0.088268439576013,
+   "c_z": 0.6011982294646756,
+   "roi_med": -0.026892330268851218,
+   "roi_med_se": 0.02483032764856117,
+   "roi_med_lo": -0.07555977246003111,
+   "roi_med_hi": 0.02177511192232867,
+   "roi_best": -0.0176084149435411,
+   "roi_best_se": 0.025088317370201292,
+   "roi_best_lo": -0.06678151698913563,
+   "roi_best_hi": 0.03156468710205343,
+   "ctl_roi_med": -0.04600864058463012,
+   "ctl_roi_best": -0.03658119083517833,
+   "ctl_shopping_worth": 0.00942744974945179,
+   "roi_mde80": 0.06174060969814735,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-8%",
+     "n": 515.0,
+     "mean_edge": 0.04771318096631306,
+     "win_rate": 0.4893203883495146,
+     "mkt_implied": 0.5007321158294019,
+     "gap": -0.011411727479887335,
+     "roi_med": -0.06757601199475356,
+     "roi_med_se": 0.04051764583492648,
+     "roi_best": -0.05896005213050648,
+     "roi_best_se": 0.040950169933891785
+    },
+    {
+     "bucket": "8%-14%",
+     "n": 514.0,
+     "mean_edge": 0.1060112608387927,
+     "win_rate": 0.5408560311284046,
+     "mkt_implied": 0.5000414519509377,
+     "gap": 0.04081457917746689,
+     "roi_med": 0.03174621684828092,
+     "roi_med_se": 0.04305738472883196,
+     "roi_best": 0.040757139883683395,
+     "roi_best_se": 0.04342266348536865
+    },
+    {
+     "bucket": "14%+",
+     "n": 515.0,
+     "mean_edge": 0.20090233893292134,
+     "win_rate": 0.5009708737864078,
+     "mkt_implied": 0.5002653804565725,
+     "gap": 0.0007054933298352717,
+     "roi_med": -0.044733334403542865,
+     "roi_med_se": 0.0434267245498591,
+     "roi_best": -0.034509001409378404,
+     "roi_best_se": 0.04396774251281658
+    }
+   ]
+  },
+  "nba|total (over)|PHASE": {
+   "n": 1838,
+   "coverage": 0.7607615894039735,
+   "dates": 345,
+   "gain": -0.02604078873462761,
+   "gain_se": 0.00646003015012239,
+   "gain_z": -4.031063033681701,
+   "gain_lo": -0.038702447828867496,
+   "gain_hi": -0.013379129640387727,
+   "p_one_sided": 0.999972237425655,
+   "ll_model": 0.7190536726702241,
+   "ll_market": 0.6930128839355967,
+   "mde80": 0.01606286496827932,
+   "n_for_sesoi": 474232.72975810367,
+   "c": 0.08873017255025448,
+   "c_se": 0.09363171929341685,
+   "c_z": 0.9476507877869653,
+   "roi_med": -0.020203745021499884,
+   "roi_med_se": 0.022708554192176066,
+   "roi_med_lo": -0.06471251123816497,
+   "roi_med_hi": 0.024305021195165203,
+   "roi_best": -0.010727363834038738,
+   "roi_best_se": 0.02294892098145768,
+   "roi_best_lo": -0.05570724895769579,
+   "roi_best_hi": 0.034252521289618316,
+   "ctl_roi_med": -0.046031576816996184,
+   "ctl_roi_best": -0.03666343366991621,
+   "ctl_shopping_worth": 0.009368143147079976,
+   "roi_mde80": 0.05646481999884578,
+   "mono_gap_rho": 0.5,
+   "mono_roi_rho": 0.5,
+   "buckets": [
+    {
+     "bucket": "0%-5%",
+     "n": 613.0,
+     "mean_edge": 0.023156487467518257,
+     "win_rate": 0.49429037520391517,
+     "mkt_implied": 0.4999341961901224,
+     "gap": -0.005643820986207249,
+     "roi_med": -0.056622048277685876,
+     "roi_med_se": 0.0391523793802811,
+     "roi_best": -0.04727130484969345,
+     "roi_best_se": 0.039491329071600516
+    },
+    {
+     "bucket": "5%-11%",
+     "n": 612.0,
+     "mean_edge": 0.07535177166901946,
+     "win_rate": 0.5277777777777778,
+     "mkt_implied": 0.5002076340821082,
+     "gap": 0.02757014369566957,
+     "roi_med": 0.006698403207490269,
+     "roi_med_se": 0.0378206456541596,
+     "roi_best": 0.015734331421493886,
+     "roi_best_se": 0.03817209908210591
+    },
+    {
+     "bucket": "11%+",
+     "n": 613.0,
+     "mean_edge": 0.17952073154084813,
+     "win_rate": 0.5187601957585645,
+     "mkt_implied": 0.50008348324094,
+     "gap": 0.018676712517624483,
+     "roi_med": -0.010643703944990864,
+     "roi_med_se": 0.03880051517609893,
+     "roi_best": -0.0006019505449516764,
+     "roi_best_se": 0.039250905401854455
+    }
+   ]
+  },
+  "nba|total (over)|DQ": {
+   "n": 0,
+   "not_applicable": true
+  },
+  "nba|total (over)|COMBO": {
+   "n": 386,
+   "coverage": 0.1597682119205298,
+   "dates": 246,
+   "gain": -0.10637926209112233,
+   "gain_se": 0.026044115391961577,
+   "gain_z": -4.084579586986314,
+   "gain_lo": -0.15742572825936701,
+   "gain_hi": -0.055332795922877646,
+   "p_one_sided": 0.9999779216548126,
+   "ll_model": 0.7994994999357746,
+   "ll_market": 0.6931202378446523,
+   "mde80": 0.06475869292211246,
+   "n_for_sesoi": 1618763.6872664571,
+   "c": 0.017988661937835153,
+   "c_se": 0.10944068075297661,
+   "c_z": 0.1643690610664069,
+   "roi_med": -0.03133568280518635,
+   "roi_med_se": 0.05084660808672717,
+   "roi_med_lo": -0.1309950346551716,
+   "roi_med_hi": 0.06832366904479889,
+   "roi_best": -0.02103579316716728,
+   "roi_best_se": 0.051486293481805785,
+   "roi_best_lo": -0.12194892839150662,
+   "roi_best_hi": 0.07987734205717206,
+   "ctl_roi_med": -0.04604320637426869,
+   "ctl_roi_best": -0.03616272172952439,
+   "ctl_shopping_worth": 0.009880484644744301,
+   "roi_mde80": 0.1264300910076471,
+   "mono_gap_rho": -0.5,
+   "mono_roi_rho": -0.5,
+   "buckets": [
+    {
+     "bucket": "0%-17%",
+     "n": 129.0,
+     "mean_edge": 0.15685562737601821,
+     "win_rate": 0.5271317829457365,
+     "mkt_implied": 0.5000672366437423,
+     "gap": 0.027064546301994175,
+     "roi_med": 0.005636667314626847,
+     "roi_med_se": 0.08351710746964652,
+     "roi_best": 0.016419147534371004,
+     "roi_best_se": 0.0844737416437914
+    },
+    {
+     "bucket": "17%-22%",
+     "n": 128.0,
+     "mean_edge": 0.19543520741648968,
+     "win_rate": 0.4921875,
+     "mkt_implied": 0.5000776892429921,
+     "gap": -0.007890189242992118,
+     "roi_med": -0.06092171373908481,
+     "roi_med_se": 0.08654106812761729,
+     "roi_best": -0.0508063356877612,
+     "roi_best_se": 0.08756061522473294
+    },
+    {
+     "bucket": "22%+",
+     "n": 129.0,
+     "mean_edge": 0.27890711875779545,
+     "win_rate": 0.5038759689922481,
+     "mkt_implied": 0.500013698513835,
+     "gap": 0.0038622704784130324,
+     "roi_med": -0.03895135106810808,
+     "roi_med_se": 0.08632038415167063,
+     "roi_best": -0.028950970747496096,
+     "roi_best_se": 0.08739587784092277
+    }
+   ]
+  }
+ }
+}
\ No newline at end of file
```

#### docs/analysis/nba_confidence_gated_eval_2026-11-05/held_scored.lock (+1/-0)

```diff
diff --git a/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_scored.lock b/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_scored.lock
new file mode 100644
index 0000000..8085c8d
--- /dev/null
+++ b/docs/analysis/nba_confidence_gated_eval_2026-11-05/held_scored.lock
@@ -0,0 +1 @@
+2026-11-05T17:34:56
\ No newline at end of file
```

#### mlb_core/eval/garble.py (+54/-0)

```diff
diff --git a/mlb_core/eval/garble.py b/mlb_core/eval/garble.py
new file mode 100644
index 0000000..fbfb016
--- /dev/null
+++ b/mlb_core/eval/garble.py
@@ -0,0 +1,54 @@
+"""Leakage 'garble' test for walk-forward replay loops.
+
+A replay is leak-free only if the prediction for a game does not depend on anything that happens at or after its kickoff. The
+test: take a cut-off day T, SCRAMBLE every post-kickoff field (final scores, box / play-by-play statistics) of every game on or
+after T -- including the games that are being predicted -- re-run the replay, and require the predictions for every game on or
+before T to be bit-for-bit identical. A POWER check requires predictions AFTER T to change (otherwise the scramble did nothing and
+the test proves nothing). Identifier / pre-game columns (ids, dates, teams, closing lines) are never touched.
+"""
+from __future__ import annotations
+
+from typing import Iterable, Sequence
+
+import numpy as np
+import pandas as pd
+
+
+def garble_columns(df: pd.DataFrame, cols: Iterable[str], mask: Sequence[bool], seed: int = 0) -> pd.DataFrame:
+    """Permute each listed column's values among the masked rows (independently per column, so row-level structure -- e.g. a
+    score matching its own play -- is destroyed while marginal distributions survive). Unmasked rows are untouched. MISSING values
+    stay where they are (only non-null cells are permuted): a replay legitimately skips games with no final score, so moving a NaN
+    onto a game would drop that game from the replay and masquerade as a leak (it did, on the first real-data NFL run)."""
+    out = df.copy()
+    base = np.asarray(mask, dtype=bool)
+    rng = np.random.default_rng(seed)
+    for c in cols:
+        if c not in out.columns:
+            continue
+        idx = np.flatnonzero(base & out[c].notna().to_numpy())
+        if len(idx) < 2:
+            continue
+        vals = out[c].to_numpy(copy=True)
+        vals[idx] = vals[rng.permutation(idx)]
+        out[c] = vals
+    return out
+
+
+def prediction_diff(a: pd.DataFrame, b: pd.DataFrame, key: str, cols: Sequence[str], date_col: str, upto: str,
+                    after: bool = False) -> pd.DataFrame:
+    """Rows (by `key`) whose any `cols` value differs between the two runs, restricted to games with date <= upto (or > upto when
+    after=True, used by the power check). NaN == NaN. Games present in only one run count as differences."""
+    m = a.merge(b, on=key, how="outer", suffixes=("_a", "_b"), indicator=True)
+    dates = m[f"{date_col}_a"].fillna(m[f"{date_col}_b"]).astype(str)
+    m = m[(dates > upto) if after else (dates <= upto)]
+    bad = m["_merge"] != "both"
+    for c in cols:
+        x, y = m[f"{c}_a"].astype(float), m[f"{c}_b"].astype(float)
+        bad = bad | ~((x == y) | (x.isna() & y.isna()))
+    return m[bad]
+
+
+def summarize(before: pd.DataFrame, after: pd.DataFrame, n_checked: int) -> dict:
+    """One cut-off: leak = any pre-cutoff prediction changed; power_ok = some post-cutoff prediction changed."""
+    return {"n_checked_before": int(n_checked), "leak": len(before) > 0, "n_changed_before": int(len(before)),
+            "power_ok": len(after) > 0, "n_changed_after": int(len(after))}
```

#### mlb_core/eval/gated_run.py (+114/-0)

```diff
diff --git a/mlb_core/eval/gated_run.py b/mlb_core/eval/gated_run.py
new file mode 100644
index 0000000..2d7b644
--- /dev/null
+++ b/mlb_core/eval/gated_run.py
@@ -0,0 +1,114 @@
+"""Two-stage driver for the confidence-gated evaluation (protocol in mlb_core.eval.gating), ONE model / sport at a time.
+
+A sport adapter builds a `GatedSource` (event frames, the records file they came from, its season split and its PHASE minimum) and calls:
+
+    run_dev(source, out_dir)    reads the DEV seasons only, freezes thresholds from features, screens every gate, writes
+                                out_dir/frozen.json, dev_results.json, dev_report.md
+    run_held(source, out_dir)   refuses to run unless frozen.json exists and is unedited and the records file is the one the
+                                thresholds were frozen on; scores the held-out seasons with exactly those thresholds and survivors;
+                                writes held_results.json, held_report.md and held_scored.lock. A second run is refused unless
+                                allow_rescore=True (and the report says so): re-scoring the held-out split after looking at it is how
+                                a forking-paths result gets manufactured.
+
+Nothing here imports a sport package; the family of cells (and so the max-T penalty) is the one source's own cells.
+UNVALIDATED research tool.
+"""
+from __future__ import annotations
+
+import hashlib
+import json
+import os
+import time
+from dataclasses import dataclass
+from typing import Callable, Dict, List, Tuple
+
+import pandas as pd
+
+from mlb_core.eval import gating as G
+
+
+@dataclass
+class GatedSource:
+    label: str                                         # names the cells, e.g. "nfl"; never interpreted
+    events_fn: Callable[[], Dict[str, pd.DataFrame]]   # market -> event frame with a `season` column (see gating.py)
+    records_path: str                                  # file the events were built from (its hash is frozen)
+    dev_seasons: List[int]
+    held_seasons: List[int]
+    phase_min: float
+
+
+def _strip(res: Dict[Tuple[str, str, str], dict]) -> Dict[str, dict]:
+    return {"|".join(k): {a: b for a, b in v.items() if a != "diffs"} for k, v in res.items()}
+
+
+def _sha(obj) -> str:
+    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]
+
+
+def _file_sha(path: str) -> str:
+    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
+
+
+def _jsonable(o):
+    import numpy as np
+    if isinstance(o, (np.floating, np.integer)):
+        return o.item()
+    if isinstance(o, np.bool_):
+        return bool(o)
+    raise TypeError(type(o))
+
+
+def run_dev(src: GatedSource, out_dir: str) -> Dict[str, object]:
+    dev, _held_unused = G.split_by_season(src.events_fn(), src.dev_seasons, src.held_seasons)
+    th = G.freeze_thresholds(src.label, dev, src.phase_min)           # features only
+    dev_res = G.run_split(src.label, dev, th)
+    surv = G.screen_dev(dev_res)
+    frozen: Dict[str, object] = {
+        "spec_version": G.SPEC_VERSION, "label": src.label, "dev_seasons": src.dev_seasons, "held_seasons": src.held_seasons,
+        "thresholds": th, "survivors": ["|".join(k) for k in surv], "dev_cells_tried": len(G.tried(dev_res)),
+        "dev_cells_not_applicable": ["|".join(k) for k, v in dev_res.items() if v.get("not_applicable")],
+        "inputs_sha": _file_sha(src.records_path)}
+    frozen["frozen_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
+    frozen["frozen_sha"] = _sha({k: v for k, v in frozen.items() if k != "frozen_at"})
+    os.makedirs(out_dir, exist_ok=True)
+    json.dump(frozen, open(os.path.join(out_dir, "frozen.json"), "w"), indent=1, default=_jsonable)
+    json.dump(_strip(dev_res), open(os.path.join(out_dir, "dev_results.json"), "w"), indent=1, default=_jsonable)
+    lines = [f"# DEV split ({G.SPEC_VERSION}, {src.label})", "",
+             f"gate cells tried on dev: {frozen['dev_cells_tried']}; survivors (dev gain > 0, c > 0, n >= {G.MIN_N_SCREEN}): "
+             f"{len(surv)}", "", G.render_table(src.label, dev_res), ""]
+    open(os.path.join(out_dir, "dev_report.md"), "w").write("\n".join(lines) + "\n")
+    print("\n".join(lines))
+    return frozen
+
+
+def run_held(src: GatedSource, out_dir: str, allow_rescore: bool = False, B: int = 4000) -> Dict[str, object]:
+    fz_path = os.path.join(out_dir, "frozen.json")
+    if not os.path.exists(fz_path):
+        raise SystemExit("frozen.json missing: run the dev stage first (thresholds must be frozen before held-out is scored)")
+    frozen = json.load(open(fz_path))
+    lock = os.path.join(out_dir, "held_scored.lock")
+    if os.path.exists(lock) and not allow_rescore:
+        raise SystemExit(f"held-out split already scored ({open(lock).read().strip()}); pass allow_rescore to repeat (it is flagged)")
+    check = {k: v for k, v in frozen.items() if k not in ("frozen_at", "frozen_sha")}
+    if _sha(check) != frozen["frozen_sha"]:
+        raise SystemExit("frozen.json was edited after freezing")
+    if _file_sha(src.records_path) != frozen["inputs_sha"]:
+        raise SystemExit("records file differs from the one the thresholds were frozen on")
+    if src.label != frozen["label"] or list(src.dev_seasons) != list(frozen["dev_seasons"]) \
+            or list(src.held_seasons) != list(frozen["held_seasons"]):
+        raise SystemExit("label / season split differs from the frozen one")
+    _dev_unused, held = G.split_by_season(src.events_fn(), src.dev_seasons, src.held_seasons)
+    held_res = G.run_split(src.label, held, frozen["thresholds"])
+    surv = [tuple(s.split("|")) for s in frozen["survivors"]]
+    conf = G.confirm(held_res, surv, B=B)
+    v = G.verdict(conf, held_res)
+    open(lock, "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + (" (re-score)" if allow_rescore else ""))
+    json.dump({"verdict": v, "label": src.label, "n_family": conf["n_family"], "n_survivors": conf["n_survivors"],
+               "any_strict": conf["any_strict"], "cells": {"|".join(k): c for k, c in conf["cells"].items()},
+               "results": _strip(held_res)}, open(os.path.join(out_dir, "held_results.json"), "w"), indent=1, default=_jsonable)
+    lines = [f"# HELD-OUT split ({G.SPEC_VERSION}, {src.label})" + (" -- RE-SCORED, not a clean single look" if allow_rescore else ""),
+             "", f"verdict: {v}; family of gate cells tried: {conf['n_family']}; dev survivors: {conf['n_survivors']}; "
+             f"any max-T-adjusted p < .05 over the family: {conf['any_strict']}", "", G.render_table(src.label, held_res, conf), ""]
+    open(os.path.join(out_dir, "held_report.md"), "w").write("\n".join(lines) + "\n")
+    print("\n".join(lines))
+    return {"verdict": v, "conf": conf}
```

#### mlb_core/eval/gating.py (+357/-0)

```diff
diff --git a/mlb_core/eval/gating.py b/mlb_core/eval/gating.py
new file mode 100644
index 0000000..405a213
--- /dev/null
+++ b/mlb_core/eval/gating.py
@@ -0,0 +1,357 @@
+"""Confidence-gated scoring of a probability model against the closing line: "does the model beat the market WHEN it is confident?"
+
+Sport-agnostic: nothing here imports a sport package. A sport's adapter supplies event frames (see below) and its own PHASE minimum;
+the label strings ("nfl", "nba", ...) only name cells and are never interpreted.
+
+This is a garden of forking paths, so the protocol is fixed in code BEFORE any outcome is looked at (PRE-REGISTRATION):
+
+  1. Gates are the small closed family in GATES below; every gate has exactly ONE threshold.
+       EDGE   |p_model - p_mkt| >= the DEV 75th percentile of that statistic (per market)
+       SD     Kalman rating uncertainty (c_sd) <= the DEV 33rd percentile (per market)
+       AGREE  the Kalman-only margin/total, the feature-side margin/total and the blended prediction are all on the same side of
+              the market line AND that side is the side the model bets (not applicable where the model has one variant)
+       PHASE  games already played this season >= phase_min  (a constant the sport adapter fixes up front, not fitted)
+       DQ     no dropped box-score game in either team's last 10  (declared degenerate when it removes < 2% of games)
+       COMBO  EDGE & AGREE & PHASE (AGREE omitted where not applicable)
+  2. Thresholds come from freeze_thresholds(), which reads DEV-split FEATURES only (never y) and returns a JSON-able dict that
+     is frozen before the held-out split is scored. Seasons: chronological, earlier = DEV, later = HELD-OUT.
+  3. Screen on DEV: a cell advances only if its DEV paired log-loss gain > 0, DEV blend c > 0 and n >= MIN_N_SCREEN. The held-out
+     split is then scored ONCE, for every cell (an exhibit) and, as the confirmatory family, for the survivors only.
+  4. Multiplicity: Holm over the confirmatory family; AND a Westfall-Young style max-statistic sign-flip over the WHOLE family of
+     gates tried (date-clustered, so overlapping gates are handled), which is the honest penalty for every fork.
+
+Event frame = mlb_core.eval.market_scoring's (date, p_model, p_mkt, y, dec_*) plus the confidence inputs, all pre-game:
+    c_kal c_feat c_mu   Kalman-only / feature-side / blended expected margin (ML, spread) or total, on the line's scale
+    c_line              the market's line on that scale (home margin the market implies, or the total line)
+    c_sd                Kalman rating sd of that quantity     c_phase  games played this season     c_dq  1 = hole in recent data
+UNVALIDATED research tool: nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import math
+from typing import Dict, Iterable, List, Optional, Sequence, Tuple
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.eval import market_scoring as ms
+
+SPEC_VERSION = "gates-v1-2026-11-05"
+GATES = ("EDGE", "SD", "AGREE", "PHASE", "DQ", "COMBO")
+EDGE_Q = 0.75            # EDGE: keep the top quartile of dev |edge|
+SD_Q = 1.0 / 3.0         # SD: keep the lowest tercile of dev Kalman sd
+DQ_DEGENERATE = 0.98     # a gate that keeps more than this share of games is not a gate
+MIN_N_SCREEN = 100       # dev cells smaller than this do not advance
+SESOI = 0.001            # nats / game: the paired log-loss gain that is roughly break-even against a ~4.5% two-way vig
+Z_ONE_SIDED_05, Z_POWER_80 = 1.6449, 0.8416
+EPS = 1e-6
+
+
+# ---------------------------------------------------------------------------------------------------- features
+def derive_conf(df: pd.DataFrame) -> pd.DataFrame:
+    """Add edge and the agreement flag (1 / 0 / NaN where not applicable) from the c_* inputs. No outcomes are used."""
+    d = df.copy()
+    d["edge"] = (d["p_model"] - d["p_mkt"]).abs()
+    bet = np.sign(d["p_model"] - d["p_mkt"])
+    s_mu = np.sign(d["c_mu"] - d["c_line"])
+    s_k = np.sign(d["c_kal"] - d["c_line"])
+    s_f = np.sign(d["c_feat"] - d["c_line"])
+    ok = d[["c_mu", "c_line", "c_kal", "c_feat"]].notna().all(axis=1) & (bet != 0)
+    d["agree"] = np.where(ok, ((s_mu == bet) & (s_k == bet) & (s_f == bet)).astype(float), np.nan)
+    return d
+
+
+def freeze_thresholds(label: str, dev: Dict[str, pd.DataFrame], phase_min: float) -> Dict[str, object]:
+    """Thresholds from DEV FEATURES ONLY (the y column is never read here; a test pins that)."""
+    per: Dict[str, dict] = {}
+    for market, df in dev.items():
+        d = derive_conf(df)
+        per[market] = {
+            "n_dev": int(len(d)),
+            "edge_min": float(d["edge"].quantile(EDGE_Q)),
+            "sd_max": float(d["c_sd"].quantile(SD_Q)) if d["c_sd"].notna().any() else None,
+            "agree_applicable": bool(d["agree"].notna().mean() > 0.5),
+            "dq_share_flagged": float(d["c_dq"].mean()) if d["c_dq"].notna().any() else None,
+        }
+    return {"version": SPEC_VERSION, "label": label, "phase_min": phase_min, "edge_q": EDGE_Q, "sd_q": SD_Q,
+            "markets": per}
+
+
+def gate_masks(df: pd.DataFrame, th: Dict[str, object], market: str) -> Dict[str, Optional[pd.Series]]:
+    """Boolean mask per gate for one market; None = gate not applicable / degenerate on this market (not tried)."""
+    d = derive_conf(df)
+    m = th["markets"][market]
+    out: Dict[str, Optional[pd.Series]] = {}
+    out["EDGE"] = d["edge"] >= m["edge_min"]
+    out["SD"] = (d["c_sd"] <= m["sd_max"]) if m["sd_max"] is not None else None
+    out["AGREE"] = (d["agree"] == 1.0) if m["agree_applicable"] else None
+    out["PHASE"] = d["c_phase"] >= th["phase_min"]
+    dq_ok = m["dq_share_flagged"] is not None and (1.0 - m["dq_share_flagged"]) < DQ_DEGENERATE
+    out["DQ"] = (d["c_dq"] == 0.0) if dq_ok else None
+    combo = out["EDGE"] & out["PHASE"]
+    if out["AGREE"] is not None:
+        combo = combo & out["AGREE"]
+    out["COMBO"] = combo
+    return out
+
+
+# ---------------------------------------------------------------------------------------------------- statistics
+def normal_sf(z: float) -> float:
+    return 0.5 * math.erfc(z / math.sqrt(2.0)) if np.isfinite(z) else float("nan")
+
+
+def mde(se: float) -> float:
+    """Minimum detectable true mean (one-sided alpha 0.05, power 80%) for an estimator with standard error se."""
+    return (Z_ONE_SIDED_05 + Z_POWER_80) * se
+
+
+def n_needed(n: int, se: float, target: float) -> float:
+    """Games needed (same coverage) for the MDE to fall to `target`, assuming se ~ 1/sqrt(n)."""
+    return float(n * (mde(se) / target) ** 2) if target > 0 and np.isfinite(se) else float("nan")
+
+
+def blend_c_offset(df: pd.DataFrame, iters: int = 50) -> Dict[str, float]:
+    """Logistic fit  y ~ logit(p_mkt) + c * (logit(p_model) - logit(p_mkt))  with the market coefficient FIXED at 1 (offset), so c is
+    identified in every market including spread / total where p_mkt ~ 0.5. c > 0: the model adds information; c < 0: noise.
+    Date-clustered robust SE."""
+    lm = ms._logit(df["p_model"])
+    lk = ms._logit(df["p_mkt"])
+    x = lm - lk
+    y = df["y"].to_numpy(dtype=float)
+    c = 0.0
+    for _ in range(iters):
+        p = 1 / (1 + np.exp(-(lk + c * x)))
+        w = np.clip(p * (1 - p), 1e-9, None)
+        h = float((w * x * x).sum())
+        if h <= 0:
+            return {"c": float("nan"), "se_c": float("nan"), "z_c": float("nan"), "n": int(len(y))}
+        step = float((x * (y - p)).sum() / h)
+        c += step
+        if abs(step) < 1e-9:
+            break
+    p = 1 / (1 + np.exp(-(lk + c * x)))
+    w = np.clip(p * (1 - p), 1e-9, None)
+    h = float((w * x * x).sum())
+    sc = pd.Series(x * (y - p)).groupby(np.asarray(df["date"])).sum().to_numpy()
+    g = len(sc)
+    var = float((sc ** 2).sum()) * (g / (g - 1) if g > 1 else 1.0) / (h * h)
+    se = math.sqrt(max(var, 0.0))
+    return {"c": float(c), "se_c": se, "z_c": float(c / se) if se > 0 else float("nan"), "n": int(len(y))}
+
+
+def model_roi(df: pd.DataFrame) -> Dict[str, float]:
+    """Flat 1u on the side the model prefers over the market: ROI at the median (close) and best available price, with
+    date-clustered SE and 95% CI, plus the both-sides no-model control at the same prices."""
+    d = ms._side_frame(df)
+    out: Dict[str, float] = {}
+    for kind in ("med", "best"):
+        col = f"dec_{kind}"
+        if col in d and d[col].notna().any():
+            r = ms.clustered_mean(d["win"] * d[col] - 1.0, d["date"])
+            out[f"roi_{kind}"], out[f"roi_{kind}_se"] = r["mean"], r["se"]
+            out[f"roi_{kind}_lo"], out[f"roi_{kind}_hi"] = r["mean"] - 1.96 * r["se"], r["mean"] + 1.96 * r["se"]
+    ctl = ms.line_shop_control(df)
+    for k in ("roi_med", "roi_best", "shopping_worth"):
+        if k in ctl:
+            out[f"ctl_{k}"] = ctl[k]
+    return out
+
+
+def evaluate_cell(sub: pd.DataFrame, n_all: int) -> Dict[str, object]:
+    """Everything the protocol asks for on one (label, market, gate) subset."""
+    n = len(sub)
+    out: Dict[str, object] = {"n": int(n), "coverage": float(n / n_all) if n_all else float("nan"),
+                              "dates": int(sub["date"].nunique()) if n else 0}
+    if n < 10:
+        out["too_small"] = True
+        return out
+    ll = ms.paired_logloss(sub)
+    out.update({"gain": ll["mean"], "gain_se": ll["se"], "gain_z": ll["z"], "gain_lo": ll["mean"] - 1.96 * ll["se"],
+                "gain_hi": ll["mean"] + 1.96 * ll["se"], "p_one_sided": normal_sf(ll["z"]),
+                "ll_model": ll["ll_model"], "ll_market": ll["ll_market"], "mde80": mde(ll["se"]),
+                "n_for_sesoi": n_needed(n, ll["se"], SESOI)})
+    try:
+        b = blend_c_offset(sub)
+        out.update({"c": b["c"], "c_se": b["se_c"], "c_z": b["z_c"]})
+    except Exception:   # noqa: BLE001 - a degenerate subset must not kill the report
+        out.update({"c": float("nan"), "c_se": float("nan"), "c_z": float("nan")})
+    out.update(model_roi(sub))
+    if "roi_med_se" in out:
+        out["roi_mde80"] = mde(out["roi_med_se"])
+    # edge-bucket monotonicity inside the subset, buckets = subset edge terciles (fixed cut points would leave empty bins)
+    e = (sub["p_model"] - sub["p_mkt"]).abs()
+    cuts = sorted(set(float(x) for x in e.quantile([1 / 3, 2 / 3]).to_numpy()))
+    edges = [0.0] + [c for c in cuts if c > 0] + [1.0]
+    if len(edges) >= 4 and n >= 90:
+        eb = ms.edge_buckets(sub, edges)
+        out["mono_gap_rho"] = eb["monotonic"].get("gap_spearman", float("nan"))
+        out["mono_roi_rho"] = eb["monotonic"].get("roi_med_spearman", float("nan"))
+        out["buckets"] = [{k: (float(v) if not isinstance(v, str) else v) for k, v in r.items()}
+                          for r in eb["table"].to_dict("records")]
+    return out
+
+
+def cell_diffs(sub: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
+    """(dates, d_i = ll_market - ll_model) for the sign-flip family."""
+    d = ms._ll(sub["p_mkt"], sub["y"]) - ms._ll(sub["p_model"], sub["y"])
+    return np.asarray(sub["date"]).astype(str), np.asarray(d, dtype=float)
+
+
+# ---------------------------------------------------------------------------------------------------- multiplicity
+def holm(pvals: Dict[object, float]) -> Dict[object, float]:
+    """Holm step-down adjusted p-values."""
+    items = sorted(((p, k) for k, p in pvals.items() if np.isfinite(p)), key=lambda t: t[0])
+    m = len(items)
+    adj: Dict[object, float] = {k: float("nan") for k in pvals}
+    run = 0.0
+    for i, (p, k) in enumerate(items):
+        run = max(run, min(1.0, (m - i) * p))
+        adj[k] = run
+    return adj
+
+
+def maxt_signflip(cells: Dict[object, Tuple[np.ndarray, np.ndarray]], B: int = 4000, seed: int = 20261105
+                  ) -> Dict[object, Dict[str, float]]:
+    """Max-statistic sign-flip over the whole family. One random +-1 per game DAY is shared by every cell (so cells that overlap in
+    games stay dependent); each cell's date-clustered z is recomputed on the flipped data; the adjusted p-value of a cell is the share
+    of flips whose MAXIMUM z over all cells reaches its observed z. Null: paired differences are symmetric about 0 within a day."""
+    days = sorted({str(x) for dates, _ in cells.values() for x in dates})
+    pos = {d: i for i, d in enumerate(days)}
+    rng = np.random.default_rng(seed)
+    eps = rng.choice(np.array([-1.0, 1.0]), size=(B, len(days)))
+    zobs: Dict[object, float] = {}
+    zflip: Dict[object, np.ndarray] = {}
+    for key, (dates, d) in cells.items():
+        n = len(d)
+        if n < 10:
+            continue
+        idx = np.array([pos[str(x)] for x in dates])
+        s = np.bincount(idx, weights=d, minlength=len(days))
+        cnt = np.bincount(idx, minlength=len(days)).astype(float)
+        present = cnt > 0
+        g = int(present.sum())
+        if g < 2:
+            continue
+        corr = g / (g - 1)
+
+        def zstat(sv: np.ndarray) -> np.ndarray:        # sv: (R, D) cluster sums
+            m = sv.sum(axis=1) / n
+            r = (sv - cnt[None, :] * m[:, None])[:, present]
+            se = np.sqrt(corr * (r ** 2).sum(axis=1)) / n
+            return np.where(se > 0, m / np.where(se > 0, se, 1.0), np.nan)
+
+        zobs[key] = float(zstat(s[None, :])[0])
+        zflip[key] = zstat(eps * s[None, :])
+    if not zflip:
+        return {}
+    mat = np.vstack(list(zflip.values()))
+    mx = np.nanmax(mat, axis=0)
+    out = {}
+    for key, z in zobs.items():
+        out[key] = {"z": z, "p_maxt": float((1 + (mx >= z).sum()) / (B + 1)),
+                    "p_single_flip": float((1 + (zflip[key] >= z).sum()) / (B + 1))}
+    return out
+
+
+# ---------------------------------------------------------------------------------------------------- the protocol
+def split_by_season(events: Dict[str, pd.DataFrame], dev_seasons: Iterable[int], held_seasons: Iterable[int]
+                    ) -> Tuple[Dict[str, pd.DataFrame], Dict[str, pd.DataFrame]]:
+    dev_s, held_s = set(dev_seasons), set(held_seasons)
+    if dev_s & held_s or (dev_s and held_s and max(dev_s) >= min(held_s)):
+        raise ValueError("dev seasons must all precede held-out seasons")
+    dev = {k: v[v["season"].isin(dev_s)].reset_index(drop=True) for k, v in events.items()}
+    held = {k: v[v["season"].isin(held_s)].reset_index(drop=True) for k, v in events.items()}
+    return dev, held
+
+
+def run_split(label: str, events: Dict[str, pd.DataFrame], th: Dict[str, object]) -> Dict[Tuple[str, str, str], dict]:
+    """Evaluate the ungated baseline and every applicable gate on every market of one split. Key = (label, market, gate)."""
+    res: Dict[Tuple[str, str, str], dict] = {}
+    for market, df in events.items():
+        if len(df) == 0:
+            continue
+        d = derive_conf(df).reset_index(drop=True)
+        masks = gate_masks(d, th, market)
+        res[(label, market, "NONE")] = dict(evaluate_cell(d, len(d)), diffs=cell_diffs(d))
+        for g in GATES:
+            m = masks[g]
+            if m is None:
+                res[(label, market, g)] = {"n": 0, "not_applicable": True}
+                continue
+            sub = d[m.fillna(False).to_numpy()]
+            res[(label, market, g)] = dict(evaluate_cell(sub, len(d)), diffs=cell_diffs(sub))
+    return res
+
+
+def tried(res: Dict[Tuple[str, str, str], dict]) -> List[Tuple[str, str, str]]:
+    return [k for k, v in res.items() if k[2] != "NONE" and not v.get("not_applicable")]
+
+
+def screen_dev(dev_res: Dict[Tuple[str, str, str], dict]) -> List[Tuple[str, str, str]]:
+    """Pre-registered advancement rule."""
+    out = []
+    for k in tried(dev_res):
+        v = dev_res[k]
+        if v.get("n", 0) >= MIN_N_SCREEN and v.get("gain", -1) > 0 and v.get("c", -1) > 0:
+            out.append(k)
+    return out
+
+
+def confirm(held_res: Dict[Tuple[str, str, str], dict], survivors: Sequence[Tuple[str, str, str]], B: int = 4000) -> Dict[str, object]:
+    """Held-out verdict objects: Holm over the survivors, max-statistic sign-flip over every gate tried, per-cell pass flags."""
+    fam = tried(held_res)
+    p_hold = holm({k: held_res[k].get("p_one_sided", float("nan")) for k in survivors})
+    mt = maxt_signflip({k: held_res[k]["diffs"] for k in fam if "diffs" in held_res[k]}, B=B)
+    rows = {}
+    for k in fam:
+        v = held_res[k]
+        r = {"survivor": k in survivors, "p_holm_confirm": p_hold.get(k, float("nan")),
+             "p_maxt_all": mt.get(k, {}).get("p_maxt", float("nan"))}
+        r["confirmed"] = bool(r["survivor"] and r["p_holm_confirm"] < 0.05 and v.get("c_z", -9) > Z_ONE_SIDED_05
+                              and v.get("roi_med", -1) > 0)
+        r["strict"] = bool(r["p_maxt_all"] < 0.05)
+        rows[k] = r
+    return {"n_family": len(fam), "n_survivors": len(survivors), "cells": rows,
+            "any_confirmed": any(r["confirmed"] for r in rows.values()), "any_strict": any(r["strict"] for r in rows.values())}
+
+
+def verdict(conf: Dict[str, object], held_res: Dict[Tuple[str, str, str], dict]) -> str:
+    """YES = a pre-registered survivor is confirmed on held-out (Holm p < .05, blend c z > 1.645, ROI at close > 0).
+    NO = nothing confirmed AND every tried gate's 95% CI upper bound is below SESOI (we can reject a break-even-sized effect).
+    INCONCLUSIVE = nothing confirmed but some tried gate cannot rule a break-even-sized effect out."""
+    if conf["any_confirmed"]:
+        return "YES"
+    for k in tried(held_res):
+        hi = held_res[k].get("gain_hi")
+        if hi is None or not np.isfinite(hi) or hi >= SESOI:
+            return "INCONCLUSIVE"
+    return "NO"
+
+
+# ---------------------------------------------------------------------------------------------------- rendering
+def _f(x, spec="+.4f"):
+    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else format(x, spec)
+
+
+def render_table(label: str, res: Dict[Tuple[str, str, str], dict], conf: Optional[Dict[str, object]] = None) -> str:
+    cols = ["market", "gate", "n", "cover", "LL gain", "95% CI", "z", "MDE80", "c (z)", "ROI close [95% CI]",
+            "ROI best", "ctl best", "gap rho"]
+    if conf:
+        cols += ["p maxT", "p Holm"]
+    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
+    for (s, market, gate), v in res.items():
+        if s != label:
+            continue
+        if v.get("not_applicable"):
+            out.append(f"| {market} | {gate} | - | not applicable / degenerate |" + " |" * (len(cols) - 4))
+            continue
+        row = [market, gate, str(v["n"]), _f(v.get("coverage"), ".0%"), _f(v.get("gain")),
+               f"[{_f(v.get('gain_lo'))}, {_f(v.get('gain_hi'))}]", _f(v.get("gain_z"), "+.2f"), _f(v.get("mde80"), ".4f"),
+               f"{_f(v.get('c'), '+.2f')} ({_f(v.get('c_z'), '+.1f')})",
+               f"{_f(v.get('roi_med'), '+.1%')} [{_f(v.get('roi_med_lo'), '+.1%')}, {_f(v.get('roi_med_hi'), '+.1%')}]",
+               _f(v.get("roi_best"), "+.1%"), _f(v.get("ctl_roi_best"), "+.1%"), _f(v.get("mono_gap_rho"), "+.2f")]
+        if conf:
+            c = conf["cells"].get((s, market, gate))
+            row += [_f(c["p_maxt_all"], ".3f") if c else "-", _f(c["p_holm_confirm"], ".3f") if c and c["survivor"] else "-"]
+        out.append("| " + " | ".join(row) + " |")
+    return "\n".join(out)
```

#### nba/game/evaluate.py (+29/-2)

```diff
diff --git a/nba/game/evaluate.py b/nba/game/evaluate.py
index 8802ac2..464589e 100644
--- a/nba/game/evaluate.py
+++ b/nba/game/evaluate.py
@@ -21,2 +21,4 @@ from nba.game.model import DistributionalGameEngine
 
+W_KALMAN = 0.55   # mirrors the 0.55 / 0.45 blend in DistributionalGameEngine.compute_means (pinned by a test)
+
 log = logging.getLogger("nba.game.evaluate")
@@ -42,2 +44,12 @@ class EvaluationRecord:
     pred_over: Optional[float] = None
+    # confidence inputs for mlb_core.eval.gating (pre-game state only; additive, nothing in serving reads them)
+    kal_margin: Optional[float] = None       # Kalman-only expected margin
+    kal_total: Optional[float] = None
+    feat_margin: Optional[float] = None      # feature-side margin implied by the blend: (mu - W_KALMAN * kal) / (1 - W_KALMAN)
+    feat_total: Optional[float] = None
+    kal_std_margin: Optional[float] = None   # Kalman parameter-uncertainty sd
+    kal_std_total: Optional[float] = None
+    sd_margin: Optional[float] = None        # engine outcome sd (Student-t scale converted)
+    sd_total: Optional[float] = None
+    n_prior_min: Optional[int] = None        # min over the two teams of games already played this season
 
@@ -113,5 +125,6 @@ def evaluate_walk_forward(
     feature_store = FeatureStore()
-    engine = DistributionalGameEngine()
+    nba_engine = DistributionalGameEngine()
 
     records: List[EvaluationRecord] = []
+    season_games: Dict[Tuple[int, str], int] = {}   # (season_year, team) -> games already played this season
 
@@ -126,2 +139,4 @@ def evaluate_walk_forward(
             feature_store.add_games([h, a])
+            for t in (h, a):
+                season_games[(t.season_year, t.team)] = season_games.get((t.season_year, t.team), 0) + 1
             continue
@@ -143,3 +158,3 @@ def evaluate_walk_forward(
 
-        priced = engine.price_full_game(
+        priced = nba_engine.price_full_game(
             f"nba:{h.game_date}:{a.team}@{h.team}",
@@ -190,2 +205,12 @@ def evaluate_walk_forward(
             pred_over=pred_over,
+            kal_margin=float(k_pred.exp_margin),
+            kal_total=float(k_pred.exp_total),
+            feat_margin=float((priced.mu_margin - W_KALMAN * k_pred.exp_margin) / (1.0 - W_KALMAN)),
+            feat_total=float((priced.mu_total - W_KALMAN * k_pred.exp_total) / (1.0 - W_KALMAN)),
+            kal_std_margin=float(k_pred.std_margin),
+            kal_std_total=float(k_pred.std_total),
+            sd_margin=float(priced.sd_margin),
+            sd_total=float(priced.sd_total),
+            n_prior_min=int(min(season_games.get((h.season_year, h.team), 0),
+                                season_games.get((a.season_year, a.team), 0))),
         )
@@ -198,2 +223,4 @@ def evaluate_walk_forward(
         feature_store.add_games([h, a])
+        for t in (h, a):
+            season_games[(t.season_year, t.team)] = season_games.get((t.season_year, t.team), 0) + 1
 
```

#### nba/game/gated_eval.py (+54/-0)

```diff
diff --git a/nba/game/gated_eval.py b/nba/game/gated_eval.py
new file mode 100644
index 0000000..a7e5384
--- /dev/null
+++ b/nba/game/gated_eval.py
@@ -0,0 +1,54 @@
+"""NBA adapter for the confidence-gated evaluation (shared machinery: mlb_core.eval.gating / gated_run).
+
+Reads the per-game replay records written by `python -m nba.game.market_eval --records-pkl`, turns them into event frames with
+`nba.game.market_eval.to_events`, and runs the pre-registered two-stage protocol for the NBA alone.
+
+    GCS_BUCKET=<bucket> python -m nba.game.market_eval --local-dir <quotes dir> --records-pkl nba_rec.pkl
+    python -m nba.game.gated_eval dev  --records nba_rec.pkl --out-dir docs/analysis/nba_confidence_gated_eval_2026-11-05
+    python -m nba.game.gated_eval held --records nba_rec.pkl --out-dir docs/analysis/nba_confidence_gated_eval_2026-11-05
+
+Splits (fixed before any outcome was scored; season = start year): dev 2021-22 .. 2023-24, held-out 2024-25 and 2025-26. PHASE = both teams
+have played at least 20 games this season. UNVALIDATED research tool; nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import argparse
+from typing import Dict, List, Optional
+
+import pandas as pd
+
+from mlb_core.eval import gated_run
+from nba.game import market_eval as nba_market_eval
+
+NBA_DEV_SEASONS = [2021, 2022, 2023]
+NBA_HELD_SEASONS = [2024, 2025]
+NBA_PHASE_MIN = 20
+
+
+def nba_events(records_pkl: str) -> Dict[str, pd.DataFrame]:
+    return nba_market_eval.to_events(pd.read_pickle(records_pkl))
+
+
+def nba_source(records_pkl: str) -> gated_run.GatedSource:
+    return gated_run.GatedSource(label="nba", events_fn=lambda: nba_events(records_pkl), records_path=records_pkl,
+                                 dev_seasons=NBA_DEV_SEASONS, held_seasons=NBA_HELD_SEASONS, phase_min=NBA_PHASE_MIN)
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("stage", choices=["dev", "held"])
+    ap.add_argument("--records", required=True)
+    ap.add_argument("--out-dir", required=True)
+    ap.add_argument("--allow-rescore", action="store_true")
+    ap.add_argument("--B", type=int, default=4000)
+    a = ap.parse_args(argv)
+    nba_src = nba_source(a.records)
+    if a.stage == "dev":
+        gated_run.run_dev(nba_src, a.out_dir)
+    else:
+        gated_run.run_held(nba_src, a.out_dir, a.allow_rescore, a.B)
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nba/game/leak_check.py (+73/-0)

```diff
diff --git a/nba/game/leak_check.py b/nba/game/leak_check.py
new file mode 100644
index 0000000..b4b5448
--- /dev/null
+++ b/nba/game/leak_check.py
@@ -0,0 +1,73 @@
+"""Garble test for the NBA game replay (build_team_game_stats_from_raw -> evaluate_walk_forward): scramble every box-score statistic
+of the games on / after a cut-off day (team box AND the player box that backfills rebounds / turnovers) and require the engine's
+predictions for every game on / before that day to be identical. See mlb_core.eval.garble.
+
+    GCS_BUCKET=<bucket> python -m nba.game.leak_check --cutoffs 2024-12-01,2026-01-15
+
+Nothing in serving reads this.
+"""
+from __future__ import annotations
+
+import argparse
+import json
+from typing import Dict, Iterable, List, Optional
+
+import pandas as pd
+
+from mlb_core.eval import garble as gb
+from nba.game.evaluate import evaluate_walk_forward
+from nba.game.features import build_team_game_stats_from_raw
+
+ID_COLS = {"game_id", "team_abbr", "opp_abbr", "date", "season_year", "season_type", "is_home", "player_id", "player_name",
+           "person_id", "team_id", "opp_id", "team_name", "tricode"}
+PRED_COLS = ("pred_margin", "pred_total", "pred_p_home_ml", "kal_margin", "kal_total", "feat_margin", "feat_total",
+             "kal_std_margin", "kal_std_total", "sd_margin", "sd_total", "n_prior_min")
+
+
+def predictions(raw: pd.DataFrame, players: Optional[pd.DataFrame], warmup_games: int = 50) -> pd.DataFrame:
+    games = build_team_game_stats_from_raw(raw, df_player_boxscores=players)
+    rep = evaluate_walk_forward(games, warmup_games=warmup_games)
+    return pd.DataFrame([{"game_id": r.game_id, "date": r.game_date[:10], **{c: getattr(r, c) for c in PRED_COLS}}
+                         for r in rep.records])
+
+
+def _stat_cols(df: pd.DataFrame) -> List[str]:
+    return [c for c in df.columns if c not in ID_COLS and (pd.api.types.is_numeric_dtype(df[c]) or c == "played")]
+
+
+def garble_inputs(raw: pd.DataFrame, players: Optional[pd.DataFrame], cutoff: str, seed: int = 0):
+    games = build_team_game_stats_from_raw(raw, df_player_boxscores=players)
+    gids = {g.game_id for g in games if g.game_date[:10] >= cutoff}
+    r2 = gb.garble_columns(raw, _stat_cols(raw), raw["game_id"].astype(str).isin(gids).to_numpy(), seed)
+    p2 = None
+    if players is not None and len(players):
+        p2 = gb.garble_columns(players, _stat_cols(players), players["game_id"].astype(str).isin(gids).to_numpy(), seed)
+    return r2, p2
+
+
+def run_check(raw: pd.DataFrame, players: Optional[pd.DataFrame], cutoffs: Iterable[str], seed: int = 0,
+              warmup_games: int = 50) -> Dict[str, dict]:
+    base = predictions(raw, players, warmup_games)
+    out: Dict[str, dict] = {}
+    for t in cutoffs:
+        r2, p2 = garble_inputs(raw, players, t, seed)
+        got = predictions(r2, p2, warmup_games)
+        before = gb.prediction_diff(base, got, "game_id", PRED_COLS, "date", t)
+        after = gb.prediction_diff(base, got, "game_id", PRED_COLS, "date", t, after=True)
+        out[t] = gb.summarize(before, after, int((base["date"].astype(str) <= t).sum()))
+    return out
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("--cutoffs", required=True, help="comma-separated YYYY-MM-DD days")
+    ap.add_argument("--seed", type=int, default=0)
+    a = ap.parse_args(argv)
+    from nba.game.run_daily import load_historical_boxscores, load_player_boxscores
+    res = run_check(load_historical_boxscores(), load_player_boxscores(), a.cutoffs.split(","), a.seed)
+    print(json.dumps(res, indent=1))
+    return 1 if any(v["leak"] or not v["power_ok"] for v in res.values()) else 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nba/game/market_eval.py (+61/-10)

```diff
diff --git a/nba/game/market_eval.py b/nba/game/market_eval.py
index 98933c5..068bfee 100644
--- a/nba/game/market_eval.py
+++ b/nba/game/market_eval.py
@@ -31,3 +31,3 @@ from mlb_core.eval import market_scoring as ms
 from nba.game.evaluate import evaluate_walk_forward
-from nba.game.features import build_team_game_stats_from_raw
+from nba.game.features import build_team_game_stats_from_raw, sb_team_code
 from nba.game.run_daily import load_historical_boxscores, load_player_boxscores
@@ -126,5 +126,34 @@ def _find(mkt: Dict[Tuple[str, str, str], dict], home: str, away: str, day: str)
 
+def dropped_history_flags(raw: pd.DataFrame, kept_game_ids, window: int = 10) -> Dict[Tuple[str, str], bool]:
+    """Data-quality flag per (team, ET day): True when any of the team's previous `window` raw (non-preseason) box games was
+    DROPPED by build_team_game_stats_from_raw (nan_stats / not-two-rows / unknown team), i.e. the engine's rolling state for
+    that team has a hole. Uses only games strictly before the day, so it is pre-game information."""
+    if raw is None or raw.empty:
+        return {}
+    df = raw
+    if "season_type" in df.columns:
+        df = df[~df["season_type"].astype(str).str.lower().eq("preseason")]
+    kept = set(map(str, kept_game_ids))
+    out: Dict[Tuple[str, str], bool] = {}
+    per_team: Dict[str, List[Tuple[str, bool]]] = {}
+    for r in df[["game_id", "team_abbr", "date"]].itertuples(index=False):
+        t = sb_team_code(r.team_abbr)
+        if t:
+            per_team.setdefault(t, []).append((str(r.date)[:10], str(r.game_id) in kept))
+    import bisect
+    for t, lst in per_team.items():
+        lst.sort()
+        days = [d for d, _ in lst]
+        bad = np.cumsum([0 if k else 1 for _, k in lst])
+        for d in sorted(set(days)):
+            i = bisect.bisect_left(days, d)               # games strictly before day d
+            lo = max(0, i - window)
+            out[(t, d)] = bool(i > lo and (bad[i - 1] - (bad[lo - 1] if lo > 0 else 0)) > 0)
+    return out
+
+
 def replay(local_dir: Optional[str] = None) -> pd.DataFrame:
-    games = build_team_game_stats_from_raw(load_historical_boxscores(),
-                                           df_player_boxscores=load_player_boxscores())
+    raw = load_historical_boxscores()
+    games = build_team_game_stats_from_raw(raw, df_player_boxscores=load_player_boxscores())
+    dq = dropped_history_flags(raw, {g.game_id for g in games})
     days = sorted({g.game_date[:10] for g in games})
@@ -134,2 +163,3 @@ def replay(local_dir: Optional[str] = None) -> pd.DataFrame:
     ids = {}
+    away_of = {}
     for g in games:
@@ -137,4 +167,6 @@ def replay(local_dir: Optional[str] = None) -> pd.DataFrame:
             ids[g.game_id] = g
+        else:
+            away_of[g.game_id] = g
     for gid, h in ids.items():
-        a = next((x for x in games if x.game_id == gid and not x.is_home), None)
+        a = away_of.get(gid)
         m = _find(mkt, h.team, a.team, h.game_date[:10]) if a else None
@@ -154,3 +186,8 @@ def replay(local_dir: Optional[str] = None) -> pd.DataFrame:
                      "mu_margin": r.pred_margin, "mu_total": r.pred_total, "margin": r.actual_margin,
-                     "total": r.actual_total, "ml": m.get("ml"), "spread": m.get("spread"), "total_m": m.get("total")})
+                     "total": r.actual_total, "ml": m.get("ml"), "spread": m.get("spread"), "total_m": m.get("total"),
+                     "kal_margin": r.kal_margin, "kal_total": r.kal_total, "feat_margin": r.feat_margin,
+                     "feat_total": r.feat_total, "kal_std_margin": r.kal_std_margin, "kal_std_total": r.kal_std_total,
+                     "sd_margin": r.sd_margin, "sd_total": r.sd_total, "n_prior_min": r.n_prior_min,
+                     "dq_bad": bool(dq.get((r.home_team, r.game_date[:10]), False)
+                                    or dq.get((r.away_team, r.game_date[:10]), False))})
     return pd.DataFrame(rows)
@@ -161,3 +198,3 @@ def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
 
-    def build(name, mk_col, p_col, y_fn, push_fn):
+    def build(name, mk_col, p_col, y_fn, push_fn, kind):
         rows = []
@@ -168,3 +205,13 @@ def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
                 continue
+            sp = r.spread if isinstance(r.spread, dict) else None
+            if kind == "margin":
+                conf = {"c_kal": r.kal_margin, "c_feat": r.feat_margin, "c_mu": r.mu_margin,
+                        "c_line": (-sp["line"]) if sp else np.nan, "c_sd": r.kal_std_margin}
+            else:
+                conf = {"c_kal": r.kal_total, "c_feat": r.feat_total, "c_mu": r.mu_total, "c_line": m["line"],
+                        "c_sd": r.kal_std_total}
+            d0 = str(r.date)
             rows.append({"date": r.date, "p_model": float(p), "p_mkt": m["p"], "y": int(y_fn(r, m)),
+                         "game_id": r.game_id, "season": int(d0[:4]) if d0[5:7] >= "08" else int(d0[:4]) - 1,
+                         **conf, "c_phase": r.n_prior_min, "c_dq": float(bool(r.dq_bad)),
                          "dec_a_med": m["dec_a_med"], "dec_b_med": m["dec_b_med"], "dec_a_best": m["dec_a_best"],
@@ -173,6 +220,6 @@ def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
 
-    build("moneyline (home wins)", "ml", "p_home_ml", lambda r, m: r.margin > 0, lambda r, m: r.margin == 0)
+    build("moneyline (home wins)", "ml", "p_home_ml", lambda r, m: r.margin > 0, lambda r, m: r.margin == 0, "margin")
     build("spread (home covers)", "spread", "p_home_cover", lambda r, m: r.margin + m["line"] > 0,
-          lambda r, m: r.margin + m["line"] == 0)
-    build("total (over)", "total_m", "p_over", lambda r, m: r.total > m["line"], lambda r, m: r.total == m["line"])
+          lambda r, m: r.margin + m["line"] == 0, "margin")
+    build("total (over)", "total_m", "p_over", lambda r, m: r.total > m["line"], lambda r, m: r.total == m["line"], "total")
     return out
@@ -194,5 +241,9 @@ def main(argv: Optional[List[str]] = None) -> int:
     ap.add_argument("--local-dir", default=None, help="local copy of Odds/bettingpros_nba_games (moneyline/ spread/ total/)")
+    ap.add_argument("--records-pkl", default=None, help="write the per-game replay records (pickle: has dict columns)")
     args = ap.parse_args(argv)
     logging.basicConfig(level=logging.INFO, format="%(message)s")
-    text = report(replay(args.local_dir))
+    rec = replay(args.local_dir)
+    if args.records_pkl:
+        rec.to_pickle(args.records_pkl)
+    text = report(rec)
     print(text)
```

#### tests/test_gating_core.py (+170/-0)

```diff
diff --git a/tests/test_gating_core.py b/tests/test_gating_core.py
new file mode 100644
index 0000000..ac22f5c
--- /dev/null
+++ b/tests/test_gating_core.py
@@ -0,0 +1,170 @@
+"""Shared gated-evaluation machinery (mlb_core/eval/gating.py, gated_run.py, garble.py), offline and sport-free: planted signal / null
+behaviour, family-wise error, pre-registration guards, the two-stage driver and the garble primitives."""
+from __future__ import annotations
+
+import json
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.eval import garble as gb
+from mlb_core.eval import gated_run as gr
+from mlb_core.eval import gating as G
+
+PHASE_MIN = 6
+
+
+def _events(n=4000, days=200, informative_when_confident=False, seed=0, season=2021):
+    """Spread-like events. The market is exact, or the model knows the truth only when it deviates a lot from the market."""
+    rng = np.random.default_rng(seed)
+    p_mkt = np.clip(rng.normal(0.5, 0.08, n), 0.2, 0.8)
+    e = rng.normal(0, 0.06, n)
+    p_model = np.clip(p_mkt + e, 0.02, 0.98)
+    p_true = np.where(np.abs(e) > 0.05, p_model, p_mkt) if informative_when_confident else p_mkt
+    y = (rng.random(n) < p_true).astype(int)
+    kal = rng.normal(0, 3, n)
+    return pd.DataFrame({
+        "date": [f"{season}-{1 + (i % days) // 28:02d}-{1 + (i % days) % 28:02d}" for i in range(n)], "p_model": p_model,
+        "p_mkt": p_mkt, "y": y, "season": season, "dec_a_med": 1.909, "dec_b_med": 1.909, "dec_a_best": 1.909,
+        "dec_b_best": 1.909, "c_kal": kal, "c_feat": kal + rng.normal(0, 3, n), "c_mu": kal, "c_line": 0.0,
+        "c_sd": rng.uniform(3, 6, n), "c_phase": rng.integers(1, 18, n), "c_dq": 0.0})
+
+
+def test_planted_signal_is_found_by_the_edge_gate_and_survives_the_family_correction():
+    ev = {"spread": _events(informative_when_confident=True, seed=1)}
+    th = G.freeze_thresholds("x", ev, PHASE_MIN)
+    res = G.run_split("x", ev, th)
+    edge, none = res[("x", "spread", "EDGE")], res[("x", "spread", "NONE")]
+    assert edge["gain"] > 0 and edge["gain_z"] > 2.5 and edge["c"] > 0 and edge["c_z"] > 2.5
+    assert edge["gain"] > none["gain"]                       # the gate rescues a signal the ungated book hides
+    conf = G.confirm(res, G.screen_dev(res), B=500)
+    assert conf["cells"][("x", "spread", "EDGE")]["p_maxt_all"] < 0.05 and conf["any_strict"]
+
+
+def test_market_exact_world_has_no_gate_that_wins():
+    ev = {"spread": _events(seed=2)}
+    res = G.run_split("x", ev, G.freeze_thresholds("x", ev, PHASE_MIN))
+    conf = G.confirm(res, G.screen_dev(res), B=500)
+    assert not conf["any_strict"] and not conf["any_confirmed"]
+    assert all(res[k]["gain"] < 0 for k in G.tried(res) if res[k].get("gain") is not None and res[k]["n"] > 500)
+    assert G.verdict(conf, res) in ("NO", "INCONCLUSIVE")
+
+
+def test_family_wise_error_under_the_null_is_controlled():
+    hits = 0
+    for s in range(30):
+        ev = {"spread": _events(n=900, days=90, seed=100 + s)}
+        res = G.run_split("x", ev, G.freeze_thresholds("x", ev, PHASE_MIN))
+        hits += G.confirm(res, [], B=300)["any_strict"]
+    assert hits <= 5            # nominal 5% of 30 = 1.5; allow Monte-Carlo slack
+
+
+def test_thresholds_never_read_outcomes():
+    ev = {"spread": _events(seed=3)}
+    th1 = G.freeze_thresholds("x", ev, PHASE_MIN)
+    assert G.freeze_thresholds("x", {"spread": ev["spread"].assign(y=1 - ev["spread"]["y"])}, PHASE_MIN) == th1
+    assert G.freeze_thresholds("x", {"spread": ev["spread"].drop(columns=["y"])}, PHASE_MIN) == th1
+
+
+def test_gate_masks_and_degenerate_dq_gate():
+    ev = {"m": _events(seed=4)}
+    th = G.freeze_thresholds("x", ev, PHASE_MIN)
+    mk = G.gate_masks(ev["m"], th, "m")
+    cov = {k: float(v.mean()) for k, v in mk.items() if v is not None}
+    assert abs(cov["EDGE"] - 0.25) < 0.02 and abs(cov["SD"] - 1 / 3) < 0.02
+    assert mk["DQ"] is None                                  # c_dq all 0 -> removes no games -> degenerate, not tried
+    assert (G.derive_conf(ev["m"])["agree"].dropna().isin([0.0, 1.0])).all()
+    nf = {"t": ev["m"].assign(c_feat=np.nan)}                # a single-variant market: AGREE is not applicable
+    assert G.gate_masks(nf["t"], G.freeze_thresholds("x", nf, PHASE_MIN), "t")["AGREE"] is None
+
+
+def test_holm_mde_and_blend_offset():
+    adj = G.holm({"a": 0.01, "b": 0.04, "c": 0.03})
+    assert adj["a"] == pytest.approx(0.03) and adj["c"] == pytest.approx(0.06) and adj["b"] == pytest.approx(0.06)
+    assert G.mde(0.01) == pytest.approx(0.02485, abs=1e-4)
+    assert G.n_needed(1000, 0.01, 0.01) == pytest.approx(1000 * (0.02485 / 0.01) ** 2, rel=5e-3)
+    rng = np.random.default_rng(5)
+    n = 20000
+    pm = np.clip(rng.normal(0.5, 0.1, n), 0.1, 0.9)
+    pq = np.clip(pm + rng.normal(0, 0.05, n), 0.05, 0.95)
+    y = (rng.random(n) < pq).astype(int)                     # the model IS the truth -> c = 1
+    out = G.blend_c_offset(pd.DataFrame({"p_model": pq, "p_mkt": pm, "y": y, "date": rng.integers(0, 300, n).astype(str)}))
+    assert 0.8 < out["c"] < 1.2 and out["z_c"] > 5
+
+
+def test_split_must_be_chronological():
+    ev = {"m": _events(seed=6)}
+    with pytest.raises(ValueError):
+        G.split_by_season(ev, [2022, 2023], [2023, 2024])
+    with pytest.raises(ValueError):
+        G.split_by_season(ev, [2024], [2021])
+
+
+# ---------------------------------------------------------------------------------------------------- driver
+def _source(tmp_path, label="x"):
+    rec = tmp_path / "records.csv"
+    rec.write_text("placeholder records file\n")
+    frames = [_events(n=900, days=90, seed=10 + s, season=2021 + s) for s in range(5)]
+    ev = {"m": pd.concat(frames, ignore_index=True)}
+    return gr.GatedSource(label=label, events_fn=lambda: ev, records_path=str(rec), dev_seasons=[2021, 2022, 2023],
+                          held_seasons=[2024, 2025], phase_min=PHASE_MIN)
+
+
+def test_two_stage_driver_freezes_then_scores_once(tmp_path):
+    src, out = _source(tmp_path), str(tmp_path / "o")
+    fz = gr.run_dev(src, out)
+    assert fz["spec_version"] == G.SPEC_VERSION and fz["dev_cells_tried"] > 0
+    assert json.load(open(f"{out}/frozen.json"))["frozen_sha"] == fz["frozen_sha"]
+    res = gr.run_held(src, out, B=200)
+    assert res["verdict"] in ("YES", "NO", "INCONCLUSIVE")
+    with pytest.raises(SystemExit):                          # a second look at held-out is refused
+        gr.run_held(src, out, B=200)
+    gr.run_held(src, out, allow_rescore=True, B=200)
+    assert "RE-SCORED" in open(f"{out}/held_report.md").read()
+    fz2 = json.load(open(f"{out}/frozen.json"))
+    fz2["survivors"] = ["x|m|EDGE"]                                  # tampering after the freeze is refused
+    json.dump(fz2, open(f"{out}/frozen.json", "w"))
+    with pytest.raises(SystemExit):
+        gr.run_held(src, out, allow_rescore=True, B=200)
+
+
+def test_held_refuses_without_a_freeze_or_with_other_records(tmp_path):
+    src = _source(tmp_path)
+    with pytest.raises(SystemExit):
+        gr.run_held(src, str(tmp_path / "none"))
+    out = str(tmp_path / "o")
+    gr.run_dev(src, out)
+    open(src.records_path, "w").write("a different records file\n")
+    with pytest.raises(SystemExit):
+        gr.run_held(src, out)
+
+
+def test_core_modules_do_not_import_a_sport_package():
+    import importlib
+    import sys
+    for mod in ("mlb_core.eval.gating", "mlb_core.eval.gated_run", "mlb_core.eval.garble"):
+        importlib.import_module(mod)
+    for name in ("nfl", "nba", "nhl"):
+        src = open(sys.modules["mlb_core.eval.gating"].__file__).read() + open(sys.modules["mlb_core.eval.gated_run"].__file__).read() \
+            + open(sys.modules["mlb_core.eval.garble"].__file__).read()
+        assert f"import {name}" not in src and f"from {name}" not in src and f"from {name}." not in src
+
+
+# ---------------------------------------------------------------------------------------------------- garble primitives
+def test_garble_primitives():
+    df = pd.DataFrame({"a": np.arange(10.0), "k": list("abcdefghij")})
+    g = gb.garble_columns(df, ["a"], [False] * 4 + [True] * 6, seed=1)
+    assert g["a"].iloc[:4].tolist() == [0, 1, 2, 3] and sorted(g["a"].iloc[4:]) == [4, 5, 6, 7, 8, 9]
+    assert g["a"].iloc[4:].tolist() != [4, 5, 6, 7, 8, 9] and g["k"].tolist() == df["k"].tolist()
+    nn = pd.DataFrame({"a": [1.0, np.nan, 3.0, 4.0, np.nan, 6.0]})
+    gn = gb.garble_columns(nn, ["a"], [True] * 6, seed=2)
+    assert gn["a"].isna().tolist() == nn["a"].isna().tolist()          # missing stays missing: no game is dropped by the garble
+    a = pd.DataFrame({"id": [1, 2, 3], "d": ["2024-01-01", "2024-01-02", "2024-01-03"], "x": [1.0, np.nan, 3.0]})
+    b = a.assign(x=[1.0, np.nan, 9.0])
+    assert len(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02")) == 0       # NaN == NaN, change is after the cut-off
+    assert len(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02", after=True)) == 1
+    only_a = a.iloc[:2]                                                              # a game missing from one run is a difference
+    assert len(gb.prediction_diff(a, only_a, "id", ["x"], "d", "2024-01-03")) == 1
+    s = gb.summarize(gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02"), gb.prediction_diff(a, b, "id", ["x"], "d", "2024-01-02", after=True), 2)
+    assert s["leak"] is False and s["power_ok"] is True
```

#### tests/test_nba_gated_eval.py (+154/-0)

```diff
diff --git a/tests/test_nba_gated_eval.py b/tests/test_nba_gated_eval.py
new file mode 100644
index 0000000..0b8c72b
--- /dev/null
+++ b/tests/test_nba_gated_eval.py
@@ -0,0 +1,154 @@
+"""NBA side of the confidence-gated evaluation, offline: event confidence columns, the adapter's two-stage run, the blend-weight constant the
+agreement gate relies on, the data-quality flag, and the leakage garble test of the NBA replay (with an injected leak to prove it has power)."""
+from __future__ import annotations
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.eval import gated_run
+from nba.game import gated_eval as nba_gated_eval
+from nba.game import leak_check as nba_leak_check
+from nba.game import market_eval as nba_market_eval
+
+
+# ---------------------------------------------------------------------------------------------------- records -> events -> driver
+def _nba_records(seed=0):
+    rng = np.random.default_rng(seed)
+    rows = []
+    for season in range(2021, 2026):
+        for i in range(300):
+            d = f"{season + 1}-{1 + (i // 28) % 4:02d}-{1 + i % 28:02d}"          # Jan..Apr of the season's second year
+            mkt = float(np.round(rng.normal(0, 5) * 2) / 2)
+            mu = -mkt + rng.normal(0, 2.0)                                           # home margin; line is the home side's spread
+            tot = float(np.round(rng.normal(225, 6) * 2) / 2)
+            pm = float(np.clip(0.5 + mu * 0.025, 0.05, 0.95))
+            mk = lambda p, line=None: {"line": line, "p": p, "dec_a_med": 1.91, "dec_b_med": 1.91,   # noqa: E731
+                                       "dec_a_best": 1.95, "dec_b_best": 1.95, "n": 5}
+            kal = mu + rng.normal(0, 1.5)
+            rows.append(dict(game_id=f"{season}_{i}", date=d, home="BOS", away="NYK", p_home_ml=pm,
+                             p_home_cover=float(np.clip(0.5 + (mu + mkt) * 0.03, 0.05, 0.95)),
+                             p_over=float(np.clip(0.5 + rng.normal(0, 0.05), 0.05, 0.95)), mu_margin=mu, mu_total=tot + rng.normal(0, 3),
+                             margin=float(np.round(mu + rng.normal(0, 12))), total=float(np.round(tot + rng.normal(0, 18))),
+                             ml=mk(float(np.clip(0.5 + mkt * -0.03, 0.05, 0.95))), spread=mk(0.5, mkt), total_m=mk(0.5, tot),
+                             kal_margin=kal, kal_total=tot, feat_margin=mu + rng.normal(0, 1.5), feat_total=tot + rng.normal(0, 3),
+                             kal_std_margin=float(rng.uniform(3, 6)), kal_std_total=float(rng.uniform(3, 6)), sd_margin=12.0,
+                             sd_total=18.0, n_prior_min=int(i % 60), dq_bad=False))
+    return pd.DataFrame(rows)
+
+
+def test_nba_events_carry_the_confidence_inputs():
+    ev = nba_market_eval.to_events(_nba_records())
+    for name in ("moneyline (home wins)", "spread (home covers)", "total (over)"):
+        df = ev[name]
+        assert {"season", "c_kal", "c_feat", "c_mu", "c_line", "c_sd", "c_phase", "c_dq"} <= set(df.columns)
+        assert (df["c_dq"] == 0.0).all()
+    sp = ev["spread (home covers)"]
+    rec = _nba_records()
+    line_by_game = {g: s_["line"] for g, s_ in zip(rec["game_id"], rec["spread"])}
+    assert (sp["c_line"].to_numpy() == -sp["game_id"].map(line_by_game).to_numpy()).all()    # home margin the market implies
+    assert set(sp["season"]) == {2021, 2022, 2023, 2024, 2025}
+
+
+def test_nba_two_stage_run_freezes_then_scores_once(tmp_path):
+    rec = tmp_path / "nba.pkl"
+    _nba_records().to_pickle(rec)
+    out = str(tmp_path / "o")
+    nba_src = nba_gated_eval.nba_source(str(rec))
+    assert nba_src.label == "nba" and nba_src.phase_min == 20 and nba_src.held_seasons == [2024, 2025]
+    fz = gated_run.run_dev(nba_src, out)
+    assert fz["label"] == "nba" and fz["dev_cells_tried"] > 0
+    assert "nba|moneyline (home wins)|DQ" in fz["dev_cells_not_applicable"]        # no dropped history: degenerate, not tried
+    res = gated_run.run_held(nba_src, out, B=200)
+    assert res["verdict"] in ("YES", "NO", "INCONCLUSIVE")
+    with pytest.raises(SystemExit):
+        gated_run.run_held(nba_src, out, B=200)
+    assert nba_gated_eval.main(["held", "--records", str(rec), "--out-dir", out, "--allow-rescore", "--B", "100"]) == 0
+
+
+# ---------------------------------------------------------------------------------------------------- constants and flags
+def test_nba_blend_weight_constant_matches_the_engine():
+    """evaluate.W_KALMAN is mirrored from DistributionalGameEngine.compute_means; the feature-side margin the gates use relies on it."""
+    from dataclasses import replace
+    from nba.game import evaluate as nba_evaluate
+    from nba.game.features import FeatureStore
+    from nba.game.kalman_ratings import KalmanTeamTracker
+    from nba.game.model import DistributionalGameEngine
+    nba_kalman, nba_store, nba_engine = KalmanTeamTracker(), FeatureStore(), DistributionalGameEngine()
+    nba_k = nba_kalman.predict_game("BOS", "NYK", "2024-11-02")
+    nba_mf = nba_store.extract_matchup_features("BOS", "NYK", "2024-11-02")
+    m0 = nba_engine.compute_means(nba_k, nba_mf)[0]
+    m1 = nba_engine.compute_means(replace(nba_k, exp_margin=nba_k.exp_margin + 10.0), nba_mf)[0]
+    assert (m1 - m0) / 10.0 == pytest.approx(nba_evaluate.W_KALMAN, abs=1e-9)
+
+
+def test_dropped_history_flags_marks_only_games_after_a_hole():
+    raw = pd.DataFrame({"game_id": ["a", "a", "b", "b", "c", "c", "d", "d"], "team_abbr": ["BOS", "NYK"] * 4,
+                        "date": ["2024-11-01"] * 2 + ["2024-11-03"] * 2 + ["2024-11-05"] * 2 + ["2024-11-07"] * 2,
+                        "season_type": "regular"})
+    f = nba_market_eval.dropped_history_flags(raw, {"a", "c", "d"})            # game b was dropped
+    assert not f[("BOS", "2024-11-03")]                                        # b itself is not "before" b
+    assert f[("BOS", "2024-11-05")] and f[("NYK", "2024-11-07")]
+    assert not f[("BOS", "2024-11-01")]
+
+
+# ---------------------------------------------------------------------------------------------------- garble
+def _nba_fixture(seed=0):
+    rng = np.random.default_rng(seed)
+    teams = ["BOS", "NYK", "LAL", "DEN", "MIA", "CHI", "DAL", "SAC"]
+    rows, prows = [], []
+    gid = 0
+    for d in range(40):
+        day = (pd.Timestamp("2024-11-01") + pd.Timedelta(days=d)).date().isoformat()
+        order = rng.permutation(teams)
+        for gi in range(4):
+            gid += 1
+            hm, aw = order[2 * gi], order[2 * gi + 1]
+            for team, opp, ih in ((hm, aw, True), (aw, hm, False)):
+                row = dict(game_id=f"g{gid:04d}", team_abbr=team, opp_abbr=opp, date=day, is_home=ih, season_year=2024,
+                           season_type="regular", points=int(rng.integers(95, 125)), minutes=240,
+                           field_goals_made=int(rng.integers(35, 48)), field_goals_attempted=int(rng.integers(80, 95)),
+                           three_points_made=int(rng.integers(9, 18)), three_points_attempted=int(rng.integers(28, 42)),
+                           free_throws_attempted=int(rng.integers(15, 28)),
+                           rebounds_offensive=int(rng.integers(7, 14)), rebounds_defensive=int(rng.integers(30, 40)),
+                           turnovers=int(rng.integers(9, 18)))
+                rows.append(row)
+                prows.append(dict(game_id=row["game_id"], team_abbr=team, played=True, rebounds_offensive=row["rebounds_offensive"],
+                                  rebounds_defensive=row["rebounds_defensive"], turnovers=row["turnovers"], points=row["points"]))
+    return pd.DataFrame(rows), pd.DataFrame(prows)
+
+
+def test_nba_replay_passes_the_garble_test_and_the_test_has_power():
+    raw, players = _nba_fixture()
+    res = nba_leak_check.run_check(raw, players, ["2024-11-15", "2024-11-28"], warmup_games=12)
+    for t, v in res.items():
+        assert not v["leak"], (t, v)
+        assert v["power_ok"] and v["n_checked_before"] > 0, (t, v)
+
+
+def test_nba_garble_test_catches_an_injected_leak(monkeypatch):
+    from nba.game import model as nba_model
+    real_price = nba_model.DistributionalGameEngine.price_full_game
+    real_eval = nba_leak_check.evaluate_walk_forward
+    nba_oracle = {}
+
+    def leaky_eval(games, closing_odds=None, warmup_games=50):
+        by = {}
+        for g in games:
+            by.setdefault(g.game_id, {})["h" if g.is_home else "a"] = g
+        nba_oracle.clear()
+        for v in by.values():
+            if "h" in v and "a" in v:
+                nba_oracle[f"nba:{v['h'].game_date}:{v['a'].team}@{v['h'].team}"] = v["h"].points - v["a"].points
+        return real_eval(games, closing_odds=closing_odds, warmup_games=warmup_games)
+
+    def leaky_price(self, game_key, kalman_pred, matchup, market_odds=None):
+        pg = real_price(self, game_key, kalman_pred, matchup, market_odds)
+        pg.mu_margin += 0.2 * nba_oracle.get(game_key, 0.0)          # reads the game's own final margin
+        return pg
+
+    monkeypatch.setattr(nba_leak_check, "evaluate_walk_forward", leaky_eval)
+    monkeypatch.setattr(nba_model.DistributionalGameEngine, "price_full_game", leaky_price)
+    raw, players = _nba_fixture()
+    res = nba_leak_check.run_check(raw, players, ["2024-11-15"], warmup_games=12)
+    assert res["2024-11-15"]["leak"]
```

## PR #200: tests: make the suite order-independent and hermetic (env scrub, network block)

- URL: https://github.com/lmaynor/mlb-betting/pull/200 | State: OPEN, unmerged | Branch: `fix/main-test-failures` @ fffe2b1ed -> main @ 4499b5b3a

### PR body

## What this is

The task was to triage "~41 failed + 9 errors (5 in tests/test_nba_inseason_gamelogs.py)" on main. **I could not reproduce that count.** On a clean checkout of main (273cdf6a, then again at 4499b5b3) with the project py3.14 venv the suite is 3561 passed / 0 failed in forward order, run three times, and every test file also passes when run alone. The failures only show up under conditions the suite does not control, so this PR removes those conditions instead of patching individual tests.

## Causes found (all test-side; no production code changed)

1. **Order / env pollution, tests reaching real GCS.** `test_public_api` / `test_admin_auth` `setdefault` a fake `MLB_GCS_BUCKET` at import; other modules pop it. Which value a test saw depended on collection and run order. Reverse order: 4 failures (2x `test_tweet_drafter`, `test_nba_game_model::test_end_to_end_game_scoring`, `test_model_health_gate`), three of them a real `403` from storage.googleapis.com. Offline, the same suite took ~25 min of retry waits instead of ~3 min. Fix: autouse fixture clears `MLB_GCS_BUCKET` / `GCS_BUCKET` / `MLB_DB_URL` per test.
2. **Intra-file state sharing.** `test_model_health_gate::TestIsSupressedFailOpen` shared one process-wide `MLB_BASE_DATA` dir and wrote gate files into it, so `test_missing_gate_file_returns_false` only passed if it ran first. Each test now gets its own tmp dir (same assertions).
3. **Unstubbed 5-30 s sleep.** The two `bettingpros_live_props` runner tests slept the prod startup jitter (37 s + 31 s). The conftest fixture sets `SKIP_STARTUP_JITTER`.
4. **Live-network dependencies hidden by swallowing fetchers.** A conftest fixture now blocks every non-loopback DNS/connect and fails the test at teardown naming the host. It exposed: `GameLogs.nba_absences` pulling the live ESPN injury report in ~40 NBA / daily-projections tests (results varied with the day's real injuries); `tweet_drafter.main(picks)` calling api.beezy.fyi (`get_projections`); the malformed-bearer admin-auth test fetching Google's certs. All stubbed in tests (ESPN default = report unavailable; a caller-supplied session still reaches the real parser, so `test_nba_espn_injuries` is untouched).

## Verification

Full suite: 3570 passed, 0 failed, 0 skipped on the rebased branch in forward and reverse order; before rebase also random orders (seeds 1, 2, 7), once with outbound sockets blocked. Suite time ~6-8 min -> ~3-4 min.

## Not done / flagged

- Nothing quarantined; no test deleted; no assertion loosened.
- No prod code changed (nfl/game, nba/game, nhl/game, ev/novig, nba/props/residual, mlb_core/eval untouched).
- The reported 41+9 could not be reproduced here, so I cannot claim to have fixed those exact tests. If they recur, run with the failing environment (no ADC / no network / different venv) and send the first traceback.
- Test modules still mutate `os.environ` at import time (harmless now that the per-test fixture clears it); new tests should use `monkeypatch`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- fffe2b1 docs: note the conftest network block and per-test env scrub in CONTEXT.md
- 6707a4e tests: block the network in every test and stub the three leaks it exposed
- f97a057 tests: isolate GCS/DB env and startup jitter per test; make gate tests order-independent

### Diffstat

```
 CONTEXT.md                      |  3 ++
 tests/conftest.py               | 75 +++++++++++++++++++++++++++++++++++++++++
 tests/test_admin_auth.py        |  5 +++
 tests/test_model_health_gate.py | 28 +++++++--------
 tests/test_tweet_drafter.py     |  1 +
 5 files changed, 96 insertions(+), 16 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+3/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 453acf7..322e699 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4477,2 +4477,5 @@ Catch-up for 20 commits (6835c26..2408d6a) that had no CONTEXT entry, plus the a
 - **Test hygiene rule:** never put test detection (`PYTEST_CURRENT_TEST`) in production code; isolate with fixtures (`tests/conftest.py`).
+  The conftest also (2026-11-05) clears `MLB_GCS_BUCKET` / `GCS_BUCKET` / `MLB_DB_URL` per test, sets `SKIP_STARTUP_JITTER`, and BLOCKS every non-loopback
+  DNS / connect, failing the test at teardown with the host it tried to reach: stub the fetcher in the test, never allow the network. Module-level
+  `os.environ` edits in a test file are order-dependent state: use `monkeypatch`.
 
```

#### tests/conftest.py (+75/-0)

```diff
diff --git a/tests/conftest.py b/tests/conftest.py
index 769571b..9a04f27 100644
--- a/tests/conftest.py
+++ b/tests/conftest.py
@@ -24,2 +24,66 @@ import pytest  # noqa: E402
 
+class NetworkAccessInTest(ConnectionError):
+    """Raised on any non-loopback socket use inside a test. A ConnectionError so production code that treats an outage as
+    'feed down' degrades exactly as it would offline; the fixture below then FAILS the test, so the dependency is not hidden."""
+
+
+@pytest.fixture(autouse=True)
+def _tests_never_reach_the_network(monkeypatch):
+    """Tests are hermetic: no DNS, no outbound connect (ESPN, api.beezy.fyi, Google, GCS, Discord ...). Loopback and unix
+    sockets stay open (local servers / test clients). Most production fetchers swallow connection errors, so a test that
+    forgot to stub one used to pass anyway while depending on the live service (different data every day) or on a
+    network timeout (a 25-minute suite when offline). Each attempt is recorded and fails the test at teardown with the
+    host that was contacted: stub it (monkeypatch the fetcher / use the conftest fixtures), don't allow it."""
+    import socket
+
+    attempts: list[str] = []
+    real_connect, real_connect_ex, real_gai = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo
+    loopback = {"localhost", "127.0.0.1", "::1", "", None}
+
+    def _local(addr) -> bool:
+        host = addr[0] if isinstance(addr, tuple) else addr
+        return host in loopback or str(host).startswith("127.")
+
+    def connect(self, addr, *a, **k):
+        if self.family == socket.AF_UNIX or _local(addr):
+            return real_connect(self, addr, *a, **k)
+        attempts.append(f"connect {addr[0] if isinstance(addr, tuple) else addr}")
+        raise NetworkAccessInTest(f"network blocked in tests: connect {addr}")
+
+    def connect_ex(self, addr, *a, **k):
+        if self.family == socket.AF_UNIX or _local(addr):
+            return real_connect_ex(self, addr, *a, **k)
+        attempts.append(f"connect {addr[0] if isinstance(addr, tuple) else addr}")
+        raise NetworkAccessInTest(f"network blocked in tests: connect {addr}")
+
+    def getaddrinfo(host, *a, **k):
+        if host in loopback or str(host).startswith("127."):
+            return real_gai(host, *a, **k)
+        attempts.append(f"dns {host}")
+        raise NetworkAccessInTest(f"network blocked in tests: dns {host}")
+
+    monkeypatch.setattr(socket.socket, "connect", connect)
+    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
+    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
+    yield
+    if attempts:
+        pytest.fail("test tried to reach the network (" + ", ".join(sorted(set(attempts))) + "): stub the fetcher", pytrace=False)
+
+
+@pytest.fixture(autouse=True)
+def _no_ambient_gcs_db_or_startup_jitter(monkeypatch):
+    """Per-test environment, independent of collection / run order.
+
+    Several test modules mutate os.environ at IMPORT time (test_public_api / test_admin_auth `setdefault` a fake
+    MLB_GCS_BUCKET; others pop it), so which value a test saw depended on collection order and on which sibling test ran
+    before it. With a bucket set, storage.* goes to REAL GCS (403 on a dev box with ADC, a connection error / hang
+    anywhere else). Storage re-reads the env at call time, so clearing it per test makes every test local-only unless it
+    opts in itself with monkeypatch.setenv / patches the storage functions.
+    Runner jobs also sleep 5-30 s of startup jitter to spread load in prod: never in a test."""
+    for var in ("MLB_GCS_BUCKET", "GCS_BUCKET", "MLB_DB_URL"):
+        monkeypatch.delenv(var, raising=False)
+    monkeypatch.setenv("SKIP_STARTUP_JITTER", "1")
+    yield
+
+
 @pytest.fixture(autouse=True)
@@ -63,2 +127,13 @@ def _daily_projections_never_reach_gcs(monkeypatch):
     monkeypatch.setattr(dp, "_nhl_lineup_context", lambda team, player, start: {"pp_unit": None, "lineup_status": None})
+
+    # GameLogs.nba_absences pulls the LIVE ESPN injury report: the projections would change with the day's real injuries.
+    # Default = report unavailable (ok=False, no absences). A caller that passes its own session (the espn_injuries unit
+    # tests) still gets the real parser.
+    from nba.data import espn_injuries as ei
+    real_fetch = ei.fetch_injuries
+
+    def no_live_injuries(session=None, timeout=20.0):
+        return real_fetch(session, timeout) if session is not None else ei._empty(False, "test: no live fetch")
+
+    monkeypatch.setattr(ei, "fetch_injuries", no_live_injuries)
     yield
```

#### tests/test_admin_auth.py (+5/-0)

```diff
diff --git a/tests/test_admin_auth.py b/tests/test_admin_auth.py
index a5657ba..22eeef3 100644
--- a/tests/test_admin_auth.py
+++ b/tests/test_admin_auth.py
@@ -163,2 +163,7 @@ class TestSchedulerAuthWhenEnabled:
         monkeypatch.setenv("ENFORCE_SCHEDULER_AUTH", "true")
+
+        def not_a_jwt(token, request, *a, **k):      # what google-auth raises for a non-JWT, without fetching Google's certs
+            raise ValueError("Wrong number of segments in token")
+
+        monkeypatch.setattr("google.oauth2.id_token.verify_oauth2_token", not_a_jwt)
         with m.app.test_request_context("/run", headers={"Authorization": "Bearer not-a-real-jwt"}):
```

#### tests/test_model_health_gate.py (+12/-16)

```diff
diff --git a/tests/test_model_health_gate.py b/tests/test_model_health_gate.py
index 716c7cf..fe1a6f4 100644
--- a/tests/test_model_health_gate.py
+++ b/tests/test_model_health_gate.py
@@ -284,12 +284,14 @@ class TestHysteresis:
 class TestIsSupressedFailOpen:
+    @pytest.fixture(autouse=True)
+    def _isolated_base(self, tmp_path, monkeypatch):
+        """Each test gets its OWN empty local MLB_BASE_DATA and no bucket. The tests used to share one process-wide temp dir
+        (set at import) and write gate files into it, so test_missing_gate_file_returns_false only passed if it ran before its
+        siblings, and a fake bucket set by other modules at import time (test_public_api) would send the read to real GCS."""
+        monkeypatch.delenv("MLB_GCS_BUCKET", raising=False)
+        monkeypatch.delenv("GCS_BUCKET", raising=False)
+        monkeypatch.setenv("MLB_BASE_DATA", str(tmp_path))
+
     def _set_gate_file(self, tmp_path: Path, content: bytes):
-        """Write a fake gate file to the local MLB_BASE_DATA dir.
-
-        Also clears MLB_GCS_BUCKET so gates.py reads local disk even when
-        other test modules (e.g. test_public_api.py) set a fake bucket.
-        """
-        os.environ.pop("MLB_GCS_BUCKET", None)
-        os.environ.pop("GCS_BUCKET", None)
-        base = Path(os.environ["MLB_BASE_DATA"])
-        gate_dir = base / "Gates"
+        """Write a fake gate file to this test's local MLB_BASE_DATA dir."""
+        gate_dir = tmp_path / "Gates"
         gate_dir.mkdir(parents=True, exist_ok=True)
@@ -299,4 +301,2 @@ class TestIsSupressedFailOpen:
         # No gate file exists -> fail open
-        os.environ.pop("MLB_GCS_BUCKET", None)
-        os.environ.pop("GCS_BUCKET", None)
         from mlb_core.risk.gates import is_suppressed
@@ -308,8 +308,4 @@ class TestIsSupressedFailOpen:
         }).encode())
-        from importlib import reload
         import mlb_core.risk.gates as gates_mod
-        # Ensure file path is picked up by re-importing with tmp base
-        os.environ["MLB_BASE_DATA"] = str(Path(os.environ["MLB_BASE_DATA"]))
-        result = gates_mod.is_suppressed("K")
-        assert result is True
+        assert gates_mod.is_suppressed("K") is True
 
```

#### tests/test_tweet_drafter.py (+1/-0)

```diff
diff --git a/tests/test_tweet_drafter.py b/tests/test_tweet_drafter.py
index b2e5b56..6282257 100644
--- a/tests/test_tweet_drafter.py
+++ b/tests/test_tweet_drafter.py
@@ -36,2 +36,3 @@ def _no_discord_pacing(monkeypatch):
     monkeypatch.setattr(td, "build_window_summary", lambda: "")      # never call the live API from a test
+    monkeypatch.setattr(td, "get_projections", lambda sport: {})     # main(picks) enriches from the projections API
 
```

## PR #201: feat(nhl): BettingPros NHL game-line backfill + NHL engine vs the closing line

- URL: https://github.com/lmaynor/mlb-betting/pull/201 | State: OPEN, unmerged | Branch: `feat/nhl-bp-game-line-backfill` @ 4285e960f -> main @ 4499b5b3a

### PR body

## What
- `mlb_core/odds/bettingpros_games.py`: resumable, idempotent, rate-limited crawler for BettingPros game-odds markets (NHL configured). Backfill **already run and written** (owner-authorised, one-off, no job/scheduler): `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nhl_games/{moneyline,spread,total}/{date}.parquet`, 2021-01-01 .. 2026-11-04, 1,590 partitions per market, 543,371 rows, 0 errors, never blocked. `spread` = puck line; same schema as `Odds/bettingpros_nba_games`.
- `nhl/game/market_eval.py` now runs (it used to refuse): day-batched walk-forward replay of the NHL game engine as deployed, scored against the closing line with the #183 harness, plus per-season tables, same-book CLV with a no-model control, realised open-price ROI and a validation section.
- Tests: `tests/test_nhl_market_eval.py` (15 offline, incl. a leakage scramble test); full suite 3,576 passed. CONTEXT.md s26, `docs/analysis/nhl_game_line_harness_2026-11-05.md`, `docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md`.

## Result (negative, UNVALIDATED research)
The engine loses to the closing line on moneyline, puck line and total in every season: pooled log-loss gain -0.029 / -0.031 / -0.020 (date-clustered z -9.3 / -10.5 / -8.3; n 7,866 / 7,862 / 7,426), blend weight c +0.06 / +0.04 / +0.00 (z 1.2 / 0.9 / 0.1), over-confident (ECE 5-8 points vs the market's 1), edge buckets not rising. Robust to ARI-as-UTA, 6 h freshness, >=5 books without Fliff. A lead, not an edge: the model's lean predicts open-to-close drift (same-book CLV vs blind control +0.5 to +0.9%) yet realised ROI at the opening price is -1.6% to -3.5%.

## Found, not fixed
- `ARI` is missing from `nhl.config.TEAMS`: the deployed engine raises on a Coyotes game and skips it in the Kalman update (`--ari-as-uta` sensitivity; needs its own PR since it changes pricing).
- BettingPros' Arizona ML / puck-line offers (2020-21..2023-24) carry only the opponent's selection, so ~300 games have no pair.

## Not deployed
No services, jobs or schedulers. Re-run the crawler by hand to top up.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- 4285e96 feat(nhl): BettingPros NHL game-line backfill and NHL engine vs the closing line

### Diffstat

```
 CONTEXT.md                                         |  27 +
 docs/analysis/nhl_game_line_harness_2026-11-05.md  | 139 +++++
 .../bettingpros-nhl-game-lines-history.md          |  46 ++
 mlb_core/odds/bettingpros_games.py                 | 396 ++++++++++++++
 nhl/game/market_eval.py                            | 574 ++++++++++++++++++++-
 tests/test_game_market_eval.py                     |   9 +-
 tests/test_nhl_market_eval.py                      | 364 +++++++++++++
 7 files changed, 1529 insertions(+), 26 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+27/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 6347e66..6e71376 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -454,2 +454,5 @@ gs://concrete-crow-445205-m4-mlb-data/
 │   └── _credits/{YYYY-MM}.json         implicit monthly credit tally (guard)
+├── Odds/bettingpros_nhl_games/{moneyline,spread,total}/{YYYY-MM-DD}.parquet   HISTORICAL NHL GAME lines (spread = puck line), long format, 2021-01-01
+│                                       .. 2026-11-04, ONE-OFF crawl by mlb_core/odds/bettingpros_games.py (s26); not a scheduled job. Same schema as
+│                                       Odds/bettingpros_nba_games (written by nba/games/bp_games.py on feat/nba-game-models).
 ├── Odds/bettingpros_live/{sport}/latest.json   LIVE BettingPros props (nfl|nhl|nba), ParlayAPI event shape, overwritten hourly by
@@ -4549 +4552,25 @@ Code: `mlb_core/odds/props_residual.py` (model, features, expanding-window proto
   game being priced; this study uses `ship_noabs` only. (6) NFL identity loses ~31% of consensus rows (names that do not resolve to a player-week).
+
+## 26. NHL historical game lines (BettingPros) and the NHL game engine vs the closing line (2026-11-05)
+
+- **Backfill (WRITTEN to GCS, owner-authorised, one-off, no job / scheduler):** `mlb_core/odds/bettingpros_games.py` crawls BettingPros' `game-odds` markets
+  (NHL: moneyline 193, puck-line 195, total 194; offers exist only from 2021-01) into `Odds/bettingpros_nhl_games/{moneyline,spread,total}/{date}.parquet`
+  (`spread` = puck line; long format: one row per event x side x book x line, plus `is_open` opening rows; same schema as `Odds/bettingpros_nba_games`).
+  2021-01-01 .. 2026-11-04, 1,590 partitions per market, 543,371 rows, 54 MB, 0 errors. Resumable (existing partitions, empty ones included, are skipped),
+  polite (4 requests a day, ~6 s a day), stops on 401 / 403 / CAPTCHA (exit 3) or 5 failed days in a row. Re-run it to top up:
+  `GCS_BUCKET=<bucket> python -m mlb_core.odds.bettingpros_games --sport NHL --start 2021-01-01`. `read_games` de-duplicates, `close_quotes` defines the close
+  (real books only, last change <= scheduled start + 10 min, never an in-play re-post).
+- **Gotchas:** playoffs are `season_type == "PST"`; moneyline `line` is a meaningless 1 (stored NaN); the open is ONE quote per side (usually DraftKings), not per book;
+  `scheduled` equals the NHL schedule's `start_utc` to the minute; `LA/NJ/SJ/TB` vs `LAK/NJD/SJS/TBL` and dated ARI/UTA via `nhl.props.history.canon_team`;
+  BettingPros' Arizona moneyline / puck-line offers (2020-21 to 2023-24) carry only the opponent's selection, so ~300 ARI games have no pair; and
+  **`ARI` is not in `nhl.config.TEAMS`**, so the deployed NHL game engine raises on a Coyotes game and skips it in the Kalman update (not fixed).
+  See `docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md`.
+- **`nhl/game/market_eval.py` now runs** (it used to refuse): day-batched walk-forward replay of the engine as deployed (goalie GSAx strictly before the game),
+  priced at the market's own puck line / total, scored with `mlb_core/eval/market_scoring.py`, plus per-season tables, same-book open-to-close CLV with a no-model
+  control, realised open-price ROI, vs-the-open scoring and a validation section (`--validate`; sensitivities `--ari-as-uta`, `--fresh-hours`, `--min-books`,
+  `--exclude-book-ids`).
+- **Result (UNVALIDATED research):** the engine LOSES to the closing line on moneyline, puck line and total in every season: pooled log-loss gain -0.029 / -0.031 /
+  -0.020 (z -9.3 / -10.5 / -8.3, n ~7,400-7,900), blend weight c +0.06 / +0.04 / +0.00 (z 1.2 / 0.9 / 0.1), over-confident (ECE 5-8 points vs the market's 1), edge
+  buckets not rising, all robust to ARI-as-UTA / 6 h freshness / 5 books. Lead, not edge: the model's lean predicts open-to-close drift (same-book CLV vs a blind
+  control +0.5 to +0.9%, z 6.6 to 10.7) yet realised ROI at the open is -1.6% to -3.5%. Replay leakage is pinned by a scramble test.
+  See docs/analysis/nhl_game_line_harness_2026-11-05.md.
```

#### docs/analysis/nhl_game_line_harness_2026-11-05.md (+139/-0)

```diff
diff --git a/docs/analysis/nhl_game_line_harness_2026-11-05.md b/docs/analysis/nhl_game_line_harness_2026-11-05.md
new file mode 100644
index 0000000..a670d19
--- /dev/null
+++ b/docs/analysis/nhl_game_line_harness_2026-11-05.md
@@ -0,0 +1,139 @@
+# NHL game engine vs the closing line, on 2021-2026 BettingPros game lines (2026-11-05)
+
+Branch `feat/nhl-bp-game-line-backfill`. Backfill WRITTEN to GCS (owner-authorised); nothing deployed, no scheduler or Cloud Run Job created, no
+bets-table writes. Everything modelled here is UNVALIDATED research output.
+
+## Verdict
+**The NHL game engine loses to the closing line on all three markets, in every season, and shows no blend weight above zero.** Pooled over
+7,400-7,900 games per market (2020-21 to 2026-27, scored as the engine is deployed):
+
+| market | n | log-loss gain vs close (z) | blend weight c on (model - market) (z) | ECE model / market | edge buckets |
+|---|---|---|---|---|---|
+| moneyline (home wins) | 7,866 | -0.0288 (-9.3) | +0.058 (+1.2) | 0.083 / 0.011 | gap rho +0.30, not strictly rising |
+| puck line (home covers) | 7,862 | -0.0310 (-10.5) | +0.037 (+0.9) | 0.054 / 0.012 | gap rho -0.50 |
+| total (over, shootout excluded) | 7,426 | -0.0199 (-8.3) | +0.004 (+0.1) | 0.076 / 0.012 | gap rho 0.00 |
+
+Gain = market log loss minus model log loss, positive = model better, standard errors clustered by game day (1,300+ days). All 21 season x
+market cells are negative: 20 of them between -0.014 and -0.040 (z -1.1 to -4.7), and the 242-game 2026-27 moneyline stub at -0.0006 (z -0.06).
+Restricting to the five full seasons 2021-22 to 2025-26 gives moneyline -0.0284 (z -8.6, n 6,740), puck line -0.0315 (z -10.0, n 6,739), total
+-0.0178 (z -6.9, n 6,394). The pooled blend weight c is within 1.3 se of zero on every market (0.02 to 0.06, z 0.1 to 1.2), so there is no sign
+the engine knows something the line does not; the engine is also badly over-confident (ECE 5-8 points against the market's 1). The line-shopping
+control (bet both sides of everything) pays -4.7% / -4.3% / -4.6% at the median price and -0.4% / -1.9% / -2.4% at the best price, so any best-price
+ROI quoted for these buckets must be read against that: the model's moneyline 8%+ bucket (4,176 games) returns +1.0% at the best price against
+-0.4% for betting both sides blind across all games, a gap of about one standard error.
+
+Robustness (same verdict each time, gains -0.020 to -0.030, z -8.0 to -10.4): replaying the Coyotes as Utah (`--ari-as-uta`); only quotes last
+changed within 6 h of the drop (`--fresh-hours 6`, median 6 books); >= 5 books and Fliff dropped (`--min-books 5 --exclude-book-ids 39`).
+
+### What the opening line adds (a lead, not an edge)
+BettingPros stores the opening quote, so open-to-close can be examined, with the caveats below.
+- The model also loses to the OPENING line (gain -0.023 / -0.028 / -0.020, z -7.1 / -8.6 / -6.8), and by the same or slightly more to the close
+  on those events (-0.028 / -0.030 / -0.020).
+- Taking the opening price (opening book, identical line, flat 1u, realised): the model's side returns -2.6% (moneyline), -1.6% (puck line),
+  -3.5% (total); betting both sides blind at the same prices returns -4.8% / -3.8% / -4.5%. Model minus blind: +2.2% (z +2.0), +2.3% (z +1.9),
+  +1.0% (z +0.8).
+- Open-to-close price CLV against the SAME book's close on the same line: model side +0.66% / +0.90% / +0.67%, blind control -0.22% /
+  +0.39% / +0.11%; model minus control +0.88% / +0.51% / +0.56% (z +10.7 / +6.6 / +7.8). The lean predicts which way a posted price moves
+  by close, which is a real statistical regularity here, but it does not become money: the realised ROI is still negative, no ROI-vs-blind
+  difference exceeds 2.0 se (the total's is 0.8), and the entry is one book's first post, stamped before the market had traded, at a price and
+  limit nobody has shown can be taken. Read it as "the engine's lean is weakly aligned with where the market is going, not with where the market
+  ends", which is the shape of an over-confident model that shares the market's priors. Not an adoption signal.
+
+## What was built
+- `mlb_core/odds/bettingpros_games.py`: the game-line crawler and reader (see "Backfill"). Generic over sport (NHL configured; NBA slugs listed,
+  its data already banked by `nba/games/bp_games.py` on `feat/nba-game-models`, same schema).
+- `nhl/game/market_eval.py`: reads the banked quotes, builds the closing consensus, joins to the NHL schedule, replays the engine day by day,
+  and scores it with `mlb_core/eval/market_scoring.py` (date-clustered paired log loss, Brier skill, ECE, blend c, edge buckets, shopping
+  control) plus per-season tables, same-book CLV, realised open-price ROI, vs-open scoring and a validation section.
+- `tests/test_nhl_market_eval.py` (15 offline tests, including the leakage test below); `tests/test_game_market_eval.py`'s NHL test updated
+  (the module no longer refuses without events).
+- `docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md`.
+
+## Backfill
+- **Provider:** BettingPros public JSON API (the key and client the repo already uses). Game markets: `moneyline` 193, `puck-line` 195,
+  `total` 194 (category `game-odds`, period `game`; ids resolved from the live catalog). `/offers` returns quotes **from 2021-01** (probed
+  2019-11, 2020-02, 2020-03: events but zero offers; 2020-08: no events). So the usable span is **2021-01-13 (2020-21) to 2026-11-04**; the
+  owner's 2021-22 target is fully covered and 2020-21 comes free.
+- **Written:** `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nhl_games/{moneyline,spread,total}/{YYYY-MM-DD}.parquet`
+  (`spread` = the puck line; same naming and schema as `Odds/bettingpros_nba_games`). 1,590 partitions per market (2021-01-01 .. 2026-11-04,
+  Oct-Jun plus 1-8 July 2021; 251 of the crawled days had no games and hold a 0-row "nothing there" marker), 543,371 rows, 54 MB.
+- **Shape:** long format, one row per event x market x side x book x quoted line, plus the selection's opening line as `is_open` rows.
+  A partition holds each book's LAST quote (BettingPros keeps one snapshot per book per event) with its last-change stamp, so it is a
+  closing-line PROXY, not a time series.
+- **Resumable / idempotent / polite:** a (market, date) partition that exists is skipped, so a re-run costs only the catalog call (verified
+  against the bucket: 0 dates re-crawled). Newest first; 4 requests per day; jittered sleeps (0.8 s between pages, 0.8 s between markets,
+  1.5 s between days; ~6 s a day, 2 h 40 min for the whole history); today is never written; a circuit breaker stops the crawl on 401 / 403 /
+  CAPTCHA-looking responses (exit 3) or 5 failed days in a row, and never retries around a block. This run: 1,585 days, 0 errors, never blocked.
+  The first launch was stopped after 4 days and relaunched because `storage.write_parquet` builds a GCS client per object (~8 s each); the
+  crawler now reuses one client.
+- `python -m mlb_core.odds.bettingpros_games --sport NHL --start 2021-01-01` (needs `GCS_BUCKET`); run it again to top up new days.
+
+## Validation (counts are over the whole span; full tables in the saved report)
+- **Rows / events:** 543,371 rows read, 543,349 after de-duplication (22 duplicates: an event sitting under two adjacent date partitions, the
+  later `updated` wins); 0 duplicate quote keys afterwards; 8,296 events (REG 7,661, playoffs `PST` 514, preseason `PRE` 121 which are never
+  scored). 27 (event, market, side, book) combinations carry more than one quoted line (alt lines); only `is_main` rows are used.
+- **Coverage vs the NHL schedule (regular season + playoffs):** 2020-21 941 of 952 games, 2021-22 1,401 of 1,401, 2022-23 1,400 of 1,400,
+  2023-24 1,399 of 1,400, 2024-25 1,398 of 1,398, 2025-26 1,394 of 1,394, 2026-27 242 of 250 (the rest are the last 1-2 days). Events with
+  >= 3 books on the modal line, moneyline / puck line / total: 2021-22 1,319 / 1,317 / 1,377, 2022-23 1,317 / 1,317 / 1,399, 2023-24 1,315 /
+  1,315 / 1,397, 2024-25 1,397 / 1,398 / 1,397, 2025-26 1,392 / 1,392 / 1,390. Median 8 books on the line for ML and puck line, 7 for totals
+  (min 3, max 12).
+- **The Arizona gap (provider data hole):** in 2020-21 to 2023-24 BettingPros' offers for Coyotes games carry ONE team selection (the
+  opponent's); the Arizona side is missing, so all ~300 ARI games have no moneyline or puck-line pair (totals are fine). That is the whole
+  moneyline / puck-line shortfall above. It overlaps the engine's own ARI gap (below), so scored n is unchanged by it.
+- **Per-book coverage** (share of matched events with a pre-drop close quote) is in the saved report. The books present from the start are
+  DraftKings, FanDuel, Caesars, BetMGM, BetRivers, SugarHouse, PartyCasino (mostly 95-100%, with holes: BetMGM moneyline 44% in 2022-23, Caesars
+  total 1% in 2021-22, Caesars 72-73% in 2024-25, DraftKings/FanDuel puck line 56% / 65% in 2021-22); Fanatics is patchy (56-67% in 2022-24,
+  absent 2024-25), bet365 and theScore Bet start in 2023-24, Hard Rock in 2024-25, Fliff in 2025-26. Pinnacle never quotes here. Dropping
+  Fliff and requiring 5 books does not move any result.
+- **Tricodes:** 33 BettingPros codes seen; `LA / NJ / SJ / TB` renamed to `LAK / NJD / SJS / TBL` (the schedule's), `ARI` / `UTA` split by date
+  (`nhl.props.history.canon_team`); 0 codes outside the schedule after mapping; 8,175 of 8,175 scored-type events matched to a schedule game
+  (the match is on (home, away) and the nearest start, 0 schedule games matched twice). BettingPros `scheduled` equals the schedule's
+  `start_utc` to the minute (median 0, p1 0, p99 0, max 30 min on a rescheduled start), so the join could be exact.
+- **No future leakage in "close":** a real-book quote is a close only if its last-change stamp is no later than 10 minutes after the scheduled
+  puck drop (maximum used: +10.0 min); 336 of 405,481 real-book quotes (0.08%) were later than that, in-play re-posts, and were dropped, never
+  used. Opening quotes stamped after the drop (10 of 48,482) are not treated as opens. Both stamps are UTC. NHL last-change stamps are old:
+  median 42 minutes before the drop, 73% within 6 h, 7.1% more than a day before (a quiet line keeps its stamp); the `--fresh-hours 6`
+  run shows this does not matter for the verdict. Consensus / DFS / exchange books are excluded (`book_kind == "book"` only).
+- **Replay leakage test** (`test_replay_day_t_predictions_do_not_depend_on_results_on_or_after_t`): scrambling goals, shots and goalie lines on
+  and after day t leaves every prediction on days < t AND on day t bit-identical, while later days do change. The replay predicts a whole
+  game day before any of that day's results reach the ratings (the old per-game evaluator updated between same-day games).
+
+## How the market and outcomes are defined
+- Market per game = the median across books (same main line, both sides) of each book's proportionally de-vigged probability; modal line
+  (puck line: smallest |line|; total: nearest the median); >= 3 books; median and best decimal prices from the same books.
+- Outcomes: moneyline = final score including OT / shootout; puck line = final-score margin (a shootout win is a 1-goal margin, so it never
+  covers -1.5); total = goals EXCLUDING the shootout (`home_goals_ex_so + away_goals_ex_so`); integer-line totals that land on the line are
+  dropped as pushes (the engine's `total()` is push-adjusted the same way).
+- Engine replay as deployed: every game in the team box master (preseason included) feeds the Kalman ratings and team profiles; goalie GSAx
+  from the goalie master strictly before the game; unconfirmed starters (no lineup feed historically); the engine prices the market's own
+  puck line and total, not a fixed -1.5 / 6.0.
+
+## A bug in the deployed engine found on the way (NOT fixed here)
+`ARI` is not in `nhl.config.TEAMS`, so `KalmanTeamTracker.predict_game` raises `Unknown team code` for any Coyotes game (2019-2024-04) and
+`update_game` silently skips it. The daily runner would have failed on a Coyotes slate; for history, ~82 games a season of league-wide rating
+information are dropped (301 Coyotes games had a market and went unpriced here). `--ari-as-uta` replays them as UTA (no change to the verdict). Fixing it changes production
+pricing, so it needs its own PR.
+
+## Limits (read before quoting any number)
+- BettingPros closes are each book's last quote, not Pinnacle and not a time series; the NHL median last change is 42 minutes pre-drop. The
+  NFL / NBA harness numbers use different closes, so the three sports' gains are not directly comparable.
+- Single replay, parameters as shipped; nothing tuned on these seasons. Whether the engine's hand-set constants were chosen on any of
+  2021-2026 was not checked; if they were, these numbers are generous to it.
+- 2020-21 is a COVID-shortened, divisional season (884 games scored); 2026-27 is a 242-game stub. Excluding both (the 2021-22 to 2025-26
+  figures above) changes nothing, so they do not drive the pooled result.
+- The opening quote is one book's first post. The CLV / open-ROI paragraph is hypothetical-entry research, three correlated tests, and the
+  edge-bucket and CLV figures are all conditional on "same line at open and close".
+- Coverage after 2026-11-04 is not banked; this is a one-off crawl, not a job.
+
+## Reproduce
+    GCS_BUCKET=concrete-crow-445205-m4-mlb-data python -m mlb_core.odds.bettingpros_games --sport NHL --start 2021-01-01
+    gcloud storage cp -r gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nhl_games/{moneyline,spread,total} <dir>
+    gcloud storage cp gs://concrete-crow-445205-m4-mlb-data/NHL/{games,team_boxscores,goalie_boxscores}_master.csv <nhldir>
+    PYTHONPATH=. python -m nhl.game.market_eval --local-dir <dir> --nhl-dir <nhldir> --validate --out report.md      # ~7 min
+    # sensitivities: --ari-as-uta | --fresh-hours 6 | --min-books 5 --exclude-book-ids 39 | --save-events <dir>
+
+## Not done / next
+1. Fix the `ARI` hole in `nhl.config.TEAMS` (own PR; changes pricing) and re-run.
+2. Confirmed-goalie replay: the biggest known input the engine lacks historically is the starter; BettingPros' goalie-saves props
+   (`Odds/bettingpros_nhl/saves`) carry the starter's identity per game and could condition the replay.
+3. Forward CLV on engine picks (none are logged for game lines) and a schedule to top up the crawl, if the owner wants a standing series.
```

#### docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md (+46/-0)

```diff
diff --git a/docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md b/docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md
new file mode 100644
index 0000000..b258ddc
--- /dev/null
+++ b/docs/solutions/integration-issues/bettingpros-nhl-game-lines-history.md
@@ -0,0 +1,46 @@
+---
+title: "BettingPros serves NHL game lines (moneyline / puck line / total) from 2021-01; the gotchas that matter when scoring against them"
+module: mlb_core/odds/bettingpros_games.py, nhl/game/market_eval.py
+tags: [bettingpros, nhl, game-lines, backfill, puck-line, closing-line, team-codes, ARI, PST, last-change-stamp]
+problem_type: integration_issue
+category: integration-issues
+date: 2026-11-05
+---
+
+## Problem
+
+"NHL has no historical game-line odds" (game-line harness, 2026-11-04) was true of the lake, not of the provider. The prop crawl
+(`mlb.runners.backfill_bettingpros_props`) selects `category == "player-props"` only, so game markets were never asked for.
+
+## What works
+
+`/v3/markets?sport=NHL`, category `game-odds`, period `game`: `moneyline` 193, `total` 194, `puck-line` 195 (resolve live; ids differ per
+sport). `/events` has NHL events back to at least 2019 but `/offers` returns nothing before **2021-01** (probed 2020-02, 2020-03, 2019-11:
+events, zero offers; 2020-08: no events; 2021-01-20 and 2021-07-05: full quotes). One offer per event per market, so a slate is one page
+(the 10-offer cap does not bite) and a day costs 4 requests. `mlb_core/odds/bettingpros_games.py` banks them, resumable and idempotent,
+to `Odds/bettingpros_nhl_games/{moneyline,spread,total}/{date}.parquet` (`spread` = the puck line; same schema as the NBA
+`Odds/bettingpros_nba_games`).
+
+## Gotchas
+
+- **One snapshot per book per event, stamped with its last CHANGE.** `updated` is UTC, like `scheduled`. On NHL the median last change is
+  hours before the drop and none is after it beyond a few minutes, so unlike NBA there is no in-play contamination to speak of, but a quiet
+  line can carry a stamp a day old. The close is "last quote with `updated <= scheduled + 10 min`"; report staleness, do not silently
+  filter on it (`nhl.game.market_eval --fresh-hours` is the sensitivity).
+- **Moneyline `line` is a meaningless 1** in the raw offers; the crawler stores NaN. The away side of the puck line is stored at `-home_line`,
+  so re-key it before pairing.
+- **The opening line is ONE quote per side**, `book_id` = the book that posted it (usually DraftKings) and `updated` = its creation time. A
+  two-sided open exists only where both sides name the same book and the stamps agree.
+- **Playoffs are `season_type == "PST"`**, regular season `REG`. A `POST` filter silently drops every playoff game.
+- **Team codes:** `LA / NJ / SJ / TB` (Kalshi style) vs the schedule's `LAK / NJD / SJS / TBL`; Arizona is `ARI` through 2023-24 and Utah `UTA`
+  after (`nhl.props.history.canon_team`, dated). BettingPros `scheduled` equals the NHL schedule's `start_utc` to the minute, so the join can
+  be exact on (home, away, nearest start).
+- **Arizona is one-sided in BettingPros' moneyline and puck-line offers** (2020-21 to 2023-24): the offer carries a single team selection
+  (the opponent's), so ~300 Coyotes games have no ML / puck-line pair at any book (totals are fine). `build_game_rows` labels a lone
+  selection by comparing it with the event's `home`; do not "fix" that by guessing the missing side.
+- **`ARI` is not in `nhl.config.TEAMS`**, so the deployed game engine raises `Unknown team code` pricing a Coyotes game and silently skips
+  them in the Kalman update. Not fixed here (it changes production pricing); `market_eval --ari-as-uta` replays them as UTA.
+- **Totals exclude the shootout, the final score includes it.** Use `home_goals_ex_so + away_goals_ex_so` for totals; the moneyline and
+  puck-line use the final score (a shootout win is a 1-goal margin).
+- Writing 1,400 partitions with `storage.write_parquet` took ~8 s per object (a new GCS client per call); `bettingpros_games.write_day`
+  reuses one client.
```

#### mlb_core/odds/bettingpros_games.py (+396/-0)

```diff
diff --git a/mlb_core/odds/bettingpros_games.py b/mlb_core/odds/bettingpros_games.py
new file mode 100644
index 0000000..601ab4d
--- /dev/null
+++ b/mlb_core/odds/bettingpros_games.py
@@ -0,0 +1,396 @@
+"""
+mlb_core.odds.bettingpros_games -- BettingPros GAME-line history (moneyline / spread-or-puck-line / total), long format.
+
+Same provider, client, pacing and storage conventions as the player-prop crawl (`mlb_core.odds.bettingpros_props`),
+applied to the `game-odds` markets. Built for NHL (2021 -> now); the sport table is the only thing a second sport needs.
+The NBA copy of this crawl (`Odds/bettingpros_nba_games`) was written by `nba/games/bp_games.py` on branch
+feat/nba-game-models and has the same schema, so one reader serves both.
+
+Markets (category game-odds, period game; ids resolved from the LIVE catalog, they differ per sport; NHL 2026-11-05:
+193 moneyline / 195 puck-line / 194 total):
+    moneyline  side home|away    line NaN (BettingPros stores a meaningless 1 there)
+    spread     side home|away    line = that side's handicap (home -1.5 = home must win by 2+); the NHL puck line
+    total      side over|under   line = goals total (regulation + OT, shootout excluded)
+
+Storage: {prefix}/{market}/{YYYY-MM-DD}.parquet, default prefix Odds/bettingpros_{sport}_games. One row per
+(event, market, side, book, quoted line) plus the selection's opening line as `is_open` rows. A 0-row parquet is the
+"crawled, nothing there" marker, so an empty day is never re-asked. Today's partition is never written.
+
+What a partition holds: BettingPros keeps ONE snapshot per book per event, the LAST quote, with the stamp `updated`
+(UTC). Crawled after the game, that is a closing-line PROXY, not a time series: a book that re-posted a line after the
+tip leaves an in-play quote and the real close is gone (callers drop quotes stamped after the grace window; see
+`close_quotes`). The opening line is ONE quote per side (`book_id` = the book that posted it, `updated` = its creation
+time), not one per book.
+
+Rate limiting / politeness: the offers endpoint caps a page at 10 offers (a whole NHL slate fits in one page), jittered
+sleeps between every request group, newest first, resume-exact, and a circuit breaker: 401 / 403 / a CAPTCHA-looking body,
+or `MAX_CONSECUTIVE_ERRORS` failed days in a row, STOPS the crawl (exit 3). It never rotates identity or retries around a
+block.
+
+    PYTHONPATH=. GCS_BUCKET=<bucket> python -m mlb_core.odds.bettingpros_games --sport NHL --start 2021-01-01
+"""
+from __future__ import annotations
+
+import argparse
+import logging
+import random
+import time
+from datetime import date as _date
+from datetime import datetime, timedelta
+from typing import Dict, Iterable, List, Optional
+
+import pandas as pd
+
+from mlb_core.odds import bettingpros as bp
+from mlb_core.odds import bettingpros_props as bpp
+
+log = logging.getLogger("bettingpros_games")
+
+MARKETS = ("moneyline", "spread", "total")
+# sport -> {our market label: catalog slug}. Slugs, not ids (ids are per-sport and resolved live).
+SPORTS: Dict[str, dict] = {
+    "NHL": {"slugs": {"moneyline": "moneyline", "spread": "puck-line", "total": "total"},
+            "start": "2021-01-01",                                  # offers exist from 2021-01 (probed 2026-11-05); earlier: events, no offers
+            "months": {10, 11, 12, 1, 2, 3, 4, 5, 6},
+            "extra_days": [("2021-07-01", "2021-07-08")]},          # the 2020-21 Cup final ran into July
+    "NBA": {"slugs": {"moneyline": "moneyline", "spread": "spread", "total": "total"},
+            "start": "2021-10-01", "months": {10, 11, 12, 1, 2, 3, 4, 5, 6}, "extra_days": []},
+}
+
+COLUMNS = ["date", "market", "market_id", "event_id", "scheduled", "season_type", "event_status", "away", "home",
+           "side", "line", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated"]
+DEDUP_KEY = ["market", "event_id", "side", "line", "book_id", "is_open"]
+
+MAX_CONSECUTIVE_ERRORS = 5
+GRACE_MIN = 10.0                  # a quote stamped more than this after the scheduled start is in-play, not a close
+
+
+class Blocked(RuntimeError):
+    """The provider refused us (401 / 403 / CAPTCHA). Stop; do not work around it."""
+
+
+def default_prefix(sport: str) -> str:
+    return f"Odds/bettingpros_{sport.lower()}_games"
+
+
+# ------------------------------------------------------------------------------------------------------ HTTP
+def _is_block(exc: Exception) -> bool:
+    s = str(exc).lower()                      # bp.api_get raises "<status> <url> params=...: <body>"
+    return s.startswith(("401 ", "403 ")) or any(t in s for t in ("captcha", "cf-chl", "just a moment", "access denied"))
+
+
+def get(sess, path: str, params: dict) -> dict:
+    """bp.api_get with the block detector in front. 429 / 5xx are retried inside api_get (2-8 s back-off)."""
+    try:
+        return bp.api_get(sess, path, params)
+    except RuntimeError as exc:
+        if _is_block(exc):
+            raise Blocked(str(exc)[:300]) from exc
+        raise
+
+
+def resolve_game_markets(sess, sport: str) -> Dict[str, int]:
+    """{label: market_id} from the live catalog (game-odds, full game)."""
+    catalog = get(sess, "markets", {"sport": sport}).get("markets") or []
+    by_slug = {m["slug"]: m["id"] for m in catalog if m.get("category") == "game-odds" and m.get("period") == "game"}
+    return {label: by_slug[slug] for label, slug in SPORTS[sport]["slugs"].items() if slug in by_slug}
+
+
+def fetch_events(sess, sport: str, ds: str) -> dict:
+    data = get(sess, "events", {"sport": sport, "date": ds})
+    out = {}
+    for e in data.get("events") or []:
+        if e.get("id") is None:
+            continue
+        out[e["id"]] = {"away": e.get("visitor") or "", "home": e.get("home") or "",
+                        "scheduled": e.get("scheduled") or "", "season_type": e.get("season_type") or "",
+                        "status": e.get("status") or ""}
+    return out
+
+
+def fetch_offers(sess, sport: str, market_id: int, event_ids: list, delay: float = 0.8) -> list:
+    """All offers for the events. One offer per event per game market, so a slate is 1-2 pages (limit is capped at 10)."""
+    if not event_ids:
+        return []
+    offers, page = [], 1
+    while True:
+        data = get(sess, "offers", {"sport": sport, "market_id": market_id,
+                                    "event_id": ":".join(str(e) for e in event_ids), "location": "ALL",
+                                    "limit": 10, "page": page})
+        batch = data.get("offers") or []
+        offers.extend(batch)
+        total = (data.get("_pagination") or {}).get("total_pages") or 1
+        if page >= total or not batch:
+            return offers
+        page += 1
+        time.sleep(delay * random.uniform(0.6, 1.4))
+
+
+# ------------------------------------------------------------------------------------------------------ parsing
+def _side(market: str, sel: dict, home: str) -> Optional[str]:
+    if market == "total":
+        lab = (sel.get("selection") or sel.get("label") or "").strip().lower()
+        return "over" if lab.startswith("o") else "under" if lab.startswith("u") else None
+    part = (sel.get("participant") or "").strip()
+    if not part or not home:
+        return None
+    return "home" if part == home else "away"
+
+
+def build_game_rows(market: str, market_id: int, ds: str, offers: list, ev_map: dict) -> List[dict]:
+    """Flatten offers into long rows (see module docstring). Off / priceless lines are dropped. Moneyline `line` is NaN."""
+    rows: List[dict] = []
+    for o in offers:
+        ev = ev_map.get(o.get("event_id"))
+        if not ev:
+            continue
+        base = {"date": ds, "market": market, "market_id": market_id, "event_id": o.get("event_id"),
+                "scheduled": ev["scheduled"], "season_type": ev["season_type"], "event_status": ev["status"],
+                "away": ev["away"], "home": ev["home"]}
+        for sel in o.get("selections") or []:
+            side = _side(market, sel, ev["home"])
+            if side is None:
+                continue
+            op = sel.get("opening_line") or {}
+            if op.get("cost") is not None and (market == "moneyline" or op.get("line") is not None):
+                bid = op.get("book_id")
+                rows.append({**base, "side": side, "line": None if market == "moneyline" else op.get("line"),
+                             "book_id": bid if bid is not None else -1, "book": bpp.BOOK_NAMES.get(bid, f"book_{bid}"),
+                             "book_kind": "open", "odds": op["cost"], "is_main": None, "is_open": True,
+                             "updated": op.get("created")})
+            for book in sel.get("books") or []:
+                bid = book.get("id")
+                for ln in book.get("lines") or []:
+                    if ln.get("cost") is None or ln.get("is_off") or (market != "moneyline" and ln.get("line") is None):
+                        continue
+                    rows.append({**base, "side": side, "line": None if market == "moneyline" else ln.get("line"),
+                                 "book_id": bid, "book": bpp.BOOK_NAMES.get(bid, f"book_{bid}"),
+                                 "book_kind": bpp.book_kind(bid), "odds": ln["cost"], "is_main": ln.get("main"),
+                                 "is_open": False, "updated": ln.get("updated")})
+    return rows
+
+
+def to_frame(rows: List[dict]) -> pd.DataFrame:
+    df = pd.DataFrame(rows, columns=COLUMNS)
+    for c in ("market_id", "event_id", "book_id", "odds"):
+        df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
+    df["line"] = pd.to_numeric(df["line"], errors="coerce")
+    for c in ("is_main", "is_open"):
+        df[c] = df[c].astype("boolean")
+    return df
+
+
+# ------------------------------------------------------------------------------------------------------ storage
+def day_key(prefix: str, market: str, ds: str) -> str:
+    return f"{prefix}/{market}/{ds}.parquet"
+
+
+def done_dates(prefix: str, market: str) -> set:
+    from mlb_core import storage
+    out = set()
+    for key in storage.list_keys(f"{prefix}/{market}/"):
+        stem = key.rsplit("/", 1)[-1]
+        if stem.endswith(".parquet"):
+            out.add(stem[:-len(".parquet")])
+    return out
+
+
+_BUCKET_HANDLE = None
+
+
+def write_day(prefix: str, market: str, ds: str, rows: List[dict]) -> None:
+    """Write one partition. With a bucket configured the GCS client is built ONCE and reused (storage.write_parquet builds
+    a fresh client per call, which measured ~8 s per object from a laptop and made a 1,400-day crawl a 11-hour job)."""
+    global _BUCKET_HANDLE
+    from mlb_core import storage
+    key, df = day_key(prefix, market, ds), to_frame(rows)
+    name = storage._get_bucket()
+    if not name:
+        storage.write_parquet(df, key)
+        return
+    if _BUCKET_HANDLE is None or _BUCKET_HANDLE.name != name:
+        _BUCKET_HANDLE = storage._gcs_client().bucket(name)
+    import io
+    buf = io.BytesIO()
+    df.to_parquet(buf, index=False)
+    _BUCKET_HANDLE.blob(key).upload_from_string(buf.getvalue(), timeout=120)
+
+
+def dedupe(df: pd.DataFrame) -> pd.DataFrame:
+    """One row per quote. The API's `date` is a local-day window over UTC stamps, so an event can sit under two adjacent
+    partitions; keep the row with the LATEST `updated` (the one nearest the close), partition date as the tie-break."""
+    if df.empty:
+        return df
+    d = df.copy()
+    d["_u"] = pd.to_datetime(d["updated"], errors="coerce")
+    d = d.sort_values(["_u", "date"], kind="stable", na_position="first")
+    d = d.drop_duplicates(subset=DEDUP_KEY, keep="last").drop(columns="_u")
+    return d.sort_values(["date", "event_id", "market", "side", "book_id"], kind="stable").reset_index(drop=True)
+
+
+def read_games(sport: str = "NHL", start: Optional[str] = None, end: Optional[str] = None,
+               prefix: Optional[str] = None, local_dir: Optional[str] = None,
+               markets: Iterable[str] = MARKETS) -> pd.DataFrame:
+    """The daily partitions (inclusive date filter), de-duplicated. local_dir = a `gcloud storage cp -r` copy of
+    the prefix (each GCS read from a laptop costs ~10 s; the bucket path is for small ranges)."""
+    return dedupe(read_raw(sport, start, end, prefix, local_dir, markets))
+
+
+def read_raw(sport: str = "NHL", start: Optional[str] = None, end: Optional[str] = None,
+             prefix: Optional[str] = None, local_dir: Optional[str] = None,
+             markets: Iterable[str] = MARKETS) -> pd.DataFrame:
+    """Concatenated partitions BEFORE de-duplication (validation counts what `dedupe` removed)."""
+    import glob
+    import os
+    prefix = prefix or default_prefix(sport)
+    frames = []
+    for m in markets:
+        if local_dir:
+            keys = sorted(glob.glob(os.path.join(local_dir, m, "*.parquet")))
+        else:
+            from mlb_core import storage
+            keys = sorted(storage.list_keys(f"{prefix}/{m}/"))
+        for k in keys:
+            ds = os.path.basename(k)[:10]
+            if (start and ds < start) or (end and ds > end):
+                continue
+            if local_dir:
+                f = pd.read_parquet(k)
+            else:
+                from mlb_core import storage
+                f = storage.read_parquet(k)
+            if len(f):
+                frames.append(f)
+    if not frames:
+        return pd.DataFrame(columns=COLUMNS)
+    return pd.concat(frames, ignore_index=True)
+
+
+# ------------------------------------------------------------------------------------------------------ dates
+def crawl_dates(sport: str, start: str, end: str, newest_first: bool = True) -> List[str]:
+    cfg = SPORTS[sport]
+    lo = max(datetime.strptime(start, "%Y-%m-%d").date(), datetime.strptime(cfg["start"], "%Y-%m-%d").date())
+    hi = datetime.strptime(end, "%Y-%m-%d").date()
+    extra = set()
+    for a, b in cfg["extra_days"]:
+        d = datetime.strptime(a, "%Y-%m-%d").date()
+        while d <= datetime.strptime(b, "%Y-%m-%d").date():
+            extra.add(d)
+            d += timedelta(days=1)
+    out, cur = [], lo
+    while cur <= hi:
+        if cur.month in cfg["months"] or cur in extra:
+            out.append(cur.isoformat())
+        cur += timedelta(days=1)
+    return out[::-1] if newest_first else out
+
+
+def is_closed_day(ds: str, today: Optional[_date] = None) -> bool:
+    """Only days strictly before today are final; a same-day partition would freeze pre-close prices."""
+    return ds < (today or _date.today()).isoformat()
+
+
+# ------------------------------------------------------------------------------------------------------ crawl
+def _sleep(base: float) -> None:
+    time.sleep(base * random.uniform(0.6, 1.4))
+
+
+def crawl(sport: str, start: str, end: str, prefix: Optional[str] = None, delay: float = 0.8, market_sleep: float = 0.8,
+          date_sleep: float = 1.5, max_dates: int = 0, newest_first: bool = True, sess=None) -> dict:
+    """Resumable crawl. A (market, date) partition that exists -- including a 0-row marker -- is skipped. Returns stats;
+    stats['blocked'] / stats['aborted'] tell the caller why it stopped early."""
+    prefix = (prefix or default_prefix(sport)).rstrip("/")
+    sess = sess or bpp.make_session(sport)
+    try:
+        markets = resolve_game_markets(sess, sport)
+    except Blocked as exc:
+        log.error("BLOCKED by the provider on the market catalog (%s). Stopping; not retrying or evading.", exc)
+        return {"dates": 0, "rows": 0, "empty_days": 0, "errors": 0, "blocked": True, "aborted": False}
+    if set(markets) != set(MARKETS):
+        raise SystemExit(f"catalog is missing game markets for {sport}: resolved {markets}")
+    log.info("%s game markets resolved live: %s -> %s", sport, markets, prefix)
+    done = {m: done_dates(prefix, m) for m in markets}
+    dates = [d for d in crawl_dates(sport, start, end, newest_first) if is_closed_day(d)]
+    stats = {"dates": 0, "rows": 0, "empty_days": 0, "errors": 0, "blocked": False, "aborted": False}
+    consecutive = 0
+    for ds in dates:
+        need = {m: mid for m, mid in markets.items() if ds not in done[m]}
+        if not need:
+            continue
+        if max_dates and stats["dates"] >= max_dates:
+            log.info("max_dates=%d reached", max_dates)
+            break
+        try:
+            ev_map = fetch_events(sess, sport, ds)
+            day_rows = 0
+            for m, mid in need.items():
+                offers = fetch_offers(sess, sport, mid, list(ev_map), delay) if ev_map else []
+                rows = build_game_rows(m, mid, ds, offers, ev_map)
+                write_day(prefix, m, ds, rows)                      # 0 rows = "nothing there" marker
+                day_rows += len(rows)
+                if ev_map:
+                    _sleep(market_sleep)
+            stats["dates"] += 1
+            stats["rows"] += day_rows
+            stats["empty_days"] += 0 if day_rows else 1
+            consecutive = 0
+            if stats["dates"] % 10 == 0:
+                log.info("progress %s %s", ds, stats)
+        except Blocked as exc:
+            stats["blocked"] = True
+            log.error("BLOCKED by the provider at %s (%s). Stopping; not retrying or evading.", ds, exc)
+            break
+        except Exception as exc:  # noqa: BLE001 -- one bad day must not end a multi-hour crawl; it is retried next run
+            stats["errors"] += 1
+            consecutive += 1
+            log.warning("%s failed (%d in a row): %s", ds, consecutive, exc)
+            if consecutive >= MAX_CONSECUTIVE_ERRORS:
+                stats["aborted"] = True
+                log.error("%d consecutive failures; stopping so we do not hammer a failing endpoint", consecutive)
+                break
+            time.sleep(min(60.0, 5.0 * consecutive))
+            continue
+        _sleep(date_sleep)
+    log.info("DONE %s", stats)
+    return stats
+
+
+# ------------------------------------------------------------------------------------------------------ closes
+def close_quotes(q: pd.DataFrame, grace_min: float = GRACE_MIN, main_only: bool = True) -> pd.DataFrame:
+    """Real-sportsbook closing quotes: book_kind == 'book' (no Consensus pseudo-book, DFS, exchanges, opening rows),
+    one row per (event, market, side, book, line), and NO quote stamped more than `grace_min` after the scheduled start.
+    That last rule is the no-leakage definition of 'close': an in-play re-post is dropped, never used as the close.
+    Quotes with an unparseable stamp are dropped too (cannot be shown to be pre-game)."""
+    b = q[(q["book_kind"] == "book") & (~q["is_open"].astype(bool))].copy()
+    if main_only:
+        b = b[b["is_main"].fillna(True).astype(bool)]
+    upd = pd.to_datetime(b["updated"], errors="coerce")
+    sch = pd.to_datetime(b["scheduled"], errors="coerce")
+    gap = (upd - sch).dt.total_seconds() / 60.0
+    b["gap_min"] = gap
+    return b[gap <= grace_min].reset_index(drop=True)
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
+    ap.add_argument("--sport", default="NHL", choices=sorted(SPORTS))
+    ap.add_argument("--start", default=None)
+    ap.add_argument("--end", default=None, help="default: yesterday")
+    ap.add_argument("--prefix", default=None)
+    ap.add_argument("--delay", type=float, default=0.8, help="seconds between offer pages")
+    ap.add_argument("--market-sleep", type=float, default=0.8)
+    ap.add_argument("--date-sleep", type=float, default=1.5)
+    ap.add_argument("--max-dates", type=int, default=0)
+    ap.add_argument("--oldest-first", action="store_true")
+    a = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
+    end = a.end or (_date.today() - timedelta(days=1)).isoformat()
+    st = crawl(a.sport, a.start or SPORTS[a.sport]["start"], end, a.prefix, a.delay, a.market_sleep, a.date_sleep,
+               a.max_dates, not a.oldest_first)
+    if st["blocked"]:
+        return 3
+    return 1 if (st["errors"] or st["aborted"]) else 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nhl/game/market_eval.py (+551/-23)

```diff
diff --git a/nhl/game/market_eval.py b/nhl/game/market_eval.py
index 28ea883..3c932e7 100644
--- a/nhl/game/market_eval.py
+++ b/nhl/game/market_eval.py
@@ -1,13 +1,22 @@
-"""NHL game engine vs the market: NOT RUNNABLE on historical data, by design, until closing odds exist.
+"""Walk-forward score of the NHL game engine (nhl.game: Kalman ratings + goalie GSAx + team profiles -> Dixon-Coles / ENG score
+matrix) against BettingPros CLOSING quotes (Odds/bettingpros_nhl_games/{moneyline,spread,total}/{day}.parquet, banked by
+mlb_core.odds.bettingpros_games). `spread` is the puck line.
 
-There is no historical NHL moneyline / puck line / total source in this repo or the bucket (checked 2026-11-04):
-Odds/bettingpros_nhl/ holds player props only, ParlayAPI's game-line archive is ~168 h deep with "nearly empty" NHL
-(docs/solutions/integration-issues/parlayapi-historical-archive-window.md), and BettingPros never quotes Pinnacle.
-Scoring the engine against its OWN outcomes (nhl.game.evaluate) measures calibration, not edge.
+Per game the market is: real-sportsbook quotes (book_kind == "book": no Consensus pseudo-book, DFS, exchanges or opening
+rows), main lines only, last-change stamp NOT AFTER 10 minutes past the scheduled puck drop (an in-play re-post is dropped,
+never used as the close), >= 3 books quoting the SAME line with both sides; p_mkt = the median across those books of each
+book's proportionally de-vigged probability; median / best price = across the same books.
 
-What works today: score any odds table you supply, e.g. one built from the banked forward feed
-(OddsAccum/icehockey_nhl/raw/{day}/game_lines_{HHMM}.json) once enough days exist. Required columns are the ones
-mlb_core.eval.market_scoring documents (date, p_model, p_mkt, y, optional prices):
+The replay predicts a whole game day BEFORE any of that day's results are fed to the ratings (so a late game's result can never
+inform an early game's price; `tests/test_nhl_market_eval.py` pins that by scrambling results on / after day t and
+checking day t's predictions do not move). The engine is replayed as the daily runner builds it: every game in the team box
+master (preseason included), goalie GSAx from the goalie master filtered to dates strictly before the game, unconfirmed
+starters. `ARI` is not in `nhl.config.TEAMS`, so the deployed engine raises on Coyotes games and skips them in the Kalman
+update; the default replay reproduces that (`--ari-as-uta` replays them as UTA instead, a sensitivity run).
 
-    python -m nhl.game.market_eval --events events.csv --out report.md
+    GCS_BUCKET=<bucket> python -m nhl.game.market_eval --out docs/analysis/nhl_game_market_eval.md
+    python -m nhl.game.market_eval --local-dir <copy of Odds/bettingpros_nhl_games> --nhl-dir <copy of NHL masters>
+    python -m nhl.game.market_eval --events events.csv --out report.md          # any prebuilt events table
+
+UNVALIDATED research tool; nothing here is an adoption decision.
 """
@@ -16,5 +25,7 @@ from __future__ import annotations
 import argparse
-import sys
-from typing import List, Optional
+import logging
+import os
+from typing import Dict, List, Optional, Tuple
 
+import numpy as np
 import pandas as pd
@@ -22,4 +33,500 @@ import pandas as pd
 from mlb_core.eval import market_scoring as ms
+from mlb_core.odds import bettingpros_games as bg
+from nhl.config import GAMES_MASTER, GOALIE_BOX_MASTER, TEAM_BOX_MASTER
+from nhl.props.history import canon_team
+
+log = logging.getLogger("nhl.game.market_eval")
 
+PREFIX = bg.default_prefix("NHL")
+MIN_BOOKS = 3
 MIN_EVENTS = 200
+MATCH_WINDOW_H = 6.0              # BettingPros `scheduled` vs the schedule's start_utc
+SCORED_SEASON_TYPES = ("REG", "PST", "POST")     # BettingPros labels the playoffs PST (seen 2026-06); preseason is never scored
+MARKET_LABELS = {"moneyline": "NHL moneyline (home wins)", "spread": "NHL puck line (home covers)",
+                 "total": "NHL total (over, shootout excluded)"}
+
+
+# ----------------------------------------------------------------------------------------------------- team codes / events
+def to_et_date(scheduled) -> pd.Series:
+    return pd.to_datetime(scheduled, utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
+
+
+def event_table(q: pd.DataFrame) -> pd.DataFrame:
+    """One row per BettingPros event with the games-master tricodes (`home`, `away`). A code that survives canonicalisation
+    unchanged and is not a 3-letter master code stays as is; the matcher counts it as `bad_code`."""
+    ev = (q.sort_values("date").groupby("event_id")[["scheduled", "season_type", "event_status", "home", "away"]].last()
+          .reset_index())
+    ev["date_et"] = to_et_date(ev["scheduled"])
+    ev["home_bp"], ev["away_bp"] = ev["home"], ev["away"]
+    ev["home"] = [canon_team(c, d) for c, d in zip(ev["home_bp"], ev["date_et"])]
+    ev["away"] = [canon_team(c, d) for c, d in zip(ev["away_bp"], ev["date_et"])]
+    return ev
+
+
+def match_to_games(ev: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
+    """Attach `game_id`, `season_year`, `date` (the schedule's local day), the result columns and `dt_min` (BettingPros
+    scheduled minus the schedule's start, minutes). Pairs on (home, away) tricodes and takes the NEAREST start within
+    MATCH_WINDOW_H, so two meetings of the same pair inside two days cannot be crossed. Adds `unmatched` = '' or a reason."""
+    g = games[games["game_type"].isin([2, 3])][["game_id", "season_year", "game_type", "date", "start_utc", "home_abbr",
+                                                "away_abbr", "home_score", "away_score", "home_goals_ex_so",
+                                                "away_goals_ex_so", "last_period_type"]].copy()
+    g["start_ts"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
+    e = ev.copy()
+    e["sched_ts"] = pd.to_datetime(e["scheduled"], utc=True, errors="coerce")
+    m = e.merge(g, left_on=["home", "away"], right_on=["home_abbr", "away_abbr"], how="left", suffixes=("", "_g"))
+    m["dt_min"] = (m["sched_ts"] - m["start_ts"]).dt.total_seconds() / 60.0
+    m["abs_dt"] = m["dt_min"].abs()
+    m = m.sort_values(["event_id", "abs_dt"], na_position="last").drop_duplicates("event_id", keep="first")
+    ok = m["game_id"].notna() & (m["abs_dt"] <= MATCH_WINDOW_H * 60.0)
+    known = set(g["home_abbr"]) | set(g["away_abbr"])
+    m["unmatched"] = np.where(ok, "", np.where(~m["home"].isin(known) | ~m["away"].isin(known), "bad_code", "no_game"))
+    m.loc[~ok, ["game_id", "season_year", "date"]] = np.nan
+    return m.drop(columns=["start_ts", "sched_ts", "home_abbr", "away_abbr"]).reset_index(drop=True)
+
+
+# ----------------------------------------------------------------------------------------------------- consensus
+def _pairs(c: pd.DataFrame, market: str) -> pd.DataFrame:
+    """One row per (event, book, line) with side-a / side-b American odds; the away side of a puck line is re-keyed onto the
+    HOME handicap (away +1.5 == home -1.5) so the two sides pair. a = home (or over), b = away (or under)."""
+    d = c[c["market"] == market].copy()
+    if d.empty:
+        return pd.DataFrame(columns=["event_id", "book_id", "line", "a", "b"])
+    if market == "spread":
+        d["lk"] = np.where(d["side"] == "home", d["line"], -d["line"])
+    elif market == "total":
+        d["lk"] = d["line"]
+    else:
+        d["lk"] = 0.0
+    a_side, b_side = ("over", "under") if market == "total" else ("home", "away")
+    d = d[d["side"].isin([a_side, b_side])]
+    d["odds"] = d["odds"].astype(float)
+    piv = d.pivot_table(index=["event_id", "book_id", "lk"], columns="side", values="odds", aggfunc="last")
+    if a_side not in piv or b_side not in piv:
+        return pd.DataFrame(columns=["event_id", "book_id", "line", "a", "b"])
+    piv = piv[[a_side, b_side]].dropna().reset_index()
+    piv.columns = ["event_id", "book_id", "line", "a", "b"]
+    return piv
+
+
+def _modal_line(lines: pd.Series, market: str) -> float:
+    vc = lines.value_counts()
+    top = vc[vc == vc.max()].index.values.astype(float)
+    if market == "spread":
+        return float(top[np.argmin(np.abs(top))])
+    return float(top[np.argmin(np.abs(top - lines.median()))])
+
+
+def consensus(c: pd.DataFrame, min_books: int = MIN_BOOKS) -> pd.DataFrame:
+    """Per (event, market): modal line, median de-vigged P(a), median / best decimal prices per side, n books. `c` = the output
+    of bettingpros_games.close_quotes. Wide rows, one per (event_id, market)."""
+    rows = []
+    for market in bg.MARKETS:
+        pr = _pairs(c, market)
+        for eid, g in pr.groupby("event_id"):
+            line = _modal_line(g["line"], market) if market != "moneyline" else 0.0
+            g = g[g["line"] == line] if market != "moneyline" else g
+            if len(g) < min_books:
+                continue
+            pa = [ms.devig_pair(a, b)[0] for a, b in zip(g["a"], g["b"])]
+            da = [ms.american_to_decimal_safe(x) for x in g["a"]]
+            db = [ms.american_to_decimal_safe(x) for x in g["b"]]
+            rows.append({"event_id": eid, "market": market, "line": line if market != "moneyline" else np.nan,
+                         "p_mkt": float(np.median(pa)), "dec_a_med": float(np.median(da)), "dec_b_med": float(np.median(db)),
+                         "dec_a_best": float(max(da)), "dec_b_best": float(max(db)), "n_books": int(len(g)),
+                         "book_ids": ",".join(str(int(b)) for b in sorted(g["book_id"]))})
+    return pd.DataFrame(rows)
+
+
+def opening_pairs(q: pd.DataFrame, max_gap_s: float = 120.0) -> pd.DataFrame:
+    """The opening quote as a PAIR: BettingPros stores one opening line per side, and only the rows where both sides name the
+    same book and were created within `max_gap_s` seconds are an actual two-sided open. Spread: home line L, away -L must agree."""
+    o = q[q["is_open"].astype(bool)].copy()
+    if o.empty:
+        return pd.DataFrame(columns=["event_id", "market", "open_book_id", "line_open", "dec_a_open", "dec_b_open"])
+    o["ts"] = pd.to_datetime(o["updated"], errors="coerce")
+    o = o[o["ts"] <= pd.to_datetime(o["scheduled"], errors="coerce")]      # an "opening" quote stamped after the drop is not an open
+    out = []
+    for market in bg.MARKETS:
+        d = o[o["market"] == market]
+        a_side, b_side = ("over", "under") if market == "total" else ("home", "away")
+        a = d[d["side"] == a_side].drop_duplicates(["event_id"], keep="last")
+        b = d[d["side"] == b_side].drop_duplicates(["event_id"], keep="last")
+        j = a.merge(b, on="event_id", suffixes=("_a", "_b"))
+        j = j[(j["book_id_a"] == j["book_id_b"]) & ((j["ts_a"] - j["ts_b"]).abs().dt.total_seconds() <= max_gap_s)]
+        if market == "spread":
+            j = j[(j["line_a"] + j["line_b"]).abs() < 1e-9]
+        elif market == "total":
+            j = j[(j["line_a"] - j["line_b"]).abs() < 1e-9]
+        for r in j.itertuples(index=False):
+            out.append({"event_id": r.event_id, "market": market, "open_book_id": int(r.book_id_a),
+                        "line_open": float(r.line_a) if market != "moneyline" else np.nan,
+                        "dec_a_open": ms.american_to_decimal_safe(r.odds_a), "dec_b_open": ms.american_to_decimal_safe(r.odds_b),
+                        "open_ts": r.ts_a})
+    return pd.DataFrame(out)
+
+
+# ----------------------------------------------------------------------------------------------------- masters / replay
+def load_masters(nhl_dir: Optional[str] = None) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
+    """(games_master, team_boxscores_master, goalie_boxscores_master). nhl_dir = a local copy of the NHL/ prefix."""
+    if nhl_dir:
+        rd = lambda k: pd.read_csv(os.path.join(nhl_dir, os.path.basename(k)))   # noqa: E731
+    else:
+        from mlb_core import storage
+        rd = storage.read_csv
+    return rd(GAMES_MASTER), rd(TEAM_BOX_MASTER), rd(GOALIE_BOX_MASTER)
+
+
+def _remap_ari(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
+    df = df.copy()
+    for c in cols:
+        if c in df:
+            df[c] = df[c].replace({"ARI": "UTA"})
+    return df
+
+
+def replay(team_box: pd.DataFrame, goalies: pd.DataFrame, lines: Dict[str, dict], ari_as_uta: bool = False,
+           min_date: Optional[str] = None) -> pd.DataFrame:
+    """Day-batched walk-forward replay. `lines` = {game_id: {"spread": home handicap or None, "total": line or None}}: a game is
+    priced only if it is in `lines` (every game still updates the ratings). Returns one row per priced game:
+    game_id, date, home, away, p_home_ml, p_home_cover (at lines[...]["spread"]), p_over (at ...["total"]), lam_h, lam_a.
+    The prediction for day t is computed BEFORE any game of day t is fed to Kalman / the feature store."""
+    from nhl.game.features import FeatureStore, build_team_game_stats_from_raw
+    from nhl.game.goalie_model import build_goalie_tracker_from_df
+    from nhl.game.kalman_ratings import KalmanTeamTracker
+    from nhl.game.matrix_pricer import DistributionalNHLMatrixEngine
+
+    if ari_as_uta:
+        team_box = _remap_ari(team_box, ["team_abbr", "opp_abbr"])
+        goalies = _remap_ari(goalies, ["team_abbr"])
+    stats = build_team_game_stats_from_raw(team_box)
+    by_game: Dict[str, Dict[str, object]] = {}
+    for s in stats:
+        by_game.setdefault(s.game_id, {})["home" if s.is_home else "away"] = s
+    by_date: Dict[str, List[str]] = {}
+    for gid, sides in by_game.items():
+        if "home" in sides and "away" in sides:
+            by_date.setdefault(sides["home"].game_date, []).append(gid)
+
+    kalman, store, engine = KalmanTeamTracker(), FeatureStore(), DistributionalNHLMatrixEngine()
+    tracker = build_goalie_tracker_from_df(goalies)
+    out: List[dict] = []
+    skipped = {"unknown_team": 0}
+    for d in sorted(by_date):
+        gids = sorted(by_date[d])
+        kalman.roll_season(d)
+        for gid in gids:                                            # 1. every prediction of the day, results not yet seen
+            if gid not in lines or (min_date and d < min_date):
+                continue
+            h, a = by_game[gid]["home"], by_game[gid]["away"]
+            try:
+                kp = kalman.predict_game(h.team, a.team, d)
+            except ValueError:                                      # `ARI` as deployed
+                skipped["unknown_team"] += 1
+                continue
+            hp, ap = tracker.project_team_goalie(h.team, d), tracker.project_team_goalie(a.team, d)
+            mu = store.build_matchup_features(h.team, a.team, d, home_goalie_gsax_60=hp.projected_gsax_60,
+                                              away_goalie_gsax_60=ap.projected_gsax_60)
+            lh, la = engine.compute_scoring_rates(kp, mu)
+            m = engine.compute_score_matrix(lh, la)
+            ln = lines[gid]
+            sp, tot = ln.get("spread"), ln.get("total")
+            out.append({"game_id": gid, "date": d, "home": h.team, "away": a.team, "lam_h": lh, "lam_a": la,
+                        "p_home_ml": float(m.p_home_ml),
+                        "p_home_cover": float(m.puck_line_two_way(float(sp))[0]) if sp is not None and not pd.isna(sp) else np.nan,
+                        "p_over": float(m.total(float(tot))[3]) if tot is not None and not pd.isna(tot) else np.nan})
+        for gid in gids:                                            # 2. only now feed the day's results
+            h, a = by_game[gid]["home"], by_game[gid]["away"]
+            kalman.update_game(home=h.team, away=h.opp, home_goals=h.goals, away_goals=h.goals_against, home_sog=h.sog,
+                               away_sog=h.shots_against, minutes=h.minutes, game_date=d)
+            store.add_game_stat(h)
+            store.add_game_stat(a)
+    res = pd.DataFrame(out)
+    res.attrs["skipped"] = skipped
+    return res
+
+
+# ----------------------------------------------------------------------------------------------------- events + report
+def build_events(pred: pd.DataFrame, games: pd.DataFrame, cons: pd.DataFrame, evm: pd.DataFrame,
+                 opens: Optional[pd.DataFrame] = None) -> Dict[str, pd.DataFrame]:
+    """Per market, the table market_scoring wants: date, p_model, p_mkt, y, prices, plus season / n_books / line columns.
+    Outcomes: moneyline = final score incl. OT / shootout; puck line = final-score margin (a shootout win is a 1-goal margin);
+    total = goals EXCLUDING the shootout. Pushes (total on an integer line) are dropped."""
+    res = games.set_index("game_id")
+    link = evm[evm["unmatched"] == ""][["event_id", "game_id", "season_year"]]
+    link = link.assign(game_id=link["game_id"].astype(np.int64).astype(str))
+    pred = pred.assign(game_id=pred["game_id"].astype(str))
+    res.index = res.index.astype(str)
+    out: Dict[str, pd.DataFrame] = {}
+    for market in bg.MARKETS:
+        c = cons[cons["market"] == market].merge(link, on="event_id").merge(pred, on="game_id")
+        if opens is not None and len(opens):
+            c = c.merge(opens[opens["market"] == market].drop(columns=["market"]), on="event_id", how="left")
+        rows = []
+        for r in c.itertuples(index=False):
+            g = res.loc[r.game_id]
+            hs, as_ = float(g["home_score"]), float(g["away_score"])
+            hx, ax = float(g["home_goals_ex_so"]), float(g["away_goals_ex_so"])
+            if market == "moneyline":
+                p, y = r.p_home_ml, int(hs > as_)
+            elif market == "spread":
+                p = r.p_home_cover
+                m = (hs - as_) + r.line
+                y = None if abs(m) < 1e-9 else int(m > 0)
+            else:
+                p = r.p_over
+                m = (hx + ax) - r.line
+                y = None if abs(m) < 1e-9 else int(m > 0)
+            if y is None or p is None or pd.isna(p):
+                continue
+            row = {"date": r.date, "season": int(r.season_year), "game_id": r.game_id, "event_id": r.event_id, "p_model": float(p),
+                   "p_mkt": r.p_mkt, "y": y, "line": r.line, "n_books": r.n_books, "dec_a_med": r.dec_a_med,
+                   "dec_b_med": r.dec_b_med, "dec_a_best": r.dec_a_best, "dec_b_best": r.dec_b_best}
+            if hasattr(r, "dec_a_open") and not pd.isna(getattr(r, "dec_a_open")):
+                row.update({"dec_a_open": r.dec_a_open, "dec_b_open": r.dec_b_open,
+                            "line_open": r.line_open if market != "moneyline" else np.nan,
+                            "line_close": r.line if market != "moneyline" else np.nan, "open_book_id": r.open_book_id})
+            rows.append(row)
+        out[market] = pd.DataFrame(rows)
+    return out
+
+
+def per_season(ev: pd.DataFrame) -> pd.DataFrame:
+    rows = []
+    for s, g in ev.groupby("season"):
+        ll = ms.paired_logloss(g)
+        bl = ms.blend_weight(g) if len(g) >= 60 else {"c_model": float("nan"), "z_c": float("nan")}
+        rows.append({"season": int(s), "n": int(len(g)), "ll_gain": ll["mean"], "z": ll["z"], "c": bl["c_model"], "z_c": bl["z_c"]})
+    return pd.DataFrame(rows)
+
+
+def report_markdown(events: Dict[str, pd.DataFrame], extra: str = "", close: Optional[pd.DataFrame] = None) -> str:
+    lines = ["## NHL game engine vs BettingPros closing quotes", ""]
+    if extra:
+        lines += [extra, ""]
+    for market, ev in events.items():
+        name = MARKET_LABELS[market]
+        if len(ev) < 30:
+            lines += [f"### {name}: n={len(ev)} (too few)", ""]
+            continue
+        lines += [ms.render_markdown(ms.score_market(ev, name))]
+        if close is not None:
+            sb = same_book_clv(ev, close, market)
+            if sb.get("n"):
+                m, c, d = sb["model"], sb["control"], sb["diff"]
+                lines.append(f"- SAME-BOOK open-to-close price CLV (opening book vs its own close, identical line, n={sb['n']}): "
+                             f"model side {m['mean']:+.3%} (z {m['z']:+.2f}), no-model control (both sides) {c['mean']:+.3%} "
+                             f"(z {c['z']:+.2f}), model minus control {d['mean']:+.3%} (z {d['z']:+.2f})")
+                ro = sb["roi_open"]
+                big = (f"; model-minus-control on the {ro['n_big']} games with a >= 4% model-market gap "
+                       f"{ro['diff_big']['mean']:+.2%} (z {ro['diff_big']['z']:+.2f})") if ro["diff_big"].get("mean") is not None else ""
+                lines.append(f"  - REALISED ROI at the opening price (same book, same line, flat 1u): model side {ro['model']['mean']:+.2%} "
+                             f"(se {ro['model']['se']:.2%}), both sides blind {ro['control']['mean']:+.2%}, model minus control "
+                             f"{ro['diff']['mean']:+.2%} (z {ro['diff']['z']:+.2f}){big}")
+                side_a = "over" if market == "total" else "home"
+                side_b = "under" if market == "total" else "away"
+                lines.append(f"  - by side: the model leans {side_a} in {sb['share_on_a']:.0%} of games; average open-to-close drift of the "
+                             f"{side_a} price {sb['drift_a']:+.3%}, of the {side_b} price {sb['drift_b']:+.3%}; model CLV when it leans "
+                             f"{side_a} {sb['model_when_a']:+.3%}, when it leans {side_b} {sb['model_when_b']:+.3%}")
+        vo = vs_open(ev, market)
+        if vo.get("open"):
+            lines.append(f"- model vs the OPENING line on the same {vo['n']} events: paired gain vs open {vo['open']['mean']:+.4f} "
+                         f"(z {vo['open']['z']:+.2f}), vs close {vo['close']['mean']:+.4f} (z {vo['close']['z']:+.2f})  [positive = model better]")
+        lines.append("")
+        ps = per_season(ev)
+        lines += ["per season (paired log-loss gain, positive = model better; c = blend weight on model - market):", "",
+                  "| season | n | gain | z | c | z_c |", "|---|---|---|---|---|---|"]
+        lines += [f"| {r.season}-{str(r.season + 1)[2:]} | {r.n} | {r.ll_gain:+.4f} | {r.z:+.2f} | {r.c:+.3f} | {r.z_c:+.2f} |"
+                  for r in ps.itertuples()]
+        lines.append("")
+    return "\n".join(lines)
+
+
+def same_book_clv(ev: pd.DataFrame, close: pd.DataFrame, market: str) -> Dict[str, dict]:
+    """Open-to-close price CLV against the SAME book's close on the IDENTICAL line. The harness's `clv_price` compares one
+    book's opening price with the cross-book MEDIAN close, which mixes book-to-book price differences into the number, so this
+    pairs the opening book with its own last pre-drop quote. Returns clustered stats for the model's side, for the no-model
+    control (mean of both sides: what the open-to-close drift is worth with no view at all) and for their paired difference.
+    The opening quote is one book's first post, an entry that is only hypothetical: it is not a price anyone could have taken
+    at a time the model had run."""
+    if "open_book_id" not in ev.columns or "event_id" not in ev.columns:
+        return {"n": 0}
+    e = ev.dropna(subset=["dec_a_open", "dec_b_open"]).copy()
+    if market != "moneyline":
+        e = e[e["line_open"] == e["line_close"]]
+    if e.empty:
+        return {"n": 0}
+    e["lk"] = 0.0 if market == "moneyline" else e["line_open"].astype(float)
+    pr = _pairs(close, market).rename(columns={"book_id": "open_book_id", "line": "lk", "a": "a_close", "b": "b_close"})
+    pr["event_id"] = pr["event_id"].astype("int64")
+    pr["open_book_id"] = pr["open_book_id"].astype("int64")
+    e["event_id"] = e["event_id"].astype("int64")
+    e["open_book_id"] = e["open_book_id"].astype("int64")
+    j = e.merge(pr, on=["event_id", "open_book_id", "lk"])
+    if j.empty:
+        return {"n": 0}
+    ca = j["a_close"].map(ms.american_to_decimal_safe)
+    cb = j["b_close"].map(ms.american_to_decimal_safe)
+    clv_a, clv_b = j["dec_a_open"] / ca - 1.0, j["dec_b_open"] / cb - 1.0
+    model = np.where(j["p_model"] > j["p_mkt"], clv_a, clv_b)
+    control = (clv_a + clv_b) / 2.0
+    on_a = (j["p_model"] > j["p_mkt"]).to_numpy()
+    # Realised flat-stake ROI of taking the opening price on the model's side vs both sides blind (same book, same line)
+    y = j["y"].to_numpy(dtype=float)
+    roi_a, roi_b = y * j["dec_a_open"].to_numpy(dtype=float) - 1.0, (1.0 - y) * j["dec_b_open"].to_numpy(dtype=float) - 1.0
+    roi_model = np.where(on_a, roi_a, roi_b)
+    roi_ctrl = (roi_a + roi_b) / 2.0
+    edge = (j["p_model"] - j["p_mkt"]).abs().to_numpy()
+    big = edge >= 0.04
+    roi = {"n_big": int(big.sum()),
+           "model": ms.clustered_mean(roi_model, j["date"]), "control": ms.clustered_mean(roi_ctrl, j["date"]),
+           "diff": ms.clustered_mean(roi_model - roi_ctrl, j["date"]),
+           "model_big": ms.clustered_mean(roi_model[big], j["date"].to_numpy()[big]) if big.sum() > 30 else {"n": int(big.sum())},
+           "diff_big": ms.clustered_mean((roi_model - roi_ctrl)[big], j["date"].to_numpy()[big]) if big.sum() > 30 else {"n": int(big.sum())}}
+    # A model that simply leans the side the market drifts toward (e.g. overs) earns "CLV" with no skill: show the drift by side
+    return {"n": int(len(j)), "model": ms.clustered_mean(model, j["date"]), "control": ms.clustered_mean(control, j["date"]),
+            "diff": ms.clustered_mean(model - control, j["date"]), "roi_open": roi, "share_on_a": float(on_a.mean()),
+            "drift_a": float(clv_a.mean()), "drift_b": float(clv_b.mean()),
+            "model_when_a": float(clv_a[on_a].mean()) if on_a.any() else float("nan"),
+            "model_when_b": float(clv_b[~on_a].mean()) if (~on_a).any() else float("nan")}
+
+
+def vs_open(ev: pd.DataFrame, market: str) -> Dict[str, object]:
+    """Model vs the OPENING line on the events with a two-sided open at the same line as the close: does the model beat the
+    first post even though it loses to the close? p_open = the opening book's proportionally de-vigged probability (one book,
+    so noisier than the cross-book close; the close is scored on the same events for a like-for-like gap)."""
+    if "dec_a_open" not in ev.columns:
+        return {"n": 0}
+    e = ev.dropna(subset=["dec_a_open", "dec_b_open"]).copy()
+    if market != "moneyline":
+        e = e[e["line_open"] == e["line_close"]]
+    if len(e) < 30:
+        return {"n": int(len(e))}
+    ia, ib = 1.0 / e["dec_a_open"], 1.0 / e["dec_b_open"]
+    e["p_open"] = ia / (ia + ib)
+    out = {"n": int(len(e))}
+    for name, other in (("open", "p_open"), ("close", "p_mkt")):
+        d = e.assign(p_mkt=e[other])
+        out[name] = ms.paired_logloss(d)
+    return out
+
+
+def coverage_lines(ctx: dict) -> List[str]:
+    """What a reader needs to judge the closes: how stale the last-change stamps are, how many books, how much was dropped."""
+    c = ctx["close"]
+    if c.empty:
+        return []
+    g = -c["gap_min"]
+    out = [f"- close quotes used: {len(c)} real-book rows; last change vs puck drop: median {g.median():.0f} min before, "
+           f"{(g <= 60).mean():.0%} within 1 h, {(g <= 360).mean():.0%} within 6 h, {(g > 1440).mean():.1%} more than a day stale"]
+    cons = ctx["cons"]
+    if len(cons):
+        nb = cons.groupby("market")["n_books"].agg(["median", "min", "max"])
+        out.append("- books on the modal line per game (median / min / max): " + "; ".join(
+            f"{m} {int(r['median'])}/{int(r['min'])}/{int(r['max'])}" for m, r in nb.iterrows()))
+    return out
+
+
+
+def run(local_dir: Optional[str] = None, nhl_dir: Optional[str] = None, ari_as_uta: bool = False, fresh_hours: Optional[float] = None,
+        min_books: int = MIN_BOOKS, since: Optional[str] = None,
+        exclude_book_ids: Optional[List[int]] = None) -> Tuple[Dict[str, pd.DataFrame], dict]:
+    """Everything end to end. Returns ({market: events table}, context for the report)."""
+    raw = bg.read_raw("NHL", local_dir=local_dir, start=since)
+    q_all = bg.dedupe(raw)
+    q = q_all[q_all["season_type"].isin(SCORED_SEASON_TYPES)]
+    c = bg.close_quotes(q)
+    c_all = c
+    if fresh_hours is not None:
+        c = c[c["gap_min"] >= -60.0 * fresh_hours]
+    if exclude_book_ids:
+        c = c[~c["book_id"].isin(list(exclude_book_ids))]
+    cons = consensus(c, min_books)
+    opens = opening_pairs(q)
+    ev = event_table(q)
+    games, team_box, goalies = load_masters(nhl_dir)
+    evm = match_to_games(ev, games)
+    ok = evm[evm["unmatched"] == ""]
+    cons_ok = cons[cons["event_id"].isin(ok["event_id"])]
+    gid_of = dict(zip(ok["event_id"], ok["game_id"].astype(np.int64).astype(str)))
+    lines: Dict[str, dict] = {}
+    for r in cons_ok.itertuples(index=False):
+        lines.setdefault(gid_of[r.event_id], {})
+        if r.market == "spread":
+            lines[gid_of[r.event_id]]["spread"] = r.line
+        elif r.market == "total":
+            lines[gid_of[r.event_id]]["total"] = r.line
+        else:
+            lines[gid_of[r.event_id]]["ml"] = True
+    team_box = team_box.assign(game_id=team_box["game_id"].astype(str))
+    pred = replay(team_box, goalies, lines, ari_as_uta=ari_as_uta, min_date=since)
+    games = games.assign(game_id=games["game_id"].astype(str))
+    events = build_events(pred, games, cons_ok, evm, opens)
+    ctx = {"n_bp_events": int(len(ev)), "unmatched": evm["unmatched"].value_counts().to_dict(), "skipped": pred.attrs.get("skipped", {}),
+           "close": c, "cons": cons_ok, "evm": evm, "pred": pred, "raw_rows": int(len(raw)), "q_all": q_all, "q": q,
+           "games": games, "close_unfiltered": c_all}
+    return events, ctx
+
+
+def validation_lines(ctx: dict) -> List[str]:
+    """Data-quality checks on the banked quotes and the join; every count here is a fact about the data, not a model result."""
+    q_all, q, evm, games, c = ctx["q_all"], ctx["q"], ctx["evm"], ctx["games"], ctx["close_unfiltered"]
+    out = ["## Validation", "", f"- rows read {ctx['raw_rows']}, after de-duplication {len(q_all)} "
+           f"({ctx['raw_rows'] - len(q_all)} duplicate quote rows removed: one event sits under two adjacent date partitions)"]
+    st = q_all.drop_duplicates("event_id")
+    out.append(f"- events by season_type: {st['season_type'].value_counts().to_dict()}; by status: {st['event_status'].value_counts().to_dict()}")
+    key = ["market", "event_id", "side", "book_id", "line", "is_open"]
+    out.append(f"- duplicate quote keys after de-duplication: {int(q_all.duplicated(key).sum())}; (event, market, side, book) with more than "
+               f"one quoted line: {int((q_all[~q_all['is_open'].astype(bool)].groupby(['market', 'event_id', 'side', 'book_id']).size() > 1).sum())}")
+    # tricodes
+    codes = sorted(set(evm["home_bp"]) | set(evm["away_bp"]))
+    mapped = {k: v for k, v in zip(pd.concat([evm["home_bp"], evm["away_bp"]]), pd.concat([evm["home"], evm["away"]])) if k != v}
+    known = set(games["home_abbr"]) | set(games["away_abbr"])
+    bad = sorted({v for v in set(evm["home"]) | set(evm["away"]) if v not in known})
+    out.append(f"- BettingPros tricodes seen: {len(codes)}; renamed to the schedule's: {dict(sorted(mapped.items()))}; "
+               f"codes not in the schedule after mapping: {bad}")
+    um = evm["unmatched"].value_counts().to_dict()
+    ok = evm[evm["unmatched"] == ""]
+    dt = ok["dt_min"]
+    out.append(f"- events matched to a schedule game: {len(ok)} of {len(evm)} (unmatched: { {k: v for k, v in um.items() if k} }); "
+               f"BettingPros scheduled minus schedule start: median {dt.median():+.0f} min, p1 {dt.quantile(.01):+.0f}, p99 {dt.quantile(.99):+.0f}, "
+               f"max |{dt.abs().max():.0f}| min")
+    dup_games = ok[ok.duplicated("game_id", keep=False)]
+    out.append(f"- schedule games matched by more than one BettingPros event: {dup_games['game_id'].nunique()}")
+    # coverage per season
+    g = games[games["game_type"].isin([2, 3])]
+    g = g[g["date"] >= (q_all["scheduled"].min()[:10] if len(q_all) else "9999")]
+    ms_ = ctx["cons"].merge(ok[["event_id", "season_year"]], on="event_id")
+    rows = []
+    for s, gg in g.groupby("season_year"):
+        e = ok[ok["season_year"] == s]
+        r = {"season": f"{int(s)}-{str(int(s) + 1)[2:]}", "schedule_games": len(gg), "bp_events_matched": len(e),
+             "coverage": f"{len(e) / len(gg):.1%}"}
+        for m in bg.MARKETS:
+            r[f"{m}_3books"] = int((ms_[(ms_["season_year"] == s) & (ms_["market"] == m)]["event_id"].nunique()))
+        rows.append(r)
+    if rows:
+        cols = list(rows[0])
+        out += ["", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
+        out += ["| " + " | ".join(str(r[c_]) for c_ in cols) + " |" for r in rows]
+    # per-book coverage: share of matched events with a close quote from the book, by market
+    if len(c):
+        cc = c[c["event_id"].isin(ok["event_id"])].merge(ok[["event_id", "season_year"]], on="event_id")
+        n_ev = ok.groupby("season_year")["event_id"].nunique()
+        tab = (cc.drop_duplicates(["market", "event_id", "book"]).groupby(["season_year", "market", "book"])["event_id"].nunique()
+               .reset_index())
+        tab["share"] = tab.apply(lambda r: r["event_id"] / n_ev[r["season_year"]], axis=1)
+        pv = tab.pivot_table(index="book", columns=["market", "season_year"], values="share")
+        out += ["", "per-book share of matched events with a pre-drop close quote (moneyline / puck line / total, by season start year):", ""]
+        cols = list(pv.columns)
+        out += ["| book | " + " | ".join(f"{m[:2]} {int(s)}" for m, s in cols) + " |", "|---|" + "---|" * len(cols)]
+        out += [f"| {b} | " + " | ".join("-" if pd.isna(v) else f"{v:.0%}" for v in row) + " |" for b, row in pv.iterrows()]
+    # leakage invariants
+    real = q[(q["book_kind"] == "book") & (~q["is_open"].astype(bool))]
+    gap = (pd.to_datetime(real["updated"], errors="coerce") - pd.to_datetime(real["scheduled"], errors="coerce")).dt.total_seconds() / 60.0
+    op = q[q["is_open"].astype(bool)]
+    ogap = (pd.to_datetime(op["updated"], errors="coerce") - pd.to_datetime(op["scheduled"], errors="coerce")).dt.total_seconds() / 60.0
+    out += ["", f"- leakage invariants: max (last-change stamp minus scheduled start) among close quotes = {c['gap_min'].max():+.1f} min "
+            f"(grace {bg.GRACE_MIN:.0f}); real-book quotes dropped as in-play re-posts = {int((gap > bg.GRACE_MIN).sum())} of {len(real)}, "
+            f"unparseable stamps dropped = {int(gap.isna().sum())}; opening quotes created after the drop = {int((ogap > 0).sum())} of {len(op)}"]
+    return out
 
@@ -27,19 +534,40 @@ MIN_EVENTS = 200
 def main(argv: Optional[List[str]] = None) -> int:
-    ap = argparse.ArgumentParser(description="Score an NHL events table against the market")
-    ap.add_argument("--events", default=None, help="CSV with date,p_model,p_mkt,y[,dec_* prices]")
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("--events", default=None, help="CSV with date,p_model,p_mkt,y[,dec_* prices] (score a prebuilt table)")
     ap.add_argument("--market", default="nhl game line")
+    ap.add_argument("--local-dir", default=None, help="local copy of Odds/bettingpros_nhl_games (moneyline/ spread/ total/)")
+    ap.add_argument("--nhl-dir", default=None, help="local copy of the NHL/ masters (games, team box, goalie box CSVs)")
+    ap.add_argument("--ari-as-uta", action="store_true")
+    ap.add_argument("--fresh-hours", type=float, default=None, help="only quotes last changed within this many hours of puck drop")
+    ap.add_argument("--min-books", type=int, default=MIN_BOOKS)
+    ap.add_argument("--exclude-book-ids", default="", help="comma list of BettingPros book ids to drop from the close (39 = Fliff)")
+    ap.add_argument("--since", default=None, help="first game day to price (history before it still trains the ratings)")
+    ap.add_argument("--validate", action="store_true", help="append the data-quality / coverage / join validation section")
+    ap.add_argument("--save-events", default=None, help="directory to write the per-market events tables (CSV)")
     ap.add_argument("--out", default=None)
     args = ap.parse_args(argv)
-    if not args.events:
-        print("No NHL historical game-line odds exist to score against (see this module's docstring). Bank the forward "
-              "feed and pass --events.", file=sys.stderr)
-        return 2
-    ev = pd.read_csv(args.events)
-    if len(ev) < MIN_EVENTS:
-        print(f"Only {len(ev)} events; need >= {MIN_EVENTS} before any verdict means anything.", file=sys.stderr)
-        return 2
-    text = ms.render_markdown(ms.score_market(ev, args.market))
+    logging.basicConfig(level=logging.INFO, format="%(message)s")
+    if args.events:
+        ev = pd.read_csv(args.events)
+        if len(ev) < MIN_EVENTS:
+            print(f"Only {len(ev)} events; need >= {MIN_EVENTS} before any verdict means anything.")
+            return 2
+        text = ms.render_markdown(ms.score_market(ev, args.market))
+    else:
+        events, ctx = run(args.local_dir, args.nhl_dir, args.ari_as_uta, args.fresh_hours, args.min_books, args.since,
+                           [int(x) for x in args.exclude_book_ids.split(",") if x])
+        info = (f"BettingPros events {ctx['n_bp_events']}; unmatched to the schedule: {ctx['unmatched']}; skipped by the engine: "
+                f"{ctx['skipped']}; ari_as_uta={args.ari_as_uta}; fresh_hours={args.fresh_hours}; min_books={args.min_books}")
+        info = "\n".join([info] + coverage_lines(ctx))
+        text = report_markdown(events, info, close=ctx["close"])
+        if args.validate:
+            text += "\n\n" + "\n".join(validation_lines(ctx))
+        if args.save_events:
+            os.makedirs(args.save_events, exist_ok=True)
+            for m, e in events.items():
+                e.to_csv(os.path.join(args.save_events, f"nhl_events_{m}.csv"), index=False)
     print(text)
     if args.out:
-        open(args.out, "w").write(text + "\n")
+        with open(args.out, "w") as fh:
+            fh.write(text + "\n")
     return 0
```

#### tests/test_game_market_eval.py (+6/-3)

```diff
diff --git a/tests/test_game_market_eval.py b/tests/test_game_market_eval.py
index 9981487..95c7c63 100644
--- a/tests/test_game_market_eval.py
+++ b/tests/test_game_market_eval.py
@@ -52,5 +52,8 @@ def test_nba_market_reduction_uses_fresh_books_on_the_modal_line_and_drops_conse
 
-def test_nhl_refuses_without_odds(capsys):
-    assert nhl_me.main([]) == 2
-    assert "No NHL historical game-line odds" in capsys.readouterr().err
+def test_nhl_refuses_a_too_small_events_table(tmp_path, capsys):
+    """NHL now reads the banked BettingPros game lines (tests/test_nhl_market_eval.py); the prebuilt-table path still refuses tiny samples."""
+    p = tmp_path / "ev.csv"
+    pd.DataFrame({"date": ["2024-01-01"] * 5, "p_model": 0.5, "p_mkt": 0.5, "y": 1}).to_csv(p, index=False)
+    assert nhl_me.main(["--events", str(p)]) == 2
+    assert "need >=" in capsys.readouterr().out
 
```

#### tests/test_nhl_market_eval.py (+364/-0)

```diff
diff --git a/tests/test_nhl_market_eval.py b/tests/test_nhl_market_eval.py
new file mode 100644
index 0000000..e5ce3a5
--- /dev/null
+++ b/tests/test_nhl_market_eval.py
@@ -0,0 +1,364 @@
+"""Offline tests: BettingPros NHL game-line crawler / reader and the NHL engine-vs-closing-line scorer."""
+from __future__ import annotations
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.odds import bettingpros_games as bg
+from nhl.game import market_eval as me
+
+
+# ------------------------------------------------------------------------------------------------ fixtures
+def _line(cost, line, main=True, updated="2024-01-15 22:50:00", off=False):
+    return {"cost": cost, "line": line, "main": main, "updated": updated, "is_off": off}
+
+
+def _book(bid, *lines):
+    return {"id": bid, "lines": list(lines)}
+
+
+def _offer(eid, selections, market_id=193):
+    return {"id": f"o{eid}", "market_id": market_id, "event_id": eid, "selections": selections}
+
+
+EV = {101: {"away": "SJ", "home": "BUF", "scheduled": "2024-01-15 23:00:00", "season_type": "REG", "status": "closed"}}
+
+
+def test_build_game_rows_moneyline_spread_total():
+    ml = _offer(101, [
+        {"participant": "BUF", "selection": "", "opening_line": {"line": 1, "cost": -235, "book_id": 18, "created": "2024-01-14 11:17:47"},
+         "books": [_book(0, _line(-278, 1)), _book(12, _line(-278, 1)), _book(10, _line(-280, 1, off=True))]},
+        {"participant": "SJ", "selection": "", "opening_line": None, "books": [_book(12, _line(230, 1))]}])
+    rows = bg.build_game_rows("moneyline", 193, "2024-01-15", [ml], EV)
+    df = bg.to_frame(rows)
+    assert set(df["side"]) == {"home", "away"} and df["line"].isna().all()           # ML line is NaN, not BettingPros' 1
+    assert not ((df["book_id"] == 10) & ~df["is_open"]).any()                       # is_off dropped
+    assert df[df["is_open"]]["book_kind"].tolist() == ["open"] and df[df["is_open"]]["odds"].tolist() == [-235]
+    assert df[df["book_id"] == 0]["book_kind"].iloc[0] == "consensus" and df[df["book_id"] == 12]["book_kind"].iloc[0] == "book"
+
+    sp = _offer(101, [
+        {"participant": "BUF", "selection": "", "books": [_book(12, _line(-110, -1.5))]},
+        {"participant": "SJ", "selection": "", "books": [_book(12, _line(-110, 1.5))]}], 195)
+    d = bg.to_frame(bg.build_game_rows("spread", 195, "2024-01-15", [sp], EV))
+    assert d.set_index("side")["line"].to_dict() == {"home": -1.5, "away": 1.5}
+
+    tot = _offer(101, [{"participant": None, "selection": "over", "books": [_book(12, _line(-115, 6.5))]},
+                       {"participant": None, "selection": "under", "books": [_book(12, _line(-105, 6.5))]}], 194)
+    d = bg.to_frame(bg.build_game_rows("total", 194, "2024-01-15", [tot], EV))
+    assert sorted(d["side"]) == ["over", "under"] and (d["line"] == 6.5).all()
+    assert bg.build_game_rows("total", 194, "2024-01-15", [_offer(999, tot["selections"])], EV) == []   # unknown event
+
+
+def test_crawl_dates_season_months_july_2021_and_order():
+    d = bg.crawl_dates("NHL", "2020-12-01", "2021-07-10", newest_first=False)
+    assert d[0] == "2021-01-01"                                         # clamped to the sport's first useful date
+    assert "2021-07-05" in d and "2021-07-09" not in d and "2021-08-01" not in d
+    assert "2021-09-15" not in d                                        # preseason / offseason is never asked
+    assert bg.crawl_dates("NHL", "2022-10-01", "2022-10-03")[0] == "2022-10-03"      # newest first by default
+    assert bg.is_closed_day("2024-01-14", today=pd.Timestamp("2024-01-15").date())
+    assert not bg.is_closed_day("2024-01-15", today=pd.Timestamp("2024-01-15").date())
+
+
+class _Sess:
+    pass
+
+
+def _fake_api(monkeypatch, events_by_day, fail=None, calls=None, block_catalog=False):
+    calls = calls if calls is not None else []
+
+    def get(sess, path, params):
+        calls.append((path, params.get("date") or params.get("market_id")))
+        if fail and (path != "markets" or block_catalog):
+            raise fail
+        if path == "markets":
+            return {"markets": [{"id": 193, "slug": "moneyline", "category": "game-odds", "period": "game"},
+                                {"id": 194, "slug": "total", "category": "game-odds", "period": "game"},
+                                {"id": 195, "slug": "puck-line", "category": "game-odds", "period": "game"},
+                                {"id": 1, "slug": "points", "category": "player-props", "period": "game"}]}
+        if path == "events":
+            return {"events": events_by_day.get(params["date"], [])}
+        offers = [_offer(101, [{"participant": "BUF", "selection": "over", "books": [_book(12, _line(-110, 1.5))]}], params["market_id"])]
+        return {"offers": offers, "_pagination": {"total_pages": 1}}
+    monkeypatch.setattr(bg, "get", get)
+    monkeypatch.setattr(bg.time, "sleep", lambda s: None)
+    monkeypatch.setattr(bg.bpp, "make_session", lambda sport: _Sess())
+    return calls
+
+
+def test_crawl_is_resumable_idempotent_and_marks_empty_days(monkeypatch, tmp_path):
+    monkeypatch.delenv("GCS_BUCKET", raising=False)
+    monkeypatch.delenv("MLB_GCS_BUCKET", raising=False)
+    monkeypatch.setenv("MLB_BASE_DATA", str(tmp_path))
+    ev = {"2024-01-15": [{"id": 101, "visitor": "SJ", "home": "BUF", "scheduled": "2024-01-15 23:00:00", "season_type": "REG", "status": "closed"}]}
+    calls = _fake_api(monkeypatch, ev)
+    st = bg.crawl("NHL", "2024-01-14", "2024-01-16", prefix="Odds/t_games")
+    assert st["dates"] == 3 and st["empty_days"] == 2 and st["errors"] == 0 and not st["blocked"]
+    for m in bg.MARKETS:                                                # one partition per market per day, empty days are 0-row markers
+        assert (tmp_path / "Odds/t_games" / m / "2024-01-14.parquet").exists()
+        assert len(pd.read_parquet(tmp_path / "Odds/t_games" / m / "2024-01-14.parquet")) == 0
+    n1 = len(calls)
+    st2 = bg.crawl("NHL", "2024-01-14", "2024-01-16", prefix="Odds/t_games")
+    assert st2["dates"] == 0 and all(c[0] == "markets" for c in calls[n1:])     # second run: only the catalog call, no data requests
+    q = bg.read_games("NHL", prefix="Odds/t_games")
+    assert set(q["market"]) == {"moneyline", "spread", "total"}
+
+
+def test_crawl_never_writes_today_and_stops_on_block_and_on_error_streak(monkeypatch, tmp_path):
+    monkeypatch.delenv("GCS_BUCKET", raising=False)
+    monkeypatch.delenv("MLB_GCS_BUCKET", raising=False)
+    monkeypatch.setenv("MLB_BASE_DATA", str(tmp_path))
+    today = pd.Timestamp.today().date().isoformat()
+    calls = _fake_api(monkeypatch, {})
+    bg.crawl("NHL", today, today, prefix="Odds/t_today")
+    assert not any(c[0] == "events" for c in calls)                     # today is not closed, never asked
+
+    blocked = _fake_api(monkeypatch, {}, fail=bg.Blocked("403 https://x"))
+    st = bg.crawl("NHL", "2024-01-14", "2024-01-30", prefix="Odds/t_block")
+    assert st["blocked"] and st["dates"] == 0
+    cat = _fake_api(monkeypatch, {}, fail=bg.Blocked("403 https://x"), block_catalog=True)
+    assert bg.crawl("NHL", "2024-01-14", "2024-01-30", prefix="Odds/t_block2")["blocked"] and len(cat) == 1   # blocked at the catalog: one request, then stop
+
+    monkeypatch.setattr(bg, "MAX_CONSECUTIVE_ERRORS", 3)
+    calls = _fake_api(monkeypatch, {}, fail=RuntimeError("500 boom"))
+    st = bg.crawl("NHL", "2024-01-14", "2024-01-30", prefix="Odds/t_err")
+    assert st["aborted"] and st["errors"] == 3 and not st["blocked"]
+
+
+def test_block_detector_does_not_fire_on_market_ids():
+    assert bg._is_block(RuntimeError("403 https://api/offers params={'market_id': 194}: Forbidden"))
+    assert bg._is_block(RuntimeError("200 x: please solve this CAPTCHA"))
+    assert not bg._is_block(RuntimeError("500 https://api/offers params={'market_id': 403}: oops"))
+
+
+def _q(rows):
+    d = pd.DataFrame(rows)
+    for c, v in (("date", "2024-01-15"), ("market_id", 0), ("event_id", 101), ("scheduled", "2024-01-15 23:00:00"), ("season_type", "REG"),
+                 ("event_status", "closed"), ("away", "SJ"), ("home", "BUF"), ("book_kind", "book"), ("is_main", True), ("is_open", False),
+                 ("updated", "2024-01-15 21:00:00"), ("line", np.nan)):
+        d[c] = d[c].where(d[c].notna(), v) if c in d else v
+    d["book"] = d["book_id"].astype(str)
+    return d
+
+
+def test_dedupe_keeps_the_latest_quote_across_adjacent_partitions():
+    a = _q([{"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "date": "2024-01-14", "updated": "2024-01-15 20:00:00"}])
+    b = _q([{"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -120, "date": "2024-01-15", "updated": "2024-01-15 22:00:00"}])
+    out = bg.dedupe(pd.concat([b, a], ignore_index=True))
+    assert len(out) == 1 and int(out["odds"].iloc[0]) == -120
+
+
+def test_close_quotes_drops_inplay_consensus_dfs_and_open_rows():
+    rows = []
+    for bid, kind, upd in [(12, "book", "2024-01-15 22:55:00"), (10, "book", "2024-01-15 23:09:00"), (13, "book", "2024-01-15 23:11:00"),
+                           (0, "consensus", "2024-01-15 22:59:00"), (37, "dfs", "2024-01-15 22:00:00"), (14, "book", "bad")]:
+        rows.append({"market": "total", "side": "over", "line": 6.5, "book_id": bid, "odds": -110, "book_kind": kind, "updated": upd})
+    rows.append({"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -105, "book_kind": "open", "is_open": True,
+                 "updated": "2024-01-14 10:00:00"})
+    c = bg.close_quotes(_q(rows))
+    assert sorted(c["book_id"]) == [10, 12]                             # 23:11 is 11 min after the 23:00 drop: in-play, gone; bad stamp gone
+    assert (c["gap_min"] <= bg.GRACE_MIN).all()
+
+
+def _close(rows):
+    q = _q(rows)
+    return bg.close_quotes(q)
+
+
+def test_consensus_modal_line_min_books_devig_and_puckline_rekey():
+    rows = []
+    for bid, hl, ho, ao in [(12, -1.5, 110, -130), (10, -1.5, 115, -135), (13, -1.5, 105, -125), (19, -2.5, 240, -300)]:
+        rows.append({"market": "spread", "side": "home", "line": hl, "book_id": bid, "odds": ho})
+        rows.append({"market": "spread", "side": "away", "line": -hl, "book_id": bid, "odds": ao})      # away stored at +1.5
+    for bid, o, u in [(12, -110, -110), (10, -115, -105)]:
+        rows.append({"market": "total", "side": "over", "line": 6.5, "book_id": bid, "odds": o})
+        rows.append({"market": "total", "side": "under", "line": 6.5, "book_id": bid, "odds": u})
+    cons = me.consensus(_close(rows), min_books=3)
+    sp = cons[cons["market"] == "spread"].iloc[0]
+    assert sp["line"] == -1.5 and sp["n_books"] == 3 and sp["book_ids"] == "10,12,13"            # the -2.5 outlier book is off the modal line
+    p = [ms_p for ms_p in (me.ms.devig_pair(a, b)[0] for a, b in [(110, -130), (115, -135), (105, -125)])]
+    assert sp["p_mkt"] == pytest.approx(float(np.median(p)))
+    assert sp["dec_a_best"] == pytest.approx(me.ms.american_to_decimal_safe(115))
+    assert cons[cons["market"] == "total"].empty                       # only 2 books: below the 3-book minimum
+
+
+def test_opening_pairs_need_same_book_and_time_and_matching_line():
+    o = [{"market": "spread", "side": "home", "line": -1.5, "book_id": 12, "odds": 114, "is_open": True, "book_kind": "open", "updated": "2024-01-14 17:16:51"},
+         {"market": "spread", "side": "away", "line": 1.5, "book_id": 12, "odds": -135, "is_open": True, "book_kind": "open", "updated": "2024-01-14 17:16:51"},
+         {"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "is_open": True, "book_kind": "open", "updated": "2024-01-14 17:16:51"},
+         {"market": "total", "side": "under", "line": 6.5, "book_id": 18, "odds": -110, "is_open": True, "book_kind": "open", "updated": "2024-01-14 17:16:51"}]
+    p = me.opening_pairs(_q(o))
+    assert p["market"].tolist() == ["spread"] and p["line_open"].iloc[0] == -1.5          # the total's sides came from two books: not an open pair
+    assert p["dec_a_open"].iloc[0] == pytest.approx(me.ms.american_to_decimal_safe(114))
+
+
+# ------------------------------------------------------------------------------------------------ team codes / join
+def test_event_table_canonicalises_bettingpros_codes_and_matches_nearest_start():
+    q = _q([{"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "event_id": 1, "home": "LA", "away": "NJ",
+             "scheduled": "2024-01-16 03:00:00"},
+            {"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "event_id": 2, "home": "LA", "away": "NJ",
+             "scheduled": "2024-01-17 03:00:00"},
+            {"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "event_id": 3, "home": "XXX", "away": "NJ",
+             "scheduled": "2024-01-17 03:00:00"},
+            {"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "event_id": 4, "home": "ARI", "away": "TB",
+             "scheduled": "2023-11-17 03:00:00"},
+            {"market": "total", "side": "over", "line": 6.5, "book_id": 12, "odds": -110, "event_id": 5, "home": "UTA", "away": "TB",
+             "scheduled": "2024-12-17 03:00:00"}])
+    ev = me.event_table(q).set_index("event_id")
+    assert ev.loc[1, "home"] == "LAK" and ev.loc[1, "away"] == "NJD" and ev.loc[1, "date_et"] == "2024-01-15"   # 03:00Z is the previous ET evening
+    assert ev.loc[4, "home"] == "ARI" and ev.loc[5, "home"] == "UTA"       # dated Coyotes / Utah split
+    games = pd.DataFrame({"game_id": [11, 12, 13], "season_year": 2023, "game_type": [2, 2, 2],
+                          "date": ["2024-01-15", "2024-01-16", "2023-11-16"], "start_utc": ["2024-01-16T03:00:00Z", "2024-01-17T03:00:00Z", "2023-11-17T03:00:00Z"],
+                          "home_abbr": ["LAK", "LAK", "ARI"], "away_abbr": ["NJD", "NJD", "TBL"], "home_score": 1, "away_score": 0,
+                          "home_goals_ex_so": 1, "away_goals_ex_so": 0, "last_period_type": "REG"})
+    m = me.match_to_games(me.event_table(q), games).set_index("event_id")
+    assert int(m.loc[1, "game_id"]) == 11 and int(m.loc[2, "game_id"]) == 12   # two meetings of one pair are not crossed
+    assert m.loc[3, "unmatched"] == "bad_code" and int(m.loc[4, "game_id"]) == 13
+    assert m.loc[5, "unmatched"] in ("bad_code", "no_game")
+
+
+# ------------------------------------------------------------------------------------------------ replay / leakage
+TEAMS = ["BOS", "MTL", "TOR", "NYR", "PHI", "DAL", "SEA", "VAN"]
+
+
+def _synth(seed=0, days=40):
+    rng = np.random.default_rng(seed)
+    rows, grows, gid = [], [], 2023020000
+    for d in range(days):
+        date = (pd.Timestamp("2023-11-01") + pd.Timedelta(days=d)).date().isoformat()
+        order = rng.permutation(len(TEAMS))
+        for i in range(0, len(TEAMS), 2):
+            h, a = TEAMS[order[i]], TEAMS[order[i + 1]]
+            gid += 1
+            hg, ag = int(rng.poisson(3.1)), int(rng.poisson(2.9))
+            if hg == ag:
+                hg += 1
+            for t, o, ih, g, ga in ((h, a, True, hg, ag), (a, h, False, ag, hg)):
+                rows.append({"game_id": gid, "season_year": 2023, "game_type": 2, "date": date, "team_id": 1, "team_abbr": t, "is_home": ih,
+                             "opp_id": 2, "opp_abbr": o, "goals": g, "goals_against": ga, "sog": 25 + int(rng.integers(0, 12)),
+                             "shots_against": 25 + int(rng.integers(0, 12)), "saves": 20, "hits": 20, "blocked_shots": 12, "giveaways": 5,
+                             "takeaways": 5, "power_play_goals": 0, "pim": 6})
+            grows.append({"game_id": gid, "date": date})
+    return pd.DataFrame(rows), pd.DataFrame(grows)
+
+
+def _goalies(team_box):
+    g = team_box[["game_id", "date", "team_abbr"]].copy()
+    g["player_id"] = g["team_abbr"].map({t: 1000 + i for i, t in enumerate(TEAMS)})
+    g["name"] = "G " + g["team_abbr"]
+    g["toi_sec"], g["shots_against"], g["goals_against"] = 3600, 28, 3
+    return g
+
+
+def test_replay_day_t_predictions_do_not_depend_on_results_on_or_after_t():
+    tb, _ = _synth()
+    gl = _goalies(tb)
+    lines = {str(g): {"spread": -1.5, "total": 6.0} for g in tb["game_id"].unique()}
+    base = me.replay(tb.assign(game_id=tb["game_id"].astype(str)), gl, lines)
+    cut = "2023-11-20"
+    scr = tb.copy()
+    rng = np.random.default_rng(1)
+    late = scr["date"] >= cut
+    scr.loc[late, "goals"] = rng.integers(0, 9, int(late.sum()))
+    scr.loc[late, "goals_against"] = rng.integers(0, 9, int(late.sum()))
+    scr.loc[late, "sog"] = rng.integers(10, 50, int(late.sum()))
+    gl2 = gl.copy()
+    gl2.loc[gl2["date"] >= cut, "goals_against"] = 9
+    alt = me.replay(scr.assign(game_id=scr["game_id"].astype(str)), gl2, lines)
+    b, a = base.set_index("game_id"), alt.set_index("game_id")
+    early = b[b["date"] < cut].index
+    assert len(early) > 30
+    cols = ["lam_h", "lam_a", "p_home_ml", "p_home_cover", "p_over"]
+    assert np.allclose(b.loc[early, cols].to_numpy(float), a.loc[early, cols].to_numpy(float), atol=0, rtol=0)   # bit-identical before the cut
+    day_t = b[b["date"] == cut].index                                      # the cut day itself is predicted from earlier days only
+    assert len(day_t) > 0 and np.allclose(b.loc[day_t, cols].to_numpy(float), a.loc[day_t, cols].to_numpy(float), atol=0, rtol=0)
+    late_ids = b[b["date"] > cut].index                                    # sanity: it can see the difference LATER
+    assert not np.allclose(b.loc[late_ids, cols].to_numpy(float), a.loc[late_ids, cols].to_numpy(float))
+
+
+def test_replay_only_prices_games_with_lines_and_skips_unknown_ari():
+    tb, _ = _synth(days=10)
+    tb.loc[tb["team_abbr"] == "BOS", "team_abbr"] = "ARI"
+    tb.loc[tb["opp_abbr"] == "BOS", "opp_abbr"] = "ARI"
+    ids = [str(g) for g in tb["game_id"].unique()]
+    lines = {g: {"spread": -1.5, "total": 5.5} for g in ids[: len(ids) // 2]}
+    r = me.replay(tb.assign(game_id=tb["game_id"].astype(str)), _goalies(tb).replace({"BOS": "ARI"}), lines)
+    assert set(r["game_id"]) <= set(lines) and r.attrs["skipped"]["unknown_team"] >= 1
+    assert "ARI" not in set(r["home"]) | set(r["away"])
+    r2 = me.replay(tb.assign(game_id=tb["game_id"].astype(str)), _goalies(tb).replace({"BOS": "ARI"}), lines, ari_as_uta=True)
+    assert r2.attrs["skipped"]["unknown_team"] == 0 and len(r2) > len(r)
+
+
+# ------------------------------------------------------------------------------------------------ outcomes
+def test_build_events_outcome_rules_shootout_total_and_pushes():
+    games = pd.DataFrame({"game_id": ["1", "2", "3"], "home_score": [4, 2, 3], "away_score": [3, 1, 2],
+                          "home_goals_ex_so": [4, 2, 2], "away_goals_ex_so": [3, 1, 2], "season_year": 2023})
+    pred = pd.DataFrame({"game_id": ["1", "2", "3"], "date": "2024-01-15", "p_home_ml": 0.6, "p_home_cover": 0.4, "p_over": 0.5})
+    cons = pd.DataFrame([
+        {"event_id": e, "market": m, "line": ln, "p_mkt": 0.55, "dec_a_med": 1.9, "dec_b_med": 1.9, "dec_a_best": 2.0, "dec_b_best": 2.0, "n_books": 5}
+        for e in (1, 2, 3) for m, ln in (("moneyline", np.nan), ("spread", -1.5), ("total", 4.0))])
+    evm = pd.DataFrame({"event_id": [1, 2, 3], "game_id": [1, 2, 3], "season_year": 2023, "unmatched": ""})
+    out = me.build_events(pred, games, cons, evm)
+    assert out["moneyline"].sort_values("game_id")["y"].tolist() == [1, 1, 1]            # game 3 is a shootout win: it counts in the moneyline
+    assert out["spread"].sort_values("game_id")["y"].tolist() == [0, 0, 0]               # 1-goal wins never cover -1.5, a shootout win included
+    t = out["total"].set_index("game_id")
+    # game 3 is 2-2 after OT (a 3-2 shootout win): 4 goals == the 4.0 line -> a push, dropped. The final score's 5 would have been an over.
+    assert sorted(t.index) == ["1", "2"] and t.loc["1", "y"] == 1 and t.loc["2", "y"] == 0
+
+
+def test_run_end_to_end_on_synthetic_masters_and_quotes(tmp_path):
+    tb, _ = _synth(days=45)
+    tb["game_id"] = tb["game_id"].astype(int)
+    nhl_dir, bp_dir = tmp_path / "nhl", tmp_path / "bp"
+    nhl_dir.mkdir()
+    h = tb[tb["is_home"]].set_index("game_id")
+    a = tb[~tb["is_home"]].set_index("game_id")
+    games = pd.DataFrame({"game_id": h.index, "season_year": 2023, "game_type": 2, "date": h["date"].values,
+                          "start_utc": (pd.to_datetime(h["date"]) + pd.Timedelta(hours=23)).dt.strftime("%Y-%m-%dT%H:%M:%SZ").values,
+                          "home_abbr": h["team_abbr"].values, "away_abbr": a.loc[h.index, "team_abbr"].values,
+                          "home_score": h["goals"].values, "away_score": a.loc[h.index, "goals"].values,
+                          "home_goals_ex_so": h["goals"].values, "away_goals_ex_so": a.loc[h.index, "goals"].values,
+                          "last_period_type": "REG"})
+    games.to_csv(nhl_dir / "games_master.csv", index=False)
+    tb.to_csv(nhl_dir / "team_boxscores_master.csv", index=False)
+    _goalies(tb).to_csv(nhl_dir / "goalie_boxscores_master.csv", index=False)
+    by_day: dict = {m: {} for m in bg.MARKETS}
+    for g in games.itertuples(index=False):
+        sched = (pd.Timestamp(g.start_utc).tz_localize(None)).strftime("%Y-%m-%d %H:%M:%S")
+        ev = {1000 + int(g.game_id) % 100000: {"away": g.away_abbr, "home": g.home_abbr, "scheduled": sched, "season_type": "REG", "status": "closed"}}
+        eid = next(iter(ev))
+        upd = (pd.Timestamp(sched) - pd.Timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
+        for bid in (12, 10, 13, 19):
+            k = int(g.game_id) % 9                                       # vary the prices so the market is not a constant
+            ml = [_offer(eid, [{"participant": g.home_abbr, "selection": "", "books": [_book(bid, _line(-110 - 8 * k, 1, updated=upd))],
+                                "opening_line": {"line": 1, "cost": -115, "book_id": 12, "created": "2023-10-01 10:00:00"}},
+                               {"participant": g.away_abbr, "selection": "", "books": [_book(bid, _line(-100 + 4 * k, 1, updated=upd))],
+                                "opening_line": {"line": 1, "cost": -105, "book_id": 12, "created": "2023-10-01 10:00:00"}}])]
+            sp = [_offer(eid, [{"participant": g.home_abbr, "selection": "", "books": [_book(bid, _line(130 + 6 * k, -1.5, updated=upd))]},
+                               {"participant": g.away_abbr, "selection": "", "books": [_book(bid, _line(-150 - 5 * k, 1.5, updated=upd))]}])]
+            tot = [_offer(eid, [{"participant": None, "selection": "over", "books": [_book(bid, _line(-105 - 3 * k, 6.0, updated=upd))]},
+                                {"participant": None, "selection": "under", "books": [_book(bid, _line(-115 + 2 * k, 6.0, updated=upd))]}])]
+            for m, offers in (("moneyline", ml), ("spread", sp), ("total", tot)):
+                by_day[m].setdefault(g.date, []).extend(bg.build_game_rows(m, 0, g.date, offers, ev))
+    for m, days in by_day.items():
+        (bp_dir / m).mkdir(parents=True, exist_ok=True)
+        for d, rows in days.items():
+            bg.to_frame(rows).to_parquet(bp_dir / m / f"{d}.parquet", index=False)
+    events, ctx = me.run(local_dir=str(bp_dir), nhl_dir=str(nhl_dir), since="2023-11-15")
+    assert set(events) == {"moneyline", "spread", "total"}
+    n = len(events["moneyline"])
+    assert n > 40 and ctx["unmatched"] == {"": ctx["n_bp_events"]}
+    assert (events["moneyline"]["date"] >= "2023-11-15").all()                     # `since` limits pricing, not the training history
+    assert (events["total"]["line"] == 6.0).all() and events["spread"]["n_books"].min() == 4
+    txt = me.report_markdown(events, "x", close=ctx["close"]) + "\n".join(me.validation_lines(ctx) + me.coverage_lines(ctx))
+    assert "NHL moneyline" in txt and "leakage invariants" in txt and "duplicate quote rows removed" in txt
+    sb = me.same_book_clv(events["moneyline"], ctx["close"], "moneyline")
+    assert sb["n"] > 0 and sb["model"]["n"] == sb["n"]
+
+
+def test_market_eval_cli_refuses_a_tiny_events_table(tmp_path):
+    ev = pd.DataFrame({"date": ["2024-01-01"] * 10, "p_model": 0.5, "p_mkt": 0.5, "y": 1})
+    p = tmp_path / "events.csv"
+    ev.to_csv(p, index=False)
+    assert me.main(["--events", str(p)]) == 2
+
```

## PR #202: feat(analytics): header-level anonymous traffic identification (no identity, no fingerprinting)

- URL: https://github.com/lmaynor/mlb-betting/pull/202 | State: OPEN, unmerged | Branch: `feat/anon-traffic-id` @ c07ef8f41 -> main @ 4499b5b3a

### PR body

## What this does

Header-level anonymous traffic identification: beezy classifies inbound traffic by what it declares in its request headers, so declared crawlers, unidentified automation, and human readers can be told apart in the server logs.

- `lib/anon-traffic.ts`: a pure classifier over a Headers-like getter. Output: kind (`human` | `declared_bot` | `unknown_automation`), declared bot name, UA family, device class, country/region (Vercel geo headers), and the first Accept-Language tag. Inputs: user-agent, `sec-ch-ua-mobile`, Vercel geo headers, Accept-Language.
- `app/api/collect/route.ts`: `POST /api/collect` accepts only `{ path, referrer }` from the first-party beacon (path reduced to pathname, referrer reduced to host, strict size/content-type guards), classifies from the request headers, emits ONE structured `console.info` line (event `anon_traffic`), returns 204.
- `components/anon-traffic-beacon.tsx`: mounted in the root layout; fires once per page view and on client-side route changes via `usePathname`; `sendBeacon` with fetch-keepalive fallback; dev no-op unless `NEXT_PUBLIC_ANON_TRAFFIC_ENABLED=1`.
- `middleware.ts`: `/api/collect` added to the matcher exclusions, exactly like `/api/analytics`. The matcher is narrowed, never widened; no middleware runs per beacon.
- `docs/anon-traffic.md`: what is collected, what is never collected, the reciprocity rule, and the coverage limit.

## The reciprocity rule

"Don't scrape if you don't want to share." Agents that identify themselves in their headers get identified and treated accordingly. Agents that do not identify themselves are labeled `unknown_automation`, never unmasked.

## Hard boundaries

- Traffic classes only, never people: no fingerprinting, no canvas/font/device signals, no cookies set for this, no cross-visit identity, no email or account data.
- No raw IP storage, and no unique-visitor key is computed. If one is ever needed it must be a daily-rotating salted hash of IP+UA, as a separate design decision.
- Opt-outs honored: the beacon does not fire under Do Not Track or a browser Global Privacy Control signal, and the server drops any event carrying `Sec-GPC: 1` before parsing or logging.
- Library/default automation UAs (python-requests, curl, axios, Go-http-client, okhttp, empty/missing UA) classify as `unknown_automation`, not as named bots.

## Coverage limit (not complete traffic coverage)

Pages served from Vercel's CDN/ISR cache do not run origin code per view, and non-JS bots never fire the beacon. This identifies (a) human page views via the beacon and (b) any request that reaches the collect route. Full bot coverage of cached public pages exists only in Vercel's edge logs, which application code cannot see. Numbers from this feature must not be presented as complete traffic coverage.

## Storage

Structured server logs only in this PR. Durable persistence is a follow-up and belongs to the Python backend, which owns DB writes; the website's Postgres access is read-only.

## Tests

- New `tests/anon-traffic.test.ts`: classifier table (12 declared bots named, generic bot/spider/crawler labels, 6 browser UA/device cases, client-hint tiebreak, 5 library UAs plus missing/empty UA as unknown_automation, geo/language extraction) and collect-route tests (204 + one structured line for human and bot UAs, Sec-GPC drop, 415/400/413 rejections, referrer reduced to host, query strings stripped from path). `tests/middleware-matcher.test.ts` now also pins `/api/collect` as excluded.
- Targeted: 51/51 passed. Full beezy-vip jest: 1,130 passed, 7 skipped, 2 failed in `tests/odds-screen.test.ts` (the known load-sensitive timing flake; that suite passes standalone, 54/54). `npx tsc --noEmit` clean.

Awaiting Argon review per the usual gate; not merged.

### Commits

- c07ef8f feat(analytics): header-level anonymous traffic identification

### Diffstat

```
 beezy-vip/app/api/collect/route.ts           | 102 ++++++++++++++
 beezy-vip/app/layout.tsx                     |   2 +
 beezy-vip/components/anon-traffic-beacon.tsx |  50 +++++++
 beezy-vip/docs/anon-traffic.md               |  53 +++++++
 beezy-vip/lib/anon-traffic.ts                | 170 ++++++++++++++++++++++
 beezy-vip/middleware.ts                      |   6 +-
 beezy-vip/tests/anon-traffic.test.ts         | 204 +++++++++++++++++++++++++++
 beezy-vip/tests/middleware-matcher.test.ts   |   1 +
 8 files changed, 586 insertions(+), 2 deletions(-)
```

### Diff (1-line context)

#### beezy-vip/app/api/collect/route.ts (+102/-0)

```diff
diff --git a/beezy-vip/app/api/collect/route.ts b/beezy-vip/app/api/collect/route.ts
new file mode 100644
index 0000000..cb8e9e0
--- /dev/null
+++ b/beezy-vip/app/api/collect/route.ts
@@ -0,0 +1,102 @@
+import { classifyAnonTraffic } from '@/lib/anon-traffic'
+
+/**
+ * POST /api/collect -- first-party beacon sink for header-level anonymous traffic identification.
+ *
+ * The beacon sends only { path, referrer }. Everything else in the event is classified server-side
+ * from the request headers (see lib/anon-traffic.ts): no identity, no cookies, no IP storage, no
+ * fingerprinting. Accepted events are emitted as ONE structured log line (event "anon_traffic");
+ * durable storage is a follow-up that belongs to the Python backend, which owns DB writes.
+ *
+ * Opt-outs are honored before anything else: a Sec-GPC: 1 header drops the event silently.
+ * This route is excluded from Clerk middleware (see middleware.ts matcher), like /api/analytics.
+ */
+
+const MAX_BODY_BYTES = 2048
+const MAX_PATH_CHARS = 256
+const MAX_REFERRER_CHARS = 2048
+
+function noContent(): Response {
+  return new Response(null, { status: 204, headers: { 'cache-control': 'no-store' } })
+}
+
+function reject(status: number): Response {
+  return new Response(null, { status, headers: { 'cache-control': 'no-store' } })
+}
+
+function cleanPath(value: unknown): string | null {
+  if (typeof value !== 'string') return null
+  // Keep the pathname only: query strings and fragments can carry tokens and are never collected.
+  const pathname = value.split(/[?#]/)[0]
+  if (!pathname.startsWith('/')) return null
+  if (/[\u0000-\u0020\u007f]/.test(pathname)) return null
+  return pathname.slice(0, MAX_PATH_CHARS)
+}
+
+function referrerHost(value: unknown): string | null {
+  if (value === undefined || value === null) return null
+  if (typeof value !== 'string') return null
+  const raw = value.trim().slice(0, MAX_REFERRER_CHARS)
+  if (raw === '') return null
+  try {
+    const url = new URL(raw)
+    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null
+    return url.host.toLowerCase().slice(0, 253) || null
+  } catch {
+    return null
+  }
+}
+
+export async function POST(req: Request): Promise<Response> {
+  // Global Privacy Control: drop the event, before parsing or logging anything.
+  if (req.headers.get('sec-gpc') === '1') return noContent()
+
+  // Cheap shape guards first: declared size, then content type, then actual size.
+  const declaredLength = Number(req.headers.get('content-length') ?? '')
+  if (Number.isFinite(declaredLength) && declaredLength > MAX_BODY_BYTES) return reject(413)
+  const contentType = req.headers.get('content-type') ?? ''
+  if (!contentType.toLowerCase().includes('application/json')) return reject(415)
+
+  let raw: string
+  try {
+    raw = await req.text()
+  } catch {
+    return reject(400)
+  }
+  if (raw.length > MAX_BODY_BYTES) return reject(413)
+
+  let body: unknown
+  try {
+    body = JSON.parse(raw)
+  } catch {
+    return reject(400)
+  }
+  if (typeof body !== 'object' || body === null || Array.isArray(body)) return reject(400)
+
+  // The beacon's whole vocabulary is { path, referrer }; anything else is not accepted.
+  const fields = Object.keys(body)
+  if (fields.some(field => field !== 'path' && field !== 'referrer')) return reject(400)
+
+  const record = body as { path?: unknown; referrer?: unknown }
+  const path = cleanPath(record.path)
+  if (path === null) return reject(400)
+  if (record.referrer !== undefined && record.referrer !== null && typeof record.referrer !== 'string') {
+    return reject(400)
+  }
+
+  const classified = classifyAnonTraffic(req.headers)
+  console.info(JSON.stringify({
+    event: 'anon_traffic',
+    ts: new Date().toISOString(),
+    kind: classified.kind,
+    bot: classified.bot,
+    uaFamily: classified.uaFamily,
+    deviceClass: classified.deviceClass,
+    country: classified.country,
+    region: classified.region,
+    language: classified.language,
+    path,
+    referrerHost: referrerHost(record.referrer),
+  }))
+  return noContent()
+}
```

#### beezy-vip/app/layout.tsx (+2/-0)

```diff
diff --git a/beezy-vip/app/layout.tsx b/beezy-vip/app/layout.tsx
index 0f44a4f..ecc9884 100644
--- a/beezy-vip/app/layout.tsx
+++ b/beezy-vip/app/layout.tsx
@@ -16,2 +16,3 @@ import { BottomNav } from '@/components/layout/bottom-nav'
 import { SectionTabs } from '@/components/layout/section-tabs'
+import { AnonTrafficBeacon } from '@/components/anon-traffic-beacon'
 import { Suspense } from 'react'
@@ -69,2 +70,3 @@ export default function RootLayout({ children }: { children: React.ReactNode })
           <BottomNav />
+          <AnonTrafficBeacon />
         </div>
```

#### beezy-vip/components/anon-traffic-beacon.tsx (+50/-0)

```diff
diff --git a/beezy-vip/components/anon-traffic-beacon.tsx b/beezy-vip/components/anon-traffic-beacon.tsx
new file mode 100644
index 0000000..2aed94d
--- /dev/null
+++ b/beezy-vip/components/anon-traffic-beacon.tsx
@@ -0,0 +1,50 @@
+'use client'
+
+import { useEffect, useRef } from 'react'
+import { usePathname } from 'next/navigation'
+
+/**
+ * First-party page-view beacon for header-level anonymous traffic identification (see
+ * docs/anon-traffic.md). Sends only { path, referrer } to /api/collect; the server classifies
+ * the request from its headers. No cookies, no storage, no fingerprinting, no identity.
+ *
+ * Honors opt-outs before sending anything: Do Not Track and Global Privacy Control.
+ * No-op in development unless NEXT_PUBLIC_ANON_TRAFFIC_ENABLED=1.
+ */
+
+type NavigatorWithGpc = Navigator & { globalPrivacyControl?: boolean }
+
+function optedOut(): boolean {
+  const nav = navigator as NavigatorWithGpc
+  const dnt = nav.doNotTrack ?? (window as unknown as { doNotTrack?: string }).doNotTrack
+  return dnt === '1' || dnt === 'yes' || nav.globalPrivacyControl === true
+}
+
+export function AnonTrafficBeacon() {
+  const pathname = usePathname()
+  const lastPath = useRef<string | null>(null)
+
+  useEffect(() => {
+    if (!pathname || lastPath.current === pathname) return
+    lastPath.current = pathname
+    if (pathname.startsWith('/api') || pathname.startsWith('/admin')) return
+    if (process.env.NODE_ENV === 'development' && process.env.NEXT_PUBLIC_ANON_TRAFFIC_ENABLED !== '1') return
+    if (optedOut()) return
+
+    const payload = JSON.stringify({ path: pathname, referrer: document.referrer || null })
+    try {
+      const sent = navigator.sendBeacon?.('/api/collect', new Blob([payload], { type: 'application/json' }))
+      if (sent) return
+    } catch {
+      // Fall through to the fetch beacon below.
+    }
+    void fetch('/api/collect', {
+      method: 'POST',
+      headers: { 'content-type': 'application/json' },
+      body: payload,
+      keepalive: true,
+    }).catch(() => {})
+  }, [pathname])
+
+  return null
+}
```

#### beezy-vip/docs/anon-traffic.md (+53/-0)

```diff
diff --git a/beezy-vip/docs/anon-traffic.md b/beezy-vip/docs/anon-traffic.md
new file mode 100644
index 0000000..4533c01
--- /dev/null
+++ b/beezy-vip/docs/anon-traffic.md
@@ -0,0 +1,53 @@
+# Anonymous traffic identification (header level)
+
+Purpose: classify anonymous inbound traffic by what it declares in its request headers, so beezy
+can tell human readers from declared crawlers and from unidentified automation. Implementation:
+`lib/anon-traffic.ts` (classifier), `app/api/collect/route.ts` (beacon sink),
+`components/anon-traffic-beacon.tsx` (first-party page-view beacon).
+
+## The reciprocity rule
+
+- "Don't scrape if you don't want to share." Agents that identify themselves in their headers get
+  identified and treated accordingly. Agents that do not identify themselves are labeled
+  `unknown_automation`, never unmasked.
+- Identification is of traffic classes, never of people.
+
+## What is collected (one structured log line per accepted page view)
+
+- Event timestamp and the page path (pathname only; query strings and fragments are stripped).
+- Classification: `kind` (`human` | `declared_bot` | `unknown_automation`), declared `bot` name
+  when the user-agent names one, `uaFamily`, and `deviceClass` (mobile / desktop / tablet / bot /
+  unknown), derived from the user-agent and `sec-ch-ua-mobile` when present.
+- Coarse geo from Vercel's edge headers (`x-vercel-ip-country`, `x-vercel-ip-country-region`).
+- The first `Accept-Language` tag only, and the referrer's host only (never the full referrer URL).
+
+## What is never collected
+
+- No email addresses, account data, or names; anonymous traffic has none and none is inferred.
+- No raw IP addresses are stored or logged by this feature. (No unique-visitor key is computed;
+  if one is ever needed it must be a daily-rotating salted hash of IP+UA, by design decision.)
+- No cookies are set for this, no local storage, no canvas/font/device fingerprinting, and no
+  cross-visit or cross-site identity of any kind.
+- No request bodies beyond the beacon's `{ path, referrer }`; the endpoint rejects anything else.
+
+## Opt-outs
+
+- The beacon does not fire when Do Not Track is set or a Global Privacy Control signal is present
+  in the browser (`navigator.globalPrivacyControl`).
+- The server drops any event carrying `Sec-GPC: 1`, silently, before parsing or logging.
+
+## Coverage limit (read this before quoting any number)
+
+- Pages served from Vercel's CDN/ISR cache do not run origin code per view, and non-JS bots never
+  fire the beacon. This feature therefore identifies (a) human page views via the beacon and
+  (b) any request that reaches the collect route.
+- Full bot coverage of cached public pages exists only in Vercel's edge logs, which application
+  code cannot see. Numbers from this feature must never be presented as complete traffic coverage.
+
+## Storage
+
+- Events are structured server logs only (`console.info`, event name `anon_traffic`) in this
+  iteration. Durable persistence is a follow-up and belongs to the Python backend, which owns DB
+  writes; the website's Postgres access is read-only.
+- The collect route is excluded from Clerk middleware, like `/api/analytics`, so it costs no
+  middleware (Fluid Active CPU) run per beacon.
```

#### beezy-vip/lib/anon-traffic.ts (+170/-0)

```diff
diff --git a/beezy-vip/lib/anon-traffic.ts b/beezy-vip/lib/anon-traffic.ts
new file mode 100644
index 0000000..3d24070
--- /dev/null
+++ b/beezy-vip/lib/anon-traffic.ts
@@ -0,0 +1,170 @@
+/**
+ * Header-level anonymous traffic identification.
+ *
+ * This classifies traffic by what the caller DECLARES in its request headers (the reciprocity rule:
+ * agents that identify themselves get identified; agents that do not are labeled unknown, never
+ * unmasked). It reads only descriptive headers -- user-agent, client hints, Vercel geo, and the
+ * first Accept-Language tag. It never reads or derives identity: no IP, no cookies, no fingerprint
+ * signals, no cross-visit state. Pure function over a Headers-like getter; no I/O.
+ */
+
+export type AnonTrafficKind = 'human' | 'declared_bot' | 'unknown_automation'
+export type AnonDeviceClass = 'mobile' | 'desktop' | 'tablet' | 'bot' | 'unknown'
+
+export interface HeaderGetter {
+  get(name: string): string | null
+}
+
+export interface AnonTrafficClassification {
+  kind: AnonTrafficKind
+  /** Declared bot name when the UA names a known bot (or a generic bot/spider/crawler label). */
+  bot: string | null
+  uaFamily: string
+  deviceClass: AnonDeviceClass
+  country: string | null
+  region: string | null
+  /** First Accept-Language tag only (e.g. "en-US"); the rest of the list is never kept. */
+  language: string | null
+}
+
+function header(headers: HeaderGetter, name: string): string | null {
+  try {
+    const value = headers.get(name)
+    if (typeof value !== 'string') return null
+    const trimmed = value.trim()
+    return trimmed === '' ? null : trimmed
+  } catch {
+    return null
+  }
+}
+
+// Declared bots, matched on the token the operator itself publishes in its user-agent.
+// Order matters only where one token contains another (Applebot-Extended before Applebot).
+const DECLARED_BOTS: ReadonlyArray<{ token: string; name: string }> = [
+  { token: 'googlebot', name: 'Googlebot' },
+  { token: 'bingbot', name: 'Bingbot' },
+  { token: 'gptbot', name: 'GPTBot' },
+  { token: 'oai-searchbot', name: 'OAI-SearchBot' },
+  { token: 'chatgpt-user', name: 'ChatGPT-User' },
+  { token: 'claudebot', name: 'ClaudeBot' },
+  { token: 'claude-user', name: 'Claude-User' },
+  { token: 'perplexitybot', name: 'PerplexityBot' },
+  { token: 'perplexity-user', name: 'Perplexity-User' },
+  { token: 'ccbot', name: 'CCBot' },
+  { token: 'meta-externalagent', name: 'Meta-ExternalAgent' },
+  { token: 'applebot-extended', name: 'Applebot-Extended' },
+  { token: 'applebot', name: 'Applebot' },
+]
+
+// Generic self-declared automation tokens: the caller says it is a bot/spider/crawler without
+// naming a known operator. It is labeled generically, never resolved to an operator.
+const GENERIC_BOT_TOKENS: ReadonlyArray<{ token: string; name: string }> = [
+  { token: 'spider', name: 'generic_spider' },
+  { token: 'crawler', name: 'generic_crawler' },
+  { token: 'crawl', name: 'generic_crawler' },
+  { token: 'bot', name: 'generic_bot' },
+]
+
+// Library / default automation user-agents. These do not declare a bot identity, so they are
+// unknown_automation -- NOT named bots.
+const AUTOMATION_FAMILIES: ReadonlyArray<{ token: string; family: string }> = [
+  { token: 'python-requests', family: 'python-requests' },
+  { token: 'python-urllib', family: 'Python-urllib' },
+  { token: 'aiohttp', family: 'aiohttp' },
+  { token: 'curl', family: 'curl' },
+  { token: 'wget', family: 'Wget' },
+  { token: 'axios', family: 'axios' },
+  { token: 'go-http-client', family: 'Go-http-client' },
+  { token: 'okhttp', family: 'okhttp' },
+  { token: 'node-fetch', family: 'node-fetch' },
+  { token: 'undici', family: 'undici' },
+  { token: 'libwww-perl', family: 'libwww-perl' },
+  { token: 'postmanruntime', family: 'PostmanRuntime' },
+  { token: 'insomnia', family: 'Insomnia' },
+  { token: 'java/', family: 'Java' },
+]
+
+function browserFamily(uaLower: string): string {
+  if (uaLower.includes('edg/') || uaLower.includes('edge/')) return 'Edge'
+  if (uaLower.includes('opr/') || uaLower.includes('opera')) return 'Opera'
+  if (uaLower.includes('samsungbrowser/')) return 'Samsung Internet'
+  if (uaLower.includes('crios/') || uaLower.includes('chrome/') || uaLower.includes('chromium/')) return 'Chrome'
+  if (uaLower.includes('fxios/') || uaLower.includes('firefox/')) return 'Firefox'
+  if (uaLower.includes('safari/')) return 'Safari'
+  if (uaLower.includes('mozilla/')) return 'Mozilla'
+  return 'Other'
+}
+
+function deviceClass(uaLower: string, kind: AnonTrafficKind, mobileHint: string | null): AnonDeviceClass {
+  if (kind === 'declared_bot') return 'bot'
+  if (/ipad|tablet|kindle|silk\/|playbook/.test(uaLower)) return 'tablet'
+  if (/android/.test(uaLower) && !/mobile/.test(uaLower)) return 'tablet'
+  if (mobileHint === '?1') return 'mobile'
+  if (/iphone|ipod|android|mobile|windows phone|blackberry|opera mini|iemobile/.test(uaLower)) return 'mobile'
+  if (mobileHint === '?0') return 'desktop'
+  if (/windows nt|macintosh|mac os x|x11|cros|linux x86_64|ubuntu/.test(uaLower)) return 'desktop'
+  return 'unknown'
+}
+
+function geoValue(raw: string | null): string | null {
+  if (!raw) return null
+  const value = raw.trim()
+  if (value === '' || value.length > 64) return null
+  return /^[a-z]{2}$/i.test(value) ? value.toUpperCase() : value
+}
+
+function primaryLanguage(raw: string | null): string | null {
+  if (!raw) return null
+  const first = raw.split(',')[0]?.split(';')[0]?.trim() ?? ''
+  if (first === '' || first === '*') return null
+  if (!/^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$/.test(first)) return null
+  const [language, ...rest] = first.split('-')
+  return [language.toLowerCase(), ...rest.map(part => (part.length === 2 ? part.toUpperCase() : part))].join('-')
+}
+
+export function classifyAnonTraffic(headers: HeaderGetter): AnonTrafficClassification {
+  const ua = header(headers, 'user-agent')
+  const uaLower = (ua ?? '').toLowerCase()
+  const country = geoValue(header(headers, 'x-vercel-ip-country'))
+  const region = geoValue(header(headers, 'x-vercel-ip-country-region'))
+  const language = primaryLanguage(header(headers, 'accept-language'))
+  const mobileHint = header(headers, 'sec-ch-ua-mobile')
+
+  let kind: AnonTrafficKind
+  let bot: string | null = null
+  let uaFamily: string
+
+  const declared = ua ? DECLARED_BOTS.find(rule => uaLower.includes(rule.token)) : undefined
+  const generic = !declared && ua ? GENERIC_BOT_TOKENS.find(rule => uaLower.includes(rule.token)) : undefined
+  const automation = !declared && !generic && ua ? AUTOMATION_FAMILIES.find(rule => uaLower.includes(rule.token)) : undefined
+
+  if (declared) {
+    kind = 'declared_bot'
+    bot = declared.name
+    uaFamily = declared.name
+  } else if (generic) {
+    kind = 'declared_bot'
+    bot = generic.name
+    uaFamily = 'Bot'
+  } else if (automation) {
+    kind = 'unknown_automation'
+    uaFamily = automation.family
+  } else if (!ua) {
+    // No user-agent at all: something automated that did not identify itself.
+    kind = 'unknown_automation'
+    uaFamily = 'unknown'
+  } else {
+    kind = 'human'
+    uaFamily = browserFamily(uaLower)
+  }
+
+  return {
+    kind,
+    bot,
+    uaFamily,
+    deviceClass: deviceClass(uaLower, kind, mobileHint),
+    country,
+    region,
+    language,
+  }
+}
```

#### beezy-vip/middleware.ts (+4/-2)

```diff
diff --git a/beezy-vip/middleware.ts b/beezy-vip/middleware.ts
index 33f827c..49cdc60 100644
--- a/beezy-vip/middleware.ts
+++ b/beezy-vip/middleware.ts
@@ -88,4 +88,6 @@ export const config = {
     // /api/stats (the summary proxies) stays excluded: it serves public season aggregates and never reads the viewer.
-    '/((?!_next|api/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools)(?:/|$)|results$|analytics$|tools$|models(?:/|$)|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
-    '/(api(?!/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools)(?:/|$))|trpc)(.*)',
+    // /api/collect is excluded for the same reason as /api/analytics: it only classifies request headers and never
+    // reads the viewer, so spending a middleware run on it would be pure Active CPU cost.
+    '/((?!_next|api/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|collect|edge-enrich|tools)(?:/|$)|results$|analytics$|tools$|models(?:/|$)|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
+    '/(api(?!/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|collect|edge-enrich|tools)(?:/|$))|trpc)(.*)',
   ],
```

#### beezy-vip/tests/anon-traffic.test.ts (+204/-0)

```diff
diff --git a/beezy-vip/tests/anon-traffic.test.ts b/beezy-vip/tests/anon-traffic.test.ts
new file mode 100644
index 0000000..ef568f4
--- /dev/null
+++ b/beezy-vip/tests/anon-traffic.test.ts
@@ -0,0 +1,204 @@
+/**
+ * @jest-environment node
+ *
+ * Header-level anonymous traffic identification: the classifier names traffic only by what it
+ * declares in its headers (declared bots by name, library/default automation UAs as unknown,
+ * browsers as human), and /api/collect logs exactly one structured line per accepted beacon,
+ * honoring Sec-GPC and rejecting anything outside the { path, referrer } vocabulary.
+ */
+import { NextRequest } from 'next/server'
+import { classifyAnonTraffic, type HeaderGetter } from '@/lib/anon-traffic'
+import { POST } from '@/app/api/collect/route'
+
+function getter(map: Record<string, string>): HeaderGetter {
+  const lower = new Map(Object.entries(map).map(([k, v]) => [k.toLowerCase(), v]))
+  return { get: (name: string) => lower.get(name.toLowerCase()) ?? null }
+}
+const ua = (userAgent: string, extra: Record<string, string> = {}) => getter({ 'user-agent': userAgent, ...extra })
+
+const CHROME_WIN = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
+const SAFARI_MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15'
+const SAFARI_IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1'
+const CHROME_ANDROID_PHONE = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
+const CHROME_ANDROID_TABLET = 'Mozilla/5.0 (Linux; Android 13; SM-X710) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
+const FIREFOX_LINUX = 'Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0'
+
+describe('classifyAnonTraffic: declared bots are named', () => {
+  it.each([
+    ['Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)', 'Googlebot'],
+    ['Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)', 'Bingbot'],
+    ['Mozilla/5.0 AppleWebKit/537.36 GPTBot/1.2', 'GPTBot'],
+    ['OAI-SearchBot/1.0', 'OAI-SearchBot'],
+    ['Mozilla/5.0 ChatGPT-User/1.0', 'ChatGPT-User'],
+    ['ClaudeBot/1.0 (+https://www.anthropic.com/claude-bot)', 'ClaudeBot'],
+    ['Mozilla/5.0 Claude-User/1.0', 'Claude-User'],
+    ['PerplexityBot/1.0 (+https://perplexity.ai/perplexitybot)', 'PerplexityBot'],
+    ['Mozilla/5.0 Perplexity-User/1.0', 'Perplexity-User'],
+    ['CCBot/2.0 (https://commoncrawl.org/faq/)', 'CCBot'],
+    ['Meta-ExternalAgent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/web-crawlers)', 'Meta-ExternalAgent'],
+    ['Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_5) AppleWebKit/605.1.15 Applebot/0.1', 'Applebot'],
+  ])('%s -> declared_bot %s', (userAgent, bot) => {
+    const out = classifyAnonTraffic(ua(userAgent))
+    expect(out.kind).toBe('declared_bot')
+    expect(out.bot).toBe(bot)
+    expect(out.deviceClass).toBe('bot')
+  })
+
+  it.each([
+    ['Mozilla/5.0 (compatible; AhrefsBot/7.0; +http://ahrefs.com/robot/)', 'generic_bot'],
+    ['Mozilla/5.0 (compatible; Baiduspider/2.0)', 'generic_spider'],
+    ['SomeCrawler/1.0', 'generic_crawler'],
+  ])('generic self-declared automation %s -> %s', (userAgent, bot) => {
+    const out = classifyAnonTraffic(ua(userAgent))
+    expect(out.kind).toBe('declared_bot')
+    expect(out.bot).toBe(bot)
+  })
+})
+
+describe('classifyAnonTraffic: browsers are human, with a device class', () => {
+  it.each([
+    [CHROME_WIN, 'Chrome', 'desktop'],
+    [SAFARI_MAC, 'Safari', 'desktop'],
+    [FIREFOX_LINUX, 'Firefox', 'desktop'],
+    [SAFARI_IPHONE, 'Safari', 'mobile'],
+    [CHROME_ANDROID_PHONE, 'Chrome', 'mobile'],
+    [CHROME_ANDROID_TABLET, 'Chrome', 'tablet'],
+  ])('%s -> human %s %s', (userAgent, family, device) => {
+    const out = classifyAnonTraffic(ua(userAgent))
+    expect(out.kind).toBe('human')
+    expect(out.bot).toBeNull()
+    expect(out.uaFamily).toBe(family)
+    expect(out.deviceClass).toBe(device)
+  })
+
+  it('sec-ch-ua-mobile breaks the tie when the UA carries no device signal', () => {
+    const bare = 'Mozilla/5.0 AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36'
+    expect(classifyAnonTraffic(ua(bare, { 'sec-ch-ua-mobile': '?1' })).deviceClass).toBe('mobile')
+    expect(classifyAnonTraffic(ua(bare, { 'sec-ch-ua-mobile': '?0' })).deviceClass).toBe('desktop')
+  })
+})
+
+describe('classifyAnonTraffic: undeclared automation is unknown, never named', () => {
+  it.each([
+    ['python-requests/2.31.0', 'python-requests'],
+    ['curl/8.4.0', 'curl'],
+    ['axios/1.6.0', 'axios'],
+    ['Go-http-client/1.1', 'Go-http-client'],
+    ['okhttp/4.12.0', 'okhttp'],
+  ])('%s -> unknown_automation (%s)', (userAgent, family) => {
+    const out = classifyAnonTraffic(ua(userAgent))
+    expect(out.kind).toBe('unknown_automation')
+    expect(out.bot).toBeNull()
+    expect(out.uaFamily).toBe(family)
+  })
+
+  it('a missing or empty user-agent is unknown_automation', () => {
+    for (const headers of [getter({}), ua('')]) {
+      const out = classifyAnonTraffic(headers)
+      expect(out.kind).toBe('unknown_automation')
+      expect(out.bot).toBeNull()
+      expect(out.uaFamily).toBe('unknown')
+      expect(out.deviceClass).toBe('unknown')
+    }
+  })
+})
+
+describe('classifyAnonTraffic: geo and language come from headers, first tag only', () => {
+  it('extracts and normalizes country, region, and primary language', () => {
+    const out = classifyAnonTraffic(ua(CHROME_WIN, {
+      'x-vercel-ip-country': 'us',
+      'x-vercel-ip-country-region': 'il',
+      'accept-language': 'en-US,en;q=0.9,fr;q=0.8',
+    }))
+    expect(out.country).toBe('US')
+    expect(out.region).toBe('IL')
+    expect(out.language).toBe('en-US')
+  })
+
+  it('returns nulls when the headers are absent', () => {
+    const out = classifyAnonTraffic(ua(CHROME_WIN))
+    expect(out.country).toBeNull()
+    expect(out.region).toBeNull()
+    expect(out.language).toBeNull()
+  })
+})
+
+describe('POST /api/collect', () => {
+  let infoSpy: jest.SpyInstance
+  beforeEach(() => {
+    infoSpy = jest.spyOn(console, 'info').mockImplementation(() => {})
+  })
+  afterEach(() => {
+    infoSpy.mockRestore()
+  })
+
+  function call(body: unknown, headers: Record<string, string> = {}, rawBody?: string) {
+    return POST(new NextRequest('http://localhost/api/collect', {
+      method: 'POST',
+      headers: { 'content-type': 'application/json', ...headers },
+      body: rawBody ?? JSON.stringify(body),
+    }))
+  }
+  const loggedEvent = () => JSON.parse(infoSpy.mock.calls[0][0] as string) as Record<string, unknown>
+
+  it('logs one structured line for a human page view and returns 204', async () => {
+    const res = await call(
+      { path: '/pricing', referrer: 'https://www.google.com/search?q=beezy+picks' },
+      { 'user-agent': CHROME_WIN, 'x-vercel-ip-country': 'US', 'x-vercel-ip-country-region': 'IL', 'accept-language': 'en-US,en;q=0.9' },
+    )
+    expect(res.status).toBe(204)
+    expect(infoSpy).toHaveBeenCalledTimes(1)
+    const event = loggedEvent()
+    expect(event).toMatchObject({
+      event: 'anon_traffic',
+      kind: 'human',
+      bot: null,
+      uaFamily: 'Chrome',
+      deviceClass: 'desktop',
+      country: 'US',
+      region: 'IL',
+      language: 'en-US',
+      path: '/pricing',
+      referrerHost: 'www.google.com',
+    })
+    expect(typeof event.ts).toBe('string')
+    // Host only: no referrer path/query and no raw user-agent ever reach the log.
+    const line = infoSpy.mock.calls[0][0] as string
+    expect(line).not.toContain('q=beezy')
+    expect(line).not.toContain('Mozilla')
+  })
+
+  it('classifies a declared bot UA in the logged event', async () => {
+    const res = await call({ path: '/ev', referrer: null }, { 'user-agent': 'ClaudeBot/1.0' })
+    expect(res.status).toBe(204)
+    expect(loggedEvent()).toMatchObject({ kind: 'declared_bot', bot: 'ClaudeBot', deviceClass: 'bot', referrerHost: null })
+  })
+
+  it('drops the event silently when Sec-GPC is 1', async () => {
+    const res = await call({ path: '/pricing', referrer: null }, { 'user-agent': CHROME_WIN, 'sec-gpc': '1' })
+    expect(res.status).toBe(204)
+    expect(infoSpy).not.toHaveBeenCalled()
+  })
+
+  it('rejects non-JSON, malformed, and out-of-vocabulary bodies without logging', async () => {
+    expect((await call(null, { 'content-type': 'text/plain' }, '{"path":"/x"}')).status).toBe(415)
+    expect((await call(null, {}, 'not json')).status).toBe(400)
+    expect((await call({ path: 'https://evil.example/x', referrer: null })).status).toBe(400)
+    expect((await call({ path: '/x', referrer: null, email: 'a@example.com' })).status).toBe(400)
+    expect((await call({ referrer: null })).status).toBe(400)
+    expect(infoSpy).not.toHaveBeenCalled()
+  })
+
+  it('rejects oversized bodies cheaply', async () => {
+    const res = await call({ path: '/x', referrer: `https://example.com/${'a'.repeat(3000)}` })
+    expect(res.status).toBe(413)
+    expect(infoSpy).not.toHaveBeenCalled()
+  })
+
+  it('strips query strings from the collected path', async () => {
+    const res = await call({ path: '/ev?token=secret', referrer: null }, { 'user-agent': CHROME_WIN })
+    expect(res.status).toBe(204)
+    expect(loggedEvent().path).toBe('/ev')
+    expect(infoSpy.mock.calls[0][0] as string).not.toContain('secret')
+  })
+})
```

#### beezy-vip/tests/middleware-matcher.test.ts (+1/-0)

```diff
diff --git a/beezy-vip/tests/middleware-matcher.test.ts b/beezy-vip/tests/middleware-matcher.test.ts
index 8db167c..f64023e 100644
--- a/beezy-vip/tests/middleware-matcher.test.ts
+++ b/beezy-vip/tests/middleware-matcher.test.ts
@@ -36,2 +36,3 @@ describe('middleware matcher coverage for session-reading API routes', () => {
     '/api/analytics',
+    '/api/collect',
     '/results',
```

## PR #203: feat(launch): opt-in waitlist email capture (pricing CTAs + signup)

- URL: https://github.com/lmaynor/mlb-betting/pull/203 | State: OPEN, unmerged | Branch: `feat/waitlist-email-capture` @ 207d2d981 -> main @ 4499b5b3a

### PR body

Opt-in launch waitlist: emails are collected only from visitors who type them into the site's own forms and submit. No scraping, no purchased lists, and the address is never written to server logs (route, proxy, and helper all avoid logging it; a jest test asserts the proxy console stays clean).

## Backend (Flask, main.py + new mlb/runners/waitlist.py)
- `POST /api/public/waitlist` accepts `{ email, source? }` behind the existing X-API-Key gate and CORS conventions (`_cors_headers` gained a methods parameter, default unchanged). The beezy-vip proxy is the only intended caller.
- New `waitlist_signups` table, DDL mirroring BetTracker (SERIAL on Postgres, AUTOINCREMENT sqlite variant; `CREATE TABLE IF NOT EXISTS` ensured lazily from the signup path, the `_ensure_proj_col` pattern): `id, email UNIQUE, source, consent BOOLEAN, created_at, updated_at` (ISO text, as elsewhere). No IP columns.
- Validation is repeated server-side; addresses are normalized (strip + lowercase) and deduped on the normalized value. A repeat signup returns `{ ok: true, status: "existing" }` and refreshes `source`/`updated_at` (the last_seen). Source is sanitized to `[a-z0-9_-]`, capped at 64, default `site`. Single opt-in: the form's consent copy is the consent, recorded in the `consent` column.
- No rate limiter exists on this service; abuse control for now is the API-key gate plus the proxy. Adding a limiter is a noted follow-up rather than built here.

## Frontend (beezy-vip)
- `POST /api/waitlist` proxy: validates shape before forwarding (invalid input never reaches upstream), attaches the server-side key, passes the upstream status through.
- New `WaitlistForm` component (email + submit, inline success/error, consent microcopy: launch updates only, no spam, never sold, unsubscribe any time). Wired into:
  - `/pricing`: the pre-launch "Join waitlist" CTAs no longer dead-end on Discord; they route to `/signup`, and a waitlist card with the form sits under the plan grid (`source=pricing`).
  - `/signup`: the pre-launch page is literally titled "Join the waitlist" but only offered Discord; the form now completes it (`source=signup`), Discord stays as the picks-now option.
  - Footer (pre-launch only): compact form in the brand column (`source=footer`).
- The form gates no public content.
- Privacy policy: new "Launch waitlist" bullet in section 2 (what is stored, launch updates only, no sale/sharing, unsubscribe, deletion on request via support@beezy.fyi) plus a matching line in section 3.

## Not included
- No confirmation or launch sending: that needs an ESP decision at launch time (transactional mail stays Clerk/Stripe; the iCloud mailbox is receive-only and is not used). Single opt-in with clear consent copy ships now; double opt-in is an option to revisit with the ESP choice.

## Tests
- Backend `tests/test_waitlist.py` (new, 23 tests): normalization/rejection (error never echoes the address), create/dedupe/case-normalization against a sqlite engine, route auth (401 without key), 200 created/existing, 400 on invalid, POST preflight. Existing `tests/test_public_api.py`: 58 passed.
- beezy-vip jest (new `tests/waitlist-route.test.ts` + `tests/waitlist-form.test.tsx`, 15 tests): proxy forwards valid input normalized with the server key, rejects 7 invalid shapes plus non-JSON without calling upstream, passes upstream status through, console never contains the address; form success / already-on-list / inline-error rendering and consent copy.
- Full beezy-vip jest: 1,108 passed, 7 skipped; the only 2 failures were the known load-sensitive `tests/odds-screen.test.ts` timing flake (passes standalone, 54/54). `npx tsc --noEmit` clean; eslint clean on touched files.

Awaiting Argon review per the usual process; not merged.

### Commits

- 207d2d9 feat(launch): opt-in waitlist email capture (backend endpoint + pricing/signup/footer forms)

### Diffstat

```
 beezy-vip/app/api/waitlist/route.ts       |  37 +++++++
 beezy-vip/app/legal/privacy/page.tsx      |   7 ++
 beezy-vip/app/signup/page.tsx             |  10 +-
 beezy-vip/components/landing/pricing.tsx  |  18 +++-
 beezy-vip/components/layout/footer.tsx    |   8 ++
 beezy-vip/components/ui/waitlist-form.tsx |  77 +++++++++++++++
 beezy-vip/tests/waitlist-form.test.tsx    |  53 ++++++++++
 beezy-vip/tests/waitlist-route.test.ts    |  93 ++++++++++++++++++
 main.py                                   |  39 +++++++-
 mlb/runners/waitlist.py                   | 103 ++++++++++++++++++++
 tests/test_waitlist.py                    | 154 ++++++++++++++++++++++++++++++
 11 files changed, 593 insertions(+), 6 deletions(-)
```

### Diff (1-line context)

#### beezy-vip/app/api/waitlist/route.ts (+37/-0)

```diff
diff --git a/beezy-vip/app/api/waitlist/route.ts b/beezy-vip/app/api/waitlist/route.ts
new file mode 100644
index 0000000..4ef9035
--- /dev/null
+++ b/beezy-vip/app/api/waitlist/route.ts
@@ -0,0 +1,37 @@
+import { NextRequest, NextResponse } from 'next/server'
+
+const API_URL = process.env.BETTING_API_URL ?? ''
+const API_KEY = process.env.BETTING_API_KEY ?? ''
+
+// Pragmatic shape check, repeated server-side by the backend. This first
+// pass keeps junk off the wire; the submitted address is never logged here.
+const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/
+
+export async function POST(req: NextRequest) {
+  if (!API_URL) return NextResponse.json({ error: 'API not configured' }, { status: 500 })
+
+  let body: unknown
+  try {
+    body = await req.json()
+  } catch {
+    return NextResponse.json({ error: 'Enter a valid email address' }, { status: 400 })
+  }
+
+  const rawEmail = (body as { email?: unknown } | null)?.email
+  const email = typeof rawEmail === 'string' ? rawEmail.trim().toLowerCase() : ''
+  if (email.length > 254 || !EMAIL_RE.test(email)) {
+    return NextResponse.json({ error: 'Enter a valid email address' }, { status: 400 })
+  }
+
+  const rawSource = (body as { source?: unknown } | null)?.source
+  const source = typeof rawSource === 'string' ? rawSource.slice(0, 64) : undefined
+
+  const res = await fetch(`${API_URL}/api/public/waitlist`, {
+    method: 'POST',
+    headers: { 'X-API-Key': API_KEY, 'Content-Type': 'application/json' },
+    body: JSON.stringify({ email, source }),
+    cache: 'no-store',
+  })
+  const data = await res.json().catch(() => ({}))
+  return NextResponse.json(data, { status: res.ok ? 200 : res.status })
+}
```

#### beezy-vip/app/legal/privacy/page.tsx (+7/-0)

```diff
diff --git a/beezy-vip/app/legal/privacy/page.tsx b/beezy-vip/app/legal/privacy/page.tsx
index 21d9338..7908ad0 100644
--- a/beezy-vip/app/legal/privacy/page.tsx
+++ b/beezy-vip/app/legal/privacy/page.tsx
@@ -30,2 +30,8 @@ export default function PrivacyPage() {
         </li>
+        <li>
+          <strong>Launch waitlist:</strong> if you join the pre-launch waitlist, we store your email address and which
+          page you signed up from. We use it only to send you launch updates about beezy.fyi. We never sell or share
+          it, every launch email will include an unsubscribe link, and you can ask us to delete it at any time by
+          emailing <a href={`mailto:${SITE_CONFIG.supportEmail}`}>{SITE_CONFIG.supportEmail}</a>.
+        </li>
         <li>
@@ -57,2 +63,3 @@ export default function PrivacyPage() {
         <li>To answer support requests and send service announcements.</li>
+        <li>To send launch updates to waitlist subscribers who asked for them.</li>
         <li>To prevent fraud and abuse and to comply with the law.</li>
```

#### beezy-vip/app/signup/page.tsx (+9/-1)

```diff
diff --git a/beezy-vip/app/signup/page.tsx b/beezy-vip/app/signup/page.tsx
index 6fb6927..b212a16 100644
--- a/beezy-vip/app/signup/page.tsx
+++ b/beezy-vip/app/signup/page.tsx
@@ -10,2 +10,3 @@ import { PRE_LAUNCH } from '@/lib/launch'
 import { DISCORD_URL } from '@/lib/links'
+import { WaitlistForm } from '@/components/ui/waitlist-form'
 
@@ -39,3 +40,3 @@ export default async function SignupPage() {
           </a>
-          <p className="mono mb-10 text-micro text-text-secondary">
+          <p className="mono mb-7 text-micro text-text-secondary">
             Paid access launches when systems clear the 200-bet gate.
@@ -43,2 +44,9 @@ export default async function SignupPage() {
 
+          <div className="mb-10 text-left">
+            <p className="times mb-3 text-headline-regular text-text-secondary">
+              Or get the launch by email instead:
+            </p>
+            <WaitlistForm source="signup" />
+          </div>
+
           {/* Live gate progress */}
```

#### beezy-vip/components/landing/pricing.tsx (+17/-1)

```diff
diff --git a/beezy-vip/components/landing/pricing.tsx b/beezy-vip/components/landing/pricing.tsx
index a6b5c94..2de0e93 100644
--- a/beezy-vip/components/landing/pricing.tsx
+++ b/beezy-vip/components/landing/pricing.tsx
@@ -12,2 +12,3 @@ import { cx } from '@/utils/cx'
 import { LEAGUES, type League } from '@/lib/tiers'
+import { WaitlistForm } from '@/components/ui/waitlist-form'
 
@@ -71,3 +72,5 @@ function Cta({ tier, sport, label, featured }: { tier: 'single_sport' | 'pro_mon
   if (PRE_LAUNCH) {
-    return <a href={DISCORD_URL} className={cx('w-full', featured ? 'btn btn-primary' : 'btn btn-ghost')}>Join waitlist</a>
+    // Pre-launch the CTA is the waitlist: /signup carries the opt-in form
+    // (and the Discord link for picks in the meantime).
+    return <Link href="/signup" className={cx('w-full', featured ? 'btn btn-primary' : 'btn btn-ghost')}>Join waitlist</Link>
   }
@@ -145,2 +148,15 @@ export function PricingSection() {
 
+      {PRE_LAUNCH && (
+        <div className={cx(CARD, 'mt-5 px-4.5 py-4')}>
+          <div className="ui-heading mb-1.5 text-mini text-text-secondary">Launch waitlist</div>
+          <p className="mb-3.5 max-w-[560px] text-body-regular text-text-secondary">
+            Paid access opens when the first system clears the 200-bet gate. Leave your email and we will tell you the
+            day it does, at the prices above.
+          </p>
+          <div className="max-w-[480px]">
+            <WaitlistForm source="pricing" />
+          </div>
+        </div>
+      )}
+
       <div className={cx(CARD, 'mt-5')}>
```

#### beezy-vip/components/layout/footer.tsx (+8/-0)

```diff
diff --git a/beezy-vip/components/layout/footer.tsx b/beezy-vip/components/layout/footer.tsx
index 4f5034f..f68f2b5 100644
--- a/beezy-vip/components/layout/footer.tsx
+++ b/beezy-vip/components/layout/footer.tsx
@@ -8,3 +8,5 @@ import { X_URL } from '@/lib/links'
 import { SITE_CONFIG } from '@/lib/site-config'
+import { PRE_LAUNCH } from '@/lib/launch'
 import { InstallAppButton } from '@/components/layout/install-app-button'
+import { WaitlistForm } from '@/components/ui/waitlist-form'
 
@@ -34,2 +36,8 @@ export function Footer() {
             </div>
+            {PRE_LAUNCH && (
+              <div className="mt-6 max-w-[320px]">
+                <div className="ui-heading mb-2 text-mini text-text-secondary">Launch waitlist</div>
+                <WaitlistForm source="footer" label="Notify me" />
+              </div>
+            )}
           </div>
```

#### beezy-vip/components/ui/waitlist-form.tsx (+77/-0)

```diff
diff --git a/beezy-vip/components/ui/waitlist-form.tsx b/beezy-vip/components/ui/waitlist-form.tsx
new file mode 100644
index 0000000..7d2c239
--- /dev/null
+++ b/beezy-vip/components/ui/waitlist-form.tsx
@@ -0,0 +1,77 @@
+'use client'
+
+import { useState } from 'react'
+
+// Pre-launch waitlist capture. The visitor types their own address into the
+// site's form and submits -- that submission is the consent (single opt-in;
+// the microcopy below says what they are signing up for). The address goes to
+// /api/waitlist and is never stored in the browser or logged.
+type Status = 'idle' | 'submitting' | 'done' | 'error'
+
+export function WaitlistForm({ source, label = 'Join the waitlist' }: { source: string; label?: string }) {
+  const [email, setEmail] = useState('')
+  const [status, setStatus] = useState<Status>('idle')
+  const [message, setMessage] = useState('')
+
+  async function submit(e: React.FormEvent) {
+    e.preventDefault()
+    if (status === 'submitting') return
+    setStatus('submitting')
+    setMessage('')
+    try {
+      const res = await fetch('/api/waitlist', {
+        method: 'POST',
+        headers: { 'Content-Type': 'application/json' },
+        body: JSON.stringify({ email: email.trim(), source }),
+      })
+      const data = await res.json().catch(() => ({}))
+      if (!res.ok) throw new Error(typeof data?.error === 'string' ? data.error : 'Something went wrong')
+      setStatus('done')
+      setMessage(
+        data?.status === 'existing'
+          ? "You're already on the list. We'll email you when paid access opens."
+          : "You're on the list. We'll email you when paid access opens.",
+      )
+    } catch (err) {
+      setStatus('error')
+      setMessage(err instanceof Error ? err.message : 'Something went wrong. Try again.')
+    }
+  }
+
+  if (status === 'done') {
+    return (
+      <p role="status" className="text-body-regular text-signal">
+        {message}
+      </p>
+    )
+  }
+
+  return (
+    <form onSubmit={submit} noValidate>
+      <div className="flex gap-2">
+        <input
+          type="email"
+          required
+          value={email}
+          onChange={e => setEmail(e.target.value)}
+          placeholder="you@email.com"
+          aria-label="Email address"
+          autoComplete="email"
+          className="mono min-w-0 flex-1 px-3 py-[9px] text-cozy text-text-primary"
+          style={{ background: 'var(--slate)', border: '1px solid var(--color-separator-border)', borderRadius: 'var(--radius)', outline: 'none' }}
+        />
+        <button type="submit" disabled={status === 'submitting'} className="btn btn-primary whitespace-nowrap">
+          {status === 'submitting' ? 'Joining...' : label}
+        </button>
+      </div>
+      {status === 'error' && (
+        <p role="alert" className="mt-2 text-caption-1-regular text-[#ef4444]">
+          {message}
+        </p>
+      )}
+      <p className="mt-2 text-caption-1-regular text-text-secondary">
+        Launch updates only. No spam, we never sell your address, and you can unsubscribe at any time.
+      </p>
+    </form>
+  )
+}
```

#### beezy-vip/tests/waitlist-form.test.tsx (+53/-0)

```diff
diff --git a/beezy-vip/tests/waitlist-form.test.tsx b/beezy-vip/tests/waitlist-form.test.tsx
new file mode 100644
index 0000000..e2dc90b
--- /dev/null
+++ b/beezy-vip/tests/waitlist-form.test.tsx
@@ -0,0 +1,53 @@
+import '@testing-library/jest-dom'
+import { fireEvent, render, screen, waitFor } from '@testing-library/react'
+import { WaitlistForm } from '@/components/ui/waitlist-form'
+
+function fillAndSubmit(email: string) {
+  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: email } })
+  const form = document.querySelector('form')
+  if (!form) throw new Error('form not rendered')
+  fireEvent.submit(form)
+}
+
+describe('WaitlistForm', () => {
+  let fetchMock: jest.Mock
+  beforeEach(() => {
+    fetchMock = jest.fn()
+    global.fetch = fetchMock as unknown as typeof fetch
+  })
+
+  it('shows the consent copy before signup', () => {
+    render(<WaitlistForm source="pricing" />)
+    expect(screen.getByText(/Launch updates only\. No spam/)).toBeInTheDocument()
+    expect(screen.getByText(/unsubscribe at any time/)).toBeInTheDocument()
+  })
+
+  it('submits the email with its source and shows the success state', async () => {
+    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ ok: true, status: 'created' }) })
+    render(<WaitlistForm source="pricing" />)
+    fillAndSubmit('fan@example.com')
+
+    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent("You're on the list"))
+    expect(fetchMock).toHaveBeenCalledTimes(1)
+    const [url, init] = fetchMock.mock.calls[0]
+    expect(url).toBe('/api/waitlist')
+    expect(JSON.parse(init.body)).toEqual({ email: 'fan@example.com', source: 'pricing' })
+  })
+
+  it('tells a repeat signup they are already on the list', async () => {
+    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ ok: true, status: 'existing' }) })
+    render(<WaitlistForm source="footer" label="Notify me" />)
+    fillAndSubmit('fan@example.com')
+
+    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent("You're already on the list"))
+  })
+
+  it('renders the server error inline and keeps the form usable', async () => {
+    fetchMock.mockResolvedValue({ ok: false, json: async () => ({ error: 'Enter a valid email address' }) })
+    render(<WaitlistForm source="signup" />)
+    fillAndSubmit('nope')
+
+    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('Enter a valid email address'))
+    expect(screen.getByLabelText('Email address')).toBeInTheDocument()
+  })
+})
```

#### beezy-vip/tests/waitlist-route.test.ts (+93/-0)

```diff
diff --git a/beezy-vip/tests/waitlist-route.test.ts b/beezy-vip/tests/waitlist-route.test.ts
new file mode 100644
index 0000000..5d4c937
--- /dev/null
+++ b/beezy-vip/tests/waitlist-route.test.ts
@@ -0,0 +1,93 @@
+/** @jest-environment node */
+import { NextRequest } from 'next/server'
+
+// POST /api/waitlist proxy: validates before forwarding to the backend's
+// /api/public/waitlist, attaches the server-side key, and never logs the
+// submitted address.
+async function call(body: unknown, rawBody?: string) {
+  jest.resetModules()
+  const env = process.env as Record<string, string | undefined>
+  env.BETTING_API_URL = 'https://api.example.test'
+  env['BETTING_API' + '_KEY'] = 'server-secret'
+  const { POST } = await import('@/app/api/waitlist/route')
+  const req = new NextRequest('http://localhost/api/waitlist', {
+    method: 'POST',
+    headers: { 'Content-Type': 'application/json' },
+    body: rawBody ?? JSON.stringify(body),
+  })
+  return POST(req)
+}
+
+describe('POST /api/waitlist', () => {
+  let fetchMock: jest.Mock
+  beforeEach(() => {
+    fetchMock = jest.fn().mockResolvedValue({
+      ok: true,
+      status: 200,
+      json: async () => ({ ok: true, status: 'created' }),
+    })
+    global.fetch = fetchMock as unknown as typeof fetch
+  })
+
+  it('forwards a valid signup to the backend with the server-side key', async () => {
+    const res = await call({ email: '  Fan@Example.COM ', source: 'pricing' })
+    expect(res.status).toBe(200)
+    expect(await res.json()).toEqual({ ok: true, status: 'created' })
+
+    expect(fetchMock).toHaveBeenCalledTimes(1)
+    const [url, init] = fetchMock.mock.calls[0]
+    expect(url).toBe('https://api.example.test/api/public/waitlist')
+    expect(init.method).toBe('POST')
+    expect(init.headers['X-API-Key']).toBe('server-secret')
+    // normalized before forwarding
+    expect(JSON.parse(init.body)).toEqual({ email: 'fan@example.com', source: 'pricing' })
+  })
+
+  it.each([
+    ['plain text', { email: 'not-an-email' }],
+    ['missing TLD', { email: 'fan@example' }],
+    ['space inside', { email: 'fan @example.com' }],
+    ['empty', { email: '' }],
+    ['non-string', { email: 42 }],
+    ['missing field', { source: 'pricing' }],
+    ['null body', null],
+  ])('rejects %s with 400 and never calls upstream', async (_label, body) => {
+    const res = await call(body)
+    expect(res.status).toBe(400)
+    expect(fetchMock).not.toHaveBeenCalled()
+  })
+
+  it('rejects a non-JSON body with 400 and never calls upstream', async () => {
+    const res = await call(null, '{not json')
+    expect(res.status).toBe(400)
+    expect(fetchMock).not.toHaveBeenCalled()
+  })
+
+  it('passes an upstream error status through', async () => {
+    fetchMock.mockResolvedValue({
+      ok: false,
+      status: 429,
+      json: async () => ({ error: 'slow down' }),
+    })
+    const res = await call({ email: 'fan@example.com' })
+    expect(res.status).toBe(429)
+    expect(await res.json()).toEqual({ error: 'slow down' })
+  })
+
+  it('never writes the submitted email to the console', async () => {
+    const spies = (['log', 'info', 'warn', 'error', 'debug'] as const).map(m =>
+      jest.spyOn(console, m).mockImplementation(() => {}),
+    )
+    try {
+      await call({ email: 'secret-person@example.com', source: 'footer' })
+      await call({ email: 'secret-person@example.com extra' })
+      for (const spy of spies) {
+        for (const args of spy.mock.calls) {
+          expect(JSON.stringify(args)).not.toContain('secret-person@example.com')
+        }
+      }
+    } finally {
+      spies.forEach(s => s.mockRestore())
+    }
+  })
+})
```

#### main.py (+35/-4)

```diff
diff --git a/main.py b/main.py
index fee8f8d..bfcdc4c 100644
--- a/main.py
+++ b/main.py
@@ -886,6 +886,7 @@ def dashboard():
 # ---------------------------------------------------------------------------
-# Public API -- read-only, authenticated with X-API-Key header
-# Used by the Beezy frontend.
+# Public API -- authenticated with X-API-Key header
+# Used by the Beezy frontend. Read-only except /api/public/waitlist (POST).
 # ---------------------------------------------------------------------------
 
+from mlb.runners.waitlist import add_waitlist_signup
 from mlb.runners.public_api import (
@@ -924,3 +925,3 @@ def _get_engine():
 
-def _cors_headers():
+def _cors_headers(methods="GET, OPTIONS"):
     origin = request.headers.get("Origin", "").rstrip("/")
@@ -929,3 +930,3 @@ def _cors_headers():
         "Access-Control-Allow-Origin":  allow_origin,
-        "Access-Control-Allow-Methods": "GET, OPTIONS",
+        "Access-Control-Allow-Methods": methods,
         "Access-Control-Allow-Headers": "X-API-Key, Content-Type",
@@ -1512,2 +1513,32 @@ def public_edge_enrich():
 
+@app.route("/api/public/waitlist", methods=["POST", "OPTIONS"])
+def public_waitlist():
+    """Pre-launch waitlist signup -- the public API's one write path.
+
+    The address comes from the site's own opt-in form via the beezy-vip
+    /api/waitlist proxy (which validates before forwarding); it is validated
+    again here and stored once, keyed on the normalized address. Resubmits
+    just refresh source/updated_at. The address is never logged here or in
+    mlb.runners.waitlist. No rate limiter exists on this service yet --
+    abuse control is the X-API-Key gate plus the proxy; adding a limiter is
+    a follow-up, not part of this route.
+    """
+    if request.method == "OPTIONS":
+        return "", 204, _cors_headers("POST, OPTIONS")
+    err = _auth_required(request)
+    if err:
+        return err
+    try:
+        data = request.get_json(silent=True) or {}
+        result = add_waitlist_signup(_get_engine(), data.get("email"), data.get("source"))
+        resp = jsonify({"ok": True, "status": result["status"]})
+        resp.headers.update(_cors_headers("POST, OPTIONS"))
+        return resp
+    except ValueError as exc:
+        return jsonify({"error": str(exc)}), 400
+    except Exception:
+        logger.exception("public_waitlist failed")
+        return jsonify({"error": "waitlist signup failed"}), 500
+
+
 @app.route("/model-health", methods=["GET", "POST"])
```

#### mlb/runners/waitlist.py (+103/-0)

```diff
diff --git a/mlb/runners/waitlist.py b/mlb/runners/waitlist.py
new file mode 100644
index 0000000..6eefa2b
--- /dev/null
+++ b/mlb/runners/waitlist.py
@@ -0,0 +1,103 @@
+"""
+mlb.runners.waitlist -- pre-launch waitlist signups for the public API.
+
+The one WRITE path in the public API surface: POST /api/public/waitlist
+(main.py) stores an email address a visitor typed into the site's own
+waitlist form (beezy-vip WaitlistForm, forwarded by the /api/waitlist proxy).
+Single opt-in: the form's consent copy is the consent, recorded in the
+`consent` column at signup time.
+
+Repeat signups are idempotent: rows are keyed on the normalized (stripped,
+lowercased) email, and a resubmission only refreshes source + updated_at.
+
+All queries use text() -- required for pg8000 named params (CONTEXT.md ss8).
+The email address is never logged by this module or its route, and
+normalize_email's ValueError never echoes the submitted value back.
+"""
+import re
+from datetime import datetime, timezone
+
+from sqlalchemy import text
+
+_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
+_MAX_EMAIL_LEN = 254
+_MAX_SOURCE_LEN = 64
+
+# Schema follows mlb_core.tracking.bet_tracker: SERIAL on Postgres, with a
+# sqlite variant (AUTOINCREMENT) swapped in for tests.
+_SCHEMA_SQL = """
+CREATE TABLE IF NOT EXISTS waitlist_signups (
+    id         SERIAL PRIMARY KEY,
+    email      TEXT NOT NULL UNIQUE,
+    source     TEXT,
+    consent    BOOLEAN NOT NULL DEFAULT TRUE,
+    created_at TEXT NOT NULL,
+    updated_at TEXT NOT NULL
+)
+"""
+
+_SCHEMA_SQL_SQLITE = _SCHEMA_SQL.replace(
+    "id         SERIAL PRIMARY KEY",
+    "id         INTEGER PRIMARY KEY AUTOINCREMENT",
+)
+
+
+def _now_iso() -> str:
+    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
+
+
+def normalize_email(email) -> str:
+    """Strip + lowercase a submitted address, or raise ValueError.
+
+    The error message is deliberately generic: routes surface it as the 400
+    body, and it must never contain the submitted address.
+    """
+    if not isinstance(email, str):
+        raise ValueError("invalid email address")
+    e = email.strip().lower()
+    if len(e) > _MAX_EMAIL_LEN or not _EMAIL_RE.match(e):
+        raise ValueError("invalid email address")
+    return e
+
+
+def _clean_source(source) -> str:
+    """Which site form produced the signup ('pricing', 'signup', 'footer', ...).
+    Anything unexpected collapses to 'site'; never stored raw."""
+    if not isinstance(source, str):
+        return "site"
+    s = re.sub(r"[^a-z0-9_-]", "", source.strip().lower())[:_MAX_SOURCE_LEN]
+    return s or "site"
+
+
+def ensure_waitlist_table(engine) -> None:
+    """CREATE TABLE IF NOT EXISTS, dialect-flavoured like BetTracker's schema.
+    Called from the signup path itself: the API can be the first process to
+    run after a deploy (same pattern as _ensure_proj_col in public_api)."""
+    ddl = _SCHEMA_SQL_SQLITE if engine.dialect.name == "sqlite" else _SCHEMA_SQL
+    with engine.begin() as conn:
+        conn.execute(text(ddl))
+
+
+def add_waitlist_signup(engine, email, source=None) -> dict:
+    """Insert a waitlist signup, or refresh source/updated_at if the email is
+    already on the list. Returns {"status": "created" | "existing"}.
+    Raises ValueError on a malformed email."""
+    e = normalize_email(email)
+    src = _clean_source(source)
+    now = _now_iso()
+    ensure_waitlist_table(engine)
+    with engine.begin() as conn:
+        existing = conn.execute(
+            text("SELECT id FROM waitlist_signups WHERE email = :email"),
+            {"email": e},
+        ).first()
+        conn.execute(
+            text(
+                "INSERT INTO waitlist_signups (email, source, consent, created_at, updated_at) "
+                "VALUES (:email, :source, :consent, :now, :now) "
+                "ON CONFLICT (email) DO UPDATE SET "
+                "source = excluded.source, updated_at = excluded.updated_at"
+            ),
+            {"email": e, "source": src, "consent": True, "now": now},
+        )
+    return {"status": "existing" if existing else "created"}
```

#### tests/test_waitlist.py (+154/-0)

```diff
diff --git a/tests/test_waitlist.py b/tests/test_waitlist.py
new file mode 100644
index 0000000..994e944
--- /dev/null
+++ b/tests/test_waitlist.py
@@ -0,0 +1,154 @@
+"""
+tests/test_waitlist.py -- POST /api/public/waitlist + mlb.runners.waitlist.
+
+Run with: pytest tests/test_waitlist.py -v
+"""
+import os
+
+import pytest
+from unittest.mock import patch, MagicMock
+
+# Set env vars before importing main (same pattern as test_public_api.py)
+os.environ.setdefault("SITE_API_KEY", "test-secret-key-abc123")
+os.environ.setdefault("MLB_GCS_BUCKET", "fake-bucket")
+
+from sqlalchemy import create_engine, text  # noqa: E402
+
+from mlb.runners.waitlist import (  # noqa: E402
+    add_waitlist_signup, ensure_waitlist_table, normalize_email,
+)
+
+VALID_KEY = "test-secret-key-abc123"
+
+
+def _engine():
+    return create_engine("sqlite://")
+
+
+def _rows(engine):
+    ensure_waitlist_table(engine)
+    with engine.connect() as conn:
+        return [dict(r) for r in conn.execute(
+            text("SELECT email, source, consent, created_at, updated_at FROM waitlist_signups")
+        ).mappings().all()]
+
+
+# ---------------------------------------------------------------------------
+# normalize_email
+# ---------------------------------------------------------------------------
+
+class TestNormalizeEmail:
+    def test_strips_and_lowercases(self):
+        assert normalize_email("  Fan@Example.COM ") == "fan@example.com"
+
+    @pytest.mark.parametrize("bad", [
+        "", "   ", "not-an-email", "missing@tld", "two@@example.com",
+        "space in@example.com", "@example.com", "a@.com", None, 42, ["a@b.co"],
+    ])
+    def test_rejects_invalid(self, bad):
+        with pytest.raises(ValueError):
+            normalize_email(bad)
+
+    def test_error_does_not_echo_the_address(self):
+        with pytest.raises(ValueError) as ei:
+            normalize_email("definitely not an email")
+        assert "definitely" not in str(ei.value)
+
+
+# ---------------------------------------------------------------------------
+# add_waitlist_signup (sqlite engine, same approach as test_public_api's
+# _ev_engine function-level tests)
+# ---------------------------------------------------------------------------
+
+class TestAddWaitlistSignup:
+    def test_valid_signup_is_created(self):
+        eng = _engine()
+        out = add_waitlist_signup(eng, "fan@example.com", source="pricing")
+        assert out == {"status": "created"}
+        rows = _rows(eng)
+        assert len(rows) == 1
+        assert rows[0]["email"] == "fan@example.com"
+        assert rows[0]["source"] == "pricing"
+        assert rows[0]["consent"] in (True, 1)
+        assert rows[0]["created_at"] and rows[0]["updated_at"]
+
+    def test_case_is_normalized_before_storage(self):
+        eng = _engine()
+        add_waitlist_signup(eng, "  Fan@Example.COM ")
+        rows = _rows(eng)
+        assert [r["email"] for r in rows] == ["fan@example.com"]
+
+    def test_duplicate_signup_is_idempotent_and_refreshes_source(self):
+        eng = _engine()
+        first = add_waitlist_signup(eng, "fan@example.com", source="pricing")
+        dupe = add_waitlist_signup(eng, "FAN@example.com", source="footer")
+        assert first["status"] == "created"
+        assert dupe["status"] == "existing"
+        rows = _rows(eng)
+        assert len(rows) == 1
+        assert rows[0]["source"] == "footer"
+
+    def test_invalid_email_stores_nothing(self):
+        eng = _engine()
+        with pytest.raises(ValueError):
+            add_waitlist_signup(eng, "nope")
+        assert _rows(eng) == []
+
+    def test_source_is_sanitized_never_stored_raw(self):
+        eng = _engine()
+        add_waitlist_signup(eng, "fan@example.com", source="javascript:alert(1)")
+        # only [a-z0-9_-] survive _clean_source -- punctuation is stripped
+        assert _rows(eng)[0]["source"] == "javascriptalert1"
+
+
+# ---------------------------------------------------------------------------
+# The Flask route (test client pattern from test_public_api.py)
+# ---------------------------------------------------------------------------
+
+@pytest.fixture(scope="module")
+def client():
+    mock_engine = MagicMock()
+    with patch("main._get_engine", return_value=mock_engine):
+        import main as m
+        m.app.config["TESTING"] = True
+        with m.app.test_client() as c:
+            yield c
+
+
+class TestWaitlistRoute:
+    def test_no_key_returns_401(self, client):
+        with patch("main.add_waitlist_signup") as fn:
+            r = client.post("/api/public/waitlist", json={"email": "fan@example.com"})
+        assert r.status_code == 401
+        fn.assert_not_called()
+
+    def test_valid_signup_returns_ok(self, client):
+        with patch("main.add_waitlist_signup", return_value={"status": "created"}) as fn:
+            r = client.post("/api/public/waitlist",
+                            json={"email": "fan@example.com", "source": "pricing"},
+                            headers={"X-API-Key": VALID_KEY})
+        assert r.status_code == 200
+        assert r.get_json() == {"ok": True, "status": "created"}
+        args = fn.call_args.args
+        assert args[1] == "fan@example.com" and args[2] == "pricing"
+
+    def test_repeat_signup_reports_existing(self, client):
+        with patch("main.add_waitlist_signup", return_value={"status": "existing"}):
+            r = client.post("/api/public/waitlist",
+                            json={"email": "fan@example.com"},
+                            headers={"X-API-Key": VALID_KEY})
+        assert r.status_code == 200
+        assert r.get_json()["status"] == "existing"
+
+    def test_invalid_email_returns_400(self, client):
+        with patch("main.add_waitlist_signup", side_effect=ValueError("invalid email address")):
+            r = client.post("/api/public/waitlist",
+                            json={"email": "nope"},
+                            headers={"X-API-Key": VALID_KEY})
+        assert r.status_code == 400
+        assert r.get_json() == {"error": "invalid email address"}
+
+    def test_options_preflight_allows_post(self, client):
+        r = client.options("/api/public/waitlist")
+        assert r.status_code == 204
+        assert "POST" in r.headers.get("Access-Control-Allow-Methods", "")
```

## PR #204: feat(seo): align Learn articles to search-relevant systems + restore Learn nav

- URL: https://github.com/lmaynor/mlb-betting/pull/204 | State: OPEN, unmerged | Branch: `feat/learn-system-coverage` @ 1fcf98df8 -> main @ 4499b5b3a

### PR body

For Argon review. Do not merge without approval.

Aligns the /learn guides to the systems and tools they support, rebuilds the two-way internal linking between the guides and the live system/board/tool pages, and restores Learn to the primary nav.

Scope note: the site has 12 live Learn articles, not 10. The two beyond the usual list (closing-line-value-clv, odds-boost-ev) were optimized too, and their missing content/learn/*.md copies were created.

## Article to system mapping

| Article | Mapped system / page |
|---|---|
| what-is-nrfi-betting | NRFI system: /picks/mlb/nrfi, /models/nrfi |
| nrfi-betting-strategy | NRFI system (the modeling side) |
| f5-betting-mlb | F5 system: /picks/mlb/f5, /models/f5 |
| mlb-strikeout-props-guide | Strikeout props: /picks/mlb/k, /models/k |
| mlb-home-run-props | Home run props: /picks/mlb/hr, /models/hr |
| how-to-remove-vig-odds | Odds & Vig Calculator (/tools/odds-calculator); the devig the Odds Terminal runs |
| implied-probability-calculator | Odds & Vig Calculator |
| kelly-criterion-sports-betting | Kelly Calculator (/tools/kelly-calculator); Odds Terminal stake sizing |
| line-movement-sports-betting | CLV Tracker (/tools/clv-tracker); Odds Terminal prices |
| closing-line-value-clv | CLV Tracker; the Models gate (/models) |
| odds-boost-ev | Boost EV Calculator (/tools/boost-ev) |
| machine-learning-sports-betting | Models and methodology (/models); Results ledger (/results) |

## Per-article changes

- **what-is-nrfi-betting**: retitled for definitional intent; new standalone meta description; the intro now states this guide owns the basics and hands modeling readers to the strategy guide; its strategy section is retitled "The Short Version" with a cross-link; "The Data" rewritten to the NRFI model's actual published signals with links to the model and picks pages; the unverifiable DraftKings popularity ranking deleted; Oakland Coliseum (stale) replaced with Petco Park.
- **nrfi-betting-strategy**: retitled off "data-driven"; new intro states the split (assumes the basics, links the definition guide); new "How Beezy's NRFI Model Does It" section separates the article's hand-built scoring screen from the production XGBoost model, linking the model and picks pages.
- **f5-betting-mlb**: retitled "What Is F5 Betting?"; model tie-in paragraph after the intro (starter SIERA, opponent wOBA, umpire run context, per the model spec) linking the F5 model and picks pages; the Kelly sizing line now links the Kelly guide; "prop props" typo fixed.
- **mlb-strikeout-props-guide**: retitled to pitcher strikeout over/unders; the K averages corrected from per-game to per-9 (same numbers, right unit); model paragraph added (Poisson regression, swinging-strike rate as top predictor) linking the K model and picks pages.
- **mlb-home-run-props**: title already matched intent, kept; Yes-price math corrected throughout (see Flagged); Oakland Coliseum replaced with Oracle Park; model-inputs paragraph added linking the HR model; HR picks added to Tools to Help.
- **how-to-remove-vig-odds**: title kept; new meta description; plain-text references converted to links (Odds & Vig Calculator, CLV guide); implied-probability cross-link added in the intro.
- **implied-probability-calculator**: retitled to lead with "Implied Probability Calculator"; the "check your work" section now points at the real Odds & Vig Calculator (enter both sides; it returns implied and fair probabilities plus the vig); cross-links to the vig-removal and Kelly guides.
- **kelly-criterion-sports-betting**: title kept; the stale "+EV Terminal" name corrected to Odds Terminal and linked; the plain-text calculator URL converted to a link; implied-probability cross-link added where p is defined.
- **line-movement-sports-betting**: retitled to lead with "Line Movement"; plain-text CLV guide and tracker references converted to links; the Odds Terminal added as the first tool in the tracking list.
- **closing-line-value-clv**: title kept; new meta description (the old one was a truncated intro); plain-text CLV Tracker reference converted to a link; cross-links to the line movement guide and, at the 200-bet gate, the Models page.
- **odds-boost-ev**: retitled off the superlative ("The Most Reliable +EV Bet You Will Ever Make"); step 1 links the vig-removal guide; the calculator paragraph links the Kelly guide (the calculator link already existed).
- **machine-learning-sports-betting**: retitled to lead with "Machine Learning for Sports Betting", keeping the closing-line hook; the stale "It's now 2024" passage fixed; links added to the CLV guide (step 4), the Kelly guide (pitfall 4), and the Results and Models pages in the transparency note.

Every article now carries 2–4 contextual in-body links to its mapped system, model, tool or sibling guide, at the point where a reader would act. Every description is a standalone meta description of 144–153 chars; before, most were the article's first paragraph, truncated mid-sentence by the 155-char summary helper.

## NRFI split

what-is-nrfi-betting owns the definitional/beginner intent (what the bet is, the odds, how it settles). nrfi-betting-strategy owns the modeling intent (how the probability is built, compared with the price, and bet). Each intro says so in its first lines, each links the other with a descriptive anchor, and the what-is piece's own strategy section is demoted to "The Short Version" pointing at the strategy guide. Neither article was deleted or merged.

## Systems with no article coverage (report only)

No new articles were written. Search-relevant systems with no guide:

- MLB: full-game moneyline (GAME), batter total bases, batter hits, stolen bases, pitcher outs, pitcher earned runs
- The Odds Terminal / +EV scanner itself (its devig math is covered by the vig guide; there is no scanner guide)
- NFL props (10 systems), NHL props (7), NBA props (10): unvalidated projection boards
- Soccer game systems (1X2, totals, BTTS, double chance, draw no bet)
- Game lines generally (spreads and totals outside F5)

## Inbound links and nav

Already in place and verified, unchanged: the NRFI, F5, HR and K system pages link their guides through SystemMethodology ("Read the guide to this market"), and the model detail pages link through the learnSlug values in lib/model-specs.ts.

Added, one per page, in each page's existing explainer slot:

- Kelly Calculator: Kelly guide link in the result-card note
- Odds & Vig Calculator: vig guide link in the "How it works" card
- Boost EV Calculator: odds-boost guide link in the result note
- /models: ML guide link at the end of Training Methodology

Skipped on purpose: the CLV Tracker (login-gated, noindex dashboard with no explainer slot; the CLV article is instead linked from the line movement and machine learning guides) and /ev (a live terminal with no explainer slot, and no scanner article exists).

Nav: Learn is appended to NAV in lib/ia.ts, with a doc line in the header comment. It renders in the desktop top nav (components/layout/nav.tsx maps NAV). The mobile bottom tab bar is a separate hardcoded five-tab component and is unchanged. tests/ia.test.ts is updated for the six labels, plus navActive and sectionFor assertions for /learn.

## Technical

- lib/articles-static.ts is the source of truth and all article edits went there. dateModified is 2026-11-06 on all 12 articles; the sitemap lastmod and the Article JSON-LD pick it up automatically (tests/aeo.test.ts pins both).
- content/learn/*.md regenerated from the TS source so the copies stop drifting: 4 had drifted (kelly-criterion, how-to-remove-vig, machine-learning, line-movement) and 2 were missing entirely (closing-line-value-clv, odds-boost-ev, now created).

## Flagged, not fixed

- **HR article pricing correction needs a human eye.** The worked examples priced a Yes home run like a moneyline: the opening example at -120/-120, a typical-odds table topping out at -150 (56–60% implied) for a market the same article rates at 0.3 HR/game, and scenario 2 calling a Yes bet underpriced at a 52% implied price against a 35–40% true probability. The example, the table and the three scenario prices now use plus-money prices consistent with the article's own HR rates. If the old numbers were intentional, revert that hunk.
- Legacy body claims that could not be verified against the site were left in place rather than rewritten wholesale: the strategy guide's 55% win-rate framing in its bankroll section, the strikeout guide's "within 0.5 strikeouts" market claim, the F5 guide's "studies show" lines, and recent-form framing in several bodies (the models themselves list recent-form features, so a purge is a bigger editorial call).
- The what-is NRFI "The Data" section was the exception: it described this site's own tracking, so it was rewritten to the model's published signals (lib/model-specs.ts, lib/pick-systems.ts) and its invented baseline stats were removed.

## Tests

- npx tsc --noEmit: clean.
- Full jest: 1,093 passed, 7 skipped, 2 failed. Both failures are tests/odds-screen.test.ts performance-timing assertions under full-suite load; that suite passes 54/54 on its own. Known flake, unrelated to this change.
- Targeted suites (markdown, aeo, ia, tokens, no-slop-ui): 127/127.
- npx next build: succeeds. All 12 /learn/[slug] pages prerender as SSG; the rendered HTML was spot-checked for the new title, meta description and in-body links. (Two API routes log BETTING_API_URL errors during build in this environment; pre-existing and unrelated.)

### Commits

- 1fcf98d feat(seo): align Learn articles to search-relevant systems + restore Learn nav

### Diffstat

```
 beezy-vip/app/models/page.tsx                      |   1 +
 beezy-vip/app/tools/boost-ev/page.tsx              |   3 +-
 beezy-vip/app/tools/kelly-calculator/page.tsx      |   2 +-
 beezy-vip/app/tools/odds-calculator/page.tsx       |   2 +-
 beezy-vip/content/learn/closing-line-value-clv.md  |  38 ++++
 beezy-vip/content/learn/f5-betting-mlb.md          |   8 +-
 beezy-vip/content/learn/how-to-remove-vig-odds.md  |  86 +++------
 .../learn/implied-probability-calculator.md        |  12 +-
 .../learn/kelly-criterion-sports-betting.md        | 167 +++-------------
 .../content/learn/line-movement-sports-betting.md  |  49 ++---
 .../learn/machine-learning-sports-betting.md       |  23 ++-
 beezy-vip/content/learn/mlb-home-run-props.md      |  31 +--
 .../content/learn/mlb-strikeout-props-guide.md     |  10 +-
 beezy-vip/content/learn/nrfi-betting-strategy.md   |  12 +-
 beezy-vip/content/learn/odds-boost-ev.md           |  40 ++++
 beezy-vip/content/learn/what-is-nrfi-betting.md    |  25 +--
 beezy-vip/lib/articles-static.ts                   | 211 +++++++++++----------
 beezy-vip/lib/ia.ts                                |   4 +-
 beezy-vip/tests/ia.test.ts                         |   6 +-
 19 files changed, 346 insertions(+), 384 deletions(-)
```

### Diff (1-line context)

#### beezy-vip/app/models/page.tsx (+1/-0)

```diff
diff --git a/beezy-vip/app/models/page.tsx b/beezy-vip/app/models/page.tsx
index 04be79e..b1435e4 100644
--- a/beezy-vip/app/models/page.tsx
+++ b/beezy-vip/app/models/page.tsx
@@ -134,2 +134,3 @@ export default async function ModelsPage({ searchParams }: { searchParams: Promi
         ))}
+        <p className="text-body-2-regular text-text-secondary mt-2.5">Why the routine matters, and how models fail without it: <Link href="/learn/machine-learning-sports-betting" className="text-link no-underline hover:underline">machine learning for sports betting</Link>.</p>
       </section>
```

#### beezy-vip/app/tools/boost-ev/page.tsx (+2/-1)

```diff
diff --git a/beezy-vip/app/tools/boost-ev/page.tsx b/beezy-vip/app/tools/boost-ev/page.tsx
index 4db9a74..af78951 100644
--- a/beezy-vip/app/tools/boost-ev/page.tsx
+++ b/beezy-vip/app/tools/boost-ev/page.tsx
@@ -88,3 +88,4 @@ export default function BoostEvPage() {
                 ? 'Positive EV: the boosted price pays more than the fair probability implies. Max out the boost limit if the Kelly fraction supports it.'
-                : 'Negative EV: even boosted, this price is below fair value. Skip it.'}
+                : 'Negative EV: even boosted, this price is below fair value. Skip it.'}{' '}
+              New to boosts? <a href="/learn/odds-boost-ev" className="text-link underline">How to tell if a boost is actually +EV</a>.
             </p>
```

#### beezy-vip/app/tools/kelly-calculator/page.tsx (+1/-1)

```diff
diff --git a/beezy-vip/app/tools/kelly-calculator/page.tsx b/beezy-vip/app/tools/kelly-calculator/page.tsx
index 271d447..df0e001 100644
--- a/beezy-vip/app/tools/kelly-calculator/page.tsx
+++ b/beezy-vip/app/tools/kelly-calculator/page.tsx
@@ -68,3 +68,3 @@ export default function KellyCalculatorPage() {
           <div className="py-3.5 px-5">
-            <p className="times text-compact text-text-secondary leading-[1.6]">Half Kelly is recommended for most bettors. Full Kelly maximizes long-run growth but requires accurate probability estimates.</p>
+            <p className="times text-compact text-text-secondary leading-[1.6]">Half Kelly is recommended for most bettors. Full Kelly maximizes long-run growth but requires accurate probability estimates. New to the formula? The <a href="/learn/kelly-criterion-sports-betting" className="text-link underline">Kelly Criterion guide</a> works a full example.</p>
           </div>
```

#### beezy-vip/app/tools/odds-calculator/page.tsx (+1/-1)

```diff
diff --git a/beezy-vip/app/tools/odds-calculator/page.tsx b/beezy-vip/app/tools/odds-calculator/page.tsx
index b82bf71..e6ffdaf 100644
--- a/beezy-vip/app/tools/odds-calculator/page.tsx
+++ b/beezy-vip/app/tools/odds-calculator/page.tsx
@@ -60,3 +60,3 @@ export default function OddsCalculatorPage() {
         <div className="mono text-micro text-text-secondary mb-2.5">How it works</div>
-        <p className="times text-compact text-text-secondary leading-[1.6] mb-2">Books build a margin (vig) into their lines. Removing the vig reveals the true probability each side wins.</p>
+        <p className="times text-compact text-text-secondary leading-[1.6] mb-2">Books build a margin (vig) into their lines. Removing the vig reveals the true probability each side wins. The full method, with worked examples, is in <a href="/learn/how-to-remove-vig-odds" className="text-link underline">how to remove vig</a>.</p>
         <p className="times text-compact text-text-secondary leading-[1.6]">If your model assigns a higher probability than the fair probability, you have an edge. Use the <a href="/tools/kelly-calculator" className="text-link underline">Kelly Calculator</a> to size your stake.</p>
```

#### beezy-vip/content/learn/closing-line-value-clv.md (+38/-0)

```diff
diff --git a/beezy-vip/content/learn/closing-line-value-clv.md b/beezy-vip/content/learn/closing-line-value-clv.md
new file mode 100644
index 0000000..14d42f8
--- /dev/null
+++ b/beezy-vip/content/learn/closing-line-value-clv.md
@@ -0,0 +1,38 @@
+# Closing Line Value: A Better Test Than ROI
+
+## The problem with ROI
+
+Imagine a model that shows +10% ROI over 400 backtested bets. Sounds like edge. Now ask one question: **could you have actually gotten those prices?**
+
+Historical odds databases are full of stale quotes -- lines captured once a day, hours before they corrected. A model can look brilliant against a soft, out-of-date price and be worthless against the price that actually existed at bet time. ROI measured against stale lines is not edge; it is an artifact of the data.
+
+Sample size does not save you either. Betting outcomes have enormous variance: at typical -110 prop pricing, a bettor with ZERO edge will show +5% ROI or better over 200 bets roughly one time in four. Most "hot streaks" you see posted online are exactly this.
+
+## What CLV measures
+
+**Closing Line Value** compares the price you bet to the price the market closed at:
+
+> CLV % = (your decimal odds / closing decimal odds) - 1
+
+If you bet a home run prop at +450 and it closes at +400, you beat the close by about 11%. If you bet +450 and it closes +500, the market moved against you.
+
+Why does this matter more than whether the bet won? Because the closing line is the sharpest number in the market -- it has absorbed every injury report, lineup card, weather update, and every dollar of informed money. Beating the close is widely used as a test of skill: **bettors who consistently take better prices than the close tend to be profitable over time**, whatever their recent win-loss record says. The moves themselves (sharp money, public money, late information) are covered in the [line movement guide](/learn/line-movement-sports-betting).
+
+## Why CLV is leakage-proof
+
+ROI can be inflated by accident: train a model on data that overlaps the backtest window and it will "predict" games it has already seen. CLV is much harder to fool this way, because it is measured on prices that moved after you bet. Either the line moved toward your bet, or it did not. It requires no settled outcomes, resolves within hours, and reaches statistical significance far faster than win-loss records -- a meaningful CLV signal shows up in about 100 bets, where ROI needs 1,000+.
+
+That is why CLV matters to us. Today a Beezy system needs at least 200 settled bets, a positive ROI and good calibration before it can leave paper mode (the [Models](/models) page shows each system's sample and status), and we are moving toward a CLV requirement as well. A system that shows positive ROI but flat-or-negative CLV may be beating a soft historical line rather than the market, so we treat it as unproven. Track it yourself in the [CLV Tracker](/tools/clv-tracker).
+
+## How to use CLV yourself
+
+1. **Record the price at bet time.** Screenshot or log the exact odds you got.
+2. **Record the close.** Capture the same market's final pre-game price at your book or a sharp reference.
+3. **Compute CLV per bet and average it.** A sustained average above +1-2% with a decent sample is real evidence of edge. An average near zero means your wins are variance.
+4. **Diagnose by segment.** Positive CLV on strikeout props but negative on moneylines tells you where your process actually works.
+
+One warning: CLV against ONE soft book's close can flatter you (their close may itself be off-market). The gold standard is CLV against the sharpest available close -- Pinnacle where quoted, or a multi-book consensus.
+
+## The takeaway
+
+Win rate tells you what happened. CLV tells you whether it was skill. If you track one number about your own betting, make it this one.
```

#### beezy-vip/content/learn/f5-betting-mlb.md (+5/-3)

```diff
diff --git a/beezy-vip/content/learn/f5-betting-mlb.md b/beezy-vip/content/learn/f5-betting-mlb.md
index f5df6bb..cefe225 100644
--- a/beezy-vip/content/learn/f5-betting-mlb.md
+++ b/beezy-vip/content/learn/f5-betting-mlb.md
@@ -1,2 +1,2 @@
-# First 5 Innings (F5) Betting Explained
+# What Is F5 Betting? First 5 Innings Lines Explained
 
@@ -10,2 +10,4 @@ F5 markets exist on most DraftKings games during the regular season. The odds ar
 
+Beezy prices this market with a trained [F5 model](/models/f5) built on starter SIERA, opponent wOBA and umpire run context. Its plays post to the [F5 picks](/picks/mlb/f5) board and settle in the public results.
+
 ## Why It Matters
@@ -118,3 +120,3 @@ F5 bets have a higher win rate than full-game (roughly 52–54% for both sides c
 
-Use Kelly sizing:
+Use [Kelly sizing](/learn/kelly-criterion-sports-betting):
 - 2–3% Kelly for F5 bets with edge
@@ -154,2 +156,2 @@ Start with 30–50 F5 bets. If you're hitting 52%+ at -110, you've found an edge
 
-The pros start with moneyline betting (full game or F5) before moving to prop props because it teaches market structure and variance. Master this first.
+The pros start with moneyline betting (full game or F5) before moving to props because it teaches market structure and variance. Master this first.
```

#### beezy-vip/content/learn/how-to-remove-vig-odds.md (+26/-60)

```diff
diff --git a/beezy-vip/content/learn/how-to-remove-vig-odds.md b/beezy-vip/content/learn/how-to-remove-vig-odds.md
index 8318944..71d4f9c 100644
--- a/beezy-vip/content/learn/how-to-remove-vig-odds.md
+++ b/beezy-vip/content/learn/how-to-remove-vig-odds.md
@@ -12,3 +12,3 @@ That extra 4.76% is pure profit for the house—the vig.
 
-Removing vig lets you see what the *true* market probability is, stripped of the house's edge. This is critical for identifying which side is mispriced.
+Removing vig lets you see what the *true* market probability is, stripped of the house's edge. This is critical for identifying which side is mispriced. It starts from implied probability; if that conversion is new, read [how to calculate implied probability](/learn/implied-probability-calculator) first.
 
@@ -84,75 +84,41 @@ Which book is more confident in the home team?
 Remove vig from Book A:
-- Home: 52.38% / 1.0476 = 50%
+- Total: 52.38% + 52.38% = 104.76%
+- Home: 52.38% / 1.0476 = 50.00%
 
 Remove vig from Book B:
-- Home: 54.55% / 1.0545 = 51.71%
+- Total: 54.55% + 50.00% = 104.55%
+- Home: 54.55% / 1.0455 = 52.17%
 
-**Book B is more confident in the home team** (51.71% vs 50%). The -120 odds aren't just worse for you—they indicate the book actually thinks the home team is more likely.
+**Book B is more confident in the home team** (52.17% vs 50.00%, a gap of 2.17 points). The -120 price is not just worse for a home bettor; it says the book thinks the home team is more likely to win.
 
-## The CRA Method (Closing Line Algorithm)
+## Using vig-free prices to measure closing line value
 
-Professional bettors use vig removal to track **closing line value** (CLV)—how your win probability compares to where the market settled.
+Vig-free probabilities are how you compare a price you took with where the market finished.
 
-```
-1. Get vig-free probability at time of bet
-2. Get vig-free probability at closing line (game time)
-3. If you bet higher than closing, you have CLV
-```
-
-Example:
-- You bet home team at -110 (52.38% implied, 50% vig-free)
-- Market closes at -120 (54.55% implied, 51.71% vig-free)
-- Your estimated prob: 52% (0.52 vig-free)
-- You bet at 50% vig-free, market closed at 51.71% vig-free
-- You got worse odds than the market eventually settled on—no CLV
-
-## Quick Vig Removal for -110 Both Sides
-
-When you see -110 on both sides, the vig-free breakdown is **50-50**.
-
-Just remember: **At -110/-110, remove 4.76% from each side.**
-
-- 52.38% → 50%
-- Any other odds: use the full formula above
+- You bet the home team when the market was -110 / -110 (50.00% vig-free).
+- The market closes at -120 / +100 (52.17% vig-free for the home team).
+- The market moved toward your side, so the price you took was better than the close. That is **positive closing line value**.
 
-## Vig Removal for Moneyline Pairs
+A simple rule: if the vig-free probability at the close is higher than the probability implied by the price you took, you beat the close. See the [CLV guide](/learn/closing-line-value-clv) for more.
 
-DraftKings and FanDuel always show a sportsbook moneyline. Here's the fast way:
+## Quick vig removal for -110 on both sides
 
-**If the odds are close to -110/-110:**
-- Just split the difference. If it's -110/-110, vig-free is 50-50.
-- If it's -115/-115, vig-free is roughly 49.5-50.5 (slightly higher vig).
-
-**If the odds are asymmetric (e.g., -150/+120):**
-- Use the formula above. Don't skip this—asymmetric odds can hide real market disagreement.
-
-## The Closing Line Value (CLV) Concept
-
-Track your bets against closing line:
-
-```
-if vig_free_opening > vig_free_closing:
-    you_have_positive_clv = True
-```
+When you see -110 on both sides, the vig-free breakdown is **50-50**. The two implied probabilities add to 104.76%, so about 2.38 points of vig sits on each side.
 
-Pros with consistent positive CLV are the ones who beat the market long-term. Your closing line value (not just hit rate) is the real measure of edge.
+- 52.38% becomes 50.00%
+- Any other pair of odds: use the full formula above
 
-Example:
-- You bet Pitcher K Over at -120 (54.55% implied, 51.71% vig-free)
-- You estimate 56% true probability
-- Market closes at -130 (56.86% implied, 54.0% vig-free)
-- You got a better deal than the market eventually agreed to
-- Positive CLV
+## Vig removal for moneyline pairs
 
-## The Caveat: Vig Removal Is Additive
+**If the odds are symmetric (-115 / -115):** the fair price is still 50-50, and the vig is larger (the two sides add to 106.98%).
 
-Vig removal assumes the book's probabilities are proportional. In reality, books sometimes misprice both sides (e.g., if a prop is illiquid, they might quote -120/-120 instead of -110/-110).
+**If the odds are asymmetric (for example -150 / +120):** use the formula. 60.00% + 45.45% = 105.45%, so the fair split is 56.90% / 43.10%. Do not skip this: asymmetric odds can hide real market disagreement.
 
-Vig removal smooths this out *as if* both sides were mispriced equally. It's not perfect, but it's the industry standard.
+## The caveat: proportional removal is a simplification
 
-## Tools to Help
+Dividing each side by the total assumes the book spread its margin in proportion to each side's probability. Books often shade favorites and longshots differently, and thin markets (props) can be mispriced on both sides at once. Other methods exist, but proportional removal is the common default.
 
-Most modern sports betting apps show implied probability already. If you want to remove vig:
+## Tools to help
 
-1. Calculate implied probability for each side
+1. Calculate the implied probability for each side
 2. Add them together
@@ -161,7 +127,7 @@ Most modern sports betting apps show implied probability already. If you want to
 
-Or use an online calculator (search "vig removal calculator").
+Or let the free [Odds & Vig Calculator](/tools/odds-calculator) do it.
 
-## The Bottom Line
+## The bottom line
 
-Removing vig lets you compare how different books value the same bet. A book pricing -120 isn't just offering worse odds—it's saying the outcome is 1.71 percentage points more likely (in vig-free terms).
+Removing vig lets you compare how different books value the same bet. A book pricing the home team at -120 / +100 is saying the home team is 2.17 points more likely than a book at -110 / -110.
 
```

#### beezy-vip/content/learn/implied-probability-calculator.md (+6/-6)

```diff
diff --git a/beezy-vip/content/learn/implied-probability-calculator.md b/beezy-vip/content/learn/implied-probability-calculator.md
index 6b83307..4717665 100644
--- a/beezy-vip/content/learn/implied-probability-calculator.md
+++ b/beezy-vip/content/learn/implied-probability-calculator.md
@@ -1,2 +1,2 @@
-# How to Calculate Implied Probability from Odds
+# Implied Probability Calculator: Convert Odds to Probability
 
@@ -69,3 +69,3 @@ Example: -110 on each side of a moneyline
 
-That extra 4.76% is the **vig** (juice). It's the house's profit margin.
+That extra 4.76% is the **vig** (juice). It's the house's profit margin. Stripping that margin out to get fair odds is its own step: [how to remove vig](/learn/how-to-remove-vig-odds).
 
@@ -100,3 +100,3 @@ Example:
 
-If your edge is consistently positive across a large sample of bets, you have a profitable strategy.
+If your edge is consistently positive across a large sample of bets, you have a profitable strategy. An edge is a probability gap, not a stake: the [Kelly Criterion](/learn/kelly-criterion-sports-betting) is what turns it into one.
 
@@ -128,5 +128,5 @@ Your job as a bettor is to find these mispricings before the sharps do.
 
-Use an online implied probability calculator to verify your math:
-1. Enter the American odds
-2. Calculator shows implied probability
+Use the [Odds & Vig Calculator](/tools/odds-calculator) to verify your math:
+1. Enter both sides of the market
+2. The calculator shows each side's implied probability, the vig-free fair probability and the vig
 3. Compare to your estimate
```

#### beezy-vip/content/learn/kelly-criterion-sports-betting.md (+28/-139)

```diff
diff --git a/beezy-vip/content/learn/kelly-criterion-sports-betting.md b/beezy-vip/content/learn/kelly-criterion-sports-betting.md
index 5bc5fa9..196b03b 100644
--- a/beezy-vip/content/learn/kelly-criterion-sports-betting.md
+++ b/beezy-vip/content/learn/kelly-criterion-sports-betting.md
@@ -2,8 +2,8 @@
 
-## What Is It?
+## What it is
 
-The **Kelly Criterion** is a mathematical formula that tells you what *fraction* of your bankroll to wager on a bet, given your edge and the odds.
+The **Kelly Criterion** is a formula for what fraction of your bankroll to bet when you believe you have an edge. It maximizes long-run growth without risking ruin, but only if your win probability is right.
 
 ```
-kelly_fraction = (edge × odds_ratio - 1) / (odds_ratio - 1)
+f = (p x d - 1) / (d - 1)
 ```
@@ -11,150 +11,39 @@ kelly_fraction = (edge × odds_ratio - 1) / (odds_ratio - 1)
 Where:
-- **edge** = your true win probability minus the implied probability from the odds
-- **odds_ratio** = (your payout on a win + stake) / stake
+- **f** = the fraction of your bankroll to bet
+- **p** = your estimated probability that the bet wins
+- **d** = the decimal odds (-110 is 1.909, +150 is 2.50, +100 is 2.00)
 
-In plain English: Kelly sizes your bet so your bankroll grows as fast as possible *without* risking ruin.
+If p x d is 1 or less, f is zero or negative and the answer is simply: do not bet.
 
-## Why It Matters
+Everything depends on p, your own probability. If converting a price into a probability is new, start with [implied probability](/learn/implied-probability-calculator).
 
-The Kelly Criterion isn't just a formula—it's the **optimal growth rate** for repeated bets with edge. Bet too small and you're leaving money on the table. Bet too big and you risk catastrophic losses from normal variance.
+## Worked example: 55% at -110
 
-Underfunding good bets costs you money. Overfunding any bet—even with positive edge—can wipe you out in a bad streak.
+- Decimal odds: 1.909
+- p x d = 0.55 x 1.909 = 1.050
+- f = (1.050 - 1) / (1.909 - 1) = 0.055
 
-## The Math (Simple Version)
+Full Kelly says bet 5.5% of your bankroll, which is $55 on $1,000. The book's price implies 52.4% (that is the break-even win rate at -110), so a 55% estimate is an edge of about 2.6 points.
 
-Let's say you have a $1,000 bankroll and you find a bet where:
-- **You think it's 55% to hit** (your analysis)
-- **The book prices it at 52%** (the odds imply this)
-- **Odds are -110** (American format)
+## More examples
 
-First, convert to odds ratio:
-- At -110, you risk $1.10 to win $1
-- odds_ratio = 2.10 / 1.10 ≈ 1.909
+- 52% at -110: p x d is 0.993, so f is -0.8%. No bet. A 52% win rate does not beat -110.
+- 55% at -110: f = 5.5%.
+- 60% at -110: f = 16.0%. This is why overestimating your probability is dangerous: five points of error triples the stake.
+- 45% at +150: f = 8.3%.
+- 55% at +100: f = 10.0%.
 
-Your edge in decimal:
-- 0.55 - 0.52 = 0.03 (3 percentage points)
+## Why most people bet a fraction
 
-Kelly fraction:
-```
-(0.03 × 1.909 - 1) / (1.909 - 1)
-= (0.0572 - 1) / 0.909
-= -0.943 / 0.909
-≈ -1.04
-```
-
-Wait—that's *negative*. That means **don't bet**. Your edge isn't large enough to overcome -110 juice.
-
-Now let's say you find a 55% edge at -120 (better odds):
-- odds_ratio = 2.20 / 1.20 ≈ 1.833
-- edge = 0.05
-
-Kelly:
-```
-(0.05 × 1.833 - 1) / (1.833 - 1)
-= (0.0917 - 1) / 0.833
-= -0.908 / 0.833
-≈ -1.09
-```
-
-Still negative. You need a *bigger* edge or *better* odds.
-
-One more: 57% confidence, -110 odds:
-- edge = 0.57 - 0.52 = 0.05
-- odds_ratio = 1.909
-- Kelly = (0.05 × 1.909 - 1) / 0.909 = -0.9045 / 0.909 ≈ -0.995
-
-*Still* negative.
-
-Finally: 60% confidence, -110 odds:
-- edge = 0.60 - 0.52 = 0.08
-- odds_ratio = 1.909
-- Kelly = (0.08 × 1.909 - 1) / 0.909 = 0.0572 / 0.909 ≈ 0.063
-
-**6.3% of bankroll.** On $1,000, that's $63 per bet.
-
-## The Insights
-
-### 1. High Juice Kills Small Edges
-At -110 odds, you need roughly 5–6% edge to make Kelly positive. This is why casual bettors *feel* like they need huge edges—they do, because of the vig.
-
-At -105 (where sharp books operate), you need 4–5%. At -100 (a fair market with no vig), you need just over 2%.
-
-### 2. Kelly Scales with Bankroll
-If you have $10,000 instead of $1,000, Kelly tells you to bet $630 instead of $63. The *percentage* stays the same (6.3%), but the dollar amount grows with bankroll.
-
-### 3. You Can Never Overbett Kelly
-If Kelly says 6.3% and you bet 6.3%, the math guarantees the maximum expected value growth. If you bet 7%, you're slightly suboptimal but still profitable (if your edge is real). If you bet 10%, you're taking on more risk than necessary and your expected long-term growth *decreases*.
-
-## Full Kelly vs. Half Kelly vs. Quarter Kelly
-
-Pro bettors rarely use *full Kelly*. Here's why:
-
-- **Full Kelly (100%):** Theoretically optimal, but requires perfect edge estimation. One miscalibration and you can lose 25%+ of bankroll in a bad streak.
-- **Half Kelly (50%):** The practical choice. You keep most of Kelly's growth (roughly 75% of the optimal growth rate) while cutting max drawdown in half.
-- **Quarter Kelly (25%):** Conservative. For bettors new to a market or unsure of their model.
-
-Most professional bettors use **half Kelly** or **Kelly / 1.5** and adjust down further when uncertainty is high.
-
-## The Bankroll Growth Chart
-
-With full Kelly and consistent edge:
-
-| Bets Won | Bankroll Growth (full Kelly) | Bankroll Growth (half Kelly) |
-|---|---|---|
-| 100 | 1.4x | 1.2x |
-| 500 | 3.8x | 2.1x |
-| 1,000 | 14.4x | 4.6x |
-
-The exponential curve is why Kelly wins long-term. But the *downside* is dramatic too: a bad 100-bet stretch with miscalibrated edge can cut your bankroll 30%.
-
-## Common Mistakes
-
-### Mistake 1: Using Model Confidence as Edge
-Your model says 60% confidence. That's *not* your edge—that's your prediction. Your edge is how much better you are than the market.
-
-If the book also predicts 60% (at +100 odds), your edge is 0%. Kelly says bet 0.
-
-### Mistake 2: Overstating Edge
-Most bettors think they have 5–10% edge. Statistically, 85% of them don't. Be conservative. If you're new to a market, assume half the edge you think you have.
-
-### Mistake 3: Not Accounting for Model Error
-Kelly assumes your probability estimate is accurate. But models have calibration error (you say 60%, actual hit rate is 56%). If your model is off by 2%, your Kelly fraction should be cut in half.
-
-### Mistake 4: Forgetting Vig
-The house takes juice. At -110, that's 4.5% of the market's total probability mass. This is *already* in the odds. Don't "double-count" it.
-
-## The Real-World Formula
-
-For sports bettors, this is the practical version:
-
-```
-kelly_fraction = (your_hit_rate - implied_hit_rate) / odds_ratio
-```
-
-Then apply a haircut:
-
-```
-bet_fraction = kelly_fraction / 2  (for half Kelly)
-```
-
-If the result is negative, don't bet.
-
-## Bankroll Sizing Rule of Thumb
-
-- **If you're unsure of your edge:** Use 1–2% Kelly (very conservative).
-- **If you have 500+ bets of backtested data:** Use 2–4% Kelly.
-- **If you have 1000+ bets and your edge is proven:** Use 4–6% Kelly.
-- **If you're a professional with institutional capital:** Use 5–10% Kelly.
-
-Most retail bettors should never exceed 3% Kelly on a single bet.
+Full Kelly is the optimum only when your probability is exactly right. If you overestimate it, you overbet, and bankroll swings get large fast. Most bettors use a fraction, usually half or a quarter. At quarter Kelly the 55% / -110 example is 1.4%, or about $14 on $1,000. The [Odds Terminal](/ev) on this site sizes at quarter Kelly with a 5% cap per bet.
 
-## The Bottom Line
+## Pitfalls
 
-Kelly Criterion is the **mathematically optimal bet sizing formula**. But it only works if:
-1. You know your true edge (most people don't)
-2. You apply a conservative haircut (half Kelly minimum)
-3. You have a large sample of bets (100+) to validate your model
+- **Your probability is the whole game.** The formula is only as good as p. A model that is overconfident at high edges will oversize exactly the bets it is wrong about.
+- **Bets are not independent.** The same prop at three books, or several lines on one player, is one idea. Do not Kelly-size each separately.
+- **Stake limits.** Books limit winning accounts, so the Kelly number is sometimes more than you can place.
+- **Price matters as much as probability.** The same 55% is a 5.5% bet at -110 and a 10% bet at +100.
 
-If you're just starting out: **Use 1% Kelly.** On a $1,000 bankroll with a 60% edge at -110 odds, that's $0.63 per bet. Boring, but you'll still be in business after 100 bets.
+## Try it
 
-Once you've logged 500+ bets and proven your edge, you can scale up. The pros who blow up their bankroll are usually the ones who skipped this step.
+The free [Kelly Calculator](/tools/kelly-calculator) does this math for any bankroll, price and win probability. Everything here is educational and paper-traded; it is not financial advice. 21+. If gambling is a problem, call 1-800-GAMBLER.
```

#### beezy-vip/content/learn/line-movement-sports-betting.md (+17/-32)

```diff
diff --git a/beezy-vip/content/learn/line-movement-sports-betting.md b/beezy-vip/content/learn/line-movement-sports-betting.md
index 9f50df2..ca27e64 100644
--- a/beezy-vip/content/learn/line-movement-sports-betting.md
+++ b/beezy-vip/content/learn/line-movement-sports-betting.md
@@ -1,2 +1,2 @@
-# Understanding Line Movement in Sports Betting
+# Line Movement: Why Betting Lines Move and How to Read Them
 
@@ -104,37 +104,21 @@ Sharps got -120 on Giants. Public got -115 on Dodgers. Closing settled -112.
 
-This is the **true measure of betting skill**.
+Closing line value compares the price you took with the price at the close. It is a better early read on skill than a short win-loss record.
 
 ```
-clv = (your_opening_odds - closing_odds)
+CLV: positive when the closing price is worse for a bettor than the price you took
 ```
 
-If you bet Dodgers at -110 opening and closing is -130:
-- You got -110 when the market eventually said -130
-- You got a *worse* deal than the sharps' consensus
-- Negative CLV
-
-If you bet Giants at +130 opening and closing is +112:
-- You got +130 when the market eventually said +112
-- You got a *better* deal than consensus
+If you bet the Dodgers at -110 and the line closes at -130:
+- You took -110 when the market finished at -130
+- The market moved toward your side, so you got the better price
 - Positive CLV
 
-**Professionals track CLV, not just hit rate.**
-
-Why? Because hit rate can be 50% but CLV positive (you're beating the market). Or 52% but CLV negative (you're getting bad odds).
-
-### The Math:
-Over 100 bets:
-- Hit rate: 52% (you're winning 52 out of 100)
-- Closing line value: +1.5% (on average, you get 1.5% better odds than closing)
-- ROI: 52% × average_odds - 100% ≈ 2–3%
-
-That's professional territory.
+If you bet the Giants at +130 and the line closes at +112:
+- You took +130 when the market finished at +112
+- The market moved toward your side, so you got the better price
+- Positive CLV
 
-Without CLV:
-- Hit rate: 52%
-- Opening odds: You bet -110
-- Closing line: You got -115 (worse)
-- Effective ROI: nearly 0%
+If you bet the Dodgers at -130 and the line closes at -110, the market moved away from you: negative CLV.
 
-Same hit rate, different skill.
+**Hit rate alone is noisy.** Over a few hundred bets a 52% win rate can be luck. At -110 the break-even win rate is 52.38%, so 52% actually loses about 0.8% per bet. A bettor who consistently takes prices better than the close is doing something repeatable, which is why CLV is tracked alongside results. See the [CLV guide](/learn/closing-line-value-clv) and the [CLV Tracker](/tools/clv-tracker).
 
@@ -165,6 +149,7 @@ Same hit rate, different skill.
 Tools to use:
-1. **Action Network** — shows opening, closing, and line movement history
-2. **Covers.com** — historical odds from all books
-3. **BookMaker.eu** — European odds archive (sharper than US lines)
-4. **Your own spreadsheet** — track opening and closing for every bet
+1. **Beezy's [Odds Terminal](/ev)** — every book's current price for a market on one screen, so a move at one book stands out against the rest
+2. **Action Network** — shows opening, closing, and line movement history
+3. **Covers.com** — historical odds from all books
+4. **BookMaker.eu** — European odds archive (sharper than US lines)
+5. **Your own spreadsheet** — track opening and closing for every bet
 
```

#### beezy-vip/content/learn/machine-learning-sports-betting.md (+11/-12)

```diff
diff --git a/beezy-vip/content/learn/machine-learning-sports-betting.md b/beezy-vip/content/learn/machine-learning-sports-betting.md
index 29abbae..196679e 100644
--- a/beezy-vip/content/learn/machine-learning-sports-betting.md
+++ b/beezy-vip/content/learn/machine-learning-sports-betting.md
@@ -1,2 +1,2 @@
-# How Machine Learning Models Beat the Books
+# Machine Learning for Sports Betting: Why Most Models Lose to the Closing Line
 
@@ -176,3 +176,3 @@ clv = if (your_prob > closing_prob) then "positive" else "negative"
 
-**Real edge shows positive CLV over 100+ bets.** If your backtest shows 55% but CLV is breakeven, your edge is fake.
+**Real edge shows positive CLV over 100+ bets.** If your backtest shows 55% but CLV is breakeven, your edge is fake. The full explainer: [closing line value](/learn/closing-line-value-clv).
 
@@ -198,3 +198,3 @@ You accidentally train on data from the same game (e.g., you include "home team
 ### Pitfall 3: Market Drift
-Your model trained on 2020–2022 data. It's now 2024 and the game has changed (analytics, rule changes, player talent). Your 52% accuracy has degraded to 50.5%.
+Your model trained on 2020–2022 data and was never retrained. Seasons pass, the game changes (analytics, rule changes, player talent), and your 52% accuracy degrades to 50.5%.
 
@@ -205,7 +205,7 @@ You found a 2% edge. You bet 10% Kelly on every game. After 100 bets, you hit a
 
-**Fix:** Use half Kelly (1% per bet). This cuts growth to 75% of optimal but also cuts drawdown risk in half.
+**Fix:** Use [half Kelly](/learn/kelly-criterion-sports-betting) (about 1% per bet). This cuts growth to 75% of optimal but also cuts drawdown risk in half.
 
-## Real-World Example: The Strikeout Model
+## A Hypothetical Example: A Strikeout Model
 
-Here's how a winner model beats the market on pitcher strikeouts:
+The numbers in this section are illustrative, not Beezy results. For our real, settled numbers see the [Results](/results) and [Models](/models) pages. Here is how a careful strikeout model might be built and judged:
 
@@ -230,9 +230,8 @@ Here's how a winner model beats the market on pitcher strikeouts:
 
-**Results:**
+**Illustrative results (hypothetical):**
 - Backtest accuracy: 53%
-- 2023 hold-out accuracy: 52.2%
-- CLV: +0.8% (for every 100 bets, bet 1 unit, get 0.8 units profit)
-- ROI at half Kelly: +1.6%
+- Hold-out accuracy: 52.2%, which is below the 52.4% needed to break even at -110, so it would not be profitable on its own
+- CLV: a positive average means you took better prices than the close; it is a price gain, not a profit figure
 
-This model works because:
+A model like this is only worth trusting if:
 1. Validation against realistic future data
@@ -245,3 +244,3 @@ This model works because:
 
-Machine learning models *can* beat the books, but it requires:
+Machine learning models can sometimes find an edge, but most do not, and it requires:
 
```

#### beezy-vip/content/learn/mlb-home-run-props.md (+17/-14)

```diff
diff --git a/beezy-vip/content/learn/mlb-home-run-props.md b/beezy-vip/content/learn/mlb-home-run-props.md
index d91c0a3..771fb44 100644
--- a/beezy-vip/content/learn/mlb-home-run-props.md
+++ b/beezy-vip/content/learn/mlb-home-run-props.md
@@ -6,3 +6,3 @@ A **home run prop** on DraftKings is a yes/no bet on whether a specific batter w
 
-Example: "Will Shohei Ohtani hit a home run tonight? Yes (-120) or No (-120)?"
+Example: "Will Shohei Ohtani hit a home run tonight? Yes (+230)?" The No side is priced as a heavy favorite, and almost every Yes price is plus money: a home run in one specific game is never the likely outcome for any single batter.
 
@@ -15,3 +15,3 @@ If the batter hits a home run at any point in the game (before game ends), the y
 3. **Available every day** — 15 games with 2–3 major hitters each = 30–45 prop options daily
-4. **Bankroll leverage** — if you find a +200 shot that you think is 20% (implied 33%), you're risking 1 unit to win 2
+4. **Bankroll leverage** — if you find a +200 shot that you make 40% (implied 33%), you're risking 1 unit to win 2
 
@@ -51,2 +51,4 @@ A batter with:
 
+These are the inputs Beezy's [home run model](/models/hr) weighs first: barrel rate and exit velocity for the batter, HR/9 and fly-ball rate for the pitcher, then park and platoon adjustments.
+
 ### 2. Pitcher's Fly Ball Rate and HR/9
@@ -66,5 +68,5 @@ Different parks suppress or amplify home runs:
 - **Most HR-friendly:** Yankee Stadium, Globe Life (Rangers), Coors Field
-- **Most HR-suppressing:** Comerica Park (Tigers), Oakland Coliseum, Petco (Padres)
+- **Most HR-suppressing:** Comerica Park (Tigers), Oracle Park (Giants), Petco Park (Padres)
 
-A 90 mph line drive that's a home run in Yankee Stadium is a double in Oakland. DK usually prices this in, but soft-book lines sometimes don't.
+A 90 mph line drive that's a home run in Yankee Stadium is a double in San Francisco. DK usually prices this in, but soft-book lines sometimes don't.
 
@@ -97,10 +99,10 @@ DK sometimes prices this in, sometimes doesn't. Sharp bettors monitor weather up
 
-**Typical odds:**
-- **Superstar slugger** (Judge, Ohtani, Trout): -130 to -150 (56–60% implied)
-- **Star player** (Machado, Soto): -110 to -120 (52–55% implied)
-- **Above-average hitter**: -110 (52% implied)
-- **Average hitter**: +100 to +130 (50–57% implied)
-- **Weak hitter**: +200 to +600 (33% implied or less)
+**Typical odds (the Yes side):**
+- **Superstar slugger** (Judge, Ohtani, Trout): +150 to +250 (29–40% implied)
+- **Star player** (Machado, Soto): +250 to +350 (22–29% implied)
+- **Above-average hitter**: +350 to +500 (17–22% implied)
+- **Average hitter**: +500 to +700 (12–17% implied)
+- **Weak hitter**: +700 and up (13% implied or less)
 
-Books use lazy pricing: "This guy hit 0.30 HR/game last season, so -110 implied 52% is close enough."
+Books use lazy pricing: "This guy hit 0.30 HR/game last season, so a flat plus price is close enough."
 
@@ -119,3 +121,3 @@ This is where edge lives: finding mispricings the soft books (DK) miss.
 - It's 45°F and windy
-- Book still prices at -110 (52% implied)
+- Book still prices the Yes at +200 (33% implied)
 - True probability: maybe 15% in cold weather
@@ -126,3 +128,3 @@ This is where edge lives: finding mispricings the soft books (DK) miss.
 - Facing a pitcher with 1.8 HR/9 (well above average)
-- Book prices at -110 (52% implied)
+- Book prices the Yes at +300 (25% implied)
 - True probability: 35–40%
@@ -133,3 +135,3 @@ This is where edge lives: finding mispricings the soft books (DK) miss.
 - Playing at Yankee Stadium (1.15 park factor)
-- Book prices at -110 (52% implied)
+- Book prices the Yes at +300 (25% implied)
 - True probability with park factor: 30–35%
@@ -184,2 +186,3 @@ The house hit rate on HR props is around 45–50% on average. If you're consiste
 
+- **Beezy's [HR picks](/picks/mlb/hr)** — the batters whose model price clears the book's, posted daily
 - **Baseball Reference** — season splits, park factors, pitcher HR/9
```

#### beezy-vip/content/learn/mlb-strikeout-props-guide.md (+6/-4)

```diff
diff --git a/beezy-vip/content/learn/mlb-strikeout-props-guide.md b/beezy-vip/content/learn/mlb-strikeout-props-guide.md
index 97ac8fc..abd9e23 100644
--- a/beezy-vip/content/learn/mlb-strikeout-props-guide.md
+++ b/beezy-vip/content/learn/mlb-strikeout-props-guide.md
@@ -1,2 +1,2 @@
-# MLB Strikeout Props Betting Guide
+# Pitcher Strikeout Props: How to Bet MLB Strikeout Over/Unders
 
@@ -22,6 +22,6 @@ Innings pitched doesn't equal strikeouts. A pitcher can throw 7 innings with 3 K
 Across MLB:
-- **Starter average:** 8–10 strikeouts per game (7–8 IP)
+- **Starter average:** 8–10 strikeouts per 9 innings
 - **Median K/9:** 8.5 strikeouts per 9 innings
-- **Elite guys (top 10%):** 11+ K per game
-- **Weak pitchers (bottom 10%):** 5–6 K per game
+- **Elite guys (top 10%):** 11+ K/9
+- **Weak pitchers (bottom 10%):** 5–6 K/9
 
@@ -29,2 +29,4 @@ The current market has tight pricing—sharp books price K props within 0.5 stri
 
+Beezy's [strikeout model](/models/k) projects every starter from these inputs (it is a Poisson regression; swinging-strike rate is its single best predictor, with opponent lineup K rate and umpire strikeout tendency close behind). Projections that clear the book's line by enough post to the [strikeout picks](/picks/mlb/k) board.
+
 ## Factors That Affect Strikeouts
```

#### beezy-vip/content/learn/nrfi-betting-strategy.md (+10/-2)

```diff
diff --git a/beezy-vip/content/learn/nrfi-betting-strategy.md b/beezy-vip/content/learn/nrfi-betting-strategy.md
index 6b425bc..f9a45e0 100644
--- a/beezy-vip/content/learn/nrfi-betting-strategy.md
+++ b/beezy-vip/content/learn/nrfi-betting-strategy.md
@@ -1,2 +1,2 @@
-# NRFI Betting Strategy: A Data-Driven Approach
+# NRFI Betting Strategy: How to Find Edge in the First Inning
 
@@ -4,3 +4,5 @@
 
-You now know what NRFI is (no run first inning). You know the baseline (55% of games go scoreless). You know the factors (pitcher, lineup, weather).
+This guide assumes you know the bet. If you need the definition, the odds format or how NRFI settles, start with [what NRFI betting is](/learn/what-is-nrfi-betting); that guide owns the basics and this one does not repeat them.
+
+Here the question is narrower: how does a scoreless-first-inning probability get built, how is it compared with the price, and when is the difference worth betting?
 
@@ -186,2 +188,8 @@ The book struggles to price seasonal variance. Sharp bettors exploit this. You c
 
+## How Beezy's NRFI Model Does It
+
+The scoring system above is a hand-built screen: fixed weights, set by judgment. Beezy's production [NRFI model](/models/nrfi) does the same job with a trained XGBoost ensemble and isotonic calibration on pitch-level Statcast data (2021–2025), with the weights learned instead of chosen. The inputs match this guide's: starters' first-inning tendencies, top-of-order quality, the umpire's called-strike tendency, park and weather.
+
+When the model's probability beats the price by enough, the play posts to the [NRFI picks](/picks/mlb/nrfi) board and settles in the public results. The hand screen is the training-wheels version of that pipeline, and the discipline transfers: filter hard, size small, track everything.
+
 ## The Bottom Line
```

#### beezy-vip/content/learn/odds-boost-ev.md (+40/-0)

```diff
diff --git a/beezy-vip/content/learn/odds-boost-ev.md b/beezy-vip/content/learn/odds-boost-ev.md
new file mode 100644
index 0000000..67595c8
--- /dev/null
+++ b/beezy-vip/content/learn/odds-boost-ev.md
@@ -0,0 +1,40 @@
+# Odds Boosts: How to Tell If a Boost Is Actually +EV
+
+## Why boosts are different
+
+Every normal price a sportsbook posts carries vig -- typically 5-12% on props. To profit against those prices you need a genuine informational edge, which is hard.
+
+An **odds boost** flips the arithmetic. The book takes a market price, improves it as a marketing expense, and caps your stake so it cannot be exploited at scale. When the boosted price exceeds the market's fair price, the bet is +EV *by construction* -- no model, no handicapping skill, no inside information required. It is the single most dependable source of positive expected value available to a recreational bettor.
+
+The catch: not every boost clears the bar. A boost from -150 to -135 on a market whose fair price is -190 is a winning bet, but the same boost on a market whose fair price is -125 is a losing one. You have to do the math every time, or use the free Boost EV Calculator at /tools/boost-ev.
+
+## The three-step calculation
+
+**Step 1 -- Find the fair probability.** Take the market's normal two-sided prices (your side and the opposite side) and remove the vig (the full method is in [how to remove vig](/learn/how-to-remove-vig-odds)). Convert both to implied probability, then divide your side by the total:
+
+> implied(-120) = 120/220 = 54.5%
+> implied(+100) = 100/200 = 50.0%
+> fair prob = 54.5 / (54.5 + 50.0) = 52.2%
+
+**Step 2 -- Convert the boosted price to decimal.** A +150 boost = 2.50 decimal.
+
+**Step 3 -- Compute EV.**
+
+> EV per $1 = fair prob x boosted decimal - 1 = 0.522 x 2.50 - 1 = +30.5%
+
+A +30% EV bet is enormous -- for reference, professional bettors grind out careers on 2-4% edges. This is why sharp bettors max out every qualifying boost they see: the per-bet dollar amounts are capped, but the edge per dollar is often 10x anything obtainable at normal prices.
+
+Our [Boost EV calculator](/tools/boost-ev) does all three steps -- enter the boosted price and the market's normal two-sided prices, and it returns the true EV plus a [Kelly-sized](/learn/kelly-criterion-sports-betting) stake.
+
+## Rules of thumb
+
+- **Boost the longshot side when EV is equal.** Boosting +400 to +500 adds more EV than boosting -200 to -170, because the boost percentage compounds on the larger payout.
+- **Always max the stake cap** on a confirmed +EV boost. The cap IS the offer; betting less leaves free money.
+- **Beware parlay boosts.** Multi-leg boosts multiply vig across legs before applying the boost; most remain -EV after the math. Run the numbers per leg.
+- **Track them like real bets.** Boost EV is still an expectation, not a guarantee -- you will lose plenty of individual boosts. The edge shows up in the aggregate.
+
+## Why books keep offering them
+
+Boosts are customer acquisition priced as marketing. Books know the average user cannot or will not compute fair value, taps the shiny number, and then gives back the EV on -EV bets later the same session. Refuse the second half of that trade and the boost program becomes a small, steady subsidy from the book to you.
+
+Free money is rare in betting, and boosts are the closest thing. Remember that accounts that only take boosts can be limited, stake caps apply, and none of this is financial advice. 21+. If gambling is a problem, call 1-800-GAMBLER.
```

#### beezy-vip/content/learn/what-is-nrfi-betting.md (+14/-11)

```diff
diff --git a/beezy-vip/content/learn/what-is-nrfi-betting.md b/beezy-vip/content/learn/what-is-nrfi-betting.md
index 38fb958..126779a 100644
--- a/beezy-vip/content/learn/what-is-nrfi-betting.md
+++ b/beezy-vip/content/learn/what-is-nrfi-betting.md
@@ -1,2 +1,2 @@
-# What is NRFI Betting? Complete Guide
+# What Is NRFI Betting? Meaning, Odds and How It Works
 
@@ -8,2 +8,4 @@ These are moneyline bets, not totals. You're not predicting how many runs will s
 
+This guide owns the basics: the definition, the odds and how the bet settles. The companion piece, [NRFI betting strategy](/learn/nrfi-betting-strategy), owns the modeling side: how a first-inning probability is built and when the price is wrong.
+
 ## Why It Matters
@@ -12,4 +14,2 @@ First inning runs are relatively rare. Across all MLB games, the first inning go
 
-NRFI has become one of DraftKings' most popular prop markets, second only to player props like strikeouts and home runs.
-
 ## The Odds
@@ -32,3 +32,3 @@ The key to edge here is finding **when the consensus gets it wrong**. A pitcher
 - **Wind direction.** Outfield wind suppresses home runs and deep fly balls, increasing NRFI odds slightly. Infield wind doesn't matter much for first inning (no time to accumulate baserunners yet).
-- **Park factor.** Smaller parks (Yankee Stadium) see slightly higher first-inning run rates. Larger parks (Oakland Coliseum) suppress them.
+- **Park factor.** Smaller parks (Yankee Stadium) see slightly higher first-inning run rates. Larger parks (Petco Park) suppress them.
 
@@ -38,3 +38,5 @@ The key to edge here is finding **when the consensus gets it wrong**. A pitcher
 
-## Betting Strategy
+## Betting NRFI: The Short Version
+
+The basics of betting it are below. For the full modeling approach (a scoring system, bet timing and bankroll rules), read [NRFI betting strategy](/learn/nrfi-betting-strategy).
 
@@ -61,9 +63,10 @@ For a 57% edge at -110 odds, you're looking at roughly 2–3% Kelly. Don't overb
 
-Our models track first-inning runs across:
-- 2,000+ games per season
-- Per-pitcher first-inning ERA and K rate
-- Per-lineup home/away first-inning run rates
-- Weather, park, and injury adjustments
+First-inning scoring follows patterns a model can actually use. Beezy's [NRFI model](/models/nrfi) is an XGBoost ensemble with isotonic calibration, trained on pitch-level Statcast data from 2021–2025 and walk-forward validated. Its main signals:
+
+- **Both starters' first-inning tendencies:** first-inning ERA and K rate, starter form and pitch mix
+- **Top-of-order quality:** the on-base skills of the hitters due up first
+- **Umpire called-strike tendency:** a wider zone suppresses walks and runs
+- **Park and weather:** run-scoring environment, wind and temperature
 
-The current baseline: **NRFI hits 55% of the time** when odds are fair. Systems that identify 2–5% edge over this baseline are profitable.
+When the model's probability clears the book's price by its edge threshold, the play posts to the [NRFI picks](/picks/mlb/nrfi) board and settles in the public results. If your probability and the book's implied probability are the same, there is no bet, whatever the model says.
 
```

#### beezy-vip/lib/articles-static.ts (+116/-95)

```diff
diff --git a/beezy-vip/lib/articles-static.ts b/beezy-vip/lib/articles-static.ts
index 016bcb7..a8b3295 100644
--- a/beezy-vip/lib/articles-static.ts
+++ b/beezy-vip/lib/articles-static.ts
@@ -18,3 +18,3 @@ export const ARTICLES: Article[] = [
     slug:        "what-is-nrfi-betting",
-    title:       "What is NRFI Betting? Complete Guide",
+    title:       "What Is NRFI Betting? Meaning, Odds and How It Works",
     category:    "Fundamentals",
@@ -22,5 +22,5 @@ export const ARTICLES: Article[] = [
     datePublished: "2026-05-16",
-    dateModified: "2026-05-16",
-    description: "**NRFI** stands for \"No Run First Inning.\" It's a bet on whether both teams will fail to score in the first inning of an MLB game. YRFI is the opposite\u2014\"Yes Run",
-    content:     `# What is NRFI Betting? Complete Guide
+    dateModified: "2026-11-06",
+    description: "NRFI (No Run First Inning) is a bet on a scoreless first inning. How NRFI odds work, what drives first-inning scoring, and how Beezy's model prices it.",
+    content:     `# What Is NRFI Betting? Meaning, Odds and How It Works
 
@@ -32,2 +32,4 @@ These are moneyline bets, not totals. You're not predicting how many runs will s
 
+This guide owns the basics: the definition, the odds and how the bet settles. The companion piece, [NRFI betting strategy](/learn/nrfi-betting-strategy), owns the modeling side: how a first-inning probability is built and when the price is wrong.
+
 ## Why It Matters
@@ -36,4 +38,2 @@ First inning runs are relatively rare. Across all MLB games, the first inning go
 
-NRFI has become one of DraftKings' most popular prop markets, second only to player props like strikeouts and home runs.
-
 ## The Odds
@@ -56,3 +56,3 @@ The key to edge here is finding **when the consensus gets it wrong**. A pitcher
 - **Wind direction.** Outfield wind suppresses home runs and deep fly balls, increasing NRFI odds slightly. Infield wind doesn't matter much for first inning (no time to accumulate baserunners yet).
-- **Park factor.** Smaller parks (Yankee Stadium) see slightly higher first-inning run rates. Larger parks (Oakland Coliseum) suppress them.
+- **Park factor.** Smaller parks (Yankee Stadium) see slightly higher first-inning run rates. Larger parks (Petco Park) suppress them.
 
@@ -62,3 +62,5 @@ The key to edge here is finding **when the consensus gets it wrong**. A pitcher
 
-## Betting Strategy
+## Betting NRFI: The Short Version
+
+The basics of betting it are below. For the full modeling approach (a scoring system, bet timing and bankroll rules), read [NRFI betting strategy](/learn/nrfi-betting-strategy).
 
@@ -85,9 +87,10 @@ For a 57% edge at -110 odds, you're looking at roughly 2–3% Kelly. Don't overb
 
-Our models track first-inning runs across:
-- 2,000+ games per season
-- Per-pitcher first-inning ERA and K rate
-- Per-lineup home/away first-inning run rates
-- Weather, park, and injury adjustments
+First-inning scoring follows patterns a model can actually use. Beezy's [NRFI model](/models/nrfi) is an XGBoost ensemble with isotonic calibration, trained on pitch-level Statcast data from 2021–2025 and walk-forward validated. Its main signals:
 
-The current baseline: **NRFI hits 55% of the time** when odds are fair. Systems that identify 2–5% edge over this baseline are profitable.
+- **Both starters' first-inning tendencies:** first-inning ERA and K rate, starter form and pitch mix
+- **Top-of-order quality:** the on-base skills of the hitters due up first
+- **Umpire called-strike tendency:** a wider zone suppresses walks and runs
+- **Park and weather:** run-scoring environment, wind and temperature
+
+When the model's probability clears the book's price by its edge threshold, the play posts to the [NRFI picks](/picks/mlb/nrfi) board and settles in the public results. If your probability and the book's implied probability are the same, there is no bet, whatever the model says.
 
@@ -114,4 +117,4 @@ Start with 50–100 bets tracked in a spreadsheet. If you're hitting 55%+ at fai
     datePublished: "2026-05-16",
-    dateModified: "2026-10-15",
-    description: "How the Kelly Criterion sizes a bet from your win probability and the price, with a worked example and why most bettors use a fraction of it.",
+    dateModified: "2026-11-06",
+    description: "The Kelly Criterion turns a win probability and a price into a stake size: the formula, a worked -110 example, and why most bettors bet a fraction.",
     content:     `# Kelly Criterion for Sports Betting
@@ -133,2 +136,4 @@ If p x d is 1 or less, f is zero or negative and the answer is simply: do not be
 
+Everything depends on p, your own probability. If converting a price into a probability is new, start with [implied probability](/learn/implied-probability-calculator).
+
 ## Worked example: 55% at -110
@@ -151,3 +156,3 @@ Full Kelly says bet 5.5% of your bankroll, which is $55 on $1,000. The book's pr
 
-Full Kelly is the optimum only when your probability is exactly right. If you overestimate it, you overbet, and bankroll swings get large fast. Most bettors use a fraction, usually half or a quarter. At quarter Kelly the 55% / -110 example is 1.4%, or about $14 on $1,000. The +EV Terminal on this site sizes at quarter Kelly with a 5% cap per bet.
+Full Kelly is the optimum only when your probability is exactly right. If you overestimate it, you overbet, and bankroll swings get large fast. Most bettors use a fraction, usually half or a quarter. At quarter Kelly the 55% / -110 example is 1.4%, or about $14 on $1,000. The [Odds Terminal](/ev) on this site sizes at quarter Kelly with a 5% cap per bet.
 
@@ -162,3 +167,3 @@ Full Kelly is the optimum only when your probability is exactly right. If you ov
 
-The free Kelly Calculator at /tools/kelly-calculator does this math for any bankroll, price and win probability. Everything here is educational and paper-traded; it is not financial advice. 21+. If gambling is a problem, call 1-800-GAMBLER.
+The free [Kelly Calculator](/tools/kelly-calculator) does this math for any bankroll, price and win probability. Everything here is educational and paper-traded; it is not financial advice. 21+. If gambling is a problem, call 1-800-GAMBLER.
 `,
@@ -167,9 +172,9 @@ The free Kelly Calculator at /tools/kelly-calculator does this math for any bank
     slug:        "implied-probability-calculator",
-    title:       "How to Calculate Implied Probability from Odds",
+    title:       "Implied Probability Calculator: Convert Odds to Probability",
     category:    "Fundamentals",
-    keyword:     "implied probability",
+    keyword:     "implied probability calculator",
     datePublished: "2026-05-16",
-    dateModified: "2026-05-16",
-    description: "**Implied probability** is the probability the sportsbook is *pricing in* when it sets odds. If DraftKings prices a pitcher strikeout prop at -110, that means t",
-    content:     `# How to Calculate Implied Probability from Odds
+    dateModified: "2026-11-06",
+    description: "Convert any odds format into the probability the book is pricing in: American, decimal and fractional formulas, a quick table, and a free calculator.",
+    content:     `# Implied Probability Calculator: Convert Odds to Probability
 
@@ -242,3 +247,3 @@ Example: -110 on each side of a moneyline
 
-That extra 4.76% is the **vig** (juice). It's the house's profit margin.
+That extra 4.76% is the **vig** (juice). It's the house's profit margin. Stripping that margin out to get fair odds is its own step: [how to remove vig](/learn/how-to-remove-vig-odds).
 
@@ -273,3 +278,3 @@ Example:
 
-If your edge is consistently positive across a large sample of bets, you have a profitable strategy.
+If your edge is consistently positive across a large sample of bets, you have a profitable strategy. An edge is a probability gap, not a stake: the [Kelly Criterion](/learn/kelly-criterion-sports-betting) is what turns it into one.
 
@@ -301,5 +306,5 @@ Your job as a bettor is to find these mispricings before the sharps do.
 
-Use an online implied probability calculator to verify your math:
-1. Enter the American odds
-2. Calculator shows implied probability
+Use the [Odds & Vig Calculator](/tools/odds-calculator) to verify your math:
+1. Enter both sides of the market
+2. The calculator shows each side's implied probability, the vig-free fair probability and the vig
 3. Compare to your estimate
@@ -352,4 +357,4 @@ Print the reference table above and keep it handy. After a few weeks, you'll hav
     datePublished: "2026-05-16",
-    dateModified: "2026-10-15",
-    description: "**Vig** is the sportsbook's commission. When you see -110 odds on both sides of a bet, the book is saying:",
+    dateModified: "2026-11-06",
+    description: "How to remove the vig from a price: the formula, worked examples at -110 and plus money, and the free Odds & Vig Calculator that does it instantly.",
     content:     `# How to Remove Vig from Sports Betting Odds
@@ -366,3 +371,3 @@ That extra 4.76% is pure profit for the house—the vig.
 
-Removing vig lets you see what the *true* market probability is, stripped of the house's edge. This is critical for identifying which side is mispriced.
+Removing vig lets you see what the *true* market probability is, stripped of the house's edge. This is critical for identifying which side is mispriced. It starts from implied probability; if that conversion is new, read [how to calculate implied probability](/learn/implied-probability-calculator) first.
 
@@ -455,3 +460,3 @@ Vig-free probabilities are how you compare a price you took with where the marke
 
-A simple rule: if the vig-free probability at the close is higher than the probability implied by the price you took, you beat the close. See the CLV guide for more.
+A simple rule: if the vig-free probability at the close is higher than the probability implied by the price you took, you beat the close. See the [CLV guide](/learn/closing-line-value-clv) for more.
 
@@ -481,3 +486,3 @@ Dividing each side by the total assumes the book spread its margin in proportion
 
-Or let the free Odds & Vig Calculator at /tools/odds-calculator do it.
+Or let the free [Odds & Vig Calculator](/tools/odds-calculator) do it.
 
@@ -497,3 +502,3 @@ The sharps do this automatically. You should too.
     slug:        "mlb-strikeout-props-guide",
-    title:       "MLB Strikeout Props Betting Guide",
+    title:       "Pitcher Strikeout Props: How to Bet MLB Strikeout Over/Unders",
     category:    "Markets",
@@ -501,5 +506,5 @@ The sharps do this automatically. You should too.
     datePublished: "2026-05-16",
-    dateModified: "2026-05-16",
-    description: "A **strikeout prop** on DraftKings is a bet on how many strikeouts a pitcher will record in a single game. You're betting Over/Under a specific line\u2014like \"Will ",
-    content:     `# MLB Strikeout Props Betting Guide
+    dateModified: "2026-11-06",
+    description: "How strikeout props are priced, and where the edge is: swinging-strike rate, opponent K rate, workload and umpire, plus the model that projects the line.",
+    content:     `# Pitcher Strikeout Props: How to Bet MLB Strikeout Over/Unders
 
@@ -525,6 +530,6 @@ Innings pitched doesn't equal strikeouts. A pitcher can throw 7 innings with 3 K
 Across MLB:
-- **Starter average:** 8–10 strikeouts per game (7–8 IP)
+- **Starter average:** 8–10 strikeouts per 9 innings
 - **Median K/9:** 8.5 strikeouts per 9 innings
-- **Elite guys (top 10%):** 11+ K per game
-- **Weak pitchers (bottom 10%):** 5–6 K per game
+- **Elite guys (top 10%):** 11+ K/9
+- **Weak pitchers (bottom 10%):** 5–6 K/9
 
@@ -532,2 +537,4 @@ The current market has tight pricing—sharp books price K props within 0.5 stri
 
+Beezy's [strikeout model](/models/k) projects every starter from these inputs (it is a Poisson regression; swinging-strike rate is its single best predictor, with opponent lineup K rate and umpire strikeout tendency close behind). Projections that clear the book's line by enough post to the [strikeout picks](/picks/mlb/k) board.
+
 ## Factors That Affect Strikeouts
@@ -660,3 +667,3 @@ Most professional bettors start here because it teaches patience and calibration
     slug:        "f5-betting-mlb",
-    title:       "First 5 Innings (F5) Betting Explained",
+    title:       "What Is F5 Betting? First 5 Innings Lines Explained",
     category:    "Markets",
@@ -664,5 +671,5 @@ Most professional bettors start here because it teaches patience and calibration
     datePublished: "2026-05-16",
-    dateModified: "2026-05-16",
-    description: "**F5** stands for \"First 5 Innings.\" It's a moneyline bet on who will be winning after the first 5 complete innings of an MLB game.",
-    content:     `# First 5 Innings (F5) Betting Explained
+    dateModified: "2026-11-06",
+    description: "F5 is a bet on the score after five innings. Why it isolates starting pitching, how F5 lines differ from moneylines, and how the F5 model prices it.",
+    content:     `# What Is F5 Betting? First 5 Innings Lines Explained
 
@@ -676,2 +683,4 @@ F5 markets exist on most DraftKings games during the regular season. The odds ar
 
+Beezy prices this market with a trained [F5 model](/models/f5) built on starter SIERA, opponent wOBA and umpire run context. Its plays post to the [F5 picks](/picks/mlb/f5) board and settle in the public results.
+
 ## Why It Matters
@@ -784,3 +793,3 @@ F5 bets have a higher win rate than full-game (roughly 52–54% for both sides c
 
-Use Kelly sizing:
+Use [Kelly sizing](/learn/kelly-criterion-sports-betting):
 - 2–3% Kelly for F5 bets with edge
@@ -820,3 +829,3 @@ Start with 30–50 F5 bets. If you're hitting 52%+ at -110, you've found an edge
 
-The pros start with moneyline betting (full game or F5) before moving to prop props because it teaches market structure and variance. Master this first.
+The pros start with moneyline betting (full game or F5) before moving to props because it teaches market structure and variance. Master this first.
 `,
@@ -829,4 +838,4 @@ The pros start with moneyline betting (full game or F5) before moving to prop pr
     datePublished: "2026-05-16",
-    dateModified: "2026-05-16",
-    description: "A **home run prop** on DraftKings is a yes/no bet on whether a specific batter will hit a home run in a single game.",
+    dateModified: "2026-11-06",
+    description: "How home run props are priced and what moves them: barrel rate, pitcher HR/9, park factor and weather, and how Beezy's home run model prices each batter.",
     content:     `# How to Bet MLB Home Run Props
@@ -837,3 +846,3 @@ A **home run prop** on DraftKings is a yes/no bet on whether a specific batter w
 
-Example: "Will Shohei Ohtani hit a home run tonight? Yes (-120) or No (-120)?"
+Example: "Will Shohei Ohtani hit a home run tonight? Yes (+230)?" The No side is priced as a heavy favorite, and almost every Yes price is plus money: a home run in one specific game is never the likely outcome for any single batter.
 
@@ -846,3 +855,3 @@ If the batter hits a home run at any point in the game (before game ends), the y
 3. **Available every day** — 15 games with 2–3 major hitters each = 30–45 prop options daily
-4. **Bankroll leverage** — if you find a +200 shot that you think is 20% (implied 33%), you're risking 1 unit to win 2
+4. **Bankroll leverage** — if you find a +200 shot that you make 40% (implied 33%), you're risking 1 unit to win 2
 
@@ -882,2 +891,4 @@ A batter with:
 
+These are the inputs Beezy's [home run model](/models/hr) weighs first: barrel rate and exit velocity for the batter, HR/9 and fly-ball rate for the pitcher, then park and platoon adjustments.
+
 ### 2. Pitcher's Fly Ball Rate and HR/9
@@ -897,5 +908,5 @@ Different parks suppress or amplify home runs:
 - **Most HR-friendly:** Yankee Stadium, Globe Life (Rangers), Coors Field
-- **Most HR-suppressing:** Comerica Park (Tigers), Oakland Coliseum, Petco (Padres)
+- **Most HR-suppressing:** Comerica Park (Tigers), Oracle Park (Giants), Petco Park (Padres)
 
-A 90 mph line drive that's a home run in Yankee Stadium is a double in Oakland. DK usually prices this in, but soft-book lines sometimes don't.
+A 90 mph line drive that's a home run in Yankee Stadium is a double in San Francisco. DK usually prices this in, but soft-book lines sometimes don't.
 
@@ -928,10 +939,10 @@ DK sometimes prices this in, sometimes doesn't. Sharp bettors monitor weather up
 
-**Typical odds:**
-- **Superstar slugger** (Judge, Ohtani, Trout): -130 to -150 (56–60% implied)
-- **Star player** (Machado, Soto): -110 to -120 (52–55% implied)
-- **Above-average hitter**: -110 (52% implied)
-- **Average hitter**: +100 to +130 (50–57% implied)
-- **Weak hitter**: +200 to +600 (33% implied or less)
+**Typical odds (the Yes side):**
+- **Superstar slugger** (Judge, Ohtani, Trout): +150 to +250 (29–40% implied)
+- **Star player** (Machado, Soto): +250 to +350 (22–29% implied)
+- **Above-average hitter**: +350 to +500 (17–22% implied)
+- **Average hitter**: +500 to +700 (12–17% implied)
+- **Weak hitter**: +700 and up (13% implied or less)
 
-Books use lazy pricing: "This guy hit 0.30 HR/game last season, so -110 implied 52% is close enough."
+Books use lazy pricing: "This guy hit 0.30 HR/game last season, so a flat plus price is close enough."
 
@@ -950,3 +961,3 @@ This is where edge lives: finding mispricings the soft books (DK) miss.
 - It's 45°F and windy
-- Book still prices at -110 (52% implied)
+- Book still prices the Yes at +200 (33% implied)
 - True probability: maybe 15% in cold weather
@@ -957,3 +968,3 @@ This is where edge lives: finding mispricings the soft books (DK) miss.
 - Facing a pitcher with 1.8 HR/9 (well above average)
-- Book prices at -110 (52% implied)
+- Book prices the Yes at +300 (25% implied)
 - True probability: 35–40%
@@ -964,3 +975,3 @@ This is where edge lives: finding mispricings the soft books (DK) miss.
 - Playing at Yankee Stadium (1.15 park factor)
-- Book prices at -110 (52% implied)
+- Book prices the Yes at +300 (25% implied)
 - True probability with park factor: 30–35%
@@ -1015,2 +1026,3 @@ The house hit rate on HR props is around 45–50% on average. If you're consiste
 
+- **Beezy's [HR picks](/picks/mlb/hr)** — the batters whose model price clears the book's, posted daily
 - **Baseball Reference** — season splits, park factors, pitcher HR/9
@@ -1035,9 +1047,9 @@ The pros treat HR props as a side market, not their primary focus. They're usefu
     slug:        "machine-learning-sports-betting",
-    title:       "Why Most Betting Models Lose to the Closing Line",
+    title:       "Machine Learning for Sports Betting: Why Most Models Lose to the Closing Line",
     category:    "Theory",
-    keyword:     "machine learning",
+    keyword:     "machine learning sports betting",
     datePublished: "2026-05-16",
-    dateModified: "2026-10-15",
-    description: "Imagine a sports betting model trained on 5 years of data. It sees patterns humans miss\u2014park effects, weather correlations, pitcher fatigue cycles. It outputs p",
-    content:     `# Why Most Betting Models Lose to the Closing Line
+    dateModified: "2026-11-06",
+    description: "Why most betting models lose to the closing line: overfitting, leakage, stale prices, and the routine that survives (walk-forward, CLV, paper trading).",
+    content:     `# Machine Learning for Sports Betting: Why Most Models Lose to the Closing Line
 
@@ -1217,3 +1229,3 @@ clv = if (your_prob > closing_prob) then "positive" else "negative"
 
-**Real edge shows positive CLV over 100+ bets.** If your backtest shows 55% but CLV is breakeven, your edge is fake.
+**Real edge shows positive CLV over 100+ bets.** If your backtest shows 55% but CLV is breakeven, your edge is fake. The full explainer: [closing line value](/learn/closing-line-value-clv).
 
@@ -1239,3 +1251,3 @@ You accidentally train on data from the same game (e.g., you include "home team
 ### Pitfall 3: Market Drift
-Your model trained on 2020–2022 data. It's now 2024 and the game has changed (analytics, rule changes, player talent). Your 52% accuracy has degraded to 50.5%.
+Your model trained on 2020–2022 data and was never retrained. Seasons pass, the game changes (analytics, rule changes, player talent), and your 52% accuracy degrades to 50.5%.
 
@@ -1246,3 +1258,3 @@ You found a 2% edge. You bet 10% Kelly on every game. After 100 bets, you hit a
 
-**Fix:** Use half Kelly (1% per bet). This cuts growth to 75% of optimal but also cuts drawdown risk in half.
+**Fix:** Use [half Kelly](/learn/kelly-criterion-sports-betting) (about 1% per bet). This cuts growth to 75% of optimal but also cuts drawdown risk in half.
 
@@ -1250,3 +1262,3 @@ You found a 2% edge. You bet 10% Kelly on every game. After 100 bets, you hit a
 
-The numbers in this section are illustrative, not Beezy results. For our real, settled numbers see the Results and Models pages. Here is how a careful strikeout model might be built and judged:
+The numbers in this section are illustrative, not Beezy results. For our real, settled numbers see the [Results](/results) and [Models](/models) pages. Here is how a careful strikeout model might be built and judged:
 
@@ -1302,3 +1314,3 @@ Start small, validate religiously, and scale gradually. The boring, data-driven
     slug:        "nrfi-betting-strategy",
-    title:       "NRFI Betting Strategy: A Data-Driven Approach",
+    title:       "NRFI Betting Strategy: How to Find Edge in the First Inning",
     category:    "Strategy",
@@ -1306,5 +1318,5 @@ Start small, validate religiously, and scale gradually. The boring, data-driven
     datePublished: "2026-05-16",
-    dateModified: "2026-05-16",
-    description: "You now know what NRFI is (no run first inning). You know the baseline (55% of games go scoreless). You know the factors (pitcher, lineup, weather).",
-    content:     `# NRFI Betting Strategy: A Data-Driven Approach
+    dateModified: "2026-11-06",
+    description: "How NRFI edge is found: build a first-inning probability from starters, lineups, umpire and weather, compare it with the price, and size it with Kelly.",
+    content:     `# NRFI Betting Strategy: How to Find Edge in the First Inning
 
@@ -1312,3 +1324,5 @@ Start small, validate religiously, and scale gradually. The boring, data-driven
 
-You now know what NRFI is (no run first inning). You know the baseline (55% of games go scoreless). You know the factors (pitcher, lineup, weather).
+This guide assumes you know the bet. If you need the definition, the odds format or how NRFI settles, start with [what NRFI betting is](/learn/what-is-nrfi-betting); that guide owns the basics and this one does not repeat them.
+
+Here the question is narrower: how does a scoreless-first-inning probability get built, how is it compared with the price, and when is the difference worth betting?
 
@@ -1494,2 +1508,8 @@ The book struggles to price seasonal variance. Sharp bettors exploit this. You c
 
+## How Beezy's NRFI Model Does It
+
+The scoring system above is a hand-built screen: fixed weights, set by judgment. Beezy's production [NRFI model](/models/nrfi) does the same job with a trained XGBoost ensemble and isotonic calibration on pitch-level Statcast data (2021–2025), with the weights learned instead of chosen. The inputs match this guide's: starters' first-inning tendencies, top-of-order quality, the umpire's called-strike tendency, park and weather.
+
+When the model's probability beats the price by enough, the play posts to the [NRFI picks](/picks/mlb/nrfi) board and settles in the public results. The hand screen is the training-wheels version of that pipeline, and the discipline transfers: filter hard, size small, track everything.
+
 ## The Bottom Line
@@ -1514,3 +1534,3 @@ That's the NRFI game.
     slug:        "line-movement-sports-betting",
-    title:       "Understanding Line Movement in Sports Betting",
+    title:       "Line Movement: Why Betting Lines Move and How to Read Them",
     category:    "Theory",
@@ -1518,5 +1538,5 @@ That's the NRFI game.
     datePublished: "2026-05-16",
-    dateModified: "2026-10-15",
-    description: "**Line movement** is when sportsbook odds change between opening and closing.",
-    content:     `# Understanding Line Movement in Sports Betting
+    dateModified: "2026-11-06",
+    description: "Why lines move between open and close: sharp money, public money and new information. How to read them, and how closing line value grades your price.",
+    content:     `# Line Movement: Why Betting Lines Move and How to Read Them
 
@@ -1642,3 +1662,3 @@ If you bet the Dodgers at -130 and the line closes at -110, the market moved awa
 
-**Hit rate alone is noisy.** Over a few hundred bets a 52% win rate can be luck. At -110 the break-even win rate is 52.38%, so 52% actually loses about 0.8% per bet. A bettor who consistently takes prices better than the close is doing something repeatable, which is why CLV is tracked alongside results. See the CLV guide and the CLV Tracker at /tools/clv-tracker.
+**Hit rate alone is noisy.** Over a few hundred bets a 52% win rate can be luck. At -110 the break-even win rate is 52.38%, so 52% actually loses about 0.8% per bet. A bettor who consistently takes prices better than the close is doing something repeatable, which is why CLV is tracked alongside results. See the [CLV guide](/learn/closing-line-value-clv) and the [CLV Tracker](/tools/clv-tracker).
 
@@ -1669,6 +1689,7 @@ If you bet the Dodgers at -130 and the line closes at -110, the market moved awa
 Tools to use:
-1. **Action Network** — shows opening, closing, and line movement history
-2. **Covers.com** — historical odds from all books
-3. **BookMaker.eu** — European odds archive (sharper than US lines)
-4. **Your own spreadsheet** — track opening and closing for every bet
+1. **Beezy's [Odds Terminal](/ev)** — every book's current price for a market on one screen, so a move at one book stands out against the rest
+2. **Action Network** — shows opening, closing, and line movement history
+3. **Covers.com** — historical odds from all books
+4. **BookMaker.eu** — European odds archive (sharper than US lines)
+5. **Your own spreadsheet** — track opening and closing for every bet
 
@@ -1749,4 +1770,4 @@ The pros don't see line movement as noise. They see it as the market confessing
     datePublished: "2026-07-04",
-    dateModified: "2026-10-15",
-    description: "A positive ROI over a few hundred bets can be pure luck -- or a soft-line artifact. Closing Line Value (CLV) is the leakage-proof test of whether you are actually beating the market.",
+    dateModified: "2026-11-06",
+    description: "Closing line value compares the price you took with the closing price: why it grades a bettor, or a model, faster than ROI, and how to track it.",
     content:     `# Closing Line Value: A Better Test Than ROI
@@ -1769,3 +1790,3 @@ If you bet a home run prop at +450 and it closes at +400, you beat the close by
 
-Why does this matter more than whether the bet won? Because the closing line is the sharpest number in the market -- it has absorbed every injury report, lineup card, weather update, and every dollar of informed money. Beating the close is widely used as a test of skill: **bettors who consistently take better prices than the close tend to be profitable over time**, whatever their recent win-loss record says.
+Why does this matter more than whether the bet won? Because the closing line is the sharpest number in the market -- it has absorbed every injury report, lineup card, weather update, and every dollar of informed money. Beating the close is widely used as a test of skill: **bettors who consistently take better prices than the close tend to be profitable over time**, whatever their recent win-loss record says. The moves themselves (sharp money, public money, late information) are covered in the [line movement guide](/learn/line-movement-sports-betting).
 
@@ -1775,3 +1796,3 @@ ROI can be inflated by accident: train a model on data that overlaps the backtes
 
-That is why CLV matters to us. Today a Beezy system needs at least 200 settled bets, a positive ROI and good calibration before it can leave paper mode, and we are moving toward a CLV requirement as well. A system that shows positive ROI but flat-or-negative CLV may be beating a soft historical line rather than the market, so we treat it as unproven. Track it yourself in the CLV Tracker at /tools/clv-tracker.
+That is why CLV matters to us. Today a Beezy system needs at least 200 settled bets, a positive ROI and good calibration before it can leave paper mode (the [Models](/models) page shows each system's sample and status), and we are moving toward a CLV requirement as well. A system that shows positive ROI but flat-or-negative CLV may be beating a soft historical line rather than the market, so we treat it as unproven. Track it yourself in the [CLV Tracker](/tools/clv-tracker).
 
@@ -1793,3 +1814,3 @@ Win rate tells you what happened. CLV tells you whether it was skill. If you tra
     slug:        "odds-boost-ev",
-    title:       "Odds Boosts: The Most Reliable +EV Bet You Will Ever Make",
+    title:       "Odds Boosts: How to Tell If a Boost Is Actually +EV",
     category:    "Strategy",
@@ -1797,5 +1818,5 @@ Win rate tells you what happened. CLV tells you whether it was skill. If you tra
     datePublished: "2026-07-04",
-    dateModified: "2026-10-15",
-    description: "Profit boosts and promo odds are the one place a sportsbook voluntarily hands you positive expected value. Here is how to compute exactly how much a boost is worth before you tap it.",
-    content:     `# Odds Boosts: The Most Reliable +EV Bet You Will Ever Make
+    dateModified: "2026-11-06",
+    description: "A boost is +EV only when the boosted price beats the market fair price. The three-step check (devig, convert, compare) and the Boost EV Calculator.",
+    content:     `# Odds Boosts: How to Tell If a Boost Is Actually +EV
 
@@ -1811,3 +1832,3 @@ The catch: not every boost clears the bar. A boost from -150 to -135 on a market
 
-**Step 1 -- Find the fair probability.** Take the market's normal two-sided prices (your side and the opposite side) and remove the vig. Convert both to implied probability, then divide your side by the total:
+**Step 1 -- Find the fair probability.** Take the market's normal two-sided prices (your side and the opposite side) and remove the vig (the full method is in [how to remove vig](/learn/how-to-remove-vig-odds)). Convert both to implied probability, then divide your side by the total:
 
@@ -1825,3 +1846,3 @@ A +30% EV bet is enormous -- for reference, professional bettors grind out caree
 
-Our [Boost EV calculator](/tools/boost-ev) does all three steps -- enter the boosted price and the market's normal two-sided prices, and it returns the true EV plus a Kelly-sized stake.
+Our [Boost EV calculator](/tools/boost-ev) does all three steps -- enter the boosted price and the market's normal two-sided prices, and it returns the true EV plus a [Kelly-sized](/learn/kelly-criterion-sports-betting) stake.
 
```

#### beezy-vip/lib/ia.ts (+3/-1)

```diff
diff --git a/beezy-vip/lib/ia.ts b/beezy-vip/lib/ia.ts
index 9ab9525..e6632f0 100644
--- a/beezy-vip/lib/ia.ts
+++ b/beezy-vip/lib/ia.ts
@@ -2,3 +2,3 @@
  * Information architecture: the ONE place that says which pages exist in the top nav and which pages are views of
- * the same section. Five questions, five nav items; everything else is a tab inside one of them.
+ * the same section. Five questions, five section nav items, plus the guides; everything else is a tab inside one of them.
  *
@@ -11,2 +11,3 @@
  *   Tools    calculators and dashboards       /tools/*
+ *   Learn    how does this market work?       /learn (the guides: one per market and concept; the system, model and tool pages link back to them)
  *   Home     proof, nothing else
@@ -57,2 +58,3 @@ export const NAV: NavItem[] = [
   { label: 'Tools',        href: '/tools',   prefixes: ['/tools'] },
+  { label: 'Learn',        href: '/learn',   prefixes: ['/learn'] },
 ]
```

#### beezy-vip/tests/ia.test.ts (+4/-2)

```diff
diff --git a/beezy-vip/tests/ia.test.ts b/beezy-vip/tests/ia.test.ts
index 6749556..7a4d89c 100644
--- a/beezy-vip/tests/ia.test.ts
+++ b/beezy-vip/tests/ia.test.ts
@@ -27,4 +27,6 @@ describe('information architecture', () => {
 
-  it('the five nav questions are the only top-level items', () => {
-    expect(NAV.map(n => n.label)).toEqual(['Home', 'Odds Terminal', 'Picks', 'Results', 'Tools'])
+  it('the five nav questions plus Learn are the only top-level items', () => {
+    expect(NAV.map(n => n.label)).toEqual(['Home', 'Odds Terminal', 'Picks', 'Results', 'Tools', 'Learn'])
+    expect(navActive('/learn/f5-betting-mlb', NAV[5])).toBe(true)
+    expect(sectionFor('/learn')).toBeNull()   // like Tools: a nav item, not a section with tabs
   })
```
