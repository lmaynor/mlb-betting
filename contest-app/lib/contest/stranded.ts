/**
 * Stranded-crossing detection for the contest sign-in (OPS-206 follow-up, Dec 14, 2026).
 *
 * The OIDC crossing has exactly one completion trigger: the browser arriving at /auth/callback. When a player
 * authenticates at Clerk but the browser never makes that arrival — the Dec 14, 2026 Google attempt created a
 * Clerk session at 11:26:48 CT and produced zero contest-side traffic, no callback, no bridge call, nothing —
 * every existing recovery is blind to it, because OPS-206's recovery and telemetry only fire on callback
 * arrivals. The player is signed in at Clerk and stranded, invisibly.
 *
 * The one trace such a player leaves on this domain is the flow cookie /auth/start set before sending them to
 * Clerk. If the browser later loads the contest signed out while carrying a live flow cookie that is old
 * enough for the provider round trip to have finished, the crossing stalled after authentication (or was
 * abandoned mid-flow). Restarting /auth/start is safe in both cases and decisive in the first: with a live
 * Clerk session the whole chain (authorize, code, callback, bridge) completes as server-side redirects in
 * seconds, with no hosted-page leg to lose. The restart is marked in the new flow cookie (autoRetry) so a
 * flow produced by an automatic retry never triggers a second one; a manual Sign In click starts a fresh
 * unmarked flow and is eligible again.
 *
 * Pure decision logic, dependency-injected like lib/contest/callback.ts, so the trigger is testable without
 * cookies, Clerk, or Next. Cookie values and flow state are never logged by callers of this module; the flow
 * age and the decision are the whole telemetry surface.
 */
import { decodeFlowCookie, FLOW_COOKIE_TTL_SECONDS, type OAuthFlowState } from './oidc'

/**
 * A provider round trip (hosted sign-in page, provider consent, return) cannot plausibly complete and strand
 * in under this age; below it the browser is assumed to still be mid-flow and is left alone.
 */
export const STRANDED_MIN_FLOW_AGE_SECONDS = 20

export type StrandedSkipReason =
  | 'session_present'
  | 'no_flow_cookie'
  | 'flow_undecodable'
  | 'flow_no_iat'
  | 'flow_too_fresh'
  | 'flow_expired'
  | 'already_auto_retried'

export type StrandedDecision =
  | { action: 'retry'; invite: string; flowAgeSeconds: number }
  | { action: 'none'; reason: StrandedSkipReason }

export interface StrandedInput {
  /** Raw beezy_oauth_flow cookie value, '' when absent. */
  flowCookieRaw: string
  /** True when the browser already holds a contest session cookie (its validity is the board's problem). */
  sessionPresent: boolean
  nowSeconds: number
}

export function strandedRetryDecision(input: StrandedInput): StrandedDecision {
  if (input.sessionPresent) return { action: 'none', reason: 'session_present' }
  if (!input.flowCookieRaw) return { action: 'none', reason: 'no_flow_cookie' }

  const flow: OAuthFlowState | null = decodeFlowCookie(input.flowCookieRaw)
  if (!flow) return { action: 'none', reason: 'flow_undecodable' }
  if (flow.autoRetry) return { action: 'none', reason: 'already_auto_retried' }
  if (typeof flow.iat !== 'number') return { action: 'none', reason: 'flow_no_iat' }

  const age = input.nowSeconds - flow.iat
  if (age < STRANDED_MIN_FLOW_AGE_SECONDS) return { action: 'none', reason: 'flow_too_fresh' }
  if (age > FLOW_COOKIE_TTL_SECONDS) return { action: 'none', reason: 'flow_expired' }

  return { action: 'retry', invite: flow.invite, flowAgeSeconds: age }
}
