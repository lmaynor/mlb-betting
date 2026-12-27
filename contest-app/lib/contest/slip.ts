/**
 * Bet-slip math and validation: a TypeScript mirror of contest/slips.py so the slip can preview exactly what the server will price
 * and refuse. The server re-validates everything; this only keeps the UI honest and fast.
 *
 * Parlay-family kind derivation (`deriveKind` / `effectiveKind`) mirrors `contest/sgp.py derive_kind`: a parlay whose picks span
 * 2+ games with at least one game carrying 2+ legs derives kind `'sgpx'` at display, payload, and mirror time.
 */
import { americanToDecimal, boostedDecimal, boostedPayoutCents, decimalToAmerican, fmtMoney, fmtPrice, parlayDecimal, payoutCents } from './odds'
import { sgpPairOk, sgpPrice, ticketPrice } from './sgp'
import type { BetKind, BoardGame, ContestRules, Market, Pick, Side } from './types'

export function makePick(game: BoardGame, market: Market, side: Side): Pick | null {
  if (market === 'spread' && game.spread && (side === 'home' || side === 'away'))
    return { gameId: game.id, market, side, line: side === 'home' ? game.spread.line : -game.spread.line, price: game.spread[side] }
  if (market === 'total' && game.total && (side === 'over' || side === 'under'))
    return { gameId: game.id, market, side, line: game.total.line, price: game.total[side] }
  if (market === 'ml' && game.ml && (side === 'home' || side === 'away')) return { gameId: game.id, market, side, line: null, price: game.ml[side] }
  return null
}

export const samePick = (a: Pick, b: Pick) => a.gameId === b.gameId && a.market === b.market && a.side === b.side

/**
 * Line-aware selection identity, for board rendering only (OPS-166): an alt-line pick shares game, market, and
 * side with the main line and differs only in `line`, so the line-blind samePick would light the main button for
 * an alt pick. Moneyline picks carry line: null on both sides, so null === null keeps them matching. Mutation
 * identities (toggle-off, alt replacement) keep using samePick.
 */
export const sameSelection = (a: Pick, b: Pick) => samePick(a, b) && a.line === b.line

/**
 * Pure pick-toggle transition behind the board tap handler (OPS-166); the caller derives the kind from the
 * result. Rules:
 * - Tapping a selected pick removes it (samePick identity, line-blind on purpose).
 * - A leg from a new game always appends, whatever the current kind: an SGP pair plus an outside leg is an
 *   SGPx, never a replacement of the pair.
 * - From one pick, a valid same-game second leg forms the SGP pair.
 * - In SGP state, a same-game tap swaps the leg on the other axis of the pair.
 * - In parlay state, a same-game leg appends when its market is not already taken in that game (the group
 *   rule slipIssue enforces); a taken market replaces that game's leg.
 * - Teasers, round robins, and straights keep the one-leg-per-game replace.
 */
export function applyPickToggle(picks: readonly Pick[], p: Pick, kind: BetKind, sgpEnabled: boolean): Pick[] {
  if (picks.some(x => samePick(x, p))) return picks.filter(x => !samePick(x, p))
  if (!picks.some(x => x.gameId === p.gameId)) return [...picks, p]
  if (sgpEnabled && picks.length === 1 && sgpPairOk([picks[0], p])) return [picks[0], p]
  if (kind === 'sgp' && picks[0]?.gameId === p.gameId) {
    return [...picks.filter(x => (x.market === 'total') !== (p.market === 'total')), p]
  }
  if (kind === 'parlay' && !picks.some(x => x.gameId === p.gameId && x.market === p.market)) {
    return [...picks, p]
  }
  return [...picks.filter(x => x.gameId !== p.gameId), p]
}

/** True when 2+ selected picks belong to the same game (used to gate SGP visibility in the slip). */
export function hasSameGameLegs(picks: readonly Pick[]): boolean {
  const seen = new Set<number>()
  for (const p of picks) {
    if (seen.has(p.gameId)) return true
    seen.add(p.gameId)
  }
  return false
}

/** Parlay-family kind derived from pick shape; mirrors contest/sgp.py derive_kind. */
export function deriveKind(picks: readonly Pick[]): BetKind {
  if (picks.length <= 1) return 'straight'
  const games = new Set(picks.map(p => p.gameId))
  if (games.size >= 2 && games.size < picks.length) return 'sgpx'
  if (games.size === 1 && sgpPairOk(picks)) return 'sgp'
  return 'parlay'
}

