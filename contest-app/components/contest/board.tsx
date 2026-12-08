'use client'
/**
 * The odds board (Ruling Section 3):
 * - Horizontal scrollable section anchor jump strip (44px) above the table.
 * - Sticky 32px column header (Matchup, Spread, Total, Money) pinned at top: 52px under the standing strip.
 * - Hairline-divided 4-column table, Plus Jakarta Sans 14px semibold section headings (no mono eyebrows).
 * - Live rows: amber period-and-clock line, possession dot (no pulse, no LIVE badge), 40% opacity disabled odds
 *   except during active halftime straight window.
 */
import { Fragment, useEffect, useState } from 'react'
import { HorizontalPillStrip } from '@/components/ui/mobile-sheet'
import { fmtLineSigned } from '@/lib/contest/odds'
import { filterGames } from '@/lib/contest/search'
import { periodFirst } from '@/lib/contest/state'
import { gameClosed, makePick, samePick } from '@/lib/contest/slip'
import type { BoardGame, ContestRules, Market, Pick, Side } from '@/lib/contest/types'
import { useFmtPrice } from './odds-format'
import { ContestTeamLogo } from './team-logo'

const TH: React.CSSProperties = {
  fontSize: 11,
  fontWeight: 600,
  color: '#7d8596',
  background: '#11131a',
  height: 32,
  padding: '0 6px',
  borderBottom: '1px solid #1e2230',
  position: 'sticky',
  top: 52,
  zIndex: 10,
  textAlign: 'center',
  whiteSpace: 'nowrap',
}
const TD: React.CSSProperties = { padding: '8px 6px', borderBottom: '1px solid #1e2230', verticalAlign: 'middle' }

const dayLabel = (iso: string) => new Date(iso).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'America/New_York' }).replace(',', '')
const timeLabel = (iso: string) => new Date(iso).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', timeZone: 'America/New_York' })

