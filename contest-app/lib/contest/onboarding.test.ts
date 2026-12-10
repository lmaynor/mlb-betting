import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { fundedFigures, onboardingStepStatuses, resolveOnboardingStep } from './onboarding'

describe('onboarding', () => {
  it('resolveOnboardingStep returns 1 for a cold visitor', () => {
    assert.equal(resolveOnboardingStep({ signedIn: false, hasCode: false, joined: false }), 1)
  })

  it('resolveOnboardingStep returns 2 when code is on record without an account', () => {
    assert.equal(resolveOnboardingStep({ signedIn: false, hasCode: true, joined: false }), 2)
  })

  it('resolveOnboardingStep returns 3 for signed-in non-members regardless of code', () => {
    assert.equal(resolveOnboardingStep({ signedIn: true, hasCode: false, joined: false }), 3)
    assert.equal(resolveOnboardingStep({ signedIn: true, hasCode: true, joined: false }), 3)
  })

  it('resolveOnboardingStep returns null for members', () => {
    assert.equal(resolveOnboardingStep({ signedIn: true, hasCode: true, joined: true }), null)
    assert.equal(resolveOnboardingStep({ signedIn: false, hasCode: false, joined: true }), null)
  })

  it('onboardingStepStatuses marks steps below current as done and above as upcoming', () => {
    assert.deepEqual(onboardingStepStatuses(1), ['current', 'upcoming', 'upcoming'])
    assert.deepEqual(onboardingStepStatuses(2), ['done', 'current', 'upcoming'])
    assert.deepEqual(onboardingStepStatuses(3), ['done', 'done', 'current'])
  })

  it('fundedFigures formats starting bankroll and boosts', () => {
    assert.deepEqual(fundedFigures({ startBankrollCents: 500000, profitBoostsPerPlayer: 5 }), {
      bankrollCents: 500000,
      bankrollLabel: '$5,000',
      boosts: 5,
    })
  })
})
