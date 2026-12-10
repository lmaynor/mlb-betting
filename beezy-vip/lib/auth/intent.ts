/**
 * Signed intent cookie for cross-domain and Account Portal auth flows.
 *
 * The cookie lives on beezy.fyi (HttpOnly, Secure, SameSite=Lax) so it survives
 * third-party OAuth round-trips and Clerk Account Portal account transfers
 * without leaking state into query parameters.
 */
import crypto from 'node:crypto'

export const INTENT_COOKIE_NAME = 'beezy_auth_intent'
export const INTENT_TTL_SECONDS = 900

export interface AuthIntentPayload {
  target: 'contest' | 'site'
  mode: 'signin' | 'signup'
  state?: string
  invite?: string
  returnTo?: string
  triedAuth: boolean
  exp: number
}

export const intentCookieAttrs = {
  httpOnly: true,
  secure: true,
  sameSite: 'lax' as const,
  path: '/',
  maxAge: INTENT_TTL_SECONDS,
}

function signingKey(): Buffer | null {
  const secret = process.env.CLERK_SECRET_KEY
  if (!secret) return null
  return crypto.createHash('sha256').update(`beezy-auth-intent:${secret}`).digest()
}

export function signIntent(payload: AuthIntentPayload): string | null {
  const key = signingKey()
  if (!key) return null
  const body = Buffer.from(JSON.stringify(payload), 'utf8').toString('base64url')
  const sig = crypto.createHmac('sha256', key).update(body).digest('base64url')
  return `${body}.${sig}`
}

export function verifyIntent(raw: string | undefined | null): AuthIntentPayload | null {
  if (!raw || typeof raw !== 'string') return null
  const dot = raw.indexOf('.')
  if (dot <= 0 || dot === raw.length - 1) return null
  const body = raw.slice(0, dot)
  const sig = raw.slice(dot + 1)

  const key = signingKey()
  if (!key) return null

  const expected = crypto.createHmac('sha256', key).update(body).digest('base64url')
  const sigBuf = Buffer.from(sig, 'utf8')
  const expectedBuf = Buffer.from(expected, 'utf8')
  if (sigBuf.length !== expectedBuf.length || !crypto.timingSafeEqual(sigBuf, expectedBuf)) {
    return null
  }

  try {
    const parsed = JSON.parse(Buffer.from(body, 'base64url').toString('utf8')) as Partial<AuthIntentPayload>
    if (
      !parsed ||
      typeof parsed !== 'object' ||
      (parsed.target !== 'contest' && parsed.target !== 'site') ||
      (parsed.mode !== 'signin' && parsed.mode !== 'signup') ||
      typeof parsed.triedAuth !== 'boolean' ||
      typeof parsed.exp !== 'number'
    ) {
      return null
    }
    const nowSeconds = Math.floor(Date.now() / 1000)
    if (parsed.exp <= nowSeconds) return null
    return {
      target: parsed.target,
      mode: parsed.mode,
      ...(typeof parsed.state === 'string' && parsed.state ? { state: parsed.state } : {}),
      ...(typeof parsed.invite === 'string' && parsed.invite ? { invite: parsed.invite } : {}),
      ...(typeof parsed.returnTo === 'string' && parsed.returnTo ? { returnTo: parsed.returnTo } : {}),
      triedAuth: parsed.triedAuth,
      exp: parsed.exp,
    }
  } catch {
    return null
  }
}

/**
 * Extract a named cookie from a raw Cookie header string.
 */
export function readCookieFromHeader(cookieHeader: string | null | undefined, name: string): string | undefined {
  if (!cookieHeader) return undefined
  for (const part of cookieHeader.split(';')) {
    const eq = part.indexOf('=')
    if (eq === -1) continue
    const k = part.slice(0, eq).trim()
    if (k === name) {
      const v = part.slice(eq + 1).trim()
      try {
        return decodeURIComponent(v)
      } catch {
        return v
      }
    }
  }
  return undefined
}

/**
 * Read and verify the signed intent cookie from a Request (supports both
 * NextRequest.cookies and raw Cookie header for standard Request / tests).
 */
export function readVerifiedIntent(req: {
  headers: { get(name: string): string | null }
  cookies?: { get(name: string): { value: string } | undefined }
}): AuthIntentPayload | null {
  const fromCookies = req.cookies?.get(INTENT_COOKIE_NAME)?.value
  const raw = fromCookies ?? readCookieFromHeader(req.headers.get('cookie'), INTENT_COOKIE_NAME)
  return verifyIntent(raw)
}

/**
 * Validate that a return_to / redirect_url is a safe same-site relative path.
 * Must start with '/', not '//', and contain no backslash.
 */
export function validReturnTo(raw: string | undefined | null): string | undefined {
  if (!raw || typeof raw !== 'string') return undefined
  if (!raw.startsWith('/') || raw.startsWith('//') || raw.includes('\\')) return undefined
  return raw
}
