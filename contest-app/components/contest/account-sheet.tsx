'use client'
/**
 * Account & Settings sheet (Ruling Section 5):
 * 1. Inline display-name editor with remaining rename counter and visibility rule copy.
 * 2. Odds-format segmented control (American | Decimal | Fractional), saved per browser.
 * 3. How it works expandable rules + fixed play-money copy + 1-800-GAMBLER + one-sentence price-source line.
 * 4. Organiser console link (only for organiser accounts, pointing to https://beezy.fyi/contest/admin).
 * 5. Back to beezy.fyi and Sign out.
 */
import { MobileBottomSheet } from '@/components/ui/mobile-sheet'
import type { ContestRules } from '@/lib/contest/types'
import type { JoinResult } from './join-panel'
import { NameEditor } from './name-editor'
import { OddsFormatSegmented } from './odds-format'

function SignOutRow({ onAfter }: { onAfter: () => void }) {
  return (
    <button
      type="button"
      onClick={() => {
        onAfter()
        void fetch('/api/auth/signout', { method: 'POST' }).catch(() => {}).finally(() => { window.location.href = '/' })
      }}
      className="btn-ghost"
      style={{ width: '100%', minHeight: 44, fontSize: 13, fontWeight: 600, color: '#ef4444', borderColor: '#2e3446' }}
    >
      Sign out
    </button>
  )
}

export function AccountSheet({
  open,
  onClose,
  displayName,
  boostsRemaining,
  onRename,
  rules,
  eliminated = false,
  authDisabled,
}: {
  open: boolean
  onClose: () => void
  displayName: string
  boostsRemaining: number
  onRename: (next: string) => Promise<JoinResult> | JoinResult
  rules: ContestRules
  eliminated?: boolean
  authDisabled: boolean
}) {
  return (
    <MobileBottomSheet open={open} onClose={onClose} title="Account & Rules" maxHeight="88dvh">
      <div className="flex flex-col gap-5">
        {eliminated && (
          <div
            role="status"
            style={{ background: '#090a0f', border: '1px solid #ef4444', borderRadius: 6, padding: '8px 12px', fontSize: 12, color: '#ef4444', fontWeight: 600 }}
          >
            Status: Eliminated
          </div>
        )}
        {/* 1. Display name */}
        <section style={{ paddingBottom: 16, borderBottom: '1px solid #1e2230' }}>
          <h3 style={{ fontSize: 13, fontWeight: 600, margin: '0 0 8px', color: '#f3f4f6' }}>Display name</h3>
          <NameEditor name={displayName} onRename={onRename} />
          <p style={{ fontSize: 12, color: '#7d8596', margin: '8px 0 0', lineHeight: 1.4 }}>
            Shown on Standings and on your bets after kickoff.
          </p>
          <div className="flex items-center justify-between" style={{ marginTop: 12, fontSize: 13, color: '#f3f4f6' }}>
            <span style={{ color: '#9ca3af' }}>Profit boosts</span>
            <span className="mono">{boostsRemaining} left</span>
          </div>
          <p style={{ fontSize: 11, color: '#7d8596', margin: '4px 0 0' }}>Straights and parlays only</p>
        </section>

        {/* 2. Odds format */}
        <section style={{ paddingBottom: 16, borderBottom: '1px solid #1e2230' }}>
          <h3 style={{ fontSize: 13, fontWeight: 600, margin: '0 0 8px', color: '#f3f4f6' }}>Odds format</h3>
          <OddsFormatSegmented />
          <p style={{ fontSize: 12, color: '#7d8596', margin: '8px 0 0' }}>Saved in this browser only.</p>
        </section>

        {/* 3. How It Works & Rules */}
        <section style={{ paddingBottom: 16, borderBottom: '1px solid #1e2230' }}>
          <details>
            <summary style={{ fontSize: 13, fontWeight: 600, color: '#f3f4f6', cursor: 'pointer', minHeight: 44, display: 'flex', alignItems: 'center' }}>
              How It Works &amp; Rules
            </summary>
            <ul style={{ fontSize: 12, color: '#9ca3af', lineHeight: 1.6, margin: '6px 0 0', paddingLeft: 16 }}>
              <li>
                Play money only. Nothing is wagered. If gambling is a problem for you or someone you know, call 1-800-GAMBLER or read our{' '}
                <a href="https://beezy.fyi/legal/responsible-gambling" style={{ color: 'var(--link)' }}>
                  responsible gambling page
                </a>.
              </li>
              <li>
                Odds refresh every 20 minutes (BestBook primary, ParlayAPI seed, ESPN-DraftKings fallback). If a price moves before you place, the slip updates for your review.
              </li>
              <li>Betting stays open through kickoff and in play, and closes when 2:00 remains in the 4th quarter.</li>
              <li>Picks stay hidden from other players until kickoff.</li>
              <li>Use + and &minus; on a spread or total to move the line by half a point. Alt lines are priced from the main line.</li>
              <li>Same-game parlays pair a spread or moneyline with the total from one game, priced as a pair on main lines.</li>
              <li>Teasers move every line in your favor by your chosen points and pay from a fixed table.</li>
              <li>Round robins bet every combination of your picks at your chosen parlay sizes.</li>
            </ul>
          </details>
        </section>

        {/* 4. Return to beezy.fyi + Sign out */}
        <div className="flex flex-col gap-2">
          <a
            href="https://beezy.fyi"
            className="btn-ghost flex items-center justify-center no-underline"
            style={{ width: '100%', minHeight: 44, fontSize: 13, fontWeight: 600 }}
          >
            Return to beezy.fyi
          </a>
          {!authDisabled && <SignOutRow onAfter={onClose} />}
        </div>
      </div>
    </MobileBottomSheet>
  )
}
