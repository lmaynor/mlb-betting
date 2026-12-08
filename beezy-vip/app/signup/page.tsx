export const dynamic = 'force-dynamic'

import { apiGetStats } from '@/lib/betting-api'
import { SYSTEM_COLOR, systemLabel } from '@/lib/tokens'
import type { Metadata } from 'next'

export const metadata: Metadata = { title: 'Join beezy.fyi' }

import { SignUp } from '@clerk/nextjs'
import { AUTH_DISABLED } from '@/lib/auth-mode'
import { DISCORD_URL } from '@/lib/links'

const SYSTEMS = [
  { system: 'OUTS', color: SYSTEM_COLOR.OUTS },
  { system: 'K',    color: SYSTEM_COLOR.K },
  { system: 'HR',   color: SYSTEM_COLOR.HR },
  { system: 'F5',   color: SYSTEM_COLOR.F5 },
  { system: 'NRFI', color: SYSTEM_COLOR.NRFI },
]

export default async function SignupPage() {
  // Pull live bet counts from API
  const bySystem = await apiGetStats().then(s => s.bySystem).catch(() => [])

  return (
    <div className="flex min-h-[70vh] items-center justify-center px-4 py-16">
      <div className="w-full max-w-[440px] text-center">
        <p className="ui-heading mb-4 text-text-secondary">Sign up is open</p>
        <h1 className="ui-display mb-4 text-[30px]">
          Create your account
        </h1>
        <p className="times mx-auto mb-7 max-w-[360px] text-headline-regular text-text-secondary">
          Anyone can make an account. The picks, +EV alerts and results are free to read for now. They will go behind a paywall eventually. The free community lives in our Discord, account or not.
        </p>
        {!AUTH_DISABLED && (
          <div className="mb-7 flex justify-center">
            <SignUp routing="hash" signInUrl="/login" />
          </div>
        )}
        <a href={DISCORD_URL} target="_blank" rel="noopener noreferrer"
          className="btn btn-ghost mb-10 w-full">
          Join the Discord
        </a>

        {/* Live gate progress */}
        <div className="rounded-2xl border border-separator-border bg-background-primary-default p-5.5 text-left shadow-md">
          <p className="ui-heading mb-4.5 text-text-secondary">
            200-Bet Gate Progress
          </p>
          {SYSTEMS.map(s => {
            const stat = bySystem.find(b => b.system === s.system)
            const count = stat ? parseInt(String(stat.total_bets)) : 0
            const pct   = Math.min(100, (count / 200) * 100)
            return (
              <div key={s.system} className="mb-3.5">
                <div className="mb-1.5 flex justify-between">
                  <span className="mono text-mini font-semibold" style={{ color: s.color }}>{systemLabel(s.system)}</span>
                  <span className="mono text-micro text-text-secondary">{count >= 200 ? `200+ (${count.toLocaleString()})` : `${count}/200`}</span>
                </div>
                <div className="h-[7px] overflow-hidden rounded-full bg-chart-track">
                  <div className="h-[7px] rounded-full transition-[width] duration-[400ms]" style={{ background: s.color, width: `${pct}%` }} />
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