/** Effective bet kind for display and placement: a parlay with an SGPx shape becomes 'sgpx' while state stays 'parlay'. */
export function effectiveKind(s: SlipState): BetKind {
  return s.kind === 'parlay' && deriveKind(s.picks) === 'sgpx' ? 'sgpx' : s.kind
}

/**
 * Mode derivation behind every pick change (OPS-227; lived in contest-client before, moved here so it is testable).
 * Until the player picks a bet type themselves (`chosen`), the slip follows the picks: one pick is a straight, two
 * or more are a parlay. A valid same-game pair used to default to 'sgp' here, which lit neither side of the
 * Straight/Parlay toggle and, on a live game, left the slip unplaceable (slipIssue refuses SGP in play) until the
 * player tapped Parlay by hand. In parlay state the same pair still prices off the correlated ticket price
 * (previewParlay / ticketPrice), exactly as the manual Parlay tap produced. A manually chosen mode is not fought:
 * a chosen parlay/teaser/round robin is kept (with the teaser/robin validity fallbacks to parlay), and a chosen
 * SGP survives pick changes while the picks still form a valid pair. OPS-229 later made a chosen SGP placeable
 * in play as well (slipIssue no longer refuses it live); the parlay default above stands as Luc set it.
 */
export function deriveSlipKind(next: readonly Pick[], s: SlipState, rules: ContestRules): { kind: BetKind; chosen: boolean } {
  const distinct = new Set(next.map(x => x.gameId)).size
  let kind: BetKind = 'straight'
  let chosen = Boolean(s.chosen)
  if (next.length <= 1) {
    kind = 'straight'
    chosen = false
  } else if (chosen && s.kind === 'sgp' && next.length === 2 && distinct === 1 && sgpPairOk(next)) {
    kind = 'sgp'
  } else if (chosen && (s.kind === 'parlay' || s.kind === 'teaser' || s.kind === 'round_robin')) {
    if (s.kind === 'teaser' && (next.some(x => x.market === 'ml') || next.length > rules.teaserMaxLegs)) kind = 'parlay'
    else if (s.kind === 'round_robin' && (next.length < rules.roundRobinMinPicks || next.length > rules.roundRobinMaxPicks)) kind = 'parlay'
    else kind = s.kind
  } else {
    kind = 'parlay'
    chosen = false
  }
  return { kind, chosen }
}

/** The line a teaser grades on: moved `points` in the bettor's favour. */
export function teasedLine(p: Pick, points: number): number | null {
  if (p.line == null) return null
  if (p.market === 'spread') return p.line + points
  if (p.market === 'total') return p.side === 'over' ? p.line - points : p.line + points
  return p.line
}

export const teaserPrice = (rules: ContestRules, points: number, legs: number): number | null => rules.teaser[String(points.toFixed(1))]?.[String(legs)] ?? null
export const teaserPointOptions = (rules: ContestRules): number[] => Object.keys(rules.teaser).map(Number).sort((a, b) => a - b)

/** Every k-index combination of 0..n-1, in lexicographic order (matches itertools.combinations). */
export function combinations(n: number, k: number): number[][] {
  const out: number[][] = []
  const cur: number[] = []
  const go = (start: number) => {
    if (cur.length === k) { out.push([...cur]); return }
    for (let i = start; i < n; i++) { cur.push(i); go(i + 1); cur.pop() }
  }
  if (k >= 1 && k <= n) go(0)
  return out
}

export const robinCount = (n: number, sizes: readonly number[]): number => [...new Set(sizes)].reduce((s, k) => s + combinations(n, k).length, 0)

/** One entry per chosen size: "by 2s" of 4 picks is 6 parlays. The slip spells this out so nobody has to guess the bet count. */
export const robinBreakdown = (n: number, sizes: readonly number[]): { k: number; count: number }[] =>
  [...new Set(sizes)].sort((a, b) => a - b).map(k => ({ k, count: combinations(n, k).length }))

export interface Preview { riskCents: number; payoutCents: number; toWinCents: number }
const mk = (risk: number, payout: number): Preview => ({ riskCents: risk, payoutCents: payout, toWinCents: payout - risk })

