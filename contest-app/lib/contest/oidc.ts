/**
 * Contest half of the OIDC crossing (OPS-151). Clerk is the identity provider; nothing here runs in a browser.
 */
import { createHash, createPublicKey, randomBytes, verify as cryptoVerify } from 'node:crypto'

export const CLERK_ISSUER = 'https://clerk.beezy.fyi'
export const OAUTH_SCOPES = 'openid profile email'
export const OAUTH_FLOW_COOKIE = 'beezy_oauth_flow'
/**
 * Flow cookie lifetime (OPS-206, raised from 900s): a social sign-in on a phone (provider round trip, first-time
 * consent, an app switch) can take far longer than fifteen minutes of wall time before Clerk returns the browser
 * to /auth/callback, and every overrun used to dead-end at the retry banner.
 */
export const FLOW_COOKIE_TTL_SECONDS = 3600
/** Cookie carrying the OPS-206 recovery nonce on the contest domain (name kept from the OPS-143 bridge flow). */
export const BRIDGE_NONCE_COOKIE = 'beezy_bridge_nonce'
/** Cookie carrying the invite code on the contest domain so it survives even when the flow cookie is dropped. */
export const BRIDGE_INVITE_COOKIE = 'beezy_bridge_invite'

export function oauthClientId(): string {
  return (process.env.CLERK_OAUTH_CLIENT_ID ?? '').trim()
}

export function oauthClientSecret(): string {
  return (process.env.CLERK_OAUTH_CLIENT_SECRET ?? '').trim()
}

export function randomBase64Url(byteCount: number): string {
  return randomBytes(byteCount).toString('base64url').replace(/=+$/, '')
}

export function pkceChallengeS256(verifier: string): string {
  return createHash('sha256').update(verifier, 'utf8').digest('base64url').replace(/=+$/, '')
}

export interface OAuthFlowState {
  state: string
  verifier: string
  invite: string
  /** Issued-at, epoch seconds. Absent on cookies issued before OPS-206; those are never judged expired here. */
  iat?: number
  /**
   * True when this flow was itself started by the stranded-crossing auto-retry (lib/contest/stranded.ts).
   * Such a flow never triggers a second automatic retry; only a manual Sign In click starts an eligible flow.
   */
  autoRetry?: boolean
}

export function encodeFlowCookie(flow: OAuthFlowState): string {
  return Buffer.from(JSON.stringify(flow), 'utf8').toString('base64url').replace(/=+$/, '')
}

export function decodeFlowCookie(raw: string): OAuthFlowState | null {
  if (typeof raw !== 'string' || !raw) return null
  try {
    const parsed = JSON.parse(Buffer.from(raw, 'base64url').toString('utf8')) as unknown
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null
    const obj = parsed as Record<string, unknown>
    if (typeof obj.state !== 'string' || !obj.state) return null
    if (typeof obj.verifier !== 'string' || !obj.verifier) return null
    if (obj.invite !== undefined && typeof obj.invite !== 'string') return null
    return {
      state: obj.state,
      verifier: obj.verifier,
      invite: typeof obj.invite === 'string' ? obj.invite : '',
      ...(typeof obj.iat === 'number' && Number.isFinite(obj.iat) && obj.iat > 0
        ? { iat: Math.floor(obj.iat) }
        : {}),
      ...(obj.autoRetry === true ? { autoRetry: true } : {}),
    }
  } catch {
    return null
  }
}

/**
 * True when a presented flow cookie is older than the flow TTL. Browsers enforce the cookie's maxAge themselves,
 * but in-app browsers and some cookie jars still present stale cookies; judging expiry on the embedded issued-at
 * also gives the callback an honest "expired" failure class instead of a misleading state mismatch. Cookies issued
 * before OPS-206 carry no issued-at and are never judged expired here (their 900s maxAge was browser-enforced).
 */
export function flowCookieExpired(flow: OAuthFlowState, nowSeconds: number): boolean {
  return typeof flow.iat === 'number' && nowSeconds - flow.iat > FLOW_COOKIE_TTL_SECONDS
}

export function buildAuthorizeUrl(args: {
  clientId: string
  redirectUri: string
  state: string
  challenge: string
}): string {
  const url = new URL('/oauth/authorize', CLERK_ISSUER)
  url.searchParams.set('client_id', args.clientId)
  url.searchParams.set('redirect_uri', args.redirectUri)
  url.searchParams.set('response_type', 'code')
  url.searchParams.set('scope', OAUTH_SCOPES)
  url.searchParams.set('state', args.state)
  url.searchParams.set('code_challenge', args.challenge)
  url.searchParams.set('code_challenge_method', 'S256')
  return url.toString()
}

/**
 * Why a code exchange failed, in Clerk's own words (OPS-206 follow-up, Dec 14, 2026). The original exchange
 * swallowed the token endpoint's error body, so production telemetry could only say "code_exchange_failed"
 * while the actual cause (e.g. invalid_client for a wrong client_secret vs invalid_grant for a bad code or
 * verifier) stayed invisible. The failure detail carries ONLY the HTTP status and Clerk's error fields:
 * never the authorization code, the PKCE verifier, or the client secret.
 */
export interface CodeExchangeFailure {
  /** HTTP status from the token endpoint, or null when no response was received or the call was not attempted. */
  status: number | null
  /** Clerk's OAuth error code (invalid_client, invalid_grant, ...), or a local class for non-response failures. */
  error: string
  /** Clerk's error_description, truncated and scrubbed of any credential material. */
  errorDescription: string
}

