'use client'
/**
 * My Bets (with inline cash-out confirm and Bet Again) and Pool (Ruling Section 5):
 * - Pool top hairline bar states exact count of concealed tickets ("X bets on upcoming games are hidden until kickoff").
 * - Revealed bets grouped under started/finished game headers.
 * - Collapsed-by-default "Locked until kickoff" section listing each upcoming matchup with kickoff time and hidden ticket count.
 */
import { Fragment, useState } from 'react'
import { fmtLineSigned, fmtMoney } from '@/lib/contest/odds'
import { fmtOdds, type OddsFormat } from '@/lib/contest/format'
import { useOddsFormat } from './odds-format'
import { CASHOUT_REASON_TEXT, cashoutGroup } from '@/lib/contest/cashout'
import { gameClosed, makePick } from '@/lib/contest/slip'
import { boostedPricePair, LEG_DOT_COLOR, legDot, liveStripRows, poolSettledLine, ticketCardModel } from '@/lib/contest/tickets'
import type { BetKind, BetStatus, BoardGame, ContestRules, PlacedBet, PoolBet } from '@/lib/contest/types'

const TH_BETS: React.CSSProperties = { fontSize: 11, fontWeight: 600, color: '#7d8596', background: '#11131a', padding: '9px 10px', borderBottom: '1px solid #1e2230', position: 'sticky', top: 0, textAlign: 'left', whiteSpace: 'nowrap' }
const TH_POOL: React.CSSProperties = { fontSize: 11, fontWeight: 600, color: '#7d8596', background: '#11131a', padding: '9px 10px', borderBottom: '1px solid #1e2230', position: 'sticky', top: 0, textAlign: 'left', whiteSpace: 'nowrap' }
const TD: React.CSSProperties = { fontSize: 13, color: '#f3f4f6', padding: '9px 10px', borderBottom: '1px solid #1e2230', verticalAlign: 'top' }
const WRAP: React.CSSProperties = { background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, overflow: 'hidden' }
export const KIND_LABEL: Record<BetKind, string> = { straight: 'Straight', parlay: 'Parlay', teaser: 'Teaser', round_robin: 'Round Robin', sgp: 'SGP', sgpx: 'SGPx' }
const STATUS_TONE: Record<BetStatus, string> = { pending: '#9ca3af', won: '#57f287', lost: '#ef4444', push: '#94a3b8', void: '#94a3b8', cashed_out: '#9ca3af' }

export const StatusText = ({ s, label }: { s: BetStatus; label?: string }) => (
  <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: STATUS_TONE[s] }}>{label ?? s.replace('_', ' ').toUpperCase()}</span>
)

type LegLike = { gameId: number; market: 'spread' | 'total' | 'ml'; side: 'home' | 'away' | 'over' | 'under'; line: number | null; price: number }
export function legText(l: LegLike, byId: Map<number, BoardGame>, format: OddsFormat = 'american'): string {
  const fmtPrice = (p: number) => fmtOdds(p, format)
  const g = byId.get(l.gameId)
  const team = g ? (l.side === 'home' ? g.home.abbr : g.away.abbr) : '?'
  if (l.market === 'total') return `${l.side === 'over' ? 'Over' : 'Under'} ${l.line} (${g ? `${g.away.abbr}@${g.home.abbr}` : '?'}) ${fmtPrice(l.price)}`
  if (l.market === 'spread') return `${team} ${fmtLineSigned(l.line)} ${fmtPrice(l.price)}`
  return `${team} ML ${fmtPrice(l.price)}`
}

interface Row { key: string; kind: BetKind; label: string; stake: number; toWin: number; status: BetStatus; statusLabel?: string; legs: PlacedBet['legs']; children?: PlacedBet[]; bets: PlacedBet[] }

