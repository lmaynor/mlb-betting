/**
 * Shared contest crossing completion helper for /auth/entry and /auth/handoff.
 *
 * Reads the signed-in Clerk user's profile and roles, hashes the contest nonce
 * state with SHA-256, and mints a single-use bridge code for contest.beezy.fyi.
 */
import crypto from 'node:crypto'
import { currentUser } from '@clerk/nextjs/server'
import { contestRoles } from '@/lib/contest/access'
import { mintBridgeCode } from '@/lib/contest/backend'
import { contestAppUrl } from '@/lib/contest/flag'
import type { AuthIntentPayload } from '@/lib/auth/intent'

export async function finishContestCrossing(
  userId: string,
  intent: AuthIntentPayload,
): Promise<{ ok: true; callbackUrl: string } | { ok: false }> {
  const u = await currentUser()
  const profile = {
    suggestedName: (u?.username || u?.firstName || '').slice(0, 20),
    emailVerified: u?.primaryEmailAddress?.verification?.status === 'verified',
    roles: contestRoles(u?.privateMetadata),
  }
  const nonceHash = intent.state
    ? crypto.createHash('sha256').update(intent.state).digest('hex')
    : undefined
  const r = await mintBridgeCode(userId, profile, nonceHash)
  const code = (r.body as { code?: unknown })?.code
  if (r.status !== 200 || typeof code !== 'string' || !code) {
    return { ok: false }
  }

  const appUrl = contestAppUrl() || 'https://contest.beezy.fyi'
  const cb = new URL('/auth/callback', appUrl)
  cb.searchParams.set('handoff', code)
  return { ok: true, callbackUrl: cb.toString() }
}
