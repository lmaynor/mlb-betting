import { gameMatchesQuery, normalize } from './search'
import type { BoardGame, TeamRef } from './types'

export type BoardTierFilter = 'all' | 'cfp' | 'power4' | 'group6' | 'top25'

export interface BoardFilterInput {
  day?: string | null
  liveOnly?: boolean
  tier?: BoardTierFilter
  conference?: string | null
  query?: string
  unbetOnly?: boolean
  pickedGameIds?: ReadonlySet<number>
}

export interface EtDayEntry {
  key: string
  label: string
}

export const CONFERENCE_ORDER = [
  'SEC',
  'Big Ten',
  'Big 12',
  'ACC',
  'American',
  'Mountain West',
  'Sun Belt',
  'MAC',
  'C-USA',
  'Pac-12',
] as const

const POWER_4_CONFERENCES = new Set<string>(['SEC', 'Big Ten', 'Big 12', 'ACC'])
const GROUP_6_CONFERENCES = new Set<string>(['Pac-12', 'Mountain West', 'American', 'Sun Belt', 'MAC', 'C-USA'])

const CONFERENCE_ALIASES: Record<string, string> = {
  sec: 'SEC',
  'southeastern conference': 'SEC',
  southeastern: 'SEC',
  'big ten': 'Big Ten',
  'big ten conference': 'Big Ten',
  b1g: 'Big Ten',
  'big 12': 'Big 12',
  'big 12 conference': 'Big 12',
  acc: 'ACC',
  'atlantic coast conference': 'ACC',
  'atlantic coast': 'ACC',
  american: 'American',
  'american athletic': 'American',
  'american athletic conference': 'American',
  aac: 'American',
  'mountain west': 'Mountain West',
  'mountain west conference': 'Mountain West',
  mwc: 'Mountain West',
  mw: 'Mountain West',
  'sun belt': 'Sun Belt',
  'sun belt conference': 'Sun Belt',
  sbc: 'Sun Belt',
  mac: 'MAC',
  'mid-american': 'MAC',
  'mid-american conference': 'MAC',
  'mid american': 'MAC',
  'mid american conference': 'MAC',
  'c-usa': 'C-USA',
  cusa: 'C-USA',
  'conference usa': 'C-USA',
  'pac-12': 'Pac-12',
  'pac 12': 'Pac-12',
  'pac-12 conference': 'Pac-12',
  pac12: 'Pac-12',
}

const etKeyFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'America/New_York',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

export function etDayKey(iso: string): string {
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return ''
  return etKeyFormatter.format(new Date(ms))
}

export function etDayLabel(iso: string): string {
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return ''
  return new Date(ms)
    .toLocaleDateString('en-US', {
      weekday: 'short',
      month: 'short',
      day: 'numeric',
      timeZone: 'America/New_York',
    })
    .replace(',', '')
}

export function buildEtDays(games: readonly BoardGame[]): EtDayEntry[] {
  const byKey = new Map<string, string>()
  for (const g of games) {
    const key = etDayKey(g.commence)
    if (!key || byKey.has(key)) continue
    byKey.set(key, etDayLabel(g.commence))
  }
  return [...byKey.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, label]) => ({ key, label }))
}

export function normalizeConference(team: TeamRef): string | null {
  const candidates = [team.conferenceShort, team.conference]
  for (const raw of candidates) {
    if (!raw) continue
    const key = raw.trim().toLowerCase()
    if (CONFERENCE_ALIASES[key]) return CONFERENCE_ALIASES[key]
  }
  return null
}

function isNotreDame(team: TeamRef): boolean {
  if (team.abbr.trim().toUpperCase() === 'ND') return true
  const combined = `${team.name} ${team.full ?? ''}`.toLowerCase()
  return combined.includes('notre dame')
}

export function isCfpGame(game: BoardGame): boolean {
  const r = game.round.toLowerCase()
  return (
    r.includes('cfp') ||
    r.includes('first round') ||
    r.includes('quarterfinal') ||
    r.includes('semifinal') ||
    r.includes('national championship')
  )
}

export function isPower4Game(game: BoardGame): boolean {
  const awayConf = normalizeConference(game.away)
  const homeConf = normalizeConference(game.home)
  if ((awayConf && POWER_4_CONFERENCES.has(awayConf)) || (homeConf && POWER_4_CONFERENCES.has(homeConf))) {
    return true
  }
  return isNotreDame(game.away) || isNotreDame(game.home)
}

export function isGroup6Game(game: BoardGame): boolean {
  const awayConf = normalizeConference(game.away)
  const homeConf = normalizeConference(game.home)
  return (awayConf != null && GROUP_6_CONFERENCES.has(awayConf)) || (homeConf != null && GROUP_6_CONFERENCES.has(homeConf))
}

export function isTop25Game(game: BoardGame): boolean {
  const awayRanked = game.away.rank != null && game.away.rank >= 1 && game.away.rank <= 25
  const homeRanked = game.home.rank != null && game.home.rank >= 1 && game.home.rank <= 25
  return awayRanked || homeRanked
}

