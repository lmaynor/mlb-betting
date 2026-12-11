import type { Metadata } from 'next'
import { IBM_Plex_Mono, Plus_Jakarta_Sans, Space_Grotesk } from 'next/font/google'
import './globals.css'

// Three faces. Variable names are the contract with globals.css and ~1,600 inline styles: --font-inter is the dense UI
// face (historical name, now Plus Jakarta Sans), --font-display is headings and the wordmark, --font-mono is every number.
const uiSans = Plus_Jakarta_Sans({ subsets: ['latin'], variable: '--font-inter', display: 'swap' })
const displaySans = Space_Grotesk({ subsets: ['latin'], variable: '--font-display', display: 'swap' })
const plexMono = IBM_Plex_Mono({ subsets: ['latin'], variable: '--font-mono', weight: ['400', '500', '600', '700'], display: 'swap' })
import { ClerkProvider } from '@clerk/nextjs'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { Nav } from '@/components/layout/nav'
import { LiveTicker } from '@/components/layout/live-ticker'
import { TickerSlot } from '@/components/layout/ticker-slot'
import { Footer } from '@/components/layout/footer'
import { BottomNav } from '@/components/layout/bottom-nav'
import { SectionTabs } from '@/components/layout/section-tabs'
import { AnonTrafficBeacon } from '@/components/anon-traffic-beacon'
import { Suspense } from 'react'
import { cookies } from 'next/headers'
import { jsonLdString, ORGANIZATION_LD, WEBSITE_LD } from '@/lib/seo'

export const viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#090a0f',
}

export const metadata: Metadata = {
  title: {
    default:  'beezy.fyi: Quantitative Sports Analytics',
    template: '%s | beezy.fyi',
  },
  description:
    'Quantitative models, prop research and a live +EV terminal across MLB, NFL, NHL and NBA. Paper-tracked, every result public.',
  metadataBase: new URL('https://beezy.fyi'),
  // iOS Safari turns "1-800-GAMBLER" in the footer into a tel link before React hydrates, which fails hydration on every iPhone page.
  formatDetection: { telephone: false },
  openGraph: {
    images: [{ url: '/brand/og-card.jpg?v=2', width: 2000, height: 1056, alt: 'beezy.fyi: Smarter tools. Bigger plays.' }],
    siteName: 'beezy.fyi',
    type:     'website',
  },
  twitter: {
    card:    'summary_large_image',
    site:    '@beezy_fyi',
    creator: '@beezy_fyi',
    images:  [{ url: '/brand/og-card.jpg?v=2', alt: 'beezy.fyi: Smarter tools. Bigger plays.' }],
  },
  appleWebApp: {
    capable: true,
    statusBarStyle: 'black-translucent',
    title: 'beezy.fyi',
  },
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const clientUat = AUTH_DISABLED ? undefined : (await cookies()).get('__client_uat')?.value
  const likelySignedIn = Boolean(clientUat && clientUat !== '0')

  const shell = (
    <html lang="en" className={`dark ${uiSans.variable} ${displaySans.variable} ${plexMono.variable}`}>
      <body>
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLdString([ORGANIZATION_LD, WEBSITE_LD]) }} />
        <div className="page-frame">
          {/* Pinned chrome is exactly two rows (lib/ia.ts chrome budget): the product bar, then the section tab strip.
              The LiveTicker is not chrome: it renders as a non-sticky strip inside Home and Scanner page bodies. */}
          <div className="site-chrome">
            <Nav authDisabled={AUTH_DISABLED} likelySignedIn={likelySignedIn} />
            <Suspense fallback={null}><SectionTabs /></Suspense>
          </div>
          <TickerSlot><LiveTicker /></TickerSlot>
          <main>{children}</main>
          <Footer authDisabled={AUTH_DISABLED} likelySignedIn={likelySignedIn} />
          <BottomNav />
          <AnonTrafficBeacon />
        </div>
      </body>
    </html>
  )
  // AUTH_DISABLED (lib/auth-mode.ts): local review without Clerk keys. Never true on a Vercel production deployment.
  return AUTH_DISABLED ? shell : (
    <ClerkProvider afterSignOutUrl="/" signInUrl="/login" signUpUrl="/signup">
      {shell}
    </ClerkProvider>
  )
}
