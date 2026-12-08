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

  it('renders the waitlist card for a non-bridge redirect_url', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({ redirect_url: '/contest' }) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('New accounts are waitlist-only')
  })

  it('renders the Discord card when no redirect_url is provided', async () => {
    const el = await LoginPage({ searchParams: Promise.resolve({}) })
    const html = renderToStaticMarkup(el)
    expect(html).toContain('Join the Discord')
  })
})