export function availableConferences(games: readonly BoardGame[]): string[] {
  const present = new Set<string>()
  for (const g of games) {
    const awayConf = normalizeConference(g.away)
    const homeConf = normalizeConference(g.home)
    if (awayConf) present.add(awayConf)
    if (homeConf) present.add(homeConf)
  }
  return CONFERENCE_ORDER.filter(c => present.has(c))
}

export function hasTop25Games(games: readonly BoardGame[]): boolean {
  return games.some(isTop25Game)
}

function matchesBowlOrTierQuery(game: BoardGame, rawQuery: string): boolean {
  const q = normalize(rawQuery)
  if (!q) return true
  if (gameMatchesQuery(game, rawQuery)) return true
  if (normalize(game.round).includes(q)) return true
  const qSquash = q.replace(/ /g, '')
  if (qSquash && normalize(game.round).replace(/ /g, '').includes(qSquash)) return true

  const tierLabels: string[] = []
  if (isCfpGame(game)) tierLabels.push('cfp', 'college football playoff', 'playoff')
  if (isPower4Game(game)) tierLabels.push('power 4', 'power4', 'p4')
  if (isGroup6Game(game)) tierLabels.push('group of 6', 'group 6', 'g6')
  if (isTop25Game(game)) tierLabels.push('top 25', 'ranked')

  return tierLabels.some(lbl => lbl.includes(q) || (qSquash && lbl.replace(/ /g, '').includes(qSquash)))
}

export function applyBoardFilters(games: readonly BoardGame[], filter: BoardFilterInput = {}): BoardGame[] {
  const { day = null, liveOnly = false, tier = 'all', conference = null, query = '', unbetOnly = false, pickedGameIds } = filter
  return games.filter(g => {
    if (liveOnly && g.status !== 'live' && !g.halftime?.open) return false
    if (day && etDayKey(g.commence) !== day) return false
    if (tier === 'cfp' && !isCfpGame(g)) return false
    if (tier === 'power4' && !isPower4Game(g)) return false
    if (tier === 'group6' && !isGroup6Game(g)) return false
    if (tier === 'top25' && !isTop25Game(g)) return false
    if (conference) {
      const awayConf = normalizeConference(g.away)
      const homeConf = normalizeConference(g.home)
      if (awayConf !== conference && homeConf !== conference) return false
    }
    if (unbetOnly && pickedGameIds?.has(g.id)) return false
    if (query.trim() && !matchesBowlOrTierQuery(g, query)) return false
    return true
  })
}

export function sectionLabel(round: string, dayLabel: string): string {
  let r = round.replace(/\s+/g, ' ').trim()
  r = r.replace(/\bCFP\s+College Football Playoff\b/gi, 'CFP')
  if (/college football playoff/i.test(r) && !/^cfp\b/i.test(r)) {
    r = `CFP ${r.replace(/\bCollege Football Playoff\b/gi, '').trim()}`
  }
  r = r.replace(/\s+/g, ' ').trim()
  if (/^cfp\b/i.test(r)) {
    r = r.replace(/\s+Game$/i, '').trim()
  }
  return dayLabel ? `${r} \u00b7 ${dayLabel}` : r
}

export interface DaySummary {
  key: string
  label: string
  count: number
  tag: string | null
}

function cfpStageTag(round: string): string | null {
  const r = round.toLowerCase()
  if (r.includes('first round')) return 'CFP R1'
  if (r.includes('quarterfinal')) return 'CFP QF'
  if (r.includes('semifinal')) return 'CFP SF'
  if (r.includes('national championship')) return 'CFP Final'
  return null
}

export function daySummaries(games: readonly BoardGame[]): DaySummary[] {
  const days = buildEtDays(games)
  const counts = new Map<string, number>()
  const tags = new Map<string, string>()
  for (const g of games) {
    const key = etDayKey(g.commence)
    if (!key) continue
    counts.set(key, (counts.get(key) ?? 0) + 1)
    if (!tags.has(key)) {
      const tag = cfpStageTag(g.round)
      if (tag) tags.set(key, tag)
    }
  }
  return days.map(d => ({
    key: d.key,
    label: d.label,
    count: counts.get(d.key) ?? 0,
    tag: tags.get(d.key) ?? null,
  }))
}

export function conferenceCounts(games: readonly BoardGame[]): { name: string; count: number }[] {
  const counts = new Map<string, number>()
  for (const g of games) {
    const awayConf = normalizeConference(g.away)
    const homeConf = normalizeConference(g.home)
    if (awayConf) counts.set(awayConf, (counts.get(awayConf) ?? 0) + 1)
    if (homeConf && homeConf !== awayConf) counts.set(homeConf, (counts.get(homeConf) ?? 0) + 1)
  }
  return availableConferences(games).map(name => ({ name, count: counts.get(name) ?? 0 }))
}
