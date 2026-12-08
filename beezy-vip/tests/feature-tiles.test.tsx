import '@testing-library/jest-dom'
import { render, screen } from '@testing-library/react'

let mockSignedIn = false

jest.mock('@clerk/nextjs', () => ({
  SignedIn: ({ children }: { children: React.ReactNode }) => (mockSignedIn ? <>{children}</> : null),
  SignedOut: ({ children }: { children: React.ReactNode }) => (!mockSignedIn ? <>{children}</> : null),
  useUser: () => ({ isSignedIn: mockSignedIn, isLoaded: true }),
}))

import { FeatureTiles } from '@/components/landing/feature-tiles'
import { Hero } from '@/components/landing/hero'
import { DiscordFollowCTA } from '@/components/landing/discord-follow-cta'
import { DISCORD_URL } from '@/lib/links'

describe('OPS-136: landing feature tiles', () => {
  it('renders one tile per live surface with the right destination', () => {
    render(<FeatureTiles />)

    expect(screen.getByRole('link', { name: /\+EV Scanner/ })).toHaveAttribute('href', '/ev')
    expect(screen.getByRole('link', { name: /Daily Card/ })).toHaveAttribute('href', '/picks')
    expect(screen.getByRole('link', { name: /Results/ })).toHaveAttribute('href', '/results')
    expect(screen.getByRole('link', { name: /The Models/ })).toHaveAttribute('href', '/models')

    const discord = screen.getByRole('link', { name: /Free in the Discord/ })
    expect(discord).toHaveAttribute('href', DISCORD_URL)
    expect(discord).toHaveAttribute('target', '_blank')
  })

  it('carries no waitlist, contest or em dash copy', () => {
    const { container } = render(<FeatureTiles />)
    expect(container.textContent).not.toMatch(/waitlist/i)
    expect(container.textContent).not.toMatch(/contest/i)
    expect(container.textContent).not.toContain('\u2014')
  })
})

describe('OPS-136: tightened hero', () => {
  beforeEach(() => {
    mockSignedIn = false
  })

  it('leads with Create account and the standing framing', () => {
    render(<Hero />)

    expect(screen.getByRole('link', { name: 'Create account' })).toHaveAttribute('href', '/signup')
    expect(screen.getByRole('link', { name: "Today's picks" })).toHaveAttribute('href', '/picks')
    expect(screen.getByText(/Everything on the site is free right now/)).toBeInTheDocument()
    expect(screen.getByText(/Paid plans are coming later/)).toBeInTheDocument()
    expect(screen.queryByText(/From \$\d+/)).not.toBeInTheDocument()
  })

  it('shows Today\'s picks and Your dashboard when signed in', () => {
    mockSignedIn = true
    render(<Hero />)

    expect(screen.queryByRole('link', { name: 'Create account' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: "Today's picks" })).toHaveAttribute('href', '/picks')
    expect(screen.getByRole('link', { name: 'Your dashboard' })).toHaveAttribute('href', '/dashboard')
  })
})

describe('OPS-136: Discord band', () => {
  it('is a single Join the Discord nudge in the owner framing', () => {
    const { container } = render(<DiscordFollowCTA />)

    const join = screen.getByRole('link', { name: /Join the Discord/ })
    expect(join).toHaveAttribute('href', DISCORD_URL)
    expect(screen.getByText(/Get \+EV alerts, the daily card, and model notes in our Discord/)).toBeInTheDocument()
    expect(screen.getByText(/no account required/)).toBeInTheDocument()
    expect(container.textContent).not.toContain('\u2014')
    expect(container.textContent).not.toMatch(/waitlist/i)
  })
})
