/**
 * Canonical post-auth handoff router.
 *
 * Every Account Portal sign-in/sign-up and every /auth/entry fast path lands here.
 * If the server already sees a Clerk user, it finishes the crossing (or site return)
 * immediately; otherwise it sends the browser to /auth/recover where ClerkJS can
 * refresh a stale __session cookie via Bearer JWT.
 */
import crypto from 'node:crypto'
import { NextRequest, NextResponse } from 'next/server'
import { auth, currentUser } from '@clerk/nextjs/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { contestRoles } from '@/lib/contest/access'
import { mintBridgeCode } from '@/lib/contest/backend'
import { contestAppUrl } from '@/lib/contest/flag'
import {
  INTENT_COOKIE_NAME,
  intentCookieAttrs,
  readCookieFromHeader,
  readVerifiedIntent,
  validReturnTo,
} from '@/lib/auth/intent'
import { authTelemetry } from '@/lib/auth/telemetry'

export const dynamic = 'force-dynamic'

function clearIntentCookie(res: NextResponse): void {
  res.cookies.set(INTENT_COOKIE_NAME, '', { ...intentCookieAttrs, maxAge: 0 })
}

export async function GET(req: NextRequest) {
  const start = Date.now()
  const origin = req.nextUrl.origin

  if (AUTH_DISABLED) {
    return NextResponse.redirect(new URL('/', origin), 302)
  }

  const intent = readVerifiedIntent(req)
  const { userId } = await auth()
  const clientUat =
    req.cookies?.get('__client_uat')?.value ??
    readCookieFromHeader(req.headers.get('cookie'), '__client_uat')
  const clientUatPresent = Boolean(clientUat && clientUat !== '0')

  if (userId && intent?.target === 'contest') {
    const u = await currentUser()
    const profile = {
      suggestedName: (u?.username || u?.firstName || '').slice(0, 20),
      emailVerified: u?.primaryEmailAddress?.verification?.status === 'verified',
      roles: contestRoles(u?.privateMetadata),
    }
    const nonceHash = intent.state
      ? crypto.createHash('sha256').update(intent.state).digest('hex')
      : undefined
    const r = await mintBridgeCode(userId, profile, nonceHash)
    const code = (r.body as { code?: unknown })?.code
    if (r.status !== 200 || typeof code !== 'string' || !code) {
      return new NextResponse(
        'The contest sign-in could not be started. Go back and try again in a minute.',
        { status: 502 },
      )
    }

    const appUrl = contestAppUrl() || 'https://contest.beezy.fyi'
    const cb = new URL('/auth/callback', appUrl)
    cb.searchParams.set('handoff', code)

    const res = NextResponse.redirect(cb, 302)
    clearIntentCookie(res)
    authTelemetry({
      route: req.nextUrl.pathname,
      server_user_present: true,
      client_uat_present: clientUatPresent,
      mint_path: 'server',
      elapsed_ms: Date.now() - start,
    })
    return res
  }

  if (userId) {
    const dest = validReturnTo(intent?.returnTo) ?? '/'
    const res = NextResponse.redirect(new URL(dest, origin), 302)
    clearIntentCookie(res)
    authTelemetry({
      route: req.nextUrl.pathname,
      server_user_present: true,
      client_uat_present: clientUatPresent,
      mint_path: 'server',
      elapsed_ms: Date.now() - start,
    })
    return res
  }

  authTelemetry({
    route: req.nextUrl.pathname,
    server_user_present: false,
    client_uat_present: clientUatPresent,
    elapsed_ms: Date.now() - start,
  })
  return NextResponse.redirect(new URL('/auth/recover', origin), 302)
}
