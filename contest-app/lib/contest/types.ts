/**
 * Bankroll Challenge (paper-money contest) types. Mirrors the Python engine in `contest/` (docs/designs/bowl-bankroll-contest-scope.md):
 * money is INTEGER CENTS, odds are American integers, a spread pick's `line` is the handicap of the side picked.
 */
export type Market = 'spread' | 'total' | 'ml'
export type Side = 'home' | 'away' | 'over' | 'under'
export type BetKind = 'straight' | 'parlay' | 'teaser' | 'round_robin' | 'sgp' | 'sgpx'
export type BetStatus = 'pending' | 'won' | 'lost' | 'push' | 'void' | 'cashed_out'

export interface TeamRef {
  abbr: string
  name: string
  /** Full display name from ESPN (e.g. "Notre Dame Fighting Irish"). */
  full?: string
  /** Full conference name from ESPN (e.g. "Southeastern Conference"), or null when unknown/TBD. */
  conference?: string | null
  /** Short conference label (e.g. "SEC"), or null when unknown/TBD. */
  conferenceShort?: string | null
  /** ESPN team id: drives the logo (a.espncdn.com/i/teamlogos/ncaa/500-dark/{id}.png). Null when unmapped: the monogram is shown. */
  espnId: number | null
  rank?: number | null
}

/**
 * Live or final game state, refreshed from the ESPN scoreboard (its `status`, `competitors[].score` and, for football, `situation`).
 * Absent before kickoff. `downDistance` is football-only, checked against a live payload 2026-11-17 (present on a normal down, absent between plays);
 * `possession` is only set when ESPN supplies a possession team id, which that payload did not. Basketball and every final carry just the
 * score and the status line.
 */
export interface GameState {
  homeScore: number
  awayScore: number
  /** ESPN's own status line: "8:42 - 3rd Quarter", "Halftime", "Final", "Final/OT". */
  detail: string
  /** Who has the ball (football), or null/absent. */
  possession?: 'home' | 'away' | null
  /** Football only, e.g. "2nd & 7 at LSU 35". */
  downDistance?: string | null
  redZone?: boolean
  period?: number | null
  clock?: string | null
  down?: number | null
  distance?: number | null
  fieldPos?: string | null
  closed?: boolean
}

export interface BoardGame {
  id: number
  /** Section label on the board, e.g. "CFP First Round" or "Bowl Games". */
  round: string
  commence: string
  /** `void`: postponed or cancelled. Every open leg on it is refunded or dropped by the server. */
  status: 'scheduled' | 'live' | 'final' | 'void'
  away: TeamRef
  home: TeamRef
  /** `line` is the HOME handicap (home -3.5 is -3.5); `away` / `home` are the prices of that side. */
  spread: { line: number; away: number; home: number } | null
  total: { line: number; over: number; under: number } | null
  ml: { away: number; home: number } | null
  /** The halftime window is open: straights only, at Kalshi-derived prices, until the window closes (contest/halftime.py). */
  halftime?: { open: boolean }
  state?: GameState
}

/** One selection on the slip. For a spread, `line` is the picked side's handicap; for a total, the total; null for a moneyline. */
export interface Pick {
  gameId: number
  market: Market
  side: Side
  line: number | null
  price: number
}

