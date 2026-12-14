import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { runCallback, type CallbackDeps, type CallbackInput } from './callback'
import { encodeFlowCookie } from './oidc'

const NOW_S = 1_800_000_000
const NOW_MS = NOW_S * 1000

function makeDeps(overrides: Partial<CallbackDeps> = {}) {
  const logs: Record<string, unknown>[] = []
  const deps: CallbackDeps = {
    exchangeCode: async () => ({ idToken: 'id_token_value', failure: null }),
    verifyIdToken: async () => ({ userId: 'user_1', suggestedName: 'Pat', emailVerified: true }),
    lookupRoles: async () => ({ ok: true, roles: {} }),
    mintBridgeCode: async () => ({ status: 200, code: 'bridge_code_value' }),
    exchangeBridgeCode: async () => ({ status: 200, token: 'session_token_value' }),
    oauthClientId: () => 'client_123',
    mainOrigin: 'https://beezy.fyi',
    nowMs: () => NOW_MS,
    newNonce: () => 'nonce_abc',
    log: event => {
      logs.push(event)
    },
    ...overrides,
  }
  return { deps, logs }
}

function input(overrides: Partial<CallbackInput> = {}): CallbackInput {
  return {
    code: '',
    stateParam: '',
    hasError: false,
    handoff: '',
    flowCookieRaw: '',
    bridgeNonce: '',
    bridgeInvite: '',
    origin: 'https://contest.beezy.fyi',
    ...overrides,
  }
}

const freshFlow = (invite = 'BAKLA') =>
  encodeFlowCookie({ state: 'state_1', verifier: 'ver_1', invite, iat: NOW_S - 60 })

describe('OIDC primary flow', () => {
  it('completes a state-matched return and lands on the board', async () => {
    const { deps, logs } = makeDeps()
    const out = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow('') }),
      deps,
    )
    assert.equal(out.kind, 'session')
    if (out.kind === 'session') {
      assert.equal(out.path, 'oidc')
      assert.equal(out.token, 'session_token_value')
      assert.equal(out.dest, '/')
    }
    assert.ok(logs.some(l => l.outcome === 'session' && l.path === 'oidc'))
  })

  it('completes and lands at Join step 3 when an invite rides the flow', async () => {
    const { deps } = makeDeps()
    const out = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow('BAKLA') }),
      deps,
    )
    assert.equal(out.kind, 'session')
    if (out.kind === 'session') assert.equal(out.dest, '/?code=BAKLA&step=3')
  })

  it('still completes when the roles lookup fails (the player signs in with no roles)', async () => {
    const { deps } = makeDeps({ lookupRoles: async () => ({ ok: false, roles: {} }) })
    const out = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow() }),
      deps,
    )
    assert.equal(out.kind, 'session')
  })
})

