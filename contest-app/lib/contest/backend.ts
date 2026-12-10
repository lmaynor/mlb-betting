/**
 * Server-side calls to the contest API on the Cloud Run service (contest/api.py). The browser never talks to that service: it calls this
 * site's own /api/contest routes, which authenticate the player with Clerk, then call here with the site API key and the verified user id.
 */
import type { ChatMessage, ChatReaction } from './chat'
import type { ContestFeed, PublicBoardFeed } from './types'

const trim = (v: string) => v.trim().replace(/\/+$/, '')
const API_URL = () => { const v = trim(process.env.BETTING_API_URL ?? ''); return v && !/^https?:\/\//i.test(v) ? `https://${v}` : v }
const API_KEY = () => process.env.BETTING_API_KEY ?? ''

export const ACTIONS = ['place', 'join', 'rename', 'cashout'] as const
export type ContestAction = (typeof ACTIONS)[number]
export const isAction = (x: string): x is ContestAction => (ACTIONS as readonly string[]).includes(x)

export interface BackendResult<T = unknown> { status: number; body: T }

async function call<T>(path: string, userId: string, init: { method: 'GET' | 'POST' | 'PATCH' | 'DELETE'; body?: unknown; admin?: boolean }): Promise<BackendResult<T>> {
  const base = API_URL()
  if (!base) return { status: 503, body: { error: { code: 'NO_BACKEND', message: 'the contest service is not configured' } } as T }
  try {
    const res = await fetch(`${base}${path}`, {
      method: init.method, cache: 'no-store', signal: AbortSignal.timeout(8000),
      headers: { 'X-API-Key': API_KEY(), ...(userId ? { 'X-Contest-User': userId } : {}), ...(init.admin ? { 'X-Contest-Admin': '1' } : {}), ...(init.body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    })
    return { status: res.status, body: (await res.json().catch(() => ({}))) as T }
  } catch {
    return { status: 503, body: { error: { code: 'UNREACHABLE', message: 'the contest service did not answer' } } as T }
  }
}

export const fetchPublicBoard = (slug: string) =>
  call<PublicBoardFeed>(`/api/contest/${encodeURIComponent(slug)}/board`, '', { method: 'GET' })

export const checkInviteCode = (slug: string, code: string) =>
  call<{ valid: boolean }>(`/api/contest/${encodeURIComponent(slug)}/invite-check`, '', { method: 'POST', body: { code } })

export interface BridgeSessionBody { userId: string; suggestedName: string; emailVerified: boolean; roles: Record<string, string> }

export interface BridgeProfile { suggestedName: string; emailVerified: boolean; roles: Record<string, string> }

export const mintBridgeCode = (userId: string, profile: BridgeProfile) =>
  call<{ code: string; expiresIn: number }>('/api/contest/bridge/mint', '', { method: 'POST', body: { userId, ...profile } })

export const exchangeBridgeCode = (code: string, nonce?: string) =>
  call<BridgeSessionBody & { token: string }>('/api/contest/bridge/exchange', '', { method: 'POST', body: { code, ...(nonce ? { nonce } : {}) } })

export const validateBridgeSession = (token: string) =>
  call<BridgeSessionBody>('/api/contest/bridge/validate', '', { method: 'POST', body: { token } })

export const revokeBridgeSession = (token: string) =>
  call<{ revoked: boolean }>('/api/contest/bridge/revoke', '', { method: 'POST', body: { token } })

export const fetchFeed = (slug: string, userId: string, suggestedName = '') =>
  call<ContestFeed>(`/api/contest/${encodeURIComponent(slug)}/feed${suggestedName ? `?name=${encodeURIComponent(suggestedName)}` : ''}`, userId, { method: 'GET' })

export const postAction = (slug: string, action: ContestAction, userId: string, body: unknown) =>
  call<ContestFeed>(`/api/contest/${encodeURIComponent(slug)}/${action}`, userId, { method: 'POST', body })

/** Organiser calls. The caller must already have checked the Clerk organiser role: this sets the header the service trusts. */
export const fetchAdmin = (slug: string, userId: string) => call<AdminState>(`/api/contest/${encodeURIComponent(slug)}/admin`, userId, { method: 'GET', admin: true })
export const postAdmin = (slug: string, op: string, userId: string, body: unknown) =>
  call<AdminState>(`/api/contest/${encodeURIComponent(slug)}/admin/${encodeURIComponent(op)}`, userId, { method: 'POST', body, admin: true })

export interface AdminState {
  name: string
  status: 'open' | 'closed'
  /** On / off switches in the contest's rules (contest/store.py RULE_SWITCHES). */
  switches: Record<string, boolean>
  entries: { entry_id: number; user_id: string; display_name: string; balance_cents: number; status: string; name_changes: number; joined_at: string }[]
  invites: { code: string; max_uses: number; uses: number }[]
  games: { id: number; away: string; home: string; commence: string; status: string; homeScore: number | null; awayScore: number | null }[]
  ledgerMismatches: unknown[]
  log: { ts: string; actor: string; action: string; detail: Record<string, unknown> }[]
}

export interface ChatMessagesQuery {
  before_id?: string | number | null
  after_id?: string | number | null
  limit?: string | number | null
}

export const fetchChatMessages = (slug: string, userId: string, query: ChatMessagesQuery = {}) => {
  const params = new URLSearchParams()
  if (query.before_id != null && query.before_id !== '') params.set('before_id', String(query.before_id))
  if (query.after_id != null && query.after_id !== '') params.set('after_id', String(query.after_id))
  if (query.limit != null && query.limit !== '') params.set('limit', String(query.limit))
  const qs = params.toString()
  return call<{ messages: ChatMessage[]; first_unread_id: number | null }>(
    `/api/contest/${encodeURIComponent(slug)}/chat/messages${qs ? `?${qs}` : ''}`,
    userId,
    { method: 'GET' },
  )
}

export const postChatMessage = (slug: string, userId: string, body: unknown) =>
  call<{ message: ChatMessage }>(`/api/contest/${encodeURIComponent(slug)}/chat/messages`, userId, { method: 'POST', body })

export const patchChatMessage = (slug: string, userId: string, id: string | number, body: unknown) =>
  call<{ message: ChatMessage }>(`/api/contest/${encodeURIComponent(slug)}/chat/messages/${encodeURIComponent(String(id))}`, userId, { method: 'PATCH', body })

export const deleteChatMessage = (slug: string, userId: string, id: string | number, admin = false) =>
  call<{ id: number; deleted: boolean }>(`/api/contest/${encodeURIComponent(slug)}/chat/messages/${encodeURIComponent(String(id))}`, userId, { method: 'DELETE', admin })

export const toggleChatReaction = (slug: string, userId: string, id: string | number, body: unknown) =>
  call<{ message_id: number; reactions: ChatReaction[] }>(`/api/contest/${encodeURIComponent(slug)}/chat/messages/${encodeURIComponent(String(id))}/reactions`, userId, { method: 'POST', body })

export const postChatRead = (slug: string, userId: string, body: unknown) =>
  call<{ last_read_message_id: number }>(`/api/contest/${encodeURIComponent(slug)}/chat/read`, userId, { method: 'POST', body })

export async function openChatStream(slug: string, userId: string, signal?: AbortSignal): Promise<Response | null> {
  const base = API_URL()
  if (!base) return null
  try {
    return await fetch(`${base}/api/contest/${encodeURIComponent(slug)}/chat/stream`, {
      method: 'GET',
      cache: 'no-store',
      signal,
      headers: {
        'X-API-Key': API_KEY(),
        ...(userId ? { 'X-Contest-User': userId } : {}),
        Accept: 'text/event-stream',
      },
    })
  } catch {
    return null
  }
}
