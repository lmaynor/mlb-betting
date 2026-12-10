import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import {
  chatReducer,
  dayKeyET,
  dayLabelET,
  groupMessages,
  initialChatState,
  linkify,
  REACTION_EMOJIS,
  unreadAnchor,
  type ChatItem,
  type ChatMessage,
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
