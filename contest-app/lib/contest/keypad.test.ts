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
