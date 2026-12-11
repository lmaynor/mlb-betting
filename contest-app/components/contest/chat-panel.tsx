'use client'

import {
  Fragment,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
} from 'react'
import {
  chatReducer,
  createChatPoller,
  formatChatTime,
  groupMessages,
  initialChatState,
  linkify,
  REACTION_EMOJIS,
  toBackendIso,
  unreadAnchor,
  type ChatItem,
  type ChatMessage,
  type ChatPollPage,
  type ChatPoller,
  type ChatReaction,
} from '@/lib/contest/chat'

export interface ChatMe {
  id: string
  displayName: string
  joined: boolean
  isOrganiser: boolean
}

export interface ChatPanelProps {
  slug?: string
  me: ChatMe
  contestName: string
  onComposerFocusChange?: (focused: boolean) => void
}

const MAX_BODY_CHARS = 1000
const NEAR_BOTTOM_PX = 80
const LONG_PRESS_MS = 450

function copyToClipboard(text: string): void {
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    navigator.clipboard.writeText(text).catch(() => {
      fallbackCopy(text)
    })
    return
  }
  fallbackCopy(text)
}

function fallbackCopy(text: string): void {
  if (typeof document === 'undefined') return
  const ta = document.createElement('textarea')
  ta.value = text
  ta.setAttribute('readonly', '')
  ta.style.position = 'fixed'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  try {
    document.execCommand('copy')
  } catch {
    /* ignore */
  }
  document.body.removeChild(ta)
}

function makeNonce(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `n-${Date.now()}-${Math.random().toString(36).slice(2)}`
}

function isDesktopFinePointer(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false
  return window.matchMedia('(min-width: 1024px) and (pointer: fine)').matches
}

