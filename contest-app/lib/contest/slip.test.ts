import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { SAMPLE_RULES } from './fixture'
import { ticketPrice } from './sgp'
import { applyPickToggle, boostEligible, boostPills, deriveKind, deriveSlipKind, effectiveKind, gameClosed, hasSameGameLegs, previewParlay, previewSgp, sameSelection, slipIssue, slipPillSummary, type SlipState } from './slip'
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

describe('deriveKind and effectiveKind (OPS-161)', () => {
  it('derives straight, sgp, parlay, and sgpx from pick shape', () => {
    assert.equal(deriveKind([p(101, 'spread', 'home')]), 'straight')
    assert.equal(deriveKind([p(101, 'spread', 'home'), p(101, 'total', 'over')]), 'sgp')
    assert.equal(deriveKind([p(101, 'ml', 'home'), p(101, 'total', 'over')]), 'sgp')
    assert.equal(deriveKind([p(101, 'spread', 'home'), p(101, 'ml', 'home')]), 'parlay')
    assert.equal(deriveKind([p(101, 'spread', 'home'), p(101, 'ml', 'home'), p(101, 'total', 'over')]), 'parlay')
    assert.equal(deriveKind([p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]), 'parlay')

    // 2+1
    assert.equal(deriveKind([p(101, 'spread', 'home'), p(101, 'total', 'over'), p(102, 'ml', 'away')]), 'sgpx')
    // 2+2
    assert.equal(deriveKind([
      p(101, 'spread', 'home'), p(101, 'total', 'over'),
      p(102, 'spread', 'away'), p(102, 'total', 'under'),
    ]), 'sgpx')
    // 3+1
    assert.equal(deriveKind([
      p(101, 'spread', 'home'), p(101, 'ml', 'home'), p(101, 'total', 'over'),
      p(102, 'ml', 'away'),
    ]), 'sgpx')
    // 3+2+1
    assert.equal(deriveKind([
      p(101, 'spread', 'home'), p(101, 'ml', 'home'), p(101, 'total', 'over'),
      p(102, 'spread', 'away'), p(102, 'total', 'under'),
      p(103, 'ml', 'home'),
    ]), 'sgpx')
  })

  it('computes effectiveKind without mutating non-parlay states', () => {
    const sgpxPicks = [p(101, 'spread', 'home'), p(101, 'total', 'over'), p(102, 'ml', 'away')]
    const parlayPicks = [p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]
    const sgpPicks = [p(101, 'spread', 'home'), p(101, 'total', 'over')]

    assert.equal(effectiveKind(mkSlip('parlay', sgpxPicks)), 'sgpx')
    assert.equal(effectiveKind(mkSlip('parlay', parlayPicks)), 'parlay')
    assert.equal(effectiveKind(mkSlip('sgp', sgpPicks)), 'sgp')
    assert.equal(effectiveKind(mkSlip('round_robin', sgpxPicks)), 'round_robin')
  })
})

