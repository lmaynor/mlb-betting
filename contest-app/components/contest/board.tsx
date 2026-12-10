'use client'
/**
 * The odds board:
 * - Row A (38px): Search icon button + deduplicated ET day-jump strip (All Dates, conditional Live, ET days).
 * - Row B (34px): Bowl Mania tier & conference filter strip (All, CFP, Power 4, Group of 6, Top 25, conferences).
 * - Sticky 32px column header (Matchup, Spread, Total, Money) pinned below Row A + Row B.
 * - Live/halftime pinned at top, upcoming grouped chronologically by round/ET day, settled games in collapsible Completed (n).
 */
import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { HorizontalPillStrip } from '@/components/ui/mobile-sheet'
import {
  applyBoardFilters,
  availableConferences,
  buildEtDays,
  etDayKey,
  etDayLabel,
  hasTop25Games,
  isCfpGame,
  type BoardTierFilter,
} from '@/lib/contest/bowl-filters'
import { fmtLineSigned } from '@/lib/contest/odds'
import { periodFirst } from '@/lib/contest/state'
import { gameClosed, makePick, samePick } from '@/lib/contest/slip'
import type { BoardGame, ContestRules, Market, Pick, Side } from '@/lib/contest/types'
import { useFmtPrice } from './odds-format'
import { ContestTeamLogo } from './team-logo'

const ROW_A_H = 38
const ROW_B_H = 34
const STRIP_TOTAL_H = ROW_A_H + ROW_B_H

