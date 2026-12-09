'use client'
/**
 * Front-door entry banner for signed-out visitors:
 * - Renders over the read-only Board and Standings (no Pool, no slip, no pick selection).
 * - Opens the onboarding stepper modal for invite-code entry or links directly to Sign In.
 */

import { warmAuthAssets } from '@/lib/auth-warm'

export function EntryGate({
  contestName,
  signInUrl,
  startBankrollLabel = '$5,000',
  onOpenOnboarding,
}: {
  contestName: string
  signInUrl: string
  startBankrollLabel?: string
  onOpenOnboarding: () => void
}) {
  return (
    <section
      aria-label="Contest entry"
      className="mb-3"
      style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '14px 16px' }}
    >
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="min-w-0">
          <p style={{ fontSize: 13, color: '#f3f4f6', fontWeight: 600, margin: '0 0 2px' }}>
            {contestName} is invite-only.
          </p>
          <p style={{ fontSize: 12, color: '#9ca3af', margin: 0 }}>
            Browse the board and standings below, or use your invite code for a {startBankrollLabel} contest entry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={onOpenOnboarding}
            className="btn-primary inline-flex items-center justify-center"
            style={{ minHeight: 44, padding: '0 14px', fontSize: 13, fontWeight: 600, cursor: 'pointer' }}
          >
            Join with Invite Code
          </button>
          <a
            href={signInUrl}
            onPointerDown={warmAuthAssets}
            onFocus={warmAuthAssets}
            className="btn-ghost inline-flex items-center justify-center no-underline"
            style={{ minHeight: 44, padding: '0 14px', fontSize: 13, fontWeight: 600 }}
          >
            Sign In
          </a>
        </div>
      </div>
    </section>
  )
}
