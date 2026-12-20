import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { betCombinedPrice, betTitle, boostedPricePair, legDot, liveStripRows, poolSettledLine, receiptTitle, standingsDelta, ticketCardModel } from './tickets'
import type { BoardGame, PlacedBet, Receipt } from './types'

const mkGame = (id: number, awayAbbr: string, homeAbbr: string, commence = '2026-12-18T19:30:00Z'): BoardGame => ({
  id,
  round: 'Bowl Games',
  commence,
  status: 'scheduled',
  away: { abbr: awayAbbr, name: awayAbbr, espnId: null },
  home: { abbr: homeAbbr, name: homeAbbr, espnId: null },
  spread: { line: -3.5, home: -110, away: -110 },
  total: { line: 52.5, over: -110, under: -110 },
  ml: { home: -150, away: 130 },
})

const GAMES = new Map<number, BoardGame>([
  [1, mkGame(1, 'CIN', 'ALA', '2026-12-18T19:30:00Z')],
  [2, mkGame(2, 'UGA', 'OSU', '2026-12-19T00:00:00Z')],
  [3, mkGame(3, 'TEX', 'ORE')],
  [4, mkGame(4, 'ND', 'MIA')],
  [5, mkGame(5, 'LSU', 'MICH')],
  [6, mkGame(6, 'USC', 'PSU')],
])

