import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import * as fs from 'node:fs'
import * as path from 'node:path'
import { SAMPLE_RULES } from './fixture'
import { ticketPrice } from './sgp'
import { deriveKind } from './slip'
import type { BetKind, BoardGame, ContestRules, Pick } from './types'

interface FixtureCase {
  name: string
  kind: BetKind
  board: Record<
    string,
    {
      spread?: { line: number; home: number; away: number }
      total?: { line: number; over: number; under: number }
      ml?: { home: number; away: number }
    }
  >
  picks: Pick[]
  expectedAmerican: number
}

const fixtureRules: ContestRules = {
  ...SAMPLE_RULES,
  sgpEnabled: true,
  sgpMarginBp: 700,
  sgpRhoBp: 1700,
  sgpRhoCurve: true,
  cashoutSigma: { spread: 15.0, total: 15.5 },
}

const T = (abbr: string) => ({ abbr, name: abbr, espnId: null })

function toGamesMap(rawBoard: FixtureCase['board']): Map<number, BoardGame> {
  const games = new Map<number, BoardGame>()
  for (const [gidStr, mkts] of Object.entries(rawBoard)) {
    const id = Number(gidStr)
    games.set(id, {
      id,
      round: 'Bowl',
      commence: '2026-12-20T17:00:00Z',
      status: 'scheduled',
      away: T(`A${id}`),
      home: T(`H${id}`),
      spread: mkts.spread ?? null,
      total: mkts.total ?? null,
      ml: mkts.ml ?? null,
    })
  }
  return games
}

describe('shared group_fixtures.json cross-check', () => {
  const raw = fs.readFileSync(path.resolve(__dirname, '../../contest/group_fixtures.json'), 'utf8')
  const { cases } = JSON.parse(raw) as { cases: FixtureCase[] }

  for (const c of cases) {
    it(`matches expectedAmerican and derived kind for ${c.name}`, () => {
      const games = toGamesMap(c.board)
      assert.equal(deriveKind(c.picks), c.kind)
      assert.equal(ticketPrice(c.picks, games, fixtureRules), c.expectedAmerican)
    })
  }
})