function OddsButton({
  pick,
  line,
  price,
  selected,
  disabled,
  label,
  onToggle,
}: {
  pick: Pick | null
  line: string
  price: number | null
  selected: boolean
  disabled: boolean
  label: string
  onToggle: (p: Pick) => void
}) {
  const off = disabled || !pick
  const fmtPrice = useFmtPrice()
  return (
    <button
      type="button"
      disabled={off}
      aria-pressed={selected}
      aria-label={label}
      onClick={() => pick && onToggle(pick)}
      className="mono contest-odds"
      style={{
        width: '100%',
        minWidth: 0,
        height: 44,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 1,
        position: 'relative',
        borderRadius: 6,
        cursor: off ? 'default' : 'pointer',
        lineHeight: 1.15,
        background: selected ? 'var(--win-wash)' : '#171a24',
        border: `1px solid ${selected ? 'var(--signal)' : '#1e2230'}`,
        color: off ? '#4b5469' : '#f3f4f6',
      }}
    >
      <span style={{ fontSize: 11, color: selected ? 'var(--signal)' : off ? '#4b5469' : '#9ca3af' }}>{line || '\u00a0'}</span>
      <span style={{ fontSize: 13, fontWeight: 600, color: selected ? 'var(--signal)' : undefined }}>{fmtPrice(price)}</span>
      {selected && (
        <svg aria-hidden="true" data-selected-mark width="10" height="10" viewBox="0 0 10 10" style={{ position: 'absolute', top: 4, right: 4 }}>
          <path d="M2 5.2 4.1 7.3 8 3" fill="none" stroke="#57f287" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  )
}

function Team({ g, side }: { g: BoardGame; side: 'away' | 'home' }) {
  const t = g[side]
  const st = g.state
  const score = st ? (side === 'home' ? st.homeScore : st.awayScore) : null
  const other = st ? (side === 'home' ? st.awayScore : st.homeScore) : null
  const trailingFinal = g.status === 'final' && score != null && other != null && score < other
  return (
    <div className="flex items-center gap-1.5 min-w-0" style={{ height: 38 }}>
      <ContestTeamLogo team={t} size={18} />
      <span className="min-w-0 truncate" style={{ fontSize: 13, fontWeight: 600, color: '#f3f4f6' }}>
        {t.rank ? <span className="mono" style={{ fontSize: 10, color: '#7d8596', marginRight: 4 }}>{t.rank}</span> : null}
        <span className="min-[480px]:hidden">{t.abbr}</span>
        <span className="hidden min-[480px]:inline">{t.name}</span>
      </span>
      {st?.possession === side && (
        <svg role="img" aria-label={`${t.name} has the ball`} data-possession width="6" height="6" viewBox="0 0 6 6" style={{ flex: '0 0 auto' }}>
          <circle cx="3" cy="3" r="3" fill="#57f287" />
        </svg>
      )}
      {score != null && (
        <span className="mono ml-auto flex-none" aria-label={`${t.name} score`} style={{ fontSize: 16, fontWeight: 700, paddingLeft: 6, color: trailingFinal ? '#7d8596' : '#f3f4f6' }}>
          {score}
        </span>
      )}
    </div>
  )
}

function StateLine({ g, closed, reason, eliminated }: { g: BoardGame; closed: boolean; reason: string; eliminated?: boolean }) {
  const st = g.state
  const base: React.CSSProperties = { fontSize: 11, marginTop: 4, lineHeight: 1.35 }
  if (g.halftime?.open) return <div className="mono" style={{ ...base, color: 'var(--signal)' }}>Halftime &middot; Straight only</div>
  if (g.status === 'live') {
    return (
      <div className="mono" style={{ ...base, color: '#9ca3af' }}>
        <span style={{ color: '#facc15', fontWeight: 600 }}>{st ? periodFirst(st.detail) : 'In play'}</span>
        {st?.downDistance ? ` \u00b7 ${st.downDistance}` : ''}
        {st?.redZone ? ' \u00b7 Red zone' : ''}
        <div style={{ color: '#7d8596' }}>{reason || 'Closed at kickoff'}</div>
      </div>
    )
  }
  if (g.status === 'void') return <div className="mono" style={{ ...base, color: '#facc15' }}>Postponed &middot; Bets refunded</div>
  if (g.status === 'final') return <div className="mono" style={{ ...base, color: '#7d8596' }}>{st?.detail ?? 'Final'}</div>
  if (eliminated) return <div className="mono" style={{ ...base, color: '#7d8596' }}>Eliminated</div>
  return <div className="mono" style={{ ...base, color: closed ? '#facc15' : '#7d8596' }}>{closed ? reason : `${timeLabel(g.commence)} ET`}</div>
}

function Cell({
  g,
  market,
  picks,
  now,
  rules,
  eliminated,
  readOnly,
  onToggle,
}: {
  g: BoardGame
  market: Market
  picks: Pick[]
  now: number
  rules: ContestRules
  eliminated?: boolean
  readOnly?: boolean
  onToggle: (p: Pick) => void
}) {
  const fmtPrice = useFmtPrice()
  const c = gameClosed(g, now, rules)
  const halftimeMlOff = g.halftime?.open && market === 'ml'
  const closed = c.closed || !!eliminated || !!halftimeMlOff
  const disabled = closed || !!readOnly
  const sides: [Side, Side] = market === 'total' ? ['over', 'under'] : ['away', 'home']
  const q = market === 'spread' ? g.spread : market === 'total' ? g.total : g.ml
  return (
    <td style={{ ...TD, opacity: closed ? 0.35 : 1 }}>
      <div className="grid gap-1">
        {sides.map(side => {
          const pick = q ? makePick(g, market, side) : null
          const line = !pick ? '' : market === 'total' ? `${side === 'over' ? 'O' : 'U'} ${pick.line}` : market === 'spread' ? fmtLineSigned(pick.line) : 'ML'
          const who = side === 'over' ? 'Over' : side === 'under' ? 'Under' : g[side].name
          return (
            <OddsButton
              key={side}
              pick={pick}
              line={line}
              price={pick?.price ?? null}
              disabled={disabled}
              selected={!!pick && picks.some(p => samePick(p, pick))}
              onToggle={onToggle}
              label={`${who} ${market === 'ml' ? 'moneyline' : `${market} ${line}`} ${fmtPrice(pick?.price)}`.replace(/\s+/g, ' ').trim()}
            />
          )
        })}
      </div>
    </td>
  )
}

export function Board({
  games,
  picks,
  now,
  rules,
  eliminated = false,
  readOnly = false,
  stickyTop = 44,
  onToggle,
}: {
  games: BoardGame[]
  picks: Pick[]
  now: number
  rules: ContestRules
  eliminated?: boolean
  readOnly?: boolean
  stickyTop?: number
  onToggle: (p: Pick) => void
}) {
  const [query, setQuery] = useState('')
  const visible = filterGames(games, query)

  const sections: { id: string; chip: string; label: string; games: BoardGame[] }[] = []
  const ordered = [...visible].sort((a, b) => Number(a.status !== 'scheduled') - Number(b.status !== 'scheduled') || Date.parse(a.commence) - Date.parse(b.commence))
  for (const g of ordered) {
    const day = dayLabel(g.commence)
    const label = `${g.round} \u00b7 ${day}`
    const last = sections[sections.length - 1]
    if (last && last.label === label) {
      last.games.push(g)
    } else {
      const id = `board-sec-${sections.length}`
      sections.push({ id, chip: day, label, games: [g] })
    }
  }

  const [activeId, setActiveId] = useState<string>(() => sections[0]?.id ?? '')
  const sectionIdsKey = sections.map(s => s.id).join(',')

  useEffect(() => {
    if (sections.length <= 1) return
    setActiveId(prev => (sections.some(s => s.id === prev) ? prev : sections[0]?.id ?? ''))
    const els = sections.map(s => document.getElementById(s.id)).filter((el): el is HTMLElement => el !== null)
    if (els.length === 0 || typeof IntersectionObserver === 'undefined') return
    const obs = new IntersectionObserver(
      entries => {
        const visible = entries.filter(e => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
        if (visible[0]?.target?.id) setActiveId(visible[0].target.id)
      },
      { rootMargin: `-${stickyTop + 76}px 0px -65% 0px`, threshold: 0 },
    )
    for (const el of els) obs.observe(el)
    return () => obs.disconnect()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sectionIdsKey, stickyTop])

  const hasStrip = sections.length > 1
  const thStyle: React.CSSProperties = { ...TH, top: stickyTop + (hasStrip ? 40 : 0) }

  const jumpTo = (id: string) => {
    setActiveId(id)
    const el = document.getElementById(id)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div>
      {eliminated && (
        <div
          role="status"
          className="mb-2"
          style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 6, padding: '8px 12px', fontSize: 12, color: '#9ca3af' }}
        >
          No available funds to wager
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
        <input
          type="text"
          inputMode="search"
          autoComplete="off"
          placeholder="Search teams or conferences"
          aria-label="Search teams or conferences"
          value={query}
          onChange={e => setQuery(e.target.value)}
          style={{
            flex: 1,
            minWidth: 0,
            height: 44,
            fontSize: 16,
            background: '#171a24',
            border: '1px solid #1e2230',
            borderRadius: 6,
            color: '#f3f4f6',
            padding: '0 12px',
          }}
        />
        {query.length > 0 && (
          <button
            type="button"
            aria-label="Clear search"
            onClick={() => setQuery('')}
            style={{
              height: 44,
              padding: '0 14px',
              background: '#11131a',
              border: '1px solid #1e2230',
              borderRadius: 6,
              color: '#f3f4f6',
              fontSize: 13,
              fontWeight: 600,
              flexShrink: 0,
            }}
          >
            Clear
          </button>
        )}
      </div>

      {query.trim().length > 0 && visible.length === 0 ? (
        <div style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '16px 12px', fontSize: 13, color: '#9ca3af' }}>
          No games match that search.
        </div>
      ) : (
        <>
          {hasStrip && (
            <div
              style={{
                position: 'sticky',
                top: stickyTop,
                zIndex: 20,
                height: 40,
                display: 'flex',
                alignItems: 'center',
                background: '#090a0f',
                borderBottom: '1px solid #1e2230',
              }}
            >
              <HorizontalPillStrip gap={6} padding="0 2px">
                {sections.map(s => {
                  const active = activeId === s.id
                  return (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => jumpTo(s.id)}
                      className="contest-chip"
                      style={{
                        height: 30,
                        padding: '0 10px',
                        borderRadius: 6,
                        border: `1px solid ${active ? '#57f287' : '#1e2230'}`,
                        background: active ? '#171a24' : '#11131a',
                        color: active ? '#f3f4f6' : '#9ca3af',
                        fontSize: 12,
                        fontWeight: active ? 600 : 500,
                        whiteSpace: 'nowrap',
                        flexShrink: 0,
                      }}
                    >
                      {s.chip}
                    </button>
                  )
                })}
              </HorizontalPillStrip>
            </div>
          )}

          <div style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8 }}>
            <table style={{ width: '100%', borderCollapse: 'separate', borderSpacing: 0, tableLayout: 'fixed' }} aria-label="Odds board">
              <colgroup>
                <col />
                <col className="contest-col" />
                <col className="contest-col" />
                <col className="contest-col" />
              </colgroup>
              <thead>
                <tr>
                  <th scope="col" style={{ ...thStyle, textAlign: 'left', paddingLeft: 12, borderTopLeftRadius: 8 }}>Matchup</th>
                  <th scope="col" style={thStyle}>Spread</th>
                  <th scope="col" style={thStyle}>Total</th>
                  <th scope="col" style={{ ...thStyle, borderTopRightRadius: 8 }}>Money</th>
                </tr>
              </thead>
              <tbody>
                {sections.map(s => (
                  <Fragment key={s.id}>
                    <tr id={s.id} style={{ scrollMarginTop: stickyTop + (hasStrip ? 76 : 36) }}>
                      <td colSpan={4} style={{ padding: '10px 12px', fontSize: 14, fontWeight: 600, color: '#f3f4f6', background: '#171a24', borderBottom: '1px solid #1e2230' }}>
                        {s.label}
                      </td>
                    </tr>
                    {s.games.map(g => {
                      const c = gameClosed(g, now, rules)
                      const closedReason = g.status === 'live' ? 'Closed at kickoff' : c.reason
                      return (
                        <tr key={g.id} data-game={g.id} className="contest-row">
                          <td style={{ ...TD, paddingLeft: 12 }}>
                            <div className="grid gap-1">
                              <Team g={g} side="away" />
                              <Team g={g} side="home" />
                            </div>
                            <StateLine g={g} closed={c.closed} reason={closedReason} eliminated={eliminated} />
                          </td>
                          {(['spread', 'total', 'ml'] as const).map(m => (
                            <Cell key={m} g={g} market={m} picks={picks} now={now} rules={rules} eliminated={eliminated} readOnly={readOnly} onToggle={onToggle} />
                          ))}
                        </tr>
                      )
                    })}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
