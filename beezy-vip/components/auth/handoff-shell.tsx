'use client'

/**
 * Client-side recovery shell for /auth/recover.
 *
 * Reached only when /auth/handoff did not see a server-side userId (e.g. stale
 * 60-second __session cookie while __client_uat > 0, or a browser that dropped
 * session cookies). Waits up to 6 seconds for ClerkJS, refreshes via Bearer JWT,
 * bounces at most once to Account Portal, and never renders a blank panel.
 */
import { useEffect, useRef, useState } from 'react'
import { useAuth, useUser } from '@clerk/nextjs'

type ShellView =
  | { kind: 'connecting' }
  | { kind: 'timeout'; contestUrl?: string }
  | { kind: 'halted'; contestUrl?: string }

function portalFallbackUrl(): string {
  const origin = typeof window !== 'undefined' ? window.location.origin : 'https://beezy.fyi'
  const handoff = new URL('/auth/handoff', origin).toString()
  return `https://accounts.beezy.fyi/sign-in?redirect_url=${encodeURIComponent(handoff)}`
}

export function HandoffShell() {
  const { isLoaded, isSignedIn } = useUser()
  const { getToken } = useAuth()
  const [view, setView] = useState<ShellView>({ kind: 'connecting' })
  const startedRef = useRef(false)

  useEffect(() => {
    if (isLoaded) return
    const timer = window.setTimeout(() => {
      setView((prev) => (prev.kind === 'connecting' ? { kind: 'timeout' } : prev))
    }, 6000)
    return () => window.clearTimeout(timer)
  }, [isLoaded])

  useEffect(() => {
    if (!isLoaded || startedRef.current) return
    startedRef.current = true

    let cancelled = false
    async function run() {
      try {
        const headers: Record<string, string> = {}
        if (isSignedIn) {
          const jwt = await getToken({ skipCache: true })
          if (!jwt) {
            if (!cancelled) setView({ kind: 'timeout' })
            return
          }
          headers.Authorization = `Bearer ${jwt}`
        }

        const res = await fetch('/api/contest-bridge/mint', {
          method: 'POST',
          headers,
        })
        const data = (await res.json().catch(() => ({}))) as {
          redirectUrl?: string
          action?: 'bounce' | 'halt'
          portalUrl?: string
          contestUrl?: string
        }

        if (cancelled) return

        if (!res.ok) {
          setView({ kind: 'timeout', contestUrl: data.contestUrl })
          return
        }

        if (data.redirectUrl) {
          window.location.replace(data.redirectUrl)
          return
        }

        if (data.action === 'bounce' && data.portalUrl) {
          window.location.replace(data.portalUrl)
          return
        }

        if (data.action === 'halt') {
          setView({ kind: 'halted', contestUrl: data.contestUrl })
          return
        }

        setView({ kind: 'timeout', contestUrl: data.contestUrl })
      } catch {
        if (!cancelled) setView({ kind: 'timeout' })
      }
    }

    void run()
    return () => {
      cancelled = true
    }
  }, [isLoaded, isSignedIn, getToken])

  if (view.kind === 'halted') {
    return (
      <div className="w-full max-w-md rounded-card border border-separator-border bg-background-secondary-default p-6 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-foreground-primary-default">
          Your browser blocked sign-in cookies
        </h1>
        <p className="mt-2 text-sm text-foreground-secondary-default">
          Sign-in could not be completed because your browser did not keep the session cookie.
          Try opening this page in Safari or Chrome, or signing in with Google or Discord.
        </p>
        <div className="mt-5 flex flex-col gap-2">
          {view.contestUrl ? (
            <a href={view.contestUrl} className="btn btn-primary w-full justify-center">
              Back to Bowl Bankroll
            </a>
          ) : (
            <a href="/" className="btn btn-primary w-full justify-center">
              Back to Beezy
            </a>
          )}
        </div>
      </div>
    )
  }

  if (view.kind === 'timeout') {
    return (
      <div className="w-full max-w-md rounded-card border border-separator-border bg-background-secondary-default p-6 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-foreground-primary-default">
          Sign-in is taking too long
        </h1>
        <p className="mt-2 text-sm text-foreground-secondary-default">
          We could not finish connecting your account automatically. Continue directly to Beezy Sign-In or try again.
        </p>
        <div className="mt-5 flex flex-col gap-2">
          <a href={portalFallbackUrl()} className="btn btn-primary w-full justify-center">
            Continue to Beezy Sign-In
          </a>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="btn btn-ghost w-full justify-center"
          >
            Try again
          </button>
          {view.contestUrl ? (
            <a href={view.contestUrl} className="btn btn-ghost w-full justify-center">
              Back to Bowl Bankroll
            </a>
          ) : null}
        </div>
      </div>
    )
  }

  return (
    <div className="w-full max-w-md rounded-card border border-separator-border bg-background-secondary-default p-6 text-center shadow-sm">
      <h1 className="text-lg font-semibold text-foreground-primary-default">
        Connecting your Beezy account...
      </h1>
      <p className="mt-2 text-sm text-foreground-secondary-default">
        Hold on a moment while we finish signing you in.
      </p>
    </div>
  )
}
