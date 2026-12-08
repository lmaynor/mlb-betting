/**
 * Who is calling the contest. Identity comes from the bridge session issued by the contest backend; the user id it carries is
 * the Clerk user id beezy.fyi verified at mint time. While the site runs with AUTH_DISABLED (local review only, ignored on a
 * Vercel production deployment) a local developer may name a stand-in with CONTEST_DEV_USER so the page can be driven against a
 * real backend without a session. Returns null for an anonymous visitor.
 */
import { getBridgeSession } from '@/lib/auth'
import { AUTH_DISABLED } from '@/lib/auth-mode'

export interface ContestUser { id: string; suggestedName: string; /** The account's primary email is verified (Clerk). Joining requires it, so one inbox is one person's account. */ emailVerified: boolean }

/** Is the signed-in user an organiser of contest `slug`? (Bridge session roles; while AUTH_DISABLED, CONTEST_DEV_ADMIN=1 stands in.) */
export async function isContestAdmin(slug: string): Promise<boolean> {
  if (AUTH_DISABLED) return process.env.CONTEST_DEV_ADMIN === '1' && !!(process.env.CONTEST_DEV_USER ?? '').trim()
  const s = await getBridgeSession()
  return !!s && s.roles[slug] === 'admin'
}

export async function contestUser(): Promise<ContestUser | null> {
  if (AUTH_DISABLED) {
    const dev = (process.env.CONTEST_DEV_USER ?? '').trim()
    return dev ? { id: dev, suggestedName: dev, emailVerified: true } : null
  }
  const s = await getBridgeSession()
  if (!s) return null
  return { id: s.userId, suggestedName: s.suggestedName, emailVerified: s.emailVerified }
}
