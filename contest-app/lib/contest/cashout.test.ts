import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { cashoutGroup, cashoutOffer, cashoutRefusalText, legProbability } from './cashout'
import { parlayDecimal, payoutCents } from './odds'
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

const LIVE_RULES = { ...SAMPLE_RULES, liveEnabled: true }

// Iowa @ Tennessee as the feed served it at 20:19:25Z on Dec 19, 2026: Q4 7:32, Iowa 19, Tennessee 24.
const IOWA_TENN: BoardGame = {
  id: 8,
  round: 'Bowl Games',
  commence: '2026-12-19T17:00:00Z',
  status: 'live',
  away: { abbr: 'IOWA', name: 'Iowa', espnId: null },
  home: { abbr: 'TENN', name: 'Tennessee', espnId: null },
  spread: { line: -3.5, away: 186, home: -233 },
  total: { line: 46.5, over: -102, under: -118 },
  ml: { away: 306, home: -400 },
  state: { homeScore: 24, awayScore: 19, detail: '7:32 - 4th Quarter', period: 4, clock: '7:32', closed: false },
}

const TEXAS_GAME: BoardGame = {
  ...GAME, id: 9,
  spread: { line: -18.5, away: -115, home: -105 },
  total: { line: 51.5, over: -108, under: -112 },
  ml: { away: 650, home: -1033 },
}
const MIAMI_GAME: BoardGame = {
  ...GAME, id: 10,
  spread: { line: -7.5, away: -110, home: -110 },
  total: { line: 61.5, over: -115, under: -105 },
  ml: { away: 245, home: -309 },
}
const BET36_GAMES = new Map<number, BoardGame>([[IOWA_TENN.id, IOWA_TENN], [TEXAS_GAME.id, TEXAS_GAME], [MIAMI_GAME.id, MIAMI_GAME]])

// Luc's bet 36 (production): the under 36.5 leg died when the score reached 43 points in the fourth quarter.
const BET36: PlacedBet = {
  id: 'bet-36',
  kind: 'sgpx',
  groupId: null,
  stakeCents: 100_000,
  toWinCents: 1_085_000,
  status: 'pending',
  placedAt: '2026-12-19T12:00:00Z',
  teaserPoints: 0,
  ticketPrice: 1085,
  legs: [
    { gameId: 8, market: 'spread', side: 'away', line: 4.0, price: -112, result: null },
    { gameId: 8, market: 'total', side: 'under', line: 36.5, price: -102, result: null },
    { gameId: 10, market: 'spread', side: 'home', line: -6.5, price: -140, result: null },
    { gameId: 9, market: 'spread', side: 'home', line: -17.0, price: -120, result: null },
  ],
}

