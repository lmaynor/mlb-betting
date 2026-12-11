/**
 * Kill switch for the Bankroll Challenge. OFF unless CONTEST_ENABLED is set to a truthy value; the usual falsy spellings
 * (0, false, off, no, empty) all mean OFF so a flag can never be "stuck on" by a typo. Server-side only.
 */
const OFF = new Set(['', '0', 'false', 'off', 'no'])

export function contestEnabled(env: Record<string, string | undefined> = process.env): boolean {
  const raw = (env.CONTEST_ENABLED ?? '').trim().toLowerCase()
  return !OFF.has(raw)
}

/**
 * Where the standalone contest app lives (https://contest.beezy.fyi). Empty until CONTEST_APP_URL is set on this
 * project, which happens only once the standalone app is deployed and verified: while it is empty the /contest
 * page serves the contest in-shell and the bottom-nav Contest tab points at /contest, exactly as before the move.
 * Once set, /contest redirects to the app and the tab links straight there.
 */
export function contestAppUrl(env: Record<string, string | undefined> = process.env): string {
  return (env.CONTEST_APP_URL ?? '').trim().replace(/\/+$/, '')
}
