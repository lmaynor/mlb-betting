/**
 * Decision logic for the contest auth callback (OPS-206).
 *
 * The OIDC crossing (OPS-151) is one-shot: a single flow cookie must be present and state-matched, then the code
 * exchange, the id_token verification, and the bridge mint must all succeed. Any miss used to collapse to the retry
 * banner with no session and no recovery, even when the player had fully authenticated at Clerk seconds earlier:
 * the Dec 12, 2026 Discord return ("That sign-in link expired") and the Google tester stuck at Join step 2 were
 * both successful Clerk authentications rejected by this callback.
 *
 * This module classifies every failure with a distinct reason (logged server-side by the route, always on), and on
 * failure hands the player to the beezy.fyi recovery crossing exactly once: beezy.fyi's entry/handoff machinery
 * mints a bridge code against the player's live Clerk session, bound to a fresh nonce this callback sets as a
 * cookie, and returns the browser to /auth/callback?handoff=, which the handoff branch below exchanges for the
 * session. A crossing completes ONLY from a verified OIDC identity or from that nonce-bound bridge code; an
 * arrival with neither, or a second failure with the recovery marker already set, lands on the retry surface.
 *
 * All side effects are injected so the whole state machine is testable without Clerk, the backend, or Next.
 */
import { decodeFlowCookie, flowCookieExpired, type CodeExchangeResult, type OAuthFlowState } from './oidc'

export type CallbackFailureReason =
  | 'provider_error'
  | 'code_missing'
  | 'flow_cookie_missing'
  | 'flow_cookie_expired'
  | 'state_mismatch'
  | 'code_exchange_failed'
  | 'id_token_invalid'
  | 'bridge_mint_failed'
  | 'bridge_exchange_failed'
  | 'handoff_nonce_missing'
  | 'handoff_exchange_failed'

export interface CallbackIdentity {
  userId: string
  suggestedName: string
  emailVerified: boolean
}

export interface CallbackDeps {
  exchangeCode: (args: { code: string; verifier: string; redirectUri: string }) => Promise<CodeExchangeResult>
  verifyIdToken: (idToken: string, clientId: string) => Promise<CallbackIdentity | null>
  lookupRoles: (userId: string) => Promise<{ ok: boolean; roles: Record<string, string> }>
  mintBridgeCode: (
    userId: string,
    profile: { suggestedName: string; emailVerified: boolean; roles: Record<string, string> },
  ) => Promise<{ status: number; code: string | null }>
  exchangeBridgeCode: (code: string, nonce?: string) => Promise<{ status: number; token: string | null }>
  oauthClientId: () => string
  /** Origin of the main site, whose /auth/entry starts the recovery crossing. */
  mainOrigin: string
  nowMs: () => number
  newNonce: () => string
  /** Always-on failure telemetry. Events must never carry codes, states, tokens, or cookie values. */
  log: (event: Record<string, unknown>) => void
}

export interface CallbackInput {
  code: string
  stateParam: string
  hasError: boolean
  handoff: string
  flowCookieRaw: string
  bridgeNonce: string
  bridgeInvite: string
  /** This app's origin, used to rebuild the OIDC redirect_uri exactly as /auth/start issued it. */
  origin: string
}

export type CallbackOutcome =
  | { kind: 'session'; token: string; invite: string; path: 'oidc' | 'handoff'; dest: string }
  | { kind: 'recovery'; url: string; nonce: string; invite: string; reason: CallbackFailureReason }
  | { kind: 'retry'; invite: string; reason: CallbackFailureReason; dest: string }

function sessionDest(invite: string): string {
  return invite ? `/?code=${encodeURIComponent(invite)}&step=3` : '/'
}

function retryDest(invite: string): string {
  return invite ? `/?auth_error=retry&code=${encodeURIComponent(invite)}` : '/?auth_error=retry'
}

