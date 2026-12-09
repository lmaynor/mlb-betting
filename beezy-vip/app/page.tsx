import type { Metadata } from 'next'
import { Suspense } from 'react'
import { cookies } from 'next/headers'
import { AuthRescue }       from '@/components/auth/auth-rescue'
import { Hero }             from '@/components/landing/hero'
import { FeatureTiles }     from '@/components/landing/feature-tiles'
import { StoryBlock }       from '@/components/landing/story-block'
import { CommandCenter }     from '@/components/landing/command-center'
import { HowItWorks } from '@/components/landing/how-it-works'
import { RecentPicksTable } from '@/components/landing/recent-picks-table'
import { PricingSummary } from '@/components/landing/pricing-summary'
import { DiscordFollowCTA } from '@/components/landing/discord-follow-cta'
import { getLedgerSummary } from '@/lib/ledger-summary'
import { AUTH_DISABLED } from '@/lib/auth-mode'

export const revalidate = 1800 // OPS-66: lengthened from 300s; the data behind this page changes on a 30-minute-or-slower cadence, and every regeneration is a billed ISR write + origin render

export const metadata: Metadata = {
  title: { absolute: 'beezy.fyi: Quantitative Sports Betting Analytics & +EV Scanner' },
  description:
    'Find mispriced sportsbook lines with beezy.fyi. Market-derived +EV alerts, player prop projections and a public paper-tracked results ledger for NFL, NBA, NHL and MLB.',
}

export default async function HomePage() {
  const summary = await getLedgerSummary().catch(() => null)
  const clientUat = AUTH_DISABLED ? undefined : (await cookies()).get('__client_uat')?.value
  const likelySignedIn = Boolean(clientUat && clientUat !== '0')

  return (
    <div className="max-w-page mx-auto py-0 px-6">
      {!AUTH_DISABLED && <AuthRescue />}
      <Suspense fallback={
        <div style={{ marginTop: "28px" }} className="reveal h-[320px] rounded-control border border-separator-border bg-background-primary-default" />
      }>
        <Hero authDisabled={AUTH_DISABLED} likelySignedIn={likelySignedIn} />
      </Suspense>
      <FeatureTiles />
      <Suspense fallback={null}>
        <StoryBlock summary={summary} authDisabled={AUTH_DISABLED} likelySignedIn={likelySignedIn} />
      </Suspense>
      <Suspense fallback={null}>
        <CommandCenter />
      </Suspense>
      <Suspense fallback={null}>
        <RecentPicksTable />
      </Suspense>
      <HowItWorks />
      <PricingSummary />
      <DiscordFollowCTA />
    </div>
  )
}
