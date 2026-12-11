import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { fmtOdds, formatAmericanOdds } from './format'
import { fmtMoney, fmtPrice } from './odds'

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

describe('fmtMoney whole-dollar display', () => {
  it('rounds half-up on absolute value and formats with commas and signs', () => {
    assert.equal(fmtMoney(5049), '$50')
    assert.equal(fmtMoney(5050), '$51')
    assert.equal(fmtMoney(50), '$1')
    assert.equal(fmtMoney(49), '$0')
    assert.equal(fmtMoney(0), '$0')
    assert.equal(fmtMoney(-5049), '-$50')
    assert.equal(fmtMoney(-5050), '-$51')
    assert.equal(fmtMoney(2550, { sign: true }), '+$26')
    assert.equal(fmtMoney(-1525, { sign: true }), '-$15')
    assert.equal(fmtMoney(500000), '$5,000')
    assert.equal(fmtMoney(123456789), '$1,234,568')
  })
})