export async function runCallback(input: CallbackInput, deps: CallbackDeps): Promise<CallbackOutcome> {
  const startedAt = deps.nowMs()
  const elapsed = () => deps.nowMs() - startedAt

  // --- beezy.fyi recovery return: a bridge code minted against a live Clerk session ---
  if (input.handoff) {
    const invite = input.bridgeInvite
    if (!input.bridgeNonce) {
      deps.log({ route: '/auth/callback', outcome: 'retry', reason: 'handoff_nonce_missing', elapsed_ms: elapsed() })
      return { kind: 'retry', invite, reason: 'handoff_nonce_missing', dest: retryDest(invite) }
    }
    const r = await deps.exchangeBridgeCode(input.handoff, input.bridgeNonce).catch(() => null)
    const token = r && r.status === 200 && typeof r.token === 'string' && r.token ? r.token : null
    if (token) {
      deps.log({ route: '/auth/callback', outcome: 'session', path: 'handoff', elapsed_ms: elapsed() })
      return { kind: 'session', token, invite, path: 'handoff', dest: sessionDest(invite) }
    }
    deps.log({
      route: '/auth/callback',
      outcome: 'retry',
      reason: 'handoff_exchange_failed',
      bridge_exchange_status: r?.status ?? null,
      elapsed_ms: elapsed(),
    })
    return { kind: 'retry', invite, reason: 'handoff_exchange_failed', dest: retryDest(invite) }
  }

  // --- OIDC primary flow ---
  const flow: OAuthFlowState | null = decodeFlowCookie(input.flowCookieRaw)
  const invite = flow?.invite || input.bridgeInvite || ''
  let failure: CallbackFailureReason | null = null
  let token: string | null = null
  let rolesOk: boolean | null = null
  let bridgeExchangeStatus: number | null = null

  if (input.hasError) failure = 'provider_error'
  else if (!input.code) failure = 'code_missing'
  else if (!flow) failure = 'flow_cookie_missing'
  else if (flowCookieExpired(flow, Math.floor(deps.nowMs() / 1000))) failure = 'flow_cookie_expired'
  else if (!input.stateParam || input.stateParam !== flow.state) failure = 'state_mismatch'

  let exchangeFailure: CodeExchangeResult['failure'] = null

  if (!failure && flow) {
    const exchange = await deps
      .exchangeCode({ code: input.code, verifier: flow.verifier, redirectUri: `${input.origin}/auth/callback` })
      .catch(() => null)
    const idToken = exchange?.idToken ?? null
    if (!idToken) {
      failure = 'code_exchange_failed'
      exchangeFailure = exchange?.failure ?? null
    } else {
      const identity = await deps.verifyIdToken(idToken, deps.oauthClientId()).catch(() => null)
      if (!identity) {
        failure = 'id_token_invalid'
      } else {
        const lookup = await deps
          .lookupRoles(identity.userId)
          .catch(() => ({ ok: false, roles: {} as Record<string, string> }))
        rolesOk = lookup.ok
        const mint = await deps
          .mintBridgeCode(identity.userId, {
            suggestedName: identity.suggestedName,
            emailVerified: identity.emailVerified,
            roles: lookup.roles,
          })
          .catch(() => null)
        const bridgeCode = mint && mint.status === 200 && typeof mint.code === 'string' && mint.code ? mint.code : null
        if (!bridgeCode) {
          failure = 'bridge_mint_failed'
        } else {
          const r = await deps.exchangeBridgeCode(bridgeCode).catch(() => null)
          bridgeExchangeStatus = r?.status ?? null
          token = r && r.status === 200 && typeof r.token === 'string' && r.token ? r.token : null
          if (!token) failure = 'bridge_exchange_failed'
        }
      }
    }
  }

  if (token) {
    deps.log({
      route: '/auth/callback',
      outcome: 'session',
      path: 'oidc',
      roles_ok: rolesOk,
      bridge_exchange_status: bridgeExchangeStatus,
      elapsed_ms: elapsed(),
    })
    return { kind: 'session', token, invite, path: 'oidc', dest: sessionDest(invite) }
  }

  const reason: CallbackFailureReason = failure ?? 'code_missing'
  // Crossing evidence: Clerk sent the browser back (code, state, or an error) or a flow cookie survived the trip.
  // A bare arrival carries nothing a recovery could build on, and a browser already carrying the recovery nonce
  // has had its one recovery attempt; both land on the retry surface instead of looping.
  const hasEvidence = input.hasError || Boolean(input.code) || Boolean(input.stateParam) || Boolean(flow)
  if (hasEvidence && !input.bridgeNonce) {
    const nonce = deps.newNonce()
    const url = new URL('/auth/entry', deps.mainOrigin)
    url.searchParams.set('intent', 'contest')
    url.searchParams.set('state', nonce)
    url.searchParams.set('mode', 'signin')
    if (invite) url.searchParams.set('invite', invite)
    deps.log({
      route: '/auth/callback',
      outcome: 'recovery',
      reason,
      exchange_status: exchangeFailure?.status ?? null,
      exchange_error: exchangeFailure?.error ?? null,
      exchange_error_description: exchangeFailure?.errorDescription ?? null,
      roles_ok: rolesOk,
      bridge_exchange_status: bridgeExchangeStatus,
      elapsed_ms: elapsed(),
    })
    return { kind: 'recovery', url: url.toString(), nonce, invite, reason }
  }

  deps.log({
    route: '/auth/callback',
    outcome: 'retry',
    reason,
    exchange_status: exchangeFailure?.status ?? null,
    exchange_error: exchangeFailure?.error ?? null,
    exchange_error_description: exchangeFailure?.errorDescription ?? null,
    roles_ok: rolesOk,
    bridge_exchange_status: bridgeExchangeStatus,
    elapsed_ms: elapsed(),
  })
  return { kind: 'retry', invite, reason, dest: retryDest(invite) }
}
