import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import {
  chatReducer,
  createChatPoller,
  dayKeyET,
  dayLabelET,
  groupMessages,
  initialChatState,
  linkify,
  REACTION_EMOJIS,
  toBackendIso,
  unreadAnchor,
  type ChatItem,
  type ChatMessage,
  type ChatPollPage,
} from './chat'

const mkMsg = (id: number, overrides: Partial<ChatMessage> = {}): ChatMessage => ({
  id,
  user_id: 'u1',
  display_name: 'Alice',
  body: `Message ${id}`,
  created_at: '2026-12-12T20:00:00Z',
  edited_at: null,
  reactions: [],
  ...overrides,
})

const mkItem = (id: number, overrides: Partial<ChatItem> = {}): ChatItem => ({
  ...mkMsg(id, overrides),
  status: 'sent',
  ...overrides,
})

describe('REACTION_EMOJIS', () => {
  it('matches the exact 8-emoji set', () => {
    assert.deepEqual([...REACTION_EMOJIS], ['🔥', '💀', '😂', '👍', '👎', '👀', '🫡', '💰'])
  })
})

describe('groupMessages', () => {
  it('collapses consecutive messages from the same user within 5 minutes', () => {
    const items = [
      mkItem(1, { user_id: 'u1', created_at: '2026-12-12T20:00:00Z' }),
      mkItem(2, { user_id: 'u1', created_at: '2026-12-12T20:03:00Z' }),
      mkItem(3, { user_id: 'u1', created_at: '2026-12-12T20:05:00Z' }),
    ]
    const blocks = groupMessages(items)
    assert.equal(blocks.length, 1)
    assert.deepEqual(
      blocks[0].items.map(e => ({ id: e.item.id, showHeader: e.showHeader })),
      [
        { id: 1, showHeader: true },
        { id: 2, showHeader: false },
        { id: 3, showHeader: false },
      ],
    )
  })

  it('starts a new block when gap exceeds 5 minutes or user changes', () => {
    const items = [
      mkItem(1, { user_id: 'u1', created_at: '2026-12-12T20:00:00Z' }),
      mkItem(2, { user_id: 'u1', created_at: '2026-12-12T20:05:01Z' }),
      mkItem(3, { user_id: 'u2', created_at: '2026-12-12T20:06:00Z' }),
    ]
    const blocks = groupMessages(items)
    assert.equal(blocks.length, 3)
    assert.equal(blocks[0].items[0].showHeader, true)
    assert.equal(blocks[1].items[0].showHeader, true)
    assert.equal(blocks[2].items[0].showHeader, true)
  })

  it('starts a new block across an America/New_York day boundary even within 5 minutes', () => {
    // 2026-12-13T04:59:00Z is 23:59 ET on Dec 12; 2026-12-13T05:01:00Z is 00:01 ET on Dec 13
    const items = [
      mkItem(1, { user_id: 'u1', created_at: '2026-12-13T04:59:00Z' }),
      mkItem(2, { user_id: 'u1', created_at: '2026-12-13T05:01:00Z' }),
    ]
    assert.equal(dayKeyET(items[0].created_at), '2026-12-12')
    assert.equal(dayKeyET(items[1].created_at), '2026-12-13')
    assert.equal(dayLabelET(items[0].created_at), 'Sat, Dec 12')
    const blocks = groupMessages(items)
    assert.equal(blocks.length, 2)
    assert.equal(blocks[0].dayKey, '2026-12-12')
    assert.equal(blocks[1].dayKey, '2026-12-13')
  })
})

