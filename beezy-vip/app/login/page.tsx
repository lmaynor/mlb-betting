export const dynamic = 'force-dynamic'

import type { Metadata } from 'next'
import { SignIn } from '@clerk/nextjs'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { contestAppUrl } from '@/lib/contest/flag'
import { DISCORD_URL } from '@/lib/links'

export const metadata: Metadata = { title: 'Sign in' }

/**
 * A post-sign-in destination is honoured only when it is a same-site path (no open redirects). Gated surfaces
 * send their visitors here with ?redirect_url=/their-page (Clerk's own middleware flow uses the same parameter),
 * and the destination is passed to the Clerk form explicitly so the return trip does not depend on the widget
 * re-reading the query string.
 *
 * The page handles three cases:
 * - Bridge visit (redirect path === '/api/contest-bridge/start', with or without ?code=): bare form only, no
 *   card under it, because the visitor is mid-crossing to the standalone contest app. The form's signUpUrl
 *   points back to the contest app's code-first entry (<contestAppUrl>/ or <contestAppUrl>/?code=<code>)
 *   rather than /signup, so an uninvited or code-holding visitor stays in the contest onboarding flow instead
 *   of landing on the main site's generic sign-up.
 * - Any other redirect_url: signUpUrl stays '/signup' and the page renders the open-sign-up card pointing
 *   to /signup.
 * - No redirect: signUpUrl stays '/signup' and the page renders the framing card (sign-up open, free for
 *   now, paywall eventually, Discord).
 */
function localRedirect(raw: string | string[] | undefined): string | undefined {
  const v = Array.isArray(raw) ? raw[0] : raw
  if (!v || !v.startsWith('/') || v.startsWith('//') || v.includes('\\')) return undefined
  return v
}

function parseBridgeRedirect(redirect: string | undefined): { bridge: boolean; code: string } {
  if (!redirect) return { bridge: false, code: '' }
  const url = new URL(redirect, 'https://placeholder.invalid')
  if (url.pathname !== '/api/contest-bridge/start') return { bridge: false, code: '' }
  return { bridge: true, code: (url.searchParams.get('code') ?? '').trim() }
}

function bridgeSignUpUrl(code: string): string {
  const target = new URL('/', contestAppUrl() || 'https://contest.beezy.fyi')
  if (code) target.searchParams.set('code', code)
  return target.toString()
}

export default async function LoginPage({ searchParams }: { searchParams?: Promise<Record<string, string | string[] | undefined>> } = {}) {
  const redirect = localRedirect((await searchParams)?.redirect_url)
  const { bridge, code } = parseBridgeRedirect(redirect)
  const signUpUrl = bridge ? bridgeSignUpUrl(code) : '/signup'
  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4 py-12">
      <div className="grid w-full max-w-[400px] justify-items-center gap-4">
        <h1 className="text-title-2-bold text-text-primary">Sign in</h1>
        {/* The Clerk form only exists when Clerk is on (never under AUTH_DISABLED, which has no ClerkProvider). */}
        {/* On a bridge visit the sign-up pair is set too: a sign-in attempt with an unknown email is transferred by
            Clerk to sign-up, and that completion follows the signUp* URLs. Without them (OPS-140) a transferred
            sign-up fell through to the instance's after-sign-up URL (the home page) and the bridge was lost. */}
        {!AUTH_DISABLED && (
          <SignIn
            routing="hash"
            signUpUrl={signUpUrl}
            fallbackRedirectUrl={redirect}
            {...(bridge ? { signUpForceRedirectUrl: redirect, signUpFallbackRedirectUrl: redirect } : {})}
          />
        )}
        {!bridge && (redirect ? (
          <div className="w-full rounded-xl border border-separator-border bg-background-primary-default px-4.5 py-4 text-center shadow-card">
            <p className="mb-3 text-body-2-regular text-text-secondary">
              Already have an account? Sign in above to go straight back. New here? Create a free account below.
            </p>
            <a href="/signup" className="btn btn-primary w-full">
              Create an account
            </a>
          </div>
        ) : (
          <div className="w-full rounded-xl border border-separator-border bg-background-primary-default px-4.5 py-4 text-center shadow-card">
            <p className="mb-3 text-body-2-regular text-text-secondary">
              Picks, +EV alerts, and results are open to everyone while paid plans are in the works. Create a free account below, or join the community in Discord.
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