describe('recovery crossing (OPS-206)', () => {
  it('(a) an expired flow cookie with a live Clerk session completes via recovery and lands joined', async () => {
    const { deps, logs } = makeDeps()
    const expired = encodeFlowCookie({ state: 'state_1', verifier: 'ver_1', invite: 'BAKLA', iat: NOW_S - 7200 })
    const first = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: expired }),
      deps,
    )
    assert.equal(first.kind, 'recovery')
    if (first.kind !== 'recovery') return
    assert.equal(first.reason, 'flow_cookie_expired')
    assert.equal(first.invite, 'BAKLA')
    const url = new URL(first.url)
    assert.equal(url.origin, 'https://beezy.fyi')
    assert.equal(url.pathname, '/auth/entry')
    assert.equal(url.searchParams.get('intent'), 'contest')
    assert.equal(url.searchParams.get('state'), 'nonce_abc')
    assert.equal(url.searchParams.get('invite'), 'BAKLA')
    assert.ok(logs.some(l => l.outcome === 'recovery' && l.reason === 'flow_cookie_expired'))

    // beezy.fyi mints against the live Clerk session and returns the browser with ?handoff= plus the cookies the
    // recovery response set.
    const second = await runCallback(
      input({ handoff: 'bridge_code_value', bridgeNonce: first.nonce, bridgeInvite: 'BAKLA' }),
      deps,
    )
    assert.equal(second.kind, 'session')
    if (second.kind === 'session') {
      assert.equal(second.path, 'handoff')
      assert.equal(second.token, 'session_token_value')
      assert.equal(second.dest, '/?code=BAKLA&step=3')
    }
  })

  it('(b) a callback with no session evidence lands on the retry banner', async () => {
    const { deps, logs } = makeDeps()
    const out = await runCallback(input(), deps)
    assert.equal(out.kind, 'retry')
    if (out.kind === 'retry') {
      assert.equal(out.reason, 'code_missing')
      assert.equal(out.dest, '/?auth_error=retry')
    }
    assert.ok(logs.some(l => l.outcome === 'retry' && l.reason === 'code_missing'))
  })

  it('(b) a second failure with the recovery marker already set does not loop into another recovery', async () => {
    const { deps } = makeDeps()
    const out = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: '', bridgeNonce: 'nonce_abc' }),
      deps,
    )
    assert.equal(out.kind, 'retry')
    if (out.kind === 'retry') assert.equal(out.reason, 'flow_cookie_missing')
  })

  it('(c) the invite survives recovery from the flow cookie into the final landing', async () => {
    const { deps } = makeDeps()
    const first = await runCallback(
      input({ code: 'auth_code', stateParam: 'WRONG_STATE', flowCookieRaw: freshFlow('BAKLA') }),
      deps,
    )
    assert.equal(first.kind, 'recovery')
    if (first.kind !== 'recovery') return
    assert.equal(first.reason, 'state_mismatch')
    assert.equal(first.invite, 'BAKLA')
    assert.equal(new URL(first.url).searchParams.get('invite'), 'BAKLA')

    const second = await runCallback(
      input({ handoff: 'bridge_code_value', bridgeNonce: first.nonce, bridgeInvite: first.invite }),
      deps,
    )
    assert.equal(second.kind, 'session')
    if (second.kind === 'session') assert.equal(second.dest, '/?code=BAKLA&step=3')
  })

  it('(c) the invite is recovered from the invite cookie when the flow cookie itself was dropped', async () => {
    const { deps } = makeDeps()
    const out = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: '', bridgeInvite: 'BAKLA' }),
      deps,
    )
    assert.equal(out.kind, 'recovery')
    if (out.kind === 'recovery') {
      assert.equal(out.reason, 'flow_cookie_missing')
      assert.equal(out.invite, 'BAKLA')
      assert.equal(new URL(out.url).searchParams.get('invite'), 'BAKLA')
    }
  })

  it('a handoff return without its nonce cookie lands on the retry banner', async () => {
    const { deps, logs } = makeDeps()
    const out = await runCallback(input({ handoff: 'bridge_code_value', bridgeInvite: 'BAKLA' }), deps)
    assert.equal(out.kind, 'retry')
    if (out.kind === 'retry') {
      assert.equal(out.reason, 'handoff_nonce_missing')
      assert.equal(out.dest, '/?auth_error=retry&code=BAKLA')
    }
    assert.ok(logs.some(l => l.reason === 'handoff_nonce_missing'))
  })

  it('a handoff return whose exchange fails lands on the retry banner', async () => {
    const { deps, logs } = makeDeps({ exchangeBridgeCode: async () => ({ status: 401, token: null }) })
    const out = await runCallback(
      input({ handoff: 'bridge_code_value', bridgeNonce: 'nonce_abc', bridgeInvite: 'BAKLA' }),
      deps,
    )
    assert.equal(out.kind, 'retry')
    if (out.kind === 'retry') assert.equal(out.reason, 'handoff_exchange_failed')
    assert.ok(logs.some(l => l.reason === 'handoff_exchange_failed' && l.bridge_exchange_status === 401))
  })
})