describe('chatReducer', () => {
  it('optimisticSend then ackSend replaces by nonce without duplicating', () => {
    let state = chatReducer(initialChatState(), {
      type: 'hydrate',
      messages: [mkMsg(1)],
    })
    state = chatReducer(state, {
      type: 'optimisticSend',
      nonce: 'n-1',
      userId: 'u1',
      displayName: 'Alice',
      body: 'Hello!',
    })
    assert.equal(state.items.length, 2)
    assert.equal(state.items[1].status, 'pending')
    assert.equal(state.items[1].nonce, 'n-1')

    state = chatReducer(state, {
      type: 'ackSend',
      nonce: 'n-1',
      message: mkMsg(2, { body: 'Hello!' }),
    })
    assert.equal(state.items.length, 2)
    assert.equal(state.items[1].id, 2)
    assert.equal(state.items[1].status, 'sent')
    assert.equal(state.items[1].nonce, undefined)
  })

  it('failSend marks pending item failed', () => {
    let state = chatReducer(initialChatState(), {
      type: 'optimisticSend',
      nonce: 'n-fail',
      userId: 'u1',
      displayName: 'Alice',
      body: 'Retry me',
    })
    state = chatReducer(state, { type: 'failSend', nonce: 'n-fail' })
    assert.equal(state.items.length, 1)
    assert.equal(state.items[0].status, 'failed')
  })

  it('applyEvent message.created dedupes by id', () => {
    let state = chatReducer(initialChatState(), {
      type: 'hydrate',
      messages: [mkMsg(10)],
    })
    state = chatReducer(state, {
      type: 'applyEvent',
      event: { type: 'message.created', message: mkMsg(10) },
    })
    assert.equal(state.items.length, 1)

    state = chatReducer(state, {
      type: 'applyEvent',
      event: { type: 'message.created', message: mkMsg(11) },
    })
    assert.equal(state.items.length, 2)
    assert.equal(state.items[1].id, 11)
  })

  it('replaces reaction summary via applyReactionSummary and reaction.toggled event', () => {
    let state = chatReducer(initialChatState(), {
      type: 'hydrate',
      messages: [mkMsg(1)],
    })
    const reactions = [{ emoji: '🔥', count: 2, viewer_reacted: true }]
    state = chatReducer(state, { type: 'applyReactionSummary', messageId: 1, reactions })
    assert.deepEqual(state.items[0].reactions, reactions)

    const nextReactions = [{ emoji: '🔥', count: 1, viewer_reacted: false }]
    state = chatReducer(state, {
      type: 'applyEvent',
      event: { type: 'reaction.toggled', message_id: 1, reactions: nextReactions },
    })
    assert.deepEqual(state.items[0].reactions, nextReactions)
  })

  it('prependPage dedupes by id', () => {
    let state = chatReducer(initialChatState(), {
      type: 'hydrate',
      messages: [mkMsg(3), mkMsg(4)],
    })
    state = chatReducer(state, {
      type: 'prependPage',
      messages: [mkMsg(1), mkMsg(2), mkMsg(3)],
    })
    assert.deepEqual(state.items.map(m => m.id), [1, 2, 3, 4])
  })
})

describe('linkify', () => {
  it('splits plain https URLs while preserving surrounding text', () => {
    assert.deepEqual(linkify('check https://beezy.fyi/contest out!'), [
      { type: 'text', value: 'check ' },
      { type: 'link', value: 'https://beezy.fyi/contest', href: 'https://beezy.fyi/contest' },
      { type: 'text', value: ' out!' },
    ])
  })

  it('strips trailing sentence punctuation from https URLs', () => {
    assert.deepEqual(linkify('See https://example.com/a?b=1.'), [
      { type: 'text', value: 'See ' },
      { type: 'link', value: 'https://example.com/a?b=1', href: 'https://example.com/a?b=1' },
      { type: 'text', value: '.' },
    ])
  })
})

describe('unreadAnchor', () => {
  it('returns the index of firstUnreadId or -1', () => {
    const items = [mkItem(10), mkItem(11), mkItem(12)]
    assert.equal(unreadAnchor(items, 11), 1)
    assert.equal(unreadAnchor(items, 99), -1)
    assert.equal(unreadAnchor(items, null), -1)
  })
})

