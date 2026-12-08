import { renderToStaticMarkup } from 'react-dom/server'

let lastSignInProps: Record<string, unknown> | undefined

jest.mock('@clerk/nextjs', () => ({
  SignIn: (props: Record<string, unknown>) => {
    lastSignInProps = props
    return <div data-testid="clerk-signin" />
  },
}))

import LoginPage from '@/app/login/page'

describe('LoginPage', () => {
  const prevContestAppUrl = process.env.CONTEST_APP_URL

  beforeEach(() => {
    lastSignInProps = undefined
    delete process.env.CONTEST_APP_URL
  })

  afterAll(() => {
    if (prevContestAppUrl === undefined) delete process.env.CONTEST_APP_URL
    else process.env.CONTEST_APP_URL = prevContestAppUrl
  })

  it('renders only the Sign in heading and Clerk form for a contest bridge visit', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({ redirect_url: '/api/contest-bridge/start' }) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('data-testid="clerk-signin"')
    expect(html).not.toMatch(/waitlist/i)
    expect(html).not.toMatch(/discord/i)
    expect(html).not.toMatch(/join the waitlist/i)
    expect(lastSignInProps?.signUpUrl).toBe('https://contest.beezy.fyi/')
    expect(lastSignInProps?.fallbackRedirectUrl).toBe('/api/contest-bridge/start')
    // OPS-140: a sign-in attempt Clerk transfers to sign-up follows the signUp* pair; on a bridge visit both
    // must carry the bridge start or the return falls through to the instance home URL.
    expect(lastSignInProps?.signUpForceRedirectUrl).toBe('/api/contest-bridge/start')
    expect(lastSignInProps?.signUpFallbackRedirectUrl).toBe('/api/contest-bridge/start')
  })

  it('routes Sign up to the contest entry with the invite code on a coded bridge visit', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({ redirect_url: '/api/contest-bridge/start?code=bakla' }) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('data-testid="clerk-signin"')
    expect(html).not.toMatch(/waitlist/i)
    expect(html).not.toMatch(/discord/i)
    expect(lastSignInProps?.signUpUrl).toBe('https://contest.beezy.fyi/?code=bakla')
    expect(lastSignInProps?.fallbackRedirectUrl).toBe('/api/contest-bridge/start?code=bakla')
    expect(lastSignInProps?.signUpForceRedirectUrl).toBe('/api/contest-bridge/start?code=bakla')
    expect(lastSignInProps?.signUpFallbackRedirectUrl).toBe('/api/contest-bridge/start?code=bakla')
  })

  it('renders the open-sign-up card for a non-bridge redirect_url', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({ redirect_url: '/contest' }) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('Already have an account?')
    expect(html).toContain('Create an account')
    expect(html).not.toMatch(/waitlist/i)
    expect(lastSignInProps?.signUpUrl).toBe('/signup')
    // Off a bridge visit the signUp* pair stays unset: a transferred sign-up keeps Clerk's default handling.
    expect(lastSignInProps?.signUpForceRedirectUrl).toBeUndefined()
    expect(lastSignInProps?.signUpFallbackRedirectUrl).toBeUndefined()
  })

  it('renders the framing card when no redirect_url is provided', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({}) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('Create an account')
    expect(html).toContain('Join the Discord')
    expect(html).toContain('while paid plans are in the works')
    expect(html).not.toMatch(/waitlist/i)
    expect(html).not.toContain('Paid plans are not open yet')
    expect(lastSignInProps?.signUpUrl).toBe('/signup')
  })
})
