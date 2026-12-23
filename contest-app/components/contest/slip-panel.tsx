'use client'
/**
 * Staged bet slip:
 * - Strict 3-zone flex column (fixed top header, independently scrollable body, sticky bottom footer).
 * - Compact single-line sub-header ({n} Selections | $avail + Clear).
 * - Context-aware Teaser / Round Robin / SGP drawer (SGP shown only when 2+ legs share a game).
 * - Compact 32px inline AltLine stepper, $-prefixed Stake input, interactive Boost pill switch.
 */
import { useEffect, useState } from 'react'
import { keypadPress, type KeypadKey } from '@/lib/contest/keypad'
import { altRungs } from '@/lib/contest/margin'
import { boostedDecimal, decimalToAmerican, fmtLineSigned, fmtMoney, parlayDecimal, parseDollars } from '@/lib/contest/odds'
import { sgpPairOk, sgpPrice, ticketPrice } from '@/lib/contest/sgp'
import {
  boostEligible, boostPills, effectiveKind, hasSameGameLegs, makePick, previewParlay, previewRobin, previewSgp, previewStraight, previewTeaser,
  robinBreakdown, robinCount, slipIssue, teaserPointOptions, teaserPrice, teasedLine, type Preview, type SlipState,
} from '@/lib/contest/slip'
import type { BetKind, BoardGame, ContestRules, Pick, Receipt } from '@/lib/contest/types'
import { KIND_LABEL } from './bets-table'
import { useFmtPrice } from './odds-format'
import { BetReceipt } from './receipt'
import { CustomStakeKeypad } from './stake-keypad'

const BASE_EXTRA_KINDS: { kind: BetKind; label: string }[] = [
  { kind: 'teaser', label: 'Teaser' },
  { kind: 'round_robin', label: 'Round Robin' },
  { kind: 'sgp', label: 'SGP' },
]

const toInput = (cents: number) => (cents / 100).toFixed(2).replace(/\.?0+$/, '')
const PANEL: React.CSSProperties = { background: '#11131a', border: '1px solid #1e2230', borderRadius: 8 }

function describe(p: Pick, g: BoardGame | undefined, points = 0): { who: string; what: string } {
  const team = g ? (p.side === 'home' ? g.home.name : g.away.name) : '?'
  const line = points ? teasedLine(p, points) : p.line
  if (p.market === 'total') return { who: `${p.side === 'over' ? 'Over' : 'Under'} ${line}`, what: g ? `${g.away.abbr} @ ${g.home.abbr}` : '' }
  if (p.market === 'spread') return { who: `${team} ${fmtLineSigned(line)}`, what: g ? `${g.away.abbr} @ ${g.home.abbr}` : '' }
  return { who: `${team} to win`, what: g ? `${g.away.abbr} @ ${g.home.abbr}` : '' }
}

