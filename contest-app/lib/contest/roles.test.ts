import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { lookupContestRoles } from './roles'
import type { ClerkUsers } from './access'

function clerkReturning(privateMetadata: unknown, seen: string[] = []): () => Promise<ClerkUsers> {
  return async () => ({
    users: {
      getUser: async (id: string) => {
        seen.push(id)
        return { privateMetadata }
      },
      updateUserMetadata: async () => {
        throw new Error('the callback must never write metadata')
      },
    },
  })
}

describe('lookupContestRoles', () => {
  it('returns the organiser and participant roles stored in Clerk private metadata', async () => {
    const seen: string[] = []
    const r = await lookupContestRoles(
      clerkReturning({ contest: { roles: { march: 'admin', bowl: 'participant' } }, tier: 'pro' }, seen),
      'user_123',
    )
    assert.deepEqual(r, { roles: { march: 'admin', bowl: 'participant' }, ok: true })
    assert.deepEqual(seen, ['user_123'])
  })

  it('drops unknown role values and tolerates missing or malformed metadata', async () => {
    const bad = await lookupContestRoles(clerkReturning({ contest: { roles: { march: 'owner', bowl: 'admin' } } }), 'u')
    assert.deepEqual(bad, { roles: { bowl: 'admin' }, ok: true })
    for (const meta of [undefined, null, {}, { contest: null }, { contest: { roles: 'admin' } }]) {
      assert.deepEqual(await lookupContestRoles(clerkReturning(meta), 'u'), { roles: {}, ok: true })
    }
  })

  it('degrades to no roles with ok=false when Clerk rejects', async () => {
    const r = await lookupContestRoles(async () => {
      throw new Error('CLERK_SECRET_KEY missing')
    }, 'u')
    assert.deepEqual(r, { roles: {}, ok: false })

    const r2 = await lookupContestRoles(async () => ({
      users: {
        getUser: async () => {
          throw new Error('500')
        },
        updateUserMetadata: async () => undefined,
      },
    }), 'u')
    assert.deepEqual(r2, { roles: {}, ok: false })
  })

  it('does not hang sign-in when Clerk is slow', async () => {
    const started = Date.now()
    const r = await lookupContestRoles(async () => ({
      users: {
        getUser: () => new Promise(() => {}),
        updateUserMetadata: async () => undefined,
      },
    }), 'u', 30)
    assert.deepEqual(r, { roles: {}, ok: false })
    assert.ok(Date.now() - started < 1000)
  })
})
