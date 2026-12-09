/**
 * Contest auth start for the OIDC crossing (OPS-151): generates state + PKCE verifier, stores them with any invite
 * code in one short-lived HttpOnly cookie, and redirects to Clerk's authorize endpoint. Clerk authenticates on its own
 * pages; /auth/callback completes the crossing. No beezy.fyi hop, no ClerkJS.
 */
import { NextResponse } from 'next/server'
import {
  OAUTH_FLOW_COOKIE,
  buildAuthorizeUrl,
  encodeFlowCookie,
  oauthClientId,
  pkceChallengeS256,
  randomBase64Url,
} from '@/lib/contest/oidc'

export const dynamic = 'force-dynamic'

const FLOW_COOKIE_OPTS = { httpOnly: true, secure: true, sameSite: 'lax' as const, path: '/', maxAge: 900 }

export async function GET(req: Request) {
  const url = new URL(req.url)
  const invite = (url.searchParams.get('invite') ?? '').trim()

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
  res.cookies.set(OAUTH_FLOW_COOKIE, encodeFlowCookie({ state, verifier, invite }), FLOW_COOKIE_OPTS)
  return res
}
