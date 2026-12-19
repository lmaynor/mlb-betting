/**
 * Same-game parlay and same-game group pricing: a TypeScript mirror of contest/sgp.py so the slip can show the ticket
 * price the server will quote.
 *
 * Model: one game is a bivariate normal over (home margin M, game total T). Standardized latents u, v have signed
 * correlation rho from the OPS-157 curve (or organiser override). Moneyline correlation is derived automatically from
 * the same latent (no flat 0.05 anymore). Subsets of 2-3 distinct main-line game-line legs price by rectangle
 * integration under bvnCdf. The server re-prices the ticket and refuses a mismatch (PRICE_CHANGED).
 */
import { americanToDecimal, devig, normCdf, normInv } from './odds'
import { probToAmerican } from './margin'
import type { BoardGame, ContestRules, Market, Pick, Side } from './types'

const EPS = 1e-6
const GAME_MARKETS = new Set<Market>(['spread', 'ml', 'total'])

export interface GroupLegCondition {
  market: Market
  side: Side
  axis: 'margin' | 'total'
  lo: number | null
  hi: number | null
}

export interface GroupConditionResult {
  gameId: number
  rho: number
  legs: GroupLegCondition[]
}

/** P(Z1 < a, Z2 < b) for standard normals with correlation rho: Simpson's rule on int_{-8}^{a} phi(x) Phi((b - rho x) / s) dx (same grid as the server). */
export function bvnCdf(a: number, b: number, rho: number, steps = 2000): number {
  if (a <= -8) return 0
  const s = Math.sqrt(Math.max(1 - rho * rho, 1e-12))
  const h = (a + 8) / steps
  let total = 0
  for (let i = 0; i <= steps; i++) {
    const x = -8 + i * h
    const f = (Math.exp(-0.5 * x * x) / Math.sqrt(2 * Math.PI)) * normCdf((b - rho * x) / s)
    total += i === 0 || i === steps ? f : i % 2 ? 4 * f : 2 * f
  }
  return (total * h) / 3
}

/** The pair a same-game parlay accepts: one game, a spread or the moneyline with the total. */
export function sgpPairOk(picks: readonly Pick[]): boolean {
  if (picks.length !== 2 || picks[0].gameId !== picks[1].gameId) return false
  const m = new Set(picks.map(p => p.market))
  return m.size === 2 && m.has('total') && (m.has('spread') || m.has('ml'))
}

function clampProb(p: number): number {
  return Math.min(Math.max(p, EPS), 1 - EPS)
}

function clampZ(z: number): number {
  return Math.min(Math.max(z, -8), 8)
}

/** True when the pick is on the board's own number (an alt line cannot ride in a same-game group). */
function onMainLine(g: BoardGame, p: Pick): boolean {
  if (p.market === 'spread' && g.spread) return p.line === (p.side === 'home' ? g.spread.line : -g.spread.line)
  if (p.market === 'total' && g.total) return p.line === g.total.line
  return p.market === 'ml' && p.line === null
}

function hasTwoSidedQuote(g: BoardGame, p: Pick): boolean {
  if (p.market === 'spread') return g.spread != null && (p.side === 'home' || p.side === 'away')
  if (p.market === 'total') return g.total != null && (p.side === 'over' || p.side === 'under')
  if (p.market === 'ml') return g.ml != null && (p.side === 'home' || p.side === 'away')
  return false
}

/** Signed (margin, total) latent correlation for one game (mirror of contest/sgp.py + contest/rules.py sgp_latent_rho). */
export function latentRho(game: BoardGame, rules: ContestRules): number {
  const mag =
    rules.sgpRhoCurve && game.spread && game.total && game.total.line > 0
      ? Math.min(0.3, Math.max(0, -0.048 + (0.665 * Math.abs(game.spread.line)) / game.total.line))
      : rules.sgpRhoBp / 10_000
  let sign = 1
  if (game.spread && game.spread.line < 0) {
    sign = 1
  } else if (game.spread && game.spread.line > 0) {
    sign = -1
  } else if (game.ml) {
    const pHomeMl = clampProb(devig(game.ml.home, game.ml.away))
    sign = pHomeMl > 0.5 ? 1 : -1
  }
  return sign * mag
}

