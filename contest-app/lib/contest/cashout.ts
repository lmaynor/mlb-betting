/**
 * Cash-out preview: a TypeScript mirror of contest/cashout.py so the page can show the value before the server quotes it.
 *
 *   value = full payout x P(every leg still wins) x (1 - margin), rounded down, never above the payout
 *
 * P(leg) is the de-vigged two-sided price on the CURRENT board, moved from the current line to the line the player holds with the
 * contest's margin model (lib/contest/margin.ts: placeholders, UNVALIDATED), so a line that moved in the player's favour can cash out above the stake.
 * The server re-prices and refuses if the number moved. Teasers are not offered. Legs grouped on one game are valued
 * together under the same bivariate-normal latent that priced them at placement (lib/contest/sgp.ts
 * groupConditionsHeld, thresholds read at the held lines), never as a product of independent leg probabilities, and
 * nothing is offered once a game is closed to betting (in-game cash out waits for live prices).
 *
 * LIVE GRADING (Dec 19, 2026, mirror of contest/cashout.py): a leg on a live game is graded against the game as
 * it stands. Points already scored decide a total leg outright (an under the score has passed has lost; an over
 * at or past its line, or an under exactly on it, drops out like a settled leg), and the sigmas are scaled by
 * sqrt(seconds remaining / game length) so the model prices the remaining game, not a fresh one. A position
 * worth less than 5% of its stake is not offered (reason 'too_low'): cash out closes instead.
 *
 * TWO LEG SETS (Dec 22, 2026, mirror of contest/cashout.py; Neon ruling RUL-20261222-cashout-pricing): the
 * payout is priced over the legs that still PAY (won legs + open legs: a settled winner is certain, but it
 * still pays at its full held price), while the probability multiplies the OPEN legs only. Push / void legs
 * sit in neither set: they strip out of the payout and the ticket reprices without them, as at settlement.
 * Before the split, one set (the open legs) fed both sides and every settled winner silently divided the
 * offer by its own decimal odds (Luc's Dec 22, 2026 parlay: $750 offered on a $4,466 payout).
 */
import { americanToDecimal, devig, parlayDecimal, payoutCents } from './odds'
import { fairProbAt } from './margin'
import { groupConditionsHeld, jointProb } from './sgp'
import { gameClosed } from './slip'
import type { BoardGame, ContestRules, PlacedBet } from './types'

export { devig, normCdf, normInv } from './odds'

type Leg = PlacedBet['legs'][number]

/** The board's current quote for the leg's side: its line (the picked side's handicap for a spread) and both prices. */
function currentQuote(g: BoardGame, leg: Leg): { line: number | null; price: number; oppPrice: number } | null {
  if (leg.market === 'spread' && g.spread && (leg.side === 'home' || leg.side === 'away'))
    return { line: leg.side === 'home' ? g.spread.line : -g.spread.line, price: g.spread[leg.side], oppPrice: g.spread[leg.side === 'home' ? 'away' : 'home'] }
  if (leg.market === 'total' && g.total && (leg.side === 'over' || leg.side === 'under'))
    return { line: g.total.line, price: g.total[leg.side], oppPrice: g.total[leg.side === 'over' ? 'under' : 'over'] }
  if (leg.market === 'ml' && g.ml && (leg.side === 'home' || leg.side === 'away'))
    return { line: null, price: g.ml[leg.side], oppPrice: g.ml[leg.side === 'home' ? 'away' : 'home'] }
  return null
}

/** Seconds left in the live game's current period, parsed from the state's display clock ("7:32"), or null. */
function clockSeconds(g: BoardGame): number | null {
  const m = /^(\d+):(\d{2})$/.exec((g.state?.clock ?? '').trim())
  return m ? Number(m[1]) * 60 + Number(m[2]) : null
}

/** How much of the full game's variance is still to be played: sqrt of the share of regulation remaining
 * (4 x 900 s quarters, the shape the server's live_closed assumes), 1 pregame or when the clock is unknown. */
export function liveSigmaScale(g: BoardGame): number {
  if (g.status !== 'live' || !g.state || g.state.period == null) return 1
  const cs = clockSeconds(g)
  if (cs == null) return 1
  if (g.state.period >= 5) return 0
  const rem = (4 - g.state.period) * 900 + cs
  return Math.min(1, Math.sqrt(Math.max(rem, 0) / 3600))
}

