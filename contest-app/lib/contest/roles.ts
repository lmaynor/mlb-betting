/**
 * Contest roles for a freshly verified Clerk identity (OPS-151 follow-up).
 *
 * The OIDC id_token carries identity only (sub, name, email_verified), not the `privateMetadata.contest.roles` mirror that the
 * old beezy.fyi bridge copied into the session. Without this lookup every OIDC sign-in minted `roles: {}`, so organisers lost the
 * console (isContestAdmin reads `roles[slug] === 'admin'`). This asks Clerk's Backend API for the user's private metadata.
 *
 * Never throws and never hangs: a Clerk outage or a missing secret degrades to "no roles" (the player can still sign in and
 * bet; an organiser signs in again once Clerk answers) after at most `timeoutMs`. The Clerk client is injected so tests never
 * touch Clerk.
 */
import { contestRoles, type ClerkUsers, type ContestRole } from './access'

export const ROLES_LOOKUP_TIMEOUT_MS = 4000

export interface RolesLookup {
  roles: Record<string, ContestRole>
  /** False when the lookup failed or timed out and `roles` is empty because of it, not because the user has none. */
  ok: boolean
}

export async function lookupContestRoles(
  getClerk: () => Promise<ClerkUsers>,
  userId: string,
  timeoutMs: number = ROLES_LOOKUP_TIMEOUT_MS,
): Promise<RolesLookup> {
  let timer: ReturnType<typeof setTimeout> | undefined
  try {
    const user = await Promise.race([
      getClerk().then(clerk => clerk.users.getUser(userId)),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => reject(new Error('roles lookup timed out')), timeoutMs)
      }),
    ])
    return { roles: contestRoles(user.privateMetadata), ok: true }
  } catch (e) {
    console.error('contest roles lookup failed', e instanceof Error ? e.message : e)
    return { roles: {}, ok: false }
  } finally {
    if (timer !== undefined) clearTimeout(timer)
  }
}