function fold(bets: PlacedBet[]): Row[] {
  const rows: Row[] = []
  const groups = new Map<string, PlacedBet[]>()
  for (const b of bets) {
    if (b.groupId) { (groups.get(b.groupId) ?? groups.set(b.groupId, []).get(b.groupId)!).push(b); continue }
    rows.push({ key: b.id, kind: b.kind, label: KIND_LABEL[b.kind], stake: b.stakeCents, toWin: b.toWinCents, status: b.status, legs: b.legs, bets: [b] })
  }
  for (const [id, kids] of groups) {
    const n = (s: BetStatus) => kids.filter(k => k.status === s).length
    const won = n('won'), lost = n('lost'), open = n('pending'), cashed = n('cashed_out')
    const uniq = new Map(kids.flatMap(k => k.legs).map(l => [`${l.gameId}${l.market}${l.side}`, l]))
    const tail = cashed ? ` ${cashed} CASHED OUT` : ''
    rows.push({
      key: id,
      kind: 'round_robin',
      label: `Round Robin \u00b7 ${kids.length} parlays`,
      stake: kids.reduce((a, k) => a + k.stakeCents, 0),
      toWin: kids.reduce((a, k) => a + k.toWinCents, 0),
      status: open ? 'pending' : cashed === kids.length ? 'cashed_out' : won ? 'won' : 'lost',
      statusLabel: open ? `${open} OPEN${tail}` : cashed === kids.length ? 'CASHED OUT' : `${won} WON ${lost} LOST${tail}`,
      legs: [...uniq.values()],
      children: kids,
      bets: kids,
    })
  }
  return rows
}

const BTN: React.CSSProperties = { fontSize: 12, fontWeight: 600, padding: '6px 10px', minHeight: 44, borderRadius: 6, border: '1px solid #2e3446', background: '#171a24', color: '#f3f4f6' }

/** A refused cash out is explained HERE, under the bet it belongs to. Before this, the
 * refusal went to the one notice line at the end of the whole bets list while the
 * confirm control silently collapsed back to the plain button, so the member saw the
 * tap "do nothing" (Bry, Jan 1, 2027). */
const ROW_ERROR_STYLE: React.CSSProperties = { fontSize: 12, color: '#f87171', marginTop: 6 }

function CashoutControl({
  row,
  rules,
  byId,
  now,
  confirming,
  setConfirming,
  onConfirm,
  error,
}: {
  row: Row
  rules: ContestRules
  byId: Map<number, BoardGame>
  now: number
  confirming: boolean
  setConfirming: (key: string | null) => void
  onConfirm: (row: Row, offers: { id: string; cents: number }[], cents: number, stake: number) => void | Promise<void>
  error?: string | null
}) {
  const c = cashoutGroup(row.bets, byId, rules, now)
  if (!c.ok) {
    if (!error && (c.reason === 'disabled' || c.reason === 'settled')) return null
    return (
      <div style={{ marginTop: 6 }}>
        {c.reason !== 'disabled' && c.reason !== 'settled' && <div className="mono" style={{ fontSize: 12, color: '#7d8596' }}>{CASHOUT_REASON_TEXT[c.reason]}</div>}
        {error && <div role="alert" className="mono" style={ROW_ERROR_STYLE}>{error}</div>}
      </div>
    )
  }
  const delta = c.cents - c.stakeCents
  return (
    <div style={{ marginTop: 6 }}>
      {confirming ? (
        <div role="group" aria-label="Confirm cash out">
          <div className="mono" style={{ fontSize: 12, color: '#f3f4f6', marginBottom: 6 }}>Cash out for {fmtMoney(c.cents)}?</div>
          <div className="flex gap-2">
            <button type="button" className="btn-primary" style={{ ...BTN, border: undefined, background: undefined, color: undefined }} onClick={e => { e.stopPropagation(); void onConfirm(row, c.offers, c.cents, c.stakeCents) }}>Confirm {fmtMoney(c.cents)}</button>
            <button type="button" className="btn-ghost" style={BTN} onClick={e => { e.stopPropagation(); setConfirming(null) }}>Cancel</button>
          </div>
        </div>
      ) : (
        <button type="button" className="contest-chip" style={BTN} aria-label={`Cash out ${fmtMoney(c.cents)}`} onClick={e => { e.stopPropagation(); setConfirming(row.key) }}>Cash Out {fmtMoney(c.cents)}</button>
      )}
      <div className="mono" style={{ fontSize: 12, marginTop: 4, color: delta >= 0 ? '#57f287' : '#9ca3af' }}>{fmtMoney(delta, { sign: true })} vs risk</div>
      {error && <div role="alert" className="mono" style={ROW_ERROR_STYLE}>{error}</div>}
    </div>
  )
}

