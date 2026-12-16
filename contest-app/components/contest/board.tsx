'use client'
/**
 * The odds board:
 * - Row A (38px): Search icon button + deduplicated ET day-jump strip (All Dates, conditional Live, ET days).
 * - Row B (34px): Bowl Mania tier & conference filter strip (All, CFP, Power 4, Group of 6, Top 25, conferences).
 * - Sticky 32px column header (Matchup, Spread, Total, Money) pinned below Row A + Row B.
 * - Live/halftime pinned at top, upcoming grouped chronologically by round/ET day, settled games in collapsible Completed (n).
 */
import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { MobileBottomSheet } from '@/components/ui/mobile-sheet'
import {
  applyBoardFilters,
  conferenceCounts,
  daySummaries,
  etDayKey,
  etDayLabel,
  hasTop25Games,
  isCfpGame,
  sectionLabel,
  type BoardTierFilter,
} from '@/lib/contest/bowl-filters'
import { ladderRows, type LadderSide } from '@/lib/contest/ladder'
import { fmtLineSigned } from '@/lib/contest/odds'
import { periodFirst } from '@/lib/contest/state'
import { gameClosed, makePick, sameSelection } from '@/lib/contest/slip'
import type { BoardGame, ContestRules, Market, Pick, Side } from '@/lib/contest/types'
import { useFmtPrice } from './odds-format'
import { ContestTeamLogo } from './team-logo'

