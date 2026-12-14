export const dynamic = 'force-dynamic'

import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { ContestClient } from '@/components/contest/contest-client'
import { FeedErrorCard } from '@/components/contest/feed-error'
import { getSessionToken } from '@/lib/auth'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { contestSignInHref, contestSignUpHref, contestWaitlistHref } from '@/lib/clerk-config'
import { fetchFeed, fetchPublicBoard } from '@/lib/contest/backend'
import { sampleFeed } from '@/lib/contest/fixture'
import { contestUser, isContestAdmin } from '@/lib/contest/identity'
import { OAUTH_FLOW_COOKIE } from '@/lib/contest/oidc'
import { strandedRetryDecision } from '@/lib/contest/stranded'
import type { ContestFeed } from '@/lib/contest/types'

export default async function ContestPage({
  searchParams,
}: {
  searchParams?: Promise<Record<string, string | string[] | undefined>>
} = {}) {
  const sp = (await searchParams) ?? {}
  const initialCode = typeof sp.code === 'string' ? sp.code : ''
  const authError = sp.auth_error === 'retry' ? 'retry' : undefined
  const slug = (process.env.CONTEST_SLUG ?? '').trim()

  if (slug) {
    const user = await contestUser()
    if (!user) {
      const sessionToken = await getSessionToken()
      if (!AUTH_DISABLED && !sessionToken) {
        // Stranded-crossing trigger (lib/contest/stranded.ts): a live flow cookie on a signed-out board load
        // means an earlier sign-in authenticated at Clerk (or was abandoned) without the browser ever reaching
        // /auth/callback — the Dec 14, 2026 Google failure shape, which left no trace anywhere. Restart the
        // crossing once: with a live Clerk session it completes as server-side redirects; without one the
        // player simply lands on the sign-in page again. The trigger point is also the telemetry point, so
        // the next stranded player is diagnosable from the function logs alone.
        const flowRaw = (await cookies()).get(OAUTH_FLOW_COOKIE)?.value ?? ''
        const decision = strandedRetryDecision({
          flowCookieRaw: flowRaw,
          sessionPresent: false,
          nowSeconds: Math.floor(Date.now() / 1000),
        })
        if (decision.action === 'retry') {
          const invite = decision.invite || initialCode
          console.info(
            '[auth-telemetry]',
            JSON.stringify({
              route: '/',
              outcome: 'stranded_retry',
              flow_age_s: decision.flowAgeSeconds,
              invite_present: Boolean(invite),
            }),
          )
          redirect(`/auth/start?mode=signin&stranded=1${invite ? `&invite=${encodeURIComponent(invite)}` : ''}`)
        }
      }
      // A session cookie that failed validation means the backend revoked or expired it; surface the recovery banner.
      const sessionEnded = !AUTH_DISABLED && Boolean(sessionToken)
      const r = await fetchPublicBoard(slug)
      if (r.status === 404) {
        return <FeedErrorCard message="This contest is not open." />
      }
      if (r.status !== 200) {
        return <FeedErrorCard message="Could not load the board right now. Check your connection and try again." />
      }
      const previewFeed: ContestFeed = {
        name: r.body.name,
        sample: false,
        rules: r.body.rules,
        nowIso: r.body.nowIso,
        me: { joined: false, displayName: '', suggestedName: '', boostsRemaining: r.body.rules.profitBoostsPerPlayer },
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
          sessionEnded={sessionEnded}
          authError={authError}
          signedOutPreview={{
            signInUrl: contestSignInHref(initialCode),
            signUpUrl: contestSignUpHref(),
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
        userId={user.id}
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
