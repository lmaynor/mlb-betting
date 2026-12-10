/**
 * Pure contest chat logic (OPS-174): types, message reducer, 5-minute/ET-day grouping,
 * ET day dividers, local time formatting, https linkification, and unread anchor lookup.
 */

export interface ChatReaction {
  emoji: string
  count: number
  viewer_reacted: boolean
}

export interface ChatMessage {
  id: number
  user_id: string
  display_name: string
  body: string
  created_at: string
  edited_at: string | null
  reactions: ChatReaction[]
  deleted?: boolean
}

export type ChatItemStatus = 'sent' | 'pending' | 'failed'

export interface ChatItem extends ChatMessage {
  status: ChatItemStatus
  nonce?: string
  priorBody?: string
}

export type ChatEventType = 'message.created' | 'message.updated' | 'message.deleted' | 'reaction.toggled'

export interface ChatEvent {
  type: ChatEventType
  message?: ChatMessage
  message_id?: number
  reactions?: ChatReaction[]
}

export interface ChatState {
  items: ChatItem[]
  firstUnreadId: number | null
  lastReadMessageId: number | null
}

export const REACTION_EMOJIS = ['🔥', '💀', '😂', '👍', '👎', '👀', '🫡', '💰'] as const

const FIVE_MINUTES_MS = 5 * 60 * 1000

const etKeyFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'America/New_York',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

const etLabelFormatter = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York',
  weekday: 'short',
  month: 'short',
  day: 'numeric',
})

export function initialChatState(): ChatState {
  return { items: [], firstUnreadId: null, lastReadMessageId: null }
}

const toSentItem = (m: ChatMessage): ChatItem => ({ ...m, status: 'sent' })

