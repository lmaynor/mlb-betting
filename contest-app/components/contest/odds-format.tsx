'use client'
/** The player's chosen odds format (American, decimal, fractional), shared by the board, the slip and My Bets. Remembered in this browser only. */
import { createContext, useContext, useEffect, useState } from 'react'
import { fmtOdds, isOddsFormat, ODDS_FORMATS, type OddsFormat } from '@/lib/contest/format'

const KEY = 'contest-odds-format'
const Ctx = createContext<{ format: OddsFormat; setFormat: (f: OddsFormat) => void }>({ format: 'american', setFormat: () => {} })

export function OddsFormatProvider({ children }: { children: React.ReactNode }) {
  const [format, setFormat] = useState<OddsFormat>('american')
  useEffect(() => {
    try {
      const v = localStorage.getItem(KEY)
      if (isOddsFormat(v)) setFormat(v)
    } catch {
      /* private window: keep the default */
    }
  }, [])
  const choose = (f: OddsFormat) => {
    setFormat(f)
    try {
      localStorage.setItem(KEY, f)
    } catch {
      /* not remembered */
    }
  }
  return <Ctx.Provider value={{ format, setFormat: choose }}>{children}</Ctx.Provider>
}

export const useOddsFormat = () => useContext(Ctx)

/** `fmt(price)` in the player's format. */
export function useFmtPrice(): (p: number | null | undefined) => string {
  const { format } = useContext(Ctx)
  return p => fmtOdds(p, format)
}

export function OddsFormatSegmented() {
  const { format, setFormat } = useOddsFormat()
  return (
    <div role="group" aria-label="Odds format" className="grid grid-cols-3 gap-1" style={{ background: '#171a24', border: '1px solid #1e2230', borderRadius: 6, padding: 3 }}>
      {ODDS_FORMATS.map(f => {
        const active = format === f.id
        return (
          <button
            key={f.id}
            type="button"
            aria-pressed={active}
            onClick={() => setFormat(f.id)}
            className="contest-tab"
            style={{
              minHeight: 44,
              fontSize: 12,
              fontWeight: 600,
              borderRadius: 4,
              border: 'none',
              background: active ? '#1b1f2b' : 'transparent',
              color: active ? '#f3f4f6' : '#7d8596',
            }}
          >
            {f.label}
          </button>
        )
      })}
    </div>
  )
}
