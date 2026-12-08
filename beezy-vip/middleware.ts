import { clerkMiddleware, createRouteMatcher } from '@clerk/nextjs/server'
import { NextResponse } from 'next/server'
import type { NextRequest } from 'next/server'
import { gatingOn } from '@/lib/access'
import { AUTH_DISABLED } from '@/lib/auth-mode'

export const runtime = 'nodejs'

const isProtectedRoute = createRouteMatcher([
  '/dashboard(.*)',
  '/api/admin(.*)',
])

const isAuthRoute = createRouteMatcher([
  '/login(.*)',
  '/signup(.*)',
])

// Geo-blocking: read BLOCKED_STATES env var (comma-separated 2-letter US state codes, e.g. "NY,WA").
// Reads the x-vercel-ip-country-region header injected by Vercel's edge network.
// Default is empty string -- blocks nothing until you configure it post legal review.
// NOTE: Vercel Pro plan required for geo headers on production deployments.
function getBlockedStates(): Set<string> {
  const raw = process.env.BLOCKED_STATES ?? ''
  if (!raw.trim()) return new Set()
  return new Set(raw.split(',').map(s => s.trim().toUpperCase()).filter(Boolean))
}

function isGeoBlocked(req: NextRequest): { blocked: boolean; state: string; country: string } {
  const blockedStates = getBlockedStates()
  if (blockedStates.size === 0) return { blocked: false, state: '', country: '' }

  // Vercel injects these headers at the edge (requires Vercel Pro plan)
  // x-vercel-ip-country-region: US state code e.g. "NY", "CA"
  // x-vercel-ip-country: 2-letter country code e.g. "US"
  const country = req.headers.get('x-vercel-ip-country') ?? ''
  const region  = req.headers.get('x-vercel-ip-country-region') ?? ''

  if (country !== 'US') return { blocked: false, state: region, country }
  if (blockedStates.has(region)) return { blocked: true, state: region, country }
  return { blocked: false, state: region, country }
}

function geoRedirect(req: NextRequest): NextResponse | undefined {
  // Geo-check: applies to picks and dashboard pages only -- not legal or learn
  const path = req.nextUrl.pathname
  const isGatedPath = path.startsWith('/picks') || path.startsWith('/dashboard') || path.startsWith('/signup')
  if (!isGatedPath) return undefined
  const geo = isGeoBlocked(req)
  if (!geo.blocked) return undefined
  const url = req.nextUrl.clone()
  url.pathname = '/blocked'
  url.searchParams.set('state', geo.state)
  return NextResponse.redirect(url)
}

