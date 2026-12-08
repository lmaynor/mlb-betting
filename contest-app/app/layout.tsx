import type { Metadata } from 'next'
import { ClerkProvider } from '@clerk/nextjs'
import { IBM_Plex_Mono, Plus_Jakarta_Sans, Space_Grotesk } from 'next/font/google'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { clerkSatelliteConfig } from '@/lib/clerk-config'
import './globals.css'
import './contest.css'

const uiSans = Plus_Jakarta_Sans({ subsets: ['latin'], variable: '--font-inter', display: 'swap' })
const displaySans = Space_Grotesk({ subsets: ['latin'], variable: '--font-display', display: 'swap' })
const plexMono = IBM_Plex_Mono({ subsets: ['latin'], variable: '--font-mono', weight: ['400', '500', '600', '700'], display: 'swap' })

export const viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#090a0f',
}

export const metadata: Metadata = {
  title: {
    default: 'Bankroll Challenge — contest.beezy.fyi',
    template: '%s — contest.beezy.fyi',
  },
  description: 'A play-money betting contest: straights, parlays, teasers, round robins and same-game parlays, picks hidden until kickoff.',
  robots: { index: false, follow: false },
  formatDetection: { telephone: false },
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const sat = clerkSatelliteConfig()
  const doc = (
    <html lang="en" className={`dark ${uiSans.variable} ${displaySans.variable} ${plexMono.variable}`}>
      <body>{children}</body>
    </html>
  )

  if (AUTH_DISABLED) return doc

  if (sat.isSatellite) {
    return (
      <ClerkProvider
        isSatellite
        domain={sat.domain}
        signInUrl={sat.signInUrl}
        signUpUrl={sat.signUpUrl}
        afterSignOutUrl="/"
      >
        {doc}
      </ClerkProvider>
    )
  }

  return (
    <ClerkProvider
      signInUrl={sat.signInUrl}
      signUpUrl={sat.signUpUrl}
      afterSignOutUrl="/"
    >
      {doc}
    </ClerkProvider>
  )
}
