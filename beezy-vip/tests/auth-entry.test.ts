/** @jest-environment node */
const authMock = jest.fn()

jest.mock('@clerk/nextjs/server', () => ({
  auth: () => authMock(),
}))

import { NextRequest } from 'next/server'
import { entryResponse } from '@/lib/auth/entry'
import { INTENT_COOKIE_NAME, verifyIntent } from '@/lib/auth/intent'

function makeReq(path: string, cookies?: Record<string, string>) {
  const cookieHeader = cookies
    ? Object.entries(cookies)
        .map(([k, v]) => `${k}=${v}`)
        .join('; ')
    : ''
  return new NextRequest(`https://beezy.fyi${path}`, {
    headers: cookieHeader ? { cookie: cookieHeader } : undefined,
  })
}

describe('lib/auth/entry', () => {
  const prevEnv = { ...process.env }

  beforeEach(() => {
    jest.clearAllMocks()
    process.env.CLERK_SECRET_KEY = 'sk_test_entry_secret'
    process.env.CONTEST_APP_URL = 'https://contest.beezy.fyi'
  })

  afterEach(() => {
    process.env = { ...prevEnv }
  })

  it('redirects signed-in users to /auth/handoff with intent cookie set', async () => {
    authMock.mockResolvedValue({ userId: 'user_123' })
    const res = await entryResponse(makeReq('/login'), {
      mode: 'signin',
      siteDefaultReturnTo: '/dashboard',
    })
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe('https://beezy.fyi/auth/handoff')
    const rawCookie = res.cookies.get(INTENT_COOKIE_NAME)?.value
    const intent = verifyIntent(rawCookie)
    expect(intent?.target).toBe('site')
    expect(intent?.returnTo).toBe('/dashboard')
  })

  it('redirects __client_uat-only users (stale __session) to /auth/handoff', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await entryResponse(
      makeReq('/auth/entry?intent=contest&mode=signin&state=nonce123&invite=bakla', {
        __client_uat: '1700000000',
      }),
      { mode: 'signin', siteDefaultReturnTo: '/' },
    )
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe('https://beezy.fyi/auth/handoff')
    const intent = verifyIntent(res.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(intent?.target).toBe('contest')
    expect(intent?.state).toBe('nonce123')
    expect(intent?.invite).toBe('bakla')
  })

  it('redirects genuinely signed-out users to accounts.beezy.fyi with redirect_url', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await entryResponse(makeReq('/signup'), {
      mode: 'signup',
      siteDefaultReturnTo: '/',
    })
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe(
      `https://accounts.beezy.fyi/sign-up?redirect_url=${encodeURIComponent('https://beezy.fyi/auth/handoff')}`,
    )
  })

  it('redirects contest intent without state back to contest app root with invite', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await entryResponse(
      makeReq('/auth/entry?intent=contest&invite=bakla'),
      { mode: 'signin', siteDefaultReturnTo: '/' },
    )
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe('https://contest.beezy.fyi/?code=bakla')
  })

  it('rejects unsafe site return_to like //evil and falls back to siteDefaultReturnTo', async () => {
    authMock.mockResolvedValue({ userId: 'user_123' })
    const res = await entryResponse(
      makeReq('/login?return_to=//evil.com/phish'),
      { mode: 'signin', siteDefaultReturnTo: '/dashboard' },
    )
    const intent = verifyIntent(res.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(intent?.returnTo).toBe('/dashboard')
  })
})
