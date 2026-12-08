import '@testing-library/jest-dom'
import { render, screen } from '@testing-library/react'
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
  it('leads with Create account and the standing framing', () => {
    render(<Hero />)

    expect(screen.getByRole('link', { name: 'Create account' })).toHaveAttribute('href', '/signup')
    expect(screen.getByText(/Free to read for now/)).toBeInTheDocument()
    expect(screen.getByText(/goes behind a paywall eventually/)).toBeInTheDocument()
    expect(screen.queryByText(/From \$\d+/)).not.toBeInTheDocument()
  })
})

describe('OPS-136: Discord band', () => {
  it('is a single Join the Discord nudge in the owner framing', () => {
    const { container } = render(<DiscordFollowCTA />)

    const join = screen.getByRole('link', { name: /Join the Discord/ })
    expect(join).toHaveAttribute('href', DISCORD_URL)
    expect(screen.getByText(/free community lives in our Discord/)).toBeInTheDocument()
    expect(screen.getByText(/whether you have an account or not/)).toBeInTheDocument()
    expect(container.textContent).not.toContain('\u2014')
    expect(container.textContent).not.toMatch(/waitlist/i)
  })
})
