import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { filterGames, gameMatchesQuery, normalize, teamMatches } from './search'
import type { BoardGame, TeamRef } from './types'

function makeGame(id: number, away: Partial<TeamRef>, home: Partial<TeamRef>): BoardGame {
  return {
    id,
    round: 'Bowl Games',
    commence: '2026-12-20T18:00:00Z',
    status: 'scheduled',
    away: { abbr: 'AWY', name: 'Away', espnId: null, ...away },
    home: { abbr: 'HME', name: 'Home', espnId: null, ...home },
    spread: null,
    total: null,
    ml: null,
  }
}

const ND_GAME = makeGame(
  1,
  { abbr: 'ND', name: 'Notre Dame', full: 'Notre Dame Fighting Irish', conference: 'FBS Independents', conferenceShort: 'Independent' },
  { abbr: 'UGA', name: 'Georgia', full: 'Georgia Bulldogs', conference: 'Southeastern Conference', conferenceShort: 'SEC' },
)

const B1G_GAME = makeGame(
  2,
  { abbr: 'OSU', name: 'Ohio State', full: 'Ohio State Buckeyes', conference: 'Big Ten Conference', conferenceShort: 'Big Ten' },
  { abbr: 'MICH', name: 'Michigan', full: 'Michigan Wolverines', conference: 'Big Ten Conference', conferenceShort: 'Big Ten' },
)

const FIXTURES = [ND_GAME, B1G_GAME]

describe('contest board search', () => {
  it('normalizes case, punctuation, and whitespace', () => {
    assert.equal(normalize("  St. John's  Red’s "), 'st johns reds')
  })

  it('matches by team name', () => {
    assert.deepEqual(filterGames(FIXTURES, 'notre dame').map(g => g.id), [1])
  })

  it('matches by abbreviation', () => {
    assert.deepEqual(filterGames(FIXTURES, 'nd').map(g => g.id), [1])
  })

  it('matches by nickname inside full name', () => {
    assert.deepEqual(filterGames(FIXTURES, 'irish').map(g => g.id), [1])
  })

  it('matches by school name', () => {
    assert.deepEqual(filterGames(FIXTURES, 'ohio state').map(g => g.id), [2])
  })

  it('matches by conference short without matching other conferences', () => {
    assert.deepEqual(filterGames(FIXTURES, 'sec').map(g => g.id), [1])
  })

  it('matches by full conference name', () => {
    assert.deepEqual(filterGames(FIXTURES, 'big ten').map(g => g.id), [2])
  })

  it('matches squashed multiword queries', () => {
    assert.deepEqual(filterGames(FIXTURES, 'notredame').map(g => g.id), [1])
  })

  it('returns empty array when nothing matches', () => {
    assert.deepEqual(filterGames(FIXTURES, 'clemson'), [])
  })

  it('returns every game for an empty or whitespace query', () => {
    assert.equal(filterGames(FIXTURES, '').length, 2)
    assert.equal(filterGames(FIXTURES, '   ').length, 2)
  })

  it('does not mutate the input array', () => {
    const copy = [...FIXTURES]
    const result = filterGames(copy, 'sec')
    assert.equal(copy.length, 2)
    assert.equal(result.length, 1)
    assert.notEqual(result, copy)
  })

  it('exports teamMatches and gameMatchesQuery', () => {
    assert.equal(teamMatches(ND_GAME.away, 'nd', 'nd'), true)
    assert.equal(gameMatchesQuery(B1G_GAME, 'georgia'), false)
  })
})
