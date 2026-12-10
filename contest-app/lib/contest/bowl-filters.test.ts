import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import {
  applyBoardFilters,
  availableConferences,
  buildEtDays,
  etDayKey,
  isCfpGame,
  isGroup6Game,
  isPower4Game,
} from './bowl-filters'
import type { BoardGame, TeamRef } from './types'

function makeGame(
  id: number,
  round: string,
  commence: string,
  away: Partial<TeamRef>,
  home: Partial<TeamRef>,
): BoardGame {
  return {
    id,
    round,
    commence,
    status: 'scheduled',
    away: { abbr: 'AWY', name: 'Away', espnId: null, ...away },
    home: { abbr: 'HME', name: 'Home', espnId: null, ...home },
    spread: null,
    total: null,
    ml: null,
  }
}

const DEC15_A = makeGame(
  1,
  'IS4S Salute to Veterans Bowl',
  '2026-12-16T01:00:00Z', // 8:00 PM ET on Tue Dec 15
  { abbr: 'TROY', name: 'Troy', full: 'Troy Trojans', conference: 'Sun Belt Conference', conferenceShort: 'Sun Belt' },
  { abbr: 'JMU', name: 'James Madison', full: 'James Madison Dukes', conference: 'Sun Belt Conference', conferenceShort: 'Sun Belt' },
)

const DEC15_B = makeGame(
  2,
  'LA Bowl',
  '2026-12-16T02:30:00Z', // 9:30 PM ET on Tue Dec 15
  { abbr: 'BOISE', name: 'Boise State', full: 'Boise State Broncos', conference: 'Mountain West Conference', conferenceShort: 'Mountain West', rank: 19 },
  { abbr: 'UNLV', name: 'UNLV', full: 'UNLV Rebels', conference: 'Mountain West Conference', conferenceShort: 'Mountain West' },
)

const CFP_ND = makeGame(
  3,
  'CFP First Round',
  '2026-12-19T20:00:00Z', // 3:00 PM ET on Sat Dec 19
  { abbr: 'ND', name: 'Notre Dame', full: 'Notre Dame Fighting Irish', conference: 'FBS Independents', conferenceShort: 'Independent', rank: 7 },
  { abbr: 'UGA', name: 'Georgia', full: 'Georgia Bulldogs', conference: 'Southeastern Conference', conferenceShort: null, rank: 3 },
)

const POP_TARTS = makeGame(
  4,
  'Pop-Tarts Bowl',
  '2026-12-28T20:30:00Z',
  { abbr: 'ISU', name: 'Iowa State', full: 'Iowa State Cyclones', conference: 'Big 12 Conference', conferenceShort: 'Big 12' },
  { abbr: 'MIA', name: 'Miami', full: 'Miami Hurricanes', conference: 'Atlantic Coast Conference', conferenceShort: 'ACC' },
)

const FIXTURES = [DEC15_A, DEC15_B, CFP_ND, POP_TARTS]

describe('bowl filters', () => {
  it('deduplicates ET game days across multiple rounds on the same ET date', () => {
    assert.equal(etDayKey(DEC15_A.commence), '2026-12-15')
    assert.equal(etDayKey(DEC15_B.commence), '2026-12-15')
    const days = buildEtDays(FIXTURES)
    assert.deepEqual(
      days.map(d => d.label),
      ['Tue Dec 15', 'Sat Dec 19', 'Mon Dec 28'],
    )
  })

  it('classifies and filters CFP, Power 4, Group of 6, and single conferences', () => {
    assert.equal(isCfpGame(CFP_ND), true)
    assert.equal(isCfpGame(POP_TARTS), false)
    assert.equal(isPower4Game(CFP_ND), true)
    assert.equal(isPower4Game(POP_TARTS), true)
    assert.equal(isGroup6Game(DEC15_A), true)
    assert.equal(isGroup6Game(POP_TARTS), false)

    assert.deepEqual(applyBoardFilters(FIXTURES, { tier: 'cfp' }).map(g => g.id), [3])
    assert.deepEqual(applyBoardFilters(FIXTURES, { tier: 'power4' }).map(g => g.id), [3, 4])
    assert.deepEqual(applyBoardFilters(FIXTURES, { tier: 'group6' }).map(g => g.id), [1, 2])
    assert.deepEqual(applyBoardFilters(FIXTURES, { conference: 'SEC' }).map(g => g.id), [3])
    assert.deepEqual(applyBoardFilters(FIXTURES, { conference: 'Mountain West' }).map(g => g.id), [2])

    assert.deepEqual(availableConferences(FIXTURES), ['SEC', 'Big 12', 'ACC', 'Mountain West', 'Sun Belt'])
  })

  it('matches search across team abbr, bowl name, and conference', () => {
    assert.deepEqual(applyBoardFilters(FIXTURES, { query: 'BOISE' }).map(g => g.id), [2])
    assert.deepEqual(applyBoardFilters(FIXTURES, { query: 'Pop-Tarts' }).map(g => g.id), [4])
    assert.deepEqual(applyBoardFilters(FIXTURES, { query: 'Sun Belt' }).map(g => g.id), [1])
    assert.deepEqual(applyBoardFilters(FIXTURES, { query: 'Group of 6' }).map(g => g.id), [1, 2])
  })
})
