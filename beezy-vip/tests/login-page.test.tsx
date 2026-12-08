import { renderToStaticMarkup } from 'react-dom/server'

jest.mock('@clerk/nextjs', () => ({
  SignIn: () => <div data-testid="clerk-signin" />,
}))

import LoginPage from '@/app/login/page'

describe('LoginPage', () => {
  it('renders only the Sign in heading and Clerk form for a contest bridge visit', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({ redirect_url: '/api/contest-bridge/start' }) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('data-testid="clerk-signin"')
    expect(html).not.toMatch(/waitlist/i)
    expect(html).not.toMatch(/discord/i)
    expect(html).not.toMatch(/join the waitlist/i)
  })

  it('renders the open-sign-up card for a non-bridge redirect_url', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({ redirect_url: '/contest' }) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('Sign-up is open')
    expect(html).toContain('Create an account')
    expect(html).not.toMatch(/waitlist/i)
  })

  it('renders the framing card when no redirect_url is provided', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({}) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('Create an account')
    expect(html).toContain('Join the Discord')
    expect(html).toContain('go behind a paywall eventually')
    expect(html).not.toMatch(/waitlist/i)
    expect(html).not.toContain('Paid plans are not open yet')
  })
})
