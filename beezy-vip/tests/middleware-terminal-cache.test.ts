/** @jest-environment node */
/**
 * The bare addresses of /ev, /edge and /picks/games are CDN-cached at the edge ONLY under the exact
 * conditions middleware.ts documents (OPS-66): GET, no query string at all, tier gating off, no Clerk
 * session cookie, and the pathname exactly one of the three. Each page is force-dynamic and reads
 * searchParams only for query-carrying variants (the /ev ?view=game_lines redirect, the /edge inspector
 * deep links, the /picks/games board filters), so any query string is never shared. Both headers are
 * pinned together, same as the board, projections and games caches: Cache-Control for spec-compliant
 * consumers, CDN-Cache-Control because the force-dynamic render overwrites Cache-Control with a
 * private value while Vercel's edge CDN still obeys CDN-Cache-Control.
 */
jest.mock('@clerk/nextjs/server', () => ({
  clerkMiddleware: (fn: unknown) => fn,
  createRouteMatcher: () => () => false,
}))

import middleware from '@/middleware'

type Handler = (auth: () => Promise<{ userId: string | null }>, req: unknown) => Promise<Response | undefined>
const handler = middleware as unknown as Handler

function req(path: string, opts: { cookie?: string; method?: string } = {}) {
  return {
    method: opts.method ?? 'GET',
    nextUrl: new URL(`http://localhost${path}`),
    url: `http://localhost${path}`,
    headers: new Headers(),
    cookies: { get: (name: string) => (opts.cookie && name === '__session' ? { name, value: opts.cookie } : undefined) },
  }
}

const cacheControl = async (path: string, opts?: { cookie?: string; method?: string }) =>
  (await handler(async () => ({ userId: null }), req(path, opts)))?.headers.get('cache-control') ?? ''

const cdnCacheControl = async (path: string, opts?: { cookie?: string; method?: string }) =>
  (await handler(async () => ({ userId: null }), req(path, opts)))?.headers.get('cdn-cache-control') ?? ''

beforeEach(() => { delete process.env.ENFORCE_TIERS })

describe('terminal CDN cache (middleware)', () => {
  it.each(['/ev', '/edge', '/picks/games'])('caches the bare %s URL', async (path) => {
    expect(await cacheControl(path)).toBe('public, s-maxage=60, stale-while-revalidate=300')
    expect(await cdnCacheControl(path)).toBe('public, s-maxage=60, stale-while-revalidate=300')
  })

  it.each([
    '/ev?view=game_lines',
    '/ev?league=nba',
    '/edge?sport=nba',
    '/edge?sport=nba&prop=abc123',
    '/picks/games?sport=nba',
    '/picks/games?view=table',
  ])('never caches the query-carrying variant %s', async (path) => {
    expect(await cacheControl(path)).not.toContain('s-maxage')
    expect(await cdnCacheControl(path)).not.toContain('s-maxage')
  })

  it.each(['/ev', '/edge', '/picks/games'])('never caches %s for a signed-in visitor', async (path) => {
    expect(await cacheControl(path, { cookie: 'sess' })).not.toContain('s-maxage')
    expect(await cdnCacheControl(path, { cookie: 'sess' })).not.toContain('s-maxage')
  })

  it.each(['/ev', '/edge', '/picks/games'])('never caches a POST to %s', async (path) => {
    expect(await cacheControl(path, { method: 'POST' })).not.toContain('s-maxage')
    expect(await cdnCacheControl(path, { method: 'POST' })).not.toContain('s-maxage')
  })

  it('switches off the moment tier gating is enforced', async () => {
    process.env.ENFORCE_TIERS = '1'
    for (const path of ['/ev', '/edge', '/picks/games']) {
      expect(await cacheControl(path)).not.toContain('s-maxage')
      expect(await cdnCacheControl(path)).not.toContain('s-maxage')
    }
  })

  it.each(['/evx', '/edges', '/ev/projectionsx', '/picks/games2', '/picks/games/extra', '/ev/'])(
    'does not cache the lookalike path %s', async (path) => {
      expect(await cacheControl(path)).not.toContain('s-maxage')
      expect(await cdnCacheControl(path)).not.toContain('s-maxage')
    })

  it('leaves the earlier rules working exactly as before', async () => {
    expect(await cdnCacheControl('/picks/nba')).toBe('public, s-maxage=60, stale-while-revalidate=300')
    expect(await cdnCacheControl('/ev/projections')).toBe('public, s-maxage=60, stale-while-revalidate=300')
    expect(await cdnCacheControl('/ev/games')).toBe('public, s-maxage=60, stale-while-revalidate=300')
    expect(await cdnCacheControl('/ev/games?sport=nba')).toBe('public, s-maxage=60, stale-while-revalidate=300')
  })
})
