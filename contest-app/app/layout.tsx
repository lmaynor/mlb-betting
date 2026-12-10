import type { Metadata } from 'next'
import { IBM_Plex_Mono, Plus_Jakarta_Sans, Space_Grotesk } from 'next/font/google'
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
    default: 'Bankroll Challenge | contest.beezy.fyi',
    template: '%s | contest.beezy.fyi',
  },
  description: 'A play-money betting contest: straights, parlays, teasers, round robins and same-game parlays, picks hidden until kickoff.',
  metadataBase: new URL('https://contest.beezy.fyi'),
  openGraph: {
    images: [{ url: '/og.jpg', width: 1206, height: 678, alt: 'Build Your Bankroll: sports prediction contest' }],
    siteName: 'contest.beezy.fyi',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    site: '@beezy_fyi',
    creator: '@beezy_fyi',
    images: [{ url: '/og.jpg', alt: 'Build Your Bankroll: sports prediction contest' }],
  },
  robots: { index: false, follow: false },
  formatDetection: { telephone: false },
  appleWebApp: { capable: true, title: 'Beezy Contest', statusBarStyle: 'black-translucent' },
  icons: { icon: '/icon-192.png', apple: '/apple-touch-icon.png' },
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`dark ${uiSans.variable} ${displaySans.variable} ${plexMono.variable}`}>
      <head>
        <link rel="preconnect" href="https://beezy.fyi" />
        <link rel="preconnect" href="https://accounts.beezy.fyi" />
        <link rel="preconnect" href="https://clerk.beezy.fyi" />
      </head>
      <body>{children}</body>
    </html>
  )
}
