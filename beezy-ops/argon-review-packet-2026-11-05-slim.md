# Argon Review Packet (SLIM) - lmaynor/mlb-betting

Same 8 open PRs as the full packet, rebuilt to cut token cost: diffs use 1 line of context; oversized generated data files (results JSONs) are replaced by a short sample plus their summary tables, which carry the reviewable claims. Per-PR files are in the argon-packets folder for one-at-a-time feeding.

## PR #181: fix(security): close the 6 confirmed audit findings (paywall integrity)

- URL: https://github.com/lmaynor/mlb-betting/pull/181 | State: OPEN, unmerged | Branch: `fix/security-audit-confirmed` @ 2b851a585 -> main @ 6d325a67b

### PR body

## Summary

Closes the 6 confirmed findings from internal security audit run-1 (report held outside this repo). Paywall-integrity and billing-state fixes only; no behavior change for entitled users or for the pre-launch pass-through mode.

## Changes by finding

- **11f5fa70** - `app/api/og/games-card/route.tsx`: run the card's game-pick selection through the free-preview policy (`limitRows`, game_picks surface) before rendering.
- **c988e847** - `app/api/webhooks/stripe/route.ts`: `customer.subscription.updated` now follows live billing state, the same rule the reconcilers use; only active/trialing subscriptions hold a paid tier.
- **954a0a3a** - `app/api/slate/today/route.ts`, `app/api/stats/clv/route.ts`, `middleware.ts`: both routes check for a session in-handler (401 when anonymous), and the middleware matcher keeps them matched; the public stats summary proxies stay excluded.
- **555aa15d** - `app/dashboard/picks/page.tsx`: today's card is cut server-side with `limitBets` for the viewer before rendering, with the standard locked notice.
- **4a33f607** - `app/api/stripe/checkout/route.ts`, `app/api/webhooks/stripe/route.ts`: checkout binds the Stripe customer in Clerk metadata before creating the session, refuses a second active/trialing subscription (409, points at the billing portal), and creates the session idempotently; `customer.subscription.deleted` checks for a remaining entitling subscription before downgrading.
- **6e9db589** - `app/cheat-sheet/page.tsx`: the posting capability derives from the authenticated viewer only.

## Tests

New regression suites, one per finding area: `tests/og-games-card-access.test.ts`, `tests/stripe-webhook.test.ts`, `tests/stripe-checkout.test.ts`, `tests/slate-clv-auth.test.ts`, `tests/middleware-matcher.test.ts`, `tests/dashboard-picks-access.test.ts`, `tests/cheat-sheet-canpost.test.ts` (34 tests).

- Full jest suite: 71 suites passed, 1094 tests passed, 7 skipped.
- `npx tsc --noEmit`: clean.

Full finding detail, traces, and rationale are in the internal audit report (run-1), which is intentionally not part of this repository.

### Commits

- 2b851a5 fix(security): close the 6 confirmed audit findings (paywall integrity)

### Diffstat

```
beezy-vip/app/api/og/games-card/route.tsx      |  14 +++-
 beezy-vip/app/api/slate/today/route.ts         |   5 ++
 beezy-vip/app/api/stats/clv/route.ts           |   5 ++
 beezy-vip/app/api/stripe/checkout/route.ts     |  34 +++++++--
 beezy-vip/app/api/webhooks/stripe/route.ts     |  56 ++++++++++++--
 beezy-vip/app/cheat-sheet/page.tsx             |   6 +-
 beezy-vip/app/dashboard/picks/page.tsx         |  22 +++++-
 beezy-vip/middleware.ts                        |   7 +-
 beezy-vip/tests/cheat-sheet-canpost.test.ts    |  34 +++++++++
 beezy-vip/tests/dashboard-picks-access.test.ts |  81 ++++++++++++++++++++
 beezy-vip/tests/middleware-matcher.test.ts     |  42 +++++++++++
 beezy-vip/tests/og-games-card-access.test.ts   |  71 ++++++++++++++++++
 beezy-vip/tests/slate-clv-auth.test.ts         |  51 +++++++++++++
 beezy-vip/tests/stripe-checkout.test.ts        |  91 ++++++++++++++++++++++
 beezy-vip/tests/stripe-webhook.test.ts         | 100 +++++++++++++++++++++++++
 15 files changed, 593 insertions(+), 26 deletions(-)
```

### Diff (1-line context)

#### beezy-vip/app/api/og/games-card/route.tsx (+10/-4)

```diff
diff --git a/beezy-vip/app/api/og/games-card/route.tsx b/beezy-vip/app/api/og/games-card/route.tsx
index aca3721..18da51e 100644
--- a/beezy-vip/app/api/og/games-card/route.tsx
+++ b/beezy-vip/app/api/og/games-card/route.tsx
@@ -2,2 +2,3 @@ import { ImageResponse } from "next/og";
 import { OgBrandBadge, type OgPick } from "@/lib/og-brand";
+import { limitRows } from "@/lib/access";
 import { DISCORD_INVITE_LABEL } from "@/lib/links";
@@ -76,6 +77,11 @@ export async function GET() {
 
-  // Game picks: F5 and NRFI only, kelly triggered, top 4 by edge
-  const picks = all
-    .filter(p => p.kelly_triggered && ["F5","NRFI","F1H","GAME"].includes(p.system))
-    .sort((a,b) => Number(b.edge) - Number(a.edge))
+  // Game picks: F5 and NRFI only, kelly triggered, top 4 by edge.
+  // Game picks are a paid set with no free rows (FREE_PREVIEW_ROWS.game_picks = 0 in lib/access.ts) and this image is
+  // public, so the selection goes through the same preview cut the picks surfaces apply, for a public viewer: while
+  // tier gating is on the card carries none of today's game picks (see the same invariant in picks-card/route.tsx);
+  // with gating off the cut is a pass-through and the card shows the top 4 as before.
+  const gamePicks = all.filter(p => p.kelly_triggered && ["F5","NRFI","F1H","GAME"].includes(p.system));
+  const picks = limitRows(gamePicks, { tier: "public", sport: null }, "game_picks", "mlb", r => Number(r.edge))
+    .rows
+    .sort((a, b) => Number(b.edge) - Number(a.edge))
     .slice(0, 4);
```

#### beezy-vip/app/api/slate/today/route.ts (+5/-0)

```diff
diff --git a/beezy-vip/app/api/slate/today/route.ts b/beezy-vip/app/api/slate/today/route.ts
index 2cdb016..d863054 100644
--- a/beezy-vip/app/api/slate/today/route.ts
+++ b/beezy-vip/app/api/slate/today/route.ts
@@ -1,2 +1,4 @@
 import { NextRequest, NextResponse } from 'next/server'
+import { getUserId } from '@/lib/auth'
+import { AUTH_DISABLED } from '@/lib/auth-mode'
 
@@ -6,2 +8,5 @@ const API_KEY = process.env.BETTING_API_KEY ?? ''
 export async function GET(_req: NextRequest) {
+  // Same login gate as the /tools/slate page: this route is that page's data plane, not a public surface.
+  const userId = await getUserId()
+  if (!userId && !AUTH_DISABLED) return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
   if (!API_URL) return NextResponse.json({ error: 'API not configured' }, { status: 500 })
```

#### beezy-vip/app/api/stats/clv/route.ts (+5/-0)

```diff
diff --git a/beezy-vip/app/api/stats/clv/route.ts b/beezy-vip/app/api/stats/clv/route.ts
index e9e6303..d4322b6 100644
--- a/beezy-vip/app/api/stats/clv/route.ts
+++ b/beezy-vip/app/api/stats/clv/route.ts
@@ -1,2 +1,4 @@
 import { NextRequest, NextResponse } from 'next/server'
+import { getUserId } from '@/lib/auth'
+import { AUTH_DISABLED } from '@/lib/auth-mode'
 
@@ -6,2 +8,5 @@ const API_KEY = process.env.BETTING_API_KEY ?? ''
 export async function GET(req: NextRequest) {
+  // Same login gate as the /tools/clv-tracker page: this route is that page's data plane, not a public surface.
+  const userId = await getUserId()
+  if (!userId && !AUTH_DISABLED) return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
   if (!API_URL) return NextResponse.json({ error: 'API not configured' }, { status: 500 })
```

#### beezy-vip/app/api/stripe/checkout/route.ts (+27/-7)

```diff
diff --git a/beezy-vip/app/api/stripe/checkout/route.ts b/beezy-vip/app/api/stripe/checkout/route.ts
index 70a339a..3e86672 100644
--- a/beezy-vip/app/api/stripe/checkout/route.ts
+++ b/beezy-vip/app/api/stripe/checkout/route.ts
@@ -4,3 +4,3 @@ import { NextRequest, NextResponse } from 'next/server'
 import Stripe                        from 'stripe'
-import { currentUser }               from '@clerk/nextjs/server'
+import { clerkClient, currentUser }  from '@clerk/nextjs/server'
 import { getUserId }                 from '@/lib/auth'
@@ -37,6 +37,27 @@ export async function POST(req: NextRequest) {
 
-  // Reuse existing Stripe customer if they have one
-  const existingCustomerId = user?.privateMetadata?.stripeCustomerId as string | undefined
-
   const stripe = getStripe()
+
+  // One user, one Stripe customer: when none is bound yet, create it and persist the binding BEFORE the session,
+  // so concurrent checkouts (double-submit, two devices, a retry before checkout.session.completed lands) converge
+  // on this customer instead of splitting across customer_email duplicates that orphan the first subscription.
+  let customerId = user?.privateMetadata?.stripeCustomerId as string | undefined
+  if (!customerId) {
+    const customer = await stripe.customers.create({
+      email,
+      metadata: { clerkUserId: userId },
+    })
+    customerId = customer.id
+    const clerk = await clerkClient()
+    await clerk.users.updateUserMetadata(userId, {
+      privateMetadata: { stripeCustomerId: customerId },
+    })
+  }
+
+  // One entitling subscription per user: a second completed checkout would double-bill and leave a subscription
+  // the billing portal cannot reach, so refuse here and point at the portal instead.
+  const existing = await stripe.subscriptions.list({ customer: customerId, status: 'all', limit: 10 })
+  if (existing.data.some(s => s.status === 'active' || s.status === 'trialing')) {
+    return NextResponse.json({ error: 'Already subscribed', portal: '/api/stripe/portal' }, { status: 409 })
+  }
+
   const session = await stripe.checkout.sessions.create({
@@ -44,4 +65,3 @@ export async function POST(req: NextRequest) {
     line_items:         [{ price: priceId, quantity: 1 }],
-    customer:           existingCustomerId,
-    customer_email:     existingCustomerId ? undefined : email,
+    customer:           customerId,
     success_url:        `${base}/dashboard/picks?checkout=success`,
@@ -51,3 +71,3 @@ export async function POST(req: NextRequest) {
     allow_promotion_codes: true,
-  })
+  }, { idempotencyKey: `checkout:${userId}:${priceId}` })
```

#### beezy-vip/app/api/webhooks/stripe/route.ts (+50/-6)

```diff
diff --git a/beezy-vip/app/api/webhooks/stripe/route.ts b/beezy-vip/app/api/webhooks/stripe/route.ts
index 4f28aba..e7301cf 100644
--- a/beezy-vip/app/api/webhooks/stripe/route.ts
+++ b/beezy-vip/app/api/webhooks/stripe/route.ts
@@ -5,3 +5,3 @@ import Stripe from 'stripe'
 import { clerkClient } from '@clerk/nextjs/server'
-import { isLeague, priceToTierMap } from '@/lib/tiers'
+import { isLeague, priceToTierMap, type Tier } from '@/lib/tiers'
 import { syncUserRoles } from '@/lib/discord-sync'
@@ -65,6 +65,38 @@ export async function POST(req: NextRequest) {
       if (clerkId) {
-        await clerk.users.updateUserMetadata(clerkId, {
-          privateMetadata: { tier: 'public', sportChoice: null },
-        })
-        await pushRoles(clerkId, 'public', null)
+        // Downgrade only when no other subscription still entitles this user: a remaining active/trialing
+        // subscription (on this customer, or on the customer bound in Clerk metadata) keeps its tier.
+        const customerIds = new Set<string>()
+        if (typeof sub.customer === 'string') customerIds.add(sub.customer)
+        const owner = await clerk.users.getUser(clerkId).catch(() => null)
+        const bound = owner?.privateMetadata?.stripeCustomerId
+        if (typeof bound === 'string') customerIds.add(bound)
+
+        let remTier: Tier | undefined
+        let remSport: string | null = null
+        for (const customer of customerIds) {
+          const subs = await stripe.subscriptions.list({ customer, status: 'all', limit: 10 }).catch(() => null)
+          if (!subs) continue
+          for (const s of subs.data) {
+            const t = PRICE_TO_TIER[s.items.data[0]?.price.id ?? '']
+            if (s.id !== sub.id && s.metadata?.clerkUserId === clerkId
+              && (s.status === 'active' || s.status === 'trialing') && t) {
+              remTier  = t
+              remSport = isLeague(s.metadata?.sport) ? s.metadata?.sport : null
+              break
+            }
+          }
+          if (remTier) break
+        }
+
+        if (remTier) {
+          await clerk.users.updateUserMetadata(clerkId, {
+            privateMetadata: { tier: remTier, ...(remSport ? { sportChoice: remSport } : {}) },
+          })
+          await pushRoles(clerkId, remTier, remSport)
+        } else {
+          await clerk.users.updateUserMetadata(clerkId, {
+            privateMetadata: { tier: 'public', sportChoice: null },
+          })
+          await pushRoles(clerkId, 'public', null)
+        }
       }
@@ -76,2 +108,14 @@ export async function POST(req: NextRequest) {
       const clerkId  = sub.metadata?.clerkUserId
+      if (!clerkId) break
+
+      // Entitlement follows live billing state, the rule both reconcilers implement: a subscription that is not
+      // active or trialing does not hold a paid tier, whatever price its items still carry.
+      if (sub.status !== 'active' && sub.status !== 'trialing') {
+        await clerk.users.updateUserMetadata(clerkId, {
+          privateMetadata: { tier: 'public', sportChoice: null },
+        })
+        await pushRoles(clerkId, 'public', null)
+        break
+      }
+
       const priceId  = sub.items.data[0]?.price.id
@@ -81,3 +125,3 @@ export async function POST(req: NextRequest) {
 
-      if (clerkId && tier) {
+      if (tier) {
         await clerk.users.updateUserMetadata(clerkId, {
```

#### beezy-vip/app/cheat-sheet/page.tsx (+3/-3)

```diff
diff --git a/beezy-vip/app/cheat-sheet/page.tsx b/beezy-vip/app/cheat-sheet/page.tsx
index 94e5d23..8ead766 100644
--- a/beezy-vip/app/cheat-sheet/page.tsx
+++ b/beezy-vip/app/cheat-sheet/page.tsx
@@ -67,5 +67,4 @@ const RECORD_DAYS = 7
 
-export default async function CheatSheetPage({ searchParams }: { searchParams?: Promise<{ ops?: string }> }) {
+export default async function CheatSheetPage() {
   const date = siteDateKey()
-  const params = searchParams ? await searchParams : undefined
   const recentDates = Array.from({ length: RECORD_DAYS }, (_, i) => addDaysToDateKey(date, -(i + 1)))
@@ -76,3 +75,4 @@ export default async function CheatSheetPage({ searchParams }: { searchParams?:
   ])
-  const canPost = viewer.tier !== 'public' || params?.ops === '1'
+  // Capability flags come from the authenticated viewer only, never from a query parameter.
+  const canPost = viewer.tier !== 'public'
```

#### beezy-vip/app/dashboard/picks/page.tsx (+18/-4)

```diff
diff --git a/beezy-vip/app/dashboard/picks/page.tsx b/beezy-vip/app/dashboard/picks/page.tsx
index 2860e97..9e42b24 100644
--- a/beezy-vip/app/dashboard/picks/page.tsx
+++ b/beezy-vip/app/dashboard/picks/page.tsx
@@ -24,3 +24,6 @@ function ProbBar({ modelProb, marketProb }: { modelProb: number; marketProb: num
 import { CopyBetButton }                        from '@/components/ui/copy-bet-button'
-import { getCurrentUser }                      from '@/lib/auth'
+import { LockedNotice }                         from '@/components/picks/locked-notice'
+import { getCurrentUser, getViewer }            from '@/lib/auth'
+import { limitBets }                            from '@/lib/access-bets'
+import { siteDateKey }                          from '@/lib/dates'
 import type { Metadata } from 'next'
@@ -36,3 +39,3 @@ const DEFAULT_BANKROLL = 1000
 export default async function DashboardPicksPage() {
-  const [picks, stats, user] = await Promise.all([
+  const [picks, stats, user, viewer] = await Promise.all([
     getTodayPicks().catch(() => []),
@@ -40,2 +43,3 @@ export default async function DashboardPicksPage() {
     getCurrentUser(),
+    getViewer(),
   ])
@@ -44,4 +48,8 @@ export default async function DashboardPicksPage() {
 
-  const pending = picks.filter(p => p.result === null).sort((a, b) => beezyscore(b) - beezyscore(a))
-  const settled = picks.filter(p => p.result !== null)
+  // Today's card is cut by the same policy as /api/picks/today (limitBets): the layout gate checks only the tier
+  // name, so without this a Single-Sport Pass for another league would render the full MLB card here.
+  const { bets: visiblePicks, locked } = limitBets(picks, viewer, siteDateKey())
+
+  const pending = visiblePicks.filter(p => p.result === null).sort((a, b) => beezyscore(b) - beezyscore(a))
+  const settled = visiblePicks.filter(p => p.result !== null)
 
@@ -115,2 +123,8 @@ export default async function DashboardPicksPage() {
 
+      {locked > 0 && (
+        <div className="mb-8">
+          <LockedNotice locked={locked} shown={pending.length} what="picks" plan="Today's full card is on a sport pass or All-Access Pro." />
+        </div>
+      )}
+
       {/* Today's settled */}
```

#### beezy-vip/middleware.ts (+5/-2)

```diff
diff --git a/beezy-vip/middleware.ts b/beezy-vip/middleware.ts
index d156533..33f827c 100644
--- a/beezy-vip/middleware.ts
+++ b/beezy-vip/middleware.ts
@@ -85,4 +85,7 @@ export const config = {
     // matched. Keep this list in step with the `revalidate` pages.
-    '/((?!_next|api/(?:og|stats|sparkline|slate|analytics|edge-enrich|tools)(?:/|$)|results$|analytics$|tools$|models(?:/|$)|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
-    '/(api(?!/(?:og|stats|sparkline|slate|analytics|edge-enrich|tools)(?:/|$))|trpc)(.*)',
+    // /api/slate/* and /api/stats/clv are NOT excluded: they are the data plane of the login-gated /tools pages and
+    // their handlers check the session with getUserId(), which only resolves when clerkMiddleware runs. The rest of
+    // /api/stats (the summary proxies) stays excluded: it serves public season aggregates and never reads the viewer.
+    '/((?!_next|api/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools)(?:/|$)|results$|analytics$|tools$|models(?:/|$)|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
+    '/(api(?!/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|edge-enrich|tools)(?:/|$))|trpc)(.*)',
   ],
```

#### beezy-vip/tests/cheat-sheet-canpost.test.ts (+34/-0)

```diff
diff --git a/beezy-vip/tests/cheat-sheet-canpost.test.ts b/beezy-vip/tests/cheat-sheet-canpost.test.ts
new file mode 100644
index 0000000..d0c2f80
--- /dev/null
+++ b/beezy-vip/tests/cheat-sheet-canpost.test.ts
@@ -0,0 +1,34 @@
+/**
+ * @jest-environment node
+ *
+ * Finding 6e9db589 regression: the cheat sheet's canPost capability must come from the authenticated viewer
+ * only. A ?ops=1 query parameter must not grant it to a public viewer.
+ */
+import type { ReactElement } from 'react'
+
+const getViewerMock = jest.fn()
+jest.mock('@/lib/auth', () => ({ getViewer: () => getViewerMock() }))
+jest.mock('@/lib/top-picks-data', () => ({
+  loadTopPlayerPicks: async () => ({ dailyCard: [] }),
+  loadDailyPlaysHistory: async () => [],
+}))
+
+import CheatSheetPage from '@/app/cheat-sheet/page'
+
+type PageProps = { searchParams?: Promise<{ ops?: string }> }
+const callPage = (props: PageProps) =>
+  (CheatSheetPage as unknown as (p: PageProps) => Promise<ReactElement>)(props)
+
+describe('cheat-sheet canPost', () => {
+  it('does not grant posting to a public viewer via ?ops=1', async () => {
+    getViewerMock.mockResolvedValue({ tier: 'public', sport: null })
+    const el = await callPage({ searchParams: Promise.resolve({ ops: '1' }) })
+    expect((el.props as { canPost: boolean }).canPost).toBe(false)
+  })
+
+  it('grants posting to a paid viewer with no query parameter', async () => {
+    getViewerMock.mockResolvedValue({ tier: 'pro_monthly', sport: null })
+    const el = await callPage({})
+    expect((el.props as { canPost: boolean }).canPost).toBe(true)
+  })
+})
```

#### beezy-vip/tests/dashboard-picks-access.test.ts (+81/-0)

```diff
diff --git a/beezy-vip/tests/dashboard-picks-access.test.ts b/beezy-vip/tests/dashboard-picks-access.test.ts
new file mode 100644
index 0000000..137164f
--- /dev/null
+++ b/beezy-vip/tests/dashboard-picks-access.test.ts
@@ -0,0 +1,81 @@
+/**
+ * @jest-environment node
+ *
+ * Finding 555aa15d regression: the dashboard picks page must cut today's card with limitBets (the same policy
+ * as /api/picks/today) before rendering. The dashboard layout gate checks only the tier name, so a Single-Sport
+ * Pass for another league must see only the free preview here, while All-Access sees the full card.
+ */
+import type { ReactElement } from 'react'
+import type { Bet } from '@/lib/types'
+import { siteDateKey } from '@/lib/dates'
+
+const getViewerMock = jest.fn()
+let picksFixture: Bet[] = []
+
+jest.mock('@/lib/betting-api', () => ({
+  apiGetTodayPicks: async () => picksFixture,
+  apiGetStats: async () => ({ overall: { total_bets: '10', win_rate: '55', roi: '4.2', avg_edge: '3' } }),
+}))
+jest.mock('@/lib/auth', () => ({
+  getViewer: () => getViewerMock(),
+  getCurrentUser: async () => null,
+}))
+
+import DashboardPicksPage from '@/app/dashboard/picks/page'
+
+const TODAY = siteDateKey()
+let seq = 0
+function bet(over: Partial<Bet>): Bet {
+  seq += 1
+  return {
+    id: seq, system: 'K', game_date: TODAY, game_pk: seq, bet_type: 'K_OVER_5.5', player: `Player ${seq}`,
+    away_team: 'BOS', home_team: 'NYY', odds: -110, stake: 25, model_prob: 0.6, market_prob: 0.5,
+    edge: 0.05 + seq / 1000, kelly_pct: 0.02, kelly_triggered: true, result: null, profit: null,
+    paper: true, book: 'draftkings', notes: null, created_at: '', sport: 'mlb',
+    ...over,
+  }
+}
+
+// 9 player props (free preview keeps 5 for the wrong sport) + 1 game pick (no free rows at all).
+const FIXTURE: Bet[] = [
+  ...Array.from({ length: 9 }, () => bet({})),
+  bet({ player: null, system: 'NRFI', bet_type: 'NRFI' }),
+]
+
+interface Found { todaysPicks?: string; systems: string[] }
+function inspect(node: unknown, found: Found = { systems: [] }): Found {
+  if (node == null || typeof node !== 'object') return found
+  if (Array.isArray(node)) { node.forEach(n => inspect(n, found)); return found }
+  const el = node as ReactElement
+  if (el.props && typeof el.props === 'object') {
+    const props = el.props as Record<string, unknown>
+    if (props.label === "Today's Picks") found.todaysPicks = String(props.value)
+    if (typeof props.system === 'string') found.systems.push(props.system)
+    inspect(props.children, found)
+  }
+  return found
+}
+
+beforeEach(() => {
+  picksFixture = FIXTURE
+  process.env.ENFORCE_TIERS = '1'
+})
+afterEach(() => {
+  delete process.env.ENFORCE_TIERS
+})
+
+describe('dashboard picks preview cut', () => {
+  it("shows only the free preview to a Single-Sport Pass for another league", async () => {
+    getViewerMock.mockResolvedValue({ tier: 'single_sport', sport: 'nfl' })
+    const found = inspect(await DashboardPicksPage())
+    expect(found.todaysPicks).toBe('5')
+    expect(found.systems).not.toContain('NRFI')
+  })
+
+  it('shows the full card to All-Access', async () => {
+    getViewerMock.mockResolvedValue({ tier: 'pro_monthly', sport: null })
+    const found = inspect(await DashboardPicksPage())
+    expect(found.todaysPicks).toBe('10')
+    expect(found.systems).toContain('NRFI')
+  })
+})
```

#### beezy-vip/tests/middleware-matcher.test.ts (+42/-0)

```diff
diff --git a/beezy-vip/tests/middleware-matcher.test.ts b/beezy-vip/tests/middleware-matcher.test.ts
new file mode 100644
index 0000000..8db167c
--- /dev/null
+++ b/beezy-vip/tests/middleware-matcher.test.ts
@@ -0,0 +1,42 @@
+/**
+ * @jest-environment node
+ *
+ * Finding 954a0a3a regression (matcher half): /api/slate/* and /api/stats/clv must stay matched by Clerk
+ * middleware so the session is available to their handlers' getUserId() checks, while the genuinely public
+ * API surface (the /api/stats summary proxies, the OG cards) stays excluded so it costs no middleware run.
+ */
+jest.mock('@clerk/nextjs/server', () => ({
+  clerkMiddleware: (fn: unknown) => fn,
+  createRouteMatcher: () => () => false,
+}))
+
+import { config } from '@/middleware'
+
+const patterns = (config.matcher as string[]).map(p => new RegExp(`^${p}$`))
+const runs = (path: string) => patterns.some(re => re.test(path))
+
+describe('middleware matcher coverage for session-reading API routes', () => {
+  it.each([
+    '/api/slate/today',
+    '/api/stats/clv',
+    '/dashboard/picks',
+    '/tools/slate',
+    '/tools/clv-tracker',
+    '/api/picks/today',
+    '/picks/mlb',
+  ])('middleware runs for %s', (path) => {
+    expect(runs(path)).toBe(true)
+  })
+
+  it.each([
+    '/api/stats',
+    '/api/stats/summary',
+    '/api/og/games-card',
+    '/api/og/picks-card',
+    '/api/analytics',
+    '/results',
+    '/',
+  ])('middleware stays excluded for the public surface %s', (path) => {
+    expect(runs(path)).toBe(false)
+  })
+})
```

#### beezy-vip/tests/og-games-card-access.test.ts (+71/-0)

```diff
diff --git a/beezy-vip/tests/og-games-card-access.test.ts b/beezy-vip/tests/og-games-card-access.test.ts
new file mode 100644
index 0000000..653e267
--- /dev/null
+++ b/beezy-vip/tests/og-games-card-access.test.ts
@@ -0,0 +1,71 @@
+/**
+ * @jest-environment node
+ *
+ * Finding 11f5fa70 regression: the public OG games card must go through the free-preview policy
+ * (lib/access.ts: FREE_PREVIEW_ROWS.game_picks = 0). While tier gating is on, the card carries none of
+ * today's paid game picks; with gating off (pre-launch default) the cut is a pass-through.
+ */
+import type { ReactElement } from 'react'
+
+jest.mock('next/og', () => ({
+  ImageResponse: class {
+    el: unknown
+    constructor(el: unknown) { this.el = el }
+  },
+}))
+
+const GAME_PICK = {
+  system: 'GAME', bet_type: 'NYY ML', odds: -110, edge: 0.09, kelly_triggered: true,
+  away_team: 'NYY', home_team: 'HOU', stake: 1.5, notes: '',
+}
+
+function collectStrings(node: unknown, out: string[] = []): string[] {
+  if (node == null) return out
+  if (typeof node === 'string' || typeof node === 'number') { out.push(String(node)); return out }
+  if (Array.isArray(node)) { node.forEach(n => collectStrings(n, out)); return out }
+  if (typeof node === 'object' && 'props' in (node as Record<string, unknown>)) {
+    const props = (node as ReactElement).props as Record<string, unknown>
+    for (const [key, value] of Object.entries(props)) {
+      if (key === 'children') collectStrings(value, out)
+      else if (typeof value === 'string') out.push(value)
+    }
+  }
+  return out
+}
+
+let fetchMock: jest.Mock
+
+async function call() {
+  jest.resetModules()
+  process.env.BETTING_API_URL = 'https://api.example.test'
+  fetchMock = jest.fn(async (url: string) => ({
+    json: async () => (url.includes('/picks/today')
+      ? [GAME_PICK]
+      : { overall: { roi: '12.3', total_bets: '321' } }),
+  }))
+  global.fetch = fetchMock as unknown as typeof fetch
+  const { GET } = await import('@/app/api/og/games-card/route')
+  const res = await GET()
+  return collectStrings((res as unknown as { el: unknown }).el)
+}
+
+afterEach(() => {
+  delete process.env.ENFORCE_TIERS
+})
+
+describe('OG games card preview policy', () => {
+  it('exposes no paid game pick while tier gating is on', async () => {
+    process.env.ENFORCE_TIERS = '1'
+    const strings = await call()
+    expect(strings.join(' ')).toContain('NO GAME PICKS TODAY')
+    expect(strings).not.toContain('NYY')
+    expect(strings).not.toContain('/logos/nyy.png')
+  })
+
+  it('renders the top game picks while gating is off (pre-launch pass-through)', async () => {
+    delete process.env.ENFORCE_TIERS
+    const strings = await call()
+    expect(strings).toContain('NYY')
+    expect(strings).toContain('HOU')
+  })
+})
```

#### beezy-vip/tests/slate-clv-auth.test.ts (+51/-0)

```diff
diff --git a/beezy-vip/tests/slate-clv-auth.test.ts b/beezy-vip/tests/slate-clv-auth.test.ts
new file mode 100644
index 0000000..0d26cd5
--- /dev/null
+++ b/beezy-vip/tests/slate-clv-auth.test.ts
@@ -0,0 +1,51 @@
+/**
+ * @jest-environment node
+ *
+ * Finding 954a0a3a regression: /api/slate/today and /api/stats/clv are the data plane of the login-gated
+ * /tools pages, so their handlers must refuse anonymous callers with 401 (and never reach the upstream API,
+ * which would spend the server-side key) while passing signed-in callers through.
+ */
+import { NextRequest } from 'next/server'
+
+const getUserIdMock = jest.fn()
+jest.mock('@/lib/auth', () => ({ getUserId: () => getUserIdMock() }))
+
+let fetchMock: jest.Mock
+const PAYLOAD = { ok: true, rows: [1, 2, 3] }
+
+async function call(path: string): Promise<{ res: Response; fetchMock: jest.Mock }> {
+  jest.resetModules()
+  process.env.BETTING_API_URL = 'https://api.example.test'
+  process.env.BETTING_API_KEY = 'server-side-key'
+  fetchMock = jest.fn(async () => ({ ok: true, json: async () => PAYLOAD }))
+  global.fetch = fetchMock as unknown as typeof fetch
+  const route = path.includes('slate')
+    ? await import('@/app/api/slate/today/route')
+    : await import('@/app/api/stats/clv/route')
+  const res = await route.GET(new NextRequest(`http://localhost${path}`))
+  return { res, fetchMock }
+}
+
+describe('slate + clv route auth', () => {
+  it.each(['/api/slate/today', '/api/stats/clv?days=30'])('returns 401 for anonymous callers: %s', async (path) => {
+    getUserIdMock.mockResolvedValue(null)
+    const { res, fetchMock: fm } = await call(path)
+    expect(res.status).toBe(401)
+    expect(await res.json()).toEqual({ error: 'Unauthorized' })
+    expect(fm).not.toHaveBeenCalled()
+  })
+
+  it.each(['/api/slate/today', '/api/stats/clv?days=30'])('passes signed-in callers through: %s', async (path) => {
+    getUserIdMock.mockResolvedValue('user_1')
+    const { res, fetchMock: fm } = await call(path)
+    expect(res.status).toBe(200)
+    expect(await res.json()).toEqual(PAYLOAD)
+    expect(fm).toHaveBeenCalledTimes(1)
+  })
+
+  it('forwards the query string upstream for the signed-in CLV caller', async () => {
+    getUserIdMock.mockResolvedValue('user_1')
+    const { fetchMock: fm } = await call('/api/stats/clv?days=30')
+    expect(fm.mock.calls[0][0]).toBe('https://api.example.test/api/public/stats/clv?days=30')
+  })
+})
```

#### beezy-vip/tests/stripe-checkout.test.ts (+91/-0)

```diff
diff --git a/beezy-vip/tests/stripe-checkout.test.ts b/beezy-vip/tests/stripe-checkout.test.ts
new file mode 100644
index 0000000..3794db0
--- /dev/null
+++ b/beezy-vip/tests/stripe-checkout.test.ts
@@ -0,0 +1,91 @@
+/**
+ * @jest-environment node
+ *
+ * Finding 4a33f607 regression: checkout must bind one Stripe customer to the Clerk user BEFORE the session is
+ * created (so concurrent checkouts converge instead of splitting customers), must refuse a second subscription
+ * while one is active/trialing, and must make retried session creation idempotent.
+ */
+import { NextRequest } from 'next/server'
+
+const customersCreateMock = jest.fn()
+const subsListMock        = jest.fn()
+const sessionsCreateMock  = jest.fn()
+const updateMetaMock      = jest.fn(async () => ({}))
+const currentUserMock     = jest.fn()
+
+jest.mock('stripe', () => ({
+  __esModule: true,
+  default: class {
+    customers     = { create: (...args: unknown[]) => customersCreateMock(...(args as [])) }
+    subscriptions = { list: (...args: unknown[]) => subsListMock(...(args as [])) }
+    checkout      = { sessions: { create: (...args: unknown[]) => sessionsCreateMock(...(args as [])) } }
+  },
+}))
+jest.mock('@clerk/nextjs/server', () => ({
+  currentUser: () => currentUserMock(),
+  clerkClient: async () => ({ users: { updateUserMetadata: updateMetaMock } }),
+}))
+jest.mock('@/lib/auth', () => ({ getUserId: async () => 'user_1' }))
+
+async function call() {
+  jest.resetModules()
+  process.env.STRIPE_SECRET_KEY = 'sk_test_x'
+  process.env.STRIPE_PRICE_PRO_MONTHLY = 'price_pro'
+  const { POST } = await import('@/app/api/stripe/checkout/route')
+  const req = new NextRequest('http://localhost/api/stripe/checkout', {
+    method: 'POST',
+    headers: { 'content-type': 'application/json' },
+    body: JSON.stringify({ tier: 'pro_monthly' }),
+  })
+  return POST(req)
+}
+
+const clerkUser = (privateMetadata: Record<string, unknown>) => ({
+  emailAddresses: [{ emailAddress: 'luc@example.com' }],
+  privateMetadata,
+})
+
+beforeEach(() => {
+  jest.clearAllMocks()
+  customersCreateMock.mockResolvedValue({ id: 'cus_new' })
+  subsListMock.mockResolvedValue({ data: [] })
+  sessionsCreateMock.mockResolvedValue({ url: 'https://checkout.example/session' })
+})
+
+describe('POST /api/stripe/checkout', () => {
+  it('creates and persists the Stripe customer before the session when none is bound', async () => {
+    currentUserMock.mockResolvedValue(clerkUser({}))
+    const res = await call()
+    expect(res.status).toBe(200)
+    expect(await res.json()).toEqual({ url: 'https://checkout.example/session' })
+
+    expect(customersCreateMock).toHaveBeenCalledWith({ email: 'luc@example.com', metadata: { clerkUserId: 'user_1' } })
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { stripeCustomerId: 'cus_new' } })
+    // Binding is durable before any session exists: a retry after this point reuses cus_new.
+    expect(updateMetaMock.mock.invocationCallOrder[0]).toBeLessThan(sessionsCreateMock.mock.invocationCallOrder[0])
+
+    const [params, options] = sessionsCreateMock.mock.calls[0]
+    expect(params.customer).toBe('cus_new')
+    expect('customer_email' in params).toBe(false)
+    expect(options).toEqual({ idempotencyKey: 'checkout:user_1:price_pro' })
+  })
+
+  it('returns 409 and creates no session when an active subscription already exists', async () => {
+    currentUserMock.mockResolvedValue(clerkUser({ stripeCustomerId: 'cus_9' }))
+    subsListMock.mockResolvedValue({ data: [{ status: 'active' }] })
+    const res = await call()
+    expect(res.status).toBe(409)
+    expect(await res.json()).toEqual({ error: 'Already subscribed', portal: '/api/stripe/portal' })
+    expect(customersCreateMock).not.toHaveBeenCalled()
+    expect(sessionsCreateMock).not.toHaveBeenCalled()
+  })
+
+  it('reuses the bound customer when only a canceled subscription remains', async () => {
+    currentUserMock.mockResolvedValue(clerkUser({ stripeCustomerId: 'cus_9' }))
+    subsListMock.mockResolvedValue({ data: [{ status: 'canceled' }] })
+    const res = await call()
+    expect(res.status).toBe(200)
+    expect(customersCreateMock).not.toHaveBeenCalled()
+    expect(sessionsCreateMock.mock.calls[0][0].customer).toBe('cus_9')
+  })
+})
```

#### beezy-vip/tests/stripe-webhook.test.ts (+100/-0)

```diff
diff --git a/beezy-vip/tests/stripe-webhook.test.ts b/beezy-vip/tests/stripe-webhook.test.ts
new file mode 100644
index 0000000..f5c9cd2
--- /dev/null
+++ b/beezy-vip/tests/stripe-webhook.test.ts
@@ -0,0 +1,100 @@
+/**
+ * @jest-environment node
+ *
+ * Finding c988e847 regression: customer.subscription.updated must follow live billing state (the rule both
+ * reconcilers implement) - a subscription that is not active or trialing writes tier 'public' and clears
+ * sportChoice, whatever price its items still carry. Also covers the subscription.deleted guard: a remaining
+ * active/trialing subscription keeps its tier instead of being downgraded by the other subscription's deletion.
+ */
+import { NextRequest } from 'next/server'
+
+const constructEventMock = jest.fn()
+const subsListMock       = jest.fn()
+const updateMetaMock     = jest.fn(async () => ({}))
+const getUserMock        = jest.fn()
+
+jest.mock('stripe', () => ({
+  __esModule: true,
+  default: class {
+    webhooks = { constructEvent: (...args: unknown[]) => constructEventMock(...(args as [])) }
+    subscriptions = { list: (...args: unknown[]) => subsListMock(...(args as [])) }
+  },
+}))
+jest.mock('@clerk/nextjs/server', () => ({
+  clerkClient: async () => ({ users: { updateUserMetadata: updateMetaMock, getUser: getUserMock } }),
+}))
+jest.mock('@/lib/discord-sync', () => ({
+  syncUserRoles: jest.fn(async () => ({ ok: true, skipped: false })),
+}))
+
+type SubOverrides = Record<string, unknown>
+const sub = (o: SubOverrides = {}) => ({
+  id: 'sub_1',
+  customer: 'cus_1',
+  status: 'active',
+  metadata: { clerkUserId: 'user_1' },
+  items: { data: [{ price: { id: 'price_pro' } }] },
+  ...o,
+})
+
+async function call(event: unknown) {
+  jest.resetModules()
+  process.env.STRIPE_SECRET_KEY = 'sk_test_x'
+  process.env.STRIPE_WEBHOOK_SECRET = 'whsec_test_x'
+  process.env.STRIPE_PRICE_PRO_MONTHLY = 'price_pro'
+  constructEventMock.mockReturnValue(event)
+  const { POST } = await import('@/app/api/webhooks/stripe/route')
+  const req = new NextRequest('http://localhost/api/webhooks/stripe', {
+    method: 'POST', body: 'raw', headers: { 'stripe-signature': 'sig' },
+  })
+  return POST(req)
+}
+
+beforeEach(() => {
+  jest.clearAllMocks()
+  getUserMock.mockResolvedValue({ id: 'user_1', privateMetadata: { stripeCustomerId: 'cus_1' } })
+  subsListMock.mockResolvedValue({ data: [] })
+})
+
+describe('customer.subscription.updated', () => {
+  it('revokes the tier for a past_due subscription still carrying a paid price', async () => {
+    const res = await call({ type: 'customer.subscription.updated', data: { object: sub({ status: 'past_due' }) } })
+    expect(res.status).toBe(200)
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { tier: 'public', sportChoice: null } })
+    expect(updateMetaMock).not.toHaveBeenCalledWith('user_1', expect.objectContaining({
+      privateMetadata: expect.objectContaining({ tier: 'pro_monthly' }),
+    }))
+  })
+
+  it('revokes the tier for a canceled subscription', async () => {
+    await call({ type: 'customer.subscription.updated', data: { object: sub({ status: 'canceled' }) } })
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { tier: 'public', sportChoice: null } })
+  })
+
+  it('grants the price tier for an active subscription', async () => {
+    await call({ type: 'customer.subscription.updated', data: { object: sub({ status: 'active' }) } })
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { tier: 'pro_monthly' } })
+  })
+
+  it('grants the price tier for a trialing subscription', async () => {
+    await call({ type: 'customer.subscription.updated', data: { object: sub({ status: 'trialing' }) } })
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { tier: 'pro_monthly' } })
+  })
+})
+
+describe('customer.subscription.deleted', () => {
+  it('downgrades to public when no other subscription remains', async () => {
+    subsListMock.mockResolvedValue({ data: [sub()] })
+    await call({ type: 'customer.subscription.deleted', data: { object: sub() } })
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { tier: 'public', sportChoice: null } })
+  })
+
+  it('keeps the tier of a remaining active subscription on the same customer', async () => {
+    subsListMock.mockResolvedValue({ data: [sub(), sub({ id: 'sub_2' })] })
+    await call({ type: 'customer.subscription.deleted', data: { object: sub() } })
+    expect(updateMetaMock).toHaveBeenCalledWith('user_1', { privateMetadata: { tier: 'pro_monthly' } })
+    expect(updateMetaMock).not.toHaveBeenCalledWith('user_1', expect.objectContaining({
+      privateMetadata: expect.objectContaining({ tier: 'public' }),
+    }))
+  })
+})
```


## PR #182: feat(kalshi-rfq): combo maker fee reserve, unbiased p_true, *PROT yes-leg pad

- URL: https://github.com/lmaynor/mlb-betting/pull/182 | State: OPEN, unmerged | Branch: `claude/kalshi-rfq-multileg-parlays-7a493a` @ de516b86f -> main @ 6d325a67b

### PR body

## Summary
- `fee_mult` 1.0 -> 0.5: Kalshi's fee schedule (2026-07-07) lists KXMVE combos at maker multiplier 2 on a 0.0175 base = 0.5x the taker formula. Assumes the quote creator pays the maker rate; not zeroed for NFL cross-game combos ("uncorrelated" is undefined in the schedule).
- `p_true` is now the unbiased joint (signed rho, no pair buffer, no independence floor on negative pairs). It previously carried the SGP pair buffer, understating recorded `p_yes_true`/EV on same-game combos by up to 7.5c. `p_cons` (sets `no_bid`) is unchanged. Replay `p_true` for same-game combos from before this PR is not comparable.
- `prot_yes_pad = 0.008` on YES legs of `*PROT` tickers only (unvalidated); last-look baseline `p_leg` stays unpadded.

## Deliberately not built (from the pasted spec)
- `LastLookAndLiabilityGuard`: `RFQMaker._last_look` + `RFQRiskGate` already cover it.
- Same-player different-stat table (0.16-0.22): tape measured 0.70-0.76.
- Game x prop correlations: unmeasured, legs carry no team.
- Banked soccer legs: no banked soccer game-line feed exists.
- `p_model_yes` wiring: separate feature.

Details in `docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md`.

## Test plan
- [x] `tests/test_kalshi_rfq.py`, `test_kalshi_rfq_replay.py`, `test_kalshi_sgp_rho.py`, `test_ev_props.py`: 185 pass
- [ ] CI (7 `test_kalshi_alert_ev` failures locally are a missing `sqlalchemy` in my test venv, unrelated)

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- de516b8 feat(kalshi-rfq): combo maker fee reserve, unbiased p_true, *PROT yes-leg pad

### Diffstat

```
docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md | 22 +++++++-
 ev/kalshi_props.py                               |  3 +-
 ev/kalshi_rfq_pricer.py                          | 53 +++++++++++++-----
 ev/kalshi_rfq_props.py                           |  2 +-
 tests/test_kalshi_rfq.py                         | 68 ++++++++++++++++++++++--
 5 files changed, 129 insertions(+), 19 deletions(-)
```

### Diff (1-line context)

#### docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md (+20/-2)

```diff
diff --git a/docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md b/docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md
index df4e834..a976a4f 100644
--- a/docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md
+++ b/docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md
@@ -36,4 +36,5 @@ shadow modes exist to answer it at $0 risk before anything is sent.
    a walk-forward fit) instead of a flat 85/15; the |model - market| > 0.15 guard is kept.
-5. **Fees.** ROI-on-collateral is net of a reserve using the taker formula, because the quote-creator fee schedule is
-   not documented.
+5. **Fees.** ROI-on-collateral is net of a reserve. Originally the full taker formula (the quote-creator schedule was undocumented);
+   since 2026-11-04 `fee_mult = 0.5`, from kalshi-fee-schedule-2026-07-07.pdf (KXMVE combos: maker multiplier 2 x 0.0175 = 0.035 = 0.5 x 0.07).
+   Assumes the quote creator pays the maker rate.
 6. **`game_key`** follows `ev.kalshi_map` (`nfl:2026-10-25:BUF@KC`), not `date|AWAY@HOME`.
@@ -342 +343,18 @@ REJ histogram, expected P&L (sum of ev * contracts on PLAN rows -- expected, NOT
 latency p99 < 1 s, zero ABORT_SIDE_MISMATCH. Only then discuss production.
+
+## Fee reserve, unbiased p_true, *PROT pad (2026-11-04)
+Checked against a pasted "complete the RFQ engine" spec. What held up and was built (`ev/kalshi_rfq_pricer.py`, `ev/kalshi_props.py`):
+* **Fee reserve 1.0 -> 0.5 x taker.** The fee PDF lists KXMVE combos at maker multiplier 2 on a 0.0175 base. The spec's "0% on uncorrelated NFL combos" is
+  consistent with the PDF (that row is excluded, default maker M = 0) but "uncorrelated" is undefined there, so the reserve is not zeroed (< 0.4c anyway).
+* **p_true is now the unbiased joint**: signed correlations (bounded -0.5..+0.75), no independence floor when a pair is negative, and NO sgp pair buffer
+  (it used to carry the buffer, so recorded `p_yes_true`, `ev` and the replay's `yes_price - p_true` understated the edge on same-game combos by up to 7.5c).
+  p_cons, which sets `no_bid`, is unchanged. Replay `p_true` figures from before this date are not comparable for same-game combos.
+  Effect on quoting is small: `ev >= edge` already held (p_cons >= p_true), so REJ_LOW_ROI was almost entirely the fee reserve.
+* **`*PROT` YES legs get `prot_yes_pad = 0.008`** (both p_true and p_cons; the last-look baseline `p_leg` stays unpadded). UNVALIDATED.
+Not built, and why:
+* `LastLookAndLiabilityGuard`: `RFQMaker._last_look` + `RFQRiskGate` already do hot-game, 1.5c adverse-move, staleness, and per-quote / per-game / per-player caps.
+* Same-player different-stat table (rho 0.16-0.22): the tape measured 0.70-0.76 (NFL rec yds x receptions, NBA points x threes); see "Correlations" above.
+* Game-market x player-prop rho (0.22 / 0.28 / 0.12): no measurement behind them, and legs carry no team, so "same-team RB" cannot be evaluated.
+  Those pairs stay on the 0.15 default.
+* Soccer in `kalshi_game_banked.py`: no banked soccer game-line feed exists; soccer legs still come from the live ParlayAPI path in `kalshi_game_legs.fetch_game_rows`.
+* `p_model_yes` on prop legs: needs a model P(over) at an arbitrary rung; only NBA points/rebounds/assists/threes/pra and NHL sog have c > 0 (`BLEND_C`).
```

#### ev/kalshi_props.py (+2/-1)

```diff
diff --git a/ev/kalshi_props.py b/ev/kalshi_props.py
index ae65b9e..872e604 100644
--- a/ev/kalshi_props.py
+++ b/ev/kalshi_props.py
@@ -196,2 +196,3 @@ class ParsedPropTicker:
     strike: float
+    protected: bool = False      # a <SERIES>PROT twin (void-on-first-half-exit); priced as the base series, padded by the pricer
 
@@ -227,3 +228,3 @@ def parse_prop_ticker(ticker: str):
                             game_date=game_date, team=team, player_code=m.group(1).lower(), jersey=m.group(2), stat=stat,
-                            n=n, strike=float(n) - 0.5)
+                            n=n, strike=float(n) - 0.5, protected=series.endswith(PROTECTED_SUFFIX))
```

#### ev/kalshi_rfq_pricer.py (+41/-12)

```diff
diff --git a/ev/kalshi_rfq_pricer.py b/ev/kalshi_rfq_pricer.py
index b4b10d7..0d54d67 100644
--- a/ev/kalshi_rfq_pricer.py
+++ b/ev/kalshi_rfq_pricer.py
@@ -128,3 +128,11 @@ class PricerConfig:
     model_guard: float = 0.15               # |p_model - p_cons| above this => trust the market (winner's curse)
-    fee_mult: float = 1.0                   # reserve; the quote-creator fee schedule is not documented
+    # Fee reserve as a multiple of the 0.07 taker formula. Kalshi's fee schedule (kalshi-fee-schedule-2026-07-07.pdf) charges maker orders
+    # M x 0.0175 x C x P x (1-P) and lists KXMVE combos (excluding uncorrelated NFL combos) at maker multiplier 2 / taker 1, i.e. 0.035 =
+    # 0.5 x the taker formula. Assumes the quote creator pays the MAKER rate (the schedule does not say; the demo exchange does not charge) and
+    # does not zero the reserve for NFL cross-game combos (the schedule's "uncorrelated" is undefined and the reserve is < 0.4c there anyway).
+    fee_mult: float = 0.5
+    # P(yes | the protected twin did not void) is above the base series' P(over): a player who exits hurt after the first half settles a *PROT
+    # market at the pre-game fair price instead of NO. That only hurts the LAY on a YES leg (a NO leg is already the favourable side), so the pad
+    # goes on YES legs of *PROT tickers only. A flat add is the simplest bound for the small p of a longshot leg. UNVALIDATED.
+    prot_yes_pad: float = 0.008
 
@@ -148,2 +156,3 @@ class LegFairValue:
     p_true_yes: float | None = None  # blended truth; defaults to blend(p_cons, p_model) in __post_init__
+    protected: bool = False         # a <SERIES>PROT ticker (void-on-first-half-exit twin): see PricerConfig.prot_yes_pad
 
@@ -369,5 +378,12 @@ def _reject(rfq_id: str, kind: str, reason: str, **notes) -> QuoteDecision:
 
-def _pair_rho(a: LegFairValue, da: int, b: LegFairValue, db: int, cfg: PricerConfig) -> float:
-    base = SGP_CORR_TABLE.get(frozenset((a.stat, b.stat)), cfg.sgp_default_rho)
-    return max(0.0, base * da * db)
+SIGNED_RHO_BOUNDS = (-0.5, 0.75)
+
+
+def _pair_rho(a: LegFairValue, da: int, b: LegFairValue, db: int, cfg: PricerConfig, signed: bool = False) -> float:
+    """Pairwise copula rho. Default: floored at 0 (ignoring a negative correlation only overprices the lay: the safe side for p_cons).
+    signed=True keeps the sign (bounded) for the unbiased p_true."""
+    base = SGP_CORR_TABLE.get(frozenset((a.stat, b.stat)), cfg.sgp_default_rho) * da * db
+    if signed:
+        return min(SIGNED_RHO_BOUNDS[1], max(SIGNED_RHO_BOUNDS[0], base))
+    return max(0.0, base)
 
@@ -375,3 +391,4 @@ def _pair_rho(a: LegFairValue, da: int, b: LegFairValue, db: int, cfg: PricerCon
 def _copula_joint(ps: list[float], R: np.ndarray, draws: int) -> float:
-    """P(all events) under a Gaussian copula with correlation R (deterministic: fixed seed, common draws)."""
+    """P(all events) under a Gaussian copula with correlation R (deterministic: fixed seed, common draws). Never below independence,
+    unless R carries a negative correlation (only the unbiased p_true passes one): then the Monte Carlo value stands."""
     m = len(ps)
@@ -387,2 +404,4 @@ def _copula_joint(ps: list[float], R: np.ndarray, draws: int) -> float:
     p_mc = float(np.mean(np.all(z <= thr, axis=1)))
+    if bool((R < -1e-12).any()):
+        return min(min(ps), p_mc)
     return min(min(ps), max(p_mc, float(np.prod(ps))))           # Frechet upper bound; never below independence
@@ -482,3 +501,3 @@ class KalshiRFQPricer:
 
-        p_true = self._joint(groups, pad=0.0)
+        p_true = self._joint(groups, pad=0.0, conservative=False)
         p_cons = self._joint(groups, pad=cfg.leg_safety_pad)
@@ -504,7 +523,15 @@ class KalshiRFQPricer:
 
-    def _joint(self, groups: dict, pad: float) -> float:
-        """P(every leg wins). Independent across games; Gaussian copula + per-pair buffer inside a game."""
+    def _leg_p(self, fv: LegFairValue, side: str, p: float) -> float:
+        """A leg's win probability as priced into the joint: a YES leg on a *PROT ticker carries the void-asymmetry pad."""
+        return min(0.995, p + self.cfg.prot_yes_pad) if (fv.protected and side == "yes") else p
+
+    def _joint(self, groups: dict, pad: float, conservative: bool = True) -> float:
+        """P(every leg wins). Independent across games; Gaussian copula inside a game.
+
+        conservative=True (p_cons, which SETS the no_bid): correlations floored at 0 and the capped per-pair buffer added, so it is an upper
+        bound. conservative=False (p_true, used for EV / ROI and recorded as p_yes_true): signed correlations, no buffer, no
+        independence floor when a pair is negatively correlated: the unbiased estimate, so an anti-synergy parlay shows its real edge."""
         cfg, total = self.cfg, 1.0
         for g in groups.values():
-            ps = [min(0.99, p + pad) for _, _, p in g]
+            ps = [min(0.99, self._leg_p(fv, side, p) + pad) for fv, side, p in g]
             if len(g) == 1:
@@ -517,6 +544,8 @@ class KalshiRFQPricer:
                 for j in range(i + 1, m):
-                    R[i, j] = R[j, i] = _pair_rho(g[i][0], dirs[i], g[j][0], dirs[j], cfg)
-            pairs = m * (m - 1) // 2
+                    R[i, j] = R[j, i] = _pair_rho(g[i][0], dirs[i], g[j][0], dirs[j], cfg, signed=not conservative)
             pj = _copula_joint(ps, R, cfg.sgp_mc_draws)
-            total *= min(min(ps), pj + min(cfg.sgp_buffer_cap, cfg.sgp_pair_buffer * pairs))
+            if conservative:
+                pairs = m * (m - 1) // 2
+                pj = min(min(ps), pj + min(cfg.sgp_buffer_cap, cfg.sgp_pair_buffer * pairs))
+            total *= pj
         return total
```

#### ev/kalshi_rfq_props.py (+1/-1)

```diff
diff --git a/ev/kalshi_rfq_props.py b/ev/kalshi_rfq_props.py
index 4c5fbdb..951ee66 100644
--- a/ev/kalshi_rfq_props.py
+++ b/ev/kalshi_rfq_props.py
@@ -126,3 +126,3 @@ class PropFairIndex:
                             stat=p.stat, strike=p.strike, p_cons_yes=float(p_over), n_books=int(n), disp=float(disp),
-                            p_model_yes=None, pooled=pooled, updated_ts=self.updated_ts), why
+                            p_model_yes=None, pooled=pooled, updated_ts=self.updated_ts, protected=p.protected), why
```

#### tests/test_kalshi_rfq.py (+65/-3)

```diff
diff --git a/tests/test_kalshi_rfq.py b/tests/test_kalshi_rfq.py
index 10d248c..ac172ac 100644
--- a/tests/test_kalshi_rfq.py
+++ b/tests/test_kalshi_rfq.py
@@ -348,4 +348,5 @@ def test_same_game_combo_adds_positive_correlation_and_buffer():
     independent = 0.5 * 0.5 * 0.5
-    assert d.p_yes_true > independent + 0.025                              # copula lift + pair buffer
+    assert d.p_yes_true > independent                                      # copula lift (p_true carries no pair buffer)
     assert d.p_yes_true <= 0.5 * 0.5                                       # Frechet: never above the weakest pair
+    assert d.p_yes_cons > independent + 0.025                              # copula lift + pair buffer + leg pad
     assert d.p_yes_cons > d.p_yes_true
@@ -353,3 +354,3 @@ def test_same_game_combo_adds_positive_correlation_and_buffer():
 
-def test_same_game_negative_table_correlation_is_clamped_to_zero():
+def test_same_game_negative_table_correlation_is_clamped_to_zero_for_p_cons_only():
     b = book_of(mk_leg("R", GK, "rb", stat="rush_yds"), mk_leg("P", GK, "qb", stat="pass_yds"),
@@ -357,3 +358,4 @@ def test_same_game_negative_table_correlation_is_clamped_to_zero():
     d = KalshiRFQPricer(b, PricerConfig(allow_same_game_combos=True)).price(combo_rfq(["R", "P", "X"]), NOW)
-    assert d.p_yes_true >= (0.5 * 0.5 + 0.025) * 0.5 - 1e-9                # rho clamped to 0: independence + pair buffer, never below
+    assert d.p_yes_cons >= (0.5 * 0.5 + 0.025) * 0.5 - 1e-9                # rho clamped to 0: independence + pair buffer, never below
+    assert d.p_yes_true < 0.5 * 0.5 * 0.5                                  # p_true keeps the realized -0.14: below independence
 
@@ -1253 +1255,61 @@ def test_sgp_corr_table_holds_empirical_different_player_estimates():
     assert _pair_rho(mk_leg("D", stat="rush_yds"), 1, mk_leg("E", stat="pass_yds", player="p4"), 1, PricerConfig()) == 0.0   # negative clamped
+
+
+# ------------------------------------------------------------------ fee reserve, unbiased p_true, *PROT pad (2026-11-04)
+def test_fee_reserve_defaults_to_the_documented_combo_maker_rate():
+    """kalshi-fee-schedule-2026-07-07.pdf: KXMVE combos maker multiplier 2 x 0.0175 = 0.035 = 0.5 x the 0.07 taker formula."""
+    from mlb.execution.kalshi.fees import taker_fee
+    assert PricerConfig().fee_mult == 0.5
+    d = KalshiRFQPricer(book_of(*three_cross_game(0.4)), PricerConfig()).price(combo_rfq(["T1", "T2", "T3"]), NOW)
+    assert d.quoted and d.notes["fee_reserve"] == pytest.approx(taker_fee(d.no_bid, 100, 0.5) / 100.0, abs=1e-5)
+
+
+def _same_game_pair(stat, p, **kw):
+    a, b = mk_leg("A", stat=stat, p=p, player="p1", **kw), mk_leg("B", stat=stat, p=p, player="p2", **kw)
+    return KalshiRFQPricer(book_of(a, b), PricerConfig(allow_same_game_combos=True)).price(combo_rfq(["A", "B"]), NOW)
+
+
+def test_p_true_keeps_a_negative_correlation_while_p_cons_stays_an_upper_bound():
+    """Two teammates' rush yards (realized rho -0.14): the unbiased joint sits BELOW independence, p_cons above it."""
+    d = _same_game_pair("rush_yds", 0.30)
+    assert d.p_yes_true < 0.30 * 0.30 < d.p_yes_cons
+    assert d.p_yes_cons >= 0.30 * 0.30 + PricerConfig().sgp_pair_buffer          # the pair buffer + leg pad stay on the price-setting side
+
+
+def test_p_true_carries_no_sgp_buffer_and_never_exceeds_p_cons():
+    d = _same_game_pair("unmapped_stat", 0.30)                                    # default rho 0.15
+    cfg = PricerConfig()
+    assert 0.30 * 0.30 <= d.p_yes_true < d.p_yes_cons
+    assert d.p_yes_cons - d.p_yes_true >= cfg.sgp_pair_buffer                     # p_true used to include the buffer, hiding the edge
+
+
+def test_signed_pair_rho_keeps_the_sign_and_bounds_it():
+    from ev.kalshi_rfq_pricer import _pair_rho
+    cfg = PricerConfig()
+    d, e = mk_leg("D", stat="rush_yds"), mk_leg("E", stat="pass_yds", player="p4")
+    assert _pair_rho(d, 1, e, 1, cfg, signed=True) == pytest.approx(-0.14)
+    assert _pair_rho(d, 1, e, -1, cfg, signed=True) == pytest.approx(0.14)         # a NO leg flips the sign
+    assert _pair_rho(d, 1, e, 1, cfg) == 0.0                                       # the default stays floored
+
+
+def test_protected_series_are_flagged_by_the_parser():
+    from ev.kalshi_props import parse_prop_ticker
+    assert parse_prop_ticker("KXNFLRECYDSPROT-26OCT25BUFKC-BUFJSMITH12-50").protected is True
+    assert parse_prop_ticker("KXNFLRECYDS-26OCT25BUFKC-BUFJSMITH12-50").protected is False
+
+
+def test_prot_pad_goes_on_yes_legs_only():
+    cfg = PricerConfig()
+    tickers = ["T1", "T2", "T3"]
+
+    def run(protected, sides):
+        legs = three_cross_game(0.3)
+        legs[0] = mk_leg("T1", legs[0].game_key, "p1", p=0.3, protected=protected)
+        return KalshiRFQPricer(book_of(*legs), cfg).price(combo_rfq(tickers, sides=sides), NOW)
+
+    plain, prot = run(False, None), run(True, None)
+    assert prot.p_yes_cons - plain.p_yes_cons == pytest.approx(cfg.prot_yes_pad * 0.308 * 0.308, rel=0.05)   # pad lifts the one leg's p
+    assert prot.p_yes_true > plain.p_yes_true and prot.no_bid <= plain.no_bid
+    no_side_plain, no_side_prot = run(False, ["no", "yes", "yes"]), run(True, ["no", "yes", "yes"])
+    assert no_side_prot.p_yes_cons == pytest.approx(no_side_plain.p_yes_cons)       # a NO leg is already the favourable side
+    assert prot.legs[0]["p_leg"] == plain.legs[0]["p_leg"]                          # the last-look baseline stays unpadded
```


## PR #183: feat(eval): game-line harness; NBA and NFL engines lose to the closing line

- URL: https://github.com/lmaynor/mlb-betting/pull/183 | State: OPEN, unmerged | Branch: `feat/game-line-harness` @ a8d0daa78 -> main @ 6d325a67b

### PR body

## What
A sport-agnostic harness that scores a game-line engine against the de-vigged closing line, plus adapters that replay the shipped engines walk-forward.

- `mlb_core/eval/market_scoring.py`: date-clustered paired log loss, Brier skill, ECE, logit blend weight, edge-bucket monotonicity, the no-model line-shopping control, same-line CLV.
- `nfl/game/market_eval.py` (2021-25 vs nflverse closing lines), `nba/game/market_eval.py` (2025-26 vs BettingPros closes), `nhl/game/market_eval.py` (refuses without odds: none exist historically).
- Fix: `nfl.game.pbp_features` crashed on nflverse's string `play_clock` column, which would have broken the live NFL game-line fit.

## Result
Both engines lose to the closing line on every market (paired log-loss z between -2.7 and -6.3, no significantly positive blend weight). The NFL total runs +2.45 points above the line. Full tables and limits: `docs/analysis/game_line_harness_2026-11-04.md`.

## Limits
- NBA covers 2025-26 only (team box lacks rebounds/turnovers before that, so 14,844 team-games are dropped by the engine's own loader).
- Closes are BettingPros last quotes / nflverse closing lines, not Pinnacle. No historical NHL game-line odds exist.
- Research tool only: nothing in the serving path reads it. Nothing deployed.

## Tests
`pytest -k "nfl or nba or nhl or market or game or deploy"`: 1568 passed. Two reviewers should still check the play_clock fix against what the live NFL board currently serves (not verified).

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- a8d0daa feat(eval): game-line harness scoring NBA / NFL engines against the closing line

### Diffstat

```
CONTEXT.md                                    |   2 +
 docs/analysis/game_line_harness_2026-11-04.md |  71 ++++++++
 mlb_core/eval/__init__.py                     |   1 +
 mlb_core/eval/market_scoring.py               | 250 ++++++++++++++++++++++++++
 nba/game/market_eval.py                       | 201 +++++++++++++++++++++
 nfl/game/market_eval.py                       | 170 ++++++++++++++++++
 nfl/game/pbp_features.py                      |   5 +-
 nhl/game/market_eval.py                       |  49 +++++
 tests/test_game_market_eval.py                |  70 ++++++++
 tests/test_market_scoring.py                  |  71 ++++++++
 10 files changed, 889 insertions(+), 1 deletion(-)
```

### Diff (1-line context)

#### CONTEXT.md (+2/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 3b457df..e52890b 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4136,2 +4136,4 @@ separate, later effort. Full detail lives in `nba/README.md`; plan + decisions i
 
+- **Game-line harness (2026-11-04, `mlb_core/eval/market_scoring.py`, `{nba,nfl,nhl}/game/market_eval.py`, branch `feat/game-line-harness`, code only):** scores a game engine against the closing line with date-clustered paired log loss, Brier skill, ECE, blend weight, edge-bucket monotonicity, the no-model line-shopping control and same-line CLV. Result: the NFL (2021-25, nflverse closes) and NBA (2025-26 only, BettingPros closes) engines both LOSE to the line on every market (log-loss z -2.7 to -6.3; no positive blend weight); the NFL total runs +2.45 points high. NBA coverage is limited by `nan_stats` in the team box (2019-24 has no rebounds/turnovers); NHL has no historical game-line odds so its module refuses. Also fixed `nfl.game.pbp_features` crashing on nflverse's string `play_clock`. See docs/analysis/game_line_harness_2026-11-04.md.
+
 - **Shot charts (2026-11-03, branch `feat/edge-shot-charts`, undeployed):** `nba/shots/` turns a shot table (the supplied `NBA_2004_2025_Shots.csv`, stats.nba.com lineage, ends 2025-04-13) into per-season artifacts under `NBA/shots/`; `nba/shots/charts.py` serves them to the `/edge` inspector (made/missed map, hex map vs league with the -9/-3/0/+3/+9 breaks and an FG% / points-per-shot colour toggle, heat map, zone map, matchup map, assisted-basket map (2025-26 on), filters for last 10 / home / away / vs opponent / quarter, distance curve, quarter table, expected FG% and shot-making) beside the `Trends` tab (game log vs line with rolling means, distribution, splits, minutes fit, teammate-out, variance drivers); the inspector for NBA rows is now Trends / Shots / Prices. 2025-26 and 2026-27 shots come from ESPN play-by-play (`nba/shots/espn.py`). Licensing and source facts: `docs/solutions/integration-issues/nba-shot-chart-source-and-licensing.md`.
```

#### docs/analysis/game_line_harness_2026-11-04.md (+71/-0)

```diff
diff --git a/docs/analysis/game_line_harness_2026-11-04.md b/docs/analysis/game_line_harness_2026-11-04.md
new file mode 100644
index 0000000..faa51a1
--- /dev/null
+++ b/docs/analysis/game_line_harness_2026-11-04.md
@@ -0,0 +1,71 @@
+# Game-line harness: NBA and NFL engines vs the closing lines (2026-11-04)
+
+Code only, nothing deployed, nothing written to GCS or the bets table. Everything here is UNVALIDATED research output.
+
+## What was built
+- `mlb_core/eval/market_scoring.py`: sport-agnostic scoring of a model against a de-vigged market on the same events. Paired log loss
+  (market minus model, so positive = model better) with DATE-CLUSTERED standard errors, Brier skill, ECE, the logit blend weight `c`
+  on (model - market) with cluster-robust SE, edge buckets (win-rate minus implied, ROI at median and best price, rank-correlation
+  monotonicity), the NO-MODEL line-shopping control (both sides of everything), and same-line open-to-close price CLV when open
+  prices are supplied.
+- `nfl/game/market_eval.py`: replays `nfl/game` (Kalman ratings + PBP features + key-number matrix) game by game from 2018, scoring 2021-2025
+  against the nflverse schedule closing spread / total / moneyline and their prices.
+- `nba/game/market_eval.py`: runs `nba.game.evaluate.evaluate_walk_forward` and scores it against BettingPros closing quotes
+  (fresh books only, >= 3 books on the same main line, Consensus pseudo-book excluded, PHO/NOR/UTH mapped).
+- `nhl/game/market_eval.py`: refuses to run without an odds table (see "NHL").
+
+Reproduce:
+
+    GCS_BUCKET=<bucket> python -m nfl.game.market_eval --seasons 2021-2025
+    gcloud storage cp -r gs://<bucket>/Odds/bettingpros_nba_games/{moneyline,spread,total} <dir>   # reads are ~10 s each from a laptop
+    GCS_BUCKET=<bucket> python -m nba.game.market_eval --local-dir <dir>
+
+## Result: neither engine beats the closing line
+| | n | log-loss gain vs market (z) | blend c on (model - market) (z) | edge buckets |
+|---|---|---|---|---|
+| NFL moneyline | 1355 | -0.040 (-5.8) | -0.04 (-0.4) | gap rho -0.40, not rising |
+| NFL spread | 1326 | -0.034 (-4.0) | +0.14 (+1.7) | rho -0.60 |
+| NFL total | 1348 | -0.063 (-6.3) | -0.03 (-0.3) | rho +0.60, not monotone |
+| NBA moneyline | 1272 | -0.021 (-2.7) | +0.22 (+1.5) | rho -0.40 |
+| NBA spread | 1243 | -0.035 (-4.1) | +0.02 (+0.2) | rho -0.60 |
+| NBA total | 1218 | -0.027 (-3.5) | +0.05 (+0.4) | rho -0.10 |
+
+- NFL point forecasts are worse than the line in EVERY season 2021-2025: margin RMSE 13.27 vs 12.63 overall, total RMSE 13.80 vs 13.08, and the
+  engine's total is 0.55 to 4.05 points ABOVE the line every season (+2.45 pooled). Its probabilities are overconfident (ECE 0.10 spread,
+  0.13 total vs 0.006 / 0.015 for the market) and 49-66% of games land in the 8%+ "edge" bucket (ML 49%, spread 56%, total 66%), which is the winner's-curse shape.
+- No blend weight is significantly positive on any market, so there is no sign the engines know something the line does not.
+- Spread and total markets are priced at the market's own line, so `p_mkt` is ~0.5 and the market's information is the line itself;
+  the blend's market weight `a` is not identified there (ignore it); `c` and the log-loss gain are the meaningful numbers.
+- The line-shopping control matters on NBA: betting BOTH sides of every game earns -6.2% at the median price and -2.0% at the best price
+  (shopping alone is worth +4.2% on moneylines). Any NBA ROI quoted at the best book must be read against that, e.g. the model's 0-2% moneyline
+  bucket at +16.5% best-price ROI is mostly shopping plus noise (its win-minus-implied gap is not monotone in edge). NFL has one price per game
+  in nflverse, so there is no shopping effect to subtract there.
+- CLV: not computed. BettingPros stores single-side opening quotes, so an open-to-close price pair on the same line is not available;
+  `clv_price` is implemented and tested for tables that carry both sides. Forward CLV for picks comes from the PROPS ledger and the banked feeds.
+
+## Limits (read before quoting any number)
+- **NBA covers 2025-26 only.** `build_team_game_stats_from_raw` keeps 2,858 of 18,586 team-games: the 2019-24 team box has no rebounds or
+  turnovers (`nan_stats` = 14,844 dropped), so the merged engine cannot be replayed on 2021-2024. The hoopR/ESPN mirror carries those columns and
+  is the way to widen it (follow-up). The unmerged research models on branch `feat/nba-game-models` (`nba/games`) cover 2021-2025 and reached the
+  same NO EDGE verdict on a different feature set (`docs/analysis/nba_game_models_2026-10-20.md` on that branch).
+- NBA closing quotes are BettingPros' last quote per book (quotes older than 4 h before tip dropped); NFL lines are nflverse's closing lines with
+  an undocumented source book. Neither is Pinnacle.
+- Single replay per sport, parameters as shipped; nothing was tuned on these seasons and nothing here is an adoption decision.
+- I did not check which seasons the NFL engine's hand-set constants were chosen on; if any of 2021-2025, these numbers are generous to it.
+
+## A production bug found on the way
+`nfl.game.pbp_features.aggregate_team_game_pbp` took `.mean()` of nflverse's `play_clock`, which is a STRING column, and raised on real data.
+`fit_kalman_and_pbp` (the NFL game board's history fit) calls it unguarded, so the live NFL game-line engine would fail rather than price.
+Fixed with a numeric coercion and a regression test (`tests/test_game_market_eval.py`). I did not check what the deployed board currently serves.
+
+## NHL
+No historical NHL game-line odds exist here: `Odds/bettingpros_nhl/` is player props only, the ParlayAPI game-line archive is ~168 h deep and
+nearly empty for NHL, and BettingPros never quotes Pinnacle. `nhl/game/market_eval.py` therefore exits with an explanation unless given an events
+table, and demands >= 200 events. The way to get one is to bank `OddsAccum/icehockey_nhl` game-line snapshots forward (they exist) and score
+once a season of closes has accumulated; paying for a historical closing-odds archive is the alternative (a decision, not made here).
+
+## Not done / next
+1. Widen NBA to 2021-2025 by feeding the engine hoopR/ESPN team boxes (needs the four-factor columns mapped).
+2. Forward CLV on engine picks (needs picks logged with timestamps; none exist for game lines).
+3. Leakage garble test for the replay loops (scramble results on/after date t, predictions at t unchanged). The loops predict before they update, but
+   that property is not pinned by a test here.
```

#### mlb_core/eval/__init__.py (+1/-0)

```diff
diff --git a/mlb_core/eval/__init__.py b/mlb_core/eval/__init__.py
new file mode 100644
index 0000000..65f4a30
--- /dev/null
+++ b/mlb_core/eval/__init__.py
@@ -0,0 +1 @@
+"""Sport-agnostic evaluation helpers (model vs market scoring)."""
```

#### mlb_core/eval/market_scoring.py (+250/-0)

```diff
diff --git a/mlb_core/eval/market_scoring.py b/mlb_core/eval/market_scoring.py
new file mode 100644
index 0000000..d3c4488
--- /dev/null
+++ b/mlb_core/eval/market_scoring.py
@@ -0,0 +1,250 @@
+"""Score a probability model against a de-vigged market on the SAME events, the way a sharp shop would.
+
+One row per (game, market) event. Required columns:
+    date     str   game day (the CLUSTER for every standard error: games on one day share news / weather / noise)
+    p_model  float model P(event), event = home wins / home covers / over (push removed, or renormalised)
+    p_mkt    float de-vigged closing P(event) from the market
+    y        0/1   realised outcome of the event (pushes and ties already dropped)
+Optional price columns (decimal odds; a = the event, b = the opposite side):
+    dec_a_med, dec_b_med    median book price     dec_a_best, dec_b_best   best book price
+    dec_a_open, dec_b_open, line_open, line_close   opening price on the identical line (CLV)
+
+Everything is UNVALIDATED output of a research tool. What it computes:
+    paired log-loss difference vs the market with date-clustered z (positive = model better)
+    Brier skill score vs the market; ECE; the logit blend weight c on (model - market) with clustered SE
+    edge buckets (model side vs market): win-rate minus implied, ROI at median and best price, monotonicity
+    the NO-MODEL line-shopping control (bet both sides everywhere) so best-price artifacts are not read as alpha
+    price CLV of the model's side, opening price vs close, same line only
+"""
+from __future__ import annotations
+
+import math
+from typing import Dict, Iterable, List, Optional, Sequence
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.odds.utils import american_to_implied_prob, devig_two_way
+
+EPS = 1e-6
+DEFAULT_EDGE_BUCKETS = (0.0, 0.02, 0.04, 0.06, 0.08, 1.0)
+
+
+# ---------------------------------------------------------------------------------------------------- prices
+def american_to_decimal_safe(odds) -> float:
+    o = float(odds)
+    return 1.0 + (o / 100.0 if o > 0 else 100.0 / abs(o))
+
+
+def devig_pair(odds_a, odds_b, method: str = "proportional"):
+    """(p_a, p_b) fair probabilities from two American prices."""
+    return devig_two_way(american_to_implied_prob(odds_a), american_to_implied_prob(odds_b), method)
+
+
+# ---------------------------------------------------------------------------------------------------- statistics
+def clustered_mean(x: Sequence[float], groups: Sequence) -> Dict[str, float]:
+    """Mean with a cluster-robust standard error (clusters = groups, small-sample G/(G-1) correction)."""
+    x = np.asarray(x, dtype=float)
+    ok = ~np.isnan(x)
+    x = x[ok]
+    g = np.asarray(groups)[ok]
+    n = len(x)
+    if n < 2:
+        return {"n": n, "mean": float("nan"), "se": float("nan"), "z": float("nan"), "clusters": 0}
+    m = float(x.mean())
+    df = pd.DataFrame({"x": x, "g": g}).groupby("g")["x"].agg(["sum", "count"])
+    G = len(df)
+    resid = df["sum"] - df["count"] * m
+    se = math.sqrt(float((resid ** 2).sum()) * (G / (G - 1) if G > 1 else 1.0)) / n
+    return {"n": n, "mean": m, "se": se, "z": (m / se) if se > 0 else float("nan"), "clusters": G}
+
+
+def _ll(p, y):
+    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
+    y = np.asarray(y, dtype=float)
+    return -(y * np.log(p) + (1 - y) * np.log(1 - p))
+
+
+def paired_logloss(df: pd.DataFrame) -> Dict[str, float]:
+    """mean(ll_market - ll_model): positive = the model beats the market. Date-clustered."""
+    d = _ll(df["p_mkt"], df["y"]) - _ll(df["p_model"], df["y"])
+    out = clustered_mean(d, df["date"])
+    out["ll_model"] = float(_ll(df["p_model"], df["y"]).mean())
+    out["ll_market"] = float(_ll(df["p_mkt"], df["y"]).mean())
+    return out
+
+
+def brier_skill(df: pd.DataFrame) -> Dict[str, float]:
+    """1 - Brier_model / Brier_market (positive = better than the market); z on the paired Brier difference."""
+    y = df["y"].to_numpy(dtype=float)
+    bm = (df["p_model"].to_numpy(dtype=float) - y) ** 2
+    bk = (df["p_mkt"].to_numpy(dtype=float) - y) ** 2
+    out = clustered_mean(bk - bm, df["date"])
+    out["bss"] = float(1.0 - bm.mean() / bk.mean())
+    return out
+
+
+def ece(p: Sequence[float], y: Sequence[float], bins: int = 10) -> float:
+    p = np.asarray(p, dtype=float)
+    y = np.asarray(y, dtype=float)
+    idx = np.minimum((p * bins).astype(int), bins - 1)
+    tot = 0.0
+    for b in range(bins):
+        m = idx == b
+        if m.any():
+            tot += m.mean() * abs(p[m].mean() - y[m].mean())
+    return float(tot)
+
+
+def _logit(p):
+    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
+    return np.log(p / (1 - p))
+
+
+def blend_weight(df: pd.DataFrame, iters: int = 50) -> Dict[str, float]:
+    """Logistic fit  y ~ a*logit(p_mkt) + c*(logit(p_model) - logit(p_mkt))  (no intercept), cluster-robust SEs.
+    c is the weight on what the model knows beyond the market: ~0 = nothing, >0 = information, <0 = noise."""
+    lm, lk = _logit(df["p_model"]), _logit(df["p_mkt"])
+    X = np.column_stack([lk, lm - lk])
+    y = df["y"].to_numpy(dtype=float)
+    beta = np.array([1.0, 0.0])
+    for _ in range(iters):
+        p = 1 / (1 + np.exp(-X @ beta))
+        W = np.clip(p * (1 - p), 1e-9, None)
+        H = X.T @ (X * W[:, None])
+        step = np.linalg.solve(H, X.T @ (y - p))
+        beta = beta + step
+        if np.abs(step).max() < 1e-9:
+            break
+    p = 1 / (1 + np.exp(-X @ beta))
+    W = np.clip(p * (1 - p), 1e-9, None)
+    Hinv = np.linalg.inv(X.T @ (X * W[:, None]))
+    score = X * (y - p)[:, None]
+    sc = pd.DataFrame(score).groupby(np.asarray(df["date"])).sum().to_numpy()
+    G = len(sc)
+    meat = sc.T @ sc * (G / (G - 1) if G > 1 else 1.0)
+    cov = Hinv @ meat @ Hinv
+    se = np.sqrt(np.clip(np.diag(cov), 0, None))
+    return {"a_market": float(beta[0]), "c_model": float(beta[1]), "se_a": float(se[0]), "se_c": float(se[1]),
+            "z_c": float(beta[1] / se[1]) if se[1] > 0 else float("nan"), "n": int(len(y)), "clusters": int(G)}
+
+
+# ---------------------------------------------------------------------------------------------------- bets
+def _side_frame(df: pd.DataFrame) -> pd.DataFrame:
+    """Per event: the side the model prefers over the market (a = the event, b = the opposite), with its outcome,
+    de-vigged market probability and prices."""
+    d = df.copy()
+    edge_a = d["p_model"] - d["p_mkt"]
+    on_a = edge_a > 0
+    d["edge"] = edge_a.abs()
+    d["win"] = np.where(on_a, d["y"], 1 - d["y"]).astype(float)
+    d["p_mkt_side"] = np.where(on_a, d["p_mkt"], 1 - d["p_mkt"])
+    for kind in ("med", "best"):
+        a, b = f"dec_a_{kind}", f"dec_b_{kind}"
+        d[f"dec_{kind}"] = np.where(on_a, d[a], d[b]) if a in d and b in d else np.nan
+    if "dec_a_open" in d and "dec_b_open" in d:
+        d["dec_open"] = np.where(on_a, d["dec_a_open"], d["dec_b_open"])
+        d["dec_close"] = np.where(on_a, d["dec_a_med"], d["dec_b_med"]) if "dec_a_med" in d else np.nan
+    return d
+
+
+def edge_buckets(df: pd.DataFrame, edges: Iterable[float] = DEFAULT_EDGE_BUCKETS) -> Dict[str, object]:
+    """Win rate minus the market's implied probability, and ROI, by model-vs-market edge bucket (flat 1u)."""
+    d = _side_frame(df)
+    e = list(edges)
+    rows: List[dict] = []
+    for lo, hi in zip(e[:-1], e[1:]):
+        s = d[(d["edge"] >= lo) & (d["edge"] < hi)]
+        if len(s) == 0:
+            continue
+        row = {"bucket": f"{lo:.0%}-{hi:.0%}" if hi < 1 else f"{lo:.0%}+", "n": int(len(s)),
+               "mean_edge": float(s["edge"].mean()), "win_rate": float(s["win"].mean()),
+               "mkt_implied": float(s["p_mkt_side"].mean())}
+        row["gap"] = row["win_rate"] - row["mkt_implied"]
+        for kind in ("med", "best"):
+            col = f"dec_{kind}"
+            if s[col].notna().any():
+                r = clustered_mean(s["win"] * s[col] - 1.0, s["date"])
+                row[f"roi_{kind}"], row[f"roi_{kind}_se"] = r["mean"], r["se"]
+        rows.append(row)
+    tab = pd.DataFrame(rows)
+    mono = {}
+    ok = tab[tab["n"] >= 30] if len(tab) else tab
+    if len(ok) >= 3:
+        order = pd.Series(range(len(ok)), index=ok.index, dtype=float)
+        mono["gap_spearman"] = float(order.corr(ok["gap"], method="spearman"))
+        if "roi_med" in ok:
+            mono["roi_med_spearman"] = float(order.corr(ok["roi_med"], method="spearman"))
+    mono["monotonic_gap"] = bool(len(ok) >= 3 and ok["gap"].is_monotonic_increasing)
+    return {"table": tab, "monotonic": mono}
+
+
+def line_shop_control(df: pd.DataFrame) -> Dict[str, float]:
+    """NO-MODEL control: bet 1u on BOTH sides of every event. ROI = minus the vig at that price; the best-minus-median
+    difference is what line shopping alone is worth, which a model's best-price ROI must be measured against."""
+    out: Dict[str, float] = {"n": int(len(df))}
+    for kind in ("med", "best"):
+        a, b = f"dec_a_{kind}", f"dec_b_{kind}"
+        if a in df and b in df and df[a].notna().any():
+            y = df["y"].to_numpy(dtype=float)
+            both = ((y * df[a].to_numpy(dtype=float) - 1) + ((1 - y) * df[b].to_numpy(dtype=float) - 1)) / 2.0
+            r = clustered_mean(both, df["date"])
+            out[f"roi_{kind}"], out[f"roi_{kind}_se"] = r["mean"], r["se"]
+    if "roi_med" in out and "roi_best" in out:
+        out["shopping_worth"] = out["roi_best"] - out["roi_med"]
+    return out
+
+
+def clv_price(df: pd.DataFrame) -> Dict[str, float]:
+    """Price CLV of the model's side: opening decimal / closing decimal - 1, ONLY where the line did not move.
+    Hypothetical entry at the open; a forward CLV ledger replaces it once picks are logged with timestamps."""
+    d = _side_frame(df)
+    if "dec_open" not in d:
+        return {"n": 0}
+    ok = d["dec_open"].notna() & d["dec_close"].notna()
+    if "line_open" in d and "line_close" in d:
+        ok &= (d["line_open"] == d["line_close"]) | (d["line_open"].isna() & d["line_close"].isna())
+    s = d[ok]
+    return clustered_mean(s["dec_open"] / s["dec_close"] - 1.0, s["date"]) if len(s) else {"n": 0}
+
+
+# ---------------------------------------------------------------------------------------------------- report
+def score_market(df: pd.DataFrame, name: str, edges: Iterable[float] = DEFAULT_EDGE_BUCKETS) -> Dict[str, object]:
+    d = df.dropna(subset=["p_model", "p_mkt", "y"]).copy()
+    d["date"] = d["date"].astype(str)
+    return {"market": name, "n": int(len(d)), "dates": int(d["date"].nunique()),
+            "logloss": paired_logloss(d), "brier": brier_skill(d), "ece_model": ece(d["p_model"], d["y"]),
+            "ece_market": ece(d["p_mkt"], d["y"]), "blend": blend_weight(d), "buckets": edge_buckets(d, edges),
+            "control": line_shop_control(d), "clv": clv_price(d)}
+
+
+def render_markdown(res: Dict[str, object]) -> str:
+    ll, bs, bl = res["logloss"], res["brier"], res["blend"]
+    out = [f"### {res['market']}  (n={res['n']}, {res['dates']} game days)",
+           f"- log loss: model {ll['ll_model']:.4f} vs market {ll['ll_market']:.4f}; paired gain (market - model) "
+           f"{ll['mean']:+.4f} (date-clustered z {ll['z']:+.2f})  [positive = model better]",
+           f"- Brier skill vs market {bs['bss']:+.4f} (z {bs['z']:+.2f}); ECE model {res['ece_model']:.4f} / market "
+           f"{res['ece_market']:.4f}",
+           f"- blend: weight on the market {bl['a_market']:.2f}, weight on (model - market) c = {bl['c_model']:+.3f} "
+           f"(se {bl['se_c']:.3f}, z {bl['z_c']:+.2f})"]
+    tab = res["buckets"]["table"]
+    if len(tab):
+        cols = [c for c in ("bucket", "n", "win_rate", "mkt_implied", "gap", "roi_med", "roi_best") if c in tab]
+        out += ["", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
+        for _, r in tab.iterrows():
+            out.append("| " + " | ".join(r[c] if c == "bucket" else (f"{int(r[c])}" if c == "n" else f"{r[c]:+.3f}")
+                                          for c in cols) + " |")
+        mono = res["buckets"]["monotonic"]
+        out.append("- edge-bucket monotonicity (rank corr of bucket order with win-minus-implied / ROI; the gate wants a "
+                   f"rising gap): gap rho {mono.get('gap_spearman', float('nan')):+.2f}, ROI rho "
+                   f"{mono.get('roi_med_spearman', float('nan')):+.2f}, strictly rising gap: {mono['monotonic_gap']}")
+    c = res["control"]
+    if "roi_med" in c:
+        out.append(f"- no-model control (both sides): ROI median {c['roi_med']:+.3%}"
+                   + (f", best {c['roi_best']:+.3%}; line shopping alone is worth {c['shopping_worth']:+.3%}"
+                      if "roi_best" in c else ""))
+    clv = res["clv"]
+    if clv.get("n"):
+        out.append(f"- open-price CLV of the model side (same line only): {clv['mean']:+.3%} "
+                   f"(n={clv['n']}, z {clv['z']:+.2f}) -- hypothetical entry at the open")
+    return "\n".join(out)
```

#### nba/game/market_eval.py (+201/-0)

```diff
diff --git a/nba/game/market_eval.py b/nba/game/market_eval.py
new file mode 100644
index 0000000..85baeb4
--- /dev/null
+++ b/nba/game/market_eval.py
@@ -0,0 +1,201 @@
+"""Walk-forward score of the NBA game engine (nba.game: Kalman ratings + Four Factors + distributional margin / total)
+against BettingPros CLOSING quotes (Odds/bettingpros_nba_games/{moneyline,spread,total}/{day}.parquet).
+
+COVERAGE LIMIT, measured 2026-11-04: the engine's history loader (nba.game.features.build_team_game_stats_from_raw) keeps
+only the games whose team box has rebounds and turnovers, which is 2025-26 onward (2,858 team-games of 18,586; 14,844 dropped
+as `nan_stats`). So this replays the engine AS DEPLOYED on the seasons it can see, not 2021-2025. The earlier research models in
+nba/games (branch feat/nba-game-models) covered 2021-2025 with a different feature set.
+
+Market per game = books whose quote was updated within 4 h before / 15 min after the scheduled tip (BettingPros keeps a last quote
+per book, some days old); >= 3 books quoting the SAME main line, both sides; the Consensus pseudo-book is excluded. p_mkt = the
+median across those books of each book's proportionally de-vigged probability; median / best price = across the same books.
+
+    GCS_BUCKET=<bucket> python -m nba.game.market_eval --out docs/analysis/nba_game_market_eval.md
+UNVALIDATED research tool.
+"""
+from __future__ import annotations
+
+import argparse
+import logging
+from concurrent.futures import ThreadPoolExecutor
+from typing import Dict, List, Optional, Tuple
+
+import numpy as np
+import pandas as pd
+
+from mlb_core import storage
+from mlb_core.eval import market_scoring as ms
+from nba.game.evaluate import evaluate_walk_forward
+from nba.game.features import build_team_game_stats_from_raw
+from nba.game.run_daily import load_historical_boxscores
+from nba.teams import team_code
+
+log = logging.getLogger("nba.game.market_eval")
+PREFIX = "Odds/bettingpros_nba_games"
+BP_TO_TRICODE = {"PHO": "PHX", "NOR": "NOP", "UTH": "UTA"}      # BettingPros spellings
+MIN_BOOKS = 3
+FRESH_BEFORE_H, FRESH_AFTER_MIN = 4.0, 15.0
+
+
+def _tri(x: str) -> Optional[str]:
+    return BP_TO_TRICODE.get(x) or team_code(x) or None
+
+
+def load_quotes(min_date: str, max_date: str, markets=("moneyline", "spread", "total"),
+                local_dir: Optional[str] = None) -> pd.DataFrame:
+    """Quote partitions for the day range. local_dir = a copy of the prefix made with `gcloud storage cp -r` (each
+    storage.read_parquet call measured ~10 s from a laptop, so the bucket path is for small ranges only)."""
+    if local_dir:
+        import glob
+        import os
+        files = [f for m in markets for f in glob.glob(os.path.join(local_dir, m, "*.parquet"))
+                 if min_date <= os.path.basename(f).split(".")[0] <= max_date]
+        q = pd.concat([pd.read_parquet(f) for f in sorted(files)], ignore_index=True) if files else pd.DataFrame()
+        q = q[q.columns[q.notna().any()]] if len(q) else q
+        log.info("loaded %d local quote files, %d rows", len(files), len(q))
+        return q
+    keys = []
+    for m in markets:
+        for k in storage.list_keys(f"{PREFIX}/{m}/"):
+            day = k.rsplit("/", 1)[-1].split(".")[0]
+            if min_date <= day <= max_date:
+                keys.append(k)
+    with ThreadPoolExecutor(8) as ex:
+        frames = list(ex.map(storage.read_parquet, keys))
+    q = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
+    log.info("loaded %d quote files, %d rows", len(keys), len(q))
+    return q
+
+
+def _fresh_close(q: pd.DataFrame) -> pd.DataFrame:
+    q = q[(q["is_open"] == False) & (q["book_kind"] == "book")].copy()    # noqa: E712
+    tip = pd.to_datetime(q["scheduled"])
+    upd = pd.to_datetime(q["updated"])
+    ok = (upd >= tip - pd.Timedelta(hours=FRESH_BEFORE_H)) & (upd <= tip + pd.Timedelta(minutes=FRESH_AFTER_MIN))
+    return q[ok]
+
+
+def market_by_game(q: pd.DataFrame) -> Dict[Tuple[str, str, str], dict]:
+    """{(home, away, ET day): {'ml': {...}, 'spread': {...}, 'total': {...}}} from fresh closing quotes."""
+    out: Dict[Tuple[str, str, str], dict] = {}
+    fq = _fresh_close(q)
+    for (mk, ev), g in fq.groupby(["market", "event_id"]):
+        home, away = _tri(g["home"].iloc[0]), _tri(g["away"].iloc[0])
+        if not home or not away:
+            continue
+        a_side, b_side = ("home", "away") if mk != "total" else ("over", "under")
+        books = []
+        for _, bg in g.groupby("book"):
+            a = bg[bg["side"] == a_side]
+            b = bg[bg["side"] == b_side]
+            if len(a) and len(b):
+                a, b = a.iloc[-1], b.iloc[-1]
+                books.append({"line": float(a["line"]) if mk != "moneyline" else 0.0, "a": a["odds"], "b": b["odds"]})
+        if not books:
+            continue
+        if mk != "moneyline":                       # keep the books on the modal line (ties: smallest |line|)
+            lines = pd.Series([b["line"] for b in books])
+            top = lines.value_counts()
+            line = min(top[top == top.max()].index, key=abs)
+            books = [b for b in books if b["line"] == line]
+        else:
+            line = None
+        if len(books) < MIN_BOOKS:
+            continue
+        pa = [ms.devig_pair(b["a"], b["b"])[0] for b in books]
+        da = [ms.american_to_decimal_safe(b["a"]) for b in books]
+        db = [ms.american_to_decimal_safe(b["b"]) for b in books]
+        day = str(g["date"].iloc[0])[:10]
+        out.setdefault((home, away, day), {})[{"moneyline": "ml"}.get(mk, mk)] = {
+            "line": line, "p": float(np.median(pa)), "dec_a_med": float(np.median(da)), "dec_b_med": float(np.median(db)),
+            "dec_a_best": float(max(da)), "dec_b_best": float(max(db)), "n": len(books)}
+    return out
+
+
+def _find(mkt: Dict[Tuple[str, str, str], dict], home: str, away: str, day: str) -> Optional[dict]:
+    d0 = pd.Timestamp(day)
+    for off in (0, 1, -1):                               # the master's date may be the UTC day
+        v = mkt.get((home, away, (d0 + pd.Timedelta(days=off)).date().isoformat()))
+        if v:
+            return v
+    return None
+
+
+def replay(local_dir: Optional[str] = None) -> pd.DataFrame:
+    games = build_team_game_stats_from_raw(load_historical_boxscores())
+    days = sorted({g.game_date[:10] for g in games})
+    mkt = market_by_game(load_quotes(days[0], (pd.Timestamp(days[-1]) + pd.Timedelta(days=1)).date().isoformat(),
+                                     local_dir=local_dir))
+    closing: Dict[str, Dict[str, float]] = {}
+    ids = {}
+    for g in games:
+        if g.is_home:
+            ids[g.game_id] = g
+    for gid, h in ids.items():
+        a = next((x for x in games if x.game_id == gid and not x.is_home), None)
+        m = _find(mkt, h.team, a.team, h.game_date[:10]) if a else None
+        if m:
+            c = {}
+            if "spread" in m:
+                c["spread"] = m["spread"]["line"]
+            if "total" in m:
+                c["total"] = m["total"]["line"]
+            closing[gid] = c
+    rep = evaluate_walk_forward(games, closing_odds=closing)
+    rows = []
+    for r in rep.records:
+        m = _find(mkt, r.home_team, r.away_team, r.game_date[:10]) or {}
+        rows.append({"game_id": r.game_id, "date": r.game_date[:10], "home": r.home_team, "away": r.away_team,
+                     "p_home_ml": r.pred_p_home_ml, "p_home_cover": r.pred_home_cover, "p_over": r.pred_over,
+                     "mu_margin": r.pred_margin, "mu_total": r.pred_total, "margin": r.actual_margin,
+                     "total": r.actual_total, "ml": m.get("ml"), "spread": m.get("spread"), "total_m": m.get("total")})
+    return pd.DataFrame(rows)
+
+
+def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
+    out: Dict[str, pd.DataFrame] = {}
+
+    def build(name, mk_col, p_col, y_fn, push_fn):
+        rows = []
+        for r in rec.itertuples(index=False):
+            m = getattr(r, mk_col)
+            p = getattr(r, p_col)
+            if not isinstance(m, dict) or p is None or pd.isna(p) or push_fn(r, m):
+                continue
+            rows.append({"date": r.date, "p_model": float(p), "p_mkt": m["p"], "y": int(y_fn(r, m)),
+                         "dec_a_med": m["dec_a_med"], "dec_b_med": m["dec_b_med"], "dec_a_best": m["dec_a_best"],
+                         "dec_b_best": m["dec_b_best"]})
+        out[name] = pd.DataFrame(rows)
+
+    build("moneyline (home wins)", "ml", "p_home_ml", lambda r, m: r.margin > 0, lambda r, m: r.margin == 0)
+    build("spread (home covers)", "spread", "p_home_cover", lambda r, m: r.margin + m["line"] > 0,
+          lambda r, m: r.margin + m["line"] == 0)
+    build("total (over)", "total_m", "p_over", lambda r, m: r.total > m["line"], lambda r, m: r.total == m["line"])
+    return out
+
+
+def report(rec: pd.DataFrame) -> str:
+    lines = ["## NBA game engine vs BettingPros closing quotes", "",
+             f"- games scored: {len(rec)} ({rec['date'].min()} .. {rec['date'].max()}); with a market: ml "
+             f"{int(rec['ml'].notna().sum())}, spread {int(rec['spread'].notna().sum())}, total "
+             f"{int(rec['total_m'].notna().sum())}", ""]
+    for name, ev in to_events(rec).items():
+        lines += [ms.render_markdown(ms.score_market(ev, name)) if len(ev) > 30 else f"### {name}: n={len(ev)} (too few)", ""]
+    return "\n".join(lines)
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("--out", default=None)
+    ap.add_argument("--local-dir", default=None, help="local copy of Odds/bettingpros_nba_games (moneyline/ spread/ total/)")
+    args = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(message)s")
+    text = report(replay(args.local_dir))
+    print(text)
+    if args.out:
+        open(args.out, "w").write(text + "\n")
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nfl/game/market_eval.py (+170/-0)

```diff
diff --git a/nfl/game/market_eval.py b/nfl/game/market_eval.py
new file mode 100644
index 0000000..36e1c1e
--- /dev/null
+++ b/nfl/game/market_eval.py
@@ -0,0 +1,170 @@
+"""Walk-forward score of the NFL game engine (Kalman ratings + PBP features + key-number matrix) against the CLOSING lines.
+
+Replays every game in chronological order: price it from state built ONLY from earlier games, score it, then update the
+state. Market = nflverse schedule closing spread / total / moneyline with their prices (one price per game, source book not
+documented by nflverse), so there is no line shopping here (median == best). Metrics: mlb_core.eval.market_scoring.
+
+    GCS_BUCKET=<bucket> python -m nfl.game.market_eval --seasons 2021-2025 --out docs/analysis/nfl_game_market_eval.md
+
+UNVALIDATED research tool: nothing in the serving path reads this.
+"""
+from __future__ import annotations
+
+import argparse
+import logging
+from typing import Dict, List, Optional
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.eval import market_scoring as ms
+from nfl.data.read import load as nfl_load
+from nfl.game.kalman_ratings import KalmanNFLTracker
+from nfl.game.model import NFLGameEngine
+from nfl.game.pbp_features import PBPFeatureStore, aggregate_team_game_pbp, compute_matchup_pbp_features
+
+log = logging.getLogger("nfl.game.market_eval")
+WARM_FROM = 2018   # first season of nflverse pbp we mirror
+
+
+def _alias(t: str) -> str:
+    return {"JAC": "JAX", "OAK": "LV", "SD": "LAC", "STL": "LAR", "LA": "LAR", "WSH": "WAS"}.get(str(t), str(t))
+
+
+def _model_p(priced, system: str, side: str) -> Optional[float]:
+    m = next((m for m in priced.markets if m.system == system and m.side == side), None)
+    return None if m is None else float(m.p_model)
+
+
+def replay(test_seasons: List[int], pbp: Optional[pd.DataFrame] = None, sched: Optional[pd.DataFrame] = None
+           ) -> pd.DataFrame:
+    """One row per regular-season game of `test_seasons`: model means and probabilities AT the closing lines, closing
+    lines and prices, and the result. State for a game uses only games that finished before it."""
+    seasons = list(range(WARM_FROM, max(test_seasons) + 1))
+    if pbp is None:
+        pbp = pd.concat([nfl_load("pbp", seasons=[s]) for s in seasons], ignore_index=True)
+    if sched is None:
+        sched = nfl_load("schedules", seasons=seasons)
+    sched = sched[sched["home_score"].notna()].copy()
+    sched["gd"] = sched["gameday"].astype(str).str[:10]
+    sched = sched.sort_values(["gd", "game_id"])
+
+    rows = aggregate_team_game_pbp(pbp)
+    by_game: Dict[str, Dict[str, object]] = {}
+    for r in rows:
+        by_game.setdefault(r.game_id, {})["home" if r.is_home else "away"] = r
+    plays = pbp.groupby("game_id").size().to_dict()
+
+    tracker, store, engine = KalmanNFLTracker(), PBPFeatureStore(), NFLGameEngine()
+    out: List[dict] = []
+    for g in sched.itertuples(index=False):
+        pair = by_game.get(g.game_id)
+        if not pair or "home" not in pair or "away" not in pair:
+            continue
+        h, a = pair["home"], pair["away"]
+        home, away, date = _alias(g.home_team), _alias(g.away_team), g.gd
+        tracker.roll_season(date)
+        if g.season in test_seasons and g.game_type == "REG" and pd.notna(g.spread_line) and pd.notna(g.total_line):
+            k = tracker.predict_game(home, away, int(g.season), int(g.week), date)
+            feats = compute_matchup_pbp_features(home, away, int(g.season), int(g.week), date, store)
+            line_home = -float(g.spread_line)                     # nflverse: positive = home favoured
+            priced = engine.price_game(g.game_id, k, feats, market_odds={
+                "spreads": {"line": line_home}, "totals": {"line": float(g.total_line)}})
+            out.append({
+                "game_id": g.game_id, "date": date, "season": int(g.season), "week": int(g.week), "home": home,
+                "away": away, "mu_margin": priced.mu_margin, "mu_total": priced.mu_total,
+                "p_home_ml": _model_p(priced, "NFL_ML", "home"), "p_home_cover": _model_p(priced, "NFL_SPREAD", "home"),
+                "p_away_cover": _model_p(priced, "NFL_SPREAD", "away"), "p_over": _model_p(priced, "NFL_TOTAL", "over"),
+                "p_under": _model_p(priced, "NFL_TOTAL", "under"), "mkt_margin": float(g.spread_line),
+                "mkt_total": float(g.total_line), "margin": float(g.home_score - g.away_score),
+                "total": float(g.home_score + g.away_score), "home_ml": g.home_moneyline, "away_ml": g.away_moneyline,
+                "home_sp_odds": g.home_spread_odds, "away_sp_odds": g.away_spread_odds, "over_odds": g.over_odds,
+                "under_odds": g.under_odds})
+        # post-game update, mirroring nfl.game.run_daily.fit_kalman_and_pbp
+        store.add_game(h)
+        store.add_game(a)
+        n = float(plays.get(g.game_id, 0))
+        tracker.update_game(home=h.team, away=a.team, home_score=h.team_score, away_score=a.team_score,
+                            home_pass_epa=h.ed_pass_epa, away_pass_epa=a.ed_pass_epa, home_rush_epa=h.ed_rush_epa,
+                            away_rush_epa=a.ed_rush_epa, home_plays=n, away_plays=n,
+                            kalman_margin=h.kalman_obs_margin, game_date=h.game_date)
+    return pd.DataFrame(out)
+
+
+def _two_way(df: pd.DataFrame, a_odds: str, b_odds: str):
+    pa = np.full(len(df), np.nan)
+    for i, (x, y) in enumerate(zip(df[a_odds], df[b_odds])):
+        if pd.notna(x) and pd.notna(y):
+            pa[i] = ms.devig_pair(x, y)[0]
+    da = np.array([ms.american_to_decimal_safe(x) if pd.notna(x) else np.nan for x in df[a_odds]])
+    db = np.array([ms.american_to_decimal_safe(x) if pd.notna(x) else np.nan for x in df[b_odds]])
+    return pa, da, db
+
+
+def to_events(rec: pd.DataFrame) -> Dict[str, pd.DataFrame]:
+    """Records -> per-market event frames for market_scoring.score_market (pushes / ties dropped)."""
+    out: Dict[str, pd.DataFrame] = {}
+    # moneyline: event = home wins
+    d = rec[rec["margin"] != 0].copy()
+    pk, da, db = _two_way(d, "home_ml", "away_ml")
+    out["moneyline (home wins)"] = pd.DataFrame({
+        "date": d["date"], "p_model": d["p_home_ml"], "p_mkt": pk, "y": (d["margin"] > 0).astype(int),
+        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db}).dropna(subset=["p_mkt"])
+    # spread: event = home covers the closing line
+    d = rec[(rec["margin"] + (-rec["mkt_margin"])) != 0].copy()
+    pk, da, db = _two_way(d, "home_sp_odds", "away_sp_odds")
+    pm = d["p_home_cover"] / (d["p_home_cover"] + d["p_away_cover"])
+    out["spread (home covers)"] = pd.DataFrame({
+        "date": d["date"], "p_model": pm, "p_mkt": pk, "y": ((d["margin"] - d["mkt_margin"]) > 0).astype(int),
+        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db}).dropna(subset=["p_mkt"])
+    # total: event = over
+    d = rec[rec["total"] != rec["mkt_total"]].copy()
+    pk, da, db = _two_way(d, "over_odds", "under_odds")
+    pm = d["p_over"] / (d["p_over"] + d["p_under"])
+    out["total (over)"] = pd.DataFrame({
+        "date": d["date"], "p_model": pm, "p_mkt": pk, "y": (d["total"] > d["mkt_total"]).astype(int),
+        "dec_a_med": da, "dec_b_med": db, "dec_a_best": da, "dec_b_best": db}).dropna(subset=["p_mkt"])
+    return out
+
+
+def accuracy_lines(rec: pd.DataFrame) -> List[str]:
+    """Point-forecast check: engine vs the closing line on the realised margin / total."""
+    def rmse(x):
+        return float(np.sqrt(np.mean(np.square(x))))
+    mk = rec["mkt_margin"]                       # nflverse: points the home team is favoured by
+    return [f"- margin RMSE: engine {rmse(rec['margin'] - rec['mu_margin']):.2f} vs closing line "
+            f"{rmse(rec['margin'] - mk):.2f}  (n={len(rec)})",
+            f"- total RMSE: engine {rmse(rec['total'] - rec['mu_total']):.2f} vs closing line "
+            f"{rmse(rec['total'] - rec['mkt_total']):.2f}",
+            f"- mean (engine - line): margin {float((rec['mu_margin'] - mk).mean()):+.2f}, "
+            f"total {float((rec['mu_total'] - rec['mkt_total']).mean()):+.2f}"]
+
+
+def report(rec: pd.DataFrame) -> str:
+    lines = ["## NFL game engine vs closing lines (nflverse schedules)", "", *accuracy_lines(rec), ""]
+    for name, ev in to_events(rec).items():
+        lines += [ms.render_markdown(ms.score_market(ev, name)), ""]
+    return "\n".join(lines)
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
+    ap.add_argument("--seasons", default="2021-2025")
+    ap.add_argument("--out", default=None)
+    ap.add_argument("--records-csv", default=None)
+    args = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(message)s")
+    lo, _, hi = args.seasons.partition("-")
+    seasons = list(range(int(lo), int(hi or lo) + 1))
+    rec = replay(seasons)
+    if args.records_csv:
+        rec.to_csv(args.records_csv, index=False)
+    text = report(rec)
+    print(text)
+    if args.out:
+        open(args.out, "w").write(text + "\n")
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nfl/game/pbp_features.py (+4/-1)

```diff
diff --git a/nfl/game/pbp_features.py b/nfl/game/pbp_features.py
index 456840f..ac96bb1 100644
--- a/nfl/game/pbp_features.py
+++ b/nfl/game/pbp_features.py
@@ -233,3 +233,6 @@ def aggregate_team_game_pbp(pbp: pd.DataFrame) -> List[TeamGamePBP]:
             if "play_clock" in neutral_off.columns and len(neutral_off) > 0:
-                secs_per_play = float(neutral_off["play_clock"].mean())
+                # nflverse writes play_clock as a STRING column; a bare .mean() raised and took the whole engine down
+                secs_per_play = float(pd.to_numeric(neutral_off["play_clock"], errors="coerce").astype("float64").mean())
+                if not np.isfinite(secs_per_play):
+                    secs_per_play = 30.0
             else:
```

#### nhl/game/market_eval.py (+49/-0)

```diff
diff --git a/nhl/game/market_eval.py b/nhl/game/market_eval.py
new file mode 100644
index 0000000..28ea883
--- /dev/null
+++ b/nhl/game/market_eval.py
@@ -0,0 +1,49 @@
+"""NHL game engine vs the market: NOT RUNNABLE on historical data, by design, until closing odds exist.
+
+There is no historical NHL moneyline / puck line / total source in this repo or the bucket (checked 2026-11-04):
+Odds/bettingpros_nhl/ holds player props only, ParlayAPI's game-line archive is ~168 h deep with "nearly empty" NHL
+(docs/solutions/integration-issues/parlayapi-historical-archive-window.md), and BettingPros never quotes Pinnacle.
+Scoring the engine against its OWN outcomes (nhl.game.evaluate) measures calibration, not edge.
+
+What works today: score any odds table you supply, e.g. one built from the banked forward feed
+(OddsAccum/icehockey_nhl/raw/{day}/game_lines_{HHMM}.json) once enough days exist. Required columns are the ones
+mlb_core.eval.market_scoring documents (date, p_model, p_mkt, y, optional prices):
+
+    python -m nhl.game.market_eval --events events.csv --out report.md
+"""
+from __future__ import annotations
+
+import argparse
+import sys
+from typing import List, Optional
+
+import pandas as pd
+
+from mlb_core.eval import market_scoring as ms
+
+MIN_EVENTS = 200
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    ap = argparse.ArgumentParser(description="Score an NHL events table against the market")
+    ap.add_argument("--events", default=None, help="CSV with date,p_model,p_mkt,y[,dec_* prices]")
+    ap.add_argument("--market", default="nhl game line")
+    ap.add_argument("--out", default=None)
+    args = ap.parse_args(argv)
+    if not args.events:
+        print("No NHL historical game-line odds exist to score against (see this module's docstring). Bank the forward "
+              "feed and pass --events.", file=sys.stderr)
+        return 2
+    ev = pd.read_csv(args.events)
+    if len(ev) < MIN_EVENTS:
+        print(f"Only {len(ev)} events; need >= {MIN_EVENTS} before any verdict means anything.", file=sys.stderr)
+        return 2
+    text = ms.render_markdown(ms.score_market(ev, args.market))
+    print(text)
+    if args.out:
+        open(args.out, "w").write(text + "\n")
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### tests/test_game_market_eval.py (+70/-0)

```diff
diff --git a/tests/test_game_market_eval.py b/tests/test_game_market_eval.py
new file mode 100644
index 0000000..6128e00
--- /dev/null
+++ b/tests/test_game_market_eval.py
@@ -0,0 +1,70 @@
+"""Adapters of the game-line harness, offline: NFL event building, NBA quote reduction, NHL refusal, play_clock regression."""
+from __future__ import annotations
+
+import numpy as np
+import pandas as pd
+
+from nba.game import market_eval as nba_me
+from nfl.game import market_eval as nfl_me
+from nfl.game.pbp_features import aggregate_team_game_pbp
+from nhl.game import market_eval as nhl_me
+
+
+def test_nfl_events_drop_pushes_and_ties_and_use_nflverse_sign():
+    rec = pd.DataFrame([
+        # home favoured by 3 (nflverse spread_line = +3), home wins by 7: covers
+        dict(date="2024-09-05", margin=7.0, total=47.0, mkt_margin=3.0, mkt_total=46.0, p_home_ml=0.6, p_home_cover=0.5,
+             p_away_cover=0.5, p_over=0.55, p_under=0.45, home_ml=-150, away_ml=130, home_sp_odds=-110, away_sp_odds=-110,
+             over_odds=-110, under_odds=-110),
+        # push on the spread (home wins by exactly the 3) and on the total
+        dict(date="2024-09-08", margin=3.0, total=46.0, mkt_margin=3.0, mkt_total=46.0, p_home_ml=0.6, p_home_cover=0.5,
+             p_away_cover=0.5, p_over=0.5, p_under=0.5, home_ml=-150, away_ml=130, home_sp_odds=-110, away_sp_odds=-110,
+             over_odds=-110, under_odds=-110),
+        # tie
+        dict(date="2024-09-09", margin=0.0, total=40.0, mkt_margin=-1.0, mkt_total=41.0, p_home_ml=0.5, p_home_cover=0.5,
+             p_away_cover=0.5, p_over=0.5, p_under=0.5, home_ml=100, away_ml=-120, home_sp_odds=-110, away_sp_odds=-110,
+             over_odds=-110, under_odds=-110)])
+    ev = nfl_me.to_events(rec)
+    assert len(ev["moneyline (home wins)"]) == 2 and len(ev["spread (home covers)"]) == 2 and len(ev["total (over)"]) == 2
+    sp = ev["spread (home covers)"]
+    assert sp["y"].tolist() == [1, 1]                    # 7 > 3 covers; a 0-0 margin covers the home +1 line
+    assert abs(sp["p_mkt"].iloc[0] - 0.5) < 1e-9
+
+
+def test_nba_market_reduction_uses_fresh_books_on_the_modal_line_and_drops_consensus():
+    def rows(mk, book, sides, line_a, odds, upd="2023-02-04 22:50:00", kind="book"):
+        return [dict(date="2023-02-04", market=mk, event_id=1, scheduled="2023-02-04 23:00:00", away="WAS", home="BKN",
+                     side=s, line=line_a if s in ("home", "over") else -line_a if mk == "spread" else line_a, book=book,
+                     book_kind=kind, odds=o, is_open=False, updated=upd) for s, o in zip(sides, odds)]
+    q = []
+    for b in ("A", "B", "C"):
+        q += rows("spread", b, ("home", "away"), 1.5, (-110, -110))
+    q += rows("spread", "STALE", ("home", "away"), 4.5, (-110, -110), upd="2023-02-04 06:00:00")
+    q += rows("spread", "Consensus", ("home", "away"), 9.5, (-110, -110), kind="consensus")
+    for b in ("A", "B"):
+        q += rows("total", b, ("over", "under"), 222.5, (-110, -110))                  # only 2 books: dropped
+    m = nba_me.market_by_game(pd.DataFrame(q))
+    g = m[("BKN", "WAS", "2023-02-04")]
+    assert g["spread"]["line"] == 1.5 and g["spread"]["n"] == 3 and abs(g["spread"]["p"] - 0.5) < 1e-9
+    assert "total" not in g
+    assert nba_me._tri("PHO") == "PHX" and nba_me._tri("NOR") == "NOP" and nba_me._tri("UTH") == "UTA"
+
+
+def test_nhl_refuses_without_odds(capsys):
+    assert nhl_me.main([]) == 2
+    assert "No NHL historical game-line odds" in capsys.readouterr().err
+
+
+def test_play_clock_is_a_string_column_in_real_nflverse_pbp():
+    """Regression: nfl.game.pbp_features took .mean() of the string play_clock column and crashed the whole engine."""
+    n = 40
+    pbp = pd.DataFrame({
+        "game_id": ["2024_01_BAL_KC"] * n, "season": 2024, "week": 1, "game_date": "2024-09-05",
+        "home_team": "KC", "away_team": "BAL", "posteam": ["KC", "BAL"] * (n // 2), "defteam": ["BAL", "KC"] * (n // 2),
+        "home_score": 27, "away_score": 20, "play_type": ["pass", "run"] * (n // 2), "pass": [1, 0] * (n // 2),
+        "rush": [0, 1] * (n // 2), "down": 1, "epa": 0.1, "wp": 0.5, "score_differential": 0,
+        "play_clock": ["15", "x"] * (n // 2), "qb_dropback": [1, 0] * (n // 2), "sack": 0, "qb_hit": 0, "yardline_100": 50,
+        "touchdown": 0, "success": 1, "fumble_lost": 0, "interception": 0, "qtr": 2, "game_seconds_remaining": 2000})
+    pbp["play_clock"] = pbp["play_clock"].astype("string")
+    rows = aggregate_team_game_pbp(pbp)
+    assert rows and all(np.isfinite(r.seconds_per_play) for r in rows)
```

#### tests/test_market_scoring.py (+71/-0)

```diff
diff --git a/tests/test_market_scoring.py b/tests/test_market_scoring.py
new file mode 100644
index 0000000..4ceabc7
--- /dev/null
+++ b/tests/test_market_scoring.py
@@ -0,0 +1,71 @@
+"""mlb_core.eval.market_scoring on synthetic events with known ground truth (offline, seeded)."""
+from __future__ import annotations
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.eval import market_scoring as ms
+
+DEC_110 = 1.0 + 100.0 / 110.0
+
+
+def _frame(n=6000, seed=1, model="informed"):
+    rng = np.random.default_rng(seed)
+    dates = np.array([f"2024-01-{(i % 28) + 1:02d}" for i in range(n)])
+    p_true = rng.uniform(0.25, 0.75, n)
+    y = (rng.uniform(size=n) < p_true).astype(int)
+    p_mkt = 0.5 + 0.5 * (p_true - 0.5)                    # the market sees half the signal
+    if model == "informed":
+        p_model = p_true                                       # sees all of it
+    else:
+        p_model = np.clip(rng.uniform(0.25, 0.75, n), 0.01, 0.99)   # pure noise
+    return pd.DataFrame({"date": dates, "p_model": p_model, "p_mkt": p_mkt, "y": y,
+                         "dec_a_med": DEC_110, "dec_b_med": DEC_110, "dec_a_best": DEC_110 + 0.05,
+                         "dec_b_best": DEC_110 + 0.05})
+
+
+def test_informed_model_beats_market_and_noise_loses():
+    good = ms.score_market(_frame(model="informed"), "good")
+    bad = ms.score_market(_frame(model="noise"), "bad")
+    assert good["logloss"]["mean"] > 0 and good["logloss"]["z"] > 2
+    assert bad["logloss"]["mean"] < 0 and bad["logloss"]["z"] < -5
+    assert good["blend"]["c_model"] > 0.3 > bad["blend"]["c_model"]
+    assert good["brier"]["bss"] > 0 > bad["brier"]["bss"]
+
+
+def test_clustered_se_is_larger_when_a_day_effect_is_shared():
+    rng = np.random.default_rng(0)
+    days = np.repeat(np.arange(40), 25)
+    x = rng.normal(size=40)[days] + 0.05 * rng.normal(size=len(days))     # almost all variance is per day
+    naive = x.std(ddof=1) / np.sqrt(len(x))
+    assert ms.clustered_mean(x, days)["se"] > 3 * naive
+
+
+def test_no_model_control_is_minus_the_vig_and_best_price_helps():
+    c = ms.line_shop_control(_frame())
+    assert abs(c["roi_med"] - (DEC_110 - 2.0) / 2.0) < 1e-9
+    assert abs(c["shopping_worth"] - 0.025) < 1e-9     # +0.05 decimal on one of the two legs, averaged
+
+
+def test_edge_buckets_are_monotone_for_an_informed_model_and_flat_for_noise():
+    good = ms.edge_buckets(_frame(n=40000, model="informed"))
+    assert good["monotonic"]["gap_spearman"] > 0.5
+    bad = ms.edge_buckets(_frame(n=40000, model="noise"))
+    tab = bad["table"]
+    assert (tab["gap"].iloc[-1] < tab["gap"].iloc[0]) or bad["monotonic"]["gap_spearman"] < 0.5
+
+
+def test_clv_only_counts_unmoved_lines():
+    d = _frame(n=400)
+    d["dec_a_open"], d["dec_b_open"] = 2.0, 2.0
+    d["line_open"], d["line_close"] = 3.5, 3.5
+    d.loc[:199, "line_close"] = 4.0                      # moved: excluded
+    out = ms.clv_price(d)
+    assert out["n"] == 200 and out["mean"] > 0           # opening 2.0 vs closing ~1.909
+
+
+def test_devig_pair_and_render_run():
+    pa, pb = ms.devig_pair(-110, -110)
+    assert abs(pa - 0.5) < 1e-9 and abs(pa + pb - 1) < 1e-9
+    txt = ms.render_markdown(ms.score_market(_frame(), "demo"))
+    assert "paired gain" in txt and "no-model control" in txt
```


## PR #184: feat(nfl/sim): drive-level Monte Carlo game simulator -- walk-forward evidence, left OFF

- URL: https://github.com/lmaynor/mlb-betting/pull/184 | State: OPEN, unmerged | Branch: `feat/nfl-drive-simulator` @ 51cefd372 -> main @ 6d325a67b

### PR body

## What

A drive-level Markov-chain Monte Carlo NFL game simulator (`nfl/sim/`, research tooling) in which pass attempts, completions, rush attempts, yards and TDs respond to the evolving score state, fitted walk-forward from nflverse pbp, plus its evaluation against the serving EWM engine and the hierarchical engine. One simulated game yields team totals, spread cover and every player prop from the same draws (`nfl/sim/derive.py`). **Not wired into serving; nothing deployed, provisioned or written to GCS. Verdict: leave OFF.**

## Findings (accuracy only, no prices; held-out 2024, 2025, 2026 wks 1-8, paired on the same player-games)

- **The premise is real but is not "12-16%".** Measured from pbp 2018-2025: trailing vs leading pass rate is +1.0% in the first half (CI -0.4..+2.5), +29.5% in the second half, +58% in Q4, +137% down 9+ in Q4; the all-plays average (+13.4%) is the paper's number. The engine carries the fitted clock x score surface and reproduces pass share by script class within ~1 point.
- **Joint structure works:** QB passing yds vs top receiver yds corr +0.46 simulated vs +0.46 empirical; team pass vs rush attempts -0.31 vs -0.37; total vs margin 0.00 vs +0.01.
- **Not better than the serving engine on volume stats:** WORSE on pass attempts (log score -0.345, z -6.4), completions (-0.322, z -5.9), rush attempts, receptions; no clear difference on pass yds / pass TDs / interceptions. rec_yds log score +0.173 (z +19) is a distribution-shape effect the hierarchical engine gets identically (sim minus hierarchical +0.004, z +0.4; MAE and Brier no better).
- **anytime TD is the one candidate:** +0.018 log score (z +3.9), Brier z +2.3, better in every held-out and every replayed season, also beats the hierarchical engine; clears the repo's accuracy bar but has no real-line check and a no-better mean, so it is not adopted.
- **Not a game-level pricing engine:** total MAE 10.61 vs closing line 10.24, cover Brier worse than a coin flip, and key margins are under-produced (|3|: 7.5% vs 11.7% realised; 3/6/7/10/14 together 28.4% vs 33.8%) because there is no end-game strategy.
- **Leakage test:** scrambling every outcome from week 9 on leaves the week-9 draws bit-identical (3/3 games); the same scramble one week earlier changes them (power control).

## Caveats

The held-out seasons were seen while debugging two structural issues (league drift, QB/usage allocation); a lookahead active set (everyone with a `player_stats` row in the game) was found and removed (kept only as `--active oracle`, which roughly halves pass-yards MAE). Details, constants that are design choices rather than fitted, and what was not verified are in the analysis doc.

- `docs/analysis/nfl_drive_simulator_2026-11-05.md` (results, protocol, limits)
- `CONTEXT.md` section 20 entry
- `engine_eval.replay_hierarchical` rows now also carry `player_id` / `game_id` / `team` (additive)

## Tests

`tests/test_nfl_sim.py` (22 offline tests: fit invariance to later seasons, as-of ratings / usage leakage with a negative control, MLE routines, Kaplan-Meier censoring correction, simulator invariants and dependence, score-state recovery on a synthetic pbp). Full suite: 3424 passed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- 51cefd3 docs: NFL drive simulator walk-forward evidence (leave OFF) and CONTEXT entry
- 1f952eb test(nfl/sim): offline tests for fitting, mechanics, joint structure and leakage
- 8583dfa feat(nfl/sim): as-of ratings / usage and the walk-forward evaluation, diagnostics and leakage test
- b725940 feat(nfl/sim): walk-forward fitted drive-level simulator engine and joint-game derivations
- ca579e5 feat(nfl/props): carry player_id / game_id / team on the hierarchical replay rows
- c347a26 feat(nfl/sim): pbp prep tables and the measured score-state pass-rate response

### Diffstat

```
CONTEXT.md                                      |  31 ++
 docs/analysis/nfl_drive_simulator_2026-11-05.md | 573 +++++++++++++++++++
 nfl/props/engine_eval.py                        |   1 +
 nfl/sim/__init__.py                             |  13 +
 nfl/sim/derive.py                               |  53 ++
 nfl/sim/engine.py                               | 392 +++++++++++++
 nfl/sim/evaluate.py                             | 702 ++++++++++++++++++++++++
 nfl/sim/fit.py                                  | 380 +++++++++++++
 nfl/sim/pbp_prep.py                             | 223 ++++++++
 nfl/sim/ratings.py                              | 390 +++++++++++++
 nfl/sim/script_state.py                         | 181 ++++++
 tests/test_nfl_sim.py                           | 357 ++++++++++++
 12 files changed, 3296 insertions(+)
```

### Diff (1-line context)

#### CONTEXT.md (+31/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 3b457df..9b71702 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4240,2 +4240,33 @@ backbone. Full detail in `nfl/README.md`.
 
+- **2026-11-05 drive-level Markov-chain Monte Carlo NFL game simulator (branch `feat/nfl-drive-simulator`; research tooling `nfl/sim/`, NOT wired into serving, OFF,
+  nothing deployed / provisioned / written to GCS).** One simulated joint game -> team totals, spread cover and every player prop from the SAME draws
+  (`nfl/sim/derive.py`: `team_markets`, `prop_prob`, `joint_over`). Full write-up and tables: `docs/analysis/nfl_drive_simulator_2026-11-05.md`.
+  - **Code:** `pbp_prep` (pbp -> play / drive tables, clock x score buckets), `script_state` (MEASURES the score-state response), `fit` (walk-forward MLE / empirical
+    fit from pbp of seasons < the evaluated one: play-call logit with 81 clock x score cells, 4th-down softmax, FG logistic, per-cell sack / int / completion
+    frequencies, right-censored Kaplan-Meier yard pools, clock and field-position pools), `ratings` (as-of team deltas + usage shares), `engine` (vectorised
+    simulator, regulation only), `evaluate` (`run` / `report` / `league` / `leakage` CLIs). Tests: `tests/test_nfl_sim.py` (22, offline).
+    `engine_eval.replay_hierarchical` rows now carry `player_id` / `game_id` / `team` (additive).
+  - **Measured premise** (pbp 2018-2025): trailing teams do pass more, but it is a SECOND-HALF, clock-dependent effect (first half down 1-8 vs up 1-8: +1.0%, CI
+    -0.4..+2.5; second half +29.5%; Q4 +58%; last 10 minutes +86%; down 9+ in Q4 +137%); the paper's "12-16%" is the all-plays average (+13.4%). The engine carries the
+    fitted surface and reproduces pass share by script class within ~1 point.
+  - **Verdict: leave OFF.** Held-out 2024-26 (wks 1-8), paired with the serving EWM engine on the same player-games: WORSE on pass attempts (log score -0.345, z -6.4),
+    completions (-0.322, z -5.9), rush attempts, receptions; no clear difference on pass yds / pass TDs / interceptions; better log score on rec_yds (+0.173, z +19) but that
+    is a distribution-shape effect the hierarchical engine gets identically (sim minus hierarchical +0.004, z +0.4; MAE / Brier no better) and on rush_yds (+0.048, MAE
+    worse); `anytime_td` clears the repo accuracy bar vs serving AND hierarchical (+0.018, z +3.9, Brier z +2.3, 3/3 held-out and 5/5 replayed seasons) but there is no
+    real-line check and its mean is not more accurate, so it is a CANDIDATE only. Joint structure is excellent: QB pass yds vs top receiver yds corr +0.46 simulated vs +0.46
+    empirical, team pass vs rush attempts -0.31 vs -0.37, total vs margin 0.00 vs +0.01. Game level it is NOT a pricing engine: total MAE 10.61 vs closing line 10.24, cover
+    Brier worse than a coin flip, and it under-produces key margins (|3|: 7.5% vs 11.7% realised; (3, 6, 7, 10, 14) together 28.4% vs 33.8%) because there is no
+    end-game strategy. Anchoring each offence to closing-line implied totals (`--anchor lines`) matches the line by construction, adds rec_yds to ADOPT-by-rule and
+    strengthens anytime TD (z +5.3) but leaves volume WORSE.
+  - **Gotchas learned:** (1) a plain pool of play yards understates TDs at every field position (a TD play's yards are CAPPED at the distance to goal) -- the pools are
+    right-censored (Kaplan-Meier) and capped at the current yardline in the engine; (2) taking the active skill players from `player_stats` rows of the game itself is a
+    LOOKAHEAD (rows exist only if a stat was recorded) -- it halves pass-yds MAE (67.6 -> 58.2) and is kept only as `--active oracle`; the as-of set is recent appearances minus
+    injury-report Out / Doubtful; (3) per-appearance usage with positional priors lets backups swamp the QB and starters' share (QB attempts split 64/36); usage is per team
+    game with availability, QB share cubed with a floor, role-holders at per-appearance usage; (4) a simulator fitted on 2018..S-1 under-scores a league that drifted (2024-25
+    +9% points): the as-of league calibration (points and plays per team-game of games already played) is required; (5) the held-out seasons were seen while debugging (2 structural
+    fixes above), so 2024-26 is not a clean confirmation.
+  - **Leakage:** `python -m nfl.sim.evaluate leakage --season 2024 --week 9` permutes every outcome from week 9 on and re-simulates week 9: draws bit-identical (3/3 games);
+    the same permutation one week earlier changes them (3/3), so the test has power.
+  - **Not verified:** any price / CLV / SGP price, overtime, late-game strategy, penalties, weather, rookies / traded players, 2026 beyond week 8.
+
 ---
```

#### docs/analysis/nfl_drive_simulator_2026-11-05.md (+573/-0)

```diff
diff --git a/docs/analysis/nfl_drive_simulator_2026-11-05.md b/docs/analysis/nfl_drive_simulator_2026-11-05.md
new file mode 100644
index 0000000..069a655
--- /dev/null
+++ b/docs/analysis/nfl_drive_simulator_2026-11-05.md
@@ -0,0 +1,573 @@
+# NFL drive-level Markov-chain Monte Carlo simulator -- walk-forward evidence (2026-11-05)
+
+Branch `feat/nfl-drive-simulator`. Code: `nfl/sim/` (research tooling), tests `tests/test_nfl_sim.py`. **Not wired into serving; nothing deployed,
+no job provisioned, nothing written to GCS or the bets table.** Every number below is ACCURACY evidence (log score / MAE / correlations on
+realised outcomes); no price enters any validation, so none of it is edge. Every output stays `validated: false`.
+
+## Bottom line
+
+**Leave it off.** The simulator is a coherent joint-game engine and it reproduces the dependence structure of real games very well (QB passing
+yards vs his top receiver's yards: simulated +0.46, empirical +0.46; the pass-rate response to the score state is reproduced to the point),
+but as a PROP projection engine it is **not better than the serving EWM engine** on the stats where volume matters, and it is **worse** on
+pass attempts / completions / rush attempts / receptions. Its only held-out gains are (i) rec_yds log score, which the hierarchical engine gets
+identically (a distribution-shape effect, no mean information: MAE and Brier do not move), and (ii) `anytime_td`, which clears the repo's accuracy
+bar against the serving engine and the hierarchical engine (details below) but has not been checked at real book lines. As a game-level engine it is
+no better than the market it was compared with (its game total / margin MAE is worse than the closing line's) and it **under-produces the NFL key
+margins** (|margin| = 3: 7.5% simulated vs 11.7% realised). The paper's headline premise is real but is not "12-16%": it is a second-half,
+clock-dependent response of +30% to +140% that is about zero in the first half; the overall average (+13%) is what lands in the 12-16% range.
+
+Headline numbers (held-out 2024, 2025, 2026 wks 1-8 = 3 seasons; paired per player-game on the SAME rows as the serving engine, ratings-only
+simulator, 2,000 draws per game; d log score > 0 favours the simulator; standard errors in parentheses):
+
+| stat | simulator minus serving, log score (se), z | MAE serving -> simulator | verdict (repo rule) |
+|---|---|---|---|
+| pass attempts | -0.345 (0.054), z -6.4 | 7.77 -> 8.15 | WORSE |
+| pass completions | -0.322 (0.055), z -5.9 | 5.35 -> 5.53 | WORSE |
+| pass yards | -0.032 (0.042), z -0.7 | 65.3 -> 66.5 | no clear difference |
+| pass TDs | -0.044 (0.027), z -1.6 | 0.945 -> 0.918 | no clear difference |
+| rush attempts | -0.075 (0.025), z -3.0 | 4.34 -> 4.41 | WORSE |
+| rush yards | +0.048 (0.016), z +3.0 | 27.1 -> 28.2 | no clear gain (3/3 seasons better by log score; Brier and MAE worse) |
+| receptions | -0.041 (0.008), z -5.0 | 1.78 -> 1.78 | WORSE |
+| rec yards | +0.173 (0.009), z +19.0 | 25.24 -> 25.21 | no clear gain (Brier z +1.6, just under 1.645; hierarchical engine: +0.169, so sim minus hierarchical = +0.004, z +0.4) |
+| anytime TD | +0.018 (0.0045), z +3.9; Brier z +2.3; 3/3 held-out seasons and 5/5 replayed | 0.491 -> 0.500 | ADOPT by the accuracy rule; NOT adopted (no real-line check, mean not better) |
+
+## What was built
+
+| module | job |
+|---|---|
+| `nfl/sim/pbp_prep.py` | nflverse pbp -> scrimmage-play / drive / field-goal / 4th-down / clock-gap tables; clock x score state buckets |
+| `nfl/sim/script_state.py` | MEASURES pass rate over expected vs score differential and time remaining (CLI: `python -m nfl.sim.script_state`) |
+| `nfl/sim/fit.py` | walk-forward MLE / empirical fit of every engine parameter from pbp of seasons < the evaluated season |
+| `nfl/sim/ratings.py` | as-of team rating deltas (EWM, empirical-Bayes shrinkage) and as-of player usage shares |
+| `nfl/sim/engine.py` | vectorised simulator: N coherent joint games per call, regulation only |
+| `nfl/sim/derive.py` | team markets, prop probabilities and same-game joint probabilities read off the SAME draws |
+| `nfl/sim/evaluate.py` | walk-forward replay vs the serving and hierarchical engines, diagnostics, leakage test (`run`, `report`, `league`, `leakage`) |
+
+`nfl.props.engine_eval.replay_hierarchical` now also carries `player_id` / `game_id` / `team` on its rows (additive) so the third engine joins on the
+same player-games.
+
+### How the engine works
+
+Per simulated game the state is possession, yardline_100, down, yards to go, game clock and both scores. Each loop iteration advances every unfinished
+game by one action: drive start; 4th-down choice (softmax over go / field goal / punt); a scrimmage play whose pass probability comes from the fitted
+call model (down, distance, field position AND 9 clock states x 9 score states); on a pass: sack -> target (QB share, receiver share) -> interception /
+completion -> yards; on a run: rusher by carry share -> yards; clock from empirical snap-to-snap pools by (outcome, hurry class); drive ends (TD +
+extra point / two-point, FG, punt, turnover with defensive-TD chance, downs, missed FG) with next field position from empirical pools; halftime flips
+possession. Because each pass play updates the QB's attempts / yards / TDs AND the receiver's targets / yards / TDs in the same step, every player
+stat of the game is a function of the same plays, so QB-receiver, pass-rush and total-margin dependence is produced by the mechanics, not imposed.
+
+What is fitted from pbp of seasons strictly before the evaluated season S (2018..S-1; L2-ridged logistic / softmax by L-BFGS, or empirical):
+the play-call logit (94 features incl. the 81 clock x score cells); the 4th-down softmax; field-goal make probability by kick distance; sack /
+interception / completion frequencies per (field zone x distance bucket x script class) cell with hierarchical shrinkage; completion-yard and rush-yard
+distributions per cell -- as **right-censored Kaplan-Meier pools**: a touchdown play's yards equal the distance to the goal line (it was capped), so a
+plain resampling pool understated pass TDs by ~25% until the censoring was modelled; snap-to-snap and end-of-drive clock pools; next-drive field
+position pools; extra-point / two-point rates; pick-six / fumble-return rates. Team rating deltas (sack, interception, completion on the logit scale;
+yards per completion, per carry, seconds per play as ratios; pass-rate-over-expected as a Newton step) use EWM states (half-life 8 team games, 0.7
+off-season carry) shrunk toward the AS-OF league rate with pseudo-counts estimated by method of moments from the between-team variance of
+team-season rates (training seasons only: e.g. sack 217, completion 293, yards per completion 225, pace 151 plays). League level is tracked as-of:
+each week a four-step fixed-point calibration makes an average-team matchup reproduce the points and plays per team-game of the league as-of that week
+(results already played), so a league that scores more than the training seasons is followed from past games only.
+
+**Constants that are design choices, not fitted** (chosen a priori or while debugging on development output -- see "Information and development
+discipline"): team half-life 8 games, off-season carry 0.7, player half-life 6 games, QB half-life 3 games, QB share cubed with a 0.48-of-leader floor,
+role-holder thresholds (4 targets / 8 carries per appearance), 10-game usage window, 6-game active window, usage prior weight 0.5 x 0.5 newcomer scale,
+catch-rate / yards shrinkage (25 targets, 20 receptions), the week calibration's iteration count and clips, kernel-smoothing bandwidth (Silverman,
+floors 1.0 yard / 0.25 count), FG range 55 yards, the 0.02 punt suppression inside the opponent 20, ridge strengths, minimum cell sizes (150) and
+shrinkage pseudo-count (60). None was tuned on the held-out player-level log score.
+
+## 1. The score-state response, MEASURED (nflverse pbp 2018-2025, regular season, regulation, 262k scrimmage plays)
+
+Expected pass rate = a logistic model of P(pass) on down, distance and field position ONLY; PROE = observed minus expected per (clock x score) cell;
+contrasts compare a trailing state with the matching leading state, game-clustered bootstrap (500 resamples of whole games).
+
+### Pass rate over expected (PROE) by clock state x score state (offence's lead)
+
+| clock \ score | <=-17 | -16..-9 | -8..-4 | -3..-1 | tied | +1..+3 | +4..+8 | +9..+16 | >=+17 |
+|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
+| Q1 | -0.8 | -3.4 | -2.7 | -3.0 | -3.4 | -4.4 | -2.8 | -1.4 | -13.8 |
+| Q2 >5m | +1.0 | -1.9 | -2.7 | -2.0 | -2.1 | -4.1 | -1.9 | -4.7 | -3.6 |
+| Q2 5-2m | +5.6 | +4.2 | +0.0 | -0.1 | +0.3 | -2.6 | -3.5 | -3.6 | -1.6 |
+| Q2 2-min | +26.2 | +23.6 | +19.9 | +19.1 | +18.8 | +17.7 | +18.2 | +17.5 | +15.4 |
+| Q3 | +5.4 | +0.5 | -2.0 | -3.6 | -3.6 | -4.4 | -4.4 | -5.1 | -9.0 |
+| Q4 >10m | +16.1 | +8.4 | +0.1 | -1.1 | -2.7 | -6.4 | -5.3 | -9.1 | -17.7 |
+| Q4 10-5m | +18.3 | +18.5 | +4.7 | -0.2 | -2.6 | -7.2 | -10.0 | -20.1 | -31.4 |
+| Q4 5-2m | +20.1 | +29.9 | +14.8 | +10.1 | -2.8 | -21.6 | -27.2 | -39.9 | -42.9 |
+| Q4 last 2m | +12.7 | +30.8 | +26.2 | +20.7 | +9.2 | -44.5 | -48.8 | -55.7 | -53.0 |
+
+(percentage points of pass rate above what down / distance / field position alone predict)
+
+### Relative pass-rate response, trailing vs leading (game-clustered bootstrap 95% CI)
+
+| contrast | n trail / lead | pass % trail / lead | raw relative | CI | vs-expected relative | CI |
+|---|---|---|---:|---|---:|---|
+| 2nd half, down 9+ vs up 9+ | 39,994 / 25,805 | 70.6 / 41.6 | +69.6% | [+66.0, +73.6] | +69.2% | [+65.6, +73.1] |
+| 2nd half, down 1-8 vs up 1-8 | 31,592 / 26,114 | 62.9 / 48.6 | +29.5% | [+27.2, +31.8] | +29.6% | [+27.5, +31.9] |
+| Q4, down 1-8 vs up 1-8 | 17,523 / 12,809 | 68.9 / 43.5 | +58.4% | [+54.5, +62.6] | +59.2% | [+55.4, +62.9] |
+| Q4 last 10 min, down 1-8 vs up 1-8 | 12,893 / 8,468 | 72.9 / 39.1 | +86.3% | [+80.1, +92.2] | +88.7% | [+82.9, +94.1] |
+| Q4, down 9+ vs up 9+ | 23,197 / 13,446 | 77.6 / 32.8 | +136.7% | [+129.8, +144.4] | +138.2% | [+131.1, +145.8] |
+| 1st half, down 1-8 vs up 1-8 | 37,524 / 27,170 | 58.9 / 58.3 | +1.0% | [-0.4, +2.5] | +0.2% | [-1.1, +1.6] |
+| 1st half, down 9+ vs up 9+ | 15,781 / 9,325 | 64.7 / 60.5 | +7.0% | [+4.5, +9.7] | +5.2% | [+3.0, +7.8] |
+| all plays, down 1-8 vs up 1-8 | 69,116 / 53,284 | 60.7 / 53.5 | +13.4% | [+12.1, +14.8] | +13.0% | [+11.7, +14.3] |
+
+### Efficiency by script class
+
+| script | plays | pass % | cmp % | yds/att | sack % | int % | ypc |
+|---|---:|---:|---:|---:|---:|---:|---:|
+| normal | 196,401 | 57.8 | 65.1 | 7.22 | 6.5 | 2.17 | 4.53 |
+| chasing (down 9+, 2nd half) | 39,994 | 70.6 | 63.7 | 6.84 | 7.5 | 2.93 | 4.71 |
+| milking (up 9+, 2nd half) | 25,805 | 41.6 | 65.6 | 7.40 | 6.4 | 1.87 | 4.38 |
+
+Team-game view (second half, mean lead <= -4 vs >= +4): pass rate 68.2% vs 44.7% (+52.5%); second-half attempts per team-game 22.1 vs 13.0 (1,802 / 1,387 team-games).
+
+Reading it:
+
+* The response is **almost entirely a second-half, clock-dependent effect**. First half, down 1-8 vs up 1-8: +1.0% (CI -0.4 to +2.5), i.e. none; down 9+ vs
+  up 9+: +7.0%. Second half: +29.5% / +69.6%. Q4: +58.4% / +136.7%. Last 10 minutes, one score: +86.3%. A trailing team in the last five minutes passes
+  ~30 points above what its down / distance / field position imply; a leading team runs ~40 points above.
+* The paper's "12-16%" is the level you get by averaging over all plays (down 1-8 vs up 1-8, all plays: **+13.4%**, CI +12.1 to +14.8). It is not a
+  constant: modelling it as a flat pass-rate multiplier would be wrong in both halves. The simulator therefore uses the fitted 81-cell state surface,
+  not a coefficient.
+* The two-minute drill adds ~+19 points of pass rate even when the game is tied (a clock effect, not a score effect).
+* Efficiency also moves with the script: a chasing team completes fewer (63.7% vs 65.1%), gains fewer yards per attempt (6.84 vs 7.22), is sacked more
+  (7.5% vs 6.5%) and throws more interceptions (2.93% vs 2.17%); a leading team runs less and gains slightly fewer yards per carry. The cell pools carry a
+  script class for exactly this reason.
+* Descriptive, not causal: teams that trail are on average the worse teams and the contrast is not adjusted for that.
+
+The simulator reproduces the response it was fitted on, out of sample (neutral league-average teams, fitted on seasons before each test season; share of
+plays that are passes):
+
+| per team-game | 2022 real / sim | 2023 real / sim | 2024 real / sim | 2025 real / sim |
+|---|---|---|---|---|
+| plays | 61.55 / 61.83 | 61.91 / 61.60 | 60.96 / 62.02 | 59.97 / 61.04 |
+| pass attempts | 32.92 / 33.35 | 33.39 / 32.91 | 32.47 / 33.09 | 31.72 / 32.42 |
+| completions | 21.22 / 21.69 | 21.62 / 21.36 | 21.26 / 21.48 | 20.49 / 21.07 |
+| pass yds | 232.23 / 243.80 | 235.31 / 239.83 | 232.03 / 239.17 | 223.31 / 234.67 |
+| pass TD | 1.38 / 1.53 | 1.38 / 1.49 | 1.48 / 1.46 | 1.48 / 1.42 |
+| interceptions | 0.76 / 0.77 | 0.79 / 0.75 | 0.71 / 0.76 | 0.69 / 0.74 |
+| sacks | 2.37 / 2.30 | 2.58 / 2.27 | 2.40 / 2.36 | 2.35 / 2.31 |
+| rush attempts | 26.26 / 26.19 | 25.94 / 26.43 | 26.09 / 26.58 | 25.90 / 26.31 |
+| rush yds | 121.38 / 119.31 | 113.12 / 121.06 | 119.61 / 121.04 | 117.05 / 119.80 |
+| rush TD | 0.89 / 0.81 | 0.86 / 0.83 | 0.93 / 0.82 | 0.93 / 0.83 |
+| drives | 10.81 / 10.64 | 11.01 / 10.60 | 10.65 / 10.69 | 10.42 / 10.50 |
+| points (regulation) | 21.75 / 21.31 | 21.65 / 21.23 | 22.77 / 20.96 | 22.85 / 20.73 |
+| pass share, normal | 0.57 / 0.57 | 0.58 / 0.57 | 0.57 / 0.57 | 0.57 / 0.57 |
+| pass share, chasing (down 9+, 2nd half) | 0.70 / 0.71 | 0.69 / 0.71 | 0.71 / 0.71 | 0.69 / 0.71 |
+| pass share, milking (up 9+, 2nd half) | 0.41 / 0.40 | 0.42 / 0.40 | 0.40 / 0.40 | 0.40 / 0.39 |
+
+(`pass share, *` rows: realised vs simulated pass share by script class, 2022-2025. The other rows are the neutral-league structural check: pass yards
+run 2-5% high, rush TDs ~10% low, and points per team-game track the league only to the extent it matches the training seasons -- 2024 and 2025 scored
+~9% more than 2018-2023 fitted, which is why the as-of league calibration exists.)
+
+## 2. Protocol
+
+* Rows: the 10 NFL prop stats of `engine_eval.HIER_STATS` on the serving engine's own eligible player-games (rotation-usage threshold), replayed by
+  `engine_eval.replay_hierarchical` for the serving EWM engine and the hierarchical engine (41,335 rows in 2022-2026 after the join; the simulator
+  scores 95-97% of the baselines' rows -- a row is skipped when the player is not in the simulator's as-of active set).
+* Walk-forward: for evaluated season S the engine is fitted on 2018..S-1 only; ratings / usage / active sets for a game use only games strictly before
+  (season, week). 2022-2025 full seasons plus 2026 weeks 1-8 (121 games). Held-out verdict seasons = 2024, 2025, 2026 (the hierarchical priors were
+  tuned on 2021-23, so 2022-23 flatter the hierarchical engine, not the simulator).
+* Metrics: per-stat paired log score of the 1-unit probability mass of the realised value (same floor 1e-4 for every engine; the simulator's mass is the
+  Silverman-kernel-smoothed histogram of its draws, reflected at zero), Brier of P(over proxy line) with the proxy line = L5 mean rounded to x.5 (NOT a
+  book line), MAE of the mean, per-season consistency, standard errors of paired differences. Adoption bar = the repo's: pooled z >= 2.81 (Bonferroni
+  over 10 stats), Brier z >= 1.645, better in every held-out season (3).
+* **Active-set honesty.** A game's skill players are those who appeared for the team in its last 6 games, are not on their latest team elsewhere, and
+  are not reported Out / Doubtful that week (injury report). The first version took everyone with a `player_stats` row in the game itself; that is a
+  LOOKAHEAD (a row exists only if a stat was recorded). Kept as a sensitivity (`--active oracle`, 2024): it flatters the simulator badly -- MAE of pass
+  yards 67.6 -> 58.2 (as-of: 65.2 -> 68.0), pass attempts 8.15 -> 6.85 (as-of: 7.77 -> 8.45) -- so no headline uses it.
+* Usage is availability-adjusted per team game: a healthy player who recorded nothing counts as a zero, an injured-Out week does not count, and a
+  role-holder (>= 4 targets or >= 8 carries per appearance) is credited at his per-appearance usage so a returning starter is not erased by the
+  games he missed.
+
+### Information and development discipline (read before trusting the verdict)
+
+* The closing spread / total are NOT used by the headline simulator (ratings only). A second variant anchors each offence so simulated points match the
+  closing-line implied team totals (`--anchor lines`; results below); the serving engine's env calibration also uses those lines for rec_yds / anytime TD.
+* **The held-out seasons were not untouched during development.** The simulator's first full run showed (a) team totals far below the market because the
+  league had drifted from the training seasons (-> the as-of league calibration), and (b) QB attempts split across backups because per-appearance usage
+  had a prior and no recency (-> availability-adjusted usage, QB exclusivity). Both were found from 2024 weeks 1-9 / 2026 output and from game-level
+  totals of 2022-2026. The fixes are structural, were not tuned on log score, and the 2022-23 numbers (not inspected player-level before the final run)
+  agree with 2024-26 in sign for every stat, but the 2024-26 verdict is not a clean confirmation. The final configuration was run once per season.
+* Nothing tuned or selected on the replayed seasons' player-stat distributions; the hyperparameters in the list above were fixed before the final run.
+
+## 3. Results: ratings-only simulator (headline)
+
+Rows scored by all three engines: 41,335 (2022-2026); held-out seasons for the verdict: [2024, 2025, 2026].
+
+Row coverage (a baseline row is skipped when the player is not in the simulator's as-of active set):
+
+| stat | baseline rows | also scored by the simulator | coverage |
+|---|---:|---:|---:|
+| anytime_td | 9,853 | 9,578 | 97.2% |
+| interceptions | 2,352 | 2,241 | 95.3% |
+| pass_attempts | 2,352 | 2,241 | 95.3% |
+| pass_completions | 2,352 | 2,241 | 95.3% |
+| pass_tds | 2,352 | 2,241 | 95.3% |
+| pass_yds | 2,352 | 2,241 | 95.3% |
+| rec_yds | 7,543 | 7,336 | 97.3% |
+| receptions | 7,543 | 7,336 | 97.3% |
+| rush_attempts | 3,022 | 2,940 | 97.3% |
+| rush_yds | 3,022 | 2,940 | 97.3% |
+
+#### Simulator minus SERVING EWM engine (held out; + log score is better)
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 1,252 | -0.3450 (0.0539) | -6.4 | +0.0250 (0.0073) | -3.4 | 7.771 -> 8.145 (+0.375, 0.197) | 0/3 | WORSE |
+| pass_completions | 1,252 | -0.3223 (0.0547) | -5.9 | +0.0199 (0.0072) | -2.8 | 5.346 -> 5.530 (+0.184, 0.127) | 0/3 | WORSE |
+| pass_yds | 1,252 | -0.0315 (0.0423) | -0.7 | +0.0085 (0.0067) | -1.3 | 65.253 -> 66.485 (+1.233, 1.370) | 1/3 | NO CLEAR GAIN |
+| pass_tds | 1,252 | -0.0435 (0.0270) | -1.6 | -0.0082 (0.0052) | +1.6 | 0.945 -> 0.918 (-0.027, 0.013) | 1/3 | NO CLEAR GAIN |
+| interceptions | 1,252 | +0.0052 (0.0225) | +0.2 | -0.0085 (0.0049) | +1.7 | 0.683 -> 0.656 (-0.027, 0.010) | 2/3 | NO CLEAR GAIN |
+| rush_attempts | 1,555 | -0.0751 (0.0249) | -3.0 | +0.0068 (0.0053) | -1.3 | 4.342 -> 4.405 (+0.063, 0.062) | 0/3 | WORSE |
+| rush_yds | 1,555 | +0.0478 (0.0157) | +3.0 | +0.0072 (0.0040) | -1.8 | 27.086 -> 28.188 (+1.102, 0.351) | 3/3 | NO CLEAR GAIN |
+| receptions | 3,948 | -0.0409 (0.0081) | -5.0 | +0.0047 (0.0020) | -2.4 | 1.782 -> 1.777 (-0.005, 0.011) | 0/3 | WORSE |
+| rec_yds | 3,948 | +0.1731 (0.0091) | +19.0 | -0.0033 (0.0020) | +1.6 | 25.242 -> 25.210 (-0.032, 0.143) | 3/3 | NO CLEAR GAIN |
+| anytime_td | 5,181 | +0.0177 (0.0045) | +3.9 | -0.0037 (0.0016) | +2.3 | 0.491 -> 0.500 (+0.009, 0.003) | 3/3 | ADOPT |
+
+#### Simulator minus HIERARCHICAL engine (held out)
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 1,252 | -0.2541 (0.0580) | -4.4 | +0.0250 (0.0073) | -3.4 | 7.760 -> 8.145 (+0.386, 0.199) | 0/3 | WORSE |
+| pass_completions | 1,252 | -0.2439 (0.0583) | -4.2 | +0.0153 (0.0070) | -2.2 | 5.355 -> 5.530 (+0.174, 0.128) | 0/3 | WORSE |
+| pass_yds | 1,252 | +0.0086 (0.0422) | +0.2 | +0.0050 (0.0067) | -0.7 | 65.483 -> 66.485 (+1.002, 1.373) | 2/3 | NO CLEAR GAIN |
+| pass_tds | 1,252 | -0.0714 (0.0271) | -2.6 | -0.0017 (0.0049) | +0.4 | 0.939 -> 0.918 (-0.021, 0.012) | 0/3 | NO CLEAR GAIN |
+| interceptions | 1,252 | -0.0083 (0.0238) | -0.3 | -0.0007 (0.0044) | +0.1 | 0.674 -> 0.656 (-0.018, 0.009) | 1/3 | NO CLEAR GAIN |
+| rush_attempts | 1,555 | -0.1151 (0.0234) | -4.9 | +0.0100 (0.0052) | -1.9 | 4.338 -> 4.405 (+0.067, 0.065) | 0/3 | WORSE |
+| rush_yds | 1,555 | -0.0245 (0.0159) | -1.5 | +0.0117 (0.0044) | -2.6 | 26.923 -> 28.188 (+1.265, 0.354) | 0/3 | NO CLEAR GAIN |
+| receptions | 3,948 | -0.0378 (0.0081) | -4.7 | +0.0030 (0.0020) | -1.5 | 1.789 -> 1.777 (-0.011, 0.011) | 0/3 | WORSE |
+| rec_yds | 3,948 | +0.0039 (0.0097) | +0.4 | -0.0015 (0.0016) | +0.9 | 25.476 -> 25.210 (-0.266, 0.136) | 1/3 | NO CLEAR GAIN |
+| anytime_td | 5,181 | +0.0183 (0.0044) | +4.1 | -0.0042 (0.0016) | +2.7 | 0.486 -> 0.500 (+0.014, 0.002) | 3/3 | ADOPT |
+
+#### Hierarchical minus serving (same rows, for scale)
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 1,252 | -0.0909 (0.0148) | -6.1 | +0.0001 (0.0020) | -0.0 | 7.771 -> 7.760 (-0.011, 0.039) | 0/3 | WORSE |
+| pass_completions | 1,252 | -0.0784 (0.0141) | -5.5 | +0.0046 (0.0021) | -2.2 | 5.346 -> 5.355 (+0.009, 0.028) | 0/3 | WORSE |
+| pass_yds | 1,252 | -0.0401 (0.0118) | -3.4 | +0.0035 (0.0024) | -1.5 | 65.253 -> 65.483 (+0.230, 0.364) | 0/3 | WORSE |
+| pass_tds | 1,252 | +0.0279 (0.0061) | +4.5 | -0.0064 (0.0020) | +3.3 | 0.945 -> 0.939 (-0.006, 0.006) | 3/3 | ADOPT |
+| interceptions | 1,252 | +0.0135 (0.0107) | +1.3 | -0.0078 (0.0021) | +3.7 | 0.683 -> 0.674 (-0.009, 0.004) | 2/3 | NO CLEAR GAIN |
+| rush_attempts | 1,555 | +0.0400 (0.0078) | +5.1 | -0.0032 (0.0019) | +1.7 | 4.342 -> 4.338 (-0.004, 0.025) | 3/3 | ADOPT |
+| rush_yds | 1,555 | +0.0722 (0.0139) | +5.2 | -0.0045 (0.0022) | +2.0 | 27.086 -> 26.923 (-0.163, 0.138) | 3/3 | ADOPT |
+| receptions | 3,948 | -0.0031 (0.0024) | -1.3 | +0.0017 (0.0008) | -2.0 | 1.782 -> 1.789 (+0.007, 0.005) | 0/3 | NO CLEAR GAIN |
+| rec_yds | 3,948 | +0.1692 (0.0115) | +14.7 | -0.0018 (0.0015) | +1.2 | 25.242 -> 25.476 (+0.234, 0.076) | 3/3 | NO CLEAR GAIN |
+| anytime_td | 5,181 | -0.0006 (0.0008) | -0.8 | +0.0005 (0.0003) | -1.5 | 0.491 -> 0.486 (-0.005, 0.001) | 1/3 | NO CLEAR GAIN |
+
+#### Simulator minus serving, ALL replayed seasons 2022-2026
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 2,241 | -0.3122 (0.0395) | -7.9 | +0.0201 (0.0053) | -3.8 | 7.564 -> 7.933 (+0.369, 0.140) | 0/5 | WORSE |
+| pass_completions | 2,241 | -0.3037 (0.0403) | -7.5 | +0.0163 (0.0052) | -3.1 | 5.258 -> 5.432 (+0.174, 0.089) | 0/5 | WORSE |
+| pass_yds | 2,241 | -0.0284 (0.0309) | -0.9 | +0.0035 (0.0048) | -0.7 | 64.413 -> 65.242 (+0.829, 0.981) | 2/5 | NO CLEAR GAIN |
+| pass_tds | 2,241 | -0.0417 (0.0183) | -2.3 | -0.0058 (0.0039) | +1.5 | 0.908 -> 0.892 (-0.016, 0.009) | 1/5 | NO CLEAR GAIN |
+| interceptions | 2,241 | +0.0028 (0.0163) | +0.2 | -0.0085 (0.0037) | +2.3 | 0.701 -> 0.676 (-0.025, 0.007) | 2/5 | NO CLEAR GAIN |
+| rush_attempts | 2,940 | -0.1256 (0.0204) | -6.2 | +0.0133 (0.0040) | -3.4 | 4.396 -> 4.474 (+0.078, 0.045) | 0/5 | WORSE |
+| rush_yds | 2,940 | +0.0417 (0.0119) | +3.5 | +0.0068 (0.0030) | -2.2 | 26.865 -> 27.938 (+1.073, 0.252) | 5/5 | NO CLEAR GAIN |
+| receptions | 7,336 | -0.0517 (0.0063) | -8.2 | +0.0063 (0.0015) | -4.2 | 1.795 -> 1.798 (+0.003, 0.008) | 0/5 | WORSE |
+| rec_yds | 7,336 | +0.1630 (0.0069) | +23.7 | -0.0018 (0.0015) | +1.1 | 25.355 -> 25.458 (+0.103, 0.103) | 5/5 | NO CLEAR GAIN |
+| anytime_td | 9,578 | +0.0204 (0.0033) | +6.2 | -0.0051 (0.0012) | +4.3 | 0.481 -> 0.489 (+0.009, 0.002) | 5/5 | ADOPT |
+
+#### Per-season log-score difference, simulator minus serving
+
+| stat | 2022 | 2023 | 2024 | 2025 | 2026 |
+|---|---:|---:|---:|---:|---:|
+| pass_attempts | -0.2875 | -0.2552 | -0.4340 | -0.2706 | -0.3091 |
+| pass_completions | -0.2972 | -0.2642 | -0.4010 | -0.2126 | -0.3886 |
+| pass_yds | -0.0694 | +0.0172 | -0.0558 | +0.0036 | -0.0546 |
+| pass_tds | -0.0120 | -0.0652 | -0.0987 | -0.0123 | +0.0123 |
+| interceptions | -0.0001 | -0.0005 | -0.0211 | +0.0170 | +0.0386 |
+| rush_attempts | -0.2309 | -0.1341 | -0.0982 | -0.0018 | -0.1853 |
+| rush_yds | +0.0221 | +0.0476 | +0.0103 | +0.0879 | +0.0445 |
+| receptions | -0.0790 | -0.0500 | -0.0387 | -0.0376 | -0.0538 |
+| rec_yds | +0.1512 | +0.1513 | +0.1892 | +0.1676 | +0.1488 |
+| anytime_td | +0.0256 | +0.0217 | +0.0157 | +0.0229 | +0.0102 |
+
+#### MAE and mean by engine (held-out seasons)
+
+| stat | n | MAE serving | MAE hierarchical | MAE simulator | mean y | mean serving | mean hier | mean sim |
+|---|---:|---:|---:|---:|---:|---:|---:|---:|
+| pass_attempts | 1,252 | 7.771 | 7.760 | 8.145 | 29.930 | 30.460 | 30.396 | 27.812 |
+| pass_completions | 1,252 | 5.346 | 5.355 | 5.530 | 19.484 | 19.771 | 19.767 | 18.016 |
+| pass_yds | 1,252 | 65.253 | 65.483 | 66.485 | 215.217 | 218.078 | 217.301 | 210.521 |
+| pass_tds | 1,252 | 0.945 | 0.939 | 0.918 | 1.428 | 1.405 | 1.481 | 1.384 |
+| interceptions | 1,252 | 0.683 | 0.674 | 0.656 | 0.633 | 0.643 | 0.636 | 0.612 |
+| rush_attempts | 1,555 | 4.342 | 4.338 | 4.405 | 13.027 | 13.417 | 13.501 | 12.710 |
+| rush_yds | 1,555 | 27.086 | 26.923 | 28.188 | 57.308 | 56.823 | 57.530 | 62.357 |
+| receptions | 3,948 | 1.782 | 1.789 | 1.777 | 3.979 | 3.957 | 3.967 | 3.749 |
+| rec_yds | 3,948 | 25.242 | 25.476 | 25.210 | 46.795 | 46.478 | 46.837 | 45.951 |
+| anytime_td | 5,181 | 0.491 | 0.486 | 0.500 | 0.397 | 0.387 | 0.366 | 0.389 |
+
+#### Dependence: simulated vs empirical
+
+| pair | simulated within-game corr (mean over games) | empirical corr of standardised residuals | n |
+|---|---:|---:|---:|
+| QB passing yds vs his top receiver's receiving yds | +0.461 | +0.457 | 1923 |
+| team pass attempts vs rush attempts | -0.314 | -0.365 | 2416 |
+| game total vs margin (home - away) | -0.000 | +0.011 | 1208 |
+
+#### Team totals and cover probabilities
+
+| quantity | simulator | closing line (context only) |
+|---|---:|---:|
+| MAE of game total | 10.61 | 10.24 |
+| MAE of home margin | 10.17 | 9.50 |
+| Brier of P(home covers) | 0.2559 | coin flip 0.2428 |
+| Brier of P(over) | 0.2614 | coin flip 0.2483 |
+| mean simulated total / actual / line | 44.48 | 44.92 / 44.17 |
+| mean within-game sd of simulated total / sd of actual total | 12.57 | 13.71 |
+| sd of standardised total residual (1.0 = calibrated spread) | 1.07 | |
+| sd of standardised margin residual | 0.96 | |
+
+(1208 games with both closing lines.)
+
+#### Scoreboard: |regulation margin| at the key numbers
+
+| |margin| | simulated | realised (regulation) | ratio | realised count / se |
+|---|---:|---:|---:|---|
+| 0 | 4.05% | 6.13% | 0.66 | 74 / 0.69pp |
+| 1 | 5.59% | 4.64% | 1.21 | 56 / 0.60pp |
+| 2 | 4.54% | 5.05% | 0.90 | 61 / 0.63pp |
+| 3 | 7.52% | 11.67% | 0.64 | 141 / 0.92pp |
+| 4 | 6.57% | 5.38% | 1.22 | 65 / 0.65pp |
+| 5 | 4.10% | 4.97% | 0.83 | 60 / 0.63pp |
+| 6 | 5.28% | 5.38% | 0.98 | 65 / 0.65pp |
+| 7 | 6.23% | 7.86% | 0.79 | 95 / 0.77pp |
+| 8 | 3.80% | 4.47% | 0.85 | 54 / 0.59pp |
+| 9 | 3.82% | 1.49% | 2.56 | 18 / 0.35pp |
+| 10 | 5.54% | 4.39% | 1.26 | 53 / 0.59pp |
+| 13 | 3.66% | 2.15% | 1.70 | 26 / 0.42pp |
+| 14 | 3.87% | 4.47% | 0.87 | 54 / 0.59pp |
+| 17 | 3.42% | 4.55% | 0.75 | 55 / 0.60pp |
+
+Key numbers (3, 7, 6, 10, 14) together: simulated 28.4% vs realised 33.8% of regulation margins (1208 games, 1208 simulated).
+Mean |margin|: simulated 10.89, realised 10.55.
+
+## 4. Results: simulator anchored to closing-line implied team totals
+
+The same simulator, but each offence's yards are scaled until its simulated mean points equal the closing-line implied team total (3 fixed-point
+iterations per game on pre-game numbers). It is a different, line-informed estimator; nothing is tuned on outcomes.
+
+Rows scored by all three engines: 41,335 (2022-2026); held-out seasons for the verdict: [2024, 2025, 2026].
+
+Row coverage (a baseline row is skipped when the player is not in the simulator's as-of active set):
+
+| stat | baseline rows | also scored by the simulator | coverage |
+|---|---:|---:|---:|
+| anytime_td | 9,853 | 9,578 | 97.2% |
+| interceptions | 2,352 | 2,241 | 95.3% |
+| pass_attempts | 2,352 | 2,241 | 95.3% |
+| pass_completions | 2,352 | 2,241 | 95.3% |
+| pass_tds | 2,352 | 2,241 | 95.3% |
+| pass_yds | 2,352 | 2,241 | 95.3% |
+| rec_yds | 7,543 | 7,336 | 97.3% |
+| receptions | 7,543 | 7,336 | 97.3% |
+| rush_attempts | 3,022 | 2,940 | 97.3% |
+| rush_yds | 3,022 | 2,940 | 97.3% |
+
+#### Simulator minus SERVING EWM engine (held out; + log score is better)
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 1,252 | -0.3446 (0.0540) | -6.4 | +0.0254 (0.0074) | -3.4 | 7.771 -> 8.154 (+0.383, 0.198) | 0/3 | WORSE |
+| pass_completions | 1,252 | -0.3321 (0.0549) | -6.1 | +0.0242 (0.0073) | -3.3 | 5.346 -> 5.564 (+0.218, 0.128) | 0/3 | WORSE |
+| pass_yds | 1,252 | -0.0164 (0.0420) | -0.4 | +0.0052 (0.0066) | -0.8 | 65.253 -> 65.638 (+0.385, 1.357) | 1/3 | NO CLEAR GAIN |
+| pass_tds | 1,252 | -0.0312 (0.0267) | -1.2 | -0.0124 (0.0051) | +2.4 | 0.945 -> 0.902 (-0.043, 0.013) | 2/3 | NO CLEAR GAIN |
+| interceptions | 1,252 | +0.0090 (0.0225) | +0.4 | -0.0096 (0.0049) | +2.0 | 0.683 -> 0.653 (-0.030, 0.010) | 2/3 | NO CLEAR GAIN |
+| rush_attempts | 1,555 | -0.0726 (0.0248) | -2.9 | +0.0055 (0.0052) | -1.1 | 4.342 -> 4.373 (+0.031, 0.060) | 1/3 | WORSE |
+| rush_yds | 1,555 | +0.0564 (0.0155) | +3.6 | +0.0039 (0.0039) | -1.0 | 27.086 -> 27.925 (+0.839, 0.355) | 3/3 | NO CLEAR GAIN |
+| receptions | 3,948 | -0.0439 (0.0082) | -5.3 | +0.0059 (0.0020) | -2.9 | 1.782 -> 1.783 (+0.001, 0.011) | 0/3 | WORSE |
+| rec_yds | 3,948 | +0.1736 (0.0091) | +19.1 | -0.0045 (0.0020) | +2.2 | 25.242 -> 25.094 (-0.148, 0.138) | 3/3 | ADOPT |
+| anytime_td | 5,181 | +0.0228 (0.0043) | +5.3 | -0.0062 (0.0016) | +3.9 | 0.491 -> 0.494 (+0.003, 0.003) | 3/3 | ADOPT |
+
+#### Simulator minus HIERARCHICAL engine (held out)
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 1,252 | -0.2537 (0.0578) | -4.4 | +0.0253 (0.0072) | -3.5 | 7.760 -> 8.154 (+0.394, 0.197) | 0/3 | WORSE |
+| pass_completions | 1,252 | -0.2536 (0.0582) | -4.4 | +0.0196 (0.0069) | -2.8 | 5.355 -> 5.564 (+0.209, 0.128) | 0/3 | WORSE |
+| pass_yds | 1,252 | +0.0237 (0.0420) | +0.6 | +0.0017 (0.0066) | -0.3 | 65.483 -> 65.638 (+0.155, 1.374) | 2/3 | NO CLEAR GAIN |
+| pass_tds | 1,252 | -0.0591 (0.0268) | -2.2 | -0.0060 (0.0048) | +1.2 | 0.939 -> 0.902 (-0.037, 0.011) | 1/3 | NO CLEAR GAIN |
+| interceptions | 1,252 | -0.0045 (0.0238) | -0.2 | -0.0017 (0.0043) | +0.4 | 0.674 -> 0.653 (-0.021, 0.008) | 1/3 | NO CLEAR GAIN |
+| rush_attempts | 1,555 | -0.1126 (0.0231) | -4.9 | +0.0087 (0.0049) | -1.8 | 4.338 -> 4.373 (+0.035, 0.061) | 0/3 | WORSE |
+| rush_yds | 1,555 | -0.0158 (0.0152) | -1.0 | +0.0084 (0.0043) | -2.0 | 26.923 -> 27.925 (+1.002, 0.340) | 0/3 | NO CLEAR GAIN |
+| receptions | 3,948 | -0.0407 (0.0080) | -5.1 | +0.0043 (0.0019) | -2.2 | 1.789 -> 1.783 (-0.005, 0.011) | 0/3 | WORSE |
+| rec_yds | 3,948 | +0.0043 (0.0097) | +0.4 | -0.0026 (0.0016) | +1.6 | 25.476 -> 25.094 (-0.382, 0.134) | 1/3 | NO CLEAR GAIN |
+| anytime_td | 5,181 | +0.0234 (0.0043) | +5.4 | -0.0067 (0.0016) | +4.3 | 0.486 -> 0.494 (+0.008, 0.002) | 3/3 | ADOPT |
+
+#### Hierarchical minus serving (same rows, for scale)
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 1,252 | -0.0909 (0.0148) | -6.1 | +0.0001 (0.0020) | -0.0 | 7.771 -> 7.760 (-0.011, 0.039) | 0/3 | WORSE |
+| pass_completions | 1,252 | -0.0784 (0.0141) | -5.5 | +0.0046 (0.0021) | -2.2 | 5.346 -> 5.355 (+0.009, 0.028) | 0/3 | WORSE |
+| pass_yds | 1,252 | -0.0401 (0.0118) | -3.4 | +0.0035 (0.0024) | -1.5 | 65.253 -> 65.483 (+0.230, 0.364) | 0/3 | WORSE |
+| pass_tds | 1,252 | +0.0279 (0.0061) | +4.5 | -0.0064 (0.0020) | +3.3 | 0.945 -> 0.939 (-0.006, 0.006) | 3/3 | ADOPT |
+| interceptions | 1,252 | +0.0135 (0.0107) | +1.3 | -0.0078 (0.0021) | +3.7 | 0.683 -> 0.674 (-0.009, 0.004) | 2/3 | NO CLEAR GAIN |
+| rush_attempts | 1,555 | +0.0400 (0.0078) | +5.1 | -0.0032 (0.0019) | +1.7 | 4.342 -> 4.338 (-0.004, 0.025) | 3/3 | ADOPT |
+| rush_yds | 1,555 | +0.0722 (0.0139) | +5.2 | -0.0045 (0.0022) | +2.0 | 27.086 -> 26.923 (-0.163, 0.138) | 3/3 | ADOPT |
+| receptions | 3,948 | -0.0031 (0.0024) | -1.3 | +0.0017 (0.0008) | -2.0 | 1.782 -> 1.789 (+0.007, 0.005) | 0/3 | NO CLEAR GAIN |
+| rec_yds | 3,948 | +0.1692 (0.0115) | +14.7 | -0.0018 (0.0015) | +1.2 | 25.242 -> 25.476 (+0.234, 0.076) | 3/3 | NO CLEAR GAIN |
+| anytime_td | 5,181 | -0.0006 (0.0008) | -0.8 | +0.0005 (0.0003) | -1.5 | 0.491 -> 0.486 (-0.005, 0.001) | 1/3 | NO CLEAR GAIN |
+
+#### Simulator minus serving, ALL replayed seasons 2022-2026
+
+| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |
+|---|---:|---:|---:|---:|---:|---|---|---|
+| pass_attempts | 2,241 | -0.3170 (0.0395) | -8.0 | +0.0214 (0.0054) | -4.0 | 7.564 -> 7.964 (+0.400, 0.142) | 0/5 | WORSE |
+| pass_completions | 2,241 | -0.3182 (0.0405) | -7.9 | +0.0212 (0.0053) | -4.0 | 5.258 -> 5.480 (+0.222, 0.091) | 0/5 | WORSE |
+| pass_yds | 2,241 | -0.0129 (0.0307) | -0.4 | -0.0005 (0.0047) | +0.1 | 64.413 -> 64.408 (-0.005, 0.972) | 2/5 | NO CLEAR GAIN |
+| pass_tds | 2,241 | -0.0268 (0.0180) | -1.5 | -0.0097 (0.0038) | +2.6 | 0.908 -> 0.875 (-0.032, 0.009) | 3/5 | NO CLEAR GAIN |
+| interceptions | 2,241 | +0.0055 (0.0163) | +0.3 | -0.0093 (0.0037) | +2.5 | 0.701 -> 0.673 (-0.028, 0.007) | 3/5 | NO CLEAR GAIN |
+| rush_attempts | 2,940 | -0.1191 (0.0201) | -5.9 | +0.0118 (0.0039) | -3.0 | 4.396 -> 4.447 (+0.052, 0.044) | 1/5 | WORSE |
+| rush_yds | 2,940 | +0.0471 (0.0117) | +4.0 | +0.0053 (0.0030) | -1.8 | 26.865 -> 27.795 (+0.930, 0.252) | 5/5 | NO CLEAR GAIN |
+| receptions | 7,336 | -0.0553 (0.0065) | -8.6 | +0.0075 (0.0015) | -4.9 | 1.795 -> 1.804 (+0.009, 0.008) | 0/5 | WORSE |
+| rec_yds | 7,336 | +0.1651 (0.0069) | +24.0 | -0.0032 (0.0015) | +2.1 | 25.355 -> 25.296 (-0.058, 0.100) | 5/5 | ADOPT |
+| anytime_td | 9,578 | +0.0251 (0.0032) | +7.8 | -0.0072 (0.0012) | +6.2 | 0.481 -> 0.483 (+0.002, 0.002) | 5/5 | ADOPT |
+
+#### Per-season log-score difference, simulator minus serving
+
+| stat | 2022 | 2023 | 2024 | 2025 | 2026 |
+|---|---:|---:|---:|---:|---:|
+| pass_attempts | -0.3026 | -0.2629 | -0.4291 | -0.2611 | -0.3393 |
+| pass_completions | -0.3232 | -0.2798 | -0.4113 | -0.2132 | -0.4177 |
+| pass_yds | -0.0520 | +0.0321 | -0.0478 | +0.0275 | -0.0431 |
+| pass_tds | +0.0041 | -0.0447 | -0.0916 | +0.0019 | +0.0319 |
+| interceptions | +0.0059 | -0.0032 | -0.0162 | +0.0191 | +0.0434 |
+| rush_attempts | -0.2319 | -0.1110 | -0.0979 | +0.0009 | -0.1782 |
+| rush_yds | +0.0067 | +0.0666 | +0.0271 | +0.0905 | +0.0478 |
+| receptions | -0.0841 | -0.0536 | -0.0433 | -0.0384 | -0.0578 |
+| rec_yds | +0.1522 | +0.1583 | +0.1894 | +0.1673 | +0.1516 |
+| anytime_td | +0.0290 | +0.0267 | +0.0184 | +0.0277 | +0.0216 |
+
+#### MAE and mean by engine (held-out seasons)
+
+| stat | n | MAE serving | MAE hierarchical | MAE simulator | mean y | mean serving | mean hier | mean sim |
+|---|---:|---:|---:|---:|---:|---:|---:|---:|
+| pass_attempts | 1,252 | 7.771 | 7.760 | 8.154 | 29.930 | 30.460 | 30.396 | 27.688 |
+| pass_completions | 1,252 | 5.346 | 5.355 | 5.564 | 19.484 | 19.771 | 19.767 | 17.932 |
+| pass_yds | 1,252 | 65.253 | 65.483 | 65.638 | 215.217 | 218.078 | 217.301 | 210.717 |
+| pass_tds | 1,252 | 0.945 | 0.939 | 0.902 | 1.428 | 1.405 | 1.481 | 1.401 |
+| interceptions | 1,252 | 0.683 | 0.674 | 0.653 | 0.633 | 0.643 | 0.636 | 0.610 |
+| rush_attempts | 1,555 | 4.342 | 4.338 | 4.373 | 13.027 | 13.417 | 13.501 | 12.727 |
+| rush_yds | 1,555 | 27.086 | 26.923 | 27.925 | 57.308 | 56.823 | 57.530 | 62.979 |
+| receptions | 3,948 | 1.782 | 1.789 | 1.783 | 3.979 | 3.957 | 3.967 | 3.742 |
+| rec_yds | 3,948 | 25.242 | 25.476 | 25.094 | 46.795 | 46.478 | 46.837 | 45.829 |
+| anytime_td | 5,181 | 0.491 | 0.486 | 0.494 | 0.397 | 0.387 | 0.366 | 0.393 |
+
+#### Dependence: simulated vs empirical
+
+| pair | simulated within-game corr (mean over games) | empirical corr of standardised residuals | n |
+|---|---:|---:|---:|
+| QB passing yds vs his top receiver's receiving yds | +0.463 | +0.448 | 1923 |
+| team pass attempts vs rush attempts | -0.298 | -0.368 | 2416 |
+| game total vs margin (home - away) | +0.024 | +0.015 | 1208 |
+
+#### Team totals and cover probabilities
+
+| quantity | simulator | closing line (context only) |
+|---|---:|---:|
+| MAE of game total | 10.24 | 10.24 |
+| MAE of home margin | 9.51 | 9.50 |
+| Brier of P(home covers) | 0.2423 | coin flip 0.2428 |
+| Brier of P(over) | 0.2486 | coin flip 0.2483 |
+| mean simulated total / actual / line | 44.18 | 44.92 / 44.17 |
+| mean within-game sd of simulated total / sd of actual total | 12.49 | 13.71 |
+| sd of standardised total residual (1.0 = calibrated spread) | 1.04 | |
+| sd of standardised margin residual | 0.91 | |
+
+(1208 games with both closing lines.)
+
+#### Scoreboard: |regulation margin| at the key numbers
+
+| |margin| | simulated | realised (regulation) | ratio | realised count / se |
+|---|---:|---:|---:|---|
+| 0 | 3.82% | 6.13% | 0.62 | 74 / 0.69pp |
+| 1 | 5.22% | 4.64% | 1.13 | 56 / 0.60pp |
+| 2 | 4.23% | 5.05% | 0.84 | 61 / 0.63pp |
+| 3 | 7.09% | 11.67% | 0.61 | 141 / 0.92pp |
+| 4 | 6.16% | 5.38% | 1.15 | 65 / 0.65pp |
+| 5 | 3.83% | 4.97% | 0.77 | 60 / 0.63pp |
+| 6 | 5.01% | 5.38% | 0.93 | 65 / 0.65pp |
+| 7 | 5.94% | 7.86% | 0.76 | 95 / 0.77pp |
+| 8 | 3.62% | 4.47% | 0.81 | 54 / 0.59pp |
+| 9 | 3.63% | 1.49% | 2.44 | 18 / 0.35pp |
+| 10 | 5.41% | 4.39% | 1.23 | 53 / 0.59pp |
+| 13 | 3.66% | 2.15% | 1.70 | 26 / 0.42pp |
+| 14 | 3.88% | 4.47% | 0.87 | 54 / 0.59pp |
+| 17 | 3.53% | 4.55% | 0.78 | 55 / 0.60pp |
+
+Key numbers (3, 7, 6, 10, 14) together: simulated 27.3% vs realised 33.8% of regulation margins (1208 games, 1208 simulated).
+Mean |margin|: simulated 11.67, realised 10.55.
+
+Things this anchoring does and does not change: game total / margin MAE and the cover Brier become the line's by construction; rec_yds additionally clears
+the Brier guard (z +2.2) so it also reads ADOPT against the serving engine; passing and rushing volume stats stay WORSE; anytime TD strengthens
+(+0.0228, z +5.3, Brier z +3.9). The scoreboard dispersion widens (mean |margin| 11.7 vs 10.55 realised) because the anchoring adds variance to the
+efficiency of each side.
+
+## 5. Leakage test
+
+* `python -m nfl.sim.evaluate leakage --season 2024 --week 9`: every outcome column of every play and every player-game from week 9 onward is permuted
+  (same-season weeks >= 9) and the three week-9 games are re-simulated with the same seeds: **draws, scores, ratings and usage weights bit-identical in
+  3/3 games**. Negative control (the same permutation one week earlier, so week 8 data change): draws changed in 3/3 games, so the test has power.
+  Output: `{"identical": [true, true, true], "control_changed": [true, true, true], "pass": true}`.
+* Offline pytest (`tests/test_nfl_sim.py`): the parameter fit is invariant to later seasons it is not given; as-of team ratings for a game do not move
+  when that game and everything after it is scrambled and DO move when earlier data are scrambled; the usage store only returns rows strictly before
+  the game; plus unit tests for the buckets, MLE routines, the Kaplan-Meier censoring correction, simulator invariants (completions <= attempts,
+  QB passing yards == receivers' receiving yards, pass TDs == receiving TDs), determinism, the QB-receiver dependence, the score-state response recovered
+  from a synthetic pbp with a built-in effect, and the scoring helpers.
+* Caveat: the leakage test certifies that nothing at or after the game enters the simulation; it cannot certify the active-set rule (the injury report
+  is pre-game, the recent-appearance list is history) is exactly what was knowable -- it is a documented approximation.
+
+## 6. What to conclude
+
+1. **Premise measured.** The score-state response is real and large late in games, ~zero early; flat "12-16%" is an average over a very non-uniform
+   effect. The simulator carries the measured surface and reproduces pass share by script class within about a point.
+2. **Joint structure works.** One simulated game gives team totals, the cover probability and every player prop from the same draws, with
+   QB-receiver dependence of +0.46 (empirical +0.46), pass-rush attempts -0.31 (empirical -0.37) and total-margin independence (0.00 vs +0.01).
+   `derive.joint_over` prices a same-game combination straight from the draws (same-game dependence was previously an assumption in this repo; this is
+   the first measured-by-construction version -- but still unvalidated against SGP prices).
+3. **It does not improve the volume stats.** Pass attempts / completions / rush attempts / receptions are significantly worse and pass yards / pass TDs
+   are not better. Mean volume is low (QB attempts 27.8 vs 29.9 realised, receptions 3.75 vs 3.98): the active-set share model spreads a fixed team
+   volume over the whole as-of roster and the simulated team volume is a ratings-based quantity, while the serving engine keys on the player's own trailing
+   volume, which already carries the coach's usage. The hierarchical engine had the same pattern (also WORSE on attempts / completions).
+4. **Distribution shape is not information.** The rec_yds log-score gain (+0.17) is shared one-for-one with the hierarchical engine (+0.169) and with
+   no MAE or Brier gain: both beat the serving engine's Normal on a zero-heavy, right-skewed quantity.
+5. **anytime TD is the one candidate.** The simulator's TD probability (usage x team scoring environment x goal-line mechanics) beats the serving
+   engine's `1 - exp(-mu)` and the hierarchical engine on log score and Brier in every season 2022-2026. Its mean is not more accurate (the MAE of a
+   probability against 0/1 is not a proper score). Before this would be served it needs the real-line check (BettingPros consensus, as for the
+   hierarchical allowlist) and a clean confirmation season; neither was run here.
+6. **Game-level it is not a pricing engine.** Ratings-only: game-total MAE 10.61 vs the closing line's 10.24, margin MAE 10.17 vs 9.50, cover Brier worse
+   than a coin flip (0.2559 vs 0.2428). **Key numbers are wrong**: |margin| = 3 is 7.5% simulated vs 11.7% realised (ratio 0.64), 0 is 4.1% vs 6.1%, 7 is
+   6.2% vs 7.9%; the five key numbers (3, 6, 7, 10, 14) together 28.4% vs 33.8%. The engine has no end-of-game strategy (a team down 2 kicking a tying
+   FG, kneels, two-point decisions late) and no coaching-driven tie-breaking behaviour, so a spread or total derived from it will misprice the numbers
+   that matter most. (|margin| = 9 and 13 are over-represented, 2.6x and 1.7x -- small realised counts, 18 and 26 games.)
+
+Recommendation: keep `nfl/sim` as research tooling, OFF. If it is revisited: (a) add late-game strategy and re-measure the key numbers before any
+spread / total use; (b) fix QB volume (an explicit starter / snap model) before any passing use; (c) run the BettingPros real-line comparison for
+anytime TD; (d) consider using only the simulator's TD-allocation prior inside the existing engines instead of replacing them.
+
+## 7. Not verified
+
+* Any price: no real-line (BettingPros) comparison, no CLV, no same-game-parlay price check; every result is accuracy only.
+* Overtime (the simulator plays 60 minutes; realised player stats include overtime), two-point strategy, kneels / spikes, penalties as plays, safeties,
+  weather, home-field effect, stadium / surface, player-specific red-zone roles beyond carry / target shares, in-game injuries, rookies and traded players
+  (no usage history -> positional priors / skipped when outside the as-of active set).
+* A 2026 confirmation beyond week 8 (121 games); the 2026 mirror lags the live season.
+* That the injury-report-based active set equals what a bettor could know pre-game in every case (late scratches are not in it).
+* Why exactly volume is low (the likely causes above were not isolated by ablation).
+* The simulator's compute cost in production: 2,000 draws of one game take ~1-2 s single-threaded; not benchmarked for a full slate.
+
+## Reproduce
+
+```bash
+# data: local copy of NFL/nflverse/{pbp,player_stats,schedules,injuries} (read-only from the bucket), MLB_BASE_DATA pointing at it
+PYTHONPATH=. python -m nfl.sim.script_state --seasons 2018-2025 --boot 500
+# baseline rows (serving + hierarchical engines), once
+python - <<'EOF'   # see nfl.props.engine_eval.replay_hierarchical; seasons 2022-2026, rows to base_rows.parquet
+EOF
+for s in 2022 2023 2024 2025 2026; do PYTHONPATH=. python -m nfl.sim.evaluate run --season $s --base base_rows.parquet --out sim_$s --draws 2000; done
+PYTHONPATH=. python -m nfl.sim.evaluate report --base base_rows.parquet --runs sim_2022 sim_2023 sim_2024 sim_2025 sim_2026 --heldout-from 2024
+PYTHONPATH=. python -m nfl.sim.evaluate league --seasons 2022 2023 2024 2025
+PYTHONPATH=. python -m nfl.sim.evaluate leakage --season 2024 --week 9
+```
```

#### nfl/props/engine_eval.py (+1/-0)

```diff
diff --git a/nfl/props/engine_eval.py b/nfl/props/engine_eval.py
index aa2d679..0494cd6 100644
--- a/nfl/props/engine_eval.py
+++ b/nfl/props/engine_eval.py
@@ -702,2 +702,3 @@ def replay_hierarchical(df: pd.DataFrame, test_seasons: Iterable[int], env_tbl:
                     rec = {"season": season, "week": int(week), "player": r["_name"], "stat": stat, "y": float(y),
+                           "player_id": r.get("player_id"), "game_id": r.get("game_id"), "team": team,
                            "line": line, "mu_base": mu_base, "mu_hier": hr.mean,
```

#### nfl/sim/__init__.py (+13/-0)

```diff
diff --git a/nfl/sim/__init__.py b/nfl/sim/__init__.py
new file mode 100644
index 0000000..16d0748
--- /dev/null
+++ b/nfl/sim/__init__.py
@@ -0,0 +1,13 @@
+"""Drive-level Markov-chain Monte Carlo NFL game simulator (research tooling, NOT wired into serving).
+
+Modules:
+  pbp_prep      nflverse play-by-play -> clean scrimmage-play / drive tables with the state buckets the engine uses
+  script_state  MEASURES how pass rate responds to score differential and time remaining (no assumed coefficient)
+  fit           walk-forward parameter estimation from pbp of seasons < the evaluated season (MLE / empirical)
+  ratings       as-of team rating deltas (pass, rush, sack, pace ...) and as-of player usage shares
+  engine        the vectorised simulator: one coherent joint game per draw
+  evaluate      walk-forward replay vs the serving EWM engine and the hierarchical engine (log score / MAE), the
+                correlation and scoreboard diagnostics, and the leakage test
+
+Every output is UNVALIDATED research output; see docs/analysis/nfl_drive_simulator_*.md for what the evidence supports.
+"""
```

#### nfl/sim/derive.py (+53/-0)

```diff
diff --git a/nfl/sim/derive.py b/nfl/sim/derive.py
new file mode 100644
index 0000000..4d195ba
--- /dev/null
+++ b/nfl/sim/derive.py
@@ -0,0 +1,53 @@
+"""Read every market off ONE simulated joint game (the point of the simulator).
+
+    R = nfl.sim.engine.simulate(params, (home_spec, away_spec), n=...)
+    team_markets(R, spread_line=-3.5, total_line=47.5)       # side 0 = home; nflverse convention: spread_line > 0 = home favoured
+    prop_prob(R, side=0, j=3, stat="rec_yds", line=64.5)     # P(over) from the SAME draws
+    joint_over(R, [(0, 0, "pass_yds", 249.5), (0, 3, "rec_yds", 64.5)])   # P(all legs over) -- a same-game parlay from the draws
+
+Because every stat of every player is accumulated from the same simulated plays, the joint probability of several legs of
+one game (QB passing yards with his receiver's yards, a team total with a player prop) is read directly from the draws; no
+correlation is assumed. Output is UNVALIDATED research output: see docs/analysis/nfl_drive_simulator_*.md.
+"""
+from __future__ import annotations
+
+import numpy as np
+
+from nfl.sim import engine as E
+
+_STAT_COLS = {"pass_attempts": (E.S_ATT,), "pass_completions": (E.S_CMP,), "pass_yds": (E.S_PYD,), "pass_tds": (E.S_PTD,),
+              "interceptions": (E.S_INT,), "rush_attempts": (E.S_CAR,), "rush_yds": (E.S_RYD,), "targets": (E.S_TGT,),
+              "receptions": (E.S_REC,), "rec_yds": (E.S_RECYD,), "anytime_td": (E.S_RTD, E.S_RECTD)}
+
+
+def draws(R: "E.SimResult", side: int, j: int, stat: str) -> np.ndarray:
+    cols = _STAT_COLS[stat]
+    return R.stats[:, side, j, list(cols)].astype(np.int32).sum(axis=1)
+
+
+def prop_prob(R: "E.SimResult", side: int, j: int, stat: str, line: float) -> float:
+    """P(over) for a line (a push on an integer line counts half); anytime_td is P(at least one rushing / receiving TD)."""
+    d = draws(R, side, j, stat)
+    if stat == "anytime_td":
+        return float((d >= 1).mean())
+    return float((d > line).mean() + 0.5 * (d == line).mean())
+
+
+def joint_over(R: "E.SimResult", legs: list) -> float:
+    """P(every leg goes over) for legs = [(side, j, stat, line), ...] read from the same simulated games."""
+    ok = np.ones(R.stats.shape[0], dtype=bool)
+    for side, j, stat, line in legs:
+        d = draws(R, side, j, stat)
+        ok &= (d >= 1) if stat == "anytime_td" else (d > line)
+    return float(ok.mean())
+
+
+def team_markets(R: "E.SimResult", spread_line: float, total_line: float) -> dict:
+    """Moneyline / spread cover / total / team totals of the home side (side 0) from the regulation score draws."""
+    home, away = R.pts[:, 0].astype(float), R.pts[:, 1].astype(float)
+    margin, total = home - away, home + away
+    return {"mean_home": float(home.mean()), "mean_away": float(away.mean()), "mean_total": float(total.mean()),
+            "mean_margin": float(margin.mean()), "p_home_win": float((margin > 0).mean() + 0.5 * (margin == 0).mean()),
+            "p_home_cover": float((margin > spread_line).mean() + 0.5 * (margin == spread_line).mean()),
+            "p_over": float((total > total_line).mean() + 0.5 * (total == total_line).mean()),
+            "p_tie_in_regulation": float((margin == 0).mean())}
```

#### nfl/sim/engine.py (+392/-0)

```diff
diff --git a/nfl/sim/engine.py b/nfl/sim/engine.py
new file mode 100644
index 0000000..6dab8f2
--- /dev/null
+++ b/nfl/sim/engine.py
@@ -0,0 +1,392 @@
+"""The vectorised drive / play simulator: N coherent joint games per call.
+
+State per simulated game: possession, yardline_100, down, yards-to-go, game clock, both scores. Each iteration of the loop
+advances EVERY unfinished game by one action:
+
+    drive start   down 1, yards-to-go min(10, yardline)
+    4th down      softmax over {go, field goal, punt} (fitted); field goals are logistic in kick distance
+    scrimmage     pass / run from the fitted call model, which depends on down, distance, field position AND the clock x score
+                  state -- this is where the score-state response enters; efficiency pools carry a script class too
+    pass          sack -> target (QB share, receiver share) -> interception / completion -> yards, all drawn per play, so one
+                  pass play moves the QB's attempts / yards / TDs AND his receiver's targets / yards / TDs together
+    rush          rusher by carry share, yards from the cell pool
+    clock         snap-to-snap seconds from the empirical pool for (outcome, hurry class); end-of-drive gaps by drive end
+    drive end     TD (+ extra point / two-point), FG, punt, turnover (+ defensive TD), downs, missed FG; next field position
+                  from empirical pools; halftime flips possession to the team that did not receive the opening kickoff
+
+Every stat of every player in the game is a function of the same simulated plays, so correlations (QB yards with receiver
+yards, team pass attempts with rush attempts, total with margin) are produced by the mechanics, not imposed. Regulation only
+(no overtime). Team strength enters through additive logit shifts (sack / interception / completion / pass rate) and
+multipliers (yards per completion, yards per carry, pace) supplied by `nfl.sim.ratings`; with neutral adjustments the
+simulator reproduces the league-average game it was fitted on (see `evaluate.league_check`).
+"""
+from __future__ import annotations
+
+from dataclasses import dataclass, field
+from typing import Optional
+
+import numpy as np
+
+from nfl.sim import fit as F
+from nfl.sim import pbp_prep as PP
+
+STATS = ("pass_attempts", "pass_completions", "pass_yds", "pass_tds", "interceptions", "rush_attempts", "rush_yds",
+         "targets", "receptions", "rec_yds", "rush_tds", "rec_tds")
+S_ATT, S_CMP, S_PYD, S_PTD, S_INT, S_CAR, S_RYD, S_TGT, S_REC, S_RECYD, S_RTD, S_RECTD = range(12)
+TS_PASSPL, TS_RUSHPL, TS_SACK, TS_DRIVES, TS_FIRSTD, TS_TD = range(6)
+TS_SCRIPT0 = 6          # 6 + 2 * script_class (+1 for rushes): pass / rush play counts per script class (normal, chasing, milking)
+N_TS = 12
+MAX_STEPS = 420
+FG_RANGE_YL = 55
+
+NEUTRAL_OFF = {"proe": 0.0, "sack": 0.0, "int": 0.0, "cmp": 0.0, "ypcmp": 1.0, "ypr": 1.0, "pace": 1.0}
+
+
+@dataclass
+class PlayerSpec:
+    pid: str
+    name: str
+    pos: str
+    att_w: float = 0.0          # relative pass-attempt weight (QBs)
+    tgt_w: float = 0.0          # relative target weight
+    car_w: float = 0.0          # relative carry weight
+    cr_shift: float = 0.0       # logit shift of completion probability when targeted
+    ypr_f: float = 1.0          # multiplier on yards of his completions
+    ypc_f: float = 1.0          # multiplier on yards of his carries
+
+
+@dataclass
+class TeamSpec:
+    name: str
+    off: dict = field(default_factory=lambda: dict(NEUTRAL_OFF))     # effect of THIS team's offence
+    deff: dict = field(default_factory=lambda: dict(NEUTRAL_OFF))    # effect of THIS team's defence on the opposing offence
+    players: list = field(default_factory=list)
+    eff: float = 1.0            # extra yards multiplier on this offence (environment anchoring); 1 = none
+
+
+@dataclass
+class SimResult:
+    stats: np.ndarray           # (N, 2, K, 12) int16
+    pts: np.ndarray             # (N, 2) final score (regulation)
+    team: np.ndarray            # (N, 2, 12) team counts
+    ends: np.ndarray            # (N, 2, 7) drive endings by type: TD, FG, punt, turnover, downs, missed FG, (unused)
+    teams: tuple
+    K: int
+
+    def stat(self, side: int, j: int, name: str) -> np.ndarray:
+        return self.stats[:, side, j, STATS.index(name)].astype(np.float64)
+
+
+def _logit(p):
+    p = np.clip(p, 1e-6, 1 - 1e-6)
+    return np.log(p / (1 - p))
+
+
+def _sigmoid(z):
+    return 1.0 / (1.0 + np.exp(-z))
+
+
+def call_logit(P: "F.SimParams", down, ytg, yl, tb, sb) -> np.ndarray:
+    nb = F.N_BASE_CALL
+    Xb = F.call_design(down, ytg, yl)
+    return Xb @ P.call_w[:nb] + P.call_w[nb + np.asarray(tb) * PP.N_SB + np.asarray(sb)]
+
+
+def _stack(teams: tuple, K: int, field_: str) -> np.ndarray:
+    a = np.zeros((2, K))
+    for t, tm in enumerate(teams):
+        for j, p in enumerate(tm.players):
+            a[t, j] = getattr(p, field_)
+    return a
+
+
+def _cum(w: np.ndarray, eps: float = 1e-12) -> np.ndarray:
+    """Row-normalised cumulative weights (rows with no weight put everything on slot 0)."""
+    w = np.asarray(w, dtype=float).copy()
+    z = w.sum(1)
+    w[z <= 0, 0] = 1.0
+    c = np.cumsum(w, 1)
+    c = c / c[:, -1:]
+    c[:, -1] = 1.0 + eps
+    return c
+
+
+def simulate(P: "F.SimParams", teams: tuple, n: int = 2000, seed: int = 0, home_first_kick: Optional[np.ndarray] = None,
+             pace_scale: Optional[float] = None) -> SimResult:
+    """Simulate `n` regulation games between teams[0] and teams[1]."""
+    rng = np.random.default_rng(seed)
+    K = max(1, max(len(t.players) for t in teams))
+    att_cum = _cum(_stack(teams, K, "att_w"))
+    tgt_cum = _cum(_stack(teams, K, "tgt_w"))
+    car_cum = _cum(_stack(teams, K, "car_w"))
+    cr_shift = _stack(teams, K, "cr_shift")
+    ypr_f = np.ones((2, K))
+    ypc_f = np.ones((2, K))
+    for t, tm in enumerate(teams):
+        for j, p in enumerate(tm.players):
+            ypr_f[t, j], ypc_f[t, j] = p.ypr_f, p.ypc_f
+    O = {k: np.array([teams[0].off[k], teams[1].off[k]]) for k in NEUTRAL_OFF}
+    D = {k: np.array([teams[0].deff[k], teams[1].deff[k]]) for k in NEUTRAL_OFF}
+    EFF = np.array([teams[0].eff, teams[1].eff])
+    pace = P.pace_scale if pace_scale is None else pace_scale
+
+    stats = np.zeros((n, 2, K, len(STATS)), dtype=np.int16)
+    team = np.zeros((n, 2, N_TS), dtype=np.int16)
+    ends = np.zeros((n, 2, 7), dtype=np.int16)
+    pts = np.zeros((n, 2), dtype=np.int16)
+    ar = np.arange(n)
+    off = rng.integers(0, 2, n) if home_first_kick is None else np.asarray(home_first_kick, dtype=int)
+    first_recv = off.copy()
+    gs = np.full(n, 3600.0)
+    down = np.ones(n, dtype=int)
+    ytg = np.full(n, 10.0)
+    yl = P.kick_pool.draw(np.zeros(n, dtype=np.int64), rng.random(n)).astype(float)
+    need_start = np.ones(n, dtype=bool)
+    done = np.zeros(n, dtype=bool)
+    tdx = P.td_extra
+    pf = P.fumb
+
+    def convert(m_idx, scorer, rngu):
+        """add the extra point / two-point result for a TD by `scorer` (0/1 array) to the games in m_idx."""
+        u1, u2 = rngu
+        two = u1 < tdx["p_two_attempt"]
+        good = np.where(two, u2 < tdx["p_two_good"], u2 < tdx["p_xp_good"])
+        pts[m_idx, scorer] += (6 + np.where(two, 2, 1) * good).astype(np.int16)
+
+    for _step in range(MAX_STEPS):
+        act = np.nonzero(~done)[0]
+        if len(act) == 0:
+            break
+        # ---- drive start --------------------------------------------------------------------------------------------
+        ns = act[need_start[act]]
+        if len(ns):
+            down[ns] = 1
+            ytg[ns] = np.minimum(10.0, yl[ns])
+            need_start[ns] = False
+            team[ns, off[ns], TS_DRIVES] += 1
+        o = off[act]
+        d = 1 - o
+        g = gs[act]
+        qtr = np.minimum(4, ((3600 - g) // 900).astype(int) + 1)
+        hsr = np.where(g > 1800, g - 1800, g)
+        sd = (pts[act, o] - pts[act, d]).astype(float)
+        tb = PP.time_bucket(qtr, g, hsr)
+        sb = PP.score_bucket(sd)
+        dn, yt, yd = down[act], ytg[act], yl[act]
+        # ---- 4th down decision ---------------------------------------------------------------------------------------
+        action = np.zeros(len(act), dtype=int)                       # 0 scrimmage, 1 field goal, 2 punt
+        i4 = np.nonzero(dn == 4)[0]
+        if len(i4):
+            Z = np.column_stack([np.zeros(len(i4)), F.fourth_design(yt[i4], yd[i4], sd[i4], tb[i4]) @ P.fourth_w.T])
+            Z -= Z.max(1, keepdims=True)
+            E = np.exp(Z)
+            E[yd[i4] > FG_RANGE_YL, 1] = 0.0                          # out of field goal range
+            E[yd[i4] <= 20, 2] *= 0.02                                # nobody punts from inside the opponent 20
+            pr = E / E.sum(1, keepdims=True)
+            u = rng.random(len(i4))
+            ch = (u[:, None] > np.cumsum(pr, 1)).sum(1)
+            action[i4] = np.minimum(ch, 2)
+        end = np.zeros(len(act), dtype=bool)                          # drive ends on this action
+        etype = np.full(len(act), -1)
+        pts_off = np.zeros(len(act), dtype=int)
+        pts_def = np.zeros(len(act), dtype=int)
+        new_yl = yd.copy()
+        new_dn = dn.copy()
+        new_yt = yt.copy()
+        kind = np.zeros(len(act), dtype=int)                          # clock kind: 0 run 1 complete 2 incomplete 3 sack
+        hurry = PP.hurry_class(tb, sb)
+        next_off_same = np.zeros(len(act), dtype=bool)                # defensive TD: the original offence gets the ball back
+        next_yl_override = np.full(len(act), np.nan)
+
+        # ---- field goals ---------------------------------------------------------------------------------------------
+        ifg = np.nonzero(action == 1)[0]
+        if len(ifg):
+            kd = yd[ifg] + 17.0
+            pmake = _sigmoid(F.fg_design(kd) @ P.fg_w)
+            made = rng.random(len(ifg)) < pmake
+            end[ifg] = True
+            etype[ifg] = np.where(made, 1, 5)
+            pts_off[ifg] = np.where(made, 3, 0)
+            next_yl_override[ifg[~made]] = np.minimum(100.0 - (yd[ifg[~made]] + 7.0), 80.0)
+        # ---- punts ---------------------------------------------------------------------------------------------------
+        ipu = np.nonzero(action == 2)[0]
+        if len(ipu):
+            end[ipu] = True
+            etype[ipu] = 2
+        # ---- scrimmage plays -----------------------------------------------------------------------------------------
+        isc = np.nonzero(action == 0)[0]
+        if len(isc):
+            os_, ds_ = o[isc], d[isc]
+            lg = call_logit(P, dn[isc], yt[isc], yd[isc], tb[isc], sb[isc]) + O["proe"][os_] + D["proe"][ds_]
+            ispass = rng.random(len(isc)) < _sigmoid(lg)
+            script = PP.script_class(tb[isc], sb[isc])
+            cell = F.play_cell(yd[isc], yt[isc], script)
+            yards = np.zeros(len(isc))
+            sims = act[isc]
+            # -- pass
+            ip = np.nonzero(ispass)[0]
+            if len(ip):
+                sp = isc[ip]
+                oo, dd, cc = os_[ip], ds_[ip], cell[ip]
+                sims_p = sims[ip]
+                team[sims_p, oo, TS_PASSPL] += 1
+                team[sims_p, oo, TS_SCRIPT0 + 2 * script[ip]] += 1
+                pp = P.pass_probs[cc]
+                p_sack = _sigmoid(_logit(pp[:, 0]) + O["sack"][oo] + D["sack"][dd])
+                is_sack = rng.random(len(ip)) < p_sack
+                # target / receiver
+                has_t = (rng.random(len(ip)) < P.p_target) & ~is_sack
+                rj = (rng.random(len(ip))[:, None] > tgt_cum[oo]).sum(1)
+                rj = np.minimum(rj, K - 1)
+                qj = np.minimum((rng.random(len(ip))[:, None] > att_cum[oo]).sum(1), K - 1)
+                p_int = _sigmoid(_logit(pp[:, 1]) + O["int"][oo] + D["int"][dd])
+                # the fitted cell frequency is per THROW (throwaways included); a targeted throw completes with P / p_target
+                p_cmp = _sigmoid(_logit(np.minimum(pp[:, 2] / P.p_target, 0.97)) + O["cmp"][oo] + D["cmp"][dd]
+                                 + np.where(has_t, cr_shift[oo, rj], 0.0))
+                p_cmp = np.where(has_t, np.minimum(p_cmp, 0.985 - p_int), 0.0)           # p_cmp above is P(complete | targeted)
+                u3 = rng.random(len(ip))
+                is_int = ~is_sack & (u3 < p_int)
+                is_cmp = ~is_sack & ~is_int & (u3 < p_int + p_cmp) & has_t
+                # yards
+                ycmp = P.cmp_pool.draw(cc, rng.random(len(ip)))
+                mult = O["ypcmp"][oo] * D["ypcmp"][dd] * EFF[oo] * np.where(has_t, ypr_f[oo, rj], 1.0)
+                ycmp = np.where(ycmp > 0, np.rint(ycmp * mult), ycmp)
+                ysack = P.sack_pool.draw(np.zeros(len(ip), dtype=np.int64), rng.random(len(ip)))
+                y = np.where(is_cmp, ycmp, np.where(is_sack, ysack, 0.0))
+                y = np.minimum(y, yd[isc][ip])
+                td = is_cmp & (y >= yd[isc][ip])
+                # fumbles (completions, sacks)
+                fum = ((is_cmp & (rng.random(len(ip)) < pf["cmp"])) | (is_sack & (rng.random(len(ip)) < pf["sack"]))) & ~td
+                # stats
+                att = ~is_sack
+                stats[sims_p[att], oo[att], qj[att], S_ATT] += 1
+                stats[sims_p[is_cmp], oo[is_cmp], qj[is_cmp], S_CMP] += 1
+                stats[sims_p[is_cmp], oo[is_cmp], qj[is_cmp], S_PYD] += y[is_cmp].astype(np.int16)
+                stats[sims_p[is_int], oo[is_int], qj[is_int], S_INT] += 1
+                stats[sims_p[td], oo[td], qj[td], S_PTD] += 1
+                tg = has_t & ~is_sack
+                stats[sims_p[tg], oo[tg], rj[tg], S_TGT] += 1
+                stats[sims_p[is_cmp], oo[is_cmp], rj[is_cmp], S_REC] += 1
+                stats[sims_p[is_cmp], oo[is_cmp], rj[is_cmp], S_RECYD] += y[is_cmp].astype(np.int16)
+                stats[sims_p[td], oo[td], rj[td], S_RECTD] += 1
+                team[sims_p[is_sack], oo[is_sack], TS_SACK] += 1
+                kind[sp] = np.where(is_sack, 3, np.where(is_cmp, 1, 2))
+                yards[ip] = y
+                # drive-ending outcomes of the pass play
+                pick6 = is_int & (rng.random(len(ip)) < pf["pick6"])
+                lost = is_int | fum
+                fum_td = fum & (rng.random(len(ip)) < pf["fumb_td"])
+                dtd = pick6 | fum_td
+                end[sp] = td | lost
+                etype[sp] = np.where(td, 0, np.where(lost, 3, -1))
+                pts_off[sp] = np.where(td, 6, 0)
+                pts_def[sp] = np.where(dtd, 6, 0)
+                next_off_same[sp] = dtd
+            # -- rush
+            ir = np.nonzero(~ispass)[0]
+            if len(ir):
+                sr = isc[ir]
+                oo, dd, cc = os_[ir], ds_[ir], cell[ir]
+                sims_r = sims[ir]
+                team[sims_r, oo, TS_RUSHPL] += 1
+                team[sims_r, oo, TS_SCRIPT0 + 1 + 2 * script[ir]] += 1
+                cj = np.minimum((rng.random(len(ir))[:, None] > car_cum[oo]).sum(1), K - 1)
+                yr = P.rush_pool.draw(cc, rng.random(len(ir)))
+                mult = O["ypr"][oo] * D["ypr"][dd] * EFF[oo] * ypc_f[oo, cj]
+                yr = np.where(yr > 0, np.rint(yr * mult), yr)
+                yr = np.minimum(yr, yd[isc][ir])
+                td = yr >= yd[isc][ir]
+                fum = (rng.random(len(ir)) < pf["rush"]) & ~td
+                fum_td = fum & (rng.random(len(ir)) < pf["fumb_td"])
+                stats[sims_r, oo, cj, S_CAR] += 1
+                stats[sims_r, oo, cj, S_RYD] += yr.astype(np.int16)
+                stats[sims_r[td], oo[td], cj[td], S_RTD] += 1
+                kind[sr] = 0
+                yards[ir] = yr
+                end[sr] = td | fum
+                etype[sr] = np.where(td, 0, np.where(fum, 3, -1))
+                pts_off[sr] = np.where(td, 6, 0)
+                pts_def[sr] = np.where(fum_td, 6, 0)
+                next_off_same[sr] = fum_td
+            # -- downs and field position for plays that did not end the drive
+            cont = isc[~end[isc]]
+            yy = yards[~end[isc]]
+            nyl = yd[cont] - yy
+            nyl = np.minimum(nyl, 99.0)
+            first = yy >= yt[cont]
+            ndn = np.where(first, 1, dn[cont] + 1)
+            nyt = np.where(first, np.minimum(10.0, nyl), yt[cont] - yy)
+            team[act[cont[first]], o[cont[first]], TS_FIRSTD] += 1
+            lost_downs = ndn >= 5
+            new_yl[cont] = nyl
+            new_dn[cont] = ndn
+            new_yt[cont] = nyt
+            ld = cont[lost_downs]
+            end[ld] = True
+            etype[ld] = 4
+            # spot of a turnover on downs / fumble / interception for the next-start formula
+            moved = isc[end[isc] & (etype[isc] == 3)]
+            new_yl[moved] = np.minimum(np.maximum(yd[moved] - yards[np.searchsorted(isc, moved)], 1.0), 99.0)
+        # ---- score the drive end and decide the next possession ----------------------------------------------------------
+        sims_a = act
+        # touchdowns by the offence: extra point / two-point
+        itd = np.nonzero(end & (etype == 0))[0]
+        if len(itd):
+            convert(sims_a[itd], o[itd], (rng.random(len(itd)), rng.random(len(itd))))
+            team[sims_a[itd], o[itd], TS_TD] += 1
+        ife = np.nonzero(end & (etype == 1))[0]
+        if len(ife):
+            pts[sims_a[ife], o[ife]] += 3
+        idt = np.nonzero(end & (pts_def > 0))[0]
+        if len(idt):
+            convert(sims_a[idt], d[idt], (rng.random(len(idt)), rng.random(len(idt))))
+        # next possession
+        n_off = np.where(next_off_same, o, d)
+        start_cell = np.zeros(len(act), dtype=np.int64)
+        gi = np.nonzero(end)[0]
+        if len(gi):
+            et = etype[gi]
+            ends[act[gi], o[gi], et] += 1
+            nyl_e = np.full(len(gi), np.nan)
+            kick = np.isin(et, (0, 1, 6)) | next_off_same[gi]
+            nyl_e[kick] = P.kick_pool.draw(np.zeros(int(kick.sum()), dtype=np.int64), rng.random(int(kick.sum())))
+            sp_ = ~kick & np.isin(et, (2, 3))
+            cellp = (et[sp_] - 2) * 10 + PP.yl_bucket10(yd[gi][sp_])
+            nyl_e[sp_] = P.start_pool.draw(cellp.astype(np.int64), rng.random(int(sp_.sum())))
+            dn_ = ~kick & (et == 4)
+            nyl_e[dn_] = np.clip(100.0 - new_yl[gi][dn_], 1.0, 99.0)
+            mf = ~kick & (et == 5)
+            nyl_e[mf] = np.clip(next_yl_override[gi][mf], 1.0, 99.0)
+            nyl_e = np.where(np.isnan(nyl_e), 75.0, nyl_e)
+            off[act[gi]] = n_off[gi]
+            yl[act[gi]] = np.clip(nyl_e, 1.0, 99.0)
+            need_start[act[gi]] = True
+        keep = np.nonzero(~end)[0]
+        down[act[keep]] = new_dn[keep]
+        ytg[act[keep]] = new_yt[keep]
+        yl[act[keep]] = new_yl[keep]
+        # ---- clock ---------------------------------------------------------------------------------------------------
+        el = np.zeros(len(act))
+        ik = np.nonzero(~end & (action == 0))[0]
+        if len(ik):
+            cellc = (kind[ik] * 3 + hurry[ik]).astype(np.int64)
+            el[ik] = P.el_pool.draw(cellc, rng.random(len(ik))) * O["pace"][o[ik]] * D["pace"][d[ik]]
+        if len(gi):
+            cellg = (np.clip(etype[gi], 0, 6) * 3 + hurry[gi]).astype(np.int64)
+            el[gi] = P.gap_pool.draw(cellg, rng.random(len(gi))) * O["pace"][o[gi]] * D["pace"][d[gi]]
+        el = np.maximum(el * pace, 0.0)
+        g_new = g - el
+        crossed = (g > 1800) & (g_new <= 1800)
+        over = g_new <= 0
+        gs[act] = np.where(crossed, 1800.0, np.where(over, 0.0, g_new))
+        done[act[over]] = True
+        # halftime: the team that did not receive the opening kick gets the ball; the half-ending drive is over
+        ch = np.nonzero(crossed & ~over)[0]
+        if len(ch):
+            s = act[ch]
+            off[s] = 1 - first_recv[s]
+            yl[s] = P.kick_pool.draw(np.zeros(len(s), dtype=np.int64), rng.random(len(s)))
+            need_start[s] = True
+    done[:] = True
+    pts_f = pts.copy()
+    return SimResult(stats=stats, pts=pts_f, team=team, ends=ends, teams=teams, K=K)
```

#### nfl/sim/evaluate.py (+702/-0)

```diff
diff --git a/nfl/sim/evaluate.py b/nfl/sim/evaluate.py
new file mode 100644
index 0000000..ea0c855
--- /dev/null
+++ b/nfl/sim/evaluate.py
@@ -0,0 +1,702 @@
+"""Walk-forward evaluation of the drive simulator against the serving EWM engine and the hierarchical engine.
+
+    # 1. replay rows of the two existing engines (once; cached) -- nfl.props.engine_eval.replay_hierarchical
+    # 2. the simulator, one process per season (parameters fitted on pbp of seasons < that season only):
+    python -m nfl.sim.evaluate run --season 2024 --base base_rows.parquet --out sim_2024 [--draws 2000] [--weeks 1-4]
+    # 3. combine seasons into the report
+    python -m nfl.sim.evaluate report --base base_rows.parquet --runs sim_2022 sim_2023 ... --out report.md
+
+Protocol (the repo's engine_eval protocol): per-stat paired log score of the 1-unit probability mass of the realised value
+(identical floor for every engine), MAE of the mean, Brier of P(over proxy line) where the proxy line is the L5 mean rounded to
+x.5 (NOT a book line), standard errors of the paired differences, and the adoption bar of
+docs/solutions/conventions/nfl-hierarchical-engine-adoption.md (pooled z >= 2.81 on log score, Brier z >= 1.645, better in >= 4 of 5
+seasons). ACCURACY evidence only: no price is involved anywhere.
+
+The simulator's distribution of a stat is the kernel-smoothed histogram of its simulated draws (Silverman bandwidth, reflected at
+zero for non-negative stats); anytime TD is the fraction of draws with a rushing or receiving TD.
+
+Information used for game g of week w: pbp / player logs of games strictly before (season, week); the closing spread / total are
+NOT used (a ratings-only simulator); the ACTIVE skill-player list of g (who has a player_stats row) -- the same pre-game
+inactive-list information the baselines' row set already conditions on. Nothing of g's outcome enters its simulation.
+"""
+from __future__ import annotations
+
+import argparse
+import json
+import math
+import sys
+import zlib
+from typing import Optional
+
+import numpy as np
+import pandas as pd
+from scipy.stats import norm
+
+from nfl.props import env_adjust as EA
+from nfl.props import engine_eval as EE
+from nfl.sim import engine as E
+from nfl.sim import fit as F
+from nfl.sim import pbp_prep as PP
+from nfl.sim import ratings as RT
+
+FIRST_TRAIN_SEASON = 2018
+MASS_FLOOR = EE.MASS_FLOOR
+MU_FLOOR = EE.MU_FLOOR
+SIM_STAT = {"pass_attempts": E.S_ATT, "pass_completions": E.S_CMP, "pass_yds": E.S_PYD, "pass_tds": E.S_PTD,
+            "interceptions": E.S_INT, "rush_attempts": E.S_CAR, "rush_yds": E.S_RYD, "receptions": E.S_REC, "rec_yds": E.S_RECYD}
+YARD_STATS = ("pass_yds", "rush_yds", "rec_yds")
+
+
+# -- distribution of one stat from its simulated draws ------------------------------------------------------------------
+class DrawDist:
+    """Kernel-smoothed distribution of an integer-valued stat from Monte Carlo draws."""
+
+    def __init__(self, draws: np.ndarray, stat: str):
+        d = np.asarray(draws, dtype=float)
+        self.n = len(d)
+        self.stat = stat
+        self.mean = float(d.mean())
+        self.anytime = stat == "anytime_td"
+        if self.anytime:
+            self.p1 = float((d > 0).mean())
+            return
+        self.nonneg = stat != "rush_yds"
+        sd = float(d.std())
+        q75, q25 = np.percentile(d, [75, 25])
+        spread = min(sd, (q75 - q25) / 1.34) if q75 > q25 else sd
+        floor = 1.0 if stat in YARD_STATS else 0.25
+        self.h = max(0.9 * spread * self.n ** -0.2, floor)
+        v, c = np.unique(d, return_counts=True)
+        if self.nonneg:
+            v = np.concatenate([v, -1.0 - v])
+            c = np.concatenate([c, c])
+        self.v, self.c = v, c.astype(float) / self.n
+
+    def mass(self, y: float) -> float:
+        if self.anytime:
+            p = min(max(self.p1, 1.0 - math.exp(-MU_FLOOR)), 1.0 - 1e-9)
+            return p if y >= 1 else 1.0 - p
+        m = float(np.sum(self.c * (norm.cdf((y + 0.5 - self.v) / self.h) - norm.cdf((y - 0.5 - self.v) / self.h))))
+        return max(m, MASS_FLOOR)
+
+    def sf(self, line: float) -> float:
+        """P(Y > line) for an integer-valued Y (same convention as the baseline: 1 - cdf(floor(line)))."""
+        if self.anytime:
+            return self.p1
+        x = math.floor(line)
+        return float(np.sum(self.c * (1.0 - norm.cdf((x + 0.5 - self.v) / self.h))))
+
+
+# -- context for one evaluated season -----------------------------------------------------------------------------------
+class Context:
+    RECENT_GAMES = 6
+    OUT_STATUS = ("Out", "Doubtful")
+
+    def __init__(self, season: int, logs: pd.DataFrame, sched: pd.DataFrame, calibrate: bool = True, quiet: bool = False,
+                 active_mode: str = "asof", injuries: Optional[pd.DataFrame] = None, pbp_loader=None):
+        """active_mode 'asof' (default, no lookahead): a team's active skill players are those who appeared for it in its last
+        RECENT_GAMES games, not on their latest team elsewhere, and not reported Out / Doubtful for the game's week.
+        'oracle': everyone with a player_stats row in the game itself (uses who produced a stat: a LOOKAHEAD, kept only as a
+        sensitivity to show how much it would flatter the simulator)."""
+        self.season = season
+        self.active_mode = active_mode
+        loader = pbp_loader or PP.load_pbp
+        train = PP.prep(loader(range(FIRST_TRAIN_SEASON, season)))
+        self.P = F.fit_params(train, seasons=tuple(range(FIRST_TRAIN_SEASON, season)))
+        allp = PP.prep(loader(range(FIRST_TRAIN_SEASON, season + 1)))
+        self.ratings = RT.build_ratings(allp.plays, self.P, k_seasons=list(range(FIRST_TRAIN_SEASON, season)))
+        if calibrate:
+            self.P.pace_scale = calibrate_pace(self.P, train.plays[train.plays["season"] == season - 1])
+        self.targets = RT.league_targets(allp.plays, allp.games)
+        self._cal = {}
+        self.store = RT.UsageStore(logs, prior_before=season * 100)
+        logs = logs.copy()
+        logs["_team"] = logs["team"].map(EA.canon)
+        self.logs = logs[logs["position"].isin(RT.SKILL)]
+        self.by_game = {k: g for k, g in self.logs.groupby(["game_id", "_team"], sort=False)}
+        self.team_games = {tm: sorted(set(zip(g["_sort"], g["game_id"]))) for tm, g in self.logs.groupby("_team")}
+        self.last_team = {pid: (g["_sort"].to_numpy(), g["_team"].to_numpy()) for pid, g in
+                          self.logs.sort_values("_sort", kind="stable").groupby("player_id")}
+        self.out = set()
+        if injuries is not None and len(injuries):
+            inj = injuries[injuries["report_status"].isin(self.OUT_STATUS)]
+            self.out = set(zip(inj["season"].astype(int), inj["week"].astype(int), inj["team"].map(EA.canon), inj["gsis_id"]))
+        self.out_by_tw = {}
+        for (sn, wk, tm, pid) in self.out:
+            self.out_by_tw.setdefault((sn, wk, tm), set()).add(pid)
+        s = sched[(sched["season"] == season) & (sched["game_type"] == "REG")].copy()
+        s["home"] = s["home_team"].map(EA.canon)
+        s["away"] = s["away_team"].map(EA.canon)
+        self.games = s.sort_values(["week", "game_id"]).reset_index(drop=True)
+        self.truth = allp.games[allp.games["season"] == season].set_index("game_id")
+        if not quiet:
+            print(f"season {season}: params from {FIRST_TRAIN_SEASON}-{season - 1} ({self.P.n_plays} plays), pace_scale "
+                  f"{self.P.pace_scale:.3f}, k_off {{ {', '.join(f'{k}:{v:.0f}' for k, v in self.ratings.k_off.items())} }}")
+
+    USAGE_GAMES = 10
+
+    def week_calibration(self, week: int) -> tuple:
+        """(yards multiplier, clock multiplier) that make a league-average matchup reproduce the points and plays per team-game
+        of the league AS OF this week (results already played; decayed like the team states). Tracks a league that scores more
+        or runs faster than the training seasons. Four fixed-point iterations of an average-team simulation."""
+        key = int(week)
+        if key in self._cal:
+            return self._cal[key]
+        tgt = self.targets.get((self.season, key))
+        eff, pace = 1.0, self.P.pace_scale
+        if tgt is not None:
+            off = self.ratings.league_adjust(self.season, key)
+            for _ in range(4):
+                a, b = neutral_team("A"), neutral_team("B")
+                for tm in (a, b):
+                    tm.off, tm.eff = dict(off), eff
+                R = E.simulate(self.P, (a, b), n=1500, seed=17, pace_scale=pace)
+                pts = float(R.pts.astype(float).mean())
+                plays = float(R.team[:, :, E.TS_PASSPL].astype(float).mean() + R.team[:, :, E.TS_RUSHPL].astype(float).mean())
+                eff = float(min(max(eff * (tgt[0] / pts) ** 0.5, 0.8), 1.3))
+                pace = float(min(max(pace * plays / tgt[1], 0.85), 1.2))
+        self._cal[key] = (eff, pace)
+        return self._cal[key]
+
+    def window(self, team: str, t: int, g) -> list:
+        """The team's last USAGE_GAMES games before `t`, most recent first, with the players reported Out / Doubtful that week."""
+        tg = [(srt, gid) for srt, gid in self.team_games.get(team, []) if srt < t][-self.USAGE_GAMES:][::-1]
+        return [(srt, self.out_by_tw.get((int(srt) // 100, int(srt) % 100, team), frozenset())) for srt, _ in tg]
+
+    def active_rows(self, g, team: str, t: int) -> Optional[pd.DataFrame]:
+        if self.active_mode == "oracle":
+            return self.by_game.get((g.game_id, team))
+        tg = [gid for srt, gid in self.team_games.get(team, []) if srt < t][-self.RECENT_GAMES:]
+        if not tg:
+            return None
+        frames = [self.by_game[(gid, team)] for gid in tg if (gid, team) in self.by_game]
+        if not frames:
+            return None
+        rec = pd.concat(frames).sort_values("_sort", kind="stable").drop_duplicates("player_id", keep="last")
+        mask = []
+        for r in rec.itertuples(index=False):
+            ok = (int(g.season), int(g.week), team, r.player_id) not in self.out
+            if ok:
+                srt, tms = self.last_team[r.player_id]
+                i = int(np.searchsorted(srt, t, side="left")) - 1
+                ok = i >= 0 and tms[i] == team
+            mask.append(ok)
+        return rec[np.array(mask, dtype=bool)]
+
+    def specs(self, g) -> Optional[tuple]:
+        t = int(g.season) * 100 + int(g.week)
+        out = []
+        for team, opp in ((g.home, g.away), (g.away, g.home)):
+            rows = self.active_rows(g, team, t)
+            if rows is None or not len(rows):
+                return None
+            off, deff = self.ratings.adjustments(g.game_id, team, int(g.season), int(g.week))
+            players = RT.build_players(rows, self.store, t, window=self.window(team, t, g))
+            if not players:
+                return None
+            out.append(E.TeamSpec(team, off=off, deff=deff, players=players, eff=self.week_calibration(int(g.week))[0]))
+        return tuple(out)
+
+
+def neutral_team(name: str) -> "E.TeamSpec":
+    pl = [E.PlayerSpec("qb", "QB", "QB", att_w=1.0, car_w=0.06),
+          E.PlayerSpec("rb1", "RB1", "RB", car_w=0.55, tgt_w=0.10), E.PlayerSpec("rb2", "RB2", "RB", car_w=0.25, tgt_w=0.04),
+          E.PlayerSpec("wr1", "WR1", "WR", tgt_w=0.26, car_w=0.01), E.PlayerSpec("wr2", "WR2", "WR", tgt_w=0.20),
+          E.PlayerSpec("wr3", "WR3", "WR", tgt_w=0.15), E.PlayerSpec("te1", "TE1", "TE", tgt_w=0.18),
+          E.PlayerSpec("te2", "TE2", "TE", tgt_w=0.07)]
+    return E.TeamSpec(name, players=pl)
+
+
+def calibrate_pace(P: "F.SimParams", last_season_plays: pd.DataFrame, n: int = 3000) -> float:
+    """One-step global clock multiplier: simulated plays per team-game over the plays per team-game of the last TRAINING
+    season (a ratio > 1 means the simulated game runs too many plays and its clock must be slowed)."""
+    games = last_season_plays["game_id"].nunique()
+    emp = len(last_season_plays) / max(2 * games, 1)
+    R = E.simulate(P, (neutral_team("A"), neutral_team("B")), n=n, seed=11)
+    sim = float(R.team[:, :, E.TS_PASSPL].astype(float).mean() + R.team[:, :, E.TS_RUSHPL].astype(float).mean())
+    return float(min(max(sim / emp, 0.9), 1.15))
+
+
+def game_seed(game_id: str, base: int = 0) -> int:
+    return (zlib.crc32(game_id.encode()) ^ (base * 2654435761)) & 0x7FFFFFFF
+
+
+# -- one season ---------------------------------------------------------------------------------------------------------
+def _load_injuries(season: int) -> Optional[pd.DataFrame]:
+    try:
+        from nfl.data.read import load
+        return load("injuries", seasons=[season - 1, season], strict=False, columns=["season", "week", "team", "gsis_id", "report_status"])
+    except Exception:                                                                    # noqa: BLE001 - no injuries mirror: no exclusion
+        return None
+
+
+def parse_weeks(spec: Optional[str]) -> Optional[range]:
+    if not spec:
+        return None
+    lo, _, hi = spec.partition("-")
+    return range(int(lo), int(hi or lo) + 1)
+
+
+def run_season(season: int, base: pd.DataFrame, n_draws: int = 2000, weeks: Optional[range] = None, ctx: Optional[Context] = None,
+               seed: int = 0, verbose: bool = True, active_mode: str = "asof", anchor: str = "none") -> tuple:
+    """-> (rows, games, margins): per-(player-game, stat) simulator scores on the baseline's rows, per-game team / correlation
+    diagnostics, and the aggregate simulated margin histogram."""
+    from nfl.data.read import load
+    if ctx is None:
+        logs = EE.load_player_logs(range(FIRST_TRAIN_SEASON, season + 1))
+        ctx = Context(season, logs, load("schedules"), active_mode=active_mode, injuries=_load_injuries(season))
+    b = base[base["season"] == season]
+    brow = {k: g for k, g in b.groupby("game_id", sort=False)}
+    rows, gdiag = [], []
+    margin_hist = np.zeros(121)
+    for g in ctx.games.itertuples(index=False):
+        if weeks is not None and int(g.week) not in weeks:
+            continue
+        if pd.isna(getattr(g, "result", np.nan)):
+            continue
+        sp = ctx.specs(g)
+        if sp is None:
+            continue
+        pace = ctx.week_calibration(int(g.week))[1]
+        if anchor == "lines":
+            sp = anchor_to_lines(ctx, sp, g, pace)
+        R = E.simulate(ctx.P, sp, n=n_draws, seed=game_seed(g.game_id, seed), pace_scale=pace)
+        pts = R.pts.astype(float)
+        margin = pts[:, 0] - pts[:, 1]
+        total = pts.sum(1)
+        mi = np.clip(np.round(margin).astype(int) + 60, 0, 120)
+        margin_hist += np.bincount(mi, minlength=121)
+        # --- player rows
+        sub = brow.get(g.game_id)
+        pos = {}
+        for side, tm in enumerate(sp):
+            for j, p in enumerate(tm.players):
+                pos[p.pid] = (side, j)
+        if sub is not None:
+            for r in sub.itertuples(index=False):
+                loc = pos.get(r.player_id)
+                if loc is None:
+                    continue
+                side, j = loc
+                if r.stat == "anytime_td":
+                    d = (R.stats[:, side, j, E.S_RTD].astype(int) + R.stats[:, side, j, E.S_RECTD].astype(int))
+                elif r.stat in SIM_STAT:
+                    d = R.stats[:, side, j, SIM_STAT[r.stat]]
+                else:
+                    continue
+                dist = DrawDist(d, r.stat)
+                y = float(r.y)
+                if r.stat == "anytime_td":
+                    ls = math.log(dist.mass(1.0 if y >= 1 else 0.0))
+                else:
+                    ls = math.log(dist.mass(round(y)))
+                rows.append({"game_id": g.game_id, "player_id": r.player_id, "stat": r.stat, "season": season, "week": int(g.week),
+                             "player": r.player, "ls_sim": ls, "p_sim": dist.sf(r.line), "mu_sim": dist.mean})
+        gdiag.append(_game_diag(g, sp, R, ctx))
+        if verbose and len(gdiag) % 25 == 0:
+            print(f"  season {season}: {len(gdiag)} games simulated, {len(rows)} rows", flush=True)
+    return pd.DataFrame(rows), pd.DataFrame(gdiag), margin_hist
+
+
+def anchor_to_lines(ctx: "Context", sp: tuple, g, pace: float, iters: int = 3, n: int = 800) -> tuple:
+    """Scale each offence's yards (`TeamSpec.eff`) until the simulated mean points match the closing-line implied team totals
+    (total / 2 +- spread / 2; nflverse spread_line > 0 = home favoured). Uses PRE-GAME closing numbers only. Without both lines
+    the specs are returned unchanged."""
+    sl, tl = getattr(g, "spread_line", np.nan), getattr(g, "total_line", np.nan)
+    if not (sl == sl and tl == tl):
+        return sp
+    imp = (tl / 2.0 + sl / 2.0, tl / 2.0 - sl / 2.0)
+    effs = [sp[0].eff, sp[1].eff]
+    for _ in range(iters):
+        specs = tuple(E.TeamSpec(t.name, off=t.off, deff=t.deff, players=t.players, eff=effs[i]) for i, t in enumerate(sp))
+        R = E.simulate(ctx.P, specs, n=n, seed=5, pace_scale=pace)
+        m = R.pts.astype(float).mean(0)
+        effs = [float(min(max(effs[i] * (imp[i] / max(m[i], 1.0)) ** 0.5, 0.7), 1.4)) for i in range(2)]
+    return tuple(E.TeamSpec(t.name, off=t.off, deff=t.deff, players=t.players, eff=effs[i]) for i, t in enumerate(sp))
+
+
+def _game_diag(g, sp: tuple, R: "E.SimResult", ctx: Context) -> dict:
+    pts = R.pts.astype(float)
+    margin, total = pts[:, 0] - pts[:, 1], pts.sum(1)
+    d = {"game_id": g.game_id, "season": int(g.season), "week": int(g.week), "home": g.home, "away": g.away,
+         "sim_total": float(total.mean()), "sim_total_sd": float(total.std()), "sim_margin": float(margin.mean()),
+         "sim_margin_sd": float(margin.std()), "corr_total_margin": _corr(total, margin),
+         "spread_line": float(getattr(g, "spread_line", np.nan)), "total_line": float(getattr(g, "total_line", np.nan)),
+         "result": float(g.result), "actual_total": float(g.home_score + g.away_score)}
+    lines = d["spread_line"]
+    if lines == lines:
+        d["p_home_cover"] = float((margin > lines).mean() + 0.5 * (margin == lines).mean())
+        d["home_covered"] = float(g.result > lines) + 0.5 * float(g.result == lines)
+    if d["total_line"] == d["total_line"]:
+        d["p_over"] = float((total > d["total_line"]).mean() + 0.5 * (total == d["total_line"]).mean())
+        d["went_over"] = float(d["actual_total"] > d["total_line"]) + 0.5 * float(d["actual_total"] == d["total_line"])
+    # team-level pass vs rush attempts and the QB / top-receiver pair
+    for side, tm in enumerate(sp):
+        att = R.stats[:, side, :, E.S_ATT].astype(float).sum(1)
+        car = R.stats[:, side, :, E.S_CAR].astype(float).sum(1)
+        d[f"corr_att_car_{side}"] = _corr(att, car)
+        d[f"sim_att_{side}"], d[f"sim_att_sd_{side}"] = float(att.mean()), float(att.std())
+        d[f"sim_car_{side}"], d[f"sim_car_sd_{side}"] = float(car.mean()), float(car.std())
+        qb = max(range(len(tm.players)), key=lambda j: tm.players[j].att_w)
+        rec = max((j for j, p in enumerate(tm.players) if p.pos in ("WR", "TE")), key=lambda j: tm.players[j].tgt_w, default=None)
+        if tm.players[qb].att_w > 0 and rec is not None:
+            py = R.stats[:, side, qb, E.S_PYD].astype(float)
+            ry = R.stats[:, side, rec, E.S_RECYD].astype(float)
+            d[f"corr_qb_rec_{side}"] = _corr(py, ry)
+            d[f"qb_pid_{side}"], d[f"rec_pid_{side}"] = tm.players[qb].pid, tm.players[rec].pid
+            d[f"sim_qb_yds_{side}"], d[f"sim_qb_yds_sd_{side}"] = float(py.mean()), float(py.std())
+            d[f"sim_rec_yds_{side}"], d[f"sim_rec_yds_sd_{side}"] = float(ry.mean()), float(ry.std())
+            lg = ctx.logs
+            for pid_key, col, name in ((f"qb_pid_{side}", "passing_yards", "act_qb_yds"), (f"rec_pid_{side}", "receiving_yards", "act_rec_yds")):
+                row = lg[(lg["game_id"] == g.game_id) & (lg["player_id"] == d[pid_key])]
+                d[f"{name}_{side}"] = float(pd.to_numeric(row[col], errors="coerce").sum()) if len(row) else np.nan
+        tg = ctx.logs[(ctx.logs["game_id"] == g.game_id) & (ctx.logs["_team"] == tm.name)]
+        d[f"act_att_{side}"] = float(pd.to_numeric(tg["attempts"], errors="coerce").sum())
+        d[f"act_car_{side}"] = float(pd.to_numeric(tg["carries"], errors="coerce").sum())
+    return d
+
+
+def _corr(a: np.ndarray, b: np.ndarray) -> float:
+    if a.std() < 1e-9 or b.std() < 1e-9:
+        return float("nan")
+    return float(np.corrcoef(a, b)[0, 1])
+
+
+# -- reporting ----------------------------------------------------------------------------------------------------------
+def _se(x: np.ndarray) -> float:
+    return float(np.std(x, ddof=1) / math.sqrt(len(x))) if len(x) > 1 else float("nan")
+
+
+def merge_rows(base: pd.DataFrame, sim: pd.DataFrame) -> pd.DataFrame:
+    """The baseline replay rows with the simulator's columns attached (inner join: rows both engines scored)."""
+    key = ["game_id", "player_id", "stat"]
+    m = base.merge(sim[key + ["ls_sim", "p_sim", "mu_sim"]], on=key, how="inner")
+    return m.drop_duplicates(key)
+
+
+def compare(res: pd.DataFrame, cand: str, ref: str, seasons: list) -> dict:
+    """Paired candidate-minus-reference per stat: `cand` / `ref` in {'sim', 'hier', 'base'}."""
+    out = {}
+    r = res[res["season"].isin(seasons)]
+    for stat in EE.HIER_STATS:
+        d = r[r["stat"] == stat]
+        if len(d) < EE.MIN_ROWS:
+            out[stat] = {"n": int(len(d)), "verdict": "INSUFFICIENT"}
+            continue
+        over = (d["y"] > d["line"]).astype(float).to_numpy()
+        dls = (d[f"ls_{cand}"] - d[f"ls_{ref}"]).to_numpy()
+        dbr = ((d[f"p_{cand}"] - over) ** 2 - (d[f"p_{ref}"] - over) ** 2).to_numpy()
+        dae = (np.abs(d["y"] - d[f"mu_{cand}"]) - np.abs(d["y"] - d[f"mu_{ref}"])).to_numpy()
+        per = {int(s): float((g[f"ls_{cand}"] - g[f"ls_{ref}"]).mean()) for s, g in d.groupby("season")}
+        z = float(dls.mean() / _se(dls)) if _se(dls) > 0 else float("nan")
+        zb = float(-dbr.mean() / _se(dbr)) if _se(dbr) > 0 else float("nan")
+        better = sum(1 for v in per.values() if v > 0)
+        need = 4 if len(per) >= 5 else len(per)
+        verdict = "ADOPT" if (z >= EE.ADOPT_Z_HIER and zb >= EE.ADOPT_Z_BRIER and better >= need) else (
+            "WORSE" if z <= -EE.ADOPT_Z_HIER else "NO CLEAR GAIN")
+        out[stat] = {"n": int(len(d)), "d_logscore": float(dls.mean()), "se": _se(dls), "z": z, "d_brier": float(dbr.mean()),
+                     "d_brier_se": _se(dbr), "z_brier": zb, "d_mae": float(dae.mean()), "d_mae_se": _se(dae),
+                     "mae_cand": float(np.abs(d["y"] - d[f"mu_{cand}"]).mean()), "mae_ref": float(np.abs(d["y"] - d[f"mu_{ref}"]).mean()),
+                     "per_season": per, "seasons_better": better, "verdict": verdict}
+    return out
+
+
+def render_compare(cmp: dict, title: str) -> str:
+    L = [f"#### {title}", "", "| stat | n | d log score (se) | z | d Brier (se) | Brier z | MAE ref -> cand (d, se) | seasons better | verdict |",
+         "|---|---:|---:|---:|---:|---:|---|---|---|"]
+    for stat in EE.HIER_STATS:
+        c = cmp.get(stat, {})
+        if "d_logscore" not in c:
+            L.append(f"| {stat} | {c.get('n', 0)} | | | | | | | {c.get('verdict', 'n/a')} |")
+            continue
+        L.append(f"| {stat} | {c['n']:,} | {c['d_logscore']:+.4f} ({c['se']:.4f}) | {c['z']:+.1f} | {c['d_brier']:+.4f} ({c['d_brier_se']:.4f}) | "
+                 f"{c['z_brier']:+.1f} | {c['mae_ref']:.3f} -> {c['mae_cand']:.3f} ({c['d_mae']:+.3f}, {c['d_mae_se']:.3f}) | "
+                 f"{c['seasons_better']}/{len(c['per_season'])} | {c['verdict']} |")
+    return "\n".join(L) + "\n"
+
+
+def pooled_mae_table(res: pd.DataFrame, seasons: list) -> str:
+    r = res[res["season"].isin(seasons)]
+    L = ["| stat | n | MAE serving | MAE hierarchical | MAE simulator | mean y | mean serving | mean hier | mean sim |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
+    for stat in EE.HIER_STATS:
+        d = r[r["stat"] == stat]
+        if len(d) < EE.MIN_ROWS:
+            continue
+        y = d["y"]
+        L.append(f"| {stat} | {len(d):,} | {np.abs(y - d['mu_base']).mean():.3f} | {np.abs(y - d['mu_hier']).mean():.3f} | "
+                 f"{np.abs(y - d['mu_sim']).mean():.3f} | {y.mean():.3f} | {d['mu_base'].mean():.3f} | {d['mu_hier'].mean():.3f} | {d['mu_sim'].mean():.3f} |")
+    return "\n".join(L) + "\n"
+
+
+def correlation_report(gd: pd.DataFrame) -> str:
+    """Simulated within-game dependence vs the empirical dependence of standardised residuals."""
+    L = ["| pair | simulated within-game corr (mean over games) | empirical corr of standardised residuals | n |", "|---|---:|---:|---:|"]
+
+    def emp(a, b, ma, sa, mb, sb):
+        za, zb = (a - ma) / sa, (b - mb) / sb
+        ok = np.isfinite(za) & np.isfinite(zb) & (sa > 0) & (sb > 0)
+        return (float(np.corrcoef(za[ok], zb[ok])[0, 1]), int(ok.sum())) if ok.sum() > 30 else (float("nan"), int(ok.sum()))
+    # QB passing yards vs top receiver's receiving yards
+    sc, ec_a = [], []
+    for side in (0, 1):
+        if f"corr_qb_rec_{side}" in gd:
+            sc.append(gd[f"corr_qb_rec_{side}"])
+    sim_qr = float(pd.concat(sc).mean()) if sc else float("nan")
+    za = np.concatenate([((gd[f"act_qb_yds_{s}"] - gd[f"sim_qb_yds_{s}"]) / gd[f"sim_qb_yds_sd_{s}"]).to_numpy() for s in (0, 1) if f"act_qb_yds_{s}" in gd])
+    zb = np.concatenate([((gd[f"act_rec_yds_{s}"] - gd[f"sim_rec_yds_{s}"]) / gd[f"sim_rec_yds_sd_{s}"]).to_numpy() for s in (0, 1) if f"act_rec_yds_{s}" in gd])
+    ok = np.isfinite(za) & np.isfinite(zb)
+    e_qr = float(np.corrcoef(za[ok], zb[ok])[0, 1]) if ok.sum() > 30 else float("nan")
+    L.append(f"| QB passing yds vs his top receiver's receiving yds | {sim_qr:+.3f} | {e_qr:+.3f} | {int(ok.sum())} |")
+    # team pass attempts vs rush attempts
+    sim_ar = float(pd.concat([gd[f"corr_att_car_{s}"] for s in (0, 1)]).mean())
+    za = np.concatenate([((gd[f"act_att_{s}"] - gd[f"sim_att_{s}"]) / gd[f"sim_att_sd_{s}"]).to_numpy() for s in (0, 1)])
+    zb = np.concatenate([((gd[f"act_car_{s}"] - gd[f"sim_car_{s}"]) / gd[f"sim_car_sd_{s}"]).to_numpy() for s in (0, 1)])
+    ok = np.isfinite(za) & np.isfinite(zb)
+    L.append(f"| team pass attempts vs rush attempts | {sim_ar:+.3f} | {float(np.corrcoef(za[ok], zb[ok])[0, 1]):+.3f} | {int(ok.sum())} |")
+    # total vs margin
+    sim_tm = float(gd["corr_total_margin"].mean())
+    zt = (gd["actual_total"] - gd["sim_total"]) / gd["sim_total_sd"]
+    zm = (gd["result"] - gd["sim_margin"]) / gd["sim_margin_sd"]
+    L.append(f"| game total vs margin (home - away) | {sim_tm:+.3f} | {float(np.corrcoef(zt, zm)[0, 1]):+.3f} | {len(gd)} |")
+    return "\n".join(L) + "\n"
+
+
+def team_accuracy(gd: pd.DataFrame) -> str:
+    g = gd.dropna(subset=["spread_line", "total_line"])
+    mt = float(np.abs(g["actual_total"] - g["sim_total"]).mean())
+    mm = float(np.abs(g["result"] - g["sim_margin"]).mean())
+    lt = float(np.abs(g["actual_total"] - g["total_line"]).mean())
+    lm = float(np.abs(g["result"] - g["spread_line"]).mean())
+    bs = float(((g["p_home_cover"] - g["home_covered"]) ** 2).mean())
+    b0 = float(((0.5 - g["home_covered"]) ** 2).mean())
+    bo = float(((g["p_over"] - g["went_over"]) ** 2).mean())
+    L = ["| quantity | simulator | closing line (context only) |", "|---|---:|---:|",
+         f"| MAE of game total | {mt:.2f} | {lt:.2f} |", f"| MAE of home margin | {mm:.2f} | {lm:.2f} |",
+         f"| Brier of P(home covers) | {bs:.4f} | coin flip {b0:.4f} |", f"| Brier of P(over) | {bo:.4f} | coin flip "
+         f"{float(((0.5 - g['went_over']) ** 2).mean()):.4f} |",
+         f"| mean simulated total / actual / line | {g['sim_total'].mean():.2f} | {g['actual_total'].mean():.2f} / {g['total_line'].mean():.2f} |",
+         f"| mean within-game sd of simulated total / sd of actual total | {g['sim_total_sd'].mean():.2f} | {g['actual_total'].std():.2f} |",
+         f"| sd of standardised total residual (1.0 = calibrated spread) | {((g['actual_total'] - g['sim_total']) / g['sim_total_sd']).std():.2f} | |",
+         f"| sd of standardised margin residual | {((g['result'] - g['sim_margin']) / g['sim_margin_sd']).std():.2f} | |"]
+    return "\n".join(L) + f"\n\n({len(g)} games with both closing lines.)\n"
+
+
+def scoreboard_report(margin_hist: np.ndarray, truth_margins: np.ndarray, n_games: int) -> str:
+    """Simulated vs realised distribution of the absolute regulation margin at the NFL key numbers."""
+    sim = margin_hist / margin_hist.sum()
+    idx = np.arange(121) - 60
+    sim_abs = {k: float(sim[np.abs(idx) == k].sum()) for k in range(0, 61)}
+    emp = {k: float((np.abs(truth_margins) == k).mean()) for k in range(0, 61)}
+    L = ["| |margin| | simulated | realised (regulation) | ratio | realised count / se |", "|---|---:|---:|---:|---|"]
+    for k in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13, 14, 17):
+        se = math.sqrt(emp[k] * (1 - emp[k]) / max(len(truth_margins), 1))
+        L.append(f"| {k} | {sim_abs[k] * 100:.2f}% | {emp[k] * 100:.2f}% | {sim_abs[k] / emp[k] if emp[k] else float('nan'):.2f} | "
+                 f"{int(round(emp[k] * len(truth_margins)))} / {se * 100:.2f}pp |")
+    key = (3, 7, 6, 10, 14)
+    L.append(f"\nKey numbers {key} together: simulated {sum(sim_abs[k] for k in key) * 100:.1f}% vs realised {sum(emp[k] for k in key) * 100:.1f}% "
+             f"of regulation margins ({len(truth_margins)} games, {n_games} simulated).")
+    L.append(f"Mean |margin|: simulated {sum(k * sim_abs[k] for k in sim_abs):.2f}, realised {np.abs(truth_margins).mean():.2f}.")
+    return "\n".join(L) + "\n"
+
+
+def league_check(season: int, n: int = 6000) -> pd.DataFrame:
+    """Structural check: the NEUTRAL simulator (league-average teams, no ratings) fitted on seasons < `season`, against the
+    realised per-team-game averages of `season`. Shows what the engine's mechanics alone reproduce, and the walk-forward
+    drift (a league that changed since the training seasons)."""
+    train = PP.prep(PP.load_pbp(range(FIRST_TRAIN_SEASON, season)))
+    P = F.fit_params(train, seasons=tuple(range(FIRST_TRAIN_SEASON, season)))
+    P.pace_scale = calibrate_pace(P, train.plays[train.plays["season"] == season - 1])
+    te = PP.prep(PP.load_pbp([season]))
+    pl = te.plays
+    tg = pl["game_id"].nunique() * 2
+    pas = pl[pl["is_pass"] == 1]
+    emp = {"plays": len(pl) / tg, "pass attempts": (len(pas) - pas["sack"].sum()) / tg, "completions": pas["complete"].sum() / tg,
+           "pass yds": pas.loc[pas["complete"] == 1, "yards"].sum() / tg, "pass TD": pas["pass_td"].sum() / tg,
+           "interceptions": pas["intc"].sum() / tg, "sacks": pas["sack"].sum() / tg, "rush attempts": (pl["is_pass"] == 0).sum() / tg,
+           "rush yds": pl.loc[pl["is_pass"] == 0, "yards"].sum() / tg, "rush TD": pl["rush_td"].sum() / tg, "drives": len(te.drives) / tg,
+           "points (regulation)": (te.games["home_score_reg"] + te.games["away_score_reg"]).mean() / 2}
+    R = E.simulate(P, (neutral_team("A"), neutral_team("B")), n=n, seed=3)
+    t, st = R.team.astype(float), R.stats.astype(float)
+    sim = {"plays": t[:, :, E.TS_PASSPL].mean() + t[:, :, E.TS_RUSHPL].mean(), "pass attempts": st[:, :, :, E.S_ATT].sum(2).mean(),
+           "completions": st[:, :, :, E.S_CMP].sum(2).mean(), "pass yds": st[:, :, :, E.S_PYD].sum(2).mean(),
+           "pass TD": st[:, :, :, E.S_PTD].sum(2).mean(), "interceptions": st[:, :, :, E.S_INT].sum(2).mean(),
+           "sacks": t[:, :, E.TS_SACK].mean(), "rush attempts": st[:, :, :, E.S_CAR].sum(2).mean(),
+           "rush yds": st[:, :, :, E.S_RYD].sum(2).mean(), "rush TD": st[:, :, :, E.S_RTD].sum(2).mean(),
+           "drives": t[:, :, E.TS_DRIVES].mean(), "points (regulation)": R.pts.astype(float).mean()}
+    for k, name in enumerate(["normal", "chasing (down 9+, 2nd half)", "milking (up 9+, 2nd half)"]):
+        d = pl[pl["script"] == k]
+        emp[f"pass share, {name}"] = float(d["is_pass"].mean())
+        pn, rn = t[:, :, E.TS_SCRIPT0 + 2 * k].sum(), t[:, :, E.TS_SCRIPT0 + 1 + 2 * k].sum()
+        sim[f"pass share, {name}"] = float(pn / max(pn + rn, 1.0))
+    df = pd.DataFrame({"realised": emp, "simulated": sim})
+    df["ratio"] = df["simulated"] / df["realised"]
+    return df
+
+
+def render_league(seasons: list) -> str:
+    frames = {s: league_check(s) for s in seasons}
+    L = ["| per team-game | " + " | ".join(f"{s} real / sim" for s in seasons) + " |", "|---|" + "---|" * len(seasons)]
+    for k in frames[seasons[0]].index:
+        L.append(f"| {k} | " + " | ".join(f"{frames[s].loc[k, 'realised']:.2f} / {frames[s].loc[k, 'simulated']:.2f}" for s in seasons) + " |")
+    return "\n".join(L) + "\n"
+
+
+OUTCOME_COLS = ["yards_gained", "sack", "complete_pass", "interception", "pass_touchdown", "rush_touchdown", "fumble_lost",
+                "return_touchdown", "play_type", "air_yards", "receiver_player_id", "rusher_player_id", "passer_player_id",
+                "fixed_drive_result", "touchdown", "field_goal_result", "kick_distance"]
+LOG_OUTCOME_COLS = ["completions", "attempts", "passing_yards", "passing_tds", "passing_interceptions", "carries", "rushing_yards",
+                    "rushing_tds", "receptions", "targets", "receiving_yards", "receiving_tds"]
+
+
+def scramble_pbp_from(pbp: pd.DataFrame, season: int, week: int, seed: int = 0) -> pd.DataFrame:
+    """Permute every outcome column among the rows of (season, week >= `week`): destroys the information of those plays while
+    keeping their identity columns (game, teams, week). A leakage-free pipeline cannot notice."""
+    d = pbp.reset_index(drop=True).copy()
+    idx = np.nonzero(((d["season"] == season) & (d["week"] >= week)).to_numpy())[0]
+    perm = np.random.default_rng(seed).permutation(idx)
+    cols = [c for c in OUTCOME_COLS if c in d.columns]
+    d.loc[idx, cols] = d.loc[perm, cols].to_numpy()
+    return d
+
+
+def scramble_logs_from(logs: pd.DataFrame, t: int, seed: int = 0) -> pd.DataFrame:
+    d = logs.reset_index(drop=True).copy()
+    idx = np.nonzero((d["_sort"] >= t).to_numpy())[0]
+    perm = np.random.default_rng(seed).permutation(idx)
+    cols = [c for c in LOG_OUTCOME_COLS if c in d.columns]
+    d.loc[idx, cols] = d.loc[perm, cols].to_numpy()
+    return d
+
+
+def leakage_check(season: int, week: int, n_games: int = 3, draws: int = 600) -> dict:
+    """Real-data leakage test. The outcomes of every play / player-game from `week` onward are scrambled; the simulation of the
+    games of `week` (same seeds) must be BIT-IDENTICAL, because nothing at or after the game may enter it. A negative control
+    scrambles data from one week EARLIER and must change the draws, so the test has power."""
+    from nfl.data.read import load
+    sched = load("schedules")
+    logs = EE.load_player_logs(range(FIRST_TRAIN_SEASON, season + 1))
+    inj = _load_injuries(season)
+    t = season * 100 + week
+    pbp_all = PP.load_pbp(range(FIRST_TRAIN_SEASON, season + 1))
+
+    def make(week_cut: Optional[int]):
+        if week_cut is None:
+            return Context(season, logs, sched, injuries=inj, quiet=True, pbp_loader=lambda seasons: pbp_all[pbp_all["season"].isin(list(seasons))])
+        pb = scramble_pbp_from(pbp_all, season, week_cut)
+        lg = scramble_logs_from(logs, season * 100 + week_cut)
+        return Context(season, lg, sched, injuries=inj, quiet=True, pbp_loader=lambda seasons: pb[pb["season"].isin(list(seasons))])
+    clean, dirty, early = make(None), make(week), make(week - 1)
+    games = [g for g in clean.games.itertuples(index=False) if int(g.week) == week][:n_games]
+    out = {"season": season, "week": week, "games": [g.game_id for g in games], "identical": [], "control_changed": []}
+    for g in games:
+        a, b, c = clean.specs(g), dirty.specs(g), early.specs(g)
+        same_spec = all(x.off == y.off and x.deff == y.deff and [(p.pid, p.tgt_w, p.car_w, p.att_w) for p in x.players] ==
+                        [(p.pid, p.tgt_w, p.car_w, p.att_w) for p in y.players] for x, y in zip(a, b))
+        ra = E.simulate(clean.P, a, n=draws, seed=game_seed(g.game_id), pace_scale=clean.week_calibration(week)[1])
+        rb = E.simulate(dirty.P, b, n=draws, seed=game_seed(g.game_id), pace_scale=dirty.week_calibration(week)[1])
+        rc = E.simulate(early.P, c, n=draws, seed=game_seed(g.game_id), pace_scale=early.week_calibration(week)[1])
+        out["identical"].append(bool(same_spec and np.array_equal(ra.stats, rb.stats) and np.array_equal(ra.pts, rb.pts)))
+        out["control_changed"].append(bool(not (np.array_equal(ra.stats, rc.stats) and np.array_equal(ra.pts, rc.pts))))
+    out["pass"] = all(out["identical"]) and any(out["control_changed"])
+    return out
+
+
+def cmd_leakage(a) -> int:
+    r = leakage_check(a.season, a.week, a.games)
+    print(json.dumps(r, indent=1))
+    return 0 if r["pass"] else 1
+
+
+def cmd_run(a) -> int:
+    base = pd.read_parquet(a.base)
+    rows, gd, mh = run_season(a.season, base, a.draws, parse_weeks(a.weeks), seed=a.seed, active_mode=a.active, anchor=a.anchor)
+    rows.to_parquet(a.out + "_rows.parquet")
+    gd.to_parquet(a.out + "_games.parquet")
+    np.save(a.out + "_margin_hist.npy", mh)
+    print(f"season {a.season}: {len(rows)} scored rows, {len(gd)} games -> {a.out}_*")
+    return 0
+
+
+def cmd_report(a) -> int:
+    base = pd.read_parquet(a.base)
+    sims = [pd.read_parquet(r + "_rows.parquet") for r in a.runs]
+    gds = [pd.read_parquet(r + "_games.parquet") for r in a.runs]
+    mh = sum(np.load(r + "_margin_hist.npy") for r in a.runs)
+    res = merge_rows(base, pd.concat(sims, ignore_index=True))
+    gd = pd.concat(gds, ignore_index=True)
+    seasons = sorted(int(s) for s in res["season"].unique())
+    held = [s for s in seasons if s >= a.heldout_from]
+    L = []
+    L.append(f"Rows scored by all three engines: {len(res):,} ({seasons[0]}-{seasons[-1]}); held-out seasons for the verdict: {held}.\n")
+    cov = base[base["season"].isin(seasons)].groupby("stat").size().rename("baseline rows").to_frame().join(
+        res.groupby("stat").size().rename("also scored by the simulator"))
+    cov["coverage"] = (cov.iloc[:, 1] / cov.iloc[:, 0]).map("{:.1%}".format)
+    L.append("Row coverage (a baseline row is skipped when the player is not in the simulator's as-of active set):\n")
+    L.append("| stat | baseline rows | also scored by the simulator | coverage |\n|---|---:|---:|---:|\n" + "\n".join(
+        f"| {k} | {r.iloc[0]:,} | {r.iloc[1]:,} | {r.iloc[2]} |" for k, r in cov.iterrows()) + "\n")
+    L.append(render_compare(compare(res, "sim", "base", held), "Simulator minus SERVING EWM engine (held out; + log score is better)"))
+    L.append(render_compare(compare(res, "sim", "hier", held), "Simulator minus HIERARCHICAL engine (held out)"))
+    L.append(render_compare(compare(res, "hier", "base", held), "Hierarchical minus serving (same rows, for scale)"))
+    L.append(render_compare(compare(res, "sim", "base", seasons), f"Simulator minus serving, ALL replayed seasons {seasons[0]}-{seasons[-1]}"))
+    L.append("#### Per-season log-score difference, simulator minus serving\n")
+    L.append("| stat | " + " | ".join(str(s) for s in seasons) + " |")
+    L.append("|---|" + "---:|" * len(seasons))
+    c_all = compare(res, "sim", "base", seasons)
+    for stat in EE.HIER_STATS:
+        ps = c_all.get(stat, {}).get("per_season")
+        if ps:
+            L.append(f"| {stat} | " + " | ".join(f"{ps.get(s, float('nan')):+.4f}" for s in seasons) + " |")
+    L.append("\n#### MAE and mean by engine (held-out seasons)\n")
+    L.append(pooled_mae_table(res, held))
+    L.append("#### Dependence: simulated vs empirical\n")
+    L.append(correlation_report(gd))
+    L.append("#### Team totals and cover probabilities\n")
+    L.append(team_accuracy(gd))
+    from nfl.data.read import load
+    tr = PP.prep(PP.load_pbp(seasons))
+    tm = (tr.games["home_score_reg"] - tr.games["away_score_reg"]).to_numpy()
+    L.append("#### Scoreboard: |regulation margin| at the key numbers\n")
+    L.append(scoreboard_report(mh, tm, len(gd)))
+    txt = "\n".join(L)
+    print(txt)
+    if a.out:
+        with open(a.out, "w") as fh:
+            fh.write(txt)
+    return 0
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
+    sub = ap.add_subparsers(dest="cmd", required=True)
+    r = sub.add_parser("run")
+    r.add_argument("--season", type=int, required=True)
+    r.add_argument("--base", required=True, help="parquet from engine_eval.replay_hierarchical")
+    r.add_argument("--out", required=True)
+    r.add_argument("--draws", type=int, default=2000)
+    r.add_argument("--weeks")
+    r.add_argument("--seed", type=int, default=0)
+    r.add_argument("--active", default="asof", choices=["asof", "oracle"])
+    r.add_argument("--anchor", default="none", choices=["none", "lines"],
+                   help="'lines' scales each offence so simulated points match the closing-line implied team totals")
+    lc = sub.add_parser("league")
+    lc.add_argument("--seasons", nargs="+", type=int, default=[2022, 2023, 2024, 2025])
+    lk = sub.add_parser("leakage")
+    lk.add_argument("--season", type=int, default=2024)
+    lk.add_argument("--week", type=int, default=9)
+    lk.add_argument("--games", type=int, default=3)
+    q = sub.add_parser("report")
+    q.add_argument("--base", required=True)
+    q.add_argument("--runs", nargs="+", required=True)
+    q.add_argument("--heldout-from", type=int, default=2024)
+    q.add_argument("--out")
+    a = ap.parse_args(argv)
+    if a.cmd == "league":
+        print(render_league(a.seasons))
+        return 0
+    if a.cmd == "leakage":
+        return cmd_leakage(a)
+    return cmd_run(a) if a.cmd == "run" else cmd_report(a)
+
+
+if __name__ == "__main__":
+    sys.exit(main())
```

#### nfl/sim/fit.py (+380/-0)

```diff
diff --git a/nfl/sim/fit.py b/nfl/sim/fit.py
new file mode 100644
index 0000000..644fb07
--- /dev/null
+++ b/nfl/sim/fit.py
@@ -0,0 +1,380 @@
+"""Walk-forward estimation of the drive simulator's engine parameters from play-by-play.
+
+    params = fit_params(prep(load_pbp(range(2018, S))))         # seasons STRICTLY BEFORE the evaluated season S
+
+Everything is maximum likelihood (logistic / softmax by L-BFGS with an L2 ridge) or empirical (resampling pools with
+hierarchical shrinkage of cell frequencies toward their parents):
+
+  call model      P(pass | down, distance, field position, 9 clock states x 9 score states)       logistic MLE
+  4th-down model  P(go / field goal / punt | distance, field position, score, clock)              softmax MLE
+  field goal      P(make | kick distance)                                                          logistic MLE
+  pass outcome    P(sack), P(interception), P(completion) per (zone, distance, script) cell      shrunk frequencies
+  yards           completion-yards, sack-yards and rush-yards pools per cell                       empirical resampling
+  clock           snap-to-snap seconds per (outcome, hurry class), end-of-drive gaps               empirical pools
+  field position  next-drive start after punts / turnovers / downs / missed FGs / kickoffs         empirical pools
+
+No coefficient here is hand-set; nothing reads a season >= the evaluated one (the caller chooses the seasons, and
+`tests/test_nfl_sim.py` pins that perturbing later data does not move the fit).
+"""
+from __future__ import annotations
+
+from dataclasses import dataclass, field
+from typing import Optional
+
+import numpy as np
+import pandas as pd
+from scipy.optimize import minimize
+
+from nfl.sim import pbp_prep as PP
+
+MIN_CELL = 150                    # a pool / frequency cell with fewer observations borrows from its parent level
+SHRINK_M = 60.0                   # pseudo-observations pulling a cell frequency toward its parent
+FG_RANGE_YL = 55                  # a field goal is only offered within this yardline_100 (kick distance yl + 17 <= 72)
+
+
+# -- tiny numerical helpers ------------------------------------------------------------------------------------------
+def fit_logistic(X: np.ndarray, y: np.ndarray, l2: float = 1.0) -> np.ndarray:
+    """Ridge logistic regression by L-BFGS; the first column (intercept) is not penalised."""
+    X = np.asarray(X, dtype=float)
+    y = np.asarray(y, dtype=float)
+    pen = np.ones(X.shape[1]) * l2
+    pen[0] = 0.0
+
+    def f(w):
+        z = X @ w
+        ll = np.sum(np.logaddexp(0.0, z) - y * z)
+        p = 1.0 / (1.0 + np.exp(-z))
+        return ll + 0.5 * np.sum(pen * w * w), X.T @ (p - y) + pen * w
+    w0 = np.zeros(X.shape[1])
+    r = minimize(f, w0, jac=True, method="L-BFGS-B", options={"maxiter": 500})
+    return r.x
+
+
+def fit_softmax(X: np.ndarray, y: np.ndarray, k: int, l2: float = 1.0) -> np.ndarray:
+    """Ridge multinomial logit (class 0 is the reference); returns W of shape (k - 1, n_features)."""
+    X = np.asarray(X, dtype=float)
+    n, d = X.shape
+    Y = np.zeros((n, k))
+    Y[np.arange(n), np.asarray(y, dtype=int)] = 1.0
+    pen = np.ones(d) * l2
+    pen[0] = 0.0
+
+    def unpack(w):
+        return np.vstack([np.zeros(d), w.reshape(k - 1, d)])
+
+    def f(w):
+        W = unpack(w)
+        Z = X @ W.T
+        Z -= Z.max(1, keepdims=True)
+        E = np.exp(Z)
+        P = E / E.sum(1, keepdims=True)
+        ll = -np.sum(np.log(P[np.arange(n), np.asarray(y, dtype=int)] + 1e-12))
+        G = (P - Y).T @ X + W * pen[None, :]
+        return ll + 0.5 * np.sum(pen[None, :] * W * W), G[1:].ravel()
+    r = minimize(f, np.zeros((k - 1) * d), jac=True, method="L-BFGS-B", options={"maxiter": 400})
+    return unpack(r.x)
+
+
+def sigmoid(z):
+    return 1.0 / (1.0 + np.exp(-z))
+
+
+# -- feature maps ----------------------------------------------------------------------------------------------------
+N_BASE_CALL = 13
+
+
+def call_design(down, ytg, yl, tb=None, sb=None) -> np.ndarray:
+    """Design matrix of the play-call model. With (tb, sb) it carries the 81-cell clock x score state one-hot; without it
+    it is the 'neutral situation' model (the script-free expected pass rate)."""
+    down = np.asarray(down, dtype=float)
+    ytg = np.asarray(ytg, dtype=float)
+    yl = np.asarray(yl, dtype=float)
+    n = len(down)
+    ly = np.log(np.clip(ytg, 1, 30))
+    cols = [np.ones(n)] + [(down == d).astype(float) for d in (2, 3, 4)] + [ly] + [ly * (down == d) for d in (2, 3, 4)] + [
+        (ytg >= 8).astype(float), (yl <= 20).astype(float), (yl <= 5).astype(float), (yl >= 90).astype(float),
+        np.clip(yl, 1, 99) / 100.0]
+    X = np.column_stack(cols)
+    if tb is None:
+        return X
+    cell = np.asarray(tb, dtype=int) * PP.N_SB + np.asarray(sb, dtype=int)
+    S = np.zeros((n, PP.N_TB * PP.N_SB))
+    S[np.arange(n), cell] = 1.0
+    return np.hstack([X, S])
+
+
+def fourth_design(ytg, yl, sd, tb) -> np.ndarray:
+    ytg = np.asarray(ytg, dtype=float)
+    yl = np.asarray(yl, dtype=float)
+    sd = np.asarray(sd, dtype=float)
+    tb = np.asarray(tb, dtype=int)
+    n = len(ytg)
+    late = (tb >= 6).astype(float)
+    sdc = np.clip(sd, -24, 24) / 8.0
+    cols = [np.ones(n), np.log(np.clip(ytg, 1, 30)), (ytg >= 5).astype(float), yl / 10.0, (yl <= 35).astype(float),
+            (yl <= 20).astype(float), (yl <= 35) * np.log(np.clip(ytg, 1, 30)), sdc, (sd < 0).astype(float),
+            (sd < 0) * late, (sd > 0) * late, (sd <= -9) * late, (sd >= 9) * late, (sd == 0).astype(float)]
+    D = np.column_stack(cols).astype(float)
+    T = np.zeros((n, PP.N_TB - 1))
+    m = tb > 0
+    T[np.where(m)[0], tb[m] - 1] = 1.0
+    return np.hstack([D, T])
+
+
+def fg_design(kick_distance) -> np.ndarray:
+    k = (np.asarray(kick_distance, dtype=float) - 40.0) / 10.0
+    return np.column_stack([np.ones(len(k)), k, k * k])
+
+
+# -- pools -----------------------------------------------------------------------------------------------------------
+@dataclass
+class Pool:
+    """Flattened per-cell empirical samples. `draw(cell, u)` resamples uniformly within the cell."""
+    values: np.ndarray
+    start: np.ndarray
+    length: np.ndarray
+
+    def draw(self, cell: np.ndarray, u: np.ndarray) -> np.ndarray:
+        idx = self.start[cell] + np.minimum((u * self.length[cell]).astype(np.int64), self.length[cell] - 1)
+        return self.values[idx]
+
+    def mean(self, cell: int) -> float:
+        s, n = int(self.start[cell]), int(self.length[cell])
+        return float(self.values[s:s + n].mean())
+
+
+def _cell_levels_play(c: np.ndarray) -> list:
+    """(zone*3 + ytg_bucket)*3 + script -> [fine, (zone,ytg), zone, global]."""
+    c = np.asarray(c, dtype=int)
+    return [c, c // 3, c // 9, np.zeros_like(c)]
+
+
+def play_cell(yl, ytg, script) -> np.ndarray:
+    return (PP.zone_of(yl) * 3 + PP.ytg_bucket(ytg)) * 3 + np.asarray(script, dtype=int)
+
+
+N_PLAY_CELL = PP.N_ZONE * 9
+
+
+def build_pool(values: np.ndarray, levels: list, n_fine: int, min_n: int = MIN_CELL, parent_of=None) -> Pool:
+    """levels[L] = per-observation cell id at level L (0 = finest). For each fine cell, the finest level with >= min_n
+    observations supplies the samples."""
+    values = np.asarray(values, dtype=np.float32)
+    idx_by_level = []
+    for lv in levels:
+        order = np.argsort(lv, kind="stable")
+        sl = lv[order]
+        ids, first, cnt = np.unique(sl, return_index=True, return_counts=True)
+        idx_by_level.append({int(i): order[f:f + c] for i, f, c in zip(ids, first, cnt)})
+    pieces, start, length = [], np.zeros(n_fine, dtype=np.int64), np.zeros(n_fine, dtype=np.int64)
+    pos = 0
+    for c in range(n_fine):
+        chosen = None
+        for L, idx in enumerate(idx_by_level):
+            cell = parent_of(c, L) if parent_of else c
+            ix = idx.get(int(cell))
+            if ix is not None and len(ix) >= min_n:
+                chosen = ix
+                break
+        if chosen is None:
+            chosen = np.arange(len(values))
+        pieces.append(values[chosen])
+        start[c], length[c] = pos, len(chosen)
+        pos += len(chosen)
+    return Pool(np.concatenate(pieces), start, length)
+
+
+@dataclass
+class KMPool:
+    """Right-censored yardage distribution per cell (Kaplan-Meier). A touchdown play's yards equal the distance to the goal
+    line, i.e. the play was CAPPED there: its raw gain is only known to be >= that. Treating those yards as exact (a plain
+    resampling pool) understates touchdowns at every field position other than the one a pool happens to average over, so
+    the pool stores the uncapped distribution and the simulator caps at the CURRENT yardline. The mass beyond the largest
+    uncensored gain sits at 100 (always a touchdown)."""
+    values: np.ndarray
+    key: np.ndarray            # cell + cumulative probability within the cell, ascending over the whole array
+    n: np.ndarray
+
+    def draw(self, cell: np.ndarray, u: np.ndarray) -> np.ndarray:
+        i = np.searchsorted(self.key, np.asarray(cell, dtype=float) + np.clip(u, 0.0, 1.0 - 1e-9), side="right")
+        return self.values[np.minimum(i, len(self.values) - 1)]
+
+
+def _km_cell(v: np.ndarray, cens: np.ndarray) -> tuple:
+    order = np.lexsort((cens, v))                      # events before censored at equal values
+    v, cens = v[order], cens[order]
+    uniq, first, cnt = np.unique(v, return_index=True, return_counts=True)
+    n_total = len(v)
+    vals, probs, surv = [], [], 1.0
+    for u_, f, c in zip(uniq, first, cnt):
+        at_risk = n_total - f
+        d = int(np.sum(~cens[f:f + c]))
+        if d > 0:
+            jump = surv * d / at_risk
+            vals.append(u_)
+            probs.append(jump)
+            surv -= jump
+    vals.append(100.0)
+    probs.append(max(surv, 0.0))
+    probs = np.asarray(probs)
+    return np.asarray(vals, dtype=np.float32), probs / probs.sum()
+
+
+def build_km_pool(values: np.ndarray, censored: np.ndarray, levels: list, n_fine: int, min_n: int = MIN_CELL, parent_of=None) -> KMPool:
+    values = np.asarray(values, dtype=float)
+    censored = np.asarray(censored, dtype=bool)
+    idx_by_level = []
+    for lv in levels:
+        order = np.argsort(lv, kind="stable")
+        sl = lv[order]
+        ids, first, cnt = np.unique(sl, return_index=True, return_counts=True)
+        idx_by_level.append({int(i): order[f:f + c] for i, f, c in zip(ids, first, cnt)})
+    vs, ks, ns = [], [], np.zeros(n_fine, dtype=np.int64)
+    for c in range(n_fine):
+        chosen = None
+        for L, idx in enumerate(idx_by_level):
+            cell = parent_of(c, L) if parent_of else c
+            ix = idx.get(int(cell))
+            if ix is not None and len(ix) >= min_n:
+                chosen = ix
+                break
+        if chosen is None:
+            chosen = np.arange(len(values))
+        v, p = _km_cell(values[chosen], censored[chosen])
+        vs.append(v)
+        ks.append(c + np.cumsum(p) * (1.0 - 1e-12))
+        ns[c] = len(chosen)
+    return KMPool(np.concatenate(vs), np.concatenate(ks), ns)
+
+
+def shrunk_rate(flag: np.ndarray, levels: list, n_fine: int, m: float = SHRINK_M, parent_of=None) -> np.ndarray:
+    """Cell frequencies of a 0/1 flag with each level shrunk toward its parent (global at the root)."""
+    flag = np.asarray(flag, dtype=float)
+    rates = [None] * len(levels)
+    for L in range(len(levels) - 1, -1, -1):
+        lv = levels[L]
+        nc = int(lv.max()) + 1
+        s = np.bincount(lv, weights=flag, minlength=nc)
+        n = np.bincount(lv, minlength=nc).astype(float)
+        if L == len(levels) - 1:
+            rates[L] = (s + m * flag.mean()) / (n + m)
+        else:
+            # parent cell of each level-L cell: take it from any observation in that cell
+            par = np.zeros(nc, dtype=int)
+            par[lv] = levels[L + 1]
+            pr = rates[L + 1]
+            par_rate = pr[np.clip(par, 0, len(pr) - 1)]
+            rates[L] = (s + m * par_rate) / (n + m)
+    return np.array([rates[0][c] if c < len(rates[0]) else flag.mean() for c in range(n_fine)])
+
+
+# -- the parameter bundle ----------------------------------------------------------------------------------------------
+@dataclass
+class SimParams:
+    train_seasons: tuple
+    call_w: np.ndarray                  # play-call logistic weights (with the 81-cell state)
+    neutral_w: np.ndarray               # same model without clock / score state
+    fourth_w: np.ndarray                # (2, d) softmax: field goal, punt vs go
+    fg_w: np.ndarray
+    pass_probs: np.ndarray              # (54, 3): P(sack), P(int | throw), P(complete | throw)
+    p_target: float                     # P(a receiver is targeted | throw)
+    cmp_pool: KMPool                    # (uncapped) yards on completions
+    sack_pool: Pool
+    rush_pool: KMPool
+    fumb: dict                          # P(fumble lost) by play kind, P(defensive TD | int / fumble)
+    el_pool: Pool                       # snap-to-snap seconds: cell = kind(4)*3 + hurry
+    gap_pool: Pool                      # end-of-drive gap seconds: cell = etype(6)*3 + hurry
+    kick_pool: Pool                     # next-drive start after a score / end of half (single cell)
+    start_pool: Pool                    # next-drive start after punt / turnover / downs / missed FG: cell = (etype-2)*10 + bucket
+    td_extra: dict
+    league: dict = field(default_factory=dict)      # league-average rates the ratings are measured against
+    n_plays: int = 0
+    pace_scale: float = 1.0            # global clock multiplier set by evaluate.calibrate_pace on the last TRAINING season
+
+
+def _kind(is_pass, sack, complete) -> np.ndarray:
+    return np.where(np.asarray(is_pass) == 0, 0, np.where(np.asarray(sack) == 1, 3, np.where(np.asarray(complete) == 1, 1, 2)))
+
+
+def fit_params(t: "PP.PbpTables", seasons: Optional[tuple] = None, l2: float = 2.0) -> SimParams:
+    pl = t.plays
+    # ---- play-call model --------------------------------------------------------------------------------------------
+    X = call_design(pl["down"], pl["ytg"], pl["yl"], pl["tb"], pl["sb"])
+    y = pl["is_pass"].to_numpy(float)
+    call_w = fit_logistic(X, y, l2)
+    neutral_w = fit_logistic(call_design(pl["down"], pl["ytg"], pl["yl"]), y, l2)
+
+    # ---- 4th down ---------------------------------------------------------------------------------------------------
+    f4 = t.fourth
+    fourth_w = fit_softmax(fourth_design(f4["ydstogo"], f4["yardline_100"], f4["score_differential"], f4["tb"]),
+                           f4["choice"].to_numpy(int), 3, l2=1.0)[1:]
+    fg = t.fg
+    fg_w = fit_logistic(fg_design(fg["kick_distance"]), fg["made"].to_numpy(float), 0.5)
+
+    # ---- pass / rush outcomes ---------------------------------------------------------------------------------------
+    cell = play_cell(pl["yl"], pl["ytg"], pl["script"])
+    pas = pl["is_pass"].to_numpy() == 1
+    parent = lambda c, L: c if L == 0 else (c // 3 if L == 1 else (c // 9 if L == 2 else 0))               # noqa: E731
+    lv_p = _cell_levels_play(cell[pas])
+    sack_p = pl["sack"].to_numpy()[pas]
+    throws = sack_p == 0
+    int_p = pl["intc"].to_numpy()[pas]
+    cmp_p = pl["complete"].to_numpy()[pas]
+    p_sack = shrunk_rate(sack_p, lv_p, N_PLAY_CELL, parent_of=None)
+    lv_t = _cell_levels_play(cell[pas][throws])
+    p_int = shrunk_rate(int_p[throws], lv_t, N_PLAY_CELL)
+    p_cmp = shrunk_rate(cmp_p[throws], lv_t, N_PLAY_CELL)
+    pass_probs = np.column_stack([p_sack, p_int, p_cmp])
+    p_target = float(pl["target"].to_numpy()[pas][throws].mean())
+
+    yards = pl["yards"].to_numpy()
+    comp_mask = pas & (pl["complete"].to_numpy() == 1)
+    td_flag = (pl["pass_td"].to_numpy() == 1) | (pl["rush_td"].to_numpy() == 1)
+    cmp_pool = build_km_pool(yards[comp_mask], td_flag[comp_mask], _cell_levels_play(cell[comp_mask]), N_PLAY_CELL, parent_of=parent)
+    sack_mask = pas & (pl["sack"].to_numpy() == 1)
+    sack_pool = build_pool(yards[sack_mask], [np.zeros(int(sack_mask.sum()), dtype=int)], 1)
+    rush_mask = ~pas
+    rush_pool = build_km_pool(yards[rush_mask], td_flag[rush_mask], _cell_levels_play(cell[rush_mask]), N_PLAY_CELL, parent_of=parent)
+
+    fum = pl["fumb"].to_numpy()
+    intc = pl["intc"].to_numpy()
+    retd = pl["ret_td"].to_numpy()
+    fumb = {"cmp": float(fum[comp_mask].mean()), "sack": float(fum[sack_mask].mean()), "rush": float(fum[rush_mask].mean()),
+            "pick6": float(retd[intc == 1].mean()) if (intc == 1).any() else 0.1,
+            "fumb_td": float(retd[(fum == 1) & (intc == 0)].mean()) if ((fum == 1) & (intc == 0)).any() else 0.05}
+
+    # ---- clock ---------------------------------------------------------------------------------------------------------
+    kind = _kind(pl["is_pass"], pl["sack"], pl["complete"])
+    inside = (pl["last_in_drive"].to_numpy() == False) & pl["elapsed"].notna().to_numpy()                   # noqa: E712
+    ec = kind * 3 + pl["hurry"].to_numpy()
+    el_levels = [ec[inside], (ec // 3)[inside], np.zeros(int(inside.sum()), dtype=int)]
+    el_pool = build_pool(pl["elapsed"].to_numpy()[inside], el_levels, 12, min_n=100,
+                         parent_of=lambda c, L: c if L == 0 else (c // 3 if L == 1 else 0))
+    gp = t.gaps
+    gp = gp[gp["etype"].between(0, 6)]
+    gc = gp["etype"].to_numpy(int) * 3 + gp["hurry"].to_numpy(int)
+    gap_pool = build_pool(gp["elapsed"].to_numpy(), [gc, gc // 3, np.zeros(len(gc), dtype=int)], 21, min_n=60,
+                          parent_of=lambda c, L: c if L == 0 else (c // 3 if L == 1 else 0))
+
+    # ---- field position after the drive ends ------------------------------------------------------------------------
+    gk = gp[gp["etype"].isin([0, 1, 6]) & gp["next_yl"].notna()]
+    kick_pool = build_pool(gk["next_yl"].to_numpy(), [np.zeros(len(gk), dtype=int)], 1)
+    gs = gp[gp["etype"].isin([2, 3, 4, 5]) & gp["next_yl"].notna()]
+    sc = (gs["etype"].to_numpy(int) - 2) * 10 + PP.yl_bucket10(gs["end_yl"].to_numpy())
+    start_pool = build_pool(gs["next_yl"].to_numpy(), [sc, sc // 10, np.zeros(len(sc), dtype=int)], 40, min_n=40,
+                            parent_of=lambda c, L: c if L == 0 else (c // 10 if L == 1 else 0))
+
+    # ---- league rates (the ratings' reference) -----------------------------------------------------------------------
+    pas_df = pl[pas]
+    thr = pas_df[pas_df["sack"] == 0]
+    league = {
+        "sack": float(pas_df["sack"].mean()), "int": float(thr["intc"].mean()), "cmp": float(thr["complete"].mean()),
+        "ypcmp": float(pas_df.loc[pas_df["complete"] == 1, "yards"].mean()),
+        "ypr": float(pl.loc[~pas, "yards"].mean()), "proe": 0.0,
+        "pace": float(pl.loc[inside & (pl["hurry"].to_numpy() == 0), "elapsed"].mean()),
+        "pass_rate": float(y.mean()),
+    }
+    return SimParams(train_seasons=tuple(seasons or sorted(pl["season"].unique())), call_w=call_w, neutral_w=neutral_w,
+                     fourth_w=fourth_w, fg_w=fg_w, pass_probs=pass_probs, p_target=p_target, cmp_pool=cmp_pool,
+                     sack_pool=sack_pool, rush_pool=rush_pool, fumb=fumb, el_pool=el_pool, gap_pool=gap_pool,
+                     kick_pool=kick_pool, start_pool=start_pool, td_extra=t.td_extra, league=league, n_plays=len(pl))
```

#### nfl/sim/pbp_prep.py (+223/-0)

```diff
diff --git a/nfl/sim/pbp_prep.py b/nfl/sim/pbp_prep.py
new file mode 100644
index 0000000..f0ac1ac
--- /dev/null
+++ b/nfl/sim/pbp_prep.py
@@ -0,0 +1,223 @@
+"""nflverse play-by-play -> the clean tables the drive simulator is fitted on.
+
+Definitions (nflfastR conventions, all from the mirrored `pbp` dataset):
+  * a SCRIMMAGE play is `play_type in (pass, run)` and not a two-point try; a pass play INCLUDES sacks (nflfastR marks a
+    sack `play_type == pass`), so a team's pass attempts = pass plays - sacks (verified against `player_stats`);
+    QB kneels / spikes are separate play types and are not fitted.
+  * yardline_100 = yards to the opponent goal line; score_differential is the OFFENCE's lead at the snap.
+  * elapsed seconds of a play = game clock at its snap minus the game clock at the next real snap of the same drive
+    (so replays after a penalty are folded in); the LAST play of a drive instead gets the gap to the next drive's first
+    snap (kickoff / punt / change of possession time included). Gaps that cross a half are dropped.
+  * regular season only; overtime (qtr 5) is excluded from every fit (the simulator plays 60 minutes).
+
+Everything here is pure DataFrame-in / DataFrame-out so the tests run offline on a synthetic frame.
+"""
+from __future__ import annotations
+
+from dataclasses import dataclass
+from typing import Iterable, Optional
+
+import numpy as np
+import pandas as pd
+
+PBP_COLS = [
+    "game_id", "season", "week", "season_type", "home_team", "away_team", "posteam", "defteam", "qtr", "fixed_drive",
+    "fixed_drive_result", "game_seconds_remaining", "half_seconds_remaining", "down", "ydstogo", "yardline_100",
+    "score_differential", "play_type", "yards_gained", "air_yards", "pass_touchdown", "rush_touchdown",
+    "return_touchdown", "interception", "fumble_lost", "sack", "complete_pass", "qb_scramble", "two_point_attempt",
+    "extra_point_result", "two_point_conv_result", "field_goal_result", "kick_distance", "touchdown",
+    "receiver_player_id", "rusher_player_id", "passer_player_id", "total_home_score", "total_away_score",
+]
+
+REAL_TYPES = ("pass", "run", "punt", "field_goal", "qb_kneel", "qb_spike")
+N_TB, N_SB = 9, 9
+# drive end types (fixed_drive_result -> int): 0 TD, 1 FG, 2 punt, 3 turnover (incl. defensive TD), 4 downs, 5 missed FG, 6 end of half
+ETYPE = {"Touchdown": 0, "Field goal": 1, "Punt": 2, "Turnover": 3, "Opp touchdown": 3, "Turnover on downs": 4,
+         "Missed field goal": 5, "End of half": 6}
+
+
+# -- state buckets (vectorised) --------------------------------------------------------------------------------------
+def time_bucket(qtr, gsr, hsr) -> np.ndarray:
+    """9 game-clock states: Q1; Q2 > 5 min left in the half; Q2 5-2 min; Q2 two-minute drill; Q3; Q4 > 10 min;
+    Q4 10-5 min; Q4 5-2 min; Q4 last two minutes."""
+    qtr = np.asarray(qtr, dtype=float)
+    gsr = np.asarray(gsr, dtype=float)
+    hsr = np.asarray(hsr, dtype=float)
+    tb = np.zeros(len(qtr), dtype=int)
+    tb = np.where(qtr == 2, np.where(hsr > 300, 1, np.where(hsr > 120, 2, 3)), tb)
+    tb = np.where(qtr == 3, 4, tb)
+    tb = np.where(qtr >= 4, np.where(gsr > 600, 5, np.where(gsr > 300, 6, np.where(gsr > 120, 7, 8))), tb)
+    return tb
+
+
+def score_bucket(sd) -> np.ndarray:
+    """9 score states by the offence's lead: <=-17, -16..-9, -8..-4, -3..-1, 0, 1..3, 4..8, 9..16, >=17."""
+    sd = np.asarray(sd, dtype=float)
+    edges = np.array([-16.5, -8.5, -3.5, -0.5, 0.5, 3.5, 8.5, 16.5])
+    return np.searchsorted(edges, sd).astype(int)
+
+
+TB_NAMES = ["Q1", "Q2 >5m", "Q2 5-2m", "Q2 2-min", "Q3", "Q4 >10m", "Q4 10-5m", "Q4 5-2m", "Q4 last 2m"]
+SB_NAMES = ["<=-17", "-16..-9", "-8..-4", "-3..-1", "tied", "+1..+3", "+4..+8", "+9..+16", ">=+17"]
+
+
+def script_class(tb, sb) -> np.ndarray:
+    """0 normal, 1 chasing (down 9+ in the second half), 2 milking (up 9+ in the second half)."""
+    tb, sb = np.asarray(tb), np.asarray(sb)
+    second_half = tb >= 4
+    return np.where(second_half & (sb <= 1), 1, np.where(second_half & (sb >= 7), 2, 0)).astype(int)
+
+
+def hurry_class(tb, sb) -> np.ndarray:
+    """clock-behaviour class: 1 hurry (two-minute drills, or trailing in the last 10 minutes), 2 milk (leading late), else 0."""
+    tb, sb = np.asarray(tb), np.asarray(sb)
+    two_min = (tb == 3) | (tb == 8)
+    late = tb >= 5
+    return np.where(two_min | (late & (sb <= 3)), 1, np.where(late & (sb >= 5), 2, 0)).astype(int)
+
+
+ZONE_EDGES = np.array([1.5, 2.5, 3.5, 5.5, 8.5, 12.5, 20.5, 40.5, 70.5])   # yardline_100 -> 10 zones: 1, 2, 3, 4-5, 6-8, 9-12, 13-20, 21-40, 41-70, 71-99
+N_ZONE = 10
+
+
+def zone_of(yl) -> np.ndarray:
+    return np.searchsorted(ZONE_EDGES, np.asarray(yl, dtype=float)).astype(int)
+
+
+def ytg_bucket(ytg) -> np.ndarray:
+    ytg = np.asarray(ytg, dtype=float)
+    return np.where(ytg <= 3, 0, np.where(ytg <= 7, 1, 2)).astype(int)
+
+
+def yl_bucket10(yl) -> np.ndarray:
+    return np.clip((np.asarray(yl, dtype=float) - 1) // 10, 0, 9).astype(int)
+
+
+# -- loading ---------------------------------------------------------------------------------------------------------
+def load_pbp(seasons: Iterable[int]) -> pd.DataFrame:
+    from nfl.data.read import load
+    cols = list(PBP_COLS)
+    try:
+        df = load("pbp", seasons=sorted(set(seasons)), columns=cols)
+    except Exception:                                                                    # noqa: BLE001 - older mirrors
+        df = load("pbp", seasons=sorted(set(seasons)))
+        df = df[[c for c in cols if c in df.columns]]
+    return df
+
+
+@dataclass
+class PbpTables:
+    plays: pd.DataFrame            # scrimmage pass/run plays with state buckets + elapsed
+    drives: pd.DataFrame           # one row per drive
+    fg: pd.DataFrame               # field goal attempts
+    fourth: pd.DataFrame           # 4th-down decisions (go / fg / punt)
+    td_extra: dict                 # P(2pt attempt | TD), P(2pt good), P(XP good)
+    games: pd.DataFrame            # one row per game: final regulation scores
+    gaps: pd.DataFrame = None      # last snap of a drive -> next drive's first snap: clock gap + next start field position
+
+
+def _num(df: pd.DataFrame, c: str, default=0.0) -> pd.Series:
+    if c not in df.columns:
+        return pd.Series(default, index=df.index)
+    return pd.to_numeric(df[c], errors="coerce")
+
+
+def prep(pbp: pd.DataFrame) -> PbpTables:
+    """Regular-season, regulation-only tables. See the module docstring for definitions."""
+    p = pbp[pbp["season_type"] == "REG"].copy()
+    p = p[_num(p, "qtr") <= 4]
+    p = p.reset_index(drop=True)
+    p["_row"] = np.arange(len(p))
+    real = p[p["play_type"].isin(REAL_TYPES) & p["posteam"].notna()].copy()
+    real = real.sort_values(["game_id", "_row"], kind="stable")
+    g = real.groupby(["game_id", "fixed_drive"], sort=False)
+    # elapsed to the next real snap of the same drive (same half), NaN for the last play of a drive
+    nxt_gsr = g["game_seconds_remaining"].shift(-1)
+    elapsed = real["game_seconds_remaining"] - nxt_gsr
+    same_half = (real["game_seconds_remaining"] > 1800) == (nxt_gsr > 1800)
+    elapsed = elapsed.where(same_half | nxt_gsr.isna())
+    real["elapsed"] = elapsed
+    real["last_in_drive"] = g["_row"].transform("max") == real["_row"]
+    # gap of the last play of a drive to the first real snap of the NEXT drive of the same game
+    first = real.groupby(["game_id", "fixed_drive"], sort=False).agg(
+        first_gsr=("game_seconds_remaining", "first"), first_yl=("yardline_100", "first")).reset_index()
+    nxt = first.rename(columns={"fixed_drive": "_d", "first_gsr": "next_gsr", "first_yl": "next_yl"})
+    nxt["fixed_drive"] = nxt["_d"] - 1
+    real = real.merge(nxt[["game_id", "fixed_drive", "next_gsr", "next_yl"]], on=["game_id", "fixed_drive"], how="left")
+    gap = real["game_seconds_remaining"] - real["next_gsr"]
+    crosses = (real["game_seconds_remaining"] > 1800) != (real["next_gsr"] > 1800)
+    real["elapsed"] = np.where(real["last_in_drive"], gap.where(~crosses), real["elapsed"])
+    real.loc[real["elapsed"] < 0, "elapsed"] = np.nan
+    real.loc[real["elapsed"] > 120, "elapsed"] = np.nan                                  # clock stoppages the engine does not model
+    real["tb"] = time_bucket(real["qtr"], real["game_seconds_remaining"], real["half_seconds_remaining"])
+    real["sb"] = score_bucket(real["score_differential"].fillna(0))
+
+    two = _num(real, "two_point_attempt") == 1
+    plays = real[real["play_type"].isin(["pass", "run"]) & ~two & real["down"].notna()].copy()
+    plays["is_pass"] = (plays["play_type"] == "pass").astype(int)
+    plays["sack"] = _num(plays, "sack").fillna(0).astype(int)
+    plays["complete"] = _num(plays, "complete_pass").fillna(0).astype(int)
+    plays["intc"] = _num(plays, "interception").fillna(0).astype(int)
+    plays["fumb"] = _num(plays, "fumble_lost").fillna(0).astype(int)
+    plays["ret_td"] = _num(plays, "return_touchdown").fillna(0).astype(int)
+    plays["yards"] = _num(plays, "yards_gained").fillna(0.0)
+    plays["pass_td"] = _num(plays, "pass_touchdown").fillna(0).astype(int)
+    plays["rush_td"] = _num(plays, "rush_touchdown").fillna(0).astype(int)
+    plays["target"] = plays["receiver_player_id"].notna().astype(int)
+    plays["scramble"] = _num(plays, "qb_scramble").fillna(0).astype(int)
+    plays["ytg"] = plays["ydstogo"].astype(float)
+    plays["yl"] = plays["yardline_100"].astype(float)
+    plays["sd"] = plays["score_differential"].astype(float)
+    plays["script"] = script_class(plays["tb"], plays["sb"])
+    plays["hurry"] = hurry_class(plays["tb"], plays["sb"])
+    plays = plays.dropna(subset=["yl", "sd", "ytg"])
+    keep = ["game_id", "season", "week", "posteam", "defteam", "home_team", "fixed_drive", "qtr", "game_seconds_remaining",
+            "half_seconds_remaining", "down", "ytg", "yl", "sd", "tb", "sb", "script", "hurry", "is_pass", "sack", "complete",
+            "intc", "fumb", "ret_td", "yards", "pass_td", "rush_td", "target", "scramble", "elapsed", "last_in_drive",
+            "air_yards", "passer_player_id", "receiver_player_id", "rusher_player_id", "fixed_drive_result"]
+    plays = plays[[c for c in keep if c in plays.columns]].reset_index(drop=True)
+
+    # -- drives -------------------------------------------------------------------------------------------------
+    r2 = real.copy()
+    r2["is_fg"] = (r2["play_type"] == "field_goal").astype(int)
+    d = r2.groupby(["game_id", "fixed_drive"], sort=False).agg(
+        season=("season", "first"), week=("week", "first"), posteam=("posteam", "first"), defteam=("defteam", "first"),
+        result=("fixed_drive_result", "last"), start_yl=("yardline_100", "first"), end_yl=("yardline_100", "last"),
+        n_plays=("play_type", "size"), t0=("game_seconds_remaining", "first"), qtr0=("qtr", "first"),
+        next_yl=("next_yl", "last")).reset_index()
+    d = d.sort_values(["game_id", "fixed_drive"]).reset_index(drop=True)
+
+    # -- end-of-drive gaps (clock between the last snap of a drive and the next drive's first snap) ----------------
+    lastrows = real[real["last_in_drive"]].copy()
+    lastrows["etype"] = lastrows["fixed_drive_result"].map(ETYPE).fillna(-1).astype(int)
+    lastrows["hurry"] = hurry_class(lastrows["tb"], lastrows["sb"])
+    gaps = lastrows[(lastrows["etype"] >= 0)][["etype", "hurry", "elapsed", "yardline_100", "next_yl"]].copy()
+    gaps = gaps.rename(columns={"yardline_100": "end_yl"}).dropna(subset=["elapsed"]).reset_index(drop=True)
+
+    # -- field goals -----------------------------------------------------------------------------------------------
+    fg = real[real["play_type"] == "field_goal"].copy()
+    fg["made"] = (fg["field_goal_result"] == "made").astype(int)
+    fg = fg.dropna(subset=["kick_distance"])[["season", "kick_distance", "made", "yardline_100"]].reset_index(drop=True)
+
+    # -- 4th-down decisions ----------------------------------------------------------------------------------------
+    f4 = real[(real["down"] == 4) & real["play_type"].isin(["pass", "run", "punt", "field_goal"]) &
+              ~(_num(real, "two_point_attempt") == 1)].copy()
+    f4["choice"] = f4["play_type"].map({"pass": 0, "run": 0, "field_goal": 1, "punt": 2})
+    f4 = f4.dropna(subset=["yardline_100", "ydstogo", "score_differential"])[
+        ["season", "yardline_100", "ydstogo", "score_differential", "qtr", "game_seconds_remaining", "half_seconds_remaining",
+         "tb", "sb", "choice"]].reset_index(drop=True)
+
+    # -- touchdown conversions -------------------------------------------------------------------------------------
+    xp = p[p["play_type"] == "extra_point"]
+    tp = p[(_num(p, "two_point_attempt") == 1)]
+    n_xp, n_tp = max(len(xp), 1), len(tp)
+    td_extra = {"p_two_attempt": n_tp / max(n_tp + n_xp, 1),
+                "p_xp_good": float((xp["extra_point_result"] == "good").mean()) if len(xp) else 0.94,
+                "p_two_good": float((tp["two_point_conv_result"] == "success").mean()) if n_tp else 0.48}
+
+    # -- regulation scoreboard (score at the last snap of regulation, plus nothing after) --------------------------
+    last_play = p.dropna(subset=["total_home_score"]).groupby("game_id").tail(1)
+    games = last_play[["game_id", "season", "week", "home_team", "away_team", "total_home_score", "total_away_score"]].rename(
+        columns={"total_home_score": "home_score_reg", "total_away_score": "away_score_reg"})
+    return PbpTables(plays=plays, drives=d, fg=fg, fourth=f4, td_extra=td_extra, games=games.reset_index(drop=True),
+                     gaps=gaps)
```

#### nfl/sim/ratings.py (+390/-0)

```diff
diff --git a/nfl/sim/ratings.py b/nfl/sim/ratings.py
new file mode 100644
index 0000000..253bddf
--- /dev/null
+++ b/nfl/sim/ratings.py
@@ -0,0 +1,390 @@
+"""As-of inputs of the simulator: team rating deltas and player usage shares.
+
+Both are computed only from games strictly BEFORE the game being simulated (ordered by season, week), never from its
+outcome. The roster of a simulated game (which skill players are active) is an explicit input -- the same information as the
+pre-game inactive list; usage within it comes from history.
+
+Team ratings (offence and defence, per metric): exponentially weighted (half-life `HALF_LIFE_GAMES` team games, carried over
+the off-season at `OFFSEASON_CARRY`) numerator / denominator sums per team, shrunk toward the AS-OF league rate with a
+pseudo-count k estimated empirically from the between-team variance of team-season rates (method of moments, training
+seasons only):
+
+    sack, interception, completion   logit scale (shift = logit(team) - logit(fitted league))
+    yards per completion, per carry, seconds per play   ratio scale
+    pass-rate-over-expected          Newton step on the call model's residuals
+
+Player usage: EWM target / carry / attempt shares among the ACTIVE skill players, shrunk toward positional priors for players
+with little history, plus shrunk catch-rate and yards-per-reception / per-carry factors, each re-centred so the team-level
+numbers keep coming from the team ratings and the players only redistribute them.
+"""
+from __future__ import annotations
+
+import math
+from dataclasses import dataclass, field
+from typing import Optional
+
+import numpy as np
+import pandas as pd
+
+from nfl.props import env_adjust as EA
+from nfl.sim import engine as E
+from nfl.sim import fit as F
+
+HALF_LIFE_GAMES = 8.0
+OFFSEASON_CARRY = 0.7
+PLAYER_HALF_LIFE = 6.0
+ROLE_TARGETS = 4.0
+ROLE_CARRIES = 8.0
+QB_DECAY = 0.5 ** (1.0 / 3.0)
+QB_FLOOR = 0.5 ** 3 * 0.9        # on the CUBED scale: a QB under ~0.97 x half the leader's per-game attempts is a backup
+LOGIT_METRICS = ("sack", "int", "cmp")
+RATIO_METRICS = ("ypcmp", "ypr", "pace")
+METRICS = LOGIT_METRICS + RATIO_METRICS + ("proe",)
+K_BOUNDS = (10.0, 20000.0)
+
+
+def _lg(p):
+    p = min(max(float(p), 1e-6), 1 - 1e-6)
+    return math.log(p / (1 - p))
+
+
+# -- team-game table ---------------------------------------------------------------------------------------------------
+def team_game_table(plays: pd.DataFrame, P: "F.SimParams") -> tuple:
+    """(off, def) frames indexed by (game_id, team) with `<metric>_n` / `<metric>_d` columns plus season / week."""
+    pl = plays.copy()
+    ph = F.sigmoid(E.call_logit(P, pl["down"], pl["ytg"], pl["yl"], pl["tb"], pl["sb"]))
+    isp = pl["is_pass"].to_numpy() == 1
+    sack = pl["sack"].to_numpy() == 1
+    thr = isp & ~sack
+    cmpl = pl["complete"].to_numpy() == 1
+    pace_ok = (pl["hurry"].to_numpy() == 0) & pl["elapsed"].notna().to_numpy() & (pl["last_in_drive"].to_numpy() == False)   # noqa: E712
+    el = pl["elapsed"].fillna(0.0).to_numpy()
+    yds = pl["yards"].to_numpy()
+    cols = {
+        "sack_n": (isp & sack).astype(float), "sack_d": isp.astype(float),
+        "int_n": (thr & (pl["intc"].to_numpy() == 1)).astype(float), "int_d": thr.astype(float),
+        "cmp_n": (thr & cmpl).astype(float), "cmp_d": thr.astype(float),
+        "ypcmp_n": np.where(isp & cmpl, yds, 0.0), "ypcmp_d": (isp & cmpl).astype(float),
+        "ypr_n": np.where(~isp, yds, 0.0), "ypr_d": (~isp).astype(float),
+        "pace_n": np.where(pace_ok, el, 0.0), "pace_d": pace_ok.astype(float),
+        "proe_n": pl["is_pass"].to_numpy() - ph, "proe_d": ph * (1 - ph),
+    }
+    base = pl[["game_id", "season", "week"]].copy()
+    for k, v in cols.items():
+        base[k] = v
+    out = []
+    for side in ("posteam", "defteam"):
+        b = base.copy()
+        b["team"] = pl[side].map(EA.canon)
+        g = b.groupby(["game_id", "team"], sort=False).agg(
+            season=("season", "first"), week=("week", "first"), **{k: (k, "sum") for k in cols}).reset_index()
+        out.append(g)
+    return out[0], out[1]
+
+
+def estimate_k(tab: pd.DataFrame, league: dict, plays: pd.DataFrame) -> dict:
+    """Pseudo-counts by method of moments from team-season rates (see module docstring)."""
+    ts = tab.groupby(["team", "season"]).sum(numeric_only=True)
+    ks = {}
+    pas = plays[plays["is_pass"] == 1]
+    unit_var = {"ypcmp": float(pas.loc[pas["complete"] == 1, "yards"].var()), "ypr": float(plays.loc[plays["is_pass"] == 0, "yards"].var()),
+                "pace": float(plays.loc[(plays["hurry"] == 0) & plays["elapsed"].notna(), "elapsed"].var())}
+    for m in METRICS:
+        n, d = ts[f"{m}_n"].to_numpy(), ts[f"{m}_d"].to_numpy()
+        ok = d > 50
+        if m == "proe":
+            r = n[ok] / d[ok]
+            tau2 = max(float(np.var(r, ddof=1) - np.mean(1.0 / d[ok])), 1e-5)
+            ks[m] = 1.0 / tau2
+            continue
+        r = n[ok] / d[ok]
+        if m in LOGIT_METRICS:
+            p = league[m]
+            sv = p * (1 - p)
+            tau2 = max(float(np.var(r, ddof=1) - np.mean(sv / d[ok])), 1e-9)
+            ks[m] = sv / tau2
+        else:
+            sv = unit_var[m]
+            tau2 = max(float(np.var(r, ddof=1) - np.mean(sv / d[ok])), 1e-9)
+            ks[m] = sv / tau2
+    return {m: float(min(max(v, K_BOUNDS[0]), K_BOUNDS[1])) for m, v in ks.items()}
+
+
+# -- as-of EWM states --------------------------------------------------------------------------------------------------
+def _states(tab: pd.DataFrame) -> dict:
+    """{(game_id, team): {metric_n / metric_d: decayed sum BEFORE the game}} with per-game decay and off-season carry."""
+    lam = 0.5 ** (1.0 / HALF_LIFE_GAMES)
+    cols = [c for c in tab.columns if c.endswith("_n") or c.endswith("_d")]
+    out = {}
+    for team, g in tab.sort_values(["season", "week"], kind="stable").groupby("team", sort=False):
+        acc = {c: 0.0 for c in cols}
+        last_season = None
+        for r in g.itertuples(index=False):
+            d = r._asdict()
+            if last_season is not None and d["season"] != last_season:
+                acc = {c: v * OFFSEASON_CARRY for c, v in acc.items()}
+            last_season = d["season"]
+            out[(d["game_id"], team)] = dict(acc)
+            acc = {c: acc[c] * lam + float(d[c]) for c in cols}
+    return out
+
+
+def _league_states(tab: pd.DataFrame) -> dict:
+    """{(season, week): decayed league sums before that week} (one decay step per week, off-season carry)."""
+    lam = 0.5 ** (1.0 / HALF_LIFE_GAMES)
+    cols = [c for c in tab.columns if c.endswith("_n") or c.endswith("_d")]
+    wk = tab.groupby(["season", "week"])[cols].sum().sort_index()
+    acc = {c: 0.0 for c in cols}
+    last_season = None
+    out = {}
+    for (s, w), r in wk.iterrows():
+        if last_season is not None and s != last_season:
+            acc = {c: v * OFFSEASON_CARRY for c, v in acc.items()}
+        last_season = s
+        out[(int(s), int(w))] = dict(acc)
+        acc = {c: acc[c] * lam + float(r[c]) for c in cols}
+    return out
+
+
+def league_targets(plays: pd.DataFrame, games: pd.DataFrame) -> dict:
+    """{(season, week): (points, plays) per team-game of the league as-of that week} -- the same decay / off-season carry as
+    the team states, from games strictly before the week. The simulator is calibrated to these each week so a league that
+    scores more (or runs faster) than the training seasons is tracked from results already played."""
+    lam = 0.5 ** (1.0 / HALF_LIFE_GAMES)
+    gw = games.assign(pts=games["home_score_reg"] + games["away_score_reg"]).groupby(["season", "week"]).agg(
+        pts=("pts", "sum"), ng=("game_id", "count"))
+    pw = plays.groupby(["season", "week"]).size().rename("plays")
+    tab = gw.join(pw, how="inner").sort_index()
+    acc = {"pts": 0.0, "tg": 0.0, "plays": 0.0}
+    last = None
+    out = {}
+    for (s, w), r in tab.iterrows():
+        if last is not None and s != last:
+            acc = {k: v * OFFSEASON_CARRY for k, v in acc.items()}
+        last = s
+        if acc["tg"] > 0:
+            out[(int(s), int(w))] = (acc["pts"] / acc["tg"], acc["plays"] / acc["tg"])
+        acc = {"pts": acc["pts"] * lam + float(r["pts"]), "tg": acc["tg"] * lam + 2.0 * float(r["ng"]),
+               "plays": acc["plays"] * lam + float(r["plays"])}
+    return out
+
+
+@dataclass
+class TeamRatings:
+    P: "F.SimParams"
+    off_state: dict
+    def_state: dict
+    league_state: dict
+    k_off: dict
+    k_def: dict
+    game_week: dict = field(default_factory=dict)       # game_id -> (season, week)
+
+    def league_adjust(self, season: int, week: int) -> dict:
+        """The league-average OFFENCE adjustment as-of a week (what an average team gets relative to the fitted league)."""
+        L = self.league_state.get((int(season), int(week)))
+        off = dict(E.NEUTRAL_OFF)
+        if L is None:
+            return off
+        lg = self.P.league
+        for m in LOGIT_METRICS:
+            if L[f"{m}_d"] > 0:
+                off[m] = _lg(L[f"{m}_n"] / L[f"{m}_d"]) - _lg(lg[m])
+        for m in RATIO_METRICS:
+            if L[f"{m}_d"] > 0:
+                off[m] = (L[f"{m}_n"] / L[f"{m}_d"]) / lg[m]
+        off["proe"] = L["proe_n"] / L["proe_d"] if L["proe_d"] > 0 else 0.0
+        return off
+
+    def adjustments(self, game_id: str, team: str, season: int, week: int) -> tuple:
+        """(off, deff) dicts for `team` going into `game_id` (state strictly before the game)."""
+        L = self.league_state.get((int(season), int(week)))
+        so = self.off_state.get((game_id, team))
+        sd = self.def_state.get((game_id, team))
+        if L is None or so is None or sd is None:
+            return dict(E.NEUTRAL_OFF), dict(E.NEUTRAL_OFF)
+        lg = self.P.league
+
+        def rate(m, state, k):
+            n, d = state[f"{m}_n"], state[f"{m}_d"]
+            ln, ld = L[f"{m}_n"], L[f"{m}_d"]
+            lrate = ln / ld if ld > 0 else lg[m]
+            return (n + k * lrate) / (d + k), lrate
+
+        off, deff = dict(E.NEUTRAL_OFF), dict(E.NEUTRAL_OFF)
+        for m in LOGIT_METRICS:
+            ro, _ = rate(m, so, self.k_off[m])
+            rd, lrate = rate(m, sd, self.k_def[m])
+            off[m] = _lg(ro) - _lg(lg[m])
+            deff[m] = _lg(rd) - _lg(lrate)
+        for m in RATIO_METRICS:
+            ro, _ = rate(m, so, self.k_off[m])
+            rd, lrate = rate(m, sd, self.k_def[m])
+            off[m] = ro / lg[m]
+            deff[m] = rd / lrate
+        dl = L["proe_n"] / L["proe_d"] if L["proe_d"] > 0 else 0.0
+        off["proe"] = (so["proe_n"] + self.k_off["proe"] * dl) / (so["proe_d"] + self.k_off["proe"])
+        deff["proe"] = (sd["proe_n"] + self.k_def["proe"] * dl) / (sd["proe_d"] + self.k_def["proe"]) - dl
+        return off, deff
+
+
+def build_ratings(plays: pd.DataFrame, P: "F.SimParams", k_seasons: Optional[list] = None) -> TeamRatings:
+    """`plays` = every scrimmage play up to and including the evaluated season; `k_seasons` = the seasons the pseudo-counts are
+    estimated on (the TRAINING seasons only)."""
+    toff, tdef = team_game_table(plays, P)
+    kp = plays if k_seasons is None else plays[plays["season"].isin(k_seasons)]
+    koff = estimate_k(toff[toff["season"].isin(k_seasons)] if k_seasons else toff, P.league, kp)
+    kdef = estimate_k(tdef[tdef["season"].isin(k_seasons)] if k_seasons else tdef, P.league, kp)
+    lg_tab = toff                                        # league sums: every play appears once on the offence side
+    return TeamRatings(P=P, off_state=_states(toff), def_state=_states(tdef), league_state=_league_states(lg_tab), k_off=koff,
+                       k_def=kdef, game_week=dict(zip(toff["game_id"], zip(toff["season"], toff["week"]))))
+
+
+# -- player usage ------------------------------------------------------------------------------------------------------
+SKILL = ("QB", "RB", "FB", "WR", "TE")
+POS_GROUP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}
+
+
+class UsageStore:
+    """Per-player game logs (player_stats shaped like engine_eval.load_player_logs) with as-of EWM usage."""
+
+    COLS = ("targets", "receptions", "receiving_yards", "carries", "rushing_yards", "attempts")
+
+    def __init__(self, logs: pd.DataFrame, prior_before: int):
+        df = logs[logs["position"].isin(SKILL)].copy()
+        for c in self.COLS:
+            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
+        df = df.sort_values("_sort", kind="stable")
+        self.by_pid = {pid: (g["_sort"].to_numpy(), g[list(self.COLS)].to_numpy(dtype=float))
+                       for pid, g in df.groupby("player_id", sort=False)}
+        self.pos_of = df.groupby("player_id")["position"].last().to_dict()
+        # positional priors from first appearances before `prior_before` (training data only)
+        d = df[df["_sort"] < prior_before].copy()
+        d["app"] = d.groupby("player_id").cumcount()
+        first = d[d["app"] < 3]
+        self.prior = {}
+        for pos, g in first.groupby(first["position"].map(POS_GROUP)):
+            self.prior[pos] = {c: float(g[c].mean()) for c in self.COLS}
+        allp = d.groupby(d["position"].map(POS_GROUP))
+        tot_tg = float(d["targets"].sum())
+        self.league_cr = float(d["receptions"].sum() / max(tot_tg, 1.0))
+        self.league_ypr = float(d["receiving_yards"].sum() / max(d["receptions"].sum(), 1.0))
+        self.league_ypc = float(d["rushing_yards"].sum() / max(d["carries"].sum(), 1.0))
+        self.pos_cr, self.pos_ypr, self.pos_ypc = {}, {}, {}
+        for pos, g in allp:
+            self.pos_cr[pos] = float(g["receptions"].sum() / max(g["targets"].sum(), 1.0))
+            self.pos_ypr[pos] = float(g["receiving_yards"].sum() / max(g["receptions"].sum(), 1.0))
+            self.pos_ypc[pos] = float(g["rushing_yards"].sum() / max(g["carries"].sum(), 1.0))
+
+    def asof(self, pid: str, t: int) -> Optional[np.ndarray]:
+        h = self.by_pid.get(pid)
+        if h is None:
+            return None
+        n = int(np.searchsorted(h[0], t, side="left"))
+        return h[1][:n] if n else None
+
+
+def build_players(rows: pd.DataFrame, store: UsageStore, t: int, window: Optional[list] = None, n0: float = 0.5,
+                  k_cr: float = 25.0, k_y: float = 20.0, newcomer_scale: float = 0.5) -> list:
+    """PlayerSpecs for one team-game from the ACTIVE skill players' rows (id / name / position only are read).
+
+    Usage is per TEAM GAME, availability-adjusted: over the team's last games (most recent first, `window` =
+    [(sort_key, {player ids unavailable that week})]) a player contributes his stat line when he has one, a ZERO when he was
+    healthy but did not record anything, and nothing when he was reported Out / Doubtful that week. Backups who only
+    appear in garbage time therefore carry a small share instead of a per-appearance average. Without a window the
+    player's own appearances are used (tests)."""
+    lam = 0.5 ** (1.0 / PLAYER_HALF_LIFE)
+    ix = {c: i for i, c in enumerate(store.COLS)}
+    out = []
+    for r in rows.itertuples(index=False):
+        pos = POS_GROUP.get(r.position)
+        if pos is None:
+            continue
+        pri = store.prior.get(pos, {c: 0.0 for c in store.COLS})
+        h = store.asof(r.player_id, t)
+        # appearances only: catch rate / yards per reception / per carry (ratios do not need the zeros)
+        if h is None:
+            app = np.zeros(len(store.COLS))
+        else:
+            wa = lam ** np.arange(len(h))[::-1]
+            app = (wa[:, None] * h).sum(0)
+        if window is None:
+            sums = app
+            wsum = 0.0 if h is None else float(wa.sum())
+        else:
+            sums, wsum = np.zeros(len(store.COLS)), 0.0
+            hs = store.by_pid.get(r.player_id)
+            for age, (sort_j, unavail) in enumerate(window):
+                if r.player_id in unavail:
+                    continue
+                w = lam ** age
+                wsum += w
+                if hs is not None:
+                    i = int(np.searchsorted(hs[0], sort_j, side="left"))
+                    if i < len(hs[0]) and hs[0][i] == sort_j:
+                        sums = sums + w * hs[1][i]
+        scale = newcomer_scale
+        tg = (sums[ix["targets"]] + n0 * scale * pri["targets"]) / (wsum + n0)
+        ca = (sums[ix["carries"]] + n0 * scale * pri["carries"]) / (wsum + n0)
+        at = (sums[ix["attempts"]] + n0 * scale * (pri["attempts"] if pos == "QB" else 0.0)) / (wsum + n0)
+        if window is not None:
+            # a ROLE-HOLDER (per appearance >= ROLE_TARGETS targets / ROLE_CARRIES carries over the team's recent games) who is in the
+            # as-of active set is credited at his per-appearance usage: zero-filling the games a starter missed to injury would
+            # otherwise erase him on return. Appearances older than the window do not count (a QB who last started years ago is not
+            # a starter now).
+            hs = store.by_pid.get(r.player_id)
+            tgw, caw, atw, w_in, w_qb = 0.0, 0.0, 0.0, 0.0, 0.0
+            qsum = 0.0
+            qw_all = 0.0
+            if hs is not None:
+                for age, (sort_j, unavail) in enumerate(window):
+                    if r.player_id in unavail:
+                        continue
+                    wq_ = QB_DECAY ** age
+                    qw_all += wq_
+                    i = int(np.searchsorted(hs[0], sort_j, side="left"))
+                    if i < len(hs[0]) and hs[0][i] == sort_j:
+                        w = lam ** age
+                        w_in += w
+                        tgw += w * hs[1][i][ix["targets"]]
+                        caw += w * hs[1][i][ix["carries"]]
+                        qsum += wq_ * hs[1][i][ix["attempts"]]
+            if w_in > 0:
+                tg_app, ca_app = tgw / w_in, caw / w_in
+                if tg_app >= ROLE_TARGETS:
+                    tg = tg_app
+                if ca_app >= ROLE_CARRIES:
+                    ca = ca_app
+                if pos == "QB":
+                    at = float((qsum / max(qw_all, 1e-9)) ** 3)       # the QB role is exclusive: cube the recent per-game attempts
+            elif pos == "QB":
+                at = 1.0                                                                  # no recent appearance: a nominal weight
+        rec_s, tg_s = app[ix["receptions"]], app[ix["targets"]]
+        cr = (rec_s + k_cr * store.pos_cr.get(pos, store.league_cr)) / (tg_s + k_cr)
+        ypr = (app[ix["receiving_yards"]] + k_y * store.pos_ypr.get(pos, store.league_ypr)) / (rec_s + k_y)
+        ypc = (app[ix["rushing_yards"]] + k_y * 2.0 * store.pos_ypc.get(pos, store.league_ypc)) / (app[ix["carries"]] + k_y * 2.0)
+        out.append(E.PlayerSpec(pid=r.player_id, name=getattr(r, "player_display_name", ""), pos=pos,
+                                att_w=float(at) if pos == "QB" else 0.0, tgt_w=float(max(tg, 0.0)) if pos != "QB" or tg > 0 else 0.0,
+                                car_w=float(max(ca, 0.0)),
+                                cr_shift=_lg(cr) - _lg(store.league_cr), ypr_f=float(ypr / store.league_ypr),
+                                ypc_f=float(ypc / store.league_ypc)))
+    if not out:
+        return out
+    # the QB role is (nearly) exclusive: a quarterback whose recent attempt rate is under QB_FLOOR of the leader's takes none
+    qmax = max([p.att_w for p in out if p.pos == "QB"], default=0.0)
+    for p in out:
+        if p.pos == "QB" and qmax > 0 and p.att_w < QB_FLOOR * qmax:
+            p.att_w = 0.0
+    # re-centre the player effects on their usage weights so the team-level rates stay with the team ratings
+    tw = np.array([p.tgt_w for p in out])
+    if tw.sum() > 0:
+        m_cr = float(np.sum(tw * np.array([p.cr_shift for p in out])) / tw.sum())
+        m_yp = float(np.sum(tw * np.array([p.ypr_f for p in out])) / tw.sum())
+        for p in out:
+            p.cr_shift -= m_cr
+            p.ypr_f /= m_yp
+    cw = np.array([p.car_w for p in out])
+    if cw.sum() > 0:
+        m_yc = float(np.sum(cw * np.array([p.ypc_f for p in out])) / cw.sum())
+        for p in out:
+            p.ypc_f /= m_yc
+    return out
```

#### nfl/sim/script_state.py (+181/-0)

```diff
diff --git a/nfl/sim/script_state.py b/nfl/sim/script_state.py
new file mode 100644
index 0000000..8ec8cf7
--- /dev/null
+++ b/nfl/sim/script_state.py
@@ -0,0 +1,181 @@
+"""MEASURE how an NFL offence's play calling and efficiency respond to the score and the clock (nothing here is assumed).
+
+    python -m nfl.sim.script_state --seasons 2018-2025 [--out table.md]
+
+The drive-simulator's premise is that trailing teams pass more and leading teams run more as the game state evolves. The paper
+this work started from put the response at "trailing teams pass 12-16% more". This module measures it from nflverse pbp:
+
+  expected pass rate   a logistic model of P(pass) on down, distance and field position ONLY (no score, no clock), i.e. what
+                       the situation alone calls for
+  PROE                 pass rate over expected = observed - expected, per (clock state x score state) cell
+  relative response    pass rate of a trailing state / pass rate of the matching leading state - 1, with a game-clustered bootstrap
+                       interval (plays inside one game are not independent)
+  efficiency           completion %, yards per attempt, sack % and yards per carry by script class, so the simulator knows
+                       whether a changed play mix also changes what each play yields
+
+Plays are regular-season regulation scrimmage runs and passes (sacks count as passes), exactly the simulator's fitting set.
+"""
+from __future__ import annotations
+
+import argparse
+import sys
+from typing import Optional
+
+import numpy as np
+import pandas as pd
+
+from nfl.sim import fit as F
+from nfl.sim import pbp_prep as PP
+
+
+def expected_pass(plays: pd.DataFrame, neutral_w: Optional[np.ndarray] = None) -> np.ndarray:
+    """P(pass) from the situation alone. Fits the neutral model on `plays` itself unless weights are supplied."""
+    X = F.call_design(plays["down"], plays["ytg"], plays["yl"])
+    if neutral_w is None:
+        neutral_w = F.fit_logistic(X, plays["is_pass"].to_numpy(float), 2.0)
+    return F.sigmoid(X @ neutral_w)
+
+
+def cell_table(plays: pd.DataFrame) -> pd.DataFrame:
+    pl = plays.copy()
+    pl["exp"] = expected_pass(pl)
+    g = pl.groupby(["tb", "sb"]).agg(n=("is_pass", "size"), pass_rate=("is_pass", "mean"), expected=("exp", "mean")).reset_index()
+    g["proe"] = g["pass_rate"] - g["expected"]
+    return g
+
+
+def _rate(pl: pd.DataFrame, mask) -> tuple:
+    m = mask(pl)
+    if not m.any():
+        return float("nan"), float("nan"), 0
+    return float(pl.loc[m, "is_pass"].mean()), float(pl.loc[m, "exp"].mean()), int(m.sum())
+
+
+# contrasts: (label, trailing mask, leading mask)
+CONTRASTS = [
+    ("2nd half, down 9+ vs up 9+", lambda d: (d["tb"] >= 4) & (d["sd"] <= -9), lambda d: (d["tb"] >= 4) & (d["sd"] >= 9)),
+    ("2nd half, down 1-8 vs up 1-8", lambda d: (d["tb"] >= 4) & d["sd"].between(-8, -1), lambda d: (d["tb"] >= 4) & d["sd"].between(1, 8)),
+    ("Q4, down 1-8 vs up 1-8", lambda d: (d["tb"] >= 5) & d["sd"].between(-8, -1), lambda d: (d["tb"] >= 5) & d["sd"].between(1, 8)),
+    ("Q4 last 10 min, down 1-8 vs up 1-8", lambda d: (d["tb"] >= 6) & d["sd"].between(-8, -1), lambda d: (d["tb"] >= 6) & d["sd"].between(1, 8)),
+    ("Q4, down 9+ vs up 9+", lambda d: (d["tb"] >= 5) & (d["sd"] <= -9), lambda d: (d["tb"] >= 5) & (d["sd"] >= 9)),
+    ("1st half, down 1-8 vs up 1-8", lambda d: (d["tb"] <= 3) & d["sd"].between(-8, -1), lambda d: (d["tb"] <= 3) & d["sd"].between(1, 8)),
+    ("1st half, down 9+ vs up 9+", lambda d: (d["tb"] <= 3) & (d["sd"] <= -9), lambda d: (d["tb"] <= 3) & (d["sd"] >= 9)),
+    ("all plays, down 1-8 vs up 1-8", lambda d: d["sd"].between(-8, -1), lambda d: d["sd"].between(1, 8)),
+]
+
+
+def _contrast_stats(pl: pd.DataFrame, trail, lead) -> dict:
+    pt, et, nt = _rate(pl, trail)
+    pb, eb, nb = _rate(pl, lead)
+    return {"n_trail": nt, "n_lead": nb, "pass_trail": pt, "pass_lead": pb, "rel_raw": pt / pb - 1.0,
+            "exp_trail": et, "exp_lead": eb, "rel_vs_expected": (pt / et) / (pb / eb) - 1.0,
+            "proe_gap": (pt - et) - (pb - eb)}
+
+
+def contrasts(plays: pd.DataFrame, n_boot: int = 300, seed: int = 0) -> pd.DataFrame:
+    """Relative pass-rate responses with a game-clustered bootstrap 95% interval (resampling whole games)."""
+    pl = plays.copy()
+    pl["exp"] = expected_pass(pl)
+    rng = np.random.default_rng(seed)
+    gid, games = pd.factorize(pl["game_id"])
+    out = []
+    for label, trail, lead in CONTRASTS:
+        base = _contrast_stats(pl, trail, lead)
+        # per-game sufficient statistics (n, passes, expected passes) of both sides, then resample whole games
+        agg = []
+        for mask in (trail(pl).to_numpy(), lead(pl).to_numpy()):
+            agg.append(np.column_stack([np.bincount(gid[mask], minlength=len(games)),
+                                        np.bincount(gid[mask], weights=pl["is_pass"].to_numpy()[mask], minlength=len(games)),
+                                        np.bincount(gid[mask], weights=pl["exp"].to_numpy()[mask], minlength=len(games))]))
+        boots_raw, boots_exp = [], []
+        for _ in range(n_boot):
+            pick = rng.integers(0, len(games), size=len(games))
+            (nt, pt, et), (nb, pb, eb) = [a[pick].sum(0) for a in agg]
+            boots_raw.append((pt / nt) / (pb / nb) - 1.0)
+            boots_exp.append(((pt / et)) / ((pb / eb)) - 1.0)
+        base["label"] = label
+        base["raw_lo"], base["raw_hi"] = np.percentile(boots_raw, [2.5, 97.5])
+        base["exp_lo"], base["exp_hi"] = np.percentile(boots_exp, [2.5, 97.5])
+        out.append(base)
+    return pd.DataFrame(out)
+
+
+def efficiency_by_script(plays: pd.DataFrame) -> pd.DataFrame:
+    pl = plays.copy()
+    rows = []
+    for k, name in enumerate(["normal", "chasing (down 9+, 2nd half)", "milking (up 9+, 2nd half)"]):
+        d = pl[pl["script"] == k]
+        pas, thr = d[d["is_pass"] == 1], d[(d["is_pass"] == 1) & (d["sack"] == 0)]
+        run = d[d["is_pass"] == 0]
+        rows.append({"script": name, "plays": len(d), "pass_rate": d["is_pass"].mean(),
+                     "cmp_pct": thr["complete"].mean(), "yds_per_att": thr["yards"].mean(),
+                     "sack_pct": pas["sack"].mean(), "int_pct": thr["intc"].mean(), "ypc": run["yards"].mean()})
+    return pd.DataFrame(rows)
+
+
+def team_game_pass_attempts(plays: pd.DataFrame) -> dict:
+    """Per team-game: pass attempts and the largest deficit / lead faced after halftime (a coarse game-level view)."""
+    pl = plays[plays["tb"] >= 4]
+    g = pl.groupby(["game_id", "posteam"]).agg(att=("is_pass", "sum"), n=("is_pass", "size"), min_sd=("sd", "min"),
+                                               mean_sd=("sd", "mean")).reset_index()
+    g["rate"] = g["att"] / g["n"]
+    trail = g[g["mean_sd"] <= -4]
+    lead = g[g["mean_sd"] >= 4]
+    return {"trail_games": len(trail), "lead_games": len(lead), "trail_rate": float(trail["att"].sum() / trail["n"].sum()),
+            "lead_rate": float(lead["att"].sum() / lead["n"].sum()),
+            "trail_att_per_game": float(trail["att"].mean()), "lead_att_per_game": float(lead["att"].mean())}
+
+
+def render(plays: pd.DataFrame, n_boot: int = 300) -> str:
+    L = []
+    cells = cell_table(plays)
+    L.append("### Pass rate over expected (PROE) by clock state x score state (offence's lead)\n")
+    piv = cells.pivot(index="tb", columns="sb", values="proe")
+    piv.index = [PP.TB_NAMES[i] for i in piv.index]
+    piv.columns = [PP.SB_NAMES[i] for i in piv.columns]
+    L.append("| clock \\ score | " + " | ".join(piv.columns) + " |")
+    L.append("|---|" + "---:|" * len(piv.columns))
+    for idx, row in piv.iterrows():
+        L.append(f"| {idx} | " + " | ".join(f"{v * 100:+.1f}" if v == v else "" for v in row) + " |")
+    L.append("\n(percentage points of pass rate above what down / distance / field position alone predict)\n")
+    ct = contrasts(plays, n_boot=n_boot)
+    L.append("### Relative pass-rate response, trailing vs leading (game-clustered bootstrap 95% CI)\n")
+    L.append("| contrast | n trail / lead | pass % trail / lead | raw relative | CI | vs-expected relative | CI |")
+    L.append("|---|---|---|---:|---|---:|---|")
+    for r in ct.itertuples():
+        L.append(f"| {r.label} | {r.n_trail:,} / {r.n_lead:,} | {r.pass_trail * 100:.1f} / {r.pass_lead * 100:.1f} | "
+                 f"{r.rel_raw * 100:+.1f}% | [{r.raw_lo * 100:+.1f}, {r.raw_hi * 100:+.1f}] | {r.rel_vs_expected * 100:+.1f}% | "
+                 f"[{r.exp_lo * 100:+.1f}, {r.exp_hi * 100:+.1f}] |")
+    L.append("\n### Efficiency by script class\n")
+    e = efficiency_by_script(plays)
+    L.append("| script | plays | pass % | cmp % | yds/att | sack % | int % | ypc |")
+    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
+    for r in e.itertuples():
+        L.append(f"| {r.script} | {r.plays:,} | {r.pass_rate * 100:.1f} | {r.cmp_pct * 100:.1f} | {r.yds_per_att:.2f} | "
+                 f"{r.sack_pct * 100:.1f} | {r.int_pct * 100:.2f} | {r.ypc:.2f} |")
+    tg = team_game_pass_attempts(plays)
+    L.append(f"\nTeam-game view (second half, mean lead <= -4 vs >= +4): pass rate {tg['trail_rate'] * 100:.1f}% vs {tg['lead_rate'] * 100:.1f}% "
+             f"({tg['trail_rate'] / tg['lead_rate'] - 1:+.1%}); second-half attempts per team-game {tg['trail_att_per_game']:.1f} vs "
+             f"{tg['lead_att_per_game']:.1f} ({tg['trail_games']:,} / {tg['lead_games']:,} team-games).")
+    return "\n".join(L) + "\n"
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
+    ap.add_argument("--seasons", default="2018-2025")
+    ap.add_argument("--boot", type=int, default=300)
+    ap.add_argument("--out")
+    a = ap.parse_args(argv)
+    lo, _, hi = a.seasons.partition("-")
+    seasons = list(range(int(lo), int(hi or lo) + 1))
+    t = PP.prep(PP.load_pbp(seasons))
+    txt = render(t.plays, a.boot)
+    print(txt)
+    if a.out:
+        with open(a.out, "w") as fh:
+            fh.write(txt)
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
```

#### tests/test_nfl_sim.py (+357/-0)

```diff
diff --git a/tests/test_nfl_sim.py b/tests/test_nfl_sim.py
new file mode 100644
index 0000000..d0cf84a
--- /dev/null
+++ b/tests/test_nfl_sim.py
@@ -0,0 +1,357 @@
+"""Offline tests for the NFL drive simulator (nfl/sim): fitting, mechanics, joint structure and leakage."""
+import math
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from nfl.sim import engine as E
+from nfl.sim import evaluate as EV
+from nfl.sim import fit as F
+from nfl.sim import pbp_prep as PP
+from nfl.sim import ratings as RT
+from nfl.sim import script_state as SS
+
+
+# -- a small synthetic play-by-play with the real columns --------------------------------------------------------------
+def synth_pbp(seasons=(2020, 2021), games=40, seed=0, trailing_boost=0.20):
+    """Random drives with a built-in score-state response: the pass probability rises by `trailing_boost` when the offence
+    trails by 9+ in the second half."""
+    rng = np.random.default_rng(seed)
+    rows = []
+    for s in seasons:
+        for gi in range(games):
+            gid = f"{s}_{gi + 1:02d}_AAA_BBB_{gi}"
+            home, away = ("AAA", "BBB") if gi % 2 else ("BBB", "AAA")
+            gsr, score = 3600.0, {home: 0, away: 0}
+            off = home
+            for drive in range(1, 25):
+                if gsr <= 0:
+                    break
+                res = rng.choice(["Touchdown", "Field goal", "Punt", "Turnover", "Turnover on downs", "Missed field goal"],
+                                 p=[.22, .15, .36, .12, .08, .07])
+                yl, down, ytg = float(rng.integers(55, 90)), 1, 10.0
+                n = int(rng.integers(3, 9))
+                for k in range(n):
+                    last = k == n - 1
+                    qtr = 1 if gsr > 2700 else 2 if gsr > 1800 else 3 if gsr > 900 else 4
+                    hsr = gsr - 1800 if gsr > 1800 else gsr
+                    sd = score[off] - score[home if off == away else away]
+                    p_pass = 0.58 + (trailing_boost if (sd <= -9 and gsr < 1800) else 0.0)
+                    if last and res in ("Punt", "Field goal", "Missed field goal"):
+                        pt = "punt" if res == "Punt" else "field_goal"
+                        rows.append(dict(game_id=gid, season=s, week=gi + 1, season_type="REG", home_team=home, away_team=away,
+                                         posteam=off, defteam=home if off == away else away, qtr=qtr, fixed_drive=drive,
+                                         fixed_drive_result=res, game_seconds_remaining=gsr, half_seconds_remaining=hsr, down=4,
+                                         ydstogo=ytg, yardline_100=yl, score_differential=sd, play_type=pt, yards_gained=0.0,
+                                         kick_distance=yl + 17.0, field_goal_result="made" if res == "Field goal" else "missed",
+                                         total_home_score=score[home], total_away_score=score[away]))
+                        if res == "Field goal":
+                            score[off] += 3
+                        gsr -= float(rng.integers(5, 15))
+                        break
+                    is_pass = rng.random() < p_pass
+                    td = last and res == "Touchdown"
+                    yards = yl if td else float(rng.integers(-2, 14))
+                    sack = bool(is_pass and not td and rng.random() < 0.06)
+                    comp = bool(is_pass and not sack and (td or rng.random() < 0.64))
+                    if not comp and is_pass:
+                        yards = 0.0
+                    if sack:
+                        yards = -float(rng.integers(3, 9))
+                    rows.append(dict(game_id=gid, season=s, week=gi + 1, season_type="REG", home_team=home, away_team=away,
+                                     posteam=off, defteam=home if off == away else away, qtr=qtr, fixed_drive=drive,
+                                     fixed_drive_result=res, game_seconds_remaining=gsr, half_seconds_remaining=hsr, down=down,
+                                     ydstogo=ytg, yardline_100=yl, score_differential=sd, play_type="pass" if is_pass else "run",
+                                     yards_gained=yards, pass_touchdown=float(td and is_pass), rush_touchdown=float(td and not is_pass),
+                                     interception=float(last and res == "Turnover" and is_pass), sack=float(sack),
+                                     complete_pass=float(comp), receiver_player_id="r1" if comp else None,
+                                     total_home_score=score[home], total_away_score=score[away], two_point_attempt=0.0))
+                    if td:
+                        score[off] += 7
+                    gsr -= float(rng.integers(5, 42))
+                    yl = max(yl - yards, 1.0)
+                    if yards >= ytg:
+                        down, ytg = 1, min(10.0, yl)
+                    else:
+                        down, ytg = min(down + 1, 4), max(ytg - yards, 1.0)
+                off = home if off == away else away
+    return pd.DataFrame(rows)
+
+
+@pytest.fixture(scope="module")
+def tables():
+    return PP.prep(synth_pbp())
+
+
+@pytest.fixture(scope="module")
+def params(tables):
+    return F.fit_params(tables)
+
+
+def neutral_pair():
+    return EV.neutral_team("A"), EV.neutral_team("B")
+
+
+# -- state buckets -----------------------------------------------------------------------------------------------------------
+def test_time_and_score_buckets():
+    tb = PP.time_bucket([1, 2, 2, 2, 3, 4, 4, 4, 4], [3000, 2000, 1500, 1790, 1000, 800, 450, 200, 100], [1200, 400, 299, 110, 1000, 800, 450, 200, 100])
+    assert list(tb) == [0, 1, 2, 3, 4, 5, 6, 7, 8]
+    sb = PP.score_bucket([-30, -10, -5, -1, 0, 2, 5, 10, 30])
+    assert list(sb) == list(range(9))
+    # chasing / milking classes only exist in the second half
+    assert PP.script_class([0, 4, 4], [0, 0, 8]).tolist() == [0, 1, 2]
+
+
+# -- numerical building blocks ---------------------------------------------------------------------------------------------
+def test_fit_logistic_recovers_coefficients():
+    rng = np.random.default_rng(1)
+    X = np.column_stack([np.ones(20000), rng.normal(size=20000), rng.normal(size=20000)])
+    w = np.array([-0.3, 0.9, -0.5])
+    y = (rng.random(20000) < 1 / (1 + np.exp(-X @ w))).astype(float)
+    assert np.allclose(F.fit_logistic(X, y, l2=0.01), w, atol=0.08)
+
+
+def test_fit_softmax_probabilities():
+    rng = np.random.default_rng(2)
+    X = np.column_stack([np.ones(6000), rng.normal(size=6000)])
+    W = np.array([[0.0, 0.0], [0.5, 1.0], [-0.2, -1.0]])
+    Z = X @ W.T
+    P = np.exp(Z) / np.exp(Z).sum(1, keepdims=True)
+    y = np.array([rng.choice(3, p=p) for p in P])
+    est = F.fit_softmax(X, y, 3, l2=0.01)
+    assert np.allclose(est[1:], W[1:], atol=0.15)
+
+
+def test_km_pool_undoes_touchdown_censoring():
+    """Gains are exponential; a play from yardline L is capped at L (a touchdown). A plain pool of capped yards understates
+    touchdowns at long yardlines; the Kaplan-Meier pool recovers P(raw >= yardline)."""
+    rng = np.random.default_rng(3)
+    n = 30000
+    yl = rng.integers(3, 25, size=n).astype(float)
+    raw = np.rint(rng.exponential(7.0, size=n))
+    cens = raw >= yl
+    y = np.minimum(raw, yl)
+    pool = F.build_km_pool(y, cens, [np.zeros(n, dtype=int)], 1)
+    d = pool.draw(np.zeros(200000, dtype=int), rng.random(200000))
+    for L in (5, 12, 20):
+        truth = float((rng.exponential(7.0, size=400000).round() >= L).mean())
+        assert abs(float((d >= L).mean()) - truth) < 0.02
+
+
+def test_pool_draw_stays_in_cell():
+    vals = np.array([1.0, 2.0, 3.0, 10.0, 11.0, 12.0])
+    pool = F.build_pool(vals, [np.array([0, 0, 0, 1, 1, 1])], 2, min_n=2, parent_of=lambda c, L: c)
+    u = np.random.default_rng(0).random(500)
+    assert set(pool.draw(np.zeros(500, dtype=np.int64), u)) <= {1.0, 2.0, 3.0}
+    assert set(pool.draw(np.ones(500, dtype=np.int64), u)) <= {10.0, 11.0, 12.0}
+
+
+# -- prep -------------------------------------------------------------------------------------------------------------------
+def test_prep_tables(tables):
+    pl = tables.plays
+    assert set(pl["is_pass"].unique()) <= {0, 1}
+    assert (pl["tb"].between(0, 8)).all() and (pl["sb"].between(0, 8)).all()
+    assert len(tables.drives) > 100 and len(tables.fg) > 10 and len(tables.fourth) > 10
+    assert pl["elapsed"].notna().mean() > 0.8
+
+
+def test_fit_params_shapes(params):
+    assert params.call_w.shape[0] == F.N_BASE_CALL + PP.N_TB * PP.N_SB
+    assert params.pass_probs.shape == (F.N_PLAY_CELL, 3)
+    assert np.all((params.pass_probs >= 0) & (params.pass_probs <= 1))
+    assert params.fourth_w.shape[0] == 2
+    assert params.league["cmp"] > 0.4
+
+
+# -- fit is independent of data it is not given -------------------------------------------------------------------------------
+def test_fit_ignores_later_seasons():
+    pbp = synth_pbp(seasons=(2020, 2021, 2022))
+    early = pbp[pbp["season"] < 2022]
+    a = F.fit_params(PP.prep(early))
+    scrambled = pbp.copy()
+    m = scrambled["season"] == 2022
+    scrambled.loc[m, "yards_gained"] = np.random.default_rng(0).permutation(scrambled.loc[m, "yards_gained"].to_numpy())
+    b = F.fit_params(PP.prep(scrambled[scrambled["season"] < 2022]))
+    assert np.array_equal(a.call_w, b.call_w) and np.array_equal(a.pass_probs, b.pass_probs)
+
+
+# -- the measured score-state response -----------------------------------------------------------------------------------------
+def test_script_state_recovers_built_in_response():
+    t = PP.prep(synth_pbp(seasons=(2020, 2021, 2022, 2023), games=120, seed=5, trailing_boost=0.25))
+    ct = SS.contrasts(t.plays, n_boot=30)
+    row = ct[ct["label"] == "2nd half, down 9+ vs up 9+"].iloc[0]
+    assert row["rel_raw"] > 0.15 and row["raw_lo"] > 0
+    flat = PP.prep(synth_pbp(seasons=(2020, 2021, 2022, 2023), games=120, seed=5, trailing_boost=0.0))
+    r0 = SS.contrasts(flat.plays, n_boot=30)
+    assert abs(r0[r0["label"] == "2nd half, down 9+ vs up 9+"].iloc[0]["rel_raw"]) < 0.15
+
+
+def test_call_model_picks_up_trailing_response():
+    t = PP.prep(synth_pbp(seasons=(2020, 2021, 2022, 2023), games=120, seed=5, trailing_boost=0.25))
+    P = F.fit_params(t)
+    n = 4
+    lg = E.call_logit(P, np.full(n, 2), np.full(n, 8.0), np.full(n, 50.0), np.full(n, 7), np.array([0, 4, 4, 8]))
+    p = F.sigmoid(lg)
+    assert p[0] > p[3]             # trailing 17+ late throws more than leading 17+ late
+
+
+# -- simulator mechanics --------------------------------------------------------------------------------------------------------
+def test_simulate_invariants(params):
+    R = E.simulate(params, neutral_pair(), n=400, seed=4)
+    st = R.stats.astype(int)
+    for side in (0, 1):
+        s = st[:, side]
+        assert (s[:, :, E.S_CMP].sum(1) <= s[:, :, E.S_ATT].sum(1)).all()
+        assert (s[:, :, E.S_REC].sum(1) == s[:, :, E.S_CMP].sum(1)).all()
+        assert (s[:, :, E.S_TGT].sum(1) >= s[:, :, E.S_REC].sum(1)).all()
+        # one coherent play record: passing yards and receiving yards are the same yards, TDs are the same TDs
+        assert (s[:, :, E.S_PYD].sum(1) == s[:, :, E.S_RECYD].sum(1)).all()
+        assert (s[:, :, E.S_PTD].sum(1) == s[:, :, E.S_RECTD].sum(1)).all()
+        assert (s[:, :, E.S_PTD].sum(1) <= s[:, :, E.S_CMP].sum(1)).all()
+    assert (R.pts >= 0).all() and R.pts.sum(1).mean() > 15
+    assert (R.team[:, :, E.TS_DRIVES] > 3).all()
+
+
+def test_simulate_deterministic_and_seed_sensitive(params):
+    a = E.simulate(params, neutral_pair(), n=200, seed=9)
+    b = E.simulate(params, neutral_pair(), n=200, seed=9)
+    c = E.simulate(params, neutral_pair(), n=200, seed=10)
+    assert np.array_equal(a.stats, b.stats) and np.array_equal(a.pts, b.pts)
+    assert not np.array_equal(a.pts, c.pts)
+
+
+def test_qb_receiver_dependence_is_produced_by_the_mechanics(params):
+    R = E.simulate(params, neutral_pair(), n=3000, seed=2)
+    qb = R.stats[:, 0, 0, E.S_PYD].astype(float)
+    wr = R.stats[:, 0, 3, E.S_RECYD].astype(float)          # WR1 (index 3 of neutral_team)
+    assert np.corrcoef(qb, wr)[0, 1] > 0.3
+    att = R.stats[:, 0, :, E.S_ATT].sum(1).astype(float)
+    car = R.stats[:, 0, :, E.S_CAR].sum(1).astype(float)
+    assert np.corrcoef(att, car)[0, 1] < -0.1                # more passes -> fewer runs from the same finite clock
+    tot, mar = R.pts.sum(1).astype(float), (R.pts[:, 0] - R.pts[:, 1]).astype(float)
+    assert abs(np.corrcoef(tot, mar)[0, 1]) < 0.15
+
+
+def test_better_offence_scores_more(params):
+    good = EV.neutral_team("G")
+    good.off = dict(E.NEUTRAL_OFF, ypcmp=1.15, ypr=1.1, cmp=0.25, sack=-0.3)
+    R = E.simulate(params, (good, EV.neutral_team("N")), n=1500, seed=5)
+    assert R.pts[:, 0].mean() > R.pts[:, 1].mean() + 1.0
+
+
+def test_trailing_team_passes_more(params):
+    """Same teams, same draws: the simulated pass share of a team that is behind exceeds the share when it is ahead."""
+    a = E.simulate(params, neutral_pair(), n=1500, seed=6)
+    # a weak offence trails more often than a strong one, so its late pass share is higher through the call model alone
+    weak = EV.neutral_team("W")
+    weak.off = dict(E.NEUTRAL_OFF, ypcmp=0.8, ypr=0.8, cmp=-0.3)
+    b = E.simulate(params, (weak, EV.neutral_team("S")), n=1500, seed=6)
+    share = lambda R, i: R.team[:, i, E.TS_PASSPL].sum() / (R.team[:, i, E.TS_PASSPL].sum() + R.team[:, i, E.TS_RUSHPL].sum())   # noqa: E731
+    assert share(b, 0) >= share(a, 0) - 0.005
+
+
+def test_player_weights_route_volume(params):
+    t = EV.neutral_team("A")
+    t.players[3].tgt_w = 10.0                 # WR1 dominates targets
+    R = E.simulate(params, (t, EV.neutral_team("B")), n=600, seed=7)
+    tg = R.stats[:, 0, :, E.S_TGT].astype(float).mean(0)
+    assert tg[3] == tg.max() and tg[3] > 3 * np.sort(tg)[-2]
+
+
+# -- distribution of draws ------------------------------------------------------------------------------------------------------
+def test_draw_dist_is_a_distribution():
+    rng = np.random.default_rng(0)
+    d = rng.poisson(5.0, size=4000)
+    dist = EV.DrawDist(d, "receptions")
+    tot = sum(dist.mass(k) for k in range(0, 40))
+    assert 0.98 < tot < 1.1                      # the floor can add a hair above 1
+    assert abs(dist.sf(4.5) - float((d > 4.5).mean())) < 0.05
+    y = EV.DrawDist(rng.normal(50, 20, 4000).round().clip(0), "rec_yds")
+    assert 0 < y.mass(50) < 0.05
+    a = EV.DrawDist((rng.random(4000) < 0.3).astype(int), "anytime_td")
+    assert abs(a.sf(0.5) - 0.3) < 0.03 and abs(a.mass(1) - 0.3) < 0.03
+
+
+# -- as-of ratings and usage never see the game itself ----------------------------------------------------------------------------
+def test_ratings_state_is_strictly_before(tables, params):
+    pl = tables.plays
+    games = sorted(g for g in pl["game_id"].unique() if g.startswith("2021"))
+    rt = RT.build_ratings(pl, params, k_seasons=[2020])
+    g = games[len(games) // 2]
+    team = pl[pl["game_id"] == g]["posteam"].iloc[0]
+    s, w = rt.game_week[g]
+    a = rt.adjustments(g, team, int(s), int(w))
+    # scramble this game's plays and everything after it: the as-of adjustments for THIS game must not move
+    sw = pl["game_id"].map(lambda x: tuple(rt.game_week[x]))
+    mask = sw.map(lambda x: x >= (s, w))
+    bad = pl.copy()
+    rng = np.random.default_rng(0)
+    for c in ("yards", "sack", "complete", "intc", "is_pass"):
+        bad.loc[mask, c] = rng.permutation(bad.loc[mask, c].to_numpy())
+    rt2 = RT.build_ratings(bad, params, k_seasons=[2020])
+    b = rt2.adjustments(g, team, int(s), int(w))
+    assert a == b
+    # negative control: scrambling data BEFORE the game does move it
+    early = sw.map(lambda x: x < (s, w))
+    bad2 = pl.copy()
+    bad2.loc[early, "yards"] = rng.permutation(bad2.loc[early, "yards"].to_numpy())
+    bad2.loc[early, "sack"] = rng.permutation(bad2.loc[early, "sack"].to_numpy())
+    c = RT.build_ratings(bad2, params, k_seasons=[2020]).adjustments(g, team, int(s), int(w))
+    assert a != c
+
+
+def test_usage_store_ignores_current_and_future_rows():
+    logs = pd.DataFrame({
+        "player_id": ["p1"] * 4, "position": ["WR"] * 4, "season": [2024] * 4, "week": [1, 2, 3, 4], "targets": [5, 7, 20, 99.0],
+        "receptions": [3, 4, 10, 50.0], "receiving_yards": [40, 60, 150, 900.0], "carries": [0.0] * 4, "rushing_yards": [0.0] * 4,
+        "attempts": [0.0] * 4})
+    logs["_sort"] = logs["season"] * 100 + logs["week"]
+    store = RT.UsageStore(logs, prior_before=2024 * 100)
+    h = store.asof("p1", 2024 * 100 + 3)
+    assert h.shape[0] == 2 and h[:, 0].tolist() == [5, 7]
+    rows = pd.DataFrame({"player_id": ["p1"], "player_display_name": ["P One"], "position": ["WR"]})
+    spec = RT.build_players(rows, store, 2024 * 100 + 3)[0]
+    spec_future = RT.build_players(rows, store, 2024 * 100 + 5)[0]
+    assert spec.tgt_w < spec_future.tgt_w                    # sees weeks 3 and 4 only when asked as of week 5
+
+
+# -- scoring helpers -----------------------------------------------------------------------------------------------------------
+def test_compare_pairs_and_verdict():
+    rng = np.random.default_rng(1)
+    n = 600
+    rows = []
+    for season in (2022, 2023, 2024, 2025, 2026):
+        d = pd.DataFrame({"season": season, "stat": "rec_yds", "y": rng.integers(0, 120, n).astype(float), "line": 50.5})
+        d["ls_base"] = rng.normal(-4.5, 0.4, n)
+        d["ls_sim"] = d["ls_base"] + 0.08
+        d["ls_hier"] = d["ls_base"]
+        d["p_base"], d["p_sim"], d["p_hier"] = 0.5, 0.5, 0.5
+        d["mu_base"] = d["mu_sim"] = d["mu_hier"] = 50.0
+        rows.append(d)
+    res = pd.concat(rows, ignore_index=True)
+    c = EV.compare(res, "sim", "base", [2022, 2023, 2024, 2025, 2026])["rec_yds"]
+    assert abs(c["d_logscore"] - 0.08) < 1e-9 and c["seasons_better"] == 5 and c["n"] == 3000
+    assert EV.compare(res, "sim", "base", [2024, 2025])["rec_yds"]["n"] == 1200
+
+
+def test_scoreboard_report_formats():
+    mh = np.zeros(121)
+    mh[60 + 3] = 100
+    mh[60 - 7] = 100
+    txt = EV.scoreboard_report(mh, np.array([3, -7, 3, 10, 0.0]), 10)
+    assert "| 3 |" in txt and "Key numbers" in txt
+
+
+# -- markets read off one joint game ----------------------------------------------------------------------------------------------
+def test_derive_markets_from_the_same_draws(params):
+    from nfl.sim import derive as D
+    R = E.simulate(params, neutral_pair(), n=2500, seed=12)
+    m = D.team_markets(R, spread_line=0.0, total_line=40.5)
+    assert 0.4 < m["p_home_win"] < 0.6 and abs(m["mean_total"] - (m["mean_home"] + m["mean_away"])) < 1e-9
+    p_qb = D.prop_prob(R, 0, 0, "pass_yds", 200.5)
+    p_wr = D.prop_prob(R, 0, 3, "rec_yds", 50.5)
+    joint = D.joint_over(R, [(0, 0, "pass_yds", 200.5), (0, 3, "rec_yds", 50.5)])
+    assert joint > p_qb * p_wr                                    # positively dependent legs: joint > product of the marginals
+    assert joint <= min(p_qb, p_wr)
+    assert 0 < D.prop_prob(R, 0, 3, "anytime_td", 0.5) < 1
```


## PR #185: feat(props): market-residual models for NBA/NFL props (research, UNVALIDATED, not wired in)

- URL: https://github.com/lmaynor/mlb-betting/pull/185 | State: OPEN, unmerged | Branch: `feat/props-market-residual-models` @ 04517a8db -> main @ 6d325a67b

### PR body

## Summary

Direct market-residual models for NBA and NFL player props: `p = sigmoid(logit(p_mkt) + f(x))` with the de-vigged consensus as an offset (the model can only learn the residual), `f` = hard-regularised offset ridge or a shallow xgboost with `base_margin`. **Research only (UNVALIDATED); not wired into the serving board, the Official tier, or any job.** The evaluation protocol is the deliverable.

- `mlb_core/odds/props_residual.py`: features, models, strictly chronological expanding-window protocol (hyper-parameters on the season before each test season, held-out season scored once behind `--report-holdout`), a fail-closed leakage guard, paired log loss with date-clustered SEs, Brier skill, ECE, residual-calibration slope, edge-bucket ROI at the median AND best price, and the controls (no-model line shopping with the same number of bets, a calibration-only model, market-expected ROI, always-Under/Over).
- `nba/props/residual.py`, `nfl/props/residual.py`: table builders + `build` / `run` CLIs. `scripts/props_residual_posthoc.py`: post-hoc robustness tables.
- `docs/analysis/props_market_residual_2026-11-05.md` (+ generated tables and raw JSON), CONTEXT.md section 25, `tests/test_props_residual.py` (14 offline tests incl. the leakage guards).

## Result (honest)

- **NBA** (362,777 props): held-out 2025-26 d log loss -0.00055 (z -3.3) ridge / -0.00053 (z -4.5) GBDT, Brier skill +0.11%. Statistically significant, economically nothing: about half is the consensus's stationary over-bias (calibration-only -0.00029), the older c-only blend does as well or better on 2025 (post-hoc), and bets at the median book price break even (5,131 held-out bets at any positive edge: +0.0% [-2.7, +2.4]). Best-price ROI is a quote artifact (the no-model rule returned +14.5% in 2025).
- **NFL** (33,434 props): nothing. Held-out 2025 d log loss -0.00001 / -0.00014 (z -0.0 / -0.5); development folds slightly worse than the market. Power is limited (SE ~0.0003-0.0004).
- Sharp-vs-soft skew cannot be trained: Novig / ProphetX only exist in the feed from 2025. Exploratory block-CV on NBA 2025: z -3.7 (not chronological, staleness untested); NFL: nothing.
- Do not promote either model. The not-verified list (no CLV, takeability of quotes, live-engine parity, NFL identity loss, book-roster drift) is in the doc.

## Test plan

- [x] `python -m pytest tests/test_props_residual.py` (14 passed) and `tests/test_nba_engine_vs_market.py`
- [x] Full pipeline run on real data (bucket copies pulled read-only): development folds, then the held-out season once per sport
- [ ] Nothing deployed, no GCS writes, no jobs provisioned

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- 04517a8 docs: CONTEXT section 25, props market-residual models
- 5348bd3 docs(props): market-residual study 2026-11-05 (NBA: significant but breakeven; NFL: no signal), tables, raw results
- 87df474 feat(props): post-hoc robustness script for the residual study; silence benign divide warnings
- 9b946e3 feat(props): calibration-only comparison model, matched-count line-shopping controls, blind controls, tightened verdict
- 6e38fd7 feat(props): market-residual model for NBA/NFL props (offset ridge + shallow GBDT), chronological protocol, leakage guard

### Diffstat

```
CONTEXT.md                                         |    17 +
 docs/analysis/props_market_residual_2026-11-05.md  |   150 +
 ...ops_market_residual_2026-11-05_nba_results.json | 11053 +++++++++++++++
 ...ops_market_residual_2026-11-05_nfl_results.json | 13482 +++++++++++++++++++
 .../props_market_residual_2026-11-05_tables_nba.md |   426 +
 .../props_market_residual_2026-11-05_tables_nfl.md |   435 +
 mlb_core/odds/props_residual.py                    |   947 ++
 nba/props/residual.py                              |   165 +
 nfl/props/residual.py                              |   195 +
 scripts/props_residual_posthoc.py                  |    94 +
 tests/test_props_residual.py                       |   246 +
 11 files changed, 27210 insertions(+)
```

### Diff (1-line context)

#### CONTEXT.md (+17/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 3b457df..367f151 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4457 +4457,18 @@ closes that gap with the same machinery the MLB systems have. Everything is pape
   (NHL goal rates, NBA total split by margin). `/ev/games?view=model` still exists and now duplicates the Projections game view: drop it when convenient. Quantiles are the model's own, not a validated interval.
+
+## 25. Market-residual models for NBA / NFL props (2026-11-05, research only, UNVALIDATED, not wired in)
+
+`p = sigmoid(logit(p_mkt) + f(x))` with the de-vigged consensus logit as an OFFSET (the model can only learn the residual); f = own offset-ridge logistic (per-stat slopes shrunk toward pooled) or a shallow xgboost with `base_margin`.
+Code: `mlb_core/odds/props_residual.py` (model, features, expanding-window protocol, metrics, controls, `study()`), `nba/props/residual.py` and `nfl/props/residual.py` (table builders + `build` / `run` CLI), `scripts/props_residual_posthoc.py`,
+`tests/test_props_residual.py`. Docs + tables: `docs/analysis/props_market_residual_2026-11-05.md` (+ `_tables_nba/_nfl.md`, `_nba/_nfl_results.json`). **Nothing is on the serving board, the Official tier, or any job.**
+
+- **Protocol (the point):** strictly chronological by season; hyper-parameters picked on the season before each test season; `assert_chronological` fails closed on any training row dated on/after the first test row; the held-out season (NBA 2025-26, NFL 2025) is scored
+  only with `--report-holdout`, once. Paired log loss with date-clustered SEs, Brier skill, ECE, residual-calibration slope, edge-bucket ROI (2-4 / 4-6 / 6-8 / 8+%) at the MEDIAN and BEST book price, and controls: no-model line shopping (same number of bets), a calibration-only model
+  (per-stat intercept + slope on logit p_mkt), market-expected ROI of each bet, always-Under / always-Over. Leakage-guard tests garble everything on/after a day and require identical predictions.
+- **Result:** NBA (362,777 props): small, statistically significant held-out gain (d log loss -0.00055, z -3.3 ridge; -0.00053, z -4.5 GBDT; Brier skill +0.11%), concentrated in threes / assists / rebounds, about half of it the consensus's stationary over-bias (calibration-only -0.00029),
+  matched or beaten by the c-only engine blend on 2025 (post-hoc), and **breakeven at the median book price** (5,131 held-out bets at any positive edge: +0.0% [-2.7, +2.4]). NFL (33,434 props): nothing (held-out d log loss -0.00001 / -0.00014, z -0.0 / -0.5; development folds slightly worse than the market).
+  Do not promote; the verdict and the "not verified" list are in the analysis doc.
+- **Gotchas found:** (1) Novig / ProphetX only exist in the BettingPros feed from the 2025 season (Pinnacle never), so sharp-vs-soft skew cannot be trained; it is an exploratory block-CV diagnostic (NBA 2025: z -3.7, not chronological, staleness untested; NFL: nothing).
+  (2) BettingPros carries OPENING quotes (`is_open` rows, one per book) so open->close line movement IS available (the consensus loader drops them). (3) Best-price ROI is a quote artifact: the no-model rule returned +14.5% in NBA 2025 (7.5 books per prop vs 4.2 in 2021);
+  always compare to a same-count line-shopping control. (4) The NFL over rate moves by season (45.2% .. 50.0%), so a recalibration learned in 2021-22 hurts later (calibration-only is worse than the market in NFL 2023-25). (5) The oracle-absence variants of `scripts.nba_engine_vs_market` leak the
+  game being priced; this study uses `ship_noabs` only. (6) NFL identity loses ~31% of consensus rows (names that do not resolve to a player-week).
```

#### docs/analysis/props_market_residual_2026-11-05.md (+150/-0)

```diff
diff --git a/docs/analysis/props_market_residual_2026-11-05.md b/docs/analysis/props_market_residual_2026-11-05.md
new file mode 100644
index 0000000..86b96ee
--- /dev/null
+++ b/docs/analysis/props_market_residual_2026-11-05.md
@@ -0,0 +1,150 @@
+# Market-residual models for NBA and NFL player props -- 2026-11-05
+
+**UNVALIDATED research. Not wired into the serving board, the Official tier, or any job.** Code: `mlb_core/odds/props_residual.py` (model, protocol, metrics),
+`nba/props/residual.py`, `nfl/props/residual.py` (table builders + CLI), `scripts/props_residual_posthoc.py`, `tests/test_props_residual.py`.
+Generated tables: `props_market_residual_2026-11-05_tables_nba.md`, `..._tables_nfl.md`; raw results: `..._nba_results.json`, `..._nfl_results.json`.
+
+## Verdict
+
+| | NBA (5 markets, 362,777 props, 2021-2025) | NFL (9 markets, 33,434 props, 2021-2026) |
+|---|---|---|
+| Beats the de-vigged market out of sample with significance? | **Statistically yes, economically no.** Held-out 2025-26: d log loss -0.00055 (SE 0.00017, z -3.3) ridge, -0.00053 (SE 0.00012, z -4.5) GBDT. Brier skill +0.11%. | **No.** Held-out 2025: d log loss -0.00001 (SE 0.00042, z -0.0) ridge, -0.00014 (SE 0.00028, z -0.5) GBDT. The development folds were slightly worse than the market (+0.0014 ridge, +0.0004 GBDT, not significant). |
+| Money at a price a bettor can take (median book price) | Held-out: 5,131 bets with any positive model edge, ROI +0.0% [-2.7, +2.4]; 1,049 bets at >= 2% edge, ROI -1.2% [-6.9, +4.6]. A breakeven residual under a ~6% two-way hold. | 9 bets at >= 2% edge (the model almost never clears the vig): untestable. |
+| Best-price ROI net of the no-model line-shopping control | Ridge +3.05% [+1.5, +4.6] over a same-count market-only control, but the control itself returned +14.5% ROI with zero model input in 2025: the best-price column is a quote artifact (below). | Ridge +1.71% [-3.4, +7.4], GBDT -1.52% [-5.7, +3.3]: nothing. |
+| Pre-registered bars cleared? | Yes (all four checks) for ridge, GBDT and the validation-gated rule | No check cleared |
+
+Plain reading. NBA: the market's consensus is slightly mis-calibrated and slightly under-uses the engine, and a hard-regularised residual can learn that out of
+sample (about 0.05% of log loss). That gain is real in the statistical sense and **does not translate into profit**: about half of it is the market's stationary
+over-bias (the consensus prices the Over at 49.5% on average while 48.1-48.4% of props go over), the c-only blend on the engine gap (the earlier study's construct) does as
+well or better on the held-out season, and at the median book price the bets it selects break even. NFL: a negative result; with only ~8,600 props a season the study can
+only detect a gain bigger than about 0.001 log loss, and the point estimates are zero.
+
+Do not promote either model. The one thing worth carrying forward is a per-stat recalibration of the NBA consensus (see "What this does not change").
+
+## What was built
+
+`p = sigmoid( logit(p_mkt) + f(x) )`, p_mkt = the median of the de-vigged two-sided reference books at the modal line (`bettingpros_loader`). The market logit is the **offset**:
+f can only learn the residual (zero f = the market exactly, tested). Two learners, both hard-regularised, plus three comparison models:
+
+| model | what it is |
+|---|---|
+| `ridge` | own damped-Newton logistic with an offset; per-column ridge; every feature pooled (penalty lam_main) plus per-stat intercept and per-stat slopes on the four key features (penalty lam_stat, so each stat is shrunk toward the pooled slope). Grid lam_main {1e4, 1e5, 1e6} x lam_stat {3e2, 3e3, 3e4, 3e5}. |
+| `gbdt` | xgboost, `base_margin = logit(p_mkt)`, depth {1, 2}, rounds {60, 200, 500}, eta 0.02, min_child_weight 60, lambda 100, subsample 0.7 |
+| `auto` | validation-gated: the better family only if it beat the market on the inner-validation season, else the market |
+| `blend_c` (comparison) | the earlier construct: global intercept + a per-stat slope c on `logit(engine) - logit(market)`, nothing else |
+| `calib` (comparison) | CALIBRATION ONLY: per-stat intercept + per-stat slope on `logit(p_mkt)`, no other input. How much of any gain is just undoing the market's own level / slope bias |
+
+Features (all unit-free, market-relative; `make_features`): engine gap `logit(p_eng) - logit(p_mkt)`; standardised `(engine mean - line)/sd`; season-average mean reversion (this season to date
+shrunk toward last season's mean with 10 games of prior, `(blend - line)/sd`); L10 and L5 form `(mean - line)/sd`; line movement `(close line - open line)/sd` and the open->close price shift (BettingPros
+carries opening quotes: `is_open` rows, one per book, DFS and Kalshi dropped; median over books); log book count; MAD dispersion of the books' fair probabilities; the median-price hold; logit(p_mkt)
+itself (the "b" of the earlier refit); NBA only: L5/season minutes ratio. Engine: NBA = `ship_noabs` (the shipped hierarchical engine with NO absence information; the `oracle` variants of
+`scripts.nba_engine_vs_market` are fed the box score's own absentee list, a leak, and are never used), NFL = `nfl.models.hierarchical_live` priced at the BOOK's line as of the game with history
+strictly before the week (`nfl.props.engine_eval.replay_hierarchical`; no pbp / injury context, unlike a fully loaded serving run).
+
+**Sharp-vs-soft skew could not be a training feature.** Novig and ProphetX only quote in the BettingPros feed from the 2025 season (NBA 2025-26: Novig on 51% of props, ProphetX 14%, either 60%; NFL 2025: Novig 60%, ProphetX 57%);
+Pinnacle never. There is nothing to learn the coefficient from, so it is an exploratory diagnostic on the seasons that have it (below), not part of the model.
+
+## Protocol
+
+* **Strictly chronological expanding window by season.** For test season s: hyper-parameters are chosen by training on seasons < s-1 and scoring season s-1 (inner validation); the final fit uses seasons < s
+  and predicts s once. NBA folds: 2023 (train 105k), 2024 (188k), **2025 held out** (276k). NFL folds: 2023 (8.8k), 2024 (14.8k), **2025 held out** (21.6k), plus 2026 weeks 1-5 as a partial extra season.
+* **Held-out discipline.** The CLI never touches the held-out season without `--report-holdout`; every design decision (feature set, grids, the calibration comparison, the tightened bars) was made on the
+  2023-24 development folds. The held-out run was executed once per sport. The bars were tightened (calibration-only and matched-count line-shopping checks added) AFTER the development folds were seen and BEFORE the
+  held-out season was scored: (1) paired log-loss z vs the market <= -2.58; (2) z vs the calibration-only model <= -1.96; (3) residual-calibration slope t >= 2 with b > 0; (4) best price, edge >= 2%, ROI above a
+  no-model line-shopping control with the SAME number of bets, paired date-bootstrap CI above 0. The post-hoc script (`scripts/props_residual_posthoc.py`) ran after the held-out numbers were known and selects nothing.
+* **Leakage guard.** `fit_predict_fold` / `select_hyperparameters` refuse to run if any training row is dated on or after the first test row (`assert_chronological`). `tests/test_props_residual.py` garbles every row
+  dated after a day t and the labels of day t itself and checks the walk-forward predictions for t are bit-identical; a second test garbles the game log from t on and checks the form features at t do not move.
+* **Metrics.** Paired log loss vs the market with date-clustered SEs (CR1, whole game dates as units); Brier skill vs the market; ECE (10 equal-count bins); the residual-calibration slope
+  `(y - p_mkt) = b (p - p_mkt)` (b = 1: the model is right about its own residual); ROI by edge bucket 2-4 / 4-6 / 6-8 / 8+% at the median and the best book price; per-stat results; monotonicity of the buckets.
+* **Controls so a best-quote artifact is not mistaken for alpha.** (a) the no-model line-shopping rule (the market probability alone vs the best price), per bucket and with the same number of bets as the model (top-K by its
+  own edge); (b) the same for the calibration-only model; (c) "market-expected ROI" of each bet (`p_mkt x decimal - 1`: what the consensus says the bet is worth at that price): ROI minus it is the selection alpha;
+  (d) always-Under / always-Over at both prices.
+
+## NBA
+
+Data: 383,285 consensus props (>= 3 two-sided reference books, last quote of the day), 362,777 priced by the engine as of the game and scored (void DNP props removed, one modal line per player-stat; all lines x.5, no pushes).
+Seasons 2021-2025 (start year), 39k / 66k / 83k / 88k / 87k props. The consensus is one snapshot per day: **there is no CLV**.
+
+### Log loss, calibration (paired on the same props)
+
+| | n | market LL | ridge d (z) | GBDT d (z) | blend_c d (z) | calib d (z) | ridge vs calib | GBDT vs calib |
+|---|---|---|---|---|---|---|---|---|
+| development 2023-24 | 171,218 | 0.6854 | -0.00059 (-3.97) | -0.00064 (-4.30) | -0.00040 (-2.96) | -0.00035 (-2.81) | -0.00024 (-2.54) | -0.00028 (-3.09) |
+| **held-out 2025** | 86,504 | 0.6873 | **-0.00055 (-3.28)** | **-0.00053 (-4.50)** | -0.00072 (-4.58) | -0.00029 (-2.30) | -0.00026 (-2.55) | -0.00023 (-2.81) |
+
+Held-out 2025: Brier skill vs market +0.110% (SE 0.034) ridge / +0.105% (0.024) GBDT; ECE market 0.0137 -> ridge 0.0055, GBDT 0.0065; residual-calibration slope b = +0.83 (t 8.2) ridge, +1.22 (t 7.6) GBDT
+(the residual is the right size and direction); the residual quintiles are monotone (model gap -3.4 / -2.0 / -1.4 / -1.0 / 0.0 pts vs realised -2.7 / -1.5 / -1.5 / -1.3 / +0.1 pts for ridge).
+
+Per stat, held-out d log loss (z), ridge / GBDT: threes -0.00137 (-3.8) / -0.00088 (-4.6); assists -0.00048 (-2.8) / -0.00047 (-3.0); rebounds -0.00078 (-2.0) / -0.00084 (-3.7); points +0.00004 (+0.2) / -0.00021 (-1.2);
+PRA -0.00027 (-1.2) / -0.00025 (-1.1). The information is in threes, assists and rebounds, as the earlier c-blend study found; points and PRA carry nothing (the earlier engine-vs-market study measured an engine blend c of about 0.02 for them).
+
+### Why this is not an edge
+
+1. **Half of it is recalibration, and the simple blend does as well.** Calibration-only recovers 0.00029 of the 0.00055. Post-hoc (after the held-out season was seen): the c-only blend beats ridge by 0.00017 (z 2.4) and GBDT by 0.00019
+   (z 2.2) on 2025; on the development folds the feature models beat it (ridge -0.00019, z -3.5), so the extra features are not robust beyond the engine gap.
+2. **Over-bias is what the calibration piece is.** The consensus prices the Over at 49.4-49.6% in every season while 47.3-48.4% of props go over (rebounds 47.7% vs 49.7%, threes 46.4% vs 48.5%). A model that leans Under captures it.
+   It is stationary here, but it is a feature of this feed's consensus, not an inefficiency a bettor can trade at the median price after the vig.
+3. **Median book price: breakeven.** Held-out ridge, bets at any positive model edge vs the median price: 5,131 bets, ROI +0.01% [-2.7, +2.4], market-expected -6.1%; >= 1%: 2,193 bets, +0.01% [-4.1, +3.8]; >= 2%: 1,049 bets, -1.15%
+   [-6.9, +4.6]. The development folds showed +4.6% [+2.3, +7.1] at >= 2% (4,854 bets) and it did not hold. GBDT: 370 / 99 / 45 bets, no information. Always-Under at the median price: -4.0% [-4.7, -3.3].
+4. **Best-price ROI is a best-quote artifact.** In 2025 the no-model rule (market probability vs the best price, edge >= 2%) returned **+14.5%** over 10,740 bets with its own market-expected ROI +16.5%; the 8+% edge bucket is +85% for
+   the control and +68% for ridge. The feed has more books each year (7.5 per prop in 2025 vs 4.2 in 2021) including prop-style books whose last quote can be stale. Net of the control the model is a few points up:
+   ridge +3.05% [+1.5, +4.6] over a market-only rule with the same number of bets, +1.15% [+0.1, +2.3] over the calibration-only rule; GBDT +1.55% [+0.1, +3.0] and -0.35% [-1.7, +0.8]. Edge-bucket ROI is monotone 3/3 steps,
+   but the top bucket is the artifact. This is not an exploitable return without proof that those best quotes were takeable.
+
+### Sharp-vs-soft skew (exploratory, NBA 2025-26 only)
+
+On the 51,832 held-out props (60%) with a Novig and/or ProphetX quote, skew = logit(mean sharp fair P(over)) - logit(p_mkt) has a date-block cross-validated gain of -0.00063 (SE 0.00017, z -3.7), slope 0.93 (t 8.1), correlation 0.02 with
+the realised gap. It is a single season, block-CV (later blocks help fit earlier ones: NOT chronological), and the exchanges' fair prices may simply be fresher than soft books' last quotes (staleness was not measured). Worth a forward test
+once Novig history exists; not evidence of an edge.
+
+## NFL
+
+33,434 scored props (of 56,572 consensus rows for the nine engine-modelled markets: 727 post-game quotes, 17,451 unresolved + 75 ambiguous names, the rest lost to the replay's history requirement). Per season 4.4k / 4.5k / 6.0k /
+6.8k / 8.6k / 3.2k (2026 weeks 1-5). Anytime TD has no two-sided price and rush+rec yards only exists from 2025: both excluded.
+
+| | n | market LL | ridge d (z) | GBDT d (z) | blend_c d (z) | calib d (z) |
+|---|---|---|---|---|---|---|
+| development 2023-24 | 12,792 | 0.6876 | +0.00143 (+1.88) | +0.00041 (+0.69) | +0.00245 (+2.72) | +0.00330 (+3.62) |
+| **held-out 2025** | 8,632 | 0.6886 | -0.00001 (-0.01) | -0.00014 (-0.50) | -0.00032 (-0.70) | +0.00030 (+0.55) |
+| 2026 weeks 1-5 (partial) | 3,165 | 0.6890 | +0.00005 (+0.05) | +0.00046 (+0.95) | +0.00034 (+0.29) | -0.00065 (-0.85) |
+
+Held-out 2025: Brier skill +0.004% (SE 0.085) ridge, +0.029% (0.056) GBDT; residual slope +0.52 (t 1.4) / +0.74 (t 1.6); no stat shows a gain beyond |z| 2 (the largest move is pass yards, +0.0024 / +0.0026, the wrong way). Best-price >= 2%:
+ridge 1,652 bets +4.8% [0.0, +9.6], vs the same-count market control +1.7% [-3.4, +7.4]; GBDT 1,369 bets +1.9%, vs control -1.5% [-5.7, +3.3]. At the median price the model produced 9 (ridge) and 6 (GBDT) bets with edge >= 2%.
+The calibration-only model is WORSE than the market in NFL 2023, 2024 (significantly) and 2025 (not) because the NFL over rate moves by season (45.2%, 46.9%, 50.0%, 48.7%, 48.7%, 48.6%): recalibration learned on 2021-22 does not transfer.
+All pre-registered checks fail for ridge, GBDT and auto. Sharp skew (2025-26, 9,218 props with a Novig / ProphetX quote): block-CV d log loss -0.00002, z -0.07.
+
+Power: the date-clustered SE of the paired difference is 0.0003-0.0004 on 8,600 props, so a true NFL gain below about 0.001 log loss (about 0.15% of log loss) is invisible here. This is a negative result for "any large residual",
+not a proof that NFL has none.
+
+## What was NOT verified
+
+* **CLV, and therefore edge.** One last-quote snapshot per day; nothing here can say more than the log-loss and ROI-vs-control evidence above. Best-price ROI cannot be trusted (artifact above).
+* **That these quotes were takeable.** The consensus is the last quote per book; the median price assumes you could bet any book at its close.
+* **The live engines.** NBA uses `ship_noabs` (no injury report; the market quote is after injury news, so some of the "residual" is the market knowing who is out); NFL uses the hierarchical engine without pbp / injury context.
+* **Identity loss in NFL** (about 31% of consensus rows do not resolve to a player-week) and the NBA join (the UTC date of `scheduled`, void DNP props dropped, 3,256 same-day duplicates dropped) select the rows; not tested for selection effects.
+* **Stationarity of the book roster.** The mix of books changes every season (Betr, Fliff, Hard Rock, Sleeper, Novig, ProphetX appear only in 2024-25); n_books / dispersion / hold are therefore non-stationary features.
+* **Sharp skew out of time, and Pinnacle** (never in the feed). **Alt lines** (only the modal line is used). **Pushes** (NFL integer lines removed, not repriced).
+* **Deployment, serving parity and runtime** of any of this: nothing was wired in.
+* The validation-gated `auto` rule is the ridge in NBA 2023-24 and the GBDT in NBA 2025 (it is a selector, not a third model); in NFL 2024 it fell back to the market (neither family beat it on 2023).
+
+## What this does not change
+
+* `BLEND_AB_BY_SPORT_STAT` stays empty and `PROPS_SIGNAL_ALLOWLIST` stays as is: the residual model is not a reason to add a stat to the Official tier. Its per-stat evidence repeats the allowlist's (threes / rebounds / assists
+  have information; points / PRA do not).
+* The only actionable observation is the NBA consensus over-bias (about -1.2 points of P(over) averaged over stats, -2 on rebounds / threes): worth a per-stat calibration if a feed of un-vigged consensus is ever used as a price, but it
+  is not a bet at the median price.
+
+## Reproduce
+
+```
+# NBA (local copies of Odds/bettingpros_nba and NBA/player_boxscores_master.csv)
+PYTHONPATH=. python -m nba.props.residual build --bp-dir D/Odds/bettingpros_nba --master D/NBA/player_boxscores_master.csv --work-dir W
+PYTHONPATH=. python -m nba.props.residual run --table W/residual_table.parquet --out-md dev.md                                    # development folds only
+PYTHONPATH=. python -m nba.props.residual run --table W/residual_table.parquet --report-holdout --out-json r.json --out-preds p.parquet
+# NFL (MLB_BASE_DATA=D with NFL/nflverse/{player_stats,rosters_weekly,players,schedules}; local Odds/bettingpros_nfl)
+MLB_BASE_DATA=D PYTHONPATH=. python -m nfl.props.residual build --bp-dir D/Odds/bettingpros_nfl --work-dir W --seasons 2021-2026
+PYTHONPATH=. python -m nfl.props.residual run --table W/residual_table.parquet --report-holdout --out-json r.json --out-preds p.parquet
+PYTHONPATH=. python -m scripts.props_residual_posthoc --table W/residual_table.parquet --preds p.parquet --holdout 2025
+```
+Data used: bucket copies pulled 2026-11-04 (read-only `gcloud storage cp`); master `player_boxscores_master.csv` through 2026-11-01; BettingPros NBA to 2026-10-14, NFL to 2026-10-13. Python 3.14.7, pandas 3.0.3, xgboost / scikit-learn from a system-site venv.
+Tests: `python -m pytest tests/test_props_residual.py` (14 tests: cluster SE, offset ridge, leakage guards, null and planted-signal recovery, ROI arithmetic by hand, market extras, the held-out guard).
```

#### docs/analysis/props_market_residual_2026-11-05_nba_results.json (+11053/-0) - TRUNCATED: generated results file; sample only

```json
{
 "holdout_season": 2025,
 "report_holdout": true,
 "seasons": [
  2021,
  2022,
  2023,
  2024,
  2025
 ],
 "rows_by_season": {
  "2021": 39153,
  "2022": 65902,
  "2023": 83108,
  "2024": 88110,
  "2025": 86504
 },
 "rows_by_stat": {
  "assists": 76077,
  "points": 77513,
  "pra": 60719,
  "rebounds": 81987,
  "threes": 66481
 },
 "folds": [
```
(11053 added lines total; full file omitted to save tokens. Its summary tables are included in this packet.)

#### docs/analysis/props_market_residual_2026-11-05_nfl_results.json (+13482/-0) - TRUNCATED: generated results file; sample only

```json
{
 "holdout_season": 2025,
 "report_holdout": true,
 "seasons": [
  2021,
  2022,
  2023,
  2024,
  2025,
  2026
 ],
 "rows_by_season": {
  "2021": 4379,
  "2022": 4466,
  "2023": 5994,
  "2024": 6798,
  "2025": 8632,
  "2026": 3165
 },
 "rows_by_stat": {
  "interceptions": 1454,
  "pass_attempts": 1265,
  "pass_completions": 1680,
  "pass_tds": 1794,
  "pass_yds": 1301,
```
(13482 added lines total; full file omitted to save tokens. Its summary tables are included in this packet.)

#### docs/analysis/props_market_residual_2026-11-05_tables_nba.md (+426/-0)

```diff
diff --git a/docs/analysis/props_market_residual_2026-11-05_tables_nba.md b/docs/analysis/props_market_residual_2026-11-05_tables_nba.md
new file mode 100644
index 0000000..bd3d64f
--- /dev/null
+++ b/docs/analysis/props_market_residual_2026-11-05_tables_nba.md
@@ -0,0 +1,426 @@
+# Props market-residual model: generated tables, NBA (2026-11-05)
+
+Unedited output of `python -m nba.props.residual run --report-holdout` (the held-out season is scored once; the fold lines show the
+hyper-parameters picked on the season before each test season). The post-hoc section at the end comes from `scripts.props_residual_posthoc`,
+which was run AFTER the held-out season was scored and selects nothing. The reading is in `props_market_residual_2026-11-05.md`.
+
+### NBA: market-residual model, walk-forward (UNVALIDATED)
+
+Seasons in the table: [2021, 2022, 2023, 2024, 2025]; rows by season {2021: 39153, 2022: 65902, 2023: 83108, 2024: 88110, 2025: 86504}; rows by stat {'assists': 76077, 'points': 77513, 'pra': 60719, 'rebounds': 81987, 'threes': 66481}.
+Held-out season: 2025 (SCORED in this run).
+
+Folds (hyper-parameters chosen on the season before the test season; `valid d` = paired log-loss gain of the best grid point vs the market there, negative = better):
+
+| test season | n train | n test | ridge (lam_main, lam_stat) | gbdt (depth, rounds) | valid d ridge | valid d gbdt |
+|---|---|---|---|---|---|---|
+| 2023 | 105055 | 83108 | [1000000.0, 3000.0] | [1.0, 200.0] | -0.00107 | -0.00103 |
+| 2024 | 188163 | 88110 | [1000000.0, 3000.0] | [2.0, 200.0] | -0.00096 | -0.00085 |
+| 2025 | 276273 | 86504 | [100000.0, 30000.0] | [2.0, 60.0] | -0.00034 | -0.00045 |
+
+#### development folds pooled (seasons the inner validation could still see)
+
+n = 171,218 props, 422 game dates, over rate 0.483, market ECE 0.0134
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6854 | 0.6848 | -0.00059 (0.00015) | -3.97 | -0.00024 (-2.54) | +0.118% (0.030) | 0.0059 | +0.74 (+12.3) | 0.0196 |
+| gbdt | 0.6854 | 0.6848 | -0.00064 (0.00015) | -4.30 | -0.00028 (-3.09) | +0.128% (0.030) | 0.0055 | +0.79 (+11.6) | 0.0187 |
+| auto | 0.6854 | 0.6848 | -0.00059 (0.00015) | -3.97 | -0.00024 (-2.54) | +0.118% (0.030) | 0.0059 | +0.74 (+12.3) | 0.0196 |
+| blend_c | 0.6854 | 0.6850 | -0.00040 (0.00013) | -2.96 | -0.00004 (-0.53) | +0.080% (0.027) | 0.0077 | +0.69 (+10.8) | 0.0184 |
+| calib | 0.6854 | 0.6851 | -0.00035 (0.00013) | -2.81 | n/a | +0.071% (0.025) | 0.0060 | +0.71 (+9.6) | 0.0184 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -4.24% [-4.8, -3.7]; always under at best price ROI -1.22% [-1.8, -0.6]; always over at med price ROI -8.98% [-9.6, -8.4]; always over at best price ROI -5.88% [-6.5, -5.3].
+
+#### season 2023
+
+n = 83,108 props, 208 game dates, over rate 0.482, market ECE 0.0153
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6857 | 0.6847 | -0.00096 (0.00022) | -4.40 | -0.00043 (-3.15) | +0.192% (0.043) | 0.0062 | +0.87 (+10.4) | 0.0202 |
+| gbdt | 0.6857 | 0.6848 | -0.00085 (0.00023) | -3.75 | -0.00032 (-2.30) | +0.171% (0.045) | 0.0042 | +0.88 (+8.7) | 0.0192 |
+| auto | 0.6857 | 0.6847 | -0.00096 (0.00022) | -4.40 | -0.00043 (-3.15) | +0.192% (0.043) | 0.0062 | +0.87 (+10.4) | 0.0202 |
+| blend_c | 0.6857 | 0.6850 | -0.00070 (0.00020) | -3.44 | -0.00017 (-1.38) | +0.141% (0.041) | 0.0090 | +0.80 (+9.2) | 0.0195 |
+| calib | 0.6857 | 0.6851 | -0.00053 (0.00018) | -2.89 | n/a | +0.107% (0.037) | 0.0056 | +0.79 (+8.0) | 0.0194 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -3.78% [-4.7, -2.9]; always under at best price ROI -0.88% [-1.9, +0.0]; always over at med price ROI -9.30% [-10.2, -8.4]; always over at best price ROI -6.35% [-7.2, -5.4].
+
+#### season 2024
+
+n = 88,110 props, 214 game dates, over rate 0.484, market ECE 0.0116
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6852 | 0.6849 | -0.00024 (0.00020) | -1.23 | -0.00006 (-0.46) | +0.049% (0.040) | 0.0067 | +0.60 (+7.2) | 0.0190 |
+| gbdt | 0.6852 | 0.6847 | -0.00044 (0.00019) | -2.29 | -0.00025 (-2.06) | +0.088% (0.039) | 0.0066 | +0.71 (+7.7) | 0.0182 |
+| auto | 0.6852 | 0.6849 | -0.00024 (0.00020) | -1.23 | -0.00006 (-0.46) | +0.049% (0.040) | 0.0067 | +0.60 (+7.2) | 0.0190 |
+| blend_c | 0.6852 | 0.6851 | -0.00011 (0.00017) | -0.64 | +0.00008 (+0.68) | +0.022% (0.035) | 0.0079 | +0.56 (+6.2) | 0.0175 |
+| calib | 0.6852 | 0.6850 | -0.00019 (0.00017) | -1.09 | n/a | +0.036% (0.034) | 0.0075 | +0.62 (+5.6) | 0.0175 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -4.67% [-5.4, -3.8]; always under at best price ROI -1.53% [-2.3, -0.6]; always over at med price ROI -8.67% [-9.6, -7.9]; always over at best price ROI -5.44% [-6.4, -4.7].
+
+#### season 2025 (HELD OUT, scored once)
+
+n = 86,504 props, 212 game dates, over rate 0.481, market ECE 0.0137
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6873 | 0.6868 | -0.00055 (0.00017) | -3.28 | -0.00026 (-2.55) | +0.110% (0.034) | 0.0055 | +0.83 (+8.2) | 0.0164 |
+| gbdt | 0.6873 | 0.6868 | -0.00053 (0.00012) | -4.50 | -0.00023 (-2.81) | +0.105% (0.024) | 0.0065 | +1.22 (+7.6) | 0.0108 |
+| auto | 0.6873 | 0.6868 | -0.00053 (0.00012) | -4.50 | -0.00023 (-2.81) | +0.105% (0.024) | 0.0065 | +1.22 (+7.6) | 0.0108 |
+| blend_c | 0.6873 | 0.6866 | -0.00072 (0.00016) | -4.58 | -0.00043 (-4.32) | +0.143% (0.031) | 0.0056 | +0.97 (+9.4) | 0.0160 |
+| calib | 0.6873 | 0.6870 | -0.00029 (0.00013) | -2.30 | n/a | +0.059% (0.026) | 0.0061 | +0.74 (+7.2) | 0.0156 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -4.04% [-4.7, -3.3]; always under at best price ROI +0.76% [-0.1, +1.7]; always over at med price ROI -9.20% [-10.0, -8.5]; always over at best price ROI -4.13% [-5.0, -3.3].
+
+##### ROI, development folds pooled, model `ridge` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 3200 | +3.15% [+0.2, +6.3] | 0.556 | -6.34% | +9.49% [+6.5, +12.6] | n/a (0) | [+0.2, +6.3] |
+| med | 4-6% | 1033 | +8.83% [+3.3, +14.2] | 0.583 | -6.40% | +15.23% [+9.7, +20.6] | n/a (0) | [+3.3, +14.2] |
+| med | 6-8% | 417 | +4.26% [-4.6, +12.6] | 0.561 | -6.37% | +10.62% [+1.8, +18.9] | n/a (0) | [-4.6, +12.6] |
+| med | 8+% | 204 | +6.35% [-5.1, +18.2] | 0.569 | -6.44% | +12.78% [+1.2, +24.6] | n/a (0) | [-5.1, +18.2] |
+| best | 2-4% | 19141 | +2.59% [+1.2, +4.0] | 0.522 | -0.31% | +2.90% [+1.5, +4.3] | +1.28% (5463) | [-1.8, +4.2] |
+| best | 4-6% | 5509 | +7.78% [+5.0, +10.5] | 0.542 | +1.45% | +6.34% [+3.5, +9.1] | +5.57% (1061) | [-3.9, +8.4] |
+| best | 6-8% | 1770 | +8.97% [+4.3, +14.4] | 0.545 | +2.78% | +6.18% [+1.4, +11.6] | +17.96% (357) | [-20.8, +2.4] |
+| best | 8+% | 1140 | +19.54% [+12.7, +26.2] | 0.569 | +9.63% | +9.91% [+3.4, +16.1] | +26.07% (382) | [-17.9, +4.1] |
+| med | all >= 2% | 4854 | +4.59% [+2.3, +7.1] | | -6.36% | +10.95% [+8.7, +13.4] | n/a (0) | [+2.3, +7.1] |
+| best | all >= 2% | 27560 | +4.74% [+3.5, +6.0] | | +0.65% | +4.09% [+2.9, +5.4] | +4.03% (7263) | [-1.8, +3.2] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 27560 | +0.12% | | | | model - control +4.62% | [+3.2, +6.1] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 27560 | +3.16% | | | | model - control +1.58% | [+0.4, +2.8] |
+
+Edge-bucket monotonicity at the best price: 3 of 3 steps up, rank correlation +1.00.
+No-model control, all buckets pooled (best-quote vs consensus alone): 7263 bets at >= 2%, ROI +4.03%, market-expected +8.17%, excess -4.14%.
+
+##### per stat, development folds pooled, model `ridge`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| assists | 34828 | -0.00017 (0.00014) | -1.24 | +0.035% | +0.76 (+3.7) | 3502 | +5.27% | -0.23% | +7.31% |
+| points | 35021 | -0.00020 (0.00024) | -0.84 | +0.040% | +0.59 (+5.4) | 4307 | +1.41% | +0.69% | -8.52% |
+| pra | 33623 | -0.00033 (0.00018) | -1.88 | +0.066% | +0.78 (+5.2) | 1285 | +1.63% | -0.29% | -6.27% |
+| rebounds | 35369 | -0.00142 (0.00036) | -3.93 | +0.283% | +0.80 (+10.4) | 10319 | +6.60% | +7.19% | +3.10% |
+| threes | 32377 | -0.00083 (0.00034) | -2.44 | +0.167% | +0.72 (+8.0) | 8147 | +4.41% | +4.49% | +7.36% |
+
+Residual quintiles, `ridge` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 34244 | -4.21 pts | -3.24 pts |
+| 2 | 34244 | -2.39 pts | -1.96 pts |
+| 3 | 34244 | -1.65 pts | -1.01 pts |
+| 4 | 34243 | -0.93 pts | -0.67 pts |
+| 5 | 34243 | +0.39 pts | +0.61 pts |
+
+##### ROI, development folds pooled, model `gbdt` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 618 | +7.10% [-0.3, +14.9] | 0.528 | -5.94% | +13.04% [+5.6, +20.8] | n/a (0) | [-0.3, +14.9] |
+| med | 4-6% | 0 | | | | | n/a (0) | |
+| med | 6-8% | 0 | | | | | n/a (0) | |
+| med | 8+% | 0 | | | | | n/a (0) | |
+| best | 2-4% | 20359 | +3.06% [+1.5, +4.5] | 0.525 | -0.42% | +3.49% [+1.9, +4.9] | +1.28% (5463) | [-1.6, +4.7] |
+| best | 4-6% | 4718 | +6.59% [+3.5, +9.6] | 0.528 | +3.15% | +3.44% [+0.4, +6.4] | +5.57% (1061) | [-5.6, +7.5] |
+| best | 6-8% | 1007 | +8.65% [+2.0, +15.1] | 0.521 | +8.09% | +0.56% [-6.3, +7.1] | +17.96% (357) | [-21.7, +2.3] |
+| best | 8+% | 544 | +27.24% [+16.6, +38.8] | 0.559 | +22.10% | +5.14% [-5.0, +15.2] | +26.07% (382) | [-8.7, +9.9] |
+| med | all >= 2% | 618 | +7.10% [-0.3, +14.9] | | -5.94% | +13.04% [+5.6, +20.8] | n/a (0) | [-0.3, +14.9] |
+| best | all >= 2% | 26628 | +4.39% [+3.0, +5.7] | | +0.99% | +3.40% [+2.0, +4.7] | +4.03% (7263) | [-2.2, +2.9] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 26628 | +0.19% | | | | model - control +4.21% | [+2.4, +5.7] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 26628 | +3.28% | | | | model - control +1.11% | [-0.2, +2.3] |
+
+Edge-bucket monotonicity at the best price: 3 of 3 steps up, rank correlation +1.00.
+No-model control, all buckets pooled (best-quote vs consensus alone): 7263 bets at >= 2%, ROI +4.03%, market-expected +8.17%, excess -4.14%.
+
+##### per stat, development folds pooled, model `gbdt`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| assists | 34828 | -0.00009 (0.00017) | -0.50 | +0.020% | +0.59 (+3.8) | 4518 | +4.77% | +0.60% | +7.31% |
+| points | 35021 | -0.00028 (0.00024) | -1.15 | +0.056% | +0.63 (+5.7) | 4926 | +0.63% | +0.87% | -8.52% |
+| pra | 33623 | -0.00034 (0.00026) | -1.32 | +0.069% | +0.64 (+6.0) | 3368 | +0.52% | +1.43% | -6.27% |
+| rebounds | 35369 | -0.00152 (0.00028) | -5.36 | +0.303% | +1.03 (+10.4) | 8457 | +6.33% | +5.95% | +3.10% |
+| threes | 32377 | -0.00096 (0.00026) | -3.74 | +0.195% | +0.95 (+8.0) | 5359 | +6.92% | +5.32% | +7.36% |
+
+Residual quintiles, `gbdt` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 34244 | -4.00 pts | -3.19 pts |
+| 2 | 34244 | -2.63 pts | -2.07 pts |
+| 3 | 34244 | -1.58 pts | -1.59 pts |
+| 4 | 34243 | -0.81 pts | +0.05 pts |
+| 5 | 34243 | +0.10 pts | +0.53 pts |
+
+##### ROI, held-out 2025, model `ridge` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 794 | -3.75% [-10.9, +2.7] | 0.524 | -5.99% | +2.24% [-5.0, +8.9] | +4.87% (12) | [-64.1, +52.5] |
+| med | 4-6% | 181 | +9.08% [-4.1, +22.0] | 0.591 | -6.02% | +15.11% [+2.0, +28.3] | -100.00% (2) | [+5.0, +121.8] |
+| med | 6-8% | 51 | -2.08% [-27.5, +22.1] | 0.529 | -4.99% | +2.91% [-22.9, +27.3] | n/a (0) | [-27.5, +22.1] |
+| med | 8+% | 23 | +10.21% [-24.5, +44.4] | 0.565 | -4.40% | +14.61% [-20.4, +49.3] | -100.00% (1) | [-16.3, +138.8] |
+| best | 2-4% | 10730 | +4.30% [+2.4, +6.1] | 0.522 | +1.85% | +2.45% [+0.6, +4.3] | +5.04% (6705) | [-3.6, +2.2] |
+| best | 4-6% | 4248 | +6.56% [+3.8, +9.4] | 0.520 | +5.34% | +1.23% [-1.6, +4.1] | +6.88% (2097) | [-5.6, +5.1] |
+| best | 6-8% | 1644 | +6.69% [+2.5, +10.8] | 0.509 | +9.12% | -2.43% [-6.9, +1.5] | +2.49% (696) | [-5.0, +13.0] |
+| best | 8+% | 1649 | +68.33% [+49.2, +93.4] | 0.491 | +64.56% | +3.77% [-7.4, +18.6] | +85.15% (1242) | [-30.4, -8.6] |
+| med | all >= 2% | 1049 | -1.15% [-7.4, +4.5] | | -5.91% | +4.76% [-1.6, +10.4] | -16.11% (15) | [-37.7, +66.0] |
+| best | all >= 2% | 18271 | +10.82% [+8.0, +13.5] | | +8.98% | +1.85% [-0.2, +3.8] | +14.50% (10740) | [-6.0, -1.3] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 18271 | +7.78% | | | | model - control +3.05% | [+1.5, +4.6] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 18271 | +9.67% | | | | model - control +1.15% | [+0.1, +2.3] |
+
+Edge-bucket monotonicity at the best price: 3 of 3 steps up, rank correlation +1.00.
+No-model control, all buckets pooled (best-quote vs consensus alone): 10740 bets at >= 2%, ROI +14.50%, market-expected +16.54%, excess -2.04%.
+
+##### per stat, held-out 2025, model `ridge`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| assists | 16186 | -0.00048 (0.00017) | -2.83 | +0.096% | +1.33 (+4.6) | 3244 | +18.04% | +0.26% | +19.09% |
+| points | 19485 | +0.00004 (0.00023) | +0.15 | -0.007% | +0.47 (+2.6) | 2862 | +8.21% | -2.17% | +13.03% |
+| pra | 15970 | -0.00027 (0.00023) | -1.17 | +0.054% | +0.82 (+3.0) | 1037 | -1.15% | -7.25% | +1.29% |
+| rebounds | 19051 | -0.00078 (0.00039) | -2.00 | +0.157% | +0.75 (+6.1) | 7225 | +12.02% | +3.80% | +16.70% |
+| threes | 15812 | -0.00137 (0.00036) | -3.85 | +0.273% | +1.10 (+7.1) | 3903 | +7.71% | +4.91% | +9.33% |
+
+Residual quintiles, `ridge` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 17301 | -3.38 pts | -2.66 pts |
+| 2 | 17301 | -1.96 pts | -1.45 pts |
+| 3 | 17301 | -1.43 pts | -1.50 pts |
+| 4 | 17301 | -0.96 pts | -1.34 pts |
+| 5 | 17300 | +0.01 pts | +0.12 pts |
+
+##### ROI, held-out 2025, model `gbdt` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 38 | -3.68% [-35.9, +24.4] | 0.474 | +1.95% | -5.64% [-38.6, +22.7] | +4.87% (12) | [-62.4, +46.9] |
+| med | 4-6% | 5 | -16.82% [-100.0, +76.1] | 0.400 | +7.23% | -24.05% [-109.4, +68.9] | -100.00% (2) | [-4.5, +170.5] |
+| med | 6-8% | 1 | -100.00% [-100.0, -100.0] | 0.000 | +12.44% | -112.44% [-112.4, -112.4] | n/a (0) | [-100.0, -100.0] |
+| med | 8+% | 1 | -100.00% [-100.0, -100.0] | 0.000 | +19.79% | -119.79% [-119.8, -119.8] | -100.00% (1) | [+0.0, +0.0] |
+| best | 2-4% | 8200 | +4.50% [+2.7, +6.5] | 0.511 | +3.81% | +0.69% [-1.1, +2.8] | +5.04% (6705) | [-3.2, +2.4] |
+| best | 4-6% | 2991 | +5.55% [+1.9, +9.6] | 0.501 | +8.11% | -2.56% [-6.2, +1.6] | +6.88% (2097) | [-6.0, +4.1] |
+| best | 6-8% | 1045 | +5.74% [-1.3, +12.9] | 0.488 | +13.00% | -7.26% [-14.3, -0.2] | +2.49% (696) | [-4.7, +11.0] |
+| best | 8+% | 1320 | +81.67% [+57.9, +112.4] | 0.470 | +79.37% | +2.30% [-12.0, +19.6] | +85.15% (1242) | [-8.8, +0.6] |
+| med | all >= 2% | 45 | -9.42% [-34.4, +18.0] | | +3.17% | -12.59% [-37.1, +15.1] | -16.11% (15) | [-48.7, +57.0] |
+| best | all >= 2% | 13556 | +12.34% [+8.9, +15.6] | | +12.83% | -0.48% [-2.6, +1.8] | +14.50% (10740) | [-3.9, -0.3] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 13556 | +10.79% | | | | model - control +1.55% | [+0.1, +3.0] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 13556 | +12.69% | | | | model - control -0.35% | [-1.7, +0.8] |
+
+Edge-bucket monotonicity at the best price: 3 of 3 steps up, rank correlation +1.00.
+No-model control, all buckets pooled (best-quote vs consensus alone): 10740 bets at >= 2%, ROI +14.50%, market-expected +16.54%, excess -2.04%.
+
+##### per stat, held-out 2025, model `gbdt`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| assists | 16186 | -0.00047 (0.00016) | -2.99 | +0.095% | +1.47 (+4.6) | 3226 | +18.38% | +0.36% | +19.09% |
+| points | 19485 | -0.00021 (0.00017) | -1.24 | +0.043% | +0.80 (+3.3) | 2201 | +9.38% | -4.29% | +13.03% |
+| pra | 15970 | -0.00025 (0.00022) | -1.13 | +0.050% | +0.82 (+2.9) | 1003 | -1.70% | -8.06% | +1.29% |
+| rebounds | 19051 | -0.00084 (0.00023) | -3.68 | +0.168% | +1.33 (+5.9) | 4997 | +14.70% | +1.53% | +16.70% |
+| threes | 15812 | -0.00088 (0.00019) | -4.56 | +0.175% | +1.99 (+6.1) | 2129 | +7.34% | +1.02% | +9.33% |
+
+Residual quintiles, `gbdt` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 17301 | -2.23 pts | -2.17 pts |
+| 2 | 17301 | -1.62 pts | -1.90 pts |
+| 3 | 17301 | -1.01 pts | -2.27 pts |
+| 4 | 17301 | -0.42 pts | -0.63 pts |
+| 5 | 17300 | +0.05 pts | +0.14 pts |
+
+Verdicts on the held-out season (all four checks must hold; bars set before this season was scored: log-loss z vs market <= -2.58, z vs the calibration-only model <= -1.96, residual-slope t >= 2.0 with b > 0, best-price >= 2% ROI above the same-number-of-bets line-shopping control with the paired CI above 0):
+
+- ridge: CLEARS | logloss_z_vs_market=yes, logloss_z_vs_calibration=yes, slope_t=yes, roi_beats_matched_line_shopping_control=yes
+- gbdt: CLEARS | logloss_z_vs_market=yes, logloss_z_vs_calibration=yes, slope_t=yes, roi_beats_matched_line_shopping_control=yes
+- auto: CLEARS | logloss_z_vs_market=yes, logloss_z_vs_calibration=yes, slope_t=yes, roi_beats_matched_line_shopping_control=yes
+
+Sharp-vs-soft skew (Novig / ProphetX only quote from the 2025 season, so this CANNOT be trained on history; exploratory):
+
+```
+{
+ "n": 51832,
+ "seasons": [
+  2025
+ ],
+ "coverage": 0.5991861648016277,
+ "mean_skew": -0.0142791419892905,
+ "sd_skew": 0.07444295767176436,
+ "corr_skew_vs_realised_gap": 0.02090933585779347,
+ "cv_logloss": {
+  "d": -0.0006309775781643954,
+  "se": 0.00016827272479072697,
+  "z": -3.7497317461823543,
+  "ll_model": 0.6876372568576211,
+  "ll_market": 0.6882682344357856
+ },
+ "cv_slope": {
+  "b": 0.9275646800067141,
+  "se": 0.1138870346697967,
+  "t": 8.144602962892913,
+  "sd_gap": 0.010390262929294415
+ }
+}
+```
+
+
+### Post-hoc robustness (scripts.props_residual_posthoc)
+
+
+## development folds: n=171218
+
+paired log loss a - b (negative = a better), date-clustered z:
+      a       b        d      se        z
+  ridge     mkt -0.00059 0.00015 -3.97446
+  ridge    gbdt  0.00005 0.00006  0.78535
+  ridge blend_c -0.00019 0.00005 -3.52794
+  ridge   calib -0.00024 0.00009 -2.53912
+   gbdt     mkt -0.00064 0.00015 -4.30414
+   gbdt   ridge -0.00005 0.00006 -0.78535
+   gbdt blend_c -0.00024 0.00007 -3.33767
+   gbdt   calib -0.00028 0.00009 -3.09189
+blend_c     mkt -0.00040 0.00013 -2.95883
+blend_c   ridge  0.00019 0.00005  3.52794
+blend_c    gbdt  0.00024 0.00007  3.33767
+blend_c   calib -0.00004 0.00008 -0.53328
+  calib     mkt -0.00035 0.00013 -2.81255
+  calib   ridge  0.00024 0.00009  2.53912
+  calib    gbdt  0.00028 0.00009  3.09189
+  calib blend_c  0.00004 0.00008  0.53328
+
+per stat, d LL vs market (z):
+    stat     n           ridge            gbdt         blend_c           calib
+ assists 34828 -0.00017 (-1.2) -0.00009 (-0.5) +0.00028 (+1.5) +0.00003 (+0.6)
+  points 35021 -0.00020 (-0.8) -0.00028 (-1.1) -0.00024 (-1.7) -0.00007 (-0.3)
+     pra 33623 -0.00033 (-1.9) -0.00034 (-1.3) -0.00029 (-2.0) -0.00025 (-1.3)
+rebounds 35369 -0.00142 (-3.9) -0.00152 (-5.4) -0.00099 (-3.0) -0.00094 (-3.6)
+  threes 32377 -0.00083 (-2.4) -0.00096 (-3.7) -0.00076 (-2.3) -0.00054 (-1.8)
+
+by month, p_ridge:
+  month     n        d        z
+2023-10  3454 -0.00036 -0.45004
+2023-11 14039 -0.00076 -1.52876
+2023-12 12277 -0.00112 -2.14487
+2024-01 14581 -0.00156 -2.85293
+2024-02 10876 -0.00067 -1.32506
+2024-03 14631 -0.00076 -1.30274
+2024-04  9793 -0.00112 -1.43309
+2024-05  3069 -0.00026 -0.24816
+2024-10  4454  0.00050  0.61761
+2024-11 13020  0.00008  0.18012
+2024-12 12688 -0.00060 -1.15620
+2025-01 16025 -0.00077 -1.94676
+2025-02 12641  0.00002  0.03405
+2025-03 16027 -0.00015 -0.31791
+2025-04  9613  0.00062  0.83572
+2025-05  3027 -0.00227 -1.89709
+
+by month, p_gbdt:
+  month     n        d        z
+2023-10  3454  0.00000  0.00853
+2023-11 14039 -0.00061 -1.10333
+2023-12 12277 -0.00089 -1.68166
+2024-01 14581 -0.00160 -2.87916
+2024-02 10876 -0.00059 -0.98004
+2024-03 14631 -0.00054 -0.98244
+2024-04  9793 -0.00101 -1.22723
+2024-05  3069 -0.00059 -0.50412
+2024-10  4454 -0.00008 -0.10817
+2024-11 13020 -0.00003 -0.07410
+2024-12 12688 -0.00076 -1.47091
+2025-01 16025 -0.00084 -2.04472
+2025-02 12641 -0.00021 -0.38127
+2025-03 16027 -0.00017 -0.36566
+2025-04  9613 -0.00010 -0.15473
+2025-05  3027 -0.00197 -1.71643
+
+ROI at the MEDIAN book price by minimum model edge (flat 1u, one bet per prop):
+  model  min_edge  n_bets     roi             ci  mkt_expected
+  ridge      0.00   20875  0.0005   [-1.1, +1.5]       -0.0632
+  ridge      0.01    9565  0.0094   [-1.3, +2.6]       -0.0634
+  ridge      0.02    4854  0.0459   [+2.3, +7.0]       -0.0636
+   gbdt      0.00   26330 -0.0094   [-2.3, +0.3]       -0.0637
+   gbdt      0.01    7272  0.0119   [-1.4, +4.0]       -0.0629
+   gbdt      0.02     618  0.0710  [-1.0, +14.6]       -0.0594
+blend_c      0.00   17402 -0.0055   [-1.8, +0.9]       -0.0633
+blend_c      0.01    8627 -0.0025   [-1.9, +1.6]       -0.0633
+blend_c      0.02    4431  0.0350   [+0.9, +6.0]       -0.0635
+  calib      0.00     931 -0.0565  [-11.3, +0.6]       -0.0533
+  calib      0.01      34  0.0765 [-17.4, +34.0]       -0.0592
+  calib      0.02       9  0.0894 [-46.0, +63.1]       -0.0583
+    mkt      0.00       0     NaN                          NaN
+    mkt      0.01       0     NaN                          NaN
+    mkt      0.02       0     NaN                          NaN
+
+## held-out 2025: n=86504
+
+paired log loss a - b (negative = a better), date-clustered z:
+      a       b        d      se        z
+  ridge     mkt -0.00055 0.00017 -3.27662
+  ridge    gbdt -0.00003 0.00008 -0.31762
+  ridge blend_c  0.00017 0.00007  2.37375
+  ridge   calib -0.00026 0.00010 -2.55274
+   gbdt     mkt -0.00053 0.00012 -4.49695
+   gbdt   ridge  0.00003 0.00008  0.31762
+   gbdt blend_c  0.00019 0.00009  2.22887
+   gbdt   calib -0.00023 0.00008 -2.80887
+blend_c     mkt -0.00072 0.00016 -4.58424
+blend_c   ridge -0.00017 0.00007 -2.37375
+blend_c    gbdt -0.00019 0.00009 -2.22887
+blend_c   calib -0.00043 0.00010 -4.31520
+  calib     mkt -0.00029 0.00013 -2.30072
+  calib   ridge  0.00026 0.00010  2.55274
+  calib    gbdt  0.00023 0.00008  2.80887
+  calib blend_c  0.00043 0.00010  4.31520
+
+per stat, d LL vs market (z):
+    stat     n           ridge            gbdt         blend_c           calib
+ assists 16186 -0.00048 (-2.8) -0.00047 (-3.0) -0.00057 (-2.5) -0.00015 (-2.4)
+  points 19485 +0.00004 (+0.2) -0.00021 (-1.2) -0.00032 (-2.0) -0.00026 (-1.2)
+     pra 15970 -0.00027 (-1.2) -0.00025 (-1.1) -0.00029 (-1.5) -0.00025 (-1.2)
+rebounds 19051 -0.00078 (-2.0) -0.00084 (-3.7) -0.00082 (-2.2) -0.00001 (-0.0)
+  threes 15812 -0.00137 (-3.8) -0.00088 (-4.6) -0.00169 (-4.6) -0.00087 (-3.0)
+
+by month, p_ridge:
+  month     n        d        z
+2025-10  5365  0.00007  0.12169
+2025-11 15184 -0.00042 -1.16584
+2025-12 13305 -0.00040 -0.90472
+2026-01 16027 -0.00103 -2.58652
+2026-02 11185 -0.00081 -1.39138
+2026-03 14579 -0.00058 -1.61072
+2026-04  7612 -0.00008 -0.12380
+2026-05  2822 -0.00092 -0.91435
+
+by month, p_gbdt:
+  month     n        d        z
+2025-10  5365  0.00001  0.03247
+2025-11 15184 -0.00050 -1.96742
+2025-12 13305 -0.00051 -1.53925
+2026-01 16027 -0.00072 -2.48102
+2026-02 11185 -0.00074 -2.20120
+2026-03 14579 -0.00044 -1.69035
+2026-04  7612 -0.00029 -0.64132
+2026-05  2822 -0.00109 -1.69649
+
+ROI at the MEDIAN book price by minimum model edge (flat 1u, one bet per prop):
+  model  min_edge  n_bets     roi             ci  mkt_expected
+  ridge      0.00    5131  0.0001   [-2.7, +2.4]       -0.0605
+  ridge      0.01    2193  0.0001   [-4.1, +3.8]       -0.0599
+  ridge      0.02    1049 -0.0115   [-6.9, +4.6]       -0.0591
+   gbdt      0.00     370 -0.0190  [-10.8, +6.9]       -0.0203
+   gbdt      0.01      99  0.0373 [-13.6, +17.9]        0.0114
+   gbdt      0.02      45 -0.0942 [-33.8, +15.2]        0.0317
+blend_c      0.00    5311  0.0240   [-0.3, +5.4]       -0.0612
+blend_c      0.01    2423  0.0219   [-2.3, +6.3]       -0.0604
+blend_c      0.02    1247  0.0135   [-5.2, +7.4]       -0.0601
+  calib      0.00     525 -0.0578  [-13.8, +1.6]       -0.0240
+  calib      0.01     142 -0.1708  [-29.0, -4.0]        0.0016
+  calib      0.02      54 -0.2705  [-48.6, -4.3]        0.0240
+    mkt      0.00     107 -0.0791  [-23.6, +7.3]        0.0216
+    mkt      0.01      41  0.1516 [-10.5, +46.2]        0.0459
+    mkt      0.02      15 -0.1611 [-64.3, +24.9]        0.0761
```

#### docs/analysis/props_market_residual_2026-11-05_tables_nfl.md (+435/-0)

```diff
diff --git a/docs/analysis/props_market_residual_2026-11-05_tables_nfl.md b/docs/analysis/props_market_residual_2026-11-05_tables_nfl.md
new file mode 100644
index 0000000..11be69d
--- /dev/null
+++ b/docs/analysis/props_market_residual_2026-11-05_tables_nfl.md
@@ -0,0 +1,435 @@
+# Props market-residual model: generated tables, NFL (2026-11-05)
+
+Unedited output of `python -m nfl.props.residual run --report-holdout` (the held-out season 2025 is scored once; 2026 is the partial season
+after it, weeks 1-5 at the time of writing). The post-hoc section at the end comes from `scripts.props_residual_posthoc`, run AFTER the
+held-out season was scored. The reading is in `props_market_residual_2026-11-05.md`.
+
+### NFL: market-residual model, walk-forward (UNVALIDATED)
+
+Seasons in the table: [2021, 2022, 2023, 2024, 2025, 2026]; rows by season {2021: 4379, 2022: 4466, 2023: 5994, 2024: 6798, 2025: 8632, 2026: 3165}; rows by stat {'interceptions': 1454, 'pass_attempts': 1265, 'pass_completions': 1680, 'pass_tds': 1794, 'pass_yds': 1301, 'rec_yds': 9283, 'receptions': 9130, 'rush_attempts': 3080, 'rush_yds': 4447}.
+Held-out season: 2025 (SCORED in this run).
+
+Folds (hyper-parameters chosen on the season before the test season; `valid d` = paired log-loss gain of the best grid point vs the market there, negative = better):
+
+| test season | n train | n test | ridge (lam_main, lam_stat) | gbdt (depth, rounds) | valid d ridge | valid d gbdt |
+|---|---|---|---|---|---|---|
+| 2023 | 8845 | 5994 | [1000000.0, 300000.0] | [2.0, 60.0] | -0.00072 | -0.00169 |
+| 2024 | 14839 | 6798 | [100000.0, 30000.0] | [2.0, 60.0] | +0.00290 | +0.00124 |
+| 2025 | 21637 | 8632 | [1000000.0, 300000.0] | [2.0, 60.0] | +0.00009 | -0.00032 |
+| 2026 | 30269 | 3165 | [1000000.0, 3000.0] | [2.0, 60.0] | -0.00032 | -0.00014 |
+
+#### development folds pooled (seasons the inner validation could still see)
+
+n = 12,792 props, 114 game dates, over rate 0.493, market ECE 0.0165
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6876 | 0.6890 | +0.00143 (0.00076) | +1.88 | -0.00187 (-3.02) | -0.288% (0.153) | 0.0240 | +0.08 (+0.4) | 0.0280 |
+| gbdt | 0.6876 | 0.6880 | +0.00041 (0.00060) | +0.69 | -0.00288 (-4.49) | -0.084% (0.120) | 0.0150 | +0.28 (+0.9) | 0.0188 |
+| auto | 0.6876 | 0.6882 | +0.00058 (0.00046) | +1.27 | -0.00272 (-3.48) | -0.117% (0.092) | 0.0162 | +0.05 (+0.1) | 0.0109 |
+| blend_c | 0.6876 | 0.6901 | +0.00245 (0.00090) | +2.72 | -0.00085 (-1.11) | -0.477% (0.178) | 0.0243 | +0.00 (+0.0) | 0.0294 |
+| calib | 0.6876 | 0.6909 | +0.00330 (0.00091) | +3.62 | n/a | -0.582% (0.163) | 0.0263 | +0.04 (+0.3) | 0.0334 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -5.64% [-8.2, -3.3]; always under at best price ROI -3.09% [-5.7, -0.7]; always over at med price ROI -7.16% [-9.6, -4.6]; always over at best price ROI -4.42% [-6.9, -1.8].
+
+#### season 2023
+
+n = 5,994 props, 56 game dates, over rate 0.500, market ECE 0.0125
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6883 | 0.6913 | +0.00294 (0.00129) | +2.29 | -0.00114 (-1.19) | -0.587% (0.257) | 0.0382 | -0.05 (-0.2) | 0.0362 |
+| gbdt | 0.6883 | 0.6896 | +0.00124 (0.00099) | +1.26 | -0.00284 (-3.20) | -0.248% (0.198) | 0.0263 | +0.05 (+0.1) | 0.0233 |
+| auto | 0.6883 | 0.6896 | +0.00124 (0.00099) | +1.26 | -0.00284 (-3.20) | -0.248% (0.198) | 0.0263 | +0.05 (+0.1) | 0.0233 |
+| blend_c | 0.6883 | 0.6933 | +0.00496 (0.00161) | +3.08 | +0.00088 (+0.68) | -0.959% (0.316) | 0.0422 | -0.13 (-0.6) | 0.0377 |
+| calib | 0.6883 | 0.6924 | +0.00408 (0.00134) | +3.05 | n/a | -0.811% (0.268) | 0.0349 | +0.04 (+0.3) | 0.0414 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -6.77% [-10.1, -3.4]; always under at best price ROI -4.23% [-7.6, -0.8]; always over at med price ROI -5.97% [-9.0, -2.5]; always over at best price ROI -3.20% [-6.3, +0.4].
+
+#### season 2024
+
+n = 6,798 props, 58 game dates, over rate 0.487, market ECE 0.0286
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6870 | 0.6871 | +0.00010 (0.00086) | +0.12 | -0.00251 (-3.15) | -0.023% (0.173) | 0.0186 | +0.44 (+0.9) | 0.0207 |
+| gbdt | 0.6870 | 0.6866 | -0.00032 (0.00070) | -0.45 | -0.00293 (-3.16) | +0.062% (0.142) | 0.0228 | +0.76 (+1.3) | 0.0149 |
+| auto | 0.6870 | 0.6870 | +0.00000 (0.00000) | +nan | -0.00261 (-2.08) | +0.000% (0.000) | 0.0286 | +nan (+nan) | 0.0000 |
+| blend_c | 0.6870 | 0.6872 | +0.00024 (0.00082) | +0.29 | -0.00237 (-2.97) | -0.051% (0.165) | 0.0192 | +0.39 (+1.1) | 0.0220 |
+| calib | 0.6870 | 0.6896 | +0.00261 (0.00125) | +2.08 | n/a | -0.380% (0.194) | 0.0220 | +0.04 (+0.2) | 0.0264 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -4.65% [-8.3, -0.4]; always under at best price ROI -2.08% [-5.8, +2.4]; always over at med price ROI -8.21% [-12.7, -4.5]; always over at best price ROI -5.49% [-10.1, -1.6].
+
+#### season 2025 (HELD OUT, scored once)
+
+n = 8,632 props, 57 game dates, over rate 0.487, market ECE 0.0100
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6886 | 0.6886 | -0.00001 (0.00042) | -0.01 | -0.00031 (-0.93) | +0.004% (0.085) | 0.0146 | +0.52 (+1.4) | 0.0171 |
+| gbdt | 0.6886 | 0.6885 | -0.00014 (0.00028) | -0.50 | -0.00045 (-1.12) | +0.029% (0.056) | 0.0143 | +0.74 (+1.6) | 0.0103 |
+| auto | 0.6886 | 0.6885 | -0.00014 (0.00028) | -0.50 | -0.00045 (-1.12) | +0.029% (0.056) | 0.0143 | +0.74 (+1.6) | 0.0103 |
+| blend_c | 0.6886 | 0.6883 | -0.00032 (0.00045) | -0.70 | -0.00062 (-1.52) | +0.068% (0.090) | 0.0151 | +0.68 (+2.8) | 0.0181 |
+| calib | 0.6886 | 0.6889 | +0.00030 (0.00056) | +0.55 | n/a | -0.053% (0.109) | 0.0111 | +0.37 (+1.4) | 0.0198 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -5.08% [-7.3, -2.9]; always under at best price ROI -1.05% [-3.3, +1.3]; always over at med price ROI -7.99% [-10.4, -5.5]; always over at best price ROI -4.09% [-6.6, -1.5].
+
+#### season 2026
+
+n = 3,165 props, 16 game dates, over rate 0.486, market ECE 0.0177
+
+| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |
+|---|---|---|---|---|---|---|---|---|---|
+| ridge | 0.6890 | 0.6890 | +0.00005 (0.00110) | +0.05 | +0.00070 (+1.17) | -0.011% (0.222) | 0.0138 | +0.47 (+0.7) | 0.0164 |
+| gbdt | 0.6890 | 0.6894 | +0.00046 (0.00048) | +0.95 | +0.00110 (+2.11) | -0.092% (0.097) | 0.0134 | -0.32 (-0.4) | 0.0099 |
+| auto | 0.6890 | 0.6890 | +0.00005 (0.00110) | +0.05 | +0.00070 (+1.17) | -0.011% (0.222) | 0.0138 | +0.47 (+0.7) | 0.0164 |
+| blend_c | 0.6890 | 0.6893 | +0.00034 (0.00114) | +0.29 | +0.00098 (+1.53) | -0.069% (0.231) | 0.0261 | +0.31 (+0.5) | 0.0174 |
+| calib | 0.6890 | 0.6883 | -0.00065 (0.00076) | -0.85 | n/a | +0.120% (0.150) | 0.0200 | +0.75 (+2.6) | 0.0173 |
+
+No-information controls (every prop, flat 1u): always under at med price ROI -4.26% [-8.1, -0.2]; always under at best price ROI -0.26% [-4.2, +3.9]; always over at med price ROI -7.77% [-12.5, -3.5]; always over at best price ROI -3.07% [-8.0, +1.5].
+
+##### ROI, development folds pooled, model `ridge` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 8 | -2.18% [-100.0, +56.5] | 0.500 | -6.39% | +4.20% [-93.5, +62.7] | n/a (0) | [-100.0, +56.5] |
+| med | 4-6% | 4 | +44.01% [-51.6, +94.5] | 0.750 | -6.31% | +50.33% [-45.1, +100.5] | n/a (0) | [-51.6, +94.5] |
+| med | 6-8% | 0 | | | | | n/a (0) | |
+| med | 8+% | 0 | | | | | n/a (0) | |
+| best | 2-4% | 1922 | -1.24% [-6.9, +4.6] | 0.491 | -0.88% | -0.36% [-6.0, +5.4] | +4.16% (274) | [-22.4, +11.0] |
+| best | 4-6% | 355 | +0.60% [-8.0, +9.6] | 0.482 | +2.89% | -2.29% [-11.0, +6.7] | +20.24% (47) | [-54.0, +15.9] |
+| best | 6-8% | 61 | -1.57% [-30.8, +25.0] | 0.459 | +8.23% | -9.80% [-39.1, +16.6] | +22.76% (18) | [-76.8, +33.1] |
+| best | 8+% | 24 | +0.23% [-40.6, +43.6] | 0.458 | +122.54% | -122.32% [-342.5, +25.0] | -16.80% (11) | [-39.4, +76.7] |
+| med | all >= 2% | 12 | +13.21% [-43.1, +53.7] | | -6.36% | +19.58% [-36.4, +60.0] | n/a (0) | [-43.1, +53.7] |
+| best | all >= 2% | 2362 | -0.96% [-6.5, +4.3] | | +1.17% | -2.13% [-8.0, +3.5] | +6.61% (350) | [-20.5, +4.9] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 2362 | +1.47% | | | | model - control -2.43% | [-8.4, +3.6] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 2362 | -5.58% | | | | model - control +4.62% | [+1.2, +8.1] |
+
+Edge-bucket monotonicity at the best price: 1 of 2 steps up, rank correlation -0.50.
+No-model control, all buckets pooled (best-quote vs consensus alone): 350 bets at >= 2%, ROI +6.61%, market-expected +14.64%, excess -8.03%.
+
+##### per stat, development folds pooled, model `ridge`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| interceptions | 621 | -0.00013 (0.00266) | -0.05 | +0.041% | +0.57 (+0.7) | 115 | -1.21% | -18.09% | -39.33% |
+| pass_attempts | 612 | +0.00168 (0.00244) | +0.69 | -0.334% | -0.03 (-0.0) | 87 | -2.62% | -1.75% | -33.33% |
+| pass_completions | 625 | +0.00383 (0.00223) | +1.71 | -0.770% | -0.75 (-1.1) | 122 | +0.28% | +0.43% | -9.21% |
+| pass_tds | 641 | +0.00378 (0.00215) | +1.75 | -0.762% | -0.62 (-0.9) | 221 | -8.90% | -11.86% | +13.94% |
+| pass_yds | 416 | +0.00504 (0.00316) | +1.59 | -1.005% | -0.77 (-1.0) | 11 | +9.73% | +9.78% | -47.50% |
+| rec_yds | 3367 | +0.00284 (0.00101) | +2.81 | -0.567% | -0.28 (-1.0) | 289 | -8.98% | -8.40% | +6.35% |
+| receptions | 3508 | +0.00151 (0.00107) | +1.42 | -0.306% | +0.04 (+0.1) | 1014 | -0.98% | -1.48% | +9.67% |
+| rush_attempts | 1354 | -0.00237 (0.00134) | -1.77 | +0.474% | +1.17 (+3.1) | 332 | +7.15% | +7.07% | +7.27% |
+| rush_yds | 1648 | -0.00070 (0.00150) | -0.47 | +0.138% | +0.69 (+1.6) | 171 | +6.69% | +7.27% | +22.40% |
+
+Residual quintiles, `ridge` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 2559 | -3.70 pts | -0.63 pts |
+| 2 | 2559 | -3.62 pts | +0.63 pts |
+| 3 | 2558 | -2.80 pts | -0.48 pts |
+| 4 | 2558 | -2.15 pts | +0.77 pts |
+| 5 | 2558 | -1.68 pts | -2.27 pts |
+
+##### ROI, development folds pooled, model `gbdt` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 0 | | | | | n/a (0) | |
+| med | 4-6% | 0 | | | | | n/a (0) | |
+| med | 6-8% | 0 | | | | | n/a (0) | |
+| med | 8+% | 0 | | | | | n/a (0) | |
+| best | 2-4% | 982 | -2.90% [-11.9, +5.0] | 0.466 | +0.50% | -3.40% [-12.2, +4.5] | +4.16% (274) | [-23.3, +9.0] |
+| best | 4-6% | 154 | +4.73% [-8.9, +17.8] | 0.487 | +4.69% | +0.04% [-13.5, +13.1] | +20.24% (47) | [-47.1, +14.2] |
+| best | 6-8% | 29 | -30.90% [-72.0, +8.8] | 0.310 | +10.87% | -41.77% [-83.2, -1.8] | +22.76% (18) | [-108.0, -2.2] |
+| best | 8+% | 16 | +17.14% [-33.5, +81.5] | 0.500 | +178.67% | -161.53% [-434.1, +57.8] | -16.80% (11) | [-21.9, +106.6] |
+| best | all >= 2% | 1181 | -2.32% [-9.5, +3.6] | | +3.72% | -6.04% [-13.5, +1.0] | +6.61% (350) | [-22.3, +3.1] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 1181 | +3.00% | | | | model - control -5.32% | [-13.4, +2.7] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 1181 | -3.12% | | | | model - control +0.80% | [-5.4, +7.8] |
+
+Edge-bucket monotonicity at the best price: not computable (fewer than 3 buckets with >= 30 bets).
+No-model control, all buckets pooled (best-quote vs consensus alone): 350 bets at >= 2%, ROI +6.61%, market-expected +14.64%, excess -8.03%.
+
+##### per stat, development folds pooled, model `gbdt`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| interceptions | 621 | -0.00165 (0.00168) | -0.98 | +0.330% | +1.79 (+1.4) | 40 | -9.68% | -59.64% | -39.33% |
+| pass_attempts | 612 | -0.00074 (0.00195) | -0.38 | +0.149% | +0.84 (+0.9) | 52 | +6.87% | +7.01% | -33.33% |
+| pass_completions | 625 | +0.00336 (0.00181) | +1.85 | -0.676% | -1.28 (-1.4) | 72 | -12.60% | -13.57% | -9.21% |
+| pass_tds | 641 | +0.00190 (0.00140) | +1.36 | -0.387% | -1.07 (-0.9) | 90 | -10.37% | -19.14% | +13.94% |
+| pass_yds | 416 | +0.00459 (0.00307) | +1.49 | -0.915% | -0.79 (-0.9) | 6 | +2.01% | +0.08% | -47.50% |
+| rec_yds | 3367 | +0.00122 (0.00078) | +1.56 | -0.244% | -0.02 (-0.1) | 120 | -9.52% | -10.09% | +6.35% |
+| receptions | 3508 | +0.00048 (0.00069) | +0.70 | -0.100% | +0.14 (+0.3) | 551 | -0.68% | -2.77% | +9.67% |
+| rush_attempts | 1354 | -0.00198 (0.00094) | -2.10 | +0.397% | +1.65 (+3.0) | 178 | +2.59% | +1.35% | +7.27% |
+| rush_yds | 1648 | -0.00095 (0.00129) | -0.74 | +0.192% | +0.92 (+1.6) | 72 | +2.37% | +1.18% | +22.40% |
+
+Residual quintiles, `gbdt` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 2559 | -3.63 pts | -1.51 pts |
+| 2 | 2559 | -2.36 pts | -0.27 pts |
+| 3 | 2558 | -1.74 pts | -0.27 pts |
+| 4 | 2558 | -1.17 pts | +0.23 pts |
+| 5 | 2558 | -0.34 pts | -0.17 pts |
+
+##### ROI, held-out 2025, model `ridge` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 8 | -24.76% [-80.8, +50.5] | 0.375 | +2.12% | -26.88% [-82.8, +48.3] | +76.92% (1) | [-154.8, +29.0] |
+| med | 4-6% | 1 | +76.92% [+76.9, +76.9] | 1.000 | +6.09% | +70.83% [+70.8, +70.8] | n/a (0) | [+76.9, +76.9] |
+| med | 6-8% | 0 | | | | | n/a (0) | |
+| med | 8+% | 0 | | | | | n/a (0) | |
+| best | 2-4% | 978 | +2.02% [-4.0, +8.0] | 0.492 | +3.48% | -1.46% [-7.5, +4.5] | -1.26% (828) | [-5.2, +12.3] |
+| best | 4-6% | 446 | +1.40% [-9.6, +12.8] | 0.482 | +7.44% | -6.04% [-17.1, +5.4] | +16.22% (281) | [-29.0, +1.2] |
+| best | 6-8% | 156 | +22.44% [+6.4, +38.7] | 0.564 | +12.29% | +10.15% [-5.7, +26.6] | -9.33% (86) | [+8.3, +52.6] |
+| best | 8+% | 72 | +26.32% [-4.7, +53.4] | 0.556 | +24.07% | +2.25% [-28.6, +30.7] | +30.86% (65) | [-26.8, +14.5] |
+| med | all >= 2% | 9 | -13.46% [-77.2, +53.4] | | +2.56% | -16.02% [-79.1, +50.0] | +76.92% (1) | [-137.6, +29.0] |
+| best | all >= 2% | 1652 | +4.84% [-0.0, +9.6] | | +6.28% | -1.44% [-6.5, +3.5] | +3.75% (1260) | [-4.7, +7.5] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 1652 | +3.13% | | | | model - control +1.71% | [-3.4, +7.4] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 1652 | +5.32% | | | | model - control -0.48% | [-4.3, +4.1] |
+
+Edge-bucket monotonicity at the best price: 2 of 3 steps up, rank correlation +0.80.
+No-model control, all buckets pooled (best-quote vs consensus alone): 1260 bets at >= 2%, ROI +3.75%, market-expected +8.81%, excess -5.06%.
+
+##### per stat, held-out 2025, model `ridge`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| interceptions | 419 | -0.00169 (0.00148) | -1.14 | +0.343% | +1.95 (+1.6) | 104 | +9.28% | +4.39% | -13.06% |
+| pass_attempts | 409 | -0.00120 (0.00113) | -1.06 | +0.240% | +1.57 (+1.6) | 79 | +1.32% | -3.76% | +16.02% |
+| pass_completions | 415 | -0.00007 (0.00146) | -0.04 | +0.013% | +0.56 (+0.4) | 86 | +2.49% | -1.66% | -4.99% |
+| pass_tds | 425 | +0.00141 (0.00175) | +0.80 | -0.276% | -0.76 (-0.5) | 110 | -2.42% | -7.40% | +8.43% |
+| pass_yds | 361 | +0.00237 (0.00147) | +1.62 | -0.474% | -1.58 (-1.2) | 12 | +25.00% | +17.18% | +7.19% |
+| rec_yds | 2264 | +0.00067 (0.00076) | +0.88 | -0.135% | -0.06 (-0.1) | 108 | -10.36% | -17.42% | -7.16% |
+| receptions | 2292 | -0.00008 (0.00067) | -0.12 | +0.019% | +0.58 (+1.0) | 815 | +5.85% | -1.20% | +4.64% |
+| rush_attempts | 877 | -0.00074 (0.00136) | -0.54 | +0.150% | +1.07 (+1.0) | 232 | +6.88% | +1.35% | +5.54% |
+| rush_yds | 1170 | -0.00082 (0.00071) | -1.16 | +0.173% | +1.21 (+2.1) | 106 | +13.51% | +7.16% | +13.05% |
+
+Residual quintiles, `ridge` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 1727 | -1.82 pts | -2.95 pts |
+| 2 | 1727 | -1.73 pts | +0.00 pts |
+| 3 | 1726 | -1.72 pts | -3.01 pts |
+| 4 | 1726 | -1.69 pts | -1.07 pts |
+| 5 | 1726 | -1.60 pts | +3.06 pts |
+
+##### ROI, held-out 2025, model `gbdt` (flat 1u, one bet per prop, edge = model P(side) - implied price)
+
+| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |
+|---|---|---|---|---|---|---|---|---|
+| med | 2-4% | 6 | +76.40% [-15.1, +114.3] | 0.833 | +3.77% | +72.63% [-18.5, +110.3] | +76.92% (1) | [-37.2, +111.6] |
+| med | 4-6% | 0 | | | | | n/a (0) | |
+| med | 6-8% | 0 | | | | | n/a (0) | |
+| med | 8+% | 0 | | | | | n/a (0) | |
+| best | 2-4% | 856 | -2.92% [-8.4, +2.4] | 0.464 | +5.13% | -8.05% [-13.4, -2.8] | -1.26% (828) | [-8.2, +4.8] |
+| best | 4-6% | 326 | +7.42% [-6.4, +22.3] | 0.497 | +9.22% | -1.80% [-15.6, +13.0] | +16.22% (281) | [-20.3, +2.6] |
+| best | 6-8% | 116 | +3.56% [-15.2, +23.6] | 0.466 | +13.78% | -10.22% [-29.0, +9.8] | -9.33% (86) | [-11.1, +35.2] |
+| best | 8+% | 71 | +31.34% [+0.4, +61.2] | 0.577 | +25.05% | +6.28% [-25.2, +36.3] | +30.86% (65) | [-15.3, +18.1] |
+| med | all >= 2% | 6 | +76.40% [-15.1, +114.3] | | +3.77% | +72.63% [-18.5, +110.3] | +76.92% (1) | [-37.2, +111.6] |
+| best | all >= 2% | 1369 | +1.87% [-3.6, +7.4] | | +7.87% | -6.00% [-11.6, -0.5] | +3.75% (1260) | [-6.6, +2.8] |
+| best | >= 2%, vs `market` control with the SAME number of bets (top-K by its own edge) | 1369 | +3.39% | | | | model - control -1.52% | [-5.7, +3.3] |
+| best | >= 2%, vs `calibration` control with the SAME number of bets (top-K by its own edge) | 1369 | +5.49% | | | | model - control -3.62% | [-10.8, +4.0] |
+
+Edge-bucket monotonicity at the best price: 2 of 3 steps up, rank correlation +0.80.
+No-model control, all buckets pooled (best-quote vs consensus alone): 1260 bets at >= 2%, ROI +3.75%, market-expected +8.81%, excess -5.06%.
+
+##### per stat, held-out 2025, model `gbdt`
+
+| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |
+|---|---|---|---|---|---|---|---|---|---|
+| interceptions | 419 | -0.00061 (0.00065) | -0.93 | +0.119% | +2.28 (+1.2) | 71 | -11.75% | -18.84% | -13.06% |
+| pass_attempts | 409 | -0.00036 (0.00091) | -0.39 | +0.071% | +1.16 (+0.7) | 58 | +9.66% | +3.32% | +16.02% |
+| pass_completions | 415 | +0.00046 (0.00079) | +0.58 | -0.092% | -0.53 (-0.3) | 62 | -6.55% | -11.97% | -4.99% |
+| pass_tds | 425 | +0.00021 (0.00086) | +0.24 | -0.038% | -0.28 (-0.1) | 76 | +8.43% | +1.35% | +8.43% |
+| pass_yds | 361 | +0.00264 (0.00133) | +1.98 | -0.527% | -2.02 (-1.6) | 13 | +15.38% | +7.91% | +7.19% |
+| rec_yds | 2264 | +0.00010 (0.00054) | +0.18 | -0.019% | +0.38 (+0.6) | 107 | -15.10% | -22.41% | -7.16% |
+| receptions | 2292 | -0.00024 (0.00038) | -0.63 | +0.048% | +1.10 (+1.1) | 710 | +2.51% | -6.15% | +4.64% |
+| rush_attempts | 877 | -0.00055 (0.00074) | -0.73 | +0.110% | +1.35 (+1.2) | 179 | +6.90% | -0.44% | +5.54% |
+| rush_yds | 1170 | -0.00105 (0.00065) | -1.61 | +0.221% | +1.75 (+2.4) | 93 | +10.68% | +3.34% | +13.05% |
+
+Residual quintiles, `gbdt` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)
+
+| quintile | n | mean model gap | realised gap |
+|---|---|---|---|
+| 1 | 1727 | -2.09 pts | -0.79 pts |
+| 2 | 1727 | -1.36 pts | -1.64 pts |
+| 3 | 1726 | -0.92 pts | -1.25 pts |
+| 4 | 1726 | -0.48 pts | -0.38 pts |
+| 5 | 1726 | +0.22 pts | +0.08 pts |
+
+Verdicts on the held-out season (all four checks must hold; bars set before this season was scored: log-loss z vs market <= -2.58, z vs the calibration-only model <= -1.96, residual-slope t >= 2.0 with b > 0, best-price >= 2% ROI above the same-number-of-bets line-shopping control with the paired CI above 0):
+
+- ridge: does not clear | logloss_z_vs_market=no, logloss_z_vs_calibration=no, slope_t=no, roi_beats_matched_line_shopping_control=no
+- gbdt: does not clear | logloss_z_vs_market=no, logloss_z_vs_calibration=no, slope_t=no, roi_beats_matched_line_shopping_control=no
+- auto: does not clear | logloss_z_vs_market=no, logloss_z_vs_calibration=no, slope_t=no, roi_beats_matched_line_shopping_control=no
+
+Sharp-vs-soft skew (Novig / ProphetX only quote from the 2025 season, so this CANNOT be trained on history; exploratory):
+
+```
+{
+ "n": 9218,
+ "seasons": [
+  2025,
+  2026
+ ],
+ "coverage": 0.7813850979062473,
+ "mean_skew": -0.003982353643205915,
+ "sd_skew": 0.06677771910227775,
+ "corr_skew_vs_realised_gap": 0.015089767501047529,
+ "cv_logloss": {
+  "d": -2.0824777748407573e-05,
+  "se": 0.0002839211349644447,
+  "z": -0.07334705023285938,
+  "ll_model": 0.6886935700713273,
+  "ll_market": 0.6887143948490757
+ },
+ "cv_slope": {
+  "b": 0.5480633173878465,
+  "se": 0.6176972035136539,
+  "t": 0.8872685747487472,
+  "sd_gap": 0.0086498298328043
+ }
+}
+```
+
+
+### Post-hoc robustness (scripts.props_residual_posthoc)
+
+
+## development folds: n=12792
+
+paired log loss a - b (negative = a better), date-clustered z:
+      a       b        d      se        z
+  ridge     mkt  0.00143 0.00076  1.87670
+  ridge    gbdt  0.00102 0.00027  3.76563
+  ridge blend_c -0.00102 0.00038 -2.65106
+  ridge   calib -0.00187 0.00062 -3.02312
+   gbdt     mkt  0.00041 0.00060  0.69168
+   gbdt   ridge -0.00102 0.00027 -3.76563
+   gbdt blend_c -0.00204 0.00051 -4.01502
+   gbdt   calib -0.00288 0.00064 -4.49439
+blend_c     mkt  0.00245 0.00090  2.72159
+blend_c   ridge  0.00102 0.00038  2.65106
+blend_c    gbdt  0.00204 0.00051  4.01502
+blend_c   calib -0.00085 0.00076 -1.11230
+  calib     mkt  0.00330 0.00091  3.61907
+  calib   ridge  0.00187 0.00062  3.02312
+  calib    gbdt  0.00288 0.00064  4.49439
+  calib blend_c  0.00085 0.00076  1.11230
+
+per stat, d LL vs market (z):
+            stat    n           ridge            gbdt         blend_c           calib
+   interceptions  621 -0.00013 (-0.1) -0.00165 (-1.0) +0.00061 (+0.3) +0.00193 (+0.4)
+   pass_attempts  612 +0.00168 (+0.7) -0.00074 (-0.4) +0.01512 (+2.2) +0.00920 (+2.2)
+pass_completions  625 +0.00383 (+1.7) +0.00336 (+1.9) +0.00422 (+1.8) -0.00081 (-0.5)
+        pass_tds  641 +0.00378 (+1.8) +0.00190 (+1.4) +0.00385 (+2.0) +0.00397 (+1.9)
+        pass_yds  416 +0.00504 (+1.6) +0.00459 (+1.5) +0.00391 (+1.7) +0.00996 (+1.7)
+         rec_yds 3367 +0.00284 (+2.8) +0.00122 (+1.6) +0.00360 (+3.1) +0.00406 (+3.1)
+      receptions 3508 +0.00151 (+1.4) +0.00048 (+0.7) +0.00241 (+1.8) +0.00257 (+2.2)
+   rush_attempts 1354 -0.00237 (-1.8) -0.00198 (-2.1) -0.00337 (-2.1) +0.00003 (+0.0)
+        rush_yds 1648 -0.00070 (-0.5) -0.00095 (-0.7) -0.00061 (-0.5) +0.00392 (+1.1)
+
+by month, p_ridge:
+  month    n        d        z
+2023-10 1620  0.00351  1.60887
+2023-12 1792  0.00100  0.41249
+2024-09 1501 -0.00054 -0.36414
+2024-10 1626  0.00007  0.02354
+2024-11 1572  0.00063  0.57850
+2024-12 1853  0.00034  0.23273
+
+by month, p_gbdt:
+  month    n        d        z
+2023-10 1620  0.00203  1.19723
+2023-12 1792 -0.00072 -0.42272
+2024-09 1501 -0.00095 -0.64034
+2024-10 1626 -0.00041 -0.18901
+2024-11 1572 -0.00041 -0.46708
+2024-12 1853  0.00017  0.14711
+
+ROI at the MEDIAN book price by minimum model edge (flat 1u, one bet per prop):
+  model  min_edge  n_bets     roi             ci  mkt_expected
+  ridge      0.00    4928 -0.0611   [-9.3, -2.5]       -0.0623
+  ridge      0.01     371 -0.1151  [-22.4, -0.1]       -0.0516
+  ridge      0.02      12  0.1321 [-38.9, +50.2]       -0.0636
+   gbdt      0.00    1917 -0.0676  [-12.7, -1.2]       -0.0623
+   gbdt      0.01     205  0.0478 [-13.3, +23.2]       -0.0589
+   gbdt      0.02       0     NaN                          NaN
+blend_c      0.00    3820 -0.0706  [-10.6, -3.5]       -0.0620
+blend_c      0.01    1582 -0.0625  [-11.8, +0.1]       -0.0618
+blend_c      0.02     713 -0.0643  [-12.9, +0.5]       -0.0622
+  calib      0.00    5578 -0.0611   [-9.3, -3.2]       -0.0620
+  calib      0.01    2953 -0.0707  [-11.0, -3.2]       -0.0613
+  calib      0.02    1672 -0.0869  [-13.9, -3.0]       -0.0630
+    mkt      0.00       0     NaN                          NaN
+    mkt      0.01       0     NaN                          NaN
+    mkt      0.02       0     NaN                          NaN
+
+## held-out 2025: n=8632
+
+paired log loss a - b (negative = a better), date-clustered z:
+      a       b        d      se        z
+  ridge     mkt -0.00001 0.00042 -0.01205
+  ridge    gbdt  0.00014 0.00026  0.51977
+  ridge blend_c  0.00031 0.00029  1.08696
+  ridge   calib -0.00031 0.00033 -0.93265
+   gbdt     mkt -0.00014 0.00028 -0.50305
+   gbdt   ridge -0.00014 0.00026 -0.51977
+   gbdt blend_c  0.00018 0.00037  0.47830
+   gbdt   calib -0.00045 0.00040 -1.12128
+blend_c     mkt -0.00032 0.00045 -0.69760
+blend_c   ridge -0.00031 0.00029 -1.08696
+blend_c    gbdt -0.00018 0.00037 -0.47830
+blend_c   calib -0.00062 0.00041 -1.52330
+  calib     mkt  0.00030 0.00056  0.54753
+  calib   ridge  0.00031 0.00033  0.93265
+  calib    gbdt  0.00045 0.00040  1.12128
+  calib blend_c  0.00062 0.00041  1.52330
+
+per stat, d LL vs market (z):
+            stat    n           ridge            gbdt         blend_c           calib
+   interceptions  419 -0.00169 (-1.1) -0.00061 (-0.9) -0.00153 (-1.1) -0.00243 (-0.7)
+   pass_attempts  409 -0.00120 (-1.1) -0.00036 (-0.4) +0.00013 (+0.1) +0.00068 (+0.6)
+pass_completions  415 -0.00007 (-0.0) +0.00046 (+0.6) -0.00218 (-1.7) +0.00205 (+0.9)
+        pass_tds  425 +0.00141 (+0.8) +0.00021 (+0.2) +0.00167 (+1.0) +0.00017 (+0.5)
+        pass_yds  361 +0.00237 (+1.6) +0.00264 (+2.0) -0.00086 (-0.7) +0.00291 (+0.8)
+         rec_yds 2264 +0.00067 (+0.9) +0.00010 (+0.2) +0.00056 (+0.8) +0.00054 (+0.8)
+      receptions 2292 -0.00008 (-0.1) -0.00024 (-0.6) -0.00032 (-0.4) +0.00014 (+0.2)
+   rush_attempts  877 -0.00074 (-0.5) -0.00055 (-0.7) -0.00070 (-0.3) -0.00016 (-0.1)
+        rush_yds 1170 -0.00082 (-1.2) -0.00105 (-1.6) -0.00134 (-1.4) -0.00001 (-0.0)
+
+by month, p_ridge:
+  month    n        d        z
+2025-10 2040  0.00043  0.45454
+2025-11 2522 -0.00026 -0.31941
+2025-12 2236  0.00041  0.46243
+
+by month, p_gbdt:
+  month    n        d        z
+2025-10 2040  0.00034  0.50795
+2025-11 2522 -0.00063 -1.12569
+2025-12 2236  0.00021  0.35548
+
+ROI at the MEDIAN book price by minimum model edge (flat 1u, one bet per prop):
+  model  min_edge  n_bets     roi              ci  mkt_expected
+  ridge      0.00      44  0.0438  [-24.7, +33.7]       -0.0085
+  ridge      0.01      24  0.0274  [-31.9, +46.8]        0.0045
+  ridge      0.02       9 -0.1346  [-77.2, +54.2]        0.0256
+   gbdt      0.00      27  0.0125  [-37.6, +53.6]       -0.0097
+   gbdt      0.01       8  0.5617 [-43.2, +111.5]        0.0269
+   gbdt      0.02       6  0.7640 [-16.3, +114.3]        0.0377
+blend_c      0.00     593  0.0292   [-5.1, +10.3]       -0.0595
+blend_c      0.01     296 -0.0115   [-13.2, +9.5]       -0.0586
+blend_c      0.02     163 -0.0480   [-18.4, +6.8]       -0.0563
+  calib      0.00     579 -0.0152   [-11.8, +9.0]       -0.0559
+  calib      0.01     174  0.0178  [-15.5, +17.6]       -0.0501
+  calib      0.02      96  0.0101  [-19.2, +24.6]       -0.0497
+    mkt      0.00      14  0.1931  [-33.8, +71.1]        0.0244
+    mkt      0.01       8  0.8668 [+22.3, +115.9]        0.0341
+    mkt      0.02       1  0.7692  [+76.9, +76.9]        0.0609
```

#### mlb_core/odds/props_residual.py (+947/-0)

```diff
diff --git a/mlb_core/odds/props_residual.py b/mlb_core/odds/props_residual.py
new file mode 100644
index 0000000..11578ab
--- /dev/null
+++ b/mlb_core/odds/props_residual.py
@@ -0,0 +1,947 @@
+"""Market-RESIDUAL model for player props (NBA / NFL), evaluated out of sample against the de-vigged market. UNVALIDATED.
+
+The question this answers: given the de-vigged consensus P(over) of the books, can ANY cheap, hard-regularised model of
+(engine projection, player form, line movement, book dispersion) learn a residual that lowers log loss vs the market on seasons
+it never saw -- and is that residual worth money once line shopping is subtracted?
+
+    p = sigmoid( logit(p_mkt) + f(x) )        # the market logit is an OFFSET: the model can only learn the residual
+
+f is a ridge logistic (own IRLS with an offset; per-stat slopes shrunk toward the pooled slope) or a shallow xgboost with
+`base_margin = logit(p_mkt)`. Nothing here is wired into the serving board or the Official tier.
+
+PROTOCOL (the point of this module)
+  * strictly chronological expanding window by season. For held-out season s the final fit uses seasons < s; its hyper-
+    parameters are chosen by training on seasons < s-1 and scoring season s-1 (inner validation). Season s is touched once.
+  * `fit_predict_fold` REFUSES to run when any training row is dated on or after the first test row (the leakage guard);
+    `tests/test_props_residual.py` also garbles every row on / after a date and checks that the predictions for that date do
+    not move.
+  * paired log loss vs the market with DATE-CLUSTERED standard errors, Brier skill vs the market, ECE, residual-calibration
+    slope (does the model's gap to the market predict the realised gap?), edge-bucket ROI at the MEDIAN and the BEST book
+    price, and the NO-MODEL line-shopping control: ROI of the same buckets formed from the market probability alone, plus the
+    ROI of each bet EXCESS over what the market itself says the bet was worth ("market-expected ROI"): that excess is the
+    selection alpha, the rest is a best-quote artifact.
+
+The history is ONE last-quote snapshot per day (no CLV). Nothing here can say more than UNDETERMINED / NO_EDGE unless the
+out-of-sample numbers clear the bars in `BARS`.
+
+ASCII only. All odds math is mlb_core.odds.utils / bettingpros_loader (single definitions).
+"""
+from __future__ import annotations
+
+import json
+import math
+from dataclasses import dataclass, field
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.odds import bettingpros_loader as L
+from mlb_core.odds.utils import american_to_decimal
+
+CLIP = (0.005, 0.995)
+EDGE_BUCKETS = ((0.02, 0.04), (0.04, 0.06), (0.06, 0.08), (0.08, 9.0))
+SHARP_BOOKS = {"novig": "p_novig", "prophetx": "p_prophetx", "pinnacle": "p_pinnacle"}
+# Bars (set after the development folds were seen and BEFORE the held-out season was scored). A residual "beats the market" only
+# when ALL hold on the held-out season: (1) paired log loss vs the market has date-clustered z <= z_logloss; (2) it also beats the
+# CALIBRATION-ONLY model (per-stat intercept + slope on logit(p_mkt), i.e. just undoing the market's own level bias) at
+# z <= z_vs_calib, so the gain is information and not recalibration; (3) the residual-calibration slope is positive with
+# t >= t_slope; (4) at the BEST price, edge >= 2%, the model's bets earn more than the no-model line-shopping control of the SAME
+# number of bets (top-K by market edge alone) with a date-clustered CI of the paired difference above 0.
+BARS = {"z_logloss": -2.58, "z_vs_calib": -1.96, "t_slope": 2.0}
+K_SHRINK = 10.0                  # games of prior-season mean the season average is shrunk toward
+FEATURES = ["eng_gap", "z_eng", "z_season", "z_l10", "z_l5", "line_move_z", "open_shift", "has_open", "log_nb", "disp",
+            "hold", "m", "min_ratio"]
+KEY_FEATURES = ["eng_gap", "z_eng", "z_season", "z_l10"]      # get a per-stat slope (shrunk toward the pooled one)
+REQUIRED = ["date", "game_date", "season", "stat", "line", "over", "p_mkt", "n_books", "best_over_odds", "best_under_odds",
+            "med_over_odds", "med_under_odds", "eng_mu", "eng_p"]
+
+
+# ------------------------------------------------------------------------------------------------------------ numerics
+def logit(p) -> np.ndarray:
+    p = np.clip(np.asarray(p, dtype=float), *CLIP)
+    return np.log(p / (1.0 - p))
+
+
+def sigmoid(z) -> np.ndarray:
+    return 1.0 / (1.0 + np.exp(-np.asarray(z, dtype=float)))
+
+
+def logloss_vec(y, p) -> np.ndarray:
+    p = np.clip(np.asarray(p, dtype=float), *CLIP)
+    y = np.asarray(y, dtype=float)
+    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
+
+
+def cluster_mean_se(x, clusters) -> tuple:
+    """Mean of per-row values and its cluster-robust SE (CR1: G/(G-1)) with whole clusters (game dates) as units."""
+    x = np.asarray(x, dtype=float)
+    n = len(x)
+    if n < 3:
+        return float("nan"), float("nan")
+    codes, _ = pd.factorize(np.asarray(clusters))
+    g = int(codes.max()) + 1
+    if g < 2:
+        return float(x.mean()), float("nan")
+    m = float(x.mean())
+    s = np.bincount(codes, weights=x - m, minlength=g)
+    return m, math.sqrt(float(np.sum(s ** 2)) * g / (g - 1)) / n
+
+
+def to_american(dec) -> np.ndarray:
+    dec = np.asarray(dec, dtype=float)
+    return np.where(dec >= 2.0, (dec - 1.0) * 100.0, -100.0 / (dec - 1.0))
+
+
+def dec_odds(american) -> np.ndarray:
+    a = np.asarray(american, dtype=float)
+    with np.errstate(divide="ignore", invalid="ignore"):          # np.where evaluates both branches
+        return np.where(a > 0, a / 100.0 + 1.0, 100.0 / np.abs(a) + 1.0)
+
+
+def implied(american) -> np.ndarray:
+    a = np.asarray(american, dtype=float)
+    with np.errstate(divide="ignore", invalid="ignore"):
+        return np.where(a > 0, 100.0 / (a + 100.0), np.abs(a) / (np.abs(a) + 100.0))
+
+
+# ------------------------------------------------------------------------------------------------- market-side extras
+def market_extras(long_df: pd.DataFrame, cons: pd.DataFrame) -> pd.DataFrame:
+    """Per consensus row (event_id, player_id, line): MEDIAN American price per side across the two-sided reference books at
+    that line, the opening line / opening fair P(over) (median over the books' own opening quotes) and the fair P(over) of the
+    sharp books that quote (Novig / ProphetX / Pinnacle; Novig and ProphetX only exist in the feed from the 2025 season).
+
+    `long_df` = ONE market's long BettingPros table; `cons` = its consensus rows (bettingpros_loader.consensus_from_long). The
+    quote filter and the modal line are exactly the consensus' own, so the rows line up one-to-one."""
+    keyc = ["event_id", "player_id", "line"]
+    out_cols = keyc + ["med_over_odds", "med_under_odds", "open_line", "open_p"] + list(SHARP_BOOKS.values())
+    if long_df is None or len(long_df) == 0 or cons is None or len(cons) == 0:
+        return pd.DataFrame({c: pd.Series(dtype=float) for c in out_cols})
+    c = cons[keyc].drop_duplicates()
+    c = c.assign(event_id=pd.to_numeric(c["event_id"], errors="coerce").astype("Int64"),
+                 player_id=pd.to_numeric(c["player_id"], errors="coerce").astype("Int64")).dropna()
+    d = L.filter_reference_quotes(long_df)
+    d = d.assign(event_id=pd.to_numeric(d["event_id"], errors="coerce").astype("Int64"),
+                 player_id=pd.to_numeric(d["player_id"], errors="coerce").astype("Int64")).dropna(subset=["event_id", "player_id"])
+    d = d.sort_values("ts_updated", kind="mergesort", na_position="first")
+    d = d.drop_duplicates(["event_id", "player_id", "line", "book_id", "side_n"], keep="last")
+    key = ["event_id", "player_id", "line", "book_id"]
+    o = d[d["side_n"] == "over"].set_index(key)[["odds", "book"]].rename(columns={"odds": "o"})
+    u = d[d["side_n"] == "under"].set_index(key)[["odds"]].rename(columns={"odds": "u"})
+    w = o.join(u, how="inner").reset_index().merge(c, on=keyc, how="inner")
+    w["dec_o"] = w["o"].map(american_to_decimal)
+    w["dec_u"] = w["u"].map(american_to_decimal)
+    w["fair"] = L._fair_over(w["o"], w["u"])
+    g = w.groupby(keyc)
+    out = pd.DataFrame({"med_dec_o": g["dec_o"].median(), "med_dec_u": g["dec_u"].median()})
+    out["med_over_odds"] = to_american(out["med_dec_o"].to_numpy())
+    out["med_under_odds"] = to_american(out["med_dec_u"].to_numpy())
+    out = out[["med_over_odds", "med_under_odds"]]
+    name = w["book"].astype(str).str.strip().str.lower()
+    for bk, col in SHARP_BOOKS.items():
+        s = w[name == bk].groupby(keyc)["fair"].median().rename(col)
+        out = out.join(s, how="left")
+    for col in SHARP_BOOKS.values():
+        out[col] = out[col].astype(float) if col in out.columns else np.nan
+    out = out.reset_index()
+    # --- opening quotes (is_open rows; DFS and Kalshi books excluded): median opening line and median opening fair P(over)
+    op = _opening(long_df)
+    out = out.merge(op, on=["event_id", "player_id"], how="left")
+    return out[out_cols]
+
+
+def _opening(long_df: pd.DataFrame) -> pd.DataFrame:
+    flag = long_df["is_open"].fillna(False).astype(bool) if "is_open" in long_df.columns else pd.Series(False, index=long_df.index)
+    kind = long_df["book_kind"] if "book_kind" in long_df.columns else pd.Series("", index=long_df.index)
+    d = long_df[flag | (kind == "open")]
+    if len(d) == 0:
+        return pd.DataFrame({"event_id": pd.Series(dtype="Int64"), "player_id": pd.Series(dtype="Int64"),
+                             "open_line": pd.Series(dtype=float), "open_p": pd.Series(dtype=float)})
+    dfs_ids = set(pd.to_numeric(long_df.loc[kind.isin(["dfs", "consensus"]), "book_id"], errors="coerce").dropna().astype(int))
+    bid = pd.to_numeric(d["book_id"], errors="coerce")
+    d = d[~bid.isin(dfs_ids) & (bid != L.KALSHI_BOOK_ID) & (bid != 0)]
+    side = d["side"].astype(str).str.strip().str.lower()
+    d = d.assign(side_n=np.where(side.isin(L.OVER_SIDES), "over", np.where(side.isin(L.UNDER_SIDES), "under", "")),
+                 odds=pd.to_numeric(d["odds"], errors="coerce"), line=pd.to_numeric(d["line"], errors="coerce"),
+                 event_id=pd.to_numeric(d["event_id"], errors="coerce").astype("Int64"),
+                 player_id=pd.to_numeric(d["player_id"], errors="coerce").astype("Int64"))
+    d = d[(d["side_n"] != "") & d["odds"].notna() & (d["odds"].abs() >= 100) & d["line"].notna()]
+    d = d.dropna(subset=["event_id", "player_id"])
+    key = ["event_id", "player_id", "line", "book_id"]
+    d = d.sort_values("updated", kind="mergesort").drop_duplicates(key + ["side_n"], keep="last")
+    o = d[d["side_n"] == "over"].set_index(key)[["odds"]].rename(columns={"odds": "o"})
+    u = d[d["side_n"] == "under"].set_index(key)[["odds"]].rename(columns={"odds": "u"})
+    w = o.join(u, how="inner").reset_index()
+    if len(w) == 0:
+        return pd.DataFrame({"event_id": pd.Series(dtype="Int64"), "player_id": pd.Series(dtype="Int64"),
+                             "open_line": pd.Series(dtype=float), "open_p": pd.Series(dtype=float)})
+    w["fair"] = L._fair_over(w["o"], w["u"])
+    g = w.groupby(["event_id", "player_id"])
+    return pd.DataFrame({"open_line": g["line"].median(), "open_p": g["fair"].median()}).reset_index()
+
+
+# ------------------------------------------------------------------------------------------------- history features
+HIST_COLS = ["n_season", "m_season", "n_prev", "m_prev", "m_l5", "m_l10", "m_l20", "sd_l20", "n_l20"]
+
+
+def _day(dates: pd.Series) -> np.ndarray:
+    return (pd.to_datetime(dates.astype(str).str[:10]).astype("datetime64[ns]").astype("int64") // 86_400_000_000_000).to_numpy()
+
+
+def history_features(games: pd.DataFrame, props: pd.DataFrame, prefix: str = "") -> pd.DataFrame:
+    """Form features for each prop from games STRICTLY BEFORE the prop's date.
+
+    games: pid, date (ISO str), season, value (the stat in the unit the line is quoted in) -- one row per played game.
+    props: pid, date, season (the prop's own). The result is aligned with props.index and holds, from the player's last game
+    dated < the prop's date: n_season / m_season (this season to date), n_prev / m_prev (the season before; only when that
+    whole season is dated before the prop), and the L5 / L10 / L20 means, the L20 SD (>= 5 games) and the L20 count across
+    seasons. Pure and deterministic: rows of `games` dated on or after a prop's date cannot reach it (merge_asof with
+    allow_exact_matches=False on the day number)."""
+    cols = [prefix + c for c in HIST_COLS]
+    if len(props) == 0:
+        return pd.DataFrame(columns=cols, index=props.index, dtype=float)
+    g = games[["pid", "date", "season", "value"]].dropna(subset=["pid", "date", "value"]).copy()
+    g["value"] = g["value"].astype(float)
+    g["day"] = _day(g["date"])
+    g = g.sort_values(["pid", "day"], kind="mergesort").reset_index(drop=True)
+    by = g.groupby("pid", sort=False)["value"]
+    g["m_l5"] = by.transform(lambda s: s.rolling(5, min_periods=1).mean())
+    g["m_l10"] = by.transform(lambda s: s.rolling(10, min_periods=1).mean())
+    g["m_l20"] = by.transform(lambda s: s.rolling(20, min_periods=1).mean())
+    g["sd_l20"] = by.transform(lambda s: s.rolling(20, min_periods=5).std())
+    g["n_l20"] = by.transform(lambda s: s.rolling(20, min_periods=1).count())
+    sg = g.groupby(["pid", "season"], sort=False)["value"]
+    g["n_season"] = sg.cumcount() + 1
+    g["m_season"] = sg.cumsum() / g["n_season"]
+    tot = g.groupby(["pid", "season"], sort=False).agg(_s=("value", "sum"), n_prev=("value", "count"), _last=("day", "max")).reset_index()
+    tot["m_prev"] = tot["_s"] / tot["n_prev"]
+    tot["season"] = tot["season"] + 1                          # keyed by the season whose "previous season" this is
+    tot = tot.rename(columns={"season": "p_season"})[["pid", "p_season", "n_prev", "m_prev", "_last"]]
+    p = props[["pid", "date", "season"]].copy()
+    p["day"] = _day(p["date"])
+    p["_i"] = np.arange(len(p))
+    p = p.sort_values(["day", "pid"], kind="mergesort")
+    g = g.sort_values(["day", "pid"], kind="mergesort")
+    keep = ["pid", "day", "season", "n_season", "m_season", "m_l5", "m_l10", "m_l20", "sd_l20", "n_l20"]
+    m = pd.merge_asof(p, g[keep].rename(columns={"season": "g_season"}), on="day", by="pid", allow_exact_matches=False, direction="backward")
+    stale = m["g_season"].ne(m["season"])                      # the last prior game is from an earlier season: this season is at 0
+    m.loc[stale, "n_season"] = 0.0
+    m.loc[stale, "m_season"] = np.nan
+    m = m.merge(tot, left_on=["pid", "season"], right_on=["pid", "p_season"], how="left")
+    ok = m["_last"].notna() & (m["_last"] < m["day"])           # the whole previous season must precede the prop
+    m.loc[~ok, "m_prev"] = np.nan
+    m["n_prev"] = np.where(ok, m["n_prev"], 0.0)
+    m = m.sort_values("_i")
+    res = m[HIST_COLS].copy()
+    res.index = props.index
+    res.columns = cols
+    return res
+
+
+# --------------------------------------------------------------------------------------------------- feature matrix
+def make_features(t: pd.DataFrame) -> pd.DataFrame:
+    """The model's inputs for each prop, all in market-relative / unit-free form. Missing history becomes 0 (no signal) with
+    a flag where the absence itself carries information (has_open)."""
+    line = t["line"].astype(float).to_numpy()
+    m = logit(t["p_mkt"])
+    sd0 = 0.5 * np.sqrt(np.maximum(line, 0.5))
+    sd20 = t["sd_l20"].astype(float).where(t["n_l20"].astype(float) >= 8).to_numpy()
+    sd = np.where(np.isfinite(sd20), np.maximum(sd20, sd0), sd0)
+
+    def z(mean) -> np.ndarray:
+        mean = np.asarray(mean, dtype=float)
+        return np.clip(np.where(np.isfinite(mean), (mean - line) / sd, 0.0), -4.0, 4.0)
+    n = t["n_season"].astype(float).fillna(0.0).to_numpy()
+    w = n / (n + K_SHRINK)
+    prior = t["m_prev"].astype(float).where(t["n_prev"].astype(float).fillna(0) >= 8).fillna(t["m_l20"].astype(float)).fillna(pd.Series(line, index=t.index)).to_numpy()
+    season_blend = w * t["m_season"].astype(float).fillna(0.0).to_numpy() + (1.0 - w) * prior
+    ep = t["eng_p"].astype(float)
+    eng_gap = np.where(ep.notna(), np.clip(logit(ep.fillna(0.5)) - m, -2.0, 2.0), 0.0)
+    has_open = t["open_line"].notna().to_numpy().astype(float) if "open_line" in t.columns else np.zeros(len(t))
+    ol = t["open_line"].astype(float).to_numpy() if "open_line" in t.columns else np.full(len(t), np.nan)
+    op = t["open_p"].astype(float).to_numpy() if "open_p" in t.columns else np.full(len(t), np.nan)
+    line_move = np.where(np.isfinite(ol), np.clip((line - ol) / sd, -3.0, 3.0), 0.0)
+    open_shift = np.where(np.isfinite(op), np.clip(m - logit(np.where(np.isfinite(op), op, 0.5)), -1.5, 1.5), 0.0)
+    hold = np.clip(implied(t["med_over_odds"]) + implied(t["med_under_odds"]) - 1.0, -0.05, 0.25)
+    mr = np.zeros(len(t))
+    if "min_l5" in t.columns and "min_season" in t.columns:
+        ratio = t["min_l5"].astype(float) / t["min_season"].astype(float).replace(0, np.nan)
+        mr = np.clip(np.where(np.isfinite(ratio), np.log(np.clip(ratio, 0.3, 3.0)), 0.0), -1.0, 1.0)
+    x = pd.DataFrame({
+        "eng_gap": eng_gap,
+        "z_eng": z(t["eng_mu"]),
+        "z_season": z(season_blend),
+        "z_l10": z(t["m_l10"]),
+        "z_l5": z(t["m_l5"]),
+        "line_move_z": line_move,
+        "open_shift": open_shift,
+        "has_open": has_open,
+        "log_nb": np.log(np.clip(t["n_books"].astype(float), 1, None)),
+        "disp": np.clip(t["disp"].astype(float).fillna(0.0), 0, 0.2) * 10.0 if "disp" in t.columns else 0.0,
+        "hold": np.nan_to_num(hold, nan=0.0) * 10.0,
+        "m": m,
+        "min_ratio": mr,
+    }, index=t.index)
+    return x[FEATURES]
+
+
+# ------------------------------------------------------------------------------------------------------------ models
+class OffsetRidge:
+    """Logistic regression with a fixed offset and a per-column ridge penalty, fitted by damped Newton (IRLS).
+    The offset is the market logit: the model can only learn the residual."""
+
+    def __init__(self, penalty: np.ndarray, max_iter: int = 60):
+        self.pen = np.concatenate([[1e-3], np.asarray(penalty, dtype=float)])
+        self.max_iter = max_iter
+        self.w: np.ndarray | None = None
+        self.mu: np.ndarray | None = None
+        self.sd: np.ndarray | None = None
+
+    def _std(self, X: np.ndarray, fit: bool) -> np.ndarray:
+        if fit:
+            self.mu, self.sd = X.mean(0), np.maximum(X.std(0), 1e-6)
+        return np.column_stack([np.ones(len(X)), (X - self.mu) / self.sd])
+
+    def fit(self, X: np.ndarray, y: np.ndarray, offset: np.ndarray) -> "OffsetRidge":
+        Xb = self._std(np.asarray(X, dtype=float), True)
+        y = np.asarray(y, dtype=float)
+        w = np.zeros(Xb.shape[1])
+
+        def obj(wv):
+            eta = offset + Xb @ wv
+            return float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * np.sum(self.pen * wv ** 2))
+        cur = obj(w)
+        for _ in range(self.max_iter):
+            p = sigmoid(offset + Xb @ w)
+            grad = Xb.T @ (y - p) - self.pen * w
+            H = (Xb * (p * (1 - p))[:, None]).T @ Xb + np.diag(self.pen)
+            step = np.linalg.solve(H, grad)
+            t = 1.0
+            while t > 1e-4:
+                new = obj(w + t * step)
+                if new <= cur + 1e-12:
+                    break
+                t *= 0.5
+            w = w + t * step
+            if abs(cur - new) < 1e-9 * max(1.0, abs(cur)):
+                cur = new
+                break
+            cur = new
+        self.w = w
+        return self
+
+    def margin(self, X: np.ndarray) -> np.ndarray:
+        return self._std(np.asarray(X, dtype=float), False) @ self.w
+
+
+def ridge_design(x: pd.DataFrame, stats: pd.Series, stat_list: list, lam_main: float, lam_stat: float) -> tuple:
+    """Columns: every feature (penalty lam_main), a per-stat intercept and a per-stat slope on KEY_FEATURES (both lam_stat)."""
+    cols, pen = [x[FEATURES].to_numpy(float)], [np.full(len(FEATURES), lam_main)]
+    dummies = np.column_stack([(stats.to_numpy() == s).astype(float) for s in stat_list])
+    cols.append(dummies)
+    pen.append(np.full(len(stat_list), lam_stat))
+    for f in KEY_FEATURES:
+        cols.append(dummies * x[f].to_numpy(float)[:, None])
+        pen.append(np.full(len(stat_list), lam_stat))
+    return np.column_stack(cols), np.concatenate(pen)
+
+
+def fit_ridge(train: pd.DataFrame, xtr: pd.DataFrame, stat_list: list, lam_main: float, lam_stat: float, restrict: list | None = None):
+    X, pen = ridge_design(xtr, train["stat"], stat_list, lam_main, lam_stat)
+    mdl = OffsetRidge(pen).fit(X, train["over"].to_numpy(float), logit(train["p_mkt"]))
+    mdl.stat_list, mdl.lam = stat_list, (lam_main, lam_stat)
+    return mdl
+
+
+def predict_ridge(mdl, test: pd.DataFrame, xte: pd.DataFrame) -> np.ndarray:
+    X, _ = ridge_design(xte, test["stat"], mdl.stat_list, *mdl.lam)
+    return sigmoid(logit(test["p_mkt"]) + mdl.margin(X))
+
+
+def fit_blend_c(train: pd.DataFrame, xtr: pd.DataFrame, stat_list: list):
+    """The earlier (c-only) blend as a comparison model: offset + per-stat slope on eng_gap, nothing else."""
+    dummies = np.column_stack([(train["stat"].to_numpy() == s).astype(float) for s in stat_list])
+    X = dummies * xtr["eng_gap"].to_numpy(float)[:, None]
+    mdl = OffsetRidge(np.full(len(stat_list), 1.0)).fit(X, train["over"].to_numpy(float), logit(train["p_mkt"]))
+    mdl.stat_list = stat_list
+    return mdl
+
+
+def predict_blend_c(mdl, test: pd.DataFrame, xte: pd.DataFrame) -> np.ndarray:
+    dummies = np.column_stack([(test["stat"].to_numpy() == s).astype(float) for s in mdl.stat_list])
+    X = dummies * xte["eng_gap"].to_numpy(float)[:, None]
+    return sigmoid(logit(test["p_mkt"]) + mdl.margin(X))
+
+
+def _ab_design(t: pd.DataFrame, x: pd.DataFrame, stat_list: list) -> np.ndarray:
+    dummies = np.column_stack([(t["stat"].to_numpy() == s).astype(float) for s in stat_list])
+    return np.column_stack([dummies, dummies * x["m"].to_numpy(float)[:, None]])
+
+
+def fit_calibration(train: pd.DataFrame, xtr: pd.DataFrame, stat_list: list):
+    """CALIBRATION-ONLY comparison: a per-stat intercept and a per-stat slope on logit(p_mkt), no other input. How much of any gain
+    is just undoing the market's own level / slope bias (the earlier (a, b) refit) rather than information."""
+    mdl = OffsetRidge(np.full(2 * len(stat_list), 10.0)).fit(_ab_design(train, xtr, stat_list), train["over"].to_numpy(float), logit(train["p_mkt"]))
+    mdl.stat_list = stat_list
+    return mdl
+
+
+def predict_calibration(mdl, test: pd.DataFrame, xte: pd.DataFrame) -> np.ndarray:
+    return sigmoid(logit(test["p_mkt"]) + mdl.margin(_ab_design(test, xte, mdl.stat_list)))
+
+
+def _gbdt_matrix(x: pd.DataFrame, stats: pd.Series, stat_list: list) -> np.ndarray:
+    return np.column_stack([x[FEATURES].to_numpy(float)] + [(stats.to_numpy() == s).astype(float) for s in stat_list])
+
+
+def fit_gbdt(train: pd.DataFrame, xtr: pd.DataFrame, stat_list: list, depth: int, rounds: int, nthread: int = 4, seed: int = 7):
+    import xgboost as xgb
+    X = _gbdt_matrix(xtr, train["stat"], stat_list)
+    dm = xgb.DMatrix(X, label=train["over"].to_numpy(float), base_margin=logit(train["p_mkt"]))
+    params = {"objective": "binary:logistic", "eta": 0.02, "max_depth": depth, "min_child_weight": 60.0, "subsample": 0.7,
+              "colsample_bytree": 0.8, "reg_lambda": 100.0, "reg_alpha": 0.0, "tree_method": "hist", "nthread": nthread,
+              "seed": seed, "verbosity": 0}
+    bst = xgb.train(params, dm, num_boost_round=rounds)
+    return {"bst": bst, "stat_list": stat_list}
+
+
+def predict_gbdt(mdl, test: pd.DataFrame, xte: pd.DataFrame) -> np.ndarray:
+    import xgboost as xgb
+    X = _gbdt_matrix(xte, test["stat"], mdl["stat_list"])
+    dm = xgb.DMatrix(X, base_margin=logit(test["p_mkt"]))
+    return np.clip(mdl["bst"].predict(dm), *CLIP)
+
+
+RIDGE_GRID = [(lm, ls) for lm in (1e4, 1e5, 1e6) for ls in (300.0, 3000.0, 30000.0, 300000.0)]   # 1e6 / 3e5 ~ "the market"
+GBDT_GRID = [(d, r) for d in (1, 2) for r in (60, 200, 500)]
+
+
+def assert_chronological(train: pd.DataFrame, test: pd.DataFrame) -> None:
+    """Leakage guard: every training row is dated STRICTLY before the first test row. Fail closed."""
+    if len(train) and len(test) and str(train["date"].max()) >= str(test["date"].min()):
+        raise ValueError(f"leakage guard: training data reaches {train['date'].max()} but the test fold starts {test['date'].min()}")
+
+
+@dataclass
+class FoldResult:
+    season: int
+    n_train: int
+    n_test: int
+    chosen: dict
+    valid: dict
+    preds: pd.DataFrame = field(repr=False, default=None)
+
+
+def _paired_d(y, p, pm) -> float:
+    return float(np.mean(logloss_vec(y, p) - logloss_vec(y, pm)))
+
+
+def fit_predict_fold(train: pd.DataFrame, test: pd.DataFrame, stat_list: list, hp: dict | None = None, nthread: int = 4) -> tuple:
+    """Fit the candidate models on `train` (dated strictly before `test`) and predict `test`. `hp` holds the chosen
+    hyper-parameters: {'ridge': (lam_main, lam_stat), 'gbdt': (depth, rounds)}. Returns (DataFrame of p_* columns, hp)."""
+    assert_chronological(train, test)
+    xtr, xte = make_features(train), make_features(test)
+    out = pd.DataFrame(index=test.index)
+    out["p_mkt"] = np.clip(test["p_mkt"].to_numpy(float), *CLIP)
+    out["p_blend_c"] = predict_blend_c(fit_blend_c(train, xtr, stat_list), test, xte)
+    out["p_calib"] = predict_calibration(fit_calibration(train, xtr, stat_list), test, xte)
+    out["p_ridge"] = predict_ridge(fit_ridge(train, xtr, stat_list, *hp["ridge"]), test, xte)
+    out["p_gbdt"] = predict_gbdt(fit_gbdt(train, xtr, stat_list, *hp["gbdt"], nthread=nthread), test, xte)
+    return out, hp
+
+
+def select_hyperparameters(train: pd.DataFrame, valid: pd.DataFrame, stat_list: list, nthread: int = 4) -> tuple:
+    """Inner validation: fit every grid point on `train`, score `valid` (the season before the test season), pick the lowest
+    log loss per family. Returns (hp, report). The 'auto' rule uses the validation season to decide whether to trust a model
+    at all (a model that does not beat the market there is replaced by the market)."""
+    assert_chronological(train, valid)
+    xtr, xva = make_features(train), make_features(valid)
+    y, pm = valid["over"].to_numpy(float), np.clip(valid["p_mkt"].to_numpy(float), *CLIP)
+    rep = {"ridge": {}, "gbdt": {}}
+    for hp in RIDGE_GRID:
+        rep["ridge"][hp] = _paired_d(y, predict_ridge(fit_ridge(train, xtr, stat_list, *hp), valid, xva), pm)
+    for hp in GBDT_GRID:
+        rep["gbdt"][hp] = _paired_d(y, predict_gbdt(fit_gbdt(train, xtr, stat_list, *hp, nthread=nthread), valid, xva), pm)
+    best = {k: min(v, key=v.get) for k, v in rep.items()}
+    return {"ridge": best["ridge"], "gbdt": best["gbdt"]}, {k: {"best": best[k], "d_valid": rep[k][best[k]]} for k in rep}
+
+
+def walk_forward(table: pd.DataFrame, test_seasons: list, nthread: int = 4, log=None) -> tuple:
+    """Expanding-window folds. For test season s: hyper-parameters from (train < s-1, validate s-1), then a refit on < s and a
+    single prediction of s. Returns (predictions frame aligned with `table` for the test rows, [FoldResult])."""
+    seasons = sorted(table["season"].unique())
+    stat_list = sorted(table["stat"].unique())
+    parts, folds = [], []
+    for s in test_seasons:
+        prior = [x for x in seasons if x < s]
+        if len(prior) < 2:
+            continue
+        tr_in, va = table[table["season"] < prior[-1]], table[table["season"] == prior[-1]]
+        tr, te = table[table["season"] < s], table[table["season"] == s]
+        if len(tr_in) < 1000 or len(va) < 500 or len(te) == 0:
+            continue
+        hp, rep = select_hyperparameters(tr_in, va, stat_list, nthread)
+        pr, _ = fit_predict_fold(tr, te, stat_list, hp, nthread)
+        xva_d = {k: v["d_valid"] for k, v in rep.items()}
+        pr["p_auto"] = pr["p_mkt"]                                      # market unless a family beat it on the validation season
+        fam = min(xva_d, key=xva_d.get)
+        if xva_d[fam] < 0:
+            pr["p_auto"] = pr["p_ridge" if fam == "ridge" else "p_gbdt"]
+        folds.append(FoldResult(int(s), len(tr), len(te), {k: v["best"] for k, v in rep.items()}, xva_d, None))
+        parts.append(pr)
+        if log:
+            log(f"fold {s}: train {len(tr)} test {len(te)} hp {hp} valid d {xva_d}")
+    return (pd.concat(parts) if parts else pd.DataFrame()), folds
+
+
+# ------------------------------------------------------------------------------------------------------------ metrics
+def paired_logloss(y, p, pm, clusters) -> dict:
+    d = logloss_vec(y, p) - logloss_vec(y, pm)
+    m, se = cluster_mean_se(d, clusters)
+    return {"d": m, "se": se, "z": m / se if se and se > 0 else float("nan"), "ll_model": float(logloss_vec(y, p).mean()),
+            "ll_market": float(logloss_vec(y, pm).mean())}
+
+
+def brier_skill(y, p, pm, clusters) -> dict:
+    y, p, pm = (np.asarray(a, dtype=float) for a in (y, p, pm))
+    bm, bk = (p - y) ** 2, (pm - y) ** 2
+    d, se = cluster_mean_se(bm - bk, clusters)
+    return {"bss": 1.0 - float(bm.mean() / bk.mean()), "se": se / float(bk.mean()) if se == se else float("nan"),
+            "brier_model": float(bm.mean()), "brier_market": float(bk.mean())}
+
+
+def ece(y, p, bins: int = 10) -> float:
+    y, p = np.asarray(y, dtype=float), np.asarray(p, dtype=float)
+    if len(y) < bins * 5:
+        return float("nan")
+    order = np.argsort(p, kind="mergesort")
+    return float(sum(len(i) / len(y) * abs(y[i].mean() - p[i].mean()) for i in np.array_split(order, bins)))
+
+
+def residual_slope(y, p, pm, clusters) -> dict:
+    """Does the model's gap to the market predict the realised gap?  (y - p_mkt) = b * (p - p_mkt): b = 1 is a model that
+    is right about its own residual, b = 0 is noise. Clustered by date."""
+    y, p, pm = (np.asarray(a, dtype=float) for a in (y, p, pm))
+    x, r = p - pm, y - pm
+    sxx = float(np.sum(x * x))
+    if sxx <= 0:
+        return {"b": float("nan"), "se": float("nan"), "t": float("nan"), "sd_gap": 0.0}
+    b = float(np.sum(x * r) / sxx)
+    e = r - b * x
+    codes, _ = pd.factorize(np.asarray(clusters))
+    g = int(codes.max()) + 1
+    s = np.bincount(codes, weights=x * e, minlength=g)
+    se = math.sqrt(float(np.sum(s ** 2)) * g / max(g - 1, 1)) / sxx
+    return {"b": b, "se": se, "t": b / se if se > 0 else float("nan"), "sd_gap": float(np.std(x))}
+
+
+def residual_deciles(y, p, pm, k: int = 5) -> list:
+    """Mean model gap and mean realised gap by quantile of the model gap (monotone realised gap = a real residual)."""
+    y, p, pm = (np.asarray(a, dtype=float) for a in (y, p, pm))
+    gap = p - pm
+    order = np.argsort(gap, kind="mergesort")
+    out = []
+    for i in np.array_split(order, k):
+        out.append({"n": int(len(i)), "mean_gap": float(gap[i].mean()), "real_gap": float((y[i] - pm[i]).mean())})
+    return out
+
+
+# ----------------------------------------------------------------------------------------------------------------- ROI
+def _bets(t: pd.DataFrame, p: np.ndarray, price: str) -> pd.DataFrame:
+    """One bet per prop on the side with the larger edge vs that side's price (best or median book). Columns: edge, profit,
+    mkt_ev (what the market's own probability says the bet is worth), won, imp, date."""
+    po, pu = np.asarray(p, dtype=float), 1.0 - np.asarray(p, dtype=float)
+    oo, ou = t[f"{price}_over_odds"].to_numpy(float), t[f"{price}_under_odds"].to_numpy(float)
+    e_o, e_u = po - implied(oo), pu - implied(ou)
+    over = e_o >= e_u
+    odds = np.where(over, oo, ou)
+    y = t["over"].to_numpy(float)
+    won = np.where(over, y == 1.0, y == 0.0)
+    dec = dec_odds(odds)
+    pm = t["p_mkt"].to_numpy(float)
+    pm_side = np.where(over, pm, 1.0 - pm)
+    return pd.DataFrame({"edge": np.where(over, e_o, e_u), "profit": np.where(won, dec - 1.0, -1.0), "mkt_ev": pm_side * dec - 1.0,
+                         "won": won.astype(float), "imp": implied(odds), "date": t["game_date"].to_numpy(),
+                         "stat": t["stat"].to_numpy()}, index=t.index).replace([np.inf, -np.inf], np.nan).dropna(subset=["edge", "profit"])
+
+
+def _boot(sel_a: pd.DataFrame, sel_b: pd.DataFrame | None, n_boot: int = 600, seed: int = 11) -> dict:
+    """Date-clustered bootstrap of mean ROI (sel_a), of its excess over the market-expected ROI, and (when sel_b is given) of
+    the paired difference of mean ROI against sel_b, resampling the SAME dates for both rules."""
+    dates = pd.Index(sorted(set(sel_a["date"]) | (set(sel_b["date"]) if sel_b is not None else set())))
+    codes = {d: i for i, d in enumerate(dates)}
+    k = len(dates)
+
+    def agg(sel):
+        if sel is None or len(sel) == 0:
+            return np.zeros((k, 3))
+        a = np.zeros((k, 3))
+        idx = sel["date"].map(codes).to_numpy()
+        np.add.at(a[:, 0], idx, 1.0)
+        np.add.at(a[:, 1], idx, sel["profit"].to_numpy())
+        np.add.at(a[:, 2], idx, sel["mkt_ev"].to_numpy())
+        return a
+    A, B = agg(sel_a), agg(sel_b)
+    rng = np.random.default_rng(seed)
+    ix = rng.integers(0, k, size=(n_boot, k))
+    na, pa, ea = (A[ix, j].sum(1) for j in range(3))
+    roi = pa / np.maximum(na, 1)
+    exc = (pa - ea) / np.maximum(na, 1)
+    out = {"roi_ci": (float(np.percentile(roi, 2.5)), float(np.percentile(roi, 97.5))),
+           "excess_ci": (float(np.percentile(exc, 2.5)), float(np.percentile(exc, 97.5)))}
+    if sel_b is not None:
+        nb, pb = B[ix, 0].sum(1), B[ix, 1].sum(1)
+        diff = roi - pb / np.maximum(nb, 1)
+        out["diff_ci"] = (float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5)))
+    return out
+
+
+def roi_buckets(t: pd.DataFrame, p, price: str, control: np.ndarray | None = None, n_boot: int = 600) -> list:
+    """Per edge bucket: n, ROI, hit rate, mean market-expected ROI, EXCESS (ROI - market-expected) and date-clustered CIs; with
+    `control` (the market probability, i.e. no model at all) the control's ROI in the SAME bucket and the paired difference."""
+    b = _bets(t, p, price)
+    bc = _bets(t, control, price) if control is not None else None
+    rows = []
+    for lo, hi in EDGE_BUCKETS:
+        s = b[(b["edge"] >= lo) & (b["edge"] < hi)]
+        sc = bc[(bc["edge"] >= lo) & (bc["edge"] < hi)] if bc is not None else None
+        row = {"lo": lo, "hi": hi, "n": int(len(s))}
+        if len(s):
+            bt = _boot(s, sc, n_boot)
+            row.update({"roi": float(s["profit"].mean()), "hit": float(s["won"].mean()), "imp": float(s["imp"].mean()),
+                        "mkt_ev": float(s["mkt_ev"].mean()), "excess": float((s["profit"] - s["mkt_ev"]).mean()), **bt})
+        if sc is not None:
+            row["ctrl_n"] = int(len(sc))
+            row["ctrl_roi"] = float(sc["profit"].mean()) if len(sc) else float("nan")
+        rows.append(row)
+    return rows
+
+
+def roi_threshold(t: pd.DataFrame, p, price: str, thr: float = 0.02, control: np.ndarray | None = None, n_boot: int = 600,
+                  controls: dict | None = None) -> dict:
+    """All bets with edge >= thr: the headline ROI and its excess over market-expected ROI. `control` = the market probability
+    (the no-model line-shopping rule at the same threshold); `controls` = {name: probability array}: each is evaluated on the SAME
+    NUMBER of bets (its top-K by its own edge, K = the model's count) so a rule that simply finds more / bigger quotes is not
+    credited, with the date-clustered CI of the paired ROI difference."""
+    b = _bets(t, p, price)
+    s = b[b["edge"] >= thr]
+    bc = _bets(t, control, price) if control is not None else None
+    sc = bc[bc["edge"] >= thr] if bc is not None else None
+    out = {"thr": thr, "n": int(len(s))}
+    if len(s):
+        out.update({"roi": float(s["profit"].mean()), "mkt_ev": float(s["mkt_ev"].mean()),
+                    "excess": float((s["profit"] - s["mkt_ev"]).mean()), **_boot(s, sc, n_boot)})
+    if sc is not None:
+        out.update({"ctrl_n": int(len(sc)), "ctrl_roi": float(sc["profit"].mean()) if len(sc) else float("nan")})
+    out["matched"] = {}
+    for name, pc in (controls or {}).items():
+        if not len(s):
+            break
+        cb = _bets(t, pc, price).sort_values("edge", ascending=False, kind="mergesort").head(len(s))
+        bt = _boot(s, cb, n_boot)
+        out["matched"][name] = {"n": int(len(cb)), "roi": float(cb["profit"].mean()), "diff": float(s["profit"].mean() - cb["profit"].mean()),
+                                "diff_ci": bt["diff_ci"]}
+    return out
+
+
+def monotonic(rows: list, key: str = "roi") -> dict:
+    """Is ROI non-decreasing across the (non-empty) buckets? Reports the count of up-steps and the rank correlation."""
+    v = [(r["lo"], r[key]) for r in rows if r.get("n", 0) >= 30 and key in r]
+    if len(v) < 3:
+        return {"steps_up": None, "steps": None, "spearman": None}
+    ys = [a for _, a in v]
+    up = sum(1 for a, b in zip(ys, ys[1:]) if b >= a)
+    rk = pd.Series(ys).rank().to_numpy()
+    xs = np.arange(len(ys), dtype=float)
+    sp = float(np.corrcoef(xs, rk)[0, 1])
+    return {"steps_up": int(up), "steps": len(ys) - 1, "spearman": sp}
+
+
+# ------------------------------------------------------------------------------------------------------ the evaluation
+def evaluate(test: pd.DataFrame, preds: pd.DataFrame, models=("p_ridge", "p_gbdt", "p_auto", "p_blend_c", "p_calib"), n_boot: int = 600) -> dict:
+    """Everything the report prints for one set of held-out rows (pushes already removed). `preds` is aligned with `test`."""
+    y = test["over"].to_numpy(float)
+    pm = np.clip(test["p_mkt"].to_numpy(float), *CLIP)
+    cl = test["game_date"].to_numpy()
+    out = {"n": int(len(test)), "n_dates": int(test["game_date"].nunique()), "over_rate": float(y.mean()),
+           "ece_market": ece(y, pm), "models": {}}
+    for name in models:
+        if name not in preds.columns:
+            continue
+        p = np.clip(preds.loc[test.index, name].to_numpy(float), *CLIP)
+        m = {"logloss": paired_logloss(y, p, pm, cl), "brier": brier_skill(y, p, pm, cl), "ece": ece(y, p),
+             "slope": residual_slope(y, p, pm, cl), "quintiles": residual_deciles(y, p, pm),
+             "mean_abs_gap": float(np.mean(np.abs(p - pm)))}
+        ctrls = {"market": pm}
+        if "p_calib" in preds.columns:
+            pc = np.clip(preds.loc[test.index, "p_calib"].to_numpy(float), *CLIP)
+            m["vs_calib"] = paired_logloss(y, p, pc, cl)
+            if name != "p_calib":
+                ctrls["calibration"] = pc
+        m["roi"] = {price: {"buckets": roi_buckets(test, p, price, control=pm, n_boot=n_boot),
+                            "ge2": roi_threshold(test, p, price, 0.02, control=pm, n_boot=n_boot, controls=ctrls)} for price in ("med", "best")}
+        m["monotone_best"] = monotonic(m["roi"]["best"]["buckets"])
+        m["per_stat"] = per_stat(test, p, pm)
+        out["models"][name] = m
+    out["control"] = {price: {"buckets": roi_buckets(test, pm, price, n_boot=n_boot), "ge2": roi_threshold(test, pm, price, 0.02, n_boot=n_boot)}
+                      for price in ("med", "best")}
+    z = np.zeros(len(test))
+    out["blind"] = {}
+    for label, pv in (("always_under", z), ("always_over", z + 1.0)):     # no-model, no-information rules
+        out["blind"][label] = {}
+        for price in ("med", "best"):
+            r = roi_threshold(test, pv, price, -9.0, n_boot=n_boot)
+            out["blind"][label][price] = {"n": r["n"], "roi": r.get("roi"), "roi_ci": r.get("roi_ci"), "excess": r.get("excess")}
+    return out
+
+
+def per_stat(test: pd.DataFrame, p, pm) -> dict:
+    out = {}
+    y = test["over"].to_numpy(float)
+    for stat, idx in test.groupby("stat").indices.items():
+        if len(idx) < 200:
+            continue
+        sub = test.iloc[idx]
+        pl = paired_logloss(y[idx], np.asarray(p)[idx], pm[idx], sub["game_date"].to_numpy())
+        bs = brier_skill(y[idx], np.asarray(p)[idx], pm[idx], sub["game_date"].to_numpy())
+        sl = residual_slope(y[idx], np.asarray(p)[idx], pm[idx], sub["game_date"].to_numpy())
+        bt = roi_threshold(sub, np.asarray(p)[idx], "best", 0.02, control=pm[idx], n_boot=200)
+        out[str(stat)] = {"n": int(len(idx)), "d": pl["d"], "se": pl["se"], "z": pl["z"], "bss": bs["bss"], "slope": sl["b"],
+                          "t_slope": sl["t"], "n_bets": bt["n"], "roi_best": bt.get("roi"), "excess_best": bt.get("excess"),
+                          "ctrl_roi_best": bt.get("ctrl_roi")}
+    return out
+
+
+def verdict(res: dict, model: str) -> dict:
+    """The pre-registered decision for one model on one held-out evaluation (see BARS)."""
+    m = res["models"].get(model)
+    if not m:
+        return {"clears": False, "reason": "no predictions"}
+    z, ts = m["logloss"]["z"], m["slope"]["t"]
+    zc = m.get("vs_calib", {}).get("z", float("nan"))
+    mc = m["roi"]["best"]["ge2"].get("matched", {}).get("market", {})
+    ci = mc.get("diff_ci", (float("nan"), float("nan")))
+    checks = {"logloss_z_vs_market": bool(z == z and z <= BARS["z_logloss"]),
+              "logloss_z_vs_calibration": bool(zc == zc and zc <= BARS["z_vs_calib"]),
+              "slope_t": bool(ts == ts and ts >= BARS["t_slope"] and m["slope"]["b"] > 0),
+              "roi_beats_matched_line_shopping_control": bool(ci[0] == ci[0] and ci[0] > 0)}
+    return {"clears": all(checks.values()), "checks": checks, "z": z, "z_vs_calib": zc, "t_slope": ts, "matched_diff_ci": ci}
+
+
+# ------------------------------------------------------------------------------------------------------ sharp skew
+def sharp_diagnostic(table: pd.DataFrame, n_blocks: int = 5) -> dict:
+    """Novig / ProphetX only exist in the feed from the 2025 season, so a sharp-vs-soft skew can never be TRAINED on earlier
+    seasons. This is the exploratory check on the seasons that have it: does skew = logit(p_sharp) - logit(p_mkt) carry
+    information about the outcome beyond the market? Offset-logistic single-slope fit, date-block cross-validated (NOT
+    chronological: later blocks help fit earlier ones), paired log loss vs the market with date-clustered SE."""
+    sk = table[["p_novig", "p_prophetx"]].astype(float).mean(axis=1, skipna=True)
+    t = table.assign(skew=np.where(sk.notna(), logit(sk.fillna(0.5)) - logit(table["p_mkt"]), np.nan))
+    t = t[t["skew"].notna()].copy()
+    if len(t) < 500:
+        return {"n": int(len(t)), "note": "too few rows with a sharp-book quote"}
+    t["skew"] = np.clip(t["skew"], -1.5, 1.5)
+    dates = sorted(t["game_date"].unique())
+    block = {d: i * n_blocks // len(dates) for i, d in enumerate(dates)}
+    b = t["game_date"].map(block).to_numpy()
+    p_cv = np.zeros(len(t))
+    for k in range(n_blocks):
+        tr, te = b != k, b == k
+        mdl = OffsetRidge(np.array([1.0])).fit(t.loc[tr, ["skew"]].to_numpy(float), t.loc[tr, "over"].to_numpy(float), logit(t.loc[tr, "p_mkt"]))
+        p_cv[te] = sigmoid(logit(t.loc[te, "p_mkt"]) + mdl.margin(t.loc[te, ["skew"]].to_numpy(float)))
+    y, pm = t["over"].to_numpy(float), np.clip(t["p_mkt"].to_numpy(float), *CLIP)
+    pl = paired_logloss(y, p_cv, pm, t["game_date"].to_numpy())
+    full = OffsetRidge(np.array([1.0])).fit(t[["skew"]].to_numpy(float), y, logit(t["p_mkt"]))
+    gap = np.clip(sigmoid(logit(t["p_mkt"]) + full.margin(t[["skew"]].to_numpy(float))) - pm, -1, 1)
+    sl = residual_slope(y, np.clip(pm + (p_cv - pm), *CLIP), pm, t["game_date"].to_numpy())
+    corr = float(np.corrcoef(t["skew"], y - pm)[0, 1])
+    return {"n": int(len(t)), "seasons": sorted(int(s) for s in t["season"].unique()), "coverage": float(len(t) / len(table[table['season'].isin(t['season'].unique())])),
+            "mean_skew": float(t["skew"].mean()), "sd_skew": float(t["skew"].std()), "corr_skew_vs_realised_gap": corr,
+            "cv_logloss": pl, "cv_slope": sl}
+
+
+# --------------------------------------------------------------------------------------------------------------- render
+def _pct(x, d=2):
+    return "n/a" if x is None or x != x else f"{100 * x:+.{d}f}%"
+
+
+def _ci(c):
+    return "[n/a]" if not c or c[0] != c[0] else f"[{100 * c[0]:+.1f}, {100 * c[1]:+.1f}]"
+
+
+def render_block(label: str, res: dict, models=("p_ridge", "p_gbdt", "p_auto", "p_blend_c", "p_calib")) -> str:
+    L_ = [f"#### {label}", "", f"n = {res['n']:,} props, {res['n_dates']} game dates, over rate {res['over_rate']:.3f}, market ECE {res['ece_market']:.4f}", ""]
+    L_ += ["| model | LL market | LL model | d LL vs market (SE) | z | d LL vs calibration-only (z) | Brier skill vs mkt (SE) | ECE model | resid slope b (t) | mean abs gap |",
+           "|---|---|---|---|---|---|---|---|---|---|"]
+    for name in models:
+        m = res["models"].get(name)
+        if not m:
+            continue
+        a, b, s = m["logloss"], m["brier"], m["slope"]
+        vc = m.get("vs_calib")
+        vcs = "n/a" if not vc or name == "p_calib" else f"{vc['d']:+.5f} ({vc['z']:+.2f})"
+        L_.append(f"| {name[2:]} | {a['ll_market']:.4f} | {a['ll_model']:.4f} | {a['d']:+.5f} ({a['se']:.5f}) | {a['z']:+.2f} | {vcs} | "
+                  f"{b['bss'] * 100:+.3f}% ({b['se'] * 100:.3f}) | {m['ece']:.4f} | {s['b']:+.2f} ({s['t']:+.1f}) | {m['mean_abs_gap']:.4f} |")
+    bl = res.get("blind")
+    if bl:
+        L_.append("")
+        L_.append("No-information controls (every prop, flat 1u): " + "; ".join(
+            f"{k.replace('_', ' ')} at {price} price ROI {_pct(v[price]['roi'])} {_ci(v[price]['roi_ci'])}" for k, v in bl.items() for price in ("med", "best")) + ".")
+    L_.append("")
+    return "\n".join(L_)
+
+
+def render_roi(label: str, res: dict, model: str) -> str:
+    m = res["models"].get(model)
+    if not m:
+        return ""
+    L_ = [f"##### ROI, {label}, model `{model[2:]}` (flat 1u, one bet per prop, edge = model P(side) - implied price)", "",
+          "| price | edge bucket | n bets | ROI [95% CI] | hit | market-expected ROI | EXCESS over market-expected [CI] | no-model control ROI (n) | model - control [CI] |",
+          "|---|---|---|---|---|---|---|---|---|"]
+    for price in ("med", "best"):
+        for r in m["roi"][price]["buckets"]:
+            hi = "+" if r["hi"] > 1 else f"-{100 * r['hi']:.0f}"
+            nm = f"{100 * r['lo']:.0f}{hi}%"
+            if not r["n"]:
+                L_.append(f"| {price} | {nm} | 0 | | | | | {_pct(r.get('ctrl_roi'))} ({r.get('ctrl_n', 0)}) | |")
+                continue
+            L_.append(f"| {price} | {nm} | {r['n']} | {_pct(r['roi'])} {_ci(r['roi_ci'])} | {r['hit']:.3f} | {_pct(r['mkt_ev'])} | "
+                      f"{_pct(r['excess'])} {_ci(r['excess_ci'])} | {_pct(r['ctrl_roi'])} ({r['ctrl_n']}) | {_ci(r.get('diff_ci'))} |")
+    for price in ("med", "best"):
+        g = m["roi"][price]["ge2"]
+        if g["n"]:
+            L_.append(f"| {price} | all >= 2% | {g['n']} | {_pct(g['roi'])} {_ci(g['roi_ci'])} | | {_pct(g['mkt_ev'])} | "
+                      f"{_pct(g['excess'])} {_ci(g['excess_ci'])} | {_pct(g.get('ctrl_roi'))} ({g.get('ctrl_n', 0)}) | {_ci(g.get('diff_ci'))} |")
+    g = m["roi"]["best"]["ge2"]
+    for cname, c in g.get("matched", {}).items():
+        L_.append(f"| best | >= 2%, vs `{cname}` control with the SAME number of bets (top-K by its own edge) | {c['n']} | {_pct(c['roi'])} | | | | "
+                  f"model - control {_pct(c['diff'])} | {_ci(c['diff_ci'])} |")
+    mono = m["monotone_best"]
+    L_.append("")
+    L_.append(f"Edge-bucket monotonicity at the best price: " + ("not computable (fewer than 3 buckets with >= 30 bets)" if mono["steps"] is None else
+              f"{mono['steps_up']} of {mono['steps']} steps up, rank correlation {mono['spearman']:+.2f}") + ".")
+    c = res["control"]
+    L_.append("No-model control, all buckets pooled (best-quote vs consensus alone): " +
+              (f"{c['best']['ge2']['n']} bets at >= 2%, ROI {_pct(c['best']['ge2'].get('roi'))}, market-expected {_pct(c['best']['ge2'].get('mkt_ev'))}, excess {_pct(c['best']['ge2'].get('excess'))}" if c["best"]["ge2"]["n"] else "no bets") + ".")
+    L_.append("")
+    return "\n".join(L_)
+
+
+def render_quintiles(res: dict, model: str) -> str:
+    m = res["models"].get(model)
+    if not m:
+        return ""
+    L_ = [f"Residual quintiles, `{model[2:]}` (props sorted by the model's gap to the market): mean model gap -> realised gap (y - p_mkt)", ""]
+    L_ += ["| quintile | n | mean model gap | realised gap |", "|---|---|---|---|"]
+    for i, q in enumerate(m["quintiles"], 1):
+        L_.append(f"| {i} | {q['n']} | {q['mean_gap'] * 100:+.2f} pts | {q['real_gap'] * 100:+.2f} pts |")
+    return "\n".join(L_) + "\n"
+
+
+def render_per_stat(label: str, res: dict, model: str) -> str:
+    m = res["models"].get(model)
+    if not m or not m["per_stat"]:
+        return ""
+    L_ = [f"##### per stat, {label}, model `{model[2:]}`", "",
+          "| stat | n | d LL (SE) | z | Brier skill | slope b (t) | bets >= 2% (best) | ROI | excess | no-model ROI |", "|---|---|---|---|---|---|---|---|---|---|"]
+    for stat, r in sorted(m["per_stat"].items()):
+        L_.append(f"| {stat} | {r['n']} | {r['d']:+.5f} ({r['se']:.5f}) | {r['z']:+.2f} | {r['bss'] * 100:+.3f}% | {r['slope']:+.2f} ({r['t_slope']:+.1f}) | "
+                  f"{r['n_bets']} | {_pct(r['roi_best'])} | {_pct(r['excess_best'])} | {_pct(r['ctrl_roi_best'])} |")
+    return "\n".join(L_) + "\n"
+
+
+def prepare(table: pd.DataFrame) -> pd.DataFrame:
+    """Validate the schema and drop what cannot be scored (pushes, no price, p_mkt outside (0, 1)). Returns a clean frame."""
+    miss = [c for c in REQUIRED if c not in table.columns]
+    if miss:
+        raise ValueError(f"prop table is missing columns {miss}")
+    t = table.copy()
+    for c in ("p_mkt", "over", "line", "best_over_odds", "best_under_odds", "med_over_odds", "med_under_odds"):
+        t[c] = pd.to_numeric(t[c], errors="coerce")
+    if "push" in t.columns:
+        t = t[~t["push"].fillna(False).astype(bool)]
+    t = t.dropna(subset=["p_mkt", "over", "best_over_odds", "best_under_odds", "med_over_odds", "med_under_odds"])
+    t = t[(t["p_mkt"] > 0.0) & (t["p_mkt"] < 1.0)]
+    t["date"] = t["date"].astype(str).str[:10]
+    t["game_date"] = t["game_date"].astype(str).str[:10]
+    t["season"] = t["season"].astype(int)
+    return t.sort_values(["date", "stat"], kind="mergesort").reset_index(drop=True)
+
+
+def render_study(sport: str, res: dict) -> str:
+    """Markdown tables for a `study` result (unedited numbers; the analysis doc wraps them in prose)."""
+    L_ = [f"### {sport}: market-residual model, walk-forward (UNVALIDATED)", "",
+          f"Seasons in the table: {res['seasons']}; rows by season {res['rows_by_season']}; rows by stat {res['rows_by_stat']}.",
+          f"Held-out season: {res['holdout_season']} ({'SCORED in this run' if res['report_holdout'] else 'NOT touched in this run'}).", "",
+          "Folds (hyper-parameters chosen on the season before the test season; `valid d` = paired log-loss gain of the best "
+          "grid point vs the market there, negative = better):", "",
+          "| test season | n train | n test | ridge (lam_main, lam_stat) | gbdt (depth, rounds) | valid d ridge | valid d gbdt |", "|---|---|---|---|---|---|---|"]
+    for f in res["folds"]:
+        c, v = f["chosen"], f["valid_d"]
+        L_.append(f"| {f['season']} | {f['n_train']} | {f['n_test']} | {c['ridge']} | {c['gbdt']} | {v['ridge']:+.5f} | {v['gbdt']:+.5f} |")
+    L_.append("")
+    blocks = [("development folds pooled (seasons the inner validation could still see)", res.get("dev_pooled"))]
+    blocks += [(f"season {s}", r) for s, r in sorted(res["per_season"].items())]
+    for label, r in blocks:
+        if r is None:
+            continue
+        tag = " (HELD OUT, scored once)" if label == f"season {res['holdout_season']}" and res["report_holdout"] else ""
+        L_.append(render_block(label + tag, r))
+    d = res.get("dev_pooled")
+    if d:
+        for model in ("p_ridge", "p_gbdt"):
+            L_.append(render_roi("development folds pooled", d, model))
+            L_.append(render_per_stat("development folds pooled", d, model))
+            L_.append(render_quintiles(d, model))
+    h = res.get("holdout")
+    if h:
+        for model in ("p_ridge", "p_gbdt"):
+            L_.append(render_roi(f"held-out {res['holdout_season']}", h, model))
+            L_.append(render_per_stat(f"held-out {res['holdout_season']}", h, model))
+            L_.append(render_quintiles(h, model))
+        L_.append("Verdicts on the held-out season (all four checks must hold; bars set before this season was scored: log-loss z vs market <= "
+                  f"{BARS['z_logloss']}, z vs the calibration-only model <= {BARS['z_vs_calib']}, residual-slope t >= {BARS['t_slope']} with b > 0, "
+                  "best-price >= 2% ROI above the same-number-of-bets line-shopping control with the paired CI above 0):")
+        L_.append("")
+        for m, v in res["verdict"].items():
+            L_.append(f"- {m[2:]}: {'CLEARS' if v['clears'] else 'does not clear'} | " +
+                      ", ".join(f"{k}={'yes' if ok else 'no'}" for k, ok in v.get("checks", {}).items()))
+        L_.append("")
+    if res.get("sharp"):
+        L_.append("Sharp-vs-soft skew (Novig / ProphetX only quote from the 2025 season, so this CANNOT be trained on history; exploratory):")
+        L_.append("")
+        L_.append("```\n" + json.dumps(res["sharp"], indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + "\n```")
+    return "\n".join(L_) + "\n"
+
+
+def study(table: pd.DataFrame, holdout: int, report_holdout: bool = False, post: tuple = (), nthread: int = 4, n_boot: int = 600,
+          log=None) -> tuple:
+    """The whole protocol on a prop table. Development folds are every season before `holdout` that has two earlier seasons;
+    the `holdout` season (the latest full one) is scored ONLY when report_holdout is True, and then exactly once
+    (hyper-parameters from the season before it). `post` = later, partial seasons scored the same way after the holdout.
+    Returns (results dict, predictions frame aligned with the prepared table)."""
+    t = prepare(table)
+    seasons = sorted(t["season"].unique())
+    dev_seasons = [s for s in seasons if s < holdout]
+    dev_tests = [s for s in dev_seasons if len([x for x in dev_seasons if x < s]) >= 2]
+    use = t if report_holdout else t[t["season"] < holdout]
+    test_seasons = dev_tests + ([holdout] if report_holdout else []) + [s for s in post if report_holdout and s in seasons]
+    preds, folds = walk_forward(use, test_seasons, nthread=nthread, log=log)
+    out = {"holdout_season": int(holdout), "report_holdout": bool(report_holdout), "seasons": [int(s) for s in seasons],
+           "rows_by_season": {int(k): int(v) for k, v in t.groupby("season").size().items()},
+           "rows_by_stat": {str(k): int(v) for k, v in t.groupby("stat").size().items()},
+           "folds": [{"season": f.season, "n_train": f.n_train, "n_test": f.n_test,
+                      "chosen": {k: [float(x) for x in v] for k, v in f.chosen.items()}, "valid_d": f.valid} for f in folds],
+           "per_season": {}}
+    if not len(preds):
+        return out, preds
+    te = use.loc[preds.index]
+    for s in sorted(te["season"].unique()):
+        out["per_season"][int(s)] = evaluate(te[te["season"] == s], preds, n_boot=n_boot)
+    dev = te[te["season"].isin(dev_tests)]
+    if len(dev):
+        out["dev_pooled"] = evaluate(dev, preds, n_boot=n_boot)
+    if report_holdout and holdout in out["per_season"]:
+        out["holdout"] = out["per_season"][holdout]
+        out["verdict"] = {m: verdict(out["holdout"], m) for m in ("p_ridge", "p_gbdt", "p_auto")}
+    if report_holdout and {"p_novig", "p_prophetx"} <= set(t.columns):
+        out["sharp"] = sharp_diagnostic(t[t["season"] >= holdout])
+    return out, preds
```

#### nba/props/residual.py (+165/-0)

```diff
diff --git a/nba/props/residual.py b/nba/props/residual.py
new file mode 100644
index 0000000..712d166
--- /dev/null
+++ b/nba/props/residual.py
@@ -0,0 +1,165 @@
+"""NBA player-prop MARKET-RESIDUAL model: table builder + CLI. UNVALIDATED, research only, NOT wired into the board or the Official tier.
+
+    # 1. price every historical consensus prop with the SERVING engine as of the game (existing study script, ~4 min on 8 workers)
+    python -m nba.props.residual build --bp-dir <Odds/bettingpros_nba copy> --master <player_boxscores_master.csv> --work-dir W
+    # 2. development folds only (the holdout season is NEVER touched without --report-holdout)
+    python -m nba.props.residual run --table W/residual_table.parquet --out-md dev.md
+    # 3. the held-out latest season, once
+    python -m nba.props.residual run --table W/residual_table.parquet --report-holdout --out-md final.md --out-json final.json
+
+The engine column is `ship_noabs` (the shipped hierarchical engine with NO absence information). The `ship` / `old` oracle
+variants of scripts.nba_engine_vs_market are fed the box score's own list of absentees (a leak of the game being priced) and are
+never used here. The market quote is the last snapshot of the day (after injury news), so `ship_noabs` is under-informed relative
+to the market: a residual model can partly learn "the market knows who is out", which is a real but un-actionable gap.
+
+Rows: the five BettingPros NBA markets (points, rebounds, assists, threes, PRA), seasons 2021..2025 (start year), >= 3 two-sided
+reference books, one modal line per (event, player, stat), void (DNP) props removed. See scripts/nba_engine_vs_market.py for the
+identity join and mlb_core/odds/props_residual.py for the model and the protocol.
+"""
+from __future__ import annotations
+
+import argparse
+import glob
+import json
+import logging
+import os
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.data import cockpit_form as cf
+from mlb_core.odds import bettingpros_props as bpp
+from mlb_core.odds import props_residual as R
+
+log = logging.getLogger("nba.props.residual")
+
+ENGINE_VARIANT = "ship_noabs"
+HOLDOUT_SEASON = 2025                     # 2025-26, the latest full season in the price history
+STAT_COLS = {"points": ("points",), "rebounds": ("rebounds",), "assists": ("assists",), "threes": ("three_points_made",),
+             "pra": ("points", "rebounds", "assists")}
+BP_STAT = {"pts": "points", "reb": "rebounds", "ast": "assists", "threes": "threes", "pra": "pra"}
+
+
+def master_games(master: pd.DataFrame) -> pd.DataFrame:
+    """Box-score master -> one row per PLAYED non-preseason game with the five stat values and minutes (engine_eval.load_master's
+    filters). Columns: pid, date, season, minutes, points, rebounds, assists, threes, pra."""
+    df = master[~master["season_type"].astype(str).str.lower().eq("preseason")]
+    df = df[df["played"].astype(str).str.lower().isin(["true", "1", "1.0"])].copy()
+    df["minutes"] = df["minutes"].map(cf._minutes)
+    df = df[df["minutes"].fillna(0) > 0]
+    out = pd.DataFrame({"pid": df["player_id"].to_numpy(), "date": df["date"].astype(str).str[:10].to_numpy(),
+                        "season": df["season_year"].astype(int).to_numpy(), "minutes": df["minutes"].astype(float).to_numpy()})
+    for stat, cols in STAT_COLS.items():
+        out[stat] = sum(pd.to_numeric(df[c], errors="coerce").to_numpy() for c in cols)
+    return out.dropna(subset=["pid"]).reset_index(drop=True)
+
+
+def build_extras(bp_dir: str, cons: pd.DataFrame) -> pd.DataFrame:
+    """Median prices, opening line / price and sharp-book fair probabilities for every consensus row (one market at a time)."""
+    parts = []
+    for bp_stat, slug in {k: v for k, v in bpp.SPORTS["NBA"].items() if k in BP_STAT}.items():
+        files = sorted(glob.glob(os.path.join(bp_dir, slug, "*.parquet")))
+        c = cons[cons["stat"] == bp_stat]            # the loader labels rows with the BettingPros label (pts, reb, ...)
+        if not files or not len(c):
+            continue
+        long_df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True).drop_duplicates(subset=bpp.DEDUP_KEY, keep="last")
+        ex = R.market_extras(long_df, c.assign(player_id=c["player_id"]))
+        parts.append(ex.assign(stat=BP_STAT[bp_stat]))
+        log.info("extras %s: %d rows", bp_stat, len(ex))
+    return pd.concat(parts, ignore_index=True)
+
+
+def build_table(priced: pd.DataFrame, extras: pd.DataFrame, games: pd.DataFrame, variant: str = ENGINE_VARIANT) -> pd.DataFrame:
+    """Priced props (scripts.nba_engine_vs_market `priced.parquet`) + market extras + player form -> the residual model's table.
+    `priced` is read as is: its consensus columns are the loader's, its engine columns are as of the game."""
+    p = priced.dropna(subset=[f"p_{variant}", f"mu_{variant}"]).copy()
+    p["event_id"] = p["event_id"].astype("Int64")
+    p["player_id"] = pd.to_numeric(p["player_id"]).astype("Int64")
+    ex = extras.assign(event_id=extras["event_id"].astype("Int64"), player_id=pd.to_numeric(extras["player_id"]).astype("Int64"))
+    t = p.merge(ex, on=["event_id", "player_id", "stat", "line"], how="left")
+    t["pid"] = t["master_pid"]
+    base = pd.DataFrame({
+        "sport": "nba", "game_id": t["event_id"].astype(str), "player": t["player"], "pid": t["pid"], "date": t["date"],
+        "game_date": t["game_date"], "season": t["season"].astype(int), "stat": t["stat"], "line": t["line"].astype(float),
+        "y": t["y"], "over": t["over"], "push": t["push"], "p_mkt": t["p_over_cons"], "n_books": t["n_books"], "disp": t["disp"],
+        "best_over_odds": t["best_over_odds"], "best_under_odds": t["best_under_odds"], "med_over_odds": t["med_over_odds"],
+        "med_under_odds": t["med_under_odds"], "open_line": t["open_line"], "open_p": t["open_p"],
+        "p_novig": t["p_novig"], "p_prophetx": t["p_prophetx"], "p_pinnacle": t["p_pinnacle"],
+        "eng_mu": t[f"mu_{variant}"], "eng_p": t[f"p_{variant}"], "eng0_p": t["p_old_noabs"] if "p_old_noabs" in t else np.nan,
+    })
+    parts = []
+    for stat, h in base.groupby("stat"):
+        gv = games.assign(value=games[stat])
+        hist = R.history_features(gv, h[["pid", "date", "season"]])
+        gm = games.assign(value=games["minutes"])
+        mh = R.history_features(gm, h[["pid", "date", "season"]], prefix="min_")
+        parts.append(pd.concat([h, hist, mh[["min_m_l5", "min_m_season"]].rename(columns={"min_m_l5": "min_l5", "min_m_season": "min_season"})], axis=1))
+    return pd.concat(parts).sort_index()
+
+
+def build(args) -> int:
+    """Run the price pipeline (scripts.nba_engine_vs_market) when `priced.parquet` is absent, then write residual_table.parquet."""
+    from scripts import nba_engine_vs_market as S
+    os.makedirs(args.work_dir, exist_ok=True)
+    cons = S.load_consensus(args.bp_dir, os.path.join(args.work_dir, "cons.parquet"))
+    cache = os.path.join(args.work_dir, "priced.parquet")
+    if not os.path.exists(cache):
+        index, dnp = S.load_master(args.master)
+        props, cov = S.join_props(cons, index, dnp, None)
+        log.info("joined %d of %d consensus rows", cov["matched"], cov["consensus_rows"])
+        priced, _ = S.replay_props(props, index, dnp, args.workers, 1)
+        priced.to_parquet(cache, index=False)
+    priced = pd.read_parquet(cache)
+    ex_path = os.path.join(args.work_dir, "residual_extras.parquet")
+    if os.path.exists(ex_path):
+        extras = pd.read_parquet(ex_path)
+    else:
+        extras = build_extras(args.bp_dir, cons)
+        extras.to_parquet(ex_path, index=False)
+    games = master_games(pd.read_csv(args.master, low_memory=False))
+    table = build_table(priced, extras, games)
+    table.to_parquet(os.path.join(args.work_dir, "residual_table.parquet"), index=False)
+    log.info("table: %d rows, seasons %s", len(table), sorted(table["season"].unique()))
+    return 0
+
+
+def run(args) -> int:
+    table = pd.read_parquet(args.table)
+    res, preds = R.study(table, holdout=args.holdout, report_holdout=args.report_holdout, nthread=args.nthread, n_boot=args.boot, log=log.info)
+    if args.out_json:
+        with open(args.out_json, "w") as fh:
+            json.dump(res, fh, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
+    if args.out_preds:
+        preds.to_parquet(args.out_preds)
+    md = R.render_study("NBA", res)
+    if args.out_md:
+        with open(args.out_md, "w") as fh:
+            fh.write(md)
+    print(md)
+    return 0
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
+    sub = ap.add_subparsers(dest="cmd", required=True)
+    b = sub.add_parser("build", help="price the props and write the residual table")
+    b.add_argument("--bp-dir", required=True)
+    b.add_argument("--master", required=True)
+    b.add_argument("--work-dir", required=True)
+    b.add_argument("--workers", type=int, default=8)
+    r = sub.add_parser("run", help="walk-forward evaluation")
+    r.add_argument("--table", required=True)
+    r.add_argument("--holdout", type=int, default=HOLDOUT_SEASON)
+    r.add_argument("--report-holdout", action="store_true", help="ALSO score the held-out season (once, at the end)")
+    r.add_argument("--nthread", type=int, default=4)
+    r.add_argument("--boot", type=int, default=600)
+    r.add_argument("--out-md")
+    r.add_argument("--out-json")
+    r.add_argument("--out-preds")
+    a = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
+    return build(a) if a.cmd == "build" else run(a)
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nfl/props/residual.py (+195/-0)

```diff
diff --git a/nfl/props/residual.py b/nfl/props/residual.py
new file mode 100644
index 0000000..89152fd
--- /dev/null
+++ b/nfl/props/residual.py
@@ -0,0 +1,195 @@
+"""NFL player-prop MARKET-RESIDUAL model: table builder + CLI. UNVALIDATED, research only, NOT wired into the board or the Official tier.
+
+    # data: nflverse mirror through mlb_core.storage (MLB_BASE_DATA=<local copy> or the bucket) + a local copy of Odds/bettingpros_nfl
+    python -m nfl.props.residual build --bp-dir <Odds/bettingpros_nfl copy> --work-dir W [--seasons 2021-2026]
+    python -m nfl.props.residual run --table W/residual_table.parquet --out-md dev.md                       # development folds only
+    python -m nfl.props.residual run --table W/residual_table.parquet --report-holdout --out-md final.md    # the held-out season, once
+
+The engine column is the hierarchical NFL engine (`nfl.models.hierarchical_live`, no pbp / injury context: the replay in
+nfl.props.engine_eval.replay_hierarchical) priced at the BOOK's line as of the game (history = games strictly before the week).
+Markets: pass attempts / completions / yards / TDs / interceptions, rush attempts / yards, receptions, receiving yards (anytime
+TD has no two-sided price; rush+rec yards only exists from 2025). Rows are the >= 3 two-sided reference-book consensus at the
+modal line, identity fail-closed through nfl.props.resolve (about 30% of consensus rows do not resolve: the same loss as the
+2026-10 hierarchical-vs-market study). Pushes (integer lines) are removed from every score.
+"""
+from __future__ import annotations
+
+import argparse
+import glob
+import json
+import logging
+import os
+
+import numpy as np
+import pandas as pd
+
+from mlb_core.data import cockpit_form as cf
+from mlb_core.odds import bettingpros_loader as L
+from mlb_core.odds import bettingpros_props as bpp
+from mlb_core.odds import model_vs_market as MVM
+from mlb_core.odds import props_residual as R
+
+log = logging.getLogger("nfl.props.residual")
+
+HOLDOUT_SEASON = 2025
+POST_SEASONS = (2026,)                    # the partial season after the holdout (weeks 1-5 at the time of writing)
+LABEL_OF = {"pass_att": "pass_attempts", "pass_cmp": "pass_completions", "pass_int": "interceptions", "pass_yds": "pass_yds",
+            "pass_tds": "pass_tds", "rec_yds": "rec_yds", "receptions": "receptions", "rush_att": "rush_attempts",
+            "rush_yds": "rush_yds"}      # BettingPros label -> engine stat (same map as nfl.props.engine_eval.MARKET_STAT)
+
+
+def parse_seasons(spec: str) -> list:
+    out = []
+    for part in spec.split(","):
+        lo, _, hi = part.strip().partition("-")
+        out.extend(range(int(lo), int(hi or lo) + 1))
+    return sorted(set(out))
+
+
+def load_consensus(bp_dir: str, cache: str | None = None) -> tuple:
+    """-> (consensus frame with the BettingPros label in `stat`, {label: long table}) for the markets the engine models."""
+    longs, parts = {}, []
+    for label, slug in bpp.SPORTS["NFL"].items():
+        if label not in LABEL_OF:
+            continue
+        files = sorted(glob.glob(os.path.join(bp_dir, slug, "*.parquet")))
+        if not files:
+            continue
+        ld = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True).drop_duplicates(subset=bpp.DEDUP_KEY, keep="last")
+        c = L.consensus_from_long(ld, min_books=3, stat_map={slug: label}, sport="NFL", grace_minutes=L.DEFAULT_GRACE_MINUTES["NFL"])
+        log.info("consensus %s: %d quote rows -> %d props", label, len(ld), len(c))
+        longs[label] = ld
+        parts.append(c)
+    return pd.concat(parts, ignore_index=True), longs
+
+
+def market_tables(cons: pd.DataFrame, longs: dict, resolver) -> tuple:
+    """Screen + identity-resolve the consensus exactly as nfl.props.engine_eval.build_market_table does, and keep every row's
+    market extras. Returns ({(gsis_id, game_date, stat): {line, p_market, n_books}} for the replay, DataFrame of the kept rows)."""
+    from nfl.props import history_join as HJ
+    keep, n_in, dropped = MVM.screen_consensus(cons, LABEL_OF, 3)
+    dropped = dict(dropped, unresolved=0, ambiguous=0, duplicate=0)
+    ids, bad = HJ._resolve_rows(keep, resolver)
+    dropped["unresolved"], dropped["ambiguous"] = bad["unresolved"], bad["ambiguous"]
+    keep = keep.assign(gsis_id=ids)
+    keep = keep[keep["gsis_id"].notna()]
+    dup = keep.duplicated(["gsis_id", "game_date", "model_stat"], keep=False)
+    dropped["duplicate"] = int(dup.sum())
+    keep = keep[~dup].reset_index(drop=True)
+    ex = []
+    for label, ld in longs.items():
+        k = keep[keep["stat"] == label]
+        if len(k):
+            ex.append(R.market_extras(ld, k).assign(stat=label))
+    ex = pd.concat(ex, ignore_index=True)
+    keep = keep.assign(event_id=keep["event_id"].astype("Int64"), player_id=pd.to_numeric(keep["player_id"]).astype("Int64"))
+    keep = keep.merge(ex.assign(event_id=ex["event_id"].astype("Int64"), player_id=ex["player_id"].astype("Int64")),
+                      on=["event_id", "player_id", "line", "stat"], how="left")
+    market = {(r["gsis_id"], str(r["game_date"])[:10], r["model_stat"]): {"line": float(r["line"]), "p_market": float(r["p_over_cons"]),
+                                                                           "n_books": int(r["n_books"])} for r in keep.to_dict("records")}
+    cov = {"consensus_rows": n_in, "matched_identity": len(market), **dropped}
+    return market, keep, cov
+
+
+def stat_values(df: pd.DataFrame, schedules: pd.DataFrame) -> pd.DataFrame:
+    """Player logs -> one row per player-game with the date (nflverse gameday) and every market stat in the line's unit."""
+    gd = dict(zip(schedules["game_id"], schedules["gameday"].astype(str).str[:10]))
+    out = pd.DataFrame({"pid": df["player_id"].to_numpy(), "date": df["game_id"].map(gd).to_numpy(), "season": df["season"].astype(int).to_numpy()})
+    for stat in set(LABEL_OF.values()):
+        cols = cf.NFL_STATS[stat][0]
+        out[stat] = sum(pd.to_numeric(df[c], errors="coerce").to_numpy() for c in cols)
+    return out.dropna(subset=["pid", "date"]).reset_index(drop=True)
+
+
+def build_table(res: pd.DataFrame, keep: pd.DataFrame, df: pd.DataFrame, schedules: pd.DataFrame) -> pd.DataFrame:
+    """Replay rows (engine priced at the book's line) + the screened consensus rows + player form -> the residual model's table."""
+    gd = dict(zip(schedules["game_id"], schedules["gameday"].astype(str).str[:10]))
+    pl = df[["game_id", "_name", "player_id"]].drop_duplicates(["game_id", "_name"], keep=False)
+    r = res.merge(pl, left_on=["game_id", "player"], right_on=["game_id", "_name"], how="inner")
+    r["game_date"] = r["game_id"].map(gd)
+    k = keep.rename(columns={"gsis_id": "player_id", "model_stat": "stat", "stat": "bp_stat", "player_id": "bp_player_id"})
+    k = k.assign(game_date=k["game_date"].astype(str).str[:10])
+    t = r.merge(k, on=["player_id", "game_date", "stat"], how="inner", suffixes=("", "_k"))
+    t = t[np.isclose(t["line"].astype(float), t["line_k"].astype(float))]
+    base = pd.DataFrame({
+        "sport": "nfl", "game_id": t["game_id"].astype(str), "player": t["player"], "pid": t["player_id"], "date": t["game_date"],
+        "game_date": t["game_date"], "season": t["season"].astype(int), "week": t["week"].astype(int), "stat": t["stat"],
+        "line": t["line"].astype(float), "y": t["y"], "over": t["over"], "push": False, "p_mkt": t["p_over_cons"], "n_books": t["n_books_k"] if "n_books_k" in t else t["n_books"],
+        "disp": t["disp"], "best_over_odds": t["best_over_odds"], "best_under_odds": t["best_under_odds"],
+        "med_over_odds": t["med_over_odds"], "med_under_odds": t["med_under_odds"], "open_line": t["open_line"], "open_p": t["open_p"],
+        "p_novig": t["p_novig"], "p_prophetx": t["p_prophetx"], "p_pinnacle": t["p_pinnacle"],
+        "eng_mu": t["mu_hier"], "eng_p": t["p_hier"], "eng0_p": t["p_base"],
+    }).reset_index(drop=True)
+    games = stat_values(df, schedules)
+    parts = []
+    for stat, h in base.groupby("stat"):
+        hist = R.history_features(games.assign(value=games[stat]), h[["pid", "date", "season"]])
+        parts.append(pd.concat([h, hist], axis=1))
+    return pd.concat(parts).sort_index().reset_index(drop=True)
+
+
+def build(args) -> int:
+    from nfl.data.read import load
+    from nfl.props import engine_eval as EE
+    from nfl.props import env_adjust as EA
+    from nfl.props.resolve import PlayerResolver
+    seasons = parse_seasons(args.seasons)
+    os.makedirs(args.work_dir, exist_ok=True)
+    cons, longs = load_consensus(args.bp_dir)
+    sched = load("schedules")
+    resolver = PlayerResolver.from_mirror(range(min(seasons) - 1, max(seasons) + 1))
+    market, keep, cov = market_tables(cons, longs, resolver)
+    log.info("market table: %s", cov)
+    df = EE.load_player_logs(range(min(seasons) - EE.KEEP_SEASONS + 1, max(seasons) + 1))
+    cache = os.path.join(args.work_dir, "hier_market.parquet")
+    if os.path.exists(cache):
+        res = pd.read_parquet(cache)
+    else:
+        res = EE.replay_hierarchical(df, seasons, EA.game_env_table(sched), stats=sorted(set(LABEL_OF.values())), market=market)
+        res.to_parquet(cache)
+    table = build_table(res, keep, df, sched)
+    table.to_parquet(os.path.join(args.work_dir, "residual_table.parquet"), index=False)
+    log.info("table: %d rows %s", len(table), table.groupby("season").size().to_dict())
+    return 0
+
+
+def run(args) -> int:
+    table = pd.read_parquet(args.table)
+    res, preds = R.study(table, holdout=args.holdout, report_holdout=args.report_holdout, post=POST_SEASONS, nthread=args.nthread,
+                         n_boot=args.boot, log=log.info)
+    if args.out_json:
+        with open(args.out_json, "w") as fh:
+            json.dump(res, fh, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
+    if args.out_preds:
+        preds.to_parquet(args.out_preds)
+    md = R.render_study("NFL", res)
+    if args.out_md:
+        with open(args.out_md, "w") as fh:
+            fh.write(md)
+    print(md)
+    return 0
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
+    sub = ap.add_subparsers(dest="cmd", required=True)
+    b = sub.add_parser("build", help="replay the engine at the books' lines and write the residual table")
+    b.add_argument("--bp-dir", required=True)
+    b.add_argument("--work-dir", required=True)
+    b.add_argument("--seasons", default="2021-2026")
+    r = sub.add_parser("run", help="walk-forward evaluation")
+    r.add_argument("--table", required=True)
+    r.add_argument("--holdout", type=int, default=HOLDOUT_SEASON)
+    r.add_argument("--report-holdout", action="store_true", help="ALSO score the held-out season (once, at the end)")
+    r.add_argument("--nthread", type=int, default=4)
+    r.add_argument("--boot", type=int, default=600)
+    r.add_argument("--out-md")
+    r.add_argument("--out-json")
+    r.add_argument("--out-preds")
+    a = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
+    return build(a) if a.cmd == "build" else run(a)
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### scripts/props_residual_posthoc.py (+94/-0)

```diff
diff --git a/scripts/props_residual_posthoc.py b/scripts/props_residual_posthoc.py
new file mode 100644
index 0000000..fd5b988
--- /dev/null
+++ b/scripts/props_residual_posthoc.py
@@ -0,0 +1,94 @@
+"""POST-HOC robustness tables for the props market-residual study (run AFTER the held-out season was scored, so nothing here selects
+anything; it only describes the saved predictions).
+
+    PYTHONPATH=. python -m scripts.props_residual_posthoc --table residual_table.parquet --preds final_preds.parquet --holdout 2025
+
+Prints: paired log loss between every pair of models on each season (is the feature model better than the earlier c-only blend?),
+the per-stat gain of every model, the gain by calendar month (is it one lucky stretch?), and the ROI at the MEDIAN book price for
+looser edge cuts (0 / 1 / 2%).
+"""
+from __future__ import annotations
+
+import argparse
+
+import pandas as pd
+
+from mlb_core.odds import props_residual as R
+
+MODELS = ("p_ridge", "p_gbdt", "p_blend_c", "p_calib")
+
+
+def pair_table(te: pd.DataFrame, preds: pd.DataFrame) -> pd.DataFrame:
+    y, cl = te["over"].to_numpy(float), te["game_date"].to_numpy()
+    rows = []
+    for a in MODELS:
+        for b in ("p_mkt",) + tuple(m for m in MODELS if m != a):
+            if a == b:
+                continue
+            r = R.paired_logloss(y, preds.loc[te.index, a].to_numpy(float), preds.loc[te.index, b].to_numpy(float), cl)
+            rows.append({"a": a[2:], "b": b[2:], "d": r["d"], "se": r["se"], "z": r["z"]})
+    return pd.DataFrame(rows)
+
+
+def stat_table(te: pd.DataFrame, preds: pd.DataFrame) -> pd.DataFrame:
+    rows = []
+    for stat, sub in te.groupby("stat"):
+        y, cl = sub["over"].to_numpy(float), sub["game_date"].to_numpy()
+        pm = preds.loc[sub.index, "p_mkt"].to_numpy(float)
+        row = {"stat": stat, "n": len(sub)}
+        for m in MODELS:
+            r = R.paired_logloss(y, preds.loc[sub.index, m].to_numpy(float), pm, cl)
+            row[m[2:]] = f"{r['d']:+.5f} ({r['z']:+.1f})"
+        rows.append(row)
+    return pd.DataFrame(rows)
+
+
+def month_table(te: pd.DataFrame, preds: pd.DataFrame, model: str) -> pd.DataFrame:
+    rows = []
+    for ym, sub in te.groupby(te["game_date"].str[:7]):
+        if len(sub) < 1500:
+            continue
+        y, cl = sub["over"].to_numpy(float), sub["game_date"].to_numpy()
+        r = R.paired_logloss(y, preds.loc[sub.index, model].to_numpy(float), preds.loc[sub.index, "p_mkt"].to_numpy(float), cl)
+        rows.append({"month": ym, "n": len(sub), "d": r["d"], "z": r["z"]})
+    return pd.DataFrame(rows)
+
+
+def median_price_table(te: pd.DataFrame, preds: pd.DataFrame, thresholds=(0.0, 0.01, 0.02)) -> pd.DataFrame:
+    """ROI at the MEDIAN book price (the price a bettor can actually take at close, no best-quote artifact) for looser edge cuts."""
+    rows = []
+    for m in MODELS + ("p_mkt",):
+        for thr in thresholds:
+            r = R.roi_threshold(te, preds.loc[te.index, m].to_numpy(float), "med", thr, n_boot=300)
+            rows.append({"model": m[2:], "min_edge": thr, "n_bets": r["n"], "roi": r.get("roi"),
+                         "ci": R._ci(r.get("roi_ci")) if r["n"] else "", "mkt_expected": r.get("mkt_ev")})
+    return pd.DataFrame(rows)
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
+    ap.add_argument("--table", required=True)
+    ap.add_argument("--preds", required=True)
+    ap.add_argument("--holdout", type=int, required=True)
+    a = ap.parse_args(argv)
+    t = R.prepare(pd.read_parquet(a.table))
+    preds = pd.read_parquet(a.preds)
+    te = t.loc[preds.index]
+    for label, sub in (("development folds", te[te["season"] < a.holdout]), (f"held-out {a.holdout}", te[te["season"] == a.holdout])):
+        if not len(sub):
+            continue
+        print(f"\n## {label}: n={len(sub)}\n")
+        print("paired log loss a - b (negative = a better), date-clustered z:")
+        print(pair_table(sub, preds).round(5).to_string(index=False))
+        print("\nper stat, d LL vs market (z):")
+        print(stat_table(sub, preds).to_string(index=False))
+        for m in ("p_ridge", "p_gbdt"):
+            print(f"\nby month, {m}:")
+            print(month_table(sub, preds, m).round(5).to_string(index=False))
+        print("\nROI at the MEDIAN book price by minimum model edge (flat 1u, one bet per prop):")
+        print(median_price_table(sub, preds).round(4).to_string(index=False))
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### tests/test_props_residual.py (+246/-0)

```diff
diff --git a/tests/test_props_residual.py b/tests/test_props_residual.py
new file mode 100644
index 0000000..c9f72de
--- /dev/null
+++ b/tests/test_props_residual.py
@@ -0,0 +1,246 @@
+"""Offline tests for the props market-residual model (mlb_core/odds/props_residual.py, nba/props/residual.py, nfl/props/residual.py).
+
+The one that matters: the LEAKAGE GUARD. Garbling every row dated on or after a day t must leave the predictions for day t
+unchanged, for the form features and for the whole walk-forward model.
+"""
+import math
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from mlb_core.odds import props_residual as R
+
+
+# ------------------------------------------------------------------------------------------------------- synthetic data
+def _american(p):
+    p = np.clip(np.asarray(p, dtype=float), 0.02, 0.98)
+    return np.where(p > 0.5, -100.0 * p / (1 - p), 100.0 * (1 - p) / p)
+
+
+def synth_table(signal=0.0, seed=0, seasons=(2021, 2022, 2023, 2024), dates_per_season=40, per_date=70):
+    """Props whose true P(over) is sigmoid(logit(p_mkt) + signal * z_eng): signal = 0 -> the market is exactly right."""
+    rng = np.random.default_rng(seed)
+    rows = []
+    for s in seasons:
+        for d in range(dates_per_season):
+            day = pd.Timestamp(f"{s}-10-20") + pd.Timedelta(days=d)
+            n = per_date
+            pm = rng.uniform(0.35, 0.65, n)
+            z = rng.normal(0, 1, n)
+            line = rng.uniform(3.5, 25.5, n).round() + 0.5
+            sd = 0.5 * np.sqrt(line)
+            true = R.sigmoid(R.logit(pm) + signal * z)
+            over = (rng.uniform(size=n) < true).astype(float)
+            hold = 1.045
+            rows.append(pd.DataFrame({
+                "date": day.strftime("%Y-%m-%d"), "game_date": day.strftime("%Y-%m-%d"), "season": s,
+                "stat": rng.choice(["a", "b"], n), "player": [f"p{i}" for i in range(n)], "line": line, "over": over, "p_mkt": pm,
+                "n_books": rng.integers(3, 9, n), "disp": rng.uniform(0, 0.03, n),
+                "best_over_odds": _american(pm / hold * 1.02), "best_under_odds": _american((1 - pm) / hold * 1.02),
+                "med_over_odds": _american(pm * hold), "med_under_odds": _american((1 - pm) * hold),
+                "eng_mu": line + z * sd, "eng_p": R.sigmoid(R.logit(pm) + 0.5 * z), "sd_l20": np.nan, "n_l20": 0.0, "n_season": 0.0,
+                "m_season": np.nan, "m_prev": np.nan, "n_prev": 0.0, "m_l20": np.nan, "m_l10": np.nan, "m_l5": np.nan,
+                "open_line": np.nan, "open_p": np.nan}))
+    return pd.concat(rows, ignore_index=True)
+
+
+# ---------------------------------------------------------------------------------------------------------- numerics
+def test_cluster_se_matches_bruteforce():
+    rng = np.random.default_rng(1)
+    x = rng.normal(size=300)
+    cl = rng.integers(0, 12, 300)
+    m, se = R.cluster_mean_se(x, cl)
+    g = 12
+    sums = np.array([(x[cl == c] - x.mean()).sum() for c in range(g)])
+    assert m == pytest.approx(x.mean())
+    assert se == pytest.approx(math.sqrt((sums ** 2).sum() * g / (g - 1)) / len(x))
+
+
+def test_offset_ridge_recovers_the_residual_slope_and_ignores_the_offset():
+    rng = np.random.default_rng(2)
+    n = 40000
+    off = rng.normal(0, 1, n)
+    x = rng.normal(0, 1, n)
+    y = (rng.uniform(size=n) < R.sigmoid(off + 0.5 * x)).astype(float)
+    mdl = R.OffsetRidge(np.array([1e-3])).fit(x[:, None], y, off)
+    w = mdl.w[1] / mdl.sd[0]
+    assert w == pytest.approx(0.5, abs=0.06)
+    assert abs(mdl.w[0]) < 0.06                                   # the intercept stays near 0: the offset carries the level
+    pen = R.OffsetRidge(np.array([1e9])).fit(x[:, None], y, off)
+    assert abs(pen.w[1] / pen.sd[0]) < 1e-3                       # an infinite penalty is exactly "the market"
+
+
+# ------------------------------------------------------------------------------------------------ the protocol / guard
+def test_assert_chronological_fails_closed():
+    t = synth_table(seasons=(2021, 2022), dates_per_season=3, per_date=4)
+    a, b = t[t["season"] == 2021], t[t["season"] == 2022]
+    R.assert_chronological(a, b)
+    with pytest.raises(ValueError):
+        R.assert_chronological(t, b)
+    with pytest.raises(ValueError):
+        R.assert_chronological(b, b)                              # same-day rows may not be both training and test
+
+
+def test_history_features_cannot_see_the_prop_date_or_later():
+    rng = np.random.default_rng(3)
+    days = pd.date_range("2023-10-20", periods=40).strftime("%Y-%m-%d")
+    games = pd.DataFrame({"pid": "x", "date": days, "season": 2023, "value": rng.normal(10, 3, 40)})
+    props = pd.DataFrame({"pid": ["x"] * 3, "date": [days[10], days[25], days[39]], "season": 2023})
+    base = R.history_features(games, props)
+    for k, t in enumerate(props["date"]):
+        g2 = games.copy()
+        g2.loc[g2["date"] >= t, "value"] = 1e6                     # garble the prop's own day and everything after
+        out = R.history_features(g2, props)
+        pd.testing.assert_series_equal(out.iloc[k], base.iloc[k], check_names=False)
+    assert base.iloc[0]["n_season"] == 10                          # the 10 games BEFORE day 10, not the 11th
+    assert base.iloc[0]["m_season"] == pytest.approx(games["value"].iloc[:10].mean())
+    # previous season mean: only when that whole season precedes the prop
+    g3 = pd.concat([games, games.assign(date=pd.to_datetime(games["date"]).sub(pd.Timedelta(days=400)).dt.strftime("%Y-%m-%d"), season=2022)])
+    h = R.history_features(g3, props)
+    assert h["n_prev"].iloc[0] == 40 and h["m_prev"].iloc[0] == pytest.approx(games["value"].mean())
+
+
+def test_first_game_of_a_season_has_zero_season_games():
+    games = pd.DataFrame({"pid": ["x"] * 5, "date": ["2022-11-01", "2022-11-03", "2022-11-05", "2022-11-07", "2022-11-09"],
+                          "season": 2022, "value": [1.0, 2.0, 3.0, 4.0, 5.0]})
+    props = pd.DataFrame({"pid": ["x"], "date": ["2023-10-25"], "season": 2023})
+    h = R.history_features(games, props)
+    assert h["n_season"].iloc[0] == 0 and np.isnan(h["m_season"].iloc[0])
+    assert h["m_prev"].iloc[0] == pytest.approx(3.0) and h["n_prev"].iloc[0] == 5
+    assert h["m_l5"].iloc[0] == pytest.approx(3.0)
+
+
+def test_walk_forward_predictions_do_not_move_when_the_future_is_garbled():
+    """THE LEAKAGE GUARD. Take the test season, pick a day t inside it, garble every column of every row dated after t and the
+    labels (and nothing but the labels) of day t itself: the predictions for day t must be bit-identical."""
+    t = synth_table(signal=0.4, seed=5, seasons=(2021, 2022, 2023), dates_per_season=25, per_date=60)
+    base_p, _ = R.walk_forward(R.prepare(t), [2023], nthread=1)
+    prepared = R.prepare(t)
+    day = "2023-10-31"
+    assert (prepared["date"] == day).any()
+    g = prepared.copy()
+    after, same = g["date"] > day, g["date"] == day
+    rng = np.random.default_rng(9)
+    for c in ("p_mkt", "eng_mu", "eng_p", "line", "n_books", "disp", "med_over_odds", "med_under_odds", "best_over_odds", "best_under_odds"):
+        g[c] = g[c].astype(float)
+        g.loc[after, c] =rng.uniform(0.2, 0.8, int(after.sum())) * (g.loc[after, c].abs().mean() or 1.0)
+    g.loc[after | same, "over"] = rng.integers(0, 2, int((after | same).sum())).astype(float)
+    new_p, _ = R.walk_forward(g, [2023], nthread=1)
+    a = base_p.loc[prepared.index[same]]
+    b = new_p.loc[g.index[same]]
+    assert len(a) > 0
+    pd.testing.assert_frame_equal(a, b, check_exact=True)
+
+
+def test_nothing_is_learned_when_the_market_is_exactly_right():
+    t = R.prepare(synth_table(signal=0.0, seed=11))
+    preds, folds = R.walk_forward(t, [2023, 2024], nthread=1)
+    te = t.loc[preds.index]
+    y, pm = te["over"].to_numpy(), te["p_mkt"].to_numpy()
+    for col in ("p_ridge", "p_gbdt"):
+        r = R.paired_logloss(y, preds[col].to_numpy(), pm, te["game_date"].to_numpy())
+        assert r["z"] > -2.5                                       # never "significantly better than a market that is exact"
+        assert abs(r["d"]) < 0.01
+    assert len(folds) == 2
+
+
+def test_a_planted_residual_is_found_and_the_slope_is_near_one():
+    t = R.prepare(synth_table(signal=0.5, seed=12, dates_per_season=60, per_date=100))
+    preds, _ = R.walk_forward(t, [2023, 2024], nthread=1)
+    te = t.loc[preds.index]
+    y, pm, cl = te["over"].to_numpy(), te["p_mkt"].to_numpy(), te["game_date"].to_numpy()
+    r = R.paired_logloss(y, preds["p_ridge"].to_numpy(), pm, cl)
+    assert r["d"] < 0 and r["z"] < -4
+    s = R.residual_slope(y, preds["p_ridge"].to_numpy(), pm, cl)
+    assert 0.6 < s["b"] < 1.4 and s["t"] > 4
+    res = R.evaluate(te, preds, n_boot=60)
+    assert res["models"]["p_ridge"]["logloss"]["z"] < -4
+    assert "p_auto" in res["models"]
+    g = res["models"]["p_ridge"]["roi"]["best"]["ge2"]
+    assert g["matched"]["market"]["n"] == g["n"] and g["matched"]["calibration"]["n"] == g["n"]   # same number of bets
+    v = R.verdict(res, "p_ridge")
+    assert set(v["checks"]) == {"logloss_z_vs_market", "logloss_z_vs_calibration", "slope_t", "roi_beats_matched_line_shopping_control"}
+    assert v["checks"]["logloss_z_vs_market"] and v["checks"]["logloss_z_vs_calibration"] and v["checks"]["slope_t"]
+    assert set(res["blind"]) == {"always_under", "always_over"}
+
+
+# ------------------------------------------------------------------------------------------------------- ROI / control
+def test_bet_profit_and_market_expected_roi_by_hand():
+    t = pd.DataFrame({"over": [1.0, 0.0], "p_mkt": [0.5, 0.5], "game_date": ["d1", "d2"], "stat": "a",
+                      "best_over_odds": [110.0, 110.0], "best_under_odds": [-130.0, -130.0],
+                      "med_over_odds": [-110.0, -110.0], "med_under_odds": [-110.0, -110.0]})
+    b = R._bets(t, np.array([0.60, 0.60]), "best")
+    assert list(b["profit"]) == [pytest.approx(1.1), -1.0]       # over at +110: win 1.10, lose 1
+    assert b["mkt_ev"].iloc[0] == pytest.approx(0.5 * 2.1 - 1.0)  # the market's own value of that bet
+    assert b["edge"].iloc[0] == pytest.approx(0.60 - 100 / 210)
+    rows = R.roi_buckets(t, np.array([0.60, 0.60]), "best", control=t["p_mkt"].to_numpy(), n_boot=20)
+    assert sum(r["n"] for r in rows) == 2 and rows[-1]["n"] == 2   # edge 12.4% -> the 8%+ bucket
+    assert rows[-1]["excess"] == pytest.approx((1.1 - 1.0) / 2 - (0.5 * 2.1 - 1.0))
+
+
+def test_line_shopping_control_has_no_excess_when_the_market_is_exact():
+    """A no-model rule that only shops for the best price earns the market-expected ROI: its EXCESS is ~0 by construction."""
+    t = R.prepare(synth_table(signal=0.0, seed=21, dates_per_season=30, per_date=120))
+    rows = R.roi_threshold(t, t["p_mkt"].to_numpy(), "best", 0.0, n_boot=80)
+    assert rows["n"] > 1000
+    lo, hi = rows["excess_ci"]
+    assert lo < 0 < hi
+
+
+# --------------------------------------------------------------------------------------------------------- features
+def test_make_features_is_finite_with_no_history_and_no_open_quote():
+    t = R.prepare(synth_table(seasons=(2021,), dates_per_season=3, per_date=20))
+    x = R.make_features(t)
+    assert list(x.columns) == R.FEATURES
+    assert np.isfinite(x.to_numpy()).all()
+    assert (x["has_open"] == 0).all() and (x["line_move_z"] == 0).all()
+
+
+# -------------------------------------------------------------------------------------------------------- market extras
+def _long_row(ev, pid, line, side, book_id, book, odds, kind="book", is_open=False, upd="2024-01-02 20:00:00"):
+    return {"date": "2024-01-02", "sport": "NBA", "market": "points", "market_id": 1, "event_id": ev, "scheduled": "2024-01-03 00:00:00",
+            "away": "AAA", "home": "BBB", "player_id": pid, "player": "P One", "team": "AAA", "line": line, "side": side, "book_id": book_id,
+            "book": book, "book_kind": kind, "odds": odds, "is_open": is_open, "updated": upd}
+
+
+def test_market_extras_median_open_and_sharp():
+    rows = []
+    for bid, name, o, u in ((10, "FanDuel", -110, -110), (12, "DraftKings", -115, -105), (13, "Caesars", -105, -115), (60, "Novig", -120, 100)):
+        rows += [_long_row(1, 7, 24.5, "over", bid, name, o), _long_row(1, 7, 24.5, "under", bid, name, u)]
+    rows += [_long_row(1, 7, 23.5, "over", 10, "FanDuel", -110, kind="open", is_open=True),
+             _long_row(1, 7, 23.5, "under", 10, "FanDuel", -110, kind="open", is_open=True)]
+    rows += [_long_row(1, 7, 24.5, "over", 36, "Underdog", -120, kind="dfs"), _long_row(1, 7, 24.5, "under", 36, "Underdog", -120, kind="dfs")]
+    long_df = pd.DataFrame(rows)
+    from mlb_core.odds import bettingpros_loader as L
+    cons = L.consensus_from_long(long_df, min_books=3, stat_map={"points": "pts"}, sport="NBA")
+    assert len(cons) == 1 and cons["n_books"].iloc[0] == 4
+    ex = R.market_extras(long_df, cons)
+    assert len(ex) == 1
+    r = ex.iloc[0]
+    assert r["open_line"] == 23.5 and r["open_p"] == pytest.approx(0.5)
+    assert r["p_novig"] == pytest.approx((120 / 220) / (120 / 220 + 0.5), abs=1e-9)        # Novig -120 / +100, proportional de-vig
+    assert r["med_over_odds"] < 0 and r["med_under_odds"] < 0       # the median of -110 / -115 / -105 / -120 is a minus price
+    assert bool(ex["p_prophetx"].isna().iloc[0])
+
+
+# ----------------------------------------------------------------------------------------------- sport table builders
+def test_nba_master_games_filters_like_the_engine():
+    from nba.props import residual as NR
+    m = pd.DataFrame({"season_type": ["Regular Season", "Preseason", "Regular Season", "Regular Season"],
+                      "played": [True, True, False, True], "minutes": ["30:00", "20:00", "0:00", "0:00"], "player_id": list("abcd"),
+                      "date": ["2024-01-01"] * 4, "season_year": 2023, "points": [10, 5, 0, 0], "rebounds": [3, 1, 0, 0],
+                      "assists": [2, 1, 0, 0], "three_points_made": [1, 0, 0, 0]})
+    g = NR.master_games(m)
+    assert list(g["pid"]) == ["a"] and g["pra"].iloc[0] == 15 and g["threes"].iloc[0] == 1 and g["minutes"].iloc[0] == pytest.approx(30.0)
+
+
+def test_study_does_not_touch_the_holdout_without_the_flag():
+    t = synth_table(signal=0.3, seed=31, dates_per_season=25, per_date=60)
+    res, preds = R.study(t, holdout=2024, report_holdout=False, nthread=1, n_boot=20)
+    assert res["report_holdout"] is False and 2024 not in res["per_season"]
+    assert preds.index.isin(R.prepare(t)[R.prepare(t)["season"] == 2024].index).sum() == 0
+    res2, _ = R.study(t, holdout=2024, report_holdout=True, nthread=1, n_boot=20)
+    assert 2024 in res2["per_season"] and "verdict" in res2
+    md = R.render_study("TEST", res2)
+    assert "HELD OUT" in md and "EXCESS" in md
```


## PR #186: feat(nba): correlated joint game simulator (offline, unvalidated; verdict: leave off)

- URL: https://github.com/lmaynor/mlb-betting/pull/186 | State: OPEN, unmerged | Branch: `feat/nba-joint-game-simulator` @ c28cc8c85 -> main @ 6d325a67b

### PR body

## What
`nba/sim/`: one coherent simulated NBA game per draw (default 10,000, seeded, vectorised numpy). Possession factor + total + margin -> team points; team threes / assists / rebounds as fitted functions of team points and pace; minutes with garbage time and copula-correlated leftovers; each team pie split multinomially among the modeled players and a rest-of-roster bucket (player points + rest = team total exactly, points = 3 x threes + a share of the rest); pra / pr / pa / ra are sums of the SAME draws. API: `simulate_game(...) -> JointDraws` with `p_over`, `joint(prop_a, prop_b)`, `joint_all`, `corr`; CLI `python -m nba.sim.joint_sim`. Inputs are the serving engine's own marginals (adapter calls `_nba_component` / `_nba_projection`). Two modes: `structural` (mechanism's shape) and `anchored` (ranks mapped onto the analytic quantiles).

**Not wired into the board, SGP proxy builder, alerts or Discord. Every output is UNVALIDATED. Accuracy only: no price, prop line or spread is used.**

## Evidence (held-out 2024-25 + 2025-26, 2,639 games; constants fitted on season_year <= 2023, player block tuned on 388 games of 2023-24)
- Consistency: structural single-leg P(over) matches the analytic marginal for rebounds / assists / threes (mean abs gap 0.006, ~1 MC SE) but NOT for points (bias -0.025; the simulation's skewed shape is the better-calibrated one). Anchored is exact on every leg.
- Correlations vs box scores: same-player / opposing / player-vs-margin within ~0.03; RMS gap 0.039 over 19 pair types (0.194 if independent). Misses: teammate points-points too negative (-0.046 vs -0.004), teammate points-assists too low (+0.004 vs +0.049), player points vs game total too low (0.146 vs 0.207).
- Combos: structural beats today's coherent-from-marginals Normals on log score (+0.004..+0.006, z 8..25 in each season) but almost all of that is the points marginal's shape; anchored (dependence only) gains +0.0002..+0.0009 on pra / pr, ~0 on pa, +0.0043 on ra.
- Verdict: leave off. If used, `anchored` for SGP pair probabilities with the UNVALIDATED label.

Full tables, decomposition and what was NOT verified (no prices, oracle absences, no spreads, game-engine inputs not wired, engine team-total input overshoots by 5.95 pts/game): `docs/analysis/nba_joint_simulator_2026-11-05.md`. CONTEXT.md section 19 entry added.

## Tests
`tests/test_nba_joint_sim.py` (23, offline): determinism, exact sum / combo identities, marginal consistency, anchored equals analytic, garbage-time minutes, joint API, CLI, fitter on a synthetic master, evaluation helpers. Existing `test_nba_props_hierarchical.py` / `test_nba_game_model.py` still pass.

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- c28cc8c test(nba): evaluation-helper tests for the joint simulator (pooled Pearson, ECE, cluster SE)
- a55ffd5 docs(nba): joint simulator held-out evidence (consistency, correlations, calibration, pair events) + CONTEXT entry
- d6758a6 test+eval(nba): walk-forward / correlation / pair-event harness for the joint simulator and its offline tests
- 7bf7f54 feat(nba): correlated joint game simulator (offline, unvalidated): script, minutes, pies, shared draws for props and combos

### Diffstat

```
CONTEXT.md                                         |  16 +
 .../nba_joint_simulator/heldout_2024_25_pooled.md  |  87 +++
 .../nba_joint_simulator/heldout_2024_season.md     |  87 +++
 .../nba_joint_simulator/heldout_2025_season.md     |  87 +++
 docs/analysis/nba_joint_simulator_2026-11-05.md    | 204 ++++++
 nba/sim/__init__.py                                |   1 +
 nba/sim/adapter.py                                 |  46 ++
 nba/sim/evaluate.py                                | 601 +++++++++++++++++
 nba/sim/fit.py                                     | 240 +++++++
 nba/sim/joint_sim.py                               | 526 +++++++++++++++
 nba/sim/params.json                                | 749 +++++++++++++++++++++
 tests/test_nba_joint_sim.py                        | 298 ++++++++
 12 files changed, 2942 insertions(+)
```

### Diff (1-line context)

#### CONTEXT.md (+16/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 3b457df..73c1d6f 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4138,2 +4138,18 @@ separate, later effort. Full detail lives in `nba/README.md`; plan + decisions i
 
+- **Joint game simulator (2026-11-05, branch `feat/nba-joint-game-simulator`, OFFLINE, UNVALIDATED, not wired into serving / alerts / Discord / the SGP proxy builder):**
+  `nba/sim/` draws ONE coherent game n times (default 10,000, seeded, vectorised): possession factor + total + margin -> team points; team threes / assists / rebounds as
+  fitted functions of team points and pace; minutes with garbage time (a starter plays ~0.84 of his usual minutes at |margin| >= 25) and copula-correlated leftovers; each pie split
+  multinomially among the modeled players plus a rest-of-roster bucket, so player points + rest = team total EXACTLY, points = 3 x threes + a share of the rest, and pra / pr / pa / ra are
+  sums of the SAME draws (`joint_sim.simulate_game` -> `JointDraws.p_over / joint / joint_all / corr`, CLI `python -m nba.sim.joint_sim --game spec.json ...`). Inputs are the serving engine's own
+  marginals (`nba/sim/adapter.py` calls `_nba_component` / `_nba_projection`); per-player weights and noise are solved so mean and sd match them. `marginals="structural"` keeps the mechanism's
+  shape, `"anchored"` maps ranks onto the analytic quantiles (single-leg P(over) equals the board's, the exact sum constraint is lost). Structural constants (`nba/sim/fit.py`, `nba/sim/params.json`)
+  are fitted on season_year <= 2023; the `player` block was tuned on 388 games of 2023-24. **Held-out 2024-25 + 2025-26 (2,639 games, accuracy only, oracle absences, no spreads, no prices):**
+  structural single-leg P(over) is consistent for rebounds / assists / threes (mean abs gap 0.006, ~1 MC SE) but NOT for points (bias -0.025; the simulation's skewed shape is the better-calibrated one,
+  ECE 0.047 -> 0.005 at the L10 proxy line); anchored is exact for every leg. Correlations vs the box scores: same-player / opposing / player-vs-margin within ~0.03, RMS gap 0.039 over 19 pair types
+  (0.194 if independent); known misses: teammate points-points too negative (-0.046 vs -0.004), teammate points-assists too low (+0.004 vs +0.049), player points vs game total too low (0.146 vs 0.207).
+  Combos: structural beats today's coherent-from-marginals Normals on log score (+0.004..+0.006, z 8..25 in each season) but ~all of it is the points marginal's shape; anchored (dependence only) gains
+  +0.0002..+0.0009 on pra / pr, ~0 on pa, +0.0043 on ra. Verdict: LEAVE OFF; if used, `anchored` for SGP pairs with the UNVALIDATED label. The replay's team-total input overshoots reality by
+  5.95 points a game (the engine's oracle-absence boost), so player-vs-game-total pair events are not a clean test. Details, tables, what was not verified:
+  `docs/analysis/nba_joint_simulator_2026-11-05.md` (+ `docs/analysis/nba_joint_simulator/`); tests `tests/test_nba_joint_sim.py`.
+
 When NBA gains odds + a model it graduates to the full "adding a new system"
```

#### docs/analysis/nba_joint_simulator/heldout_2024_25_pooled.md (+87/-0)

```diff
diff --git a/docs/analysis/nba_joint_simulator/heldout_2024_25_pooled.md b/docs/analysis/nba_joint_simulator/heldout_2024_25_pooled.md
new file mode 100644
index 0000000..0e60429
--- /dev/null
+++ b/docs/analysis/nba_joint_simulator/heldout_2024_25_pooled.md
@@ -0,0 +1,87 @@
+Games simulated: 2639 of 2643; draws per game: 4000; seasons [2024, 2025]; eligible player-games (last-10 minutes >= 20): 34429.
+
+Game-level input check (actual minus the simulator's input mean): total residual mean -5.95, sd 31.59 (input sd 18.88); margin residual mean -0.31, sd 14.47 (input sd 13.84).
+
+### 1. Consistency: simulated vs analytic P(over)
+
+Gap = simulated minus analytic P(over) over every (player, stat, line) row (proxy L10 line + model-centred lines at z = -1, 0, +1). `3 SE` = share of rows whose |gap| exceeds three Monte-Carlo standard errors.
+
+| stat | rows | MC SE | structural bias | structural mean abs gap | structural p95 abs gap | structural > 3 SE | anchored mean abs gap | anchored > 3 SE |
+|---|---|---|---|---|---|---|---|---|
+| points | 137716 | 0.0068 | -0.0253 | 0.0356 | 0.0698 | 0.7113 | 0.0001 | 0.0000 |
+| rebounds | 137716 | 0.0067 | -0.0014 | 0.0066 | 0.0193 | 0.0605 | 0.0001 | 0.0000 |
+| assists | 137716 | 0.0067 | -0.0009 | 0.0065 | 0.0174 | 0.0334 | 0.0001 | 0.0000 |
+| threes | 137716 | 0.0061 | -0.0011 | 0.0060 | 0.0173 | 0.0284 | 0.0001 | 0.0000 |
+| pra | 137716 | 0.0068 | -0.0206 | 0.0293 | 0.0570 | 0.6732 | 0.0085 | 0.0597 |
+| pr | 137716 | 0.0068 | -0.0221 | 0.0315 | 0.0610 | 0.6930 | 0.0066 | 0.0252 |
+| pa | 137716 | 0.0068 | -0.0232 | 0.0323 | 0.0638 | 0.6836 | 0.0050 | 0.0140 |
+| ra | 137716 | 0.0068 | -0.0203 | 0.0262 | 0.0531 | 0.5984 | 0.0254 | 0.5922 |
+
+### 2. Simulated vs empirical within-game correlation
+
+Pooled Pearson correlation of residuals (actual minus the engine's mean, scaled by the engine's sd; clipped at +/-6) over every pair of the type, rotation players (last-10 minutes >= 12). Empirical: box scores; simulated: the structural draws. SE = game bootstrap.
+
+| pair type | pairs | empirical | +/- SE | simulated | gap |
+|---|---|---|---|---|---|
+| teammates points-points | 192819 | -0.004 | +0.002 | -0.046 | -0.042 |
+| teammates rebounds-rebounds | 192819 | -0.000 | +0.003 | -0.020 | -0.019 |
+| teammates assists-assists | 192819 | +0.001 | +0.002 | -0.010 | -0.011 |
+| teammates threes-threes | 192819 | -0.008 | +0.002 | +0.001 | +0.009 |
+| teammates points-assists (A pts, B ast) | 385638 | +0.049 | +0.002 | +0.004 | -0.045 |
+| teammates points-rebounds (A pts, B reb) | 385638 | +0.011 | +0.002 | -0.032 | -0.043 |
+| teammates rebounds-assists (A reb, B ast) | 385638 | +0.004 | +0.002 | -0.023 | -0.027 |
+| opponents points-points | 211642 | +0.017 | +0.002 | +0.010 | -0.007 |
+| opponents rebounds-rebounds | 211642 | +0.016 | +0.002 | +0.002 | -0.014 |
+| opponents assists-assists | 211642 | +0.005 | +0.002 | +0.007 | +0.002 |
+| opponents points-assists (A pts, B ast) | 423284 | +0.009 | +0.002 | +0.008 | -0.001 |
+| same player points-assists | 47222 | +0.226 | +0.005 | +0.253 | +0.027 |
+| same player points-rebounds | 47222 | +0.337 | +0.005 | +0.323 | -0.014 |
+| same player rebounds-assists | 47222 | +0.248 | +0.005 | +0.225 | -0.023 |
+| same player points-threes | 47222 | +0.640 | +0.003 | +0.683 | +0.043 |
+| player points vs game total | 47222 | +0.207 | +0.004 | +0.146 | -0.062 |
+| player rebounds vs game total | 47222 | +0.068 | +0.005 | -0.045 | -0.113 |
+| player assists vs game total | 47222 | +0.160 | +0.004 | +0.120 | -0.040 |
+| player points vs own team margin | 47222 | +0.079 | +0.004 | +0.108 | +0.030 |
+
+RMS gap over the 19 rows: 0.039.
+
+### 3. Walk-forward calibration (log score, Brier, ECE)
+
+Log score is mean negative log-likelihood of `over` at the stated line (lower = better). `d` = analytic minus simulated (positive = the simulation is better); z uses a game-clustered SE. `analytic` = what the board computes today (components: the engine's marginal; pra / pr / pa / ra: Normal with moment-matched variance from the shrunk within-player correlation).
+
+| stat | lines | rows | LL analytic | LL structural | d LL | z | LL anchored | d LL | z | ECE an. | ECE str. | ECE anch. |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| points | proxy L10 line | 34429 | 0.6796 | 0.6749 | +0.0047 | +8.9571 | 0.6796 | -0.0000 | -0.2281 | 0.0471 | 0.0053 | 0.0471 |
+| points | model-centred lines | 103287 | 0.5190 | 0.5119 | +0.0071 | +25.3326 | 0.5190 | +0.0000 | +0.9581 | 0.0258 | 0.0113 | 0.0258 |
+| rebounds | proxy L10 line | 34429 | 0.6675 | 0.6677 | -0.0002 | -2.4401 | 0.6675 | -0.0000 | -0.2834 | 0.0116 | 0.0108 | 0.0115 |
+| rebounds | model-centred lines | 103287 | 0.4959 | 0.4960 | -0.0000 | -0.4613 | 0.4959 | +0.0000 | +1.6826 | 0.0154 | 0.0183 | 0.0152 |
+| assists | proxy L10 line | 34429 | 0.6621 | 0.6624 | -0.0004 | -3.6980 | 0.6621 | +0.0000 | +0.1294 | 0.0062 | 0.0060 | 0.0062 |
+| assists | model-centred lines | 103287 | 0.5099 | 0.5100 | -0.0000 | -0.3863 | 0.5099 | -0.0000 | -0.3612 | 0.0120 | 0.0117 | 0.0119 |
+| threes | proxy L10 line | 34429 | 0.6088 | 0.6088 | +0.0000 | +0.4069 | 0.6088 | +0.0000 | +1.4923 | 0.0130 | 0.0119 | 0.0130 |
+| threes | model-centred lines | 103287 | 0.4574 | 0.4574 | +0.0000 | +0.5497 | 0.4574 | +0.0000 | +1.5063 | 0.0088 | 0.0079 | 0.0088 |
+| pra | proxy L10 line | 34429 | 0.6771 | 0.6732 | +0.0040 | +8.6642 | 0.6762 | +0.0009 | +7.1656 | 0.0442 | 0.0065 | 0.0362 |
+| pra | model-centred lines | 103287 | 0.5152 | 0.5103 | +0.0050 | +21.3667 | 0.5151 | +0.0002 | +2.1992 | 0.0271 | 0.0136 | 0.0245 |
+| pr | proxy L10 line | 34429 | 0.6792 | 0.6745 | +0.0047 | +9.8802 | 0.6785 | +0.0007 | +7.2204 | 0.0480 | 0.0084 | 0.0423 |
+| pr | model-centred lines | 103287 | 0.5151 | 0.5093 | +0.0057 | +23.4797 | 0.5148 | +0.0003 | +5.1857 | 0.0272 | 0.0131 | 0.0250 |
+| pa | proxy L10 line | 34429 | 0.6781 | 0.6740 | +0.0040 | +7.7835 | 0.6778 | +0.0003 | +4.3192 | 0.0436 | 0.0052 | 0.0406 |
+| pa | model-centred lines | 103287 | 0.5177 | 0.5120 | +0.0057 | +21.8642 | 0.5178 | -0.0001 | -1.5490 | 0.0248 | 0.0112 | 0.0236 |
+| ra | proxy L10 line | 34429 | 0.6761 | 0.6719 | +0.0043 | +9.8596 | 0.6718 | +0.0043 | +10.1613 | 0.0486 | 0.0106 | 0.0109 |
+| ra | model-centred lines | 103287 | 0.5049 | 0.5026 | +0.0023 | +12.4600 | 0.5028 | +0.0021 | +12.2785 | 0.0287 | 0.0148 | 0.0131 |
+
+### 4. SGP-style pair events (accuracy of P(A and B), no prices)
+
+Each pair is two over-legs at model-centred lines (floor(mu) + 0.5), eligible players only. `d LL` = independence (product of the analytic marginals) minus the simulated joint, per pair (positive = the simulated joint is better); `dependence only` compares the structural joint with the product of the structural simulation's OWN marginals, so the marginal shape cancels and only the dependence is scored; lift columns are sum(joint) / sum(product of that column's own marginals) for the simulations and realised / analytic product for the box scores.
+
+| pair type | pairs | hit rate | p indep (analytic) | p structural | p anchored | d LL structural | z | d LL anchored | z | dependence only: d LL structural vs its own marginals | z | lift realised | lift structural | lift anchored |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| opponents points-points | 112566 | 0.201 | 0.250 | 0.204 | 0.252 | +0.0067 | +10.06 | -0.0005 | -14.42 | +0.0000 | +0.57 | 0.804 | 1.011 | 1.008 |
+| player assists over x game total over | 34429 | 0.186 | 0.223 | 0.244 | 0.244 | -0.0044 | -7.51 | -0.0042 | -7.15 | -0.0042 | -7.11 | 0.833 | 1.094 | 1.093 |
+| player points over x game total over | 34429 | 0.197 | 0.250 | 0.251 | 0.276 | +0.0021 | +16.52 | -0.0067 | -9.44 | -0.0036 | -4.64 | 0.788 | 1.117 | 1.104 |
+| player rebounds over x game total over | 34429 | 0.166 | 0.225 | 0.217 | 0.218 | +0.0016 | +7.22 | +0.0017 | +8.58 | +0.0017 | +8.47 | 0.741 | 0.968 | 0.968 |
+| same player points-assists | 34429 | 0.224 | 0.223 | 0.235 | 0.258 | -0.0002 | -0.82 | -0.0028 | -5.65 | +0.0018 | +3.36 | 1.004 | 1.175 | 1.157 |
+| same player points-rebounds | 34429 | 0.239 | 0.224 | 0.244 | 0.268 | +0.0003 | +1.08 | -0.0015 | -2.61 | +0.0043 | +7.18 | 1.066 | 1.215 | 1.193 |
+| same player rebounds-assists | 34429 | 0.226 | 0.200 | 0.230 | 0.231 | +0.0020 | +4.23 | +0.0022 | +4.63 | +0.0024 | +4.98 | 1.129 | 1.155 | 1.153 |
+| teammates points-assists (A pts, B ast) | 200204 | 0.199 | 0.223 | 0.202 | 0.224 | +0.0017 | +6.17 | -0.0001 | -3.69 | +0.0001 | +2.07 | 0.893 | 1.009 | 1.008 |
+| teammates points-points | 100102 | 0.188 | 0.250 | 0.189 | 0.239 | +0.0112 | +13.01 | +0.0038 | +20.01 | +0.0008 | +3.69 | 0.750 | 0.940 | 0.954 |
+| teammates rebounds-rebounds | 100102 | 0.188 | 0.201 | 0.198 | 0.199 | +0.0007 | +6.74 | +0.0008 | +8.61 | +0.0008 | +8.96 | 0.936 | 0.989 | 0.989 |
+
```

#### docs/analysis/nba_joint_simulator/heldout_2024_season.md (+87/-0)

```diff
diff --git a/docs/analysis/nba_joint_simulator/heldout_2024_season.md b/docs/analysis/nba_joint_simulator/heldout_2024_season.md
new file mode 100644
index 0000000..0c602d5
--- /dev/null
+++ b/docs/analysis/nba_joint_simulator/heldout_2024_season.md
@@ -0,0 +1,87 @@
+Games simulated: 1317 of 1321; draws per game: 4000; seasons [2024]; eligible player-games (last-10 minutes >= 20): 17015.
+
+Game-level input check (actual minus the simulator's input mean): total residual mean -5.92, sd 30.69 (input sd 18.88); margin residual mean -0.27, sd 14.29 (input sd 13.84).
+
+### 1. Consistency: simulated vs analytic P(over)
+
+Gap = simulated minus analytic P(over) over every (player, stat, line) row (proxy L10 line + model-centred lines at z = -1, 0, +1). `3 SE` = share of rows whose |gap| exceeds three Monte-Carlo standard errors.
+
+| stat | rows | MC SE | structural bias | structural mean abs gap | structural p95 abs gap | structural > 3 SE | anchored mean abs gap | anchored > 3 SE |
+|---|---|---|---|---|---|---|---|---|
+| points | 68060 | 0.0068 | -0.0251 | 0.0357 | 0.0698 | 0.7172 | 0.0001 | 0.0000 |
+| rebounds | 68060 | 0.0067 | -0.0014 | 0.0067 | 0.0199 | 0.0640 | 0.0001 | 0.0000 |
+| assists | 68060 | 0.0067 | -0.0011 | 0.0066 | 0.0178 | 0.0359 | 0.0001 | 0.0000 |
+| threes | 68060 | 0.0061 | -0.0011 | 0.0061 | 0.0175 | 0.0292 | 0.0001 | 0.0000 |
+| pra | 68060 | 0.0068 | -0.0205 | 0.0294 | 0.0571 | 0.6763 | 0.0083 | 0.0529 |
+| pr | 68060 | 0.0068 | -0.0220 | 0.0316 | 0.0612 | 0.7008 | 0.0065 | 0.0234 |
+| pa | 68060 | 0.0068 | -0.0231 | 0.0324 | 0.0640 | 0.6892 | 0.0049 | 0.0121 |
+| ra | 68060 | 0.0068 | -0.0202 | 0.0259 | 0.0529 | 0.5926 | 0.0251 | 0.5869 |
+
+### 2. Simulated vs empirical within-game correlation
+
+Pooled Pearson correlation of residuals (actual minus the engine's mean, scaled by the engine's sd; clipped at +/-6) over every pair of the type, rotation players (last-10 minutes >= 12). Empirical: box scores; simulated: the structural draws. SE = game bootstrap.
+
+| pair type | pairs | empirical | +/- SE | simulated | gap |
+|---|---|---|---|---|---|
+| teammates points-points | 93729 | -0.003 | +0.003 | -0.045 | -0.042 |
+| teammates rebounds-rebounds | 93729 | +0.000 | +0.003 | -0.020 | -0.020 |
+| teammates assists-assists | 93729 | +0.004 | +0.004 | -0.010 | -0.015 |
+| teammates threes-threes | 93729 | -0.004 | +0.003 | +0.000 | +0.004 |
+| teammates points-assists (A pts, B ast) | 187458 | +0.052 | +0.003 | +0.005 | -0.047 |
+| teammates points-rebounds (A pts, B reb) | 187458 | +0.014 | +0.003 | -0.032 | -0.046 |
+| teammates rebounds-assists (A reb, B ast) | 187458 | +0.007 | +0.003 | -0.023 | -0.031 |
+| opponents points-points | 103039 | +0.016 | +0.003 | +0.010 | -0.005 |
+| opponents rebounds-rebounds | 103039 | +0.013 | +0.003 | +0.002 | -0.011 |
+| opponents assists-assists | 103039 | +0.004 | +0.003 | +0.007 | +0.003 |
+| opponents points-assists (A pts, B ast) | 206078 | +0.009 | +0.003 | +0.008 | -0.000 |
+| same player points-assists | 23276 | +0.219 | +0.008 | +0.250 | +0.032 |
+| same player points-rebounds | 23276 | +0.334 | +0.007 | +0.320 | -0.013 |
+| same player rebounds-assists | 23276 | +0.244 | +0.007 | +0.222 | -0.022 |
+| same player points-threes | 23276 | +0.637 | +0.005 | +0.682 | +0.045 |
+| player points vs game total | 23276 | +0.205 | +0.006 | +0.147 | -0.058 |
+| player rebounds vs game total | 23276 | +0.071 | +0.008 | -0.045 | -0.116 |
+| player assists vs game total | 23276 | +0.159 | +0.006 | +0.121 | -0.038 |
+| player points vs own team margin | 23276 | +0.084 | +0.006 | +0.109 | +0.025 |
+
+RMS gap over the 19 rows: 0.040.
+
+### 3. Walk-forward calibration (log score, Brier, ECE)
+
+Log score is mean negative log-likelihood of `over` at the stated line (lower = better). `d` = analytic minus simulated (positive = the simulation is better); z uses a game-clustered SE. `analytic` = what the board computes today (components: the engine's marginal; pra / pr / pa / ra: Normal with moment-matched variance from the shrunk within-player correlation).
+
+| stat | lines | rows | LL analytic | LL structural | d LL | z | LL anchored | d LL | z | ECE an. | ECE str. | ECE anch. |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| points | proxy L10 line | 17015 | 0.6780 | 0.6737 | +0.0042 | +5.6278 | 0.6780 | -0.0000 | -0.0840 | 0.0463 | 0.0086 | 0.0463 |
+| points | model-centred lines | 51045 | 0.5198 | 0.5127 | +0.0071 | +18.0629 | 0.5198 | +0.0000 | +0.7814 | 0.0259 | 0.0116 | 0.0259 |
+| rebounds | proxy L10 line | 17015 | 0.6679 | 0.6682 | -0.0003 | -2.1044 | 0.6679 | -0.0000 | -0.9233 | 0.0112 | 0.0103 | 0.0114 |
+| rebounds | model-centred lines | 51045 | 0.4995 | 0.4994 | +0.0001 | +0.5130 | 0.4995 | +0.0000 | +0.5332 | 0.0135 | 0.0163 | 0.0134 |
+| assists | proxy L10 line | 17015 | 0.6601 | 0.6603 | -0.0002 | -1.4464 | 0.6601 | +0.0000 | +0.4325 | 0.0072 | 0.0068 | 0.0070 |
+| assists | model-centred lines | 51045 | 0.5119 | 0.5118 | +0.0001 | +1.2518 | 0.5119 | -0.0000 | -0.4757 | 0.0145 | 0.0143 | 0.0145 |
+| threes | proxy L10 line | 17015 | 0.6092 | 0.6093 | -0.0001 | -0.7780 | 0.6092 | +0.0000 | +0.9416 | 0.0139 | 0.0111 | 0.0138 |
+| threes | model-centred lines | 51045 | 0.4620 | 0.4620 | -0.0000 | -0.0905 | 0.4620 | +0.0000 | +0.6589 | 0.0079 | 0.0079 | 0.0079 |
+| pra | proxy L10 line | 17015 | 0.6762 | 0.6719 | +0.0043 | +6.6327 | 0.6752 | +0.0010 | +6.0080 | 0.0459 | 0.0088 | 0.0382 |
+| pra | model-centred lines | 51045 | 0.5167 | 0.5113 | +0.0053 | +16.1138 | 0.5163 | +0.0004 | +3.4479 | 0.0289 | 0.0153 | 0.0263 |
+| pr | proxy L10 line | 17015 | 0.6787 | 0.6738 | +0.0048 | +7.1803 | 0.6778 | +0.0008 | +5.8883 | 0.0489 | 0.0087 | 0.0434 |
+| pr | model-centred lines | 51045 | 0.5169 | 0.5110 | +0.0059 | +16.8765 | 0.5165 | +0.0004 | +4.0757 | 0.0281 | 0.0148 | 0.0260 |
+| pa | proxy L10 line | 17015 | 0.6767 | 0.6726 | +0.0042 | +5.6805 | 0.6764 | +0.0003 | +3.2661 | 0.0450 | 0.0070 | 0.0426 |
+| pa | model-centred lines | 51045 | 0.5178 | 0.5119 | +0.0060 | +16.0246 | 0.5179 | -0.0000 | -0.3115 | 0.0273 | 0.0134 | 0.0263 |
+| ra | proxy L10 line | 17015 | 0.6775 | 0.6730 | +0.0045 | +7.3483 | 0.6730 | +0.0045 | +7.5254 | 0.0496 | 0.0110 | 0.0114 |
+| ra | model-centred lines | 51045 | 0.5050 | 0.5027 | +0.0023 | +8.7820 | 0.5029 | +0.0021 | +8.8353 | 0.0284 | 0.0146 | 0.0145 |
+
+### 4. SGP-style pair events (accuracy of P(A and B), no prices)
+
+Each pair is two over-legs at model-centred lines (floor(mu) + 0.5), eligible players only. `d LL` = independence (product of the analytic marginals) minus the simulated joint, per pair (positive = the simulated joint is better); `dependence only` compares the structural joint with the product of the structural simulation's OWN marginals, so the marginal shape cancels and only the dependence is scored; lift columns are sum(joint) / sum(product of that column's own marginals) for the simulations and realised / analytic product for the box scores.
+
+| pair type | pairs | hit rate | p indep (analytic) | p structural | p anchored | d LL structural | z | d LL anchored | z | dependence only: d LL structural vs its own marginals | z | lift realised | lift structural | lift anchored |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| opponents points-points | 55022 | 0.200 | 0.250 | 0.204 | 0.252 | +0.0067 | +7.15 | -0.0005 | -10.37 | -0.0000 | -0.24 | 0.801 | 1.011 | 1.009 |
+| player assists over x game total over | 17015 | 0.183 | 0.223 | 0.244 | 0.244 | -0.0048 | -5.84 | -0.0046 | -5.59 | -0.0046 | -5.56 | 0.819 | 1.094 | 1.094 |
+| player points over x game total over | 17015 | 0.195 | 0.250 | 0.251 | 0.277 | +0.0020 | +10.73 | -0.0070 | -6.87 | -0.0039 | -3.51 | 0.779 | 1.118 | 1.105 |
+| player rebounds over x game total over | 17015 | 0.165 | 0.225 | 0.217 | 0.218 | +0.0017 | +5.35 | +0.0017 | +6.17 | +0.0017 | +6.07 | 0.734 | 0.968 | 0.968 |
+| same player points-assists | 17015 | 0.219 | 0.223 | 0.234 | 0.257 | -0.0004 | -1.32 | -0.0035 | -5.11 | +0.0008 | +1.12 | 0.982 | 1.172 | 1.154 |
+| same player points-rebounds | 17015 | 0.238 | 0.225 | 0.244 | 0.267 | +0.0002 | +0.45 | -0.0017 | -2.24 | +0.0039 | +4.73 | 1.062 | 1.211 | 1.190 |
+| same player rebounds-assists | 17015 | 0.224 | 0.200 | 0.229 | 0.230 | +0.0017 | +2.82 | +0.0018 | +2.90 | +0.0020 | +3.19 | 1.118 | 1.150 | 1.148 |
+| teammates points-assists (A pts, B ast) | 97918 | 0.197 | 0.223 | 0.202 | 0.225 | +0.0019 | +4.92 | -0.0002 | -3.40 | +0.0001 | +1.21 | 0.884 | 1.010 | 1.009 |
+| teammates points-points | 48959 | 0.186 | 0.250 | 0.190 | 0.238 | +0.0116 | +9.50 | +0.0038 | +14.12 | +0.0009 | +2.78 | 0.744 | 0.940 | 0.953 |
+| teammates rebounds-rebounds | 48959 | 0.189 | 0.202 | 0.198 | 0.199 | +0.0009 | +5.53 | +0.0009 | +6.76 | +0.0009 | +6.96 | 0.939 | 0.989 | 0.989 |
+
```

#### docs/analysis/nba_joint_simulator/heldout_2025_season.md (+87/-0)

```diff
diff --git a/docs/analysis/nba_joint_simulator/heldout_2025_season.md b/docs/analysis/nba_joint_simulator/heldout_2025_season.md
new file mode 100644
index 0000000..aad9ed6
--- /dev/null
+++ b/docs/analysis/nba_joint_simulator/heldout_2025_season.md
@@ -0,0 +1,87 @@
+Games simulated: 1322 of 1322; draws per game: 4000; seasons [2025]; eligible player-games (last-10 minutes >= 20): 17414.
+
+Game-level input check (actual minus the simulator's input mean): total residual mean -5.97, sd 32.46 (input sd 18.88); margin residual mean -0.35, sd 14.65 (input sd 13.84).
+
+### 1. Consistency: simulated vs analytic P(over)
+
+Gap = simulated minus analytic P(over) over every (player, stat, line) row (proxy L10 line + model-centred lines at z = -1, 0, +1). `3 SE` = share of rows whose |gap| exceeds three Monte-Carlo standard errors.
+
+| stat | rows | MC SE | structural bias | structural mean abs gap | structural p95 abs gap | structural > 3 SE | anchored mean abs gap | anchored > 3 SE |
+|---|---|---|---|---|---|---|---|---|
+| points | 69656 | 0.0068 | -0.0254 | 0.0355 | 0.0698 | 0.7055 | 0.0001 | 0.0000 |
+| rebounds | 69656 | 0.0067 | -0.0013 | 0.0065 | 0.0187 | 0.0572 | 0.0001 | 0.0000 |
+| assists | 69656 | 0.0067 | -0.0008 | 0.0063 | 0.0169 | 0.0310 | 0.0001 | 0.0000 |
+| threes | 69656 | 0.0060 | -0.0010 | 0.0060 | 0.0171 | 0.0276 | 0.0001 | 0.0000 |
+| pra | 69656 | 0.0068 | -0.0207 | 0.0293 | 0.0569 | 0.6701 | 0.0087 | 0.0665 |
+| pr | 69656 | 0.0068 | -0.0222 | 0.0313 | 0.0608 | 0.6853 | 0.0067 | 0.0270 |
+| pa | 69656 | 0.0068 | -0.0233 | 0.0323 | 0.0637 | 0.6782 | 0.0051 | 0.0159 |
+| ra | 69656 | 0.0068 | -0.0204 | 0.0264 | 0.0533 | 0.6042 | 0.0258 | 0.5975 |
+
+### 2. Simulated vs empirical within-game correlation
+
+Pooled Pearson correlation of residuals (actual minus the engine's mean, scaled by the engine's sd; clipped at +/-6) over every pair of the type, rotation players (last-10 minutes >= 12). Empirical: box scores; simulated: the structural draws. SE = game bootstrap.
+
+| pair type | pairs | empirical | +/- SE | simulated | gap |
+|---|---|---|---|---|---|
+| teammates points-points | 99090 | -0.005 | +0.003 | -0.046 | -0.041 |
+| teammates rebounds-rebounds | 99090 | -0.001 | +0.004 | -0.019 | -0.019 |
+| teammates assists-assists | 99090 | -0.002 | +0.003 | -0.010 | -0.008 |
+| teammates threes-threes | 99090 | -0.011 | +0.003 | +0.001 | +0.013 |
+| teammates points-assists (A pts, B ast) | 198180 | +0.047 | +0.003 | +0.004 | -0.043 |
+| teammates points-rebounds (A pts, B reb) | 198180 | +0.008 | +0.003 | -0.032 | -0.040 |
+| teammates rebounds-assists (A reb, B ast) | 198180 | +0.001 | +0.003 | -0.023 | -0.024 |
+| opponents points-points | 108603 | +0.019 | +0.003 | +0.010 | -0.009 |
+| opponents rebounds-rebounds | 108603 | +0.019 | +0.004 | +0.002 | -0.017 |
+| opponents assists-assists | 108603 | +0.006 | +0.003 | +0.007 | +0.001 |
+| opponents points-assists (A pts, B ast) | 217206 | +0.010 | +0.002 | +0.008 | -0.002 |
+| same player points-assists | 23946 | +0.233 | +0.007 | +0.255 | +0.022 |
+| same player points-rebounds | 23946 | +0.341 | +0.006 | +0.325 | -0.016 |
+| same player rebounds-assists | 23946 | +0.251 | +0.007 | +0.229 | -0.023 |
+| same player points-threes | 23946 | +0.643 | +0.005 | +0.684 | +0.041 |
+| player points vs game total | 23946 | +0.210 | +0.006 | +0.145 | -0.065 |
+| player rebounds vs game total | 23946 | +0.065 | +0.008 | -0.045 | -0.110 |
+| player assists vs game total | 23946 | +0.161 | +0.006 | +0.119 | -0.042 |
+| player points vs own team margin | 23946 | +0.074 | +0.006 | +0.108 | +0.034 |
+
+RMS gap over the 19 rows: 0.039.
+
+### 3. Walk-forward calibration (log score, Brier, ECE)
+
+Log score is mean negative log-likelihood of `over` at the stated line (lower = better). `d` = analytic minus simulated (positive = the simulation is better); z uses a game-clustered SE. `analytic` = what the board computes today (components: the engine's marginal; pra / pr / pa / ra: Normal with moment-matched variance from the shrunk within-player correlation).
+
+| stat | lines | rows | LL analytic | LL structural | d LL | z | LL anchored | d LL | z | ECE an. | ECE str. | ECE anch. |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| points | proxy L10 line | 17414 | 0.6813 | 0.6760 | +0.0052 | +7.0289 | 0.6813 | -0.0000 | -0.2384 | 0.0479 | 0.0033 | 0.0479 |
+| points | model-centred lines | 52242 | 0.5182 | 0.5112 | +0.0071 | +17.7639 | 0.5182 | +0.0000 | +0.5708 | 0.0258 | 0.0112 | 0.0258 |
+| rebounds | proxy L10 line | 17414 | 0.6670 | 0.6671 | -0.0002 | -1.3398 | 0.6670 | +0.0000 | +0.5116 | 0.0122 | 0.0115 | 0.0119 |
+| rebounds | model-centred lines | 52242 | 0.4925 | 0.4926 | -0.0001 | -1.2214 | 0.4925 | +0.0000 | +1.8593 | 0.0178 | 0.0203 | 0.0176 |
+| assists | proxy L10 line | 17414 | 0.6640 | 0.6645 | -0.0005 | -3.8400 | 0.6640 | -0.0000 | -0.2540 | 0.0066 | 0.0068 | 0.0065 |
+| assists | model-centred lines | 52242 | 0.5080 | 0.5082 | -0.0002 | -1.9529 | 0.5080 | -0.0000 | -0.0314 | 0.0097 | 0.0096 | 0.0095 |
+| threes | proxy L10 line | 17414 | 0.6085 | 0.6083 | +0.0002 | +1.3410 | 0.6085 | +0.0000 | +1.1682 | 0.0142 | 0.0127 | 0.0142 |
+| threes | model-centred lines | 52242 | 0.4530 | 0.4529 | +0.0001 | +0.8523 | 0.4530 | +0.0000 | +1.4779 | 0.0103 | 0.0093 | 0.0103 |
+| pra | proxy L10 line | 17414 | 0.6780 | 0.6744 | +0.0036 | +5.6254 | 0.6772 | +0.0008 | +4.1985 | 0.0425 | 0.0110 | 0.0342 |
+| pra | model-centred lines | 52242 | 0.5138 | 0.5092 | +0.0046 | +14.1269 | 0.5139 | -0.0000 | -0.2081 | 0.0254 | 0.0124 | 0.0227 |
+| pr | proxy L10 line | 17414 | 0.6798 | 0.6752 | +0.0046 | +6.7959 | 0.6791 | +0.0006 | +4.3670 | 0.0473 | 0.0102 | 0.0414 |
+| pr | model-centred lines | 52242 | 0.5133 | 0.5077 | +0.0056 | +16.3261 | 0.5130 | +0.0003 | +3.2621 | 0.0262 | 0.0116 | 0.0240 |
+| pa | proxy L10 line | 17414 | 0.6793 | 0.6755 | +0.0039 | +5.3268 | 0.6791 | +0.0003 | +2.8565 | 0.0421 | 0.0074 | 0.0388 |
+| pa | model-centred lines | 52242 | 0.5176 | 0.5121 | +0.0055 | +14.9099 | 0.5178 | -0.0001 | -1.8143 | 0.0223 | 0.0107 | 0.0211 |
+| ra | proxy L10 line | 17414 | 0.6749 | 0.6708 | +0.0040 | +6.6058 | 0.6707 | +0.0041 | +6.8588 | 0.0477 | 0.0105 | 0.0106 |
+| ra | model-centred lines | 52242 | 0.5049 | 0.5026 | +0.0023 | +8.8366 | 0.5028 | +0.0021 | +8.5430 | 0.0292 | 0.0153 | 0.0125 |
+
+### 4. SGP-style pair events (accuracy of P(A and B), no prices)
+
+Each pair is two over-legs at model-centred lines (floor(mu) + 0.5), eligible players only. `d LL` = independence (product of the analytic marginals) minus the simulated joint, per pair (positive = the simulated joint is better); `dependence only` compares the structural joint with the product of the structural simulation's OWN marginals, so the marginal shape cancels and only the dependence is scored; lift columns are sum(joint) / sum(product of that column's own marginals) for the simulations and realised / analytic product for the box scores.
+
+| pair type | pairs | hit rate | p indep (analytic) | p structural | p anchored | d LL structural | z | d LL anchored | z | dependence only: d LL structural vs its own marginals | z | lift realised | lift structural | lift anchored |
+|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
+| opponents points-points | 57544 | 0.202 | 0.250 | 0.203 | 0.252 | +0.0066 | +7.07 | -0.0005 | -10.02 | +0.0001 | +1.01 | 0.807 | 1.010 | 1.008 |
+| player assists over x game total over | 17414 | 0.189 | 0.223 | 0.244 | 0.244 | -0.0040 | -4.80 | -0.0037 | -4.53 | -0.0038 | -4.51 | 0.846 | 1.093 | 1.093 |
+| player points over x game total over | 17414 | 0.200 | 0.251 | 0.251 | 0.276 | +0.0022 | +12.67 | -0.0064 | -6.48 | -0.0033 | -3.05 | 0.797 | 1.115 | 1.103 |
+| player rebounds over x game total over | 17414 | 0.168 | 0.225 | 0.217 | 0.218 | +0.0015 | +4.86 | +0.0017 | +5.96 | +0.0017 | +5.90 | 0.748 | 0.968 | 0.968 |
+| same player points-assists | 17414 | 0.228 | 0.223 | 0.235 | 0.258 | +0.0000 | +0.09 | -0.0021 | -2.93 | +0.0027 | +3.58 | 1.026 | 1.178 | 1.160 |
+| same player points-rebounds | 17414 | 0.240 | 0.224 | 0.245 | 0.268 | +0.0005 | +1.06 | -0.0012 | -1.47 | +0.0047 | +5.40 | 1.070 | 1.219 | 1.196 |
+| same player rebounds-assists | 17414 | 0.227 | 0.200 | 0.231 | 0.231 | +0.0022 | +3.15 | +0.0025 | +3.61 | +0.0027 | +3.82 | 1.139 | 1.160 | 1.158 |
+| teammates points-assists (A pts, B ast) | 102286 | 0.200 | 0.223 | 0.201 | 0.224 | +0.0015 | +3.84 | -0.0001 | -1.81 | +0.0001 | +1.72 | 0.901 | 1.008 | 1.007 |
+| teammates points-points | 51143 | 0.189 | 0.250 | 0.189 | 0.239 | +0.0108 | +8.91 | +0.0037 | +14.18 | +0.0008 | +2.44 | 0.757 | 0.940 | 0.954 |
+| teammates rebounds-rebounds | 51143 | 0.188 | 0.201 | 0.198 | 0.199 | +0.0006 | +3.95 | +0.0007 | +5.40 | +0.0007 | +5.69 | 0.933 | 0.989 | 0.989 |
+
```

#### docs/analysis/nba_joint_simulator_2026-11-05.md (+204/-0)

```diff
diff --git a/docs/analysis/nba_joint_simulator_2026-11-05.md b/docs/analysis/nba_joint_simulator_2026-11-05.md
new file mode 100644
index 0000000..63cce90
--- /dev/null
+++ b/docs/analysis/nba_joint_simulator_2026-11-05.md
@@ -0,0 +1,204 @@
+# NBA correlated game simulator: what it does and what the held-out box scores say (2026-11-05)
+
+Branch `feat/nba-joint-game-simulator`. Code: `nba/sim/` (`joint_sim.py` simulator + CLI, `fit.py` calibration of the structural constants,
+`adapter.py` engine -> simulator inputs, `evaluate.py` walk-forward / correlation / pair-event harness, `params.json` the committed fit).
+Tests: `tests/test_nba_joint_sim.py` (21, offline). **Offline research tool. Not wired into the picks board, the SGP proxy builder, an alert or
+any Discord path. Every output is UNVALIDATED. This measures ACCURACY, not edge: no price, prop line or spread is used anywhere.**
+
+## Verdict (read this first)
+
+| Question | Answer |
+|---|---|
+| Does one simulated game give coherent props? | Yes, by construction and by test: combos are sums of the SAME draws; player points + a rest-of-roster bucket equal the team total in every draw; points >= 3 x threes in every draw. |
+| (1) Does the simulated marginal P(over) match the analytic hierarchical marginal? | **Structural mode: rebounds / assists / threes yes (mean abs gap 0.006, about one Monte-Carlo SE); points NO (bias -0.025, 71% of rows beyond 3 SE).** The points gap is a shape difference, and the walk-forward below says the simulation's shape is the better-calibrated one. **Anchored mode: yes for every single leg (mean abs gap 0.0001).** |
+| (2) Do the simulated within-game correlations match the box scores? | **Partly.** Same-player, opposing-player and player-vs-margin pairs are within about 0.03 of the box scores; RMS gap over 19 pair types 0.039 against 0.194 for "everything independent". Three systematic misses, listed below (teammate points-points too negative by 0.04, teammate points-assists too low by 0.045, player-vs-game-total too low by 0.06). |
+| (3) Are simulated pra / pr / pa / ra at least as well calibrated as today's coherent-from-marginals ones on held-out seasons? | **Yes in both modes, but read why.** Structural: log-score gain +0.0040..+0.0057, ECE 0.044-0.049 -> 0.007-0.015, z = 8..25 on 2024-25 and 2025-26 separately. But about all of that comes from the POINTS marginal shape (the board prices points as a Normal; the simulation's skewed shape is better calibrated: points alone +0.0047 / +0.0071). Anchored (exact analytic marginals, simulated dependence only): +0.0002..+0.0009 for pra / pr, ~0 for pa, +0.0043 for ra. The dependence structure on its own is worth little for the combos today. |
+| Recommendation | **Leave it off.** Nothing here is an edge claim and the dependence has known misses. If it is used at all, use `marginals="anchored"` for SGP pair probabilities (leg probabilities then equal the board's), keep the UNVALIDATED label, and treat the structural-mode calibration result as a finding about the points Normal rather than a reason to serve the simulator. |
+
+## What a draw is
+
+Everything in one draw comes from one latent game (module docstring of `nba/sim/joint_sim.py` has the full list):
+
+1. **Game script**: a possession factor shared by both teams, game total T (loaded on the possession factor, fitted corr 0.455, Student-t 12) and
+   margin M (Student-t 10), so team points are integers P_home = (T+M)/2, P_away = (T-M)/2.
+2. **Team pies** given the script: team threes, assists and rebounds are linear in the team's own points (and, for assists, threes; for rebounds,
+   pace, the opponent's points and threes) with fitted residual noise. Fitted on 2019-2023 team games against an EX-ANTE expectation (EWM of each
+   team's earlier games), so "more team points -> more threes and assists" is measured, not assumed.
+3. **Minutes**: usual minutes x (mean fraction at this |margin|, by role: a 35+ mpg starter plays 0.84 of his usual minutes at |margin| >= 25, a 12-20 mpg
+   bench player 1.05) + a draw from the empirical distribution of what is left (foul trouble, injury exits, overtime), Gaussian-copula correlated within a
+   team (0.06) and across the game (0.03). Garbage time is therefore a consequence of the simulated margin, not a separate coin flip.
+4. **Shares**: each pie is split by multinomial sampling among the modeled players plus a "rest of roster" bucket, weights = usual per-minute production x
+   tonight's minutes x (pie size / expected pie)^gamma x a log-normal factor with a shared per-player "form" term. Threes are their own pie and points =
+   3 x threes + a share of the team's remaining points, which is what makes the points constraint exact and coherent with threes.
+5. **Props**: points / rebounds / assists / threes are the draws, pra / pr / pa / ra are sums of the same draws.
+
+**Marginal consistency.** For every (player, pie) the simulator solves a multiplicative weight (mean) and a noise scale (variance) on a pilot of the SAME
+random numbers (common random numbers, 7 passes, the pass closest to the targets is kept) so the simulated mean and sd equal the engine's. The shape is
+whatever the mechanism produces. `marginals="anchored"` additionally replaces each stat's draws by the analytic quantile of the draw's rank (ties broken at
+random, deterministically): single-leg P(over) equals the board's, the dependence is the simulator's, the exact sum constraint is lost (tested).
+
+**API**: `simulate_game(GameInput, n=10000, seed=..., marginals="structural"|"anchored") -> JointDraws` with `p_over(player, stat, line)`, `p_under`,
+`joint(leg_a, leg_b)` (legs are `(player, stat, line[, "over"|"under"])`; returns p_a, p_b, p_joint, p_indep, lift and the Monte-Carlo SE), `joint_all(legs)`,
+`corr(...)`, `series(...)`, game-level legs under the player name `"GAME"` (`total`, `margin`, `home_points`, `away_points`). Deterministic in (game, n, seed, params,
+marginals). About 0.9 s per 16-player game at 10,000 draws in one process on a laptop. `nba/sim/adapter.py::engine_player_input` builds the inputs from the serving engine's own
+`_nba_component` / `_nba_projection`. **CLI**: `python -m nba.sim.joint_sim --game spec.json --n 10000 --seed 1 --marginals anchored --prop "h0:pra:35.5"
+--joint "h0:points:23.5+a0:points:23.5"` (spec format: `game_from_dict`).
+
+## Data discipline
+
+* Structural constants (`fit.py`): fitted on `season_year <= 2023` box scores only. Player-level block (`params["player"]`: form amplitude, pie-size elasticity,
+  rest-bucket noise, pie wobble): tuned on 388 games of 2023-24 (Dec 2023 + Feb 2024) with `evaluate.py --set`, never on 2024 or 2025.
+* Held-out replay: 2024-25 (1,317 of 1,321 games) and 2025-26 (1,322 of 1,322), 34,429 eligible player-games (last-10 minutes >= 20, the board's population).
+  For each game every rotation player's marginals come from the serving engine's own functions on history strictly before that game; league context rebuilt
+  monthly; the baseline got exactly the same inputs. 4,000 draws per game (the default is 10,000; at 4,000 the Monte-Carlo noise adds about 1e-4 to the
+  simulation's log score and none to the analytic baseline, so it biases AGAINST the simulator).
+* Tuning grid on the 388-game subsample (RMS gap over the 19 correlation rows, lower = better): first-pass defaults (elasticity 0.5 / 0.3) 0.0349; no pie-size elasticity 0.0354;
+  elasticity 1.0 / 0.7 0.0345; rest-bucket noise 0.4 / 0.8: 0.0343 / 0.0342; pie wobble 0.12: 0.0346; form amplitude 0.3 on every stat 0.0508 (worse);
+  shipped (elasticity 1.0 / 0.7, rest noise 0.4, wobble 0.07, form amplitude rebounds 0.22 / assists 0.12): **0.0296**. The pie wobble is what removes the
+  negative teammate rebound / assist correlation (-0.034 -> -0.014 against -0.011 measured): a multinomial split of a total that is less dispersed than a
+  Poisson count makes teammates look negatively correlated (Cov = p_i p_j (Var N - E N)).
+
+## 1. Consistency with the analytic marginals (held-out, pooled)
+
+Gap = simulated minus analytic P(over) over every (player, stat, line) row (the L10 proxy line plus model-centred lines at z = -1, 0, +1); MC SE at 4,000 draws is
+0.007. Full table: `docs/analysis/nba_joint_simulator/heldout_2024_25_pooled.md`.
+
+| stat | structural bias | structural mean abs gap | structural rows > 3 SE | anchored mean abs gap | anchored rows > 3 SE |
+|---|---|---|---|---|---|
+| points | -0.0253 | 0.0356 | 71% | 0.0001 | 0% |
+| rebounds | -0.0014 | 0.0066 | 6% | 0.0001 | 0% |
+| assists | -0.0009 | 0.0065 | 3% | 0.0001 | 0% |
+| threes | -0.0011 | 0.0060 | 3% | 0.0001 | 0% |
+| pra / pr / pa | -0.021 / -0.022 / -0.023 | 0.029 / 0.032 / 0.032 | 67-69% | 0.0085 / 0.0066 / 0.0050 | 6% / 3% / 1% |
+| ra | -0.020 | 0.026 | 60% | 0.0254 | 59% |
+
+Reading it: the count stats are consistent in structural mode; points are not, and the walk-forward in section 3 shows that is the simulation being right and the
+Normal being wrong (the board's points Normal has ECE 0.047 at the proxy line). Anchored combos are NOT forced to equal the board's Normal combos (they are sums of
+anchored legs), and for `ra` they differ by 0.025 because the board's `ra` Normal uses a correlation prior (0.22) that is lower than the measured one (0.24 residual
+correlation, and a different shape).
+
+## 2. Simulated vs empirical within-game correlation (held-out, pooled 2024-25 + 2025-26)
+
+Pooled Pearson correlation of residuals (actual minus the engine's mean, scaled by the engine's sd, clipped at +/-6) over every pair of the type, all rotation players
+(last-10 minutes >= 12; 2,639 games). Empirical = box scores, simulated = structural draws, SE = game bootstrap. Residual form removes the engine's own bias, which
+matters: the engine's team-total input overshoots by 5.95 points a game (the oracle-absence boost documented in `nba_engine_walkforward_2026-11-01.md`).
+
+| pair type | pairs | empirical | +/- SE | simulated | gap |
+|---|---|---|---|---|---|
+| teammates points-points | 192,819 | -0.004 | 0.002 | -0.046 | **-0.042** |
+| teammates rebounds-rebounds | 192,819 | -0.000 | 0.003 | -0.020 | -0.019 |
+| teammates assists-assists | 192,819 | +0.001 | 0.002 | -0.010 | -0.011 |
+| teammates threes-threes | 192,819 | -0.008 | 0.002 | +0.001 | +0.009 |
+| teammates points-assists (A pts, B ast) | 385,638 | +0.049 | 0.002 | +0.004 | **-0.045** |
+| teammates points-rebounds (A pts, B reb) | 385,638 | +0.011 | 0.002 | -0.032 | **-0.043** |
+| teammates rebounds-assists (A reb, B ast) | 385,638 | +0.004 | 0.002 | -0.023 | -0.027 |
+| opponents points-points | 211,642 | +0.017 | 0.002 | +0.010 | -0.007 |
+| opponents rebounds-rebounds | 211,642 | +0.016 | 0.002 | +0.002 | -0.014 |
+| opponents assists-assists | 211,642 | +0.005 | 0.002 | +0.007 | +0.002 |
+| opponents points-assists (A pts, B ast) | 423,284 | +0.009 | 0.002 | +0.008 | -0.001 |
+| same player points-assists | 47,222 | +0.226 | 0.005 | +0.253 | +0.027 |
+| same player points-rebounds | 47,222 | +0.337 | 0.005 | +0.323 | -0.014 |
+| same player rebounds-assists | 47,222 | +0.248 | 0.005 | +0.225 | -0.023 |
+| same player points-threes | 47,222 | +0.640 | 0.003 | +0.683 | +0.043 |
+| player points vs game total | 47,222 | +0.207 | 0.004 | +0.146 | **-0.062** |
+| player rebounds vs game total | 47,222 | +0.068 | 0.005 | -0.045 | **-0.113** |
+| player assists vs game total | 47,222 | +0.160 | 0.004 | +0.120 | -0.040 |
+| player points vs own team margin | 47,222 | +0.079 | 0.004 | +0.108 | +0.030 |
+
+RMS gap 0.039; the same RMS for "all independent" (simulated = 0 everywhere) is 0.194. The 2024-25 and 2025-26 seasons separately agree to within 0.005 on every row
+(`heldout_2024_season.md`, `heldout_2025_season.md`).
+
+**Where it is wrong and why (do not skip):**
+* *Teammates compete too hard.* Teammate points are -0.046 simulated against -0.004 measured. The pie (team points) is drawn first and then split, so a hot night by one
+  player has to come out of someone else; in reality a hot night also RAISES the team total. The bottom-up version (individual deviations summing into the team total)
+  is the fix and was not built. Same cause for teammate points-assists (+0.049 measured, +0.004 simulated) and points-rebounds. For SGP: simulated teammate
+  points-points over/over probabilities are too low, and teammate points + assists too low.
+* *Pace / total link too weak.* Player points vs game total 0.146 against 0.207, rebounds the wrong sign (-0.045 against +0.068). The game script's pace-to-rebounds
+  path comes from team-level regressions that net to a negative own-pie effect.
+* *Same-player points-threes* 0.683 against 0.640: the simulator ties them slightly too tightly (a player's threes are part of his points by construction).
+* Opposing players and the player-vs-margin pair are close.
+
+## 3. Walk-forward calibration (held-out, pooled; accuracy only)
+
+`d LL` = analytic minus simulated mean log loss (positive = the simulation is better), z = game-clustered. "Analytic" = what the board computes today (components:
+the engine marginal; combos: Normal with moment-matched variance from the shrunk within-player correlation). Rows: the L10 proxy line (floor(L10 mean) + 0.5, as in
+`engine_eval.py`; 34,429 rows per stat) and model-centred lines (z = -1, 0, +1; 103,287 rows per stat).
+
+| stat | lines | LL analytic | LL structural | d LL (z) | LL anchored | d LL (z) | ECE analytic -> structural -> anchored |
+|---|---|---|---|---|---|---|---|
+| points | proxy | 0.6796 | 0.6749 | +0.0047 (+9.0) | 0.6796 | -0.0000 (-0.2) | 0.047 -> 0.005 -> 0.047 |
+| points | model-centred | 0.5190 | 0.5119 | +0.0071 (+25.3) | 0.5190 | +0.0000 (+1.0) | 0.026 -> 0.011 -> 0.026 |
+| rebounds / assists / threes | both | 0.4574-0.6675 | same | -0.0004..+0.0000 (|z| <= 3.7) | same | 0.0000 (|z| <= 1.7) | unchanged (0.006-0.018) |
+| pra | proxy | 0.6771 | 0.6732 | +0.0040 (+8.7) | 0.6762 | +0.0009 (+7.2) | 0.044 -> 0.007 -> 0.036 |
+| pra | model-centred | 0.5152 | 0.5103 | +0.0050 (+21.4) | 0.5151 | +0.0002 (+2.2) | 0.027 -> 0.014 -> 0.025 |
+| pr | proxy | 0.6792 | 0.6745 | +0.0047 (+9.9) | 0.6785 | +0.0007 (+7.2) | 0.048 -> 0.008 -> 0.042 |
+| pr | model-centred | 0.5151 | 0.5093 | +0.0057 (+23.5) | 0.5148 | +0.0003 (+5.2) | 0.027 -> 0.013 -> 0.025 |
+| pa | proxy | 0.6781 | 0.6740 | +0.0040 (+7.8) | 0.6778 | +0.0003 (+4.3) | 0.044 -> 0.005 -> 0.041 |
+| pa | model-centred | 0.5177 | 0.5120 | +0.0057 (+21.9) | 0.5178 | -0.0001 (-1.5) | 0.025 -> 0.011 -> 0.024 |
+| ra | proxy | 0.6761 | 0.6719 | +0.0043 (+9.9) | 0.6718 | +0.0043 (+10.2) | 0.049 -> 0.011 -> 0.011 |
+| ra | model-centred | 0.5049 | 0.5026 | +0.0023 (+12.5) | 0.5028 | +0.0021 (+12.3) | 0.029 -> 0.015 -> 0.013 |
+
+Both seasons separately have the same signs and similar sizes (2025-26 alone: points +0.0052 / +0.0071, pra +0.0036 / +0.0046, ra +0.0040 / +0.0023; 2024-25 alone in
+`heldout_2024_season.md`).
+
+**Decomposition (the honest reading).** Anchored mode keeps the analytic marginals exactly and changes only the dependence between a player's own legs; it gains
++0.0002..+0.0009 on pra / pr, nothing on pa, and +0.0043 on `ra` (where the board's correlation prior is the weak part). Structural mode additionally changes the SHAPE of
+the points marginal (right skew; the board uses a Normal with sd = cv x mu), and that is where the +0.004..+0.007 log-score and the ECE collapse (0.047 -> 0.005 at the
+proxy line) come from: points alone gain +0.0047 / +0.0071. So the finding is "the points Normal is miscalibrated" far more than "the joint simulation prices combos
+better". The same gain should be available from a skewed points marginal without any simulator.
+
+## 4. SGP-style pair events (accuracy of P(A and B); no prices)
+
+Two over-legs at model-centred lines (floor(mu) + 0.5), eligible players only; pooled 2024-25 + 2025-26. `d LL vs independence` = log loss of the product of the analytic
+marginals minus that of the simulated joint (positive = the joint is better). `dependence only` compares the structural joint with the product of the structural
+simulation's OWN marginals, so the (better-calibrated) points shape cancels out and only the dependence is scored.
+
+| pair type | pairs | d LL vs independence, structural (z) | anchored (z) | dependence only, structural (z) |
+|---|---|---|---|---|
+| same player points-rebounds | 34,429 | +0.0003 (+1.1) | -0.0015 (-2.6) | **+0.0043 (+7.2)** |
+| same player rebounds-assists | 34,429 | +0.0020 (+4.2) | +0.0022 (+4.6) | +0.0024 (+5.0) |
+| same player points-assists | 34,429 | -0.0002 (-0.8) | -0.0028 (-5.7) | +0.0018 (+3.4) |
+| teammates points-points | 100,102 | +0.0112 (+13.0) | +0.0038 (+20.0) | +0.0008 (+3.7) |
+| teammates rebounds-rebounds | 100,102 | +0.0007 (+6.7) | +0.0008 (+8.6) | +0.0008 (+9.0) |
+| teammates points-assists (A pts, B ast) | 200,204 | +0.0017 (+6.2) | -0.0001 (-3.7) | +0.0001 (+2.1) |
+| opponents points-points | 112,566 | +0.0067 (+10.1) | -0.0005 (-14.4) | +0.0000 (+0.6) |
+| player points over x game total over | 34,429 | +0.0021 (+16.5) | -0.0067 (-9.4) | **-0.0036 (-4.6)** |
+| player assists over x game total over | 34,429 | -0.0044 (-7.5) | -0.0042 (-7.2) | **-0.0042 (-7.1)** |
+| player rebounds over x game total over | 34,429 | +0.0016 (+7.2) | +0.0017 (+8.6) | +0.0017 (+8.5) |
+
+Reading it: the dependence adds real but small accuracy where the correlations are real and the simulator has them right (same-player points-rebounds and
+rebounds-assists, teammate rebounds). The anchored negatives on points pairs are the analytic points marginal's calibration problem showing through, not the dependence
+(the same pair with calibrated marginals, last column, is positive). The two **player-vs-game-total** rows where the dependence column is NEGATIVE are not a clean test:
+the total leg's line is floor(mu_T) + 0.5 with mu_T the sum of the engine's player means, which overshoots the real total by 5.95 points a game, so the total leg is
+badly miscalibrated for every method; do not read those two rows as evidence either way. Remember the correlation misses in section 2 when using the teammate
+points-points and points-assists pairs: the structural joint is too low for the first (the simulated correlation is too negative) and sits near independence for the
+second although the box scores show a positive link.
+
+## What was NOT verified
+
+* **No prices.** No prop line, no SGP quote, no CLV, no ROI. "Better calibrated at a proxy line" is not an edge, and the repo's own rule is CLV, not log score.
+* **Oracle absences**: players who did not play are excluded and the engine's role boosts use the real DNP list (exactly as `engine_eval.py`); the live board only has an
+  injury report with probabilities. The baseline got the same oracle inputs, so the comparison is fair, but the absolute numbers are an upper bound.
+* **No spreads in the replay**: the engine's blowout trim is therefore off, and the game script's margin mean is a simple EX-ANTE team-rating regression
+  (`margin = 2.12 + 0.77 x (rating_home - rating_away)`), not the Kalman game engine's `PricedGame`. Production would pass `mu_margin` / `sd_margin` / `sd_total` from
+  `nba/game/model.py`; that wiring was not built or tested.
+* **Team-total inputs are biased** by the engine's own oracle-boost bias (+5.95 points a game over actual; total residual sd 31.6 against the 18.9 the simulator assumes).
+  The simulator inherits the player means it is given. That is why correlations are scored on residuals and the game-total pair rows are discounted.
+* Rotation = last-10 minutes >= 12; players below that are the rest-of-roster bucket (about 5% of points). Players with no threes projection are in the points / rebounds /
+  assists pies only. Steals, blocks, turnovers and minutes props are not simulated as props.
+* 4,000 draws in the replay (default 10,000); one seed per game; the 2026-27 season (a few weeks, SportsBlaze has no 2026-27 file and the mirror was not used here)
+  was not replayed.
+* Tuned constants are tuned on 388 games and not re-validated on a second tuning sample; the simple grid is in this note and the tuning is cheap to redo.
+
+## Reproduce
+
+    # pull a copy of the masters (read-only)
+    gcloud storage cp gs://<bucket>/NBA/player_boxscores_master.csv gs://<bucket>/NBA/team_boxscores_master.csv .
+    # structural constants, fitted before the held-out seasons (the tuned "player" block in params.json is kept)
+    python -m nba.sim.fit --player-master player_boxscores_master.csv --team-master team_boxscores_master.csv \
+        --fit-through 2023 --out nba/sim/params.json
+    # held-out replay (4,000 draws, 9 workers; about 6 minutes a season)
+    python -m nba.sim.evaluate --player-master player_boxscores_master.csv --team-master team_boxscores_master.csv \
+        --params nba/sim/params.json --seasons 2024 --n 4000 --workers 9 --out-dir out_2024
+    python -m nba.sim.evaluate --report out_2024 out_2025       # the markdown tables above
+    # tuning on a subsample: add --seasons 2023 --months 2023-12,2024-02 --set player.tau.rebounds=0.07 ...
```

#### nba/sim/__init__.py (+1/-0)

```diff
diff --git a/nba/sim/__init__.py b/nba/sim/__init__.py
new file mode 100644
index 0000000..f8b3194
--- /dev/null
+++ b/nba/sim/__init__.py
@@ -0,0 +1 @@
+"""nba.sim -- correlated NBA game simulator (one coherent joint outcome per game). UNVALIDATED; not wired into serving."""
```

#### nba/sim/adapter.py (+46/-0)

```diff
diff --git a/nba/sim/adapter.py b/nba/sim/adapter.py
new file mode 100644
index 0000000..d05ecb4
--- /dev/null
+++ b/nba/sim/adapter.py
@@ -0,0 +1,46 @@
+"""nba.sim.adapter -- turn the serving hierarchical engine's own output into simulator inputs (no new projection logic).
+
+`engine_player_input` calls the SAME private functions the picks board calls (`ev.daily_projections._nba_component` / `_nba_projection`)
+for one player and one game, so the simulator's per-player means, standard deviations and families ARE the board's marginals, and the
+board's current coherent-from-marginals combos (Normal with moment-matched variance) come back beside them as the baseline to beat.
+"""
+from __future__ import annotations
+
+from nba.props import hierarchical as H
+from nba.sim.joint_sim import Marginal, PlayerInput
+
+SIM_STATS = ("points", "rebounds", "assists", "threes")
+COMBO_STATS = ("pra", "pr", "pa", "ra")
+
+
+def _marginal(res: dict) -> Marginal:
+    return Marginal(res["family"], float(res["mu"]), float(res["sd"]), None if res.get("alpha") is None else float(res["alpha"]))
+
+
+def engine_player_input(name: str, side: str, prior: list, logs, team, opp, gk, start, day: str | None = None):
+    """-> (PlayerInput, {combo stat: Marginal}) or None when the engine has no projection (thin history, no minutes).
+
+    `prior` = the player's chronological rows strictly before the game (the caller cuts it); `logs` = a `GameLogs` (or the replay
+    subclass); `side` = 'home' | 'away'. `minutes` is the engine's own expected minutes (EWM trimmed for back-to-back / blowout when a
+    spread is known); `base_minutes` is the untrimmed EWM the minutes table is indexed by. threes is dropped when the master carries
+    no attempts for the player (the engine then returns nothing for it)."""
+    from ev import daily_projections as DP      # imported late: the heavy module is only needed when the engine is actually run
+
+    mu_min = H.ewm_minutes(prior)
+    if not mu_min:
+        return None
+    md = H.project_minutes_distribution(mu_min, spread=logs.nba_spread(gk), rest=H.rest_days(prior, day), pf36=H.pf_per36(prior))
+    marg = {}
+    for stat in SIM_STATS:
+        res = DP._nba_component(stat, name, prior, logs, team, opp, gk, start)
+        if res is None:
+            if stat == "threes":
+                continue
+            return None
+        marg[stat] = _marginal(res)
+    combos = {}
+    for stat in COMBO_STATS:
+        res = DP._nba_projection(stat, name, prior, logs, team, opp, gk, start)
+        if res is not None:
+            combos[stat] = _marginal(res)
+    return PlayerInput(name, side, float(md["mean"]) or float(mu_min), marg, base_minutes=float(mu_min)), combos
```

#### nba/sim/evaluate.py (+601/-0)

```diff
diff --git a/nba/sim/evaluate.py b/nba/sim/evaluate.py
new file mode 100644
index 0000000..3791b47
--- /dev/null
+++ b/nba/sim/evaluate.py
@@ -0,0 +1,601 @@
+"""nba.sim.evaluate -- replay the joint simulator against box scores it has not seen (accuracy only, NO prices).
+
+    python -m nba.sim.evaluate --player-master P.csv --team-master T.csv --params nba/sim/params.json \
+        --seasons 2024,2025 --n 4000 --workers 8 --out-dir DIR
+
+For every game of the held-out seasons (structural constants fitted on season_year <= 2023, nba/sim/fit.py) it builds each rotation
+player's marginals with the serving engine's OWN functions (nba/sim/adapter.py: history cut strictly before the game, league context rebuilt
+monthly, absences ORACLE exactly as in nba/props/engine_eval.py, no spreads), simulates the game and records three kinds of evidence:
+
+  consistency/calibration rows : P(over) of every stat and combo at (a) the proxy line floor(L10 mean) + 0.5 and (b) model-centred lines
+                                 floor(mu + z sd) + 0.5, z in {-1, 0, +1}, from the ANALYTIC marginal (combos: today's Normal with the
+                                 within-player correlation prior), the STRUCTURAL simulation and the ANCHORED simulation, beside the outcome
+  correlation accumulators      : mean product of standardised residuals ((actual - mu) / sd, mu and sd from the analytic engine) for
+                                 each pair type, empirical vs simulated, per game so the report can cluster the standard error by game
+  pair-event rows               : P(A and B) for SGP-style pairs at model-centred lines from (i) analytic marginals multiplied (independence),
+                                 (ii) simulated marginals multiplied, (iii) the structural joint, (iv) the anchored joint, with log loss / Brier
+                                 against what happened
+
+What it does NOT do: use a price, a prop line, a spread, or the real injury report (absences are oracle, so a gain that comes from them
+is an upper bound -- and the baseline got the same oracle absences).
+"""
+from __future__ import annotations
+
+import argparse
+import json
+import logging
+import math
+import multiprocessing as mp
+import sys
+from bisect import bisect_left
+from datetime import datetime
+
+import numpy as np
+import pandas as pd
+
+from ev import daily_projections as DP
+from mlb_core.data import cockpit_form as cf
+from nba.props import engine_eval as EE
+from nba.props import team_context as TC
+from nba.sim import fit as FIT
+from nba.sim.adapter import COMBO_STATS, SIM_STATS, engine_player_input
+from nba.sim.joint_sim import GameInput, simulate_game
+
+log = logging.getLogger("nba.sim.evaluate")
+
+ALL = SIM_STATS + COMBO_STATS
+ELIG_MPG = 20.0                 # the board's population: last-10 average minutes
+MODEL_MPG = 12.0                # the simulator's rotation: modelled players
+MIN_PER_SIDE = 3
+Z_LINES = (-1.0, 0.0, 1.0)
+EPS = 1e-4
+ZCLIP = 6.0
+# pair types for the correlation table: (label, stat a, stat b, relation)
+CORR_TYPES = [
+    ("teammates points-points", "points", "points", "team"), ("teammates rebounds-rebounds", "rebounds", "rebounds", "team"),
+    ("teammates assists-assists", "assists", "assists", "team"), ("teammates threes-threes", "threes", "threes", "team"),
+    ("teammates points-assists (A pts, B ast)", "points", "assists", "team"),
+    ("teammates points-rebounds (A pts, B reb)", "points", "rebounds", "team"),
+    ("teammates rebounds-assists (A reb, B ast)", "rebounds", "assists", "team"),
+    ("opponents points-points", "points", "points", "opp"), ("opponents rebounds-rebounds", "rebounds", "rebounds", "opp"),
+    ("opponents assists-assists", "assists", "assists", "opp"), ("opponents points-assists (A pts, B ast)", "points", "assists", "opp"),
+    ("same player points-assists", "points", "assists", "self"), ("same player points-rebounds", "points", "rebounds", "self"),
+    ("same player rebounds-assists", "rebounds", "assists", "self"), ("same player points-threes", "points", "threes", "self"),
+]
+TOTAL_TYPES = [("player points vs game total", "points"), ("player rebounds vs game total", "rebounds"),
+               ("player assists vs game total", "assists"), ("player points vs own team margin", "points_margin")]
+# pair types scored as joint events
+PAIR_TYPES = [("teammates points-points", "points", "points", "team"), ("teammates points-assists (A pts, B ast)", "points", "assists", "team"),
+              ("opponents points-points", "points", "points", "opp"), ("same player points-assists", "points", "assists", "self"),
+              ("same player points-rebounds", "points", "rebounds", "self"), ("same player rebounds-assists", "rebounds", "assists", "self"),
+              ("teammates rebounds-rebounds", "rebounds", "rebounds", "team")]
+
+_G: dict = {}                   # worker globals (set before fork)
+
+
+# ------------------------------------------------------------------------------------------------------ set up
+def collect_games(index: dict, seasons: list) -> dict:
+    games: dict = {}
+    for name, rows in index.items():
+        if str(name).startswith("id:"):
+            continue
+        for j, r in enumerate(rows):
+            if r.get("season_year") in seasons and r.get("_opp") and r.get("team_abbr") and r.get("game_id"):
+                g = games.setdefault(r["game_id"], {"game_id": r["game_id"], "date": r["_date"], "season": r["season_year"],
+                                                    "teams": {}})
+                home = str(r.get("is_home")).lower() in ("true", "1", "1.0")
+                t = g["teams"].setdefault(r["team_abbr"], {"home": home, "opp": r["_opp"], "players": []})
+                t["players"].append((name, j))
+    return {k: v for k, v in games.items() if len(v["teams"]) == 2 and sum(t["home"] for t in v["teams"].values()) == 1}
+
+
+def rating_diffs(player_master: pd.DataFrame, team_master: pd.DataFrame) -> dict:
+    """{game_id: home rating - away rating} from the ex-ante team table (EWM net points of each team's EARLIER games)."""
+    g = FIT.team_table(team_master, player_master)
+    h = g[g.is_home]
+    return dict(zip(h.game_id, (h.rating - h.o_rating).astype(float)))
+
+
+def _actual(row: dict, stat: str) -> float | None:
+    return cf._sum_cols(row, cf.NBA_STATS[stat][0])
+
+
+# ------------------------------------------------------------------------------------------------------ one game
+def _lines(marg, l10: float) -> list:
+    out = [("l10", math.floor(l10) + 0.5)]
+    for z in Z_LINES:
+        out.append((f"z{z:+.0f}", math.floor(marg.mu + z * max(marg.sd, 1e-6)) + 0.5))
+    return out
+
+
+def _ll(p, y):
+    p = np.clip(p, EPS, 1 - EPS)
+    return -(y * np.log(p) + (1 - y) * np.log(1 - p))
+
+
+def process_game(game: dict, logs, n: int, seed: int, boosts_cache: dict):
+    idx, dnp, full_dates, params = _G["index"], _G["dnp"], _G["full_dates"], _G["params"]
+    d = game["date"]
+    start = datetime.fromisoformat(f"{d}T12:00:00+00:00")
+    teams = game["teams"]
+    home = next(t for t, v in teams.items() if v["home"])
+    away = next(t for t in teams if t != home)
+    keys = ((float(DP.NBA_FEATURES["eta_scale"]), tuple(DP.NBA_FEATURES["eta_off"])),)
+    boosts = {}
+    for t in (home, away):
+        if (t, d) not in boosts_cache:
+            boosts_cache[(t, d)] = EE._team_absences(idx, full_dates, t, d, dnp, keys)
+        boosts[t] = boosts_cache[(t, d)][1][keys[0]]
+    logs.boosts = boosts
+    players, meta = [], {}
+    team_pts = {t: 0.0 for t in teams}
+    for t, v in teams.items():
+        for name, j in v["players"]:
+            team_pts[t] += float(idx[name][j].get("points") or 0.0)
+    seen = set()
+    for t, v in teams.items():
+        side = "home" if t == home else "away"
+        opp = v["opp"]
+        gk = f"nba:{d}:{away}@{home}"
+        for name, j in v["players"]:
+            if name in seen:
+                continue
+            rows = idx[name]
+            r = rows[j]
+            lo = _G["lo"](name, r["season_year"])
+            prior = rows[lo:j]
+            if len(prior) < DP.MIN_GAMES:
+                continue
+            l10m = float(np.mean([x["minutes"] for x in prior[-10:]]))
+            if l10m < MODEL_MPG:
+                continue
+            got = engine_player_input(name, side, prior, logs, t, opp, gk, start, day=d)
+            if got is None:
+                continue
+            pin, combos = got
+            if any(_actual(r, s) is None for s in ("points", "rebounds", "assists")):
+                continue
+            seen.add(name)
+            players.append(pin)
+            l10 = {s: float(np.mean([v_ for v_ in (_actual(x, s) for x in prior[-10:]) if v_ is not None] or [0.0])) for s in ALL}
+            meta[name] = {"combos": combos, "row": r, "l10": l10, "elig": l10m >= ELIG_MPG, "side": side}
+    if sum(p.team == "home" for p in players) < MIN_PER_SIDE or sum(p.team == "away" for p in players) < MIN_PER_SIDE:
+        return None
+    rd = _G["ratings"].get(game["game_id"])
+    pg = params["game"]
+    mu_m = None if rd is None or rd != rd else pg["margin_intercept"] + pg["margin_slope"] * rd
+    gi = GameInput(game["game_id"], players, mu_margin=mu_m)
+    ds = simulate_game(gi, n=n, seed=seed, params=params)
+    da = ds.anchored(seed)
+    act_T = team_pts[home] + team_pts[away]
+    act_M = team_pts[home] - team_pts[away]
+    out = {"cal": [], "pair": [], "corr": {}, "tot": {},
+           "game": (act_T - ds.meta["mu_total"], act_M - ds.meta["mu_margin"], ds.meta["sd_total"], ds.meta["sd_margin"])}
+    # ---- calibration / consistency rows
+    for name, m in meta.items():
+        if not m["elig"]:
+            continue
+        r = m["row"]
+        for stat in ALL:
+            marg = ds.marginals.get((name, stat)) if stat in SIM_STATS else m["combos"].get(stat)
+            y = _actual(r, stat)
+            if marg is None or y is None:
+                continue
+            xs, xa = ds.series(name, stat), da.series(name, stat)
+            for kind, line in _lines(marg, m["l10"][stat]):
+                out["cal"].append((game["game_id"], d, r["season_year"], name, stat, kind, line, float(y > line), marg.p_over(line),
+                                   float(np.mean(xs > line)), float(np.mean(xa > line)), marg.mu, marg.sd))
+    # ---- correlations (standardised residuals) over ALL modelled players
+    cols = [(p.name, s) for p in players for s in SIM_STATS if (p.name, s) in ds.marginals]
+    pidx = np.array([ds.players().index(c[0]) for c in cols])
+    sidx = np.array([SIM_STATS.index(c[1]) for c in cols])
+    side_of = {p.name: p.team for p in players}
+    tidx = np.array([0 if side_of[c[0]] == "home" else 1 for c in cols])
+    mus = np.array([ds.marginals[c].mu for c in cols])
+    sds = np.maximum(np.array([ds.marginals[c].sd for c in cols]), 0.5)
+    # a player projected at ~0 of a stat has a tiny sd and one stray assist would be a z of 20+: both sides are clipped alike
+    Zs = np.clip((np.column_stack([ds.series(*c) for c in cols]) - mus) / sds, -ZCLIP, ZCLIP)
+    zemp = np.clip((np.array([_actual(meta[c[0]]["row"], c[1]) for c in cols], dtype=float) - mus) / sds, -ZCLIP, ZCLIP)
+    Cs = Zs.T @ Zs / n
+    ms, vs = Zs.mean(axis=0), (Zs ** 2).mean(axis=0)               # E[z], E[z^2] over the draws, per column
+    same_p = pidx[:, None] == pidx[None, :]
+    same_t = tidx[:, None] == tidx[None, :]
+    triu = np.triu(np.ones_like(same_p, dtype=bool), 1)
+    for label, sa, sb, rel in CORR_TYPES:
+        ia, ib = SIM_STATS.index(sa), SIM_STATS.index(sb)
+        mask = (sidx[:, None] == ia) & (sidx[None, :] == ib)
+        mask &= {"self": same_p & ~np.eye(len(cols), dtype=bool), "team": same_t & ~same_p, "opp": ~same_t}[rel]
+        if ia == ib:
+            mask &= triu
+        ii, jj = np.where(mask)
+        if len(ii):
+            a_, b_ = zemp[ii], zemp[jj]
+            emp = (float((a_ * b_).sum()), float(a_.sum()), float(b_.sum()), float((a_ ** 2).sum()), float((b_ ** 2).sum()), len(ii))
+            sim = (float(Cs[ii, jj].sum()), float(ms[ii].sum()), float(ms[jj].sum()), float(vs[ii].sum()), float(vs[jj].sum()), len(ii))
+            out["corr"][label] = (emp, sim)
+    sdT = ds.meta["sd_total"]
+    zT_s = (ds.series("GAME", "total") - ds.meta["mu_total"]) / sdT
+    zT_e = (act_T - ds.meta["mu_total"]) / sdT
+    zM_s = (ds.series("GAME", "margin") - ds.meta["mu_margin"]) / ds.meta["sd_margin"]
+    zM_e = (act_M - ds.meta["mu_margin"]) / ds.meta["sd_margin"]
+    for label, key in TOTAL_TYPES:
+        stat = "points" if key == "points_margin" else key
+        sel = np.where(sidx == SIM_STATS.index(stat))[0]
+        if not len(sel):
+            continue
+        sgn = np.where(tidx[sel] == 0, 1.0, -1.0) if key == "points_margin" else np.ones(len(sel))
+        zb_s = zM_s if key == "points_margin" else zT_s
+        zb_e = zM_e if key == "points_margin" else zT_e
+        a_ = zemp[sel]
+        b_ = sgn * zb_e
+        emp = (float((a_ * b_).sum()), float(a_.sum()), float(b_.sum()), float((a_ ** 2).sum()), float((b_ ** 2).sum()), len(sel))
+        Zb = zb_s[:, None] * sgn[None, :]                              # (n, |sel|): the game-level z, signed by the player's side
+        sim = (float(np.mean(Zs[:, sel] * Zb, axis=0).sum()), float(ms[sel].sum()), float(Zb.mean(axis=0).sum()),
+               float(vs[sel].sum()), float((Zb ** 2).mean(axis=0).sum()), len(sel))
+        out["tot"][label] = (emp, sim)
+    # ---- joint events at model-centred lines (eligible players only)
+    el = np.array([meta[c[0]]["elig"] for c in cols])
+    lines = np.array([math.floor(mus[k]) + 0.5 for k in range(len(cols))])
+    Bs = (np.column_stack([ds.series(*c) for c in cols]) > lines).astype(np.float32)
+    Ba = (np.column_stack([da.series(*c) for c in cols]) > lines).astype(np.float32)
+    ye = (np.array([_actual(meta[c[0]]["row"], c[1]) for c in cols], dtype=float) > lines).astype(float)
+    pan = np.array([ds.marginals[c].p_over(lines[k]) for k, c in enumerate(cols)])
+    ps, pa_ = Bs.mean(0), Ba.mean(0)
+    for label, sa, sb, rel in PAIR_TYPES:
+        ia, ib = SIM_STATS.index(sa), SIM_STATS.index(sb)
+        mask = (sidx[:, None] == ia) & (sidx[None, :] == ib) & el[:, None] & el[None, :]
+        mask &= {"self": same_p & ~np.eye(len(cols), dtype=bool), "team": same_t & ~same_p, "opp": ~same_t}[rel]
+        if ia == ib:
+            mask &= triu
+        ii, jj = np.where(mask)
+        if not len(ii):
+            continue
+        y = ye[ii] * ye[jj]
+        preds = {"indep_analytic": pan[ii] * pan[jj], "indep_sim": ps[ii] * ps[jj],
+                 "sim_structural": (Bs[:, ii] * Bs[:, jj]).mean(0), "sim_anchored": (Ba[:, ii] * Ba[:, jj]).mean(0)}
+        row = {"game_id": game["game_id"], "date": d, "season": game["season"], "type": label, "n_pairs": len(ii), "y": float(y.sum())}
+        for k, p in preds.items():
+            row[f"p_{k}"] = float(p.sum())
+            row[f"ll_{k}"] = float(_ll(p, y).sum())
+            row[f"br_{k}"] = float(((np.clip(p, EPS, 1 - EPS) - y) ** 2).sum())
+        out["pair"].append(row)
+    # player points / rebounds / assists over vs game total over
+    Tline = math.floor(ds.meta["mu_total"]) + 0.5
+    BT_s, BT_a = (ds.series("GAME", "total") > Tline).astype(np.float32), (da.series("GAME", "total") > Tline).astype(np.float32)
+    yT = float(act_T > Tline)
+    for stat in ("points", "rebounds", "assists"):
+        sel = np.where((sidx == SIM_STATS.index(stat)) & el)[0]
+        if not len(sel):
+            continue
+        y = ye[sel] * yT
+        pT = float(BT_s.mean())
+        preds = {"indep_analytic": pan[sel] * pT, "indep_sim": ps[sel] * pT,
+                 "sim_structural": (Bs[:, sel] * BT_s[:, None]).mean(0), "sim_anchored": (Ba[:, sel] * BT_a[:, None]).mean(0)}
+        row = {"game_id": game["game_id"], "date": d, "season": game["season"], "type": f"player {stat} over x game total over",
+               "n_pairs": len(sel), "y": float(y.sum())}
+        for k, p in preds.items():
+            row[f"p_{k}"] = float(p.sum())
+            row[f"ll_{k}"] = float(_ll(p, y).sum())
+            row[f"br_{k}"] = float(((np.clip(p, EPS, 1 - EPS) - y) ** 2).sum())
+        out["pair"].append(row)
+    return out
+
+
+def process_block(args):
+    block, game_list, n, seed = args
+    idx, full_dates = _G["index"], _G["full_dates"]
+    first = f"{block}-01"
+    season = game_list[0]["season"]
+    trunc = {}
+    for nm, rs in idx.items():
+        trunc[nm] = rs[_G["lo"](nm, season):bisect_left(full_dates[nm], first)]
+    logs = EE.ReplayLogs({"all": {nm: rs for nm, rs in trunc.items() if rs}}, _G["team_games"], None)
+    cache: dict = {}
+    res = []
+    for g in game_list:
+        try:
+            o = process_game(g, logs, n, seed, cache)
+        except Exception:                              # one bad game must not lose a month; the count is reported
+            log.exception("game %s failed", g["game_id"])
+            o = None
+        if o is not None:
+            res.append(o)
+    log.info("block %s: %d / %d games simulated", block, len(res), len(game_list))
+    return block, res, len(game_list)
+
+
+# ------------------------------------------------------------------------------------------------------ driver
+def run(player_csv: str, team_csv: str, params: dict, seasons: list, n: int, workers: int, seed: int = 11,
+        max_games: int | None = None, months: list | None = None) -> dict:
+    index, dnp = EE.load_master(player_csv)
+    full_dates = {nm: [r["_date"] for r in rows] for nm, rows in index.items()}
+    yrs = {nm: [x["season_year"] for x in rows] for nm, rows in index.items()}
+
+    def lo(name, season):
+        return bisect_left(yrs[name], season - EE.HISTORY_SEASONS + 1)
+
+    pm = pd.read_csv(player_csv, low_memory=False)
+    tm = pd.read_csv(team_csv, low_memory=False)
+    _G.update(index=index, dnp=dnp, full_dates=full_dates, params=params, lo=lo, team_games=TC.TeamGames(index),
+              ratings=rating_diffs(pm, tm))
+    games = collect_games(index, seasons)
+    glist = sorted(games.values(), key=lambda g: (g["date"], g["game_id"]))
+    if months:
+        glist = [g for g in glist if g["date"][:7] in months]
+    if max_games:
+        glist = glist[:max_games]
+    blocks: dict = {}
+    for g in glist:
+        blocks.setdefault(g["date"][:7], []).append(g)
+    jobs = [(b, gl, n, seed) for b, gl in sorted(blocks.items())]
+    results = []
+    if workers <= 1:
+        results = [process_block(j) for j in jobs]
+    else:
+        with mp.get_context("fork").Pool(workers) as pool:
+            results = list(pool.imap_unordered(process_block, jobs))
+    cal, pair, corr, tot, game = [], [], [], [], []
+    n_games = 0
+    for _, res, _ in results:
+        for o in res:
+            n_games += 1
+            cal += o["cal"]
+            pair += o["pair"]
+            corr.append(o["corr"])
+            tot.append(o["tot"])
+            game.append(o["game"])
+    tried = sum(r[2] for r in results)
+    cal_df = pd.DataFrame(cal, columns=["game_id", "date", "season", "player", "stat", "kind", "line", "y", "p_analytic", "p_structural",
+                                        "p_anchored", "mu", "sd"])
+    return {"cal": cal_df, "pair": pd.DataFrame(pair), "corr": corr, "tot": tot, "game": game, "games": n_games, "games_tried": tried}
+
+
+# ------------------------------------------------------------------------------------------------------ summaries
+def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
+    b = np.minimum((p * bins).astype(int), bins - 1)
+    tot = 0.0
+    for k in range(bins):
+        s = b == k
+        if s.any():
+            tot += s.mean() * abs(p[s].mean() - y[s].mean())
+    return float(tot)
+
+
+def cluster_se(delta: np.ndarray, groups: np.ndarray) -> float:
+    s = pd.Series(delta).groupby(groups).sum()
+    g, nn = len(s), len(delta)
+    if g < 2:
+        return float("nan")
+    dm = delta.mean()
+    cnt = pd.Series(np.ones(nn)).groupby(groups).sum()
+    return float(math.sqrt(((s - dm * cnt) ** 2).sum() * g / (g - 1)) / nn)
+
+
+def calibration_table(cal: pd.DataFrame, kinds=("l10", "z-1", "z+0", "z+1")) -> pd.DataFrame:
+    rows = []
+    for stat in ALL:
+        for kg, ks in (("proxy L10 line", ("l10",)), ("model-centred lines", ("z-1", "z+0", "z+1"))):
+            d = cal[(cal.stat == stat) & cal.kind.isin(ks)]
+            if len(d) < 100:
+                continue
+            y = d.y.to_numpy()
+            r = {"stat": stat, "lines": kg, "n": len(d)}
+            ll_a = _ll(d.p_analytic.to_numpy(), y)
+            for tag in ("analytic", "structural", "anchored"):
+                p = d[f"p_{tag}"].to_numpy()
+                ll = _ll(p, y)
+                r[f"ll_{tag}"] = float(ll.mean())
+                r[f"brier_{tag}"] = float(((np.clip(p, EPS, 1 - EPS) - y) ** 2).mean())
+                r[f"ece_{tag}"] = ece(p, y)
+                if tag != "analytic":
+                    delta = ll_a - ll                                   # positive = the simulation is better
+                    r[f"dll_{tag}"] = float(delta.mean())
+                    r[f"z_{tag}"] = float(delta.mean() / cluster_se(delta, d.game_id.to_numpy()))
+            rows.append(r)
+    return pd.DataFrame(rows)
+
+
+def consistency_table(cal: pd.DataFrame, n: int) -> pd.DataFrame:
+    """Simulated vs analytic P(over): signed mean gap, mean |gap|, and the share of rows whose |gap| exceeds 3 Monte-Carlo SEs."""
+    rows = []
+    for stat in ALL:
+        d = cal[cal.stat == stat]
+        if d.empty:
+            continue
+        pa = d.p_analytic.to_numpy()
+        se = np.sqrt(np.maximum(pa * (1 - pa), 1e-4) / n)
+        r = {"stat": stat, "n": len(d), "mc_se": float(se.mean())}
+        for tag in ("structural", "anchored"):
+            gap = d[f"p_{tag}"].to_numpy() - pa
+            r[f"bias_{tag}"] = float(gap.mean())
+            r[f"mad_{tag}"] = float(np.abs(gap).mean())
+            r[f"p95_{tag}"] = float(np.quantile(np.abs(gap), 0.95))
+            r[f"over3se_{tag}"] = float((np.abs(gap) > 3 * se).mean())
+        rows.append(r)
+    return pd.DataFrame(rows)
+
+
+def correlation_table(corr: list, tot: list, boot: int = 300, seed: int = 0) -> pd.DataFrame:
+    rows = []
+    for label in [c[0] for c in CORR_TYPES] + [c[0] for c in TOTAL_TYPES]:
+        src = corr if any(label in c for c in corr) else tot
+        g = [c[label] for c in src if label in c]
+        if not g:
+            continue
+        emp = np.array([x[0] for x in g], dtype=float)
+        sim = np.array([x[1] for x in g], dtype=float)
+        rows.append(_corr_row(label, emp, sim, boot, seed))
+    return pd.DataFrame(rows)
+
+
+def _pearson(m: np.ndarray) -> float:
+    """m = per-game sums (sum ab, sum a, sum b, sum a^2, sum b^2, pairs) -> pooled Pearson correlation over all pairs."""
+    n = m[:, 5].sum()
+    sab, sa, sb, saa, sbb = (m[:, k].sum() / n for k in range(5))
+    den = math.sqrt(max(saa - sa * sa, 1e-12) * max(sbb - sb * sb, 1e-12))
+    return float((sab - sa * sb) / den)
+
+
+def _corr_row(label, emp, sim, boot: int, seed: int) -> dict:
+    """Pooled Pearson correlation of the residuals over every pair of the type, empirical vs simulated, with a game-bootstrap SE."""
+    rng = np.random.default_rng(seed)
+    G = len(emp)
+    out = {"pair type": label, "pairs": int(emp[:, 5].sum()), "games": G, "empirical": _pearson(emp), "simulated": _pearson(sim)}
+    draws_e, draws_s = [], []
+    for _ in range(boot):
+        ix = rng.integers(0, G, G)
+        draws_e.append(_pearson(emp[ix]))
+        draws_s.append(_pearson(sim[ix]))
+    out["se_empirical"], out["se_simulated"] = float(np.std(draws_e)), float(np.std(draws_s))
+    out["gap"] = out["simulated"] - out["empirical"]
+    return out
+
+
+def pair_table(pair: pd.DataFrame) -> pd.DataFrame:
+    rows = []
+    for typ, d in pair.groupby("type"):
+        n = d.n_pairs.sum()
+        r = {"pair type": typ, "pairs": int(n), "games": d.game_id.nunique(), "hit rate": d.y.sum() / n}
+        for k in ("indep_analytic", "indep_sim", "sim_structural", "sim_anchored"):
+            r[f"p_{k}"] = d[f"p_{k}"].sum() / n
+            r[f"ll_{k}"] = d[f"ll_{k}"].sum() / n
+            r[f"br_{k}"] = d[f"br_{k}"].sum() / n
+        for k, base, tag in (("sim_structural", "indep_analytic", ""), ("sim_anchored", "indep_analytic", ""),
+                             ("sim_structural", "indep_sim", "dep_")):
+            dl = d[f"ll_{base}"] - d[f"ll_{k}"]                         # positive = the simulated joint is better than the product
+            resid = dl - (dl.sum() / n) * d.n_pairs
+            se = math.sqrt((resid ** 2).sum() * len(d) / max(len(d) - 1, 1)) / n
+            r[f"{tag}dll_{k}"] = float(dl.sum() / n)
+            r[f"{tag}z_{k}"] = float(dl.sum() / n / se) if se > 0 else float("nan")
+        r["lift_realised"] = d.y.sum() / max(d.p_indep_analytic.sum(), 1e-9)
+        r["lift_structural"] = d.p_sim_structural.sum() / max(d.p_indep_sim.sum(), 1e-9)
+        r["lift_anchored"] = d.p_sim_anchored.sum() / max(d.p_indep_analytic.sum(), 1e-9)
+        rows.append(r)
+    return pd.DataFrame(rows)
+
+
+def _md(df: pd.DataFrame, cols: list, fmts: dict | None = None) -> str:
+    fmts = fmts or {}
+    out = ["| " + " | ".join(c for c, _ in cols) + " |", "|" + "---|" * len(cols)]
+    for _, r in df.iterrows():
+        cells = []
+        for _, key in cols:
+            v = r[key]
+            f = fmts.get(key)
+            cells.append(f.format(v) if (f and isinstance(v, (float, np.floating)) and v == v) else str(v))
+        out.append("| " + " | ".join(cells) + " |")
+    return "\n".join(out)
+
+
+def load_results(dirs: list) -> tuple:
+    cal = pd.concat([pd.read_parquet(f"{d}/cal.parquet") for d in dirs], ignore_index=True)
+    pair = pd.concat([pd.read_parquet(f"{d}/pair.parquet") for d in dirs], ignore_index=True)
+    corr, tot, game, n_games, tried, n = [], [], [], 0, 0, None
+    for d in dirs:
+        with open(f"{d}/corr.json") as fh:
+            c = json.load(fh)
+        corr += c["corr"]
+        tot += c["tot"]
+        game += c["game"]
+        n_games += c["games"]
+        tried += c["games_tried"]
+        n = c["n"]
+    return cal, pair, corr, tot, game, n_games, tried, n
+
+
+def report_markdown(dirs: list) -> str:
+    """Markdown tables for the analysis document from one or more evaluate output directories (pooled)."""
+    cal, pair, corr, tot, game, n_games, tried, n = load_results(dirs)
+    g = np.array(game, dtype=float)
+    lines = [f"Games simulated: {n_games} of {tried}; draws per game: {n}; seasons {sorted(int(x) for x in cal.season.unique())}; eligible player-games (last-10 "
+             f"minutes >= {ELIG_MPG:g}): {cal[['game_id', 'player']].drop_duplicates().shape[0]}.", "",
+             f"Game-level input check (actual minus the simulator's input mean): total residual mean {g[:, 0].mean():+.2f}, sd {g[:, 0].std():.2f} "
+             f"(input sd {g[:, 2].mean():.2f}); margin residual mean {g[:, 1].mean():+.2f}, sd {g[:, 1].std():.2f} (input sd {g[:, 3].mean():.2f}).", ""]
+    cons = consistency_table(cal, n)
+    lines += ["### 1. Consistency: simulated vs analytic P(over)", "",
+              "Gap = simulated minus analytic P(over) over every (player, stat, line) row (proxy L10 line + model-centred lines at z = -1, 0, +1). "
+              "`3 SE` = share of rows whose |gap| exceeds three Monte-Carlo standard errors.", "",
+              _md(cons, [("stat", "stat"), ("rows", "n"), ("MC SE", "mc_se"), ("structural bias", "bias_structural"),
+                         ("structural mean abs gap", "mad_structural"), ("structural p95 abs gap", "p95_structural"),
+                         ("structural > 3 SE", "over3se_structural"), ("anchored mean abs gap", "mad_anchored"),
+                         ("anchored > 3 SE", "over3se_anchored")],
+                  {k: "{:.4f}" for k in ("mc_se", "bias_structural", "mad_structural", "p95_structural", "over3se_structural",
+                                         "mad_anchored", "over3se_anchored")}), ""]
+    ct = correlation_table(corr, tot)
+    lines += ["### 2. Simulated vs empirical within-game correlation", "",
+              "Pooled Pearson correlation of residuals (actual minus the engine's mean, scaled by the engine's sd; clipped at +/-6) over every pair of the "
+              "type, rotation players (last-10 minutes >= 12). Empirical: box scores; simulated: the structural draws. SE = game bootstrap.", "",
+              _md(ct, [("pair type", "pair type"), ("pairs", "pairs"), ("empirical", "empirical"), ("+/- SE", "se_empirical"),
+                       ("simulated", "simulated"), ("gap", "gap")],
+                  {k: "{:+.3f}" for k in ("empirical", "se_empirical", "simulated", "gap")}),
+              "", f"RMS gap over the {len(ct)} rows: {math.sqrt((ct.gap ** 2).mean()):.3f}.", ""]
+    cl = calibration_table(cal)
+    lines += ["### 3. Walk-forward calibration (log score, Brier, ECE)", "",
+              "Log score is mean negative log-likelihood of `over` at the stated line (lower = better). `d` = analytic minus simulated "
+              "(positive = the simulation is better); z uses a game-clustered SE. `analytic` = what the board computes today (components: the engine's "
+              "marginal; pra / pr / pa / ra: Normal with moment-matched variance from the shrunk within-player correlation).", "",
+              _md(cl, [("stat", "stat"), ("lines", "lines"), ("rows", "n"), ("LL analytic", "ll_analytic"), ("LL structural", "ll_structural"),
+                       ("d LL", "dll_structural"), ("z", "z_structural"), ("LL anchored", "ll_anchored"), ("d LL", "dll_anchored"),
+                       ("z", "z_anchored"), ("ECE an.", "ece_analytic"), ("ECE str.", "ece_structural"), ("ECE anch.", "ece_anchored")],
+                  {k: "{:+.4f}" if k.startswith(("dll", "z_")) else "{:.4f}" for k in cl.columns if k not in ("stat", "lines", "n")}), ""]
+    pt = pair_table(pair)
+    lines += ["### 4. SGP-style pair events (accuracy of P(A and B), no prices)", "",
+              "Each pair is two over-legs at model-centred lines (floor(mu) + 0.5), eligible players only. `d LL` = independence (product of the "
+              "analytic marginals) minus the simulated joint, per pair (positive = the simulated joint is better); `dependence only` compares the structural "
+              "joint with the product of the structural simulation's OWN marginals, so the marginal shape cancels and only the dependence is scored; lift columns are "
+              "sum(joint) / sum(product of that column's own marginals) for the simulations and realised / analytic product for the box scores.", "",
+              _md(pt, [("pair type", "pair type"), ("pairs", "pairs"), ("hit rate", "hit rate"), ("p indep (analytic)", "p_indep_analytic"),
+                       ("p structural", "p_sim_structural"), ("p anchored", "p_sim_anchored"), ("d LL structural", "dll_sim_structural"),
+                       ("z", "z_sim_structural"), ("d LL anchored", "dll_sim_anchored"), ("z", "z_sim_anchored"),
+                       ("dependence only: d LL structural vs its own marginals", "dep_dll_sim_structural"), ("z", "dep_z_sim_structural"),
+                       ("lift realised", "lift_realised"), ("lift structural", "lift_structural"), ("lift anchored", "lift_anchored")],
+                  {k: ("{:+.4f}" if "dll" in k else "{:+.2f}" if "z_" in k else "{:.3f}") for k in pt.columns
+                   if k not in ("pair type", "pairs", "games")}), ""]
+    return "\n".join(lines)
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
+    ap.add_argument("--report", nargs="+", metavar="DIR", help="print the markdown tables of finished evaluate output directories and exit")
+    ap.add_argument("--player-master")
+    ap.add_argument("--team-master")
+    ap.add_argument("--params")
+    ap.add_argument("--seasons", help="comma list of season_year (2024 = 2024-25)")
+    ap.add_argument("--n", type=int, default=4000)
+    ap.add_argument("--workers", type=int, default=8)
+    ap.add_argument("--seed", type=int, default=11)
+    ap.add_argument("--max-games", type=int)
+    ap.add_argument("--months", default="", help="comma list of YYYY-MM to replay (tuning on a subsample)")
+    ap.add_argument("--set", action="append", default=[], metavar="a.b.c=VALUE",
+                    help="override one params.json entry (JSON value), e.g. player.gamma.points=0.8; repeatable (tuning grid)")
+    ap.add_argument("--out-dir")
+    a = ap.parse_args(argv)
+    if a.report:
+        sys.stdout.write(report_markdown(a.report) + "\n")
+        return 0
+    if not (a.player_master and a.team_master and a.params and a.seasons and a.out_dir):
+        ap.error("--player-master --team-master --params --seasons --out-dir are required unless --report is given")
+    logging.basicConfig(level=logging.INFO, format="%(message)s")
+    with open(a.params) as fh:
+        params = json.load(fh)
+    for item in a.set:
+        path, _, val = item.partition("=")
+        node = params
+        keys = path.split(".")
+        for k in keys[:-1]:
+            node = node.setdefault(k, {})
+        node[keys[-1]] = json.loads(val)
+    res = run(a.player_master, a.team_master, params, [int(s) for s in a.seasons.split(",")], a.n, a.workers, a.seed, a.max_games,
+              [m for m in a.months.split(",") if m] or None)
+    import os
+    os.makedirs(a.out_dir, exist_ok=True)
+    res["cal"].to_parquet(f"{a.out_dir}/cal.parquet")
+    res["pair"].to_parquet(f"{a.out_dir}/pair.parquet")
+    with open(f"{a.out_dir}/corr.json", "w") as fh:
+        json.dump({"corr": res["corr"], "tot": res["tot"], "game": res["game"], "params_used": params, "games": res["games"], "games_tried": res["games_tried"], "n": a.n}, fh)
+    sys.stdout.write(f"games simulated {res['games']} / {res['games_tried']}\n")
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nba/sim/fit.py (+240/-0)

```diff
diff --git a/nba/sim/fit.py b/nba/sim/fit.py
new file mode 100644
index 0000000..008eb00
--- /dev/null
+++ b/nba/sim/fit.py
@@ -0,0 +1,240 @@
+"""nba.sim.fit -- calibrate the structural constants of the NBA joint simulator from the box-score masters.
+
+    python -m nba.sim.fit --player-master P.csv --team-master T.csv --fit-through 2023 --out nba/sim/params.json
+
+Everything here is fitted on seasons <= --fit-through ONLY (season_year 2023 = the 2023-24 season); the walk-forward in
+nba/sim/evaluate.py then scores 2024 / 2025, which no constant has seen. Expectations are EX-ANTE (EWM of each team's earlier games;
+no look-ahead): a residual is "what happened minus what the team's own and the opponent's recent form predicted".
+
+What is fitted (every number lands in params.json under the key named here):
+  game      : sd of the margin / total residual, the loading of the total on the game's possession count, home-court shift
+  team      : team threes / assists / rebounds as linear functions of the team's own points (and pace, and the opponent's), with
+              residual standard deviations -- this is where "more team points => more of everything" comes from
+  minutes   : mean fraction of a player's usual minutes by |final margin| (garbage time) and by role, plus the empirical
+              distribution of what is left over (foul trouble, injury exits, overtime) as a 101-point quantile grid
+  rest      : the share of each team-pie (points, threes, assists, rebounds) held by players OUTSIDE the modeled rotation
+  The player-level block (params["player"]: shared form amplitude, pie-size elasticity, rest-bucket noise, pie wobble) is NOT fitted
+  here; it was tuned on a 2023-24 replay subsample by `nba.sim.evaluate --set ...` and survives a re-fit. The per-player weight
+  multiplier and idiosyncratic noise are solved at simulation time so each marginal matches the analytic engine's mean and sd.
+"""
+from __future__ import annotations
+
+import argparse
+import json
+import sys
+
+import numpy as np
+import pandas as pd
+
+EWM_TEAM_HL = 12.0
+EWM_MIN_HL = 8.0
+ROTATION_MPG = 12.0
+STARTER_MPG = 28.0
+MPG_BINS = (12.0, 20.0, 26.0, 31.0, 35.0, 99.0)
+ABS_M_EDGES = (0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 100.0)
+QGRID = np.linspace(0.005, 0.995, 100)
+
+
+def _minutes(v):
+    if isinstance(v, str) and ":" in v:
+        try:
+            m, s = v.split(":")[:2]
+            return int(m) + int(s) / 60.0
+        except ValueError:
+            return np.nan
+    try:
+        return float(v)
+    except (TypeError, ValueError):
+        return np.nan
+
+
+def team_table(team_master: pd.DataFrame, player_master: pd.DataFrame) -> pd.DataFrame:
+    """One row per (game, team) with the opponent's numbers, possessions and EX-ANTE expectations. Regular season + playoffs,
+    no preseason. `rebounds` is the SUM OF THE PLAYERS' credited rebounds (the team master's own column is NaN before 2025 and
+    the player sum is ~8 a game lower: team rebounds are not credited to a player), because that is the pie the player props see."""
+    t = team_master[~team_master["season_type"].astype(str).str.lower().eq("preseason")].copy()
+    pr = player_master[player_master["played"].astype(str).str.lower().isin(["true", "1", "1.0"])]
+    psum = pr.groupby(["game_id", "team_abbr"])[["rebounds", "turnovers"]].sum().add_suffix("_p").reset_index()
+    t = t.merge(psum, on=["game_id", "team_abbr"], how="inner")
+    t["rebounds"] = t["rebounds_p"]
+    t["turnovers"] = t["turnovers_p"]                # the team master's turnovers are NaN before 2025 as well
+    t["poss"] = t.field_goals_attempted + 0.44 * t.free_throws_attempted - t.rebounds_offensive + t.turnovers
+    cols = ["points", "three_points_made", "assists", "rebounds", "poss"]
+    t = t[["game_id", "season_year", "date", "team_abbr", "is_home"] + cols].copy()
+    t["is_home"] = t["is_home"].astype(str).str.lower().isin(["true", "1", "1.0"])
+    o = t[["game_id", "team_abbr"] + cols].rename(columns={"team_abbr": "opp"})
+    o = o.rename(columns={c: "o_" + c for c in cols})
+    g = t.merge(o, on="game_id")
+    g = g[g.team_abbr != g.opp].copy()
+    g = g.sort_values(["date", "game_id", "team_abbr"]).reset_index(drop=True)
+    for c in cols:
+        g[f"for_{c}"] = g.groupby("team_abbr")[c].transform(lambda s: s.ewm(halflife=EWM_TEAM_HL, min_periods=5).mean().shift(1))
+        g[f"ag_{c}"] = g.groupby("team_abbr")["o_" + c].transform(lambda s: s.ewm(halflife=EWM_TEAM_HL, min_periods=5).mean().shift(1))
+    key = g[["game_id", "team_abbr"] + [f"for_{c}" for c in cols] + [f"ag_{c}" for c in cols]].rename(
+        columns={"team_abbr": "opp", **{f"for_{c}": f"ofor_{c}" for c in cols}, **{f"ag_{c}": f"oag_{c}" for c in cols}})
+    g = g.merge(key, on=["game_id", "opp"])
+    for c in cols:
+        g[f"e_{c}"] = 0.5 * (g[f"for_{c}"] + g[f"oag_{c}"])           # what this team should produce against this opponent
+        g[f"r_{c}"] = g[c] - g[f"e_{c}"]
+    g["rating"] = g["for_points"] - g["ag_points"]
+    g["o_rating"] = g["ofor_points"] - g["oag_points"]
+    return g.dropna(subset=[f"e_{c}" for c in cols]).reset_index(drop=True)
+
+
+def _ols(y: np.ndarray, X: np.ndarray) -> tuple[np.ndarray, float]:
+    A = np.column_stack([np.ones(len(y)), X])
+    beta, *_ = np.linalg.lstsq(A, y, rcond=None)
+    res = y - A @ beta
+    return beta, float(np.sqrt(res.var(ddof=A.shape[1])))
+
+
+def fit_team_layer(g: pd.DataFrame) -> dict:
+    """Game script + team-pie regressions on ex-ante residuals (all in raw units; the simulator feeds the same residuals)."""
+    h = g[g.is_home].copy()
+    h["T"] = h.points + h.o_points
+    h["M"] = h.points - h.o_points
+    # expected total = own expected points + opponent's expected points (opponent row of the same game)
+    opp_e = g[~g.is_home][["game_id", "e_points", "e_poss", "r_poss"]].rename(
+        columns={"e_points": "oe_points", "e_poss": "oe_poss", "r_poss": "or_poss"})
+    h = h.merge(opp_e, on="game_id")
+    h["eT"] = h.e_points + h.oe_points
+    h["rT"] = h["T"] - h["eT"]
+    h["rPace"] = 0.5 * (h.r_poss + h.or_poss)
+    bM, sdM = _ols(h["M"].to_numpy(), (h.rating - h.o_rating).to_numpy()[:, None])
+    sd_pace = float(h.rPace.std())
+    corr_t_pace = float(np.corrcoef(h.rT, h.rPace)[0, 1])
+    out = {"game": {"sd_total_resid": float(h.rT.std()), "sd_margin_resid": sdM, "margin_intercept": float(bM[0]),
+                    "margin_slope": float(bM[1]), "sd_pace": sd_pace, "corr_total_pace": corr_t_pace,
+                    "mean_pace": float(h.e_poss.mean()), "n_games": int(len(h))}}
+    # standardised game latents used as regressors: pace z, own points resid, opponent points resid, own / opp threes resid
+    sdP = float(g.r_points.std())
+    sd3 = float(g.r_three_points_made.std())
+    g = g.merge(h[["game_id", "rPace"]], on="game_id", how="left")
+    g["zPace"] = g.rPace / sd_pace
+    opp = g[["game_id", "team_abbr", "r_points", "r_three_points_made"]].rename(
+        columns={"team_abbr": "opp", "r_points": "or_points", "r_three_points_made": "or_three"})
+    g = g.merge(opp, on=["game_id", "opp"])
+    team = {"sd_points_resid": sdP, "sd_threes_resid": sd3}
+    b, s = _ols(g.r_three_points_made.to_numpy(), g.r_points.to_numpy()[:, None])
+    team["threes"] = {"b_points": float(b[1]), "resid_sd": s}
+    b, s = _ols(g.r_assists.to_numpy(), np.column_stack([g.r_points, g.r_three_points_made]))
+    team["assists"] = {"b_points": float(b[1]), "b_threes": float(b[2]), "resid_sd": s}
+    b, s = _ols(g.r_rebounds.to_numpy(), np.column_stack([g.zPace, g.r_points, g.or_points, g.r_three_points_made, g.or_three]))
+    team["rebounds"] = {"b_pace": float(b[1]), "b_points": float(b[2]), "b_opp_points": float(b[3]),
+                        "b_threes": float(b[4]), "b_opp_threes": float(b[5]), "resid_sd": s}
+    team["sd_assists_resid"] = float(g.r_assists.std())
+    team["sd_rebounds_resid"] = float(g.r_rebounds.std())
+    team["mean"] = {"points": float(g.points.mean()), "threes": float(g.three_points_made.mean()),
+                    "assists": float(g.assists.mean()), "rebounds": float(g.rebounds.mean())}
+    out["team"] = team
+    return out
+
+
+def player_table(player_master: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
+    """Played, non-preseason player rows with ex-ante EWM / L10 minutes and the game's final |margin|."""
+    p = player_master[~player_master["season_type"].astype(str).str.lower().eq("preseason")].copy()
+    p = p[p["played"].astype(str).str.lower().isin(["true", "1", "1.0"])].copy()
+    p["min"] = p["minutes"].map(_minutes)
+    p = p[p["min"].fillna(0) > 0].copy()
+    p = p.sort_values(["date", "game_id"]).reset_index(drop=True)
+    grp = p.groupby("player_id")["min"]
+    p["ewm_min"] = grp.transform(lambda s: s.ewm(halflife=EWM_MIN_HL, min_periods=4).mean().shift(1))
+    p["l10_min"] = grp.transform(lambda s: s.rolling(10, min_periods=3).mean().shift(1))
+    marg = g[["game_id", "team_abbr", "points", "o_points", "is_home"]].rename(columns={"team_abbr": "team_abbr_t"})
+    marg["M"] = marg.points - marg.o_points
+    p = p.merge(marg[["game_id", "team_abbr_t", "M"]], left_on=["game_id", "team_abbr"], right_on=["game_id", "team_abbr_t"],
+                how="inner")
+    p["absM"] = p["M"].abs()
+    p["modeled"] = (p.l10_min >= ROTATION_MPG) & p.ewm_min.notna()
+    return p
+
+
+def fit_minutes(p: pd.DataFrame) -> dict:
+    """Mean minutes ratio (minutes / ex-ante EWM minutes) by (mpg bin, |margin| bin), the quantile grid of what is left over, and the
+    within-team / cross-team correlation of those leftovers (overtime, shared game flow) as two copula weights."""
+    m = p[p.modeled & (p.ewm_min > 0)].copy()
+    m["ratio"] = m["min"] / m.ewm_min
+    m["mb"] = np.clip(np.searchsorted(MPG_BINS, m.ewm_min.to_numpy(), side="right") - 1, 0, len(MPG_BINS) - 2)
+    m["ab"] = np.clip(np.searchsorted(ABS_M_EDGES, m.absM.to_numpy(), side="right") - 1, 0, len(ABS_M_EDGES) - 2)
+    tab, grids = [], []
+    m["resid"] = np.nan
+    m["zres"] = np.nan
+    for b in range(len(MPG_BINS) - 1):
+        sel = m.mb == b
+        sub = m[sel]
+        row = [float(sub[sub.ab == a].ratio.mean()) if (sub.ab == a).sum() >= 30 else float(sub.ratio.mean())
+               for a in range(len(ABS_M_EDGES) - 1)]
+        tab.append(row)
+        resid = sub.ratio.to_numpy() - np.array(row)[sub.ab.to_numpy()]
+        m.loc[sel, "resid"] = resid
+        m.loc[sel, "zres"] = resid / max(float(resid.std()), 1e-9)
+        grids.append([float(x) for x in np.quantile(resid, QGRID)])
+    # pair correlations of the standardised leftovers: same team (other player) and the opposing team
+    grp = m.groupby(["game_id", "team_abbr"])["zres"]
+    st = pd.DataFrame({"s1": grp.sum(), "s2": grp.apply(lambda x: float((x ** 2).sum())), "c": grp.size()}).reset_index()
+    same_num = float((st.s1 ** 2 - st.s2).sum())
+    same_den = float((st.c * (st.c - 1)).sum())
+    both = st.merge(st, on="game_id", suffixes=("", "_o"))
+    both = both[both.team_abbr != both.team_abbr_o]
+    opp_num = float((both.s1 * both.s1_o).sum() / 2.0)
+    opp_den = float((both.c * both.c_o).sum() / 2.0)
+    rho_same, rho_opp = same_num / same_den, opp_num / opp_den
+    rho_game = max(rho_opp, 0.0)
+    rho_team = max(rho_same - rho_game, 0.0)
+    return {"mpg_bins": list(MPG_BINS), "abs_margin_edges": list(ABS_M_EDGES), "mean_ratio": tab, "resid_quantiles": grids,
+            "qgrid": [float(q) for q in QGRID], "n": int(len(m)), "rho_same_team": float(rho_same), "rho_opposing": float(rho_opp),
+            "rho_game": float(rho_game), "rho_team": float(rho_team)}
+
+
+def fit_rest(p: pd.DataFrame) -> dict:
+    """Share of each team pie held by players outside the modeled rotation (L10 < 12 mpg or no history)."""
+    pp = p.copy()
+    pp["three"] = pp["three_points_made"]
+    pp["nonthree"] = pp["points"] - 3 * pp["three_points_made"]
+    out = {}
+    for pie, col in (("points", "nonthree"), ("threes", "three"), ("assists", "assists"), ("rebounds", "rebounds")):
+        tot = pp.groupby(["game_id", "team_abbr"])[col].sum()
+        mod = pp[pp.modeled].groupby(["game_id", "team_abbr"])[col].sum().reindex(tot.index).fillna(0.0)
+        share = 1.0 - mod / tot.replace(0, np.nan)
+        out[pie] = float(share.mean())
+    return out
+
+
+def fit(player_master: pd.DataFrame, team_master: pd.DataFrame, fit_through: int) -> dict:
+    tm_all = team_master[team_master["season_year"] <= fit_through]
+    pl = player_master[player_master["season_year"] <= fit_through]
+    g = team_table(tm_all, pl)
+    params = fit_team_layer(g)
+    p = player_table(pl, g)
+    params["minutes"] = fit_minutes(p)
+    params["rest"] = fit_rest(p)
+    params["fit_through_season_year"] = int(fit_through)
+    return params
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
+    ap.add_argument("--player-master", required=True)
+    ap.add_argument("--team-master", required=True)
+    ap.add_argument("--fit-through", type=int, default=2023)
+    ap.add_argument("--out", required=True)
+    a = ap.parse_args(argv)
+    pm = pd.read_csv(a.player_master, low_memory=False)
+    tm = pd.read_csv(a.team_master, low_memory=False)
+    params = fit(pm, tm, a.fit_through)
+    try:                                                        # the player-level block is tuned by replay (evaluate.py --set), not fitted here
+        with open(a.out) as fh:
+            old = json.load(fh)
+        if "player" in old:
+            params["player"] = old["player"]
+    except (OSError, ValueError):
+        pass
+    with open(a.out, "w") as fh:
+        json.dump(params, fh, indent=1, sort_keys=True)
+        fh.write("\n")
+    json.dump({k: v for k, v in params.items() if k not in ("minutes",)}, sys.stdout, indent=1, sort_keys=True)
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nba/sim/joint_sim.py (+526/-0)

```diff
diff --git a/nba/sim/joint_sim.py b/nba/sim/joint_sim.py
new file mode 100644
index 0000000..3722467
--- /dev/null
+++ b/nba/sim/joint_sim.py
@@ -0,0 +1,526 @@
+"""nba.sim.joint_sim -- ONE coherent joint outcome per NBA game, drawn n times (default 10,000), vectorised numpy, seeded.
+
+UNVALIDATED. Offline only: nothing here is wired into the serving board, an alert or a Discord path. See
+docs/analysis/nba_joint_simulator_2026-11-04.md for what the walk-forward evidence did and did not show.
+
+    from nba.sim.joint_sim import GameInput, PlayerInput, Marginal, simulate_game
+    draws = simulate_game(game, n=10000, seed=7)
+    draws.p_over("jayson tatum", "pra", 40.5)
+    draws.joint(("jayson tatum", "points", 27.5), ("jaylen brown", "points", 24.5))       # SGP leg pair
+
+What one draw is (every number in the draw comes from the SAME latent game, so every prop is coherent with every other):
+
+  1. Game script. Possession factor z_pace (shared by both teams), game total T (loaded on z_pace), margin M, so each team's points
+     P_h = (T + M) / 2, P_a = (T - M) / 2 are integers that add up to T.
+  2. Team pies given the script: team threes, assists and rebounds are linear in the team's own points (more points => more threes and
+     assists), the pace, the opponent's points and threes (their misses), with fitted residual noise (nba.sim.fit).
+  3. Minutes. Each modeled player's minutes = usual minutes x [mean fraction at this |margin| (garbage time: starters lose minutes,
+     the bench gains them) + a draw from the empirical residual distribution (foul trouble, injury exits, overtime)]. Residuals are
+     correlated within a team and across the game through a Gaussian copula (fitted).
+  4. Shares. Each team pie is split among the modeled players AND a "rest of roster" bucket by multinomial sampling with weights
+     (player's usual per-minute production) x (tonight's minutes) x (a log-normal form factor shared across his stats). Threes are
+     a pie of their own; a player's points = 3 x his threes + his share of the team's remaining points, so his points can never
+     fall below 3 x his threes AND every team's player points + the rest bucket add up EXACTLY to the team total.
+  5. Props. points / rebounds / assists / threes are the draws; pra / pr / pa / ra are sums of the SAME draws (no independent moment
+     matching), so a combo is exactly as dependent on its legs as the game says.
+
+Marginal consistency. The caller supplies each player's analytic marginal (mean, sd, family) -- the hierarchical engine's. For every
+(player, pie) the simulator solves a multiplicative weight (mean) and a noise scale (variance) on a pilot run of the SAME random numbers
+so that the simulated mean and sd equal the analytic ones; the SHAPE is whatever the mechanism produces. `marginals="anchored"` goes one
+step further and replaces each stat's draws by the analytic quantile of its simulated rank (a Gaussian-copula style transform): single-leg
+P(over) then equals the analytic one exactly, the dependence structure is the simulator's, and the exact sum constraints no longer hold
+(documented, tested). The default is chosen by the walk-forward evidence in the analysis document.
+
+Honest limits: structural constants are fitted on 2019-2023 box scores only (nba.sim.fit); the game script's mean margin and sd come from
+the caller (the production caller would pass the game-line engine's `PricedGame`); NO prices are used anywhere.
+"""
+from __future__ import annotations
+
+import json
+import math
+import zlib
+from dataclasses import dataclass, field
+from pathlib import Path
+
+import numpy as np
+from scipy.stats import nbinom, norm
+
+STATS = ("points", "rebounds", "assists", "threes")
+COMBOS = {"pra": ("points", "rebounds", "assists"), "pr": ("points", "rebounds"), "pa": ("points", "assists"),
+          "ra": ("rebounds", "assists")}
+ALL_STATS = STATS + tuple(COMBOS) + ("minutes",)
+PARAMS_PATH = Path(__file__).with_name("params.json")
+DEFAULT_N = 10_000
+CALIB_ITERS = 7
+SIGMA_MAX = 1.3                     # cap on a log-normal weight noise scale (a bigger one means the structure cannot reach the sd)
+TEAM_COUNT_SHARE_CAP = 0.58         # threes can be at most this share of a team's points / 3 (keeps nonthree points >= 0)
+# Player-level structure, tuned on the 2023 tune season (params["player"] overrides; see the analysis doc):
+#   amp   : fixed log-sd of the shared player "form" factor nu_i in each pie's weight (NOT solved per player: the solved idiosyncratic
+#           noise floors at zero for a high-variance scorer, which would otherwise erase the cross-stat dependence)
+#   gamma : how much a player's share rises with the size of his team's pie (weight x (pie / expected pie)^gamma); 0 = shares are
+#           independent of the pie, > 0 lets the rotation absorb a big night while the rest-of-roster bucket does not
+DEFAULT_AMP = {"points": 0.18, "threes": 0.18, "assists": 0.12, "rebounds": 0.22}
+DEFAULT_GAMMA = {"points": 1.0, "threes": 0.7, "assists": 1.0, "rebounds": 0.7}
+DEFAULT_REST_NOISE = 0.4            # log-sd of the rest-of-roster weight (params["player"]["rest_noise"])
+DEFAULT_TAU = {"threes": 0.07, "assists": 0.07, "rebounds": 0.07}   # extra shared log-sd of a non-points pie (params["player"]["tau"])
+MIN_REST_FRAC = 0.02                # the rest bucket never holds less than this share of a pie
+
+
+# ----------------------------------------------------------------------------------------------------------------- inputs
+@dataclass
+class Marginal:
+    """The analytic single-leg distribution of one stat: 'normal' (mu, sd) or 'negbin' (mu, alpha: var = mu + alpha mu^2)."""
+    family: str
+    mu: float
+    sd: float
+    alpha: float | None = None
+
+    def p_over(self, line: float) -> float:
+        if self.mu <= 0:
+            return 0.0 if line >= 0 else 1.0
+        if self.family == "negbin":
+            a = max(float(self.alpha if self.alpha is not None else max((self.sd ** 2 - self.mu) / self.mu ** 2, 1e-6)), 1e-6)
+            n = 1.0 / a
+            return float(1.0 - nbinom.cdf(math.floor(line), n, n / (n + self.mu)))
+        return float(1.0 - norm.cdf((line - self.mu) / max(self.sd, 1e-6)))
+
+    def ppf(self, u: np.ndarray) -> np.ndarray:
+        if self.family == "negbin":
+            a = max(float(self.alpha if self.alpha is not None else max((self.sd ** 2 - self.mu) / self.mu ** 2, 1e-6)), 1e-6)
+            n = 1.0 / a
+            p = n / (n + max(self.mu, 1e-9))
+            top = int(nbinom.ppf(1.0 - 1e-9, n, p)) + 2
+            cdf = np.cumsum(nbinom.pmf(np.arange(top + 1), n, p))      # table lookup: scipy's discrete ppf is a slow bisection
+            return np.minimum(np.searchsorted(cdf, np.asarray(u), side="left"), top).astype(float)
+        return np.maximum(np.rint(norm.ppf(u, self.mu, max(self.sd, 1e-6))), 0.0)
+
+
+@dataclass
+class PlayerInput:
+    """One modeled player. `minutes` = expected minutes tonight (the analytic mean); `base_minutes` = the usual (pre-trim) minutes the
+    minutes table is indexed by (default `minutes`). `marginals` needs points / rebounds / assists; threes is optional (absent =
+    the player is not in the threes pie and all his points come from the points pie)."""
+    name: str
+    team: str                                  # "home" | "away"
+    minutes: float
+    marginals: dict
+    base_minutes: float | None = None
+
+
+@dataclass
+class GameInput:
+    game_key: str
+    players: list
+    mu_margin: float | None = None             # home minus away; None = implied by the players' means
+    sd_margin: float | None = None             # None = the fitted ex-ante residual sd
+    sd_total: float | None = None
+    home: str = "HOME"
+    away: str = "AWAY"
+
+
+def load_params(path: str | Path | None = None) -> dict:
+    with open(path or PARAMS_PATH) as fh:
+        return json.load(fh)
+
+
+# ----------------------------------------------------------------------------------------------------------------- helpers
+def _unit_t(rng: np.random.Generator, df: float, n: int) -> np.ndarray:
+    """Student-t draw rescaled to unit variance (the game engine's margin / total are t(10) / t(12) with fat tails)."""
+    return rng.standard_t(df, n) * math.sqrt((df - 2.0) / df)
+
+
+def _seeds(seed: int, game_key: str, k: int) -> list:
+    ss = np.random.SeedSequence([int(seed) & 0xFFFFFFFF, zlib.crc32(str(game_key).encode("utf-8"))])
+    return ss.spawn(k)
+
+
+def _bin_of(x: float, edges) -> int:
+    return int(min(max(np.searchsorted(edges, x, side="right") - 1, 0), len(edges) - 2))
+
+
+def _ratio_mean(tab_row, abs_edges, absM: np.ndarray) -> np.ndarray:
+    mids = np.array([(abs_edges[i] + min(abs_edges[i + 1], abs_edges[i] + 12.0)) / 2.0 for i in range(len(abs_edges) - 1)])
+    return np.interp(absM, mids, np.asarray(tab_row, dtype=float))
+
+
+# ----------------------------------------------------------------------------------------------------------------- draws
+class JointDraws:
+    """n coherent joint outcomes of one game. Lookups are by (player name, stat); game-level series use player 'GAME'
+    (`total`, `margin`, `home_points`, `away_points`). All series are float64 arrays of length n."""
+
+    def __init__(self, n: int, series: dict, marginals: dict, meta: dict):
+        self.n = n
+        self._s = series
+        self.marginals = marginals            # {(player, stat): Marginal}
+        self.meta = meta
+
+    def anchored(self, seed: int = 0) -> "JointDraws":
+        """A copy whose single-leg marginals ARE the analytic ones: every stat's draws are replaced by the analytic quantile of the draw's
+        rank (ties broken at random, deterministically), so the copula -- who is high when whom -- is the simulator's and P(over) of a
+        single leg equals the analytic one up to the n-point quantile grid. Points no longer add up to the team total exactly and
+        points >= 3 x threes can break by a point or two (the analytic marginals do not know about either); combos are sums of the
+        anchored legs."""
+        rj = np.random.default_rng(np.random.SeedSequence([int(seed) & 0xFFFFFFFF, zlib.crc32(str(self.meta["game_key"]).encode())]))
+        series = {k: v for k, v in self._s.items() if k not in self.marginals and k[1] not in COMBOS}   # combos are re-summed
+        for key, m in self.marginals.items():
+            x = self._s[key]
+            order = np.lexsort((rj.random(self.n), x))
+            u = np.empty(self.n)
+            u[order] = (np.arange(self.n) + 0.5) / self.n
+            series[key] = np.asarray(m.ppf(u), dtype=np.float64)
+        return JointDraws(self.n, series, self.marginals, dict(self.meta, marginals="anchored"))
+
+    def players(self) -> list:
+        return sorted({k[0] for k in self._s if k[0] != "GAME"})
+
+    def series(self, player: str, stat: str) -> np.ndarray:
+        key = (player, stat)
+        if key in self._s:
+            return self._s[key]
+        if player != "GAME" and stat in COMBOS:
+            out = sum(self._s[(player, k)] for k in COMBOS[stat])
+            self._s[key] = out
+            return out
+        raise KeyError(f"no simulated series for {player!r} / {stat!r}")
+
+    def _leg(self, leg) -> np.ndarray:
+        """leg = (player, stat, line) or (player, stat, line, 'over'|'under') -> boolean array 'the leg wins' (strict, half-point lines)."""
+        player, stat, line = leg[0], leg[1], float(leg[2])
+        side = leg[3] if len(leg) > 3 else "over"
+        x = self.series(player, stat)
+        return (x > line) if side == "over" else (x < line)
+
+    def p_over(self, player: str, stat: str, line: float) -> float:
+        return float(np.mean(self.series(player, stat) > float(line)))
+
+    def p_under(self, player: str, stat: str, line: float) -> float:
+        return float(np.mean(self.series(player, stat) < float(line)))
+
+    def joint(self, a, b) -> dict:
+        """P(leg a AND leg b) from the SAME draws, beside the independent product and the lift. `se` is the Monte-Carlo standard
+        error of p_joint (binomial). A leg is (player, stat, line[, 'over'|'under'])."""
+        wa, wb = self._leg(a), self._leg(b)
+        pa, pb, pj = float(wa.mean()), float(wb.mean()), float((wa & wb).mean())
+        ind = pa * pb
+        return {"p_a": pa, "p_b": pb, "p_joint": pj, "p_indep": ind, "lift": (pj / ind) if ind > 0 else float("nan"),
+                "se": math.sqrt(max(pj * (1.0 - pj), 0.0) / self.n), "n": self.n}
+
+    def joint_all(self, legs) -> float:
+        """P(every leg wins) for any number of legs."""
+        w = np.ones(self.n, dtype=bool)
+        for leg in legs:
+            w &= self._leg(leg)
+        return float(w.mean())
+
+    def corr(self, a: tuple, b: tuple) -> float:
+        """Pearson correlation of two (player, stat) series."""
+        x, y = self.series(*a), self.series(*b)
+        if x.std() < 1e-12 or y.std() < 1e-12:
+            return float("nan")
+        return float(np.corrcoef(x, y)[0, 1])
+
+
+# ----------------------------------------------------------------------------------------------------------------- simulate
+class _Static:
+    """Everything in one game's simulation that does NOT depend on the calibration state (common random numbers across the
+    pilot iterations): script, team pies, minutes, the standard-normal noise blocks."""
+
+
+def _build_static(game: GameInput, n: int, seed: int, P: dict) -> _Static:
+    S = _Static()
+    pl = game.players
+    k = len(pl)
+    S.n, S.pl = n, pl
+    pp = P.get("player", {})
+    S.amp = {**DEFAULT_AMP, **pp.get("amp", {})}
+    S.gamma = {**DEFAULT_GAMMA, **pp.get("gamma", {})}
+    S.rest_noise = float(pp.get("rest_noise", DEFAULT_REST_NOISE))
+    S.tau = {**DEFAULT_TAU, **pp.get("tau", {})}
+    g, tm = P["game"], P["team"]
+    sg = _seeds(seed, game.game_key, 8)
+    r_script, r_team, r_min, r_form, r_idio, r_rest = (np.random.default_rng(sg[i]) for i in range(6))
+    S.alloc_seeds = sg[6:8]
+    side = np.array([0 if p.team == "home" else 1 for p in pl])
+    S.side = side
+    # --- target means per player-stat
+    tgt = {s: np.array([p.marginals[s].mu if s in p.marginals else 0.0 for p in pl], dtype=float) for s in STATS}
+    has3 = np.array(["threes" in p.marginals for p in pl])
+    S.has3 = has3
+    tgt["nonthree"] = np.maximum(tgt["points"] - 3.0 * tgt["threes"], 0.05 * tgt["points"])
+    tgt["threes"] = np.where(has3, tgt["threes"], 0.0)
+    S.tgt = tgt
+    rest = P["rest"]
+    S.mu_pie = {}
+    for pie, key in (("points", "nonthree"), ("threes", "threes"), ("assists", "assists"), ("rebounds", "rebounds")):
+        row = []
+        for s in (0, 1):
+            tot = tgt[key][side == s].sum()
+            row.append(tot / (1.0 - rest[pie]))
+        S.mu_pie[pie] = np.array(row)
+    mu_P = np.array([S.mu_pie["points"][s] + 3.0 * S.mu_pie["threes"][s] for s in (0, 1)])       # team points mean
+    mu_T = float(mu_P.sum())
+    mu_M = float(game.mu_margin) if game.mu_margin is not None else float(mu_P[0] - mu_P[1])
+    sd_T = float(game.sd_total or g["sd_total_resid"])
+    sd_M = float(game.sd_margin or g["sd_margin_resid"])
+    S.mu_P, S.mu_T, S.mu_M, S.sd_T, S.sd_M = mu_P, mu_T, mu_M, sd_T, sd_M
+    # --- game script
+    z_pace = r_script.standard_normal(n)
+    a = float(g["corr_total_pace"])
+    z_e = _unit_t(r_script, 12.0, n)
+    T = mu_T + sd_T * (a * z_pace + math.sqrt(max(1.0 - a * a, 0.0)) * z_e)
+    M = mu_M + sd_M * _unit_t(r_script, 10.0, n)
+    P_team = [np.maximum(np.rint((T + M) / 2.0), 60.0), np.maximum(np.rint((T - M) / 2.0), 60.0)]
+    S.z_pace, S.P = z_pace, P_team
+    S.T = P_team[0] + P_team[1]
+    S.M = P_team[0] - P_team[1]
+    # --- team pies
+    e3 = [r_team.standard_normal(n) for _ in (0, 1)]
+    eA = [r_team.standard_normal(n) for _ in (0, 1)]
+    eR = [r_team.standard_normal(n) for _ in (0, 1)]
+    X3, A, R = [], [], []
+    for s in (0, 1):
+        dP = P_team[s] - mu_P[s]
+        x3 = S.mu_pie["threes"][s] + tm["threes"]["b_points"] * dP + tm["threes"]["resid_sd"] * e3[s]
+        x3 = np.clip(np.rint(x3), 0, np.floor(TEAM_COUNT_SHARE_CAP * P_team[s] / 3.0))
+        X3.append(x3)
+    for s in (0, 1):
+        dP = P_team[s] - mu_P[s]
+        a_ = (S.mu_pie["assists"][s] + tm["assists"]["b_points"] * dP + tm["assists"]["b_threes"] * (X3[s] - S.mu_pie["threes"][s])
+              + tm["assists"]["resid_sd"] * eA[s])
+        A.append(np.clip(np.rint(a_), 0, None))
+        o = 1 - s
+        c = tm["rebounds"]
+        r_ = (S.mu_pie["rebounds"][s] + c["b_pace"] * z_pace + c["b_points"] * dP + c["b_opp_points"] * (P_team[o] - mu_P[o])
+              + c["b_threes"] * (X3[s] - S.mu_pie["threes"][s]) + c["b_opp_threes"] * (X3[o] - S.mu_pie["threes"][o])
+              + c["resid_sd"] * eR[s])
+        R.append(np.clip(np.rint(r_), 5, None))
+    # Team threes / assists / rebounds are LESS dispersed than a Poisson count, and a multinomial split of an under-dispersed total makes
+    # teammates look more negatively correlated than they are (Cov = p_i p_j (Var N - E N)); tau adds a shared log-normal wobble to the
+    # pie so the split sees a total with Poisson-like spread. Points are not touched: they keep the exact team-total constraint.
+    for pie, arr in (("threes", X3), ("assists", A), ("rebounds", R)):
+        tau = float(S.tau.get(pie, 0.0))
+        for s_ in (0, 1):
+            eta = r_team.standard_normal(n)
+            if tau > 0:
+                arr[s_] = np.rint(arr[s_] * np.exp(tau * eta - 0.5 * tau * tau))
+                if pie == "threes":
+                    arr[s_] = np.minimum(arr[s_], np.floor(TEAM_COUNT_SHARE_CAP * P_team[s_] / 3.0))
+    S.pie_count = {"threes": X3, "points": [P_team[s] - 3.0 * X3[s] for s in (0, 1)], "assists": A, "rebounds": R}
+    # feasibility: a team's modeled players cannot hold more of a pie than the pie has (a caller whose margin disagrees with the players'
+    # own means can shrink a team's pie below the sum of its players' targets); scale such a pie up so the rest bucket keeps >= MIN_REST_FRAC
+    S.pie_mean = {}
+    for pie, key in (("points", "nonthree"), ("threes", "threes"), ("assists", "assists"), ("rebounds", "rebounds")):
+        mean = []
+        for s in (0, 1):
+            need = S.tgt[key][side == s].sum() / (1.0 - MIN_REST_FRAC)
+            have = float(S.pie_count[pie][s].mean())
+            if have < need and have > 0:
+                S.pie_count[pie][s] = np.rint(S.pie_count[pie][s] * (need / have))
+                have = float(S.pie_count[pie][s].mean())
+            mean.append(have)
+        S.pie_mean[pie] = np.array(mean)
+    # --- minutes: table ratio at this |margin| + copula-correlated empirical residual
+    mn = P["minutes"]
+    ab = np.abs(S.M)
+    edges, mpg_edges = mn["abs_margin_edges"], mn["mpg_bins"]
+    q = np.asarray(mn["qgrid"])
+    rho_g, rho_t = float(mn.get("rho_game", 0.0)), float(mn.get("rho_team", 0.0))
+    zg = r_min.standard_normal(n)
+    zt = [r_min.standard_normal(n), r_min.standard_normal(n)]
+    mins = np.zeros((n, k))
+    for i, p in enumerate(pl):
+        base = float(p.base_minutes if p.base_minutes is not None else p.minutes)
+        b = _bin_of(base, mpg_edges)
+        mean_ratio = _ratio_mean(mn["mean_ratio"][b], edges, ab)
+        z = math.sqrt(rho_g) * zg + math.sqrt(rho_t) * zt[side[i]] + math.sqrt(max(1.0 - rho_g - rho_t, 0.05)) * r_min.standard_normal(n)
+        u = norm.cdf(z)
+        resid = np.interp(u, q, np.asarray(mn["resid_quantiles"][b]))
+        m = np.clip(base * (mean_ratio + resid), 0.0, 53.0)
+        mins[:, i] = m * (float(p.minutes) / max(m.mean(), 1e-6))                   # anchor the mean to the analytic minutes
+    S.mins = mins
+    S.min_rel = mins / np.maximum(np.array([p.minutes for p in pl]), 1e-6)
+    # bench (rest-of-roster) multiplier: the lowest mpg bin's ratio profile, mean-one
+    prof = _ratio_mean(mn["mean_ratio"][0], edges, ab)
+    S.bench = prof / prof.mean()
+    # --- standard-normal noise blocks
+    S.nu = r_form.standard_normal((n, k))
+    S.eps = {s: r_idio.standard_normal((n, k)) for s in STATS}
+    S.eps_nt = r_idio.standard_normal((n, k))
+    S.eps_rest = {s: r_rest.standard_normal((n, 2)) for s in STATS}
+    return S
+
+
+def _run(S: _Static, theta: dict) -> dict:
+    """One pass of the player layer for the current calibration state theta = {pie: (logc (k,), sigma (k,))}. -> {(i, stat): (n,)}"""
+    n, k, side = S.n, len(S.pl), S.side
+    out = {}
+    for pie, key in (("threes", "threes"), ("points", "nonthree"), ("assists", "assists"), ("rebounds", "rebounds")):
+        logc, sig = theta[pie]
+        eps = S.eps_nt if pie == "points" else S.eps[pie]
+        amp = S.amp[pie]
+        w = (np.exp(logc)[None, :] * S.tgt[key][None, :] * S.min_rel
+             * np.exp(amp * S.nu + sig[None, :] * eps - 0.5 * (amp ** 2 + sig[None, :] ** 2)))
+        if pie == "threes":
+            w = w * S.has3[None, :]
+        counts = np.zeros((n, k))
+        rg = np.random.default_rng(S.alloc_seeds[0 if pie in ("threes", "points") else 1])
+        for s in (0, 1):
+            idx = np.where(side == s)[0]
+            if len(idx) == 0:
+                continue
+            if S.gamma[pie]:           # a bigger pie goes mostly to the rotation, not to the rest-of-roster bucket
+                ratio = np.maximum(S.pie_count[pie][s] / max(float(S.pie_mean[pie][s]), 1e-9), 0.2)
+                w[:, idx] *= (ratio ** S.gamma[pie])[:, None]
+            rest_mean = max(S.pie_mean[pie][s] - S.tgt[key][idx].sum(), MIN_REST_FRAC * S.pie_mean[pie][s])
+            rest = rest_mean * S.bench * np.exp(S.rest_noise * S.eps_rest[pie][:, s] - 0.5 * S.rest_noise ** 2)
+            W = np.column_stack([w[:, idx], rest])
+            pv = W / W.sum(axis=1, keepdims=True)
+            c = rg.multinomial(S.pie_count[pie][s].astype(np.int64), pv)
+            counts[:, idx] = c[:, :len(idx)]
+        out[pie] = counts
+    return out
+
+
+def _stats_from(S: _Static, run: dict) -> dict:
+    pts = 3.0 * run["threes"] + run["points"]
+    return {"points": pts, "threes": run["threes"], "assists": run["assists"], "rebounds": run["rebounds"]}
+
+
+def _calibrate(S: _Static, iters: int) -> tuple:  # -> (theta, stats of the best pass)
+    """Solve per-(player, pie) weight multiplier (mean) and noise scale (variance) on the pilot: the SAME random numbers every pass.
+    The mean step is divided by (1 - share) because a pie's shares are normalised (raising one weight raises its share by less);
+    the last two passes move the means only, so the final noise scales are not disturbed by the last variance step."""
+    pl = S.pl
+    k = len(pl)
+    theta = {pie: (np.zeros(k), np.full(k, 0.15)) for pie in ("threes", "points", "assists", "rebounds")}
+    target_mu = {s: np.array([p.marginals[s].mu if s in p.marginals else 0.0 for p in pl]) for s in STATS}
+    target_sd = {s: np.array([p.marginals[s].sd if s in p.marginals else 0.0 for p in pl]) for s in STATS}
+    best, best_err = None, float("inf")
+    for it in range(iters):
+        run = _run(S, theta)
+        st = _stats_from(S, run)
+        z2 = 0.0                                   # how far this pass's simulated means sit from the targets, in Monte-Carlo SEs
+        for stat in STATS:
+            se = np.maximum(st[stat].std(axis=0), 1e-6) / math.sqrt(S.n)
+            z2 += float(np.sum(((st[stat].mean(axis=0) - target_mu[stat]) / se) ** 2))
+            short = np.minimum(st[stat].std(axis=0) - target_sd[stat], 0.0)          # only UNDER-dispersion counts: noise cannot remove variance
+            z2 += float(np.sum((short / np.maximum(target_sd[stat] / math.sqrt(2.0 * S.n), 1e-6)) ** 2))
+        if z2 < best_err:
+            best, best_err = {kk: v.copy() for kk, v in st.items()}, z2
+        for pie, stat in (("threes", "threes"), ("points", "points"), ("assists", "assists"), ("rebounds", "rebounds")):
+            x = st[stat]
+            mean_x, sd_hat = x.mean(axis=0), x.std(axis=0)
+            logc, sig = theta[pie]
+            mt, mu_hat = target_mu[stat], mean_x
+            if pie == "points":                                           # the weight steers the NONTHREE mean
+                mt = np.maximum(mt - 3.0 * st["threes"].mean(axis=0), 0.05 * target_mu["points"])
+                mu_hat = mean_x - 3.0 * st["threes"].mean(axis=0)
+            ok = (mt > 1e-9) & (mu_hat > 1e-9)
+            share = np.clip(mu_hat / np.maximum(S.pie_mean[pie][S.side], 1e-9), 0.0, 0.6)
+            logc = logc + np.where(ok, np.log(np.where(ok, mt, 1.0) / np.where(ok, mu_hat, 1.0)), 0.0) / (1.0 - share)
+            if it < iters - 2:
+                cv_t = target_sd[stat] / np.maximum(target_mu[stat], 1e-9)
+                cv_h = sd_hat / np.maximum(mean_x, 1e-9)
+                step = np.log((1.0 + cv_t ** 2) / (1.0 + cv_h ** 2))
+                sig = np.clip(np.sqrt(np.maximum(sig ** 2 + step, 0.0)), 0.0, SIGMA_MAX)
+            theta[pie] = (logc, sig)
+    return theta, best
+
+
+def simulate_game(game: GameInput, n: int = DEFAULT_N, seed: int = 0, params: dict | None = None,
+                  marginals: str = "structural", calib_iters: int = CALIB_ITERS) -> JointDraws:
+    """Draw `n` coherent joint outcomes for the game. Deterministic in (game, n, seed, params, marginals): the same call twice gives
+    bit-identical arrays. marginals = 'structural' (default) | 'anchored' (see the module docstring)."""
+    if marginals not in ("structural", "anchored"):
+        raise ValueError("marginals must be 'structural' or 'anchored'")
+    if not game.players:
+        raise ValueError("a game needs at least one player")
+    if {p.team for p in game.players} - {"home", "away"}:
+        raise ValueError("PlayerInput.team must be 'home' or 'away'")
+    for p in game.players:
+        for s in ("points", "rebounds", "assists"):
+            if s not in p.marginals:
+                raise ValueError(f"{p.name}: missing {s} marginal")
+    P = params if params is not None else load_params()
+    S = _build_static(game, n, seed, P)
+    theta, st = _calibrate(S, calib_iters)             # st = the pass whose means sit closest to the targets (same draws)
+    series, margs = {}, {}
+    for i, p in enumerate(game.players):
+        for s in STATS:
+            if s in p.marginals:
+                series[(p.name, s)] = st[s][:, i].astype(np.float64)
+                margs[(p.name, s)] = p.marginals[s]
+        series[(p.name, "minutes")] = S.mins[:, i]
+    series[("GAME", "total")] = S.T.astype(np.float64)
+    series[("GAME", "margin")] = S.M.astype(np.float64)
+    series[("GAME", "home_points")] = S.P[0].astype(np.float64)
+    series[("GAME", "away_points")] = S.P[1].astype(np.float64)
+    meta = {"game_key": game.game_key, "seed": seed, "n": n, "marginals": marginals, "mu_total": S.mu_T, "mu_margin": S.mu_M,
+            "sd_total": S.sd_T, "sd_margin": S.sd_M,
+            "sigma_noise": {pie: [float(x) for x in theta[pie][1]] for pie in theta},
+            "players": [p.name for p in game.players], "validated": False,
+            "label": "UNVALIDATED joint simulation (offline research; not a served price)"}
+    d = JointDraws(n, series, margs, meta)
+    return d.anchored(seed) if marginals == "anchored" else d
+
+
+# ----------------------------------------------------------------------------------------------------------------- CLI
+def game_from_dict(spec: dict) -> GameInput:
+    """JSON spec -> GameInput. {"game_key", "mu_margin"?, "sd_margin"?, "sd_total"?, "players": [{"name", "team": "home"|"away",
+    "minutes", "base_minutes"?, "marginals": {stat: {"family": "normal"|"negbin", "mu", "sd"?, "alpha"?}}}]}"""
+    players = []
+    for p in spec["players"]:
+        marg = {}
+        for stat, m in p["marginals"].items():
+            mu = float(m["mu"])
+            alpha = None if m.get("alpha") is None else float(m["alpha"])
+            sd = float(m["sd"]) if m.get("sd") is not None else math.sqrt(mu + (alpha or 0.0) * mu * mu)
+            marg[stat] = Marginal(m.get("family", "normal"), mu, sd, alpha)
+        players.append(PlayerInput(str(p["name"]), p["team"], float(p["minutes"]), marg,
+                                   None if p.get("base_minutes") is None else float(p["base_minutes"])))
+    return GameInput(str(spec.get("game_key", "game")), players, spec.get("mu_margin"), spec.get("sd_margin"), spec.get("sd_total"),
+                     spec.get("home", "HOME"), spec.get("away", "AWAY"))
+
+
+def _parse_leg(txt: str) -> tuple:
+    parts = txt.split(":")
+    if len(parts) not in (3, 4):
+        raise ValueError(f"leg must be player:stat:line[:over|under], got {txt!r}")
+    return (parts[0], parts[1], float(parts[2])) + ((parts[3],) if len(parts) == 4 else ())
+
+
+def main(argv=None) -> int:
+    import argparse
+    import sys
+    ap = argparse.ArgumentParser(description="Draw one coherent joint NBA game outcome n times and price legs / pairs from it "
+                                              "(UNVALIDATED research tool; prices nothing, serves nothing).")
+    ap.add_argument("--game", required=True, help="path to a game spec JSON (see game_from_dict)")
+    ap.add_argument("--n", type=int, default=DEFAULT_N)
+    ap.add_argument("--seed", type=int, default=0)
+    ap.add_argument("--marginals", choices=("structural", "anchored"), default="structural")
+    ap.add_argument("--params", help="params.json (default: the committed fit)")
+    ap.add_argument("--prop", action="append", default=[], help="player:stat:line  -> P(over); repeatable")
+    ap.add_argument("--joint", action="append", default=[], help="legA+legB, a leg is player:stat:line[:over|under]; repeatable")
+    a = ap.parse_args(argv)
+    with open(a.game) as fh:
+        game = game_from_dict(json.load(fh))
+    draws = simulate_game(game, n=a.n, seed=a.seed, params=load_params(a.params) if a.params else None, marginals=a.marginals)
+    out = {"label": draws.meta["label"], "validated": False, "n": a.n, "seed": a.seed, "marginals": a.marginals,
+           "props": [], "joint": []}
+    for txt in a.prop:
+        player, stat, line = _parse_leg(txt)[:3]
+        row = {"player": player, "stat": stat, "line": line, "p_over": draws.p_over(player, stat, line)}
+        m = draws.marginals.get((player, stat))
+        if m is not None:
+            row["p_over_analytic"] = m.p_over(line)
+        out["props"].append(row)
+    for txt in a.joint:
+        left, right = txt.split("+")
+        out["joint"].append(dict(draws.joint(_parse_leg(left), _parse_leg(right)), legs=[left, right]))
+    json.dump(out, sys.stdout, indent=1)
+    sys.stdout.write("\n")
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nba/sim/params.json (+749/-0)

```diff
diff --git a/nba/sim/params.json b/nba/sim/params.json
new file mode 100644
index 0000000..35d4a59
--- /dev/null
+++ b/nba/sim/params.json
@@ -0,0 +1,749 @@
+{
+ "fit_through_season_year": 2023,
+ "game": {
+  "corr_total_pace": 0.4551872214563011,
+  "margin_intercept": 2.1164093839635894,
+  "margin_slope": 0.7723419351832002,
+  "mean_pace": 101.27777155997633,
+  "n_games": 6024,
+  "sd_margin_resid": 13.835451568867395,
+  "sd_pace": 4.895049890613605,
+  "sd_total_resid": 18.877751454282407
+ },
+ "minutes": {
+  "abs_margin_edges": [
+   0.0,
+   5.0,
+   10.0,
+   15.0,
+   20.0,
+   25.0,
+   100.0
+  ],
+  "mean_ratio": [
+   [
+    1.023569452330917,
+    1.0212123072303023,
+    0.9886527643341615,
+    0.9789205770094583,
+    0.985843690682138,
+    1.0554154985297164
+   ],
+   [
+    1.0108463034658255,
+    1.015935115879379,
+    1.0004558080732076,
+    0.9804195157510227,
+    0.9781727259580343,
+    0.9418260503795822
+   ],
+   [
+    1.0461337835457185,
+    1.033812504067055,
+    1.0128011778681787,
+    0.9644807438852652,
+    0.9440404629127809,
+    0.8726106722576771
+   ],
+   [
+    1.0618329930492716,
+    1.0461837082775955,
+    1.0037140968925122,
+    0.9572721102685575,
+    0.9147065748222143,
+    0.8457846206254245
+   ],
+   [
+    1.0484234534408887,
+    1.0284115513134033,
+    0.9983217770877777,
+    0.9458281711294854,
+    0.8935086757938382,
+    0.837833376777362
+   ]
+  ],
+  "mpg_bins": [
+   12.0,
+   20.0,
+   26.0,
+   31.0,
+   35.0,
+   99.0
+  ],
+  "n": 107578,
+  "qgrid": [
+   0.005,
+   0.015,
+   0.025,
+   0.034999999999999996,
+   0.045,
+   0.055,
+   0.065,
+   0.07500000000000001,
+   0.085,
+   0.095,
+   0.10500000000000001,
+   0.115,
+   0.125,
+   0.135,
+   0.14500000000000002,
+   0.155,
+   0.165,
+   0.17500000000000002,
+   0.185,
+   0.195,
+   0.20500000000000002,
+   0.215,
+   0.225,
+   0.23500000000000001,
+   0.245,
+   0.255,
+   0.265,
+   0.275,
+   0.28500000000000003,
+   0.295,
+   0.305,
+   0.315,
+   0.325,
+   0.335,
+   0.34500000000000003,
+   0.35500000000000004,
+   0.365,
+   0.375,
+   0.385,
+   0.395,
+   0.405,
+   0.41500000000000004,
+   0.425,
+   0.435,
+   0.445,
+   0.455,
+   0.465,
+   0.47500000000000003,
+   0.485,
+   0.495,
+   0.505,
+   0.515,
+   0.525,
+   0.535,
+   0.545,
+   0.555,
+   0.5650000000000001,
+   0.5750000000000001,
+   0.585,
+   0.595,
+   0.605,
+   0.615,
+   0.625,
+   0.635,
+   0.645,
+   0.655,
+   0.665,
+   0.675,
+   0.685,
+   0.6950000000000001,
+   0.7050000000000001,
+   0.715,
+   0.725,
+   0.735,
+   0.745,
+   0.755,
+   0.765,
+   0.775,
+   0.785,
+   0.795,
+   0.805,
+   0.8150000000000001,
+   0.8250000000000001,
+   0.8350000000000001,
+   0.845,
+   0.855,
+   0.865,
+   0.875,
+   0.885,
+   0.895,
+   0.905,
+   0.915,
+   0.925,
+   0.935,
+   0.9450000000000001,
+   0.9550000000000001,
+   0.965,
+   0.975,
+   0.985,
+   0.995
+  ],
+  "resid_quantiles": [
+   [
+    -0.9573719519065685,
+    -0.8945584297735089,
+    -0.854032212928219,
+    -0.8213121731397499,
+    -0.7951671102831998,
+    -0.7662670081804437,
+    -0.7401393255820847,
+    -0.715727014056103,
+    -0.6899527141708713,
+    -0.660832484827046,
+    -0.637847884808775,
+    -0.6096977439669858,
+    -0.58392124979913,
+    -0.559416216342651,
+    -0.5337158534485171,
+    -0.5084476309113082,
+    -0.4842281757103599,
+    -0.46066598643456247,
+    -0.43713217809093174,
+    -0.41695990651940296,
+    -0.3967644792386407,
+    -0.37704974154629095,
+    -0.3579340697760991,
+    -0.34143421965701376,
+    -0.32462522138051847,
+    -0.3087879512794182,
+    -0.2949962689201543,
+    -0.2812866543515389,
+    -0.267493377009512,
+    -0.25426718816002664,
+    -0.24203163803259764,
+    -0.22758067231720577,
+    -0.21591868189889504,
+    -0.20504389844108664,
+    -0.1930849731352428,
+    -0.18154398371565136,
+    -0.1695214159063616,
+    -0.1579232984055019,
+    -0.14749992465525655,
+    -0.1356100508315428,
+    -0.12338964945487402,
+    -0.11181012012584866,
+    -0.10138442357754965,
+    -0.09098142975702653,
+    -0.08077098196508138,
+    -0.07089485912178291,
+    -0.06059995495224373,
+    -0.050278773729243866,
+    -0.03971040096123983,
+    -0.029185601686988832,
+    -0.018213585905384626,
+    -0.007602167908218955,
+    0.0036557269466690624,
+    0.014772466964575437,
+    0.02557264034395149,
+    0.03599718434360899,
+    0.04747988034580635,
+    0.05808194345925205,
+    0.06997672340054588,
+    0.0815387578342161,
+    0.09407924820530268,
+    0.10752421918530534,
+    0.11943009292187498,
+    0.131759201451355,
+    0.1434077045626936,
+    0.15594583817522886,
+    0.16816860774624998,
+    0.18223098620868813,
+    0.1952531997303041,
+    0.21014034137644297,
+    0.2250025042138678,
+    0.2382070688595821,
+    0.25296877964256104,
+    0.2679439765065502,
+    0.28415253096772214,
+    0.29849436195932433,
+    0.3138885845802424,
+    0.3295273494478731,
+    0.34542324786991463,
+    0.3644832656305905,
+    0.3824184887890447,
+    0.403854363445421,
+    0.4246235245201109,
+    0.4469766235804466,
+    0.4692924760574386,
+    0.49396654036128257,
+    0.5201097992974885,
+    0.5466890741768404,
+    0.5795930192616287,
+    0.6080249892068849,
+    0.6407721704172106,
+    0.6809223163518225,
+    0.7212846585656392,
+    0.7673524587015856,
+    0.8148147905748819,
+    0.8782539721130329,
+    0.9579673928382116,
+    1.0667209503395298,
+    1.2074951581028743,
+    1.5227182303166091
+   ],
+   [
+    -0.8670566751307496,
+    -0.7535098023392637,
+    -0.6698936838164529,
+    -0.5935994790136233,
+    -0.5360270146585193,
+    -0.4958061403162212,
+    -0.46232668985963726,
+    -0.4332396762747394,
+    -0.40725453043941734,
+    -0.38558502738149825,
+    -0.36612312223764026,
+    -0.34855061080815414,
+    -0.33166282890649107,
+    -0.316631299905001,
+    -0.30180923184649505,
+    -0.2884345116967468,
+    -0.2762300968794917,
+    -0.2637922000431343,
+    -0.2525841051418645,
+    -0.24321957699492477,
+    -0.23360335749976494,
+    -0.22386785516751076,
+    -0.2141000923290542,
+    -0.20473145383172087,
+    -0.1956164378203026,
+    -0.18634682916177517,
+    -0.1774777431415253,
+    -0.16858722118078084,
+    -0.16061660129843314,
+    -0.1526584512556298,
+    -0.144028930834232,
+    -0.1354798280321018,
+    -0.12784754564280898,
+    -0.1209865184497027,
+    -0.11383511877130684,
+    -0.10627512257004812,
+    -0.09868706131407423,
+    -0.09128725249011789,
+    -0.08366953891533256,
+    -0.07650007227076681,
+    -0.06792994480983873,
+    -0.06022060581791749,
+    -0.052705907791617636,
+    -0.04513276536128319,
+    -0.03797993708601565,
+    -0.030259699305343297,
+    -0.022532799606754368,
+    -0.014347795632791953,
+    -0.0068595198938352885,
+    -0.0005718094935745588,
+    0.006436363078499261,
+    0.013359304964788318,
+    0.02031335682000673,
+    0.02744020121331448,
+    0.03486395483701865,
+    0.043379901037582984,
+    0.05073943290635071,
+    0.05855094550748953,
+    0.06651097714893656,
+    0.07452198502530458,
+    0.08144587922352986,
+    0.08939172221089953,
+    0.09663705146392586,
+    0.10519559621325433,
+    0.11264881651956091,
+    0.12114417557657453,
+    0.12861119094101242,
+    0.13653718826388586,
+    0.14401556240372812,
+    0.15281809192713824,
+    0.16081755373759385,
+    0.16814531402582247,
+    0.17688140648084918,
+    0.1866479354285755,
+    0.19662117328175113,
+    0.20616830961077562,
+    0.21570645337776817,
+    0.22509854506551893,
+    0.23591486959800184,
+    0.24604541857554957,
+    0.25635938680914094,
+    0.26642132941844443,
+    0.2778268462217745,
+    0.28958043464703676,
+    0.30112650652502365,
+    0.3154311152476587,
+    0.32821715249774996,
+    0.34262706557189715,
+    0.3559386803274262,
+    0.3724180847379152,
+    0.3875480709318555,
+    0.4070388689706213,
+    0.426720631645923,
+    0.45179419446159336,
+    0.4750561262452052,
+    0.5062191478908251,
+    0.542115209821214,
+    0.5915484489128763,
+    0.6564717877156904,
+    0.7980357209098766
+   ],
+   [
+    -0.7506230773877383,
+    -0.557785663956532,
+    -0.4783912832739165,
+    -0.42490544790677603,
+    -0.38603768303905495,
+    -0.35581664685874687,
+    -0.33135214650788275,
+    -0.31025905714126756,
+    -0.29010605669410844,
+    -0.2736353838058187,
+    -0.2592821848957209,
+    -0.24481512467596972,
+    -0.23050343886178037,
+    -0.21863630777542262,
+    -0.207227552818262,
+    -0.1966891094793054,
+    -0.18626551952073306,
+    -0.17815822762551126,
+    -0.1685945365270527,
+    -0.16063176063737072,
+    -0.15231658300537704,
+    -0.1436600402120561,
+    -0.13566916875159762,
+    -0.12907435266229647,
+    -0.12166023463892002,
+    -0.11540718621131017,
+    -0.10808466512394882,
+    -0.10167304664659446,
+    -0.09496094821336658,
+    -0.08820605210647281,
+    -0.08198335979583879,
+    -0.07561524659102706,
+    -0.07027795828408707,
+    -0.06529079146855782,
+    -0.05973973741134848,
+    -0.05385696436049968,
+    -0.048378626570857855,
+    -0.04327950274818164,
+    -0.03870505200415325,
+    -0.033623873544572115,
+    -0.02864521870742371,
+    -0.023695117548284433,
+    -0.01872801435131038,
+    -0.01379930297013777,
+    -0.00887394708765618,
+    -0.004019573419302198,
+    0.0010117645051338278,
+    0.005726706842510451,
+    0.01055221078072221,
+    0.015189402922670018,
+    0.019642834965217567,
+    0.024662159763774366,
+    0.028946690481953603,
+    0.03390136467311372,
+    0.038443879692770716,
+    0.04297420441977008,
+    0.04758884647988222,
+    0.05229610629608927,
+    0.05737346018374556,
+    0.061864520174257476,
+    0.06659812132599477,
+    0.0714919268103901,
+    0.07641290321602605,
+    0.08107365301682619,
+    0.08565841435880416,
+    0.09038126840172436,
+    0.09548625434457039,
+    0.10015620438730785,
+    0.10440198598227708,
+    0.10957913460292229,
+    0.11452457636617804,
+    0.11960422353299596,
+    0.12446151502784701,
+    0.1301665065799599,
+    0.1356926395866672,
+    0.14143384758229618,
+    0.14714138033526797,
+    0.1526229233501825,
+    0.15789601976634504,
+    0.16411281453191603,
+    0.1705294817219388,
+    0.17670112724564457,
+    0.18396347896878748,
+    0.18993434526225306,
+    0.19742621942501443,
+    0.2045501526682755,
+    0.2130888404469077,
+    0.22215647979407305,
+    0.23118746955010505,
+    0.24043133742727987,
+    0.2504172420475422,
+    0.2611759134570352,
+    0.2751747941175316,
+    0.289405594738183,
+    0.3038458940357343,
+    0.32081638474563506,
+    0.3435982019471058,
+    0.37066940450313635,
+    0.41217328719966995,
+    0.5066162990498155
+   ],
+   [
+    -0.6125792267450483,
+    -0.42586629654540276,
+    -0.34638354853933767,
+    -0.3004336917625072,
+    -0.27044393090916663,
+    -0.24765904994100313,
+    -0.22684015680307856,
+    -0.20965432844960077,
+    -0.19457474926092624,
+    -0.18110194856204107,
+    -0.1687489528040074,
+    -0.15868661309720977,
+    -0.1490072769095693,
+    -0.13939642338945224,
+    -0.13020949873955973,
+    -0.12345562825376717,
+    -0.11430476346664535,
+    -0.1081222204912682,
+    -0.1015588595322507,
+    -0.09616673505237518,
+    -0.09039937774218007,
+    -0.08528941938648876,
+    -0.08069860577139544,
+    -0.07595194704519034,
+    -0.07136144561991313,
+    -0.06702236346125676,
+    -0.06261433387627013,
+    -0.058674823681052035,
+    -0.05491576240775832,
+    -0.05095962153508136,
+    -0.04731486644995006,
+    -0.04333984854134636,
+    -0.03973470062473268,
+    -0.03653837555315319,
+    -0.03330302862893193,
+    -0.03002339483679062,
+    -0.02608316525774085,
+    -0.022724958458743297,
+    -0.01941618882350732,
+    -0.016638801955382053,
+    -0.01370984859358358,
+    -0.010793164969736951,
+    -0.007924736453307012,
+    -0.004890481246179285,
+    -0.0019335151611946204,
+    0.0009452927243700215,
+    0.003901427779793321,
+    0.006786495942448704,
+    0.009568395288231144,
+    0.012490437888122596,
+    0.015177230995925042,
+    0.018006637392481734,
+    0.021064512423560815,
+    0.02418250614183779,
+    0.02715430716985322,
+    0.03003764312465235,
+    0.03280402789201094,
+    0.0358224269763569,
+    0.03835138663911206,
+    0.041164077282036714,
+    0.044194424183178545,
+    0.04685887367427575,
+    0.04983191488085478,
+    0.05250275339481884,
+    0.05565074604291228,
+    0.05896646048117277,
+    0.06187960995273274,
+    0.06477187147740415,
+    0.06752038528910523,
+    0.0705658910116772,
+    0.07381173080510292,
+    0.07746435800982217,
+    0.08121179822192115,
+    0.08460626555235817,
+    0.0881752331229024,
+    0.09170968133757862,
+    0.09534419698068075,
+    0.09917958717804057,
+    0.10308130221431658,
+    0.10705623953763818,
+    0.11141580129898253,
+    0.11580331155568455,
+    0.12066997997517376,
+    0.12503950743859,
+    0.13064023173484193,
+    0.13515000247200834,
+    0.1409618777932348,
+    0.14670688143136532,
+    0.15241385854503323,
+    0.15929659308300895,
+    0.16632578348655377,
+    0.17400906205901112,
+    0.18407572606126282,
+    0.1945432192568851,
+    0.2047058307397941,
+    0.2165982467422791,
+    0.23205339590444943,
+    0.25176927884478867,
+    0.28379483943599265,
+    0.3498630426609517
+   ],
+   [
+    -0.6420594731328666,
+    -0.37290578855859363,
+    -0.2764613047955856,
+    -0.2374861053226365,
+    -0.2107524341359999,
+    -0.18807233046121807,
+    -0.17093580552815094,
+    -0.15663457410915776,
+    -0.1455612148333419,
+    -0.13662786621532005,
+    -0.12810064865351461,
+    -0.12036950542040761,
+    -0.11348551979799631,
+    -0.10671313498182483,
+    -0.10094859611924564,
+    -0.09554321028730747,
+    -0.09122895581705324,
+    -0.08646649512673957,
+    -0.08215159109769411,
+    -0.07779276403551477,
+    -0.07355313701000052,
+    -0.0693637157487757,
+    -0.06591944394673536,
+    -0.06226028156389797,
+    -0.05921070320717063,
+    -0.05539346787448012,
+    -0.05232967753870915,
+    -0.04857744612979171,
+    -0.04534937776786075,
+    -0.042467556271816316,
+    -0.03942068647825325,
+    -0.03644030467183592,
+    -0.034049850364991016,
+    -0.030610562519007182,
+    -0.028075825504364584,
+    -0.02544973764719931,
+    -0.02320475908119642,
+    -0.020408865290113223,
+    -0.01801471334131481,
+    -0.015443313561269328,
+    -0.012852455986102894,
+    -0.010095085354361523,
+    -0.0076237743281428825,
+    -0.0051290854773558625,
+    -0.002878996435316954,
+    -0.00034780401412415194,
+    0.001617887127445769,
+    0.003750387588166894,
+    0.0064217497052148275,
+    0.008768045168395048,
+    0.011129184166457045,
+    0.013529689356838156,
+    0.015774723487689584,
+    0.01825816702071328,
+    0.02056357135788882,
+    0.022917319273921537,
+    0.02522931550547716,
+    0.027846468626751546,
+    0.029920203302337186,
+    0.03260058113106143,
+    0.034691349068193975,
+    0.037031213449203994,
+    0.03923088515595016,
+    0.041743026935523043,
+    0.04434545499508762,
+    0.04682890793591115,
+    0.04920103693485231,
+    0.051605017395164605,
+    0.05425183403378124,
+    0.056890581458605434,
+    0.059793985820574554,
+    0.06222499455290717,
+    0.06492398673275682,
+    0.0675931492693354,
+    0.07095486380586821,
+    0.0747165725289355,
+    0.07752606020784425,
+    0.08074921839600376,
+    0.08375435782332423,
+    0.0872438628424154,
+    0.0914479355247849,
+    0.09508159499813951,
+    0.09818179169878846,
+    0.10237041068033295,
+    0.10673914544078891,
+    0.11120118929909116,
+    0.1162865919519091,
+    0.12101203945934785,
+    0.12703741798627524,
+    0.13286065362029348,
+    0.13824611658694455,
+    0.1437486646767515,
+    0.15018579818338332,
+    0.15963565231302707,
+    0.16922230000992416,
+    0.1795748351953597,
+    0.19527621651447044,
+    0.21402909508174622,
+    0.24051775353439359,
+    0.2999338841360679
+   ]
+  ],
+  "rho_game": 0.032079832397484576,
+  "rho_opposing": 0.032079832397484576,
+  "rho_same_team": 0.05963871398851234,
+  "rho_team": 0.027558881591027762
+ },
+ "player": {
+  "amp": {
+   "assists": 0.12,
+   "points": 0.18,
+   "rebounds": 0.22,
+   "threes": 0.18
+  },
+  "gamma": {
+   "assists": 1.0,
+   "points": 1.0,
+   "rebounds": 0.7,
+   "threes": 0.7
+  },
+  "rest_noise": 0.4,
+  "tau": {
+   "assists": 0.07,
+   "rebounds": 0.07,
+   "threes": 0.07
+  },
+  "tuned_on": "season_year 2023 (2023-12 and 2024-02 games, 421 games); NOT fitted on 2024 / 2025"
+ },
+ "rest": {
+  "assists": 0.05088099673216305,
+  "points": 0.05419554305245916,
+  "rebounds": 0.0716315969834508,
+  "threes": 0.055996782085543394
+ },
+ "team": {
+  "assists": {
+   "b_points": 0.1911623157302547,
+   "b_threes": 0.2559749029518377,
+   "resid_sd": 3.711169053933781
+  },
+  "mean": {
+   "assists": 25.098854581673308,
+   "points": 112.42247675962815,
+   "rebounds": 43.9746015936255,
+   "threes": 12.484312749003983
+  },
+  "rebounds": {
+   "b_opp_points": -0.3474913916712493,
+   "b_opp_threes": 0.29591410866605666,
+   "b_pace": 2.7774640425934636,
+   "b_points": 0.05923416046786639,
+   "b_threes": -0.13214573831704443,
+   "resid_sd": 5.187203913788707
+  },
+  "sd_assists_resid": 4.686052293779341,
+  "sd_points_resid": 11.787842954431191,
+  "sd_rebounds_resid": 6.346599918761776,
+  "sd_threes_resid": 3.6480141721545816,
+  "threes": {
+   "b_points": 0.16463608673256291,
+   "resid_sd": 3.089088245312293
+  }
+ }
+}
```

#### tests/test_nba_joint_sim.py (+298/-0)

```diff
diff --git a/tests/test_nba_joint_sim.py b/tests/test_nba_joint_sim.py
new file mode 100644
index 0000000..2ab8fff
--- /dev/null
+++ b/tests/test_nba_joint_sim.py
@@ -0,0 +1,298 @@
+"""Offline tests for the NBA joint game simulator (nba/sim): determinism, exact structural identities, marginal consistency with the
+analytic engine, garbage-time minutes, SGP helpers, the fitter on a synthetic master, and the CLI. Synthetic numbers only."""
+import json
+import math
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from nba.sim import fit as FIT
+from nba.sim.joint_sim import (COMBOS, GameInput, JointDraws, Marginal, PlayerInput, game_from_dict, load_params, main,
+                               simulate_game)
+
+N = 3000
+
+
+def _nb(mu, a):
+    return Marginal("negbin", mu, math.sqrt(mu + a * mu * mu), a)
+
+
+def _player(name, side, mins, pts, reb, ast, th):
+    return PlayerInput(name, side, mins, {"points": Marginal("normal", pts, 0.40 * pts), "rebounds": _nb(reb, 0.22),
+                                          "assists": _nb(ast, 0.28), "threes": _nb(th, 0.5)})
+
+
+def _game(key="t:1", mu_margin=None):
+    home = [_player("h1", "home", 35, 27, 6, 7, 3), _player("h2", "home", 34, 22, 5, 3, 2.5), _player("h3", "home", 32, 15, 9, 2, 1),
+            _player("h4", "home", 28, 10, 8, 1.5, 0.5), _player("h5", "home", 22, 8, 3, 2, 1.0)]
+    away = [_player("a1", "away", 36, 26, 7, 5, 3.2), _player("a2", "away", 33, 20, 4, 6, 2.2), _player("a3", "away", 30, 14, 8, 2, 1),
+            _player("a4", "away", 27, 9, 9, 1, 0.3), _player("a5", "away", 20, 7, 3, 2, 1.2)]
+    return GameInput(key, home + away, mu_margin=mu_margin)
+
+
+@pytest.fixture(scope="module")
+def draws():
+    return simulate_game(_game(), n=N, seed=5)
+
+
+def test_deterministic_and_seed_sensitive(draws):
+    again = simulate_game(_game(), n=N, seed=5)
+    other = simulate_game(_game(), n=N, seed=6)
+    for key in (("h1", "points"), ("a2", "assists"), ("GAME", "total")):
+        assert np.array_equal(draws.series(*key), again.series(*key))
+    assert not np.array_equal(draws.series("h1", "points"), other.series("h1", "points"))
+    # a different game key is a different (still reproducible) stream
+    k2 = simulate_game(_game(key="t:2"), n=N, seed=5)
+    assert not np.array_equal(draws.series("h1", "points"), k2.series("h1", "points"))
+
+
+def test_labelled_unvalidated(draws):
+    assert draws.meta["validated"] is False and "UNVALIDATED" in draws.meta["label"]
+
+
+def test_combos_are_sums_of_the_same_draws(draws):
+    for pl in ("h1", "a3"):
+        for combo, members in COMBOS.items():
+            expect = sum(draws.series(pl, m) for m in members)
+            assert np.array_equal(draws.series(pl, combo), expect)
+
+
+def test_points_constraints(draws):
+    """Player points + the rest-of-roster bucket add up to the team total in every draw; points >= 3 x threes in every draw."""
+    for side, prefix in (("home_points", "h"), ("away_points", "a")):
+        team = draws.series("GAME", side)
+        modeled = sum(draws.series(f"{prefix}{i}", "points") for i in range(1, 6))
+        assert np.all(modeled <= team + 1e-9)
+        # the rest bucket is a modest share of the team's points (fitted ~5%, floored at 2%)
+        share = (team - modeled).mean() / team.mean()
+        assert 0.02 <= share <= 0.35
+    for pl in ("h1", "h2", "a1"):
+        assert np.all(draws.series(pl, "points") >= 3.0 * draws.series(pl, "threes"))
+    assert np.array_equal(draws.series("GAME", "total"), draws.series("GAME", "home_points") + draws.series("GAME", "away_points"))
+    assert np.array_equal(draws.series("GAME", "margin"), draws.series("GAME", "home_points") - draws.series("GAME", "away_points"))
+
+
+def test_structural_marginals_match_analytic_means(draws):
+    for p in _game().players:
+        for stat, m in p.marginals.items():
+            x = draws.series(p.name, stat)
+            assert abs(x.mean() - m.mu) <= max(0.04 * m.mu, 4 * x.std() / math.sqrt(N)), (p.name, stat, x.mean(), m.mu)
+            # discrete count stats: the spread is solved too (rebounds / assists / threes reach their sd)
+            if stat != "points":
+                assert abs(x.std() / m.sd - 1.0) < 0.12, (p.name, stat, x.std(), m.sd)
+
+
+def test_anchored_single_leg_equals_analytic(draws):
+    an = draws.anchored(seed=5)
+    for p in _game().players[:6]:
+        for stat, m in p.marginals.items():
+            for line in (math.floor(m.mu) - 1.5, math.floor(m.mu) + 0.5, math.floor(m.mu) + 2.5):
+                if line < 0:
+                    continue
+                se = math.sqrt(max(m.p_over(line) * (1 - m.p_over(line)), 1e-4) / N)
+                assert abs(an.p_over(p.name, stat, line) - m.p_over(line)) <= 3 * se + 2.0 / N
+
+
+def test_anchoring_preserves_rank_order(draws):
+    an = draws.anchored(seed=5)
+    for key in (("h1", "points"), ("a2", "assists")):
+        x, y = draws.series(*key), an.series(*key)
+        grp = pd.DataFrame({"x": x, "y": y}).groupby("x")["y"].agg(["min", "max"]).sort_index()
+        # ties in x are broken at random, so compare distinct x values: every y of a larger x is >= every y of a smaller x
+        assert np.all(grp["min"].to_numpy()[1:] >= grp["max"].to_numpy()[:-1] - 1e-9)
+
+
+def test_anchored_combo_is_sum_of_anchored_legs(draws):
+    an = draws.anchored(seed=5)
+    assert np.array_equal(an.series("h1", "pra"), an.series("h1", "points") + an.series("h1", "rebounds") + an.series("h1", "assists"))
+
+
+def test_garbage_time_minutes_starters_lose_bench_gains():
+    g = _game()
+    g.players.append(_player("h6", "home", 15, 5, 2, 1, 0.5))
+    d = simulate_game(g, n=6000, seed=9)
+    ab = np.abs(d.series("GAME", "margin"))
+    star, bench = d.series("h1", "minutes"), d.series("h6", "minutes")
+    assert star[ab >= 20].mean() < star[ab < 5].mean() - 0.5
+    assert bench[ab >= 20].mean() > bench[ab < 5].mean() - 1.0            # a deep-bench player does not lose what the starters lose
+    # and the minutes anchor to the analytic means overall
+    assert abs(star.mean() - 35.0) < 0.2
+
+
+def test_pace_links_both_teams_and_the_total(draws):
+    """A high-total game lifts everybody: both teams' points and a player's points are positively tied to the total."""
+    assert draws.corr(("GAME", "home_points"), ("GAME", "away_points")) > 0.1
+    assert draws.corr(("h1", "points"), ("GAME", "total")) > 0.1
+    assert draws.corr(("a1", "rebounds"), ("GAME", "total")) > -0.2
+
+
+def test_within_player_dependence_is_positive(draws):
+    assert draws.corr(("h1", "points"), ("h1", "assists")) > 0.0
+    assert draws.corr(("h2", "points"), ("h2", "threes")) > 0.4
+
+
+def test_teammates_compete_for_one_pie(draws):
+    """Teammates share a fixed team total, so their points are less dependent than opposing players' points."""
+    assert draws.corr(("h1", "points"), ("h2", "points")) < draws.corr(("h1", "points"), ("a1", "points"))
+
+
+def test_joint_api_identities(draws):
+    a, b = ("h1", "points", 26.5), ("h2", "points", 21.5)
+    j = draws.joint(a, b)
+    assert j["p_joint"] <= min(j["p_a"], j["p_b"]) + 1e-12
+    assert j["p_joint"] >= max(0.0, j["p_a"] + j["p_b"] - 1.0) - 1e-12
+    assert math.isclose(j["p_indep"], j["p_a"] * j["p_b"])
+    assert j["se"] > 0 and j["n"] == N
+    same = draws.joint(a, a)
+    assert math.isclose(same["p_joint"], same["p_a"])
+    assert math.isclose(draws.joint(a, ("h1", "points", 26.5, "under"))["p_joint"], 0.0, abs_tol=1e-12)
+    # an over leg and its under leg partition (half-point line): P(over) + P(under) = 1
+    assert math.isclose(draws.p_over("h1", "points", 26.5) + draws.p_under("h1", "points", 26.5), 1.0)
+    assert math.isclose(draws.joint_all([a, b, ("a1", "assists", 4.5)]), draws.joint_all([("a1", "assists", 4.5), b, a]))
+    # game-level legs
+    g = draws.joint(("h1", "pra", 38.5), ("GAME", "total", 218.5))
+    assert 0.0 <= g["p_joint"] <= 1.0
+
+
+def test_unknown_series_and_bad_inputs():
+    with pytest.raises(KeyError):
+        simulate_game(_game(), n=500, seed=1).series("nobody", "points")
+    g = _game()
+    g.players[0].team = "visitor"
+    with pytest.raises(ValueError):
+        simulate_game(g, n=500, seed=1)
+    g2 = _game()
+    del g2.players[0].marginals["rebounds"]
+    with pytest.raises(ValueError):
+        simulate_game(g2, n=500, seed=1)
+    with pytest.raises(ValueError):
+        simulate_game(_game(), n=500, seed=1, marginals="bogus")
+
+
+def test_player_without_threes_has_no_threes_series_and_points_still_work():
+    g = _game()
+    del g.players[2].marginals["threes"]
+    d = simulate_game(g, n=1500, seed=2)
+    with pytest.raises(KeyError):
+        d.series("h3", "threes")
+    assert abs(d.series("h3", "points").mean() - 15.0) < 1.0
+
+
+def test_conflicting_margin_input_stays_feasible():
+    """A margin that disagrees wildly with the players' own means must not break the pies (rest bucket floored, no NaN)."""
+    d = simulate_game(_game(mu_margin=-14.0), n=1500, seed=4)
+    for key in (("h1", "points"), ("a1", "rebounds")):
+        assert np.isfinite(d.series(*key)).all()
+    assert abs(d.series("h1", "points").mean() - 27.0) < 1.5
+
+
+def test_marginal_p_over_matches_the_board_function():
+    from ev import daily_projections as DP
+    ctx = DP.StatContext(alpha=0.25, cv=0.4)
+    m = Marginal("normal", 21.3, 8.1)
+    assert math.isclose(m.p_over(19.5), DP.p_over("normal", 21.3, 19.5, ctx, sd=8.1))
+    nb = _nb(5.2, 0.31)
+    assert math.isclose(nb.p_over(4.5), DP.p_over("negbin", 5.2, 4.5, ctx, alpha=0.31))
+
+
+def test_game_from_dict_and_cli(tmp_path, capsys):
+    spec = {"game_key": "cli:1", "mu_margin": 1.5, "players": [
+        {"name": f"{s}{i}", "team": t, "minutes": 34 - 3 * i,
+         "marginals": {"points": {"family": "normal", "mu": 24 - 3 * i, "sd": 8}, "rebounds": {"family": "negbin", "mu": 6 - i, "alpha": 0.2},
+                       "assists": {"family": "negbin", "mu": 5 - i, "alpha": 0.3}}}
+        for s, t in (("h", "home"), ("a", "away")) for i in range(4)]}
+    gi = game_from_dict(spec)
+    assert len(gi.players) == 8 and gi.players[0].marginals["points"].sd == 8
+    path = tmp_path / "game.json"
+    path.write_text(json.dumps(spec))
+    rc = main(["--game", str(path), "--n", "1500", "--seed", "3", "--prop", "h0:pra:35.5", "--joint", "h0:points:23.5+a0:points:23.5",
+               "--marginals", "anchored"])
+    assert rc == 0
+    out = json.loads(capsys.readouterr().out)
+    assert out["validated"] is False and out["marginals"] == "anchored"
+    assert 0.0 < out["props"][0]["p_over"] < 1.0
+    assert 0.0 <= out["joint"][0]["p_joint"] <= 1.0
+
+
+def test_committed_params_cover_what_the_simulator_reads():
+    p = load_params()
+    for k in ("game", "team", "minutes", "rest"):
+        assert k in p
+    assert p["fit_through_season_year"] <= 2023, "structural constants must be fitted before the held-out seasons"
+    assert set(p["team"]["rebounds"]) >= {"b_pace", "b_points", "b_opp_points", "resid_sd"}
+    mins = p["minutes"]
+    assert len(mins["mean_ratio"]) == len(mins["mpg_bins"]) - 1 and len(mins["resid_quantiles"][0]) == len(mins["qgrid"])
+
+
+# ------------------------------------------------------------------------------------------------ the fitter on a synthetic master
+def _synthetic_masters(n_days=70, seed=1):
+    rng = np.random.default_rng(seed)
+    teams = ["AAA", "BBB", "CCC", "DDD"]
+    prow, trow = [], []
+    gid = 0
+    for d in range(n_days):
+        day = (pd.Timestamp("2022-11-01") + pd.Timedelta(days=d)).date().isoformat()
+        order = list(rng.permutation(teams))
+        for a, h in ((order[0], order[1]), (order[2], order[3])):
+            gid += 1
+            tot = {}
+            for t in (a, h):
+                pts = 0
+                for k in range(9):
+                    mins = max(34 - 3.2 * k + rng.normal(0, 3), 2.0)
+                    p = max(int(rng.normal(24 - 2.4 * k, 6)), 0)
+                    pts += p
+                    prow.append({"game_id": f"g{gid}", "season_year": 2022, "season_type": "Regular Season", "date": day, "team_abbr": t,
+                                 "player_id": f"{t}{k}", "played": True, "minutes": f"{int(mins)}:00", "points": p,
+                                 "rebounds": int(rng.poisson(5)), "assists": int(rng.poisson(3)), "three_points_made": int(rng.poisson(1.5)),
+                                 "turnovers": int(rng.poisson(1.5))})
+                tot[t] = pts
+            for t, o in ((a, h), (h, a)):
+                trow.append({"game_id": f"g{gid}", "season_year": 2022, "season_type": "Regular Season", "date": day, "team_abbr": t,
+                             "is_home": t == h, "points": tot[t], "three_points_made": 12, "assists": 25, "rebounds_offensive": 10,
+                             "field_goals_attempted": 88, "free_throws_attempted": 22, "turnovers": 13})
+    return pd.DataFrame(prow), pd.DataFrame(trow)
+
+
+def test_fit_runs_on_a_synthetic_master_and_respects_the_cutoff():
+    pm, tm = _synthetic_masters()
+    params = FIT.fit(pm, tm, fit_through=2022)
+    assert params["fit_through_season_year"] == 2022
+    assert params["game"]["n_games"] > 50
+    assert 0.0 < params["rest"]["points"] < 1.0
+    m = params["minutes"]
+    assert all(np.isfinite(np.array(row)).all() for row in m["mean_ratio"])
+    # nothing at or after the cutoff may enter the fit: a cutoff before every game leaves nothing to fit
+    with pytest.raises(Exception):
+        FIT.fit(pm, tm, fit_through=2021)
+
+
+def test_draws_object_is_plain_data():
+    d = simulate_game(_game(), n=800, seed=1)
+    assert isinstance(d, JointDraws) and d.n == 800
+    assert set(d.players()) == {f"{s}{i}" for s in "ha" for i in range(1, 6)}
+
+
+# ------------------------------------------------------------------------------------------------ evaluation helpers
+def test_pooled_pearson_matches_numpy():
+    from nba.sim import evaluate as EV
+    rng = np.random.default_rng(0)
+    a = rng.normal(size=500)
+    b = 0.4 * a + rng.normal(size=500)
+    games = np.array_split(np.arange(500), 25)
+    m = np.array([[float((a[g] * b[g]).sum()), float(a[g].sum()), float(b[g].sum()), float((a[g] ** 2).sum()),
+                   float((b[g] ** 2).sum()), len(g)] for g in games])
+    assert math.isclose(EV._pearson(m), float(np.corrcoef(a, b)[0, 1]), abs_tol=1e-9)
+    row = EV._corr_row("x", m, m, boot=20, seed=1)
+    assert row["gap"] == 0.0 and row["games"] == 25
+
+
+def test_ece_and_cluster_se_basics():
+    from nba.sim import evaluate as EV
+    p = np.repeat([0.1, 0.5, 0.9], 1000)
+    y = np.concatenate([np.r_[np.ones(100), np.zeros(900)], np.r_[np.ones(500), np.zeros(500)], np.r_[np.ones(900), np.zeros(100)]])
+    assert EV.ece(p, y) < 1e-9
+    assert EV.ece(np.full(10, 0.9), np.zeros(10)) == pytest.approx(0.9)
+    d = np.random.default_rng(2).normal(0.1, 1.0, 400)
+    assert EV.cluster_se(d, np.repeat(np.arange(40), 10)) > 0
```


## PR #187: feat(nhl): skater EV/PP/PK time-on-ice splits from shift charts + walk-forward accuracy check (features OFF)

- URL: https://github.com/lmaynor/mlb-betting/pull/187 | State: OPEN, unmerged | Branch: `feat/nhl-shift-toi-splits` @ 27c6e2fee -> main @ 6d325a67b

### PR body

## What

NHL skater time-on-ice splits (even strength / power play / penalty kill, plus a PP1-vs-PP2 guess) from the official shift charts, with validation and a walk-forward accuracy check. Code + tests + docs only: LOCAL output, no GCS write (`--write-gcs` exists, was not run), no job, no scheduler, serving engine untouched.

- `nhl/data/toi_splits.py`: resumable builder (shift chart + play-by-play strength), raw responses cached under gitignored `data/nhl_toi_cache/`, `--validate`, `--official-from/--official-to` for the NHL's own published EV/PP/SH report.
- `nhl/props/toi_feat.py`: prior-only rolling features (`toi_ev/pp/pk_l10`, `pp_frac_l20`, `pp_share_l10`, `pp1_share_l10`), leakage-tested (scrambling values on/after t leaves features at t unchanged). OFF by default; nothing on a serving path imports it.
- `nhl/props/eval_toi_splits.py`: paired walk-forward (`countmodel.walk_forward`), game-clustered SE, seed-noise control, the repo's adoption bar.
- `docs/analysis/nhl_toi_splits_2026-11-05.md` (+ results JSON), `docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md`, CONTEXT.md s21 entry.

## Results (details and caveats in the analysis doc)

- Validation on 64 real games (37 dev, 27 held-out incl. 4 shootouts, 3 playoff OT): split sums match the box TOI exactly on 99.74% of rows (6 of 2,304 off, in 3 of 64 games, all on the dev sample); within 5 s of the NHL's published EV/PP/SH split on 99.7-100% of rows. PP1/PP2 is a guess with no ground truth (5-man first unit in ~80% of team-games).
- Two real data traps found: the shift chart can list a shift twice (flips a game's PP/PK), and a sixth skater can be on the ice before a too-many-men call.
- Walk-forward accuracy (210,122 skater-games 2022-26, XGBoost research models, accuracy only, no prices): goals and SOG show NO measurable gain; assists/points +0.0004/+0.0006 nats per row (z 4.7/6.3, positive in 5/5 seasons, 6-9x the seed-noise floor, MAE -0.1%): real but tiny, and on shadow models, not the served hierarchical engine. Features stay OFF.
- Full shift backfill estimate: ~9,400 requests, ~3 h (play-by-play from the GCS mirror). The NHL's published report gives ev/pp/pk for all 9,403 games in ~150 requests.

## Tests

`tests/test_nhl_toi_splits.py` (24) + `tests/test_nhl_toi_feat.py` (10), offline. Full suite: 3,436 passed.

## Owner decisions

See section 6 of the analysis doc (worth pursuing a TOI-aware serving experiment for assists/points? scheduling is yours).

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- 27c6e2f docs(nhl): TOI-splits validation + walk-forward accuracy results, solutions note, CONTEXT entry
- 031bc5a feat(nhl): seed-noise control for the TOI-split walk-forward scorer
- 7e5ebfe feat(nhl): prior-only TOI-split rolling features + paired walk-forward accuracy scorer (features OFF by default)
- 899a233 feat(nhl): skater EV/PP/PK time-on-ice splits builder from shift charts (resumable, local output, offline tests)

### Diffstat

```
.gitignore                                         |    4 +
 CONTEXT.md                                         |   11 +
 docs/analysis/nhl_toi_splits_2026-11-05.md         |  121 +++
 .../nhl_toi_splits_2026-11-05_results.json         | 1110 ++++++++++++++++++++
 .../nhl-boxscore-has-no-power-play-points.md       |    2 +-
 .../nhl-shiftcharts-and-official-toi-split.md      |   35 +
 nhl/data/toi_splits.py                             |  665 ++++++++++++
 nhl/props/eval_toi_splits.py                       |  213 ++++
 nhl/props/toi_feat.py                              |   57 +
 tests/test_nhl_toi_feat.py                         |  133 +++
 tests/test_nhl_toi_splits.py                       |  382 +++++++
 11 files changed, 2732 insertions(+), 1 deletion(-)
```

### Diff (1-line context)

#### .gitignore (+4/-0)

```diff
diff --git a/.gitignore b/.gitignore
index 5970bf8..01ca38f 100644
--- a/.gitignore
+++ b/.gitignore
@@ -69,2 +69,6 @@ AuxData/
 data/kalshi_rfq/
+
+# NHL TOI-split builder: raw API cache + local output (nhl/data/toi_splits.py); the data lake is GCS
+data/nhl_toi_cache/
+data/nhl_toi_splits/
 EV_Alerts/
```

#### CONTEXT.md (+11/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 3b457df..628ecf4 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -4326,2 +4326,13 @@ are PAUSED by the user's decision, so the alerts sweep idles until banking is re
   `python -m nhl.props.paper_track report`. Flip criteria in the analysis doc. Only saves has positive ROI (regime-dependent, UNDETERMINED); skater markets carry information but not money.
+- **NHL skater TOI splits (2026-11-05, branch `feat/nhl-shift-toi-splits`, code + tests only, NOT deployed; local output, nothing written to GCS):**
+  `nhl/data/toi_splits.py` builds per-(game, player) `toi_ev / toi_ev5 / toi_pp / toi_pk`, `pp_share` and a `pp_unit_guess` (1 / 2 / 0) from the shift chart
+  (`api.nhle.com/stats/rest/en/shiftcharts`, 1 request per game; play-by-play from the `NHL/raw/pbp` mirror via `--pbp-from-gcs`): per-second effective skater
+  counts (same pulled-goalie rule as `powerplay.py`), pinned to the pbp strength between events that agree. Resumable, raw cache under gitignored `data/nhl_toi_cache/`,
+  output `data/nhl_toi_splits/`, `--write-gcs` is the only bucket write (NOT run). Validated on 64 real games: split sums vs box TOI exact on 99.74% of rows (0.26% off,
+  3 of 64 games), within 5 s of the NHL's own published EV/PP/SH split on 99.7-100%; PP1/PP2 is a guess with no ground truth (5-man first unit in ~80% of team-games).
+  The NHL PUBLISHES the split directly (`skater/timeonice?isGame=true`, 10,000-row cap, date windows; ~150 requests for 2019-2026) -- see
+  `docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md` (also: duplicate shift rows flip a game's PP/PK split). Full shift backfill = ~9,400 requests, ~3 h.
+  `nhl/props/toi_feat.py` (prior-only rolling features, leakage-tested) + `nhl/props/eval_toi_splits.py` (paired walk-forward, game-clustered SE, seed-noise control).
+  Result (210,122 skater-games 2022-26, XGBoost research models, accuracy only): goals and SOG NO measurable gain; assists/points +0.0004/+0.0006 nats per row (z 4.7/6.3,
+  5/5 seasons, MAE -0.1%) -- real but tiny, on shadow models, NOT the served hierarchical engine. Features stay OFF, serving engine untouched; `docs/analysis/nhl_toi_splits_2026-11-05.md`.
```

#### docs/analysis/nhl_toi_splits_2026-11-05.md (+121/-0)

```diff
diff --git a/docs/analysis/nhl_toi_splits_2026-11-05.md b/docs/analysis/nhl_toi_splits_2026-11-05.md
new file mode 100644
index 0000000..e2319a7
--- /dev/null
+++ b/docs/analysis/nhl_toi_splits_2026-11-05.md
@@ -0,0 +1,121 @@
+# NHL skater time-on-ice splits (EV / PP / PK, PP1 vs PP2): builder, validation, and a walk-forward accuracy check (2026-11-05)
+
+Code: `nhl/data/toi_splits.py` (builder + validation), `nhl/props/toi_feat.py` (prior-only rolling features),
+`nhl/props/eval_toi_splits.py` (paired walk-forward scorer). Raw numbers: `nhl_toi_splits_2026-11-05_results.json`.
+Gotchas: `docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md`.
+
+Status: code + tests only. LOCAL output, nothing written to GCS (`--write-gcs` exists and was not run), no job, no scheduler, serving
+engine untouched. Every output is UNVALIDATED for betting purposes; the check below is ACCURACY only (no price, no edge).
+
+## 1. What the repo already had
+
+The boxscore has ONE total `toi` per skater and `powerPlayGoals`; `nhl/data/powerplay.py` derives power-play POINTS from play-by-play
+goals. Power-play TOI, PP1/PP2 deployment and even-strength vs power-play splits were listed as "still not available" in
+`docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md`. No new masters existed under `NHL/` for them. Nothing here
+duplicates that work: it adds TIME by game state and the unit guess.
+
+## 2. The builder
+
+Per game: one `api.nhle.com/stats/rest/en/shiftcharts` request (typeCode 517 rows are shifts) plus the play-by-play, which is already
+mirrored at `NHL/raw/pbp/<id>.json.gz` (`--pbp-from-gcs`; rosterSpots tell goalies from skaters, situationCode gives the strength at
+each event). Per second of game clock: skaters on the ice per team from the shifts, a rolling median (5 s) over line-change flicker,
+effective skaters = skaters minus one when no goalie is on the ice (the same pulled-goalie rule as `powerplay.goal_is_power_play`),
+then own > opp = power play, own < opp = penalty kill, equal = even strength (`toi_ev`; `toi_ev5` is the strict 5v5 subset). Two
+cleanups were needed and both come from real games: exact duplicate shift rows are merged (they invent a sixth skater), and every
+stretch between two play-by-play events that record the SAME strength is pinned to it (a too-many-men sixth skater is on the ice
+before the call; the ledger does not count it).
+
+Output per (game, player): `toi_total toi_ev toi_ev5 toi_pp toi_pk n_shifts team_pp_s team_pk_s pp_share pp_unit_guess`.
+`pp_share` = his power-play seconds / the seconds his team was on the power play; `pp_unit_guess` = 1 if the share is >= 0.5, 2 if it is
+smaller (and he had >= 10 s), else 0. Resumable (a game already in the output is skipped, 404s are recorded not retried), raw responses
+cached under the gitignored `data/nhl_toi_cache/`, default delay 1.0 s, 429s honour Retry-After (the existing `NhlClient`).
+
+## 3. Validation
+
+Two real samples: a DEV sample (37 games, 8 dates 2021-12 to 2025-02, 1,332 skater-games; the cleanups above were found on it) and a
+HELD-OUT sample (27 games drawn with a fixed seed after the rules were frozen: 20 random 2021-26 games, 4 shootout games, 3 playoff
+overtime games; 972 skater-games). 64 shift-chart requests in total.
+
+| check | dev (37 games) | held-out (27 games) |
+|---|---|---|
+| split sum (ev+pp+pk) == box score TOI, exact | 99.55% of rows (6 rows off, max 60 s, in 3 games) | 100.0% |
+| rows more than 5 s off the box TOI | 0.45% | 0.0% |
+| shift-count strength == play-by-play strength at event times (before pinning) | 99.63% exact counts, 99.69% same PP/EV/PK direction | 99.80% / 99.93% |
+| vs the NHL's published EV time: within 5 s / mean abs error | 99.55% / 0.16 s | 100% / 0.01 s |
+| vs the NHL's published PP time: within 5 s / mean abs error | 100% / 0.012 s | 100% / 0.005 s |
+| vs the NHL's published PK time: within 5 s / mean abs error | 100% / 0.012 s | 100% / 0.004 s |
+
+The mismatch rate, honestly: **6 of 2,304 rows (0.26%) and 3 of 64 games (4.7%)** have a shift-chart total that disagrees with the
+box TOI (all 3 are in the dev sample; the published split agrees with the box there, so the chart is the odd one out). The three parts
+always sum to the shift total by construction; the real test is the chart vs the box, and vs the NHL's independent published split.
+Caveat: 64 games is a small sample, shootout / OT / playoff coverage is thin (4 shootout games, 3 playoff-OT games, 6 regular-season OT games), and the pinning rule trusts the play-by-play
+strength, which would be wrong in a game whose situationCodes are wrong (none seen).
+
+PP1 vs PP2 is a GUESS and cannot be validated against ground truth (the league publishes no unit labels). The structural check: among
+team-games with >= 90 s on the power play, exactly 5 players are labelled PP1 in 78% (dev, 69 team-games) / 82% (held-out, 51), and
+4-6 in 93% / 88%. A real first unit is 3F + 2D, so most games look like one; short power plays and 5-on-3s blur it.
+
+## 4. Walk-forward accuracy: do the features help? (accuracy only)
+
+Setup. `nhl.props.countmodel.walk_forward` (XGBoost count:poisson + NegBin dispersion, refit every 4 months, every row scored by a model
+that never saw its date), test period 2022-10-01 to 2026-11-03 = 210,122 skater-games (2022-23 .. 2025-26 plus 8,855 rows of 2026-27).
+`base` = the 36 `nhl.props.xgfeat.SKATER_FEATURES` (the current research set, incl. xG-based rates and `toi_l10`); `toi` = base + 6
+prior-only features (`toi_ev_l10 toi_pp_l10 toi_pk_l10 pp_frac_l20 pp_share_l10 pp1_share_l10`; coverage of the test rows 99.3-99.8%).
+Same rows, same schedule, paired. Standard errors cluster by game. `control` = the base features refit with another xgboost seed: what a
+change carrying NO information scores. The TOI inputs for this run are the NHL's own published per-game split for all 9,403 games
+(`--official-from`, 140 date-window requests), NOT the shift-derived table: the validation above shows the two agree to the second on
+the validated rows (and the cheap table's team-PP-time estimate has corr 0.9997 with the exact one, with identical `pp_unit_guess` on all
+1,332 dev rows), and a shift backfill of 9,403 games was not the sample the owner asked for.
+
+| stat | log score base -> toi | gain per row (SE) | z | MAE base -> toi | seasons gain > 0 | noise floor (control gain) |
+|---|---|---|---|---|---|---|
+| goals | -0.4487 -> -0.4487 | +0.00004 (0.00004) | 1.18 | 0.2689 -> 0.2694 (+0.16%) | 3/5 | -0.00006 |
+| assists | -0.6397 -> -0.6393 | +0.00041 (0.00009) | 4.67 | 0.4021 -> 0.4016 (-0.11%) | 5/5 | -0.00001 |
+| points | -0.8335 -> -0.8328 | +0.00063 (0.00010) | 6.29 | 0.5250 -> 0.5245 (-0.09%) | 5/5 | +0.00004 |
+| sog | -1.5640 -> -1.5639 | +0.00006 (0.00006) | 1.15 | 1.0463 -> 1.0463 (0.00%) | 4/5 | -0.00007 |
+
+Bar (the repo's, `docs/solutions/conventions/nfl-projection-engine-changes-need-walkforward-evidence.md`, Bonferroni over the 4 stats):
+paired log-score gain >= 2.50 SE, MAE agrees, gain positive in most test seasons. Per-season tables are in the results JSON.
+
+Reading it:
+- **Goals and SOG: no measurable gain.** Gains are inside the seed-noise floor (|control| up to 0.00007).
+- **Assists and points: a real but very small gain.** +0.0004 / +0.0006 nats per skater-game (0.06-0.08% of the log score; MAE -0.1%),
+  positive in every test season, 6-9x the seed-noise floor, z 4.7 / 6.3. They clear the statistical bar on the research XGBoost models.
+  For scale: the hierarchical engine's own gain on the same stats was +0.004 (assists) and +0.006 (points) log score (nhl_hierarchical_engine_2026-11-01.md).
+  A plausible mechanism (not tested): trailing PP time and unit share say who will be on the ice for the power play, where assists and points concentrate.
+- **Not adopted.** The repo rule is to measure the SERVING code, and the serving engine is the hierarchical empirical-Bayes projection
+  (`nhl/props/hierarchical.py`), not these XGBoost models (which are shadow-only: `NHL_TRAINED_PROPS` is OFF, no money has been tied to them).
+  A TOI-aware serving change would need its own serving-function replay. The features stay OFF everywhere (nothing outside the tests and
+  `eval_toi_splits` imports `toi_feat`), the engine id is unchanged.
+- No price was looked at: this says nothing about edge. The earlier market work (nhl_engine_vs_market_2026-11-01.md) found the engine adds no information beyond the
+  market on goals/assists/points (blend c <= 0.06); whether a 0.1% MAE gain changes that is untested.
+
+## 5. Cost of a full backfill (follow-up for the owner)
+
+- Shift-derived table (needs PP1/PP2 EXACT team PP time and the per-second timeline): one shiftchart request per game, play-by-play from the
+  existing GCS mirror (0 requests). 9,403 regular-season + playoff games in the masters (2019-20 .. 2026-27 to date) = **9,403 requests**;
+  measured 1.16 s per game at `--delay 1.0` -> about **3 hours** single-threaded; raw cache about 17 KB gzipped per game = about 160 MB.
+  Without `--pbp-from-gcs` add 9,403 play-by-play requests (~6 hours total).
+- Official published split: **~150 requests, ~5 minutes** (14-day windows, 1.5 s delay), then ~1 request per game day nightly. It gives
+  ev/pp/pk TOI and, with the team-PP estimate in `official_as_splits`, the same `pp_unit_guess` on the dev sample. It does not give the
+  per-second state, so no shift-level work (line combos, PP unit membership by name).
+- Requests made for this PR: about 230 (64 shift charts, 148 official-report windows/days, a handful of endpoint probes), none in parallel.
+
+## 6. Decisions for the owner
+
+1. Is a +0.0004..0.0006 nats / -0.1% MAE gain on assists and points worth a serving-engine experiment? If yes, the cheap route is the
+   official report (150 requests + a nightly day), not 9,403 shift charts; the shift builder is only needed for per-second work.
+2. If yes, the next step is an `empirical_ewm`/hierarchical serving replay (not these XGBoost models) with a pre-registered bar.
+3. Scheduling a nightly job (and any GCS write via `--write-gcs`) is yours; nothing here is deployed.
+
+## Reproduce
+
+```bash
+gcloud storage cp "gs://<bucket>/NHL/*.csv" <dir>/NHL/ ; gcloud storage cp "gs://<bucket>/NHL/shots/*.csv" <dir>/NHL/shots/   # NOT gsutil -m
+PYTHONPATH=. python -m nhl.xg.build --data-dir <dir> --out-dir <xg> --no-save-models
+PYTHONPATH=. python -m nhl.data.toi_splits --official-from 2019-09-25 --official-to 2026-11-03 --out-dir <off>      # in season chunks, ~150 requests
+PYTHONPATH=. python -m nhl.props.eval_toi_splits --data-dir <dir> --xg-dir <xg> --splits <off>/official_toi.csv --out-dir <eval> --control --json r.json --markdown r.md   # ~1 h
+PYTHONPATH=. python -m nhl.data.toi_splits --data-dir <dir> --dates 2024-11-20 --max-per-date 5 --pbp-from-gcs --out-dir <sample>   # shift builder sample
+PYTHONPATH=. python -m nhl.data.toi_splits --validate --out-dir <sample> --data-dir <dir> --official-csv <off>/official_toi.csv
+python -m pytest tests/test_nhl_toi_splits.py tests/test_nhl_toi_feat.py
+```
```

#### docs/analysis/nhl_toi_splits_2026-11-05_results.json (+1110/-0)

```diff
diff --git a/docs/analysis/nhl_toi_splits_2026-11-05_results.json b/docs/analysis/nhl_toi_splits_2026-11-05_results.json
new file mode 100644
index 0000000..e36a472
--- /dev/null
+++ b/docs/analysis/nhl_toi_splits_2026-11-05_results.json
@@ -0,0 +1,1110 @@
+{
+ "test_from": "2022-10-01",
+ "splits": "official_toi.csv (NHL published EV/PP/SH report, 9,403 games 2019-10-02..2026-11-03, 338,414 skater-games)",
+ "n_splits_rows": 338414,
+ "toi_feature_coverage_test_rows": {
+  "toi_ev_l10": 0.9977298902542333,
+  "toi_pp_l10": 0.9977298902542333,
+  "toi_pk_l10": 0.9977298902542333,
+  "pp_frac_l20": 0.9933657589400443,
+  "pp_share_l10": 0.9976680214351662,
+  "pp1_share_l10": 0.9976680214351662
+ },
+ "stats": {
+  "goals": {
+   "overall": {
+    "n": 210122,
+    "log_score_gain": {
+     "mean": 4.4107343754375134e-05,
+     "se": 3.734883243146546e-05,
+     "z": 1.180956428432172
+    },
+    "mae_change": {
+     "mean": 0.0004244325428107165,
+     "se": 2.3733273185624978e-05,
+     "z": 17.88343897999671
+    },
+    "mae_base": 0.2689464252436874,
+    "mae_toi": 0.2693708577864981,
+    "ll_base": -0.44872128712637344,
+    "ll_toi": -0.448677179782619,
+    "mae_rel_change": 0.0015781304489403958
+   },
+   "by_season": [
+    {
+     "season": 2022,
+     "n": 50376,
+     "log_score_gain": {
+      "mean": -6.710082814338097e-05,
+      "se": 9.030147279256609e-05,
+      "z": -0.7430756782618603
+     },
+     "mae_change": {
+      "mean": 0.0013867428582705935,
+      "se": 6.248611280629462e-05,
+      "z": 22.192816867476804
+     },
+     "mae_base": 0.27301464747518156,
+     "mae_toi": 0.2744013903334521,
+     "ll_base": -0.4535279190401385,
+     "ll_toi": -0.4535950198682819,
+     "mae_rel_change": 0.005079371642126462
+    },
+    {
+     "season": 2023,
+     "n": 50389,
+     "log_score_gain": {
+      "mean": -2.7459664800422563e-05,
+      "se": 7.82661588733936e-05,
+      "z": -0.35084978227745134
+     },
+     "mae_change": {
+      "mean": 1.9083962963162504e-05,
+      "se": 4.871862180581678e-05,
+      "z": 0.39171803831453966
+     },
+     "mae_base": 0.27198596830355615,
+     "mae_toi": 0.27200505226651933,
+     "ll_base": -0.4483735848464259,
+     "ll_toi": -0.4484010445112263,
+     "mae_rel_change": 7.016524816405578e-05
+    },
+    {
+     "season": 2024,
+     "n": 50320,
+     "log_score_gain": {
+      "mean": 0.00012161645867777261,
+      "se": 6.409833372743704e-05,
+      "z": 1.8973419682782668
+     },
+     "mae_change": {
+      "mean": 0.0002843889045426903,
+      "se": 3.255928980721696e-05,
+      "z": 8.734493480249494
+     },
+     "mae_base": 0.261379533486081,
+     "mae_toi": 0.2616639223906237,
+     "ll_base": -0.4416642400247994,
+     "ll_toi": -0.4415426235661216,
+     "mae_rel_change": 0.0010880305001303991
+    },
+    {
+     "season": 2025,
+     "n": 50182,
+     "log_score_gain": {
+      "mean": 8.431451177960423e-05,
+      "se": 6.616900574355148e-05,
+      "z": 1.2742296915625202
+     },
+     "mae_change": {
+      "mean": 0.00016348275765886504,
+      "se": 3.27955707010711e-05,
+      "z": 4.9849035758211615
+     },
+     "mae_base": 0.26823654058824203,
+     "mae_toi": 0.26840002334590085,
+     "ll_base": -0.44951968702903,
+     "ll_toi": -0.4494353725172504,
+     "mae_rel_change": 0.00060947236085096
+    },
+    {
+     "season": 2026,
+     "n": 8855,
+     "log_score_gain": {
+      "mean": 0.0004157028370126077,
+      "se": 0.00022079968090327578,
+      "z": 1.882714845021501
+     },
+     "mae_change": {
+      "mean": -0.0004688770975654641,
+      "se": 0.00012127344071558678,
+      "z": -3.86628015828367
+     },
+     "mae_base": 0.27552904824140984,
+     "mae_toi": 0.2750601711438444,
+     "ll_base": -0.4589332337251917,
+     "ll_toi": -0.45851753088817904,
+     "mae_rel_change": -0.0017017338119450498
+    }
+   ],
+   "control": {
+    "overall": {
+     "n": 210122,
+     "log_score_gain": {
+      "mean": -5.979321009109824e-05,
+      "se": 2.689742648124406e-05,
+      "z": -2.223008589048207
+     },
+     "mae_change": {
+      "mean": 0.00010218041838352928,
+      "se": 1.881720405701559e-05,
+      "z": 5.430159447382594
+     },
+     "mae_base": 0.2689464252436874,
+     "mae_toi": 0.2690486056620709,
+     "ll_base": -0.44872128712637344,
+     "ll_toi": -0.44878108033646447,
+     "mae_rel_change": 0.00037992852402068955
+    },
+    "by_season": [
+     {
+      "season": 2022,
+      "n": 50376,
+      "log_score_gain": {
+       "mean": -6.785891465683026e-05,
+       "se": 6.166420165146796e-05,
+       "z": -1.1004588211548643
+      },
+      "mae_change": {
+       "mean": 0.0003326152175060289,
+       "se": 4.3562883548966576e-05,
+       "z": 7.635289274002143
+      },
+      "mae_base": 0.27301464747518156,
+      "mae_toi": 0.2733472626926876,
+      "ll_base": -0.4535279190401385,
+      "ll_toi": -0.45359577795479533,
+      "mae_rel_change": 0.0012183053934360366
+     },
+     {
+      "season": 2023,
+      "n": 50389,
+      "log_score_gain": {
+       "mean": -0.0001965804319322042,
+       "se": 7.401751912659217e-05,
+       "z": -2.6558635611116963
+      },
+      "mae_change": {
+       "mean": 0.00019025738351804828,
+       "se": 5.448586390170286e-05,
+       "z": 3.4918668787428757
+      },
+      "mae_base": 0.27198596830355615,
+      "mae_toi": 0.2721762256870742,
+      "ll_base": -0.4483735848464259,
+      "ll_toi": -0.448570165278358,
+      "mae_rel_change": 0.0006995117604955414
+     },
+     {
+      "season": 2024,
+      "n": 50320,
+      "log_score_gain": {
+       "mean": -1.6925903140062954e-05,
+       "se": 4.13263363716566e-05,
+       "z": -0.40956698865935465
+      },
+      "mae_change": {
+       "mean": -6.891818774867039e-05,
+       "se": 2.555716386181049e-05,
+       "z": -2.6966289421359986
+      },
+      "mae_base": 0.261379533486081,
+      "mae_toi": 0.2613106152983323,
+      "ll_base": -0.4416642400247994,
+      "ll_toi": -0.44168116592793943,
+      "mae_rel_change": -0.0002636709417508376
+     },
+     {
+      "season": 2025,
+      "n": 50182,
+      "log_score_gain": {
+       "mean": 2.6029365130605355e-05,
+       "se": 3.703149121475011e-05,
+       "z": 0.702898108522228
+      },
+      "mae_change": {
+       "mean": -1.311078732225648e-05,
+       "se": 2.202302140606176e-05,
+       "z": -0.5953219170303209
+      },
+      "mae_base": 0.26823654058824203,
+      "mae_toi": 0.26822342980091973,
+      "ll_base": -0.44951968702903,
+      "ll_toi": -0.44949365766389937,
+      "mae_rel_change": -4.8877708061501046e-05
+     },
+     {
+      "season": 2026,
+      "n": 8855,
+      "log_score_gain": {
+       "mean": 3.451033581552837e-05,
+       "se": 8.381188852665507e-05,
+       "z": 0.4117594343975783
+      },
+      "mae_change": {
+       "mean": -8.429823677833305e-05,
+       "se": 5.125849371302086e-05,
+       "z": -1.64457108806768
+      },
+      "mae_base": 0.27552904824140984,
+      "mae_toi": 0.27544475000463153,
+      "ll_base": -0.4589332337251917,
+      "ll_toi": -0.45889872338937615,
+      "mae_rel_change": -0.000305950451744863
+     }
+    ]
+   }
+  },
+  "assists": {
+   "overall": {
+    "n": 210122,
+    "log_score_gain": {
+     "mean": 0.00041141722012867985,
+     "se": 8.81320399108186e-05,
+     "z": 4.668191279187407
+    },
+    "mae_change": {
+     "mean": -0.00044269242627485147,
+     "se": 5.3153877973434376e-05,
+     "z": -8.328506651877845
+    },
+    "mae_base": 0.4020582929050508,
+    "mae_toi": 0.401615600478776,
+    "ll_base": -0.6396891668575434,
+    "ll_toi": -0.6392777496374147,
+    "mae_rel_change": -0.0011010652785599095
+   },
+   "by_season": [
+    {
+     "season": 2022,
+     "n": 50376,
+     "log_score_gain": {
+      "mean": 0.000546167591906022,
+      "se": 0.00019025499544989333,
+      "z": 2.8707135421832533
+     },
+     "mae_change": {
+      "mean": -0.0007898402435071169,
+      "se": 0.00011780428413140556,
+      "z": -6.704681831656346
+     },
+     "mae_base": 0.40815296643708665,
+     "mae_toi": 0.4073631261935795,
+     "ll_base": -0.648313446884755,
+     "ll_toi": -0.647767279292849,
+     "mae_rel_change": -0.0019351574249281134
+    },
+    {
+     "season": 2023,
+     "n": 50389,
+     "log_score_gain": {
+      "mean": 0.00029244347595733163,
+      "se": 0.00018655083531224993,
+      "z": 1.5676342347534276
+     },
+     "mae_change": {
+      "mean": -0.0006907996755111745,
+      "se": 0.00011689045016671459,
+      "z": -5.909804218616012
+     },
+     "mae_base": 0.40347150987266167,
+     "mae_toi": 0.4027807101971505,
+     "ll_base": -0.6370791280150278,
+     "ll_toi": -0.6367866845390704,
+     "mae_rel_change": -0.0017121399122559389
+    },
+    {
+     "season": 2024,
+     "n": 50320,
+     "log_score_gain": {
+      "mean": 0.00023657836027881268,
+      "se": 0.00017889462153227088,
+      "z": 1.3224453494044046
+     },
+     "mae_change": {
+      "mean": 0.00021514954039492364,
+      "se": 0.00010427408186305751,
+      "z": 2.0633079337728253
+     },
+     "mae_base": 0.3937866606836952,
+     "mae_toi": 0.39400181022409014,
+     "ll_base": -0.6316375069012379,
+     "ll_toi": -0.631400928540959,
+     "mae_rel_change": 0.0005463606614337646
+    },
+    {
+     "season": 2025,
+     "n": 50182,
+     "log_score_gain": {
+      "mean": 0.0005718720032060342,
+      "se": 0.00016516736019183236,
+      "z": 3.4623790229609406
+     },
+     "mae_change": {
+      "mean": -0.0006225381868618491,
+      "se": 9.416758954804625e-05,
+      "z": -6.61096020244011
+     },
+     "mae_base": 0.4024640002328494,
+     "mae_toi": 0.40184146204598753,
+     "ll_base": -0.640476574482168,
+     "ll_toi": -0.639904702478962,
+     "mae_rel_change": -0.001546817073084017
+    },
+    {
+     "season": 2026,
+     "n": 8855,
+     "log_score_gain": {
+      "mean": 0.00040607930591661935,
+      "se": 0.0004043326191512592,
+      "z": 1.0043199254342294
+     },
+     "mae_change": {
+      "mean": 0.00022497632783190265,
+      "se": 0.00021588393863876008,
+      "z": 1.04211702477949
+     },
+     "mae_base": 0.4040496497231476,
+     "mae_toi": 0.4042746260509795,
+     "ll_base": -0.6467706300045893,
+     "ll_toi": -0.6463645506986727,
+     "mae_rel_change": 0.0005568036700094314
+    }
+   ],
+   "control": {
+    "overall": {
+     "n": 210122,
+     "log_score_gain": {
+      "mean": -1.4106746619514665e-05,
+      "se": 2.9932943340812526e-05,
+      "z": -0.47127829892627393
+     },
+     "mae_change": {
+      "mean": -0.0002652584162283865,
+      "se": 2.253020835381128e-05,
+      "z": -11.7734559779832
+     },
+     "mae_base": 0.4020582929050508,
+     "mae_toi": 0.4017930344888224,
+     "ll_base": -0.6396891668575434,
+     "ll_toi": -0.639703273604163,
+     "mae_rel_change": -0.0006597511378555465
+    },
+    "by_season": [
+     {
+      "season": 2022,
+      "n": 50376,
+      "log_score_gain": {
+       "mean": -3.301947661049144e-05,
+       "se": 7.458758428482575e-05,
+       "z": -0.44269400768364864
+      },
+      "mae_change": {
+       "mean": -0.0007255285456528148,
+       "se": 5.823856008737877e-05,
+       "z": -12.457872319718435
+      },
+      "mae_base": 0.40815296643708665,
+      "mae_toi": 0.4074274378914338,
+      "ll_base": -0.648313446884755,
+      "ll_toi": -0.6483464663613655,
+      "mae_rel_change": -0.0017775897894023451
+     },
+     {
+      "season": 2023,
+      "n": 50389,
+      "log_score_gain": {
+       "mean": 5.617767490611731e-06,
+       "se": 6.200091710195544e-05,
+       "z": 0.09060781280660367
+      },
+      "mae_change": {
+       "mean": -0.00017205346994872802,
+       "se": 4.5668352806330995e-05,
+       "z": -3.7674551275884047
+      },
+      "mae_base": 0.40347150987266167,
+      "mae_toi": 0.4032994564027129,
+      "ll_base": -0.6370791280150278,
+      "ll_toi": -0.6370735102475371,
+      "mae_rel_change": -0.0004264327610220553
+     },
+     {
+      "season": 2024,
+      "n": 50320,
+      "log_score_gain": {
+       "mean": -0.000103559839420747,
+       "se": 5.4797906790859236e-05,
+       "z": -1.8898502786975373
+      },
+      "mae_change": {
+       "mean": -3.4970595591682316e-05,
+       "se": 4.0578365859928396e-05,
+       "z": -0.8618039403655775
+      },
+      "mae_base": 0.3937866606836952,
+      "mae_toi": 0.3937516900881035,
+      "ll_base": -0.6316375069012379,
+      "ll_toi": -0.6317410667406587,
+      "mae_rel_change": -8.880594261617691e-05
+     },
+     {
+      "season": 2025,
+      "n": 50182,
+      "log_score_gain": {
+       "mean": 8.252263341293536e-05,
+       "se": 4.825359955528655e-05,
+       "z": 1.7101860622518965
+      },
+      "mae_change": {
+       "mean": -0.00027432681078141816,
+       "se": 3.276773952364398e-05,
+       "z": -8.37185642859112
+      },
+      "mae_base": 0.4024640002328494,
+      "mae_toi": 0.40218967342206796,
+      "ll_base": -0.640476574482168,
+      "ll_toi": -0.6403940518487552,
+      "mae_rel_change": -0.0006816182580869912
+     },
+     {
+      "season": 2026,
+      "n": 8855,
+      "log_score_gain": {
+       "mean": -5.802846028412344e-05,
+       "se": 0.00016673214278857014,
+       "z": -0.3480340341916449
+      },
+      "mae_change": {
+       "mean": 0.00056557738759099,
+       "se": 0.00010831160966913191,
+       "z": 5.221761446614118
+      },
+      "mae_base": 0.4040496497231476,
+      "mae_toi": 0.4046152271107386,
+      "ll_base": -0.6467706300045893,
+      "ll_toi": -0.6468286584648735,
+      "mae_rel_change": 0.0013997720032141725
+     }
+    ]
+   }
+  },
+  "points": {
+   "overall": {
+    "n": 210122,
+    "log_score_gain": {
+     "mean": 0.0006286556458470397,
+     "se": 9.98876728499405e-05,
+     "z": 6.293625909089483
+    },
+    "mae_change": {
+     "mean": -0.00048127175443319573,
+     "se": 7.303729286155619e-05,
+     "z": -6.589397492394154
+    },
+    "mae_base": 0.524970316153538,
+    "mae_toi": 0.5244890443991048,
+    "ll_base": -0.8334568223432987,
+    "ll_toi": -0.8328281666974515,
+    "mae_rel_change": -0.0009167599378940849
+   },
+   "by_season": [
+    {
+     "season": 2022,
+     "n": 50376,
+     "log_score_gain": {
+      "mean": 0.0007681996966004113,
+      "se": 0.00023196371676700845,
+      "z": 3.3117235199848727
+     },
+     "mae_change": {
+      "mean": 4.301141895447267e-05,
+      "se": 0.00016918575291055357,
+      "z": 0.2542260102552032
+     },
+     "mae_base": 0.5299302587461342,
+     "mae_toi": 0.5299732701650887,
+     "ll_base": -0.8419672167090223,
+     "ll_toi": -0.841199017012422,
+     "mae_rel_change": 8.116430085758353e-05
+    },
+    {
+     "season": 2023,
+     "n": 50389,
+     "log_score_gain": {
+      "mean": 0.0005824757662191021,
+      "se": 0.00019500311931380075,
+      "z": 2.9870074297723255
+     },
+     "mae_change": {
+      "mean": -0.0006534895959853198,
+      "se": 0.0001447843685409171,
+      "z": -4.5135369416667315
+     },
+     "mae_base": 0.5278349934554386,
+     "mae_toi": 0.5271815038594533,
+     "ll_base": -0.8325329565255396,
+     "ll_toi": -0.8319504807593204,
+     "mae_rel_change": -0.001238056597398507
+    },
+    {
+     "season": 2024,
+     "n": 50320,
+     "log_score_gain": {
+      "mean": 0.00035320710785592175,
+      "se": 0.0001981753478039986,
+      "z": 1.7822958898260859
+     },
+     "mae_change": {
+      "mean": -6.487441022653837e-05,
+      "se": 0.0001444872979583454,
+      "z": -0.44899732463154773
+     },
+     "mae_base": 0.515688951788485,
+     "mae_toi": 0.5156240773782584,
+     "ll_base": -0.8227804872742096,
+     "ll_toi": -0.8224272801663536,
+     "mae_rel_change": -0.0001258014351510628
+    },
+    {
+     "season": 2025,
+     "n": 50182,
+     "log_score_gain": {
+      "mean": 0.0007593550581697896,
+      "se": 0.00018942516455472283,
+      "z": 4.00873379181054
+     },
+     "mae_change": {
+      "mean": -0.0011353640820483488,
+      "se": 0.0001366788691294027,
+      "z": -8.306800380192103
+     },
+     "mae_base": 0.5250137761494468,
+     "mae_toi": 0.5238784120673984,
+     "ll_base": -0.8345747023196409,
+     "ll_toi": -0.833815347261471,
+     "mae_rel_change": -0.0021625415058160735
+    },
+    {
+     "season": 2026,
+     "n": 8855,
+     "log_score_gain": {
+      "mean": 0.0009221733619795222,
+      "se": 0.00047085032209659764,
+      "z": 1.9585276226918096
+     },
+     "mae_change": {
+      "mean": -0.0011433674631517261,
+      "se": 0.0003189155832722132,
+      "z": -3.58517276396555
+     },
+     "mae_base": 0.5329485265120553,
+     "mae_toi": 0.5318051590489036,
+     "ll_base": -0.844633420403957,
+     "ll_toi": -0.8437112470419774,
+     "mae_rel_change": -0.0021453618994587975
+    }
+   ],
+   "control": {
+    "overall": {
+     "n": 210122,
+     "log_score_gain": {
+      "mean": 4.1406234504439795e-05,
+      "se": 3.9983236251047296e-05,
+      "z": 1.0355898718267265
+     },
+     "mae_change": {
+      "mean": 1.1350777460757409e-05,
+      "se": 3.3112410317898145e-05,
+      "z": 0.34279526472955096
+     },
+     "mae_base": 0.524970316153538,
+     "mae_toi": 0.5249816669309987,
+     "ll_base": -0.8334568223432987,
+     "ll_toi": -0.8334154161087942,
+     "mae_rel_change": 2.1621751004730072e-05
+    },
+    "by_season": [
+     {
+      "season": 2022,
+      "n": 50376,
+      "log_score_gain": {
+       "mean": 8.964806396630326e-05,
+       "se": 0.00010459075380627958,
+       "z": 0.8571318276599019
+      },
+      "mae_change": {
+       "mean": -0.00015991576204077296,
+       "se": 8.950510264655924e-05,
+       "z": -1.786666428083477
+      },
+      "mae_base": 0.5299302587461342,
+      "mae_toi": 0.5297703429840934,
+      "ll_base": -0.8419672167090223,
+      "ll_toi": -0.841877568645056,
+      "mae_rel_change": -0.0003017675616772131
+     },
+     {
+      "season": 2023,
+      "n": 50389,
+      "log_score_gain": {
+       "mean": -3.146129492892034e-05,
+       "se": 8.20496314629397e-05,
+       "z": -0.3834422454795647
+      },
+      "mae_change": {
+       "mean": 7.10714990726128e-05,
+       "se": 7.330799845441086e-05,
+       "z": 0.9694917412976579
+      },
+      "mae_base": 0.5278349934554386,
+      "mae_toi": 0.5279060649545112,
+      "ll_base": -0.8325329565255396,
+      "ll_toi": -0.8325644178204685,
+      "mae_rel_change": 0.00013464719079592236
+     },
+     {
+      "season": 2024,
+      "n": 50320,
+      "log_score_gain": {
+       "mean": 8.527216876434448e-05,
+       "se": 7.402787231023597e-05,
+       "z": 1.1518927412500244
+      },
+      "mae_change": {
+       "mean": 0.0002143670545686599,
+       "se": 5.46995918876181e-05,
+       "z": 3.9189881893284184
+      },
+      "mae_base": 0.515688951788485,
+      "mae_toi": 0.5159033188430536,
+      "ll_base": -0.8227804872742096,
+      "ll_toi": -0.8226952151054452,
+      "mae_rel_change": 0.0004156906092813717
+     },
+     {
+      "season": 2025,
+      "n": 50182,
+      "log_score_gain": {
+       "mean": 5.034478884930079e-05,
+       "se": 6.313183515019442e-05,
+       "z": 0.7974548613948498
+      },
+      "mae_change": {
+       "mean": -0.00011825332744201085,
+       "se": 4.7011175172415027e-05,
+       "z": -2.5154301505612846
+      },
+      "mae_base": 0.5250137761494468,
+      "mae_toi": 0.5248955228220048,
+      "ll_base": -0.8345747023196409,
+      "ll_toi": -0.8345243575307913,
+      "mae_rel_change": -0.00022523852289990653
+     },
+     {
+      "season": 2026,
+      "n": 8855,
+      "log_score_gain": {
+       "mean": -0.0001183223715311863,
+       "se": 0.00015109676510171853,
+       "z": -0.7830900380397392
+      },
+      "mae_change": {
+       "mean": 0.00022664946529705064,
+       "se": 0.00011912285628997826,
+       "z": 1.9026530454014856
+      },
+      "mae_base": 0.5329485265120553,
+      "mae_toi": 0.5331751759773523,
+      "ll_base": -0.844633420403957,
+      "ll_toi": -0.8447517427754883,
+      "mae_rel_change": 0.00042527458848673483
+     }
+    ]
+   }
+  },
+  "sog": {
+   "overall": {
+    "n": 210122,
+    "log_score_gain": {
+     "mean": 6.358180453877108e-05,
+     "se": 5.537618736498001e-05,
+     "z": 1.1481795256092389
+    },
+    "mae_change": {
+     "mean": -1.8284491394499306e-05,
+     "se": 7.746110239892717e-05,
+     "z": -0.23604739447592143
+    },
+    "mae_base": 1.0463457176628168,
+    "mae_toi": 1.0463274331714223,
+    "ll_base": -1.5639943556600155,
+    "ll_toi": -1.5639307738554769,
+    "mae_rel_change": -1.7474617696522365e-05
+   },
+   "by_season": [
+    {
+     "season": 2022,
+     "n": 50376,
+     "log_score_gain": {
+      "mean": -6.10761535593734e-05,
+      "se": 0.00012450538436537507,
+      "z": -0.49055029925564136
+     },
+     "mae_change": {
+      "mean": 0.0002698921955671124,
+      "se": 0.00017418217768577678,
+      "z": 1.5494822670893214
+     },
+     "mae_base": 1.0781347653554207,
+     "mae_toi": 1.0784046575509878,
+     "ll_base": -1.6017250584212466,
+     "ll_toi": -1.601786134574806,
+     "mae_rel_change": 0.0002503325226490549
+    },
+    {
+     "season": 2023,
+     "n": 50389,
+     "log_score_gain": {
+      "mean": 1.1545384452924908e-05,
+      "se": 0.00011219207636786787,
+      "z": 0.10290730706390187
+     },
+     "mae_change": {
+      "mean": -7.148893252948118e-05,
+      "se": 0.00015626706648782891,
+      "z": -0.45747919978423096
+     },
+     "mae_base": 1.062205931200497,
+     "mae_toi": 1.0621344422679675,
+     "ll_base": -1.5782235159109357,
+     "ll_toi": -1.5782119705264828,
+     "mae_rel_change": -6.730232851237528e-05
+    },
+    {
+     "season": 2024,
+     "n": 50320,
+     "log_score_gain": {
+      "mean": 0.0002597363018260588,
+      "se": 0.00010646583676261993,
+      "z": 2.4396211002894406
+     },
+     "mae_change": {
+      "mean": -0.0002950939813270478,
+      "se": 0.00014958973659246787,
+      "z": -1.972688688736593
+     },
+     "mae_base": 1.029951916120366,
+     "mae_toi": 1.029656822139039,
+     "ll_base": -1.5469719448044186,
+     "ll_toi": -1.5467122085025926,
+     "mae_rel_change": -0.00028651238636334675
+    },
+    {
+     "season": 2025,
+     "n": 50182,
+     "log_score_gain": {
+      "mean": 3.329599848600329e-05,
+      "se": 0.00010775311312761028,
+      "z": 0.30900265913033415
+     },
+     "mae_change": {
+      "mean": 0.00012535621719767805,
+      "se": 0.000150916469819664,
+      "z": 0.8306331134532308
+     },
+     "mae_base": 1.0215076655048498,
+     "mae_toi": 1.0216330217220477,
+     "ll_base": -1.5360497604562768,
+     "ll_toi": -1.536016464457791,
+     "mae_rel_change": 0.00012271686393661163
+    },
+    {
+     "season": 2026,
+     "n": 8855,
+     "log_score_gain": {
+      "mean": 0.00012582240134300615,
+      "se": 0.0002777094298236991,
+      "z": 0.4530721244247384
+     },
+     "mae_change": {
+      "mean": -0.0005959688169952168,
+      "se": 0.00038241168652120965,
+      "z": -1.5584482326278557
+     },
+     "mae_base": 1.009166029406967,
+     "mae_toi": 1.008570060589972,
+     "ll_base": -1.5234713011805399,
+     "ll_toi": -1.5233454787791971,
+     "mae_rel_change": -0.0005905557654822813
+    }
+   ],
+   "control": {
+    "overall": {
+     "n": 210122,
+     "log_score_gain": {
+      "mean": -6.834455644117366e-05,
+      "se": 3.510775716277921e-05,
+      "z": -1.9467081341679005
+     },
+     "mae_change": {
+      "mean": 4.31426003852042e-05,
+      "se": 5.3859452125275946e-05,
+      "z": 0.8010218946315203
+     },
+     "mae_base": 1.0463457176628168,
+     "mae_toi": 1.046388860263202,
+     "ll_base": -1.5639943556600155,
+     "ll_toi": -1.5640627002164567,
+     "mae_rel_change": 4.123168820502343e-05
+    },
+    "by_season": [
+     {
+      "season": 2022,
+      "n": 50376,
+      "log_score_gain": {
+       "mean": -0.00016600147322936556,
+       "se": 8.065578296744855e-05,
+       "z": -2.058147191954745
+      },
+      "mae_change": {
+       "mean": 0.0005884334262787624,
+       "se": 0.00013076251575885794,
+       "z": 4.500016100668372
+      },
+      "mae_base": 1.0781347653554207,
+      "mae_toi": 1.0787231987816996,
+      "ll_base": -1.6017250584212466,
+      "ll_toi": -1.6018910598944758,
+      "mae_rel_change": 0.0005457883793265061
+     },
+     {
+      "season": 2023,
+      "n": 50389,
+      "log_score_gain": {
+       "mean": -7.938456590950723e-05,
+       "se": 6.744436184301521e-05,
+       "z": -1.1770378388972567
+      },
+      "mae_change": {
+       "mean": 0.00023078696546865145,
+       "se": 0.00010239344868542541,
+       "z": 2.2539231604326404
+      },
+      "mae_base": 1.062205931200497,
+      "mae_toi": 1.0624367181659655,
+      "ll_base": -1.5782235159109357,
+      "ll_toi": -1.5783029004768452,
+      "mae_rel_change": 0.0002172713959596173
+     },
+     {
+      "season": 2024,
+      "n": 50320,
+      "log_score_gain": {
+       "mean": -7.337916337137638e-05,
+       "se": 7.634066981036486e-05,
+       "z": -0.9612067008798186
+      },
+      "mae_change": {
+       "mean": -0.0004831888510094917,
+       "se": 0.00011457074573349462,
+       "z": -4.217384184034617
+      },
+      "mae_base": 1.029951916120366,
+      "mae_toi": 1.0294687272693566,
+      "ll_base": -1.5469719448044186,
+      "ll_toi": -1.54704532396779,
+      "mae_rel_change": -0.0004691372902432267
+     },
+     {
+      "season": 2025,
+      "n": 50182,
+      "log_score_gain": {
+       "mean": 8.112861333970152e-05,
+       "se": 6.243960919730603e-05,
+       "z": 1.299313278584739
+      },
+      "mae_change": {
+       "mean": -0.00021416173950101962,
+       "se": 9.049968300154432e-05,
+       "z": -2.366436349808707
+      },
+      "mae_base": 1.0215076655048498,
+      "mae_toi": 1.021293503765349,
+      "ll_base": -1.5360497604562768,
+      "ll_toi": -1.535968631842937,
+      "mae_rel_change": -0.00020965260147609577
+     },
+     {
+      "season": 2026,
+      "n": 8855,
+      "log_score_gain": {
+       "mean": -0.0002684192383151728,
+       "se": 0.0001478967088641197,
+       "z": -1.8149101516639112
+      },
+      "mae_change": {
+       "mean": 0.0003223365541907235,
+       "se": 0.00019392777145865573,
+       "z": 1.6621474674113075
+      },
+      "mae_base": 1.009166029406967,
+      "mae_toi": 1.0094883659611578,
+      "ll_base": -1.5234713011805399,
+      "ll_toi": -1.5237397204188552,
+      "mae_rel_change": 0.0003194088433398079
+     }
+    ]
+   }
+  }
+ },
+ "verdict": {
+  "goals": {
+   "adopt": false,
+   "log_score_z": 1.180956428432172,
+   "z_needed": 2.497705474412374,
+   "mae_improves": false,
+   "seasons_positive": "3/5"
+  },
+  "assists": {
+   "adopt": true,
+   "log_score_z": 4.668191279187407,
+   "z_needed": 2.497705474412374,
+   "mae_improves": true,
+   "seasons_positive": "5/5"
+  },
+  "points": {
+   "adopt": true,
+   "log_score_z": 6.293625909089483,
+   "z_needed": 2.497705474412374,
+   "mae_improves": true,
+   "seasons_positive": "5/5"
+  },
+  "sog": {
+   "adopt": false,
+   "log_score_z": 1.1481795256092389,
+   "z_needed": 2.497705474412374,
+   "mae_improves": true,
+   "seasons_positive": "4/5"
+  }
+ },
+ "validation_dev_sample": {
+  "games_ok": 37,
+  "games_total": 37,
+  "status_counts": {
+   "ok": 37
+  },
+  "pbp_event_agree": 0.9963313710434263,
+  "pbp_state_agree": 0.9969285897107756,
+  "reconcile_vs_box": {
+   "n_rows": 1332,
+   "n_split_rows_without_box": 0,
+   "n_box_rows_without_split": 0,
+   "exact": 0.9954954954954955,
+   "within_2s": 0.9954954954954955,
+   "within_5s": 0.9954954954954955,
+   "over_5s": 0.0045045045045045045,
+   "mean_abs_s": 0.13288288288288289,
+   "max_abs_s": 60.0,
+   "total_vs_box_exact": 0.9954954954954955,
+   "total_vs_box_within_2s": 0.9954954954954955
+  },
+  "pp_unit": {
+   "n_team_games": 69,
+   "share_exactly_5": 0.782608695652174,
+   "share_4_to_6": 0.927536231884058,
+   "dist": {
+    "1": 1,
+    "3": 4,
+    "4": 9,
+    "5": 54,
+    "6": 1
+   }
+  },
+  "n_games": 37,
+  "games_with_shift_total_off_box": 3,
+  "compare_official": {
+   "n_rows": 1332,
+   "ev": {
+    "mean_abs_s": 0.1569069069069069,
+    "median_abs_s": 0.0,
+    "within_5s": 0.9954954954954955,
+    "within_10s": 0.9954954954954955,
+    "mean_signed_s": 0.1569069069069069,
+    "corr": 0.9999455201769166
+   },
+   "pp": {
+    "mean_abs_s": 0.012012012012012012,
+    "median_abs_s": 0.0,
+    "within_5s": 1.0,
+    "within_10s": 1.0,
+    "mean_signed_s": -0.012012012012012012,
+    "corr": 0.999998057074603
+   },
+   "pk": {
+    "mean_abs_s": 0.012012012012012012,
+    "median_abs_s": 0.0,
+    "within_5s": 1.0,
+    "within_10s": 1.0,
+    "mean_signed_s": -0.012012012012012012,
+    "corr": 0.9999969699426825
+   },
+   "official_parts_sum_eq_total": 1.0
+  }
+ },
+ "validation_heldout_sample": {
+  "games_ok": 27,
+  "games_total": 27,
+  "status_counts": {
+   "ok": 27
+  },
+  "pbp_event_agree": 0.997955474784189,
+  "pbp_state_agree": 0.9993184915947296,
+  "reconcile_vs_box": {
+   "n_rows": 972,
+   "n_split_rows_without_box": 0,
+   "n_box_rows_without_split": 0,
+   "exact": 1.0,
+   "within_2s": 1.0,
+   "within_5s": 1.0,
+   "over_5s": 0.0,
+   "mean_abs_s": 0.0,
+   "max_abs_s": 0.0,
+   "total_vs_box_exact": 1.0,
+   "total_vs_box_within_2s": 1.0
+  },
+  "pp_unit": {
+   "n_team_games": 51,
+   "share_exactly_5": 0.8235294117647058,
+   "share_4_to_6": 0.8823529411764706,
+   "dist": {
+    "0": 1,
+    "2": 2,
+    "3": 3,
+    "4": 2,
+    "5": 42,
+    "6": 1
+   }
+  },
+  "n_games": 27,
+  "games_with_shift_total_off_box": 0,
+  "compare_official": {
+   "n_rows": 972,
+   "ev": {
+    "mean_abs_s": 0.009259259259259259,
+    "median_abs_s": 0.0,
+    "within_5s": 1.0,
+    "within_10s": 1.0,
+    "mean_signed_s": -0.009259259259259259,
+    "corr": 0.9999999324442016
+   },
+   "pp": {
+    "mean_abs_s": 0.0051440329218107,
+    "median_abs_s": 0.0,
+    "within_5s": 1.0,
+    "within_10s": 1.0,
+    "mean_signed_s": 0.0051440329218107,
+    "corr": 0.9999997401564282
+   },
+   "pk": {
+    "mean_abs_s": 0.00411522633744856,
+    "median_abs_s": 0.0,
+    "within_5s": 1.0,
+    "within_10s": 1.0,
+    "mean_signed_s": 0.00411522633744856,
+    "corr": 0.9999996560799919
+   },
+   "official_parts_sum_eq_total": 1.0
+  }
+ }
+}
\ No newline at end of file
```

#### docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md (+1/-1)

```diff
diff --git a/docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md b/docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md
index 7a34552..eff49f3 100644
--- a/docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md
+++ b/docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md
@@ -47,3 +47,3 @@ power-play goal), so do not simplify it. The power-play share of all NHL points
 Power-play TOI, PP1 vs PP2 unit deployment and even-strength / power-play shot splits: the boxscore has total TOI only.
-They would need the shift-chart endpoint. `pp_points` therefore uses trailing PP points shrunk to a position prior, not a
+They would need the shift-chart endpoint (built 2026-11-05: `nhl/data/toi_splits.py`, see `nhl-shiftcharts-and-official-toi-split.md`; the NHL also publishes EV/PP/SH TOI per game). `pp_points` therefore uses trailing PP points shrunk to a position prior, not a
 PP-TOI-share model. BettingPros has no PP-points market in this repo's catalog (`bettingpros_props.SPORTS["NHL"]`), so the
```

#### docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md (+35/-0)

```diff
diff --git a/docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md b/docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md
new file mode 100644
index 0000000..f15b381
--- /dev/null
+++ b/docs/solutions/integration-issues/nhl-shiftcharts-and-official-toi-split.md
@@ -0,0 +1,35 @@
+---
+title: "NHL shift charts: duplicate shift rows flip a game's PP/PK split, and the NHL already publishes EV/PP/SH time on ice"
+module: nhl/data/toi_splits.py, nhl/props/toi_feat.py
+tags: [nhl, nhl-api, shiftcharts, time-on-ice, power-play, penalty-kill, rate-limit]
+problem_type: integration_issue
+category: integration-issues
+date: 2026-11-05
+---
+
+## Two endpoints on api.nhle.com/stats/rest/en (no auth, same per-IP rate limit as api-web.nhle.com)
+
+1. `shiftcharts?cayenneExp=gameId=<id>` -- one row per shift (`typeCode` 517) with `period`, `startTime`/`endTime` as game-clock
+   `MM:SS`, `playerId`, `teamId`; goalies have shifts too (one per period, split when pulled); `typeCode` 505 rows are goal events
+   (`duration` null) and must be dropped. About 17 KB gzipped per game. One request per game.
+2. `skater/timeonice?isGame=true&limit=-1&cayenneExp=gameDate>="A" and gameDate<="B"` -- the NHL's own per-game, per-skater
+   `evTimeOnIce`, `ppTimeOnIce`, `shTimeOnIce`, `timeOnIce` (seconds; ev + pp + sh == total on every row checked). The query is
+   **capped at 10,000 rows** and `start=` paging stops working past it (observed: `total` reports 10000, `limit=10000&start=0&sort=gameId`
+   returned 100 rows and every page from `start=10000` on was empty), so use date windows: 14 days is about 5-6k rows. A whole season is ~25 requests, all of 2019-2026 is ~150.
+
+## The trap in the shift chart
+
+The chart can list the **same shift twice** (identical player, period, start and end). Seen live in game 2024020302 (a 57 s shift
+listed twice): the team then has six skaters on the ice for 57 s, a per-second skater-count timeline reads it as a power play for the
+other side, and a large part of the game's PP/PK seconds come out wrong (in that game, ~680 skater-seconds of phantom power play) while the totals still look plausible. `toi_splits.merge_overlaps` unions
+overlapping shifts per player. The official TOI report and the box score total do not carry the duplicate.
+
+Also: a sixth skater can be on the ice for 20 s before a too-many-men call. Raw on-ice counts call that a power play; the penalty
+ledger does not. `toi_splits.anchor_to_pbp` pins every stretch between two play-by-play events that record the same `situationCode`
+strength to that strength (the same effective-skater rule as `nhl.data.powerplay`: a pulled goalie's extra attacker is not a skater
+edge). On 37 real games this took the share of players within 5 s of the NHL's published PP split from 96.5% to 100%.
+
+## What is already free
+
+Play-by-play for every ingested game is mirrored at `NHL/raw/pbp/<id>.json.gz`, so the builder only needs the shift chart
+(`--pbp-from-gcs`). Numbers and the full-backfill estimate: `docs/analysis/nhl_toi_splits_2026-11-05.md`.
```

#### nhl/data/toi_splits.py (+665/-0)

```diff
diff --git a/nhl/data/toi_splits.py b/nhl/data/toi_splits.py
new file mode 100644
index 0000000..697999f
--- /dev/null
+++ b/nhl/data/toi_splits.py
@@ -0,0 +1,665 @@
+"""NHL skater time-on-ice SPLITS -- even strength / power play / penalty kill (+ a PP1-vs-PP2 guess) from the shift charts.
+
+What the repo already had: the boxscore skater row carries ONE total `toi` (and `powerPlayGoals`); nhl.data.powerplay derives power-play
+POINTS from play-by-play goals. Nothing carried time on ice by game state or PP unit deployment (see
+docs/solutions/integration-issues/nhl-boxscore-has-no-power-play-points.md, "Still not available").
+
+Source A (the builder, what this module is for): the shift chart `https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=<id>`
+(one request per game; typeCode 517 rows are shifts, 505 rows are goal events and are ignored) + the play-by-play
+`api-web.nhle.com/v1/gamecenter/<id>/play-by-play` (rosterSpots give each player's position/team, so goalies are told apart; play-by-play
+is ALREADY mirrored in GCS `NHL/raw/pbp/<id>.json.gz` -- `--pbp-from-gcs` reads it there, so only the shift chart costs a request).
+
+Game state per second of game clock:
+    skaters(team, s)  = skater shifts covering second s   (a shift is the half-open interval [start, end); goalies excluded)
+    goalie_in(team,s) = a goalie shift covers s            (no goalie on ice -> the net is empty, one skater is an extra attacker)
+    eff(team, s)      = skaters - (0 if goalie_in else 1)  -- the SAME effective-skater rule as nhl.data.powerplay.goal_is_power_play
+    own > opp  -> PP for that team's skaters;  own < opp -> PK;  equal -> EV (5v5, 4v4, 3v3 overtime, 6v5 empty-net)
+Raw shift counts flicker at line changes (a one-second overlap or gap), while real penalty states last >= 30 s, so the per-second counts are
+smoothed with a rolling MEDIAN of `SMOOTH_S` seconds before classifying. A player's toi_ev / toi_pp / toi_pk are the seconds of HIS OWN
+shifts that fall in each state. By construction toi_ev + toi_pp + toi_pk == the sum of his shift durations; the validation compares that
+to the box score TOI (`reconcile`), to the strength the play-by-play records at every event (`strength_agreement`), and to the NHL's own
+published split (`compare_official`, the `skater/timeonice` report: `evTimeOnIce`, `ppTimeOnIce`, `shTimeOnIce`).
+
+PP unit: `pp_share` = toi_pp / (seconds the team was on the power play that game). A first-unit player is on the ice for most of a power
+play, a second-unit player for the rest: `pp_unit_guess` = 1 when pp_share >= PP1_SHARE_MIN, 2 when 0 < pp_share < PP1_SHARE_MIN (and at
+least MIN_PP_S seconds), else 0. A GUESS from one game -- short power plays and 5-on-3s blur it; see the analysis doc for how it checks out.
+
+Pure functions except the cache/CLI. Raw responses are cached under a gitignored dir (default data/nhl_toi_cache/), the output is a LOCAL
+CSV (default data/nhl_toi_splits/toi_splits.csv) and the run is resumable (a game already in the output is skipped). GCS is written ONLY
+with --write-gcs. Be gentle: default delay 1.0 s between requests, 429 -> Retry-After (nhl.data.client does this), never parallel.
+
+    PYTHONPATH=. python -m nhl.data.toi_splits --data-dir <dir with NHL/> --dates 2024-11-20,2025-01-14 --max-per-date 8 --pbp-from-gcs
+"""
+from __future__ import annotations
+
+import argparse
+import gzip
+import json
+import logging
+import os
+import re
+import urllib.parse
+from pathlib import Path
+
+import numpy as np
+import pandas as pd
+
+from nhl.data.client import NhlClient
+
+log = logging.getLogger("nhl.data.toi_splits")
+
+STATS_BASE = "https://api.nhle.com/stats/rest/en"
+DEFAULT_CACHE_DIR = "data/nhl_toi_cache"
+DEFAULT_OUT_DIR = "data/nhl_toi_splits"
+GCS_KEY = "NHL/toi_splits/toi_splits.csv"
+
+SMOOTH_S = 5                     # rolling-median window (seconds) over the per-second skater counts
+PERIOD_S = 1200                  # period length on the abs-second axis (regular-season OT is 300 s long but starts at 3600 all the same)
+SHIFT_TYPE = 517                 # shiftcharts typeCode of a real shift (505 = a goal event row)
+PP1_SHARE_MIN = 0.5              # pp_share at or above this -> first unit
+MIN_PP_S = 10                    # fewer seconds of power play than this -> pp_unit_guess 0 (incidental)
+
+OUT_COLS = ["game_id", "player_id", "team", "toi_total", "toi_ev", "toi_ev5", "toi_pp", "toi_pk", "n_shifts",
+            "team_pp_s", "team_pk_s", "pp_share", "pp_unit_guess"]
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# API client + raw cache
+# ---------------------------------------------------------------------------------------------------------------------
+class StatsClient(NhlClient):
+    """api.nhle.com/stats/rest/en -- same retry / 429 / 404 behaviour as the web-API client, a different base URL."""
+
+    def __init__(self, delay: float = 1.0, session=None):
+        super().__init__(base=STATS_BASE, delay=delay, session=session)
+
+    def shiftcharts(self, game_id):
+        return self._get(f"shiftcharts?cayenneExp=gameId={int(game_id)}")
+
+    def official_toi(self, day_from: str, day_to: str | None = None):
+        """The NHL's own per-game skater TOI report (isGame) for games dated day_from..day_to: one row per skater-game with
+        evTimeOnIce / ppTimeOnIce / shTimeOnIce / timeOnIce in seconds. The endpoint caps a query at 10,000 rows (~ a week)."""
+        day_to = day_to or day_from
+        expr = urllib.parse.quote(f'gameDate>="{day_from}" and gameDate<="{day_to}"')
+        return self._get(f"skater/timeonice?isGame=true&limit=-1&cayenneExp={expr}")
+
+
+class RawCache:
+    """gzip-JSON files `<root>/<kind>/<key>.json.gz`. A cached 404 (None) is stored as JSON null so it is not asked again."""
+
+    _MISS = object()
+
+    def __init__(self, root):
+        self.root = Path(root)
+
+    def _path(self, kind: str, key) -> Path:
+        return self.root / kind / f"{key}.json.gz"
+
+    def get(self, kind: str, key):
+        p = self._path(kind, key)
+        if not p.exists():
+            return self._MISS
+        return json.loads(gzip.decompress(p.read_bytes()))
+
+    def put(self, kind: str, key, obj) -> None:
+        p = self._path(kind, key)
+        p.parent.mkdir(parents=True, exist_ok=True)
+        tmp = p.with_suffix(".tmp")
+        tmp.write_bytes(gzip.compress(json.dumps(obj).encode()))
+        os.replace(tmp, p)
+
+    def fetch(self, kind: str, key, loader):
+        """cache hit -> the stored object (possibly None); else `loader()` once and store its answer."""
+        hit = self.get(kind, key)
+        if hit is not self._MISS:
+            return hit
+        obj = loader()
+        self.put(kind, key, obj)
+        return obj
+
+
+def _gcs_pbp(game_id):
+    """Read-only: the play-by-play already mirrored by nhl.data.ingest (None when absent or unreadable)."""
+    from mlb_core import storage
+    from nhl.data.settings import raw_pbp_key
+    try:
+        return json.loads(gzip.decompress(storage.read_bytes(raw_pbp_key(game_id))))
+    except Exception as exc:                                                               # noqa: BLE001
+        log.info("pbp %s not in storage (%s)", game_id, exc)
+        return None
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# parsing
+# ---------------------------------------------------------------------------------------------------------------------
+_CLOCK = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")
+
+
+def parse_clock(s):
+    """'MM:SS' -> seconds; anything else -> None."""
+    m = _CLOCK.match(s) if isinstance(s, str) else None
+    return int(m.group(1)) * 60 + int(m.group(2)) if m else None
+
+
+def shifts_frame(chart: dict | None, shootout_ok: bool = False) -> pd.DataFrame:
+    """Shift chart JSON -> one row per real shift: player_id, team_id, team, period, start, end (seconds on the abs game axis,
+    period p starts at (p-1)*1200). Goal-event rows (typeCode 505), shifts without a start/end and zero-length shifts are dropped."""
+    cols = ["player_id", "team_id", "team", "period", "start", "end"]
+    rows = []
+    for r in (chart or {}).get("data") or []:
+        if r.get("typeCode") != SHIFT_TYPE:
+            continue
+        a, b = parse_clock(r.get("startTime")), parse_clock(r.get("endTime"))
+        per = r.get("period")
+        if a is None or b is None or per is None or b <= a:
+            continue
+        off = (int(per) - 1) * PERIOD_S
+        rows.append((int(r["playerId"]), int(r["teamId"]), r.get("teamAbbrev"), int(per), off + a, off + b))
+    return merge_overlaps(pd.DataFrame(rows, columns=cols))
+
+
+def merge_overlaps(sh: pd.DataFrame) -> pd.DataFrame:
+    """A player cannot be on the ice twice at once, but the chart does carry exact duplicate rows (seen live: game 2024020302 lists one
+    57 s shift twice, which made a team look like it had 6 skaters and flipped a whole game's PP/PK split). Union each player's
+    overlapping or touching-by-overlap shifts (shifts that merely touch, end == next start, stay separate: they are two shifts)."""
+    if sh.empty:
+        return sh
+    out = []
+    for (pid, tid, team), g in sh.sort_values(["player_id", "start", "end"]).groupby(["player_id", "team_id", "team"], sort=False,
+                                                                                      dropna=False):
+        cur_a = cur_b = cur_p = None
+        for a, b, per in zip(g["start"], g["end"], g["period"]):
+            if cur_a is not None and a < cur_b:
+                cur_b = max(cur_b, b)
+                continue
+            if cur_a is not None:
+                out.append((pid, tid, team, cur_p, cur_a, cur_b))
+            cur_a, cur_b, cur_p = a, b, per
+        out.append((pid, tid, team, cur_p, cur_a, cur_b))
+    return pd.DataFrame(out, columns=sh.columns).sort_values(["start", "player_id"]).reset_index(drop=True)
+
+
+def roster_frame(pbp: dict) -> pd.DataFrame:
+    """play-by-play rosterSpots -> player_id, team_id, pos (positionCode: C L R D G)."""
+    rs = (pbp or {}).get("rosterSpots") or []
+    return pd.DataFrame([(int(r["playerId"]), int(r["teamId"]), r.get("positionCode")) for r in rs],
+                        columns=["player_id", "team_id", "pos"])
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# the per-second state timeline
+# ---------------------------------------------------------------------------------------------------------------------
+def _cover(starts: np.ndarray, ends: np.ndarray, n: int) -> np.ndarray:
+    """Number of half-open intervals [start, end) covering each integer second 0..n-1."""
+    d = np.zeros(n + 1, dtype=np.int64)
+    np.add.at(d, starts, 1)
+    np.add.at(d, ends, -1)
+    return np.cumsum(d)[:n]
+
+
+def _median(x: np.ndarray, w: int) -> np.ndarray:
+    """Rolling median, odd window `w`, edge-replicated (w <= 1 -> unchanged)."""
+    if w <= 1 or len(x) == 0:
+        return x.astype(float)
+    w = w + 1 if w % 2 == 0 else w
+    pad = w // 2
+    xp = np.pad(x.astype(float), pad, mode="edge")
+    return np.median(np.lib.stride_tricks.sliding_window_view(xp, w), axis=1)
+
+
+def timeline(shifts: pd.DataFrame, roster: pd.DataFrame, home_id: int, away_id: int, smooth: int = SMOOTH_S) -> dict:
+    """Per-second effective skater counts for both teams -> dict of arrays {n, eff_home, eff_away, sk_home, sk_away, g_home, g_away}.
+    Goalies are the roster spots with pos == 'G'; shift rows of players missing from the roster are skipped (counted in `unknown`)."""
+    pos = dict(zip(roster["player_id"], roster["pos"]))
+    sh = shifts[shifts["player_id"].isin(pos.keys())]
+    unknown = int(len(shifts) - len(sh))
+    n = int(sh["end"].max()) + 1 if len(sh) else 0
+    out = {"n": n, "unknown": unknown}
+    for side, tid in (("home", home_id), ("away", away_id)):
+        t = sh[sh["team_id"] == tid]
+        is_g = t["player_id"].map(pos) == "G"
+        sk, g = t[~is_g], t[is_g]
+        out[f"sk_{side}"] = _median(_cover(sk["start"].to_numpy(), sk["end"].to_numpy(), n), smooth)
+        out[f"g_{side}"] = _cover(g["start"].to_numpy(), g["end"].to_numpy(), n) > 0
+    for side in ("home", "away"):
+        out[f"eff_{side}"] = np.round(out[f"sk_{side}"]).astype(int) - np.where(out[f"g_{side}"], 0, 1)
+    return out
+
+
+def _state_codes(tl: dict, side: str) -> np.ndarray:
+    """+1 power play, 0 even, -1 penalty kill for `side`'s skaters, per second."""
+    own, opp = tl[f"eff_{side}"], tl["eff_away" if side == "home" else "eff_home"]
+    return np.sign(own - opp).astype(int)
+
+
+def split_players(shifts: pd.DataFrame, roster: pd.DataFrame, tl: dict, home_id: int) -> pd.DataFrame:
+    """Per skater: seconds of his own shifts in each state. Columns toi_total toi_ev toi_ev5 toi_pp toi_pk n_shifts + team_id."""
+    pos = dict(zip(roster["player_id"], roster["pos"]))
+    sh = shifts[shifts["player_id"].map(pos).notna() & (shifts["player_id"].map(pos) != "G")]
+    n = tl["n"]
+    cum = {}
+    for side in ("home", "away"):
+        st = _state_codes(tl, side)
+        other = "away" if side == "home" else "home"
+        five = ((tl[f"eff_{side}"] == 5) & (tl[f"eff_{other}"] == 5)).astype(int)
+        cum[side] = {k: np.concatenate([[0], np.cumsum(v)]) for k, v in
+                     (("pp", (st > 0).astype(int)), ("pk", (st < 0).astype(int)), ("ev", (st == 0).astype(int)), ("ev5", five))}
+    rows: dict = {}
+    for pid, tid, a, b in zip(sh["player_id"], sh["team_id"], sh["start"], sh["end"]):
+        a, b = int(min(a, n)), int(min(b, n))
+        c = cum["home" if tid == home_id else "away"]
+        r = rows.setdefault(int(pid), {"team_id": int(tid), "toi_total": 0, "toi_ev": 0, "toi_ev5": 0, "toi_pp": 0, "toi_pk": 0,
+                                       "n_shifts": 0})
+        r["toi_total"] += b - a
+        r["n_shifts"] += 1
+        for k in ("ev", "ev5", "pp", "pk"):
+            r[f"toi_{k}"] += int(c[k][b] - c[k][a])
+    df = pd.DataFrame.from_dict(rows, orient="index")
+    df.index.name = "player_id"
+    return df.reset_index()
+
+
+def add_pp_unit(df: pd.DataFrame, tl: dict, home_id: int, away_id: int) -> pd.DataFrame:
+    """team_pp_s / team_pk_s (seconds the player's team was on the PP / PK), pp_share, pp_unit_guess."""
+    st_home, st_away = _state_codes(tl, "home"), _state_codes(tl, "away")
+    pp_s = {home_id: int((st_home > 0).sum())}
+    pk_s = {home_id: int((st_home < 0).sum())}
+    pp_s[away_id], pk_s[away_id] = int((st_away > 0).sum()), int((st_away < 0).sum())
+    df = df.copy()
+    df["team_pp_s"] = df["team_id"].map(pp_s)
+    df["team_pk_s"] = df["team_id"].map(pk_s)
+    df["pp_share"] = np.where(df["team_pp_s"] > 0, df["toi_pp"] / df["team_pp_s"].where(df["team_pp_s"] > 0), np.nan)
+    df["pp_unit_guess"] = np.select(
+        [(df["toi_pp"] >= MIN_PP_S) & (df["pp_share"] >= PP1_SHARE_MIN), df["toi_pp"] >= MIN_PP_S], [1, 2], default=0)
+    return df
+
+
+def anchor_to_pbp(tl: dict, pbp: dict) -> dict:
+    """Pin the shift-derived state to the play-by-play's recorded state (a COPY of `tl` is returned). Shift counts see things the
+    penalty ledger does not (a sixth skater who is on the ice for 20 s before a too-many-men call, a duplicated or missing shift row),
+    while the play-by-play situationCode is the official strength at every event. Between two consecutive events:
+      * both events record the SAME state S -> every second in between is S (no penalty started or ended unnoticed: a change needs an
+        event, a penalty call, or its expiry, which is followed by the next event only later -- accepted, see the analysis doc);
+      * the states differ (a penalty began/ended in between, possibly two changes: a minor expiring and then a coincident one) -> keep the
+        shift-derived state untouched.
+    Seconds before the first / after the last usable event keep the shift-derived state. Nothing is anchored when no event parses."""
+    n = tl["n"]
+    ev = {}
+    for p in (pbp or {}).get("plays") or []:
+        per = p.get("periodDescriptor") or {}
+        if per.get("periodType") == "SO":
+            continue
+        sc, t = situation_skaters(p.get("situationCode")), parse_clock(p.get("timeInPeriod"))
+        if sc is None or t is None or per.get("number") is None:
+            continue
+        ag, a_sk, h_sk, hg = sc
+        sec = (int(per["number"]) - 1) * PERIOD_S + t
+        if 0 <= sec < n:
+            ev.setdefault(sec, (h_sk - (0 if hg else 1), a_sk - (0 if ag else 1)))
+    out = dict(tl)
+    eh, ea = tl["eff_home"].copy(), tl["eff_away"].copy()
+    secs = sorted(ev)
+    for s0, s1 in zip(secs, secs[1:]):
+        if ev[s0] == ev[s1]:
+            eh[s0:s1], ea[s0:s1] = ev[s0]
+    out["eff_home"], out["eff_away"] = eh, ea
+    return out
+
+
+def build_game(game_id: int, chart: dict | None, pbp: dict | None, smooth: int = SMOOTH_S,
+               anchor: bool = True) -> tuple[pd.DataFrame, dict]:
+    """(rows of OUT_COLS, qa dict) for one game; ({}, {status}) when a source is missing/unusable. Never raises on bad data.
+    anchor=True pins the state to the play-by-play's recorded strength (anchor_to_pbp); False = pure shift-count states."""
+    if not chart or not (chart.get("data") or []):
+        return pd.DataFrame(columns=OUT_COLS), {"game_id": int(game_id), "status": "no_shiftchart"}
+    if not pbp or not pbp.get("rosterSpots"):
+        return pd.DataFrame(columns=OUT_COLS), {"game_id": int(game_id), "status": "no_pbp_roster"}
+    home_id, away_id = int((pbp.get("homeTeam") or {}).get("id", -1)), int((pbp.get("awayTeam") or {}).get("id", -1))
+    sh, ro = shifts_frame(chart), roster_frame(pbp)
+    if sh.empty or home_id < 0 or away_id < 0:
+        return pd.DataFrame(columns=OUT_COLS), {"game_id": int(game_id), "status": "empty_shifts"}
+    gtype = int(pbp.get("gameType") or 2)
+    if gtype == 2:                                      # regular-season shootout (period 5) carries no skater time
+        sh = sh[sh["period"] <= 4]
+    tl_raw = timeline(sh, ro, home_id, away_id, smooth)
+    tl = anchor_to_pbp(tl_raw, pbp) if anchor else tl_raw
+    df = split_players(sh, ro, tl, home_id)
+    df = add_pp_unit(df, tl, home_id, away_id)
+    abbr = sh.drop_duplicates("team_id").set_index("team_id")["team"].to_dict()
+    df["team"] = df["team_id"].map(abbr)
+    df["game_id"] = int(game_id)
+    agree = strength_agreement(tl_raw, pbp)               # agreement of the UNANCHORED shift counts with the play-by-play
+    qa = {"game_id": int(game_id), "status": "ok", "n_players": int(len(df)), "unknown_shift_players": tl["unknown"],
+          "game_seconds": tl["n"], "pbp_events": agree["n"], "pbp_agree": agree["agree"], "pbp_state_agree": agree["state_agree"],
+          "home_pp_s": int((_state_codes(tl, "home") > 0).sum()), "away_pp_s": int((_state_codes(tl, "away") > 0).sum())}
+    return df[OUT_COLS], qa
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# validation helpers
+# ---------------------------------------------------------------------------------------------------------------------
+def situation_skaters(code):
+    """situationCode '1551' -> (away_goalie, away_skaters, home_skaters, home_goalie) ints, or None."""
+    try:
+        s = str(int(code)).zfill(4)
+    except (TypeError, ValueError):
+        return None
+    return tuple(int(c) for c in s) if len(s) == 4 else None
+
+
+def strength_agreement(tl: dict, pbp: dict) -> dict:
+    """Compare the shift-derived state with the state the play-by-play records. For every play with a situationCode (shootout and
+    unparseable plays skipped) take the effective skater counts the code implies (same pulled-goalie rule) and compare with the
+    timeline at the event second: `agree` = both teams' effective counts equal; `state_agree` = same PP/EV/PK direction for the home side.
+    Events within 2 s of a boundary are looked up at the second that agrees best (a goal's situationCode is the PRE-goal state)."""
+    n_ev = agree = state_agree = 0
+    n = tl["n"]
+    for p in (pbp or {}).get("plays") or []:
+        per = p.get("periodDescriptor") or {}
+        if per.get("periodType") == "SO":
+            continue
+        sc, t = situation_skaters(p.get("situationCode")), parse_clock(p.get("timeInPeriod"))
+        if sc is None or t is None or per.get("number") is None:
+            continue
+        ag, a_sk, h_sk, hg = sc
+        eff_a, eff_h = a_sk - (0 if ag else 1), h_sk - (0 if hg else 1)
+        s0 = (int(per["number"]) - 1) * PERIOD_S + t
+        if not (0 <= s0 < n):
+            continue
+        n_ev += 1
+        cand = [s for s in (s0 - 1, s0, s0 + 1) if 0 <= s < n]
+        if any(tl["eff_home"][s] == eff_h and tl["eff_away"][s] == eff_a for s in cand):
+            agree += 1
+        if any(np.sign(tl["eff_home"][s] - tl["eff_away"][s]) == np.sign(eff_h - eff_a) for s in cand):
+            state_agree += 1
+    return {"n": n_ev, "agree": agree, "state_agree": state_agree}
+
+
+def reconcile(splits: pd.DataFrame, box: pd.DataFrame) -> dict:
+    """Do the split sums reconcile with the box score TOI?  `box` = skater master rows (game_id, player_id, toi_sec).
+    Reports, over every split row that has a box row: the share with |splits_sum - box| == 0, <= 2 s, <= 5 s, > 5 s, plus the mean/max
+    absolute difference, the same for toi_total (shift sum) vs box, and the number of split rows with no box row / box rows with
+    TOI > 0 but no split row (skaters whose shifts are missing)."""
+    b = box[["game_id", "player_id", "toi_sec"]].copy()
+    b["game_id"], b["player_id"] = b["game_id"].astype("int64"), b["player_id"].astype("int64")
+    s = splits.copy()
+    s["game_id"], s["player_id"] = s["game_id"].astype("int64"), s["player_id"].astype("int64")
+    s["split_sum"] = s["toi_ev"] + s["toi_pp"] + s["toi_pk"]
+    m = s.merge(b, on=["game_id", "player_id"], how="left")
+    have = m["toi_sec"].notna()
+    d = (m.loc[have, "split_sum"] - m.loc[have, "toi_sec"]).abs()
+    d_tot = (m.loc[have, "toi_total"] - m.loc[have, "toi_sec"]).abs()
+    games = set(s["game_id"].unique())
+    bg = b[b["game_id"].isin(games) & (b["toi_sec"] > 0)]
+    missing = bg.merge(s[["game_id", "player_id"]], on=["game_id", "player_id"], how="left", indicator=True)
+    n = int(len(d))
+
+    def rate(x, lo, hi=None):
+        sel = (x > lo) if hi is None else ((x > lo) & (x <= hi))
+        return float(sel.mean()) if n else float("nan")
+
+    return {"n_rows": n, "n_split_rows_without_box": int((~have).sum()),
+            "n_box_rows_without_split": int((missing["_merge"] == "left_only").sum()),
+            "exact": float((d == 0).mean()) if n else float("nan"), "within_2s": float((d <= 2).mean()) if n else float("nan"),
+            "within_5s": float((d <= 5).mean()) if n else float("nan"), "over_5s": rate(d, 5),
+            "mean_abs_s": float(d.mean()) if n else float("nan"), "max_abs_s": float(d.max()) if n else float("nan"),
+            "total_vs_box_exact": float((d_tot == 0).mean()) if n else float("nan"),
+            "total_vs_box_within_2s": float((d_tot <= 2).mean()) if n else float("nan")}
+
+
+def official_frame(payload: dict | None) -> pd.DataFrame:
+    """skater/timeonice?isGame=true JSON -> game_id, player_id, team, date, off_total, off_ev, off_pp, off_pk (seconds). Only regular-season
+    and playoff games (game id type digits 02 / 03) are kept."""
+    cols = ["game_id", "player_id", "team", "date", "off_total", "off_ev", "off_pp", "off_pk"]
+    rows = (payload or {}).get("data") or []
+    if not rows:
+        return pd.DataFrame(columns=cols)
+    d = pd.DataFrame(rows)
+    d = d[d["gameId"].astype("int64").map(lambda g: int(str(g)[4:6]) in (2, 3))]
+    return pd.DataFrame({"game_id": d["gameId"].astype("int64"), "player_id": d["playerId"].astype("int64"),
+                         "team": d["teamAbbrev"], "date": d["gameDate"], "off_total": d["timeOnIce"], "off_ev": d["evTimeOnIce"],
+                         "off_pp": d["ppTimeOnIce"], "off_pk": d["shTimeOnIce"]}, columns=cols).reset_index(drop=True)
+
+
+def date_windows(first: str, last: str, days: int = 14) -> list:
+    """[(from, to)] inclusive YYYY-MM-DD windows of `days` days covering first..last."""
+    out, a, end = [], pd.Timestamp(first), pd.Timestamp(last)
+    while a <= end:
+        b = min(a + pd.Timedelta(days=days - 1), end)
+        out.append((a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")))
+        a = b + pd.Timedelta(days=1)
+    return out
+
+
+def fetch_official(first: str, last: str, cache: RawCache, client: StatsClient, days: int = 14) -> pd.DataFrame:
+    """The NHL's published per-game skater EV/PP/SH TOI for every game dated first..last, `days`-day windows (about 10 requests a month),
+    cached per window and resumable. The endpoint caps one query at 10,000 rows: a window that comes back with exactly that many is an
+    error, not a result (the window is too wide)."""
+    parts = []
+    for a, b in date_windows(first, last, days):
+        payload = cache.fetch("official", f"{a}_{b}", lambda a=a, b=b: client.official_toi(a, b))
+        n = len((payload or {}).get("data") or [])
+        if n >= 10000:
+            raise RuntimeError(f"official TOI window {a}..{b} returned {n} rows (the endpoint cap): use a narrower window")
+        parts.append(official_frame(payload))
+    out = pd.concat(parts, ignore_index=True) if parts else official_frame(None)
+    return out.drop_duplicates(["game_id", "player_id"]).reset_index(drop=True)
+
+
+def official_as_splits(off: pd.DataFrame) -> pd.DataFrame:
+    """Official frame -> the split table's column names (toi_total / toi_ev / toi_pp / toi_pk), plus an ESTIMATED team_pp_s (the team's
+    summed skater power-play seconds / 5; the shift builder measures it exactly) and pp_share / pp_unit_guess from it. A cheap stand-in
+    for the shift-derived table: ~10 requests a month instead of one per game."""
+    d = off.rename(columns={"off_total": "toi_total", "off_ev": "toi_ev", "off_pp": "toi_pp", "off_pk": "toi_pk"}).copy()
+    d["team_pp_s"] = d.groupby(["game_id", "team"])["toi_pp"].transform("sum") / 5.0
+    d["team_pk_s"] = d.groupby(["game_id", "team"])["toi_pk"].transform("sum") / 5.0
+    d["pp_share"] = np.where(d["team_pp_s"] > 0, d["toi_pp"] / d["team_pp_s"].where(d["team_pp_s"] > 0), np.nan)
+    d["pp_unit_guess"] = np.select([(d["toi_pp"] >= MIN_PP_S) & (d["pp_share"] >= PP1_SHARE_MIN), d["toi_pp"] >= MIN_PP_S], [1, 2], default=0)
+    return d
+
+
+def compare_official(splits: pd.DataFrame, official: pd.DataFrame) -> dict:
+    """Shift-derived split vs the NHL's published split, per state: mean/median absolute difference in seconds, share within 5 s and
+    10 s, and the mean signed difference (ours minus theirs). Also the off-ice check that the NHL's own three parts sum to its total."""
+    m = splits.merge(official, on=["game_id", "player_id"], how="inner")
+    out = {"n_rows": int(len(m))}
+    if not len(m):
+        return out
+    for k in ("ev", "pp", "pk"):
+        d = m[f"toi_{k}"] - m[f"off_{k}"]
+        a = d.abs()
+        out[k] = {"mean_abs_s": float(a.mean()), "median_abs_s": float(a.median()), "within_5s": float((a <= 5).mean()),
+                  "within_10s": float((a <= 10).mean()), "mean_signed_s": float(d.mean()),
+                  "corr": float(np.corrcoef(m[f"toi_{k}"], m[f"off_{k}"])[0, 1]) if m[f"off_{k}"].std() > 0 else float("nan")}
+    out["official_parts_sum_eq_total"] = float(((m["off_ev"] + m["off_pp"] + m["off_pk"]) == m["off_total"]).mean())
+    return out
+
+
+def unit_structure(splits: pd.DataFrame, min_team_pp_s: int = 90) -> dict:
+    """How plausible the PP1/PP2 guess is: among team-games with at least `min_team_pp_s` seconds on the power play, the distribution
+    of the number of pp_unit_guess == 1 skaters (a real first unit is 5: 3 F + 2 D)."""
+    t = splits[splits["team_pp_s"] >= min_team_pp_s]
+    cnt = t[t["pp_unit_guess"] == 1].groupby(["game_id", "team"]).size()
+    all_tg = t.groupby(["game_id", "team"]).size().index
+    cnt = cnt.reindex(all_tg, fill_value=0)
+    return {"n_team_games": int(len(cnt)), "share_exactly_5": float((cnt == 5).mean()) if len(cnt) else float("nan"),
+            "share_4_to_6": float(cnt.between(4, 6).mean()) if len(cnt) else float("nan"),
+            "dist": {int(k): int(v) for k, v in cnt.value_counts().sort_index().items()}}
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# the resumable builder
+# ---------------------------------------------------------------------------------------------------------------------
+def select_games(games: pd.DataFrame, dates=None, seasons=None, day_from=None, day_to=None, max_per_date=None,
+                 limit=None, seed=None, game_types=(2, 3)) -> list:
+    """games master -> ordered list of game ids to process (final regular-season/playoff games only)."""
+    g = games[games["game_type"].isin(game_types)].copy()
+    if "state" in g.columns:
+        g = g[g["state"].isin(["OFF", "FINAL"])]
+    g["date"] = g["date"].astype(str)
+    if dates:
+        g = g[g["date"].isin(set(dates))]
+    if seasons:
+        g = g[g["season_year"].isin({int(s) for s in seasons})]
+    if day_from:
+        g = g[g["date"] >= day_from]
+    if day_to:
+        g = g[g["date"] <= day_to]
+    g = g.sort_values(["date", "game_id"])
+    if max_per_date:
+        g = g.groupby("date", sort=False).head(int(max_per_date))
+    ids = [int(x) for x in g["game_id"]]
+    if limit and len(ids) > int(limit):
+        if seed is not None:
+            rng = np.random.default_rng(int(seed))
+            ids = sorted(int(x) for x in rng.choice(ids, size=int(limit), replace=False))
+        else:
+            ids = ids[: int(limit)]
+    return ids
+
+
+def _read_out(path: Path) -> pd.DataFrame:
+    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=OUT_COLS)
+
+
+def run(game_ids, cache_dir=DEFAULT_CACHE_DIR, out_dir=DEFAULT_OUT_DIR, delay: float = 1.0, pbp_from_gcs: bool = False,
+        client: StatsClient | None = None, web_client: NhlClient | None = None, flush_every: int = 10) -> dict:
+    """Process `game_ids` (skipping any already in `<out_dir>/toi_splits.csv`), caching raw responses; returns a summary dict.
+    Resumable: the output CSV and the per-game QA CSV are rewritten atomically every `flush_every` games and at the end, and a
+    re-run reads them back. A game whose shift chart / play-by-play is missing is logged in the QA CSV with its status (never
+    silently dropped, never filled)."""
+    out, cache = Path(out_dir), RawCache(cache_dir)
+    out.mkdir(parents=True, exist_ok=True)
+    f_out, f_qa = out / "toi_splits.csv", out / "toi_splits_games.csv"
+    done = _read_out(f_out)
+    qa = pd.read_csv(f_qa) if f_qa.exists() else pd.DataFrame()
+    seen = set(done["game_id"].astype("int64")) | (set(qa["game_id"].astype("int64")) if len(qa) else set())
+    todo = [int(g) for g in game_ids if int(g) not in seen]
+    log.info("%d games requested, %d already built, %d to do", len(list(game_ids)), len(seen & {int(g) for g in game_ids}), len(todo))
+    client = client or StatsClient(delay=delay)
+    web = web_client
+    parts, qrows = [done], ([qa] if len(qa) else [])
+
+    def flush():
+        pd.concat(parts, ignore_index=True)[OUT_COLS].to_csv(str(f_out) + ".tmp", index=False)
+        os.replace(str(f_out) + ".tmp", f_out)
+        pd.concat(qrows, ignore_index=True).to_csv(str(f_qa) + ".tmp", index=False)
+        os.replace(str(f_qa) + ".tmp", f_qa)
+
+    for i, gid in enumerate(todo, 1):
+        chart = cache.fetch("shifts", gid, lambda g=gid: client.shiftcharts(g))
+
+        def load_pbp(g=gid):
+            if pbp_from_gcs:
+                p = _gcs_pbp(g)
+                if p is not None:
+                    return p
+            nonlocal web
+            web = web or NhlClient(delay=delay)
+            return web.play_by_play(g)
+
+        pbp = cache.fetch("pbp", gid, load_pbp)
+        df, q = build_game(gid, chart, pbp)
+        parts.append(df)
+        qrows.append(pd.DataFrame([q]))
+        if i % flush_every == 0:
+            flush()
+            log.info("%d/%d games done", i, len(todo))
+    if todo or not f_out.exists():
+        flush()
+    res = pd.read_csv(f_out)
+    q = pd.read_csv(f_qa) if f_qa.exists() else pd.DataFrame()
+    return {"games_built": int(res["game_id"].nunique()), "rows": int(len(res)), "new_games": len(todo),
+            "status_counts": q["status"].value_counts().to_dict() if len(q) else {}, "out": str(f_out)}
+
+
+def write_gcs(out_dir=DEFAULT_OUT_DIR, key: str = GCS_KEY) -> str:
+    """Upload the local output through mlb_core.storage (the ONLY path that writes to the bucket; called only by --write-gcs)."""
+    from mlb_core import storage
+    storage.write_csv(pd.read_csv(Path(out_dir) / "toi_splits.csv"), key)
+    return key
+
+
+def validate(out_dir=DEFAULT_OUT_DIR, data_dir=None, official_csv=None) -> dict:
+    """Validation report for a built output dir: reconciliation with the box score TOI, the shift-vs-play-by-play state agreement (from
+    the per-game QA csv), the PP-unit structure and, when `official_csv` is given, the comparison with the NHL's published split."""
+    out = Path(out_dir)
+    sp, qa = pd.read_csv(out / "toi_splits.csv"), pd.read_csv(out / "toi_splits_games.csv")
+    if data_dir:
+        box = pd.read_csv(os.path.join(data_dir, "NHL", "skater_boxscores_master.csv"), low_memory=False)
+    else:
+        from mlb_core import storage
+        from nhl.data.settings import SKATER_BOX_MASTER
+        box = storage.read_csv(SKATER_BOX_MASTER, low_memory=False)
+    ok = qa[qa["status"] == "ok"]
+    rep = {"games_ok": int(len(ok)), "games_total": int(len(qa)), "status_counts": qa["status"].value_counts().to_dict(),
+           "pbp_event_agree": float(ok["pbp_agree"].sum() / ok["pbp_events"].sum()) if len(ok) else float("nan"),
+           "pbp_state_agree": float(ok["pbp_state_agree"].sum() / ok["pbp_events"].sum()) if len(ok) else float("nan"),
+           "reconcile_vs_box": reconcile(sp, box), "pp_unit": unit_structure(sp)}
+    joined = sp.merge(box[["game_id", "player_id", "toi_sec"]], on=["game_id", "player_id"])
+    rep["n_games"] = int(sp["game_id"].nunique())
+    rep["games_with_shift_total_off_box"] = int(sum(1 for _, d in joined.groupby("game_id") if (d["toi_total"] - d["toi_sec"]).abs().max() > 0))
+    if official_csv:
+        rep["compare_official"] = compare_official(sp, pd.read_csv(official_csv))
+    return rep
+
+
+def _load_games(data_dir):
+    if data_dir:
+        return pd.read_csv(os.path.join(data_dir, "NHL", "games_master.csv"), low_memory=False)
+    from mlb_core import storage
+    from nhl.data.settings import GAMES_MASTER
+    return storage.read_csv(GAMES_MASTER, low_memory=False)
+
+
+def main(argv=None) -> int:
+    """Build skater EV / PP / PK time-on-ice splits for a set of games (LOCAL output; --write-gcs is the only bucket write)."""
+    ap = argparse.ArgumentParser(description=main.__doc__)
+    ap.add_argument("--data-dir", help="dir holding NHL/games_master.csv (default: mlb_core.storage)")
+    ap.add_argument("--game-ids", help="comma list of game ids (overrides the selectors below)")
+    ap.add_argument("--dates", help="comma list of YYYY-MM-DD game dates")
+    ap.add_argument("--seasons", help="comma list of season start years")
+    ap.add_argument("--from", dest="day_from")
+    ap.add_argument("--to", dest="day_to")
+    ap.add_argument("--max-per-date", type=int)
+    ap.add_argument("--limit", type=int, help="cap the number of games (random subset when --seed is given)")
+    ap.add_argument("--seed", type=int)
+    ap.add_argument("--official-from", help="instead of building from shifts, pull the NHL's published EV/PP/SH report for games from this date")
+    ap.add_argument("--official-to", help="... through this date (writes <out-dir>/official_toi.csv; ~one request per 14 days)")
+    ap.add_argument("--validate", action="store_true", help="validate an existing --out-dir (reconcile vs box, vs the pbp, vs --official-csv)")
+    ap.add_argument("--official-csv", help="official_toi.csv (from --official-from) to compare against with --validate")
+    ap.add_argument("--cache-dir", default=DEFAULT_CACHE_DIR)
+    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
+    ap.add_argument("--delay", type=float, default=1.0, help="seconds between API requests (default 1.0)")
+    ap.add_argument("--pbp-from-gcs", action="store_true", help="read play-by-play from the NHL/raw/pbp mirror (a READ) before the API")
+    ap.add_argument("--write-gcs", action="store_true", help=f"after building, upload the CSV to {GCS_KEY} (default: local only)")
+    a = ap.parse_args(argv)
+    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
+    if a.validate:
+        rep = validate(a.out_dir, a.data_dir, a.official_csv)
+        (Path(a.out_dir) / "validation.json").write_text(json.dumps(rep, indent=1, default=str))
+        print(json.dumps(rep, indent=1, default=str))
+        return 0
+    if a.official_from:
+        off = fetch_official(a.official_from, a.official_to or a.official_from, RawCache(a.cache_dir), StatsClient(delay=a.delay))
+        Path(a.out_dir).mkdir(parents=True, exist_ok=True)
+        off.to_csv(Path(a.out_dir) / "official_toi.csv", index=False)
+        log.info("official TOI: %d skater-games over %d games -> %s", len(off), off["game_id"].nunique(), Path(a.out_dir) / "official_toi.csv")
+        return 0
+    if a.game_ids:
+        ids = [int(x) for x in a.game_ids.split(",") if x.strip()]
+    else:
+        ids = select_games(_load_games(a.data_dir), dates=a.dates.split(",") if a.dates else None,
+                           seasons=a.seasons.split(",") if a.seasons else None, day_from=a.day_from, day_to=a.day_to,
+                           max_per_date=a.max_per_date, limit=a.limit, seed=a.seed)
+    log.info("selected %d games", len(ids))
+    summary = run(ids, a.cache_dir, a.out_dir, a.delay, a.pbp_from_gcs)
+    log.info("summary: %s", summary)
+    if a.write_gcs:
+        log.info("uploaded to %s", write_gcs(a.out_dir))
+    else:
+        log.info("local only: pass --write-gcs to upload")
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nhl/props/eval_toi_splits.py (+213/-0)

```diff
diff --git a/nhl/props/eval_toi_splits.py b/nhl/props/eval_toi_splits.py
new file mode 100644
index 0000000..abfccca
--- /dev/null
+++ b/nhl/props/eval_toi_splits.py
@@ -0,0 +1,213 @@
+"""Walk-forward ACCURACY check: do prior-only TOI-split features (nhl.props.toi_feat) improve the skater goals / assists / points / SOG models?
+
+    PYTHONPATH=. python -m nhl.props.eval_toi_splits --data-dir <dir with NHL/> --xg-dir <nhl.xg.build output> \
+        --splits <toi_splits.csv | official_toi.csv> --out-dir <dir> [--stats goals assists points sog] [--test-from 2022-10-01]
+
+LOCAL ONLY (reads local copies, writes parquet/json/markdown to --out-dir; no GCS, bets table, Discord or job).
+
+Same count model, same walk-forward schedule, same rows, two feature sets:
+    base   nhl.props.xgfeat.SKATER_FEATURES (the PR #70 research set, the current features)
+    toi    base + nhl.props.toi_feat.TOI_FEATURES
+Each variant is fitted by nhl.props.countmodel.walk_forward (every row is scored by a model that never saw its date). The comparison is
+PAIRED per skater-game: NegBin log score (each variant with its own per-period dispersion) and absolute error of the mean. The standard
+error clusters by GAME (the two teams' skaters in one game are not independent). Adoption bar (the repo's: docs/solutions/conventions/
+nfl-projection-engine-changes-need-walkforward-evidence.md): the paired log-score gain must be >= ADOPT_Z standard errors (two-sided,
+Bonferroni over the stats tested), MAE must agree, and the log-score gain must be positive in at least ADOPT_SEASONS of the test seasons.
+ACCURACY only: no price, no edge, nothing here is a bet.
+
+--splits accepts either the shift-derived table (nhl.data.toi_splits) or the NHL's own published split (`official_toi.csv`, one request per
+14 days); the schemas are bridged by toi_splits.official_as_splits.
+"""
+from __future__ import annotations
+
+import argparse
+import json
+import os
+
+import numpy as np
+import pandas as pd
+from scipy.stats import nbinom
+
+from nhl.data import toi_splits as TS
+from nhl.props import countmodel as CM
+from nhl.props import eval_xg as EX
+from nhl.props import xgfeat as X
+from nhl.props.toi_feat import TOI_FEATURES, toi_features
+
+NTHREAD = int(os.environ.get("NHL_NTHREAD", "6"))
+STEP_MONTHS = 4
+CONTROL_SEED = 8                       # `control` = the base features refit with another xgboost seed (CM.PARAMS uses 7): the noise floor
+STATS = ["goals", "assists", "points", "sog"]
+ADOPT_SEASONS = 3                      # the log-score gain must be positive in at least this many test seasons
+MIN_SEASON_ROWS = 5000                 # a season with fewer scored rows (a partial current season) does not count toward the replication bar
+
+
+def adopt_z(n_tests: int) -> float:
+    """Two-sided normal critical value at 0.05 / n_tests (Bonferroni): 2.50 for 4 stats (the NFL study used 2.64 for 6)."""
+    from scipy.stats import norm
+    return float(norm.ppf(1 - 0.05 / n_tests / 2))
+
+
+def load_splits(path: str) -> pd.DataFrame:
+    s = pd.read_csv(path)
+    return TS.official_as_splits(s) if "off_ev" in s.columns else s
+
+
+def build_frame(data_dir: str, xg_dir: str, splits: pd.DataFrame) -> pd.DataFrame:
+    """The xgfeat skater feature frame + `sog` + TOI_FEATURES (prior-only, from `splits`)."""
+    fr = EX.build_frames(data_dir, xg_dir)
+    f = fr["skater"].copy()
+    box = fr["masters"]["skaters"][["game_id", "player_id", "sog"]].drop_duplicates(["game_id", "player_id"])
+    f = f.merge(box, on=["game_id", "player_id"], how="left")
+    tf = toi_features(f[["game_id", "player_id", "date"]], splits).drop_duplicates(["game_id", "player_id"])
+    return f.merge(tf, on=["game_id", "player_id"], how="left")
+
+
+def predict(f: pd.DataFrame, stat: str, variant: str, test_from: str, out_dir: str) -> pd.DataFrame:
+    path = os.path.join(out_dir, f"pred_{stat}_{variant}.parquet")
+    if os.path.exists(path):
+        return pd.read_parquet(path)
+    feats = X.SKATER_FEATURES + TOI_FEATURES if variant == "toi" else X.SKATER_FEATURES
+    params = {"nthread": NTHREAD, **({"seed": CONTROL_SEED} if variant == "control" else {})}
+    pred = CM.walk_forward(f, stat, feats, test_from, step_months=STEP_MONTHS, params=params, prior_col="n_prior")
+    pred.to_parquet(path, index=False)
+    return pred
+
+
+def nb_logpmf(y, mu, alpha) -> np.ndarray:
+    y, mu, alpha = np.asarray(y, float), np.maximum(np.asarray(mu, float), 1e-6), np.asarray(alpha, float)
+    n = 1.0 / np.maximum(alpha, 1e-6)
+    return nbinom.logpmf(y, n, n / (n + mu))
+
+
+def paired(f: pd.DataFrame, stat: str, p_base: pd.DataFrame, p_toi: pd.DataFrame) -> pd.DataFrame:
+    """One row per scored skater-game with both variants' mu / alpha, log score and absolute error."""
+    k = ["game_id", "player_id"]
+    d = (p_base[k + ["date", "mu", "alpha"]].merge(p_toi[k + ["mu", "alpha"]], on=k, suffixes=("_b", "_t"))
+         .merge(f[k + [stat]], on=k).dropna(subset=[stat, "mu_b", "mu_t"]))
+    d["ll_b"] = nb_logpmf(d[stat], d["mu_b"], d["alpha_b"])
+    d["ll_t"] = nb_logpmf(d[stat], d["mu_t"], d["alpha_t"])
+    d["ae_b"] = (d[stat] - d["mu_b"]).abs()
+    d["ae_t"] = (d[stat] - d["mu_t"]).abs()
+    d["season"] = pd.to_datetime(d["date"]).map(lambda x: x.year if x.month >= 8 else x.year - 1)
+    return d
+
+
+def cluster_mean_se(x: np.ndarray, cluster: np.ndarray) -> tuple[float, float]:
+    """Mean of x and its standard error with observations clustered (summed within `cluster`)."""
+    n = len(x)
+    if n == 0:
+        return float("nan"), float("nan")
+    m = float(np.mean(x))
+    df = pd.DataFrame({"r": x - m, "c": cluster}).groupby("c")["r"].sum()
+    return m, float(np.sqrt((df ** 2).sum()) / n)
+
+
+def summarize(d: pd.DataFrame) -> dict:
+    """Paired effect sizes of `toi` over `base` (positive log-score gain / negative MAE change = toi better)."""
+    out = {"n": int(len(d))}
+    g = d["game_id"].to_numpy()
+    for key, a, b, sign in (("log_score_gain", "ll_t", "ll_b", 1.0), ("mae_change", "ae_t", "ae_b", 1.0)):
+        m, se = cluster_mean_se(sign * (d[a] - d[b]).to_numpy(), g)
+        out[key] = {"mean": m, "se": se, "z": m / se if se > 0 else float("nan")}
+    out["mae_base"], out["mae_toi"] = float(d["ae_b"].mean()), float(d["ae_t"].mean())
+    out["ll_base"], out["ll_toi"] = float(d["ll_b"].mean()), float(d["ll_t"].mean())
+    out["mae_rel_change"] = out["mae_toi"] / out["mae_base"] - 1.0 if out["mae_base"] else float("nan")
+    return out
+
+
+def verdict(per_stat: dict, n_tests: int) -> dict:
+    """Apply the adoption bar to every stat's summary (`summary` + `by_season`)."""
+    zc = adopt_z(n_tests)
+    out = {}
+    for stat, e in per_stat.items():
+        s = e["overall"]
+        seasons = [r for r in e["by_season"] if r["n"] >= MIN_SEASON_ROWS]
+        pos = sum(1 for r in seasons if r["log_score_gain"]["mean"] > 0)
+        gain_ok = s["log_score_gain"]["z"] >= zc
+        mae_ok = s["mae_change"]["mean"] < 0
+        rep_ok = pos >= min(ADOPT_SEASONS, len(seasons))
+        out[stat] = {"adopt": bool(gain_ok and mae_ok and rep_ok), "log_score_z": s["log_score_gain"]["z"], "z_needed": zc,
+                     "mae_improves": bool(mae_ok), "seasons_positive": f"{pos}/{len(seasons)}"}
+    return out
+
+
+def run(data_dir: str, xg_dir: str, splits_path: str, out_dir: str, stats=STATS, test_from: str = "2022-10-01",
+        control: bool = False) -> dict:
+    """control=True also scores base-with-another-seed against base: the log-score "gain" of a change that carries NO information, i.e.
+    how much of a toi-vs-base gain can be refit noise alone."""
+    os.makedirs(out_dir, exist_ok=True)
+    splits = load_splits(splits_path)
+    f = build_frame(data_dir, xg_dir, splits)
+    cov = {c: float(f.loc[f["date"] >= test_from, c].notna().mean()) for c in TOI_FEATURES}
+    rep = {"test_from": test_from, "splits": splits_path, "n_splits_rows": int(len(splits)), "toi_feature_coverage_test_rows": cov,
+           "stats": {}}
+    for stat in stats:
+        pb, pt = predict(f, stat, "base", test_from, out_dir), predict(f, stat, "toi", test_from, out_dir)
+        d = paired(f, stat, pb, pt)
+        rep["stats"][stat] = {"overall": summarize(d),
+                              "by_season": [{"season": int(s), **summarize(g)} for s, g in d.groupby("season")]}
+        if control:
+            c = paired(f, stat, pb, predict(f, stat, "control", test_from, out_dir))     # "toi" slot = the other-seed base
+            rep["stats"][stat]["control"] = {"overall": summarize(c),
+                                             "by_season": [{"season": int(s), **summarize(g)} for s, g in c.groupby("season")]}
+    rep["verdict"] = verdict(rep["stats"], len(stats))
+    return rep
+
+
+def _f(x, d=4):
+    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"
+
+
+def render_markdown(rep: dict) -> str:
+    L = ["| stat | rows | log score base -> toi | gain per row (SE) | z | MAE base -> toi | MAE change | seasons gain > 0 | adopt |",
+         "|---|---|---|---|---|---|---|---|---|"]
+    for stat, e in rep["stats"].items():
+        s, v = e["overall"], rep["verdict"][stat]
+        L.append(f"| {stat} | {s['n']:,} | {_f(s['ll_base'])} -> {_f(s['ll_toi'])} | {s['log_score_gain']['mean']:+.5f} ({s['log_score_gain']['se']:.5f}) | "
+                 f"{_f(s['log_score_gain']['z'], 2)} | {_f(s['mae_base'])} -> {_f(s['mae_toi'])} | {100 * s['mae_rel_change']:+.2f}% | "
+                 f"{v['seasons_positive']} | {'YES' if v['adopt'] else 'no'} |")
+    L += ["", f"Bonferroni z needed over {len(rep['stats'])} stats: {next(iter(rep['verdict'].values()))['z_needed']:.2f}.", ""]
+    for stat, e in rep["stats"].items():
+        L += [f"`{stat}` by season:", "", "| season | rows | log-score gain (SE) | z | MAE change |", "|---|---|---|---|---|"]
+        for r in e["by_season"]:
+            L.append(f"| {r['season']} | {r['n']:,} | {r['log_score_gain']['mean']:+.5f} ({r['log_score_gain']['se']:.5f}) | "
+                     f"{_f(r['log_score_gain']['z'], 2)} | {r['mae_change']['mean']:+.5f} ({100 * r['mae_rel_change']:+.2f}%) |")
+        L.append("")
+    ctl = {k: e["control"]["overall"] for k, e in rep["stats"].items() if "control" in e}
+    if ctl:
+        L += ["Noise floor (the base features refit with another xgboost seed vs base: a change that carries no information):", "",
+              "| stat | log-score gain (SE) | z | MAE change |", "|---|---|---|---|"]
+        for k, s in ctl.items():
+            L.append(f"| {k} | {s['log_score_gain']['mean']:+.5f} ({s['log_score_gain']['se']:.5f}) | {_f(s['log_score_gain']['z'], 2)} | "
+                     f"{100 * s['mae_rel_change']:+.2f}% |")
+        L.append("")
+    return "\n".join(L)
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
+    ap.add_argument("--data-dir", required=True)
+    ap.add_argument("--xg-dir", required=True)
+    ap.add_argument("--splits", required=True)
+    ap.add_argument("--out-dir", required=True)
+    ap.add_argument("--stats", nargs="+", default=STATS, choices=STATS)
+    ap.add_argument("--test-from", default="2022-10-01")
+    ap.add_argument("--control", action="store_true", help="also refit the base features with another seed (noise floor for the gains)")
+    ap.add_argument("--json")
+    ap.add_argument("--markdown")
+    a = ap.parse_args(argv)
+    rep = run(a.data_dir, a.xg_dir, a.splits, a.out_dir, a.stats, a.test_from, a.control)
+    if a.json:
+        with open(a.json, "w") as fh:
+            json.dump(rep, fh, indent=1, default=str)
+    md = render_markdown(rep)
+    if a.markdown:
+        with open(a.markdown, "w") as fh:
+            fh.write(md)
+    print(md)
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### nhl/props/toi_feat.py (+57/-0)

```diff
diff --git a/nhl/props/toi_feat.py b/nhl/props/toi_feat.py
new file mode 100644
index 0000000..0914c0c
--- /dev/null
+++ b/nhl/props/toi_feat.py
@@ -0,0 +1,57 @@
+"""Prior-only rolling features from the skater TOI-split table (nhl.data.toi_splits): even-strength / power-play / penalty-kill time on
+ice and first-vs-second power-play unit deployment.
+
+LEAKAGE CONTRACT (pinned by tests/test_nhl_toi_feat.py): every feature of a row (player P, game G, date D) is a function of P's rows in
+the split table STRICTLY BEFORE G (every rolling window is `shift(1)` first). The split table's own values for G, and for any later
+game, never enter G's row: scrambling the table's values on/after date t leaves every feature on dates <= t unchanged. Rows with no
+split (a game outside the table, an upcoming-game placeholder) go through the same code path with NaN, and a NaN is simply not part
+of any window: it is never filled with 0.
+
+OFF BY DEFAULT: nothing imports this module on a serving path. Whether the features help is a measured question
+(`python -m nhl.props.eval_toi_splits`; docs/analysis/nhl_toi_splits_*.md) and the serving engine is untouched.
+
+Features (minutes unless noted; a window is the player's previous N appearances in `base`, and an appearance with no split is a NaN the
+mean skips):
+    toi_ev_l10, toi_pp_l10, toi_pk_l10   mean minutes per game at even strength / on the power play / on the penalty kill
+    pp_frac_l20                          sum PP seconds / sum total seconds over the previous 20 (a share of his own ice time)
+    pp_share_l10                         mean share of his TEAM's power-play time he was on the ice for
+    pp1_share_l10                        share of previous games (where his team had >= MIN_TEAM_PP_S of power play) he was a PP1 guess
+"""
+from __future__ import annotations
+
+import numpy as np
+import pandas as pd
+
+from nhl.props.xgfeat import prior_roll
+
+TOI_FEATURES = ["toi_ev_l10", "toi_pp_l10", "toi_pk_l10", "pp_frac_l20", "pp_share_l10", "pp1_share_l10"]
+MIN_TEAM_PP_S = 30          # a team power play shorter than this in a game says nothing about unit deployment
+
+
+def toi_features(base: pd.DataFrame, splits: pd.DataFrame) -> pd.DataFrame:
+    """`base` = one row per (player_id, game_id) with `date` (any frame carrying those columns; upcoming-game placeholder rows allowed);
+    `splits` = the toi_splits table (game_id, player_id, toi_total, toi_ev, toi_pp, toi_pk, team_pp_s, pp_share, pp_unit_guess).
+    -> frame (game_id, player_id) + TOI_FEATURES, aligned to `base` rows (NaN where the player has no earlier split)."""
+    cols = ["game_id", "player_id", "toi_total", "toi_ev", "toi_pp", "toi_pk", "team_pp_s", "pp_share", "pp_unit_guess"]
+    sp = splits[[c for c in cols if c in splits.columns]].copy()
+    sp["game_id"], sp["player_id"] = sp["game_id"].astype("int64"), sp["player_id"].astype("int64")
+    b = base[["game_id", "player_id", "date"]].copy()
+    b["game_id"], b["player_id"] = b["game_id"].astype("int64"), b["player_id"].astype("int64")
+    b["date"] = b["date"].astype(str)
+    d = b.drop_duplicates(["game_id", "player_id"]).merge(sp.drop_duplicates(["game_id", "player_id"]), on=["game_id", "player_id"], how="left")
+    d = d.sort_values(["player_id", "date", "game_id"]).reset_index(drop=True)
+    for k in ("ev", "pp", "pk"):
+        d[f"min_{k}"] = d[f"toi_{k}"] / 60.0
+    d["pp1"] = np.where(d["team_pp_s"] >= MIN_TEAM_PP_S, (d["pp_unit_guess"] == 1).astype(float), np.nan)
+    d.loc[d["pp_unit_guess"].isna(), "pp1"] = np.nan
+    d["pp_share_ok"] = d["pp_share"].where(d["team_pp_s"] >= MIN_TEAM_PP_S)
+    out = d[["game_id", "player_id"]].copy()
+    out["toi_ev_l10"] = prior_roll(d, "player_id", "min_ev", 10)
+    out["toi_pp_l10"] = prior_roll(d, "player_id", "min_pp", 10)
+    out["toi_pk_l10"] = prior_roll(d, "player_id", "min_pk", 10)
+    pp_sum = prior_roll(d, "player_id", "toi_pp", 20, "sum", min_periods=3)
+    tot_sum = prior_roll(d, "player_id", "toi_total", 20, "sum", min_periods=3)
+    out["pp_frac_l20"] = pp_sum / tot_sum.where(tot_sum > 0)
+    out["pp_share_l10"] = prior_roll(d, "player_id", "pp_share_ok", 10)
+    out["pp1_share_l10"] = prior_roll(d, "player_id", "pp1", 10)
+    return base[["game_id", "player_id"]].astype("int64").merge(out, on=["game_id", "player_id"], how="left")
```

#### tests/test_nhl_toi_feat.py (+133/-0)

```diff
diff --git a/tests/test_nhl_toi_feat.py b/tests/test_nhl_toi_feat.py
new file mode 100644
index 0000000..e012584
--- /dev/null
+++ b/tests/test_nhl_toi_feat.py
@@ -0,0 +1,133 @@
+"""Prior-only TOI-split features (nhl.props.toi_feat) and the paired walk-forward scorer (nhl.props.eval_toi_splits): the leakage contract,
+NaN handling and the adoption-bar arithmetic. Offline, synthetic."""
+import numpy as np
+import pandas as pd
+import pytest
+
+from nhl.props import eval_toi_splits as E
+from nhl.props.toi_feat import MIN_TEAM_PP_S, TOI_FEATURES, toi_features
+
+
+def synth(n_players=4, n_games=40, seed=0):
+    """(base, splits): each player appears once per 2 days; PP time / unit vary game to game."""
+    rng = np.random.default_rng(seed)
+    base, rows = [], []
+    d0 = pd.Timestamp("2024-10-10")
+    for p in range(1, n_players + 1):
+        for g in range(n_games):
+            gid = 2024020000 + g * 10 + p
+            base.append({"game_id": gid, "player_id": p, "date": (d0 + pd.Timedelta(days=2 * g)).strftime("%Y-%m-%d")})
+            pp = int(rng.integers(0, 200))
+            tp = int(rng.integers(60, 400))
+            rows.append({"game_id": gid, "player_id": p, "toi_total": 1000 + int(rng.integers(0, 300)), "toi_ev": 800 + int(rng.integers(0, 200)),
+                         "toi_pp": pp, "toi_pk": int(rng.integers(0, 100)), "team_pp_s": tp, "pp_share": min(1.0, pp / tp),
+                         "pp_unit_guess": 1 if pp / tp >= 0.5 else (2 if pp >= 10 else 0)})
+    return pd.DataFrame(base), pd.DataFrame(rows)
+
+
+def test_features_are_the_mean_of_strictly_earlier_games():
+    base, sp = synth()
+    f = toi_features(base, sp)
+    m = base.merge(sp, on=["game_id", "player_id"]).sort_values(["player_id", "date"])
+    for p in (1, 3):
+        mp = m[m.player_id == p].reset_index(drop=True)
+        fp = f.merge(base, on=["game_id", "player_id"])
+        fp = fp[fp.player_id == p].sort_values("date").reset_index(drop=True)
+        assert np.isnan(fp.loc[0, "toi_pp_l10"])                                          # no earlier game
+        assert fp.loc[1, "toi_pp_l10"] == pytest.approx(mp.loc[0, "toi_pp"] / 60.0)       # only game 0
+        assert fp.loc[15, "toi_pp_l10"] == pytest.approx(mp.loc[5:14, "toi_pp"].mean() / 60.0)   # games 5..14, never game 15
+        assert fp.loc[15, "toi_ev_l10"] == pytest.approx(mp.loc[5:14, "toi_ev"].mean() / 60.0)
+        assert fp.loc[25, "pp_frac_l20"] == pytest.approx(mp.loc[5:24, "toi_pp"].sum() / mp.loc[5:24, "toi_total"].sum())
+
+
+def test_scrambling_outcomes_on_or_after_t_leaves_every_feature_at_t_unchanged():
+    base, sp = synth(seed=1)
+    f0 = toi_features(base, sp).merge(base, on=["game_id", "player_id"])
+    t = "2024-11-20"
+    rng = np.random.default_rng(9)
+    sp2 = sp.merge(base, on=["game_id", "player_id"])
+    late = sp2["date"] >= t
+    for c in ("toi_total", "toi_ev", "toi_pp", "toi_pk", "team_pp_s", "pp_share", "pp_unit_guess"):
+        v = sp2.loc[late, c].to_numpy().copy()
+        sp2.loc[late, c] = rng.permutation(v) * 3 + 7                                    # destroy them: scrambled AND rescaled
+    f1 = toi_features(base, sp2.drop(columns="date")).merge(base, on=["game_id", "player_id"])
+    a, b = f0[f0["date"] <= t].sort_values(["player_id", "date"]), f1[f1["date"] <= t].sort_values(["player_id", "date"])
+    assert len(a) > 50
+    pd.testing.assert_frame_equal(a[TOI_FEATURES].reset_index(drop=True), b[TOI_FEATURES].reset_index(drop=True))
+    # and the scramble DID change later rows (the test is not vacuous)
+    la, lb = f0[f0["date"] > "2024-11-28"], f1[f1["date"] > "2024-11-28"]
+    assert not np.allclose(la[TOI_FEATURES].fillna(-1).to_numpy(), lb[TOI_FEATURES].fillna(-1).to_numpy())
+
+
+def test_a_row_never_sees_its_own_split():
+    base, sp = synth(n_players=1, n_games=15)
+    f0 = toi_features(base, sp)
+    sp2 = sp.copy()
+    sp2.loc[sp2.index[7], ["toi_pp", "toi_ev", "toi_total"]] = [10 ** 6, 10 ** 6, 2 * 10 ** 6]            # blow up game 7 only
+    f1 = toi_features(base, sp2)
+    d = base.reset_index(drop=True)
+    g7 = d.loc[7, "game_id"]
+    r0, r1 = f0.set_index("game_id").loc[g7], f1.set_index("game_id").loc[g7]
+    assert (r0.fillna(-1) == r1.fillna(-1)).all()                                    # game 7's own features unchanged
+    g8 = d.loc[8, "game_id"]
+    assert f0.set_index("game_id").loc[g8, "toi_pp_l10"] != f1.set_index("game_id").loc[g8, "toi_pp_l10"]   # but game 8 sees it
+
+
+def test_missing_splits_stay_nan_and_are_not_zero_filled():
+    base, sp = synth(n_players=1, n_games=14)
+    sp_missing = sp.iloc[[0, 1, 2]]                                       # only the first three games have splits
+    f = toi_features(base, sp_missing).merge(base, on=["game_id", "player_id"]).sort_values("date").reset_index(drop=True)
+    assert f.loc[10, "toi_pp_l10"] == pytest.approx(sp_missing["toi_pp"].mean() / 60.0)   # NaN games are skipped, not zero
+    empty = toi_features(base, sp.iloc[:0])
+    assert empty[TOI_FEATURES].isna().all().all() and len(empty) == len(base)
+
+
+def test_placeholder_rows_for_unplayed_games_get_features_through_the_same_path():
+    base, sp = synth(n_players=1, n_games=12)
+    ph = pd.DataFrame({"game_id": [9_000_000_001], "player_id": [1], "date": ["2025-02-01"]})
+    f = toi_features(pd.concat([base, ph], ignore_index=True), sp)
+    r = f[f.game_id == 9_000_000_001].iloc[0]
+    assert r["toi_pp_l10"] == pytest.approx(sp.sort_values("game_id").tail(10)["toi_pp"].mean() / 60.0)
+
+
+def test_pp1_share_ignores_games_where_the_team_had_no_real_power_play():
+    base, sp = synth(n_players=1, n_games=6)
+    sp["team_pp_s"] = [MIN_TEAM_PP_S - 1] * 3 + [100] * 3
+    sp["pp_unit_guess"] = [1, 1, 1, 1, 2, 0]
+    f = toi_features(base, sp).merge(base, on=["game_id", "player_id"]).sort_values("date").reset_index(drop=True)
+    assert np.isnan(f.loc[3, "pp1_share_l10"])                                        # games 0-2 had no PP to deploy on
+    assert f.loc[5, "pp1_share_l10"] == pytest.approx(0.5)                            # games 3 (PP1) and 4 (PP2)
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+def test_adoption_bar_arithmetic():
+    assert E.adopt_z(4) == pytest.approx(2.498, abs=0.01) and E.adopt_z(6) == pytest.approx(2.638, abs=0.01)
+
+
+def test_cluster_se_is_larger_than_naive_when_rows_in_a_game_move_together():
+    rng = np.random.default_rng(0)
+    g = np.repeat(np.arange(200), 10)
+    x = np.repeat(rng.normal(size=200), 10) + rng.normal(scale=0.1, size=2000)
+    m, se = E.cluster_mean_se(x, g)
+    assert m == pytest.approx(x.mean()) and se > x.std() / np.sqrt(len(x)) * 2
+
+
+def test_summarize_and_verdict_flag_a_real_gain_and_reject_noise():
+    rng = np.random.default_rng(1)
+    n = 30000
+    gid = np.repeat(np.arange(n // 10), 10)
+    base = pd.DataFrame({"game_id": gid, "ll_b": rng.normal(-1.0, 0.5, n), "ae_b": rng.normal(1.0, 0.3, n), "season": rng.integers(2022, 2026, n)})
+    real = base.assign(ll_t=base["ll_b"] + 0.02 + rng.normal(0, 0.02, n), ae_t=base["ae_b"] - 0.01)
+    noise = base.assign(ll_t=base["ll_b"] + rng.normal(0, 0.02, n), ae_t=base["ae_b"] + rng.normal(0, 0.01, n))
+    for d, want in ((real, True), (noise, False)):
+        per = {"x": {"overall": E.summarize(d), "by_season": [{"season": int(s), **E.summarize(g)} for s, g in d.groupby("season")]}}
+        assert E.verdict(per, 4)["x"]["adopt"] is want
+    assert E.summarize(real)["log_score_gain"]["mean"] == pytest.approx(0.02, abs=0.002)
+
+
+def test_nb_logpmf_matches_scipy_and_orders_a_better_mean_higher():
+    y = np.array([0, 1, 2, 3])
+    good, bad = E.nb_logpmf(y, np.array([0.2, 1.1, 2.0, 2.9]), 0.1), E.nb_logpmf(y, np.array([3.0, 3.0, 0.2, 0.2]), 0.1)
+    assert good.sum() > bad.sum()
+    from scipy.stats import poisson
+    assert E.nb_logpmf([2], [1.5], 1e-12)[0] == pytest.approx(poisson.logpmf(2, 1.5), abs=1e-3)
```

#### tests/test_nhl_toi_splits.py (+382/-0)

```diff
diff --git a/tests/test_nhl_toi_splits.py b/tests/test_nhl_toi_splits.py
new file mode 100644
index 0000000..f6f00fd
--- /dev/null
+++ b/tests/test_nhl_toi_splits.py
@@ -0,0 +1,382 @@
+"""Skater TOI splits from shift charts (nhl.data.toi_splits): clock parsing, shift cleaning, the per-second state timeline (PP / PK /
+EV, empty net, too-many-men), the pbp anchor, the reconciliation checks, the resumable offline runner and the GCS-write gate.
+Everything runs offline on synthetic charts."""
+import gzip
+import json
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from nhl.data import toi_splits as T
+
+HOME, AWAY = 10, 20
+
+
+def shift_row(pid, team_id, abbr, period, a, b, type_code=517):
+    f = lambda s: f"{s // 60:02d}:{s % 60:02d}"            # noqa: E731
+    return {"playerId": pid, "teamId": team_id, "teamAbbrev": abbr, "period": period, "startTime": f(a), "endTime": f(b),
+            "typeCode": type_code}
+
+
+def roster(home_sk, away_sk, home_g=901, away_g=902):
+    rs = [{"playerId": p, "teamId": HOME, "positionCode": "C"} for p in home_sk] + \
+         [{"playerId": p, "teamId": AWAY, "positionCode": "D"} for p in away_sk] + \
+         [{"playerId": home_g, "teamId": HOME, "positionCode": "G"}, {"playerId": away_g, "teamId": AWAY, "positionCode": "G"}]
+    return rs
+
+
+def pbp_of(rs, plays=None, game_type=2):
+    return {"homeTeam": {"id": HOME}, "awayTeam": {"id": AWAY}, "rosterSpots": rs, "plays": plays or [], "gameType": game_type}
+
+
+def one_period_game(away_box=(100, 220), goalie_out=None):
+    """Period 1 only (0:00-20:00). Five home skaters 1..5 and five away skaters 11..15 on the ice all period; away skater 15 sits in the
+    box over `away_box` (a power play for HOME). Goalies 901 (home) / 902 (away) in net all period unless `goalie_out=(team, a, b)`."""
+    rows = []
+    for p in range(1, 6):
+        rows.append(shift_row(p, HOME, "HHH", 1, 0, 1200))
+    for p in range(11, 16):
+        if p == 15 and away_box:
+            rows += [shift_row(p, AWAY, "AAA", 1, 0, away_box[0]), shift_row(p, AWAY, "AAA", 1, away_box[1], 1200)]
+        else:
+            rows.append(shift_row(p, AWAY, "AAA", 1, 0, 1200))
+    rows.append(shift_row(901, HOME, "HHH", 1, 0, 1200))
+    if goalie_out and goalie_out[0] == "away":
+        rows += [shift_row(902, AWAY, "AAA", 1, 0, goalie_out[1]), shift_row(902, AWAY, "AAA", 1, goalie_out[2], 1200)]
+    else:
+        rows.append(shift_row(902, AWAY, "AAA", 1, 0, 1200))
+    return {"data": rows}, roster(range(1, 6), range(11, 16))
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+def test_parse_clock():
+    assert T.parse_clock("00:28") == 28 and T.parse_clock("19:59") == 1199 and T.parse_clock("20:00") == 1200
+    assert T.parse_clock(None) is None and T.parse_clock("abc") is None and T.parse_clock("") is None
+
+
+def test_shifts_frame_drops_goal_rows_zero_length_and_offsets_periods():
+    chart = {"data": [shift_row(1, HOME, "H", 1, 10, 50), shift_row(1, HOME, "H", 2, 0, 30), shift_row(1, HOME, "H", 1, 60, 60),
+                      shift_row(2, HOME, "H", 1, 5, 5, type_code=505), {"playerId": 3, "teamId": HOME, "period": 1, "startTime": None,
+                                                                         "endTime": "00:10", "typeCode": 517}]}
+    f = T.shifts_frame(chart)
+    assert sorted(zip(f["start"], f["end"])) == [(10, 50), (1200, 1230)]            # period 2 starts at 1200 on the abs axis
+    assert T.shifts_frame(None).empty and T.shifts_frame({"data": []}).empty
+
+
+def test_exact_duplicate_shift_rows_are_merged_not_double_counted():
+    """Live data bug (game 2024020302): one 57 s shift listed twice made a team look like it had six skaters."""
+    chart = {"data": [shift_row(8, AWAY, "A", 1, 973, 1030), shift_row(8, AWAY, "A", 1, 973, 1030), shift_row(8, AWAY, "A", 1, 1030, 1100)]}
+    f = T.shifts_frame(chart)
+    assert sorted(zip(f["start"], f["end"])) == [(973, 1030), (1030, 1100)]        # duplicate gone; touching shifts stay two shifts
+    assert (f["end"] - f["start"]).sum() == 127
+
+
+def test_power_play_penalty_kill_and_even_strength_seconds():
+    chart, rs = one_period_game()
+    df, qa = T.build_game(1, chart, pbp_of(rs))
+    assert qa["status"] == "ok" and len(df) == 10
+    by = df.set_index("player_id")
+    for p in range(1, 6):                                       # home: 120 s of power play
+        assert (by.loc[p, "toi_pp"], by.loc[p, "toi_ev"], by.loc[p, "toi_pk"], by.loc[p, "toi_total"]) == (120, 1080, 0, 1200)
+    for p in range(11, 15):                                     # away skaters on the ice for the kill
+        assert (by.loc[p, "toi_pp"], by.loc[p, "toi_ev"], by.loc[p, "toi_pk"]) == (0, 1080, 120)
+    assert (by.loc[15, "toi_pk"], by.loc[15, "toi_total"], by.loc[15, "toi_ev"]) == (0, 1080, 1080)    # in the box: no PK time
+    assert (by.loc[1, "team_pp_s"], by.loc[11, "team_pk_s"], by.loc[11, "team_pp_s"]) == (120, 120, 0)
+    assert qa["home_pp_s"] == 120 and qa["away_pp_s"] == 0
+    # EV 5v5 seconds exclude the 120 PP seconds
+    assert by.loc[1, "toi_ev5"] == 1080
+    # the three parts always sum to the shift total
+    assert ((df["toi_ev"] + df["toi_pp"] + df["toi_pk"]) == df["toi_total"]).all()
+
+
+def test_goalies_are_not_skaters_and_no_penalty_means_all_even_strength():
+    chart, rs = one_period_game(away_box=None)
+    df, _ = T.build_game(1, chart, pbp_of(rs))
+    assert set(df["player_id"]) == set(range(1, 6)) | set(range(11, 16))             # 901 / 902 absent
+    assert (df["toi_pp"] == 0).all() and (df["toi_pk"] == 0).all() and (df["toi_ev"] == 1200).all()
+    assert (df["pp_unit_guess"] == 0).all() and df["pp_share"].isna().all()
+
+
+def test_pulled_goalie_with_an_extra_attacker_is_even_strength_not_a_power_play():
+    """Away pulls its goalie 1000-1100 and sends a 6th skater: 6v5 skaters, effective 5v5 -> EV (the powerplay.py rule)."""
+    chart, rs = one_period_game(away_box=None, goalie_out=("away", 1000, 1100))
+    chart["data"].append(shift_row(16, AWAY, "AAA", 1, 1000, 1100))
+    rs = rs + [{"playerId": 16, "teamId": AWAY, "positionCode": "L"}]
+    df, _ = T.build_game(1, chart, pbp_of(rs))
+    assert (df["toi_pp"] == 0).all() and (df["toi_pk"] == 0).all()
+    # ... but the same 6th skater while the goalie STAYS in net is a real skater-count edge (too many men): PP for the other side
+    chart2, rs2 = one_period_game(away_box=None)
+    chart2["data"].append(shift_row(16, AWAY, "AAA", 1, 1000, 1100))
+    df2, _ = T.build_game(1, chart2, pbp_of(rs2 + [{"playerId": 16, "teamId": AWAY, "positionCode": "L"}]), anchor=False)
+    assert df2.set_index("player_id").loc[16, "toi_pp"] == 100
+
+
+def test_line_change_flicker_does_not_create_a_penalty():
+    """A 2-second gap and overlap at a line change must not read as 4v5 / 6v5 (the rolling median)."""
+    chart, rs = one_period_game(away_box=None)
+    chart["data"] = [r for r in chart["data"] if r["playerId"] != 11] + [
+        shift_row(11, AWAY, "AAA", 1, 0, 598), shift_row(11, AWAY, "AAA", 1, 600, 1200)]             # 2 s gap at 598-600
+    df, _ = T.build_game(1, chart, pbp_of(rs))
+    assert (df["toi_pp"] == 0).all() and (df["toi_pk"] == 0).all()
+
+
+def test_anchor_to_pbp_pins_a_glitch_between_two_events_that_agree():
+    chart, rs = one_period_game(away_box=None)
+    chart["data"].append(shift_row(16, AWAY, "AAA", 1, 300, 360))                    # a phantom 6th away skater for 60 s
+    rs = rs + [{"playerId": 16, "teamId": AWAY, "positionCode": "L"}]
+    plays = [{"periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "04:00", "situationCode": "1551", "typeDescKey": "hit"},
+             {"periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "08:00", "situationCode": "1551", "typeDescKey": "hit"}]
+    raw, _ = T.build_game(1, chart, pbp_of(rs, plays), anchor=False)
+    pinned, qa = T.build_game(1, chart, pbp_of(rs, plays), anchor=True)
+    assert raw.set_index("player_id").loc[11, "toi_pp"] == 60 and pinned["toi_pp"].sum() == 0
+    assert qa["pbp_events"] == 2                                                      # the agreement stat is computed on the RAW counts
+
+
+def test_strength_agreement_counts_matching_events():
+    chart, rs = one_period_game()
+    plays = [{"periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "02:00", "situationCode": "1451"},   # away 4 skaters, home 5
+             {"periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "10:00", "situationCode": "1541"},   # WRONG (5v4 away PP)
+             {"periodDescriptor": {"number": 1, "periodType": "SO"}, "timeInPeriod": "00:00", "situationCode": "1551"},     # shootout: skipped
+             {"periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "11:00", "situationCode": None}]      # unparseable
+    sh, ro = T.shifts_frame(chart), T.roster_frame(pbp_of(rs))
+    tl = T.timeline(sh, ro, HOME, AWAY)
+    ag = T.strength_agreement(tl, {"plays": plays})
+    assert ag == {"n": 2, "agree": 1, "state_agree": 1}
+
+
+def test_pp_unit_guess_from_share_of_team_power_play_time():
+    """Home PP lasts 200 s (away skater 15 in the box 100-300). Home skaters 1, 2, 3, 5 stay on for all of it; skater 4 sits 100-140 and
+    skater 6 takes his place for those 40 s -> 4 has 160 s (share 0.8, PP1), 6 has 40 s (share 0.2, PP2)."""
+    rows = [shift_row(p, HOME, "HHH", 1, 0, 1200) for p in (1, 2, 3, 5)]
+    rows += [shift_row(4, HOME, "HHH", 1, 0, 100), shift_row(4, HOME, "HHH", 1, 140, 1200), shift_row(6, HOME, "HHH", 1, 100, 140)]
+    rows += [shift_row(p, AWAY, "AAA", 1, 0, 1200) for p in (11, 12, 13, 14)]
+    rows += [shift_row(15, AWAY, "AAA", 1, 0, 100), shift_row(15, AWAY, "AAA", 1, 300, 1200), shift_row(901, HOME, "HHH", 1, 0, 1200),
+             shift_row(902, AWAY, "AAA", 1, 0, 1200)]
+    df, _ = T.build_game(1, {"data": rows}, pbp_of(roster(range(1, 7), range(11, 16))))
+    by = df.set_index("player_id")
+    assert by.loc[1, "team_pp_s"] == 200 and by.loc[1, "pp_share"] == pytest.approx(1.0) and by.loc[1, "pp_unit_guess"] == 1
+    assert by.loc[4, "toi_pp"] == 160 and by.loc[4, "pp_share"] == pytest.approx(0.8) and by.loc[4, "pp_unit_guess"] == 1
+    assert by.loc[6, "toi_pp"] == 40 and by.loc[6, "pp_share"] == pytest.approx(0.2) and by.loc[6, "pp_unit_guess"] == 2
+    assert (by.loc[11:14, "pp_unit_guess"] == 0).all()                                 # the penalty killers have no PP time
+
+
+def test_pp_unit_threshold_is_inclusive_at_half_and_incidental_time_is_unit_zero():
+    """PP = 100-220 (120 s). Skater 5 sits 130-190 and 6 covers it (60 s each = exactly 0.5 -> both PP1); skater 1 sits 110-115 and
+    skater 7 covers those 5 s (under MIN_PP_S -> unit 0)."""
+    rows = [shift_row(p, HOME, "HHH", 1, 0, 1200) for p in (2, 3, 4)]
+    rows += [shift_row(5, HOME, "HHH", 1, 0, 130), shift_row(5, HOME, "HHH", 1, 190, 1200), shift_row(6, HOME, "HHH", 1, 130, 190)]
+    rows += [shift_row(1, HOME, "HHH", 1, 0, 110), shift_row(1, HOME, "HHH", 1, 115, 1200), shift_row(7, HOME, "HHH", 1, 110, 115)]
+    rows += [shift_row(p, AWAY, "AAA", 1, 0, 1200) for p in (11, 12, 13, 14)]
+    rows += [shift_row(15, AWAY, "AAA", 1, 0, 100), shift_row(15, AWAY, "AAA", 1, 220, 1200), shift_row(901, HOME, "HHH", 1, 0, 1200),
+             shift_row(902, AWAY, "AAA", 1, 0, 1200)]
+    df, _ = T.build_game(1, {"data": rows}, pbp_of(roster(range(1, 8), range(11, 16))))
+    by = df.set_index("player_id")
+    assert by.loc[6, "team_pp_s"] == 120
+    assert (by.loc[5, "toi_pp"], by.loc[6, "toi_pp"]) == (60, 60) and by.loc[5, "pp_unit_guess"] == 1 and by.loc[6, "pp_unit_guess"] == 1
+    assert by.loc[7, "toi_pp"] == 5 and by.loc[7, "pp_unit_guess"] == 0 and by.loc[1, "toi_pp"] == 115
+
+
+def test_overtime_and_playoff_periods_use_the_abs_axis_and_regular_season_drops_shootout():
+    rows = [shift_row(p, HOME, "HHH", 4, 0, 300) for p in range(1, 4)] + [shift_row(p, AWAY, "AAA", 4, 0, 300) for p in range(11, 14)]
+    rows += [shift_row(901, HOME, "HHH", 4, 0, 300), shift_row(902, AWAY, "AAA", 4, 0, 300)]
+    rows += [shift_row(1, HOME, "HHH", 5, 0, 60)]                                      # a "period 5" row in a regular-season game
+    rs = roster(range(1, 4), range(11, 14))
+    reg, _ = T.build_game(1, {"data": rows}, pbp_of(rs, game_type=2))
+    assert reg.set_index("player_id").loc[1, "toi_total"] == 300 and (reg["toi_pp"] == 0).all()    # 3v3 = even strength
+    po, _ = T.build_game(1, {"data": rows}, pbp_of(rs, game_type=3))
+    assert po.set_index("player_id").loc[1, "toi_total"] == 360                                       # playoff period 5 = a second OT
+
+
+def test_missing_sources_are_reported_not_raised():
+    chart, rs = one_period_game()
+    assert T.build_game(5, None, pbp_of(rs))[1]["status"] == "no_shiftchart"
+    assert T.build_game(5, {"data": []}, pbp_of(rs))[1]["status"] == "no_shiftchart"
+    assert T.build_game(5, chart, None)[1]["status"] == "no_pbp_roster"
+    assert T.build_game(5, chart, {"rosterSpots": []})[1]["status"] == "no_pbp_roster"
+    assert T.build_game(5, {"data": [shift_row(1, HOME, "H", 1, 5, 5)]}, pbp_of(rs))[1]["status"] == "empty_shifts"
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# validation helpers
+# ---------------------------------------------------------------------------------------------------------------------
+def test_reconcile_reports_exact_and_mismatch_rates():
+    sp = pd.DataFrame({"game_id": [1, 1, 1, 1], "player_id": [1, 2, 3, 4], "toi_total": [100, 200, 300, 400],
+                       "toi_ev": [90, 190, 295, 390], "toi_pp": [5, 5, 3, 5], "toi_pk": [5, 5, 2, 5]})
+    box = pd.DataFrame({"game_id": [1, 1, 1, 1, 1], "player_id": [1, 2, 3, 4, 9], "toi_sec": [100, 200, 304, 460, 800]})
+    r = T.reconcile(sp, box)
+    assert r["n_rows"] == 4 and r["exact"] == 0.5 and r["within_5s"] == 0.75 and r["over_5s"] == 0.25
+    assert r["max_abs_s"] == 60 and r["n_box_rows_without_split"] == 1 and r["n_split_rows_without_box"] == 0
+    assert r["mean_abs_s"] == pytest.approx((0 + 0 + 4 + 60) / 4)
+
+
+def test_compare_official_and_official_frame():
+    payload = {"data": [{"gameId": 2024020001, "playerId": 1, "teamAbbrev": "AAA", "gameDate": "2024-10-01", "timeOnIce": 1000,
+                         "evTimeOnIce": 800, "ppTimeOnIce": 120, "shTimeOnIce": 80},
+                        {"gameId": 2024010001, "playerId": 2, "teamAbbrev": "AAA", "gameDate": "2024-09-25", "timeOnIce": 5,
+                         "evTimeOnIce": 5, "ppTimeOnIce": 0, "shTimeOnIce": 0}]}
+    off = T.official_frame(payload)
+    assert list(off["player_id"]) == [1]                                              # the preseason row is dropped
+    sp = pd.DataFrame({"game_id": [2024020001], "player_id": [1], "toi_ev": [803], "toi_pp": [118], "toi_pk": [79]})
+    c = T.compare_official(sp, off)
+    assert c["n_rows"] == 1 and c["ev"]["mean_signed_s"] == 3 and c["pp"]["mean_abs_s"] == 2 and c["pk"]["within_5s"] == 1.0
+    assert c["official_parts_sum_eq_total"] == 1.0
+    assert T.official_frame(None).empty
+
+
+def test_official_as_splits_estimates_team_pp_and_units():
+    off = pd.DataFrame({"game_id": [1] * 6, "player_id": range(6), "team": ["A"] * 6, "date": "2024-10-01", "off_total": 1000,
+                        "off_ev": [800, 800, 800, 800, 800, 800], "off_pp": [100, 100, 100, 100, 100, 20], "off_pk": 0})
+    s = T.official_as_splits(off)
+    assert s["team_pp_s"].iloc[0] == pytest.approx(520 / 5)
+    assert list(s["pp_unit_guess"]) == [1, 1, 1, 1, 1, 2]
+
+
+def test_unit_structure_counts_first_unit_sizes():
+    rows = []
+    for gid, n1 in ((1, 5), (2, 4)):
+        for i in range(8):
+            rows.append({"game_id": gid, "team": "A", "player_id": gid * 100 + i, "team_pp_s": 200, "pp_unit_guess": 1 if i < n1 else 2})
+    u = T.unit_structure(pd.DataFrame(rows))
+    assert u["n_team_games"] == 2 and u["share_exactly_5"] == 0.5 and u["share_4_to_6"] == 1.0
+
+
+# ---------------------------------------------------------------------------------------------------------------------
+# game selection, cache, resumable runner, GCS gate
+# ---------------------------------------------------------------------------------------------------------------------
+def games_frame():
+    return pd.DataFrame({"game_id": [2024010001, 2024020001, 2024020002, 2024020003, 2024020004, 2024030001],
+                         "season_year": 2024, "game_type": [1, 2, 2, 2, 2, 3], "date": ["2024-09-25", "2024-10-08", "2024-10-08",
+                                                                                        "2024-10-08", "2024-10-09", "2025-04-20"],
+                         "state": ["FINAL", "OFF", "OFF", "FUT", "OFF", "OFF"]})
+
+
+def test_select_games_filters_types_state_dates_and_caps():
+    g = games_frame()
+    assert T.select_games(g) == [2024020001, 2024020002, 2024020004, 2024030001]               # no preseason, no unplayed
+    assert T.select_games(g, dates=["2024-10-08"]) == [2024020001, 2024020002]
+    assert T.select_games(g, dates=["2024-10-08"], max_per_date=1) == [2024020001]
+    assert T.select_games(g, day_from="2024-10-09", day_to="2025-01-01") == [2024020004]
+    a = T.select_games(g, limit=2, seed=3)
+    assert a == T.select_games(g, limit=2, seed=3) and len(a) == 2
+    assert T.select_games(g, limit=2) == [2024020001, 2024020002]
+
+
+def test_raw_cache_roundtrip_and_negative_cache(tmp_path):
+    c = T.RawCache(tmp_path)
+    calls = []
+    assert c.fetch("shifts", 7, lambda: calls.append(1) or {"a": 1}) == {"a": 1}
+    assert c.fetch("shifts", 7, lambda: calls.append(1) or {"a": 2}) == {"a": 1}
+    assert c.fetch("pbp", 8, lambda: calls.append(1)) is None and c.fetch("pbp", 8, lambda: calls.append(1) or {"x": 1}) is None
+    assert len(calls) == 2
+    assert (tmp_path / "shifts" / "7.json.gz").exists()
+    assert json.loads(gzip.decompress((tmp_path / "shifts" / "7.json.gz").read_bytes())) == {"a": 1}
+
+
+class FakeStats:
+    def __init__(self, charts):
+        self.charts, self.calls = charts, []
+
+    def shiftcharts(self, gid):
+        self.calls.append(("shifts", int(gid)))
+        return self.charts.get(int(gid))
+
+
+class FakeWeb:
+    def __init__(self, pbps):
+        self.pbps, self.calls = pbps, []
+
+    def play_by_play(self, gid):
+        self.calls.append(("pbp", int(gid)))
+        return self.pbps.get(int(gid))
+
+
+def test_run_is_resumable_and_records_failures(tmp_path):
+    chart, rs = one_period_game()
+    charts = {1: chart, 2: chart, 3: None}
+    pbps = {1: pbp_of(rs), 2: pbp_of(rs), 3: pbp_of(rs)}
+    cl, web = FakeStats(charts), FakeWeb(pbps)
+    out = run_to(tmp_path, [1, 2, 3], cl, web)
+    assert out["games_built"] == 2 and out["rows"] == 20 and out["status_counts"] == {"ok": 2, "no_shiftchart": 1}
+    assert len(cl.calls) == 3 and len(web.calls) == 3
+    # a re-run with a new game requests only the new game; nothing already built or already failed is asked again
+    charts[4], pbps[4] = chart, pbp_of(rs)
+    out2 = run_to(tmp_path, [1, 2, 3, 4], cl, web)
+    assert out2["games_built"] == 3 and out2["new_games"] == 1
+    assert len(cl.calls) == 4 and cl.calls[-1] == ("shifts", 4) and web.calls[-1] == ("pbp", 4)
+    # the cache serves a different output dir without any request
+    out3 = T.run([1, 2], cache_dir=tmp_path / "cache", out_dir=tmp_path / "out_b", client=cl, web_client=web)
+    assert out3["games_built"] == 2 and len(cl.calls) == 4
+    df = pd.read_csv(tmp_path / "out" / "toi_splits.csv")
+    assert list(df.columns) == T.OUT_COLS
+
+
+def run_to(tmp_path, ids, cl, web):
+    return T.run(ids, cache_dir=tmp_path / "cache", out_dir=tmp_path / "out", client=cl, web_client=web, flush_every=1)
+
+
+def test_nothing_is_written_to_gcs_unless_the_flag_is_given(tmp_path, monkeypatch):
+    from mlb_core import storage
+    writes = []
+    monkeypatch.setattr(storage, "write_csv", lambda df, key, **kw: writes.append(key))
+    monkeypatch.setattr(storage, "write_bytes", lambda *a, **k: writes.append("bytes"))
+    chart, rs = one_period_game()
+    T.run([1], cache_dir=tmp_path / "c", out_dir=tmp_path / "o", client=FakeStats({1: chart}), web_client=FakeWeb({1: pbp_of(rs)}))
+    assert writes == []
+    # main without --write-gcs: stays local too (the selectors are bypassed with --game-ids; the fake clients are monkeypatched in)
+    monkeypatch.setattr(T, "StatsClient", lambda delay=1.0: FakeStats({1: chart}))
+    monkeypatch.setattr(T, "NhlClient", lambda delay=1.0: FakeWeb({1: pbp_of(rs)}))
+    assert T.main(["--game-ids", "1", "--cache-dir", str(tmp_path / "c2"), "--out-dir", str(tmp_path / "o2")]) == 0
+    assert writes == []
+    assert T.main(["--game-ids", "1", "--cache-dir", str(tmp_path / "c2"), "--out-dir", str(tmp_path / "o2"), "--write-gcs"]) == 0
+    assert writes == [T.GCS_KEY]
+
+
+def test_stats_client_urls_and_defaults():
+    class Resp:
+        status_code, headers = 200, {}
+
+        def raise_for_status(self):
+            pass
+
+        def json(self):
+            return {"data": []}
+
+    class Sess:
+        headers = {}
+
+        def __init__(self):
+            self.urls = []
+
+        def get(self, url, timeout=0):
+            self.urls.append(url)
+            return Resp()
+
+    s = Sess()
+    c = T.StatsClient(delay=0, session=s)
+    c.shiftcharts(2024020500)
+    c.official_toi("2024-11-20", "2024-11-27")
+    assert s.urls[0] == "https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId=2024020500"
+    assert s.urls[1].startswith("https://api.nhle.com/stats/rest/en/skater/timeonice?isGame=true&limit=-1&cayenneExp=gameDate%3E%3D")
+    assert "2024-11-27" in s.urls[1]
+    assert T.StatsClient().delay == 1.0
+
+
+def test_date_windows_and_the_row_cap_guard(tmp_path):
+    assert T.date_windows("2024-01-01", "2024-01-20", 7) == [("2024-01-01", "2024-01-07"), ("2024-01-08", "2024-01-14"),
+                                                              ("2024-01-15", "2024-01-20")]
+
+    class Capped:
+        def official_toi(self, a, b):
+            return {"data": [{"gameId": 2024020001, "playerId": i, "teamAbbrev": "A", "gameDate": a, "timeOnIce": 1, "evTimeOnIce": 1,
+                              "ppTimeOnIce": 0, "shTimeOnIce": 0} for i in range(10000)]}
+
+    with pytest.raises(RuntimeError, match="cap"):
+        T.fetch_official("2024-01-01", "2024-01-14", T.RawCache(tmp_path), Capped())
+
+
+def test_output_is_ascii_only():
+    import pathlib
+    for p in ("nhl/data/toi_splits.py", "nhl/props/toi_feat.py"):
+        txt = (pathlib.Path(__file__).resolve().parent.parent / p).read_bytes()
+        assert all(b < 128 for b in txt), p
```


## PR #188: feat(novig): forward-CLV slice gate + liability caps for the Novig shadow path (default off)

- URL: https://github.com/lmaynor/mlb-betting/pull/188 | State: OPEN, unmerged | Branch: `feat/novig-exec-gate` @ 402c6b05c -> main @ 6d325a67b

### PR body

## Summary
Safety layer for the roadmap item "automated cross-venue execution on Novig once a slice clears the 250-bet forward CLV gate". Code, tests and docs only. **No order path is added**, nothing deployed, no scheduler/job change, nothing written to GCS.

- `ev/novig/clv_gate.py`: per (sport, stat) forward CLV from the `novig` shadow-ledger fills + banked ParlayAPI closing quotes (`nfl.props.lines`). A slice is OPEN only when n >= 250 AND mean CLV > 0 AND lower bound of a two-sided 95% game-day-clustered t-CI > 0 AND the closing leave-Novig-out-consensus CLV is also > 0. No data / missing, stale or corrupt verdict file / unknown slice = CLOSED.
- `ev/novig/liability.py`: per-bet 1% / per-player 1.5% / per-game 3% of a notional bankroll, all `NOVIG_LIAB_*` overridable; the 0% pre-game fee is config (`fee_rate`) and only valid while the market's `fee.charged == WHEN_LIVE` (else `REJ_LIABILITY_FEE`). Shrinks or rejects, never enlarges. Kalshi RiskGate and the loosened DEMO RFQ caps untouched.
- `ev/novig/gate.py` + `run_pass(gate=...)`, env `NOVIG_GATE_ENABLED` (default off = path unchanged): caps apply to the shadow plan, decisions are annotated `inputs.exec_gate`, closed slices are not mirrored to the Novig PAPER sandbox. The CLV gate deliberately never blocks the production-priced shadow fill (it is the only source of forward CLV; gating it would deadlock at n=0).
- Docs: `docs/analysis/novig_exec_gate_2026-11-05.md`, CONTEXT.md s15.11.

## Current verdict (real ledger, computed 2026-11-05)
Every slice CLOSED. The ledger holds 2 filled Novig plans (NFL rec_yds, BUF@LAR 2026-10-12, one game day): mean CLV -1.10% vs Novig's own close, +2.70% vs closing consensus, no CI formable. nfl rush_yds / pass_yds / receptions / pass_tds: no data. No other sport has a Novig path.
Missing: a running shadow loop (manual laptop process, last write 2026-10-12), a durable GCS copy of the ledger, non-NFL Novig mappers.

## Test plan
- [x] Full suite: 3449 passed
- [x] New offline tests (47): t-quantile vs tables, cluster CI hand-computed, iid-vs-clustered, every gate condition, fail-closed verdict loading, closing-line edge cases, liability math, run_pass wiring on/off, source scan that the new modules contain no order/network/credential code
- [ ] Not verified: gate behaviour at n >= 250 on real data (none exists); `props_exec run --novig` end to end with the gate on (only via `run_pass` fakes); ParlayAPI's `novig` quote equalling Novig's order-book ask (inferred from the ~4% two-way hold)

🤖 Generated with [Claude Code](https://claude.com/claude-code)

### Commits

- 402c6b0 feat(novig): forward-CLV slice gate + per-game/per-player liability caps for the Novig shadow path (default off)

### Diffstat

```
CONTEXT.md                                  |  15 +
 docs/analysis/novig_exec_gate_2026-11-05.md | 127 ++++++++
 ev/novig/clv_gate.py                        | 434 ++++++++++++++++++++++++++++
 ev/novig/exec.py                            |  17 +-
 ev/novig/gate.py                            |  76 +++++
 ev/novig/liability.py                       | 121 ++++++++
 ev/props_exec.py                            |   8 +-
 tests/test_novig_clv_gate.py                | 252 ++++++++++++++++
 tests/test_novig_exec_gate.py               | 218 ++++++++++++++
 9 files changed, 1262 insertions(+), 6 deletions(-)
```

### Diff (1-line context)

#### CONTEXT.md (+15/-0)

```diff
diff --git a/CONTEXT.md b/CONTEXT.md
index 3b457df..9348c2f 100644
--- a/CONTEXT.md
+++ b/CONTEXT.md
@@ -3572,2 +3572,17 @@ Kai-Wei Teng, Sawyer Gipson-Long. `player_map.json` keys and
   study (docs/analysis/longshot_bias_2026-10-14.md): buying NO on cheap rungs lost money (reverse bias), not +EV.
+- **Novig execution gate (2026-11-05; code + offline tests only, default OFF, nothing deployed/scheduled/written to GCS).**
+  Safety layer for the roadmap item "automated cross-venue execution on Novig once a slice clears the 250-bet forward CLV gate".
+  `ev/novig/clv_gate.py` computes per (sport, stat) slice from the `novig` shadow-ledger fills + banked ParlayAPI closing quotes
+  (`nfl.props.lines`): n with a usable close, mean same-book price-ratio CLV, a game-day-CLUSTERED 95% t-CI, and a closing
+  leave-Novig-out-consensus confirmation. OPEN only when n >= 250 AND mean > 0 AND lower CI > 0 AND consensus CLV > 0; everything
+  else (no data, no/stale/corrupt verdict file, unknown slice) is CLOSED. `ev/novig/liability.py`: per-bet 1% / per-player 1.5% /
+  per-game 3% of a notional bankroll (`NOVIG_LIAB_*`), fee_rate 0.0 stated in config and valid only while the market's
+  `fee.charged == 'WHEN_LIVE'` (else `REJ_LIABILITY_FEE`); shrinks or rejects, never enlarges. `ev/novig/gate.py` +
+  `run_pass(gate=...)` (env `NOVIG_GATE_ENABLED`, off = path unchanged): caps apply to the shadow plan; every decision is annotated
+  `inputs.exec_gate`; a closed slice is not mirrored to the Novig PAPER sandbox. **The CLV gate never blocks the production-priced
+  shadow fill** -- that fill is the only source of forward CLV (gating it would deadlock at n=0). No order client or live path
+  was added (a test scans the new modules for order/network/credential code). **Current verdict: every slice CLOSED** -- the ledger
+  holds 2 filled Novig plans (NFL rec_yds, 2026-10-12), mean CLV -1.10% vs Novig's own close / +2.70% vs closing consensus, 1 game
+  day, no CI. Missing: a running shadow loop, a durable (GCS) copy of the ledger, any non-NFL Novig mapper. See
+  docs/analysis/novig_exec_gate_2026-11-05.md.
```

#### docs/analysis/novig_exec_gate_2026-11-05.md (+127/-0)

```diff
diff --git a/docs/analysis/novig_exec_gate_2026-11-05.md b/docs/analysis/novig_exec_gate_2026-11-05.md
new file mode 100644
index 0000000..c865a6f
--- /dev/null
+++ b/docs/analysis/novig_exec_gate_2026-11-05.md
@@ -0,0 +1,127 @@
+# Novig automated-execution gate: forward-CLV slice gate + liability caps (2026-11-05)
+
+Roadmap item: "Automated cross-venue execution on Novig: once a sport/stat slice clears the 250-bet forward CLV gate,
+route official plays to automated execution on 0%-fee pre-game venues (Novig) with per-game and per-player liability
+caps." This note covers the SAFETY LAYER only. Nothing here places, routes or sizes a real-money order, and nothing was
+deployed, scheduled, or written to GCS.
+
+## Verdict (computed 2026-11-05 on the real shadow ledger)
+
+**Every slice is CLOSED. Forward CLV for Novig plays CAN be computed from banked data, but there are 2 forward plays, not 250.**
+
+| slice          | status             | n usable / filled | game days | mean CLV (same-book close) | lower 95% CI | mean CLV vs closing consensus | open |
+|----------------|--------------------|-------------------|-----------|----------------------------|--------------|-------------------------------|------|
+| nfl\|rec_yds   | insufficient_data  | 2 / 2             | 1         | -1.10%                     | n/a (1 day)  | +2.70%                        | no   |
+| nfl\|rush_yds  | no_data            | 0 / 0             | 0         | -                          | -            | -                             | no   |
+| nfl\|pass_yds  | no_data            | 0 / 0             | 0         | -                          | -            | -                             | no   |
+| nfl\|receptions| no_data            | 0 / 0             | 0         | -                          | -            | -                             | no   |
+| nfl\|pass_tds  | no_data            | 0 / 0             | 0         | -                          | -            | -                             | no   |
+
+Every other sport (MLB, NBA, NHL, soccer, ...) has NO Novig path at all (`ev/novig/map.py` maps five NFL stats and
+`load_novig_legs` is hard-wired to NFL), so any slice outside the table is closed by default. The two numbers in the rec_yds
+row are an anecdote (two plays on one Monday-night game, Greg Dortch and Blake Corum receiving yards, both BUF@LAR on
+2026-10-12), not evidence: n=2, one cluster, opposite-sign readings of the two CLV definitions.
+
+Reproduce (read-only on the ledger, local raw mirror, no network beyond the `gcloud storage cp` that built the mirror):
+
+    gcloud storage cp 'gs://<bucket>/EVSweep/nfl_props/raw/2026-10-12/*' <mirror>/raw/2026-10-12/
+    python -m ev.novig.clv_gate compute --db ~/.kalshi_exec/ledger_nfl_props.sqlite --raw-dir <mirror> --out verdicts.json
+
+## The gate rule
+
+A slice `(sport, stat)` is OPEN only when ALL hold; anything else, including no data, no verdict file, a verdict older than
+72 hours, or a hand-edited file, is CLOSED (`ev/novig/clv_gate.py`):
+
+1. **n >= 250** forward Novig plans that FILLED in the shadow ledger (mode `novig`) AND have a usable closing line.
+   Bets whose close is unusable are dropped from n and counted in `coverage.dropped_reasons` (a line that moved off the point
+   or a stale last snapshot is not a clean close; this is a survivorship choice and is reported, not hidden).
+2. **mean CLV > 0.** CLV is the repo's standard same-book, same-side price ratio, `(decimal_entry / decimal_close - 1)`
+   (`mlb_core.odds.utils.clv_pct_from_prices`, but without rounding the entry price to a whole American number). Entry is the
+   shadow fill's all-in VWAP (`(filled_cost + fee) / fill_count`, fee 0 pre-game). Close is Novig's own quote for the same
+   (game, player, stat, line, side) in the last banked pre-kick ParlayAPI snapshot.
+3. **lower CI bound > 0.** CI choice: two-sided 95% interval of the mean, **cluster-robust by game day**,
+   `V = G/(G-1) * sum_g (sum_{i in g} (x_i - xbar))^2 / n^2`, Student-t on `G-1` degrees of freedom. A day is the cluster because
+   props within one game/day share game flow, injury news and line moves, so treating 250 props from 3 Sundays as 250
+   independent draws would overstate n (tested: a 300-bet, 3-day sample that an iid CI opens is closed by the clustered CI).
+   With fewer than 2 game days, or zero variance, the interval cannot be formed and the slice is closed. The t quantile is
+   implemented in the module (no scipy dependency; checked against table values in the tests).
+4. **Consensus confirmation** (extra restriction, `NOVIG_GATE_REQUIRE_CONSENSUS_CONFIRM`, default on): mean of
+   `closing leave-Novig-out consensus fair P(side) / entry price - 1` must also be > 0, so a stale Novig quote cannot open a
+   slice by itself.
+
+Usable close = the game's last banked pre-kick snapshot is within 60 min of kick (`nfl.props.lines.CLOSE_FRESH_MIN`; the sweep
+stops fetching a game ~20 min out, so this is a closing PROXY, never the true close), is later than the entry, still quotes the
+same line, and the quote's own `last_update` age is <= 30 min.
+
+The repo's existing paper -> live bar (`mlb_core.risk.clv.clv_verdict`: mean >= +2%, t > 2, n >= 100) is reported next to it
+(`t17`, evaluated with min_n 250 and the clustered t) for reference; this gate is the roadmap's, not a replacement for T17.
+
+## What data exists today, and what is missing
+
+Exists:
+- The Novig shadow ledger (`~/.kalshi_exec/ledger_nfl_props.sqlite`, sqlite on the laptop): per decision the player, stat, line,
+  side and ask; per order the fill VWAP. Mode `novig` = decided and paper-filled against the PRODUCTION public Novig book.
+  Mode `novig_paper` (sandbox) validates plumbing only and is never counted.
+- Banked ParlayAPI NFL prop payloads (`EVSweep/nfl_props/raw/{ET day}/...`, day folders 2026-10-04 through 2026-11-05) that
+  include Novig as a book with BOTH sides priced (about 8,000 Novig quote rows across the 18 snapshots of the 2026-10-12 game, ~3-4% two-way hold, so the
+  quotes look like asks, which is what a shadow taker pays). `nfl/props/lines.py` turns them into the closing-line tables.
+  Closing quotes were available for both 10-12 plays (last snapshot 31 min before kick).
+
+Missing (why n is 2):
+1. **Almost no forward plays.** The ledger's last write is 2026-10-12 (2 filled `novig` plans; 35 `REJ_EV_LOW`; 2,464
+   `REJ_BOOK_ILLIQUID`; how many of those pre-date the wide-book-on-consensus fix is not recorded). The shadow loop is a manually started laptop
+   process (`python -m ev.props_exec run --novig`), not a scheduled job, so nothing has accumulated since. 250 filled plans per slice
+   needs many game days of that loop running; the fill rate cannot be extrapolated from 2.
+2. **No durable copy of the ledger.** `publish_local` writes the quote-vs-consensus evidence CSVs and alerts to GCS, not the ledger.
+   The CLV gate therefore depends on one laptop file. Banking the ledger's `orders`/`decisions` (or at least a per-fill row with
+   player, stat, line, side, entry price, ts) to GCS nightly is the missing banking step. NOT done here (no GCS writes, no jobs).
+3. **NFL only.** No Novig market mapper, shadow loop or banked closes exist for NBA, NHL or MLB. A slice there cannot even
+   accumulate n.
+4. **The close is a proxy.** The banked snapshot cadence is ~15 min and stops ~20 min before kick, and exact-point keys mean a prop
+   whose main line moved has no close (dropped). Whether ParlayAPI's `novig` quote equals what the order book would have filled
+   at is inferred from the two-way hold, not verified against Novig's own book.
+5. **Paper fills are optimistic.** A shadow fill takes the visible production book at decision time with no latency, queue or
+   adverse selection (the ledger already flags wide-book fills as the likeliest stale/adverse ones). Positive CLV on shadow
+   fills is necessary, not sufficient, for live routing.
+
+## Liability caps (`ev/novig/liability.py`)
+
+Buying a $1-payout contract at price p costs p and that is the maximum loss, so liability == all-in cost. Caps are fractions of a
+notional bankroll (default $1,000) and every field is overridable with `NOVIG_LIAB_<FIELD>`:
+
+| cap              | default | dollars | note |
+|------------------|---------|---------|------|
+| per bet          | 1.0%    | $10     | |
+| per player       | 1.5%    | $15     | all stats of one player in one game/day |
+| per game         | 3.0%    | $30     | every position in the game; props in a game are correlated (Kalshi props shadow cap is 6%) |
+| minimum stake    | $2      | -       | a plan shrunk below this is rejected, not placed |
+
+`check_liability` shrinks a plan to the tightest cap or rejects it (`REJ_LIABILITY_CAP`, `_MIN`, `_FEE`); it can never enlarge one.
+The **0%-fee assumption lives in config**, not logic: `fee_rate = 0.0`, justified only while the market's own flag
+`fee.charged == 'WHEN_LIVE'` (`required_fee_charged`); a leg with any other flag is rejected with `REJ_LIABILITY_FEE`. Raising
+`fee_rate` raises the liability per contract. Existing exposure is read from the shadow ledger (`ledger_exposures`).
+The Kalshi `RiskGate` and the (deliberately loosened, DEMO-only) Kalshi RFQ caps are untouched.
+
+## Wiring (`ev/novig/gate.py`, `ev.novig.exec.run_pass(..., gate=...)`)
+
+Default OFF. `NOVIG_GATE_ENABLED=1` makes `props_exec run --novig` build the gate; otherwise `gate is None` and the pass is exactly
+what it was. When on, a PLAN that already passed every existing gate and the RiskGate is additionally:
+
+- checked against the liability caps (shrunk or rejected, in the shadow ledger too);
+- annotated `inputs.exec_gate = {slice, open, status, live_eligible, liability}` in the decision row;
+- for a slice that is not open, NOT mirrored to the Novig PAPER sandbox (`NOVIG_GATE_SKIP_CLOSED_PAPER`, default on).
+
+Deliberate design point: the CLV gate never blocks the production-priced SHADOW fill of a closed slice. That fill is the only
+source of forward CLV, so gating it would pin every slice at n=0 forever. `live_eligible` is an annotation for a future,
+separately reviewed executor; this PR adds no order client, no production endpoint, no credentials. The only order calls
+remain the existing paper-sandbox ones, and a test asserts the new modules contain no order/network/credential code.
+
+Verdict file: `NOVIG_GATE_VERDICT_FILE` (default `~/.kalshi_exec/novig_gate_verdicts.json`), written by
+`python -m ev.novig.clv_gate compute ... --out`, read once at startup; `python -m ev.novig.clv_gate status` prints it.
+
+## Not verified
+
+- The gate has only been run on 2 real plays; its behaviour at n >= 250 is exercised by synthetic tests, not real data.
+- `compute` was run against a local mirror (read-only `gcloud storage cp`) of the one day's raw payloads that has a ledger play; the full 2026-10-04..11-05 raw bank was not mirrored
+  because the ledger has no plays outside 2026-10-12.
+- Nothing was run against the live Novig API; `props_exec run --novig` with the gate on was exercised only through `run_pass` fakes.
```

#### ev/novig/clv_gate.py (+434/-0)

```diff
diff --git a/ev/novig/clv_gate.py b/ev/novig/clv_gate.py
new file mode 100644
index 0000000..b17eae1
--- /dev/null
+++ b/ev/novig/clv_gate.py
@@ -0,0 +1,434 @@
+"""
+ev.novig.clv_gate -- forward-CLV gate for Novig-venue plays, per (sport, stat) slice.
+
+ROADMAP RULE (the only thing this module decides): a slice may be routed to AUTOMATED execution on a 0%-fee pre-game
+venue only once it has cleared the forward CLV gate.  A slice is OPEN only when ALL of these hold:
+
+    n  >= min_n (250)   forward Novig plans that FILLED in the shadow ledger AND have a usable closing line
+    mean CLV > 0        same-book, same-side price-ratio CLV (mlb_core.odds.utils.clv_pct_from_prices definition)
+    lower CI bound > 0  two-sided `ci_level` (95%) interval of the mean, CLUSTERED BY GAME DAY with a t quantile on
+                        G-1 degrees of freedom (G = number of game days).  Props within one game / one day share
+                        game flow, injuries and line moves, so counting every bet as independent would overstate n.
+    consensus confirm   mean of (closing leave-Novig-out consensus fair P(side) / entry price - 1) is also > 0
+                        (config `require_consensus_confirm`, default on).  An extra restriction, not a loosening: a
+                        stale Novig quote must not be able to open a slice on its own.
+
+Everything else is CLOSED, including every slice that has no data at all (default closed).  This module never places or
+routes an order; it turns the shadow ledger + banked closing lines into a verdict table and answers `is_open()`.
+
+WHAT IS MEASURED.  Entry = the shadow fill's VWAP price (filled_cost / fill_count, $1-payout units, fee 0) from the
+`novig` ledger mode (decided and paper-filled against the PRODUCTION public Novig book).  Close = Novig's own quote for
+the same (game, player, stat, line, side) in the LAST banked pre-kick ParlayAPI snapshot of that game
+(`nfl.props.lines` tables, from `EVSweep/nfl_props/raw/**`).  Usable close = last snapshot is <= `close_fresh_min` before
+kick (the sweep stops fetching a game 20 min out, so this is a proxy, not the true close), taken AFTER the entry, the
+quote is still posted at the same line, and the quote's own `last_update` age is <= `close_quote_age_max_min`.
+Bets without a usable close are dropped from n (and counted in `coverage`) -- survivorship: a line that moved off
+the point is not a clean close.
+
+Verdict persistence: a local JSON file (NOVIG_GATE_VERDICT_FILE).  A missing, unreadable or stale file means CLOSED.
+No network, no GCS write, no credentials anywhere in this module.
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import math
+import os
+import sqlite3
+from dataclasses import dataclass, fields
+from datetime import datetime, timezone
+
+from ev.novig.map import STAT_BY_TYPE
+from ev.props import norm_name
+from mlb.execution.kalshi.config import _coerce
+from mlb_core.odds.utils import american_to_decimal
+from mlb_core.risk.clv import clv_verdict
+
+ENV_PREFIX = "NOVIG_GATE_"
+MODE = "novig"                                        # ledger mode of the production-priced shadow plans
+SPORT_STATS = {"nfl": tuple(sorted(set(STAT_BY_TYPE.values())))}   # the only slices a Novig mapper exists for today
+DEFAULT_VERDICT_FILE = os.path.expanduser("~/.kalshi_exec/novig_gate_verdicts.json")
+
+
+@dataclass(frozen=True)
+class GateConfig:
+    enabled: bool = False                  # NOVIG_GATE_ENABLED: default OFF; off == shadow/paper path is byte-for-byte unchanged
+    min_n: int = 250                       # roadmap: 250-bet forward CLV gate
+    ci_level: float = 0.95                 # two-sided; the LOWER bound must be > 0
+    require_consensus_confirm: bool = True
+    cons_min_books: int = 3                # leave-Novig-out books needed for the closing consensus
+    close_fresh_min: float = 60.0          # == nfl.props.lines.CLOSE_FRESH_MIN
+    close_quote_age_max_min: float = 30.0  # the closing Novig quote's own staleness
+    venue_book: str = "novig"              # book key of the venue in the banked ParlayAPI payloads
+    verdict_file: str = DEFAULT_VERDICT_FILE
+    verdict_max_age_h: float = 72.0        # an older verdict file is treated as no verdict (closed)
+    skip_closed_paper: bool = True         # closed slice: do not mirror the plan to the Novig PAPER sandbox
+
+
+def load_gate_config(env=None) -> GateConfig:
+    """GateConfig from NOVIG_GATE_<FIELD> env vars (same convention as the Kalshi KEXEC_ config)."""
+    env = os.environ if env is None else env
+    defaults, kwargs = GateConfig(), {}
+    for f in fields(GateConfig):
+        raw = env.get(f"{ENV_PREFIX}{f.name.upper()}")
+        if raw not in (None, ""):
+            kwargs[f.name] = _coerce(raw, getattr(defaults, f.name))
+    return GateConfig(**kwargs)
+
+
+# ----------------------------------------------------------------------------------------------- statistics (no scipy)
+def _betacf(a: float, b: float, x: float) -> float:
+    tiny = 1e-300
+    qab, qap, qam = a + b, a + 1.0, a - 1.0
+    c, d = 1.0, 1.0 - qab * x / qap
+    d = 1.0 / (d if abs(d) > tiny else tiny)
+    h = d
+    for m in range(1, 300):
+        m2 = 2 * m
+        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
+        d = 1.0 + aa * d
+        d = 1.0 / (d if abs(d) > tiny else tiny)
+        c = 1.0 + aa / c
+        c = c if abs(c) > tiny else tiny
+        h *= d * c
+        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
+        d = 1.0 + aa * d
+        d = 1.0 / (d if abs(d) > tiny else tiny)
+        c = 1.0 + aa / c
+        c = c if abs(c) > tiny else tiny
+        delta = d * c
+        h *= delta
+        if abs(delta - 1.0) < 3e-14:
+            break
+    return h
+
+
+def _betai(a: float, b: float, x: float) -> float:
+    """Regularized incomplete beta I_x(a, b)."""
+    if x <= 0.0:
+        return 0.0
+    if x >= 1.0:
+        return 1.0
+    ln_bt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
+    bt = math.exp(ln_bt)
+    if x < (a + 1.0) / (a + b + 2.0):
+        return bt * _betacf(a, b, x) / a
+    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b
+
+
+def t_cdf(t: float, df: float) -> float:
+    x = df / (df + t * t)
+    tail = 0.5 * _betai(df / 2.0, 0.5, x)                       # P(T > |t|)
+    return 1.0 - tail if t > 0 else tail
+
+
+def t_ppf(p: float, df: float) -> float:
+    """Student-t quantile by bisection on the exact CDF (accurate to ~1e-9; df >= 1)."""
+    lo, hi = 0.0, 1.0
+    while t_cdf(hi, df) < p:
+        hi *= 2.0
+        if hi > 1e9:
+            break
+    for _ in range(200):
+        mid = 0.5 * (lo + hi)
+        if t_cdf(mid, df) < p:
+            lo = mid
+        else:
+            hi = mid
+    return 0.5 * (lo + hi)
+
+
+def cluster_mean_ci(values, clusters, level: float = 0.95) -> dict:
+    """Mean of `values` with a cluster-robust SE: V = G/(G-1) * sum_g (sum_{i in g}(x_i - xbar))^2 / n^2, t quantile on
+    G-1 df.  G < 2 clusters (or zero variance) -> se / t / ci are None: the interval cannot be formed, which the gate
+    treats as NOT open.  A day is the cluster; this is conservative when only a few game days exist (t_{G-1} is wide)."""
+    n = len(values)
+    if n == 0:
+        return {"n": 0, "n_clusters": 0, "mean": None, "se": None, "t": None, "df": None, "ci_lo": None, "ci_hi": None}
+    mean = sum(values) / n
+    sums: dict = {}
+    for x, g in zip(values, clusters):
+        sums[g] = sums.get(g, 0.0) + (x - mean)
+    big_g = len(sums)
+    out = {"n": n, "n_clusters": big_g, "mean": mean, "se": None, "t": None, "df": None, "ci_lo": None, "ci_hi": None}
+    if big_g < 2:
+        return out
+    var = big_g / (big_g - 1.0) * sum(s * s for s in sums.values()) / (n * n)
+    if var <= 1e-18:
+        return out
+    se = math.sqrt(var)
+    crit = t_ppf(0.5 + level / 2.0, big_g - 1)
+    out.update(se=se, t=mean / se, df=big_g - 1, ci_lo=mean - crit * se, ci_hi=mean + crit * se)
+    return out
+
+
+# ----------------------------------------------------------------------------------------------- shadow ledger -> bets
+def ledger_bets(conn, mode: str = MODE) -> list:
+    """Filled shadow plans of one ledger mode, joined to their decision (which carries player/stat/line).
+    `conn` is a sqlite3 connection with row_factory=sqlite3.Row (Ledger._c, or a read-only connection).
+    The paper-sandbox mode ('novig_paper') validates plumbing, not edge, and is never read here."""
+    rows = conn.execute(
+        "SELECT o.intent_id, o.day, o.ts, o.game_pk, o.side, o.fill_count, o.filled_cost, o.fee, d.inputs_json "
+        "FROM orders o JOIN decisions d ON d.intent_id = o.intent_id AND d.mode = o.mode "
+        "AND d.outcome IN ('EXECUTED','PARTIAL') WHERE o.mode = ? AND o.fill_count > 0 "
+        "GROUP BY o.intent_id ORDER BY o.ts", (mode,)).fetchall()
+    out = []
+    for r in rows:
+        try:
+            inp = json.loads(r["inputs_json"] or "{}")
+            gk = str(r["game_pk"])
+            out.append({"intent_id": r["intent_id"], "day": r["day"], "ts": r["ts"], "game_key": gk,
+                        "sport": gk.split(":")[0], "stat": str(inp["stat"]), "player_norm": norm_name(inp["player"]),
+                        "line": float(inp["line"]), "side": r["side"],
+                        "entry_price": (float(r["filled_cost"]) + float(r["fee"] or 0.0)) / float(r["fill_count"]), "units": float(r["fill_count"]),
+                        "cost": float(r["filled_cost"]), "fee": float(r["fee"] or 0.0)})
+        except (KeyError, TypeError, ValueError, ZeroDivisionError):
+            continue                                                       # unparsable row: not a countable bet
+    return out
+
+
+# ----------------------------------------------------------------------------------------------- closing lines
+def _utc(ts) -> datetime:
+    d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
+    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
+
+
+def _pt(x) -> float:
+    return round(float(x), 3)
+
+
+def attach_closing(bets: list, series, books, cfg: GateConfig) -> list:
+    """Adds close fields to each bet (never mutates the input): clv_pct, clv_cons_pct, close_ts, close_lead_min and
+    `close_reason` (None = usable close for the primary CLV; else why not).  `series` / `books` are the
+    nfl.props.lines.build_lines tables (PRE-KICK ONLY).  Pure: no I/O."""
+    last: dict = {}                                    # game_key -> (snap_ts, mins_to_kick) of the LAST pre-kick snapshot
+    if series is not None and len(series):
+        for gk, g in series.groupby("game_key"):
+            ts = g["snap_ts"].max()
+            last[gk] = (ts, float(g.loc[g["snap_ts"] == ts, "mins_to_kick"].min()))
+    quotes: dict = {}                                  # (gk, player_norm, stat, point) -> (over, under, age_min) of the venue at close
+    if books is not None and len(books):
+        b = books[books["book"] == cfg.venue_book]
+        for r in b.itertuples(index=False):
+            if r.game_key in last and r.snap_ts == last[r.game_key][0]:
+                quotes[(r.game_key, r.player_norm, r.stat, _pt(r.point))] = (r.over, r.under, r.age_min)
+    fair: dict = {}                                    # same key -> closing per-book fair P(over)
+    if series is not None and len(series):
+        for r in series.itertuples(index=False):
+            if r.game_key in last and r.snap_ts == last[r.game_key][0]:
+                fair[(r.game_key, r.player_norm, r.stat, _pt(r.point))] = r.book_fair
+    out = []
+    for bet in bets:
+        b = dict(bet, clv_pct=None, clv_cons_pct=None, close_ts=None, close_lead_min=None, close_reason=None)
+        out.append(b)
+        if bet["game_key"] not in last:
+            b["close_reason"] = "no_closing_snapshot"
+            continue
+        cts, lead = last[bet["game_key"]]
+        b["close_ts"], b["close_lead_min"] = cts.isoformat(), lead
+        if lead > cfg.close_fresh_min:
+            b["close_reason"] = "close_stale"
+            continue
+        if cts <= _utc(bet["ts"]):
+            b["close_reason"] = "entry_after_close"
+            continue
+        key = (bet["game_key"], bet["player_norm"], bet["stat"], _pt(bet["line"]))
+        q = quotes.get(key)
+        if q is None:
+            b["close_reason"] = "quote_gone_at_close"
+        else:
+            over, under, age = q
+            price = over if bet["side"] == "yes" else under
+            if price is None or price != price:
+                b["close_reason"] = "side_not_quoted_at_close"
+            elif age is None or age != age or float(age) > cfg.close_quote_age_max_min:
+                b["close_reason"] = "close_quote_stale_or_age_unknown"
+            else:
+                # (1/entry)/dec_close - 1: identical to clv_pct_from_prices(entry_american, close_american) without
+                # rounding the entry price to a whole American number.
+                b["clv_pct"] = round(((1.0 / bet["entry_price"]) / american_to_decimal(price) - 1.0) * 100.0, 4)
+        bf = fair.get(key)
+        if bf:
+            from ev.novig.exec import leave_out
+            lo = leave_out({"book_fair": json.loads(bf) if isinstance(bf, str) else bf}, exclude=frozenset({cfg.venue_book}))
+            if lo is not None and lo["n_books"] >= cfg.cons_min_books:
+                p_side = lo["p_over"] if bet["side"] == "yes" else 1.0 - lo["p_over"]
+                b["clv_cons_pct"] = round((p_side / bet["entry_price"] - 1.0) * 100.0, 4)
+    return out
+
+
+# ----------------------------------------------------------------------------------------------- verdicts
+def slice_key(sport: str, stat: str) -> str:
+    return f"{sport}|{stat}"
+
+
+def slice_verdict(bets: list, cfg: GateConfig) -> dict:
+    """One slice's gate result from bets that already went through attach_closing."""
+    n_bets = len(bets)
+    used = [b for b in bets if b["clv_pct"] is not None]
+    stats = cluster_mean_ci([b["clv_pct"] for b in used], [b["day"] for b in used], cfg.ci_level)
+    cons = [b for b in bets if b["clv_cons_pct"] is not None]
+    cstats = cluster_mean_ci([b["clv_cons_pct"] for b in cons], [b["day"] for b in cons], cfg.ci_level)
+    res = {"n_bets": n_bets, "n": stats["n"], "n_days": stats["n_clusters"], "mean_clv_pct": stats["mean"],
+           "se": stats["se"], "t_clustered": stats["t"], "ci_lo": stats["ci_lo"], "ci_hi": stats["ci_hi"],
+           "ci_level": cfg.ci_level, "cons_n": cstats["n"], "mean_clv_cons_pct": cstats["mean"],
+           "cons_ci_lo": cstats["ci_lo"], "min_n": cfg.min_n}
+    res["t17"] = clv_verdict(stats["mean"], None if stats["t"] is None else round(stats["t"], 3), stats["n"], min_n=cfg.min_n)
+    reasons = []
+    if n_bets == 0:
+        status, reasons = "no_data", ["no filled forward Novig plans in this slice"]
+    elif stats["n"] < cfg.min_n:
+        status = "insufficient_data"
+        reasons = [f"n={stats['n']} < {cfg.min_n} (bets with a usable close; {n_bets} filled)"]
+    else:
+        if not stats["mean"] > 0:
+            reasons.append("mean CLV <= 0")
+        if stats["ci_lo"] is None:
+            reasons.append("CI not formable (< 2 game days or zero variance)")
+        elif not stats["ci_lo"] > 0:
+            reasons.append(f"lower {cfg.ci_level:.0%} CI bound {stats['ci_lo']:+.2f}% <= 0")
+        confirm_ok = (not cfg.require_consensus_confirm) or (cstats["mean"] is not None and cstats["mean"] > 0)
+        if reasons:
+            status = "closed_no_edge"
+        elif not confirm_ok:
+            status, reasons = "closed_unconfirmed", ["closing-consensus CLV is not positive (or not computable)"]
+        else:
+            status = "open"
+    res["status"], res["open"], res["reasons"] = status, status == "open", reasons
+    return res
+
+
+def compute_verdicts(bets: list, series, books, cfg: GateConfig, now: datetime | None = None) -> dict:
+    """The full verdict table.  Every known slice (SPORT_STATS) is listed even with no data; any slice seen in the
+    ledger is added.  Unlisted slices are closed by default (`SliceGate.is_open`)."""
+    now = now or datetime.now(timezone.utc)
+    withc = attach_closing(bets, series, books, cfg)
+    groups: dict = {slice_key(s, st): [] for s, stats in SPORT_STATS.items() for st in stats}
+    for b in withc:
+        groups.setdefault(slice_key(b["sport"], b["stat"]), []).append(b)
+    drop: dict = {}
+    for b in withc:
+        if b["close_reason"] is not None:
+            drop[b["close_reason"]] = drop.get(b["close_reason"], 0) + 1
+    return {"computed_at": now.isoformat(),
+            "rule": {"min_n": cfg.min_n, "mean_clv_gt": 0, "ci_level": cfg.ci_level, "ci": "two-sided, cluster-robust by game day, t(G-1)",
+                     "lower_ci_gt": 0, "require_consensus_confirm": cfg.require_consensus_confirm,
+                     "close_fresh_min": cfg.close_fresh_min, "close_quote_age_max_min": cfg.close_quote_age_max_min},
+            "coverage": {"filled_bets": len(withc), "with_usable_close": sum(1 for b in withc if b["clv_pct"] is not None),
+                         "dropped_reasons": drop},
+            "slices": {k: slice_verdict(v, cfg) for k, v in sorted(groups.items())}}
+
+
+def write_verdicts(path: str, verdicts: dict) -> None:
+    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
+    tmp = path + ".tmp"
+    with open(tmp, "w", encoding="ascii") as f:
+        json.dump(verdicts, f, indent=1, sort_keys=True, default=str)
+    os.replace(tmp, path)
+
+
+class SliceGate:
+    """Answers `is_open(sport, stat)` from a verdict table.  FAIL CLOSED: no table, a stale table, an unknown slice or
+    anything but status == 'open' means closed."""
+
+    def __init__(self, cfg: GateConfig, verdicts: dict | None, now: datetime | None = None):
+        self.cfg, self.verdicts = cfg, verdicts or {}
+        now = now or datetime.now(timezone.utc)
+        self.stale = True
+        try:
+            age_h = (now - _utc(self.verdicts["computed_at"])).total_seconds() / 3600.0
+            self.stale = age_h > cfg.verdict_max_age_h or age_h < -1.0
+        except (KeyError, ValueError, TypeError):
+            pass
+
+    @classmethod
+    def load(cls, cfg: GateConfig, now: datetime | None = None) -> "SliceGate":
+        try:
+            with open(cfg.verdict_file, encoding="ascii") as f:
+                v = json.load(f)
+        except (OSError, ValueError):
+            v = None
+        return cls(cfg, v if isinstance(v, dict) else None, now)
+
+    def status(self, sport: str, stat: str) -> dict:
+        k = slice_key(sport, stat)
+        if not self.verdicts:
+            return {"slice": k, "open": False, "status": "no_verdict"}
+        if self.stale:
+            return {"slice": k, "open": False, "status": "stale_verdict"}
+        row = (self.verdicts.get("slices") or {}).get(k)
+        if not isinstance(row, dict):
+            return {"slice": k, "open": False, "status": "no_data"}
+        return {"slice": slice_key(sport, stat), "open": bool(row.get("open")) and row.get("status") == "open",
+                "status": row.get("status"), "n": row.get("n"), "mean_clv_pct": row.get("mean_clv_pct"),
+                "ci_lo": row.get("ci_lo")}
+
+    def is_open(self, sport: str, stat: str) -> bool:
+        return bool(self.status(sport, stat)["open"])
+
+
+# ----------------------------------------------------------------------------------------------- CLI (local files only)
+def _readonly_conn(path: str) -> sqlite3.Connection:
+    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
+    c.row_factory = sqlite3.Row
+    return c
+
+
+def _dir_source(root: str):
+    """(lister, reader) over a local mirror laid out <root>/raw/<ET day>/<event>_<HHMMSS>.json."""
+    from pathlib import Path
+    base = Path(root)
+    return (lambda prefix: sorted(str(p.relative_to(base)) for p in base.rglob("*.json")),
+            lambda key: (base / key).read_bytes())
+
+
+def render(verdicts: dict) -> str:
+    cov = verdicts["coverage"]
+    lines = [f"computed_at {verdicts['computed_at']}  filled bets {cov['filled_bets']}  with usable close "
+             f"{cov['with_usable_close']}  dropped {cov['dropped_reasons']}",
+             f"{'slice':<16}{'status':<20}{'n/bets':<10}{'days':<6}{'meanCLV%':<10}{'loCI%':<9}{'consCLV%':<10}open"]
+    f = lambda x: "  -" if x is None else f"{x:+.2f}"           # noqa: E731
+    for k, v in verdicts["slices"].items():
+        lines.append(f"{k:<16}{v['status']:<20}{str(v['n']) + '/' + str(v['n_bets']):<10}{v['n_days']:<6}"
+                     f"{f(v['mean_clv_pct']):<10}{f(v['ci_lo']):<9}{f(v['mean_clv_cons_pct']):<10}{v['open']}")
+    return "\n".join(lines)
+
+
+def main(argv=None) -> int:
+    ap = argparse.ArgumentParser(description="Novig forward-CLV gate (offline; reads a LOCAL ledger + LOCAL raw mirror)")
+    sub = ap.add_subparsers(dest="cmd", required=True)
+    c = sub.add_parser("compute", help="build the verdict table from a ledger and a local raw-payload mirror")
+    c.add_argument("--db", required=True, help="shadow ledger sqlite (opened read-only)")
+    c.add_argument("--raw-dir", default=None, help="local mirror laid out <dir>/raw/<ET day>/<event>_<HHMMSS>.json "
+                                                  "(gcloud storage cp of EVSweep/nfl_props/raw/<day>/*); omit = no closing data")
+    c.add_argument("--start", default=None)
+    c.add_argument("--end", default=None)
+    c.add_argument("--out", default=None, help="write the verdict JSON here (default: print only)")
+    s = sub.add_parser("status", help="print the verdict file the executor would read")
+    s.add_argument("--file", default=None)
+    a = ap.parse_args(argv)
+    cfg = load_gate_config()
+    if a.cmd == "status":
+        path = a.file or cfg.verdict_file
+        gate = SliceGate.load(GateConfig(**{**cfg.__dict__, "verdict_file": path}))
+        print(f"verdict file {path}: stale_or_missing={gate.stale}")
+        if gate.verdicts:
+            print(render(gate.verdicts))
+        return 0
+    bets = ledger_bets(_readonly_conn(a.db))
+    series = books = None
+    if a.raw_dir:
+        from nfl.props import lines as L
+        lister, reader = _dir_source(a.raw_dir)
+        series, books, _ = L.build_from_source(lister, reader, a.start, a.end, 0.0, False)
+    v = compute_verdicts(bets, series, books, cfg)
+    print(render(v))
+    if a.out:
+        write_verdicts(a.out, v)
+        print("wrote", a.out)
+    return 0
+
+
+if __name__ == "__main__":
+    raise SystemExit(main())
```

#### ev/novig/exec.py (+13/-4)

```diff
diff --git a/ev/novig/exec.py b/ev/novig/exec.py
index 5e38fe0..d19157e 100644
--- a/ev/novig/exec.py
+++ b/ev/novig/exec.py
@@ -139,3 +139,7 @@ def _paper_attempt(venue, paper_risk, ledger, day, leg, xl, d) -> dict | None:
 def run_pass(*, snap_ts: str, cands: list, cfg, nc: NovigClient, ledger, risk, clock=None, pace_s: float = 0.7,
-             paper_venue=None, paper_risk=None) -> dict:
+             paper_venue=None, paper_risk=None, gate=None) -> dict:
+    """`gate` (ev.novig.gate.NovigExecGate, default None == off) can only ADD restrictions to a PLAN that already passed
+    every gate and the RiskGate: liability caps (shrink / reject) and a forward-CLV slice annotation that can also skip
+    the PAPER-sandbox mirror. It never blocks the production-priced shadow fill of a closed slice (that is the evidence
+    the gate is computed from) and it adds no order path."""
     clock = clock or (lambda: datetime.now(timezone.utc))
@@ -180,2 +184,3 @@ def run_pass(*, snap_ts: str, cands: list, cfg, nc: NovigClient, ledger, risk, c
                     d.outcome, d.reason = why, "risk gate"
+        review = gate.review(ledger=ledger, day=day, mode=MODE, leg=leg, d=d) if gate is not None and d.outcome == "PLAN" else None
         ack = None
@@ -194,3 +199,4 @@ def run_pass(*, snap_ts: str, cands: list, cfg, nc: NovigClient, ledger, risk, c
                 ledger.kv_set(f"grp:{day}:{group}", d.intent_id)
-            if paper_venue is not None and paper_risk is not None and not paper_risk.killed:
+            if (paper_venue is not None and paper_risk is not None and not paper_risk.killed
+                    and not (review is not None and review.skip_paper)):
                 try:
@@ -220,4 +226,7 @@ def run_pass(*, snap_ts: str, cands: list, cfg, nc: NovigClient, ledger, risk, c
                              "cost": ack.filled_cost if ack else 0, "outcome": d.outcome})
-    return {"day": day, "considered": len(cands), "hist": hist, "executed": executed, "alerts": alerts,
-            "killed": risk.killed, "paper_orders": paper_sent}
+    out = {"day": day, "considered": len(cands), "hist": hist, "executed": executed, "alerts": alerts,
+           "killed": risk.killed, "paper_orders": paper_sent}
+    if gate is not None:
+        out["gate"] = gate.summary()
+    return out
```

#### ev/novig/gate.py (+76/-0)

```diff
diff --git a/ev/novig/gate.py b/ev/novig/gate.py
new file mode 100644
index 0000000..0919653
--- /dev/null
+++ b/ev/novig/gate.py
@@ -0,0 +1,76 @@
+"""
+ev.novig.gate -- the optional restriction layer ev.novig.exec.run_pass consults for each Novig PLAN.
+
+Default OFF (NOVIG_GATE_ENABLED unset): load_exec_gate() returns None and run_pass is exactly what it was.
+When ON it can only ADD restrictions to the existing shadow / paper path:
+
+  1. Liability caps (ev.novig.liability): a PLAN that breaches the per-bet / per-player / per-game caps is shrunk to fit
+     or turned into REJ_LIABILITY_*.  Applied to the shadow fill as well, so the shadow ledger never records exposure the
+     caps would not allow a live order to carry.
+  2. Forward-CLV slice gate (ev.novig.clv_gate): every decision is ANNOTATED with `inputs.exec_gate` =
+     {slice, open, status, live_eligible}.  A slice that is not open is NOT live-eligible; with `skip_closed_paper`
+     (default on) its plan is also not mirrored to the Novig PAPER sandbox.  The production-priced SHADOW fill is never
+     blocked by the CLV gate: it is the only source of the forward CLV the gate needs, so gating it would deadlock every
+     slice at n=0.
+
+There is no order client here and no live-routing code: `live_eligible` is an annotation for a future, separately reviewed
+executor.  Nothing in this module can place, route or size a real-money order.
+"""
+
+from __future__ import annotations
+
+from dataclasses import dataclass, replace
+from datetime import datetime
+
+from ev.novig.clv_gate import GateConfig, SliceGate, load_gate_config
+from ev.novig.liability import LiabilityConfig, check_liability, ledger_exposures, load_liability_config
+
+
+@dataclass
+class GateReview:
+    decision: object                       # the (possibly shrunk / rejected) gates.Decision
+    skip_paper: bool = False
+    note: dict | None = None
+
+
+class NovigExecGate:
+    def __init__(self, cfg: GateConfig, liab: LiabilityConfig, slices: SliceGate):
+        self.cfg, self.liab, self.slices = cfg, liab, slices
+        self.counts = {"closed_annotated": 0, "paper_skipped_closed": 0, "liability_shrunk": 0, "liability_rejected": 0}
+
+    def summary(self) -> dict:
+        return dict(self.counts, verdict_stale=self.slices.stale)
+
+    def review(self, *, ledger, day: str, mode: str, leg, d) -> GateReview:
+        """`d` is a gates.Decision whose outcome is 'PLAN' (every existing gate and the RiskGate already passed)."""
+        liab_note = None
+        res = check_liability(self.liab, contracts=d.plan.contracts, price=d.plan.limit_price, game_key=leg.game_key,
+                              player_norm=leg.player_norm, exposures=ledger_exposures(ledger, day, mode),
+                              fee_charged=leg.fee_charged)
+        if not res.allowed:
+            d.outcome, d.reason = res.reason, f"liability cap ({res.binding})"
+            self.counts["liability_rejected"] += 1
+            liab_note = {"allowed": False, "binding": res.binding}
+        elif res.contracts < d.plan.contracts:
+            d.plan = replace(d.plan, contracts=res.contracts, stake=res.contracts * d.plan.cost_per_contract)
+            self.counts["liability_shrunk"] += 1
+            liab_note = {"allowed": True, "shrunk_to": res.contracts, "binding": res.binding}
+        st = self.slices.status(leg.game_key.split(":")[0], leg.stat)
+        note = {"slice": st["slice"], "open": st["open"], "status": st["status"],
+                "live_eligible": bool(st["open"]) and res.allowed, "liability": liab_note}
+        d.inputs["exec_gate"] = note
+        skip = False
+        if not st["open"]:
+            self.counts["closed_annotated"] += 1
+            skip = self.cfg.skip_closed_paper
+            if skip and d.outcome == "PLAN":
+                self.counts["paper_skipped_closed"] += 1
+        return GateReview(d, skip, note)
+
+
+def load_exec_gate(env=None, now: datetime | None = None) -> NovigExecGate | None:
+    """None unless NOVIG_GATE_ENABLED is on.  The verdict file is read once, at construction (fail closed)."""
+    cfg = load_gate_config(env)
+    if not cfg.enabled:
+        return None
+    return NovigExecGate(cfg, load_liability_config(env), SliceGate.load(cfg, now))
```

#### ev/novig/liability.py (+121/-0)

```diff
diff --git a/ev/novig/liability.py b/ev/novig/liability.py
new file mode 100644
index 0000000..3580092
--- /dev/null
+++ b/ev/novig/liability.py
@@ -0,0 +1,121 @@
+"""
+ev.novig.liability -- per-bet / per-player / per-game LIABILITY caps for Novig plans (pure functions + one ledger read).
+
+Buying a $1-payout binary at price p costs p (+ fee) and that cost is the whole maximum loss, so liability == all-in cost.
+The fee model is CONFIG, not logic: `LiabilityConfig.fee_rate` (default 0.0) is the pre-game taker fee as a fraction of
+cost, justified only while the market's `fee.charged == 'WHEN_LIVE'` (Novig charges its coefficient only in play).  A leg
+whose `fee_charged` differs from `required_fee_charged` is REJECTED, so the 0% assumption can never silently apply to a
+market that charges pre-game.
+
+Caps are fractions of a NOTIONAL bankroll and every one is overridable with a NOVIG_LIAB_<FIELD> env var (same shape as
+the Kalshi executor's KEXEC_ config).  The defaults are deliberately tighter than the Kalshi props shadow caps
+(ev.props_config: 6% per game): 1% per bet, 1.5% per player, 3% per game.  They only RESTRICT -- check_liability can
+shrink or reject a plan, never enlarge one.  Nothing here touches the Kalshi RiskGate or the (loosened, DEMO-only)
+Kalshi RFQ caps.
+"""
+
+from __future__ import annotations
+
+import json
+import math
+import os
+from dataclasses import dataclass, fields
+
+from ev.props import norm_name
+from mlb.execution.kalshi.config import _coerce
+
+ENV_PREFIX = "NOVIG_LIAB_"
+
+
+@dataclass(frozen=True)
+class LiabilityConfig:
+    bankroll: float = 1000.0               # notional dollars the percentages apply to
+    fee_rate: float = 0.0                  # pre-game taker fee as a fraction of cost: 0%-fee assumption, stated here
+    required_fee_charged: str = "WHEN_LIVE"   # the venue market flag that justifies fee_rate (NovigLeg.fee_charged)
+    per_bet_cap_pct: float = 0.01
+    per_player_cap_pct: float = 0.015      # all stats of one player in one game/day
+    per_game_cap_pct: float = 0.03         # every position in one game: props in a game are correlated
+    min_stake: float = 2.0                 # a shrunk order below this is rejected, not placed
+
+    @property
+    def per_bet_cap(self) -> float:
+        return self.bankroll * self.per_bet_cap_pct
+
+    @property
+    def per_player_cap(self) -> float:
+        return self.bankroll * self.per_player_cap_pct
+
+    @property
+    def per_game_cap(self) -> float:
+        return self.bankroll * self.per_game_cap_pct
+
+
+def load_liability_config(env=None) -> LiabilityConfig:
+    env = os.environ if env is None else env
+    defaults, kwargs = LiabilityConfig(), {}
+    for f in fields(LiabilityConfig):
+        raw = env.get(f"{ENV_PREFIX}{f.name.upper()}")
+        if raw not in (None, ""):
+            kwargs[f.name] = _coerce(raw, getattr(defaults, f.name))
+    return LiabilityConfig(**kwargs)
+
+
+@dataclass(frozen=True)
+class Exposure:
+    game_key: str
+    player_norm: str
+    stat: str
+    cost: float                            # all-in dollars already at risk
+
+
+@dataclass(frozen=True)
+class LiabilityResult:
+    allowed: bool
+    contracts: int                         # whole $1-payout contracts allowed (0 when rejected)
+    stake: float                           # all-in liability of those contracts
+    reason: str = ""                       # "" | REJ_LIABILITY_FEE | REJ_LIABILITY_CAP | REJ_LIABILITY_MIN
+    binding: str | None = None             # which cap limited the size: bet | player | game
+    headroom: dict | None = None
+
+
+def unit_liability(price: float, cfg: LiabilityConfig) -> float:
+    """Max loss of ONE $1-payout contract bought at `price`."""
+    return price * (1.0 + cfg.fee_rate)
+
+
+def check_liability(cfg: LiabilityConfig, *, contracts: int, price: float, game_key: str, player_norm: str,
+                    exposures, fee_charged: str = "WHEN_LIVE") -> LiabilityResult:
+    """Size a plan DOWN to the tightest cap, or reject it.  `price` is the plan's worst-case per-contract price (its IOC
+    limit), so the liability is an upper bound on what a fill can cost.  `exposures`: Exposure rows already held today."""
+    if fee_charged != cfg.required_fee_charged:
+        return LiabilityResult(False, 0, 0.0, "REJ_LIABILITY_FEE")
+    if not (0.0 < price < 1.0) or contracts <= 0:
+        return LiabilityResult(False, 0, 0.0, "REJ_LIABILITY_CAP")
+    held_player = sum(e.cost for e in exposures if e.game_key == game_key and e.player_norm in (player_norm, ""))   # unknown player: counts against everyone
+    held_game = sum(e.cost for e in exposures if e.game_key == game_key)
+    room = {"bet": cfg.per_bet_cap, "player": cfg.per_player_cap - held_player, "game": cfg.per_game_cap - held_game}
+    binding = min(room, key=room.get)
+    head = max(0.0, room[binding])
+    per = unit_liability(price, cfg)
+    n = min(int(contracts), int(math.floor(head / per + 1e-9)))
+    if n <= 0 or n * per < cfg.min_stake - 1e-9:
+        return LiabilityResult(False, 0, 0.0, "REJ_LIABILITY_CAP" if n <= 0 else "REJ_LIABILITY_MIN", binding, room)
+    return LiabilityResult(True, n, n * per, "", binding if n < contracts else None, room)
+
+
+def ledger_exposures(ledger, day: str, mode: str) -> list:
+    """Filled cost already held today in one ledger mode, per (game, player, stat).  Read-only SQL on the ledger."""
+    with ledger._lock:
+        rows = ledger._c.execute(
+            "SELECT o.game_pk, o.filled_cost, o.fee, d.inputs_json FROM orders o "
+            "LEFT JOIN decisions d ON d.intent_id = o.intent_id AND d.mode = o.mode AND d.outcome IN ('EXECUTED','PARTIAL') "
+            "WHERE o.day = ? AND o.mode = ? AND o.fill_count > 0 GROUP BY o.intent_id", (day, mode)).fetchall()
+    out = []
+    for r in rows:
+        try:
+            inp = json.loads(r["inputs_json"] or "{}")
+            player, stat = norm_name(inp.get("player") or ""), str(inp.get("stat") or "")
+        except (TypeError, ValueError):
+            player, stat = "", ""
+        out.append(Exposure(str(r["game_pk"]), player, stat, float(r["filled_cost"] or 0.0) + float(r["fee"] or 0.0)))
+    return out
```

#### ev/props_exec.py (+6/-2)

```diff
diff --git a/ev/props_exec.py b/ev/props_exec.py
index e6a277e..f87c8fb 100644
--- a/ev/props_exec.py
+++ b/ev/props_exec.py
@@ -442,3 +442,3 @@ def main(argv=None) -> int:
     until = datetime.fromisoformat(a.until.replace("Z", "+00:00")) if a.until else None
-    nc = nrisk = novig_legs = None
+    nc = nrisk = novig_legs = ngate = None
     paper_venue = paper_risk = paper_legs = None
@@ -456,2 +456,6 @@ def main(argv=None) -> int:
         nrisk = RiskGate(cfg, ledger, "novig")
+        from ev.novig.gate import load_exec_gate
+        ngate = load_exec_gate()                  # None unless NOVIG_GATE_ENABLED=1; restrictions only (ev/novig/gate.py)
+        if ngate is not None:
+            log.info("NOVIG exec gate ON: liability caps + forward-CLV slice annotation (verdict stale=%s)", ngate.slices.stale)
     if a.novig_paper_orders:
@@ -485,3 +489,3 @@ def main(argv=None) -> int:
                         ns = nx.run_pass(snap_ts=latest["ts"], cands=cands, cfg=cfg, nc=nc, ledger=ledger, risk=nrisk,
-                                         paper_venue=paper_venue, paper_risk=paper_risk)
+                                         paper_venue=paper_venue, paper_risk=paper_risk, gate=ngate)
                         novig_alerts = ns["alerts"]
```

#### tests/test_novig_clv_gate.py (+252/-0)

```diff
diff --git a/tests/test_novig_clv_gate.py b/tests/test_novig_clv_gate.py
new file mode 100644
index 0000000..5a94a40
--- /dev/null
+++ b/tests/test_novig_clv_gate.py
@@ -0,0 +1,252 @@
+"""ev.novig.clv_gate: forward-CLV slice gate. Pure / offline: synthetic frames and a temp sqlite ledger, no network."""
+import json
+import math
+from datetime import datetime, timedelta, timezone
+
+import numpy as np
+import pandas as pd
+import pytest
+
+from ev.novig import clv_gate as cg
+from mlb.execution.kalshi.ledger import Ledger
+from mlb_core.odds.utils import clv_pct_from_prices, implied_to_american
+
+CFG = cg.GateConfig()
+NOW = datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc)
+GK = "nfl:2026-10-12:BUF@LAR"
+KICK = datetime(2026, 10, 13, 0, 15, tzinfo=timezone.utc)
+
+
+# ------------------------------------------------------------------ statistics
+@pytest.mark.parametrize("df,q", [(1, 12.7062), (2, 4.3027), (5, 2.5706), (10, 2.2281), (30, 2.0423), (1000, 1.9623)])
+def test_t_quantile_matches_tables(df, q):
+    assert cg.t_ppf(0.975, df) == pytest.approx(q, abs=2e-3)
+
+
+def test_cluster_ci_hand_computed_and_wider_than_iid():
+    # two days, 2 bets each: day residual sums are +4 / -4 -> V = G/(G-1) * (16 + 16) / n^2 = 2 * 32 / 16 = 4 -> se 2
+    ci = cg.cluster_mean_ci([4.0, 4.0, 0.0, 0.0], ["a", "a", "b", "b"], 0.95)
+    assert ci["mean"] == 2.0 and ci["n_clusters"] == 2 and ci["df"] == 1
+    assert ci["se"] == pytest.approx(2.0)
+    assert ci["ci_lo"] == pytest.approx(2.0 - cg.t_ppf(0.975, 1) * ci["se"])
+    # the same numbers as if every bet were its own cluster are far tighter -- clustering must not be skipped
+    iid = cg.cluster_mean_ci([4.0, 4.0, 0.0, 0.0], ["1", "2", "3", "4"], 0.95)
+    assert iid["se"] < ci["se"]
+
+
+def test_cluster_ci_cannot_be_formed_with_one_day_or_no_variance():
+    one_day = cg.cluster_mean_ci([1.0, 2.0, 3.0], ["d", "d", "d"])
+    assert one_day["mean"] == 2.0 and one_day["ci_lo"] is None and one_day["t"] is None
+    flat = cg.cluster_mean_ci([1.0, 1.0], ["a", "b"])
+    assert flat["ci_lo"] is None
+    assert cg.cluster_mean_ci([], [])["n"] == 0
+
+
+# ------------------------------------------------------------------ slice verdict
+def mk_bets(n, days, mean, sd=3.0, cons=None, seed=1, sport="nfl", stat="rec_yds"):
+    rng = np.random.default_rng(seed)
+    out = []
+    for i in range(n):
+        out.append({"day": f"2026-10-{1 + i % days:02d}", "sport": sport, "stat": stat, "clv_pct": float(rng.normal(mean, sd)),
+                    "clv_cons_pct": None if cons is None else float(rng.normal(cons, sd))})
+    return out
+
+
+def test_open_only_when_all_conditions_hold():
+    v = cg.slice_verdict(mk_bets(300, 30, 5.0, cons=3.0), CFG)
+    assert v["status"] == "open" and v["open"] is True and v["n"] == 300 and v["ci_lo"] > 0 and v["n_days"] == 30
+
+
+def test_no_data_and_insufficient_n_are_closed_however_good_the_mean_is():
+    assert cg.slice_verdict([], CFG)["status"] == "no_data"
+    v = cg.slice_verdict(mk_bets(249, 30, 50.0, sd=1.0, cons=40.0), CFG)       # 249 < 250, enormous CLV
+    assert v["status"] == "insufficient_data" and v["open"] is False
+
+
+def test_bets_without_a_usable_close_do_not_count_toward_n():
+    bets = mk_bets(300, 30, 5.0, cons=3.0)
+    for b in bets[:100]:
+        b["clv_pct"] = None
+    v = cg.slice_verdict(bets, CFG)
+    assert v["n"] == 200 and v["n_bets"] == 300 and v["status"] == "insufficient_data"
+
+
+def test_positive_mean_with_ci_straddling_zero_is_closed():
+    bets = mk_bets(300, 30, 0.0, sd=8.0, cons=3.0)
+    vals = np.array([b["clv_pct"] for b in bets])
+    for b, x in zip(bets, (vals - vals.mean()) / vals.std() * 8.0 + 0.4):          # exact sample mean +0.4%, sd 8
+        b["clv_pct"] = float(x)
+    v = cg.slice_verdict(bets, CFG)
+    assert v["mean_clv_pct"] > 0 and v["ci_lo"] < 0 and v["status"] == "closed_no_edge" and not v["open"]
+
+
+def test_negative_clv_is_closed():
+    assert cg.slice_verdict(mk_bets(300, 30, -4.0, cons=3.0), CFG)["status"] == "closed_no_edge"
+
+
+def test_consensus_confirmation_is_an_extra_restriction():
+    v = cg.slice_verdict(mk_bets(300, 30, 5.0, cons=-3.0), CFG)
+    assert v["status"] == "closed_unconfirmed" and not v["open"]
+    assert cg.slice_verdict(mk_bets(300, 30, 5.0, cons=None), CFG)["status"] == "closed_unconfirmed"   # not computable -> closed
+    off = cg.GateConfig(require_consensus_confirm=False)
+    assert cg.slice_verdict(mk_bets(300, 30, 5.0, cons=None), off)["status"] == "open"
+
+
+def test_clustering_by_day_closes_a_slice_that_iid_would_open():
+    # 300 bets on only 3 game days, with a day effect: iid-looking, but 3 clusters -> t(2) = 4.3 and a wide CI
+    rng = np.random.default_rng(7)
+    bets = []
+    for d, eff in enumerate((6.0, -2.0, 3.0)):
+        for _ in range(100):
+            bets.append({"day": f"d{d}", "sport": "nfl", "stat": "rec_yds", "clv_pct": float(eff + rng.normal(0, 1)),
+                         "clv_cons_pct": 1.0})
+    v = cg.slice_verdict(bets, CFG)
+    iid = cg.cluster_mean_ci([b["clv_pct"] for b in bets], list(range(len(bets))), 0.95)
+    assert iid["ci_lo"] > 0 and v["ci_lo"] < 0 and not v["open"]
+
+
+# ------------------------------------------------------------------ ledger -> bets
+def seed_ledger(tmp_path):
+    L = Ledger(str(tmp_path / "l.sqlite"))
+
+    def order(iid, mode, units, cost, side="yes", outcome="EXECUTED", player="Greg Dortch", stat="rec_yds"):
+        L.record_order(day="2026-10-12", mode=mode, intent_id=iid, client_order_id="c", order_id="o", ticker="m",
+                       game_pk=GK, side=side, contracts=int(units), limit_price=0.5, status="FILLED", fill_count=units,
+                       filled_cost=cost, fee=0.0)
+        L.record_decision(day="2026-10-12", mode=mode, outcome=outcome, intent_id=iid, ticker="m", series="NOVIGPROP",
+                          market="x", game_pk=GK, side=side, inputs={"player": player, "stat": stat, "line": 3.5})
+    order("a", "novig", 8.0, 3.68)
+    order("b", "novig", 0.0, 0.0, player="Blake Corum")                       # no fill -> not a bet
+    order("c", "novig_paper", 5.0, 2.5)                                       # sandbox plumbing -> never counted
+    L.record_decision(day="2026-10-12", mode="novig", outcome="REJ_EV_LOW", intent_id="a", ticker="m", series="N",
+                      market="x", game_pk=GK, side="yes", inputs={"player": "Wrong Name", "stat": "pass_yds", "line": 9})
+    return L
+
+
+def test_ledger_bets_reads_only_filled_shadow_plans_with_vwap_entry(tmp_path):
+    bets = cg.ledger_bets(seed_ledger(tmp_path)._c)
+    assert len(bets) == 1
+    b = bets[0]
+    assert b["sport"] == "nfl" and b["stat"] == "rec_yds" and b["player_norm"] == "greg dortch" and b["line"] == 3.5
+    assert b["entry_price"] == pytest.approx(0.46) and b["day"] == "2026-10-12" and b["side"] == "yes"
+
+
+# ------------------------------------------------------------------ closing lines
+def tables(snap_offsets, over=233, under=-285, age=1.0, point=3.5, fair=None):
+    rows_s, rows_b = [], []
+    for off in snap_offsets:                                   # minutes BEFORE kick
+        ts = pd.Timestamp(KICK - timedelta(minutes=off))
+        rows_s.append({"snap_ts": ts, "game_key": GK, "player_norm": "greg dortch", "stat": "rec_yds", "point": point,
+                       "mins_to_kick": float(off),
+                       "book_fair": json.dumps(fair or {"novig": 0.40, "a": 0.50, "b": 0.50, "c": 0.50})})
+        rows_b.append({"snap_ts": ts, "game_key": GK, "player_norm": "greg dortch", "stat": "rec_yds", "point": point,
+                       "book": "novig", "over": over, "under": under, "age_min": age})
+    return pd.DataFrame(rows_s), pd.DataFrame(rows_b)
+
+
+def bet(ts="2026-10-12T22:28:58Z", price=0.46, side="yes"):
+    return {"intent_id": "a", "day": "2026-10-12", "ts": ts, "game_key": GK, "sport": "nfl", "stat": "rec_yds",
+            "player_norm": "greg dortch", "line": 3.5, "side": side, "entry_price": price, "units": 8.0, "cost": 3.68}
+
+
+def test_clv_is_the_repo_price_ratio_definition_and_uses_the_last_snapshot():
+    s, b = tables([100, 60, 30])                               # last pre-kick snapshot is 30 min out
+    out = cg.attach_closing([bet()], s, b, CFG)[0]
+    assert out["close_reason"] is None and out["close_lead_min"] == 30.0
+    entry_am = implied_to_american(0.46)
+    assert out["clv_pct"] == pytest.approx(clv_pct_from_prices(entry_am, 233), abs=0.6)   # entry american rounds to a whole number
+    assert out["clv_pct"] == pytest.approx(((1 / 0.46) / (1 + 2.33) - 1) * 100, abs=1e-3)
+    # entry 0.46 (+117) vs close +233 for the SAME side: the price got worse -> negative CLV
+    assert out["clv_pct"] < 0
+    # closing consensus fair P(over) = 0.50 leave-Novig-out vs entry 0.46 -> +8.7% EV at the close
+    assert out["clv_cons_pct"] == pytest.approx((0.50 / 0.46 - 1) * 100, abs=1e-3)
+
+
+def test_under_side_uses_the_under_price():
+    s, b = tables([30], over=233, under=-285)
+    out = cg.attach_closing([bet(side="no", price=0.70)], s, b, CFG)[0]
+    assert out["clv_pct"] == pytest.approx(((1 / 0.70) / (1 + 100 / 285) - 1) * 100, abs=1e-3)
+    assert out["clv_cons_pct"] == pytest.approx((0.50 / 0.70 - 1) * 100, abs=1e-3)
+
+
+@pytest.mark.parametrize("kw,reason", [
+    (dict(snap_offsets=[200, 150]), "close_stale"),                    # last snapshot > 60 min before kick
+    (dict(snap_offsets=[30], age=45.0), "close_quote_stale_or_age_unknown"),
+    (dict(snap_offsets=[30], age=None), "close_quote_stale_or_age_unknown"),
+    (dict(snap_offsets=[30], point=4.5), "quote_gone_at_close"),       # the line moved off the point
+    (dict(snap_offsets=[30], under=None), None),                       # (over side still fine for a yes bet)
+])
+def test_unusable_closes_are_dropped_not_guessed(kw, reason):
+    offs = kw.pop("snap_offsets")
+    s, b = tables(offs, **kw)
+    out = cg.attach_closing([bet()], s, b, CFG)[0]
+    assert out["close_reason"] == reason
+    assert (out["clv_pct"] is None) == (reason is not None)
+
+
+def test_entry_after_the_last_snapshot_is_not_a_clv_observation():
+    s, b = tables([30])
+    out = cg.attach_closing([bet(ts="2026-10-12T23:59:00Z")], s, b, CFG)[0]
+    assert out["close_reason"] == "entry_after_close" and out["clv_pct"] is None
+
+
+def test_no_banked_data_means_no_clv_at_all():
+    out = cg.attach_closing([bet()], None, None, CFG)[0]
+    assert out["close_reason"] == "no_closing_snapshot" and out["clv_pct"] is None
+
+
+# ------------------------------------------------------------------ verdict table + fail-closed gate
+def test_every_known_slice_is_listed_and_closed_with_no_data():
+    v = cg.compute_verdicts([], None, None, CFG, NOW)
+    assert set(v["slices"]) == {f"nfl|{s}" for s in ("pass_tds", "pass_yds", "rec_yds", "receptions", "rush_yds")}
+    assert all(not r["open"] and r["status"] == "no_data" for r in v["slices"].values())
+    assert v["coverage"] == {"filled_bets": 0, "with_usable_close": 0, "dropped_reasons": {}}
+
+
+def test_two_forward_bets_with_a_close_are_insufficient_not_open(tmp_path):
+    s, b = tables([30])
+    v = cg.compute_verdicts([bet(), dict(bet(), intent_id="b")], s, b, CFG, NOW)
+    r = v["slices"]["nfl|rec_yds"]
+    assert r["n"] == 2 and r["status"] == "insufficient_data" and not r["open"]
+    assert "n=2 < 250" in r["reasons"][0]
+
+
+def write(tmp_path, verdicts):
+    p = tmp_path / "v.json"
+    cg.write_verdicts(str(p), verdicts)
+    return cg.GateConfig(verdict_file=str(p))
+
+
+def test_slice_gate_fails_closed_on_missing_stale_corrupt_and_unknown(tmp_path):
+    assert not cg.SliceGate.load(cg.GateConfig(verdict_file=str(tmp_path / "nope.json")), NOW).is_open("nfl", "rec_yds")
+    bad = tmp_path / "bad.json"
+    bad.write_text("{not json")
+    assert not cg.SliceGate.load(cg.GateConfig(verdict_file=str(bad)), NOW).is_open("nfl", "rec_yds")
+    open_row = {"status": "open", "open": True, "n": 300, "mean_clv_pct": 5.0, "ci_lo": 1.0}
+    v = {"computed_at": NOW.isoformat(), "slices": {"nfl|rec_yds": open_row}}
+    cfg = write(tmp_path, v)
+    g = cg.SliceGate.load(cfg, NOW + timedelta(hours=1))
+    assert g.is_open("nfl", "rec_yds") and not g.is_open("nfl", "pass_yds") and not g.is_open("nba", "pts")
+    assert not cg.SliceGate.load(cfg, NOW + timedelta(hours=100)).is_open("nfl", "rec_yds")     # stale (> 72 h)
+    assert cg.SliceGate.load(cfg, NOW + timedelta(hours=100)).status("nfl", "rec_yds")["status"] == "stale_verdict"
+    # a hand-edited 'open': true without status == 'open' is not honoured
+    v["slices"]["nfl|rec_yds"] = {"status": "insufficient_data", "open": True}
+    assert not cg.SliceGate.load(write(tmp_path, v), NOW).is_open("nfl", "rec_yds")
+
+
+def test_config_defaults_are_off_and_env_overridable():
+    assert CFG.enabled is False and CFG.min_n == 250 and CFG.ci_level == 0.95 and CFG.require_consensus_confirm is True
+    c = cg.load_gate_config({"NOVIG_GATE_ENABLED": "1", "NOVIG_GATE_MIN_N": "400", "NOVIG_GATE_CI_LEVEL": "0.99"})
+    assert c.enabled and c.min_n == 400 and c.ci_level == 0.99
+    assert cg.load_gate_config({}).enabled is False
+
+
+def test_cli_compute_reads_the_ledger_readonly_and_reports_insufficient(tmp_path, capsys):
+    L = seed_ledger(tmp_path)
+    out = tmp_path / "out.json"
+    assert cg.main(["compute", "--db", L.path, "--out", str(out)]) == 0
+    v = json.loads(out.read_text())
+    assert v["slices"]["nfl|rec_yds"]["status"] == "insufficient_data" and v["slices"]["nfl|pass_yds"]["status"] == "no_data"
+    assert v["coverage"]["filled_bets"] == 1 and v["coverage"]["with_usable_close"] == 0
+    assert all(not r["open"] for r in v["slices"].values())
+    assert "rec_yds" in capsys.readouterr().out
```

#### tests/test_novig_exec_gate.py (+218/-0)

```diff
diff --git a/tests/test_novig_exec_gate.py b/tests/test_novig_exec_gate.py
new file mode 100644
index 0000000..34fe21a
--- /dev/null
+++ b/tests/test_novig_exec_gate.py
@@ -0,0 +1,218 @@
+"""ev.novig.liability + ev.novig.gate wiring into run_pass: caps and the CLV slice gate only ever ADD restrictions.
+Fakes only, no network, no orders."""
+import dataclasses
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
+from ev.novig import gate as ng
+from ev.novig import liability as lb
+from ev.novig import paper_orders as po
+from ev.novig.client import Book
+from ev.novig.map import event_index, map_prop_market
+from ev.props_config import props_config
+from mlb.execution.kalshi.ledger import Ledger
+from mlb.execution.kalshi.risk import RiskGate
+from tests.test_novig_paper_orders import FakeTC, PLEG  # noqa: F401  (paper-sandbox fake client + the paper leg)
+
+FX = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", "ev", "novig_markets.json")))
+EVENTS = event_index(FX["events"])
+M = next(m for m in FX["markets"] if m["marketType"] == "RECEIVING_YARDS")
+LEG = map_prop_market(M, EVENTS)
+T0 = LEG.start_utc - timedelta(hours=5)
+LC = lb.LiabilityConfig()
+
+
+# ------------------------------------------------------------------ liability: pure function
+def test_defaults_are_conservative_zero_fee_and_env_overridable():
+    assert LC.fee_rate == 0.0 and LC.required_fee_charged == "WHEN_LIVE"
+    assert (LC.per_bet_cap, LC.per_player_cap, LC.per_game_cap) == (10.0, 15.0, 30.0)
+    assert LC.per_game_cap < props_config(env={}).per_game_cap                       # tighter than the Kalshi props shadow cap
+    c = lb.load_liability_config({"NOVIG_LIAB_BANKROLL": "500", "NOVIG_LIAB_FEE_RATE": "0.02", "NOVIG_LIAB_PER_GAME_CAP_PCT": "0.1"})
+    assert c.bankroll == 500 and c.fee_rate == 0.02 and c.per_game_cap == 50.0
+    assert lb.load_liability_config({}) == LC
+
+
+def test_plan_within_every_cap_is_untouched():
+    r = lb.check_liability(LC, contracts=10, price=0.52, game_key="g", player_norm="p", exposures=[])
+    assert r.allowed and r.contracts == 10 and r.stake == pytest.approx(5.2) and r.binding is None
+
+
+def test_per_bet_cap_shrinks_the_plan():
+    r = lb.check_liability(LC, contracts=40, price=0.50, game_key="g", player_norm="p", exposures=[])
+    assert r.allowed and r.contracts == 20 and r.stake == pytest.approx(10.0) and r.binding == "bet"
+
+
+def test_per_player_cap_counts_other_stats_of_the_same_player_only():
+    held = [lb.Exposure("g", "p", "pass_yds", 9.0), lb.Exposure("g", "other", "rec_yds", 9.0)]
+    r = lb.check_liability(LC, contracts=20, price=0.50, game_key="g", player_norm="p", exposures=held)
+    assert r.allowed and r.binding == "player" and r.contracts == 12                  # 15 - 9 = 6 dollars of room
+    r2 = lb.check_liability(LC, contracts=20, price=0.50, game_key="g", player_norm="fresh", exposures=held)
+    assert r2.contracts == 20 and r2.binding is None
+
+
+def test_per_game_cap_counts_every_player_in_the_game_and_ignores_other_games():
+    held = [lb.Exposure("g", f"p{i}", "rec_yds", 8.5) for i in range(3)] + [lb.Exposure("other", "p", "rec_yds", 99.0)]
+    r = lb.check_liability(LC, contracts=20, price=0.50, game_key="g", player_norm="new", exposures=held)
+    assert r.allowed and r.binding == "game" and r.contracts == 9                     # 30 - 25.5 = $4.50 of room
+    full = [lb.Exposure("g", f"p{i}", "rec_yds", 10.0) for i in range(3)]
+    r = lb.check_liability(LC, contracts=20, price=0.50, game_key="g", player_norm="new", exposures=full)
+    assert not r.allowed and r.reason == "REJ_LIABILITY_CAP" and r.contracts == 0
+
+
+def test_a_shrunk_order_below_the_minimum_stake_is_rejected_not_placed():
+    held = [lb.Exposure("g", "p", "rec_yds", 14.0)]                                    # $1 of player room < min_stake $2
+    r = lb.check_liability(LC, contracts=20, price=0.50, game_key="g", player_norm="p", exposures=held)
+    assert not r.allowed and r.reason == "REJ_LIABILITY_MIN"
+
+
+def test_the_zero_fee_assumption_is_config_and_a_fee_charged_market_is_rejected():
+    r = lb.check_liability(LC, contracts=10, price=0.5, game_key="g", player_norm="p", exposures=[], fee_charged="ALWAYS")
+    assert not r.allowed and r.reason == "REJ_LIABILITY_FEE"
+    fee = dataclasses.replace(LC, fee_rate=0.10)                                      # a configured fee raises liability per contract
+    r = lb.check_liability(fee, contracts=40, price=0.50, game_key="g", player_norm="p", exposures=[])
+    assert r.contracts == 18 and r.stake == pytest.approx(18 * 0.55)
+
+
+def test_caps_never_enlarge_a_plan():
+    for n in (1, 3, 7, 25, 90):
+        r = lb.check_liability(LC, contracts=n, price=0.4, game_key="g", player_norm="p", exposures=[])
+        assert r.contracts <= n
+
+
+# ------------------------------------------------------------------ gate wiring in run_pass
+class FakeNC:
+    def __init__(self, over_bid=0.50, under_bid=0.48, qty=100_000):
+        self.b = {LEG.over_id: [{"price": str(over_bid), "qty": qty}], LEG.under_id: [{"price": str(under_bid), "qty": qty}]}
+
+    def get_book(self, market_id, depth=10):
+        return Book(market_id, self.b, 1, T0.timestamp())
+
+
+def point(p_over=0.55):
+    return {"player_norm": LEG.player_norm, "stat": LEG.stat, "point": LEG.strike, "p_over": p_over, "n_books": 4,
+            "disp": 0.01, "books": list("abcd"), "n_onesided": 0, "n_dfs": 0, "team_hints": [],
+            "book_fair": {b: p_over for b in "abcd"}}
+
+
+def make_gate(tmp_path, *, open_slice=False, liab=None, gcfg=None, enabled=True):
+    gcfg = gcfg or cg.GateConfig(enabled=enabled, verdict_file=str(tmp_path / "v.json"))
+    if open_slice:
+        cg.write_verdicts(gcfg.verdict_file, {"computed_at": T0.isoformat(), "slices": {
+            cg.slice_key("nfl", LEG.stat): {"status": "open", "open": True, "n": 300, "mean_clv_pct": 4.0, "ci_lo": 1.0}}})
+    return ng.NovigExecGate(gcfg, liab or LC, cg.SliceGate.load(gcfg, T0))
+
+
+def run(tmp_path, *, gate=None, tc=None, ledger=None, sub="", leg=LEG):
+    cfg = props_config(env={})
+    ledger = ledger or Ledger(str(tmp_path / f"l{sub}.sqlite"))
+    risk, prisk = RiskGate(cfg, ledger, nx.MODE), po.PaperRiskGate(cfg, ledger, nx.PAPER_MODE)
+    pv = po.NovigPaperVenue(tc, {po.leg_key(LEG): PLEG}, sleep=lambda s: None) if tc is not None else None
+    s = nx.run_pass(snap_ts=T0.isoformat(), cands=[(leg, point(), 300.0)], cfg=cfg, nc=FakeNC(), ledger=ledger, risk=risk,
+                    clock=lambda: T0 + timedelta(seconds=0.5), pace_s=0, paper_venue=pv, paper_risk=prisk if pv else None,
+                    gate=gate)
+    return s, ledger
+
+
+def decision_inputs(ledger):
+    with ledger._lock:
+        return [json.loads(r[0]) for r in ledger._c.execute("SELECT inputs_json FROM decisions")]
+
+
+def orders(ledger, mode):
+    with ledger._lock:
+        return [tuple(r) for r in ledger._c.execute("SELECT contracts, fill_count, filled_cost FROM orders WHERE mode=?", (mode,))]
+
+
+def test_gate_off_is_the_unchanged_path(tmp_path):
+    tc = FakeTC()
+    s, ledger = run(tmp_path, tc=tc)
+    assert s["hist"].get("EXECUTED") == 1 and len(tc.placed) == 1 and "gate" not in s
+    assert "exec_gate" not in decision_inputs(ledger)[0]
+    assert ng.load_exec_gate({}) is None and ng.load_exec_gate({"NOVIG_GATE_ENABLED": "0"}) is None
+
+
+def test_env_flag_builds_the_gate_and_without_a_verdict_file_every_slice_is_closed(tmp_path):
+    g = ng.load_exec_gate({"NOVIG_GATE_ENABLED": "1", "NOVIG_GATE_VERDICT_FILE": str(tmp_path / "missing.json")})
+    assert g is not None and g.slices.stale and not g.slices.is_open("nfl", "rec_yds")
+
+
+def test_closed_slice_is_annotated_keeps_its_shadow_fill_and_skips_the_paper_mirror(tmp_path):
+    tc = FakeTC()
+    gate = make_gate(tmp_path)                                                         # no verdict file -> closed
+    s, ledger = run(tmp_path, gate=gate, tc=tc)
+    assert s["hist"].get("EXECUTED") == 1                                              # evidence-collecting shadow fill survives
+    assert orders(ledger, nx.MODE) and tc.placed == [] and orders(ledger, nx.PAPER_MODE) == []
+    note = [i for i in decision_inputs(ledger) if "exec_gate" in i][0]["exec_gate"]
+    assert note["open"] is False and note["live_eligible"] is False and note["slice"] == "nfl|rec_yds"
+    assert s["gate"]["closed_annotated"] == 1 and s["gate"]["paper_skipped_closed"] == 1
+
+
+def test_closed_slice_paper_mirror_can_be_left_on_by_config(tmp_path):
+    tc = FakeTC()
+    gate = make_gate(tmp_path, gcfg=cg.GateConfig(enabled=True, verdict_file=str(tmp_path / "v.json"), skip_closed_paper=False))
+    s, ledger = run(tmp_path, gate=gate, tc=tc)
+    assert len(tc.placed) == 1 and s["gate"]["paper_skipped_closed"] == 0
+    assert [i for i in decision_inputs(ledger) if "exec_gate" in i][0]["exec_gate"]["live_eligible"] is False
+
+
+def test_open_slice_is_marked_live_eligible_and_still_only_uses_the_paper_path(tmp_path):
+    tc = FakeTC()
+    s, ledger = run(tmp_path, gate=make_gate(tmp_path, open_slice=True), tc=tc)
+    assert len(tc.placed) == 1                                                         # the existing paper sandbox, nothing else
+    note = [i for i in decision_inputs(ledger) if "exec_gate" in i][0]["exec_gate"]
+    assert note["open"] is True and note["live_eligible"] is True
+    with ledger._lock:
+        modes = sorted(r[0] for r in ledger._c.execute("SELECT mode FROM orders"))
+    assert modes == [nx.MODE, nx.PAPER_MODE]
+
+
+def test_liability_cap_shrinks_the_shadow_plan_and_the_paper_order_follows_it(tmp_path):
+    tc = FakeTC()
+    base, _ = run(tmp_path, sub="base")
+    cap = dataclasses.replace(LC, per_bet_cap_pct=0.003)                              # $3 per bet
+    gate = make_gate(tmp_path, open_slice=True, liab=cap)
+    s, ledger = run(tmp_path, gate=gate, tc=tc, sub="cap")
+    (contracts, filled, cost), = orders(ledger, nx.MODE)
+    assert cost <= 3.0 + 1e-6 and s["gate"]["liability_shrunk"] == 1
+    assert base["executed"][0]["units"] > contracts                                    # strictly smaller than the ungated plan
+    assert tc.placed[0]["qty"] == contracts * nx.UNIT
+
+
+def test_liability_cap_rejection_and_fee_flag_rejection_are_recorded_and_send_nothing(tmp_path):
+    tc = FakeTC()
+    cap = dataclasses.replace(LC, per_bet_cap_pct=0.0005)                             # $0.50 < one contract
+    s, ledger = run(tmp_path, gate=make_gate(tmp_path, open_slice=True, liab=cap), tc=tc, sub="a")
+    assert s["hist"].get("REJ_LIABILITY_CAP") == 1 and not s["executed"] and tc.placed == [] and orders(ledger, nx.MODE) == []
+    # a market that charges its fee pre-game breaks the 0%-fee assumption: rejected, nothing sent
+    tc2 = FakeTC()
+    s2, ledger2 = run(tmp_path, gate=make_gate(tmp_path, open_slice=True), tc=tc2, sub="b",
+                      leg=dataclasses.replace(LEG, fee_charged="ALWAYS"))
+    assert s2["hist"].get("REJ_LIABILITY_FEE") == 1 and tc2.placed == [] and orders(ledger2, nx.MODE) == []
+
+
+def test_exposure_already_in_the_ledger_counts_toward_the_game_cap(tmp_path):
+    ledger = Ledger(str(tmp_path / "e.sqlite"))
+    s0, _ = run(tmp_path, ledger=ledger, gate=make_gate(tmp_path, open_slice=True), sub="e")     # first fill, caps loose
+    held = lb.ledger_exposures(ledger, s0["day"], nx.MODE)
+    assert len(held) == 1 and held[0].player_norm == LEG.player_norm and held[0].stat == LEG.stat and held[0].cost > 0
+    assert lb.ledger_exposures(ledger, s0["day"], nx.PAPER_MODE) == [] and lb.ledger_exposures(ledger, "1999-01-01", nx.MODE) == []
+
+
+# ------------------------------------------------------------------ safety: no order path was added
+def test_new_modules_have_no_order_client_network_or_credential_code():
+    root = Path(__file__).resolve().parent.parent / "ev" / "novig"
+    banned = re.compile(r"place_order|requests|urllib|httpx|http\.client|socket|api_key|secret|password|private_key|"
+                        r"signing|trading_client|NovigClient|os\.environ\[|KEXEC_RFQ", re.I)
+    for name in ("clv_gate.py", "liability.py", "gate.py"):
+        src = (root / name).read_text(encoding="ascii")                                # also proves ASCII-only
+        code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
+        # docstrings may describe what the module does NOT do; strip them before scanning
+        code = re.sub(r'"""[\s\S]*?"""', "", code)
+        assert not banned.search(code), (name, banned.search(code).group(0))
```