export function MyBets({
  bets,
  games,
  rules,
  now,
  archived = false,
  onCashOut,
  onRebet,
  onGoToBoard,
}: {
  bets: PlacedBet[]
  games: BoardGame[]
  rules: ContestRules
  now: number
  archived?: boolean
  onRebet?: (bet: PlacedBet) => void
  onGoToBoard?: () => void
  onCashOut: (offers: { id: string; cents: number }[]) => void | string | null | Promise<void | string | null>
}) {
  const [open, setOpen] = useState<string | null>(null)
  const [confirming, setConfirming] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [rowError, setRowError] = useState<{ key: string; text: string } | null>(null)
  const [filter, setFilter] = useState<'all' | 'open' | 'settled'>('all')
  const [expandedLegs, setExpandedLegs] = useState<Record<string, boolean>>({})
  const { format } = useOddsFormat()
  const byId = new Map(games.map(g => [g.id, g]))
  const all = fold(bets)
  const rows = all.filter(r => filter === 'all' || (filter === 'open') === (r.status === 'pending'))
  const rebettable = (b: PlacedBet) => !archived && !b.groupId && b.kind !== 'round_robin' && b.legs.every(l => { const g = byId.get(l.gameId); return !!g && !gameClosed(g, now, rules).closed && makePick(g, l.market, l.side) !== null })

  if (all.length === 0) {
    return (
      <div style={{ ...WRAP, padding: 20 }}>
        <p style={{ fontSize: 14, fontWeight: 600, color: '#f3f4f6', margin: '0 0 6px' }}>No bets yet.</p>
        <p className="mono" style={{ fontSize: 12, color: '#9ca3af', margin: '0 0 14px' }}>
          Starting bankroll: {fmtMoney(rules.startBankrollCents)}. Minimum stake: {fmtMoney(rules.minStakeCents)}.
        </p>
        {onGoToBoard && !archived && (
          <button type="button" onClick={onGoToBoard} className="btn-primary" style={{ minHeight: 44, padding: '0 16px', fontSize: 13 }}>
            Go to Board
          </button>
        )}
      </div>
    )
  }

  const confirm = async (row: Row, offers: { id: string; cents: number }[], cents: number, stake: number) => {
    setRowError(null)
    const r = onCashOut(offers)
    const refused = r instanceof Promise ? await r : r
    setConfirming(null)
    if (refused) { setRowError({ key: row.key, text: refused }); return }
    setNotice(`Cashed out ${row.label} for ${fmtMoney(cents)} (${fmtMoney(cents - stake, { sign: true })} vs risk).`)
  }
  const paid = (r: Row) => r.bets.filter(b => b.status === 'cashed_out').reduce((a, b) => a + (b.payoutCents ?? 0), 0)

  return (
    <div className="flex flex-col gap-3">
      <div
        role="group"
        aria-label="Filter bets"
        className="grid grid-cols-3"
        style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3, gap: 3 }}
      >
        {(['all', 'open', 'settled'] as const).map(f => {
          const n = all.filter(r => f === 'all' || (f === 'open') === (r.status === 'pending')).length
          const active = filter === f
          return (
            <button
              key={f}
              type="button"
              aria-pressed={active}
              onClick={() => setFilter(f)}
              className="mono"
              style={{
                height: 36,
                fontSize: 12,
                fontWeight: 600,
                borderRadius: 4,
                border: active ? '1px solid rgba(87, 242, 135, 0.45)' : '1px solid transparent',
                background: active ? '#1b1f2b' : 'transparent',
                color: active ? '#ffffff' : '#9ca3af',
                cursor: 'pointer',
              }}
            >
              {f === 'all' ? 'All' : f === 'open' ? 'Open' : 'Settled'} {n}
            </button>
          )
        })}
      </div>

      {/* Mobile Ticket Cards */}
      <div className="flex flex-col lg:hidden" style={{ gap: 10 }}>
        {rows.map(r => {
          const rep = r.bets[0]
          const betForModel = r.children ? { ...rep, legs: r.legs } : rep
          const baseCard = ticketCardModel(
            betForModel,
            byId,
            format,
          )
          const card = r.children
            ? {
                ...baseCard,
                title: r.label,
                priceLabel: null,
                statusLabel: r.statusLabel ?? baseCard.statusLabel,
                riskLabel: fmtMoney(r.stake),
                toWinLabel: fmtMoney(r.toWin),
                payoutLabel: fmtMoney(r.stake + r.toWin),
              }
            : baseCard
          const boostPair = !r.children ? boostedPricePair(rep, format) : null
          const liveRows = liveStripRows(betForModel, byId)
          const boostedBet = r.bets.find(b => b.boosted || (b.boostBp ?? 0) > 0)
          const pctRaw = boostedBet ? (boostedBet.boostBp ?? rules.profitBoostBp) / 100 : 0
          const pct = Number.isInteger(pctRaw) ? String(pctRaw) : pctRaw.toFixed(1)
          const showAllLegs = !!expandedLegs[r.key]
          const visibleLegs = !showAllLegs && card.legs.length > 3 ? card.legs.slice(0, 3) : card.legs
          const cashout = !archived && r.status === 'pending' ? cashoutGroup(r.bets, byId, rules, now) : null
          const isConfirming = confirming === r.key
          const paidCents = paid(r)

          return (
            <article
              key={r.key}
              style={{
                background: '#11131a',
                border: '1px solid #1e2230',
                borderRadius: 8,
                overflow: 'hidden',
              }}
            >
              {/* Card Header */}
              <div
                onClick={r.children ? () => setOpen(open === r.key ? null : r.key) : undefined}
                className="flex items-start justify-between gap-2"
                style={{ padding: '10px 12px', cursor: r.children ? 'pointer' : 'default' }}
              >
                <div className="min-w-0">
                  <div className="mb-1">
                    <span
                      className="mono inline-block uppercase"
                      style={{
                        background: '#1b1f2b',
                        border: '1px solid #1e2230',
                        borderRadius: 4,
                        padding: '2px 6px',
                        fontSize: 11,
                        letterSpacing: '0.06em',
                        color: '#c8cdd8',
                        fontWeight: 600,
                        lineHeight: 1.2,
                      }}
                    >
                      {card.kindLabel}
                    </span>
                  </div>
                  <div className="flex items-center flex-wrap gap-1.5" style={{ fontSize: 13, fontWeight: 600, color: '#f3f4f6' }}>
                    <span>{card.title}</span>
                    {boostPair ? (
                      <span className="mono inline-flex items-center gap-1.5" style={{ fontVariantNumeric: 'tabular-nums' }}>
                        <span style={{ color: '#7d8596', textDecoration: 'line-through', fontWeight: 500 }}>
                          {boostPair.original}
                        </span>
                        <span style={{ color: '#57f287', fontWeight: 700 }}>
                          {boostPair.boosted}
                        </span>
                      </span>
                    ) : card.priceLabel ? (
                      <span>{`\u00b7 ${card.priceLabel}`}</span>
                    ) : null}
                    {(boostPair || boostedBet) && (
                      <span
                        className="mono uppercase"
                        style={{
                          background: '#1b1f2b',
                          color: '#57f287',
                          fontSize: 10,
                          fontWeight: 600,
                          padding: '2px 6px',
                          borderRadius: 4,
                          letterSpacing: '0.04em',
                        }}
                      >
                        {`+${pct}% Profit Boost`}
                      </span>
                    )}
                    {r.children && (
                      <span className="mono" style={{ fontSize: 12, color: '#7d8596' }}>
                        {open === r.key ? '\u25b4' : '\u25be'}
                      </span>
                    )}
                  </div>
                  <div className="mono" style={{ fontSize: 11, color: '#7d8596', marginTop: 2 }}>
                    {card.placedLabel}
                  </div>
                </div>
                <span
                  className="mono shrink-0"
                  style={{
                    fontSize: 11,
                    fontWeight: 600,
                    color: card.statusColor,
                    border: `1px solid ${card.statusColor}`,
                    borderRadius: 999,
                    padding: '2px 8px',
                  }}
                >
                  {card.statusLabel}
                </span>
              </div>

              {/* Card Legs */}
              <div style={{ borderTop: '1px solid #1e2230' }}>
                {visibleLegs.map((leg, idx) => (
                  <div
                    key={idx}
                    className="flex items-start justify-between gap-2"
                    style={{
                      padding: '8px 12px',
                      borderTop: idx > 0 ? '1px solid #1e2230' : undefined,
                    }}
                  >
                    <div className="flex items-start gap-2 min-w-0">
                      <span
                        aria-hidden="true"
                        style={{
                          width: 8,
                          height: 8,
                          borderRadius: 999,
                          background: LEG_DOT_COLOR[leg.dot],
                          marginTop: 5,
                          flexShrink: 0,
                        }}
                      />
                      <div className="min-w-0">
                        <div style={{ fontSize: 13, fontWeight: 700, color: '#f3f4f6' }}>{leg.pick}</div>
                        <div className="mono truncate" style={{ fontSize: 11, color: '#7d8596', marginTop: 1 }}>{leg.meta}</div>
                      </div>
                    </div>
                    <span className="mono shrink-0" style={{ fontSize: 12, fontWeight: 600, color: '#d1d5db', fontVariantNumeric: 'tabular-nums' }}>
                      {leg.price}
                    </span>
                  </div>
                ))}
                {card.legs.length > 3 && (
                  <button
                    type="button"
                    onClick={() => setExpandedLegs(prev => ({ ...prev, [r.key]: !prev[r.key] }))}
                    className="w-full text-left"
                    style={{
                      padding: '8px 12px',
                      borderTop: '1px solid #1e2230',
                      background: 'transparent',
                      borderLeft: 'none',
                      borderRight: 'none',
                      borderBottom: 'none',
                      color: '#57f287',
                      fontSize: 12,
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {showAllLegs ? 'Hide legs' : `Show all ${card.legs.length} legs`}
                  </button>
                )}
              </div>

              {/* Round Robin children */}
              {r.children && open === r.key && (
                <div style={{ borderTop: '1px solid #1e2230', background: '#0e1017', padding: '8px 12px' }}>
                  {r.children.map(k => (
                    <div key={k.id} className="mono flex items-center justify-between gap-2" style={{ fontSize: 11, color: '#9ca3af', padding: '3px 0' }}>
                      <span className="truncate">{k.legs.map(l => legText(l, byId, format)).join(' + ')}</span>
                      <span className="shrink-0">{fmtMoney(k.stakeCents)}</span>
                      <StatusText s={k.status} />
                    </div>
                  ))}
                </div>
              )}

              {/* Live Score Strip */}
              {liveRows.length > 0 && (
                <div style={{ padding: '0 12px 10px' }}>
                  {liveRows.map(lr => (
                    <div
                      key={lr.gameId}
                      className="flex items-center justify-between gap-2"
                      style={{
                        background: '#171a24',
                        borderRadius: 6,
                        padding: '8px 10px',
                        marginTop: 8,
                      }}
                    >
                      <span className="truncate" style={{ fontSize: 12, color: '#c8cdd8' }}>
                        {lr.detail}
                      </span>
                      <span
                        className="mono shrink-0"
                        style={{
                          fontSize: 12,
                          color: '#ffffff',
                          fontVariantNumeric: 'tabular-nums',
                          whiteSpace: 'pre',
                        }}
                      >
                        {`${lr.awayAbbr} ${lr.awayScore}  ${lr.homeAbbr} ${lr.homeScore}`}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {/* Card Footer */}
              <div className="grid grid-cols-3 gap-2" style={{ padding: '10px 12px', borderTop: '1px solid #1e2230' }}>
                <div>
                  <div style={{ fontSize: 10, color: '#7d8596', marginBottom: 2 }}>Wager</div>
                  <div className="mono" style={{ fontSize: 13, fontWeight: 600, color: '#f3f4f6', fontVariantNumeric: 'tabular-nums' }}>
                    {card.riskLabel}
                  </div>
                </div>
                <div>
                  <div style={{ fontSize: 10, color: '#7d8596', marginBottom: 2 }}>To Win</div>
                  <div className="mono" style={{ fontSize: 13, fontWeight: 600, color: r.status === 'cashed_out' ? '#7d8596' : '#57f287', fontVariantNumeric: 'tabular-nums' }}>
                    {r.status === 'cashed_out' ? '--' : card.toWinLabel}
                  </div>
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: 10, color: '#7d8596', marginBottom: 2 }}>To Pay</div>
                  <div className="mono" style={{ fontSize: 13, fontWeight: 600, color: '#f3f4f6', fontVariantNumeric: 'tabular-nums' }}>
                    {card.payoutLabel}
                  </div>
                </div>
              </div>

              {paidCents > 0 && (
                <div className="mono" style={{ padding: '0 12px 10px', fontSize: 12, color: paidCents >= r.stake ? '#57f287' : '#9ca3af' }}>
                  Paid {fmtMoney(paidCents)} ({fmtMoney(paidCents - r.stake, { sign: true })})
                </div>
              )}

              {/* Cash Out inline bar */}
              {cashout && (
                <div style={{ padding: '0 12px 12px' }}>
                  {!cashout.ok ? (
                    cashout.reason !== 'disabled' && cashout.reason !== 'settled' ? (
                      <div className="mono" style={{ fontSize: 12, color: '#7d8596' }}>{CASHOUT_REASON_TEXT[cashout.reason]}</div>
                    ) : null
                  ) : isConfirming ? (
                    <div role="group" aria-label="Confirm cash out" className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void confirm(r, cashout.offers, cashout.cents, cashout.stakeCents)}
                        className="btn-primary flex-1"
                        style={{ minHeight: 42, fontSize: 13, fontWeight: 700, borderRadius: 6 }}
                      >
                        {`Confirm Cash Out ${fmtMoney(cashout.cents)}`}
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirming(null)}
                        className="btn-ghost"
                        style={{ minHeight: 42, padding: '0 14px', fontSize: 13, fontWeight: 600, borderRadius: 6 }}
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirming(r.key)}
                      className="btn-primary flex items-center justify-between w-full px-3"
                      style={{
                        minHeight: 42,
                        borderRadius: 6,
                        fontSize: 13,
                        fontWeight: 700,
                        cursor: 'pointer',
                      }}
                    >
                      <span>{`Cash Out ${fmtMoney(cashout.cents)}`}</span>
                      <span className="mono" style={{ fontSize: 12, color: '#090a0f' }}>
                        {`${fmtMoney(cashout.cents - cashout.stakeCents, { sign: true })} vs risk`}
                      </span>
                    </button>
                  )}
                  {rowError?.key === r.key && <div role="alert" className="mono" style={ROW_ERROR_STYLE}>{rowError.text}</div>}
                </div>
              )}

              {/* Bet Again on settled single bets */}
              {!archived && r.status !== 'pending' && onRebet && r.bets.length === 1 && !r.bets[0].groupId && (
                <div style={{ padding: '0 12px 12px' }}>
                  {rebettable(r.bets[0]) ? (
                    <button
                      type="button"
                      onClick={() => onRebet(r.bets[0])}
                      className="btn-ghost w-full"
                      style={{ minHeight: 40, fontSize: 13, fontWeight: 600, borderRadius: 6 }}
                    >
                      Bet Again
                    </button>
                  ) : (
                    <div className="mono" style={{ fontSize: 12, color: '#7d8596' }}>Games closed</div>
                  )}
                </div>
              )}
            </article>
          )
        })}
      </div>

      {/* Desktop Table */}
      <div className="hidden lg:block" style={WRAP}>
        <div className="overflow-x-auto">
          <table style={{ width: '100%', borderCollapse: 'separate', borderSpacing: 0 }} aria-label="My Bets">
            <thead>
              <tr>
                <th style={TH_BETS}>Bet</th>
                <th style={TH_BETS}>Selections</th>
                <th style={{ ...TH_BETS, textAlign: 'right' }}>Risk</th>
                <th style={{ ...TH_BETS, textAlign: 'right' }}>To win</th>
                <th style={TH_BETS}>Status</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(r => (
                <Fragment key={r.key}>
                  <tr className="contest-row" onClick={r.children ? () => setOpen(open === r.key ? null : r.key) : undefined} style={{ cursor: r.children ? 'pointer' : 'default' }}>
                    <td style={{ ...TD, whiteSpace: 'nowrap' }}>
                      {r.label}
                      {(() => {
                        const boostedBet = r.bets.find(b => b.boosted)
                        if (!boostedBet) return null
                        const pctRaw = (boostedBet.boostBp ?? rules.profitBoostBp) / 100
                        const pct = Number.isInteger(pctRaw) ? String(pctRaw) : pctRaw.toFixed(1)
                        return <span className="mono" style={{ fontSize: 11, color: 'var(--signal)', marginLeft: 6 }}>Boosted +{pct}%</span>
                      })()}
                      {r.children && <span className="mono" style={{ color: '#7d8596', marginLeft: 6 }}>{open === r.key ? '-' : '+'}</span>}
                    </td>
                    <td style={TD}>{r.legs.map((l, i) => <div key={i} className="mono" style={{ fontSize: 12, color: '#d1d5db' }}>{legText(l, byId, format)}</div>)}</td>
                    <td className="mono" style={{ ...TD, textAlign: 'right' }}>{fmtMoney(r.stake)}</td>
                    <td className="mono" style={{ ...TD, textAlign: 'right', color: r.status === 'cashed_out' ? '#7d8596' : '#57f287' }}>{r.status === 'cashed_out' ? '--' : fmtMoney(r.toWin)}</td>
                    <td style={TD}>
                      <StatusText s={r.status} label={r.statusLabel} />
                      {paid(r) > 0 && <div className="mono" style={{ fontSize: 12, marginTop: 4, color: paid(r) >= r.stake ? '#57f287' : '#9ca3af' }}>{fmtMoney(paid(r))} ({fmtMoney(paid(r) - r.stake, { sign: true })})</div>}
                      {!archived && r.status !== 'pending' && onRebet && r.bets.length === 1 && !r.bets[0].groupId && (rebettable(r.bets[0])
                        ? <button type="button" onClick={e => { e.stopPropagation(); onRebet(r.bets[0]) }} className="contest-chip" style={{ ...BTN, marginTop: 6 }}>Bet Again</button>
                        : <div className="mono" style={{ fontSize: 12, color: '#7d8596', marginTop: 6 }}>Games closed</div>)}
                      {!archived && r.status === 'pending' && <CashoutControl row={r} rules={rules} byId={byId} now={now} confirming={confirming === r.key} setConfirming={setConfirming} onConfirm={confirm} error={rowError?.key === r.key ? rowError.text : null} />}
                    </td>
                  </tr>
                  {r.children && open === r.key && (
                    <tr>
                      <td colSpan={5} style={{ ...TD, background: '#0e1017', padding: '8px 10px 8px 24px' }}>
                        {r.children.map(k => (
                          <div key={k.id} className="mono flex flex-wrap gap-x-4" style={{ fontSize: 12, color: '#9ca3af', padding: '2px 0' }}>
                            <span style={{ flex: '1 1 260px' }}>{k.legs.map(l => legText(l, byId, format)).join('  +  ')}</span>
                            <span>{fmtMoney(k.stakeCents)}</span>
                            <StatusText s={k.status} />
                          </div>
                        ))}
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {notice && <p role="status" className="mono" style={{ margin: 0, padding: '8px 12px', fontSize: 12, color: '#9ca3af', background: '#11131a', border: '1px solid #1e2230', borderRadius: 8 }}>{notice}</p>}
    </div>
  )
}

function PoolLegs({ legs, byId }: { legs: PoolBet['legs']; byId: Map<number, BoardGame> }) {
  const { format } = useOddsFormat()
  const hiddenCount = legs.filter(l => l === null).length
  return (
    <div className="flex flex-col gap-1">
      {legs.map((l, i) =>
        l === null ? null : (
          <div key={`shown-${i}`} className="flex items-start gap-1.5">
            <span
              aria-hidden="true"
              style={{
                width: 8,
                height: 8,
                borderRadius: 999,
                background: LEG_DOT_COLOR[legDot(l.result, byId.get(l.gameId)?.status)],
                marginTop: 4,
                flexShrink: 0,
              }}
            />
            <div className="mono" style={{ fontSize: 12, color: '#d1d5db' }}>
              {legText(l, byId, format)}
            </div>
          </div>
        ),
      )}
      {hiddenCount > 0 && (
        <div className="mono" style={{ fontSize: 12, color: '#7d8596' }}>
          HIDDEN
        </div>
      )}
    </div>
  )
}

const kickoffLabel = (iso: string) =>
  new Date(iso).toLocaleString('en-US', { weekday: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'America/New_York' })

export function Pool({ bets, games }: { bets: PoolBet[]; games: BoardGame[] }) {
  const [filter, setFilter] = useState<'active' | 'settled'>('active')
  const byId = new Map(games.map(g => [g.id, g]))
  const hiddenBets = bets.filter(b => b.legs.some(l => l === null))
  const filteredBets = bets.filter(b => (filter === 'active' ? b.status === 'pending' : b.status !== 'pending'))

  // Group bets under started/finished game headers; multi-game or all-hidden tickets get their own group
  const revealedGroups = new Map<string, { title: string; bets: PoolBet[] }>()
  for (const b of filteredBets) {
    const shown = b.legs.filter((l): l is NonNullable<typeof l> => l !== null)
    const gameIds = new Set(shown.map(l => l.gameId))
    let key = shown.length === 0 ? 'upcoming' : 'multi'
    let title = shown.length === 0 ? 'Upcoming tickets' : 'Multi-game tickets'
    if (gameIds.size === 1) {
      const gid = [...gameIds][0]
      const g = byId.get(gid)
      key = `game-${gid}`
      title = g ? `${g.away.name} vs. ${g.home.name}` : `Game ${gid}`
    }
    const existing = revealedGroups.get(key)
    if (existing) existing.bets.push(b)
    else revealedGroups.set(key, { title, bets: [b] })
  }

  // Upcoming matchups with hidden tickets (scheduled games not yet kicked off)
  const upcomingGames = games
    .filter(g => g.status === 'scheduled')
    .sort((a, b) => Date.parse(a.commence) - Date.parse(b.commence))

  return (
    <div className="flex flex-col gap-3">
      {/* Top hairline bar with exact concealed ticket count */}
      <div
        role="status"
        style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '10px 14px', fontSize: 13, color: '#9ca3af' }}
      >
        <span className="mono" style={{ color: '#f3f4f6', fontWeight: 600 }}>{hiddenBets.length}</span>{' '}
        {hiddenBets.length === 1 ? "other players' bet hidden until kickoff." : "other players' bets hidden until kickoff."}
      </div>

      {/* Filter pills: All Active | Settled */}
      <div
        role="group"
        aria-label="Filter pool"
        className="grid grid-cols-2"
        style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3, gap: 3 }}
      >
        {([
          { id: 'active' as const, label: 'All Active' },
          { id: 'settled' as const, label: 'Settled' },
        ]).map(f => {
          const active = filter === f.id
          return (
            <button
              key={f.id}
              type="button"
              aria-pressed={active}
              onClick={() => setFilter(f.id)}
              style={{
                height: 36,
                fontSize: 12,
                fontWeight: 600,
                borderRadius: 4,
                border: active ? '1px solid rgba(87, 242, 135, 0.45)' : '1px solid transparent',
                background: active ? '#1b1f2b' : 'transparent',
                color: active ? '#ffffff' : '#9ca3af',
                cursor: 'pointer',
              }}
            >
              {f.label}
            </button>
          )
        })}
      </div>

      {/* Revealed bets grouped by started/finished games */}
      {revealedGroups.size > 0 ? (
        <div style={WRAP}>
          <table className="pool-table" style={{ width: '100%', borderCollapse: 'separate', borderSpacing: 0 }} aria-label="Pool">
            <colgroup>
              <col className="pool-col-player" />
              <col className="pool-col-bet" />
              <col className="pool-col-selections" />
              <col className="pool-col-risk" />
              <col className="pool-col-settled" />
            </colgroup>
            <thead>
              <tr>
                <th style={TH_POOL}>Player</th>
                <th style={TH_POOL}>Bet</th>
                <th style={TH_POOL}>Selections</th>
                <th style={{ ...TH_POOL, textAlign: 'right' }}>Risk</th>
                <th style={TH_POOL}>Settled</th>
              </tr>
            </thead>
            <tbody>
              {[...revealedGroups.entries()].map(([key, grp]) => (
                <Fragment key={key}>
                  <tr>
                    <td colSpan={5} style={{ padding: '8px 10px', fontSize: 13, fontWeight: 600, color: '#f3f4f6', background: '#171a24', borderBottom: '1px solid #1e2230' }}>
                      {grp.title}
                    </td>
                  </tr>
                  {grp.bets.map(b => {
                    const settled = poolSettledLine(b.status, b.payoutCents, b.stakeCents)
                    return (
                      <tr key={b.id} className="contest-row">
                        <td style={TD}>{b.owner}</td>
                        <td className="pool-bet-cell" style={{ ...TD, whiteSpace: 'nowrap' }}>{KIND_LABEL[b.kind]}</td>
                        <td className="pool-selections-cell" style={TD}><PoolLegs legs={b.legs} byId={byId} /></td>
                        <td className="mono" style={{ ...TD, textAlign: 'right', color: b.stakeCents == null ? '#7d8596' : undefined }}>
                          {b.stakeCents == null ? 'Hidden' : fmtMoney(b.stakeCents)}
                        </td>
                        <td className="pool-settled-cell" style={TD}>
                          {b.status === 'pending' ? (
                            <span className="mono" style={{ fontSize: 12, color: '#7d8596' }}>{'—'}</span>
                          ) : (
                            <>
                              <StatusText s={b.status} />
                              {settled && (
                                <div className="mono pool-settled-amount" style={{ marginTop: 4, color: settled.color }}>
                                  <span className="pool-settled-seg">{settled.amount}</span>{' '}
                                  <span className="pool-settled-seg">{settled.net}</span>
                                </div>
                              )}
                            </>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div style={{ ...WRAP, padding: 16, fontSize: 13, color: '#7d8596' }}>
          No games have kicked off yet. Picks appear here at kickoff.
        </div>
      )}

      {/* Collapsed-by-default Locked until kickoff section */}
      {upcomingGames.length > 0 && (
        <details style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '4px 14px' }}>
          <summary style={{ minHeight: 44, display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: 13, fontWeight: 600, color: '#f3f4f6', cursor: 'pointer' }}>
            <span>Locked until kickoff ({upcomingGames.length})</span>
            <span className="mono" style={{ fontSize: 12, color: '#7d8596', fontWeight: 400 }}>{hiddenBets.length} hidden</span>
          </summary>
          <ul style={{ listStyle: 'none', margin: 0, padding: '0 0 8px' }}>
            {upcomingGames.map(g => (
              <li
                key={g.id}
                className="flex items-center justify-between gap-2"
                style={{ padding: '8px 0', borderTop: '1px solid #1e2230', fontSize: 12, color: '#9ca3af' }}
              >
                <span>{g.away.name} vs. {g.home.name}</span>
                <span className="mono flex-none" style={{ color: '#7d8596' }}>{kickoffLabel(g.commence)} ET</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
