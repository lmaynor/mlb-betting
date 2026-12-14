import { afterEach, describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { generateKeyPairSync, sign } from 'node:crypto'
import {
  CLERK_ISSUER,
  FLOW_COOKIE_TTL_SECONDS,
  OAUTH_SCOPES,
  buildAuthorizeUrl,
  decodeFlowCookie,
  encodeFlowCookie,
  exchangeAuthorizationCode,
  exchangeAuthorizationCodeDetailed,
  flowCookieExpired,
  pkceChallengeS256,
  randomBase64Url,
  verifyIdToken,
} from './oidc'

const originalFetch = globalThis.fetch

afterEach(() => {
  globalThis.fetch = originalFetch
  delete process.env.CLERK_OAUTH_CLIENT_ID
  delete process.env.CLERK_OAUTH_CLIENT_SECRET
})

describe('oidc helpers', () => {
  it('pkceChallengeS256 matches the RFC 7636 Appendix B test vector', () => {
    assert.equal(
      pkceChallengeS256('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'),
      'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM',
    )
  })

  it('randomBase64Url returns base64url characters and distinct values', () => {
    const a = randomBase64Url(16)
    const b = randomBase64Url(16)
    assert.match(a, /^[A-Za-z0-9_-]+$/)
    assert.match(b, /^[A-Za-z0-9_-]+$/)
    assert.notEqual(a, b)
  })

  it('buildAuthorizeUrl sets the Clerk authorize endpoint and query params', () => {
    const raw = buildAuthorizeUrl({
      clientId: 'client_123',
      redirectUri: 'https://contest.beezy.fyi/auth/callback',
      state: 'state_abc',
      challenge: 'challenge_xyz',
    })
    const url = new URL(raw)
    assert.equal(url.origin, CLERK_ISSUER)
    assert.equal(url.pathname, '/oauth/authorize')
    assert.equal(url.searchParams.get('client_id'), 'client_123')
    assert.equal(url.searchParams.get('redirect_uri'), 'https://contest.beezy.fyi/auth/callback')
    assert.equal(url.searchParams.get('response_type'), 'code')
    assert.equal(url.searchParams.get('scope'), OAUTH_SCOPES)
    assert.equal(url.searchParams.get('state'), 'state_abc')
    assert.equal(url.searchParams.get('code_challenge'), 'challenge_xyz')
    assert.equal(url.searchParams.get('code_challenge_method'), 'S256')
  })

  it('encodeFlowCookie and decodeFlowCookie round-trip and reject invalid payloads', () => {
    const flow = { state: 'st_1', verifier: 'ver_1', invite: 'BAKLA' }
    assert.deepEqual(decodeFlowCookie(encodeFlowCookie(flow)), flow)

    const emptyInvite = { state: 'st_2', verifier: 'ver_2', invite: '' }
    assert.deepEqual(decodeFlowCookie(encodeFlowCookie(emptyInvite)), emptyInvite)

    assert.equal(decodeFlowCookie('not-a-cookie'), null)

    const missingVerifier = Buffer.from(JSON.stringify({ state: 'st_3', invite: '' }), 'utf8')
      .toString('base64url')
      .replace(/=+$/, '')
    assert.equal(decodeFlowCookie(missingVerifier), null)
  })

  it('flow cookie issued-at round-trips and drives the OPS-206 expiry judgment', () => {
    assert.equal(FLOW_COOKIE_TTL_SECONDS, 3600)

    const withIat = { state: 'st_4', verifier: 'ver_4', invite: '', iat: 1_800_000_000 }
    assert.deepEqual(decodeFlowCookie(encodeFlowCookie(withIat)), withIat)

    // A malformed issued-at is ignored, never fatal: the cookie still decodes without one.
    const badIat = Buffer.from(JSON.stringify({ state: 'st_5', verifier: 'ver_5', invite: '', iat: 'soon' }), 'utf8')
      .toString('base64url')
      .replace(/=+$/, '')
    assert.deepEqual(decodeFlowCookie(badIat), { state: 'st_5', verifier: 'ver_5', invite: '' })

    const now = 1_800_000_000
    assert.equal(flowCookieExpired({ state: 's', verifier: 'v', invite: '', iat: now - 3599 }, now), false)
    assert.equal(flowCookieExpired({ state: 's', verifier: 'v', invite: '', iat: now - 3601 }, now), true)
    assert.equal(flowCookieExpired({ state: 's', verifier: 'v', invite: '', iat: now + 120 }, now), false)
    // Pre-OPS-206 cookies carry no issued-at and are never judged expired here.
    assert.equal(flowCookieExpired({ state: 's', verifier: 'v', invite: '' }, now), false)
  })

  describe('verifyIdToken', () => {
    const { publicKey, privateKey } = generateKeyPairSync('rsa', { modulusLength: 2048 })
    const jwks = {
      keys: [{ ...publicKey.export({ format: 'jwk' }), kid: 'test-kid', kty: 'RSA' }],
    }

    function makeToken(claims: Record<string, unknown>, opts?: { kid?: string; alg?: string }): string {
      const header = { alg: opts?.alg ?? 'RS256', kid: opts?.kid ?? 'test-kid', typ: 'JWT' }
      const h = Buffer.from(JSON.stringify(header), 'utf8').toString('base64url').replace(/=+$/, '')
      const p = Buffer.from(JSON.stringify(claims), 'utf8').toString('base64url').replace(/=+$/, '')
      const signingInput = `${h}.${p}`
      const sig = sign('RSA-SHA256', Buffer.from(signingInput), privateKey).toString('base64url').replace(/=+$/, '')
      return `${signingInput}.${sig}`
    }

    function stubJwksFetch() {
      globalThis.fetch = (async (input: RequestInfo | URL) => {
        assert.equal(String(input), `${CLERK_ISSUER}/.well-known/jwks.json`)
        return { ok: true, status: 200, json: async () => jwks } as Response
      }) as typeof fetch
    }

    it('verifies a valid RS256 id_token and slices suggestedName to 20 chars', async () => {
      stubJwksFetch()
      const now = Math.floor(Date.now() / 1000)
      const token = makeToken({
        iss: CLERK_ISSUER,
        exp: now + 600,
        sub: 'user_test123',
        aud: 'client_abc',
        name: 'A Very Long Display Name Indeed',
        email_verified: true,
      })
      const identity = await verifyIdToken(token, 'client_abc')
      assert.deepEqual(identity, {
        userId: 'user_test123',
        suggestedName: 'A Very Long Display ',
        emailVerified: true,
      })
    })

    it('returns null for expired exp, wrong iss, aud mismatch, tampered payload, and unknown kid', async () => {
      stubJwksFetch()
      const now = Math.floor(Date.now() / 1000)
      const base = {
        iss: CLERK_ISSUER,
        exp: now + 600,
        sub: 'user_test123',
        aud: 'client_abc',
      }

      assert.equal(await verifyIdToken(makeToken({ ...base, exp: now - 10 }), 'client_abc'), null)
      assert.equal(await verifyIdToken(makeToken({ ...base, iss: 'https://other.example' }), 'client_abc'), null)
      assert.equal(await verifyIdToken(makeToken({ ...base, aud: 'wrong_client' }), 'client_abc'), null)

      const valid = makeToken(base)
      const [h, , s] = valid.split('.')
      const tamperedPayload = Buffer.from(JSON.stringify({ ...base, sub: 'user_hacker' }), 'utf8')
        .toString('base64url')
        .replace(/=+$/, '')
      assert.equal(await verifyIdToken(`${h}.${tamperedPayload}.${s}`, 'client_abc'), null)

      assert.equal(await verifyIdToken(makeToken(base, { kid: 'unknown-kid' }), 'client_abc'), null)
    })
  })

  describe('exchangeAuthorizationCode', () => {
    it('posts form-encoded params and returns id_token on 200, null on 400', async () => {
      process.env.CLERK_OAUTH_CLIENT_ID = 'client_id_1'
      process.env.CLERK_OAUTH_CLIENT_SECRET = 'client_secret_1'

      let capturedUrl = ''
      let capturedInit: RequestInit | undefined
      globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
        capturedUrl = String(input)
        capturedInit = init
        return { ok: true, status: 200, json: async () => ({ id_token: 'tok123' }) } as Response
      }) as typeof fetch

      const idToken = await exchangeAuthorizationCode({
        code: 'auth_code_1',
        verifier: 'verifier_1',
        redirectUri: 'https://contest.beezy.fyi/auth/callback',
      })

      assert.equal(idToken, 'tok123')
      assert.equal(capturedUrl, `${CLERK_ISSUER}/oauth/token`)
      assert.equal(capturedInit?.method, 'POST')
      assert.equal(
        (capturedInit?.headers as Record<string, string>)?.['Content-Type'],
        'application/x-www-form-urlencoded',
      )
      const body = capturedInit?.body as URLSearchParams
      assert.ok(body instanceof URLSearchParams)
      assert.equal(body.get('grant_type'), 'authorization_code')
      assert.equal(body.get('code'), 'auth_code_1')
      assert.equal(body.get('redirect_uri'), 'https://contest.beezy.fyi/auth/callback')
      assert.equal(body.get('client_id'), 'client_id_1')
      assert.equal(body.get('client_secret'), 'client_secret_1')
      assert.equal(body.get('code_verifier'), 'verifier_1')

      globalThis.fetch = (async () => {
        return { ok: false, status: 400, json: async () => ({ error: 'invalid_grant' }) } as Response
      }) as typeof fetch

      const failed = await exchangeAuthorizationCode({
        code: 'bad_code',
        verifier: 'verifier_1',
        redirectUri: 'https://contest.beezy.fyi/auth/callback',
      })
      assert.equal(failed, null)
    })
  })

  describe('exchangeAuthorizationCodeDetailed', () => {
    it("surfaces Clerk's error body on a failed exchange", async () => {
      process.env.CLERK_OAUTH_CLIENT_ID = 'client_id_1'
      process.env.CLERK_OAUTH_CLIENT_SECRET = 'client_secret_1'
      globalThis.fetch = (async () => {
        return {
          ok: false,
          status: 401,
          json: async () => ({ error: 'invalid_client', error_description: 'Client authentication failed' }),
        } as Response
      }) as typeof fetch

      const result = await exchangeAuthorizationCodeDetailed({
        code: 'auth_code_1',
        verifier: 'verifier_1',
        redirectUri: 'https://contest.beezy.fyi/auth/callback',
      })
      assert.equal(result.idToken, null)
      assert.deepEqual(result.failure, {
        status: 401,
        error: 'invalid_client',
        errorDescription: 'Client authentication failed',
      })
    })

    it('reports client_not_configured when the env is missing, without attempting the call', async () => {
      let called = false
      globalThis.fetch = (async () => {
        called = true
        throw new Error('must not be called')
      }) as typeof fetch

      const result = await exchangeAuthorizationCodeDetailed({
        code: 'auth_code_1',
        verifier: 'verifier_1',
        redirectUri: 'https://contest.beezy.fyi/auth/callback',
      })
      assert.equal(called, false)
      assert.equal(result.idToken, null)
      assert.equal(result.failure?.error, 'client_not_configured')
      assert.equal(result.failure?.status, null)
    })

    it('reports fetch_failed when the token endpoint is unreachable', async () => {
      process.env.CLERK_OAUTH_CLIENT_ID = 'client_id_1'
      process.env.CLERK_OAUTH_CLIENT_SECRET = 'client_secret_1'
      globalThis.fetch = (async () => {
        throw new TypeError('fetch failed')
      }) as typeof fetch

      const result = await exchangeAuthorizationCodeDetailed({
        code: 'auth_code_1',
        verifier: 'verifier_1',
        redirectUri: 'https://contest.beezy.fyi/auth/callback',
      })
      assert.equal(result.idToken, null)
      assert.equal(result.failure?.error, 'fetch_failed')
      assert.equal(result.failure?.status, null)
    })

    it('scrubs credential material out of Clerk error text', async () => {
      process.env.CLERK_OAUTH_CLIENT_ID = 'client_id_1'
      process.env.CLERK_OAUTH_CLIENT_SECRET = 'client_secret_1'
      globalThis.fetch = (async () => {
        return {
          ok: false,
          status: 400,
          json: async () => ({
            error: 'invalid_grant',
            error_description: 'code auth_code_1 with verifier verifier_1 and secret client_secret_1 rejected',
          }),
        } as Response
      }) as typeof fetch

      const result = await exchangeAuthorizationCodeDetailed({
        code: 'auth_code_1',
        verifier: 'verifier_1',
        redirectUri: 'https://contest.beezy.fyi/auth/callback',
      })
      assert.equal(result.failure?.error, 'invalid_grant')
      assert.ok(!String(result.failure?.errorDescription).includes('auth_code_1'))
      assert.ok(!String(result.failure?.errorDescription).includes('verifier_1'))
      assert.ok(!String(result.failure?.errorDescription).includes('client_secret_1'))
    })
  })
})
