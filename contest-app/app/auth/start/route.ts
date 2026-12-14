/**
 * Contest auth start for the OIDC crossing (OPS-151): generates state + PKCE verifier, stores them with any invite
 * code in one HttpOnly cookie (one hour since OPS-206; it was fifteen minutes, which real phone sign-ins overran),
 * and redirects to Clerk's authorize endpoint. Clerk authenticates on its own pages; /auth/callback completes the
 * crossing. No beezy.fyi hop, no ClerkJS.
 */
import { NextResponse } from 'next/server'
import {
  BRIDGE_INVITE_COOKIE,
  BRIDGE_NONCE_COOKIE,
  FLOW_COOKIE_TTL_SECONDS,
  OAUTH_FLOW_COOKIE,
  buildAuthorizeUrl,
  encodeFlowCookie,
  oauthClientId,
  pkceChallengeS256,
  randomBase64Url,
} from '@/lib/contest/oidc'

export const dynamic = 'force-dynamic'

const FLOW_COOKIE_OPTS = {
  httpOnly: true,
  secure: true,
  sameSite: 'lax' as const,
  path: '/',
  maxAge: FLOW_COOKIE_TTL_SECONDS,
}
const CLEAR_COOKIE_OPTS = { httpOnly: true, secure: true, sameSite: 'lax' as const, path: '/', maxAge: 0 }

export async function GET(req: Request) {
  const url = new URL(req.url)
  const invite = (url.searchParams.get('invite') ?? '').trim()
  // Set only by the stranded-crossing trigger (lib/contest/stranded.ts) when it restarts a sign-in whose
  // browser authenticated at Clerk but never reached /auth/callback. The new flow cookie is marked so that
  // flow can never trigger a second automatic restart.
  const autoRetry = (url.searchParams.get('stranded') ?? '').trim() === '1'

  const host = req.headers.get('host')
  const origin = host ? 'https://' + host : url.origin

  const retryDest = invite ? `/?auth_error=retry&code=${encodeURIComponent(invite)}` : '/?auth_error=retry'
  const clientId = oauthClientId()
  if (!clientId) {
    return NextResponse.redirect(new URL(retryDest, origin), 302)
  }

  const state = randomBase64Url(16)
  const verifier = randomBase64Url(32)
  const challenge = pkceChallengeS256(verifier)
  const redirectUri = `${origin}/auth/callback`

  const res = NextResponse.redirect(buildAuthorizeUrl({ clientId, redirectUri, state, challenge }), 302)
  res.cookies.set(
    OAUTH_FLOW_COOKIE,
    encodeFlowCookie({
      state,
      verifier,
      invite,
      iat: Math.floor(Date.now() / 1000),
      ...(autoRetry ? { autoRetry: true } : {}),
    }),
    FLOW_COOKIE_OPTS,
  )
  // OPS-206: a fresh start supersedes any recovery marker an abandoned recovery left behind, and the invite also
  // rides in its own cookie so the callback can still recover it (and carry it through a recovery crossing) on a
  // return where the flow cookie itself was dropped.
  res.cookies.set(BRIDGE_NONCE_COOKIE, '', CLEAR_COOKIE_OPTS)
  if (invite) {
    res.cookies.set(BRIDGE_INVITE_COOKIE, invite, FLOW_COOKIE_OPTS)
  } else {
    res.cookies.set(BRIDGE_INVITE_COOKIE, '', CLEAR_COOKIE_OPTS)
  }
  return res
}
