'use client'
/**
 * Entry banner for signed-out visitors (Web UI Ruling Section 7, Reconciliation items 16-17):
 * - Renders over the read-only Board and Standings (no Pool, no slip, no pick selection).
 * - States that the contest is invite-only and main-site sign-ups are waitlist-only, with Sign In and Join Waitlist actions.
 * - Code-first entry: validates the invite code via POST /api/contest/<slug>/invite-check before sending the visitor
 *   to sign-in (existing account, with redirect_url) or the code-gated sign-up on the main site (?code=), which
 *   returns the player through the sign-in bridge with the code carried to the join step.
 */
import { useState } from 'react'

function withRedirectCode(baseUrl: string, code: string): string {
  if (typeof window === 'undefined') return baseUrl
  const returnUrl = `${window.location.origin}/?code=${encodeURIComponent(code)}`
  const sep = baseUrl.includes('?') ? '&' : '?'
  return `${baseUrl}${sep}redirect_url=${encodeURIComponent(returnUrl)}`
}

export function EntryGate({
  contestName,
  slug,
  initialCode = '',
  signInUrl,
  signUpUrl,
  waitlistUrl,
  startBankrollLabel = '$5,000',
}: {
  contestName: string
  slug?: string
  initialCode?: string
  signInUrl: string
  signUpUrl: string
  waitlistUrl: string
  startBankrollLabel?: string
}) {
  const [code, setCode] = useState(initialCode.toUpperCase())
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [validatedCode, setValidatedCode] = useState<string | null>(null)
  const trimmed = code.trim().toUpperCase()

  const handleCodeSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!trimmed || busy) return
    setBusy(true)
    setError(null)

    if (slug) {
      try {
        const res = await fetch(`/api/contest/${encodeURIComponent(slug)}/invite-check`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code: trimmed }),
        })
        const json = (await res.json().catch(() => ({}))) as { valid?: boolean; error?: { message?: string } }
        if (!res.ok) {
          setError(json.error?.message ?? 'Could not check invite code right now.')
          setBusy(false)
          return
        }
        if (!json.valid) {
          setError('Invite code is invalid or already used up.')
          setValidatedCode(null)
          setBusy(false)
          return
        }
      } catch {
        setError('Could not check invite code right now.')
        setBusy(false)
        return
      }
    }

    try {
      sessionStorage.setItem('contest-invite-code', trimmed)
    } catch {
      /* ignore storage errors */
    }
    setValidatedCode(trimmed)
    setBusy(false)
  }

  return (
    <section
      aria-label="Contest entry"
      className="mb-3"
      style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '14px 16px' }}
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <p style={{ fontSize: 13, color: '#f3f4f6', fontWeight: 600, margin: '0 0 2px' }}>
            {contestName} is invite-only. Main site sign-ups are waitlist-only.
          </p>
          <p style={{ fontSize: 12, color: '#9ca3af', margin: 0 }}>
            Preview the board and standings below, or enter your invite code to unlock your {startBankrollLabel} contest entry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <a
            href={signInUrl}
            className="btn-ghost inline-flex items-center justify-center no-underline"
            style={{ minHeight: 44, padding: '0 14px', fontSize: 13, fontWeight: 600 }}
          >
            Sign In
          </a>
          <a
            href={waitlistUrl}
            className="btn-primary inline-flex items-center justify-center no-underline"
            style={{ minHeight: 44, padding: '0 14px', fontSize: 13, fontWeight: 600 }}
          >
            Join Waitlist
          </a>
        </div>
      </div>

      <form onSubmit={handleCodeSubmit} className="mt-3 pt-3 flex flex-col sm:flex-row sm:items-center gap-2" style={{ borderTop: '1px solid #1e2230' }}>
        <label htmlFor="gate-invite-code" className="sr-only">
          Invite code
        </label>
        <input
          id="gate-invite-code"
          value={code}
          onChange={e => {
            setCode(e.target.value.toUpperCase())
            setError(null)
            setValidatedCode(null)
          }}
          placeholder="Have an invite code? Enter code"
          autoComplete="off"
          autoCapitalize="characters"
          className="mono"
          style={{
            flex: '1 1 200px',
            minWidth: 0,
            height: 44,
            padding: '0 12px',
            fontSize: 16,
            borderRadius: 6,
            background: '#1b1f2b',
            border: '1px solid #2e3446',
            color: '#f3f4f6',
          }}
        />
        <button
          type="submit"
          disabled={!trimmed || busy}
          className="btn-ghost shrink-0"
          style={{
            height: 44,
            padding: '0 16px',
            fontSize: 13,
            fontWeight: 600,
            opacity: trimmed && !busy ? 1 : 0.45,
            cursor: trimmed && !busy ? 'pointer' : 'not-allowed',
          }}
        >
          {busy ? 'Checking...' : 'Verify Invite Code'}
        </button>
      </form>

      {error && (
        <p role="status" style={{ fontSize: 12, color: '#facc15', margin: '8px 0 0' }}>
          {error}
        </p>
      )}

      {validatedCode && (
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2" style={{ background: '#090a0f', border: '1px solid #57f287', borderRadius: 6, padding: '8px 12px' }}>
          <span style={{ fontSize: 12, color: '#57f287' }}>
            Invite code <span className="mono font-semibold">{validatedCode}</span> verified. Continue to claim your seat:
          </span>
          <div className="flex items-center gap-2">
            <a
              href={`${signUpUrl}?code=${encodeURIComponent(validatedCode)}`}
              className="btn-primary inline-flex items-center justify-center no-underline"
              style={{ minHeight: 44, padding: '0 12px', fontSize: 12, fontWeight: 600 }}
            >
              Create Account
            </a>
            <a
              href={withRedirectCode(signInUrl.split('?')[0] ?? signInUrl, validatedCode)}
              className="btn-ghost inline-flex items-center justify-center no-underline"
              style={{ minHeight: 44, padding: '0 12px', fontSize: 12, fontWeight: 600 }}
            >
              Sign In with Code
            </a>
          </div>
        </div>
      )}
    </section>
  )
}