describe('applyPickToggle (OPS-166)', () => {
  const A1 = p(101, 'spread', 'home')
  const A2 = p(101, 'total', 'over')
  const A3 = p(101, 'ml', 'home')
  const B1 = p(102, 'ml', 'away')
  const B2 = p(102, 'total', 'under')

  it('pair first, then outside leg: picks persist and derive SGPx', () => {
    let picks = applyPickToggle([], A1, 'straight', true)
    assert.deepEqual(picks, [A1])
    picks = applyPickToggle(picks, A2, 'straight', true)
    assert.deepEqual(picks, [A1, A2])
    picks = applyPickToggle(picks, B1, 'sgp', true)
    assert.deepEqual(picks, [A1, A2, B1])
    assert.equal(deriveKind(picks), 'sgpx')
    assert.equal(effectiveKind(mkSlip('parlay', picks)), 'sgpx')
  })

  it('outside leg first, then the pair: picks persist and derive SGPx', () => {
    let picks = applyPickToggle([], B1, 'straight', true)
    picks = applyPickToggle(picks, A1, 'straight', true)
    assert.deepEqual(picks, [B1, A1])
    picks = applyPickToggle(picks, A2, 'parlay', true)
    assert.deepEqual(picks, [B1, A1, A2])
    assert.equal(effectiveKind(mkSlip('parlay', picks)), 'sgpx')
  })

  it('2+2: all four picks persist', () => {
    let picks = applyPickToggle([A1, A2], B1, 'sgp', true)
    picks = applyPickToggle(picks, B2, 'parlay', true)
    assert.deepEqual(picks, [A1, A2, B1, B2])
    assert.equal(deriveKind(picks), 'sgpx')
  })

  it('third same-game leg added after the outside leg appends', () => {
    const picks = applyPickToggle([A1, A2, B1], A3, 'parlay', true)
    assert.deepEqual(picks, [A1, A2, B1, A3])
  })

  it('removing the outside leg from an SGPx falls back to the SGP pair', () => {
    const picks = applyPickToggle([A1, A2, B1], B1, 'parlay', true)
    assert.deepEqual(picks, [A1, A2])
    assert.equal(deriveKind(picks), 'sgp')
  })

  it('guards: toggle-off, SGP pair swap, teaser replace, same-market replace', () => {
    assert.deepEqual(applyPickToggle([A1], A1, 'straight', true), [])
    assert.deepEqual(applyPickToggle([A1, A2], A3, 'sgp', true), [A2, A3])
    assert.deepEqual(applyPickToggle([A1, B1], A2, 'teaser', true), [B1, A2])
    const awaySpread = p(101, 'spread', 'away')
    assert.deepEqual(applyPickToggle([A1, B1], awaySpread, 'parlay', true), [B1, awaySpread])
  })
})

describe('sameSelection (OPS-166)', () => {
  it('an alt pick does not select the main line, and the main pick selects no alt rung', () => {
    const main = p(101, 'spread', 'home')
    const alt = { ...main, line: -9.5 }
    assert.equal(sameSelection(alt, main), false)
    assert.equal(sameSelection(main, alt), false)
    assert.equal(sameSelection(main, { ...main }), true)
    assert.equal(sameSelection(alt, { ...alt }), true)
  })

  it('moneyline picks (null lines) still match each other', () => {
    const ml = p(101, 'ml', 'home')
    assert.equal(sameSelection(ml, { ...ml }), true)
    assert.equal(sameSelection(ml, p(101, 'ml', 'away')), false)
  })
})

describe('boostEligible and boostPills (OPS-164)', () => {
  it('allows boosts on the straight/parlay family only', () => {
    assert.equal(boostEligible('straight'), true)
    assert.equal(boostEligible('parlay'), true)
    assert.equal(boostEligible('sgp'), true)
    assert.equal(boostEligible('sgpx'), true)
    assert.equal(boostEligible('teaser'), false)
    assert.equal(boostEligible('round_robin'), false)
  })

  it('computes lit/dim boost balance pills with clamping', () => {
    assert.deepEqual(boostPills(3, 5), [true, true, true, false, false])
    assert.deepEqual(boostPills(5, 5), [true, true, true, true, true])
    assert.deepEqual(boostPills(0, 5), [false, false, false, false, false])
    assert.deepEqual(boostPills(7, 5), [true, true, true, true, true])
    assert.deepEqual(boostPills(-1, 5), [false, false, false, false, false])
    assert.deepEqual(boostPills(2, 0), [])
  })
})

