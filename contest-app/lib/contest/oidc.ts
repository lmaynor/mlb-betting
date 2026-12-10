/**
 * Contest half of the OIDC crossing (OPS-151). Clerk is the identity provider; nothing here runs in a browser.
 */
import { createHash, createPublicKey, randomBytes, verify as cryptoVerify } from 'node:crypto'

export const CLERK_ISSUER = 'https://clerk.beezy.fyi'
export const OAUTH_SCOPES = 'openid profile email'
export const OAUTH_FLOW_COOKIE = 'beezy_oauth_flow'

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
    }
  } catch {
    return null
  }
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

export async function exchangeAuthorizationCode(args: {
  code: string
  verifier: string
  redirectUri: string
}): Promise<string | null> {
  const clientId = oauthClientId()
  const clientSecret = oauthClientSecret()
  if (!clientId || !clientSecret) return null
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
    if (res.status !== 200) return null
    const data = (await res.json()) as { id_token?: unknown } | null
    return data && typeof data.id_token === 'string' && data.id_token ? data.id_token : null
  } catch {
    return null
  }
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
