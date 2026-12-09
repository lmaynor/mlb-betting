/** @jest-environment node */
import {
  signIntent,
  verifyIntent,
  validReturnTo,
  type AuthIntentPayload,
} from '@/lib/auth/intent'

describe('lib/auth/intent', () => {
  const prevEnv = { ...process.env }

  beforeEach(() => {
    process.env.CLERK_SECRET_KEY = 'sk_test_intent_secret'
  })

  afterEach(() => {
    process.env = { ...prevEnv }
  })

  it('signs and verifies a valid payload round-trip', () => {
    const payload: AuthIntentPayload = {
      target: 'contest',
      mode: 'signup',
      state: 'nonce-abc',
      invite: 'BAKLA',
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) + 900,
    }
    const token = signIntent(payload)
    expect(token).toBeTruthy()
    expect(verifyIntent(token)).toEqual(payload)
  })

  it('rejects a tampered payload', () => {
    const payload: AuthIntentPayload = {
      target: 'site',
      mode: 'signin',
      returnTo: '/dashboard',
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) + 900,
    }
    const token = signIntent(payload)!
    const [, sig] = token.split('.')
    const tamperedBody = Buffer.from(
      JSON.stringify({ ...payload, returnTo: '/admin' }),
      'utf8',
    ).toString('base64url')
    expect(verifyIntent(`${tamperedBody}.${sig}`)).toBeNull()
  })

  it('rejects an expired payload', () => {
    const payload: AuthIntentPayload = {
      target: 'site',
      mode: 'signin',
      returnTo: '/',
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) - 10,
    }
    const token = signIntent(payload)
    expect(verifyIntent(token)).toBeNull()
  })

  it('returns null when CLERK_SECRET_KEY is missing', () => {
    delete process.env.CLERK_SECRET_KEY
    const payload: AuthIntentPayload = {
      target: 'site',
      mode: 'signin',
      returnTo: '/',
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) + 900,
    }
    expect(signIntent(payload)).toBeNull()
    expect(verifyIntent('abc.def')).toBeNull()
  })

  it('validates same-site returnTo paths', () => {
    expect(validReturnTo('/dashboard')).toBe('/dashboard')
    expect(validReturnTo('/picks?sport=nba')).toBe('/picks?sport=nba')
    expect(validReturnTo('//evil.com')).toBeUndefined()
    expect(validReturnTo('/\\evil.com')).toBeUndefined()
    expect(validReturnTo('https://evil.com')).toBeUndefined()
  })
})