describe('slipPillSummary', () => {
  const games = new Map([101, 102, 103].map(id => [id, mkGame(id)]))

  it('returns null when picks are empty', () => {
    assert.equal(slipPillSummary(mkSlip('straight', []), 5000, games, SAMPLE_RULES), null)
  })

  it('summarizes a straight pick with its price and preview', () => {
    const pill = slipPillSummary(mkSlip('straight', [p(101, 'spread', 'home')]), 5000, games, SAMPLE_RULES)
    assert.deepEqual(pill, {
      count: 1,
      label: 'Straight',
      oddsLabel: '-110',
      riskCents: 5000,
      payoutCents: 9545,
    })
  })

  it('summarizes a 3-leg SGPx shape and a 2-game parlay', () => {
    const sgpx = slipPillSummary(
      mkSlip('parlay', [p(101, 'spread', 'home'), p(101, 'total', 'over'), p(102, 'ml', 'away')]),
      5000,
      games,
      SAMPLE_RULES,
    )
    assert.equal(sgpx?.count, 3)
    assert.equal(sgpx?.label, '3-Leg SGPx')

    const parlay = slipPillSummary(
      mkSlip('parlay', [p(101, 'spread', 'home'), p(102, 'total', 'over')]),
      5000,
      games,
      SAMPLE_RULES,
    )
    assert.equal(parlay?.count, 2)
    assert.equal(parlay?.label, '2-Leg Parlay')
    assert.equal(parlay?.oddsLabel, '+264')
  })
})

describe('slipIssue whole-dollar messages', () => {
  const games = new Map([101, 102, 103].map(id => [id, mkGame(id)]))
  const cappedRules = { ...SAMPLE_RULES, maxStakeBp: 2_500 }

  it('never emits decimal cents in validation messages', () => {
    const cases: Array<[SlipState, number, number, typeof SAMPLE_RULES]> = [
      // min-stake straight
      [mkSlip('straight', [p(101, 'spread', 'home')]), 100, 100_000, SAMPLE_RULES],
      // max-cap straight with fractional bankroll percentage
      [mkSlip('straight', [p(101, 'spread', 'home')]), 40_000, 123_456, cappedRules],
      // round-robin min-stake
      [mkSlip('round_robin', [p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]), 100, 100_000, SAMPLE_RULES],
      // round-robin total min risk
      [mkSlip('round_robin', [p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]), 500, 100_000, SAMPLE_RULES],
      // round-robin over-bankroll
      [mkSlip('round_robin', [p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]), 50_000, 123_456, SAMPLE_RULES],
      // round-robin over max-cap
      [mkSlip('round_robin', [p(101, 'spread', 'home'), p(102, 'total', 'over'), p(103, 'ml', 'away')]), 15_000, 123_456, cappedRules],
    ]
    for (const [slip, stake, balance, rules] of cases) {
      const msg = slipIssue(slip, stake, balance, rules, games)
      assert.ok(msg, 'expected a validation message')
      assert.doesNotMatch(msg, /\$\d[\d,]*\.\d/)
    }
  })
})

describe('gameClosed market close rule (owner rule 2026-12-12, as amended)', () => {
  const KICK = Date.parse('2026-12-20T17:00:00Z')
  const liveRules = { ...SAMPLE_RULES, liveEnabled: true }

  it('keeps a scheduled game open inside the old 15-minute buffer, right up to kickoff', () => {
    assert.equal(gameClosed(mkGame(1), KICK - 14 * 60_000, SAMPLE_RULES).closed, false)
    assert.equal(gameClosed(mkGame(1), KICK - 60_000, SAMPLE_RULES).closed, false)
    assert.equal(gameClosed(mkGame(1), KICK - 1_000, SAMPLE_RULES).closed, false)
  })

  it('keeps a scheduled game open after its listed kickoff while ESPN still reports it scheduled', () => {
    // state keys the close, not the clock: a listed kickoff that has passed with no live state is pregame
    assert.deepEqual(gameClosed(mkGame(1), KICK, SAMPLE_RULES), { closed: false, reason: '' })
    assert.deepEqual(gameClosed(mkGame(1), KICK + 17 * 60_000, SAMPLE_RULES), { closed: false, reason: '' })
  })

  it('opens a live game while the 4th-quarter 2:00 mark is not reached', () => {
    const g: BoardGame = { ...mkGame(1), status: 'live', state: { homeScore: 7, awayScore: 3, detail: '5:00 - 1st Quarter', closed: false } }
    assert.deepEqual(gameClosed(g, KICK + 10 * 60_000, liveRules), { closed: false, reason: '' })
  })

  it('closes a live game at the 2:00 mark (state.closed) and keeps it closed', () => {
    const g: BoardGame = { ...mkGame(1), status: 'live', state: { homeScore: 7, awayScore: 3, detail: '1:30 - 4th Quarter', closed: true } }
    assert.deepEqual(gameClosed(g, KICK + 200 * 60_000, liveRules), { closed: true, reason: 'Closed late' })
  })

  it('keeps a live game closed when live betting is off, and a final game closed as Final', () => {
    const g: BoardGame = { ...mkGame(1), status: 'live', state: { homeScore: 7, awayScore: 3, detail: '5:00 - 1st Quarter', closed: false } }
    assert.deepEqual(gameClosed(g, KICK + 10 * 60_000, SAMPLE_RULES), { closed: true, reason: 'In play' })
    assert.deepEqual(gameClosed({ ...mkGame(1), status: 'final' }, KICK + 300 * 60_000, liveRules), { closed: true, reason: 'Final' })
  })
})