const TH: React.CSSProperties = {
  fontSize: 11,
  fontWeight: 600,
  color: '#7d8596',
  background: '#11131a',
  height: 32,
  padding: '0 6px',
  borderBottom: '1px solid #1e2230',
  position: 'sticky',
  top: 72,
  zIndex: 10,
  textAlign: 'center',
  whiteSpace: 'nowrap',
}
const TD: React.CSSProperties = { padding: '8px 6px', borderBottom: '1px solid #1e2230', verticalAlign: 'middle' }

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
        gap: line ? 1 : 0,
        padding: '0 10px',
        position: 'relative',
        borderRadius: 6,
        cursor: off ? 'default' : 'pointer',
        lineHeight: 1.15,
        background: selected ? 'rgba(87, 242, 135, 0.12)' : '#171a24',
        border: `1px solid ${selected ? '#57f287' : '#1e2230'}`,
        color: off ? '#4b5469' : '#f3f4f6',
      }}
    >
      {line !== '' && (
        <span style={{ fontSize: 11, color: selected ? '#57f287' : off ? '#4b5469' : '#9ca3af' }}>{line}</span>
      )}
      <span style={{ fontSize: 13, fontWeight: 600, color: selected ? '#57f287' : undefined }}>{fmtPrice(price)}</span>
      {selected && (
        <svg aria-hidden="true" data-selected-mark width="10" height="10" viewBox="0 0 10 10" style={{ position: 'absolute', top: 4, right: 5, fontSize: 10, lineHeight: 1, pointerEvents: 'none' }}>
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
    const structured = st?.period != null && st?.clock != null
    const head = structured ? `Q${st.period} ${st.clock}` : (st ? periodFirst(st.detail) : 'In play')
    return (
      <div className="mono" style={{ ...base, color: '#9ca3af' }}>
        <span style={{ color: '#facc15', fontWeight: 600 }}>{head}</span>
        {st?.downDistance ? ` \u00b7 ${st.downDistance}` : ''}
        {st?.fieldPos ? ` \u00b7 ${st.fieldPos}` : ''}
        {st?.redZone ? ' \u00b7 Red zone' : ''}
        {reason ? <div style={{ color: '#7d8596' }}>{reason}</div> : null}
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
          const line = !pick
            ? ''
            : market === 'total'
              ? `${side === 'over' ? 'O' : 'U'} ${pick.line}`
              : market === 'spread'
                ? fmtLineSigned(pick.line)
                : ''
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

interface BoardSection {
  id: string
  dayKey: string
  label: string
  isCfp: boolean
  games: BoardGame[]
}

function groupBySection(games: readonly BoardGame[], prefix: string, trackDayAnchors: boolean): BoardSection[] {
  const sections: BoardSection[] = []
  const seenDays = new Set<string>()
  const sorted = [...games].sort((a, b) => Date.parse(a.commence) - Date.parse(b.commence))
  for (const g of sorted) {
    const dayKey = etDayKey(g.commence)
    const day = etDayLabel(g.commence)
    const cfp = isCfpGame(g)
    const roundTitle = cfp && !g.round.toLowerCase().includes('cfp') ? `CFP ${g.round}` : g.round
    const label = `${roundTitle} \u00b7 ${day}`
    const last = sections[sections.length - 1]
    if (last && last.label === label && last.dayKey === dayKey) {
      last.games.push(g)
    } else {
      let id = `${prefix}-${sections.length}`
      if (trackDayAnchors && dayKey && !seenDays.has(dayKey)) {
        seenDays.add(dayKey)
        id = `board-day-${dayKey}`
      } else if (prefix === 'live' && sections.length === 0) {
        id = 'board-live'
      }
      sections.push({ id, dayKey, label, isCfp: cfp, games: [g] })
    }
  }
  return sections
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
  const [searchOpen, setSearchOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [tier, setTier] = useState<BoardTierFilter>('all')
  const [conference, setConference] = useState<string | null>(null)
  const [selectedDay, setSelectedDay] = useState<string | null>(null)
  const [liveOnly, setLiveOnly] = useState(false)
  const [activeDayKey, setActiveDayKey] = useState<string | null>(null)
  const [completedToggle, setCompletedToggle] = useState<boolean | null>(null)
  const searchInputRef = useRef<HTMLInputElement>(null)

  const etDays = useMemo(() => buildEtDays(games), [games])
  const conferences = useMemo(() => availableConferences(games), [games])
  const showTop25 = useMemo(() => hasTop25Games(games), [games])
  const liveCount = useMemo(() => games.filter(g => g.status === 'live' || !!g.halftime?.open).length, [games])

  const hasFilterOrSearch = tier !== 'all' || conference !== null || query.trim() !== ''
  const hasAnyFilter = hasFilterOrSearch || selectedDay !== null || liveOnly

  const filtered = useMemo(
    () => applyBoardFilters(games, { day: selectedDay, liveOnly, tier, conference, query }),
    [games, selectedDay, liveOnly, tier, conference, query],
  )

  const liveGames = useMemo(() => filtered.filter(g => g.status === 'live' || !!g.halftime?.open), [filtered])
  const upcomingGames = useMemo(() => filtered.filter(g => g.status === 'scheduled' && !g.halftime?.open), [filtered])
  const completedGames = useMemo(() => filtered.filter(g => g.status === 'final' || g.status === 'void'), [filtered])

  const liveSections = useMemo(() => groupBySection(liveGames, 'live', false), [liveGames])
  const upcomingSections = useMemo(() => groupBySection(upcomingGames, 'sec', true), [upcomingGames])
  const completedSections = useMemo(() => groupBySection(completedGames, 'done', false), [completedGames])

  const completedExpanded = completedToggle !== null ? completedToggle : completedGames.length < 3

  useEffect(() => {
    if (searchOpen) searchInputRef.current?.focus()
  }, [searchOpen])

  const resetAllFilters = () => {
    setTier('all')
    setConference(null)
    setSelectedDay(null)
    setLiveOnly(false)
    setActiveDayKey(null)
    setQuery('')
    setSearchOpen(false)
  }

  const handleAllDates = () => {
    setSelectedDay(null)
    setLiveOnly(false)
    setActiveDayKey(null)
    if (!hasFilterOrSearch && typeof window !== 'undefined') {
      window.scrollTo({ top: 0, behavior: 'smooth' })
    }
  }

  const handleDayClick = (dayKey: string) => {
    setLiveOnly(false)
    if (hasFilterOrSearch) {
      setSelectedDay(prev => (prev === dayKey ? null : dayKey))
      setActiveDayKey(dayKey)
      return
    }
    setSelectedDay(null)
    setActiveDayKey(dayKey)
    const el = document.getElementById(`board-day-${dayKey}`)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const handleLiveClick = () => {
    if (hasFilterOrSearch) {
      setLiveOnly(prev => !prev)
      setSelectedDay(null)
      return
    }
    const el = document.getElementById('board-live')
    if (el) {
      setLiveOnly(false)
      el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    } else {
      setLiveOnly(prev => !prev)
      setSelectedDay(null)
    }
  }

  const activeFilterLabel = (() => {
    if (conference) return conference
    if (tier === 'cfp') return 'CFP'
    if (tier === 'power4') return 'Power 4'
    if (tier === 'group6') return 'Group of 6'
    if (tier === 'top25') return 'Top 25'
    return ''
  })()

  const selectedDayLabel = selectedDay ? etDays.find(d => d.key === selectedDay)?.label ?? selectedDay : ''

  const emptyMessage = (() => {
    const parts: string[] = ['No']
    if (liveOnly) parts.push('live')
    if (activeFilterLabel) parts.push(activeFilterLabel)
    parts.push('games')
    if (selectedDayLabel) parts.push(`on ${selectedDayLabel}`)
    if (query.trim()) parts.push(`matching "${query.trim()}"`)
    return `${parts.join(' ')}.`
  })()

  const thStyle: React.CSSProperties = { ...TH, top: stickyTop + STRIP_TOTAL_H }
  const scrollMarginTop = stickyTop + STRIP_TOTAL_H + 34

  const pillStyle = (active: boolean): React.CSSProperties => ({
    height: 30,
    padding: '0 10px',
    borderRadius: 6,
    border: `1px solid ${active ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
    background: active ? '#1b1f2b' : '#11131a',
    color: active ? '#ffffff' : '#9ca3af',
    fontSize: 12,
    fontWeight: active ? 600 : 500,
    whiteSpace: 'nowrap',
    flexShrink: 0,
    cursor: 'pointer',
  })

  const renderRows = (sec: BoardSection) => (
    <Fragment key={sec.id}>
      <tr id={sec.id} style={{ scrollMarginTop }}>
        <td
          colSpan={4}
          style={{
            padding: '10px 12px',
            fontSize: 14,
            fontWeight: 600,
            color: '#f3f4f6',
            background: '#171a24',
            borderBottom: '1px solid #1e2230',
            borderLeft: sec.isCfp ? '2px solid #57f287' : undefined,
          }}
        >
          {sec.label}
        </td>
      </tr>
      {sec.games.map(g => {
        const c = gameClosed(g, now, rules)
        const closedReason = c.reason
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
  )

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

      {/* Row A (38px): Search trigger + deduplicated ET date-jump strip (or expanded search input) */}
      <div
        style={{
          position: 'sticky',
          top: stickyTop,
          zIndex: 22,
          height: ROW_A_H,
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          background: '#090a0f',
          borderBottom: '1px solid #1e2230',
        }}
      >
        {searchOpen ? (
          <div className="flex items-center gap-1.5 w-full" style={{ height: 34 }}>
            <div
              className="flex items-center flex-1 min-w-0"
              style={{
                height: 34,
                background: '#11131a',
                border: '1px solid rgba(87, 242, 135, 0.45)',
                borderRadius: 6,
                padding: '0 8px',
              }}
            >
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true" style={{ color: '#7d8596', flexShrink: 0, marginRight: 6 }}>
                <circle cx="7" cy="7" r="4.75" stroke="currentColor" strokeWidth="1.5" />
                <path d="M10.75 10.75 14 14" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
              <input
                ref={searchInputRef}
                type="text"
                inputMode="search"
                autoComplete="off"
                placeholder="Search team, bowl, or conference..."
                aria-label="Search team, bowl, or conference"
                value={query}
                onChange={e => setQuery(e.target.value)}
                style={{
                  flex: 1,
                  minWidth: 0,
                  height: '100%',
                  background: 'transparent',
                  border: 'none',
                  outline: 'none',
                  color: '#f3f4f6',
                  fontSize: 13,
                }}
              />
            </div>
            <button
              type="button"
              aria-label="Close search"
              onClick={() => {
                setQuery('')
                setSearchOpen(false)
              }}
              className="contest-chip inline-flex items-center justify-center shrink-0"
              style={{
                width: 34,
                height: 34,
                background: '#11131a',
                border: '1px solid #1e2230',
                borderRadius: 6,
                color: '#9ca3af',
                fontSize: 15,
                cursor: 'pointer',
              }}
            >
              &times;
            </button>
          </div>
        ) : (
          <>
            <button
              type="button"
              aria-label="Search games"
              onClick={() => setSearchOpen(true)}
              className="contest-chip inline-flex items-center justify-center shrink-0"
              style={{
                width: 34,
                height: 34,
                background: '#11131a',
                border: `1px solid ${query.trim() ? '#57f287' : '#1e2230'}`,
                borderRadius: 6,
                color: query.trim() ? '#57f287' : '#9ca3af',
                cursor: 'pointer',
              }}
            >
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <circle cx="7" cy="7" r="4.75" stroke="currentColor" strokeWidth="1.5" />
                <path d="M10.75 10.75 14 14" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
            </button>
            <div className="min-w-0 flex-1">
              <HorizontalPillStrip
                gap={6}
                padding="0 12px"
                style={{
                  maskImage: 'linear-gradient(to right, transparent 0, black 12px, black calc(100% - 12px), transparent 100%)',
                  WebkitMaskImage: 'linear-gradient(to right, transparent 0, black 12px, black calc(100% - 12px), transparent 100%)',
                }}
              >
                <button
                  type="button"
                  onClick={handleAllDates}
                  className="contest-chip"
                  style={pillStyle(!selectedDay && !liveOnly && !activeDayKey)}
                >
                  All
                </button>
                {liveCount > 0 && (
                  <button
                    type="button"
                    onClick={handleLiveClick}
                    className="contest-chip inline-flex items-center gap-1.5"
                    style={pillStyle(liveOnly)}
                  >
                    <span
                      aria-hidden="true"
                      style={{ width: 6, height: 6, borderRadius: 999, background: '#57f287', display: 'inline-block', flexShrink: 0 }}
                    />
                    <span>Live ({liveCount})</span>
                  </button>
                )}
                {etDays.map(d => {
                  const active = selectedDay === d.key || (!selectedDay && !liveOnly && activeDayKey === d.key)
                  return (
                    <button
                      key={d.key}
                      type="button"
                      onClick={() => handleDayClick(d.key)}
                      className="contest-chip"
                      style={{
                        ...pillStyle(active),
                        border: `1px solid ${active ? '#57f287' : '#1e2230'}`,
                      }}
                    >
                      {d.label}
                    </button>
                  )
                })}
              </HorizontalPillStrip>
            </div>
          </>
        )}
      </div>

      {/* Row B (34px): Bowl Mania Tier & Conference Filter Strip */}
      <div
        style={{
          position: 'sticky',
          top: stickyTop + ROW_A_H,
          zIndex: 21,
          height: ROW_B_H,
          display: 'flex',
          alignItems: 'center',
          background: '#090a0f',
          borderBottom: '1px solid #1e2230',
        }}
      >
        <HorizontalPillStrip
          gap={6}
          padding="0 12px"
          style={{
            maskImage: 'linear-gradient(to right, transparent 0, black 12px, black calc(100% - 12px), transparent 100%)',
            WebkitMaskImage: 'linear-gradient(to right, transparent 0, black 12px, black calc(100% - 12px), transparent 100%)',
          }}
        >
          <button
            type="button"
            onClick={() => {
              setTier('all')
              setConference(null)
            }}
            className="contest-chip"
            style={pillStyle(tier === 'all' && !conference)}
          >
            All
          </button>
          {(
            [
              { id: 'cfp', label: 'CFP' },
              { id: 'power4', label: 'Power 4' },
              { id: 'group6', label: 'Group of 6' },
              ...(showTop25 ? [{ id: 'top25' as const, label: 'Top 25' }] : []),
            ] as { id: BoardTierFilter; label: string }[]
          ).map(item => {
            const active = tier === item.id && !conference
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setConference(null)
                  setTier(prev => (prev === item.id ? 'all' : item.id))
                }}
                className="contest-chip"
                style={pillStyle(active)}
              >
                {item.label}
              </button>
            )
          })}
          {conferences.map(conf => {
            const active = conference === conf
            return (
              <button
                key={conf}
                type="button"
                onClick={() => {
                  setTier('all')
                  setConference(prev => (prev === conf ? null : conf))
                }}
                className="contest-chip"
                style={pillStyle(active)}
              >
                {conf}
              </button>
            )
          })}
        </HorizontalPillStrip>
      </div>

      {/* Inline filter feedback line */}
      {hasAnyFilter && (
        <div
          className="mono flex items-center justify-between px-1 py-1.5"
          style={{ fontSize: 11, color: '#7d8596' }}
        >
          <span>
            Showing {filtered.length} of {games.length} games
          </span>
          <button
            type="button"
            onClick={resetAllFilters}
            className="contest-link"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#57f287',
              fontSize: 11,
              fontWeight: 600,
              cursor: 'pointer',
              padding: '2px 4px',
            }}
          >
            Reset
          </button>
        </div>
      )}

      {filtered.length === 0 ? (
        <div
          className="flex items-center justify-between gap-3 mt-1"
          style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '12px', fontSize: 13, color: '#9ca3af' }}
        >
          <span className="truncate">{emptyMessage}</span>
          <button
            type="button"
            onClick={resetAllFilters}
            className="contest-chip shrink-0"
            style={{
              height: 30,
              padding: '0 10px',
              borderRadius: 6,
              border: '1px solid #1e2230',
              background: '#171a24',
              color: '#57f287',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Clear filters
          </button>
        </div>
      ) : (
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
              {liveSections.map(renderRows)}
              {upcomingSections.map(renderRows)}
              {completedGames.length > 0 && (
                <Fragment>
                  <tr>
                    <td
                      colSpan={4}
                      style={{
                        padding: 0,
                        background: '#11131a',
                        borderBottom: completedExpanded ? '1px solid #1e2230' : 'none',
                      }}
                    >
                      <button
                        type="button"
                        aria-expanded={completedExpanded}
                        onClick={() => setCompletedToggle(!completedExpanded)}
                        className="flex items-center justify-between w-full"
                        style={{
                          padding: '10px 12px',
                          background: '#171a24',
                          border: 'none',
                          color: '#9ca3af',
                          fontSize: 13,
                          fontWeight: 600,
                          cursor: 'pointer',
                        }}
                      >
                        <span>Completed ({completedGames.length})</span>
                        <span
                          aria-hidden="true"
                          className="mono"
                          style={{
                            fontSize: 15,
                            color: '#7d8596',
                            transform: completedExpanded ? 'rotate(90deg)' : 'rotate(0deg)',
                            transition: 'transform 150ms ease',
                            display: 'inline-block',
                          }}
                        >
                          {'\u203a'}
                        </span>
                      </button>
                    </td>
                  </tr>
                  {completedExpanded && completedSections.map(renderRows)}
                </Fragment>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
