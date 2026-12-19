import { fmtOdds, type OddsFormat } from './format'
import { americanToDecimal, boostedDecimal, decimalToAmerican, fmtLineSigned, fmtMoney, fmtPrice, parlayDecimal } from './odds'
import type { BetKind, BetStatus, BoardGame, Market, PlacedBet, Receipt, Side } from './types'

export const TICKET_KIND_LABEL: Record<BetKind, string> = {
  straight: 'Straight',
  parlay: 'Parlay',
  teaser: 'Teaser',
  round_robin: 'Round Robin',
  sgp: 'SGP',
  sgpx: 'SGPx',
}

export function pickText(
  l: { gameId: number; market: Market; side: Side; line: number | null },
  byId: ReadonlyMap<number, BoardGame>,
): string {
  const g = byId.get(l.gameId)
  const teamAbbr = l.side === 'away' ? (g?.away.abbr ?? 'AWY') : (g?.home.abbr ?? 'HME')
  if (l.market === 'spread') return `${teamAbbr} ${fmtLineSigned(l.line)}`
  if (l.market === 'total') return `${l.side === 'over' ? 'Over' : 'Under'} ${l.line ?? ''}`
  return `${teamAbbr} ML`
}

export function betCombinedPrice(bet: PlacedBet): number | null {
  if (bet.ticketPrice != null) return bet.ticketPrice
  if (bet.legs.length === 1) return bet.legs[0].price
  if (bet.kind === 'teaser' || bet.legs.length === 0) return null
  return decimalToAmerican(parlayDecimal(bet.legs.map(l => l.price)))
}

export function betTitle(bet: PlacedBet): string {
  if (bet.kind === 'straight') return 'Straight'
  if (bet.kind === 'round_robin') return 'Round Robin'
  if (bet.kind === 'teaser') return `${bet.legs.length}-Leg Teaser`
  return `${bet.legs.length}-Leg ${TICKET_KIND_LABEL[bet.kind]}`
}

export function receiptTitle(receipt: Receipt): string {
  if (receipt.kind === 'round_robin') return `Round Robin \u00b7 ${receipt.bets.length} parlays`
  if (receipt.kind === 'straight' && receipt.bets.length > 1) return `Straight \u00b7 ${receipt.bets.length} bets`
  const single = receipt.bets[0]
  if (!single) return TICKET_KIND_LABEL[receipt.kind]
  const base = betTitle(single)
  const combined = betCombinedPrice(single)
  return combined != null ? `${base} \u00b7 ${fmtPrice(combined)}` : base
}

export type LegDot = 'won' | 'lost' | 'push' | 'live' | 'open'

/**
 * The dot a leg carries, on the My Bets ticket cards and in the Pool alike: the graded result first
 * (green won, red lost, slate push/void), then yellow while its game is live, then grey while open.
 */
export function legDot(result: PlacedBet['legs'][number]['result'], gameStatus: BoardGame['status'] | undefined): LegDot {
  if (result === 'win' || result === 'won') return 'won'
  if (result === 'loss' || result === 'lost') return 'lost'
  if (result === 'push' || result === 'void') return 'push'
  if (gameStatus === 'live') return 'live'
  return 'open'
}

/**
 * The Pool's Settled column for one bet, in My Bets' own paid-line format: the amount settlement paid
 * and the net against the stake, e.g. "$189 (+$89)", green when the payout at least returns the stake
 * and grey otherwise (the same colour rule as the My Bets paid line). The payout is the server's
 * settlement record, never recomputed from prices here. Null when there is nothing settled to show:
 * the bet is pending, or its money is still hidden.
 */
export function poolSettledLine(status: BetStatus, payoutCents: number | null | undefined, stakeCents: number | null): { text: string; amount: string; net: string; color: string } | null {
  if (status === 'pending' || payoutCents == null || stakeCents == null) return null
  const amount = fmtMoney(payoutCents)
  const net = `(${fmtMoney(payoutCents - stakeCents, { sign: true })})`
  return {
    // `text` is the full paid line exactly as My Bets renders it; `amount` and `net` are its two
    // segments so the pool table can wrap between them (and only there) at phone widths.
    text: `${amount} ${net}`,
    amount,
    net,
    color: payoutCents >= stakeCents ? '#57f287' : '#9ca3af',
  }
}

export const LEG_DOT_COLOR: Record<LegDot, string> = {
  won: '#57f287',
  lost: '#ef4444',
  push: '#94a3b8',
  live: '#facc15',
  open: '#7d8596',
}

export interface TicketLegModel {
  dot: LegDot
  pick: string
  meta: string
  price: string
}

export interface TicketCardModel {
  kindLabel: string
  title: string
  priceLabel: string | null
  placedLabel: string
  statusLabel: string
  statusColor: string
  legs: TicketLegModel[]
  riskLabel: string
  toWinLabel: string
  payoutLabel: string
}