describe('tickets view models', () => {
  it('builds 6-leg parlay title and exact combined price from leg prices', () => {
    const bet: PlacedBet = {
      id: 'b6',
      kind: 'parlay',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 237075,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z',
      teaserPoints: 0,
      legs: [1, 2, 3, 4, 5, 6].map(id => ({ gameId: id, market: 'spread', side: 'away', line: 3.5, price: -110, result: null })),
    }
    assert.equal(betTitle(bet), '6-Leg Parlay')
    assert.equal(betCombinedPrice(bet), 4741)
  })

  it('builds straight title and price, and SGPx receipt title', () => {
    const straight: PlacedBet = {
      id: 'b1',
      kind: 'straight',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 4630,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z',
      teaserPoints: 0,
      legs: [{ gameId: 1, market: 'spread', side: 'away', line: 13.5, price: -108, result: null }],
    }
    assert.equal(betTitle(straight), 'Straight')
    assert.equal(betCombinedPrice(straight), -108)

    const sgpx: PlacedBet = {
      id: 'b2',
      kind: 'sgpx',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 21000,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z',
      teaserPoints: 0,
      ticketPrice: 420,
      legs: [
        { gameId: 1, market: 'spread', side: 'away', line: 3.5, price: -110, result: null },
        { gameId: 1, market: 'total', side: 'over', line: 52.5, price: -110, result: null },
      ],
    }
    const receipt: Receipt = {
      kind: 'sgpx',
      bets: [sgpx],
      riskCents: 5000,
      payoutCents: 26000,
      placedAt: '2026-12-10T04:48:00Z',
    }
    assert.equal(receiptTitle(receipt), '2-Leg SGPx \u00b7 +420')
  })

  it('formats pending and won ticketCardModel with ET labels and leg dots', () => {
    const pending: PlacedBet = {
      id: 'p2',
      kind: 'parlay',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 13223,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z', // Dec 9 11:48 PM ET
      teaserPoints: 0,
      legs: [
        { gameId: 1, market: 'spread', side: 'away', line: 13.5, price: -110, result: null },
        { gameId: 2, market: 'total', side: 'over', line: 52.5, price: -110, result: null },
      ],
    }
    const card = ticketCardModel(pending, GAMES, 'american')
    assert.equal(card.statusLabel, 'OPEN')
    assert.equal(card.placedLabel, 'Dec 9 \u00b7 11:48 PM ET')
    assert.equal(card.legs[0].dot, 'open')
    assert.equal(card.legs[0].pick, 'CIN +13.5')
    assert.equal(card.legs[0].meta, 'CIN @ ALA \u00b7 Dec 18, 2:30p')
    assert.equal(card.riskLabel, '$50')
    assert.equal(card.toWinLabel, '$132')
    assert.equal(card.payoutLabel, '$182')

    const won: PlacedBet = {
      ...pending,
      status: 'won',
      payoutCents: 18223,
      legs: pending.legs.map(l => ({ ...l, result: 'win' })),
    }
    const wonCard = ticketCardModel(won, GAMES, 'american')
    assert.equal(wonCard.statusLabel, 'WON')
    assert.equal(wonCard.legs[0].dot, 'won')
  })

  it('formats standingsDelta(0) as muted +$0', () => {
    assert.deepEqual(standingsDelta(0), { text: '+$0', color: '#7d8596' })
    assert.deepEqual(standingsDelta(2550), { text: '+$26', color: '#57f287' })
    assert.deepEqual(standingsDelta(-1525), { text: '-$15', color: '#ef4444' })
  })

  it('never emits decimal cents in ticketCardModel or standingsDelta', () => {
    const centsValues = [0, 1, 49, 50, 99, 13223, 3675, -1525, -5049, 123456]
    for (const c of centsValues) {
      const delta = standingsDelta(c)
      assert.doesNotMatch(delta.text, /\$\d[\d,]*\.\d/)
      if (c >= 0) {
        const bet: PlacedBet = {
          id: `sweep-${c}`,
          kind: 'straight',
          groupId: null,
          stakeCents: c,
          toWinCents: c + 99,
          payoutCents: c * 2 + 99,
          status: 'won',
          placedAt: '2026-12-10T04:48:00Z',
          teaserPoints: 0,
          legs: [{ gameId: 1, market: 'spread', side: 'away', line: 3.5, price: -110, result: 'win' }],
        }
        const model = ticketCardModel(bet, GAMES, 'american')
        assert.doesNotMatch(model.riskLabel, /\$\d[\d,]*\.\d/)
        assert.doesNotMatch(model.toWinLabel, /\$\d[\d,]*\.\d/)
        assert.doesNotMatch(model.payoutLabel, /\$\d[\d,]*\.\d/)
      }
    }
  })

  it('computes boostedPricePair for singles, parlays, unboosted, and +10% math', () => {
    const singleWithTicketPrice: PlacedBet = {
      id: 'bs1',
      kind: 'straight',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 5500,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z',
      teaserPoints: 0,
      ticketPrice: 100,
      boosted: true,
      boostBp: 1000,
      legs: [{ gameId: 1, market: 'ml', side: 'away', line: null, price: 100, result: null }],
    }
    assert.deepEqual(boostedPricePair(singleWithTicketPrice), { original: '+100', boosted: '+110' })

    const parlayBoosted: PlacedBet = {
      id: 'bp1',
      kind: 'parlay',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 14545,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z',
      teaserPoints: 0,
      boosted: true,
      boostBp: 1000,
      legs: [
        { gameId: 1, market: 'spread', side: 'away', line: 3.5, price: -110, result: null },
        { gameId: 2, market: 'total', side: 'over', line: 52.5, price: -110, result: null },
      ],
    }
    assert.deepEqual(boostedPricePair(parlayBoosted), { original: '+264', boosted: '+291' })

    const unboosted: PlacedBet = { ...singleWithTicketPrice, boosted: false, boostBp: 0 }
    assert.equal(boostedPricePair(unboosted), null)
    const absentBoost: PlacedBet = { ...singleWithTicketPrice, boosted: false, boostBp: undefined }
    assert.equal(boostedPricePair(absentBoost), null)
  })

  it('builds liveStripRows only for live games with scores and dedupes by gameId', () => {
    const liveGame: BoardGame = {
      ...mkGame(10, 'UGA', 'ALA'),
      status: 'live',
      state: { detail: '8:42 - 3rd Quarter', awayScore: 21, homeScore: 17 },
    }
    const finalGame: BoardGame = {
      ...mkGame(11, 'TEX', 'ORE'),
      status: 'final',
      state: { detail: 'Final', awayScore: 31, homeScore: 24 },
    }
    const scheduledGame = mkGame(12, 'ND', 'MIA')
    const map = new Map<number, BoardGame>([
      [10, liveGame],
      [11, finalGame],
      [12, scheduledGame],
    ])
    const sgpPlusOther: PlacedBet = {
      id: 'bl1',
      kind: 'sgpx',
      groupId: null,
      stakeCents: 5000,
      toWinCents: 20000,
      status: 'pending',
      placedAt: '2026-12-10T04:48:00Z',
      teaserPoints: 0,
      legs: [
        { gameId: 10, market: 'spread', side: 'away', line: 3.5, price: -110, result: null },
        { gameId: 10, market: 'total', side: 'over', line: 52.5, price: -110, result: null },
        { gameId: 11, market: 'ml', side: 'away', line: null, price: 130, result: 'win' },
        { gameId: 12, market: 'spread', side: 'home', line: -3.5, price: -110, result: null },
      ],
    }
    assert.deepEqual(liveStripRows(sgpPlusOther, map), [
      { gameId: 10, detail: '8:42 - 3rd Quarter', awayAbbr: 'UGA', awayScore: 21, homeAbbr: 'ALA', homeScore: 17 },
    ])

    const settledOnly: PlacedBet = {
      ...sgpPlusOther,
      legs: [
        { gameId: 11, market: 'ml', side: 'away', line: null, price: 130, result: 'win' },
        { gameId: 12, market: 'spread', side: 'home', line: -3.5, price: -110, result: null },
      ],
    }
    assert.deepEqual(liveStripRows(settledOnly, map), [])
  })
})