export const previewStraight = (p: Pick, stake: number, boostBp = 0): Preview => {
  const payout = payoutCents(stake, americanToDecimal(p.price))
  return mk(stake, boostBp > 0 ? boostedPayoutCents(payout, stake, boostBp) : payout)
}
export const previewParlay = (
  picks: readonly Pick[],
  stake: number,
  boostBp = 0,
  gamesById?: ReadonlyMap<number, BoardGame> | Record<number, BoardGame>,
  rules?: ContestRules,
): Preview | null => {
  if (hasSameGameLegs(picks)) {
    if (!gamesById || !rules) return null
    const tp = ticketPrice(picks, gamesById, rules)
    if (tp == null) return null
    const payout = payoutCents(stake, americanToDecimal(tp))
    return mk(stake, boostBp > 0 ? boostedPayoutCents(payout, stake, boostBp) : payout)
  }
  const payout = payoutCents(stake, parlayDecimal(picks.map(p => p.price)))
  return mk(stake, boostBp > 0 ? boostedPayoutCents(payout, stake, boostBp) : payout)
}

export function previewTeaser(picks: readonly Pick[], stake: number, points: number, rules: ContestRules, boostBp = 0): Preview | null {
  const price = teaserPrice(rules, points, picks.length)
  if (price == null) return null
  const payout = payoutCents(stake, americanToDecimal(price))
  return mk(stake, boostBp > 0 ? boostedPayoutCents(payout, stake, boostBp) : payout)
}

/** A same-game parlay pays its quoted ticket price, not the product of its legs. */
export function previewSgp(picks: readonly Pick[], game: BoardGame | undefined, stake: number, rules: ContestRules, boostBp = 0): Preview | null {
  const price = sgpPrice(picks, game, rules)
  if (price == null) return null
  const payout = payoutCents(stake, americanToDecimal(price))
  return mk(stake, boostBp > 0 ? boostedPayoutCents(payout, stake, boostBp) : payout)
}

/** Total at risk and the all-win payout of a round robin: the sum over every parlay (each at `unit`). */
export function previewRobin(picks: readonly Pick[], sizes: readonly number[], unit: number, boostBp = 0): Preview {
  let payout = 0
  let count = 0
  for (const k of [...new Set(sizes)]) {
    for (const combo of combinations(picks.length, k)) {
      const p = payoutCents(unit, parlayDecimal(combo.map(i => picks[i].price)))
      payout += boostBp > 0 ? boostedPayoutCents(p, unit, boostBp) : p
      count += 1
    }
  }
  return mk(unit * count, payout)
}

/** `chosen`: the player picked a bet type themselves; until then the slip follows the picks (one price is a straight, two or more a parlay). */
export interface SlipState { kind: BetKind; picks: Pick[]; teaserPoints: number; robinSizes: number[]; chosen?: boolean; boost: boolean }

/** Profit boosts live on the straight/parlay family only -- never teasers or round robins (OPS-164).
    Mirrors BOOST_KINDS in contest/slips.py. 'sgpx' is a parlay-family shape derived at placement. */
export const boostEligible = (kind: BetKind): boolean =>
  kind === 'straight' || kind === 'parlay' || kind === 'sgp' || kind === 'sgpx'

/** The lit/dim state of the boost balance pills: `remaining` lit of `total`, clamped. The slip
    renders one pill per entry, in order. */
export function boostPills(remaining: number, total: number): boolean[] {
  const n = Math.max(0, Math.floor(total))
  const lit = Math.min(n, Math.max(0, Math.floor(remaining)))
  return Array.from({ length: n }, (_, i) => i < lit)
}

export interface Closed { closed: boolean; reason: string }
/** Owner rule (2026-12-12): a game's market closes ONLY at the live 4th-quarter 2:00 mark, carried on
 * `state.closed` from the ESPN clock. Pregame never closes early: a scheduled game is open right up to
 * kickoff. At/past kickoff, a game whose live state has not landed yet sits in the kickoff seam (shown
 * closed, never priced off pregame quotes) until it flips to 'live' and the branch above governs. `now`
 * is the server render time, ticked on the client. */
export function gameClosed(g: BoardGame, now: number, rules: ContestRules): Closed {
  if (rules.halftimeEnabled && g.halftime?.open && g.status !== 'final' && g.status !== 'void') return { closed: false, reason: '' }       // the break: straights only (slipIssue)
  if (g.status === 'live') {
    if (rules.liveEnabled && g.state && !g.state.closed) return { closed: false, reason: '' }
    if (rules.liveEnabled && g.state?.closed) return { closed: true, reason: 'Closed late' }
    return { closed: true, reason: 'In play' }
  }
  if (g.status !== 'scheduled') return { closed: true, reason: g.status === 'void' ? 'Postponed' : 'Final' }
  // A scheduled game is pregame at any clock time (owner rule 2026-12-12, as amended): status keys off
  // ESPN's stored state, so a listed kickoff that has passed with no live state reported is still open.
  return { closed: false, reason: '' }
}

