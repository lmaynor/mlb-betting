/** @jest-environment node */
const authMock = jest.fn()
const verifyTokenMock = jest.fn()
const getUserMock = jest.fn()
const mintBridgeCodeMock = jest.fn()

jest.mock('@clerk/nextjs/server', () => ({
  auth: () => authMock(),
  verifyToken: (...args: unknown[]) => verifyTokenMock(...args),
  clerkClient: async () => ({
    users: {
      getUser: (...args: unknown[]) => getUserMock(...args),
    },
  }),
}))

jest.mock('@/lib/contest/backend', () => ({
  mintBridgeCode: (...args: unknown[]) => mintBridgeCodeMock(...args),
}))

import { NextRequest } from 'next/server'
import { POST } from '@/app/api/contest-bridge/mint/route'
import {
  INTENT_COOKIE_NAME,
  signIntent,
  verifyIntent,
  type AuthIntentPayload,
} from '@/lib/auth/intent'

function makePost(opts: { bearer?: string; intent?: AuthIntentPayload } = {}) {
  const headers = new Headers()
  if (opts.bearer) {
    headers.set('authorization', `Bearer ${opts.bearer}`)
  }
  if (opts.intent) {
    const signed = signIntent(opts.intent)
    if (signed) headers.set('cookie', `${INTENT_COOKIE_NAME}=${signed}`)
  }
  return new NextRequest('https://beezy.fyi/api/contest-bridge/mint', {
    method: 'POST',
    headers,
  })
}

describe('POST /api/contest-bridge/mint', () => {
  const prevEnv = { ...process.env }

  beforeEach(() => {
    jest.clearAllMocks()
    process.env.CLERK_SECRET_KEY = 'sk_test_mint_secret'
    process.env.CONTEST_ENABLED = '1'
    process.env.CONTEST_APP_URL = 'https://contest.beezy.fyi'
  })

  afterEach(() => {
    process.env = { ...prevEnv }
  })

  it('mints via Bearer JWT path and returns callback redirectUrl', async () => {
    verifyTokenMock.mockResolvedValue({ sub: 'user_bearer_1' })
    getUserMock.mockResolvedValue({
      username: 'luc',
      primaryEmailAddress: { verification: { status: 'verified' } },
      privateMetadata: { contest: { roles: { 'bowls-2026': 'participant' } } },
    })
    mintBridgeCodeMock.mockResolvedValue({
      status: 200,
      body: { code: 'HANDOFF99', expiresIn: 60 },
    })

    const res = await POST(
      makePost({
        bearer: 'jwt_abc',
        intent: {
          target: 'contest',
          mode: 'signin',
          state: 'nonce-xyz',
          invite: 'BAKLA',
          triedAuth: false,
          exp: Math.floor(Date.now() / 1000) + 900,
        },
      }),
    )

    expect(res.status).toBe(200)
    const body = await res.json()
    expect(body).toEqual({
      redirectUrl: 'https://contest.beezy.fyi/auth/callback?handoff=HANDOFF99',
    })
    expect(mintBridgeCodeMock).toHaveBeenCalledTimes(1)
    expect(mintBridgeCodeMock.mock.calls[0][0]).toBe('user_bearer_1')
    expect(mintBridgeCodeMock.mock.calls[0][2]).toMatch(/^[a-f0-9]{64}$/)
    expect(res.cookies.get(INTENT_COOKIE_NAME)?.value).toBe('')
  })

  it('returns bounce and sets triedAuth=true on first signed-out call', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await POST(
      makePost({
        intent: {
          target: 'contest',
          mode: 'signup',
          state: 'nonce-1',
          triedAuth: false,
          exp: Math.floor(Date.now() / 1000) + 900,
        },
      }),
    )

    expect(res.status).toBe(200)
    const body = await res.json()
    expect(body.action).toBe('bounce')
    expect(body.portalUrl).toBe(
      `https://accounts.beezy.fyi/sign-up?redirect_url=${encodeURIComponent('https://beezy.fyi/auth/handoff')}`,
    )
    const nextIntent = verifyIntent(res.cookies.get(INTENT_COOKIE_NAME)?.value)
    expect(nextIntent?.triedAuth).toBe(true)
  })

  it('returns halt with contestUrl on second signed-out call when triedAuth is already true', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await POST(
      makePost({
        intent: {
          target: 'contest',
          mode: 'signin',
          state: 'nonce-1',
          triedAuth: true,
          exp: Math.floor(Date.now() / 1000) + 900,
        },
      }),
    )

    expect(res.status).toBe(200)
    const body = await res.json()
    expect(body).toEqual({
      action: 'halt',
      contestUrl: 'https://contest.beezy.fyi',
    })
  })
})