export type ChatAction =
  | { type: 'hydrate'; messages: ChatMessage[]; firstUnreadId?: number | null }
  | { type: 'prependPage'; messages: ChatMessage[] }
  | { type: 'appendAfter'; messages: ChatMessage[] }
  | { type: 'applyChanged'; messages: ChatMessage[] }
  | { type: 'optimisticSend'; nonce: string; userId: string; displayName: string; body: string; createdAt?: string }
  | { type: 'ackSend'; nonce: string; message: ChatMessage }
  | { type: 'failSend'; nonce: string }
  | { type: 'removeByNonce'; nonce: string }
  | { type: 'applyEdit'; id: number; body: string }
  | { type: 'rollbackEdit'; id: number }
  | { type: 'commitEdit'; message: ChatMessage }
  | { type: 'applyDelete'; id: number }
  | { type: 'applyReactionSummary'; messageId: number; reactions: ChatReaction[] }
  | { type: 'applyEvent'; event: ChatEvent }
  | { type: 'setReadAnchor'; lastReadMessageId: number | null; firstUnreadId?: number | null }

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case 'hydrate': {
      const seen = new Set<number>()
      const items: ChatItem[] = []
      for (const m of action.messages) {
        if (seen.has(m.id)) continue
        seen.add(m.id)
        items.push(toSentItem(m))
      }
      return {
        ...state,
        items,
        firstUnreadId: action.firstUnreadId ?? null,
      }
    }

    case 'prependPage': {
      const existingIds = new Set(state.items.filter(m => m.id > 0).map(m => m.id))
      const older: ChatItem[] = []
      for (const m of action.messages) {
        if (existingIds.has(m.id)) continue
        existingIds.add(m.id)
        older.push(toSentItem(m))
      }
      if (older.length === 0) return state
      return { ...state, items: [...older, ...state.items] }
    }

    case 'appendAfter': {
      const existingIds = new Set(state.items.filter(m => m.id > 0).map(m => m.id))
      const fresh: ChatItem[] = []
      for (const m of action.messages) {
        if (existingIds.has(m.id)) continue
        existingIds.add(m.id)
        fresh.push(toSentItem(m))
      }
      if (fresh.length === 0) return state
      return { ...state, items: [...state.items, ...fresh] }
    }

    case 'applyChanged': {
      if (action.messages.length === 0) return state
      const byId = new Map<number, ChatMessage>()
      for (const m of action.messages) byId.set(m.id, m)
      let changed = false
      const next: ChatItem[] = []
      for (const item of state.items) {
        const update = byId.get(item.id)
        if (!update) {
          next.push(item)
          continue
        }
        changed = true
        if (!update.deleted) {
          next.push(toSentItem(update))
        }
      }
      return changed ? { ...state, items: next } : state
    }

    case 'optimisticSend': {
      const existing = state.items.findIndex(m => m.nonce === action.nonce)
      if (existing >= 0) {
        const next = state.items.slice()
        next[existing] = {
          ...next[existing],
          body: action.body,
          status: 'pending',
        }
        return { ...state, items: next }
      }
      const tempId = -(Date.now() + Math.floor(Math.random() * 1000))
      const item: ChatItem = {
        id: tempId,
        user_id: action.userId,
        display_name: action.displayName,
        body: action.body,
        created_at: action.createdAt ?? new Date().toISOString(),
        edited_at: null,
        reactions: [],
        status: 'pending',
        nonce: action.nonce,
      }
      return { ...state, items: [...state.items, item] }
    }

    case 'ackSend': {
      const canonical = toSentItem(action.message)
      const alreadyById = state.items.some(m => m.id === canonical.id && m.nonce !== action.nonce)
      if (alreadyById) {
        return {
          ...state,
          items: state.items
            .filter(m => m.nonce !== action.nonce)
            .map(m => (m.id === canonical.id ? canonical : m)),
        }
      }
      const idx = state.items.findIndex(m => m.nonce === action.nonce)
      if (idx >= 0) {
        const next = state.items.slice()
        next[idx] = canonical
        return { ...state, items: next }
      }
      return { ...state, items: [...state.items, canonical] }
    }

    case 'failSend': {
      const idx = state.items.findIndex(m => m.nonce === action.nonce)
      if (idx < 0) return state
      const next = state.items.slice()
      next[idx] = { ...next[idx], status: 'failed' }
      return { ...state, items: next }
    }

    case 'removeByNonce': {
      const next = state.items.filter(m => m.nonce !== action.nonce)
      return next.length === state.items.length ? state : { ...state, items: next }
    }

    case 'applyEdit': {
      return {
        ...state,
        items: state.items.map(m =>
          m.id === action.id ? { ...m, body: action.body, priorBody: m.priorBody ?? m.body } : m,
        ),
      }
    }

    case 'rollbackEdit': {
      return {
        ...state,
        items: state.items.map(m => {
          if (m.id !== action.id || m.priorBody === undefined) return m
          const { priorBody, ...rest } = m
          return { ...rest, body: priorBody }
        }),
      }
    }

    case 'commitEdit': {
      const canonical = toSentItem(action.message)
      return {
        ...state,
        items: state.items.map(m => (m.id === canonical.id ? canonical : m)),
      }
    }

    case 'applyDelete': {
      const next = state.items.filter(m => m.id !== action.id)
      return next.length === state.items.length ? state : { ...state, items: next }
    }

    case 'applyReactionSummary': {
      return {
        ...state,
        items: state.items.map(m => (m.id === action.messageId ? { ...m, reactions: action.reactions } : m)),
      }
    }

    case 'applyEvent': {
      const ev = action.event
      if (ev.type === 'message.created' && ev.message) {
        if (state.items.some(m => m.id === ev.message!.id)) return state
        return { ...state, items: [...state.items, toSentItem(ev.message)] }
      }
      if (ev.type === 'message.updated' && ev.message) {
        const canonical = toSentItem(ev.message)
        return {
          ...state,
          items: state.items.map(m => (m.id === canonical.id ? canonical : m)),
        }
      }
      if (ev.type === 'message.deleted' && ev.message_id != null) {
        const next = state.items.filter(m => m.id !== ev.message_id)
        return next.length === state.items.length ? state : { ...state, items: next }
      }
      if (ev.type === 'reaction.toggled' && ev.message_id != null && ev.reactions) {
        return {
          ...state,
          items: state.items.map(m => (m.id === ev.message_id ? { ...m, reactions: ev.reactions! } : m)),
        }
      }
      return state
    }

    case 'setReadAnchor': {
      return {
        ...state,
        lastReadMessageId: action.lastReadMessageId,
        ...(action.firstUnreadId !== undefined ? { firstUnreadId: action.firstUnreadId } : {}),
      }
    }
  }
}

export function dayKeyET(iso: string): string {
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return ''
  return etKeyFormatter.format(new Date(ms))
}

export function dayLabelET(iso: string): string {
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return ''
  return etLabelFormatter.format(new Date(ms))
}

export function formatChatTime(iso: string): string {
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return ''
  return new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' }).format(new Date(ms))
}

export interface GroupedMessageEntry {
  item: ChatItem
  showHeader: boolean
}

export interface ChatMessageBlock {
  dayKey: string
  dayLabel: string
  userId: string
  items: GroupedMessageEntry[]
}

export function groupMessages(items: readonly ChatItem[]): ChatMessageBlock[] {
  const blocks: ChatMessageBlock[] = []
  let lastDay = ''
  let lastUser = ''
  let lastMs = Number.NaN

  for (const item of items) {
    const dk = dayKeyET(item.created_at)
    const ms = Date.parse(item.created_at)
    const sameUser = item.user_id === lastUser
    const sameDay = dk === lastDay
    const withinWindow = !Number.isNaN(ms) && !Number.isNaN(lastMs) && ms - lastMs >= 0 && ms - lastMs <= FIVE_MINUTES_MS

    if (blocks.length > 0 && sameUser && sameDay && withinWindow) {
      blocks[blocks.length - 1].items.push({ item, showHeader: false })
    } else {
      blocks.push({
        dayKey: dk,
        dayLabel: dayLabelET(item.created_at),
        userId: item.user_id,
        items: [{ item, showHeader: true }],
      })
    }

    lastDay = dk
    lastUser = item.user_id
    lastMs = ms
  }

  return blocks
}

