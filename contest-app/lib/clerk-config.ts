/**
 * Where sign-in lives for the contest app: sign-in starts on this app's own /auth/start, which begins the OIDC
 * authorization code flow to Clerk (Clerk is the identity provider; there is no beezy.fyi handoff and no ClerkJS in
 * the crossing).
 */
export const MAIN_ORIGIN = ((process.env.NEXT_PUBLIC_MAIN_ORIGIN ?? '').trim().replace(/\/+$/, '') || 'https://beezy.fyi')

/** Local auth start for sign-in. Carries a contest invite code through when the visitor arrived with one. */
export function contestSignInHref(inviteCode = ''): string {
  const code = inviteCode.trim()
  return `/auth/start?mode=signin${code ? `&invite=${encodeURIComponent(code)}` : ''}`
}

export function contestWaitlistHref(): string {
  return `${MAIN_ORIGIN}/signup`
}

/** Local auth start for sign-up. The invite code is appended by the onboarding modal. */
export function contestSignUpHref(): string {
  return '/auth/start?mode=signup'
}
