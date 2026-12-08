export const dynamic = 'force-dynamic'

import { ContestClient } from '@/components/contest/contest-client'
import { FeedErrorCard } from '@/components/contest/feed-error'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { clerkSatelliteConfig, contestSignInHref, contestWaitlistHref } from '@/lib/clerk-config'
import { fetchFeed, fetchPublicBoard } from '@/lib/contest/backend'
import { sampleFeed } from '@/lib/contest/fixture'
import { contestUser, isContestAdmin } from '@/lib/contest/identity'
import type { ContestFeed } from '@/lib/contest/types'

export default async function ContestPage({
  searchParams,
}: {
  searchParams?: Promise<Record<string, string | string[] | undefined>>
} = {}) {
  const sp = (await searchParams) ?? {}
  const initialCode = typeof sp.code === 'string' ? sp.code : ''
  const slug = (process.env.CONTEST_SLUG ?? '').trim()

  if (slug) {
    const user = await contestUser()
    if (!user) {
      const r = await fetchPublicBoard(slug)
      if (r.status === 404) {
        return <FeedErrorCard message="This contest is not open." />
      }
      if (r.status !== 200) {
        return <FeedErrorCard message="The board could not be loaded right now. Check your connection and try again." />
      }
      const sat = clerkSatelliteConfig()
      const previewFeed: ContestFeed = {
        name: r.body.name,
        sample: false,
        rules: r.body.rules,
        nowIso: r.body.nowIso,
        me: { joined: false, displayName: '', renamesLeft: 3, suggestedName: '' },
        balanceCents: 0,
        history: [],
        games: r.body.games,
        myBets: [],
        pool: [],
        leaderboard: r.body.leaderboard.map(row => ({
          ...row,
          openRiskCents: row.openRiskCents ?? 0,
        })),
      }
      return (
        <ContestClient
          feed={previewFeed}
          slug={slug}
          initialCode={initialCode}
          authDisabled={AUTH_DISABLED}
          signedOutPreview={{
            signInUrl: contestSignInHref(initialCode ? `/?code=${encodeURIComponent(initialCode)}` : '/'),
            signUpUrl: sat.signUpUrl,
            waitlistUrl: contestWaitlistHref(),
          }}
        />
      )
    }

    const [r, admin] = await Promise.all([
      fetchFeed(slug, user.id, user.suggestedName),
      isContestAdmin(slug),
    ])

    if (r.status === 404) {
      return <FeedErrorCard message="This contest is not open." />
    }
    if (r.status !== 200) {
      return <FeedErrorCard message="The board could not be loaded right now. Check your connection and try again." />
    }

    return (
      <ContestClient
        feed={r.body}
        slug={slug}
        initialCode={initialCode}
        isAdmin={admin}
        authDisabled={AUTH_DISABLED}
      />
    )
  }

  return (
    <ContestClient
      feed={sampleFeed(new Date().toISOString(), { broke: sp.preview === 'broke' })}
      initialCode={initialCode}
      authDisabled={AUTH_DISABLED}
    />
  )
}
