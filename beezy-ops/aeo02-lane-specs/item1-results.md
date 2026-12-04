# AEO-02 Item 1 — /results headline ledger summary + All Time default

Worktree: ~/workspace/mlb-betting-aeo02-results (branch feat/aeo-02-results). Read SHARED.md first (same folder as this file: ~/workspace/beezy/aeo02-lane-specs/SHARED.md), then Item 1 of the Neon package (~/workspace/beezy/argon-rulings/RUL-20261123-aeo-fixes-verbatim.md).

## Build

1. Create `beezy-vip/lib/ledger-summary.ts` exactly per the SHARED.md contract.
2. Create a server component `beezy-vip/app/results/ledger-summary-block.tsx` rendering Neon's Item 1 copy with slots filled from a `LedgerSummary`:
   - Heading "Public Paper-Tracked Ledger", "As of [asOfDate] · Paper record (paper stakes as recorded)".
   - The headline paragraph (dates formatted long, e.g. "May 12, 2026 through October 28, 2026"; counts with thousands separators; win rate 1dp; ROI signed 2dp; avg CLV signed — omit the CLV clause if avgClv is null).
   - "How this record is verified: ..." paragraph verbatim.
   - The per-sport table as a real semantic <table>: one row per `sports` entry + the "All Publicly Settled" total row, Status column from the row/total ("Paper-tracked" for the total row per Neon's table). The Avg CLV cell for a sport row: the summary's avgClv is ledger-wide (the CLV endpoint is MLB-scope here) — for the single MLB row use it; the total row uses it too. If avgClv is null, render "—" in Avg CLV cells.
   - The scope and honesty note verbatim, with [UNSETTLED_SPORTS_LIST] = "NFL, NBA and NHL" and [CLV_BENCHMARK_SOURCE] filled as "the closing price, averaged over the {clvCount} graded plays with a recorded closing line" (that is the honest basis of the number; if avgClv is null, fill it as "the closing price" and drop the average clause from the headline paragraph as above).
   - The /models methodology link line verbatim.
   - If `summary` is null, render nothing (return null) — never fabricate figures.
3. Wire it into `app/results/page.tsx`: fetch `getLedgerSummary()` server-side alongside the existing fetches and pass it into `ResultsClient` as a new prop. In `app/results/results-client.tsx`, render the block immediately beneath the page header row (the <h1> "Results" + count line) and ABOVE the population description paragraph, outside all filter state, so no filter interaction can hide or zero it.
4. Change the default population: today `population` defaults to 'daily' unless ?population= is given. Change the default to 'all' (All Time): explicit ?population=daily and ?population=ev must still win. Update the adjacent comment so it records that the canonical record now opens on All Time (AEO-02), with the Daily Card one click away. The table already sorts date-desc and paginates 30 per page, which satisfies "newest 25–50 server-rendered".
5. Empty-filter fallback: when the filtered ledger is empty (filtered.length === 0), render Neon's fallback copy inside the table area instead of whatever empty state exists today: "No graded plays match the active filter ({label}). Showing 0 filtered rows out of {totalGraded} total graded plays." plus a "Reset filters to All Time" button that resets population/system/result/date filters to the All Time default. {label} = a short human description of the active filters (e.g. the selected system name, result filter, or date — build from state; if nothing specific is active use "current"). {totalGraded} comes from the summary prop (fall back to initialPicks length if summary is null). Keep any existing empty-state behavior that is not in the table area untouched.
6. Tests: extend `beezy-vip/tests/aeo.test.ts` (or add `tests/aeo02-results.test.ts(x)`) with: (a) a unit test of the summary builder's aggregation math using fixture API payloads (mock the betting-api module) — totals, W/L/P sums, CLV mean, date-range min/max, null-on-stats-failure; (b) a render test that the block renders the figures and the paper/basis labels from a fixture summary, and renders nothing for null. Run them.

## Acceptance (the coordinator re-runs these; make them pass)

- SSR: with BETTING_API_URL/BETTING_API_KEY set, a production build's /results HTML contains "Public Paper-Tracked Ledger", the real graded count, and does NOT contain "0 bets shown" in its default view.
- tsc clean; Jest suites you touched green.
