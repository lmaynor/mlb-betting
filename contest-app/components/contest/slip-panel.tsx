'use client'
/**
 * Staged bet slip:
 * - Strict 3-zone flex column (fixed top header, independently scrollable body, sticky bottom footer).
 * - Compact single-line sub-header ({n} Selections | $avail + Clear).
 * - Context-aware Teaser / Round Robin / SGP drawer (SGP shown only when 2+ legs share a game).
 * - Compact 32px inline AltLine stepper, $-prefixed Stake input, interactive Boost pill switch.
 */
import { useEffect, useState } from 'react'
import { stepLine } from '@/lib/contest/margin'
import { boostedDecimal, decimalToAmerican, fmtLineSigned, fmtMoney, parlayDecimal, parseDollars } from '@/lib/contest/odds'
import { sgpPairOk, sgpPrice, ticketPrice } from '@/lib/contest/sgp'
import {
  hasSameGameLegs, makePick, previewParlay, previewRobin, previewSgp, previewStraight, previewTeaser,
  robinBreakdown, robinCount, slipIssue, teaserPointOptions, teaserPrice, teasedLine, type Preview, type SlipState,
} from '@/lib/contest/slip'
import type { BetKind, BoardGame, ContestRules, Pick, Receipt } from '@/lib/contest/types'
import { KIND_LABEL } from './bets-table'
import { useFmtPrice } from './odds-format'
import { BetReceipt } from './receipt'

const BASE_EXTRA_KINDS: { kind: BetKind; label: string }[] = [
  { kind: 'teaser', label: 'Teaser' },
  { kind: 'round_robin', label: 'Round Robin' },
  { kind: 'sgp', label: 'SGP' },
]

const QUICK = [2_500, 5_000, 10_000, 25_000]
const QUICK_ROBIN = [500, 1_000, 2_500, 5_000]
const toInput = (cents: number) => (cents / 100).toFixed(2).replace(/\.?0+$/, '')
const PANEL: React.CSSProperties = { background: '#11131a', border: '1px solid #1e2230', borderRadius: 8 }

function describe(p: Pick, g: BoardGame | undefined, points = 0): { who: string; what: string } {
  const team = g ? (p.side === 'home' ? g.home.name : g.away.name) : '?'
  const line = points ? teasedLine(p, points) : p.line
  if (p.market === 'total') return { who: `${p.side === 'over' ? 'Over' : 'Under'} ${line}`, what: g ? `${g.away.abbr} @ ${g.home.abbr}` : '' }
  if (p.market === 'spread') return { who: `${team} ${fmtLineSigned(line)}`, what: g ? `${g.away.abbr} @ ${g.home.abbr}` : '' }
  return { who: `${team} to win`, what: g ? `${g.away.abbr} @ ${g.home.abbr}` : '' }
}

