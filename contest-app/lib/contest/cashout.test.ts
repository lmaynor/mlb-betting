import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { cashoutGroup, cashoutOffer } from './cashout'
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

describe('contest cashout', () => {
  it('refuses cash out on sgp bets', () => {
    // components/contest/bets-table.tsx CashoutControl renders the Cash Out button only when cashoutGroup returns ok,
    // so this is the gate that keeps the button off SGP bets.
    assert.deepEqual(cashoutOffer(SGP_BET, GAMES, SAMPLE_RULES, NOW), { ok: false, reason: 'sgp' })
    assert.deepEqual(cashoutGroup([SGP_BET], GAMES, SAMPLE_RULES, NOW), { ok: false, reason: 'sgp' })
  })

  it('offers cash out on pending straight ml bets', () => {
    const offer = cashoutOffer(STRAIGHT_BET, GAMES, SAMPLE_RULES, NOW)
    assert.equal(offer.ok, true)
  })

  it('still refuses cash out on teaser bets', () => {
    assert.deepEqual(cashoutOffer(TEASER_BET, GAMES, SAMPLE_RULES, NOW), { ok: false, reason: 'teaser' })
  })
})