/** 'lost' or 'done' when the points already scored in a live game settle a total leg's fate, else null
 * (mirror of contest/cashout.py _live_leg_decided). Points cannot be un-scored: an over at or past its line
 * cannot lose; an under the score has passed cannot win or push; an under exactly on its line can at best push. */
export function liveLegDecided(leg: Leg, g: BoardGame): 'lost' | 'done' | null {
  if (g.status !== 'live' || !g.state || leg.market !== 'total' || leg.line == null) return null
  const scored = g.state.homeScore + g.state.awayScore
  if (leg.side === 'over') return scored >= leg.line ? 'done' : null
  if (scored > leg.line) return 'lost'
  return scored === leg.line ? 'done' : null
}

export function legProbability(leg: Leg, g: BoardGame, rules: ContestRules): number | null {
  const q = currentQuote(g, leg)
  if (!q) return null
  const p = devig(q.price, q.oppPrice)
  if (leg.market === 'ml') return p
  if (leg.line == null || q.line == null) return null
  if (leg.line === q.line) return p
  const sigma = (leg.market === 'spread' ? rules.cashoutSigma.spread : rules.cashoutSigma.total) * liveSigmaScale(g)
  // the held line against the line now on offer: refit the margin model to the current price and read it at the held line (same model that prices alt lines)
  return fairProbAt(leg.market, leg.side, p, q.line, leg.line, sigma, leg.market === 'spread' ? rules.keyWeights : undefined)
}

export type CashoutReason = 'settled' | 'disabled' | 'teaser' | 'sgp' | 'dead' | 'closed' | 'no_quote' | 'too_low'
export type CashoutResult = { ok: true; cents: number; payoutCents: number; winProb: number } | { ok: false; reason: CashoutReason }

export const CASHOUT_REASON_TEXT: Record<CashoutReason, string> = {
  settled: '', disabled: 'Cash out is off', teaser: 'Not offered on teasers', sgp: 'Not offered on same-game parlays', dead: 'A leg has already lost', closed: 'Closed for cash out', no_quote: 'No price to cash out against', too_low: 'Worth too little to cash out',
}

/**
 * What the page tells the player when the SERVER refuses a cash out the preview had offered.
 * The preview prices from the feed snapshot it holds; the server re-prices at confirm time and
 * refuses when the quote behind the offer is no longer usable: a live quote past the 80 s
 * availability cutoff (QUOTE_UNAVAILABLE) or the 90 s stale backstop (QUOTE_STALE), or no
 * two-sided price at all (NO_QUOTE, whose server message names a game id and a market, which
 * reads as gibberish to a member). Each code gets a plain sentence here; anything unlisted
 * falls back to the server's message, then to a generic line. `movedTo` is the formatted new
 * value for VALUE_CHANGED (the one refusal that carries a number the player needs).
 */
export function cashoutRefusalText(code: string | undefined, message: string | undefined, movedTo: string | null): string {
  switch (code) {
    case 'VALUE_CHANGED': return movedTo ? `Cash-out value moved to ${movedTo}. Review and try again.` : 'The cash-out value moved. Review and try again.'
    case 'QUOTE_UNAVAILABLE': return 'The live odds for this bet are being refreshed, so cash out is paused for a few seconds. Try again shortly.'
    case 'QUOTE_STALE': return 'The odds for this bet are too old to cash out against. Try again once they refresh.'
    case 'NO_QUOTE': return 'The odds for this bet are not available right now, so it cannot be cashed out.'
    case 'GAME_CLOSED': return 'This bet\u2019s game has closed to cash out.'
    case 'LEG_LOST': return 'A leg of this bet has already lost.'
    case 'DEAD': return 'This position is worth too little to cash out.'
    case 'TEASER': return 'Cash out is not offered on teasers.'
    case 'DISABLED': return 'Cash out is off right now.'
    case 'NOT_PENDING': return 'That bet is no longer open.'
    default: return message || 'That bet cannot be cashed out right now.'
  }
}

