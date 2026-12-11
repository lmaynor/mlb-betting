/**
 * The contest side of the OIDC crossing. Clerk redirects here with a one-time authorization code; this handler proves
 * the state cookie, exchanges the code server-to-server, verifies the id_token, mints and exchanges a backend bridge
 * code, sets the bridge session cookie, and lands the player back on the board (or on Step 3 of their invite flow). A
 * failed step lands on the plain retry surface; never a blank page, never a waiting page.
 *
 * TEMPORARY telemetry: stays until the phone verification matrix for the OIDC crossing completes.
 */
import { clerkClient } from '@clerk/nextjs/server'
import { cookies } from 'next/headers'
import { NextResponse } from 'next/server'
import { SESSION_COOKIE, SESSION_MAX_AGE } from '@/lib/auth'
import { exchangeBridgeCode, mintBridgeCode } from '@/lib/contest/backend'
import {
  OAUTH_FLOW_COOKIE,
  decodeFlowCookie,
  exchangeAuthorizationCode,
  oauthClientId,
  verifyIdToken,
} from '@/lib/contest/oidc'
import { lookupContestRoles } from '@/lib/contest/roles'

export const dynamic = 'force-dynamic'

const CLEAR_COOKIE_OPTS = { httpOnly: true, secure: true, sameSite: 'lax' as const, path: '/', maxAge: 0 }

export async function GET(req: Request) {
  const startedAt = Date.now()
  const url = new URL(req.url)
  const host = req.headers.get('host')
  const origin = host ? 'https://' + host : url.origin

  const code = (url.searchParams.get('code') ?? '').trim()
  const stateParam = (url.searchParams.get('state') ?? '').trim()
  const hasError = url.searchParams.has('error')

  const jar = await cookies()
  const flow = decodeFlowCookie(jar.get(OAUTH_FLOW_COOKIE)?.value ?? '')
  const invite = flow?.invite ?? ''

  let stateOk = false
  let clerkExchangeOk = false
  let idTokenOk = false
  let rolesOk: boolean | null = null
  let bridgeExchangeStatus: number | null = null
  let token: string | null = null

  if (!hasError && code && flow && stateParam && stateParam === flow.state) {
    stateOk = true
    const idToken = await exchangeAuthorizationCode({
      code,
      verifier: flow.verifier,
      redirectUri: `${origin}/auth/callback`,
    }).catch(() => null)
    clerkExchangeOk = Boolean(idToken)
    const identity = idToken ? await verifyIdToken(idToken, oauthClientId()).catch(() => null) : null
    idTokenOk = Boolean(identity)

    if (identity) {
      const lookup = await lookupContestRoles(() => clerkClient(), identity.userId)
      rolesOk = lookup.ok
      const mint = await mintBridgeCode(identity.userId, {
        suggestedName: identity.suggestedName,
        emailVerified: identity.emailVerified,
        roles: lookup.roles,
      }).catch(() => null)
      const bridgeCode =
        mint && mint.status === 200 && typeof mint.body?.code === 'string' && mint.body.code
          ? mint.body.code
          : null

      if (bridgeCode) {
        const r = await exchangeBridgeCode(bridgeCode).catch(() => null)
        bridgeExchangeStatus = r?.status ?? null
        token = r && r.status === 200 && typeof r.body?.token === 'string' && r.body.token ? r.body.token : null
      }
    }
  }

  if (process.env.AUTH_TELEMETRY === '1') {
    console.info('[auth-telemetry]', JSON.stringify({
      route: '/auth/callback',
      flow: 'oidc',
      code_present: Boolean(code),
      state_ok: stateOk,
      clerk_exchange_ok: clerkExchangeOk,
      id_token_ok: idTokenOk,
      roles_ok: rolesOk,
      bridge_exchange_status: bridgeExchangeStatus,
      elapsed_ms: Date.now() - startedAt,
    }))
  }

  const dest = token
    ? (invite ? `/?code=${encodeURIComponent(invite)}&step=3` : '/')
    : (invite ? `/?auth_error=retry&code=${encodeURIComponent(invite)}` : '/?auth_error=retry')

  const res = NextResponse.redirect(new URL(dest, origin), 302)
  res.headers.set('Referrer-Policy', 'no-referrer')
  res.cookies.set(OAUTH_FLOW_COOKIE, '', CLEAR_COOKIE_OPTS)
  res.cookies.set('beezy_bridge_nonce', '', CLEAR_COOKIE_OPTS)
  res.cookies.set('beezy_bridge_invite', '', CLEAR_COOKIE_OPTS)
  if (token) {
    res.cookies.set(SESSION_COOKIE, token, {
      httpOnly: true,
      secure: true,
      sameSite: 'lax',
      path: '/',
      maxAge: SESSION_MAX_AGE,
    })
  }
  return res
}