describe('contest cashout live grading', () => {
  it('closes cash out when a live total leg has already lost on the score', () => {
    assert.deepEqual(cashoutOffer(BET36, BET36_GAMES, LIVE_RULES, NOW), { ok: false, reason: 'dead' })
  })

  it('grades a live under by the remaining game, not a fresh one', () => {
    const liveGame: BoardGame = {
      ...IOWA_TENN,
      total: { line: 44.5, over: -110, under: -110 },
      state: { homeScore: 17, awayScore: 19, detail: '11:05 - 4th Quarter', period: 4, clock: '11:05', closed: false },
    }
    const bet: PlacedBet = {
      id: 'bet-under', kind: 'straight', groupId: null, stakeCents: 10_000, toWinCents: 9_803,
      status: 'pending', placedAt: '2026-12-19T12:00:00Z', teaserPoints: 0,
      legs: [{ gameId: 8, market: 'total', side: 'under', line: 36.5, price: -102, result: null }],
    }
    const live = cashoutOffer(bet, new Map([[8, liveGame]]), LIVE_RULES, NOW)
    const fresh = cashoutOffer(bet, new Map([[8, { ...liveGame, status: 'scheduled', state: undefined }]]), LIVE_RULES, NOW)
    assert.equal(live.ok, true)
    assert.equal(fresh.ok, true)
    if (live.ok && fresh.ok) {
      assert.ok(live.winProb < 0.5 * fresh.winProb)   // 36 points banked: any score kills the under
      assert.ok(live.cents > 0)
    }
  })

  it('drops a decided over from the probability and still pays it in the payout', () => {
    const bet: PlacedBet = {
      id: 'bet-survivor', kind: 'parlay', groupId: null, stakeCents: 10_000, toWinCents: 26_000,
      status: 'pending', placedAt: '2026-12-19T12:00:00Z', teaserPoints: 0,
      legs: [
        { gameId: 8, market: 'total', side: 'over', line: 36.5, price: -110, result: null },
        { gameId: 8, market: 'spread', side: 'away', line: 4.0, price: -112, result: null },
      ],
    }
    const offer = cashoutOffer(bet, BET36_GAMES, LIVE_RULES, NOW)
    assert.equal(offer.ok, true)
    if (offer.ok) {
      const p = legProbability(bet.legs[1], IOWA_TENN, LIVE_RULES)
      assert.ok(p != null && Math.abs(offer.winProb - p) < 1e-12)
      // 43 points are banked against the over's 36.5 line: the leg has won, so the payout is the full
      // two-leg ticket, not the survivor alone (Dec 22, 2026 cashout fix; RUL-20261222-cashout-pricing).
      assert.equal(offer.payoutCents, payoutCents(10_000, parlayDecimal([-110, -112])))
    }
  })

  it('keeps a settled winner in the payout of a partially settled parlay', () => {
    const wonGame: BoardGame = { ...GAME, id: 3, status: 'final' }
    const bet: PlacedBet = {
      id: 'bet-partial', kind: 'parlay', groupId: null, stakeCents: 10_000, toWinCents: 26_000,
      status: 'pending', placedAt: '2026-12-18T12:00:00Z', teaserPoints: 0,
      legs: [
        { gameId: 3, market: 'ml', side: 'home', line: null, price: 145, result: 'win' },
        { gameId: 1, market: 'spread', side: 'home', line: -3.5, price: -110, result: null },
      ],
    }
    const games = new Map<number, BoardGame>([[GAME.id, GAME], [wonGame.id, wonGame]])
    const offer = cashoutOffer(bet, games, SAMPLE_RULES, NOW)
    assert.equal(offer.ok, true)
    if (offer.ok) {
      // Full two-leg payout (the +145 winner still pays); only the open leg carries probability (0.5 at a
      // flat board). Before the Dec 22, 2026 fix the payout was the surviving leg alone.
      assert.equal(offer.payoutCents, payoutCents(10_000, parlayDecimal([145, -110])))
      assert.ok(Math.abs(offer.winProb - 0.5) < 1e-12)
      assert.equal(offer.cents, Math.floor(offer.payoutCents * offer.winProb * (1 - SAMPLE_RULES.cashoutMarginBp / 10_000)))
    }
  })

  it('strips a pushed leg from the payout and reprices the ticket', () => {
    const pushGame: BoardGame = { ...GAME, id: 4, status: 'final' }
    const bet: PlacedBet = {
      id: 'bet-push', kind: 'parlay', groupId: null, stakeCents: 10_000, toWinCents: 26_000,
      status: 'pending', placedAt: '2026-12-18T12:00:00Z', teaserPoints: 0,
      legs: [
        { gameId: 4, market: 'spread', side: 'home', line: -3.5, price: -108, result: 'push' },
        { gameId: 1, market: 'spread', side: 'home', line: -3.5, price: -110, result: null },
      ],
    }
    const games = new Map<number, BoardGame>([[GAME.id, GAME], [pushGame.id, pushGame]])
    const offer = cashoutOffer(bet, games, SAMPLE_RULES, NOW)
    assert.equal(offer.ok, true)
    if (offer.ok) {
      assert.equal(offer.payoutCents, payoutCents(10_000, parlayDecimal([-110])))
    }
  })

  it('closes cash out when the live value falls under 5 percent of the stake', () => {
    const blowout = (id: number, homeLine: number, homeScore: number, awayScore: number): BoardGame => ({
      ...GAME, id, status: 'live',
      spread: { line: homeLine, away: -110, home: -110 },
      state: { homeScore, awayScore, detail: '5:00 - 4th Quarter', period: 4, clock: '5:00', closed: false },
    })
    const games = new Map<number, BoardGame>([
      [21, blowout(21, -24.5, 35, 10)],
      [22, blowout(22, 17.5, 10, 35)],
    ])
    const bet: PlacedBet = {
      id: 'bet-dead', kind: 'parlay', groupId: null, stakeCents: 10_000, toWinCents: 37_727,
      status: 'pending', placedAt: '2026-12-19T12:00:00Z', teaserPoints: 0,
      legs: [
        { gameId: 21, market: 'spread', side: 'away', line: 3.0, price: 150, result: null },
        { gameId: 22, market: 'spread', side: 'home', line: -3.0, price: -110, result: null },
      ],
    }
    assert.deepEqual(cashoutOffer(bet, games, LIVE_RULES, NOW), { ok: false, reason: 'too_low' })
  })
})

describe('cashout refusal text (the server refusing a confirm the preview offered)', () => {
  it('maps the quote refusals to plain sentences a member can act on', () => {
    // The server's own NO_QUOTE message names a game id and a market; Bry's report
    // ("it said something about odds unknown", Jan 1, 2027) is what that reads as.
    assert.equal(
      cashoutRefusalText('NO_QUOTE', 'no two-sided price for game 401 spread', null),
      'The odds for this bet are not available right now, so it cannot be cashed out.')
    assert.match(cashoutRefusalText('QUOTE_UNAVAILABLE', 'this live price is being refreshed; cash out is suspended until it refreshes', null), /being refreshed/)
    assert.match(cashoutRefusalText('QUOTE_STALE', 'prices are too old to cash out against', null), /too old/)
    assert.match(cashoutRefusalText('GAME_CLOSED', 'game 401 is closed to cash out', null), /closed to cash out/)
    assert.match(cashoutRefusalText('LEG_LOST', 'a leg has already lost', null), /already lost/)
  })

  it('keeps the moved value for VALUE_CHANGED and falls back to the server message, then a generic line', () => {
    assert.equal(
      cashoutRefusalText('VALUE_CHANGED', 'the cash-out value moved', '$123.45'),
      'Cash-out value moved to $123.45. Review and try again.')
    assert.equal(cashoutRefusalText('UNLISTED_CODE', 'a server sentence', null), 'a server sentence')
    assert.equal(cashoutRefusalText(undefined, undefined, null), 'That bet cannot be cashed out right now.')
  })
})

describe('cashout refusal wiring (Bry, Jan 1, 2027)', () => {
  const clientSrc = readFileSync(resolve(__dirname, '../components/contest/contest-client.tsx'), 'utf8')
  const betsSrc = readFileSync(resolve(__dirname, '../components/contest/bets-table.tsx'), 'utf8')

  it('the client turns a refused cash out into refusal text', () => {
    assert.ok(clientSrc.includes('cashoutRefusalText(e.code, e.message'))
  })

  it('a refusal is stored against the bet row and rendered there as an alert', () => {
    assert.ok(betsSrc.includes('setRowError({ key: row.key, text: refused })'))
    assert.ok(betsSrc.includes('role="alert"'))
    // ...and no longer ONLY into the end-of-list notice:
    assert.ok(!betsSrc.includes('if (refused) { setNotice(refused); return }'))
  })
})