export interface ContestRules {
  startBankrollCents: number
  minStakeCents: number
  maxStakeBp: number
  parlayMinLegs: number
  parlayMaxLegs: number
  teaserMinLegs: number
  teaserMaxLegs: number
  roundRobinMinPicks: number
  roundRobinMaxPicks: number
  roundRobinMaxParlays: number
  /** Minimum stake PER PARLAY in a round robin (placeholder; lower than a normal bet so 55 parlays fit the cap). */
  roundRobinMinUnitCents: number
  closeBufferMin: number
  /** Cash out: value = payout x P(win now) x (1 - margin). Margin and sigmas are PLACEHOLDERS (see contest/rules.py). */
  /** The hidden blackjack lifeline: opens under the threshold, winnings never lift a bankroll above it (contest/lifeline.py). Placeholders. */
  blackjackEnabled: boolean
  blackjackThresholdCents: number
  blackjackMinChipCents: number
  cashoutEnabled: boolean
  /** Alt lines: any half-point number within `altMaxPoints` of the main line, priced by the contest from the main price (lib/contest/margin.ts). UNVALIDATED. */
  /** The halftime window: straights on a started game at the break, at most `halftimeMaxStakeBp` of the balance. OFF by default. */
  halftimeEnabled: boolean
  halftimeMaxStakeBp: number
  liveEnabled: boolean
  liveCloseClockS: number
  altLinesEnabled: boolean
  /** Same-game parlays: a spread or moneyline with the total, priced with a correlation (lib/contest/sgp.ts). UNVALIDATED. */
  sgpEnabled: boolean
  sgpMarginBp: number
  sgpRhoBp: number
  sgpRhoMlBp: number
  sgpRhoCurve: boolean
  altMarginBp: number
  altMaxPoints: number
  /** Football spread: how many times likelier a final margin of exactly k is than a normal curve says. */
  keyWeights: Record<string, number>
  cashoutMarginBp: number
  cashoutSigma: { spread: number; total: number }
  profitBoostsPerPlayer: number
  profitBoostBp: number
  /** {points: {legs: American price}}. PLACEHOLDERS until the real rulebook is supplied (see contest/rules.py). */
  teaser: Record<string, Record<string, number>>
}

export interface PlacedBet {
  id: string
  kind: BetKind
  groupId: string | null
  stakeCents: number
  toWinCents: number
  /** What a cashed-out bet paid. */
  payoutCents?: number
  status: BetStatus
  placedAt: string
  teaserPoints: number
  /** A same-game parlay's American ticket price. */
  ticketPrice?: number | null
  boosted?: boolean
  boostBp?: number
  legs: { gameId: number; market: Market; side: Side; line: number | null; price: number; result: 'won' | 'lost' | 'win' | 'loss' | 'push' | 'void' | null }[]
}

/** What the player sees right after placing: one slip, however many bets it expanded into (a round robin is several parlays). */
export interface Receipt {
  kind: BetKind
  bets: PlacedBet[]
  riskCents: number
  payoutCents: number
  placedAt: string
}

export interface PoolBet {
  id: string
  owner: string
  kind: BetKind
  status: BetStatus
  /** A hidden leg is `null`: its game has not kicked off yet. A shown leg carries its graded result, as a My Bets leg does. */
  legs: ({ gameId: number; market: Market; side: Side; line: number | null; price: number; result: 'won' | 'lost' | 'win' | 'loss' | 'push' | 'void' | null } | null)[]
  /** Null while any leg is hidden. */
  stakeCents: number | null
  /** What settlement actually paid for this bet (the server's settlement record), in cents. Null while the
   * money is hidden (any leg unrevealed) or the bet is still unsettled. Never derived from prices here. */
  payoutCents?: number | null
  boosted?: boolean
}

export interface LeaderRow {
  rank: number
  name: string
  bankrollCents: number
  openRiskCents: number
  won: number
  lost: number
  pushed: number
  status: 'active' | 'eliminated'
  mine?: boolean
  /** Another player has exactly this bankroll: the rank is shared and shown as T2. */
  tied?: boolean
}

/** The signed-in player's place in this contest. Before joining, `suggestedName` seeds the join form (from the account). */
export interface MeState {
  joined: boolean
  displayName: string
  suggestedName: string
  boostsRemaining: number
}

export interface ContestFeed {
  name: string
  sample: boolean
  rules: ContestRules
  nowIso: string
  me: MeState
  balanceCents: number
  /** The player's bankroll after each event that changed it, oldest first (contest/store.py bankroll_history). */
  history?: { ts: string; cents: number }[]
  games: BoardGame[]
  myBets: PlacedBet[]
  pool: PoolBet[]
  leaderboard: LeaderRow[]
  chat?: { unread: boolean }
}

export interface PublicBoardFeed {
  name: string
  sample: false
  rules: ContestRules
  nowIso: string
  games: BoardGame[]
  leaderboard: (Omit<LeaderRow, 'openRiskCents' | 'mine'> & { deltaCents: number; openRiskCents?: number })[]
}
