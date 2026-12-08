/**
 * @jest-environment node
 */
const authMock = jest.fn()
const currentUserMock = jest.fn()

jest.mock('@clerk/nextjs/server', () => ({
  auth: () => authMock(),
  currentUser: () => currentUserMock(),
}))

import { GET } from '@/app/api/contest-bridge/start/route'

describe('GET /api/contest-bridge/start', () => {
  const prevEnv = { ...process.env }
  const prevFetch = global.fetch

  beforeEach(() => {
    jest.clearAllMocks()
    process.env.CONTEST_ENABLED = '1'
    process.env.CONTEST_APP_URL = 'https://contest.beezy.fyi'
    process.env.BETTING_API_URL = 'https://api.beezy.test'
    process.env.BETTING_API_KEY = 'site-key'
  })

  afterEach(() => {
    process.env = { ...prevEnv }
    global.fetch = prevFetch
  })

  it('redirects signed-out visitors to /login with redirect_url', async () => {
    authMock.mockResolvedValue({ userId: null })
    const res = await GET(new Request('https://beezy.fyi/api/contest-bridge/start'))
    expect(res.status).toBe(307)
    const location = res.headers.get('location') ?? ''
    expect(location).toContain('/login?redirect_url=')
    expect(location).toContain(encodeURIComponent('/api/contest-bridge/start'))
  })

  it('mints a bridge code for a signed-in user and redirects to /auth/callback', async () => {
    authMock.mockResolvedValue({ userId: 'user_123' })
    currentUserMock.mockResolvedValue({
      username: 'luc',
      primaryEmailAddress: { verification: { status: 'verified' } },
      privateMetadata: {},
    })
    const fetchMock = jest.fn().mockResolvedValue({
      status: 200,
      json: async () => ({ code: 'CODE123', expiresIn: 60 }),
    })
    global.fetch = fetchMock as unknown as typeof fetch

    const res = await GET(new Request('https://beezy.fyi/api/contest-bridge/start'))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(String(url)).toMatch(/\/api\/contest\/bridge\/mint$/)
    expect(JSON.parse(String(init?.body ?? '{}')).userId).toBe('user_123')
    expect(res.status).toBe(307)
    expect(res.headers.get('location')).toBe('https://contest.beezy.fyi/auth/callback?code=CODE123')
  })
})