describe('failure telemetry (OPS-206)', () => {
  const scenarios: {
    name: string
    reason: string
    input: Partial<CallbackInput>
    deps?: Partial<CallbackDeps>
  }[] = [
    { name: 'provider error', reason: 'provider_error', input: { hasError: true } },
    {
      name: 'code missing on a Clerk return',
      reason: 'code_missing',
      input: { stateParam: 'state_1', flowCookieRaw: freshFlow() },
    },
    {
      name: 'flow cookie missing',
      reason: 'flow_cookie_missing',
      input: { code: 'auth_code', stateParam: 'state_1', flowCookieRaw: '' },
    },
    {
      name: 'flow cookie expired',
      reason: 'flow_cookie_expired',
      input: {
        code: 'auth_code',
        stateParam: 'state_1',
        flowCookieRaw: encodeFlowCookie({ state: 'state_1', verifier: 'ver_1', invite: '', iat: NOW_S - 7200 }),
      },
    },
    {
      name: 'state mismatch',
      reason: 'state_mismatch',
      input: { code: 'auth_code', stateParam: 'other_state', flowCookieRaw: freshFlow() },
    },
    {
      name: 'code exchange failed',
      reason: 'code_exchange_failed',
      input: { code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow() },
      deps: {
        exchangeCode: async () => ({
          idToken: null,
          failure: { status: 401, error: 'invalid_client', errorDescription: 'Client authentication failed' },
        }),
      },
    },
    {
      name: 'id_token invalid',
      reason: 'id_token_invalid',
      input: { code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow() },
      deps: { verifyIdToken: async () => null },
    },
    {
      name: 'bridge mint failed',
      reason: 'bridge_mint_failed',
      input: { code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow() },
      deps: { mintBridgeCode: async () => ({ status: 502, code: null }) },
    },
    {
      name: 'bridge exchange failed',
      reason: 'bridge_exchange_failed',
      input: { code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow() },
      deps: { exchangeBridgeCode: async () => ({ status: 401, token: null }) },
    },
  ]

  for (const s of scenarios) {
    it(`(d) logs the distinct reason for: ${s.name}`, async () => {
      const { deps, logs } = makeDeps(s.deps)
      const out = await runCallback(input(s.input), deps)
      assert.notEqual(out.kind, 'session')
      assert.ok(
        logs.some(l => l.reason === s.reason && (l.outcome === 'recovery' || l.outcome === 'retry')),
        `expected a log line with reason ${s.reason}, got ${JSON.stringify(logs)}`,
      )
      // No secrets or tokens in any log line: not the auth code, the PKCE verifier, the id_token, the bridge
      // code, or a session token.
      const blob = JSON.stringify(logs)
      for (const secret of ['auth_code', 'ver_1', 'id_token_value', 'bridge_code_value', 'session_token_value']) {
        assert.ok(!blob.includes(secret), `log lines must not contain ${secret}`)
      }
    })
  }
})

describe('code exchange failure telemetry', () => {
  it("carries Clerk's actual error into the log line, without credentials", async () => {
    const { deps, logs } = makeDeps({
      exchangeCode: async () => ({
        idToken: null,
        failure: { status: 401, error: 'invalid_client', errorDescription: 'Client authentication failed' },
      }),
    })
    const out = await runCallback(
      input({ code: 'auth_code', stateParam: 'state_1', flowCookieRaw: freshFlow() }),
      deps,
    )
    assert.notEqual(out.kind, 'session')
    const line = logs.find(l => l.reason === 'code_exchange_failed')
    assert.ok(line, `expected a code_exchange_failed log line, got ${JSON.stringify(logs)}`)
    assert.equal(line.exchange_status, 401)
    assert.equal(line.exchange_error, 'invalid_client')
    assert.equal(line.exchange_error_description, 'Client authentication failed')
    const blob = JSON.stringify(logs)
    for (const secret of ['auth_code', 'ver_1']) {
      assert.ok(!blob.includes(secret), `log lines must not contain ${secret}`)
    }
  })
})