/** First reason this slip cannot be placed, or null. `stake` is cents (per bet; per parlay for a round robin). Mirrors validate_slip. */
export function slipIssue(
  s: SlipState,
  stake: number,
  balance: number,
  rules: ContestRules,
  gamesById?: ReadonlyMap<number, BoardGame> | Record<number, BoardGame>,
  halftimeGames: ReadonlySet<number> = new Set(),
): string | null {
  const n = s.picks.length
  const games = new Set(s.picks.map(p => p.gameId))
  const getGame = (id: number) => (gamesById instanceof Map ? gamesById.get(id) : (gamesById as Record<number, BoardGame> | undefined)?.[id])
  if (n === 0) return 'Add a pick'
  const perBet = (risk: number, min = rules.minStakeCents, parlays = 1): string | null => {
    const of = `${parlays} parlays x ${fmtMoney(stake)} = ${fmtMoney(risk)}`
    const cap = `${rules.maxStakeBp / 100}% of your bankroll (${fmtMoney(Math.floor((balance * rules.maxStakeBp) / 10_000))})`
    if (stake < min) return `Minimum stake is ${fmtMoney(min)}${parlays > 1 ? ' per parlay' : ''}`
    if (risk > balance) return parlays > 1 ? `${of} is more than your bankroll` : 'Not enough bankroll'
    if (risk > min && risk * 10_000 > balance * rules.maxStakeBp) return parlays > 1 ? `${of} is over ${cap}` : `Maximum is ${cap}`
    return null
  }
  const atTheBreak = s.picks.filter(p => halftimeGames.has(p.gameId))
  if (atTheBreak.length > 0) {
    if (s.kind !== 'straight') return 'Halftime bets are straights only'
    if (stake > rules.minStakeCents && stake * 10_000 > balance * rules.halftimeMaxStakeBp) return `Halftime max is ${rules.halftimeMaxStakeBp / 100}% of your bankroll`
  }
  const hasLive = s.picks.some(p => getGame(p.gameId)?.status === 'live')
  if (hasLive && s.kind === 'teaser') return 'Teasers are not offered in play'
  if (s.kind === 'straight') return perBet(stake * n)
  if (s.kind === 'sgp') {
    if (!rules.sgpEnabled) return 'Same-game parlays are off'
    if (games.size !== 1) return 'Both legs must be on one game'
    if (n < 2) return 'Add a spread, moneyline, or total from the same game'
    if (!sgpPairOk(s.picks)) return 'Pair a spread or moneyline with the total'
    if (sgpPrice(s.picks, getGame(s.picks[0]?.gameId), rules) == null) return 'This pair cannot be priced right now'
    return perBet(stake)
  }
  if (s.kind === 'parlay') {
    if (n < rules.parlayMinLegs) return `Parlays need ${rules.parlayMinLegs}+ legs`
    if (n > rules.parlayMaxLegs) return `Parlays allow at most ${rules.parlayMaxLegs} legs`
    const byGame = new Map<number, Set<Market>>()
    for (const p of s.picks) {
      const ms = byGame.get(p.gameId) ?? new Set<Market>()
      if (ms.has(p.market)) return 'One pick per market in a game'
      ms.add(p.market)
      byGame.set(p.gameId, ms)
    }
    if (hasSameGameLegs(s.picks)) {
      if (!gamesById || ticketPrice(s.picks, gamesById, rules) == null) return 'This combination cannot be priced right now'
    }
    return perBet(stake)
  }
  if (games.size !== n) return 'One leg per game'
  if (s.kind === 'teaser') {
    if (n < rules.teaserMinLegs) return `Teasers need ${rules.teaserMinLegs}+ legs`
    if (n > rules.teaserMaxLegs) return `Teasers allow at most ${rules.teaserMaxLegs} legs`
    if (s.picks.some(p => p.market === 'ml')) return 'Teasers are spreads and totals only'
    if (teaserPrice(rules, s.teaserPoints, n) == null) return 'That teaser is not offered'
    return perBet(stake)
  }
  if (n < rules.roundRobinMinPicks) return `Round robins need ${rules.roundRobinMinPicks}+ picks`
  if (n > rules.roundRobinMaxPicks) return `Round robins allow at most ${rules.roundRobinMaxPicks} picks`
  if (s.robinSizes.length === 0) return 'Choose a parlay size'
  if (s.robinSizes.some(k => k < 2 || k > Math.min(n, rules.roundRobinMaxPicks))) return 'Pick sizes that fit your pick count'
  const count = robinCount(n, s.robinSizes)
  if (count > rules.roundRobinMaxParlays) return `${count} parlays is over the limit of ${rules.roundRobinMaxParlays}`
  if (stake < rules.roundRobinMinUnitCents) return perBet(stake * count, rules.roundRobinMinUnitCents, count)       // the per-parlay minimum is the more specific message
  if (stake * count < rules.minStakeCents) return `Round robin total risk must be at least ${fmtMoney(rules.minStakeCents)}`
  return perBet(stake * count, rules.roundRobinMinUnitCents, count)
}

