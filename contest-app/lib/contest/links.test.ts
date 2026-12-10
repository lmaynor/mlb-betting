import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { contestSignInHref, contestSignUpHref, contestWaitlistHref } from '../clerk-config'
import { CLERK_BROWSER_JS_URL, warmAuthAssets } from '../auth-warm'

describe('contest clerk-config links', () => {
  it('contestSignInHref points to local /auth/start?mode=signin and carries invite when provided', () => {
    assert.equal(contestSignInHref(), '/auth/start?mode=signin')
    assert.equal(contestSignInHref('BAKLA'), '/auth/start?mode=signin&invite=BAKLA')
  })

  it('contestSignUpHref points to local /auth/start?mode=signup', () => {
    assert.equal(contestSignUpHref(), '/auth/start?mode=signup')
  })

  it('contestWaitlistHref still points to /signup on beezy.fyi', () => {
    assert.equal(contestWaitlistHref(), 'https://beezy.fyi/signup')
  })

  it('app/layout.tsx includes rel="preconnect" hints for beezy, accounts, and clerk origins', () => {
    const layoutSource = readFileSync(resolve(__dirname, '../../app/layout.tsx'), 'utf8')
    for (const origin of ['https://beezy.fyi', 'https://accounts.beezy.fyi', 'https://clerk.beezy.fyi']) {
      assert.match(layoutSource, new RegExp(`<link[^>]*rel="preconnect"[^>]*href="${origin.replace(/\./g, '\\.')}"`))
    }
  })

  it('warmAuthAssets no-ops on the server and preloads ClerkJS once on the client', () => {
    assert.doesNotThrow(() => warmAuthAssets())

    const appended: Array<{ rel: string; as: string; href: string }> = []
    const g = globalThis as unknown as {
      window?: Record<string, unknown>
      document?: {
        head: {
          querySelector: (sel: string) => null
          appendChild: (node: { rel: string; as: string; href: string }) => void
        }
        createElement: (tag: string) => { rel: string; as: string; href: string }
      }
    }
    const prevWindow = g.window
    const prevDocument = g.document

    g.window = {}
    g.document = {
      head: {
        querySelector: () => null,
        appendChild: node => {
          appended.push(node)
        },
      },
      createElement: tag => {
        assert.equal(tag, 'link')
        return { rel: '', as: '', href: '' }
      },
    }

    try {
      warmAuthAssets()
      warmAuthAssets()
      assert.equal(appended.length, 1)
      assert.deepEqual(appended[0], {
        rel: 'preload',
        as: 'script',
        href: CLERK_BROWSER_JS_URL,
      })
      assert.equal(g.window.__beezyAuthWarmed, true)
    } finally {
      if (prevWindow === undefined) delete g.window
      else g.window = prevWindow
      if (prevDocument === undefined) delete g.document
      else g.document = prevDocument
    }
  })
})
