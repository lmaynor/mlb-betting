'use client'
/**
 * Standings (Web UI Ruling Section 5, Reconciliation items 11 & 20):
 * - Single hairline-divided table.
 * - < 768px: 4 columns only — Rank (44px, T-n for ties), Player (flex, you pill + OUT badge),
 *   Bankroll (84px mono with signed delta stacked underneath in 11px mono), W-L-P (64px mono).
 * - >= 768px: Delta and At risk promote into their own columns.
 * - Post-final archive: champion row highlighted in #57f287.
 */
import { fmtMoney } from '@/lib/contest/odds'
import type { LeaderRow } from '@/lib/contest/types'

const TH: React.CSSProperties = {
  fontSize: 11,
  fontWeight: 600,
  color: '#7d8596',
  background: '#11131a',
  padding: '9px 10px',
  borderBottom: '1px solid #1e2230',
  position: 'sticky',
  top: 0,
  textAlign: 'left',
  whiteSpace: 'nowrap',
}
const TD: React.CSSProperties = { fontSize: 13, color: '#f3f4f6', padding: '10px 10px', borderBottom: '1px solid #1e2230' }

export function Leaderboard({ rows, start, archived = false }: { rows: LeaderRow[]; start: number; archived?: boolean }) {
  const ordered = [...rows].sort((a, b) => Number(a.status === 'eliminated') - Number(b.status === 'eliminated') || a.rank - b.rank)
  return (
    <div style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, overflow: 'hidden' }}>
      <table style={{ width: '100%', borderCollapse: 'separate', borderSpacing: 0 }} aria-label="Standings">
        <thead>
          <tr>
            <th style={{ ...TH, width: 44 }}>Rank</th>
            <th style={TH}>Player</th>
            <th style={{ ...TH, textAlign: 'right', width: 84 }}>Bankroll</th>
            <th className="hidden md:table-cell" style={{ ...TH, textAlign: 'right', width: 72 }}>Delta</th>
            <th className="hidden md:table-cell" style={{ ...TH, textAlign: 'right' }}>At risk</th>
            <th style={{ ...TH, textAlign: 'right', width: 64 }}>W-L-P</th>
          </tr>
        </thead>
        <tbody>
          {ordered.map(r => {
            const out = r.status === 'eliminated'
            const delta = r.bankrollCents - start
            const isChampion = archived && r.rank === 1 && !out
            const highlight = isChampion || !!r.mine
            return (
              <tr
                key={r.name}
                className="contest-row"
                data-mine={r.mine ? 'true' : undefined}
                data-champion={isChampion ? 'true' : undefined}
                style={{
                  opacity: out ? 0.5 : 1,
                  background: isChampion ? 'rgba(87, 242, 135, 0.08)' : r.mine ? '#13171f' : undefined,
                }}
              >
                <td
                  className="mono"
                  style={{
                    ...TD,
                    color: isChampion ? '#57f287' : '#7d8596',
                    fontWeight: isChampion ? 700 : 400,
                    borderLeft: `3px solid ${highlight ? '#57f287' : 'transparent'}`,
                  }}
                >
                  {r.tied ? `T-${r.rank}` : `#${r.rank}`}
                </td>
                <td style={TD}>
                  <div className="flex items-center flex-wrap gap-1.5">
                    <span style={{ fontWeight: isChampion ? 700 : 500 }}>{r.name}</span>
                    {r.mine && (
                      <span className="mono" style={{ fontSize: 11, color: '#57f287', border: '1px solid #57f287', borderRadius: 4, padding: '0 4px' }}>
                        you
                      </span>
                    )}
                    {out && (
                      <span className="mono" style={{ fontSize: 11, color: '#ef4444', border: '1px solid #ef4444', borderRadius: 4, padding: '0 4px' }}>
                        OUT
                      </span>
                    )}
                  </div>
                </td>
                <td className="mono" style={{ ...TD, textAlign: 'right', fontWeight: 600 }}>
                  <div>{fmtMoney(r.bankrollCents)}</div>
                  <div className="mono md:hidden" style={{ fontSize: 11, fontWeight: 400, color: delta >= 0 ? '#57f287' : '#ef4444' }}>
                    {fmtMoney(delta, { sign: true })}
                  </div>
                </td>
                <td className="mono hidden md:table-cell" style={{ ...TD, textAlign: 'right', color: delta >= 0 ? '#57f287' : '#ef4444' }}>
                  {fmtMoney(delta, { sign: true })}
                </td>
                <td className="mono hidden md:table-cell" style={{ ...TD, textAlign: 'right', color: '#9ca3af' }}>
                  {r.openRiskCents ? fmtMoney(r.openRiskCents) : '--'}
                </td>
                <td className="mono" style={{ ...TD, textAlign: 'right', color: '#9ca3af' }}>
                  {r.won}-{r.lost}-{r.pushed}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