export type CodeExchangeResult =
  | { idToken: string; failure: null }
  | { idToken: null; failure: CodeExchangeFailure }

function scrubExchangeText(value: unknown, secrets: string[]): string {
  if (typeof value !== 'string') return ''
  let out = value
  for (const secret of secrets) {
    if (secret) out = out.split(secret).join('[redacted]')
  }
  return out.slice(0, 200)
}

export async function exchangeAuthorizationCodeDetailed(args: {
  code: string
  verifier: string
  redirectUri: string
}): Promise<CodeExchangeResult> {
  const clientId = oauthClientId()
  const clientSecret = oauthClientSecret()
  if (!clientId || !clientSecret) {
    return {
      idToken: null,
      failure: {
        status: null,
        error: 'client_not_configured',
        errorDescription: 'CLERK_OAUTH_CLIENT_ID or CLERK_OAUTH_CLIENT_SECRET is not set in this deployment',
      },
    }
  }
  const secrets = [args.code, args.verifier, clientSecret]
  try {
    const body = new URLSearchParams({
      grant_type: 'authorization_code',
      code: args.code,
      redirect_uri: args.redirectUri,
      client_id: clientId,
      client_secret: clientSecret,
      code_verifier: args.verifier,
    })
    const res = await fetch(`${CLERK_ISSUER}/oauth/token`, {
      method: 'POST',
      cache: 'no-store',
      signal: AbortSignal.timeout(8000),
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    })
    if (res.status !== 200) {
      const data = (await res.json().catch(() => null)) as {
        error?: unknown
        error_description?: unknown
      } | null
      return {
        idToken: null,
        failure: {
          status: res.status,
          error: scrubExchangeText(data?.error, secrets) || `http_${res.status}`,
          errorDescription: scrubExchangeText(data?.error_description, secrets),
        },
      }
    }
    const data = (await res.json()) as { id_token?: unknown } | null
    if (data && typeof data.id_token === 'string' && data.id_token) {
      return { idToken: data.id_token, failure: null }
    }
    return {
      idToken: null,
      failure: {
        status: res.status,
        error: 'id_token_missing',
        errorDescription: 'Token endpoint returned 200 without an id_token',
      },
    }
  } catch (err) {
    return {
      idToken: null,
      failure: {
        status: null,
        error: 'fetch_failed',
        errorDescription: err instanceof Error ? err.name : 'unknown_error',
      },
    }
  }
}

export async function exchangeAuthorizationCode(args: {
  code: string
  verifier: string
  redirectUri: string
}): Promise<string | null> {
  const result = await exchangeAuthorizationCodeDetailed(args)
  return result.idToken
}

export interface ClerkIdentity {
  userId: string
  suggestedName: string
  emailVerified: boolean
}

export async function verifyIdToken(idToken: string, clientId: string): Promise<ClerkIdentity | null> {
  if (typeof idToken !== 'string' || !idToken) return null
  try {
    const parts = idToken.split('.')
    if (parts.length !== 3 || !parts[0] || !parts[1] || !parts[2]) return null

    const header = JSON.parse(Buffer.from(parts[0], 'base64url').toString('utf8')) as {
      alg?: unknown
      kid?: unknown
    } | null
    if (!header || header.alg !== 'RS256' || typeof header.kid !== 'string' || !header.kid) return null

    const jwksRes = await fetch(`${CLERK_ISSUER}/.well-known/jwks.json`, {
      cache: 'no-store',
      signal: AbortSignal.timeout(8000),
    })
    if (jwksRes.status !== 200) return null
    const jwks = (await jwksRes.json()) as { keys?: Array<Record<string, unknown>> } | null
    const jwk = Array.isArray(jwks?.keys)
      ? jwks.keys.find(k => k && k.kid === header.kid && k.kty === 'RSA')
      : undefined
    if (!jwk) return null

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const key = createPublicKey({ key: jwk as any, format: 'jwk' })
    const signatureBuffer = Buffer.from(parts[2], 'base64url')
    const ok = cryptoVerify('RSA-SHA256', Buffer.from(`${parts[0]}.${parts[1]}`), key, signatureBuffer)
    if (!ok) return null

    const claims = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf8')) as Record<string, unknown> | null
    if (!claims || claims.iss !== CLERK_ISSUER) return null
    if (typeof claims.exp !== 'number' || claims.exp <= Math.floor(Date.now() / 1000)) return null
    if (typeof claims.sub !== 'string' || !claims.sub) return null

    if (claims.aud !== undefined) {
      if (typeof claims.aud === 'string') {
        if (claims.aud !== clientId) return null
      } else if (Array.isArray(claims.aud)) {
        if (!claims.aud.some(a => typeof a === 'string' && a === clientId)) return null
      } else {
        return null
      }
    }

    const rawName =
      typeof claims.name === 'string'
        ? claims.name
        : typeof claims.given_name === 'string'
          ? typeof claims.family_name === 'string'
            ? `${claims.given_name} ${claims.family_name}`
            : claims.given_name
          : ''
    const suggestedName = rawName.trim().slice(0, 20)
    const emailVerified = claims.email_verified === true

    return { userId: claims.sub, suggestedName, emailVerified }
  } catch {
    return null
  }
}