/** Compact inline 32px alt-line stepper for spread/total picks. */
function AltLine({ pick, game, rules, onLine }: { pick: Pick; game: BoardGame; rules: ContestRules; onLine: (from: Pick, to: Pick) => void }) {
  const main = makePick(game, pick.market, pick.side)
  const down = stepLine(game, pick, -1, rules)
  const up = stepLine(game, pick, 1, rules)
  const isAlt = main != null && main.line !== pick.line
  const btn: React.CSSProperties = {
    minWidth: 36,
    height: 32,
    fontSize: 15,
    fontWeight: 600,
    borderRadius: 6,
    border: '1px solid #1e2230',
    background: '#171a24',
    color: '#f3f4f6',
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    cursor: 'pointer',
  }
  const word = pick.market === 'total' ? 'total' : 'spread'
  const altText = pick.market === 'total' ? `${pick.line}` : fmtLineSigned(pick.line)
  return (
    <div className="flex items-center gap-2 mt-1.5" style={{ height: 32 }} role="group" aria-label={`Alt line for ${word}`}>
      <button
        type="button"
        aria-label={`Lower the ${word} to ${down?.line ?? ''}`}
        disabled={!down}
        onClick={() => down && onLine(pick, down)}
        className="mono contest-chip"
        style={{ ...btn, opacity: down ? 1 : 0.4, cursor: down ? 'pointer' : 'default' }}
      >
        &minus;
      </button>
      <span className="mono" style={{ fontSize: 11, fontWeight: isAlt ? 600 : 500, color: isAlt ? '#57f287' : '#7d8596', minWidth: 66, textAlign: 'center' }}>
        {isAlt ? `Alt: ${altText}` : 'Main line'}
      </span>
      <button
        type="button"
        aria-label={`Raise the ${word} to ${up?.line ?? ''}`}
        disabled={!up}
        onClick={() => up && onLine(pick, up)}
        className="mono contest-chip"
        style={{ ...btn, opacity: up ? 1 : 0.4, cursor: up ? 'pointer' : 'default' }}
      >
        +
      </button>
      {isAlt && main && (
        <button
          type="button"
          onClick={() => onLine(pick, main)}
          className="mono contest-link"
          style={{ marginLeft: 'auto', fontSize: 11, color: '#9ca3af', height: 32, padding: '0 6px', background: 'transparent', border: 'none', cursor: 'pointer' }}
        >
          Main
        </button>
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

  useEffect(() => {
    if (isExtraKind) setDrawerOpen(true)
    else if (n < 2) setDrawerOpen(false)
  }, [isExtraKind, n])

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
  const quick = slip.kind === 'round_robin' ? QUICK_ROBIN : QUICK
  const addStake = (c: number) => onStakeRaw(toInput((stake ?? 0) + c))

  const boostBp = slip.boost ? rules.profitBoostBp : 0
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
  const isSingleBetKind = (slip.kind === 'straight' && n === 1) || slip.kind === 'parlay' || slip.kind === 'teaser' || slip.kind === 'sgp'
  const basePreview = slip.boost && isSingleBetKind ? computePreview(0) : null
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
    if (slip.kind === 'parlay') return `${n}-Leg Parlay`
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
          : { maxHeight: 'calc(100vh - 80px)' }),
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
                onClick={() => { onClear(); onStakeRaw('') }}
                className="contest-link"
                style={{ fontSize: 12, fontWeight: 600, color: '#9ca3af', minHeight: 32, padding: '0 4px', background: 'transparent', border: 'none', cursor: 'pointer' }}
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
            {n === 1 && (
              <p style={{ fontSize: 12, color: '#7d8596', margin: '6px 0 0' }}>
                Tap another game to start a parlay.
              </p>
            )}
          </div>
        )}
      </div>

      {/* 2. Independently Scrollable Body */}
      <div style={{ flex: 1, overflowY: 'auto', minHeight: 0, WebkitOverflowScrolling: 'touch' }}>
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
                const canAlt = !!g && !g.halftime?.open && rules.altLinesEnabled && slip.kind !== 'teaser' && slip.kind !== 'sgp' && (p.market === 'spread' || p.market === 'total')
                const moved = movedKeys?.has(`${p.gameId}-${p.market}-${p.side}`) ?? false
                return (
                  <li
                    key={`${p.gameId}-${p.market}-${p.side}`}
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
                        <button type="button" aria-label={`Remove ${d.who}`} onClick={() => onRemove(p)} style={{ fontSize: 16, lineHeight: 1, color: '#7d8596', minWidth: 36, minHeight: 36, background: 'transparent', border: 'none', cursor: 'pointer' }}>&times;</button>
                      </div>
                    </div>
                    {canAlt && g && <AltLine pick={p} game={g} rules={rules} onLine={onLine} />}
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

            {/* Stake input & Profit Boost */}
            <div style={{ padding: 12 }}>
              <label htmlFor="contest-stake" style={{ fontSize: 12, color: '#7d8596', display: 'block', marginBottom: 6 }}>
                {slip.kind === 'round_robin' ? 'Stake per parlay' : slip.kind === 'straight' && n > 1 ? 'Stake per bet' : 'Stake'}
              </label>
              <div
                className="flex items-center"
                style={{
                  height: 44,
                  borderRadius: 6,
                  background: '#1b1f2b',
                  border: '1px solid #2e3446',
                  padding: '0 10px',
                }}
              >
                <span className="mono" aria-hidden="true" style={{ color: '#7d8596', fontSize: 15, marginRight: 6 }}>$</span>
                <input
                  id="contest-stake"
                  inputMode="decimal"
                  autoComplete="off"
                  value={stakeRaw}
                  onChange={e => onStakeRaw(e.target.value)}
                  placeholder="0.00"
                  className="mono"
                  style={{
                    flex: 1,
                    minWidth: 0,
                    height: '100%',
                    fontSize: 16,
                    background: 'transparent',
                    border: 'none',
                    outline: 'none',
                    color: '#f3f4f6',
                  }}
                />
              </div>
              <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar" style={{ marginTop: 8 }}>
                {quick.map(c => (
                  <button
                    key={c}
                    type="button"
                    aria-label={`Add $${c / 100} to stake`}
                    onClick={() => addStake(c)}
                    className="mono contest-chip shrink-0"
                    style={{ fontSize: 12, height: 34, padding: '0 10px', borderRadius: 6, border: '1px solid #1e2230', background: '#171a24', color: '#f3f4f6', cursor: 'pointer' }}
                  >
                    +${c / 100}
                  </button>
                ))}
                {stakeRaw !== '' && (
                  <button
                    type="button"
                    onClick={() => onStakeRaw('')}
                    className="mono contest-chip shrink-0"
                    style={{ fontSize: 12, height: 34, padding: '0 10px', borderRadius: 6, border: '1px solid #1e2230', background: 'transparent', color: '#7d8596', cursor: 'pointer' }}
                  >
                    Reset
                  </button>
                )}
              </div>

              {joined && (() => {
                const pctRaw = rules.profitBoostBp / 100
                const pct = Number.isInteger(pctRaw) ? String(pctRaw) : pctRaw.toFixed(1)
                const disabled = boostsRemaining === 0 && !slip.boost
                const label = disabled ? 'Profit boost \u00b7 none left' : `Profit boost +${pct}% \u00b7 ${boostsRemaining} left`
                return (
                  <div style={{ marginTop: 10 }}>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={slip.boost}
                      disabled={disabled}
                      onClick={() => { if (!disabled) onBoost(!slip.boost) }}
                      className="mono contest-chip flex items-center justify-between w-full"
                      style={{
                        minHeight: 42,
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
                      <span
                        style={{
                          padding: '3px 8px',
                          borderRadius: 999,
                          fontSize: 11,
                          fontWeight: 700,
                          border: `1px solid ${slip.boost ? 'rgba(87, 242, 135, 0.45)' : '#2e3446'}`,
                          background: slip.boost ? 'rgba(87, 242, 135, 0.16)' : '#11131a',
                          color: slip.boost ? '#57f287' : '#7d8596',
                        }}
                      >
                        {slip.boost ? `ON \u00b7 +${pct}%` : 'OFF'}
                      </span>
                    </button>
                  </div>
                )
              })()}
            </div>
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
          <div className="mono flex items-center justify-between gap-2" style={{ fontSize: 12, marginBottom: 8 }}>
            <span style={{ color: '#f3f4f6', fontWeight: 600, whiteSpace: 'nowrap' }}>
              {footerModeLabel}{combinedOddsStr ? ` \u00b7 ${combinedOddsStr}` : ''}
            </span>
            <div className="flex items-center gap-3 shrink-0" style={{ fontVariantNumeric: 'tabular-nums' }}>
              <span>
                <span style={{ color: '#7d8596' }}>To Win </span>
                <span style={{ color: preview ? '#57f287' : '#f3f4f6', fontWeight: 600 }}>
                  {preview ? fmtMoney(preview.toWinCents) : '--'}
                </span>
              </span>
              <span>
                <span style={{ color: '#7d8596' }}>Total Payout </span>
                <span style={{ color: '#f3f4f6', fontWeight: 600 }}>
                  {preview ? fmtMoney(preview.payoutCents) : '--'}
                </span>
              </span>
            </div>
          </div>

          <button
            type="button"
            disabled={!ready}
            onClick={() => {
              if (!ready || stake == null) return
              const r = onPlace(stake)
              if (r instanceof Promise) {
                void r.then(ok => { if (ok) onStakeRaw('') })
              } else {
                onStakeRaw('')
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

          {(notice || !ready) && (
            <p role="status" className="mono" style={{ fontSize: 11, color: notice || !ready ? '#facc15' : '#7d8596', margin: '6px 0 0', lineHeight: 1.3 }}>
              {notice ?? issue}
            </p>
          )}
        </div>
      )}
    </section>
  )
}
