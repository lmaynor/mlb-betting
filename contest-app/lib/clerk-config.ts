/**
 * Where sign-in lives for the contest app: beezy.fyi. The app has no accounts of its own; its Sign In link starts the
 * sign-in bridge on the main site, which verifies the player's Clerk session there and hands back a one-time code.
 */
const MAIN_ORIGIN = ((process.env.NEXT_PUBLIC_MAIN_ORIGIN ?? '').trim().replace(/\/+$/, '') || 'https://beezy.fyi')

/** The bridge start on beezy.fyi. Carries a contest invite code through when the visitor arrived with one. */
export function contestSignInHref(inviteCode = ''): string {
  return `${MAIN_ORIGIN}/api/contest-bridge/start${inviteCode ? `?code=${encodeURIComponent(inviteCode)}` : ''}`
}

export function contestWaitlistHref(): string {
  return `${MAIN_ORIGIN}/signup`
}

/** The code-gated sign-up on beezy.fyi. The code itself rides as ?code=, appended by the entry gate. */
export function contestSignUpHref(): string {
  return `${MAIN_ORIGIN}/signup/contest`
}