describe('pool settled column and leg dots', () => {
  it('legDot follows the My Bets rule: graded result first, then live, then open', () => {
    assert.equal(legDot('win', 'final'), 'won')
    assert.equal(legDot('won', 'final'), 'won')
    assert.equal(legDot('loss', 'final'), 'lost')
    assert.equal(legDot('lost', 'final'), 'lost')
    assert.equal(legDot('push', 'final'), 'push')
    assert.equal(legDot('void', 'final'), 'push')
    assert.equal(legDot('win', 'live'), 'won') // a graded result outranks the live state
    assert.equal(legDot(null, 'live'), 'live')
    assert.equal(legDot(null, 'scheduled'), 'open')
    assert.equal(legDot(null, 'final'), 'open')
    assert.equal(legDot(null, undefined), 'open')
  })

  it('poolSettledLine renders the settlement payout and net in My Bets paid-line format', () => {
    assert.deepEqual(poolSettledLine('won', 18_929, 10_000), { text: '$189 (+$89)', amount: '$189', net: '(+$89)', color: '#57f287' })
    assert.deepEqual(poolSettledLine('lost', 0, 10_000), { text: '$0 (-$100)', amount: '$0', net: '(-$100)', color: '#9ca3af' })
    assert.deepEqual(poolSettledLine('push', 10_000, 10_000), { text: '$100 ($0)', amount: '$100', net: '($0)', color: '#57f287' })
    assert.deepEqual(poolSettledLine('void', 10_000, 10_000), { text: '$100 ($0)', amount: '$100', net: '($0)', color: '#57f287' })
    assert.deepEqual(poolSettledLine('cashed_out', 7_500, 10_000), { text: '$75 (-$25)', amount: '$75', net: '(-$25)', color: '#9ca3af' })
    assert.deepEqual(poolSettledLine('cashed_out', 12_500, 10_000), { text: '$125 (+$25)', amount: '$125', net: '(+$25)', color: '#57f287' })
  })

  it('poolSettledLine segments join back into the full paid line, worst case included', () => {
    // The production worst case (fixture row p8): a $2,650 stake paid $3,091.67. fmtMoney renders
    // whole dollars, so the segments are "$3,092" and "(+$442)".
    const line = poolSettledLine('won', 309_167, 265_000)
    assert.deepEqual(line, { text: '$3,092 (+$442)', amount: '$3,092', net: '(+$442)', color: '#57f287' })
    assert.equal(`${line!.amount} ${line!.net}`, line!.text)
  })

  it('poolSettledLine shows nothing for an unsettled bet or hidden money', () => {
    assert.equal(poolSettledLine('pending', null, 10_000), null)
    assert.equal(poolSettledLine('pending', 18_929, 10_000), null)
    assert.equal(poolSettledLine('won', null, 10_000), null)
    assert.equal(poolSettledLine('won', 18_929, null), null)
  })
})

describe('pool table phone-width layout (OPS-163)', () => {
  const css = readFileSync(resolve(__dirname, '../app/contest.css'), 'utf8')

  it('ships the fixed-layout rules and nowrap segments the fit budget assumes', () => {
    assert.ok(css.includes('.pool-table { table-layout: fixed; }'))
    assert.ok(css.includes('.pool-settled-seg { white-space: nowrap; }'))
    assert.ok(css.includes('.pool-col-settled { width: 86px; }'))
    assert.ok(css.includes('.pool-settled-amount { font-size: 11px; }'))
  })

  it('the full settled content fits a 390px viewport with no truncation', () => {
    // The budget documented in app/contest.css (max-width: 640px block): the table is 364px wide
    // after the page padding (12px x2) and the card border (1px x2); cell padding is 6px a side.
    // IBM Plex Mono's advance is exactly 0.6em for every glyph, so mono widths are exact.
    const mono = (chars: number, px: number) => chars * 0.6 * px
    const tableWidth = 390 - 2 * 12 - 2 * 1
    const cols = { player: 58, bet: 54, risk: 60, settled: 86 }
    const selections = tableWidth - cols.player - cols.bet - cols.risk - cols.settled
    const settledContent = cols.settled - 2 * 6
    // Longest status word: "CASHED OUT" at the status size (12px mono).
    assert.ok(mono('CASHED OUT'.length, 12) <= settledContent, 'status word fits the Settled column')
    // Worst-case paid line (fixture row p8: $2,650 stake paid $3,091.67), segment by segment at
    // the mobile amount size (11px mono): the exact-cent shape and the whole-dollar rendering.
    assert.ok(mono('(+$441.67)'.length, 11) <= settledContent, 'worst-case net segment fits')
    assert.ok(mono('$3,091.67'.length, 11) <= settledContent, 'worst-case amount segment fits')
    const rendered = poolSettledLine('won', 309_167, 265_000)!
    assert.ok(mono(rendered.net.length, 11) <= settledContent, 'rendered net segment fits')
    assert.ok(mono(rendered.amount.length, 11) <= settledContent, 'rendered amount segment fits')
    // Risk column: the largest production stake at the mobile cell size (12px mono).
    assert.ok(mono('$2,650'.length, 12) <= cols.risk - 2 * 6, 'largest stake fits the Risk column')
    // Selections column: leg dot (8px) + flex gap (6px) + the longest leg token at 12px mono.
    assert.ok(8 + 6 + mono('(KENN@TLSA)'.length, 12) <= selections - 2 * 6, 'longest leg token fits the Selections column')
  })
})