describe('slip mode derivation (OPS-227: parlay is the 2+ default)', () => {
  // The reported slip, Dec 26, 2026: a live MINN @ UCF game, away spread +7.5 (-113) and the under 26.5 (-105).
  const liveGame: BoardGame = {
    ...mkGame(7),
    status: 'live',
    spread: { line: -7.5, away: -113, home: -103 },
    total: { line: 26.5, over: -115, under: -105 },
    state: { homeScore: 10, awayScore: 7, detail: '5:00 - 3rd Quarter', closed: false },
  }
  const minnSpread: Pick = { gameId: 7, market: 'spread', side: 'away', line: 7.5, price: -113 }
  const ucfUnder: Pick = { gameId: 7, market: 'total', side: 'under', line: 26.5, price: -105 }
  const fresh = (picks: Pick[]): SlipState => ({ kind: 'straight', chosen: false, picks, teaserPoints: 6, robinSizes: [2], boost: false })

  it('defaults a single pick to straight', () => {
    assert.deepEqual(deriveSlipKind([minnSpread], fresh([minnSpread]), SAMPLE_RULES), { kind: 'straight', chosen: false })
  })

  it('defaults two cross-game picks to parlay', () => {
    const two = [p(101, 'spread', 'home'), p(102, 'total', 'over')]
    assert.deepEqual(deriveSlipKind(two, fresh(two), SAMPLE_RULES), { kind: 'parlay', chosen: false })
  })

  it('defaults a same-game pair to parlay, not sgp (the reported slip)', () => {
    const two = [minnSpread, ucfUnder]
    assert.deepEqual(deriveSlipKind(two, fresh(two), SAMPLE_RULES), { kind: 'parlay', chosen: false })
  })

  it('the parlay default is placeable on the live game', () => {
    const byId = new Map([[liveGame.id, liveGame]])
    const two = [minnSpread, ucfUnder]
    assert.equal(slipIssue({ ...fresh(two), kind: 'parlay' }, 5000, 500_000, SAMPLE_RULES, byId), null)
  })

  it('the parlay default prices the same-game pair exactly as the SGP path did', () => {
    const byId = new Map([[liveGame.id, liveGame]])
    const two = [minnSpread, ucfUnder]
    assert.deepEqual(previewParlay(two, 5000, 0, byId, SAMPLE_RULES), previewSgp(two, liveGame, 5000, SAMPLE_RULES, 0))
  })

  it('keeps a manually chosen parlay when a third pick lands', () => {
    const three = [minnSpread, ucfUnder, p(102, 'ml', 'away')]
    const s: SlipState = { ...fresh(three), kind: 'parlay', chosen: true }
    assert.deepEqual(deriveSlipKind(three, s, SAMPLE_RULES), { kind: 'parlay', chosen: true })
  })

  it('keeps a manually chosen SGP while the picks still form a valid pair', () => {
    const swapped: Pick = { gameId: 7, market: 'spread', side: 'home', line: -7.5, price: -103 }
    const two = [swapped, ucfUnder]
    const s: SlipState = { ...fresh(two), kind: 'sgp', chosen: true }
    assert.deepEqual(deriveSlipKind(two, s, SAMPLE_RULES), { kind: 'sgp', chosen: true })
  })

  it('still falls a chosen teaser back to parlay when a moneyline pick lands', () => {
    const two = [p(101, 'spread', 'home'), p(102, 'ml', 'away')]
    const s: SlipState = { ...fresh(two), kind: 'teaser', chosen: true }
    assert.deepEqual(deriveSlipKind(two, s, SAMPLE_RULES), { kind: 'parlay', chosen: true })
  })
})

