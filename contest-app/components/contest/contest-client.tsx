'use client'
/**
 * Standalone contest app shell (agy ruling as reconciled with the web UI ruling, Dec 8, 2026):
 * - 48px scrolling header: <- beezy, 18px Space Grotesk title, hairline + 12px mono season span, right-side Account & Rules trigger.
 * - >= 1024px top sub-nav under the header; < 1024px 56px bottom tab bar (Board, My Bets + open count, Pool, Standings, Chat; five tabs).
 * - Sticky 44px standing strip on Board and My Bets only: Available, At Risk, Bankroll + signed delta.
 * - Header also carries an always-visible Available balance chip for joined members on every tab (OPS-116, owner override of the ruling's strip-only placement).
 * - Floating 48px Bet Slip pill on < 1024px opening a 92dvh bottom sheet; persistent 360px right rail on >= 1024px.
 * - Lifecycle & error states: pre-slate, between-days, post-final archive, background-pull failure strip, starter banner, eliminated.
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { MobileBottomSheet, useIsMobile } from '@/components/ui/mobile-sheet'
import { formatAmericanOdds } from '@/lib/contest/format'
import { applyAltToggle } from '@/lib/contest/ladder'
import { nameKey, validateName } from '@/lib/contest/names'
import { fmtMoney, parseDollars } from '@/lib/contest/odds'
import { sgpPairOk, sgpPrice, ticketPrice } from '@/lib/contest/sgp'
import {
  applyPickToggle, boostEligible, combinations, effectiveKind, gameClosed, hasSameGameLegs, makePick, previewParlay, previewRobin, previewSgp, previewStraight, previewTeaser, robinCount, samePick, slipPillSummary, teaserPointOptions, teaserPrice, type SlipState,
} from '@/lib/contest/slip'
import type { BetKind, ContestFeed, Pick, PlacedBet, Receipt } from '@/lib/contest/types'
import { AccountSheet } from './account-sheet'
import { InstallIconButton } from './install-app'
import { BankrollChart } from './bankroll-chart'
import { MyBets, Pool } from './bets-table'
import { BlackjackTable } from './blackjack-table'
import { Board } from './board'
import { ChatPanel } from './chat-panel'
import { EntryGate } from './entry-gate'
import { type JoinResult } from './join-panel'
import { Leaderboard } from './leaderboard'
import { OddsFormatProvider, useFmtPrice } from './odds-format'
import { OnboardingModal } from './onboarding-modal'
import { AuthRetryBanner, SessionEndedBanner } from './session-ended-banner'
import { SlipPanel } from './slip-panel'

type Tab = 'board' | 'bets' | 'pool' | 'leaders' | 'chat'

type ApiError = { code?: string; message?: string; detail?: Record<string, unknown> }
const errorOf = (json: unknown): ApiError => (json as { error?: ApiError } | null)?.error ?? {}
const newKey = () => (typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : `k${Date.now()}${Math.random().toString(36).slice(2)}`)
const fmtAmerican = formatAmericanOdds

const defaultStakeInput = (balanceCents: number, minStakeCents: number): string =>
  balanceCents >= minStakeCents ? (minStakeCents / 100).toFixed(2).replace(/\.?0+$/, '') : ''

function formatSeasonSpan(feed: ContestFeed, archived: boolean): string {
  const times = feed.games.map(g => Date.parse(g.commence)).filter(t => !Number.isNaN(t))
  const fmtShort = (ms: number) => new Date(ms).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'America/New_York' })
  if (archived) {
    if (times.length === 0) return 'Final \u00b7 Settled'
    const lastFull = new Date(Math.max(...times)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'America/New_York' })
    return `Final \u00b7 Settled ${lastFull}`
  }
  if (times.length === 0) return 'Dec 12 \u2013 Jan 19'
  const first = fmtShort(Math.min(...times))
  const last = fmtShort(Math.max(...times))
  return first === last ? first : `${first} \u2013 ${last}`
}

function formatDayTimeET(iso: string): string {
  return new Date(iso).toLocaleString('en-US', { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'America/New_York' })
}

export function ContestClient(props: {
  feed: ContestFeed
  slug?: string
  initialCode?: string
  isAdmin?: boolean
  userId?: string
  authDisabled?: boolean
  sessionEnded?: boolean
  authError?: 'retry'
  signedOutPreview?: { signInUrl: string; signUpUrl: string; waitlistUrl: string }
}) {
  return <OddsFormatProvider><ContestBody {...props} /></OddsFormatProvider>
}

function ContestBody({
  feed: initial,
  slug,
  initialCode = '',
  isAdmin = false,
  userId = '',
  authDisabled = false,
  sessionEnded = false,
  authError,
  signedOutPreview,
}: {
  feed: ContestFeed
  slug?: string
  initialCode?: string
  isAdmin?: boolean
  userId?: string
  authDisabled?: boolean
  sessionEnded?: boolean
  authError?: 'retry'
  signedOutPreview?: { signInUrl: string; signUpUrl: string; waitlistUrl: string }
}) {
  const fmtPrice = useFmtPrice()
  const live = !initial.sample && !!slug && !signedOutPreview
  const [feed, setFeed] = useState(initial)
  const { rules } = feed
  const contestName = feed.name || 'Bowl Bankroll'
  const initialArchived = initial.games.length > 0 && initial.games.every(g => g.status === 'final' || g.status === 'void')

  const [tab, setTab] = useState<Tab>(initialArchived ? 'leaders' : 'board')
  const [chatUnread, setChatUnread] = useState<boolean>(Boolean(initial.chat?.unread))
  const [chatComposerFocused, setChatComposerFocused] = useState(false)
  const [slip, setSlip] = useState<SlipState>({
    kind: 'straight',
    chosen: false,
    picks: [],
    teaserPoints: teaserPointOptions(rules)[0] ?? 6,
    robinSizes: [2],
    boost: false,
  })
  const [stakeRaw, setStakeRaw] = useState(() => defaultStakeInput(feed.balanceCents, feed.rules.minStakeCents))
  const stakeTouchedRef = useRef(false)
  const [me, setMe] = useState(feed.me)
  const [balance, setBalance] = useState(feed.balanceCents)
  const [bets, setBets] = useState<PlacedBet[]>(feed.myBets)
  const [sheet, setSheet] = useState(false)
  const [blackjackOpen, setBlackjackOpen] = useState(false)
  const [accountOpen, setAccountOpen] = useState(false)
  const [onboardingOpen, setOnboardingOpen] = useState(false)
  const [receipt, setReceipt] = useState<Receipt | null>(null)
  const [now, setNow] = useState(() => Date.parse(feed.nowIso))
  const [bgError, setBgError] = useState(false)
  const [seq, setSeq] = useState(1)
  const [notice, setNotice] = useState<string | null>(null)
  const [movedKeys, setMovedKeys] = useState<Set<string>>(new Set())
  const [placeLocked, setPlaceLocked] = useState(false)
  const [placing, setPlacing] = useState(false)
  const [starterDismissed, setStarterDismissed] = useState(false)
  const attempt = useRef<{ sig: string; key: string } | null>(null)
  const isMobile = useIsMobile(1023)

  useEffect(() => {
    try {
      const k = `contest-starter-dismissed:${contestName}`
      if (localStorage.getItem(k) === '1') setStarterDismissed(true)
    } catch {
      /* ignore */
    }
  }, [contestName])

  const dismissStarter = useCallback(() => {
    setStarterDismissed(true)
    try {
      localStorage.setItem(`contest-starter-dismissed:${contestName}`, '1')
    } catch {
      /* ignore */
    }
  }, [contestName])

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000)
    return () => clearInterval(t)
  }, [])

  const applyFeed = useCallback((f: ContestFeed) => {
    setFeed(f)
    setMe(f.me)
    setBalance(f.balanceCents)
    setBets(f.myBets)
    setNow(Date.parse(f.nowIso))
    if (tab !== 'chat') setChatUnread(Boolean(f.chat?.unread))
    setBgError(false)
    if (!stakeTouchedRef.current && f.balanceCents >= f.rules.minStakeCents) {
      setStakeRaw(prev => (prev === '' ? defaultStakeInput(f.balanceCents, f.rules.minStakeCents) : prev))
    }
  }, [])

  const call = useCallback(async (action: string, body?: unknown): Promise<{ ok: boolean; json: unknown }> => {
    try {
      const res = await fetch(
        `/api/contest/${slug}/${action}`,
        body === undefined ? { cache: 'no-store' } : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) },
      )
      return { ok: res.ok, json: await res.json().catch(() => ({})) }
    } catch {
      return { ok: false, json: { error: { code: 'OFFLINE', message: 'Could not reach the contest. Check your connection and try again.' } } }
    }
  }, [slug])

  const refresh = useCallback(async () => {
    if (!live) return
    const r = await call('feed')
    if (r.ok) applyFeed(r.json as ContestFeed)
    else setBgError(true)
  }, [live, call, applyFeed])

  useEffect(() => {
    if (!live) return
    const t = setInterval(() => {
      if (!placing && document.visibilityState === 'visible') void refresh()
    }, 60_000)
    return () => clearInterval(t)
  }, [live, placing, refresh])

  const deriveSlipKind = useCallback(
    (next: Pick[], s: SlipState): { kind: BetKind; chosen: boolean } => {
      const distinct = new Set(next.map(x => x.gameId)).size
      let kind: BetKind = 'straight'
      let chosen = Boolean(s.chosen)
      if (next.length <= 1) {
        kind = 'straight'
        chosen = false
      } else if (next.length === 2 && distinct === 1 && rules.sgpEnabled && sgpPairOk(next)) {
        kind = 'sgp'
        chosen = false
      } else {
        if (chosen && (s.kind === 'parlay' || s.kind === 'teaser' || s.kind === 'round_robin')) {
          if (s.kind === 'teaser' && (next.some(x => x.market === 'ml') || next.length > rules.teaserMaxLegs)) kind = 'parlay'
          else if (s.kind === 'round_robin' && (next.length < rules.roundRobinMinPicks || next.length > rules.roundRobinMaxPicks)) kind = 'parlay'
          else kind = s.kind
        } else {
          kind = 'parlay'
          chosen = false
        }
      }
      return { kind, chosen }
    },
    [rules.sgpEnabled, rules.teaserMaxLegs, rules.roundRobinMinPicks, rules.roundRobinMaxPicks],
  )

  const toggle = useCallback((p: Pick) => {
    setReceipt(null)
    setMovedKeys(new Set())
    setSlip(s => {
      const next = applyPickToggle(s.picks, p, s.kind, rules.sgpEnabled)
      const { kind, chosen } = deriveSlipKind(next, s)
      return { ...s, kind, chosen, picks: next }
    })
  }, [rules.sgpEnabled, deriveSlipKind])

  const toggleAlt = useCallback((p: Pick) => {
    setReceipt(null)
    setMovedKeys(new Set())
    setSlip(s => {
      const next = applyAltToggle(s.picks, p, s.kind, rules.sgpEnabled)
      const { kind, chosen } = deriveSlipKind(next, s)
      return { ...s, kind, chosen, picks: next }
    })
  }, [rules.sgpEnabled, deriveSlipKind])

  const cashOut = useCallback((offers: { id: string; cents: number }[]): void | Promise<string | null> => {
    if (live) {
      return (async () => {
        const r = await call('cashout', { betIds: offers.map(o => Number(o.id)), expectedCents: offers.reduce((a, o) => a + o.cents, 0) })
        if (r.ok) { applyFeed(r.json as ContestFeed); return null }
        const e = errorOf(r.json)
        await refresh()
        if (e.code === 'VALUE_CHANGED') return `Cash-out value moved to ${fmtMoney(Number(e.detail?.cents ?? 0))}. Review and try again.`
        return e.message || 'That bet cannot be cashed out right now.'
      })()
    }
    const paid = new Map(offers.map(o => [o.id, o.cents]))
    setBets(bs => bs.map(b => paid.has(b.id) ? { ...b, status: 'cashed_out' as const, payoutCents: paid.get(b.id) } : b))
    setBalance(b => b + offers.reduce((a, o) => a + o.cents, 0))
  }, [live, call, applyFeed, refresh])

  const rebet = useCallback((b: PlacedBet) => {
    const picks = b.legs.map(l => { const g = feed.games.find(x => x.id === l.gameId); return g ? makePick(g, l.market, l.side) : null })
    if (picks.some(p => p === null)) return
    setReceipt(null)
    setNotice(null)
    setMovedKeys(new Set())
    setSlip(s => ({ ...s, kind: b.kind === 'round_robin' || b.kind === 'sgpx' ? 'parlay' : b.kind, chosen: true, picks: picks as Pick[], teaserPoints: b.kind === 'teaser' ? b.teaserPoints : s.teaserPoints }))
    setTab('board')
    if (isMobile) setSheet(true)
  }, [feed.games, isMobile])

  const atRisk = useMemo(() => bets.filter(b => b.status === 'pending').reduce((a, b) => a + b.stakeCents, 0), [bets])

  const placeLive = useCallback(async (stake: number): Promise<boolean> => {
    if (placing) return false
    setPlacing(true)
    setNotice(null)
    setMovedKeys(new Set())
    const game = feed.games.find(x => x.id === slip.picks[0]?.gameId)
    const byId = new Map(feed.games.map(x => [x.id, x]))
    const tp = slip.kind === 'sgp'
      ? sgpPrice(slip.picks, game, rules)
      : slip.kind === 'parlay' && hasSameGameLegs(slip.picks)
        ? ticketPrice(slip.picks, byId, rules)
        : null
    const kind = effectiveKind(slip)
    const body = {
      kind, stakeCents: stake, teaserPoints: slip.teaserPoints, robinSizes: slip.robinSizes,
      picks: slip.picks.map(p => ({ gameId: p.gameId, market: p.market, side: p.side, line: p.line, price: p.price })),
      boost: slip.boost === true && boostEligible(slip.kind),
      ...(tp != null ? { ticketPrice: tp } : {}),
    }
    const sig = JSON.stringify(body)
    if (attempt.current?.sig !== sig) attempt.current = { sig, key: newKey() }
    const before = new Set(bets.map(b => b.id))
    const r = await call('place', { ...body, key: attempt.current.key })
    if (r.ok) {
      const f = r.json as ContestFeed
      const fresh = f.myBets.filter(b => !before.has(b.id))
      applyFeed(f)
      dismissStarter()
      attempt.current = null
      setSlip(s => ({ ...s, picks: [], chosen: false, boost: false }))
      setReceipt({ kind, bets: fresh, riskCents: fresh.reduce((a, x) => a + x.stakeCents, 0), payoutCents: fresh.reduce((a, x) => a + x.stakeCents + x.toWinCents, 0), placedAt: f.nowIso })
      setPlacing(false)
      return true
    } else {
      const e = errorOf(r.json)
      const d = e.detail as { game_id?: number; market?: string; side?: string; line?: number | null; price?: number } | undefined
      if (e.code === 'PRICE_CHANGED' && d?.game_id != null && d.price != null) {
        const nextPrice = Number(d.price)
        const prev = slip.picks.find(p => p.gameId === d.game_id && p.market === d.market && p.side === d.side)
        setSlip(s => ({
          ...s,
          picks: s.picks.map(p => p.gameId === d.game_id && p.market === d.market && p.side === d.side ? { ...p, line: d.line ?? p.line, price: nextPrice } : p),
        }))
        setMovedKeys(new Set([`${d.game_id}-${d.market}-${d.side}`]))
        setPlaceLocked(true)
        setTimeout(() => setPlaceLocked(false), 800)
        setNotice(
          prev
            ? `Price moved from ${fmtAmerican(prev.price)} to ${fmtAmerican(nextPrice)}. Review the payout and place again.`
            : 'Price moved. Slip updated. Review and place again.',
        )
        attempt.current = null
      } else if (e.code === 'PRICE_CHANGED') {
        setPlaceLocked(true)
        setTimeout(() => setPlaceLocked(false), 800)
        setNotice('Price moved. Slip updated. Review and place again.')
        attempt.current = null
      } else if (e.code === 'QUOTE_STALE' || e.code === 'QUOTE_UNAVAILABLE' || e.code === 'NO_QUOTE' || e.code === 'GAME_CLOSED') {
        setNotice(e.code === 'GAME_CLOSED' ? 'Betting closed on one of those games.' : 'Prices are out of date. Board refreshed.')
      } else {
        setNotice(e.message || 'Bet not placed.')
      }
      await refresh()
    }
    setPlacing(false)
    return false
  }, [placing, feed.games, slip, rules, bets, call, applyFeed, refresh, dismissStarter])

  const place = useCallback((stake: number): void | Promise<boolean> => {
    if (live) return placeLive(stake)
    const at = new Date(now).toISOString()
    const boostBp = slip.boost && boostEligible(slip.kind) && me.boostsRemaining > 0 ? rules.profitBoostBp : 0
    const mk = (id: string, kind: BetKind, picks: Pick[], risk: number, payout: number, groupId: string | null = null): PlacedBet => ({
      id, kind, groupId, stakeCents: risk, toWinCents: payout - risk, status: 'pending', placedAt: at, teaserPoints: kind === 'teaser' ? slip.teaserPoints : 0,
      ...(boostBp > 0 ? { boosted: true, boostBp } : {}),
      legs: picks.map(p => ({ gameId: p.gameId, market: p.market, side: p.side, line: p.line, price: p.price, result: null })),
    })
    const out: PlacedBet[] = []
    if (slip.kind === 'straight') slip.picks.forEach((p, i) => out.push(mk(`s${seq}-${i}`, 'straight', [p], stake, previewStraight(p, stake, boostBp).payoutCents)))
    else if (slip.kind === 'parlay') {
      const byId = new Map(feed.games.map(x => [x.id, x]))
      const pv = previewParlay(slip.picks, stake, boostBp, byId, rules)
      const tp = hasSameGameLegs(slip.picks) ? ticketPrice(slip.picks, byId, rules) : null
      if (pv) out.push({ ...mk(`s${seq}`, effectiveKind(slip), slip.picks, stake, pv.payoutCents), ...(tp != null ? { ticketPrice: tp } : {}) })
    }
    else if (slip.kind === 'teaser') { const pv = previewTeaser(slip.picks, stake, slip.teaserPoints, rules, boostBp); if (pv) out.push(mk(`s${seq}`, 'teaser', slip.picks, stake, pv.payoutCents)) }
    else if (slip.kind === 'sgp') {
      const game = feed.games.find(x => x.id === slip.picks[0]?.gameId)
      const pv = previewSgp(slip.picks, game, stake, rules, boostBp)
      if (pv) out.push({ ...mk(`s${seq}`, 'sgp', slip.picks, stake, pv.payoutCents), ticketPrice: sgpPrice(slip.picks, game, rules) })
    } else {
      let i = 0
      for (const k of slip.robinSizes) for (const c of combinations(slip.picks.length, k)) {
        const ps = c.map(ix => slip.picks[ix])
        out.push(mk(`s${seq}-${i++}`, 'parlay', ps, stake, previewRobin(ps, [ps.length], stake, boostBp).payoutCents, `rr${seq}`))
      }
    }
    if (out.length === 0) return
    setBets(b => [...out, ...b])
    setBalance(b => b - out.reduce((a, x) => a + x.stakeCents, 0))
    if (boostBp > 0) setMe(m => ({ ...m, boostsRemaining: m.boostsRemaining - 1 }))
    setSlip(s => ({ ...s, picks: [], chosen: false, boost: false }))
    setSeq(n => n + 1)
    dismissStarter()
    setReceipt({ kind: effectiveKind(slip), bets: out, riskCents: out.reduce((a, x) => a + x.stakeCents, 0), payoutCents: out.reduce((a, x) => a + x.stakeCents + x.toWinCents, 0), placedAt: at })
  }, [live, placeLive, now, rules, seq, slip, me.boostsRemaining, feed.games, dismissStarter])

  const boardRows = useMemo(() => feed.leaderboard.map(r => r.mine ? { ...r, name: me.displayName } : r), [feed.leaderboard, me.displayName])
  const taken = (key: string) => feed.leaderboard.some(r => !r.mine && nameKey(r.name) === key)

  const join = useCallback((input: { inviteCode: string; displayName: string }): JoinResult | Promise<JoinResult> => {
    const v = validateName(input.displayName)
    if (!v.ok) return { ok: false, message: v.message }
    if (live) return call('join', { inviteCode: input.inviteCode, displayName: v.name }).then(r => { if (r.ok) { applyFeed(r.json as ContestFeed); return { ok: true } as const } return { ok: false, message: errorOf(r.json).message || 'Could not join.' } as const })
    if (taken(v.key)) return { ok: false, message: 'That name is already taken.' }
    setMe(m => ({ ...m, joined: true, displayName: v.name }))
    return { ok: true }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [feed.leaderboard])

  const rename = useCallback((next: string): JoinResult | Promise<JoinResult> => {
    const v = validateName(next)
    if (!v.ok) return { ok: false, message: v.message }
    if (live) return call('rename', { displayName: v.name }).then(r => { if (r.ok) { applyFeed(r.json as ContestFeed); return { ok: true } as const } return { ok: false, message: errorOf(r.json).message || 'Could not rename.' } as const })
    if (taken(v.key)) return { ok: false, message: 'That name is already taken.' }
    setMe(m => ({ ...m, displayName: v.name }))
    return { ok: true }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [feed.leaderboard, me.displayName])

  const mine = boardRows.find(r => r.mine)
  const bankroll = balance + atRisk
  const eliminated = mine?.status === 'eliminated' || (me.joined && balance < rules.minStakeCents && atRisk === 0)
  const preSlate = feed.games.length === 0
  const archived = feed.games.length > 0 && feed.games.every(g => g.status === 'final' || g.status === 'void')
  const autoOpenedOnboarding = useRef(false)
  useEffect(() => {
    if (autoOpenedOnboarding.current) return
    if (initialCode.trim() && !me.joined && !archived) {
      autoOpenedOnboarding.current = true
      setOnboardingOpen(true)
    }
  }, [initialCode, me.joined, archived])
  const seasonSpan = useMemo(() => formatSeasonSpan(feed, archived), [feed, archived])
  const anyBettable = feed.games.some(g => !gameClosed(g, now, rules).closed)
  const nextScheduled = useMemo(
    () => feed.games.filter(g => g.status === 'scheduled' && Date.parse(g.commence) > now).sort((a, b) => Date.parse(a.commence) - Date.parse(b.commence))[0] ?? null,
    [feed.games, now],
  )
  const betweenDays = !preSlate && !archived && !anyBettable && nextScheduled !== null

  const openBetCount = useMemo(() => bets.filter(b => b.status === 'pending').length, [bets])
  const lifelineOpen = rules.blackjackEnabled && bankroll < rules.blackjackThresholdCents && !archived
  const previewOnly = !me.joined

  const tabs: { id: Tab; label: string; count?: number }[] = previewOnly
    ? [
        { id: 'board', label: 'Board' },
        { id: 'leaders', label: 'Standings' },
        { id: 'chat', label: 'Chat' },
      ]
    : [
        { id: 'board', label: 'Board' },
        { id: 'bets', label: 'My Bets', count: openBetCount > 0 ? openBetCount : undefined },
        { id: 'pool', label: 'Pool' },
        { id: 'leaders', label: 'Standings' },
        { id: 'chat', label: 'Chat' },
      ]

  const slipAllowed = !previewOnly && !archived && !eliminated
  const slipVisible = slipAllowed && (tab === 'board' || slip.picks.length > 0 || receipt !== null)
  const showRail = !isMobile && slipVisible
  const stakeCentsEntered = parseDollars(stakeRaw)
  const gamesById = useMemo(() => new Map(feed.games.map(x => [x.id, x])), [feed.games])
  const pillModel = useMemo(
    () => slipPillSummary(slip, stakeCentsEntered, gamesById, rules),
    [slip, stakeCentsEntered, gamesById, rules],
  )
  const showFloatingSlip = isMobile && slipAllowed && pillModel !== null && tab !== 'chat' && !chatComposerFocused
  const showStandingStrip = me.joined && (tab === 'board' || tab === 'bets')

  const panel = (
    <SlipPanel
      slip={slip}
      games={feed.games}
      rules={rules}
      balanceCents={balance}
      stakeRaw={stakeRaw}
      onStakeRaw={v => { stakeTouchedRef.current = true; setStakeRaw(v) }}
      receipt={receipt}
      onDoneReceipt={() => { setReceipt(null); setSheet(false) }}
      onViewBets={() => { setReceipt(null); setSheet(false); setTab('bets') }}
      onKind={kind => setSlip(s => ({
        ...s,
        kind,
        chosen: true,
        picks: kind === 'teaser' || kind === 'sgp' ? s.picks.map(p => { const g = feed.games.find(x => x.id === p.gameId); return (g && makePick(g, p.market, p.side)) || p }) : s.picks,
      }))}
      onLine={(from, to) => setSlip(s => ({ ...s, picks: s.picks.map(p => samePick(p, from) ? to : p) }))}
      onPoints={teaserPoints => setSlip(s => ({ ...s, teaserPoints }))}
      onSizes={robinSizes => setSlip(s => ({ ...s, robinSizes }))}
      onRemove={p => { setNotice(null); setMovedKeys(new Set()); toggle(p) }}
      onClear={() => { setNotice(null); setMovedKeys(new Set()); setSlip(s => ({ ...s, picks: [], chosen: false })) }}
      onPlace={place}
      notice={notice}
      movedKeys={movedKeys}
      busy={placing}
      placeLocked={placeLocked}
      boostsRemaining={me.boostsRemaining}
      joined={me.joined}
      onBoost={boost => setSlip(s => ({ ...s, boost }))}
      inSheet={isMobile}
    />
  )

  const delta = bankroll - rules.startBankrollCents
  const winner = boardRows[0]

  return (
    <div className="min-h-dvh flex flex-col" style={{ background: '#090a0f', color: '#f3f4f6' }}>
      <header className="flex items-center justify-between gap-2 px-3 sm:px-5" style={{ height: 48, borderBottom: '1px solid #1e2230', background: '#090a0f' }}>
        <div className="flex items-center gap-2.5 min-w-0">
          <a href="https://beezy.fyi" className="contest-link inline-flex items-center shrink-0 no-underline" style={{ fontSize: 13, color: '#9ca3af', minHeight: 44 }}>
            &larr; beezy
          </a>
          <h1 className="shrink-0" style={{ fontSize: 18, fontWeight: 700, margin: 0, lineHeight: 1.1, whiteSpace: 'nowrap' }}>{contestName}</h1>
          <span aria-hidden="true" className="hidden min-[390px]:inline-block" style={{ width: 1, height: 16, background: '#1e2230', flexShrink: 0 }} />
          <span className="mono hidden min-[390px]:inline truncate" style={{ fontSize: 12, color: archived ? '#57f287' : '#7d8596', lineHeight: 1.2 }}>{seasonSpan}</span>
          {feed.sample && <span className="mono flex-none" style={{ fontSize: 11, color: '#facc15' }}>SAMPLE</span>}
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <InstallIconButton />
          {me.joined && (
            <button
              type="button"
              onClick={() => setAccountOpen(true)}
              className="contest-chip inline-flex items-center justify-center shrink-0"
              aria-label="Account and Rules"
              title="Account & Rules"
              style={{
                width: 44,
                height: 44,
                padding: 0,
                borderRadius: 6,
                border: '1px solid #1e2230',
                background: '#11131a',
                color: '#f3f4f6',
                cursor: 'pointer',
              }}
            >
              <svg width="18" height="18" viewBox="0 0 16 16" fill="none" aria-hidden="true">
                <circle cx="8" cy="5.5" r="2.75" stroke="currentColor" strokeWidth="1.4" />
                <path d="M3 13.25c.6-2.2 2.55-3.5 5-3.5s4.4 1.3 5 3.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
              </svg>
            </button>
          )}
        </div>
      </header>

      <nav aria-label="Contest sections" className="hidden lg:flex items-center gap-1 px-5" style={{ height: 48, borderBottom: '1px solid #1e2230', background: '#090a0f' }}>
        {tabs.map(t => (
          <button
            key={t.id}
            type="button"
            aria-current={tab === t.id ? 'page' : undefined}
            onClick={() => {
              setTab(t.id)
              if (t.id === 'chat') setChatUnread(false)
              else setChatComposerFocused(false)
            }}
            className="contest-tab inline-flex items-center gap-1.5"
            style={{
              minHeight: 44,
              padding: '0 14px',
              fontSize: 13,
              fontWeight: 600,
              borderRadius: 6,
              color: tab === t.id ? '#f3f4f6' : '#7d8596',
              background: tab === t.id ? '#11131a' : 'transparent',
              border: `1px solid ${tab === t.id ? '#1e2230' : 'transparent'}`,
            }}
          >
            <span>{t.label}</span>
            {t.count != null && <span className="mono" style={{ fontSize: 11, color: '#57f287' }}>{t.count}</span>}
            {t.id === 'chat' && chatUnread && tab !== 'chat' && (
              <span
                aria-label="Unread messages"
                style={{ width: 6, height: 6, borderRadius: 999, background: '#57f287', display: 'inline-block' }}
              />
            )}
          </button>
        ))}
      </nav>

      {showStandingStrip && (
        <div
          aria-label="Your standing"
          className="sticky top-0 z-30 flex items-center justify-between gap-2 px-3 sm:px-5"
          style={{ height: 44, background: '#11131a', borderBottom: '1px solid #1e2230' }}
        >
          <div className="flex items-center gap-2 min-w-0 flex-1">
            <div className="min-w-0">
              <div style={{ fontSize: 10, color: '#7d8596', lineHeight: 1.1 }}>Available</div>
              <div className="mono font-semibold truncate" style={{ fontSize: 12 }}>{fmtMoney(balance)}</div>
            </div>
            <span aria-hidden="true" style={{ width: 1, height: 22, background: '#1e2230', flexShrink: 0 }} />
            <div className="min-w-0">
              <div style={{ fontSize: 10, color: '#7d8596', lineHeight: 1.1 }}>At Risk</div>
              <div className="mono font-semibold truncate" style={{ fontSize: 12 }}>{fmtMoney(atRisk)}</div>
            </div>
            <span aria-hidden="true" style={{ width: 1, height: 22, background: '#1e2230', flexShrink: 0 }} />
            <div className="min-w-0">
              <div style={{ fontSize: 10, color: '#7d8596', lineHeight: 1.1 }}>Bankroll</div>
              <div className="mono font-semibold truncate" style={{ fontSize: 12 }}>
                {fmtMoney(bankroll)}{' '}
                <span style={{ color: delta === 0 ? '#7d8596' : delta > 0 ? '#57f287' : '#ef4444' }}>
                  {delta === 0 ? '+$0' : fmtMoney(delta, { sign: true })}
                </span>
              </div>
            </div>
          </div>
          {eliminated && (
            <span className="mono shrink-0" style={{ fontSize: 11, fontWeight: 600, color: '#ef4444' }}>
              Status: Eliminated
            </span>
          )}
        </div>
      )}

      <main className="flex-1 w-full max-w-[1400px] mx-auto px-3 sm:px-5 pt-3 pb-36 lg:pb-8">
        {bgError && (
          <div
            role="status"
            className="mb-3"
            style={{ background: '#11131a', border: '1px solid #ef4444', borderRadius: 8, padding: '10px 14px', fontSize: 13, color: '#ef4444' }}
          >
            Unable to load current lines. Retrying automatically.
          </div>
        )}

        {signedOutPreview && sessionEnded && <SessionEndedBanner inviteCode={initialCode} />}
        {authError === 'retry' && <AuthRetryBanner inviteCode={initialCode} />}

        {signedOutPreview && (
          <EntryGate
            contestName={contestName}
            signInUrl={signedOutPreview.signInUrl}
            startBankrollLabel={fmtMoney(rules.startBankrollCents)}
            onOpenOnboarding={() => setOnboardingOpen(true)}
          />
        )}

        {!signedOutPreview && !me.joined && (
          <div className="mb-4">
            <div
              role="region"
              aria-label="Join contest"
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 py-3"
              style={{ minHeight: 44, background: '#11131a', border: '1px solid #1e2230', borderRadius: 8 }}
            >
              <p style={{ fontSize: 13, color: '#d1d5db', margin: 0, lineHeight: 1.4 }}>
                Signed in. Join {contestName} with an invite code for {fmtMoney(rules.startBankrollCents)} and {rules.profitBoostsPerPlayer} profit boosts.
              </p>
              <button
                type="button"
                onClick={() => setOnboardingOpen(true)}
                className="btn-primary shrink-0 inline-flex items-center justify-center"
                style={{ minHeight: 44, padding: '0 16px', fontSize: 13, fontWeight: 600, cursor: 'pointer' }}
              >
                Join contest
              </button>
            </div>
          </div>
        )}

        <div className={`grid gap-4 items-start ${showRail ? 'lg:grid-cols-[minmax(0,1fr)_360px]' : ''}`}>
          <div className="min-w-0" style={{ opacity: bgError ? 0.5 : 1 }}>
            {tab === 'board' && (
              <>
                {me.joined && bets.length === 0 && !archived && !eliminated && !starterDismissed && (
                  <div
                    role="region"
                    aria-label="Getting started"
                    className="flex items-center justify-between gap-2 mb-2.5 px-3 py-1.5"
                    style={{ minHeight: 40, background: '#11131a', border: '1px solid #1e2230', borderRadius: 8 }}
                  >
                    <p style={{ fontSize: 12, color: '#d1d5db', margin: 0, lineHeight: 1.3 }}>
                      You&apos;re in with {fmtMoney(rules.startBankrollCents)}. Tap any price to build a slip. Picks stay hidden until kickoff.
                    </p>
                    <button
                      type="button"
                      onClick={dismissStarter}
                      aria-label="Dismiss starter message"
                      style={{ minWidth: 44, minHeight: 44, background: 'transparent', border: 'none', color: '#7d8596', fontSize: 16, cursor: 'pointer', flexShrink: 0 }}
                    >
                      &times;
                    </button>
                  </div>
                )}

                {archived && winner && (
                  <section
                    aria-label="Final Standings"
                    style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '14px 16px', marginBottom: 12 }}
                  >
                    <h2 style={{ fontSize: 16, fontWeight: 700, margin: '0 0 8px' }}>Final Standings</h2>
                    <div className="flex flex-wrap gap-x-6 gap-y-2" style={{ fontSize: 13 }}>
                      <div>
                        <span style={{ color: '#7d8596' }}>Winner: </span>
                        <b>{winner.name}</b> <span className="mono" style={{ color: '#57f287' }}>{fmtMoney(winner.bankrollCents)}</span>
                      </div>
                      {mine && (
                        <div>
                          <span style={{ color: '#7d8596' }}>You finished </span>
                          <b className="mono">{mine.tied ? `T-${mine.rank}` : `#${mine.rank}`}</b>{' '}
                          <span className="mono">{fmtMoney(mine.bankrollCents)}</span>{' '}
                          <span className="mono" style={{ color: mine.bankrollCents >= rules.startBankrollCents ? '#57f287' : '#ef4444' }}>
                            ({fmtMoney(mine.bankrollCents - rules.startBankrollCents, { sign: true })})
                          </span>{' '}
                          <span className="mono" style={{ color: '#9ca3af' }}>{mine.won}-{mine.lost}-{mine.pushed}</span>
                        </div>
                      )}
                    </div>
                  </section>
                )}

                {betweenDays && nextScheduled && (
                  <div
                    role="status"
                    style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: '10px 14px', marginBottom: 12, fontSize: 13, color: '#9ca3af' }}
                  >
                    No open games right now. Next kickoff: <span className="mono" style={{ color: '#f3f4f6' }}>{formatDayTimeET(nextScheduled.commence)} ET</span>.
                  </div>
                )}

                {preSlate ? (
                  <section
                    aria-label="Schedule pending"
                    style={{ background: '#11131a', border: '1px solid #1e2230', borderRadius: 8, padding: 18 }}
                  >
                    <h2 style={{ fontSize: 16, fontWeight: 700, margin: '0 0 6px' }}>Lines post ahead of Dec 12</h2>
                    <p style={{ fontSize: 13, color: '#9ca3af', margin: 0, lineHeight: 1.5 }}>
                      Your {fmtMoney(rules.startBankrollCents)} bankroll is ready. You can set your display name or odds format in Account &amp; Rules.
                    </p>
                    <p style={{ fontSize: 12, color: '#9ca3af', margin: '8px 0 0', lineHeight: 1.5 }}>
                      Play money only. Nothing is wagered. If gambling is a problem for you or someone you know, call 1-800-GAMBLER.
                    </p>
                  </section>
                ) : (
                  <Board
                    games={feed.games}
                    picks={slip.picks}
                    now={now}
                    rules={rules}
                    eliminated={eliminated}
                    readOnly={previewOnly}
                    stickyTop={showStandingStrip ? 44 : 0}
                    onToggle={toggle}
                    onAltToggle={toggleAlt}
                  />
                )}
              </>
            )}

            {tab === 'bets' && me.joined && (
              <>
                {lifelineOpen && (
                  <button
                    type="button"
                    onClick={() => setBlackjackOpen(true)}
                    className="contest-chip flex items-center justify-between w-full mb-3 px-3"
                    style={{
                      height: 44,
                      background: '#11131a',
                      border: '1px solid #1e2230',
                      borderRadius: 8,
                      color: '#f3f4f6',
                      fontSize: 13,
                      fontWeight: 600,
                    }}
                  >
                    <span>Blackjack Lifeline open</span>
                    <span className="mono" style={{ fontSize: 12, color: '#57f287' }}>Open table</span>
                  </button>
                )}
                <BankrollChart points={feed.history ?? []} start={rules.startBankrollCents} />
                <MyBets
                  bets={bets}
                  games={feed.games}
                  rules={rules}
                  now={now}
                  archived={archived}
                  onCashOut={cashOut}
                  onRebet={rebet}
                  onGoToBoard={() => setTab('board')}
                />
              </>
            )}

            {tab === 'pool' && me.joined && <Pool bets={feed.pool} games={feed.games} />}
            {tab === 'leaders' && <Leaderboard rows={boardRows} start={rules.startBankrollCents} archived={archived} />}
            {tab === 'chat' && (
              <ChatPanel
                slug={slug}
                me={{
                  id: userId,
                  displayName: me.displayName,
                  joined: me.joined,
                  isOrganiser: isAdmin,
                }}
                contestName={contestName}
                onComposerFocusChange={setChatComposerFocused}
              />
            )}
          </div>

          {showRail && <aside className="lg:sticky lg:top-[64px]" aria-label="Bet Slip panel">{panel}</aside>}
        </div>
      </main>

      {showFloatingSlip && pillModel && (
        <button
          type="button"
          onClick={() => setSheet(true)}
          className="contest-chip flex items-center justify-between gap-2 px-3 lg:hidden"
          aria-label={`Open Bet Slip, ${pillModel.count} picks`}
          style={{
            position: 'fixed',
            left: 12,
            right: 12,
            bottom: 'calc(68px + env(safe-area-inset-bottom))',
            height: 48,
            zIndex: 40,
            borderRadius: 8,
            background: '#171a24',
            border: '1px solid #57f287',
            color: '#f3f4f6',
            fontSize: 13,
            fontWeight: 600,
          }}
        >
          <span className="flex items-center gap-2 min-w-0">
            <span
              className="mono inline-flex items-center justify-center shrink-0"
              style={{
                minWidth: 22,
                height: 22,
                padding: '0 6px',
                borderRadius: 999,
                background: '#57f287',
                color: '#090a0f',
                fontSize: 12,
                fontWeight: 700,
              }}
            >
              {pillModel.count}
            </span>
            <span className="truncate">
              {pillModel.label}{pillModel.oddsLabel ? ` \u00b7 ${pillModel.oddsLabel}` : ''}
            </span>
          </span>
          {pillModel.riskCents != null && pillModel.payoutCents != null ? (
            <span className="mono shrink-0" style={{ fontSize: 12 }}>
              <span style={{ color: '#9ca3af' }}>{fmtMoney(pillModel.riskCents)}</span>
              <span style={{ color: '#7d8596' }}>{' \u2192 '}</span>
              <span style={{ color: '#57f287', fontWeight: 700 }}>{fmtMoney(pillModel.payoutCents)}</span>
            </span>
          ) : stakeCentsEntered != null && stakeCentsEntered > 0 ? (
            <span className="mono shrink-0" style={{ fontSize: 12, color: '#9ca3af' }}>{fmtMoney(stakeCentsEntered)}</span>
          ) : null}
        </button>
      )}
      {isMobile && slipAllowed && (pillModel !== null || receipt !== null) && (
        <MobileBottomSheet open={sheet} onClose={() => setSheet(false)} title="Bet Slip" maxHeight="92dvh" bodyScrollable={false}>
          {panel}
        </MobileBottomSheet>
      )}

      {lifelineOpen && (
        <MobileBottomSheet open={blackjackOpen} onClose={() => setBlackjackOpen(false)} title="Blackjack Lifeline" maxHeight="92dvh">
          <BlackjackTable
            balanceCents={balance}
            bankrollCents={bankroll}
            thresholdCents={rules.blackjackThresholdCents}
            minChipCents={rules.blackjackMinChipCents}
            onMoney={d => setBalance(b => b + d)}
          />
        </MobileBottomSheet>
      )}

      <nav
        aria-label="Contest navigation"
        className="lg:hidden fixed inset-x-0 bottom-0 z-30 flex items-stretch justify-around"
        style={{
          height: 'calc(56px + env(safe-area-inset-bottom))',
          paddingBottom: 'env(safe-area-inset-bottom)',
          background: '#11131a',
          borderTop: '1px solid #1e2230',
        }}
      >
        {tabs.map(t => {
          const active = tab === t.id
          return (
            <button
              key={t.id}
              type="button"
              aria-current={active ? 'page' : undefined}
              onClick={() => {
                setTab(t.id)
                if (t.id === 'chat') setChatUnread(false)
                else setChatComposerFocused(false)
              }}
              className="contest-tab flex-1 flex flex-col items-center justify-center gap-0.5"
              style={{
                minHeight: 44,
                background: 'transparent',
                border: 'none',
                borderTop: `2px solid ${active ? '#57f287' : 'transparent'}`,
                color: active ? '#57f287' : '#7d8596',
                fontSize: 11,
                fontWeight: 600,
              }}
            >
              <span className="relative inline-flex items-center justify-center">
                <svg
                  width={20}
                  height={20}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.5}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                >
                  {t.id === 'board' && (
                    <>
                      <rect x={4} y={3} width={16} height={18} rx={2} />
                      <line x1={8} y1={9} x2={16} y2={9} />
                      <line x1={8} y1={14} x2={16} y2={14} />
                    </>
                  )}
                  {t.id === 'bets' && (
                    <>
                      <path d="M4 8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4z" />
                      <line x1={14} y1={7} x2={14} y2={17} strokeDasharray="2 2" />
                    </>
                  )}
                  {t.id === 'pool' && (
                    <>
                      <circle cx={9} cy={8} r={3} />
                      <path d="M4 19c0-2.8 2.2-5 5-5s5 2.2 5 5" />
                      <circle cx={17} cy={9} r={2.4} />
                      <path d="M15.5 14.6c2.3.3 4 2.2 4 4.4" />
                    </>
                  )}
                  {t.id === 'leaders' && (
                    <>
                      <line x1={5} y1={12} x2={5} y2={19} />
                      <line x1={11} y1={5} x2={11} y2={19} />
                      <line x1={17} y1={9} x2={17} y2={19} />
                    </>
                  )}
                  {t.id === 'chat' && (
                    <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
                  )}
                </svg>
                {t.id === 'chat' && chatUnread && tab !== 'chat' && (
                  <span
                    aria-label="Unread messages"
                    style={{
                      position: 'absolute',
                      top: -1,
                      right: -3,
                      width: 6,
                      height: 6,
                      borderRadius: 999,
                      background: '#57f287',
                    }}
                  />
                )}
              </span>
              <span className="flex items-center gap-1 leading-none">
                <span>{t.label}</span>
                {t.count != null && <span className="mono" style={{ fontSize: 10, color: '#57f287' }}>{t.count}</span>}
              </span>
            </button>
          )
        })}
      </nav>

      <OnboardingModal
        open={onboardingOpen}
        onClose={() => setOnboardingOpen(false)}
        contestName={contestName}
        slug={slug}
        signInUrl={signedOutPreview?.signInUrl ?? ''}
        signUpUrl={signedOutPreview?.signUpUrl ?? ''}
        initialCode={initialCode}
        signedIn={!signedOutPreview}
        suggestedName={me.suggestedName}
        startBankrollCents={rules.startBankrollCents}
        profitBoostsPerPlayer={rules.profitBoostsPerPlayer}
        onJoin={join}
        fundedBalanceCents={balance}
        fundedBoosts={me.boostsRemaining}
        joined={me.joined}
      />

      <AccountSheet
        open={accountOpen}
        onClose={() => setAccountOpen(false)}
        displayName={me.displayName}
        boostsRemaining={me.boostsRemaining}
        onRename={rename}
        rules={rules}
        eliminated={eliminated}
        authDisabled={authDisabled}
      />
    </div>
  )
}
