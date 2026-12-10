import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { hasSameGameLegs } from './slip'
import type { Pick } from './types'

const p = (gameId: number, market: Pick['market'], side: Pick['side']): Pick => ({
  gameId,
  market,
  side,
  line: market === 'ml' ? null : -3.5,
  price: -110,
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
