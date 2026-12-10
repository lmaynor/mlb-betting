export interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed'; platform: string }>
}

export type InstallPlatform = 'chromium' | 'ios' | 'macos_safari' | 'other'

export interface StandaloneProbe {
  matchMedia?: (query: string) => { matches: boolean }
  navigator?: { standalone?: boolean }
}

export function isStandaloneMode(win?: StandaloneProbe | null): boolean {
  if (!win) return false
  if (win.matchMedia?.('(display-mode: standalone)')?.matches) return true
  if (win.navigator?.standalone === true) return true
  return false
}

export function detectInstallPlatform(ua: string, hasDeferredPrompt: boolean, maxTouchPoints = 0): InstallPlatform {
  if (hasDeferredPrompt) return 'chromium'
  if (/iphone|ipad|ipod/i.test(ua)) return 'ios'
  if (/macintosh/i.test(ua) && maxTouchPoints > 1) return 'ios'
  if (/macintosh/i.test(ua) && /safari/i.test(ua) && !/chrome|chromium|edg/i.test(ua)) return 'macos_safari'
  return 'other'
}

export function installSteps(platform: InstallPlatform): string[] {
  switch (platform) {
    case 'ios':
      return [
        'Tap the Share button in your Safari toolbar.',
        'Scroll down and tap "Add to Home Screen".',
        'Open Beezy from your home screen for the full-screen app.',
      ]
    case 'macos_safari':
      return [
        'Click File (or the Share button) in the Safari menu bar.',
        'Select "Add to Dock...".',
        'Open Beezy from your Dock for a dedicated window.',
      ]
    default:
      return [
        'Open your browser menu.',
        'Select "Install Beezy" or "Add to Home Screen".',
        'Open Beezy from your home screen or app drawer.',
      ]
  }
}

export function shouldShowInstallStep(input: { standalone: boolean; installed: boolean }): boolean {
  return !input.standalone && !input.installed
}

export function shouldShowInstallIcon(input: { standalone: boolean; installed: boolean }): boolean {
  return !input.standalone && !input.installed
}
