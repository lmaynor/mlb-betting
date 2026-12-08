import { auth, currentUser } from '@clerk/nextjs/server'
import { AUTH_DISABLED } from './auth-mode'

/** Signed-in user id, or null (always null while AUTH_DISABLED). Never throws. */
export async function getUserId(): Promise<string | null> {
  if (AUTH_DISABLED) return null
  try {
    return (await auth()).userId ?? null
  } catch {
    return null
  }
}

/** Clerk user, or null (always null while AUTH_DISABLED). Never throws. */
export async function getCurrentUser() {
  if (AUTH_DISABLED) return null
  return currentUser().catch(() => null)
}
