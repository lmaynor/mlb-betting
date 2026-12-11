import '@testing-library/jest-dom'
import { render, screen } from '@testing-library/react'

let mockSignedIn = false
const clerkSpy = jest.fn()

jest.mock('@clerk/nextjs', () => ({
  SignedIn: ({ children }: { children: React.ReactNode }) => {
    clerkSpy('SignedIn')
    return mockSignedIn ? <>{children}</> : null
  },
  SignedOut: ({ children }: { children: React.ReactNode }) => {
    clerkSpy('SignedOut')
    return !mockSignedIn ? <>{children}</> : null
  },
  useUser: () => {
    clerkSpy('useUser')
    return { isSignedIn: mockSignedIn, isLoaded: true }
  },
}))

import { Footer } from '@/components/layout/footer'
import { FooterAccountBlock } from '@/components/layout/footer-account-block'
import { Hero } from '@/components/landing/hero'
import { StoryBlock } from '@/components/landing/story-block'
import { PricingSection } from '@/components/landing/pricing'

describe('OPS-137: auth-aware chrome', () => {
  beforeEach(() => {
    mockSignedIn = false
    clerkSpy.mockClear()
  })

  describe('FooterAccountBlock', () => {
    it('renders Free accounts and Create an account when signed out', () => {
      render(<FooterAccountBlock />)
      expect(screen.getByText('Free accounts')).toBeInTheDocument()
      expect(screen.getByText(/Create a free account while picks and tools are open to everyone/)).toBeInTheDocument()
      expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup')
    })

    it('renders Your account and Open your dashboard without paragraph when signed in', () => {
      mockSignedIn = true
      render(<FooterAccountBlock />)
      expect(screen.getByText('Your account')).toBeInTheDocument()
      expect(screen.queryByText('Free accounts')).not.toBeInTheDocument()
      expect(screen.queryByText(/Create a free account while/)).not.toBeInTheDocument()
      expect(screen.getByRole('link', { name: 'Open your dashboard' })).toHaveAttribute('href', '/dashboard')
    })
  })

  describe('StoryBlock framing B', () => {
    it('renders Today\'s picks -> /picks when signed in', () => {
      mockSignedIn = true
      render(<StoryBlock summary={null} framing="B" />)
      expect(screen.queryByRole('link', { name: /Create an Account/i })).not.toBeInTheDocument()
      expect(screen.getByRole('link', { name: /Today's picks/i })).toHaveAttribute('href', '/picks')
    })
  })

  describe('PricingSection', () => {
    it('renders Go to your dashboard -> /dashboard on all pre-launch CTAs when signed in', () => {
      mockSignedIn = true
      render(<PricingSection />)
      expect(screen.queryByRole('link', { name: 'Create an account' })).not.toBeInTheDocument()
      const dashboardLinks = screen.getAllByRole('link', { name: 'Go to your dashboard' })
      expect(dashboardLinks).toHaveLength(4)
      for (const link of dashboardLinks) {
        expect(link).toHaveAttribute('href', '/dashboard')
      }
    })
  })

  describe('authDisabled', () => {
    beforeEach(() => {
      mockSignedIn = true
    })

    it('Footer renders signed-out block without mounting Clerk components', () => {
      render(<Footer authDisabled />)
      expect(clerkSpy).not.toHaveBeenCalled()
      expect(screen.getByText('Free accounts')).toBeInTheDocument()
      expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/signup')
      expect(screen.queryByRole('link', { name: 'Open your dashboard' })).not.toBeInTheDocument()
    })

    it('Hero renders signed-out CTAs without mounting Clerk components', () => {
      render(<Hero authDisabled />)
      expect(clerkSpy).not.toHaveBeenCalled()
      expect(screen.getByRole('link', { name: 'Create account' })).toHaveAttribute('href', '/signup')
      expect(screen.getByRole('link', { name: "Today's picks" })).toHaveAttribute('href', '/picks')
      expect(screen.queryByRole('link', { name: 'Your dashboard' })).not.toBeInTheDocument()
    })

    it('StoryBlock framing B renders signed-out link without mounting Clerk components', () => {
      render(<StoryBlock summary={null} framing="B" authDisabled />)
      expect(clerkSpy).not.toHaveBeenCalled()
      expect(screen.getByRole('link', { name: /Create an Account/i })).toHaveAttribute('href', '/signup')
      expect(screen.queryByRole('link', { name: /Today's picks/i })).not.toBeInTheDocument()
    })

    it('PricingSection renders signed-out CTAs without calling useUser', () => {
      render(<PricingSection authDisabled />)
      expect(clerkSpy).not.toHaveBeenCalled()
      expect(screen.queryByRole('link', { name: 'Go to your dashboard' })).not.toBeInTheDocument()
      const signupLinks = screen.getAllByRole('link', { name: 'Create an account' })
      expect(signupLinks).toHaveLength(4)
      for (const link of signupLinks) {
        expect(link).toHaveAttribute('href', '/signup')
      }
    })
  })
})
