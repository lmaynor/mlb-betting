/**
 * The contest side of the sign-in bridge. beezy.fyi redirects here with a one-time code after verifying the player's Clerk
 * session; this handler exchanges the code with the contest backend (server-side, site API key), sets the bridge session
 * cookie, and lands the player on the board. A bad or expired code simply lands signed out, where Sign In starts over.
 */
import { NextResponse } from 'next/server'
import { SESSION_COOKIE, SESSION_MAX_AGE } from '@/lib/auth'
import { exchangeBridgeCode } from '@/lib/contest/backend'

export const dynamic = 'force-dynamic'

export async function GET(req: Request) {
  const url = new URL(req.url)
  const code = (url.searchParams.get('code') ?? '').trim()
  const invite = (url.searchParams.get('invite') ?? '').trim()
  const home = new URL(invite ? `/?code=${encodeURIComponent(invite)}` : '/', url.origin)
  if (!code) return NextResponse.redirect(home)
  const r = await exchangeBridgeCode(code).catch(() => null)
  const token = r && r.status === 200 ? (r.body as { token?: unknown })?.token : null
  if (typeof token !== 'string' || !token) return NextResponse.redirect(home)
  const res = NextResponse.redirect(home)
  res.cookies.set(SESSION_COOKIE, token, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: SESSION_MAX_AGE })
  return res
}
