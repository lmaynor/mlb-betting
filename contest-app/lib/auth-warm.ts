export const CLERK_BROWSER_JS_URL =
  'https://clerk.beezy.fyi/npm/@clerk/clerk-js@6/dist/clerk.browser.js'

const WARM_FLAG = '__beezyAuthWarmed'

declare global {
  interface Window {
    __beezyAuthWarmed?: boolean
  }
}

/**
 * Preloads ClerkJS in document.head once per page load when the visitor shows sign-in intent.
 * Safe no-op on the server.
 */
export function warmAuthAssets(): void {
  if (typeof window === 'undefined' || typeof document === 'undefined') return
  if (window[WARM_FLAG] || !document.head) return
  window[WARM_FLAG] = true

  const existing = document.head.querySelector?.(
    `link[rel="preload"][href="${CLERK_BROWSER_JS_URL}"]`,
  )
  if (existing) return

  const link = document.createElement('link')
  link.rel = 'preload'
  link.as = 'script'
  link.href = CLERK_BROWSER_JS_URL
  document.head.appendChild(link)
}
