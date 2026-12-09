import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { contestSignInHref, contestSignUpHref, contestWaitlistHref } from '../clerk-config'

describe('contest clerk-config links', () => {
  it('contestSignInHref points to local /auth/start?mode=signin and carries invite when provided', () => {
    assert.equal(contestSignInHref(), '/auth/start?mode=signin')
    assert.equal(contestSignInHref('BAKLA'), '/auth/start?mode=signin&invite=BAKLA')
  })

  it('contestSignUpHref points to local /auth/start?mode=signup', () => {
    assert.equal(contestSignUpHref(), '/auth/start?mode=signup')
  })

  it('contestWaitlistHref still points to /signup on beezy.fyi', () => {
    assert.equal(contestWaitlistHref(), 'https://beezy.fyi/signup')
  })
})
