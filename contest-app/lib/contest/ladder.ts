import { altPrice } from './margin'
import { applyPickToggle, samePick } from './slip'
import type { BetKind, BoardGame, ContestRules, Pick, Side } from './types'

export interface LadderSide {
  side: Side
  line: number
  price: number
}

export interface LadderRow {
  key: number
  isMain: boolean
  left: LadderSide | null
  right: LadderSide | null
}

const STEP = 0.5
const HALF_STEPS = 6

export function ladderRows(g: BoardGame, market: 'spread' | 'total', rules: ContestRules): LadderRow[] {
  if (!rules.altLinesEnabled) return []
  const rows: LadderRow[] = []

  if (market === 'spread') {
    if (!g.spread) return []
    const mainAway = -g.spread.line
    for (let k = -HALF_STEPS; k <= HALF_STEPS; k++) {
      const awayLine = mainAway + k * STEP
      const homeLine = -awayLine
      const awayPrice = altPrice(g, 'spread', 'away', awayLine, rules)
      const homePrice = altPrice(g, 'spread', 'home', homeLine, rules)
      if (awayPrice == null && homePrice == null) continue
      rows.push({
        key: awayLine,
        isMain: k === 0,
        left: awayPrice != null ? { side: 'away', line: awayLine, price: awayPrice } : null,
        right: homePrice != null ? { side: 'home', line: homeLine, price: homePrice } : null,
      })
    }
  } else {
    if (!g.total) return []
    const mainTotal = g.total.line
    for (let k = -HALF_STEPS; k <= HALF_STEPS; k++) {
      const line = mainTotal + k * STEP
      const overPrice = altPrice(g, 'total', 'over', line, rules)
      const underPrice = altPrice(g, 'total', 'under', line, rules)
      if (overPrice == null && underPrice == null) continue
      rows.push({
        key: line,
        isMain: k === 0,
        left: overPrice != null ? { side: 'over', line, price: overPrice } : null,
        right: underPrice != null ? { side: 'under', line, price: underPrice } : null,
      })
    }
  }

  if (rows.length <= 7) return rows
  const mainIdx = rows.findIndex(r => r.isMain)
  if (mainIdx === -1) return rows.slice(0, 7)
  const start = Math.max(0, Math.min(mainIdx - 3, rows.length - 7))
  return rows.slice(start, start + 7)
}

/**
 * Alt-ladder tap transition. The one alt-specific case is a different line on a leg already in the
 * slip (same game, market, and side): that leg's line is replaced in place. Every other case is the
 * main-line transition (`applyPickToggle`), so a second pick on the same game accumulates exactly as
 * a main-line tap does: it forms the SGP pair from one pick, appends in parlay state when its market
 * is free in that game, and swaps the pair's other-axis leg in SGP state. The previous alt handler
 * replaced ALL of the game's picks whenever any same-game pick existed, so building an SGP from two
 * alt legs (or an alt after a main-line leg) silently dropped the first leg.
 */
export function applyAltToggle(picks: readonly Pick[], p: Pick, kind: BetKind, sgpEnabled: boolean): Pick[] {
  const existing = picks.find(x => samePick(x, p))
  if (existing && existing.line !== p.line) return picks.map(x => (samePick(x, p) ? p : x))
  return applyPickToggle(picks, p, kind, sgpEnabled)
}
