'use client'

import { useEffect, useRef } from 'react'
import { useUser } from '@clerk/nextjs'

/**
 * One-shot home-page rescue: if a signed-in user lands on / with an unconsumed
 * contest intent cookie, resume at /auth/handoff. Renders nothing.
 */
export function AuthRescue() {
  const { isLoaded, isSignedIn } = useUser()
  const checkedRef = useRef(false)

  useEffect(() => {
    if (!isLoaded || !isSignedIn || checkedRef.current) return
    checkedRef.current = true

    let cancelled = false
    fetch('/api/auth/rescue')
      .then((res) => (res.ok ? res.json() : null))
      .then((data: { redirect?: string | null } | null) => {
        if (!cancelled && typeof data?.redirect === 'string' && data.redirect) {
          window.location.replace(data.redirect)
        }
      })
      .catch(() => {})

    return () => {
      cancelled = true
    }
  }, [isLoaded, isSignedIn])

  return null
}
