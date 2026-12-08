import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { contestSignUpHref, contestWaitlistHref } from '../clerk-config'

describe('contest clerk-config links', () => {
  it('contestSignUpHref points to the gated /signup/contest route on beezy.fyi by default', () => {
    assert.equal(contestSignUpHref(), 'https://beezy.fyi/signup/contest')
  })

  it('contestWaitlistHref still points to /signup on beezy.fyi', () => {
    assert.equal(contestWaitlistHref(), 'https://beezy.fyi/signup')
  })
})
