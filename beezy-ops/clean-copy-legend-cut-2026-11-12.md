# Legend "Form" definition cut — PR #247, third commit (Nov 12, 2026)

**Done. The leftover "Form" definition is removed from the board legend and folded into PR #247 as its own commit. The PR is open and unmerged; Luc merges.**

- PR: [#247](https://github.com/lmaynor/mlb-betting/pull/247), branch `feat/clean-copy-cuts`, base `main` (`5aa3ddd`)
- PR head before this work: `a3d4fed0` — after: **`9c162775ca49bf02276fa17401b76172f4c98c62`** (read back from the PR after the push)
- Local commit: `04ce13b` ("Remove the Form definition from the board legend"), a separate commit on top of the Form-column commit. The connector push created the remote commit `9c16277` with the identical content: the remote blob SHA of the edited file at the new head (`9d854d94…`) equals the local committed blob SHA byte for byte.
- Diff: 1 file, +1 / −2.

## What was removed

In `beezy-vip/components/ui/edge-ev-legend.tsx`, the last legend paragraph defined two terms. The Form definition was a separate sentence, so it came out cleanly and the surviving sentence needs no repair:

Removed (exact text):

> ` <strong>Form</strong> is the share of recent games that landed on the listed side of the line, or the player’s own average when there is no line.`

(the leading space is the separator after the Market fair sentence; the text spanned two source lines, 27–28 before the edit).

The paragraph now reads, in full: "**Market fair** is that consensus probability, its American price and how many books it rests on." Every other legend entry (Model edge, Price EV, the MODEL + MARKET reading, Score, Market fair) and the component's structure are untouched. This closes the leftover flagged by the Form-column pass: the legend rendered above the sport-board, system, and projections pages no longer defines a column that does not exist.

## Reference sweep

Grepped the `beezy-vip` tree for the definition text ("share of recent games", "landed on the listed side") and for the component: the only other hits are the three import/render sites of `EdgeEvLegend` (`app/ev/projections/page.tsx`, `components/picks/sport-board-page.tsx`, `components/picks/system-page.tsx`), which are the intended consumers and are unchanged. No other file carries the Form definition.

## Test updates

None. No test asserts the removed text. The one legend content assertion that exists, `tests/game-detail.test.tsx` (`expect(legend).toMatch(/Market fair/)`), targets the surviving Market fair entry and passes unchanged. The other "Market fair" hits in tests are board column-header assertions, unrelated to the legend prose.

## Verification (my own runs, in the worktree)

- **Worktree basis confirmed before editing:** the local file's HEAD blob SHA (`6d6d1ccb…`) equals the remote blob SHA of the same file at `a3d4fed0`, and the PR read-back showed head `a3d4fed0`, base `5aa3ddd`. Remote head was re-checked immediately before the push (still `a3d4fed0`).
- **eslint** on `components/ui/edge-ev-legend.tsx`: exit 0, no findings.
- **`npx tsc --noEmit`**: clean, exit 0.
- **Full jest suite**: 78 suites, 1,211 tests — 1,203 passed, 7 skipped, 1 failed. The single failure is the known flake, `computeMiddles › scans 9,000 rows in under 50 ms` in `tests/odds-screen.test.ts` (151.0 ms against the 120 ms threshold under full-suite load). Standalone re-run of that suite: **54/54 passed**.
- **After the push:** PR #247 read back at head `9c162775`, base `main` at `5aa3ddd`, state open; remote blob of the edited file matches the local commit exactly.
