'use client'

import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { MobileBottomSheet } from '@/components/ui/mobile-sheet'
import {
  detectInstallPlatform,
  installSteps,
  isStandaloneMode,
  shouldShowInstallIcon,
  shouldShowInstallStep,
  type BeforeInstallPromptEvent,
  type InstallPlatform,
  type StandaloneProbe,
} from '@/lib/contest/install'

const noopSubscribe = () => () => {}

export function useInstallPrompt() {
  const standalone = useSyncExternalStore(
    noopSubscribe,
    () => isStandaloneMode(typeof window !== 'undefined' ? (window as unknown as StandaloneProbe) : null),
    () => false,
  )
  const [deferredPrompt, setDeferredPrompt] = useState<BeforeInstallPromptEvent | null>(null)
  const [installedEvent, setInstalledEvent] = useState(false)

  useEffect(() => {
    if (typeof window === 'undefined') return
    if (standalone || isStandaloneMode(window as unknown as StandaloneProbe)) return

    const handleBeforeInstall = (e: Event) => {
      e.preventDefault()
      setDeferredPrompt(e as BeforeInstallPromptEvent)
    }

    const handleAppInstalled = () => {
      setInstalledEvent(true)
      setDeferredPrompt(null)
    }

    window.addEventListener('beforeinstallprompt', handleBeforeInstall)
    window.addEventListener('appinstalled', handleAppInstalled)

    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstall)
      window.removeEventListener('appinstalled', handleAppInstalled)
    }
  }, [standalone])

  const ua = typeof navigator !== 'undefined' ? navigator.userAgent : ''
  const maxTouchPoints = typeof navigator !== 'undefined' ? navigator.maxTouchPoints : 0
  const platform = detectInstallPlatform(ua, Boolean(deferredPrompt), maxTouchPoints)
  const installed = standalone || installedEvent

  const promptInstall = useCallback(async (): Promise<'accepted' | 'dismissed' | 'unavailable'> => {
    if (!deferredPrompt) return 'unavailable'
    try {
      await deferredPrompt.prompt()
      const choice = await deferredPrompt.userChoice
      if (choice.outcome === 'accepted') {
        setInstalledEvent(true)
        setDeferredPrompt(null)
      }
      return choice.outcome
    } catch {
      return 'unavailable'
    }
  }, [deferredPrompt])

  return {
    visible: shouldShowInstallIcon({ standalone, installed }),
    standalone,
    installed,
    platform,
    canPrompt: Boolean(deferredPrompt),
    promptInstall,
  }
}

export function InstallInstructions({ platform }: { platform: InstallPlatform }) {
  const steps = installSteps(platform)

  return (
    <>
      {steps.map((step, index) => (
        <div
          key={index}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            background: '#11131a',
            border: '1px solid #1e2230',
            borderRadius: 8,
            padding: '10px 12px',
          }}
        >
          <span
            style={{
              width: 22,
              height: 22,
              borderRadius: 999,
              background: '#171a24',
              border: '1px solid #2e3446',
              fontSize: 11,
              fontWeight: 600,
              color: '#f3f4f6',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            {index + 1}
          </span>
          <span style={{ flex: 1, fontSize: 13, color: '#d1d5db' }}>{step}</span>
          {platform === 'ios' && index === 0 && (
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="#57f287"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
              style={{ flexShrink: 0 }}
            >
              <path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8" />
              <polyline points="16 6 12 2 8 6" />
              <line x1="12" y1="2" x2="12" y2="15" />
            </svg>
          )}
        </div>
      ))}
    </>
  )
}

export function InstallIconButton() {
  const { visible, platform, canPrompt, promptInstall } = useInstallPrompt()
  const [open, setOpen] = useState(false)

  if (!visible) return null

  const handleClick = () => {
    if (canPrompt) {
      void promptInstall()
    } else {
      setOpen(true)
    }
  }

  return (
    <>
      <button
        type="button"
        onClick={handleClick}
        aria-label="Install Beezy app"
        title="Install app"
        style={{
          width: 44,
          height: 44,
          background: 'transparent',
          border: 'none',
          padding: 0,
          display: 'inline-flex',
          alignItems: 'center',
          justifyContent: 'center',
          cursor: 'pointer',
          flexShrink: 0,
        }}
      >
        <span
          aria-hidden="true"
          style={{
            width: 32,
            height: 32,
            border: '1px solid #1e2230',
            background: '#11131a',
            borderRadius: 6,
            color: '#f3f4f6',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
        </span>
      </button>

      <MobileBottomSheet open={open} onClose={() => setOpen(false)} title="Install Beezy">
        <div className="flex flex-col gap-2">
          <InstallInstructions platform={platform} />
        </div>
        {canPrompt && (
          <button
            type="button"
            className="btn-primary"
            style={{ width: '100%', minHeight: 44, marginTop: 12, fontSize: 14, fontWeight: 600 }}
            onClick={() => {
              void promptInstall().then((outcome) => {
                if (outcome === 'accepted') setOpen(false)
              })
            }}
          >
            Install
          </button>
        )}
      </MobileBottomSheet>
    </>
  )
}

export function InstallOnboardingStep() {
  const { standalone, installed, platform, canPrompt, promptInstall } = useInstallPrompt()

  if (!shouldShowInstallStep({ standalone, installed })) return null

  return (
    <section aria-label="Install the app" style={{ marginBottom: 16 }}>
      <h3 style={{ fontSize: 15, fontWeight: 700, margin: '0 0 4px', color: '#f3f4f6' }}>Put Beezy on your home screen</h3>
      <p style={{ fontSize: 12, color: '#9ca3af', margin: '0 0 12px' }}>One tap to open the contest, full screen, no browser bar.</p>
      <div className="flex flex-col gap-2">
        <InstallInstructions platform={platform} />
      </div>
      {canPrompt && (
        <button
          type="button"
          className="btn-primary"
          style={{ width: '100%', minHeight: 44, marginTop: 12, fontSize: 14, fontWeight: 600 }}
          onClick={() => {
            void promptInstall()
          }}
        >
          Install
        </button>
      )}
    </section>
  )
}
