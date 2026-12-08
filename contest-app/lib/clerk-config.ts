export interface ClerkSatelliteConfig {
  isSatellite: boolean
  domain: string
  signInUrl: string
  signUpUrl: string
}

const DEFAULT_DOMAIN = 'contest.beezy.fyi'
const DEFAULT_SIGN_IN_URL = 'https://beezy.fyi/login'
const DEFAULT_SIGN_UP_URL = 'https://beezy.fyi/signup'

/**
 * Env-driven Clerk satellite configuration.
 * When NEXT_PUBLIC_CLERK_IS_SATELLITE=true, passes satellite props to ClerkProvider and clerkMiddleware.
 * When false/unset (preview/standalone), satellite mode is off and sign-in links point at the main site's /login with redirect_url.
 */
export function clerkSatelliteConfig(): ClerkSatelliteConfig {
  const isSatellite = (process.env.NEXT_PUBLIC_CLERK_IS_SATELLITE ?? '').trim().toLowerCase() === 'true'
  const domain = (process.env.NEXT_PUBLIC_CLERK_DOMAIN ?? '').trim() || DEFAULT_DOMAIN
  const signInUrl = (process.env.NEXT_PUBLIC_CLERK_SIGN_IN_URL ?? '').trim() || DEFAULT_SIGN_IN_URL
  const signUpUrl = (process.env.NEXT_PUBLIC_CLERK_SIGN_UP_URL ?? '').trim() || DEFAULT_SIGN_UP_URL
  return { isSatellite, domain, signInUrl, signUpUrl }
}

/**
 * Builds the sign-in href for the entry gate.
 * Always points to the main site's /login (or NEXT_PUBLIC_CLERK_SIGN_IN_URL) with redirect_url back to the contest app.
 */
export function contestSignInHref(returnTo = '/'): string {
  const { isSatellite, domain, signInUrl } = clerkSatelliteConfig()
  const base = signInUrl || DEFAULT_SIGN_IN_URL
  const target = isSatellite ? `https://${domain}${returnTo.startsWith('/') ? returnTo : `/${returnTo}`}` : returnTo
  const sep = base.includes('?') ? '&' : '?'
  return `${base}${sep}redirect_url=${encodeURIComponent(target)}`
}

export function contestWaitlistHref(): string {
  const { signUpUrl } = clerkSatelliteConfig()
  return signUpUrl || DEFAULT_SIGN_UP_URL
}