const STRIP_TOTAL_H = 44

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
    <div className="flex items-center gap-1.5 min-w-0" style={{ height: 44 }}>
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
    const head = structured ? `Q${st.period} ${st.clock}` : (st ? periodFirst(st.detail) : `${timeLabel(g.commence)} ET`)   // no state blob: never claim "In play" (owner rule 2026-12-12, as amended)
    const dd = st?.downDistance?.trim() || null
    const fp = st?.fieldPos?.trim() || null
    // Dedupe: when the down-and-distance text already ends "at <yard line>", the separate yard-line token repeats it.
    const showFieldPos = !!fp && !(dd && dd.includes(`at ${fp}`))
    const situation = dd ? (showFieldPos ? `${dd} \u00b7 ${fp}` : dd) : showFieldPos ? fp : null
    return (
      <div className="mono" style={{ ...base, color: '#9ca3af' }}>
        <span style={{ color: '#facc15', fontWeight: 600 }}>{head}</span>
        {st?.redZone ? ' \u00b7 Red zone' : ''}
        {situation ? <div>{situation}</div> : null}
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
    <td style={{ ...TD, verticalAlign: 'top', opacity: closed ? 0.35 : 1 }}>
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
              selected={!!pick && picks.some(p => sameSelection(p, pick))}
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
    const label = sectionLabel(g.round, day)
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
  onAltToggle,
}: {
  games: BoardGame[]
  picks: Pick[]
  now: number
  rules: ContestRules
  eliminated?: boolean
  readOnly?: boolean
  stickyTop?: number
  onToggle: (p: Pick) => void
  onAltToggle?: (p: Pick) => void
}) {
  const fmtPrice = useFmtPrice()
  const [searchOpen, setSearchOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [tier, setTier] = useState<BoardTierFilter>('all')
  const [conference, setConference] = useState<string | null>(null)
  const [selectedDay, setSelectedDay] = useState<string | null>(null)
  const [liveOnly, setLiveOnly] = useState(false)
  const [unbetOnly, setUnbetOnly] = useState(false)
  const [dateSheetOpen, setDateSheetOpen] = useState(false)
  const [filterSheetOpen, setFilterSheetOpen] = useState(false)
  const [draftTier, setDraftTier] = useState<BoardTierFilter>('all')
  const [draftConference, setDraftConference] = useState<string | null>(null)
  const [draftUnbet, setDraftUnbet] = useState(false)
  const [expandedGameId, setExpandedGameId] = useState<number | null>(null)
  const [ladderMarket, setLadderMarket] = useState<'spread' | 'total'>('spread')
  const [completedToggle, setCompletedToggle] = useState<boolean | null>(null)
  const searchInputRef = useRef<HTMLInputElement>(null)

  const days = useMemo(() => daySummaries(games), [games])
  const confCounts = useMemo(() => conferenceCounts(games), [games])
  const showTop25 = useMemo(() => hasTop25Games(games), [games])
  const liveCount = useMemo(() => games.filter(g => g.status === 'live' || !!g.halftime?.open).length, [games])
  const pickedGameIds = useMemo(() => new Set(picks.map(p => p.gameId)), [picks])

  const hasAnyFilter =
    selectedDay !== null ||
    liveOnly ||
    tier !== 'all' ||
    conference !== null ||
    unbetOnly ||
    query.trim() !== ''

  const filtered = useMemo(
    () =>
      applyBoardFilters(games, {
        day: selectedDay,
        liveOnly,
        tier,
        conference,
        query,
        unbetOnly,
        pickedGameIds,
      }),
    [games, selectedDay, liveOnly, tier, conference, query, unbetOnly, pickedGameIds],
  )

  const draftCount = useMemo(
    () =>
      applyBoardFilters(games, {
        day: selectedDay,
        liveOnly,
        tier: draftTier,
        conference: draftConference,
        unbetOnly: draftUnbet,
        pickedGameIds,
        query,
      }).length,
    [games, selectedDay, liveOnly, draftTier, draftConference, draftUnbet, pickedGameIds, query],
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
    setUnbetOnly(false)
    setQuery('')
    setSearchOpen(false)
  }

  const openFilterSheet = () => {
    setDraftTier(tier)
    setDraftConference(conference)
    setDraftUnbet(unbetOnly)
    setFilterSheetOpen(true)
  }

  const activeFilterSummary = (() => {
    if (conference) {
      const found = confCounts.find(c => c.name === conference)
      return found ? `${conference} (${found.count})` : conference
    }
    if (tier === 'cfp') return 'CFP'
    if (tier === 'power4') return 'Power 4'
    if (tier === 'group6') return 'Group of 6'
    if (tier === 'top25') return 'Top 25'
    if (unbetOnly) return 'Unbet only'
    return ''
  })()

  const selectedDayLabel = selectedDay ? days.find(d => d.key === selectedDay)?.label ?? selectedDay : ''
  const datesLabel = selectedDayLabel || (liveOnly ? 'Live' : 'All Dates')

  const emptyMessage = (() => {
    const parts: string[] = ['No']
    if (liveOnly) parts.push('live')
    if (conference) parts.push(conference)
    else if (tier === 'cfp') parts.push('CFP')
    else if (tier === 'power4') parts.push('Power 4')
    else if (tier === 'group6') parts.push('Group of 6')
    else if (tier === 'top25') parts.push('Top 25')
    if (unbetOnly) parts.push('unbet')
    parts.push('games')
    if (selectedDayLabel) parts.push(`on ${selectedDayLabel}`)
    if (query.trim()) parts.push(`matching "${query.trim()}"`)
    return `${parts.join(' ')}.`
  })()

  const thStyle: React.CSSProperties = { ...TH, top: stickyTop + STRIP_TOTAL_H }
  const scrollMarginTop = stickyTop + STRIP_TOTAL_H + 34

  const toggleExpandGame = (g: BoardGame) => {
    if (expandedGameId === g.id) {
      setExpandedGameId(null)
      return
    }
    setExpandedGameId(g.id)
    setLadderMarket(g.spread ? 'spread' : 'total')
  }

  const renderLadderRung = (g: BoardGame, market: 'spread' | 'total', side: LadderSide | null) => {
    if (!side) return <div />
    const selected = picks.some(
      p => p.gameId === g.id && p.market === market && p.side === side.side && p.line === side.line,
    )
    const lineText =
      market === 'spread'
        ? fmtLineSigned(side.line)
        : `${side.side === 'over' ? 'O' : 'U'} ${side.line}`
    const pick: Pick = {
      gameId: g.id,
      market,
      side: side.side,
      line: side.line,
      price: side.price,
    }
    const handler = onAltToggle ?? onToggle
    return (
      <button
        type="button"
        aria-pressed={selected}
        onClick={() => handler(pick)}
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
          padding: '0 10px',
          position: 'relative',
          borderRadius: 6,
          cursor: 'pointer',
          lineHeight: 1.15,
          background: selected ? 'rgba(87, 242, 135, 0.12)' : '#171a24',
          border: `1px solid ${selected ? '#57f287' : '#1e2230'}`,
          color: '#f3f4f6',
        }}
      >
        <span style={{ fontSize: 11, color: selected ? '#57f287' : '#9ca3af' }}>{lineText}</span>
        <span style={{ fontSize: 13, fontWeight: 600, color: selected ? '#57f287' : undefined }}>{fmtPrice(side.price)}</span>
        {selected && (
          <svg aria-hidden="true" data-selected-mark width="10" height="10" viewBox="0 0 10 10" style={{ position: 'absolute', top: 4, right: 5, fontSize: 10, lineHeight: 1, pointerEvents: 'none' }}>
            <path d="M2 5.2 4.1 7.3 8 3" fill="none" stroke="#57f287" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </button>
    )
  }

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
        const canAlt = !readOnly && !eliminated && rules.altLinesEnabled && !gameClosed(g, now, rules).closed && Boolean(g.spread || g.total)
        const isExpanded = canAlt && expandedGameId === g.id
        const spreadRows = isExpanded && g.spread ? ladderRows(g, 'spread', rules) : []
        const totalRows = isExpanded && g.total ? ladderRows(g, 'total', rules) : []
        const activeMarket: 'spread' | 'total' =
          ladderMarket === 'spread'
            ? spreadRows.length > 0
              ? 'spread'
              : 'total'
            : totalRows.length > 0
              ? 'total'
              : 'spread'
        const activeRows = activeMarket === 'spread' ? spreadRows : totalRows
        const c = gameClosed(g, now, rules)
        const closedReason = c.reason
        return (
          <Fragment key={g.id}>
            <tr data-game={g.id} className="contest-row">
              <td style={{ ...TD, paddingLeft: 12 }}>
                <div className="grid gap-1">
                  <Team g={g} side="away" />
                  <Team g={g} side="home" />
                </div>
                <StateLine g={g} closed={c.closed} reason={closedReason} eliminated={eliminated} />
                {canAlt && (
                  <button
                    type="button"
                    aria-expanded={isExpanded}
                    onClick={() => toggleExpandGame(g)}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 4,
                      minHeight: 44,
                      padding: '4px 0 0',
                      background: 'transparent',
                      border: 'none',
                      color: isExpanded ? '#57f287' : '#7d8596',
                      fontSize: 11,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {`Alt lines ${isExpanded ? '\u25b4' : '\u25be'}`}
                  </button>
                )}
              </td>
              {(['spread', 'total', 'ml'] as const).map(m => (
                <Cell key={m} g={g} market={m} picks={picks} now={now} rules={rules} eliminated={eliminated} readOnly={readOnly} onToggle={onToggle} />
              ))}
            </tr>
            {isExpanded && activeRows.length > 0 && (
              <tr>
                <td
                  colSpan={4}
                  style={{
                    background: '#0d0f16',
                    borderTop: '1px solid #1e2230',
                    borderBottom: '1px solid #1e2230',
                    padding: '10px 12px',
                  }}
                >
                  {(spreadRows.length > 0 && totalRows.length > 0) && (
                    <div
                      className="grid grid-cols-2 mb-2.5"
                      style={{
                        background: '#171a24',
                        borderRadius: 6,
                        padding: 3,
                        border: '1px solid #1e2230',
                        gap: 3,
                      }}
                    >
                      {(['spread', 'total'] as const).map(m => {
                        const active = activeMarket === m
                        return (
                          <button
                            key={m}
                            type="button"
                            onClick={() => setLadderMarket(m)}
                            style={{
                              height: 36,
                              borderRadius: 5,
                              border: active ? '1px solid rgba(87, 242, 135, 0.45)' : '1px solid transparent',
                              background: active ? '#1b1f2b' : 'transparent',
                              color: active ? '#ffffff' : '#9ca3af',
                              fontSize: 12,
                              fontWeight: 600,
                              cursor: 'pointer',
                            }}
                          >
                            {m === 'spread' ? 'Alt Spread' : 'Alt Total'}
                          </button>
                        )
                      })}
                    </div>
                  )}
                  <div className="grid gap-1.5">
                    {activeMarket === 'spread' && (
                      <div
                        aria-hidden="true"
                        style={{
                          display: 'grid',
                          gridTemplateColumns: '1fr auto 1fr',
                          gap: 8,
                          alignItems: 'center',
                        }}
                      >
                        <div className="mono" style={{ textAlign: 'center', fontSize: 11, fontWeight: 600, color: '#7d8596' }}>{g.away.abbr}</div>
                        <div style={{ minWidth: 44 }} />
                        <div className="mono" style={{ textAlign: 'center', fontSize: 11, fontWeight: 600, color: '#7d8596' }}>{g.home.abbr}</div>
                      </div>
                    )}
                    {activeRows.map(row => (
                      <div
                        key={row.key}
                        style={{
                          display: 'grid',
                          gridTemplateColumns: '1fr auto 1fr',
                          gap: 8,
                          alignItems: 'center',
                        }}
                      >
                        {renderLadderRung(g, activeMarket, row.left)}
                        <div className="mono text-center" style={{ minWidth: 44 }}>
                          <div style={{ fontSize: 11, color: row.isMain ? '#f3f4f6' : '#7d8596', fontWeight: row.isMain ? 600 : 500 }}>
                            {activeMarket === 'spread' ? String(Math.abs(row.key)) : String(row.key)}
                          </div>
                          {row.isMain && (
                            <div style={{ fontSize: 10, color: '#7d8596', fontWeight: 600 }}>MAIN</div>
                          )}
                        </div>
                        {renderLadderRung(g, activeMarket, row.right)}
                      </div>
                    ))}
                  </div>
                </td>
              </tr>
            )}
          </Fragment>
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

      {/* Single 44px sticky control bar */}
      <div
        style={{
          position: 'sticky',
          top: stickyTop,
          zIndex: 22,
          height: STRIP_TOTAL_H,
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          background: '#090a0f',
          borderBottom: '1px solid #1e2230',
        }}
      >
        {searchOpen ? (
          <div className="flex items-center gap-1.5 w-full" style={{ height: 36 }}>
            <div
              className="flex items-center flex-1 min-w-0"
              style={{
                height: 36,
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
                  fontSize: 16,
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
                width: 36,
                height: 36,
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
                width: 36,
                height: 36,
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
            <button
              type="button"
              onClick={() => setDateSheetOpen(true)}
              className="contest-chip inline-flex items-center justify-center shrink-0"
              style={{
                height: 36,
                padding: '0 10px',
                borderRadius: 6,
                border: `1px solid ${selectedDay || liveOnly ? '#57f287' : '#1e2230'}`,
                background: selectedDay || liveOnly ? '#1b1f2b' : '#11131a',
                color: selectedDay || liveOnly ? '#ffffff' : '#9ca3af',
                fontSize: 12,
                fontWeight: 600,
                whiteSpace: 'nowrap',
                cursor: 'pointer',
              }}
            >
              {`${datesLabel} \u25be`}
            </button>
            <button
              type="button"
              onClick={openFilterSheet}
              className="contest-chip inline-flex items-center justify-center min-w-0 truncate"
              style={{
                height: 36,
                padding: '0 10px',
                borderRadius: 6,
                border: `1px solid ${tier !== 'all' || conference !== null || unbetOnly ? '#57f287' : '#1e2230'}`,
                background: tier !== 'all' || conference !== null || unbetOnly ? '#1b1f2b' : '#11131a',
                color: tier !== 'all' || conference !== null || unbetOnly ? '#ffffff' : '#9ca3af',
                fontSize: 12,
                fontWeight: 600,
                whiteSpace: 'nowrap',
                cursor: 'pointer',
              }}
            >
              {`${activeFilterSummary || 'Filters'} \u25be`}
            </button>
            {hasAnyFilter && (
              <button
                type="button"
                onClick={resetAllFilters}
                className="contest-link ml-auto shrink-0"
                style={{
                  background: 'transparent',
                  border: 'none',
                  color: '#57f287',
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: 'pointer',
                  padding: '0 4px',
                  height: 36,
                }}
              >
                Reset
              </button>
            )}
          </>
        )}
      </div>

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
              height: 44,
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

      <MobileBottomSheet
        open={dateSheetOpen}
        onClose={() => setDateSheetOpen(false)}
        title="Dates"
      >
        <div className="grid gap-1.5">
          <button
            type="button"
            onClick={() => {
              setSelectedDay(null)
              setLiveOnly(false)
              setDateSheetOpen(false)
            }}
            className="flex items-center justify-between w-full px-3"
            style={{
              minHeight: 48,
              borderRadius: 6,
              background: !selectedDay && !liveOnly ? '#1b1f2b' : '#171a24',
              border: `1px solid ${!selectedDay && !liveOnly ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
              color: !selectedDay && !liveOnly ? '#ffffff' : '#f3f4f6',
              fontSize: 14,
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <span>All Dates</span>
            <span className="mono" style={{ fontSize: 12, color: '#7d8596' }}>({games.length})</span>
          </button>
          {liveCount > 0 && (
            <button
              type="button"
              onClick={() => {
                setLiveOnly(true)
                setSelectedDay(null)
                setDateSheetOpen(false)
              }}
              className="flex items-center justify-between w-full px-3"
              style={{
                minHeight: 48,
                borderRadius: 6,
                background: liveOnly ? '#1b1f2b' : '#171a24',
                border: `1px solid ${liveOnly ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                color: liveOnly ? '#ffffff' : '#f3f4f6',
                fontSize: 14,
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              <span>Live</span>
              <span className="mono" style={{ fontSize: 12, color: '#57f287' }}>({liveCount})</span>
            </button>
          )}
          {days.map(d => {
            const active = selectedDay === d.key && !liveOnly
            return (
              <button
                key={d.key}
                type="button"
                onClick={() => {
                  setSelectedDay(d.key)
                  setLiveOnly(false)
                  setDateSheetOpen(false)
                }}
                className="flex items-center justify-between w-full px-3"
                style={{
                  minHeight: 48,
                  borderRadius: 6,
                  background: active ? '#1b1f2b' : '#171a24',
                  border: `1px solid ${active ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                  color: active ? '#ffffff' : '#f3f4f6',
                  fontSize: 14,
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                <span>{d.label}</span>
                <span className="mono" style={{ fontSize: 12, color: '#7d8596' }}>
                  {d.tag ? `${d.tag} \u00b7 (${d.count})` : `(${d.count})`}
                </span>
              </button>
            )
          })}
        </div>
      </MobileBottomSheet>

      <MobileBottomSheet
        open={filterSheetOpen}
        onClose={() => setFilterSheetOpen(false)}
        title="Filters"
        footer={
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => {
                setDraftTier('all')
                setDraftConference(null)
                setDraftUnbet(false)
              }}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#9ca3af',
                fontSize: 13,
                fontWeight: 600,
                cursor: 'pointer',
                padding: '8px 12px',
                minHeight: 44,
                display: 'inline-flex',
                alignItems: 'center',
              }}
            >
              Reset
            </button>
            <button
              type="button"
              onClick={() => {
                setTier(draftTier)
                setConference(draftConference)
                setUnbetOnly(draftUnbet)
                setFilterSheetOpen(false)
              }}
              className="flex-1"
              style={{
                height: 44,
                borderRadius: 6,
                border: 'none',
                background: '#57f287',
                color: '#090a0f',
                fontSize: 14,
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              {`Show ${draftCount} Games`}
            </button>
          </div>
        }
      >
        <div className="grid gap-4">
          <div>
            <div className="mb-2" style={{ fontSize: 12, color: '#7d8596', fontWeight: 500 }}>Stage</div>
            <div className="flex flex-wrap gap-2">
              {(
                [
                  { id: 'all', label: 'All' },
                  { id: 'cfp', label: 'CFP' },
                  ...(showTop25 ? [{ id: 'top25' as const, label: 'Top 25' }] : []),
                ] as { id: BoardTierFilter; label: string }[]
              ).map(item => {
                const active = draftTier === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setDraftTier(prev => (item.id === 'all' ? 'all' : prev === item.id ? 'all' : item.id))}
                    style={{
                      height: 36,
                      padding: '0 12px',
                      borderRadius: 6,
                      background: active ? '#1b1f2b' : '#171a24',
                      border: `1px solid ${active ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                      color: active ? '#ffffff' : '#9ca3af',
                      fontSize: 13,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {item.label}
                  </button>
                )
              })}
            </div>
          </div>

          <div>
            <div className="mb-2" style={{ fontSize: 12, color: '#7d8596', fontWeight: 500 }}>Tier</div>
            <div className="flex flex-wrap gap-2">
              {(
                [
                  { id: 'power4', label: 'Power 4' },
                  { id: 'group6', label: 'Group of 6' },
                ] as { id: BoardTierFilter; label: string }[]
              ).map(item => {
                const active = draftTier === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setDraftTier(prev => (prev === item.id ? 'all' : item.id))}
                    style={{
                      height: 36,
                      padding: '0 12px',
                      borderRadius: 6,
                      background: active ? '#1b1f2b' : '#171a24',
                      border: `1px solid ${active ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                      color: active ? '#ffffff' : '#9ca3af',
                      fontSize: 13,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {item.label}
                  </button>
                )
              })}
            </div>
          </div>

          {confCounts.length > 0 && (
            <div>
              <div className="mb-2" style={{ fontSize: 12, color: '#7d8596', fontWeight: 500 }}>Conferences</div>
              <div className="grid grid-cols-2 gap-2">
                {confCounts.map(c => {
                  const active = draftConference === c.name
                  return (
                    <button
                      key={c.name}
                      type="button"
                      onClick={() => setDraftConference(prev => (prev === c.name ? null : c.name))}
                      className="flex items-center justify-between px-3"
                      style={{
                        height: 38,
                        borderRadius: 6,
                        background: active ? '#1b1f2b' : '#171a24',
                        border: `1px solid ${active ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                        color: active ? '#ffffff' : '#9ca3af',
                        fontSize: 13,
                        fontWeight: 600,
                        cursor: 'pointer',
                      }}
                    >
                      <span className="truncate">{c.name}</span>
                      <span className="mono" style={{ fontSize: 12, color: '#7d8596' }}>({c.count})</span>
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          <div>
            <button
              type="button"
              aria-pressed={draftUnbet}
              onClick={() => setDraftUnbet(prev => !prev)}
              style={{
                height: 38,
                padding: '0 12px',
                borderRadius: 6,
                background: draftUnbet ? '#1b1f2b' : '#171a24',
                border: `1px solid ${draftUnbet ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                color: draftUnbet ? '#ffffff' : '#9ca3af',
                fontSize: 13,
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Unbet games only
            </button>
          </div>
        </div>
      </MobileBottomSheet>
    </div>
  )
}
