'use client'

/** Callback ref: an <img> server-rendered with a dead URL fails before React hydrates, so onError never fires; catch it on mount. */
export const failedOnMount = (set: (v: boolean) => void) => (el: HTMLImageElement | null) => {
  if (el && el.complete && el.naturalWidth === 0) set(true)
}
