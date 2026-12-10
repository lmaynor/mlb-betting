'use client'

import { useEffect, useRef } from 'react'
import { keypadMax, keypadPress, keypadQuickAdd, type KeypadKey } from '@/lib/contest/keypad'

const QUICK_AMOUNTS = [2_500, 5_000, 10_000, 25_000]
const DIGIT_KEYS: KeypadKey[] = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0']

export function CustomStakeKeypad({
  raw,
  balanceCents,
  onRaw,
  onDone,
}: {
  raw: string
  balanceCents: number
  onRaw: (next: string) => void
  onDone: () => void
}) {
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const longPressedRef = useRef(false)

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
      onRaw(keypadPress(raw, 'clear'))
    }, 500)
  }

  const endBackspaceHold = () => {
    clearTimer()
  }

  const chipStyle: React.CSSProperties = {
    height: 34,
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

  return (
    <div
      style={{
        background: '#0d0f16',
        borderTop: '1px solid #1e2230',
        padding: 8,
        marginTop: 8,
        borderRadius: 6,
      }}
    >
      <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar mb-2">
        {QUICK_AMOUNTS.map(c => (
          <button
            key={c}
            type="button"
            onClick={() => onRaw(keypadQuickAdd(raw, c))}
            className="mono contest-chip shrink-0"
            style={chipStyle}
          >
            {`+$${c / 100}`}
          </button>
        ))}
        <button
          type="button"
          onClick={() => onRaw(keypadMax(balanceCents))}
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

      <div className="grid grid-cols-3 gap-1.5">
        {DIGIT_KEYS.map(k => (
          <button
            key={k}
            type="button"
            onClick={() => onRaw(keypadPress(raw, k))}
            className="mono"
            style={{
              height: 42,
              background: '#171a24',
              border: '1px solid #1e2230',
              borderRadius: 6,
              color: '#f3f4f6',
              fontSize: 15,
              fontWeight: 600,
              cursor: 'pointer',
            }}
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
            onRaw(keypadPress(raw, 'backspace'))
          }}
          className="mono"
          style={{
            height: 42,
            background: '#171a24',
            border: '1px solid #1e2230',
            borderRadius: 6,
            color: '#f3f4f6',
            fontSize: 15,
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          {'\u232b'}
        </button>
      </div>
    </div>
  )
}