describe('chatReducer applyChanged', () => {
  it('replaces edited messages, removes deleted ones, and ignores unknown ids', () => {
    let state = chatReducer(initialChatState(), {
      type: 'hydrate',
      messages: [mkMsg(1), mkMsg(2), mkMsg(3)],
    })
    state = chatReducer(state, {
      type: 'applyChanged',
      messages: [
        mkMsg(1, { body: 'Edited 1', edited_at: '2026-12-12T20:05:00+00:00' }),
        mkMsg(2, { body: '', deleted: true }),
        mkMsg(999, { body: 'Ghost' }),
      ],
    })
    assert.deepEqual(state.items.map(m => m.id), [1, 3])
    assert.equal(state.items[0].body, 'Edited 1')
    assert.equal(state.items[0].edited_at, '2026-12-12T20:05:00+00:00')
    assert.equal(state.items[0].status, 'sent')
  })
})

describe('toBackendIso', () => {
  it('formats UTC epoch ms with seconds precision and +00:00 suffix', () => {
    const ms = Date.parse('2026-12-12T20:05:09.789Z')
    assert.equal(toBackendIso(ms), '2026-12-12T20:05:09+00:00')
  })
})

interface FakeTimers {
  now: number
  setTimeoutFn: (cb: () => void, ms: number) => ReturnType<typeof setTimeout>
  clearTimeoutFn: (h: ReturnType<typeof setTimeout>) => void
  advanceBy: (ms: number) => Promise<void>
  pendingCount: () => number
}

function makeFakeTimers(): FakeTimers {
  let nextId = 1
  const queue = new Map<number, { at: number; cb: () => void }>()
  const timers: FakeTimers = {
    now: 0,
    setTimeoutFn(cb, ms) {
      const id = nextId++
      queue.set(id, { at: timers.now + ms, cb })
      return id as unknown as ReturnType<typeof setTimeout>
    },
    clearTimeoutFn(h) {
      queue.delete(h as unknown as number)
    },
    async advanceBy(ms) {
      const target = timers.now + ms
      while (true) {
        let earliestId: number | null = null
        let earliestAt = Infinity
        for (const [id, entry] of queue.entries()) {
          if (entry.at <= target && entry.at < earliestAt) {
            earliestAt = entry.at
            earliestId = id
          }
        }
        if (earliestId === null) break
        const entry = queue.get(earliestId)!
        queue.delete(earliestId)
        timers.now = entry.at
        entry.cb()
        await flushMicrotasks()
      }
      timers.now = target
    },
    pendingCount() {
      return queue.size
    },
  }
  return timers
}

async function flushMicrotasks(): Promise<void> {
  for (let i = 0; i < 6; i++) {
    await Promise.resolve()
  }
}

