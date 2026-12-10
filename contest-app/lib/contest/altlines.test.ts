import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { SAMPLE_RULES } from './fixture'
import { altRungs } from './margin'
import { americanToDecimal } from './odds'
import { makePick, previewParlay, previewStraight } from './slip'
import type { BoardGame } from './types'

const GAME_A: BoardGame = {
  id: 101,
  round: 'CFP Quarterfinal',
  commence: '2026-12-31T19:00:00Z',
  status: 'scheduled',
  away: { abbr: 'UGA', name: 'Georgia', espnId: null, rank: 3 },
  home: { abbr: 'ND', name: 'Notre Dame', espnId: null, rank: 7 },
  spread: { line: 2.5, away: -110, home: -110 },
  total: { line: 53.5, over: -110, under: -110 },
  ml: { away: -135, home: 115 },
}

const GAME_B: BoardGame = {
  id: 102,
  round: 'Bowl',
  commence: '2027-01-01T17:00:00Z',
  status: 'scheduled',
  away: { abbr: 'TEX', name: 'Texas', espnId: null },
  home: { abbr: 'OSU', name: 'Ohio State', espnId: null },
  spread: { line: -3.5, away: -110, home: -110 },
  total: { line: 49.5, over: -110, under: -110 },
  ml: { away: 145, home: -165 },
}

const RULES = { ...SAMPLE_RULES, altLinesEnabled: true }

describe('altRungs and slip repricing', () => {
  it('returns main rung flagged isMain with board price and 0.5 steps for spread', () => {
    const pick = makePick(GAME_A, 'spread', 'home')!
    const rungs = altRungs(GAME_A, pick, RULES)
    assert.equal(rungs.length, 13)
    const main = rungs.find(r => r.isMain)
    assert.ok(main)
    assert.equal(main.line, 2.5)
    assert.equal(main.price, -110)

    for (let i = 1; i < rungs.length; i++) {
      assert.equal(rungs[i].line - rungs[i - 1].line, 0.5)
      // For a spread, higher line = more points for the bettor = lower decimal payout (monotonically against bettor)
      assert.ok(americanToDecimal(rungs[i].price) <= americanToDecimal(rungs[i - 1].price))
    }
  })

  it('moves total prices monotonically against the bettor as line moves in bettor favor', () => {
    const overPick = makePick(GAME_A, 'total', 'over')!
    const overRungs = altRungs(GAME_A, overPick, RULES)
    assert.equal(overRungs.length, 13)
    assert.equal(overRungs.find(r => r.isMain)?.line, 53.5)
    for (let i = 1; i < overRungs.length; i++) {
      assert.equal(overRungs[i].line - overRungs[i - 1].line, 0.5)
      // Higher total line = harder for Over = higher decimal payout
      assert.ok(americanToDecimal(overRungs[i].price) >= americanToDecimal(overRungs[i - 1].price))
    }

    const underPick = makePick(GAME_A, 'total', 'under')!
    const underRungs = altRungs(GAME_A, underPick, RULES)
    assert.equal(underRungs.length, 13)
    for (let i = 1; i < underRungs.length; i++) {
      // Higher total line = easier for Under = lower decimal payout
      assert.ok(americanToDecimal(underRungs[i].price) <= americanToDecimal(underRungs[i - 1].price))
    }
  })

  it('reprices straight and parlay previews across rungs and restores exact main pick on reset', () => {
    const mainPick = makePick(GAME_A, 'spread', 'home')!
    const otherPick = makePick(GAME_B, 'spread', 'home')!
    const rungs = altRungs(GAME_A, mainPick, RULES)
    const harderRung = rungs[0] // -0.5 (fewer points, higher payout)
    const easierRung = rungs[rungs.length - 1] // +5.5 (more points, lower payout)

    const harderPick = { ...mainPick, line: harderRung.line, price: harderRung.price }
    const easierPick = { ...mainPick, line: easierRung.line, price: easierRung.price }

    const straightHard = previewStraight(harderPick, 5_000)
    const straightEasy = previewStraight(easierPick, 5_000)
    assert.ok(straightHard.payoutCents > straightEasy.payoutCents)

    const parlayHard = previewParlay([harderPick, otherPick], 5_000)!
    const parlayEasy = previewParlay([easierPick, otherPick], 5_000)!
    assert.ok(parlayHard.payoutCents > parlayEasy.payoutCents)

    const mainRung = rungs.find(r => r.isMain)!
    const resetPick = { ...harderPick, line: mainRung.line, price: mainRung.price }
    assert.deepEqual(resetPick, mainPick)
  })
})
