/**
 * The contest side of the sign-in bridge. beezy.fyi redirects here with a one-time handoff token after verifying the
 * player's Clerk session; this handler proves the browser nonce cookie at exchange, sets the bridge session cookie,
 * and lands the player back on the board (or on Step 3 of their invite flow).
 *
 * TEMPORARY telemetry: remove the AUTH_TELEMETRY log block after the Dec 10 phone verification matrix.
 */
import { cookies } from 'next/headers'
import { NextResponse } from 'next/server'
import { SESSION_COOKIE, SESSION_MAX_AGE } from '@/lib/auth'
import { exchangeBridgeCode } from '@/lib/contest/backend'

export const dynamic = 'force-dynamic'

const CLEAR_BRIDGE_COOKIE = { httpOnly: true, secure: true, sameSite: 'lax' as const, path: '/', maxAge: 0 }

export async function GET(req: Request) {
  const startedAt = Date.now()
  const url = new URL(req.url)
  const handoff = (url.searchParams.get('handoff') ?? '').trim()

  const jar = await cookies()
  const nonce = (jar.get('beezy_bridge_nonce')?.value ?? '').trim()
  const invite = (jar.get('beezy_bridge_invite')?.value ?? '').trim()

  let exchangeStatus: number | null = null
  let token: string | null = null

  if (handoff && nonce) {
    const r = await exchangeBridgeCode(handoff, nonce).catch(() => null)
    exchangeStatus = r?.status ?? null
    const raw = r && r.status === 200 ? (r.body as { token?: unknown })?.token : null
    if (typeof raw === 'string' && raw) token = raw
  }

  if (process.env.AUTH_TELEMETRY === '1') {
    console.info('[auth-telemetry]', JSON.stringify({
      route: '/auth/callback',
      handoff_present: Boolean(handoff),
      nonce_present: Boolean(nonce),
      exchange_status: exchangeStatus,
      elapsed_ms: Date.now() - startedAt,
    }))
  }

  const dest = token
    ? (invite ? `/?code=${encodeURIComponent(invite)}&step=3` : '/')
    : (invite ? `/?auth_error=retry&code=${encodeURIComponent(invite)}` : '/?auth_error=retry')

  const res = NextResponse.redirect(new URL(dest, url.origin), 302)
  res.headers.set('Referrer-Policy', 'no-referrer')
  res.cookies.set('beezy_bridge_nonce', '', CLEAR_BRIDGE_COOKIE)
  res.cookies.set('beezy_bridge_invite', '', CLEAR_BRIDGE_COOKIE)
  if (token) {
    res.cookies.set(SESSION_COOKIE, token, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: SESSION_MAX_AGE })
  }
  return res
}