describe('createChatPoller', () => {
  it('start schedules polls at the interval while visible', async () => {
    const timers = makeFakeTimers()
    const pages: ChatPollPage[] = []
    let fetchCount = 0
    const poller = createChatPoller({
      intervalMs: 2750,
      isVisible: () => true,
      setTimeoutFn: timers.setTimeoutFn,
      clearTimeoutFn: timers.clearTimeoutFn,
      fetchPage: async () => {
        fetchCount++
        return { messages: [], changed: [], server_time: `t${fetchCount}` }
      },
      onPage: page => pages.push(page),
    })

    poller.start()
    poller.start() // idempotent
    assert.equal(fetchCount, 0)

    await timers.advanceBy(2749)
    assert.equal(fetchCount, 0)

    await timers.advanceBy(1)
    assert.equal(fetchCount, 1)
    assert.equal(pages.length, 1)

    await timers.advanceBy(2750)
    assert.equal(fetchCount, 2)
    assert.equal(pages.length, 2)

    poller.stop()
  })

  it('skips when not visible, aborts on suspend(), and fetches immediately on resume()', async () => {
    const timers = makeFakeTimers()
    let visible = false
    const signals: AbortSignal[] = []
    const resolvers: Array<(p: ChatPollPage) => void> = []

    const poller = createChatPoller({
      intervalMs: 2750,
      isVisible: () => visible,
      setTimeoutFn: timers.setTimeoutFn,
      clearTimeoutFn: timers.clearTimeoutFn,
      fetchPage: signal => {
        signals.push(signal)
        return new Promise<ChatPollPage>(resolve => resolvers.push(resolve))
      },
      onPage: () => {},
    })

    poller.start()
    await timers.advanceBy(2750)
    assert.equal(signals.length, 0)
    assert.equal(timers.pendingCount(), 0)

    visible = true
    poller.resume()
    await flushMicrotasks()
    assert.equal(signals.length, 1)
    assert.equal(signals[0].aborted, false)

    poller.suspend()
    assert.equal(signals[0].aborted, true)
    assert.equal(timers.pendingCount(), 0)

    // Resolving the aborted fetch does not schedule anything
    resolvers[0]({ messages: [], changed: [], server_time: 't0' })
    await flushMicrotasks()
    assert.equal(timers.pendingCount(), 0)

    poller.resume()
    await flushMicrotasks()
    assert.equal(signals.length, 2)
    resolvers[1]({ messages: [], changed: [], server_time: 't1' })
    await flushMicrotasks()
    assert.equal(timers.pendingCount(), 1)

    poller.stop()
  })

  it('never overlaps fetches and schedules next poll only after settle', async () => {
    const timers = makeFakeTimers()
    let fetchCount = 0
    let resolveFetch!: (p: ChatPollPage) => void
    const poller = createChatPoller({
      intervalMs: 2750,
      isVisible: () => true,
      setTimeoutFn: timers.setTimeoutFn,
      clearTimeoutFn: timers.clearTimeoutFn,
      fetchPage: () => {
        fetchCount++
        return new Promise<ChatPollPage>(resolve => {
          resolveFetch = resolve
        })
      },
      onPage: () => {},
    })

    poller.start()
    await timers.advanceBy(2750)
    assert.equal(fetchCount, 1)

    // Advancing far while fetch is pending produces no second fetch
    await timers.advanceBy(30000)
    poller.poke()
    assert.equal(fetchCount, 1)

    // Resolve the fetch -> next poll is intervalMs AFTER settle
    resolveFetch({ messages: [], changed: [], server_time: 't1' })
    await flushMicrotasks()
    await timers.advanceBy(2749)
    assert.equal(fetchCount, 1)
    await timers.advanceBy(1)
    assert.equal(fetchCount, 2)

    poller.stop()
  })

  it('stop() aborts in-flight fetch and prevents all further fetches', async () => {
    const timers = makeFakeTimers()
    const signals: AbortSignal[] = []
    const poller = createChatPoller({
      intervalMs: 2750,
      isVisible: () => true,
      setTimeoutFn: timers.setTimeoutFn,
      clearTimeoutFn: timers.clearTimeoutFn,
      fetchPage: signal => {
        signals.push(signal)
        return new Promise<ChatPollPage>(() => {})
      },
      onPage: () => {},
    })

    poller.start()
    await timers.advanceBy(2750)
    assert.equal(signals.length, 1)

    poller.stop()
    assert.equal(signals[0].aborted, true)
    poller.poke()
    poller.resume()
    poller.start()
    await timers.advanceBy(10000)
    assert.equal(signals.length, 1)
  })

  it('a rejected fetch still schedules the next poll', async () => {
    const timers = makeFakeTimers()
    let fetchCount = 0
    let onPageCount = 0
    const poller = createChatPoller({
      intervalMs: 2750,
      isVisible: () => true,
      setTimeoutFn: timers.setTimeoutFn,
      clearTimeoutFn: timers.clearTimeoutFn,
      fetchPage: async () => {
        fetchCount++
        if (fetchCount === 1) throw new Error('network boom')
        return { messages: [], changed: [], server_time: 't2' }
      },
      onPage: () => {
        onPageCount++
      },
    })

    poller.start()
    await timers.advanceBy(2750)
    assert.equal(fetchCount, 1)
    assert.equal(onPageCount, 0)

    await timers.advanceBy(2750)
    assert.equal(fetchCount, 2)
    assert.equal(onPageCount, 1)

    poller.stop()
  })
})