/** Build the latent (margin, total) rectangle conditions for 2-3 distinct main-line picks on one game (mirror of contest/sgp.py group_conditions). */
export function groupConditions(game: BoardGame, picks: readonly Pick[], rules: ContestRules): GroupConditionResult | null {
  if (picks.length < 2 || picks.length > 3) return null
  if (new Set(picks.map(p => p.gameId)).size !== 1) return null
  const markets = picks.map(p => p.market)
  if (new Set(markets).size !== markets.length || markets.some(m => !GAME_MARKETS.has(m))) return null
  for (const p of picks) {
    if (!hasTwoSidedQuote(game, p) || !onMainLine(game, p)) return null
  }

  let tCover: number | null = null
  let u0: number | null = null
  if (game.spread) {
    const sigmaM = rules.cashoutSigma.spread
    const pHomeCover = clampProb(devig(game.spread.home, game.spread.away))
    tCover = normInv(1 - pHomeCover)
    u0 = tCover + game.spread.line / sigmaM
  } else if (game.ml) {
    const pHomeMl = clampProb(devig(game.ml.home, game.ml.away))
    u0 = normInv(1 - pHomeMl)
  }

  let tTot: number | null = null
  if (game.total) {
    const pOver = clampProb(devig(game.total.over, game.total.under))
    tTot = normInv(1 - pOver)
  }

  const legs: GroupLegCondition[] = []
  for (const p of picks) {
    if (p.market === 'spread') {
      if (tCover == null) return null
      legs.push({ market: p.market, side: p.side, axis: 'margin', lo: p.side === 'home' ? tCover : null, hi: p.side === 'home' ? null : tCover })
    } else if (p.market === 'ml') {
      if (u0 == null) return null
      legs.push({ market: p.market, side: p.side, axis: 'margin', lo: p.side === 'home' ? u0 : null, hi: p.side === 'home' ? null : u0 })
    } else {
      if (tTot == null) return null
      legs.push({ market: p.market, side: p.side, axis: 'total', lo: p.side === 'over' ? tTot : null, hi: p.side === 'over' ? null : tTot })
    }
  }

  return { gameId: game.id, rho: latentRho(game, rules), legs }
}

/** Rectangle probability under the (u, v) bivariate normal with correlation rho (mirror of contest/sgp.py joint_prob). */
export function jointProb(conds: readonly GroupLegCondition[], rho: number): number {
  let loU = -8, hiU = 8, loV = -8, hiV = 8
  for (const c of conds) {
    if (c.axis === 'margin') {
      if (c.lo != null) loU = Math.max(loU, clampZ(c.lo))
      if (c.hi != null) hiU = Math.min(hiU, clampZ(c.hi))
    } else {
      if (c.lo != null) loV = Math.max(loV, clampZ(c.lo))
      if (c.hi != null) hiV = Math.min(hiV, clampZ(c.hi))
    }
  }
  if (loU >= hiU || loV >= hiV) return 0
  const p = bvnCdf(hiU, hiV, rho) - bvnCdf(loU, hiV, rho) - bvnCdf(hiU, loV, rho) + bvnCdf(loU, loV, rho)
  return Math.max(0, Math.min(1, p))
}

/** The groupConditions latent refit to the current board, thresholds read at the lines the player HOLDS (mirror of
 * contest/sgp.py group_conditions_held, for cash out): a held spread/total line shifts its threshold by
 * (current - held) / sigma in latent units; a moneyline leg's threshold is unchanged. `sigmaScale` (live cash
 * out only) shrinks both sigmas toward the remaining game's variance; placement never passes it. */