describe('slip SGP in play (OPS-229: a chosen SGP is placeable live)', () => {
  // Luc's slip from Dec 26, 2026, this time taken as the SGP it was priced as: a live MINN @ UCF game,
  // away spread +7.5 (-113) and the under 26.5 (-105). OPS-227 made parlay the default for this pair;
  // OPS-229 makes the SGP itself placeable in play when the player chooses it.
  const liveGame: BoardGame = {
    ...mkGame(7),
    status: 'live',
    spread: { line: -7.5, away: -113, home: -103 },
    total: { line: 26.5, over: -115, under: -105 },
    state: { homeScore: 10, awayScore: 7, detail: '5:00 - 3rd Quarter', closed: false },
  }
  const minnSpread: Pick = { gameId: 7, market: 'spread', side: 'away', line: 7.5, price: -113 }
  const ucfUnder: Pick = { gameId: 7, market: 'total', side: 'under', line: 26.5, price: -105 }
  const byId = new Map([[liveGame.id, liveGame]])
  const mk = (kind: SlipState['kind'], picks: Pick[], chosen = true): SlipState => ({ kind, chosen, picks, teaserPoints: 6, robinSizes: [2], boost: false })

  it('places the live pair as a chosen SGP, priced off the correlated ticket pricer', () => {
    const s = mk('sgp', [minnSpread, ucfUnder])
    assert.equal(slipIssue(s, 5000, 500_000, SAMPLE_RULES, byId), null)
    const pv = previewSgp(s.picks, liveGame, 5000, SAMPLE_RULES)
    assert.ok(pv != null && pv.payoutCents > pv.riskCents)
  })

  it('keeps parlay, not SGP, as the default for the same live pair (OPS-227 stands)', () => {
    const s = mk('straight', [minnSpread, ucfUnder], false)
    assert.deepEqual(deriveSlipKind(s.picks, s, SAMPLE_RULES), { kind: 'parlay', chosen: false })
  })

  it('still refuses a live teaser, with the corrected copy', () => {
    const s = mk('teaser', [minnSpread, p(102, 'spread', 'home')])
    assert.equal(slipIssue(s, 5000, 500_000, SAMPLE_RULES, byId), 'Teasers are not offered in play')
  })

  it('leaves a live straight and a live cross-game parlay untouched', () => {
    assert.equal(slipIssue(mk('straight', [minnSpread]), 5000, 500_000, SAMPLE_RULES, byId), null)
    const games = new Map([[liveGame.id, liveGame], [102, mkGame(102)]])
    assert.equal(slipIssue(mk('parlay', [minnSpread, p(102, 'ml', 'away')]), 5000, 500_000, SAMPLE_RULES, games), null)
  })

  it('places a 3-leg same-game live ticket through the grouped parlay path at its ticket price', () => {
    const mlAway: Pick = { gameId: 7, market: 'ml', side: 'away', line: null, price: 300 }
    const three = [minnSpread, mlAway, ucfUnder]
    assert.ok(ticketPrice(three, byId, SAMPLE_RULES) != null)
    assert.equal(slipIssue(mk('parlay', three), 5000, 500_000, SAMPLE_RULES, byId), null)
  })

  it('leaves pregame SGP exactly as it was', () => {
    const g = mkGame(101)
    const pair: Pick[] = [p(101, 'spread', 'home'), p(101, 'total', 'over')]
    assert.equal(slipIssue(mk('sgp', pair), 5000, 500_000, SAMPLE_RULES, new Map([[101, g]])), null)
  })
})
