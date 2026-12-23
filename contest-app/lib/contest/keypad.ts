import { parseDollars } from './odds'

export type KeypadKey = '0' | '1' | '2' | '3' | '4' | '5' | '6' | '7' | '8' | '9' | 'backspace' | 'clear'

export function centsToStakeInput(cents: number): string {
  return String(Math.floor(cents / 100))
}

export function keypadPress(raw: string, key: KeypadKey, freshEntry = false): string {
  if (key === 'clear') return ''
  if (key === 'backspace') return freshEntry ? '' : raw.length > 0 ? raw.slice(0, -1) : ''
  // Fresh entry: the box still holds a value the player never typed (the pre-filled
  // default stake). The first digit replaces it, exactly like the lone-'0' collapse
  // below; appending would silently grow the pre-fill (default "50" + "4" = "504").
  if (freshEntry || raw === '0') return key
  if (raw.length >= 6) return raw
  return `${raw}${key}`
}

export function keypadQuickAdd(raw: string, addCents: number): string {
  return centsToStakeInput((parseDollars(raw) ?? 0) + addCents)
}

export function keypadMax(balanceCents: number): string {
  return centsToStakeInput(balanceCents)
}