// The canonical picks boards (/picks/<sport> and /picks/<sport>/<system>, no query string) are the site's
// Fluid CPU hot spot: they render per request (their filters live in searchParams), and anonymous crawlers
// re-hit the same bare URLs all day. While tier gating is OFF their HTML is identical for every viewer (the
// access policy ignores the viewer -- lib/access.ts), so the CDN may cache it briefly. Every condition below
// is a hard requirement, not a preference: GET only, no query string (a filtered variant is never shared),
// gating off (the moment ENFORCE_TIERS=1 lands, per-viewer cuts return and this stops applying), and no
// Clerk session cookie (signed-in visitors always get a fresh per-request render). Geo redirects return
// before this is reached, so blocked states are unaffected. Keep BOARD_SPORTS in step with SPORT_SLUGS in
// lib/sports.ts; 'games'/'history' are not sports and 'systems' is already ISR, 'projections' a redirect.
const BOARD_SPORTS = new Set(['mlb', 'nfl', 'nhl', 'nba', 'soccer'])
function withBoardCdnCache(req: NextRequest, res: NextResponse): NextResponse {
  if (req.method !== 'GET' || gatingOn() || req.nextUrl.search) return res
  const parts = req.nextUrl.pathname.split('/').filter(Boolean)
  if (parts[0] !== 'picks' || parts.length < 2 || parts.length > 3) return res
  if (!BOARD_SPORTS.has(parts[1])) return res
  if (parts.length === 3 && (parts[2] === 'systems' || parts[2] === 'projections')) return res
  if (req.cookies.get('__session')) return res
  res.headers.set('Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  // The board pages are force-dynamic, so their own render emits `Cache-Control: private, no-store`, which
  // overwrites the header above on the way out (verified live after #205: /picks/nba stayed private + MISS).
  // Vercel's edge CDN obeys CDN-Cache-Control independently of that private Cache-Control, so this second
  // header is what actually lets the edge cache the canonical board response under the same conditions.
  res.headers.set('CDN-Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  return res
}

// Canonical navigation variants of /ev/projections get the same brief edge cache under the same hard conditions
// (RUL-20261115-crawler-policy). Following the Nov 16 Vercel usage read (route at ~78% of top-10 Fluid CPU, burn in
// the parameterized canonical variants), caching is extended to the finite set of canonical navigation URLs the
// site itself links and crawlers fetch: the bare URL, the five ?league= URLs, ?view=games and its four ?sport= forms.
// Each is its own CDN cache key; while gating is off their HTML is identical for every viewer; any filtered or
// non-canonical variant is never shared, same as before. Scoped to this single pathname on purpose: the /api proxy
// routes stay per-viewer private (tests/api-proxy-caching.test.ts) and are NOT covered here. Both headers, for the
// same reason as withBoardCdnCache: the force-dynamic render overwrites Cache-Control with a private value, while
// Vercel's edge CDN obeys CDN-Cache-Control.
const PROJECTIONS_LEAGUES = new Set(['mlb', 'nfl', 'nhl', 'nba', 'soccer'])
const PROJECTIONS_GAMES_SPORTS = new Set(['nba', 'nhl', 'soccer', 'ncaab'])

function isCanonicalProjectionsQuery(searchParams: URLSearchParams): boolean {
  const keys = Array.from(new Set(searchParams.keys()))
  for (const key of keys) {
    if (searchParams.getAll(key).length !== 1) return false
  }
  if (keys.length === 0) return true
  if (keys.length === 1) {
    const key = keys[0]
    if (key === 'league') {
      const val = searchParams.get('league')
      return val !== null && PROJECTIONS_LEAGUES.has(val)
    }
    if (key === 'view') {
      return searchParams.get('view') === 'games'
    }
    return false
  }
  if (keys.length === 2) {
    if (searchParams.has('view') && searchParams.has('sport')) {
      const sport = searchParams.get('sport')
      return searchParams.get('view') === 'games' && sport !== null && PROJECTIONS_GAMES_SPORTS.has(sport)
    }
    return false
  }
  return false
}

function withProjectionsCdnCache(req: NextRequest, res: NextResponse): NextResponse {
  if (req.method !== 'GET' || gatingOn()) return res
  if (req.nextUrl.pathname !== '/ev/projections') return res
  if (req.cookies.get('__session')) return res
  if (!isCanonicalProjectionsQuery(req.nextUrl.searchParams)) return res
  res.headers.set('Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  res.headers.set('CDN-Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  return res
}

// Canonical navigation variants of /ev/games get the same brief edge cache under the same hard conditions
// (RUL-20261115-crawler-policy; OPS-17 follow-on to the OPS-16 projections fix, at Luc's direction to cache
// wherever it has no user impact). The page is force-dynamic and re-renders the whole board on every hit --
// the board view ships all three two-way sports' odds boards plus projections in the initial render -- while
// its upstream feed downloads already sit behind the 60-second data cache in lib/betting-api.ts. The finite
// set of addresses the site itself generates is defined by gamesHref() in app/ev/games/games-nav.tsx and
// gameLinesHref() in lib/sports.ts: the bare URL (board, all sports), the four ?sport= board forms, ?view=table,
// and its four ?view=table&sport= forms. Each is its own CDN cache key; while gating is off their HTML is
// identical for every viewer (lib/access.ts canViewFull short-circuits to true when gating is off, so
// limitGameOdds returns the full feed for everyone). Never shared: the ?game= deep links and ?view=analysis
// card links (an unbounded per-game key space), the retired ?view=prices alias and ?view=board (the site's
// links never emit them; the board is the param-free default), and any filtered, repeated, or extra-parameter
// variant -- all behave exactly as today. Both headers, for the same reason as the other two rules: the
// force-dynamic render overwrites Cache-Control with a private value, while Vercel's edge CDN obeys
// CDN-Cache-Control. The /api/games proxy routes stay per-viewer private and are NOT covered here.
const GAMES_SPORTS = new Set(['nba', 'nhl', 'ncaab', 'soccer'])

function isCanonicalGamesQuery(searchParams: URLSearchParams): boolean {
  const keys = Array.from(new Set(searchParams.keys()))
  for (const key of keys) {
    if (searchParams.getAll(key).length !== 1) return false
  }
  if (keys.length === 0) return true
  if (keys.length === 1) {
    const key = keys[0]
    if (key === 'sport') {
      const val = searchParams.get('sport')
      return val !== null && GAMES_SPORTS.has(val)
    }
    if (key === 'view') {
      return searchParams.get('view') === 'table'
    }
    return false
  }
  if (keys.length === 2) {
    if (searchParams.has('view') && searchParams.has('sport')) {
      const sport = searchParams.get('sport')
      return searchParams.get('view') === 'table' && sport !== null && GAMES_SPORTS.has(sport)
    }
    return false
  }
  return false
}

function withGamesCdnCache(req: NextRequest, res: NextResponse): NextResponse {
  if (req.method !== 'GET' || gatingOn()) return res
  if (req.nextUrl.pathname !== '/ev/games') return res
  if (req.cookies.get('__session')) return res
  if (!isCanonicalGamesQuery(req.nextUrl.searchParams)) return res
  res.headers.set('Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  res.headers.set('CDN-Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  return res
}

// The bare addresses of the three remaining force-dynamic board pages get the same brief edge cache under
// the same hard conditions (OPS-66, the Dec 8, 2026 free-tier deadline round): /ev (the odds screen: four
// sports' boards cut and shipped in the initial render), /edge (the cockpit: predictions, slate, enrichment
// and boards in one render) and /picks/games (the game picks board). Each page reads searchParams only for
// query-carrying variants -- /ev redirects ?view=game_lines, /edge seeds its inspector from ?sport=/?prop=,
// /picks/games filters through its board component -- so the no-query-string requirement keeps every one of
// those variants unshared, exactly as withBoardCdnCache treats the picks boards. While tier gating is off
// the anonymous render is identical for every viewer (the access cuts short-circuit or key off the viewer,
// and a request carrying a Clerk session cookie is never served the shared copy), and the rule switches
// itself off the moment tier enforcement turns on. The client pollers refresh the data through the /api
// proxy routes afterwards, which stay per-viewer private and are NOT covered here. Both headers, for the
// same reason as the other three rules: the force-dynamic render overwrites Cache-Control with a private
// value, while Vercel's edge CDN obeys CDN-Cache-Control.
const TERMINAL_CACHE_PATHS = new Set(['/ev', '/edge', '/picks/games'])

function withTerminalCdnCache(req: NextRequest, res: NextResponse): NextResponse {
  if (req.method !== 'GET' || gatingOn() || req.nextUrl.search) return res
  if (!TERMINAL_CACHE_PATHS.has(req.nextUrl.pathname)) return res
  if (req.cookies.get('__session')) return res
  res.headers.set('Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  res.headers.set('CDN-Cache-Control', 'public, s-maxage=60, stale-while-revalidate=300')
  return res
}

// AUTH_DISABLED (lib/auth-mode.ts): no Clerk at all, geo-blocking still applies. Only the chosen branch is evaluated, so
// clerkMiddleware() is never constructed when it is off.
export default AUTH_DISABLED
  ? (req: NextRequest) => geoRedirect(req) ?? withTerminalCdnCache(req, withGamesCdnCache(req, withProjectionsCdnCache(req, withBoardCdnCache(req, NextResponse.next()))))
  : clerkMiddleware(async (auth, req) => {
      const geo = geoRedirect(req)
      if (geo) return geo

      // userId is used ONLY by the two branches below (signed-in users off the auth pages, anonymous users
      // off the member routes). Resolving the session on every other matched request -- every public picks
      // page and API proxy hit -- was pure per-request cost, so it now happens only on those routes.
      if (isAuthRoute(req) || isProtectedRoute(req)) {
        const { userId } = await auth()

        // Redirect authenticated users away from auth pages
        if (isAuthRoute(req) && userId) {
          const rawRedirect = req.nextUrl.searchParams.get('redirect_url')
          const safeRedirect =
            rawRedirect && rawRedirect.startsWith('/') && !rawRedirect.startsWith('//') && !rawRedirect.includes('\\')
              ? rawRedirect
              : '/dashboard'
          return NextResponse.redirect(new URL(safeRedirect, req.url))
        }

        // Protect dashboard and member routes
        if (isProtectedRoute(req) && !userId) {
          return NextResponse.redirect(new URL('/login', req.url))
        }
      }

      return withTerminalCdnCache(req, withGamesCdnCache(req, withProjectionsCdnCache(req, withBoardCdnCache(req, NextResponse.next()))))
    })

export const config = {
  matcher: [
    // Every match here is a separate Node function invocation (billed Active CPU on Hobby), so the public, auth-free
    // surface is excluded: the ISR pages below and the /api routes that never read the viewer. Pages and routes that call
    // getViewer()/getUserTier()/auth(), and anything under the geo-gated /picks, /dashboard and /signup paths, must stay
    // matched. Keep this list in step with the `revalidate` pages.
    // /api/slate/* and /api/stats/clv are NOT excluded: they are login-gated member data routes and
    // their handlers check the session with getUserId(), which only resolves when clerkMiddleware runs. The rest of
    // /api/stats (the summary proxies) stays excluded: it serves public season aggregates and never reads the viewer.
    // Also excluded: /api/webhooks (the Stripe webhook verifies its own signature) and /api/cron (checks
    // CRON_SECRET itself) -- neither reads a Clerk session, so a middleware run bought them nothing. The purely
    // static public pages (learn, about, legal, pricing, compare, blocked) read no
    // session and are not geo-gated paths, so they are excluded too; /picks stays matched because the geo
    // redirect above applies to it.
    // /api/collect is excluded for the same reason as /api/analytics: it only classifies request headers and never
    // reads the viewer, so spending a middleware run on it would be pure Active CPU cost.
    '/((?!_next|api/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|collect|edge-enrich|webhooks|cron)(?:/|$)|results$|analytics$|models(?:/|$)|learn(?:/|$)|about$|legal(?:/|$)|pricing$|compare(?:/|$)|blocked$|$|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest|txt|xml)).*)',
    '/(api(?!/(?:og|stats(?!/clv(?:/|$))|sparkline|analytics|collect|edge-enrich|webhooks|cron)(?:/|$))|trpc)(.*)',
  ],
}
