/** @jest-environment node */
const authMock = jest.fn()
const currentUserMock = jest.fn()
const mintBridgeCodeMock = jest.fn()

jest.mock('@clerk/nextjs/server', () => ({
  auth: () => authMock(),
  currentUser: () => currentUserMock(),
}))

jest.mock('@/lib/contest/backend', () => ({
  mintBridgeCode: (...args: unknown[]) => mintBridgeCodeMock(...args),
}))

import { NextRequest } from 'next/server'
import { entryResponse } from '@/lib/auth/entry'
import { GET as handoffGet } from '@/app/auth/handoff/route'
import { INTENT_COOKIE_NAME, signIntent, verifyIntent } from '@/lib/auth/intent'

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

  it('mints at entry for signed-in contest users and clears intent cookie', async () => {
    authMock.mockResolvedValue({ userId: 'user_123' })
    currentUserMock.mockResolvedValue({
      username: 'luc',
      primaryEmailAddress: { verification: { status: 'verified' } },
      privateMetadata: { contest: { roles: { 'bowls-2026': 'participant' } } },
    })
    mintBridgeCodeMock.mockResolvedValue({
      status: 200,
      body: { code: 'HANDOFF123', expiresIn: 60 },
    })

    const res = await entryResponse(
      makeReq('/auth/entry?intent=contest&mode=signin&state=nonce123&invite=bakla'),
      { mode: 'signin', siteDefaultReturnTo: '/' },
    )
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe(
      'https://contest.beezy.fyi/auth/callback?handoff=HANDOFF123',
    )
    expect(mintBridgeCodeMock).toHaveBeenCalledTimes(1)
    expect(mintBridgeCodeMock.mock.calls[0][0]).toBe('user_123')
    expect(mintBridgeCodeMock.mock.calls[0][2]).toMatch(/^[a-f0-9]{64}$/)
    expect(res.cookies.get(INTENT_COOKIE_NAME)?.value).toBe('')
  })

  it('falls back to /auth/handoff with signed intent cookie when contest mint fails at entry', async () => {
    authMock.mockResolvedValue({ userId: 'user_123' })
    currentUserMock.mockResolvedValue({ username: 'luc' })
    mintBridgeCodeMock.mockResolvedValue({ status: 503, body: {} })

    const res = await entryResponse(
      makeReq('/auth/entry?intent=contest&mode=signin&state=nonce123&invite=bakla'),
      { mode: 'signin', siteDefaultReturnTo: '/' },
    )
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe('https://beezy.fyi/auth/handoff')
    const intent = verifyIntent(res.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(intent?.target).toBe('contest')
    expect(intent?.state).toBe('nonce123')
    expect(intent?.invite).toBe('bakla')
  })

  it('redirects signed-in site users directly to returnTo without setting intent cookie', async () => {
    authMock.mockResolvedValue({ userId: 'user_123' })
    const res = await entryResponse(makeReq('/login'), {
      mode: 'signin',
      siteDefaultReturnTo: '/dashboard',
    })
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe('https://beezy.fyi/dashboard')
    expect(res.cookies.get(INTENT_COOKIE_NAME)).toBeUndefined()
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

  it('redirects genuinely signed-out site users to the on-site /sign-up page (OPS-204)', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await entryResponse(makeReq('/signup'), {
      mode: 'signup',
      siteDefaultReturnTo: '/',
    })
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe(
      `https://beezy.fyi/sign-up?return_to=${encodeURIComponent('/')}`,
    )
    const intent = verifyIntent(res.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(intent?.target).toBe('site')
    expect(intent?.mode).toBe('signup')
    expect(intent?.returnTo).toBe('/')
  })

  it('redirects genuinely signed-out site signin to /sign-in carrying the validated return_to (OPS-204)', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await entryResponse(makeReq('/login?return_to=/picks'), {
      mode: 'signin',
      siteDefaultReturnTo: '/dashboard',
    })
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe(
      `https://beezy.fyi/sign-in?return_to=${encodeURIComponent('/picks')}`,
    )

    const defaultRes = await entryResponse(makeReq('/login'), {
      mode: 'signin',
      siteDefaultReturnTo: '/dashboard',
    })
    expect(defaultRes.status).toBe(302)
    expect(defaultRes.headers.get('location')).toBe(
      `https://beezy.fyi/sign-in?return_to=${encodeURIComponent('/dashboard')}`,
    )
  })

  it('still redirects genuinely signed-out CONTEST intent to accounts.beezy.fyi with redirect_url (OPS-204)', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await entryResponse(
      makeReq('/auth/entry?intent=contest&mode=signin&state=nonce123&invite=bakla'),
      { mode: 'signin', siteDefaultReturnTo: '/' },
    )
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe(
      `https://accounts.beezy.fyi/sign-in?redirect_url=${encodeURIComponent('https://beezy.fyi/auth/handoff')}`,
    )
    const intent = verifyIntent(res.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(intent?.target).toBe('contest')
    expect(intent?.state).toBe('nonce123')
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
    const signedInRes = await entryResponse(
      makeReq('/login?return_to=//evil.com/phish'),
      { mode: 'signin', siteDefaultReturnTo: '/dashboard' },
    )
    expect(signedInRes.status).toBe(302)
    expect(signedInRes.headers.get('location')).toBe('https://beezy.fyi/dashboard')

    authMock.mockResolvedValue({ userId: null })
    const signedOutRes = await entryResponse(
      makeReq('/login?return_to=//evil.com/phish'),
      { mode: 'signin', siteDefaultReturnTo: '/dashboard' },
    )
    const intent = verifyIntent(signedOutRes.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(intent?.returnTo).toBe('/dashboard')
  })
})

describe('GET /auth/handoff', () => {
  const prevEnv = { ...process.env }

  beforeEach(() => {
    jest.clearAllMocks()
    process.env.CLERK_SECRET_KEY = 'sk_test_handoff_secret'
    process.env.CONTEST_APP_URL = 'https://contest.beezy.fyi'
  })

  afterEach(() => {
    process.env = { ...prevEnv }
  })

  it('returns 200 text/html self-contained shell when no session and publishable key is set', async () => {
    authMock.mockResolvedValue({ userId: null })
    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY = 'pk_test_handoff_key'

    const res = await handoffGet(makeReq('/auth/handoff'))
    expect(res.status).toBe(200)
    expect(res.headers.get('content-type')).toContain('text/html')
    expect(res.headers.get('cache-control')).toBe('private, no-store')

    const html = await res.text()
    expect(html).toContain('Connecting your Beezy account...')
    expect(html).toContain('https://clerk.beezy.fyi/npm/@clerk/clerk-js@6/dist/clerk.browser.js')
    expect(html).toContain('pk_test_handoff_key')
    expect(html).toContain('TRIED_AUTH = false')

    const scriptMatch = /<script>([\s\S]*?)<\/script>/.exec(html)
    expect(scriptMatch).toBeTruthy()
    expect(scriptMatch![1]).not.toContain('`')
    expect(scriptMatch![1]).not.toContain('${')
  })

  it('injects TRIED_AUTH = true into the handoff shell when signed intent has triedAuth true', async () => {
    authMock.mockResolvedValue({ userId: null })
    process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY = 'pk_test_handoff_key'
    const signed = signIntent({
      target: 'contest',
      mode: 'signin',
      state: 'nonce-tried-auth',
      triedAuth: true,
      exp: Math.floor(Date.now() / 1000) + 900,
    })!

    const res = await handoffGet(
      makeReq('/auth/handoff', { [INTENT_COOKIE_NAME]: signed }),
    )
    expect(res.status).toBe(200)
    expect(res.headers.get('content-type')).toContain('text/html')

    const html = await res.text()
    expect(html).toContain('TRIED_AUTH = true')
    expect(html).toContain('https://clerk.beezy.fyi/npm/@clerk/clerk-js@6/dist/clerk.browser.js')
    expect(html).toContain('pk_test_handoff_key')

    const scriptMatch = /<script>([\s\S]*?)<\/script>/.exec(html)
    expect(scriptMatch).toBeTruthy()
    expect(scriptMatch![1]).not.toContain('`')
    expect(scriptMatch![1]).not.toContain('${')
  })

  it('falls back to 302 /auth/recover when no session and publishable key is unset', async () => {
    authMock.mockResolvedValue({ userId: null })
    delete process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY

    const res = await handoffGet(makeReq('/auth/handoff'))
    expect(res.status).toBe(302)
    expect(res.headers.get('location')).toBe('https://beezy.fyi/auth/recover')
  })

  it('finishes contest crossing on server when signed in and returns 502 on mint failure', async () => {
    authMock.mockResolvedValue({ userId: 'user_456' })
    currentUserMock.mockResolvedValue({ username: 'luc' })
    const signed = signIntent({
      target: 'contest',
      mode: 'signin',
      state: 'nonce-handoff',
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) + 900,
    })!

    mintBridgeCodeMock.mockResolvedValueOnce({
      status: 200,
      body: { code: 'HANDOFF456', expiresIn: 60 },
    })
    const okRes = await handoffGet(
      makeReq('/auth/handoff', { [INTENT_COOKIE_NAME]: signed }),
    )
    expect(okRes.status).toBe(302)
    expect(okRes.headers.get('location')).toBe(
      'https://contest.beezy.fyi/auth/callback?handoff=HANDOFF456',
    )
    expect(okRes.cookies.get(INTENT_COOKIE_NAME)?.value).toBe('')

    mintBridgeCodeMock.mockResolvedValueOnce({ status: 502, body: {} })
    const failRes = await handoffGet(
      makeReq('/auth/handoff', { [INTENT_COOKIE_NAME]: signed }),
    )
    expect(failRes.status).toBe(502)
    expect(await failRes.text()).toBe(
      'The contest sign-in could not be started. Go back and try again in a minute.',
    )
  })
})
