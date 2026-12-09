/**
 * Who is signed in on contest.beezy.fyi: the holder of the bridge session cookie. The session is issued by the contest
 * backend when this app exchanges a one-time bridge code in app/auth/callback, which it mints after verifying the
 * Clerk-issued id_token from the OIDC crossing, and it is validated against that backend on every read: 60-day sliding
 * expiry, revocable, the raw token never stored server-side (only its hash is). Clerk does not run on this domain at all.
 */
import { cookies } from 'next/headers'
import { AUTH_DISABLED } from './auth-mode'
import { isContestRole, type ContestRole } from './contest/access'
import { validateBridgeSession } from './contest/backend'

export const SESSION_COOKIE = 'beezy_contest_session'
export const SESSION_MAX_AGE = 60 * 24 * 3600

export interface BridgeSession { userId: string; suggestedName: string; emailVerified: boolean; roles: Record<string, ContestRole> }

/** The raw session token from the cookie, or null. Server-side only. */
export async function getSessionToken(): Promise<string | null> {
  const v = (await cookies()).get(SESSION_COOKIE)?.value ?? ''
  return v.trim() ? v : null
}

/** The validated bridge session, or null for an anonymous visitor. Never throws. */
export async function getBridgeSession(): Promise<BridgeSession | null> {
  if (AUTH_DISABLED) return null
  const token = await getSessionToken()
  if (!token) return null
  try {
    const r = await validateBridgeSession(token)
    if (r.status !== 200 || !r.body?.userId) return null
    const roles = Object.fromEntries(Object.entries(r.body.roles ?? {}).filter(([, v]) => isContestRole(v))) as Record<string, ContestRole>
    return { userId: r.body.userId, suggestedName: r.body.suggestedName ?? '', emailVerified: !!r.body.emailVerified, roles }
  } catch {
    return null
  }
}
