'use client'
/**
 * Collapsible Bankroll over time chart (Ruling Section 5):
 * Pinned at the top of My Bets, 140px tall on phones, 1px line against #1e2230 dashed baseline.
 */
import { useState } from 'react'
import { fmtMoney } from '@/lib/contest/odds'

export interface HistoryPoint { ts: string; cents: number }
const W = 560, H = 140, PAD = 8

export function BankrollChart({ points, start }: { points: HistoryPoint[]; start: number }) {
  const [collapsed, setCollapsed] = useState(false)
  if (points.length < 2) return null
  const vals = points.map(p => p.cents)
  const lo = Math.min(...vals, start), hi = Math.max(...vals, start)
  const span = Math.max(hi - lo, 1)
  const x = (i: number) => PAD + (i * (W - 2 * PAD)) / (points.length - 1)
  const y = (v: number) => H - PAD - ((v - lo) * (H - 2 * PAD)) / span
  const last = points[points.length - 1].cents
  const tone = last >= start ? '#57f287' : '#ef4444'

  return (
    <section aria-label="Bankroll history" style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, marginBottom: 10 }}>
      <button
        type="button"
        aria-expanded={!collapsed}
        onClick={() => setCollapsed(c => !c)}
        className="w-full flex items-center justify-between px-3"
        style={{ minHeight: 44, background: 'transparent', border: 'none', color: '#f3f4f6', cursor: 'pointer', fontSize: 13, fontWeight: 600 }}
      >
        <span>Bankroll history</span>
        <span className="mono" style={{ fontSize: 12, color: tone }}>{fmtMoney(last)} ({collapsed ? 'Show' : 'Hide'})</span>
      </button>
      {!collapsed && (
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2" style={{ padding: '0 12px 12px', borderTop: '1px solid #1e2230' }}>
          <svg role="img" aria-label={`Bankroll over ${points.length} changes, from ${fmtMoney(points[0].cents)} to ${fmtMoney(last)}`} viewBox={`0 0 ${W} ${H}`} style={{ flex: '1 1 320px', maxWidth: 560, height: 140, marginTop: 8 }}>
            <line x1={PAD} x2={W - PAD} y1={y(start)} y2={y(start)} stroke="#1e2230" strokeWidth="1" strokeDasharray="4 4" />
            <polyline points={points.map((p, i) => `${x(i)},${y(p.cents)}`).join(' ')} fill="none" stroke={tone} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
            <circle cx={x(points.length - 1)} cy={y(last)} r="3" fill={tone} />
          </svg>
          <dl className="mono" style={{ margin: 0, display: 'grid', gridTemplateColumns: 'auto auto', columnGap: 16, rowGap: 4, fontSize: 12 }}>
            <dt style={{ color: '#7d8596' }}>Start</dt><dd style={{ margin: 0, textAlign: 'right' }}>{fmtMoney(start)}</dd>
            <dt style={{ color: '#7d8596' }}>Peak</dt><dd style={{ margin: 0, textAlign: 'right' }}>{fmtMoney(Math.max(...vals))}</dd>
            <dt style={{ color: '#7d8596' }}>Low</dt><dd style={{ margin: 0, textAlign: 'right' }}>{fmtMoney(Math.min(...vals))}</dd>
            <dt style={{ color: '#7d8596' }}>Now</dt><dd style={{ margin: 0, textAlign: 'right', color: tone }}>{fmtMoney(last)}</dd>
          </dl>
        </div>
      )}
    </section>
  )
}