export function ChatPanel({ slug, me, contestName, onComposerFocusChange }: ChatPanelProps) {
  const [state, dispatch] = useReducer(chatReducer, undefined, initialChatState)
  const [loadingInitial, setLoadingInitial] = useState(false)
  const [loadingOlder, setLoadingOlder] = useState(false)
  const [hasMoreOlder, setHasMoreOlder] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const [draft, setDraft] = useState('')
  const [showNewPill, setShowNewPill] = useState(false)

  const [editingId, setEditingId] = useState<number | null>(null)
  const [editDraft, setEditDraft] = useState('')
  const [editSaving, setEditSaving] = useState(false)

  const [sheetItem, setSheetItem] = useState<ChatItem | null>(null)
  const [sheetDeleteConfirm, setSheetDeleteConfirm] = useState(false)

  const [hoverId, setHoverId] = useState<number | null>(null)
  const [hoverReactOpenId, setHoverReactOpenId] = useState<number | null>(null)
  const [hoverDeleteConfirmId, setHoverDeleteConfirmId] = useState<number | null>(null)

  const listRef = useRef<HTMLDivElement | null>(null)
  const composerRef = useRef<HTMLTextAreaElement | null>(null)
  const nearBottomRef = useRef(true)
  const pendingScrollRestoreRef = useRef<{ prevHeight: number; prevTop: number } | null>(null)
  const initialScrollPendingRef = useRef(true)
  const lastSeenIdRef = useRef<number>(0)
  const changeCursorRef = useRef<string | null>(null)
  const lastPostedReadRef = useRef<number>(0)
  const readDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const touchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const touchStartRef = useRef<{ x: number; y: number } | null>(null)

  const liveChat = me.joined && !!slug

  const latestPositiveId = useMemo(() => {
    let max = 0
    for (const item of state.items) {
      if (item.status === 'sent' && item.id > max) max = item.id
    }
    return max
  }, [state.items])

  useEffect(() => {
    if (latestPositiveId > lastSeenIdRef.current) {
      lastSeenIdRef.current = latestPositiveId
    }
  }, [latestPositiveId])

  const scrollToBottom = useCallback(() => {
    const el = listRef.current
    if (!el) return
    el.scrollTop = el.scrollHeight
    nearBottomRef.current = true
    setShowNewPill(false)
  }, [])

  const postRead = useCallback(
    async (messageId: number) => {
      if (!liveChat || !slug || messageId <= 0) return
      if (messageId <= lastPostedReadRef.current) return
      lastPostedReadRef.current = messageId
      try {
        await fetch(`/api/contest/${encodeURIComponent(slug)}/chat/read`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ last_read_message_id: messageId }),
        })
      } catch {
        /* non-fatal */
      }
    },
    [liveChat, slug],
  )

  // Initial load + sequential visible-only poller
  useEffect(() => {
    if (!liveChat || !slug) return
    let cancelled = false
    let poller: ChatPoller | null = null
    initialScrollPendingRef.current = true
    changeCursorRef.current = null
    setLoadingInitial(true)
    setLoadError(null)

    const startPoller = () => {
      if (cancelled || poller) return
      poller = createChatPoller({
        isVisible: () => document.visibilityState === 'visible',
        fetchPage: async signal => {
          const params = new URLSearchParams({
            after_id: String(lastSeenIdRef.current),
            limit: '50',
          })
          const cursor = changeCursorRef.current
          if (cursor) {
            const parsedMs = Date.parse(cursor)
            if (!Number.isNaN(parsedMs)) {
              params.set('updated_since', toBackendIso(parsedMs - 2000))
            }
          }
          const res = await fetch(
            `/api/contest/${encodeURIComponent(slug)}/chat/messages?${params.toString()}`,
            { cache: 'no-store', signal },
          )
          if (!res.ok) throw new Error(`HTTP ${res.status}`)
          const data = (await res.json()) as Partial<ChatPollPage>
          return {
            messages: Array.isArray(data.messages) ? data.messages : [],
            changed: Array.isArray(data.changed) ? data.changed : [],
            server_time: typeof data.server_time === 'string' ? data.server_time : '',
          }
        },
        onPage: page => {
          if (page.messages.length > 0) {
            dispatch({ type: 'appendAfter', messages: page.messages })
          }
          if (page.changed.length > 0) {
            dispatch({ type: 'applyChanged', messages: page.changed })
          }
          if (page.server_time) {
            changeCursorRef.current = page.server_time
          }
        },
      })
      poller.start()
    }

    fetch(`/api/contest/${encodeURIComponent(slug)}/chat/messages?limit=50`, { cache: 'no-store' })
      .then(async res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return (await res.json()) as {
          messages?: ChatMessage[]
          server_time?: string
          first_unread_id?: number | null
        }
      })
      .then(data => {
        if (cancelled) return
        const msgs = Array.isArray(data.messages) ? data.messages : []
        dispatch({ type: 'hydrate', messages: msgs, firstUnreadId: data.first_unread_id ?? null })
        setHasMoreOlder(msgs.length >= 50)
        setLoadingInitial(false)
        if (typeof data.server_time === 'string') {
          changeCursorRef.current = data.server_time
        }
        const maxId = msgs.reduce((m, x) => (x.id > m ? x.id : m), 0)
        if (maxId > 0) {
          lastSeenIdRef.current = maxId
          void postRead(maxId)
        }
        startPoller()
      })
      .catch(() => {
        if (cancelled) return
        setLoadingInitial(false)
        setLoadError('Could not load chat messages.')
      })

    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        poller?.resume()
      } else {
        poller?.suspend()
      }
    }
    const onFocus = () => {
      poller?.poke()
    }
    document.addEventListener('visibilitychange', onVisibility)
    window.addEventListener('focus', onFocus)

    return () => {
      cancelled = true
      poller?.stop()
      document.removeEventListener('visibilitychange', onVisibility)
      window.removeEventListener('focus', onFocus)
      if (readDebounceRef.current) clearTimeout(readDebounceRef.current)
    }
  }, [liveChat, slug, postRead])

  // Debounced read receipt as new messages arrive while panel is open
  useEffect(() => {
    if (!liveChat || latestPositiveId <= 0 || latestPositiveId <= lastPostedReadRef.current) return
    if (readDebounceRef.current) clearTimeout(readDebounceRef.current)
    readDebounceRef.current = setTimeout(() => {
      void postRead(latestPositiveId)
    }, 1000)
    return () => {
      if (readDebounceRef.current) clearTimeout(readDebounceRef.current)
    }
  }, [liveChat, latestPositiveId, postRead])

  // Scroll restoration after prependPage, initial scroll, and auto-scroll on new messages
  useLayoutEffect(() => {
    const el = listRef.current
    if (!el) return

    if (pendingScrollRestoreRef.current) {
      const { prevHeight, prevTop } = pendingScrollRestoreRef.current
      pendingScrollRestoreRef.current = null
      el.scrollTop = el.scrollHeight - prevHeight + prevTop
      return
    }

    if (initialScrollPendingRef.current && state.items.length > 0 && !loadingInitial) {
      initialScrollPendingRef.current = false
      const unreadEl = el.querySelector('[data-unread-divider="true"]')
      if (unreadEl) {
        unreadEl.scrollIntoView({ block: 'center' })
      } else {
        scrollToBottom()
      }
      return
    }

    if (nearBottomRef.current) {
      scrollToBottom()
    } else if (state.items.length > 0 && !loadingInitial) {
      setShowNewPill(true)
    }
  }, [state.items, loadingInitial, scrollToBottom])

  const loadOlderPage = useCallback(async () => {
    if (!liveChat || !slug || loadingOlder || !hasMoreOlder) return
    const oldest = state.items.find(m => m.status === 'sent' && m.id > 0)
    if (!oldest) return
    const el = listRef.current
    if (el) {
      pendingScrollRestoreRef.current = { prevHeight: el.scrollHeight, prevTop: el.scrollTop }
    }
    setLoadingOlder(true)
    try {
      const res = await fetch(
        `/api/contest/${encodeURIComponent(slug)}/chat/messages?before_id=${encodeURIComponent(String(oldest.id))}&limit=50`,
        { cache: 'no-store' },
      )
      if (!res.ok) {
        pendingScrollRestoreRef.current = null
        return
      }
      const data = (await res.json()) as { messages?: ChatMessage[] }
      const msgs = Array.isArray(data.messages) ? data.messages : []
      if (msgs.length < 50) setHasMoreOlder(false)
      if (msgs.length > 0) {
        dispatch({ type: 'prependPage', messages: msgs })
      } else {
        pendingScrollRestoreRef.current = null
      }
    } catch {
      pendingScrollRestoreRef.current = null
    } finally {
      setLoadingOlder(false)
    }
  }, [liveChat, slug, loadingOlder, hasMoreOlder, state.items])

  const handleScroll = useCallback(() => {
    const el = listRef.current
    if (!el) return
    const distFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    const near = distFromBottom <= NEAR_BOTTOM_PX
    nearBottomRef.current = near
    if (near) setShowNewPill(false)
    if (el.scrollTop < 80 && !loadingOlder && hasMoreOlder && !loadingInitial) {
      void loadOlderPage()
    }
  }, [loadingOlder, hasMoreOlder, loadingInitial, loadOlderPage])

  // Auto-grow composer up to 4 lines
  const syncComposerHeight = useCallback(() => {
    const ta = composerRef.current
    if (!ta) return
    ta.style.height = 'auto'
    const maxPx = Math.round(16 * 1.4 * 4 + 16)
    ta.style.height = `${Math.min(ta.scrollHeight, maxPx)}px`
  }, [])

  useEffect(() => {
    syncComposerHeight()
  }, [draft, syncComposerHeight])

  const sendMessage = useCallback(
    async (text: string, existingNonce?: string) => {
      if (!liveChat || !slug) return
      const trimmed = text.trim()
      if (!trimmed) return
      const nonce = existingNonce ?? makeNonce()
      if (!existingNonce) {
        setDraft('')
      }
      nearBottomRef.current = true
      dispatch({
        type: 'optimisticSend',
        nonce,
        userId: me.id,
        displayName: me.displayName || 'You',
        body: trimmed,
      })
      try {
        const res = await fetch(`/api/contest/${encodeURIComponent(slug)}/chat/messages`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ body: trimmed, client_nonce: nonce }),
        })
        if (!res.ok) {
          dispatch({ type: 'failSend', nonce })
          return
        }
        const data = (await res.json()) as { message?: ChatMessage }
        if (data.message) {
          dispatch({ type: 'ackSend', nonce, message: data.message })
          void postRead(data.message.id)
        } else {
          dispatch({ type: 'failSend', nonce })
        }
      } catch {
        dispatch({ type: 'failSend', nonce })
      }
    },
    [liveChat, slug, me.id, me.displayName, postRead],
  )

  const handleComposerKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && isDesktopFinePointer()) {
      e.preventDefault()
      void sendMessage(draft)
    }
  }

  const toggleReaction = useCallback(
    async (item: ChatItem, emoji: string) => {
      if (!liveChat || !slug || item.status !== 'sent') return
      const prevReactions = item.reactions
      const existing = prevReactions.find(r => r.emoji === emoji)
      let optimistic: ChatReaction[]
      if (existing) {
        if (existing.viewer_reacted) {
          optimistic = prevReactions
            .map(r => (r.emoji === emoji ? { ...r, count: r.count - 1, viewer_reacted: false } : r))
            .filter(r => r.count > 0)
        } else {
          optimistic = prevReactions.map(r =>
            r.emoji === emoji ? { ...r, count: r.count + 1, viewer_reacted: true } : r,
          )
        }
      } else {
        optimistic = [...prevReactions, { emoji, count: 1, viewer_reacted: true }]
      }
      dispatch({ type: 'applyReactionSummary', messageId: item.id, reactions: optimistic })
      try {
        const res = await fetch(
          `/api/contest/${encodeURIComponent(slug)}/chat/messages/${encodeURIComponent(String(item.id))}/reactions`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ emoji }),
          },
        )
        if (!res.ok) throw new Error('Reaction failed')
        const data = (await res.json()) as { reactions?: ChatReaction[] }
        if (Array.isArray(data.reactions)) {
          dispatch({ type: 'applyReactionSummary', messageId: item.id, reactions: data.reactions })
        }
      } catch {
        dispatch({ type: 'applyReactionSummary', messageId: item.id, reactions: prevReactions })
        setActionError('Could not update reaction.')
      }
    },
    [liveChat, slug],
  )

  const saveEdit = useCallback(
    async (id: number) => {
      if (!liveChat || !slug || editSaving) return
      const trimmed = editDraft.trim()
      if (!trimmed || trimmed.length > MAX_BODY_CHARS) return
      setEditSaving(true)
      setActionError(null)
      dispatch({ type: 'applyEdit', id, body: trimmed })
      setEditingId(null)
      try {
        const res = await fetch(
          `/api/contest/${encodeURIComponent(slug)}/chat/messages/${encodeURIComponent(String(id))}`,
          {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ body: trimmed }),
          },
        )
        if (!res.ok) throw new Error('Edit failed')
        const data = (await res.json()) as { message?: ChatMessage }
        if (data.message) {
          dispatch({ type: 'commitEdit', message: data.message })
        }
      } catch {
        dispatch({ type: 'rollbackEdit', id })
        setActionError('Could not save edit.')
      } finally {
        setEditSaving(false)
      }
    },
    [liveChat, slug, editSaving, editDraft],
  )

  const deleteMessage = useCallback(
    async (item: ChatItem) => {
      if (!liveChat || !slug || item.status !== 'sent') return
      const prevItems = state.items
      setActionError(null)
      dispatch({ type: 'applyDelete', id: item.id })
      setSheetItem(null)
      setSheetDeleteConfirm(false)
      setHoverDeleteConfirmId(null)
      try {
        const res = await fetch(
          `/api/contest/${encodeURIComponent(slug)}/chat/messages/${encodeURIComponent(String(item.id))}`,
          { method: 'DELETE' },
        )
        if (!res.ok) throw new Error('Delete failed')
      } catch {
        dispatch({ type: 'hydrate', messages: prevItems.filter(m => m.status === 'sent'), firstUnreadId: state.firstUnreadId })
        setActionError('Could not delete message.')
      }
    },
    [liveChat, slug, state.items, state.firstUnreadId],
  )

  const blocks = useMemo(() => groupMessages(state.items), [state.items])
  const unreadIdx = useMemo(() => unreadAnchor(state.items, state.firstUnreadId), [state.items, state.firstUnreadId])
  const unreadItemId = unreadIdx >= 0 ? state.items[unreadIdx]?.id ?? null : null

  // Not joined: single flat notice on #090a0f, no message list, no composer, no API calls.
  if (!me.joined) {
    return (
      <div
        style={{
          background: '#090a0f',
          border: '1px solid #1e2230',
          borderRadius: 8,
          padding: '20px 16px',
          color: '#9ca3af',
          fontSize: 14,
          lineHeight: 1.5,
        }}
      >
        Join {contestName} with an invite code to read and post in the contest chat.
      </div>
    )
  }

  const remainingChars = MAX_BODY_CHARS - draft.length
  const showCounter = remainingChars < 100

  return (
    <section
      aria-label="Contest chat"
      className="flex flex-col"
      style={{
        background: '#090a0f',
        border: '1px solid #1e2230',
        borderRadius: 8,
        height: 'calc(100dvh - 150px)',
        minHeight: 360,
        position: 'relative',
      }}
    >
      {actionError && (
        <div
          role="status"
          className="flex items-center justify-between px-3 py-2"
          style={{
            background: '#11131a',
            borderBottom: '1px solid #1e2230',
            color: '#ef4444',
            fontSize: 12,
          }}
        >
          <span>{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError(null)}
            style={{ background: 'transparent', border: 'none', color: '#9ca3af', cursor: 'pointer', fontSize: 14, padding: '0 4px' }}
            aria-label="Dismiss error"
          >
            &times;
          </button>
        </div>
      )}

      <div
        ref={listRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto px-3 sm:px-4 py-3"
        style={{ overscrollBehavior: 'contain' }}
      >
        {loadingOlder && (
          <div className="mono text-center py-2" style={{ fontSize: 11, color: '#7d8596' }}>
            Loading earlier messages...
          </div>
        )}

        {loadingInitial && (
          <div className="mono text-center py-8" style={{ fontSize: 12, color: '#7d8596' }}>
            Loading chat...
          </div>
        )}

        {!loadingInitial && loadError && (
          <div className="text-center py-8" style={{ fontSize: 13, color: '#ef4444' }}>
            {loadError}
          </div>
        )}

        {!loadingInitial && !loadError && state.items.length === 0 && (
          <div className="py-10 text-center" style={{ fontSize: 14, color: '#7d8596' }}>
            No messages yet. Start the thread for {contestName}.
          </div>
        )}

        {blocks.map((block, bIdx) => {
          const showDayDivider = bIdx === 0 || block.dayKey !== blocks[bIdx - 1].dayKey
          return (
            <Fragment key={`${block.dayKey}-${block.userId}-${block.items[0]?.item.id ?? bIdx}-${block.items[0]?.item.nonce ?? ''}`}>
              {showDayDivider && block.dayLabel && (
                <div className="flex items-center gap-3 my-3" role="separator" aria-label={block.dayLabel}>
                  <span style={{ flex: 1, height: 1, background: '#1e2230' }} />
                  <span className="mono shrink-0" style={{ fontSize: 11, color: '#7d8596' }}>
                    {block.dayLabel}
                  </span>
                  <span style={{ flex: 1, height: 1, background: '#1e2230' }} />
                </div>
              )}

              <div className={bIdx > 0 && !showDayDivider ? 'mt-3' : ''}>
                {block.items.map(({ item, showHeader }) => {
                  const isUnreadAnchor = unreadItemId !== null && item.id === unreadItemId
                  const isAuthor = item.user_id === me.id
                  const canDelete = isAuthor || me.isOrganiser
                  const isPending = item.status === 'pending'
                  const isFailed = item.status === 'failed'
                  const isEditing = editingId === item.id
                  const visibleReactions = item.reactions.filter(r => r.count > 0)
                  const showHoverBar = hoverId === item.id && item.status === 'sent' && !isEditing

                  return (
                    <Fragment key={item.nonce ?? item.id}>
                      {isUnreadAnchor && (
                        <div
                          data-unread-divider="true"
                          className="flex items-center gap-3 my-2.5"
                          role="separator"
                          aria-label="New messages"
                        >
                          <span style={{ flex: 1, height: 1, background: 'rgba(87, 242, 135, 0.45)' }} />
                          <span className="mono shrink-0" style={{ fontSize: 11, color: '#57f287', fontWeight: 600 }}>
                            New
                          </span>
                          <span style={{ flex: 1, height: 1, background: 'rgba(87, 242, 135, 0.45)' }} />
                        </div>
                      )}

                      <div
                        className="relative rounded px-2 py-1 contest-row"
                        style={{ opacity: isPending ? 0.75 : 1 }}
                        onMouseEnter={() => setHoverId(item.id)}
                        onMouseLeave={() => {
                          setHoverId(prev => (prev === item.id ? null : prev))
                          setHoverReactOpenId(prev => (prev === item.id ? null : prev))
                          setHoverDeleteConfirmId(prev => (prev === item.id ? null : prev))
                        }}
                        onTouchStart={e => {
                          if (item.status !== 'sent' || isEditing) return
                          const t = e.touches[0]
                          touchStartRef.current = { x: t.clientX, y: t.clientY }
                          if (touchTimerRef.current) clearTimeout(touchTimerRef.current)
                          touchTimerRef.current = setTimeout(() => {
                            setSheetItem(item)
                            setSheetDeleteConfirm(false)
                          }, LONG_PRESS_MS)
                        }}
                        onTouchMove={e => {
                          if (!touchStartRef.current || !touchTimerRef.current) return
                          const t = e.touches[0]
                          const dx = Math.abs(t.clientX - touchStartRef.current.x)
                          const dy = Math.abs(t.clientY - touchStartRef.current.y)
                          if (dx > 8 || dy > 8) {
                            clearTimeout(touchTimerRef.current)
                            touchTimerRef.current = null
                          }
                        }}
                        onTouchEnd={() => {
                          if (touchTimerRef.current) {
                            clearTimeout(touchTimerRef.current)
                            touchTimerRef.current = null
                          }
                        }}
                        onTouchCancel={() => {
                          if (touchTimerRef.current) {
                            clearTimeout(touchTimerRef.current)
                            touchTimerRef.current = null
                          }
                        }}
                      >
                        {showHeader && (
                          <div className="flex items-baseline gap-2 mb-0.5">
                            <span style={{ fontSize: 13, fontWeight: 700, color: '#f3f4f6' }}>
                              {item.display_name}
                            </span>
                            <span
                              className="mono"
                              style={{ fontSize: 11, color: '#7d8596', fontVariantNumeric: 'tabular-nums' }}
                            >
                              {formatChatTime(item.created_at)}
                            </span>
                            {item.edited_at && (
                              <span className="mono" style={{ fontSize: 11, color: '#7d8596' }}>
                                edited
                              </span>
                            )}
                          </div>
                        )}

                        {isEditing ? (
                          <div className="my-1">
                            <textarea
                              value={editDraft}
                              onChange={e => setEditDraft(e.target.value.slice(0, MAX_BODY_CHARS))}
                              rows={2}
                              maxLength={MAX_BODY_CHARS}
                              className="w-full rounded px-2.5 py-1.5"
                              style={{
                                background: '#11131a',
                                border: '1px solid #1e2230',
                                color: '#f3f4f6',
                                fontSize: 15,
                                lineHeight: 1.4,
                                resize: 'vertical',
                              }}
                            />
                            <div className="flex items-center gap-2 mt-1.5">
                              <button
                                type="button"
                                disabled={editSaving || !editDraft.trim()}
                                onClick={() => void saveEdit(item.id)}
                                className="contest-chip px-3 py-1 rounded"
                                style={{
                                  background: '#57f287',
                                  color: '#090a0f',
                                  fontSize: 12,
                                  fontWeight: 700,
                                  border: 'none',
                                }}
                              >
                                Save
                              </button>
                              <button
                                type="button"
                                onClick={() => setEditingId(null)}
                                className="contest-chip px-3 py-1 rounded"
                                style={{
                                  background: '#11131a',
                                  color: '#9ca3af',
                                  fontSize: 12,
                                  border: '1px solid #1e2230',
                                }}
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div
                            style={{
                              fontSize: 15,
                              lineHeight: 1.4,
                              color: '#f3f4f6',
                              whiteSpace: 'pre-wrap',
                              wordBreak: 'break-word',
                            }}
                          >
                            {linkify(item.body).map((seg, idx) =>
                              seg.type === 'link' ? (
                                <a
                                  key={idx}
                                  href={seg.href}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  style={{ color: '#57f287', textDecoration: 'underline' }}
                                >
                                  {seg.value}
                                </a>
                              ) : (
                                <Fragment key={idx}>{seg.value}</Fragment>
                              ),
                            )}
                            {!showHeader && item.edited_at && (
                              <span className="mono ml-1.5" style={{ fontSize: 11, color: '#7d8596' }}>
                                edited
                              </span>
                            )}
                          </div>
                        )}

                        {isFailed && item.nonce && (
                          <div className="flex items-center gap-3 mt-1" style={{ fontSize: 12, color: '#ef4444' }}>
                            <span>Failed to send</span>
                            <button
                              type="button"
                              onClick={() => void sendMessage(item.body, item.nonce)}
                              style={{ background: 'transparent', border: 'none', color: '#ef4444', fontWeight: 700, cursor: 'pointer', padding: 0 }}
                            >
                              Retry
                            </button>
                            <button
                              type="button"
                              onClick={() => dispatch({ type: 'removeByNonce', nonce: item.nonce! })}
                              style={{ background: 'transparent', border: 'none', color: '#ef4444', cursor: 'pointer', padding: 0 }}
                            >
                              Delete
                            </button>
                          </div>
                        )}

                        {visibleReactions.length > 0 && (
                          <div className="flex flex-wrap gap-1.5 mt-1.5">
                            {visibleReactions.map(r => (
                              <button
                                key={r.emoji}
                                type="button"
                                onClick={() => void toggleReaction(item, r.emoji)}
                                className="contest-chip inline-flex items-center gap-1 px-2 py-0.5 rounded"
                                style={{
                                  background: '#11131a',
                                  border: r.viewer_reacted ? '1px solid rgba(87,242,135,0.45)' : '1px solid #1e2230',
                                  fontSize: 12,
                                  lineHeight: 1.3,
                                }}
                              >
                                <span>{r.emoji}</span>
                                <span
                                  className="mono"
                                  style={{
                                    fontSize: 11,
                                    fontVariantNumeric: 'tabular-nums',
                                    color: r.viewer_reacted ? '#57f287' : '#9ca3af',
                                  }}
                                >
                                  {r.count}
                                </span>
                              </button>
                            ))}
                          </div>
                        )}

                        {showHoverBar && (
                          <div
                            className="hidden lg:flex items-center gap-1 px-1.5 py-0.5 rounded"
                            style={{
                              position: 'absolute',
                              top: 2,
                              right: 6,
                              background: '#11131a',
                              border: '1px solid #1e2230',
                              zIndex: 15,
                            }}
                          >
                            {hoverReactOpenId === item.id ? (
                              <div className="flex items-center gap-0.5">
                                {REACTION_EMOJIS.map(emoji => (
                                  <button
                                    key={emoji}
                                    type="button"
                                    onClick={() => {
                                      setHoverReactOpenId(null)
                                      void toggleReaction(item, emoji)
                                    }}
                                    className="contest-tab px-1 py-0.5 rounded"
                                    style={{ background: 'transparent', border: 'none', fontSize: 14 }}
                                    aria-label={`React ${emoji}`}
                                  >
                                    {emoji}
                                  </button>
                                ))}
                              </div>
                            ) : (
                              <button
                                type="button"
                                onClick={() => setHoverReactOpenId(item.id)}
                                className="contest-tab px-1.5 py-0.5 rounded"
                                style={{ background: 'transparent', border: 'none', color: '#9ca3af', fontSize: 12 }}
                              >
                                React
                              </button>
                            )}
                            {isAuthor && (
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingId(item.id)
                                  setEditDraft(item.body)
                                }}
                                className="contest-tab px-1.5 py-0.5 rounded"
                                style={{ background: 'transparent', border: 'none', color: '#9ca3af', fontSize: 12 }}
                              >
                                Edit
                              </button>
                            )}
                            {canDelete && (
                              <button
                                type="button"
                                onClick={() => {
                                  if (hoverDeleteConfirmId === item.id) {
                                    void deleteMessage(item)
                                  } else {
                                    setHoverDeleteConfirmId(item.id)
                                  }
                                }}
                                className="contest-tab px-1.5 py-0.5 rounded"
                                style={{
                                  background: 'transparent',
                                  border: 'none',
                                  color: hoverDeleteConfirmId === item.id ? '#ef4444' : '#9ca3af',
                                  fontSize: 12,
                                }}
                              >
                                {hoverDeleteConfirmId === item.id ? 'Tap to confirm' : 'Delete'}
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    </Fragment>
                  )
                })}
              </div>
            </Fragment>
          )
        })}
      </div>

      {showNewPill && (
        <div className="flex justify-center pb-1.5" style={{ pointerEvents: 'none' }}>
          <button
            type="button"
            onClick={scrollToBottom}
            className="contest-chip px-3 py-1 rounded-full"
            style={{
              pointerEvents: 'auto',
              background: '#11131a',
              border: '1px solid #57f287',
              color: '#57f287',
              fontSize: 12,
              fontWeight: 600,
            }}
          >
            New messages &darr;
          </button>
        </div>
      )}

      <div
        className="sticky bottom-0 px-3 py-2"
        style={{
          background: '#11131a',
          borderTop: '1px solid #1e2230',
          paddingBottom: 'max(8px, env(safe-area-inset-bottom))',
          borderBottomLeftRadius: 8,
          borderBottomRightRadius: 8,
        }}
      >
        <div className="flex items-end gap-2">
          <div className="flex-1 min-w-0 relative">
            <textarea
              ref={composerRef}
              value={draft}
              onChange={e => setDraft(e.target.value.slice(0, MAX_BODY_CHARS))}
              onKeyDown={handleComposerKeyDown}
              onFocus={() => onComposerFocusChange?.(true)}
              onBlur={() => onComposerFocusChange?.(false)}
              placeholder={`Message ${contestName}...`}
              rows={1}
              aria-label="Message composer"
              className="w-full rounded px-3 py-2"
              style={{
                background: '#090a0f',
                border: '1px solid #1e2230',
                color: '#f3f4f6',
                fontSize: 16,
                lineHeight: 1.4,
                resize: 'none',
                overflowY: 'auto',
                display: 'block',
              }}
            />
            {showCounter && (
              <span
                className="mono"
                style={{
                  position: 'absolute',
                  right: 8,
                  bottom: 4,
                  fontSize: 10,
                  color: remainingChars <= 20 ? '#ef4444' : '#7d8596',
                  pointerEvents: 'none',
                }}
              >
                {remainingChars}
              </span>
            )}
          </div>
          <button
            type="button"
            onClick={() => void sendMessage(draft)}
            disabled={!draft.trim()}
            aria-label="Send message"
            className="shrink-0 inline-flex items-center justify-center rounded"
            style={{
              width: 44,
              height: 44,
              background: '#57f287',
              color: '#090a0f',
              border: 'none',
              opacity: draft.trim() ? 1 : 0.4,
              cursor: draft.trim() ? 'pointer' : 'default',
            }}
          >
            <svg width={18} height={18} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <line x1={12} y1={19} x2={12} y2={5} />
              <polyline points="5 12 12 5 19 12" />
            </svg>
          </button>
        </div>
      </div>

      {sheetItem && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Message actions"
          onClick={() => {
            setSheetItem(null)
            setSheetDeleteConfirm(false)
          }}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0, 0, 0, 0.55)',
            zIndex: 60,
            display: 'flex',
            alignItems: 'flex-end',
          }}
        >
          <div
            onClick={e => e.stopPropagation()}
            className="w-full"
            style={{
              background: '#11131a',
              borderTop: '1px solid #1e2230',
              borderTopLeftRadius: 12,
              borderTopRightRadius: 12,
              padding: '12px 16px',
              paddingBottom: 'max(16px, env(safe-area-inset-bottom))',
            }}
          >
            <div className="flex items-center justify-between gap-1 pb-3 mb-2" style={{ borderBottom: '1px solid #1e2230' }}>
              {REACTION_EMOJIS.map(emoji => (
                <button
                  key={emoji}
                  type="button"
                  onClick={() => {
                    const target = sheetItem
                    setSheetItem(null)
                    void toggleReaction(target, emoji)
                  }}
                  style={{
                    minWidth: 36,
                    minHeight: 40,
                    background: 'transparent',
                    border: 'none',
                    fontSize: 20,
                    cursor: 'pointer',
                  }}
                  aria-label={`React ${emoji}`}
                >
                  {emoji}
                </button>
              ))}
            </div>

            <div className="flex flex-col gap-1">
              <button
                type="button"
                onClick={() => {
                  copyToClipboard(sheetItem.body)
                  setSheetItem(null)
                }}
                className="text-left px-2 py-2.5 rounded"
                style={{ background: 'transparent', border: 'none', color: '#f3f4f6', fontSize: 15, cursor: 'pointer' }}
              >
                Copy
              </button>

              {sheetItem.user_id === me.id && (
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(sheetItem.id)
                    setEditDraft(sheetItem.body)
                    setSheetItem(null)
                  }}
                  className="text-left px-2 py-2.5 rounded"
                  style={{ background: 'transparent', border: 'none', color: '#f3f4f6', fontSize: 15, cursor: 'pointer' }}
                >
                  Edit
                </button>
              )}

              {(sheetItem.user_id === me.id || me.isOrganiser) && (
                <button
                  type="button"
                  onClick={() => {
                    if (sheetDeleteConfirm) {
                      void deleteMessage(sheetItem)
                    } else {
                      setSheetDeleteConfirm(true)
                    }
                  }}
                  className="text-left px-2 py-2.5 rounded"
                  style={{ background: 'transparent', border: 'none', color: '#ef4444', fontSize: 15, fontWeight: 600, cursor: 'pointer' }}
                >
                  {sheetDeleteConfirm ? 'Tap to confirm' : 'Delete'}
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
