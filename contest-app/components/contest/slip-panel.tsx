'use client'
/**
 * Staged bet slip (Ruling Section 4):
 * - No five permanent tabs.
 * - 1 pick = Straight (no switcher, one-line prompt noting tapping another game starts a parlay).
 * - 2 same-game picks = SGP (no cross-game pills, server-priced pair odds).
 * - 2+ cross-game picks = 3-pill segmented control (Parlay | Teaser | Round Robin), defaulting to Parlay;
 *   incompatible options stay disabled with a one-line explanation underneath.
 * - Clear all button (44px target) in the sheet header.
 */
import { useEffect, useState } from 'react'
import { stepLine } from '@/lib/contest/margin'
import { sgpPairOk, sgpPrice } from '@/lib/contest/sgp'
import { boostedDecimal, decimalToAmerican, fmtLineSigned, fmtMoney, parseDollars } from '@/lib/contest/odds'
import { useFmtPrice } from './odds-format'
import {
  makePick, previewParlay, previewRobin, previewSgp, previewStraight, previewTeaser, robinBreakdown, robinCount, slipIssue, teaserPointOptions, teasedLine, type Preview, type SlipState,
} from '@/lib/contest/slip'
import type { BetKind, BoardGame, ContestRules, Pick, Receipt } from '@/lib/contest/types'
import { KIND_LABEL } from './bets-table'
import { BetReceipt } from './receipt'

