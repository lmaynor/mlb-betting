import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { SAMPLE_RULES } from './fixture'
import { hasSameGameLegs, slipIssue, type SlipState } from './slip'
import type { BoardGame, Pick } from './types'

const p = (gameId: number, market: Pick['market'], side: Pick['side'], line: number | null = market === 'ml' ? null : market === 'total' ? 52.5 : -10.5): Pick => ({
  gameId,
  market,
  side,
  line,
  price: -110,
})

const mkGame = (id: number): BoardGame => ({
  id,
  round: 'Bowl',
  commence: '2026-12-20T17:00:00Z',
  status: 'scheduled',
  away: { abbr: `A${id}`, name: `Away ${id}`, espnId: null },
  home: { abbr: `H${id}`, name: `Home ${id}`, espnId: null },
  spread: { line: -10.5, home: -110, away: -110 },
  total: { line: 52.5, over: -110, under: -110 },
  ml: { home: -380, away: 300 },
})

const mkSlip = (kind: SlipState['kind'], picks: Pick[], teaserPoints = 6.0): SlipState => ({
  kind,
  picks,
  teaserPoints,
  robinSizes: [2],
  boost: false,
})

describe('slip SGP visibility helper', () => {
  it('returns true when 2+ picks share the same gameId', () => {
    assert.equal(hasSameGameLegs([p(101, 'spread', 'home'), p(101, 'total', 'over')]), true)
    assert.equal(hasSameGameLegs([p(101, 'spread', 'home'), p(102, 'ml', 'away'), p(101, 'total', 'over')]), true)
  })

  it('returns false when all picks belong to different games', () => {
    assert.equal(hasSameGameLegs([]), false)
    assert.equal(hasSameGameLegs([p(101, 'spread', 'home')]), false)
    assert.equal(hasSameGameLegs([p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]), false)
  })
})

describe('slipIssue parlay expansion', () => {
  const rules = { ...SAMPLE_RULES, parlayMaxLegs: 10 }
  const games = new Map(Array.from({ length: 11 }, (_, i) => [101 + i, mkGame(101 + i)]))

  it('accepts a parlay with two same-game legs when games map is supplied', () => {
    const picks = [p(101, 'spread', 'home'), p(101, 'total', 'over'), p(102, 'ml', 'away')]
    assert.equal(slipIssue(mkSlip('parlay', picks), 10_000, 500_000, rules, games), null)
  })

  it('still refuses a teaser with two same-game legs', () => {
    const picks = [p(101, 'spread', 'home'), p(101, 'total', 'over')]
    assert.equal(slipIssue(mkSlip('teaser', picks), 10_000, 500_000, rules, games), 'One leg per game')
  })

  it('accepts a 10-leg parlay and refuses an 11-leg parlay under parlayMaxLegs 10', () => {
    const ten = Array.from({ length: 10 }, (_, i) => p(101 + i, 'spread', 'home'))
    const eleven = Array.from({ length: 11 }, (_, i) => p(101 + i, 'spread', 'home'))
    assert.equal(slipIssue(mkSlip('parlay', ten), 10_000, 500_000, rules, games), null)
    assert.equal(slipIssue(mkSlip('parlay', eleven), 10_000, 500_000, rules, games), 'Parlays allow at most 10 legs')
  })
})
