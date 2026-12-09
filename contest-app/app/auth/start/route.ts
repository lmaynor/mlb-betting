/**
 * Contest auth start: generates a 128-bit browser nonce, stores it (and any invite code) in short-lived HttpOnly
 * cookies, and hands off to beezy.fyi/auth/entry so the callback can prove the same browser completed the round-trip.
 */
import { NextResponse } from 'next/server'
import { MAIN_ORIGIN } from '@/lib/clerk-config'

export const dynamic = 'force-dynamic'

const BRIDGE_COOKIE_OPTS = { httpOnly: true, secure: true, sameSite: 'lax' as const, path: '/', maxAge: 900 }

export async function GET(req: Request) {
  const url = new URL(req.url)
  const mode = url.searchParams.get('mode') === 'signup' ? 'signup' : 'signin'
  const invite = (url.searchParams.get('invite') ?? '').trim()

  const bytes = new Uint8Array(16)
  crypto.getRandomValues(bytes)
  const nonce = Buffer.from(bytes).toString('base64url').replace(/=+$/, '')

  const target = new URL('/auth/entry', MAIN_ORIGIN)
  target.searchParams.set('intent', 'contest')
  target.searchParams.set('mode', mode)
  target.searchParams.set('state', nonce)
  if (invite) target.searchParams.set('invite', invite)

  const res = NextResponse.redirect(target, 302)
  res.cookies.set('beezy_bridge_nonce', nonce, BRIDGE_COOKIE_OPTS)
  if (invite) res.cookies.set('beezy_bridge_invite', invite, BRIDGE_COOKIE_OPTS)
  return res
}
