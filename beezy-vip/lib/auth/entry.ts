/**
 * Shared server-side entry logic for /auth/entry, /login, and /signup.
 *
 * Captures the user's auth intent in a signed HttpOnly cookie and branches
 * deterministically on server state (auth().userId and __client_uat) before
 * any ClerkJS ever loads on beezy.fyi. Signed-in users finish immediately
 * without passing through /auth/handoff unless contest minting fails.
 */
import { NextRequest, NextResponse } from 'next/server'
import { auth } from '@clerk/nextjs/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { contestAppUrl } from '@/lib/contest/flag'
import { finishContestCrossing } from '@/lib/auth/finish'
import {
  INTENT_COOKIE_NAME,
  INTENT_TTL_SECONDS,
  intentCookieAttrs,
  readCookieFromHeader,
  signIntent,
  validReturnTo,
  type AuthIntentPayload,
} from '@/lib/auth/intent'
import { authTelemetry } from '@/lib/auth/telemetry'

export const ACCOUNT_PORTAL_ORIGIN = 'https://accounts.beezy.fyi'

export function buildAccountPortalUrl(mode: 'signin' | 'signup', origin: string): string {
  const path = mode === 'signup' ? '/sign-up' : '/sign-in'
  const handoffUrl = new URL('/auth/handoff', origin).toString()
  return `${ACCOUNT_PORTAL_ORIGIN}${path}?redirect_url=${encodeURIComponent(handoffUrl)}`
}

export async function entryResponse(
  req: NextRequest,
  opts: { mode: 'signin' | 'signup'; siteDefaultReturnTo: string },
): Promise<NextResponse> {
  const start = Date.now()
  const origin = req.nextUrl.origin

  if (AUTH_DISABLED) {
    return NextResponse.redirect(new URL('/', origin), 302)
  }

  const sp = req.nextUrl.searchParams
  const isContest = sp.get('intent') === 'contest'
  const invite = (sp.get('invite') ?? '').trim()
  const state = (sp.get('state') ?? '').trim()

  let payload: AuthIntentPayload
  if (isContest) {
    // A contest crossing without a nonce state is never started; send the
    // player back to the contest app stepper so it can generate one.
    if (!state) {
      const appRoot = contestAppUrl() || 'https://contest.beezy.fyi'
      const dest = new URL('/', appRoot)
      if (invite) dest.searchParams.set('code', invite)
      return NextResponse.redirect(dest, 302)
    }
    const mode: 'signin' | 'signup' = sp.get('mode') === 'signup' ? 'signup' : 'signin'
    payload = {
      target: 'contest',
      mode,
      state,
      ...(invite ? { invite } : {}),
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) + INTENT_TTL_SECONDS,
    }
  } else {
    const rawReturnTo = sp.get('return_to') ?? sp.get('redirect_url')
    const returnTo = validReturnTo(rawReturnTo) ?? opts.siteDefaultReturnTo
    payload = {
      target: 'site',
      mode: opts.mode,
      returnTo,
      triedAuth: false,
      exp: Math.floor(Date.now() / 1000) + INTENT_TTL_SECONDS,
    }
  }

  const signed = signIntent(payload)
  if (!signed) {
    return NextResponse.redirect(new URL('/', origin), 302)
  }

  const { userId } = await auth()
  const clientUat =
    req.cookies?.get('__client_uat')?.value ??
    readCookieFromHeader(req.headers.get('cookie'), '__client_uat')
  const clientUatPresent = Boolean(clientUat && clientUat !== '0')

  if (userId && payload.target === 'contest') {
    const result = await finishContestCrossing(userId, payload)
    if (result.ok) {
      const res = NextResponse.redirect(result.callbackUrl, 302)
      res.cookies.set(INTENT_COOKIE_NAME, '', { ...intentCookieAttrs, maxAge: 0 })
      authTelemetry({
        route: req.nextUrl.pathname,
        server_user_present: true,
        client_uat_present: clientUatPresent,
        mint_path: 'server',
        elapsed_ms: Date.now() - start,
      })
      return res
    }
  }

  if (userId && payload.target === 'site') {
    const res = NextResponse.redirect(
      new URL(payload.returnTo ?? opts.siteDefaultReturnTo, origin),
      302,
    )
    authTelemetry({
      route: req.nextUrl.pathname,
      server_user_present: true,
      client_uat_present: clientUatPresent,
      elapsed_ms: Date.now() - start,
    })
    return res
  }

  let destination: URL
  if (userId || clientUatPresent) {
    destination = new URL('/auth/handoff', origin)
  } else if (payload.target === 'site') {
    // OPS-204: a fully signed-out site user signs in on beezy.fyi itself via
    // the embedded Clerk component on /sign-in and /sign-up, carrying the
    // validated returnTo so the destination survives without the portal.
    // The Account Portal round trip below is reserved for contest intent,
    // whose cold return must land on /auth/handoff with the intent cookie set.
    const path = payload.mode === 'signup' ? '/sign-up' : '/sign-in'
    destination = new URL(path, origin)
    destination.searchParams.set('return_to', payload.returnTo ?? opts.siteDefaultReturnTo)
  } else {
    destination = new URL(buildAccountPortalUrl(payload.mode, origin))
  }

  const res = NextResponse.redirect(destination, 302)
  res.cookies.set(INTENT_COOKIE_NAME, signed, intentCookieAttrs)

  authTelemetry({
    route: req.nextUrl.pathname,
    server_user_present: Boolean(userId),
    client_uat_present: clientUatPresent,
    elapsed_ms: Date.now() - start,
  })

  return res
}
