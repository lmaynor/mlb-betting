import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { centsToStakeInput, keypadMax, keypadPress, keypadQuickAdd } from './keypad'

describe('keypad pure reducer and helpers', () => {
  it('builds digits, collapses leading zero, and caps integer length at 6', () => {
    let raw = ''
    raw = keypadPress(raw, '1')
    raw = keypadPress(raw, '2')
    raw = keypadPress(raw, '3')
    assert.equal(raw, '123')

    assert.equal(keypadPress('0', '5'), '5')
    assert.equal(keypadPress('123456', '7'), '123456')
  })

  it('walks backspace to empty and clears on clear', () => {
    let raw = '525'
    raw = keypadPress(raw, 'backspace')
    assert.equal(raw, '52')
    raw = keypadPress(raw, 'backspace')
    assert.equal(raw, '5')
    raw = keypadPress(raw, 'backspace')
    assert.equal(raw, '')
    raw = keypadPress(raw, 'backspace')
    assert.equal(raw, '')

    assert.equal(keypadPress('12345', 'clear'), '')
  })

  it('quick-adds from empty and existing value, and formats Max from balanceCents', () => {
    assert.equal(keypadQuickAdd('', 2500), '25')
    assert.equal(keypadQuickAdd('50', 2500), '75')
    assert.equal(keypadQuickAdd('50', 500), '55')
    assert.equal(keypadMax(5000), '50')
    assert.equal(keypadMax(5050), '50')
    assert.equal(keypadMax(5005), '50')
    assert.equal(keypadMax(5099), '50')
    assert.equal(centsToStakeInput(123499), '1234')
  })
})

describe('fresh entry replaces the pre-filled default stake (OPS-222)', () => {
  it('the reported sequence: a digit press on the untouched $50 pre-fill starts a new amount', () => {
    // Luc, Dec 22, 2026: stake pre-filled "50", one digit interaction produced "504",
    // then +$50 worked numerically to "554". The only path to "504" in the shipped
    // functions is a digit append onto the pre-fill:
    assert.equal(keypadPress('50', '4'), '504')
    assert.equal(keypadQuickAdd('504', 5000), '554')
    // With fresh entry (the pre-fill untouched), the same digit press replaces:
    assert.equal(keypadPress('50', '4', true), '4')
    assert.equal(keypadQuickAdd('4', 5000), '54')
  })

  it('quick-add chips add numerically once the stake is the player\u2019s own', () => {
    assert.equal(keypadQuickAdd('50', 2500), '75')
    assert.equal(keypadQuickAdd('50', 5000), '100')
    assert.equal(keypadQuickAdd('100', 5000), '150')
    assert.equal(keypadQuickAdd('50', 10000), '150')
    assert.equal(keypadQuickAdd('50', 25000), '300')
  })

  it('the first chip tap on the untouched pre-fill starts from the chip, like the first digit (Luc, Jan 1, 2027)', () => {
    // The OPS-222 fix covered digits, backspace and clear, but the chips kept
    // summing the untouched $50 pre-fill in: one +$50 tap showed $100, which is
    // the December complaint ("the +50 button") surviving on the chip path.
    assert.equal(keypadQuickAdd('50', 2500, true), '25')
    assert.equal(keypadQuickAdd('50', 5000, true), '50')
    assert.equal(keypadQuickAdd('50', 10000, true), '100')
    assert.equal(keypadQuickAdd('50', 25000, true), '250')
    // The component consumes freshness on the first tap; later taps add:
    let raw = '50'
    raw = keypadQuickAdd(raw, 5000, true)
    assert.equal(raw, '50')
    raw = keypadQuickAdd(raw, 5000, false)
    assert.equal(raw, '100')
    raw = keypadQuickAdd(raw, 10000, false)
    assert.equal(raw, '200')
  })

  it('fresh backspace rejects the whole pre-fill; fresh clear and digit-0 behave', () => {
    assert.equal(keypadPress('50', 'backspace', true), '')
    assert.equal(keypadPress('50', 'clear', true), '')
    assert.equal(keypadPress('50', '0', true), '0')
    // Once the player has typed their own value, digits append in place again:
    assert.equal(keypadPress('75', '5'), '755')
    assert.equal(keypadPress('75', 'backspace'), '7')
  })
})

describe('fresh-entry wiring (OPS-222)', () => {
  const keypadSrc = readFileSync(resolve(__dirname, '../components/contest/stake-keypad.tsx'), 'utf8')
  const slipSrc = readFileSync(resolve(__dirname, '../components/contest/slip-panel.tsx'), 'utf8')

  it('the keypad component consumes freshEntry and passes it to keypadPress', () => {
    assert.ok(keypadSrc.includes('freshEntry'))
    assert.ok(keypadSrc.includes('keypadPress(raw, k, fresh)'))
  })

  it('the keypad component passes the fresh flag to the quick-add chips too', () => {
    assert.ok(keypadSrc.includes('keypadQuickAdd(raw, c, fresh)'))
  })

  it('the slip passes freshEntry only while the stake is the untouched pre-fill', () => {
    assert.ok(slipSrc.includes('freshEntry={stakeIsPrefill}'))
    assert.ok(slipSrc.includes('!stakeTouched && stakeRaw === defaultStake'))
    assert.ok(slipSrc.includes('keypadPress(stakeRaw, key, stakeIsPrefill)'))
  })
})

describe('stake keypad backspace rendering (OPS-166)', () => {
  const src = readFileSync(resolve(__dirname, '../components/contest/stake-keypad.tsx'), 'utf8')

  it('digit and backspace keys share the KEY_STYLE constant sized at height 42', () => {
    assert.ok(src.includes('KEY_STYLE'))
    assert.ok(src.includes('height: 42'))
    // Backspace takes the shared style verbatim; digits spread it (OPS-170 combine:
    // the '0' key adds gridColumn span 2 from OPS-168 on top of the same constant).
    assert.equal((src.match(/style=\{keyStyle\}/g) ?? []).length, 1)
    assert.ok(src.includes('...keyStyle'))
  })

  it('backspace renders an inline SVG icon, not the U+232B glyph', () => {
    assert.ok(!src.toLowerCase().includes('u232b'))
    assert.ok(src.includes('<svg'))
    assert.ok(src.includes('aria-label="Backspace"'))
  })
})
