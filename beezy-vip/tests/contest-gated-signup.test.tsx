import '@testing-library/jest-dom'
import { render, screen } from '@testing-library/react'

const checkInviteCodeMock = jest.fn()
const apiGetStatsMock = jest.fn()

jest.mock('@clerk/nextjs', () => ({
  SignUp: ({
    fallbackRedirectUrl,
    forceRedirectUrl,
    signInFallbackRedirectUrl,
    signInForceRedirectUrl,
    signInUrl,
  }: {
    fallbackRedirectUrl?: string
    forceRedirectUrl?: string
    signInFallbackRedirectUrl?: string
    signInForceRedirectUrl?: string
    signInUrl?: string
  }) => (
    <div
      data-testid="clerk-signup"
      data-fallback={fallbackRedirectUrl}
      data-force={forceRedirectUrl}
      data-signin={signInUrl}
      data-signin-fallback={signInFallbackRedirectUrl}
      data-signin-force={signInForceRedirectUrl}
    />
  ),
}))

jest.mock('@/lib/contest/backend', () => ({
  checkInviteCode: (...args: unknown[]) => checkInviteCodeMock(...args),
}))

jest.mock('@/lib/betting-api', () => ({
  apiGetStats: (...args: unknown[]) => apiGetStatsMock(...args),
}))

import ContestSignupPage from '@/app/signup/contest/page'
import SignupPage from '@/app/signup/page'

describe('/signup/contest', () => {
  const prevEnv = { ...process.env }

  beforeEach(() => {
    jest.clearAllMocks()
    process.env.CONTEST_ENABLED = '1'
    process.env.CONTEST_SLUG = 'bowls-2026'
    delete process.env.AUTH_DISABLED
  })

  afterEach(() => {
    process.env = { ...prevEnv }
  })

  it('opens the Clerk SignUp flow for a valid invite code', async () => {
    checkInviteCodeMock.mockResolvedValue({ status: 200, body: { valid: true } })

    const el = await ContestSignupPage({ searchParams: Promise.resolve({ code: 'bakla' }) })
    render(el)

    const signup = screen.getByTestId('clerk-signup')
    expect(signup).toBeInTheDocument()
    expect(signup).toHaveAttribute('data-force', '/api/contest-bridge/start?code=bakla')
    expect(signup).toHaveAttribute('data-fallback', '/api/contest-bridge/start?code=bakla')
    // OPS-140: an OAuth attempt that Clerk transfers to sign-in (existing account) follows the signIn* pair;
    // both must carry the bridge start or the return falls through to the instance home URL.
    expect(signup).toHaveAttribute('data-signin-force', '/api/contest-bridge/start?code=bakla')
    expect(signup).toHaveAttribute('data-signin-fallback', '/api/contest-bridge/start?code=bakla')
    expect(screen.queryByLabelText('Email address')).not.toBeInTheDocument()
    expect(screen.getByText('Your invite code unlocks your $5,000 contest entry.')).toBeInTheDocument()
    expect(screen.queryByText(/unlocks account creation/)).not.toBeInTheDocument()
  })

  it('shows the invite-only notice for an invalid invite code', async () => {
    checkInviteCodeMock.mockResolvedValue({ status: 200, body: { valid: false } })

    const el = await ContestSignupPage({ searchParams: Promise.resolve({ code: 'bogus' }) })
    render(el)

    expect(screen.queryByTestId('clerk-signup')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup')
    expect(screen.queryByText(/waitlist/i)).not.toBeInTheDocument()
    expect(screen.getByText(/That invite code is invalid or already used\./)).toBeInTheDocument()
  })

  it('shows the invite-only notice when an invite code is exhausted', async () => {
    // Backend /invite-check collapses an exhausted code (uses >= max_uses) into { valid: false },
    // so the gated page treats it identically to an invalid code.
    checkInviteCodeMock.mockResolvedValue({ status: 200, body: { valid: false } })

    const el = await ContestSignupPage({ searchParams: Promise.resolve({ code: 'usedup' }) })
    render(el)

    expect(screen.queryByTestId('clerk-signup')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup')
    expect(screen.queryByText(/waitlist/i)).not.toBeInTheDocument()
    expect(screen.getByText(/That invite code is invalid or already used\./)).toBeInTheDocument()
  })

  it('carries the code through both the SignUp fallback and the existing-account link', async () => {
    checkInviteCodeMock.mockResolvedValue({ status: 200, body: { valid: true } })

    const el = await ContestSignupPage({ searchParams: Promise.resolve({ code: 'bakla' }) })
    render(el)

    const signup = screen.getByTestId('clerk-signup')
    expect(signup.getAttribute('data-fallback')).toContain('code=bakla')
    const link = screen.getByRole('link', { name: 'Sign in and continue to the contest' })
    expect(link).toHaveAttribute('href', '/api/contest-bridge/start?code=bakla')
  })

  it('shows the invite-only notice without calling checkInviteCode when code is missing', async () => {
    const el = await ContestSignupPage({ searchParams: Promise.resolve({}) })
    render(el)

    expect(screen.queryByTestId('clerk-signup')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup')
    expect(screen.queryByText(/waitlist/i)).not.toBeInTheDocument()
    expect(screen.getByText(/You need a valid invite code to enter the contest/)).toBeInTheDocument()
    expect(checkInviteCodeMock).not.toHaveBeenCalled()
  })

  it('shows the invite-only notice without calling checkInviteCode when the contest is disabled', async () => {
    process.env.CONTEST_ENABLED = '0'

    const el = await ContestSignupPage({ searchParams: Promise.resolve({ code: 'bakla' }) })
    render(el)

    expect(screen.queryByTestId('clerk-signup')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup')
    expect(screen.queryByText(/waitlist/i)).not.toBeInTheDocument()
    expect(screen.getByText(/You need a valid invite code to enter the contest/)).toBeInTheDocument()
    expect(checkInviteCodeMock).not.toHaveBeenCalled()
  })

  it('opens direct /signup to everyone with the Clerk SignUp form', async () => {
    apiGetStatsMock.mockResolvedValue({ bySystem: [] })

    const el = await SignupPage()
    render(el)

    expect(screen.getByRole('heading', { name: 'Create your account' })).toBeInTheDocument()
    expect(screen.getByTestId('clerk-signup')).toBeInTheDocument()
    expect(screen.queryByText(/waitlist/i)).not.toBeInTheDocument()
  })
})
