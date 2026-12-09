/**
 * Bearer-JWT and session-cookie recovery mint endpoint.
 *
 * Called by /auth/recover's HandoffShell:
 * - Signed-in client sends Authorization: Bearer <jwt> (from getToken({ skipCache: true })),
 *   which is verified directly via Clerk's verifyToken() so stale __session cookies never block crossing.
 * - Signed-out client calls with no Authorization header to either bounce once to Account Portal
 *   (setting triedAuth: true) or halt if triedAuth is already true.
 */
import crypto from 'node:crypto'
import { NextRequest, NextResponse } from 'next/server'
import { auth, clerkClient, verifyToken } from '@clerk/nextjs/server'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { contestRoles } from '@/lib/contest/access'
import { mintBridgeCode } from '@/lib/contest/backend'
import { contestAppUrl, contestEnabled } from '@/lib/contest/flag'
import {
  INTENT_COOKIE_NAME,
  INTENT_TTL_SECONDS,
  intentCookieAttrs,
  readVerifiedIntent,
  signIntent,
  validReturnTo,
  type AuthIntentPayload,
} from '@/lib/auth/intent'
import { buildAccountPortalUrl } from '@/lib/auth/entry'
import { authTelemetry } from '@/lib/auth/telemetry'

export const dynamic = 'force-dynamic'

function clearIntentCookie(res: NextResponse): void {
  res.cookies.set(INTENT_COOKIE_NAME, '', { ...intentCookieAttrs, maxAge: 0 })
}

export async function POST(req: NextRequest) {
  const start = Date.now()

  if (AUTH_DISABLED) {
    return NextResponse.json({ redirectUrl: '/' })
  }

  if (!contestEnabled()) {
    return new NextResponse('not found', { status: 404 })
  }

  const intent = readVerifiedIntent(req)
  const appUrl = contestAppUrl() || 'https://contest.beezy.fyi'

  const authHeader = req.headers.get('authorization') ?? ''
  const bearerMatch = /^Bearer\s+(.+)$/i.exec(authHeader.trim())

  let userId: string | null = null
  let mintPath: 'client_refresh' | 'server' = 'server'

  if (bearerMatch) {
    const token = bearerMatch[1].trim()
    try {
      const claims = await verifyToken(token, {})
      if (!claims?.sub) {
        return NextResponse.json({ error: 'invalid_token' }, { status: 401 })
      }
      userId = claims.sub
      mintPath = 'client_refresh'
    } catch {
      return NextResponse.json({ error: 'invalid_token' }, { status: 401 })
    }
  } else {
    const session = await auth()
    userId = session.userId ?? null
    mintPath = 'server'
  }

  if (userId) {
    if (intent?.target === 'contest') {
      const client = await clerkClient()
      const u = await client.users.getUser(userId)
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
        return NextResponse.json(
          {
            error: 'The contest sign-in could not be started. Go back and try again in a minute.',
            contestUrl: appUrl,
          },
          { status: 502 },
        )
      }

      const cb = new URL('/auth/callback', appUrl)
      cb.searchParams.set('handoff', code)
      const res = NextResponse.json({ redirectUrl: cb.toString() })
      clearIntentCookie(res)
      authTelemetry({
        route: req.nextUrl.pathname,
        server_user_present: true,
        mint_path: mintPath,
        elapsed_ms: Date.now() - start,
      })
      return res
    }

    const dest = validReturnTo(intent?.returnTo) ?? '/'
    const res = NextResponse.json({ redirectUrl: dest })
    clearIntentCookie(res)
    authTelemetry({
      route: req.nextUrl.pathname,
      server_user_present: true,
      mint_path: mintPath,
      elapsed_ms: Date.now() - start,
    })
    return res
  }

  // Signed-out advance call: bounce at most once to Account Portal, then halt.
  if (!intent || intent.triedAuth === false) {
    const mode = intent?.mode ?? 'signin'
    const portalUrl = buildAccountPortalUrl(mode, req.nextUrl.origin)
    const res = NextResponse.json({ action: 'bounce', portalUrl })

    const updatedPayload: AuthIntentPayload = {
      target: intent?.target ?? 'site',
      mode,
      ...(intent?.state ? { state: intent.state } : {}),
      ...(intent?.invite ? { invite: intent.invite } : {}),
      ...(intent?.returnTo ? { returnTo: intent.returnTo } : {}),
      triedAuth: true,
      exp: Math.floor(Date.now() / 1000) + INTENT_TTL_SECONDS,
    }
    const signed = signIntent(updatedPayload)
    if (signed) {
      res.cookies.set(INTENT_COOKIE_NAME, signed, intentCookieAttrs)
    }

    authTelemetry({
      route: req.nextUrl.pathname,
      server_user_present: false,
      mint_path: mintPath,
      elapsed_ms: Date.now() - start,
    })
    return res
  }

  authTelemetry({
    route: req.nextUrl.pathname,
    server_user_present: false,
    mint_path: mintPath,
    elapsed_ms: Date.now() - start,
  })
  return NextResponse.json({
    action: 'halt',
    ...(intent.target === 'contest' ? { contestUrl: appUrl } : {}),
  })
}
