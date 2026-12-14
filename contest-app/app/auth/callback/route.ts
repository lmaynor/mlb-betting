/**
 * The contest side of the sign-in crossing. Clerk returns the browser here with a one-time authorization code and
 * the OIDC flow (OPS-151) completes: state proof, code exchange, id_token verification, bridge mint, session
 * cookie. When that flow cannot complete, OPS-206 hands the player to the beezy.fyi recovery crossing instead of
 * the dead-end retry surface, and the recovery return (?handoff=, a bridge code beezy.fyi minted against the
 * player's live Clerk session, bound to the nonce cookie set when recovery started) completes here too. All
 * decision logic lives in lib/contest/callback.ts; this route only wires the real Clerk/backend calls, reads and
 * sets the cookies, and redirects.
 *
 * Failure telemetry is always on (OPS-206): every arrival logs its outcome and, on failure, which check failed.
 * Codes, states, tokens, and cookie values are never logged.
 */
import { clerkClient } from '@clerk/nextjs/server'
import { cookies } from 'next/headers'
import { NextResponse } from 'next/server'
import { SESSION_COOKIE, SESSION_MAX_AGE } from '@/lib/auth'
import { MAIN_ORIGIN } from '@/lib/clerk-config'
import { exchangeBridgeCode, mintBridgeCode } from '@/lib/contest/backend'
import { runCallback, type CallbackDeps } from '@/lib/contest/callback'
import {
  BRIDGE_INVITE_COOKIE,
  BRIDGE_NONCE_COOKIE,
  FLOW_COOKIE_TTL_SECONDS,
  OAUTH_FLOW_COOKIE,
  exchangeAuthorizationCodeDetailed,
  oauthClientId,
  randomBase64Url,
  verifyIdToken,
} from '@/lib/contest/oidc'
import { lookupContestRoles } from '@/lib/contest/roles'

export const dynamic = 'force-dynamic'

const CLEAR_COOKIE_OPTS = { httpOnly: true, secure: true, sameSite: 'lax' as const, path: '/', maxAge: 0 }
const RECOVERY_COOKIE_OPTS = {
  httpOnly: true,
  secure: true,
  sameSite: 'lax' as const,
  path: '/',
  maxAge: FLOW_COOKIE_TTL_SECONDS,
}

const deps: CallbackDeps = {
  exchangeCode: ({ code, verifier, redirectUri }) =>
    exchangeAuthorizationCodeDetailed({ code, verifier, redirectUri }),
  verifyIdToken: (idToken, clientId) => verifyIdToken(idToken, clientId),
  lookupRoles: async userId => {
    const lookup = await lookupContestRoles(() => clerkClient(), userId)
    return { ok: lookup.ok, roles: lookup.roles }
  },
  mintBridgeCode: async (userId, profile) => {
    const mint = await mintBridgeCode(userId, profile).catch(() => null)
    const code =
      mint && mint.status === 200 && typeof mint.body?.code === 'string' && mint.body.code ? mint.body.code : null
    return { status: mint?.status ?? 0, code }
  },
  exchangeBridgeCode: async (code, nonce) => {
    const r = await exchangeBridgeCode(code, nonce).catch(() => null)
    const token = r && r.status === 200 && typeof r.body?.token === 'string' && r.body.token ? r.body.token : null
    return { status: r?.status ?? 0, token }
  },
  oauthClientId,
  mainOrigin: MAIN_ORIGIN,
  nowMs: () => Date.now(),
  newNonce: () => randomBase64Url(32),
  log: event => console.info('[auth-telemetry]', JSON.stringify(event)),
}

export async function GET(req: Request) {
  const url = new URL(req.url)
  const host = req.headers.get('host')
  const origin = host ? 'https://' + host : url.origin

  const jar = await cookies()
  const outcome = await runCallback(
    {
      code: (url.searchParams.get('code') ?? '').trim(),
      stateParam: (url.searchParams.get('state') ?? '').trim(),
      hasError: url.searchParams.has('error'),
      handoff: (url.searchParams.get('handoff') ?? '').trim(),
      flowCookieRaw: jar.get(OAUTH_FLOW_COOKIE)?.value ?? '',
      bridgeNonce: (jar.get(BRIDGE_NONCE_COOKIE)?.value ?? '').trim(),
      bridgeInvite: (jar.get(BRIDGE_INVITE_COOKIE)?.value ?? '').trim(),
      origin,
    },
    deps,
  )

  if (outcome.kind === 'recovery') {
    const res = NextResponse.redirect(outcome.url, 302)
    res.headers.set('Referrer-Policy', 'no-referrer')
    res.cookies.set(OAUTH_FLOW_COOKIE, '', CLEAR_COOKIE_OPTS)
    res.cookies.set(BRIDGE_NONCE_COOKIE, outcome.nonce, RECOVERY_COOKIE_OPTS)
    if (outcome.invite) res.cookies.set(BRIDGE_INVITE_COOKIE, outcome.invite, RECOVERY_COOKIE_OPTS)
    return res
  }

  const res = NextResponse.redirect(new URL(outcome.dest, origin), 302)
  res.headers.set('Referrer-Policy', 'no-referrer')
  res.cookies.set(OAUTH_FLOW_COOKIE, '', CLEAR_COOKIE_OPTS)
  res.cookies.set(BRIDGE_NONCE_COOKIE, '', CLEAR_COOKIE_OPTS)
  res.cookies.set(BRIDGE_INVITE_COOKIE, '', CLEAR_COOKIE_OPTS)
  if (outcome.kind === 'session') {
    res.cookies.set(SESSION_COOKIE, outcome.token, {
      httpOnly: true,
      secure: true,
      sameSite: 'lax',
      path: '/',
      maxAge: SESSION_MAX_AGE,
    })
  }
  return res
}
