import { describe, it } from 'node:test'
import * as assert from 'node:assert/strict'
import {
  detectInstallPlatform,
  installSteps,
  isStandaloneMode,
  shouldShowInstallIcon,
  shouldShowInstallStep,
} from './install'

describe('install', () => {
  it('isStandaloneMode handles undefined/null, matchMedia, navigator.standalone, and browser mode', () => {
    assert.equal(isStandaloneMode(undefined), false)
    assert.equal(isStandaloneMode(null), false)
    assert.equal(
      isStandaloneMode({ matchMedia: (q) => ({ matches: q === '(display-mode: standalone)' }) }),
      true,
    )
    assert.equal(isStandaloneMode({ navigator: { standalone: true } }), true)
    assert.equal(
      isStandaloneMode({ matchMedia: () => ({ matches: false }), navigator: { standalone: false } }),
      false,
    )
  })

  it('detectInstallPlatform classifies deferred prompt, iOS, iPadOS, macOS Safari, and others', () => {
    const iosUa = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    const macSafariUa = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15'
    const macChromeUa = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    const androidChromeUa = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'

    assert.equal(detectInstallPlatform(iosUa, true), 'chromium')
    assert.equal(detectInstallPlatform(iosUa, false), 'ios')
    assert.equal(detectInstallPlatform(macSafariUa, false, 27), 'ios')
    assert.equal(detectInstallPlatform(macSafariUa, false, 0), 'macos_safari')
    assert.equal(detectInstallPlatform(macChromeUa, false, 0), 'other')
    assert.equal(detectInstallPlatform(androidChromeUa, false, 5), 'other')
  })

  it('installSteps returns platform-specific 3-step instructions', () => {
    const ios = installSteps('ios')
    assert.equal(ios.length, 3)
    assert.ok(ios[0].includes('Share'))
    assert.ok(ios[1].includes('Add to Home Screen'))

    const mac = installSteps('macos_safari')
    assert.equal(mac.length, 3)
    assert.ok(mac[1].includes('Add to Dock'))

    assert.equal(installSteps('chromium').length, 3)
    assert.equal(installSteps('other').length, 3)
  })

  it('shouldShowInstallStep and shouldShowInstallIcon hide when standalone or installed', () => {
    assert.equal(shouldShowInstallStep({ standalone: true, installed: false }), false)
    assert.equal(shouldShowInstallStep({ standalone: false, installed: true }), false)
    assert.equal(shouldShowInstallStep({ standalone: false, installed: false }), true)

    assert.equal(shouldShowInstallIcon({ standalone: true, installed: false }), false)
    assert.equal(shouldShowInstallIcon({ standalone: false, installed: true }), false)
    assert.equal(shouldShowInstallIcon({ standalone: false, installed: false }), true)
  })
})
