'use client'
/**
 * Dismissible auth recovery banners shown above the board when a bridge session ended or a callback handoff failed.
 * SessionEndedBanner clears the stale session cookie via POST /api/auth/signout on mount and on dismiss.
 */
import { useEffect, useRef, useState } from 'react'

function signInHref(inviteCode = ''): string {
  const code = inviteCode.trim()
  return `/auth/start?mode=signin${code ? `&invite=${encodeURIComponent(code)}` : ''}`
}

export function SessionEndedBanner({ inviteCode = '' }: { inviteCode?: string }) {
  const [dismissed, setDismissed] = useState(false)
  const clearedRef = useRef(false)

  useEffect(() => {
    if (clearedRef.current) return
    clearedRef.current = true
    // Clear the stale session cookie so subsequent page loads do not keep hitting validation failure.
    fetch('/api/auth/signout', { method: 'POST' }).catch(() => {})
  }, [])

  if (dismissed) return null

  const handleDismiss = () => {
    setDismissed(true)
    fetch('/api/auth/signout', { method: 'POST' }).catch(() => {})
  }

  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-3 mb-3 px-4 py-2"
      style={{ minHeight: 44, background: '#11131a', border: '1px solid #2e3446', borderRadius: 8 }}
    >
      <p style={{ fontSize: 13, color: '#d1d5db', margin: 0, lineHeight: 1.4 }}>
        Your session ended. Sign in to place bets.
      </p>
      <div className="flex items-center gap-2 ml-auto">
        <a
          href={signInHref(inviteCode)}
          className="btn-primary inline-flex items-center justify-center no-underline"
          style={{ minHeight: 44, padding: '0 14px', fontSize: 13, fontWeight: 600 }}
        >
          Sign In
        </a>
        <button
          type="button"
          onClick={handleDismiss}
          aria-label="Dismiss session ended message"
          style={{ minWidth: 44, minHeight: 44, background: 'transparent', border: 'none', color: '#7d8596', fontSize: 16, cursor: 'pointer', flexShrink: 0 }}
        >
          &times;
        </button>
      </div>
    </div>
  )
}

export function AuthRetryBanner({ inviteCode = '' }: { inviteCode?: string }) {
  const [dismissed, setDismissed] = useState(false)
  if (dismissed) return null

  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-3 mb-3 px-4 py-2"
      style={{ minHeight: 44, background: '#11131a', border: '1px solid #facc15', borderRadius: 8 }}
    >
      <p style={{ fontSize: 13, color: '#facc15', margin: 0, lineHeight: 1.4 }}>
        That sign-in link expired. Try again.
      </p>
      <div className="flex items-center gap-2 ml-auto">
        <a
          href={signInHref(inviteCode)}
          className="btn-primary inline-flex items-center justify-center no-underline"
          style={{ minHeight: 44, padding: '0 14px', fontSize: 13, fontWeight: 600 }}
        >
          Sign In
        </a>
        <button
          type="button"
          onClick={() => setDismissed(true)}
          aria-label="Dismiss sign-in error message"
          style={{ minWidth: 44, minHeight: 44, background: 'transparent', border: 'none', color: '#7d8596', fontSize: 16, cursor: 'pointer', flexShrink: 0 }}
        >
          &times;
        </button>
      </div>
    </div>
  )
}