export type LinkSegment =
  | { type: 'text'; value: string }
  | { type: 'link'; value: string; href: string }

const HTTPS_URL_RE = /https:\/\/[^\s<>"]+/g

export function linkify(body: string): LinkSegment[] {
  if (!body) return []
  const out: LinkSegment[] = []
  let lastIndex = 0
  HTTPS_URL_RE.lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = HTTPS_URL_RE.exec(body)) !== null) {
    const start = match.index
    let url = match[0]
    const trimmed = url.replace(/[.,!?;:)\]]+$/, '')
    if (trimmed.length > 'https://'.length) {
      url = trimmed
    }
    if (start > lastIndex) {
      out.push({ type: 'text', value: body.slice(lastIndex, start) })
    }
    out.push({ type: 'link', value: url, href: url })
    lastIndex = start + url.length
    HTTPS_URL_RE.lastIndex = lastIndex
  }

  if (lastIndex < body.length) {
    out.push({ type: 'text', value: body.slice(lastIndex) })
  }

  return out
}

export function unreadAnchor(items: readonly ChatItem[], firstUnreadId: number | null): number {
  if (firstUnreadId == null) return -1
  return items.findIndex(m => m.status === 'sent' && m.id === firstUnreadId)
}

export function toBackendIso(msEpoch: number): string {
  const d = new Date(msEpoch)
  const pad = (n: number) => String(n).padStart(2, '0')
  return (
    `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())}` +
    `T${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}+00:00`
  )
}

export interface ChatPollPage {
  messages: ChatMessage[]
  changed: ChatMessage[]
  server_time: string
}

export interface ChatPollerDeps {
  fetchPage: (signal: AbortSignal) => Promise<ChatPollPage>
  onPage: (page: ChatPollPage) => void
  isVisible: () => boolean
  intervalMs?: number
  setTimeoutFn?: (cb: () => void, ms: number) => ReturnType<typeof setTimeout>
  clearTimeoutFn?: (h: ReturnType<typeof setTimeout>) => void
}

export interface ChatPoller {
  start(): void
  stop(): void
  poke(): void
  suspend(): void
  resume(): void
}

export function createChatPoller(deps: ChatPollerDeps): ChatPoller {
  const intervalMs = deps.intervalMs ?? 2750
  const setTimer = deps.setTimeoutFn ?? ((cb, ms) => globalThis.setTimeout(cb, ms))
  const clearTimerFn = deps.clearTimeoutFn ?? (h => globalThis.clearTimeout(h))

  let running = false
  let stopped = false
  let suspended = false
  let timer: ReturnType<typeof setTimeout> | null = null
  let activeController: AbortController | null = null

  const clearTimer = () => {
    if (timer !== null) {
      clearTimerFn(timer)
      timer = null
    }
  }

  const abortInFlight = () => {
    if (activeController !== null) {
      const ac = activeController
      activeController = null
      ac.abort()
    }
  }

  const scheduleNext = () => {
    if (stopped || !running || suspended || timer !== null) return
    timer = setTimer(() => {
      timer = null
      if (stopped || !running || suspended || !deps.isVisible() || activeController !== null) return
      runFetch()
    }, intervalMs)
  }

  const runFetch = () => {
    if (stopped || !running || suspended || activeController !== null) return
    const ac = new AbortController()
    activeController = ac
    Promise.resolve()
      .then(() => deps.fetchPage(ac.signal))
      .then(
        page => {
          if (stopped || suspended || activeController !== ac) return
          activeController = null
          deps.onPage(page)
          scheduleNext()
        },
        () => {
          if (stopped || suspended || activeController !== ac) return
          activeController = null
          scheduleNext()
        },
      )
  }

  const poke = () => {
    if (stopped || !running || suspended || !deps.isVisible() || activeController !== null) return
    clearTimer()
    runFetch()
  }

  return {
    start() {
      if (stopped || running) return
      running = true
      scheduleNext()
    },
    stop() {
      if (stopped) return
      stopped = true
      running = false
      clearTimer()
      abortInFlight()
    },
    poke,
    suspend() {
      if (stopped || !running || suspended) return
      suspended = true
      clearTimer()
      abortInFlight()
    },
    resume() {
      if (stopped || !running) return
      suspended = false
      poke()
    },
  }
}