describe('pool hidden legs copy (OPS-163)', () => {
  const src = readFileSync(resolve(__dirname, '../components/contest/bets-table.tsx'), 'utf8')
  const start = src.indexOf('function PoolLegs')
  const end = src.indexOf('const kickoffLabel', start)
  const poolLegs = src.slice(start, end)

  it('PoolLegs renders one plain HIDDEN line, gated on a hidden leg existing', () => {
    assert.ok(start >= 0 && end > start, 'PoolLegs block located')
    // Exactly one HIDDEN in the whole renderer: the single summary line.
    assert.equal(poolLegs.split('HIDDEN').length - 1, 1)
    // It renders only when at least one leg is hidden, so a fully revealed
    // ticket shows no HIDDEN line at all.
    const gate = poolLegs.indexOf('hiddenCount > 0')
    assert.ok(gate >= 0 && gate < poolLegs.indexOf('HIDDEN'), 'HIDDEN sits inside the hiddenCount gate')
    // It comes after the visible legs, as plain in-flow text (mono div, no
    // chip chrome), so it cannot overflow onto other rows.
    assert.ok(poolLegs.indexOf('legs.map') < poolLegs.indexOf('HIDDEN'), 'HIDDEN renders under the visible legs')
    const hiddenLine = poolLegs.slice(poolLegs.lastIndexOf('<div', poolLegs.indexOf('HIDDEN')), poolLegs.indexOf('HIDDEN'))
    assert.ok(!hiddenLine.includes('border') && !hiddenLine.includes('position'), 'HIDDEN line carries no chip or positioning styles')
  })

  it('the count line and the per-leg lock chips are gone', () => {
    assert.ok(!poolLegs.includes('hidden until kickoff'), 'no "N of M legs hidden until kickoff" count line')
    assert.ok(!poolLegs.includes('of {legs.length}'), 'no leg-count interpolation')
    assert.ok(!poolLegs.includes('Hidden until kickoff'), 'no per-leg chip copy')
    assert.ok(!poolLegs.includes('LockGlyph'), 'no lock glyph in the pool legs renderer')
    assert.ok(!src.includes('LockGlyph'), 'the now-unused LockGlyph import is removed file-wide')
    // Hidden legs themselves render nothing individually.
    assert.ok(poolLegs.includes('l === null ? null'), 'a hidden leg maps to null')
  })
})

describe('My Bets cash out button treatment (OPS-167)', () => {
  const src = readFileSync(resolve(__dirname, '../components/contest/bets-table.tsx'), 'utf8')

  it('the card cash out trigger carries the primary green treatment with dark vs-risk text', () => {
    const i = src.indexOf('setConfirming(r.key)')
    assert.ok(i >= 0)
    const block = src.slice(i, i + 900)
    assert.ok(block.includes('btn-primary'))
    assert.ok(block.includes("color: '#090a0f'"))
    assert.ok(!block.includes("background: '#171a24'"))
  })

  it('the confirm keeps btn-primary and cancel keeps btn-ghost', () => {
    const c = src.indexOf('Confirm Cash Out')
    assert.ok(c >= 0)
    assert.ok(src.slice(Math.max(0, c - 600), c).includes('btn-primary'))
    const x = src.lastIndexOf('setConfirming(null)')
    assert.ok(x >= 0)
    assert.ok(src.slice(x, x + 400).includes('btn-ghost'))
  })
})
