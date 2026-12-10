import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { fmtOdds, formatAmericanOdds } from './format'
import { fmtPrice } from './odds'

describe('American odds formatting', () => {
  it('normalizes -100, 0, and 100 to +100', () => {
    assert.equal(formatAmericanOdds(-100), '+100')
    assert.equal(formatAmericanOdds(0), '+100')
    assert.equal(formatAmericanOdds(100), '+100')
  })

  it('formats other positive and negative American prices consistently across helpers', () => {
    assert.equal(formatAmericanOdds(-110), '-110')
    assert.equal(formatAmericanOdds(235), '+235')
    assert.equal(fmtOdds(-100, 'american'), '+100')
    assert.equal(fmtOdds(100, 'american'), '+100')
    assert.equal(fmtOdds(-130, 'american'), '-130')
    assert.equal(fmtPrice(-100), '+100')
    assert.equal(fmtPrice(0), '+100')
    assert.equal(fmtPrice(125), '+125')
    assert.equal(fmtPrice(-290), '-290')
    assert.equal(fmtPrice(null), '--')
  })
})
