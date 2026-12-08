export const dynamic = 'force-dynamic'

import type { Metadata } from 'next'
import { SignIn } from '@clerk/nextjs'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { DISCORD_URL } from '@/lib/links'

export const metadata: Metadata = { title: 'Sign in' }

/**
 * A post-sign-in destination is honoured only when it is a same-site path (no open redirects). Gated surfaces
 * send their visitors here with ?redirect_url=/their-page (Clerk's own middleware flow uses the same parameter),
 * and the destination is passed to the Clerk form explicitly so the return trip does not depend on the widget
 * re-reading the query string.
 *
 * Below the form, the page handles three cases:
 * - Bridge visit (redirect === '/api/contest-bridge/start'): bare form only, no card under it, because the
 *   visitor is mid-crossing to the standalone contest app.
 * - Any other redirect_url: renders the open-sign-up card pointing to /signup.
 * - No redirect: renders the framing card (sign-up open, free for now, paywall eventually, Discord).
 */
function localRedirect(raw: string | string[] | undefined): string | undefined {
  const v = Array.isArray(raw) ? raw[0] : raw
  if (!v || !v.startsWith('/') || v.startsWith('//') || v.includes('\\')) return undefined
  return v
}

export default async function LoginPage({ searchParams }: { searchParams?: Promise<Record<string, string | string[] | undefined>> } = {}) {
  const redirect = localRedirect((await searchParams)?.redirect_url)
  const bridge = redirect === '/api/contest-bridge/start'
  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4 py-12">
      <div className="grid w-full max-w-[400px] justify-items-center gap-4">
        <h1 className="text-title-2-bold text-text-primary">Sign in</h1>
        {/* The Clerk form only exists when Clerk is on (never under AUTH_DISABLED, which has no ClerkProvider). */}
        {!AUTH_DISABLED && <SignIn routing="hash" signUpUrl="/signup" fallbackRedirectUrl={redirect} />}
        {!bridge && (redirect ? (
          <div className="w-full rounded-xl border border-separator-border bg-background-primary-default px-4.5 py-4 text-center shadow-card">
            <p className="mb-3 text-body-2-regular text-text-secondary">
              Sign-up is open. If you already have a beezy.fyi account, sign in above and you will head straight back. If you do not have an account yet, create one and then come back here.
            </p>
            <a href="/signup" className="btn btn-primary w-full">
              Create an account
            </a>
          </div>
        ) : (
          <div className="w-full rounded-xl border border-separator-border bg-background-primary-default px-4.5 py-4 text-center shadow-card">
            <p className="mb-3 text-body-2-regular text-text-secondary">
              The picks, +EV alerts and results are free to read for now, and they will go behind a paywall eventually. Sign-up is open if you want an account. The free community lives in our Discord.
            </p>
            <a href="/signup" className="btn btn-primary mb-2.5 w-full">
              Create an account
            </a>
            <a href={DISCORD_URL} target="_blank" rel="noopener noreferrer" className="btn btn-ghost w-full">
              Join the Discord
            </a>
          </div>
        ))}
      </div>
    </div>
  )
}
