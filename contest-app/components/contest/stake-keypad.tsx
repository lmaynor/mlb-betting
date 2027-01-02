'use client'

import { useEffect, useRef, useState } from 'react'
import { keypadMax, keypadPress, keypadQuickAdd, type KeypadKey } from '@/lib/contest/keypad'

const QUICK_AMOUNTS = [2_500, 5_000, 10_000, 25_000]
const DIGIT_KEYS: KeypadKey[] = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0']

/** One shared key style for digit and backspace keys alike, so their sizing can never drift apart (OPS-166). */
const KEY_STYLE: React.CSSProperties = {
  height: 42,
  background: '#171a24',
  border: '1px solid #1e2230',
  borderRadius: 6,
  color: '#f3f4f6',
  fontSize: 15,
  fontWeight: 600,
  cursor: 'pointer',
}

export function CustomStakeKeypad({
  raw,
  balanceCents,
  onRaw,
  onDone,
  compact = false,
  freshEntry = false,
}: {
  raw: string
  balanceCents: number
  onRaw: (next: string) => void
  onDone: () => void
  /** Compact keys (34px) for the bet slip, where the keypad stack yields height before the leg list does. */
  compact?: boolean
  /** True while the box holds a pre-filled value the player never typed (the default
   * stake): the first interaction replaces it instead of appending to it (OPS-222). */
  freshEntry?: boolean
}) {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const longPressedRef = useRef(false)
  // Freshness is consumed by the first interaction of any kind; the keypad remounts
  // on every open, so mount-time state is the whole lifecycle.
  const [fresh, setFresh] = useState(freshEntry)

  const press = (k: KeypadKey) => {
    onRaw(keypadPress(raw, k, fresh))
    setFresh(false)
  }
  const quickAdd = (c: number) => {
    onRaw(keypadQuickAdd(raw, c, fresh))
    setFresh(false)
  }
  const max = () => {
    onRaw(keypadMax(balanceCents))
    setFresh(false)
  }

  const clearTimer = () => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }

  useEffect(() => () => clearTimer(), [])

  const startBackspaceHold = () => {
    clearTimer()
    longPressedRef.current = false
    timerRef.current = setTimeout(() => {
      longPressedRef.current = true
      press('clear')
    }, 500)
  }

  const endBackspaceHold = () => {
    clearTimer()
  }

  const chipStyle: React.CSSProperties = {
    height: compact ? 30 : 34,
    padding: '0 10px',
    borderRadius: 6,
    border: '1px solid #1e2230',
    background: '#171a24',
    color: '#f3f4f6',
    fontSize: 12,
    fontWeight: 600,
    cursor: 'pointer',
    whiteSpace: 'nowrap',
  }

  const keyStyle: React.CSSProperties = { ...KEY_STYLE, height: compact ? 34 : 42 }

  return (
    <div
      style={{
        background: '#0d0f16',
        borderTop: '1px solid #1e2230',
        padding: compact ? 6 : 8,
        marginTop: 8,
        borderRadius: 6,
      }}
    >
      <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar" style={{ marginBottom: compact ? 6 : 8 }}>
        {QUICK_AMOUNTS.map(c => (
          <button
            key={c}
            type="button"
            onClick={() => quickAdd(c)}
            className="mono contest-chip shrink-0"
            style={chipStyle}
          >
            {`+$${c / 100}`}
          </button>
        ))}
        <button
          type="button"
          onClick={max}
          className="mono contest-chip shrink-0"
          style={chipStyle}
        >
          Max
        </button>
        <button
          type="button"
          onClick={onDone}
          className="contest-chip shrink-0 ml-auto"
          style={{
            ...chipStyle,
            border: '1px solid rgba(87, 242, 135, 0.45)',
            background: '#1b1f2b',
            color: '#57f287',
          }}
        >
          Done
        </button>
      </div>

      <div className="grid grid-cols-3" style={{ gap: compact ? 4 : 6 }}>
        {DIGIT_KEYS.map(k => (
          <button
            key={k}
            type="button"
            onClick={() => press(k)}
            className="mono"
            style={{ ...keyStyle, ...(k === '0' ? { gridColumn: 'span 2' } : {}) }}
          >
            {k}
          </button>
        ))}
        <button
          type="button"
          aria-label="Backspace"
          onPointerDown={startBackspaceHold}
          onPointerUp={endBackspaceHold}
          onPointerCancel={endBackspaceHold}
          onPointerLeave={endBackspaceHold}
          onClick={() => {
            if (longPressedRef.current) {
              longPressedRef.current = false
              return
            }
            press('backspace')
          }}
          style={keyStyle}
        >
          <svg width="22" height="16" viewBox="0 0 22 16" fill="none" aria-hidden="true" style={{ display: 'block', margin: '0 auto' }}>
            <path
              d="M7 1.5h12.5a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H7L1.8 8.7a1.2 1.2 0 0 1 0-1.4L7 1.5Z"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
            <path d="M11 5.8l4.4 4.4m0-4.4l-4.4 4.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
        </button>
      </div>
    </div>
  )
}
