import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const read = (rel: string) => readFileSync(resolve(__dirname, rel), 'utf8')

/** First `fontSize: N` at or after `marker` in the source, or null. */
const fontNear = (src: string, marker: string, window = 1600): number | null => {
  const i = src.indexOf(marker)
  assert.ok(i >= 0, `marker not found: ${marker}`)
  const m = src.slice(i, i + window).match(/fontSize:\s*(\d+)/)
  return m ? Number(m[1]) : null
}

describe('iOS focus-zoom font floor (phone-test fix 5)', () => {
  it('the stake field renders at 16px so iOS Safari never zooms on focus', () => {
    const src = read('../components/contest/slip-panel.tsx')
    assert.equal(fontNear(src, 'id="contest-stake"'), 16)
  })

  it('the board search input renders at 16px', () => {
    const src = read('../components/contest/board.tsx')
    assert.equal(fontNear(src, 'inputMode="search"', 900), 16)
  })

  it('join, rename, onboarding, and blackjack fields all carry the 16px floor', () => {
    assert.equal(fontNear(read('../components/contest/join-panel.tsx'), 'const FIELD', 300), 16)
    assert.equal(fontNear(read('../components/contest/name-editor.tsx'), 'id="rename-input"', 400), 16)
    assert.equal(fontNear(read('../components/contest/onboarding-modal.tsx'), 'id="onboarding-invite-code"', 700), 16)
    assert.equal(fontNear(read('../components/contest/blackjack-table.tsx'), 'id="bj-wager"', 400), 16)
  })

  it('the layout uses no maximum-scale or user-scalable viewport tricks', () => {
    const layout = read('../app/layout.tsx')
    assert.ok(!layout.includes('maximum-scale'))
    assert.ok(!layout.includes('user-scalable'))
  })
})

describe('keypad-open leg visibility (phone-test fix 6)', () => {
  const slip = read('../components/contest/slip-panel.tsx')

  it('the leg region keeps a 132px floor while the keypad is open', () => {
    assert.ok(slip.includes('minHeight: keypadOpen ? 132 : 0'))
  })

  it('the slip docks the compact keypad so keys yield before legs do', () => {
    const i = slip.indexOf('<CustomStakeKeypad')
    assert.ok(i >= 0)
    assert.ok(slip.slice(i, i + 200).includes('compact'))
  })

  it('getting out is plural: Done key, stake pill toggle, and leg remove controls', () => {
    const keypad = read('../components/contest/stake-keypad.tsx')
    assert.ok(keypad.includes('onClick={onDone}'))
    assert.ok(slip.includes('setKeypadOpen(o => !o)'))
    assert.ok(slip.includes('aria-label={`Remove ${d.who}`}'))
  })
})
