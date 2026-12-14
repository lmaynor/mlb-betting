import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { cashoutGroup, cashoutOffer } from './cashout'
import { groupConditionsHeld, jointProb } from './sgp'
import { SAMPLE_RULES } from './fixture'
import type { BoardGame, PlacedBet } from './types'

const GAME: BoardGame = {
  id: 1,
  round: 'Bowl Games',
  commence: '2026-12-20T18:00:00Z',
  status: 'scheduled',
  away: { abbr: 'AWY', name: 'Away', espnId: null },
  home: { abbr: 'HME', name: 'Home', espnId: null },
  spread: { line: -3.5, away: -110, home: -110 },
  total: { line: 51.5, over: -110, under: -110 },
  ml: { away: 150, home: -178 },
}

const GAMES = new Map<number, BoardGame>([[GAME.id, GAME]])
const NOW = Date.parse('2026-12-19T00:00:00Z')

const SGP_BET: PlacedBet = {
  id: 'bet-sgp-1',
  kind: 'sgp',
  groupId: null,
  stakeCents: 10_000,
  toWinCents: 26_000,
  status: 'pending',
  placedAt: '2026-12-18T12:00:00Z',
  teaserPoints: 0,
  ticketPrice: 260,
  legs: [
    { gameId: 1, market: 'spread', side: 'home', line: -3.5, price: -110, result: null },
    { gameId: 1, market: 'total', side: 'over', line: 51.5, price: -110, result: null },
  ],
}

const STRAIGHT_BET: PlacedBet = {
  id: 'bet-straight-1',
  kind: 'straight',
  groupId: null,
  stakeCents: 10_000,
  toWinCents: 15_000,
  status: 'pending',
  placedAt: '2026-12-18T12:00:00Z',
  teaserPoints: 0,
  legs: [
    { gameId: 1, market: 'ml', side: 'away', line: null, price: 150, result: null },
  ],
}

const TEASER_BET: PlacedBet = {
  id: 'bet-teaser-1',
  kind: 'teaser',
  groupId: null,
  stakeCents: 10_000,
  toWinCents: 8_333,
  status: 'pending',
  placedAt: '2026-12-18T12:00:00Z',
  teaserPoints: 6.0,
  legs: [
    { gameId: 1, market: 'spread', side: 'home', line: 2.5, price: -120, result: null },
    { gameId: 1, market: 'total', side: 'over', line: 45.5, price: -120, result: null },
  ],
}

const BIG_GAME: BoardGame = {
  ...GAME,
  id: 2,
  spread: { line: -13.5, away: -110, home: -110 },
  ml: { away: 400, home: -600 },
}
const BIG_GAMES = new Map<number, BoardGame>([[BIG_GAME.id, BIG_GAME]])

const BIG_SGP_BET: PlacedBet = {
  ...SGP_BET,
  id: 'bet-sgp-2',
  legs: [
    { gameId: 2, market: 'spread', side: 'home', line: -13.5, price: -110, result: null },
    { gameId: 2, market: 'total', side: 'over', line: 51.5, price: -110, result: null },
  ],
}

describe('contest cashout', () => {
  it('offers cash out on sgp bets at the ticket price', () => {
    // components/contest/bets-table.tsx CashoutControl renders the Cash Out button only when cashoutGroup returns ok.
    const offer = cashoutOffer(SGP_BET, GAMES, SAMPLE_RULES, NOW)
    assert.equal(offer.ok, true)
    if (offer.ok) {
      // ticket +260 on a $100 stake pays $360; at a flat board rho is 0 on the OPS-157 curve for a 3.5-point
      // spread, so the joint is the 0.25 product here, less the 5% cash-out margin.
      assert.equal(offer.payoutCents, 36_000)
      assert.equal(offer.cents, Math.floor(36_000 * 0.25 * 0.95))
    }
    assert.equal(cashoutGroup([SGP_BET], GAMES, SAMPLE_RULES, NOW).ok, true)
  })

  it('values a correlated sgp group by the joint, not the product of its legs', () => {
    const offer = cashoutOffer(BIG_SGP_BET, BIG_GAMES, SAMPLE_RULES, NOW)
    assert.equal(offer.ok, true)
    const gc = groupConditionsHeld(BIG_GAME, BIG_SGP_BET.legs, SAMPLE_RULES)
    assert.ok(gc && gc.rho > 0.1)
    if (offer.ok && gc) {
      assert.ok(Math.abs(offer.winProb - jointProb(gc.legs, gc.rho)) < 1e-9)
      assert.ok(offer.winProb > 0.25)   // favourite + over under positive correlation beats the independent product
    }
  })

  it('refuses cash out on an sgp whose game is final', () => {
    const finalGames = new Map<number, BoardGame>([[GAME.id, { ...GAME, status: 'final' }]])
    assert.deepEqual(cashoutOffer(SGP_BET, finalGames, SAMPLE_RULES, NOW), { ok: false, reason: 'closed' })
  })

  it('offers cash out on pending straight ml bets', () => {
    const offer = cashoutOffer(STRAIGHT_BET, GAMES, SAMPLE_RULES, NOW)
    assert.equal(offer.ok, true)
  })

  it('still refuses cash out on teaser bets', () => {
    assert.deepEqual(cashoutOffer(TEASER_BET, GAMES, SAMPLE_RULES, NOW), { ok: false, reason: 'teaser' })
  })
})