export interface SlipPillModel {
  count: number
  label: string
  oddsLabel: string | null
  riskCents: number | null
  payoutCents: number | null
}

export function slipPillSummary(
  slip: SlipState,
  stakeCents: number | null,
  byId: ReadonlyMap<number, BoardGame>,
  rules: ContestRules,
): SlipPillModel | null {
  const nPicks = slip.picks.length
  if (nPicks === 0) return null

  const distinct = new Set(slip.picks.map(p => p.gameId)).size
  const boostBp = slip.boost && boostEligible(slip.kind) ? rules.profitBoostBp : 0

  let label = 'Bet Slip'
  let rawOdds: number | null = null
  if (nPicks === 1) {
    label = 'Straight'
    rawOdds = slip.picks[0].price
  } else {
    if (slip.kind === 'parlay') {
      label = effectiveKind(slip) === 'sgpx' ? `${nPicks}-Leg SGPx` : `${nPicks}-Leg Parlay`
      rawOdds = distinct === nPicks
        ? decimalToAmerican(parlayDecimal(slip.picks.map(p => p.price)))
        : ticketPrice(slip.picks, byId, rules)
    } else if (slip.kind === 'sgp') {
      label = `${nPicks}-Leg SGP`
      rawOdds = sgpPrice(slip.picks, byId.get(slip.picks[0]?.gameId), rules)
    } else if (slip.kind === 'teaser') {
      label = `${nPicks}-Leg Teaser`
      rawOdds = teaserPrice(rules, slip.teaserPoints, nPicks)
    } else if (slip.kind === 'round_robin') {
      label = `${robinCount(nPicks, slip.robinSizes)} Parlays`
    } else {
      label = `${nPicks} Straights`
    }
  }

  let pillPreview: Preview | null = null
  if (stakeCents != null && stakeCents > 0) {
    if (slip.kind === 'straight') {
      pillPreview = nPicks === 1
        ? previewStraight(slip.picks[0], stakeCents, boostBp)
        : {
            riskCents: stakeCents * nPicks,
            payoutCents: slip.picks.reduce((s, p) => s + previewStraight(p, stakeCents, boostBp).payoutCents, 0),
            toWinCents: 0,
          }
    } else if (slip.kind === 'parlay') {
      pillPreview = previewParlay(slip.picks, stakeCents, boostBp, byId, rules)
    } else if (slip.kind === 'teaser') {
      pillPreview = previewTeaser(slip.picks, stakeCents, slip.teaserPoints, rules, boostBp)
    } else if (slip.kind === 'sgp') {
      pillPreview = previewSgp(slip.picks, byId.get(slip.picks[0]?.gameId), stakeCents, rules, boostBp)
    } else {
      pillPreview = previewRobin(slip.picks, slip.robinSizes, stakeCents, boostBp)
    }
  }

  let oddsLabel: string | null
  if (slip.boost && boostEligible(slip.kind) && pillPreview && pillPreview.riskCents > 0 && ((slip.kind === 'straight' && nPicks === 1) || slip.kind !== 'round_robin')) {
    oddsLabel = fmtPrice(decimalToAmerican(boostedDecimal(pillPreview.payoutCents / pillPreview.riskCents, 0)))
  } else {
    oddsLabel = rawOdds != null ? fmtPrice(rawOdds) : null
  }

  return {
    count: nPicks,
    label,
    oddsLabel,
    riskCents: pillPreview?.riskCents ?? null,
    payoutCents: pillPreview?.payoutCents ?? null,
  }
}