export function groupConditionsHeld(game: BoardGame, legs: readonly Pick[], rules: ContestRules, sigmaScale = 1): GroupConditionResult | null {
  if (legs.length < 2 || legs.length > 3) return null
  const markets = legs.map(p => p.market)
  if (new Set(markets).size !== markets.length || markets.some(m => !GAME_MARKETS.has(m))) return null
  for (const p of legs) {
    if (!hasTwoSidedQuote(game, p)) return null
  }

  let tCover: number | null = null
  let u0: number | null = null
  if (game.spread) {
    const sigmaM = rules.cashoutSigma.spread * sigmaScale
    const pHomeCover = clampProb(devig(game.spread.home, game.spread.away))
    tCover = normInv(1 - pHomeCover)
    u0 = tCover + game.spread.line / sigmaM
  } else if (game.ml) {
    const pHomeMl = clampProb(devig(game.ml.home, game.ml.away))
    u0 = normInv(1 - pHomeMl)
  }

  let tTot: number | null = null
  if (game.total) {
    const pOver = clampProb(devig(game.total.over, game.total.under))
    tTot = normInv(1 - pOver)
  }

  const out: GroupLegCondition[] = []
  for (const p of legs) {
    if (p.market === 'spread') {
      if (tCover == null || p.line == null || !game.spread) return null
      const heldHome = p.side === 'home' ? p.line : -p.line
      const thr = tCover + (game.spread.line - heldHome) / (rules.cashoutSigma.spread * sigmaScale)
      out.push({ market: p.market, side: p.side, axis: 'margin', lo: p.side === 'home' ? thr : null, hi: p.side === 'home' ? null : thr })
    } else if (p.market === 'ml') {
      if (u0 == null) return null
      out.push({ market: p.market, side: p.side, axis: 'margin', lo: p.side === 'home' ? u0 : null, hi: p.side === 'home' ? null : u0 })
    } else {
      if (tTot == null || p.line == null || !game.total) return null
      const thr = tTot + (p.line - game.total.line) / (rules.cashoutSigma.total * sigmaScale)
      out.push({ market: p.market, side: p.side, axis: 'total', lo: p.side === 'over' ? thr : null, hi: p.side === 'over' ? null : thr })
    }
  }

  return { gameId: game.id, rho: latentRho(game, rules), legs: out }
}

/** American price of a whole slip mixing same-game groups and singletons (mirror of contest/sgp.py ticket_price). */
export function ticketPrice(
  picks: readonly Pick[],
  gamesById: ReadonlyMap<number, BoardGame> | Record<number, BoardGame>,
  rules: ContestRules,
): number | null {
  if (!picks.length) return null
  const byGame = new Map<number, Pick[]>()
  for (const p of picks) {
    const arr = byGame.get(p.gameId)
    if (arr) arr.push(p)
    else byGame.set(p.gameId, [p])
  }
  const hasGroup = Array.from(byGame.values()).some(g => g.length >= 2)
  if (hasGroup && !rules.sgpEnabled) return null

  const getGame = (id: number) => (gamesById instanceof Map ? gamesById.get(id) : (gamesById as Record<number, BoardGame>)[id])
  let implied = 1
  for (const [gameId, gPicks] of byGame.entries()) {
    if (gPicks.length === 1) {
      implied *= 1 / americanToDecimal(gPicks[0].price)
    } else {
      const game = getGame(gameId)
      if (!game) return null
      const gc = groupConditions(game, gPicks, rules)
      if (!gc) return null
      const joint = jointProb(gc.legs, gc.rho)
      if (joint < 0.01 || joint > 0.9) return null
      implied *= joint * (1 + rules.sgpMarginBp / 10_000)
    }
  }
  return probToAmerican(Math.min(implied, 0.985))
}

/** The contest's American ticket price for a 2-leg SGP pair, or null when it cannot be priced. */
export function sgpPrice(picks: readonly Pick[], g: BoardGame | undefined, rules: ContestRules): number | null {
  if (!g || !rules.sgpEnabled || !sgpPairOk(picks)) return null
  const gc = groupConditions(g, picks, rules)
  if (!gc) return null
  const joint = jointProb(gc.legs, gc.rho)
  if (joint < 0.01 || joint > 0.9) return null
  return probToAmerican(Math.min(joint * (1 + rules.sgpMarginBp / 10_000), 0.985))
}