/** What cashing out one open bet pays right now, or why it cannot be cashed out. */
export function cashoutOffer(bet: PlacedBet, games: ReadonlyMap<number, BoardGame>, rules: ContestRules, now: number): CashoutResult {
  if (bet.status !== 'pending') return { ok: false, reason: 'settled' }
  if (!rules.cashoutEnabled) return { ok: false, reason: 'disabled' }
  if (bet.kind === 'teaser') return { ok: false, reason: 'teaser' }
  // The two leg sets: `payoutLegs` (won + open) prices the payout, `remaining` (open only) prices the
  // probability. Push / void legs go to neither: they strip out of the payout, repricing the ticket.
  const remaining: Leg[] = []
  const payoutLegs: Leg[] = []
  for (const leg of bet.legs) {
    if (leg.result === 'loss' || leg.result === 'lost') return { ok: false, reason: 'dead' }
    if (leg.result === 'win' || leg.result === 'won') { payoutLegs.push(leg); continue }
    if (leg.result === 'push' || leg.result === 'void') continue
    payoutLegs.push(leg)
    remaining.push(leg)
  }
  // Live grading: a total leg the score has already decided is graded now. A decided loss closes the offer
  // like a graded one; a decided win/push drops out of the PROBABILITY set and the survivors reprice there.
  // It stays in the PAYOUT set: the banked points mean the leg pays like a graded win.
  const liveRemaining: Leg[] = []
  for (const leg of remaining) {
    const g = games.get(leg.gameId)
    const decided = g ? liveLegDecided(leg, g) : null
    if (decided === 'lost') return { ok: false, reason: 'dead' }
    if (decided === null) liveRemaining.push(leg)
  }
  remaining.length = 0
  remaining.push(...liveRemaining)
  if (remaining.length === 0) return { ok: false, reason: 'closed' }
  for (const leg of remaining) {
    const g = games.get(leg.gameId)
    if (!g || gameClosed(g, now, rules).closed) return { ok: false, reason: 'closed' }
  }
  // Value the pieces: a singleton leg at its own probability; a same-game group as ONE joint piece under the
  // placement correlation model, so the pieces still multiply to the win probability.
  const byGame = new Map<number, Leg[]>()
  for (const leg of remaining) {
    const arr = byGame.get(leg.gameId)
    if (arr) arr.push(leg)
    else byGame.set(leg.gameId, [leg])
  }
  const probs: number[] = []
  for (const [gid, gLegs] of byGame) {
    const g = games.get(gid)
    if (!g) return { ok: false, reason: 'closed' }
    if (gLegs.length === 1) {
      const p = legProbability(gLegs[0], g, rules)
      if (p == null) return { ok: false, reason: 'no_quote' }
      probs.push(p)
    } else {
      const gc = groupConditionsHeld(g, gLegs, rules, liveSigmaScale(g))
      if (!gc) return { ok: false, reason: 'no_quote' }
      probs.push(jointProb(gc.legs, gc.rho))
    }
  }
  const dec =
    bet.kind === 'straight'
      ? americanToDecimal(payoutLegs[0].price)
      : bet.ticketPrice != null && payoutLegs.length === bet.legs.length
        ? americanToDecimal(bet.ticketPrice)
        : parlayDecimal(payoutLegs.map(l => l.price))
  const payout = payoutCents(bet.stakeCents, dec)
  const winProb = probs.reduce((a, b) => a * b, 1)
  const value = Math.max(0, Math.min(Math.floor(payout * winProb * (1 - rules.cashoutMarginBp / 10_000)), payout))
  // Below 5% of the stake the offer closes rather than paying a nominal amount (the server's DEAD rule).
  if (value * 20 < bet.stakeCents) return { ok: false, reason: 'too_low' }
  return { ok: true, cents: value, payoutCents: payout, winProb }
}

/** The total for a set of bets (a round robin's open parlays): every one must be offerable, or the group is not. */
export function cashoutGroup(bets: readonly PlacedBet[], games: ReadonlyMap<number, BoardGame>, rules: ContestRules, now: number):
  { ok: true; cents: number; stakeCents: number; offers: { id: string; cents: number }[] } | { ok: false; reason: CashoutReason } {
  const open = bets.filter(b => b.status === 'pending')
  if (open.length === 0) return { ok: false, reason: 'settled' }
  const offers: { id: string; cents: number }[] = []
  for (const b of open) {
    const o = cashoutOffer(b, games, rules, now)
    if (!o.ok) return o
    offers.push({ id: b.id, cents: o.cents })
  }
  return { ok: true, cents: offers.reduce((a, o) => a + o.cents, 0), stakeCents: open.reduce((a, b) => a + b.stakeCents, 0), offers }
}
