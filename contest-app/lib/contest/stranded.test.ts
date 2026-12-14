import * as assert from 'node:assert/strict'
import { describe, it } from 'node:test'

import { encodeFlowCookie, FLOW_COOKIE_TTL_SECONDS } from './oidc'
import {
  strandedRetryDecision,
  STRANDED_MIN_FLOW_AGE_SECONDS,
} from './stranded'

const NOW = 1_700_000_000

function flowCookie(overrides: { iat?: number; invite?: string; autoRetry?: boolean } = {}): string {
  return encodeFlowCookie({
    state: 'state-abc',
    verifier: 'verifier-xyz',
    invite: overrides.invite ?? '',
    ...(overrides.iat !== undefined ? { iat: overrides.iat } : {}),
    ...(overrides.autoRetry ? { autoRetry: true } : {}),
  })
}

function decide(flowCookieRaw: string, sessionPresent = false) {
  return strandedRetryDecision({ flowCookieRaw, sessionPresent, nowSeconds: NOW })
}

describe('strandedRetryDecision', () => {
  it('restarts the crossing for a stalled flow inside the TTL window (the Dec 14 Google shape)', () => {
    const d = decide(flowCookie({ iat: NOW - 312, invite: 'bakla' }))
    assert.deepEqual(d, { action: 'retry', invite: 'bakla', flowAgeSeconds: 312 })
  })

  it('restarts at exactly the minimum age', () => {
    const d = decide(flowCookie({ iat: NOW - STRANDED_MIN_FLOW_AGE_SECONDS }))
    assert.equal(d.action, 'retry')
  })

  it('leaves a fresh flow alone: the browser may still be mid-round-trip', () => {
    const d = decide(flowCookie({ iat: NOW - (STRANDED_MIN_FLOW_AGE_SECONDS - 1) }))
    assert.deepEqual(d, { action: 'none', reason: 'flow_too_fresh' })
  })

  it('leaves an expired flow alone: the callback would refuse it anyway', () => {
    const d = decide(flowCookie({ iat: NOW - FLOW_COOKIE_TTL_SECONDS - 1 }))
    assert.deepEqual(d, { action: 'none', reason: 'flow_expired' })
  })

  it('never fires for a signed-in browser, however stalled the flow looks', () => {
    const d = decide(flowCookie({ iat: NOW - 600 }), true)
    assert.deepEqual(d, { action: 'none', reason: 'session_present' })
  })

  it('does nothing on a first visit (no flow cookie)', () => {
    assert.deepEqual(decide(''), { action: 'none', reason: 'no_flow_cookie' })
  })

  it('does nothing for a malformed flow cookie', () => {
    assert.deepEqual(decide('not-a-real-cookie'), { action: 'none', reason: 'flow_undecodable' })
    assert.deepEqual(decide('!!!.@@@'), { action: 'none', reason: 'flow_undecodable' })
  })

  it('does nothing for a pre-OPS-206 flow cookie without an issued-at stamp', () => {
    assert.deepEqual(decide(flowCookie({})), { action: 'none', reason: 'flow_no_iat' })
  })

  it('never auto-retries twice: a flow started by an automatic retry is ineligible', () => {
    const d = decide(flowCookie({ iat: NOW - 600, autoRetry: true }))
    assert.deepEqual(d, { action: 'none', reason: 'already_auto_retried' })
  })

  it('carries the invite from the stalled flow, not from anywhere else', () => {
    const d = decide(flowCookie({ iat: NOW - 60, invite: 'bakla' }))
    assert.equal(d.action, 'retry')
    if (d.action === 'retry') assert.equal(d.invite, 'bakla')
  })
})