export interface LiveStripRow {
  gameId: number
  detail: string
  awayAbbr: string
  awayScore: number
  homeAbbr: string
  homeScore: number
}

export function boostedPricePair(
  bet: PlacedBet,
  format: OddsFormat = 'american',
): { original: string; boosted: string } | null {
  const bp = bet.boostBp
  if (!bp || bp <= 0) return null
  let originalDecimal: number
  if (bet.ticketPrice != null) {
    originalDecimal = americanToDecimal(bet.ticketPrice)
  } else if (bet.kind !== 'teaser' && bet.legs.length > 0) {
    originalDecimal = parlayDecimal(bet.legs.map(l => l.price))
  } else {
    return null
  }
  const boostedDec = boostedDecimal(originalDecimal, bp)
  return {
    original: fmtOdds(decimalToAmerican(originalDecimal), format),
    boosted: fmtOdds(decimalToAmerican(boostedDec), format),
  }
}

export function liveStripRows(
  bet: PlacedBet,
  gamesById: ReadonlyMap<number, BoardGame>,
): LiveStripRow[] {
  const seen = new Set<number>()
  const rows: LiveStripRow[] = []
  for (const leg of bet.legs) {
    if (seen.has(leg.gameId)) continue
    seen.add(leg.gameId)
    const g = gamesById.get(leg.gameId)
    if (!g || g.status !== 'live' || !g.state) continue
    if (typeof g.state.awayScore !== 'number' || typeof g.state.homeScore !== 'number') continue
    rows.push({
      gameId: g.id,
      detail: g.state.detail,
      awayAbbr: g.away.abbr,
      awayScore: g.state.awayScore,
      homeAbbr: g.home.abbr,
      homeScore: g.state.homeScore,
    })
  }
  return rows
}

const STATUS_PILL: Record<BetStatus, { label: string; color: string }> = {
  pending: { label: 'OPEN', color: '#9ca3af' },
  won: { label: 'WON', color: '#57f287' },
  lost: { label: 'LOST', color: '#ef4444' },
  cashed_out: { label: 'CASHED OUT', color: '#facc15' },
  push: { label: 'PUSH', color: '#94a3b8' },
  void: { label: 'VOID', color: '#94a3b8' },
}

const etDateParts = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  hour12: true,
})

function partsMap(iso: string): Record<string, string> | null {
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return null
  const out: Record<string, string> = {}
  for (const part of etDateParts.formatToParts(new Date(ms))) {
    out[part.type] = part.value
  }
  return out
}

function formatPlacedEt(iso: string): string {
  const p = partsMap(iso)
  if (!p) return ''
  return `${p.month} ${p.day} \u00b7 ${p.hour}:${p.minute} ${p.dayPeriod} ET`
}

function formatKickoffEt(iso: string): string {
  const p = partsMap(iso)
  if (!p) return ''
  const dp = p.dayPeriod.toLowerCase().startsWith('p') ? 'p' : 'a'
  return `${p.month} ${p.day}, ${p.hour}:${p.minute}${dp}`
}

export function ticketCardModel(
  bet: PlacedBet,
  byId: ReadonlyMap<number, BoardGame>,
  format: OddsFormat,
): TicketCardModel {
  const combined = betCombinedPrice(bet)
  const pill = STATUS_PILL[bet.status]
  const legs: TicketLegModel[] = bet.legs.map(leg => {
    const g = byId.get(leg.gameId)
    const dot = legDot(leg.result, g?.status)

    const matchup = g ? `${g.away.abbr} @ ${g.home.abbr}` : `Game #${leg.gameId}`
    const kickoff = g ? formatKickoffEt(g.commence) : ''
    const meta = kickoff ? `${matchup} \u00b7 ${kickoff}` : matchup

    return {
      dot,
      pick: pickText(leg, byId),
      meta,
      price: fmtOdds(leg.price, format),
    }
  })

  return {
    kindLabel: TICKET_KIND_LABEL[bet.kind],
    title: betTitle(bet),
    priceLabel: combined != null ? fmtOdds(combined, format) : null,
    placedLabel: formatPlacedEt(bet.placedAt),
    statusLabel: pill.label,
    statusColor: pill.color,
    legs,
    riskLabel: fmtMoney(bet.stakeCents),
    toWinLabel: fmtMoney(bet.toWinCents),
    payoutLabel: fmtMoney(bet.payoutCents ?? bet.stakeCents + bet.toWinCents),
  }
}

export function standingsDelta(deltaCents: number): { text: string; color: string } {
  if (deltaCents === 0) return { text: '+$0', color: '#7d8596' }
  if (deltaCents > 0) return { text: fmtMoney(deltaCents, { sign: true }), color: '#57f287' }
  return { text: fmtMoney(deltaCents, { sign: true }), color: '#ef4444' }
}
