/**
 * Canonical post-auth handoff router.
 *
 * Every Account Portal sign-in/sign-up and every /auth/entry fast path lands here.
 * If the server already sees a Clerk user, it finishes the crossing (or site return)
 * immediately; otherwise it serves the self-contained ClerkJS handoff shell
 * directly (or falls back to /auth/recover if the publishable key is unset).
 */
import { NextRequest, NextResponse } from 'next/server'
import { auth } from '@clerk/nextjs/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { finishContestCrossing } from '@/lib/auth/finish'
import {
  INTENT_COOKIE_NAME,
  intentCookieAttrs,
  readCookieFromHeader,
  readVerifiedIntent,
  validReturnTo,
} from '@/lib/auth/intent'
import { handoffShellHtml } from '@/lib/auth/shell'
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
    const result = await finishContestCrossing(userId, intent)
    if (!result.ok) {
      return new NextResponse(
        'The contest sign-in could not be started. Go back and try again in a minute.',
        { status: 502 },
      )
    }

    const res = NextResponse.redirect(result.callbackUrl, 302)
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
  const publishableKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY?.trim()
  if (publishableKey) {
    return new NextResponse(handoffShellHtml(publishableKey, intent?.triedAuth ?? false), {
      status: 200,
      headers: {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'private, no-store',
      },
    })
  }
  return NextResponse.redirect(new URL('/auth/recover', origin), 302)
}
