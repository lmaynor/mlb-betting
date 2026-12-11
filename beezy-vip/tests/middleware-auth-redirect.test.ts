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

describe('middleware auth route handling', () => {
  it('lets /login and /signup pass through to route handlers even when signed in', async () => {
    const authFn = jest.fn(async () => ({ userId: 'user_123' }))
    const loginRes = await handler(authFn, req('/login'))
    const signupRes = await handler(authFn, req('/signup'))
    expect(loginRes?.status).toBe(200)
    expect(signupRes?.status).toBe(200)
    expect(authFn).not.toHaveBeenCalled()
  })

  it('still redirects anonymous users on protected routes to /login', async () => {
    const res = await handler(async () => ({ userId: null }), req('/dashboard'))
    expect(res?.status).toBe(307)
    expect(res?.headers.get('location')).toBe('http://localhost/login')
  })

  it('allows signed-in users through on protected routes', async () => {
    const res = await handler(async () => ({ userId: 'user_123' }), req('/dashboard'))
    expect(res?.status).toBe(200)
  })
})
