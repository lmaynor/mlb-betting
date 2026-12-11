# AEO-02 shared build contract (all lanes)

Repo worktrees are off origin/main 33d3750. The site app is `beezy-vip/` (Next 16, React 19, Jest + Testing Library, tsc). Work ONLY in your assigned worktree. Do NOT push anything. Commit your work locally on the worktree's branch with a clear message when done.

## Source of truth for copy

`~/workspace/beezy/argon-rulings/RUL-20261123-aeo-fixes-verbatim.md` — Neon's package. Use its copy verbatim; fill bracketed slots with real values from the data sources below; do not re-word, improve, or round. If a slot cannot be filled honestly from a real source, follow your item spec's fallback and SAY SO in your final report.

## The shared ledger summary payload (created by the Item 1 lane; Items 2, 3, 5 consume it)

New file `beezy-vip/lib/ledger-summary.ts`, server-only:

```ts
export interface LedgerSportRow {
  sport: string            // 'MLB'
  label: string            // 'MLB'
  dateRange: string        // 'May 12, 2026 – October 28, 2026' style, from real dates
  graded: number
  wins: number; losses: number; pushes: number
  winRate: number | null   // percent, 1dp as the API returns
  roi: number | null       // percent, signed, 2dp as the API returns
  avgClv: number | null    // percent, signed
  status: string           // 'Publicly settled'
}
export interface LedgerSummary {
  asOfDate: string                 // lib/seo asOfLabel()
  startDate: string | null         // ISO
  endDate: string | null           // ISO
  totalGraded: number
  wins: number; losses: number; pushes: number
  winRate: number | null
  roi: number | null
  avgClv: number | null            // mean clv_pct over graded plays with a recorded closing line
  clvCount: number                 // how many plays that average covers
  gradedLeagues: string[]          // ['MLB']
  unsettledLeagues: string[]       // ['NFL', 'NBA', 'NHL']
  sports: LedgerSportRow[]
  stakingBasis: string             // 'paper stakes as recorded'
}
export async function getLedgerSummary(): Promise<LedgerSummary | null>
```

Data sources (all existing, all already cached at the fetch layer with revalidate 300 — do NOT add new per-request scans):
- `apiGetStats()` from `lib/betting-api.ts` → `{ overall: { total_bets, win_rate, roi, avg_edge }, bySystem: SystemStats[] }`. This is the site's canonical public summary (MLB scope; the backend defaults sport=mlb). Totals: totalGraded/winRate/roi from `overall`; wins/losses/pushes summed over `bySystem`.
- `apiGetAnalyticsDeepDive('EV')` → `ev_headline { first_date, last_date, ... }` and `bankroll_curve` (points have `date`). Ledger date range: start = earliest of ev_headline.first_date and the first curve date; end = latest of ev_headline.last_date and the last curve date. If the deep dive is unavailable, fall back to the curve alone, then to null dates (components then omit the range rather than invent one).
- `apiGetCLVData(365)` → rows with `clv_pct` (string in JSON — parse floats). avgClv = mean over rows with a parseable clv_pct; clvCount = that row count. CLV semantics (backend): price-based CLV vs the closing price, positive = beat the close. If the fetch fails or returns no rows, avgClv = null and consumers omit CLV figures.
- Every fetch wrapped so a failure yields the null/empty fallback, never a thrown page error. `getLedgerSummary()` returns null only if the stats call itself fails (then consumers render without the figures — never fabricate).

Scope call (already made, do not relitigate): the public ledger the site presents is MLB — that is what /results shows and what /ev labels its record. gradedLeagues = ['MLB'], the sports table has the MLB row plus the "All Publicly Settled" total row. unsettledLeagues = ['NFL', 'NBA', 'NHL'] (their projections are research/preview per /models). Build the builder so a league can be added later as data, not redesign.

## Honesty rules (all items)

- Every performance figure keeps its paper label, its staking basis ("paper stakes as recorded" — the backend ROI is SUM(profit)/SUM(stake) over the recorded paper stakes), and its date range, exactly as Neon's copy frames them.
- Signed values render signed (a negative ROI shows its minus). No rounding beyond what the API returns.
- No bracketed slot may remain in shipped code or rendered copy.
- Follow existing caching conventions (OPS-16/17): pages already use `export const revalidate = 300` and the fetchers cache server-side; signed-in visitors never get a shared cached copy — do not weaken any existing access/caching code you touch.

## Verification you must run and report (real output, not claims)

From your worktree's `beezy-vip/`:
- `npx tsc --noEmit` — must be clean.
- The Jest suites covering your touched areas (at minimum `tests/aeo.test.ts` plus any suite matching your pages/components; extend `tests/aeo.test.ts` or add a focused test where the item spec asks).
- Report exact pass/fail counts. Known pre-existing condition on main: full-suite runs have unrelated failures in Python-land only; for Jest, if you see a failure you believe is pre-existing, prove it by running the same suite on a clean checkout of origin/main (the mlb-betting-aeo02-redirect worktree stays clean until its lane runs — use `git stash` in your own worktree instead: run suite, stash, run again, compare, pop).

## Final report format (per lane)

Files changed (paths), what each change does, slot → value-source mapping for every slot you filled, any fallback/deviation you took and why, and the exact test/tsc commands with their real results.
