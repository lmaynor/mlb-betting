import type { BoardGame, TeamRef } from './types'

export function normalize(s: string): string {
  return s.toLowerCase().replace(/['’.]/g, '').replace(/\s+/g, ' ').trim()
}

function squash(s: string): string {
  return normalize(s).replace(/ /g, '')
}

export function teamMatches(team: TeamRef, q: string, qSquash: string): boolean {
  const fields = [team.name, team.abbr, team.full, team.conference, team.conferenceShort]
  for (const raw of fields) {
    if (!raw) continue
    const norm = normalize(raw)
    if (!norm) continue
    if (norm.includes(q) || (qSquash && squash(raw).includes(qSquash))) {
      return true
    }
  }
  return false
}

export function gameMatchesQuery(game: BoardGame, rawQuery: string): boolean {
  const q = normalize(rawQuery)
  if (!q) return true
  const qSquash = squash(rawQuery)
  return teamMatches(game.away, q, qSquash) || teamMatches(game.home, q, qSquash)
}

export function filterGames(games: BoardGame[], rawQuery: string): BoardGame[] {
  return games.filter(g => gameMatchesQuery(g, rawQuery))
}
