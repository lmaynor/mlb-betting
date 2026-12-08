/** Sign out of the contest app: revoke the bridge session at the backend and clear the cookie. */
import { NextResponse } from 'next/server'
import { getSessionToken, SESSION_COOKIE } from '@/lib/auth'
import { revokeBridgeSession } from '@/lib/contest/backend'

export const dynamic = 'force-dynamic'

export async function POST() {
  const token = await getSessionToken().catch(() => null)
  if (token) await revokeBridgeSession(token).catch(() => null)
  const res = NextResponse.json({ ok: true })
  res.cookies.set(SESSION_COOKIE, '', { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: 0 })
  return res
}