/** Compact ~30px collapsed pill + expandable horizontal rung rail for spread/total picks. */
function AltLine({
  pick,
  game,
  rules,
  expanded,
  onToggleExpand,
  onLine,
}: {
  pick: Pick
  game: BoardGame
  rules: ContestRules
  expanded: boolean
  onToggleExpand: () => void
  onLine: (from: Pick, to: Pick) => void
}) {
  const fmtPrice = useFmtPrice()
  const rungs = altRungs(game, pick, rules)
  if (rungs.length === 0) return null

  const main = makePick(game, pick.market, pick.side)
  const isAlt = main != null && main.line !== pick.line
  const fmtLine = (l: number | null) => (pick.market === 'total' ? `${l}` : fmtLineSigned(l))
  const word = pick.market === 'total' ? 'total' : 'spread'

  return (
    <div className="mt-1.5" role="group" aria-label={`Alt line for ${word}`}>
      <button
        type="button"
        aria-expanded={expanded}
        onClick={onToggleExpand}
        className="mono contest-chip inline-flex items-center justify-between gap-2"
        style={{
          height: 30,
          padding: '0 10px',
          borderRadius: 6,
          border: `1px solid ${isAlt ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
          background: expanded || isAlt ? '#1b1f2b' : '#171a24',
          color: isAlt ? '#57f287' : '#9ca3af',
          fontSize: 11,
          fontWeight: isAlt ? 600 : 500,
          cursor: 'pointer',
        }}
      >
        <span>
          {isAlt
            ? `Alt Line: ${fmtLine(pick.line)} (${fmtPrice(pick.price)})`
            : `Line: ${fmtLine(pick.line)} (Main)`}
        </span>
        <span
          aria-hidden="true"
          style={{
            fontSize: 13,
            lineHeight: 1,
            color: isAlt ? '#57f287' : '#7d8596',
            transform: expanded ? 'rotate(90deg)' : 'rotate(0deg)',
            transition: 'transform 150ms ease',
            display: 'inline-block',
          }}
        >
          {'\u203a'}
        </span>
      </button>

      {expanded && (
        <div
          className="flex items-center gap-1.5 overflow-x-auto no-scrollbar mt-1.5"
          style={{ paddingBottom: 2 }}
        >
          {isAlt && main && (
            <button
              type="button"
              onClick={() => onLine(pick, main)}
              className="mono contest-chip shrink-0"
              style={{
                height: 30,
                padding: '0 9px',
                borderRadius: 6,
                border: '1px solid #2e3446',
                background: '#11131a',
                color: '#f3f4f6',
                fontSize: 11,
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Main
            </button>
          )}
          {rungs.map(r => {
            const active = pick.line === r.line
            return (
              <button
                key={r.line}
                type="button"
                aria-pressed={active}
                onClick={() => onLine(pick, { ...pick, line: r.line, price: r.price })}
                className="mono contest-chip shrink-0"
                style={{
                  height: 30,
                  padding: '0 9px',
                  borderRadius: 6,
                  border: `1px solid ${active ? '#57f287' : '#1e2230'}`,
                  background: active ? '#1b1f2b' : '#171a24',
                  color: active ? '#ffffff' : '#9ca3af',
                  fontSize: 11,
                  fontWeight: active ? 600 : 500,
                  cursor: 'pointer',
                }}
              >
                {fmtLine(r.line)} ({fmtPrice(r.price)})
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}

export function SlipPanel({
  slip,
  games,
  rules,
  balanceCents,
  stakeRaw,
  onStakeRaw,
  receipt,
  onDoneReceipt,
  onViewBets,
  onKind,
  onPoints,
  onSizes,
  onRemove,
  onClear,
  onPlace,
  onLine,
  notice,
  movedKeys,
  busy,
  placeLocked = false,
  boostsRemaining,
  joined,
  onBoost,
  inSheet = false,
}: {
  slip: SlipState
  games: BoardGame[]
  rules: ContestRules
  balanceCents: number
  stakeRaw: string
  onStakeRaw: (v: string) => void
  receipt: Receipt | null
  onDoneReceipt: () => void
  onViewBets: () => void
  onKind: (k: BetKind) => void
  onPoints: (p: number) => void
  onSizes: (s: number[]) => void
  onRemove: (p: Pick) => void
  onClear: () => void
  onLine: (from: Pick, to: Pick) => void
  onPlace: (stakeCents: number) => void | Promise<boolean>
  notice?: string | null
  movedKeys?: ReadonlySet<string>
  busy?: boolean
  placeLocked?: boolean
  boostsRemaining: number
  joined: boolean
  onBoost: (on: boolean) => void
  inSheet?: boolean
}) {
  const fmtPrice = useFmtPrice()
  const byId = new Map(games.map(g => [g.id, g]))
  const stake = parseDollars(stakeRaw)
  const n = slip.picks.length
  const distinctGames = new Set(slip.picks.map(p => p.gameId)).size
  const showSgp = hasSameGameLegs(slip.picks)
  const isSameGamePair = n === 2 && distinctGames === 1
  const isExtraKind = slip.kind === 'teaser' || slip.kind === 'round_robin' || slip.kind === 'sgp'
  const [drawerOpen, setDrawerOpen] = useState(isExtraKind)
  const [openAltKey, setOpenAltKey] = useState<string | null>(null)
  const [stakeTouched, setStakeTouched] = useState(false)
  const [keypadOpen, setKeypadOpen] = useState(false)
  const defaultStake = balanceCents >= rules.minStakeCents ? toInput(rules.minStakeCents) : ''
  // The box holds the untouched pre-fill while the player has not edited the stake and
  // it still equals the default; the first keypad/keyboard digit then replaces it
  // instead of appending to it (OPS-222).
  const stakeIsPrefill = !stakeTouched && stakeRaw === defaultStake
  const gameLegCounts = new Map<number, number>()
  for (const p of slip.picks) gameLegCounts.set(p.gameId, (gameLegCounts.get(p.gameId) ?? 0) + 1)

  useEffect(() => {
    if (isExtraKind) setDrawerOpen(true)
    else if (n < 2) setDrawerOpen(false)
  }, [isExtraKind, n])

  useEffect(() => {
    if (n === 0) {
      setOpenAltKey(null)
      setStakeTouched(false)
      setKeypadOpen(false)
    }
  }, [n])

  const extraKinds = showSgp ? BASE_EXTRA_KINDS : BASE_EXTRA_KINDS.filter(k => k.kind !== 'sgp')

  const sgpEligible = isSameGamePair && rules.sgpEnabled && sgpPairOk(slip.picks)
  const sgpDisabledReason = !sgpEligible
    ? (distinctGames !== 1 ? 'SGP needs 2 legs from the same game.' : 'SGP pairs a spread or moneyline with a total.')
    : null

  const teaserPts = teaserPointOptions(rules)
  const teaserDisabledReason =
    slip.picks.some(p => p.market === 'ml')
      ? 'Teasers are spreads and totals only.'
      : n < rules.teaserMinLegs || n > rules.teaserMaxLegs || teaserPts.length === 0
        ? `Teasers need ${rules.teaserMinLegs} to ${rules.teaserMaxLegs} legs.`
        : null
  const robinDisabledReason =
    distinctGames < n
      ? 'Round robins need picks from different games.'
      : n < rules.roundRobinMinPicks
        ? `Round robins need ${rules.roundRobinMinPicks}+ picks.`
        : n > rules.roundRobinMaxPicks
          ? `Round robins max out at ${rules.roundRobinMaxPicks} picks.`
          : null

  const issue =
    stake == null
      ? (n === 0 ? 'Add a pick' : 'Enter a stake')
      : slipIssue(slip, stake, balanceCents, rules, byId, new Set(games.filter(g => g.halftime?.open).map(g => g.id)))

  const sizeOptions = Array.from({ length: Math.max(0, Math.min(n, rules.roundRobinMaxPicks) - 1) }, (_, i) => i + 2)
  const breakdown = robinBreakdown(n, slip.robinSizes)

  const boostBp = slip.boost && boostEligible(slip.kind) ? rules.profitBoostBp : 0
  const computePreview = (bp: number): Preview | null => {
    if (stake == null || n === 0) return null
    let pv: Preview | null = null
    if (slip.kind === 'straight') {
      pv = n === 1
        ? previewStraight(slip.picks[0], stake, bp)
        : { riskCents: stake * n, payoutCents: slip.picks.reduce((s, p) => s + previewStraight(p, stake, bp).payoutCents, 0), toWinCents: 0 }
    } else if (slip.kind === 'parlay') {
      pv = previewParlay(slip.picks, stake, bp, byId, rules)
    } else if (slip.kind === 'teaser') {
      pv = previewTeaser(slip.picks, stake, slip.teaserPoints, rules, bp)
    } else if (slip.kind === 'sgp') {
      pv = previewSgp(slip.picks, byId.get(slip.picks[0].gameId), stake, rules, bp)
    } else {
      pv = previewRobin(slip.picks, slip.robinSizes, stake, bp)
    }
    if (pv && pv.toWinCents === 0) pv = { ...pv, toWinCents: pv.payoutCents - pv.riskCents }
    return pv
  }

  const bets = slip.kind === 'straight' ? n : slip.kind === 'round_robin' ? robinCount(n, slip.robinSizes) : 1
  const preview = computePreview(boostBp)
  const isSingleBetKind = (slip.kind === 'straight' && n === 1) || slip.kind === 'parlay' || slip.kind === 'sgp'
  const basePreview = slip.boost && isSingleBetKind && boostEligible(slip.kind) ? computePreview(0) : null
  const boostedOdds = basePreview && basePreview.riskCents > 0
    ? fmtPrice(decimalToAmerican(boostedDecimal(basePreview.payoutCents / basePreview.riskCents, rules.profitBoostBp)))
    : null
  const ready = !issue && stake != null && preview != null && !busy && !placeLocked

  // Combined price string for the sticky footer summary
  const combinedOddsStr = (() => {
    if (n === 0) return null
    if (boostedOdds) return boostedOdds
    if (slip.kind === 'straight' && n === 1) return fmtPrice(slip.picks[0].price)
    if (slip.kind === 'parlay' && n >= 2) {
      if (distinctGames < n) {
        const p = ticketPrice(slip.picks, byId, rules)
        return p != null ? fmtPrice(p) : null
      }
      return fmtPrice(decimalToAmerican(parlayDecimal(slip.picks.map(p => p.price))))
    }
    if (slip.kind === 'sgp') {
      const p = sgpPrice(slip.picks, byId.get(slip.picks[0]?.gameId), rules)
      return p != null ? fmtPrice(p) : null
    }
    if (slip.kind === 'teaser') {
      const p = teaserPrice(rules, slip.teaserPoints, n)
      return p != null ? fmtPrice(p) : null
    }
    return null
  })()

  const footerModeLabel = (() => {
    if (slip.kind === 'straight') return n > 1 ? `${n} Straights` : 'Straight'
    if (slip.kind === 'parlay') return effectiveKind(slip) === 'sgpx' ? `${n}-Leg SGPx` : `${n}-Leg Parlay`
    if (slip.kind === 'sgp') return `${n}-Leg SGP`
    if (slip.kind === 'teaser') return `${n}-Leg Teaser`
    return `${bets} Parlays`
  })()

  if (receipt) {
    return (
      <section aria-label="Bet Slip" style={PANEL}>
        <BetReceipt receipt={receipt} games={games} onDone={onDoneReceipt} onViewBets={onViewBets} />
      </section>
    )
  }

  return (
    <section
      aria-label="Bet Slip"
      style={{
        ...PANEL,
        display: 'flex',
        flexDirection: 'column',
        ...(inSheet
          ? { flex: 1, minHeight: 0, border: 'none', borderRadius: 0 }
          : { maxHeight: 'calc(100dvh - 80px)' }),
      }}
    >
      {/* 1. Fixed Top Header */}
      <div style={{ flexShrink: 0 }}>
        {!inSheet && (
          <div className="flex items-center justify-between" style={{ padding: '10px 12px 6px', borderBottom: '1px solid #1e2230' }}>
            <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0 }}>Bet Slip</h2>
          </div>
        )}

        {/* Single-line sub-header */}
        <div
          className="flex items-center justify-between gap-2"
          style={{ padding: '8px 12px', borderBottom: '1px solid #1e2230', whiteSpace: 'nowrap' }}
        >
          <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: '#f3f4f6' }}>
            {n} {n === 1 ? 'Selection' : 'Selections'}
          </span>
          <div className="flex items-center gap-2 shrink-0">
            <span className="mono" style={{ fontSize: 12, color: '#7d8596' }}>
              {fmtMoney(balanceCents)} avail
            </span>
            {n > 0 && (
              <button
                type="button"
                onClick={() => { onClear(); onStakeRaw(defaultStake); setStakeTouched(false); setKeypadOpen(false) }}
                className="contest-link"
                style={{ fontSize: 12, fontWeight: 600, color: '#9ca3af', minHeight: 44, padding: '0 4px', background: 'transparent', border: 'none', cursor: 'pointer' }}
              >
                Clear
              </button>
            )}
          </div>
        </div>

        {/* Straight | Parlay segmented toggle */}
        {n >= 1 && (
          <div style={{ padding: '8px 12px', borderBottom: '1px solid #1e2230' }}>
            <div role="group" aria-label="Bet type" className="grid grid-cols-2 gap-1" style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3 }}>
              {[
                { kind: 'straight' as const, label: 'Straight', disabled: n > 1 },
                { kind: 'parlay' as const, label: 'Parlay', disabled: n < 2 },
              ].map(opt => {
                const active = slip.kind === opt.kind
                return (
                  <button
                    key={opt.kind}
                    type="button"
                    disabled={opt.disabled}
                    aria-pressed={active}
                    onClick={() => !opt.disabled && onKind(opt.kind)}
                    className="contest-tab"
                    style={{
                      minHeight: 36,
                      fontSize: 12,
                      fontWeight: 600,
                      borderRadius: 4,
                      border: active ? '1px solid rgba(87, 242, 135, 0.45)' : '1px solid transparent',
                      background: active ? '#1b1f2b' : 'transparent',
                      color: opt.disabled ? '#4b5469' : active ? '#ffffff' : '#9ca3af',
                      cursor: opt.disabled ? 'not-allowed' : 'pointer',
                    }}
                  >
                    {opt.label}
                  </button>
                )
              })}
            </div>
          </div>
        )}
      </div>

      {/* 2. Independently Scrollable Body. While the keypad is open the leg list keeps a visible floor:
          the keypad stack compresses first, the legs never squeeze out entirely. */}
      <div style={{ flex: 1, overflowY: 'auto', minHeight: keypadOpen ? 132 : 0, WebkitOverflowScrolling: 'touch', overscrollBehavior: 'contain' }}>
        {n === 0 ? (
          <p style={{ padding: '24px 14px', fontSize: 13, color: '#7d8596', margin: 0, textAlign: 'center' }}>
            Tap any price on the board to start a slip.
          </p>
        ) : (
          <>
            <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
              {slip.picks.map(p => {
                const g = byId.get(p.gameId)
                const d = describe(p, g, slip.kind === 'teaser' ? slip.teaserPoints : 0)
                const legKey = `${p.gameId}-${p.market}-${p.side}`
                const canAlt =
                  !!g &&
                  !g.halftime?.open &&
                  rules.altLinesEnabled &&
                  slip.kind !== 'teaser' &&
                  slip.kind !== 'sgp' &&
                  (gameLegCounts.get(p.gameId) ?? 0) === 1 &&
                  (p.market === 'spread' || p.market === 'total')
                const moved = movedKeys?.has(legKey) ?? false
                return (
                  <li
                    key={legKey}
                    style={{
                      padding: '9px 12px',
                      borderBottom: '1px solid #151822',
                      borderLeft: moved ? '3px solid #facc15' : '3px solid transparent',
                      background: moved ? 'rgba(250, 204, 21, 0.06)' : undefined,
                    }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div style={{ fontSize: 13, fontWeight: 600 }} className="truncate">{d.who}</div>
                        <div className="mono" style={{ fontSize: 11, color: '#7d8596' }}>
                          {d.what}{slip.kind === 'teaser' && p.market !== 'ml' ? `  \u00b7  was ${p.market === 'total' ? p.line : fmtLineSigned(p.line)}` : ''}
                        </div>
                      </div>
                      <div className="flex items-center gap-2 flex-none">
                        <span className="mono" style={{ fontSize: 13, color: moved ? '#facc15' : slip.kind === 'teaser' || slip.kind === 'sgp' ? '#7d8596' : '#f3f4f6' }}>
                          {slip.kind === 'teaser' ? '' : fmtPrice(p.price)}
                        </span>
                        <button type="button" aria-label={`Remove ${d.who}`} onClick={() => onRemove(p)} style={{ fontSize: 16, lineHeight: 1, color: '#7d8596', minWidth: 44, minHeight: 44, background: 'transparent', border: 'none', cursor: 'pointer' }}>&times;</button>
                      </div>
                    </div>
                    {canAlt && g && (
                      <AltLine
                        pick={p}
                        game={g}
                        rules={rules}
                        expanded={openAltKey === legKey}
                        onToggleExpand={() => setOpenAltKey(prev => (prev === legKey ? null : legKey))}
                        onLine={onLine}
                      />
                    )}
                  </li>
                )
              })}
            </ul>

            {/* Context-aware Teaser, Round Robin, or SGP drawer */}
            {n >= 2 && (
              <div style={{ borderBottom: '1px solid #1e2230' }}>
                <button
                  type="button"
                  aria-expanded={drawerOpen}
                  onClick={() => setDrawerOpen(o => !o)}
                  className="contest-chip flex items-center justify-between w-full"
                  style={{
                    height: 42,
                    padding: '0 12px',
                    background: 'transparent',
                    border: 'none',
                    color: isExtraKind ? '#f3f4f6' : '#9ca3af',
                    fontSize: 12,
                    fontWeight: 600,
                    cursor: 'pointer',
                  }}
                >
                  <span>{showSgp ? 'Teaser, Round Robin, or SGP' : 'Teaser or Round Robin'}</span>
                  <span className="flex items-center gap-2">
                    {isExtraKind && (
                      <span className="mono" style={{ fontSize: 11, color: 'var(--signal)' }}>
                        {KIND_LABEL[slip.kind]}
                      </span>
                    )}
                    <span
                      aria-hidden="true"
                      className="mono"
                      style={{
                        fontSize: 15,
                        color: '#7d8596',
                        transform: drawerOpen ? 'rotate(90deg)' : 'rotate(0deg)',
                        transition: 'transform 150ms ease',
                        display: 'inline-block',
                      }}
                    >
                      {'\u203a'}
                    </span>
                  </span>
                </button>

                {drawerOpen && (
                  <div style={{ padding: '0 12px 10px' }}>
                    <div
                      role="group"
                      aria-label="More bet types"
                      className={`grid gap-1 ${showSgp ? 'grid-cols-3' : 'grid-cols-2'}`}
                      style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3 }}
                    >
                      {extraKinds.map(k => {
                        const active = slip.kind === k.kind
                        const disabled =
                          (k.kind === 'teaser' && !!teaserDisabledReason) ||
                          (k.kind === 'round_robin' && !!robinDisabledReason) ||
                          (k.kind === 'sgp' && !!sgpDisabledReason)
                        return (
                          <button
                            key={k.kind}
                            type="button"
                            disabled={disabled}
                            aria-pressed={active}
                            onClick={() => !disabled && onKind(k.kind)}
                            className="contest-tab"
                            style={{
                              minHeight: 36,
                              fontSize: 12,
                              fontWeight: 600,
                              borderRadius: 4,
                              border: active ? '1px solid rgba(87, 242, 135, 0.45)' : '1px solid transparent',
                              background: active ? '#1b1f2b' : 'transparent',
                              color: disabled ? '#4b5469' : active ? '#57f287' : '#9ca3af',
                              cursor: disabled ? 'not-allowed' : 'pointer',
                            }}
                          >
                            {k.label}
                          </button>
                        )
                      })}
                    </div>

                    {slip.kind === 'sgp' && (
                      <div style={{ marginTop: 10 }}>
                        <div className="flex items-center justify-between mono" style={{ fontSize: 13 }}>
                          <span style={{ color: '#7d8596' }}>Ticket price</span>
                          <b data-testid="sgp-price">{sgpPrice(slip.picks, byId.get(slip.picks[0].gameId), rules) == null ? '--' : fmtPrice(sgpPrice(slip.picks, byId.get(slip.picks[0].gameId), rules))}</b>
                        </div>
                        <p style={{ fontSize: 12, color: '#7d8596', margin: '6px 0 0' }}>
                          Priced as a pair on main lines only. No cash out.
                        </p>
                      </div>
                    )}

                    {slip.kind === 'teaser' && (
                      <div style={{ marginTop: 10 }}>
                        <div className="flex items-center gap-2">
                          <span style={{ fontSize: 12, color: '#7d8596' }}>Points</span>
                          {teaserPts.map(pt => (
                            <button
                              key={pt}
                              type="button"
                              aria-pressed={slip.teaserPoints === pt}
                              onClick={() => onPoints(pt)}
                              className="mono contest-chip"
                              style={{
                                fontSize: 12,
                                minHeight: 36,
                                minWidth: 50,
                                padding: '0 10px',
                                borderRadius: 6,
                                border: `1px solid ${slip.teaserPoints === pt ? 'var(--signal)' : '#1e2230'}`,
                                background: slip.teaserPoints === pt ? 'var(--win-wash)' : '#171a24',
                                color: slip.teaserPoints === pt ? 'var(--signal)' : '#f3f4f6',
                              }}
                            >
                              {pt} pt
                            </button>
                          ))}
                          <span className="mono" style={{ marginLeft: 'auto', fontSize: 12, color: '#9ca3af' }} title="Teaser price for this many legs">
                            {fmtPrice(rules.teaser[slip.teaserPoints.toFixed(1)]?.[String(n)] ?? null)}
                          </span>
                        </div>
                        <p style={{ fontSize: 12, color: '#7d8596', margin: '6px 0 0' }}>
                          Moves every leg in your favor. All legs must hit.
                        </p>
                      </div>
                    )}

                    {slip.kind === 'round_robin' && (
                      <div style={{ marginTop: 10 }}>
                        <div role="group" aria-label="Parlay sizes" className="flex flex-wrap gap-2">
                          {sizeOptions.map(k => {
                            const on = slip.robinSizes.includes(k)
                            const count = robinBreakdown(n, [k])[0].count
                            return (
                              <button
                                key={k}
                                type="button"
                                aria-pressed={on}
                                aria-label={`By ${k}s, ${count} ${count === 1 ? 'bet' : 'bets'}`}
                                onClick={() => onSizes(on ? slip.robinSizes.filter(x => x !== k) : [...slip.robinSizes, k].sort((a, b) => a - b))}
                                className="mono contest-chip"
                                style={{
                                  minHeight: 38,
                                  padding: '6px 10px',
                                  borderRadius: 6,
                                  lineHeight: 1.25,
                                  textAlign: 'center',
                                  border: `1px solid ${on ? 'var(--signal)' : '#1e2230'}`,
                                  background: on ? 'var(--win-wash)' : '#171a24',
                                  color: on ? 'var(--signal)' : '#f3f4f6',
                                  fontSize: 12,
                                  fontWeight: 600,
                                }}
                              >
                                By {k}s ({count} {count === 1 ? 'bet' : 'bets'})
                              </button>
                            )
                          })}
                        </div>
                        {breakdown.length > 0 && (
                          <p className="mono" data-testid="robin-breakdown" style={{ margin: '8px 0 0', fontSize: 11, color: '#9ca3af', lineHeight: 1.5 }}>
                            {breakdown.map(b => `By ${b.k}s = ${b.count} ${b.count === 1 ? 'bet' : 'bets'}`).join('  +  ')}
                            {breakdown.length > 1 ? `  =  ${breakdown.reduce((t, b) => t + b.count, 0)} bets in all` : ''}
                          </p>
                        )}
                        <p style={{ fontSize: 12, color: '#7d8596', margin: '6px 0 0', lineHeight: 1.4 }}>
                          Splits your picks into smaller parlays so one loss doesn&apos;t void the ticket. Stake is per parlay.
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {n === 1 && (
              <p style={{ fontSize: 12, color: '#7d8596', margin: 0, padding: '10px 12px 12px' }}>
                Tap another game to start a parlay.
              </p>
            )}
          </>
        )}
      </div>

      {/* 3. Sticky Bottom Footer */}
      {n > 0 && (
        <div
          style={{
            flexShrink: 0,
            borderTop: '1px solid #1e2230',
            background: '#11131a',
            padding: '10px 12px',
            paddingBottom: 'calc(12px + env(safe-area-inset-bottom))',
          }}
        >
          {/* Row 1: Mode + combined odds | Tappable Stake pill */}
          <div className="flex items-center justify-between gap-2" style={{ marginBottom: 8 }}>
            <span className="mono min-w-0 truncate" style={{ fontSize: 13, fontWeight: 700, color: '#ffffff' }}>
              {footerModeLabel}
              {combinedOddsStr ? (
                <span style={{ color: '#57f287', fontWeight: 600 }}>{` \u00b7 ${combinedOddsStr}`}</span>
              ) : null}
            </span>
            <div
              className="flex items-center shrink-0"
              style={{
                width: 118,
                height: 36,
                borderRadius: 6,
                background: '#1b1f2b',
                border: `1px solid ${keypadOpen ? '#57f287' : '#2e3446'}`,
                padding: '0 8px',
              }}
            >
              <span className="mono" aria-hidden="true" style={{ color: '#7d8596', fontSize: 13, marginRight: 4 }}>$</span>
              <input
                id="contest-stake"
                readOnly
                inputMode="none"
                aria-label="Stake"
                value={stakeRaw}
                placeholder="0"
                onClick={() => setKeypadOpen(o => !o)}
                onKeyDown={e => {
                  if (e.key === 'Escape') {
                    e.preventDefault()
                    setKeypadOpen(false)
                    return
                  }
                  let key: KeypadKey | null = null
                  if (e.key >= '0' && e.key <= '9') key = e.key as KeypadKey
                  else if (e.key === 'Backspace' || e.key === 'Delete') key = 'backspace'
                  if (key) {
                    e.preventDefault()
                    setStakeTouched(true)
                    onStakeRaw(keypadPress(stakeRaw, key, stakeIsPrefill))
                  }
                }}
                className="mono"
                style={{
                  flex: 1,
                  minWidth: 0,
                  height: '100%',
                  fontSize: 16,
                  fontWeight: 600,
                  background: 'transparent',
                  border: 'none',
                  outline: 'none',
                  color: '#f3f4f6',
                  textAlign: 'right',
                  cursor: 'pointer',
                }}
              />
            </div>
          </div>

          {keypadOpen && (
            <CustomStakeKeypad
              compact
              raw={stakeRaw}
              balanceCents={balanceCents}
              freshEntry={stakeIsPrefill}
              onRaw={next => {
                setStakeTouched(true)
                onStakeRaw(next)
              }}
              onDone={() => setKeypadOpen(false)}
            />
          )}

          {/* Row 2: 2-column Payout Summary */}
          <div className="grid grid-cols-2 gap-3" style={{ marginTop: keypadOpen ? 10 : 0, marginBottom: 10 }}>
            <div>
              <div style={{ fontSize: 11, color: '#7d8596', marginBottom: 2 }}>To Win</div>
              <div className="mono" style={{ fontSize: 14, fontWeight: 600, color: preview ? '#57f287' : '#f3f4f6', fontVariantNumeric: 'tabular-nums' }}>
                {preview ? fmtMoney(preview.toWinCents) : '--'}
              </div>
            </div>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: 11, color: '#7d8596', marginBottom: 2 }}>Total Payout</div>
              <div className="mono" style={{ fontSize: 14, fontWeight: 600, color: '#ffffff', fontVariantNumeric: 'tabular-nums' }}>
                {preview ? fmtMoney(preview.payoutCents) : '--'}
              </div>
            </div>
          </div>

          {/* Row 3: Compact Profit Boost switch + Place Bet CTA + validation */}
          {joined && boostEligible(slip.kind) && (() => {
            const pctRaw = rules.profitBoostBp / 100
            const pct = Number.isInteger(pctRaw) ? String(pctRaw) : pctRaw.toFixed(1)
            const disabled = boostsRemaining === 0 && !slip.boost
            const label = disabled ? 'Profit boost \u00b7 none left' : `Profit boost +${pct}% \u00b7 ${boostsRemaining} left`
            const pills = boostPills(boostsRemaining, rules.profitBoostsPerPlayer)
            return (
              <div style={{ marginBottom: 8 }}>
                <button
                  type="button"
                  role="switch"
                  aria-checked={slip.boost}
                  disabled={disabled}
                  onClick={() => { if (!disabled) onBoost(!slip.boost) }}
                  className="mono contest-chip flex items-center justify-between w-full"
                  style={{
                    minHeight: 38,
                    padding: '0 12px',
                    fontSize: 12,
                    fontWeight: 600,
                    borderRadius: 6,
                    border: `1px solid ${slip.boost ? 'rgba(87, 242, 135, 0.45)' : '#1e2230'}`,
                    background: slip.boost ? 'rgba(87, 242, 135, 0.08)' : '#171a24',
                    color: slip.boost ? '#f3f4f6' : '#d1d5db',
                    opacity: disabled ? 0.45 : 1,
                    cursor: disabled ? 'not-allowed' : 'pointer',
                  }}
                >
                  <span>{label}</span>
                  <span className="inline-flex items-center gap-2 shrink-0">
                    <span
                      style={{
                        fontSize: 11,
                        fontWeight: 700,
                        color: slip.boost ? '#57f287' : '#7d8596',
                      }}
                    >
                      {slip.boost ? `ON \u00b7 +${pct}%` : 'OFF'}
                    </span>
                    <span
                      aria-hidden="true"
                      style={{
                        width: 34,
                        height: 20,
                        borderRadius: 999,
                        padding: 2,
                        display: 'inline-flex',
                        alignItems: 'center',
                        justifyContent: slip.boost ? 'flex-end' : 'flex-start',
                        background: slip.boost ? 'rgba(87, 242, 135, 0.22)' : '#11131a',
                        border: `1px solid ${slip.boost ? '#57f287' : '#2e3446'}`,
                        transition: 'background-color 120ms ease, border-color 120ms ease',
                      }}
                    >
                      <span
                        style={{
                          width: 14,
                          height: 14,
                          borderRadius: 999,
                          background: slip.boost ? '#57f287' : '#7d8596',
                        }}
                      />
                    </span>
                  </span>
                </button>
                <div aria-hidden="true" style={{ display: 'flex', gap: 4, marginTop: 8 }}>
                  {pills.map((lit, i) => {
                    const spokenFor = slip.boost && boostsRemaining > 0 && i === Math.min(pills.length, boostsRemaining) - 1
                    return (
                      <span
                        key={i}
                        style={{
                          width: 22,
                          height: 8,
                          borderRadius: 999,
                          background: spokenFor ? 'rgba(87, 242, 135, 0.35)' : lit ? '#57f287' : '#11131a',
                          border: `1px solid ${lit ? '#57f287' : '#2e3446'}`,
                        }}
                      />
                    )
                  })}
                </div>
                <p style={{ fontSize: 11, color: '#7d8596', margin: '6px 0 0' }}>
                  {`${boostsRemaining} of ${rules.profitBoostsPerPlayer} left \u00b7 straights and parlays only`}
                </p>
              </div>
            )
          })()}

          <button
            type="button"
            disabled={!ready}
            onClick={() => {
              if (!ready || stake == null) return
              const r = onPlace(stake)
              if (r instanceof Promise) {
                void r.then(ok => { if (ok) { onStakeRaw(defaultStake); setStakeTouched(false); setKeypadOpen(false) } })
              } else {
                onStakeRaw(defaultStake)
                setStakeTouched(false)
                setKeypadOpen(false)
              }
            }}
            className="btn-primary"
            style={{
              width: '100%',
              minHeight: 46,
              fontSize: 14,
              fontWeight: 700,
              color: '#090a0f',
              background: '#57f287',
              opacity: ready ? 1 : 0.45,
              cursor: ready ? 'pointer' : 'not-allowed',
            }}
          >
            {busy ? 'Placing...' : ready ? `Place Bet \u00b7 ${fmtMoney(preview!.riskCents)}` : 'Place Bet'}
          </button>

          {(notice || (!ready && (stake != null || stakeTouched))) && (
            <p role="status" className="mono" style={{ fontSize: 11, color: notice || !ready ? '#facc15' : '#7d8596', margin: '6px 0 0', lineHeight: 1.3 }}>
              {notice ?? issue}
            </p>
          )}
        </div>
      )}
    </section>
  )
}
