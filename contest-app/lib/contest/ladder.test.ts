import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { SAMPLE_RULES } from './fixture'
import { applyAltToggle, ladderRows } from './ladder'
import type { BoardGame, Pick } from './types'

const GAME: BoardGame = {
  id: 101,
  round: 'Bowl Games',
  commence: '2026-12-20T17:00:00Z',
  status: 'scheduled',
  away: { abbr: 'ALA', name: 'Alabama', espnId: null },
  home: { abbr: 'UGA', name: 'Georgia', espnId: null },
  spread: { line: -3.5, home: -110, away: -110 },
  total: { line: 52.5, over: -110, under: -110 },
  ml: { home: -165, away: 140 },
}

describe('alt-line ladder helpers', () => {
  it('builds centered spread ladder rows with isMain flagged and both sides priced', () => {
    const rows = ladderRows(GAME, 'spread', SAMPLE_RULES)
    assert.ok(rows.length >= 5 && rows.length <= 7, `expected 5..7 rows, got ${rows.length}`)
    const mainRows = rows.filter(r => r.isMain)
    assert.equal(mainRows.length, 1)
    assert.equal(mainRows[0].key, 3.5)
    assert.equal(mainRows[0].left?.side, 'away')
    assert.equal(mainRows[0].left?.line, 3.5)
    assert.equal(mainRows[0].left?.price, -110)
    assert.equal(mainRows[0].right?.side, 'home')
    assert.equal(mainRows[0].right?.line, -3.5)
    assert.equal(mainRows[0].right?.price, -110)

    for (let i = 1; i < rows.length; i++) {
      assert.ok(rows[i].key > rows[i - 1].key)
    }
  })

  it('pairs over and under at equal lines for totals', () => {
    const rows = ladderRows(GAME, 'total', SAMPLE_RULES)
    assert.ok(rows.length >= 5 && rows.length <= 7)
    const main = rows.find(r => r.isMain)
    assert.ok(main)
    assert.equal(main.key, 52.5)
    assert.equal(main.left?.side, 'over')
    assert.equal(main.left?.line, 52.5)
    assert.equal(main.right?.side, 'under')
    assert.equal(main.right?.line, 52.5)
  })

  it('returns empty array when altLinesEnabled is false', () => {
    const disabled = { ...SAMPLE_RULES, altLinesEnabled: false }
    assert.deepEqual(ladderRows(GAME, 'spread', disabled), [])
    assert.deepEqual(ladderRows(GAME, 'total', disabled), [])
  })

  it('applies line-aware alt toggle add, same-line remove, different-line replace, and cross-market replace', () => {
    const p1: Pick = { gameId: 101, market: 'spread', side: 'away', line: 3.5, price: -110 }
    const p1Alt: Pick = { gameId: 101, market: 'spread', side: 'away', line: 4.5, price: -130 }
    const pTotal: Pick = { gameId: 101, market: 'total', side: 'over', line: 52.5, price: -110 }
    const pOther: Pick = { gameId: 202, market: 'ml', side: 'home', line: null, price: -150 }

    let picks: Pick[] = applyAltToggle([], p1)
    assert.deepEqual(picks, [p1])

    picks = applyAltToggle(picks, pOther)
    assert.deepEqual(picks, [p1, pOther])

    // different line on same game+market+side replaces in place
    picks = applyAltToggle(picks, p1Alt)
    assert.deepEqual(picks, [p1Alt, pOther])

    // same line removes it
    picks = applyAltToggle(picks, p1Alt)
    assert.deepEqual(picks, [pOther])

    // different market on same game replaces all of that game's picks
    picks = applyAltToggle([p1, pOther], pTotal)
    assert.deepEqual(picks, [pOther, pTotal])
  })
})

describe('board main-cell selection (OPS-166)', () => {
  const src = readFileSync(resolve(__dirname, '../components/contest/board.tsx'), 'utf8')

  it('main cell selected state uses the line-aware sameSelection, never line-blind samePick', () => {
    assert.ok(src.includes('picks.some(p => sameSelection(p, pick))'))
    assert.ok(!src.includes('samePick'))
  })
})
