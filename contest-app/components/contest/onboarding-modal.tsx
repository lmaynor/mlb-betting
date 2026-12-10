'use client'

import { Fragment, useEffect, useState } from 'react'
import { MobileBottomSheet } from '@/components/ui/mobile-sheet'
import { InstallOnboardingStep } from './install-app'
import { warmAuthAssets } from '@/lib/auth-warm'
import { fmtMoney } from '@/lib/contest/odds'
import {
  ONBOARDING_STEPS,
  fundedFigures,
  onboardingStepStatuses,
  resolveOnboardingStep,
} from '@/lib/contest/onboarding'
import { JoinPanel, type JoinResult } from './join-panel'

export interface OnboardingModalProps {
  open: boolean
  onClose: () => void
  contestName: string
  slug?: string
  signInUrl: string
  signUpUrl: string
  initialCode?: string
  signedIn: boolean
  suggestedName: string
  startBankrollCents: number
  profitBoostsPerPlayer: number
  onJoin?: (input: { inviteCode: string; displayName: string }) => Promise<JoinResult> | JoinResult
  fundedBalanceCents: number
  fundedBoosts: number
  joined: boolean
}

export function OnboardingModal({
  open,
  onClose,
  contestName,
  slug,
  signInUrl,
  signUpUrl,
  initialCode = '',
  signedIn,
  suggestedName,
  startBankrollCents,
  profitBoostsPerPlayer,
  onJoin,
  fundedBalanceCents,
  fundedBoosts,
  joined,
}: OnboardingModalProps) {
  const startingCode = initialCode.trim().toUpperCase()
  const [code, setCode] = useState(startingCode)
  const [validatedCode, setValidatedCode] = useState<string | null>(startingCode || null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [completed, setCompleted] = useState(false)

  useEffect(() => {
    if (open) warmAuthAssets()
  }, [open])

  useEffect(() => {
    if (startingCode) return
    try {
      const saved = (sessionStorage.getItem('contest-invite-code') ?? '').trim().toUpperCase()
      if (saved) {
        setCode(saved)
        setValidatedCode(saved)
      }
    } catch {
      /* ignore storage errors */
    }
  }, [startingCode])

  if (joined && !completed) return null

  const trimmed = code.trim().toUpperCase()
  const figures = fundedFigures({ startBankrollCents, profitBoostsPerPlayer })
  const currentStep = completed
    ? 3
    : (resolveOnboardingStep({ signedIn, hasCode: !!validatedCode, joined: false }) ?? 1)
  const statuses = onboardingStepStatuses(currentStep)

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
          setError("That invite code didn't work. Check for typos or try another.")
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

  const handleJoin = async (input: { inviteCode: string; displayName: string }): Promise<JoinResult> => {
    if (!onJoin) return { ok: false, message: 'Join is unavailable.' }
    const result = await onJoin(input)
    if (result.ok) setCompleted(true)
    return result
  }

  return (
    <MobileBottomSheet open={open} onClose={onClose} title={`Join ${contestName}`} maxHeight="92dvh">
      <div className="flex items-center gap-2 mb-5">
        {ONBOARDING_STEPS.map((item, idx) => {
          const status = statuses[idx]
          const isDone = status === 'done'
          const isCurrent = status === 'current'
          const discColor = isDone ? '#57f287' : isCurrent ? '#f3f4f6' : '#7d8596'
          const borderColor = isDone ? '#57f287' : isCurrent ? '#f3f4f6' : '#2e3446'
          const labelColor = isDone ? '#57f287' : isCurrent ? '#f3f4f6' : '#7d8596'

          return (
            <Fragment key={item.step}>
              <div className="flex items-center gap-1.5 shrink-0">
                <span
                  aria-current={isCurrent ? 'step' : undefined}
                  style={{
                    width: 26,
                    height: 26,
                    borderRadius: '50%',
                    border: `1px solid ${borderColor}`,
                    color: discColor,
                    fontSize: 12,
                    fontWeight: 600,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                  }}
                >
                  {isDone ? '\u2713' : item.step}
                </span>
                <span style={{ fontSize: 12, color: labelColor, fontWeight: isCurrent ? 600 : 500 }}>
                  {item.label}
                </span>
              </div>
              {idx < ONBOARDING_STEPS.length - 1 && (
                <div style={{ flex: 1, height: 1, background: '#1e2230', minWidth: 8 }} />
              )}
            </Fragment>
          )
        })}
      </div>

      {currentStep === 1 && (
        <div>
          <p style={{ fontSize: 13, color: '#9ca3af', margin: '0 0 12px' }}>
            This contest is invite-only. Enter your invite code.
          </p>
          <form onSubmit={handleCodeSubmit} className="flex flex-col sm:flex-row sm:items-center gap-2">
            <label htmlFor="onboarding-invite-code" className="sr-only">
              Invite code
            </label>
            <input
              id="onboarding-invite-code"
              value={code}
              onChange={e => {
                setCode(e.target.value.toUpperCase())
                setError(null)
                setValidatedCode(null)
              }}
              placeholder="Enter invite code"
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
              className="btn-primary shrink-0"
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
        </div>
      )}

      {currentStep === 2 && validatedCode && (
        <div>
          <div
            style={{
              background: '#090a0f',
              border: '1px solid #57f287',
              borderRadius: 6,
              padding: '8px 12px',
              marginBottom: 12,
            }}
          >
            <span style={{ fontSize: 12, color: '#57f287' }}>
              Invite code <span className="mono font-semibold">{validatedCode}</span> verified.
            </span>
          </div>
          <p style={{ fontSize: 13, color: '#d1d5db', margin: '0 0 10px' }}>
            Create an account or sign in for your {figures.bankrollLabel} entry.
          </p>
          <p style={{ fontSize: 12, color: '#9ca3af', margin: '0 0 14px' }}>
            On a phone, Google or Discord sign-in is fastest. Use email if your browser blocks the verification check.
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={`${signUpUrl}&invite=${encodeURIComponent(validatedCode)}`}
              onPointerDown={warmAuthAssets}
              onFocus={warmAuthAssets}
              className="btn-primary inline-flex items-center justify-center no-underline"
              style={{ minHeight: 44, padding: '0 16px', fontSize: 13, fontWeight: 600 }}
            >
              Create Account
            </a>
            <a
              href={signInUrl.includes('invite=') ? signInUrl : `${signInUrl}${signInUrl.includes('?') ? '&' : '?'}invite=${encodeURIComponent(validatedCode)}`}
              onPointerDown={warmAuthAssets}
              onFocus={warmAuthAssets}
              className="btn-ghost inline-flex items-center justify-center no-underline"
              style={{ minHeight: 44, padding: '0 16px', fontSize: 13, fontWeight: 600 }}
            >
              Sign In with Code
            </a>
          </div>
          <p style={{ fontSize: 12, color: '#7d8596', margin: '12px 0 0' }}>
            Already have an account? Sign in with code to keep your invite.
          </p>
        </div>
      )}

      {currentStep === 3 && !completed && onJoin && (
        <div>
          <p style={{ fontSize: 13, color: '#9ca3af', margin: '0 0 14px' }}>
            Pick a display name to claim your seat.
          </p>
          <JoinPanel
            bare
            contestName={contestName}
            suggested={suggestedName}
            initialCode={validatedCode ?? initialCode}
            onJoin={handleJoin}
          />
        </div>
      )}

      {completed && (
        <div>
          <h3 style={{ fontSize: 18, fontWeight: 700, margin: '0 0 14px', color: '#f3f4f6' }}>
            You&apos;re funded.
          </h3>
          <div
            style={{
              background: '#11131a',
              border: '1px solid #1e2230',
              borderRadius: 8,
              padding: '12px 14px',
              marginBottom: 16,
            }}
          >
            <div className="flex items-center justify-between py-1.5">
              <span style={{ fontSize: 12, color: '#7d8596' }}>Bankroll</span>
              <span className="mono" style={{ fontSize: 16, fontWeight: 600, color: '#f3f4f6' }}>
                {fmtMoney(fundedBalanceCents > 0 ? fundedBalanceCents : figures.bankrollCents)}
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5" style={{ borderTop: '1px solid #1e2230' }}>
              <div>
                <span style={{ fontSize: 12, color: '#7d8596', display: 'block' }}>Profit boosts</span>
                <span style={{ fontSize: 11, color: '#7d8596', display: 'block' }}>Straights and parlays only</span>
              </div>
              <span className="mono" style={{ fontSize: 16, fontWeight: 600, color: '#57f287' }}>
                {fundedBoosts} x +10%
              </span>
            </div>
          </div>
          <InstallOnboardingStep />
          <button
            type="button"
            onClick={onClose}
            className="btn-primary"
            style={{ width: '100%', height: 44, fontSize: 14, fontWeight: 600, cursor: 'pointer' }}
          >
            Start betting
          </button>
          <p style={{ fontSize: 12, color: '#7d8596', margin: '10px 0 0', textAlign: 'center' }}>
            Play money only. Picks stay hidden until kickoff.
          </p>
        </div>
      )}
    </MobileBottomSheet>
  )
}
