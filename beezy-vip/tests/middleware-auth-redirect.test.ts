/** @jest-environment node */
jest.mock('@clerk/nextjs/server', () => ({
  clerkMiddleware: (fn: unknown) => fn,
  createRouteMatcher: (patterns: string[]) => (req: { nextUrl: URL }) =>
    patterns.some((p) => {
      const prefix = p.replace(/\(\.\*\)$/, '')
      return req.nextUrl.pathname.startsWith(prefix)
    }),
}))

import middleware from '@/middleware'

type Handler = (auth: () => Promise<{ userId: string | null }>, req: unknown) => Promise<Response | undefined>
const handler = middleware as unknown as Handler

function req(path: string) {
  return {
    method: 'GET',
    nextUrl: new URL(`http://localhost${path}`),
    url: `http://localhost${path}`,
    headers: new Headers(),
    cookies: { get: () => undefined },
  }
}

describe('middleware auth route redirect_url handling', () => {
  it('redirects signed-in users on /login to a valid same-site redirect_url', async () => {
    const bridge = '/api/contest-bridge/start?code=bakla'
    const res = await handler(
      async () => ({ userId: 'user_123' }),
      req(`/login?redirect_url=${encodeURIComponent(bridge)}`),
    )
    expect(res?.status).toBe(307)
    expect(res?.headers.get('location')).toBe(`http://localhost${bridge}`)
  })

  it('redirects signed-in users on /signup/contest to a valid same-site redirect_url', async () => {
    const bridge = '/api/contest-bridge/start?code=bakla'
    const res = await handler(
      async () => ({ userId: 'user_123' }),
      req(`/signup/contest?redirect_url=${encodeURIComponent(bridge)}`),
    )
    expect(res?.status).toBe(307)
    expect(res?.headers.get('location')).toBe(`http://localhost${bridge}`)
  })

  it('falls back to /dashboard when redirect_url is absent', async () => {
    const res = await handler(async () => ({ userId: 'user_123' }), req('/login'))
    expect(res?.status).toBe(307)
    expect(res?.headers.get('location')).toBe('http://localhost/dashboard')
  })

  it.each([
    'https://evil.com/phish',
    '//evil.com/phish',
    '/\\evil.com/phish',
    'javascript:alert(1)',
  ])('falls back to /dashboard for unsafe redirect_url %s', async (unsafe) => {
    const res = await handler(
      async () => ({ userId: 'user_123' }),
      req(`/login?redirect_url=${encodeURIComponent(unsafe)}`),
    )
    expect(res?.status).toBe(307)
    expect(res?.headers.get('location')).toBe('http://localhost/dashboard')
  })

  it('still redirects anonymous users on protected routes to /login', async () => {
    const res = await handler(async () => ({ userId: null }), req('/dashboard'))
    expect(res?.status).toBe(307)
    expect(res?.headers.get('location')).toBe('http://localhost/login')
  })
})