const EXTRA_KINDS: { kind: BetKind; label: string }[] = [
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

/** Alt line control for one pick: step the number half a point either way or reset to Main. */
function AltLine({ pick, game, rules, onLine }: { pick: Pick; game: BoardGame; rules: ContestRules; onLine: (from: Pick, to: Pick) => void }) {
  const main = makePick(game, pick.market, pick.side)
  const down = stepLine(game, pick, -1, rules)
  const up = stepLine(game, pick, 1, rules)
  const isAlt = main != null && main.line !== pick.line
  const btn: React.CSSProperties = { minWidth: 44, minHeight: 44, fontSize: 16, borderRadius: 6, border: '1px solid #1e2230', background: '#171a24', color: '#f3f4f6' }
  const word = pick.market === 'total' ? 'total' : 'spread'
  return (
    <div className="flex items-center gap-2 mt-1.5" role="group" aria-label={`Alt line for ${word}`}>
      <button type="button" aria-label={`Lower the ${word} to ${down?.line ?? ''}`} disabled={!down} onClick={() => down && onLine(pick, down)} className="mono contest-chip" style={{ ...btn, opacity: down ? 1 : 0.4 }}>&minus;</button>
      <button type="button" aria-label={`Raise the ${word} to ${up?.line ?? ''}`} disabled={!up} onClick={() => up && onLine(pick, up)} className="mono contest-chip" style={{ ...btn, opacity: up ? 1 : 0.4 }}>+</button>
      <span className="mono" style={{ fontSize: 11, color: '#7d8596' }}>{isAlt ? 'Alt line' : 'Main line'}</span>
      {isAlt && main && <button type="button" onClick={() => onLine(pick, main)} className="mono contest-chip" style={{ marginLeft: 'auto', fontSize: 12, color: '#9ca3af', minHeight: 44, padding: '0 8px' }}>Main</button>}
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
}) {
  const fmtPrice = useFmtPrice()
  const byId = new Map(games.map(g => [g.id, g]))
  const stake = parseDollars(stakeRaw)
  const n = slip.picks.length
  const distinctGames = new Set(slip.picks.map(p => p.gameId)).size
  const isSameGamePair = n === 2 && distinctGames === 1
  const isExtraKind = slip.kind === 'teaser' || slip.kind === 'round_robin' || slip.kind === 'sgp'
  const [drawerOpen, setDrawerOpen] = useState(isExtraKind)

  useEffect(() => {
    if (isExtraKind) setDrawerOpen(true)
    else if (n < 2) setDrawerOpen(false)
  }, [isExtraKind, n])

  const sgpEligible = isSameGamePair && rules.sgpEnabled && sgpPairOk(slip.picks)
  const sgpDisabledReason = !sgpEligible
    ? (distinctGames !== 1 ? 'SGPs require 2 legs from the same game.' : 'SGP requires a spread or moneyline paired with the total.')
    : null

  const teaserPts = teaserPointOptions(rules)
  const teaserDisabledReason =
    slip.picks.some(p => p.market === 'ml')
      ? 'Teasers are spreads and totals only.'
      : n < rules.teaserMinLegs || n > rules.teaserMaxLegs || teaserPts.length === 0
        ? `Teasers require ${rules.teaserMinLegs} to ${rules.teaserMaxLegs} legs.`
        : null
  const robinDisabledReason =
    distinctGames < n
      ? 'Round robins require picks from different games.'
      : n < rules.roundRobinMinPicks
        ? `Round robins need ${rules.roundRobinMinPicks}+ picks.`
        : n > rules.roundRobinMaxPicks
          ? `Round robins allow at most ${rules.roundRobinMaxPicks} picks.`
          : null

  const issue =
    stake == null
      ? (n === 0 ? 'Add a pick' : 'Enter a stake')
      : slipIssue(slip, stake, balanceCents, rules, byId.get(slip.picks[0]?.gameId), new Set(games.filter(g => g.halftime?.open).map(g => g.id)))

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
      pv = previewParlay(slip.picks, stake, bp)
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

  if (receipt) return <section aria-label="Bet Slip" style={PANEL}><BetReceipt receipt={receipt} games={games} onDone={onDoneReceipt} onViewBets={onViewBets} /></section>

  const headerTitle = n === 0 ? 'Bet Slip' : KIND_LABEL[slip.kind]

  return (
    <section aria-label="Bet Slip" style={PANEL}>
      {/* Sheet header */}
      <div className="flex items-center justify-between" style={{ padding: '8px 12px', borderBottom: '1px solid #1e2230' }}>
        <div className="flex items-center gap-2 min-w-0">
          <h2 style={{ fontSize: 15, fontWeight: 700, margin: 0 }}>{headerTitle}</h2>
          {n > 0 && <span className="mono" style={{ fontSize: 12, color: '#7d8596', fontWeight: 500 }}>{n}</span>}
          <span className="mono" title="Contest bets use play money. Nothing is wagered." style={{ fontSize: 11, color: '#9ca3af', border: '1px solid #2e3446', borderRadius: 4, padding: '1px 6px' }}>Play money</span>
          {joined && <span className="mono" style={{ fontSize: 11, color: '#9ca3af' }}>{boostsRemaining} {boostsRemaining === 1 ? 'boost' : 'boosts'} left</span>}
        </div>
        <span
          className="mono"
          aria-label={`Available balance ${fmtMoney(balanceCents)}`}
          style={{ fontSize: 12, color: '#9ca3af', marginLeft: 'auto', whiteSpace: 'nowrap', flexShrink: 0, paddingLeft: 8 }}
        >
          {fmtMoney(balanceCents)}
        </span>
        {n > 0 && (
          <button
            type="button"
            onClick={() => { onClear(); onStakeRaw('') }}
            className="contest-link"
            style={{ fontSize: 12, fontWeight: 600, color: '#9ca3af', minWidth: 44, minHeight: 44, padding: '0 6px', background: 'transparent', border: 'none', cursor: 'pointer' }}
          >
            Clear all
          </button>
        )}
      </div>

      {/* Two-option segmented header: Straight | Parlay */}
      {n >= 1 && (
        <div style={{ padding: '8px 12px', borderBottom: '1px solid #1e2230' }}>
          <div role="group" aria-label="Bet type" className="grid grid-cols-2 gap-1" style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3 }}>
            {[
              { kind: 'straight' as const, label: 'Straight', disabled: n > 1 },
              { kind: 'parlay' as const, label: 'Parlay', disabled: n < 2 || distinctGames < n },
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
                    minHeight: 40,
                    fontSize: 12,
                    fontWeight: 600,
                    borderRadius: 4,
                    border: 'none',
                    background: active ? '#1b1f2b' : 'transparent',
                    color: opt.disabled ? '#4b5469' : active ? '#f3f4f6' : '#9ca3af',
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

      {n === 0 ? (
        <p style={{ padding: '24px 14px', fontSize: 13, color: '#7d8596', margin: 0, textAlign: 'center' }}>
          Select a price on the board to start a slip.
        </p>
      ) : (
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
                    <button type="button" aria-label={`Remove ${d.who}`} onClick={() => onRemove(p)} style={{ fontSize: 16, lineHeight: 1, color: '#7d8596', minWidth: 44, minHeight: 44, background: 'transparent', border: 'none', cursor: 'pointer' }}>&times;</button>
                  </div>
                </div>
                {canAlt && g && <AltLine pick={p} game={g} rules={rules} onLine={onLine} />}
              </li>
            )
          })}
        </ul>
      )}

      {/* Expandable Teaser, Round Robin, or SGP drawer when 2+ legs */}
      {n >= 2 && (
        <div style={{ borderBottom: '1px solid #1e2230' }}>
          <button
            type="button"
            aria-expanded={drawerOpen}
            onClick={() => setDrawerOpen(o => !o)}
            className="contest-chip flex items-center justify-between w-full"
            style={{
              height: 44,
              padding: '0 12px',
              background: 'transparent',
              border: 'none',
              color: isExtraKind ? '#f3f4f6' : '#9ca3af',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            <span>Teaser, Round Robin, or SGP</span>
            <span className="mono" style={{ fontSize: 11, color: isExtraKind ? 'var(--signal)' : '#7d8596' }}>
              {isExtraKind ? KIND_LABEL[slip.kind] : drawerOpen ? 'Hide' : 'More'}
            </span>
          </button>

          {drawerOpen && (
            <div style={{ padding: '0 12px 10px' }}>
              <div role="group" aria-label="More bet types" className="grid grid-cols-3 gap-1" style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3 }}>
                {EXTRA_KINDS.map(k => {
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
                        minHeight: 40,
                        fontSize: 12,
                        fontWeight: 600,
                        borderRadius: 4,
                        border: 'none',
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

              {/* SGP pair pricing */}
              {slip.kind === 'sgp' && (
                <div style={{ marginTop: 10 }}>
                  <div className="flex items-center justify-between mono" style={{ fontSize: 13 }}>
                    <span style={{ color: '#7d8596' }}>Ticket price</span>
                    <b data-testid="sgp-price">{sgpPrice(slip.picks, byId.get(slip.picks[0].gameId), rules) == null ? '--' : fmtPrice(sgpPrice(slip.picks, byId.get(slip.picks[0].gameId), rules))}</b>
                  </div>
                  <p style={{ fontSize: 12, color: '#7d8596', margin: '6px 0 0' }}>
                    Priced as a pair, not the product of the two lines. Main lines only. Not offered for cash out.
                  </p>
                </div>
              )}

              {/* Teaser points chips */}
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
                          minHeight: 44,
                          minWidth: 52,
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
                    Points move every leg in your favor and all legs must hit.
                  </p>
                </div>
              )}

              {/* Round Robin chips */}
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
                            minHeight: 44,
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
                    Your picks split into smaller parlays so one loss does not void the whole ticket. Stake applies per parlay.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Stake + Summary + Submit */}
      {n > 0 && (
        <div style={{ padding: 12 }}>
          <label htmlFor="contest-stake" style={{ fontSize: 12, color: '#7d8596', display: 'block', marginBottom: 6 }}>
            {slip.kind === 'round_robin' ? 'Stake per parlay' : slip.kind === 'straight' && n > 1 ? 'Stake per bet' : 'Stake'}
          </label>
          <div className="flex items-center gap-2">
            <input
              id="contest-stake"
              inputMode="decimal"
              autoComplete="off"
              value={stakeRaw}
              onChange={e => onStakeRaw(e.target.value)}
              placeholder="0.00"
              className="mono"
              style={{ flex: 1, minWidth: 0, height: 44, padding: '0 10px', fontSize: 16, borderRadius: 6, background: '#1b1f2b', border: '1px solid #2e3446', color: '#f3f4f6' }}
            />
          </div>
          <div className="flex flex-wrap gap-2" style={{ marginTop: 8 }}>
            {quick.map(c => (
              <button
                key={c}
                type="button"
                aria-label={`Add $${c / 100} to stake`}
                onClick={() => addStake(c)}
                className="mono contest-chip"
                style={{ fontSize: 12, minHeight: 44, minWidth: 44, padding: '0 10px', borderRadius: 6, border: '1px solid #1e2230', background: '#171a24', color: '#f3f4f6' }}
              >
                +${c / 100}
              </button>
            ))}
            {stakeRaw !== '' && (
              <button
                type="button"
                onClick={() => onStakeRaw('')}
                className="mono contest-chip"
                style={{ fontSize: 12, minHeight: 44, minWidth: 44, padding: '0 10px', borderRadius: 6, border: '1px solid #1e2230', background: 'transparent', color: '#7d8596' }}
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
              <div style={{ marginTop: 12 }}>
                <button
                  type="button"
                  role="switch"
                  aria-checked={slip.boost}
                  disabled={disabled}
                  onClick={() => { if (!disabled) onBoost(!slip.boost) }}
                  className="mono contest-chip flex items-center justify-between w-full"
                  style={{
                    minHeight: 44,
                    padding: '0 12px',
                    fontSize: 12,
                    fontWeight: 600,
                    borderRadius: 6,
                    border: `1px solid ${slip.boost ? 'var(--signal)' : '#1e2230'}`,
                    background: slip.boost ? 'var(--win-wash)' : '#171a24',
                    color: slip.boost ? 'var(--signal)' : '#f3f4f6',
                    opacity: disabled ? 0.45 : 1,
                    cursor: disabled ? 'not-allowed' : 'pointer',
                  }}
                >
                  <span>{label}</span>
                  <span>{slip.boost ? 'ON' : 'OFF'}</span>
                </button>
              </div>
            )
          })()}

          <dl className="mono" style={{ margin: '14px 0 0', display: 'grid', gridTemplateColumns: '1fr auto', rowGap: 6, fontSize: 13 }}>
            {(slip.kind === 'round_robin' || (slip.kind === 'straight' && n > 1)) && (
              <><dt style={{ color: '#7d8596' }}>{slip.kind === 'round_robin' ? 'Parlays' : 'Bets'}</dt><dd style={{ margin: 0, textAlign: 'right' }}>{bets}</dd></>
            )}
            {boostedOdds && (
              <><dt style={{ color: '#7d8596' }}>Boosted odds</dt><dd style={{ margin: 0, textAlign: 'right', color: 'var(--signal)' }}>{boostedOdds}</dd></>
            )}
            <dt style={{ color: '#7d8596' }}>{slip.kind === 'round_robin' ? 'Total risk' : 'Risk'}</dt><dd style={{ margin: 0, textAlign: 'right' }}>{preview ? fmtMoney(preview.riskCents) : '--'}</dd>
            <dt style={{ color: '#7d8596' }}>{slip.kind === 'round_robin' ? 'To win (all picks)' : 'To win'}</dt><dd style={{ margin: 0, textAlign: 'right', color: preview ? 'var(--signal)' : undefined }}>{preview ? fmtMoney(preview.toWinCents) : '--'}</dd>
            <dt style={{ color: '#7d8596' }}>Payout</dt><dd style={{ margin: 0, textAlign: 'right' }}>{preview ? fmtMoney(preview.payoutCents) : '--'}</dd>
          </dl>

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
            style={{ width: '100%', height: 44, marginTop: 14, fontSize: 14, fontWeight: 600, opacity: ready ? 1 : 0.45, cursor: ready ? 'pointer' : 'not-allowed' }}
          >
            {busy ? 'Placing' : ready ? `Place Bet \u00b7 ${fmtMoney(preview!.riskCents)}` : 'Place Bet'}
          </button>
          <p role="status" className="mono" style={{ fontSize: 12, color: notice || !ready ? '#facc15' : '#7d8596', margin: '8px 0 0', minHeight: 16 }}>
            {notice ?? (ready ? 'Picks stay hidden from others until kickoff.' : issue)}
          </p>
        </div>
      )}
    </section>
  )
}
